#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The Books page's stamp (a0.8.5, lib/make_index.py): what the page lists, in a few bytes.

    python3 -m unittest tests/test_shelf_stamp.py

lib/make_index.py run as a tool with PARSEH_BOOKS_DIR writes THAT shelf's page, never the checkout's; the page
carries the stamp of the shelf it lists; the stamp moves when a book comes or goes, when its book.json changes or
its reader is built, and not otherwise -- so the server writes the page only when the shelf changed.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "lib"))
import make_index  # noqa: E402

CHECKOUT_PAGE = os.path.join(REPO, "books", "index.html")


def digest(path):
    try:
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()
    except OSError:
        return None


class ShelfStamp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="shelf-stamp-")
        self.shelf = os.path.join(self.tmp, "books")
        self.before = digest(CHECKOUT_PAGE)
        for rel, title in (("english/one", "One"), ("persian/two", "Two")):
            self.book(rel, title)

    def tearDown(self):
        self.assertEqual(digest(CHECKOUT_PAGE), self.before, "the checkout's books/index.html is untouched")
        shutil.rmtree(self.tmp, ignore_errors=True)

    def book(self, rel, title):
        d = os.path.join(self.shelf, *rel.split("/"))
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "book.json"), "w") as fh:
            json.dump({"title": title, "lang": "en" if rel.startswith("english") else "fa"}, fh)
        return d

    def write(self):
        r = subprocess.run([sys.executable, os.path.join(REPO, "lib", "make_index.py")], cwd=REPO,
                           capture_output=True, text=True, env=dict(os.environ, PARSEH_BOOKS_DIR=self.shelf))
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.shelf, "index.html"), encoding="utf-8") as fh:
            return fh.read()

    def test_the_page_is_the_shelfs_own_and_carries_its_stamp(self):
        page = self.write()
        self.assertIn('href="english/one/reader/index.html"', page)
        self.assertIn('href="persian/two/reader/index.html"', page)
        self.assertIn('href="../lib/parseh.css"', page, "linked as the server answers it")
        self.assertEqual(make_index.page_stamp(os.path.join(self.shelf, "index.html")),
                         make_index.shelf_stamp(self.shelf))
        self.assertEqual([n for n in os.listdir(self.shelf) if n.startswith(".index-")], [], "no half-written page")

    def test_the_stamp_moves_with_the_shelf_and_only_with_it(self):
        self.write()
        s0 = make_index.shelf_stamp(self.shelf)
        self.assertEqual(make_index.shelf_stamp(self.shelf), s0, "the same shelf, the same stamp")
        self.write()
        self.assertEqual(make_index.shelf_stamp(self.shelf), s0, "writing the page does not move it")
        shutil.rmtree(os.path.join(self.shelf, "persian", "two"))
        s1 = make_index.shelf_stamp(self.shelf)
        self.assertNotEqual(s1, s0, "a book gone")
        self.book("persian/three", "Three")
        s2 = make_index.shelf_stamp(self.shelf)
        self.assertNotEqual(s2, s1, "a book come")
        reader = os.path.join(self.shelf, "persian", "three", "reader")
        os.makedirs(reader)
        with open(os.path.join(reader, "index.html"), "w") as fh:
            fh.write("<p>built</p>")
        s3 = make_index.shelf_stamp(self.shelf)
        self.assertNotEqual(s3, s2, "a reader built")
        later = time.time() + 5
        os.utime(os.path.join(self.shelf, "english", "one", "book.json"), (later, later))
        self.assertNotEqual(make_index.shelf_stamp(self.shelf), s3, "a book.json changed")
        os.makedirs(os.path.join(self.shelf, ".trash", "x"))
        with open(os.path.join(self.shelf, ".trash", "x", "book.json"), "w") as fh:
            fh.write("{}")
        s4 = make_index.shelf_stamp(self.shelf)
        self.assertEqual(make_index.shelf_stamp(self.shelf), s4)
        page = self.write()
        self.assertNotIn("persian/two/", page)
        self.assertIn("persian/three/", page)
        self.assertEqual(make_index.page_stamp(os.path.join(self.shelf, "index.html")), s4)

    def test_a_page_from_before_has_no_stamp(self):
        os.makedirs(self.shelf, exist_ok=True)
        with open(os.path.join(self.shelf, "index.html"), "w") as fh:
            fh.write("<!doctype html><title>Books</title>")
        self.assertIsNone(make_index.page_stamp(os.path.join(self.shelf, "index.html")))

    def test_a_videos_or_decks_shelf_has_a_stamp_of_its_own(self):
        """The mobile shelves of videos and decks, and the computer's pages of them, ask it when shown again."""
        root = os.path.join(self.tmp, "videos")

        def thing(rel, marker="video.json"):
            d = os.path.join(root, *rel.split("/"))
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, marker), "w") as fh:
                fh.write("{}")
            return d
        thing("english/aaa")
        thing("persian/bbb")
        os.makedirs(os.path.join(root, ".trash", "ccc"))
        os.makedirs(os.path.join(root, "english", "half"))           # no video.json: not a video
        s1 = make_index.dir_stamp(root, "video.json")
        self.assertRegex(s1, r"^[0-9a-f]{20}$")
        self.assertEqual(make_index.dir_stamp(root, "video.json"), s1, "stable")
        thing("english/ccc")
        s2 = make_index.dir_stamp(root, "video.json")
        self.assertNotEqual(s2, s1, "a video come")
        shutil.rmtree(os.path.join(root, "persian", "bbb"))
        self.assertNotEqual(make_index.dir_stamp(root, "video.json"), s2, "a video gone")
        self.assertEqual(make_index.dir_stamp(os.path.join(self.tmp, "none"), "deck.json"),
                         make_index.dir_stamp(os.path.join(self.tmp, "none2"), "deck.json"), "no shelf at all")


if __name__ == "__main__":
    unittest.main()
