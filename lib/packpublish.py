# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PUBLISHED FORM OF A PRACTICE PACK (a0.8.11): what a pack built here becomes before anybody else may have it, the
guard that reads the finished files, and how they become one ordinary pack again.

A pack is one file, corpus/<pair>.words.db, and holds things of several licences.  Published, it is three:

    <pair>.words.db    the words, meanings and sentences.  Nothing of ARASAAC, of a list of sounds or of a translator
    <pair>.pict.db     which pictogram pictures which word: ARASAAC's words, CC BY-NC-SA 4.0
    <pair>.sounds.db   a list of sounds' answers, where the language has such a list: the list's own licence

    split(pack, folder, build)   the three files, each written anew and byte for byte the same from the same pack
    guard(folder)                what stops them from being published, in sentences; [] when nothing does
    join(folder, pair, dest)     one ordinary pack again; without a part that is missing or damaged
    tried(folder, pair)          the published files joined in an empty place and studied with Parseh's own code

A TABLE LEFT OUT IS DROPPED, NEVER EMPTIED: an empty `listed` says "the lists were asked and said nothing", and a
computer that has the list would then not ask its own (wordgen.pack_listed).

THE GUARD BELIEVES NO INTENTION.  It reads what was written, and knows a closed list: the tables, the meta and the
figures a published pack may hold, the sources it may name and the licence each is known by (SOURCES).  A table, a figure
or a source that a later Parseh adds stops the publishing until somebody has read what it is and written it here.

Nothing in Parseh's pages calls this module yet: lib/packbuild.py does, for the packs' own repository (docs/words.md
"Ready-made packs").  join() is what a page that gets a ready-made pack will call.
"""
import contextlib
import gzip
import hashlib
import json
import os
import random
import re
import shutil
import sqlite3
import sys
import urllib.parse

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
PLACES = (HERE, os.path.join(ROOT, "youtube", "lib"))      # all that is imported here and in packbuild.py is in these two
sys.path[:] = [p for p in PLACES if p not in sys.path] + sys.path
import languages                                               # noqa: E402

FORM = 1                       # the form of the published files: raised when join() of today could not read them

# WHETHER THE FILE OF SOUNDS IS PUBLISHED.  Off (2027-01-01): the one list there is, KaamelDict, calls itself GPL, and one
# of the dictionaries it was gathered from reserves all rights, so nobody can show that the list may be passed on.  The
# file is still made, beside the others, and named as held back.  This is the one place to turn it on.
PUBLISH_SOUNDS = False
SOUNDS_HELD = ("one of the dictionaries this list was gathered from reserves all rights, so Parseh does not pass its "
               "sounds on")

# ---------------------------------------------------------------- the licences

CC0, BY3, BY4 = "CC0", "CC BY 3.0", "CC BY 4.0"
BYSA4, BYNCSA4 = "CC BY-SA 4.0", "CC BY-NC-SA 4.0"
# EVERY SOURCE A PUBLISHED PACK MAY NAME, by the key it is known by in the file, and the licence(s) somebody has read for it.
# The licence is compared with what the file says, letter for letter: a collection that changes its licence is a new
# source until it has been read again.  "in": which of the files it may be in.  "as": what its words are in the credits
SOURCES = {
    "tatoeba": {"name": "Tatoeba", "licences": ("CC BY 2.0 FR",), "home": "https://tatoeba.org", "in": "words",
                "as": "sentences and their translations; each keeps its numbers and its authors' names"},
    "wiktionary": {"name": "Wiktionary, through kaikki.org", "licences": (BYSA4,), "home": "https://kaikki.org/dictionary/",
                   "in": "words", "as": "meanings, whole entries, examples, topics and translation tables"},
    "covost": {"name": "CoVoST 2", "licences": (CC0,), "home": "https://github.com/facebookresearch/covost", "in": "words",
               "as": "sentences and their translations"},
    "commonvoice": {"name": "Mozilla Common Voice's sentence collector", "licences": (CC0,),
                    "home": "https://commonvoice.mozilla.org", "in": "words", "as": "sentences"},
    "storybooks": {"name": "African Storybook, through Global Storybooks", "licences": (BY3,),
                   "home": "https://globalstorybooks.net", "in": "words",
                   "as": "sentences of stories; each names its story, its author and its translator"},
    "storyweaver": {"name": "StoryWeaver, Pratham Books", "licences": (BY4,), "home": "https://storyweaver.org.in",
                    "in": "words", "as": "sentences of stories; each names its story, its author and its translator"},
    "globalvoices": {"name": "Global Voices, through OPUS", "licences": (BY3,), "home": "https://globalvoices.org",
                     "in": "words", "as": "sentences of articles; each names its article, its author and its translator"},
    "mizan": {"name": "Mizan, through OPUS", "licences": (BY4,), "home": "https://opus.nlpl.eu/Mizan", "in": "words",
              "as": "sentences of novels and their published translations"},
    "UD_Persian-PerDT": {"name": "UD Persian PerDT", "licences": (BYSA4,), "home": "https://universaldependencies.org",
                         "in": "words", "as": "sentences"},
    "UD_Persian-Seraji": {"name": "UD Persian Seraji", "licences": (BYSA4,), "home": "https://universaldependencies.org",
                          "in": "words", "as": "sentences"},
    "UD_Catalan-AnCora": {"name": "UD Catalan AnCora", "licences": (BY4,), "home": "https://universaldependencies.org",
                          "in": "words", "as": "sentences"},
    "frequency": {"name": "FrequencyWords, from OpenSubtitles, by Hermit Dave", "licences": (BYSA4,),
                  "home": "https://github.com/hermitdave/FrequencyWords", "in": "words", "as": "the order of the words"},
    "wordnet": {"name": "WordNet 3.0, Princeton University",
                "licences": ("WordNet 3.0 licence (free redistribution and modification)",),
                "home": "https://wordnet.princeton.edu", "in": "words", "as": "classes of words, as topics, and synonyms"},
    "concepts": {"name": "The Swadesh list of basic meanings, from Wiktionary", "licences": (BYSA4,),
                 "home": "https://en.wiktionary.org/wiki/Appendix:Swadesh_lists", "in": "words", "as": "the topic of basic concepts"},
    "written": {"name": "Written entries, by an AI model", "licences": ("GPL-3.0-or-later (part of Parseh); also CC BY-SA 4.0",),
                "home": "https://parseh.io", "in": "words",
                "as": "meanings written by an AI model and checked by a second, never a published dictionary's"},
    "arasaac": {"name": "ARASAAC", "licences": (BYNCSA4,), "home": "https://arasaac.org", "in": "pict",
                "as": "which pictogram pictures which word, and the topics those pictograms are filed under"},
}
# what READ the sentences and is in no file but by its results: the analyzers (each model's own licence, as
# lib/getanalysis.py declares it) and the sentence model.  Named in the credits; the guard asks that they are
TOOLS = ("analyzer", "model")

# ---------------------------------------------------------------- what a published pack may hold

# the tables of lib/wordpack.py's SCHEMA, each put in one of the two: test words-publish is red when one is in neither
WORDS_TABLES = ("meta", "word", "form", "trans", "syn", "topic", "sent", "alt", "span", "register", "reading", "ezafe",
                "choice", "compound", "role", "meaning", "dentry", "wentry", "wmeaning", "leftout", "variant",
                "also", "phrase")
MADE_HERE = ("ask", "ask_entry", "dform", "line")    # made by split, not by the builder (ASK, FORMS and LINE, below)
LEFT_TABLES = {"pict": "the pictograms belong in the file of pictures",
               "listed": "the sounds of a list belong in the file of sounds",
               "dsound": "the sounds of a list belong in the file of sounds",
               "machine": "readings made by a translator are never published"}
META = ("format", "rules", "lang", "gloss", "built", "corpus_built", "dict_built", "bands", "lengths", "has", "core",
        "check", "model", "bridge", "line_words", "published", "credits", "made_of", "corpus_cut")
# what the builder writes of the person's own shelf, and what Parseh writes into a pack it fetched or read by machine
LEFT_META = ("kept", "shelf", "shelf_off", "shelf_read", "shelf_kept", "fetched_from", "fetched_from_id", "fetched_at",
             "made_at", "source_sha", "assembled_at", "machine", "parts", "built_by", "built_on")
# the figures of meta `has`: of the words' file, and of the pictures' (they go there, and come back at the join)
HAS = ("aligned", "aligned_pivots", "aligned_through", "alternatives", "backward", "backward_glosses", "bridge_seeded",
       "bridge_table_seeded", "collections", "compounds_in_sentences", "contraction_pieces", "core_moved", "core_seeded",
       "dictionary", "examples", "frequency_list", "frequency_list_cover", "function_words", "gloss_forms",
       "help_dropped", "helped", "interjections_by_translation", "interjections_left_out", "joined", "left_to_meaning",
       "lexnames", "list_ranks_not_believed", "multi", "numbers", "other_script_left_out", "pivots", "roles", "senses_by",
       "solo", "solo_words", "spans", "split_by_case", "synonyms", "table_confirmed", "table_glosses", "topics",
       "topics_by", "translation_tables", "used", "written")
HAS_PICT = ("categories", "pictograms", "pictograms_through_en", "pictures_by_meaning")
HAS_SOUNDS = ("sound_lists", "sound_lists_words")
HAS_LEFT = ("chunks",)          # how many of the person's own chunks: 0 in a pack that may be published
TOPICS = {"wiktionary": "wiktionary", "wordnet": "wordnet", "core": "concepts"}         # topic.source -> SOURCES
KINDS = {1: "a translated sentence", 2: "a dictionary's example", 4: "a sentence through a third one",
         5: "a sentence with no translation"}         # sent.source; 3 is the person's own books and videos

PICT_TABLES = ("meta", "pict", "topic")
SOUND_TABLES = ("meta", "listed", "dsound", "said")
WORTH = 1 / 3.0                 # a file is published compressed when that saves this much of it


class PublishError(Exception):
    """Something that stops the work, in a sentence for the person at the keyboard."""


# ---------------------------------------------------------------- small things

def pair_name(code, gloss):
    return "%s-%s" % (languages.get_or_default(code).key, languages.get_or_default(gloss).code)


def _ro(path):
    return sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(os.path.abspath(path)), uri=True)


def _dump(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _meta(c):
    return {k: v for k, v in c.execute("SELECT key, value FROM meta")}


def _json(text, default=None):
    try:
        got = json.loads(text or "null")
    except (TypeError, ValueError):
        return default
    return default if got is None else got


def _tables(c):
    return [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
                                    "ORDER BY name")]


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _write_db(path, tables, indexes=()):
    """A database written anew: `tables` [(the CREATE TABLE, name, columns, rows)], each row led by its rowid, in this
    order; then the indexes.  NEVER VACUUMED AND NEVER EDITED: the bytes of the file are then those of its contents and
    of this order alone, so a file made twice from the same pack is the same file."""
    part = path + ".part"
    if os.path.exists(part):
        os.unlink(part)
    c = sqlite3.connect(part)
    try:
        for pragma in ("page_size = 4096", "journal_mode = OFF", "synchronous = OFF", "auto_vacuum = 0",
                       "application_id = 0", "user_version = 0"):
            c.execute("PRAGMA " + pragma)
        for sql, name, cols, rows in tables:
            c.execute(sql)
            c.executemany("INSERT INTO %s (rowid, %s) VALUES (%s)" % (
                name, ", ".join('"%s"' % x for x in cols), ",".join("?" * (len(cols) + 1))), rows)
        for sql in indexes:
            c.execute(sql)
        c.commit()
    finally:
        c.close()
    os.replace(part, path)


def _columns(c, table):
    return [r[1] for r in c.execute("PRAGMA table_info(%s)" % table)]


def _copied(c, table, where="", args=()):
    """(CREATE, name, columns, rows) of a table of the pack, its rows with their own rowids."""
    sql = c.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone()[0]
    cols = _columns(c, table)
    return sql, table, cols, c.execute("SELECT rowid, %s FROM %s %s ORDER BY rowid" % (
        ", ".join('"%s"' % x for x in cols), table, where), args)


def _meta_table(meta):
    return ("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)", "meta", ["key", "value"],
            [(i, k, meta[k] if isinstance(meta[k], str) else _dump(meta[k])) for i, k in enumerate(sorted(meta), 1)])


# ---------------------------------------------------------------- what a pack is made of

def _source_of(origin):
    """The key of SOURCES a sentence's origin names: its collection, else its source (a pivoted pair of Tatoeba's is
    Tatoeba's)."""
    got = (origin or {}).get("collection") or (origin or {}).get("source") or ""
    return "tatoeba" if got in ("pivot", "solo") else got


