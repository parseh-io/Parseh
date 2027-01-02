# SPDX-License-Identifier: GPL-3.0-or-later
"""EVERY BOOK ON A DEVICE HAS A READER (a0.8.11; lib/readerpass.py owed, serve.py readers_soon): whatever brought the book
here -- a backup of everything or of the books, with Replace or adding, a bundle, the sync, a version or the bin put back, an
older Parseh -- its reader is made once that is over, and the shelf says that it is being prepared.  An add: fn/app-cut.py."""
import contextlib
import shutil
import threading
import types
from pathlib import Path
from unittest import mock

import appframe
import appmode
import books
import make_index
import mobile
import readerpass
import serve
import shelf
import syncbuilds
import syncexchange
import syncunits
import version
import workstate
from fn import ROOT, test

FIX = ROOT / "tests" / "fixtures" / "books"
DE, FR = "german/mini-de", "french/mini-fr"


class Device:
    """A tree of books on a device (or a computer), and the builds asked for: a stand-in writes the page."""

    def __init__(self, tree, app=True):
        self.top, self.app, self.made, self.works, self.fails, self.looks, self.brings = tree, app, [], [], {}, 0, set()

    def book(self, rel, reader=True):
        d = self.top / "books" / rel
        shutil.copytree(FIX / rel, d, ignore=shutil.ignore_patterns("reader", "main.pdf"))
        if reader:
            self.page(d)
        return d

    def page(self, d, by=version.VERSION):
        (d / "reader").mkdir(exist_ok=True)
        (d / "reader" / "index.html").write_text("<head>%s</head>" % readerpass.readerfiles.stamp(by))

    def build(self, tool, args, **k):
        rel = "/".join(Path(args[1]).parts[-2:])
        self.made.append(rel)
        code = self.fails.get(rel, 0)
        if not code:
            self.page(Path(args[1]))
        return types.SimpleNamespace(returncode=code, stdout="", stderr="ValueError: no" if code else "")

    def without(self):
        return sorted("/".join(p.parent.parts[-2:]) for p in self.top.glob("books/*/*/book.json") if not (p.parent / "reader" / "index.html").exists())

    def over(self):
        """The background work is over."""
        for th in [x for x in threading.enumerate() if x.name == "readers"]:
            th.join(20)
        return self.made

    def waits(self, n=1):
        """Until the background work has made `n`, or has seen twice that it is to wait."""
        was = self.looks
        for _i in range(500):
            if len(self.made) >= n or self.looks > was + 2:
                return
            threading.Event().wait(0.02)

    def work(self):
        self.looks += 1
        return {"work": list(self.works)}

    def card(self, rel):
        return mobile.book_card(books.Book(str(self.top / "books" / rel)))

    @contextlib.contextmanager
    def on(self):
        with mock.patch.object(appmode, "on", lambda: self.app), mock.patch.object(mobile, "_app", lambda: self.app), \
                mock.patch.object(books, "BOOKS_DIR", str(self.top / "books")), mock.patch.object(make_index, "shelf_dir", lambda: str(self.top / "books")), \
                mock.patch.object(serve.inproc, "run_python", self.build), mock.patch.object(workstate, "snapshot", self.work), \
                mock.patch.object(readerpass, "SOON", serve.readers_soon), mock.patch.object(serve, "books_page_soon", lambda *a: None), \
                mock.patch.object(serve, "notes_came_back", lambda d: None), mock.patch.object(serve, "ROOT", str(self.top)), \
                mock.patch.object(serve.Handler, "_write_library", lambda s: {"ok": True}), mock.patch.object(syncbuilds, "_ask_sync", lambda: None), \
                mock.patch.multiple(serve.bundle, ROOT=str(self.top)), mock.patch.object(syncexchange, "bringing", lambda: {"book:" + b for b in self.brings}), \
                mock.patch.dict(syncunits.SHELVES, books=str(self.top / "books")), \
                mock.patch.object(shelf.bundle.install, "__defaults__", (False, str(self.top), None)), mock.patch.object(shelf.bundle.inspect, "__defaults__", (str(self.top),)):
            yield self
            self.over()


def packed(t):
    return shelf.pack("book", root=str(t.tmp / "from"))[0]


def start(t, name, app=True):
    d = Device(t.tmp / name, app)
    src = Device(t.tmp / "from")
    if not src.top.exists():
        for rel in (DE, FR):
            src.book(rel)
    return d


def asked(d, path, body, **query):
    """A door of serve.py asked with a file -> what it answers."""
    h, got = serve.Handler.__new__(serve.Handler), []
    h._spool, h._raw, h.query = None, body, {k: [v] for k, v in query.items()}
    h.send_json = lambda doc, code=200, *a: got.append((code, doc))
    path(h)
    return got[0]


