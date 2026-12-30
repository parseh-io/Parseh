# SPDX-License-Identifier: GPL-3.0-or-later
"""A FUNCTION, CALLED (kind A, Python; a0.8.8).  Internal: under tests/, which no release carries.

    from fn import test
    @test("the next word")
    def _(t):
        t.eq(wordstore.next(...)["unit"], "mela", "the word added by hand comes first")

t.eq, t.ok, t.has, t.lacks, t.near, t.all: tests/smart/stage.mjs's, by the same names and with the same meaning: each
check has a name, and one that fails lets the next ones speak.  t.tmp is a folder of the test's own, in memory;
t.clock is clock.py, set to the start of every test.

THE GUARD.  In the process a test runs in (a fork of run.py's, one a file) the interpreter itself refuses what a test of
this kind may not do, whoever asks for it, Parseh's code included: a socket bound or connected, a program started, a file
written or a database opened outside the run's folder.  time.sleep moves the clock.  A thread still running when a test
ends is a red.
"""
import json
import os
import random
import re
import shutil
import sys
import tempfile
import threading
import traceback
from pathlib import Path

TESTS = []
STOP = 120                              # real seconds after which a test that waits for ever is ended, and is red
SHELVES = None                          # where run.py made this run's shelves
ROOT = Path(__file__).resolve().parents[2]


def test(name):
    def put(fn):
        TESTS.append((name, fn))
        return fn
    return put


def show(v):
    if isinstance(v, re.Pattern):
        s = "/%s/" % v.pattern
    else:
        try:
            s = json.dumps(v, ensure_ascii=False)
        except (TypeError, ValueError):
            s = repr(v)
    return s if len(s) <= 700 else s[:700] + "…"


class Checks:
    def __init__(self):
        self.out = []

    def _say(self, ok, name, seen):
        if not name:
            raise ValueError("a check says what it checks")
        self.out.append({"name": name, "ok": bool(ok), "seen": None if ok else seen})
        return bool(ok)

    def ok(self, v, name, seen=None):
        return self._say(v, name, show(v if seen is None else seen))

    def eq(self, got, want, name):
        return self._say(got == want, name, "got %s, want %s" % (show(got), show(want)))

    def has(self, text, part, name):
        return self._say(part.search(text) if isinstance(part, re.Pattern) else part in text, name, "%s is not in %s" % (show(part), show(text)))

    def lacks(self, text, part, name):
        there = part.search(text) if isinstance(part, re.Pattern) else part in text
        return self._say(len(text) and not there, name, "%s is in %s" % (show(part), show(text)))

    def near(self, got, want, tol, name):
        return self._say(abs(got - want) <= tol, name, "got %r, want %r within %r" % (got, want, tol))

    def all(self, items, pred, name):
        items = list(items)
        return self._say(items and all(pred(x) for x in items), name,
                         show([x for x in items if not pred(x)]) if items else "the list is empty")


    def shelf(self, name):
        """A copy of this run's shelf (scene.py), the test's own, as its folder."""
        import scene
        scene.copied(name, SHELVES, self.tmp)
        return self.tmp

    def stand(self, fill=None, app=False, shelf=None):
        """A computer with Parseh on it, as a scene has it (scene.py Stand): for a test of two of them (partner.py)."""
        import scene
        tree = self.tmp / "here"
        tree.mkdir()
        scene.FOLDER[0] = SHELVES
        if shelf:
            scene.copied(shelf, SHELVES, tree)
        s = scene.Stand(tree)
        s.door(fill, app=app)
        return s

    @property
    def models(self):
        import models
        self.__dict__.setdefault("_models", models.Models(self.tmp))
        return self._models

    def door(self, app=False):
        import door
        return door.Door(self.tmp, app=app)


class Refused(AssertionError):
    pass


# where run.py says the kept installs are (PARSEH_TEST_STORE): asked by the journeys and the plain modules, which no guard is round
INSTALLED = ("PARSEH_TEST_DICT", "PARSEH_TEST_MT", "PARSEH_MT_FROM", "SOUND_LIST_DB")


def guard(folder):
    """From here on this process reaches nothing outside `folder` but to read the checkout."""
    inside = [os.path.realpath(folder), "/dev/null", "/dev/urandom", "/dev/tty"]
    os.fsync = lambda _fd: None                       # nothing here outlives the run
    for name in INSTALLED:                            # what the computer has installed is another's: a function test says the same everywhere
        os.environ.pop(name, None)

    def ours(p):
        p = os.path.realpath(os.fsdecode(p))
        return any(p == i or p.startswith(i + os.sep) for i in inside)

    def hook(event, args):
        if event in ("socket.bind", "socket.connect"):
            raise Refused("the tests' guard refused a connection, and none was made: %s %r" % (event, args[1:]))
        if event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.exec"):
            raise Refused("the tests' guard refused a program, and it was not started: %r" % (args[:2],))
        if event == "open" and args[0] is not None and not isinstance(args[0], int):
            mode, flags = args[1], args[2] or 0
            writes = any(c in mode for c in "wax+") if isinstance(mode, str) else flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT)
            if writes and not ours(args[0]):
                raise Refused("the tests' guard refused to write outside the test's folder, and nothing was written: %s" % os.fsdecode(args[0]))
        if event == "sqlite3.connect" and args[0] not in (":memory:", ""):
            p = os.fsdecode(args[0])
            p = p[5:].split("?")[0] if p.startswith("file:") else p
            if p and not ours(p):
                raise Refused("the tests' guard refused a database outside the test's folder, and it was not opened: %s" % p)
    sys.addaudithook(hook)


def play(fns, folder):
    """Every test of the file just read -> [{"test", "checks": [...]}]."""
    import clock
    import signal
    said = []

    def stop(_s, _f):
        raise TimeoutError("it waited for ever: %d s went by" % STOP)
    signal.signal(signal.SIGALRM, stop)
    for name, fn in fns:
        t = Checks()
        t.clock, before = clock, set(threading.enumerate())
        t.tmp = Path(tempfile.mkdtemp(dir=folder))
        clock.set()
        random.seed(88)
        signal.alarm(STOP)
        try:
            fn(t)
        except BaseException as e:                    # noqa: BLE001 -- whatever stopped it is the red
            t.out.append({"name": "the test ran to its end", "ok": False,
                          "seen": "".join(traceback.format_exception(e))[-1800:]})
        signal.alarm(0)
        if "models" in sys.modules:
            sys.modules["models"].end()
        if "partner" in sys.modules:
            sys.modules["partner"].end()
        try:
            left = [x.name for x in clock.ended(before)]      # (what it set going goes to its end, by the test's clock)
        except RuntimeError as e:
            left = str(e)
        if left:
            t.out.append({"name": "nothing of the test outlives it", "ok": False, "seen": "threads: %s" % left})
        if not t.out:
            t.out.append({"name": "the test checked something", "ok": False, "seen": "it did not"})
        said.append({"test": name, "checks": t.out})
        shutil.rmtree(t.tmp, ignore_errors=True)
    return said