def _of_sentences(c):
    """{(source, licence): {"sentences", "cite": {…}}} of the pack's sentences, as each one says it."""
    out = {}
    seen = set()
    for ref, origin in c.execute("SELECT ref, origin FROM sent"):
        o = _json(origin, {})
        k = (_source_of(o), o.get("licence") or "")
        d = out.setdefault(k, {"sentences": 0, "cite": set()})
        if ref not in seen:
            seen.add(ref)
            d["sentences"] += 1
        if o.get("cite"):
            d["cite"].add(o["cite"])
    return out


def credits_of(c, meta, tools=()):
    """THE CREDITS OF THE WORDS' FILE, from what is in it and never from a list typed by hand: [{"key", "name", "as",
    "licence", "home", "sentences"?, "cite"?}] by key, then the `tools` that read the sentences."""
    has = _json(meta.get("has"), {})
    rows = {}

    def add(key, licence, **more):
        s = SOURCES.get(key) or {}
        rows[(key, licence)] = dict({"key": key, "name": s.get("name") or key, "as": s.get("as") or "",
                                     "licence": licence, "home": s.get("home") or ""}, **more)
    for (key, licence), d in _of_sentences(c).items():
        more = {"sentences": d["sentences"]}
        if d["cite"]:
            more["cite"] = "; ".join(sorted(d["cite"]))
        add(key, licence, **more)
    first = lambda key: (SOURCES[key]["licences"] or ("",))[0]          # noqa: E731
    if has.get("dictionary") or has.get("translation_tables") or has.get("backward"):
        if ("wiktionary", first("wiktionary")) not in rows:
            add("wiktionary", first("wiktionary"))
    if has.get("frequency_list"):
        add("frequency", first("frequency"))
    if has.get("lexnames") or has.get("synonyms"):
        add("wordnet", first("wordnet"))
    if c.execute("SELECT 1 FROM topic WHERE source = 'core' LIMIT 1").fetchone() or meta.get("core"):
        add("concepts", first("concepts"))
    if c.execute("SELECT 1 FROM wentry LIMIT 1").fetchone() or c.execute("SELECT 1 FROM wmeaning LIMIT 1").fetchone():
        add("written", written_licence(meta.get("lang"), meta.get("gloss")))
    return [rows[k] for k in sorted(rows)] + [dict(t, key=t["key"]) for t in tools]


def written_licence(code, gloss):
    """The licence the written entries' own record gives (data/written/source.json), as SOURCES knows it."""
    import writtensource
    x = writtensource.source(code, gloss) or {}
    return (x.get("credit") or {}).get("licence") or ""


# ---------------------------------------------------------------- splitting

