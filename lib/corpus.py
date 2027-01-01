#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Sentences somebody has already translated, for the chunk nobody has glossed.

THE DICTIONARY CANNOT CHOOSE.  It lists every sense a word can ever carry --
`شیر` is lion, faucet, tiger and milk -- and the one this sentence means is
exactly what it has no way to say.  A parallel corpus can, without anybody
guessing: here is that word in a whole sentence, and here is what a person
translated that sentence as.  The reader decides, which is the same
arrangement the dictionary panel already has, with better evidence in it.

WHAT THIS IS NOT.  It is not a translation of the chunk in front of the
reader; it is somebody else's sentence that happens to share words with it.
That is why every match is shown with both sides and with the source named,
and why the panel calls it what it is.  Where nothing matches well enough,
nothing is shown -- an honest blank beats a confident irrelevance.

ONE FILE PER PAIR OF LANGUAGES, `corpus/<code>-<gloss>.db`, built by
lib/getcorpus.py from Tatoeba's own exports, downloaded once and kept
nowhere else.  A language with no corpus is read exactly as it is read
today, the way a language with no dictionary is: the panel simply does not
offer this.

THE MATCH IS WEIGHTED BY RARITY, which is the whole reason it works.  A
sentence sharing `و` (and) with the chunk shares nothing; a sentence sharing
`وطن` (homeland) shares the point.  So every word carries the weight of how
FEW sentences hold it -- plain inverse document frequency, counted at build
time over the corpus itself -- and a match made only of common words scores
below the floor and is not shown.
"""
import io
import json
import math
import os
import sqlite3
import sys
import threading

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import languages                                              # noqa: E402

CORPUS_DIR = os.path.join(ROOT, "corpus")

# How many matched sentences a panel is shown.  Three is what fits under a
# dictionary entry without pushing the meaning off the screen.
MAX_PAIRS = 3
# A match has to be worth reading, and the floor CANNOT BE AN ABSOLUTE SCORE.
# Inverse document frequency is measured against the size of the corpus, so a
# number tuned on Persian's 8 454 pairs is above everything a corpus of two
# hundred can produce -- and a small corpus would then match nothing at all,
# silently, forever.  So the floor is a fraction of what the rarest possible
# word is worth: a word appearing in a single sentence scores log(total/2),
# and half of that is the bar.
MIN_SCORE_SHARE = 0.5


def _floor(total):
    """The least a match may score in a corpus of `total` sentences."""
    if total < 4:
        return 0.0                 # too few to say anything about rarity
    return MIN_SCORE_SHARE * math.log(total / 2.0)
# A sentence far longer than the chunk is a worse illustration of it, and the
# corpus has plenty of short ones.
MAX_SRC_CHARS = 220
# How many words of a chunk are carried into the query.  A chunk is two to six
# words and the server caps what it will look up at 400 characters, but this
# module is also a command line, and an unbounded IN clause is somebody's
# whole book arriving as one SQL statement.
MAX_WORDS = 40

# THE SHAPE OF corpus/<code>-<gloss>.db -- SCHEMA below, filled by
# getcorpus.py through create() -- as a number (lib/version.py FORMATS).  The
# database carries none.  RAISE IT when the shape changes so that the Parseh
# before this one would read the sentences wrong; a column an older reader
# never asks for is not such a change.
#
# 2 (a0.8.0): each pair keeps Tatoeba's sentence numbers and authors, which is
# what lets the Words door name where a sentence came from, as CC BY asks; and
# sentences linked only through a third language are kept apart, in `pivot`.
# A format-1 file still reads everywhere (has_numbers() says which it is), but
# a Parseh before a0.8.0 would carry a rebuilt corpus's new columns blindly.
#
# 3 (a0.8.0, the improvements' workstream 5): sentences a person wrote that
# nobody translated into the gloss language, in `solo` with their own index
# `stok`, and the collections they came from in `coll`.  A format-2 file still
# reads everywhere and simply has none (has_solo() says which it is); the
# Words pair's page offers to get the sentences again.
DB_FORMAT = 3

# THE COLLECTIONS OF SENTENCES WITH NO TRANSLATION, in the order the Words
# door draws them (the improvements brief 6.8, decided with the owner): a
# sentence of a later group only fills a place the earlier ones left open.
# Tatoeba's are built here (lib/getcorpus.py); the other two are lane E's
# readers, which put their rows in the same table with their own `coll`,
# `grp` and reference kind.  A collection not named here is drawn last.
SOLO_GROUPS = {"tatoeba": 1, "commonvoice": 2, "treebank": 3}
# A TREEBANK'S ROWS carry its own name as `coll` (UD_Persian-PerDT), so that
# each is credited and can be left out on its own; all of them are the group
# "treebank" names.
TREEBANK_PREFIX = "UD_"


def solo_group(coll):
    """The group of a collection of sentences with no translation."""
    if coll in SOLO_GROUPS:
        return SOLO_GROUPS[coll]
    if coll.startswith(TREEBANK_PREFIX):
        return SOLO_GROUPS["treebank"]
    return max(SOLO_GROUPS.values()) + 1


# THE TRANSLATED COLLECTIONS FROM OUTSIDE TATOEBA (the improvements brief 6.1
# to 6.5) and their group inside source 1, decided with the owner: Tatoeba's
# pairs, CoVoST's and the stories' are equals ("keep them level", group 0);
# then Global Voices (2).  A sentence of a later group only takes a place the
# earlier ones left open.  They are kept in `xpair`, never in `pair`, so the
# reading help never shows one.  A row of a collection not named here (one
# Words no longer uses, in a corpus fetched before) is never drawn.
PAIR_GROUPS = {"tatoeba": 0, "covost": 0, "storybooks": 0, "storyweaver": 0,
               "globalvoices": 2, "mizan": 2}
# MIZAN (a0.8.4): English novels and their Persian translations.  Where English is learned its rows are group 2,
# level with Global Voices; where Persian is learned the studied side is the translation, and its rows are kept in
# COVOST_TRANSLATED_GROUP from the fetch (lib/outside/mizan.py `group`): no corpus from before the rule to mend.
# THE HALF OF CoVoST WHOSE STUDIED SIDE IS ITS TRANSLATION (a0.8.3, fixes.md 2 covost-rank): its own group, after
# every other of source 1 -- a translation from English is used only where nothing written in the language
# exists.  The corpus keeps CoVoST's rows in group 0; the pack moves them (wordpack RULE_COVOST_RANK), by the
# half its ref names (outside.covost.studied_is_translation), so a corpus fetched before a0.8.3 is ranked too.
COVOST_TRANSLATED_GROUP = 3

SCHEMA = """
PRAGMA journal_mode = OFF;
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
-- One human translation each.  `src` is the language being learnt and `dst`
-- is the gloss language, which is the same direction every panel reads in.
-- `src_no`/`dst_no` are Tatoeba's own sentence numbers and `src_by`/`dst_by`
-- their authors ('' where Tatoeba names nobody): a pair's numbers do not
-- change when the corpus is rebuilt, its `id` does.
CREATE TABLE pair (
  id  INTEGER PRIMARY KEY,
  src TEXT NOT NULL,
  dst TEXT NOT NULL,
  src_no INTEGER,
  dst_no INTEGER,
  src_by TEXT,
  dst_by TEXT
);
-- Which sentences hold which word, folded the way lib/lookup.py folds one so
-- that a word looked up in the dictionary and the same word looked for here
-- are the same string.
CREATE TABLE tok (
  word    TEXT NOT NULL,
  pair_id INTEGER NOT NULL
);
-- HOW MANY SENTENCES HOLD IT, not how many times it occurs: the weight a
-- match carries is about how many places a word could have come from.
CREATE TABLE df (
  word TEXT PRIMARY KEY,
  n    INTEGER NOT NULL
);
CREATE INDEX tok_ix ON tok(word);
-- PAIRS LINKED THROUGH A THIRD LANGUAGE (a Persian sentence translated into
-- French, the French one into English), for a pair Tatoeba links directly
-- too rarely to teach from (getcorpus.PIVOT_BELOW).  Never in `pair`: two
-- hops can drift (a gender, a formal "you"), so the reading help, which
-- offers a sentence as what a person translated it as, never sees one; only
-- the Words door reads this table, and says which language it went through.
-- `routes`: how many different middle languages gave this same translation
-- of this sentence -- two agreeing routes are worth more than one.
-- `mid_by`: the middle sentence's author, credited as the other two are (CC
-- BY names every sentence shown).  Added after format 2 was first built and
-- without raising it: no Parseh before a0.8.0 reads `pivot` at all, and a
-- file built without the column still reads (the Words door asks for it and
-- says the middle's author is not known).
CREATE TABLE pivot (
  id     INTEGER PRIMARY KEY,
  src    TEXT NOT NULL,
  dst    TEXT NOT NULL,
  src_no INTEGER,
  dst_no INTEGER,
  src_by TEXT,
  dst_by TEXT,
  via    TEXT NOT NULL,
  mid    TEXT NOT NULL,
  mid_no INTEGER,
  routes INTEGER NOT NULL,
  mid_by TEXT
);
-- the words of a pivoted pair's source sentence, folded as `tok`'s
CREATE TABLE ptok (
  word     TEXT NOT NULL,
  pivot_id INTEGER NOT NULL
);
CREATE INDEX ptok_ix ON ptok(word);
-- SENTENCES WITH NO TRANSLATION (format 3): a sentence of the language learnt
-- that has no direct link to the gloss language and no pivoted pair, inside
-- the corpus's own length range and in the language's own script.  Never in
-- `pair`, so the reading help, which offers a sentence as what a person
-- translated it as, never sees one; only the Words door reads this table, and
-- shows the word's dictionary meaning beside it, never a translation.
--   `coll`   the collection (`tatoeba`; lane E adds `commonvoice` and the
--            treebanks), and `grp` its order inside the source (SOLO_GROUPS)
--   `ref`    the sentence's own reference, of the collection's kind:
--            `solo:<Tatoeba's number>`, a text hash where a collection has none
--   `src_no`, `src_by`: Tatoeba's sentence number and author, as `pair`'s
--            ('' where Tatoeba names nobody; NULL in another collection)
--   `skill`  the author's own declared level in the language, Tatoeba's
--            user_languages export: 0 to 5, 5 the native speaker
--            (getcorpus.NATIVE_SKILL); NULL where the author declared none
--   `licence`, `credit` (JSON: whatever else the collection asks to be named,
--            `{}` for Tatoeba, whose number and author say it)
--   `ana`    a collection's own analysis of the sentence where it has one (the
--            treebanks' lemma and part of speech, read by the Words door to
--            tell whose a shared form is): JSON [[form, lemma, upos], ...] or ''
CREATE TABLE solo (
  id      INTEGER PRIMARY KEY,
  src     TEXT NOT NULL,
  coll    TEXT NOT NULL DEFAULT 'tatoeba',
  grp     INTEGER NOT NULL DEFAULT 1,
  ref     TEXT NOT NULL,
  src_no  INTEGER,
  src_by  TEXT,
  skill   INTEGER,
  licence TEXT NOT NULL DEFAULT '',
  credit  TEXT NOT NULL DEFAULT '{}',
  ana     TEXT NOT NULL DEFAULT ''
);
-- the words of a sentence with no translation, folded as `tok`'s
CREATE TABLE stok (
  word    TEXT NOT NULL,
  solo_id INTEGER NOT NULL
);
CREATE INDEX stok_ix ON stok(word);
-- WHERE EACH COLLECTION CAME FROM, one row a collection the corpus holds: what
-- stays of a fetched file once it is read (its address, the day, its sha256
-- where the file is fixed: the files' digests joined by commas where it was
-- several) and how many of its sentences were kept.  `kind`: 'pairs' (in
-- `xpair`) or 'solo' (in `solo`).  `credit`: what the collection asks to be
-- named, JSON, for every row of it whose own `credit` is '' (a CoVoST pair's
-- credit is the same for all of them; a story's names its own title).
-- `left`: JSON, how many were left out and why (the outside readers' counts).
CREATE TABLE coll (
  key       TEXT PRIMARY KEY,
  grp       INTEGER NOT NULL,
  name      TEXT NOT NULL,
  licence   TEXT NOT NULL,
  url       TEXT NOT NULL DEFAULT '',
  sha256    TEXT NOT NULL DEFAULT '',
  fetched   TEXT NOT NULL DEFAULT '',
  sentences INTEGER NOT NULL DEFAULT 0,
  kind      TEXT NOT NULL DEFAULT 'solo',
  credit    TEXT NOT NULL DEFAULT '',
  left_out  TEXT NOT NULL DEFAULT ''
);
-- PAIRS A PERSON TRANSLATED, FROM OUTSIDE TATOEBA (lib/outside/: CoVoST 2, the
-- stories, Global Voices).  Never in `pair`, so the reading help never
-- shows one; only the Words door reads them (wordpack merges them
-- with `pair` for its build).  The same shape as `pair` without Tatoeba's
-- numbers, plus:
--   `coll`, `grp`  the collection and its group inside the source (PAIR_GROUPS)
--   `ref`          the pair's own reference (covost:<config>:<recording>, ...)
--   `credit`       JSON, what this pair's collection asks to be named for it,
--                  '' where the collection's own (`coll.credit`) says it all
--   `piv`          1: a pivoted pair (Global Voices, both stories translated
--                  from a third language: source 4, never source 1)
CREATE TABLE xpair (
  id     INTEGER PRIMARY KEY,
  src    TEXT NOT NULL,
  dst    TEXT NOT NULL,
  coll   TEXT NOT NULL,
  grp    INTEGER NOT NULL DEFAULT 0,
  ref    TEXT NOT NULL,
  credit TEXT NOT NULL DEFAULT '',
  piv    INTEGER NOT NULL DEFAULT 0
);
-- the words of an outside pair's source sentence, folded as `tok`'s, in the
-- order of xpair's ids (the Words door reads a pair's words as one run)
CREATE TABLE xtok (
  word     TEXT NOT NULL,
  xpair_id INTEGER NOT NULL
);
CREATE INDEX xtok_ix ON xtok(word);
"""


def path_for(code, gloss):
    """corpus/<code>-<gloss>.db -- and for a variety of a language (Arabic's
    dialects, lib/languages.py) its own file under its key: ar.egy-en.db."""
    L = languages.get_or_default(code)
    G = languages.get_or_default(gloss)
    return os.path.join(CORPUS_DIR, "%s-%s.db" % (L.key, G.code))


def create(path):
    """A new, empty corpus.  Used by getcorpus.py and by the tests, which
    build a small one rather than download anything."""
    d = os.path.dirname(os.path.abspath(path))
    if d:
        os.makedirs(d, exist_ok=True)
    if os.path.exists(path):
        os.unlink(path)
    c = sqlite3.connect(path)
    c.executescript(SCHEMA)
    return c


def available(code, gloss):
    return os.path.isfile(path_for(code, gloss))


class _Conns(threading.local):
    def __init__(self):
        self.map = {}


_CONNS = _Conns()


def _stamp(path):
    try:
        st = os.stat(path)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _conn(code, gloss):
    """One connection per thread per pair, reopened when the file changes --
    the same rule lib/lookup.py follows, and for the same reason: the page
    can rebuild a corpus under a running server."""
    path = path_for(code, gloss)
    key = (code, gloss)
    now = _stamp(path)
    if now is None:
        return None
    # THE STAMP IS THE THREAD'S OWN, kept beside its connection (as lib/lookup.py keeps it).  It was one dict for
    # every thread: the first thread to see a corpus fetched again wrote the new stamp, and every other thread --
    # a browser's kept-alive connection is one thread for many requests -- then found the stamp current and went
    # on reading the old file it still held open (a0.8.0 lane K: the Words page called a pack built from the new
    # corpus "behind" the old one)
    got = _CONNS.map.get(key)
    if got is not None and got[1] != now:
        got[0].close()
        got = None
    if got is None:
        c = sqlite3.connect(path, check_same_thread=False)
        c.row_factory = sqlite3.Row
        got = _CONNS.map[key] = (c, now)
    return got[0]


def about(code, gloss):
    """What the corpus says about itself: where it came from, how big it is,
    when it was built.  Empty for a pair with no corpus installed."""
    c = _conn(code, gloss)
    if c is None:
        return {}
    try:
        return {r["key"]: r["value"] for r in c.execute("SELECT key, value FROM meta")}
    except sqlite3.Error:
        return {}


def has_numbers(code, gloss):
    """Does this pair's corpus keep Tatoeba's sentence numbers and authors
    (format 2)?  False for a corpus built before a0.8.0, which reads as it
    always did, and for a pair with no corpus.  Asked of the file's columns,
    not its meta, so a reader never trusts a claim the table cannot keep."""
    return "src_no" in _columns(code, gloss, "pair")


def has_pivots(code, gloss):
    """Does this pair's corpus hold a `pivot` table (it may be empty: a pair
    with enough direct translations is not pivoted)?"""
    return bool(_columns(code, gloss, "pivot"))


def has_solo(code, gloss):
    """Does this pair's corpus hold sentences with no translation (format 3;
    the table may be empty)?  False for a corpus of an older format, which
    keeps working everywhere and simply has none."""
    return bool(_columns(code, gloss, "solo"))


def has_outside(code, gloss):
    """Whether this corpus holds pairs from outside Tatoeba (lib/outside/)."""
    return bool(_columns(code, gloss, "xpair")) and bool(_columns(code, gloss, "xtok"))


def collections(code, gloss):
    """[{key, grp, name, licence, url, fetched, sentences, kind, left_out}] the
    collections this corpus holds (the `coll` table), Tatoeba's first; [] for a
    corpus without it."""
    cols = _columns(code, gloss, "coll")
    if not cols:
        return []
    c = _conn(code, gloss)
    want = [x for x in ("key", "grp", "name", "licence", "url", "fetched", "sentences", "kind", "left_out")
            if x in cols]
    out = []
    for row in c.execute("SELECT %s FROM coll" % ", ".join(want)):
        d = dict(zip(want, tuple(row)))
        try:
            d["left_out"] = json.loads(d.get("left_out") or "{}")
        except ValueError:
            d["left_out"] = {}
        out.append(d)
    order = {"tatoeba": -1}
    return sorted(out, key=lambda d: (order.get(d["key"], 0), d.get("kind") != "pairs", d["grp"], d["key"]))


def format_of(code, gloss):
    """The format of this pair's corpus as its tables say it (1, 2 or 3), None
    with no corpus.  Read from the file, never from a claim in `meta`."""
    if _conn(code, gloss) is None:
        return None
    if has_solo(code, gloss):
        return 3
    return 2 if has_numbers(code, gloss) else 1


def _columns(code, gloss, table):
    c = _conn(code, gloss)
    if c is None:
        return set()
    try:
        return {r[1] for r in c.execute("PRAGMA table_info(%s)" % table)}
    except sqlite3.Error:
        return set()


# ------------------------------------------------------------------ words
# HOW AN UNSPACED LANGUAGE'S SENTENCES ARE CUT INTO WORDS (a0.8.7, lane order), written to the corpus's meta as
# `cut_rules` at the build; a corpus without it counts as 1.  1: longest match against the dictionary's forms
# (lookup._segment), which takes 都知 «Duzhi», a title, out of every 都知道 and 你我 out of 没有你我无法; 2: the
# language's cutter (lookup._segment(cutter=True): pkuseg, SudachiPy), where it is installed.  A QUERY IS CUT AS ITS
# INDEX WAS (cut_rules), so a corpus an older Parseh built keeps matching its own words until it is built again --
# Settings says so on its row (cut_older; lib/lookuppage.py held_sentences) and nothing rebuilds by itself.  RAISE IT
# BY HAND, per language, when the cut changes what an index holds.  A spaced language is split as it always was.
CUT_RULES_FOR = {"zh": 2, "ja": 2}


def _cut_here(code):
    """The cut this computer would build `code`'s corpus by: its rules, or 1 where the cutter is not installed (the
    corpus then says 1, and a later build with the cutter is newer)."""
    want = CUT_RULES_FOR.get(languages.get_or_default(code).code, 1)
    if want < 2:
        return 1
    try:
        import segmenter
        return want if segmenter.available(languages.get_or_default(code).code) else 1
    except Exception:            # noqa: BLE001  no cutter: longest match
        return 1


def cut_rules(code, gloss):
    """The cut this pair's index was built by (meta `cut_rules`; none written, or no corpus, is 1)."""
    try:
        return max(1, int((about(code, gloss) or {}).get("cut_rules") or 1))
    except (TypeError, ValueError):
        return 1


