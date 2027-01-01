# SPDX-License-Identifier: GPL-3.0-or-later
"""What the Words pages say of the written entries (a0.8.7, the UI review's lane ui-words; lib/wordspage.py helps,
dictionary_html, written_html), over views made by hand: no pack, no server.

    python3 -m unittest tests.test_words_written_pages
"""
import unittest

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
        self.assertTrue(writtensource.credit()["short"])
        self.assertIn(wordspage.esc(writtensource.credit()["short"]), h)
        self.assertNotIn("GPL-3.0-or-later", h)                 # the readers' line, word for word (lib/written.js)
        self.assertIn("GPL-3.0-or-later (part of Parseh)", html([DICT], [WROTE], page=True))
        self.assertIn('href="/licences/"', h)


class TheEntry(unittest.TestCase):
    def test_the_note_stands_by_its_meaning_before_the_mark(self):
        h = html([DICT], [WROTE], page=True)
        self.assertLess(h.index("a paid position"), h.index('data-wd-dl-mark="this"'))

    def test_a_word_s_second_entry_stands_under_it_and_the_word_is_said_once(self):
        # a head asked once more keeps its first entry beside the new one (tools/written/bands.py --again)
        second = dict(WROTE, meaning="business; affair", note="", mark="", n=0)
        for page in (False, True):
            h = html([], [WROTE, second], page=page)
            self.assertEqual((h.count("data-wd-went>"), h.count('class="wd-dent-word"'), h.count('class="wd-dent-pos"')), (2, 1, 1))
            self.assertIn("job; task", h)
            self.assertIn("business; affair", h)
            h = html([], [WROTE, dict(second, pos="verb")], page=page)          # another part of speech is said
            self.assertEqual((h.count('class="wd-dent-word"'), h.count('class="wd-dent-pos"')), (1, 2))
            h = html([], [WROTE, dict(second, head="کارها")], page=page)        # and so is another word
            self.assertEqual(h.count('class="wd-dent-word"'), 2)


class AWordTheyBrought(unittest.TestCase):
    """No dictionary has it: said once, and its meaning's line says only where the meaning comes from."""

    def said(self, this):
        v = dict(view([], [WROTE]), word_written=True,
                 notin=[{"shown": "certainly", "n": 4, "this": this, "pics": [], "written": True}])
        return wordspage.dictionary_html(v, "fa", "en", page=not this)

    def test_not_in_the_dictionary_is_said_once(self):
        for this in (True, False):
            h = self.said(this)
            self.assertEqual(h.count("Not in the dictionary:"), 1, h)
            self.assertNotIn("also taught", h)
        self.assertIn("Its meaning, &ldquo;certainly&rdquo;, comes from 4 translated sentences, and a written entry "
                      "(AI model) names it.", self.said(False))
        self.assertIn("This card&rsquo;s meaning, &ldquo;certainly&rdquo;, comes from", self.said(True))

    def test_a_dictionary_s_word_is_said_as_before(self):
        v = dict(view([DICT], [WROTE]), notin=[{"shown": "job", "n": 5, "this": False, "pics": [], "written": True}])
        self.assertIn("Not in the dictionary: &ldquo;job&rdquo;, also taught, comes from 5 translated sentences",
                      wordspage.dictionary_html(v, "fa", "en"))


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
