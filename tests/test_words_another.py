# SPDX-License-Identifier: GPL-3.0-or-later
"""ANOTHER SENTENCE FOR THE SAME WORD (a0.8.5, the seven points, point 7; TODOs/PROMPT-a0.8.5-seven-study-page.md).

The owner: on a card whose sentence's translation is held back until the answer, "Another sentence" draws another
sentence of the SAME unit, by the generator's own draw (wordgen._pick_sentence along wordgen.sentence_order: his own
sentences and books first, random, never one already shown on this card), and the exercise is made again on it.
After the answer every sentence drawn is shown; the schedule gets ONE answer for the unit, and every sentence drawn
counts as shown (the history row's `also`, read by sentence_order's RECENT and by "never twice running").

  - make() says how many other sentences the card could still draw (`sentences_left`);
  - wordstore.another(code, gloss, unit, shown, form, direction): the exercise made again on another sentence, never
    one in `shown` nor a blocked one; {"state": "none"} when the unit has no other;
  - answer() keeps `also`, and the next card of the word draws those sentences last."""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402
from test_wordstore import Base, T0                            # noqa: E402
import wordgen                                                 # noqa: E402
import wordstore                                               # noqa: E402

W, S = F.W, F.S


def many(path):
    """The Italian fixture, and orso (bear) with four sentences, volpe (fox) with one."""
    sents = [S("Vedo un orso nel bosco oggi.", "I see a bear in the wood today.", "orso", "bear", "bear"),
             S("L'orso dorme nella sua tana.", "The bear sleeps in its den.", "orso", "bear", "bear"),
             S("Un orso bruno attraversa la strada.", "A brown bear crosses the road.", "orso", "bear", "bear"),
             S("Il piccolo orso cerca il miele.", "The little bear looks for honey.", "orso", "bear", "bear")]
    return F.italian(path, extra=[
        W("orso", 3000, [("bear", "bear", 4)], pos="noun", gloss="bear", topics=["noun.animal"], level=2,
          sents=sents),
        W("volpe", 3001, [("fox", "fox", 1)], pos="noun", gloss="fox", topics=["noun.animal"], level=2, sents=[
            S("La volpe corre nel campo.", "The fox runs in the field.", "volpe", "fox", "fox")])])


class Another(Base):
    builder = staticmethod(many)

    def setUp(self):
        super().setUp()
        wordstore.set_settings(*self.pair, {"direction": "comprehension", "new_per_day": 50})

    def draw(self, unit, shown, form=5):
        return wordstore.another(*self.pair, unit, shown, form, "comprehension", now=T0)

    def test_every_sentence_once_then_none(self):
        r = self.draw("orso", [])
        self.assertEqual(r["state"], "ok")
        ex = r["exercise"]
        self.assertEqual(ex["form"], 5, "a meaning chosen in a sentence, as the card was")
        self.assertEqual(ex["sentences_left"], 3, "three more sentences the card can draw")
        shown = [ex["sentence"]]
        for left in (2, 1, 0):
            r = self.draw("orso", shown)
            self.assertEqual(r["state"], "ok")
            ex = r["exercise"]
            self.assertNotIn(ex["sentence"], shown, "never a sentence already shown on this card")
            self.assertEqual(ex["form"], 5)
            self.assertEqual(ex["sentences_left"], left)
            self.assertEqual(r["post"]["ref"], ex["sentence"], "the answer is given on the sentence in front")
            shown.append(ex["sentence"])
        self.assertEqual(len(set(shown)), 4)
        self.assertEqual(self.draw("orso", shown)["state"], "none", "no other sentence: said, not drawn")

    def test_one_sentence_has_none_left(self):
        r = self.draw("volpe", [])
        self.assertEqual(r["exercise"]["sentences_left"], 0)
        self.assertEqual(self.draw("volpe", [r["exercise"]["sentence"]])["state"], "none")

    def test_the_card_of_a_session_says_its_count(self):
        seen = {}
        skip = []
        for _ in range(12):
            r = wordstore.next(*self.pair, {"topic": "noun.animal", "levels": [2]}, now=T0, skip=skip)
            if r["state"] != "ok":
                break
            seen[wordstore._base(r["unit"])] = r["exercise"].get("sentences_left")
            skip.append(r["unit"])
        self.assertEqual(seen, {"orso": 3, "volpe": 0})

    def test_a_blocked_sentence_is_never_drawn(self):
        first = self.draw("orso", [])["exercise"]["sentence"]
        refs = {first}
        r = self.draw("orso", [first])
        wordstore.block(*self.pair, r["exercise"]["sentence"], now=T0)
        bad = r["exercise"]["sentence"]
        for _ in range(3):
            r = self.draw("orso", sorted(refs))
            if r["state"] != "ok":
                break
            self.assertNotEqual(r["exercise"]["sentence"], bad)
            refs.add(r["exercise"]["sentence"])
        self.assertEqual(len(refs), 3, "the four less the blocked one")

    def test_the_same_state_draws_the_same_sentence(self):
        a = self.draw("orso", ["x"])["exercise"]["sentence"]
        b = self.draw("orso", ["x"])["exercise"]["sentence"]
        self.assertEqual(a, b, "the exercise's seeded draw: the same on every device")

    def test_one_answer_every_sentence_counted(self):
        e1 = self.draw("orso", [])["exercise"]
        e2 = self.draw("orso", [e1["sentence"]])["exercise"]
        wordstore.answer(*self.pair, "orso", {"form": 5, "result": "right", "ref": e2["sentence"],
                                              "trans": "bear", "also": [e1["sentence"]]}, T0)
        h = wordstore._schedules(wordstore.pair_dir(*self.pair))["orso"]["history"]
        self.assertEqual(len(h), 1, "one answer for the unit")
        self.assertEqual(h[0]["ref"], e2["sentence"])
        self.assertEqual(h[0]["also"], [e1["sentence"]], "the earlier sentence kept as shown")
        with self.assertRaises(wordstore.WordsError):
            wordstore.answer(*self.pair, "orso", {"form": 5, "result": "right", "also": "x"}, T0)

    def test_sentences_shown_as_also_come_last(self):
        cands = [{"ref": r, "source": 1, "origin": "{}", "others": "[]", "words": 6} for r in "abcd"]
        hist = [{"ref": "a", "also": ["b", "c"]}]
        order = [s["ref"] for s in wordgen.sentence_order(cands, hist, set())]
        self.assertEqual(order[0], "d", "the one never shown first")
        self.assertEqual(set(order[1:]), {"a", "b", "c"})
        # never twice running: none of the last answer's sentences while the word has another
        rng = random.Random(1)
        for _ in range(40):
            self.assertEqual(wordgen._pick_sentence(cands, hist, set(), rng)["ref"], "d")

    def test_a_cram_writes_nothing(self):
        e1 = self.draw("orso", [])["exercise"]
        r = wordstore.cram_answer(*self.pair, "orso", {"form": 5, "result": "right", "ref": e1["sentence"],
                                                       "also": ["x"]})
        self.assertEqual(r["state"], "ok")
        self.assertNotIn("orso", wordstore._schedules(wordstore.pair_dir(*self.pair)))


if __name__ == "__main__":
    unittest.main()
