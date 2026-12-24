#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The order of a composed or part gloss (lib/glossorder.py, the order lane of a0.8.7).

    python3 -m unittest tests.test_glossorder

Each rule has its own switch, off until measured.  Each test gives the seam the words of a real chunk as glossing
recorded them when the evaluation's sample was run (the parse, the unit, the endings, what the gloss says for each
word), trimmed to what the rules read, and checks the order with the switch on, and that with it off the order is
the one glossorder gave before the rule.  Standard library only.
"""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import glossorder as GO      # noqa: E402


def W(lemma, upos, deprel, eq="", kind="word", endings=(), ud=None, **kw):
    """One of glossing's word records, with what the order rules read."""
    w = {"lemma": lemma, "upos": upos, "deprel": deprel, "equivalent": eq,
         "unit": {"kind": kind}, "endings": [{"key": e, "name": e} for e in endings],
         "evidence": {"chose": kw.pop("chose", "sense")}}
    if ud:
        w["_ud"] = [[ud[0]], [ud[1]]]
    w.update(kw)
    return w


def said(code, words, parts, gloss="en"):
    """The gloss's words in the order the seam gives, as _compose_parts joins them."""
    idx = sorted(words)
    seq = GO.order(code, gloss, idx, words, parts)
    return " ".join(parts[i] for i in seq if parts.get(i))


class LeftoversByHead(unittest.TestCase):
    """(a) A case word said before the noun it follows, never beside the span's own preposition."""

    # tr 43 «hayvanın üstüne sürter,» "would rub against the animal" (the translation's "would rub against" borrowed)
    TR43 = ({3: W("hayvan", "NOUN", "nmod:poss", "animal", "suffix-chain", ["of"], ("s0.w4", "s0.w5")),
             4: W("üstüne", "ADJ", "amod", "onto", ud=("s0.w5", "s0.w6")),
             5: W("sürtmek", "VERB", "root", "to rub against", "suffix-chain", ["aorist"], ("s0.w6", None))},
            {3: "the animal", 4: "onto", 5: "would rub against"})

    def test_tr43_onto_not_doubled(self):
        words, parts = self.TR43
        with mock.patch.object(GO, "LEFTOVERS_BY_HEAD", True):
            self.assertEqual(said("tr", words, parts), "would rub against the animal")
        with mock.patch.object(GO, "LEFTOVERS_BY_HEAD", False):
            self.assertEqual(said("tr", words, parts), "would rub against the animal onto")

    def test_an_adverb_stays(self):
        # «Annemin bir hafta önce» (test_glossing's verb-final chunk): önce is ADV here, "a week ago", never
        # "before my mother a week"
        words = {0: W("anne", "NOUN", "nmod:poss", "mother"), 1: W("hafta", "NOUN", "obl", "week"),
                 2: W("önce", "ADV", "advmod", "before")}
        parts = {0: "my mother", 1: "a week", 2: "before"}
        with mock.patch.object(GO, "LEFTOVERS_BY_HEAD", True):
            self.assertEqual(said("tr", words, parts), "my mother a week before")

    def test_case_word_before_its_noun(self):
        # «evin önünde durdu» "stood in front of the house": the verb first, then the case word before its noun
        words = {0: W("ev", "NOUN", "obl", "house", "suffix-chain", ["of"]),
                 1: W("ön", "NOUN", "nmod", "in front of"),
                 2: W("durmak", "VERB", "root", "to stand", "suffix-chain", ["past"])}
        parts = {0: "the house", 1: "in front of", 2: "stood"}
        with mock.patch.object(GO, "LEFTOVERS_BY_HEAD", True):
            self.assertEqual(said("tr", words, parts), "stood in front of the house")

    def test_never_a_verbs_case_word(self):
        # «annem geldikten sonra» "after my mother came": sonra follows a verb, not a noun; left as it was
        words = {0: W("anne", "NOUN", "nsubj", "mother"), 1: W("gelmek", "VERB", "root", "to come"),
                 2: W("sonra", "ADP", "case", "after")}
        parts = {0: "my mother", 1: "came", 2: "after"}
        with mock.patch.object(GO, "LEFTOVERS_BY_HEAD", False):
            before = said("tr", words, parts)
        with mock.patch.object(GO, "LEFTOVERS_BY_HEAD", True):
            self.assertEqual(said("tr", words, parts), before)

    def test_persian_untouched(self):
        # Persian's prepositions stand before their noun already: the rule never runs on fa
        words = {0: W("خانه", "NOUN", "obl", "house"), 1: W("در", "ADP", "case", "in")}
        parts = {0: "house", 1: "in"}
        with mock.patch.object(GO, "LEFTOVERS_BY_HEAD", True):
            on = said("fa", words, parts)
        with mock.patch.object(GO, "LEFTOVERS_BY_HEAD", False):
            self.assertEqual(said("fa", words, parts), on)


class PossessorAfter(unittest.TestCase):
    """(b) A possessor said with "of" after what it possesses; Persian untouched."""

    # tr 94 «Sanki kaşağının muntazam tıkırtısı» "as if the currycomb's steady clicking" (tıkırtı has no English)
    TR94 = ({0: W("sanki", "ADV", "advmod", "like", ud=("s0.w1", "s0.w7")),
             1: W("kaşağı", "NOUN", "nmod:poss", "currycomb", "suffix-chain", ["of"], ("s0.w2", "s0.w4")),
             2: W("muntazam", "NOUN", "nmod:poss", "steady", ud=("s0.w3", "s0.w4")),
             3: W("tıkırtı", "NOUN", "flat", "", "suffix-chain", ["compound"], ("s0.w4", "s0.w5"))},
            {0: "like", 1: "of currycomb", 2: "the steady", 3: ""})

    def test_tr94(self):
        words, parts = self.TR94
        with mock.patch.object(GO, "POSSESSOR_AFTER", True):
            self.assertEqual(said("tr", words, parts), "like the steady of currycomb")
        with mock.patch.object(GO, "POSSESSOR_AFTER", False):
            self.assertEqual(said("tr", words, parts), "like of currycomb the steady")

    def test_case_word_keeps_its_genitive(self):
        # tr 41 «yalağın içinde»: the genitive is the case word's; never "in of trough"
        words = {0: W("yalak", "NOUN", "nmod:poss", "trough", "suffix-chain", ["of"], ("s0.w1", "s0.w2")),
                 1: W("içinde", "ADJ", "amod", "in", ud=("s0.w2", "s0.w3"))}
        parts = {0: "of trough", 1: "in"}
        with mock.patch.object(GO, "POSSESSOR_AFTER", True):
            self.assertEqual(said("tr", words, parts), "of trough in")

    def test_persian_untouched(self):
        words = {0: W("کتاب", "NOUN", "nsubj", "book", ud=("s0.w1", "s0.w3")),
                 1: W("مرد", "NOUN", "nmod", "man", ud=("s0.w2", "s0.w1"))}
        parts = {0: "the book", 1: "of the man"}
        with mock.patch.object(GO, "POSSESSOR_AFTER", True):
            self.assertEqual(said("fa", words, parts), "the book of the man")


