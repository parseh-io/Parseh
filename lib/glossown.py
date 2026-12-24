#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE CHUNK SAID ON ITS OWN BY THE TRANSLATOR, IN THE SENTENCE'S SENSE (a0.8.7 lane `own`, the brief's section 6).

    glossown.wanted(code, gloss, chunk)                                    # does a chunk ask for its own line?
    glossown.candidates(code, gloss, sentence, chunks, j, translations=None, shares=None, providers=None)
        -> {"j", "candidates": [{"text", "way", "by", "rank", "score", "agree", "in_place", "evidence"}],
            "pick": index or None, "why": "..."}  or None (no translator here, the switch off, a stop)
    glossown.sentence(code, gloss, sentence, chunks, wanted, translations=None, shares=None)   # {j: candidates(...)}

WHAT IT IS FOR.  A chunk whose share of the sentence's translation (lane A's division; the span lane's piece) is
only usable, or which the translation does not say, and English as the text, where no writing model serves: the
translator is asked for THE CHUNK ITSELF, in the sense the sentence gives it, and its answers are candidates for the
judgement (core's chooser), each with its evidence.  It never writes a line by itself.

THE WAYS (each one ask of the translators' door, lib/ct2worker.py's "hypotheses" and "prefix_text"):
  * "mark": the sentence with the chunk between two signs (MARK), the part between the signs found again in the
    answer; where the signs do not come back exactly once each, nothing.
  * "sentfp": the source cut after the chunk, the answer forced to begin with the translation of the sentence before
    the chunk: what the translator says next is the chunk, with what came before already said.  An empty answer (the
    beginning's translation already said the chunk: a verb-final sentence) is nothing.
  * "clausefp": the same within the chunk's clause (the chunks back to the last one that ends in a stop mark); a
    chunk that opens its clause is asked alone.
  * "alone": the chunk alone.  Several answers of the beam (HYPOTHESES) for every way but "mark".
Which ways a pair asks, and in which order its candidates are trusted, is data measured per pair (WAYS_BY_PAIR,
with the measure beside it); a pair not measured asks DEFAULT_WAYS.

THE EVIDENCE of each candidate: the way and the translator; its rank in the beam and the model's own score;
`agree`, the share of content words it has in common with the chunk's share of the translation (where a share is
given), words matched on their first AGREE_STEM letters, the gloss language's small words (closed classes, its
commonest words) not counted; `in_place`, the sentence's translation with the share's characters given to the
candidate, scored by the translator as a whole translation, minus the translation's own score (higher likelier; 0
is as likely as the share itself); `consensus`, how many OTHER ways said a candidate with the same content words.

THE PICK (section 3 of the brief: the translation is the meaning; this module repairs or replaces a share, never
overrules a good one): see `choose`.

