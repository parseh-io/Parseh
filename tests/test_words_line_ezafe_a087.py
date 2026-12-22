# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, the sound lane's turn 2: the Persian ezafe of the Words line, mended where the yardstick's reader counted it
wrong (TODOs/a0.8.7-yardstick, 600 chunks), each change kept only where an A/B reader on a fixed sample of the fa-en
pack's sentences judged the new line better.

- lib/wordezafe.py dictionary_guard: the parse's ezafe never on a verb nor before one (an infinitive is a noun), never
  before را / که, never after a spoken clitic pronoun, never twice on ه‌ی;
- lib/wordezafe.py adjective_ezafe: with no parse, a noun before a word the dictionary knows only as an adjective,
  never before a copula or a light verb;
- lib/wordgen.py: the glide over an old form (پای pāy -> pā-ye before a word), the light guard only before a light
  verb (zir-e lab goft), the closed list's new prepositions (سراغ, هنگام ...).
The dictionary is made by lookup.create and INSERTs; no real data, no network."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402,F401  (puts lib/ on the path)
import lookup                                                  # noqa: E402
import wordgen                                                 # noqa: E402
import wordezafe                                               # noqa: E402

# (headword, translit, pos, sense, ipa, [(form, note, roman)])
FA = [
    ("کتاب", "ketāb", "noun", "book", "", []),
    ("بزرگ", "bozorg", "adj", "big", "", []),
    ("هوا", "havā", "noun", "air", "", []),
    ("سرد", "sard", "adj", "cold", "", []),
    ("پسر", "pesar", "noun", "boy", "", []),
    ("کوچک", "kučak", "adj", "small", "", []),
    ("خندیدن", "xandidan", "verb", "to laugh", "", [("خندید", "past third-person singular", "xandid")]),
    ("بودن", "budan", "verb", "to be", "", [("است", "present third-person singular", "ast")]),
    ("را", "rā", "particle", "(object)", "", []),
    ("خریدن", "xaridan", "verb", "to buy", "", [("خریدم", "past first-person singular", "xaridam")]),
    ("فهمیدن", "fahmidan", "verb", "to understand", "", [("فهمیدم", "past first-person singular", "fahmidam")]),
    ("روز", "ruz", "noun", "day", "", []),
    ("پا", "pā", "noun", "foot", "", [("پای", "alternative form", "pāy")]),
    ("او", "u", "pron", "he, she", "", []),
    ("صدا", "sedā", "noun", "sound", "", []),
    ("زیر", "zir", "prep", "under", "", []),
    ("لب", "lab", "noun", "lip", "", []),
    ("گفتن", "goftan", "verb", "to say", "", [("گفت", "past third-person singular", "goft")]),
    ("سراغ", "sorāq", "noun", "search", "", []),
    ("من", "man", "pron", "I", "", []),
    ("آمدن", "āmadan", "verb", "to come", "", [("آمد", "past third-person singular", "āmad")]),
]


def dictionary(path, entries):
    c = lookup.create(path)
    for i, (head, tr, pos, sense, ipa, forms) in enumerate(entries, 1):
        c.execute("INSERT INTO entry (id, headword, translit, pos, sense, ipa) VALUES (?,?,?,?,?,?)",
                  (i, head, tr, pos, sense, ipa))
        c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (head, i, "", ""))
        for form, note, roman in forms:
            c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (form, i, note, roman))
    c.commit()
    c.close()