class NegationPlaced(unittest.TestCase):
    """(d) Hindi's separate negation said where English says it, never twice."""

    # hi 21 «टिकते ही न थे।» "(money) would never stay": the verb run is टिकते … थे, न inside it
    HI21 = ({4: W("टिकना", "VERB", "root", "to last", endings=["form"]),
             5: W("ही", "PART", "dep", "", "grammar", marker=""),
             6: W("न", "PART", "advmod", "", "grammar", marker="not"),
             7: W("होना", "AUX", "cop", "to be", aux="होना")},
            {4: "last", 5: "", 6: "not", 7: "is"})

    def test_hi21_after_the_auxiliary(self):
        words, parts = self.HI21
        with mock.patch.object(GO, "NEGATION_PLACED", True):
            self.assertEqual(said("hi", words, parts), "is not last")
        with mock.patch.object(GO, "NEGATION_PLACED", False):
            self.assertEqual(said("hi", words, parts), "last not is")

    def test_hi6_never_twice(self):
        # hi 6 «घर नहीं भेजा» "did not send home": the verb's part says the negation already
        words = {7: W("घर", "NOUN", "obl", "home"), 8: W("नहीं", "PART", "advmod", "", "grammar", marker="not"),
                 9: W("भेजना", "VERB", "root", "to send", endings=["form"])}
        parts = {7: "home", 8: "not", 9: "did not send"}
        with mock.patch.object(GO, "NEGATION_PLACED", True):
            self.assertEqual(said("hi", words, parts), "did not send home")

    def test_inside_the_part_only_where_the_caller_lets(self):
        # hi 23 «मैं रुपया न दूँगा» "I will not give money": "not" goes inside "will give" only where the seam says
        # the part is not the translation's own; else the order as it stood (never "not will give")
        words = {0: W("मैं", "PRON", "nsubj", "", "grammar", marker="I"), 1: W("रुपया", "NOUN", "obj", "money"),
                 2: W("न", "PART", "advmod", "", "grammar", marker="not"),
                 3: W("देना", "VERB", "obj", "to give", endings=["form"])}
        parts = {0: "I", 1: "money", 2: "not", 3: "will give"}
        with mock.patch.object(GO, "NEGATION_PLACED", False):
            before = said("hi", words, dict(parts))
        with mock.patch.object(GO, "NEGATION_PLACED", True):
            self.assertEqual(said("hi", words, dict(parts)), before)
            p = dict(parts)
            seq = GO.order("hi", "en", sorted(words), words, p, borrowed=set())
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), before)     # order-only: not reworded
        with mock.patch.object(GO, "NEGATION_PLACED", True), mock.patch.object(GO, "NEGATION_TEXT", True):
            p = dict(parts)
            seq = GO.order("hi", "en", sorted(words), words, p, borrowed=set())
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "I will not give money")
            p = dict(parts)
            seq = GO.order("hi", "en", sorted(words), words, p, borrowed={3})
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), before)

    def test_persian_untouched(self):
        words = {0: W("نه", "PART", "advmod", "", "grammar", marker="not"), 1: W("رفتن", "VERB", "root", "to go")}
        parts = {0: "not", 1: "went"}
        with mock.patch.object(GO, "NEGATION_PLACED", True):
            on = said("fa", words, parts)
        with mock.patch.object(GO, "NEGATION_PLACED", False):
            self.assertEqual(said("fa", words, parts), on)


class ParticipleText(unittest.TestCase):
    """(c) A participle said as a clause after its noun with "that", only where a part may be reworded."""

    # tr 67 «görünmeyen derenin hazin şırıltısını» "the sad murmur of the unseen stream"
    TR67 = ({7: W("görünmek", "VERB", "acl", "to seem", "suffix-chain", ["not", "who"], ("s0.w8", "s0.w9")),
             8: W("dere", "NOUN", "nmod:poss", "stream", "suffix-chain", ["of"], ("s0.w9", "s0.w11")),
             9: W("hazin", "NOUN", "nmod:poss", "sad", ud=("s0.w10", "s0.w11")),
             10: W("şırıltı", "NOUN", "obj", "", "suffix-chain", ["object"], ("s0.w11", "s0.w12"))},
            {7: "not seem", 8: "stream", 9: "the sad", 10: ""})

    def run_(self, parts, borrowed):
        words = self.TR67[0]
        p = dict(parts)
        seq = GO.order("tr", "en", sorted(words), words, p, borrowed=borrowed)
        return " ".join(p[i] for i in seq if p.get(i))

    def test_tr67(self):
        parts = self.TR67[1]
        with mock.patch.object(GO, "PARTICIPLE_TEXT", True):
            self.assertEqual(self.run_(parts, set()), "stream that does not seem the sad")
            self.assertEqual(self.run_(parts, {7}), "not seem stream the sad")      # the translation's own: kept
            self.assertEqual(said("tr", self.TR67[0], dict(parts)), "not seem stream the sad")   # no leave
        with mock.patch.object(GO, "PARTICIPLE_TEXT", True), mock.patch.object(GO, "POSSESSOR_AFTER", True), \
                mock.patch.object(GO, "POSSESSOR_TEXT", True):
            self.assertEqual(self.run_(parts, set()), "the sad of stream that does not seem")
        with mock.patch.object(GO, "PARTICIPLE_TEXT", False):
            self.assertEqual(self.run_(parts, set()), "not seem stream the sad")


