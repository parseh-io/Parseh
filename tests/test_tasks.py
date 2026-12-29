# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/tasks.py, the one task registry (a0.7.5, P0).

    python3 -m unittest tests/test_tasks.py

  * a task is written at each change and read back after a restart; keys that begin with "_" never reach the disk;
  * at a start, a record left running is resumed by the resumer its recipe names (`resumed: true`, the same id), or
    closed: done when what it was to make is there and newer ("recovered"), else `stopped` with a sentence;
  * a task waits (`waiting`, its reason) until it is woken by that reason or by its id; /__work/pending says
    whether anything waits to resume and whether only an unmetered network will do;
  * the sweep takes records that ended more than KEEP_DAYS ago, never a live one;
  * /__work (lib/workstate.py) lists a task left open from its first answer after a start, once, by its id;
  * through the real server in the app mode: a record left running with nothing to resume it is closed at the start,
    and GET /__work/pending answers at once.

Every store is pointed into a temporary tree (tasks.STORE, drafts.STORE, tasks.ROOT).
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]

import activity                                                # noqa: E402
import drafts                                                  # noqa: E402
import tasks                                                   # noqa: E402
import workstate                                               # noqa: E402

TID = "0123456789abcdef"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="parseh-tasks-", dir=os.environ.get("TMPDIR") or None))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / "config").mkdir()
        (self.tmp / "root").mkdir()
        self.dir = self.tmp / "config" / "tasks"
        was = (tasks.STORE, tasks.ROOT, drafts.STORE, dict(tasks._TASKS), dict(tasks._RESUMERS), dict(tasks._STATE),
               workstate.LOCAL)
        tasks.STORE, tasks.ROOT = None, lambda: str(self.tmp / "root")
        drafts.STORE = str(self.tmp / "config" / "drafts.json")
        tasks._TASKS.clear()
        tasks._STATE["loaded"] = False
        workstate.LOCAL = None

        def back():
            tasks.STORE, tasks.ROOT, drafts.STORE = was[0], was[1], was[2]
            tasks._TASKS.clear()
            tasks._TASKS.update(was[3])
            tasks._RESUMERS.clear()
            tasks._RESUMERS.update(was[4])
            tasks._STATE.update(was[5])
            workstate.LOCAL = was[6]
        self.addCleanup(back)
        self.assertEqual(tasks.where(), str(self.dir), "config/tasks/, beside the drafts")

    def hold(self):
        """An event a worker waits on, released (and its threads waited for) before the tree goes."""
        ev = threading.Event()

        def release():
            ev.set()
            for t in list(tasks._TASKS.values()):
                th = t.get("_thread")
                if th is not None:
                    th.join(20)
        self.addCleanup(release)
        return ev

    def on_disk(self, tid):
        return json.loads((self.dir / (tid + ".json")).read_text(encoding="utf-8"))

    def left(self, **fields):
        """A record a stopped server left behind."""
        self.dir.mkdir(parents=True, exist_ok=True)
        rec = dict(id=TID, kind="fetch", state="running", line="Fetching", label="Fetching a film", done=2, total=5,
                   at=time.time() - 60, expect=None, act="download")
        rec.update(fields)
        (self.dir / (TID + ".json")).write_text(json.dumps(rec), encoding="utf-8")
        return TID

    def until(self, tid, state, limit=20):
        """Its record once it is `state`.  An end is in memory a moment before it is on the disk: an ended task is
        waited for until its thread is over, so that both say it."""
        end = time.time() + limit
        while time.time() < end:
            t = tasks.get(tid)
            if t and t["state"] == state:
                th = tasks._TASKS.get(tid, {}).get("_thread")
                if state not in tasks.LIVE and th is not None:
                    th.join(limit)
                    self.assertFalse(th.is_alive(), "%s says %s and its thread goes on" % (tid, state))
                return t
            time.sleep(0.02)
        self.fail("%s never became %s: %s" % (tid, state, tasks.get(tid)))


