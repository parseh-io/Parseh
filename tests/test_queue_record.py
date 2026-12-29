# SPDX-License-Identifier: GPL-3.0-or-later
"""THE RECORD OF "GET EVERYTHING" NAMES THE STEP THAT RUNS (a0.8.8; serve.py queue_start, _queue_work).

    python3 -m unittest tests.test_queue_record

Two threads save that record at a start: the request that starts the queue, and the queue's worker as it takes the
first step.  A record without the step that runs is a dictionary not gone on with after a kill.  It happened in 37 of
1,440 real starts, sixty at once on a busy computer, and tests/test_restart_resume.py saw it once.  Here the request
is held at the two places where the worker can overtake it, so that it happens at every run or never.
"""
import json
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]

import serve                                                   # noqa: E402
import lookuppage                                              # noqa: E402
import metered                                                 # noqa: E402
import tasks                                                   # noqa: E402

STEPS = [("dict", "de"), ("corpus", "de-en")]
LONG = 0.5          # what a request waits for a worker that the save itself keeps out: it goes on then


class TheRunningStepIsInTheRecord(unittest.TestCase):
    def test_the_worker_takes_the_first_step_while_the_request_saves(self):
        taken, saved, runs, go = (threading.Event() for _ in range(4))
        self.addCleanup(go.set)
        request = threading.current_thread()
        records = []

        class Queue(list):
            def pop(self, *a):
                out = list.pop(self, *a)
                taken.set()
                return out

        def step(kind, key, **kw):
            runs.set()
            go.wait(30)
            return {"ok": True}, 200

        real_saved, real_update, asked = serve._queue_saved, tasks.Task.update, []

        def queue_saved(now):
            if threading.current_thread() is request:
                asked.append(now)
                if len(asked) == 2:             # the first is the task's own beginning; this is the save after it
                    taken.wait(LONG)
            return real_saved(now)

        def update(task, **fields):
            mine = threading.current_thread() is request
            if mine and "queue" in fields:
                saved.wait(LONG)
            real_update(task, **fields)
            if "queue" in fields:
                records.append([s[:2] for s in task.record["queue"]])
                if not mine:
                    saved.set()

        with mock.patch.object(serve, "QUEUE", Queue()), mock.patch.object(serve, "queue_steps", lambda *a: STEPS), \
                mock.patch.object(serve, "reading_plan", lambda *a: {"download": 1, "kept": 1, "disk_peak": 0}), \
                mock.patch.object(serve, "reading_start", step), mock.patch.object(serve, "_queue_saved", queue_saved), \
                mock.patch.object(tasks.Task, "update", update), mock.patch.object(tasks, "_write", lambda t: None):
            answer, code = serve.queue_start("de", "en")
            self.assertEqual((code, answer["ok"]), (200, True))
            self.assertTrue(runs.wait(30), "the first step runs")
            self.assertTrue(saved.wait(30), "the worker has saved")
            self.assertEqual(records[-1], [["dict", "de"], ["corpus", "de-en"]], records)
            go.set()
            for _ in range(600):
                if not serve.QUEUE_WORKER["running"] and serve.QUEUE_TASK["t"] is None:
                    break
                threading.Event().wait(0.05)
            self.assertFalse(serve.QUEUE_WORKER["running"])
            self.assertEqual(records[-1], [], "and nothing is left once it is through")


