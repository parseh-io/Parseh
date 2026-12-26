# SPDX-License-Identifier: GPL-3.0-or-later
"""A word opened at the Dictionary door WITH ITS SENTENCE (a0.8.7, the owner's answer of 2026-12-26: "I like this,
do it now"; docs/dictionary.md "A word with its sentence"): /dictionary/<code>/?q=<word>&s=<sentence>&at=<offset>.
The door checks the sentence holds the word, reads the word in it with the computer's analyzer, and orders and
marks the entries of that reading first, removing nothing; with no analyzer it says so and answers as typed alone.
On the fixtures of tests/dictdoor_harness.py and its stand-in analyzer (dictdoor_harness.StandIn)."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))

import analyzer                         # noqa: E402
import dictdoor                         # noqa: E402
import dictdoor_harness                 # noqa: E402
import lookup                           # noqa: E402
import resolve                          # noqa: E402

RULES, StandIn = dictdoor_harness.SENTENCE_RULES, dictdoor_harness.StandIn


class WordWithItsSentence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="dds-")
        cls.dicts = os.path.join(cls.tmp, "dict")
        dictdoor_harness.fixture(cls.dicts)
        dictdoor_harness.bilingual_fixture(cls.dicts)
        cls.was = (lookup.DICT_DIR, dictdoor.STORE)
        lookup.DICT_DIR = cls.dicts
        dictdoor.STORE = os.path.join(cls.tmp, "kept")

    @classmethod
    def tearDownClass(cls):
        lookup.DICT_DIR, dictdoor.STORE = cls.was
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        analyzer.reset((StandIn(("it",), RULES),))
        self.addCleanup(analyzer.reset, ())
        self.addCleanup(analyzer.clear_cache)

    def search(self, code, q, s=None, at=None, new=False):
        with mock.patch.object(resolve, "OWN_READER", new):
            return dictdoor.search(code, q, s, at)

    def bi(self, r, code="it"):
        g = next(g for g in r["groups"] if g["source"] == "%s.bilingual" % code)
        return [(e["headword"], bool(e.get("in_sentence"))) for e in g["entries"]]

    # ---------------------------------------------------------------- the sentence itself
    def test_the_sentence_must_hold_the_word(self):
        r = self.search("it", "parti", "Domani tu parti presto.", 10)
        self.assertEqual({k: r["sentence"][k] for k in ("text", "at", "len")},
                         {"text": "Domani tu parti presto.", "at": 10, "len": 5})
        r = self.search("it", "parti", "Domani tu parti presto.", 0)          # not there: the first place it stands
        self.assertEqual(r["sentence"]["at"], 10)
        alone = self.search("it", "parti")
        r = self.search("it", "parti", "Una frase senza la parola.", 3)      # nowhere: dropped without a word
        self.assertNotIn("sentence", r)
        self.assertEqual(r["groups"], alone["groups"])
        self.assertNotIn("sentence", alone)

    def test_a_long_sentence_is_trimmed_around_the_word(self):
        s = "a " * 900 + "tu parti" + " b" * 900
        r = self.search("it", "parti", s, s.index("parti"))
        t = r["sentence"]["text"]
        self.assertLessEqual(len(t), dictdoor.SENTENCE_MAX)
        self.assertEqual(t[r["sentence"]["at"]:r["sentence"]["at"] + 5], "parti")

    # ---------------------------------------------------------------- read in it: ordered and marked, none removed
    def test_the_reading_in_the_sentence_comes_first_and_is_marked(self):
        for new in (False, True):
            with self.subTest(new_lookup=new):
                alone = self.bi(self.search("it", "parti", new=new))
                self.assertEqual(sorted(h for h, _m in alone), ["parte", "partire"])
                self.assertFalse(any(m for _h, m in alone))
                r = self.search("it", "parti", "Domani tu parti presto.", 10, new=new)
                self.assertEqual(self.bi(r), [("partire", True), ("parte", False)])
                self.assertEqual((r["sentence"]["used"], r["sentence"]["lemma"], r["sentence"]["upos"]),
                                 (True, "partire", "VERB"))
                r = self.search("it", "parti", "Conosco le parti del libro.", 11, new=new)
                self.assertEqual(self.bi(r), [("parte", True), ("partire", False)])

    def test_a_lemma_the_word_alone_did_not_reach_is_asked_and_shown_first(self):
        alone = self.search("it", "lunghissimo")
        self.assertEqual([g for g in alone["groups"] if g["entries"]], [])
        r = self.search("it", "lunghissimo", "Un viaggio lunghissimo.", 11)
        self.assertEqual(self.bi(r), [("lungo", True)])
        self.assertEqual(r["groups"][0]["source"], "it.bilingual", "the section that answers comes first")
        e = r["groups"][0]["entries"][0]
        self.assertEqual(e["via"], "lemma")
        self.assertIn("lungo", e["how"])
        self.assertEqual(r["missing"], [])

    # ---------------------------------------------------------------- the text's variety
    def test_the_texts_variety_answers_first(self):
        ids = lambda r: [(g["source"], bool(g["entries"])) for g in r["groups"]]
        alone = self.search("ar", "بيت")
        self.assertEqual(ids(alone), [("ar.bilingual", True), ("ar.bilingual-egy", True), ("ar.bilingual-lev", False)])
        r = dictdoor.search("ar", "بيت", variety="egy")
        self.assertEqual(ids(r), [("ar.bilingual-egy", True), ("ar.bilingual", True), ("ar.bilingual-lev", False)])
        self.assertEqual(r["variety"], "egy")
        r = dictdoor.search("ar", "بيت", variety="lev")       # its section has no entry: an answering one stays first
        self.assertEqual(ids(r), ids(alone))
        r = dictdoor.search("ar", "بيت", variety="xyz")       # unknown: ignored
        self.assertEqual(ids(r), ids(alone))
        self.assertNotIn("variety", r)

    # ---------------------------------------------------------------- no analyzer
    def test_no_analyzer_shows_the_sentence_and_answers_as_typed_alone(self):
        analyzer.reset(())
        alone = self.search("it", "parti")
        r = self.search("it", "parti", "Domani tu parti presto.", 10)
        self.assertEqual(r["groups"], alone["groups"])
        self.assertFalse(r["sentence"]["used"])
        self.assertIn("analyzer", r["sentence"]["why"])
        self.assertEqual(r["sentence"]["what"], "analyzer")
        self.assertEqual(r["sentence"]["text"], "Domani tu parti presto.")

    def test_a_language_whose_analyzer_is_not_here(self):
        r = self.search("fa", "دست", "این دست من است.", 4)
        self.assertFalse(r["sentence"]["used"])
        self.assertIn("Persian", r["sentence"]["why"])


if __name__ == "__main__":
    unittest.main()
