# SPDX-License-Identifier: GPL-3.0-or-later
"""A LENT JOB'S CANCEL IS ON THE DISK BEFORE IT IS ANSWERED (a0.8.8, lib/syncjobs.py _end_lent).

A count and a glossing, done here for a paired computer, are tasks (lib/tasks.py): the job's thread only follows them,
and looks at its own cancel once a second.  Parseh killed inside that second left the task's record "running", and the
next start went on with work nobody asks for any more.

The kill: the thread is caught as it falls asleep, the cancel arrives, and the task records are copied the moment it
is answered.  The start: lib/tasks.py's load() over that copy, with nothing in memory.  The work itself is stood in for
by one that hears its Stop and is held before it ends, so that only what the cancel wrote can close the record.
"""
import contextlib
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
from wait import until                  # noqa: E402

JID = "aaaabbbbcccc"
VIDEO = "video:persian/abc"
LENT = (("a count", "gloss-count", {"code": "fa", "gloss": "en"}, None),
        ("sentences", "gloss", {"surface": "sentences", "code": "it", "gloss": "en", "sentences": ["Sono qui."],
                                "source": "dictionary:e:1"}, None),
        ("a book", "gloss", {"surface": "book", "code": "fa", "gloss": "en", "first": 0, "last": 3}, BOOK),
        ("a video", "gloss", {"surface": "video", "code": "fa", "gloss": "en", "first": 0, "last": 3}, VIDEO))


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


class Lent(Jobs):
    """This computer (A) has a job of "asker"'s: the real runners and the real starts, over stand-in work."""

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
                     mock.patch.dict(tasks._RESUMERS, {m.KIND: self.work for m in (glosscount, glossjob, texts)}),
                     *(mock.patch.object(m, "_work", self.work) for m in (glosscount, glossjob, texts))):
            what.__enter__()
            self.addCleanup(what.__exit__, None, None, None)
        self.go, self.finish, self.began = threading.Event(), threading.Event(), []
        self.addCleanup(self.over)

    def work(self, t):
        self.began.append(t.id)
        while not t.cancelled():
            if self.finish.is_set():
                return {"line": "Done", "words": 12}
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
        self.round_ = getattr(self, "round_", 0) + 1
        self.jid = "%s%d" % (JID, self.round_)  # a job of its own: offered again, it would go on with its task
        self.go.clear()
        self.clock.asleep.clear()               # the round before this one left it set
        self.rec = {"id": self.jid, "kind": kind, "unit": unit, "args": args, "asked_by": "asker",
                    "asked_by_name": "Asker", "state": "taken", "say": "", "at": time.time(), "result": None,
                    "outputs": {}, "inputs": {}}
        with J._LOCK:
            J._doc()["doing"][self.jid] = self.rec
        before = {t["id"] for t in tasks.each()}
        self.thread = threading.Thread(target=J._work, args=(self.jid,), name="job-" + self.jid, daemon=True)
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


class CancelledThenKilled(Lent):
    def test_killed_the_moment_the_cancel_is_answered_nothing_goes_on(self):
        doors = (("the asker's drop", lambda: J.op_drop("asker", {"id": self.jid, "cancelled": True}, None)),
                 ("cancelled on this computer", lambda: J.cancel(self.jid)))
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
                    J._doc()["doing"].pop(self.jid)
                J.op_drop("asker", {"id": self.jid, "cancelled": True}, None)
                store = self.killed()
                self.assertTrue(tasks._TASKS[tid].get("_cancel"), "the task was not told")
                self.ended()
                self.assertEqual(self.started_again(store)[0], [])

    def test_a_count_somebody_here_asked_for_since_goes_on(self):
        tid = self.begin("gloss-count", LENT[0][2], None)
        self.assertEqual(glosscount.start("fa", "en"), tid)
        J.op_drop("asker", {"id": self.jid, "cancelled": True}, None)
        self.thread.join(10)
        self.assertFalse(self.thread.is_alive())
        self.assertEqual(tasks.get(tid)["state"], "running")
        self.assertFalse(tasks._TASKS[tid].get("_cancel"))


