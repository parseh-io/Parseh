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
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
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


class Schema(unittest.TestCase):
    def test_the_schema_is_the_contracts(self):
        with tempfile.TemporaryDirectory() as td:
            c = sqlite3.connect(os.path.join(td, "fa-en.db"))
            c.executescript(LX.SCHEMA)
            have = {t: [r[1] for r in c.execute("PRAGMA table_info(%s)" % t)]
                    for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            c.close()
        self.assertEqual(have, contract_tables())

    def test_a_file_per_language_variety_and_learner(self):
        self.assertEqual(os.path.basename(LX.path_for("fa", "it")), "fa-it.db")
        self.assertEqual(os.path.basename(LX.path_for("ar.egy", "en")), "ar.egy-en.db")

    def test_trust_is_the_briefs_order(self):
        self.assertEqual(sorted(LX.TRUST, key=LX.TRUST.get),
                         ["human", "en-tables", "bilingual", "definition", "roundtrip", "model"])


if __name__ == "__main__":
    unittest.main()