def split(pack, folder, build, parseh="", inputs=(), tools=(), sounds=True, say=None):
    """The published files of `pack` (a pack of this Parseh's own, built with no list of sounds asked: lib/packbuild.py),
    in `folder` -> {"words": path, "pict": path, "sounds": path or None}.  `build` is the build's name
    (fa-en-2027-02-03), `inputs` [{"id", "sha256", "date", "licence"}] what it was built from, `tools` the credits of
    what read the sentences.  The pack is only read."""
    say = say or (lambda *_a: None)
    os.makedirs(folder, exist_ok=True)
    c = _ro(pack)
    try:
        meta = _meta(c)
        code, gloss = meta.get("lang") or "", meta.get("gloss") or ""
        pair = pair_name(code, gloss)
        have = set(_tables(c))
        has = _json(meta.get("has"), {})
        if _json(meta.get("kept")) or c.execute("SELECT 1 FROM sent WHERE source = 3 LIMIT 1").fetchone():
            raise PublishError("This pack holds words or sentences of somebody's own study or books. Build it again with "
                               "pack.py, which keeps none.")
        if has.get("sound_lists") or ("dsound" in have and c.execute("SELECT 1 FROM dsound LIMIT 1").fetchone()):
            raise PublishError("This pack was built with a list of sounds on. Build it again with pack.py: the sounds "
                               "of a list are added afterwards, in a file of their own.")
        pub = {"form": FORM, "pair": pair, "build": build, "parseh": parseh,
               "inputs": sorted((dict(x) for x in inputs), key=lambda x: x.get("id") or "")}
        # --- the words
        out = {k: meta[k] for k in meta if k not in LEFT_META}
        mine = {k: v for k, v in has.items() if k not in HAS_PICT + HAS_SOUNDS + HAS_LEFT}
        mine["pictograms"] = mine["categories"] = False
        by = has.get("topics_by")
        if isinstance(by, dict):
            mine["topics_by"] = dict({k: v for k, v in by.items() if k != "shelf"}, arasaac=0)
        out["has"] = mine
        model = _json(meta.get("model"))
        if isinstance(model, dict):
            # how many answers the model was asked in THIS run, how many it still had from the last, and how long each
            # part took: of the run, not of the pack
            out["model"] = {k: v for k, v in model.items() if k not in ("asked", "seconds")}
        out["published"] = pub
        out["credits"] = credits_of(c, meta, tools)
        tables, indexes = [_meta_table(out)], []
        for t in WORDS_TABLES[1:]:
            if t in have:
                tables.append(_copied(c, t, "WHERE source != 'arasaac'" if t == "topic" else ""))
        asks = _asks(c, meta)
        if asks is not None:
            say("the places a list of sounds may be asked about")
            tables += [(sql, name, cols, rows) for (name, sql, cols), rows in zip(ASK, asks)]
        say("the dictionary's other forms of the words")
        tables.append((FORMS[1], FORMS[0], FORMS[2], _forms(c, meta)))
        lines = _lines(c, meta, say)
        if lines:
            tables.append((LINE[1], LINE[0], LINE[2], lines))
        kept = {t[1] for t in tables}
        for name, tbl, sql in c.execute("SELECT name, tbl_name, sql FROM sqlite_master WHERE type = 'index' AND sql IS NOT NULL "
                                        "ORDER BY name"):
            if tbl in kept:
                indexes.append(sql)
        indexes += ["CREATE INDEX dform_ix ON dform(form)"] + (["CREATE INDEX line_ix ON line(src_h)"] if lines else [])
        words = os.path.join(folder, pair + ".words.db")
        say("the words, the meanings and the sentences")
        _write_db(words, tables, indexes)
        # --- the pictures
        pict = os.path.join(folder, pair + ".pict.db")
        say("the pictures' file")
        import getarasaac
        back = {k: has[k] for k in HAS_PICT if k in has}
        if isinstance(by, dict):
            back["topics_by"] = {"arasaac": by.get("arasaac", 0)}
        _write_db(pict, [_meta_table({
            "published": pub, "has": back, "licence": getarasaac.LICENCE, "licence_url": getarasaac.LICENCE_URL,
            "credit": getarasaac.CREDIT, "terms": getarasaac.TERMS,
            "credits": [_credit("arasaac", getarasaac.LICENCE, credit=getarasaac.CREDIT)]}),
            _copied(c, "pict"), _copied(c, "topic", "WHERE source = 'arasaac'")],
            ["CREATE INDEX pict_ix ON pict(key)"])
    finally:
        c.close()
    got = {"words": words, "pict": pict, "sounds": None}
    if sounds:
        say("the sounds' file: the list asked for the words no dictionary says")
        got["sounds"] = sounds_from_list(words, os.path.join(folder, pair + ".sounds.db"))
    return got


def _credit(key, licence, **more):
    s = SOURCES.get(key) or {}
    return dict({"key": key, "name": s.get("name") or key, "as": s.get("as") or "", "licence": licence,
                 "home": s.get("home") or ""}, **more)


# THE PLACES A LIST OF SOUNDS MAY BE ASKED ABOUT, in the words' file of a language that has such a list.  Which words of a
# sentence nothing reads, and which the dictionary reads by the first of several sounds, only a computer with the
# dictionary can work out; a device has the list and the pack.  So they are worked out here, once, and whoever has the
# list (from its authors, or from our file) asks it the same questions and hears the same.  `alts`: the dictionary's own
# sounds of the word, JSON, or '' where nothing read it.  `ask_entry`: the dictionary's entries with no sound
ASK = (("ask", "CREATE TABLE ask (src_h INTEGER NOT NULL, at INTEGER NOT NULL, len INTEGER NOT NULL, alts TEXT NOT NULL DEFAULT '')",
        ["src_h", "at", "len", "alts"]),
       ("ask_entry", "CREATE TABLE ask_entry (key TEXT NOT NULL, entry INTEGER NOT NULL)", ["key", "entry"]))
SAID = ("said", "CREATE TABLE said (key TEXT NOT NULL, entry INTEGER NOT NULL, sound TEXT NOT NULL)", ["key", "entry", "sound"])
# why a word of a joined pack has no sound
NO_SOUND = {"no_list": "no list of sounds is here", "not_in_list": "the list does not have it",
            "two_words": "it is more than one word, and the list has single words",
            "no_entry": "no dictionary has it", "by_rule": "its ending is read by a rule, and the rest by nothing"}


# WHAT A DEVICE WITH NO DICTIONARY COULD NOT KNOW OF THE PACK'S OWN WORDS AND SENTENCES, written while the dictionary and the
# analyzers are here (a pack already published cannot be given it later).
#   dform   the forms the dictionary gives the words of the pack, beside those its sentences have (`form`): a sentence of
#           somebody's own book may hold one of these.  A form of several words only for a word that is several
#   line    the reading or transliteration of each sentence, in a script that has one: [[at, len, said], ...], "" where
#           nothing says the word.  The line a card draws is made afresh where it can be (wordgen.sentence_reading: the
#           choice by the word studied, the other sounds, the spoken line); this is what there is where it cannot
FORMS = ("dform", "CREATE TABLE dform (form TEXT NOT NULL, key TEXT NOT NULL)", ["form", "key"])
LINE = ("line", "CREATE TABLE line (src_h INTEGER NOT NULL, words TEXT NOT NULL)", ["src_h", "words"])


def _forms(c, meta):
    import lookup
    import wordgen
    L = languages.get_or_default(meta.get("lang") or "")
    d = lookup._conn(L.code)
    if d is None:
        return []
    have, keys = set(c.execute("SELECT form, key FROM form")), {}
    for key, entry in c.execute("SELECT key, entry FROM dentry"):
        keys.setdefault(entry, set()).add(key)
    got = set()
    for entry in sorted(keys):
        for (f,) in d.execute("SELECT DISTINCT form FROM form WHERE entry_id = ?", (entry,)):
            f = wordgen.fold(f, L.key)
            got |= {(f, k) for k in keys[entry] if f and f != k and (" " not in f or " " in k or not L.spaced)}
    return [(i,) + x for i, x in enumerate(sorted(got - have), 1)]


def _lines(c, meta, say):
    import wordgen
    import wordpack
    L = languages.get_or_default(meta.get("lang") or "")
    if L.script == "latin":
        return []
    say("the line under each sentence, as a card draws it")
    sides, out = wordpack.other_sides(L.code, c), []
    for i, (h, src) in enumerate(_sentences(c).items(), 1):
        if i % 5000 == 0:
            say("    %d sentences" % i)
        try:
            args = dict(readings=wordgen.pack_readings(c, src), choice=wordgen.pack_choice(c, src), other=sides.get(src),
                        listed=wordgen.NO_LIST)
            if L.reading_label:
                words = [(t[0], t[1], t[2]) for t in wordgen.sentence_tokens(L.key, src, **args)]
            else:
                words = wordgen._sentence_reading(L.key, src, ezafe=wordgen.pack_ezafe(c, src), **args)[1]
        except Exception:                                      # noqa: BLE001 -- a line is a help, never a fault
            continue
        words = [[a, b - a, said or ""] for a, b, said in words]
        if any(w[2] for w in words):
            out.append((len(out) + 1, h, _dump(words)))
    return out


def _sentences(c):
    import wordgen
    return {wordgen.sentence_hash(src): src for (src,) in c.execute("SELECT DISTINCT src FROM sent ORDER BY src")}


