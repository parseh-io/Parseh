# SPDX-License-Identifier: GPL-3.0-or-later
"""Finding things on a shelf (a0.7.3, P1; lib/shelffind.py, lib/languages.py find_fold, the studio's search): the
fold a search compares with, the markup every shelf gives lib/shelffind.js, and the studio library's search folded
the same way.  The pages driven, and the JavaScript fold held to this one: tests/shelffind.mjs.

    python3 -m unittest tests/test_shelffind.py
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for p in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(ROOT / p))

import languages  # noqa: E402
import shelffind  # noqa: E402

# (what is typed, what it must find) -- and the JavaScript fold must agree on each (tests/shelffind.mjs)
FINDS = [
    ("cafe creme", "Café crème"),
    ("CAFÉ", "café"),
    ("kis", "Yağmurlu bir kış"),
    ("iyi", "İYİ"),
    ("ёлка", "елка"),
    ("کتاب علی", "كتاب علي"),             # Persian letters typed, Arabic ones written
    ("كتاب", "کتاب"),                      # and the other way
    ("میخواهم", "می‌خواهم بروم"),          # no ZWNJ typed
    ("مدرسه", "مدرسة"),                    # ta marbuta
    ("ﻛﺘﺎﺏ", "کتاب"),                      # presentation forms
    ("اسلام", "إسلام"),
    ("كتب", "كَتَبَ"),                        # harakat
    ("123", "۱۲۳"),
    ("٤٥", "45"),
    ("οδος", "ΟΔΟΣ"),
    ("shalom", "Shalom"),
]
MISSES = [
    ("が", "か"),                          # the kana's voicing is no accent
    ("cats", "cat"),
]


class Fold(unittest.TestCase):
    def test_what_is_typed_finds_what_is_written(self):
        for typed, written in FINDS:
            self.assertTrue(languages.find_match(typed, written), (typed, written, languages.find_fold(typed),
                                                                    languages.find_fold(written)))

    def test_and_not_more(self):
        for typed, written in MISSES:
            self.assertFalse(languages.find_match(typed, written), (typed, written))

    def test_every_word_must_be_found(self):
        self.assertTrue(languages.find_match("street night", "Night shift Street Talk"))
        self.assertFalse(languages.find_match("street day", "Night shift Street Talk"))
        self.assertTrue(languages.find_match("   ", "anything"))

    def test_the_tags_fold_is_untouched(self):
        # find_fold is for a search box only: the stricter fold (slugs, tags, alignment) keeps its accents
        self.assertEqual(languages.fold("Café"), "café")


class Markup(unittest.TestCase):
    def test_an_item_carries_its_words_its_date_its_title(self):
        a = shelffind.item(["  Café\n crème ", "", None, "Persian"], "2026-01-02", "Café", 1234.5)
        self.assertIn(' data-find-item data-find="Café crème Persian"', a)
        self.assertIn('data-find-added="2026-01-02"', a)
        self.assertIn('data-find-title="Café"', a)
        self.assertIn('data-find-opened="1234"', a)
        self.assertIn('"', shelffind.item(['a "quoted" title']).split('data-find="')[1][-1])
        self.assertNotIn('"quoted"', shelffind.item(['a "quoted" title']))

    def test_a_head_and_a_bar(self):
        h = shelffind.head("fa", "persian-pod", "Persian Pod", last=True)
        self.assertIn('data-find-head="fa:persian-pod"', h)
        self.assertIn("data-find-last", h)
        chans = [{"slug": "a", "name": "A", "videos": [1, 2]}, {"slug": "a", "name": "A", "videos": [3]},
                 {"slug": "b", "name": "B", "videos": [4]}]
        rows = shelffind.channels(chans, lambda s: "/c/%s/" % s)
        self.assertEqual(rows, [{"slug": "a", "name": "A", "n": 3, "href": "/c/a/"},
                                {"slug": "b", "name": "B", "n": 1, "href": "/c/b/"}])
        b = shelffind.bar("videos", rows, "shut", "a")
        self.assertIn('data-shelf-find="videos"', b)
        self.assertIn('data-fold="shut"', b)
        self.assertIn('data-current="a"', b)
        self.assertIn('role="search"', b)


def _video(vid, channel, lang="en", added="2026-01-01", title=None, native=""):
    return {"_dir": "english/" + vid, "_lang": lang, "_segments": 3, "_glossed": 3, "_blank": 0, "_glossable": 3,
            "title": title or vid, "title_native": native, "channel": channel, "duration": "0:07", "added": added,
            "blurb": "a blurb about " + vid}


class Shelves(unittest.TestCase):
    CHANS = [{"slug": "far", "name": "Far channel", "lang": "en",
              "videos": [_video("a", "Far channel", added="2026-01-03", title="Café")]},
             {"slug": "near", "name": "Near", "lang": "fa",
              "videos": [_video("b", "Near", "fa", native="كتاب"), _video("c", "Near", "fa")]}]

    def pages(self, app):
        import mobile
        import ytpages
        with patch.object(mobile, "_app", lambda: app), patch.object(ytpages, "list_channels", lambda: self.CHANS), \
                patch.object(ytpages, "stats", lambda: {}, create=True):
            return {"m": mobile.videos_page(), "mc": mobile.channel_page("near"),
                    "yt": ytpages.index_page() if not app else "", "ytc": ytpages.channel_page("near") if not app else ""}

    def test_the_computers_videos_shelf(self):
        p = self.pages(False)
        yt = p["yt"]
        self.assertEqual(yt.count("data-find-item"), 3, "every video is on the index, under its channel")
        self.assertEqual(yt.count("data-find-head="), 2)
        self.assertIn('data-fold="shut"', yt)
        self.assertIn("/lib/shelffind.js", yt)
        self.assertIn("/lib/shelffind.css", yt)
        # a video's words: its titles, its channel, its language by both names, its blurb
        card = re.search(r'<a class="book in-chan"[^>]*data-find="([^"]*)"[^>]*href|data-find="([^"]*Café[^"]*)"', yt)
        words = card.group(1) or card.group(2)
        for w in ("Café", "Far channel", "English", "a blurb about a"):
            self.assertIn(w, words)
        self.assertLess(yt.index('data-find-head="en:far"'), yt.index('href="/youtube/v/a/"'))
        self.assertIn('data-current="near"', p["ytc"])
        self.assertEqual(p["ytc"].count("data-find-item"), 2)

    def test_the_devices_videos_shelf(self):
        off = self.pages(False)
        self.assertEqual(off["m"].count('class="m-book m-chancard"'), 2, "the channel cards stay")
        self.assertEqual(off["m"].count("data-find-item"), 3, "and each channel's videos follow, shut")
        self.assertIn('data-fold="shut"', off["m"])
        on = self.pages(True)
        self.assertIn('data-fold="open"', on["m"], "in the app the videos show under their headings, as before")
        self.assertEqual(on["m"].count("data-find-item"), 3)
        self.assertEqual(on["m"].count("data-find-head="), 2)
        for page in (off["mc"], on["mc"]):
            self.assertIn('data-current="near"', page)
            self.assertIn("/lib/shelffind.js", page)

    def test_the_books(self):
        import books
        import mobile
        fixtures = str(ROOT / "tests" / "fixtures" / "books")
        bs = [b for b in books.all_books(fixtures) if b.slug in ("mini-fa", "mini-tr")]
        with patch.object(books, "BOOKS_DIR", fixtures), \
                patch.object(mobile.make_index, "known_stats", lambda b: {"built": False}):
            cards = [mobile.book_card(b, {}) for b in bs]
        fa = [c for c in cards if "mini-fa" in c or "Farsi" in c][0]
        self.assertIn("data-find-item", fa)
        for w in ("Persian is Sugar", "Farsi shekar ast", "Persian", "فارسی"):
            self.assertIn(w, re.search(r'data-find="([^"]*)"', fa).group(1))


class StudioSearch(unittest.TestCase):
    def setUp(self):
        import store
        self.store = store
        self.tmp = tempfile.TemporaryDirectory()
        self.was = store.use_library(self.tmp.name)
        store.create("---\ntarget: en\ntitle: Café au lait\n---\n# Café au lait\n\nA line.\n")
        store.create("---\ntarget: fa\ntitle: كتاب های من\n---\n# كتاب های من\n\nیک خط.\n")

    def tearDown(self):
        self.store.use_library(self.was)
        self.tmp.cleanup()

    def titles(self, q, intext=False):
        return sorted(d["title"] for d in self.store.list_docs(q=q, intext=intext))

    def test_folded_as_the_shelves_are(self):
        self.assertEqual(self.titles("cafe"), ["Café au lait"])
        self.assertEqual(self.titles("au CAFE"), ["Café au lait"], "every word, in any order")
        self.assertEqual(self.titles("کتاب"), ["كتاب های من"], "Persian letters typed find Arabic ones written")
        self.assertEqual(self.titles("persian"), ["كتاب های من"], "a language by its name")
        self.assertEqual(self.titles("فارسی"), ["كتاب های من"], "and by its own")
        self.assertEqual(self.titles("یک خط"), [], "the text only when asked")
        self.assertEqual(self.titles("یک خط", intext=True), ["كتاب های من"])
        self.assertEqual(len(self.titles("")), 2)


if __name__ == "__main__":
    unittest.main()
