# SPDX-License-Identifier: GPL-3.0-or-later
"""A PERSIAN PACK BUILT WITH NO DICTIONARY OF PERSIAN AND A BOOK ON THE SHELF (a0.8.7, the tests reworked).

    python3 -m unittest tests.test_words_no_dictionary_shelf

a0.8.5 and a0.8.6 were released with this build failing: the learner's chunks are read as the reader reads them
(wordpack._Builder.joined_words, the function-words brief C), and a verb's prefix or a plural's ending written apart
(«می کنم», «کتاب ها») was looked up in the dictionary's connection, which a build with no dictionary does not have.
The build ended "The last build failed: 'NoneType' object has no attribute 'execute'", with or without the analyzer.
Every other test of the chunks builds with a dictionary.  A build with no dictionary is a supported one (a pair that is
not thin never fetches it; a thin one built offline goes on without it): it reads the chunks as they are written.
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
from test_wordpack import FA, Tree                    # noqa: E402
import analyzer                                       # noqa: E402
import wordpack                                       # noqa: E402

PREFIX_APART = [(1, "من هر روز در خانه کار می کنم.", "I work at home every day.", True),
                (2, "او هر شب نامه می نویسد.", "He writes a letter every night.", True)]
ENDING_APART = [(1, "من کتاب ها را روی میز گذاشتم.", "I put the books on the table.", True),
                (2, "او خانه ها را دید.", "He saw the houses.", True)]


class NoDictionaryOfTheLanguage(Tree):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(analyzer, "available", lambda *_a, **_k: False)   # the fault is the analyzer's or not
        p.start()
        self.addCleanup(p.stop)
        self.corpus("fa", "en", FA)
        self.assertEqual(os.listdir(self.dirs["dict"]), [])

    def build_with_book(self, chunk):
        with mock.patch.object(wordpack, "shelf_items", lambda *_a, **_k: iter([("book", "b", "A book", chunk)])):
            c = self.build("fa", "en")
        self.assertGreater(c.execute("SELECT COUNT(*) FROM word").fetchone()[0], 0)
        return c

    def test_a_book_with_a_verb_prefix_written_apart_is_built(self):
        self.build_with_book(PREFIX_APART)

    def test_a_book_with_a_plural_ending_written_apart_is_built(self):
        self.build_with_book(ENDING_APART)


if __name__ == "__main__":
    unittest.main()
