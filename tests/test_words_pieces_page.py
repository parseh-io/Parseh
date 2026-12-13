# SPDX-License-Identifier: GPL-3.0-or-later
"""A compound in the sentence of another word's card, as the study page is sent it (a0.8.4, the Words alignment
brief's D4-D5, the pages' side; lib/wordpieces.py).

Each fixture language's pack is built by the real builder (tests/words_compound_fixture.py: Persian, Turkish, German
apart, English glossed in Italian, Hindi, Italian), and on CARD's sentence:
- the help is the compound, and every piece is sent as the page finds a word (as written, its side of the word
  asked, which occurrence on that side): found again in the sentence that way, each lands on its piece (D4);
- the compounds standing in the sentence are sent for the tap after the answer, with the compound's key (D5);
- a pack built before a0.8.4 (no `compound` table, no `pieces`) sends what it sent before.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import test_words_compound_sentence as TC                        # noqa: E402
from test_wordpack import Tree                                   # noqa: E402
import wordpieces                                                # noqa: E402


def found_at(s, p):
    """Where the page would find a piece: the side's text, the nth occurrence of the word (lib/words.js markHelp)."""
    src, end = s["src"], s["at"] + s["len"]
    text, base = (src[:s["at"]], 0) if p["side"] == "before" else (src[end:], end)
    at, start = -1, 0
    for _ in range(p["nth"] + 1):
        at = text.find(p["word"], start)
        if at < 0:
            return None
        start = at + len(p["word"])
    return base + at


class PiecesOnThePage(Tree):
    built = TC.CompoundInASentence.built                          # the builder's fixture pack, not its tests

    def page(self, code):
        fx, c = self.built(code)
        head = fx["COMPOUND"][0]
        ck = c.execute("SELECT key FROM word WHERE head = ?", (head,)).fetchone()[0]
        src = fx["TARGET"][0]
        rows = [dict(r) for r in c.execute("SELECT * FROM sent WHERE src = ? AND key = ?", (src, fx["CARD"]))]
        if not rows:
            rows = [dict(r) for r in c.execute("SELECT * FROM sent WHERE src = ? AND key != ?", (src, ck))]
        self.assertTrue(rows, code)
        s = rows[0]
        want = [(a, n) for a, n in json.loads(s["help"])[0]["pieces"]]
        # D4: the help, every piece found where it stands
        hs = wordpieces.helps(s)
        self.assertEqual([h["key"] for h in hs], [ck], (code, hs))
        h = hs[0]
        self.assertEqual(len(h["pieces"]), len(want), (code, h))
        self.assertEqual([(found_at(s, p), len(p["word"])) for p in h["pieces"]], want, (code, h, s["src"]))
        self.assertEqual((h["word"], h["side"], h["nth"]),
                         (h["pieces"][0]["word"], h["pieces"][0]["side"], h["pieces"][0]["nth"]))
        sent = wordpieces.page_helps(hs)
        self.assertEqual(set(sent[0]), {"word", "gloss", "side", "nth", "pieces", "compound"})
        self.assertEqual(sent[0]["compound"], ck)             # the tap on a piece opens the compound by its key
        self.assertNotIn("key", sent[0])
        # D5: the compounds standing in the sentence, for the tap after the answer
        cs = wordpieces.compounds(c, s)
        self.assertEqual([x["key"] for x in cs], [ck], (code, cs))
        self.assertEqual([(found_at(s, p), len(p["word"])) for p in cs[0]["pieces"]], want, (code, cs))
        # the card's own compound is not listed: before the answer its pieces are the word asked
        own = [dict(r) for r in c.execute("SELECT * FROM sent WHERE key = ? LIMIT 1", (ck,))][0]
        self.assertEqual([x for x in wordpieces.compounds(c, own) if x["key"] == ck], [])
        return s, c

    def test_persian(self):
        self.page("fa")

    def test_turkish(self):
        self.page("tr")

    def test_german_apart(self):
        s, _c = self.page("de")
        hs = wordpieces.helps(s)
        self.assertTrue(len({p["side"] for p in hs[0]["pieces"]}) >= 1)

    def test_english_glossed_in_italian(self):
        self.page("en")

    def test_hindi(self):
        self.page("hi")

    def test_italian(self):
        self.page("it")

    def test_a_pack_built_before_sends_what_it_sent(self):
        fx, c = self.built("fa")
        s = dict(c.execute("SELECT * FROM sent WHERE src = ? LIMIT 1", (fx["TARGET"][0],)).fetchone())
        old = json.loads(s["help"])
        for h in old:
            h.pop("pieces", None)
        s["help"] = json.dumps(old)
        import sqlite3
        mem = sqlite3.connect(":memory:")                     # the built pack is opened read-only: a copy to change
        c.backup(mem)
        c = mem
        c.execute("DROP TABLE compound")
        self.assertEqual(wordpieces.compounds(c, s), [])
        for h in wordpieces.helps(s):
            self.assertNotIn("pieces", h)
        self.assertNotIn("pieces", json.dumps(wordpieces.page_helps(wordpieces.helps(s))))


