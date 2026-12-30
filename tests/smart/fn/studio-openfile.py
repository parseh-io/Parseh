# SPDX-License-Identifier: GPL-3.0-or-later
"""THE DOORS OF A FILE FROM THE COMPUTER, OPEN IN THE STUDIO (markdown/app/server.py, "a file from anywhere on the computer"):
what is listed and opened, what is refused and in which words, what a file's address offers and what it does not, and who may
ask.  The pages as a person uses them: page/studio-openfile.mjs; what is read and written, byte for byte: tests/test_openfile.py;
a browser that resets a kept connection: tests/test_openfile_server.py, which has a real socket."""
import re
import zipfile
from types import SimpleNamespace

import scene as S
from fn import test

S_OPEN = S.LOADED["studio-openfile"]
LESSON = S_OPEN.LESSON


def studio(t, alone=False):
    """The studio inside Parseh -- or on its own, answered by its own server's handler at / -- and the person's folder."""
    d = S_OPEN.here(SimpleNamespace(tree=t.tmp, door=t.door))
    server = d.serve.studio
    if alone:
        d.serve = SimpleNamespace(Handler=server.Handler)
    server.set_base("" if alone else "/studio")
    d.studio, d.server, d.mine = "" if alone else "/studio", server, S_OPEN.put(t.tmp / "mine", {"lesson.md": LESSON, "photo.png": S_OPEN.PNG})
    return d


def opened(d, name="lesson.md"):
    r = d.post(d.studio + "/api/file/open", {"path": str(d.mine / name)})
    at = re.match(r"^(%s/open/[0-9a-f]{12})/doc/([a-z0-9\-]+)$" % d.studio, r.json["url"])
    return at.group(1), at.group(2), r.json


def write(d, at, doc, markdown):
    return d.put("%s/api/docs/%s" % (at, doc), {"markdown": markdown}).status


@test("what is listed, and what is opened")
def _(t):
    d = studio(t)
    (d.mine / "folder").mkdir()
    r = d.post("/studio/api/file/list", {"path": str(d.mine)}).json
    t.eq([[e["name"] for e in r["entries"]], bool(r["places"])], [["folder", "lesson.md"], True], "a folder's folders and documents are listed, with places to start from")
    at, doc, first = opened(d)
    t.eq([first[k] for k in ("kind", "dirty", "name", "again", "edit")], ["md", False, "lesson.md", False, "%s/doc/%s/edit" % (at, doc)], "a file opens as it is, with its two pages")
    t.eq([opened(d)[:2], opened(d)[2]["again"]], [(at, doc), True], "the same file opened again is the same one, not a second copy")
    t.eq([s["sid"] for s in d.post("/studio/api/file/sessions").json["sessions"]], [at.rsplit("/", 1)[1]], "and is listed once among the files open now")


@test("what cannot be opened says why")
def _(t):
    d = studio(t)
    S_OPEN.put(d.mine, {"two.zip": S_OPEN.TWO})

    def said(name, **more):
        r = d.post("/studio/api/file/open", {"path": name, **more})
        return [r.status, r.json["ok"], r.json["code"]]
    t.eq([said(str(d.mine / "missing.md")), said("relative.md"), said(str(d.mine / "photo.png"))],
         [[400, False, "gone"], [400, False, "path"], [400, False, "kind"]], "a file that is not there, half a path and a picture are each refused for what they are")
    r = d.post("/studio/api/file/open", {"path": str(d.mine / "two.zip")})
    t.eq([c["path"] for c in r.json["choose"]], ["first.md", "second.md"], "a zip of two documents asks which")
    t.eq(d.post("/studio/api/file/open", {"path": str(d.mine / "two.zip"), "entry": "second.md"}).json["entry"], "second.md", "and opens the one chosen")
    t.eq(said(str(d.mine / "two.zip"), entry="first.md"), [409, False, "busy"], "its other document waits until that one is closed")
    at, _doc, _said = opened(d)
    t.eq([d.post(at + "/api/file/save", {"target": p}).json["code"] for p in ("relative.md", str(t.tmp / "library" / "x.md"))], ["path", "protected"],
         "a file is not saved under half a path, nor into Parseh's own library")


