#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The Books page a computer serves lists the books on its shelf, however they came or went (a0.8.5).

    python3 -m unittest tests/test_shelf_after_sync.py

Two REAL installs (tests/sync_harness.py: serve.py in its own tree, over TLS), paired through Settings ->
Devices, as tests/test_sync_builds_end_to_end.py starts them.  The page read is the one B SERVES at /books/ and the
file B's server wrote in its own tree (root/books/index.html): the harness turns every run of lib/make_index.py to
the tree, never the checkout's books/index.html.  Nothing is built: the books are plain folders with a book.json
and a main.tex, as a book made on A and sent before any build is.

  * a book made on A arrives on B with no build: on B's /books/, nothing pressed there;
  * deleted on A: off B's page with nothing pressed on B -- the FILE too, written by sync, before anybody asks;
  * B's delete box for it says "already deleted" (on A, by name), and B's own delete door answers that it was
    already gone, in words, and writes the page;
  * a book removed from B only is off B's page and on Settings -> Devices; B's box says it is on A only;
  * B's *Delete on every device* for that book deletes it on A, through sync;
  * an open page's question (/books/__glossing) says the shelf's stamp, the one a page just written carries.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_sync_pairing import Install  # noqa: E402
from test_sync_end_to_end import ask, until  # noqa: E402

THREE, FOUR = "english/three", "english/four"


def page(inst):
    return inst.post_get("/books/")