KEPT.  Every answer in `lexicon/<key>-<gloss>.own.db`, keyed by provider, way, source, forced beginning and the
number of answers; never synced, rebuilt by asking again.  WHERE NO TRANSLATOR RUNS (none installed, the app mode,
the program missing), or RULE_OWN is off: None, and nothing changes.
"""
import json
import os
import re
import sqlite3
import sys
import threading
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages                                                # noqa: E402

# THE SWITCH: off by default; core turns it on where it wires the seam (lane own's hand-over).
RULE_OWN = False
HYPOTHESES = 4                  # answers of the beam asked for each way but "mark"
MARK = ("[", "]")               # the signs around the chunk (measured: kept by both translators most often; « » is
                                # written by German and French text itself and comes back mixed)
WAYS = ("mark", "sentfp", "clausefp", "alone")
DEFAULT_WAYS = WAYS
# (code, gloss) -> the ways asked, in the order trusted.  Measured on the development chunks (lane B's hand-over,
# "the order per pair": quickmt's first answers through choose(), the chunks wanted() names, strict wrong against
# today's line); a pair not here asks DEFAULT_WAYS, which was best or tied in de-en, en-fa, en-tr, it-en, tr-en.
WAYS_BY_PAIR = {
    ("en", "de"): ("mark",),                    # line 16 wrong; mark 8, all four ways 10
    ("en", "fr"): ("mark",),                    # line 13; mark 8, all four 9
    ("en", "es"): ("mark", "alone", "clausefp"),  # line 14; this order 10, all four 12
    ("fr", "en"): (),                           # line 8; every order 8 or 9: no way earns its place
}
STOP_MARK = re.compile(r"[,;:.!?…»”\"—–)\]]\s*$")
IN_PLACE = False                # score each candidate in the share's place (glossscore.score, whole): kept as evidence
                                # when on; measured not to choose better on the development chunks, and it is most of
                                # the time a chunk costs, so off
AGREE_STEM = 5                  # letters a content word is matched on (a word's endings differ between two sayings)
AGREE_MIN = 0.5                 # a candidate agrees with the share from this share of content words in common
_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)
_LOCK = threading.Lock()
_CONNS = {}
ASKED = {"asks": 0}


def _base(code):
    return languages.get_or_default(code).code.split(".")[0]


# ---------------------------------------------------------------- what is asked
def spans(sentence, chunks):
    """[[start, end]] of each chunk text in the sentence, in order (chunks given as texts or as spans)."""
    if chunks and isinstance(chunks[0], (list, tuple)):
        return [list(c) for c in chunks]
    out, at = [], 0
    for c in chunks:
        k = sentence.find(c, at)
        if k < 0:
            raise ValueError("a chunk is not in the sentence")
        out.append([k, k + len(c)])
        at = k + len(c)
    return out


def clause_start(sentence, sp, j):
    """Where chunk j's clause starts: after the last chunk before it that ends in a stop mark."""
    k = j
    while k > 0 and not STOP_MARK.search(sentence[sp[k - 1][0]:sp[k - 1][1]]):
        k -= 1
    return sp[k][0]


def asks(sentence, chunks, j, ways=WAYS):
    """{way: (source, beginning source or None)}: for "sentfp"/"clausefp" the beginning's source is translated first
    and its translation forced as the answer's beginning; "mark"'s source holds the signs; "alone" is the chunk."""
    sp = spans(sentence, chunks)
    a, b = sp[j]
    chunk = sentence[a:b].strip()
    out = {}
    for w in ways:
        if w == "alone":
            out[w] = (chunk, None)
        elif w == "mark":
            out[w] = (sentence[:a] + MARK[0] + sentence[a:b] + MARK[1] + sentence[b:], None)
        elif w == "sentfp":
            before = sentence[:a].strip()
            out[w] = (sentence[:b].strip(), before or None)
        elif w == "clausefp":
            c0 = clause_start(sentence, sp, j)
            before = sentence[c0:a].strip()
            out[w] = (sentence[c0:b].strip(), before or None)
    return out


def unmark(answer, sign=MARK):
    """The part of the answer between the signs, where each came back exactly once and in order; else None."""
    L, R = sign
    t = answer or ""
    if t.count(L) != 1 or t.count(R) != 1:
        return None
    i, k = t.find(L), t.find(R)
    if k < i:
        return None
    got = t[i + 1:k].strip()
    return got if _WORD.search(got) else None


# ---------------------------------------------------------------- agreement
def _fold(w):
    return unicodedata.normalize("NFC", w).casefold().replace("’", "'")


def small_words(gloss):
    """The gloss language's words agreement does not count: glossing's STOP, the language's chunk.json function
    words, and wordpack's glue words."""
    out = set()
    try:
        import glossing
        out |= set(glossing._stop(gloss)) if gloss in glossing.STOP else set()
    except Exception:                   # noqa: BLE001
        pass
    try:
        import chunker
        out |= {_fold(w) for w in chunker._lexicon(gloss)}
    except Exception:                   # noqa: BLE001
        pass
    try:
        import wordpack
        out |= set(wordpack._GLUE.get(gloss, ()))
    except Exception:                   # noqa: BLE001
        pass
    return {_fold(w) for w in out}