@test("a file's address is the studio's, on that file alone")
def _(t):
    for where, alone in (("inside Parseh", False), ("the studio on its own", True)):
        d = studio(t, alone)
        at, doc, _said = opened(d)
        read, edit, shelf = d.get("%s/doc/%s" % (at, doc)), d.get("%s/doc/%s/edit" % (at, doc)), d.get(d.studio + "/")
        t.eq([read.status, edit.status, re.findall(r'data-open-(?:sid|kind)="([^"]*)"', read.text), re.findall(r'href="([^"]*)">← Library', read.text), "{{" in read.text + edit.text + shelf.text],
             [200, 200, [at.rsplit("/", 1)[1], "md"], [d.studio + "/"], False], where + ": its pages know which file they are about, and lead back to the studio's library")
        t.eq([(d.studio + "/static/openfile.js") in x.text for x in (read, edit, shelf)], [True] * 3, where + ": each page has the script that opens and saves files")
        root = d.get(at + "/")
        t.eq([root.status, root.headers["location"]], [302, "%s/doc/%s" % (at, doc)], where + ": the root of its address is the document")
        t.eq([[x["id"] for x in d.get(p + "/api/docs").json["docs"]] for p in (at, d.studio)] + [d.get("%s/api/docs/%s" % (d.studio, doc)).status, doc in shelf.text, d.server.current_session()],
             [[doc], [], 404, False, None], where + ": the library does not hold the file, and what is asked after it is the library's again")
        d.post(at + "/api/file/close", {"discard": True})


@test("what belongs to the library is not done from a file")
def _(t):
    d = studio(t)
    at, doc, _said = opened(d)
    asked = [("POST", "/api/docs"), ("POST", "/api/docs/zip"), ("POST", "/api/library/zip"), ("POST", "/api/docs/%s/duplicate" % doc), ("DELETE", "/api/docs/%s" % doc),
             ("GET", "/api/export"), ("POST", "/api/download"), ("GET", "/new")]
    t.eq([[m, p, r.status, "studio's library" in r.json["error"]] for m, p in asked for r in [d.ask(m, at + p, {} if m == "POST" else None)]],
         [[m, p, 404, True] for m, p in asked], "a new document, an upload, a copy, a deletion, a backup and a download are the library's, and the answer says so")
    t.eq(d.get("%s/doc/%s" % (at, doc)).status, 200, "and the document is still there")
    r = d.post("/studio/open/0123456789ab/api/file/state")
    t.eq([d.get("/studio/open/0123456789ab/doc/x").status, r.status, "not open any more" in r.json["error"], d.post("/studio/api/file/state").status], [404, 404, True, 404],
         "a file that is not open is not found")
    stopped, was = [], d.server.SERVER["instance"]
    d.server.SERVER["instance"] = SimpleNamespace(shutdown=lambda: stopped.append(True))
    r = d.post(at + "/api/shutdown")
    t.clock.move(1)
    t.clock.rest()
    d.server.SERVER["instance"] = was
    t.eq([r.status, stopped], [200, [True]], "Stop server works from a file's page as from any other")


