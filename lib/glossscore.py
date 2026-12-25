#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TRANSLATOR ASKED TO SCORE (a0.8.7, docs/glossing.md section L3): how likely a translator that runs on this
computer finds a GIVEN phrase for a source sentence, a witness for the chooser where a gloss is composed.

    glossscore.providers(code, gloss)                                  # [ids] that can score code -> gloss here
    glossscore.score(code, gloss, source, candidates, provider=None)   # [float] one per candidate, or None
    glossscore.score(code, gloss, source, translations, whole=True)    # the same, each a whole translation
    glossscore.earned(code, gloss)                                     # the provider it earned its place with, or None
    glossscore.in_place(code, gloss, source, translation, (a, b), candidates)   # (b): each in the translation's place

WHAT IS ASKED.  CTranslate2's Translator.score_batch, through the worker that translates (lib/ct2worker.py, the
"score" request): the same program, the same model loaded once, one ask at a time.  The worker gives back, for
each (source, target), the sum of the log-probabilities of the target's pieces and how many pieces it counted.

HOW CANDIDATES OF DIFFERENT LENGTHS COMPARE.
  * A PHRASE (whole=False: a chunk's gloss, a word's equivalent, a piece of a translation and not its end): the
    closing "</s>" is not counted, and what the model says of the phrase with an EMPTY source is taken away, then
    the rest divided by the phrase's pieces: (log p(phrase | sentence) - log p(phrase | nothing)) / pieces, the
    mean pointwise mutual information per piece.  The empty source takes away the phrase's own likelihood (a
    short common word is likely whatever is said), the division its length.
  * A WHOLE TRANSLATION (whole=True: the sentence's translation with one word's place filled by each candidate):
    "</s>" counted, the sum divided by the pieces: the mean log-probability per piece.  The rest of the sentence is
    the same in every candidate, so the place is judged in its context.
Higher is likelier; only candidates of one call compare with each other.

