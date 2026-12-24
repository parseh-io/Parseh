#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Does a span say what the chunk's words mean? (lib/glosssense.py, a0.8.7)

    python3 -m unittest tests.test_glosssense

Each test gives the check a real chunk's unit as glossing records it (trimmed to what the check reads) and the span's
English words, and checks the verdict with the switch on, and that with it off every span is kept.  Standard
library and Parseh's own English stemmer only.
"""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import glosssense as GS      # noqa: E402


def U(lemma, upos, eq, alts=(), kind="word", **kw):
    w = {"lemma": lemma, "upos": upos, "equivalent": eq, "alts": [{"equivalent": a} for a in alts],
         "unit": {"kind": kind}, "evidence": {"chose": kw.pop("chose", "sense:0")}}
    w.update(kw)
    return w


class Check(unittest.TestCase):

    # tr 89 «Sofada» "on the couch": sofa is a hall, a hallway, a den; never a couch
    SOFA = {0: U("sofa", "NOUN", "hall", ["hallway", "den"])}
    SPAN = ["on", "the", "couch"]

    def run_on(self, words, span, links, **kw):
        with mock.patch.object(GS, "SENSE_CHECK", True):
            return GS.check("en", words, sorted(words), span, links, **kw)

    def test_tr89_contradicted_refused(self):
        self.assertEqual(self.run_on(self.SOFA, self.SPAN, {2: {0}}, action="F")[0], "refuse")

    def test_tr89_replaced(self):
        self.assertEqual(self.run_on(self.SOFA, self.SPAN, {2: {0}}, action="R"), ("replace", 2, "hall"))

    def test_off_keeps_every_span(self):
        with mock.patch.object(GS, "SENSE_CHECK", False):
            self.assertEqual(GS.check("en", self.SOFA, [0], self.SPAN, {2: {0}}), ("keep",))

    def test_an_inflection_agrees(self):
        # «taşlar» "the stones": stone, plural
        w = {0: U("taş", "NOUN", "stone", ["rock", "gem"])}
        self.assertEqual(self.run_on(w, ["the", "rocks"], {1: {0}}), ("keep",))

    def test_a_sense_of_several_words_by_its_head(self):
        # guardare "to look at": "looked" agrees
        w = {0: U("guardare", "VERB", "to look at")}
        self.assertEqual(self.run_on(w, ["she", "looked"], {1: {0}}), ("keep",))

    def test_replaced_as_the_word_was(self):
        # plural kept: "couches" -> "halls"
        self.assertEqual(self.run_on(self.SOFA, ["the", "couches."], {1: {0}}, action="R"), ("replace", 1, "halls."))

    def test_never_a_name_or_a_grammar_word(self):
        name = {0: U("Cinto", "PROPN", "Cinto", chose="name")}
        self.assertEqual(self.run_on(name, ["Belt"], {0: {0}}), ("keep",))
        gram = {0: U("di", "ADP", "of", kind="grammar")}
        self.assertEqual(self.run_on(gram, ["from"], {0: {0}}), ("keep",))

    def test_a_unit_with_no_sense_is_not_read(self):
        w = {0: U("pırıl", "ADV", "")}
        self.assertEqual(self.run_on(w, ["brightly"], {0: {0}}), ("keep",))

    def test_an_irregular_form_by_the_english_dictionary(self):
        # «Era una dichiarazione» "It was a declaration": was is a form of be (English's own dictionary)
        w = {0: U("essere", "VERB", "to be", ["to exist"])}
        heads = {"was": {"be"}, "hypotheses": {"hypothesis"}}
        with mock.patch.object(GS, "_en_heads", lambda x: heads.get(x.casefold(), set())):
            self.assertEqual(self.run_on(w, ["It", "was"], {1: {0}}), ("keep",))
            h = {0: U("Hypothese", "NOUN", "hypothesis")}
            self.assertEqual(self.run_on(h, ["the", "hypotheses"], {1: {0}}), ("keep",))

    def test_an_adverb_for_an_adjective(self):
        # it 113 «disse rabbioso.» "he said angrily."
        w = {0: U("rabbioso", "ADJ", "furious", ["angry", "rabid"])}
        with mock.patch.object(GS, "_en_heads", lambda x: set()):
            self.assertEqual(self.run_on(w, ["angrily."], {0: {0}}), ("keep",))

    def test_a_lemma_in_doubt_is_never_contradicted(self):
        # tr 90 «derdi.» "he would say.": the analyzer's dert (trouble), the look-up's first lemma demek
        w = {0: U("dert", "NOUN", "trouble", ["pain", "sorrow"], w="derdi")}
        first = {"derdi": "demek", "sofada": "sofa"}
        with mock.patch.object(GS, "_first_lemma", lambda code, s: first.get(s.casefold())), \
                mock.patch.object(GS, "_en_heads", lambda x: set()):
            self.assertEqual(self.run_on(w, ["he", "would", "say."], {2: {0}}, code="tr"), ("keep",))
            sofa = {0: U("sofa", "NOUN", "hall", ["hallway", "den"], w="Sofada")}
            self.assertEqual(self.run_on(sofa, self.SPAN, {2: {0}}, action="F", code="tr")[0], "refuse")

    def test_the_lookups_first_lemma(self):
        # it 75 «banca»: a headword itself, so its first lemma is banca (the analyzer's bancare is in doubt);
        # tr derdi: the form table's first row, demek; a word the dictionary does not know: None
        import sqlite3
        import lookup
        c = sqlite3.connect(":memory:")
        c.executescript("CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT);"
                        "CREATE TABLE form (entry_id INTEGER, form TEXT, note TEXT);"
                        "INSERT INTO entry VALUES (1, 'banca'), (2, 'demek'), (3, 'dert');"
                        "INSERT INTO form VALUES (2, 'derdi', 'aorist'), (3, 'derdi', 'accusative');")
        with mock.patch.object(lookup, "_conn", lambda code: c):
            self.assertEqual(GS._first_lemma("it", "banca"), "banca")
            self.assertEqual(GS._first_lemma("tr", "derdi"), "demek")
            self.assertIsNone(GS._first_lemma("ar", "فضحك"))
            self.assertTrue(GS.in_doubt("ar", U("فضح", "VERB", "to disgrace", w="فضحك")))
            with mock.patch.object(GS, "SENSE_DOUBT_NONE", False):    # fa 40 مشنگ: Persian's form table is empty
                self.assertFalse(GS.in_doubt("fa", U("مشنگ", "ADJ", "confused", ["Muggle"], w="مشنگ")))
            self.assertTrue(GS.in_doubt("it", U("bancare", "VERB", "to lay", w="banca")))
            self.assertFalse(GS.in_doubt("tr", U("demek", "VERB", "to say", w="derdi")))
            live = U("bancare", "VERB", "to lay")       # as glossing holds it: the unit's own phrase
            live["unit"]["phrase"] = "banca"
            self.assertTrue(GS.in_doubt("it", live))

    def test_another_gloss_language_keeps(self):
        with mock.patch.object(GS, "SENSE_CHECK", True):
            self.assertEqual(GS.check("it", self.SOFA, [0], ["divano"], {0: {0}}), ("keep",))


if __name__ == "__main__":
    unittest.main()
