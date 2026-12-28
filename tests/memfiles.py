# SPDX-License-Identifier: GPL-3.0-or-later
"""WHERE A RUN'S FILES ARE: IN MEMORY WHERE THE COMPUTER HAS IT (a0.8.8; tests/run.py and tests/run_browser.py).

What a test writes is thrown away at its end, and Parseh asks the disk to have it (fsync) at every record of a sync:
test_sync_exchange asks 17,919 times, and takes 971 to 1800 s on a 7200-rpm disk and 8 s in memory (2026-12-28).  So
both runners put a run's folder -- each module's sandbox and TMPDIR, each slot's copy of the checkout, each suite's
TMPDIR and browser profile -- in /dev/shm, Linux's memory folder, one folder a run, removed at its end.  Logs and
records stay where --record and --out say, on the disk.

    --files auto     (the default) in memory; on the disk, said in one line, where the computer has no /dev/shm or one
                     too small for the run (macOS, Windows, a container); on the disk for the timing tier, whose numbers
                     are a disk's
    --files memory   in memory or not at all: the run is refused where it cannot be
    --files disk     the old place, TMPDIR

    with memfiles.place(need, files, disk_base) as at:      at.path, at.memory, at.said, at.peak

THE LIMIT.  A run says what it needs (its NEED below, measured) and is REFUSED (Refused, the runners' exit 2) when
/dev/shm or the computer's free memory has less, before anything runs: a memory folder that fills up in the middle
makes reds that look like Parseh's.  The run's folder is measured every two seconds and its largest size is said and
kept in the record ("memory").

A TMPDIR ALREADY IN MEMORY is kept (a runner started by a test of the other runner is in that test's sandbox).

WHAT A KILLED RUN LEAVES.  A run ended by Ctrl-C or SIGTERM ends what it started (LIVE) and removes its folder.  One
ended by SIGKILL cannot: each folder holds a file its run keeps locked, and the next run removes the folders of ours
whose lock nobody holds.

A TEST THAT NEEDS A REAL DISK finds one in PARSEH_TEST_DISK, a folder of the run's own on the disk (removed too).
"""
import contextlib
import os
import shutil
import signal
import sys
import tempfile
import threading
from pathlib import Path

try:
    import fcntl
except ImportError:                                     # Windows: no /dev/shm either
    fcntl = None

SHM = "/dev/shm"
PREFIX = "parseh-run-"
ALIVE = ".alive"
GB = 1 << 30
MEMORY_FS = ("tmpfs", "ramfs")
LIVE = set()                                            # the process groups running now (the runners add and discard)


class Refused(Exception):
    """The run is not started: its text says why and what to do."""


def fs_of(path):
    """The type of the file system `path` is on (Linux's /proc/mounts), or "" where that is not known."""
    try:
        rows = [line.split() for line in Path("/proc/mounts").read_text(encoding="utf-8").splitlines()]
    except OSError:
        return ""
    p, best = os.path.realpath(str(path)), ("", "")
    for r in rows:
        at = r[1].encode().decode("unicode_escape")
        if (p == at or p.startswith(at.rstrip("/") + "/")) and len(at) >= len(best[0]):
            best = (at, r[2])
    return best[1]


def in_memory(path):
    return fs_of(path) in MEMORY_FS


def _available():
    """The memory the computer can still give (MemAvailable), in bytes, or None."""
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError):
        pass
    return None


def gb(n):
    return "%.1f GB" % (n / GB) if n >= GB else "%d MB" % (n >> 20)


def size_of(folder):
    """What a folder holds, in bytes of its file system; links are links, a file gone meanwhile is nothing."""
    total, todo = 0, [str(folder)]
    while todo:
        try:
            with os.scandir(todo.pop()) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            todo.append(e.path)
                        else:
                            total += e.stat(follow_symlinks=False).st_blocks * 512
                    except OSError:
                        continue
        except OSError:
            continue
    return total


def sweep(shm=SHM):
    """The folders of killed runs removed -> their names.  Only ours (PREFIX, a lock file of this user's), and only
    those whose lock nobody holds."""
    gone = []
    if fcntl is None:
        return gone
    for d in sorted(Path(shm).glob(PREFIX + "*")):
        try:
            if d.is_symlink() or d.stat().st_uid != os.getuid():
                continue
            with open(d / ALIVE, "r+") as fh:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                shutil.rmtree(d, True)
                gone.append(d.name)
        except OSError:                                 # held (a run going on), or no lock file: not ours to judge
            continue
    return gone


