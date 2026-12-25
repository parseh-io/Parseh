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
import os
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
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


# THE CHOICE BETWEEN TRANSLATORS (propose), on recorded divisions, no model: the fresh es-en 150 sentence 17 as
# distribute() divided it (fresh150/full-es-en.jsonl): labels and strengths as recorded.  Chunk by chunk the stronger
# share mixes the two partitions at a boundary where they disagree: «has» and «a» fall between (an ORPHAN: both
# translations hold them, no line shows them).
ES = "––El caso es que Rosa tiene ya novio."
ES_CHUNKS = [[0, 12], [13, 27], [28, 37]]
ES_DIV = {"nllb": ("The thing is, Rosa already has a boyfriend.", [0, 0, 0, 1, 2, 2, 2, 2], [0.7197, 0.9826, 0.6258]),
          "quickmt": ('"The case is that Rosa has a boyfriend.', [0, 0, 0, 1, 1, 1, 1, 2], [0.8512, 0.9578, 0.876])}


def recorded(div):
    """{provider: (translation, labels, strengths)} -> distribute()'s per-translator divisions, as recorded."""
    per = {}
    for pid, row in div.items():
        t, labels, strengths = row[:3]
        hidden = set(row[3]) if len(row) > 3 else set()     # shares judged unexpressed though words are labelled
        tsp = [[m.start(), m.end()] for m in re.finditer(r"[^\W_]+(?:['’][^\W_]+)?", t)]
        chunks = []
        for c, st in enumerate(strengths):
            ws = [k for k, l in enumerate(labels) if l == c]
            runs = []
            for k in ws:
                if runs and k == runs[-1][1] + 1:
                    runs[-1][1] = k
                else:
                    runs.append([k, k])
            stretches = [[tsp[a][0], tsp[b][1]] for a, b in runs]
            chunks.append({"stretches": stretches, "texts": [t[tsp[k][0]:tsp[k][1]] for k in ws],
                           "text": " ".join(t[a:b] for a, b in stretches), "strength": st,
                           "unexpressed": not ws or c in hidden,
                           "features": {"agreed": 0.0}, "per_word": [{"k": k, "s": 1.0} for k in ws],
                           "doubt": {"margin": 0.5, "sources": {}}})
        per[pid] = {"provider": pid, "translation": t, "tspans": tsp, "labels": labels, "chunks": chunks}
    return per


def shown(props):
    return sorted(w.casefold() for p in props for w in re.findall(r"[^\W_]+", p["text"]))


# The ar-en development sentence 111 as divide() labels it (recomputed from the cached evidence, edge/ar111.json):
# nllb labels «has not spoken» to chunk 29 and judges that share unexpressed.
AR111 = {
    'nllb': ('A shy neighbor, covering the council and stumbling in his walk, and getting restless in his movement, and encountering the first seat he finds himself in, and sitting and having wrapped his head in shyness, and being ashamed of his side, and offering him coffee and his hand trembles, and his nerves tremble, he may manage that and pretend that he has no desire, and has no need of it, he may light his fuse and carry his shame to carry it all the time, it does not burn so much every time, he may run away from all this and he speaks to his congregation to forget himself and his shame, but quickly the idea comes back to him in the return of the flight, and so on until he leaves the time of departure, as he enters, and the happy enemies tell him that God has not spoken, and that he has not left him and that he is ashamed.',
               [0, 0, 0, 1, 1, 1, 1, 1, 2, 2, 2, 3, 3, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6, 6, 6, 7, 7, 7, 7, 7, 7, 7, 7, 8, 8, 8, 8, 8, 8, 9, 9, 10, 10, 10, 10, 11, 11, 11, 11, 11, 11, 12, 12, 12, 12, 12, 13, 13, 13, 13, 13, 13, 14, 14, 14, 14, 14, 15, 15, 15, 15, 16, 16, 16, 16, 16, 16, 17, 17, 17, 17, 17, 17, 18, 18, 19, 19, 19, 20, 20, 20, 20, 20, 20, 20, 21, 21, 21, 22, 22, 22, 22, 22, 22, 23, 23, 23, 23, 23, 23, 23, 23, 24, 24, 24, 24, 24, 24, 25, 25, 26, 26, 26, 26, 26, 26, 26, 26, 27, 27, 27, 28, 28, 28, 28, 28, 28, 28, 28, 29, 29, 29, 30, 30, 30, 30, 30, 30, 30, 31, 31, 31, 31, 31],
               [0.7009, 0.6684, 0.6209, 0.5577, 0.6789, 0.6416, 0.6949, 0.4685, 0.6525, 0.472, 0.5467, 0.6202, 0.6102, 0.4763, 0.4759, 0.5464, 0.4995, 0.7131, 0.5767, 0.6568, 0.6952, 0.5955, 0.6417, 0.6489, 0.41, 0.6218, 0.5032, 0.5109, 0.5144, 0.3115, 0.3764, 0.3819],
               [29]),
    'quickmt': ('A shy neighborhood, the council, he stumbles in his walk, he is troubled in his movement, he encounters the first seat in which he throws himself in, and he sits with the modesty wrapped his head, and the shyness turned his side, and offers him coffee, and his hand shakes, and his nerves trembles, and he may turn this around and pretends that he has no desire in it, and he has no need for it, and may ignite his scroll, and his shame carries him to flick it all the time, and it does not burn that much all the time. He may run away from all this and talk to his sitter to forget himself and his shame, but soon the idea returns to him and he flees again and so on until it is time to leave, so he goes out as he entered, and breathes a sigh of relief, shielding God that he did not break a shock, and did not realize him then as anguish and worry.',
               [0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 4, 4, 4, 5, 5, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6, 6, 6, 6, 6, 7, 7, 7, 7, 7, 7, 7, 8, 8, 8, 8, 8, 9, 9, 10, 10, 10, 10, 11, 11, 11, 11, 11, 11, 11, 11, 12, 12, 12, 12, 12, 12, 12, 13, 13, 13, 13, 13, 13, 13, 14, 14, 14, 14, 14, 15, 15, 15, 15, 15, 16, 16, 16, 16, 16, 17, 17, 17, 17, 17, 17, 17, 17, 18, 18, 19, 19, 19, 19, 20, 20, 20, 20, 20, 20, 21, 21, 21, 22, 22, 22, 22, 22, 22, 23, 23, 23, 23, 23, 23, 23, 24, 24, 24, 24, 25, 25, 25, 26, 26, 26, 26, 26, 26, 26, 26, 27, 27, 27, 27, 27, 28, 28, 28, 28, 28, 28, 28, 28, 29, 29, 29, 29, 29, 29, 29, 30, 30, 30, 30, 30, 31, 31, 31, 31, 31],
               [0.7166, 0.6644, 0.6509, 0.6015, 0.7584, 0.6566, 0.5795, 0.4858, 0.5946, 0.4676, 0.4646, 0.536, 0.5883, 0.5277, 0.4819, 0.481, 0.4589, 0.4578, 0.3429, 0.4812, 0.608, 0.5404, 0.6141, 0.6346, 0.391, 0.4012, 0.5619, 0.5789, 0.6374, 0.4464, 0.4738, 0.5008],
               []),
}


