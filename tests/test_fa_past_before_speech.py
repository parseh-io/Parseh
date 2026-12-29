# SPDX-License-Identifier: GPL-3.0-or-later
"""A Persian past tense the dictionary does not list, against the same letters read as speech (a0.8.8).

Wiktionary gives 456 of Persian's verbs no table, so their pasts are found by a rule that rebuilds the infinitive.  The
spoken pass took every one-letter ending for a guess and read past it: پوسیدم opened پوسیده (and the copula) before
پوسیدن, پوسید opened پوست.  tests/smoke.py holds it on the real dictionary; here a small one, so that it always runs.
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import lookup  # noqa: E402

PARSEH_TIER = "gate"

# (headword, part of speech, sense, [(a form the dictionary lists, its note)])
ENTRIES = [("پوسیدن", "verb", "to rot", []), ("پوسیده", "adj", "rotten", []), ("پوست", "noun", "skin", []),
           ("تابیدن", "verb", "to shine", []), ("تا", "prep", "until", []),
           ("خستن", "verb", "to wound", []), ("خسته", "adj", "tired", []),
           ("خسه", "adj", "spoken form of خسته", []), ("گفتن", "verb", "to say", [("می‌گویند", "present indicative plural third-person"), ("نگویند", "negative subjunctive plural third-person")]), ("نگندن", "verb", "to bury", []),
           ("سه", "num", "three", []), ("سهستن", "verb", "to seem", []),
           ("آمدن", "verb", "to come", [("آمدند", "indicative past plural third-person")]), ("اومدن", "verb", "to come", []),
           ("فرستادن", "verb", "to send", [("فرستادم", "first-person indicative past singular")]), ("فرسادن", "verb", "to send", []),
           ("رسیدن", "verb", "to arrive", [("رسیدم", "first-person indicative past singular")]),
           ("پدر", "noun", "father", []), ("خانه", "noun", "house", [])]


class APastBeforeSpeech(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        c = lookup.create(os.path.join(cls.tmp.name, "fa.db"))
        for head, pos, sense, forms in ENTRIES:
            e = c.execute("INSERT INTO entry (headword, pos, sense) VALUES (?,?,?)", (head, pos, sense)).lastrowid
            c.executemany("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", [(head, e, "")] + [(f, e, n) for f, n in forms])
        c.commit()
        c.close()
        cls.where = mock.patch.object(lookup, "DICT_DIR", cls.tmp.name)
        cls.where.start()
        lookup._CONNS.map = {}

    @classmethod
    def tearDownClass(cls):
        cls.where.stop()
        for c in (getattr(lookup._CONNS, "map", None) or {}).values():
            getattr(c, "close", lambda: None)()
        lookup._CONNS.map = {}
        cls.tmp.cleanup()

    def heads(self, word, register=None):
        return [h["headword"] for h in lookup.look_up("fa", word, register=register)["words"][0]["hits"]]

    def test_the_verb_comes_first_on_any_page(self):
        for word, verb in (("پوسیدم", "پوسیدن"), ("پوسید", "پوسیدن"), ("پوسیدیم", "پوسیدن"), ("نپوسیدم", "پوسیدن"),
                           ("تابیدم", "تابیدن"), ("تابید", "تابیدن"), ("رسیدم", "رسیدن")):
            for register in (None, "spoken"):
                with self.subTest(word=word, register=register):
                    self.assertEqual(self.heads(word, register)[:1], [verb])

    def test_speechs_reading_stands_after_it(self):
        self.assertEqual(self.heads("پوسیدم"), ["پوسیدن", "پوسیده"])

    def test_a_verb_nobody_says_gives_way_to_an_everyday_word(self):
        for word, said, verb in (("خستم", "خسته", "خستن"), ("خستیم", "خسته", "خستن"), ("خستی", "خسته", "خستن"),
                                 ("نگند", "گفتن", "نگندن"), ("سهست", "سه", "سهستن")):
            for register in (None, "spoken"):
                with self.subTest(word=word, register=register):
                    heads = self.heads(word, register)
                    self.assertEqual(heads[:1], [said])
                    self.assertIn(verb, heads)
        self.assertEqual(self.heads("خستن", "spoken")[:1], ["خستن"])

    def test_an_infinitive_that_is_speechs_own_is_the_formal_verb(self):
        for word, verb in (("اومدند", "آمدن"), ("فرسادم", "فرستادن")):
            with self.subTest(word=word):
                self.assertEqual(self.heads(word)[:1], [verb])

    def test_an_ending_that_is_only_shaved_is_still_no_verb(self):
        self.assertEqual(self.heads("پدرم")[:1], ["پدر"])
        self.assertEqual(self.heads("خونه")[:1], ["خانه"])


if __name__ == "__main__":
    unittest.main()
