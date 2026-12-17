#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The dictionary's entries in a practice pack, written into a FIXTURE pack for the pages' tests (a0.8.5, the
meanings brief H; tests/words_dicts.mjs, tests/app_words_dicts.mjs).  The builder writes `dentry` and `meaning` at
assembly (lib/wordpack.py, RULE_PACK_ENTRIES); the fixture packs of tests/words_fixture.py predate them, so this adds
them, in the builder's own schema, for three words of the Italian fixture:

  * banca: two entries; its meanings "bank" and "bench" on two lines of the first, each a unit of its own; the second
    entry dated (a stale line);
  * cane: five entries (the fourth and fifth fold behind "2 more entries"); "dog" on the first line of the first;
  * gatto: one entry whose lines do not name its meaning "cat" (a meaning only the sentences name);
  * uva: an entry and no meaning row, as a word the pack teaches by its gloss alone ("grapes").

Every other word has no row: the block is absent for it, as for a pack built before a0.8.5.  With --all, any other
pack: one entry for every word, its first line each meaning the pack teaches (the meaning's own words), then
"(another sense)".

    python3 tests/words_dicts_fixture.py <pack file> [--all]
"""
import json
import sqlite3
import sys

SCHEMA = """
CREATE TABLE IF NOT EXISTS meaning (key TEXT NOT NULL, trans TEXT NOT NULL, entry INTEGER NOT NULL DEFAULT -1,
                      line INTEGER NOT NULL DEFAULT -1, via TEXT NOT NULL DEFAULT '', unit TEXT NOT NULL DEFAULT '',
                      kind TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS meaning_ix ON meaning(key);
CREATE TABLE IF NOT EXISTS dentry (key TEXT NOT NULL, entry INTEGER NOT NULL, nth INTEGER NOT NULL, head TEXT NOT NULL,
                     sound TEXT NOT NULL DEFAULT '', pos TEXT NOT NULL DEFAULT '', parts TEXT NOT NULL DEFAULT '',
                     lines TEXT NOT NULL DEFAULT '[]', said TEXT NOT NULL DEFAULT '', words TEXT NOT NULL DEFAULT '[]');
CREATE INDEX IF NOT EXISTS dentry_ix ON dentry(key);
"""

ENTRIES = {
    "banca": [
        (101, "noun", [{"t": "bank (financial institution)", "tags": ""}, {"t": "bench, seat", "tags": ""},
                       {"t": "counter (of a shop)", "tags": ""}]),
        (102, "noun", [{"t": "bank (of a river)", "tags": "dated", "stale": 1}]),
    ],
    "cane": [
        (201, "noun", [{"t": "dog", "tags": ""}, {"t": "hound (hunting dog)", "tags": ""}]),
        (202, "noun", [{"t": "scoundrel", "tags": "figuratively, derogatory"}]),
        (203, "adjective", [{"t": "dreadful, awful", "tags": "colloquial"}]),
        (204, "noun", [{"t": "cock (of a firearm)", "tags": ""}]),
        (205, "noun", [{"t": "a poor actor", "tags": "dated", "stale": 1}]),
    ],
    "gatto": [
        (301, "noun", [{"t": "tomcat", "tags": ""}]),
    ],
    # no meaning row (a word taught by its gloss alone): its line that reads as its gloss is the card's
    "uva": [
        (401, "noun", [{"t": "raisin", "tags": ""}, {"t": "Grapes", "tags": ""}]),
    ],
}
# (key, trans, entry, line, unit)
MEANINGS = [("banca", "bank", 101, 0, "bank"), ("banca", "bench", 101, 1, "bench"),
            ("cane", "dog", 201, 0, ""), ("gatto", "cat", -1, -1, "")]


def add_all(path):
    c = sqlite3.connect(path)
    c.executescript(SCHEMA)
    by = {}
    for key, trans, shown in c.execute("SELECT key, trans, shown FROM trans ORDER BY key, rowid"):
        by.setdefault(key, []).append((trans, shown or trans))
    for n, (key, ms) in enumerate(sorted(by.items())):
        head = c.execute("SELECT head FROM word WHERE key = ?", (key,)).fetchone()
        lines = [{"t": shown, "tags": ""} for _, shown in ms] + [{"t": "(another sense)", "tags": ""}]
        c.execute("INSERT INTO dentry (key, entry, nth, head, sound, pos, parts, lines, said, words) "
                  "VALUES (?, ?, 0, ?, '', 'noun', '', ?, '', '[]')",
                  (key, 1000 + n, head[0] if head and head[0] else key, json.dumps(lines)))
        for i, (trans, _) in enumerate(ms):
            c.execute("INSERT INTO meaning (key, trans, entry, line, via, unit, kind) VALUES (?, ?, ?, ?, '', '', 'gloss')",
                      (key, trans, 1000 + n, i))
    c.commit()
    c.close()


def add(path):
    c = sqlite3.connect(path)
    c.executescript(SCHEMA)
    for key, es in ENTRIES.items():
        for nth, (eid, pos, lines) in enumerate(es):
            c.execute("INSERT INTO dentry (key, entry, nth, head, sound, pos, parts, lines, said, words) "
                      "VALUES (?, ?, ?, ?, '', ?, '', ?, 'en', '[]')", (key, eid, nth, key, pos, json.dumps(lines)))
    for key, trans, eid, line, unit in MEANINGS:
        c.execute("INSERT INTO meaning (key, trans, entry, line, via, unit, kind) VALUES (?, ?, ?, ?, '', ?, ?)",
                  (key, trans, eid, line, unit, "gloss" if eid >= 0 else "corpus"))
    c.commit()
    c.close()


if __name__ == "__main__":
    (add_all if "--all" in sys.argv[2:] else add)(sys.argv[1])
