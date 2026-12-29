# SPDX-License-Identifier: GPL-3.0-or-later
"""A PAIRED COMPUTER'S JOB THAT RUNS AS A TASK HERE, CANCELLED (a0.8.8): lib/syncjobs.py sees its asker's cancel and
cancels the task (lib/tasks.py), whose work ends its program.

    python3 -m unittest tests.test_stopping_tasks

The real job thread, the real runner of a count, the real `jobs.drop`, a real process with a child; stood in for: what
the count reads.  Asserted: the processes are gone within SOON of the cancel (the seconds are printed), and once the
task has been cancelled its record says so on the disk while the work is still ending, so that a kill there leaves it
closed at the next start and not gone on with.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from unittest import mock

import test_stopping as S               # noqa: E402  (its helpers; as a module, or its tests would run here too)
from test_sync_jobs import Jobs         # noqa: E402
import syncjobs as J                    # noqa: E402

PARSEH_TIER = "full"


class ACountCancelled(S.Processes, Jobs):
    begin, begun = S.ACancelStops.begin, S.ACancelStops.begun

    def setUp(self):
        import glosscorpus
        import glosscount
        import tasks
        super().setUp()
        self.stand_ins()
        J.RUNNERS.update({k: v["run"] for k, v in J.KINDS.items()})
        self.store, self.may_end = self.A.p("tasks"), threading.Event()
        self.may_end.set()
        tool = os.path.join(self.dir, "count.py")
        with open(tool, "w") as fh:
            fh.write(S.NEVER_PY)

        def compile_(code, gloss, say=None, cancel=None, **kw):
            with subprocess.Popen([sys.executable, tool], start_new_session=True) as p:
                while not cancel():
                    time.sleep(0.05)
                self.may_end.wait(30)
                S.J.stopping._kill(p)
            return {"state": "stopped"}
        for what in (self.on(self.A), mock.patch.dict(os.environ, self.env), mock.patch.object(tasks, "STORE", self.store),
                     mock.patch.object(glosscorpus, "compile", compile_),
                     mock.patch.object(glosscount, "possible", lambda code, gloss: (True, ""))):
            what.__enter__()
            self.addCleanup(what.__exit__, None, None, None)
        self.addCleanup(J.op_drop, "asker", {"id": S.JID, "cancelled": True}, None)
        self.addCleanup(self.may_end.set)
        self.begin("gloss-count", {"code": "fa", "gloss": "en"})
        self.begun()
        self.tid = glosscount._live("fa", "en")["id"]

    def on_disk(self, store=None):
        with open(os.path.join(store or self.store, self.tid + ".json")) as fh:
            return json.load(fh)

    def cancel(self):
        J.op_drop("asker", {"id": S.JID, "cancelled": True}, None)
        return time.monotonic()

    def after_a_kill(self):
        """What a start makes of the store as it is now."""
        import tasks
        d = tempfile.mkdtemp(prefix="parseh-killed-")
        self.addCleanup(shutil.rmtree, d, True)
        shutil.copytree(self.store, d, dirs_exist_ok=True)
        with mock.patch.object(tasks, "STORE", d), mock.patch.object(tasks, "_TASKS", {}), \
                mock.patch.object(tasks, "_STATE", {"loaded": False}):
            tasks.load()
            return self.on_disk(d)

    def test_its_program_ends_and_the_job_is_over(self):
        t = self.cancel()
        self.assertTrue(S.until(lambda: not self.left(), S.SOON), "still running: %s" % self.left())
        print("the count's program gone %.2f s after the cancel" % (time.monotonic() - t), file=sys.stderr)
        self.thread.join(S.SOON)
        self.assertFalse(self.thread.is_alive())
        self.assertTrue(S.until(lambda: self.on_disk()["state"] == "stopped", S.SOON))

    def test_killed_while_the_work_was_ending_it_is_closed_at_the_start(self):
        self.may_end.clear()
        self.cancel()
        self.assertTrue(S.until(lambda: self.on_disk().get("asked") == "cancel", S.SOON), "the cancel is not on the disk")
        self.assertEqual((self.on_disk()["state"], len(self.left())), ("running", 2), "its work is still ending")
        t = self.after_a_kill()
        self.assertEqual((t["state"], t.get("dismissed")), ("stopped", True))
        self.may_end.set()                      # its work ends before tearDown removes the store it writes to
        self.assertTrue(S.until(lambda: self.on_disk()["state"] == "stopped", S.SOON))


if __name__ == "__main__":
    import unittest
    unittest.main()
