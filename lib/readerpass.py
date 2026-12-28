# SPDX-License-Identifier: GPL-3.0-or-later
"""A DEVICE'S BOOKS BROUGHT UP TO THE INSTALLED VERSION (a0.8.7).

A computer's updater ends with "Building the readers" (lib/updater.py).  An app's update replaces Parseh's files and
nothing else, so every book on the device kept the reader an older version had built, and what a reader had learnt
since was not in it.  After the first page and the start's tidying (serve.py shelf_housekeeping) a device builds each
such reader again: one at a time, the smallest book first, in the build process where the shell has one.

  * WHICH: a reader says who built it (lib/readerfiles.py `by`); one that says another version, or nothing, is old.
    Looked at again at the book's turn: an edit has built it meanwhile, perhaps.  A pass cut short goes on at the next
    start, with the ones that are left.
  * IT GIVES WAY: before each book it waits until no sync, import, download or other job runs on this device (`busy`).
  * A BUILD THAT FAILED leaves the old reader as it was, is told on the activity list, and is noted beside the book
    (NOTE: the version, why): not tried again before the next version or a change of the book's text.  A build in
    which the whole app ended STARTS times is one of those: a book this device cannot build is not tried for ever.
  * ONE SYNC REQUEST, when the pass is over (syncbuilds.quiet).

Nothing waits for it: a book opened before its turn opens with the reader it has.
"""
import json
import os
import threading

import activity
import books
import jobplace
import readerfiles
import syncbuilds
import version

KIND = "readers"
LABEL = "Bringing your books up to this version"
NOTE = ".reader-tried.json"     # hidden: never part of a book's source
STARTS = 3                      # builds of one book that ended with the app, before it is given up for this version
LONG = 3.0                      # seconds of building before the activity list says it


def _texts(book):
    """[(name, size, time)] of the book's own text files: how long its build is, and whether it changed."""
    out = []
    for name in sorted(os.listdir(book)):
        if name.endswith(".tex") or name == "book.json":
            st = os.stat(os.path.join(book, name))
            out.append([name, st.st_size, st.st_mtime_ns])
    return out


def _title(book):
    try:
        with open(os.path.join(book, "book.json"), encoding="utf-8") as fh:
            return str(json.load(fh).get("title") or "") or os.path.basename(book)
    except (OSError, ValueError, AttributeError):
        return os.path.basename(book)


def _note(book):
    try:
        with open(os.path.join(book, NOTE), encoding="utf-8") as fh:
            n = json.load(fh)
        return n if isinstance(n, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_note(book, note):
    path = os.path.join(book, NOTE)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(note, fh, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def due(book):
    """Is this book's reader an older version's, and not one this version has given up?"""
    had = readerfiles.by(os.path.join(book, "reader", "index.html"))
    if had is None or had == version.VERSION:
        return False
    n = _note(book)
    if n.get("by") != version.VERSION or n.get("texts") != _texts(book):
        return True
    return not n.get("why") and n.get("starts", 0) < STARTS


def run(root, build, busy, tick=2.0, long_after=None):
    """The pass over the shelf `root`.  build(book) -> (exit code, what it said); busy() -> what to wait for, or ""."""
    todo = []
    for book in books.book_dirs(root):
        try:
            if due(book):
                todo.append((sum(t[1] for t in _texts(book)), book))
        except OSError:
            pass                                        # gone meanwhile
    if not todo:
        return 0
    todo.sort()
    built, wait = 0, threading.Event()
    with syncbuilds.quiet() as asked:
        for i, (_size, book) in enumerate(todo, 1):
            while busy():
                wait.wait(tick)
            try:
                if not due(book):
                    continue                            # built by an edit, or gone
                built += _one(book, build, "%d of %d: %s" % (i, len(todo), _title(book)), long_after)
            except OSError as e:
                print("!! the reader of %s: %s" % (book, e), flush=True)
        asked["any"] = asked["any"] or built > 0
    return built


def _one(book, build, stage, long_after):
    said = {"tok": None, "over": False}
    lock = threading.Lock()

    def say():
        with lock:
            if not said["over"]:
                said["tok"] = activity.begin(KIND, LABEL + jobplace.here_said(), stage=stage)
    texts, old = _texts(book), _note(book)
    starts = old.get("starts", 0) if old.get("by") == version.VERSION and old.get("texts") == texts else 0
    # noted before it begins: what ends the app in the middle leaves no other trace
    _write_note(book, {"by": version.VERSION, "texts": texts, "starts": starts + 1})
    timer = threading.Timer(LONG if long_after is None else long_after, say)
    timer.daemon = True
    timer.start()
    try:
        code, out = build(book)
    except Exception as e:                              # noqa: BLE001 -- one book's build never ends the pass
        code, out = 1, "%s: %s" % (type(e).__name__, e)
    finally:
        timer.cancel()
        with lock:
            said["over"] = True
            activity.end(said["tok"])
    if code == 0:
        os.remove(os.path.join(book, NOTE))
        return 1
    why = ((out or "").strip().splitlines() or ["it ended with %s" % code])[-1][-300:]
    print("!! the reader of %s could not be built by this version: %s" % (book, why), flush=True)
    if code > 0 or starts + 1 >= STARTS:                # below 0 the build process was stopped, not the book at fault
        _write_note(book, {"by": version.VERSION, "texts": texts, "starts": starts + 1, "why": why})
    tok = activity.begin(KIND, "\u201c%s\u201d keeps its older reader: this version could not build it" % _title(book), stage=why)
    activity.end(tok, ok=False)
    return 0
