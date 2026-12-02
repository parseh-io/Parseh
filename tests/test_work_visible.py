# SPDX-License-Identifier: GPL-3.0-or-later
"""Background work, visible (a0.7.3 P4; docs/app.md "keyed GET /__work"; lib/workstate.py).

    python3 -m unittest tests/test_work_visible.py

  * work on this install comes from the pages' own list of long work (workstate.LOCAL): each running entry is a
    `job` record with `phase: "here"`, `partner_name: "this device"`, its `stage`, bytes or items counted; finished
    entries, sent jobs and work waiting for a person are left out; the record goes when the work ends;
  * a waiting `/__work?after=` answers a change of the local work within LOCAL_TICK, and still waits when nothing
    changed;
  * a job a computer runs for this one: its record carries the computer's words (`stage`) and its count, or 0/0 with
    the stage named; the computer's side keeps what its runner counts and `jobs.state` hands it over;
  * serve.work_here(): the app mode's own tables (a backup being loaded, the analyzers being fetched, the packages,
    activity's list) and nothing at all with the mode off; the start's tidying is said only once it is long;
  * through the real server in the app mode: a file copied in from the device is in /__work while it arrives, with
    its bytes, a long poll hears its progress, and /__work is idle once it ended.
"""
import http.client
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in ("markdown/exlex", "markdown/app", "lib", "youtube/lib", "tests", "."):
    sys.path.insert(0, str(ROOT / p))

import activity                                                # noqa: E402
import synclog                                                 # noqa: E402
import workstate                                               # noqa: E402

TMP = Path(os.environ.get("HOME", "/tmp")) / ".cache" / "parseh-tests-tmp"


class LocalHook(object):
    """workstate.LOCAL replaced for one test, given back after."""

    def __init__(self, fn, tick=0.1):
        self.fn, self.tick = fn, tick

    def __enter__(self):
        self.was = (workstate.LOCAL, workstate.LOCAL_TICK)
        workstate.LOCAL, workstate.LOCAL_TICK = self.fn, self.tick
        return self

    def __exit__(self, *exc):
        workstate.LOCAL, workstate.LOCAL_TICK = self.was


class TheRecords(unittest.TestCase):
    def test_an_entry_becomes_a_record(self):
        e = activity.entry("r1", "upload", "Copying in a.zip (4 MB)", 1.0, done=10, total=40, stage="receiving")
        r = workstate.local_record(e)
        self.assertEqual((r["what"], r["phase"], r["partner"], r["partner_name"]), ("job", "here", "", "this device"))
        self.assertEqual((r["kind"], r["title"], r["stage"], r["id"]), ("upload", "Copying in a.zip (4 MB)",
                                                                       "receiving", "r1"))
        self.assertEqual((r["bytes_done"], r["bytes_total"], r["done"], r["total"]), (10, 40, 0, 0))
        items = workstate.local_record(activity.entry("r2", "install", "Getting the word analyzers", 1.0,
                                                      done=1, total=3, unit="items"))
        self.assertEqual((items["done"], items["total"], items["bytes_total"]), (1, 3, 0))
        unknown = workstate.local_record(activity.entry("r3", "build", "Rebuilding the reader of X", 1.0))
        self.assertEqual((unknown["done"], unknown["total"], unknown["bytes_total"], unknown["stage"]), (0, 0, 0, ""))
        over = workstate.local_record(activity.entry("r4", "install", "x", 1.0, done=9, total=3, unit="items"))
        self.assertEqual((over["done"], over["total"]), (3, 3), "never more done than in all")

    def test_what_is_left_out(self):
        entries = [activity.entry("a", "build", "Rebuilding the reader of A", 1.0, stage="tex2html"),
                   activity.entry("b", "build", "Built", 1.0, finished=2.0, ok=True),
                   activity.entry("job-1", "job", "A PDF — on Desk", 1.0),
                   dict(activity.entry("c", "narration", "Record it", 1.0), waits="person")]
        with LocalHook(lambda: entries):
            s = workstate.snapshot()
        mine = [w for w in s["work"] if w.get("phase") == "here"]
        self.assertEqual([w["id"] for w in mine], ["a"])
        self.assertTrue(s["busy"])
        self.assertEqual(mine[0]["stage"], "tex2html")

    def test_it_ends_idle(self):
        entries = [activity.entry("a", "build", "Rebuilding the reader of A", 1.0)]
        with LocalHook(lambda: list(entries)):
            self.assertTrue(workstate.snapshot()["busy"])
            entries.clear()
            s = workstate.snapshot()
        self.assertFalse(s["busy"])
        self.assertEqual(s["work"], [])

    def test_a_table_that_fails_is_no_work(self):
        def broken():
            raise RuntimeError("a table half written")
        with LocalHook(broken):
            self.assertFalse(workstate.snapshot()["busy"])


