#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Which words of a translation are which word's: word alignment, learned
from the sentences people translated.

WHY.  The practice pack once took a word's translations from everything its
sentences' translations held, and then tried to catch, one rule at a time,
what that gets wrong: a sense of two words cut to one (sfiga taught as
`luck`, cavia as `guinea`), a word taking its neighbour's translation
(novello taught as `beach`, because its sentences were about spiaggia), an
idiom's word taken for a meaning.  The owner's point (2026-12-03): the
translator already says which word went where, if the corpus is read the
way a translation model reads it.  So it is read that way.

HOW.  IBM Model 1 (Brown et al. 1993), trained by expectation-maximisation
on the pairs the pack will draw from, in BOTH directions: t(gloss | target)
and t(target | gloss).  Each direction alone guesses; a link both
directions agree on is kept, and then grown to the neighbouring gloss words
the forward direction gives the same target word (Och & Ney's
intersection-and-grow), which is what keeps "bad luck", "guinea pig" and
"pocket money" whole; a word still unlinked then takes its own likeliest gloss
word if no other word holds it (the "final" step).  Model 1 has no notion of position, so a translation
that puts its words in another order is aligned as well as one that does
not.  The dictionary seeds the first iteration (a gloss word a dictionary
sense of the target word names starts SEED times likelier), which is what
lets a word with one or two sentences align at all.

