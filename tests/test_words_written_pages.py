# SPDX-License-Identifier: GPL-3.0-or-later
"""What the Words pages say of the written entries (a0.8.7, the UI review's lane ui-words; lib/wordspage.py helps,
dictionary_html, written_html), over views made by hand: no pack, no server.

    python3 -m unittest tests.test_words_written_pages
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths                             # noqa: E402,F401
import wordspage                         # noqa: E402
import writtensource                     # noqa: E402

DICT = {"entry": 1, "head": "کار", "sound": "", "pos": "noun", "parts": "", "said": "en", "words": [],
        "lines": [{"t": "work", "shown": "work", "tags": "", "stale": False, "mark": "", "own": False, "n": 0}]}
WROTE = {"head": "کار", "pos": "noun", "meaning": "job; task", "note": "a paid position", "labels": [], "n": 5,
         "mark": "this", "example": {"text": "من یک کار خوب پیدا کردم.", "trans": "I found a good job.", "ref": "x"}}


def view(entries, written):
    return {"key": "کار", "entries": entries, "notin": [], "pics_else": [], "source": "Wiktionary, by kaikki",
            "licence": "CC BY-SA 4.0", "written": written, "written_credit": writtensource.credit()}


def html(entries, written, page=False):
    return wordspage.dictionary_html(view(entries, written), "fa", "en", page=page)


class TheCredit(unittest.TestCase):
    def test_the_dictionary_is_credited_only_where_an_entry_of_its_is_shown(self):
        self.assertNotIn("data-wd-dicts-src", html([], [WROTE]))
        self.assertIn("data-wd-dicts-src", html([DICT], [WROTE]))
        # no written entry: as it always was, an entry shown or not
        self.assertIn("data-wd-dicts-src", html([], []))

    def test_short_in_the_exercise_whole_on_the_word_s_page(self):
        whole = wordspage.esc(writtensource.credit()["by"])
        self.assertIn(whole, html([DICT], [WROTE], page=True))
        h = html([DICT], [WROTE])
        self.assertNotIn(whole, h)
        self.assertIn("Written by an AI model and checked by a second", h)
        self.assertIn("GPL-3.0-or-later (part of Parseh)", h)
        self.assertIn('href="/licences/"', h)


class TheEntry(unittest.TestCase):
    def test_the_note_stands_by_its_meaning_before_the_mark(self):
        h = html([DICT], [WROTE], page=True)
        self.assertLess(h.index("a paid position"), h.index('data-wd-dl-mark="this"'))


class ThePairPage(unittest.TestCase):
    def test_it_says_how_many_words_they_brought(self):
        has = {"written": {"units": {"word": 1530, "compound-verb": 282, "phrase": 1}}}
        self.assertIn("1,813 words and expressions from the written entries (an AI model's, checked by another)",
                      wordspage.helps(has))
        self.assertIn("1 word or expression from the written entries (an AI model's, checked by another)",
                      wordspage.helps({"written": {"units": {"word": 1}}}))

    def test_nothing_where_they_brought_none(self):
        for has in ({}, {"written": {"entries": 3}}, {"written": {"units": {}}}, {"written": None}):
            self.assertFalse([x for x in wordspage.helps(has) if "written entries" in x], has)


if __name__ == "__main__":
    unittest.main()