def on_disk(inst):
    try:
        with open(os.path.join(inst.tree, "root", "books", "index.html"), encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def stamp_of(html):
    m = re.search(r'<meta name="parseh-shelf" content="([0-9a-f]*)"', html)
    return m.group(1) if m else None


def lists(html, rel):
    return ('href="%s/reader/index.html"' % rel) in html


class ShelfAfterSync(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="shelf-after-sync-", dir=os.environ.get("TMPDIR"))
        cls.A = Install(cls.base, "A")
        cls.B = Install(cls.base, "B")
        try:
            cls.A.wait()
            cls.B.wait()
            st, offer = cls.A.dev("pair-start")
            assert st == 200, offer
            st, out = cls.B.dev("pair-enter", {"code": offer["said"], "address": "127.0.0.1:%d" % cls.A.port,
                                               "fingerprint": offer["fingerprint"]})
            assert st == 200, out
            cls.a_name = cls.B.dev("state")[1]["partners"][0]["name"]
        except Exception:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        for i in (getattr(cls, "A", None), getattr(cls, "B", None)):
            if i:
                i.stop()
        if os.environ.get("KEEP_SYNC_E2E"):
            print("trees kept in", cls.base)
        else:
            shutil.rmtree(cls.base, ignore_errors=True)

    def p(self, inst, rel, *more):
        return os.path.join(inst.tree, "root", "books", *rel.split("/"), *more)

    def make_on_A(self, rel, title):
        d = self.p(self.A, rel)
        os.makedirs(d)
        with open(os.path.join(d, "book.json"), "w") as fh:
            json.dump({"title": title, "lang": "en"}, fh)
        with open(os.path.join(d, "main.tex"), "w") as fh:
            fh.write("\\chapter{One}\nThe first text of %s.\n" % title)
        # a folder put there by hand: A's own page is asked (what a person opening the shelf does), which sees it
        self.assertTrue(lists(page(self.A), rel), "A's own page lists the book made there")
        self.A.dev("sync-now", {})

    def test_1_a_book_that_arrives_with_no_build_is_on_the_shelf(self):
        self.make_on_A(THREE, "Three little words")
        until("the book on B", lambda: os.path.isfile(self.p(self.B, THREE, "main.tex")))
        self.assertFalse(os.path.exists(self.p(self.B, THREE, "reader")), "it came with no build")
        until("the book in the file B's sync wrote", lambda: lists(on_disk(self.B), THREE))
        html = page(self.B)
        self.assertTrue(lists(html, THREE), "B's /books/ lists the book that arrived, nothing pressed on B")
        self.assertIn('class="book pending"', html, "its card says it is not built yet")

    def test_2_a_book_deleted_on_A_is_off_Bs_page_with_nothing_pressed(self):
        self.assertTrue(lists(page(self.B), THREE))
        st, out = ask(self.A, "POST", "/books/%s/__delete" % THREE, {})
        self.assertEqual(st, 200, out)
        until("the deletion on B", lambda: not os.path.exists(self.p(self.B, THREE)))
        # the FILE, written by sync: nobody has asked B's /books/ since the deletion arrived
        until("the book off the file B's sync wrote", lambda: not lists(on_disk(self.B), THREE))
        self.assertFalse(lists(page(self.B), THREE), "B's /books/ no longer lists it")

    def test_3_the_delete_box_and_the_door_for_a_book_already_deleted(self):
        st, j = ask(self.B, "POST", "/settings/api/devices/delete-choice", {"kind": "book", "id": THREE})
        self.assertEqual(st, 200, j)
        gone = j.get("gone") or {}
        self.assertEqual(gone.get("state"), "deleted", j)
        self.assertEqual(gone.get("by"), self.a_name, j)
        self.assertIn("already deleted on %s" % self.a_name, gone.get("said", ""))
        st, j = ask(self.B, "POST", "/books/%s/__delete" % THREE, {})
        self.assertEqual(st, 200, j)
        self.assertTrue(j.get("ok") and j.get("gone"), j)
        self.assertIn("already deleted on %s" % self.a_name, j.get("said", ""))
        self.assertTrue(j.get("index"), "the page is written")
        self.assertFalse(lists(on_disk(self.B), THREE))

    def test_4_a_book_removed_from_B_only(self):
        self.make_on_A(FOUR, "Four more")
        until("the second book on B", lambda: os.path.isfile(self.p(self.B, FOUR, "main.tex")))
        until("the second book on B's page", lambda: lists(page(self.B), FOUR))
        four = {"kind": "book", "id": FOUR}
        until("B may remove it here",
              lambda: ask(self.B, "POST", "/settings/api/devices/delete-choice", four)[1].get("here", {}).get("ok"))
        st, j = ask(self.B, "POST", "/settings/api/devices/remove-here", four)
        self.assertEqual(st, 200, j)
        self.assertFalse(os.path.exists(self.p(self.B, FOUR)))
        self.assertTrue(os.path.isdir(self.p(self.A, FOUR)), "A keeps it")
        until("the removed book off the file B wrote", lambda: not lists(on_disk(self.B), FOUR))
        self.assertFalse(lists(page(self.B), FOUR), "B's /books/ does not list it")
        st, ov = self.B.dev("overview")
        self.assertIn("book:" + FOUR, [e["unit"] for e in ov.get("elsewhere") or []], "Settings -> Devices lists it")
        st, j = ask(self.B, "POST", "/settings/api/devices/delete-choice", four)
        self.assertEqual((j.get("gone") or {}).get("state"), "elsewhere", j)
        self.assertEqual((j.get("gone") or {}).get("partners"), [self.a_name], j)

    def test_5_delete_on_every_device_from_B_deletes_it_on_A(self):
        st, j = ask(self.B, "POST", "/books/%s/__delete" % FOUR, {})
        self.assertEqual(st, 200, j)
        self.assertTrue(j.get("ok") and j.get("gone") and j.get("everywhere"), j)
        until("the deletion on A", lambda: not os.path.exists(self.p(self.A, FOUR)))
        until("A's page without it", lambda: not lists(on_disk(self.A), FOUR))
        self.assertFalse(lists(page(self.A), FOUR))
        st, ov = self.B.dev("overview")
        self.assertNotIn("book:" + FOUR, [e["unit"] for e in ov.get("elsewhere") or []],
                         "no longer listed as on A")
        time.sleep(3)                                     # a sync both ways since: nothing comes back to B
        self.assertFalse(os.path.exists(self.p(self.B, FOUR)))
        self.assertFalse(lists(page(self.B), FOUR))

    def test_6_an_open_page_learns_that_the_shelf_changed(self):
        html = page(self.B)
        st, j = ask(self.B, "GET", "/books/__glossing")
        self.assertEqual(st, 200, j)
        self.assertEqual(j.get("shelf"), stamp_of(html), "a page just served carries the shelf's stamp")
        self.make_on_A("english/five", "Five at last")
        until("the fifth book on B", lambda: os.path.isfile(self.p(self.B, "english/five", "main.tex")))
        until("B's answer says the shelf changed", lambda: ask(self.B, "GET", "/books/__glossing")[1].get("shelf")
              not in (None, stamp_of(html)))

    def test_7_a_deck_deleted_on_A_answers_already_deleted_on_B(self):
        st, j = ask(self.A, "POST", "/exercises/api/decks", {"name": "Seven words", "lang": "en"})
        self.assertEqual(st, 201, j)
        path = "%s/%s" % (j["deck"]["folder"], j["deck"]["slug"])
        self.A.dev("sync-now", {})
        deck_b = os.path.join(self.B.tree, "exercises", *path.split("/"), "deck.json")
        until("the deck on B", lambda: os.path.isfile(deck_b))
        st, j = ask(self.A, "DELETE", "/exercises/api/decks/" + path)
        self.assertEqual(st, 200, j)
        until("the deletion on B", lambda: not os.path.isfile(deck_b))
        # B's page still draws the card: its delete door is pressed for a deck that is gone
        st, j = ask(self.B, "DELETE", "/exercises/api/decks/" + path)
        self.assertEqual(st, 200, j)
        self.assertTrue(j.get("ok") and j.get("gone"), j)
        self.assertIn("already deleted on %s" % self.a_name, j.get("said", ""), j)
        # a deck nobody ever had is still not found
        st, j = ask(self.B, "DELETE", "/exercises/api/decks/%s/never-was" % path.split("/")[0])
        self.assertEqual(st, 404, j)


if __name__ == "__main__":
    unittest.main()
