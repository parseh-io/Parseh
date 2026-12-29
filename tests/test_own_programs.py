#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""NO PROGRAM OF PARSEH'S OUTLIVES IT (a0.8.8; lib/ownprograms.py, lib/jobsrecord.py, serve.py's stop).

    python3 -m unittest tests/test_own_programs.py

A real serve.py (tests/sync_harness.py, over a temporary tree) records a video by itself, as a job a device sent makes
it, and does two more things that take an hour: a program waited for with subprocess.run, as an alignment is, and one
that started another.  Then Parseh is stopped in each ordinary way -- the page's Stop, the studio's, SIGTERM, Ctrl-C,
its terminal's window closed (a real terminal device, closed) -- and every program seen running under it, BY PROCESS
ID, is gone, and the recording's folder with them.  The recorder's Chrome is stood in by a script that does what
Chrome does (children, and a helper that lets go of its parent); with the browser suites' own Chromium
(CHROME_BIN, tests/README.md) the real one is driven too, on the recorder's address (no job waits there, so it plays
nothing and nothing is asked of YouTube).

And the list itself: what is let go of stays, nothing is started once Parseh is stopping, one that ignores being asked
is killed.
"""
import http.client
import os
import pty
import shutil
import signal
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
from test_sync_pairing import free_port  # noqa: E402

# Chrome's shape: the program, a child, a child's child, and a helper started by one that ended at once
CHROME = """#!/bin/sh
sh -c 'sleep 600 & sleep 600' &
(sleep 600 &)
sleep 600
"""
# the harness's server, with what a job's thread does beside it once the file `go` is there
BOOT = """
import os, subprocess, sys, threading, time
sys.path[:0] = [%(here)r, %(lib)r]
def work():
    while not os.path.exists(%(go)r):
        time.sleep(.05)
    import jobsrecord, syncjobs
    threading.Thread(target=lambda: print("the recording ended:", jobsrecord.headless(
        "a" * 24, syncjobs.LOCAL_BASE + "/__jobs/record/" + "a" * 24 + "?auto=1", lambda: ""), flush=True), daemon=True).start()
    threading.Thread(target=lambda: subprocess.run(["sleep", "600"], capture_output=True), daemon=True).start()
    threading.Thread(target=lambda: subprocess.run(["sh", "-c", "sleep 600; true"]), daemon=True).start()
threading.Thread(target=work, daemon=True).start()
import runpy
sys.argv = ["sync_harness.py", "serve", %(tree)r, %(port)r]
runpy.run_path(os.path.join(%(here)r, "sync_harness.py"), run_name="__main__")
"""


def table():
    out = {}
    for name in os.listdir("/proc"):
        if name.isdigit():
            try:
                with open("/proc/%s/stat" % name, "rb") as fh:
                    f = fh.read().rpartition(b")")[2].split()
            except OSError:
                continue
            if f[0] not in (b"Z", b"X"):
                out[int(name)] = (int(f[1]), int(f[2]), f[19])
    return out


def under(pid):
    """What runs under this process: its children, theirs, and their groups' -> {pid: when it started}."""
    t = table()
    fam = {pid}
    while True:
        groups = {t[p][1] for p in fam if p in t}
        more = {p for p, (parent, group, _) in t.items() if parent in fam or group in groups} - fam
        if not more:
            return {p: t[p][2] for p in fam - {pid}}
        fam |= more


def still(seen):
    t = table()
    return [p for p, born in seen.items() if p in t and t[p][2] == born]