class TheLongPoll(unittest.TestCase):
    def test_a_change_here_is_heard_within_a_tick(self):
        entries = []
        with LocalHook(lambda: list(entries), tick=0.1):
            cursor = workstate.snapshot()["cursor"]
            got = {}

            def wait():
                t0 = time.monotonic()
                got["s"] = workstate.snapshot(cursor)
                got["took"] = time.monotonic() - t0
            t = threading.Thread(target=wait)
            t.start()
            time.sleep(0.3)
            self.assertTrue(t.is_alive(), "nothing changed: it still waits")
            entries.append(activity.entry("a", "lookup", "Getting the Persian dictionary", 1.0, done=5, total=50))
            t.join(5)
            self.assertFalse(t.is_alive())
        self.assertNotEqual(got["s"]["cursor"], cursor)
        self.assertLess(got["took"], 2.0)
        w = [w for w in got["s"]["work"] if w.get("phase") == "here"]
        self.assertEqual((w[0]["bytes_done"], w[0]["bytes_total"]), (5, 50))

    def test_progress_is_a_new_cursor(self):
        entries = [activity.entry("a", "lookup", "Getting the Persian dictionary", 1.0, done=5, total=50)]
        with LocalHook(lambda: [dict(e) for e in entries], tick=0.05):
            first = workstate.snapshot()
            entries[0]["done"] = 25
            second = workstate.snapshot(first["cursor"])
            self.assertNotEqual(first["cursor"], second["cursor"])
            self.assertEqual([w["bytes_done"] for w in second["work"] if w.get("phase") == "here"], [25])
            same = workstate.snapshot()
            self.assertEqual(same["cursor"], second["cursor"], "no change, no new cursor")


class SentJobs(unittest.TestCase):
    """The asker's record of a job on another computer, and the computer's own side."""

    def setUp(self):
        import syncjobs
        self.syncjobs = syncjobs
        self.tmp = Path(tempfile.mkdtemp(prefix="p4-jobs-", dir=str(TMP) if TMP.is_dir() else None))
        self.was_home = synclog.HOME
        synclog.HOME = str(self.tmp / "sync")
        os.makedirs(synclog.HOME)

    def tearDown(self):
        for key in [k for k in list(self.syncjobs._WORK) if k[0].startswith(str(self.tmp))]:
            self.syncjobs._WORK.pop(key).close()
        self.syncjobs._DOCS.pop(self.syncjobs._path(), None)
        synclog.HOME = self.was_home
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def records(self):
        return [w for w in workstate.snapshot()["work"] if w.get("what") == "job" and w.get("phase") == "job"]

    def test_stage_and_count_from_the_computer(self):
        rec = {"id": "j1", "kind": "latex-draw", "title": "The drawings of A", "state": "taken",
               "taken_by": "p-desk", "taken_by_name": "Desk"}
        self.syncjobs._job_work(rec)
        w = self.records()
        self.assertEqual(len(w), 1)
        self.assertEqual((w[0]["stage"], w[0]["done"], w[0]["total"], w[0]["partner_name"]),
                         ("taken by Desk", 0, 0, "Desk"), "before the computer said anything: indeterminate, named")
        rec.update(their_say="drawing 3 of 5…", progress=[2, 5])
        self.syncjobs._job_work(rec)
        w = self.records()
        self.assertEqual((w[0]["stage"], w[0]["done"], w[0]["total"]), ("drawing 3 of 5…", 2, 5))
        rec.update(their_say="building the PDF…", progress=None)
        self.syncjobs._job_work(rec)
        w = self.records()
        self.assertEqual((w[0]["stage"], w[0]["done"], w[0]["total"]), ("building the PDF…", 0, 0))
        rec.update(progress=[12.7, 190.4])                           # a transcription's seconds
        self.syncjobs._job_work(rec)
        self.assertEqual([(x["done"], x["total"]) for x in self.records()], [(12, 190)])
        rec.update(state="done")
        self.syncjobs._job_work(rec)
        self.assertEqual(self.records(), [], "it ends idle")

    def test_waiting_for_a_person_is_not_busy(self):
        rec = {"id": "j2", "kind": "record-transcribe", "title": "A video", "state": "taken",
               "taken_by": "p-desk", "taken_by_name": "Desk", "waits": "person"}
        self.syncjobs._job_work(rec)
        self.assertEqual(self.records(), [])

    def test_the_computer_keeps_what_its_runner_counts(self):
        sj = self.syncjobs
        seen = {}

        def runner(rec, say):
            say("drawing 1 of 3…", progress=[0, 3])
            seen["one"] = sj.op_state("p-phone", {"id": rec["id"]}, None)[0]
            say("drawing 2 of 3…", progress=[1, 3])
            seen["two"] = sj.op_state("p-phone", {"id": rec["id"]}, None)[0]
            say("checking…")
            seen["three"] = sj.op_state("p-phone", {"id": rec["id"]}, None)[0]
            return {}
        with sj._LOCK:
            sj._doc()["doing"]["j3"] = {"id": "j3", "kind": "p4-test", "state": "taken", "asked_by": "p-phone",
                                        "say": "starting…", "outputs": {}, "args": {}}
        import syncexchange
        with mock.patch.dict(sj.RUNNERS, {"p4-test": runner}), mock.patch.object(syncexchange, "request"):
            sj._work("j3")
        self.assertEqual((seen["one"]["say"], seen["one"]["progress"]), ("drawing 1 of 3…", [0, 3]))
        self.assertEqual(seen["two"]["progress"], [1, 3])
        self.assertIsNone(seen["three"]["progress"], "a step that does not count says so")
        self.assertEqual(sj.op_state("p-phone", {"id": "j3"}, None)[0]["state"], "done")


