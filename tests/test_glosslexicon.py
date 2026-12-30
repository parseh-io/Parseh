# SPDX-License-Identifier: GPL-3.0-or-later
"""The tables of a small Words pack.  The checks that stood here are tests/smart/fn/glosses-lexicon.py and
tests/smart/journey/glosses_programs/lexicon.py; this file goes with its last user."""
PACK = """
CREATE TABLE trans (key TEXT, trans TEXT, shown TEXT, n INTEGER, dict_sense INTEGER, split INTEGER DEFAULT 0);
CREATE TABLE meaning (key TEXT, trans TEXT, entry INTEGER, line INTEGER, via TEXT DEFAULT '', unit TEXT DEFAULT '',
                      kind TEXT DEFAULT '');
CREATE TABLE sent (id INTEGER PRIMARY KEY, key TEXT, trans TEXT, src TEXT, at INTEGER, len INTEGER);
"""
