#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/glosspage.py: what Parseh chose for the words of one chunk, in its sentence (a0.8.7, workstream I, B).

The seam is a stand-in here (glossing.choose_at answers by the word under the span), so what is tested is the page's
side: the chunk found in its sentence, each word asked once, a unit of several pieces given once, a word nothing
settled left out, a video's line as plain text.  The real chooser is driven in tests/glossjob_pages.mjs."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

import glossing        # noqa: E402
import glosspage       # noqa: E402

EQ = {"من": "I", "کتاب": "book", "خواندم": "I read", "خانه": "house", "را": "", "برداشت": "picked up"}
SOUND = {"کتاب": "ketāb", "خواندم": "xāndam", "برداشت": "bardāšt"}


def fake_choose(code, gloss, sentence, span, variety=None, context=None, levels=None):
    """The word under span[0], or a phrasal unit `بر … داشت` when the sentence has `بر` and `داشت` apart."""
    fake_choose.calls.append((sentence, tuple(span)))
    fake_choose.contexts.append(context)
    s = span[0]
    if not sentence[s].isalnum():
        return None
    a = s
    while a > 0 and sentence[a - 1].isalnum():
        a -= 1
    b = s
    while b < len(sentence) and sentence[b].isalnum():
        b += 1
    word = sentence[a:b]
    pieces = [[a, b]]
    if word in ("بر", "داشت") and "بر " in sentence and "داشت" in sentence:
        x, y = sentence.index("بر "), sentence.index("داشت")
        pieces, word = [[x, x + 2], [y, y + 4]], "برداشت"
    eq = EQ.get(word, "")
    return {"span": [a, b], "unit": {"pieces": pieces, "kind": "word" if len(pieces) == 1 else "phrasal",
                                     "lemma": word},
            "lemma": word, "sense": {"id": 1, "definition": eq, "source": "bilingual"} if eq else None,
            "equivalent": eq, "explanation": "", "alts": [{"equivalent": "volume", "sense": 2, "votes": 1}] if word == "کتاب" else [],
            "endings": [{"name": "I, past"}] if word == "خواندم" else [], "sound": SOUND.get(word, ""),
            "voc": ("\\dw{%s}{%s} %s" % (word, SOUND.get(word, ""), eq)) if eq else "",
            "how": "a stand-in", "evidence": {}}