def cut_older(code, gloss):
    """Was this pair's index cut by an older Parseh than this computer would cut it by?  -> the reason in words for
    Settings' row, "" where it was not (or no corpus is here, or the language is spaced)."""
    if not available(code, gloss) or cut_rules(code, gloss) >= _cut_here(code):
        return ""
    return ("An older Parseh cut these sentences into words differently, and took some words for others. They can be cut "
            "again here: nothing is downloaded.")


def words_of(code, text, cut=1):
    """The words of a piece of text, folded, THE WAY THE DICTIONARY FOLDS
    THEM.

    This has to agree with lib/lookup.py or the two halves of the panel are
    looking for different strings: a corpus indexed on `کتاب‌ها` and a
    dictionary that folds it to `کتابها` share nothing.  So the folding is
    borrowed rather than reimplemented, and a language whose dictionary is
    not installed simply gets the plainer split -- which is what the corpus
    was indexed with in that case too.
    """
    import lookup                                             # noqa: E402
    L = languages.get_or_default(code)
    text = text or ""
    if L.spaced:
        raw = L.split_words(text)
    else:
        # An unspaced language has to be cut before anything can be matched,
        # and the dictionary's own word list is the only cutter here.  With
        # no dictionary there is nothing to cut with, and the corpus was
        # built with nothing either, so both sides fall back together.
        # `cut` 2 and up: the language's cutter, where it is installed (CUT_RULES_FOR); 1, longest match.
        c = lookup._conn(code) if lookup.available(code) else None
        raw = lookup._segment(c, lookup._bare(text, L), L, cutter=(cut or 1) >= 2, alone=True) if c else []
    out, seen = [], set()
    for w in raw:
        w = lookup._fold(lookup._bare(w, L), L)
        if not w or w in seen:
            continue
        seen.add(w)
        out.append(w)
    return out


