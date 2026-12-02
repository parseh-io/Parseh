# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/appadd.py, adding on the device (a0.7.1, lane 3B): a file copied in whole or not at all, looked at without
writing, installed by its token in a thread registered in /__activity; Keep both a book of its own (a new id, "(2)");
a task the server was stopped in answered by what is on the shelf; nothing with the app mode off.

Every store is pointed into a temporary tree (drafts.STORE, the root the server gives through HOOKS)."""
import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(ROOT / folder))

import activity  # noqa: E402
import appadd    # noqa: E402
import appmode   # noqa: E402
import bundle    # noqa: E402
import drafts    # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "books"


class H:
    """What receive reads of a request: its body and its query."""
    def __init__(self, body, name="x.zip", n=None):
        self.rfile = io.BytesIO(body)
        self.query = {"name": [name]}
        self._act = None


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="parseh-appadd-", dir=os.environ.get("TMPDIR") or None))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / "config").mkdir()
        self.root = self.tmp / "root"
        (self.root / "books").mkdir(parents=True)
        was = (drafts.STORE, dict(appadd.HOOKS))
        drafts.STORE = str(self.tmp / "config" / "drafts.json")
        appadd.HOOKS.clear()
        appadd.HOOKS.update(root=lambda: str(self.root), reader=lambda d: {"ok": True, "error": ""})
        self.addCleanup(lambda: (setattr(drafts, "STORE", was[0]), appadd.HOOKS.clear(), appadd.HOOKS.update(was[1])))
        self.assertTrue(appadd.where().startswith(str(self.tmp)), "the waiting copies are in the tree, beside the drafts")

    def bundle_of(self, folder, slug, mode="text"):
        src = self.tmp / "src" / "books" / folder / slug
        shutil.copytree(FIX / folder / slug, src, ignore=shutil.ignore_patterns("reader", "main.pdf", "*.aux", "*.log"))
        out = self.tmp / (slug + ".zip")
        bundle.pack_book(str(src), mode, to=str(out))
        return out.read_bytes()

    def copied_in(self, data, name="b.zip"):
        code, a = appadd.receive(H(data, name), len(data))
        self.assertEqual(code, 200, a)
        return a["token"]

    def wait(self, tid):
        for _ in range(400):
            t = appadd.task(tid)
            if t["state"] != "running":
                return t
            time.sleep(0.05)
        self.fail("the task did not end")


class CopiedIn(Base):
    def test_whole_or_not_at_all(self):
        token = self.copied_in(b"PK hello")
        self.assertEqual(appadd.held(token)["state"], "in")
        self.assertEqual(appadd.held(token)["bytes"], 8)
        h = H(b"short")
        with self.assertRaises(IOError) as e:
            appadd.receive(h, 100)                       # the body stops after 5 of 100 bytes: a phone went away
        self.assertIn("x.zip did not finish copying in", str(e.exception))
        self.assertIn("choose it again", str(e.exception))
        self.assertEqual([n for n in os.listdir(appadd.where()) if n.endswith(".part")], [], "the half copy thrown away")
        self.assertEqual(appadd.held("0" * 20)["state"], "gone")
        self.assertTrue(appadd.drop(token))
        self.assertEqual(appadd.held(token)["state"], "gone")

    def test_a_waiting_copy_nobody_came_back_to_goes_after_seven_days(self):
        token = self.copied_in(b"PK old")
        for p in appadd._paths(token):
            os.utime(p, (time.time() - 8 * 86400,) * 2)
        appadd.sweep()
        self.assertEqual(appadd.held(token)["state"], "gone")


class Looked(Base):
    def test_a_book_bundle_described_without_writing(self):
        token = self.copied_in(self.bundle_of("german", "mini-de"))
        before = sorted(p for p in self.root.rglob("*"))
        d = appadd.look(token, "book")
        self.assertEqual(sorted(p for p in self.root.rglob("*")), before, "looking writes nothing")
        self.assertTrue(d["ok"], d)
        self.assertEqual((d["kind"], d["slug"], d["language"]), ("book", "mini-de", "de"))
        self.assertEqual(d["audio_file"], "", "a book with no narration: no recording to attach (any shape reads alike)")
        self.assertTrue(d["title"] and d["chapters"] >= 1, d)
        self.assertTrue(d["fits"])
        self.assertIsNone(d["at"])
        v = appadd.look(token, "video")
        self.assertFalse(v["fits"])
        self.assertEqual(v["goes"], "/m/books/add/", "a book chosen in the videos' flow is sent to the books'")

    def test_what_is_not_a_zip(self):
        self.assertEqual(appadd.look(self.copied_in(b"# a note\n", "n.md"))["kind"], "md")
        junk = appadd.look(self.copied_in(b"not a zip at all", "x.bin"))
        self.assertFalse(junk["ok"])
        self.assertIn("is not a zip", junk["error"])
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("parseh-everything.json", "{}")
        self.assertEqual(appadd.look(self.copied_in(buf.getvalue()), "book")["goes"], "/m/settings/",
                         "a backup of everything is recognised and offered for restoring in Settings")


class Installed(Base):
    def test_keep_both_is_a_book_of_its_own(self):
        data = self.bundle_of("persian", "mini-fa")
        acts = []
        real = activity.begin
        activity.begin = lambda *a, **k: acts.append(a) or real(*a, **k)
        self.addCleanup(setattr, activity, "begin", real)
        t = self.wait(appadd.install(self.copied_in(data), "")["task"])
        self.assertEqual(t["state"], "done", t)
        self.assertTrue(acts and acts[0][0] == "install", "the work is on /__activity")
        first = json.loads((self.root / "books/persian/mini-fa/book.json").read_text(encoding="utf-8"))
        token = self.copied_in(data)
        d = appadd.look(token, "book")
        self.assertEqual(d["at"], "books/persian/mini-fa")
        t = self.wait(appadd.install(token, "both")["task"])
        self.assertEqual(t["state"], "done", t)
        self.assertEqual(t["result"]["dir"], "books/persian/mini-fa-2")
        second = json.loads((self.root / "books/persian/mini-fa-2/book.json").read_text(encoding="utf-8"))
        self.assertEqual(second["slug"], "mini-fa-2", "a new id")
        self.assertEqual(second["title"], first["title"] + " (2)", "its title marked (2) until renamed")
        self.assertEqual(json.loads((self.root / "books/persian/mini-fa/book.json").read_text(encoding="utf-8")), first,
                         "the first one untouched: never merged")
        # its own sync unit: a book's unit is its place (lib/syncunits.py, book:<folder>/<slug>)
        self.assertNotEqual(t["result"]["dir"], "books/persian/mini-fa")

    def test_a_file_asked_again_while_it_is_added_is_added_once(self):
        # a0.7.3: the device's add page opened again while a long book was still being added asked again, and each
        # ask unpacked it once more (seen by the Android app on a slow device: "Unpacking" 3 -> 10 in /__work)
        import threading
        data = self.bundle_of("persian", "mini-fa")
        hold, held = threading.Event(), threading.Event()
        was = appadd.HOOKS["reader"]
        appadd.HOOKS["reader"] = lambda d: (held.set(), hold.wait(20), was(d))[2]
        acts = []
        real = activity.begin
        activity.begin = lambda *a, **k: acts.append(a) or real(*a, **k)
        self.addCleanup(setattr, activity, "begin", real)
        token = self.copied_in(data)
        started = []

        def settle():
            # whatever the test found, its work ends inside its own tree: run before the tree is taken away (a
            # failed first run of this test let three held tasks finish into the checkout's books/ and config/)
            hold.set()
            for tid in started:
                for _ in range(400):
                    if (appadd.task(tid) or {}).get("state") != "running":
                        break
                    time.sleep(0.05)
        self.addCleanup(settle)
        first = appadd.install(token, "replace")["task"]
        started.append(first)
        self.assertTrue(held.wait(20), "the work reached its reader")
        again = [appadd.install(token, "replace")["task"] for _ in range(3)]
        started.extend(again)
        hold.set()
        self.assertEqual(again, [first] * 3, "asked again while it runs, the answer is the work already running")
        self.assertEqual(self.wait(first)["state"], "done")
        self.assertEqual(len([a for a in acts if a[0] == "install"]), 1, "unpacked once")
        self.assertEqual(sorted(p.name for p in (self.root / "books/persian").iterdir()), ["mini-fa"], "one book")
        # a0.7.5 (point 6): asked again once it has FINISHED (its file gone with it), the answer is that finished work,
        # never a refusal, and nothing is added twice
        self.assertEqual(appadd.held(token)["state"], "gone")
        self.assertEqual(appadd.install(token, "replace"), {"task": first, "finished": True})
        self.assertEqual(appadd.task(first)["state"], "done")
        self.assertEqual(len([a for a in acts if a[0] == "install"]), 1, "still unpacked once")
        # a0.7.5 (P4.7): and after a restart -- the memory empty, only the records on disk -- the same answer
        import tasks
        tasks._TASKS.clear()
        tasks._STATE["loaded"] = False
        tasks.load()
        rec = json.loads((Path(tasks.where()) / (first + ".json")).read_text())
        self.assertNotIn(token, json.dumps(rec), "the token itself is never written")
        self.assertEqual(appadd.install(token, "replace"), {"task": first, "finished": True})
        self.assertEqual(len([a for a in acts if a[0] == "install"]), 1, "not unpacked again after the restart")

    def test_dont_add_it_adds_nothing(self):
        data = self.bundle_of("persian", "mini-fa")
        self.wait(appadd.install(self.copied_in(data), "")["task"])
        token = self.copied_in(data)
        self.assertEqual(appadd.install(token, "skip"), {"skipped": True})
        self.assertFalse((self.root / "books/persian/mini-fa-2").exists())
        self.assertEqual(appadd.held(token)["state"], "gone", "the waiting copy goes with it")

    def test_as_name_refuses_a_name_taken_too(self):
        data = self.bundle_of("persian", "mini-fa")
        bundle.install(data, root=str(self.root))
        with self.assertRaises(bundle.BundleError):
            bundle.install(data, root=str(self.root), as_name="mini-fa")


class StoppedWhileRunning(Base):
    def record(self, expect, at):
        os.makedirs(os.path.join(appadd.where(), "tasks"), exist_ok=True)
        tid = "ab" * 8
        with open(os.path.join(appadd.where(), "tasks", tid + ".json"), "w", encoding="utf-8") as f:
            json.dump({"id": tid, "state": "running", "line": "Unpacking", "at": at, "expect": expect}, f)
        return tid

    def test_nothing_there_means_it_did_not_finish(self):
        t = appadd.task(self.record("books/german/mini-de", time.time()))
        self.assertEqual(t["state"], "failed")
        self.assertEqual(t["line"], "It did not finish; nothing was added.")

    def test_there_and_newer_means_it_did(self):
        at = time.time() - 5
        (self.root / "books/german/mini-de").mkdir(parents=True)
        t = appadd.task(self.record("books/german/mini-de", at))
        self.assertEqual(t["state"], "done")
        self.assertTrue(t["result"]["recovered"])
        self.assertIsNone(appadd.task("zz"), "an id that is no id")


class Facts(Base):
    def test_a_linked_books_times_and_the_file_it_expects(self):
        d = self.root / "books/french/mini-fr"
        shutil.copytree(FIX / "french/mini-fr", d, ignore=shutil.ignore_patterns("reader"))
        meta = json.loads((d / "book.json").read_text(encoding="utf-8"))
        meta["audio"] = "audio/conte.mp3"
        (d / "book.json").write_text(json.dumps(meta), encoding="utf-8")
        tex = sorted(d.glob("ch*.tex"))[0]
        tex.write_text("% @par 1.1 0.00 1.50 0.9 auto\n% @par 1.2 1.50 83.25 0.9 auto\n" + tex.read_text(encoding="utf-8"),
                       encoding="utf-8")
        import books
        was = books.BOOKS_DIR
        books.BOOKS_DIR = str(self.root / "books")
        self.addCleanup(setattr, books, "BOOKS_DIR", was)
        f = appadd.book_facts("french/mini-fr")
        self.assertEqual((f["audio_file"], f["audio_here"], f["last_time"]), ("conte.mp3", False, 83.25))
        self.assertEqual(f["door"], "/books/french/mini-fr/__narration/audio")
        with self.assertRaises(ValueError):
            appadd.book_facts("../etc")

    def test_the_languages_on_this_device_come_first(self):
        # review lane G (E3): /__add/languages says which languages this device's shelves hold, so the pages list
        # them first and the rest under "More languages"; a folder with nothing in it holds no language
        (self.root / "books/persian/a-book").mkdir(parents=True)
        (self.root / "books/persian/a-book/book.json").write_text('{"language": "fa"}', encoding="utf-8")
        (self.root / "books/japanese").mkdir(parents=True)
        vids = self.tmp / "videos"
        (vids / "english/v1").mkdir(parents=True)
        (vids / "english/v1/video.json").write_text('{"language": "en", "gloss": "it"}', encoding="utf-8")
        import ytpages
        was = ytpages.VIDEOS
        ytpages.VIDEOS = str(vids)
        self.addCleanup(setattr, ytpages, "VIDEOS", was)
        got = appadd.languages_list()
        self.assertEqual(got["here"], ["en", "fa"])
        self.assertEqual(got["gloss_here"], ["it"])
        codes = [x["code"] for x in got["languages"]]
        self.assertTrue(set(got["here"]) <= set(codes) and "ja" in codes)

    def test_no_page_with_the_app_mode_off(self):
        saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("PARSEH_APP")}
        def put_back():
            # the mode switched on below must not outlive this test: every suite after it would be in the app mode
            for k in [k for k in os.environ if k.startswith("PARSEH_APP")]:
                del os.environ[k]
            os.environ.update(saved)
            appmode.reload()
        self.addCleanup(put_back)
        appmode.reload()
        self.assertFalse(appmode.on())
        for path in appadd.PAGES:
            self.assertIsNone(appadd.page(path), path)
        os.environ.update({"PARSEH_APP": "android", "PARSEH_APP_KEY": "k" * 43})
        appmode.reload()
        html = appadd.page("/m/books/add/")
        self.assertIn('id="flow"', html)
        self.assertIn("/lib/addflow.js", html)
        self.assertNotIn("<header", html, "no bar the guide link would be put into")


if __name__ == "__main__":
    unittest.main()