class Records(Base):
    def test_written_and_read_back_with_no_underscore_keys(self):
        go = self.hold()

        def work(t):
            t("Unpacking", 1, 4)
            go.wait(20)
            return {"dir": "books/x", "line": "Added"}
        tid = tasks.start("book", "Adding X", work, expect="books/x", _token="secret-token", _other=object())
        end = time.time() + 20
        while time.time() < end and self.on_disk(tid).get("line") != "Unpacking":
            time.sleep(0.02)
        disk = self.on_disk(tid)
        self.assertEqual((disk["kind"], disk["state"], disk["line"], disk["done"], disk["total"], disk["expect"]),
                         ("book", "running", "Unpacking", 1, 4, "books/x"))
        self.assertEqual([k for k in disk if k.startswith("_")], [], "nothing of the memory's own on disk")
        self.assertIn("_token", [k for t in tasks.each() for k in t], "but kept in memory")
        self.assertNotIn("_token", tasks.get(tid), "and never handed out")
        go.set()
        t = self.until(tid, "done")
        self.assertEqual((t["line"], t["result"]), ("Added", {"dir": "books/x", "line": "Added"}))
        # a restart: nothing in memory, the record read from disk as it ended
        tasks._TASKS.clear()
        again = tasks.get(tid)
        self.assertEqual((again["state"], again["line"], again["result"]["dir"]), ("done", "Added", "books/x"))
        self.assertEqual(sorted(os.listdir(self.dir)), [tid + ".json"], "no .tmp left")
        self.assertIsNone(tasks.get("zz"))
        self.assertIsNone(tasks.get("../" + tid))

    def test_a_failure_is_its_sentence(self):
        def work(t):
            raise ValueError("that zip is damaged")
        tid = tasks.start("deck", "Adding a deck", work)
        t = self.until(tid, "failed")
        self.assertEqual((t["error"], t["line"]), ("that zip is damaged", "that zip is damaged"))
        self.assertEqual(self.on_disk(tid)["state"], "failed")


class AStart(Base):
    def test_resumed_by_its_resumer(self):
        go = self.hold()
        seen = []

        def go_on(t):
            seen.append((t.id, t.args, t.record.get("resumed")))
            t("Fetching again", 3, 5)
            go.wait(20)
            return {"line": "Fetched"}
        tasks.resumer("fetch-film", go_on)
        tid = self.left(resume={"kind": "fetch-film", "url": "u", "part": "heavy/x.part"})
        tasks.start_up()
        self.until(tid, "running")
        end = time.time() + 20
        while time.time() < end and not seen:
            time.sleep(0.02)
        self.assertEqual(seen, [(tid, {"kind": "fetch-film", "url": "u", "part": "heavy/x.part"}, True)])
        self.assertTrue(self.on_disk(tid)["resumed"], "said on disk too")
        go.set()
        t = self.until(tid, "done")
        self.assertEqual((t["id"], t["line"], t["resumed"]), (tid, "Fetched", True), "the same task, gone on")

    def test_no_resumer_closes_it_with_a_sentence(self):
        tid = self.left(resume={"kind": "nobody-registered-this"})
        tasks.start_up()
        t = tasks.get(tid)
        self.assertEqual(t["state"], "stopped")
        self.assertEqual(t["line"], "Stopped when Parseh closed — 40 % was done")
        self.assertTrue(t["stopped"])
        self.assertEqual(self.on_disk(tid)["state"], "stopped", "written")
        self.assertEqual(tasks.pending(), {"pending": 0, "needs_unmetered": False})

    def test_no_count_no_share(self):
        tid = self.left(total=0, done=0)
        tasks.start_up()
        self.assertEqual(tasks.get(tid)["line"], "Stopped when Parseh closed")

    def test_what_it_made_is_there(self):
        (self.tmp / "root" / "books" / "german" / "x").mkdir(parents=True)
        tid = self.left(expect="books/german/x")
        tasks.start_up()
        t = tasks.get(tid)
        self.assertEqual((t["state"], t["line"], t["result"]), ("done", "Done", {"dir": "books/german/x",
                                                                                "recovered": True}))

    def test_what_is_there_is_older_than_the_task(self):
        d = self.tmp / "root" / "books" / "german" / "x"
        d.mkdir(parents=True)
        os.utime(d, (time.time() - 3600,) * 2)
        tid = self.left(expect="books/german/x")
        tasks.start_up()
        self.assertEqual(tasks.get(tid)["state"], "stopped", "an older copy is not what the task made")

    def test_read_without_a_start_is_closed_as_before(self):
        # lib/appadd.py's own path: a record read when nothing resumes it (a0.7.4's task())
        tid = self.left(expect="books/german/x")
        self.assertEqual(tasks.get(tid)["state"], "stopped")
        (self.tmp / "root" / "books" / "german" / "y").mkdir(parents=True)
        other = "fedcba9876543210"
        rec = dict(self.on_disk(tid), id=other, state="running", expect="books/german/y")
        (self.dir / (other + ".json")).write_text(json.dumps(rec), encoding="utf-8")
        self.assertEqual(tasks.get(other)["state"], "done")

    def test_an_older_folder_is_read_too(self):
        old = self.tmp / "config" / "adding" / "tasks"
        old.mkdir(parents=True)
        (old / (TID + ".json")).write_text(json.dumps({"id": TID, "state": "running", "at": time.time()}),
                                           encoding="utf-8")
        self.assertIsNone(tasks.get(TID))
        self.assertEqual(tasks.get(TID, also=(str(old),))["state"], "stopped")