class Dict(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ezafe-a087-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(lookup._CONNS.__dict__.clear)
        lookup._CONNS.__dict__.clear()
        self.addCleanup(wordgen._FACTS.clear)
        wordgen._FACTS.clear()
        dictionary(lookup.path_for("fa"), FA)

    def line(self, s):
        return wordgen.sentence_reading("fa", s).get("translit")

    def ends(self, s, words):
        """The end offsets of `words` in `s` (each the first time it stands there)."""
        return [s.index(w) + len(w) for w in words]


class DictionaryGuard(Dict):
    def test_never_on_a_verb_nor_before_one(self):
        s = "من فهمیدم روز"
        self.assertEqual(wordezafe.dictionary_guard("fa", s, self.ends(s, ["من", "فهمیدم"])), [])

    def test_an_infinitive_is_a_noun(self):
        s = "پسر خندیدن کتاب"
        e = self.ends(s, ["خندیدن"])
        self.assertEqual(wordezafe.dictionary_guard("fa", s, e), e)

    def test_never_before_the_object_marker(self):
        s = "کتاب را خریدم"
        self.assertEqual(wordezafe.dictionary_guard("fa", s, self.ends(s, ["کتاب"])), [])

    def test_a_noun_before_an_adjective_stays(self):
        s = "کتاب بزرگ"
        e = self.ends(s, ["کتاب"])
        self.assertEqual(wordezafe.dictionary_guard("fa", s, e), e)

    def test_off(self):
        self.addCleanup(setattr, wordezafe, "RULE_DICTIONARY_GUARDS", wordezafe.RULE_DICTIONARY_GUARDS)
        wordezafe.RULE_DICTIONARY_GUARDS = False
        s = "من فهمیدم روز"
        e = self.ends(s, ["فهمیدم"])
        self.assertEqual(wordezafe.dictionary_guard("fa", s, e), e)


class AdjectiveEzafe(Dict):
    def test_a_noun_and_its_adjective(self):
        self.assertEqual(self.line("کتاب بزرگ را خریدم"), "ketāb-e bozorg rā xaridam")

    def test_a_predicate_takes_none(self):
        self.assertEqual(self.line("هوا سرد است"), "havā sard ast")

    def test_before_another_verb_it_stays(self):
        self.assertEqual(self.line("پسر کوچک خندید"), "pesar-e kučak xandid")

    def test_off(self):
        self.addCleanup(setattr, wordgen, "RULE_TRANSLIT_EZAFE_ADJ", wordgen.RULE_TRANSLIT_EZAFE_ADJ)
        wordgen.RULE_TRANSLIT_EZAFE_ADJ = False
        self.assertEqual(self.line("کتاب بزرگ را خریدم"), "ketāb bozorg rā xaridam")

    def test_a_pack_keeps_its_table(self):
        # a pack's sentence comes with its own table (an empty set where the parse found none): no rule is added
        out = wordgen.sentence_reading("fa", "کتاب بزرگ را خریدم", ezafe=set())
        self.assertEqual(out.get("translit"), "ketāb bozorg rā xaridam")


class GlideOverAnOldForm(Dict):
    def test_pay_before_a_word(self):
        self.assertTrue(self.line("صدای پای او").startswith("sedā-ye pā-ye u"))

    def test_off(self):
        self.addCleanup(setattr, wordgen, "RULE_GLIDE_OVER_OLD_FORM", wordgen.RULE_GLIDE_OVER_OLD_FORM)
        wordgen.RULE_GLIDE_OVER_OLD_FORM = False
        self.assertIn("pāy u", self.line("صدای پای او"))


class Prepositions(Dict):
    def test_under_the_lip_said(self):
        self.assertEqual(self.line("زیر لب گفت"), "zir-e lab goft")

    def test_the_light_guard_off_again(self):
        self.addCleanup(setattr, wordgen, "RULE_LIGHT_GUARD_LIGHT_ONLY", wordgen.RULE_LIGHT_GUARD_LIGHT_ONLY)
        wordgen.RULE_LIGHT_GUARD_LIGHT_ONLY = False
        self.assertEqual(self.line("زیر لب گفت"), "zir lab goft")

    def test_a_new_preposition_of_the_list(self):
        self.assertEqual(self.line("سراغ من آمد"), "sorāq-e man āmad")


if __name__ == "__main__":
    unittest.main()
