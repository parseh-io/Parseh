# SPDX-License-Identifier: GPL-3.0-or-later
"""A SHELF IS SENT FROM ITS OWN FOLDER (a0.8.7, the tests reworked, stage 3).

serve.py translated every address against the checkout (Handler(directory=ROOT), and _AtRoot for a book's doors),
while books.BOOKS_DIR and the video folder may be pointed elsewhere -- a harness's tree, the tests' sandbox: the page
written on that shelf was answered 404 at /books/, a book's reader and its media were looked for in the checkout's
books/.  Now an address under /books/, /youtube/videos/ or /exercises/ is answered from the shelf's own folder.  A
real install, whose shelves are the checkout's, is unchanged (tests/smoke.py plainly; driven by hand both ways).
"""
import http.client
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for p in ("markdown/exlex", "markdown/app", "lib", "youtube/lib", "."):
    sys.path.insert(0, str(ROOT / p))
import network                                                 # noqa: E402

FIX = ROOT / "tests" / "fixtures"
READER = b"<!doctype html><title>a reader kept elsewhere</title>"
SOUND = b"ID3 a narration kept elsewhere"


class ElsewhereServed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import serve
        import books
        import prefs
        import prompts
        import ytpages
        cls.serve = serve
        cls._td = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"))
        tmp = Path(cls._td.name)
        cls.shelf, cls.videos = tmp / "elsewhere" / "books", tmp / "elsewhere" / "videos"
        book = cls.shelf / "english" / "mini-elsewhere"
        shutil.copytree(FIX / "books" / "english" / "mini-en", book, ignore=shutil.ignore_patterns("reader"))
        (book / "reader").mkdir()
        (book / "reader" / "index.html").write_bytes(READER)
        (book / "audio").mkdir()
        (book / "audio" / "voice.mp3").write_bytes(SOUND)
        vid = cls.videos / "chinese" / "zElsewhere01"
        shutil.copytree(FIX / "videos" / "chinese" / "zH8cN2hA6nZ", vid)
        cls.video_json = (vid / "video.json").read_bytes()
        cls.patches = [
            patch.object(serve.Handler, "log_request", lambda *a, **k: None),
            patch.object(books, "BOOKS_DIR", str(cls.shelf)),
            patch.object(ytpages, "VIDEOS", str(cls.videos)),
            patch.object(network, "STORE", str(tmp / "config" / "network.json")),
            patch.object(prompts, "STORE", str(tmp / "config" / "prompts.json")),
            patch.object(prefs, "STORE", str(tmp / "config" / "prefs.json")),
        ]
        for p in cls.patches:
            p.start()
        network._CACHE.update({"key": None, "doc": None})
        cls.srv = serve.Server(("127.0.0.1", 0), serve.Handler, None)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        for p in reversed(cls.patches):
            p.stop()
        network._CACHE.update({"key": None, "doc": None})
        cls._td.cleanup()

    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=120)
        c.request("GET", path)
        r = c.getresponse()
        body = r.read()
        c.close()
        return r.status, body

    def test_a_book_s_reader_and_its_media_come_from_the_shelf(self):
        self.assertEqual(self.get("/books/english/mini-elsewhere/reader/index.html"), (200, READER))
        self.assertEqual(self.get("/books/english/mini-elsewhere/audio/voice.mp3"), (200, SOUND))
        status, _ = self.get("/books/english/mini-elsewhere/reader/")
        self.assertEqual(status, 200)

    def test_a_book_s_doors_find_it_on_the_shelf(self):
        self.assertEqual(self.serve.book_dir("/books/english/mini-elsewhere"),
                         str(self.shelf / "english" / "mini-elsewhere"))
        self.assertEqual(self.serve.on_shelf(str(self.shelf / "english" / "mini-elsewhere")), "english/mini-elsewhere")
        self.assertIsNone(self.serve.book_dir("/books/english/%2e%2e%2f%2e%2e"), "no climb out of it")
        h = object.__new__(self.serve.Handler)
        h.directory = str(ROOT)
        h.path = "/books/english/mini-elsewhere/reader/__save"
        self.assertEqual(h._book_dir(), str(self.shelf / "english" / "mini-elsewhere"), "a reader's door finds its book")

    def test_the_books_page_is_written_and_sent_from_the_shelf(self):
        status, body = self.get("/books/")
        if status in (301, 302, 303):
            status, body = self.get("/books/")
        self.assertEqual(status, 200, body[:300])
        self.assertIn(b"mini-elsewhere", body)
        self.assertTrue((self.shelf / "index.html").is_file())

    def test_a_video_s_files_come_from_the_video_shelf(self):
        self.assertEqual(self.get("/youtube/videos/chinese/zElsewhere01/video.json"), (200, self.video_json))


class AHarnessOwnTree(unittest.TestCase):
    """A harness that serves a tree of its own (serve._AtRoot.directory) and leaves books.BOOKS_DIR alone: that tree's
    own books/ is the shelf, as it always was (test_clips, test_book_paths and a dozen more do so).  The first version
    of this change sent them to books.BOOKS_DIR instead -- caught by the whole full tier, 2026-12-24."""

    def test_its_own_books_are_the_shelf(self):
        import serve
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as td:
            book = Path(td) / "books" / "english" / "mini-own"
            shutil.copytree(FIX / "books" / "english" / "mini-en", book, ignore=shutil.ignore_patterns("reader"))
            with patch.object(serve._AtRoot, "directory", td):
                self.assertEqual(serve.book_dir("/books/english/mini-own"), str(book))
                self.assertEqual(serve.on_shelf(str(book)), "english/mini-own")
                self.assertEqual(serve.served_from(os.path.join(td, "books", "x")), os.path.join(td, "books", "x"))


if __name__ == "__main__":
    unittest.main()