# ------------------------------------------------------------------ asking
def look_up(code, gloss, text, limit=MAX_PAIRS, offset=0):
    """Sentences a person has translated that share the rare words of `text`.

    -> {"available": bool, "source": {...}, "pairs": [{src, dst, matched,
    score}], "more": bool}, best first.  `offset` and `limit` page that stable
    ranking; the reader starts with three and asks for five more at a time.
    `matched` is the words the sentence shares, so the panel can show WHY a
    sentence is being offered rather than asking the reader to spot it.
    """
    L = languages.get_or_default(code)
    G = languages.get_or_default(gloss)
    try:
        limit = max(1, min(50, int(limit)))
        offset = max(0, int(offset))
    except (TypeError, ValueError):
        limit, offset = MAX_PAIRS, 0
    # L.key, not L.code: a variety's corpus is its own file (ar.egy-en.db);
    # its words are folded as its language's (words_of(L.code, ...))
    out = {"available": available(L.key, G.code), "source": {},
           "pairs": [], "more": False}
    if not out["available"]:
        return out
    c = _conn(L.key, G.code)
    if c is None:
        return out
    out["source"] = about(L.key, G.code)
    words = words_of(L.code, text, cut=cut_rules(L.key, G.code))[:MAX_WORDS]    # cut as its index was
    if not words:
        return out
    total = int((out["source"].get("pairs") or "0") or 0) or 1
    # what each word is worth: a word in half the corpus is worth nothing, a
    # word in one sentence in ten thousand is worth the whole match
    weight, rows = {}, c.execute(
        "SELECT word, n FROM df WHERE word IN (%s)"
        % ",".join("?" * len(words)), words).fetchall()
    for r in rows:
        weight[r["word"]] = math.log(total / (1.0 + r["n"]))
    known = [w for w in words if weight.get(w, 0) > 0]
    if not known:
        return out
    # NOTHING CAN QUALIFY IF NOTHING IS RARE.  The gate below is on the rarest
    # word a sentence shares, so a chunk holding no word rare enough to clear
    # the floor cannot produce a match however many sentences hold its common
    # ones -- and asking for those sentences first is the slowest query this
    # module makes (164 ms against Italian's 719 192 pairs, for an answer of
    # nothing).
    floor = _floor(total)
    if max(weight.get(w, 0.0) for w in known) < floor:
        return out
    hits = c.execute(
        "SELECT pair_id, word FROM tok WHERE word IN (%s)"
        % ",".join("?" * len(known)), known).fetchall()
    got = {}
    for r in hits:
        got.setdefault(r["pair_id"], set()).add(r["word"])
    if not got:
        return out
    # THE GATE IS ON THE RAREST WORD AND NOT ON THE SUM.  A sum lets common
    # words add up: `این و آن` (this and that) shares three of the commonest
    # words in Persian with half the corpus, scored 8.47 between them, and
    # offered a sentence about nothing to do with it.  One genuinely rare word
    # in common is what makes a sentence worth showing; the sum then decides
    # which of those to show first.
    scored = []
    for pid, ws in got.items():
        each = [weight.get(w, 0.0) for w in ws]
        if each and max(each) >= floor:
            scored.append((sum(each), pid, ws))
    if not scored:
        return out
    scored.sort(key=lambda x: -x[0])
    # A shorter sentence shows the word more plainly, so among equally scored
    # candidates the short ones come first.  Read ranked candidates in a
    # widening window until this page plus one is known to exist.  The first
    # three therefore stay as cheap as before, while a hundred presses do not
    # create one giant SQLite IN clause (SQLite installations differ in their
    # parameter limit).
    need = offset + limit + 1
    take = min(len(scored), max(24, need * 6))
    rich = []
    while take:
        top = scored[:take]
        ids = [pid for _s, pid, _w in top]
        text_of = {}
        for start in range(0, len(ids), 400):
            batch = ids[start:start + 400]
            text_of.update({r["id"]: (r["src"], r["dst"]) for r in c.execute(
                "SELECT id, src, dst FROM pair WHERE id IN (%s)"
                % ",".join("?" * len(batch)), batch)})
        rich = []
        for score, pid, ws in top:
            pair = text_of.get(pid)
            if not pair or len(pair[0]) > MAX_SRC_CHARS:
                continue
            rich.append((score, -len(pair[0]), pid, ws, pair))
        rich.sort(key=lambda x: (-x[0], -x[1], x[2]))
        if len(rich) >= need or take == len(scored):
            break
        take = min(len(scored), take * 2)
    page = rich[offset:offset + limit]
    out["more"] = len(rich) > offset + len(page) or take < len(scored)
    for score, _neg, _pid, ws, (src, dst) in page:
        out["pairs"].append({"src": src, "dst": dst,
                             "matched": sorted(ws), "score": round(score, 2)})
    return out


