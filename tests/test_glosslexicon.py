#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The compiled lexicon's shape (lib/glosslexicon.py) is the contract's (docs/glossing.md "The compiled lexicon").

    python3 -m unittest discover -s tests -p test_glosslexicon.py

The schema is created in a temporary file, and every table and column the contract names is in it, and no other.
Standard library only.
"""
import os
import re
import sqlite3
import sys
import shutil
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import glosslexicon as LX     # noqa: E402


def contract_tables():
    """{table: [column, ...]} from the contract's sql block of the lexicon."""
    with open(os.path.join(ROOT, "docs", "glossing.md"), encoding="utf-8") as f:
        doc = f.read()
    part = doc[doc.index("## The compiled lexicon"):]
    sql = part[part.index("```sql") + 6:part.index("```", part.index("```sql") + 6)]
    out = {}
    for m in re.finditer(r"^(\w+)\s*\(([^)]*)\)", sql, re.M):
        out[m.group(1)] = [c.split()[0] for c in m.group(2).split(",")]
    return out


# --- compiling, on small dictionaries made here --------------------------------------------------------------------
import json                   # noqa: E402
import time                   # noqa: E402
from unittest import mock     # noqa: E402
import corpus                 # noqa: E402
import lookup                 # noqa: E402
import owndict                # noqa: E402
import wordpack               # noqa: E402

PACK = """
CREATE TABLE trans (key TEXT, trans TEXT, shown TEXT, n INTEGER, dict_sense INTEGER, split INTEGER DEFAULT 0);
CREATE TABLE meaning (key TEXT, trans TEXT, entry INTEGER, line INTEGER, via TEXT DEFAULT '', unit TEXT DEFAULT '',
                      kind TEXT DEFAULT '');
CREATE TABLE sent (id INTEGER PRIMARY KEY, key TEXT, trans TEXT, src TEXT, at INTEGER, len INTEGER);
"""