def _asks(c, meta):
    """The rows of the two tables of ASK for the pack `c`, by this computer's dictionary; None where the language has no
    list of sounds.  A word the ezafe's own rule reads is nobody's to ask about (wordgen.list_sound)."""
    import soundlist
    import wordgen
    import wordpack
    import wordsound
    L = languages.get_or_default(meta.get("lang") or "")
    if not soundlist.lists(L.code):
        return None
    read = {}
    for h, at, n, sound in c.execute("SELECT src_h, at, len, sound FROM reading WHERE sound != ''"):
        read.setdefault(h, set()).add((at, at + n))
    sides, places = wordpack.other_sides(L.code, c), []
    for h, src in (_sentences(c) if wordsound.has_table(L.key) else {}).items():
        firsts = []
        unread, _n = wordgen.line_gaps(L.key, src, sides.get(src), listed=wordgen.NO_LIST, firsts=firsts)
        for a, b, alts in firsts:
            if not wordgen.glide_reads(L.key, src[a:b]):
                places.append((h, a, b - a, _dump(sorted(alts))))
        for a, b in unread:
            if (a, b) not in read.get(h, ()) and not wordgen.glide_reads(L.key, src[a:b]):
                places.append((h, a, b - a, ""))
    entries = [(key, entry) for key, entry, head, sound in c.execute("SELECT key, entry, head, sound FROM dentry ORDER BY rowid")
               if not sound and head and " " not in head and not wordgen.glide_reads(L.key, head)]
    return [[(i,) + r for i, r in enumerate(rows, 1)] for rows in (places, entries)]


def sounds_from_list(words, path):
    """A file of sounds at `path` for the published words' file `words`, out of the list of sounds that is HERE, or None
    where the language has none or it is not here.  It needs no dictionary (ASK), so a device that fetched the list from
    its authors makes the file this project makes and keeps (split), row for row.  Not byte for byte on every computer:
    SQLite writes its own version into the header of a file, so a digest of one says nothing of the other."""
    import soundlist
    import wordpack
    c = _ro(words)
    try:
        meta = _meta(c)
        L = languages.get_or_default(meta.get("lang") or "")
        if not soundlist.installed_lists(L.code) or not {"ask", "ask_entry"} <= set(_tables(c)):
            return None
        heard = {}

        def asks(_code, word, _at):
            if word not in heard:
                heard[word] = soundlist.listed(L.key, word)
            return heard[word]
        srcs, places = _sentences(c), {}
        for h, at, n, alts in c.execute("SELECT src_h, at, len, alts FROM ask ORDER BY rowid"):
            places.setdefault(h, ([], []))[0 if alts else 1].append(
                (at, at + n, set(_json(alts, []))) if alts else (at, at + n))
        listed, lists, filled_n = [], {}, 0
        for h, (firsts, unread) in places.items():
            over, filled = wordpack.list_reads(L.key, srcs[h], firsts, unread, asks)
            filled_n += len(filled)
            for row in over + filled:
                lists[row[5]] = row[6]
                listed.append((len(listed) + 1, h) + row)
        said, whose = [], []
        for key, entry, head in c.execute("SELECT a.key, a.entry, d.head FROM ask_entry a JOIN dentry d ON d.key = a.key "
                                          "AND d.entry = a.entry ORDER BY a.rowid"):
            s, name = wordpack.entry_list_sound(L.key, head, asks)
            if s:
                said.append((len(said) + 1, key, entry, s))
                whose.append((len(whose) + 1, key, entry, name))
        line = _json(meta.get("line_words"), {})
        if "gaps" in line:
            line = dict(line, gaps=line["gaps"] - filled_n)
        back = {"sound_lists": [{"key": k, "name": v} for k, v in sorted(lists.items())],
                "sound_lists_words": len(listed)} if lists else {}
        decl = soundlist.lists(L.code)
        cr = decl[0].get("credit") or {}
        schema = _schema_of(("listed", "dsound"))
        _write_db(path, [
            _meta_table({"published": _json(meta.get("published"), {}), "has": back, "line_words": line,
                         "licence": cr.get("licence") or "",
                         "credits": [{"key": "sounds:%s.%s" % (L.code, x["key"]), "name": x.get("name") or x["key"],
                                      "as": "how a word is said, where no dictionary says it",
                                      "licence": (x.get("credit") or {}).get("licence") or "",
                                      "by": (x.get("credit") or {}).get("by") or "",
                                      "home": (x.get("credit") or {}).get("home") or ""} for x in decl]}),
            (schema["listed"], "listed", ["src_h", "at", "len", "sound", "alts", "several", "source", "name", "stem"],
             listed),
            (schema["dsound"], "dsound", ["key", "entry", "source"], whose),
            (SAID[1], SAID[0], SAID[2], said)])
        return path
    finally:
        c.close()


def unsaid(c, heard):
    """HOW MANY WORDS OF A JOINED PACK HAVE NO SOUND, AND WHY, so that a page can say it and no word is dropped in silence ->
    {"words", "without", "why": {a key of NO_SOUND: number}, "examples": [the commonest twenty], "line": {"words",
    "without"}}; None for a language with no list of sounds.  `words` are the pack's words, `line` the words of its
    sentences.  `heard`: whether a list of sounds was joined."""
    import soundlist
    meta = _meta(c)
    L = languages.get_or_default(meta.get("lang") or "")
    if not soundlist.lists(L.code):
        return None
    asked = {k for (k,) in c.execute("SELECT DISTINCT key FROM ask_entry")} if "ask_entry" in _tables(c) else set()
    entries = {}
    for key, head, sound in c.execute("SELECT key, head, sound FROM dentry"):
        entries.setdefault(key, []).append((head, sound))
    why, without, n = {}, [], 0
    for key, head in c.execute("SELECT key, head FROM word ORDER BY rank, key"):
        n += 1
        mine = entries.get(key) or []
        if any(s for _h, s in mine):
            continue
        k = "no_entry" if not mine else ("not_in_list" if heard else "no_list") if key in asked else \
            "two_words" if all(" " in h for h, _s in mine) else "by_rule"
        why[k] = why.get(k, 0) + 1
        without.append(head)
    line = _json(meta.get("line_words"), {})
    return {"words": n, "without": len(without), "why": why, "examples": without[:20],
            "line": {"words": line.get("words", 0), "without": line.get("gaps", 0)}}


def unsaid_said(u):
    """What unsaid() counted, in a sentence for a page or a report."""
    n = lambda x: "{:,}".format(x)                             # noqa: E731
    have = "%s of %s words have a sound" % (n(u["words"] - u["without"]), n(u["words"]))
    if not u["without"]:
        return have + "."
    return "%s. %s have none: %s. The commonest: %s." % (have, n(u["without"]), "; ".join(
        "%s, %s" % (n(u["why"][k]), NO_SOUND[k]) for k in NO_SOUND if u["why"].get(k)), ", ".join(u["examples"][:8]))


def _schema_of(names):
    """{table: its CREATE TABLE} of the builder's own schema, so a file never carries a second copy of it."""
    import wordpack
    c = sqlite3.connect(":memory:")
    try:
        c.executescript(wordpack.SCHEMA)
        return {n: c.execute("SELECT sql FROM sqlite_master WHERE name = ?", (n,)).fetchone()[0] for n in names}
    finally:
        c.close()


# ---------------------------------------------------------------- compressed or not

def pressed(path):
    """`path` and, where that saves WORTH of it, `path`.gz in its place for the download -> {"file", "bytes", "sha256",
    "packed"?: {"file", "bytes", "sha256"}}.  The .gz names no time and no file, so the same file gives the same bytes."""
    out = {"file": os.path.basename(path), "bytes": os.path.getsize(path), "sha256": sha256_of(path)}
    gz = path + ".gz"
    with open(path, "rb") as f, open(gz, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0,
                                                                     compresslevel=9) as z:
        shutil.copyfileobj(f, z, 1 << 20)
    if os.path.getsize(gz) <= (1 - WORTH) * out["bytes"]:
        out["packed"] = {"file": os.path.basename(gz), "bytes": os.path.getsize(gz), "sha256": sha256_of(gz)}
    else:
        os.unlink(gz)
    return out


