# SPDX-License-Identifier: GPL-3.0-or-later
"""A LENT JOB'S CANCEL IS ON THE DISK BEFORE IT IS ANSWERED (a0.8.8, lib/syncjobs.py _end_lent).

A count and a glossing, done here for a paired computer, are tasks (lib/tasks.py): the job's thread only follows them,
and looks at its own cancel once a second.  Parseh killed inside that second left the task's record "running", and the
next start went on with work nobody asks for any more.

The kill: the thread is caught as it falls asleep, the cancel arrives, and the task records are copied the moment it
is answered.  The start: lib/tasks.py's load() over that copy, with nothing in memory.  The work itself is stood in for
by one that hears its Stop and is held before it ends, so that only what the cancel wrote can close the record.
"""
import os
import shutil
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

from test_sync_jobs import Jobs, BOOK   # noqa: E402
import glosscount                       # noqa: E402
import glossjob                         # noqa: E402
import syncjobs as J                    # noqa: E402
import syncunits                        # noqa: E402
import tasks                            # noqa: E402
import texts                            # noqa: E402

JID = "aaaabbbbcccc"
LENT = (("a count", "gloss-count", {"code": "fa", "gloss": "en"}, None),
        ("sentences", "gloss", {"surface": "sentences", "code": "it", "gloss": "en", "sentences": ["Sono qui."],
                                "source": "dictionary:e:1"}, None),
        ("a book", "gloss", {"surface": "book", "code": "fa", "gloss": "en", "first": 0, "last": 3}, BOOK))


class Clock:
    """syncjobs' own `time`: says when the thread that follows the task falls asleep for its second."""

    def __init__(self):
        self.asleep = threading.Event()

    def __getattr__(self, name):
        return getattr(time, name)

    def sleep(self, secs):
        if secs >= 1:
            self.asleep.set()
        time.sleep(secs)


class CancelledThenKilled(Jobs):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp(prefix="parseh-lent-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        J.RUNNERS.update({k: v["run"] for k, v in J.KINDS.items()})             # the real ones
        self.clock = Clock()
        book = types.SimpleNamespace(where=os.path.join(self.tmp, "book"))
        for what in (self.on(self.A), mock.patch.object(J, "time", self.clock),
                     mock.patch.object(tasks, "STORE", os.path.join(self.tmp, "tasks")),
                     mock.patch.object(tasks, "_TASKS", {}), mock.patch.dict(tasks._STATE, loaded=True),
                     mock.patch.object(texts, "STORE", os.path.join(self.tmp, "texts")),
                     mock.patch.object(glosscount, "possible", lambda code, gloss: (True, "")),
                     mock.patch.object(glossjob, "installed", lambda *a, **k: {"can": True}),
                     mock.patch.object(glossjob, "language_of", lambda *a: ("fa", "en", None)),
                     mock.patch.object(syncunits, "locate", lambda uid: book),
                     *(mock.patch.object(m, "_work", self.work) for m in (glosscount, glossjob, texts))):
            what.__enter__()
            self.addCleanup(what.__exit__, None, None, None)
        self.go = threading.Event()
        self.addCleanup(self.over)

    def work(self, t):
        while not t.cancelled():
            time.sleep(0.02)
        self.go.wait(30)                        # it has heard, and has not ended
        raise tasks.Cancelled("Cancelled")

    def over(self):
        self.go.set()
        for t in tasks.each():
            tasks.cancel(t["id"])
        for t in tasks.each():
            t["_thread"].join(10)

    def begin(self, kind, args, unit):
        """The job taken, its task running, and the thread that follows it just asleep -> the task's id."""
        self.go.clear()
        self.clock.asleep.clear()               # the round before this one left it set
        self.rec = {"id": JID, "kind": kind, "unit": unit, "args": args, "asked_by": "asker", "asked_by_name": "Asker",
                    "state": "taken", "say": "", "at": time.time(), "result": None, "outputs": {}, "inputs": {}}
        with J._LOCK:
            J._doc()["doing"][JID] = self.rec
        before = {t["id"] for t in tasks.each()}
        self.thread = threading.Thread(target=J._work, args=(JID,), name="job-" + JID, daemon=True)
        self.thread.start()
        self.assertTrue(self.clock.asleep.wait(20), self.rec)
        new = [t["id"] for t in tasks.live() if t["id"] not in before]
        self.assertEqual(len(new), 1, self.rec)
        self.clock.asleep.clear()
        self.assertTrue(self.clock.asleep.wait(20), self.rec)
        return new[0]

    def killed(self):
        """The records as a kill at this moment leaves them."""
        store = tempfile.mkdtemp(prefix="killed-", dir=self.tmp)
        shutil.copytree(tasks.STORE, store, dirs_exist_ok=True)
        return store

    def ended(self):
        self.go.set()
        self.thread.join(10)
        self.assertFalse(self.thread.is_alive())
        for t in tasks.each():                  # and the work itself, or the next round meets it still ending
            t["_thread"].join(10)
            self.assertFalse(t["_thread"].is_alive())

    def started_again(self, store):
        """What a start over these records goes on with -> the ids, and the records as it left them."""
        with mock.patch.object(tasks, "STORE", store), mock.patch.object(tasks, "_TASKS", {}), \
                mock.patch.dict(tasks._STATE, loaded=False):
            tasks.load()
            return sorted(tasks._TASKS), {t["id"]: t for t in tasks._records()}

    def test_killed_the_moment_the_cancel_is_answered_nothing_goes_on(self):
        doors = (("the asker's drop", lambda: J.op_drop("asker", {"id": JID, "cancelled": True}, None)),
                 ("cancelled on this computer", lambda: J.cancel(JID)))
        for what, kind, args, unit in LENT:
            for door, cancel in doors:
                with self.subTest(what=what, door=door):
                    J._CANCELLED.clear()
                    tid = self.begin(kind, args, unit)
                    uncancelled = self.killed()
                    cancel()
                    store = self.killed()
                    self.ended()
                    self.assertEqual(self.started_again(uncancelled)[0], [tid], "killed with no cancel, it goes on")
                    goes_on, records = self.started_again(store)
                    self.assertEqual(goes_on, [], "it goes on, and nobody asks for it")
                    self.assertEqual(records[tid]["state"], "stopped")

    def test_a_cancel_that_arrives_after_a_restart_stops_what_went_on(self):
        """The computer was killed first: the job is forgotten there (syncjobs._doc), its task goes on."""
        for what, kind, args, unit in LENT:
            with self.subTest(what=what):
                J._CANCELLED.clear()
                tid = self.begin(kind, args, unit)
                with J._LOCK:
                    J._doc()["doing"].pop(JID)
                J.op_drop("asker", {"id": JID, "cancelled": True}, None)
                store = self.killed()
                self.assertTrue(tasks._TASKS[tid].get("_cancel"), "the task was not told")
                self.ended()
                self.assertEqual(self.started_again(store)[0], [])

    def test_a_count_somebody_here_asked_for_since_goes_on(self):
        tid = self.begin("gloss-count", LENT[0][2], None)
        self.assertEqual(glosscount.start("fa", "en"), tid)
        J.op_drop("asker", {"id": JID, "cancelled": True}, None)
        self.thread.join(10)
        self.assertFalse(self.thread.is_alive())
        self.assertEqual(tasks.get(tid)["state"], "running")
        self.assertFalse(tasks._TASKS[tid].get("_cancel"))


if __name__ == "__main__":
    unittest.main()
