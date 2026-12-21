#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TRANSLITERATION LINE IN HINDI, CHINESE AND JAPANESE (a0.8.5, the seven points: the other languages,
TODOs/PROMPT-a0.8.5-seven-line-hi-zh-ja.md), and the "or" crash of every language.

Stand-in dictionaries: no test reads a real pack or the network."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
sys.path.insert(0, HERE)

import lookup                                                    # noqa: E402
import wordgen                                                   # noqa: E402
import wordsound                                                 # noqa: E402
from test_words_transliteration import Tmp, dictionary           # noqa: E402


class SoundOr(Tmp):
    """0. A word whose sound is "or" (Hindi ओर "side") lost the WHOLE sentence's line: the sound was split as the
    English "or" between two alternatives, nothing was left, and max() of nothing failed."""

    def test_choose_keeps_a_sound_that_is_or(self):
        self.assertEqual(wordsound.choose([{"sound": "or", "entry": 1}], code="hi")["sound"], "or")
        self.assertEqual(wordsound.choose([{"sound": "or", "entry": 1}, {"sound": "or", "entry": 2}],
                                          code="fa")["sound"], "or")
        # two sounds written as one are still split (the dictionary's "nah or neh")
        self.assertEqual(wordsound.choose([{"sound": "nah or neh", "entry": 1}], code="fa")["sound"], "nah")

    def test_hindi_line_with_or(self):
        dictionary(lookup.path_for("hi"), [("ओर", "or", "noun", "side", []), ("मेरी", "merī", "pron", "my", []),
                                           ("देखा", "dekhā", "verb", "saw", [])])
        self.assertEqual(wordgen.sentence_reading("hi", "मेरी ओर देखा")["translit"], "merī or dekhā")

    def test_persian_line_with_or(self):
        dictionary(lookup.path_for("fa"), [("اُر", "or", "noun", "a stand-in word said or", []),
                                           ("این", "in", "det", "this", []), ("کار", "kār", "noun", "work", [])])
        self.assertEqual(wordgen.sentence_reading("fa", "این اُر کار")["translit"], "in or kār")


if __name__ == "__main__":
    unittest.main()
