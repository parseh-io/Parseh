# SPDX-License-Identifier: GPL-3.0-or-later
"""What another app shares into Parseh on a device: Android writes the file into the app's folder and pokes the server, which says
what became of it (lib/later.py take_inbox); what is drawn of it is page/app-later.mjs."""
from fn import test
from scene import LOADED

A, L = LOADED["app"], LOADED["app_later"]


def device(t):
    d = A.door(t, app=True)
    import appmode
    box = t.tmp / "inbox"
    box.mkdir(exist_ok=True)
    appmode._STATE["inbox"] = str(box)
    return d, box


def share(box, name, text):
    (box / (name + ".parseh-later.json")).write_text(text, encoding="utf-8")


@test("a file shared into the app")
def _(t):
    d, box = device(t)
    share(box, "first", L.files()["sample"])
    d.get("/later/")                                    # the page may be first to look: the app is told all the same
    one = lambda name: next(r for r in d.post("/__later/inbox").json["files"] if r["name"] == name + ".parseh-later.json")     # noqa: E731
    r = one("first")
    t.eq([r["ok"], r["source"]["name"], r["added"]], [True, "Example Reader", 5], "it says how many came, and from whom")
    share(box, "again", L.files()["sample"])
    r = one("again")
    t.eq([r["ok"], r["added"], r["ignored"]], [True, 0, 5], "shared twice, nothing is twice there")
    t.eq({(e["kind"], e["by"]) for e in d.get("/__later?all=1").json["items"]}, {("outside", "Smart phone")}, "they are this device's")
    for name, text, why in (("bad", "{}", "not a Review later file"), ("newer", L.files()["refused-version-2"], "made for a newer Parseh (version 2); this one reads version 1")):
        share(box, name, text)
        t.eq(one(name)["error"], why, "%s: refused, and why" % name)
    (box / "half.parseh-later.json.part").write_text("{", encoding="utf-8")
    d.post("/__later/inbox")
    t.eq(sorted(p.name for p in box.iterdir() if p.is_file()), ["half.parseh-later.json.part"], "each is taken from the folder, and one still being written is not")
    t.eq({r["name"] for r in d.get("/__later/inbox").json["refused"]}, {"bad.parseh-later.json", "newer.parseh-later.json"}, "the refused ones are kept to be said")
    for name in ("../prefs.json", "", ".hidden", "bad.parseh-later.json.why.txt", 5):
        t.eq(d.post("/__later/inbox/dismiss", {"name": name}).status, 400, "%r is none of them" % (name,))
    d.post("/__later/inbox/dismiss", {"name": "bad.parseh-later.json"})
    t.eq([r["name"] for r in d.get("/__later/inbox").json["refused"]], ["newer.parseh-later.json"], "until one is dismissed")


@test("shared while Parseh was not running")
def _(t):
    d, box = device(t)
    share(box, "away", '{"format": "parseh-later", "version": 1, "source": {"id": "org.example.reader", "name": "Example Reader"}, "entries": [{"lang": "it", "text": "arrivederci"}]}')
    d.serve.later_inbox()                               # what the start of a Parseh does
    t.eq([[e["text"] for e in d.get("/__later?all=1").json["items"]], list(box.iterdir())], [["arrivederci"], []], "it is taken at the next start")


@test("a computer has no such folder")
def _(t):
    d = A.door(t)
    t.eq([d.post("/__later/inbox").status, d.get("/__later/inbox").status], [404, 404], "nothing is shared into it")
