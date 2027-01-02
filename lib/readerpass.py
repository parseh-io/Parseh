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

A READER THAT IS OWED (a0.8.8).  A bundle carries no reader: the device makes it as the last step of an add.  Android
ending the app in that step left the book on the shelf with none, and nothing made it later: the book could not be
opened.  So a book lands with NOTE already in it, saying `owed` (owe, written before the move into place: lib/bundle.py
install's `mark`), and the add takes it away once the reader is there (paid).  A start makes those first (`noted`,
serve.py readers_owed), with the same limit of STARTS.

EVERY BOOK HERE HAS A READER (a0.8.11).  A backup put back, a book the sync brought from a computer that holds no
reader of it, one out of the bin: none of these brings a reader, and only an add made one.  Loading the backup of
everything left a whole shelf that could not be opened.  So on a device a book with no reader IS owed one, whoever
brought it and whether NOTE says so or not (`owed`), until this version has given it up.  What brings a book says so
(`soon`: serve.py makes them in the background once the load is over), a shelf that shows one says so too,
and a start finds what an earlier version left.  A kept version put back over a book leaves its reader behind the text
(`behind`): that one is made again as well.

WHAT A SYNC IS BRINGING IS LEFT TO IT, AND NOTHING ELSE WAITS (a0.8.11).  A paired computer may have the reader: a book
waits while a computer THAT HAS ANSWERED is bringing its text or its reader (`coming`: syncexchange.bringing), and the
others go first.  A computer only asked holds nothing: switched off, with nine addresses, it was waited for nearly four
minutes at every start.  So it may answer once a build here has begun.  The reader that began last stands
(readerfiles.turn), the other build ends well; a text that came during the build, or after a build that did not wait for
it, leaves the reader just made `behind` (text_came), and it is made again; and a build that failed while the text
changed under it is no failure of the book's.

