# SPDX-License-Identifier: GPL-3.0-or-later
"""A LEVEL AND A TOPIC CHOSEN TOGETHER (a0.8.5, the seven points, point 5; TODOs/PROMPT-a0.8.5-seven-study-page.md).

The owner: "one must be able to select the intersection between levels and theme for studying, currently it seems like
theme and levels are independent things".  The store already crossed them in `next(filter)`; what was missing:

  - ONE choice per pair, kept in the pair's settings (`study_choice`, pair.json, which sync carries), that `next()`
    studies when the page names no filter of its own;
  - the counts of every crossing, topic by level (words, new, due), so nobody chooses an empty one blind
    (`wordstore.choices`);
  - the choice said with its count over the exercise (`filter` with `count`), "Every topic" and "Every level" too;
  - a crossing that runs out says so and offers the nearest widenings that hold something (`widen`), never leaving
    the choice by itself."""
import os
import sys
import unittest
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402
from test_wordstore import Base, T0                            # noqa: E402
import wordstore                                               # noqa: E402

W, S = F.W, F.S


def two_levels(path):
    """The Italian fixture, and animals and foods at level 2 (ranks past the first band), each with two sentences."""
    more = []
    for i, (key, en, topic) in enumerate((("orso", "bear", "noun.animal"), ("volpe", "fox", "noun.animal"),
                                          ("riso", "rice", "noun.food"))):
        more.append(W(key, 3000 + i, [(en, en, 2)], pos="noun", gloss=en, topics=[topic], level=2, sents=[
            S("Vedo un %s nel bosco oggi." % key, "I see a %s in the wood today." % en, key, en, en),
            S("Il %s è qui vicino adesso." % key, "The %s is near here now." % en, key, en, en)]))
    return F.italian(path, extra=more)


class Choice(Base):
    builder = staticmethod(two_levels)

    def setUp(self):
        super().setUp()
        wordstore.set_settings(*self.pair, {"direction": "production", "new_per_day": 50})

    def row(self, ch, topic):
        return next(r for r in ch["rows"] if r["topic"] == topic)

    def test_the_counts_of_every_crossing(self):
        ch = wordstore.choices(*self.pair, now=T0, min_words=1)
        self.assertIn(1, ch["levels"])
        self.assertIn(2, ch["levels"])
        every, animal = self.row(ch, ""), self.row(ch, "noun.animal")
        self.assertEqual(every["name"], "Every topic")
        # level 2 of the animals: orso and volpe, both new, none due
        self.assertEqual(animal["cells"]["2"], {"words": 2, "new": 2, "due": 0})
        self.assertEqual(self.row(ch, "noun.food")["cells"]["2"], {"words": 1, "new": 1, "due": 0})
        self.assertGreaterEqual(every["cells"]["2"]["words"], 3)          # the fixture's other rarer words too
        self.assertEqual(animal["all"]["words"], sum(c["words"] for c in animal["cells"].values()))
        # a word answered wrong is due again at once: due in its crossing, no longer new
        wordstore.answer(*self.pair, "orso", {"form": 1, "result": "wrong"}, T0)
        ch = wordstore.choices(*self.pair, now=T0 + timedelta(hours=2), min_words=1)
        self.assertEqual(self.row(ch, "noun.animal")["cells"]["2"], {"words": 2, "new": 1, "due": 1})
        self.assertEqual(self.row(ch, "noun.food")["cells"]["2"]["due"], 0)

    def test_the_choice_is_kept_in_the_pair_and_studied(self):
        got = wordstore.set_settings(*self.pair, {"study_choice": {"topic": "noun.animal", "levels": [2]}})
        self.assertEqual(got["study_choice"], {"topic": "noun.animal", "levels": [2], "only": False})
        with self.assertRaises(wordstore.WordsError):
            wordstore.set_settings(*self.pair, {"study_choice": {"topic": 3, "levels": ["x"]}})
        # next() with no filter of its own studies the choice: only the words in BOTH
        seen, skip = set(), []
        for _ in range(6):
            r = wordstore.next(*self.pair, {}, now=T0, skip=skip)
            if r["state"] != "ok":
                break
            seen.add(wordstore._base(r["unit"]))
            skip.append(r["unit"])
        self.assertEqual(seen, {"orso", "volpe"})
        # said as one choice with its count
        r = wordstore.next(*self.pair, {}, now=T0)
        self.assertEqual(r["filter"]["levels"], [2])
        self.assertEqual(r["filter"]["topic"], "noun.animal")
        self.assertEqual(r["filter"]["count"], {"words": 2, "new": 2, "due": 0})
        # a filter of the page's own (a set, Cram…, a link) still wins for its session
        r = wordstore.next(*self.pair, {"topic": "noun.food", "levels": [2]}, now=T0)
        self.assertEqual(wordstore._base(r["unit"]), "riso")

    def test_every_topic_every_level_is_said_too(self):
        r = wordstore.next(*self.pair, {}, now=T0)
        self.assertEqual(r["state"], "ok")
        self.assertIsNone(r["filter"].get("topic"))
        self.assertEqual(r["filter"].get("levels") or [], [])
        self.assertGreater(r["filter"]["count"]["words"], 3)

    def test_a_crossing_that_runs_out_offers_the_nearest_widening(self):
        wordstore.set_settings(*self.pair, {"study_choice": {"topic": "noun.food", "levels": [2]}})
        wordstore.answer(*self.pair, "riso", {"form": 1, "result": "right"}, T0)
        r = wordstore.next(*self.pair, {}, now=T0 + timedelta(minutes=1))
        self.assertEqual(r["state"], "done")
        self.assertEqual(r["filter"]["topic"], "noun.food")          # the choice is kept, never left silently
        wid = r.get("widen") or []
        self.assertTrue(wid)
        self.assertLessEqual(len(wid), 2)
        # the topic at every level first (food has new words at level 1); each says what it holds
        self.assertEqual((wid[0]["topic"], wid[0]["levels"]), ("noun.food", []))
        self.assertGreater(wid[0]["count"]["new"] + wid[0]["count"]["due"], 0)


if __name__ == "__main__":
    unittest.main()