@test("readers: the backup of everything loaded on a device gives back every book that can be read")
def _(t):
    given = None
    for replace, here in ((True, (DE, FR)), (False, (DE,)), (False, ())):
        name = "%s over %d" % ("Replace" if replace else "Add", len(here))
        d = start(t, name.replace(" ", "-"))
        given = given or packed(t)
        for rel in here:
            d.book(rel)
        with d.on():
            d.works.append({"what": "job", "kind": "restore"})
            serve._backup_env()[0].restore["books"](given, replace)
            if set(here) != {DE, FR} or replace:
                d.waits()
            lack = sorted({DE, FR} if replace else {DE, FR} - set(here))
            t.eq((d.without(), d.made), (lack, []), name + ": (what it brought has none, and nothing is made while it loads)")
            for rel in lack:
                t.has(d.card(rel), "being prepared", name + ": the shelf says so")
                t.lacks(d.card(rel), "data-unbuilt", name + ": and offers nothing else")
            d.works.clear()
            t.eq((sorted(d.over()), d.without()), (lack, []), name + ": once it is over each is made, and no other")
            t.eq([p.name for p in d.top.glob("books/*/*/" + readerpass.NOTE)], [], name + ": and none is owed any more")


@test("readers: a book waits while a computer is bringing its text or its reader, and it alone; what a backup brought waits for none")
def _(t):
    d = start(t, "syncing")
    with d.on():
        d.book(FR, reader=False), d.book(DE, reader=False)
        d.brings = {DE}
        d.works.append({"what": "sync", "phase": "receiving", "kind": "book"})      # (what it is at now: no load of books here)
        readerpass.soon()
        d.waits(), d.waits(2)
        t.eq(d.made, [FR], "the other is made meanwhile")
        d.brings = set()
        t.eq(d.over(), [FR, DE], "and this one once the sync brings it no more")
    d = start(t, "syncing, loaded")
    with d.on():
        d.brings = {DE, FR}
        d.works.append({"what": "sync", "phase": "receiving", "kind": "book"})
        serve._backup_env()[0].restore["books"](packed(t), False)
        t.eq(sorted(d.over()), sorted([DE, FR]), "a backup's own are made at once")


@test("readers: a computer that is only asked holds nothing up")
def _(t):
    d = start(t, "asked")
    with d.on():
        d.book(DE, reader=False)
        for phase in ("starting", "scanning", "asking", "waiting for the other computer", "sending"):
            d.made.clear(), shutil.rmtree(d.top / "books" / DE / "reader", ignore_errors=True)
            d.works[:] = [{"what": "sync", "phase": phase, "kind": ""}]
            serve.readers_owed()
            d.waits()
            t.eq(d.made, [DE], phase + ": its reader is made")
            d.works.clear()
            d.over()


@test("readers: a load or a making that Android ends goes on at the next start")
def _(t):
    d = start(t, "cut")
    with d.on(), mock.patch.object(readerpass, "SOON", None):           # the app ended before any was made
        serve._backup_env()[0].restore["books"](packed(t), False)
        t.eq(d.without(), sorted([DE, FR]), "(none was made)")
    with d.on():
        d.fails[DE] = -9                                               # and the build process ended with it, once
        real = d.build

        def once(tool, args, **k):
            r = real(tool, args, **k)
            if r.returncode:
                d.fails.clear()
            return r
        with mock.patch.object(serve.inproc, "run_python", once):
            serve.readers_owed()
            d.over()
        t.eq((d.without(), sorted(d.made)), ([], sorted([DE, DE, FR])), "the start makes them all")


@test("readers: books an older Parseh left without one are found at a start")
def _(t):
    d = start(t, "older")
    for rel in (DE, FR):
        d.book(rel, reader=False)
    with d.on():
        serve.readers_owed()
        t.eq((sorted(d.over()), d.without()), (sorted([DE, FR]), []), "they are made")
        serve.readers_owed()
        t.eq(len(d.over()), 2, "once")


