# SPDX-License-Identifier: GPL-3.0-or-later
"""A pictogram looked for by a word, as the server answers (lib/arasaacsearch.py, serve.py, markdown/app/server.py): who may
ask, what a word finds, and a picture given by its number alone.  The frame that shows it: page/studio-pictograms.mjs."""
import re
from pathlib import Path
from unittest import mock

from fn import ROOT, test
from scene import LOADED

P = LOADED["studio-pictograms"]
ASK = ("/settings/api/arasaac/search", "/studio/api/arasaac/search")
AT = ("/settings/arasaac/picture/", "/studio/arasaac/")


def stand(t):
    t.shelf("studio-pictograms")
    d = t.door()
    P.point(t.tmp)
    return d


@test("a word finds its pictures")
def _(t):
    d = stand(t)
    find = lambda q, **k: d.post(ASK[0], {"q": q, **k}).json
    ids = lambda q, **k: [r["id"] for r in find(q, **k)["results"]]
    houses = [2317, 2319, 2318]
    t.eq({q: ids(q) for q in ("casa", "house", "خانه", "CASA")}, dict.fromkeys(("casa", "house", "خانه", "CASA"), houses), "in any language here: the word itself first, the longer ones after")
    t.eq([[r["word"] for r in find("casa", display=x)["results"]] for x in ("en", "es")], [["house", "house", "detached house"], ["casa", "casa", "casa unifamiliar"]], "under its word in the language asked for")
    t.eq({q: ids(q) for q in ("كتاب", "سيب", "ARBOL", "cream ice", "eat", "zzzz", "../../etc/passwd")}, {"كتاب": [2405], "سيب": [2416], "ARBOL": [2400], "cream ice": [2412], "eat": [2407], "zzzz": [], "../../etc/passwd": []},
         "whatever keyboard, case, accent or order it is typed in, and by any of its words")
    got = find("kiss"), find("war"), find("kiss", sensitive=True)
    t.eq([([r["id"] for r in g["results"]], g["hidden"]) for g in got], [([], 1), ([], 1), ([2500], 0)], "one about sex or violence is left out and counted, unless it is asked for")
    first = find("", limit=48)
    t.eq((len(first["results"]), first["total"], first["more"], len(ids("", offset=48, limit=48)), first["hidden"]), (48, 90, True, 42, 2), "no word at all lists them all, a page at a time")
    t.eq([(g.json["ready"], g.json["credit"], [r["id"] for r in g.json["results"]]) for g in (d.post(p, {"q": "casa"}) for p in ASK)], [(True, P.CREDIT, houses)] * 2, "the settings and the studio give the same answer, with ARASAAC's credit")


@test("what is asked wrongly, and by whom it may not be")
def _(t):
    import network
    d = stand(t)
    wrong = ({"q": "x", "limit": 0}, {"q": "x", "limit": "many"}, {"q": "x", "offset": -3}, {"q": "x", "locales": ["klingon"]}, {"q": "x", "locales": ["../en"]}, {"q": "x", "locales": "en"}, {"q": 7}, {"q": "x", "display": ["en"]})
    t.eq([(r.status, r.json["ok"], bool(r.json["error"] and r.json["code"])) for p in ASK for r in (d.post(p, b) for b in wrong)], [(400, False, True)] * 16, "a question made wrongly is refused in a sentence")
    t.eq([r.status in (200, 400) for r in (d.post(ASK[0], raw) for raw in (b"[]", b"7", b"null", b"not json"))], [True] * 4, "and one that is no question breaks nothing")
    t.eq(d.get(ASK[0]).status, 405, "the search is not opened as a page")
    r = d.post(ASK[0], {"q": "casa"}, headers={"Origin": "http://evil.example", "Sec-Fetch-Site": "cross-site"})
    t.eq((r.status, "results" in r.json), (403, False), "a page of another site gets nothing")
    lan = dict(where=lambda ip, doc=None: network.LAN)
    with mock.patch.multiple(network, may_connect=lambda ip, doc=None: True, let_in=lambda *a, **k: True, **lan):
        t.eq([r["id"] for r in d.post(ASK[0], {"q": "casa"}).json["results"]], [2317, 2319, 2318], "a device that was let in may search")
    with mock.patch.multiple(network, may_connect=lambda ip, doc=None: True, needs_code=lambda ip, doc=None: True, let_in=lambda *a, **k: False, **lan):
        r = d.post(ASK[0], {"q": "casa"})
        t.eq((r.status == 200, b"results" in r.body), (False, False), "one that was not gets nothing")


