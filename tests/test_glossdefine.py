# SPDX-License-Identifier: GPL-3.0-or-later
"""The language's own dictionary read into the learner's language (lib/glossdefine.py, a0.8.10): what its definition
says of a word the bilingual dictionary lacks, and which word of the sentence's translation is that word's.  The
dictionary and the translators are stand-ins written here: nothing installed is read."""
import contextlib
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import glossdefine as D                                         # noqa: E402
import glosstranslate                                           # noqa: E402
import owndict                                                  # noqa: E402

BACKSTAGE = "پشت\u200cصحنه"
ENTRIES = {
    BACKSTAGE: ["۱. محوطه‌ای در پشت فضای نمایشی ۲. محوطه‌ای در خارج از دید دوربین"],
    "عزل": ["برکناری، بیکار کردن"],
    "یواشکی": ["به آرامی و آهستگی"],
    "کرانه": ["زمینی که در کنار دریا یا رود قرار گرفته است"],
}
SAID = {
    "one": {BACKSTAGE: "Behind the Scenes", "محوطه‌ای در پشت فضای نمایشی": "An area behind the stage",
            "محوطه‌ای در خارج از دید دوربین": "An area out of the camera's view",
            "عزل": "The Departure of Iran.", "برکناری": "Removal", "بیکار کردن": "To dismiss",
            "برکناری، بیکار کردن": "Removal, dismissal", "یواشکی": "The Secret Service",
            "به آرامی و آهستگی": "Gently and slowly",
            "کرانه": "It is a bank", "زمینی که در کنار دریا یا رود قرار گرفته است": "Land beside the sea or a river"},
    "two": {BACKSTAGE: "behind the scenes", "عزل": "dismissal", "برکناری": "removal"},
}


@contextlib.contextmanager
def stood_in(providers=("one",), entries=ENTRIES):
    asked = []

    def translate(code, gloss, texts, provider=None, **_):
        asked.append((provider, list(texts)))
        return [SAID[provider].get(t, "") for t in texts]
    with mock.patch.object(glosstranslate, "server_providers", lambda c, g: [{"id": p, "have": True} for p in providers]), \
            mock.patch.object(glosstranslate, "translate", translate), \
            mock.patch.object(owndict, "available", lambda code: True), \
            mock.patch.object(owndict, "entries", lambda code, w, **_: [
                {"id": "fa.wiktionary:1", "senses": [{"n": n, "definition": d} for n, d in enumerate(entries[w])]}]
                if w in entries else []):
        yield asked


def words(text):
    return [w.strip(".,").casefold() for w in text.split()]


class TheDefinition(unittest.TestCase):
    def test_a_line_that_numbers_its_senses_is_cut_into_them(self):
        with stood_in():
            got = D.definitions("fa", BACKSTAGE)
        self.assertEqual([d for _e, _n, d in got], ["محوطه‌ای در پشت فضای نمایشی", "محوطه‌ای در خارج از دید دوربین"])

    def test_a_definition_with_one_number_in_it_is_whole(self):
        with stood_in(entries={"سده": ["دوره‌ای برابر با 100. سال"]}):
            self.assertEqual([d for _e, _n, d in D.definitions("fa", "سده")], ["دوره‌ای برابر با 100. سال"])

    def test_each_text_is_asked_once_in_one_call_a_translator(self):
        with stood_in(("one", "two")) as asked:
            D.define("fa", "en", ["عزل", "عزل", "یواشکی"])
        self.assertEqual([p for p, _ in asked], ["one", "two"] * 2, "the words, then their definitions")
        for _p, texts in asked:
            self.assertEqual(len(texts), len(set(texts)))

    def test_the_definition_of_a_word_with_a_meaning_is_asked_only_where_the_translation_shows_it(self):
        for shown, calls in ((False, 1), (True, 2)):
            with stood_in() as asked:
                D.define("fa", "en", [BACKSTAGE], have={BACKSTAGE}, shown=lambda t: shown)
            self.assertEqual(len(asked), calls)

    def test_with_no_translator_it_says_nothing(self):
        with stood_in(()):
            self.assertEqual(D.define("fa", "en", ["عزل"]), {})

    def test_the_explanation_is_the_first_definition_in_the_learner_s_language(self):
        with stood_in():
            d = D.define("fa", "en", [BACKSTAGE])[BACKSTAGE]
        self.assertEqual(D.explanation(d), "An area behind the stage")