# ---------------------------------------------------------------- joining

def _whole(path, tables):
    """The part at `path` opened, or None: missing, damaged, not a part of this form."""
    if not path or not os.path.isfile(path):
        return None
    c = None
    try:
        c = _ro(path)
        if (c.execute("PRAGMA quick_check").fetchone() or ("",))[0] == "ok" and set(tables) <= set(_tables(c)) \
                and (_json(_meta(c).get("published"), {}) or {}).get("form") == FORM:
            return c
    except sqlite3.Error:
        pass
    if c is not None:
        c.close()
    return None


FROM_LIST = "list"          # meta `parts`, sounds: asked of the list on this device; no file of ours was fetched


def rows_say(path):
    """{table: a digest of its rows}, `parts` aside: what two packs say, whatever SQLite wrote them."""
    c, out = _ro(path), {}
    try:
        for t in sorted(_tables(c)):
            h = hashlib.sha256()
            for row in c.execute('SELECT * FROM "%s" ORDER BY rowid' % t):
                if not (t == "meta" and row[0] == "parts"):
                    h.update(repr(row).encode("utf-8"))
            out[t] = h.hexdigest()
    finally:
        c.close()
    return out


def join(words, dest, pict=None, sounds=None, from_list=False):
    """ONE ORDINARY PACK at `dest` out of the published files -> {"pict": bool, "sounds": bool, "unsaid": unsaid()'s}:
    which of the two parts is in it, and how many words have no sound and why.  `from_list`: with no file of sounds given,
    the list of sounds that is here, fetched from its authors, is asked in its place, and says the very same.  A part that is
    missing, damaged, or of another build is left out and the pack is whole without it: with no pictures it names none,
    with no sounds a computer that has the list asks its own.  Meta `parts` says what each part was (its sha256; "" for one
    left out; FROM_LIST for sounds the list gave), so that a page can offer again what is missing.  PublishError, and nothing
    at `dest`, when the words' own file is not one."""
    import soundlist
    c = _whole(words, ("word", "sent"))
    if c is None:
        raise PublishError("The file of the words is missing or damaged.")
    pub = _json(_meta(c).get("published"), {})
    c.close()
    got = {"pict": False, "sounds": False}
    parts = {"words": sha256_of(words), "pict": "", "sounds": ""}
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    part = dest + ".joining"
    shutil.copyfile(words, part)
    o = sqlite3.connect(part)
    try:
        o.execute("PRAGMA journal_mode = OFF")
        o.execute("PRAGMA synchronous = OFF")
        meta = _meta(o)
        has = _json(meta.get("has"), {})
        schema = _schema_of(("pict", "listed", "dsound"))
        o.execute(schema["pict"])                 # a reader of pictures asks the table itself (wordgen._pictures)

        def of_this_build(x):
            return x is not None and (_json(_meta(x).get("published"), {}) or {}).get("build") == pub.get("build")
        p = _whole(pict, PICT_TABLES)
        if of_this_build(p):
            cols = _columns(p, "pict")
            o.executemany("INSERT INTO pict (rowid, %s) VALUES (%s)" % (", ".join(cols), ",".join("?" * (len(cols) + 1))),
                          p.execute("SELECT rowid, %s FROM pict ORDER BY rowid" % ", ".join(cols)))
            o.executemany("INSERT INTO topic (rowid, key, topic, source) VALUES (?,?,?,?)",
                          p.execute("SELECT rowid, key, topic, source FROM topic ORDER BY rowid"))
            back = _json(_meta(p).get("has"), {})
            by = back.pop("topics_by", None)
            for k in HAS_PICT:
                has.pop(k, None)
            has.update(back)
            if isinstance(by, dict) and isinstance(has.get("topics_by"), dict):
                has["topics_by"].update(by)
            got["pict"], parts["pict"] = True, sha256_of(pict)
        o.execute("CREATE INDEX pict_ix ON pict(key)")
        made = dest + ".sounds"
        if from_list and not sounds:
            sounds = sounds_from_list(words, made)
        s = _whole(sounds, SOUND_TABLES)
        L = languages.get_or_default(meta.get("lang") or "")
        if of_this_build(s):
            o.execute(schema["listed"])
            o.execute(schema["dsound"])
            cols = _columns(s, "listed")
            o.executemany("INSERT INTO listed (%s) VALUES (%s)" % (", ".join(cols), ",".join("?" * len(cols))),
                          s.execute("SELECT %s FROM listed ORDER BY rowid" % ", ".join(cols)))
            # a word a list reads is no gap: the builder writes it no row of `reading` (wordpack.readings)
            o.executemany("DELETE FROM reading WHERE src_h = ? AND at = ? AND len = ? AND sound = ''",
                          s.execute("SELECT src_h, at, len FROM listed ORDER BY rowid").fetchall())
            o.executemany("INSERT INTO dsound (key, entry, source) VALUES (?,?,?)",
                          s.execute("SELECT key, entry, source FROM dsound ORDER BY rowid"))
            o.executemany("UPDATE dentry SET sound = ? WHERE key = ? AND entry = ? AND sound = ''",
                          s.execute("SELECT sound, key, entry FROM said ORDER BY rowid").fetchall())
            sm = _meta(s)
            has.update(_json(sm.get("has"), {}))
            if _json(sm.get("line_words"), {}):
                o.execute("INSERT OR REPLACE INTO meta VALUES ('line_words', ?)", (sm["line_words"],))
            got["sounds"], parts["sounds"] = True, FROM_LIST if sounds == made else sha256_of(sounds)
        elif not soundlist.lists(L.code):
            # no list exists for the language: nothing was left out, and the tables say "nothing" as the builder's do
            o.execute(schema["listed"])
            o.execute(schema["dsound"])
        got["unsaid"] = unsaid(o, got["sounds"])
        for x in (p, s):
            if x is not None:
                x.close()
        o.execute("INSERT OR REPLACE INTO meta VALUES ('has', ?)", (json.dumps(has, sort_keys=True),))
        o.execute("INSERT OR REPLACE INTO meta VALUES ('parts', ?)", (_dump(parts),))
        o.commit()
        o.close()
        os.replace(part, dest)
    finally:
        with contextlib.suppress(Exception):
            o.close()
        for x in (part, dest + ".sounds"):
            if os.path.exists(x):
                os.unlink(x)
    return got


# ---------------------------------------------------------------- the guard

# a path of somebody's computer, in the places that say where a thing comes from (a sentence may well say C:\ itself)
_PATH = re.compile(r"(?:^|[\s\"'=(\[,:])(?:/(?:home|Users|root|run/media|mnt|media|tmp|var|opt|private|Volumes|srv|data)/"
                   r"|[A-Za-z]:\\\\?[A-Za-z]|\\\\\\\\[A-Za-z]|file://)")


def never_derived():
    """{key or name: the name} of every source Parseh may carry only whole ("derive": false, owndict.whole_only)."""
    import owndict
    out = {}
    for code in owndict.languages_with():
        for x in owndict.fetched(code):
            key = "%s.%s" % (code, x["key"])
            if owndict.whole_only(key):
                name = x.get("name") or key
                for k in (key, name, name.partition(" (")[0]):          # "… (Ministry of Education, Taiwan)" or not
                    out[k] = name
    return out


def _here():
    """The folders of this computer that a file made on it could name."""
    out = {ROOT, os.path.realpath(ROOT), os.path.expanduser("~")}
    return sorted(x for x in out if len(x) > 3 and x != "/root")         # (an entry may well write /root/)


def _names(text, never):
    """The source of `never` a piece of provenance names, or None: a key only as a whole word of it."""
    for k, name in never.items():
        if k in text and (" " in k or re.search(r"(?<![\w.])%s(?![\w])" % re.escape(k), text)):
            return name
    return None