class Rig:
    """The queue, its stops and lib/tasks.py as they are, over an empty store; a download is a stand-in that lasts until
    it is stopped or let through (`through`), and that ends only when `linger` is set."""

    def __init__(self):
        self.ran, self.through, self.linger = [], set(), threading.Event()
        self.linger.set()

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="parseh-queue-")
        empty = lambda *names: [mock.patch.object(serve, n, {}) for n in names]      # noqa: E731
        self.patches = empty("QUEUES", "CANCELS", "DICT_JOBS", "CORPUS_JOBS") + [
            mock.patch.object(serve, "QUEUE", []),
            mock.patch.object(serve, "QUEUE_TASK", {"t": None, "now": None}),
            mock.patch.object(serve, "QUEUE_WORKER", {"running": False}),
            mock.patch.object(serve, "queue_steps", lambda code, gloss: [("dict", code), ("corpus", code + "-en")]),
            mock.patch.object(serve, "reading_check", lambda *a: ("", 200)),
            mock.patch.object(serve, "reading_plan", lambda *a, **k: {"download": 1, "kept": 1, "disk_peak": 0}),
            mock.patch.object(serve, "_reading_work", self.work),
            mock.patch.object(lookuppage, "known_plan", lambda *a: {}),
            mock.patch.object(metered, "hold", lambda t, left=0: None),
            mock.patch.object(tasks, "STORE", self.tmp.name), mock.patch.object(tasks, "_TASKS", {}),
            mock.patch.object(tasks, "_STATE", {"loaded": True})]
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *exc):
        self.through.add("all")
        self.linger.set()
        try:
            if exc[0] is None:
                until(over, "every task over")
            else:
                time.sleep(0.5)
        finally:
            for p in reversed(self.patches):
                p.stop()
            self.tmp.cleanup()

    def work(self, kind, key, state, cancel, heard=None):
        self.ran.append((kind, key))
        while not cancel.is_set() and not self.through & {"all", (kind, key)}:
            time.sleep(0.002)
        if cancel.is_set():
            self.linger.wait(30)
            state["stopped"] = True
        if serve.CANCELS.get((kind, key)) is cancel:
            serve.CANCELS.pop((kind, key), None)
        state.update(running=False, finished=time.time())

    def records(self):
        """The queues' records, from the disk, oldest first."""
        out = [json.loads(p.read_text()) for p in Path(self.tmp.name).glob("*.json")]
        return sorted((t for t in out if (t.get("resume") or {}).get("kind") == "reading-queue"),
                      key=lambda t: t["at"])

    def left(self, n=-1):
        return [tuple(s[:2]) for s in self.records()[n].get("queue") or []]

    def get(self, code):
        answer, status = serve.queue_start(code, "en")
        assert (status, answer.get("ok")) == (200, True), (status, answer)

    def begins(self, *step):
        until(lambda: step in self.ran, "the step %s %s" % step)

    def resumed(self, queue):
        """A queue's record gone on with, as after a start."""
        return tasks.start("lookup", "Getting everything", serve._queue_resume, act=None,
                           resume={"kind": "reading-queue"}, queue=queue, langs={})


def until(said, what, limit=30):
    end = time.monotonic() + limit
    while not said():
        if time.monotonic() > end:
            raise AssertionError("not within %d s: %s" % (limit, what))
        time.sleep(0.005)


def over():
    """Every task has ended, its record's last writing too."""
    return not any(t["_thread"].is_alive() for t in tasks.each() if t.get("_thread"))


DE, FR = [("dict", "de"), ("corpus", "de-en")], [("dict", "fr"), ("corpus", "fr-en")]


