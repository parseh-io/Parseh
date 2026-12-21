# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.5, the seven points 4 (TODOs/PROMPT-a0.8.5-seven-line-ezafe-pos.md, B): a noun and a verb are studied apart.

wordsense.units never puts meanings of two parts of speech in one unit: en-it's *fish* (pesce, the noun; pescare, the
verb), which the "family" rule joined as two forms of one gloss word, are two units; two meanings of one part of speech
stay together as before; a meaning only the sentences name still goes with the nearest; Persian and Turkish alike (the
rule reads the dictionary's label, whatever the language)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402,F401  (puts lib/ on the path)
import wordsense as ws                                         # noqa: E402


def M(trans, entry, line, pos, keys=(), text=""):
    m = ws.Meaning(trans, entry, line, keys, text or trans, word=trans)
    if hasattr(m, "pos"):
        m.pos = pos
    return m


class Apart(unittest.TestCase):
    def test_a_noun_and_a_verb_of_one_family_are_two_units(self):
        got = ws.units([M("pesce", 1, 0, "noun"), M("pescare", 2, 0, "verb")])
        self.assertEqual(got, {"pesce": "pesce", "pescare": "pescare"})
        got = ws.units([M("negozio", 1, 0, "noun"), M("negozi", 2, 0, "verb")])      # shop: a family of one ending
        self.assertNotEqual(got["negozi"], got["negozio"])

    def test_one_part_of_speech_stays_together(self):
        got = ws.units([M("oppression", 1, 0, "noun"), M("oppressing", 2, 0, "noun")])
        self.assertEqual(got["oppressing"], "oppression")

    def test_a_meaning_of_the_sentences_goes_with_the_nearest_it_may(self):
        # "pescato" (the sentences') is near both: it joins the first, the verb keeps its own unit
        got = ws.units([M("pesce", 1, 0, "noun"), M("pescare", 2, 0, "verb"), M("pescato", None, None, "")])
        self.assertEqual(got["pescato"], "pesce")
        self.assertEqual(got["pescare"], "pescare")

    def test_persian_and_turkish(self):
        # کار the noun (work) and the verb's (to sow, کاشتن's کار): two; Turkish yabancı's adjective and noun
        got = ws.units([M("work", 1, 0, "noun", keys={"work"}), M("worker", 2, 0, "adj", keys={"work"})])
        self.assertNotEqual(got["worker"], got["work"])
        got = ws.units([M("foreign", 1, 0, "adj"), M("foreigner", 2, 0, "noun")])
        self.assertNotEqual(got["foreigner"], got["foreign"])

    def test_the_label_s_spelling_is_one_part_of_speech(self):
        got = ws.units([M("run", 1, 0, "verb", keys={"run"}), M("running", 1, 1, "Verb", keys={"run"})])
        self.assertEqual(got["running"], "run")


class CardSays(unittest.TestCase):
    """C: the card and the word's page say the part of speech where a word is studied as two (wordgen.unit_pos)."""

    def pack(self, rows):
        import sqlite3
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE trans (key TEXT, trans TEXT, shown TEXT, n INTEGER, dict_sense INTEGER, split INTEGER)")
        c.execute("CREATE TABLE meaning (key TEXT, trans TEXT, entry INTEGER, line INTEGER, via TEXT, unit TEXT, kind TEXT)")
        c.execute("CREATE TABLE dentry (key TEXT, entry INTEGER, nth INTEGER, head TEXT, sound TEXT, pos TEXT, parts TEXT,"
                  " lines TEXT, said TEXT, words TEXT)")
        for key, trans, entry, pos, split in rows:
            c.execute("INSERT INTO trans VALUES (?,?,?,1,-1,?)", (key, trans, trans, split))
            c.execute("INSERT INTO meaning VALUES (?,?,?,-1,'','','')", (key, trans, entry))
            c.execute("INSERT INTO dentry VALUES (?,?,0,?,'',?,'','[]','','[]')", (key, entry, key, pos))
        return c

    def test_a_noun_and_a_verb_say_which(self):
        import wordgen
        c = self.pack([("fish", "pesce", 1, "noun", 1), ("fish", "pescare", 2, "verb", 1)])
        self.assertEqual(wordgen.unit_pos(c, "fish|pesce"), "noun")
        self.assertEqual(wordgen.unit_pos(c, "fish|pescare"), "verb")

    def test_one_part_of_speech_says_nothing(self):
        import wordgen
        c = self.pack([("banca", "bank", 1, "noun", 1), ("banca", "bench", 2, "noun", 1)])
        self.assertEqual(wordgen.unit_pos(c, "banca|bank"), "")
        self.assertEqual(wordgen.unit_pos(None, "banca|bank"), "")


if __name__ == "__main__":
    unittest.main()