class GermanClause(unittest.TestCase):
    """(e) German's verb-final clause and its verb bracket in English order, inside the chunk."""

    def test_relative_clause(self):
        # de 0 «die er gleich auszuziehen begann,» "which he immediately began to take off"
        words = {25: W("der", "PRON", "obj", "who", ud=("s0.w33", "s0.w37")),
                 26: W("er", "PRON", "nsubj", "he", ud=("s0.w34", "s0.w37")),
                 27: W("gleich", "ADV", "advmod", "immediately", ud=("s0.w35", "s0.w36")),
                 28: W("ausziehen", "VERB", "xcomp", "to take off", ud=("s0.w36", "s0.w37")),
                 29: W("beginnen", "VERB", "acl", "to begin", ud=("s0.w37", "s0.w2"))}
        parts = {25: "who", 26: "he", 27: "immediately", 28: "to take off", 29: "began"}
        with mock.patch.object(GO, "GERMAN_CLAUSE", True):
            self.assertEqual(said("de", words, parts), "who he immediately began to take off")
        with mock.patch.object(GO, "GERMAN_CLAUSE", False):
            self.assertEqual(said("de", words, parts), "who he immediately to take off began")

    def test_bracket(self):
        # de 6 «mußte der Lehrer näher kommen» "the teacher had to come closer"
        words = {10: W("müssen", "AUX", "aux", "must", ud=("s0.w12", "s0.w16")),
                 11: W("der", "DET", "det", "the", ud=("s0.w13", "s0.w14")),
                 12: W("Lehrer:in", "NOUN", "nsubj", "teacher", ud=("s0.w14", "s0.w16")),
                 13: W("näher", "ADV", "advmod", "closer", ud=("s0.w15", "s0.w16")),
                 14: W("kommen", "VERB", "root", "to come", ud=("s0.w16", None))}
        parts = {10: "had to", 11: "the", 12: "the teacher", 13: "closer", 14: "had to come"}
        with mock.patch.object(GO, "GERMAN_CLAUSE", True):
            self.assertEqual(said("de", words, parts), "the the teacher had to come closer")
        with mock.patch.object(GO, "GERMAN_CLAUSE", False):
            self.assertEqual(said("de", words, parts), "had to the the teacher closer had to come")

    def test_an_article_is_no_relative(self):
        # de 0 «der neuen Tischdecke beschäftigt waren,»: der is the article here; nothing moves
        words = {14: W("der", "DET", "det", "the", ud=("s0.w18", "s0.w20")),
                 15: W("neu", "ADJ", "amod", "new", ud=("s0.w19", "s0.w20")),
                 16: W("Tischdecke", "NOUN", "nmod", "tablecloth", ud=("s0.w20", "s0.w17")),
                 17: W("beschäftigen", "VERB", "acl", "to occupy", ud=("s0.w21", "s0.w11")),
                 18: W("sein", "AUX", "cop", "to be", ud=("s0.w22", "s0.w21"))}
        parts = {14: "the", 15: "the new", 16: "tablecloth", 17: "occupies", 18: "were"}
        with mock.patch.object(GO, "GERMAN_CLAUSE", True):
            self.assertEqual(said("de", words, parts), "the the new tablecloth occupies were")


class Wording(unittest.TestCase):
    """The wording variants: one function, a closed table, never a borrowed part, a name or another gloss language."""

    def test_closed_table(self):
        self.assertEqual(GO.reword("en", "not_inside", "was able"), "was not able")
        self.assertEqual(GO.reword("en", "do_not", "live", past=True), "did not live")
        self.assertEqual(GO.reword("en", "that", "not seem"), "that does not seem")
        self.assertEqual(GO.reword("en", "of", "stream"), "of stream")
        self.assertEqual(GO.reword("it", "of", "ruscello"), "ruscello")       # composing into Italian is core's
        self.assertEqual(GO.reword("en", "nonsense", "stream"), "stream")

    def test_hi44_do_not(self):
        # hi 44 «पैसा न रहता।» "no money would be left": a bare verb takes do-support only with the wording switch
        words = {3: W("पैसा", "NOUN", "obj", "money"), 4: W("न", "PART", "advmod", "", "grammar", marker="not"),
                 5: W("रहना", "VERB", "root", "to live")}
        parts = {3: "money", 4: "not", 5: "live"}
        with mock.patch.object(GO, "NEGATION_PLACED", True):
            p = dict(parts)
            seq = GO.order("hi", "en", sorted(words), words, p, borrowed=set())
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "not live money")
            with mock.patch.object(GO, "NEGATION_TEXT", True):
                p = dict(parts)
                seq = GO.order("hi", "en", sorted(words), words, p, borrowed=set())
                self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "do not live money")
                p = dict(parts)
                seq = GO.order("hi", "en", sorted(words), words, p, borrowed={5})   # the translation's own
                self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "not live money")

    def test_never_a_name(self):
        words, parts = PossessorAfter.TR94
        words = {k: dict(v) for k, v in words.items()}
        words[1]["evidence"] = {"chose": "name"}
        parts = dict(parts)
        parts[1] = "Currycomb"
        with mock.patch.object(GO, "POSSESSOR_AFTER", True), mock.patch.object(GO, "POSSESSOR_TEXT", True):
            p = dict(parts)
            GO.order("tr", "en", sorted(words), words, p, borrowed=set())
            self.assertEqual(p[1], "Currycomb")


class Widened(unittest.TestCase):
    """(a) and (d) widened after the cause analysis of the hi-en chunks."""

    def test_hi28_modal_first(self):
        # hi 28 «दे सकते?'» "can (you) give?"
        words = {0: W("देना", "VERB", "root", "to give"), 1: W("सकना", "AUX", "aux", "can", aux="सकना")}
        parts = {0: "give", 1: "can"}
        with mock.patch.object(GO, "NEGATION_PLACED", True):
            self.assertEqual(said("hi", words, parts), "can give")
        with mock.patch.object(GO, "NEGATION_PLACED", False):
            self.assertEqual(said("hi", words, parts), "give can")

    def test_hi112_near_to(self):
        # hi 112 «माता के पास बैठ गए !» "sat down near his mother"
        words = {0: W("माता", "NOUN", "obl", "mother", ud=("s0.w1", "s0.w4")),
                 1: W("के पास", "ADP", "case", "near to", "grammar", ud=("s0.w2", "s0.w1")),
                 2: W("बैठना", "VERB", "root", "to sit", ud=("s0.w4", None))}
        parts = {0: "his mother", 1: "near to", 2: "sat"}
        with mock.patch.object(GO, "LEFTOVERS_BY_HEAD", True):
            self.assertEqual(said("hi", words, parts), "sat near to his mother")


