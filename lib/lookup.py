#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The dictionary behind a chunk nobody has glossed.

    import lookup
    lookup.available("fa")            # is there a dictionary for this language
    lookup.look_up("fa", "دوباره می‌سازمت وطن")

A reading edition and a video are worth reading only when the glosses are
written, and writing them takes weeks.  Until they are, every chunk is a
phrase the reader cannot get past.  This looks the words up.

WHAT THIS IS NOT.  A bare look-up is not a gloss and is never written as
one.  A gloss is a judgement about THIS word in THIS sentence: which of
eleven senses is meant, what the ending is doing, why the idiom is not the
sum of its parts.  A dictionary alone knows none of that.  What CAN be
written as a gloss since a0.8.7 is what lib/glossing.py chose for the word
in its sentence from several sources that agree (the dictionaries, the
corpora's human translations, the analyzer, a translator, the models where
installed: docs/glossing.md) -- the "Parseh itself" way of glossing, which
lands through lib/glossregion.py's rules like an LLM's answer.  A word only
the translator supplies serves that one chunk and never enters the lexicon.
This module stays the bare look-up, and writes nothing.  So everything here is
returned marked -- with the source it came from and the route by which the
word was found -- and both readers draw it in their own chrome, apart from
the written glosses, with the source named on it.  The studio's glossary has
shown a guess as a red row since it had rows (markdown/app/htmlgen.py); this
is the same instinct one door along.

Nothing here ever writes to a book, a video or the Anki store.  An entry
becomes a gloss only when somebody editing a chunk takes it from the sources
sidebar beside the gloss editor into the vocabulary field, and saves; the
save goes down the ordinary edit route (lib/texwrite.py,
youtube/lib/annwrite.py) with the ordinary checkers on the far side.  What
the sidebar inserts is built from a hit's `headword` and `head_sound` -- the
LEMMA's own sound, never the sound of the form the chunk happened to hold.

WHERE THE DATA IS.  `dict/<code>.db`, one SQLite file per language, built by
lib/getdict.py and carried by nobody: they are tens of megabytes, they are
somebody else's work under somebody else's licence, and the toolbox has
always shipped the doors and none of the content.  A language with no file
has no lookup, and both readers simply do not offer it -- the same way a
book with no narration has no scrub bar.  sqlite3 is in the standard
library, so this costs nothing to install.

WHY SQLITE AND NOT A FILE OF LINES.  A Wiktionary extract for one language
is 30-100 MB and the server is stdlib Python on somebody's laptop, answering
a click while a video plays.  An index and a page cache beat reading a file.

