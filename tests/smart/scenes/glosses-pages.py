# SPDX-License-Identifier: GPL-3.0-or-later
"""Parseh glossing a book and a video by itself: the Persian fixtures with their glosses taken out, a small dictionary
(scenes/dictionary-both.py), and in place of the engine tests/glossjob_harness.py's stand-in seam, a second a sentence,
with its stand-in chooser (a word's meaning is the word in brackets)."""
import os
import sys

import scene as scenes
from scene import scene, shelf

READER, FILM = "/books/persian/mini-fa/reader/", "/youtube/v/fA6bK2mQ8sT/"
BLANK = ("kana", "tr", "voc", "en")


@shelf("glosses-pages")
def tree(tree):
    import annwrite
    import glossjob_harness
    import mobile_harness
    import texwrite
    from pathlib import Path
    made = glossjob_harness.build(tree)
    scenes.LOADED["dictionary-both"].dictionaries(tree)
    ch = os.path.join(made["book_dir"], "ch1.tex")
    for k, r in enumerate(texwrite.read_chunks(ch)):
        if r["macro"] != "chp":
            texwrite.edit_chunk(ch, k, {f: "" for f in BLANK if f in r["fields"]})
    d, left = made["video_dir"], 4
    for i, g in enumerate(annwrite.read(d)["segments"]):
        if left and g.get("chunks"):
            left -= 1
            for j, _c in enumerate(g["chunks"]):
                annwrite.edit_chunk(d, i, j, dict.fromkeys(BLANK, ""))
    mobile_harness.built_reader(Path(made["book_dir"]))


def rebuild(book, *_a, **_k):
    """The reader written again by lib/tex2html.py in this process, its way to lib/ as the hub serves it."""
    import tex2html
    argv, sys.argv = sys.argv, ["tex2html.py", "--book", str(book)]
    try:
        tex2html.main()
    except SystemExit as e:
        if e.code:
            return {"ok": False, "error": str(e)}
    finally:
        sys.argv = argv
    out = os.path.join(str(book), "reader")
    climb = os.path.relpath(tex2html.ROOT, out).replace(os.sep, "/") + "/"
    for n in os.listdir(out):
        if n.endswith(".html"):
            p = os.path.join(out, n)
            with open(p, encoding="utf-8") as fh:
                text = fh.read()
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(text.replace(climb, "/"))
    return {"ok": True, "error": ""}


def hub_rebuild():
    """A reader written again after its chapter changed is written in this process."""
    import glossjob
    import serve
    glossjob.REBUILD = rebuild
    serve.Handler._rebuild_reader = lambda _self, book, *_a, **_k: rebuild(book)


def ready(s, app=False):
    s.door(app=app)
    import getstt
    import glossjob_harness
    getstt._run_probe = lambda timeout=30: {"ct2": None, "cublas": {"loads": False}, "smi": None}      # the look at the graphics card
    scenes.LOADED["app"].here(s.tree)                                                                  # the shelf's page is written in this process
    import books
    import draft
    import newbook
    root = s.tree / "root"
    books.BOOKS_DIR = draft.BOOKS_DIR = str(root / "books")
    newbook.ROOT = str(root)
    newbook.all_books = lambda: books.all_books(books.BOOKS_DIR)
    glossjob_harness.fake_seam(1)
    hub_rebuild()
    s.note("reader", READER)
    s.note("film", FILM)


@scene("glosses-pages", shelf="glosses-pages")
def here(s):
    ready(s)


@scene("glosses-pages/a device's stretch shut", shelf="glosses-pages")
def shut(s):
    ready(s)
    import glossjob
    glossjob.DEVICE_BROWSER_STRETCH = False


@scene("glosses-pages/the chooser has nothing", shelf="glosses-pages")
def nothing(s):
    ready(s)
    import glossing
    glossing.choose_at = lambda *_a, **_k: None


def partners(rows):
    """The paired computers, as they are said to be; the queue of what is sent to them is Parseh's own."""
    import syncjobs as J
    pcs = [dict({"id": "aaaa%d" % i, "reachable": True, "accepts": True}, **r) for i, r in enumerate(rows)]
    J.switches = lambda: {"send": True, "accept": False}
    J._partners = lambda: [dict(p) for p in pcs]
    J.who_can = lambda kind, args: [dict(p) for p in pcs]
    J.capabilities = lambda pid=None: {"accepts": True, "reader": True}
    J._CAPS = {p["id"]: {"at": 9e12, "caps": {"accepts": True, "reader": True}} for p in pcs}


STUDY = {"name": "Study computer", "levels": ["dictionary"]}
for name, rows in (("can", [dict(STUDY, can=True)]), ("cannot", [dict(STUDY, can=False, levels=[])]), ("none", [])):
    @scene("glosses-pages/the app, " + name, shelf="glosses-pages")
    def app(s, rows=rows):
        if not rows:                                    # one word in the list: of an empty one "no button" says nothing
            import texwrite
            ch = str(s.tree / "root" / "books" / "persian" / "mini-fa" / "ch1.tex")
            s.door(app=True)
            k = next(k for k, r in enumerate(texwrite.read_chunks(ch)) if r["macro"] != "chp" and "voc" in r["fields"])
            texwrite.edit_chunk(ch, k, {"voc": "\\dw{کتاب}{} book"})
            rebuild(s.tree / "root" / "books" / "persian" / "mini-fa")
        ready(s, app=True)
        partners(rows)