class Choices(unittest.TestCase):
    def setUp(self):
        self.was = glossing.choose_at
        fake_choose.calls = []
        fake_choose.contexts = []
        glossing.choose_at = fake_choose

    def tearDown(self):
        glossing.choose_at = self.was

    def test_the_chunk_in_its_sentence(self):
        sentence = "من کتاب را خواندم."
        got = glosspage.choices("fa", "en", sentence, "کتاب را خواندم", at=3)
        self.assertEqual([c["written"] for c in got], ["کتاب", "خواندم"], "را, which nothing settled, is left out")
        self.assertEqual(got[0]["span"], [0, 4], "spans are the chunk's own")
        self.assertEqual(got[0]["alts"], ["volume"])
        self.assertEqual(got[1]["endings"], ["I, past"])
        self.assertEqual(got[0]["voc"], "\\dw{کتاب}{ketāb} book")
        # every call asked of the whole sentence, never of the chunk alone
        self.assertTrue(all(c[0] == sentence for c in fake_choose.calls))
        # the words before the chunk are not asked about
        self.assertTrue(all(c[1][0] >= 3 for c in fake_choose.calls))

    def test_a_wrong_place_is_found_again(self):
        got = glosspage.choices("fa", "en", "من کتاب را خواندم.", "کتاب", at=99)
        self.assertEqual([c["written"] for c in got], ["کتاب"])

    def test_a_chunk_not_in_its_sentence_is_read_alone(self):
        got = glosspage.choices("fa", "en", "من به خانه رفتم.", "کتاب را خواندم")
        self.assertEqual([c["written"] for c in got], ["کتاب", "خواندم"])
        self.assertEqual(fake_choose.calls[0][0], "کتاب را خواندم")

    def test_a_unit_of_several_pieces_once(self):
        got = glosspage.choices("fa", "en", "او کتاب را بر داشت.", "کتاب را بر داشت")
        self.assertEqual([c["written"] for c in got], ["کتاب", "بر داشت"])
        self.assertTrue(got[1]["unit"]["several"])

    def test_nothing_known_draws_nothing(self):
        self.assertEqual(glosspage.choices("fa", "en", "را را.", "را را"), [])
        self.assertEqual(glosspage.choices("fa", "en", "", ""), [])
        self.assertEqual(glosspage.choices("fa", "en", "x " * 2000, "x"), [], "a pasted page is not read for a panel")

    def test_what_nothing_chose_is_not_shown(self):
        # the seam's faults seen on the real Persian set (a0.8.7, lane pages' first turn): بود given "to be (past)"
        # while its how line says nothing chose it; چای given the lemma چا and no meaning; a definition alone.
        # None of them is a choice: the bare look-up drawn below is the answer there
        real = fake_choose

        def faulty(code, gloss, sentence, span, **kw):
            w = real(code, gloss, sentence, span, **kw)
            if w and w["lemma"] == "کتاب":
                w["evidence"] = dict(w.get("evidence") or {}, chose="none")   # a meaning nothing chose
            if w and w["lemma"] == "خواندم":
                w.update(lemma="خوا", equivalent="", voc="")      # a lemma and no meaning (the definition kept)
            if w and w["lemma"] == "من":
                w["evidence"] = {"chose": "none"}                 # the evidence says nothing chose it
            return w
        faulty.calls = fake_choose.calls
        glossing.choose_at = faulty
        self.assertEqual(glosspage.choices("fa", "en", "من کتاب را خواندم.", "من کتاب را خواندم."), [])
        got = glosspage.choices("fa", "en", "او کتاب را بر داشت.", "کتاب را بر داشت")
        self.assertEqual([c["written"] for c in got], ["بر داشت"], "what was chosen still shows")

    def test_the_seam_says_nothing_chose_only_where_the_evidence_does(self):
        # the rule reads the evidence, not the how line's words: wherever the seam's own _word says "nothing in the
        # dictionaries", it has no meaning or its evidence says none chose it
        u = {"span": [0, 3], "lemma": "بود", "kind": "word", "words": ["بود"]}
        for chose in ("none", "sense", "first", "grammar"):
            w = glossing._word(u, None, [], chose, [], "VERB")
            if w["how"] == "nothing in the dictionaries":
                self.assertFalse(glosspage.chosen(w), (chose, w["how"], w["equivalent"], w["evidence"]["chose"]))
        self.assertTrue(glosspage.chosen({"equivalent": "was", "how": "an auxiliary", "evidence": {"chose": "first"}}))

    def test_a_unit_over_two_chunks_is_shown_once_from_either(self):
        # گردن … زد over a cut, seen on the real book: the unit's meaning goes on its first chunk, a piece in another
        # chunk is glossed there in its own form (glossing's `piece_of`); from either chunk the cloud shows the unit
        # once, says where its other piece is, and offers its line only on the chunk of the first piece
        sentence = "او کتاب را بر داشت."
        first = glosspage.choices("fa", "en", sentence, "کتاب را بر", 3)
        unit1 = [c for c in first if c["unit"]["several"]]
        self.assertEqual(len(unit1), 1, first)
        self.assertEqual(unit1[0]["after"], ["داشت"])
        self.assertEqual(unit1[0]["before"], [])
        self.assertTrue(unit1[0]["voc"], "its line on the chunk of its first piece")
        second = glosspage.choices("fa", "en", sentence, "داشت.", 14)
        self.assertEqual([c["written"] for c in second], ["بر داشت"], "the same unit, once")
        c = second[0]
        self.assertEqual(c["before"], ["بر"])
        self.assertEqual(c["voc"], "", "no second vocabulary line for it")
        self.assertIs(c["equivalent_here"], False)
        self.assertEqual(c["span"], [0, 4], "the part of the unit in this chunk")
        self.assertEqual(c["equivalent"], unit1[0]["equivalent"])

    def test_a_video_has_its_line_as_plain_text(self):
        got = glosspage.choices("fa", "en", "من کتاب را خواندم.", "کتاب", surface="video")
        self.assertEqual(got[0]["voc"], "کتاب ketāb book")
        book = glosspage.choices("fa", "en", "من کتاب را خواندم.", "کتاب")
        self.assertTrue(book[0]["voc"].startswith("\\dw{"), "a book's line is TeX, as its box holds it")
        self.assertEqual(book[0]["voc_shown"], "کتاب ketāb book", "and shown as a reader reads it")

    def test_the_answer(self):
        a = glosspage.answer("fa", "en", {"text": "کتاب", "sentence": "من کتاب را خواندم.", "at": 3})
        self.assertTrue(a["ok"])
        self.assertEqual(len(a["choices"]), 1)
        self.assertIsInstance(a["ms"], int)



