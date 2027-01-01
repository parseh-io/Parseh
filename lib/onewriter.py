# SPDX-License-Identifier: GPL-3.0-or-later
"""One writer at a time of a store on the disk, in this process and in any other (a0.8.11).

Two Parseh servers started by hand on one folder each kept their own threads apart (threading.RLock) and knew nothing
of each other: both read a word's schedule, and the later write erased the earlier's answer; both made a new lexicon
file, and the second failed on the first's tables.  `Lock(path)` is that RLock and, around its outermost `with`, the
operating system's own lock on a hidden file (`path`).  The system lets go of it when its process ends, however it
ends, so a killed server leaves nothing to clean: the file may stay, and holds nobody.

Where the folder of `path` is not there yet, or its file system has no locks, it is the RLock alone: no store is made
by asking for its lock, and no reader is refused.

`of(path)` is the one Lock of a path in this process, however the path is written: two for one file would wait for each
other for ever in a thread that takes both.  `At(where)` is a lock whose path is asked each time it is taken (a store
whose folder a test moves).

Standard library only.
"""
import os
import threading

try:
    import fcntl
except ImportError:                     # Windows
    fcntl = None
    import msvcrt


def _take(fh):
    if fcntl:
        fcntl.flock(fh, fcntl.LOCK_EX)
        return
    while True:
        fh.seek(0)
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
            return
        except OSError as e:
            if e.errno not in (11, 13, 36):     # EAGAIN, EACCES, EDEADLOCK: ten seconds of another's, once more
                raise


def _leave(fh):
    if not fcntl:                       # (a flock ends with its file)
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)


class Lock:
    """`with Lock(path):` re-entrant; one object a path, as an RLock."""

    def __init__(self, path):
        self.path = path
        self._mine = threading.RLock()
        self._deep = 0
        self._fh = None

    def __enter__(self):
        self._mine.acquire()
        self._deep += 1
        if self._deep == 1 and os.path.isdir(os.path.dirname(self.path)):
            try:
                self._fh = open(self.path, "a+b")
                _take(self._fh)
            except OSError:             # a file system without locks: this process's alone
                if self._fh is not None:
                    self._fh.close()
                self._fh = None
            except BaseException:       # the wait was interrupted: not held
                if self._fh is not None:
                    self._fh.close()
                self._fh = None
                self._deep = 0
                self._mine.release()
                raise
        return self

    def __exit__(self, *_exc):
        if self._deep == 1 and self._fh is not None:
            fh, self._fh = self._fh, None
            try:
                _leave(fh)
            except OSError:
                pass
            finally:
                fh.close()
        self._deep -= 1
        self._mine.release()
        return False


_ALL, _GUARD = {}, threading.Lock()


def of(path):
    """The one Lock of `path`."""
    folder, name = os.path.split(path)
    k = os.path.normcase(os.path.join(os.path.realpath(folder), name))
    with _GUARD:
        got = _ALL.get(k)
        if got is None:
            got = _ALL[k] = Lock(path)
        return got


def beside(folder):
    """The Lock of a folder, a hidden file beside it (a pair of the words door)."""
    return of(os.path.join(os.path.dirname(folder), ".%s.lock" % os.path.basename(folder)))


class At:
    """`with At(where):` the lock of where(), as it is at that moment; acquire() and release() are its two ends."""

    def __init__(self, where):
        self._where = where
        self._held = threading.local()

    def __enter__(self):
        lock = of(self._where())
        lock.__enter__()
        self._held.__dict__.setdefault("on", []).append(lock)
        return self

    def __exit__(self, *exc):
        return self._held.on.pop().__exit__(*exc)

    def acquire(self):
        self.__enter__()

    def release(self):
        self.__exit__()
