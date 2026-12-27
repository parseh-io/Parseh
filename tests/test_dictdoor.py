# SPDX-License-Identifier: GPL-3.0-or-later
"""The Dictionary door's answers (a0.8.7, lib/dictdoor.py, docs/dictionary.md), on the fixture dictionaries of
tests/dictdoor_harness.py: what a search finds and how it says it found it, what it says where it finds nothing, an
entry's sentences, and what is kept -- in a temporary tree, never the checkout's dictionary/."""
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


class DictionaryDoor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="dd-")
        cls.dicts = os.path.join(cls.tmp, "dict")
        dictdoor_harness.fixture(cls.dicts)
        cls.was = (lookup.DICT_DIR, dictdoor.STORE)
        lookup.DICT_DIR = cls.dicts
        dictdoor.STORE = os.path.join(cls.tmp, "kept")

    @classmethod
    def tearDownClass(cls):
        lookup.DICT_DIR, dictdoor.STORE = cls.was
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def heads(self, r):
        return [(e["headword"], e["via"]) for e in r["entries"]]

    def test_the_word_itself_and_its_units(self):
        r = dictdoor.search("fa", "دست")
        self.assertEqual(self.heads(r), [("دست", "")])
        self.assertEqual([u["headword"] for u in r["units"]], ["دست از پا درازتر"])
        self.assertEqual(r["sources"][0]["licence"], "CC BY-SA 4.0")

    def test_a_form_leads_to_its_lemma(self):
        self.assertEqual(self.heads(dictdoor.search("fa", "رفتم")), [("رفتن", "form")])
        self.assertEqual(self.heads(dictdoor.search("it", "case")), [("casa", "form")])

    def test_the_endings_find_what_no_form_row_lists(self):
        # no form row for کتاب‌ها: the readers' own rules take -hā off, with nothing but the dictionary here -- and no
        # analyzer, whatever this computer has installed (core's tree has one, which reads it first)
        with mock.patch.object(dictdoor, "_has_analyzer", lambda c: False):
            r = dictdoor.search("fa", "کتاب‌ها")
        self.assertEqual(self.heads(r), [("کتاب", "lemma")])
        self.assertIn("endings", r["tried"])
        self.assertTrue(r["entries"][0]["how"])

    def test_with_an_analyzer_its_lemma_comes_before_the_endings(self):
        # the other condition, made here: an analyzer that reads کتاب‌ها as کتاب finds it, and the endings are not needed
        with mock.patch.object(dictdoor, "_has_analyzer", lambda c: True), \
                mock.patch.object(dictdoor, "_analyzer_lemmas", lambda c, w: ["کتاب"] if w == "کتاب‌ها" else []):
            r = dictdoor.search("fa", "کتاب‌ها")
        self.assertEqual([e["headword"] for e in r["entries"]], ["کتاب"])
        self.assertIn("analyzer", r["tried"])

    def test_nothing_found_says_why(self):
        r = dictdoor.search("it", "andavo")
        self.assertEqual(r["entries"], [])
        self.assertEqual(r["nowhere"], [{"lemma": "andare", "source": "it.wiktionary"}])
        self.assertTrue(r["missing"], "nothing found, and nothing said of what would find more")
        self.assertTrue(all(m["why"] for m in r["missing"]))

    def test_what_would_find_more_speaks_of_endings_only_where_the_language_has_them(self):
        # lib/lang/zh.lookup.json declares "affixes": [] (Chinese does not inflect): no inflected forms, no endings;
        # Japanese, Persian and Turkish declare their endings; English has no rules file, and says it has none
        with mock.patch.object(dictdoor, "_has_analyzer", lambda c: False), \
                mock.patch.object(dictdoor, "_has_bilingual", lambda c: False):
            said = {c: " ".join(m["why"] for m in dictdoor.missing(c)) for c in ("zh", "ja", "fa", "tr", "en")}
            what = {c: [m["what"] for m in dictdoor.missing(c)] for c in said}
        self.assertNotIn("inflected", said["zh"])
        self.assertNotIn("endings", said["zh"])
        self.assertEqual(what["zh"], ["analyzer", "bilingual"], "what would find more is still named")
        self.assertNotIn("endings", said["ja"])
        for c, name in (("fa", "Persian"), ("tr", "Turkish")):
            self.assertEqual(said[c], "A linguistic analyzer for %s would read an inflected form as its dictionary "
                             "word (Settings → Linguistic analysis, on a computer). The %s dictionary of Reading "
                             "help knows more inflected forms (Settings → Reading help)." % (name, name))
        self.assertEqual(what["en"], ["analyzer", "bilingual", "endings"])

    def test_a_language_with_none_installed(self):
        r = dictdoor.search("tr", "ev")
        self.assertEqual(r["entries"], [])
        self.assertEqual([m["what"] for m in r["missing"]], ["dictionary"])
        self.assertTrue(r["sources"] and not any(s["installed"] for s in r["sources"]))

    def test_arabic_without_its_analyzer_says_many_forms_need_it(self):
        # the forms lane's measure (12-25): without the analyzer ar.own.wiktionary leaves 12.9 % of running words
        # unfound (7.1 % with it), ar.own.wikidata 22.7 % (16.9 %): said on every Arabic search, found or not
        with mock.patch.object(dictdoor, "_has_analyzer", lambda c: False):
            n = dictdoor.notice("ar")
            self.assertTrue(n and n["what"] == "analyzer", n)
            self.assertIn("analyzer", n["why"])
            self.assertIn("many", n["why"].lower())
            self.assertEqual(dictdoor.search("ar", "كتاب")["notice"], n)
            self.assertIsNone(dictdoor.notice("it"), "said only where it was measured")
        with mock.patch.object(dictdoor, "_has_analyzer", lambda c: True):
            self.assertIsNone(dictdoor.notice("ar"))

    def test_every_place_that_names_a_dictionary_carries_its_credit_whole(self):
        # a licence may ask for its wording (zh.moe, CC BY-ND 3.0 TW: the Ministry's sentence with its version, the dict
        # lane 12-25): credit.by travels with the source wherever the door names it, as declared, never shortened
        import owndict
        by = (owndict.declared("fa.wiktionary")[1].get("credit") or {}).get("by")
        self.assertTrue(by)
        self.assertEqual(next(x for x in dictdoor.sources("fa") if x["id"] == "fa.wiktionary")["by"], by)
        r = dictdoor.search("fa", "دست")
        self.assertEqual(next(g for g in r["groups"] if g["source"] == "fa.wiktionary")["by"], by)
        e = dictdoor.entry("fa", r["entries"][0]["id"])
        self.assertEqual(e["source"]["by"], by)
        self.assertTrue(all(g.get("by") is not None for g in e.get("elsewhere") or ()))

    def test_a_dictionary_never_derived_from_is_still_shown_whole(self):
        # "derive": false (zh.moe, CC BY-ND 3.0 TW): owndict.entries leaves such a source out unless the caller says
        # quoted=True; the door shows each entry whole with its credit, so it says so -- its search and the same word
        # in another dictionary find it as before (the dict lane's 149730d9, core's and the coordinator's ruling)
        import owndict
        real = owndict._all
        with mock.patch.object(owndict, "_all", lambda code, *a, **k: [dict(x, derive=False) for x in real(code, *a, **k)]):
            self.assertEqual(owndict.entries("fa", "دست"), [], "the stand-in did not mark the source never derived from")
            r = dictdoor.search("fa", "دست")
            self.assertEqual(self.heads(r), [("دست", "")])
            self.assertEqual(self.heads(dictdoor.search("fa", "رفتم")), [("رفتن", "form")])
            e = dictdoor.entry("fa", r["entries"][0]["id"])
            self.assertEqual(e["headword"], "دست")

    def test_another_spelling_of_the_same_letters_finds_the_entry(self):
        # letters.variants (core's, as resolve.find uses it): a simplified 书 finds the traditional 書 as stored, the
        # way said; here a made-up variant of دست stands in for it
        with mock.patch.object(dictdoor, "_variants", lambda c, w: [("دست", "a made-up spelling")] if w == "دصت" else []):
            r = dictdoor.search("fa", "دصت")
        self.assertEqual([e["headword"] for e in r["entries"]], ["دست"])
        self.assertIn("variant", r["tried"])
        self.assertIn("a made-up spelling", " ".join(str(e["how"]) for e in r["entries"]))

    def test_prefix_suggestions(self):
        r = dictdoor.search("fa", "رف")
        self.assertIn("رفتن", [s["headword"] for s in r["starting"]])

    def test_an_entry_its_sentences_and_what_is_kept(self):
        eid = dictdoor.search("fa", "دست")["entries"][0]["id"]
        e = dictdoor.entry("fa", eid, "en")
        self.assertEqual([s["n"] for s in e["senses"]], [0, 1], "the page's order")
        self.assertEqual([s["key"] for s in e["sentences"]], ["s0", "s0.e0", "s1"])
        h = e["sentences"][1]["hash"]
        self.assertEqual(dictdoor.keep("fa", eid, "en", "translation", {h: {"text": "He raised his hand."},
                                                                        "nohash": {"text": "x"}}), 1)
        e2 = dictdoor.entry("fa", eid, "en")
        self.assertEqual(e2["kept"]["translation"][h]["text"], "He raised his hand.")
        self.assertEqual(dictdoor.entry("fa", eid, "it")["kept"]["translation"], {})
        self.assertTrue(os.path.isfile(dictdoor._file("fa", eid)))
        self.assertTrue(dictdoor._file("fa", eid).startswith(self.tmp))

    def test_the_review_is_offered_only_where_parseh_was_unsure(self):
        # no gloss kept, nothing doubtful: the entry's page offers no review (lib/glossreview.py's surface "entry",
        # whose own round trip is tests/test_glossreview.Entry; the page's, tests/dictdoor_cards.mjs)
        self.assertFalse(hasattr(dictdoor, "REVIEW_SKILL"))
        eid = dictdoor.search("fa", "دست")["entries"][0]["id"]
        self.assertEqual(dictdoor.entry("fa", eid)["review"]["chunks"], 0)

    def test_the_entry_page_carries_what_draws_a_vocabulary_line(self):
        # a gloss's vocabulary line is in the books' macros (\dw ...): the page draws it by lib/vocline.js and the
        # language's registry record, never as the raw macros
        import html as H
        import json
        import re
        eid = dictdoor.search("fa", "دست")["entries"][0]["id"]
        page = dictdoor.entry_page("fa", eid)
        self.assertIn('<script src="/lib/vocline.js"', page)
        # the gloss job's "Send to <computer>" panel is lib/jobs.js's: without it a device's press only says the 409
        self.assertLess(page.index('src="/lib/jobs.js"'), page.index('src="/lib/dictdoor.js"'))
        rec = json.loads(H.unescape(re.search(r'data-lang="([^"]*)"', page).group(1)))
        self.assertEqual((rec["code"], rec["dir"]), ("fa", "rtl"))
        self.assertEqual(len(rec["vb_labels"]), 2)
        # and the result page, whose cards draw a gloss too (driven 12-26: کتاب's card showed "\dw{مجموعه}{majmu'e}")
        page = dictdoor.search_page("fa", "دست")
        self.assertIn('<script src="/lib/vocline.js"', page)
        rec = json.loads(H.unescape(re.search(r'data-lang="([^"]*)"', page).group(1)))
        self.assertEqual((rec["code"], rec["dir"]), ("fa", "rtl"))


