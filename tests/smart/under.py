# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TEST'S CLOCK IN AN OLD SUITE'S SERVER (a0.8.8): the half of under.mjs that lives in each process tests/lib/bindfree.py
starts.  Internal: under tests/, which no release carries.

time.time, time.sleep, every wait with a limit read the suite's clock (clock.py).  The suite says what time it is; this
process answers once every one of its threads stands, with the first hour one of them waits for:

    <- {"pid": 123}
    -> {"now": 1768467600000}            ms
    <- {"busy": [], "next": 1768467602000, "holds": 1}      holds: the questions it keeps open

A thread STANDS when it waits by this clock (it sleeps, or waits with a limit), or when the system says it waits for
something from outside: a question at its port, a line on its stdin.  One that works, or whose program works, does not,
however slow the computer: then the clock is not moved.
"""
import json
import mmap
import os
import socket
import struct
import sys
import threading

ME = [None]                                     # the thread that listens to the suite: it moves the clock


def _state(tid):
    try:
        with open("/proc/self/task/%d/stat" % tid) as f:
            return f.read().rsplit(")", 1)[1].split()[0]
    except OSError:
        return None                             # it has ended


_alive = [0]                                    # its programs that have not ended: while there is one it is asked at every step
_ran = {}                                       # pid -> the processor time it had at the last look
_young = {}                                     # pid -> when it was first seen: for its first YOUNG seconds a program is at work
YOUNG = 5                                       # (it may wait for the disk or a card, which no state of its tells)


def _children(real):
    """The programs this process started and that work: they run, or have run since the last look."""
    out, todo, _alive[0] = [], [os.getpid()], 0
    while todo:
        p = todo.pop()
        try:
            tids = os.listdir("/proc/%d/task" % p)
            for t in tids:
                with open("/proc/%d/task/%s/children" % (p, t)) as f:
                    todo += [int(x) for x in f.read().split()]
            if p == os.getpid():
                continue
            with open("/proc/%d/stat" % p) as f:
                name, rest = f.read().split("(", 1)[1].rsplit(")", 1)
            rest = rest.split()
            if rest[0] in "Z":                      # it has ended: work only while the thread that waits for it has not seen it
                if p in list(_reaped.values()):
                    out.append("%s (%d), which has just ended" % (name, p))
                continue
            _alive[0] += 1
            spent, was = int(rest[11]) + int(rest[12]), _ran.get(p)
            _ran[p] = spent
            busy = any(_task(p, t) in ("R", "D") for t in tids)
            if busy or was is None or spent != was or real() - _young.setdefault(p, real()) < YOUNG:
                out.append("%s (%d)" % (name, p))
        except OSError:
            continue
    return out


def _task(p, t):
    try:
        with open("/proc/%d/task/%s/stat" % (p, t)) as f:
            return f.read().rsplit(")", 1)[1].split()[0]
    except OSError:
        return None


def _where(t):
    """The thread's name and the line it is at."""
    f = sys._current_frames().get(t.ident)
    return "%s at %s:%s" % (t.name, os.path.basename(f.f_code.co_filename), f.f_lineno) if f else t.name


def _stand(clock):
    """Every thread and the lines it is at, for a person who asks why the clock was moved."""
    frames, out = sys._current_frames(), []
    for t in threading.enumerate():
        f, at = frames.get(t.ident), []
        while f and t is not ME[0]:
            at.append("%s:%s" % (os.path.basename(f.f_code.co_filename), f.f_lineno))
            f = f.f_back
        if at:
            r = clock._at_rest.get(t)
            out.append("%s %s [%s] %s" % (t.name, _state(t.native_id), "" if not r else r[0], " < ".join(at[:9])))
    return out


_had = {}                                       # thread -> the processor time it had at the last look


def _worked(tid):
    """Did it have the processor since the last look?  A thread that is ready and waits its turn for Python SLEEPS, by the
    system's word, as one with nothing to do; but it had its turn while this one napped between two looks."""
    try:
        with open("/proc/self/task/%d/schedstat" % tid) as f:
            now = f.read().split()[0]
    except OSError:
        return False                            # it has ended
    was, _had[tid] = _had.get(tid), now
    return now != was


def _look(clock):
    """-> (who works, the first hour one waits for)."""
    busy, hours = [], []
    for t in threading.enumerate():
        if t is ME[0]:
            continue
        r = clock._at_rest.get(t)
        if r:
            if r[1]() and (r[0] is None or clock._now[0] < r[0]):
                if r[0] is not None:
                    hours.append(r[0])
                continue
            busy.append(_where(t))
        elif t.native_id is None or _worked(t.native_id) or _state(t.native_id) in ("R", "D"):
            busy.append(_where(t))
    return busy, hours


