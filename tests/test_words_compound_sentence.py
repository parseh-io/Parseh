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


class AsTheReadingFindsIt(Tree):
    """a0.8.11 (RULE_COMPOUNDS_AS_READ): the compounds of a sentence are the reading's (lib/glossunits.py), and the builder's
    own search finds only what the reading cannot see without a parse."""

    def found(self, code, entries, rows):
        """{sentence: {compound: its pieces as written}} of a pack built from `rows`."""
        self.corpus(code, "en", rows)
        self.dictionary(code, entries)
        with mock.patch.object(wordpack, "RULE_NO_MEANING_FEW", False):
            c = self.build(code, "en")
        out = {}
        for src, key, at, n in c.execute("SELECT DISTINCT s.src, c.key, c.at, c.len FROM sent s JOIN compound c ON "
                                         "c.sent = s.id ORDER BY c.at"):
            out.setdefault(src, {}).setdefault(key, []).append(src[at:at + n])
        return out

    HI = [(1, "कोशिश", "noun", "attempt", []), (2, "करना", "verb", "to do", ["कर", "करता", "की", "करो"]),
          (3, "कोशिश करना", "verb", "to try", []), (4, "रहना", "verb", "to stay", ["रहा", "रही", "रहे"]),
          (5, "दौड़ना", "verb", "to run", ["दौड़", "दौड़ रहा", "दौड़ रही"]), (6, "होना", "verb", "to be", ["है", "हैं", "हूँ"]),
          (7, "लड़का", "noun", "boy", []), (8, "आज", "adv", "today", []), (9, "घर", "noun", "house", []),
          (10, "बड़ा", "adj", "big", []), (11, "में", "postp", "in", [])]
    TRY = ("लड़का आज घर में कोशिश करना है।", "An effort is for the boy in the house today.")
    RUN = ("लड़का घर में दौड़ रहा है।", "The boy is running in the house.")

    def rows(self, *own):
        pad = [("यह घर बड़ा है।", "This house is big."), ("लड़का घर में है।", "The boy is in the house."),
               ("लड़का आज कोशिश करता है।", "The boy tries today."), ("आज घर में कोशिश करो।", "Try in the house today."),
               ("लड़का घर में कोशिश करता है।", "The boy tries in the house.")]
        return list(own) + pad

    def test_a_compound_the_reading_is_sure_of_asks_nothing_of_the_translation(self):
        got = self.found("hi", self.HI, self.rows(self.TRY))
        self.assertEqual(got.get(self.TRY[0]), {"कोशिश करना": ["कोशिश", "करना"]},
                         "no word of the translation is the compound's \"to try\", and it is there all the same")
        with mock.patch.object(wordpack, "RULE_COMPOUNDS_AS_READ", False):
            self.assertEqual(self.found("hi", self.HI, self.rows(self.TRY)).get(self.TRY[0]), None, "as it was before")

    def test_a_verb_with_its_helper_is_one_word(self):
        self.assertEqual(self.found("hi", self.HI, self.rows(self.RUN)).get(self.RUN[0]), None,
                         "दौड़ रहा है is दौड़ना and its helper, no compound")


class PlacesInOrder(unittest.TestCase):
    """a0.8.5, found by the compound-gloss lane: cpd_in looked for every find's pieces from the sentence's start, so
    the same compound twice was written with its second at the first's offsets, and en-it «… had … to eat» put
    "had ... to" at the first «had», over "have time".  Each piece is where its own word stands."""

    def bare(self, src, toks, finds):
        b = object.__new__(wordpack._Builder)
        b._cpd_first = {"x": []}
        b._tf_memo = {src: (toks, finds)}
        b.cpd_named = lambda ek: True
        b.cpd_carried = lambda ek, dst, together, linked=None, idx=None: True

        def locate(src_, form, seq=None, forms=None, start=0):
            i = src_.lower().find(form, start)
            return None if i < 0 else (i, len(form))
        b.locate = locate
        return b

    def test_the_same_compound_twice_is_written_where_each_stands(self):
        src = "I had to go and I had to eat."
        toks = ["i", "had", "to", "go", "and", "i", "had", "to", "eat"]
        b = self.bare(src, toks, [("have to", [1, 2]), ("have to", [6, 7])])
        got = b.cpd_in(src, "Dovevo andare e dovevo mangiare.")
        self.assertEqual([p for _k, p, _t in got], [[(2, 3), (6, 2)], [(18, 3), (22, 2)]], got)

    def test_a_compound_after_another_on_the_same_word_is_at_its_own_word(self):
        src = "I had time but I had to eat."
        toks = ["i", "had", "time", "but", "i", "had", "to", "eat"]
        b = self.bare(src, toks, [("have time", [1, 2]), ("have to", [5, 6])])
        got = dict((k, p) for k, p, _t in b.cpd_in(src, "Avevo tempo ma dovevo mangiare."))
        self.assertEqual(got["have time"], [(2, 3), (6, 4)])
        self.assertEqual(got["have to"], [(17, 3), (21, 2)])