THE ONLY HARD PART is that a dictionary is keyed by lemma and a chunk is
running text: `می‌کنم` is under `کردن`, `लड़कों` under `लड़का`,
`sāvatthiyaṃ` under `sāvatthī`.  `_routes` below is the cascade, and it is
allowed to fail: what it tried comes back with the answer, so a reader can
see that the word was looked for and not found rather than assume the
dictionary has nothing to say about the language.
"""
import collections
import functools
import itertools
import json
import os
import re
import sqlite3
import sys
import threading
import unicodedata

LIB = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(LIB)
DICT_DIR = os.path.join(ROOT, "dict")
LANG_DIR = os.path.join(LIB, "lang")

sys.path.insert(0, LIB)
import languages                                               # noqa: E402
import langstamp   # noqa: E402,F401  before any language file is read: how each stands as this run begins
import langfile                                                # noqa: E402
import translit                                                # noqa: E402

# fixes.md 3 translit (a): a form is said by its own rows unless it IS the headword (spelt so), not whenever one of
# its rows is bare
RULE_OWN_ROW_IS_HEADWORD = True

# How many of each to hand back.  A dictionary page for a common word runs to
# forty senses; a cloud over a line of text has room for a few, and a reader
# who needs the forty has a dictionary of their own.
MAX_HITS = 4
MAX_SENSES = 3

# For a language written without spaces, how long a word may be and how many
# a chunk may be cut into.  Japanese words run to three or four characters
# and rarely past six; twelve is room for a compound nobody expected, and the
# ceiling on pieces is a guard against a chunk somebody pasted a paragraph
# into.
MAX_TOKEN = 12
MAX_PIECES = 40

# How many rows a chunk's OWN words may have (look_up's `authoritative`).
# Not the guard of 24 on a cut this file made: these are words a person
# divided, each is given back under its own place, and 400 is a 400-character
# chunk -- the most serve.py reads -- cut one character at a time.
MAX_OWN_WORDS = 400

# How many affixes may come off one word, and how many spellings may be tried
# for it in all.  Persian stacks them -- نمی‌بینمش is ne- + mi- + بین + -am +
# -aš, a prefix and a suffix -- so one strip can never be enough.
#
# TWO, AND NOT THREE, AND THAT WAS MEASURED.  Depth three was the first
# guess.  Run over all 16,879 Persian headwords with each word's own entry
# hidden, depth 3 differs from depth 2 on thirty of them and every single one
# is an invention: زرتشت (Zoroaster) read as زر (gold), لیتیم (lithium) as لی,
# موریتانی (Mauritania) as مور, حشیش as ح.  Not one correct answer is gained.
# A third strip is where a word stops being a word and becomes whatever
# letters are left, so the ceiling is the point at which peeling still
# explains something.
MAX_PEEL = 2
MAX_ROUTES = 60

# THE SHAPE OF dict/<code>.db -- SCHEMA below, and the rows getdict.py puts
# in it through create() -- as a number (lib/version.py FORMATS).  The
# database carries none.  RAISE IT when the shape changes so that the Parseh
# before this one would read a dictionary wrong: a column it asks for gone
# or meaning something else.  A column added that an older reader never
# asks for is not such a change.
DB_FORMAT = 1

SCHEMA = """
PRAGMA journal_mode = OFF;
CREATE TABLE meta  (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE entry (
  id       INTEGER PRIMARY KEY,
  headword TEXT NOT NULL,
  translit TEXT NOT NULL DEFAULT '',
  -- HOW THE WORD IS SAID, in the register this language's editions are
  -- written in (lib/lang/<code>.ipa.json says which).  The transliteration a
  -- reader sees is derived FROM THIS and not from `translit`: the source's
  -- own romanisation of Persian is the classical one, so `translit` holds
  -- kitāb, xwāndan and dōst -- correct romanisations of a Persian nobody in
  -- Tehran speaks.  A pronunciation is a fact and the walk from it is a
  -- table; asking a 4B model to romanise instead gave the register it had
  -- seen most of, which was the same wrong one.
  ipa      TEXT NOT NULL DEFAULT '',
  -- HOW THE WORD IS READ, for a language whose writing does not say: the
  -- kana of a Japanese word.  Wiktionary keeps it in the head template
  -- (日本語 -> にほんご) and it is stored for the same reason the
  -- pronunciation is -- a model shown only the rōmaji `nihongo` and asked
  -- for the kana of a chunk answers `nihongo`, because that is what it was
  -- given.
  reading  TEXT NOT NULL DEFAULT '',
  pos      TEXT NOT NULL DEFAULT '',
  sense    TEXT NOT NULL DEFAULT '',     -- the senses, one per line
  -- WHAT REGISTER EACH SENSE BELONGS TO, one line per line of `sense`, the
  -- source's own tags joined by commas: `obsolete`, `archaic`, `dialectal`,
  -- `figurative`, and the rest.  A dictionary that lists every sense a word
  -- can EVER have buries the one this page means -- شیر is lion, faucet,
  -- tiger and milk, and the panel used to print them in whatever order
  -- Wiktionary happened to hold them.  These tags are what makes an
  -- ordering possible without asking anybody: a sense nobody has written
  -- since 1900 is not what a reader is looking at.  A tag with a colon is a
  -- fact about how the sense is used and not a register (`aux:sein`, the
  -- auxiliary German gives that meaning; `obj:dat`, what it governs), and so
  -- is `with-dative`; neither moves a sense up or down.
  sense_tags TEXT NOT NULL DEFAULT '',
  -- WHAT THE HEAD LINE SAYS AND NOTHING ELSE DOES, as a JSON object, '' when
  -- it says nothing: a Japanese verb's class and transitivity, a Chinese
  -- verb's type (vo is separable, vc takes a potential), a Persian verb's
  -- literary present stem and its sound.  A verb entry needs every one of
  -- them and none is a form or a sense.  lib/getdict.py _head says what goes
  -- in; a dictionary built before it has no such column, and every reader
  -- asks `_has_col` first.
  head     TEXT NOT NULL DEFAULT ''
);
-- Every way a word can appear on a page, pointing at the entry it belongs
-- to: the headword itself, every inflected form the source lists, and every
-- page that says "genitive singular of X".  This table is why the cascade
-- below can be short -- Wiktionary carries the morphology, so most languages
-- need no rules of their own at all.
CREATE TABLE form  (
  form     TEXT NOT NULL,
  entry_id INTEGER NOT NULL,
  note     TEXT NOT NULL DEFAULT '',     -- "plural", "genitive singular", ...
  -- HOW THIS FORM IS ROMANISED, which the pronunciation cannot say: IPA is
  -- recorded per lemma, so it romanises ساختن and never می‌سازم.  The
  -- source's form table does carry it (mí-sâzam), and it is the one a reader
  -- meeting that word actually needs -- and the one a model asked to invent
  -- it got wrong, answering with the infinitive.
  roman    TEXT NOT NULL DEFAULT '',
  -- HOW THIS FORM IS SAID, where the source says: a French conjugation row
  -- carries it (prends /pʁɑ̃/, aimons /ɛ.mɔ̃/), and so does a page that is
  -- only "simple past of help" (helped /hɛlpt/).  The lemma's pronunciation
  -- cannot give either, and a verb entry prints both.
  ipa      TEXT NOT NULL DEFAULT ''
);
CREATE INDEX form_ix  ON form(form);
CREATE INDEX entry_ix ON entry(headword);
-- ONE ENTRY'S WHOLE TABLE, which is what a verb entry reads: its stems, its
-- participle, its auxiliary.  Without this that is a scan of the entire form
-- table per hit -- 0.061 s on German's 2 429 661 rows, measured -- and a
-- chunk asks it for every verb in it, the reader's look-ahead for ten chunks
-- more.  A dictionary built before this has no index and is still read
-- correctly, only slower: they are opened read-only and cannot be given one.
CREATE INDEX IF NOT EXISTS form_entry_ix ON form(entry_id);
-- A SENSE'S OWN EXAMPLES, with the translation the source gives them (a0.8.0,
-- for the Words door: "Oggi fa un freddo cane!" -> "Today is freezing
-- cold!").  `sense` is the 0-based line of entry.sense the example belongs
-- to.  Only examples with a translation, at most three a sense, none longer
-- than getdict.EXAMPLE_MAX: an untranslated quotation teaches a learner
-- nothing.  A dictionary built before a0.8.0 has no such table and is read
-- exactly as before (examples() answers []).
CREATE TABLE example (
  entry_id INTEGER NOT NULL,
  sense    INTEGER NOT NULL,
  text     TEXT NOT NULL,
  trans    TEXT NOT NULL,
  ref      TEXT NOT NULL DEFAULT ''
);
CREATE INDEX example_ix ON example(entry_id);
-- WHAT A SENSE IS ABOUT, in the source's own labels (`zoology`, `cooking`):
-- the Words door's topics.  Same `sense` as above.
CREATE TABLE topic (
  entry_id INTEGER NOT NULL,
  sense    INTEGER NOT NULL,
  topic    TEXT NOT NULL
);
CREATE INDEX topic_ix ON topic(entry_id);
-- AN ENGLISH ENTRY'S TRANSLATION TABLES (a0.8.0, C10 of 2026-12-03): the
-- words Wiktionary gives for it in the other languages Parseh has, one row a
-- word.  `line` is the line of entry.sense wiktextract put the table under
-- (-1: under the page, or a sense the cap cut); `sense` the table's own
-- heading ("animal", "male canine"), and `heading` its order on the page.
-- `folded` is the word as lookup folds it in its own language (marks and
-- case off), what a pack word is matched by.  Kept only for English entries
-- in practice: the other extracts carry no tables.  A dictionary built
-- before has no such table; translations() answers [] then.
CREATE TABLE translation (
  entry_id INTEGER NOT NULL,
  line     INTEGER NOT NULL,
  heading  INTEGER NOT NULL,
  sense    TEXT NOT NULL,
  lang     TEXT NOT NULL,
  word     TEXT NOT NULL,
  folded   TEXT NOT NULL,
  roman    TEXT NOT NULL DEFAULT '',
  tags     TEXT NOT NULL DEFAULT ''
);
CREATE INDEX translation_ix ON translation(entry_id);
CREATE INDEX translation_word_ix ON translation(lang, folded);
"""

# One connection per (thread, language): the server is a ThreadingHTTPServer
# and a sqlite3 connection is not to be shared across threads.  The same
# pattern texgen.ThreadDict and store.lib() use for their own per-request
# state.
_CONNS = threading.local()
_RULES = {}


def path_for(code):
    """Where this language's dictionary would be, whether or not it is: dict/ar.db,
    or a variety's own beside it (dict/ar.egy.db, `code` "ar.egy")."""
    return os.path.join(DICT_DIR, "%s.db" % languages.get_or_default(code).key)


def available(code):
    """Is there a dictionary for this language that can actually be read?

    ONE QUESTION, ONE ANSWER.  This used to ask the filesystem while
    `about()` asked the connection cache, and the two could disagree -- which
    is exactly what they did: the reader's button appeared because the file
    was there, the panel came up empty because the cache still said there was
    no file, and the setup page said "no dictionary yet" about a dictionary
    that was plainly in dict/.  Both go through `_conn` now, so a file that
    exists but cannot be opened is not an available dictionary and nothing
    can be told two different stories.
    """
    return _conn(code) is not None


def _stamp(path):
    """What this file is, as far as anything here needs to know: when it
    changed and how big it is, or None if it is not there."""
    try:
        st = os.stat(path)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _conn(code):
    """This thread's connection to that language's dictionary, or None.

    Read-only (`mode=ro`): nothing in the toolbox writes to a dictionary
    after getdict.py has built it, and saying so means a corrupt file is an
    error here rather than a half-written one later.

    THE FILE IS RE-EXAMINED EVERY TIME, and this is the whole of the bug that
    made the feature look broken.  The cache used to be keyed by language
    alone, so whatever a thread found the first time it asked -- including
    "there is nothing here" -- it went on answering forever.  On a threading
    server that meant: build a dictionary from the page, and every thread
    that had answered a request before the build kept saying there was none.
    A stat is cheap; being permanently wrong is not.
    """
    L = languages.get_or_default(code)
    code = L.key
    have = getattr(_CONNS, "map", None)
    if have is None:
        have = _CONNS.map = {}
    p = path_for(code)
    stamp = _stamp(p)
    got = have.get(code)
    if got is not None and got[1] == stamp:
        return got[0]
    if got is not None and got[0] is not None:
        try:                            # it was rebuilt, or thrown away
            got[0].close()
        except sqlite3.Error:
            pass
    conn = None
    if stamp is not None:
        try:
            conn = sqlite3.connect("file:%s?mode=ro" % p, uri=True,
                                   check_same_thread=False)
            conn.row_factory = sqlite3.Row
            # which language this connection is, so a pronunciation can be
            # written the way that language writes one
            _CODE_OF[id(conn)] = L.code
            # and the stem its romanisation rules are filed under: a variety's
            # own dictionary (ar.egy) writes its sounds by ar.egy.ipa.json
            # read before ar.ipa.json (translit.ipa_rules)
            _KEY_OF[id(conn)] = L.key
            for _k in [k for k in _HAS_IPA if k[0] == id(conn)]:
                _HAS_IPA.pop(_k, None)
        except sqlite3.Error:
            conn = None
    have[code] = (conn, stamp)
    return conn


def about(code):
    """What the dictionary says about itself: the source, its licence, when
    it was built, how much is in it.  The readers print this under the
    entries, because an entry with no provenance is a rumour."""
    c = _conn(code)
    if c is None:
        return None
    try:
        out = {r["key"]: r["value"] for r in c.execute("SELECT key, value FROM meta")}
    except sqlite3.Error:
        return None
    out["lang"] = languages.get_or_default(code).code
    return out


# ------------------------------------------------- definitions, not translations
# THE LANGUAGE A DICTIONARY'S SENSES ARE WRITTEN IN.  Every dictionary
# getdict.py builds is kaikki's extract of the ENGLISH Wiktionary, which
# explains the words of every language in English.  For Persian or Italian
# that is a translation -- خانه is "house" -- and for English itself it is a
# definition: `house` is "A structure built or serving as an abode of human
# beings."  That is written in the language being learned, which a reader may
# not be ready to read, so the readers keep it behind a switch of its own
# (`definitions` in the server's answer) instead of printing it as the entry.
# A dictionary built from another edition would say so in its meta, as
# `senses_lang`.
SENSES_LANG = "en"
# how many senses `more_senses` adds to a hit past the MAX_SENSES it carries:
# a guard, since Wiktionary's verb `run` has sixty
MAX_MORE_SENSES = 40


def senses_language(code):
    """The language this dictionary's senses are written in, or None where
    there is no dictionary."""
    a = about(code)
    if a is None:
        return None
    return (a.get("senses_lang") or SENSES_LANG).strip().lower()


def defines(code):
    """Does this language's dictionary explain its words in that language --
    are its senses definitions rather than translations?"""
    said = senses_language(code)
    return bool(said) and (said.split("-")[0]
                           == languages.get_or_default(code).code.split("-")[0])


def more_senses(result):
    """Every sense the hits of look_up's `result` left out -> `result`.

    A hit carries the first MAX_SENSES of its ranked senses and `buried`, how
    many more there are.  To each hit with any buried this adds `more` and
    `more_marks`: the rest, ranked as the first were (rank_senses), up to
    MAX_MORE_SENSES, each mark the tags of the sense beside it.  `senses`
    itself is left alone -- the vocabulary line, the \\vb and the translation
    model's aligner all read it, and none of them should change because a
    reader asked to see the whole entry."""
    c = _conn((result or {}).get("lang") or "")
    if c is None:
        return result
    code = _code_of(c)
    tags = "sense_tags" if _has_col(c, "sense_tags") else "''"
    for w in result.get("words") or []:
        for h in w.get("hits") or []:
            if not h.get("buried") or h.get("entry") is None:
                continue
            row = c.execute("SELECT sense, %s AS sense_tags FROM entry WHERE id = ?"
                            % tags, (h["entry"],)).fetchone()
            if row is None:
                continue
            senses = [x for x in (row["sense"] or "").split("\n") if x.strip()]
            shown = set(h.get("senses") or [])
            rest = [r for r in rank_senses(senses, (row["sense_tags"] or "").split("\n"), code)
                    if r[0] not in shown][:MAX_MORE_SENSES]
            h["more"] = [r[0] for r in rest]
            h["more_marks"] = [r[1] for r in rest]
    return result


# ---------------------------------------------------------------- the rules
def rules(code):
    """The optional per-language lookup rules, `lib/lang/<code>.lookup.json`.

    Optional on purpose: a language with no file gets the surface form, the
    folded form and whatever the source's own form table knows, which for the
    European languages is nearly everything.  The file is where a language
    says the two things the data cannot:

        "fold":    "deva-iast" -- the dictionary is keyed in another script
                   than the page.  Where a source romanises its headwords
                   (Wiktionary does it for the classical Indic languages:
                   9129 Roman entries against 1473 in Devanagari, in the
                   extract this was measured on) and the edition prints
                   Devanagari, the word is transliterated before it is
                   looked for.  Deterministic, because that spelling is.
        "affixes": what to take off and what taking it off means.  These are
                   not new knowledge -- docs/lang/<code>.md already documents
                   every one of them for the annotator -- and the note is
                   shown to the reader, so a hit found by stripping `-hā` says
                   so rather than pretending the page said the lemma.
                   A rule is a `suffix` or a `prefix`, with the `note`; and
                   optionally `add`, put back at the end (a past stem given
                   its infinitive's ن); `front`, put back in front (Persian's
                   برمی‌گردم is `بر میگردم` in the table that lists it);
                   `after`, the endings the rest must have for the rule to
                   apply at all (an Italian enclitic comes off an infinitive's
                   -r or a gerund's -ndo, and never off the name Carla); and
                   `prefer`, notes that put an entry first when this rule is
                   the one that answered (after -mashita, the entry reached
                   through its `stem` row is the verb: 来ました is 来る).
                   `min_stem_length` and `pos` can restrict a short ending
                   to stems of a given length and part of speech. `terminal`
                   ends that route, so a copula cannot be peeled off and then
                   explained away through another, unrelated affix;
                   `surface_only` prevents earlier affix guesses as well;
                   `begins` restricts a spoken verb ending to known prefixes.

    And, where the language needs them, what the source's rows mean that
    the rows cannot say themselves:

        "own":      notes that make a row the word itself, as an empty note
                    does: Chinese `Simplified-Chinese`, since 帮忙 IS 幫忙.
        "spelled":  notes saying the text spells the entry another way; the
                    hit then carries `spelled`, the text's spelling, so a
                    Simplified book is not handed a Traditional \\dw.
        "regional": sense tags that mark a sense as another lect's, and
                    those that bring it back (Cantonese, unless Mandarin).
        "bare_stem": notes of a stem that is not a word by itself: a hit
                    reached only through one, where the word is also some
                    entry's own headword, goes last (در is `in`, not
                    دریدن's present stem).
        "also_peel": the entries a whole word may match that are only
                    spellings of two words (`pos`, or a note containing one
                    of `note_has`): French n'avait is a page, and a pointer
                    at ne; the affixes are then tried as well, so avoir is
                    reached too.
        "join_next": the words a text may write apart from the word they
                    belong to (`words`, compared without marks), and what
                    the two must be together to count (`pos`): Persian's
                    نمی and می before a verb, written with a plain space
                    where the joiner belongs (`نِمی سوزانَند`).  Such a word
                    is looked up JOINED to the next one, as one word; the
                    reader is shown both as written, and the next word is
                    looked up on its own only when the two together find
                    nothing of that part of speech (see `_joined`).
        "nominal_endings": ordered plural/degree, possessive and copula
                    suffixes. These expand into whole-suffix rules, restricted
                    to nominal dictionary entries, without increasing MAX_PEEL.
        "spoken":   the spoken pass (lib/spoken.py): a language whose pages
                    are written as it is spoken -- Persian's chat, subtitles
                    and dialogue -- and whose words are read back to the formal
                    word the dictionary has.  Its tables (a whole-word list
                    shipped beside this file), its writing-level rules and the
                    words it says its reasons in are all in this section; a
                    language without it is looked up as it always was.
    """
    L = code if isinstance(code, languages.Lang) else languages.get_or_default(code)
    code = L.key
    if code not in _RULES:
        p = os.path.join(LANG_DIR, "%s.lookup.json" % code)
        d = langfile.read(p)            # a fault in it costs that fault, and is said in the log
        d.setdefault("fold", "")
        d["affixes"] = langfile.rows(d, "affixes", p)
        d["affixes"] += _nominal_affixes(d.get("nominal_endings") or {})
        # A VARIETY'S RULES COME FIRST AND THE LANGUAGE'S AFTER THEM (ar.egy.lookup.json, then
        # ar.lookup.json): Egyptian takes its b- and its ma-...-sh off, and a standard prefix or ending
        # is still a standard one.  Whatever the variety's file does not say is the language's.
        if L.variety:
            base = rules(L.code)
            d["affixes"] = d["affixes"] + [a for a in base["affixes"] if a not in d["affixes"]]
            for k, v in base.items():
                d.setdefault(k, v)
            if not d.get("fold"):
                d["fold"] = base.get("fold") or ""
        _RULES[code] = d
    return _RULES[code]


def _nominal_affixes(groups):
    """Known nominal suffix sequences, never arbitrary extra peeling.

    Their order is number/degree, possession, copula. A contracted plural
    alone is deliberately excluded: a final -a is too weak a stem hint.
    Existing source forms and verb reconstruction are tried before these.
    """
    if not groups:
        return []
    inner = [("", (), "")]
    for family, pos in (("plural", ("noun",)), ("degree", ("adj",)),
                        ("reduced_plural", ("noun",))):
        inner.extend((suffix, pos, family) for suffix in groups.get(family, []))
    possessive = [""] + groups.get("possessive", [])
    copulas = [{"suffix": ""}] + groups.get("copula", [])
    out, seen = [], set()
    for (inside, pos, family), owner, copula in itertools.product(inner, possessive, copulas):
        ending = copula["suffix"]
        # Ordinary nominal morphology already has shallow rules. Only add
        # a copula or a reduced plural attached to a possessive/copula.
        if not ending and family != "reduced_plural":
            continue
        if family == "reduced_plural" and not owner and not ending:
            continue
        suffix = inside + owner + ending
        after = copula.get("after") or []
        if after and (inside or owner) and not (inside + owner).endswith(tuple(after)):
            continue
        allowed = pos or (("noun", "adj", "pron", "num") if owner else
                          ("noun", "adj", "pron", "num", "adv"))
        key = suffix, allowed, tuple(after) if not (inside or owner) else ()
        if key in seen:
            continue
        seen.add(key)
        notes = []
        if ending:
            notes.append("the copula ending %s taken off" % ending)
        if owner:
            notes.append("the possessive ending %s taken off" % owner)
        if inside:
            notes.append("the %s ending %s taken off" % (family.replace("_", " "), inside))
        rule = {"suffix": suffix, "min_stem_length": 2, "pos": list(allowed),
                "surface_only": True, "terminal": True, "note": ", then ".join(notes)}
        if key[2]:
            rule["after"] = list(key[2])
        out.append(rule)
    return sorted(out, key=lambda rule: -len(rule["suffix"]))


# ------------------------------------------------------------ normalisation
_ZW = "‌‍"                       # ZWNJ, ZWJ


def _keeps(ch):
    """Is this a character a word is made of?

    Letters, the marks that sit on them and figures -- by Unicode's own
    categories, not by a list per language.  A list would have been wrong
    twice over: the danda `।` and the double danda `॥` are Devanagari
    punctuation and sit INSIDE the block a Devanagari language's `chars`
    names, so "is it in the script" cannot answer this; and every language
    would have needed its own row (`،` `؛` `؟` for Arabic, `。` `、`
    for Japanese) for a question none of them answer differently.
    """
    return unicodedata.category(ch)[0] in "LMN"


def _bare(word, L):
    """A word with what surrounds it taken off: quotation marks, the danda,
    a comma, the parentheses a chunk's text carries because the text is
    reproduced verbatim and punctuation is part of it.

    Only at the ends: an apostrophe inside a word is part of it (`so'haṃ`,
    `l'ascia`), and so is a hyphen, and so is the ZWNJ that decides a
    Devanagari conjunct.
    """
    while word and not _keeps(word[0]):
        word = word[1:]
    while word and not _keeps(word[-1]):
        word = word[:-1]
    return word


def _fold(word, L):
    """The form to look for when the surface form is not in the book.

    Case goes (a sentence starts with a capital and a dictionary does not),
    the language's own marks go (the harakat: a vowelled reading edition
    writes them and a dictionary headword does not), and the zero-width
    joiners go (`می‌کنم` and `میکنم` are one word written two ways).

    TURKISH HAS TWO I'S, and a capital of each: İ is i and I is ı.
    casefold() knows one, so `İstiyorum.` became `i̇stiyorum` (with a
    combining dot no dictionary row carries) and found nothing at all, and
    `Islanmak` became `islanmak`, a word that is not Turkish.  Every verb
    that opens a sentence with either letter was unreachable.
    """
    w = word
    if L._strip_re is not None:
        w = L._strip_re.sub("", w)
    for z in _ZW:
        w = w.replace(z, "")
    if L.code == "tr":
        w = w.replace("İ", "i").replace("I", "ı")
    return w.casefold()


def _unmarked(word, L):
    """A word with the language's marks and the zero-width joiners taken
    out and its case left alone: the same word, written with or without
    what `_fold` says a dictionary may leave off -- but a capital is not
    that, since Given is a name and given is not."""
    w = word
    if L._strip_re is not None:
        w = L._strip_re.sub("", w)
    for z in _ZW:
        w = w.replace(z, "")
    return w


def _folded_variants(word, L, fold):
    """Every spelling worth trying for one surface word, in order, each with
    the plain-English reason it is being tried."""
    out = [(word, "as written", "surface")]
    f = _fold(word, L)
    if f and f != word:
        out.append((f, "without the marks and the case", "surface"))
    if L.script == "devanagari":
        # THE NUQTA, BOTH WAYS: a text writes फैशन, शौकीन, नकदी where the dictionary has फ़ैशन, शौक़ीन, नक़दी only,
        # and the other way round; a hyphenated word is tried joined (जान-बूझकर: जानबूझकर)
        for w, _why, _k in list(out):
            if NUQTA in w:
                out.append((w.replace(NUQTA, ""), "without the nuqta", "surface"))
            else:
                for v in _nuqta_spellings(L).get(w, ()):
                    out.append((v, "with the nuqta the dictionary writes", "surface"))
            if "-" in w.strip("-"):
                out.append((w.replace("-", ""), "the hyphen taken out", "surface"))
            if "\u0945\u0902" in w:   # (a candra and an anusvara typed for the candrabindu: लगूॅंगा, लगूँगा)
                out.append((w.replace("\u0945\u0902", "\u0901"), "with the candrabindu", "surface"))
    if _has_seats(L):
        for w, _why, _k in list(out):
            for v, why in hamza_seats(w, word):
                out.append((v, why, "surface"))
    if fold == "deva-iast":
        for w, _why, _k in list(out):
            r = translit.deva_to_iast(w)
            if r and r != w:
                out.append((r, "transliterated, as the dictionary is keyed", "surface"))
    seen, uniq = set(), []
    for w, why, k in out:
        if w and w not in seen:
            seen.add(w)
            uniq.append((w, why, k))
    return uniq


NUQTA = "\u093c"
_NUQTA = {}


def _nuqta_spellings(L):
    """{a spelling without its nuqta: the dictionary's spellings with it} for the language's dictionary, made once
    (Hindi: 72,623 form rows and 2,792 headwords carry one), and again when the file changes (fetched again from
    Settings while the server runs: its path and stamp are kept beside the table)."""
    path = path_for(L.code)
    seen = (path, _stamp(path))         # a dictionary fetched again while the server runs is read again
    have = _NUQTA.get(L.key)
    got = have[1] if have and have[0] == seen else None
    if got is None:
        got = collections.defaultdict(list)
        c = _conn(L.code)
        if c is not None:
            for (w,) in c.execute("SELECT form FROM form WHERE instr(form, ?) > 0 UNION "
                                  "SELECT headword FROM entry WHERE instr(headword, ?) > 0", (NUQTA, NUQTA)):
                k = w.replace(NUQTA, "")
                if w not in got[k]:
                    got[k].append(w)
        got = dict(got)
        _NUQTA[L.key] = (seen, got)
    return got


def _nuqtaless(hit):
    """A hit whose every sense is "nuqtaless form of X" (Hindi Wiktionary's pointer at the spelling with a nuqta)."""
    ss = hit.get("senses") or ()
    return bool(ss) and all(str(x).startswith("nuqtaless form of") for x in ss)


def _peel(form, rule):
    """One affix off this form, or None if the rule does not apply.

    One character of stem is enough, and it has to be: `住んで` is 住 + んで,
    and a Japanese verb stem is very often the single kanji.  Demanding two
    (which suited Persian, where a one-letter stem is nothing) left
    every -mu verb's te-form uncut, and `んで` was then matched against `ぬ`.
    Generating a nonsense stem costs nothing anyway: it still has to be in
    the dictionary before anybody is told about it.
    """
    suf, pre = rule.get("suffix") or "", rule.get("prefix") or ""
    add, front = rule.get("add") or "", rule.get("front") or ""
    after = rule.get("after") or ()
    if rule.get("begins") and not form.startswith(tuple(rule["begins"])):
        return None
    if suf and form.endswith(suf) and len(form) > len(suf):
        rest = _trim(form[:-len(suf)])
        if _letters(rest) < rule.get("min_stem_length", 1):
            return None
        if after and not rest.endswith(tuple(after)):
            return None
        return _trim(front + rest + add)
    if pre and form.startswith(pre) and len(form) > len(pre):
        rest = _trim(form[len(pre):])
        if _letters(rest) < rule.get("min_stem_length", 1):
            return None
        if not rest or (after and not rest.endswith(tuple(after))):
            return None
        return _trim(front + rest + add)
    return None


_BY_EDGE = {}


def _may_peel(form, affixes):
    """The rules of `affixes` whose ending or beginning `form` has, in their own order: the only ones _peel can take off
    it.  Turkish has six thousand, and asking each of them was most of the time a word took to look up (13 ms; a practice
    pack asks for every word of its sentences)."""
    got = _BY_EDGE.get(id(affixes))
    if got is None or got[0] is not affixes or got[1] != len(affixes):
        ends, starts = {}, {}
        for i, rule in enumerate(affixes):
            if rule.get("suffix"):
                ends.setdefault(rule["suffix"], []).append(i)
            if rule.get("prefix"):
                starts.setdefault(rule["prefix"], []).append(i)
        if len(_BY_EDGE) > 64:
            _BY_EDGE.clear()
        got = _BY_EDGE[id(affixes)] = (affixes, len(affixes), ends, starts,
                                       sorted({len(x) for x in ends}), sorted({len(x) for x in starts}))
    _rules, _n, ends, starts, e_lens, s_lens = got
    at = {i for n in e_lens if n < len(form) for i in ends.get(form[-n:], ())}
    at.update(i for n in s_lens if n < len(form) for i in starts.get(form[:n], ()))
    return [affixes[i] for i in sorted(at)]


_MOST_OFF = {}


def _most_off(affixes, steps):
    """{an ending: the most of a word's own letters that the routes beginning with it take off in `steps` steps}, or None
    where a rule touches the word's beginning, and for a long list (each rule is held against every other; Turkish, which is
    written with spaces, has six thousand): what is before those letters is left as it was in every form they try
    (_greedy).  An ending taken off after another counts only what it takes beyond the letters the first one put on."""
    got = _MOST_OFF.get(id(affixes))
    if got is None or got[0] is not affixes or got[1:3] != (len(affixes), steps):
        def after(put, left):
            most = 0
            for r in affixes if left else ():
                off, add = r.get("suffix") or "", r.get("add") or ""
                if off and (off.endswith(put) or put.endswith(off)):
                    beyond = max(0, len(off) - len(put))
                    most = max(most, beyond + after(put[:max(0, len(put) - len(off))] + add, left - 1))
            return most
        out = None if len(affixes) > 200 or any(r.get("prefix") or r.get("front") for r in affixes) else {}
        for r in affixes if out is not None and steps else ():
            off = r.get("suffix") or ""
            out[off] = max(out.get(off, 0), len(off) + after(r.get("add") or "", steps - 1))
        if len(_MOST_OFF) > 64:
            _MOST_OFF.clear()
        got = _MOST_OFF[id(affixes)] = (affixes, len(affixes), steps, out)
    return got[3]


def _letters(stem):
    """How long a stem is for a rule's `min_stem_length`: as the TEXT wrote it.  The nuqta the dictionary's spelling
    adds (_folded_variants: जातें tried as ज़ातें) is not counted, so ज़ात keeps the three letters of जात and is no
    four-letter plural (core's report, 12-25); every other character counts as before."""
    return len(stem) - stem.count(NUQTA)


def _trim(form):
    """A zero-width joiner left at an edge is not part of the word.

    Persian writes its prefixes with one -- `نمی‌بینم` is نمی + ZWNJ + بینم --
    so taking the prefix off leaves the joiner leading the stem, and nothing
    is keyed under that.  It cost the right answer by a hair: نمی‌بینمش found
    دیدن through `می‌بینم`, having dropped the negation, instead of through
    `بینم` with the negation named.
    """
    return form.strip(_ZW)


def _took(path, why):
    """How a form was reached, in the words the reader is shown.

    One affix reads as it always did (`the plural -hā taken off`); several
    read in the order they came off, which is the order that explains the
    word.  The folding, if any, is named once at the end rather than after
    every step.
    """
    # each step named, including one whose rule carries no note: dropping the
    # unnamed ones showed a two-strip route to the reader as a one-strip one,
    # which is a route description that is quietly false
    said = ", then ".join(p or "an ending taken off" for p in path) \
        or "an ending taken off"
    return said if why == "as written" else "%s (%s)" % (said, why)


def _peels(L):
    """How many affixes a route of this language may take off."""
    return min(3, int(rules(L).get("max_peel") or MAX_PEEL))


Route = collections.namedtuple("Route", "form how kind rule base")


def _routes(word, L, depths=None):
    """Every (form, how it was reached, what kind of route) to try for one
    word of the text, SHALLOWEST FIRST.

    The word itself and its folded spellings, then those with one affix off,
    then those with two, out to MAX_PEEL.  Shallowest first is the order of
    confidence and it is what keeps this safe: a word that IS in the
    dictionary is found as itself and never explained away as somebody
    else's stem.

    WHY IT PEELS MORE THAN ONCE.  It took exactly one affix off, and Persian
    stacks them: نمی‌بینمش is ne- + mi- + بین + -am + -aš, and a reader was
    told nothing was found -- the prefix came off, or the enclitic did, never
    both.  Wiktionary's own conjugation tables are good enough that one strip
    usually lands (می‌سازم is listed as a form of ساختن), so what needs two is
    exactly the interesting case: a form Wiktionary does not list, carrying
    an ending it does.

    The affixes are applied to the FOLDED spellings and not only to the raw
    word, because an affix rule is written in the script the DICTIONARY is
    keyed in, not the one the page is printed in.  Where a dictionary is
    romanised and the pages are Devanagari the endings are Roman (`-ssa`,
    `-aṃ`) while the word is not, so applying them to the surface form
    matched nothing at all: `बुद्धं` tried itself, then `buddhaṃ`, and
    stopped one step short of `buddha`.

    Nothing is visited twice, so a rule taking a form back where it came from
    cannot loop, and the total is capped -- a rule set written badly should
    cost a slow answer, not a hung server.

    Each route is a Route: the form, how it was reached in words, `kind`
    ("surface" or "affix"), the last `rule` taken off (None for a spelling),
    and `base`, the spelling it started from ("as written", or the folding
    that made it).

    `depths`, a list where one is given, is filled beside the routes with how
    many affixes each took off (0 for a spelling).  The practice pack
    (lib/wordpack.py `_Builder.peel`) weighs every answer of the shallowest
    depth that finds anything against the others, and the note cannot tell
    it the depth: a whole nominal ending is one rule whose note names three.
    """
    fold = rules(L).get("fold") or ""
    base = _folded_variants(word, L, fold)
    affixes = rules(L).get("affixes") or []
    out = [Route(f, w, k, None, w) for f, w, k in base]
    if depths is not None:
        depths[:] = [0] * len(out)
    seen = {f for f, _w, _k in base}
    # each frontier entry carries how it got here: the folding that produced
    # its spelling, and the affixes taken off since, in order
    frontier = [(f, w, [], 0, None) for f, w, _k in base]
    # a variety's rules may ask for one step more (ar.mor: ما + ك… + ش), never more than three
    for _step in range(_peels(L)):
        if not affixes or len(out) >= MAX_ROUTES:
            break
        nxt = []
        for form, why, path, prefixed, slot in frontier:
            for rule in _may_peel(form, affixes):
                if rule.get("surface_only") and path:
                    continue
                # FROM THE OUTSIDE IN.  A rule may carry a "slot", its place counted from the word's end
                # (lib/lang/<code>.lookup.json: Turkish's copula 1, case 2, possessive 3, plural 4, the verb 5);
                # after one, a route takes only rules of a higher slot.  Unordered, takuya came apart as -ya and
                # then -u, a case inside a case, and the stem «tak» is a word.  A rule with no slot is taken in
                # any order, as before.
                if slot is not None and rule.get("slot") is not None and rule["slot"] <= slot:
                    continue
                # ONE PREFIX PER WORD.  A word has one prefix slot in every
                # language here -- Persian's نمی is already ne+mi as a single
                # rule -- so a second one is always the search eating the
                # word.  Unguarded it read بنده (a servant) as ده (a
                # village), بندر (a port) as در (a door) and بنزین as زین (a
                # saddle): twenty-one such answers dictionary-wide, and not
                # one correct answer lost by refusing them.
                if rule.get("prefix") and prefixed:
                    continue
                stem = _peel(form, rule)
                if stem is None or stem in seen:
                    continue
                seen.add(stem)
                took = path + [rule.get("note") or ""]
                if not rule.get("terminal"):
                    nxt.append((stem, why, took,
                                prefixed + (1 if rule.get("prefix") else 0),
                                rule["slot"] if rule.get("slot") is not None else slot))
                # `affix` marks a route the LANGUAGE accounts for -- an
                # ending it knows how to take off -- as against one that
                # merely found the string.  _resolve uses the difference, and
                # it is the difference between a cut somebody can defend and
                # a coincidence.
                out.append(Route(stem, _took(took, why), "affix", rule, why))
                if depths is not None:
                    depths.append(len(took))
                if len(out) >= MAX_ROUTES:
                    break
            if len(out) >= MAX_ROUTES:
                break
        if not nxt:
            break
        frontier = nxt
    return out


# ------------------------------------------------------------------ looking
# ---------------------------------------------------------------- ranking
# WHAT A DICTIONARY CANNOT DO IS CHOOSE, and what it can do is stop putting
# the wrong answer first.  شیر is lion, faucet, tiger and milk; کشیدن is to
# pull, to smoke, to draw and to suffer.  The panel used to print them in
# whatever order the source held them, which is neither frequency nor
# relevance -- it is the order somebody wrote the Wiktionary page in.
#
# There is no judgement in what follows and no model: only two facts the
# source already records and the toolbox was throwing away.  A sense the
# source marks `obsolete` is not what a reader of a living text is looking
# at, and a sense marked `figurative` is not the first place to look either.
# Everything unmarked keeps the source's own order, which for an unmarked
# sense is the best signal there is.

# Tags that say "this is not current usage".  A reader meeting a word in a
# book printed this century is almost never meeting these.
_STALE = frozenset((
    "obsolete", "archaic", "historical", "dated", "rare", "uncommon",
    "nonstandard", "proscribed", "misspelling", "informal-spelling",
    "pronunciation-spelling", "eye-dialect", "neologism",
))
# Tags that say "this is current, but it is not the plain reading".  A
# figurative or regional sense is a real answer and a later one.
#
# WHAT IS DELIBERATELY NOT HERE.  `literary` and `poetic` are not demoted,
# because this toolbox is pointed at literature: یار is tagged `literary` for
# "friend, lover" and that is exactly the sense a page of Hafez wants, while
# the untagged "a player in a team" is the one that would have been promoted
# over it.  `colloquial` is not demoted either -- a novel's dialogue is
# colloquial.  Nor are `Iran`, `Dari` or any other of Wiktionary's REGION
# tags, which say where a word is said and not whether it is the ordinary
# reading; Persian carries `Iran` on 620 senses and it is the register these
# editions are written in.
_MARKED = frozenset((
    "figurative", "figuratively", "broadly", "specifically",
    "dialectal", "regional", "slang", "vulgar", "humorous",
    "euphemistic", "childish", "ironic",
))


def _sense_rank(tags):
    """0 for a plain sense, 1 for a marked one, 2 for a stale one.

    Stable: everything inside a tier keeps the source's order, so a word
    whose senses carry no tags at all comes back exactly as before.

    A TAG WITH A COLON IS NOT A REGISTER and is not read here.  `obj:` keeps
    the object a sense governs with the template's own words in it -- folgen
    has `obj:dat<something; e.g. a book; film plot; etc.>` -- and split into
    words, a qualifier that happened to say `figurative` or `rare` would have
    demoted a plain sense for what its OBJECT is like.
    """
    have = set()
    for t in (tags or "").split(","):
        if ":" not in t:
            have.update(w.strip().lower() for w in t.split())
    if have & _STALE:
        return 2
    if have & _MARKED:
        return 1
    return 0


def rank_senses(senses, tags, code=""):
    """(sense, tag string, tier) per sense, plainest first.

    `senses` and `tags` are the two columns as stored, already split into
    lines and aligned -- line n of one describes line n of the other.  A
    dictionary built before the tags column existed passes tags as empty and
    gets its senses back untouched, in the order it always gave them.

    ANOTHER LECT'S SENSE IS A REGIONAL ONE, where the language says which
    tags name another lect (`regional` in lib/lang/<code>.lookup.json, and
    only when `code` is given).  Wiktionary's Chinese is one entry for every
    variety written in characters, and Cantonese carries none of the tags
    above: 生日 "to have one's birthday" is `Cantonese,informal`, and printed
    as plain Mandarin beside "birthday".  Such a sense is tier 1, with
    `dialectal` and `regional` -- unless it is also tagged as said in the
    lect the editions are written in.
    """
    lect = _lects(code) if code else None
    rows = []
    for i, sense in enumerate(senses):
        t = tags[i] if i < len(tags) else ""
        tier = _sense_rank(t)
        if lect is not None and tier == 0 and _other_lect(t, lect):
            tier = 1
        rows.append((sense, t, tier))
    rows.sort(key=lambda r: r[2])            # stable: ties keep source order
    return rows


def _lects(code):
    """The language's `regional` rule, as (tags, suffixes, unless tags,
    unless suffixes), or None where it has none."""
    R = rules(code).get("regional") or {}
    if not R:
        return None
    return (frozenset(R.get("tags") or ()), tuple(R.get("suffixes") or ()),
            frozenset(R.get("unless") or ()), tuple(R.get("unless_suffixes") or ()))


def _other_lect(tags, lect):
    """Does this tag line say the sense is only another lect's?"""
    have = {t.strip() for t in (tags or "").split(",") if t.strip()}
    names, ends, keep, keep_ends = lect
    if any(t in keep or (keep_ends and t.endswith(keep_ends)) for t in have):
        return False
    return any(t in names or (ends and t.endswith(ends)) for t in have)


_FREQ = {}


def _freq_ranks(code):
    """{word: rank} from the language's frequency list (corpus/<key>.freq.txt, lib/getfreq.py), {} where none is
    installed; read once per file and change."""
    try:
        import getfreq
        path = getfreq.path_for(code)
        st = os.stat(path)
    except (OSError, ImportError):
        return {}
    k = (path, st.st_mtime, st.st_size)
    if k not in _FREQ:
        ranks = {}
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f):
                w = line.strip().split(" ")[0] if line.strip() else ""
                if w and w not in ranks:
                    ranks[w] = n
        _FREQ.clear()
        _FREQ[k] = ranks
    return _FREQ[k]


