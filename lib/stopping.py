# SPDX-License-Identifier: GPL-3.0-or-later
"""A CANCEL STOPS THE WORK, WHATEVER KIND IT IS (a0.8.8; docs/sync.md "A job cancelled while it runs").

A job lent by a paired computer (lib/syncjobs.py) runs here on a thread.  When its asker cancels it, or takes it back,
what it is doing has to end: a book build, a drawing, an alignment, an estimate went on to the end before.  One
mechanism for them all: the thread that works says how it learns of the cancel, and the work asks through this module.

    with stopping.job(stopped):       stopped() -> True once it is to stop.  This thread, and no other
        stopping.run(cmd, …)          subprocess.run, its program ended within LOOK seconds of the cancel -> Stopped
        with stopping.started(cmd, …) as p:   the same for a Popen whose output is read as it comes
        stopping.check()              in work of this process, between two steps -> Stopped
        with stopping.whole(paths):   a stop in the middle puts these files and folders back as they were
        pool.submit(stopping.here(fn), …)     fn on another thread, under this thread's job
    stopping.ending(proc, kill)       a program somebody else starts and knows how to end (lib/latexdraw.py)
    stopping.end_all()                Parseh is stopping: every program started here that still runs is ended

WITH NO JOB ROUND IT, `run` IS subprocess.run and `started` is subprocess.Popen: a build pressed on this computer's own
page is what it always was, with the terminal's and the service's signals.

A PROGRAM OF A JOB HAS A PROCESS GROUP OF ITS OWN (build.sh runs lualatex, a sheet runs a TeX), so that all of it is
ended and nothing else.  Parseh's own Ctrl-C and SIGTERM then no longer reach it: end_all() does, at exit (atexit, which
serve.py's SIGTERM and Ctrl-C both come to) and at the terminal's closing (SIGHUP, which would end Python with no exit
at all).  On Windows no group is made: the tree is ended by one taskkill."""
import atexit
import contextlib
import os
import shutil
import signal
import subprocess
import tempfile
import threading

WIN = os.name == "nt"
LOOK = 0.3                      # seconds between two looks at the cancel, while a program runs
_HERE = threading.local()       # .stopped: how this thread's job learns of its cancel
_LOCK = threading.RLock()       # taken by a signal's handler too, on the main thread
_RUNNING = set()                # the programs of jobs, each the head of its group
_ENDED = False                  # end_all() was called: nothing more is started for a job


class Stopped(Exception):
    """The job was cancelled, and what it was doing has ended."""


@contextlib.contextmanager
def job(stopped):
    """This thread works for a job; stopped() says whether it was cancelled.  None: for nobody's job."""
    was = getattr(_HERE, "stopped", None)
    _HERE.stopped = stopped
    try:
        yield
    finally:
        _HERE.stopped = was


def here(fn):
    """fn, to be run on another thread under this thread's job."""
    stopped = getattr(_HERE, "stopped", None)
    if stopped is None:
        return fn

    def under(*a, **k):
        with job(stopped):
            return fn(*a, **k)
    return under


def asker():
    """What says whether this thread's job is to stop, to be asked on any thread."""
    return getattr(_HERE, "stopped", None) or (lambda: False)


def check():
    if asker()():
        raise Stopped("cancelled")


def _kill(proc):
    try:
        if WIN:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, timeout=10)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):
        with contextlib.suppress(OSError):
            proc.kill()


@contextlib.contextmanager
def ending(proc, kill=_kill):
    """While this holds, `proc` is ended by kill(proc) once this thread's job is cancelled, and Stopped raised.  A
    program that came to its own end is not said to be stopped: what it made is whole."""
    stopped = getattr(_HERE, "stopped", None)
    if stopped is None:
        yield
        return
    over, killed = threading.Event(), []

    def look():
        while not over.wait(LOOK):
            if stopped():
                killed.append(True)
                kill(proc)
                return
    t = threading.Thread(target=look, name="stopping", daemon=True)
    t.start()
    try:
        yield
    finally:
        over.set()
        t.join()
    if killed:
        raise Stopped("cancelled")