@unittest.skipUnless(sys.platform.startswith("linux"), "the programs are looked up in Linux's /proc")
class Stopped(unittest.TestCase):
    chrome = None           # the stand-in
    least = 9               # the stand-in's five, sleep, sh and its sleep; and one more: the shell of (sleep &) may be gone

    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="own-programs-")
        self.addCleanup(shutil.rmtree, self.base, True)
        self.seen, self.proc = {}, None
        self.addCleanup(self.clear)

    def clear(self):
        for p in still(self.seen):              # a red run leaves none behind either
            try:
                os.kill(p, signal.SIGKILL)
            except OSError:
                pass
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait()

    def start(self, tty=None):
        tree, tmp = os.path.join(self.base, "A"), os.path.join(self.base, "tmp")
        os.makedirs(tree)
        os.makedirs(tmp)
        chrome = self.chrome
        if not chrome:
            chrome = os.path.join(self.base, "chrome")
            with open(chrome, "w") as fh:
                fh.write(CHROME)
            os.chmod(chrome, 0o755)
        self.port, go = free_port(), os.path.join(self.base, "go")
        code = textwrap.dedent(BOOT) % {"here": HERE, "lib": os.path.join(os.path.dirname(HERE), "lib"), "go": go,
                                        "tree": tree, "port": str(self.port)}
        # Chrome puts a socket in its temporary folder and aborts where the socket's path is longer than 107 bytes, as it
        # is under tests/run.py: the same folder by a short name, good for as long as this process holds it open
        held = os.open(tmp, os.O_RDONLY)
        self.addCleanup(os.close, held)
        self.log = open(os.path.join(self.base, "log"), "w+")
        self.addCleanup(self.log.close)

        def terminal():
            import fcntl
            import termios
            fcntl.ioctl(tty, termios.TIOCSCTTY, 0)
        self.proc = subprocess.Popen(
            [sys.executable, "-c", code], stdin=tty if tty is not None else subprocess.DEVNULL, stdout=self.log,
            stderr=subprocess.STDOUT, start_new_session=True, preexec_fn=terminal if tty is not None else None,
            env=dict(os.environ, PARSEH_CHROME=chrome, TMPDIR="/proc/%d/fd/%d" % (os.getpid(), held), PARSEH_NO_RECORDER="0"))
        self.until(lambda: self.ask("GET", "/__version") == 200, "Parseh up")
        open(go, "w").close()
        n = [0, 0.0]

        def settled():                          # as many as they will be, for a second
            now = len(under(self.proc.pid))
            if now != n[0]:
                n[:] = [now, time.time()]
            return now >= self.least - 1 and time.time() - n[1] > 1 and self.shows()
        self.until(settled, "the programs running")
        self.seen = under(self.proc.pid)
        self.assertTrue([d for d in self.recordings()], "the recording has its folder")

    def shows(self):
        return True

    def said(self):                             # opened anew: the server writes at the place this one's `log` is read at
        with open(self.log.name) as fh:
            return fh.read()

    def recordings(self):
        out = []
        for top, dirs, _files in os.walk(self.base):
            out += [os.path.join(top, d) for d in dirs if d.startswith("parseh-rec-")]
        return out

    def ask(self, method, path):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            c.request(method, path, body=b"{}" if method == "POST" else None, headers={"Content-Type": "application/json"})
            return c.getresponse().status
        except OSError:
            return 0
        finally:
            c.close()

    def until(self, test, what, wait=60):
        end = time.time() + wait
        while time.time() < end:
            if test():
                return
            if self.proc.poll() is not None:
                break
            time.sleep(.1)
        self.fail("%s: waited; %d programs; the log: %s" % (what, len(under(self.proc.pid)), self.said()[-1500:]))

    def gone(self):
        self.proc.wait(20)
        left = still(self.seen)
        self.assertEqual(left, [], "%d of %d programs still run after Parseh ended" % (len(left), len(self.seen)))
        self.assertEqual(self.recordings(), [], "the recording's folder is gone too")

    def test_the_pages_stop(self):
        self.start()
        self.assertEqual(self.ask("POST", "/__shutdown"), 200)
        self.gone()

    def test_the_studios_stop(self):
        self.start()
        self.assertEqual(self.ask("POST", "/studio/api/shutdown"), 200)
        self.gone()

    def test_sigterm(self):
        self.start()
        self.proc.send_signal(signal.SIGTERM)
        self.gone()

    def test_ctrl_c(self):
        self.start()
        self.proc.send_signal(signal.SIGINT)
        self.gone()

    def test_the_window_closed(self):
        ours, its = pty.openpty()
        self.start(tty=its)
        os.close(its)
        os.close(ours)                          # the terminal is gone: the kernel hangs up on what ran in it
        self.gone()


CHROMIUM = os.environ.get("CHROME_BIN") or ""


@unittest.skipUnless(os.path.isfile(CHROMIUM), "no Chromium of the browser suites here (CHROME_BIN)")
class StoppedRecordingInChrome(Stopped):
    chrome = CHROMIUM
    least = 8

    def shows(self):
        """Chrome shows a page, and does not merely run: one that ends by itself is no proof of the stop."""
        said = self.said()
        self.assertNotIn("the recording ended", said)
        for pid in under(self.proc.pid):
            try:
                with open("/proc/%d/cmdline" % pid, "rb") as fh:
                    if b"--type=renderer" in fh.read():
                        return True
            except OSError:
                pass
        return False


class TheList(unittest.TestCase):
    """lib/ownprograms.py in a process of its own: watch() is for the whole of one."""

    def run_(self, code):
        r = subprocess.run([sys.executable, "-c", "import os, signal, subprocess, sys, threading, time\nsys.path.insert(0, %r)\n"
                            "import ownprograms\nownprograms.watch()\n%s" % (os.path.join(os.path.dirname(HERE), "lib"),
                                                                            textwrap.dedent(code))],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()

    def test_one_let_go_of_stays_the_others_go(self):
        self.assertEqual(self.run_("""
            a = subprocess.Popen(["sleep", "60"])
            b = ownprograms.leave(subprocess.Popen(["sleep", "60"], start_new_session=True))
            ownprograms.end_all()
            print(a.poll() is None, b.poll() is None)
            b.kill()
            """), ["False", "True"])

    def test_one_nobody_holds_is_ended_too(self):
        self.assertEqual(self.run_("""
            pid = (lambda: subprocess.Popen(["sleep", "60"]).pid)()
            ownprograms.end_all()
            try:
                os.kill(pid, 0); print("runs")
            except OSError:
                print("gone")
            """), ["gone"])

    def test_one_that_will_not_be_asked_is_killed(self):
        self.assertEqual(self.run_("""
            p = subprocess.Popen([sys.executable, "-c", "import signal, time; signal.signal(15, signal.SIG_IGN); print(1, flush=True); time.sleep(60)"],
                                 stdout=subprocess.PIPE)
            p.stdout.readline()
            t = time.monotonic()
            ownprograms.end_all(0.5)
            print(p.poll(), time.monotonic() - t < 3)
            """), ["-9", "True"])

    def test_nothing_is_started_once_parseh_is_stopping(self):
        self.assertEqual(self.run_("""
            ownprograms.end_all()
            def late():
                try:
                    subprocess.run(["sleep", "60"]); print("started")
                except OSError as e:
                    print("refused")
            t = threading.Thread(target=late); t.start(); t.join()
            """), ["refused"])


if __name__ == "__main__":
    unittest.main()
