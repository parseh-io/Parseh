#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The span rules (lib/glossspan.py, run in glossing's namespace; docs/glossing.md "A span of the translation").

    python3 -m unittest discover -s tests -p test_glossspan.py

Each rule the span lane builds stands behind its own switch, off until it is measured; each test here drives the
sentence its rule was built for, first with the switch as it is (the red: what the head says), then with it on.
No analyzer, no translator, no model: the words are made here as glossing makes them.  Standard library only.
"""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (os.path.join(ROOT, "lib"), os.path.join(ROOT, "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import glossing as G          # noqa: E402
import glosstranslate         # noqa: E402


def tw_of(t):
    ts = glosstranslate.words(t)
    return ts, [t[a:b].casefold() for a, b in ts]


class CurlyApostrophe(unittest.TestCase):
    """S-guard-fold-apostrophe: «doesn’t» is a negation as «doesn't» is (NEG_CURLY)."""

    def test_the_curly_negation_is_a_negation(self):
        with mock.patch.object(G, "NEG_CURLY", False):
            self.assertIsNone(G.NEGATION.search("He doesn’t know."))         # the red: the head misses it
            self.assertTrue(G.NEGATION.search("He doesn't know."))
        with mock.patch.object(G, "NEG_CURLY", True):
            self.assertTrue(G.NEGATION.search("He doesn’t know."))
            self.assertTrue(G.NEGATION.search("He doesn't know."))
            self.assertIsNone(G.NEGATION.search("He knows it’s true."))

    def test_the_writers_guard_keeps_a_curly_negation(self):
        # a written «doesn’t» for a composed "does not know": not «a negation dropped»
        g = lambda: G._written_guards("en", "he doesn’t know", "he does not know", [], set(), None, "")
        with mock.patch.object(G, "NEG_CURLY", False):
            self.assertEqual(g(), "a negation dropped")
        with mock.patch.object(G, "NEG_CURLY", True):
            self.assertIsNone(g())


def units(rows, code="it"):
    """The units _complete_span is given, from a recorded call: [kind, phrase, verb, upos]."""
    out = []
    for kind, phrase, verb, upos in rows:
        w = {"unit": {"kind": kind}, "upos": upos, "alts": [], "equivalent": phrase, "endings": []}
        out.append({"unit": {"kind": kind}, "phrase": phrase, "verb": verb, "word": w, "code": code})
    return out


class CompleteAsTranslated(unittest.TestCase):
    """A2 adds a chunk's small word only where the translation has it beside the span (COMPLETE_AS_TRANSLATED).
    Each case is a call recorded on the it-en red list at da048111 (the it-en oracle's 13 + 26 rows spoiled after the
    span was taken): the span, the units as glossing passed them, the sentence's translation."""

    def both(self, en, rows, t):
        a = t.index(en)
        G._span_from_note(en, t, a, a + len(en))
        with mock.patch.object(G, "COMPLETE_AS_TRANSLATED", False):
            off = G._complete_span("en", en, units(rows))
        with mock.patch.object(G, "COMPLETE_AS_TRANSLATED", True):
            on = G._complete_span("en", en, units(rows))
        return off, on

    T13 = ("She, frightened, stopped resisting and grabbed the envelope as she looked anxiously at me, studying what "
           "was the truth, my scream of hatred or the word of love with which she was granted everything she desired.")
    T21 = ("Probably she had let herself be taken in order to free herself from the troubling protection of the Copler, "
           "and it must have been a very painful surprise for her to realize that she had been given in vain")
    T4 = ("Before I left, I pulled the envelope out of my pocket again that I told you about good intentions because a "
          "good purpose had created it.")

    def test_it_13_no_preposition_the_translation_does_not_have(self):
        off, on = self.both("stopped resisting", [["word", "stopped", True, "VERB"], ["grammar", "from the", False, "ADP"],
                                                  ["word", "resisting", True, "VERB"]], self.T13)
        self.assertEqual(off, "stopped from resisting")
        self.assertEqual(on, "stopped resisting")

    def test_it_13_no_pronoun_after_a_complete_clause(self):
        off, on = self.both("everything she desired", [["grammar", "everything", False, "DET"],
                                                       ["grammar", "that", False, "PRON"], ["word", "what", False, "ADV"],
                                                       ["grammar", "it", False, "PRON"], ["grammar", "", False, "AUX"],
                                                       ["word", "had desired", True, "VERB"]], self.T13)
        self.assertEqual(off, "everything she desired it")
        self.assertEqual(on, "everything she desired")

    def test_it_21_no_pronoun_the_translation_has_elsewhere(self):
        off, on = self.both("Probably she", [["word", "Probably", False, "ADV"], ["grammar", "it", False, "PRON"]],
                            self.T21)
        self.assertEqual(off, "Probably she it")
        self.assertEqual(on, "Probably she")

    def test_it_4_no_preposition_where_the_translation_has_another(self):
        off, on = self.both("good intentions", [["grammar", "of the", False, "ADP"], ["word", "good", False, "ADJ"],
                                                ["word", "intentions", False, "NOUN"]], self.T4)
        self.assertEqual(off, "of good intentions")
        self.assertEqual(on, "good intentions")

    def test_a_word_the_translation_has_beside_the_span_is_added_in_its_place(self):
        # the small word the translation has just before the span: taken, in the translation's order and case
        off, on = self.both("good intentions", [["grammar", "about", False, "ADP"], ["word", "good", False, "ADJ"],
                                                ["word", "intentions", False, "NOUN"]], self.T4)
        self.assertEqual(off, on)
        self.assertEqual(on, "about good intentions")

    def test_a_span_of_unknown_source_is_completed_as_before(self):
        rows = [["grammar", "of the", False, "ADP"], ["word", "zzz", False, "NOUN"]]
        with mock.patch.object(G, "COMPLETE_AS_TRANSLATED", True):
            on = G._complete_span("en", "zzz qqq", units(rows))
        with mock.patch.object(G, "COMPLETE_AS_TRANSLATED", False):
            off = G._complete_span("en", "zzz qqq", units(rows))
        self.assertEqual(on, off)


