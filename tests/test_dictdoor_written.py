# SPDX-License-Identifier: GPL-3.0-or-later
"""The written database at the Dictionary door (a0.8.7, the owner 2026-12-26: "it's additional dictionary entries
no?"; lib/writtensource.py, owndict's written=True): one more section after the bilingual dictionary's, under the
record's name and its credit whole; its entries open on their own page, explained in English (the record's
explained_in), so Translate and Gloss act on them by the language each text is written in; an example's translation
said as a person's.  A language with no file shows nothing of it.  On a fixture file, never the shipped data."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))

import dictdoor                         # noqa: E402
import dictdoor_harness                 # noqa: E402
import lookup                           # noqa: E402
import resolve                          # noqa: E402
import writtensource                    # noqa: E402

class WrittenSection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="ddw-")
        cls.dicts = os.path.join(cls.tmp, "dict")
        dictdoor_harness.fixture(cls.dicts)
        dictdoor_harness.bilingual_fixture(cls.dicts)
        cls.was = (lookup.DICT_DIR, dictdoor.STORE, writtensource.SHIPPED)
        dictdoor_harness.written_fixture(os.path.join(cls.tmp, "written"))
        lookup.DICT_DIR = cls.dicts
        dictdoor.STORE = os.path.join(cls.tmp, "kept")

    @classmethod
    def tearDownClass(cls):
        lookup.DICT_DIR, dictdoor.STORE, writtensource.SHIPPED = cls.was
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def search(self, code, q, new=True):
        with mock.patch.object(resolve, "OWN_READER", new), mock.patch.object(dictdoor, "_has_analyzer", lambda c: False):
            return dictdoor.search(code, q)

    def test_a_source_of_its_own_after_the_bilingual_with_its_credit_whole(self):
        ss = dictdoor.sources("fa")
        ids = [s["id"] for s in ss]
        self.assertEqual(ids[-2:], ["fa.bilingual", "fa.written-en"])
        w = ss[-1]
        self.assertEqual(w["name"], "Written entries (AI model)")
        self.assertEqual(w["by"], writtensource.credit()["by"])          # never shortened
        self.assertIn("AI model", w["by"])
        self.assertTrue(w["installed"])
        self.assertEqual(w["entries"], 2)

    def test_its_section_answers_after_the_bilingual_one(self):
        for new in (False, True):
            r = self.search("fa", "دست", new)
            order = [g["source"] for g in r["groups"] if g["entries"]]
            self.assertIn("fa.written-en", order, new)
            self.assertLess(order.index("fa.bilingual"), order.index("fa.written-en"), new)
            g = next(g for g in r["groups"] if g["source"] == "fa.written-en")
            self.assertEqual([e["headword"] for e in g["entries"]], ["دست"], new)
            self.assertIn("دست زدن", [u["headword"] for u in g["units"]], new)

    def test_a_head_only_it_has(self):
        r = self.search("fa", "دست زدن")
        self.assertEqual([g["source"] for g in r["groups"] if g["entries"]], ["fa.written-en"])

    def test_a_language_with_no_file_shows_nothing_of_it(self):
        self.assertNotIn("it.written-en", [s["id"] for s in dictdoor.sources("it")])
        r = self.search("it", "casa")
        self.assertFalse([g for g in r["groups"] if "written" in g["source"]])
        self.assertNotIn("Written entries", json.dumps(r, ensure_ascii=False))

    def test_its_entry_page_explained_in_english_its_example_a_persons_translation(self):
        g = next(g for g in self.search("fa", "دست")["groups"] if g["source"] == "fa.written-en")
        eid = g["entries"][0]["id"]
        self.assertTrue(eid.startswith("fa.written-en:"), eid)
        e = dictdoor.entry("fa", eid, to="en")
        self.assertEqual((e["explained_in"], e["trans_by"], e["source"]["id"]), ("en", "person", "fa.written-en"))
        self.assertEqual(e["source"]["by"], writtensource.credit()["by"])
        self.assertEqual([(s["key"], s["lang"]) for s in e["sentences"]], [("s0", "en"), ("s0.e0", "fa")])
        # only the Persian example is to translate and gloss, for a reader of English and of Italian alike (the owner, 12-30)
        self.assertEqual([s["key"] for s in dictdoor._work(e, "fa", "en")], ["s0.e0"])
        self.assertEqual([s["key"] for s in dictdoor._work(e, "fa", "it")], ["s0.e0"])
        page = dictdoor.entry_page("fa", eid)
        self.assertIn(eid, page if isinstance(page, str) else page.decode("utf-8"))

    def test_a_dictionarys_own_example_is_still_the_dictionarys(self):
        g = next(g for g in self.search("it", "casa")["groups"] if g["entries"])
        self.assertEqual(dictdoor.entry("it", g["entries"][0]["id"], to="en")["trans_by"], "dictionary")


if __name__ == "__main__":
    unittest.main()