def content(text, small=frozenset()):
    """The content words of a text, folded and cut to AGREE_STEM letters, in order."""
    return [_fold(w)[:AGREE_STEM] for w in _WORD.findall(text or "") if _fold(w) not in small]


def agree(text, share, small=frozenset()):
    """The F1 of the content words two sayings have in common (0..1); None where the share has none."""
    a, b = content(text, small), content(share, small)
    if not b:
        return None
    if not a:
        return 0.0
    common = 0
    rest = list(b)
    for w in a:
        if w in rest:
            rest.remove(w)
            common += 1
    if not common:
        return 0.0
    p, r = common / len(a), common / len(b)
    return round(2 * p * r / (p + r), 4)


# The guards on agreement (the two losses traced on the fresh set into English; rules of the mechanism):
# PERSON: a candidate whose subject names another person than the share's subject does not agree (the person is a
#   sure fact of the share: a forced beginning once said "he asked." for the share's "said I asked."); the subject
#   words per gloss language are its table (English: glossspan._SUBJ, the span lane's), none = the rule does not run.
# AGREE_COVER: per gloss language, the share of the share's content words a candidate must keep (a pick "B." passed
#   F1 0.67 against "B. noticed"); measured on the development chunks: into English 0.75 changes no pick, in English
#   as the text it cost en-fa 24 -> 29 and en-tr 23 -> 30, so it is set for English only.
AGREE_COVER = {"en": 0.75}


def _subjects(gloss):
    if gloss == "en":
        try:
            import glossspan
            return glossspan._SUBJ
        except Exception:               # noqa: BLE001
            return {}
    return {}


def _person(text, table):
    for w in _WORD.findall(text or ""):
        p = table.get(w.casefold())
        if p:
            return p[0]
    return None


def agreement(gloss, text, share_texts, small=None):
    """The guarded agreement of a candidate with the shares (the best of them): agree(), set to 0.0 where the
    subject's person differs (PERSON) or too few of the share's content words are kept (AGREE_COVER); None where no
    share has content words."""
    small = small_words(gloss) if small is None else small
    table, cover = _subjects(gloss), AGREE_COVER.get(gloss)
    best = None
    for sh in share_texts:
        a = agree(text, sh, small)
        if a is None:
            continue
        if a > 0 and table:
            p, q = _person(text, table), _person(sh, table)
            if p and q and p != q:
                a = 0.0
        if a > 0 and cover:
            b = content(sh, small)
            rest, common = list(b), 0
            for w in content(text, small):
                if w in rest:
                    rest.remove(w)
                    common += 1
            if common / len(b) < cover:
                a = 0.0
        best = a if best is None else max(best, a)
    return best


# ---------------------------------------------------------------- the door, kept
def path_for(code, gloss):
    import glosslexicon
    return glosslexicon.path_for(code, gloss)[:-3] + ".own.db"


def _conn(code, gloss):
    path = path_for(code, gloss)
    with _LOCK:
        c = _CONNS.get(path)
        if c is not None and os.path.isfile(path):
            return c
        os.makedirs(os.path.dirname(path), exist_ok=True)
        c = sqlite3.connect(path, check_same_thread=False)
        c.execute("PRAGMA synchronous = OFF")
        c.execute("CREATE TABLE IF NOT EXISTS own (provider TEXT NOT NULL, src TEXT NOT NULL, pre TEXT NOT NULL, "
                  "n INTEGER NOT NULL, out TEXT NOT NULL, PRIMARY KEY (provider, src, pre, n))")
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


def _module(pid):
    try:
        import translators
        p = translators.get(pid)
    except Exception:                   # noqa: BLE001
        return None
    return p if p is not None and callable(getattr(p, "translate_n", None)) else None


def providers(code, gloss):
    """The translators that can be asked for several answers code -> gloss here now, the one asked first first."""
    try:
        import glosstranslate
        first = glosstranslate.translator(code, gloss)
        ids = ([first] if first else []) + glosstranslate.others(code, gloss, besides=first)
    except Exception:                   # noqa: BLE001
        return []
    return [i for i in ids if _module(i) is not None]


