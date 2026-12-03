#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/wordalign.py: which gloss words of a translation are which target word's
(the practice pack's word alignment; tests/test_wordalign.py is the readings')."""

import os
import random
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import wordalign  # noqa: E402

# a made-up pair of languages: each target word has one gloss word (sfiga two)
LEX = {"cane": ["dog"], "gatto": ["cat"], "casa": ["house"], "rosso": ["red"], "grande": ["big"],
       "vede": ["sees"], "ama": ["loves"], "mangia": ["eats"], "pane": ["bread"], "mela": ["apple"],
       "sfiga": ["bad", "luck"], "libro": ["book"], "nero": ["black"], "piccolo": ["small"]}
FUNC = [("il", "the"), ("un", "a")]


def corpus(n=600, seed=7):
    """`n` pairs of three content words, in one order on the target side and a
    shuffled one on the gloss side, each with a function word."""
    rnd = random.Random(seed)
    words = sorted(LEX)
    out = []
    for _ in range(n):
        fs, ts = [], []
        for w in rnd.sample(words, 3):
            f, t = rnd.choice(FUNC)
            fs += [f, w]
            ts.append([t] + LEX[w])
        rnd.shuffle(ts)
        out.append((fs, [x for grp in ts for x in grp]))
    return out


class Align(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = wordalign.Model()
        cls.m.fit(corpus())

    def links(self, fs, ts):
        return {(fs[i], ts[j]) for i, j in self.m.align(fs, ts)}

    def test_each_word_takes_its_own_gloss_in_any_order(self):
        got = self.links(["il", "cane", "vede", "un", "gatto"], ["a", "cat", "sees", "the", "dog"])
        for pair in (("cane", "dog"), ("gatto", "cat"), ("vede", "sees")):
            self.assertIn(pair, got)
        self.assertNotIn(("cane", "cat"), got)
        self.assertNotIn(("gatto", "dog"), got)

    def test_a_sense_of_two_words_keeps_both(self):
        got = self.links(["la", "sfiga", "ama", "il", "pane"], ["bread", "loves", "bad", "luck"])
        self.assertIn(("sfiga", "bad"), got)
        self.assertIn(("sfiga", "luck"), got)
        self.assertNotIn(("pane", "luck"), got)

    def test_a_word_never_seen_takes_part_in_nothing(self):
        self.assertEqual(self.m.align(["zzz", "cane"], ["dog", "qqq"]), {(1, 0)})

    def test_the_training_pairs_are_let_go(self):
        self.assertEqual(self.m.pairs, [])


class Final(unittest.TestCase):
    def test_an_unlinked_word_takes_its_likeliest_free_gloss_word(self):
        # fwd/bwd tables by hand: target 0 and 1 both like gloss 0 best; 1 is left with
        # gloss 1 by the final step, never with the gloss word 0 already has
        nf, nt = 2, 2
        fwd = {0 * nt + 0: 0.9, 1 * nt + 0: 0.5, 1 * nt + 1: 0.1, nf * nt + 1: 0.05}
        bwd = {0 * nf + 0: 0.9, 0 * nf + 1: 0.6, 1 * nf + 1: 0.3}
        got = wordalign.links([0, 1], [0, 1], fwd, bwd, nf, nt)
        self.assertEqual(got, {(0, 0), (1, 1)})


class Seed(unittest.TestCase):
    def test_the_dictionary_seed_tells_two_words_seen_only_together(self):
        # gufo and civetta are only ever seen side by side: nothing in the sentences tells
        # `owl` from `owlet`; the dictionary's sense of gufo does
        pairs = corpus(300) + [(["il", "gufo", "civetta"], ["owlet", "owl"])] * 2
        m = wordalign.Model()
        m.fit(pairs, seed={"gufo": {"owl"}})
        got = m.align(["il", "gufo", "civetta"], ["owlet", "owl"])
        self.assertIn((1, 1), got)
        self.assertNotIn((1, 0), got)


if __name__ == "__main__":
    unittest.main()
