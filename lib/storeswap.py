# SPDX-License-Identifier: GPL-3.0-or-later
"""MANY FILES OF A STORE CHANGED TOGETHER, OR NOT AT ALL (a0.8.11; docs/words-files.md "Putting a file in").

    storeswap.ready(root)                      what an earlier change left is undone first; Stuck where it cannot be
    storeswap.apply(root, writes, deletes, seen)   {"it-en/pair.json": bytes, ...}, ["it-en/schedule/cane.json", ...]
    storeswap.recover(root)                    at the start of the server: what a kill cut in the middle is undone

A backup put back is thousands of small files, and a power cut, a full disk or an Android that stops the app may come
between any two of them.  So: every new file is written beside the store first (`<root>/.swap-<id>/`), with a copy of
every file it will replace or delete; then a journal naming them all, each with the checksum of what was there and of
what comes, is put on the disk; only then are they put in place, one rename each.  While the journal is there the change
is not done, and undoing it puts the store back as it was.  The journal's removal is the one moment the change is done.

NOTHING WRITTEN BY ANOTHER HAND IS EVER REPLACED.  Going forward, a file that is no longer what the plan was made from
(`seen`) stops the change.  Going back, a file is touched only while it is what this change put there: one that is as it
was is left alone, so an undo does nothing it need not; one that is neither was written since (a word answered), and it
stays, what was there before it being kept in `<root>/.before-<id>/`.

A FILE THAT CANNOT GO BACK (its folder refuses it) stops none of the others.  It stays in the journal, which then names
that file alone; whoever asked is told which (Stuck), the next start tries again, and no other change is begun over it.

ONE AT A TIME, in this process and any other on the folder: `<root>/.swap.lock` (lib/onewriter.py), taken inside the
store's own locks, which the caller holds from reading what is here to the end.  So a Parseh that starts while another
puts a backup back waits for it, and finds nothing to undo.

The folders begin with a dot, so no walker of a store (the door's, the sync's, the backups') ever looks in them.
Standard library, lib/onewriter.py and lib/synctouch.py only."""
import hashlib
import json
import os
import secrets
import shutil
import time
from concurrent.futures import ThreadPoolExecutor

import onewriter
import storeguard

try:
    import synctouch
except ImportError:                                           # pragma: no cover
    synctouch = None

PREFIX = ".swap-"
BEFORE = ".before-"
JOURNAL = "journal.json"
FORMAT = 2
TRIES = 3                       # a file that cannot go back is tried again: another program may have it open a moment
UNREAD = "unreadable"


class Stuck(Exception):
    """Files that could not be put back as they were: `.left`, their places in the store.  Its words are for the page."""

    def __init__(self, root, left, first=""):
        self.left = ["%s/%s" % (os.path.basename(root), x) for x in left]
        many = len(self.left) != 1
        super().__init__("%s%s could not be put back as %s before: %s. Everything else is as it was, and what %s before "
                         "is kept: Parseh tries again when it starts. Until then no backup can be put in here." % (
                             first, "These files" if many else "This file", "they were" if many else "it was",
                             ", ".join(self.left[:10]) + (" and %d more" % (len(self.left) - 10) if len(self.left) > 10 else ""),
                             "they were" if many else "it was"))


class Undone(object):
    """What undoing did: `back`, the files put back; `kept`, those written since, left as they are; `left`, those that
    could not be put back."""

    def __init__(self):
        self.back, self.kept, self.left = [], [], []

    def __bool__(self):
        return bool(self.back or self.kept or self.left)


def _lock(root):
    return onewriter.of(os.path.join(root, ".swap.lock"))


def _fsync(path):
    fd = os.open(path, os.O_RDWR)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _flush(paths):
    if paths:
        with ThreadPoolExecutor(min(8, len(paths))) as pool:
            list(pool.map(_fsync, paths))


def safe(rel):
    """A name with / that may become a path inside a folder, on any system -> its parts; None when it may not (a drive
    of Windows', a step up, a hidden file).  The one rule of every backup that is put back."""
    rel = str(rel or "")
    if not rel or len(rel) > 400 or "\\" in rel or "\x00" in rel:
        return None
    parts = rel.split("/")
    if any(p.startswith(".") or not p or ":" in p for p in parts):
        return None
    return parts


def _target(root, rel):
    parts = safe(rel)
    if parts is None:
        raise ValueError("%r is no place in a store" % (rel,))
    return os.path.join(root, *parts)


def _touch(path):
    if synctouch is not None:
        synctouch.touch(path)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _read(path):
    """A file's bytes, or None where there is nothing."""
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except (FileNotFoundError, NotADirectoryError):
        return None


