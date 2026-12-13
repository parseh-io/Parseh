# SPDX-License-Identifier: GPL-3.0-or-later
"""A compound is one word wherever it stands (a0.8.4, TODOs/PROMPT-a0.8.4-words-alignment-and-compounds.md D;
docs/words.md "A compound in a sentence").

    python3 -m unittest tests.test_words_compound_sentence

In Persian (سفارش دادن), Turkish (yardım etmek), German (anrufen: rufe ... an), English (give up), Hindi (मदद करना)
and Italian (fare colazione), each built by the real builder from a fixture (tests/words_compound_fixture.py) in a
temporary tree: the compound stands in the sentence of another word's card (TARGET, CARD's), and

- the sentence's word list (`others`) names the compound, never its pieces (D2);
- the `compound` table holds each of its pieces where it stands (D6);
- no card of a piece is drawn from a sentence the compound stands in (D3);
- the harder word of CARD's sentence is the compound, every piece of it in `pieces`, its meaning the one the
  sentence gives it (D4, E3);
- a tap on a piece after the answer, sent with the compound's key, opens the compound's entry (D5's builder side,
  wordspage.look_word).

Every test failed on main before the change (2cb0b6c2): the raw lines are in the hand-over.
"""
import json
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from test_wordpack import Tree                     # noqa: E402
import words_compound_fixture as F                 # noqa: E402
import wordpack                                    # noqa: E402


class CompoundInASentence(Tree):
    def built(self, code):
        """The fixture's pack, its first band cut just below the rarer piece: the one word harder than CARD in TARGET."""
        fx = F.FIXTURES[code]
        gloss = fx["GLOSS"]
        self.corpus(code, gloss, F.rows(fx))
        self.dictionary(code, F.entries(fx), meta={"senses_lang": fx.get("SENSES", "en")})
        with mock.patch.object(wordpack, "RULE_NO_MEANING_FEW", False):
            c0 = self.build(code, gloss)
            rank = min(r for k, r in c0.execute("SELECT key, rank FROM word")
                       if k.casefold() == fx["NOUN"][0].casefold())
            c0.close()
            e = rank - 1
            with mock.patch.object(wordpack, "BAND_EDGES", (e, 2 * e, 3 * e, 4 * e, 5 * e)):
                c = self.build(code, gloss)
        return fx, c

    def check(self, code):
        fx, c = self.built(code)
        head = fx["COMPOUND"][0]
        ck = c.execute("SELECT key FROM word WHERE head = ?", (head,)).fetchone()
        self.assertIsNotNone(ck, "%s: the compound %s is a word of the pack" % (code, head))
        ck = ck[0]
        verb = c.execute("SELECT key FROM word WHERE lower(head) = lower(?)", (fx["VERB"][0],)).fetchone()
        noun = c.execute("SELECT key FROM word WHERE lower(head) = lower(?)", (fx["NOUN"][0],)).fetchone()
        pieces = {x[0] for x in (verb, noun) if x}
        src, _dst = fx["TARGET"]
        # the card of another word that holds the sentence (CARD's, or the one the builder gave it to)
        rows = [r for r in c.execute("SELECT * FROM sent WHERE src = ? ORDER BY key = ? DESC, id", (src, fx["CARD"]))
                if r["key"] not in pieces | {ck}]
        self.assertTrue(rows, "%s: a card of another word has the sentence %s" % (code, src))
        row = rows[0]
        # D2: the word list names the compound, not its pieces
        others = json.loads(row["others"])
        self.assertIn(ck, others, "%s: %r" % (code, others))
        self.assertFalse(pieces & set(others), "%s: %r" % (code, others))
        # D6: every piece where it stands
        got = [(r["key"], src[r["at"]:r["at"] + r["len"]]) for r in c.execute(
            "SELECT key, at, len FROM compound WHERE sent = ? ORDER BY at", (row["id"],))]
        self.assertEqual([k for k, _t in got], [ck, ck], (code, got))
        self.assertEqual(len(got), len(head.split()) if " " in head else 2, (code, got))
        # D3: no card of a piece on a sentence the compound stands in
        with_it = {fx["TARGET"][0]} | {s for s, _d in fx["WITH"]}
        for p in pieces:
            on = [r["src"] for r in c.execute("SELECT src FROM sent WHERE key = ?", (p,)) if r["src"] in with_it]
            self.assertEqual(on, [], "%s: %s's card asks it inside %s" % (code, p, head))
        # D4 and E3: the harder word is the compound, with its pieces, and the meaning this sentence gives it
        help_ = json.loads(row["help"] or "[]")
        self.assertEqual([h["key"] for h in help_], [ck], (code, help_))
        h = help_[0]
        self.assertEqual([src[a:a + n] for a, n in h["pieces"]], [t for _k, t in got], (code, h))
        self.assertEqual((h["at"], h["len"]), tuple(h["pieces"][0]) if fx.get("SEPARABLE") else (
            h["pieces"][0][0], h["pieces"][-1][0] + h["pieces"][-1][1] - h["pieces"][0][0]), (code, h))
        want = fx["COMPOUND"][1].split("\n")[0].split("(")[0].split(",")[0].strip()
        self.assertEqual(h["gloss"], want, (code, h))
        # the pack's own check: no card asks a piece, the compound kept and named in sentences
        meta = dict(c.execute("SELECT key, value FROM meta"))
        chk = json.loads(meta["check"])
        self.assertEqual(chk["piece_cards"], 0, chk)
        self.assertGreaterEqual(chk["compounds"]["kept"], 1, chk)
        self.assertGreaterEqual(chk["compounds"]["sentences"], 4, chk)
        # D5: a tap on a piece, sent with the compound's key, opens the compound
        import wordspage                                                   # noqa: E402
        for _k, text in got:
            ans = wordspage.look_word(code, fx["GLOSS"], text, key=ck)
            self.assertEqual([e["head"] for e in ans["entries"]], [head], (code, text, ans))
        return fx, c

    def test_persian_sefaresh_dadan(self):
        self.check("fa")

    def test_turkish_yardim_etmek(self):
        self.check("tr")

    def test_german_anrufen_apart(self):
        self.check("de")

    def test_english_give_up_glossed_in_italian(self):
        self.check("en")

    def test_hindi_madad_karna(self):
        self.check("hi")

    def test_italian_fare_colazione(self):
        self.check("it")

    def test_a_pack_built_before_reads_its_pieces_as_words(self):
        """The table is additive: a pack without it (rules 3) is read as before -- spans() and the study page find
        no compound rows and the pieces stay words of their own."""
        fx, c = self.built("fa")
        path = wordpack.path_for("fa", "en")
        c.close()
        import sqlite3
        w = sqlite3.connect(path)
        w.execute("DROP TABLE compound")
        w.commit()
        w.close()
        c = wordpack.open("fa", "en")
        self.addCleanup(c.close)
        self.assertIsNotNone(c)
        row = c.execute("SELECT id, at, len FROM sent WHERE src = ?", (fx["TARGET"][0],)).fetchone()
        self.assertEqual(wordpack.spans(c, row[0], row[1], row[2]), [(row[1], row[2])])