class Choice(unittest.TestCase):
    def test_today_chunk_by_chunk(self):
        """Switches off: the stronger share per chunk, as before (the recorded proposal)."""
        pr = G.propose("en", recorded(ES_DIV))
        self.assertEqual([(p["provider"], p["text"]) for p in pr],
                         [("quickmt", "The case is"), ("nllb", "Rosa"), ("quickmt", "boyfriend")])

    def test_orphan_in_the_doubt_record(self):
        """Whatever the arm, a word both translations hold that no line shows is named in the doubt record."""
        pr = G.propose("en", recorded(ES_DIV))
        self.assertEqual(sorted(pr[1]["doubt"]["orphan"]), ["a", "has"])
        self.assertEqual(pr[0]["doubt"]["orphan"], [])
        self.assertEqual(pr[1]["doubt"]["doubled"], [])

    def test_stretch_between_agreeing_seams(self):
        """seam_choice: the two partitions agree after chunk 0 and not after chunk 1, so chunks 1-2 are one stretch
        and ONE translator speaks in it (the larger summed strength): nothing lost, nothing twice."""
        pr = G.propose("en", recorded(ES_DIV), dict(G.DEFAULT, seam_choice=1))
        self.assertEqual(pr[1]["provider"], pr[2]["provider"])
        self.assertEqual([p["text"] for p in pr[1:]], ["that Rosa has a", "boyfriend"])
        self.assertEqual(shown(pr).count("has"), 1)
        self.assertEqual(pr[1]["doubt"]["orphan"], [])
        self.assertEqual(pr[1]["doubt"]["stretch"], [1, 2])

    def test_give_back(self):
        """give_back: an orphan goes back once to a chunk its translator gave it, on its own side of the line."""
        pr = G.propose("en", recorded(ES_DIV), dict(G.DEFAULT, give_back=1))
        self.assertEqual(shown(pr).count("has"), 1)
        self.assertEqual(shown(pr).count("a"), 1)
        self.assertEqual(sum(len(p["doubt"].get("given_back", [])) for p in pr), 2)

    def test_no_seam_no_change(self):
        """One translator only, or partitions that agree everywhere: the arms change nothing."""
        one = recorded({"nllb": ES_DIV["nllb"]})
        for arm in ({"seam_choice": 1}, {"give_back": 1}):
            self.assertEqual([p["text"] for p in G.propose("en", one, dict(G.DEFAULT, **arm))],
                             ["The thing is", "Rosa", "already has a boyfriend"])

    def test_hidden_share_is_recorded(self):
        """Words labelled to a chunk whose share is then judged unexpressed vanish from no record: each such word no
        line shows is under the chunk's "orphan" (both translations hold it) or "hidden" (only its translator does)."""
        pr = G.propose("en", recorded(AR111))
        d = pr[29]["doubt"]
        self.assertIn("spoken", d["hidden"])
        listed = set(d["orphan"]) | set(d["hidden"])
        shown_words = shown(pr)
        for w in ("has", "not", "spoken"):
            nl = AR111["nllb"][0].casefold().split().count(w)
            self.assertTrue(w in listed or shown_words.count(w) >= nl, w)
        self.assertEqual(pr[0]["doubt"]["hidden"], [])

    def test_arms_off(self):
        self.assertEqual((G.DEFAULT["seam_choice"], G.DEFAULT["give_back"]), (0, 0))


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


