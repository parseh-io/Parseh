# SPDX-License-Identifier: GPL-3.0-or-later
"""WHICH PAGES OF THE STUDIO HAVE THE ⚙, AND WITH WHAT FILES: a page kept on a device has all it is made of, the studio on its
own hands the panel its files and no other of Parseh's, and the pages with no ⚙ ask for none.  The ⚙ itself: page/settings-studio.mjs."""
import re
from types import SimpleNamespace

from fn import test

KIT = ("/lib/pagesettings.js", "/lib/pagesettings.css", "/lib/prefs.js")


@test("the files of the ⚙")
def _(t):
    d = t.door()
    import offline
    t.eq([f for f in ("/static/gear.js",) if f not in offline.STUDIO_FILES] + [f for f in KIT if f not in offline.SHARED], [], "a page kept on a device keeps them")
    t.has([e["url"] for e in offline.studio_files("/studio")], "/studio/static/gear.js", "counted among the studio's own")
    t.eq([d.get(f).status for f in KIT], [200] * 3, "Parseh gives them")
    server = d.serve.studio
    d.serve = SimpleNamespace(Handler=server.Handler)
    server.set_base("")
    t.eq([d.get(f).status for f in KIT[:2] + ("/lib/pagesettings.py", "/lib/store.py", "/lib/../serve.py")], [200, 200, 404, 404, 404], "the studio on its own gives the panel's, and no other of lib/")


@test("the pages that have a ⚙, and those that have none")
def _(t):
    d = t.door()
    doc = d.post("/studio/api/docs", {"markdown": "---\ntitle: A lesson\nlang: en\ntarget: fa\n---\n\nHello.\n"}).json["meta"]["id"]
    deck = d.post("/exercises/api/decks", {"name": "Words", "lang": "fa"}).json["deck"]["path"]
    item = d.post("/exercises/api/decks/%s/items" % deck, {"markdown": ":::exercise true-false\n- a => true\n:::"}).json["item"]["id"]
    asks = lambda html: [w for w in ("pagesettings", "gear.js", "prefs.js", "data-parseh-gear") if w in html]  # noqa: E731
    has = ["/studio/doc/" + doc, "/studio/doc/%s/edit" % doc] + ["/exercises/deck/%s/%s" % (deck, p) for p in ("", "study", "cram")]
    for path in has:
        page = d.get(path).body.decode("utf-8")
        tags = re.findall(r'<script src="([^"]+)"([^>]*)>', page)
        order = [u.split("?")[0].rsplit("/", 1)[-1] for u, more in tags if "defer" not in more]
        t.ok("pagesettings.js" in order and order.index("pagesettings.js") < order.index("prefs.js") < order.index("gear.js") and "/lib/pagesettings.js" in page[:page.index("</head>")],
             path + ": its panel comes first, and its rows when the page is whole", order)
    for path, status in (("/studio/", 200), ("/exercises/", 200), ("/studio/prompt", 200), ("/studio/doc/no-such-document", 404)):
        r = d.get(path)
        t.eq([r.status, asks(r.body.decode("utf-8"))], [status, []], path + " asks for none of it")
    for what, r in (("a document", d.get("/studio/download/%s/html" % doc)), ("a deck", d.post("/exercises/api/decks/%s/export-html" % deck, {"ids": [item]}))):
        page = r.body.decode("utf-8")
        t.eq([r.status, [w for w in ("ParsehGear", "studioTypo", "bindStudioLook", "setBarsOff", "data-parseh-gear") if w in page], re.findall(r"<script[^>]* src=", page)], [200, [], []],
             what + " made into a page for a website carries none of it, and asks for no script")
