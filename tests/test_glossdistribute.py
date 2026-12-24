#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The translation distributed over the chunks (a0.8.7, lane A): lib/glossdistribute.py.

    python3 -m unittest discover -s tests -p test_glossdistribute.py

No model runs: the translator's falls and the sentence model's links are given as numbers (glossscore.falls and
glosstranslate.links mocked), so a test sees the search alone.

  * every translation word goes to one chunk or to nobody; a weak word between two of a chunk's words is the chunk's;
  * a chunk no word speaks for is "unexpressed", and its neighbours keep their words;
  * the order may cross, and a crossing costs what the pair's number says;
  * a vote adds and never takes a share away (no veto): a word no dictionary explains stays;
  * both translators: the agreed share, else the stronger; neither says it: unexpressed;
  * no translator that scores here: None, and the switch is off.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "lib"))
import glossdistribute as G                                     # noqa: E402
import glossscore                                               # noqa: E402
import glosstranslate                                           # noqa: E402

SENT = "Era una dichiarazione che arrivava in ritardo perché l’argomento era stato abbandonato."
CHUNKS = [[0, 21], [22, 34], [35, 45], [46, len(SENT)]]
# NLLB's own translation of it, and its falls as the translator gave them (it-en reference item 0, rounded)
T1 = "It was a late statement because the subject had been abandoned."
F1 = [[2.9, -0.4, -0.5, -0.4], [0.6, -0.1, -0.1, -0.1], [1.7, 0.0, 0.2, 0.0], [0.9, 0.2, 6.5, -0.1],
      [7.6, 0.0, 0.6, 0.3], [0.5, 0.3, 1.2, 7.4], [0.0, 0.3, 0.6, 2.7], [0.8, 0.1, 0.2, 6.6], [0.1, 0.0, 0.0, 2.0],
      [0.1, 0.0, 0.0, 1.6], [0.0, -0.2, 0.0, 5.2]]
T2 = "It was a declaration that arrived late because the topic had been abandoned."
F2 = [[5.2, 0.0, 0.0, 0.1], [0.7, 0.0, 0.0, 0.0], [2.9, 0.0, 0.0, 0.0], [9.0, 0.4, 0.4, -0.1], [0.5, 5.0, 0.3, 0.1],
      [3.5, 7.0, 0.6, -0.2], [0.0, 0.1, 10.9, 0.0], [0.5, 0.3, 3.1, 7.3], [0.1, 0.1, 0.1, 4.2], [0.1, 0.3, 0.2, 8.5],
      [0.0, 0.0, 0.0, 2.4], [0.0, 0.1, 0.0, 1.0], [0.0, 0.1, 0.1, 6.3]]


# the mechanism's tests read their own numbers, not the measured ones (those move with each measure)
FIXED = {"fall_scale": 3.0, "w_link": 0.6, "w_agree": 0.3, "switch": 0.35, "cross": 0.6, "switch_none": 0.3,
         "unexpressed": 0.35}


def _falls(tables):
    def f(code, gloss, sentence, chunks, translation, tspans=None, provider=None, filler=None, cancel=None):
        return tables.get(translation)
    return f


class Mocked(unittest.TestCase):
    def setUp(self):
        self.p = [mock.patch.object(glossscore, "falls", _falls({T1: F1, T2: F2})),
                  mock.patch.object(glosstranslate, "links", lambda code, gloss, pairs: None)]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()


class Division(Mocked):
    def test_every_word_once(self):
        d = G.divide("it", "en", SENT, CHUNKS, T1, "nllb", over=FIXED)
        seen = [k for ch in d["chunks"] for k in [w["k"] for w in ch["per_word"]]]
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(len(d["labels"]), len(glosstranslate.words(T1)))

    def test_shares_as_they_stand(self):
        d = G.divide("it", "en", SENT, CHUNKS, T2, "quickmt", over=FIXED)
        texts = [c["text"] for c in d["chunks"]]
        self.assertEqual(texts, ["It was a declaration", "that arrived", "late",
                                 "because the topic had been abandoned"])
        a, b = d["chunks"][3]["stretches"][0]
        self.assertEqual(T2[a:b], "because the topic had been abandoned")

    def test_unexpressed_chunk(self):
        """NLLB folds «che arrivava» into «late»: the chunk is not said, and «late» stays «in ritardo»'s."""
        d = G.divide("it", "en", SENT, CHUNKS, T1, "nllb", over=FIXED)
        self.assertTrue(d["chunks"][1]["unexpressed"])
        self.assertEqual(d["chunks"][2]["text"], "late")
        self.assertIn("statement", d["chunks"][0]["texts"])

    def test_weak_word_inside_stays(self):
        """«had been» fall little for anyone (the translator predicts them once «subject» is said): inside the
        fourth chunk's words they are its own."""
        d = G.divide("it", "en", SENT, CHUNKS, T1, "nllb", over=FIXED)
        self.assertEqual(d["chunks"][3]["texts"][-3:], ["had", "been", "abandoned"])