class Clitics(unittest.TestCase):
    """(a) for a Romance language: an object clitic, said before its verb, is said after it."""

    # it 13 «mentre mi guardava ansiosa studiando» "while she looked at me anxiously, studying"
    IT13 = {9: W("mentre", "SCONJ", "mark", kind="grammar", marker="while", ud=("s0.w13", "s0.w15")),
            10: W("mi", "PRON", "obj", kind="grammar", marker="me", ud=("s0.w14", "s0.w15")),
            11: W("guardare", "VERB", "advcl", "to look at", ud=("s0.w15", "s0.w10")),
            12: W("ansioso", "ADV", "advmod", "anxious", ud=("s0.w16", "s0.w15")),
            13: W("studiare", "VERB", "advcl", "to study", ud=("s0.w17", "s0.w15"))}
    PARTS = {9: "while", 10: "me", 11: "looked", 12: "anxiously", 13: "studying"}

    def test_it13_after_its_verb(self):
        with mock.patch.object(GO, "CLITIC_AFTER", True):
            self.assertEqual(said("it", self.IT13, dict(self.PARTS)), "while looked me anxiously studying")
        with mock.patch.object(GO, "CLITIC_AFTER", False):
            self.assertEqual(said("it", self.IT13, dict(self.PARTS)), "while me looked anxiously studying")

    def test_after_the_auxiliary_and_verb(self):
        # «l'aveva creata» "had created it": the clitic after the verb, not between auxiliary and verb
        words = {0: W("lo", "PRON", "obj", kind="grammar", marker="it", ud=("s0.w1", "s0.w3")),
                 1: W("avere", "AUX", "aux", "to have", aux="avere", ud=("s0.w2", "s0.w3")),
                 2: W("creare", "VERB", "root", "to create", ud=("s0.w3", None))}
        parts = {0: "it", 1: "had", 2: "created"}
        with mock.patch.object(GO, "CLITIC_AFTER", True):
            self.assertEqual(said("it", words, parts), "had created it")

    def test_a_subject_pronoun_stays(self):
        words = {0: W("esso", "PRON", "nsubj", "it", ud=("s0.w1", "s0.w2")),
                 1: W("cadere", "VERB", "root", "to fall", ud=("s0.w2", None))}
        parts = {0: "it", 1: "fell"}
        with mock.patch.object(GO, "CLITIC_AFTER", True):
            self.assertEqual(said("it", words, parts), "it fell")


class AroundSpan(unittest.TestCase):
    """around_span: a case word completion adds after a span is said before the piece it governs (hi 16 "the door on")."""

    @staticmethod
    def S(code, pre, toks, post, units):
        u = [{"unit": {"kind": k, "lemma": l}, "phrase": ph, "verb": v} for k, l, ph, v in units]
        a, b, c = GO.around_span(code, "en", list(pre), list(toks), list(post), u)
        return " ".join(a + b + c)

    def test_hi16_the_door_on(self):
        units = [("word", "द्वार", "the door", False), ("grammar", "पर", "on", False)]
        with mock.patch.object(GO, "POSTPOSITION_FIRST", True):
            self.assertEqual(self.S("hi", [], ["the", "door"], ["on"], units), "on the door")
        with mock.patch.object(GO, "POSTPOSITION_FIRST", False):
            self.assertEqual(self.S("hi", [], ["the", "door"], ["on"], units), "the door on")

    def test_hi18_before_the_noun_and_its_number(self):
        units = [("word", "आज", "Today", False), ("word", "तीन", "three", False), ("word", "दिन", "days", False),
                 ("grammar", "से", "from", False)]
        with mock.patch.object(GO, "POSTPOSITION_FIRST", True):
            self.assertEqual(self.S("hi", [], ["three", "days", "today"], ["from"], units), "from three days today")

    def test_hi64_the_capital_moves(self):
        units = [("word", "आलस", "Laziness", False), ("grammar", "से", "from", False)]
        with mock.patch.object(GO, "POSTPOSITION_FIRST", True):
            self.assertEqual(self.S("hi", [], ["Laziness"], ["from"], units), "From laziness")

    def test_closing_mark_stays_last(self):
        units = [("word", "द्वार", "the door", False), ("grammar", "पर", "on", False)]
        with mock.patch.object(GO, "POSTPOSITION_FIRST", True):
            self.assertEqual(self.S("hi", [], ["the", "door"], ["on."], units), "on the door.")

    def test_never_a_verbs(self):
        units = [("word", "आना", "came", True), ("grammar", "से", "from", False)]
        with mock.patch.object(GO, "POSTPOSITION_FIRST", True):
            self.assertEqual(self.S("hi", [], ["came"], ["from"], units), "came from")

    def test_hi66_its_noun_not_in_the_span(self):
        # «मैंने लाख चेष्टा की,» "I tried a million": की is no genitive here, and चेष्टा's word is not in the span
        units = [("word", "मैं", "I", False), ("word", "लाख", "a million", False), ("word", "चेष्टा", "effort", False),
                 ("grammar", "की", "of", False)]
        with mock.patch.object(GO, "POSTPOSITION_FIRST", True):
            self.assertEqual(self.S("hi", [], ["I", "tried", "a", "million"], ["of"], units), "I tried a million of")

    def test_hi87_before_its_adjective(self):
        units = [("word", "अपना", "your", False), ("word", "निकम्मा", "worthless", False), ("word", "जीवन", "life", False),
                 ("grammar", "को", "to", False)]
        with mock.patch.object(GO, "POSTPOSITION_FIRST", True):
            self.assertEqual(self.S("hi", [], ["your", "worthless", "life"], ["to"], units), "to your worthless life")

    def test_hi12_before_both_nouns(self):
        # hi 12 «गाड़ीवानों और धोबी को»: the first noun's unit says it otherwise (gāṛīvānoṁ) than the span (drivers)
        units = [("word", "गाड़ीवान", "gāṛīvānoṁ", False), ("grammar", "और", "and", False), ("word", "धोबी", "washers", False),
                 ("grammar", "को", "to", False)]
        with mock.patch.object(GO, "POSTPOSITION_FIRST", True):
            self.assertEqual(self.S("hi", [], ["drivers", "and", "washers"], ["to"], units), "to drivers and washers")

    def test_hi136_a_time_word_takes_none(self):
        units = [("word", "बाद", "Later", False), ("grammar", "में", "in", False)]
        with mock.patch.object(GO, "POSTPOSITION_FIRST", True):
            self.assertEqual(self.S("hi", [], ["Later"], ["in"], units), "Later in")

    def test_japanese_waits_for_its_read(self):
        # ja is CASE_AFTER but has no read yet: the switch on leaves it (POSTPOSITION_UNREAD)
        units = [("word", "家", "the house", False), ("grammar", "に", "to", False)]
        with mock.patch.object(GO, "POSTPOSITION_FIRST", True):
            self.assertEqual(self.S("ja", [], ["the", "house"], ["to"], units), "the house to")
            self.assertIn("ja", GO.CASE_AFTER)

    def test_on_by_default(self):
        self.assertTrue(GO.POSTPOSITION_FIRST)

    def test_a_prepositional_language_untouched(self):
        units = [("word", "در", "door", False), ("grammar", "به", "to", False)]
        with mock.patch.object(GO, "POSTPOSITION_FIRST", True):
            self.assertEqual(self.S("fa", [], ["the", "door"], ["to"], units), "the door to")


