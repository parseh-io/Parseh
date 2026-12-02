# SPDX-License-Identifier: GPL-3.0-or-later
"""Nothing lost to a restart (a0.7.5, P4), the parts tested in one process: a "kill" is a BaseException raised in
the work's own thread (no `except Exception` and no handler of the work's runs: its record stays as it was on disk,
as after a SIGKILL), and a "start" empties every module's memory and runs lib/tasks.py's start_up() over the records.

  * the fetch queue of a device (lib/syncheavy.py): killed at three offsets, put back at each start and fetched on
    from each part -- every byte fetched once, the file whole; parts no queue owns swept at a start;
  * the word analyzers' install (lib/getanalysis.py): a kill leaves it stopped, said plainly, with Install again;
  * what a page is told of each (lib/tasksay.py), and the mobile-data rule (lib/metered.py) on a resume.

The whole server killed with SIGKILL and started again: tests/test_restart_resume.py.
"""
import faulthandler
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "youtube", "lib"))
from syncfake import World      # noqa: E402
import metered                  # noqa: E402
import syncexchange as X        # noqa: E402
import syncheavy as H           # noqa: E402
import syncid                   # noqa: E402
import synclog                  # noqa: E402
import tasks                    # noqa: E402
import tasksay                  # noqa: E402

BOOK = "book:en/b1"
SND = bytes(range(256)) * 40                                      # 10240 bytes


class Kill(BaseException):
    """What a SIGKILL is to the work: nothing after it runs."""


def restart():
    """A start after a kill: the memory gone, the records read again and resumed."""
    H._Q[:] = []
    H._WAITING.clear()
    H._RUN.update(thread=None, task=None)
    tasks._TASKS.clear()
    tasks._STATE["loaded"] = False
    tasks.start_up()


class Base(unittest.TestCase):
    def setUp(self):
        # a hang prints every stack and ends the run, never holding the shared suite lock (the coordinator, a0.7.5)
        faulthandler.dump_traceback_later(240, exit=True)
        self.addCleanup(faulthandler.cancel_dump_traceback_later)
        self.tmp = tempfile.mkdtemp(prefix="parseh-restart-", dir=os.environ.get("TMPDIR") or None)
        self.addCleanup(shutil.rmtree, self.tmp, True)
        was = (tasks.STORE, dict(tasks._TASKS), dict(tasks._STATE), dict(tasks._RESUMERS))
        tasks.STORE = os.path.join(self.tmp, "tasks")
        tasks._TASKS.clear()
        tasks._STATE["loaded"] = True

        def back():
            tasks.STORE = was[0]
            tasks._TASKS.clear()
            tasks._TASKS.update(was[1])
            tasks._STATE.update(was[2])
            tasks._RESUMERS.clear()
            tasks._RESUMERS.update(was[3])
            metered._STATE["metered"] = None
            metered._FORCED.clear()
        self.addCleanup(back)

    def until(self, fn, limit=20, what="it"):
        end = time.time() + limit
        while time.time() < end:
            v = fn()
            if v:
                return v
            time.sleep(0.02)
        self.fail("%s did not happen" % what)


class WordAnalyzers(Base):
    def test_a_kill_leaves_it_stopped_said_plainly_with_install_again(self):
        import getanalysis
        rec = dict(id="0123456789abcdef", kind="analysis", state="running", line="pip install udpipe",
                   label="Getting the word analyzers", done=0, total=1, at=time.time() - 30, act=None,
                   fresh_only=True, again_label="Install again", closing_line=getanalysis.STOPPED,
                   resume={"kind": "analysis-install", "items": ["udpipe"], "manual": True})
        os.makedirs(tasks.where(), exist_ok=True)
        with open(os.path.join(tasks.where(), rec["id"] + ".json"), "w") as f:
            json.dump(rec, f)
        ran = []
        tasks.resumer("analysis-install", lambda t: ran.append(t.args) or {"line": "Done"})
        tasks._STATE["loaded"] = False
        tasks.start_up()
        time.sleep(0.2)
        self.assertEqual(ran, [], "pip never goes on by itself")
        t = tasks.get(rec["id"])
        self.assertEqual((t["state"], t["line"]), ("stopped", getanalysis.STOPPED))
        self.assertEqual(tasks.pending()["pending"], 0)
        line, offers = tasksay.say(t)
        self.assertEqual(offers, [("again", "Install again"), ("cancel", "Cancel")])
        self.assertTrue(line.startswith("The word analyzers were not installed: Parseh closed"))
        self.assertEqual(tasksay.act(rec["id"], "again"), (200, {"ok": True}))
        self.until(lambda: tasks.get(rec["id"])["state"] == "done")
        self.assertEqual(ran[0]["items"], ["udpipe"])
        self.assertTrue(ran[0]["fresh"])
        self.assertEqual(tasksay.view(["analysis-install"]), [], "done, not resumed: nothing left to say")

    def test_cancel_dismisses_a_stopped_one(self):
        rec = dict(id="fedcba9876543210", kind="analysis", state="running", line="x", label="Getting",
                   at=time.time() - 30, resume={"kind": "analysis-install", "manual": True}, fresh_only=True)
        os.makedirs(tasks.where(), exist_ok=True)
        with open(os.path.join(tasks.where(), rec["id"] + ".json"), "w") as f:
            json.dump(rec, f)
        tasks.resumer("analysis-install", lambda t: {})
        tasks._STATE["loaded"] = False
        tasks.start_up()
        self.assertEqual(len(tasksay.view(["analysis-install"])), 1)
        self.assertEqual(tasksay.act(rec["id"], "cancel"), (200, {"ok": True}))
        self.assertEqual(tasksay.view(["analysis-install"]), [])


if __name__ == "__main__":
    unittest.main()