def ask(code, gloss, pid, sources, n, prefixes=None, cancel=None):
    """[[(text, score)]] per source from provider pid (kept); None where it cannot be asked or failed."""
    m = _module(pid)
    if m is None:
        return None
    prefixes = list(prefixes) if prefixes is not None else [""] * len(sources)
    c = _conn(code, gloss)
    have = {}
    for s, p in zip(sources, prefixes):
        row = c.execute("SELECT out FROM own WHERE provider = ? AND src = ? AND pre = ? AND n = ?",
                        (pid, s, p, n)).fetchone()
        if row:
            have[(s, p)] = [tuple(x) for x in json.loads(row[0])]
    todo = list(dict.fromkeys((s, p) for s, p in zip(sources, prefixes) if (s, p) not in have and s.strip()))
    for k in range(0, len(todo), 16):
        if cancel is not None and cancel():
            return None
        part = todo[k:k + 16]
        try:
            got = m.translate_n(_base(code), gloss, [s for s, _p in part], n, [p for _s, p in part])
        except Exception:               # noqa: BLE001  a translator that fails says nothing
            return None
        ASKED["asks"] += 1
        with _LOCK:
            c.executemany("INSERT OR REPLACE INTO own (provider, src, pre, n, out) VALUES (?, ?, ?, ?, ?)",
                          [(pid, s, p, n, json.dumps(list(g))) for (s, p), g in zip(part, got)])
            c.commit()
        have.update({sp: [tuple(x) for x in g] for sp, g in zip(part, got)})
    return [have.get((s, p), []) for s, p in zip(sources, prefixes)]


# ---------------------------------------------------------------- the candidates
def ways_for(code, gloss):
    return WAYS_BY_PAIR.get((_base(code), gloss), DEFAULT_WAYS)


def said(code, gloss, pid, sentence, chunks, j, ways=None, n=None, cancel=None):
    """[{"text", "way", "by", "rank", "score"}] of provider pid for chunk j: every way's answers (see the head)."""
    ways = ways or ways_for(code, gloss)
    n = n or HYPOTHESES
    q = asks(sentence, chunks, j, ways)
    pres = [p for w, (_s, p) in q.items() if p]
    got = ask(code, gloss, pid, pres, 1, cancel=cancel) if pres else []
    if got is None:
        return None
    pre_tr = {p: (g[0][0] if g else "") for p, g in zip(pres, got)}
    out = []
    plain = [(w, s, pre_tr.get(p, "") if p else "") for w, (s, p) in q.items() if w != "mark"]
    if plain:
        got = ask(code, gloss, pid, [s for _w, s, _p in plain], n, [p for _w, _s, p in plain], cancel)
        if got is None:
            return None
        for (w, _s, _p), hyps in zip(plain, got):
            for r, (t, sc) in enumerate(hyps):
                t = (t or "").strip()
                if _WORD.search(t):
                    out.append({"text": t, "way": w, "by": pid, "rank": r, "score": round(float(sc), 4)})
    if "mark" in q:
        got = ask(code, gloss, pid, [q["mark"][0]], 1, cancel=cancel)
        if got is None:
            return None
        if got[0]:
            t = unmark(got[0][0][0])
            if t:
                out.append({"text": t, "way": "mark", "by": pid, "rank": 0, "score": round(float(got[0][0][1]), 4)})
    return out


def _in_place(code, gloss, pid, sentence, translation, share, texts, cancel=None):
    """{text: in_place} for each text put in the share's characters of the translation, scored whole by pid against
    the translation itself; {} where it cannot be scored."""
    if not translation or not share or not texts:
        return {}
    try:
        import glossscore
    except Exception:                   # noqa: BLE001
        return {}
    a, b = share
    targets = [translation] + [" ".join((translation[:a] + t + translation[b:]).split()) for t in texts]
    got = glossscore.score(code, gloss, sentence, targets, provider=pid, whole=True, cancel=cancel)
    if not got or got[0] is None:
        return {}
    return {t: (None if g is None else round(g - got[0], 4)) for t, g in zip(texts, got[1:])}