class Waiting(Base):
    def test_waits_until_woken(self):
        go = self.hold()
        steps = []

        def work(t):
            t("Fetching", 1, 10)
            t.wait("waiting for Wi-Fi", unmetered=True)
            steps.append("woken")
            go.wait(20)
            return {}
        tasks.resumer("fetch-film", work)
        tid = tasks.start("fetch", "Fetching a film", work, resume={"kind": "fetch-film"})
        t = self.until(tid, "waiting")
        self.assertEqual((t["waiting"], t["unmetered"]), ("waiting for Wi-Fi", True))
        # the record says `waiting` in memory a moment before it is written (Task.wait): under load the file was
        # read in that moment (seen in a0.8.3's full run), so the file is given the moment, and must then say it
        end = time.time() + 5
        while self.on_disk(tid)["state"] != "waiting" and time.time() < end:
            time.sleep(0.02)
        self.assertEqual(self.on_disk(tid)["state"], "waiting")
        self.assertEqual(tasks.pending(), {"pending": 1, "needs_unmetered": True})
        snap = workstate.snapshot()
        mine = [w for w in snap["work"] if w["id"] == tid]
        self.assertEqual((mine[0]["phase"], mine[0]["waiting"]), ("waiting for Wi-Fi", True))
        self.assertTrue(snap["busy"], "work left waiting keeps the engine running: busy, with its phase")
        self.assertEqual(tasks.wake("waiting for a person"), 0, "another reason wakes nothing")
        time.sleep(0.1)
        self.assertEqual(steps, [])
        self.assertEqual(tasks.wake("waiting for Wi-Fi"), 1)
        t = self.until(tid, "running")
        self.assertNotIn("waiting", t)
        self.assertEqual(tasks.pending(), {"pending": 1, "needs_unmetered": False})
        self.assertTrue(workstate.snapshot()["busy"])
        go.set()
        self.until(tid, "done")
        self.assertEqual(steps, ["woken"])
        self.assertEqual(tasks.pending(), {"pending": 0, "needs_unmetered": False})

    def test_one_task_woken_by_its_id(self):
        go = self.hold()

        def work(t):
            t.wait("waiting for Wi-Fi", unmetered=True)
            go.wait(20)
            return {}
        a = tasks.start("fetch", "A", work)
        b = tasks.start("fetch", "B", work)
        self.until(a, "waiting")
        self.until(b, "waiting")
        self.assertEqual(tasks.wake("waiting for Wi-Fi", tid=b), 1, "Go on over mobile data: that one only")
        self.until(b, "running")
        self.assertEqual(tasks.get(a)["state"], "waiting")
        go.set()
        tasks.wake("waiting for Wi-Fi")
        self.until(a, "done")
        self.until(b, "done")

    def test_pending_before_the_start_has_read_them(self):
        tasks.resumer("fetch-film", lambda t: {})
        self.left(state="waiting", waiting="waiting for Wi-Fi", unmetered=True, resume={"kind": "fetch-film"})
        self.assertEqual(tasks.pending(), {"pending": 1, "needs_unmetered": True}, "read from disk")


