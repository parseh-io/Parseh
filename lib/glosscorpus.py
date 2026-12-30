#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""HOW COMMON EACH SENSE IS, FROM THE SENTENCES ON THE COMPUTER (a0.8.7, lever L2;
the owner, 2026-12-23: "actually add all five").

    import glosscorpus
    glosscorpus.compile("fa", "en", say=print)          # once per pair, minutes; stoppable, resumable
    glosscorpus.counts("fa", "en", "مخ")                 # [("brain", 41, 0.62), ("marrow", 9, 0.14), ...]

WHY.  The lexicon knew how common a meaning is only from a Words pack's earned meanings, and only for the pack's
taught words.  Nothing told the chooser that مخ is usually "brain", and a gloss composed word by word took a rare first
sense.  The sentence collections the Words door fetched (corpus/<pair>.db) hold every word's human translations; read
word to word, they say which sense people use.

HOW.
- THE PAIRS: all of a collection's own: Tatoeba's (`pair`) and the outside collections' (`xpair`, the collections
  lib/corpus.py PAIR_GROUPS names, never a pivoted row).  Pivots through a third language are left out: a translation
  of a translation counts its middle language's senses.
- THE SOURCE SIDE BY UNITS: lib/glossunits.py reads each sentence (the dictionary level, no analyzer asked, so the
  counts do not change when one is installed): a unit of the layer "lexical" or "word" is one key (a compound verb
  aligns as one: فکر کردن, teşekkür etmek), any other word its first lemma (Turkish at the stem the look-up gives).
  A word glossunits calls grammar (its closed class, never_gloss) or a name stays in the sentence for the aligner and
  is given no meaning.  Read in worker processes, a chunk of CHUNK pairs at a time, kept in the work folder: a stop
  loses at most the chunk being read.
- THE GLOSS SIDE: wordsense.GlossIndex's keys (the dictionary's folding, English's stem: go and goes are one).  A
  gloss language other than English is folded by its dictionary's own form table (FormGloss): a form that is no
  headword and belongs to one headword only is that headword (donne is donna, libri libro, andato andare), so a word's
  counts add up; a form of two headwords (sono: essere, sonno) or a headword itself (parte) stays as written.
- THE ALIGNER: IBM Model 1 (Brown et al. 1993) by expectation-maximisation in both directions, as lib/wordalign.py;
  here on numpy arrays over every pair, so that half a million pairs train in minutes (wordalign's pure-Python tables
  stay the device's and the pack's).  Without numpy, wordalign's own Model is used, on the same pairs.  A link both
  directions agree on is kept, grown to the gloss words beside it that the forward direction gives the same word, and
  a word left alone takes its likeliest gloss word no other word holds (wordalign.links: Och & Ney).
- WHAT A WORD'S SENTENCE GIVES IT: the gloss words linked to it, in order, the gloss language's function words left
  out where a content word remains ("the brain" is brain).  Counted once a sentence.
- WHAT ENTERS: the Words builder's own rule that a meaning is earned (lib/wordsense.py `find`, its constants): an
  equivalent the dictionaries name (the lexicon's own compiling, glosslexicon._compile, read and not written) enters on
  any sentence; one they lack needs MIN_HITS sentences and MIN_SHARE of the word's aligned sentences (EXTRA_SHARE once
  the dictionaries named one), MIN_LIFT times likelier among them than in the corpus, and not one of the gloss
  language's commonest words (RULE_SORT_NOT_COMMON).  find's collocate test needs no counterpart: a sentence here
  gives a word one equivalent, the words linked to it, never two.  The distance split of a0.8.5's meanings is the
  pack's grouping of meanings for a learner; two spellings of one gloss word are one key here already.
- A PAIR WITHOUT ENGLISH (fa-it) is composed through English, as the a0.8.4 rule gave such a pack xx-en's and en-yy's
  material: each English equivalent of xx-en's table is followed into en-yy's table (English learned, its words'
  equivalents in yy), shares multiplied and summed, counts carried (Kumar, Och & Macherey 2007, at the table).  Both
  tables must be compiled first.  A composed row earns only where the pair's own dictionaries name it (COMPOSED_BAR):
  the counts order the senses the dictionaries hold and never open one (انداختن fell -> cadde, برق power -> potere).

