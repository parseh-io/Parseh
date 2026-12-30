# SPDX-License-Identifier: GPL-3.0-or-later
"""Notes between the lines.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import glob
import io
import os
import shutil
import sys
import sys
import tempfile
import zipfile

import whole as W
from fn import test
from whole import bad, check, FIX, fixture_books, ROOT, skip, STUDIO, YT_LIB


def test_notes():
    """The notes that sit in the seams of a book or a video.

    A note is a studio document kept with the content instead of with the
    studio's library, and almost none of it is new code -- so almost all of
    this is about the two things that ARE: that the store can be pointed at
    another library and put back, and that a note says where it sits in its
    own front matter.  The rest is the studio's, and the studio's tests are
    what cover it.

    The line that matters most here is the last one: no prompt names this
    feature.  A note is somebody's own reading of their own book, and a model
    has nothing to put in one; a prompt that started asking for notes would
    fill the seams with the very thing the seams exist to escape.
    """
    sys.path.insert(0, os.path.join(STUDIO, "app"))
    sys.path.insert(0, os.path.join(STUDIO, "exlex"))
    import notes
    import store
    import bundle
    import languages

    # --- the anchor: three words, and what is refused
    for side, kind, at in (("after", "sub", "۱.۲-6f8f21d7175b"),
                           ("before", "cap", "126")):
        text = notes.format_anchor(side, kind, at)
        got = notes.parse_anchor(text)
        check(got == {"side": side, "kind": kind, "at": at},
              "an anchor is written and read back the same (%s)" % text, repr(got))
    for bad in (("sideways", "sub", "x"), ("after", "chapter", "x"),
                ("after", "sub", "two words")):
        try:
            notes.format_anchor(*bad)
            bad_("an anchor %r is refused" % (bad,), "it was accepted")
        except ValueError:
            check(True, "an anchor %r is refused" % (bad,))
    check(notes.parse_anchor("somewhere else") is None,
          "an anchor nobody can read is None and not an error")

    # --- WHAT A NOTE SAYS BEFORE IT IS OPENED.  Both readers show a card on
    # hover, and what is on it is `excerpt`: the note as the page would
    # print it, without the front matter it hides, the anchor line that
    # says where it sits, the markup, and the footnotes -- the inline one
    # whose `^[` and `]` fall on two lines included, which a line-by-line
    # reading let through whole.
    md = ("---\ntitle: The ezafe\nlang: en\ntarget: fa\nanchor: after sub 1.1-abc\n---\n\n"
          "anchor: before sub 1.2-def\n\n"
          "The **ezâfe** is *unwritten* here ^[an inline footnote\nthat must go] and "
          "the `speaker` drops it[^1].\nSee [the grammar](https://example.org) and "
          "[کتاب]{tl}.\n\n[^1]: a footnote definition\n    with a continuation line\n\n"
          "- one item\n- two items\n")
    ex = notes.excerpt(md)
    check(ex == "The ezâfe is unwritten here and the speaker drops it. See the grammar "
                "and کتاب.\n• one item\n• two items",
          "a note's excerpt is its text as the page prints it, a line per block",
          repr(ex))
    leaked = [x for x in ("title:", "anchor", "1.1-abc", "**", "^[", "[^", "](", "]{",
                          "`", "footnote", "continuation") if x in ex]
    check(not leaked, "and nothing of its front matter, its anchor, its markup or "
                      "its footnotes", repr(leaked))
    words = " ".join("word%d" % i for i in range(200))
    ex = notes.excerpt("---\ntitle: t\ntarget: fa\n---\n\n" + words)
    check(len(ex) <= 280 and ex.endswith("…") and words.startswith(ex[:-1])
          and words[len(ex) - 1] == " ",
          "a long note is cut to 280 characters between two words, with an "
          "ellipsis", "%d: %r" % (len(ex), ex[-30:]))
    check(notes.excerpt("---\ntitle: t\n---\n") == "",
          "and a note that says nothing yet has nothing to preview")

    # --- a note beside a book, and the studio's own library left alone
    was_lib = store.lib()
    with tempfile.TemporaryDirectory() as td:
        content = os.path.join(td, "a-book")
        os.makedirs(content)
        with notes.library(content):
            check(store.lib() == notes.dir_for(content),
                  "inside the block the store is pointed at the content's notes")
            m = notes.create(content, "after", "sub", "۱.۱-abc123", "fa")
            n2 = notes.create(content, "before", "cap", "6", "fa")
            got = {n["id"]: n["anchor"] for n in notes.index(content)}
            check(got.get(m["id"]) == {"side": "after", "kind": "sub",
                                       "at": "۱.۱-abc123"},
                  "a note carries the anchor it was made at", repr(got))
            # the preview rides on the same list the marks are drawn from,
            # so a hover asks the server nothing of its own
            said = {n["id"]: n.get("excerpt") for n in notes.index(content)}
            check(said.get(m["id"]) == notes.excerpt(notes.starter(
                      "after", "sub", "۱.۱-abc123", "fa")) and said.get(m["id"]),
                  "and its excerpt, in the list the marks are drawn from",
                  repr(said.get(m["id"])))
            # the file is the truth: moving a note is editing one line of it
            _meta, md = store.get(n2["id"])
            store.save_markdown(n2["id"], md.replace("before cap 6", "after cap 240"))
            moved = {n["id"]: n["anchor"] for n in notes.index(content)}[n2["id"]]
            check(moved == {"side": "after", "kind": "cap", "at": "240"},
                  "a note moved by hand moves", repr(moved))
            store.save_markdown(n2["id"], md.replace("anchor: before cap 6",
                                                     "anchor: nowhere at all"))
            adrift = {n["id"]: n["anchor"] for n in notes.index(content)}[n2["id"]]
            check(adrift is None,
                  "a note whose anchor will not read is adrift, not dropped")
            where = os.path.relpath(str(store.doc_dir(m["id"])), content)
            check(where.split(os.sep)[0] == notes.DIR,
                  "a note lives under the content's own %s/" % notes.DIR, where)
        check(store.lib() == was_lib,
              "outside the block the studio's own library is back")

    # --- and they travel, in every shape of every bundle
    for b in fixture_books():
        with tempfile.TemporaryDirectory() as td:
            d = os.path.join(td, b.slug)
            shutil.copytree(b.dir, d, ignore=shutil.ignore_patterns(
                "reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
            with notes.library(d):
                notes.create(d, "after", "sub", "1.1-x", b.lang.code)
            for mode in bundle.MODES:
                data, _name = bundle.pack_book(d, mode)
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    got = [n for n in z.namelist() if "/%s/" % notes.DIR in n]
                check(len(got) == 2,
                      "%s: a `%s` bundle carries the note beside the book"
                      % (b.slug, mode), repr(got))
            with tempfile.TemporaryDirectory() as into:
                r = bundle.install(data, root=into)
                back = [f for f in r["files"] if notes.DIR + "/" in f]
                check(len(back) == 2, "%s: and puts it back" % b.slug, repr(back))
        break                       # one edition proves the shape for all
    for fx in sorted(glob.glob(os.path.join(FIX, "videos", "*", "*", "video.json")))[:1]:
        src = os.path.dirname(fx)
        with tempfile.TemporaryDirectory() as td:
            d = os.path.join(td, os.path.basename(src))
            shutil.copytree(src, d)
            with notes.library(d):
                notes.create(d, "before", "cap", "6", "fa")
            data, _name = bundle.pack_video(d)
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                got = [n for n in z.namelist() if "/%s/" % notes.DIR in n]
            check(len(got) == 2, "a video's bundle carries its notes", repr(got))

    # --- the seams a page draws them into
    import tex2html
    for b in fixture_books()[:1]:
        W.run([sys.executable, os.path.join(W.LIB, "tex2html.py"), "--book", b.dir], cwd=b.dir)
        html = os.path.join(b.dir, "reader", "index.html")
        if not os.path.isfile(html):
            skip("no built reader for %s: the seams are not counted" % b.slug)
            continue
        page = open(html, encoding="utf-8").read()
        subs_n = page.count('class="sub')
        gaps = page.count('class="gap')
        check(gaps == subs_n + 1,
              "%s: one seam before every subparagraph and one after the last "
              "(%d for %d)" % (b.slug, gaps, subs_n))
        check('data-at=' in page and 'data-after=' in page,
              "%s: a seam names the line above it and the line below it, so "
              "`after X` and `before Y` are two spellings of one place" % b.slug)
    check("'../notes'" in tex2html.JS, "the reader asks its book for its notes")
    player = open(os.path.join(YT_LIB, "player.js"), encoding="utf-8").read()
    check("CFG.notes" in player, "the player asks its video for its notes")
    check("class = 'gap'" in player or "className = 'gap'" in player,
          "the player draws a seam between two captions")

    # --- a note is never built, and never asked for by a machine
    server = open(os.path.join(STUDIO, "app", "server.py"), encoding="utf-8").read()
    for fn in ("def serve_pdf", "def api_build"):
        i = server.index(fn)
        check("html_only()" in server[i:i + 400],
              "%s refuses on a notes mount" % fn.split()[1])
    prompts = [os.path.join(ROOT, "youtube", "docs", "chat-prompt.md"),
               os.path.join(ROOT, "youtube", "docs", "conventions.md"),
               os.path.join(ROOT, "docs", "new-book-prompt.md"),
               os.path.join(STUDIO, "exlex", "PROMPT.md")]
    leaked = []
    for f in prompts:
        if not os.path.isfile(f):
            continue
        text = open(f, encoding="utf-8").read().lower()
        for word in ("anchor:", "markdown/ directory", "a note in the seam",
                     "notes/api", "write a note here"):
            if word in text:
                leaked.append("%s: %r" % (os.path.basename(f), word))
    check(not leaked, "no prompt tells a model to write a note", "; ".join(leaked))


def bad_(what, detail=""):
    bad(what, detail)


@test("notes between the lines")
def _(t):
    W.use(t)
    test_notes()