def df(code, gloss, word):
    """How many sentences of the corpus hold this word -- 0 for a word it
    does not have, and for a pair with no corpus at all.

    This is the one thing lib/lookup.py borrows: given two entries that both
    fit a word on the page, the one the language actually uses is the one
    the corpus has more of, and that is a count rather than a judgement.
    """
    c = _conn(code, gloss)
    if c is None:
        return 0
    try:
        r = c.execute("SELECT n FROM df WHERE word = ?", (word,)).fetchone()
    except sqlite3.Error:
        return 0
    return int(r["n"]) if r else 0


def counts(code, gloss, words):
    """`df` for many words at once: {word: n}, missing words absent."""
    c = _conn(code, gloss)
    if c is None or not words:
        return {}
    words = list(words)
    try:
        rows = c.execute("SELECT word, n FROM df WHERE word IN (%s)"
                         % ",".join("?" * len(words)), words).fetchall()
    except sqlite3.Error:
        return {}
    return {r["word"]: int(r["n"]) for r in rows}


def any_for(code):
    """The gloss language of some corpus installed for `code`, or "".

    How OFTEN a word is used is a fact about the language being learnt and
    not about the language it is glossed in, so for ranking purposes any
    corpus of that language will do -- and asking for one by name would mean
    the dictionary had to know which book it was being opened from.
    """
    for a, b in installed():
        if a == code:
            return b
    return ""


