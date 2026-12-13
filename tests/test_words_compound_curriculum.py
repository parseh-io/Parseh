# SPDX-License-Identifier: GPL-3.0-or-later
"""D7 (a0.8.4, TODOs/PROMPT-a0.8.4-words-alignment-and-compounds.md): a compound of the learner's level comes once in
every COMPOUND_EVERY (10) new words.  The curriculum brings in the word that makes the most sentences readable; a
compound used to make none (its pieces were listed instead), so the owner's first compound verb came at new word 188.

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

    def test_a_compound_once_in_every_ten_new_words(self):
        c, info, cands = self.pack()
        self.addCleanup(c.close)
        # nine new words since the last compound: the commonest compound of the level comes now
        nine = ["w%02d" % i for i in range(1, 10)]
        self.assertEqual(wordstore._curriculum(info, c, [x for x in cands if x[2] not in nine], set(nine),
                                               self.scheds(nine)), "کار کردن")
        # three since one: the curriculum's word as before (the commonest, every sentence a tie here)
        three = ["کار کردن", "w01", "w02", "w03"]
        self.assertEqual(wordstore._curriculum(info, c, [x for x in cands if x[2] not in three], set(three),
                                               self.scheds(three)), "w04")
        # nine since کار کردن: the next compound, a separable verb counted by the pack's compound table
        seq = ["کار کردن", "نگاه کردن"] + ["w%02d" % i for i in range(1, 10)]
        self.assertEqual(wordstore._curriculum(info, c, [x for x in cands if x[2] not in seq], set(seq),
                                               self.scheds(seq)), "anrufen")
        # a compound of another level never jumps the queue
        lvl1 = [k for _lv, _r, k in cands if _lv == 1 and k not in ("کار کردن", "نگاه کردن", "anrufen")][:9]
        seq = ["کار کردن", "نگاه کردن", "anrufen"] + lvl1
        left = [x for x in cands if x[2] not in seq]
        self.assertNotEqual(wordstore._curriculum(info, c, left, set(seq), self.scheds(seq)), "پیدا کردن")

    def test_without_schedules_as_before(self):
        c, info, cands = self.pack()
        self.addCleanup(c.close)
        self.assertEqual(wordstore._curriculum(info, c, cands, set()), "w01")