def _zh_twin_of(code):
    """Chinese's list is simplified: a traditional headword is ranked by its simplified twin (lib/words.py)."""
    if languages.get_or_default(code).code != "zh":
        return None
    try:
        import words
        return lambda h: words.zh_twin(h)
    except Exception:
        return None


# RULE_ZH_TWINS (a0.8.11): a simplified spelling leads to every traditional headword it writes, also where the
# dictionary's own rows do not say so.  Wiktionary points 后 at 後 only from a page with nothing else to say, and 后 has
# one ("queen"), so 203 common characters (里 后 种 听 远 万 机 ...) showed a rare word and never the one the text means,
# and as many more (仅, 业, 园) led to another word or to nothing.  Off: the rows alone, as before.
RULE_ZH_TWINS = True
TWIN_TRIES = 64                          # the most traditional spellings one word is tried in


def _twin_first(code):
    """The characters, and the words, whose traditional word comes before their own page (`twin_first` and
    `twin_first_words`, lib/lang/<code>.lookup.json), or None for a language that is written in one script."""
    r = rules(code) if RULE_ZH_TWINS else {}
    return _twin_set(r["twin_first"], tuple(r.get("twin_first_words") or ())) if r.get("twin_first") else None


@functools.lru_cache(maxsize=4)
def _twin_set(chars, whole):
    return frozenset(chars) | frozenset(whole)


@functools.lru_cache(maxsize=65536)
def _twin_spellings(form):
    """The traditional spellings a simplified word may have (后 -> 後; 干 -> 乾 幹), itself left out.  In a word that
    already writes a traditional character only what no traditional text writes is turned (時间 is 時間; 這只 is not
    這隻, in 這只不過)."""
    import words
    back = words.zh_back_chars()
    mixed = any(words.zh_twin(ch) != ch for ch in form)
    turn = [back.get(ch, ()) if not mixed or words.zh_simple_only(ch) else () for ch in form]
    if not any(turn):
        return ()
    out = [""]
    for ch, others in zip(form, turn):
        out = [o + x for o in out for x in (ch,) + others][:TWIN_TRIES]
    return tuple(o for o in out if o != form)


def twin_entries(c, form):
    """{entry id: headword} of the traditional headwords `form` is the simplified spelling of ({} elsewhere)."""
    if c is None or not form or _twin_first(_code_of(c)) is None:
        return {}
    tries = _twin_spellings(form)
    if not tries:
        return {}
    return {r[0]: r[1] for r in c.execute("SELECT id, headword FROM entry WHERE headword IN (%s) ORDER BY id"
                                          % ",".join("?" * len(tries)), tries)}


@functools.lru_cache(maxsize=16384)
def _twin_char(ch):
    """(the spellings of a character where the word it is in writes no traditional one, and where it does, whether it is
    itself a traditional one): what _twin_spellings asks of each."""
    import words
    both = (ch,) + tuple(words.zh_back_chars().get(ch, ()))
    return both, both if words.zh_simple_only(ch) else (ch,), words.zh_twin(ch) != ch


def _twin_lengths(c, run):
    """The lengths of the pieces at the start of `run` that are the simplified spelling of a headword: twin_entries asked
    once for all of them, each piece's spellings made from those of the piece before it (_twin_spellings)."""
    tries, simple, some, mixed = [], [""], [""], False
    for j, ch in enumerate(run, 1):
        every, only, trad = _twin_char(ch)
        mixed = mixed or trad
        simple = [] if mixed else [o + x for o in simple for x in every][:TWIN_TRIES]
        some = [o + x for o in some for x in only][:TWIN_TRIES]
        tries += [o for o in (some if mixed else simple) if o != run[:j]]
    return {len(h) for (h,) in c.execute("SELECT headword FROM entry WHERE headword IN (%s)"
                                         % ",".join("?" * len(tries)), tries)} if tries else ()


def traditional(code, word):
    """(the traditional spellings `word` may be the simplified one of, do they come before its own page?): ((), False)
    for a word written so already and for every language of one script.  The Dictionary asks each of its dictionaries."""
    first = _twin_first(languages.get_or_default(code))
    return (_twin_spellings(word), word in first) if first is not None and word else ((), False)


def page_sounds(code, word):
    """The romanisations of the pages `word` has as a headword, in the order the look-up shows them: the dictionary's,
    and for a simplified character its traditional word's where that one comes first (听: 聽 tīng, then yǐn)."""
    c = _conn(code)
    if c is None:
        return []
    own = [r[0] for r in c.execute("SELECT translit FROM entry WHERE headword = ? ORDER BY id", (word,)) if r[0]]
    twins = twin_entries(c, word)
    if not twins:
        return own
    sound = {r[0]: r[1] for r in c.execute("SELECT id, translit FROM entry WHERE id IN (%s)"
                                           % ",".join("?" * len(twins)), list(twins))}
    full = [sound[h["entry"]] for h in headwords(code, word) if sound.get(h["entry"])]
    return full + own if word in (_twin_first(_code_of(c)) or ()) or not own else own + full


def _each_head_once(ids, head, most):
    """`ids` cut to `most`, every headword keeping its first entry while there is room: 台's four pages do not push 臺
    off the answer, nor 臺's the other way."""
    firsts = []
    for i in ids:
        if head(i) not in [head(x) for x in firsts]:
            firsts.append(i)
    keep = firsts[:most]
    keep += [i for i in ids if i not in keep][:most - len(keep)]
    return [i for i in ids if i in keep]


def _own_script_first(code, words_, text):
    """A text in traditional characters means the character it writes: there 后 is the queen, and 後 is written 後.  The
    hits of such a word are put back with its own page first, the others after."""
    first = _twin_first(code)
    if not first:
        return
    some = [w for w in words_ or () if (w.get("word") or "") in first and len(w.get("hits") or ()) > 1]
    if some:
        import words
        if words.zh_traditional(text):
            for w in some:
                w["hits"].sort(key=lambda h: h.get("headword") != w["word"])


