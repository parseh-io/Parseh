# SPDX-License-Identifier: GPL-3.0-or-later
"""AN ADD ENDED WITH PARSEH (Android stops an app whenever it likes): the disk as it was at each moment of
an add, and what a start then does about what is left: lib/scratch.py sweep_stages."""
import io
import os
import shutil
import tempfile
import types
from pathlib import Path
from unittest import mock

import appadd
import scratch
from fn import ROOT, test

FIX = ROOT / "tests" / "fixtures"
VIDEO = "eN5wX7zA9bC"


def cut(t, tree, given, when, choice=""):
    """The add as the app does it, in a tree of its own, and `tree` made what a kill at `when` leaves: the disk as it was at that
    moment -> the task's id."""
    import bundle
    import drafts
    import tasks
    live = Path(tempfile.mkdtemp(dir=t.tmp)) / "live"
    if tree.exists():
        shutil.copytree(tree, live, symlinks=True)
        shutil.rmtree(tree)
    (live / "config").mkdir(parents=True, exist_ok=True)

    def killed(*_a):
        if not tree.exists():
            shutil.copytree(live, tree, symlinks=True)
        raise ValueError("(what the program killed did next is not looked at)")
    real = os.rename
    at = {"unpacking": lambda: mock.patch.multiple(bundle, _check_book=killed, _check_video=killed), "making the reader": lambda: mock.patch.dict(appadd.HOOKS, reader=killed),
          "between": lambda: mock.patch.object(os, "rename", lambda a, b: killed() if scratch.STAGE in str(a) else real(a, b))}[when]
    data = Path(given).read_bytes()
    with mock.patch.object(drafts, "STORE", str(live / "config" / "drafts.json")), mock.patch.dict(appadd.HOOKS, {"root": lambda: str(live), "notes": lambda d: None}), at():
        a = appadd.receive(types.SimpleNamespace(rfile=io.BytesIO(data), query={"name": ["given.zip"]}), len(data))[1]
        tid = appadd.install(a["token"], choice)["task"]
        tasks._TASKS[tid]["_thread"].join()
    tasks._TASKS.clear()
    if not tree.exists():
        raise AssertionError("the add never came to " + when)
    return tid


def left(tree):
    return sorted(p.relative_to(tree).as_posix() for p in tree.rglob(".*") if p.is_dir() and p.name.startswith((scratch.STAGE, scratch.HOLD, scratch.VIDEO)))


def book_zip(t):
    import bundle
    src = t.tmp / "made" / "books" / "german" / "mini-de"
    shutil.copytree(FIX / "books" / "german" / "mini-de", src, ignore=shutil.ignore_patterns("reader", "main.pdf"), dirs_exist_ok=True)
    return bundle.pack_book(str(src), to=str(t.tmp / "mini-de.zip")) and t.tmp / "mini-de.zip"


def as_app(tree):
    """This process as the Parseh that starts next, on that tree."""
    import drafts
    import tasks
    tasks._TASKS.clear()
    return [mock.patch.object(drafts, "STORE", str(tree / "config" / "drafts.json")), mock.patch.dict(appadd.HOOKS, {"root": lambda: str(tree)})]


@test("an add killed while it unpacks")
def _(t):
    for what, given in (("a book", book_zip(t)), ("a video", FIX / "bundles" / (VIDEO + "-video.zip"))):
        tree = t.tmp / what.replace(" ", "-")
        tid = cut(t, tree, given, "unpacking")
        [stage] = left(tree)
        t.ok(any(p.is_file() for p in (tree / stage).rglob("*")), what + ": what was unpacked is left in a hidden folder", stage)
        mine = scratch.staging(str((tree / stage).parent), scratch.STAGE)
        (Path(mine) / "half").write_text("an add that is going on")
        t.eq([scratch.sweep_stages(str(tree)), len(left(tree))], [[], 2], what + ": on a computer another program may be installing: nothing younger than a day goes")
        t.eq(scratch.sweep_stages(str(tree), age=0), [os.path.basename(stage)], what + ": the next start removes it")
        t.eq([os.listdir(mine), left(tree)], [["half"], [os.path.relpath(mine, tree)]], what + ": and never the folder of an add that is going on")
        scratch.unstage(mine)
        t.eq(left(tree), [], what + ": which goes when that add ends")
        a, b = as_app(tree)
        with a, b:
            t.eq([appadd.task(tid)[k] for k in ("state", "line")], ["failed", appadd.STOPPED], what + ": nothing was added, and its task says so")
    old = t.tmp / "a-computer"
    cut(t, old, book_zip(t), "unpacking")
    t.eq([len(scratch.sweep_stages(str(old), now=max(p.lstat().st_mtime for p in old.rglob('*')) + scratch.AGE + 5)), left(old)], [1, []], "a computer's goes after a day")
    v = t.tmp / "page" / "youtube" / "videos" / (scratch.VIDEO + "x1") / "abc"
    v.mkdir(parents=True)
    t.eq([scratch.sweep_stages(str(t.tmp / "page"), age=0), left(t.tmp / "page")], [[scratch.VIDEO + "x1"], []], "and so does the folder of a video added from its address")


@test("a book replaced, and killed between the old one's going and the new one's coming")
def _(t):
    tree = t.tmp / "tree"
    here = tree / "books" / "german" / "mini-de"
    shutil.copytree(FIX / "books" / "german" / "mini-de", here)
    (here / "narration-of-mine.txt").write_text("the only copy")
    cut(t, tree, book_zip(t), "between", "replace")
    t.eq([here.exists(), len(left(tree))], [False, 2], "(the book is in neither place: the kill came between two moves)")
    scratch.sweep_stages(str(tree), age=0)
    t.eq([(here / "narration-of-mine.txt").read_text(), (here / "main.tex").is_file(), left(tree)], ["the only copy", True, []], "the next start puts the old one back, whole")
    held = here.parent / (scratch.HOLD + "x") / "mini-de"
    held.mkdir(parents=True)
    (held / "audio.mp3").write_text("a recording")
    scratch.sweep_stages(str(tree), age=0)
    t.eq((held / "audio.mp3").read_text(), "a recording", "what an old one still holds is never thrown away")


@test("a start clears it")
def _(t):
    import serve
    t.has([f for _n, f, _p in serve.START_AFTER_BIND], serve._sweep_adds, "it is one of the start's steps")
