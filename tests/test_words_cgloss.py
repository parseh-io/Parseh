# SPDX-License-Identifier: GPL-3.0-or-later
"""A word tapped in a sentence opens the compound it stands in (a0.8.5, TODOs/PROMPT-a0.8.5-words-compound-gloss.md;
docs/words.md "A compound in a sentence"): the server's side.

    python3 -m unittest tests.test_words_cgloss

On the owner's sentence «من سه ساعت پیش با شما تماس گرفتم.», a pack the REAL builder makes of
tests/words_cgloss_fixture.py:
- A: every key of an exercise is passed to the page or named as kept back (the guard), and `compounds` is passed;
- B: a piece written as two words (می کنم) is sent whole; the same compound twice is sent at its two places;
- C: a compound whose meaning is an option of the meaning choice opens after the answer only;
- D, E: a tap on a marked piece opens the compound first and the word alone under it; a sentence of one's own opens
  it through the dictionary's neighbours; a compound the pack refused opens the word alone first, the compound under;
- F: گرفتم alone, in a sentence about a call, never lists اندازه گرفتن (the bare conjugation cell); with no sentence
  it does, as before;
- "Add to my words…" from the compound's cloud finds the compound.
"""
import json
import os
import sqlite3
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
from test_wordpack import Tree, make_corpus, make_dict   # noqa: E402
import words_cgloss_fixture as F                           # noqa: E402
import corpus                                              # noqa: E402
import lookup                                              # noqa: E402
import wordgen                                             # noqa: E402
import wordpack                                            # noqa: E402
import wordpieces                                          # noqa: E402
import wordspage                                           # noqa: E402
import wordstore                                           # noqa: E402

CALL, MEASURE, THINK = "تماس گرفتن", "اندازه گرفتن", "فکر کردن"