class StopAndStartAgain(Base):
    """a0.8.3 item 6: **Stop** keeps the task (stopped, not dismissed, its leftovers not thrown away) for **Start
    again**, which goes on from what arrived; the same work started anew replaces its stopped record; the page's
    piece (lib/tasksay.py) offers Stop while it runs and Start again once stopped or failed."""

    def test_stop_keeps_it_and_start_again_goes_on_from_what_arrived(self):
        import tasksay
        thrown = []
        tasks.canceller("fetch-file", lambda rec: thrown.append(rec["id"]))
        got = {"n": 0}

        def work(t):
            while got["n"] < 50:
                t.check()
                got["n"] += 1
                t("Fetching", got["n"] * 1000, 50000)
                time.sleep(0.01)
            return {"line": "Done"}
        tasks.resumer("fetch-file", work)
        tid = tasks.start("fetch", "Fetching", work, resume={"kind": "fetch-file", "url": "u"}, unit="bytes")
        while got["n"] < 5:
            time.sleep(0.01)
        line, offers = tasksay.say(tasks.get(tid))
        self.assertEqual([d for d, _ in offers], ["stop"])
        self.assertEqual(tasksay.act(tid, "stop")[0], 200)
        t = self.until(tid, "stopped")
        self.assertFalse(t.get("dismissed"), t)
        self.assertEqual(thrown, [], "Stop throws nothing away")
        self.assertRegex(t["line"], r"^Stopped: [\d.]+ kB of 50 kB arrived and are kept$")
        line, offers = tasksay.say(t)
        # a stopped download's other button is Close: what arrived stays (a0.8.3 phase 2, review-settings 13)
        self.assertEqual(offers, [("go-on", "Start again"), ("cancel", "Close")])
        self.assertEqual([x["id"] for x in tasksay.view(["fetch-file"])], [tid], "shown, for Start again")
        at = got["n"]
        self.assertEqual(tasksay.act(tid, "go-on")[0], 200)
        self.until(tid, "done")
        self.assertEqual(got["n"], 50)
        self.assertGreater(at, 0, "it went on from %d, not from zero" % at)

    def test_a_failure_offers_start_again_and_a_new_start_replaces_it(self):
        import tasksay

        def work(t):
            t("Fetching", 10, 100)
            raise RuntimeError("the host did not answer")
        tasks.resumer("fetch-file", work)
        tid = tasks.start("fetch", "Fetching", work, resume={"kind": "fetch-file", "url": "u"}, unit="bytes")
        t = self.until(tid, "failed")
        v = tasksay.view(["fetch-file"])
        self.assertEqual((v[0]["say"], v[0]["failed"]), ("the host did not answer", True))
        self.assertEqual([o["label"] for o in v[0]["offers"]], ["Start again", "Close"])
        tid2 = tasks.start("fetch", "Fetching", lambda t: {}, resume={"kind": "fetch-file", "url": "u"}, unit="bytes")
        self.until(tid2, "done")
        self.assertTrue(tasks.get(tid)["dismissed"], "the same work started anew: the failed record leaves the page")
        self.assertEqual(tasksay.view(["fetch-file"]), [])


# A PRESS IS FINAL on the disk for these kinds (tasks.resumer(..., final=True)) ...
FINAL = {"reading", "reading-queue", "glosscount", "gloss", "textgloss"}
# ... and these are left as they were before a0.8.8: pressed, then killed before the work noticed, they go on at the next
# start.  A NEW KIND GOES IN ONE OF THE TWO, by what a person who pressed Stop or Cancel would find after a kill.
GOES_ON = {"wordpack", "words-pack-get", "wordmachine", "take-all", "arasaac", "analysis-install",
           "sentmodel-install", "fetch-queue", "backup-load"}
# the tasks with no recipe, which nothing goes on with: where each is started
NO_RECIPE = {"lib/appadd.py", "lib/glossmodelsent.py", "lib/glossmodelwriteget.py"}


