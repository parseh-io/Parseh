# SPDX-License-Identifier: GPL-3.0-or-later
"""A BOOK BUILT FROM A PAGE (lib/bookbuild.py): the job and what it says, its route, the command it is; and two builds of one reader at once
(lib/readerfiles.py)."""
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fn import ROOT, test

FIX = ROOT / "tests/fixtures/books"


def empty(t):
    d = t.tmp / "books/japanese/tale"
    d.mkdir(parents=True)
    (d / "book.json").write_text('{"slug": "tale"}', encoding="utf-8")
    return str(d)


def ran(t, d, said, code=0, what="pdf"):
    import bookbuild
    bookbuild.start(d, what, runner=lambda _cmd, say: [say(x) for x in said] and code)
    t.clock.rest()
    return bookbuild.status(d)


@test("a build: what it says")
def _(t):
    import bookbuild
    import making
    d = empty(t)
    t.eq(bookbuild.status(d)["state"], "idle", "before the first there is none")
    st = ran(t, d, ["== tale", "   pdf: 0 overfull boxes, 19 pages"])
    t.eq((st["state"], st["ok"], st["code"], st["log"]), ("done", True, 0, ["== tale", "   pdf: 0 overfull boxes, 19 pages"]), "done, with every word it said")
    st = ran(t, d, ["line %d" % i for i in range(bookbuild.KEEP + 50)])
    t.eq((len(st["log"]), st["log"][-1]), (bookbuild.KEEP, "line %d" % (bookbuild.KEEP + 49)), "of a long one the end is kept")
    st = ran(t, d, ["== tale", "   NO LOG at /books/german/tale/main.log -- lualatex did not run", "   NO HYPHENATION PATTERNS for ngerman -- every line was broken at ENGLISH",
                    "   points.  The PDF is sound and the line breaks are wrong; fix it with", "   ./install.sh --pdf and rebuild with --force.", "   the PDF did not build -- writing the reader anyway", "",
                    "0 book(s) built, 0 unchanged", "Serve everything with:  ./serve.sh"], 1)
    said = "\n".join(st["log"])
    t.eq((st["state"], st["ok"]), ("failed", False), "one that fails says so")
    t.lacks(said, __import__("re").compile(r"\./serve\.sh|\./install\.sh|NO LOG|NO HYPHENATION|--force"), "with nothing to type in a terminal")
    for words in ("LaTeX could not run: LuaLaTeX is not on this computer", "no hyphenation patterns for German on this computer", "Parseh cannot install"):
        t.has(said, words, "in plain words: " + words)
    t.has(making.build_words(st["log"]), "the PDF was not made -- LaTeX could not run", "and in one sentence")
    kept = [l.split('"')[1].replace("$slug", "tale") for l in (Path(bookbuild.ROOT) / "build.sh").read_text(encoding="utf-8").splitlines() if l.strip().startswith('echo "==') and "keeping the PDF" in l]
    t.eq([len(kept), ran(t, d, kept)["log"]], [1, ["== tale: unchanged, keeping the PDF"]], "a book not changed says that its PDF is kept, and no option of a terminal's")


@test("a build: one of a book at a time")
def _(t):
    import time
    import bookbuild
    d, kept = empty(t), []
    slow = lambda _cmd, _say: kept.append(1) or time.sleep(60) or 0
    first = bookbuild.start(d, "pdf", runner=slow)
    second = bookbuild.start(d, "html", runner=slow)
    t.eq((first[1], second[1], second[0]["what"]), (True, False, "pdf"), "a second is answered with the first")
    t.clock.move(90)
    t.clock.rest()
    t.eq((len(kept), bookbuild.start(d, "html", runner=slow)[1]), (1, True), "when it has ended another may start")
    t.clock.move(90)
    t.clock.rest()
    try:
        bookbuild.start(d, "sideways")
        said = ""
    except ValueError as e:
        said = str(e)
    t.has(said, "no such build", "a build there is not is refused")


@test("a build: its command")
def _(t):
    import bookbuild
    d, sh = str(ROOT / "books/japanese/momotaro"), os.path.join(bookbuild.ROOT, "build.sh")
    with patch.object(bookbuild, "_sh", lambda: True):
        t.eq((bookbuild.command(d, "pdf"), bookbuild.command(d, "html")), (["sh", sh, "japanese/momotaro"], ["sh", sh, "--html", "japanese/momotaro"]), "build.sh where there is a shell")
    with patch.object(bookbuild, "_sh", lambda: False):
        t.eq(bookbuild.command(d, "html")[1:], [os.path.realpath(bookbuild.__file__), os.path.realpath(d), "--html"], "Parseh's own where there is none")
    with patch.object(bookbuild.runtime, "WIN", True):
        t.eq(bookbuild._sh(), False, "as on Windows")


