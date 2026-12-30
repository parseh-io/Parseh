# SPDX-License-Identifier: GPL-3.0-or-later
"""A computer whose books, video, documents, decks and a set of words are on another computer too, and that one's own doors, where they are
deleted (page/sync-shelves.mjs)."""
from urllib.parse import quote

from scene import LOADED, scene

SET = "/words/api/%s?code=it&gloss=en"


def on(s):
    return {**LOADED["hub-synced"].on(s), "docs": sorted(d["id"] for d in s.doors.get("/studio/api/docs").json["docs"])}


def paired(s, app=False):
    if app:
        LOADED["app"].phone(s)
    else:
        s.door()
    LOADED["reader-shelf"].built_here()                 # (there as here: the Books page is written in this program)
    s.desk = s.partner("Desk")
    s.desk.do(lambda _s: LOADED["reader-shelf"].built_here())
    s.sync()
    here = on(s)
    s.note("same", s.desk.do(on) == here)
    s.note("on", here)
    s.opens("/studio/" if app else "/books/")


@scene("shelves/two computers", shelf="device")
def two(s):
    paired(s)


@scene("shelves/a device and its computer", shelf="device")
def device(s):
    paired(s, app=True)


@two.later("a document made there")
@device.later("a document made there")
def made(s):
    """-> its number, once a sync has brought it"""
    r = s.desk.post("/studio/api/docs", {"markdown": "---\ntitle: Written over there\nlang: en\n---\n\nHello.\n"}).json
    s.sync()
    return r["meta"]["id"]


def one(kind, k):
    @two.later("deleted there: %s %d" % (kind, k))
    @device.later("deleted there: %s %d" % (kind, k))
    def gone(s):
        what = s.notes["on"][kind][k]
        r = {"books": lambda: s.desk.post("/books/%s/__delete" % what), "videos": lambda: s.desk.post("/youtube/api/delete", {"video": what.split("/")[1]}),
             "docs": lambda: s.desk.ask("DELETE", "/studio/api/docs/" + quote(what)),
             "decks": lambda: s.desk.ask("DELETE", "/exercises/api/decks/" + quote(what))}[kind]()
        s.sync()
        return [r.status, what in on(s)[kind]]


for kind, n in (("books", 2), ("videos", 1), ("docs", 1), ("decks", 1)):
    for k in range(n):
        one(kind, k)


@two.later("which are where")
def where(s):
    return {"here": on(s)["books"], "there": s.desk.do(on)["books"]}


@two.later("a set of words made there, then deleted")
def words(s):
    """-> [is it here once made, is it here once deleted, what the door here says to who deletes it again]"""
    has = lambda sid: any(x["id"] == sid for x in s.doors.get(SET % "sets").json["sets"])
    ask = lambda c, what, **b: c.post("/words/api/" + what, {"code": "it", "gloss": "en", **b})
    sid = ask(s.desk, "set-make", name="Kitchen things").json["id"]
    s.sync()
    came = has(sid)
    ask(s.desk, "set-delete", id=sid)
    s.sync()
    return [came, has(sid), ask(s.doors, "set-delete", id=sid).json]
