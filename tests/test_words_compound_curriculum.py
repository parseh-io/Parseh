# SPDX-License-Identifier: GPL-3.0-or-later
"""D7 (a0.8.4, TODOs/PROMPT-a0.8.4-words-alignment-and-compounds.md): a compound of the learner's level comes once in
every COMPOUND_EVERY (10) new words.  The curriculum brought in the word that made the most sentences readable; a
compound made none (its pieces were listed instead), so the owner's first compound verb came at new word 188.  Since
a0.8.5 the next word is drawn (own books first C), and the compound that comes is drawn the same way among the level's.

    python3 -m unittest tests.test_words_compound_curriculum
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_wordpack import Tree                    # noqa: E402
import wordpack                                   # noqa: E402
import wordstore                                  # noqa: E402


class CompoundEveryTen(Tree):
    def pack(self):
        """30 level-1 words, the three rarest compounds (one a separable verb: a key of one word in `compound`), and
        a level-2 compound."""
        c = wordpack.create(wordpack.path_for("fa", "en"))
        words = [("w%02d" % i, i, 1, 0) for i in range(1, 25)] + \
                [("کار کردن", 25, 1, 1), ("نگاه کردن", 26, 1, 1), ("anrufen", 27, 1, 0)] + \
                [("w%02d" % i, i, 1, 0) for i in range(28, 31)] + [("پیدا کردن", 31, 2, 1)]
        c.executemany("INSERT INTO word (key, head, pos, rank, level, multi, gloss, nsent) VALUES (?, ?, '', ?, ?, ?, "
                      "'', 1)", [(k, k, r, lv, m) for k, r, lv, m in words])
        c.execute("INSERT INTO sent (id, key, trans, source, src, dst, form, at, len, hit, level, words, whole, ref, "
                  "origin, others, help) VALUES (1, 'w01', '', 1, 'ruf an', 'x', 'ruf', 0, 3, '', 1, 2, 1, '', '{}', "
                  "'[]', '')")
        c.execute("INSERT INTO compound (sent, key, nth, at, len) VALUES (1, 'anrufen', 0, 0, 3)")
        c.commit()
        info = wordstore._Pack(c)
        cands = [(lv, r, k) for k, r, lv, _m in sorted(words, key=lambda w: (w[2], w[1]))]
        return c, info, cands

    @staticmethod
    def scheds(keys):
        """Schedules of `keys` introduced in that order, a minute apart."""
        return {k: {"head": k, "introduced": "2026-12-13T09:%02d:00+00:00" % i, "state": {"state": "learning"}}
                for i, k in enumerate(keys)}

    def test_the_constant(self):
        self.assertEqual(wordstore.COMPOUND_EVERY, 10)

    def drawn(self, info, c, cands, scheds, n=200):
        """What the next new word is over n seeds (a0.8.5: the word is drawn, own books first C2)."""
        import random
        return {wordstore._new_word(info, c, cands, scheds, random.Random("s%d" % i)) for i in range(n)}

    def test_a_compound_once_in_every_ten_new_words(self):
        c, info, cands = self.pack()
        self.addCleanup(c.close)
        lvl1_compounds = {"کار کردن", "نگاه کردن", "anrufen"}
        # nine new words since the last compound: a compound of the level comes now, drawn among them
        nine = ["w%02d" % i for i in range(1, 10)]
        got = self.drawn(info, c, [x for x in cands if x[2] not in nine], self.scheds(nine))
        self.assertEqual(got, lvl1_compounds)
        # three since one: any word of the level, drawn
        three = ["کار کردن", "w01", "w02", "w03"]
        got = self.drawn(info, c, [x for x in cands if x[2] not in three], self.scheds(three))
        self.assertGreater(len(got - lvl1_compounds), 5)
        # nine since کار کردن: the next compound, a separable verb counted by the pack's compound table
        seq = ["کار کردن", "نگاه کردن"] + ["w%02d" % i for i in range(1, 10)]
        self.assertEqual(self.drawn(info, c, [x for x in cands if x[2] not in seq], self.scheds(seq)), {"anrufen"})
        # a compound of another level never jumps the queue
        lvl1 = [k for _lv, _r, k in cands if _lv == 1 and k not in lvl1_compounds][:9]
        seq = ["کار کردن", "نگاه کردن", "anrufen"] + lvl1
        left = [x for x in cands if x[2] not in seq]
        self.assertNotIn("پیدا کردن", self.drawn(info, c, left, self.scheds(seq)))

    def test_without_schedules_a_word_of_the_lowest_level(self):
        c, info, cands = self.pack()
        self.addCleanup(c.close)
        got = self.drawn(info, c, cands, None, n=500)
        self.assertNotIn("پیدا کردن", got)
        self.assertGreater(len(got), 10)
