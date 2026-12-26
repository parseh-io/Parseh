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

    def test_the_word_at_the_start_of_its_sentence(self):
        # driven 12-26: tr yüz in "Yüz kişi toplantıya geldi." lost its sentence to the capital letter
        r = self.search("it", "parti", "Parti domani per Roma.", 0)
        self.assertEqual({k: r["sentence"][k] for k in ("text", "at", "len")},
                         {"text": "Parti domani per Roma.", "at": 0, "len": 5})
        r = self.search("it", "parti", "Parti domani per Roma.", 7)            # a wrong at: the first place, any case
        self.assertEqual(r["sentence"]["at"], 0)

    def test_a_reading_no_entry_has_marks_nothing_and_moves_nothing(self):
        # the real UDPipe read "tu parti" as parte, a verb (12-26): nothing is marked, every entry stays where the
        # word alone puts it, and the page is told so (marked: 0)
        alone = self.search("it", "parti")
        r = self.search("it", "parti", "Domani voi parti presto.", 15)
        self.assertEqual((r["sentence"]["used"], r["sentence"]["lemma"], r["sentence"]["upos"], r["sentence"]["marked"]),
                         (True, "parte", "VERB", 0))
        self.assertEqual([[e["id"] for e in g["entries"]] for g in r["groups"]],
                         [[e["id"] for e in g["entries"]] for g in alone["groups"]])
        self.assertFalse(any(e.get("in_sentence") for g in r["groups"] for e in g["entries"]))
        self.assertGreater(self.search("it", "parti", "Domani tu parti presto.", 10)["sentence"]["marked"], 0)

    def test_an_analyzer_that_gives_readings_and_chooses_none_says_so(self):
        # driven 12-26: Starlang (Turkish) gave "Yüz kişi toplantıya geldi." five candidates (yüz ADJ, NOUN, NUM;
        # yüzmek VERB) and no selection; the page said the analyzer "did not read this word"
        import analyzer
        from types import SimpleNamespace as N
        cands = [N(lemma="yüz", upos="ADJ"), N(lemma="yüz", upos="NOUN"), N(lemma="yüz", upos="NUM"),
                 N(lemma="yüzmek", upos="VERB")]
        tok = N(start=0, end=3, words=(), selection=None, candidates=cands)
        with mock.patch.object(analyzer, "available", lambda c: True), \
                mock.patch.object(analyzer, "analyze", lambda c, t: N(tokens=(tok,))):
            reading, why, token = dictdoor.read_in("tr", {"text": "Yüz kişi toplantıya geldi.", "at": 0, "len": 3})
        self.assertIsNone(reading)
        self.assertEqual(why["what"], "unchosen")
        self.assertIn("yüz (an adjective, a noun, a number), yüzmek (a verb)", why["why"])
        self.assertIn("chooses none", why["why"])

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

    # ---------------------------------------------------------------- a compound the page already resolved
    def test_pieces_take_the_headword_as_given(self):
        # rufe ... an -> anrufen: q is the dictionary's headword, not what the sentence writes; pieces mark where it is
        s = "Ich rufe dich morgen an."
        r = dictdoor.search("it", "casa", s, None, pieces="4:4,21:2")
        self.assertEqual(r["sentence"]["pieces"], [[4, 4], [21, 2]])
        self.assertEqual(r["sentence"]["text"], s)
        self.assertFalse(r["sentence"]["used"])
        self.assertEqual(r["sentence"]["what"], "given")
        self.assertEqual(r["groups"], dictdoor.search("it", "casa")["groups"], "q looked up as typed alone")
        # a ZWNJ in q (هیچ‌جا), the sentence writing هیچ جایِ: q is never looked for in s
        fa = "به هیچ جایی نرفتم."
        r = dictdoor.search("fa", "هیچ\u200cجا", fa, 99, pieces="3:3,7:4")
        self.assertEqual(r["q"], "هیچ\u200cجا")
        self.assertEqual(r["sentence"]["pieces"], [[3, 3], [7, 4]])
        self.assertNotIn("at", r["sentence"])
        # malformed: overlapping, out of order, outside s, empty, too many, not numbers -- dropped silently
        for bad in ("7:4,3:3", "3:5,5:2", "3:99", "", "x:y", "3:0", ",".join("%d:1" % i for i in range(0, 18, 2))):
            with self.subTest(pieces=bad):
                r = dictdoor.search("fa", "هیچ\u200cجا", fa, None, pieces=bad)
                self.assertNotIn("sentence", r)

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
