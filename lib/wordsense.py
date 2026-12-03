#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The translations of a word, read off the sentences people translated.

THE TRANSLATOR HAS ALREADY TOLD THE SENSES APART.  Italian `banca` and
`riva` are both English `bank`; turn it round and English `bank` is Italian
`banca` in one sentence and `riva` in another, and the person who
translated each sentence chose.  So the senses of a word that matter to a
learner are the different words its translations use -- found without a
chatbot and without a guess, in the corpus the reading help already has.

Two ways in, and the pack uses both where it can:

CORPUS-LED, for every pair.  A gloss-language word that turns up in the
word's translations far more often than in the corpus as a whole is one of
its translations: `dog` is in a third of the sentences holding `cane` and in
one in two hundred of all sentences.  `the` is in most of both, and is
nothing.  A word that turns up only alongside a stronger one (`barked`
beside `dog`) is a collocate, not a sense, and is folded into it.

DICTIONARY-LED, where the dictionary's senses are written in the gloss
language (English, for the dictionaries Parseh fetches).  Each sense line's
own words, widened with WordNet's synonym table, are looked for in the
translation: the dictionary names the senses, the corpus confirms which of
them the sentences use.  Two dictionary senses that come out as the same
translation are one unit, because recalling them is the same task.

A sentence goes to the first translation it contains; one that contains
none is UNSORTED, which the door may use to review a word and never to
introduce one.

The module reads no file of its own: the builder hands it the gloss
language's counts (GlossIndex, made in one pass over the corpus) and, where
there is one, the dictionary's senses and the synonym table.
"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages                                              # noqa: E402

# A gloss word is a translation when at least this share of the word's
# sentences hold it (and never fewer than two of them) ...
MIN_SHARE = 0.15
MIN_HITS = 3
# Where the dictionary has named the senses, a translation it does not name
# needs this much more evidence: the corpus confirms the dictionary's senses
# and adds one only where the translators plainly agree on it.
EXTRA_SHARE = 0.3
# ... and it is this many times likelier in them than in the corpus.
MIN_LIFT = 3.0
# A candidate whose sentences are mostly (this share) sentences of a stronger
# one is that one's collocate, not a sense of its own.
COLLOCATE_SHARE = 0.6
MAX_TRANSLATIONS = 6
# The commonest gloss words of the corpus are its function words; the
# dictionary's sense lines are full of them ("to be", "a kind of") and they
# name no sense.
FUNCTION_WORDS = 60
STOP_MIN_CORPUS = 2000

# THE ENGLISH FORMS lib/getsyn.py's stem leaves apart and a translation must
# not be split on: `essere` is `is` in one sentence and `was` in the next,
# and those are one meaning in two tenses.  Kept here, not in getsyn.stem,
# whose keys must stay identical to lib/mt.js's.
_EN_BASE = {}
for _base, _forms in (("be", "is am are was were been being 's 're 'm isn't aren't wasn't weren't"),
                      ("have", "has had having 've hasn't haven't hadn't"),
                      ("do", "does did done doing doesn't don't didn't"),
                      ("go", "goes going gone went"),
                      ("not", "n't")):
    for _f in _forms.split():
        _EN_BASE[_f] = _base
_EN_NOISE = frozenset(("a", "an", "the", "to", "of", "one", "someone", "something",
                       "somebody", "used", "etc", "or", "and", "in", "on", "by",
                       "for", "with", "as", "e", "g", "eg", "ie", "sth", "sb"))
_PAREN = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")


def _lookup():
    import lookup                                             # noqa: E402
    return lookup