def _now(path):
    """What is at a place: its checksum, None for nothing, UNREAD for what cannot be read."""
    try:
        data = _read(path)
    except OSError:
        return UNREAD
    return None if data is None else _sha(data)


def _journal(work, ops):
    tmp = os.path.join(work, JOURNAL + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"format": FORMAT, "ops": ops}, fh, ensure_ascii=False)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, os.path.join(work, JOURNAL))
    storeguard._sync_dir(work)


def _works(root):
    try:
        return sorted(x for x in os.listdir(root) if x.startswith(PREFIX))
    except OSError:
        return []


def cut(root):
    """Did a change of this store end before it was done (or is one going on)?  One look at the folder."""
    return bool(_works(root))


def left(root):
    """The places in the store that an open journal still holds, for the page (a change going on is waited for)."""
    out = []
    if cut(root):
        with _lock(root):
            for name in _works(root):
                work = os.path.join(root, name)
                if os.path.isfile(os.path.join(work, JOURNAL)):
                    out += [op["path"] for op in _ops(work) or ()] or [name]
    return out


def ready(root):
    """Before a plan is made, inside the store's own locks: what an earlier change left is undone -> Undone.  Stuck where
    it cannot be: no change is begun over an open journal."""
    got = recover(root)
    if got.left:
        raise Stuck(root, got.left, "A backup put in here before did not go in, and must be undone first. ")
    return got


def apply(root, writes, deletes=(), seen=None):
    """Write every file of `writes` and remove every one of `deletes` (paths under `root`, with /), all or none:
    an error on the way puts back what was there and is raised (Stuck when something could not be).  `seen`: {path:
    bytes} of the store as the plan was made from it; a file that is no longer that stops the change.  -> how many
    files changed.  The caller holds the store's own locks."""
    deletes = [d for d in deletes if d not in writes]
    plan = [(rel, _target(root, rel), data) for rel, data in sorted(writes.items())] + \
           [(rel, _target(root, rel), None) for rel in sorted(deletes)]
    if not plan:
        return 0
    os.makedirs(root, exist_ok=True)
    with _lock(root):
        open_ = left(root)
        if open_:
            raise Stuck(root, open_, "A backup put in here before did not go in, and must be undone first. ")
        return _apply(root, plan, seen)


def _changed(rel):
    return OSError("%s was written by something else at the same moment: try again" % rel)


def _apply(root, plan, seen):
    work = os.path.join(root, PREFIX + secrets.token_hex(6))
    ops, flush, folders, todo, placed = [], [], set(), [], 0
    try:
        os.makedirs(os.path.join(work, "new"))
        os.makedirs(os.path.join(work, "old"))
        for rel, dest, data in plan:
            old = _read(dest)
            if seen is not None and old != seen.get(rel):
                raise _changed(rel)
            if old == data:                                   # so already
                continue
            op = {"n": len(ops), "path": rel, "old": None if old is None else _sha(old), "new": None if data is None else _sha(data)}
            for sub, b in (("new", data), ("old", old)):
                if b is not None:
                    p = os.path.join(work, sub, str(op["n"]))
                    with open(p, "wb") as fh:
                        fh.write(b)
                    flush.append(p)
            ops.append(op)
            todo.append(dest)
        if not ops:
            shutil.rmtree(work, ignore_errors=True)
            return 0
        _flush(flush)
        for sub in ("new", "old"):
            storeguard._sync_dir(os.path.join(work, sub))
        _journal(work, ops)
        storeguard._sync_dir(root)
        for op, dest in zip(ops, todo):
            if _now(dest) != op["old"]:
                raise _changed(op["path"])
            placed += 1
            if op["new"] is not None:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                os.replace(os.path.join(work, "new", str(op["n"])), dest)
            else:
                os.unlink(dest)
            folders.add(os.path.dirname(dest))
        for f in folders:
            storeguard._sync_dir(f)
        os.unlink(os.path.join(work, JOURNAL))               # done: from here on nothing is undone
    except BaseException as e:
        got = _undo(root, work, placed)
        if got.left:
            raise Stuck(root, got.left, "The backup could not be put in (%s). " % (getattr(e, "strerror", None) or e)) from e
        raise
    storeguard._sync_dir(work)
    shutil.rmtree(work, ignore_errors=True)
    for op, dest in zip(ops, todo):
        if op["new"] is None:
            _emptied(root, os.path.dirname(dest))
        _touch(dest)
    return len(ops)


