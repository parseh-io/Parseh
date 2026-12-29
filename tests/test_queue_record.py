# SPDX-License-Identifier: GPL-3.0-or-later
"""THE RECORD OF "GET EVERYTHING" NAMES THE STEP THAT RUNS (a0.8.8; serve.py queue_start, _queue_work).

    python3 -m unittest tests.test_queue_record

Two threads save that record at a start: the request that starts the queue, and the queue's worker as it takes the
first step.  A record without the step that runs is a dictionary not gone on with after a kill.  It happened in 37 of
1,440 real starts, sixty at once on a busy computer, and tests/test_restart_resume.py saw it once.  Here the request
is held at the two places where the worker can overtake it, so that it happens at every run or never.
"""
import threading
import unittest
from unittest import mock

import serve
import tasks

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

    def test_a_queue_that_ends_leaves_the_place_to_the_one_started_since(self):
        old, new = (tasks.Task({"id": i, "state": "running"}) for i in ("old", "new"))
        step = ("dict", "de", "de")
        with mock.patch.object(serve, "QUEUE_TASK", {"t": None, "now": None}), \
                mock.patch.object(serve, "_queue_work", lambda: serve.QUEUE_TASK.update(t=new, now=step)):
            serve._queue_task(old)
            self.assertEqual(serve.QUEUE_TASK, {"t": new, "now": step})

    def test_what_is_added_while_a_resumed_queue_waits_for_wifi_is_in_the_record(self):
        import metered
        task = tasks.Task({"id": "held", "state": "running", "queue": [["dict", "fr", "fr"]], "langs": {"fr": "en"}})
        kept = []

        def hold(t, left):
            answer, code = serve.queue_start("de", "en")
            self.assertEqual((code, answer["ok"]), (200, True))
            kept.extend(s[:2] for s in t.record["queue"])
            raise tasks.Cancelled("Cancelled")

        with mock.patch.object(serve, "QUEUE", []), mock.patch.object(serve, "QUEUES", {}), \
                mock.patch.object(serve, "queue_steps", lambda *a: STEPS), \
                mock.patch.object(serve, "reading_check", lambda *a: ("", 200)), \
                mock.patch.object(serve, "reading_plan", lambda *a: {"download": 1, "kept": 1, "disk_peak": 0}), \
                mock.patch.object(metered, "hold", hold), mock.patch.object(tasks, "_write", lambda t: None):
            self.assertRaises(tasks.Cancelled, serve._queue_resume, task)
            self.assertEqual(kept, [["dict", "fr"], ["dict", "de"], ["corpus", "de-en"]])
            self.assertEqual((serve.QUEUE_WORKER["running"], serve.QUEUE_TASK["t"]), (False, None))


if __name__ == "__main__":
    unittest.main()
