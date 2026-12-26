# SPDX-License-Identifier: GPL-3.0-or-later
"""A VERB PHRASE IN ITS CITATION FORM THAT NOTHING HERE KNOWS (lib/glossverbphrase.py, docs/glossing.md): recognised,
kept in the doubt, marked on the page and read first by the review; no gloss moves.  The dictionary is a stand-in here (a few verbs of this file's own invention), so
the module's rules are read alone; the phrases are written for these tests."""
import json
import os
import unittest
from unittest import mock

import glossing
import glossverbphrase as vp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# a stand-in dictionary: headword -> (pos, senses), per language
DICT = {
    "fa": {"نوشتن": ("verb", ["to write"]), "زدن": ("verb", ["to hit, to strike", "to play (an instrument)"]),
           "نامه": ("noun", ["letter, epistle", "message"]), "سنگ": ("noun", ["stone, rock", "weight"]),
           "سنگ زدن": None},
    "en": {"write": ("verb", ["To form letters"]), "lay": ("verb", ["To place down"]),
           "throw": ("verb", ["To hurl"])},
    "de": {"schreiben": ("verb", ["to write"]), "Brief": ("noun", ["letter"])},
    "fr": {"écrire": ("verb", ["to write"]), "lettre": ("noun", ["letter"])},
}


def entry_of(code, word):
    got = DICT.get(code.split(".")[0], {}).get(word)
    if not got:
        return None
    return {"headword": word, "pos": got[0], "senses": list(got[1])}


class Stand(unittest.TestCase):
    def setUp(self):
        p = mock.patch("lookup.entry_of", side_effect=entry_of)
        p.start()
        self.addCleanup(p.stop)
        q = mock.patch("owndict.entries", return_value=[])
        q.start()
        self.addCleanup(q.stop)
        os.environ.pop("PARSEH_VERB_PHRASE", None)


class WhatIsACitationForm(Stand):
    def test_the_verb_where_the_language_puts_it(self):
        self.assertEqual(vp.citation("fa", "نامه نوشتن.")["verb"], 1)
        self.assertIsNone(vp.citation("fa", "نوشتن نامه."))            # Persian puts it last
        self.assertEqual(vp.citation("fr", "écrire une lettre.")["verb"], 0)
        self.assertIsNone(vp.citation("fr", "une lettre écrire."))
        self.assertEqual(vp.citation("en", "to write a letter")["verb"], 1)

    def test_english_needs_its_mark(self):
        self.assertIsNone(vp.citation("en", "write a letter."))
        self.assertEqual(vp.citation("en", "To write a letter.")["mark"], [0])

    def test_the_word_as_written_is_a_verb_headword(self):
        self.assertIsNone(vp.citation("fa", "نامه نوشت."))              # a past form, no headword: a sentence
        self.assertIsNone(vp.citation("fa", "نوشتن سنگ."))              # the last word is a noun

    def test_a_verb_headword_that_is_no_citation_form_or_a_line_of_dialogue(self):
        DICT["fa"]["نبود"] = ("verb", ["was not"])
        try:
            self.assertIsNone(vp.citation("fa", "بهتر نبود."))     # the data's "ends": no infinitive
        finally:
            del DICT["fa"]["نبود"]
        self.assertIsNone(vp.citation("fa", "— نامه نوشتن."))
        self.assertIsNotNone(vp.citation("fa", "نامه نوشتن."))

    def test_one_word_alone_or_a_clause_is_none(self):
        self.assertIsNone(vp.citation("fa", "نوشتن."))
        self.assertIsNone(vp.citation("fa", "نامه، نوشتن."))
        self.assertIsNone(vp.citation("fa", "یک دو سه چهار پنج نوشتن."))   # more than MAX_WORDS

    def test_an_analyzer_that_reads_a_finite_verb_says_sentence(self):
        fin = lambda i: {"VerbForm": "Fin"} if i == 0 else {}
        self.assertIsNone(vp.citation("en", "to write is human", fin))
        self.assertIsNotNone(vp.citation("en", "to write a letter", lambda i: {}))

    def test_where_the_infinitive_is_also_finite_only_inf_stands(self):
        self.assertIsNone(vp.citation("de", "einen Brief schreiben."))  # no analyzer: sie schreiben, or to write
        inf = lambda i: {"VerbForm": "Inf"} if i == 2 else {}
        self.assertEqual(vp.citation("de", "einen Brief schreiben.", inf)["verb"], 2)

    def test_a_language_without_the_data_is_unchanged(self):
        with mock.patch.object(vp, "_RULES", {"xx": None}):
            self.assertIsNone(vp.citation("xx", "nama nulis."))

    def test_the_data_is_in_the_registry(self):
        rows = json.load(open(os.path.join(ROOT, "lib", "languages.json"), encoding="utf-8"))
        have = {c: r["verb_phrase"] for c, r in rows.items() if not c.startswith("_") and "verb_phrase" in r}
        for c, r in have.items():
            self.assertIn(r["verb"], ("first", "last"), c)
        self.assertEqual(have["en"].get("mark"), ["to"])
        self.assertTrue(have["de"].get("same_as_finite"))
        self.assertEqual(have["fa"]["verb"], "last")


