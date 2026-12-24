#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""English as the text, glossed in the learner's language (a0.8.7, lane entext).

    python3 -m unittest discover -s tests -p test_glossing_en_text.py

G1: the translation's words (lib/glosstranslate.words) for every script: a combining mark stays inside its word, a
half space joins a Persian word, and a script without spaces is cut into words by Parseh's own cutter (lib/words.py:
SudachiPy for Japanese, spacy-pkuseg for Chinese), or by its letters where the cutter is not installed.
"""
import os
import re
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import glosstranslate         # noqa: E402

# the words() of a0.8.6 and before, which every translation written in English must still get exactly
_OLD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)


def cut(text):
    return [text[a:b] for a, b in glosstranslate.words(text)]


def can_cut(code):
    try:
        import words
        return words.available(code)
    except Exception:
        return False


class TranslationWords(unittest.TestCase):
    def test_english_is_cut_as_before(self):
        for t in ("The old man opened the door slowly.", "If you don't hurry up, we'll miss the last train to London.",
                  "rock'n'roll, well-known — Harry’s 2nd café at 10:30; O'Brien's", "naïve résumé (1999) _x_ a_b",
                  "", "   ", "Mr. Gatsby’s—“ah!”"):
            self.assertEqual(glosstranslate.words(t), [[m.start(), m.end()] for m in _OLD.finditer(t)], t)

    def test_a_vowel_sign_stays_in_its_hindi_word(self):
        t = "\u092c\u0942\u0922\u093c\u0947 \u0906\u0926\u092e\u0940 \u0928\u0947 \u0927\u0940\u0930\u0947-" \
            "\u0927\u0940\u0930\u0947 \u0926\u0930\u0935\u093e\u091c\u093e \u0916\u094b\u0932\u093e\u0964"
        self.assertEqual(cut(t), t.rstrip("\u0964").replace("-", " ").split())

    def test_a_short_vowel_and_a_half_space_stay_in_their_word(self):
        fa = "\u0644\u064f\u063a\u064e\u062a \u062e\u0627\u0646\u0647\u200c\u0627\u0634 \u0645\u06cc\u200c\u0631\u0648\u0645."
        self.assertEqual(cut(fa), ["\u0644\u064f\u063a\u064e\u062a", "\u062e\u0627\u0646\u0647\u200c\u0627\u0634",
                                   "\u0645\u06cc\u200c\u0631\u0648\u0645"])
        ar = "\u0641\u064e\u062a\u064e\u062d\u064e \u0627\u0644\u0652\u0628\u064e\u0627\u0628\u064e"
        self.assertEqual(cut(ar), ar.split())

    def test_japanese_is_cut_into_words(self):
        if not can_cut("ja"):
            self.skipTest("SudachiPy is not installed in this Python")
        t = "\u5f7c\u5973\u306f\u5bdd\u308b\u524d\u306b\u8f9e\u66f8\u3067\u305d\u306e\u8a00\u8449\u3092\u8abf\u3079\u305f\u3002"
        got = cut(t)
        for w in ("\u5f7c\u5973", "\u8f9e\u66f8", "\u8a00\u8449", "\u8abf\u3079\u305f"):
            self.assertIn(w, got)
        self.assertNotIn("\u3002", "".join(got))

    def test_chinese_is_cut_into_words_and_latin_apart(self):
        if not can_cut("zh"):
            self.skipTest("spacy-pkuseg is not installed in this Python")
        t = "\u8001\u4eba\u5728\u8f66\u7ad9\u7b49\u5f85\u4e86\u8fd1\u4e24\u4e2a\u5c0f\u65f6\u3002"
        got = cut(t)
        for w in ("\u8001\u4eba", "\u8f66\u7ad9", "\u7b49\u5f85", "\u5c0f\u65f6"):
            self.assertIn(w, got)
        got = cut("\u4ed6\u53bb\u4e86London 2\u6b21\u3002")
        self.assertIn("London", got)
        self.assertNotIn("\u53bb\u4e86London", got)

    def test_without_the_cutter_an_unspaced_script_is_still_more_than_one_word(self):
        import words
        with mock.patch.object(words, "available", return_value=False):
            glosstranslate._words.cache_clear()
            try:
                zh = cut("\u8001\u4eba\u5728\u8f66\u7ad9")
                ja = cut("\u5f7c\u5973\u306f\u8f9e\u66f8\u3067")
            finally:
                glosstranslate._words.cache_clear()
        self.assertEqual(zh, list("\u8001\u4eba\u5728\u8f66\u7ad9"))
        self.assertEqual(ja, ["\u5f7c\u5973", "\u306f", "\u8f9e\u66f8", "\u3067"])

    def test_spans_are_in_order_and_never_cross(self):
        for t in ("\u5f7c\u5973\u306f Harry \u3068\u8a71\u3057\u305f\u3002", "\u0917\u092f\u093e \u0939\u0948",
                  "\u8001\u4eba\u5728\u8f66\u7ad9"):
            last = 0
            for a, b in glosstranslate.words(t):
                self.assertTrue(last <= a < b <= len(t), (t, a, b))
                last = b


if __name__ == "__main__":
    unittest.main()