def guard(folder, pair=None):
    """WHAT STOPS THE FILES IN `folder` FROM BEING PUBLISHED, in sentences ([] when nothing does), read from the files
    themselves.  Every reason is given, not only the first."""
    pairs = sorted(f[:-len(".words.db")] for f in os.listdir(folder) if f.endswith(".words.db"))
    if pair is None:
        if len(pairs) != 1:
            return ["This folder holds no published pack." if not pairs else
                    "This folder holds more than one pack (%s)." % ", ".join(pairs)]
        pair = pairs[0]
    at = lambda what: os.path.join(folder, "%s.%s.db" % (pair, what))          # noqa: E731
    never = never_derived()
    bad = []
    builds = {}
    for what, read in (("words", _guard_words), ("pict", _guard_pict), ("sounds", _guard_sounds)):
        path = at(what)
        name = os.path.basename(path)
        if not os.path.isfile(path):
            if what != "sounds":
                bad.append("%s is missing." % name)
            continue
        c = None
        try:
            c = _ro(path)
            if (c.execute("PRAGMA quick_check").fetchone() or ("",))[0] != "ok":
                raise sqlite3.DatabaseError
            meta = _meta(c)
            pub = _json(meta.get("published"), {}) or {}
            builds[what] = (pub.get("build"), pub.get("form"), pub.get("pair"))
            if pub.get("pair") != pair:
                bad.append("%s says it is of the pair %s." % (name, pub.get("pair") or "(none)"))
            if pub.get("form") != FORM:
                bad.append("%s is of another form of published pack (%s; this Parseh writes %d)." % (
                    name, pub.get("form"), FORM))
            for k, v in sorted(meta.items()):
                if k in ("bands", "lengths", "check"):
                    continue
                if _PATH.search(v):
                    bad.append("%s names a folder of somebody's computer, in its record `%s`." % (name, k))
                n = _names(v, never)
                if n:
                    bad.append("%s names “%s”, which may be passed on only whole and never made into something "
                               "else (its record `%s`)." % (name, n, k))
            bad += ["%s: %s" % (name, x) for x in read(c, meta, never)]
        except (sqlite3.Error, ValueError, TypeError, KeyError) as e:
            bad.append("%s is damaged, or is no published file of a pack (%s)." % (name, e or "its check fails"))
        finally:
            if c is not None:
                c.close()
        with open(path, "rb") as f:
            body = f.read()
        for d in _here():
            if d.encode("utf-8") + b"/" in body or d.encode("utf-8") + b"\\" in body:
                bad.append("%s names a folder of this computer (%s)." % (name, d))
    if len(set(builds.values())) > 1:
        bad.append("The files are not of one build: %s." % ", ".join(
            "%s is %s" % (k, v[0]) for k, v in sorted(builds.items())))
    return list(dict.fromkeys(bad))


def _licensed(key, licence, where):
    """The sentence that refuses a source by its licence, or None."""
    s = SOURCES.get(key)
    if s is None or s["in"] != where:
        return ("it holds something from “%s” (%s), a source nobody has read the licence of for a published pack "
                "(lib/packpublish.py SOURCES)" % (key or "no source named", licence or "no licence named")) if s is None \
            else "it holds something from %s, which belongs in another file" % s["name"]
    if licence not in s["licences"]:
        return "%s now says its licence is “%s”; the one read for it is “%s”. Read the new one first" % (
            s["name"], licence or "nothing", " or ".join(s["licences"]))
    return None


def _guard_words(c, meta, never):
    bad = []
    tables = set(_tables(c))
    for t in sorted(tables - set(WORDS_TABLES) - set(MADE_HERE)):
        bad.append("it holds the table `%s`: %s." % (t, LEFT_TABLES.get(
            t, "a table nobody has read for a published pack (lib/packpublish.py WORDS_TABLES)")))
    for t in ("word", "form", "trans", "sent", "topic", "dentry"):
        if t not in tables:
            bad.append("it lacks the table `%s`, which every pack of this Parseh has." % t)
    for k in sorted(set(meta) - set(META)):
        if k.startswith("shelf"):
            bad.append("it says which books and videos somebody has (its record `%s`)." % k)
        else:
            bad.append("it holds the record `%s`: nobody has read it for a published pack (lib/packpublish.py META)." % k)
    # what it was made with (a0.8.11, lib/madeof.py): a digest a part, of Parseh's own files and rules, and nothing else
    stamp = _json(meta.get("made_of"), None) if "made_of" in meta else {}
    if not isinstance(stamp, dict) or not all(re.fullmatch(r"[a-z_]+", k) and re.fullmatch(r"([0-9a-f]{12})?", str(v))
                                              for k, v in stamp.items()):
        bad.append("its record `made_of` holds something else than the digests of what it was made with.")
    if not re.fullmatch(r"[0-9]*", meta.get("corpus_cut") or ""):
        bad.append("its record `corpus_cut` is not the number of a rule.")
    L = languages.LANGS.get(meta.get("lang") or "") or languages.get_or_default(meta.get("lang") or "")
    if not meta.get("lang") or L.key != meta.get("lang"):
        bad.append("it is of a language this Parseh does not know (%s)." % (meta.get("lang") or "none named"))
    has = _json(meta.get("has"), {})
    for k in sorted(set(has) - set(HAS)):
        if k in HAS_PICT:
            if has[k]:
                bad.append("it promises pictures (its figure `%s`) that are in another file." % k)
        elif k in HAS_SOUNDS:
            bad.append("it names a list of sounds (its figure `%s`)." % k)
        elif k in HAS_LEFT:
            bad.append("it says how much of somebody's own books it holds (its figure `%s`)." % k)
        else:
            bad.append("it holds the figure `%s`: nobody has read it for a published pack (lib/packpublish.py HAS)." % k)
    used = has.get("used") or {}
    if used.get("chunks"):
        bad.append("it counts %s sentences of somebody's own books and videos." % used["chunks"])
    # --- the sentences, each by what it says of itself
    strange, own, paths, unread = {}, 0, 0, {}
    for source, ref, origin in c.execute("SELECT source, ref, origin FROM sent"):
        o = _json(origin, {})
        if source == 3 or (ref or "").startswith("chunk:") or o.get("source") == "chunk" or o.get("book"):
            own += 1
            continue
        if source not in KINDS:
            unread[source] = unread.get(source, 0) + 1
            continue
        k = (_source_of(o), o.get("licence") or "")
        strange[k] = strange.get(k, 0) + 1
        if _PATH.search(origin or "") or _PATH.search(ref or ""):
            paths += 1
        n = _names((origin or "") + " " + (ref or ""), never)
        if n:
            strange[("never", n)] = strange.get(("never", n), 0) + 1
    if own:
        bad.append("it holds %d sentence%s of somebody's own books, videos or notes." % (own, "" if own == 1 else "s"))
    for k, n in sorted(unread.items()):
        bad.append("it holds %d sentence%s of a kind nobody has read for a published pack (%s)." % (n, "" if n == 1 else "s", k))
    if paths:
        bad.append("%d of its sentences name a folder of somebody's computer." % paths)
    seen = set()
    for (key, licence), n in sorted(strange.items()):
        if key == "never":
            bad.append("%d of its sentences name “%s”, which may be passed on only whole and never made into something "
                       "else." % (n, licence))
            continue
        seen.add((key, licence))
        why = _licensed(key, licence, "words")
        if why:
            bad.append("%s (%d sentence%s)." % (why, n, "" if n == 1 else "s"))
    # --- the topics, the written entries, the entries
    if "topic" in tables:
        for source, n in c.execute("SELECT source, COUNT(*) FROM topic GROUP BY source ORDER BY source"):
            if source in TOPICS:
                continue
            if source == "arasaac":
                bad.append("it holds %d topics of ARASAAC's, which belong in the file of pictures." % n)
            elif (source or "").partition(":")[0] in ("book", "video"):
                bad.append("it holds the topic of somebody's own book or video (%s)." % source)
            elif _names(source or "", never):
                bad.append("%d of its topics come from “%s”, which may be passed on only whole and never made into "
                           "something else." % (n, _names(source, never)))
            else:
                bad.append("it holds %d topics from “%s”, a source nobody has read the licence of for a published pack "
                           "(lib/packpublish.py TOPICS)." % (n, source))
        for (topic,) in c.execute("SELECT DISTINCT topic FROM topic WHERE topic LIKE 'book:%' OR topic LIKE 'video:%'"):
            bad.append("it holds the topic of somebody's own book or video (%s)." % topic)
    if "wentry" in tables:
        for (wid,) in c.execute("SELECT DISTINCT substr(wid, 1, instr(wid || ':', ':') - 1) FROM wentry"):
            if _names(wid or "", never):
                bad.append("it holds entries of “%s”, which may be passed on only whole and never made into something "
                           "else." % _names(wid, never))
            elif not re.fullmatch(r"[a-z.]+\.written(-[a-z.]+)?", wid or ""):
                bad.append("it holds written entries of a source nobody knows (%s)." % wid)
        for (ex,) in c.execute("SELECT DISTINCT example FROM wentry WHERE example != ''"):
            ref = (_json(ex, {}) or {}).get("ref") or ""
            # ("Tatoeba, tatoeba:direct:1234": the collection by its name, then the sentence's own number)
            if ref and ref.rpartition(", ")[2].partition(":")[0] not in SOURCES:
                bad.append("a written entry quotes a sentence of a source nobody knows (%s)." % ref)
                break
    # --- the credits: every source that is in the file, under the licence read for it
    credits = _json(meta.get("credits"), []) or []
    told = {(x.get("key"), x.get("licence")) for x in credits}
    for x in credits_of(c, meta):
        if (x["key"], x["licence"]) not in told:
            bad.append("its credits do not name %s (%s)." % (x["name"], x["licence"] or "no licence"))
        why = (x["key"], x["licence"]) not in seen and _licensed(x["key"], x["licence"], "words")
        if why:
            bad.append("%s." % why)
    for key, licence in sorted(told, key=str):
        if str(key).partition(":")[0] not in TOOLS and key not in SOURCES:
            bad.append("its credits name “%s” (%s), a source nobody has read the licence of (lib/packpublish.py SOURCES)."
                       % (key, licence))
    read_by = any(str(k).startswith("analyzer") for k, _l in told)
    marks = [t for t, sql in (("role", "SELECT 1 FROM role LIMIT 1"), ("choice", "SELECT 1 FROM choice LIMIT 1"),
                              ("ezafe", "SELECT 1 FROM ezafe LIMIT 1"),
                              ("reading", "SELECT 1 FROM reading WHERE sound != '' LIMIT 1")) if t in tables
             and c.execute(sql).fetchone()]
    if marks and not read_by:
        bad.append("an analyzer read its sentences (the table `%s`), and its credits name none." % marks[0])
    if (_json(meta.get("model"), {}) or {}).get("used") and not any(str(k).startswith("model") for k, _l in told):
        bad.append("the sentence model ranked its sentences, and its credits do not name it.")
    return bad


