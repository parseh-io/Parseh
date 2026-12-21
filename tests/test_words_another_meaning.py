# SPDX-License-Identifier: GPL-3.0-or-later
"""ANOTHER SENTENCE KEEPS TO THE MEANING OF THE SENTENCE IN FRONT (a0.8.5, the seven points; the coordinator's
decision on the Study lane's question, 2026-12-21).

Its reader found 6 of 30 cards misleading: "Another sentence" on کت (coat) drew a sentence of کت "suit", koç "coach"
gave koç "ram", nothing on screen saying the meaning had changed.  So, inside the one draw (wordgen._pick_sentence,
a preference in its order, never a second draw): where the unit has another sentence that carries the meaning of
the sentence in front, one of those; only when it has none, any meaning.  The unit is the same either way.

A sentence carries a meaning only where the pack can say so (wordgen._meaning_here): a sorted sentence its
translation, a sentence of his his meaning; an unsorted sentence of a word of several meanings carries none, and is
drawn only after the sentences of the meaning kept."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402
from test_wordstore import Base, T0                            # noqa: E402
import wordstore                                               # noqa: E402

W, S = F.W, F.S


def two_meanings(path):
    """pesca: one unit, two meanings (peach, fishing), three sentences each, and one sentence that names neither."""
    peach = [S("Mangio una pesca matura.", "I eat a ripe peach.", "pesca", "peach", "peach"),
             S("La pesca è dolce oggi.", "The peach is sweet today.", "pesca", "peach", "peach"),
             S("Ho comprato una pesca gialla.", "I bought a yellow peach.", "pesca", "peach", "peach")]
    fishing = [S("La pesca è il suo hobby.", "Fishing is his hobby.", "pesca", "fishing", "Fishing"),
               S("Andiamo a pesca domani mattina.", "We go fishing tomorrow morning.", "pesca", "fishing", "fishing"),
               S("La pesca nel lago è vietata.", "Fishing in the lake is forbidden.", "pesca", "fishing",
                 "Fishing")]
    return F.italian(path, extra=[
        W("pesca", 3100, [("peach", "peach", 3, False), ("fishing", "fishing", 3, False)], pos="noun",
          gloss="peach; fishing", topics=["noun.food"], level=2, sents=peach + fishing)])


class KeepsTheMeaning(Base):
    builder = staticmethod(two_meanings)

    def setUp(self):
        super().setUp()
        wordstore.set_settings(*self.pair, {"direction": "comprehension", "new_per_day": 50})

    def draw(self, shown):
        return wordstore.another(*self.pair, "pesca", shown, 5, "comprehension", now=T0)

    def test_the_meaning_in_front_first_then_any(self):
        r = self.draw([])
        self.assertEqual(r["state"], "ok")
        first = r["exercise"]["trans"]
        self.assertIn(first, ("peach", "fishing"))
        shown = [r["exercise"]["sentence"]]
        got = [first]
        for _ in range(5):
            r = self.draw(shown)
            self.assertEqual(r["state"], "ok")
            self.assertEqual(r["unit"], "pesca", "the unit stays the same")
            shown.append(r["exercise"]["sentence"])
            got.append(r["exercise"]["trans"])
        self.assertEqual(got[:3], [first] * 3, "the sentences of the meaning in front come first: %s" % got)
        self.assertEqual(set(got[3:]), {"fishing", "peach"} - {first},
                         "then, with none of it left, the other meaning")

    def test_many_seeds_never_switch_while_the_meaning_has_another(self):
        # the draw is seeded by the card: shown lists of other lengths and orders give other draws
        for i in range(12):
            front = wordstore.another(*self.pair, "pesca", ["x%d" % k for k in range(i)], 5, "comprehension",
                                      now=T0)["exercise"]
            r = self.draw(["x%d" % k for k in range(i)] + [front["sentence"]])
            self.assertEqual(r["exercise"]["trans"], front["trans"], "seed %d: the meaning switched" % i)


if __name__ == "__main__":
    unittest.main()
