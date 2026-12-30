# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A SYNC ASKS OF THE DISK WHEN MANY FILES ARRIVE AT ONCE (lib/syncexchange.py Pull.prefetch_blobs).  Until a0.8.8 it flushed the whole
filesystem (syncfs), which waits for whatever a build, a download or a backup has not yet put there: the sync stood still meanwhile.  Looked
at is what was ASKED, of which files and in which order: the same on a busy disk and an idle one, so no second is counted."""
import os
import threading

from fn import test


class Libc:
    """ctypes.CDLL's stand-in: the real library, each call it is given told to `tell(name, first argument)`."""

    def __init__(self, real, tell):
        self.__dict__.update(real=real, tell=tell)

    def __getattr__(self, name):
        f, tell = getattr(self.real, name), self.tell

        class Call:
            def __setattr__(self, k, v):
                setattr(f, k, v)

            def __call__(self, *a):
                tell(name, a[0] if a else None)
                return f(*a)
        return Call()


@test("many files arriving at once")
def _(t):
    import ctypes
    import hashlib
    import syncexchange
    import wordstore
    t.stand()
    texts = [b"exercise %d\n" % i for i in range(40)]
    sha = {hashlib.sha256(x).hexdigest(): x for x in texts}
    seen, cdll, replace = [], ctypes.CDLL, os.replace

    def name(fd):
        return os.path.realpath("/proc/self/fd/%d" % fd) if isinstance(fd, int) else fd

    def place(a, b):
        seen.append(("place", os.path.realpath(a), threading.current_thread()))
        replace(a, b)
        seen.append(("placed", os.path.realpath(b), None))
    os.fsync = lambda fd: seen.append(("fsync", name(fd), threading.current_thread()))
    os.sync = lambda: seen.append(("sync", None, None))
    os.replace = place
    ctypes.CDLL = lambda *a, **k: Libc(cdll(*a, **k), lambda what, fd: seen.append((what, name(fd), None)))
    wordstore._SRF.clear()

    class Pull(syncexchange.Pull):
        def _call(self, op, payload):
            want = payload["shas"]
            return {"ok": True, "files": [{"sha": s, "size": len(sha[s])} for s in want]}, b"".join(sha[s] for s in want)
    Pull("the partner").prefetch_blobs(list(sha))

    d = os.path.realpath(syncexchange._incoming())
    t.eq(sorted(os.listdir(d)), sorted(sha), "every file is in place under its name, and nothing else is there")
    t.eq({s: open(os.path.join(d, s), "rb").read().decode() for s in sha}, {s: x.decode() for s, x in sha.items()}, "each with what was sent")
    files = {p for what, p, _ in seen if what == "place"}
    t.eq(len(files), 40, "each was put in place whole, from a file of its own beside it")
    t.eq([x[:2] for x in seen if x[0] not in ("place", "placed", "fsync", "sync_file_range")], [], "the whole filesystem is never flushed")
    t.eq([x[:2] for x in seen if x[0] in ("fsync", "sync_file_range") and x[1] not in files | {d}], [], "no file but these is flushed")
    first = [x[0] for x in seen].index("place")
    t.eq({p for what, p, _ in seen[:first] if what == "fsync"}, files, "every one is on the disk before the first is put in place")
    t.lacks([who for what, _, who in seen[:first] if what == "fsync"], threading.current_thread(), "and they are flushed beside one another, not one after another")
    out = [i for i, x in enumerate(seen) if x[0] == "sync_file_range"]
    if out:                                                                # Linux
        t.eq({seen[i][1] for i in out}, files, "their data goes out together")
        t.ok(max(out) < [x[0] for x in seen].index("fsync"), "before the first is waited for")
    t.eq([x[:2] for x in seen][-1], ("fsync", d), "last the folder, which holds their names")