@test("a build: Parseh's own, with no shell")
def _(t):
    import bookbuild
    import inproc
    inproc.way = lambda: "here"
    for code, folder in (("en", "english"), ("fa", "persian"), ("ja", "japanese")):
        d, said = t.tmp / "books" / folder / ("mini-" + code), []
        shutil.copytree(FIX / folder / d.name, d, ignore=shutil.ignore_patterns("reader", ".*"))
        ok = bookbuild.build(str(d), html_only=True, say=said.append, index=False)
        t.eq((ok, (d / "reader/index.html").is_file(), "the reader" in said), (True, True, True), code + ": it makes the reader, and says so")


@test("a build: its route")
def _(t):
    import bookbuild
    book = t.tmp / "root/books/japanese/tale"
    book.mkdir(parents=True)
    (book / "book.json").write_text('{"slug": "tale", "language": "ja"}', encoding="utf-8")
    door, calls = t.door(), []
    bookbuild.JOBS.clear()

    def start(d, what="pdf", runner=None, **_k):
        calls.append((os.path.realpath(d), what))
        return {"state": "running", "what": what, "log": []}, len(calls) == 1
    with patch.object(bookbuild, "start", start):
        r = door.post("/books/japanese/tale/__build", {"what": "html"})
        t.eq((r.status, r.json["ok"], calls), (200, True, [(os.path.realpath(book), "html")]), "a card starts the one it asks for")
        t.eq(door.post("/books/japanese/tale/reader/__build", {"what": "html"}).status, 409, "a reader asks beside itself, and is told one is running")
    r = door.get("/books/japanese/tale/reader/__build/status")
    t.eq((r.status, r.json["ok"], r.json["state"], r.json["what"], r.json["log"], r.json["on"]), (200, True, "idle", None, [], ""), "how it is going, and that no other computer does it")
    for name, method, path, body, want in (("a book there is not", "POST", "/books/japanese/nothing/__build", {}, 404), ("a path outside", "POST", "/books/%2e%2e%2fsomewhere/__build", {}, 404),
                                           ("a build there is not", "POST", "/books/japanese/tale/__build", {"what": "sideways"}, 400), ("a look at the door that builds", "GET", "/books/japanese/tale/__build", None, 405)):
        t.eq(door.ask(method, path, body).status, want, "refused: " + name)
    t.eq(bookbuild.JOBS, {}, "and nothing was started by any of them")


@test("a reader in chapters")
def _(t):
    import tex2html
    chaps = lambda n: {"sections": [(i, '<section class="chapter" data-ch="%d">c%d</section>' % (i, i)) for i in range(n)], "tail": '<div class="gap last"></div>'}
    t.eq(tex2html.one_chapter_at_a_time(chaps(1), "WHOLE"), ("WHOLE", []), "a book of one is one page")
    shell, files = tex2html.one_chapter_at_a_time(chaps(3), "WHOLE")
    t.ok("c0" in shell and "c1" not in shell and "c2" not in shell, "of three, the first is in the page", shell)
    t.has(shell, 'data-ch="1" data-part="ch-1.html"', "the others have a place in it, and the name of their file")
    t.has(shell, '<div class="gap last"></div>', "with the end of the book")
    t.eq([(n, "c%d" % (i + 1) in x) for i, (n, x) in enumerate(files)], [("ch-1.html", True), ("ch-2.html", True)], "and are in those files")


