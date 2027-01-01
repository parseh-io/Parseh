# SPDX-License-Identifier: GPL-3.0-or-later
"""AN ADD ENDED WITH PARSEH (Android stops an app whenever it likes): the disk as it was at each moment of
an add, and what a start then does about what is left: lib/scratch.py sweep_stages, lib/readerpass.py
owed, lib/appadd.py task.  What the pages say of it: page/app-killed.mjs."""
import io
import os
import shutil
import tempfile
import types
import zipfile
from pathlib import Path
from unittest import mock

import appadd
import readerpass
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
          # the new one is in its place, and nothing after that was done
          "in its place": lambda: mock.patch.object(os, "rename", lambda a, b: (real(a, b), killed()) if scratch.STAGE in str(a) and scratch.STAGE not in str(b) else real(a, b)),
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


def held(tree):
    return [tree / n for n in left(tree) if scratch.HOLD in n]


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


def film_zip(t, film):
    """The fixture's video as a bundle, with a film of these bytes or with none."""
    import bundle
    src = t.tmp / ("made-%s" % (film or b"none").decode()) / "youtube" / "videos" / VIDEO
    src.mkdir(parents=True)
    with zipfile.ZipFile(FIX / "bundles" / (VIDEO + "-video.zip")) as z:
        for n in z.namelist():
            if n.startswith(VIDEO + "/") and n.count("/") == 1 and not n.endswith("/"):
                (src / n.split("/")[1]).write_bytes(z.read(n))
    if film:
        (src / "media.mp4").write_bytes(b"\0\0\0\x20ftypisom" + film)
    to = src.parent / "given.zip"
    bundle.pack_video(str(src), to=str(to))
    return to


@test("a video replaced, and killed once the new one was in its place")
def _(t):
    old, new = film_zip(t, b"old film"), film_zip(t, b"new film")
    none = film_zip(t, None)

    def on_shelf(name, given=old):
        import bundle
        tree = t.tmp / name
        bundle.install(given.read_bytes(), root=str(tree))
        [here] = [p.parent for p in tree.glob("youtube/videos/**/video.json")]
        (here / "mine.txt").write_text("not a bundle's: " + name)
        return tree, here
    film = lambda here: (here / "media.mp4").read_bytes()[12:]
    start = lambda tree: scratch.sweep_stages(str(tree), age=0)

    tree, here = on_shelf("another film")
    cut(t, tree, new, "in its place", "replace")
    [hold] = held(tree)
    before = left(tree)
    t.eq([film(here), (here / "mine.txt").exists()], [b"new film", False], "(the new one is there, the old one is held, and nothing was carried over)")
    t.eq([scratch.sweep_stages(str(tree)), left(tree)], [[], before], "a computer waits its day here too")
    start(tree)
    t.eq([left(tree), film(here), (here / "mine.txt").exists()], [[], b"new film", True], "the next start finishes it: what no bundle carries comes over, and the old copy goes")

    tree, here = on_shelf("no film")
    cut(t, tree, none, "in its place", "replace")
    t.eq((here / "media.mp4").exists(), False, "(the new one came without its film)")
    start(tree)
    t.eq([left(tree), film(here)], [[], b"old film"], "the one copy of the film is carried over before the held copy goes")

    tree, here = on_shelf("cut twice")
    cut(t, tree, none, "in its place", "replace")
    os.utime(held(tree)[0], (1, 1))
    (here / "mine.txt").write_text("written since")
    cut(t, tree, none, "between", "replace")
    t.eq([here.exists(), len(held(tree))], [False, 2], "(a second one cut between the two moves: two are held, and none is in the place)")
    start(tree)
    t.eq([left(tree), (here / "mine.txt").read_text(), film(here)], [[], "written since", b"old film"], "the latest comes back, not the older; and the film only the older had is with it")

    for what, note in (("held by an older Parseh, which wrote no note", False), ("and with the note, where another film was put there since", True)):
        tree, here = on_shelf(what.split(",")[0])
        cut(t, tree, none if note else new, "in its place", "replace")
        [hold] = held(tree)
        if note:
            import json
            (here / "media.mp4").write_bytes(b"\0\0\0\x20ftypisomsince")
            (hold / scratch.HELD_AS).write_text(json.dumps({"kind": "video", "mode": "text"}))
        else:
            (hold / scratch.HELD_AS).unlink()
        kept = film(hold / VIDEO)
        start(tree)
        t.eq([film(hold / VIDEO), sorted(os.listdir(hold / VIDEO)), film(here) == kept], [kept, ["media.mp4"], False], what + ": a film that is nowhere else is not thrown away, and only the film stays")
        shutil.rmtree(here)
        start(tree)
        t.eq(here.exists(), False, what + ": which is never taken for the video")
    tree, here = on_shelf("the same film")
    cut(t, tree, old, "in its place", "replace")
    (held(tree)[0] / scratch.HELD_AS).unlink()
    start(tree)
    t.eq([left(tree), film(here)], [[], b"old film"], "held by an older Parseh, and the same film to the byte: the held copy goes")


