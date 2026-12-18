# SPDX-License-Identifier: GPL-3.0-or-later
"""A book (or a video) that sync deleted leaves nothing on the disk once its kept copy goes (a0.8.5).

    python3 -m unittest tests/test_sync_build_left.py

A deletion that arrives by sync removes the book's own files (book.json, main.tex …: the unit's), and the one-day
store keeps them (lib/synckeep.py).  Its build is no unit's -- reader/, main.pdf, the LaTeX's own files -- so the
deletion leaves it in the folder, where nothing used to remove it ever.  It stays for the day, so a book put back
finds its build; when the kept copy goes, the rest of the folder goes with it.  Not when the book came back (put
back, or made again), nor while a note kept in it is still alive.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from synctree import SyncTree   # noqa: E402
import syncexchange             # noqa: E402
import synckeep                 # noqa: E402
import synclog                  # noqa: E402
import syncunits                # noqa: E402

UID = "book:english/three"
BOOK = "books/english/three"


class BuildLeftBehind(SyncTree):
    def book(self):
        self.w(BOOK + "/book.json", '{"title": "Three", "lang": "en"}')
        self.w(BOOK + "/main.tex", "\\chapter{One}\n")
        self.w(BOOK + "/reader/index.html", "<p>the reader</p>")       # the build: no unit's
        self.w(BOOK + "/main.pdf", "%PDF-1.5")
        self.w(BOOK + "/main.aux", "aux")
        synclog.scan()

    def deletion_arrives(self):
        """What the exchange does when a partner's deletion is taken: kept for a day, then the unit's files go."""
        e = synckeep.keep(UID, "deletion", partner="laptop")
        row = synclog.get(UID)
        info = {"deleted": True, "hash": None, "vv": dict(row["vv"], laptop=row["vv"].get("laptop", 0) + 5)}
        syncexchange._apply(syncunits.locate(UID), info, {}, "laptop")
        self.assertTrue(synclog.get(UID)["deleted"])
        self.assertFalse(os.path.exists(self.p(BOOK + "/book.json")), "the book's own files went")
        return e

    def test_the_build_stays_for_the_day_then_goes_with_the_kept_copy(self):
        self.book()
        e = self.deletion_arrives()
        self.assertTrue(os.path.isfile(self.p(BOOK + "/reader/index.html")), "within the day the build waits")
        self.assertEqual(synckeep.clean(now=e["at"] + 3600), 0)
        self.assertTrue(os.path.isdir(self.p(BOOK)))
        self.assertEqual(synckeep.clean(now=e["at"] + synckeep.KEEP_FOR + 1), 1)
        self.assertFalse(os.path.exists(self.p(BOOK)), "nothing of the deleted book is left on the disk: %s"
                         % (sorted(os.listdir(self.p(BOOK))) if os.path.isdir(self.p(BOOK)) else ""))
        self.assertTrue(os.path.isdir(self.p("books/english")), "its language folder stays")

    def test_a_book_put_back_keeps_its_folder_and_build(self):
        self.book()
        e = self.deletion_arrives()
        synckeep.put_back(e["id"])
        self.assertTrue(os.path.isfile(self.p(BOOK + "/book.json")))
        synckeep.clean(now=e["at"] + synckeep.KEEP_FOR + 1)
        self.assertTrue(os.path.isfile(self.p(BOOK + "/reader/index.html")), "the book came back: its build stays")

    def test_a_note_still_alive_keeps_the_folder(self):
        self.book()
        self.w(BOOK + "/markdown/notes/n1/meta.json", "{}")
        self.w(BOOK + "/markdown/notes/n1/source.md", "a note")
        synclog.scan()
        e = self.deletion_arrives()
        self.assertFalse(synclog.get("note:book/english/three/notes/n1")["deleted"])
        synckeep.clean(now=e["at"] + synckeep.KEEP_FOR + 1)
        self.assertTrue(os.path.isfile(self.p(BOOK + "/markdown/notes/n1/source.md")), "a live note is never removed")


    def test_a_video_deleted_by_sync_leaves_nothing_after_the_day(self):
        uid, v = "video:english/vvv", "youtube/videos/english/vvv"
        self.w(v + "/video.json", '{"id": "vvv"}')
        self.w(v + "/subs.json", "[]")
        self.w(v + "/waveform.json", "[1, 2]")                          # derived: no unit's
        self.w(v + "/parts/0.json", "{}")
        self.w(v + "/build/x.pdf", "%PDF")
        synclog.scan()
        e = synckeep.keep(uid, "deletion", partner="laptop")
        row = synclog.get(uid)
        syncexchange._apply(syncunits.locate(uid), {"deleted": True, "hash": None,
                                                    "vv": dict(row["vv"], laptop=row["vv"].get("laptop", 0) + 5)},
                            {}, "laptop")
        self.assertTrue(os.path.isfile(self.p(v + "/waveform.json")), "within the day what is derived waits")
        synckeep.clean(now=e["at"] + synckeep.KEEP_FOR + 1)
        self.assertFalse(os.path.exists(self.p(v)), "nothing of the deleted video is left on the disk: %s"
                         % (sorted(os.listdir(self.p(v))) if os.path.isdir(self.p(v)) else ""))


if __name__ == "__main__":
    unittest.main()
