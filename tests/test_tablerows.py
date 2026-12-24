#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/getdict.py's reading of a translation table's row (lane dict, a0.8.7; en-AS-THE-TEXT.md G8).  en.db's Persian
rows had no ZWNJ (0 of 30,565) and full vowel marks (لُغَتنَامَه); its Chinese rows mixed Dungan in Cyrillic (цы, эр),
Hokkien and Mandarin, and joined the two scripts ("時 /时"); a table's English note stayed in the equivalent
("را for definite direct object")."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import getdict  # noqa: E402
import glossline  # noqa: E402

FA = {"لغتنامه": "لغت‌نامه", "واژهنامه": "واژه‌نامه", "کتاب": "کتاب", "فرهنگنامه": "فرهنگ‌نامه"}


def rows(code, word, tags=""):
    return getdict._table_words(code, word, tags, fa_spell=FA.get)


class Persian(unittest.TestCase):
    def test_marks_off_and_zwnj_restored(self):
        self.assertEqual(rows("fa", "لُغَتنامِه", "Iranian Persian"), [("لغت‌نامه", "Iranian Persian")])
        self.assertEqual(rows("fa", "کِتابِ لُغَت"), [("کتاب لغت", "")])

    def test_shadda_kept(self):
        self.assertEqual(rows("fa", "سِرّ"), [("سرّ", "")])

    def test_unknown_spelling_left(self):
        self.assertEqual(rows("fa", "نَامَه"), [("نامه", "")])

    def test_english_note_cut(self):
        self.assertEqual(rows("fa", "را for definite direct object"), [("را", "for definite direct object")])
        self.assertEqual(rows("fa", "more beautiful: زیباتر"), [("زیباتر", "more beautiful")])

    def test_romanisation_only_dropped(self):
        self.assertEqual(rows("fa", "mkm"), [])

    def test_template_read(self):
        self.assertEqual(rows("fa", "{{t+|1=fa|2=فرانسوی|tr=farânsavi}}"), [("فرانسوی", "")])


class Chinese(unittest.TestCase):
    def test_mandarin_only(self):
        self.assertEqual(rows("zh", "цы", "Dungan"), [])
        self.assertEqual(rows("zh", "囡仔", "Hokkien"), [])
        self.assertEqual(rows("zh", "孩子", "Chinese Mandarin"), [("孩子", "Chinese Mandarin")])
        self.assertEqual(rows("zh", "孺子", "literary,Chinese Mandarin"), [("孺子", "literary,Chinese Mandarin")])

    def test_two_scripts_two_forms(self):
        self.assertEqual(rows("zh", "時候 /时候", "Chinese Mandarin"),
                         [("時候", "Chinese Mandarin,Traditional-Chinese"),
                          ("时候", "Chinese Mandarin,Simplified-Chinese")])

    def test_note_and_latin_out(self):
        self.assertEqual(rows("zh", "or implied", "Chinese Mandarin"), [])
        self.assertEqual(rows("zh", "玖 (jiǔ)", "Chinese Mandarin"), [("玖", "Chinese Mandarin")])


class Others(unittest.TestCase):
    def test_gender_marks_left_to_table_items(self):
        self.assertEqual(rows("ar", "لِيرَة f or لَيْرَة"), [("لِيرَة f or لَيْرَة", "")])
        self.assertEqual(glossline.table_items("لِيرَة f or لَيْرَة"), ["لِيرَة", "لَيْرَة"])

    def test_note_only_row_dropped(self):
        self.assertEqual(rows("es", "plural"), [])
        self.assertEqual(rows("es", "conditional tense"), [])
        self.assertEqual(rows("de", "present tense form is often used"), [])

    def test_note_word_that_is_the_headword_kept(self):
        self.assertEqual(getdict._table_words("es", "plural", "", head="plural"), [("plural", "")])

    def test_ordinary_rows_untouched(self):
        self.assertEqual(rows("de", "Wörterbuch", "neuter"), [("Wörterbuch", "neuter")])
        self.assertEqual(rows("it", "colpo m di frusta"), [("colpo m di frusta", "")])
        self.assertEqual(rows("ja", "辞書"), [("辞書", "")])

    def test_capitalised_word_is_no_note(self):
        self.assertEqual(rows("de", "Form", "feminine"), [("Form", "feminine")])
        self.assertEqual(rows("de", "Future", "neuter"), [("Future", "neuter")])
        self.assertEqual(rows("fr", "dual", "masculine"), [("dual", "masculine")])

    def test_digits_kept(self):
        self.assertEqual(rows("ar", "11", "numeral"), [("11", "numeral")])

    def test_bracketed_label_cut_whole(self):
        self.assertEqual(rows("ar", "قَوْس m (plural: أَقْوَاس m pl, قَوْسَانِ", "masculine"), [("قَوْس", "masculine")])

    def test_bracketed_readings_split(self):
        self.assertEqual(rows("ja", "あとざん (atozan), こうざん (kōzan)"), [("あとざん", ""), ("こうざん", "")])

    def test_positional_template(self):
        self.assertEqual(rows("es", "{{t+|es|oreja|f}"), [("oreja", "")])

    def test_acronym_is_part_of_the_word(self):
        self.assertEqual(rows("hi", "QR कोड", "masculine"), [("QR कोड", "masculine")])

    def test_quoted_example_in_a_note_is_no_word(self):
        self.assertEqual(rows("hi", 'used for borrowed words, like in "स्टेशन"', "usually"), [])

    def test_romaji_pieces_out(self):
        self.assertEqual(rows("ja", "ワシ, わし, washi"), [("ワシ", ""), ("わし", "")])


if __name__ == "__main__":
    unittest.main()
