"""glossforms reads a dictionary as it is now, not as it was when a cache was filled.

A person fetches a dictionary again from Settings while the server runs, and a glossing job is a thread of that
server: a new dict/<code>.db is built aside and put in place with os.replace, as lib/getdict.py puts one.  The five
caches of glossforms that hold what was read from the file (_ENTRY_CACHE, _FORMS_CACHE, _FORMSET_CACHE, the
_own_senses and _fa_zwnj_headword lru caches) must answer from the new file.  The cases are the tests lane's
(tests/test_caches_see_a_changed_file.py, 3dbf1697: glossforms_*), here in this module's own words, plus the
renumbering case on its own: a rebuilt dictionary in which an entry id belongs to another word must never serve the
first word's forms.  And the other way: where the file did not change, a cache is not emptied.
"""
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import glossforms as G  # noqa: E402
import lookup  # noqa: E402


def install(code, entries):
    """dict/<code>.db as `entries` say, [(headword, pos, sense, [(form, note), ...])], ids from 1; built aside and
    os.replace'd in, as a fetch from Settings puts one."""
    dest = lookup.path_for(code)
    part = dest + ".part"
    if os.path.exists(part):
        os.unlink(part)
    c = sqlite3.connect(part)
    c.executescript(lookup.SCHEMA)
    for i, (h, pos, sense, forms) in enumerate(entries, 1):
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (?,?,?,?,'')", (i, h, pos, sense))
        c.executemany("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", [(f, i, n) for f, n in forms])
    c.commit()
    c.close()
    time.sleep(0.01)
    os.replace(part, dest)


def _empty():
    for d in (G._ENTRY_CACHE, G._FORMS_CACHE, G._FORMSET_CACHE):
        d.clear()
    G._own_senses_read.cache_clear()
    G._fa_zwnj_headword_read.cache_clear()


class AChangedDictionaryIsReadAgain(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="glossforms-fresh-")
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.tmp, True)
        _empty()
        self.addCleanup(_empty)

    def test_entries_of_a_word_added_by_the_new_file(self):
        install("it", [("cane", "noun", "dog", [])])
        self.assertEqual([tuple(r) for r in G._entries("it", "casa", "noun")], [])
        install("it", [("casa", "noun", "house", [])])
        self.assertEqual([tuple(r) for r in G._entries("it", "casa", "noun")], [(1, "")])

    def test_a_renumbered_id_never_serves_another_words_forms(self):
        install("it", [("cane", "noun", "dog", [("cani", "plural")])])
        self.assertEqual([tuple(r) for r in G._rows("it", 1)], [("cani", "plural")])
        install("it", [("casa", "noun", "house", [("case", "plural")])])      # a rebuild: id 1 is casa now
        got = [tuple(r) for r in G._rows("it", 1)]
        self.assertNotIn(("cani", "plural"), got)
        self.assertEqual(got, [("case", "plural")])

    def test_a_form_added_to_a_word(self):
        install("it", [("casa", "noun", "house", [("case", "plural")])])
        self.assertEqual(sorted(G._formset("it", "casa", "noun")), ["case"])
        install("it", [("casa", "noun", "house", [("case", "plural"), ("casette", "diminutive plural")])])
        self.assertEqual(sorted(G._formset("it", "casa", "noun")), ["case", "casette"])

    def test_own_senses_of_the_new_file(self):
        install("it", [("urlare", "verb", "to shout", [])])
        self.assertEqual(sorted(G._own_senses("it").get("shout")), ["urlare"])
        install("it", [("gridare", "verb", "to shout", [])])
        got = G._own_senses("it").get("shout")
        self.assertEqual(sorted(got), ["gridare"])

    def test_a_persian_headword_with_the_joiner_added(self):
        install("fa", [("خانه", "noun", "house", [])])
        self.assertIsNone(G._fa_zwnj_headword("میخواهم"))
        install("fa", [("خانه", "noun", "house", []), ("می\u200cخواهم", "verb", "I want", [])])
        self.assertEqual(G._fa_zwnj_headword("میخواهم"), "می\u200cخواهم")

    def test_another_languages_new_file_keeps_this_ones_reads(self):
        install("it", [("casa", "noun", "house", [("case", "plural")])])
        G._rows("it", 1)
        install("fa", [("خانه", "noun", "house", [])])
        G._entries("fa", "خانه", "noun")
        self.assertIn(("it", 1), G._FORMS_CACHE)

    def test_an_unchanged_file_keeps_its_cache(self):
        install("it", [("casa", "noun", "house", [("case", "plural")])])
        G._rows("it", 1)
        G._FORMS_CACHE[("it", 1)] = [("kept", "")]        # what the cache holds, not what the file says
        self.assertEqual([tuple(r) for r in G._rows("it", 1)], [("kept", "")])


if __name__ == "__main__":
    unittest.main()