# ---------------------------------------------------------------- two builds of one reader
def turns(t):
    """An Italian book; build(meanwhile): the reader made, `meanwhile` happening once it has read the text; what sync is told."""
    import syncbuilds
    import texwrite
    d, told = t.tmp / "books/italian/mini-it", []
    shutil.copytree(FIX / "italian/mini-it", d, ignore=shutil.ignore_patterns("reader", ".*"))
    syncbuilds.record = lambda _folder, parts=None, source=None: told.append(parts)
    syncbuilds.source_hash = lambda _u: "h"

    def build(meanwhile=None):
        spec = importlib.util.spec_from_file_location("tex2html_%d" % len(told), ROOT / "lib/tex2html.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)                                    # a second program's own
        real = m.T.parse_book

        def held(*a, **k):
            m.T.parse_book = real
            got = real(*a, **k)
            t.clock.move(1)
            if meanwhile:
                meanwhile()
            return got
        m.T.parse_book = held
        with patch.object(sys, "argv", ["tex2html.py", "--book", str(d)]):
            m.main()
        t.clock.move(1)
    edit = lambda word: texwrite.edit_chunk(str(d / "ch1.tex"), 0, {"en": word})
    return SimpleNamespace(d=d, told=told, build=build, edit=edit, page=lambda: "".join(p.read_text(encoding="utf-8") for p in sorted((d / "reader").glob("*.html"))))


OLD, NEW = "glossa-vecchia", "glossa-nuova"


@test("two builds of a reader: the last to begin stands")
def _(t):
    import readerfiles
    b = turns(t)
    b.edit(OLD)
    b.build()
    t.has(b.page(), OLD, "a chunk's meaning is in the reader")
    b.told.clear()
    b.build(meanwhile=lambda: (b.edit(NEW), b.build()))
    t.eq((NEW in b.page(), OLD in b.page()), (True, False), "an edit saved while a build ran is not undone by it")
    t.eq(b.told, [["reader"]], "and only one of the two says it made the reader")
    t.eq([p.name for p in b.d.iterdir() if p.name.startswith(readerfiles.ASIDE)], [], "with nothing left of the other")
    out, first = str(b.d / "reader"), __import__("time").time_ns()
    t.clock.move(1)
    second = __import__("time").time_ns()
    t.clock.move(1)
    put = lambda word, began: readerfiles.put(out, [("index.html", word)], began=began)
    t.eq((put(OLD, first), put(NEW, second), b.page()), (True, True, NEW), "one that began while another ran, and ends last, stands: it is told by when it began, not by when it wrote")
    (b.d / readerfiles.TURN).write_text(str(__import__("time").time_ns() + 3600 * 10 ** 9))
    b.edit(OLD)
    b.build()
    t.has(b.page(), OLD, "a clock that was put back stops no build")


@test("two builds of a reader: another computer's")
def _(t):
    import time
    import syncbuilds
    b = turns(t)
    b.edit(NEW)
    b.build()
    page, unit = b.page(), SimpleNamespace(kind="book", where=str(b.d))
    (t.tmp / "theirs").write_text("THEIRS")
    put = lambda began: bool(syncbuilds._write_part(unit, "reader", {"reader/index.html": "sha"}, {"sha": str(t.tmp / "theirs")}, began=began))
    t.eq((put(1), b.page() == page), (False, True), "one begun before ours does not lie over it")
    t.eq((put(time.time_ns()), b.page()), (True, "THEIRS"), "one begun since does")


@test("a build of the PDF, and an edit meanwhile")
def _(t):
    import bookbuild
    import stopping
    import syncbuilds
    d = t.tmp / "x"
    (d / "reader").mkdir(parents=True)
    (d / "book.json").write_text('{"title": "x", "language": "it", "main": "main.tex"}')
    (d / "main.pdf").write_text("whole")
    (d / "reader/index.html").write_text("before")
    try:
        with stopping.job(lambda: True), stopping.whole(bookbuild._written(str(d), "pdf")):
            (d / "main.pdf").write_text("half")
            (d / "reader/index.html").write_text("after the edit")
            raise stopping.Stopped("x")
    except stopping.Stopped:
        pass
    t.eq(((d / "main.pdf").read_text(), (d / "reader/index.html").read_text()), ("whole", "after the edit"), "stopped, the last whole PDF is back and the reader is the edit's")
    for edited, want in ((True, [(["pdf"], "one")]), (False, [(["reader", "pdf"], "one")])):
        source, got = ["one"], []

        def runner(_cmd, _say):
            source[0] = "two" if edited else "one"
            return 0
        with patch.object(syncbuilds, "unit_of_dir", lambda _d: "unit"), patch.object(syncbuilds, "source_hash", lambda _u: source[0]), \
                patch.object(syncbuilds, "record", lambda _d, parts=None, source=None: got.append((parts, source))):
            bookbuild._build_job({"what": "pdf", "log": []}, [], runner, str(d))
        t.eq(got, want, "it is of the text it began with" + (", and the reader the edit's" if edited else ", and so is the reader"))