@test("a book replaced by its text alone, and killed once it was in its place")
def _(t):
    import bundle
    import json
    tree = t.tmp / "tree"
    here = tree / "books" / "german" / "mini-de"
    shutil.copytree(FIX / "books" / "german" / "mini-de", here)
    meta = json.loads((here / "book.json").read_text("utf-8"))
    (here / "audio").mkdir(exist_ok=True)
    (here / "audio" / "whole.mp3").write_bytes(b"ID3 the only recording")
    (here / "book.json").write_text(json.dumps(dict(meta, audio="audio/whole.mp3")), "utf-8")
    (here / "reader").mkdir(exist_ok=True)
    (here / "reader" / "old.html").write_text("of the text that was replaced")
    given = t.tmp / "text.zip"
    bundle.pack_book(str(here), audio="text", to=str(given))
    for how in ("nothing was carried over", "the recording had been carried over"):
        cut(t, tree, given, "in its place", "replace")
        t.eq([bool(json.loads((here / "book.json").read_text("utf-8")).get("audio")), (here / "audio").exists()], [False, False], "(the new book names no recording, and has none)")
        if how.startswith("the"):
            os.rename(held(tree)[0] / "mini-de" / "audio", here / "audio")
        scratch.sweep_stages(str(tree), age=0)
        t.eq([left(tree), (here / "audio" / "whole.mp3").read_bytes(), json.loads((here / "book.json").read_text("utf-8")).get("audio"), (here / "reader").exists()],
             [[], b"ID3 the only recording", "audio/whole.mp3", False], how + ": the recording is in the book, the book names it, and the old reader is gone")


@test("a deck killed while it was brought in")
def _(t):
    import decks
    was = decks.DIR
    tree = t.tmp / "tree"
    try:
        decks.set_dir(t.tmp / "from")
        deck = decks.create_deck("Travel", "fa")
        decks.add_item(deck["folder"], deck["slug"], ":::exercise flashcard\nfront: [گربه]{tl}\nback: cat\n:::")
        given, shelf = decks.export_zip(deck["folder"], deck["slug"], True)[0], t.tmp / "decks.zip"
        with open(shelf, "wb") as f:
            decks.backup_zip(to=f)
        decks.set_dir(tree / "exercises")
        for what, bring in (("a deck", lambda: decks.import_zip(given)), ("a backup of decks", lambda: decks.restore_zip(shelf, replace=True))):
            live, real = tree / "exercises", os.rename
            seen = {}

            def moved(a, b, *r, **k):
                if ".import-" in str(a) and not seen:
                    seen["disk"] = t.tmp / (what.replace(" ", "-"))
                    shutil.copytree(live, seen["disk"] / "exercises")
                return real(a, b, *r, **k)
            with mock.patch.object(os, "rename", moved):
                bring()
            t.eq([n for n in os.listdir(live / "persian") if n.startswith(".")], [], what + ": one that comes to its end leaves nothing")
            t.eq((os.stat(live / "persian" / "travel").st_mode & 0o777) == (os.stat(live / "persian").st_mode & 0o777), True, what + ": and its folder is as open as any other")
            hidden = lambda: [n for n in os.listdir(seen["disk"] / "exercises" / "persian") if n.startswith(".")]
            t.eq(len(hidden()), 1, "(" + what + ": killed, its hidden folder is left)")
            t.eq([len(scratch.sweep_stages(str(seen["disk"]), age=0)), hidden()], [1, []], what + ": the next start removes it")
    finally:
        decks.set_dir(was)