INSIDE_COMMON = [("من", "pron", "I", []), ("او", "pron", "he, she", []), ("ما", "pron", "we", []),
                 ("دیروز", "adv", "yesterday", []), ("امروز", "adv", "today", []), ("آن", "pron", "that, it", []),
                 ("را", "postp", "(marks the direct object)", []), ("برای", "prep", "for", []),
                 ("خیلی", "adv", "very", []), ("زود", "adv", "early", []), ("هم", "adv", "also", []),
                 ("با", "prep", "with", []), ("از", "prep", "from", []), ("به", "prep", "to", [])]
LOSE = [("من دیروز آن را از دست دادم.", "Yesterday I lose it."),
        ("ما امروز خیلی زود آن را از دست دادیم.", "Today we lose it very early."),
        ("او دیروز هم آن را از دست داد.", "Yesterday he also lose it."),
        ("من امروز هم آن را برای او از دست دادم.", "Today I also lose it for him.")]
SHAKE = [("من دیروز با او دست دادم.", "Yesterday I shake hands with him."),
         ("ما امروز با او دست دادیم.", "Today we shake hands with him."),
         ("او دیروز هم با من دست داد.", "Yesterday he also shake hands with me."),
         ("من امروز خیلی زود با او دست دادم.", "Today I shake hands with him very early.")]
GIVE = [("من دیروز آن را به او دادم.", "Yesterday I gave it to him."),
        ("او امروز آن را به من داد.", "Today he gave it to me."),
        ("ما دیروز آن را خیلی زود دادیم.", "Yesterday we gave it very early.")]


class InsideALongerCompound(Tree):
    """The coordinator's follow-up (a) to D3: "no card asks a piece that stands inside a compound in its sentence"
    holds for a compound's own card too.  The sentence goes to the longest compound (از دست دادن, to lose); the
    shorter compound (دست دادن, to shake hands) takes its own sentences.  fa-en had 122 such cards, it-en 362."""

    def test_a_compound_inside_a_longer_one_takes_another_sentence(self):
        fx = {"COMMON": INSIDE_COMMON}
        self.corpus("fa", "en", LOSE + SHAKE + GIVE + F.fillers(fx))
        ents, eid = [], 100
        for h, pos, g, forms in INSIDE_COMMON:
            ents.append((eid, h, pos, g, forms))
            eid += 1
        ents += [(eid, "دادن", "verb", "to give", ["دادم", "داد", "دادیم"]), (eid + 1, "دست", "noun", "hand", []),
                 (eid + 2, "دست دادن", "verb", "to shake hands", ["دست دادم", "دست داد", "دست دادیم"]),
                 (eid + 3, "از دست دادن", "verb", "to lose", ["از دست دادم", "از دست داد", "از دست دادیم"])]
        self.dictionary("fa", ents, meta={"senses_lang": "en"})
        with mock.patch.object(wordpack, "RULE_NO_MEANING_FEW", False):
            c = self.build("fa", "en")
        keys = {k for (k,) in c.execute("SELECT key FROM word")}
        self.assertIn("از دست دادن", keys)
        self.assertIn("دست دادن", keys)
        lose = {s for s, _d in LOSE}
        on = [r[0] for r in c.execute("SELECT src FROM sent WHERE key = 'دست دادن'")]
        self.assertTrue(on, "دست دادن keeps sentences of its own")
        self.assertEqual([s for s in on if s in lose], [], "دست دادن's card asks it inside از دست دادن")
        self.assertTrue(set(on) <= {s for s, _d in SHAKE}, on)
        chk = json.loads(dict(c.execute("SELECT key, value FROM meta"))["check"])
        self.assertEqual(chk["piece_cards"], 0, chk)