class GlossIndex:
    """The gloss language's words as the sense finder compares them.

    `fold(word)` is the key two spellings of one translation share: the
    dictionary's own folding, and for English also getsyn's stem (dog and
    dogs, went and go are one translation).  `df` counts how many of the
    corpus's translations hold each key, `n` how many translations there
    were; add() feeds it one translation at a time, so the builder makes it
    in the same pass that reads the corpus and holds no text.
    """

    def __init__(self, gloss):
        self.G = languages.get_or_default(gloss)
        self.english = self.G.code == "en"
        self.df = {}
        self.n = 0
        self._stop = None
        self._cache = {}
        self._lk = _lookup()
        if self.english:
            import getsyn                                     # noqa: E402
            self._stem = getsyn.stem
        else:
            self._stem = None

    def fold(self, word):
        got = self._cache.get(word)
        if got is not None:
            return got
        lk = self._lk
        w = lk._fold(lk._bare(word, self.G), self.G)
        if w and self.english:
            w = w.replace("’", "'")
            w = _EN_BASE.get(w, w)
            if w not in _EN_BASE.values():
                w = self._stem(w) or w
        if len(self._cache) < 200000:
            self._cache[word] = w
        return w

    def tokens(self, text):
        """[(surface, key)] of a translation, in order, punctuation off."""
        if not text:
            return []
        if self.G.spaced:
            raw = text.split()
        else:
            import corpus                                     # noqa: E402
            raw = corpus.words_of(self.G.code, text)
        out = []
        lk = self._lk
        for r in raw:
            s = lk._bare(r, self.G)
            if not s:
                continue
            k = self.fold(s)
            if k:
                out.append((s, k))
        return out

    def keys(self, text):
        return {k for _s, k in self.tokens(text)}

    def keys_cased(self, text, caps):
        """keys(text), and into `caps` {key: [mid-sentence, capitalised]}:
        a gloss word written with a capital inside its sentences every time
        is a name (Australia, Tom), which is never a translation however
        often Tatoeba's translators reach for it."""
        out = set()
        for i, (s, k) in enumerate(self.tokens(text)):
            out.add(k)
            if i > 0:
                c = caps.get(k)
                if c is None:
                    c = caps[k] = [0, 0]
                c[0] += 1
                if s[:1] != s[:1].lower():
                    c[1] += 1
        return out

    def add(self, text):
        self.n += 1
        df = self.df
        for k in self.keys(text):
            df[k] = df.get(k, 0) + 1
        self._stop = None

    def share(self, key):
        return self.df.get(key, 0) / float(self.n or 1)

    def noise(self):
        """The function words a sense line is padded with (to, a, the, one)."""
        if not hasattr(self, "_noise"):
            self._noise = frozenset(self.fold(w) for w in _EN_NOISE) if self.english else frozenset()
        return self._noise

    def stop(self):
        """The commonest keys: the gloss language's function words."""
        if self._stop is None and self.n < STOP_MIN_CORPUS:
            # a corpus this small cannot tell its function words from the rest
            self._stop = self.noise()
        if self._stop is None:
            top = sorted(self.df.items(), key=lambda kv: -kv[1])[:FUNCTION_WORDS]
            self._stop = frozenset(k for k, _n in top) | (
                frozenset(self.fold(w) for w in _EN_NOISE) if self.english else frozenset())
        return self._stop


class Translation:
    __slots__ = ("trans", "shown", "n", "dict_sense", "variants", "k")

    def __init__(self, trans, dict_sense=-1, variants=()):
        self.trans = trans
        self.shown = trans
        self.n = 0
        self.k = 0
        self.dict_sense = dict_sense
        self.variants = set(variants) | {trans}

    def __repr__(self):
        return "Translation(%r, n=%d, sense=%d)" % (self.trans, self.n, self.dict_sense)


def sense_words(text, gx, synonyms=None):
    """The keys a dictionary sense line names: its words without what is in
    brackets (a qualifier, not the meaning) and without function words,
    widened with the synonym table where one is given."""
    text = _PAREN.sub(" ", text or "")
    # only the closed class: `go` is among English's commonest words and is
    # still the whole of `andare`'s sense "to go"
    stop = gx.noise()
    out = []
    for _s, k in gx.tokens(text):
        if k in stop or len(k) < 2 or k.isdigit():
            continue
        if k not in out:
            out.append(k)
    wide = set(out)
    if synonyms:
        for k in out:
            for o in synonyms.get(k, ()):
                wide.add(o)
    return out, wide


def _families(keys):
    """For a gloss language with no stemmer: `chien` and `chiens`, `perro`
    and `perros` are one translation when one is the other plus a short
    ending.  -> {key: the shortest of its family}."""
    fam, buckets = {}, {}
    for k in sorted(keys, key=lambda x: (len(x), x)):
        if len(k) < 4:
            continue
        for r in buckets.get(k[:4], ()):
            if k.startswith(r[:max(4, len(r) - 1)]) and len(k) - len(r) <= 3:
                fam[k] = r
                break
        else:
            buckets.setdefault(k[:4], []).append(k)
    return fam