@test("a picture put into a Markdown file from the computer")
def _(t):
    d = studio(t)
    at, doc, _said = opened(d)
    r = d.post("%s/api/docs/%s/images?name=cat.png" % (at, doc), S_OPEN.PNG)
    t.eq([r.status, r.json["url"], d.get(r.json["url"]).body == S_OPEN.PNG], [201, "%s/media/%s/images/cat.png" % (at, doc), True], "the studio takes it, and serves it at the file's own address")
    write(d, at, doc, LESSON + "\nimages/cat.png\n")
    r = d.post(at + "/api/file/save").json
    t.eq([r["ok"], r["need"], r["reasons"], r["suggest"]], [False, "format", [{"what": "media", "names": ["images/cat.png"]}], str(d.mine / "lesson.zip")],
         "saving asks: the picture is named, and a zip beside the file offered")
    r = d.post(at + "/api/file/save", {"target": r["suggest"]}).json
    with zipfile.ZipFile(d.mine / "lesson.zip") as z:
        t.eq([r["ok"], r["state"]["kind"], sorted(z.namelist()), z.read("images/cat.png") == S_OPEN.PNG], [True, "zip", ["images/cat.png", "lesson.md"], True], "the zip holds the text and the picture")
    t.eq((d.mine / "lesson.md").read_text(encoding="utf-8"), LESSON, "and the Markdown file is as it was")


@test("what a stopped Parseh left unsaved")
def _(t):
    import openfile
    d = studio(t)
    S_OPEN.put(d.mine, {"clean.md": LESSON})
    at, doc, _said = opened(d)
    write(d, at, doc, LESSON + "\nunsaved\n")
    opened(d, "clean.md")
    openfile._SESSIONS.clear()
    t.eq(openfile.sweep()["kept"], [at.rsplit("/", 1)[1]], "only the copy with unsaved work is kept")
    t.eq([[s["name"], s["dirty"], s["recovered"]] for s in d.post("/studio/api/file/sessions").json["sessions"]], [["lesson.md", True, True]], "it is offered back")
    t.has(d.get("%s/doc/%s/edit" % (at, doc)).text, "unsaved", "with the unsaved text in the editor")
    r = d.post(at + "/api/file/save").json
    t.eq([r["ok"], r["state"]["recovered"], (d.mine / "lesson.md").read_text(encoding="utf-8")], [True, False, LESSON + "\nunsaved\n"], "once saved it is a file like any other")


@test("the exercises of a file from the computer")
def _(t):
    import deckroutes
    d = studio(t)
    at, doc, _said = opened(d)
    t.eq([str(deckroutes.notes_library(at)), deckroutes.notes_library("/studio/open/0123456789ab")], [str(t.tmp / "open" / at.rsplit("/", 1)[1] / "library"), None], "a deck can take them from the copy, while the file is open")
    t.has(d.get("%s/doc/%s" % (at, doc)).text, 'data-notes-source="%s"' % at, "and the page says where from")


@test("who may open the computer's files")
def _(t):
    d = studio(t)
    at, doc, _said = opened(d)
    real = d.server.network
    here = d.post("/studio/api/file/list", {"path": str(d.mine)}).json
    said, page = [], []
    for place in (real.LAN, real.VPN):
        d.server.network = SimpleNamespace(where=lambda ip, place=place: place, SELF=real.SELF)
        said += [d.post(p, {"path": str(d.mine)}).json for p in ("/studio/api/file/list", "/studio/api/file/places", "/studio/api/file/sessions", at + "/api/file/state")]
        page.append(d.get("/studio/").text)
    d.server.network = real
    host = here["host"]
    t.eq([here["remote"], bool(host)], [False, True], "this computer is told that the files are its own")
    t.eq([[r["ok"], r["remote"], r["host"]] for r in said], [[True, True, host]] * 8, "a device let in, on the Wi-Fi or a VPN, is answered too, and told whose disk it sees")
    t.eq([['id="btn-open-file"' in p, 'src="/studio/static/openfile.js"' in p, 'href="/studio/static/openfile.css"' in p] for p in page], [[True] * 3] * 2, "and its library has the button, with what it needs")
    t.eq([d.post(p, {"path": str(d.mine / "lesson.md")}, headers={"Sec-Fetch-Site": "cross-site", "Origin": "https://example.org"}).status
          for p in ("/studio/api/file/open", "/studio/api/file/list", at + "/api/file/save", at + "/api/file/close")], [403] * 4, "a page of another site may not ask at all")
