# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/texts.py (a0.8.7, part B; docs/texts.md): the cut a text gets -- the same door a new book's draft cuts by --
and the sentence hash the store and the Dictionary door share."""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "lib")]

import draft    # noqa: E402
import texts    # noqa: E402


class Cut(unittest.TestCase):
    def test_paragraphs_and_sentences_are_the_drafts(self):
        t = "Sono qui. Tu dove sei?\n\nDomani vado a Roma."
        self.assertEqual(texts.split(t), [["Sono qui.", "Tu dove sei?"], ["Domani vado a Roma."]])

    def test_chunks_go_through_the_drafts_own_cut_by_sense_groups(self):
        seen = []

        def cut(texts_, code, how, variety=None):
            seen.append((list(texts_), code, how, variety))
            return [[t] for t in texts_]
        with mock.patch.object(draft, "_cut_all", cut):
            got = texts.chunks(["Sono qui."], "it")
            texts.chunks(["ازيك"], "ar", variety="egy")
        self.assertEqual(got, [["Sono qui."]])
        self.assertEqual(seen[0][1:], ("it", "phrase", None))
        self.assertEqual(seen[1][1:], ("ar", "phrase", "egy"), "a variety is cut by its own lists, as a book is")

    def test_a_real_cut_reproduces_the_sentence(self):
        s = "Domani mattina vado al mercato con mia sorella."
        got = texts.chunks([s], "it")[0]
        self.assertEqual(" ".join(got).split(), s.split())


class Hash(unittest.TestCase):
    def test_spaces_do_not_count_and_the_pair_does(self):
        a = texts.sentence_hash("fa", "en", "  سلام   دنیا ")
        self.assertEqual(a, texts.sentence_hash("fa", "en", "سلام دنیا"))
        self.assertEqual(len(a), 20)
        self.assertNotEqual(a, texts.sentence_hash("fa", "it", "سلام دنیا"))


if __name__ == "__main__":
    unittest.main()
