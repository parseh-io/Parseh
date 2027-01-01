# SPDX-License-Identifier: GPL-3.0-or-later
"""The gap count by the line's cutter (tools/written/cutcount.py), its rules on made-up data: which heads the
list keeps, when a word in kana is counted with its kanji word, and that only the languages named in common.CUTTER are
counted so.  No dictionary, no collection and no cutter of this computer is read."""
import json
import os
import shutil
import sys
import tempfile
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
        self.tmp = tempfile.mkdtemp(prefix="written-cutcount-")
        self.rows = [("tatoeba:pair:%d" % n, "文" * (40 - n), "sentence %d" % n) for n in range(40)]

    def tearDown(self):
        for m in ("common", "ledger", "clean", "record", "cutcount", "gapsteps", "keys"):
            sys.modules.pop(m, None)
        sys.modules.update(self.was)
        sys.path.remove(TOOLS)
        shutil.rmtree(self.tmp)

    def heads(self, O, twins=None, grammar=(), considered=()):
        return {h["head"]: h for h in self.cc.heads(self.rows, O, twins or {}, set(grammar), set(considered))[0]}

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

    def test_what_the_entries_explain_is_a_gap_of_the_dictionarys_own_count(self):
        """無罪's entry explains 15 of its 20: the list goes by the 5 left, the file coverage.py reads by all 20"""
        oc = [(n, "", False, ["innocent"], n < 15, False, False) for n in range(20)]
        kana = [(n, "", False, ["innocent"], False, False, False) for n in range(4)]
        out = os.path.join(self.tmp, "count-ja.json")
        self.cc.ledger.considered = lambda code: set()
        self.common.dictionaries = lambda code: []
        for by, gaps in ((False, 9), (True, 24)):
            self.cc.write("ja", out, self.rows, {"無罪": oc, "むざい": kana, "まで": [(0, "", True, ["until"], False, False, False)] * 5},
                          {"むざい": ["無罪"]}, by)
            with open(out, encoding="utf-8") as f:
                r = json.load(f)
            with open(out.replace(".json", ".stats.json"), encoding="utf-8") as f:
                st = json.load(f)
            self.assertEqual([(h["head"], h["gaps"]) for h in r["heads"]], [("無罪", gaps)])
            self.assertEqual((r["by_dictionary"], r["closed_noise"]), (by, ["まで"]))
            self.assertEqual(st["gap_by_head"], {"無罪": gaps, "まで": 5})
            self.assertEqual(st["english_by_head"]["無罪"], {"innocent": gaps})
            self.assertEqual(st["occ_by_head"], {"無罪": 24, "まで": 5})

    def test_the_other_languages_keep_their_count(self):
        self.assertEqual(self.common.CUTTER, ("ja",))


if __name__ == "__main__":
    unittest.main()
