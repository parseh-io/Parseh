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
    # (the pair's page asks each computer whether it answers, from threads of its own, and this server, which has one, would never
    # be told that they did.  The question and its line: fn/words-routes.py)
    import wordspage
    wordspage.reach = lambda code, gloss: {"partners": []}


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


# ---- the pages that draw a list of their own: each thing is made, changed or taken away there, and comes with a sync
def there(name):
    def put(fn):
        def go(s):
            r = fn(s)
            s.sync()
            return r
        two.later(name)(go)
        device.later(name)(go)
        return fn
    return put


@there("a text kept there")
def text_kept(s):
    r = s.desk.post("/texts/api/new", {"text": "Il gatto dorme. Il cane abbaia.", "code": "it", "gloss": "en", "title": "Kept over there"}).json["text"]
    s.notes["text"] = {"folder": r["folder"], "id": r["id"]}
    return "/texts/%(folder)s/%(id)s/" % r


@there("a sentence glossed there")
def text_glossed(s):
    def gloss(_s):
        import texts
        texts.keep_sentence("it", "en", "Il gatto dorme.", {"chunks": [{"fa": "Il gatto", "en": "the cat"}, {"fa": "dorme.", "en": "sleeps"}], "by": "parseh"}, None)
    s.desk.do(gloss)


@there("the text deleted there")
def text_deleted(s):
    return s.desk.post("/texts/api/delete", s.notes["text"]).status


def of(kind, s):
    what = s.notes["on"][kind][0]
    return {"book": "/books/" + what} if kind == "books" else {"video": what.split("/")[1]}


for kind in ("books", "videos"):
    for do in ("add", "off"):
        @there("names of the %s: %s" % (kind, do))
        def name(s, kind=kind, do=do):
            return s.desk.post("/names/api/change", dict(of(kind, s), do=do, name="Zenobia")).json["ok"]


@there("a word added there")
def word_added(s):
    """As an answer of a study session there would have left it (that computer has no practice pack)."""
    s.desk.do(lambda s: LOADED["words"].put(s, "it-en", "zuppiera", LOADED["words"].learning("zuppiera", 1)))
    return s.desk.get("/words/api/list?code=it&gloss=en").json["total"]


@there("the word forgotten there")
def word_forgotten(s):
    key = s.desk.get("/words/api/list?code=it&gloss=en").json["rows"][0]["key"]
    return s.desk.post("/words/api/forget", {"code": "it", "gloss": "en", "key": key, "where": "everywhere"}).status


@there("a set made there")
def set_made(s):
    s.notes["set"] = s.desk.post("/words/api/set-make", {"code": "it", "gloss": "en", "name": "Kitchen things"}).json["id"]


@there("the set deleted there")
def set_deleted(s):
    return s.desk.post("/words/api/set-delete", {"code": "it", "gloss": "en", "id": s.notes["set"]}).status
