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


class JudgeRedRows(unittest.TestCase):
    """judge()'s red rows, written before it existed (expected failures until built; es 12.2's repair still is), from the reference:
    lane A's Italian shares that lack or add only an EDGE word against the reader's copy
    (~/.cache/parseh-a087-distribute/work/detail-it-en.json) and diag-a's es-en K rows. The share is given in the
    form agreed with lane A (design page, section 12): stretches as word places, per word its strength and runner-up
    chunk, per unit the share words that answer it, the unowned words touching the edges, "unexpressed"."""

    def w(self, lemma, eq, kind, upos, code="it", feats=None):
        return {"span": [0, 1], "unit": {"kind": kind, "words": [lemma], "lemma": lemma}, "lemma": lemma,
                "upos": upos, "equivalent": eq, "evidence": {"chose": "translation"}, "alts": [], "endings": [],
                "code": code, "marker": None, "feats": feats}

    def tr(self, by, text):
        sp = G._tspans(text)
        return {"by": by, "text": text, "spans": sp, "tw": [text[a:b].casefold() for a, b in sp]}

    def share(self, t, lo, hi, units, strength=0.5, words=None, edges=(), unexpressed=False):
        return {"j": 0, "stretches": [[lo, hi]] if lo is not None else [],
                "text": t["text"][t["spans"][lo][0]:t["spans"][hi][1]] if lo is not None else "",
                "strength": strength, "unexpressed": unexpressed, "units": units, "edges": list(edges),
                "words": words if words is not None else [{"k": k, "strength": strength, "runner_up": None}
                                                          for k in range(lo, hi + 1)] if lo is not None else []}

    ON = {k: True for k in ("JUDGE_EDGES", "JUDGE_SUBJECT", "JUDGE_ARTICLE", "JUDGE_CHOOSE", "JUDGE_NEIGHBOUR_EDGES")}

    def judge(self, code, chunk, words, shares, trs):
        with mock.patch.multiple(G, **self.ON):     # the rules are off by default until each passes alone
            return G.judge(code, "en", chunk, words, shares, trs)

    def test_it_29_the_subject_the_verb_says_joins_from_the_edge(self):
        # «fosse stato la colpa»: the share "were the fault" lacks "it", the unowned word before it; the verb's
        # third person singular says it
        t = self.tr("nllb", "As I ran home, I also had the courage to attack the social order, as if it were the "
                            "fault of my past.")
        k = t["tw"].index("were")
        ws = [self.w("essere", "to be", "word", "AUX", feats={"person": 3, "number": "sing"}),
              self.w("il", "the", "grammar", "DET"), self.w("colpa", "fault", "word", "NOUN")]
        got = self.judge("it", "fosse stato la colpa", ws,
                         {"nllb": self.share(t, k, k + 2, {0: [k], 1: [k + 1], 2: [k + 2]}, edges=[k - 1])}, [t])
        self.assertEqual((got["line"], got["outcome"]), ("it were the fault", "repair"))

    def test_it_67_the_first_person_joins_from_the_edge(self):
        t = self.tr("nllb", "For me, this was obvious, because I saw him clearly outside, living in others and not in "
                            "me, that usurer Vitangelo Moscarda.")
        k = t["tw"].index("saw")
        ws = [self.w("lo", "him", "grammar", "PRON"),
              self.w("vedere", "to see", "word", "VERB", feats={"person": 1, "number": "sing"}),
              self.w("bene", "well", "word", "ADV"), self.w("fuori", "outside", "word", "ADV")]
        got = self.judge("it", "lo vedevo bene fuori,", ws,
                         {"nllb": self.share(t, k, k + 3, {0: [k + 1], 1: [k], 2: [k + 2], 3: [k + 3]},
                                             edges=[k - 1])}, [t])
        self.assertEqual(got["line"], "I saw him clearly outside")

    def test_it_136_the_possessive_for_the_chunks_article(self):
        # «la chitarra»: quickmt's share "guitar"; the unowned "her" before it stands where the chunk has its article
        t = self.tr("quickmt", "Nuto had brought her guitar and instead of flipping, she played.")
        k = t["tw"].index("guitar")
        ws = [self.w("il", "the", "grammar", "DET"), self.w("chitarra", "guitar", "word", "NOUN")]
        got = self.judge("it", "la chitarra", ws, {"quickmt": self.share(t, k, k, {1: [k]}, edges=[k - 1])}, [t])
        self.assertEqual(got["line"], "her guitar")

    def test_it_100_a_neighbours_verb_at_a_weak_edge_is_trimmed(self):
        # «come un cane.»: NLLB's share "followed like a dog"; "followed" is answered by no unit of the chunk and
        # its runner-up chunk (1, «e la cognata dietro») holds it more strongly
        t = self.tr("nllb", "I walked out almost immediately, and the sister-in-law followed like a dog.")
        k = t["tw"].index("followed")
        ws = [self.w("come", "like", "grammar", "ADP"), self.w("un", "a", "grammar", "DET"),
              self.w("cane", "dog", "word", "NOUN")]
        words = [{"k": k, "strength": 0.2, "runner_up": [1, 0.7]}] + \
            [{"k": x, "strength": 0.8, "runner_up": None} for x in range(k + 1, k + 4)]
        got = self.judge("it", "come un cane.", ws,
                         {"nllb": self.share(t, k, k + 3, {0: [k + 1], 1: [k + 2], 2: [k + 3]}, words=words)}, [t])
        self.assertEqual(got["line"], "like a dog")

    @unittest.expectedFailure
    def test_es_12_2_a_sure_unit_against_a_weak_share_is_repaired(self):
        # K row «consigo misma»: quickmt's share «himself» (NLLB: unexpressed); misma is feminine, so the reflexive
        # consigo says is "herself" (constructed translation around the recorded share)
        t = self.tr("quickmt", "It always cost him a terrible struggle himself to overcome this disgust.")
        k = t["tw"].index("himself")
        ws = [self.w("consigo", "with himself", "word", "PRON", code="es"),
              self.w("mismo", "itself", "word", "ADJ", code="es", feats={"gender": "fem"})]
        got = self.judge("es", "consigo misma", ws,
                         {"quickmt": self.share(t, k, k, {0: [k]}, strength=0.2),
                          "nllb": self.share(t, None, None, {}, unexpressed=True)}, [t])
        self.assertEqual((got["line"], got["outcome"]), ("with herself", "repair"))

    def test_es_103_8_unexpressed_by_both_goes_on(self):
        # K row «para ello»: neither translation says it: no line here (lane B, then the composed line)
        t = self.tr("nllb", "To end the division of the Church, he had decided to go in search of his adversary.")
        ws = [self.w("para", "for", "grammar", "ADP", code="es"), self.w("ello", "it", "word", "PRON", code="es")]
        got = self.judge("es", "para ello", ws, {"nllb": self.share(t, None, None, {}, unexpressed=True)}, [t])
        self.assertEqual((got["line"], got["outcome"]), (None, "refuse"))

    def test_es_22_1_a_doubtful_unit_never_overrules_the_share(self):
        # K row hospiciana: no English sense, so the unit is doubtful and the share stands (votes never veto)
        t = self.tr("nllb", "And those expressions of gratitude were repeated by the hospice nurse like a lesson.")
        lo, hi = t["tw"].index("of"), t["tw"].index("nurse")
        ws = [self.w("de", "of", "grammar", "ADP", code="es"), self.w("gratitud", "gratitude", "word", "NOUN", code="es"),
              self.w("repetir", "to repeat", "word", "VERB", code="es"), self.w("el", "the", "grammar", "DET", code="es"),
              self.w("hospiciano", "", "word", "NOUN", code="es")]
        got = self.judge("es", "de gratitud repetíalas la hospiciana", ws,
                         {"nllb": self.share(t, lo, hi, {1: [lo + 1], 2: [lo + 3]}, strength=0.6)}, [t])
        self.assertEqual((got["line"], got["outcome"]), (t["text"][t["spans"][lo][0]:t["spans"][hi][1]], "stand"))


