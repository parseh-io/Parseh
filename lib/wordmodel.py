#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The builder's side of the optional sentence model (a0.8.5; docs/words.md "The sentence model").

The model (LaBSE) is reached only through the seam docs/words.md names: `lib/sentmodel.py`'s status(), knows() and
open(), whose scorer answers .score(pairs) and .links(items, layer).  This file holds what the builder does with the
answers and nothing of the model:

  * the store of scores and links in the corpus's own database (tables `mscore`, `mlink`), read before the model is
    asked, so that a rebuild scores only what is new and a new pin scores again;
  * B: the threshold under which a pivoted pair is left out, a percentile of the pair's own direct pairs' scores (or of
    its two English legs' for a thin pair without English);
  * C: the broad bands a score falls in;
  * D: the character spans of the builder's own tokens, which the model's links are counted over.

No PyTorch here, no worker: lib/wordpack.py's builder calls these with whatever scorer it was given.
"""
import hashlib
import json
import os
import sqlite3
import time
import urllib.parse

# B: A PIVOTED PAIR IS KEPT WHEN IT SCORES NO LOWER THAN THIS PERCENTILE OF THE PAIR'S DIRECT PAIRS.  The direct
# pairs are people's translations of each other; a pivoted pair less faithful than nineteen in twenty of them was most
# often a middle sentence translated twice into two different things.  The brief started at the 10th; read on fa-en
# (2026-12-17, LaBSE@836121a0533e, a low-effort reader's counts): of 50 pivoted pairs just under that threshold (0.7416)
# 47 faithful, of 50 just over it 47; of 60 drawn at random from the 722 it left out 50 faithful, 8 not, 2 unsure (of
# the 21 under 0.6, 15 faithful).  The 10th left out five faithful pairs for each unfaithful one: moved once, to the
# 5th (fa-en 0.69, about 400 left out of 5,980).
PIVOT_PERCENTILE = 5
# the direct pairs scored to find it: at most this many, spread evenly over the table (rows in id order, every k-th)
THRESHOLD_SAMPLE = 4000
# a pair with fewer direct pairs than this takes its threshold from its two English legs' direct pairs (fa-it: 271)
THRESHOLD_MIN_DIRECT = 1000
# fewer scores than this give no threshold: no pivoted pair is left out
THRESHOLD_MIN_SCORED = 50
# C: THE BANDS OF FAITHFULNESS, edges as percentiles of the same direct pairs: under the low edge the last band, from
# it to the high edge the middle, above the high edge the first.  A score is never compared raw across bands' edges
# only: inside a band the existing keys (the collection's group, the length, the words, the curriculum) decide.
BAND_PERCENTILES = (PIVOT_PERCENTILE, 50)
BAND_FIRST, BAND_MIDDLE, BAND_LAST = 0, 1, 2
# the score is unreliable on a very short sentence (and blind to a negation or a number): a pair one of whose sides
# has fewer words than this is in the middle band, whatever it scored
SHORT_WORDS = 4
# D: THE MODEL'S LAYER WHOSE VECTORS ALIGN WORDS (0 the embeddings, 12 the last); Wang et al. 2022 find a middle layer
# better than the last.  Chosen on fa-en by agreement with what the dictionary names, on 1,500 of its direct pairs, the
# 3,577 words whose dictionary meaning stands in the translation (2026-12-17, LaBSE@836121a0533e): layer 4 agrees
# 89.8 %, 5 89.3, 6 88.6, 7 89.0, 8 88.1, 9 87.6, 10 86.8, 11 84.0, 12 78.1 (the statistical aligner 89.9)
MODEL_LAYER = 4
# D ASKS THE MODEL FOR A WORD'S FIRST SENTENCES ONLY: the first this many of its pool (ordered by band, group, score:
# those its card most likely keeps), to choose its meaning; every kept sentence is asked after (compounds_pass, in
# batches); the rest of the pool and a rare word's wider sample are aligned by the statistical aligner.  Asking for
# every pooled sentence took fa-en 4,680 s of an 85-minute build (217,150 sentences, 46 a second, a call of about 22
# per word), 2026-12-17; the first 12 still 4,850 s (134,943): a third of them were asked one at a time (a piece of a
# compound asked again with its words one by one, 25 ms a call against 11 ms an item in a batch), now asked in the
# word's own call.
MODEL_LINKS_PER_WORD = 8
# how many pairs one call to the scorer takes (the worker batches inside a call): the builder says progress, checks
# its Stop and commits what it has between calls
SCORE_CHUNK = 256
LINK_CHUNK = 64
# what is scored or linked is written to the corpus every FLUSH_SECONDS at most (and at the end of each step, and when
# the build ends or is stopped): a commit for every call cost the fa-it build minutes of the disk's syncs, and one every
# five seconds made the build's own connection drop its cache of the corpus each time (fa-en read 67 GB in an hour)
FLUSH_SECONDS = 120.0


def pair_hash(a, b):
    """A sentence pair's key in `mscore`: the first 16 hex digits of SHA-1 of a + US + b."""
    return hashlib.sha1(((a or "") + "\x1f" + (b or "")).encode("utf-8")).hexdigest()[:16]


def link_hash(a, b, a_spans, b_spans):
    """A links request's key in `mlink`: the two texts and the two span lists."""
    return hashlib.sha1(json.dumps([a or "", b or "", a_spans, b_spans], ensure_ascii=False,
                                   separators=(",", ":")).encode("utf-8")).hexdigest()[:16]


def percentile(values, p):
    """The p-th percentile by nearest rank (no interpolation: the same scores give the same number everywhere);
    None for no values."""
    vs = sorted(values)
    if not vs:
        return None
    k = max(0, min(len(vs) - 1, int(-(-p * len(vs) // 100)) - 1))
    return vs[k]


def band_of(score, edges, short=False):
    """The band of a pair's score (BAND_FIRST, BAND_MIDDLE, BAND_LAST); a short pair (SHORT_WORDS) and a pair with no
    score are in the middle."""
    if short or score is None or not edges:
        return BAND_MIDDLE
    lo, hi = edges
    if score < lo:
        return BAND_LAST
    if score >= hi:
        return BAND_FIRST
    return BAND_MIDDLE


class Store:
    """The scores and links of one corpus, kept in its own database (docs/words.md: `mscore`, `mlink`).  Written by
    the builder only, in its own connection (the build reads the corpus read-only through another); a corpus whose
    file cannot be written keeps them in memory for this build."""

    SCHEMA = ("CREATE TABLE IF NOT EXISTS mscore (h TEXT PRIMARY KEY, pin TEXT NOT NULL, score REAL NOT NULL);"
              "CREATE TABLE IF NOT EXISTS mlink (h TEXT PRIMARY KEY, pin TEXT NOT NULL, layer INTEGER NOT NULL, "
              "links TEXT NOT NULL);")

    def __init__(self, path, release=None):
        self.path, self.kept = path, True
        self.release = release or (lambda: None)
        self.pending_s, self.pending_l, self.last = {}, {}, time.monotonic()
        try:
            if not os.path.isfile(path) or not os.access(path, os.W_OK):
                raise sqlite3.OperationalError("not writable")
            self.c = sqlite3.connect("file:%s?mode=rw" % urllib.parse.quote(os.path.abspath(path)), uri=True,
                                     timeout=30, check_same_thread=False)
            self.c.executescript(self.SCHEMA)
            self.c.commit()
        except sqlite3.Error:
            self.c, self.kept = sqlite3.connect(":memory:", check_same_thread=False), False
            self.c.executescript(self.SCHEMA)

    def scores(self, pin, hashes):
        """{h: score} of those of `hashes` kept under this pin (those not written yet too)."""
        out, hs = {}, []
        for h in dict.fromkeys(hashes):
            p = self.pending_s.get(h)
            if p is not None and p[0] == pin:
                out[h] = p[1]
            else:
                hs.append(h)
        for i in range(0, len(hs), 500):
            part = hs[i:i + 500]
            out.update(self.c.execute("SELECT h, score FROM mscore WHERE pin = ? AND h IN (%s)" % (
                ",".join("?" * len(part))), [pin] + part))
        return out

    def put_scores(self, pin, items):
        self.pending_s.update((h, (pin, s)) for h, s in items)
        self.flush(due=True)

    def flush(self, due=False):
        """Write what is pending (`due`: only once FLUSH_SECONDS have passed since the last write)."""
        if not self.pending_s and not self.pending_l:
            return
        if due and time.monotonic() - self.last < FLUSH_SECONDS:
            return
        self.release()
        if self.pending_s:
            self.c.executemany("INSERT OR REPLACE INTO mscore (h, pin, score) VALUES (?,?,?)",
                               [(h, p, v) for h, (p, v) in self.pending_s.items()])
        if self.pending_l:
            self.c.executemany("INSERT OR REPLACE INTO mlink (h, pin, layer, links) VALUES (?,?,?,?)",
                               [(h, p, ly, t) for h, (p, ly, t) in self.pending_l.items()])
        self.c.commit()
        self.pending_s, self.pending_l, self.last = {}, {}, time.monotonic()

    def links(self, pin, layer, hashes):
        out, hs = {}, []
        for h in dict.fromkeys(hashes):
            p = self.pending_l.get(h)
            if p is not None and p[0] == pin and p[1] == layer:
                out[h] = links_from_text(p[2])
            else:
                hs.append(h)
        for i in range(0, len(hs), 500):
            part = hs[i:i + 500]
            for h, text in self.c.execute("SELECT h, links FROM mlink WHERE pin = ? AND layer = ? AND h IN (%s)" % (
                    ",".join("?" * len(part))), [pin, layer] + part):
                out[h] = links_from_text(text)
        return out

    def put_links(self, pin, layer, items):
        self.pending_l.update((h, (pin, layer, links_to_text(ls))) for h, ls in items)
        self.flush(due=True)

    def count(self, pin=None):
        self.flush()
        q = "SELECT COUNT(*) FROM mscore" + (" WHERE pin = ?" if pin is not None else "")
        return self.c.execute(q, (pin,) if pin is not None else ()).fetchone()[0]

    def close(self):
        try:
            self.flush()
        except sqlite3.Error:
            pass
        try:
            self.c.close()
        except sqlite3.Error:
            pass


def links_to_text(links):
    return " ".join("%d-%d-%s" % (int(i), int(j), repr(round(float(s), 4))) for i, j, s in links)


def links_from_text(text):
    out = []
    for part in (text or "").split():
        i, j, s = part.split("-", 2)
        out.append((int(i), int(j), float(s)))
    return out


class Scoring:
    """The scorer and the stores of one build: scores and links asked of the model only where no store has them
    under the model's pin, in chunks, each chunk kept as it comes (a stopped build resumes with what it scored)."""

    def __init__(self, scorer, check=None, release=None):
        self.scorer, self.pin = scorer, scorer.pin
        self.check = check or (lambda: None)
        # the build's own read-only connection to the corpus ends its transaction before a store is opened or
        # written (its temporary tables, made by INSERT, keep one open, and with it a lock on the file)
        self.release = release or (lambda: None)
        self.stores = {}
        self.asked = self.reused = 0
        self.links_asked = self.links_reused = 0

    def store(self, path):
        s = self.stores.get(path)
        if s is None:
            self.release()
            s = self.stores[path] = Store(path, self.release)
        return s

    def flush(self):
        for s in self.stores.values():
            s.flush()

    def score(self, path, pairs, at=None):
        """{pair_hash(a, b): score} of [(a, b)] (a the corpus's language, b the gloss side), from `path`'s store or
        the model.  `at(fraction)` says progress."""
        st = self.store(path)
        want = {}
        for a, b in pairs:
            want.setdefault(pair_hash(a, b), (a, b))
        have = st.scores(self.pin, list(want))
        self.reused += len(have)
        todo = [(h, ab) for h, ab in want.items() if h not in have]
        for i in range(0, len(todo), SCORE_CHUNK):
            self.check()
            part = todo[i:i + SCORE_CHUNK]
            got = self.scorer.score([ab for _h, ab in part])
            items = [(h, round(float(s), 4)) for (h, _ab), s in zip(part, got)]
            st.put_scores(self.pin, items)
            have.update(items)
            self.asked += len(part)
            if at is not None:
                at(min(1.0, (i + len(part)) / float(len(todo))))
        st.flush()
        return have

    def links(self, path, items, layer=MODEL_LAYER):
        """[links or None] for items {"a", "b", "a_spans", "b_spans"}, from the store or the model."""
        st = self.store(path)
        hs = [link_hash(x["a"], x["b"], x["a_spans"], x["b_spans"]) for x in items]
        have = st.links(self.pin, layer, hs)
        self.links_reused += sum(1 for h in hs if h in have)
        todo = [(h, x) for h, x in zip(hs, items) if h not in have]
        seen = set()
        todo = [(h, x) for h, x in todo if not (h in seen or seen.add(h))]
        for i in range(0, len(todo), LINK_CHUNK):
            self.check()
            part = todo[i:i + LINK_CHUNK]
            got = self.scorer.links([x for _h, x in part], layer)
            got = [[(int(a), int(b), round(float(s), 4)) for a, b, s in ls] for ls in got]
            st.put_links(self.pin, layer, [(h, ls) for (h, _x), ls in zip(part, got)])
            have.update((h, ls) for (h, _x), ls in zip(part, got))
            self.links_asked += len(part)
        return [have.get(h) for h in hs]

    def close(self):
        for s in self.stores.values():
            s.close()
        self.stores = {}


def resolve(choice, code, gloss):
    """(scorer or None, why) for wordpack.build's `sentence_model`: None uses the model where it is installed and both
    languages are known, False never, an object is the scorer itself (tests).  `why` is meta model's: "" where used."""
    if choice is False:
        return None, "off"
    if choice is not None and choice is not True:
        return choice, ""
    try:
        import sentmodel                                   # noqa: E402 -- the door lane's; absent before it is built
    except ImportError:
        return None, "not installed"
    try:
        st = sentmodel.status() or {}
    except Exception:                                      # a broken install is said, never a broken build
        return None, "not installed"
    if not st.get("installed"):
        return None, "not installed"
    for c in (code, gloss):
        if not sentmodel.knows(c):
            return None, "language not known: %s" % c
    try:
        return sentmodel.open(), ""
    except Exception as e:                                 # sentmodel.Unavailable: its sentence
        return None, str(e) or "not installed"


def spans_of(text, pieces):
    """The character spans of `pieces`, found in `text` one after the other: [[start, end] or None]."""
    out, at = [], 0
    low = text
    for p in pieces:
        if not p:
            out.append(None)
            continue
        i = low.find(p, at)
        if i < 0:
            out.append(None)
            continue
        out.append([i, i + len(p)])
        at = i + len(p)
    return out
