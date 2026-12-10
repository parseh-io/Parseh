#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A MATCH IN WORDS (a0.8.1, lane F, workstream 11): about four words met already, of one topic, matched with their
pictograms where every one has one, else with their meanings, drawn with the studio's matching engine.

    python3 -m unittest tests.test_wordmatch"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_wordstore as TW                                     # noqa: E402
import words_f_fixture as FF                                    # noqa: E402
import wordgen                                                  # noqa: E402
import wordpack                                                 # noqa: E402
import wordstore                                                # noqa: E402

W = FF.word_of
FOOD = {W(i) for i in list(range(1, 9)) + list(range(13, 21)) + list(range(25, 31))}
VIDEO = {W(i) for i in list(range(1, 5)) + list(range(13, 25)) + list(range(25, 33))}
REVIEW = {"state": {"state": "review", "interval": 30}}


class Match(TW.Base):
    pair = ("es", "en")
    builder = staticmethod(FF.spanish)

    def setUp(self):
        super().setUp()
        self.c = wordpack.open("es", "en")
        self.addCleanup(self.c.close)

    def draws(self, key, met, n=150, sched=REVIEW, **cfg):
        cf = dict({"lang": "es", "gloss": "en", "pictured": None, "met": sorted(met)}, **cfg)
        return [wordgen.make(self.c, key, sched, cf, (), "s%d" % i) for i in range(n)]

    def matches(self, *a, **k):
        return [ex for ex in self.draws(*a, **k) if ex and ex["form"] == 10]

    def test_a_match_with_pictures_of_one_topic(self):
        got = self.matches(W(1), {W(i) for i in range(1, 9)})
        self.assertTrue(got, "a match is drawn among the exercises")
        self.assertLess(len(got), 75, "now and then, not instead of the word's own exercises")
        for ex in got:
            rows = ex["match"]["rows"]
            self.assertEqual(len(rows), 4)
            self.assertEqual([r["key"] for r in rows if r["card"]], [W(1)])
            self.assertTrue({r["key"] for r in rows} <= FOOD)
            self.assertTrue(ex["match"]["pictures"])
            self.assertTrue(ex["markdown"].startswith(":::exercise match-translations"))
            self.assertEqual(len(re.findall(r"!\[picture \d\]\(images/arasaac-\d+\.png\)", ex["markdown"])), 4)
            # a0.8.3, fixes.md 8: no topic is named over a match (RULE_MATCH_NO_TOPIC; a0.8.2 named “food”)
            self.assertNotIn("“food”", ex["markdown"], "the match names no topic")
            self.assertEqual(ex["label"], "Match the pictures")
            # every pictogram shown is credited, as form 8 credits its four
            self.assertRegex(ex["footnotes"], r"\[\^p\]: Pictograms \d+, \d+, \d+, \d+\. Pictograms author: Sergio Palao")
            self.assertEqual(ex["origin"]["licence"], "CC BY-NC-SA 4.0")

    def test_without_pictograms_the_meanings(self):
        got = self.matches(W(13), {W(i) for i in range(13, 21)})
        self.assertTrue(got)
        for ex in got:
            self.assertNotIn("![", ex["markdown"])
            self.assertFalse(ex["match"]["pictures"])
            self.assertEqual(ex["label"], "Match the meanings")
            for r in ex["match"]["rows"]:
                self.assertIn("[%s]{tl} => %s" % (r["head"], r["meaning"]), ex["markdown"])

    def test_unticked_never_drawn(self):
        met = {W(i) for i in range(1, 9)}
        got = self.matches(W(1), met, types_off=["match_pictures"])
        self.assertTrue(got and all(not ex["match"]["pictures"] for ex in got), "pictures off: the meanings")
        self.assertEqual(self.matches(W(1), met, types_off=["match", "match_pictures"]), [])
        # nor in recall, nor for a word never answered, nor where the store does not say which words were met
        self.assertEqual(self.matches(W(1), met, practice="recall"), [])
        self.assertEqual(self.matches(W(1), met, sched=None), [])
        kept = dict(REVIEW, form1={"on": True, "at": "2026-01-01T00:00:00+00:00"})
        self.assertEqual(self.matches(W(1), met, sched=kept), [], "a word kept on form 1 stays on the bank")
        cf = {"lang": "es", "gloss": "en", "pictured": None}
        self.assertFalse([1 for i in range(150) if (wordgen.make(self.c, W(1), REVIEW, cf, (), "s%d" % i) or {})
                          .get("form") == 10])

    def test_only_words_met(self):
        self.assertEqual(self.matches(W(1), {W(1), W(2)}), [], "fewer than three met: no match")
        met = {W(1), W(2), W(3), W(9)}
        for ex in self.matches(W(1), met):
            self.assertTrue({r["key"] for r in ex["match"]["rows"]} <= met)

    def test_the_filters_topic_first_and_others_only_when_too_few(self):
        met = {W(i) for i in range(13, 25)}
        for ex in self.matches(W(13), met, topic="video:v1"):
            self.assertTrue({r["key"] for r in ex["match"]["rows"]} <= VIDEO)
            self.assertNotIn("“Mi vídeo”", ex["markdown"])                # a0.8.3, fixes.md 8: no topic named
        # no topic with three met words of its own: others are added, and no topic is named
        got = self.matches(W(1), {W(1), W(9), W(10), W(11)})
        self.assertTrue(got)
        for ex in got:
            self.assertNotIn("topic", ex["markdown"])

    def test_the_last_ladder_type_stays_whatever_the_match(self):
        off = [t for t in wordgen.TYPE_IDS if t not in ("match", "match_pictures")]
        with self.assertRaises(wordstore.WordsError):
            wordstore.set_settings("es", "en", {"types_off": off})


if __name__ == "__main__":
    unittest.main()