def find(dsts, gx, senses=None, synonyms=None, sample=()):
    """The translations of one word: [Translation], strongest first.

    `dsts` are the gloss sides of its sentences; `sample` more of them, only
    counted (the sentences a pack keeps for a word are those of its own band,
    and a common word's are all alike -- `andare` kept only for "Tom went to
    Paris" -- so its translations are counted over a wider sample);
    `senses` the dictionary's sense lines as [(line, text)] where they are
    written in the gloss language (None otherwise); `synonyms` WordNet's
    table {stem: [stem]} where the gloss is English.
    """
    caps = {}
    docs = [gx.keys_cased(d, caps) for d in dsts]
    seen = set(dsts)
    docs += [gx.keys_cased(d, caps) for d in sample if d not in seen]
    n = len(docs)
    fam = {}
    if not gx.english:
        fam = _families({k for d in docs for k in d})
        if fam:
            docs = [d | {fam[k] for k in d if k in fam} for d in docs]
    members = {}
    for k, r in fam.items():
        members.setdefault(r, set()).add(k)
    count = {}
    for d in docs:
        for k in d:
            count[k] = count.get(k, 0) + 1
    stop = gx.stop()
    out = []

    # THE DICTIONARY NAMES THE SENSES.  Each sense's translation is the word
    # of it the sentences use most; senses that come out the same are one.
    by_trans = {}
    if senses:
        for line, text in senses:
            names, wide = sense_words(text, gx, synonyms)
            # A FUNCTION WORD NAMES A SENSE ONLY WHEN IT IS A GLOSS OF ITS OWN.  "to be pleasing to" is
            # piacere's sense of pleasing, not of "be", which every sentence holds; "pleased to meet you"
            # is not "you"; and a stem can fall on one ("the third note, mi" stems to "not", and mi was
            # taught as "not").  "that, those" for quello and "to be" for essere keep theirs: there the
            # function word is the whole gloss.
            drop = set()
            for part in re.split(r"[,;]", _PAREN.sub(" ", text or "")):
                keys = sense_words(part, gx)[0]
                if any(k not in stop for k in keys):
                    drop |= {k for k in keys if k in stop}
            if drop:
                names = [k for k in names if k not in drop]
                wide = set(wide) - drop
            best, hits = None, 0
            for k in names:
                if count.get(k, 0) > hits:
                    best, hits = k, count[k]
            if best is None:
                # a synonym the sentences use still confirms the sense
                for k in sorted(wide - set(names)):
                    if count.get(k, 0) > hits:
                        best, hits = k, count[k]
            if best is None:
                continue
            t = by_trans.get(best)
            if t is None:
                t = by_trans[best] = Translation(best, line, wide)
                out.append(t)
            else:
                t.variants |= wide

    # THE CORPUS NAMES THE REST, for every pair: over-represented words.
    need = max(MIN_HITS, int(math.ceil((EXTRA_SHARE if out else MIN_SHARE) * n)))
    cands = []
    for k, c in count.items():
        if c < need or k in stop or len(k) < 2 or k.isdigit():
            continue
        cs = caps.get(k)
        if cs and cs[0] >= 2 and cs[1] >= 0.8 * cs[0]:
            continue
        if k in fam:
            continue                    # counted under the family's shortest
        p = gx.share(k) + sum(gx.share(m) for m in members.get(k, ()))
        if p <= 0 or (c / float(n)) / p < MIN_LIFT:
            continue
        if any(k in t.variants for t in out):
            continue
        cands.append(Translation(k, variants=members.get(k, ())))
        cands[-1].k = c
    cands.sort(key=lambda t: (-t.k, t.trans))
    for t in cands:
        mine = [d for d in docs if t.variants & d]
        if not mine:
            continue
        stronger = [o for o in out if o.k >= t.k or o.dict_sense >= 0]
        shared = sum(1 for d in mine if any(o.variants & d for o in stronger))
        if stronger and shared >= COLLOCATE_SHARE * len(mine):
            continue
        out.append(t)
    for t in out:
        t.k = sum(1 for d in docs if t.variants & d)
    out = [t for t in out if t.k > 0]
    out.sort(key=lambda t: (-t.k, t.dict_sense if t.dict_sense >= 0 else 1 << 30, t.trans))
    return out[:MAX_TRANSLATIONS]


def assign(dst, translations, gx):
    """(trans, hit) for one sentence: the first translation it holds and the
    gloss word as the sentence writes it (what the page highlights), or
    ('', '') for an unsorted sentence."""
    toks = gx.tokens(dst)
    for t in translations:
        # the translation's own word before a synonym that stood for it, and the word
        # before a contraction of it: "that" is highlighted, not "me" its synonym table
        # brought in; "done", not "don't", for do
        own = [s for s, k in toks if k == t.trans]
        if own:
            whole = [s for s in own if "'" not in s and "’" not in s]
            return t.trans, (whole or own)[0]
        for surface, k in toks:
            if k in t.variants:
                return t.trans, surface
    return "", ""


def shown_forms(dsts_hits, translations, gx=None):
    """Each translation's `shown`: the spelling its sentences use most,
    in lower case wherever the sentences ever write it so."""
    tally = {}
    for trans, hit in dsts_hits:
        if trans and hit:
            tally.setdefault(trans, {})
            tally[trans][hit] = tally[trans].get(hit, 0) + 1
    for t in translations:
        got = tally.get(t.trans)
        if not got:
            continue
        if gx is not None:
            if gx.english and t.trans in _EN_BASE.values():
                t.shown = t.trans              # be, not "isn't"; go, not "went"
                continue
            # the translation's own word before a synonym that stood for it
            own = {h: c for h, c in got.items() if gx.fold(h) == t.trans}
            got = own or got
            # the word, not a contraction of it with another ("that", not "that's")
            whole = {h: c for h, c in got.items() if "'" not in h and "’" not in h}
            got = whole or got
        lower = {}
        for h, c in got.items():
            lower[h.lower()] = lower.get(h.lower(), 0) + c
        best = sorted(lower.items(), key=lambda kv: (-kv[1], len(kv[0]), kv[0]))[0][0]
        if best not in got:
            # never written in lower case: a capital that is not the start of
            # a sentence (English `I`, German nouns) is kept as written
            best = sorted((h for h in got if h.lower() == best),
                          key=lambda h: (-got[h], h))[0]
        t.shown = best
