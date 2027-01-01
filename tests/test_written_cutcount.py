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
        oc = [(n, "", False, ["innocent"], n < 15, False, False, 0) for n in range(20)]
        kana = [(n, "", False, ["innocent"], False, False, False, 1) for n in range(4)]
        out = os.path.join(self.tmp, "count-ja.json")
        self.cc.ledger.considered = lambda code: set()
        self.common.dictionaries = lambda code: []
        for by, gaps in ((False, 9), (True, 24)):
            self.cc.write("ja", out, self.rows, {"無罪": oc, "むざい": kana, "まで": [(0, "", True, ["until"], False, False, False, 2)] * 5},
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

    def units(self, X, O=None, grammar=()):
        out, left, gone = self.cc.expression_heads(self.rows, X, O or {}, set(grammar))
        return {h["head"]: h["gaps"] for h in out}, left, gone

    def test_an_expression_is_a_head_by_the_words_own_rule(self):
        def x(n, english, met, name=False, at=(0, 1)):
            return [(k, "", False, english.split(), met, name, met, at) for k in range(n)]
        scattered = [(k, "", False, [w], False, False, False, (0, 1)) for k, w in enumerate("pear apple fig date plum".split())]
        got, _left, gone = self.units({"馬が合う": x(4, "along", False), "気にする": x(2, "mind", False), "手を貸す": x(4, "help", False) + x(30, "lend", True),
                                       "東京都": x(6, "tokyo", False, name=True), "について": x(6, "about", False), "上の": scattered}, grammar=["について"])
        self.assertEqual(got, {"馬が合う": 4})
        self.assertEqual(sum(gone.values()), 5)

    def test_its_gaps_leave_its_single_words(self):
        """合う in row 1 stands in the expression, in row 2 alone; where its own English was met nothing is taken"""
        X = {"馬が合う": [(k, "", False, ["along"], False, False, False, (0, 2)) for k in (1, 3, 4)]}
        O = {"合う": [(1, "合う", False, ["along"], False, False, False, 2), (2, "合う", False, ["fit"], False, False, False, 2),
                     (3, "合う", False, ["suit"], True, False, True, 2)], "馬": [(1, "馬", False, ["along"], False, False, False, 0)]}
        got, left, _gone = self.units(X, O)
        self.assertEqual(got, {"馬が合う": 3})
        self.assertEqual({w: [o[0] for o in oc] for w, oc in left.items()}, {"合う": [2, 3]})

    def test_an_expression_never_crosses_a_stop(self):
        toks = [("馬", "馬", False, False), ("が", "が", True, False), ("合う", "合う", False, False)]
        self.assertTrue(self.cc.joined("彼と馬が合う。", toks, (0, 1, 2)))
        self.assertFalse(self.cc.joined("いい馬が。合う?", toks, (0, 1, 2)))
        self.assertTrue(self.cc.joined("はい。馬が合う", [("はい", "はい", False, False)] + toks, (1, 2, 3)))

    def test_an_expression_is_more_than_its_lemmas(self):
        def s(head, text, *toks):
            return self.cc.stands(head, text, [t + (False,) for t in toks], tuple(range(len(toks))))
        self.assertTrue(s("気を失う", "気を失った", ("気", "気", False), ("を", "を", True), ("失う", "失っ", False)))
        self.assertFalse(s("しろぬの", "しないの", ("する", "し", False), ("ぬ", "ない", False), ("の", "の", True)))
        self.assertFalse(s("売り切れ", "売って切れた", ("売る", "売っ", False), ("切れる", "切れ", False)))
        self.assertFalse(s("はあり", "犬はあり", ("は", "は", True), ("ある", "あり", False)))
        self.assertFalse(s("いたか", "誰がいたか", ("いる", "い", False), ("か", "か", True)))
        self.assertTrue(s("たまには", "たまには", ("たまに", "たまに", False), ("は", "は", True)))
        self.assertFalse(s("では", "では", ("で", "で", True), ("は", "は", True)))
        self.assertFalse(s("気を失う", "気を。失った", ("気", "気", False), ("を", "を", True), ("失う", "失っ", False)))
        names = [("東京", "東京", False, True), ("大阪", "大阪", False, True)]
        self.assertFalse(self.cc.stands("東京大阪", "東京大阪", names, (0, 1)))

    def test_the_other_languages_keep_their_count(self):
        self.assertEqual(self.common.CUTTER, ("ja",))


if __name__ == "__main__":
    unittest.main()
