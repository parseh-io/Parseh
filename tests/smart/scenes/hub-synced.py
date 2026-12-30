# SPDX-License-Identifier: GPL-3.0-or-later
"""A device whose books, video and decks are on a paired computer too (partner.py), and that computer's own doors, where they are deleted."""
from scene import LOADED, scene


def on(s):
    """The books, the video and the decks that are in a tree."""
    find = lambda top, name: sorted(p.parent.relative_to(s.tree / top).as_posix() for p in (s.tree / top).glob("*/*/" + name))
    return {"books": find("root/books", "book.json"), "videos": find("root/youtube/videos", "video.json"), "decks": find("exercises", "deck.json")}


@scene("synced/device", shelf="device")
def device(s):
    s.door(app=True)
    LOADED["reader-shelf"].built_here()                 # (there as here: the Books page is written in this program)
    desk = s.partner("Desk")
    desk.do(lambda _s: LOADED["reader-shelf"].built_here())
    s.sync()
    here, there = on(s), desk.do(on)
    s.note("there", there == here)
    s.note("on", {k: v for k, v in here.items()})
    s.opens("/m/books/")

    def deleted(kind, k):
        what = here[kind][k]
        r = {"books": lambda: desk.post("/books/%s/__delete" % what), "videos": lambda: desk.post("/youtube/api/delete", {"video": what.split("/")[1]}),
             "decks": lambda: desk.ask("DELETE", "/exercises/api/decks/" + what)}[kind]()
        s.sync()
        return [r.status, what in on(s)[kind]]
    for kind, n in (("books", 2), ("videos", 1), ("decks", 2)):
        for k in range(n):
            device.later("the computer deletes: %s %d" % (kind, k))(lambda _s, kind=kind, k=k: deleted(kind, k))