def _hits_for(c, form, prefer=(), geminate=False):
    """Every entry that names this form, best first, once each.

    A page that IS the headword sorts above a page that merely mentions it,
    and the note on a form row ("genitive singular") comes back with it so a
    reader is told what the ending was doing.

    ONE ROW PER ENTRY.  A word reaches its lemma by several paths at once --
    `me` is the accusative, instrumental, dative AND ablative of `ahaṃ`, and
    each is a form row -- and printing the same entry four times with four
    labels is a wall of repetition around one meaning.  The paths are
    gathered into the one note instead, which is also the more useful
    answer: *accusative, instrumental, dative or ablative singular* is what
    the reader actually faces.

    THE ENTRIES ARE CHOSEN FIRST AND THEIR ROWS READ AFTER.  The cap used to
    be on rows -- 32 of them, then the first four entries among those -- and
    that was safe only while an entry had one row per spelling.  It has
    several now (lib/getdict.py keeps `walked` as the past AND the past
    participle, German `fahren` as infinitive, first and third plural, and
    more), so one busy entry could eat the budget and push a second lemma
    off the answer.  Four entries, then every row of each for this form, in
    the source's order -- which is also the order the notes are read out in.

    Each hit names its `entry` -- the id, which is how anything after this
    reads that entry's table, and the only thing that tells homographs apart
    (Persian has two رفتن: raftan to go, roftan to sweep) -- and its
    `head_sound`: how the LEMMA is said.  `translit` is how the word IN THE
    CHUNK is said, and the two differ exactly when it matters: می‌سازم has
    translit mi-sāzam and head_sound sāxtan, and the sidebar that paired the
    headword with the first wrote `\\dw{ساختن}{mi-sāzam}`.

    A LETTER OF THE ALPHABET GOES LAST, in a language written with spaces.
    Spanish `y` is the conjunction and also the letter's own page (pos
    `character`), which Wiktionary lists first; so is `a`, and Italian `i`,
    `e` and `o`.  A word in running text is almost never the name of a
    letter.  In Chinese and Japanese `character` is the entry for the
    written word itself -- 吃 is pos character -- and nothing moves.

    THE REST OF THE ORDER IS _tier_of's, and every rung of it was a verb
    lost off the end of four: a name reached through its lower case after
    the words (given/Given, not give), a compound reached through one of its
    words after every single word (هستند/بلد بودن, not بودن), a bare stem
    that is another word's headword last (در/دریدن), an entry reached only as
    an auxiliary not at all (haben/raven).  `prefer` is the answering rule's
    (lib/lang/<code>.lookup.json): the rows that put an entry first when
    that rule found the form -- 来 after -mashita is 来る's `stem`.  Where
    the word is four entries and none a verb, the verb it is a form of takes
    the fourth place (`left`: leave).  A hit carries `spelled`, the text's
    spelling, where the language says the row it came through is another
    spelling of the entry (帮忙 for 幫忙).
    """
    # THREE SMALL QUESTIONS AND NOT ONE BIG ONE, because of German `haben`:
    # it is the auxiliary row of 9 249 verbs, and asked as one join the
    # answer took 18 ms where the old row-capped query took 8.6.  Asked as
    # three -- which entries (grouped on the index, no join), what they are
    # (a few dozen rows of `entry`, by key), then their rows for this form --
    # it is 14 ms on the German file built before form_entry_ix and 2.3 on
    # one built with it (40 000 pages of the extract); every other word is
    # well under a millisecond either way.
    code = _code_of(c)
    R = rules(code)
    L = languages.get_or_default(code)

    def among(notes):
        # "is the row's note one of these", with the notes as parameters
        notes = [n for n in (notes or ()) if n]
        if not notes:
            return "0", []
        return "note IN (%s)" % ",".join("?" * len(notes)), notes
    own_q, own_a = among(R.get("own"))
    pref_q, pref_a = among(prefer)
    stem_q, stem_a = among(R.get("bare_stem"))
    # AN AUXILIARY IS NOT A FORM OF THE VERB IT HELPS.  getdict keeps the
    # conjugation table's multiword rows, and the auxiliary's own cell with
    # them, so `haben` is a form of 9 243 German verbs and `sein` of 1 429,
    # Italian `avére` of 9 798, French `ayant` of 249 and `avoir` of 21
    # (passer, partir: the verbs that take either).  Reached only through
    # such a row -- `auxiliary`, with or without a register after it
    # (wandern's `auxiliary rare`), or a `multiword-construction` -- an entry
    # is not an answer: `Wir haben Zeit` listed raven and listen.  An entry
    # the word is, or reaches through any other row, stays: haben is haben.
    cand = c.execute(
        "SELECT entry_id, max(note = '') AS bare, max(note != '') AS noted, "
        "max(%s) AS named, max(%s) AS pref, min(%s) AS stem "
        "FROM form WHERE form = ? GROUP BY entry_id "
        "HAVING min(instr(note, 'multiword-construction') > 0 OR "
        "(instr(note, 'auxiliary') > 0 AND instr(note, ',') = 0)) = 0 "
        "ORDER BY pref DESC, max(note = '' OR %s) DESC, entry_id LIMIT ?"
        % (own_q, pref_q, stem_q, own_q),
        own_a + pref_a + stem_a + [form] + own_a + [MAX_HITS * 16]).fetchall()
    twins = twin_entries(c, form)
    if not cand and not twins:
        return []
    got = {r[0]: r for r in cand}
    linked = set(got)
    for i in twins:                        # the word itself in its other script, whatever its row says (or has none)
        got[i] = {"bare": 1, "noted": 0, "named": 1, "stem": 0, "pref": got[i]["pref"] if i in got else 0}
    ents = {r["id"]: r for r in c.execute(
        "SELECT id, headword, pos, translit FROM entry WHERE id IN (%s)"
        % ",".join("?" * len(got)), list(got))}
    ids = [i for i in got if i in ents]
    # A WRITTEN SHADDA SAYS A DOUBLED CONSONANT (سرّ: sirr «secret», never sar «head»): of the entries spelt the
    # same, the ones whose sound doubles a letter first
    single = {i for i in ids if not re.search(r"([^\W\d_aeiouāâēīōū])\1", ents[i]["translit"] or "")} \
        if geminate else set()
    # which of them the word IS: its own row names it, and it is spelt so,
    # joiners and marks aside (آنها is آن‌ها, and بزرگتر بزرگ‌تر) but not
    # the capital (given is not Given) -- or the language says the row it
    # came through is the word itself (帮忙 is 幫忙's `Simplified-Chinese`)
    plain = _unmarked(form, L)
    words = {i for i in ids
             if got[i]["named"] or (got[i]["bare"] and _unmarked(
                 ents[i]["headword"] or "", L) == plain)}
    folded = _folded_only(c, form, ids, words)
    tiers = {i: _tier_of(form, got[i], ents[i], i in words, bool(words - {i}),
                         i in folded, L)
             for i in ids}
    # inside a tier, an entry spelt as the word before one that is the word
    # in another spelling: 周末 is its own entry, and 週末's Simplified one
    # A SPELLING OF SEVERAL PAGES (发: 發 and 髮, through the language's `spelled` rows): the commoner page first, by
    # the language's frequency list where one is installed, then by how much its own page says (發 has a page of
    # senses, 髮 one: a simplified list cannot tell the two, which are both 发 in it), the entry id last
    spelt_rows = [n for n in (R.get("spelled") or ()) if n]
    other = {}
    if spelt_rows and len(ids) > 1:
        other = {r[0] for r in c.execute(
            "SELECT DISTINCT entry_id FROM form WHERE form = ? AND note IN (%s)" % ",".join("?" * len(spelt_rows)),
            [form] + spelt_rows)} & {i for i in ids if (ents[i]["headword"] or "") != form} | set(twins)
    if len(other) > 1:
        freq = _freq_ranks(code)
        twin = _zh_twin_of(code)
        size = {r[0]: len((r[1] or "").split("\n")) for r in c.execute(
            "SELECT id, sense FROM entry WHERE id IN (%s)" % ",".join("?" * len(other)), list(other))}

        def common(i):
            h = ents[i]["headword"] or ""
            r = min(freq.get(h, 10 ** 9), freq.get(twin(h), 10 ** 9) if twin else 10 ** 9)
            if i in twins:       # a traditional word's pages together, the one its rows name first (鹽 yán, not yàn)
                return (r, False, -sum(size.get(j, 0) for j in other if (ents[j]["headword"] or "") == h),
                        i not in linked, -size.get(i, 0))
            return (r, bool(twins), -size.get(i, 0))
        order = {i: common(i) for i in other}
    else:
        order = {}
    lead = bool(twins) and form in (_twin_first(code) or ())       # 后: 後 "after" before 后 "queen" (twin_first)
    ranked = sorted(ids, key=lambda i: (tiers[i], i in single, (i not in twins) if lead else
                                        ents[i]["headword"] != form, order.get(i, (0, 0)), i))
    chosen = _each_head_once(ranked, lambda i: ents[i]["headword"], MAX_HITS) if twins else ranked[:MAX_HITS]
    # ONE PLACE FOR THE VERB IT IS A FORM OF, in a language with spaces, when
    # the word is itself four entries and none of them a verb: `left` is two
    # adjectives, an adverb and a noun, and leave, whose past it is, was the
    # fifth; Persian کند is an adjective and three nouns, and کردن (he does)
    # was the fifth -- 37 times in 1 500 Tatoeba sentences.  Only through a
    # row that is an inflection in the plain register -- not a spelling of
    # it, not an archaic form (Italian sì is an archaic `is`), and not a
    # pointer like `reflexive-of`, which made yourself the fourth answer for
    # `you`.
    if (L.spaced and len(chosen) == MAX_HITS
            and all(tiers[i] <= T_IS for i in chosen)
            and not any((ents[i]["pos"] or "") == "verb" for i in chosen)):
        for i in ranked[MAX_HITS:]:
            if tiers[i] != T_FORM or (ents[i]["pos"] or "") != "verb":
                continue
            if any(_inflects(r[0]) for r in c.execute(
                    "SELECT note FROM form WHERE form = ? AND entry_id = ?", (form, i))):
                chosen[-1] = i
                break
    if not chosen:
        return []
    full = {r["id"]: r for r in c.execute(
        "SELECT id, headword, translit, %s AS ipa, %s AS reading, pos, sense, "
        "%s AS sense_tags FROM entry WHERE id IN (%s)"
        % ("ipa" if _has_ipa(c) else "''",
           "reading" if _has_col(c, "reading") else "''",
           "sense_tags" if _has_col(c, "sense_tags") else "''",
           ",".join("?" * len(chosen))),
        chosen)}
    notes = {i: [] for i in chosen}
    romans = {i: [] for i in chosen}
    rownotes = {i: [] for i in chosen}
    ipas = {i: [] for i in chosen}
    spelled = set()
    spelt = set(R.get("spelled") or ())
    for i in chosen:
        if i in twins:
            spelled.add(i)
            notes[i].append("Simplified-Chinese")
    # through the entries' own rows where the dictionary can (form_entry_ix:
    # four entries are a few hundred rows, `haben` is 9 249); `+form` stops
    # SQLite choosing the form index, and is asked for only where the other
    # one exists -- on an older file it would scan the whole table
    for r in c.execute(
            "SELECT entry_id, note, %s AS roman, %s AS ipa FROM form "
            "WHERE %sform = ? AND entry_id IN (%s) ORDER BY rowid"
            % ("roman" if _has_col(c, "roman", "form") else "''",
               "ipa" if _has_col(c, "ipa", "form") else "''",
               "+" if _has_index(c, "form_entry_ix") else "",
               ",".join("?" * len(chosen))),
            [form] + chosen):
        i = r[0]
        romans[i].append(r[2] or "")
        rownotes[i].append((r[1] or "").strip())
        ipas[i].append(r[3] or "")
        note = (r[1] or "").strip()
        if note in spelt:
            spelled.add(i)
        if note and note not in notes[i]:
            notes[i].append(note)
    hits = []
    for i in chosen:
        # THE FORM'S OWN SOUND, and none at all where the form IS the
        # headword, whose sound is the lemma's (`said`): which row says it
        # is translit.form_sound's business, and a language's ipa.json's.
        # The word is the headword when it is spelt so (`words`): a bare row alone is not that -- بودند is a
        # bare row of بودن as well as its `budand` row, and was said as the lemma (fixes.md 3 translit (a))
        own = (i in words) if RULE_OWN_ROW_IS_HEADWORD else (got[i]["bare"] or got[i]["named"])
        of_form = "" if own else translit.form_sound(_sound_code(c), romans[i], ipas[i],
                                                     " " in form, head=form)
        hit = _hit(c, full[i], notes[i], of_form,
                   form if (i in spelled and full[i]["headword"] != form) else "")
        # which tier the hit is in, for `_by_use` to keep (see _tier_of).
        # `_by_use` used to read the first off an empty note, and an entry
        # the word is can carry a note too -- جوان is its own ezafe form,
        # hacer its own infinitive.
        hit["_tier"] = tiers[i]
        if of_form and RULE_AR_EVERY_FORM_SOUND and L.code == "ar":
            hit["forms"] = _form_sounds(c, romans[i], rownotes[i], form)
        hits.append(hit)
    return hits


# a0.8.5: an Arabic form's rows each say one person, voice or mood
# (رصدت: raṣadtu, raṣadta, raṣadti, raṣadat, ruṣidtu ...), and the hit kept only the first row's sound -- the line
# always said the 1st person.  Every distinct sound is kept beside it, with the rows' notes, for the line to choose
# among by the sentence (lib/wordarabic.py) and the word's sheet to list.
RULE_AR_EVERY_FORM_SOUND = True


def heads_beyond(c, form, have=()):
    """The entries whose headword IS `form` that `_hits_for`'s four left out, as hits (a0.8.5, the seven points 6):
    Arabic's dictionary lists a spelling's verbs first, so عمر was four verbs and never the noun ʿumr, "age".  For the
    transliteration line's candidates only (lib/wordarabic.py, lib/wordsound.py): what a panel shows is unchanged."""
    try:
        rows = c.execute(
            "SELECT id, headword, translit, %s AS ipa, %s AS reading, pos, sense, %s AS sense_tags FROM entry "
            "WHERE headword = ? ORDER BY id LIMIT 12"
            % ("ipa" if _has_ipa(c) else "''", "reading" if _has_col(c, "reading") else "''",
               "sense_tags" if _has_col(c, "sense_tags") else "''"), (form,)).fetchall()
    except Exception:                                            # an older or a stand-in file
        return []
    out = []
    for r in rows:
        if r[0] in have:
            continue
        r = dict(zip(("id", "headword", "translit", "ipa", "reading", "pos", "sense", "sense_tags"), r))
        out.append(_hit(c, r, [], ""))
    return out


def _form_sounds(c, romans, notes, form):
    """[[sound, the notes of the rows that say it], ...] of one entry's rows for `form`, in the source's order."""
    out, at = [], {}
    code = _sound_code(c)
    for roman, note in zip(romans, notes):
        r = (roman or "").strip()
        if not r or "/" in r:
            continue
        snd = translit.tidy_roman(code, r, form)
        if not snd:
            continue
        if snd in at:
            if note and note not in out[at[snd]][1]:
                out[at[snd]][1] += ("; " if out[at[snd]][1] else "") + note
            continue
        at[snd] = len(out)
        out.append([snd, note])
    return out


# What a row's note says when it is not an inflection of the entry: a
# spelling of it, a pointer at it, or a register this reader is not in.
_NOT_INFLECTION = frozenset(("canonical", "alternative", "spelling", "romanization",
                             "abbreviation", "misspelling", "dialectal",
                             "colloquial", "error-unrecognized-form")) | _STALE


def _inflects(note):
    """Is this note an inflection in the plain register (`past`, `participle
    past`, `aorist indicative singular third-person`)?"""
    tags = [t for t in re.split(r"[ ,]+", note or "") if t]
    return bool(tags) and not any(t in _NOT_INFLECTION or t.endswith("-of")
                                  for t in tags)


# THE ORDER HITS COME IN, by what reached them.  `_by_use` keeps it and only
# counts inside a tier, so nothing a corpus says can lift a hit over one the
# dictionary ranks above it.
T_PREFERRED = -1    # reached through the row the answering rule asks for
T_IS = 0            # the word is this headword
T_FORM = 1          # the word is one of its forms
T_CASE = 2          # the word is its headword only once the capital is gone
T_PART = 3          # a headword of several words, reached through one of them
T_STEM = 4          # a bare stem, where the word is also a word of its own
T_LETTER = 10       # a letter of the alphabet, after everything


def _folded_only(c, form, ids, words):
    """The candidates that reach `form` only through the lower-case copy of
    a capitalised spelling: every row they have for it, they also have, with
    the same note, for the word with a capital.  getdict writes both.

    Asked of a word that has a case at all, and only of candidates the word
    is not: one question, through the candidates' own rows where the
    dictionary has form_entry_ix (the word may be `haben`, 9 243 rows).  The
    capitalised spelling and the capitals both count as the twin -- SE is an
    abbreviation's, and se its lower case.
    """
    caps = [s for s in dict.fromkeys((form[:1].upper() + form[1:], form.upper()))
            if s != form]
    if not caps:
        return set()
    need = [i for i in ids if i not in words]
    if not need:
        return set()
    mine, twin = {}, {}
    for r in c.execute(
            "SELECT entry_id, form, note FROM form WHERE %sform IN (%s) "
            "AND entry_id IN (%s)"
            % ("+" if _has_index(c, "form_entry_ix") else "",
               ",".join("?" * (len(caps) + 1)), ",".join("?" * len(need))),
            [form] + caps + need):
        (mine if r[1] == form else twin).setdefault(r[0], set()).add(r[2] or "")
    return {i for i in need if i in twin and mine.get(i, {""}) <= twin[i]}


def _tier_of(form, g, e, is_word, other_is, folded, L):
    """Where one candidate entry goes among the hits for `form`.

    `g` is its row of the grouped question in `_hits_for`, `e` its entry,
    `is_word` whether the word IS it, `other_is` whether the word is some
    OTHER candidate's own headword, `folded` whether it reaches the word
    only through a capitalised spelling's lower-case copy (_folded_only).

    A NAME REACHED THROUGH ITS LOWER CASE IS NOT THE WORD.  getdict writes a
    capitalised headword's case-folded spelling beside it, with the same
    empty note, and so `given` WAS the name Given, `came` the name Came, and
    `left` and `ran` names too, as surely as they were the adjective and the
    noun; with four places, the verb went: English lost give, come, leave
    and run.  A lower-case word in running text that is a capitalised
    word only once folded -- German essen and the noun Essen (and Esse,
    whose plural is Essen), Italian marco and the name Marco -- is that
    word last of the words it may be.

    A HEADWORD OF SEVERAL WORDS REACHED THROUGH ONE OF THEM goes after every
    single word.  Wiktionary's colloquial Persian table for بلد بودن has the
    bare هستند ("they are") among its cells, with an empty note, and six
    other compounds of بودن have it too: هستند came back as four of them and
    never as بودن.

    A BARE STEM that is also somebody's own headword goes last of all, where
    the language names its stem notes (`bare_stem`): در is the preposition
    and the door, and it is also دریدن's present stem; بر is on, and بردن's.
    A stem alone is not a word of running Persian and the preposition is.
    """
    hw = e["headword"] or ""
    if g["pref"]:
        t = T_PREFERRED
    elif is_word:
        t = T_IS
    elif folded or (hw != form and not g["noted"]
                    and form in (hw.casefold(), hw.lower(), _fold(hw, L))):
        t = T_CASE
    else:
        t = T_FORM
    if t > T_PREFERRED:
        if " " in hw and " " not in form:
            t = max(t, T_PART)
        if g["stem"] and other_is:
            t = T_STEM
    # A LETTER OF THE ALPHABET GOES LAST, in a language written with spaces
    # (see _hits_for)
    # (and the letter's numeral, pos symbol: Arabic و is wāw the letter, wāw the numeral six, then wa "and" --
    # the phase-2 review's B 19, a line that read "wāw lā" for "and not")
    if L.spaced and (e["pos"] or "") in ("character", "letter", "symbol"):
        t += T_LETTER
    return t


# WORDS A SOURCE ROMANISATION FIELD HELD THAT ARE NOT ROMANISATIONS.  A
# dictionary built before lib/getdict.py learned better has Japanese verbs
# romanised with their transitivity (する `both`, 擦る `trans`, 所持
# `transitive`) and Chinese verbs with their structure (`verb-complement`,
# 118 of them); the reader's panel printed those as the word's sound.
# Refused here so an old dictionary does not need rebuilding to stop saying
# it -- no language here writes any of them as a word's romanisation.
_NOT_A_SOUND = frozenset((
    "both", "trans", "transitive", "intrans", "intransitive", "intr",
    "verb-complement", "modifier-verb", "subject-predicate",
    "verb-complement-object",
))


def _hit(c, r, notes, of_form, spelled=""):
    """One entry, as the reader is shown it.

    `of_form` is how the word in the chunk is said, already in the edition's
    letters (translit.form_sound), "" where the word is the headword.
    `spelled` is the chunk's own spelling where it spells the entry another
    way (see `spelled` in `rules`), "" otherwise: what a vocabulary line
    writes is `spelled || headword`.
    """
    code = _code_of(c)
    # RANKED BEFORE IT IS CUT.  The cap used to be taken off the top of
    # the source's own order, so a plain sense sitting fifth behind four
    # obsolete ones could not be reached at all: کشیدن came back "to
    # suffer" and the reading the text wanted was never printed.
    all_senses = [x for x in (r["sense"] or "").split("\n") if x.strip()]
    all_tags = (r["sense_tags"] or "").split("\n")
    ranked = rank_senses(all_senses, all_tags, code)[:MAX_SENSES]
    senses = [x[0] for x in ranked]
    # what the source said about each, for a reader who wants to know why
    # a sense is where it is -- empty for a plain one
    marks = [x[1] for x in ranked]
    # THE TRANSLITERATION IS DERIVED FROM THE PRONUNCIATION where there
    # is one, and only falls back to the source's own romanisation where
    # there is not.  See the schema: `translit` is the classical register
    # for Persian, and the pronunciation is the register the edition is
    # actually written in.  A headword of several words is said word by
    # word (فکر کردن is `fekr kardan`, not `fekrkardan`).
    head = r["headword"] or ""
    said = translit.from_ipa(code, r["ipa"] or "", words=" " in head)
    # THE FORM'S OWN SOUND WINS, where the source gives one: it is of the
    # word in front of the reader (mi-sāzam) and the other two are of the
    # lemma (sāxtan).  Then the pronunciation, then whatever the source
    # romanised the headword as -- tidied, as everything else here is:
    # untidied it was Wiktionary's Arabic `ʔarā` and Hindi `hãsnā` in a
    # panel that otherwise wrote the edition's.
    source = (r["translit"] or "").strip()
    if source.lower() in _NOT_A_SOUND:
        source = ""
    source = translit.tidy_roman(_sound_code(c), source, head=head)
    of_form = of_form or ""
    return {"entry": r["id"],
            "headword": head,
            "spelled": spelled or "",
            "translit": of_form or said or source,
            "of_form": of_form,
            "said": said, "ipa": r["ipa"] or "",
            # the lemma's own sound, for anything that writes the LEMMA down
            "head_sound": said or source,
            "reading": r["reading"] or "",
            "pos": r["pos"] or "", "senses": senses, "marks": marks,
            "buried": max(0, len(all_senses) - len(senses)),
            "note": ", ".join(notes[:4])}


def for_page(answer):
    """An answer as it goes to a browser: a copy in which every hit's `note` is as a page draws it (_shown_notes);
    the answer given is left as it was, for the engine and the caches that hold it."""
    def walk(x, in_hits=False):
        if isinstance(x, dict):
            y = {k: walk(v, k == "hits") for k, v in x.items()}
            if in_hits and isinstance(y.get("note"), str) and y["note"]:
                y["note"] = ", ".join(said_once(_shown_notes(y["note"].split(","))))
            return y
        if isinstance(x, list):
            return [walk(v, in_hits) for v in x]
        return x
    return walk(answer)


_ERROR_TAG = re.compile(r"(?:(?<=^)|(?<=[ ,]))error-[\w-]+")


