# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.3, the Words fixes of lane 2 (TODOs/PROMPT-a0.8.3-words-fixes.md): the exercise and its marking.

One class per entry of the evaluation's fixes.md, named by its key.  Each test fails on a0.8.2's code (532abf17) and
passes on this; where a rule has a constant, the test sets it both ways where that is cheap.  Packs are made by hand
(tests/words_fixture.py), dictionaries by lookup.create and INSERTs: no test reads a real pack or the network."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402
import lookup                                                  # noqa: E402
import translit                                                # noqa: E402
import wordgen                                                 # noqa: E402

LEARNING = {"state": {"state": "learning", "step": 0, "due": None}, "history": []}
MATURE = {"state": {"state": "review", "interval": 40, "ease": 2.5, "due": None, "reps": 6}, "history": []}


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordgen-a083-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def pack(self, maker, name="p.db", *a):
        c = maker(os.path.join(self.tmp, name), *a)
        self.addCleanup(c.close)
        return c


def dictionary(path, entries):
    """A dictionary file of lookup's schema: entries = [(headword, translit, pos, sense, [(form, note, roman)])]."""
    c = lookup.create(path)
    for i, (head, tr, pos, sense, forms) in enumerate(entries, 1):
        c.execute("INSERT INTO entry (id, headword, translit, pos, sense) VALUES (?,?,?,?,?)",
                  (i, head, tr, pos, sense))
        for form, note, roman in forms:
            c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (form, i, note, roman))
    c.commit()
    c.close()


# ---------------------------------------------------------------- 3 translit

class Translit(Tmp):
    """fixes.md 3 `translit`: (a) a form's romanisation from a later row where the first has none, and a form is the
    headword only when spelt so; (b) a gap in the sentence's line for a word reached by taking affixes off, and for a
    form the dictionary does not romanise; 私 alone read わたし."""

    def setUp(self):
        super().setUp()
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(lookup._CONNS.__dict__.clear)
        lookup._CONNS.__dict__.clear()
        dictionary(lookup.path_for("fa"), [
            ("بودن", "budan", "verb", "to be", [("بودن", "", ""), ("بودند", "", ""),
                                                ("بودند", "indicative, past, plural, third-person", "budand"),
                                                ("هستند", "present", "")]),
            ("کردن", "kardan", "verb", "to do", [("کردن", "", ""), ("کرد", "past, third-person", "kard")]),
            ("او", "u", "pron", "he, she", [("او", "", "")]),
            ("آنها", "ānhā", "pron", "they", [("آنها", "", "")]),
        ])

    def test_a_later_row_says_the_form_unless_its_register_is_refused(self):
        self.assertEqual(translit.form_sound("fa", ["", "budand"]), "budand")
        self.assertEqual(translit.form_sound("fa", ["", "bídihēd"]), "")        # Dari: refused, as before
        old = translit.RULE_FORM_SOUND_LATER_ROW
        self.addCleanup(setattr, translit, "RULE_FORM_SOUND_LATER_ROW", old)
        translit.RULE_FORM_SOUND_LATER_ROW = False
        self.assertEqual(translit.form_sound("fa", ["", "budand"]), "")

    def test_a_bare_row_does_not_make_a_form_its_headword(self):
        res = lookup.look_up("fa", "بودند")
        hit = res["words"][0]["hits"][0]
        self.assertEqual(hit["headword"], "بودن")
        self.assertEqual(hit["translit"], "budand")                              # a0.8.2: budan, "to be"

    def test_the_line_has_a_gap_for_a_peeled_word_and_an_unromanised_form(self):
        toks = wordgen.sentence_tokens("fa", "آنها نکرد هستند بودند")
        said = [tr for _a, _b, _r, tr in toks]
        self.assertEqual(said, ["ānhā", "", "", "budand"])                       # a0.8.2: ānhā kard budan budan
        for name in ("RULE_TRANSLIT_PEELED_GAP", "RULE_TRANSLIT_LEMMA_GAP"):
            old = getattr(wordgen, name)
            self.addCleanup(setattr, wordgen, name, old)
            setattr(wordgen, name, False)
        said = [tr for _a, _b, _r, tr in wordgen.sentence_tokens("fa", "آنها نکرد هستند بودند")]
        self.assertEqual(said, ["ānhā", "kard", "budan", "budand"])

    def test_watashi_alone(self):
        import words
        R = words.rules("ja")
        self.assertEqual((R.get("alone") or {}).get("私"), "わたし")
        fake = [["私", "わたくし", False, []], ["は", "は", False, []], ["私たち", "わたしたち", False, []]]
        with mock.patch.object(words, "_japanese_words", lambda text, R: [list(x) for x in fake]):
            self.assertEqual(words._japanese("私は私たち", R), [("私", "わたし"), ("は", ""), ("私たち", "わたしたち")])


if __name__ == "__main__":
    unittest.main()
