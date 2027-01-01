# SPDX-License-Identifier: GPL-3.0-or-later
"""MANY FILES OF A STORE CHANGED TOGETHER, OR NOT AT ALL (a0.8.11; docs/words-files.md "Putting a file in").

    storeswap.apply(root, writes, deletes)     {"it-en/pair.json": bytes, ...}, ["it-en/schedule/cane.json", ...]
    storeswap.recover(root)                    at the start of the server: what a kill cut in the middle is undone

A backup put back is thousands of small files, and a power cut, a full disk or an Android that stops the app may come
between any two of them.  So: every new file is written beside the store first (`<root>/.swap-<id>/`), with a copy of
every file it will replace or delete; then a journal naming them all is put on the disk; only then are they put in
place, one rename each.  While the journal is there the change is not done: recover() puts back every old copy and
removes every new file, and the store is what it was.  The journal's removal is the one moment the change is done.

The folder begins with a dot, so no walker of a store (the door's, the sync's, the backups') ever looks in it.
Standard library and lib/synctouch.py only."""
import json
import os
import secrets
import shutil
from concurrent.futures import ThreadPoolExecutor

import storeguard

try:
    import synctouch
except ImportError:                                           # pragma: no cover
    synctouch = None

PREFIX = ".swap-"
JOURNAL = "journal.json"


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


def _target(root, rel):
    parts = str(rel).split("/")
    if not rel or "\\" in rel or "\x00" in rel or any(p in ("", ".", "..") or p.startswith(".") for p in parts):
        raise ValueError("%r is no place in a store" % (rel,))
    return os.path.join(root, *parts)


def _touch(path):
    if synctouch is not None:
        synctouch.touch(path)


def apply(root, writes, deletes=()):
    """Write every file of `writes` and remove every one of `deletes` (paths under `root`, with /), all or none:
    an error on the way puts back what was there and is raised.  -> how many files changed.  The caller holds the
    store's own locks."""
    deletes = [d for d in deletes if d not in writes]
    plan = [(rel, _target(root, rel), data) for rel, data in sorted(writes.items())] + \
           [(rel, _target(root, rel), None) for rel in sorted(deletes)]
    plan = [x for x in plan if x[2] is not None or os.path.lexists(x[1])]
    if not plan:
        return 0
    os.makedirs(root, exist_ok=True)
    work = os.path.join(root, PREFIX + secrets.token_hex(6))
    os.makedirs(os.path.join(work, "new"))
    os.makedirs(os.path.join(work, "old"))
    ops, flush = [], []
    try:
        for n, (rel, dest, data) in enumerate(plan):
            op = {"path": rel, "new": data is not None, "old": os.path.isfile(dest)}
            if data is not None:
                p = os.path.join(work, "new", str(n))
                with open(p, "wb") as fh:
                    fh.write(data)
                flush.append(p)
            if op["old"]:
                p = os.path.join(work, "old", str(n))
                shutil.copyfile(dest, p)
                flush.append(p)
            ops.append(op)
        _flush(flush)
        for sub in ("new", "old"):
            storeguard._sync_dir(os.path.join(work, sub))
        tmp = os.path.join(work, JOURNAL + ".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"format": 1, "ops": ops}, fh, ensure_ascii=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, os.path.join(work, JOURNAL))
        storeguard._sync_dir(work)
        storeguard._sync_dir(root)
        folders = set()
        for n, (op, (rel, dest, _data)) in enumerate(zip(ops, plan)):
            if op["new"]:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                os.replace(os.path.join(work, "new", str(n)), dest)
            else:
                os.unlink(dest)
            folders.add(os.path.dirname(dest))
        for f in folders:
            storeguard._sync_dir(f)
        os.unlink(os.path.join(work, JOURNAL))               # done: from here on nothing is undone
        storeguard._sync_dir(work)
    except BaseException:
        _undo(root, work)
        raise
    shutil.rmtree(work, ignore_errors=True)
    for _rel, dest, data in plan:
        if data is None:
            _emptied(root, os.path.dirname(dest))
        _touch(dest)
    return len(plan)


def _emptied(root, folder):
    """A folder whose last file was removed goes too, and the one it was in (never `root`)."""
    while os.path.abspath(folder).startswith(os.path.abspath(root) + os.sep):
        try:
            os.rmdir(folder)
        except OSError:                                  # something is in it, or it is gone already
            return
        folder = os.path.dirname(folder)


def _undo(root, work):
    """Put the store back as `work`'s journal says it was; with no journal nothing was put in place yet.  Copies, never
    moves: a kill in the middle of this is undone again at the next start."""
    try:
        with open(os.path.join(work, JOURNAL), encoding="utf-8") as fh:
            ops = json.load(fh)["ops"]
    except (OSError, ValueError, KeyError, TypeError):
        ops = []
    for n, op in enumerate(ops):
        dest = _target(root, op["path"])
        if op.get("old"):
            old = os.path.join(work, "old", str(n))
            tmp = os.path.join(work, "back")
            shutil.copyfile(old, tmp)
            _fsync(tmp)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            os.replace(tmp, dest)
        elif os.path.lexists(dest):
            os.unlink(dest)
        _touch(dest)
    try:
        os.unlink(os.path.join(work, JOURNAL))
    except FileNotFoundError:
        pass
    shutil.rmtree(work, ignore_errors=True)
    return len(ops)


def recover(root):
    """Undo whatever apply() a kill cut in `root` -> how many files were put back (0: nothing was cut)."""
    n = 0
    try:
        names = [x for x in os.listdir(root) if x.startswith(PREFIX)]
    except OSError:
        return 0
    for name in sorted(names):
        n += _undo(root, os.path.join(root, name))
    return n