class WhatIsStoppedStaysStopped(unittest.TestCase):
    """The record on the disk the moment a stop has answered: a kill then brings back what it names."""

    def setUp(self):
        self.rig = self.enterContext(Rig())

    def test_a_language_that_waits(self):
        self.rig.get("de")
        self.rig.begins("dict", "de")
        self.rig.get("fr")
        self.assertEqual(self.rig.left(), DE + FR)
        serve.queue_stop("fr")
        self.assertEqual(self.rig.left(), DE)

    def test_a_language_whose_step_runs(self):
        self.rig.linger.clear()
        self.rig.get("de")
        self.rig.begins("dict", "de")
        serve.queue_stop("de")
        self.assertEqual(self.rig.left(), [])

    def test_one_step_waiting_and_one_running(self):
        self.rig.linger.clear()
        self.rig.get("de")
        self.rig.begins("dict", "de")
        self.assertTrue(serve.reading_stop("corpus", "de-en"))
        self.assertEqual(self.rig.left(), DE[:1])
        self.assertTrue(serve.reading_stop("dict", "de"))
        self.assertEqual(self.rig.left(), [])

    def test_a_step_pressed_by_itself_is_the_queue_s_no_more(self):
        self.rig.get("de")
        self.rig.begins("dict", "de")
        self.assertEqual(serve.reading_start("corpus", "de-en")[1], 200)
        self.assertEqual(self.rig.left(), DE[:1])

    def test_the_whole_queue_stopped_and_killed_before_it_ended_is_closed_at_the_start(self):
        for ask, state in ((tasks.stop, None), (tasks.cancel, True)):
            with self.subTest(ask=ask.__name__):
                self.rig.linger.clear()
                self.rig.ran.clear()
                self.rig.get("de")
                self.rig.begins("dict", "de")
                ask(self.rig.records()[-1]["id"])
                with tempfile.TemporaryDirectory() as after:
                    shutil.copytree(self.rig.tmp.name, after, dirs_exist_ok=True)       # what a kill leaves
                    with mock.patch.object(tasks, "STORE", after), mock.patch.object(tasks, "_TASKS", {}), \
                            mock.patch.object(tasks, "_STATE", {"loaded": False}):
                        tasks.load()
                        t = tasks.get(self.rig.records()[-1]["id"])
                self.assertEqual((t["state"], t.get("dismissed")), ("stopped", state))
                self.rig.linger.set()
                until(over, "the stopped queue over")

    def test_start_again_goes_on_with_what_the_stop_left(self):
        self.rig.get("de")
        self.rig.begins("dict", "de")
        tid = self.rig.records()[-1]["id"]
        tasks.stop(tid)
        until(over, "the stopped queue over")
        self.assertEqual((self.rig.records()[-1]["state"], self.rig.left()), ("stopped", DE))
        self.rig.through.add("all")
        self.rig.ran.clear()
        self.assertIsNotNone(tasks.again(tid, fresh=True))
        until(over, "the queue over")
        self.assertEqual((self.rig.ran, self.rig.records()[-1]["state"]), (DE, "done"))


class AQueueBesideAnother(unittest.TestCase):
    def setUp(self):
        self.rig = self.enterContext(Rig())

    def test_asked_for_while_a_stopped_one_ends_it_is_a_queue_of_its_own(self):
        for code, steps in (("fr", FR), ("de", DE)):            # another language, and the same one again
            with self.subTest(code=code):
                self.rig.linger.clear()
                self.rig.through.clear()
                self.rig.ran.clear()
                self.rig.get("de")
                self.rig.begins("dict", "de")
                tasks.stop(self.rig.records()[-1]["id"])
                self.rig.through.add("all")
                self.rig.get(code)
                self.assertEqual(self.rig.left(), steps)
                self.assertEqual(self.rig.ran, DE[:1], "one at a time")
                self.rig.linger.set()
                until(over, "both over")
                self.assertEqual(self.rig.ran, DE[:1] + steps)
                self.assertEqual([t["state"] for t in self.rig.records()][-2:], ["stopped", "done"])

    def test_a_queue_that_ends_leaves_the_place_to_the_one_started_since(self):
        real, once = tasks.Task.update, []

        def update(task, **fields):
            if fields.get("queue") == [] and not serve.QUEUE_WORKER["running"] and not once:
                once.append(True)                   # the first queue's last word: the next one begins right here
                self.rig.through.clear()
                th = threading.Thread(target=self.rig.get, args=("fr",), daemon=True)
                th.start()
                th.join(LONG)
                end = time.monotonic() + LONG
                while FR[0] not in self.rig.ran and time.monotonic() < end:
                    time.sleep(0.005)
            real(task, **fields)

        with mock.patch.object(tasks.Task, "update", update):
            self.rig.through.add("all")
            self.rig.get("de")
            self.rig.begins(*FR[0])
            until(lambda: len(tasks.live()) == 1, "the first queue's task over")
            self.rig.get("it")
            self.assertEqual(self.rig.left(), FR + [("dict", "it"), ("corpus", "it-en")])

    def test_what_is_added_while_a_resumed_queue_waits_for_wifi_is_in_the_record(self):
        waits, wifi = threading.Event(), threading.Event()
        self.addCleanup(wifi.set)

        def hold(t, left=0):
            waits.set()
            wifi.wait(30)

        with mock.patch.object(metered, "hold", hold):
            self.rig.resumed([list(s) + ["fr"] for s in FR])
            self.assertTrue(waits.wait(30))
            self.rig.get("de")
            self.assertEqual(self.rig.left(), FR + DE)
            self.rig.through.add("all")
            wifi.set()
            until(over, "the queue over")
        self.assertEqual(self.rig.ran, FR + DE)

    def test_resumed_beside_a_queue_started_since_its_steps_go_on_there(self):
        self.rig.get("de")
        self.rig.begins("dict", "de")
        tid = self.rig.resumed([list(s) + ["fr"] for s in FR])
        until(lambda: tasks.get(tid)["state"] == "stopped", "the resumed one handed over")
        self.assertEqual(self.rig.left(0), DE + FR)
        self.rig.through.add("all")
        until(over, "the queue over")
        self.assertEqual(self.rig.ran, DE + FR)


