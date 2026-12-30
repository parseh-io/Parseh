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
import os
import socket
import sys
import threading

ME = [None]                                     # the thread that listens to the suite: it moves the clock


def _state(tid):
    try:
        with open("/proc/self/task/%d/stat" % tid) as f:
            return f.read().rsplit(")", 1)[1].split()[0]
    except OSError:
        return None                             # it has ended


_ran = {}                                       # pid -> the processor time it had at the last look
_young = {}                                     # pid -> when it was first seen: for its first YOUNG seconds a program is at work
YOUNG = 5                                       # (it may wait for the disk or a card, which no state of its tells)


def _children(real):
    """The programs this process started and that work: they run, or have run since the last look."""
    out, todo = [], [os.getpid()]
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
            if rest[0] in "Z":
                continue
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
    return "%s at %s:%d" % (t.name, os.path.basename(f.f_code.co_filename), f.f_lineno) if f else t.name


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
        elif t.native_id is None or _state(t.native_id) in ("R", "D"):
            busy.append(_where(t))
    return busy, hours


def _holds(clock):
    """How many questions of a page are kept open here: their threads wait by the clock."""
    return sum(1 for t in list(clock._at_rest) if "process_request_thread" in t.name)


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
    f.write(json.dumps({"pid": os.getpid()}) + "\n")
    f.flush()
    for said in f:
        end = int(json.loads(said)["now"] * 1000)
        t0 = clock.REAL["perf_counter"]()
        while True:
            busy, hours = _look(clock)
            programs = [] if busy else _children(clock.REAL["perf_counter"])
            if busy or programs:
                if clock.REAL["perf_counter"]() - t0 > 2:           # said, and asked again: the suite counts how long
                    break
                real(0.0003 if busy else 0.003)
                continue
            due = [h for h in hours if h <= end]
            if clock._now[0] < end:             # each at ITS hour, and what it does done before the next one's
                clock._now[0] = max(clock._now[0], min(due) if due else end)
                clock._tell()
                continue
            break
        f.write(json.dumps({"busy": busy + programs, "next": min(hours) / 1000 if hours else None, "holds": _holds(clock)}) + "\n")
        f.flush()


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
    clock._now[0] = int(clock.REAL["time"]() * 1000000)
    clock.mover = lambda: ME[0]                 # no thread of the harness moves the clock by waiting: the suite does
    ME[0] = threading.Thread(target=_listen, args=(line, clock), name="the suite's clock", daemon=True)
    ME[0].start()
    return True
