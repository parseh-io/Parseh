# SPDX-License-Identifier: GPL-3.0-or-later
"""A BOOK BEING MADE BY AN AGENT.  The agent is tests/making_agent.py, which calls Parseh's own tools batch by batch; here the tools
run in this process.  The shelf `making` has a book for each place the making can be at:
  not-started   the folder alone, its reader with no chapter in it
  one-behind    batch 1 written, its reader older than it
  one-in        batch 1 written and in the reader
  all-in        both batches in the reader, the agent waiting for the next part
  parts         the first half given as part 1, recovered, its chapter table written; the second half is beside it, not sent
  finished      all of it made, and the making over
  farsi         (persian) batch 1 in the reader, no short vowels, IPA
A scene is making/<book>[, <circumstance>]; `the agent's next step` is a later() of each."""
import contextlib
import io
import json
import shutil
import sys

from scene import LOADED, scene, shelf

MODELS = {"english": "english/mini-en", "persian": "persian/mini-fa"}
FARSI = {"lang": "fa", "gloss": "en", "title": "فارسی شکر است", "title_latin": "Farsi shekar ast", "author": "محمدعلی جمال‌زاده",
         "author_latin": "Mohammad-Ali Jamalzadeh", "translit": "ipa"}


def agent():
    """The stand-in, its tools Parseh's own run in this process (the guard of a test refuses a second one)."""
    import inproc
    import making_agent

    def tool(book, name, *args, ok=(0,)):
        r = inproc.run_main(str(making_agent.REPO) + "/lib/" + name, args, book)
        out = (r.stdout + r.stderr).strip()
        if r.returncode not in ok:
            raise AssertionError("%s failed (%d):\n%s" % (name, r.returncode, out))
        return out
    making_agent.tool = tool
    return making_agent


def model(d):
    from fn import ROOT
    return str(ROOT / "tests/fixtures/books" / MODELS[d.parent.name])


def step(d):
    return agent().step(str(d), model(d))


def reader(d):
    import inproc
    from fn import ROOT
    r = inproc.run_main(str(ROOT / "lib/tex2html.py"), ["--book", str(d)])
    if r.returncode:
        raise AssertionError(r.stdout + r.stderr)
    LOADED["reader-shelf"].at_the_hub(d / "reader")
    return r.stdout


def make(books, slug, first=0, count=2, fields=None, options=None, folder="english"):
    import making
    text = books / folder / "x"
    said = "\n\n".join(t for t, _ in agent().model_paragraphs(model(text), first + count)[first:]) + "\n"
    r = making.make(dict({"lang": "en", "gloss": "en", "title": "The Clock", "title_latin": "The Clock", "author": "a fable",
                          "author_latin": "a fable"}, slug=slug, **(fields or {})), {"name": "the-clock.txt", "data": said.encode()}, options, into=str(books))
    return books / r["dir"]


def older(p, seconds=3600):
    import os
    was = p.stat().st_mtime - seconds
    os.utime(p, (was, was))


@shelf("making")
def tree(tree):
    import making
    books = tree / "root/books"
    books.mkdir(parents=True)
    with contextlib.redirect_stdout(io.StringIO()):
        for slug, steps, behind in (("not-started", 0, 0), ("one-behind", 3, 3), ("one-in", 3, 0), ("all-in", 5, 0), ("finished", 5, 0)):
            d = make(books, slug)
            for k in range(steps):
                if k == steps - behind:
                    reader(d)
                step(d)
            if not behind:
                reader(d)
            else:
                older(d / "reader/index.html")
            if slug == "finished":
                making._end_making(str(d))
        d = make(books, "parts", count=1)
        step(d), step(d), reader(d)
        d = make(books, "farsi", fields=FARSI, options={"marks": "nomarks"}, folder="persian")
        step(d), step(d), step(d), reader(d)
        (tree / "part2.txt").write_text(agent().model_paragraphs(model(books / "english/x"), 2)[1][0] + "\n", encoding="utf-8")


# ---------------------------------------------------------------- the computer it is on
def computer(s, sh=True, tex=True, device=False):
    """The door over the shelf.  Stood in for: the file manager, the draft's typesetting (journey/books-making.mjs runs the real one),
    a full build's PDF; the check before it and the reader are Parseh's own tools, in this process."""
    import bookbuild
    import inproc
    import making
    s.door()
    import books
    import newbook
    from fn import ROOT
    books.all_books.__defaults__, newbook.ROOT = (str(s.tree / "root/books"), None), str(s.tree / "root")      # (both named their folder before the tree was)
    if not (s.tree / "root/youtube/lib").exists():
        (s.tree / "root/youtube/lib").symlink_to(ROOT / "youtube/lib")
    LOADED["reader-shelf"].built_here()
    agent()
    if device:
        import network
        network.where = lambda ip, doc=None: network.LAN
        network.may_connect = lambda ip, doc=None: True
        network.let_in = lambda *a, **k: True
    # a tool run in a thread here prints into what inproc keeps for it, also while the test's door has put its own in sys.stdout's place
    import builtins
    said = builtins.print

    def printed(*a, file=None, **k):
        said(*a, file=file or getattr(inproc._LOCAL, "stdout", None) or sys.stdout, **k)
    builtins.print = printed
    opened = s.tree / "opened.txt"
    making.open_folder = lambda path: opened.write_text((opened.read_text() if opened.exists() else "") + path + "\n") and None
    real = shutil.which
    shutil.which = lambda name, *a, **k: None if name == "lualatex" and not tex or name == "sh" and not sh else real(name, *a, **k) or "/usr/bin/" + name

    def run(cmd, say, book=None):
        if str(cmd[1]).endswith("verify_book.py"):
            r = inproc.run_main(cmd[1], cmd[2:])
            for line in (r.stdout + r.stderr).splitlines():
                say(line)
            return r.returncode
        # (the book is named by its way from this checkout's books/, `../` and all: bookbuild.book_arg)
        d = next(d for d in ((ROOT / "books" / a).resolve() for a in map(str, cmd[1:])) if (d / "book.json").is_file())
        if "--draft" in cmd:
            (d / "frankdraft.pdf").write_bytes(b"%PDF-1.4 " + " ".join(cmd[cmd.index("--draft") + 1:]).encode())
            return 0
        reader(d)
        if "--html" not in cmd:
            (d / "main.pdf").write_bytes(b"%PDF-1.4")
        return 0
    start, finish = bookbuild.start, making.finish_start
    bookbuild.start = lambda book_dir, what="pdf", runner=None, chapters=(), stopped=None: start(book_dir, what, runner or run if bookbuild.available(what)[0] else None, chapters, stopped)
    making.finish_start = lambda book_dir, runner=None, wait=1.0: finish(book_dir, run, wait)