class VerbFinal(unittest.TestCase):
    """The verb-final rules named by the Hindi diagnosis (i)-(v), general for every VERB_FINAL text language."""

    # hi 36 «कितने ही उनकी बदौलत बन गये थे।» "many had been made (prosperous) thanks to him"
    @staticmethod
    def HI36():
        return ({0: W("कितना", "DET", "det", ud=("s0.w1", "s0.w3")),
                 1: W("ही", "PART", "dep", kind="grammar", marker="", ud=("s0.w2", "s0.w1")),
                 2: W("वे", "PRON", "obl", marker="their", endings=["their"], ud=("s0.w3", "s0.w5")),
                 3: W("बदौलत", "ADP", "case", ud=("s0.w4", "s0.w3")),
                 4: W("बनना", "VERB", "root", "to become", "compound-verb", ["form"], ("s0.w5", None),
                      feats={"aspect": "perfect", "tense": "past"}),
                 5: W("होना", "AUX", "aux:pass", ud=("s0.w7", "s0.w5"))},
                {0: "Many", 1: "", 2: "their", 3: "by the grace", 4: "had been made", 5: ""})

    def test_i_hi36_a_lone_quantifier_is_the_subject(self):
        words, parts = self.HI36()
        with mock.patch.object(GO, "SUBJECT_QUANT", True):
            self.assertEqual(said("hi", words, parts), "Many had been made their by the grace")
        with mock.patch.object(GO, "SUBJECT_QUANT", False):
            self.assertEqual(said("hi", words, parts), "had been made Many their by the grace")

    def test_i_a_quantifier_of_its_noun_is_not(self):
        # «कई लोग आए» "many people came": कई hangs on लोग, the noun is the subject, as before
        words = {0: W("कई", "DET", "det", ud=("s0.w1", "s0.w2")), 1: W("लोग", "NOUN", "obj", "people", ud=("s0.w2", "s0.w3")),
                 2: W("आना", "VERB", "root", "to come", ud=("s0.w3", None), feats={"tense": "past"})}
        parts = {0: "many", 1: "people", 2: "came"}
        with mock.patch.object(GO, "SUBJECT_QUANT", True):
            on = said("hi", words, parts)
        with mock.patch.object(GO, "SUBJECT_QUANT", False):
            self.assertEqual(on, said("hi", words, parts))

    def test_iii_hi36_by_their_grace(self):
        words, parts = self.HI36()
        with mock.patch.object(GO, "SUBJECT_QUANT", True), mock.patch.object(GO, "GEN_PRON_CASE", True):
            p = dict(parts)
            seq = GO.order("hi", "en", sorted(words), words, p, borrowed=set())
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "Many had been made by their grace")

    def test_iii_hi137_on_you(self):
        # hi 137 «तुम्हारे ऊपर» "on you"
        words = {0: W("तुम", "PRON", "nmod", marker="your", endings=["your"], ud=("s0.w1", "s0.w7")),
                 1: W("ऊपर", "ADP", "case", ud=("s0.w2", "s0.w1"))}
        parts = {0: "your", 1: "above"}
        with mock.patch.object(GO, "GEN_PRON_CASE", True):
            p = dict(parts)
            seq = GO.order("hi", "en", sorted(words), words, p, borrowed=set())
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "above you")
            p = dict(parts)              # without the borrowed call no part's text changes: as it stood
            seq = GO.order("hi", "en", sorted(words), words, p)
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "your above")

    def test_iv_hi24_from_drinking_it(self):
        # hi 24 «क्या इसके पीने से» "does drinking it (do any good)?"
        words = {0: W("क्या", "PRON", "obl", kind="grammar", marker="what", ud=("s0.w1", "s0.w7")),
                 1: W("यह", "PRON", "obl", marker="its", endings=["his"], ud=("s0.w2", "s0.w3")),
                 2: W("पीना", "VERB", "advcl", "to drink", ud=("s0.w3", "s0.w7")),
                 3: W("से", "ADP", "mark", kind="grammar", marker="from", ud=("s0.w4", "s0.w3"))}
        parts = {0: "what", 1: "its", 2: "to drink", 3: "from"}
        with mock.patch.object(GO, "VERBAL_NOUN_CASE", True):
            p = dict(parts)
            seq = GO.order("hi", "en", sorted(words), words, p, borrowed=set())
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "what from drinking it")
        with mock.patch.object(GO, "VERBAL_NOUN_CASE", False):
            self.assertEqual(said("hi", words, parts), "what its to drink from")

    def test_ii_hi100_came_running(self):
        # hi 100 «लड़का फैज़ू दौड़ा हुआ आया» "the boy Faizu came running"
        words = {0: W("लड़का", "NOUN", "nsubj", "boy", ud=("s0.w1", "s0.w5")),
                 1: W("फैज़ू", "ADJ", "compound", ud=("s0.w2", "s0.w1")),
                 2: W("दौड़ना", "VERB", "acl", "to run", endings=["form"], ud=("s0.w3", "s0.w1")),
                 3: W("होना", "AUX", "aux", ud=("s0.w4", "s0.w3")),
                 4: W("आना", "AUX", "aux:pass", "to come", ud=("s0.w5", None), feats={"tense": "past"})}
        parts = {0: "the boy", 1: "phaizū", 2: "running", 3: "", 4: "came"}
        with mock.patch.object(GO, "MANNER_AFTER", False):
            self.assertIn("running came", said("hi", words, parts))
        with mock.patch.object(GO, "MANNER_AFTER", True):
            self.assertIn("came running", said("hi", words, parts))

    def test_iii_a_case_word_of_another_noun_stays(self):
        # hi 21 "their | in | his hand": में hangs on हाथ, not on the pronoun
        words = {0: W("वे", "PRON", "nmod", marker="their", endings=["their"], ud=("s0.w1", "s0.w2")),
                 1: W("में", "ADP", "case", kind="grammar", ud=("s0.w3", "s0.w2")),
                 2: W("हाथ", "NOUN", "obl", "hand", ud=("s0.w2", "s0.w5"))}
        parts = {0: "their", 1: "in", 2: "his hand"}
        with mock.patch.object(GO, "GEN_PRON_CASE", True), mock.patch.object(GO, "LEFTOVERS_BY_HEAD", False):
            p = dict(parts)
            seq = GO.order("hi", "en", [0, 1, 2], words, p, borrowed=set())
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "their in his hand")

    def test_iii_a_pronoun_of_the_next_noun_stays(self):
        # hi 149 "his/her | after | the memory": the pronoun is the memory's, never "after him/her the memory"
        words = {0: W("वह", "PRON", "nmod", marker="his/her", ud=("s0.w1", "s0.w3")),
                 1: W("बाद", "ADP", "case", ud=("s0.w2", "s0.w1")),
                 2: W("याद", "NOUN", "obl", "memory", ud=("s0.w3", "s0.w5"))}
        parts = {0: "his/her", 1: "after", 2: "the memory"}
        with mock.patch.object(GO, "GEN_PRON_CASE", True), mock.patch.object(GO, "LEFTOVERS_BY_HEAD", False):
            p = dict(parts)
            seq = GO.order("hi", "en", [0, 1, 2], words, p, borrowed=set())
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "his/her after the memory")

    def test_i_an_object_quantifier_is_not(self):
        # hi 124 "did not say much": बहुत is the object
        words = {0: W("बहुत", "DET", "obj", ud=("s0.w1", "s0.w3")),
                 1: W("कहना", "VERB", "root", "to say", ud=("s0.w3", None), feats={"tense": "past"})}
        parts = {0: "much", 1: "did not say"}
        with mock.patch.object(GO, "SUBJECT_QUANT", True):
            self.assertEqual(said("hi", words, parts), "did not say much")

    def test_ii_a_converb_before_another_verb_stays(self):
        # hi 61 "Arriving | do": having arrived, then the verb; never "do Arriving"
        words = {0: W("पहुँचना", "VERB", "advcl", "to arrive", ud=("s0.w1", "s0.w2")),
                 1: W("करना", "VERB", "root", "to do", ud=("s0.w2", None), feats={"tense": "present"})}
        parts = {0: "Arriving", 1: "do"}
        with mock.patch.object(GO, "MANNER_AFTER", True):
            self.assertEqual(said("hi", words, parts), "Arriving do")

    def test_ii_a_participle_before_its_noun_stays(self):
        # «दौड़ता घोड़ा आया» "the running horse came": the participle stands before a noun
        words = {0: W("दौड़ना", "VERB", "acl", "to run", ud=("s0.w1", "s0.w2")),
                 1: W("घोड़ा", "NOUN", "nsubj", "horse", ud=("s0.w2", "s0.w3")),
                 2: W("आना", "VERB", "root", "to come", ud=("s0.w3", None), feats={"tense": "past"})}
        parts = {0: "running", 1: "horse", 2: "came"}
        with mock.patch.object(GO, "MANNER_AFTER", True):
            self.assertEqual(said("hi", words, parts), "running horse came")

    def test_v_hi129_not_be_angry(self):
        # hi 129 «नाराज़ न होओ ।”» "don't be angry"
        words = {13: W("नाराज़", "NOUN", "nsubj", "angry", ud=("s0.w1", "s0.w3")),
                 14: W("न", "PART", "advmod", kind="grammar", marker="not", ud=("s0.w2", "s0.w3")),
                 15: W("होना", "VERB", "root", "to be", ud=("s0.w3", None))}
        parts = {13: "angry", 14: "not", 15: "be"}
        with mock.patch.object(GO, "BE_IMPERATIVE", False):
            self.assertEqual(said("hi", words, parts), "angry be not")
        with mock.patch.object(GO, "BE_IMPERATIVE", True):
            self.assertEqual(said("hi", words, parts), "not be angry")
            p = dict(parts)
            seq = GO.order("hi", "en", sorted(words), words, p, borrowed=set())
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "do not be angry")