class TheMeaning(unittest.TestCase):
    def take(self, word, translation="", have=(), taken=(), providers=("one",)):
        with stood_in(providers):
            d = D.define("fa", "en", [word])[word]
            return [c["text"] for c in D.candidates("fa", "en", word, d, [words(translation)] if translation else [],
                                                    list(have), set(taken))]

    def test_the_sentence_s_translation_shows_the_word(self):
        self.assertEqual(self.take(BACKSTAGE, "Behind the scenes before the taping.")[0], "behind the scenes")

    def test_a_definition_s_short_piece_is_a_meaning(self):
        self.assertEqual(self.take("عزل")[0], "removal")
        self.assertEqual(self.take("یواشکی")[0], "gently and slowly")

    def test_the_word_alone_that_nothing_bears_out_is_never_taken(self):
        self.assertNotIn("departure of Iran", self.take("عزل"))
        self.assertFalse([t for t in self.take("یواشکی") if "secret" in t.casefold()])

    def test_a_word_of_the_translation_the_definition_s_head_names_is_the_word_s(self):
        self.assertEqual(self.take("کرانه", "They saw the land from the river."), ["land"])

    def test_never_where_another_word_of_the_sentence_says_it(self):
        self.assertEqual(self.take("کرانه", "They saw the land from the river.", taken=["land"]), [])

    def test_a_word_with_meanings_gets_one_only_where_the_translation_shows_it(self):
        self.assertEqual(self.take("عزل", have=["isolation"]), [])
        self.assertEqual(self.take("عزل", "His removal surprised us.", have=["isolation"]), ["removal"])

    def test_a_meaning_already_there_is_not_given_twice(self):
        self.assertEqual(self.take("عزل", "His removal surprised us.", have=["removal"]), [])

    def test_over_the_dictionary_s_own_meaning_only_what_something_else_bears_out(self):
        # the translator took a rhinoceros for a raven, alone and in the sentence
        said = {"one": {"کرگدن": "Raven", "جانوری بزرگ با شاخی بر بینی": "A large animal with a horn on its nose"}}
        with mock.patch.dict(SAID, said), stood_in(entries={"کرگدن": ["جانوری بزرگ با شاخی بر بینی"]}):
            d = D.define("fa", "en", ["کرگدن"])["کرگدن"]
            tw = [words("The raven met the rabbit.")]
            self.assertEqual(D.candidates("fa", "en", "کرگدن", d, tw, ["rhinoceros"]), [])
            self.assertEqual(D.candidates("fa", "en", "کرگدن", d, tw, [])[0]["text"], "raven")

    def test_a_phrase_is_shown_only_where_it_stands_as_it_is(self):
        with mock.patch.dict(SAID, {"one": {"یک‌طرفه": "In a way"}}), stood_in(entries={}):
            d = D.define("fa", "en", ["یک‌طرفه"])["یک‌طرفه"]
            self.assertEqual(D.candidates("fa", "en", "یک‌طرفه", d, [words("It is a one way street.")], []), [])
            self.assertEqual(D.candidates("fa", "en", "یک‌طرفه", d, [words("It is true in a way.")], [])[0]["text"], "in a way")

    def test_a_definition_alone_does_not_put_two_known_words_aside(self):
        # tr "sıcak yemek verdi": yemek vermek, by its definition, is inviting guests to dinner; she gave a warm meal
        d = {"alone": {"one": "to eat"}, "short": [{"by": "one", "of": "x", "text": "to invite guests to dinner", "n": 0}],
             "whole": []}
        said = [words("She gave Simbegwire a warm meal.")]
        self.assertTrue(D.candidates("tr", "en", "yemek vermek", d, said, []))
        self.assertEqual(D.candidates("tr", "en", "yemek vermek", d, said, [], several=True), [])
        said = [words("They invite guests to dinner.")]
        self.assertTrue(D.candidates("tr", "en", "yemek vermek", d, said, [], several=True), "the translation shows it")

    def test_a_verb_is_given_a_verb(self):
        pos = {"dismiss": ["verb"], "combine": ["verb", "noun"], "quiet": ["adj", "verb"], "word": ["noun", "verb"]}
        with mock.patch("lookup.pos_of", lambda code, w, **_: pos.get(w, ["noun"])), \
                mock.patch("lookup.pos_weights", lambda code, w, **_: [(p, 1) for p in pos.get(w, ["noun"])]), \
                mock.patch("glossagree._en_lemmas", lambda w: [w] + (["combine"] if w in ("combined", "combining") else [])):
            self.assertEqual(D.as_verb("en", "to combine"), "to combine")
            self.assertEqual(D.as_verb("en", "combined"), "to combine")
            self.assertEqual(D.as_verb("en", "to combining things"), "to combine things")
            self.assertEqual((D.as_verb("en", "word"), D.as_verb("en", "quiet")), ("", ""))
            self.assertEqual(D.as_verb("en", "to quiet"), "to quiet", "the translator said a verb")
            self.assertEqual(D.as_verb("en", "combine"), "to combine")
            self.assertEqual(D.as_verb("en", "presentation"), "")
        self.assertEqual((D.as_verb("it", "unire"), D.as_verb("it", "unione")), ("unire", ""))


class APlainMeaning(unittest.TestCase):
    def test_a_translator_s_sentence_is_no_meaning(self):
        for t in ("It is a house", "I'm going", "He has gone", "There was none", "the man's here", ""):
            self.assertEqual(D._plain("en", t), "", t)

    def test_stops_articles_and_capitals_go(self):
        self.assertEqual(D._plain("en", "The Removal."), "removal")
        self.assertEqual(D._plain("en", "Behind the Scenes"), "behind the scenes")
        self.assertEqual(D._plain("it", "Il gatto."), "gatto")
        self.assertEqual(D._plain("de", "Das Haus"), "Haus")


if __name__ == "__main__":
    unittest.main()