# A note of one word that is a reading of its own beside a longer one that holds it: the plain plural and the
# genitive plural are two forms, where "imperfect" beside "imperfect indicative third-person singular" says nothing new
_OWN_READING = {"plural", "singular"}


def said_once(notes):
    """`notes` without those whose every word another note already says, whatever the order of its words; of two that say
    the same words the first stays.  The tags are the dictionaries' own, so for every language."""
    bags = [frozenset(n.split()) for n in notes]
    return [n for i, n in enumerate(notes) if bags[i] not in bags[:i]
            and (n in _OWN_READING or not any(bags[i] < b for b in bags))]


def _shown_notes(notes):
    """A form row's notes as a page draws them: every tag that begins "error-" taken out -- the extractor's note
    about itself (Wiktionary's error-unrecognized-form, error-lua-exec), never the word's grammar -- for every
    language; a note left with nothing is dropped.  NEVER IN THE HIT: the glossing engine reads a hit's `note`
    raw (lib/glossunits.py picks a form row by "error-unrecognized" in it); only for_page, at a page's door."""
    out = []
    for n in notes or ():
        t = _ERROR_TAG.sub("", n or "")
        t = re.sub(r"\s*,\s*(?:,\s*)+", ", ", re.sub(r"[ ]{2,}", " ", t)).strip(" ,")
        if t and t not in out:
            out.append(t)
    return out


_HAS_IPA = {}
_CODE_OF = {}
_KEY_OF = {}


def _has_col(c, name, table="entry"):
    """Does this dictionary carry that column?  Asked once per connection: a
    dictionary built before a column existed still answers every other
    question, and says what it always said."""
    k = (id(c), table, name)
    if k not in _HAS_IPA:
        cols = [r[1] for r in c.execute("PRAGMA table_info(%s)" % table)]
        _HAS_IPA[k] = name in cols
    return _HAS_IPA[k]


def _has_ipa(c):
    return _has_col(c, "ipa")


def _has_index(c, name):
    """Does this dictionary carry that index?  Asked once per connection, like
    `_has_col`: a file built before it is read the slow way, never refused."""
    k = (id(c), "index", name)
    if k not in _HAS_IPA:
        _HAS_IPA[k] = c.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'index' AND name = ?",
            (name,)).fetchone() is not None
    return _HAS_IPA[k]


def _code_of(c):
    """Which language this connection is, so the pronunciation can be written
    the way that language writes it."""
    return _CODE_OF.get(id(c), "")


def _sound_code(c):
    """The stem this connection's romanisations are tidied under: the
    language's, or a variety's own dictionary's (ar.egy), whose rules
    translit.ipa_rules reads before the language's."""
    return _KEY_OF.get(id(c)) or _code_of(c)


def _listed(c, form, none=""):
    """Is this string a form of the dictionary, as it is written?  One indexed row, no columns -- and not asked where
    `none` (_no_form) begins it."""
    return not (none and form.startswith(none)) and \
        c.execute("SELECT 1 FROM form WHERE form = ? LIMIT 1", (form,)).fetchone() is not None


def _known(c, form, none=""):
    """Is this string in the dictionary at all, by its traditional spelling too?"""
    return _listed(c, form, none) or bool(twin_entries(c, form))


def _no_form(c, run):
    """The shortest beginning of `run` that no form of the dictionary begins with, "" where one begins with all of it.

    TWO ROWS ANSWER FOR EVERY PIECE OF A RUN.  In the order of the index the forms that share the most with `run` stand
    right beside where it would be, so what its two neighbours share with it is the most that any form does; and a form
    that begins with what is given back is in no dictionary, however it was made (a piece of the run, or one with an ending
    taken off and another put on).  Cutting a text asked each of them by itself, a hundred questions a sentence, nearly all
    for pieces far longer than any word there (a0.8.11: 3.6 million for a book of 3,000 chunks)."""
    k = 0
    for near in c.execute("SELECT (SELECT form FROM form WHERE form >= ? ORDER BY form LIMIT 1), "
                          "(SELECT form FROM form WHERE form < ? ORDER BY form DESC LIMIT 1)", (run, run)).fetchone():
        k = max(k, len(os.path.commonprefix((run, near or ""))))
    return run[:k + 1] if k < len(run) else ""


def known(code, form):
    """Does this language's dictionary have `form` as a form of some entry (one indexed row)?  False with none."""
    try:
        c = _conn(code)
    except Exception:
        return False
    return bool(c) and _known(c, form)


def _only_name(c, form):
    """Every entry this form belongs to is a name (ありま: 有馬)."""
    pos = [r[0] for r in c.execute("SELECT e.pos FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ?",
                                   (form,))]
    return bool(pos) and all(p == "name" for p in pos)


def _is_word(c, piece, L, none=""):
    """Could this run of characters be a word?

    Not merely "is it a headword": a word the reader meets is usually
    inflected, and for an unspaced language the segmentation has to see that
    before it can cut anywhere.  `住んで` is in no dictionary and is
    unmistakably a word; asking the language's own rules (`住んで` -> `住む`)
    is what lets the cut fall in the right place instead of leaving `住` on
    its own and `んで` to be matched, absurdly, against `ぬ`.

    Every route is an indexed lookup on one column, and the rules are a few
    dozen, so a chunk costs a few thousand of them -- milliseconds, once,
    behind a click.  `none`: what no form of the dictionary begins with (_no_form), where the caller knows it.
    """
    for form, _why, _kind, rule, _base in _routes(piece, L):
        if (_route_hits(c, form, rule) if (rule or {}).get("pos")
                else _known(c, form, none)):
            return True
    return False


def _segment(c, text, L, cutter=False, alone=False):
    """Cut a chunk of an unspaced language into words.

    JAPANESE HAS NO WORD SEPARATOR, so `split_words` hands back the whole
    chunk as one word -- which is right for every other tool in the toolbox
    (a chunk is the hoverable unit, and an Anki card is made from a chunk)
    and useless here: `昨日本を読んだ` is not a headword and never will be.
    A dictionary is the one caller that needs the pieces.

    Longest match, left to right, against the dictionary's own form table --
    the oldest trick there is for this, and the one thing that makes it
    workable here is that the word list IS the dictionary, so there is
    nothing extra to install and nothing to keep in step.  A character that
    starts no word at all is emitted alone, which is how an unknown name
    comes back marked "not found" instead of swallowing the rest of the line.

    It is greedy and therefore sometimes wrong -- the standard failure is a
    long compound eaten where two short words were meant -- and being wrong
    here costs an entry the reader can see is wrong, not a silent one.
    """
    cut = _cutter_words(text, L) if cutter else []
    most = 10 ** 6 if alone else MAX_PIECES     # (an index has a long sentence's last words too)
    if cut:
        # THE LINE'S OWN CUTTER, where it is installed and the caller asks for it (`cutter`: lib/glossunits.py's
        # reading of a sentence; the look-up itself keeps the dictionary's own longest match, which is what finds
        # an entry the cutter splits -- 電話をかける across 電話|を|かけた, lookup.around) (SudachiPy, pkuseg: lib/words.py) -- a model of the
        # language cuts where longest match cannot (回中|国 is 回|中国; a name it has never seen stays one word,
        # ブルック, 海吉拉).  Its word is kept where the dictionary knows it or longest match would leave a piece
        # nobody knows; where every piece longest match finds is a word and the cutter's word is not (a long
        # compound, an inflection the rules do not reach), those pieces are asked instead.
        cut = _infix_joined(c, cut, L)
        names = getattr(_CUTTING, "names", ())
        out = []
        for word in cut:
            if len(out) >= most:
                break
            if not any(_keeps(ch) for ch in word):
                continue
            # `alone` (an index of sentences, lib/corpus.py words_of): the names of THIS text and no other's, so that a
            # sentence is cut the same whatever was cut before it (汤姆会 tagged a name once was one in every sentence
            # after); and a word in Latin letters is not cut into the letters the dictionary has (Bob: b|o)
            if word in (names if alone else _CUT_NAMES) or _known(c, word) or (alone and word.isascii()):
                out.append(word)                # a name the cutter tagged is one word, known or not
                continue
            # a word the dictionary has only through a rule (昨日本, by a counter's 本) or not at all: longest
            # match's pieces where each is a word, else the cutter's word -- never a piece that is only a name
            # (ありま of ありません is no 有馬)
            inner = _greedy(c, word, L, longest=len(word) - 1)
            cuts = _CUT_MORPHS.get(word)
            edges = {sum(len(m) for m in cuts[:n]) for n in range(len(cuts) + 1)} if cuts else None
            def crosses(k):                     # a piece ending inside one of the cutter's morphemes (ありま of あり|ませ|ん)
                end = sum(len(p) for p in inner[:k + 1])
                return edges is not None and end not in edges
            out.extend(inner if inner and all(_is_word(c, p, L) and not (_only_name(c, p) and crosses(k))
                                              for k, p in enumerate(inner)) else [word])
        if alone and rules(L).get("fewest_words"):
            out = _fewest(c, out, _greedy(c, text, L, most=most), L, names)
        return out[:most]
    return _greedy(c, text, L, most=most)


def _fewest(c, cut, greedy, L, names=()):
    """Two cuts of one text, the cutter's and longest match's, made one: between two places where both end a word, the one
    that leaves fewer pieces unknown, then the one of fewer words, and the cutter's where they are equal (`fewest_words` of
    lib/lang/<code>.lookup.json).  Longest match mends what the cutter made of words it did not know (修洗|衣機, so
    修|洗|衣|機: 修|洗衣機); the cutter, what longest match took from the next word (不知|道: 不|知道).  Chinese only, as read blind
    on 1,800 sentences: in Japanese the cutter alone is right more often."""
    if "".join(cut) != "".join(greedy):
        return cut

    def spans(words):
        n, out = 0, []
        for w in words:
            n += len(w)
            out.append((n, w))
        return out
    a, b = spans(cut), spans(greedy)
    out, i, j = [], 0, 0
    for end in sorted({n for n, _w in a} & {n for n, _w in b}):
        x, y = [], []
        while i < len(a) and a[i][0] <= end:
            x.append(a[i][1])
            i += 1
        while j < len(b) and b[j][0] <= end:
            y.append(b[j][1])
            j += 1
        if x != y:
            kx, ky = ((sum(1 for w in ws if w not in names and not _is_word(c, w, L)), len(ws)) for ws in (x, y))
            x = y if ky < kx else x
        out += x
    return out


def _infix_joined(c, cut, L):
    """The cutter's words with a verb and its complement across an infix made one where the dictionary has the
    whole (Chinese 说|不|清 -> 说不清, 听|得|懂 -> 听得懂, 看|不见 -> 看不见: lib/lang/<code>.lookup.json
    "infix_joins", the infixes).  Only whole cutter words are joined (说不清|楚 of 说|不|清楚 is not), and only
    across an infix (一个|人 stays two: a whole the dictionary has is not a reason to join by itself)."""
    infixes = rules(L).get("infix_joins") or ()
    if not infixes or len(cut) < 2:
        return cut
    out, i = [], 0
    while i < len(cut):
        w = cut[i]
        nxt = cut[i + 1] if i + 1 < len(cut) else ""
        if nxt in infixes and i + 2 < len(cut) and _known(c, w + nxt + cut[i + 2]):
            out.append(w + nxt + cut[i + 2])
            i += 3
            continue
        if len(nxt) > 1 and nxt[0] in infixes and _known(c, w + nxt):
            out.append(w + nxt)
            i += 2
            continue
        out.append(w)
        i += 1
    return out


def _cutter_words(text, L):
    """The words the line's cutter divides `text` into, or [] where none is installed here -- and never one that
    would fetch its model to answer (pkuseg downloads its own the first time: lib/segmenter.py MODELS)."""
    try:
        import segmenter
        if not segmenter.available(L.code):
            return []
        if any(not m["have"] for m in segmenter.models(L.code) if m["name"] == "spacy_ontonotes"):
            return []
        import words
        R = words.rules(L.code)
        if not R or getattr(_CUTTING, "on", False):
            return []                           # asked again from inside the cutter (a reading's own look-up)
        if not words._LOCK.acquire(blocking=False):
            # held: by this thread, when a look-up is asked from inside the cutter (a reading's own pinyin), which
            # longest match answers; else by another, whose turn is waited for
            f = sys._getframe(1)
            while f is not None:
                if f.f_code.co_filename == words.__file__:
                    return []
                f = f.f_back
            words._LOCK.acquire()
        words._LOCK.release()
        _CUTTING.on = True
        try:
            with words._LOCK:
                if R.get("analyzer") == "sudachipy":
                    jw = words._japanese_words(text, R)
                    raw = [(w[0], all(tuple(m[1][:2]) == ("名詞", "固有名詞") for m in w[3])) for w in jw]
                    tok, mode = None, None
                    for w in jw:
                        _CUT_MORPHS[w[0]] = [m[0] for m in w[3]]
                        # the word's lemma, by the cutter: its first morpheme's dictionary form where that morpheme
                        # inflects (言った: 言う; している: する; いた: いる), never a one-kana auxiliary's (な: no だ)
                        m = w[3][0] if w[3] else None
                        if m and m[1][0] in ("動詞", "形容詞", "助動詞") and m[2] and m[2] != w[0] and \
                                not (m[1][0] == "助動詞" and len(w[0]) == 1):
                            _CUT_LEMMA[w[0]] = m[2]
                        if m and all("\u3040" <= ch <= "\u309f" for ch in w[0]) and m[1][0] in (
                                "名詞", "形容詞", "動詞", "助動詞", "副詞"):
                            # A WORD WRITTEN IN KANA: the cutter's normal spelling of it (ひげ: 髭, よい: 良い, べき:
                            # べし), so the look-up's kanji homograph read the same (卑下, 宵, 冪) is not taken
                            if tok is None:
                                tok, split = words._sudachi()
                                mode = getattr(split, R.get("split_mode") or "C")
                            ms = list(tok.tokenize(w[0], mode))
                            if ms:
                                _CUT_KANA[w[0]] = ms[0].normalized_form() or ""
                else:
                    tagged = words.tagger_available(L.code)
                    raw = [(w, tag in ("nr", "ns", "nt", "nz")) for w, tag in words._chinese_words(text, R, tagged)]
            got = [w for w, _n in raw]
            _CUTTING.names = {w for w, name in raw if name}
            for w, name in raw:
                if name:
                    _CUT_NAMES.add(w)
        finally:
            _CUTTING.on = False
        # only a cut that gives back the text as written (whitespace aside) is used
        return got if "".join(got) == "".join(text.split()) else []
    except Exception:                           # a cutter's own failure is longest match's turn
        return []


_CUTTING = threading.local()
# the words the cutter tagged as names (ブルック 固有名詞, 海吉拉 nr): read by cut_name()
_CUT_NAMES = set()
_CUT_MORPHS = {}      # a word the cutter cut -> its morphemes' surfaces (Japanese): where a piece may end
_CUT_LEMMA = {}       # a word the cutter cut -> its lemma by the cutter (Japanese): read by cut_lemma()
_CUT_KANA = {}        # a word in kana -> the cutter's normal spelling of it (ひげ: 髭): read by cut_kana()


def cut_kana(word):
    """The cutter's normal spelling of a word written in kana (ひげ: 髭, よい: 良い), or ""."""
    return _CUT_KANA.get(word, "")


def cut_lemma(word):
    """The lemma the line's cutter gave `word` (言った: 言う), or ""."""
    return _CUT_LEMMA.get(word, "")


def cut_name(word):
    """Did the line's cutter, cutting a sentence of an unspaced language here, tag `word` as a name?"""
    return word in _CUT_NAMES


def _greedy(c, text, L, longest=None, most=MAX_PIECES):
    """Longest match, left to right (above), of at most `longest` characters a piece."""
    out, i, n = [], 0, len(text)
    R = rules(L)
    affixes = R.get("affixes") or []
    # where the text is written as the dictionary writes (no case, no mark, no other script to turn: _folded_variants), a
    # piece with none of the language's endings on it has one route, itself; and one with an ending is no word where what
    # every route leaves of it (_most_off) already begins like no form of the dictionary
    plain = not R.get("fold") and L.script != "devanagari" and not _has_seats(L) and _fold(text, L) == text
    off = _most_off(affixes, _peels(L)) if plain else None
    ends = tuple(off or ())
    twins = _twin_first(_code_of(c)) is not None        # (a simplified word may be in there by its traditional spelling only)
    while i < n and len(out) < most:
        # punctuation is passed over, not emitted: a chunk's text is verbatim
        # and carries the source's own stops, and `、` reported as a word
        # nobody could find is noise in every Japanese cloud
        if not _keeps(text[i]):
            i += 1
            continue
        hit = ""
        run = text[i:i + min(MAX_TOKEN, longest or MAX_TOKEN)]
        none = _no_form(c, run)
        twin = _twin_lengths(c, run) if twins and off is not None else ()
        for j in range(len(run), 0, -1):
            piece = run[:j]
            if off is None:
                found = _is_word(c, piece, L, none)
            elif j in twin:
                found = True
            elif piece.endswith(ends):
                # (the traditional spellings of what an ending leaves are asked for by themselves)
                found = (twins or not none or any(j - off[e] < len(none) for e in ends if piece.endswith(e))) and \
                    _is_word(c, piece, L, none)
            else:
                found = _listed(c, piece, none)
            if found:
                hit = piece
                break
        if hit:
            out.append(hit)
            i += len(hit)
        else:
            out.append(text[i])
            i += 1
    return out


# When one spelling is several parts of speech, which reading to believe.
# A SHORT word is believed to be the function word: `به` is a preposition and
# also a noun and an adjective, `の` is a particle and also a noun and a
# syllable, and in a running sentence the closed-class reading is right
# almost every time -- a one- or two-character token that CAN be a particle
# is one.  A long word is believed to be the content word, for the mirror
# reason.  Nothing here is a parser; it is the bias that is right most often.
_CLOSED = ("particle", "postp", "prep", "conj", "det", "article", "pron",
           "aux", "num", "intj")


def _twin_pos(c, form, got):
    """The parts of speech of a Chinese word's traditional pages put with its own (twin_entries)."""
    twins = twin_entries(c, form)
    if twins:
        for (p,) in c.execute("SELECT DISTINCT pos FROM entry WHERE pos != '' AND id IN (%s)"
                              % ",".join("?" * len(twins)), list(twins)):
            if p not in got:
                got.append(p)
    return got


def pos_of(code, word, short=3, dictionary=None):
    """What part of speech this word is, best first -- [] where the language
    has no dictionary or the word is in none of it.

    The same roads `look_up` takes: as written, folded, and through the
    language's own affix rules, so an inflected form answers with its
    lemma's part of speech.  `code` may be a variety's key (ar.mor): its
    own dictionary is asked, along the variety's rules (rules(): its
    prefixes before the language's).  `dictionary` names another dictionary
    to ask along the same roads -- the language's own (ar) for a variety,
    so that Moroccan كيكتب, ka- taken off, is يكتب in the standard one.
    """
    c = _conn(dictionary or code)
    if c is None or not word:
        return []
    L = languages.get_or_default(code)
    for form, _why, _kind, _rule, _base in _routes(_bare(word, L), L):
        rows = c.execute(
            "SELECT DISTINCT e.pos FROM form f JOIN entry e ON e.id = f.entry_id "
            "WHERE f.form = ? AND e.pos != ''", (form,)).fetchall()
        got = _twin_pos(c, form, [r[0] for r in rows if r[0]])
        if got:
            closed = [p for p in got if p in _CLOSED]
            open_ = [p for p in got if p not in _CLOSED]
            return (closed + open_) if len(word) <= short else (open_ + closed)
    return []


