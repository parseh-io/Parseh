# SPDX-License-Identifier: GPL-3.0-or-later
"""NOTHING LOST TO A RESTART (a0.7.5, P4): the real server in the app mode, KILLED (SIGKILL) at three points of each
kind of long work and started again over the same tree (tests/restart_harness.py).  For each kind: the work resumes
or is offered as decided, nothing is fetched or sent twice (byte counters), the result is whole (its hash), and
/__work shows the task from the first answer after the start.  And the mobile-data rule: the shell's report both
ways, the setting both ways, the force button.

    python3 -m unittest tests.test_restart_resume
"""
import hashlib
import json
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from restart_harness import FileServer, Restartable, until    # noqa: E402

MB = 1024 * 1024
# what a kill may cost: the bytes in flight between the socket and the .part (the server's buffers, the reader's
# block) -- sent once, lost, and asked for again
SLACK = 1 * MB


def mine(work, label):
    return [w for w in work.get("work", []) if w.get("title") == label]


class ReadingHelpDownload(unittest.TestCase):
    """A dictionary fetched in Settings' reading help: a task (lib/tasks.py) whose resumer goes on from the .part."""

    SIZE = 6 * MB

    def setUp(self):
        self.data = os.urandom(self.SIZE)
        self.files = FileServer({"de.bin": self.data}, rate=2 * MB)
        self.addCleanup(self.files.close)
        self.app = Restartable({"APPTEST_FAKE_READING": self.files.url, "APPTEST_FAKE_READING_SIZE": str(self.SIZE)})
        self.addCleanup(self.app.stop)
        self.dest = self.app.tmp / "fake-reading" / "de.bin"
        self.label = None

    def part(self):
        try:
            return os.path.getsize(str(self.dest) + ".part")
        except OSError:
            return 0

    def start(self):
        code, out = self.app.json("POST", "/lookup/api/getdict", {"code": "de"})
        self.assertEqual((code, out.get("ok")), (200, True), out)
        st = until(lambda: [t for t in self.app.json("GET", "/settings/api/tasks/state?kinds=reading")[1]["tasks"]
                            if t["state"] == "running"], what="the task")
        self.label = st[0]["label"]

    def kill_at(self, share):
        until(lambda: self.part() >= share * self.SIZE, limit=60, what="%d %% fetched" % (share * 100))
        self.app.kill()
        return self.part()

    def metered_start(self):
        """Started again, and the shell says at once that the network is metered: a resumer waits a moment for that
        first report in the app mode (lib/metered.py REPORT_GRACE) before it counts an unknown network as Wi-Fi."""
        self.app.start()
        code, _d, _r = self.app.ask("POST", "/__network", {"metered": True})
        self.assertEqual(code, 204)

    def again_and_first_answer(self):
        self.app.start()
        first = self.app.work()
        rec = mine(first, self.label)
        self.assertTrue(first["busy"], first)
        self.assertEqual(len(rec), 1, first)
        self.assertTrue(rec[0].get("resumed"), rec)
        return rec[0]

    def test_killed_three_times_it_goes_on_and_nothing_is_fetched_twice(self):
        self.start()
        kept = []
        for share in (0.15, 0.5, 0.85):
            kept.append(self.kill_at(share))
            self.again_and_first_answer()
            # the page that started it says so, with its Cancel
            code, out = self.app.json("GET", "/settings/api/tasks/state?kinds=reading")
            row = [t for t in out["tasks"] if t["label"] == self.label]
            self.assertEqual(len(row), 1, out)
            self.assertIn(row[0]["say"], ("Resumed after Parseh restarted",), row)
            self.assertEqual([o["do"] for o in row[0]["offers"]], ["cancel"])
        until(lambda: self.dest.exists(), limit=60, what="the whole file")
        self.assertEqual(hashlib.sha256(self.dest.read_bytes()).hexdigest(), hashlib.sha256(self.data).hexdigest())
        starts = [s for n, s in self.files.asks if n == "de.bin"]
        self.assertEqual(len(starts), 4, self.files.asks)
        for at, had in zip(starts[1:], kept):
            self.assertLessEqual(abs(at - had), SLACK, (starts, kept))
            self.assertGreater(at, 0, "each start after a kill asked for the rest only")
        self.assertLessEqual(self.files.sent, self.SIZE + 3 * SLACK, "nothing fetched twice")
        until(lambda: not mine(self.app.work(), self.label), what="the work over")
        page = self.app.ask("GET", "/settings/reading-help/")[1].decode("utf-8")
        self.assertIn('data-tasks-left', page)
        self.assertIn('/lib/tasklist.js', page)

    def test_a_resume_on_mobile_data_waits_and_the_force_button_lets_it_go(self):
        self.start()
        had = self.kill_at(0.3)
        self.metered_start()
        st = until(lambda: [t for t in self.app.json("GET", "/settings/api/tasks/state?kinds=reading")[1]["tasks"]
                            if t["state"] == "waiting"], what="the wait for Wi-Fi")[0]
        self.assertTrue(st["say"].startswith("Waiting for Wi-Fi — "), st)
        self.assertTrue(st["say"].endswith(" MB left"), st)
        self.assertEqual([o["do"] for o in st["offers"]], ["mobile", "cancel"])
        w = mine(self.app.work(), self.label)[0]
        self.assertEqual((w["phase"], w.get("waiting"), w.get("unmetered")), ("waiting for Wi-Fi", True, True), w)
        self.assertEqual(self.app.json("GET", "/__work/pending")[1], {"pending": 1, "needs_unmetered": True})
        sent = self.files.sent
        import time
        time.sleep(1.5)
        had = self.part()
        self.assertEqual(self.files.sent, sent, "nothing moves while it waits")
        self.assertEqual(self.part(), had)
        # Go on over mobile data: that task, now
        code, out = self.app.json("POST", "/settings/api/tasks/act", {"task": st["id"], "do": "mobile"})
        self.assertEqual((code, out.get("ok")), (200, True), out)
        until(lambda: self.dest.exists(), limit=60, what="the whole file")
        self.assertEqual(hashlib.sha256(self.dest.read_bytes()).hexdigest(), hashlib.sha256(self.data).hexdigest())
        self.assertLessEqual(self.files.sent, self.SIZE + 3 * SLACK)

    def test_wifi_again_wakes_it_and_the_setting_lets_it_go(self):
        for how in ("wifi", "setting"):
            with self.subTest(how=how):
                if how == "setting":
                    self.app.stop()
                    self.setUp()
                self.start()
                self.kill_at(0.3)
                self.metered_start()
                until(lambda: [t for t in self.app.json("GET", "/settings/api/tasks/state?kinds=reading")[1]["tasks"]
                               if t["state"] == "waiting"], what="the wait for Wi-Fi")
                if how == "wifi":
                    self.assertEqual(self.app.ask("POST", "/__network", {"metered": False})[0], 204)
                else:
                    code, out = self.app.json("POST", "/settings/api/mobile-data", {"on": True})
                    self.assertEqual((code, out), (200, {"ok": True, "on": True}))
                    net = json.loads((self.app.tmp / "config" / "network.json").read_text())
                    self.assertIs(net["mobile_resume"], True)
                until(lambda: self.dest.exists(), limit=60, what="the whole file")
                self.assertEqual(hashlib.sha256(self.dest.read_bytes()).digest(), hashlib.sha256(self.data).digest())