class WordsTap(unittest.TestCase):
    """The Words door's tap (a0.8.7, J1): glosspage.for_word, the unit and its explanation for one tapped word."""
    def setUp(self):
        self.was = glossing.choose_at
        fake_choose.calls = []
        fake_choose.contexts = []
        glossing.choose_at = fake_choose

    def tearDown(self):
        glossing.choose_at = self.was

    def test_the_tapped_word_gives_its_unit_whole(self):
        sentence = "او کتاب را بر خانه داشت."
        at = sentence.index("داشت")
        got = glosspage.for_word("fa", "en", sentence, at, "داشت")
        self.assertEqual(got["written"], "بر … داشت", "the unit whole, from its second piece")
        self.assertEqual(got["equivalent"], "picked up")
        self.assertEqual(got["pieces"], [[sentence.index("بر "), sentence.index("بر ") + 2], [at, at + 4]])
        self.assertNotIn("voc", got, "the door fills no box")
        self.assertEqual(glosspage.for_word("fa", "en", "او بر داشت.", 6, "داشت")["written"], "بر داشت",
                         "pieces side by side are written as the sentence writes them")
        got = glosspage.for_word("fa", "en", "من کتاب را خواندم.", 11, "خواندم")
        self.assertEqual((got["equivalent"], got["endings"]), ("I read", ["I, past"]), "the ending named")

    def test_nothing_where_nothing_chose_or_the_exercise_hides_it(self):
        self.assertIsNone(glosspage.for_word("fa", "en", "من کتاب را خواندم.", 8, "را"), "nothing chose را")
        sentence = "او کتاب را بر خانه داشت."
        at = sentence.index("داشت")
        b = sentence.index("بر ")
        self.assertIsNone(glosspage.for_word("fa", "en", sentence, at, "داشت", hidden=[(b, b + 2)]),
                          "a unit touching the hidden word says nothing before the answer")
        self.assertIsNone(glosspage.for_word("fa", "en", "من کتاب را خواندم.", 3, "کتاب", closed="کتاب|book"),
                          "the asked word's own unit, closed")
        self.assertIsNotNone(glosspage.for_word("fa", "en", "من کتاب را خواندم.", 11, "خواندم", closed="کتاب|book"))

    def test_nothing_where_the_card_already_teaches_that_meaning(self):
        s = "من کتاب را خواندم."
        self.assertIsNone(glosspage.for_word("fa", "en", s, 3, "کتاب", card={"key": "کتاب|book", "trans": "book; volume"}))
        got = glosspage.for_word("fa", "en", s, 3, "کتاب", card={"key": "کتاب|tome", "trans": "tome"})
        self.assertEqual(got["equivalent"], "book", "another meaning of the card's word is said")
        self.assertIsNotNone(glosspage.for_word("fa", "en", s, 11, "خواندم", card={"key": "کتاب|book", "trans": "book"}))
        EQ["برداشت"] = "to pick up"
        try:
            self.assertIsNone(glosspage.for_word("fa", "en", "او بر داشت.", 6, "داشت",
                                                 card={"key": "برداشت|pick up", "trans": "pick up"}),
                              "a verb's 'to' is no other meaning")
        finally:
            EQ["برداشت"] = "picked up"

    def test_a_meaning_the_cloud_gives_already_is_said_once(self):
        c = glosspage.for_word("fa", "en", "من خانه را دیدم.", 3, "خانه")
        said = lambda entry, **more: glosspage.said_already(dict(c, **more), [entry] if entry else [])    # noqa: E731
        self.assertTrue(said({"head": "خانه", "meanings": ["house; home"]}), "its only meaning")
        self.assertTrue(said({"head": "خانه", "here": "house", "meanings": ["house", "household"]}), "the one it has here")
        self.assertFalse(said({"head": "خانه", "meanings": ["house", "household"]}), "of several the choice says which")
        self.assertFalse(said({"head": "خانه", "meanings": ["cell"]}), "another meaning")
        self.assertFalse(said({"head": "خان", "meanings": ["house"]}), "another word")
        self.assertFalse(said({"head": "خانه", "meanings": ["house"]}, endings=["his"]), "its ending is news")
        self.assertFalse(said({"head": "خانه", "meanings": ["house"]}, explanation="where one lives"), "so is an explanation")
        self.assertFalse(said(None), "an empty cloud")

    def test_the_sentences_translation_reaches_the_reading(self):
        # a name no dictionary has (هرمیون) is read as one only where the translation's names reach the reading
        s = "من کتاب را خواندم."
        glosspage.for_word("fa", "en", s, 3, "کتاب", translation="  I read the book.  ")
        self.assertTrue(fake_choose.contexts)
        self.assertTrue(all(c == {"translation": "I read the book."} for c in fake_choose.contexts),
                        fake_choose.contexts)
        fake_choose.contexts = []
        glosspage.for_word("fa", "en", s, 3, "کتاب", translation="   ")
        glosspage.for_word("fa", "en", s, 3, "کتاب")
        self.assertTrue(fake_choose.contexts and all(c is None for c in fake_choose.contexts),
                        "no translation, no context")
        fake_choose.contexts = []
        glosspage.answer("fa", "en", {"text": "کتاب", "sentence": s, "translation": "I read the book."})
        self.assertEqual(fake_choose.contexts[0], {"translation": "I read the book."}, "a page that sends one")

    def test_a_bad_place_gives_nothing(self):
        self.assertIsNone(glosspage.for_word("fa", "en", "من کتاب را خواندم.", None, "کتاب"))
        self.assertIsNone(glosspage.for_word("fa", "en", "", 0, "کتاب"))

if __name__ == "__main__":
    os.chdir(str(ROOT))
    unittest.main()