def kinds_in_the_code():
    """-> ({kind: said final}, every resumer registered), ({kind of a started recipe}), (files that start one with none)."""
    import ast
    registered, started, none = {}, set(), set()
    files = [ROOT / "serve.py"] + [p for d in ("lib", "markdown", "youtube") for p in sorted((ROOT / d).rglob("*.py"))]
    for path in files:
        text = path.read_text(encoding="utf-8")
        if "tasks" not in text or path == ROOT / "lib" / "tasks.py":
            continue
        tree, rel = ast.parse(text), path.relative_to(ROOT).as_posix()
        names, dicts = {}, {}
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                if isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                    names[n.targets[0].id] = n.value.value
                elif isinstance(n.value, ast.Dict):
                    dicts[n.targets[0].id] = n.value
        # (by any name the module is called: a resumer has a kind and a function, a start with a recipe says `resume`)
        def word(node):
            got = node.value if isinstance(node, ast.Constant) else names.get(getattr(node, "id", None))
            assert isinstance(got, str), "%s:%d: a kind this check cannot read" % (rel, node.lineno)
            return got
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)):
                continue
            if n.func.attr == "resumer" and len(n.args) >= 2:
                registered[word(n.args[0])] = any(k.arg == "final" and k.value.value is True for k in n.keywords)
            elif n.func.attr == "start" and (getattr(n.func.value, "id", None) == "tasks"
                                             or any(k.arg == "resume" for k in n.keywords)):
                recipe = next((k.value for k in n.keywords if k.arg == "resume"), None)
                recipe = dicts.get(recipe.id) if isinstance(recipe, ast.Name) else recipe
                if recipe is None:
                    none.add(rel)
                else:
                    started.add(next(word(v) for k, v in zip(recipe.keys, recipe.values)
                                     if getattr(k, "value", None) == "kind"))
    return registered, started, none


class APressIsFinalOrNot(Base):
    def test_every_kind_of_task_is_on_one_list(self):
        registered, started, none = kinds_in_the_code()
        self.assertEqual(set(registered), FINAL | GOES_ON, "a new kind of task: say in this file which it is")
        self.assertEqual({k for k, final in registered.items() if final}, FINAL)
        self.assertFalse(FINAL & GOES_ON)
        self.assertEqual(started, set(registered), "what is started has a resumer, and the other way round")
        self.assertEqual(none, NO_RECIPE)

    def test_what_a_kill_after_the_press_leaves(self):
        """Every kind, Stop and Cancel: the work has not noticed when Parseh is killed."""
        with mock.patch.object(tasks, "_FINAL", set(FINAL), create=True):
            for kind in sorted(FINAL | GOES_ON):
                for ask in (tasks.stop, tasks.cancel):
                    with self.subTest(kind=kind, ask=ask.__name__):
                        hold, begun = self.hold(), threading.Event()
                        tasks._RESUMERS[kind] = lambda t: {}

                        def work(t, hold=hold, begun=begun):
                            begun.set()                 # its record is written: nothing writes while it is copied
                            return hold.wait(60) and {}
                        tid = tasks.start("fetch", "Fetching", work, act=None, resume={"kind": kind})
                        self.assertTrue(begun.wait(20))
                        ask(tid)
                        killed = self.tmp / "killed" / tid
                        shutil.copytree(self.dir, killed)
                        with mock.patch.object(tasks, "STORE", str(killed)), mock.patch.object(tasks, "_TASKS", {}), \
                                mock.patch.object(tasks, "_STATE", {"loaded": False}):
                            tasks.load()
                            t = tasks.get(tid)
                        self.assertEqual(t["state"], "stopped" if kind in FINAL else "running")
                        hold.set()
                        tasks._TASKS[tid]["_thread"].join(20)


class Sweep(Base):
    def test_ended_records_go_after_keep_days_live_ones_stay(self):
        self.dir.mkdir(parents=True)
        old = time.time() - (tasks.KEEP_DAYS + 1) * 86400
        names = {"aaaaaaaaaaaaaaaa": ("done", old), "bbbbbbbbbbbbbbbb": ("stopped", old),
                 "cccccccccccccccc": ("waiting", old), "dddddddddddddddd": ("done", time.time())}
        for tid, (state, at) in names.items():
            p = self.dir / (tid + ".json")
            p.write_text(json.dumps({"id": tid, "state": state}), encoding="utf-8")
            os.utime(p, (at, at))
        tmp = self.dir / "eeeeeeeeeeeeeeee.tmp"
        tmp.write_text("{", encoding="utf-8")
        os.utime(tmp, (old, old))
        tasks.sweep()
        self.assertEqual(sorted(os.listdir(self.dir)), ["cccccccccccccccc.json", "dddddddddddddddd.json"])