def candidates(code, gloss, sentence, chunks, j, translations=None, shares=None, providers_=None, ways=None,
               small=None, cancel=None, force=False):
    """Chunk j's own candidates with their evidence and the pick (see the head).  translations {pid: text}; shares
    {pid: [start, end] or None} in that translation (None: the translation does not say the chunk).  None where
    the switch is off (unless force) or no translator here can be asked."""
    if not RULE_OWN and not force:
        return None
    sp = spans(sentence, chunks)
    if not _WORD.search(sentence[sp[j][0]:sp[j][1]]):
        return None                     # a chunk of marks alone: asked by itself the translator invents a sentence
    pids = list(providers_) if providers_ is not None else providers(code, gloss)
    if not pids:
        return None
    small = small_words(gloss) if small is None else small
    cands = []
    for pid in pids:
        got = said(code, gloss, pid, sentence, chunks, j, ways, cancel=cancel)
        if got is None:
            continue
        cands.extend(got)
    if not cands:
        return None
    translations = translations or {}
    shares = shares or {}
    share_texts = {p: translations[p][s[0]:s[1]] for p, s in shares.items() if s and translations.get(p)}
    texts = list(dict.fromkeys(c["text"] for c in cands))
    places = {}
    for p, s in shares.items():
        if IN_PLACE and s and translations.get(p) and _module(p) is not None:
            places[p] = _in_place(code, gloss, p, sentence, translations[p], s, texts, cancel)
    for c in cands:
        c["agree"] = agreement(gloss, c["text"], list(share_texts.values()), small)
        ips = [v[c["text"]] for v in places.values() if v.get(c["text"]) is not None]
        c["in_place"] = max(ips) if ips else None
        mine = set(content(c["text"], small))
        c["consensus"] = len({o["way"] for o in cands if o["way"] != c["way"] and mine and
                              set(content(o["text"], small)) == mine})
        c["evidence"] = {"share": share_texts or None, "content": sorted(mine)}
    k, why = choose(code, gloss, cands)
    return {"j": j, "candidates": cands, "pick": k, "why": why}


# THE PICK, as measured on the development chunks (lane own's hand-over, tables 2 and 3): the ways in the pair's order
# of trust (ways_for); the first candidate of a way (its beam's first, "mark"'s only) that AGREES with the share
# (agree >= AGREE_MIN, or the share says only small words) is picked; where no share is given (the translation does
# not say the chunk), the first way's candidate whose content words another way also said (consensus >= CONSENSUS)
# is picked.  Nothing is picked otherwise: the chunk keeps the line it has.
CONSENSUS = 1
# Pairs where, when no way agrees, the first answer of "alone" is taken in place of the line (measured on the
# development chunks, quickmt, the chunks wanted() names: en-fa 24 -> 13, en-tr 23 -> 18 wrong; worse in en-de,
# en-es, en-fr, de-en, it-en, tr-en: the hand-over's "else alone" table).
ELSE_ALONE = {("en", "fa"), ("en", "tr")}


def choose(code, gloss, cands):
    """(index of the candidate picked, why) or (None, why)."""
    if not cands:
        return None, "no candidate"
    have_share = any(c.get("agree") is not None or (c.get("evidence") or {}).get("share") for c in cands)
    for w in ways_for(code, gloss):
        firsts = [k for k, c in enumerate(cands) if c["way"] == w and c.get("rank", 0) == 0]
        for k in firsts:
            c = cands[k]
            if have_share:
                if c.get("agree") is None or c["agree"] >= AGREE_MIN:
                    return k, "%s agrees with the share (%s)" % (w, c.get("agree"))
            elif c.get("consensus", 0) >= CONSENSUS:
                return k, "%s, said by %d other way(s); no share" % (w, c["consensus"])
    if (_base(code), gloss) in ELSE_ALONE:
        for k, c in enumerate(cands):
            if c["way"] == "alone" and c.get("rank", 0) == 0:
                return k, "no way agrees; alone (the pair's measured fall-back)"
    return None, "no way's answer agrees with the share" if have_share else "no two ways agree"