def _holds(clock):
    """How many questions are kept open here, when every thread stands: one waits by the clock, or behind a lock of one that
    does.  (A thread between two questions of a page is in no do_GET or do_POST.)"""
    frames, n = sys._current_frames(), 0
    for t in threading.enumerate():
        if "process_request_thread" not in t.name:
            continue
        if t in clock._at_rest:                 # (also before the question is read: a look at the first byte of a line)
            n += 1
            continue
        f = frames.get(t.ident)
        while f and not f.f_code.co_name.startswith("do_"):
            if f.f_code.co_name == "create_connection" or f.f_code.co_filename.endswith("http/client.py"):
                f = None                        # it asks another server: whoever that is holds it
                break
            f = f.f_back
        n += f is not None
    return n


_reaped = {}                                    # thread -> the program it waits for


def _naps(clock):
    """subprocess waits for a program with a limit by napping between two looks at it.  Those naps are the computer's time,
    not the test's (the limit itself is the test's): by the test's clock a program that has ended was not seen to have."""
    import subprocess
    import time
    import types
    real = clock.REAL["sleep"]

    def nap(s):
        me, who = threading.get_ident(), sys._getframe(1).f_locals.get("self")
        _reaped[me] = getattr(who, "pid", None)
        try:
            real(min(s, .01))
        finally:
            _reaped.pop(me, None)
    subprocess.time = types.SimpleNamespace(**{**vars(time), "sleep": nap})


def _listen(line, clock):
    try:
        _listens(line, clock)
    except Exception as e:                      # noqa: BLE001 -- the suite must hear of it, not wait
        import traceback
        traceback.print_exc()
        try:
            line.sendall((json.dumps({"failed": "%s: %s" % (type(e).__name__, e)}) + "\n").encode("utf-8"))
        except OSError:
            pass


def _listens(line, clock):
    real = clock.REAL["sleep"]
    f = line.makefile("rw", encoding="utf-8")
    for said in f:
        said = json.loads(said)
        if said.get("tell"):
            f.write(json.dumps({"stand": _stand(clock)}) + "\n")
            f.flush()
            continue
        end, clock._now.till = int(said["now"] * 1000), None
        t0 = clock.REAL["perf_counter"]()
        _look(clock)
        real(0.0005)
        while True:
            busy, hours = _look(clock)
            programs = [] if busy else _children(clock.REAL["perf_counter"])
            if busy or programs:
                clock._tell()                   # (the hour may have come by a reading of the clock, which wakes nobody)
                if clock.REAL["perf_counter"]() - t0 > 2:           # said, and asked again: the suite counts how long
                    break
                real(0.0005 if busy else 0.003)
                continue
            due = [h for h in hours if h <= end]
            if clock._now[0] < end:             # each at ITS hour, and what it does done before the next one's
                clock._now[0] = max(clock._now[0], min(due) if due else end)
                clock._tell()
                real(0.0005)
                continue
            break
        clock._now.till = None if busy or programs else min(hours) if hours else 1 << 62
        f.write(json.dumps({"busy": busy + programs, "next": min(hours) / 1000 if hours else None, "holds": _holds(clock), "programs": _alive[0]}) + "\n")
        f.flush()


class _Hour(list):
    """The hour it is, of clock.py: the suite writes it into a file as it goes on, and it is read there.  So a server that has
    nothing to do is not asked at every step.  Never past the first hour one of its own threads waits for: that one is woken
    at its hour, by _listens."""
    page, till = None, None

    def __getitem__(self, i):
        at = list.__getitem__(self, i)
        if self.page is not None and self.till is not None:
            on = min(int(struct.unpack_from("d", self.page)[0] * 1000), self.till)
            if on > at:
                self[i] = at = on
        return at


def attach(path=None):
    """Called by bindfree.py before anything of Parseh's is read."""
    path = path or os.environ.get("PARSEH_TEST_CLOCK")
    if not path or ME[0]:
        return False
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import clock
    sys.path.pop(0)
    line = socket.socket(socket.AF_UNIX)
    line.connect(path)
    line.set_inheritable(False)
    clock.install()
    _naps(clock)
    # the hour it is where it is started: a suite's clock may be far behind the computer's by then, and a server ahead of it stands
    line.sendall((json.dumps({"pid": os.getpid()}) + "\n").encode("ascii"))
    said = b""
    while not said.endswith(b"\n"):
        got = line.recv(1)
        if not got:
            return False
        said += got
    clock._now[0] = int(json.loads(said)["start"] * 1000)
    clock._now = _Hour(clock._now)
    with open(os.path.join(os.path.dirname(path), "now"), "rb") as f:
        clock._now.page = mmap.mmap(f.fileno(), 8, access=mmap.ACCESS_READ)
    clock.mover = lambda: ME[0]                 # no thread of the harness moves the clock by waiting: the suite does
    ME[0] = threading.Thread(target=_listen, args=(line, clock), name="the suite's clock", daemon=True)
    ME[0].start()
    return True