class TheWorkSnapshot(Base):
    def test_a_task_left_open_is_in_the_first_answer(self):
        go = self.hold()
        tasks.resumer("fetch-film", lambda t: (t("Fetching again"), go.wait(20), {})[2])
        tid = self.left(resume={"kind": "fetch-film"})
        workstate.LOCAL = lambda: activity.snapshot()["running"]
        tasks.load()                                    # what serve.py does before its first answer
        first = workstate.snapshot()
        mine = [w for w in first["work"] if w["id"] == tid]
        self.assertEqual(len(mine), 1, first)
        self.assertTrue(first["busy"])
        self.assertEqual((mine[0]["resumed"], mine[0]["phase"], mine[0]["kind"], mine[0]["title"], mine[0]["done"],
                          mine[0]["total"]), (True, "here", "download", "Fetching a film", 2, 5))
        tasks.start_up()
        end = time.time() + 20
        while time.time() < end and workstate.snapshot()["work"][0]["stage"] != "Fetching again":
            time.sleep(0.02)
        now = workstate.snapshot()
        self.assertEqual([w["id"] for w in now["work"]], [tid], "once, by the task's id, not its activity entry's")
        self.assertTrue(now["work"][0]["resumed"])
        go.set()
        self.until(tid, "done")
        end = time.time() + 20
        while time.time() < end and workstate.snapshot()["busy"]:
            time.sleep(0.02)
        self.assertFalse(workstate.snapshot()["busy"])

    def test_a_task_left_waiting_is_in_the_first_answer(self):
        go = self.hold()
        tasks.resumer("fetch-film", lambda t: (go.wait(20), {})[1])
        tid = self.left(state="waiting", waiting="waiting for Wi-Fi", unmetered=True, resume={"kind": "fetch-film"})
        tasks.load()
        for first in (workstate.snapshot(), workstate.snapshot("an-older-engine-0")):
            mine = [w for w in first["work"] if w["id"] == tid]
            self.assertTrue(first["busy"], "work left waiting keeps the engine running")
            self.assertEqual((len(mine), mine[0]["phase"], mine[0]["waiting"], mine[0]["resumed"]),
                             (1, "waiting for Wi-Fi", True, True), first)
        self.assertEqual(tasks.pending(), {"pending": 1, "needs_unmetered": True})

    def test_a_long_poll_hears_a_task(self):
        go = self.hold()
        cursor = workstate.snapshot()["cursor"]
        got = {}
        t = threading.Thread(target=lambda: got.update(s=workstate.snapshot(cursor)))
        t.start()
        self.addCleanup(t.join, 30)
        time.sleep(0.2)
        tid = tasks.start("book", "Adding X", lambda t: go.wait(20) and {})
        t.join(10)
        self.assertFalse(t.is_alive(), "heard at once, with no table polled")
        self.assertIn(tid, [w["id"] for w in got["s"]["work"]])
        go.set()
        self.until(tid, "done")