def pos_weights(code, word, dictionary=None):
    """[(part of speech, senses)] for this word, the most senses first -- []
    where the language has no dictionary or the word is in none of it.

    The same roads as pos_of(), weighed: how many sense lines the dictionary
    gives the word under each part of speech, which is a rough measure of how
    much of the word that reading is.  pos_of() puts the closed classes of a
    short word first, which is right for `in` and wrong for `man` (filed
    under an interjection and a pronoun as well) and `not` (a conjunction);
    lib/chunker.py asks this for the open classes and its language's own list
    for the closed ones.  `code` and `dictionary` as in pos_of()."""
    c = _conn(dictionary or code)
    if c is None or not word:
        return []
    L = languages.get_or_default(code)
    for form, _why, _kind, _rule, _base in _routes(_bare(word, L), L):
        rows = c.execute(
            "SELECT e.pos, SUM(LENGTH(e.sense) - LENGTH(REPLACE(e.sense, char(10), '')) + 1) "
            "FROM form f JOIN entry e ON e.id = f.entry_id "
            "WHERE f.form = ? AND e.pos != '' GROUP BY e.pos", (form,)).fetchall()
        got = [(r[0], int(r[1] or 0)) for r in rows if r[0]]
        got += [(p, 1) for p in _twin_pos(c, form, [p for p, _n in got])[len(got):]]
        if got:
            return sorted(got, key=lambda pw: -pw[1])
    return []


CHUNK_WORDS = 24                 # look_up without `whole`: the most words a chunk is looked up in


def look_up(code, text, pieces=None, authoritative=False, register=None, variety=None, whole=False):
    """Look every word of a chunk up.  Returns None when the language has no
    dictionary installed, so a caller can tell "nothing found" from "nothing
    to find with".

    {"lang", "source": {...}, "words": [{"word", "hits": [...], "tried": [...]}]}

    A `word` is the text as written, and may be TWO of its words with the
    space between them, where the language writes a prefix apart from the
    word it belongs to (`join_next`: Persian `نمی سوزانند`); a caller that
    finds the word among the chunk's must look for it as a run of words.

    `pieces` is the optional second reading of the same text: a list of
    {"word", "lemma"} from something that knows the language better than
    longest match does.
    The word is looked for as it stands and then, if that finds nothing, as
    the lemma -- which is what rescues a word the dictionary has under
    another spelling.  NOTHING HERE IMPORTS THAT MODULE: the dictionary is
    the half that works with no model at all, and the day it needs one to
    answer is the day it has stopped being what it is for.  The caller that
    has both hands the pieces in.

    `authoritative` says the pieces are the DOCUMENT'S OWN WORDS -- a
    Japanese or Chinese chunk's word line (lib/wordline.py), which a person
    divided -- and not a model's guess.  Then nothing second-guesses them: a
    piece the dictionary cannot place is left whole and unfound instead of
    cut again offline (住んでいました stays one row), every piece has exactly
    one row, in order, a word written twice has its row twice, and each row
    carries `i`, its index in `pieces`, which is how a reader puts it back
    under its word.  Without it nothing here changes.

    `register` is what the page says of the text it is looking up: "spoken"
    for a video's subtitles, nothing for a book's narration (lib/spoken.py).
    For a language with spoken rules (Persian) a spoken reading of a word
    the dictionary knows is offered only where a word of the chunk is
    certainly spoken or the page says so; it changes nothing for the rest.

    `whole` is for a caller that reads a SENTENCE, not a chunk (a sentence's reading, its units): every word in
    order, a word written twice has its row twice (यह ... है। यह ... है।), and no guard on the number of words.
    Without it a word is listed once and a chunk at most CHUNK_WORDS words, as the panel shows them.

    `variety` is the one the book or the video says it is written in
    (Arabic's `egy`, `lev`, `gulf`, `mor`): each word is then looked for with
    that variety's rules before the language's (rules()), in the variety's
    own dictionary first (dict/ar.egy.db, where it has been fetched) and in
    the language's after it, and what the variety's dictionary found comes
    first, each hit carrying `variety`, its name (_with_variety).
    """
    c = _conn(code)
    if c is None:
        return None
    L = languages.get_or_default(code)
    V = L.with_variety(variety) if variety and not L.variety else L
    # COMPOSED FIRST, because a dictionary is.  Devanagari's nukta letters
    # have code points of their own (ड़ is U+095C) that NFC takes apart --
    # they are composition exclusions -- and Hindi's 525 159 form rows hold
    # not one of them: `वह अचानक रो पड़ी।` typed with the one code point found
    # no पड़ना, and typed composed it did.
    text = unicodedata.normalize("NFC", text or "")
    if pieces or authoritative:
        pairs = []
        for p in pieces or []:
            w = unicodedata.normalize("NFC", (p.get("word") or "").strip())
            if not w and not authoritative:     # a document's word keeps its place
                continue
            alts = p.get("lemmas")
            if isinstance(alts, str):
                alts = [alts]
            elif not isinstance(alts, list):
                alts = [p.get("lemma")] if p.get("lemma") else []
            pairs.append((w, [unicodedata.normalize("NFC", str(a))
                              for a in alts if a]))
    else:
        pairs = [(w, []) for w in
                 (_segment(c, _bare(text, L), L) if not L.spaced
                  else L.split_words(text))]
    starts = _starts([w for w, _a in pairs]) if L.spaced else [False] * len(pairs)
    # a word written apart from the next one it belongs to (`join_next`):
    # the two are one word when together they find what the rule allows
    join = _join_rule(L) if L.spaced and not (pieces or authoritative) else None
    words, seen, also = [], set(), []
    # THE SPOKEN PASS (lib/spoken.py), for a language that has rules for it and a text of its own words: it reads
    # two or three words that are one thing, and adds readings to a word the dictionary has not found or knows
    # only by a guess.  `host` is this module, handed over so that it is the one copy whichever way it was started.
    spoken, ctx = None, None
    if L.spaced and not (pieces or authoritative):
        import spoken as _spoken_module
        spoken = _spoken_module.rules(sys.modules[__name__], L)
        if spoken:
            ctx = spoken.context(sys.modules[__name__], c, L, [w for w, _a in pairs], register)
    host = sys.modules[__name__]
    i = 0
    while i < len(pairs):
        (raw, alts), initial = pairs[i], starts[i]
        window = spoken.window(host, c, L, [w for w, _a in pairs], i, ctx) if spoken else None
        joined = (_joined(c, raw, pairs[i + 1][0], L, join)
                  if join and i + 1 < len(pairs) and not window else None)
        if joined is not None and not joined["hits"] and spoken:
            # می یاد: the two words, written together, may be a spoken verb the old routes do not know
            whole = _bare(raw, L) + "\u200c" + _bare(pairs[i + 1][0], L)
            probe = spoken.augment(host, c, L, {"word": whole, "hits": [], "via": "", "tried": [], "kind": ""}, ctx, i)
            if probe["hits"]:
                joined = dict(probe, word=joined["word"], tried=joined["tried"])
        if window:
            got, i = [window[0]], i + window[1]
        elif joined is not None and joined["hits"]:
            got, i = [joined], i + 2
        elif spoken and spoken.noise(raw):
            got, i = [{"word": raw, "hits": [], "via": "", "tried": [], "kind": ""}], i + 1
        else:
            if V is not L:
                got, start = _with_variety(c, raw, alts, V, bool(pieces) and not authoritative, initial), i
            else:
                got, start = _resolve(c, raw, alts, L, bool(pieces) and not authoritative,
                                      initial), i
            if spoken:
                got = [spoken.augment(host, c, L, one, ctx, start) for one in got]
            if V is L and not (pieces or authoritative):
                got = [_and_the_word(c, one, L) for one in got]
            i += 1
        if authoritative:
            # one row per piece and never a second cut, so `got` is that
            # row or nothing -- and nothing (`、`, a word of no letters)
            # still holds the piece's place, empty
            one = got[0] if got else {"word": raw, "hits": [], "via": "",
                                      "tried": [], "kind": ""}
            one["i"] = i - 1
            words.append(one)
            if len(words) >= MAX_OWN_WORDS:
                break
            continue
        # what a join that found nothing tried is told with the word after
        # it, which is the word a reader then sees `not found`: سوزانند was
        # looked for as نمی‌سوزانند too, and saying so is the difference
        # between "not in this dictionary" and "not looked for"
        if also and got:
            got[0]["tried"] = got[0]["tried"] + [f for f in also
                                                 if f not in got[0]["tried"]]
        also = joined["tried"] if joined is not None and not joined["hits"] else []
        for one in got:
            if one["word"] in seen and not whole:
                continue
            seen.add(one["word"])
            words.append(one)
        if len(words) >= CHUNK_WORDS and not whole:     # a chunk is 2-6 words; this is a guard
            break
    _by_use(L.code, words)
    _own_script_first(L.code, words, text)
    for w in words:
        w.pop("_rule", None)
        for h in w.get("hits") or []:
            h.pop("_tier", None)
    _listed_sounds(L, words)
    return {"lang": L.code, "source": about(code) or {}, "words": words}


def own_sound_of(w, L):
    """Does any hit of look_up's word `w` say how THIS spelling is said: the form's own sound, a headword written as
    the word is with its sound, the spoken pass's own?  (A hit reached through a stem says its stem's.)"""
    f = _fold(_bare(w.get("word") or "", L), L)
    for h in w.get("hits") or ():
        sp = h.get("spoken") or {}
        if sp.get("sound_kind") == "spoken" and sp.get("sound"):
            return True
        if h.get("of_form"):
            return True
        if h.get("translit") and _fold(h.get("spelled") or h.get("headword") or "", L) == f:
            return True
    return False


MAX_SOUNDS_ASKED = 400


def sounds_of(code, words, variety=None):
    """A0.8.5 (more Persian sounds): HOW EACH OF `words` IS SAID, for a page that holds words with no sound of their own
    (a book's or a video's Vocabulary list, lib/vocab.js): {word: {"sound", "from": "dictionary" | "list", "source": the
    name to say, "alts", "several"}} -- the dictionary's own sound for that spelling where it has one, else a list of
    sounds' (look_up's `listed`); a word neither says is left out.  One request for the whole list."""
    L = languages.get_or_default(code)
    out = {}
    for word in list(dict.fromkeys(w for w in words if isinstance(w, str) and w.strip()))[:MAX_SOUNDS_ASKED]:
        r = look_up(code, word.strip(), variety=variety) or {}
        ws = r.get("words") or []
        if len(ws) != 1:
            continue
        w = ws[0]
        f = _fold(_bare(w.get("word") or "", L), L)
        got = None
        for h in w.get("hits") or ():
            sp = h.get("spoken") or {}
            if sp.get("sound_kind") == "spoken" and sp.get("sound"):
                got = sp["sound"]
            elif h.get("of_form"):
                got = h["of_form"]
            elif h.get("translit") and _fold(h.get("spelled") or h.get("headword") or "", L) == f:
                got = h["translit"]
            if got:
                break
        if got:
            out[word] = {"sound": got, "from": "dictionary", "source": "the dictionary", "alts": [], "several": False}
        elif w.get("listed"):
            x = w["listed"]
            out[word] = {"sound": x["sound"], "from": "list", "source": x["source"]["name"],
                         "alts": x.get("alts") or [], "several": bool(x.get("several"))}
    return out


def _listed_sounds(L, words):
    """A0.8.5 (more Persian sounds): THE ONE SEAM of a list of sounds (lib/soundlist.py).  Each word no hit gives its
    own sound (own_sound_of) carries `listed`, what the language's lists say of it ({"sound", "alts", "several",
    "source": {"key", "name"}, "stem", "pos"}), beside its hits and never in them: a list says how a word is said and
    nothing else, so a page says the sound, whose it is, and that there is no meaning in it.  Nothing where the
    language has no list installed."""
    try:
        import soundlist                                       # noqa: E402
        if not soundlist.installed_lists(L.code):
            return
        for w in words:
            word = _bare(w.get("word") or "", L)
            if not word or " " in word or own_sound_of(w, L):
                continue
            got = soundlist.listed(L.code, word)
            if got:
                w["listed"] = got
    except Exception:                                          # noqa: BLE001 -- a sound is a help, never a fault
        return


def _with_variety(c, raw, alts, V, from_model, initial):
    """One word of a text written in a variety (lib/languages.py with_variety):
    looked for with the variety's rules in its own dictionary, then with the
    same rules in the language's, the variety's hits first and marked.

    THE SAME RULES IN BOTH, because they are the variety's and the language's
    together (rules()): Egyptian بيكتب is ب + يكتب, and يكتب is in the standard
    dictionary, not in the Egyptian one, which has the words standard Arabic
    does not.  A hit both dictionaries have (the same headword and part of
    speech) is shown once, the variety's.
    """
    cv = _conn(V.key)
    own = _resolve(cv, raw, alts, V, from_model, initial) if cv is not None else []
    std = _resolve(c, raw, alts, V, from_model, initial)
    _said_in_variety(std, V)
    # said in the note every panel shows under a hit, old readers' included
    for w in own:
        for h in w.get("hits") or []:
            h["variety"] = V.variety_name
            h["note"] = V.variety_name + (("; " + h["note"]) if h.get("note") else "")
    if not own:
        return std
    if not std or [w["word"] for w in own] != [w["word"] for w in std]:
        return own if any(w.get("hits") for w in own) else std
    out = []
    for a, b in zip(own, std):
        if not a.get("hits"):
            out.append(b)
            continue
        have = {(h.get("headword"), h.get("pos")) for h in a["hits"]}
        merged = dict(a, hits=a["hits"] + [h for h in b.get("hits") or []
                                           if (h.get("headword"), h.get("pos")) not in have])
        merged["tried"] = a.get("tried", []) + [t for t in b.get("tried", []) if t not in a.get("tried", [])]
        out.append(merged)
    return out


def _said_in_variety(words, V):
    """The standard dictionary's romanisation of its hits, as the variety says
    those letters (translit.in_variety, lib/lang/ar.<v>.ipa.json): Egyptian
    قلب is ʾalb where the standard entry writes qalb.  Only the consonants a
    variety's file names are changed, and the standard romanisation is kept
    beside it (`standard_translit`) for anything that wants the dictionary's
    own.  The final case vowel and tanwīn go too, where the variety's file
    says `pausal` (kataba > katab, kitāban > kitāb: translit.pausal), read
    against the Arabic each string romanises -- the entry's headword for
    the entry's own sound, the word in the text for a form's -- and, for a
    form, against the entry's standard sound.  A variety with no such file,
    and every language without varieties, is left exactly as it was."""
    for w in words:
        for h in w.get("hits") or []:
            if h.get("variety"):
                continue
            was = h.get("translit") or ""
            pos, head, std_head = h.get("pos") or "", h.get("headword") or "", h.get("head_sound") or ""
            form = bool(h.get("of_form")) and was == h.get("of_form")
            for k in ("translit", "head_sound", "of_form"):
                if h.get(k):
                    as_form = k == "of_form" or (k == "translit" and form)
                    h[k] = translit.in_variety(V.key, h[k], pos,
                                               w.get("word") or "" if as_form else head,
                                               std_head if as_form else None)
            if h.get("translit") != was:
                h["standard_translit"] = was


# What ends a sentence, and what opens one, around a word of the chunk.
_STOPS = ".!?…:;"
_OPENS = "«“„‘‚\"'¿¡—–([-"
_CLOSES = "»”’\"')]"


def _starts(tokens):
    """For each word of the chunk: may it be the first word of a sentence?

    The first word of the chunk may (a chunk is cut from the sentence and
    very often begins it), and so may a word after a full stop, a question
    or a colon, or one that opens a quotation.  A capital anywhere else is
    the word's own.
    """
    out, prev = [], None
    for t in tokens:
        tail = prev.rstrip(_CLOSES) if prev is not None else ""
        out.append(prev is None or tail[-1:] in _STOPS or t[:1] in _OPENS
                   or not prev.strip(_OPENS))      # a dash on its own
        prev = t
    return out


def _by_use(code, words):
    """Where one written word reaches two different lemmas, put the one the
    language actually uses first.

    A dictionary cannot rank its own entries: it holds کشیدن and کشتن with
    equal confidence and prints whichever it met first.  A CORPUS can, and
    the ranking is a count rather than a judgement -- how many translated
    sentences hold each headword.  Nothing happens where no corpus is
    installed, and nothing happens to a word with one lemma, which is nearly
    all of them.
    """
    try:
        import corpus                                          # noqa: E402
    except ImportError:                                        # pragma: no cover
        return
    gloss = corpus.any_for(code)
    if not gloss:
        return
    need = {h["headword"] for w in words if len(w.get("hits") or []) > 1
            for h in w["hits"]}
    if not need:
        return
    n = corpus.counts(code, gloss, need)
    if not n:
        return
    settled = _twin_first(code) or ()      # the corpus is in simplified characters: it counts 后 and never 後
    for w in words:
        hits = w.get("hits") or []
        if len(hits) > 1 and w.get("word") not in settled:
            # A TIEBREAK AND NEVER AN OVERRIDE.  _hits_for already puts the
            # entry the word IS above the entries it merely inflects to, and
            # that rule outranks any count: بنده is a servant, and بستن (to
            # close) is commoner in every corpus, so sorting on the count
            # alone told a reader that بنده was two prefixes off `to close`.
            # So the count only orders hits that the dictionary had no reason
            # to separate, and it is stable inside that.
            #
            # "The entry the word IS" is `_tier` (see _hits_for), and was an
            # empty note.  The two agreed only by accident: Spanish hacer,
            # ser and poder are their own infinitives, so the verb carried a
            # note and the empty-note test put "a being" above "to be" and
            # "power" above "can"; جوان, keeping its ezafe row, sent "young"
            # below "a youth".
            hits.sort(key=lambda h: (h.get("_tier", 1 if h.get("note") else 0),
                                     -n.get(h["headword"], 0)))


def _explained(c, piece, L):
    """Could a rule of the language account for this piece at all?

    Not "did a rule find it" -- `_resolve` stops at the first route that
    resolves, and for an inflected form that is very often the surface one,
    because dictionaries list inflections too.  `して` is IN the form table,
    so it was found as written and the te-form rule that also explains it was
    never reached; the cut `して` + `ください` therefore looked like two
    coincidences and a correct reading was thrown away.  What the guard below
    wants to know is whether the language can ACCOUNT for the piece, which is
    a question about the rules and not about which route happened to win.
    """
    for form, _why, kind, _rule, _base in _routes(piece, L):
        if kind == "affix" and _known(c, form):
            return True
    return False


# A form row that says only "this is how that word can also be written" is
# not evidence that the string is a word where it was found.  Anything else
# -- a conjugation, a conditional, an imperative stem -- is.
_ONLY_A_SPELLING = ("", "another spelling", "canonical")


