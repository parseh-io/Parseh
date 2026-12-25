# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7: lookup's tables made from a language's dictionary follow the file (the tests lane's cache audit, cases
lookup_NUQTA and lookup_TEXT_MARKED of tests/test_caches_see_a_changed_file.py, 12-25).  A dictionary fetched again
from Settings while the server runs is put in place with os.replace; the next read must see it."""
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import languages                                                 # noqa: E402
import lookup                                                    # noqa: E402


class Stamped(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.was = lookup.DICT_DIR
        lookup.DICT_DIR = self.tmp

    def tearDown(self):
        lookup.DICT_DIR = self.was
        shutil.rmtree(self.tmp, ignore_errors=True)

    def install(self, code, words):
        """dict/<code>.db with these headwords, built aside and put in place as getdict does."""
        dest = lookup.path_for(code)
        part = dest + ".part"
        c = lookup.create(part)
        c.execute("INSERT INTO meta VALUES ('format', ?)", (str(lookup.DB_FORMAT),))
        c.execute("INSERT INTO meta VALUES ('language', ?)", (code,))
        for i, w in enumerate(words, 1):
            c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (?,?,?,?,?)",
                      (i, w, "noun", "x", ""))
        c.commit()
        c.close()
        time.sleep(0.01)
        os.replace(part, dest)

    def test_lookup_NUQTA_the_nuqta_table_follows_a_dictionary_fetched_again(self):
        L = languages.get_or_default("hi")
        self.install("hi", ["घर"])
        self.assertEqual(lookup._nuqta_spellings(L), {})
        self.install("hi", ["घर", "ज़रा"])
        self.assertEqual(lookup._nuqta_spellings(L), {"जरा": ["ज़रा"]})

    def test_lookup_TEXT_MARKED_the_marked_spellings_follow_a_dictionary_fetched_again(self):
        L = languages.get_or_default("ar")
        drop = "[\u064b-\u0652]"
        self.install("ar", ["بيت"])
        self.assertEqual(lookup._marked_spellings(L, drop), {})
        self.install("ar", ["بيت", "كَتَبَ"])
        self.assertEqual(lookup._marked_spellings(L, drop), {"كتب": ["كَتَبَ"]})

    def test_an_unchanged_file_is_read_once(self):
        L = languages.get_or_default("hi")
        self.install("hi", ["ज़रा"])
        a = lookup._nuqta_spellings(L)
        self.assertIs(lookup._nuqta_spellings(L), a)


if __name__ == "__main__":
    unittest.main()