def lock_up_forced():
    """In a process of its own: a queue at its last word, a Cancel of it, and a start that has QUEUE_LOCK and asks for
    the tasks' lock, held so that each has what the other wants wherever the order is broken."""
    with Rig() as rig:
        rig.through.add("all")
        ending, starting, started = threading.Event(), threading.Event(), threading.Event()
        real_update, real_start, first = tasks.Task.update, tasks.start, []

        def update(task, **fields):
            if fields.get("queue") == [] and not serve.QUEUE_WORKER["running"] and not first:
                first.append(True)
                ending.set()
                started.wait(3)                     # its task is live, and its place is free
            real_update(task, **fields)

        def start(*a, **k):
            if ending.is_set():
                starting.set()
                time.sleep(LONG)                    # the Cancel is at its hook by now
            out = real_start(*a, **k)
            if ending.is_set():
                started.set()
            return out

        with mock.patch.object(tasks.Task, "update", update), mock.patch.object(tasks, "start", start):
            rig.get("de")
            assert ending.wait(30)
            tid = rig.records()[-1]["id"]
            th = threading.Thread(target=rig.get, args=("fr",), daemon=True)
            th.start()
            assert starting.wait(30)
            tasks.cancel(tid)
            th.join()
            until(over, "both over")
        assert rig.ran == DE + FR, rig.ran


def lock_up_many(rounds=80):
    """In a process of its own: a queue ending, its Cancel and another's start, together, at chance moments."""
    chance, real = random.Random(1), tasks._write

    def write(t):
        time.sleep(chance.random() * 0.004)
        real(t)

    with Rig() as rig, mock.patch.object(tasks, "_write", write):
        rig.through.add("all")
        for _ in range(rounds):
            rig.get("de")
            tid = max(tasks.each(), key=lambda t: t["at"])["id"]
            go = threading.Barrier(2)

            def cancel(wait=chance.random() * 0.03):
                go.wait()
                time.sleep(wait)
                tasks.cancel(tid)

            def start(wait=chance.random() * 0.03):
                go.wait()
                time.sleep(wait)
                rig.get("fr")

            both = [threading.Thread(target=f, daemon=True) for f in (cancel, start)]
            for th in both:
                th.start()
            for th in both:
                th.join()
            until(over, "every queue over")
            assert not serve.QUEUE and not serve.QUEUE_WORKER["running"] and serve.QUEUE_TASK["t"] is None


class NoLockUp(unittest.TestCase):
    """A queue ends, it is cancelled, another starts, all at once: no lock is waited for in a ring.  In a process of its
    own that ends itself at the deadline, saying where each thread stood: a lock-up is a red, never a hang."""

    DEADLINE = 90

    def alone(self, name):
        run = subprocess.run([sys.executable, "-c", "import faulthandler, sys\n"
                              "faulthandler.dump_traceback_later(%d, exit=True)\n"
                              "sys.path[:0] = [%r, %r, %r]\n"
                              "import test_queue_record as t\nt.%s()\nprint('through')"
                              % (self.DEADLINE, str(ROOT), str(ROOT / "lib"), str(ROOT / "tests"), name)],
                             cwd=str(ROOT), capture_output=True, text=True, timeout=self.DEADLINE + 60)
        self.assertEqual((run.returncode, run.stdout.split()[-1:]), (0, ["through"]), run.stderr[-6000:])

    def test_held_where_the_order_would_break(self):
        self.alone("lock_up_forced")

    def test_many_times_at_chance_moments(self):
        self.alone("lock_up_many")


if __name__ == "__main__":
    unittest.main()