class ThroughTheServer(unittest.TestCase):
    """The real server in the app mode (tests/appmode_harness.py), started over a record a stopped one left."""

    def test_left_running_is_closed_at_the_start_and_pending_answers(self):
        from test_appmode import Booted, APP_ENV, KEY
        src = Path(tempfile.mkdtemp(prefix="parseh-tasks-src-", dir=os.environ.get("TMPDIR") or None))
        self.addCleanup(shutil.rmtree, src, True)
        rec = dict(id=TID, kind="fetch", state="running", line="Fetching", label="Fetching a film", done=2, total=5,
                   at=time.time() - 60, expect=None, resume={"kind": "nobody-registered-this"})
        (src / (TID + ".json")).write_text(json.dumps(rec), encoding="utf-8")
        # Booted copies `books` into root/books/<rel> before it starts the server: this rel is the tree's
        # config/tasks/, so the record is there before the first line of serve.py runs
        app = Booted(APP_ENV, network={"lan": False, "vpn": False}, books=[(src, "../../config/tasks")])
        self.addCleanup(app.stop)
        t0 = time.monotonic()
        code, data, _r = app.ask("GET", "/__work/pending", key=KEY)
        took = time.monotonic() - t0
        self.assertEqual((code, json.loads(data)), (200, {"pending": 0, "needs_unmetered": False}))
        self.assertLess(took, 5, "no long poll")
        code, data, _r = app.ask("GET", "/__work", key=KEY)
        self.assertEqual(code, 200)
        self.assertNotIn(TID, [w.get("id") for w in json.loads(data)["work"]])
        disk = json.loads((app.tmp / "config" / "tasks" / (TID + ".json")).read_text(encoding="utf-8"))
        self.assertEqual((disk["state"], disk["line"]), ("stopped", "Stopped when Parseh closed — 40 % was done"))
        code, data, _r = app.ask("GET", "/__add/task/" + TID, key=KEY)
        t = json.loads(data)
        self.assertEqual((code, t["state"], t["stopped"]), (200, "failed", True), "the add page's words for it")
        code, _d, _r = app.ask("GET", "/__work/pending")
        self.assertNotEqual(code, 200, "the same guard as /__work: no key, no answer")

    def boot_over(self, rec, slow):
        from test_appmode import Booted, APP_ENV, KEY
        src = Path(tempfile.mkdtemp(prefix="parseh-tasks-src-", dir=os.environ.get("TMPDIR") or None))
        self.addCleanup(shutil.rmtree, src, True)
        (src / (rec["id"] + ".json")).write_text(json.dumps(rec), encoding="utf-8")
        app = Booted(dict(APP_ENV, APPTEST_SLOW_RESUMER=slow), network={"lan": False, "vpn": False},
                     books=[(src, "../../config/tasks")])
        self.addCleanup(app.stop)
        return app, KEY

    def test_a_task_left_open_is_busy_in_the_first_answer(self):
        # the device's shell starts Parseh after a restart and lets it stop if its FIRST /__work answer is idle: a
        # task its resumer is slow to take up must be there already, in the snapshot and in the first long poll
        rec = dict(id=TID, kind="fetch", state="running", line="Fetching", label="Fetching a film", done=2, total=5,
                   at=time.time() - 60, expect=None, act="download", resume={"kind": "slow-resume"})
        app, key = self.boot_over(rec, "slow-resume:60")
        code, data, _r = app.ask("GET", "/__work", key=key)
        first = json.loads(data)
        mine = [w for w in first["work"] if w.get("id") == TID]
        self.assertEqual(code, 200)
        self.assertTrue(first["busy"], first)
        self.assertEqual((len(mine), mine[0]["resumed"], mine[0]["phase"]), (1, True, "here"), first)
        code, data, _r = app.ask("GET", "/__work/pending", key=key)
        self.assertEqual(json.loads(data), {"pending": 1, "needs_unmetered": False})
        for after in ("an-older-engine-0", first["cursor"]):
            code, data, _r = app.ask("GET", "/__work?after=" + after, key=key)
            poll = json.loads(data)
            self.assertTrue(poll["busy"], poll)
            self.assertEqual([w["id"] for w in poll["work"] if w.get("id") == TID], [TID], poll)

    def test_a_task_left_waiting_is_busy_with_its_phase(self):
        rec = dict(id=TID, kind="fetch", state="waiting", waiting="waiting for Wi-Fi", unmetered=True, line="Fetching",
                   label="Fetching a film", done=2, total=5, at=time.time() - 60, expect=None, act="download",
                   resume={"kind": "slow-resume"})
        app, key = self.boot_over(rec, "slow-resume:60")
        code, data, _r = app.ask("GET", "/__work?after=an-older-engine-0", key=key)
        poll = json.loads(data)
        mine = [w for w in poll["work"] if w.get("id") == TID]
        self.assertTrue(poll["busy"], poll)
        self.assertEqual((len(mine), mine[0]["resumed"]), (1, True), poll)
        # (whether it still says its reason here depends on how soon its resumer ran: the unit test
        # test_a_task_left_waiting_is_in_the_first_answer holds it before the resumer and checks the phase)
        code, data, _r = app.ask("GET", "/__work/pending", key=key)
        self.assertEqual(json.loads(data)["pending"], 1)


if __name__ == "__main__":
    unittest.main()