def _and_the_word(c, one, L):
    """A WORD FOUND AS WRITTEN THAT MAY ALSO BE ANOTHER WORD WITH AN ENDING: the other word is given too, on a page.
    Persian writes "a book", کتابی, as it writes کتابی "bookish", and "a job", کاری, as "you sow": found as written, the
    ending was never taken off, and the reader of "a job" was told of sowing alone.  Which endings: the affix rules
    that carry `and_the_word` (lib/lang/<code>.lookup.json):
      pos            the parts of speech the other word must be (a headword of its own, spelt so)
      rarer          not given where the word as written is this many times as common as it (ولی "but" is no ول)
      first_when     given FIRST where the word is no headword, only a form (of a verb), and the other is this many
                     times as common (کار before کشتن; داشتن stays before دار "gallows"), unless it is itself a plain
                     form of that verb (دادی "you gave" before داد "justice").
      first_after    the letters after which the ending is only a glide: the other word first, where the word as written
                     is no headword and no verb's form (آقای is آقا, not the old spelling آغا "eunuch"; خوای is "you want")
    Everywhere else the answers of today keep their place and it comes after them: measured on sentences of the public
    collections, a word that is a headword means itself three to four times as often.  A hit added so says `beside`.
    WITH AN ANALYZER it comes after every other (lookupassist.apply), and the sentence's reading is made without it
    (lookupunits._units, `alone`): a treebank's model calls many an adjective in -ی a noun (شهری "urban", جنسی "sexual")
    and its lemma would put شهر "city" first.  Read blind on 120 sentences, the right entry first: 74 so, 66 where the
    part of speech decided, 65 where the lemma did.  The counts are the sentence collection's (corpus.py); with none installed it is given, and last.  One more than MAX_HITS at most.
    For a page only (lookupboth.panel): the glossing engine and the packs' builder keep their own reading."""
    rs = sys.modules.get("resolve")
    if rs is None or not getattr(rs._ASKED, "panel", False) or getattr(rs._ASKED, "alone", False) or one.get("kind") != "surface":
        return one
    hits = one.get("hits") or []
    w = _bare(one.get("word") or "", L)
    if not hits or " " in w or any(h.get("spoken") for h in hits):
        return one
    for rule in rules(L).get("affixes") or ():
        how = rule.get("and_the_word")
        stem = _peel(w, rule) if how else None
        if not stem:
            continue
        have = {h.get("entry") for h in hits}
        found = [h for h in _hits_for(c, stem) if h.get("_tier") == T_IS and h.get("pos") in how["pos"]]
        if not found or any(h.get("entry") in have for h in found):
            continue                            # the dictionary's own rows say it already (مردی: مرد)
        n = _used(L.code, [stem, w] + [h["headword"] for h in hits])
        if n and n.get(w, 0) >= how["rarer"] * max(1, n.get(stem, 0)):
            continue
        tiers = [h.get("_tier", T_IS) for h in hits]
        forms = {h.get("entry") for h in _hits_for(c, stem) if h.get("_tier") == T_FORM}
        glide = stem.endswith(tuple(how.get("first_after") or ("\0",))) and not any(h.get("pos") == "verb" for h in hits)
        first = min(tiers) > T_IS and (glide or n.get(stem, 0) >= how["first_when"] * max(
            [1] + [n.get(h["headword"], 0) for h in hits]) and not any(h.get("entry") in forms for h in hits))
        found = [dict(h, note=rule.get("note") or "", beside=True, _tier=min(tiers) - 0.5 if first else max(tiers) + 1)
                 for h in found[:2]]
        one = dict(one, hits=(found + hits if first else hits + found)[:MAX_HITS + 1], tried=(one.get("tried") or []) + [stem])
    return one


def _used(code, words):
    """how often each word is met in the sentences installed for the language ({} where there are none)"""
    try:
        import corpus                                          # noqa: E402
    except ImportError:                                        # pragma: no cover
        return {}
    gloss = corpus.any_for(code)
    return corpus.counts(code, gloss, set(words)) if gloss else {}


def _stands(c, piece, L):
    """Is this piece a word HERE, or only a string somebody indexed?

    The difference between a cut worth showing and a coincidence.  `いさん`
    is in the dictionary four times and is a word none of them: every row is
    `another spelling` of a kanji noun read that way -- 遺産, 違算, 胃酸 --
    so it is a READING and never something written in a sentence.  `の`, two
    characters shorter and far commoner, has three entries under its own
    spelling, one of them the particle.  `ください` has none, but its rows
    say `imperative stem` of 下さる, which is a grammatical fact about the
    string and not a note about how to spell something else.

    So a piece stands if the dictionary has it under its own spelling, or
    ties it to a word by an inflection, or the language's own rules reach it.
    """
    for note, head in c.execute(
            "SELECT f.note, e.headword FROM form f JOIN entry e ON "
            "e.id = f.entry_id WHERE f.form = ? LIMIT 40", (piece,)):
        if head == piece:
            return True
        if (note or "").strip() not in _ONLY_A_SPELLING:
            return True
    return _explained(c, piece, L)


def _join_rule(L):
    """The language's `join_next`, as (the words, folded; the parts of speech
    the two must make together, empty for any), or None where it has none."""
    R = rules(L).get("join_next") or {}
    if isinstance(R, list):
        R = {"words": R}
    words = frozenset(_fold(w, L) for w in R.get("words") or () if w)
    return (words, frozenset(R.get("pos") or ())) if words else None


def _joined(c, raw, nxt, L, rule):
    """This word and the next looked up as ONE word, where this one is a
    word the language writes apart from the word it belongs to (`join_next`)
    -- or None where it is not one, and a word with no hits where the two
    together are nothing the rule allows.

    PERSIAN WRITES ITS VERB PREFIX APART as often as joined.  The joiner
    (ZWNJ) is what the spelling wants -- نمی‌سوزانند -- and a plain space is
    what a typewriter, an old printing and a good part of the Web give
    instead: 13 of the fixture book's 299 chunks have a نمی or می standing
    alone, and 191 of 1,500 Tatoeba sentences have 210.  Split at the
    space, می was "wine" (and a preposition, a conjunction and a name), نمی
    was نم "moisture" with an -i taken off, and the verb was looked for
    without its prefix: `کنم` is کردن and کندن (to dig), `می‌کنم` only
    کردن; `برد` is رفتن, بردن, بریدن and خواب رفتن, `می‌برد` only بردن.
    Joined, 11 of the 13 and 207 of the 210 are read as their verb.

    NOTHING BUT THE SPACE BETWEEN THEM.  `می،` is the wine and a comma, and
    a quotation opening on the next word is not the rest of this one.

    WHAT THE TWO MAKE MUST BE WHAT THE RULE SAYS (`pos`), and the routes
    are walked until something of it is found.  می is a prefix rule of its
    own, so ANY word of the dictionary was found again behind it: `می ناب`
    (pure wine) came back as ناب, the fixture's `با هَم می سوزانَد` as
    سوزان "burning" and Tatoeba's `نمی یاد` as یاد "memory", each "found" by
    taking a verb prefix off something that is not a verb.  The same
    filter drops what only shares the spelling -- `می زد` is زدن, not also
    میزد, a banquet -- and walking on past a route that finds nothing of it
    is what reaches دانستن under the phrase page نمی‌دانم ("I don't know",
    where the word written with the joiner stops).
    """
    words, pos = rule
    a, b = _bare(raw, L), _bare(nxt, L)
    if not a or not b or _fold(a, L) not in words:
        return None
    if not (_keeps(raw[-1]) and _keeps(nxt[0])):
        return None
    whole = a + "\u200c" + b
    word = "%s %s" % (raw, nxt)
    tried = []
    for rt in _routes(whole, L):
        tried.append(rt.form)
        hits = [h for h in _route_hits(c, rt.form, rt.rule)
                if not pos or (h.get("pos") or "") in pos]
        if hits:
            return {"word": word, "hits": hits, "tried": tried, "kind": rt.kind,
                    "via": "as one word (%s)%s" % (
                        whole, "" if rt.how == "as written" else ", " + rt.how)}
    return {"word": word, "hits": [], "via": "", "tried": tried, "kind": ""}


def _only_spellings(hits, L):
    """Is everything the whole word found a page that only spells two words
    as one -- a contraction, a phrase -- by the language's `also_peel`?"""
    R = rules(L).get("also_peel") or {}
    pos = set(R.get("pos") or ())
    has = tuple(R.get("note_has") or ())
    if not (pos or has):
        return False
    return all((h.get("pos") in pos)
               or any(x in (h.get("note") or "") for x in has) for h in hits)


def _route_hits(c, form, rule, geminate=False):
    """Apply optional grammatical guards to one affix route's dictionary hits.

    The Persian colloquial copula -e is a nominal/adjectival ending. Merely
    sharing the remaining letters with a verb, a name or a preposition is
    insufficient evidence that the dictionary recognises this form.
    """
    rule = rule or {}
    hits = _hits_for(c, form, rule.get("prefer") or (), geminate)
    return [h for h in hits if pos_allowed(rule, h.get("pos"))]


def pos_allowed(rule, pos):
    """Does an affix rule allow an entry of this part of speech?  A rule that names none allows every one.  The one
    check: lookup's routes here, lib/resolve.py's peel through every dictionary of the language."""
    want = (rule or {}).get("pos") or ()
    return not want or pos in want


_IN_RESOLVER = threading.local()


def _by_resolver(c, raw, w, L):
    """ONE WORD THROUGH THE NEW LOOKUP (a0.8.7, the owner's ruling of 12-26): where resolve.panel_new says a page's
    answer takes it, the word is brought to its entries of this dictionary by lib/resolve.py (find, the engine source
    alone), in the order of its steps, each hit drawn as ever (_hits_for: by the word as written where that names the entry, so its
    form's note stays, else by the entry's headword).  None: the established reading below, untouched -- always for
    the glossing engine and the builder, for a variety, for a language with no new lookup data, and inside the
    resolver's own look-ups (its spoken step asks look_up: never twice through here)."""
    rs = sys.modules.get("resolve")           # the cheap test first: the thread's page flag (lookupboth.panel), and
    if rs is None or not getattr(rs._ASKED, "panel", False):   # no page (the engine, the builder): nothing more
        return None
    if getattr(_IN_RESOLVER, "on", False) or getattr(L, "variety", None):
        return None
    try:
        import resolve
        import lookupboth
        if not (lookupboth.has_new(L.code) and resolve.panel_new(L.code)):
            return None
        _IN_RESOLVER.on = True
        try:
            cands = [cd for cd in resolve.find(L.code, w, sources=[L.code]) if cd.get("source") == L.code]
        finally:
            _IN_RESOLVER.on = False
    except Exception:           # noqa: BLE001  the new lookup may cost its answer, never the page's
        return None
    ids = []
    for cd in cands:
        if cd.get("id") not in ids:
            ids.append(cd.get("id"))
    hits, seen = [], set()
    for form in [w] + [cd.get("headword") or "" for cd in cands]:
        if len(seen) == len(ids) or not form:
            break
        for h in _hits_for(c, form):
            if h.get("entry") in ids and h["entry"] not in seen:
                seen.add(h["entry"])
                hits.append(h)
    hits.sort(key=lambda h: ids.index(h["entry"]))
    # the corpus's count (_by_use, after this) orders what the new lookup reached by one step (onu: o before on, two
    # form rows) and never lifts a later step's entry over an earlier one's (گفتن, the word itself, before گفته): the
    # step leads the hit's own tier, which was measured against whatever form drew the hit
    step, n, last = {}, -1, None
    for cd in cands:
        now = ((cd.get("how") or [{}])[0] or {}).get("step")
        if cd.get("id") not in step:
            n, last = n + (n < 0 or now != last), now
            step[cd.get("id")] = n
    for h in hits:
        h["_tier"] = 100 * step[h["entry"]] + h.get("_tier", 0)
    how = (cands[0].get("how") or [{}])[0] if cands else {}
    via = "" if not how or how.get("step") == "as-written" else (how.get("detail") or how.get("step") or "")
    return [{"word": raw, "hits": hits, "via": via, "tried": [w], "kind": "", "_rule": None}]


def _resolve(c, raw, alts, L, from_model, initial=False):
    """One piece of the text, looked up: itself, then the spellings offered
    with it, and only then -- for a piece a model proposed and nothing
    matched -- cut again by the offline reading.

    That last fallback is why a better segmentation cannot make things
    worse.  A model asked to read `住んでいました` may hand it back whole,
    which is a defensible word and a dictionary entry nowhere; the offline
    cut has `住んで` and `いました` and resolves both.  So the model's reading
    is preferred where it lands and the old one still catches it where it
    does not.

    `initial` says the word may open a sentence (see `_starts`), which is
    what a capital there may mean and nothing else does.
    """
    w = _bare(raw, L)
    if not w:
        return []
    got = _by_resolver(c, raw, w, L)          # the new lookup, where a page's answer is to take it (resolve.panel_new)
    if got is not None:
        return got
    hits, tried, via, kind = [], [], "", ""
    # the rule the answering route took an affix off with: the spoken pass (lib/spoken.py) reads it, to tell a
    # guess of one letter from an ending the language knows (taken off the answer again by look_up)
    used = None
    routes = _routes(w, L)
    for n, rt in enumerate(routes):
        tried.append(rt.form)
        found = _route_hits(c, rt.form, rt.rule, "\u0651" in w and "\u0651" not in rt.form)
        if not found:
            continue
        hits, via, kind, used = found, rt.how, rt.kind, rt.rule
        later = routes[n + 1:]
        # A CAPITAL THAT OPENS A SENTENCE IS NOT A NAME'S.  `Seppe la
        # verità` answered with the name Seppe alone and never with sapere,
        # whose past `seppe` is what the sentence says -- the word was found
        # as written, and the lower case was never asked.  Where everything
        # the capital found is a name, the lower case is asked too, and its
        # answer is taken if it has anything that is not -- with the name
        # after it, even past the four: `Bill will win` is a name, and the
        # lower case's four answers were all the bill, so a name kept only
        # "where there is room" was a name lost.  One past the four, not
        # every name: `Vale` is four clippings (Valentino, Valeria...).
        if (initial and rt.base == "as written" and w[:1].isupper()
                and all(h["pos"] == "name" for h in found)):
            for low in later:
                if low.base == "as written":
                    continue
                tried.append(low.form)
                more = _route_hits(c, low.form, low.rule)
                if more and not all(h["pos"] == "name" for h in more):
                    have = {h["entry"] for h in more}
                    for h in found:
                        if h["entry"] not in have and len(more) <= MAX_HITS:
                            h["_tier"] = max(h.get("_tier", 0), T_CASE)
                            more.append(h)
                    hits, via, kind, used = more, low.how, low.kind, low.rule
                    break
        # A WORD THAT IS ONLY TWO WORDS WRITTEN AS ONE is taken apart as
        # well, where the language says which pages those are (`also_peel`).
        # Wiktionary has n'avait and n'ai as pages of their own -- pointers
        # at ne -- and j'ai as a phrase, so the elided pronoun's rule never
        # ran: a word found as written is not looked for again, and avoir,
        # the word a reader of n'avait needs, was never among the answers.
        elif rt.kind == "surface" and _only_spellings(found, L):
            for part in later:
                # the word written onto the front, and nothing else: an
                # Italian enclitic rule read the name Natale as nata + -le
                if part.kind != "affix" or not (part.rule or {}).get("prefix"):
                    continue
                tried.append(part.form)
                more = _route_hits(c, part.form, part.rule)
                if more:
                    # the whole word's pages first, as the text writes it
                    # (n'avait: ne, then avoir) -- except a capital's lower
                    # case, which is not the word at all: dell'acqua's water
                    # comes before the surname Dell'Acqua
                    have = {h["entry"] for h in found}
                    ahead = [h for h in found if h.get("_tier", 0) < T_CASE]
                    after = [h for h in found if h.get("_tier", 0) >= T_CASE]
                    hits = (ahead[:MAX_HITS - 1]
                            + [h for h in more if h["entry"] not in have]
                            + after)[:MAX_HITS]
                    via = "as it stands, and %s" % part.how
                    break
        if L.script == "devanagari" and any(_nuqtaless(h) for h in hits):
            # AN ENTRY THAT ONLY POINTS AT THE NUQTA'S SPELLING (लायक: "nuqtaless form of लायक़") is that spelling's
            # entry: it comes first, before a homograph the source keeps (लायक "bringing", obsolete)
            for low in later:
                if not low.how.startswith("with the nuqta"):
                    continue
                tried.append(low.form)
                more = _route_hits(c, low.form, low.rule)
                if more:
                    have = {h["entry"] for h in more}
                    hits = (more + [h for h in hits if not _nuqtaless(h) and h["entry"] not in have])[:MAX_HITS]
                    via = "%s, %s" % (via, low.how)
                    break
        break
    if not hits:
        # the spellings the model offered: `おじいさん` is in no dictionary
        # and `お爺さん` is, and a reader told the second has been told
        # something true about the first
        for alt in alts:
            a = _bare(alt, L)
            if not a or a == w:
                continue
            for form, why, k, rule, _base in _routes(a, L):
                tried.append(form)
                found = _route_hits(c, form, rule)
                if found:
                    hits, kind, used = found, k, rule
                    via = ("under %s" % alt if why == "as written"
                           else "under %s (%s)" % (alt, why))
                    break
            if hits:
                break
    mine = [{"word": raw, "hits": hits, "via": via, "tried": tried,
             "kind": kind, "_rule": used}]
    if hits or not from_model or L.spaced:
        return mine

    # A word the model read that the dictionary does not have.  The offline
    # cut may still know something -- but it may equally invent something,
    # and telling the two apart is the whole difficulty here:
    #
    #   住んでいました  cuts as 住んで + いました, and 住んで resolves BECAUSE
    #                  the language's own rule takes the te-form off.  The
    #                  cut is accounted for; take it.
    #   おじいさん      cuts as おじ + いさん, both of which happen to be
    #                  strings in the dictionary and neither of which is a
    #                  word here.  A reader is then told a grandfather is an
    #                  inheritance.  Nothing accounts for that cut; leave the
    #                  word as the model read it, unfound and honest.
    #
    # The question is whether a rule COULD explain a piece, not whether one
    # did the finding -- see `_explained`.  Asking the narrower question cost
    # してください, 待っている and 書いてある, all three of which the offline
    # cut had right and the model, reading them whole, then lost.
    #
    # So the fallback is allowed only when the language can EXPLAIN at least
    # one piece of it -- when some sub-piece resolved through an affix rule
    # rather than by being, coincidentally, a string somebody indexed.
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", w):
        return mine             # a Latin word in an unspaced text is a word, never its letters (Tim: no T, i, m)
    parts = _greedy(c, w, L)
    if len(parts) <= 1:
        return mine
    sub = []
    for part in parts:
        sub.extend(_resolve(c, part, [], L, False))
    if not sub or not all(x["hits"] for x in sub):
        return mine
    # EVERY piece has to be a word, not just one of them.  Asking whether
    # ANY piece came through an affix rule was a proxy for "the cut is not
    # invented", and it misfired both ways: it threw away 子供 + の and
    # 日本 + の, where both halves are plainly words, and it accepted
    # することができます as するこ + とが + できます, which reads 𣑑子.  Asking
    # of each piece whether it is a word here keeps the first two and
    # refuses the third, and still refuses おじ + いさん.
    if not all(_stands(c, x["word"], L) for x in sub):
        return mine
    return sub


# ------------------------------------------------------ a word in its sentence
# (a0.8.5; docs/words.md "A compound in a sentence")

