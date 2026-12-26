# SPDX-License-Identifier: GPL-3.0-or-later
"""The language's bilingual dictionary at the Dictionary door (a0.8.7, the owner's answer of 2026-12-26: "Yes, show
it"; docs/dictionary.md "The bilingual dictionary, a dictionary of its own"): a source in its own right, its own
section after the own-language dictionaries, wherever it has the word -- not only where they have none -- under its
own name and credit, found by the same resolver; every caller but the door unchanged.  On the fixtures of
tests/dictdoor_harness.py (fixture and bilingual_fixture), under the established lookup and the new one alike."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))

import dictdoor                         # noqa: E402
import dictdoor_harness                 # noqa: E402
import getdict                          # noqa: E402
import lookup                           # noqa: E402
import owndict                          # noqa: E402
import resolve                          # noqa: E402

READERS = (("established", False), ("new", True))


class BilingualSection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="ddb-")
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

    def search(self, code, q, new):
        with mock.patch.object(resolve, "OWN_READER", new), mock.patch.object(dictdoor, "_has_analyzer", lambda c: False):
            return dictdoor.search(code, q)

    def group(self, r, source):
        return next(g for g in r["groups"] if g["source"] == source)

    def groups(self, r):
        """[(source, [(headword, via)])] of the sections that have entries, in the page's order."""
        return [(g["source"], [(e["headword"], e["via"]) for e in g["entries"]]) for g in r["groups"] if g["entries"]]

    def test_it_is_one_of_the_languages_dictionaries_with_its_name_and_credit(self):
        for code, name in (("fa", "Persian"), ("it", "Italian")):
            s = [x for x in dictdoor.sources(code) if x["bilingual"]]
            self.assertEqual(len(s), 1, code)
            s = s[0]
            self.assertEqual(s["id"], "%s.bilingual" % code)
            self.assertEqual(s["name"], "English Wiktionary: %s" % name)
            self.assertEqual((s["licence"], s["by"]), (getdict.LICENCE, getdict.SOURCE))
            self.assertTrue(s["installed"])
            self.assertEqual(dictdoor.sources(code)[-1]["id"], s["id"], "after the own-language dictionaries")

    def test_only_the_bilingual_has_it(self):
        for label, new in READERS:
            with self.subTest(label):
                r = self.search("fa", "شدن", new)
                self.assertEqual(self.groups(r), [("fa.bilingual", [("شدن", "")])])
                e = self.group(r, "fa.bilingual")
                self.assertEqual(e["name"], "English Wiktionary: Persian")
                self.assertEqual(e["entries"][0]["first"], "to become")
                self.assertEqual(e["entries"][0]["senses"], 2)
                self.assertNotIn("nowhere", r)
                self.assertEqual(self.groups(self.search("it", "lungo", new)), [("it.bilingual", [("lungo", "")])])

    def test_both_have_it_the_own_dictionary_first(self):
        for label, new in READERS:
            with self.subTest(label):
                self.assertEqual(self.groups(self.search("fa", "دست", new)),
                                 [("fa.wiktionary", [("دست", "")]), ("fa.bilingual", [("دست", "")])])
                self.assertEqual(self.groups(self.search("it", "casa", new)),
                                 [("it.wiktionary", [("casa", "")]), ("it.bilingual", [("casa", "")])])

    def test_the_sections_that_answer_come_first(self):
        # the coordinator, 12-26, from the real ساختن on a phone: "no entry" and thirty longer entries stood above the
        # section that answers.  Those with an entry first, in their order; those without after, in theirs
        for label, new in READERS:
            with self.subTest(label):
                order = lambda r: [(g["source"], bool(g["entries"])) for g in r["groups"]]
                self.assertEqual(order(self.search("fa", "شدن", new)),
                                 [("fa.bilingual", True), ("fa.wiktionary", False)])
                self.assertEqual(order(self.search("it", "lungo", new)),
                                 [("it.bilingual", True), ("it.wiktionary", False)])
                self.assertEqual(order(self.search("fa", "دست", new)),
                                 [("fa.wiktionary", True), ("fa.bilingual", True)], "where every one answers, nothing moves")

    def test_a_form_whose_lemma_only_the_bilingual_has(self):
        for label, new in READERS:
            with self.subTest(label):
                g = dict(self.groups(self.search("fa", "آوردم", new)))
                self.assertEqual(g.get("fa.bilingual"), [("آوردن", "form")])

    def test_no_ending_guessed_off_a_word_another_dictionary_holds_as_written(self):
        # the established lookup's endings way (TEMPORARY, the door's): on the real fa.own.wiktionary it took the
        # infinitive's ن off as the copula ending (شدن -> شد "to fasten", ساختن -> ساخ, a Kassite god) while the
        # bilingual dictionary holds شدن as written -- the new lookup's rule (M40): a guess in another dictionary is
        # kept only where it lands on a word the knowing dictionaries reached, written exactly so
        land = lambda code, q: [("کتاب", "the copula ending ن taken off", 1)]
        with mock.patch.object(dictdoor, "_ending_routes", land):
            self.assertEqual(self.groups(self.search("fa", "شدن", False)), [("fa.bilingual", [("شدن", "")])])
            self.assertEqual(dict(self.groups(self.search("fa", "کتابن", False))).get("fa.wiktionary"),
                             [("کتاب", "lemma")], "where no dictionary holds the word as written, the endings still answer")

    def test_each_entry_says_the_language_its_senses_are_written_in(self):
        # the page sets the senses' lang and dir from it: a Persian page's bilingual senses are English, left to
        # right (driven 12-26: "hand" stood at the right edge, ".to become" lost its full stop to the front)
        r = self.search("fa", "دست", False)
        self.assertEqual([(g["source"], [e["explained_in"] for e in g["entries"]]) for g in r["groups"] if g["entries"]],
                         [("fa.wiktionary", ["fa"]), ("fa.bilingual", ["en"])])
        self.assertEqual(dictdoor.entry("fa", r["groups"][-1]["entries"][0]["id"])["explained_in"], "en")
        self.assertEqual(dictdoor.entry("fa", r["groups"][0]["entries"][0]["id"])["explained_in"], "fa")
        own = dictdoor.entry("fa", r["groups"][0]["entries"][0]["id"])
        self.assertEqual([x["explained_in"] for g in own["elsewhere"] for x in g["entries"]], ["en"])

    def test_its_entry_page(self):
        r = self.search("fa", "شدن", False)
        e = dictdoor.entry("fa", self.group(r, "fa.bilingual")["entries"][0]["id"])
        self.assertEqual([s["definition"] for s in e["senses"]], ["to become", "to happen"])
        self.assertEqual(e["senses"][0]["examples"], ["خسته شدم."])
        self.assertEqual((e["source"]["name"], e["source"]["by"]), ("English Wiktionary: Persian", getdict.SOURCE))
        r = self.search("fa", "دست", False)
        own = dictdoor.entry("fa", r["groups"][0]["entries"][0]["id"])
        self.assertEqual([g["source"] for g in own["elsewhere"]], ["fa.bilingual"],
                         "the own entry's page names the bilingual one beside it")

    def test_every_other_caller_is_unchanged(self):
        # glossing, packs and units read owndict without the door's flag: no bilingual source for them
        self.assertEqual([x["key"] for x in owndict.sources("fa")], ["wiktionary"])
        for new in (False, True):
            with mock.patch.object(resolve, "OWN_READER", new):
                self.assertEqual(owndict.entries("fa", "شدن"), [])


if __name__ == "__main__":
    unittest.main()