class ElidedClaims(unittest.TestCase):
    """en-fr 14, 28, 4 (diag-d's trace on tree 2c8b): an elided form of the gloss language («l'autre», «l'a»,
    «j’aime») hides the word a unit claims; ELIDED_CLAIMS cuts the elision by the gloss language's own table
    (glossunits.recipe(gloss)["elisions"]) before matching, so «autre» is found in «l'autre»."""

    def word(self, eq, kind="word"):
        return {"unit": {"kind": kind, "words": ["x"]}, "evidence": {"chose": "translation"}, "equivalent": eq,
                "alts": []}

    def claims(self, on, gloss, eq, translation):
        sp = G._tspans(translation)
        tcase = [translation[a:b] for a, b in sp]
        tw = [x.casefold() for x in tcase]
        with mock.patch.object(G, "ELIDED_CLAIMS", on):
            return G._claims(gloss, self.word(eq), tw, tcase)

    def test_en_fr_14_other_in_l_autre(self):
        t = "groupe à l'autre avec des"
        self.assertEqual(self.claims(False, "fr", "autre", t), set())
        self.assertEqual(self.claims(True, "fr", "autre", t), {2})

    def test_curly_apostrophe_is_the_same(self):
        t = "groupe à l’autre avec des"
        self.assertEqual(self.claims(True, "fr", "autre", t), {2})

    def test_a_word_that_only_begins_like_an_elision_is_not_cut(self):
        # «lait» is no elision (no apostrophe): nothing cut, nothing found for «ait»
        self.assertEqual(self.claims(True, "fr", "ait", "le lait"), set())

    def test_a_language_without_elisions_is_unchanged(self):
        t = "the other one"
        self.assertEqual(self.claims(True, "en", "other", t), self.claims(False, "en", "other", t))


