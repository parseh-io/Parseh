# SPDX-License-Identifier: GPL-3.0-or-later
"""A CANCEL STOPS THE WORK, WHATEVER KIND IT IS (lib/stopping.py; docs/sync.md "A job cancelled while it runs"), on the computer the job was
sent to: the real job thread, the real runner, the real `jobs.drop` its asker sends.  The programs at the end (a TeX, an aligner) are stood
in for: each writes half of what it makes, and the cancel arrives.  That real ones are gone: journey/core-stop.mjs."""
import contextlib
import json
import os
import threading
import time
from unittest import mock

from fn import test

JID, BOOK, D = "aaaabbbbcccc", "book:italian/storia", "root/books/italian/storia/"
WHOLE = {"main.pdf": "the last whole PDF", "main.aux": "whole", ".build-key": "an older key", "reader/index.html": "the last whole reader", ".reader-key": "older too"}


class Taker:
    """This computer, with a book and a document, working for another."""
    def __init__(self, t):
        import stopping
        import syncjobs
        import syncunits
        self.t, self.J, self.S, self.door, self.ran, self.half, self.goes_on = t, syncjobs, stopping, t.door(), [], None, False
        syncunits.configure(books=t.tmp / "root/books", library=t.tmp / "library")
        for n, x in {"book.json": '{"title": "Storia", "language": "italian", "main": "main.tex"}', "main.tex": "\\input{ch1}\n", "ch1.tex": "Una storia.\n", **WHOLE}.items():
            (t.tmp / D / n).parent.mkdir(parents=True, exist_ok=True)
            (t.tmp / D / n).write_text(x)
        stopping.started = self.started

    @contextlib.contextmanager
    def started(self, cmd, **_kw):
        """A program begins, and has written half a file when the asker cancels."""
        self.S.check()
        self.ran.append(os.path.basename(str(cmd[1] if len(cmd) > 1 and str(cmd[1]).endswith((".py", ".sh")) else [c for c in cmd if str(c).endswith((".py", ".tex"))][-1])))
        if self.half:
            self.half.write_text("half")
        while self.goes_on:
            time.sleep(1)
            self.S.check()
        self.cancel()
        self.S.check()
        yield mock.Mock(returncode=0, stdout=[], wait=lambda *_a: 0, poll=lambda: 0, communicate=lambda *_a, **_k: ("", ""))

    def cancel(self, jid=JID):
        self.J.op_drop("asker", {"id": jid, "cancelled": True}, None)

    def begin(self, kind, args, unit=None, jid=JID):
        self.rec = {"id": jid, "kind": kind, "unit": unit, "args": args, "asked_by": "asker", "asked_by_name": "Asker", "state": "taken", "say": "", "at": time.time(), "result": None, "outputs": {}, "inputs": {}}
        self.J._doc()["doing"][jid] = self.rec
        self.thread = threading.Thread(target=self.J._work, args=(jid,), daemon=True)
        self.thread.start()
        return self

    def over(self, words):
        self.t.clock.move(5)
        self.t.eq((self.thread.is_alive(), self.rec["state"], JID in self.J._doc()["doing"]), (False, "cancelled", False), words)

    def book_as_it_was(self, words):
        d = self.t.tmp / D
        self.t.eq(({n: (d / n).read_text() for n in WHOLE}, (d / "main.log").exists(), [n for n in os.listdir(d) if n.endswith(".back")]), (WHOLE, False, []), words)


@test("a book's build, cancelled")
def _(t):
    import bookbuild
    k, d = Taker(t), str(t.tmp / D)
    with mock.patch.object(bookbuild, "ROOT", str(t.tmp / "root")):
        k.half = t.tmp / D / "main.pdf"
        k.begin("book-build", {"what": "pdf"}, BOOK).over("the job is over")
        t.eq((k.ran, bookbuild.status(d)["state"]), (["build.sh"], "failed"), "and the build with it")
        t.has(" ".join(bookbuild.status(d)["log"]), "cancelled it", "which says why")
        k.book_as_it_was("the last whole PDF and all that goes with it are back")


