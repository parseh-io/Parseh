# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT PARSEH STARTED ENDS WHEN IT SHOULD (a0.8.8; docs/sync.md "A job cancelled while it runs"): the work of a job with
its cancel, whatever kind it is; and a build whose last whole PDF is to stay when Parseh is stopped.

A job lent by a paired computer (lib/syncjobs.py) runs here on a thread.  When its asker cancels it, or takes it back,
what it is doing has to end: a book build, a drawing, an alignment, an estimate went on to the end before.  The thread
that works says how it learns of the cancel, and starts its programs through this module.  A build pressed on a page here
is nobody's job, and goes through it for what it writes over: when Parseh is stopped in the middle, the last whole PDF is
put back.  EVERY OTHER PROGRAM OF PARSEH'S is ended at its stop by lib/ownprograms.py, which asks first.

    with stopping.job(stopped):       stopped() -> True once it is to stop.  This thread, and no other
    with stopping.ours():             nobody's job: no cancel ends it, Parseh's own end does
        stopping.run(cmd, ...)        subprocess.run, its program ended within LOOK seconds of the cancel -> Stopped
        with stopping.started(cmd, ...) as p:   the same for a Popen whose output is read as it comes
        stopping.check()              in work of this process, between two steps -> Stopped
        with stopping.whole(paths, again):   a stop in the middle puts these files and folders back as they were
        pool.submit(stopping.here(fn), ...)     fn on another thread, under this thread's job
    stopping.ending(proc, kill)       a program somebody else starts and knows how to end (lib/latexdraw.py)
    stopping.end_all()                Parseh is stopping: every program started here that still runs is ended, and what
                                      was in the middle of being written over is put back whole

WITH NEITHER ROUND IT, `run` IS subprocess.run and `started` is subprocess.Popen.

A PROGRAM STARTED HERE HAS A PROCESS GROUP OF ITS OWN (build.sh runs lualatex, a sheet runs a TeX), so that all of it is
ended and nothing else.  Parseh's own Ctrl-C and SIGTERM then do not reach it: end_all() does, at exit (atexit, which
serve.py's SIGTERM and Ctrl-C both come to) and at the terminal's closing (SIGHUP, which would end Python with no exit
at all).  On Windows no group is made: the tree is ended by one taskkill."""
import atexit
import contextlib
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

WIN = os.name == "nt"
LOOK = 0.3                      # seconds between two looks at the cancel, while a program runs
_HERE = threading.local()       # .stopped: how this thread's job learns of its cancel
_LOCK = threading.RLock()       # taken by a signal's handler too, on the main thread
_RUNNING = set()                # the programs started here, each the head of its group
_KEPT = []                      # what whole() keeps aside, now
_ENDED = False                  # end_all() was called: nothing more is started


class Stopped(Exception):
    """The job was cancelled, and what it was doing has ended."""


class Ended(Stopped, OSError):
    """Parseh is stopping: no program is started any more (an OSError too, as one the system will not start is)."""


def NEVER():
    return False


@contextlib.contextmanager
def job(stopped):
    """This thread works for a job; stopped() says whether it was cancelled.  None: for nobody's job."""
    was = getattr(_HERE, "stopped", None)
    _HERE.stopped = stopped
    try:
        yield
    finally:
        _HERE.stopped = was


def ours():
    """What this thread starts is nobody's job: Parseh's own end ends it, and nothing else."""
    return job(NEVER)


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
    return getattr(_HERE, "stopped", None) or NEVER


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


def _gone(proc, secs=2.0):
    """After _kill: until nothing of its group is there, and so nothing of it still writes."""
    end = time.monotonic() + secs
    while time.monotonic() < end:
        proc.poll()
        if WIN:
            if proc.returncode is not None:
                return
        else:
            try:
                os.killpg(proc.pid, 0)
            except OSError:
                return
        time.sleep(0.02)


@contextlib.contextmanager
def ending(proc, kill=_kill):
    """While this holds, `proc` is ended by kill(proc) once this thread's job is cancelled, and Stopped raised.  A
    program that came to its own end is not said to be stopped: what it made is whole."""
    stopped = getattr(_HERE, "stopped", None)
    if stopped is None or stopped is NEVER:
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
    """subprocess.Popen(cmd, **kw), to be read and waited for inside; in a job, ended with it; and with Parseh."""
    if getattr(_HERE, "stopped", None) is None:
        yield subprocess.Popen(cmd, **kw)
        return
    check()
    if not WIN:
        kw["start_new_session"] = True
    with _LOCK:                                 # one that end_all() does not see is never started
        if _ENDED:
            raise Ended("Parseh is stopping")
        proc = subprocess.Popen(cmd, **kw)
        _RUNNING.add(proc)
    try:
        with ending(proc):
            yield proc
    except BaseException as e:
        if proc.poll() is None:                 # its reader failed, or its time was up
            _kill(proc)
            proc.wait()
        if isinstance(e, Stopped):
            _gone(proc)
        raise
    finally:
        with _LOCK:
            _RUNNING.discard(proc)
        for f in (proc.stdout, proc.stderr, proc.stdin):
            if f is not None:
                with contextlib.suppress(OSError):
                    f.close()