class ByWord(unittest.TestCase):
    def test_source_word_answered_by_its_link(self):
        """Per source word of the chunk, the share words the sentence model links it to (the span lane reads each
        unit's relations from these); a word with no link inside the share says so."""
        def links(code, gloss, pairs):
            src = [pairs[0]["a"][a:b] for [[a, b]] in pairs[0]["a_spans"]]
            tw = [pairs[0]["b"][a:b] for [[a, b]] in pairs[0]["b_spans"]]
            return [[(src.index("dichiarazione"), tw.index("declaration"), 0.9)]]
        with mock.patch.object(glossscore, "falls", _falls({T2: F2})), \
                mock.patch.object(glosstranslate, "links", links):
            d = G.divide("it", "en", SENT, CHUNKS, T2, "quickmt", over=FIXED)
        bw = {x["text"]: x for x in d["chunks"][0]["by_word"]}
        self.assertEqual([d["translation"][d["tspans"][k][0]:d["tspans"][k][1]] for k in bw["dichiarazione"]["words"]],
                         ["declaration"])
        self.assertTrue(bw["Era"]["unexpressed"])
        self.assertIsNotNone(d["chunks"][0]["per_word"][0]["fall"])


class Search(unittest.TestCase):
    def ev(self, rows):
        return {"model": rows, "all": rows}

    def test_crossing_costs_the_pairs_number(self):
        rows = [[0.0, 1.0], [1.0, 0.0]]         # the second chunk's word first
        cheap = dict(G.DEFAULT, cross=0.0, switch=0.1)
        dear = dict(G.DEFAULT, cross=5.0, switch=0.1, switch_none=0.1)
        self.assertEqual(G.decode(self.ev(rows), cheap), [1, 0])
        self.assertNotEqual(G.decode(self.ev(rows), dear), [1, 0])

    def test_two_stretches(self):
        rows = [[1.0, 0.0], [0.0, 1.0], [1.0, 0.0]]
        p = dict(G.DEFAULT, cross=0.0, switch=0.1)
        self.assertEqual(G.decode(self.ev(rows), p), [0, 1, 0])
        sh = G.shares([0, 1, 0], self.ev(rows), p)
        self.assertEqual(sh[0]["stretches"], [[0, 0], [2, 2]])

    def test_nobody(self):
        rows = [[1.0, -0.5], [-0.5, -0.5], [-0.5, 1.0]]
        p = dict(G.DEFAULT, nobody=0.0, switch=1.0, switch_none=0.1)
        self.assertEqual(G.decode(self.ev(rows), p), [0, None, 1])

    def test_vote_never_vetoes(self):
        """A vote adds only: a negative vote (a dictionary that cannot explain the word) changes nothing."""
        p = G.DEFAULT
        base = G.evidence(2, 2, [[3.0, 0.0], [0.0, 3.0]], None, None, None, p)
        voted = G.evidence(2, 2, [[3.0, 0.0], [0.0, 3.0]], None, None, [[-9.0, 0.0], [0.0, -9.0]], p)
        self.assertEqual(base, voted)
        more = G.evidence(2, 2, [[3.0, 0.0], [0.0, 3.0]], None, None, [[0.0, 2.0], [0.0, 0.0]], p)
        self.assertGreater(more["all"][0][1], base["all"][0][1])


class Both(Mocked):
    def test_proposals(self):
        got = G.distribute("it", "en", SENT, CHUNKS, {"nllb": T1, "quickmt": T2}, over=FIXED)
        pr = got["proposals"]
        self.assertEqual(len(pr), 4)
        self.assertEqual(pr[1]["provider"], "quickmt")          # NLLB does not say it; quickmt does
        self.assertEqual(pr[1]["text"], "that arrived")
        self.assertTrue(pr[2]["agreed"])                        # «late» in both
        self.assertEqual(set(got["per"]), {"nllb", "quickmt"})

    def test_doubt_record(self):
        got = G.distribute("it", "en", SENT, CHUNKS, {"nllb": T1, "quickmt": T2}, over=FIXED)
        d = got["proposals"][2]["doubt"]                        # «late», said by both
        self.assertEqual(d["translators"], "agree")
        self.assertEqual(d["stretches"], 1)
        self.assertGreater(d["margin"], 0)                      # the nearest other division scores lower
        self.assertIn("falls", d["sources"])
        self.assertEqual(got["proposals"][1]["doubt"]["translators"], "only one says it")

    def test_neither_says_it(self):
        with mock.patch.object(glossscore, "falls", _falls({T1: F1})):
            got = G.distribute("it", "en", SENT, CHUNKS, {"nllb": T1}, over=FIXED)
        self.assertTrue(got["proposals"][1]["unexpressed"])
        self.assertIsNone(got["proposals"][1]["provider"])
        self.assertEqual(got["proposals"][1]["doubt"]["translators"], "neither says it")


class Nothing(unittest.TestCase):
    def test_no_scorer(self):
        with mock.patch.object(glossscore, "falls", lambda *a, **k: None):
            self.assertIsNone(G.divide("it", "en", SENT, CHUNKS, T1, "nllb", over=FIXED))
            self.assertIsNone(G.distribute("it", "en", SENT, CHUNKS, {"nllb": T1}))

    def test_switch_off(self):
        self.assertFalse(G.DISTRIBUTE)

    def test_crossing_is_the_pairs_data(self):
        """The crossing cost comes from the pair's counted moves: a pair whose moves go back often pays less."""
        self.assertLess(G.params("tr", "en")["cross"], G.params("it", "en")["cross"])
        self.assertEqual(G.params("xx", "en")["cross"], G.DEFAULT["cross"])
        ev = {"model": [[1.0, 0.0], [0.0, 1.0], [1.0, 0.0]]}
        self.assertEqual(G.crossing([ev]), (1, 1))


if __name__ == "__main__":
    unittest.main()