class VerbFinalDiag(unittest.TestCase):
    """The order faults lane diag-b names that (i)-(v) do not cover (hi 105, 123, 37, 5, 120)."""

    def test_hi105_away_from(self):
        # «सोना से जरा दूर» "a little away from Sona": से … दूर a compound postposition
        words = {4: W("सोना", "PROPN", "obl", "gold", ud=("s0.w5", "s0.w9")),
                 5: W("से", "ADP", "case", kind="grammar", marker="from", chose="grammar", ud=("s0.w6", "s0.w5")),
                 6: W("जरा", "PART", "dep", "some", ud=("s0.w7", "s0.w5")),
                 7: W("दूर", "ADV", "case", "away", ud=("s0.w8", "s0.w5"))}
        parts = {4: "the gold", 5: "from", 6: "some", 7: "away"}
        with mock.patch.object(GO, "COMPOUND_POSTPOSITION", False):
            self.assertEqual(said("hi", words, parts), "from the gold some away")
        with mock.patch.object(GO, "COMPOUND_POSTPOSITION", True):
            self.assertEqual(said("hi", words, parts), "some away from the gold")

    def test_hi123_a_word_no_entry_explains_is_no_verb(self):
        # «रुखाई से कहा।» "said curtly": रुखाई has no entry, the parse guesses VERB
        words = {16: W("रुखाई", "VERB", "advcl", "", chose="none", ud=("s1.w11", "s1.w13")),
                 17: W("से", "ADP", "mark", kind="grammar", marker="from", chose="grammar", ud=("s1.w12", "s1.w11")),
                 18: W("कहना", "VERB", "root", "to say", ud=("s1.w13", None), feats={"tense": "past"})}
        parts = {16: "rukhāī", 17: "from", 18: "said"}
        with mock.patch.object(GO, "UNKNOWN_NOMINAL", False):
            self.assertEqual(said("hi", words, parts), "rukhāī from said")
        with mock.patch.object(GO, "UNKNOWN_NOMINAL", True):
            self.assertEqual(said("hi", words, parts), "said from rukhāī")

    def test_words_as_glossing_gives_them_a_list(self):
        # the live caller's words are a list: every switch on must still order them (fa, it, de rows crashed)
        words = [W("रुखाई", "VERB", "advcl", "", chose="none", ud=("s1.w11", "s1.w13")),
                 W("से", "ADP", "mark", kind="grammar", marker="from", chose="grammar", ud=("s1.w12", "s1.w11")),
                 W("कहना", "VERB", "root", "to say", ud=("s1.w13", None), feats={"tense": "past"})]
        parts = {0: "rukhāī", 1: "from", 2: "said"}
        names = [n for n in dir(GO) if n.isupper() and isinstance(getattr(GO, n), bool)]
        with mock.patch.multiple(GO, **{n: True for n in names}):
            for code in ("hi", "fa", "it", "de", "tr"):
                seq = GO.order(code, "en", [0, 1, 2], words, dict(parts), borrowed=set())
                self.assertEqual(sorted(seq), [0, 1, 2])

    def test_an_unknown_verb_with_no_case_word_stays_a_verb(self):
        # hi 0 «बाल कटवा लिए हैं» "has had (his) hair cut": कटवा has no entry and is a verb, no case word on it
        words = {0: W("बाल", "NOUN", "obj", "hair", ud=("s0.w1", "s0.w2")),
                 1: W("कटवा", "VERB", "compound", "", chose="none", ud=("s0.w2", "s0.w3")),
                 2: W("लेना", "VERB", "root", "to take", ud=("s0.w3", None), feats={"tense": "past"})}
        parts = {0: "hair", 1: "kaṭvā", 2: "has taken"}
        with mock.patch.object(GO, "UNKNOWN_NOMINAL", True):
            on = said("hi", words, parts)
        with mock.patch.object(GO, "UNKNOWN_NOMINAL", False):
            self.assertEqual(on, said("hi", words, parts))

    def test_like_is_no_second_half(self):
        # hi 130 "on | like | feet": जैसे "like" after another case word is a comparison, not से … दूर
        words = {0: W("पैर", "NOUN", "obl", "feet", ud=("s0.w1", "s0.w5")),
                 1: W("पर", "ADP", "case", kind="grammar", marker="on", chose="grammar", ud=("s0.w2", "s0.w1")),
                 2: W("जैसा", "ADP", "case", "like", ud=("s0.w3", "s0.w1"))}
        parts = {0: "feet", 1: "on", 2: "like"}
        with mock.patch.object(GO, "COMPOUND_POSTPOSITION", True):
            on = said("hi", words, parts)
        with mock.patch.object(GO, "COMPOUND_POSTPOSITION", False):
            self.assertEqual(on, said("hi", words, parts))

    def test_hi37_not_before_the_infinitive(self):
        # «वह मिलना भी न» "he did not even (like) to meet": the finite verb in the next chunk
        words = {10: W("वह", "PRON", "nsubj", kind="grammar", marker="he/she", chose="grammar", ud=("s1.w4", "s1.w5")),
                 11: W("मिलना", "VERB", "obj", "to meet", ud=("s1.w5", "s1.w9")),
                 12: W("भी", "PART", "dep", kind="grammar", marker="also", chose="grammar", ud=("s1.w6", "s1.w5")),
                 13: W("न", "PART", "advmod", kind="grammar", marker="not", chose="grammar", ud=("s1.w7", "s1.w9"))}
        parts = {10: "he/she", 11: "to meet", 12: "also", 13: "not"}
        with mock.patch.object(GO, "NEG_INFINITIVE", False):
            self.assertEqual(said("hi", words, parts), "he/she to meet also not")
        with mock.patch.object(GO, "NEG_INFINITIVE", True):
            self.assertEqual(said("hi", words, parts), "he/she not to meet also")

    def test_hi5_why_before_the_subject(self):
        # «फिर वही क्यों इतना डरे» "then why should he himself be so afraid"
        words = {0: W("फिर", "ADV", "advmod", kind="grammar", chose="grammar", ud=("s0.w1", "s0.w5")),
                 1: W("वही", "PRON", "nsubj", "that", ud=("s0.w2", "s0.w5")),
                 2: W("क्यों", "PRON", "obl", kind="grammar", marker="why", chose="grammar", ud=("s0.w3", "s0.w5")),
                 3: W("इतना", "ADJ", "obj", "so much", ud=("s0.w4", "s0.w5")),
                 4: W("डरना", "VERB", "root", "afraid", ud=("s0.w5", None))}
        parts = {0: "then", 1: "that", 2: "why", 3: "so much", 4: "afraid"}
        with mock.patch.object(GO, "WH_FIRST", False):
            self.assertEqual(said("hi", words, parts), "then that why so much afraid")
        with mock.patch.object(GO, "WH_FIRST", True):
            self.assertEqual(said("hi", words, parts), "then why that so much afraid")

    def test_hi146_the_participle_with_its_noun(self):
        # «वह कटे हुए वृक्ष की» "(like) the cut tree": कटे हुए hangs on वृक्ष, taken back with it
        words = {0: W("वह", "PRON", "nsubj", kind="grammar", marker="he/she", chose="grammar", ud=("s0.w1", "s0.w9")),
                 1: W("कटना", "VERB", "acl", "to be cut", endings=["form"], ud=("s0.w2", "s0.w4")),
                 2: W("होना", "AUX", "aux", ud=("s0.w3", "s0.w2")),
                 3: W("वृक्ष", "NOUN", "nmod", "tree", ud=("s0.w4", "s0.w7")),
                 4: W("का", "ADP", "case", kind="grammar", marker="of", chose="grammar", ud=("s0.w5", "s0.w4"))}
        parts = {0: "he/she", 1: "cut", 2: "", 3: "tree", 4: "of"}
        with mock.patch.object(GO, "PARTICIPLE_TAKEN", False):
            self.assertEqual(said("hi", words, parts), "he/she cut of tree")
        with mock.patch.object(GO, "PARTICIPLE_TAKEN", True):
            self.assertEqual(said("hi", words, parts), "he/she of cut tree")

    def test_hi3_a_participle_without_its_hua_stays(self):
        # hi 3 «आए दिन का» "every other day": no हुआ, an idiom, never "of came the day"
        words = {0: W("आना", "VERB", "acl", "to come", ud=("s0.w1", "s0.w2")),
                 1: W("दिन", "NOUN", "nmod", "day", ud=("s0.w2", "s0.w4")),
                 2: W("का", "ADP", "case", kind="grammar", marker="of", chose="grammar", ud=("s0.w3", "s0.w2"))}
        parts = {0: "came", 1: "the day", 2: "of"}
        with mock.patch.object(GO, "PARTICIPLE_TAKEN", True):
            on = said("hi", words, parts)
        with mock.patch.object(GO, "PARTICIPLE_TAKEN", False):
            self.assertEqual(on, said("hi", words, parts))

    def test_hi120_the_case_word_of_the_second_noun(self):
        # «एक तीव्र दृष्टि पत्नी पर» "(cast) a sharp glance at his wife": पर is पत्नी's alone
        words = {2: W("एक", "NUM", "nummod", "one", ud=("s0.w3", "s0.w6")),
                 3: W("तीव्र", "ADJ", "amod", "bitter", ud=("s0.w4", "s0.w6")),
                 4: W("दृष्टि", "NOUN", "compound", "vision", ud=("s0.w5", "s0.w6")),
                 5: W("पत्नी", "NOUN", "nmod", "wife", ud=("s0.w6", "s0.w17")),
                 6: W("पर", "ADP", "case", kind="grammar", marker="on", chose="grammar", ud=("s0.w7", "s0.w6"))}
        parts = {2: "one", 3: "bitter", 4: "vision", 5: "his wife", 6: "on"}
        with mock.patch.object(GO, "TAKE_BACK_NP", False):
            self.assertEqual(said("hi", words, parts), "on one bitter vision his wife")
        with mock.patch.object(GO, "TAKE_BACK_NP", True):
            self.assertEqual(said("hi", words, parts), "one bitter vision on his wife")


