# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, the sound lane's turn 2: a spoken form's own sound in the Words line (lib/wordgen.py spoken_form_sound).

The spoken pass (lib/spoken.py) reads خوبه as خوب است, دستا as دست‌ها, اینو as این را, and the line used to leave the word
unread -- the videos' largest gap.  Its sound is now the formal word's and the piece's, as Tehran says it, said as a
guess.  These tests feed the function the spoken pass's own answer shape, so they need no dictionary of the spoken
pass; the base's sound comes from a stubbed word_sound."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402,F401  (puts lib/ on the path)
import wordgen                                                 # noqa: E402

SOUNDS = {"خوب": "xub", "این": "in", "دست": "dast", "کار": "kār", "بعضی": "ba'zi", "برای": "barāye",
          "می‌تواند": "mi-tavānad", "باشید": "bāšid", "تا": "tā"}
POS = {"خوب": {"adj"}, "این": {"pron"}, "دست": {"noun"}, "کار": {"noun"}, "تا": {"prep"}}


def rule(parts, role, text, as_):
    return {"hits": [{"spoken": {"kind": "rule", "as": as_, "parts": parts,
                                 "pieces": [{"text": text, "role": role}], "sound": ""}}]}


class SpokenForms(unittest.TestCase):
    def setUp(self):
        for name, fn in (("word_sound", lambda code, w: SOUNDS.get(w, "")),
                         ("_facts_of", lambda code, w: (frozenset(POS.get(w, ())), "", False))):
            p = mock.patch.object(wordgen, name, fn)
            p.start()
            self.addCleanup(p.stop)

    def say(self, word, w):
        return wordgen.spoken_form_sound("fa", word, w)[0]

    def test_the_copula(self):
        self.assertEqual(self.say("خوبه", rule(["خوب", "است"], "copula", "ه", "خوب است")), "xub-e")

    def test_the_object_marker(self):
        self.assertEqual(self.say("اینو", rule(["این", "را"], "object", "و", "این را")), "in-o")

    def test_the_plural(self):
        self.assertEqual(self.say("دستا", rule(["دست", "ها"], "plural", "ا", "دست‌ها")), "dast-ā")

    def test_a_table_row_plural_and_clitic(self):
        self.assertEqual(self.say("بعضیا", {"hits": [{"spoken": {"kind": "table", "as": "بعضی"}}]}), "ba'zi-yā")
        self.assertEqual(self.say("براتون", {"hits": [{"spoken": {"kind": "table", "as": "برایتان"}}]}), "barā-tun")

    def test_a_present_verb(self):
        self.assertEqual(self.say("می‌تونه", {"hits": []}), "mi-tune")
        self.assertEqual(self.say("باشین", {"hits": []}), "bāšin")

    def test_never_a_function_word_with_a_clitic(self):
        # تام is a name (tām), not تا "until" with -m
        self.assertEqual(self.say("تام", rule(["تا", "م"], "clitic", "م", "تا م")), "")

    def test_never_a_plural_written_whole(self):
        self.assertEqual(self.say("پدها", rule(["پد", "ها"], "plural", "ها", "پدها")), "")

    def test_off(self):
        self.addCleanup(setattr, wordgen, "RULE_TRANSLIT_SPOKEN_FORMS", wordgen.RULE_TRANSLIT_SPOKEN_FORMS)
        wordgen.RULE_TRANSLIT_SPOKEN_FORMS = False
        self.assertEqual(self.say("خوبه", rule(["خوب", "است"], "copula", "ه", "خوب است")), "")


if __name__ == "__main__":
    unittest.main()


class VarietyMarbutaH(unittest.TestCase):
    """A variety writes ة as ه: حاجه is ḥāga where the variety's own dictionary has حاجة, never ḥājj-hu."""

    def test_the_variety_spelling(self):
        import sqlite3
        import wordarabic
        import lookup
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE entry (headword TEXT, translit TEXT, pos TEXT)")
        con.execute("INSERT INTO entry VALUES ('حاجة', 'ḥāga', 'noun')")
        wordarabic._MARBUTA.clear()
        self.addCleanup(wordarabic._MARBUTA.clear)
        with mock.patch.object(lookup, "_conn", lambda code: con):
            self.assertEqual(wordarabic._marbuta_h("ar.egy", "حاجه", "ḥājj-hu", "egy")[0], "ḥāga")
            self.assertIsNone(wordarabic._marbuta_h("ar.egy", "بيته", "bayt-hu", "egy"))    # no بيتة: his house
            self.assertIsNone(wordarabic._marbuta_h("ar.egy", "حاجه", "ḥāga", "egy"))       # not read as -hu