class Unknown(Stand):
    def word_of(self, eqs):
        return lambda i: None if i is None or i >= len(eqs) else eqs[i]

    def setUp(self):
        super().setUp()
        self.w = self.word_of([{"equivalent": "letter", "alts": []}, {"equivalent": "to write"}])

    def test_an_invented_subject_is_no_witness(self):
        got = vp.unknown("fa", "en", "نامه نوشتن.", self.w, ["They wrote a letter.", "They write letters."])
        self.assertEqual(got, {"verb": "نوشتن"})

    def test_one_translation_or_two_that_differ_do_not_know_it(self):
        for said in ([], ["To write a letter"], ["To write a letter", "to send a letter"], ["to lay down"] * 2):
            self.assertEqual(vp.unknown("fa", "en", "نامه نوشتن.", self.w, said), {"verb": "نوشتن"}, said)

    def test_two_that_agree_know_it(self):
        self.assertIsNone(vp.unknown("fa", "en", "نامه نوشتن.", self.w, ["To write a letter", "to write the letter."]))

    def test_an_entry_knows_it(self):
        DICT["fa"]["سنگ زدن"] = ("verb", ["to throw stones, to stone"])
        try:
            self.assertIsNone(vp.unknown("fa", "en", "سنگ زدن.", self.w, ["They threw stones."]))
        finally:
            DICT["fa"]["سنگ زدن"] = None

    def test_a_sentence_and_a_language_without_the_data_are_never_marked(self):
        self.assertIsNone(vp.unknown("fa", "en", "او نامه نوشت.", self.w, []))
        self.assertIsNone(vp.unknown("ja", "en", "手紙を 書く", self.w, []))


class TheRecord(Stand):
    WORDS = [{"span": [0, 4], "equivalent": "letter", "alts": []}, {"span": [5, 10], "equivalent": "to write"}]

    def test_only_where_the_chunk_is_the_whole_sentence(self):
        tl = {"a": "They wrote."}
        self.assertIsNone(glossing._phrase_unknown("fa", "en", "نامه نوشتن و رفت.", 0, 10, self.WORDS, [0, 1], tl))
        self.assertEqual(glossing._phrase_unknown("fa", "en", "نامه نوشتن.", 0, 11, self.WORDS, [0, 1], tl),
                         {"verb": "نوشتن"})

    def test_stored_marked_and_read_first(self):
        import glossdoubt
        import glossreview
        for joint in ("whole", "fell back: no division"):
            d = glossing.doubt_stored({"joint": joint, "phrase": {"verb": "نوشتن"}}, [])
            self.assertEqual(d["phrase"], {"verb": "نوشتن"})
            self.assertEqual(glossdoubt.reasons(d, None), [glossdoubt.SAY["phrase"]])
            self.assertEqual([k for k, _w in glossreview.reasons(d, None)], ["phrase"])
        others = sum(v for k, v in glossreview.WEIGHT.items() if k != "phrase")
        self.assertGreater(glossreview.WEIGHT["phrase"], others + 1, "before every other reason together")

    def test_a_chunk_that_fell_back_for_anything_else_is_not_marked(self):
        import glossdoubt
        self.assertEqual(glossdoubt.reasons({"dv": 1, "joint": "fell back", "fell": "no division"}, None), [])


if __name__ == "__main__":
    unittest.main()