class TheAppsOwnTables(unittest.TestCase):
    """serve.work_here, in this process."""

    @classmethod
    def setUpClass(cls):
        import serve
        cls.serve = serve
        import appmode
        cls.appmode = appmode

    def setUp(self):
        activity.clear()

    def tearDown(self):
        activity.clear()

    def test_nothing_with_the_mode_off(self):
        tok = activity.begin("build", "Rebuilding the reader of A")
        with mock.patch.object(self.appmode, "on", return_value=False):
            self.assertEqual(self.serve.work_here(), [])
        activity.end(tok)

    def test_every_table_in_the_app_mode(self):
        import tasks
        tok = activity.begin("upload", "Copying in a.zip (3 MB)", total=3 << 20, stage="receiving")
        activity.progress(tok, done=1 << 20)
        fake = types.SimpleNamespace(job=lambda: {"state": "running", "items": ["udpipe", "farahidi", "starlang"],
                                                  "done": ["udpipe"], "now": "Farahidi", "started": 5.0})
        with mock.patch.object(self.appmode, "on", return_value=True), \
                mock.patch.dict(tasks._TASKS, {"0123456789abcdef": {
                    "id": "0123456789abcdef", "kind": "restore", "act": None, "state": "running",
                    "label": "Loading books.zip…", "line": "Loading books.zip…", "at": 3.0, "done": 0, "total": 1}}), \
                mock.patch.dict(sys.modules, {"getanalysis": fake}):
            entries = self.serve.work_here()
            with LocalHook(self.serve.work_here):
                s = workstate.snapshot()
        activity.end(tok)
        here = {w["kind"] + ":" + w["title"]: w for w in s["work"] if w.get("phase") == "here"}
        up = here["upload:Copying in a.zip (3 MB)"]
        self.assertEqual((up["bytes_done"], up["bytes_total"], up["stage"]), (1 << 20, 3 << 20, "receiving"))
        imp = here["restore:Loading books.zip…"]
        # a0.7.5: a backup load is a task of lib/tasks.py, listed by its id (it outlives a restart)
        self.assertEqual(imp["id"], "0123456789abcdef")
        an = here["install:Getting the word analyzers"]
        self.assertEqual((an["done"], an["total"], an["stage"]), (1, 3, "Farahidi"))
        self.assertTrue(all(e.get("finished") is None for e in entries))
        with mock.patch.object(self.appmode, "on", return_value=True), LocalHook(self.serve.work_here):
            self.assertFalse(workstate.snapshot()["busy"], "all ended: idle")

    def housekeeping(self, long_after, slow):
        serve = self.serve
        seen = []

        def step():
            time.sleep(slow)
            seen.append([dict(e) for e in activity.snapshot()["running"] if e["kind"] == "tidy"])
        import synclog as sl
        t = threading.Thread(target=serve.shelf_housekeeping, args=(True,))
        with mock.patch.object(serve, "HOUSEKEEPING_LONG", long_after), \
                mock.patch.object(sl, "wait_for_page", lambda: None), \
                mock.patch.object(serve.prefs, "all_of", lambda **kw: {}), \
                mock.patch.object(serve.filmdoor, "sweep", step), \
                mock.patch.object(serve, "_repair_latex_cache", step), \
                mock.patch.object(serve.make_index, "prune_reader_meta", step):
            t.start()
            t.join(20)
        self.assertFalse(t.is_alive())
        return seen

    def test_a_long_tidying_is_said(self):
        seen = self.housekeeping(0.05, 0.25)
        self.assertEqual([e["label"] for e in seen[0]], ["Tidying this device after the start"])
        self.assertEqual([e["stage"] for e in seen[0]], ["1 of 3: the films and sounds sent and never adopted"])
        self.assertEqual([e["stage"] for e in seen[2]], ["3 of 3: the counts kept for readers that are gone"])
        self.assertEqual([e for e in activity.snapshot()["running"] if e["kind"] == "tidy"], [], "and it ends")

    def test_a_short_tidying_is_not(self):
        seen = self.housekeeping(5.0, 0.0)
        self.assertEqual(seen, [[], [], []])
        self.assertEqual([e for e in activity.snapshot()["finished"] if e["kind"] == "tidy"], [])