A BUILD THAT WAS CUT (a0.8.9).  An edit on a device is kept first and its reader built after.  Android ending the app
between the two left a reader behind its own text (from the app's build 14 the build process ends with the engine that
asked for it, and no longer finishes the reader by itself).  So on a device a build says in NOTE that it has begun
(`building`, `cut`), and takes that away when it is over, built or not: found at a start, the reader is made again.
"""
import contextlib
import json
import os
import threading

import activity
import appmode
import books
import jobplace
import readerfiles
import syncbuilds
import version

KIND = "readers"
LABEL = "Bringing your books up to this version"
LABEL_NONE = "Making the readers of your books"
NOTE = ".reader-tried.json"     # hidden: never part of a book's source
STARTS = 3                      # builds of one book that ended with the app, before it is given up for this version
LONG = 3.0                      # seconds of building before the activity list says it
SOON = None                     # serve.py's maker in the background, set once a server runs: () -> None
_TURN = threading.Lock()        # one book at a time, whichever pass asks
_MADE = set()                   # the books with no reader that got one here since the last sync went through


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


def owe(book):
    """The book just added has no reader yet, and this device is to make it."""
    _write_note(book, {"by": version.VERSION, "owed": True})


def mark():
    """What a door that puts a book on the shelf gives lib/bundle.py install: `owe` on a device, nothing on a computer."""
    return owe if appmode.on() else None


def soon():
    """A book may have come without its reader: on a device it is made in the background."""
    if SOON is not None:
        SOON()


def behind(book):
    """The text of this book was just put back to another version: on a device the reader it has is made again."""
    if appmode.on() and _reader(book) is not None:
        _write_note(book, {"by": version.VERSION, "behind": True})


def text_came(book):
    """A sync has just written another text of this book (syncexchange.ON_TAKEN): a reader made here while the computer was
    only being asked is behind it.  (Any other reader stays until the computer's comes, as ever.)"""
    if os.path.realpath(book) in _MADE and syncbuilds.reader_behind(book):
        behind(book)


def sync_over():
    """A sync went through (AFTER_PULL): where it brought the reader of the new text too, nothing is behind."""
    for book in list(_MADE):
        if _note(book).get("behind") and not syncbuilds.reader_behind(book):
            paid(book)
    _MADE.clear()
    soon()


def _reader(book):
    return readerfiles.by(os.path.join(book, "reader", "index.html"))


def paid(book, error=None):
    """The add tried to make it: made, or not, and why."""
    if error is None:
        try:
            os.remove(os.path.join(book, NOTE))
        except FileNotFoundError:
            pass
    else:
        _write_note(book, {"by": version.VERSION, "owed": True, "texts": _texts(book), "why": error})


@contextlib.contextmanager
def building(book):
    """A reader's build, from here to its end (lib/tex2html.py): one that the app's end cut leaves `cut` in the note."""
    if not appmode.on():
        yield
        return
    _write_note(book, dict(_note(book), cut=True))
    try:
        yield
    finally:
        n = _note(book)
        n.pop("cut", None)
        if n:
            _write_note(book, n)
        else:
            paid(book)


def owed(book):
    """Is a reader still to be made here for this book, which has none?"""
    return _reader(book) is None and due(book)


def noted(book):
    """Is one owed by what was written down: an add, a backup or a version put back?  (Else a sync may be bringing it.)"""
    n = _note(book)
    return bool(n.get("behind") and due(book) or n.get("owed") and owed(book))


def why_none(book):
    """Why an added book has no reader, once this version has given it up."""
    return _note(book).get("why") or "Parseh was closed before it was made"


def due(book):
    """Is this book's reader an older version's, or none, or behind its text, and not one this version has given up?"""
    n = _note(book)
    if not n.get("cut") and not n.get("behind") and _reader(book) == version.VERSION:
        return False
    if n.get("by") != version.VERSION or n.get("texts") != _texts(book):
        return True
    return not n.get("why") and n.get("starts", 0) < STARTS


def run(root, build, busy, tick=2.0, long_after=None, which=due, coming=None):
    """The pass over the shelf `root`.  build(book) -> (exit code, what it said); busy() -> what to wait for, or "";
    coming() -> the folders of the books that are not to be made yet, the others first.
    `which`: due, every one this version is to make; owed, those with none; noted."""
    todo = []
    for book in books.book_dirs(root):
        try:
            if which(book):
                todo.append((sum(t[1] for t in _texts(book)), book))
        except OSError:
            pass                                        # gone meanwhile
    if not todo:
        return 0
    todo.sort()
    built, wait = 0, threading.Event()
    with syncbuilds.quiet() as asked:
        many = len(todo)
        while todo:
            if busy():
                wait.wait(tick)
                continue
            later = coming() if coming else ()
            at = next((k for k, (_size, b) in enumerate(todo) if os.path.realpath(b) not in later), None)
            if at is None:
                wait.wait(tick)
                continue
            book = todo.pop(at)[1]
            try:
                stage = "%d of %d: %s" % (many - len(todo), many, _title(book))
                with _TURN:
                    if not which(book):
                        continue                        # built by an edit, brought by the sync, or gone
                    built += _one(book, build, stage, long_after)
                    while which is not due and which(book):      # the build process was stopped: a page may be waiting
                        built += _one(book, build, stage, long_after)
            except OSError as e:
                print("!! the reader of %s: %s" % (book, e), flush=True)
        asked["any"] = asked["any"] or built > 0
    return built


def _one(book, build, stage, long_after):
    said = {"tok": None, "over": False}
    lock = threading.Lock()
    none = _reader(book) is None

    def say():
        with lock:
            if not said["over"]:
                said["tok"] = activity.begin(KIND, (LABEL_NONE if none else LABEL) + jobplace.here_said(), stage=stage)
    texts, old = _texts(book), _note(book)
    starts = old.get("starts", 0) if old.get("by") == version.VERSION and old.get("texts") == texts else 0
    note = dict({k: True for k in ("owed", "behind") if old.get(k)}, by=version.VERSION, texts=texts, starts=starts + 1)
    _write_note(book, note)             # before it begins: what ends the app in the middle leaves no other trace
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
    if code == 0 and _reader(book) is None:
        code, out = 1, "it ended without a page"
    if none:
        _MADE.add(os.path.realpath(book))               # before the look at the text: one that comes after it is seen (text_came)
    moved = _texts(book) != texts                       # a sync's text, or an edit's, came while it was being read
    if code == 0 or none and _reader(book) is not None:                 # made, or come meanwhile from the computer
        paid(book)
        if moved and syncbuilds.reader_behind(book):
            behind(book)
            soon()
        return int(code == 0)
    if moved:                                           # no fault of the book's: it is to be made from the new text
        _write_note(book, dict({k: True for k in ("owed", "behind") if old.get(k)}, by=version.VERSION))
        return 0
    why = ((out or "").strip().splitlines() or ["it ended with %s" % code])[-1][-300:]
    print("!! the reader of %s could not be built by this version: %s" % (book, why), flush=True)
    if code > 0 or starts + 1 >= STARTS:                # below 0 the build process was stopped, not the book at fault
        _write_note(book, dict(note, why=why))
    tok = activity.begin(KIND, ("\u201c%s\u201d has no reader: this version could not build it" if none else
                                "\u201c%s\u201d keeps its older reader: this version could not build it") % _title(book), stage=why)
    activity.end(tok, ok=False)
    return 0
