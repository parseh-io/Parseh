# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, the lookup mend: lib/letters.json, read by lib/letters.py only.  The cases are the misses the 2,000-form
measure found per language (12-25) and the rows core and the forms lane sent."""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import letters                                                  # noqa: E402


def spellings(code, word):
    return [v for v, _why in letters.variants(code, word)]


class Fold(unittest.TestCase):
    def test_persian_arabic_letters_become_persian_ones_and_nothing_else(self):
        self.assertEqual(letters.fold("fa", "يكديگر"), "یکدیگر")
        self.assertEqual(letters.fold("fa", "معنايي"), "معنایی")
        self.assertEqual(letters.fold("fa", "كتـاب"), "کتاب")            # the tatweel dropped
        # a correct Persian spelling is never changed by the fold: it is also applied to the meaning line
        for w in ("مؤثر", "روشنائی", "خانهٔ", "معمولاً"):
            self.assertEqual(letters.fold("fa", w), w)

    def test_the_fold_is_idempotent_and_touches_no_case(self):
        for code, w in (("fa", "يكي"), ("ar", "مـكتبة"), ("tr", "İstanbul"), ("de", "Straße")):
            self.assertEqual(letters.fold(code, letters.fold(code, w)), letters.fold(code, w))
        self.assertEqual(letters.fold("tr", "İstanbul"), "İstanbul")

    def test_arabic_keeps_its_own_ya_and_kaf(self):
        self.assertEqual(letters.fold("ar", "كتابي"), "كتابي")
        self.assertEqual(letters.fold("ar", "مـكتبة"), "مكتبة")

    def test_a_language_with_no_block_and_a_variety(self):
        self.assertEqual(letters.fold("en", "colour"), "colour")
        self.assertEqual(letters.variants("en", "colour"), [])
        self.assertEqual(letters.fold("ar-eg", "مـكتب"), "مكتب")          # the variety falls back to Arabic
        self.assertEqual(letters.variants("xx", "word"), [])


class Variants(unittest.TestCase):
    def test_persian_hamza_seats_and_the_ee_spellings(self):
        self.assertIn("مؤثر", spellings("fa", "موثر"))
        self.assertIn("روشنایی", spellings("fa", "روشنائی"))
        self.assertIn("خانه", spellings("fa", "خانهٔ"))
        # one place at a time: a word with two و gets each tried alone, never both at once
        self.assertNotIn("مؤمؤ", spellings("fa", "مومو"))
        self.assertIn("مؤمو", spellings("fa", "مومو"))

    def test_arabic_hamza_alef_and_ta_marbuta_at_the_end_only(self):
        self.assertIn("احمد", spellings("ar", "أحمد"))
        self.assertIn("أحمد", spellings("ar", "احمد"))
        self.assertIn("مدرسه", spellings("ar", "مدرسة"))
        self.assertIn("مدرسة", spellings("ar", "مدرسه"))
        self.assertNotIn("مدرسةا", spellings("ar", "مدرسها"))           # ه inside a word is not ta marbuta
        self.assertIn("على", spellings("ar", "علي"))

    def test_hindi_nukta_nasals_and_the_class_nasal_before_its_stop(self):
        self.assertIn("खयाल", spellings("hi", "ख़याल"))
        self.assertIn("नजर", spellings("hi", "नज़र"))
        self.assertIn("वहाँ", spellings("hi", "वहां"))
        self.assertIn("वहां", spellings("hi", "वहाँ"))
        self.assertIn("लंबा", spellings("hi", "लम्बा"))
        self.assertIn("लम्बा", spellings("hi", "लंबा"))
        self.assertIn("हिन्दी", spellings("hi", "हिंदी"))
        # the anusvara before a dental is न्, never म्
        self.assertNotIn("हिम्दी", spellings("hi", "हिंदी"))

    def test_turkish_circumflex_and_german_umlaut_spellings(self):
        self.assertIn("ziyade", spellings("tr", "ziyâde"))
        self.assertIn("kâr", spellings("tr", "kar"))
        self.assertIn("Strasse", spellings("de", "Straße"))
        self.assertIn("schön", spellings("de", "schoen"))

    def test_every_variant_says_why_and_the_word_itself_is_never_one(self):
        for code, w in (("fa", "موثر"), ("hi", "वहां"), ("de", "Straße")):
            got = letters.variants(code, w)
            self.assertTrue(got)
            self.assertTrue(all(why for _v, why in got))
            self.assertNotIn(letters.fold(code, w), [v for v, _ in got])


class Chinese(unittest.TestCase):
    """zh answers from the installed bilingual dictionary's form rows first (the Unihan provider held out here)."""

    def setUp(self):
        self.no_unihan = mock.patch.object(letters, "_unihan", return_value=[])
        self.no_unihan.start()

    def tearDown(self):
        self.no_unihan.stop()

    def test_traditional_and_simplified_from_the_dictionary_both_ways(self):
        rows = {("说法", "trad"): [("說法", "Simplified-Chinese")], ("說法", "simp"): [("说法", "Simplified-Chinese")]}

        class C:
            def execute(self, q, args):
                w = args[0]
                return rows.get((w, "trad" if "x.form = ?" in q else "simp"), [])
        with mock.patch.dict(letters._PAIRS, clear=True), \
             mock.patch("lookup.available", return_value=True), mock.patch("lookup._conn", return_value=C()):
            self.assertEqual(letters.variants("zh", "说法"), [("說法", "the traditional spelling of 说法")])
            self.assertEqual(letters.variants("zh", "說法"), [("说法", "the simplified spelling of 說法")])
        self.assertEqual(letters.fold("zh", "说法"), "说法")

    def test_a_dictionary_fetched_again_while_the_server_runs_gives_its_own_pairs(self):
        rows = {"x": [("說法", "Simplified-Chinese")]}

        class C:
            def execute(self, q, args):
                return rows["x"] if "x.form = ?" in q and args[0] == "说法" else []
        stamp = [(1, 100)]
        with mock.patch.dict(letters._PAIRS, clear=True), \
             mock.patch("lookup.available", return_value=True), mock.patch("lookup._conn", return_value=C()), \
             mock.patch("lookup._stamp", side_effect=lambda p: stamp[0]):
            self.assertEqual(spellings("zh", "说法"), ["說法"])
            rows["x"] = [("説法", "Simplified-Chinese")]          # zh.db rebuilt: another pair, another stamp
            stamp[0] = (2, 120)
            self.assertEqual(spellings("zh", "说法"), ["説法"])