def also(sc, path):
    """What happens behind the page of the book at `path`."""
    def d(s):
        return s.tree / "root/books" / path

    def edit(s, name, change):
        p = d(s) / name
        p.write_text(change(p.read_text(encoding="utf-8")), encoding="utf-8")

    sc.later("the agent's next step")(lambda s: step(d(s)))
    sc.later("the agent touches its last batch")(lambda s: edit(s, "ch1.tex", lambda t: t + "% again\n"))
    sc.later("the source is not what the book says")(lambda s: edit(s, "source/paras/ch1_p00.txt", lambda t: t.replace("old man", "old men")))
    sc.later("the source is right again")(lambda s: edit(s, "source/paras/ch1_p00.txt", lambda t: t.replace("old men", "old man")))
    sc.later("the instructions are old ones")(lambda s: edit(s, "AGENTS.md", lambda t: "old"))
    sc.later("made under an older Parseh")(lambda s: edit(s, "making.json", lambda t: json.dumps(dict(json.loads(t), parseh="a0.1.0"))))

    @sc.later("the record half written")
    def _(s):
        s.tree.joinpath("kept.json").write_text((d(s) / "making.json").read_text(encoding="utf-8"), encoding="utf-8")
        (d(s) / "making.json").write_text('{"state": "maki', encoding="utf-8")

    @sc.later("the record whole again")
    def _(s):
        (d(s) / "making.json").write_text(s.tree.joinpath("kept.json").read_text(encoding="utf-8"), encoding="utf-8")

    @sc.later("look at the folder")
    def _(s):
        """Every file of the book, by name; the text of those that are text."""
        out = {}
        for p in sorted(d(s).rglob("*")):
            if p.is_file() and p.suffix != ".html":
                out[p.relative_to(d(s)).as_posix()] = p.read_text(encoding="utf-8") if p.suffix in (".md", ".json", ".tex", ".txt") else ""
        opened = s.tree / "opened.txt"
        return {"files": out, "opened": opened.read_text().split() if opened.exists() else []}


NAMES = {"english": ("not-started", "one-behind", "one-in", "all-in", "parts", "finished"), "persian": ("farsi",)}
HOW = {"": {}, ", another device": {"device": True}, ", no shell": {"sh": False}, ", no TeX": {"tex": False}}


def book(path, how, more):
    @scene("making/" + path.split("/")[1] + how, shelf="making")
    def go(s):
        computer(s, **more)
        s.note("dir", str(s.tree / "root/books" / path))
        s.note("part2", (s.tree / "part2.txt").read_text(encoding="utf-8"))
        s.note("path", "/books/%s/reader/" % path)
        s.opens("/books/%s/reader/" % path)
    also(go, path)


for _folder, _slugs in NAMES.items():
    for _slug in _slugs:
        for _how, _more in HOW.items():
            book(_folder + "/" + _slug, _how, _more)


# ---------------------------------------------------------------- the page that makes the folder, and the library
def three_pages():
    """A PDF of three pages, a paragraph on each, in base 64."""
    import base64
    import pymupdf
    doc = pymupdf.open()
    for n in ("first", "second", "third"):
        doc.new_page().insert_text((72, 80), "The %s page is here." % n, fontsize=11)
    return base64.b64encode(doc.tobytes()).decode()


def add(how, more, shelf_=None, path="english/the-clock"):
    @scene("making/add" + how, shelf=shelf_)
    def go(s):
        computer(s, **more)
        s.note("books", str(s.tree / "root/books"))
        s.note("lib", __import__("making").LIB)
        if shelf_:
            s.note("pdf", three_pages())
        s.opens("/books/add/")
    also(go, path)

    @go.later("look at the Persian folder")
    def _(s):
        d = s.tree / "root/books/persian/farsi-shekar-ast"
        return {n: (d / n).read_text(encoding="utf-8") for n in ("AGENTS.md", "book.json", "making.json")}


add("", {})
add(", another device", {"device": True})
add(", with books on the shelf", {}, "making", "english/finished")


@scene("making/the library", shelf="making")
def library(s):
    computer(s)
    import making
    making._library_again()
    s.opens("/books/")


@library.later("the agent's next step")
def _(s):
    return step(s.tree / "root/books/english/not-started")


@library.later("the making is over")
def _(s):
    import making
    making._end_making(str(s.tree / "root/books/english/one-in"))