if __name__ == "__main__":
    unittest.main()


class CarriedWhole(unittest.TestCase):
    """Two mends found on the rebuilt fa-it pack (its meta check said 3 cards asked a piece): a meaning of several
    words carries the compound only whole ("buona giornata", روز بخیر, is not in "giorno dopo giorno"), and a word
    inside a piece written in two (می of می کنم, which sent_toks reads as one) is inside the compound."""

    def bare(self):
        import wordsense
        b = object.__new__(wordpack._Builder)
        b.gx, b.ws = wordsense.GlossIndex("it"), wordsense
        b.G, b.dict_gloss, b.bridged, b.tables = type("G", (), {"code": "it"})(), False, True, object()
        b._cpd_named, b._cpd_first, b.form_key = {}, {"x": []}, {}
        b.bridged_senses_of = lambda keys: [(0, "buona giornata, buongiorno")]
        return b

    def test_a_meaning_of_several_words_carries_the_compound_only_whole(self):
        b = self.bare()
        self.assertFalse(b.cpd_carried("روز بخیر", "La situazione peggiora giorno dopo giorno.", False))
        self.assertTrue(b.cpd_carried("روز بخیر", "Buona giornata a tutti!", True))
        self.assertTrue(b.cpd_carried("روز بخیر", "Buongiorno, signora.", True))

    def test_a_word_inside_a_piece_written_in_two_is_inside_the_compound(self):
        b = self.bare()
        b.bridged_senses_of = lambda keys: [(0, "pensare, credere")]
        src = "من فکر می کنم که او درست است."
        toks = ["من", "فکر", "می کنم", "که", "او", "درست", "است"]
        b._tf_memo = {src: (toks, [("فکر کردن", [1, 2])])}
        b.part_key = lambda t: t
        w = type("W", (), {"key": "می", "forms": {"می"}, "multi": 0})()
        got = b.piece_here({"src": src, "dst": "Io penso che lui abbia ragione."}, w)
        self.assertEqual(got, "فکر کردن")
