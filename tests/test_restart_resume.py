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
            # a download resumed: Stop, which keeps what arrived for Start again (a0.8.3 item 6), not Cancel
            self.assertEqual([o["do"] for o in row[0]["offers"]], ["stop"])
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


class GetEverything(unittest.TestCase):
    """Get everything for a language: a queue of steps, one task; killed in its first step and in its second, it goes
    on as a whole -- the step that ran from its .part, then the rest of the queue."""

    SIZE = 4 * MB

    def setUp(self):
        self.data = {"de.bin": os.urandom(self.SIZE), "de-en.bin": os.urandom(self.SIZE)}
        self.files = FileServer(self.data, rate=2 * MB)
        self.addCleanup(self.files.close)
        self.app = Restartable({"APPTEST_FAKE_READING": self.files.url, "APPTEST_FAKE_READING_SIZE": str(self.SIZE),
                                "APPTEST_FAKE_QUEUE": "dict:de,corpus:de-en"})
        self.addCleanup(self.app.stop)
        self.dir = self.app.tmp / "fake-reading"

    def part(self, name):
        try:
            return os.path.getsize(str(self.dir / name) + ".part")
        except OSError:
            return 0

    def queue_record(self):
        for p in (self.app.tmp / "config" / "tasks").glob("*.json"):
            rec = json.loads(p.read_text())
            if (rec.get("resume") or {}).get("kind") == "reading-queue":
                return rec
        return {}

    def test_killed_in_two_steps_the_whole_queue_goes_on(self):
        code, out = self.app.json("POST", "/lookup/api/getall", {"code": "de", "gloss": "en"})
        self.assertEqual((code, out.get("ok")), (200, True), out)
        until(lambda: [s[:2] for s in self.queue_record().get("queue") or []] == [["dict", "de"], ["corpus", "de-en"]],
              what="the queue's record: the step running, then the one waiting")
        kept = {}
        for name in ("de.bin", "de-en.bin"):
            until(lambda name=name: self.part(name) >= self.SIZE // 2, what="half of " + name)
            self.app.kill()
            kept[name] = self.part(name)
            self.assertEqual(self.queue_record()["state"], "running")
            self.app.start()
            first = self.app.work()
            rec = [w for w in first["work"] if w.get("id") == self.queue_record()["id"]]
            self.assertTrue(first["busy"], first)
            self.assertEqual((len(rec), rec[0].get("resumed")), (1, True), first)
            self.assertEqual(len([w for w in first["work"] if "everything" in (w.get("title") or "").lower()]), 1,
                             first)
        until(lambda: (self.dir / "de-en.bin").exists(), limit=90, what="the queue's last step whole")
        for name, data in self.data.items():
            self.assertEqual(hashlib.sha256((self.dir / name).read_bytes()).digest(), hashlib.sha256(data).digest(),
                             name + " whole")
        asks = {}
        for n, s in self.files.asks:
            asks.setdefault(n, []).append(s)
        self.assertEqual(len(asks["de.bin"]), 2, asks)
        self.assertEqual(len(asks["de-en.bin"]), 2, asks)
        for name in self.data:
            self.assertLessEqual(abs(asks[name][1] - kept[name]), SLACK, (asks, kept))
        self.assertLessEqual(self.files.sent, 2 * self.SIZE + 2 * SLACK, "nothing fetched twice")
        until(lambda: self.queue_record().get("state") == "done", what="the queue's task over")

    def test_a_waiting_step_stopped_before_a_kill_does_not_come_back(self):
        code, out = self.app.json("POST", "/lookup/api/getall", {"code": "de", "gloss": "en"})
        self.assertEqual((code, out.get("ok")), (200, True), out)
        until(lambda: self.part("de.bin") > 0, what="the first step begun")
        code, out = self.app.json("POST", "/lookup/api/stop", {"kind": "corpus", "key": "de-en"})
        self.assertEqual((code, out), (200, {"ok": True, "stopped": True}))
        self.app.kill()
        self.assertFalse((self.dir / "de.bin").exists(), "killed while the first step ran")
        self.app.start()
        until(lambda: self.queue_record().get("state") == "done", limit=90, what="the queue's task over")
        self.assertTrue((self.dir / "de.bin").exists())
        self.assertFalse((self.dir / "de-en.bin").exists() or self.part("de-en.bin"))
        self.assertEqual({n for n, _s in self.files.asks}, {"de.bin"})


def everything_zip(parts=("books", "videos", "studio", "decks")):
    """A backup of everything with these shelves in it (each one a small zip the stand-in restore never opens)."""
    import io
    import zipfile
    inner = {}
    for p in parts:
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("x-%s.txt" % p, os.urandom(2000))
        inner[p + ".zip"] = b.getvalue()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("parseh-everything.json", json.dumps({
            "format": "parseh-everything/1", "exported": "2026-12-02",
            "files": {n: {"sha256": hashlib.sha256(d).hexdigest(), "size": len(d)} for n, d in inner.items()}}))
        for n, d in inner.items():
            z.writestr(n, d)
    return out.getvalue()


class BackupLoad(unittest.TestCase):
    """A backup of everything loaded on the device (Settings → Backups): a task with a journal of its parts."""

    PARTS = ["books", "videos", "studio", "decks"]

    def setUp(self):
        self.app = Restartable({"APPTEST_SLOW_RESTORE": "1.2"})
        self.addCleanup(self.app.stop)
        self.zip = everything_zip(self.PARTS)

    def restored(self):
        try:
            return (self.app.tmp / "restored.log").read_text().split()
        except OSError:
            return []

    def record(self, tid):
        try:
            return json.loads((self.app.tmp / "config" / "tasks" / (tid + ".json")).read_text())
        except (OSError, ValueError):
            return {}

    def look_and_load(self, again=None):
        code, out = self.app.json("POST", "/m/settings/api/backup-look?name=all.zip", self.zip,
                                  headers={"Content-Type": "application/zip"})
        self.assertEqual(code, 200, out)
        code, out = self.app.json("POST", "/m/settings/api/backup-load",
                                  {"token": out["token"], "replace": False, "again": again or ""})
        self.assertEqual(code, 202, out)
        return out["task"]

    def test_killed_three_times_it_goes_on_from_its_journal(self):
        tid = self.look_and_load()
        kept = self.record(tid)["resume"]["path"]
        self.assertNotIn("/.tmp/", kept, "the zip is kept out of .tmp's one-day sweep")
        for n in (1, 2, 3):
            until(lambda n=n: len(self.record(tid).get("loaded") or []) >= n, what="%d parts loaded" % n)
            self.app.kill()
            self.assertEqual(self.record(tid)["state"], "running")
            self.app.start()
            first = self.app.work()
            rec = [w for w in first["work"] if w.get("id") == tid]
            self.assertTrue(first["busy"], first)
            self.assertEqual((len(rec), rec[0].get("resumed")), (1, True), first)
            code, st = self.app.json("GET", "/m/settings/api/task?id=" + tid)
            self.assertEqual((code, st["state"]), (200, "running"), st)
            code, out = self.app.json("GET", "/settings/api/tasks/state?kinds=backup-load")
            self.assertEqual([t["say"] for t in out["tasks"]], ["Resumed after Parseh restarted"], out)
        until(lambda: self.record(tid).get("state") == "done", what="the load done")
        self.assertEqual(sorted(self.restored()), sorted(self.PARTS), "each part put back once, every part")
        self.assertEqual(self.record(tid)["loaded"], self.PARTS)
        self.assertFalse(os.path.exists(kept), "the kept zip goes when the load ends")

    def test_cancelled_and_killed_it_still_loads_every_part(self):
        """A load does not look at its Cancel, so a kill after the press must not leave it half loaded (a0.8.8)."""
        tid = self.look_and_load()
        until(lambda: len(self.record(tid).get("loaded") or []) == 1, what="the first part loaded")
        self.assertEqual(self.app.json("POST", "/settings/api/tasks/act", {"task": tid, "do": "cancel"}),
                         (200, {"ok": True}))
        self.app.kill()
        self.assertEqual((self.record(tid)["state"], self.record(tid)["loaded"]), ("running", self.PARTS[:1]),
                         "killed in the second part")
        self.app.start()
        until(lambda: self.record(tid).get("state") not in ("running", "waiting"), what="the load over")
        self.assertEqual((self.record(tid)["state"], self.record(tid)["loaded"]), ("done", self.PARTS))
        self.assertEqual(sorted(self.restored()), sorted(self.PARTS))

    def test_the_file_gone_it_says_which_parts_and_loads_only_the_others(self):
        tid = self.look_and_load()
        kept = self.record(tid)["resume"]["path"]
        until(lambda: len(self.record(tid).get("loaded") or []) >= 2, what="two parts loaded")
        self.app.kill()
        os.unlink(kept)
        self.app.start()
        until(lambda: self.record(tid).get("state") == "stopped", what="stopped")
        code, out = self.app.json("GET", "/settings/api/tasks/state?kinds=backup-load")
        row = out["tasks"][0]
        self.assertEqual(row["say"], "Loaded the books and the videos; the studio's documents and the exercise "
                                     "decks were not loaded: the backup file is not here any more.")
        self.assertEqual([(o["do"], o["label"]) for o in row["offers"]],
                         [("choose", "Choose the backup again"), ("cancel", "Cancel")])
        self.assertEqual(self.app.json("GET", "/__work/pending")[1]["pending"], 0)
        # Choose the backup again: the same file, and only the two missing parts are put back
        self.assertEqual(self.look_and_load(again=tid), tid)
        until(lambda: self.record(tid).get("state") == "done", what="the load done")
        self.assertEqual(sorted(self.restored()), sorted(self.PARTS), "the first two were not loaded twice")
        code, out = self.app.json("GET", "/settings/api/tasks/state?kinds=backup-load")
        self.assertEqual(out["tasks"], [])


class FilmSentInPieces(unittest.TestCase):
    """A film sent from the device's add page to its own Parseh (lib/devkit.js upload, youtube/lib/filmdoor.py
    begin/have/piece), the server killed while a piece is in flight, three times."""

    SIZE = 9 * MB + 12345
    PIECE = 4 * MB

    def setUp(self):
        self.app = Restartable()
        self.addCleanup(self.app.stop)
        self.data = os.urandom(self.SIZE)
        self.sent = 0

    def put(self, up, off, cut_after=None):
        """One piece, as the page sends it; `cut_after`: the server is killed once that many bytes of it went."""
        import http.client
        import socket
        body = self.data[off:off + self.PIECE]
        if cut_after is None:
            self.sent += len(body)
            return self.app.json("PUT", "/youtube/api/film/piece?up=%s&offset=%d" % (up, off), body,
                                 headers={"Content-Type": "application/octet-stream"})
        s = socket.create_connection(("127.0.0.1", self.app.port))
        head = ("PUT /youtube/api/film/piece?up=%s&offset=%d HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n"
                "Cookie: parseh_app_key=%s\r\nContent-Type: application/octet-stream\r\nContent-Length: %d\r\n\r\n"
                % (up, off, self.app.port, __import__("test_appmode").KEY, len(body))).encode()
        s.sendall(head + body[:cut_after])
        self.sent += cut_after
        time.sleep(0.3)
        self.app.kill()
        s.close()
        return None, None

    def test_killed_mid_piece_three_times_it_goes_on_from_what_is_there(self):
        code, b = self.app.json("POST", "/youtube/api/film/begin", {"name": "talk.mp4", "bytes": self.SIZE})
        self.assertEqual((code, b["have"]), (200, 0), b)
        up, off = b["up"], 0
        for _kill in range(3):
            code, a = self.put(up, off)
            self.assertEqual(code, 200, a)
            off = a["have"]
            self.put(up, off, cut_after=1000)
            self.app.start()
            code, st = self.app.json("GET", "/youtube/api/film/have?up=" + up)
            self.assertEqual((code, st["have"], st["done"]), (200, off, False), st)
            if off + self.PIECE >= self.SIZE:
                break
        # the same file chosen again on a page opened anew: the send that has most of it goes on
        code, b = self.app.json("POST", "/youtube/api/film/begin", {"name": "talk.mp4", "bytes": self.SIZE})
        self.assertEqual((b["up"], b["have"]), (up, off))
        while True:
            code, a = self.put(up, off)
            self.assertEqual(code, 200, a)
            if a["done"]:
                break
            off = a["have"]
        path = a["path"]
        self.assertTrue(path.startswith(str(self.app.tmp)), path)
        with open(path, "rb") as fh:
            self.assertEqual(hashlib.sha256(fh.read()).digest(), hashlib.sha256(self.data).digest(), "whole")
        self.assertLessEqual(self.sent - self.SIZE, 3 * 1000, "only the pieces cut in flight were sent again")
        # a piece at an offset it does not have writes nothing, and says where it is
        code, st = self.app.json("GET", "/youtube/api/film/have?up=" + up)
        self.assertEqual(st["done"], True)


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
