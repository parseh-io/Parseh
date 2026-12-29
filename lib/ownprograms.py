# SPDX-License-Identifier: GPL-3.0-or-later
"""NO PROGRAM OF PARSEH'S OUTLIVES IT (a0.8.8).

Parseh starts other programs all day: ffmpeg, a book's build, a narration's alignment, a translator, the hidden Chrome
that records a video by itself (lib/jobsrecord.py).  Each was ended by the thread that waited for it -- and when Parseh
was stopped that thread was gone before its program: Chrome, 11 to 15 processes of it, played on for minutes with
nobody listening.  Some modules keep a list of their own for this (lib/getstt.py stop_all and others); a program nobody
put on a list was nobody's.  So the server keeps ONE list, made where every program is started:

    watch()          from here on every subprocess this process starts is on the list (serve.py, at its start)
    leave(proc)      not this one: it is meant to outlive Parseh (the updater's helper, the person's file manager)
    end_all(wait)    Parseh is stopping: every program on the list that still runs is ended, with everything it
                     started; asked first, killed when it has not gone in `wait` seconds.  None is started after it.

By process id only, never by name.  A program's own children are found by their parent, and by the process group where
it has one of its own (a helper that lets go of its parent, as Chrome's does, stays in the group).  Windows' taskkill
/T does the same.  Standard library only.
"""
import errno
import os
import signal
import subprocess
import sys
import threading
import time

_REAL = subprocess.Popen
_LOCK = threading.RLock()           # the stop may come in a signal, on the thread that holds it
_LIST = {}                          # id(proc) -> proc: held, so that one nobody else holds is not forgotten
_CLOSED = {"by": None}              # the thread that is stopping Parseh, once it is


class _Program(_REAL):
    def __init__(self, *args, **kw):
        self._refuse()
        super().__init__(*args, **kw)
        with _LOCK:
            for k in [k for k, p in _LIST.items() if p.poll() is not None]:
                _LIST.pop(k)
            _LIST[id(self)] = self
        try:
            self._refuse()          # the stop came between the two: it did not see this one
        except OSError:
            end([self], 0)
            raise

    def _refuse(self):
        if _CLOSED["by"] not in (None, threading.get_ident()):
            raise OSError(errno.ECANCELED, "Parseh is stopping")


def watch():
    subprocess.Popen = _Program


def leave(proc):
    with _LOCK:
        _LIST.pop(id(proc), None)
    return proc


def _table():
    """Every process: {pid: (its parent, its group, when it started)}."""
    out = {}
    if sys.platform.startswith("linux"):
        for name in os.listdir("/proc"):
            if name.isdigit():
                try:
                    with open("/proc/%s/stat" % name, "rb") as fh:
                        f = fh.read().rpartition(b")")[2].split()
                except OSError:
                    continue        # gone meanwhile
                if f and f[0] not in (b"Z", b"X"):
                    out[int(name)] = (int(f[1]), int(f[2]), f[19])
        return out
    got = _REAL(["ps", "-axo", "pid=,ppid=,pgid=,stat=,lstart="], stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL).communicate(timeout=10)[0]
    for line in got.splitlines():
        f = line.split(None, 4)
        if len(f) == 5 and not f[3].startswith(b"Z"):
            out[int(f[0])] = (int(f[1]), int(f[2]), f[4])
    return out


def _family(procs):
    """The programs and all they started, still running: {pid: when it started}."""
    table, me = _table(), os.getpid()
    roots = {p.pid for p in procs}
    fam = {pid for pid, (_, group, _t) in table.items() if pid in roots or group in roots}
    while True:
        more = {pid for pid, (parent, _g, _t) in table.items() if parent in fam} - fam
        if not more:
            break
        fam |= more
    return {pid: table[pid][2] for pid in fam if pid != me}


def _signal(pids, sig):
    for pid in pids:
        try:
            os.kill(pid, sig)
        except OSError:
            pass


def end(procs, wait=2.0):
    """These programs ended, with all they started."""
    procs = [p for p in procs if p.poll() is None]
    if not procs:
        return
    if os.name == "nt":
        for p in procs:
            try:
                _REAL(["taskkill", "/F", "/T", "/PID", str(p.pid)], stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).wait(10)
            except (OSError, subprocess.SubprocessError):
                pass
        return
    try:
        fam = _family(procs)
    except (OSError, ValueError, subprocess.SubprocessError):      # no list of processes here: the programs themselves
        for p in procs:
            p.terminate()
        time.sleep(min(wait, 0.5))
        for p in procs:
            p.kill()
        return

    def left():
        for p in procs:
            p.poll()                # reaped, or it would be there for ever
        now = _table()
        return [pid for pid, born in fam.items() if pid in now and now[pid][2] == born]
    _signal(fam, signal.SIGTERM)
    until = time.monotonic() + wait
    while left() and time.monotonic() < until:
        time.sleep(0.05)
    _signal(left(), signal.SIGKILL)
    until = time.monotonic() + 1
    while left() and time.monotonic() < until:
        time.sleep(0.02)


def end_all(wait=2.0):
    _CLOSED["by"] = threading.get_ident()
    with _LOCK:
        procs = list(_LIST.values())
    end(procs, wait)
