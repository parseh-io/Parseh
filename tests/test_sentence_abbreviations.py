"""THE SENTENCE CUT AFTER A TITLE (lib/draft.py sentences; lane units, a0.8.7, for this one fix).

en-tr group E (chunks 8, 13, 96): draft.sentences ends a sentence after «Mr.», the record's sentence is a stump
(«At the request of Mr.») and the translator invents a name for it (Bayan Erdoğan).  An abbreviation of a title before a
capitalised word does not end a sentence, in every language with one: Mr. Mrs. Ms. Dr. St. (en), Sig. Sig.ra Dott. (it),
Hr. Fr. Dr. (de), Mme Mlle (fr: M. already holds, one capital letter), Sr. Sra. Dr. (es), Sr. Sra. (ca).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import draft  # noqa: E402


class TitleAbbreviations(unittest.TestCase):

    def test_a_title_before_a_name_ends_no_sentence(self):
        for text, want in (
                ("At the request of Mr. Bryant, she came. Dr. Smith left.",
                 ["At the request of Mr. Bryant, she came.", "Dr. Smith left."]),
                ("Mrs. Dalloway said she would buy the flowers herself.",
                 ["Mrs. Dalloway said she would buy the flowers herself."]),
                ("Il Sig. Rossi venne. Poi partì.", ["Il Sig. Rossi venne.", "Poi partì."]),
                ("Hr. Müller kam. Dann ging er.", ["Hr. Müller kam.", "Dann ging er."]),
                ("El Sr. García vino. Se fue.", ["El Sr. García vino.", "Se fue."])):
            self.assertEqual(draft.sentences(text), want, text)

    def test_a_real_full_stop_still_ends_one(self):
        self.assertEqual(draft.sentences("She came. Bryant left."), ["She came.", "Bryant left."])


if __name__ == "__main__":
    unittest.main()
