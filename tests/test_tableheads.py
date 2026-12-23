"""lib/tableheads.py: a language's multiword heads from the English dictionary's translation tables that no entry
table of the language holds, OFF by default, for the joiner to make them units."""
import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import lookup  # noqa: E402
import tableheads  # noqa: E402


def _en(path):
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT DEFAULT '')")
    c.executemany("INSERT INTO entry (id, headword, pos) VALUES (?, ?, ?)",
                  [(20, "be", "verb"), (21, "an", "article"), (22, "one", "num"), (23, "appeal", "verb"),
                   (24, "someday", "adv"), (25, "fireplace", "noun")])
    c.execute("CREATE TABLE translation (entry_id INTEGER, line INTEGER, heading INTEGER, sense TEXT, lang TEXT, "
              "word TEXT, folded TEXT, roman TEXT DEFAULT '', tags TEXT DEFAULT '')")
    rows = [(1, "seem", "to appear", "fa", "به نظر رسیدن"), (2, "look", "to appear, to seem", "fa", "به نظر رسیدن"),
            (3, "answer", "to reply", "fa", "پاسخ دادن"),          # the Persian dictionary has it: no head
            (4, "sweltering", "hot and humid", "fa", "خیلی گرم"),   # a degree word first: a plain sum, no head
            (5, "house", "a building", "fa", "خانه"),               # one word: no head
            (6, "seem", "to appear", "tr", "gibi görünmek"),
            (7, "cake", "a sweet food", "tr", "but see pasta")]           # a note, not a head
    rows += [(20, "be", "used to indicate that the subject has the qualities described", "fa", "بودن"),
             (21, "an", "indefinite article", "fa", "یک"),
             (22, "one", "the number 1", "fa", "یک"),
             (23, "appeal", "to be attractive", "fa", "جالب بودن"),       # an adjective + the copula: a sum
             (24, "someday", "at some time in the future", "fa", "یک روز"),   # one + a noun ...
             (24, "someday", "at some time in the future", "fa", "یک وقت"),   # ... twice from one English word
             (25, "fireplace", "an open hearth", "fa", "بخاری دیواری")]   # a compound noun: kept
    for eid, head, sense, lang, word in rows:
        c.execute("INSERT OR IGNORE INTO entry (id, headword) VALUES (?, ?)", (eid, head))
        c.execute("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) VALUES (?, 0, 0, ?, ?, ?, ?)",
                  (eid, sense, lang, word, word))
    c.commit(); c.close()


def _fa(path):
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT DEFAULT '', sense TEXT DEFAULT '')")
    c.execute("CREATE TABLE form (entry_id INTEGER, form TEXT, note TEXT DEFAULT '')")
    c.execute("INSERT INTO entry (id, headword) VALUES (1, 'پاسخ دادن')")
    c.commit(); c.close()


class TableHeads(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = (tableheads.TABLE_HEADS, lookup.DICT_DIR)
        lookup.DICT_DIR = self.tmp.name
        _en(os.path.join(self.tmp.name, "en.db"))
        _fa(os.path.join(self.tmp.name, "fa.db"))
        tableheads._cache.clear()

    def tearDown(self):
        tableheads.TABLE_HEADS, lookup.DICT_DIR = self.old
        tableheads._cache.clear()
        self.tmp.cleanup()

    def test_off_by_default(self):
        self.assertFalse(self.old[0])
        tableheads.TABLE_HEADS = False
        self.assertEqual(tableheads.heads("fa"), {})
        self.assertEqual(tableheads.stamp("fa"), "")

    def test_a_head_no_entry_table_holds(self):
        tableheads.TABLE_HEADS = True
        got = tableheads.heads("fa")
        rows = [r for v in got.values() for r in v]
        self.assertEqual([r["head"] for r in rows], ["به نظر رسیدن", "بخاری دیواری"])
        self.assertEqual(rows[0]["meanings"], ["seem", "look"])
        self.assertEqual(rows[0]["gloss"], "to appear")
        self.assertEqual(rows[0]["source"], "translation table")
        self.assertTrue(tableheads.stamp("fa").startswith("th%d:" % tableheads.RULES))

    def test_another_language_and_none(self):
        tableheads.TABLE_HEADS = True
        self.assertEqual([r["head"] for v in tableheads.heads("tr").values() for r in v], ["gibi görünmek"])
        os.remove(os.path.join(self.tmp.name, "en.db"))
        tableheads._cache.clear()
        self.assertEqual(tableheads.heads("fa"), {})


if __name__ == "__main__":
    unittest.main()