class Similar(unittest.TestCase):
    """SIMILAR_CHOICE: under JOINT, where a chunk's two shares differ, the sentence model's similarity of the chunk to
    each share as a whole; the other share is taken where it is nearer by more than the margin (data)."""
    SH = {"nllb": {"text": "Dünya", "stretches": [[0, 5]], "strength": 0.83, "unexpressed": False},
          "quickmt": {"text": "Dünya Tarihi", "stretches": [[0, 12]], "strength": 0.71, "unexpressed": False}}
    PROP = {"provider": "nllb", "text": "Dünya", "stretches": [[0, 5]], "strength": 0.83, "unexpressed": False,
            "agreed": False, "doubt": {}}

    def sim(self, table):
        return lambda code, gloss, pairs: [table.get(b) for _a, b in pairs]

    def test_margin_is_data(self):
        self.assertEqual(G.SIMILAR_MARGIN, 0.02)
        with mock.patch.dict(os.environ, {"PARSEH_SIMILAR_MARGIN": "0.05"}):
            self.assertEqual(G.similar_margin(), 0.05)
        self.assertEqual(G.similar_margin(), 0.02)

    def test_nearer_by_more_than_the_margin(self):
        got = G.nearer("en", "tr", "History of the World!", self.SH, "nllb",
                       sim=self.sim({"Dünya": 0.61, "Dünya Tarihi": 0.74}))
        self.assertEqual(got, {"model": "LaBSE", "sim": {"nllb": 0.61, "quickmt": 0.74}, "strength_pick": "nllb",
                               "took": "quickmt", "margin": 0.02})

    def test_within_the_margin_the_strength_stays(self):
        got = G.nearer("en", "tr", "History of the World!", self.SH, "nllb",
                       sim=self.sim({"Dünya": 0.70, "Dünya Tarihi": 0.715}))
        self.assertEqual(got["took"], "nllb")

    def test_same_shares_or_no_model_say_nothing(self):
        same = {p: dict(s, text="Dünya Tarihi") for p, s in self.SH.items()}
        self.assertIsNone(G.nearer("en", "tr", "x", same, "nllb", sim=self.sim({"Dünya Tarihi": 0.7})))
        self.assertIsNone(G.nearer("en", "tr", "x", self.SH, "nllb", sim=lambda c, g, p: None))
        one = dict(self.SH, quickmt=dict(self.SH["quickmt"], unexpressed=True))
        self.assertIsNone(G.nearer("en", "tr", "x", one, "nllb", sim=self.sim({"Dünya": 0.1, "Dünya Tarihi": 0.9})))

    def chunk(self, on, table):
        import glossing
        words = [{"span": [0, 7], "text": "History", "unit": {"span": [0, 7]}}]
        joint = {"proposals": [dict(self.PROP)], "per": {p: {"chunks": [s]} for p, s in self.SH.items()},
                 "translations": {}}
        with mock.patch.object(glossing, "SIMILAR_CHOICE", on), mock.patch.object(glossing, "JUDGE", False), \
                mock.patch.object(glossing, "CHOOSER", False), \
                mock.patch.object(glosstranslate, "similar", self.sim(table)), \
                mock.patch.dict(os.environ, {"PARSEH_SIMILAR_CHOICE": ""}):
            return glossing._joint_chunk("en", "tr", "History of the World!", 0, 0, 21, words, [0], joint,
                                         None, None, "composed", "composed")

    def test_the_chunk_takes_the_nearer_share_and_says_so(self):
        line, frm, doubt = self.chunk(True, {"Dünya": 0.61, "Dünya Tarihi": 0.74})
        self.assertEqual((line, frm), ("Dünya Tarihi", "span"))
        self.assertEqual(doubt["similar"]["took"], "quickmt")
        self.assertEqual(doubt["share"]["provider"], "quickmt")
        import glossing
        st = glossing.doubt_stored(dict(doubt, joint="whole"), [0])
        self.assertEqual(st["share"]["similar"], {"sim": {"nllb": 0.61, "quickmt": 0.74}, "strength_pick": "nllb",
                                                  "took": "quickmt", "margin": 0.02})

    def test_off_nothing_changes(self):
        line, _frm, doubt = self.chunk(False, {"Dünya": 0.61, "Dünya Tarihi": 0.74})
        self.assertEqual(line, "Dünya")
        self.assertNotIn("similar", doubt)