class Compile(unittest.TestCase):
    """شیر is lion, faucet and milk; the sources that say so, each rung of the order of trust."""

    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = os.path.join(td.name, "dict")
        self.cor = os.path.join(td.name, "corpus")
        os.makedirs(self.d)
        os.makedirs(self.cor)
        for p in (mock.patch.object(lookup, "DICT_DIR", self.d), mock.patch.object(corpus, "CORPUS_DIR", self.cor),
                  mock.patch.object(wordpack, "CORPUS_DIR", self.cor),
                  mock.patch.object(LX, "LEXICON_DIR", os.path.join(td.name, "lexicon"))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(LX.close_all)
        self.addCleanup(LX._EN_CACHE.clear)
        self.bilingual()
        self.english()

    def db(self, name, schema):
        c = sqlite3.connect(os.path.join(self.d if not name.endswith(".words.db") else self.cor, name))
        c.executescript(schema)
        return c

    def bilingual(self, milk="milk"):
        p = os.path.join(self.d, "fa.db")
        if os.path.exists(p):
            os.unlink(p)
        c = self.db("fa.db", lookup.SCHEMA)
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (1, 'شیر', 'noun', ?, '\n\n')",
                  ("lion\nfaucet, tap\n" + milk,))
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (2, 'دسته', 'noun', 'handle', '')")
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (3, 'الان', 'adv', "
                  "'unhamzated form of الآن', '')")
        c.executemany("INSERT INTO form (form, entry_id) VALUES (?, ?)", [("شیر", 1), ("دسته", 2), ("الان", 3)])
        c.commit()
        c.close()

    def english(self):
        c = self.db("en.db", lookup.SCHEMA)
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (10, 'lion', 'noun', 'big cat')")
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (11, 'milk', 'noun', 'white liquid')")
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (12, 'handle', 'noun', 'part held')")
        rows = [(10, 0, 0, "big cat", "fa", "شیر", "شیر"), (10, 0, 0, "big cat", "it", "leone", "leone"),
                (11, 0, 0, "white liquid", "fa", "شیر", "شیر"), (11, 0, 0, "white liquid", "it", "latte", "latte"),
                (12, 0, 0, "part held", "it", "manico", "manico")]
        c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        c.commit()
        c.close()

    def pack(self):
        c = self.db("fa-en.words.db", PACK)
        c.execute("INSERT INTO trans VALUES ('شیر', 'lion', 'lion', 15, 0, 0)")
        c.execute("INSERT INTO meaning VALUES ('شیر', 'lion', 1, 0, '', '', 'gloss')")
        c.executemany("INSERT INTO sent (key, trans, src, at, len) VALUES ('شیر', 'lion', ?, ?, 3)",
                      [("شیر جنگل غرید", 0), ("آن شیر جنگل", 3)])
        c.commit()
        c.close()

    def own(self):
        c = self.db("fa.own.wiktionary.db", owndict.SCHEMA)
        c.execute("INSERT INTO entry (id, word, folded, pos, kind) VALUES (1, 'شیر', 'شیر', 'noun', 'word')")
        c.execute("INSERT INTO sense (id, entry_id, n, gloss) VALUES (1, 1, 0, 'جانوری درنده از تیره گربه‌سانان')")
        c.execute("INSERT INTO sense (id, entry_id, n, gloss) VALUES (2, 1, 1, 'دسته.')")
        c.commit()
        c.close()

    def by(self, ss, origin, line):
        return next(s for s in ss if s["origin"] == origin and s["line"] == line)

    def eq(self, s):
        return [(e["text"], e["trust"], sorted({p["kind"] for p in e["proof"]})) for e in s["equivalents"]]

    def test_a_compile_opens_no_language_file_the_digest_leaves_out(self):
        # a real compile in a Python of its own (nothing kept in memory yet), with a pack (the grammar words), an own
        # dictionary read by the new lookup (letters, pointers, the spoken tables) and a word nothing holds
        self.pack()
        self.own()
        child = """
import json, os, sys
sys.path.insert(0, %(lib)r)
seen = set()
sys.addaudithook(lambda ev, a: seen.add(os.path.realpath(a[0])) if ev == "open" and isinstance(a[0], str) else None)
import langstamp, lookup, corpus, wordpack, owndict, resolve, glosslexicon as LX
lookup.DICT_DIR = %(d)r
corpus.CORPUS_DIR = wordpack.CORPUS_DIR = %(cor)r
owndict._declared = lambda c: [{"key": "wiktionary", "name": "w", "format": "kaikki"}] if c == "fa" else []
resolve._FORCED["fa"] = True
seen.clear()
for w in ("شیر", "الان", "چطوره", "شیرها"):
    LX._compile("fa", "en", w)
    LX._compile("fa", "it", w)
counted = {os.path.realpath(p) for c in ("fa", "en", "it") for p in langstamp.files(c)}
counted |= {p for p in seen for c in ("fa", "en", "it") if langstamp.counts(os.path.basename(p), c)}   # one asked for, not there
root = os.path.dirname(os.path.realpath(langstamp.LIB))
mine = {p for p in seen if p.startswith((os.path.join(root, "lib"), os.path.join(root, "docs"))) and not p.endswith((".py", ".pyc"))}
print(json.dumps([sorted(mine & counted), sorted(mine - counted)]))
""" % {"lib": os.path.join(ROOT, "lib"), "d": self.d, "cor": self.cor}
        import subprocess
        got = subprocess.run([sys.executable, "-c", child], capture_output=True, text=True)
        self.assertEqual(got.returncode, 0, got.stderr[-2000:])
        counted, forgotten = json.loads(got.stdout.splitlines()[-1])
        self.assertEqual(forgotten, [], "read by a compile, and in neither langstamp.COMPILED nor kinds.json's `compiled`")
        self.assertIn("fa.chunk.json", [os.path.basename(p) for p in counted])      # (the compile did reach them)
        self.assertIn("letters.json", [os.path.basename(p) for p in counted])


class TheStoreFollowsTheLaunchersVariable(unittest.TestCase):
    """lexicon/ is the install's own store (personal, like dict/): a launcher that runs Parseh from a copy points it
    with ONE variable, PARSEH_LEXICON_DIR, and every file of the store follows it (the lexicon, the translations',
    the scores', the writer's, the corpus counts): nothing is written under the checkout."""

    def test_every_file_of_the_store_follows_the_variable(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            code = ("import json, glosslexicon, glosscorpus, glosstranslate, glossscore; "
                    "print(json.dumps([glosslexicon.LEXICON_DIR, glosscorpus.LEXICON_DIR, glosslexicon.path_for('fa', 'en'), "
                    "glosstranslate.path_for('fa', 'en'), glossscore.path_for('fa', 'en'), "
                    "glosscorpus.path_for('fa', 'en')]))")
            env = dict(os.environ, PARSEH_LEXICON_DIR=d)
            out = subprocess.run([sys.executable, "-c", code], cwd=os.path.join(os.path.dirname(LX.__file__)),
                                 env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(out.returncode, 0, out.stderr[-800:])
            got = __import__("json").loads(out.stdout.strip().splitlines()[-1])
            for p in got:
                if p:
                    self.assertTrue(os.path.realpath(p).startswith(os.path.realpath(d)), (p, d))

if __name__ == "__main__":
    unittest.main()
