# SPDX-License-Identifier: GPL-3.0-or-later
"""A device's books brought up to the installed version (a0.8.7; lib/readerpass.py, lib/readerfiles.py).

    python3 -m unittest tests.test_app_readers

An app's update replaces Parseh's files and leaves every book's reader as the older version built it.  After the first
page, a device builds each such reader again, once, one at a time, the smallest book first; a reader takes the old one's
place only when it is whole.
"""
import builtins
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
import activity                 # noqa: E402
import inproc                   # noqa: E402
import syncbuilds               # noqa: E402
import version                  # noqa: E402

TEX2HTML = str(HERE.parent / "lib" / "tex2html.py")
FIXTURE = HERE / "fixtures" / "books"


def tree(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(Path(folder).rglob("*")) if p.is_file()}


def digests(folder):
    return {n: hashlib.sha256(b).hexdigest()[:12] for n, b in tree(folder).items()}


class Stopped(BaseException):
    """Android ended the process here."""


class ARealBuild(unittest.TestCase):
    """tex2html itself, on a book of several chapter files."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.book = self.tmp / "books" / "english" / "two"
        shutil.copytree(FIXTURE / "english" / "mini-en", self.book)
        one = (self.book / "ch1.tex").read_text(encoding="utf-8")
        for n in (2, 3):
            (self.book / ("ch%d.tex" % n)).write_text(re.sub(r"(\\chapopen\{)[^}]*", r"\g<1>%d" % n, one), encoding="utf-8")
        main = self.book / "main.tex"
        main.write_text(main.read_text().replace("\\input{ch1.tex}", "\\input{ch1.tex}\n\\input{ch2.tex}\n\\input{ch3.tex}"))

    def write(self, word):
        for n in (1, 2, 3):
            f = self.book / ("ch%d.tex" % n)
            f.write_text(f.read_text(encoding="utf-8").replace("wind", word).replace("Wind", word), encoding="utf-8")

    def build(self):
        with mock.patch.object(syncbuilds, "record"):
            return inproc.run_main(TEX2HTML, ["--book", str(self.book)])

    @property
    def reader(self):
        return self.book / "reader"

    def built(self):
        r = self.build()
        self.assertEqual(r.returncode, 0, r.stderr)
        return digests(self.reader)

    def test_a_build_stopped_while_it_writes_leaves_the_old_reader_whole(self):
        old = self.built()
        self.assertGreater(len(old), 2, "chapter files of their own: %s" % sorted(old))
        self.write("two")
        real, wrote = builtins.open, []

        def stop(path, mode="r", *a, **kw):
            if "w" in mode and str(path).endswith(".html"):
                if wrote:
                    raise Stopped()
                wrote.append(path)
            return real(path, mode, *a, **kw)
        with mock.patch("builtins.open", stop), self.assertRaises(Stopped):
            self.build()
        self.assertEqual(digests(self.reader), old)
        half, = [p for p in self.book.iterdir() if p.name.startswith(".reader-new")]
        self.assertNotEqual(self.built(), old, "and the next build is whole")
        self.assertTrue(half.exists(), "it may be a build still running")
        os.utime(half, (time.time() - 7200,) * 2)
        self.built()
        self.assertEqual([p.name for p in self.book.iterdir() if p.name.startswith(".reader-new")], [])

    def held(self, meta, names):
        """The page with the recordings there, then the one built where the device holds the book without them."""
        doc = json.loads((self.book / "book.json").read_text(encoding="utf-8"))
        (self.book / "book.json").write_text(json.dumps(dict(doc, **meta)), encoding="utf-8")
        (self.book / "audio").mkdir()
        for n in names:
            (self.book / n).write_bytes(b"sound " + n.encode())
        there = self.built()
        page = (self.reader / "index.html").read_text(encoding="utf-8")
        for n in names:
            self.assertIn("../" + n, page)
        without = {n: {"sha": hashlib.sha256((self.book / n).read_bytes()).hexdigest(), "size": 9} for n in names}
        for n in names:
            (self.book / n).unlink()
        return there, without

    def test_a_book_held_without_its_recording_keeps_its_player(self):
        there, without = self.held({"audio": "audio/n.mp3"}, ["audio/n.mp3"])
        (self.book / ".held-without.json").write_text(json.dumps({"format": 1, "files": without}))
        self.assertEqual(self.built(), there, "the page the computer builds: it plays once the recording is fetched")

    def test_a_book_recorded_in_parts_held_without_one(self):
        parts = ["audio/a.mp3", "audio/b.mp3"]
        there, without = self.held({"audio": None, "narrations": [
            {"id": "a", "audio": parts[0], "to": "1:1.2"}, {"id": "b", "audio": parts[1], "from": "2:1.1"}]}, parts)
        (self.book / ".held-without.json").write_text(json.dumps({"format": 1, "files": without}))
        self.assertEqual(self.built(), there)

    def test_a_recording_that_is_simply_gone_is_still_left_out(self):
        there, _without = self.held({"audio": "audio/n.mp3"}, ["audio/n.mp3"])
        self.assertNotEqual(self.built(), there)
        self.assertIn('class="noaudio"', (self.reader / "index.html").read_text(encoding="utf-8"))

    def test_a_build_the_apps_end_cut_is_made_again_at_the_next_start(self):
        import readerpass
        self.built()
        self.write("breeze")
        run = ("import os, sys; sys.path.insert(0, 'lib'); import readerfiles, tex2html; sys.argv = ['x', '--book', sys.argv[1]]; %s"
               "tex2html.main()")
        note = self.book / readerpass.NOTE
        for app, left in (("", False), ("android", True)):          # a computer keeps no such note
            env = dict(os.environ, PARSEH_APP=app)
            r = subprocess.run([sys.executable, "-c", run % "readerfiles.put = lambda *a: os._exit(9); ", str(self.book)], cwd=HERE.parent, env=env)
            self.assertEqual((r.returncode, note.exists()), (9, left), "ended as the page was to be written")
        self.assertNotIn(b"breeze", self.words(), "the reader is behind its text")
        self.assertTrue(readerpass.due(str(self.book)))

        def build(book, how=""):
            r = subprocess.run([sys.executable, "-c", run % how, book], cwd=HERE.parent, env=env, capture_output=True, text=True)
            return r.returncode, r.stderr
        with mock.patch.object(syncbuilds, "_ask_sync"):
            self.assertEqual(readerpass.run(str(self.tmp / "books"), build, lambda: "", tick=0.01), 1)
        self.assertIn(b"breeze", self.words())
        self.assertEqual((note.exists(), readerpass.due(str(self.book))), (False, False))
        # one that ends by itself, well or badly, leaves nothing
        self.assertEqual((build(str(self.book))[0], note.exists()), (0, False))
        self.assertEqual((build(str(self.book), "readerfiles.put = lambda *a: 1 / 0; ")[0], note.exists()), (1, False))

    def words(self):
        return b"".join(tree(self.reader).values())

    def test_a_reader_says_which_version_built_it(self):
        import readerfiles
        self.built()
        self.assertEqual(readerfiles.by(str(self.reader / "index.html")), version.VERSION)


class Moved(unittest.TestCase):
    """The move of a whole reader into its place, stopped anywhere, is finished at the next start."""

    def setUp(self):
        import readerfiles
        self.F = readerfiles
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.reader = self.tmp / "books" / "english" / "x" / "reader"
        self.reader.mkdir(parents=True)
        for n in ("index.html", "ch-1.html", "ch-2.html", "other.txt"):
            (self.reader / n).write_text("old " + n)
        self.new = [("index.html", "new index"), ("ch-1.html", "new one")]

    def test_stopped_at_every_move(self):
        real = os.replace
        for at in range(1, 5):
            self.setUp()
            count = []

            def replace(a, b):
                count.append(b)
                if len(count) == at:
                    raise Stopped()
                return real(a, b)
            with self.subTest(at=at), mock.patch.object(self.F.os, "replace", replace):
                with contextlib.suppress(Stopped):
                    self.F.put(str(self.reader), self.new, ["ch-2.html"])
            if at == 1:                             # not whole yet: the old one stays, and stays after the start
                self.F.finish_all([str(self.reader.parent)])
                self.assertEqual((self.reader / "index.html").read_text(), "old index.html")
                self.assertEqual((self.reader / "ch-1.html").read_text(), "old ch-1.html")
                continue
            self.F.finish_all([str(self.reader.parent)])
            self.assertEqual({k: v.decode() for k, v in tree(self.reader).items()},
                             {"index.html": "new index", "ch-1.html": "new one", "other.txt": "old other.txt"})
            self.assertEqual(sorted(p.name for p in self.reader.parent.iterdir()), [self.F.TURN, "reader"],
                             "and nothing aside")


    def test_another_build_of_the_book_finished_the_move(self):
        real = self.F._move

        def other_first(aside, out):
            real(aside, out)                        # the second build's `finish`, just before this one's own move
            real(aside, out)
        with mock.patch.object(self.F, "_move", other_first):
            self.F.put(str(self.reader), self.new, ["ch-2.html"])
        self.assertEqual((self.reader / "index.html").read_text(), "new index")


class ThePass(unittest.TestCase):
    """Which books, in what order, how often: the build itself is a stand-in here."""

    def setUp(self):
        import readerfiles
        import readerpass
        self.F, self.P = readerfiles, readerpass
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = self.tmp / "books"
        self.calls, self.fail, self.busy, self.requests = [], {}, [], []
        activity.clear()
        self.addCleanup(activity.clear)
        p = mock.patch.object(syncbuilds, "_ask_sync", lambda: self.requests.append(1))
        p.start()
        self.addCleanup(p.stop)

    def add(self, name, by="a0.0.1", size=10, reader=True):
        d = self.root / "english" / name
        (d / "reader").mkdir(parents=True)
        (d / "book.json").write_text(json.dumps({"title": name.title()}))
        (d / "main.tex").write_text("x" * size)
        if reader:
            self.page(d, by)
        return d

    def page(self, d, by):
        (d / "reader" / "index.html").write_text("<head>%s</head>" % (self.F.stamp(by) if by else ""))

    def by(self, name):
        return self.F.by(str(self.root / "english" / name / "reader" / "index.html"))

    def build(self, book):
        name = os.path.basename(book)
        self.calls.append(name)
        if callable(self.fail.get(name)):
            self.fail[name]()
        elif name in self.fail:
            return self.fail[name]
        self.page(Path(book), version.VERSION)
        syncbuilds._request_sync()                  # what a build's record does when it runs in this process
        return 0, ""

    def run_pass(self, **kw):
        kw.setdefault("busy", lambda: self.busy.pop(0) if self.busy else "")
        return self.P.run(str(self.root), build=self.build, tick=0.01, **kw)

    def test_old_ones_once_smallest_first(self):
        self.add("big", size=900)
        self.add("small", by=None, size=5)          # built before a reader said who built it
        self.add("middle", size=50)
        self.add("current", by=version.VERSION, size=1)
        self.add("unbuilt", size=100, reader=False)     # a device makes every book's (a0.8.11)
        self.run_pass()
        self.assertEqual(self.calls, ["small", "middle", "unbuilt", "big"])
        self.run_pass()
        self.assertEqual(self.calls, ["small", "middle", "unbuilt", "big"], "the next start has nothing to do")

    def test_closed_halfway_the_next_start_goes_on(self):
        self.add("a", size=1), self.add("b", size=2), self.add("c", size=3)

        def closed():
            raise Stopped()
        self.fail["b"] = closed
        with self.assertRaises(Stopped):
            self.run_pass()
        self.fail.clear()
        self.run_pass()
        self.assertEqual(self.calls, ["a", "b", "b", "c"])

    def test_a_failure_is_said_and_not_tried_at_every_start(self):
        d = self.add("bad", size=1)
        self.add("good", size=2)
        self.fail["bad"] = (1, "Traceback\nValueError: line 3 is not closed")
        old = tree(d / "reader")
        self.run_pass()
        self.assertEqual(tree(d / "reader"), old)
        told = [e for e in activity.snapshot()["finished"] if e["ok"] is False]
        self.assertEqual(len(told), 1)
        self.assertIn("Bad", told[0]["label"])
        self.assertIn("line 3 is not closed", told[0]["stage"])
        self.run_pass()
        self.assertEqual(self.calls, ["bad", "good"])
        note = json.loads((d / self.P.NOTE).read_text())
        self.assertEqual(note["by"], version.VERSION)
        self.assertIn("line 3 is not closed", note["why"])
        with mock.patch.object(version, "VERSION", "a9.9.9"):   # the next version tries again
            self.run_pass()
        self.assertEqual(self.calls, ["bad", "good", "bad", "good"])

    def test_a_failed_book_whose_text_changed_is_tried_again(self):
        d = self.add("bad")
        self.fail["bad"] = (1, "no")
        self.run_pass()
        (d / "main.tex").write_text("mended, and longer")
        self.fail.clear()
        self.run_pass()
        self.assertEqual(self.calls, ["bad", "bad"])
        self.assertFalse((d / self.P.NOTE).exists(), "a build that worked leaves no note")

    def test_a_build_that_stops_the_app_is_not_tried_for_ever(self):
        self.add("huge")

        def killed():
            raise Stopped()
        self.fail["huge"] = killed
        for _ in range(6):
            with contextlib.suppress(Stopped):
                self.run_pass()
        self.assertEqual(self.calls, ["huge"] * self.P.STARTS)

    def test_it_waits_while_other_work_runs_before_every_book(self):
        self.add("a", size=1), self.add("b", size=2)
        seen = []
        states = iter(["a sync", "a sync", "", "an import", ""])

        def busy():
            s = next(states)
            seen.append((s, list(self.calls)))
            return s
        self.run_pass(busy=busy)
        self.assertEqual(seen, [("a sync", []), ("a sync", []), ("", []), ("an import", ["a"]), ("", ["a"])])
        self.assertEqual(self.calls, ["a", "b"])

    def test_one_sync_request_when_it_is_over(self):
        for n in "abc":
            self.add(n)
        self.run_pass()
        self.assertEqual(self.requests, [1])
        self.run_pass()
        self.assertEqual(self.requests, [1], "nothing built, nothing asked")
        syncbuilds._request_sync()
        self.assertEqual(self.requests, [1, 1], "a build made later asks as before")

    def test_an_edit_during_the_pass_asks_at_once(self):
        self.add("a")

        def edited():
            t = threading.Thread(target=syncbuilds._request_sync)
            t.start()
            t.join()
            self.assertEqual(self.requests, [1])
        self.fail["a"] = edited
        self.run_pass()
        self.assertEqual(self.requests, [1, 1])

    def test_a_book_edited_before_its_turn_is_built_once(self):
        self.add("a", size=1)
        b = self.add("b", size=2)
        self.fail["a"] = lambda: self.page(b, version.VERSION)      # the edit's own build, while a is built
        self.run_pass()
        self.assertEqual(self.calls, ["a"])

    def test_said_only_when_it_takes_long(self):
        for n in "abc":
            self.add(n)
        seen = []

        def look():
            time.sleep(0.05)
            seen.append([(e["label"], e["stage"]) for e in activity.snapshot()["running"]])
        self.fail.update(a=look, b=look, c=look)
        self.run_pass(long_after=0.01)
        said = "Bringing your books up to this version"
        self.assertEqual(seen, [[(said, "%d of 3: %s" % (i, n))] for i, n in enumerate("ABC", 1)])
        self.assertEqual(activity.snapshot()["running"], [])
        seen.clear()
        activity.clear()
        for n in "abc":
            self.page(self.root / "english" / n, "a0.0.1")
        self.run_pass(long_after=60)
        self.assertEqual(seen, [[], [], []])
        self.assertEqual(activity.snapshot()["finished"], [])


class AtTheStart(unittest.TestCase):
    """serve.py: after the housekeeping, on a device only; what holds it."""

    @classmethod
    def setUpClass(cls):
        import serve
        cls.serve = serve

    def tidy(self, app):
        import synclog
        done, s = [], self.serve
        with mock.patch.object(synclog, "wait_for_page", lambda: done.append("page")), \
                mock.patch.object(s, "_lower_this_thread", lambda: done.append("lowered")), \
                mock.patch.object(s.prefs, "all_of", lambda **kw: {}), \
                mock.patch.object(s.filmdoor, "sweep", lambda: None), \
                mock.patch.object(s, "_repair_latex_cache", lambda: None), \
                mock.patch.object(s.make_index, "prune_reader_meta", lambda: done.append("tidied")), \
                mock.patch.object(s, "readers_up_to_date", lambda: done.append("readers")):
            t = threading.Thread(target=s.shelf_housekeeping, args=(app,))
            t.start()
            t.join(20)
        return done

    def test_last_of_all_on_a_device_never_on_a_computer(self):
        self.assertEqual(self.tidy(True), ["page", "lowered", "tidied", "readers"])
        self.assertEqual(self.tidy(False), ["page", "lowered", "tidied"])

    def test_what_holds_it(self):
        import workstate
        job = dict(what="job", phase="here", partner="", kind="build")
        for work, holds in (([], False), ([dict(what="sync", phase="taking", partner="p")], True), ([job], True),
                            ([dict(job, kind=self.serve.readerpass.KIND)], False),          # its own entry
                            ([dict(job, waiting=True)], False),                              # waits for a Wi-Fi, a person
                            ([dict(what="job", phase="sent", partner="p")], False)):         # done on another computer
            with self.subTest(work=work), mock.patch.object(workstate, "snapshot", lambda: {"work": work}):
                self.assertEqual(bool(self.serve._readers_wait()), holds)


if __name__ == "__main__":
    unittest.main()
