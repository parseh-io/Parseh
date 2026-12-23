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
