# SPDX-License-Identifier: GPL-3.0-or-later
"""The gap count by the line's cutter (tools/written/cutcount.py), its rules on made-up data: what is a gap's English,
which heads the list keeps, when a word in kana is counted with its kanji word, and that only the languages named in
common.CUTTER are counted so.  No dictionary, no collection and no cutter of this computer is read."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools", "written")


def occ(n, english, met, surface="", closed=False, name=False):
    return [(k, surface, closed, english.split(), met, name) for k in range(n)]


class CutCount(unittest.TestCase):
    def setUp(self):
        self.was = {m: sys.modules.pop(m) for m in list(sys.modules) if m in ("common", "ledger", "clean", "record", "cutcount", "gapsteps", "keys")}
        sys.path.insert(0, TOOLS)
        import common
        import cutcount
        self.common, self.cc = common, cutcount
        self.rows = [("tatoeba:pair:%d" % n, "文" * (40 - n), "sentence %d" % n) for n in range(40)]

    def tearDown(self):
        for m in ("common", "ledger", "clean", "record", "cutcount", "gapsteps", "keys"):
            sys.modules.pop(m, None)
        sys.modules.update(self.was)
        sys.path.remove(TOOLS)

    def heads(self, O, twins=None, grammar=(), considered=()):
        return {h["head"]: h for h in self.cc.heads(self.rows, O, twins or {}, set(grammar), set(considered))[0]}

    def test_an_inflected_english_word_is_its_headword(self):
        sys.modules["gapsteps"].EN.update({"lives": {"live": 3, "life": 1}, "lived": {"live": 2}, "bought": {"buy": 1}, "cities": {"city": 1}})
        for a, b in (("lives", "live"), ("lived", "live"), ("bought", "buy"), ("cities", "city"), ("quietly", "quiet"), ("easily", "easy")):
            self.assertTrue(self.cc.ekeys(a) & self.cc.ekeys(b), (a, b))
        self.assertFalse(self.cc.ekeys("bought") & self.cc.ekeys("sell"))

    def test_only_a_word_the_dictionary_leaves_short_is_listed(self):
        got = self.heads({"住む": occ(30, "live", True) + occ(2, "island", False),     # covered: 2 gaps
                          "言う": occ(30, "say", True) + occ(4, "mean", False),         # covered: a gap share under 0.15
                          "無罪": occ(20, "innocent", False) + occ(5, "guilt", True)})
        self.assertEqual(list(got), ["無罪"])
        self.assertEqual((got["無罪"]["gaps"], got["無罪"]["occ"]), (20, 25))

    def test_names_particles_and_the_grammar_tables_words_are_out(self):
        got = self.heads({"サミ": occ(20, "sami", False, name=True), "だっ": occ(20, "only", False, closed=True),
                          "まで": occ(20, "until", False), "がち": occ(20, "apt", False)}, grammar=["まで"])
        self.assertEqual(list(got), ["がち"])

    def test_kana_joins_its_kanji_word_only_by_the_same_english(self):
        O = {"くださる": occ(20, "please", False), "下さる": occ(10, "please", False),
             "になう": occ(20, "became", False), "担う": occ(10, "shoulder", False)}
        twins = {"くださる": ["下さる"], "になう": ["担う"]}
        got = self.heads(O, twins)
        self.assertEqual(got["下さる"]["gaps"], 30)
        self.assertNotIn("くださる", got)
        self.assertEqual((got["になう"]["gaps"], got["担う"]["gaps"]), (20, 10))      # the spelling alone joins nothing

    def test_a_word_asked_under_one_spelling_is_not_asked_under_the_other(self):
        got = self.heads({"くださる": occ(20, "please", False), "下さる": occ(10, "please", False)}, {"くださる": ["下さる"]},
                         considered=["くださる"])
        self.assertEqual(list(got), ["くださる"])                 # the frontier leaves out what the ledger holds

    def test_the_writer_sees_the_commonest_missing_meanings_first(self):
        O = {"すく": [(n, "すい", False, ["hungry"], False, False) for n in range(10)]
             + [(n, "すい", False, ["empty"], False, False) for n in range(10, 14)]
             + [(39, "すい", False, ["table"], False, False)]}            # the shortest sentence, a chance translation
        ex = self.heads(O)["すく"]["examples"]
        self.assertEqual([x["id"] for x in ex[:2]], ["tatoeba:pair:9", "tatoeba:pair:13"])

    def test_words_met_as_often_stand_in_one_order_every_run(self):
        oc = [(0, "", False, [w], False, False) for w in "pear apple fig date plum".split()]
        self.assertEqual(self.cc.top_english(oc), ["apple", "date", "fig"])

    def test_the_other_languages_keep_their_count(self):
        self.assertEqual(self.common.CUTTER, ("ja",))


if __name__ == "__main__":
    unittest.main()
