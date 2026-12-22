#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE COMPILED LEXICON (workstream C; docs/glossing.md "The compiled lexicon").

One SQLite file per language and learner's language, lexicon/<key>-<gloss>.db, made on the computer and never
synced.  A word (or a unit) is compiled the first time a book, a video or a pack needs it, and kept: for each sense of
the language's own dictionary and of the bilingual one, its equivalents in the learner's language, each with every
source that gave it (`proof`), in the brief's order of trust.

a0.8.7 turn A: the schema and the signatures.  The compiling is built after the `dict` lane's own dictionaries.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages                                                # noqa: E402

LEXICON_DIR = os.path.join(ROOT, "lexicon")
# RAISE IT when the shape changes so that the Parseh before would read a lexicon wrong.
LEXICON_FORMAT = 1
# RAISE IT when compiling changes: a word compiled under other rules is compiled again when next asked.
RULES = 1

# The order of trust (the brief's C): an equivalent's `trust` is the best of its proofs.
TRUST = {"human": 1, "en-tables": 2, "bilingual": 3, "definition": 4, "roundtrip": 5, "model": 6}
# Trust 7 is the translator's rendering of a definition: an `explanation`, never an equivalent.
KINDS = ("word", "idiom", "compound-verb", "split-verb", "phrase", "proverb")
ORIGINS = ("own", "bilingual", "pack")

SCHEMA = """
PRAGMA journal_mode = WAL;
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
-- A WORD OR A UNIT, by its folded headword.  `parts`: a unit's folded lemmas joined by one space ('' for a word).
-- `compiled`: the sources' stamp it was compiled with (meta 'sources'), '' while only named.
CREATE TABLE head (
  id       INTEGER PRIMARY KEY,
  text     TEXT NOT NULL,
  folded   TEXT NOT NULL,
  kind     TEXT NOT NULL DEFAULT 'word',
  pos      TEXT NOT NULL DEFAULT '',
  parts    TEXT NOT NULL DEFAULT '',
  compiled TEXT NOT NULL DEFAULT ''
);
CREATE INDEX head_ix ON head(folded);
CREATE INDEX head_parts_ix ON head(parts) WHERE parts != '';
-- A SENSE, from the language's own dictionary or the bilingual one (or a pack's earned meaning).  `entry`, `line`:
-- where in that dictionary.  `gov`: what it governs.  `seen`: corpus sentences put with it; `share` its share of them.
CREATE TABLE sense (
  id         INTEGER PRIMARY KEY,
  head_id    INTEGER NOT NULL,
  n          INTEGER NOT NULL,
  origin     TEXT NOT NULL,
  entry      TEXT NOT NULL DEFAULT '',
  line       INTEGER NOT NULL DEFAULT -1,
  pos        TEXT NOT NULL DEFAULT '',
  definition TEXT NOT NULL DEFAULT '',
  labels     TEXT NOT NULL DEFAULT '',
  gov        TEXT NOT NULL DEFAULT '',
  seen       INTEGER NOT NULL DEFAULT 0,
  share      REAL NOT NULL DEFAULT 0
);
CREATE INDEX sense_ix ON sense(head_id);
CREATE TABLE example (sense_id INTEGER NOT NULL, text TEXT NOT NULL, trans TEXT NOT NULL DEFAULT '');
CREATE INDEX example_ix ON example(sense_id);
CREATE TABLE synonym (sense_id INTEGER NOT NULL, word TEXT NOT NULL);
CREATE INDEX synonym_ix ON synonym(sense_id);
-- AN EQUIVALENT in the learner's language.  `trust`: the best of its proofs (TRUST); `agree`: how many kinds gave it.
CREATE TABLE equivalent (
  id       INTEGER PRIMARY KEY,
  sense_id INTEGER NOT NULL,
  text     TEXT NOT NULL,
  rank     INTEGER NOT NULL,
  trust    INTEGER NOT NULL,
  agree    INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX equivalent_ix ON equivalent(sense_id);
-- EVERY SOURCE THAT GAVE AN EQUIVALENT: kind (TRUST's keys), ref (a corpus sentence id, an English entry and line,
-- a dictionary entry, a provider), count (sentences, rows), score (an alignment's or a model's, where one).
CREATE TABLE proof (
  equivalent_id INTEGER NOT NULL,
  kind          TEXT NOT NULL,
  ref           TEXT NOT NULL DEFAULT '',
  count         INTEGER NOT NULL DEFAULT 1,
  score         REAL
);
CREATE INDEX proof_ix ON proof(equivalent_id);
CREATE TABLE explanation (sense_id INTEGER NOT NULL, text TEXT NOT NULL, provider TEXT NOT NULL);
CREATE INDEX explanation_ix ON explanation(sense_id);
-- WHICH MEANING BESIDE WHICH NEIGHBOUR, counted from the aligned corpora.
CREATE TABLE neighbour (sense_id INTEGER NOT NULL, folded TEXT NOT NULL, count INTEGER NOT NULL);
CREATE INDEX neighbour_ix ON neighbour(folded);
"""


def path_for(code, gloss):
    """lexicon/<key>-<gloss>.db: a variety (ar.egy) has its own, as its dictionary does."""
    L = languages.get_or_default(code)
    G = languages.gloss_or_default(gloss)
    return os.path.join(LEXICON_DIR, "%s-%s.db" % (L.key, G.code))


def compile_words(code, gloss, lemmas, variety=None, say=None, cancel=None):
    """Compile these words and units (headwords) that are not compiled under the present sources and RULES.
    `say(done, total)` reports progress; `cancel()` true stops between two words, keeping those done.  -> how many
    were compiled."""
    raise NotImplementedError("workstream C, after the dict lane")


def senses(code, gloss, text, variety=None):
    """Every sense of a word or unit, compiling it first if needed.  -> [Sense]: a `sense` row as a dict with
    "examples", "synonyms", "equivalents" (each with its "proof" rows) and "explanation"."""
    raise NotImplementedError("workstream C, after the dict lane")


def earning_items(code, gloss, n):
    """Up to `n` questions whose answer the lexicon knows (a sentence whose human translation leaves no doubt), for
    the models' earning: [{"job": "pick", "sentence", "span", "options", "answer"}, ...]."""
    raise NotImplementedError("workstream C, after the dict lane")
