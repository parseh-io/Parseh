# SPDX-License-Identifier: GPL-3.0-or-later
"""The shelves in the app mode after the a0.7.1 review (lane F1; docs/app-ui.md "The independent review (a0.7.1)",
decisions 2 and 3): the bins of books and documents that Delete… on a shelf sends to and Settings puts back from,
the videos' shelf by channel, and a book that arrived without its reader.  With the app mode off nothing changes:
a document is deleted at once, the videos' shelf is channel cards, an unbuilt book's card is no button.

    python3 -m unittest tests/test_app_shelves_review.py
"""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class BookBin(unittest.TestCase):
    def setUp(self):
        import books
        self.books = books
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "books")
        os.makedirs(os.path.join(self.dir, "italian", "pezzo"))
        with open(os.path.join(self.dir, "italian", "pezzo", "book.json"), "w") as f:
            json.dump({"language": "it", "title": "Il pezzo di legno", "title_latin": "Il pezzo di legno"}, f)
        self.p = patch.object(books, "BOOKS_DIR", self.dir)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()

    def test_a_deleted_book_is_offered_and_put_back(self):
        self.books.trash_book(os.path.join(self.dir, "italian", "pezzo"))
        self.assertFalse(os.path.exists(os.path.join(self.dir, "italian", "pezzo")))
        got = self.books.list_trash()
        self.assertEqual([(t["slug"], t["title"], t["folder"], t["lang"], t["taken"]) for t in got],
                         [("pezzo", "Il pezzo di legno", "italian", "it", False)])
        back = self.books.restore_trash(got[0]["name"])
        self.assertEqual(back["dir"], "italian/pezzo")
        self.assertTrue(os.path.isfile(os.path.join(self.dir, "italian", "pezzo", "book.json")))
        self.assertEqual(self.books.list_trash(), [])

    def test_older_than_thirty_days_or_a_name_not_offered_is_refused(self):
        self.books.trash_book(os.path.join(self.dir, "italian", "pezzo"))
        import datetime
        later = datetime.datetime.now() + datetime.timedelta(days=31)
        self.assertEqual(self.books.list_trash(now=later), [])
        with self.assertRaises(KeyError):
            self.books.restore_trash(self.books.list_trash()[0]["name"], now=later)
        with self.assertRaises(KeyError):
            self.books.restore_trash("../../etc")

    def test_a_place_taken_again_is_refused_in_words(self):
        self.books.trash_book(os.path.join(self.dir, "italian", "pezzo"))
        os.makedirs(os.path.join(self.dir, "italian", "pezzo"))
        t = self.books.list_trash()[0]
        self.assertTrue(t["taken"])
        with self.assertRaises(KeyError) as e:
            self.books.restore_trash(t["name"])
        self.assertIn("same name", str(e.exception))


class DocumentBin(unittest.TestCase):
    def setUp(self):
        import store
        self.store = store
        self.tmp = tempfile.TemporaryDirectory()
        self.was = store.use_library(self.tmp.name)
        self.doc = store.create("---\nlang: en\ntitle: A note\n---\n# A note\n\nA line.\n")
        self.id = self.doc["id"]

    def tearDown(self):
        self.store.use_library(self.was)
        self.tmp.cleanup()

    def where(self):
        return [p for p in Path(self.tmp.name).glob("*/" + self.id) if p.is_dir()]

    def test_on_a_computer_a_document_is_deleted_at_once(self):
        with patch.object(self.store, "_app_mode", lambda: False):
            self.store.delete(self.id)
        self.assertEqual(self.where(), [])
        self.assertFalse((Path(self.tmp.name) / ".trash").exists())
        self.assertEqual(self.store.list_trash(), [])

    def test_on_a_device_it_goes_to_the_bin_and_comes_back(self):
        folder = self.where()[0].parent.name
        with patch.object(self.store, "_app_mode", lambda: True):
            self.store.delete(self.id)
        self.assertEqual(self.where(), [])
        got = self.store.list_trash()
        self.assertEqual([(t["id"], t["title"], t["folder"], t["taken"]) for t in got], [(self.id, "A note", folder, False)])
        self.assertNotIn(self.id, [d["id"] for d in self.store.list_docs()], "a document in the bin is off the library")
        back = self.store.restore_trash(got[0]["name"])
        self.assertEqual(back["id"], self.id)
        self.assertEqual([p.parent.name for p in self.where()], [folder], "back in its own language's folder")
        self.assertIn(self.id, [d["id"] for d in self.store.list_docs()])


