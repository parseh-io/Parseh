# SPDX-License-Identifier: GPL-3.0-or-later
"""TWO BUILDS OF ONE BOOK'S READER AT ONCE: the one that read the text last stands, whichever ends last (a0.8.8;
lib/readerfiles.py `put`).

    python3 -m unittest tests.test_reader_turns

An edit and a landing of glosses take turns on the book's lock (lib/pathlock.py); a build pressed on a page, an
alignment and build.sh do not: such a build reads the text, an edit is saved and its reader made, and the build ends
after it.  It put the older page back, and the edit was gone from the reader though not from the .tex.  Real builds in
processes of their own, the first held between its reading and its writing.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "lib"), str(ROOT / "tests")]
import bookbuild        # noqa: E402
import readerfiles      # noqa: E402
import stopping         # noqa: E402
import syncbuilds       # noqa: E402
import texwrite         # noqa: E402

PARSEH_TIER = "gate"
OLD, NEW = "glossa-vecchia", "glossa-nuova"          # in no page's own code

# tex2html as every way runs it; `hold`: it says when it has read the text, and writes once it may.  What it records for
# sync goes to `said`, never to this checkout's change log
BUILD = """
import os, sys, time
lib, book, hold, said = sys.argv[1:5]
sys.path.insert(0, lib)
import syncbuilds, tex2html
syncbuilds.record = lambda folder, parts=None, source=None: open(said, "a").write("%s %s\\n" % (hold or "free", parts))
syncbuilds.source_hash = lambda u: "h"
real = tex2html.T.parse_book
def held(*a, **k):
    got = real(*a, **k)
    if hold:
        open(hold + ".read", "w").close()
        end = time.monotonic() + 60
        while not os.path.exists(hold + ".go") and time.monotonic() < end:
            time.sleep(0.01)
    return got
tex2html.T.parse_book = held
sys.argv = ["tex2html.py", "--book", book]
tex2html.main()
"""


class Turns(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="parseh-turns-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.book = self.tmp / "books" / "italian" / "mini-it"
        shutil.copytree(ROOT / "tests" / "fixtures" / "books" / "italian" / "mini-it", self.book,
                        ignore=shutil.ignore_patterns("reader", ".*"))
        self.said = self.tmp / "said"

    def start(self, hold=""):
        p = subprocess.Popen([sys.executable, "-c", BUILD, str(ROOT / "lib"), str(self.book), hold, str(self.said)],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             env=dict(os.environ, PARSEH_BOOKS_DIR=str(self.tmp / "books")))
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        return p

    def over(self, p):
        out, _ = p.communicate(timeout=60)
        self.assertEqual(p.returncode, 0, out)

    def edit(self, word):
        """A chunk's gloss changed, and the reader made again, as the page's door does."""
        texwrite.edit_chunk(str(self.book / "ch1.tex"), 0, {"en": word})
        self.over(self.start())

    def page(self):
        return "".join(p.read_text(encoding="utf-8") for p in sorted((self.book / "reader").glob("*.html")))

    def held(self, name):
        hold = str(self.tmp / name)
        p = self.start(hold)
        end = time.monotonic() + 60
        while not os.path.exists(hold + ".read"):
            self.assertIsNone(p.poll())
            self.assertLess(time.monotonic(), end)
            time.sleep(0.01)
        return p, lambda: open(hold + ".go", "w").close()

    def test_a_build_overtaken_by_an_edit_does_not_put_the_older_page_back(self):
        self.edit(OLD)
        build, go = self.held("pressed")
        self.edit(NEW)
        go()
        self.over(build)
        self.assertIn(NEW, self.page(), "the edit saved while the build ran is in the reader")
        self.assertNotIn(OLD, self.page())
        self.assertEqual(self.said.read_text().split("\n")[:-1], ["free ['reader']"] * 2,
                         "and the one that lost says nothing of the reader to sync")
        self.assertEqual([p.name for p in self.book.iterdir() if p.name.startswith(readerfiles.ASIDE)], [])

    def test_the_build_that_read_last_stands_when_it_ends_last_too(self):
        self.edit(OLD)
        first, go_first = self.held("first")
        texwrite.edit_chunk(str(self.book / "ch1.tex"), 0, {"en": NEW})
        second, go_second = self.held("second")
        go_first()
        self.over(first)
        go_second()
        self.over(second)
        self.assertIn(NEW, self.page())
        self.assertNotIn(OLD, self.page())

    def test_a_clock_put_back_holds_no_build(self):
        self.edit(OLD)
        with open(self.book / readerfiles.TURN, "w") as fh:
            fh.write(str(time.time_ns() + 3600 * 10 ** 9))
        self.edit(NEW)
        self.assertIn(NEW, self.page())

    def test_a_partner_s_reader_does_not_lie_over_one_begun_since(self):
        self.edit(NEW)
        page = self.page()
        unit = mock.Mock(kind="book", where=str(self.book))
        theirs = self.tmp / "theirs"
        theirs.write_text("THEIRS")
        files = {"reader/index.html": "sha"}
        self.assertFalse(syncbuilds._write_part(unit, "reader", files, {"sha": str(theirs)}, began=1))
        self.assertEqual(self.page(), page)
        self.assertTrue(syncbuilds._write_part(unit, "reader", files, {"sha": str(theirs)}, began=time.time_ns()))
        self.assertEqual(self.page(), "THEIRS")


class ABuildAndAnEdit(unittest.TestCase):
    """The build of the PDF takes minutes, and the book is edited meanwhile (lib/bookbuild.py)."""

    def setUp(self):
        self.book = Path(tempfile.mkdtemp(prefix="parseh-turns-"))
        self.addCleanup(shutil.rmtree, self.book, True)
        (self.book / "book.json").write_text('{"title": "x", "language": "italian", "main": "main.tex"}')
        (self.book / "main.pdf").write_text("the last whole PDF")
        (self.book / "reader").mkdir()
        self.page = self.book / "reader" / "index.html"
        self.page.write_text("before the edit")

    def test_stopped_it_leaves_the_reader_the_edit_made(self):
        with self.assertRaises(stopping.Stopped), stopping.job(lambda: True), \
                stopping.whole(bookbuild._written(str(self.book), "pdf")):
            (self.book / "main.pdf").write_text("half")
            self.page.write_text("after the edit")
            raise stopping.Stopped("x")
        self.assertEqual((self.book / "main.pdf").read_text(), "the last whole PDF")
        self.assertEqual(self.page.read_text(), "after the edit")

    def recorded(self, edited):
        source, got = ["one"], []

        def runner(cmd, say):
            if edited:
                source[0] = "two"
            return 0
        with mock.patch.object(syncbuilds, "unit_of_dir", lambda d: "unit"), \
                mock.patch.object(syncbuilds, "source_hash", lambda u: source[0]), \
                mock.patch.object(syncbuilds, "record", lambda d, parts=None, source=None: got.append((parts, source))):
            bookbuild._build_job({"what": "pdf", "log": []}, [], runner, str(self.book))
        return got

    def test_its_pdf_is_recorded_as_made_from_the_text_it_began_with(self):
        self.assertEqual(self.recorded(edited=True), [(["pdf"], "one")], "the reader's own build says its own")
        self.assertEqual(self.recorded(edited=False), [(["reader", "pdf"], "one")])


if __name__ == "__main__":
    unittest.main()