def _guard_pict(c, meta, never):
    bad = []
    for t in sorted(set(_tables(c)) ^ set(PICT_TABLES)):
        bad.append("its tables are not those of a file of pictures (`%s`)." % t)
    if bad:
        return bad
    why = _licensed("arasaac", meta.get("licence") or "", "pict")
    if why:
        bad.append(why + ".")
    if not meta.get("credit"):
        bad.append("it does not carry ARASAAC's credit.")
    for (s,) in c.execute("SELECT DISTINCT source FROM topic WHERE source != 'arasaac'"):
        bad.append("it holds topics of “%s”; only ARASAAC's belong here." % s)
    return bad


def _guard_sounds(c, meta, never):
    import soundlist
    bad = []
    for t in sorted(set(_tables(c)) ^ set(SOUND_TABLES)):
        bad.append("its tables are not those of a file of sounds (`%s`)." % t)
    if bad:
        return bad
    code = ((_json(meta.get("published"), {}) or {}).get("pair") or "").split("-")[0].split(".")[0]
    decl = {x["key"]: x for x in soundlist.lists(code)}
    for key, name in c.execute("SELECT DISTINCT source, name FROM listed"):
        if key not in decl:
            bad.append("it holds sounds of “%s”, a list Parseh does not declare." % (name or key))
        elif _names("%s.%s %s" % (code, key, name), never):
            bad.append("it holds sounds of “%s”, which may be passed on only whole and never made into something else."
                       % name)
    names = {x.get("name") or k for k, x in decl.items()}
    for (name,) in c.execute("SELECT DISTINCT source FROM dsound"):
        if name not in names:
            bad.append("it holds sounds of “%s”, a list Parseh does not declare." % name)
    said = {(x.get("credit") or {}).get("licence") or "" for x in decl.values()}
    if not meta.get("licence") or meta["licence"] not in said:
        bad.append("its licence (%s) is not the one its list has here." % (meta.get("licence") or "none named"))
    return bad


# ---------------------------------------------------------------- what is in it

def content_of(folder, pair):
    """The sha256 of WHAT THE PACK SAYS: every row of every table of the published files but their records, in their
    order.  Two builds from the same sources on two days say the same, though their dates differ."""
    h = hashlib.sha256()
    for what in ("words", "pict", "sounds"):
        path = os.path.join(folder, "%s.%s.db" % (pair, what))
        if not os.path.isfile(path):
            continue
        c = _ro(path)
        try:
            for t in _tables(c):
                if t == "meta":
                    continue
                h.update(("%s.%s\n" % (what, t)).encode())
                for row in c.execute("SELECT * FROM %s ORDER BY rowid" % t):
                    h.update(repr(row).encode("utf-8", "surrogatepass"))
        finally:
            c.close()
    return h.hexdigest()


def figures(folder, pair):
    """{"levels": [{"level", "words", "usable", "ready", "sentences", "pictures"}], "words", "sentences", "pictures",
    "translated", "meanings", "rules", "format", "built", "corpus_built", "dict_built"} of the published files."""
    c = _ro(os.path.join(folder, pair + ".words.db"))
    try:
        meta = _meta(c)
        bands = {b["level"]: b for b in _json(meta.get("bands"), []) or []}
        sents = dict(c.execute("SELECT w.level, COUNT(*) FROM sent s JOIN word w ON w.key = s.key GROUP BY w.level"))
        words = dict(c.execute("SELECT level, COUNT(*) FROM word GROUP BY level"))
        level = dict(c.execute("SELECT key, level FROM word"))
        out = {"words": sum(words.values()), "sentences": sum(sents.values()),
               "different": c.execute("SELECT COUNT(DISTINCT ref) FROM sent").fetchone()[0],
               "translated": c.execute("SELECT COUNT(DISTINCT ref) FROM sent WHERE dst != ''").fetchone()[0],
               "meanings": c.execute("SELECT COUNT(*) FROM trans").fetchone()[0],
               "rules": int(meta.get("rules") or 0), "format": int(meta.get("format") or 0),
               "built": meta.get("built"), "corpus_built": meta.get("corpus_built"), "dict_built": meta.get("dict_built")}
    finally:
        c.close()
    pics = {}
    p = _whole(os.path.join(folder, pair + ".pict.db"), PICT_TABLES)
    if p is not None:
        for (k,) in p.execute("SELECT DISTINCT key FROM pict"):
            pics[level.get(k)] = pics.get(level.get(k), 0) + 1
        p.close()
    out["pictures"] = sum(pics.values())
    out["levels"] = [{"level": n, "words": words.get(n, 0), "usable": (bands.get(n) or {}).get("usable", 0),
                      "ready": bool((bands.get(n) or {}).get("ready")), "sentences": sents.get(n, 0),
                      "pictures": pics.get(n, 0)} for n in sorted(set(words) | set(bands))]
    out["ready"] = [x["level"] for x in out["levels"] if x["ready"]]
    return out


# ---------------------------------------------------------------- tried

@contextlib.contextmanager
def empty_place(folder):
    """Inside it Parseh has nothing but what is put in `folder`: no dictionary, sentences, pictures, translators,
    analyzers, books, videos or words of anybody's -- what a device has that just got a ready-made pack."""
    import analyzer
    import books
    import corpus
    import getanalysis
    import getarasaac
    import getsyn
    import lookup
    import translators
    import wordpack
    import wordstore
    import ytpages
    at = lambda *p: os.path.join(folder, *p)                   # noqa: E731
    want = [(corpus, "CORPUS_DIR", at("corpus")), (wordpack, "CORPUS_DIR", at("corpus")), (lookup, "DICT_DIR", at("dict")),
            (getarasaac, "ARASAAC_DIR", at("arasaac")), (getsyn, "MT_DIR", at("mt")), (translators, "MT_DIR", at("mt")),
            (books, "BOOKS_DIR", at("books")), (ytpages, "VIDEOS", at("videos")), (wordstore, "WORDS_DIR", at("words")),
            (getanalysis, "FOLDER", at("analysis"))]
    was = [(m, n, getattr(m, n)) for m, n, _v in want]
    backends, loaded = dict(analyzer._BACKENDS), analyzer._defaults_loaded
    for m, n, v in want:
        os.makedirs(v, exist_ok=True)
        setattr(m, n, v)
    analyzer.reset(())
    try:
        yield folder
    finally:
        for m, n, v in was:
            setattr(m, n, v)
        with analyzer._LOCK:
            analyzer._BACKENDS.clear()
            analyzer._BACKENDS.update(backends)
            analyzer._defaults_loaded = loaded
        analyzer.clear_cache()