@test("a picture is given by its number, and nothing else is")
def _(t):
    d = stand(t)
    want, v = P.picture(t.tmp, 2317), d.post(ASK[0], {"q": "casa"}).json["results"][0]["v"]
    for p in AT:
        r, kept = d.get(p + "2317.png"), d.get(p + "2317.png?v=" + v)
        t.eq((r.status, r.headers["content-type"], r.body == want, kept.body == want), (200, "image/png", True, True), p + ": a picture is the one that was fetched")
        t.eq((kept.headers["cache-control"], r.headers["cache-control"]), ("max-age=31536000, immutable", "no-cache"), p + ": at the address the search gives it is kept for good, at the bare one it is asked for each time")
        bad = ("9999999.png", "1.png", "..%2f..%2fconfig%2fnetwork.json", "%2e%2e/x.png", "2317.png/x", "2317.png.zip", "abc.png", "2317.PNG", "-5.png", "12345678.png")
        t.eq({x: (d.get(p + x).status, b"PNG" in d.get(p + x).body) for x in bad}, dict.fromkeys(bad, (404, False)), p + ": any other number or name is no picture")
        t.eq([d.ask(m, p + "2317.png", {}).status == 200 for m in ("POST", "PUT", "DELETE")], [False] * 3, p + ": and it cannot be written to")
    t.eq(P.picture(t.tmp, 2317) == want, True, "it is as it was")


@test("the frame's own files")
def _(t):
    import offline
    d = stand(t)
    import server
    files = {f: (ROOT / "lib" / f).read_bytes() for f in ("pictograms.js", "pictograms.css")}
    t.eq({f: d.get("/lib/" + f).body == b for f, b in files.items()}, dict.fromkeys(files, True), "Parseh gives the frame and its looks")

    def alone(path):
        """The studio run on its own: which of its doors answers there."""
        return [fn.__name__ for m, rx, fn in server.ROUTES if m == "GET" and re.match(rx, path) and fn.__name__ in ("serve_picker_file", "serve_arasaac_picture")]
    t.eq([alone("/lib/" + f) for f in files], [["serve_picker_file"]] * 2, "so does the studio run on its own")
    others = ("/lib/pictograms.py", "/lib/pictograms.js.map", "/lib/pictograms.jsx", "/lib/arasaacsearch.py", "/lib/getarasaac.py", "/lib/../serve.py", "/arasaac/x.png")
    t.eq({p: alone(p) for p in others}, {p: [] for p in others}, "and nothing else of what stands beside them")
    t.eq("/lib/pictograms.js" in offline.SHARED, False, "a phone does not keep what only a search needs")
    # a tag in a page is a question the page waits for: a deck kept on a phone waited thirty seconds for it
    d.post("/exercises/api/decks", {"name": "Casa", "lang": "es"})
    s = "/exercises/deck/spanish/casa/"
    pages = {p: d.get(p) for p in ("/studio/new?target=es", "/exercises/", s, s + "study", s + "cram", "/settings/arasaac/")}
    t.eq({p: (r.status, re.findall(r'(?:src|href)="/lib/pictograms', r.text)) for p, r in pages.items()}, {p: (200, []) for p in pages}, "no page asks for the frame before its button is pressed")
