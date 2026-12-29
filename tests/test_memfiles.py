# SPDX-License-Identifier: GPL-3.0-or-later
"""WHERE A RUN'S FILES ARE (a0.8.8; tests/memfiles.py): in memory where the computer has it, on the disk and said so
where it has not, refused where there is too little, and gone at the end however the run ends."""
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import memfiles

HERE = Path(__file__).resolve().parent
MEMORY = os.path.isdir(memfiles.SHM) and memfiles.in_memory(memfiles.SHM)


class Choice(unittest.TestCase):
    def setUp(self):
        self.disk = tempfile.mkdtemp(prefix="memfiles-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.disk, True)
        # the module's own TMPDIR may be in memory (the runner's): here it is a disk
        for name, value in (("in_memory", lambda p: str(p) == "/shm-stand-in"), ("SHM", "/shm-stand-in")):
            p = mock.patch.object(memfiles, name, value)
            p.start()
            self.addCleanup(p.stop)

    def stand_in(self, total, free, avail):
        st = mock.Mock(f_blocks=total, f_frsize=1, f_bavail=free)
        for target, name, value in ((os.path, "isdir", lambda p: True), (os, "access", lambda p, m: True),
                                    (os, "statvfs", lambda p: st), (memfiles, "_available", lambda: avail)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def ask(self, need, files="auto"):
        return memfiles.choose(need, files, self.disk, shm="/shm-stand-in")

    def test_in_memory_where_there_is_room(self):
        self.stand_in(100, 50, 60)
        base, memory, said = self.ask(40)
        self.assertEqual((base, memory), ("/shm-stand-in", True))
        self.assertIn("files in memory", said)

    def test_a_computer_without_it_uses_the_disk_and_says_so(self):
        base, memory, said = self.ask(40)
        self.assertEqual((base, memory), (self.disk, False))
        self.assertIn("no memory folder", said)
        with self.assertRaises(memfiles.Refused):
            self.ask(40, "memory")

    def test_a_memory_folder_too_small_for_any_such_run_uses_the_disk(self):
        self.stand_in(30, 30, 60)
        base, memory, said = self.ask(40)
        self.assertEqual((base, memory), (self.disk, False))
        self.assertIn("in all and the run needs", said)

    def test_too_little_free_now_refuses_the_run(self):
        self.stand_in(100, 30, 60)
        with self.assertRaisesRegex(memfiles.Refused, "/shm-stand-in has .* free.*--files disk"):
            self.ask(40)
        self.assertEqual(self.ask(40, "disk")[0], self.disk)

    def test_too_little_memory_in_the_computer_refuses_the_run(self):
        self.stand_in(100, 50, 30)
        with self.assertRaisesRegex(memfiles.Refused, "the computer has"):
            self.ask(40)

    def test_the_timing_tier_stays_on_the_disk_unless_asked(self):
        self.assertEqual([memfiles.asked("auto", "timing"), memfiles.asked("memory", "timing"),
                          memfiles.asked("auto", "full")], ["disk", "memory", "auto"])


    # --- the short folder, for a browser's socket

    LONG = "/shm-stand-in/" + "a-long-folder/" * 5

    def short(self, base, memory, files="auto", tail=57):
        return memfiles.short_base(base, memory, tail, 40, files, shm="/shm-stand-in")

    def test_a_run_whose_own_folder_is_short_enough_has_no_other(self):
        self.stand_in(100, 50, 60)
        self.assertIsNone(self.short("/shm-stand-in", True)[0])
        self.assertIsNone(self.short(self.LONG, True, tail=0)[0], "nothing in the run makes a socket")

    def test_files_in_memory_have_their_short_folder_in_memory(self):
        self.stand_in(100, 50, 60)
        for files in ("auto", "memory"):
            base, _, memory, said = self.short(self.LONG, True, files)
            self.assertEqual((base, memory), ("/shm-stand-in", True))
            self.assertIn("in memory too", said)

    def test_no_room_for_the_short_folder_refuses_the_run(self):
        self.stand_in(100, 30, 60)
        with self.assertRaisesRegex(memfiles.Refused, "has .* free"):
            self.short(self.LONG, True)

    def test_a_short_folder_on_the_disk_is_said_and_never_under_files_memory(self):
        with mock.patch.dict(os.environ, HOME="/h"):
            for memory in (True, False):                # no memory folder to be short in; a run on the disk
                base, _, there, said = self.short(self.LONG, memory)
                self.assertEqual((base, there), ("/h/.cache/pb", False))
                self.assertIn("ON THE DISK, in /h/.cache/pb", said)
            with self.assertRaisesRegex(memfiles.Refused, "no memory folder.*shorter TMPDIR"):
                self.short(self.LONG, True, "memory")
        with mock.patch.dict(os.environ, HOME=self.LONG), self.assertRaisesRegex(memfiles.Refused, "shorter TMPDIR"):
            self.short(self.LONG, False)


@unittest.skipUnless(MEMORY, "no memory folder on this computer (/dev/shm)")
class Folder(unittest.TestCase):
    def child(self, code):
        # a home in memory: the run a test kills leaves no folder on the person's disk
        home = tempfile.mkdtemp(prefix="memfiles-home-", dir=memfiles.SHM)
        self.addCleanup(shutil.rmtree, home, True)
        env = {k: v for k, v in os.environ.items() if k not in ("PARSEH_TEST_DISK", "TMPDIR")}
        return subprocess.Popen([sys.executable, "-c", "import sys, time, subprocess\nsys.path.insert(0, %r)\n"
                                 "import memfiles\n%s" % (str(HERE), code)], stdout=subprocess.PIPE, text=True,
                                env=dict(env, HOME=home, TMPDIR=home))

    def test_the_folder_is_watched_and_gone_at_the_end(self):
        with memfiles.place(1, "memory", every=0.05) as at:
            self.assertTrue(memfiles.in_memory(at.path))
            (at.path / "a").mkdir()
            (at.path / "a" / "big").write_bytes(b"x" * 3000000)
            os.symlink("/usr", at.path / "a" / "a-link-is-not-followed")
            end = time.monotonic() + 20
            while at.peak < 3000000:
                self.assertLess(time.monotonic(), end, "the size was never seen: %d" % at.peak)
                time.sleep(0.02)
        self.assertLess(at.peak, 4000000, "the link was followed")
        self.assertFalse(at.path.exists())
        self.assertFalse(Path(at.disk).exists())
        self.assertEqual(at.record()["files"], "memory")

    def test_a_test_that_needs_a_disk_is_given_one_when_tmpdir_is_in_memory(self):
        disk = os.environ.get("PARSEH_TEST_DISK") or tempfile.gettempdir()
        if memfiles.in_memory(disk):
            self.skipTest("no disk is known here (PARSEH_TEST_DISK)")
        disk = tempfile.mkdtemp(prefix="memfiles-disk-", dir=disk)
        self.addCleanup(shutil.rmtree, disk, True)
        long = tempfile.mkdtemp(prefix="a-long-folder-of-a-test-", dir=memfiles.SHM)
        self.addCleanup(shutil.rmtree, long, True)
        with mock.patch.dict(os.environ, PARSEH_TEST_DISK=disk):
            with memfiles.place(1, disk_base=long, tail=57) as at:
                self.assertEqual(str(at.disk.parent), disk)
                self.assertFalse(memfiles.in_memory(at.disk))
                (at.short / "x").write_bytes(b"x" * 100000)
                time.sleep(0.1)
                made = [at.path, at.short, at.disk]
                self.assertEqual([memfiles.in_memory(d) for d in made], [True, True, False])
        self.assertEqual([d for d in made if d.exists()], [], "all of the run's folders are removed")

    def test_a_run_ended_by_a_signal_removes_its_folder_and_stops_what_it_started(self):
        p = self.child("with memfiles.place(1, 'memory') as at:\n"
                       "    c = subprocess.Popen(['sleep', '600'], start_new_session=True)\n"
                       "    memfiles.LIVE.add(c.pid)\n"
                       "    print(at.path, c.pid, flush=True)\n    time.sleep(600)\n")
        path, pid = p.stdout.readline().split()
        self.assertTrue(os.path.isdir(path))
        p.send_signal(signal.SIGTERM)
        self.assertEqual(p.wait(30), 128 + signal.SIGTERM)
        p.stdout.close()
        self.assertFalse(os.path.exists(path))
        end = time.monotonic() + 20
        while os.path.exists("/proc/%s" % pid):                 # reaped by init once its parent is gone
            self.assertLess(time.monotonic(), end, "the program it started goes on")
            time.sleep(0.05)

    def test_what_a_killed_run_left_is_removed_by_the_next_and_a_run_going_on_is_not(self):
        code = ("with memfiles.place(1, 'memory', shm=%r, disk_base='/') as at:\n"
                "    print(at.path, flush=True)\n    time.sleep(600)\n")
        shm = tempfile.mkdtemp(prefix="memfiles-sweep-", dir=memfiles.SHM)
        self.addCleanup(shutil.rmtree, shm, True)
        killed, going = [self.child((code % shm).replace("disk_base='/'", "disk_base=%r" % shm)) for _ in "ab"]
        a, b = killed.stdout.readline().strip(), going.stdout.readline().strip()
        killed.kill()
        killed.wait(30)
        killed.stdout.close()
        os.mkdir(os.path.join(shm, "somebody-elses"))
        os.mkdir(os.path.join(shm, memfiles.PREFIX + "without-a-lock"))
        self.assertEqual(memfiles.sweep(shm), [os.path.basename(a)])
        self.assertTrue(os.path.isdir(b))
        self.assertEqual(len(os.listdir(shm)), 3)
        going.send_signal(signal.SIGTERM)
        going.wait(30)
        going.stdout.close()


if __name__ == "__main__":
    unittest.main()
