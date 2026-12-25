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
        # these are the line WITH NO PARSE (the dictionary's rules): the installed analyzer is pinned off, so a switch
        # turned off holds whatever this computer has (core's full set-up, 12-25: the parse wrote ketāb-e bozorg)
        q = mock.patch("analyzer.available", return_value=False)
        q.start()
        self.addCleanup(q.stop)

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

    def test_a_pack_keeps_its_table_where_an_analyzer_parses(self):
        # a computer whose parse puts the ezafe on کتاب: the pack's empty table still holds (glosssound
        # RULE_PACK_EZAFE_KEPT); with no table given the parse's is said
        import glosssound                                          # noqa: E402
        s = "کتاب بزرگ را خریدم"
        with mock.patch.object(glosssound, "_installed", lambda code, level: True), \
                mock.patch.object(wordezafe, "parsed_links", lambda code, text: {4: "ADJ:amod"}), \
                mock.patch.object(wordgen, "line_parse", lambda code, text: None):
            self.assertEqual(wordgen.sentence_reading("fa", s, ezafe=set()).get("translit"), "ketāb bozorg rā xaridam")
            self.addCleanup(setattr, wordgen, "RULE_TRANSLIT_EZAFE_ADJ", wordgen.RULE_TRANSLIT_EZAFE_ADJ)
            wordgen.RULE_TRANSLIT_EZAFE_ADJ = False
            self.assertEqual(wordgen.sentence_reading("fa", s).get("translit"), "ketāb-e bozorg rā xaridam")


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


# turn 3: the parse's ezafe once the text gives its vowels (titles, determiners, the bare parse, the chunk's end)
def _parse(rows):
    import analyzer_udpipe                                         # noqa: E402
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    from test_wordezafe import conllu                              # noqa: E402
    c, text = conllu(rows)
    return analyzer_udpipe.from_conllu(c, "fa", text, True)


class TitlesAndDeterminers(unittest.TestCase):
    def test_a_title_before_a_name(self):
        res = _parse([("پروفسور", "NOUN", 0, "root"), ("فلیتویک", "PROPN", 1, "nmod:poss")])
        self.assertEqual(wordezafe.ezafe_ends(res), [])

    def test_a_determiner(self):
        res = _parse([("همون", "NOUN", 0, "root"), ("پول", "NOUN", 1, "nmod:poss")])
        self.assertEqual(wordezafe.ezafe_ends(res), [])

    def test_an_ordinary_noun_keeps_it_and_says_what_it_links(self):
        res = _parse([("کتاب", "NOUN", 0, "root"), ("بزرگ", "ADJ", 1, "amod")])
        self.assertEqual(wordezafe.ezafe_ends(res), [4])
        self.assertEqual(wordezafe.ezafe_links(res), {4: "ADJ:amod"})

    def test_off(self):
        self.addCleanup(setattr, wordezafe, "RULE_TITLES_AND_DETERMINERS", wordezafe.RULE_TITLES_AND_DETERMINERS)
        wordezafe.RULE_TITLES_AND_DETERMINERS = False
        res = _parse([("همون", "NOUN", 0, "root"), ("پول", "NOUN", 1, "nmod:poss")])
        self.assertEqual(wordezafe.ezafe_ends(res), [4])


class ParseBare(unittest.TestCase):
    def test_the_marks_are_off_for_the_parse_and_the_ends_put_back(self):
        seen = []
        parsed = _parse([("کتاب", "NOUN", 0, "root"), ("بزرگ", "ADJ", 1, "amod")])    # before the fake stands in

        class Fake:
            @staticmethod
            def available(code, syntax=False):
                return True

            @staticmethod
            def analyze(code, text, syntax=False):
                seen.append(text)
                return parsed

        with mock.patch.dict(sys.modules, {"analyzer": Fake}), mock.patch.object(wordezafe, "dictionary_guard",
                                                                                lambda c, t, e: e):
            got = wordezafe.parsed_links("fa", "کِتاب بزرگ")
        self.assertEqual(seen, ["کتاب بزرگ"])
        self.assertEqual(got, {5: "ADJ:amod"})                     # after کِتاب, its kasra on the ک counted


class ChunkEndAndMarks(unittest.TestCase):
    def guard(self, text, ends, links=None, stops=()):
        import glosssound                                          # noqa: E402
        return sorted(glosssound._guard_parse_ezafe(text, set(ends), links or {}, stops))

    def test_not_on_a_chunk_s_last_word(self):
        text = "سلام دوستان"                                         # salām | dustān: two chunks
        self.assertEqual(self.guard(text, [4], {4: "NOUN:nmod:poss"}, [4]), [])
        self.assertEqual(self.guard(text, [4], {4: "NOUN:nmod:poss"}), [4])

    def test_an_adjective_in_the_next_chunk_keeps_it(self):
        self.assertEqual(self.guard("کتاب بزرگ", [4], {4: "ADJ:amod"}, [4]), [4])

    def test_a_word_that_writes_its_vowels_and_no_kasra(self):
        self.assertEqual(self.guard("زِندِگی مرگ", [7], {7: "NOUN:nmod"}), [])
        self.assertEqual(self.guard("رُتبِه خوبی", [6], {6: "ADJ:amod"}), [6])   # ه: its kasra is not written

    def test_off(self):
        import glosssound                                          # noqa: E402
        for r in ("RULE_PARSE_EZAFE_CHUNK_END", "RULE_PARSE_EZAFE_MARKED"):
            self.addCleanup(setattr, glosssound, r, getattr(glosssound, r))
            setattr(glosssound, r, False)
        self.assertEqual(self.guard("زِندِگی مرگ", [7], {7: "NOUN:nmod"}, [7]), [7])


if __name__ == "__main__":
    unittest.main()
