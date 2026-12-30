# SPDX-License-Identifier: GPL-3.0-or-later
"""A book and a video deleted, and brought back.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import glob
import io
import json
import os
import re
import sys
import tempfile

import whole as W
from fn import test
from whole import check, FIX, fixture_books, LIB, skip, YT_LIB


def test_delete():
    """Taking a book or a video off the shelf.

    The studio has had this since it had a library: an x on the card, a
    question, and the document is gone.  A book and a video get the same
    gesture from the same place -- and one difference, which is the content's:
    a note is a page somebody can write again, and a reading edition is weeks
    of glossing with a recording beside it that may exist nowhere else.  So
    nothing is removed.  The directory is moved to `.trash` beside the others,
    which every walker here skips, so the thing is off the shelf the moment it
    lands and still on the disk afterwards.

    That last part is what most of this checks: the trash is invisible to
    everything that counts content, and the move does not collide with
    itself.
    """
    import books
    if YT_LIB not in sys.path:
        sys.path.insert(0, YT_LIB)
    import ytpages

    # --- the move, and its uniqueness rule
    for name, trash_fn, dirname in (("book", books.trash_book, ".trash"),
                                    ("video", ytpages.trash_video, ".trash")):
        with tempfile.TemporaryDirectory() as td:
            shelf = os.path.join(td, "shelf")
            os.makedirs(shelf)
            was = (books.BOOKS_DIR if name == "book" else ytpages.VIDEOS)
            if name == "book":
                books.BOOKS_DIR = shelf
            else:
                ytpages.VIDEOS = shelf
            try:
                seen = []
                for _ in range(2):
                    d = os.path.join(shelf, "thing")
                    os.makedirs(d)
                    io.open(os.path.join(d, "keep.txt"), "w").write("x")
                    seen.append(trash_fn(d))
                    check(not os.path.exists(d),
                          "%s: the directory is off the shelf" % name)
                check(len(set(seen)) == 2,
                      "%s: two deletions in one second do not collide (%s)"
                      % (name, ", ".join(os.path.basename(x) for x in seen)))
                check(all(os.path.isfile(os.path.join(x, "keep.txt")) for x in seen),
                      "%s: and nothing in it was lost" % name)
                check(all(os.path.basename(os.path.dirname(x)) == dirname
                          for x in seen),
                      "%s: it went to %s/" % (name, dirname))
            finally:
                if name == "book":
                    books.BOOKS_DIR = was
                else:
                    ytpages.VIDEOS = was

    # --- and the trash is not a shelf
    with tempfile.TemporaryDirectory() as td:
        for rel in ("persian/keeper", ".trash/gone-20260101-000000",
                    ".trash/persian/also-gone"):
            d = os.path.join(td, rel)
            os.makedirs(d)
            io.open(os.path.join(d, "book.json"), "w", encoding="utf-8").write(
                '{"slug": "x", "language": "fa"}')
        got = [os.path.relpath(x, td) for x in books.book_dirs(td)]
        check(got == [os.path.join("persian", "keeper")],
              "a book in the trash is not a book: the walker skips a dot "
              "directory at either level", repr(got))

    # --- the x is on both cards, and carries where to post and what to say
    import make_index
    fb = next(iter(fixture_books()), None)
    if fb is None:
        skip("no fixture edition: the book's card is not drawn")
    else:
        html = make_index.card(fb)
        check('class="card-del"' in html and '/__delete"' in html,
              "a book's card carries the x and the address to post to",
              html[:300])
        check('data-what="' in html,
              "and the name to put in the question it asks")

    vfx = sorted(glob.glob(os.path.join(FIX, "videos", "*", "*", "video.json")))
    if not vfx:
        skip("no fixture video: the video's card is not drawn")
    else:
        d = os.path.dirname(vfx[0])
        m = json.load(io.open(vfx[0], encoding="utf-8"))
        m["_dir"] = "%s/%s" % (os.path.basename(os.path.dirname(d)),
                               os.path.basename(d))
        m["_lang"] = m.get("language") or "fa"
        m["_segments"] = m["_glossable"] = m["_glossed"] = 1
        m["_blank"] = 0
        html = ytpages.video_card(m)
        check('class="card-del"' in html and "/api/delete" in html,
              "a video's card carries the x and the address to post to",
              html[:300])
        # read the attribute the way a browser will, rather than trusting
        # one spelling of the escape: the body is JSON inside an HTML
        # attribute, and what matters is what json.loads gets at the far end
        import html as htmlesc
        vid = m["_dir"].rsplit("/", 1)[-1]
        body = re.search(r"data-body='([^']*)'", html)
        got = json.loads(htmlesc.unescape(body.group(1))) if body else {}
        check(got == {"video": vid},
              "and names, in the body it posts, the video the route will "
              "look up", repr(got))

    # one gesture, drawn twice: the page script that answers it is shared, so
    # neither door can grow a delete the other has not got
    js = open(os.path.join(LIB, "parseh.js"), encoding="utf-8").read()
    check("function cardDelete" in js and "[data-del]" in js,
          "one handler in lib/parseh.js answers both cards")
    check("confirm(" in js and "not\\ndeleted" not in js,
          "and asks before it does anything")


@test("a book and a video deleted, and brought back")
def _(t):
    W.use(t)
    test_delete()