if __name__ == "__main__":
    unittest.main()


class TheDoorUnderTheNewLookup(unittest.TestCase):
    """Round three of the dict lane (the coordinator's point 5): under the new lookup (the language's "new_lookup",
    lib/resolve.py) the door's own temporary ways (variants, another dictionary's form rows, the analyzer's lemma,
    the bilingual look-up, the endings) are steps of the one resolver, under its guards: a form the resolver leaves
    unanswered is shown unanswered, never a way's unguarded guess; the ways are still named as tried.  Under the
    established lookup they still run."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="ddn-")
        cls.dicts = os.path.join(cls.tmp, "dict")
        dictdoor_harness.fixture(cls.dicts)
        cls.was = (lookup.DICT_DIR, dictdoor.STORE)
        lookup.DICT_DIR = cls.dicts
        dictdoor.STORE = os.path.join(cls.tmp, "kept")

    @classmethod
    def tearDownClass(cls):
        lookup.DICT_DIR, dictdoor.STORE = cls.was
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def search(self, new):
        import resolve
        with resolve.reader("fa", new), \
                mock.patch.object(dictdoor, "_has_analyzer", lambda c: True), \
                mock.patch.object(dictdoor, "_analyzer_lemmas", lambda c, w: ["دست"] if w == "دسزز" else []), \
                mock.patch.object(resolve, "_lemmas", return_value=[]):
            return dictdoor.search("fa", "دسزز")

    def test_no_way_of_its_own(self):
        r = self.search(True)
        self.assertEqual(r["entries"], [])
        self.assertIn("analyzer", r["tried"])

    def test_the_ways_under_the_established_lookup(self):
        self.assertEqual([e["headword"] for e in self.search(False)["entries"]], ["دست"])

    def test_of_several_lemmas_the_commoner_first(self):
        # the UI review: می‌روم showed رُفتن (to sweep) before رفتن (to go); under both lookups, in the page's answer
        import owndict
        import resolve
        two = [{"id": "fa.wiktionary:%d" % n, "headword": h, "source": "fa.wiktionary", "pos": "verb", "via": "form",
                "senses": []} for n, h in ((1, "رُفْتَن"), (2, "رفتن"))]
        for new in (False, True):
            with resolve.reader("fa", new), mock.patch.object(owndict, "entries", lambda *a, **k: list(two)), \
                    mock.patch.object(resolve, "witnesses", lambda c, w: ([], ["رفتن"])), \
                    mock.patch.object(resolve, "_sounds", lambda c, h: ["raftan", "ruftan"]):
                r = dictdoor.search("fa", "می‌روم")
            self.assertEqual([e["headword"] for e in r["entries"]], ["رفتن", "رُفْتَن"])