def installed():
    """Every corpus on this machine, as (code, gloss) pairs."""
    out = []
    try:
        names = sorted(os.listdir(CORPUS_DIR))
    except OSError:
        return out
    for n in names:
        if not n.endswith(".db") or "-" not in n:
            continue
        code, _, gloss = n[:-3].partition("-")
        if gloss not in languages.LANGS:
            continue
        if code in languages.LANGS or is_variety(code):
            out.append((code, gloss))
    return out


def is_variety(code):
    """Is `code` the key of a variety the registry knows (ar.egy)?"""
    base, dot, v = (code or "").partition(".")
    return bool(dot and base in languages.LANGS and languages.LANGS[base].variety_of(v))


# ------------------------------------------------------- a variety's sentences
def look_up_variety(code, variety, gloss, text, limit=MAX_PAIRS, offset=0):
    """look_up() for a text written in a variety of `code` (Arabic's `egy`):
    THE VARIETY'S SENTENCES FIRST, then the language's own, as one ranking
    that `offset` and `limit` page as look_up's does.  Each pair says which
    it is: `variety` is the variety's key, or "" for the standard language's.

    A variety's corpus is small (Tatoeba's Egyptian Arabic is about 1 300
    pairs), so all of its matches are read at once and the standard ones are
    paged after them.  With no variety, or one the language has not, this is
    look_up() itself, its pairs marked as the standard language's."""
    try:
        limit = max(1, min(50, int(limit)))
        offset = max(0, int(offset))
    except (TypeError, ValueError):
        limit, offset = MAX_PAIRS, 0
    base = languages.get_or_default(code)
    V = base.with_variety(variety) if variety else base
    if not V.variety:
        out = look_up(code, gloss, text, limit=limit, offset=offset)
        for p in out["pairs"]:
            p["variety"] = ""
        return out
    mine, at, vsource = [], 0, {}
    if available(V.key, gloss):
        while True:
            r = look_up(V.key, gloss, text, limit=50, offset=at)
            vsource = r.get("source") or vsource
            mine += r["pairs"]
            if not r["more"] or not r["pairs"]:
                break
            at += len(r["pairs"])
    for p in mine:
        p["variety"] = V.variety
    page = mine[offset:offset + limit]
    more = len(mine) > offset + len(page)
    std = {"available": False, "source": {}, "pairs": [], "more": False}
    if available(base.code, gloss):
        want = limit - len(page)
        # a page the variety's sentences fill asks the standard ones for one,
        # only to know whether there is a next page
        std = look_up(base.code, gloss, text, limit=max(want, 1),
                      offset=max(0, offset - len(mine)))
        for p in std["pairs"]:
            p["variety"] = ""
        if want > 0:
            page += std["pairs"][:want]
            more = more or std["more"]
        else:
            more = more or bool(std["pairs"])
    return {"available": bool(vsource) or std["available"],
            "source": std.get("source") or vsource, "variety_source": vsource,
            "pairs": page, "more": more}


def _cli(argv):
    if len(argv) < 3:
        print("usage: corpus.py <code> <gloss> \"<phrase>\"")
        print("")
        print("Installed:")
        for code, gloss in installed() or []:
            m = about(code, gloss)
            print("  %s-%s  %s pairs  %s" % (code, gloss, m.get("pairs", "?"),
                                             m.get("source", "")))
        return 0
    code, gloss, text = argv[0], argv[1], " ".join(argv[2:])
    r = look_up(code, gloss, text)
    if not r["available"]:
        print("no corpus for %s-%s -- build one with lib/getcorpus.py" % (code, gloss))
        return 1
    if not r["pairs"]:
        print("nothing in the corpus is about this phrase")
        return 0
    for p in r["pairs"]:
        print("  %s" % p["src"])
        print("  %s" % p["dst"])
        print("      matched %s (%.2f)" % (", ".join(p["matched"]), p["score"]))
        print("")
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv[1:]))