def run(cmd, **kw):
    """subprocess.run(cmd, **kw), and nothing else where neither job() nor ours() is round it."""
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


class _Aside:
    """Files and folders as they were, until the work that writes over them is over: copied to a folder of their own,
    or (`again`) only renamed where they are."""

    def __init__(self, paths, again=()):
        self.paths = [os.path.abspath(str(p)) for p in paths]
        self.again = [os.path.abspath(str(p)) for p in again]
        self.dir = tempfile.mkdtemp(prefix="parseh-job-")
        self.over = self.put = False
        try:
            for n, p in enumerate(self.paths):
                if os.path.exists(p):
                    _copy(p, os.path.join(self.dir, str(n)))
            for p in self.again:
                _remove(self._beside(p))        # of a Parseh killed outright in the middle
                if os.path.exists(p):
                    os.rename(p, self._beside(p))
        except BaseException:
            self.end(True)
            raise

    def end(self, back):
        """Once, by whoever comes first: the thread that works, or end_all()."""
        with _LOCK:
            if self.over:
                return
            self.over = True
            if back:
                self.put = True
                for n, p in enumerate(self.paths):
                    self._put(os.path.join(self.dir, str(n)), p)
                for p in self.again:
                    _remove(p)
                    with contextlib.suppress(OSError):
                        os.rename(self._beside(p), p)
            for p in self.again:
                _remove(self._beside(p))
            shutil.rmtree(self.dir, ignore_errors=True)

    @staticmethod
    def _beside(p):
        return os.path.join(os.path.dirname(p), ".%s.kept" % os.path.basename(p))

    @staticmethod
    def _put(kept, p):
        new = os.path.join(os.path.dirname(p), ".%s.back" % os.path.basename(p))
        try:
            _remove(new)
            if not os.path.exists(kept):
                return _remove(p)
            _copy(kept, new)
            if os.path.isdir(p):
                _remove(p)
            os.replace(new, p)
        except OSError:                         # one that cannot be put back does not keep the others from it
            _remove(new)


@contextlib.contextmanager
def whole(paths, again=()):
    """What is written over here is whole after a stop too: these files and folders are kept aside meanwhile, and put
    back when the job was cancelled, or Parseh stopped, in the middle; one that was not there is not there after.  A PDF
    half written over the last good one would be all a person has.  `again`: folders the work makes again from nothing,
    moved aside and not copied (a document's pictures may be hundreds of MB): they are not there meanwhile.  Nothing at
    all where neither job() nor ours() is round it."""
    if getattr(_HERE, "stopped", None) is None:
        yield
        return
    aside = _Aside(paths, again)
    with _LOCK:
        _KEPT.append(aside)
    try:
        yield
    except BaseException:
        aside.end(_ENDED or asker()())
        raise
    else:
        aside.end(_ENDED)
        if aside.put:
            raise Ended("Parseh is stopping")   # what was made is not there: nobody is to say it was
    finally:
        with _LOCK:
            _KEPT.remove(aside)


def end_all():
    """Parseh is stopping: every program started here that still runs is ended, none is started after, and what was
    being written over is put back.  Called more than once, and with nothing running, it does nothing."""
    global _ENDED
    with _LOCK:
        _ENDED = True
        running, kept = list(_RUNNING), list(_KEPT)
        for proc in running:
            _kill(proc)
        for proc in running if kept else ():
            _gone(proc)
        for aside in kept:
            aside.end(True)


atexit.register(end_all)


def _window_closed(num, frame):
    """As SIGTERM: out by the ordinary way, so that every part that stops its own programs at exit does so."""
    signal.signal(num, signal.SIG_IGN)
    end_all()
    sys.exit(128 + num)


# the terminal's window closed: only where nobody else answers it (nohup and a service ignore it, and go on)
if not WIN and threading.current_thread() is threading.main_thread():
    with contextlib.suppress(ValueError, AttributeError, OSError):
        if signal.getsignal(signal.SIGHUP) is signal.SIG_DFL:
            signal.signal(signal.SIGHUP, _window_closed)
