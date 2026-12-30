# SPDX-License-Identifier: GPL-3.0-or-later
"""How things stand for the core pages' tests (page/core-*.mjs): the seeded shelf (scenes/device.py), on a computer."""
from functools import partial

from scene import scene

AT = {"hub": lambda m: "/", "shelf": lambda m: "/books/", "phone shelf": lambda m: "/m/books/", "studio": lambda m: "/studio/", "decks": lambda m: "/exercises/", "reader": lambda m: m["readers"]["en"]}


def working(name, path):
    """A page open while Parseh has long work to do, begun by another page."""
    @scene("core/working, " + name, shelf="device")
    def at(s):
        import activity
        activity.clear()
        s.door()
        made = s.made()
        s.opens(path(made))

    @at.later("a backup begins elsewhere")
    def begins(s):
        import activity
        s.tok = activity.begin("backup", "Packing the backup of every book", page="/books/", total=1000)
        activity.progress(s.tok, done=250, stage="sending")

    @at.later("it ends")
    def ends(s):
        import activity
        activity.end(s.tok, ok=True)


for _n, _p in AT.items():
    working(_n, _p)


@scene("core/a reader that is built", shelf="device")
def built(s):
    """Its build stood in for: three seconds that write nothing."""
    import activity
    import time
    activity.clear()
    s.door()
    import bookbuild
    bookbuild.start = partial(bookbuild.start, runner=lambda _cmd, say: (say("lualatex, pass 1"), time.sleep(3), 0)[-1])
    made = s.made()
    s.opens(made["readers"]["en"])


def starts(app):
    @scene("core/first page" + (", app" if app else ""), shelf="device")
    def at(s):
        d = s.door(app=app)
        import re
        import books
        shelf, counts = str(s.tree / "root/books"), d.serve.hub_counts
        books.all_books = partial(books.all_books, shelf)
        # a shelf of some size: the place kept for a number is two figures wide
        d.serve.hub_counts = lambda: {k: re.sub(r"\b\d+ (books?|videos?|channels?|documents?|decks?|due)\b", lambda m: "50 " + m[1].removesuffix("s") + "s" * (m[1] != "due"), v) if isinstance(v, str) else v for k, v in counts().items()}


starts(False)
starts(True)
