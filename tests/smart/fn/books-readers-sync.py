# SPDX-License-Identifier: GPL-3.0-or-later
"""A DEVICE MAKES A READER WHILE A COMPUTER IS ASKED FOR IT (a0.8.11; lib/readerpass.py, lib/syncexchange.py bringing).  The device
waits for no computer that has not answered, so the answer may come once its own build has begun, or is over: one good reader
stands at the end, no fault is told, and the sync goes through.  Two installs (partner.py); the build is a stand-in that
writes what a real one does (lib/tex2html.py make)."""
import time
import types
from unittest import mock

from fn import test

DE, FR, NEW = "german/mini-de", "french/mini-fr", "italian/mini-it"


def books(*rels):
    def fill(tree, rels=rels):
        import shutil
        from pathlib import Path
        for rel in rels:
            shutil.copytree(Path(__file__).resolve().parents[2] / "fixtures/books" / rel, tree / "root/books" / rel, ignore=shutil.ignore_patterns(".*", "reader", "main.pdf"))
    return fill


def make(s, rel, who, during=None):
    """A reader of the text that is there when it begins; `during`: what happens while it is written."""
    import readerfiles
    import syncbuilds
    import time
    d = str(s.tree / "root/books" / rel)
    began, source = time.time_ns(), syncbuilds.source_hash(syncbuilds.unit_of_dir(d))
    if during:
        during()
    if readerfiles.put(d + "/reader", [("index.html", "<head>%s</head>made by %s of %s" % (readerfiles.stamp(), who, source))], began=began):
        syncbuilds.record(d, ["reader"], source)


def write(s, rel):
    """The text changed there."""
    p = s.tree / "root/books" / rel / "ch1.tex"
    p.write_text(p.read_text(encoding="utf-8") + "% more\n", encoding="utf-8")


def read(s, rel):
    """Who made the reader that stands, and whether it is of the text that is there; what is written down."""
    import readerpass
    import syncbuilds
    d = s.tree / "root/books" / rel
    page = (d / "reader/index.html").read_text(encoding="utf-8").split("made by ")[1].split(" of ")
    return [page[0], page[1] == syncbuilds.source_hash(syncbuilds.unit_of_dir(str(d))), readerpass._note(str(d)), sorted(p.name for p in d.glob(".reader-[!t]*"))]


@test("readers and sync: what a computer is bringing is known from its answer on, and only while it comes")
def _(t):
    import syncexchange as X
    s = t.stand(books(DE, FR), app=True)
    desk = s.partner("Desk", books(DE, FR))
    s.sync()
    desk.do(make, DE, "Desk")
    books(NEW)(desk_tree(desk))
    desk.do(make, NEW, "Desk")
    desk.do(write, NEW)                                         # its reader there is of the text before
    import syncbuilds
    import syncpacks
    import syncpeer
    seen, real, at = [], syncpeer.call, []

    def looked(fn):
        def look(*a, **k):
            at.append(sorted(X.bringing()))
            return fn(*a, **k)
        return look

    def call(pid, op, payload, **k):
        before = sorted(X.bringing())
        got = real(pid, op, payload, **k)
        seen.append((op, before))
        return got
    s.doors.post("/m/holds/api/mode", {"mode": "all"})
    with mock.patch.object(syncpeer, "call", call), mock.patch.object(syncbuilds, "after_pull", looked(syncbuilds.after_pull)), \
            mock.patch.object(syncpacks, "after_pull", looked(syncpacks.after_pull)):
        s.sync()
    both = ["book:" + DE, "book:" + NEW]
    t.eq([b for op, b in seen if op == "sync.have"][:1], [[]], "asked and not answered: nothing")
    t.eq([b for op, b in seen if op in ("sync.units", "sync.blobs", "sync.unit", "sync.blob")][0], both, "then the new book, and the reader it has; not the book of which it has none")
    t.eq(at[:2], [["book:" + DE], []], "its text come, the new book is waited for no more: its reader there is of an older text; and no book once the readers have come")
    t.eq([b for op, b in seen if op == "sync.offer"], [[]], "nothing once it has come, while this device sends")
    t.eq(sorted(X.bringing()), [], "nor after it")


