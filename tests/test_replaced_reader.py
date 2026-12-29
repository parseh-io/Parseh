# SPDX-License-Identifier: GPL-3.0-or-later
"""A book brought in over the one that is here: what was made from the old text goes, hidden names too (a0.8.8).

The reader is thrown away with the text it was made from.  So is all that is written about it beside it: when it began
(.reader-turn), which source it was built from (.built-from.json), a try that failed (.reader-tried.json), and the
folder of a build that was stopped with every file whole (.reader-new-*), which the next start would move into place
over the new text.  None of them is in a book's download, and none is said to be kept."""
import io
import os
import shutil
import sys
import tempfile
import time
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "lib")]

import bundle  # noqa: E402
import readerfiles  # noqa: E402
import readerpass  # noqa: E402
import syncbuilds  # noqa: E402

ABOUT = (readerfiles.TURN, syncbuilds.SIDECAR, readerpass.NOTE, ".reader-key", ".build-key")


class Replaced(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.book = os.path.join(self.root, "books", "english", "mini-en")
        shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "books", "english", "mini-en"), self.book,
                        ignore=shutil.ignore_patterns("reader", ".*", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
        self.reader = os.path.join(self.book, "reader")
        readerfiles.put(self.reader, [("index.html", "the old text")])
        for name in ABOUT[1:]:
            with open(os.path.join(self.book, name), "w", encoding="utf-8") as fh:
                fh.write("{}")
        os.makedirs(os.path.join(self.book, ".agents", "skills"))       # the person's agent's: not made from the text
        with open(os.path.join(self.book, ".agents", "skills", "s.md"), "w", encoding="utf-8") as fh:
            fh.write("s")

    def hidden(self):
        return sorted(n for n in os.listdir(self.book) if n.startswith("."))

    def test_no_download_holds_them(self):
        for mode in ("text", "linked", "full"):
            data = bundle.pack_book(self.book, mode)[0]
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                self.assertEqual([n for n in z.namelist() if any(p.startswith(".") for p in n.split("/"))], [], mode)
                for name in ABOUT:
                    self.assertNotIn(name.encode(), z.read("parseh-bundle.json"), mode)

    def test_a_replaced_book_keeps_nothing_about_the_old_reader(self):
        answer = bundle.install(bundle.pack_book(self.book)[0], replace=True, root=self.root)
        self.assertEqual(self.hidden(), [".agents"])
        self.assertEqual(answer["kept"], [".agents"])
        self.assertFalse(os.path.exists(self.reader))
        said = [n for n in answer["notes"] if "thrown away" in n]
        self.assertEqual(len(said), 1, answer["notes"])
        self.assertTrue(said[0].startswith("reader came from the book that was here"), said[0])     # no hidden name

    def test_a_stopped_build_of_the_old_text_never_comes_back(self):
        real = readerfiles._move
        self.addCleanup(setattr, readerfiles, "_move", real)
        readerfiles._move = lambda aside, out: False                    # ended here, every file whole
        readerfiles.put(self.reader, [("index.html", "the old text, built again")], began=time.time_ns())
        readerfiles._move = real
        self.assertTrue([n for n in self.hidden() if n.startswith(readerfiles.ASIDE)])
        bundle.install(bundle.pack_book(self.book)[0], replace=True, root=self.root)
        readerfiles.finish(self.reader)                                 # the next start, the next build
        self.assertFalse(os.path.exists(self.reader), "the reader of the text that was replaced came back")


if __name__ == "__main__":
    unittest.main()