def _video(vid, channel, lang="en"):
    return {"_dir": "english/" + vid, "_lang": lang, "_segments": 3, "_glossed": 3, "_blank": 0, "_glossable": 3,
            "title": vid, "channel": channel, "duration": "0:07"}


class VideosShelf(unittest.TestCase):
    CHANS = [{"slug": "far", "name": "Far channel", "lang": "en", "videos": [_video("a", "Far channel")]},
             {"slug": "unknown-channel", "name": "Unknown channel", "lang": "en", "videos": [_video("b", ""), _video("c", "")]}]

    def page(self, app):
        import mobile
        import ytpages
        with patch.object(mobile, "_app", lambda: app), patch.object(ytpages, "list_channels", lambda: self.CHANS), \
                patch.object(ytpages, "native_title", lambda m: m["title"]):
            return mobile.videos_page()

    def test_on_a_device_the_videos_under_their_channel(self):
        h = self.page(True)
        self.assertNotIn("m-chancard", h)
        self.assertEqual(h.count('class="m-book" href="/youtube/v/'), 3)
        self.assertIn('<a href="/m/videos/far/"', h, "the channel's heading leads to its own page")
        self.assertIn(">No channel<", h)
        self.assertNotIn("Unknown channel", h)
        # a heading by its role: the language chips take an <h*> for the heading of the cards after it
        self.assertNotIn("<h3", h)
        self.assertLess(h.index("Far channel"), h.index("No channel"), "the videos with no channel come last")
        self.assertIn('.m-chead', h, "the chips filter the channels' headings too")

    def test_on_a_computer_the_channel_cards_as_before(self):
        h = self.page(False)
        self.assertEqual(h.count('class="m-book m-chancard"'), 2)
        self.assertNotIn("m-chead", h)


class UnbuiltBook(unittest.TestCase):
    def card(self, app, owed=False):
        import books
        import mobile
        b = books.all_books(str(ROOT / "tests" / "fixtures" / "books"))
        b = [x for x in b if x.slug == "mini-it"][0]
        with patch.object(mobile, "_app", lambda: app), patch.object(mobile.readerpass, "owed", lambda d: owed), patch.object(mobile.make_index, "known_stats", lambda b: {"built": False}), \
                patch.object(books, "BOOKS_DIR", str(ROOT / "tests" / "fixtures" / "books")):
            import appframe
            with patch.object(appframe, "partner", lambda: "Desk computer"):
                return mobile.book_card(b)

    def test_on_a_device_the_card_is_a_button_naming_its_book(self):
        c = self.card(True)
        self.assertIn('data-unbuilt role="button" tabindex="0"', c)
        self.assertIn('data-book="italian/mini-it"', c)
        self.assertIn("This device could not make its reader. Desk computer may", c)

    def test_while_its_reader_is_made_it_says_so_and_can_be_chosen(self):
        c = self.card(True, owed=True)
        self.assertIn("being prepared", c)
        self.assertIn('data-book="italian/mini-it"', c)     # deleted, or looked for, as any other
        self.assertNotIn("data-unbuilt", c)

    def test_on_a_computer_it_is_no_button(self):
        c = self.card(False)
        self.assertNotIn("data-unbuilt", c)
        self.assertNotIn('role="button"', c)


if __name__ == "__main__":
    unittest.main()
