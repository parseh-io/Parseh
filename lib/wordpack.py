#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The practice pack of the Words door: `corpus/<key>-<gloss>.words.db`.

A full corpus is large (Italian-English is 182 MB built) and the door needs
little of it: for each word its headword and forms, its level, its topics,
its translations, and the best few sentence pairs with where they came from.
That is this file.  It is DERIVED -- rebuilt from the corpus, the dictionary
and the rest whenever they change -- and never synced: each device builds
its own (or fetches one a paired computer built), and the schedules, which
are keyed by words and not by ids, survive every rebuild.

docs/words.md is the contract: SCHEMA below is it, word for word.
"""
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import languages                                              # noqa: E402

CORPUS_DIR = os.path.join(ROOT, "corpus")

# THE SHAPE OF THE PACK.  A pack of another format is built again, never read.
PACK_FORMAT = 1

# Measured 2026-12-03 (docs/words.md): bands of rarity by rank, most common first.
BAND_EDGES = (500, 1500, 3000, 6000, 12000)
LEVELS = 6
BAND_MIN_WORDS = 50          # words with three usable sentences for a band to be shown
SENSE_MIN = 3                # sentences each for a split by translation (owner, 2026-12-02)
SENT_MIN_WORDS, SENT_MAX_WORDS = 6, 15
SENT_SHORT_WORDS = 4         # 4-5 words: kept, scored lower, only for a word short of three
KEEP_PER_SENSE = 5

SCHEMA = """
PRAGMA journal_mode = OFF;
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE word (
  key   TEXT PRIMARY KEY,
  head  TEXT NOT NULL,
  pos   TEXT NOT NULL DEFAULT '',
  rank  INTEGER NOT NULL,
  level INTEGER NOT NULL,
  multi INTEGER NOT NULL DEFAULT 0,
  gloss TEXT NOT NULL DEFAULT '',
  nsent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE form (form TEXT NOT NULL, key TEXT NOT NULL);
CREATE TABLE trans (
  key        TEXT NOT NULL,
  trans      TEXT NOT NULL,
  shown      TEXT NOT NULL,
  n          INTEGER NOT NULL DEFAULT 0,
  dict_sense INTEGER NOT NULL DEFAULT -1,
  split      INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE syn (key TEXT NOT NULL, other TEXT NOT NULL);
CREATE TABLE topic (key TEXT NOT NULL, topic TEXT NOT NULL, source TEXT NOT NULL);
CREATE TABLE sent (
  id     INTEGER PRIMARY KEY,
  key    TEXT NOT NULL,
  trans  TEXT NOT NULL DEFAULT '',
  source INTEGER NOT NULL,
  src    TEXT NOT NULL,
  dst    TEXT NOT NULL,
  form   TEXT NOT NULL,
  at     INTEGER NOT NULL,
  len    INTEGER NOT NULL,
  hit    TEXT NOT NULL DEFAULT '',
  level  INTEGER NOT NULL,
  words  INTEGER NOT NULL,
  whole  INTEGER NOT NULL DEFAULT 1,
  ref    TEXT NOT NULL,
  origin TEXT NOT NULL DEFAULT '{}',
  others TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE pict (key TEXT NOT NULL, pid INTEGER NOT NULL, names INTEGER NOT NULL, flags INTEGER NOT NULL DEFAULT 0);
CREATE INDEX form_ix ON form(form);
CREATE INDEX form_key_ix ON form(key);
CREATE INDEX trans_ix ON trans(key);
CREATE INDEX syn_ix ON syn(key);
CREATE INDEX topic_ix ON topic(key);
CREATE INDEX topic_name_ix ON topic(topic);
CREATE INDEX sent_ix ON sent(key);
CREATE INDEX sent_ref_ix ON sent(ref);
CREATE INDEX pict_ix ON pict(key);
CREATE INDEX word_level_ix ON word(level, rank);
"""


def level_of(rank):
    """The level (1..LEVELS) of a word of this rank (1 = most common)."""
    for i, edge in enumerate(BAND_EDGES):
        if rank <= edge:
            return i + 1
    return LEVELS


def path_for(code, gloss):
    """corpus/<key>-<gloss>.words.db, beside the corpus it is made from."""
    L = languages.get_or_default(code)
    G = languages.get_or_default(gloss)
    return os.path.join(CORPUS_DIR, "%s-%s.words.db" % (L.key, G.code))


def create(path):
    """A new, empty pack (the builder's start, and the tests' fixtures)."""
    d = os.path.dirname(os.path.abspath(path))
    if d:
        os.makedirs(d, exist_ok=True)
    if os.path.exists(path):
        os.unlink(path)
    c = sqlite3.connect(path)
    c.executescript(SCHEMA)
    c.execute("INSERT INTO meta VALUES ('format', ?)", (str(PACK_FORMAT),))
    return c


def available(code, gloss):
    return os.path.isfile(path_for(code, gloss))