class GlossOrder(unittest.TestCase):
    """English as the text, a verb-final gloss language: the composed line in the gloss language's order."""

    # en-fa 4 «“And I like large parties.» composed "و من دوست داشتن بزرگ مهمانی."
    FA4 = ({0: W("and", "CCONJ", "cc", "و", kind="grammar", chose="grammar", ud=("s0.w1", "s0.w3")),
            1: W("I", "PRON", "nsubj", "من", ud=("s0.w2", "s0.w3")),
            2: W("like", "VERB", "root", "دوست داشتن", ud=("s0.w3", None), feats={"tense": "present"}),
            3: W("large", "ADJ", "amod", "بزرگ", ud=("s0.w4", "s0.w5")),
            4: W("party", "NOUN", "obj", "مهمانی", ud=("s0.w5", "s0.w3"))},
           {0: "و", 1: "من", 2: "دوست داشتن", 3: "بزرگ", 4: "مهمانی."})

    def test_fa4_verb_last_adjective_after(self):
        words, parts = self.FA4
        with mock.patch.object(GO, "GLOSS_VERB_LAST", False), mock.patch.object(GO, "GLOSS_EZAFE", False):
            self.assertEqual(said("en", words, parts, "fa"), "و من دوست داشتن بزرگ مهمانی.")
        with mock.patch.object(GO, "GLOSS_VERB_LAST", True), mock.patch.object(GO, "GLOSS_EZAFE", True):
            p = dict(parts)
            seq = GO.order("en", "fa", sorted(words), words, p, borrowed=set())
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "و من مهمانی بزرگ دوست داشتن.")
            # the verb in the last slot, whatever its form: a later lane fills it
            self.assertEqual(GO.verb_slot("en", "fa", seq, words, p), [2])

    def test_without_the_borrowed_call_a_closing_mark_keeps_the_line(self):
        words, parts = self.FA4
        with mock.patch.object(GO, "GLOSS_VERB_LAST", True), mock.patch.object(GO, "GLOSS_EZAFE", True):
            p = dict(parts)
            seq = GO.order("en", "fa", sorted(words), words, p)
            # both moves would carry "." off the last part: without the borrowed call, as it stood
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "و من دوست داشتن بزرگ مهمانی.")

    def test_fa49_possessor_after(self):
        # en-fa 49 «in my face.» "در من صورت." -> "در صورت من."
        words = {0: W("in", "ADP", "case", "در", kind="grammar", chose="grammar", ud=("s0.w1", "s0.w3")),
                 1: W("my", "PRON", "nmod:poss", "من", ud=("s0.w2", "s0.w3")),
                 2: W("face", "NOUN", "obl", "صورت", ud=("s0.w3", "s0.w9"))}
        parts = {0: "در", 1: "من", 2: "صورت."}
        with mock.patch.object(GO, "GLOSS_EZAFE", True):
            p = dict(parts)
            seq = GO.order("en", "fa", [0, 1, 2], words, p, borrowed=set())
            self.assertEqual(" ".join(p[i] for i in seq if p.get(i)), "در صورت من.")

    def test_tr40_verb_last(self):
        # en-tr 40 «“The orchestra left half» "Orkestra bırakmak yarım" -> "Orkestra yarım bırakmak"
        words = {0: W("the", "DET", "det", "", kind="grammar", chose="grammar", ud=("s0.w1", "s0.w2")),
                 1: W("orchestra", "NOUN", "nsubj", "orkestra", ud=("s0.w2", "s0.w3")),
                 2: W("leave", "VERB", "root", "bırakmak", ud=("s0.w3", None), feats={"tense": "past"}),
                 3: W("half", "NOUN", "obj", "yarım", ud=("s0.w4", "s0.w3"))}
        parts = {0: "", 1: "Orkestra", 2: "bırakmak", 3: "yarım"}
        with mock.patch.object(GO, "GLOSS_VERB_LAST", True), mock.patch.object(GO, "GLOSS_EZAFE", True):
            self.assertEqual(said("en", words, parts, "tr"), "Orkestra yarım bırakmak")

    def test_two_verbs_keep_their_order(self):
        # "he said that she left": two clauses, as they stand
        words = {0: W("he", "PRON", "nsubj", "او", ud=("s0.w1", "s0.w2")),
                 1: W("say", "VERB", "root", "گفتن", ud=("s0.w2", None), feats={"tense": "past"}),
                 2: W("that", "SCONJ", "mark", "که", kind="grammar", chose="grammar", ud=("s0.w3", "s0.w5")),
                 3: W("she", "PRON", "nsubj", "او", ud=("s0.w4", "s0.w5")),
                 4: W("leave", "VERB", "ccomp", "رفتن", ud=("s0.w5", "s0.w2"), feats={"tense": "past"})}
        parts = {0: "او", 1: "گفتن", 2: "که", 3: "او", 4: "رفتن"}
        with mock.patch.object(GO, "GLOSS_VERB_LAST", True):
            self.assertEqual(said("en", words, parts, "fa"), "او گفتن که او رفتن")

    def test_an_english_gloss_untouched(self):
        words, parts = self.FA4
        with mock.patch.object(GO, "GLOSS_VERB_LAST", True), mock.patch.object(GO, "GLOSS_EZAFE", True):
            self.assertEqual(said("fa", words, parts, "en"), said("fa", words, parts, "en"))


if __name__ == "__main__":
    unittest.main()