@test("a build somebody here wants too")
def _(t):
    import bookbuild
    for first in ("the job", "here"):
        k, d = Taker(t), str(t.tmp / D)
        bookbuild.JOBS.clear()
        k.goes_on = True
        with mock.patch.object(bookbuild, "ROOT", str(t.tmp / "root")):
            if first == "here":
                bookbuild.start(d, "pdf")
            k.begin("book-build", {"what": "pdf"}, BOOK)
            t.clock.move(3)
            if first == "the job":
                t.eq(bookbuild.start(d, "pdf")[1], False, "asked for here while it runs, it is the same build")
            t.clock.move(2)
            k.cancel()
            t.clock.move(5)
            t.eq((k.thread.is_alive(), len(k.ran), bookbuild.status(d)["state"]), (False, 1, "running"), "the job ends, the build goes on: begun by " + first)
            k.goes_on = False
            t.clock.move(5)


@test("a document's PDF, cancelled")
def _(t):
    k = Taker(t)
    import server
    import store
    doc = store.create("---\ntitle: A doc\nlang: it\ntarget: en\n---\n\nText.\n")["id"]
    (t.tmp / "library/english" / doc / "build/images").mkdir(parents=True)
    pdf, picture = t.tmp / "library/english" / doc / "build/main.pdf", t.tmp / "library/english" / doc / "build/images/a.png"
    pdf.write_text("the last whole PDF")
    picture.write_text("its picture")
    k.half = pdf
    with mock.patch.object(k.J, "DOC_BUILD", server.build_lent):
        k.begin("doc-build", {"scale": 1.5}, "doc:english/" + doc).over("the job is over")
    t.eq((k.ran, pdf.read_text(), picture.read_text()), (["main.tex"], "the last whole PDF", "its picture"), "the last whole PDF and its pictures are back")
    free = server._doc_lock(doc).acquire(blocking=False)
    t.eq(free, True, "and it can be built again")


@test("a narration's alignment and exact word times, cancelled")
def _(t):
    import getstt
    k = Taker(t)
    k.begin("narration-align", {}, BOOK).over("the alignment is over")
    t.eq(k.ran, ["timestamp.py"], "and no reader is made: there are no new times to show")
    k = Taker(t)
    (t.tmp / "a.pcm").write_bytes(b"\0\1" * 100)
    (t.tmp / "s.json").write_text("[]")
    with mock.patch.object(k.J, "_pull_inputs", lambda _rec, _say: {"audio.pcm": str(t.tmp / "a.pcm"), "segments.json": str(t.tmp / "s.json")}), mock.patch.object(getstt, "aligner_path", lambda _lang: str(t.tmp)):
        k.begin("word-align", {"lang": "it", "audio": "audio.pcm"}).over("the word times are over")
    t.eq(k.ran, ["ctcalign.py"], "their program had begun")