class TheExercise(Tree):
    """The study page's exercise (wordgen.make) sends a help that is a compound with every piece (D4)."""
    built = TC.CompoundInASentence.built

    def sent(self, code):
        import wordgen
        fx, c = self.built(code)
        head = fx["COMPOUND"][0]
        ck = c.execute("SELECT key FROM word WHERE head = ?", (head,)).fetchone()[0]
        target = fx["TARGET"][0]
        row = [dict(r) for r in c.execute("SELECT * FROM sent WHERE src = ? AND key != ? ORDER BY key = ? DESC, id",
                                          (target, ck, fx["CARD"]))][0]
        self.assertIn('"pieces"', row["help"] or "", (code, row))
        cfg = {"lang": code, "gloss": fx["GLOSS"]}
        seen = []
        for i in range(300):
            ex = wordgen.make(c, row["key"], None, cfg, set(), "p%d" % i)
            if not ex or not ex.get("help"):
                continue
            seen.append(ex["help"])
            if ex.get("sentence_id") == row["id"] or target.split()[-1].strip(".") in ex["markdown"]:
                return row, ex, c
        self.fail("%s: no exercise of %s's card on %s with a help (helps seen: %r, the row's: %s)"
                  % (code, row["key"], target, seen[:3], row["help"]))

    def check(self, code):
        import wordgen
        row, ex, c = self.sent(code)
        want = wordpieces.page_helps(wordpieces.helps(row))
        self.assertEqual(ex["help"], want, code)
        self.assertEqual(len(ex["help"][0]["pieces"]), 2, (code, ex["help"]))
        # D5: every compound standing in the sentence, for the tap after the answer on any of its pieces
        self.assertEqual(ex.get("compounds"), wordpieces.compounds(c, row, wordgen.pieces_of(c, row)), code)
        self.assertTrue(ex["compounds"], (code, "the sentence's compound is sent"))
        self.assertEqual(len(ex["compounds"][0]["pieces"]), 2, (code, ex["compounds"]))

    def test_persian(self):
        self.check("fa")

    def test_german_apart(self):
        self.check("de")


class Offsets(unittest.TestCase):
    def test_a_piece_that_is_the_word_asked_leaves_the_help_out(self):
        s = {"src": "a b c b d", "at": 2, "len": 1, "key": "b",
             "help": json.dumps([{"key": "b d", "at": 6, "len": 3, "gloss": "x", "pieces": [[6, 1], [8, 1]]},
                                 {"key": "a c", "at": 0, "len": 1, "gloss": "y", "pieces": [[0, 1], [4, 1]]},
                                 {"key": "a b", "at": 0, "len": 1, "gloss": "z", "pieces": [[0, 1], [2, 1]]}])}
        hs = wordpieces.helps(s)
        self.assertEqual([h["key"] for h in hs], ["b d", "a c"])
        self.assertEqual(hs[0]["pieces"], [{"word": "b", "side": "after", "nth": 0}, {"word": "d", "side": "after",
                                                                                       "nth": 0}])
        self.assertEqual(hs[1]["pieces"], [{"word": "a", "side": "before", "nth": 0}, {"word": "c", "side": "after",
                                                                                        "nth": 0}])


if __name__ == "__main__":
    unittest.main()