class TheNetworkReport(unittest.TestCase):
    def test_the_shells_report_and_the_setting(self):
        app = Restartable()
        self.addCleanup(app.stop)
        for body, code in (({"metered": True}, 204), ({"metered": False}, 204), ({"metered": "yes"}, 400),
                           ({}, 400)):
            self.assertEqual(app.ask("POST", "/__network", body)[0], code, body)
        self.assertNotEqual(app.ask("POST", "/__network", {"metered": True}, key=None)[0], 204, "the launch key")
        self.assertEqual(app.ask("GET", "/__network")[0], 405)
        page = app.ask("GET", "/settings/network/")[1].decode("utf-8")
        self.assertIn("Resume large downloads on mobile data", page)
        self.assertNotIn("data-mobile-resume checked", page, "off by default")
        self.assertEqual(app.json("POST", "/settings/api/mobile-data", {"on": True}), (200, {"ok": True, "on": True}))
        page = app.ask("GET", "/settings/network/")[1].decode("utf-8")
        self.assertIn("data-mobile-resume checked", page)
        self.assertEqual(app.json("POST", "/settings/api/mobile-data", {"on": False})[0], 200)
        page = app.ask("GET", "/settings/network/")[1].decode("utf-8")
        self.assertNotIn("data-mobile-resume checked", page)


if __name__ == "__main__":
    unittest.main()