class GrammarExplains(unittest.TestCase):
    """en-fr 28 «she filled it» → «elle l'a remplie», 4 «and I like…» → «Et j’aime les…» (diag-d's trace on
    ebc1b453): the gloss language's small words stand unclaimed in the span and refuse it («a word nothing
    explains»: «elle», «l'a», «et», «les»). GRAMMAR_EXPLAINS: such a word is explained where a word of the chunk
    gives it among its candidates (w["senses_any"], the grammar words' set-aside ones included) or as its
    equivalent; an elided form by its full form and its rest. And a span refused for a unit it does not say marks
    that unit w["span_blamed"] for core's record."""

    OFF = CloseClassOff = {k: False for k in ("WHOLE_MEANING", "SPAN_END", "VERB_FITS", "PERSON_AGREES",
                                                "SAME_CLAUSE", "ONLY_SENSE", "VERB_CLAIMED", "NEG_KEPT")}

    def w(self, lemma, eq, kind, upos, senses=()):
        return {"span": [0, 1], "unit": {"kind": kind, "words": [lemma], "lemma": lemma}, "lemma": lemma,
                "upos": upos, "equivalent": eq, "evidence": {"chose": "translation"}, "alts": [], "endings": [],
                "code": "en", "marker": None, "senses_any": [{"text": x, "source": "test", "sense": 1}
                                                             for x in senses]}

    def accept(self, on, words, t, **sw):
        sp = G._tspans(t)
        tc = [t[a:b] for a, b in sp]
        tw = [x.casefold() for x in tc]
        claimed = {}
        for i, x in enumerate(words):
            if x["unit"]["kind"] == "grammar":
                continue
            for k in G._claims("fr", x, tw, tc):
                claimed.setdefault(k, set()).add(i)
        with mock.patch.multiple(G, GRAMMAR_EXPLAINS=on, **dict(self.OFF, **sw)):
            return G._span_accept("fr", words, list(range(len(words))), 0, 0, len(tw) - 1, claimed, t, sp, tw)

    def filled(self):
        return [self.w("she", "elle", "grammar", "PRON", ("elle",)),
                self.w("fill", "remplir", "word", "VERB", ("remplir",)),
                self.w("it", "le", "grammar", "PRON", ("le", "la", "l'"))]

    def test_en_fr_28_elle_and_the_elided_l_a(self):
        t = "elle l'a remplie"
        self.assertIsNone(self.accept(False, self.filled(), t))
        self.assertEqual(self.accept(True, self.filled(), t), "elle l'a remplie")

    def test_a_small_word_no_word_of_the_chunk_gives_still_refuses(self):
        # «avec»: no word of «she filled it» gives it
        self.assertIsNone(self.accept(True, self.filled(), "elle la remplissait avec"))

    def test_the_unit_a_refused_span_does_not_say_is_blamed(self):
        ws = [self.w("fill", "remplir", "word", "VERB", ("remplir",)),
              self.w("glass", "verre", "word", "NOUN", ("verre",))]
        self.assertIsNone(self.accept(False, ws, "remplie"))
        self.assertTrue(ws[1].get("span_blamed"))
        self.assertFalse(ws[0].get("span_blamed"))


