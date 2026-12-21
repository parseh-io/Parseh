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


if __name__ == "__main__":
    unittest.main()