KEPT.  Every answer in `lexicon/<key>-<gloss>.score.db` (this module's own file beside the translations' .mt.db,
which is lib/glosstranslate.py's): keyed by provider, source, target and whether "</s>" counts, so a phrase is
scored once whatever run asks again.  Never synced, rebuilt by asking again.

WHERE NO TRANSLATOR RUNS on the computer (none installed, the app mode, the program missing) every call answers
None, and nothing changes.  A translator that fails is a witness that says nothing: None.  `cancel` (a callable)
stops between asks: None.
"""
import os
import sqlite3
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages                                                # noqa: E402

BATCH = 64                      # (source, target) pairs per ask of the worker
# WHERE IT EARNED ITS PLACE (measured 2026-12-23 on core's working samples, the readers on the changed chunks only;
# TODOs/IMPLEMENTED-a0.8.7-sound.md, turns 11 and 12): use (b) in its cheaper form (weak units only, their FIRST
# candidates, one ask a sentence, a change kept at the pair's KEEP_MARGIN), a word's candidates put into the
# sentence's own translation at the place the sentence model links it to, scored by NLLB.  tr-en and it-en kept their
# gain (3 and 2 fewer wrong of 150 chunks) for about a tenth of the translator's own time; fa-it kept too little of its
# own (1 to 2 of 3 to 7).  Use (a), a composed chunk's phrases scored alone given the sentence, made the changed chunks
# read worse for every pair: never used.  The glosses chosen by the other translator's scores read worse or the same:
# it is not a scorer.  fa-en's read the same or worse: off.  Every other pair: not measured, so off.  The provider
# whose scores earned it says so in its own module (PROVIDER["scorer"]: NLLB's); a provider is never named here (the
# seam, tests/test_translators.py).
EARNED = {("tr", "en"), ("it", "en")}
# THE LEVER'S SWITCH (section 6.L: a switch of its own, off until measured, kept where it earns its place): OFF here,
# for core to turn on when it wires the door into the chooser; on, earned() names NLLB for EARNED's pairs.
RULE_SCORE = False
PLACE_WORDS = 3                 # (b): a place of at most this many of the translation's words
# THE CHEAPER FORM (turn 12): only a unit whose own choice is weak is scored (the word's evidence.weak, or its margin
# under WEAK_MARGIN), only its FIRST candidates (the chooser's own first), and a change is kept only where the scorer's
# best leads the chooser's own by the pair's KEEP_MARGIN
WEAK_MARGIN = 0.3
FIRST = 3
KEEP_MARGIN = {("tr", "en"): 0.4}
_LOCK = threading.Lock()
_CONNS = {}
ASKED = {"pairs": 0, "asks": 0}     # what was asked of the worker (the drives read it)


def _base(code):
    return languages.get_or_default(code).code.split(".")[0]


def _module(pid):
    try:
        import translators
        p = translators.get(pid)
    except Exception:                   # noqa: BLE001
        return None
    return p if p is not None and callable(getattr(p, "score", None)) else None


def providers(code, gloss):
    """The ids of the translators that can score code -> gloss on this computer now, the one asked first first."""
    try:
        import glosstranslate
        first = glosstranslate.translator(code, gloss)
        ids = ([first] if first else []) + glosstranslate.others(code, gloss, besides=first)
    except Exception:                   # noqa: BLE001
        return []
    return [i for i in ids if _module(i) is not None]


def earned(code, gloss):
    """The provider whose score earned its place for code -> gloss (a pair of EARNED, a provider that says it is a
    `scorer`) where it can score here now, else None."""
    if not RULE_SCORE or (_base(code), gloss) not in EARNED:
        return None
    for pid in providers(code, gloss):
        m = _module(pid)
        if m is not None and m.PROVIDER.get("scorer"):
            return pid
    return None


def available(code, gloss):
    """Will the score be asked for code -> gloss here: the switch on, the pair one of EARNED, its scorer installed
    and able to run now.  (Whether ANY translator here can score: providers().)"""
    return earned(code, gloss) is not None


def weak(word):
    """Is a chosen word (glossing's word: its `evidence`) one the score is asked about: weak, or a narrow margin?"""
    ev = (word or {}).get("evidence") or {}
    return bool(ev.get("weak")) or float(ev.get("margin", 9.0)) < WEAK_MARGIN


def pick(code, gloss, scores):
    """The index of the candidate the score chooses over the chooser's own (index 0), or None: the best scored, where
    it is not the chooser's own and leads it by the pair's KEEP_MARGIN."""
    if not scores or scores[0] is None or any(x is None for x in scores):
        return None
    k = max(range(len(scores)), key=lambda i: (scores[i], -i))
    if k == 0 or scores[k] - scores[0] < KEEP_MARGIN.get((_base(code), gloss), 0.0):
        return None
    return k


def _place_ok(translation, place):
    if not translation or not place:
        return False
    a, b = place
    return 0 <= a < b <= len(translation) and len(translation[a:b].split()) <= PLACE_WORDS


def in_place_many(code, gloss, source, translation, asks, provider=None, cancel=None):
    """in_place for every unit of a sentence in ONE ask of the translator: asks [(place, candidates)] -> [scores or
    None] in their order (None for an ask with no place); None where nothing can be asked (see in_place)."""
    pid = provider or earned(code, gloss)
    if not pid or not translation:
        return None
    flat, where = [], []
    for place, cands in asks:
        if not _place_ok(translation, place):
            where.append(None)
            continue
        a, b = place
        cands = list(cands)[:FIRST]
        where.append((len(flat), len(cands)))
        flat.extend((translation[:a] + c.strip() + translation[b:]) if (c or "").strip() else "" for c in cands)
    if not flat:
        return [None] * len(asks)
    got = score(code, gloss, source, flat, provider=pid, whole=True, cancel=cancel)
    if got is None:
        return None
    return [None if w is None else got[w[0]:w[0] + w[1]] for w in where]


def in_place(code, gloss, source, translation, place, candidates, provider=None, cancel=None):
    """Use (b): the sentence's `translation` with its characters place = (start, end) (the words the sentence model
    links the unit to, at most PLACE_WORDS of them) given in turn to each candidate, each whole translation scored.
    -> one number per candidate, higher likelier, or None (no place, no translator, a failure, a stop)."""
    pid = provider or earned(code, gloss)       # named, or where it earned its place: never any other
    if not pid or not translation or not place:
        return None
    a, b = place
    if not (0 <= a < b <= len(translation)) or len(translation[a:b].split()) > PLACE_WORDS:
        return None
    targets = [(translation[:a] + c.strip() + translation[b:]) if (c or "").strip() else "" for c in candidates]
    return score(code, gloss, source, targets, provider=pid, whole=True, cancel=cancel)


def path_for(code, gloss):
    import glosslexicon
    return glosslexicon.path_for(code, gloss)[:-3] + ".score.db"


def _conn(code, gloss):
    path = path_for(code, gloss)
    with _LOCK:
        c = _CONNS.get(path)
        if c is not None and os.path.isfile(path):
            return c
        os.makedirs(os.path.dirname(path), exist_ok=True)
        c = sqlite3.connect(path, check_same_thread=False)
        c.execute("PRAGMA synchronous = OFF")
        c.execute("CREATE TABLE IF NOT EXISTS score (provider TEXT NOT NULL, src TEXT NOT NULL, dst TEXT NOT NULL, "
                  "eos INTEGER NOT NULL, lp REAL NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (provider, src, dst, eos))")
        _CONNS[path] = c
        return c


def close_all():
    for m in list(_NEAR.values()) if "_NEAR" in globals() else ():
        try:
            m and m.close()
        except Exception:               # noqa: BLE001
            pass
    if "_NEAR" in globals():
        _NEAR.clear()
    with _LOCK:
        for c in _CONNS.values():
            try:
                c.close()
            except sqlite3.Error:
                pass
        _CONNS.clear()


def _raw(code, gloss, provider, pairs, eos, cancel=None):
    """{(source, target): (log-probability, pieces)} for every pair, asked once and kept; None where stopped or failed."""
    c = _conn(code, gloss)
    have = {}
    uniq = list(dict.fromkeys(pairs))
    for s, t in uniq:
        row = c.execute("SELECT lp, n FROM score WHERE provider = ? AND src = ? AND dst = ? AND eos = ?",
                        (provider, s, t, int(eos))).fetchone()
        if row:
            have[(s, t)] = (row[0], row[1])
    todo = [p for p in uniq if p not in have]
    if todo:
        m = _module(provider)
        if m is None:
            return None
        a = _base(code)
        for k in range(0, len(todo), BATCH):
            if cancel is not None and cancel():
                return None
            part = todo[k:k + BATCH]
            try:
                got = m.score(a, gloss, part, eos=eos)
            except Exception:           # noqa: BLE001  a translator that fails says nothing
                return None
            ASKED["pairs"] += len(part)
            ASKED["asks"] += 1
            rows = [(provider, s, t, int(eos), float(lp), int(n)) for (s, t), (lp, n) in zip(part, got)]
            with _LOCK:
                c.executemany("INSERT OR REPLACE INTO score (provider, src, dst, eos, lp, n) VALUES (?, ?, ?, ?, ?, ?)",
                              rows)
                c.commit()
            have.update({(s, t): (lp, n) for (_p, s, t, _e, lp, n) in rows})
    return have


def score(code, gloss, source, candidates, provider=None, whole=False, cancel=None):
    """One number per candidate, higher likelier (see the module's head for what it is), or None where no translator
    here can score code -> gloss, or it failed or was stopped.  A candidate that is empty scores None."""
    cands = [(x or "").strip() for x in candidates]
    source = (source or "").strip()
    if not source or not any(cands):
        return None
    if provider is None:
        ps = providers(code, gloss)
        provider = ps[0] if ps else None
    elif provider not in providers(code, gloss):
        provider = None
    if not provider:
        return None
    real = [x for x in cands if x]
    if whole:
        got = _raw(code, gloss, provider, [(source, x) for x in real], True, cancel)
        if got is None:
            return None
        return [(got[(source, x)][0] / max(1, got[(source, x)][1])) if x else None for x in cands]
    pairs = [(source, x) for x in real] + [("", x) for x in real]
    got = _raw(code, gloss, provider, pairs, False, cancel)
    if got is None:
        return None
    out = []
    for x in cands:
        if not x:
            out.append(None)
            continue
        (lp, n), (lp0, _n0) = got[(source, x)], got[("", x)]
        out.append((lp - lp0) / max(1, n))
    return out


# ================================================================ 6.M 1b: the translation asked for chunk by chunk
#
#   glossscore.segmented(code, gloss, sentence, cuts, provider=None, sign=None)  # [piece per chunk] or None
#   glossscore.grown(code, gloss, sentence, cuts, provider=None, only=None)      # [piece or None per chunk]
#   glossscore.windowed(code, gloss, sentence, cuts, provider=None, only=None)   # [piece or None per chunk]
#   glossscore.keeps(code, gloss, sentence, translation, reshaped, provider=None)  # {"ok", "margin", "near"} or None
#
# SEGMENTED: the source given to the translator with its chunk boundaries marked by a SIGN it carries through
# (SIGNS); where the answer holds exactly as many pieces as the source has chunks, it is the translation cut chunk by
# chunk, each piece translated with the whole sentence in view.  The sign each translator keeps most often is pinned
# in the provider's own module (PROVIDER["segment_sign"]); "bar" where it says none.
# GROWN: the source's growing beginnings translated one after the other (chunks 1..k); chunk k's piece is what the
# answer for 1..k gained over the answer for 1..k-1 (the words the edit alignment of the two finds new).
# WINDOWED: each chunk with its two neighbours (L M R) against the neighbours alone (L R); the piece is what M added.
# Each text is ONE request to the provider's own module (never cut into sentences: a marked text must stay whole),
# kept in this module's file (table `seg`).
#
# KEEPS, the meaning check for every reshaping (core, models and this module call it): the reshaped translation
# scored by the translator given the source, as a whole translation, against the translator's own answer scored the
# same way; `margin` = own - reshaped (per piece); ok where the sentence model finds the two near (>= MEANING_NEAR)
# and the margin is within MEANING_MARGIN.  With no sentence model installed ok is None: the translator's score alone
# does not tell a reshaping that keeps the meaning from one that does not (measured), so the caller keeps none.
# A reshaping that fails is thrown away whole.

import re as _re

SIGNS = ("bar", "slash", "dbar", "bullet", "number", "line", "quote")
MEANING_NEAR = 0.96             # measured (turn 13): 15 of 16 reshapings two readers called the same meaning pass, 1 of 22
                                # called different; the sentence model's near is what tells meaning
MEANING_MARGIN = 1.0            # the translator's score, a wide guard only: alone it does not tell meaning (at 0.25 it
                                # passed 12 of 16 "same" and 12 of 22 "different")
_SEP = {"bar": "|", "slash": "/", "dbar": "||", "bullet": "•"}


def mark(pieces, sign):
    """The chunks' texts joined with the sign."""
    pieces = [p.strip() for p in pieces]
    if sign in _SEP:
        return (" %s " % _SEP[sign]).join(pieces)
    if sign == "number":
        return " ".join("[%d] %s" % (k + 1, p) for k, p in enumerate(pieces))
    if sign == "line":
        return "\n".join(pieces)
    if sign == "quote":
        return " ".join('"%s"' % p for p in pieces)
    raise ValueError("no such sign")


def unmark(answer, n, sign):
    """The answer cut back into n pieces where it kept the sign exactly, else None."""
    a = (answer or "").strip()
    if not a:
        return None
    if sign in _SEP:
        s = _SEP[sign]
        parts = [p for p in (_re.split(r"\s*\|\|\s*", a) if sign == "dbar" else
                             _re.split(r"\s*(?<!\|)\|(?!\|)\s*" if sign == "bar" else r"\s*%s\s*" % _re.escape(s), a))]
    elif sign == "number":
        got = _re.split(r"\s*\[(\d+)\]\s*", a)
        if got[0].strip() or len(got) != 2 * n + 1 or [int(x) for x in got[1::2]] != list(range(1, n + 1)):
            return None
        parts = got[2::2]
    elif sign == "line":
        parts = a.split("\n")
    elif sign == "quote":
        parts = _re.findall(r"[\"“”«»]([^\"“”«»]*)[\"“”«»]", a)
        rest = _re.sub(r"[\"“”«»][^\"“”«»]*[\"“”«»]", "", a)
        if _re.search(r"[^\W_]", rest):
            return None             # words outside the quotes: not cut chunk by chunk
    else:
        raise ValueError("no such sign")
    parts = [p.strip() for p in parts]
    if len(parts) != n or not all(_re.search(r"[^\W_]", p) for p in parts):
        return None
    return parts


def _seg_conn(code, gloss):
    c = _conn(code, gloss)
    with _LOCK:
        c.execute("CREATE TABLE IF NOT EXISTS seg (provider TEXT NOT NULL, src TEXT NOT NULL, dst TEXT NOT NULL, "
                  "PRIMARY KEY (provider, src))")
    return c


def _pick_provider(code, gloss, provider):
    ps = providers(code, gloss)
    if provider is None:
        return ps[0] if ps else None
    return provider if provider in ps else None


def ask_whole(code, gloss, texts, provider, cancel=None):
    """Each text translated as ONE request (never cut into sentences), kept; [str] ('' for a failure), or None."""
    m = _module(provider)
    if m is None:
        return None
    c = _seg_conn(code, gloss)
    have = {}
    for t in dict.fromkeys(texts):
        row = c.execute("SELECT dst FROM seg WHERE provider = ? AND src = ?", (provider, t)).fetchone()
        if row:
            have[t] = row[0]
    todo = [t for t in dict.fromkeys(texts) if t not in have and t.strip()]
    a = _base(code)
    for k in range(0, len(todo), 16):
        if cancel is not None and cancel():
            return None
        part = todo[k:k + 16]
        try:
            got = [str(x or "") for x in m.translate(a, gloss, part)]
        except Exception:               # noqa: BLE001
            got = [""] * len(part)
        with _LOCK:
            c.executemany("INSERT OR REPLACE INTO seg (provider, src, dst) VALUES (?, ?, ?)",
                          [(provider, s, d) for s, d in zip(part, got)])
            c.commit()
        have.update(zip(part, got))
    return [have.get(t, "") for t in texts]


def _texts(sentence, cuts):
    return [sentence[a:b] for a, b in cuts]


def segmented(code, gloss, sentence, cuts, provider=None, sign=None, cancel=None):
    """The translation's pieces, one per chunk (cuts: [[start, end]] of the sentence), asked for directly with the
    chunk boundaries marked; None where the sign did not come back exactly, or nothing can be asked."""
    pid = _pick_provider(code, gloss, provider)
    if not pid or not cuts:
        return None
    if sign is None:
        sign = (_module(pid).PROVIDER.get("segment_sign") or "bar")
    if len(cuts) == 1:
        got = ask_whole(code, gloss, [sentence], pid, cancel)
        return [got[0].strip()] if got and got[0].strip() else None
    got = ask_whole(code, gloss, [mark(_texts(sentence, cuts), sign)], pid, cancel)
    return unmark(got[0], len(cuts), sign) if got else None


def _gained(before, after):
    """The words of `after` the edit alignment with `before` finds new, in order, as one piece (or '')."""
    import difflib
    b, a = before.split(), after.split()
    fold = lambda ws: [_re.sub(r"[^\w']", "", w.casefold()) for w in ws]
    sm = difflib.SequenceMatcher(None, fold(b), fold(a), autojunk=False)
    out = []
    for op, _i1, _i2, j1, j2 in sm.get_opcodes():
        if op in ("insert", "replace"):
            out.extend(a[j1:j2])
    return " ".join(out).strip(" ,;:")


def grown(code, gloss, sentence, cuts, provider=None, only=None, cancel=None):
    """Chunk k's piece as what the translation of chunks 1..k gained over that of 1..k-1; [piece or None]."""
    pid = _pick_provider(code, gloss, provider)
    if not pid or not cuts:
        return None
    t = _texts(sentence, cuts)
    want = sorted(set(range(len(cuts)) if only is None else only))
    need = sorted({k for j in want for k in (j, j - 1) if k >= 0})
    srcs = {k: " ".join(t[:k + 1]) for k in need}
    got = ask_whole(code, gloss, [srcs[k] for k in need], pid, cancel)
    if got is None:
        return None
    ans = dict(zip(need, got))
    return [(_gained(ans.get(j - 1, "") if j else "", ans[j]) or None) if j in want else None
            for j in range(len(cuts))]


def windowed(code, gloss, sentence, cuts, provider=None, only=None, cancel=None):
    """Chunk j's piece as what it added between its neighbours: L M R against L R; [piece or None]."""
    pid = _pick_provider(code, gloss, provider)
    if not pid or not cuts:
        return None
    t = _texts(sentence, cuts)
    want = sorted(set(range(len(cuts)) if only is None else only))
    asks = []
    for j in want:
        L, R = (t[j - 1] if j else ""), (t[j + 1] if j + 1 < len(t) else "")
        asks.append((" ".join(x for x in (L, t[j], R) if x), " ".join(x for x in (L, R) if x)))
    got = ask_whole(code, gloss, [x for pair in asks for x in pair], pid, cancel)
    if got is None:
        return None
    out = [None] * len(cuts)
    for k, j in enumerate(want):
        full, rest = got[2 * k], got[2 * k + 1]
        out[j] = (_gained(rest, full) if asks[k][1] else full.strip()) or None
    return out


_NEAR = {}


def _near_model(gloss):
    """One open sentence model per process (glossmodel.sentence), or None; closed by close_all().  Only an open
    model is kept: a None is asked again (a few file checks), so a model installed from Settings while the server
    runs is seen at the next score, not after a restart."""
    if _NEAR.get(gloss) is None:
        try:
            import glossmodel
            m = glossmodel.sentence(gloss)
        except Exception:               # noqa: BLE001
            m = None
        if m is None:
            return None
        _NEAR[gloss] = m
    return _NEAR[gloss]


def keeps(code, gloss, sentence, translation, reshaped, provider=None, cancel=None):
    """Does the reshaped translation keep the meaning of the translator's own?  {"ok", "margin", "near"}, or None
    where no translator here can score; ok None where no sentence model is installed (keep nothing then).  margin = own - reshaped, each scored as a whole translation of the sentence."""
    pid = _pick_provider(code, gloss, provider)
    if not pid or not (translation or "").strip() or not (reshaped or "").strip():
        return None
    got = score(code, gloss, sentence, [translation, reshaped], provider=pid, whole=True, cancel=cancel)
    if got is None or None in got:
        return None
    margin = got[0] - got[1]
    near = None
    try:
        m = _near_model(gloss)
        if m is not None:
            near = float(m.near(translation, [reshaped])[0])
    except Exception:                   # noqa: BLE001  no sentence model: the score alone
        near = None
    ok = None if near is None else (margin <= MEANING_MARGIN and near >= MEANING_NEAR)
    return {"ok": ok, "margin": round(margin, 4), "near": None if near is None else round(near, 4)}


# ================================================================ 6.M 2: the translator as an aligner
#
#   glossscore.attribute(code, gloss, sentence, chunks, translation, tspans=None, provider=None)
#       -> {"strength": [[s for each chunk] for each translation word], "unexpressed": [chunk indexes]} or None
#   glossscore.falls(code, gloss, sentence, chunks, translation, tspans=None, provider=None, filler=None)
#       -> [[fall for each chunk] for each translation word] or None: the measure underneath
#
# HOW.  The fixed translation is scored piece by piece by the translator (CTranslate2's score_batch gives the
# log-probability of every target piece: lib/ct2worker.py's "per_piece"), given the whole source sentence, and again
# given the source with one chunk taken out (or put in its place a FILLER), one scoring per chunk, all of a sentence
# in ONE ask.  A translation word's fall for chunk j is the sum, over its pieces, of log p(piece | sentence) -
# log p(piece | sentence without j): how much less likely the word becomes once the chunk is gone.  The words that
# fall most for a chunk are that chunk's.
# STRENGTH.  Per translation word: its falls, each against the mean of the other chunks' falls where RELATIVE (a word
# every removal disturbs is nobody's), floored at 0; a word whose top fall is under ATTRIBUTE_FALL is nobody's (all 0);
# else each chunk's fall divided by the top one (the chunk it falls most for 1.0).  A chunk no word reaches
# ATTRIBUTE_STRONG for, or none of whose falls reaches UNEXPRESSED_FALL, is "unexpressed": the translation does not
# say it (its strengths are left as they are; the caller weighs the two).
# The chunks are core's spans [[start, end]] of the sentence; the words those glosstranslate.words gives (tspans).
# With no translator that scores here: None.

# Measured on core's working samples at 60d8f1e5 (TODOs/IMPLEMENTED-a0.8.7-sound.md turn 13 (2)): the filler and
# the relative fall agree with a span's content words most often (or within one chunk of the best) in every pair.
ATTRIBUTE_FALL = 1.0            # the least fall (log-probability, summed over a word's pieces) that makes a word anyone's
ATTRIBUTE_STRONG = 0.5          # the strength from which a word is the chunk's (core's ALIGN_STRONG)
ATTRIBUTE_FILLER = "…"          # put in the chunk's place (None: the chunk taken out)
ATTRIBUTE_RELATIVE = True       # each fall against the mean of the other chunks' falls
UNEXPRESSED_FALL = 2.5          # a chunk whose top (relative) fall is under this is "unexpressed" (its strengths stay as
                                # they are: the verdict is a separate one).  Measured (turn 13 (2b)): of 60 chunks whose
                                # span was refused as "the translation drops or merges the chunk's word", 7 are truly
                                # gone from the translation by my reading: 5 are said unexpressed (at 0: 1); 6 of the 53
                                # expressed are said unexpressed too; and 1-6 of the span chunks a pair


def _piece_conn(code, gloss):
    c = _conn(code, gloss)
    with _LOCK:
        c.execute("CREATE TABLE IF NOT EXISTS piece (provider TEXT NOT NULL, src TEXT NOT NULL, dst TEXT NOT NULL, "
                  "lps TEXT NOT NULL, places TEXT NOT NULL, PRIMARY KEY (provider, src, dst))")
    return c


def _pieces(code, gloss, pid, sources, target, cancel=None):
    """[(log p per piece, [(start, end)] per piece)] of `target` for each source, kept; None on a failure."""
    import json as _json
    m = _module(pid)
    if m is None:
        return None
    c = _piece_conn(code, gloss)
    have = {}
    for s in dict.fromkeys(sources):
        row = c.execute("SELECT lps, places FROM piece WHERE provider = ? AND src = ? AND dst = ?",
                        (pid, s, target)).fetchone()
        if row:
            have[s] = (_json.loads(row[0]), [tuple(x) for x in _json.loads(row[1])])
    todo = [s for s in dict.fromkeys(sources) if s not in have]
    for k in range(0, len(todo), BATCH):
        if cancel is not None and cancel():
            return None
        part = todo[k:k + BATCH]
        try:
            got = m.score(_base(code), gloss, [(s, target) for s in part], eos=False, per_piece=True)
        except Exception:               # noqa: BLE001  a witness that fails says nothing
            return None
        ASKED["asks"] += 1
        with _LOCK:
            for s, g in zip(part, got):
                have[s] = (list(g[2]), [tuple(x) for x in g[3]])
                c.execute("INSERT OR REPLACE INTO piece (provider, src, dst, lps, places) VALUES (?, ?, ?, ?, ?)",
                          (pid, s, target, _json.dumps(g[2]), _json.dumps(g[3])))
            c.commit()
    return [have[s] for s in sources]


def _without(sentence, chunks, j, filler):
    a, b = chunks[j]
    return " ".join((sentence[:a] + ("" if filler is None else " %s " % filler) + sentence[b:]).split())


def falls(code, gloss, sentence, chunks, translation, tspans=None, provider=None, filler=None, cancel=None):
    """[[fall for each chunk] for each translation word], or None (see above)."""
    if not chunks or not (translation or "").strip() or not (sentence or "").strip():
        return None
    pid = _pick_provider(code, gloss, provider)
    if not pid:
        return None
    if tspans is None:
        import glosstranslate
        tspans = glosstranslate.words(translation)
    if not tspans:
        return None
    sources = [sentence] + [_without(sentence, chunks, j, filler) for j in range(len(chunks))]
    got = _pieces(code, gloss, pid, sources, translation, cancel)
    if got is None:
        return None
    base, places = got[0]
    if len(base) != len(places):
        return None
    out = []
    for a, b in tspans:
        mine = [p for p, (x, y) in enumerate(places) if x < b and a < y]
        out.append([sum(base[p] - got[j + 1][0][p] for p in mine) if mine else 0.0 for j in range(len(chunks))])
    return out


def strengths(fall_rows, relative=None, least=None, strong=None, unexpressed_fall=None):
    """falls() -> {"strength", "unexpressed"} by the rule above (relative / least / strong / unexpressed_fall: the
    module's switches where None)."""
    relative = ATTRIBUTE_RELATIVE if relative is None else relative
    least = ATTRIBUTE_FALL if least is None else least
    strong = ATTRIBUTE_STRONG if strong is None else strong
    ufall = UNEXPRESSED_FALL if unexpressed_fall is None else unexpressed_fall
    n = len(fall_rows[0]) if fall_rows else 0
    rel = []
    for f in fall_rows:
        if relative and n > 1:
            f = [x - (sum(f) - x) / (n - 1) for x in f]
        rel.append([max(0.0, x) for x in f])
    gone = {j for j in range(n) if max([r[j] for r in rel] or [0.0]) < ufall}
    rows = []
    for f in rel:
        top = max(f) if f else 0.0
        rows.append([0.0] * n if top < least else [round(x / top, 4) for x in f])
    unexpressed = [j for j in range(n) if j in gone or not any(r[j] >= strong for r in rows)]
    return {"strength": rows, "unexpressed": unexpressed}


def attribute(code, gloss, sentence, chunks, translation, tspans=None, provider=None, cancel=None):
    """Which chunk each translation word is from, by leaving the chunk out: core's aligner plug-in (see above)."""
    f = falls(code, gloss, sentence, chunks, translation, tspans, provider, ATTRIBUTE_FILLER, cancel)
    return None if f is None else strengths(f)


# ================================================================ 6.M 3: a cut that gives each chunk a clean piece
#
#   glossscore.cuts(code, gloss, sentence, units, translation, provider=None, tspans=None)
#       -> {"chunks": [[start, end]], "texts", "words": [n per chunk], "clean": [bool], "pieces": [[a, b] or None],
#           "clean_words", "all_words", "atoms", "candidates"} or None
#   glossscore.clean_share(code, gloss, sentence, chunks, translation, provider=None, tspans=None)
#       -> [(clean, piece)] for chunks given (the shelf's), by the same rule
#
# CLEAN.  A chunk is clean where the translation words attribute gives it (strength >= ATTRIBUTE_STRONG) lie in one
# run of the translation that no other chunk claims a word of (a word nobody claims, an article, may sit inside):
# that run is then the chunk's piece of the translation, its gloss.  Where a chunk's piece is clean the gloss reads at
# the level of the owner's own books (STATE round 60: 38 such chunks, none wrong); the rest is composed or written.
# THE ATOMS.  The smallest groups units allow (`units` is glossunits.read's answer): a word, a unit of the layer
# "lexical" or "word" (a compound verb, a word written in two), and a "phrase" unit (an ezafe group, a verb group) of
# at most CUT_MAX_WORDS words: a boundary is never inside one.
# HOW.  Every run of atoms of at most CUT_MAX_WORDS words is a candidate chunk, and attribute's falls are asked for
# all of them at once (one ask: the sentence with each candidate put out).  A chunk's falls do not depend on the
# other chunks, so attribute's answer for ANY grouping is then exact and free (its columns, through strengths()):
# the grouping is searched on that.  Each chunk scores its words if clean, minus CUT_CHUNK_COST (more cost, longer
# chunks), and a chunk that is not clean pays CUT_DIRTY_JOIN for every atom beyond its first (it stays as small as
# the units allow, so the damage is one chunk, not two).  The search: from the atoms, and from the dynamic
# programme on the atoms' own claims, the best single move (join two chunks, split one, move a boundary by an atom)
# while one gains.  `provider` a list (both translators): clean only where every one gives the chunk the same clean
# run.  What it returns ("clean", "pieces") is attribute's answer for the chosen chunks, as chunks.
# MEASURED (TODOs/IMPLEMENTED-a0.8.7-sound.md turn 14), books only, quickmt: the share of words in clean chunks
# rises from the shelf's cut to this one (fa-en 57 -> 90 %, tr-en 62 -> 94 %, the mean length held), but read blind
# the pieces of chunks cut to be clean are wrong 30 % (fa-en) and 20 % (tr-en), against 10 % and 15 % for clean
# chunks of the shelf's cut: choosing the cut fits the signal, and clean stops meaning right.  At its best (turn
# 15): NLLB alone 23 % / 28 % wrong, the better translator per sentence 29 % / 36 %; BOTH translators giving the
# same clean run 14 % (fa-en, 72 % of words; its shelf-cut control 15 %) / 25 % (tr-en, 89 %; control 15 %).
# Not wired: in fa-en the agreed form reads like the control, which is itself not the level of core's agreed spans.
CUT_MAX_WORDS = 5
CUT_CHUNK_COST = 0.5
CUT_DIRTY_JOIN = 1.0


def _atoms(units):
    """[(first word, last word)] in order: the words joined by the units a boundary may not cross."""
    words = units.get("words") or []
    n = len(words)
    join = list(range(n))                       # join[i]: the last word i's atom reaches, at least
    for u in units.get("units") or []:
        p = sorted(u.get("pieces") or [])
        if len(p) < 2:
            continue
        if u.get("layer") == "phrase" and p[-1] - p[0] + 1 > CUT_MAX_WORDS:
            continue
        for i in range(p[0], p[-1] + 1):
            join[i] = max(join[i], p[-1])
    out, i = [], 0
    while i < n:
        j = join[i]
        k = i
        while k <= j:                           # a unit inside reaching further stretches the atom
            j = max(j, join[k])
            k += 1
        out.append((i, j))
        i = j + 1
    return out


def _span(sentence, words, f, l):
    """The characters of words f..l as a chunk: from the space after word f-1 to the space after word l (a word's
    punctuation stays with it; an opening quote goes with the next word), trimmed."""
    if f == 0:
        a = 0
    else:
        end = words[f - 1]["at"] + words[f - 1]["len"]
        sp = sentence.find(" ", end, words[f]["at"])
        a = sp if sp >= 0 else words[f]["at"]
    if l + 1 >= len(words):
        b = len(sentence)
    else:
        end = words[l]["at"] + words[l]["len"]
        sp = sentence.find(" ", end, words[l + 1]["at"])
        b = sp if sp >= 0 else words[l + 1]["at"]
    while a < b and sentence[a].isspace():
        a += 1
    while b > a and sentence[b - 1].isspace():
        b -= 1
    return [a, b]


def _claims(att, strong):
    """Per translation word, the set of chunks it is strong for."""
    return [frozenset(j for j, s in enumerate(row) if s >= strong) for row in att["strength"]]


def _clean_run(claims, inside):
    """(first, last) translation word of the run the chunks `inside` claim, where it is clean; else None."""
    mine = [w for w, c in enumerate(claims) if c & inside]
    if not mine:
        return None
    for w in range(mine[0], mine[-1] + 1):
        if claims[w] and not claims[w] <= inside:
            return None
    return mine[0], mine[-1]


def clean_share(code, gloss, sentence, chunks, translation, provider=None, tspans=None, cancel=None):
    """For chunks given (the shelf's): [(clean, piece [a, b] or None)] by the rule above (`provider` a list: clean
    where every translator gives the chunk the same clean run)."""
    if tspans is None:
        import glosstranslate
        tspans = glosstranslate.words(translation)
    per = []
    for pid in (provider if isinstance(provider, (list, tuple)) else [provider]):
        att = attribute(code, gloss, sentence, chunks, translation, tspans, pid, cancel)
        if att is None:
            return None
        per.append(_claims(att, ATTRIBUTE_STRONG))
    out = []
    for k in range(len(chunks)):
        got = {_clean_run(claims, frozenset([k])) for claims in per}
        r = got.pop() if len(got) == 1 else None
        out.append((r is not None, None if r is None else [tspans[r[0]][0], tspans[r[1]][1]]))
    return out


def cuts(code, gloss, sentence, units, translation, provider=None, tspans=None, cost=None, dirty=None,
         max_words=None, cancel=None):
    """The grouping of a sentence's units into chunks whose pieces of the translation are clean (see above)."""
    cost = CUT_CHUNK_COST if cost is None else cost
    dirty = CUT_DIRTY_JOIN if dirty is None else dirty
    most = CUT_MAX_WORDS if max_words is None else max_words
    words = (units or {}).get("words") or []
    if not words or not (translation or "").strip():
        return None
    if tspans is None:
        import glosstranslate
        tspans = glosstranslate.words(translation)
    atoms = _atoms(units)
    m = len(atoms)
    size = [l - f + 1 for f, l in atoms]
    cand = {}                                   # (first atom, end atom) -> column
    for i in range(m):
        n = 0
        for j in range(i + 1, m + 1):
            n += size[j - 1]
            if n > most and j > i + 1:
                break
            cand[(i, j)] = len(cand)
    spans = [None] * len(cand)
    for (i, j), c in cand.items():
        spans[c] = _span(sentence, words, atoms[i][0], atoms[j - 1][1])
    several = isinstance(provider, (list, tuple))
    table = []
    for pid in (provider if several else [provider]):
        rows = falls(code, gloss, sentence, spans, translation, tspans, pid, ATTRIBUTE_FILLER, cancel)
        if rows is None:
            return None
        table.append(rows)

    def agreed(cols, inside):
        """The run every translator gives the chunks `inside` (columns cols), where all give the same clean one."""
        got = {_clean_run(_claims(strengths([[r[c] for c in cols] for r in rows]), ATTRIBUTE_STRONG), inside)
               for rows in table}
        return got.pop() if len(got) == 1 else None

    def judge(bounds):
        """bounds [0, .., m] -> (score, runs per chunk)."""
        cols = [cand[(bounds[k], bounds[k + 1])] for k in range(len(bounds) - 1)]
        per = [_claims(strengths([[r[c] for c in cols] for r in rows]), ATTRIBUTE_STRONG) for rows in table]
        runs, score = [], 0.0
        for k in range(len(cols)):
            got = {_clean_run(claims, frozenset([k])) for claims in per}
            r = got.pop() if len(got) == 1 else None
            runs.append(r)
            i, j = bounds[k], bounds[k + 1]
            score += (sum(size[i:j]) if r is not None else -dirty * (j - i - 1)) - cost
        return score, runs

    def ok(bounds):
        return all((bounds[k], bounds[k + 1]) in cand for k in range(len(bounds) - 1))

    # the dynamic programme on the atoms' own claims, a start for the search
    acols = [cand[(i, i + 1)] for i in range(m)]
    best = [0.0] + [float("-inf")] * m
    back = [0] * (m + 1)
    for j in range(1, m + 1):
        for i in range(j - 1, -1, -1):
            if (i, j) not in cand:
                break
            run = agreed(acols, frozenset(range(i, j)))
            sc = (sum(size[i:j]) if run is not None else -dirty * (j - i - 1)) - cost
            if best[i] + sc > best[j]:
                best[j], back[j] = best[i] + sc, i
    dp, j = [m], m
    while j > 0:
        j = back[j]
        dp.append(j)
    starts = [list(range(m + 1)), dp[::-1]]
    top = None
    for b in starts:
        cur = judge(b)[0]
        while True:
            moves = []
            inner = set(b[1:-1])
            for x in range(1, m):
                nb = sorted(inner ^ {x})
                moves.append([0] + nb + [m])
                if x in inner:
                    for y in (x - 1, x + 1):
                        if 0 < y < m and y not in inner:
                            moves.append([0] + sorted((inner - {x}) | {y}) + [m])
            gain = None
            for nb in moves:
                if ok(nb):
                    sc = judge(nb)[0]
                    if sc > cur + 1e-9 and (gain is None or sc > gain[0]):
                        gain = (sc, nb)
            if gain is None:
                break
            cur, b = gain
        if top is None or cur > top[0]:
            top = (cur, b)
    b = top[1]
    _, runs = judge(b)
    groups = [(atoms[b[k]][0], atoms[b[k + 1] - 1][1]) for k in range(len(b) - 1)]
    chunks = [spans[cand[(b[k], b[k + 1])]] for k in range(len(b) - 1)]
    nwords = [l - f + 1 for f, l in groups]
    pieces = [None if r is None else [tspans[r[0]][0], tspans[r[1]][1]] for r in runs]
    return {"chunks": chunks, "texts": [sentence[x:y] for x, y in chunks], "words": nwords,
            "clean": [r is not None for r in runs], "pieces": pieces,
            "clean_words": sum(n for n, r in zip(nwords, runs) if r is not None), "all_words": sum(nwords),
            "atoms": m, "candidates": len(cand)}


# ================================================================ 6.M 1b: the swap
#
#   glossscore.swap(code, gloss, sentence, translation, chunks, j, equivalents, tspans=None, provider=None)
#       -> {"translation", "piece", "word", "place", "margin", "keeps"} where the translator accepts one of the
#          chunk's listed equivalents in the translation, or {"accepted": False, "why": ...}, or None (cannot here)
#
# WHERE.  The translation words `places` names (the unit's links to words no dictionary lists for it), else chunk
# j's places in the translation: each content word attribute gives it (strength >= 0.5) is a place to
# put an equivalent INSTEAD; where it gives none (the translation dropped the chunk's word), the gaps between the last
# word of the chunk before and the first word of the chunk after are places to put one IN (at most SWAP_GAPS).
# WHAT.  Each listed equivalent's content word (the first SWAP_EQUIVALENTS of `equivalents`, the chooser's order), in
# each of its forms (the learner's language's own dictionary's form table; no guessed endings), at most SWAP_FORMS.
# ACCEPTED.  Every swapped translation is scored by the translator as a whole translation of the sentence (one ask
# for the chunk), the best one against the translator's own: accepted where it falls behind by at most SWAP_MARGIN
# a piece AND keeps() says the meaning stayed (the sentence model near); a reshaping that fails is thrown away whole.
# THE PIECE.  The chunk's words in the swapped translation by attribute (the run from the first to the last word of
# strength >= 0.5), the dictionary's word among them: the dictionary and the translator then agree.

# MEASURED (TODOs/IMPLEMENTED-a0.8.7-sound.md turn 13 (3)), on the chunks composed without a writing model: the
# swap's piece reads WORSE than the composed gloss in fa-en and tr-en and worse than the translation's own words
# (attribute's piece) everywhere: not to be wired.  Kept for a better form-and-place finder.
SWAP_MARGIN = 0.15
SWAP_EQUIVALENTS = 3
SWAP_FORMS = 8
SWAP_GAPS = 4


def forms(gloss, word):
    """A content word of the learner's language and the forms its own dictionary's form table lists, the word first
    (no guessed endings: a form the table lacks is never written)."""
    w = (word or "").strip()
    if not w:
        return []
    out = [w]
    try:
        import glossing
        if gloss == "en":
            for want in ({"past"}, {"plural"}, {"present", "third-person", "singular"}, {"present", "participle"},
                         {"past", "participle"}):
                for pos in ("verb", "noun"):
                    f = glossing._form(gloss, w, pos, want, default=None)
                    if f and f not in out:
                        out.append(f)
        else:
            import lookup
            c = lookup._conn(gloss)
            if c is not None:
                for (f,) in c.execute("SELECT f.form FROM form f JOIN entry e ON e.id = f.entry_id WHERE "
                                      "e.headword = ? AND f.note NOT LIKE '%auxiliary%' LIMIT 200", (w,)):
                    if f and " " not in f and f not in out:
                        out.append(f)
    except Exception:                   # noqa: BLE001
        pass
    return out[:SWAP_FORMS]


def _content_word(gloss, text):
    try:
        import glossing
        got = glossing._content(gloss, text)
    except Exception:                   # noqa: BLE001
        got = [x for x in _re.findall(r"[^\W_]+", (text or "").casefold())]
    return got[-1] if len(got) == 1 else (got[0] if got else None)


def _stopwords(gloss):
    try:
        import glossing
        return glossing._stop(gloss)
    except Exception:                   # noqa: BLE001
        return set()


def _run(text, tspans, strength, j, strong):
    ks = [k for k, row in enumerate(strength) if row[j] >= strong]
    if not ks:
        return ""
    return text[tspans[min(ks)][0]:tspans[max(ks)][1]]


def swap(code, gloss, sentence, translation, chunks, j, equivalents, tspans=None, provider=None, places=None,
         cancel=None):
    """See above.  `places`: the translation word indexes to put the equivalents in (a unit's linked words, the ones
    no dictionary lists for it); None: the chunk's words by attribute, or the gaps where it has none."""
    pid = _pick_provider(code, gloss, provider)
    if not pid or not (translation or "").strip() or not chunks or not 0 <= j < len(chunks):
        return None
    import glosstranslate
    tspans = tspans if tspans is not None else glosstranslate.words(translation)
    at = attribute(code, gloss, sentence, chunks, translation, tspans, provider=pid, cancel=cancel)
    if at is None:
        return None
    stop = _stopwords(gloss)
    st = at["strength"]
    mine = [k for k, row in enumerate(st) if row[j] >= ATTRIBUTE_STRONG
            and translation[tspans[k][0]:tspans[k][1]].casefold() not in stop]
    if places:
        mine = [k for k in places if 0 <= k < len(tspans)
                and translation[tspans[k][0]:tspans[k][1]].casefold() not in stop]
    if mine:
        places = [tuple(tspans[k]) for k in mine]
    else:
        before = [k for k, row in enumerate(st) if any(row[i] >= ATTRIBUTE_STRONG for i in range(j))]
        after = [k for k, row in enumerate(st) if any(row[i] >= ATTRIBUTE_STRONG for i in range(j + 1, len(chunks)))]
        lo = max(before) + 1 if before else 0
        hi = min(after) if after else len(tspans)
        if hi < lo:
            lo, hi = hi, lo
        gaps = [tspans[k][0] for k in range(lo, min(hi, len(tspans)) + 1) if k < len(tspans)]
        if hi >= len(tspans):
            gaps.append(len(translation.rstrip(" .!?;:\"”’»")))
        places = [(g, g) for g in dict.fromkeys(gaps)][:SWAP_GAPS]
    words = []
    for e in (equivalents or [])[:SWAP_EQUIVALENTS]:
        w = _content_word(gloss, e)
        if w and w not in words:
            words.append(w)
    texts, how = [], []
    for a, b in places:
        here = translation[a:b].casefold()
        for w in words:
            for f in forms(gloss, w):
                if f.casefold() == here:
                    continue
                t = translation[:a] + (f if a < b else f + " ") + translation[b:]
                t = " ".join(t.split())
                texts.append(t)
                how.append((f, (a, b)))
    if not texts:
        return {"accepted": False, "why": "no equivalent to put in"}
    got = score(code, gloss, sentence, [translation] + texts, provider=pid, whole=True, cancel=cancel)
    if got is None or got[0] is None:
        return None
    best = max(range(len(texts)), key=lambda k: got[k + 1] if got[k + 1] is not None else -1e9)
    margin = got[0] - got[best + 1]
    if margin > SWAP_MARGIN:
        return {"accepted": False, "why": "the translator accepts none", "margin": round(margin, 4),
                "best": texts[best]}
    new = texts[best]
    k = keeps(code, gloss, sentence, translation, new, provider=pid, cancel=cancel)
    if not k or not k["ok"]:
        return {"accepted": False, "why": "the meaning moved", "margin": round(margin, 4), "keeps": k, "best": new}
    nsp = glosstranslate.words(new)
    at2 = attribute(code, gloss, sentence, chunks, new, nsp, provider=pid, cancel=cancel)
    piece = _run(new, nsp, at2["strength"], j, ATTRIBUTE_STRONG) if at2 else ""
    word = how[best][0]
    if word.casefold() not in piece.casefold():
        piece = word if not piece else piece
    return {"translation": new, "piece": piece, "word": word, "place": list(how[best][1]),
            "margin": round(margin, 4), "keeps": k}
