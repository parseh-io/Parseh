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
                   (24, "someday", "adv"), (25, "fireplace", "noun"), (26, "believe", "verb"), (27, "ought", "verb"),
                   (28, "fearlessness", "noun"), (29, "computer", "noun"),
                   (30, "dictionary", "noun"), (31, "glossary", "noun")])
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
             (25, "fireplace", "an open hearth", "fa", "بخاری دیواری"),
             (26, "believe", "to accept as true", "fa", "مُعْتَقِد بودَن"),  # a word with an entry + the copula: a sum
             (27, "ought", "had better", "fa", "بهتر بودن"),               # ... a word the dictionary has as a form
             (28, "fearlessness", "lack of fear", "fa", "نترس بودن"),       # a word with no entry: kept
             (29, "computer", "a machine", "fa", "رایانهٔ شخصی"),
             (30, "dictionary", "a book of words", "tr", "kelime kitabı"),
             (31, "glossary", "a list of words", "fa", "کِتابِ لُغَت")]          # vowelled: plain head, marked kept          # marks and the hamza: kept, plain   # a compound noun: kept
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
    c.execute("INSERT INTO entry (id, headword) VALUES (2, 'معتقد')")
    c.execute("INSERT INTO entry (id, headword) VALUES (3, 'خوب')")
    c.execute("INSERT INTO form (entry_id, form) VALUES (3, 'بهتر')")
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

    def test_on_by_default_for_the_languages_read(self):
        self.assertIsNone(self.old[0])                  # no explicit setting: the set of languages that passed a read
        tableheads.TABLE_HEADS = None
        self.assertEqual(tableheads.READ, {"fa", "tr", "hi"})
        self.assertNotIn("it", tableheads.READ)         # its collection can't be counted
        self.assertTrue(tableheads.on("fa"))
        self.assertTrue(tableheads.heads("fa"))
        self.assertTrue(tableheads.stamp("fa").startswith("th%d:" % tableheads.RULES))
        self.assertFalse(tableheads.on("xx"))           # a language not in the set stays off
        self.assertEqual(tableheads.stamp("xx"), "")

    def test_an_explicit_setting_wins(self):
        tableheads.TABLE_HEADS = False
        self.assertFalse(tableheads.on("fa"))
        self.assertEqual(tableheads.heads("fa"), {})
        self.assertEqual(tableheads.stamp("fa"), "")
        tableheads.TABLE_HEADS = True
        self.assertTrue(tableheads.on("xx"))

    def test_a_head_no_entry_table_holds(self):
        tableheads.TABLE_HEADS = True
        got = tableheads.heads("fa")
        rows = [r for v in got.values() for r in v]
        self.assertEqual([r["head"] for r in rows], ["به نظر رسیدن", "بخاری دیواری", "نترس بودن", "رایانهٔ شخصی", "کتاب لغت"])
        self.assertEqual(rows[0]["marked"], "")
        self.assertEqual(rows[0]["meanings"], ["seem", "look"])
        self.assertEqual(rows[0]["gloss"], "to appear")
        self.assertEqual(rows[0]["source"], "translation table")
        self.assertTrue(tableheads.stamp("fa").startswith("th%d:" % tableheads.RULES))

    def test_marks_stripped_marked_form_kept(self):
        tableheads.TABLE_HEADS = True
        written = {r["head"]: r for v in tableheads.heads("fa").values() for r in v}
        self.assertNotIn("مُعْتَقِد بودَن", written)
        self.assertNotIn("معتقد بودن", written)
        self.assertEqual(written["کتاب لغت"]["marked"], "کِتابِ لُغَت")
        self.assertEqual(written["به نظر رسیدن"]["marked"], "")

    def test_another_language_and_none(self):
        tableheads.TABLE_HEADS = True
        self.assertEqual([r["head"] for v in tableheads.heads("tr").values() for r in v], ["gibi görünmek", "kelime kitabı"])
        os.remove(os.path.join(self.tmp.name, "en.db"))
        tableheads._cache.clear()
        self.assertEqual(tableheads.heads("fa"), {})


if __name__ == "__main__":
    unittest.main()