class ThroughTheServer(unittest.TestCase):
    """The real server in the app mode (tests/appmode_harness.py): a file copied in from the device."""

    @classmethod
    def setUpClass(cls):
        from test_appmode import Booted, APP_ENV, KEY
        cls.KEY = KEY
        cls.app = Booted(APP_ENV, network={"lan": False, "vpn": False})

    @classmethod
    def tearDownClass(cls):
        cls.app.stop()

    def work(self, after=None):
        path = "/__work" + ("?after=" + after if after else "")
        code, data, _r = self.app.ask("GET", path, key=self.KEY)
        self.assertEqual(code, 200)
        return json.loads(data)

    def test_a_file_copied_in_is_work_while_it_arrives(self):
        total = 4 << 20
        s = socket.create_connection(("127.0.0.1", self.app.port), timeout=30)
        try:
            s.sendall(("POST /__add/file?name=big-book.zip HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n"
                       "Cookie: parseh_app_key=%s\r\nContent-Type: application/zip\r\nContent-Length: %d\r\n\r\n"
                       % (self.app.port, self.KEY, total)).encode("ascii"))
            s.sendall(b"\0" * (1 << 20))
            end, mine = time.time() + 20, []
            while time.time() < end and not mine:
                snap = self.work()
                mine = [w for w in snap["work"] if w.get("phase") == "here" and w.get("kind") == "upload"
                        and w.get("bytes_done")]
                time.sleep(0.1)
            self.assertTrue(mine, snap)
            w = mine[0]
            self.assertEqual((w["what"], w["partner_name"], w["bytes_total"]), ("job", "this device", total))
            self.assertIn("big-book.zip", w["title"])
            self.assertEqual(w["bytes_done"], 1 << 20, w)
            self.assertTrue(snap["busy"])
            # the shell's long poll hears the next piece arrive.  Other work may change the snapshot meanwhile --
            # the start's own steps after the bind are records too (a0.7.5 P2, serve.START_AFTER_BIND) -- so the
            # shell's loop is followed: each answer's cursor asked again, until the copy has moved on
            got = {}

            def follow(cursor):
                end = time.time() + 25
                while time.time() < end:
                    got["s"] = self.work(cursor)
                    up = [x for x in got["s"]["work"] if x.get("phase") == "here" and x.get("kind") == "upload"]
                    if up and up[0]["bytes_done"] > w["bytes_done"]:
                        return
                    cursor = got["s"]["cursor"]
            t = threading.Thread(target=follow, args=(snap["cursor"],))
            t.start()
            time.sleep(0.3)
            s.sendall(b"\0" * (2 << 20))
            t.join(30)
            later = [x for x in got["s"]["work"] if x.get("phase") == "here" and x.get("kind") == "upload"]
            self.assertTrue(later and later[0]["bytes_done"] > w["bytes_done"], got["s"])
        finally:
            s.close()                                              # cut short: the copy ends, failed
        end = time.time() + 20
        while time.time() < end:
            snap = self.work()
            if not snap["busy"]:
                break
            time.sleep(0.2)
        self.assertFalse(snap["busy"], snap)


if __name__ == "__main__":
    unittest.main()