# a word answered well for weeks (wordgen.stage: "mature"), and five answers behind it
_SEEN = {"state": {"state": "review", "interval": 30}, "history": [{"ref": "", "form": 1, "rating": 3}] * 5}


def _ways(ids):
    """The ways a pair is asked, as settings of wordgen.make: each direction, with pictures and without, a word new and
    one well known, every kind of exercise switched on; then each kind by itself, the others switched off; and the
    recall practice."""
    import wordgen
    for direction in ("comprehension", "production"):
        for pictures in (True, False):
            for known in (False, True):
                yield ("%s%s, %s" % (direction, "" if pictures else ", no pictures", "a word known well" if known else "a new word"),
                       {"direction": direction, "build_sentence": True, "pictured": ids if pictures else set()}, known)
    for kind, _name, _what in wordgen.TYPES:
        if kind not in wordgen.LADDER_IDS:
            continue                                           # (a match is drawn from the words met: not one word's)
        for direction in ("comprehension", "production"):
            yield ("%s, only “%s”" % (direction, kind), {
                "direction": direction, "build_sentence": True, "pictured": ids,
                "types_off": [x for x in wordgen.TYPE_IDS if x != kind]}, kind != "meaning")
    yield "recall", {"direction": "production", "practice": "recall", "pictured": set()}, True


def tried(folder, pair, work, per_way=40, seed="tried"):
    """THE PUBLISHED FILES TRIED, before anybody is asked to publish them: joined in `work` (an empty folder, the
    caller's), opened by Parseh's own code with nothing else there, and some hundreds of exercises made, of each kind the
    pair has, in both directions, with pictures and without -> {"made", "kinds": {name: number}, "none", "faults":
    [sentences], "examples": [ten exercises in words], "unsaid": unsaid()'s without a list, "unsaid_with": and with its
    sounds}.  Words of every level, drawn by `seed`: the same pack gives
    the same trial."""
    import lookup
    import soundlist
    import wordgen
    import wordpack
    import wordstore
    code, _, gloss = pair.rpartition("-")
    here = [soundlist.path_for("%s.%s" % (languages.get_or_default(code).code, x["key"]))
            for x in soundlist.installed_lists(languages.get_or_default(code).code)]
    out = {"made": 0, "none": 0, "kinds": {}, "faults": [], "examples": []}
    with empty_place(work):
        dest = wordpack.path_for(code, gloss)
        at = lambda what: os.path.join(folder, "%s.%s.db" % (pair, what))           # noqa: E731
        got = join(at("words"), dest, at("pict"), None if not PUBLISH_SOUNDS else at("sounds"))
        if not got["pict"]:
            out["faults"].append("the file of pictures could not be joined")
        out["unsaid"] = got["unsaid"]
        c = wordpack.open(code, gloss)
        if c is None:
            out["faults"].append("Parseh cannot open the joined pack")
            return out
        try:
            if (c.execute("PRAGMA integrity_check").fetchone() or ("",))[0] != "ok":
                out["faults"].append("the joined pack is damaged")
            ids = {r[0] for r in c.execute("SELECT DISTINCT pid FROM pict")}
            rng = random.Random("%s|%s" % (seed, pair))
            levels = {}
            for key, level in c.execute("SELECT key, level FROM word ORDER BY rank"):
                levels.setdefault(level, []).append(key)
            pictured = [r[0] for r in c.execute("SELECT DISTINCT p.key FROM pict p JOIN word w ON w.key = p.key "
                                                "ORDER BY w.rank")]
            base = wordstore.settings(code, gloss)
            known = set(k for ks in levels.values() for k in ks[:200])
            examples = {}
            for label, cfg, seen in _ways(ids):
                keys = []
                for level in sorted(levels):
                    keys += rng.sample(levels[level], min(len(levels[level]), max(1, per_way // max(1, len(levels)))))
                if cfg["pictured"]:
                    keys += rng.sample(pictured, min(len(pictured), per_way // 2))
                for i, key in enumerate(keys):
                    try:
                        ex = wordgen.make(c, key, _SEEN if seen else None, dict(base, **cfg), known, "%s|%s|%d" % (seed, label, i))
                    except Exception as e:                     # noqa: BLE001 -- this is what the trial looks for
                        out["faults"].append("the exercise of “%s” (%s) stops with %s: %s" % (
                            key, label, type(e).__name__, str(e)[:120]))
                        continue
                    if ex is None:
                        out["none"] += 1
                        continue
                    why = _wrong_with(ex, ids)
                    if why:
                        out["faults"].append("the exercise of “%s” (%s) %s" % (key, label, why))
                        continue
                    out["made"] += 1
                    kind = wordgen.FORMS.get(ex["form"], str(ex["form"]))
                    out["kinds"][kind] = out["kinds"].get(kind, 0) + 1
                    examples.setdefault(kind, []).append(in_words(ex, kind))
            order = sorted(examples)
            while len(out["examples"]) < 10 and any(examples.values()):
                for k in order:
                    if examples[k] and len(out["examples"]) < 10:
                        out["examples"].append(examples[k].pop(rng.randrange(len(examples[k]))))
        finally:
            c.close()
        if os.path.isfile(at("sounds")):
            # a device that fetches the list itself, and has no dictionary, must hear what the file of sounds says
            one, other = os.path.join(work, "file.db"), os.path.join(work, "list.db")
            got = join(at("words"), one, at("pict"), at("sounds"))
            out["unsaid_with"] = got["unsaid"]
            if not got["sounds"]:
                out["faults"].append("the file of sounds could not be joined")
            elif here:
                for p in here:
                    shutil.copy(p, os.path.join(lookup.DICT_DIR, os.path.basename(p)))
                join(at("words"), other, at("pict"), from_list=True)
                if rows_say(one) != rows_say(other):
                    out["faults"].append("the list of sounds fetched from its authors does not say what the file of sounds says")
    if not out["made"]:
        out["faults"].append("no exercise could be made of it")
    return out


def _wrong_with(ex, ids):
    """What is wrong with an exercise somebody would be shown, or None."""
    if not (ex.get("markdown") or "").startswith(":::exercise"):
        return "has no text"
    if not (ex.get("accept") or ex.get("answer") or ex.get("form") in (3, 5, 8, 9)):
        return "has no answer"
    for pid in re.findall(r"images/arasaac-(\d+)", ex["markdown"]):
        if int(pid) not in ids:
            return "shows a picture the pack does not name"
    return None


def in_words(ex, kind):
    """One exercise for the report: its kind, the word, what is asked, what there is to choose from, the answer."""
    def plain(x):
        x = re.sub(r"\[\[w\d*\]\]", "____", x)
        x = re.sub(r"\[\^\w+\]|\{[^}]*\}|\*\*", "", x)
        return re.sub(r"[\[\]]", "", x).strip()
    said, choices = {}, []
    for line in (ex.get("markdown") or "").splitlines():
        row = re.match(r"- \[[^\]]*\] (.*)", line)
        if row:
            choices.append(plain(row.group(1)))
            continue
        field = re.match(r"([a-z-]+): (.*)", line)
        if field:
            said[field.group(1)] = field.group(2)
    text = [plain(said[k]) for k in ("prompt", "front", "text") if said.get(k)]
    picture = re.search(r"images/arasaac-(\d+)", ex.get("markdown") or "")
    if picture:
        text.append("(pictogram %s)" % picture.group(1))
    return {"kind": kind, "word": (ex.get("word") or {}).get("head") or ex.get("unit") or "",
            "text": " / ".join(x for x in text if x)[:400], "choices": choices[:12],
            "answer": str(ex.get("answer") or "")[:200]}