@test("readers: the other doors a book comes back by")
def _(t):
    import appholds
    import bundle
    import syncrules
    packed_ = None

    def whole(d):
        with open(packed_, "rb") as fh:
            return asked(d, lambda h: h._shelf_restore("book"), fh.read(), replace="1")

    def one(d):
        src = t.tmp / "one.zip"
        bundle.pack_book(str(t.tmp / "from" / "books" / DE), "full", to=str(src))
        return asked(d, lambda h: h._bundle_upload("book"), src.read_bytes())

    def sync(d):
        d.book(DE, reader=False)
        readerpass.soon()                                               # what AFTER_PULL has (serve.py main)

    def kept(d, there=False):
        def back(kid):
            if not there:
                d.book(DE, reader=False)
            return "book:" + DE
        if there:
            d.book(DE)
        unit = types.SimpleNamespace(kind="book", where=str(d.top / "books" / DE))
        with mock.patch.object(syncrules.synckeep, "put_back", back), mock.patch.object(syncexchange, "request", lambda *a: None), \
                mock.patch.object(syncrules.syncunits, "locate", lambda u: unit):
            return syncrules.put_back("k")

    def bin_(d):
        with mock.patch.object(books, "restore_trash", lambda n: d.book(DE, reader=False) and {}), mock.patch.object(appholds, "_rebuild_library", lambda: None):
            appholds.bin_restore("book", "x")

    def shown(d):
        d.book(DE, reader=False)
        d.card(DE)
    start(t, "x")
    packed_ = packed(t)
    for n, (name, do, want) in enumerate((("the books' own backup", whole, [DE, FR]), ("a bundle", one, [DE]), ("the sync", sync, [DE]), ("a version put back, of a book deleted", kept, [DE]),
                           ("a version put back over one", lambda d: kept(d, True), [DE]), ("the bin", bin_, [DE]), ("no door that says so: the shelf shows it", shown, [DE]))):
        for app in (True, False):
            d = start(t, "%d-%s" % (n, app), app)
            with d.on():
                do(d)
                t.eq(sorted(d.over()), sorted(want) if app else [], name + (": made on a device" if app else ": a computer makes none, as before"))
                t.eq([p.name for p in d.top.glob("books/*/*/" + readerpass.NOTE)], [], name + ": and nothing is written down for it" if not app else name + ": nothing is owed")
    d = start(t, "computer", app=False)
    with d.on():
        d.book(DE, reader=False)
        t.has(d.card(DE), "not built yet", "a computer's own words stay")


@test("readers: one that cannot be made is said to be so, and is not tried for ever")
def _(t):
    d = start(t, "bad")
    d.book(DE, reader=False)
    d.fails[DE] = 1
    with d.on():
        d.card(DE)
        d.over()
        c = d.card(DE)
        d.over()
        t.eq(d.made, [DE], "tried once")
        t.has(c, "This device could not make its reader", "the shelf says what is so")
        t.has(c, "data-unbuilt", "and opens what another computer can do")
        for names, said in ((["desk"], "reader. desk may: tap the book."), (["desk", "attic"], "reader. A paired computer may: tap the book.")):
            with mock.patch.object(appframe, "_computers", lambda: names):
                t.has(d.card(DE), said, "one paired is named as it is called, several in words that begin a sentence")
        d.fails.clear()
        with mock.patch.object(d, "page", lambda *a, **k: None):        # a build that ends well and leaves no page
            (d.top / "books" / DE / "ch1.tex").write_text("changed")
            d.card(DE)
            t.eq(len(d.over()), 2, "nor is one that says it was made and was not")


@test("readers: asked again while it works, it looks once more; two never make one book at once")
def _(t):
    d = start(t, "twice")
    d.book(DE, reader=False)
    real, gate, begun = d.build, threading.Event(), threading.Event()

    def slow(tool, args, **k):
        begun.set()
        gate.wait(10)
        return real(tool, args, **k)
    with d.on(), mock.patch.object(serve.inproc, "run_python", slow):
        readerpass.soon()
        begun.wait(10)
        d.book(FR, reader=False)
        readerpass.soon()
        gate.set()
        t.eq(d.over(), [DE, FR], "the one that came meanwhile is made too")
        for rel in (DE, FR):
            shutil.rmtree(d.top / "books" / rel / "reader")
        d.made.clear(), gate.clear(), begun.clear()
        readerpass.soon()
        begun.wait(10)
        threading.Thread(target=serve.readers_up_to_date, name="readers").start()       # the pass after an update, at the same time
        gate.set()
        t.eq(sorted(d.over()), sorted([DE, FR]), "each once, whoever asks")


@test("readers: the door an open shelf asks gives the cards that are over, and sees to those that are not")
def _(t):
    d = start(t, "door")
    d.book(DE), d.book(FR, reader=False)
    h, got = serve.Handler.__new__(serve.Handler), []
    h.query, h.command, h._spool, h._raw = {"made": [DE, FR, "no/book"]}, "GET", None, b""
    h.send_json = lambda doc, code=200, *a: got.append(doc)
    whole = books.all_books
    with d.on(), mock.patch.object(books, "all_books", lambda: whole(str(d.top / "books"))):
        h._route("GET", "/books/__glossing")
        t.eq(list(got[0]["cards"]), [DE], "the one that can be opened, and no other")
        t.has(got[0]["cards"][DE], '<a class="m-book"', "as the shelf draws it")
        t.eq(d.over(), [FR], "the one still without a reader is made")