class ChineseByCharacter(unittest.TestCase):
    """zh's second provider: Unicode's Unihan table (lib/lang/zh.unihan.json), each character's counterparts in the
    other script -- for a word the bilingual dictionary's form rows do not pair (the owner's word of 12-25)."""

    def setUp(self):
        self.no_pairs = mock.patch.object(letters, "_bilingual_forms", return_value=[])
        self.no_pairs.start()

    def tearDown(self):
        self.no_pairs.stop()

    def test_a_simplified_word_is_offered_its_traditional_spellings_and_back(self):
        got = letters.variants("zh", "头发")
        self.assertIn("頭發", [v for v, _ in got])
        self.assertIn("頭髮", [v for v, _ in got])                              # 发 is 發 and 髮: the dictionary decides
        self.assertIn("头发", [v for v, _ in letters.variants("zh", "頭髮")])

    def test_the_word_itself_and_a_word_with_no_counterpart_give_nothing(self):
        self.assertEqual(letters.variants("zh", "人"), [])
        self.assertNotIn("头发", [v for v, _ in letters.variants("zh", "头发")])

    def test_a_merged_character_says_it_is_one_of_several(self):
        # the coordinator's ruling (12-25): 后 is both 後 and 后, 脏 both 髒 and 臟 -- such a spelling is a guess
        why = dict(letters.variants("zh", "後"))["后"]
        self.assertTrue(why.startswith("script: the simplified spelling, one of several:"), why)
        self.assertIn("後", why)
        self.assertIn("one of several", dict(letters.variants("zh", "头发"))["頭髮"])     # 发 is 發 and 髮
        # a character that maps one to one stays a plain script spelling
        self.assertEqual(dict(letters.variants("zh", "給"))["给"], "script: the simplified spelling")

    def test_a_dictionary_pair_unihan_does_not_make_is_a_guess(self):
        # zh.db's form rows pair 球 with 毬 and 停 with 仃 (another word); 到達 with 到达 Unihan confirms
        rows = {"球": [("毬", "the traditional spelling of 球")], "到達": [("到达", "the simplified spelling of 到達")]}
        with mock.patch.object(letters, "_bilingual_forms", side_effect=lambda c, w: rows.get(w, [])):
            self.assertIn("unconfirmed", dict(letters.variants("zh", "球"))["毬"])
            self.assertEqual(dict(letters.variants("zh", "到達"))["到达"], "the simplified spelling of 到達")

    def test_never_more_than_the_guard_allows(self):
        self.assertLessEqual(len(letters.variants("zh", "发干发干发干发干")), letters.MAX_VARIANTS)

    def test_the_dictionarys_own_pairs_come_first(self):
        with mock.patch.object(letters, "_bilingual_forms", return_value=[("頭髮", "the traditional spelling of 头发")]):
            got = letters.variants("zh", "头发")
        self.assertEqual(got[0], ("頭髮", "the traditional spelling of 头发"))
        self.assertEqual(len([v for v, _ in got if v == "頭髮"]), 1)

    def test_the_table_says_its_unicode_version_and_its_licence_is_beside_it(self):
        t = letters._unihan_table()
        self.assertTrue(t["unicode_version"])
        lic = os.path.join(os.path.dirname(letters.PATH), "lang", "zh.unihan.UNICODE-LICENSE.txt")
        with open(lic, encoding="utf-8") as fh:
            self.assertIn("UNICODE LICENSE V3", fh.read())


if __name__ == "__main__":
    unittest.main()
