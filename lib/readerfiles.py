# SPDX-License-Identifier: GPL-3.0-or-later
"""A book's reader on the disk: written aside, moved into place when whole, and which Parseh built it (a0.8.7).

A reader is index.html and, for a book of several chapters, a file per chapter.  Written straight over the old ones, a
build that Android stopped in the middle (an app put away is a process ended) left a page cut short, or a new page
beside yesterday's chapters.  So `put` writes every file into a hidden folder beside reader/, then a list of them
(`whole`), and only then moves each into its place.  Stopped before the list, nothing of the old reader was touched;
stopped after it, `finish` goes on with the moves, at the next build or the next start (`finish_all`, before the first
page).  At no moment is there no reader.

Standard library only.
"""
import json
import os
import re
import secrets
import shutil
import time

import version

ASIDE = ".reader-new-"          # hidden: never part of a book's source (lib/syncunits.py), nor of an export
WHOLE = "whole.json"
LEFT = 3600.0                   # seconds after which a folder with no list is a stopped build's, not a running one's
BY = re.compile(r'<meta name="parseh-by" content="([^"]*)">')


def stamp(by=None):
    """What a reader's <head> says of the Parseh that built it.  It is in the page, not beside it: a reader that sync
    brings says it too."""
    return '<meta name="parseh-by" content="%s">' % (by or version.VERSION)


def by(path):
    """The version that built this reader; "" for one built before a0.8.7, None where there is no reader."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            m = BY.search(fh.read(2048))
    except OSError:
        return None
    return m.group(1) if m else ""


def put(out, files, drop=()):
    """`files` [(name, text)] become the reader in the folder `out`; the names in `drop` go from it."""
    out = os.path.abspath(out)
    finish(out)
    aside = os.path.join(os.path.dirname(out), ASIDE + secrets.token_hex(4))
    os.mkdir(aside)
    try:
        for name, text in files:
            with open(os.path.join(aside, name), "w", encoding="utf-8") as fh:
                fh.write(text)
            time.sleep(0)               # run in the server's own process, a page's request goes first
        # the page last: it is the one that says who built the reader
        names = sorted((n for n, _ in files), key=lambda n: n == "index.html")
        half = os.path.join(aside, WHOLE + ".tmp")
        with open(half, "w", encoding="utf-8") as fh:
            json.dump({"names": names, "drop": sorted(drop)}, fh)
        os.replace(half, os.path.join(aside, WHOLE))
    except Exception:                   # a full disk: the old reader stays, and nothing is left lying
        shutil.rmtree(aside, ignore_errors=True)
        raise
    _move(aside, out)


def _move(aside, out):
    try:
        with open(os.path.join(aside, WHOLE), encoding="utf-8") as fh:
            whole = json.load(fh)
    except FileNotFoundError:           # another build of this book found it whole, and moved it
        return
    os.makedirs(out, exist_ok=True)
    for name in whole["names"]:
        try:
            os.replace(os.path.join(aside, name), os.path.join(out, name))
        except FileNotFoundError:       # moved before the stop
            pass
    for name in whole["drop"]:
        try:
            os.remove(os.path.join(out, name))
        except FileNotFoundError:
            pass
    shutil.rmtree(aside, ignore_errors=True)


def finish(out):
    """What a stopped build left beside this reader: a whole one moved into its place, a half one let go."""
    book = os.path.dirname(os.path.abspath(out))
    try:
        left = sorted(n for n in os.listdir(book) if n.startswith(ASIDE))
    except OSError:
        return
    for name in left:
        aside = os.path.join(book, name)
        try:
            if os.path.isfile(os.path.join(aside, WHOLE)):
                _move(aside, out)
            elif time.time() - os.path.getmtime(aside) > LEFT:
                shutil.rmtree(aside, ignore_errors=True)
        except (OSError, ValueError, KeyError) as e:
            print("!! the reader in %s could not be put in its place: %s" % (book, e), flush=True)


def finish_all(books):
    for d in books:
        finish(os.path.join(d, "reader"))