class OfferedAgain(Lent):
    """A JOB OFFERED AGAIN GOES ON WITH ITS OWN TASK (lib/syncjobs.py _taken_up): one task, in each state it can be
    in when the offer comes.  A restart is stood in for by the task alone, begun for the job, with the job unknown."""

    def setUp(self):
        super().setUp()
        self.version = "as asked"
        J.INLINE = False
        for what in (mock.patch.object(J, "can_here", lambda kind, args: (True, "")),
                     mock.patch.object(J, "_unit_hash", lambda uid: self.version),
                     mock.patch.object(J, "_fetch_quietly", lambda uid, partner: None)):
            what.__enter__()
            self.addCleanup(what.__exit__, None, None, None)
        J.set_switches(accept=True)

    @contextlib.contextmanager
    def round(self, what, kind, args, unit):
        with self.subTest(what=what), mock.patch.object(tasks, "_TASKS", {}), \
                mock.patch.object(tasks, "STORE", tempfile.mkdtemp(prefix="round-", dir=self.tmp)):
            self.version = "as asked"
            self.kind, self.args, self.unit = kind, args, unit
            self.go.clear()
            self.finish.clear()
            del self.began[:]
            J._CANCELLED.clear()
            with J._LOCK:
                J._doc()["doing"].clear()
            try:
                yield
            finally:
                self.finish.set()
                self.go.set()
                for t in threading.enumerate():
                    if t.name.startswith(("job-", "parseh-task-")):
                        t.join(20)

    def restarted(self):
        """What a restart leaves: the job's task, going on, and no job."""
        a, lent = self.args, {"lent": JID}
        if self.kind == "gloss-count":
            return glosscount.start(a["code"], a["gloss"], **lent)
        if a["surface"] == "sentences":
            return texts.gloss_sentences(a["code"], a["gloss"], a["sentences"], a["source"], **lent)
        return glossjob.start(a["surface"], syncunits.locate(self.unit).where, a["first"], a["last"], **lent)

    def offer(self):
        return J.op_offer("asker", {"job": {"id": JID, "kind": self.kind, "args": self.args, "unit": self.unit,
                                            "unit_hash": "as asked", "asked_by_name": "Asker"}}, None)[0]

    def drop(self, cancelled):
        J.op_drop("asker", {"id": JID, "cancelled": cancelled}, None)

    def answer(self):
        return J.op_state("asker", {"id": JID}, None)[0]

    def ends(self, *began):
        self.finish.set()
        self.assertTrue(until(lambda: self.answer()["state"] != "running", "the job's end"))
        got = self.answer()
        self.assertEqual(got["state"], "done", got)
        self.assertEqual(self.began, list(began))
        self.assertEqual([t["id"] for t in tasks.find()], [began[0]], "one task")

    def test_it_goes_on(self):
        for one in LENT:
            with self.round(*one):
                tid = self.restarted()
                self.assertTrue(self.offer()["taken"])
                until(lambda: self.answer()["say"].rstrip("…") == "Starting", "followed")
                self.assertEqual(self.answer()["state"], "running")
                self.assertFalse(glosscount.wanted(tid), "its own job's, still: a cancel ends it")
                self.ends(tid)

    def test_it_is_still_stopping(self):
        """Given back, never cancelled, and offered again while the task that was told so is ending."""
        for one in LENT:
            with self.round(*one):
                self.assertTrue(self.offer()["taken"])
                until(lambda: self.began, "begun")
                tid = self.began[0]
                self.drop(False)
                self.assertTrue(self.offer()["taken"])
                until(lambda: tasks.get(tid).get("asked"), "told to stop")
                self.assertEqual((tasks.get(tid)["state"], self.answer()["state"]), ("running", "running"))
                self.go.set()
                until(lambda: len(self.began) == 2, "gone on with")
                self.ends(tid, tid)

    def test_it_has_stopped(self):
        for one in LENT:
            with self.round(*one):
                tid = self.restarted()
                until(lambda: self.began, "begun")
                self.go.set()
                tasks.stop(tid)
                until(lambda: tasks.get(tid)["state"] == "stopped" and not tasks.get(tid).get("asked"), "stopped")
                self.assertTrue(self.offer()["taken"])
                until(lambda: len(self.began) == 2, "gone on with")
                self.ends(tid, tid)

    def test_it_is_done(self):
        for one in LENT:
            with self.round(*one):
                tid = self.restarted()
                self.finish.set()
                until(lambda: tasks.get(tid)["state"] == "done", "done")
                self.assertTrue(self.offer()["taken"])
                self.ends(tid)

    def test_what_it_wrote_moved_its_version(self):
        """The unit here is past the asker's version: this job's own task wrote it.  With no such task, the asker's
        version is brought in first, as for any job."""
        for one in LENT:
            with self.round(*one):
                self.version = "with what landed"
                if self.unit:
                    got = self.offer()
                    self.assertEqual((got["taken"], got.get("retry")), (False, True), got)
                tid = self.restarted()
                self.assertTrue(self.offer()["taken"])
                self.ends(tid)

    def test_a_drop_after_a_failure_stops_nothing(self):
        for one in LENT:
            with self.round(*one):
                tid = self.restarted()
                for known in (True, False):
                    with J._LOCK:
                        J._doc()["doing"].clear()
                        if known:
                            J._doc()["doing"][JID] = {"id": JID, "kind": self.kind, "asked_by": "asker",
                                                      "state": "failed"}
                    self.drop(False)
                    self.assertFalse(tasks._TASKS[tid].get("_cancel"), "known: %s" % known)
                self.drop(True)
                self.assertTrue(tasks._TASKS[tid].get("_cancel"), "its asker's cancel does stop it")
                self.assertTrue(tasks.get(tid).get("asked"))

    def test_refused_the_work_of_somebody_else_goes_on(self):
        """The book is being glossed for somebody here: the job is refused, and its drop leaves that work alone."""
        for one in LENT[2:]:
            with self.round(*one):
                tid = glossjob.start(self.args["surface"], syncunits.locate(self.unit).where, 0, 3)
                self.assertTrue(self.offer()["taken"])
                until(lambda: self.answer()["state"] == "failed", "refused")
                self.assertIn("already glossing", self.answer()["reason"])
                self.drop(False)
                self.assertFalse(tasks._TASKS[tid].get("_cancel"))
                self.assertEqual([t["id"] for t in tasks.live()], [tid])


if __name__ == "__main__":
    unittest.main()