@contextlib.contextmanager
def started(cmd, **kw):
    """subprocess.Popen(cmd, **kw), to be read and waited for inside; in a job, ended with it."""
    if getattr(_HERE, "stopped", None) is None:
        yield subprocess.Popen(cmd, **kw)
        return
    check()
    if not WIN:
        kw["start_new_session"] = True
    with _LOCK:                                 # one that end_all() does not see is never started
        if _ENDED:
            raise Stopped("Parseh is stopping")
        proc = subprocess.Popen(cmd, **kw)
        _RUNNING.add(proc)
    try:
        with ending(proc):
            yield proc
    except BaseException:
        if proc.poll() is None:                 # its reader failed, or its time was up
            _kill(proc)
            proc.wait()
        raise
    finally:
        with _LOCK:
            _RUNNING.discard(proc)
        for f in (proc.stdout, proc.stderr, proc.stdin):
            if f is not None:
                with contextlib.suppress(OSError):
                    f.close()


def run(cmd, **kw):
    """subprocess.run(cmd, **kw), and nothing else where no job is round it."""
    if getattr(_HERE, "stopped", None) is None:
        return subprocess.run(cmd, **kw)
    said, timeout, must = kw.pop("input", None), kw.pop("timeout", None), kw.pop("check", False)
    if said is not None:
        kw["stdin"] = subprocess.PIPE
    if kw.pop("capture_output", False):
        kw.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    with started(cmd, **kw) as p:
        try:
            out, err = p.communicate(said, timeout=timeout)
        except subprocess.TimeoutExpired as e:
            _kill(p)
            e.stdout, e.stderr = p.communicate()
            raise
    done = subprocess.CompletedProcess(p.args, p.returncode, out, err)
    if must:
        done.check_returncode()
    return done


def _remove(path):
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path, ignore_errors=True)
    else:
        with contextlib.suppress(OSError):
            os.remove(path)


def _copy(src, dst):
    if os.path.isdir(src):
        shutil.copytree(src, dst, symlinks=True)
    else:
        shutil.copy2(src, dst)


@contextlib.contextmanager
def whole(paths):
    """What a job writes over is whole after a stop too: these files and folders are kept aside while it works, and
    put back when it was cancelled in the middle; one that was not there is not there after.  A PDF half written over
    the last good one would be all a person has.  Nothing at all where no job is round it."""
    if getattr(_HERE, "stopped", None) is None:
        yield
        return
    paths = [os.path.abspath(str(p)) for p in paths]
    aside = tempfile.mkdtemp(prefix="parseh-job-")
    try:
        for n, p in enumerate(paths):
            if os.path.exists(p):
                _copy(p, os.path.join(aside, str(n)))
        try:
            yield
        except BaseException:
            if asker()():
                for n, p in enumerate(paths):
                    kept = os.path.join(aside, str(n))
                    new = os.path.join(os.path.dirname(p), ".%s.back" % os.path.basename(p))
                    _remove(new)
                    if os.path.exists(kept):
                        _copy(kept, new)
                    if not os.path.exists(kept) or os.path.isdir(p):
                        _remove(p)
                    if os.path.exists(kept):
                        os.replace(new, p)
            raise
    finally:
        shutil.rmtree(aside, ignore_errors=True)


def end_all():
    """Parseh is stopping: every program a job started and that still runs is ended, and none is started after.
    Called more than once, and with nothing running, it does nothing."""
    global _ENDED
    with _LOCK:
        _ENDED = True
        running = list(_RUNNING)
    for proc in running:
        _kill(proc)


atexit.register(end_all)


def _window_closed(num, frame):
    end_all()
    signal.signal(num, signal.SIG_DFL)          # and then what it always did
    os.kill(os.getpid(), num)


# the terminal's window closed: only where nobody else answers it (nohup and a service ignore it, and go on)
if not WIN and threading.current_thread() is threading.main_thread():
    with contextlib.suppress(ValueError, AttributeError, OSError):
        if signal.getsignal(signal.SIGHUP) is signal.SIG_DFL:
            signal.signal(signal.SIGHUP, _window_closed)