class JudgeUnnamed(unittest.TestCase):
    """judge()'s doubt record: the content units no word of the share names, with their dictionary meanings
    (bilingual first, an own dictionary's definitions last), and "silent" where the share names none of them."""

    def test_unnamed_and_silent(self):
        text = "I broke the spoon"
        sp = G._tspans(text)
        ws = [{"unit": {"kind": "word", "words": ["kaşağı"], "lemma": "kaşağı", "certainty": "parse"},
               "lemma": "kaşağı", "upos": "NOUN", "equivalent": "currycomb", "alts": [], "evidence": {"chose": ""},
               "senses_any": [{"text": "at kaşağısı", "source": "own"}, {"text": "currycomb", "source": "bilingual"}]}]
        share = {"j": 0, "stretches": [[0, len(sp) - 1]], "text": text, "strength": 0.5, "unexpressed": False,
                 "edges": [], "words": [{"k": k, "strength": 0.5, "runner_up": None} for k in range(len(sp))]}
        got = G.judge("tr", "en", "kaşağıyı", ws, {"nllb": share}, [{"by": "nllb", "text": text, "spans": sp}])
        self.assertEqual(got["line"], text)
        self.assertTrue(got["silent"])
        self.assertEqual(got["unnamed"], [{"lemma": "kaşağı", "upos": "NOUN", "certainty": "parse",
                                           "meanings": [{"text": "currycomb", "source": "bilingual"},
                                                        {"text": "at kaşağısı", "source": "own"}]}])


if __name__ == "__main__":
    unittest.main()