Pure Python on purpose: a device builds its own pack and has no numpy.  The
tables are dictionaries keyed by one integer per pair of words, pruned
after every iteration (PRUNE), which keeps Italian-English's training set
(about a hundred thousand pairs) within a couple of hundred megabytes.
"""

from array import array

NULL = -1
SEED = 8.0
ITERATIONS = 4
PRUNE = 1e-3


def train(pairs, n_from, n_to, seed=None, iterations=ITERATIONS, check=None):
    """t(to | from) for every pair of word ids that meet in a sentence pair.

    `pairs` [(from ids, to ids)]; ids are 0..n_from-1 and 0..n_to-1; a NULL
    word (id n_from) stands on the from side, for a to word that translates
    nothing.  `seed` {from id: set(to ids)} starts those pairs SEED times
    likelier.  Returns {from * n_to + to: probability}."""
    null = n_from
    t = None
    seed = seed or {}
    for _it in range(iterations):
        count = {}
        total = [0.0] * (n_from + 1)
        for n, (fs, ts) in enumerate(pairs):
            if check is not None and n % 20000 == 0:
                check()
            src = list(fs) + [null]
            keys = [s * n_to for s in src]
            for e in ts:
                if t is None:
                    ps = [SEED if e in seed.get(s, ()) else 1.0 for s in src]
                else:
                    ps = [t.get(k + e, 0.0) for k in keys]
                z = sum(ps)
                if z <= 0.0:
                    continue
                for s, k, p in zip(src, keys, ps):
                    if p:
                        c = p / z
                        count[k + e] = count.get(k + e, 0.0) + c
                        total[s] += c
        t = {}
        for k, c in count.items():
            p = c / total[k // n_to]
            if p >= PRUNE:
                t[k] = p
    return t or {}


def links(fs, ts, fwd, bwd, n_from, n_to):
    """The alignment of one sentence pair: {(i, j)} with i an index into
    `fs` (the target sentence's word ids) and j into `ts` (the gloss
    sentence's).  `fwd` is t(gloss | target) from train(target, gloss),
    `bwd` t(target | gloss) from train(gloss, target)."""
    null_f, null_t = n_from, n_to
    # each gloss word's likeliest target word (or none), and the other way round
    best_f = {}
    for j, e in enumerate(ts):
        p0 = fwd.get(null_f * n_to + e, 0.0)
        bi, bp = None, p0
        for i, s in enumerate(fs):
            p = fwd.get(s * n_to + e, 0.0)
            if p > bp:
                bi, bp = i, p
        if bi is not None:
            best_f[j] = bi
    best_b = {}
    for i, s in enumerate(fs):
        p0 = bwd.get(null_t * n_from + s, 0.0)
        bj, bp = None, p0
        for j, e in enumerate(ts):
            p = bwd.get(e * n_from + s, 0.0)
            if p > bp:
                bj, bp = j, p
        if bj is not None:
            best_b[i] = bj
    out = {(i, j) for j, i in best_f.items() if best_b.get(i) == j}
    # grow: a gloss word the forward direction gives to a target word already
    # linked, standing next to one of that word's links, joins them
    grew = True
    while grew:
        grew = False
        for j, i in best_f.items():
            if (i, j) in out:
                continue
            if (i, j - 1) in out or (i, j + 1) in out:
                out.add((i, j))
                grew = True
    # final: a target word left with no link keeps its own likeliest gloss word, where
    # no other word holds it already ("chiederlo" in "Tom mi ha chiesto di chiederlo a
    # te" is the second `ask`; the first went to chiesto)
    taken = {j for _i, j in out}
    linked = {i for i, _j in out}
    for i, s in enumerate(fs):
        if i in linked:
            continue
        bj, bp = None, bwd.get(null_t * n_from + s, 0.0)
        for j, e in enumerate(ts):
            if j not in taken:
                p = bwd.get(e * n_from + s, 0.0)
                if p > bp:
                    bj, bp = j, p
        if bj is not None:
            out.add((i, bj))
            taken.add(bj)
    return out


class Vocab:
    """Words to ids, one per side."""

    def __init__(self):
        self.ids = {}

    def id(self, w):
        got = self.ids.get(w)
        if got is None:
            got = self.ids[w] = len(self.ids)
        return got

    def get(self, w):
        return self.ids.get(w)

    def __len__(self):
        return len(self.ids)


class Model:
    """Both directions over one training set, and the alignment of any pair
    whose words it has seen."""

    def __init__(self, check=None):
        self.vf, self.vt = Vocab(), Vocab()
        self.fwd = self.bwd = None
        self.check = check
        self.pairs = []

    def add(self, fs, ts):
        """One training pair, target words `fs` and gloss words `ts` (keys), held
        as two compact arrays of ids until fit()."""
        if fs and ts:
            self.pairs.append((array("i", [self.vf.id(s) for s in fs]),
                               array("i", [self.vt.id(e) for e in ts])))

    def fit(self, pairs=(), seed=None):
        """Train on the pairs add() gathered and `pairs` [(target words, gloss
        words)]; `seed` {target word: set(gloss words)} from the dictionary.
        The training pairs are let go once both directions are trained."""
        for fs, ts in pairs:
            self.add(fs, ts)
        ids, self.pairs = self.pairs, []
        nf, nt = len(self.vf), len(self.vt)
        sid = {}
        for s, es in (seed or {}).items():
            i = self.vf.get(s)
            if i is None:
                continue
            got = {self.vt.get(e) for e in es} - {None}
            if got:
                sid[i] = got
        rseed = {}
        for i, js in sid.items():
            for j in js:
                rseed.setdefault(j, set()).add(i)
        self.fwd = train(ids, nf, nt, sid, check=self.check)
        self.bwd = train([(b, a) for a, b in ids], nt, nf, rseed, check=self.check)
        self.nf, self.nt = nf, nt

    def align(self, fs, ts):
        """{(i, j)} for target words `fs` and gloss words `ts` (strings); a
        word the model never saw takes part in no link."""
        fi = [self.vf.get(s) for s in fs]
        ti = [self.vt.get(e) for e in ts]
        fpos = [i for i, x in enumerate(fi) if x is not None]
        tpos = [j for j, x in enumerate(ti) if x is not None]
        got = links([fi[i] for i in fpos], [ti[j] for j in tpos], self.fwd, self.bwd, self.nf, self.nt)
        return {(fpos[i], tpos[j]) for i, j in got}


# THROUGH A MIDDLE LANGUAGE (a0.8.4, TODOs/PROMPT-a0.8.4-words-alignment-and-compounds.md B2).  A pair with few
# sentences of its own (Persian-Italian: 271 translated pairs) is aligned through English, which both of its
# languages have plenty of: a model from -> English and a model English -> to, each trained on its own corpus.  A
# sentence pair with an English sentence between them is aligned leg by leg, and a link is kept where the two chain
# (Kumar, Och & Macherey, EMNLP 2007); the pair's own model is seeded with the composed table
# t(to | from) = sum over English e of t(e | from) t(to | e), pruned to each word's likeliest few.
SEED_TOP = 3            # the composed seed: a word's likeliest words of the other language ...
SEED_MIN = 0.02         # ... where the composed probability is at least this
SEED_WIDE = 10          # the English words of a word, and the words of an English word, it is composed over


class Bridge:
    """Two models, `a` from -> middle and `b` middle -> to; their middle words are the same keys."""

    def __init__(self, a, b):
        self.a, self.b = a, b

    def chain(self, fs, ms, ts):
        """{(i, k)}: word i of `fs` linked to word k of `ts` through a middle sentence `ms` (keys): i links some
        middle word j in a's alignment, and j links k in b's."""
        first = self.a.align(fs, ms)
        by_mid = {}
        for j, k in self.b.align(ms, ts):
            by_mid.setdefault(j, set()).add(k)
        return {(i, k) for i, j in first for k in by_mid.get(j, ())}

    def seed(self, words, top=SEED_TOP, floor=SEED_MIN, wide=SEED_WIDE):
        """{from word: set(to words)}: each of `words` with its likeliest words of the other language through the
        middle (the composed forward table), those at least `floor`, `top` at most."""
        a, b = self.a, self.b
        if a.fwd is None or b.fwd is None:
            return {}
        want = {}
        for w in words:
            i = a.vf.get(w)
            if i is not None:
                want[i] = w
        rows = {}
        for k, p in a.fwd.items():
            s = k // a.nt
            if s in want:
                rows.setdefault(s, []).append((p, k % a.nt))
        mid_a = {i: w for w, i in a.vt.ids.items()}
        need = {}
        for s, r in rows.items():
            r.sort(reverse=True)
            del r[wide:]
            for _p, e in r:
                j = b.vf.get(mid_a.get(e))
                if j is not None:
                    need[e] = j
        on = set(need.values())
        brows = {}
        for k, p in b.fwd.items():
            s = k // b.nt
            if s in on:
                brows.setdefault(s, []).append((p, k % b.nt))
        for r in brows.values():
            r.sort(reverse=True)
            del r[wide:]
        to = {i: w for w, i in b.vt.ids.items()}
        out = {}
        for s, r in rows.items():
            acc = {}
            for p, e in r:
                j = need.get(e)
                for q, t in brows.get(j, ()) if j is not None else ():
                    acc[t] = acc.get(t, 0.0) + p * q
            best = sorted(((q, to[t]) for t, q in acc.items() if q >= floor), reverse=True)[:top]
            if best:
                out[want[s]] = {w for _q, w in best}
        return out