def _emptied(root, folder):
    """A folder whose last file was removed goes too, and the one it was in (never `root`)."""
    while os.path.abspath(folder).startswith(os.path.abspath(root) + os.sep):
        try:
            os.rmdir(folder)
        except OSError:                                  # something is in it, or it is gone already
            return
        folder = os.path.dirname(folder)


def _ops(work):
    """The journal's list; [] with no journal (nothing was put in place, or all of it was); None for one that is not
    what this module writes."""
    try:
        raw = _read(os.path.join(work, JOURNAL))
        if raw is None:
            return []
        doc = json.loads(raw.decode("utf-8"))
        ops = doc["ops"]
        if doc["format"] != FORMAT or not all(
                isinstance(op["n"], int) and safe(op["path"]) and {type(op["old"]), type(op["new"])} <= {str, type(None)} for op in ops):
            return None
        return ops
    except OSError:
        return [{"n": -1, "path": os.path.basename(work), "old": UNREAD, "new": None}]       # (its folder refuses: kept, and said)
    except (ValueError, KeyError, TypeError):
        return None


def _undo(root, work, placed=None):
    """Put the store back as `work`'s journal says it was -> Undone.  One rename a file, and nothing where there is
    nothing to do: a kill in the middle of this is undone again at the next start.  `placed`: how many of its files were
    put in place, where that is known."""
    got, ops = Undone(), _ops(work)
    if ops and placed is not None:
        ops = ops[:placed]
    if ops is None:                                          # the disk lost it: its copies are all that is left to go by
        aside = BEFORE + os.path.basename(work)[len(PREFIX):]
        try:
            os.replace(work, os.path.join(root, aside))
            print("!! %s: a change that was cut off cannot be read, and is kept as %s" % (root, aside), flush=True)
        except OSError:
            got.left.append(os.path.basename(work))
        return got
    for n in range(TRIES):
        if n and ops:
            time.sleep(0.1 * n)
        ops = [op for op in ops if not _back(root, work, op, got)]
        if not ops:
            break
    for f in {os.path.dirname(_target(root, rel)) for rel in got.back}:
        storeguard._sync_dir(f)
    try:
        if ops and ops[0]["n"] >= 0:
            _journal(work, ops)                              # from here on it names these alone
        elif not ops:
            os.unlink(os.path.join(work, JOURNAL))
    except FileNotFoundError:
        pass
    except OSError:
        ops = ops or [{"path": os.path.basename(work)}]
    got.left += [op["path"] for op in ops]
    if not ops:
        shutil.rmtree(work, ignore_errors=True)
    return got


def _back(root, work, op, got):
    """One file as it was -> True, or False where it cannot be now."""
    if op["n"] < 0:
        return False
    dest, old = _target(root, op["path"]), os.path.join(work, "old", str(op["n"]))
    now = _now(dest)
    if now == op["old"]:
        if now is None:
            _emptied(root, os.path.dirname(dest))            # the folder made for it
        return True
    if op["old"] is not None and not os.path.lexists(old):   # its copy went back before, and it was changed since
        return True
    try:
        if now == UNREAD:
            return False
        if now is not None and now != op["new"]:             # written since: it stays
            if op["old"] is not None and os.path.isfile(old):
                aside = os.path.join(root, BEFORE + os.path.basename(work)[len(PREFIX):], *safe(op["path"]))
                os.makedirs(os.path.dirname(aside), exist_ok=True)
                os.replace(old, aside)
            got.kept.append(op["path"])
            return True
        if op["old"] is None:
            os.unlink(dest)
            _emptied(root, os.path.dirname(dest))
        else:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            os.replace(old, dest)
    except OSError:
        return False
    got.back.append(op["path"])
    _touch(dest)
    return True


def recover(root):
    """Undo whatever apply() a kill cut in `root`, or an error left -> Undone (false: there was nothing).  The caller
    holds the store's own locks."""
    got = Undone()
    if not cut(root):
        return got
    with _lock(root):
        for name in _works(root):                            # (looked for again: another Parseh may have been at it)
            one = _undo(root, os.path.join(root, name))
            got.back += one.back
            got.kept += one.kept
            got.left += one.left
    return got


def said(root, got):
    """What recover() did, in a line for the server's own window, or ""."""
    name, out = os.path.basename(root), []
    if got.back:
        out.append("a backup being put back was cut off: %d file(s) of %s are as they were before it" % (len(got.back), name))
    if got.kept:
        out.append("%s of %s written since stay as they are (before: %s/%s…)" % (", ".join(got.kept[:5]), name, name, BEFORE))
    if got.left:
        out.append(str(Stuck(root, got.left)))
    return "; ".join(out)