def desk_tree(desk):
    from pathlib import Path
    return Path(desk.do(lambda s: str(s.tree)))


@test("readers and sync: a computer that goes silent in the middle brings nothing")
def _(t):
    import syncexchange as X
    import syncpeer
    s = t.stand(books(DE), app=True)
    desk = s.partner("Desk", books(DE))
    s.sync()
    desk.do(make, DE, "Desk")
    real, at = syncpeer.call, []

    def call(pid, op, payload, **k):
        if op in ("sync.blobs", "sync.blob") and not at:
            at.append(sorted(X.bringing()))
            desk.silent()
            time.sleep(X.TIMEOUT + 1)
            at.append(sorted(X.bringing()))
            time.sleep(2)
            at.append(sorted(X.bringing()))
        return real(pid, op, payload, **k)
    with mock.patch.object(syncpeer, "call", call):
        s.sync()
        for _i in range(200):
            if len(at) == 3 and not X._PULLS:
                break
            time.sleep(1)
    t.eq(at, [["book:" + DE], ["book:" + DE], []], "for no longer than one question may take, whatever the sync still tries")
    t.eq(sorted(X.bringing()), [], "nor once it has given up")
    desk.back()


#       the computer's text is newer, it has a reader of it, when it answers; the build here ends with -> the reader that stands, and how many were made here
WAYS = {"the same text, its reader, while one is made here": (False, True, "during", 0, "Desk", 1),
        "the same text, its reader, and the build here fails": (False, True, "during", 1, "Desk", 1),
        "a newer text and its reader, while one is made here": (True, True, "during", 0, "Desk", 1),
        "a newer text with no reader, while one is made here": (True, False, "during", 0, "here", 2),
        "a newer text with no reader, and the build here fails over it": (True, False, "during", 1, "here", 2),
        "the same text, its reader, just after one was made here": (False, True, "after", 0, "here", 1),
        "a newer text and its reader, just after one was made here": (True, True, "after", 0, "Desk", 1),
        "a newer text with no reader, just after one was made here": (True, False, "after", 0, "here", 2),
        "nothing newer, and no reader": (False, False, "during", 0, "here", 1)}
for name, (newer, has, when, code, who, times) in WAYS.items():
    @test("readers and sync: the computer answers with " + name)
    def _(t, newer=newer, has=has, when=when, code=code, who=who, times=times):
        import activity
        import readerpass
        import serve
        import threading
        s = t.stand(books(DE), app=True)
        desk = s.partner("Desk", books(DE))
        s.sync()
        if newer:
            time.sleep(5)
            desk.do(write, DE)
        if has:
            desk.do(make, DE, "Desk")
        made, told, synced = [], [], []

        def sync():
            s.sync()
            import syncexchange
            synced[:] = [(p.get("last") or {}) for p in syncexchange.status()["partners"].values()]

        def build(_tool, _args, **_k):
            made.append(1)
            first = len(made) == 1
            fails = code if first else 0
            if fails:
                sync()
            else:
                make(s, DE, "here", sync if first and when == "during" else None)
            return types.SimpleNamespace(returncode=fails, stdout="", stderr="ValueError: a file was not there" if fails else "")
        end = activity.end

        def over():
            for _i in range(5):
                for th in [x for x in threading.enumerate() if x.name == "readers"]:
                    th.join(600)
        with mock.patch.object(serve.inproc, "run_python", build), mock.patch.object(readerpass, "SOON", serve.readers_soon), \
                mock.patch.object(activity, "end", lambda tok, ok=True, **k: (told.append(ok), end(tok, ok=ok, **k))[1]):
            readerpass.soon()
            over()
            if when == "after":
                sync()
                over()
        t.eq(read(s, DE), [who, True, {}, []], "one reader, of the text that is here, and nothing owed or left lying")
        t.eq(len(made), times, "made here as often as it had to be")
        t.eq([x for x in told if not x], [], "no fault is told")
        t.eq([(x.get("complete"), x.get("failed"), x.get("error")) for x in synced], [(True, {}, None)], "and the sync went through")