@test("an estimate by the sound, cancelled")
def _(t):
    import math
    import wavealign
    k, asked, answered = Taker(t), [], []
    solve, whole = wavealign._Engine._solve, wavealign.estimate_pieces
    n, texts = 6000, ["uno due tre quattro cinque sei sette otto"] * 100
    values = [abs(math.sin(i / 9.0)) if (i // 40) % 4 else 0.0 for i in range(n * 6)]

    def piece(*a, **kw):
        asked.append(1)
        if len(asked) == 1:
            k.cancel()
        return solve(*a, **kw)
    with mock.patch.object(wavealign._Engine, "_solve", piece), mock.patch.object(wavealign, "estimate_pieces", lambda *a, **kw: answered.append(whole(*a, **kw)) or answered[-1]):
        k.begin("estimate", {"kind": "point", "start": 0.0, "end": n * 6 / 100.0, "texts": texts, "values": values, "times": None}).over("it is over")
    t.eq((bool(asked), answered), (True, []), "in the middle, not worked out to its end")


def counting(t):
    """A computer that counts a language's meanings: the real task, its reading of the books stood in for."""
    import glosscorpus
    import glosscount
    import tasks
    k = Taker(t)
    tasks._TASKS.clear()
    tasks._STATE["loaded"] = False
    k.ends_after = 0

    def compile_(_code, _gloss, say=None, cancel=None, **_kw):
        while not cancel():
            time.sleep(1)
        time.sleep(k.ends_after)
        return {"state": "stopped"}
    glosscorpus.compile = compile_
    glosscount.possible = lambda _code, _gloss: (True, "")
    return k, tasks, glosscount


@test("a count of the meanings, cancelled")
def _(t):
    k, tasks, glosscount = counting(t)
    k.begin("gloss-count", {"code": "fa", "gloss": "en"})
    t.clock.move(3)
    tid = glosscount._live("fa", "en")["id"]
    t.eq(tasks.get(tid)["state"], "running", "it counts")
    k.cancel()
    k.over("cancelled, the job is over")
    t.eq(tasks.get(tid)["state"], "stopped", "and so is the count")
    own = glosscount.start("fa", "it")
    k.begin("gloss-count", {"code": "fa", "gloss": "it"})
    t.clock.move(3)
    k.cancel()
    t.clock.move(5)
    t.eq((k.thread.is_alive(), tasks.get(own)["state"]), (False, "running"), "one somebody began on this computer goes on")
    tasks.cancel(own)
    t.clock.move(5)


@test("a count cancelled, and Parseh killed before it had ended")
def _(t):
    k, tasks, glosscount = counting(t)
    k.ends_after = 60
    k.begin("gloss-count", {"code": "fa", "gloss": "en"})
    t.clock.move(3)
    tid = glosscount._live("fa", "en")["id"]
    kept = lambda: json.loads((t.tmp / "config/tasks" / (tid + ".json")).read_text())
    k.cancel()
    t.clock.move(2)
    t.eq((kept()["state"], kept().get("asked")), ("running", "cancel"), "while it ends, the cancel is on the disk already")
    store = t.tmp / "killed"
    store.mkdir()
    (store / (tid + ".json")).write_text(json.dumps(kept()))
    with mock.patch.object(tasks, "STORE", str(store)), mock.patch.object(tasks, "_TASKS", {}), mock.patch.object(tasks, "_STATE", {"loaded": False}):
        tasks.load()
        got = json.loads((store / (tid + ".json")).read_text())
    t.eq((got["state"], got.get("dismissed")), ("stopped", True), "so the next start closes it, and does not go on with it")
    t.clock.move(90)
    t.eq(kept()["state"], "stopped", "left alone, it ends")


@test("what is written over is whole after a stop")
def _(t):
    import stopping as S
    images, one, new = t.tmp / "images", t.tmp / "one", t.tmp / "new"

    def make(said):
        images.mkdir()
        (images / "a").write_text(said)
    said = lambda: (images / "a").read_text()
    make("old")
    (t.tmp / ".images.kept/of a Parseh killed outright").mkdir(parents=True)
    with S.ours(), S.whole([], again=[str(images)]):
        t.eq(images.exists(), False, "a folder made again from nothing is out of the way meanwhile")
        make("new")
    t.eq((said(), os.listdir(t.tmp)), ("new", ["images"]), "the new one stays, and nothing beside it")
    for made in (True, False):
        with contextlib.suppress(S.Stopped), S.job(lambda: True), S.whole([], again=[str(images)]):
            if made:
                make("half")
            S.check()
        t.eq((said(), os.listdir(t.tmp)), ("new", ["images"]), "stopped, the one before is back: " + ("half made" if made else "not made yet"))
    one.write_text("whole")
    for how, stopped, want in (("stopped", True, ("whole", False)), ("failed by itself", False, ("half", True))):
        one.write_text("whole")
        new.unlink(missing_ok=True)
        with contextlib.suppress(S.Stopped, ValueError), S.job(lambda: stopped), S.whole([str(one), str(new)]):
            one.write_text("half")
            new.write_text("half")
            raise ValueError if not stopped else S.Stopped
        t.eq((one.read_text(), new.exists()), want, "files: " + how)


@test("whose cancel it is")
def _(t):
    import stopping as S
    got = {}

    def on_another(name, fn):
        th = threading.Thread(target=lambda: got.update({name: fn()}))
        th.start()
        th.join()
    with S.job(lambda: True):
        on_another("another thread", lambda: S.asker()())
        on_another("another, under this job", S.here(lambda: S.asker()()))
        with S.ours():
            got["ours"] = S.asker()()
        got["the job again"] = S.asker()()
    got["after it"] = S.asker()()
    t.eq(got, {"another thread": False, "another, under this job": True, "ours": False, "the job again": True, "after it": False}, "a cancel is heard where its job works, and nowhere else")