def sentence(code, gloss, sentence_, chunks, wanted_, translations=None, shares=None, force=False):
    """{j: candidates(...)} for each chunk index in wanted_ (shares: {j: {pid: span}})."""
    out = {}
    for j in wanted_:
        got = candidates(code, gloss, sentence_, chunks, j, translations, (shares or {}).get(j), force=force)
        if got is not None:
            out[j] = got
    return out


def wanted(code, gloss, chunk):
    """Does a chunk (glossing's chunk record) ask for its own line: English as the text composed word by word, or a
    chunk whose line is no whole share of the translation (composed, or a refused piece recomposed)."""
    frm = (chunk or {}).get("from") or (chunk or {}).get("en_from")
    return frm in ("composed", "part")


# ---------------------------------------------------------------- the seam (core's JOINT, step 2)
# Where own() answers, measured: English as the text (fresh 355, own on top of lane A's share: wrong 26 -> 22 over
# en-fr, en-de, en-es, en-tr, en-it, rising in none).  Into English it reads worse than lane A's share (de-en 4 -> 6,
# es-en 0 -> 2, tr-en 1 -> 6), so there it answers nothing.
OWN_TEXT_CODES = ("en",)
_STOP_IN = re.compile(r"[,;:.!?…»”\"—–)\]](?=\s)")


def pieces(sentence, span):
    """(chunks as spans, j) for a chunk given only as [s, e]: the text before it cut after each stop mark (where the
    sentence's chunks end), so that a clause starts where it would among the real chunks."""
    s, e = span
    out, at = [], 0
    def lead(k):
        while k < len(sentence) and sentence[k].isspace():
            k += 1
        return k
    for m in _STOP_IN.finditer(sentence, 0, s):
        if m.end() > at and sentence[at:m.end()].strip():
            out.append([lead(at), m.end()])
            at = m.end()
    if sentence[at:s].strip():
        out.append([lead(at), s])
    j = len(out)
    out.append([s, e])
    if sentence[e:].strip():
        out.append([e, len(sentence)])
    return out, j


def share_of(proposal, translations):
    """{provider: [start, end]} of lane A's proposal in its translator's text; {} when unexpressed or not found."""
    if not proposal or proposal.get("unexpressed"):
        return {}
    pid, text = proposal.get("provider") or proposal.get("by"), (proposal.get("text") or "").strip()
    tr = (translations or {}).get(pid) or ""
    if not text or not tr:
        return {}
    k = tr.find(text)
    if k < 0:
        k = tr.lower().find(text.lower())
    return {pid: [k, k + len(text)]} if k >= 0 else {}


def own(code, gloss, sentence, span, proposal, translations, words=None, cancel=None):
    """Core's call for a chunk whose share the judgement refused or that is unexpressed (JOINT, step 2).
    -> {"line", "way", "by", "agree", "strength", "why", "candidates"} or None.  `strength` (0..1): the agreement
    with the share where there is one, else the share of the other ways that said the same content words."""
    if not RULE_OWN or _base(code) not in OWN_TEXT_CODES:
        return None
    chunks, j = pieces(sentence, span)
    got = candidates(code, gloss, sentence, chunks, j, translations=translations,
                     shares=share_of(proposal, translations), cancel=cancel)
    if not got or got["pick"] is None:
        return None
    c = got["candidates"][got["pick"]]
    others = max(1, len(ways_for(code, gloss)) - 1)
    strength = c["agree"] if c.get("agree") is not None else min(1.0, c.get("consensus", 0) / others)
    return {"line": c["text"], "way": c["way"], "by": c["by"], "agree": c.get("agree"),
            "strength": round(float(strength), 4), "why": got["why"], "candidates": len(got["candidates"])}
