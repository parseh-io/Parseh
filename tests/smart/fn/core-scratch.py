# SPDX-License-Identifier: GPL-3.0-or-later
"""WHERE PARSEH STAGES A BIG FILE (lib/scratch.py): in `.tmp/` of its own folder, never in the system's temp folder, which is often small and
in memory; and what a killed Parseh left there goes after a day.  That the start sweeps it: journey/core-start.mjs."""
import dis
import os
import re
import sys
import time
import types
from pathlib import Path
from unittest import mock

import scratch
from fn import ROOT, test


@test("the folder it is made in")
def _(t):
    here = str(t.tmp)
    with mock.patch.object(scratch, "ROOT", here):
        fd, path = scratch.mkstemp(prefix="x-", suffix=".zip")
        os.close(fd)
        folder = scratch.mkdtemp(prefix="y-")
    t.eq([os.path.dirname(path), os.path.dirname(folder)], [here + "/.tmp"] * 2, "a file and a folder are made in .tmp/ of Parseh's own folder")
    t.ok(re.search(r"/x-[^/]*\.zip$", path) and "/y-" in folder, "with the names asked for", [path, folder])
    with mock.patch.object(scratch, "ROOT", None):
        fd, path = scratch.mkstemp(at=here)
        os.close(fd)
        t.eq(os.path.dirname(path), here + "/.tmp", "or in the folder the caller names")
        with mock.patch.dict(sys.modules, {"serve": types.SimpleNamespace(ROOT=here)}):
            t.eq(scratch.root(), here, "a server whose folder was moved is followed")
        for name, mods in (("a server on this folder that has not said so", {"serve": types.SimpleNamespace(ROOT=str(ROOT))}), ("no server", {"serve": None})):
            with mock.patch.dict(sys.modules, mods):
                got = os.path.realpath(scratch.root())
            t.ok(not (got + os.sep).startswith(os.path.realpath(ROOT) + os.sep), "%s: never the program's own folder" % name, got)


@test("what a killed Parseh left")
def _(t):
    here, dot = str(t.tmp), t.tmp / ".tmp"
    t.eq([scratch.sweep(at=here), dot.exists()], [[], False], "no .tmp/, nothing to do, and none is made")

    def make(path, days, folder=False):
        if folder:
            (path / "inner").mkdir(parents=True)
            (path / "inner/books.zip").write_bytes(b"zip")
        else:
            path.write_bytes(b"zip")
        os.utime(path, (time.time() - days * 86400,) * 2)
    dot.mkdir()
    make(dot / "old.zip", 2)
    make(dot / "new.zip", 0.9)
    make(dot / "old-folder", 2, folder=True)
    make(t.tmp / "beside.zip", 9)
    make(t.tmp / "books", 9, folder=True)
    os.symlink(t.tmp / "books", dot / "a-link")
    os.utime(dot / "a-link", (time.time() - 9 * 86400,) * 2, follow_symlinks=False)
    t.eq(sorted(scratch.sweep(at=here)), ["a-link", "old-folder", "old.zip"], "what is older than a day goes, a folder too")
    t.eq(os.listdir(dot), ["new.zip"], "what is younger stays")
    t.eq([(t.tmp / "books/inner/books.zip").is_file(), (t.tmp / "beside.zip").is_file()], [True, True], "what a link points at, and what lies beside, is not touched")


def staged(m):
    """The names of tempfile this module calls with no folder of its own, read from what runs."""
    out, codes = [], [f.__code__ for f in vars(m).values() if getattr(f, "__module__", None) == m.__name__ and hasattr(f, "__code__")]
    for c in vars(m).values():
        if isinstance(c, type) and c.__module__ == m.__name__:
            codes += [f.__code__ for f in (getattr(f, "__func__", f) for f in vars(c).values()) if hasattr(f, "__code__")]
    for code in codes:                                  # (it grows: what is defined inside)
        codes += [k for k in code.co_consts if isinstance(k, types.CodeType)]
        ops = list(dis.get_instructions(code))
        for i, op in enumerate(ops):
            if op.argval in ("mkstemp", "mkdtemp", "TemporaryDirectory", "NamedTemporaryFile") and ops[i - 1].argval == "tempfile":
                if not any(isinstance(x.argval, tuple) and "dir" in x.argval for x in ops[i:i + 14]):
                    out.append("%s: %s" % (code.co_name, op.argval))
    return out


@test("no backup, restore, export or upload is staged elsewhere")
def _(t):
    import anki_export
    import bundle
    import configbackup
    import deckroutes
    import import_apkg
    import serve
    import server
    import shelf
    import sync_apkg
    import webexport
    import wholebackup
    for m in (serve, shelf, wholebackup, configbackup, bundle, server, deckroutes, webexport, anki_export, import_apkg, sync_apkg):
        t.eq(staged(m), [], "%s names its folder each time" % m.__name__)


@test("the folder is nobody's content")
def _(t):
    import release
    import updater
    t.has(release.NEVER, ".tmp/", "no release carries it")
    t.ok(updater.guard(".tmp/parseh-shelf-x.zip"), "no update writes into it")
