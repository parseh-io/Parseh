#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TRANSLATION DISTRIBUTED OVER THE CHUNKS (a0.8.7, lane A; TODOs/PROMPT-a0.8.7-the-solution.md section 5).

    glossdistribute.divide(code, gloss, sentence, chunks, translation, provider)      # one translator's division
    glossdistribute.distribute(code, gloss, sentence, chunks, translations)          # both, one proposal per chunk
    glossdistribute.decode(evidence, params)                                        # the search, on numbers only

THE TRANSLATION IS THE MEANING; THIS MODULE SAYS WHICH OF ITS WORDS ARE WHOSE.  Per sentence and per translator ONE
division of the translation among all the sentence's chunks: every translation word goes to one chunk or to none, a
chunk's share may be two stretches, and the order may cross.  It is judged first by models that know both languages:
  * the translator as aligner (glossscore.falls: how much less likely a translation word becomes once the chunk is
    left out of the source; each fall against the other chunks' falls, as glossscore.strengths does);
  * the sentence model's word links (glosstranslate.links, each source word a unit);
  * the other translator's division (a word the other translation also gives the chunk);
and by VOTES (a callable: dictionary senses, grammar tables, forms), which add and never take away.  A word no
dictionary explains is never refused: it stands on the models' evidence.

THE SEARCH (`decode`).  The translation's words in order are labelled, each with a chunk or with "nobody", by the
best path (Viterbi): a word's score for a chunk is its evidence for it; staying on a chunk is free, moving to another
chunk costs `switch`, moving back to an EARLIER chunk costs `cross` more (so a pair whose order crosses, measured from
the data, pays less: per-pair DATA, never a list of languages), a word given to nobody scores `nobody` and the moves
into and out of nobody cost `switch_none`.  A chunk the path never visits, or whose words' best evidence is under
`unexpressed`, is UNEXPRESSED: the translation does not say it.  The search is O(words x chunks^2): microseconds.

WHAT A CHUNK GETS (per translator, `divide`): its share's stretches as character offsets into the translation, the
words as they stand, per word the strength for the chunk, the runner-up chunk and its strength and the link's score,
the share's strength, the verdict "unexpressed", and the translation words given to nobody that touch the share's
edges.  `distribute` keeps both translators' divisions and, per chunk, ONE proposal: the agreed share where the two
say the same content words, else the stronger, with its strength, or "unexpressed" where neither says the chunk.
Making a share stand on its own (a leading conjunction, a clause-end mark, a negation, a person) is the span lane's
judgement (lib/glossspan.py): this module hands it the shares and their evidence, nothing more.

THE SWITCH.  DISTRIBUTE is off: nothing calls this module until core wires the seam (`distribute`).  With no
translator that scores here every call answers None.
"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

DISTRIBUTE = False              # the switch: off until measured (section 5 "switch off by default")

# The search's numbers.  DEFAULT holds for every pair; the crossing cost is per pair, from CROSSING (DATA: the pair's
# confident attributions counted, never a list of languages).  Measured on the development reference spans (the
# diagnosed 150 of it, tr, fr, de, es into English; IMPLEMENTED-a0.8.7-distribute.md tables 2-3): the shares agreeing
# with the reader's copy (identical or the same content words), both translators, 1498 shares: the translator's
# falls alone 1206, the sentence model's links alone 1137, both 1252; the other translator's division as a voter
# 1249 against 1253 (nothing earned: w_agree 0); every other number moves the count by 1 % or less.
DEFAULT = {
    "fall_scale": 4.5,          # a relative fall of this size reads tanh(1) = 0.76
    "fall_floor": -0.5,         # a word much likelier WITHOUT the chunk: evidence against, at most this much
    "w_fall": 1.0,              # the translator as aligner
    "w_link": 1.0,              # the sentence model's link score (0..1)
    "w_agree": 0.0,             # the other translator gives the chunk the same word (measured: earns nothing)
    "w_vote": 0.3,              # a vote's weight (dictionary, grammar, forms), never below 0; not measured yet
    "switch": 0.2,              # moving from one chunk to another
    "cross": 0.6,               # moving back to an earlier chunk, on top of `switch` (a pair with no CROSSING row)
    "nobody": 0.0,              # a word given to nobody
    "switch_none": 0.3,         # moving into or out of "nobody"
    "unexpressed": 0.35,        # a share whose best word's model evidence is under this does not say the chunk
    "seam_choice": 0,           # 1: the choice between translators per stretch between agreeing seams (off: per chunk)
    "give_back": 0,             # 1: an orphan word goes back to a chunk its translator gave it (off)
}
CROSS_SCALE = 0.3               # cross = CROSS_SCALE * ln(forward / back): the moves' odds as the pair's data says
# (forward, back): the moves between a translation's confidently attributed words (crossing()), counted on the
# development reference sentences of each pair, both translators (2026-12-24)
CROSSING = {("it", "en"): (1401, 98), ("tr", "en"): (378, 219), ("fr", "en"): (948, 72), ("de", "en"): (1400, 233),
            ("es", "en"): (1693, 114), ("hi", "en"): (729, 419), ("ar", "en"): (2005, 158),
            ("fa", "en"): (990, 359)}
CONFIDENT_TOP, CONFIDENT_LEAD = 0.6, 0.4
BY_WORD_LINK = 0.3              # a link from this score on says which share word answers a source word (not measured)
PAIRS = {}
LAST = {}                       # the last call's evidence, for the drives (never read by a page)


def params(code, gloss, over=None):
    """The search's numbers for the pair: DEFAULT, then the pair's measured row, then `over`."""
    p = dict(DEFAULT)
    base = (code or "").split(".")[0]
    if (base, gloss) in CROSSING:
        f, b = CROSSING[(base, gloss)]
        p["cross"] = CROSS_SCALE * math.log(max(1, f) / max(1, b))
    p.update(PAIRS.get((base, gloss), {}))
    p.update(over or {})
    return p


# ================================================================ the evidence

def relative_falls(fall_rows):
    """Each word's fall for each chunk against the mean of its falls for the other chunks (glossscore.strengths's
    RELATIVE): a word every removal disturbs is nobody's in particular."""
    out = []
    for f in fall_rows:
        n = len(f)
        out.append([x - (sum(f) - x) / (n - 1) for x in f] if n > 1 else list(f))
    return out


def evidence(n_words, n_chunks, falls=None, links=None, agree=None, votes=None, p=None):
    """The table decode() reads: {"model": [[e]], "all": [[e]]} per translation word and chunk.  `falls`: the
    translator's falls (glossscore.falls), `links`: [[score]] per word and chunk (0..1), `agree`: [[0/1]] the other
    translator's division, `votes`: [[v]] (dictionaries, grammar, forms; only what is above 0 counts)."""
    p = p or DEFAULT
    model = [[0.0] * n_chunks for _ in range(n_words)]
    if falls:
        rel = relative_falls(falls)
        for t in range(n_words):
            for c in range(n_chunks):
                model[t][c] += p["w_fall"] * max(p["fall_floor"], math.tanh(rel[t][c] / p["fall_scale"]))
    if links:
        for t in range(n_words):
            for c in range(n_chunks):
                model[t][c] += p["w_link"] * links[t][c]
    allv = [row[:] for row in model]
    for table, w in ((agree, p["w_agree"]), (votes, p["w_vote"])):
        if table:
            for t in range(n_words):
                for c in range(n_chunks):
                    allv[t][c] += w * max(0.0, table[t][c])
    return {"model": model, "all": allv, "links": links}


def crossing(evidences):
    """(forward, back): over evidence() tables (a pair's sentences), the moves between consecutive confidently
    attributed words (top chunk >= CONFIDENT_TOP, leading the runner-up by CONFIDENT_LEAD) that go to a later and to
    an earlier chunk.  How CROSSING is counted, for a pair it has no row for."""
    fwd = back = 0
    for ev in evidences:
        seq = []
        for row in ev["model"]:
            o = sorted(range(len(row)), key=lambda c: -row[c])
            if row[o[0]] >= CONFIDENT_TOP and (len(o) < 2 or row[o[0]] - row[o[1]] >= CONFIDENT_LEAD):
                if not seq or seq[-1] != o[0]:
                    seq.append(o[0])
        for a, b in zip(seq, seq[1:]):
            fwd += b > a
            back += b < a
    return fwd, back


# ================================================================ the search

def decode(ev, p=None):
    """The best labelling of the translation's words (see the module's header) -> [chunk index or None per word]."""
    p = p or DEFAULT
    E = ev["all"]
    T = len(E)
    if not T:
        return []
    C = len(E[0])
    # states: (c, 0) on chunk c; (c, 1) nobody's word after chunk c; (-1, 1) nobody's word before any chunk
    states = [(c, 0) for c in range(C)] + [(c, 1) for c in range(-1, C)]
    idx = {s: k for k, s in enumerate(states)}

    def emit(t, s):
        return E[t][s[0]] if s[1] == 0 else p["nobody"]

    def last(s):
        return s[0]

    def move(a, b):                     # the cost of going from state a to state b
        la, lb = last(a), last(b)
        if b[1] == 1:                   # into nobody: keeps the last chunk
            if lb != la:
                return None
            return 0.0 if a[1] == 1 else -p["switch_none"]
        cost = 0.0 if a[1] == 0 else -p["switch_none"]
        if a[1] == 0 and la == lb:
            return 0.0
        if la == lb:                    # back to the chunk after a word of nobody's
            return cost
        if la >= 0:
            if a[1] == 0:               # through a word of nobody's the move into nobody was the cost already
                cost -= p["switch"]
            if lb < la:
                cost -= p["cross"]
        return cost

    S = len(states)
    trans = [[move(a, b) for b in states] for a in states]
    start = [0.0 if s[1] == 0 or s == (-1, 1) else None for s in states]
    score = [None] * S
    for k, s in enumerate(states):
        if start[k] is not None:
            score[k] = start[k] + emit(0, s)
    back = []
    for t in range(1, T):
        new, bk = [None] * S, [0] * S
        for k, s in enumerate(states):
            best, arg = None, 0
            for q in range(S):
                if score[q] is None or trans[q][k] is None:
                    continue
                v = score[q] + trans[q][k]
                if best is None or v > best:
                    best, arg = v, q
            if best is not None:
                new[k], bk[k] = best + emit(t, s), arg
        score = new
        back.append(bk)
    k = max((q for q in range(S) if score[q] is not None), key=lambda q: score[q])
    path = [k]
    for bk in reversed(back):
        k = bk[k]
        path.append(k)
    path.reverse()
    return [states[k][0] if states[k][1] == 0 else None for k in path]


def shares(labels, ev, p=None):
    """decode()'s labels -> per chunk {"words": [word indexes], "stretches": [[first, last]], "strength",
    "unexpressed", "per_word": [{"k", "s", "runner_up", "runner_up_s"}]}."""
    p = p or DEFAULT
    E, M = ev["all"], ev["model"]
    C = len(E[0]) if E else 0
    out = []
    for c in range(C):
        ws = [t for t, l in enumerate(labels) if l == c]
        runs = []
        for t in ws:
            if runs and t == runs[-1][1] + 1:
                runs[-1][1] = t
            else:
                runs.append([t, t])
        per = []
        for t in ws:
            others = [(E[t][x], x) for x in range(C) if x != c]
            ru = max(others) if others else (0.0, None)
            per.append({"k": t, "s": round(E[t][c], 4), "runner_up": ru[1], "runner_up_s": round(ru[0], 4)})
        best_model = max([M[t][c] for t in ws] or [0.0])
        margin = sum(E[t][c] - max([E[t][x] for x in range(C) if x != c] or [0.0]) for t in ws) / len(ws) \
            if ws else 0.0
        L = ev.get("links")
        linked = sum(1 for t in ws if L and L[t][c] >= BY_WORD_LINK) / len(ws) if ws else 0.0
        feats = {"best": best_model, "margin": margin, "words": min(len(ws), 8) / 8.0,
                 "two_stretches": float(len(runs) > 1), "agreed": 0.0, "linked_share": linked}
        out.append({"words": ws, "stretches": runs, "per_word": per, "best": round(best_model, 4),
                    "margin": round(margin, 4), "features": feats, "strength": round(calibrated(feats), 4),
                    "unexpressed": not ws or best_model < p["unexpressed"]})
    return out


def _argmax_is(row, c):
    """1 if the row's highest value is at c, 0 if elsewhere, None if the row says nothing (all at or under 0)."""
    if not row or max(row) <= 0:
        return None
    return 1 if row.index(max(row)) == c else 0


def doubt(c, words, labels, ev, sources):
    """The doubt record of chunk c's share, plain values and no thresholds: "margin" = how much the labelling's
    score falls in the nearest other division of this chunk (an edge word of the share given to its runner-up, or
    a neighbouring word taken in), "sources" = per evidence the share of the share's words it puts first on this
    chunk (1.0 all, 0.0 none; absent = the source said nothing), "stretches"."""
    E = ev["all"]
    T = len(E)
    C = len(E[0]) if E else 0
    ws = set(words)
    alts = []
    for t in range(T):
        on = t in ws
        near = on and (t - 1 not in ws or t + 1 not in ws) or (not on and (t - 1 in ws or t + 1 in ws))
        if not near:
            continue
        if on:                          # give it to the best other chunk (or to nobody, at value 0)
            alts.append(E[t][c] - max([E[t][x] for x in range(C) if x != c] + [0.0]))
        else:                           # take it in from its own chunk (or from nobody)
            own = E[t][labels[t]] if labels[t] is not None else 0.0
            alts.append(own - E[t][c])
    out = {}
    for name, table in sources.items():
        if not table:
            continue
        vals = [_argmax_is(table[t], c) for t in words]
        vals = [v for v in vals if v is not None]
        if vals:
            out[name] = round(sum(vals) / len(vals), 3)
    return {"margin": round(min(alts), 4) if alts else None, "sources": out}


# THE STRENGTH: P(the share reads as the reader's copy, graded right or usable), a logistic fit on the development
# reference spans (the five pairs' 150s, both translators, 1466 shares said; tools/calib.py).  Held out one pair at a
# time, the top quarter by this strength read good 92-100 %, the bottom quarter 50-74 % (base 73-88 %).  The two
# translators saying the same content words weighs most; a share in two stretches weighs against.
STRENGTH = {"bias": -0.897, "best": 0.219, "margin": 0.929, "words": 0.298, "two_stretches": -1.095,
            "agreed": 1.641, "linked_share": 0.553}


def calibrated(feats):
    """The share's strength, 0..1, from its features (see STRENGTH)."""
    z = STRENGTH["bias"] + sum(STRENGTH[k] * float(v) for k, v in feats.items() if k in STRENGTH)
    return 1.0 / (1.0 + math.exp(-z))


# ================================================================ the models asked

def _source_words(sentence, chunks):
    """The sentence's words as glosstranslate cuts them, each with its chunk (None outside every chunk)."""
    import glosstranslate
    out = []
    for a, b in glosstranslate.words(sentence):
        c = next((j for j, (x, y) in enumerate(chunks) if x <= a < y), None)
        out.append(((a, b), c))
    return out


def link_table(code, gloss, sentence, chunks, translation, tspans, raw=None):
    """[[best link score of a word of chunk c to translation word t]], or None where no sentence model is here.
    `raw` (a list): filled with each link as (source word span, chunk, translation word index, score)."""
    import glosstranslate
    sw = [x for x in _source_words(sentence, chunks) if x[1] is not None]
    if not sw or not tspans:
        return None
    try:
        got = glosstranslate.links(code, gloss, [{"a": sentence, "b": translation,
                                                  "a_spans": [[list(s)] for s, _c in sw],
                                                  "b_spans": [[list(t)] for t in tspans]}])
    except Exception:                   # noqa: BLE001  the model is a help, never a fault
        return None
    if not got or got[0] is None:
        return None
    table = [[0.0] * len(chunks) for _ in tspans]
    for i, k, s in got[0]:
        if 0 <= i < len(sw) and 0 <= k < len(tspans):
            c = sw[i][1]
            table[k][c] = max(table[k][c], max(0.0, min(1.0, float(s))))
            if raw is not None:
                raw.append((list(sw[i][0]), c, k, round(float(s), 4)))
    return table


def _fold(w):
    return re.sub(r"['’]s$", "", (w or "").casefold())


def agree_table(translation, tspans, other):
    """[[1 where the other translator's division gives chunk c a word spelt as translation word t]]."""
    if not other:
        return None
    theirs = [{_fold(w) for w in sh["texts"]} for sh in other["chunks"]]
    return [[1.0 if _fold(translation[a:b]) in theirs[c] else 0.0 for c in range(len(theirs))] for a, b in tspans]


def votes_from_claims(claimed, chunk_of, n_words, n_chunks):
    """Core's claims ({translation word index: {word indexes}}, glossing._sentence_claims: the lexicon's equivalents,
    glossagree, the chunk translated alone) as a votes table: 1 for each chunk a claiming word is in.  Only ever
    adds (decode reads a vote at w_vote, never below 0)."""
    table = [[0.0] * n_chunks for _ in range(n_words)]
    for k, who in (claimed or {}).items():
        if not isinstance(k, int) or not 0 <= k < n_words:
            continue
        for i in who:
            c = chunk_of.get(i)
            if c is not None and 0 <= c < n_chunks:
                table[k][c] = 1.0
    return table


def divide(code, gloss, sentence, chunks, translation, provider=None, tspans=None, votes=None, other=None,
           use=("falls", "links"), over=None, cancel=None):
    """One translator's division of its translation among the chunks ([[start, end]] of the sentence) -> {"provider",
    "translation", "tspans", "labels", "chunks": [per chunk: "stretches" (character offsets), "texts" (its words as
    they stand), "text", "per_word", "strength", "unexpressed", "nobody_at_edges"], "evidence"} or None."""
    if not chunks or not (translation or "").strip() or not (sentence or "").strip():
        return None
    import glosstranslate
    import glossscore
    p = params(code, gloss, over)
    tspans = [list(t) for t in (tspans if tspans is not None else glosstranslate.words(translation))]
    if not tspans:
        return None
    chunks = [list(c) for c in chunks]
    falls = None
    if "falls" in use:
        falls = glossscore.falls(code, gloss, sentence, chunks, translation, tspans, provider,
                                 glossscore.ATTRIBUTE_FILLER, cancel)
        if falls is None:
            return None
    raw = []
    links = link_table(code, gloss, sentence, chunks, translation, tspans, raw) if "links" in use else None
    agree = agree_table(translation, tspans, other)
    if isinstance(votes, dict):         # {provider: table or callable}
        votes = votes.get(provider)
    vt = votes(translation, tspans) if callable(votes) else votes
    ev = evidence(len(tspans), len(chunks), falls, links, agree, vt, p)
    labels = decode(ev, p)
    out = []
    for c, sh in enumerate(shares(labels, ev, p)):
        texts = [translation[tspans[t][0]:tspans[t][1]] for t in sh["words"]]
        stretches = [[tspans[a][0], tspans[b][1]] for a, b in sh["stretches"]]
        edges = []
        for a, b in sh["stretches"]:
            for t in (a - 1, b + 1):
                if 0 <= t < len(labels) and labels[t] is None:
                    edges.append({"k": t, "text": translation[tspans[t][0]:tspans[t][1]]})
        for w in sh["per_word"]:
            w["text"] = translation[tspans[w["k"]][0]:tspans[w["k"]][1]]
            w["link"] = round(links[w["k"]][c], 4) if links else None
            w["fall"] = round(falls[w["k"]][c], 4) if falls else None
        mine = set(sh["words"])
        dbt = doubt(c, sh["words"], labels, ev, {"falls": relative_falls(falls) if falls else None,
                                                 "links": links, "other translator": agree, "votes": vt})
        dbt.update(stretches=len(stretches), unexpressed=sh["unexpressed"], no_share=not sh["words"])
        by_word = []                    # per source word of the chunk: the share words the links give it (the span
        for (a, b), cc in _source_words(sentence, chunks):     # lane reads each unit's relations from these)
            if cc != c:
                continue
            ks = sorted({k for sp, c2, k, sc in raw if sp == [a, b] and k in mine and sc >= BY_WORD_LINK})
            by_word.append({"span": [a, b], "text": sentence[a:b], "words": ks, "unexpressed": not ks})
        out.append({"stretches": stretches, "texts": texts,
                    "text": " ".join(translation[a:b] for a, b in stretches), "per_word": sh["per_word"],
                    "strength": sh["strength"], "best": sh["best"], "margin": sh["margin"],
                    "features": sh["features"],
                    "unexpressed": sh["unexpressed"], "nobody_at_edges": edges, "by_word": by_word,
                    "doubt": dbt})
    got = {"provider": provider, "translation": translation, "tspans": tspans, "labels": labels, "chunks": out,
           "evidence": {"falls": falls, "links": links, "agree": agree, "votes": vt}}
    LAST["divide"] = got
    return got


# ================================================================ both translators: one proposal per chunk

_STOP_EN = set("a an the of to in on at by for with from and or but as is are was were be been being it its "
               "he she they we i you him her them us me my your his their our this that these those there here "
               "not no do does did have has had will would shall should can could may might must so than then "
               "s t".split())


def content(gloss, words):
    """The content words of a share (folded), by the gloss language's own small words where Parseh has them."""
    try:
        import glossing
        stop = glossing._stop(gloss)
    except Exception:                   # noqa: BLE001
        stop = _STOP_EN if gloss == "en" else set()
    return {_fold(w) for w in words if _fold(w) not in stop and re.search(r"[^\W\d_]", w)}


WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?")


def _keys(gloss, texts):
    """fold -> one key per word of the given texts: a grammar word (the gloss language's own small words) only as
    itself; another word joins a shorter one it begins with (3 letters at least, at most 3 more): «trying» «try»."""
    try:
        import glossing
        stop = glossing._stop(gloss)
    except Exception:                   # noqa: BLE001
        stop = _STOP_EN if gloss == "en" else set()
    words = sorted({_fold(w) for t in texts for w in WORD.findall(t or "")}, key=len)
    key = {}
    for w in words:
        key[w] = w
        if w in stop:
            continue
        for v in words:
            if len(v) >= len(w):
                break
            if v not in stop and len(v) >= 3 and w.startswith(v) and len(w) - len(v) <= 3:
                key[w] = key[v]
                break
    return key


def _held(per, key):
    """Per translator its words as (index, word, key, chunk label)."""
    return {pid: [(t, d["translation"][a:b], key[_fold(d["translation"][a:b])], d["labels"][t])
                  for t, (a, b) in enumerate(d["tspans"]) if WORD.fullmatch(d["translation"][a:b])]
            for pid, d in per.items()}


def _lost_and_twice(per, props, key):
    """The final lines against both partitions: ORPHANS, words both translations hold that the lines show fewer
    times than either holds them ({chunk: [(provider, index, word)]}, every chunk whose share lost one), and words
    SAID TWICE, shown more often than either holds them ({chunk: [word]})."""
    import collections
    H = _held(per, key)
    count = {pid: collections.Counter(k for _t, _w, k, _l in ws) for pid, ws in H.items()}
    shown = collections.Counter(key.get(_fold(w), _fold(w)) for p in props for w in WORD.findall(p["text"] or ""))
    lost, twice = collections.defaultdict(list), collections.defaultdict(list)
    if len(per) == 2:
        for pid, ws in H.items():
            other = [q for q in per if q != pid][0]
            for t, w, k, lab in ws:
                if lab is None or props[lab]["provider"] == pid or not count[other][k]:
                    continue
                if shown[k] < min(count[pid][k], count[other][k]):
                    lost[lab].append((pid, t, w))
    for c, p in enumerate(props):
        for w in WORD.findall(p["text"] or ""):
            k = key.get(_fold(w), _fold(w))
            if shown[k] > max(cn[k] for cn in count.values()) and w not in twice[c]:
                twice[c].append(w)
    return lost, twice


def _hidden(per, props, key, lost):
    """Words a translator labelled to a chunk whose share it then judges unexpressed, that no line shows (fewer
    shown than that translator holds) and that are not orphans already: {chunk: [word]}.  Without this they would
    vanish from the record."""
    import collections
    shown = collections.Counter(key.get(_fold(w), _fold(w)) for p in props for w in WORD.findall(p["text"] or ""))
    orph = {(q, t) for xs in lost.values() for q, t, _w in xs}
    out = collections.defaultdict(list)
    for pid, ws in _held(per, key).items():
        count = collections.Counter(k for _t, _w, k, _l in ws)
        for t, w, k, lab in ws:
            if lab is None or not per[pid]["chunks"][lab]["unexpressed"] or (pid, t) in orph:
                continue
            if props[lab]["provider"] == pid or shown[k] >= count[k]:
                continue
            if w not in out[lab]:
                out[lab].append(w)
    return out


def _seams(per, key):
    """The stretches of chunks between SEAMS, boundaries where the two partitions agree: the words both translations
    hold fall on the same side in both.  [[first chunk, last chunk]]."""
    import collections
    H = _held(per, key)
    a, b = list(per)
    m = collections.Counter()
    ca = collections.Counter(k for _t, _w, k, _l in H[a]); cb = collections.Counter(k for _t, _w, k, _l in H[b])
    for k in ca:
        if cb[k]:
            m[k] = min(ca[k], cb[k])
    C = len(per[a]["chunks"])
    out, start = [], 0
    for bd in range(1, C):
        left = [collections.Counter(k for _t, _w, k, l in H[x] if l is not None and l < bd and k in m) for x in (a, b)]
        if all(min(left[0][k], m[k]) == min(left[1][k], m[k]) for k in m):
            out.append([start, bd - 1]); start = bd
    out.append([start, C - 1])
    return out


def _proposal(pid, s, agreed, cand, said):
    return {"provider": pid, "text": s["text"], "stretches": s["stretches"], "strength": round(s["strength"], 4),
            "agreed": agreed, "unexpressed": False,
            "doubt": dict(s["doubt"], translators="agree" if agreed else
                          ("only one says it" if len(said) == 1 else
                           ("disagree" if len(cand) == 2 else "one translator")))}


def _unsaid(cand, why="neither says it"):
    return {"provider": None, "text": "", "stretches": [], "strength": 0.0, "agreed": False, "unexpressed": True,
            "doubt": {"translators": why, "per": {pid: x["doubt"] for pid, x in cand}}}


def propose(gloss, per, p=None):
    """THE CHOICE between translators: their divisions ({provider: divide()}) -> one proposal per chunk.
    Off (today): per chunk the agreed share, else the stronger.  `seam_choice`: per STRETCH between seams where the
    two partitions agree, ONE translator speaks, the one with the larger summed strength over the stretch's chunks
    (each translator's division is a partition of its own translation: inside a stretch nothing is lost and nothing
    said twice).  `give_back`: after the choice, an orphan goes back once to a chunk its translator gave it, before
    or after the line as it stood in its translation.  Whatever the arm, each proposal's doubt record names its
    "orphan" words (both translations hold them, no line shows them), its "doubled" ones, and its "hidden" ones
    (labelled to this chunk by a translator that judges its share of it unexpressed, shown by no line)."""
    p = p or DEFAULT
    C = len(next(iter(per.values()))["chunks"])
    agreed = []
    for c in range(C):
        said = [(pid, d["chunks"][c]) for pid, d in per.items() if not d["chunks"][c]["unexpressed"]]
        ag = len(said) == 2 and content(gloss, said[0][1]["texts"]) == content(gloss, said[1][1]["texts"]) \
            and bool(content(gloss, said[0][1]["texts"]))
        if ag:                          # the strength with the agreement known
            for _pid, x in said:
                x["features"] = dict(x.get("features", {}), agreed=1.0)
                if "best" in x["features"]:     # a recorded division without its features keeps its strength
                    x["strength"] = round(calibrated(x["features"]), 4)
        agreed.append(ag)
    key = _keys(gloss, [d["translation"] for d in per.values()])
    stretches = _seams(per, key) if p.get("seam_choice") and len(per) == 2 else [[c, c] for c in range(C)]
    props = [None] * C
    for a, b in stretches:
        if a == b:
            cand = [(pid, d["chunks"][a]) for pid, d in per.items()]
            said = [(pid, s) for pid, s in cand if not s["unexpressed"]]
            if not said:
                props[a] = _unsaid(cand)
                continue
            pid, s = max(said, key=lambda x: x[1]["strength"])
            props[a] = _proposal(pid, s, agreed[a], cand, said)
            continue
        pid = max(per, key=lambda q: sum(per[q]["chunks"][c]["strength"] for c in range(a, b + 1)
                                         if not per[q]["chunks"][c]["unexpressed"]))
        for c in range(a, b + 1):
            cand = [(q, d["chunks"][c]) for q, d in per.items()]
            said = [(q, s) for q, s in cand if not s["unexpressed"]]
            s = per[pid]["chunks"][c]
            props[c] = _unsaid(cand, "the stretch's translator does not say it") if s["unexpressed"] else \
                _proposal(pid, s, agreed[c], cand, said)
            props[c]["doubt"]["stretch"] = [a, b]
    lost, twice = _lost_and_twice(per, props, key)
    hidden = _hidden(per, props, key, lost)
    for c, pr in enumerate(props):
        pr["doubt"]["orphan"] = sorted({w for _q, _t, w in lost.get(c, [])}, key=str.casefold)
        pr["doubt"]["doubled"] = twice.get(c, [])
        pr["doubt"]["hidden"] = hidden.get(c, [])
    if p.get("give_back") and lost:
        _give_back(per, props, lost, key)
    return props


def _give_back(per, props, lost, key):
    """Each orphan's missing count goes back, the best-scored instance first (its word's evidence for the chunk), to
    the line of the chunk its translator gave it: before the line when it stood before that translator's other
    words of the chunk, else after."""
    import collections
    shown = collections.Counter(key.get(_fold(w), _fold(w)) for p in props for w in WORD.findall(p["text"] or ""))
    count = {pid: collections.Counter(key[_fold(d["translation"][a:b])] for a, b in d["tspans"]
                                      if WORD.fullmatch(d["translation"][a:b])) for pid, d in per.items()}
    inst = collections.defaultdict(list)
    for c, xs in lost.items():
        for pid, t, w in xs:
            sc = next((x["s"] for x in per[pid]["chunks"][c].get("per_word", []) if x["k"] == t), 0.0)
            inst[key[_fold(w)]].append((sc, c, pid, t, w))
    for k, xs in inst.items():
        need = min(cn[k] for cn in count.values()) - shown[k]
        for sc, c, pid, t, w in sorted(xs, key=lambda x: (-x[0], x[1], x[3]))[:max(0, need)]:
            pr = props[c]
            if not pr["text"]:
                continue
            own = [x for x, l in enumerate(per[pid]["labels"]) if l == c and x != t]
            before = bool(own) and t < min(own)
            pr["text"] = (w + " " + pr["text"]) if before else (pr["text"] + " " + w)
            pr["doubt"].setdefault("given_back", []).append(w)


def distribute(code, gloss, sentence, chunks, translations, votes=None, over=None, cancel=None):
    """THE SEAM for core: translations {provider: text} (one or two) -> {"per": {provider: divide()},
    "proposals": [per chunk {"provider", "text", "stretches", "strength", "agreed", "unexpressed"}]} or None.
    Each translator is divided once alone, then again with the other's division as one more voter (agreement)."""
    first = {}
    for pid, t in (translations or {}).items():
        if (t or "").strip():
            d = divide(code, gloss, sentence, chunks, t, pid, votes=votes, over=over, cancel=cancel)
            if d is not None:
                first[pid] = d
    if not first:
        return None
    per = dict(first)
    if len(first) == 2:
        a, b = list(first)
        per = {a: divide(code, gloss, sentence, chunks, first[a]["translation"], a, votes=votes,
                         other=first[b], over=over, cancel=cancel) or first[a],
               b: divide(code, gloss, sentence, chunks, first[b]["translation"], b, votes=votes,
                         other=first[a], over=over, cancel=cancel) or first[b]}
    props = propose(gloss, per, params(code, gloss, over))
    return {"per": per, "proposals": props}


# ================================================================ the chunk against each share (SIMILAR_CHOICE)

# THE MARGIN of glossing.SIMILAR_CHOICE: the other translator's share is taken where the sentence model (LaBSE) puts
# it nearer the chunk, as a whole, by more than this.  Measured on the diagnosed development sets (en-fa 13, en-tr 9,
# ja-en 10 choice chunks; 98 right en-fa/en-tr chunks): 0.02 mended 12 of 32 and turned 1 of 98 wrong (blind read);
# 0.05 10 and 0; 0.10 8 and 0.  A hypothesis for the fresh measure; PARSEH_SIMILAR_MARGIN sets it for an arm.
SIMILAR_MARGIN = 0.02


def similar_margin():
    v = os.environ.get("PARSEH_SIMILAR_MARGIN")
    try:
        return float(v) if v not in (None, "") else SIMILAR_MARGIN
    except ValueError:
        return SIMILAR_MARGIN


def _plain(text):
    return tuple(w.casefold() for w in WORD.findall(text or ""))


def nearer(code, gloss, chunk, shares, strength_pick, sim=None):
    """The chunk's text against each of its two said shares, as wholes -> None where there is nothing to weigh (not two
    said shares, the same words, the strength's pick not among them, no sentence model), else {"model", "sim":
    {provider: similarity}, "strength_pick", "took", "margin"}: "took" is the other share where its similarity is
    higher by more than the margin, else the strength's pick."""
    said = {p: x for p, x in (shares or {}).items() if not x.get("unexpressed") and _plain(x.get("text"))}
    if len(said) != 2 or strength_pick not in said or len({_plain(x["text"]) for x in said.values()}) < 2:
        return None
    if sim is None:
        import glosstranslate
        sim = glosstranslate.similar
    order = sorted(said)
    try:
        got = sim(code, gloss, [[chunk, said[p]["text"]] for p in order])
    except Exception:                   # noqa: BLE001  the model is a help, never a fault
        return None
    if not got or len(got) != 2 or any(v is None for v in got):
        return None
    m = similar_margin()
    score = {p: round(float(v), 4) for p, v in zip(order, got)}
    other = [p for p in order if p != strength_pick][0]
    took = other if score[other] - score[strength_pick] > m else strength_pick
    return {"model": "LaBSE", "sim": score, "strength_pick": strength_pick, "took": took, "margin": m}
