#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""NAMES READ FROM THE OTHER SIDE (a0.8.5, TODOs/PROMPT-a0.8.5-seven-line-persian-sounds.md, Part 2; lib/wordnames.py):
a word of a Persian or Arabic sentence nothing else reads is read as a name of the sentence's translation in Latin
letters (any language, and the English of a bridged pair), its consonants agreeing, marked a guess, LAST in the
order; Persian's hand list of names; the one place for another source of sounds before the guess.  And two small
Arabic mends: the article written with a tatweel before a figure, an adjective after a word in ة.

Stand-in dictionaries (Persian's from tests/test_words_line_ezafe.py, Arabic's from tests/test_words_line_arabic.py):
no test reads a real pack or the network."""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.realpath(__file__))
import test_words_line_ezafe as FAX                            # noqa: E402  (puts lib/ on the path)
import test_words_line_arabic as ARX                           # noqa: E402
import lookup                                                  # noqa: E402
import wordgen                                                 # noqa: E402
import wordnames                                               # noqa: E402


class Persian(FAX.Dict):
    def setUp(self):
        super().setUp()
        # the names, not the parse: the installed analyzer is pinned off (core's full set-up, 12-25: its parse wrote
        # edvārd-e kār-e xub, an ezafe this suite does not speak of)
        q = mock.patch("analyzer.available", return_value=False)
        q.start()
        self.addCleanup(q.stop)

    def read(self, text, other=None):
        return wordgen.sentence_reading("fa", text, other=other)

    def word(self, said, sound):
        for w in said.get("translit_words") or ():
            if w.get("t", "").rstrip(".,!?؟") == sound:
                return w
        raise AssertionError("no %r in %r" % (sound, [w.get("t") for w in said.get("translit_words") or ()]))

    def test_a_name_from_the_english_side(self):
        said = self.read("رابرت کار خوب", other="Robert works well.")
        self.assertEqual(said["translit"], "rābert kār xub")
        self.assertEqual(self.word(said, "rābert").get("guess"), wordnames.GUESS_NAME)

    def test_a_name_in_the_possessive(self):
        self.assertEqual(wordnames.capitals("This is Marco's problem, and Jesus' too."), ["Marco", "Jesus"])
        self.assertEqual(self.read("مارکو کار خوب", other="Marco's work is good.")["translit"], "mārko kār xub")

    def test_a_name_with_punctuation_on_it(self):
        # the lookup leaves the comma on the word («جیمز،»): the hand list and the guess ask the word without it
        self.assertEqual(self.read("مارکو، کار خوب", other="Marco works well.")["translit"], "mārko, kār xub")
        with mock.patch.object(lookup, "rules", lambda code: {"line": {"names": {"زیری": "ziri"}}}):
            self.assertEqual(self.read("زیری، کار خوب")["translit"], "ziri, kār xub")           # the hand list

    def test_any_latin_side_italian(self):
        self.assertEqual(self.read("مارکو کار خوب", other="Marco lavora bene.")["translit"], "mārko kār xub")

    def test_the_english_of_a_bridged_pair(self):
        side = wordnames.other_side("Marco lavora bene.", {"mid": "Edward works well.", "via": "eng"})
        self.assertEqual(self.read("ادوارد کار خوب", other=side)["translit"], "edvārd kār xub")

    def test_the_consonants_must_agree(self):
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (its own gaps and rules)
        self.assertIn("…", self.read("رابرت کار خوب", other="Jim works well.")["translit"])

    def test_a_capital_at_the_start_proves_nothing(self):
        self.assertEqual(wordnames.capitals("Il lavoro è buono. The work is good, says Tom."), ["Tom"])

    def test_a_word_the_dictionary_reads_is_never_touched(self):
        said = self.read("کار خوب", other="Kur Xob")
        self.assertEqual(said["translit"], "kār xub")
        self.assertNotIn("guess", self.word(said, "kār"))

    def test_the_hand_list_before_the_guess(self):
        said = self.read("تام کار خوب", other="Tim works well.")       # the list's, whatever the other side says
        self.assertEqual(said["translit"], "tām kār xub")
        self.assertNotIn("guess", self.word(said, "tām"))

    def test_the_hand_list(self):
        with mock.patch.object(lookup, "rules", lambda code: {"line": {"names": {"زیری": "ziri"}}}):
            said = self.read("زیری کار خوب")
        self.assertEqual(said["translit"], "ziri kār xub")
        self.assertNotIn("guess", self.word(said, "ziri"))

    def test_the_count_reads_it(self):
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (its own gaps and rules)
        self.assertEqual(len(wordgen.unread_words("fa", "رابرت کار خوب")), 1)
        self.assertEqual(wordgen.unread_words("fa", "رابرت کار خوب", "Robert works well."), [])

    def test_the_one_place_before_the_guess(self):
        """The list of sounds (wordgen.list_sound, the one path) is asked before the name guess, after the hand list."""
        # (its vowels can be Robert's: wordgen.list_or_name keeps the list's where they can)
        said = {"sound": "robert", "alts": [], "pos": "", "several": False, "source": {"key": "k", "name": "a list"}}
        with mock.patch.object(wordgen, "list_sound", lambda *a, **k: said):
            self.assertEqual(self.read("رابرت کار خوب", other="Robert works well.")["translit"], "robert kār xub")
        with mock.patch.object(wordgen, "list_sound", lambda *a, **k: said), \
                mock.patch.object(lookup, "rules", lambda code: {"line": {"names": {"رابرت": "rabart"}}}):
            self.assertEqual(self.read("رابرت کار خوب", other="Robert works well.")["translit"], "rabart kār xub")


class Letters(unittest.TestCase):
    def test_persian_sounds(self):
        for w, latin, snd in (("شیکاگو", "Chicago", "šikāgo"), ("بوستون", "Boston", "boston"),
                              ("هرمیون", "Hermione", "hermyun"), ("مری", "Mary", "mari")):
            self.assertEqual(wordnames.name_guess("fa", w, latin), snd)

    def test_arabic_sounds(self):
        self.assertEqual(wordnames.name_guess("ar", "كريمو", "Sono Karimo."), "karīmū")


class Arabic(ARX.Tmp):
    def test_a_name_from_an_italian_side(self):
        said = wordgen.sentence_reading("ar", "أنا كريمو", other="Sono Karimo.")
        self.assertEqual(said["translit"], "ana karīmū")

    def test_the_article_with_a_tatweel_before_a_figure(self):
        line = wordgen.sentence_reading("ar", "في الـ 24 بيت")["translit"]
        self.assertNotIn("al- al-", line)
        self.assertEqual(line, "fī l- 24 bayt")


    def test_the_article_written_apart_is_not_the_end_of_another_word(self):
        # خلال ال 24: the lookup's ال was placed inside خلال, the line said "… al- al- 24"
        line = wordgen.sentence_reading("ar", "في البيت في ال 24 بيت")["translit"]
        self.assertNotIn("al- al-", line)
        self.assertTrue(line.endswith("fī l- 24 bayt"), line)

if __name__ == "__main__":
    unittest.main()