def asked(files, tier):
    """--files as given, with "auto" read for the tier: the timing tier's numbers are a disk's."""
    return "disk" if files == "auto" and tier == "timing" else files


def choose(need, files="auto", disk_base=None, shm=SHM):
    """(the folder a run's folder goes in, is it in memory, the line that says why)."""
    disk = str(disk_base or os.environ.get("TMPDIR") or tempfile.gettempdir())
    if files == "disk":
        return disk, in_memory(disk), "files where TMPDIR says, %s (--files disk)" % disk
    if os.environ.get("TMPDIR") and in_memory(disk):
        return disk, True, "files in memory already: TMPDIR is %s" % disk
    why = None
    if not os.path.isdir(shm) or not in_memory(shm) or not os.access(shm, os.W_OK):
        why = "this computer has no memory folder (%s)" % shm
    else:
        st = os.statvfs(shm)
        if st.f_blocks * st.f_frsize < need:
            why = "%s holds %s in all and the run needs %s" % (shm, gb(st.f_blocks * st.f_frsize), gb(need))
    if why:
        if files == "memory":
            raise Refused("--files memory: " + why)
        return disk, False, "files on the disk, in %s: %s" % (disk, why)
    free = st.f_bavail * st.f_frsize
    avail = _available()
    for have, what in ((free, "%s has %%s free" % shm), (avail, "the computer has %s of memory free")):
        if have is not None and have < need:
            raise Refused("the run needs %s in memory and %s. Free some, run fewer at once, or put the files on "
                          "the disk (--files disk, many times slower)" % (gb(need), what % gb(have)))
    return shm, True, "files in memory, in %s (%s free; the run needs up to %s)" % (shm, gb(free), gb(need))


class Place:
    def __init__(self, path, memory, said, disk):
        self.path, self.memory, self.said, self.disk = Path(path), memory, said, disk
        self.peak = 0
        self.at_end = []                                # what else a run undoes when it is ended (git worktree prune)
        self._stop = threading.Event()
        self._lock = None

    def _watch(self, every):
        while not self._stop.is_set():
            self.peak = max(self.peak, size_of(self.path))
            self._stop.wait(every)

    def record(self):
        """The record's "memory" block: where the files were, and the largest the run's folder was."""
        return {"files": "memory" if self.memory else "disk", "folder": str(self.path.parent), "peak": self.peak}

    def peak_line(self):
        return "the run's files took %s at most (%s)" % (gb(self.peak), "memory" if self.memory else "disk")


@contextlib.contextmanager
def place(need, files="auto", disk_base=None, every=2.0, shm=SHM):
    """The run's own folder, for the length of the `with`: made, watched, removed."""
    base, memory, said = choose(need, files, disk_base, shm)
    swept = sweep(shm) if memory and base == shm else []
    if swept:
        said += "; removed what a killed run left: " + ", ".join(swept)
    root = Path(tempfile.mkdtemp(prefix=PREFIX, dir=base))
    disk_root = str(disk_base or os.environ.get("TMPDIR") or tempfile.gettempdir())
    at = Place(root, memory, said, root)
    if fcntl is not None:
        at._lock = open(root / ALIVE, "w")
        fcntl.flock(at._lock, fcntl.LOCK_EX)
    if memory and not in_memory(disk_root):
        at.disk = Path(tempfile.mkdtemp(prefix=PREFIX, dir=disk_root))

    def clean():
        for f in at.at_end:
            with contextlib.suppress(Exception):
                f()
        for d in {at.path, Path(at.disk)}:
            shutil.rmtree(d, True)

    def ended(signum, _frame):
        for pgid in list(LIVE):
            with contextlib.suppress(OSError):
                os.killpg(pgid, signal.SIGKILL)
        clean()
        sys.stderr.write("the run was ended by signal %d: what it started is stopped, its folder removed\n" % signum)
        sys.stderr.flush()
        os._exit(128 + signum)

    was = {}
    for name in ("SIGINT", "SIGTERM", "SIGHUP"):
        with contextlib.suppress(ValueError, AttributeError, OSError):      # not the main thread; no such signal here
            was[getattr(signal, name)] = signal.signal(getattr(signal, name), ended)
    watcher = threading.Thread(target=at._watch, args=(every,), daemon=True)
    watcher.start()
    try:
        yield at
    finally:
        at._stop.set()
        watcher.join(10)
        clean()
        if at._lock is not None:
            at._lock.close()
        for s, h in was.items():
            signal.signal(s, h)