class ClosedClassNeverMissing(unittest.TestCase):
    """es-en 18 «Yo seré su madre» (diag-a's trace on a7d81312): the copula ser and the possessive su are units of
    kind "word" nothing claims ("will be", "her"), so the right span was refused («a unit not in the span») and the
    part line said "I was about his mother". CLOSED_CLASS: a unit of a closed grammatical class (a determiner, an
    auxiliary or copula by the analyzer or the language's own auxiliaries list, a unit that means only one of the
    gloss language's auxiliaries: tener "to have") never makes a span lose a unit."""

    OFF = {k: False for k in ("WHOLE_MEANING", "SPAN_END", "VERB_FITS", "PERSON_AGREES", "SAME_CLAUSE",
                              "ONLY_SENSE", "VERB_CLAIMED", "NEG_KEPT")}

    def w(self, lemma, eq, kind, upos, code="es"):
        return {"span": [0, 1], "unit": {"kind": kind, "words": [lemma], "lemma": lemma}, "lemma": lemma,
                "upos": upos, "equivalent": eq, "evidence": {"chose": "translation"}, "alts": [], "endings": [],
                "code": code, "marker": None}

    def accept(self, on, words, t, composed):
        sp = G._tspans(t)
        tc = [t[a:b] for a, b in sp]
        tw = [x.casefold() for x in tc]
        claimed = {}
        for i, x in enumerate(words):
            for k in G._claims("en", x, tw, tc):
                claimed.setdefault(k, set()).add(i)
        with mock.patch.multiple(G, CLOSED_CLASS=on, **self.OFF):
            return G._span_accept("en", words, list(range(len(words))), 0, 0, len(tw) - 1, claimed, t, sp, tw,
                                  composed=composed)

    def madre(self, su_upos="DET", ser_upos="AUX"):
        return [self.w("yo", "I", "grammar", "PRON"), self.w("ser", "to be", "word", ser_upos),
                self.w("su", "about", "word", su_upos), self.w("madre", "mother", "word", "NOUN")]

    def test_es_18_the_copula_and_the_possessive_need_no_claim(self):
        t = "I will be her mother."
        self.assertIsNone(self.accept(False, self.madre(), t, "I was about his mother"))
        self.assertEqual(self.accept(True, self.madre(), t, "I was about his mother"), "I will be her mother")

    def test_ser_by_the_languages_own_auxiliaries_where_the_parse_says_verb(self):
        t = "I will be her mother."
        self.assertEqual(self.accept(True, self.madre(ser_upos="VERB"), t, "I was about his mother"),
                         "I will be her mother")

    def test_tener_meaning_have_is_the_gloss_languages_auxiliary(self):
        words = [self.w("tener", "to have", "word", "VERB"), self.w("hambre", "hunger", "word", "NOUN")]
        self.assertIsNone(self.accept(False, words, "had hunger", "have hunger"))
        self.assertEqual(self.accept(True, words, "had hunger", "have hunger"), "had hunger")

    def test_a_content_unit_still_must_be_said(self):
        # madre is no closed class: a span without "mother" stays refused
        self.assertIsNone(self.accept(True, self.madre(), "I will be her friend.", "I was about his mother"))


class BorrowedLeadSaysIt(unittest.TestCase):
    """es-en 2.17 «en su seno» → "in about her bosom", 35.9 «logró su deseo» → "achieved about her wish" (eval-b's
    first read; diag-a's trace): the borrowed part took the translation's own determiner ("her") before its word,
    and the closed-class unit (su, composed by its doubtful first meaning "about") was kept beside it.
    BORROWED_LEAD: a composed part of a closed-class unit is not said beside a borrowed part that opens with a
    determiner of the gloss language no unit claims (its own rendering of that unit)."""

    def w(self, lemma, eq, kind, upos):
        return {"span": [0, 1], "unit": {"kind": kind, "words": [lemma], "lemma": lemma}, "lemma": lemma,
                "upos": upos, "equivalent": eq, "evidence": {"chose": "translation"}, "alts": [], "endings": [],
                "code": "es", "marker": None}

    def parts(self, on, t, ws, said):
        sp = G._tspans(t)
        tw = [t[a:b].casefold() for a, b in sp]
        ca = G._claimed_all("en", ws, t, sp, tw)
        with mock.patch.object(G, "BORROWED_LEAD", on):
            return G._compose_parts("es", "en", list(range(len(ws))), ws, list(range(len(ws))), dict(said), t, sp,
                                    tw, ca)[0]

    def seno(self):
        return [self.w("en", "in", "grammar", "ADP"), self.w("su", "about", "word", "DET"),
                self.w("seno", "bosom", "word", "NOUN")]

    def test_es_2_17_in_her_bosom(self):
        t = "She held the child in her bosom."
        said = {0: "in", 1: "about", 2: "bosom"}
        self.assertEqual(self.parts(False, t, self.seno(), said), ["in", "about", "her bosom"])
        self.assertEqual(self.parts(True, t, self.seno(), said), ["in", "her bosom"])

    def test_es_35_9_achieved_her_wish(self):
        ws = [self.w("lograr", "to achieve", "word", "VERB"), self.w("su", "about", "word", "DET"),
              self.w("deseo", "wish", "word", "NOUN")]
        said = {0: "achieved", 1: "about", 2: "wish"}
        self.assertEqual(self.parts(True, "He finally achieved her wish.", ws, said), ["achieved", "her wish"])

    def test_no_determiner_borrowed_keeps_the_composed_part(self):
        # the translation says "bosom" bare: nothing stands for su, so its part stays (the judgement's to mend)
        said = {0: "in", 1: "about", 2: "bosom"}
        self.assertEqual(self.parts(True, "She held the child in bosom.", self.seno(), said),
                         self.parts(False, "She held the child in bosom.", self.seno(), said))


if __name__ == "__main__":
    unittest.main()