# A COMPOUND IS OFFERED ONLY WHERE IT STANDS.  A conjugation table's cell that lost its first word (اندازه گرفتن's
# first-person past written bare, گرفتم: 39 of the 927 two-word verbs of a Persian Wiktionary extract have one)
# makes the one word a form of the whole expression, so گرفتم alone listed "to measure" in a sentence about a call.
# Read with its sentence, an entry of several words reached through ONE of them is kept only where its other words
# stand in that sentence too: a rule at reading time, beside the auxiliary's (_hits_for), so that no dictionary has
# to be fetched again.  With no sentence (the dictionary's own search box) nothing changes.
RULE_COMPOUND_IN_SENTENCE = True
AROUND_RUN = 4              # a run of two to four written words, the tapped one among them
AROUND_APART = 4            # a verb's pieces apart: at most this many words between them (rufe … an)


def _spans(sentence, L):
    """The written words of a sentence with their places: [(word as written, at, len)], the punctuation around each
    taken off (`گرفتم.` is گرفتم at its own place)."""
    out, start = [], 0
    for raw in L.split_words(sentence):
        at = sentence.find(raw, start)
        if at < 0:
            continue
        start = at + len(raw)
        w = _bare(raw, L)
        if not w:
            continue
        out.append((w, at + raw.find(w), len(w)))
    return out


def _run_forms(words, L, rule):
    """How a run of written words may stand in the dictionary's form table: as written with spaces, with the first
    word's capital gone, and with a prefix the language writes apart joined to its word by the joiner (`می کنم` is
    `می‌کنم`: `join_next`)."""
    forms = [" ".join(words)]
    if rule:
        joined, i = [], 0
        while i < len(words):
            if i + 1 < len(words) and _fold(words[i], L) in rule[0]:
                joined.append(words[i] + "‌" + words[i + 1])
                i += 2
            else:
                joined.append(words[i])
                i += 1
        if len(joined) > 1:
            forms.append(" ".join(joined))
    lower = [f[:1].lower() + f[1:] for f in forms]
    out = []
    for f in forms + lower:
        if f not in out:
            out.append(f)
    return out


def around(code, sentence, at, length=0):
    """WHICH ENTRIES OF SEVERAL WORDS STAND HERE, AROUND THIS WORD (parts E3 and G): the tapped word is the written
    word of `sentence` at `at` (a character offset; `length` its length, 0 for the word that holds `at`).  Each run
    of two to four written words that holds it, looked up as ONE form -- تماس گرفتم is a form row of تماس گرفتن --
    and, for a verb whose pieces stand apart, the word with another word at most AROUND_APART words away (`rufe …
    an`, a form row of anrufen).  The Words door and the readers' help share it; it imports no analyzer.

    -> [{"head", "pos", "hit": the dictionary's hit (_hit), "pieces": [[at, len], ...] the run's words in the
         sentence, "words": [their text]}], the longest run first, one per entry; [] for a language with no
    dictionary, no sentence, or no written word at that place.

    AN UNSPACED LANGUAGE (Japanese, Chinese) has no written words to run: the page's cutter (Intl.Segmenter) gives
    電話 / を / かけ / た where the dictionary holds 電話をかける as one entry.  There the dictionary's own segmenting
    of the sentence (look_up) is read, and the segment that covers the tapped word, where it is longer than it, is the
    entry standing there."""
    c = _conn(code)
    if c is None or not sentence:
        return []
    L = languages.get_or_default(code)
    sentence = unicodedata.normalize("NFC", sentence)
    if not L.spaced:
        return _around_unspaced(code, sentence, at, length)
    spans = _spans(sentence, L)
    me = next((i for i, (_w, a, n) in enumerate(spans) if a <= at < a + max(n, 1)), None)
    if me is None:
        return []
    rule = _join_rule(L)
    cands = []
    for size in range(AROUND_RUN, 1, -1):
        for first in range(me - size + 1, me + 1):
            if first < 0 or first + size > len(spans):
                continue
            cands.append((list(range(first, first + size)), False))
    for other in range(max(0, me - AROUND_APART - 1), min(len(spans), me + AROUND_APART + 2)):
        if abs(other - me) > 1:
            cands.append((sorted((me, other)), True))
    out, seen = [], set()
    for idx, apart in cands:
        words = [spans[i][0] for i in idx]
        for form in _run_forms(words, L, rule):
            for h in _hits_for(c, form):
                if h["entry"] in seen:
                    continue
                verb = (h.get("pos") or "") == "verb"
                if apart and not verb:
                    continue          # only a verb stands apart from its piece (the separable verbs)
                if " " not in (h.get("headword") or "") and not verb:
                    continue          # a page that only spells the run as one word (a contraction) is no compound
                seen.add(h["entry"])
                h.pop("_tier", None)
                out.append({"head": h["headword"], "pos": h.get("pos") or "", "hit": h,
                            "pieces": [[spans[i][1], spans[i][2]] for i in idx], "words": words})
    return out


def in_context(code, result, text, sentence):
    """A CHUNK'S LOOK-UP READ IN ITS SENTENCE (part G: a book's and a video's reading help, the gloss editor's
    sidebar, the Words door after the answer -- all through serve.py _lookup_answer): look_up's `result` for `text`
    (a chunk, or one word), changed in place --
    - each word's hits lose an entry of several words whose other words are not in `sentence` (in_sentence);
    - each word gains `compounds`: the entries of several words standing around it in the sentence (around), each
      {"head", "pos", "hit", "pieces": [[at, len]] in the sentence, "words"}, for a reader to show first.
    Nothing where no sentence was sent (the dictionary's own search box), or the chunk is not found in it."""
    if not result or not sentence:
        return result
    L = languages.get_or_default(code)
    sentence = unicodedata.normalize("NFC", sentence)
    text = unicodedata.normalize("NFC", text or "")
    _own_script_first(L.code, result.get("words"), sentence)
    base = sentence.find(text) if text else -1
    start = 0
    for w in result.get("words") or ():
        word = w.get("word") or ""
        if w.get("hits"):
            w["hits"] = in_sentence(code, w["hits"], sentence, word)
        if base < 0 or not L.spaced or not word:
            continue
        k = text.find(word, start)
        if k < 0:
            continue
        start = k + len(word)
        found = around(code, sentence, base + k, len(word))
        if found:
            w["compounds"] = found
    return result


def entry_of(code, headword):
    """The dictionary's hit for an entry named by its headword (the compound the pack marked, for its sound and part
    of speech), or None."""
    c = _conn(code)
    if c is None or not headword:
        return None
    headword = unicodedata.normalize("NFC", headword)
    for h in _hits_for(c, headword):
        if h.get("headword") == headword:
            h.pop("_tier", None)
            return h
    return None


def _around_unspaced(code, sentence, at, length):
    res = look_up(code, sentence) or {}
    out, start = [], 0
    for w in res.get("words") or ():
        word = w.get("word") or ""
        k = sentence.find(word, start) if word else -1
        if k < 0:
            continue
        start = k + len(word)
        if not (k <= at < k + len(word)) or len(word) <= max(length, 1) or not w.get("hits"):
            continue
        for h in w["hits"][:MAX_HITS]:
            out.append({"head": h["headword"], "pos": h.get("pos") or "", "hit": h, "pieces": [[k, len(word)]],
                        "words": [word]})
    return out


def in_sentence(code, hits, sentence, word=""):
    """RULE_COMPOUND_IN_SENTENCE on one word's hits (look_up's, or a caller's): an entry of several words reached
    through the tapped `word` is dropped where its OTHER words do not stand in `sentence` -- every word of the
    headword but one (the one `word` stands for) found among the sentence's other words, as written or as a form of
    itself (avere bisogno in «ho bisogno»).  A hit of one word, and every hit when no sentence is given, stays."""
    if not RULE_COMPOUND_IN_SENTENCE or not sentence or not hits:
        return hits
    L = languages.get_or_default(code)
    if not L.spaced:
        return hits
    c = _conn(code)
    toks = [_fold(w, L) for w, _a, _n in _spans(unicodedata.normalize("NFC", sentence), L)]
    me = _fold(_bare(unicodedata.normalize("NFC", word or ""), L), L)
    if me in toks:
        toks.remove(me)               # the tapped word stands for one piece, never for two
    toks = set(toks)
    keep = []
    for h in hits:
        parts = [_fold(p, L) for p in (h.get("headword") or "").split()]
        if len(parts) < 2 or " " in (word or "").strip():
            keep.append(h)
            continue
        missing = 0
        for p in parts:
            if p in toks:
                continue
            if c is not None and any(_fold(r[0], L) in toks for r in c.execute(
                    "SELECT f.form FROM form f JOIN entry e ON e.id = f.entry_id WHERE e.headword = ?", (p,))):
                continue
            missing += 1
        if missing <= 1:
            keep.append(h)
    return keep


# ------------------------------------------------------------------- writing
def _table_rows(code, sql, args):
    """Rows of a table a dictionary may not have (one built before a0.8.0
    has no `example` or `topic`): [] then, and for a language with no
    dictionary."""
    c = _conn(code)
    if c is None:
        return []
    try:
        return c.execute(sql, args).fetchall()
    except sqlite3.OperationalError:
        return []


def examples(code, entry_id):
    """The examples the dictionary keeps for one entry, each with its
    translation: [{"sense", "text", "trans", "ref"}] in the source's order,
    `sense` the 0-based line of the entry's senses.  [] for a dictionary
    built before a0.8.0 -- rebuilding it adds them."""
    return [{"sense": r[0], "text": r[1], "trans": r[2], "ref": r[3]}
            for r in _table_rows(code, "SELECT sense, text, trans, ref FROM example "
                                 "WHERE entry_id = ? ORDER BY rowid", (entry_id,))]


def topics(code, entry_id):
    """What one entry's senses are about: [{"sense", "topic"}], the source's
    own labels.  [] for a dictionary built before a0.8.0."""
    return [{"sense": r[0], "topic": r[1]}
            for r in _table_rows(code, "SELECT sense, topic FROM topic "
                                 "WHERE entry_id = ? ORDER BY rowid", (entry_id,))]


def translations(code, entry_id, lang=None):
    """One entry's translation tables: [{"line", "heading", "sense", "lang",
    "word", "roman", "tags"}] in the page's order, `lang` one language's only.  []
    for a dictionary built before them (rebuilding it adds them) and for a
    language whose extract has none."""
    q = "SELECT line, heading, sense, lang, word, roman, tags FROM translation WHERE entry_id = ?"
    args = (entry_id,)
    if lang:
        q += " AND lang = ?"
        args += (lang,)
    return [{"line": r[0], "heading": r[1], "sense": r[2], "lang": r[3], "word": r[4], "roman": r[5],
             "tags": r[6]}
            for r in _table_rows(code, q + " ORDER BY rowid", args)]


def _with_twins(c, word, rows):
    """headwords()'s rows with the traditional pages a simplified word writes (twin_entries): before its own page
    where its common word is there (`twin_first`), after it elsewhere; the rest of the rows last, and the first four
    never one headword's alone, since that is as far as a caller reads."""
    twins = twin_entries(c, word)
    if not twins:
        return rows
    lead = word in (_twin_first(_code_of(c)) or ())
    full = [(r[0], r[1], r[2], r[3], "Simplified-Chinese") for r in c.execute(
        "SELECT id, headword, pos, sense FROM entry WHERE id IN (%s)" % ",".join("?" * len(twins)), list(twins))]
    linked = {r[0] for r in rows}
    size, of = {r[0]: len((r[3] or "").split("\n")) for r in full}, collections.Counter()
    for r in full:
        of[r[1]] += size[r[0]]
    full.sort(key=lambda r: (-of[r[1]], r[1], r[0] not in linked, -size[r[0]], r[0]))
    own = [r for r in rows if r[1] == word and r[0] not in twins]
    rest = [r for r in rows if r[1] != word and r[0] not in twins]
    out = (full + own if lead else own + full) + rest
    head = {r[0]: r[1] for r in out}
    top = _each_head_once([r[0] for r in out], head.get, MAX_HITS)
    return [r for r in out if r[0] in top] + [r for r in out if r[0] not in top]


def headwords(code, word):
    """The entries a FOLDED surface form belongs to, through the form table
    alone: [{"entry", "headword", "pos", "senses", "note"}], by entry, the
    entry itself first where the word is a headword.  `senses` is every line
    of entry.sense in the source's order (unranked and uncut, so that a
    line's index is what examples() and topics() call it); `note` the form
    row's ("plural", "" for the headword itself).

    Not look_up: no affix rules, no guessing.  This is what a word list is
    grouped by (lib/wordpack.py: `cani` and `cane` under one headword), and a
    form the dictionary does not list is not grouped."""
    c = _conn(code)
    if c is None or not word:
        return []
    q = ("SELECT e.id, e.headword, e.pos, e.sense, f.note FROM form f "
         "JOIN entry e ON e.id = f.entry_id WHERE f.form = ? "
         "ORDER BY (f.note = '') DESC, e.id")
    rows = _with_twins(c, word, c.execute(q, (word,)).fetchall())
    if not rows:
        # THE TEXT'S MARKS, only once the spelling as written found nothing (text_marks below)
        L = languages.get_or_default(code)
        tries = text_marks_off(L, word)
        if _has_seats(L):
            # then the hamza's seats, as look_up tries them (hamza_seats), on the word and on it with its marks off
            tries += [v for w in [word] + tries for v, _why in hamza_seats(w, word)]
        for w in dict.fromkeys(tries):
            rows = c.execute(q, (w,)).fetchall()
            if rows:
                break
    out, seen = [], set()
    for r in rows:
        if r[0] in seen:
            continue
        seen.add(r[0])
        out.append({"entry": r[0], "headword": r[1] or "", "pos": r[2] or "",
                    "senses": [x for x in (r[3] or "").split("\n")],
                    "note": r[4] or ""})
    return out


_TEXT_MARKED = {}


def _has_seats(L):
    return L.code == "ar" or L.key.startswith("ar")


def hamza_seats(w, written=None):
    """THE HAMZA WRITTEN WITHOUT IT, both ways, for one spelling `w` of an Arabic word: الامي is الأمي, الا is إلا
    (the dictionary has the seat), and a seat the dictionary leaves off (أيضا where only ايضا is a page) is tried
    bare.  The text's own vowel on the alef (in `written`, the word as the text has it) orders the seats: a fatha
    is no إ, a kasra is إ first (الاَباء is الآباء, never إباء).  A word opening ال is read with the article first
    and then as a word of its own (اَلاف is آلاف, the madda's thousands: no article there).  -> [(spelling, why)]."""
    m = re.search("ا([\u064e\u0650])", written or w)
    seats = ("أ", "آ", "إ") if m and m.group(1) == "\u064e" else ("إ", "أ", "آ") if m else ("أ", "إ", "آ")
    out = []
    for pre in (("ال", "") if w.startswith("ال") and len(w) > 3 else ("",)):
        rest = w[len(pre):]
        if rest[:1] == "ا":
            for seat in seats:      # (الاباء: الآباء, the madda too)
                out.append((pre + seat + rest[1:], "with the hamza the dictionary writes"))
        elif rest[:1] in "أإآ":
            out.append((pre + "ا" + rest[1:], "without the hamza"))
    return out


def text_marks_off(code, word):
    """The spellings of a text word with the marks its text may carry and its dictionary's headwords need not, in
    order, without the word itself: what headwords() tries once the spelling as written finds nothing, never
    before.  The language's part is data, `"text_marks"` in lib/lang/<code>.lookup.json:
        "drop":    a character class taken out (Arabic and Persian: the harakat, the dagger alef, the tatweel;
                   Devanagari: the nukta);
        "map":     {letter: letter} put in place (Turkish â î û: a, i, u);
        "restore": true -- the dictionary's own marked spellings of the bare form are tried after it (a Hindi
                   text's फैशन is the dictionary's फ़ैशन): made once from the form table, so only for a mark the
                   table carries rarely (the nukta), never the harakat.
    A language whose file says nothing gets nothing."""
    L = code if isinstance(code, languages.Lang) else languages.get_or_default(code)
    spec = rules(L).get("text_marks") or {}
    if not spec or not word:
        return []
    w = word
    if spec.get("drop"):
        w = re.sub(spec["drop"], "", w)
    for a, b in (spec.get("map") or {}).items():
        w = w.replace(a, b)
    out = [w] if w and w != word else []
    if spec.get("restore") and spec.get("drop"):
        for v in _marked_spellings(L, spec["drop"]).get(w or word, ()):
            if v != word and v not in out:
                out.append(v)
    return out


def _marked_spellings(L, drop):
    """{a spelling with `drop`'s marks out: the dictionary's spellings with them}, made once per language and made
    again when its dictionary file changes (its path and stamp are kept beside the table)."""
    path = path_for(L.code)
    seen = (path, _stamp(path), drop)   # a dictionary fetched again while the server runs is read again
    have = _TEXT_MARKED.get(L.key)
    got = have[1] if have and have[0] == seen else None
    if got is None:
        got = collections.defaultdict(list)
        c = _conn(L.code)
        rx = re.compile(drop)
        if c is not None:
            for (w,) in c.execute("SELECT form FROM form UNION SELECT headword FROM entry"):
                if w and rx.search(w):
                    k = rx.sub("", w)
                    if w not in got[k]:
                        got[k].append(w)
        got = dict(got)
        _TEXT_MARKED[L.key] = (seen, got)
    return got


def create(path):
    """A new, empty dictionary at `path`.  Used by getdict.py and by the
    tests, which build a small one rather than download 35 MB."""
    d = os.path.dirname(os.path.abspath(path))
    if d:
        os.makedirs(d, exist_ok=True)
    if os.path.exists(path):
        os.unlink(path)
    c = sqlite3.connect(path)
    c.executescript(SCHEMA)
    return c


def _cli(argv):
    """`python3 lib/lookup.py <code> <text>` -- what a reader would be shown.

    Reads and never writes, like texwrite.py's own command line: it is the
    quickest way to see whether a dictionary is installed and what it knows.
    """
    if len(argv) < 2:
        print("usage: lookup.py <language code> [text]")
        print("")
        for L in languages.LANGS.values():
            m = about(L.code)
            print("  %-3s %-9s %s" % (
                L.code, L.name,
                ("%s entries, %s" % (m.get("entries", "?"), m.get("source", "?")))
                if m else "no dictionary installed"))
        return 0
    code = argv[1]
    if not available(code):
        print("no dict/%s.db -- build one with: python3 lib/getdict.py %s"
              % (languages.get_or_default(code).code, code))
        return 1
    if len(argv) < 3:
        m = about(code)
        print(json.dumps(m, ensure_ascii=False, indent=2))
        return 0
    r = look_up(code, " ".join(argv[2:]))
    print("%s, %s" % (r["source"].get("source", "?"), r["source"].get("licence", "?")))
    for w in r["words"]:
        print("\n%s" % w["word"])
        if not w["hits"]:
            print("    (nothing; tried %s)" % ", ".join(w["tried"]))
        for h in w["hits"]:
            head = h["headword"] + (" %s" % h["translit"] if h["translit"] else "")
            print("    %s%s%s" % (head,
                                  "  [%s]" % h["pos"] if h["pos"] else "",
                                  "  — %s" % h["note"] if h["note"] else ""))
            for s in h["senses"]:
                print("        %s" % s)
        if w["via"] and w["via"] != "as written":
            print("    found %s" % w["via"])
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv))
