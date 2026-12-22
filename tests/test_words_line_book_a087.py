"""a0.8.7, the owner's word on the Words line ("Should the Words door's sound line use the new sound line built for books
and videos?" -- "Yes, use it"): wordgen.sentence_reading draws each word with glosssound's sound (words_sounds), the
pack's stored values first; the frame stays the Words line's own (a cloze's gap, the studied word, the popover)."""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))

import glosssound                                                # noqa: E402
import wordgen                                                   # noqa: E402

TEXT = "هری دستش را بالا برد"                                     # hari dast-aš rā bālā bord
TOKS = [(0, 3, "", "hari", None), (4, 8, "", "dastaš", None), (9, 11, "", "rā", None), (12, 16, "", "bālā", None),
        (17, 20, "", "bere", {"alts": [{"sound": "bord"}], "how": "first", "said": "the dictionary's first"})]
BOOK = {(17, 20): {"at": 17, "end": 20, "w": "برد", "sound": "bord", "how": "common",
                   "said": "the past of a common verb", "alts": [{"sound": "bord"}, {"sound": "bere"}]}}


class Wired(unittest.TestCase):
    def setUp(self):
        for name, value in (("sentence_tokens", lambda *a, **k: list(TOKS)),
                            ("line_facts", lambda *a, **k: {"sure": set(), "none": set(), "next": set(),
                                                            "choice": {}}),
                            ("mend_text", lambda code, text: text)):
            p = mock.patch.object(wordgen, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.calls = []

        def sounds(*a, **k):
            self.calls.append(a)
            return dict(BOOK)
        p = mock.patch.object(glosssound, "words_sounds", sounds)
        p.start()
        self.addCleanup(p.stop)

    def test_the_line_takes_the_books_sound(self):
        r = wordgen.sentence_reading("fa", TEXT)
        self.assertEqual(r["translit"], "hari dastaš rā bālā bord")
        last = r["translit_words"][-1]
        self.assertEqual(last["t"], "bord")
        self.assertIn("bere", [a["sound"] for a in last["alts"]])          # the line's own reading, in the popover
        self.assertNotIn("bord", [a["sound"] for a in last["alts"]])

    def test_off_the_line_as_it_was(self):
        with mock.patch.object(wordgen, "RULE_LINE_AS_A_BOOK", False):
            self.assertEqual(wordgen.sentence_reading("fa", TEXT)["translit"], "hari dastaš rā bālā bere")
        self.assertEqual(self.calls, [])

    def test_the_cloze_keeps_its_gap(self):
        r = wordgen.sentence_reading("fa", TEXT, blank=(17, 3))
        self.assertNotIn("bord", r["translit"])
        self.assertTrue(r["translit"].endswith(wordgen.BLANK_TRANSLIT))

    def test_the_studied_word_is_the_cards(self):
        r = wordgen.sentence_reading("fa", TEXT, studied=(17, 20, []))
        self.assertTrue(r["translit"].endswith("bere"))

    def test_the_pack_goes_to_the_book(self):
        wordgen.sentence_reading("fa", TEXT, readings={"x": 1}, ezafe={8}, choice={(0, 3): {}}, listed={"l": 1})
        code, text, readings, ezafe, choice, parse, listed = self.calls[0][:7]
        self.assertEqual((code, text, readings, ezafe, listed), ("fa", TEXT, {"x": 1}, {8}, {"l": 1}))

    def test_the_glossers_own_reading_is_not_asked_again(self):
        token = wordgen.GLOSS_LINE.set(True)
        try:
            r = wordgen.sentence_reading("fa", TEXT)
        finally:
            wordgen.GLOSS_LINE.reset(token)
        self.assertTrue(r["translit"].endswith("bere"))
        self.assertEqual(self.calls, [])


class Given(unittest.TestCase):
    def test_the_packs_values_reach_the_word_reader(self):
        seen = {}

        def chunk(code, text, chunks, **k):
            seen.update(k)
            return {"words": [{"at": 0, "end": 3, "sound": "hari"}]}
        with mock.patch.object(glosssound, "chunk_sounds", chunk):
            got = glosssound.words_sounds("fa", "هری", None, {4}, None, None, None, None, "Harry")
        self.assertEqual(got, {(0, 3): {"at": 0, "end": 3, "sound": "hari"}})
        self.assertEqual(seen["given"]["ezafe"], {4})
        self.assertEqual(seen["other"], "Harry")

    def test_japanese_and_chinese_keep_their_own(self):
        # Chinese: citation tones written, the tone changes in the spoken line (a0.8.5); Japanese: its kana
        with mock.patch.object(glosssound, "chunk_sounds", side_effect=AssertionError("not asked")):
            self.assertEqual(glosssound.words_sounds("zh", "我不去。"), {})
            self.assertEqual(glosssound.words_sounds("ja", "猫です。"), {})

    def test_a_language_in_latin_letters_has_none(self):
        self.assertEqual(glosssound.words_sounds("it", "la casa"), {})

    def test_given_is_read_before_the_pack(self):
        with mock.patch.object(glosssound.wordgen if hasattr(glosssound, "wordgen") else wordgen, "pack_readings",
                               side_effect=AssertionError("the pack is not read")):
            with mock.patch.object(wordgen, "_sentence_reading",
                                   return_value=({"translit": "", "translit_words": []}, [])):
                words, used = glosssound._line_words_read("fa", "هری", None, None, False, None,
                                                          given={"ezafe": {3}})
        self.assertTrue(used["pack"])


if __name__ == "__main__":
    unittest.main()
