# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, the sound lane's turn 2: a Persian form's classical romanisation made the Iranian one (lib/wordsound.py
fa_modern, from lib/wordgen.py word_choice; lib/lang/fa.ipa.json `roman.prefer` now takes a row with e or o).

Wiktionary's conjugation tables romanise some forms only in the classical (Dari) way: šunīda, warzīda, šumurd,
mē-tarsa, dāra.  The lemma's IPA is the Iranian reading (šenidan).  An A/B reader on 69 changed lines of the yardstick
and of the fa-en pack's sample: 65 better, 0 worse, 4 equal."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402,F401  (puts lib/ on the path)
import wordsound                                               # noqa: E402
import translit                                                # noqa: E402


class FaModern(unittest.TestCase):
    def m(self, word, sound, said="", head=""):
        return wordsound.fa_modern(word, sound, said, head)

    def test_the_long_vowels_and_the_past_stem(self):
        self.assertEqual(self.m("شنیده", "šunīda", "šenidan", "شنیدن"), "šenide")
        self.assertEqual(self.m("ورزیده", "warzīda", "varzidan", "ورزیدن"), "varzide")

    def test_a_past_stem_with_classical_short_vowels(self):
        self.assertEqual(self.m("شمرد", "šumurd", "šomordan", "شمردن"), "šomord")
        self.assertEqual(self.m("می‌مرد", "mi-murd", "mordan", "مردن"), "mi-mord")

    def test_a_present_stem_is_not_the_past_one(self):
        # بخشیدن's present baxš- and its -ad have the past stem's consonants: a says nothing classical
        self.assertEqual(self.m("می‌بخشد", "mi-baxšad", "baxšidan", "بخشیدن"), "mi-baxšad")

    def test_a_colloquial_stem_the_word_does_not_write(self):
        # اومد writes no آمد: umad stays (colloquial "he came")
        self.assertEqual(self.m("اومد", "umad", "āmadan", "آمدن"), "umad")

    def test_the_final_heh_and_the_prefixes(self):
        self.assertEqual(self.m("داره", "dāra"), "dāre")
        self.assertEqual(self.m("می‌ترسه", "mē-tarsa", "tarsidan", "ترسیدن"), "mi-tarse")
        self.assertEqual(self.m("بنوشد", "binōšad"), "benušad")
        self.assertEqual(self.m("نه", "na"), "na")

    def test_the_final_heh_before_a_stop(self):
        # a0.8.7, core's plain read row 49: «راه می‌افته.» said mi-afta, the word carrying its full stop
        self.assertEqual(self.m("می‌ترسه.", "mē-tarsa", "tarsidan", "ترسیدن"), "mi-tarse")
        self.assertEqual(self.m("داره،", "dāra"), "dāre")
        self.assertEqual(self.m("نه.", "na"), "na")

    def test_a_present_stem_the_past_stem_begins_with_takes_its_vowels(self):
        # افتادن: the past stem افتاد is the present افت + اد, so the present says oft (mi-ofte, not mi-afte);
        # کشیدن: کشید is کش + ید, keš.  گرفتن's گیر is no beginning of گرفت, بردن's بر + د is no rule (bar, not bor)
        self.assertEqual(self.m("می‌افته", "mē-afta", "oftādan", "افتادن"), "mi-ofte")
        self.assertEqual(self.m("می‌کشه", "mē-kaša", "kešidan", "کشیدن"), "mi-keše")
        self.assertEqual(self.m("می‌بره", "mē-bara", "bordan", "بردن"), "mi-bare")
        self.assertEqual(self.m("می‌گیره", "mē-gīra", "gereftan", "گرفتن"), "mi-gire")
        self.assertEqual(self.m("نه", "nah or neh", "nehādan", "نهادن"), "nah or neh", "no prefix: the word نه")
        self.assertEqual(self.m("می‌بلعد", "mi-bal'ad", "bal'idan", "بلعیدن"), "mi-bal'ad")
        self.assertEqual(self.m("می‌رسیم", "mi-resim", "rasidan", "رسیدن"), "mi-resim", "an e is never lowered to a")
        self.assertEqual(self.m("می‌بخشد", "mi-baxšad", "baxšidan", "بخشیدن"), "mi-baxšad")

    def test_a_modern_sound_is_left(self):
        self.assertEqual(self.m("کتاب", "ketāb"), "ketāb")
        self.assertEqual(self.m("رفت", "raft", "raftan", "رفتن"), "raft")

    def test_off(self):
        self.addCleanup(setattr, wordsound, "RULE_FA_MODERN_FORM", wordsound.RULE_FA_MODERN_FORM)
        wordsound.RULE_FA_MODERN_FORM = False
        self.assertEqual(self.m("شنیده", "šunīda", "šenidan", "شنیدن"), "šunīda")


class PreferTheIranianRow(unittest.TestCase):
    def test_a_row_with_e_before_the_classical_one(self):
        self.assertEqual(translit.form_sound("fa", ["šunīdá", "šunīda", "šenidé"]), "šenide")

    def test_the_first_row_where_none_is_iranian(self):
        self.assertEqual(translit.form_sound("fa", ["kardam", "kard"]), "kardam")


if __name__ == "__main__":
    unittest.main()