@test("a book on the shelf, killed while its reader was made")
def _(t):
    import serve
    given, made = book_zip(t), []
    tree = t.tmp / "tree"
    book = tree / "books" / "german" / "mini-de"
    tid = cut(t, tree, given, "making the reader")
    t.eq([(book / "book.json").is_file(), (book / "reader").exists(), left(tree)], [True, False, []], "(it is on the shelf, and has no reader)")

    def builds(code, said="", makes=True):
        def run(tool, args, **k):
            made.append(os.path.basename(args[1]))
            if makes:
                os.makedirs(os.path.join(args[1], "reader"), exist_ok=True)
                Path(args[1], "reader", "index.html").write_text("<head></head>")
            return types.SimpleNamespace(returncode=code, stdout="", stderr=said)
        return mock.patch.object(serve.inproc, "run_python", run)
    import appmode
    import make_index
    a, b = as_app(tree)
    look = lambda: {k: v for k, v in appadd.task(tid).items() if k in ("state", "line", "result")}
    with a, b, mock.patch.object(make_index, "shelf_dir", lambda: str(tree / "books")), mock.patch.object(appmode, "on", lambda: True):
        t.eq(look(), {"state": "running", "line": "Making the reader"}, "its task is not over: the reader is still to be made")
        import books
        import mobile
        with mock.patch.object(mobile, "_app", lambda: True):
            card = mobile.book_card(books.Book(str(book)))
            t.has(card, "Its reader is being made on this device", "and the shelf says the same")
            t.lacks(card, "data-unbuilt", "with no offer to have a computer build it")
        note = (book / readerpass.NOTE).read_text()
        with builds(1, "ValueError: line 3 is not closed", makes=False):
            serve.readers_owed()
        got = look()
        t.eq([got["state"], got["result"]["reader"], made], ["done", {"ok": False, "error": "ValueError: line 3 is not closed"}, ["mini-de"]], "one that cannot be made is said to be so, with why, and not tried again")
        serve.readers_owed()
        t.eq(made, ["mini-de"], "at no later start")
        with mock.patch.object(mobile, "_app", lambda: True):
            t.has(mobile.book_card(books.Book(str(book))), "data-unbuilt", "and the shelf offers a computer again")
        (book / readerpass.NOTE).write_text(note)
        with builds(-9, makes=False):
            serve.readers_owed()
        t.eq([len(made), look()["state"]], [1 + readerpass.STARTS, "done"], "nor is one whose making is stopped each time tried for ever")
        (book / readerpass.NOTE).write_text(note)
        with builds(0):
            serve.readers_owed()
        got = look()
        t.eq([got["state"], got["result"]["reader"], got["result"]["href"]], ["done", {"ok": True}, "/books/german/mini-de/reader/"], "the start makes it: the book can be opened")
        t.eq((book / readerpass.NOTE).exists(), False, "and nothing is owed any more")
    plain = tree / "books" / "german" / "from-elsewhere"
    shutil.copytree(book, plain, ignore=shutil.ignore_patterns("reader"))
    (plain / readerpass.NOTE).unlink(missing_ok=True)
    t.eq([readerpass.noted(str(plain)), readerpass.owed(str(plain))], [False, True], "a book that came with no reader another way is owed one too (fn/books-readers.py)")
    steps = [f for _n, f, _p in serve.START_AFTER_BIND]
    t.eq([serve._sweep_adds in steps, steps[-1] is serve.readers_owed], [True, True], "a start does both, and no other step waits for a long reader")


@test("a backup of a shelf, killed at its first reader")
def _(t):
    import shelf
    pack = t.tmp / "packed"
    for b in ("german/mini-de", "french/mini-fr"):
        shutil.copytree(FIX / "books" / b, pack / "books" / b, ignore=shutil.ignore_patterns("reader", "main.pdf"))
    given = shelf.pack("book", root=str(pack))[0]
    tree = t.tmp / "tree"
    cut(t, tree, given, "making the reader")
    t.eq(sorted(p.parent.name for p in tree.glob("books/*/*/book.json") if readerpass.owed(str(p.parent))), ["mini-de", "mini-fr"], "every book put back is owed its reader")