PHRASES (PHRASES, off): sequences of two to four units side by side that stand together far more often than their
parts predict (PHRASE_MIN, PHRASE_LIFT), and whose sentences' English n-gram, linked to the sequence or to nothing, is
consistent (PHRASE_HITS, PHRASE_SHARE, MIN_LIFT over the collection) and is not what the parts say outside the phrase
(their dictionaries' equivalents, their own sentences' commonest without the phrase's).  phrases(code, gloss, units)
finds them in a sentence.  Off because a blind read found half of fa-en's wrong.

THE FILE: lexicon/<key>-<gloss>.corpus.db, beside the lexicon, made on this computer and never synced (lexicon/ is in
.gitignore and in release.py's and updater.py's lists as a whole).  `word` (one row a lemma or unit: n sentences,
aligned sentences), `equivalent` (text, count, share of the aligned sentences, named by the dictionaries or not),
`example` (pair references, "p:<pair id>" or "x:<xpair id>").
"""
import collections
import contextlib
import json
import math
import multiprocessing
import os
import pickle
import shutil
import sqlite3
import sys
import threading
import time
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages                                                # noqa: E402
import wordalign                                                # noqa: E402
import wordsense                                                # noqa: E402

CORPUS_DIR = os.path.join(ROOT, "corpus")
LEXICON_DIR = os.environ.get("PARSEH_LEXICON_DIR") or os.path.join(ROOT, "lexicon")   # a launcher's copy points it (docs/glossing.md)
FORMAT = 1
# RAISE IT when what is counted changes: a file made under other rules is made again when next compiled.
RULES = 4
# RAISE IT when how a sentence is READ changes (its units, the gloss side's keys): the work folder's chunks are read
# again.  A change to what is counted from them (RULES alone) reuses them.
READ_RULES = 2

CHUNK = 4000                  # pairs read a chunk (one file of the work folder)
ITERATIONS = 5                # EM iterations a direction (wordalign: 4)
MAX_WORDS = 60                # a side longer than this is left out: a paragraph, not a sentence
EXAMPLES = 5                  # pair references kept an equivalent
MAX_EQUIVALENTS = 12          # rows kept a word, commonest first (earned and not)
KEEP_UNEARNED_WORDS = True     # a word none of whose equivalents entered is kept too (counts() gives it none)
# WHAT EARNS IN A PAIR COMPOSED THROUGH ENGLISH (fa-it).  A share multiplied through one English word of several senses
# (انداخت -> fell -> cadde, where fell was the aligner's and "threw" the meaning) is no evidence of its own:
#   "shares"  the earned bar on the multiplied shares and counts (as first built);
#   "chain"   earned where the pair's own dictionaries name it, or where both steps are named (xx-en's English word by
#             xx's dictionaries, en-yy's word by English's), the rest kept as counts, unearned;
#   "named"   earned only where the pair's own dictionaries name it: the counts are the frequency witness of the senses
#             the dictionaries hold and never open one of their own.
# Measured on fa-it's 100 commonest lemmas, a blind reader: the usual meaning first
# shares 47, chain 48, named 62; wrong 8, 11, 6
COMPOSED_BAR = "named"
MAX_LEMMAS = 3                # the lemmas of a form a sentence's equivalent may go to
# THE EARNED RULE: the Words builder's (lib/wordsense.py find)
MIN_HITS = wordsense.MIN_HITS
MIN_SHARE = wordsense.MIN_SHARE
EXTRA_SHARE = wordsense.EXTRA_SHARE
MIN_LIFT = wordsense.MIN_LIFT
# PHRASES (a0.8.7, the owner's English first), OFF: read blind, fa-en's earned phrases were the phrase's meaning for 49
# of 200, the parts' own for 54, wrong for 97 (tr-en 19 / 20 / 161): IBM Model 1's links over a sequence are too
# loose to tell its English from its sentence's.  Kept to be measured again.
PHRASES = False
if PHRASES:
    RULES += 1                # a file with phrases is another file
# PHRASES: a sequence of units that people translate as one, and as something its
# parts do not say (مثل این که "as if", "it seems": مثل is "like", که "that").  Statistical only, no entry typed.
PHRASE_LENGTHS = (2, 3, 4)    # units a sequence holds, side by side
PHRASE_MIN = 20               # sentences that hold the sequence
PHRASE_LIFT = 5.0             # times likelier together than its parts apart (their sentences' counts multiplied)
PHRASE_HITS = 8               # sentences an English phrase needs, and PHRASE_SHARE of the sequence's sentences
PHRASE_SHARE = 0.10           # (a phrase's meaning is split over synonyms: مثل اینکه "as though" 40, "as if" 36 of 270)
PHRASE_ENGLISH = 3            # gloss words at most, side by side, linked to the sequence or to nothing
PHRASE_EQUIVALENTS = 3        # kept a phrase, the earned only
# English words a translation adds whatever the phrase: an article, a pronoun or an auxiliary the verb's ending gives,
# a demonstrative ("it is" of واقع شدن بودن, "in the" of در شهر, "is a" of iyi bir, "do that" of bu yapmak).  They
# neither make a phrase nor stop one.  A preposition alone is no phrase's meaning (pazartesi gün: "on").
PHRASE_FILLER_EN = frozenset((
    "a an the to i me my you your he him his she her it its we us our they them their this that these those there "
    "am is are was were be been being do does did have has had will would shall should can could may might must "
    "'s 're 've 'd 'll 'm n't not").split())
PHRASE_PREPOSITIONS_EN = frozenset("in on at of for with by from into onto about over under up down out off".split())
NAME_CAPS = 0.8               # wordsense.find: written with a capital this share of the time inside a sentence: a name
NOT_CONTENT_POS = frozenset(("propn", "name", "num", "punct", "sym", "x"))
# AN EARNED MEANING IN THE WRONG WORD FORM (a0.8.7, from the 150's wrong glosses: تضرع "implored", حاکم "ruled",
# بنا "built"): the sentences align a compound verb's noun (احضار of احضار کردن) with the English verb.  An English
# that is ONLY a verb form (en.db: a verb headword or a form of verbs alone) does not enter for a head its dictionary
# gives only as a noun, adjective or adverb: it is kept as a count, unearned, so nothing offers it.  A meaning the
# dictionary names is never touched.  fa-en, measured on the built file: 262 of 6,980 such heads had one, 164 first.
FORM_CHECK = True
ONLY_NOMINAL = frozenset(("noun", "adj", "adv"))


def _head_pos(code, text):
    """The parts of speech the language's dictionary gives `text` (a headword, or a form of one): a set; None where
    the dictionary is not installed."""
    import lookup
    c = lookup._conn(code)
    if c is None:
        return None
    try:
        got = {p for (p,) in c.execute("SELECT pos FROM entry WHERE headword = ?", (text,))}
        got |= {p for (p,) in c.execute("SELECT e.pos FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? "
                                        "LIMIT 20", (text,))}
    except sqlite3.Error:
        return None
    return {p for p in got if p}


def _verb_only(gloss, shown):
    """True where the gloss word `shown` is only a verb form in English (slept, implored, strengthen); never for
    another gloss language or a group of words."""
    if gloss != "en" or " " in shown:
        return False
    import glossline
    ps = glossline._en_pos(shown, exact=True)
    if ps is None:
        return False
    if not ps:
        ps = glossline._en_pos(shown) or set()
    return bool(ps) and ps <= {"verb"}


HEAD_POS = _head_pos            # the tests stand in for the dictionaries here
VERB_ONLY = _verb_only


def _form_checked(kept, head_pos, verb_only):
    """`kept` (_earned's rows) with an earned, unnamed verb form made unearned where `head_pos` is noun, adjective
    or adverb only; the earned stay first, each group in its order."""
    if not FORM_CHECK or not head_pos or not head_pos <= ONLY_NOMINAL:
        return kept
    out = [r[:6] + (0,) if r[6] and not r[4] and verb_only(r[1]) else r for r in kept]
    if out == kept:
        return kept
    return [r for r in out if r[6]] + [r for r in out if not r[6]]

SCHEMA = """
PRAGMA journal_mode = DELETE;
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
-- A LEMMA OR A UNIT of the language learned, by its folded text.  n: sentences that hold it; aligned: those in which
-- the aligner linked it to some gloss word (the share's base).
CREATE TABLE word (
  id      INTEGER PRIMARY KEY,
  folded  TEXT NOT NULL,
  text    TEXT NOT NULL,
  n       INTEGER NOT NULL,
  aligned INTEGER NOT NULL
);
CREATE UNIQUE INDEX word_ix ON word(folded);
-- AN EQUIVALENT in the gloss language the word's sentences gave it.  share: count / the word's aligned sentences.
-- named: the dictionaries give it too (1), only the sentences do (0).  earned: it entered under the Words builder's
-- rule (1); the rest are kept, commonest first, to be read and never used.
CREATE TABLE equivalent (
  word_id INTEGER NOT NULL,
  folded  TEXT NOT NULL,
  text    TEXT NOT NULL,
  count   INTEGER NOT NULL,
  share   REAL NOT NULL,
  named   INTEGER NOT NULL,
  earned  INTEGER NOT NULL,
  rank    INTEGER NOT NULL
);
CREATE INDEX equivalent_ix ON equivalent(word_id);
CREATE TABLE example (word_id INTEGER NOT NULL, folded TEXT NOT NULL, ref TEXT NOT NULL);
CREATE INDEX example_ix ON example(word_id, folded);
-- A PHRASE: units side by side (folded: their keys joined by a tab), translated as one and as what its parts do not
-- say.  n: sentences that hold it; lift: times likelier together than its parts apart.
CREATE TABLE phrase (
  id      INTEGER PRIMARY KEY,
  folded  TEXT NOT NULL,
  text    TEXT NOT NULL,
  n       INTEGER NOT NULL,
  lift    REAL NOT NULL
);
CREATE UNIQUE INDEX phrase_ix ON phrase(folded);
-- ITS ENGLISH (or other gloss): count of its sentences, share of them, lift over the whole collection, refs.
CREATE TABLE phrase_equivalent (
  phrase_id INTEGER NOT NULL,
  folded    TEXT NOT NULL,
  text      TEXT NOT NULL,
  count     INTEGER NOT NULL,
  share     REAL NOT NULL,
  lift      REAL NOT NULL,
  rank      INTEGER NOT NULL,
  refs      TEXT NOT NULL
);
CREATE INDEX phrase_equivalent_ix ON phrase_equivalent(phrase_id);
"""


class Stopped(Exception):
    pass


# ------------------------------------------------------------------ where
def path_for(code, gloss):
    """lexicon/<key>-<gloss>.corpus.db (a variety, ar.egy, has its own)."""
    L = languages.get_or_default(code)
    G = languages.gloss_or_default(gloss)
    return os.path.join(LEXICON_DIR, "%s-%s.corpus.db" % (L.key, G.code))


def corpus_path(code, gloss):
    L = languages.get_or_default(code)
    G = languages.get_or_default(gloss)
    return os.path.join(CORPUS_DIR, "%s-%s.db" % (L.key, G.code))


def _ro(path):
    c = sqlite3.connect("file:%s?mode=ro" % path, uri=True, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


_CONNS = {}
_LOCK = threading.Lock()


def _conn(code, gloss):
    p = path_for(code, gloss)
    with _LOCK:
        got = _CONNS.get(p)
        st = _stamp(p)
        if got is not None and got[1] == st:
            return got[0]
        if got is not None:
            got[0].close()
            del _CONNS[p]
        if not st:
            return None
        try:
            c = _ro(p)
            if dict(c.execute("SELECT key, value FROM meta")).get("state") != "done":
                c.close()
                return None
        except sqlite3.Error:
            return None
        _CONNS[p] = (c, st)
        return c


def close_all():
    with _LOCK:
        for c, _s in _CONNS.values():
            c.close()
        _CONNS.clear()
        _PHRASE_KEYS.clear()


def _stamp(path):
    try:
        st = os.stat(path)
        return "%d:%d" % (st.st_mtime_ns, st.st_size)
    except OSError:
        return ""


def fold(code, text):
    """A lemma's key: the look-up's folding, as the lexicon's `folded`."""
    import lookup
    L = languages.get_or_default(code)
    t = unicodedata.normalize("NFC", (text or "").strip())
    try:
        return lookup._fold(t, L) or t.casefold()
    except Exception:                   # noqa: BLE001  a folding needs no dictionary; a stand-in language has none
        return t.casefold()


# ------------------------------------------------------------------ the doors
def about(code, gloss):
    """The file's meta as a dict (pairs, seconds, built, through, words, rules), or None where none is compiled."""
    c = _conn(code, gloss)
    if c is None:
        return None
    m = dict(c.execute("SELECT key, value FROM meta"))
    for k in ("pairs", "words", "words_earned", "equivalents", "rules", "format", "phrases"):
        if k in m:
            m[k] = int(m[k])
    if "seconds" in m:
        m["seconds"] = float(m["seconds"])
    return m


def counts(code, gloss, lemma):
    """[(equivalent, count, share)] of a lemma or unit, commonest first: what people's translations give it, under the
    earned rule.  [] where the pair has no compiled file or the word none."""
    c = _conn(code, gloss)
    if c is None:
        return []
    r = c.execute("SELECT id FROM word WHERE folded = ?", (fold(code, lemma),)).fetchone()
    if r is None:
        return []
    return [(x[0], x[1], x[2]) for x in c.execute(
        "SELECT text, count, share FROM equivalent WHERE word_id = ? AND earned = 1 ORDER BY rank", (r[0],))]


def details(code, gloss, lemma):
    """{"n", "aligned", "equivalents": [{"text", "count", "share", "named", "earned"}]}, every equivalent kept, the
    earned first, or None."""
    c = _conn(code, gloss)
    if c is None:
        return None
    r = c.execute("SELECT id, n, aligned FROM word WHERE folded = ?", (fold(code, lemma),)).fetchone()
    if r is None:
        return None
    return {"n": r["n"], "aligned": r["aligned"], "equivalents": [dict(x) for x in c.execute(
        "SELECT text, count, share, named, earned FROM equivalent WHERE word_id = ? ORDER BY rank", (r["id"],))]}


def examples(code, gloss, lemma, equivalent):
    """The pair references ("p:<pair id>" in `pair`, "x:<id>" in `xpair`) of a lemma's equivalent."""
    c = _conn(code, gloss)
    if c is None:
        return []
    r = c.execute("SELECT id FROM word WHERE folded = ?", (fold(code, lemma),)).fetchone()
    if r is None:
        return []
    e = c.execute("SELECT folded FROM equivalent WHERE word_id = ? AND text = ?", (r[0], equivalent)).fetchone()
    if e is None:
        return []
    return [x[0] for x in c.execute("SELECT ref FROM example WHERE word_id = ? AND folded = ?", (r[0], e[0]))]


_PHRASE_KEYS = {}


def phrases(code, gloss, units):
    """The phrases of a sentence: `units` as units_of gives them ([(key, text, ...)]) or their keys alone.  Longest
    first, left to right, never overlapping.  -> [{"start", "end" (exclusive), "text", "n", "equivalents": [{"text",
    "count", "share"}]}], [] where the pair has no compiled file or the sentence none."""
    c = _conn(code, gloss)
    if c is None:
        return []
    keys = [u[0] if isinstance(u, (tuple, list)) else fold(code, u) for u in units]
    path = (path_for(code, gloss), _stamp(path_for(code, gloss)))
    known = _PHRASE_KEYS.get(path)
    if known is None:
        try:
            known = {r[0] for r in c.execute("SELECT folded FROM phrase")}
        except sqlite3.Error:           # a file made before phrases
            known = set()
        _PHRASE_KEYS[path] = known
    out, i = [], 0
    while i < len(keys):
        for L in sorted(PHRASE_LENGTHS, reverse=True):
            k = "\t".join(keys[i:i + L])
            if i + L <= len(keys) and k in known:
                r = c.execute("SELECT id, text, n FROM phrase WHERE folded = ?", (k,)).fetchone()
                eqs = [{"text": x[0], "count": x[1], "share": x[2]} for x in c.execute(
                    "SELECT text, count, share FROM phrase_equivalent WHERE phrase_id = ? ORDER BY rank", (r[0],))]
                out.append({"start": i, "end": i + L, "text": r[1], "n": r[2], "equivalents": eqs})
                i += L
                break
        else:
            i += 1
    return out


# ------------------------------------------------------------------ reading a sentence (the seams tests stand in for)
def units_of(code, sentence):
    """[(key, text, content)] of a sentence of the language learned, by glossunits: a lexical unit one key, any other
    word its first lemma; content False for grammar's words and names."""
    import glossunits
    r = glossunits.read(code, sentence, analysis=False)
    words, us = r.get("words") or [], r.get("units") or []
    out, done = [], set()
    for w in words:
        if w["i"] in done:
            continue
        u = w.get("unit")
        if u is not None and us[u]["layer"] in ("lexical", "word"):
            unit = us[u]
            done |= set(unit["pieces"])
            head = unit.get("head") or " ".join(unit.get("words") or ())
            out.append((fold(code, head), head, (unit.get("pos") or "") not in NOT_CONTENT_POS))
            continue
        lems = w.get("lemmas") or [w["word"]]
        content = not (w.get("grammar") or w.get("never_gloss")) and (w.get("pos") or "") not in NOT_CONTENT_POS
        # the other lemmas the look-up gives the form (زن: زن and زدن): a sentence's equivalent goes to the one the
        # dictionaries name it under (compile, ATTRIBUTION)
        out.append((fold(code, lems[0]), lems[0], content, tuple(lems[1:MAX_LEMMAS])))
    return out


def named_of(code, gloss, text):
    """The equivalents the dictionaries give a lemma, as the lexicon compiles them (bilingual, English's tables, the
    own dictionary's definitions), read and not written."""
    import glosslexicon
    try:
        w = glosslexicon._compile(code, gloss, text)
    except Exception:                   # noqa: BLE001  a dictionary missing or unreadable: nothing named
        return []
    out = []
    if code == "en" and gloss != "en":
        # ENGLISH LEARNED: the headword's own translation tables, every row (house: casa, dog: cane, go: andare).
        # The lexicon's compiling of an English word reads its definitions and follows their words into the tables
        # (container: contenitore), never the headword's own table, and a row the dump could not place under a line
        # (line -1, 7,600 of en.db's 97,239 Italian rows) under none: without this, casa was never named for house
        try:
            for r in glosslexicon._en_rows(text, gloss):
                if r[3] and r[3] not in out:
                    out.append(r[3])
        except Exception:               # noqa: BLE001  no English dictionary: the lexicon's alone
            pass
    for s in w.senses:
        for e in s["eq"].values():
            if e["text"] not in out:
                out.append(e["text"])
    return out


class FormGloss(wordsense.GlossIndex):
    """wordsense.GlossIndex with a gloss language other than English folded by its dictionary's form table: a form
    of one headword, itself none, is read as that headword (key and surface alike), so donna and donne are one row."""

    def __init__(self, gloss):
        super().__init__(gloss)
        self._lemma = {}
        self._fdb = (None, None)        # (pid, connection): a worker forked from the caller opens its own

    def _forms(self):
        import lookup
        pid, c = self._fdb
        if pid != os.getpid():
            path = os.path.join(lookup.DICT_DIR, self.G.code + ".db")
            c = None
            if not self.english and os.path.isfile(path):
                try:
                    c = _ro(path)
                    c.execute("SELECT 1 FROM form LIMIT 1")
                except sqlite3.Error:
                    c = None
            self._fdb = (os.getpid(), c)
        return c

    def lemma_of(self, word):
        """The one headword a form is of, or None (a headword itself, a form of two, no form, English)."""
        got = self._lemma.get(word, 0)
        if got != 0:
            return got
        got = None
        c = self._forms()
        if c is not None and word:
            ws = tuple({word, word.lower()})
            q = ",".join("?" * len(ws))
            if c.execute("SELECT 1 FROM entry WHERE headword IN (%s) LIMIT 1" % q, ws).fetchone() is None:
                heads = {r[0] for r in c.execute(
                    "SELECT DISTINCT e.headword FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form IN (%s)"
                    % q, ws).fetchmany(3)}
                if len(heads) == 1:
                    got = heads.pop()
        if len(self._lemma) < 300000:
            self._lemma[word] = got
        return got

    def fold(self, word):
        lem = self.lemma_of(word) if not self.english else None
        return super().fold(lem or word)

    def _tokens_of(self, raw):
        if self.english:
            return super()._tokens_of(raw)
        out = []
        lk = self._lk
        for r in raw:
            s = lk._bare(r, self.G)
            if not s:
                continue
            lem = self.lemma_of(s)
            if lem and s[:1] != s[:1].lower():
                lem = lem[:1].upper() + lem[1:]
            k = super().fold(lem or s)
            if k:
                out.append((lem or s, k))
        return out


_GX = {}


def _gx(gloss):
    g = _GX.get(gloss)
    if g is None:
        g = _GX[gloss] = FormGloss(gloss)
    return g


_ENDING = None                  # in a worker process: set once the count wants no more from it (_working)


def _worker_init(env, ending):
    """A worker process sees the dictionaries the caller sees (a test's, an evaluation's)."""
    global _ENDING
    _ENDING = ending
    import lookup
    if env.get("DICT_DIR"):
        lookup.DICT_DIR = env["DICT_DIR"]


def _read_rows(args):
    code, gloss, rows = args
    gx = _gx(gloss)
    out = []
    for ref, src, dst in rows:
        if _ENDING is not None and _ENDING.value:
            break
        try:
            f = units_of(code, src)
        except Exception:               # noqa: BLE001  one sentence the reader refuses is left out, not the chunk
            f = []
        e = gx.tokens(dst)
        if f and e and len(f) <= MAX_WORDS and len(e) <= MAX_WORDS:
            out.append((ref, f, e))
    return out


def _named_rows(args):
    code, gloss, texts = args
    return [(t, named_of(code, gloss, t)) for t in texts if _ENDING is None or not _ENDING.value]


@contextlib.contextmanager
def _working(workers):
    """The worker processes, for as long as they are needed.  They are told to end, and end between two sentences: one
    ended by terminate() in the middle of writing its result left the pool waiting for the rest for ever (a Stop that
    never ended, 1 in some hundreds).

    EACH IS A NEW PYTHON (spawn), never a fork of the server: a fork takes with it the locks the server's other threads
    hold at that moment, and one of them in a dictionary (the page asking its row) left the worker waiting for SQLite's
    lock for ever, and the count with it (a0.8.8)."""
    import lookup
    ctx = multiprocessing.get_context("spawn")
    ending = ctx.RawValue("b", 0)
    pool = ctx.Pool(workers, initializer=_worker_init, initargs=({"DICT_DIR": lookup.DICT_DIR}, ending))
    try:
        yield pool
    finally:
        ending.value = 1
        pool.close()
        pool.join()


# ------------------------------------------------------------------ the aligner on numpy
def _np():
    try:
        import numpy
        return numpy
    except ImportError:
        return None


class _Side(object):
    """One direction's training set: for every target word of every pair, the block of its candidate sources (the
    NULL word first, then the pair's source words), held as chunks of int32 arrays."""

    def __init__(self, np, A, Aoff, B, Boff, nA, nB, chunk_pairs=20000):
        self.np, self.nA, self.nB = np, nA, nB
        P = len(Aoff) - 1
        self.chunks = []
        keys = []
        for lo in range(0, P, chunk_pairs):
            hi = min(P, lo + chunk_pairs)
            ch = self._build(A, Aoff, B, Boff, lo, hi)
            keys.append(np.unique(ch["key"]))
            self.chunks.append(ch)
        self.keys = np.unique(np.concatenate(keys)) if keys else np.zeros(0, np.int64)
        for ch in self.chunks:
            ch["cid"] = np.searchsorted(self.keys, ch.pop("key")).astype(np.int32)
        self.src_of = (self.keys // nB).astype(np.int32)
        self.t = None

    def _build(self, A, Aoff, B, Boff, lo, hi):
        np = self.np
        la = (Aoff[lo + 1:hi + 1] - Aoff[lo:hi]).astype(np.int64)
        lb = (Boff[lo + 1:hi + 1] - Boff[lo:hi]).astype(np.int64)
        ma = la + 1
        size = ma * lb
        start = np.concatenate(([0], np.cumsum(size)[:-1]))
        total = int(size.sum())
        rep = np.repeat(np.arange(hi - lo), size)
        local = np.arange(total, dtype=np.int64) - start[rep]
        mar = ma[rep]
        j = local // mar
        i = local % mar                                  # 0 the NULL word, then the pair's source words
        aid = np.where(i == 0, self.nA, A[np.maximum(Aoff[lo:hi][rep] + i - 1, 0)])
        bid = B[Boff[lo:hi][rep] + j]
        gpair = np.repeat(np.arange(hi - lo), lb)
        gbase = np.concatenate(([0], np.cumsum(lb)[:-1]))
        gj = np.arange(int(lb.sum()), dtype=np.int64) - gbase[gpair]
        gstart = start[gpair] + gj * ma[gpair]
        return {"key": aid.astype(np.int64) * self.nB + bid, "gstart": gstart.astype(np.int64),
                "gsize": ma[gpair].astype(np.int32), "i": i.astype(np.int32)}

    def train(self, iterations=ITERATIONS, check=None):
        np = self.np
        K = len(self.keys)
        t = np.ones(K, np.float64)
        for _it in range(iterations):
            count = np.zeros(K, np.float64)
            for ch in self.chunks:
                if check is not None:
                    check()
                if not len(ch["cid"]):
                    continue
                p = t[ch["cid"]]
                z = np.add.reduceat(p, ch["gstart"])
                z[z <= 0] = 1.0
                count += np.bincount(ch["cid"], weights=p / np.repeat(z, ch["gsize"]), minlength=K)
            tot = np.bincount(self.src_of, weights=count, minlength=self.nA + 1)
            tot[tot <= 0] = 1.0
            t = count / tot[self.src_of]
        self.t = t

    def best(self):
        """For every target word, in pair order: the index of its likeliest source word in its pair, -1 the NULL
        word (which wins a tie, as in wordalign.links)."""
        np = self.np
        out = []
        for ch in self.chunks:
            if not len(ch["cid"]):
                out.append(np.zeros(0, np.int32))
                continue
            p = self.t[ch["cid"]]
            m = np.maximum.reduceat(p, ch["gstart"])
            big = np.int32(1 << 30)
            cand = np.where(p >= np.repeat(m, ch["gsize"]), ch["i"], big)
            out.append(np.minimum.reduceat(cand, ch["gstart"]).astype(np.int32) - 1)
        return np.concatenate(out) if out else np.zeros(0, np.int32)


def _links(bf, bb):
    """wordalign.links on the two directions' choices: `bf[j]` the source index of gloss word j (-1 none), `bb[i]` the
    gloss index of source word i (-1 none).  -> {(i, j)}."""
    out = {(i, j) for j, i in enumerate(bf) if i >= 0 and bb[i] == j}
    grew = True
    while grew:
        grew = False
        for j, i in enumerate(bf):
            if i >= 0 and (i, j) not in out and ((i, j - 1) in out or (i, j + 1) in out):
                out.add((i, j))
                grew = True
    taken = {j for _i, j in out}
    linked = {i for i, _j in out}
    for i, j in enumerate(bb):
        if i not in linked and j >= 0 and j not in taken:
            out.add((i, j))
            taken.add(j)
    return out


# ------------------------------------------------------------------ compiling one pair
def _work_dir(code, gloss):
    return path_for(code, gloss) + ".work"


def _clear_work(work):
    """The pair's work folder away, once its count is done.  Only one compile() made: it holds its stamp."""
    if os.path.isfile(os.path.join(work, "stamp")) and not os.path.islink(work):
        shutil.rmtree(work, ignore_errors=True)


def _corpus_stamp(code, gloss):
    return _stamp(corpus_path(code, gloss))


def _rows(cp):
    """Every pair of the collection: ("p:<id>", src, dst) from `pair`, ("x:<id>", ...) from `xpair` (its
    collections lib/corpus.py PAIR_GROUPS names, never a pivoted row)."""
    import corpus as corpusmod
    c = _ro(cp)
    try:
        for r in c.execute("SELECT id, src, dst FROM pair ORDER BY id"):
            yield "p:%d" % r[0], r[1], r[2]
        tabs = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "xpair" in tabs:
            colls = tuple(corpusmod.PAIR_GROUPS)
            for r in c.execute("SELECT id, src, dst FROM xpair WHERE piv = 0 AND coll IN (%s) ORDER BY id" % (
                    ",".join("?" * len(colls))), colls):
                yield "x:%d" % r[0], r[1], r[2]
    finally:
        c.close()


def _phrase_candidates(A, Aoff, n_ids):
    """The sequences of PHRASE_LENGTHS units, side by side in a sentence, that PHRASE_MIN sentences hold and that
    stand together PHRASE_LIFT times likelier than their parts apart.  A longer one only where both its shorter
    halves are frequent (Agrawal & Srikant's pruning).  -> {(id, ...): (count, lift)}."""
    np = _np()
    if np is not None:
        return _phrase_candidates_np(np, A, Aoff, n_ids)
    total = len(A)
    uni = collections.Counter(A)
    sid = []
    for p in range(len(Aoff) - 1):
        sid.extend([p] * (Aoff[p + 1] - Aoff[p]))
    out, frequent = {}, {1: None}
    for L in sorted(PHRASE_LENGTHS):
        cnt = collections.Counter()
        prev = frequent.get(L - 1)
        for i in range(total - L + 1):
            if sid[i] != sid[i + L - 1]:
                continue
            t = tuple(A[i:i + L])
            if prev is not None and (t[:-1] not in prev or t[1:] not in prev):
                continue
            cnt[t] += 1
        keep = {t: c for t, c in cnt.items() if c >= PHRASE_MIN}
        frequent[L] = keep
        for t, c in keep.items():
            exp = float(total)
            for x in t:
                exp *= uni[x] / float(total)
            lift = c / exp if exp > 0 else 0.0
            if lift >= PHRASE_LIFT:
                out[t] = (c, lift)
    return out


def _phrase_candidates_np(np, A, Aoff, n_ids):
    """_phrase_candidates on arrays: each sequence a code, its shorter halves looked up among the frequent ones."""
    A = np.asarray(A, np.int64)
    off = np.asarray(Aoff, np.int64)
    total = len(A)
    uni = np.bincount(A, minlength=n_ids).astype(np.float64)
    sid = np.repeat(np.arange(len(off) - 1), np.diff(off))
    N = np.int64(n_ids)
    out = {}
    # level L: for every start i, the code of A[i:i+L] as (index of A[i:i+L-1] among level L-1's frequent) * N + last
    prev_code = A.copy()                # level 1: the id itself
    prev_valid = np.ones(total, bool)
    prev_freq = None
    for L in range(2, max(PHRASE_LENGTHS) + 1):
        m = total - L + 1
        if m <= 0:
            break
        valid = prev_valid[:m] & prev_valid[1:m + 1] & (sid[:m] == sid[L - 1:L - 1 + m])
        if prev_freq is None:
            head = prev_code[:m]
        else:
            head = np.searchsorted(prev_freq, prev_code[:m])
        code = head * N + A[L - 1:L - 1 + m]
        code = np.where(valid, code, -1)
        u, c = np.unique(code[valid], return_counts=True)
        freq = u[c >= PHRASE_MIN]
        is_f = np.zeros(m, bool)
        if len(freq):
            pos = np.searchsorted(freq, code)
            pos = np.minimum(pos, len(freq) - 1)
            is_f = valid & (freq[pos] == code)
        if L in PHRASE_LENGTHS and len(freq):
            idx = np.nonzero(is_f)[0]
            first = {}
            for i in idx.tolist():
                k = int(code[i])
                if k not in first:
                    first[k] = i
            cnt = dict(zip(u.tolist(), c.tolist()))
            for k, i in first.items():
                t = tuple(int(x) for x in A[i:i + L])
                exp = float(total) * float(np.prod(uni[list(t)] / total))
                lift = cnt[k] / exp if exp > 0 else 0.0
                if lift >= PHRASE_LIFT:
                    out[t] = (int(cnt[k]), lift)
        # the next level reads a start's code only where both its halves are frequent: the start's own (is_f) and the
        # next start's (is_f shifted), checked there
        prev_code = np.where(is_f, code, -1)
        prev_valid = is_f
        prev_freq = freq
    return out


def _phrase_grams(fs, links, es, ekey, esurf, refs_p, cands, got_ph):
    """One pair's phrases: each candidate sequence it holds, and the gloss words' n-grams (PHRASE_ENGLISH at most,
    side by side) that are linked to the sequence, or to nothing, with one linked to it at least.  Counted once a
    sentence."""
    src_of = collections.defaultdict(set)
    for i, j in links:
        src_of[j].add(i)
    seen = set()
    for L in PHRASE_LENGTHS:
        for i in range(len(fs) - L + 1):
            t = tuple(fs[i:i + L])
            if t not in cands or t in seen:
                continue
            seen.add(t)
            span = set(range(i, i + L))
            ok = [not src_of.get(j) or bool(src_of[j] & span) for j in range(len(es))]
            mine = [bool(src_of.get(j, set()) & span) for j in range(len(es))]
            g = got_ph.get(t)
            if g is None:
                g = got_ph[t] = [0, {}]
            g[0] += 1
            grams = set()
            for a in range(len(es)):
                for b in range(a + 1, min(len(es), a + PHRASE_ENGLISH) + 1):
                    if not ok[b - 1]:
                        break
                    if any(mine[a:b]):
                        grams.add((a, b))
            for a, b in grams:
                k = " ".join(ekey[es[j]] for j in range(a, b))
                h = g[1].get(k)
                if h is None:
                    h = g[1][k] = [0, {}, []]
                h[0] += 1
                sh = " ".join(_shown(esurf[j], j) for j in range(a, b))
                if len(h[1]) < 8 or sh in h[1]:
                    h[1][sh] = h[1].get(sh, 0) + 1
                if len(h[2]) < EXAMPLES:
                    h[2].append(refs_p)


def _phrase_earned(got_ph, df, n_pairs, parts_keys, stop, filler=(), preps=(), noise=()):
    """The phrases that enter: an English n-gram of PHRASE_HITS sentences and PHRASE_SHARE of the sequence's, MIN_LIFT
    times likelier in them than in the collection, and not what the parts' own equivalents say: a content word of it
    none of them names (مثل این که: "seem"), or, an n-gram of function words alone, one of them none names ("as
    if": مثل "like, as", که "that").  A shorter n-gram inside a kept longer one of nearly its count goes ("though" in
    "as though").  -> {seq: [(key, shown, count, share, lift, refs)]}."""
    out = {}
    for t, (n, grams) in got_ph.items():
        cover = set()
        for x in t:
            named, (al, said) = parts_keys.get(x, (set(), (0, [])))
            cover |= named
            # the part's own sentences' equivalent, the phrase's sentences taken out: mel's "seem" came from mel ta
            rest = max(0, al - n)
            for k, c in said:
                inside = max([h[0] for g, h in grams.items() if (" %s " % k) in (" %s " % g)], default=0)
                if c - inside >= max(MIN_HITS, MIN_SHARE * rest):
                    cover |= set(k.split(" "))
        good = []
        for k, h in grams.items():
            c = h[0]
            if c < max(PHRASE_HITS, PHRASE_SHARE * n):
                continue
            p = df.get(k, 0) / float(n_pairs or 1)
            lift = (c / float(n)) / p if p > 0 else 0.0
            if lift < MIN_LIFT:
                continue
            toks = [x for x in k.split(" ") if x not in filler]
            if not toks:
                continue
            content = [x for x in toks if x not in stop]
            if content:
                if all(x in cover for x in content):
                    continue
            elif all(x in cover for x in toks) or (len(toks) == 1 and (toks[0] in preps or toks[0] in noise)):
                continue                # "as" alone of مثل اینکه, "on" of pazartesi gün
            good.append((k, h, lift))
        good.sort(key=lambda x: (-x[1][0], -len(x[0]), x[0]))
        kept = []
        for k, h, lift in sorted(good, key=lambda x: (-len(x[0].split(" ")), -x[1][0])):
            if any((" %s " % k) in (" %s " % k2) and h[0] <= 1.5 * h2[0] for k2, h2, _l in kept):
                continue
            kept.append((k, h, lift))
        kept.sort(key=lambda x: (-x[1][0], x[0]))
        res = []
        for k, h, lift in kept[:PHRASE_EQUIVALENTS]:
            top = max(h[1].values())
            shown = min((s for s, c in h[1].items() if c * 2 >= top), key=lambda s: (len(s), s))
            res.append((k, shown, h[0], h[0] / float(n), lift, list(h[2])))
        if res:
            out[t] = res
    return out


def compile(code, gloss, say=None, cancel=None, workers=None, force=False, keep=False):
    """Count, for every lemma and unit of the language `code`, its equivalents in `gloss` from the pair's sentence
    collection, and keep them in path_for(code, gloss).  `say(step, done, total)` reports progress (step: "reading",
    "aligning", "counting", "naming", "writing", "composing"); `cancel()` true stops between two chunks, keeping what
    was read in the work folder, so the next call resumes.  `workers` processes read the sentences (default: the
    computer's cores but two, eight at most; 1 reads here).  `keep`: the work folder is kept once done (a measure
    that compiles again reads nothing again).  -> {"state": "done" | "stopped" | "no collection" |
    "too few pairs" | "kept", "pairs", "words", "seconds", "resumed", "through", "aligner"}."""
    t0 = time.time()
    say = say or (lambda step, done, total: None)

    def check():
        if cancel is not None and cancel():
            raise Stopped()
    L = languages.get_or_default(code)
    G = languages.gloss_or_default(gloss)
    out = path_for(code, gloss)
    cp = corpus_path(code, gloss)
    stamp = "%s rules=%d format=%d" % (_corpus_stamp(code, gloss), RULES, FORMAT)
    if not force and os.path.isfile(out):
        try:
            c = _ro(out)
            m = dict(c.execute("SELECT key, value FROM meta"))
            c.close()
            if m.get("state") == "done" and m.get("stamp") == stamp and os.path.isfile(cp):
                if not keep:
                    _clear_work(_work_dir(code, gloss))         # what a count finished on a0.8.7 left (209 MB, fa-en)
                return {"state": "kept", "pairs": int(m.get("pairs", 0)), "words": int(m.get("words", 0)),
                        "seconds": 0.0, "resumed": 0, "through": m.get("through", "")}
        except sqlite3.Error:
            pass
    if not os.path.isfile(cp):
        if L.code != "en" and G.code != "en":
            return _compose(code, gloss, say, check, t0)
        return {"state": "no collection", "pairs": 0, "words": 0, "seconds": 0.0, "resumed": 0, "through": ""}
    if workers is None:
        workers = max(1, min(8, (os.cpu_count() or 2) - 2))
    work = _work_dir(code, gloss)
    os.makedirs(work, exist_ok=True)
    mf = os.path.join(work, "stamp")
    read_stamp = "%s rules=%d format=%d" % (_corpus_stamp(code, gloss), READ_RULES, FORMAT)
    if os.path.isfile(mf) and open(mf).read() != read_stamp:
        shutil.rmtree(work)
        os.makedirs(work)
    with open(mf, "w") as f:
        f.write(read_stamp)
    try:
        # 1. READ every pair, a chunk a file
        chunks, buf = [], []
        for row in _rows(cp):
            buf.append(row)
            if len(buf) >= CHUNK:
                chunks.append(buf)
                buf = []
        if buf:
            chunks.append(buf)
        n_rows = sum(len(x) for x in chunks)
        files = [os.path.join(work, "read-%05d.pkl" % k) for k in range(len(chunks))]
        todo = [k for k in range(len(chunks)) if not os.path.isfile(files[k])]
        resumed = len(chunks) - len(todo)
        done = resumed
        say("reading", done, len(chunks))

        def put(k, got):
            tmp = files[k] + ".tmp"
            with open(tmp, "wb") as f:
                pickle.dump(got, f, protocol=4)
            os.replace(tmp, files[k])
        if workers <= 1:
            for k in todo:
                check()
                put(k, _read_rows((code, gloss, chunks[k])))
                done += 1
                say("reading", done, len(chunks))
        else:
            with _working(workers) as pool:
                for k, got in zip(todo, pool.imap(_read_rows, [(code, gloss, chunks[k]) for k in todo])):
                    put(k, got)
                    done += 1
                    say("reading", done, len(chunks))
                    check()
        chunks = buf = None
        # 2. IDS, and the gloss language's counts (GlossIndex.share, stop)
        gx = FormGloss(G.code)
        fv, ev = {}, {}
        ftext, fcontent = [], []
        A, Aoff, B, Boff = [], [0], [], [0]
        refs, esurf = [], []
        alt_id, alts, ALT = {(): 0}, [()], []
        caps = {}
        alts_of = collections.defaultdict(set)          # a form's other lemmas (بخشی: بخشیدن, بخش), for phrases
        for path in files:
            check()
            with open(path, "rb") as f:
                for ref, fs, es in pickle.load(f):
                    for tok in fs:
                        key, text, content = tok[:3]
                        i = fv.get(key)
                        if i is None:
                            i = fv[key] = len(fv)
                            ftext.append(text)
                            fcontent.append(bool(content))
                        A.append(i)
                        alt = tuple(tok[3]) if len(tok) > 3 else ()
                        if alt and len(alts_of[i]) < MAX_LEMMAS * 2:
                            alts_of[i].update(alt)
                        a = alt_id.get(alt)
                        if a is None:
                            a = alt_id[alt] = len(alts)
                            alts.append(alt)
                        ALT.append(a)
                    Aoff.append(len(A))
                    ks = set()
                    for x, (s, k) in enumerate(es):
                        j = ev.get(k)
                        if j is None:
                            j = ev[k] = len(ev)
                        B.append(j)
                        ks.add(k)
                        if x > 0:                       # wordsense.GlossIndex.keys_cased: mid-sentence, capitalised
                            cs = caps.get(k)
                            if cs is None:
                                cs = caps[k] = [0, 0]
                            cs[0] += 1
                            if s[:1] != s[:1].lower():
                                cs[1] += 1
                    Boff.append(len(B))
                    gx.n += 1
                    for k in ks:
                        gx.df[k] = gx.df.get(k, 0) + 1
                    refs.append(ref)
                    esurf.append([s for s, _k in es])
        n_pairs = len(refs)
        if n_pairs < wordalign_min_pairs():
            _finish_empty(out, stamp, n_pairs, t0, "too few pairs", work)
            if L.code != "en" and G.code != "en":
                return _compose(code, gloss, say, check, t0)    # fa-it: 271 pairs of its own; through English
            return {"state": "too few pairs", "pairs": n_pairs, "words": 0, "seconds": round(time.time() - t0, 1),
                    "resumed": 0, "through": ""}
        # 2b. PHRASE CANDIDATES: sequences of units that stand together far more often than their parts predict
        cands = _phrase_candidates(A, Aoff, len(fv)) if PHRASES else {}
        got_ph = {}
        # 3. ALIGN, both directions
        say("aligning", 0, 2)
        np = _np()
        aligner = "numpy" if np is not None else "wordalign"
        if np is not None:
            A_, Aoff_ = np.asarray(A, np.int32), np.asarray(Aoff, np.int64)
            B_, Boff_ = np.asarray(B, np.int32), np.asarray(Boff, np.int64)
            fwd = _Side(np, A_, Aoff_, B_, Boff_, len(fv), len(ev))
            fwd.train(check=check)
            bf_all = fwd.best()
            fwd = None
            say("aligning", 1, 2)
            bwd = _Side(np, B_, Boff_, A_, Aoff_, len(ev), len(fv))
            bwd.train(check=check)
            bb_all = bwd.best()
            bwd = None
            bf_all, bb_all = bf_all.tolist(), bb_all.tolist()
        else:
            bf_all, bb_all = _align_pure(A, Aoff, B, Boff, len(fv), len(ev), check)
        say("aligning", 2, 2)
        # 4. COUNT what each word's sentences give it
        ekey = [None] * len(ev)
        for k, j in ev.items():
            ekey[j] = k
        stop = gx.stop()
        noise = gx.noise()
        unal = collections.Counter()
        got = {}
        for p in range(n_pairs):
            if p % 20000 == 0:
                check()
                say("counting", p, n_pairs)
            a0, a1, b0, b1 = Aoff[p], Aoff[p + 1], Boff[p], Boff[p + 1]
            fs, es, fa = A[a0:a1], B[b0:b1], ALT[a0:a1]
            links = _links(bf_all[b0:b1], bb_all[a0:a1])
            by = collections.defaultdict(list)
            for i, j in links:
                by[i].append(j)
            if cands:
                _phrase_grams(fs, links, es, ekey, esurf[p], refs[p], cands, got_ph)
            seen = set()
            for i, f in enumerate(fs):
                if not fcontent[f] or f in seen:
                    continue
                seen.add(f)
                js = sorted(by.get(i, ()))
                if not js:
                    unal[(f, fa[i])] += 1
                    continue
                keys = [ekey[es[j]] for j in js]
                keep_j = [j for j, k in zip(js, keys) if k not in stop and k not in noise] or js
                k = " ".join(ekey[es[j]] for j in keep_j)
                shown = " ".join(_shown(esurf[p][j], j) for j in keep_j)
                g = got.get((f, fa[i], k))
                if g is None:
                    got[(f, fa[i], k)] = [1, {shown: 1}, [refs[p]]]
                else:
                    g[0] += 1
                    if len(g[1]) < 8 or shown in g[1]:
                        g[1][shown] = g[1].get(shown, 0) + 1
                    if len(g[2]) < EXAMPLES:
                        g[2].append(refs[p])
        # 4b. how many sentences of the whole collection each phrase's English n-gram is in (its lift)
        need = {k for _n, grams in got_ph.values() for k, h in grams.items() if h[0] >= PHRASE_HITS}
        df_ph = collections.Counter()
        if need:
            for p in range(n_pairs):
                ks = [ekey[j] for j in B[Boff[p]:Boff[p + 1]]]
                seen_g = set()
                for a in range(len(ks)):
                    for b in range(a + 1, min(len(ks), a + PHRASE_ENGLISH) + 1):
                        g = " ".join(ks[a:b])
                        if g in need:
                            seen_g.add(g)
                df_ph.update(seen_g)
        got_ph = {t: g for t, g in got_ph.items() if any(h[0] >= PHRASE_HITS for h in g[1].values())}
        A = B = Aoff = Boff = bf_all = bb_all = esurf = ALT = None
        # 5. NAMED: what the dictionaries give each lemma a candidate may go to
        texts = []
        seen_t = set()
        for (f, a, _k) in got:
            for t in (ftext[f],) + alts[a]:
                if t not in seen_t:
                    seen_t.add(t)
                    texts.append(t)
        for t in {x for seq in got_ph for f in seq for x in (ftext[f],) + tuple(alts_of.get(f, ()))}:
            # a phrase's parts, grammar's words too, and their forms' other lemmas
            if t not in seen_t:
                seen_t.add(t)
                texts.append(t)
        named = {}
        say("naming", 0, len(texts))
        step = 200
        batches = [texts[i:i + step] for i in range(0, len(texts), step)]
        if workers <= 1 or len(texts) < 2000:
            for bi, b in enumerate(batches):
                check()
                for t, eqs in _named_rows((code, G.code, b)):
                    named[t] = eqs
                say("naming", min(len(texts), (bi + 1) * step), len(texts))
        else:
            with _working(workers) as pool:
                for bi, res in enumerate(pool.imap(_named_rows, [(code, G.code, b) for b in batches])):
                    for t, eqs in res:
                        named[t] = eqs
                    say("naming", min(len(texts), (bi + 1) * step), len(texts))
                    check()
        common = wordsense.common_keys(gx)
        # 5b. ATTRIBUTION: a sentence's equivalent goes to the first of the form's lemmas the dictionaries name it
        # under, else to its first lemma (زن is woman under زن, not under زدن; کار work under کار, not کشتن)
        nkeys = {}

        def nk_of(t):
            got_k = nkeys.get(t)
            if got_k is None:
                got_k = nkeys[t] = _named_keys(gx, named.get(t) or ())
            return got_k
        lem = {}                                        # lemma text -> [n, aligned, {key: [count, shown, refs]}]
        for (f, a, k), g in got.items():
            cands_l = (ftext[f],) + alts[a]
            t = next((x for x in cands_l if k in nk_of(x)), cands_l[0])
            r = lem.setdefault(t, [0, 0, {}])
            r[0] += g[0]
            r[1] += g[0]
            h = r[2].get(k)
            if h is None:
                r[2][k] = g
            else:
                h[0] += g[0]
                for sh, c in g[1].items():
                    h[1][sh] = h[1].get(sh, 0) + c
                h[2].extend(g[2][:max(0, EXAMPLES - len(h[2]))])
        for (f, _a), c in unal.items():
            lem.setdefault(ftext[f], [0, 0, {}])[0] += c
        got = unal = None
        # 6. WRITE, under the earned rule
        say("writing", 0, len(lem))
        rows = []
        for t, (n, al, cs) in lem.items():
            kept = _earned(gx, common, al, list(cs.items()), nk_of(t), caps)
            if kept and FORM_CHECK and any(r[6] and not r[4] for r in kept):
                kept = _form_checked(kept, HEAD_POS(code, t), lambda w: VERB_ONLY(gloss, w))
            if kept:
                rows.append((t, fold(code, t), n, al, kept))
        # 6b. PHRASES, under their own rule: what the parts say is no phrase
        # what each part says: the dictionaries' equivalents, and its own sentences' commonest (earned or not), each
        # with its count and the part's aligned sentences, to be read without the phrase's own (_phrase_earned)
        said_of = {t: (al, [(k, c) for k, _sh, c, _s, _nm, _r, _e in kept[:5]]) for t, _f, _n, al, kept in rows}
        parts_keys = {}
        for seq in got_ph:
            for f in seq:
                if f not in parts_keys:
                    t = ftext[f]
                    named_f = {x for u in (t,) + tuple(alts_of.get(f, ())) for k in nk_of(u) for x in k.split(" ")}
                    said_f = said_of.get(t, (0, []))
                    for u in alts_of.get(f, ()):     # پریدن از "full of": پر's own "full" is what the part says
                        al_u, kept_u = said_of.get(u, (0, []))
                        said_f = (said_f[0] + al_u, said_f[1] + kept_u)
                    parts_keys[f] = (named_f | {fold(code, t)}, said_f)
        # a gloss word the translations write with a capital inside a sentence is a name: it says nothing a part
        # does not (Zor fen, "Zor goes")
        names = {k for k, cs in caps.items() if cs[0] >= 2 and cs[1] >= NAME_CAPS * cs[0]}
        for f in parts_keys:
            parts_keys[f][0].update(names)
        ph_rows = []
        filler = ({gx.fold(w) for w in PHRASE_FILLER_EN} | set(PHRASE_FILLER_EN)) if gx.english else set()
        preps = ({gx.fold(w) for w in PHRASE_PREPOSITIONS_EN} | set(PHRASE_PREPOSITIONS_EN)) if gx.english else set()
        for seq, eqs in _phrase_earned(got_ph, df_ph, n_pairs, parts_keys, gx.closed(), filler, preps,
                                       gx.noise()).items():
            ph_rows.append(("\t".join(fv_key(fv, f) for f in seq), " ".join(ftext[f] for f in seq), got_ph[seq][0],
                            cands[seq][1], eqs))
        got_ph = None
        n_words = _write(out, stamp, rows, {"pairs": n_pairs, "rows": n_rows, "aligner": aligner, "through": "",
                                            "code": L.key, "gloss": G.code}, t0, ph_rows)
        if not keep:
            _clear_work(work)
        close_all()
        return {"state": "done", "pairs": n_pairs, "words": n_words, "seconds": round(time.time() - t0, 1),
                "resumed": resumed, "through": "", "aligner": aligner}
    except Stopped:
        return {"state": "stopped", "pairs": 0, "words": 0, "seconds": round(time.time() - t0, 1), "resumed": 0,
                "through": ""}


def wordalign_min_pairs():
    """The Words builder's: a translation model learns nothing from a handful of sentences (wordpack.ALIGN_MIN_PAIRS)."""
    return MIN_PAIRS


MIN_PAIRS = 2000


def fv_key(fv, f):
    # the folded key of id f (the inverse of fv, built once)
    inv = fv.get("\x00inv")
    if inv is None:
        inv = [None] * len(fv)
        for k, i in fv.items():
            inv[i] = k
        fv["\x00inv"] = inv
    return inv[f]


def _shown(surface, j):
    """How a gloss word is written in the table: as the sentence writes it, but for the sentence's first word, whose
    capital is the sentence's (a capital kept where the rest of it is one too: "I", "UN")."""
    if j == 0 and surface[:1].isupper() and not (len(surface) > 1 and surface[1:2].isupper()) and surface != "I":
        return surface[:1].lower() + surface[1:]
    return surface


def _named_keys(gx, texts):
    """The keys of the dictionaries' equivalents: each as one key (its words' keys joined, "to go" -> go), and its
    words but the gloss language's noise."""
    out = set()
    noise = gx.noise()
    for t in texts:
        t = t[3:] if t.lower().startswith("to ") and gx.english else t
        ks = [k for _s, k in gx.tokens(t)]
        if not ks:
            continue
        out.add(" ".join(ks))
        content = [k for k in ks if k not in noise]
        if content:
            out.add(" ".join(content))
    return out


def _earned(gx, common, n, cands, nk, caps=None):
    """The equivalents of one word, those that enter by wordsense.find's rule on the aligned sentences first (earned
    1), then the rest (earned 0), MAX_EQUIVALENTS in all.  `n` the word's aligned sentences, `cands` [(key, [count,
    {shown: count}, refs])], `nk` the dictionaries' keys, `caps` {gloss key: [mid-sentence, capitalised]}: a gloss word
    the translations write with a capital nearly every time it stands inside a sentence is a name (find's: Ellen,
    Moore), never a translation it does not name.  -> [(key, shown, count, share, named, refs, earned)], or []
    where none entered."""
    if n <= 0 or not cands:
        return []
    # a named one is kept though common: the dictionary's line is that word alone (رفتن "to go"), which the builder
    # keeps as `small` (wordsense.find, strict_sort)
    named = [(k, g) for k, g in cands if k in nk]
    need = max(MIN_HITS, int(math.ceil((EXTRA_SHARE if named else MIN_SHARE) * n)))
    out = [(k, g, 1) for k, g in named]
    for k, g in cands:
        if k in nk or k in common or g[0] < need or len(k) < 2 or k.isdigit():
            continue
        parts = k.split(" ")
        if all(x in common for x in parts):
            continue
        if caps and any((caps.get(x) or (0, 0))[0] >= 2 and caps[x][1] >= NAME_CAPS * caps[x][0] for x in parts
                        if x not in common):
            continue
        p = min(gx.share(x) for x in parts) if len(parts) > 1 else gx.share(k)
        if p <= 0 or (g[0] / float(n)) / p < MIN_LIFT:
            continue
        out.append((k, g, 0))
    if not out and not KEEP_UNEARNED_WORDS:
        return []
    out.sort(key=lambda x: (-x[1][0], -x[2], x[0]))
    out = [(k, g, nm, 1) for k, g, nm in out]
    took = {k for k, _g, _nm, _e in out}
    rest = sorted(((k, g, 0, 0) for k, g in cands if k not in took), key=lambda x: (-x[1][0], x[0]))
    out = out[:MAX_EQUIVALENTS] + rest[:max(0, MAX_EQUIVALENTS - len(out))]
    res = []
    for k, g, nm, earned in out:
        shown = min(g[1], key=lambda s: (-g[1][s], len(s), s))
        # the shortest of the spellings written at least half as often as the commonest (go, not goes)
        top = g[1][shown]
        shown = min((s for s, c in g[1].items() if c * 2 >= top), key=lambda s: (len(s), s))
        low = [s for s in g[1] if s == s.lower()]
        if shown != shown.lower() and low:
            shown = max(low, key=lambda s: (g[1][s], -len(s)))      # "lion", not "Lion" of "The Lion King"
        res.append((k, shown, g[0], g[0] / float(n), nm, list(g[2]), earned))
    return res


def _write(out, stamp, rows, meta, t0, phrases=()):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + ".tmp"
    if os.path.exists(tmp):
        os.unlink(tmp)
    c = sqlite3.connect(tmp)
    c.executescript(SCHEMA)
    n_eq = 0
    seen = set()
    for wid, (text, key, n, al, kept) in enumerate(rows, 1):
        if key in seen:
            continue
        seen.add(key)
        c.execute("INSERT INTO word (id, folded, text, n, aligned) VALUES (?,?,?,?,?)", (wid, key, text, n, al))
        for rank, (k, shown, cnt, share, nm, refs, earned) in enumerate(kept):
            c.execute("INSERT INTO equivalent VALUES (?,?,?,?,?,?,?,?)",
                      (wid, k, shown, cnt, round(share, 4), nm, earned, rank))
            c.executemany("INSERT INTO example VALUES (?,?,?)", [(wid, k, r) for r in refs])
            n_eq += 1
    for pid, (key, text, n, lift, eqs) in enumerate(phrases, 1):
        c.execute("INSERT INTO phrase VALUES (?,?,?,?,?)", (pid, key, text, n, round(lift, 2)))
        for rank, (k, shown, cnt, share, elift, refs) in enumerate(eqs):
            c.execute("INSERT INTO phrase_equivalent VALUES (?,?,?,?,?,?,?,?)",
                      (pid, k, shown, cnt, round(share, 4), round(elift, 1), rank, " ".join(refs)))
    m = dict(meta)
    m["phrases"] = len(phrases)
    m.update({"format": FORMAT, "rules": RULES, "stamp": stamp, "built": time.strftime("%Y-%m-%d"),
              "words": len(seen), "equivalents": n_eq,
              "words_earned": c.execute("SELECT COUNT(DISTINCT word_id) FROM equivalent WHERE earned = 1").fetchone()[0],
              "seconds": round(time.time() - t0, 1), "state": "done"})
    c.executemany("INSERT INTO meta VALUES (?,?)", [(k, str(v)) for k, v in m.items()])
    c.commit()
    c.close()
    close_all()
    os.replace(tmp, out)
    return len(seen)


def _finish_empty(out, stamp, n_pairs, t0, state, work):
    shutil.rmtree(work, ignore_errors=True)
    return {"state": state, "pairs": n_pairs, "words": 0, "seconds": round(time.time() - t0, 1), "resumed": 0,
            "through": ""}


def _align_pure(A, Aoff, B, Boff, nA, nB, check):
    """Without numpy: wordalign's Model 1 tables, and each word's likeliest partner, in the arrays' shape."""
    pairs = [(A[Aoff[p]:Aoff[p + 1]], B[Boff[p]:Boff[p + 1]]) for p in range(len(Aoff) - 1)]
    fwd = wordalign.train(pairs, nA, nB, check=check)
    bwd = wordalign.train([(b, a) for a, b in pairs], nB, nA, check=check)
    bf, bb = [], []
    for fs, es in pairs:
        for e in es:
            bi, bp = -1, fwd.get(nA * nB + e, 0.0)
            for i, s in enumerate(fs):
                q = fwd.get(s * nB + e, 0.0)
                if q > bp:
                    bi, bp = i, q
            bf.append(bi)
        for s in fs:
            bj, bp = -1, bwd.get(nB * nA + s, 0.0)
            for j, e in enumerate(es):
                q = bwd.get(e * nA + s, 0.0)
                if q > bp:
                    bj, bp = j, q
            bb.append(bj)
    return bf, bb


# ------------------------------------------------------------------ a pair without English, through English
def _compose(code, gloss, say, check, t0):
    """xx-yy from xx-en's table and en-yy's: each English equivalent's own equivalents in yy, shares multiplied."""
    L = languages.get_or_default(code)
    G = languages.gloss_or_default(gloss)
    xe, ey = path_for(code, "en"), path_for("en", gloss)
    if not (os.path.isfile(xe) and os.path.isfile(ey)):
        return {"state": "no collection", "pairs": 0, "words": 0, "seconds": 0.0, "resumed": 0, "through": "",
                "missing": [os.path.basename(p) for p in (xe, ey) if not os.path.isfile(p)]}
    out = path_for(code, gloss)
    stamp = "through en %s %s rules=%d format=%d" % (_stamp(xe), _stamp(ey), RULES, FORMAT)
    a, b = _ro(xe), _ro(ey)
    try:
        en_words = {r["folded"]: r["id"] for r in b.execute("SELECT id, folded FROM word")}
        gx = FormGloss(G.code)
        rows = []
        words = a.execute("SELECT id, folded, text, n, aligned FROM word").fetchall()
        say("composing", 0, len(words))
        for wi, w in enumerate(words):
            if wi % 2000 == 0:
                check()
                say("composing", wi, len(words))
            acc = {}
            for e in a.execute("SELECT text, count, share, named FROM equivalent WHERE word_id = ? AND earned = 1",
                               (w["id"],)):
                ew = en_words.get(fold("en", e["text"]))
                if ew is None:
                    for lem in _en_lemmas(e["text"]):
                        ew = en_words.get(fold("en", lem))
                        if ew is not None:
                            break
                if ew is None:
                    continue
                for y in b.execute("SELECT folded, text, share, named FROM equivalent WHERE word_id = ? AND earned = 1",
                                   (ew,)):
                    g = acc.setdefault(y["folded"], [0.0, 0.0, y["text"], 0, e["text"]])
                    g[0] += e["share"] * y["share"]
                    g[1] += e["count"] * y["share"]
                    if e["named"] and y["named"]:
                        g[3] = 1                # a step named at both ends: xx's dictionaries, then English's
            if not acc:
                continue
            nk = _named_keys(gx, named_of(code, G.code, w["text"])) if acc else set()
            kept = []
            for k, (share, cnt, shown, chained, via) in acc.items():
                cnt = int(round(cnt))
                if COMPOSED_BAR == "named":
                    earned = k in nk
                elif COMPOSED_BAR == "chain":
                    earned = k in nk or bool(chained)
                else:
                    earned = k in nk or (cnt >= MIN_HITS and share >= MIN_SHARE)
                if earned or (COMPOSED_BAR != "shares" and cnt >= 1):
                    kept.append((k, shown, max(cnt, 1), share, 1 if k in nk else 0, ["via:" + via], 1 if earned else 0))
            kept.sort(key=lambda x: (-x[6], -x[3], x[0]))
            if kept:
                rows.append((w["text"], w["folded"], w["n"], w["aligned"], kept[:MAX_EQUIVALENTS]))
    finally:
        a.close()
        b.close()
    n_words = _write(out, stamp, rows, {"pairs": 0, "aligner": "composed", "through": "en", "code": L.key,
                                        "gloss": G.code}, t0)
    return {"state": "done", "pairs": 0, "words": n_words, "seconds": round(time.time() - t0, 1), "resumed": 0,
            "through": "en"}


def _en_lemmas(text):
    try:
        import lookup
        return [h["headword"] for h in lookup.headwords("en", text)][:3]
    except Exception:                   # noqa: BLE001  no English dictionary: the text as written only
        return []


def _cli(argv):
    import argparse
    ap = argparse.ArgumentParser(description="Count each word's equivalents in a pair's sentence collection.")
    ap.add_argument("code")
    ap.add_argument("gloss")
    ap.add_argument("--workers", type=int)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    last = [0.0]

    def say(step, done, total):
        if time.time() - last[0] > 5 or done == total:
            last[0] = time.time()
            print("%s %d/%d" % (step, done, total), flush=True)
    print(json.dumps(compile(a.code, a.gloss, say=say, workers=a.workers, force=a.force)))


if __name__ == "__main__":
    _cli(sys.argv[1:])