class Built(Tree):
    def setUp(self):
        super().setUp()
        make_corpus(corpus.path_for("fa", "en"), "fa", F.ROWS)
        F.dictionary(lookup.path_for("fa"))
        self.c = self.build("fa", "en")

    def sent(self, src, key=None):
        q = "SELECT * FROM sent WHERE src = ?" + (" AND key = ?" if key else "") + " ORDER BY id"
        rows = [dict(r) for r in self.c.execute(q, (src, key) if key else (src,))]
        self.assertTrue(rows, src)
        return rows[0]

    def exercises(self, key, forms=None, tries=400):
        """wordgen.make's exercises of a word, by form: new and mature, each way round, the draws varied by the seed
        (a new word is asked on the bank only; a mature one on every type)."""
        old = "2026-01-10T09:00:00+00:00"
        mature = {"head": key, "level": 1, "rank": 40, "introduced": old,
                  "state": {"state": "review", "due": "2026-01-11T09:00:00+00:00", "step": 0, "interval": 40,
                            "ease": 2.5, "reps": 6, "lapses": 0, "last_review": old},
                  "history": [{"at": old, "rating": "good", "result": "right", "before": "review", "form": 2,
                               "ref": "", "trans": ""} for _ in range(6)]}
        got = {}
        for i in range(tries):
            sched = (None, mature)[i % 2]
            cfg = {"lang": "fa", "gloss": "en", "direction": ("production", "comprehension")[(i // 2) % 2]}
            ex = wordgen.make(self.c, key, sched, cfg, set(), "s%d" % i)
            if ex and (forms is None or ex.get("form") in forms):
                got.setdefault(ex["form"], []).append(ex)
        return got

    def view(self, ex, unit):
        r = {"state": "ok", "kind": "new", "unit": unit, "counts": {}, "post": {}, "exercise": ex}
        with mock.patch.object(wordspage, "render", return_value="<div></div>"):
            return wordspage.exercise_view("fa", r, gloss="en")


class TheGuard(Built):
    """A: no field of an exercise is lost on its way to the page again."""

    def test_every_key_is_passed_or_kept_back_with_a_reason(self):
        keys = set()
        for k in (F.CARD, "ساعت", "شما", "او", CALL):
            for exs in self.exercises(k, tries=300).values():
                for ex in exs:
                    keys |= set(ex)
        self.assertIn("compounds", keys)
        named = set(wordspage.PAGE_FIELDS) | set(wordspage.KEPT_BACK)
        self.assertEqual(sorted(keys - named), [], "a field of the exercise is neither passed to the page nor "
                                                   "named in wordspage.KEPT_BACK with its reason")
        for k, why in wordspage.KEPT_BACK.items():
            self.assertTrue(why.strip(), k)
        self.assertFalse(set(wordspage.PAGE_FIELDS) & set(wordspage.KEPT_BACK))

    def test_a_new_field_fails_the_guard(self):
        ex = next(iter(self.exercises(F.CARD, tries=50).values()))[0]
        ex = dict(ex, brand_new_field=1)
        self.assertNotIn("brand_new_field", set(wordspage.PAGE_FIELDS) | set(wordspage.KEPT_BACK))

    def test_the_owners_sentence_sends_its_compound(self):
        row = self.sent(F.OWNER, F.CARD)
        want = wordpieces.compounds(self.c, row, wordgen.pieces_of(self.c, row))
        self.assertEqual([x["key"] for x in want], [CALL])
        self.assertEqual([p["word"] for p in want[0]["pieces"]], ["تماس", "گرفتم"])
        for form, exs in self.exercises(F.CARD, forms=(1, 2, 5)).items():
            for ex in exs:
                if ex.get("sentence") != row["ref"]:
                    continue
                v = self.view(ex, F.CARD)
                self.assertEqual([x["key"] for x in v["compounds"]], [CALL], form)
                self.assertTrue(v["compounds_read"], form)
                return
        self.fail("no exercise of پیش on the owner's sentence")


class Pieces(Built):
    """B: the pieces as the page finds them."""

    def test_a_piece_written_as_two_words_is_sent_whole(self):
        # a pack of rules 5 (or RULE_MEND_TEXT off) keeps the text as written: this pins that path; a0.8.5's mend
        # joins the piece with a ZWNJ at the build (tests/test_words_line_ezafe.py MendAtBuild)
        self.addCleanup(setattr, wordpack, "RULE_MEND_TEXT", wordpack.RULE_MEND_TEXT)
        wordpack.RULE_MEND_TEXT = False
        self.c = self.build("fa", "en")
        row = self.sent(F.SPACED)
        cs = wordpieces.compounds(self.c, row, wordgen.pieces_of(self.c, row))
        by = {x["key"]: [p["word"] for p in x["pieces"]] for x in cs}
        self.assertEqual(by.get(THINK), ["فکر", "می کنم"], cs)
        self.assertEqual(by.get(CALL), ["تماس", "گرفت"], cs)

    def test_the_zero_width_non_joiner(self):
        row = self.sent(F.ZWNJ)
        cs = wordpieces.compounds(self.c, row, wordgen.pieces_of(self.c, row))
        self.assertEqual([[p["word"] for p in x["pieces"]] for x in cs if x["key"] == THINK],
                         [["فکر", "می‌کنم"]], cs)

    def test_the_same_compound_twice_is_sent_at_its_two_places(self):
        row = self.sent(F.TWICE)
        cs = [x for x in wordpieces.compounds(self.c, row, wordgen.pieces_of(self.c, row)) if x["key"] == CALL]
        self.assertEqual(len(cs), 2, cs)
        src, end = row["src"], row["at"] + row["len"]

        def at(p):
            text, base = (src[:row["at"]], 0) if p["side"] == "before" else (src[end:], end)
            k, start = -1, 0
            for _ in range(p["nth"] + 1):
                k = text.find(p["word"], start)
                start = k + len(p["word"])
            return base + k
        places = [[at(p) for p in x["pieces"]] for x in cs]
        self.assertEqual(len({tuple(p) for p in places}), 2, places)
        self.assertEqual(sorted(places), [[src.index("تماس"), src.index("گرفت")],
                                          [src.rindex("تماس"), src.rindex("گرفت")]])


class TheTypes(Built):
    """C3: a compound's meaning is never one of the card's options while it opens."""

    def test_an_option_that_names_the_compound_keeps_it_closed_until_the_answer(self):
        row = self.sent(F.OWNER, F.CARD)
        exs = self.exercises(F.CARD, forms=(5,), tries=1200).get(5, [])
        ex = next((e for e in exs if e.get("sentence") == row["ref"]), None)
        self.assertIsNotNone(ex, "a meaning choice of پیش on the owner's sentence")
        v = self.view(ex, F.CARD)
        self.assertEqual([x["before"] for x in v["compounds"]], [True])
        # the same card with "to call" among its wrong answers
        md = ex["markdown"].replace("- [ ] ", "- [ ] to call\n- [ ] ", 1)
        v = self.view(dict(ex, markdown=md), F.CARD)
        self.assertEqual([x["before"] for x in v["compounds"]], [False])


class TheCloud(Built):
    """D, E, F: what a tap shows."""

    def look(self, text, sentence=F.OWNER, **kw):
        at = kw.pop("at", sentence.index(text) if sentence else None)
        return wordspage.look_word("fa", "en", text, sentence=sentence, at=at, **kw)

    def test_a_marked_piece_opens_the_compound_first_then_the_word_alone(self):
        for piece in ("تماس", "گرفتم"):
            d = self.look(piece, compound=CALL, closed=F.CARD)
            self.assertEqual(d["state"], "ok", d)
            self.assertEqual([e["head"] for e in d["entries"]], [CALL], (piece, d))
            self.assertTrue(any("call" in m for m in d["entries"][0]["meanings"]), d)
            heads = [e["head"] for e in d["alone"]]
            self.assertTrue(heads, (piece, d))
            self.assertNotIn(MEASURE, heads + [e["head"] for e in d["entries"]], (piece, d))
            self.assertNotIn(CALL, heads)
        self.assertEqual([e["head"] for e in self.look("گرفتم", compound=CALL)["alone"]], ["گرفتن"])
        self.assertEqual([e["head"] for e in self.look("تماس", compound=CALL)["alone"]], ["تماس"])

    def test_a_piece_tapped_with_nothing_closed(self):
        """The device's tap (the integration, a0.8.5): a compound's piece asked with no word closed and no sentence of
        his -- the compound's entries once filled answered 500 (TypeError: a set passed as a sentence's ref)."""
        for sentence in (F.OWNER, F.OWN):              # the pack's sentence, and one the pack does not hold
            for piece in ("تماس", "گرفتم"):
                d = self.look(piece, sentence=sentence, compound=CALL, closed="")
                self.assertEqual(d.get("state"), "ok", (sentence, piece, d))
                self.assertEqual([e["head"] for e in d["entries"]][:1], [CALL], (sentence, piece, d))

    def test_a_piece_in_a_sentence_of_his_with_its_ref(self):
        """The same tap with a sentence's ref (`mine`, the own-sentences lane): his link is asked by the ref, a string,
        and the compound still opens first."""
        import wordsentences
        asked = []
        with mock.patch.object(wordsentences, "filed_by_ref", lambda code, gloss, ref, text: asked.append(ref)):
            for piece in ("تماس", "گرفتم"):
                d = self.look(piece, sentence=F.OWN, compound=CALL, closed="", mine="own:d00db8d0")
                self.assertEqual(d.get("state"), "ok", (piece, d))
                self.assertEqual([e["head"] for e in d["entries"]][:1], [CALL], (piece, d))
        self.assertEqual(asked, ["own:d00db8d0", "own:d00db8d0"])

    def test_never_a_compound_that_is_not_in_the_sentence(self):
        res = lookup.look_up("fa", "گرفتم")
        heads = [h["headword"] for h in res["words"][0]["hits"]]
        self.assertIn(MEASURE, heads, "the fixture's bare cell: گرفتم alone is a form of اندازه گرفتن")
        self.assertNotIn(MEASURE, [h["headword"] for h in lookup.in_sentence("fa", res["words"][0]["hits"],
                                                                              F.OWNER, "گرفتم")])
        d = self.look("گرفتم")
        every = [e["head"] for e in d["entries"] + d["alone"]] + [a["entry"]["head"] for a in d["also"]]
        self.assertNotIn(MEASURE, every, d)
        # with no sentence at all (the dictionary's own search box), what it showed before
        d = wordspage.look_word("fa", "en", "گرفتم")
        self.assertIn(MEASURE, [e["head"] for e in d["entries"]], d)
        # and where اندازه stands beside it, the measure it is
        s = "من دیروز اندازه گرفتم."
        self.assertEqual([x["head"] for x in lookup.around("fa", s, s.index("گرفتم"))], [MEASURE])

    def test_a_sentence_of_ones_own_opens_the_compound_through_the_dictionary(self):
        for piece in ("تماس", "گرفتم"):
            d = self.look(piece, sentence=F.OWN, closed="")
            self.assertEqual([e["head"] for e in d["entries"]], [CALL], (piece, d))
            self.assertEqual(d["entries"][0]["pieces"], [[F.OWN.index("تماس"), 4], [F.OWN.index("گرفتم"), 5]])
            self.assertTrue(d["alone"], d)
            self.assertEqual(d["also"], [])

    def test_a_compound_the_pack_refused_opens_the_word_alone_first(self):
        row = self.sent(F.REFUSED, F.CARD)
        # (a pack with no row for it: one built before a0.8.11, or a compound the reading misses)
        c = sqlite3.connect(wordpack.path_for("fa", "en"))
        self.assertGreater(c.execute("DELETE FROM compound WHERE sent = ?", (row["id"],)).rowcount, 0)
        c.commit()
        c.close()
        d = self.look("تماس", sentence=F.REFUSED, read=True, closed=F.CARD)
        self.assertEqual([e["head"] for e in d["entries"]], ["تماس"], d)
        self.assertEqual([(a["with"], a["entry"]["head"]) for a in d["also"]], [("گرفتم", CALL)], d)

    def test_the_word_asked_stays_closed(self):
        d = self.look(F.CARD, closed=F.CARD)
        self.assertEqual(d["state"], "closed")
        # a compound one of whose pieces is the word asked is never offered before the answer
        s = "من سه ساعت پیش با شما تماس گرفتم."
        d = self.look("تماس", sentence=s, closed="گرفتن")
        self.assertNotIn(CALL, [e["head"] for e in d["entries"]], d)

    def test_a_device_with_no_dictionary_answers_from_its_pack(self):
        with mock.patch.object(lookup, "available", return_value=False):
            d = self.look("گرفتم", compound=CALL, closed=F.CARD)
            self.assertEqual([e["head"] for e in d["entries"]], [CALL])
            d = self.look("تماس", sentence=F.OWN)
            self.assertEqual([e["head"] for e in d["entries"]], ["تماس"], d)
            self.assertEqual(d["also"], [])

    def test_add_to_my_words_finds_the_compound(self):
        for text in (CALL, "تماس گرفتم"):
            got = wordstore.add_word("fa", "en", text)
            self.assertEqual([f["key"] for f in got["found"] if f["by"] == "word"], [CALL], (text, got))


class TheReaders(Built):
    """G: a book's and a video's reading help, the gloss editor's sidebar and the door after the answer read a chunk
    through serve.py _lookup_answer, which hands its sentence to lookup.in_context."""

    def test_a_chunk_in_its_sentence(self):
        for chunk in (F.OWNER, "تماس گرفتم.", "گرفتم"):
            r = lookup.look_up("fa", chunk)
            lookup.in_context("fa", r, chunk, F.OWNER)
            by = {w["word"].strip("."): w for w in r["words"]}
            g = by["گرفتم"]
            self.assertNotIn(MEASURE, [h["headword"] for h in g["hits"]], chunk)
            self.assertEqual([x["head"] for x in g.get("compounds") or []], [CALL], chunk)
            if "تماس" in by:
                self.assertEqual([x["head"] for x in by["تماس"].get("compounds") or []], [CALL], chunk)

    def test_no_sentence_no_change(self):
        r = lookup.look_up("fa", "گرفتم")
        lookup.in_context("fa", r, "گرفتم", "")
        self.assertIn(MEASURE, [h["headword"] for h in r["words"][0]["hits"]])
        self.assertNotIn("compounds", r["words"][0])

    def test_the_door(self):
        """serve.py's own door, as a reader asks it: with the sentence, and without (the search box)."""
        import serve
        h = serve.Handler.__new__(serve.Handler)
        with mock.patch.object(serve.corpus, "available", return_value=False):
            got = h._lookup_answer("fa", {"text": "تماس گرفتم.", "sentence": F.OWNER}, "en")
            w = {x["word"].strip("."): x for x in got["words"]}["گرفتم"]
            self.assertEqual([x["head"] for x in w["compounds"]], [CALL])
            self.assertNotIn(MEASURE, [x["headword"] for x in w["hits"]])
            got = h._lookup_answer("fa", {"text": "گرفتم"}, "en")
            self.assertIn(MEASURE, [x["headword"] for x in got["words"][0]["hits"]])


class German(Tree):
    """E1: a compound whose pieces stand apart, through the dictionary (anrufen: rufe … an)."""

    def test_rufe_an(self):
        from test_wordgen_compound import ANRUFEN_DICT
        make_dict(lookup.path_for("de"), ANRUFEN_DICT)
        s = "Ich rufe dich morgen früh wieder an."
        for at in (s.index("rufe"), s.rindex("an")):
            self.assertEqual([x["head"] for x in lookup.around("de", s, at)], ["anrufen"], at)
        self.assertEqual(lookup.around("de", s, s.index("dich")), [])


class Japanese(Tree):
    """H: an unspaced language has no compound table; where the page's cutter splits what the dictionary holds as one
    entry (電話 / を / かけ / た, 電話をかける), the dictionary's own segment around the tapped word is the entry."""

    def test_denwa_wo_kakeru(self):
        make_dict(lookup.path_for("ja"), [
            (1, "電話", "noun", "telephone", []), (2, "電話をかける", "verb", "to telephone", ["電話をかけた"]),
            (3, "かける", "verb", "to hang\nto call", ["かけた"]), (4, "彼", "pron", "he", []),
            (5, "を", "particle", "(marks the object)", []), (6, "は", "particle", "(marks the topic)", [])])
        s = "彼は電話をかけた。"
        for w in ("電話", "かけ", "を"):
            self.assertEqual([(x["head"], x["pieces"]) for x in lookup.around("ja", s, s.index(w), len(w))],
                             [("電話をかける", [[2, 6]])], w)
        self.assertEqual(lookup.around("ja", s, 0, 1), [])
        d = wordspage.look_word("ja", "en", "電話", sentence=s, at=2)
        self.assertEqual([e["head"] for e in d["entries"]], ["電話をかける"], d)
        self.assertEqual([e["head"] for e in d["alone"]], ["電話"], d)


if __name__ == "__main__":
    unittest.main()
