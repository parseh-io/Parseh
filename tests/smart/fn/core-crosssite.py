# SPDX-License-Identifier: GPL-3.0-or-later
"""ONLY PARSEH'S OWN PAGES MAY CHANGE ANYTHING IN IT (lib/crosssite.py): the rule header by header, then the same asked of
every kind of route that writes, through the server's own handler, and of the studio run alone."""
import io
import json
import sys
from unittest import mock

import door
from fn import test

EVIL, HOST, OWN = "https://evil.example", "127.0.0.1:7654", "https://127.0.0.1:7654"
ONLY = "only Parseh's own pages may change anything"
HERE = "http://127.0.0.1:%d" % door.PORT
NEXT = "http://127.0.0.1:%d" % (door.PORT + 1)


def said(**h):
    import crosssite
    h = {k.replace("_", "-"): v for k, v in h.items()}
    return crosssite.refusal(dict({"Host": HOST}, **h))


@test("what the browser says of the site decides")
def _(t):
    for site in ("same-origin", "none", "Same-Origin"):
        t.eq(said(Sec_Fetch_Site=site), None, "%s is let through" % site)
    for site in ("cross-site", "same-site", "something-new"):
        why = said(Sec_Fetch_Site=site) or ""
        t.ok('another site (the browser says "%s")' % site in why and ONLY in why, "%s is refused, with what the browser said" % site, why)
    t.eq(said(Sec_Fetch_Site="same-origin", Origin="null"), None, "the browser's word goes before the origin's")


@test("with no word of the browser's the origin decides")
def _(t):
    for origin, host, what in ((OWN, HOST, "its own address"), ("https://LOCALHOST:7654", "localhost:7654", "a name in capitals"),
                               ("https://[::1]:7654", "[::1]:7654", "an address of the newer kind"), ("https://laptop.example", "laptop.example", "no port on either side"),
                               ("https://laptop.example", "laptop.example:443", "the usual port written on one side")):
        t.eq(said(Origin=origin, Host=host), None, "let through: " + what)
    for origin, host, what in ((EVIL, HOST, "another site"), ("https://127.0.0.1:3000", HOST, "another port"), ("http://127.0.0.1", HOST, "the usual port, which is not ours"),
                               ("https://localhost:7654", HOST, "another name of this computer"), (EVIL, "", "no address to be the same as"),
                               ("https://127.0.0.1:7654.evil.example", HOST, "ours with more after it"), ("not an address", HOST, "no address at all")):
        t.has(said(Origin=origin, Host=host) or "", "it came from " + origin, "refused by name: " + what)
    t.has(said(Origin="null") or "", "no address of its own", "a file opened from the disk is refused, and told why")


@test("neither word is not a browser")
def _(t):
    import crosssite
    t.eq([said(), crosssite.refusal({})], [None, None], "a program that is no browser is let through")
    t.eq(crosssite.SAFE, ("GET", "HEAD"), "only what reads is never asked")


REFUSED = (("another site", {"Sec-Fetch-Site": "cross-site", "Origin": EVIL}), ("another port on this computer", {"Sec-Fetch-Site": "same-site", "Origin": NEXT}),
           ("an old browser on another site", {"Origin": EVIL}), ("an old browser on another port", {"Origin": NEXT}), ("a file from the disk", {"Origin": "null"}))
OURS = {"Sec-Fetch-Site": "same-origin", "Origin": HERE}
ALLOWED = (("a program", {}), ("Parseh's own page", OURS), ("the address typed", {"Sec-Fetch-Site": "none"}), ("an old browser on our page", {"Origin": HERE}),
           ("our page, asking for no referrer", {"Sec-Fetch-Site": "same-origin", "Origin": "null"}))
# one route of each kind that writes: who may reach Parseh, the reading place, the stop, what is installed, an edit, the
# doors a file comes in by, a book an agent makes (the file it obeys, the folder it works in), the studio's and decks' verbs
WRITES = [("POST", p) for p in (
    "/settings/api/network", "/settings/api/forget", "/settings/api/code", "/settings/api/pair", "/__prefs", "/__later", "/__shutdown", "/lookup/api/getdict",
    "/lookup/api/dropdict", "/lookup/api/getspeech", "/lookup/api/dropspeech", "/lookup/api/stopspeech", "/books/english/mini-en/__edit/chunk", "/books/__delete",
    "/books/__upload", "/books/__restore", "/books/__make?name=a.txt&book=%7B%7D", "/books/__making/instructions", "/books/english/mini-en/__making/ask",
    "/books/english/mini-en/__making/open", "/books/english/mini-en/__making/finish", "/books/english/mini-en/__making/part?name=a.txt",
    "/books/english/mini-en/__making/more", "/books/english/mini-en/__making/reopen", "/books/english/mini-en/__making/instructions",
    "/books/english/mini-en/__append?name=a.txt", "/anki/sync/upload", "/exercises/api/import", "/youtube/api/upload", "/youtube/api/transcribe/start",
    "/youtube/api/transcribe/audio?job=x&offset=0", "/youtube/api/transcribe/marks", "/youtube/api/transcribe/wave", "/youtube/api/transcribe/status",
    "/youtube/api/transcribe/cancel", "/youtube/api/transcribe/result", "/clips/api/upload", "/studio/api/docs/zip", "/settings/api/update/upload?name=x.zip",
    "/guide/__compile")] + [("DELETE", "/clips/api/some-clip.wav"), ("PUT", "/studio/api/docs/some-doc"), ("DELETE", "/studio/api/docs/some-doc"),
                            ("PATCH", "/exercises/api/decks/english/some-deck")]


def asked(d, method, path, h, body=b"{}"):
    """The request with exactly these headers beside the ones every request has."""
    data = b"" if method in ("GET", "HEAD") else body
    return d.raw(method, path, data, dict({"Host": "127.0.0.1:%d" % door.PORT, "Content-Type": "application/json", "Content-Length": str(len(data))}, **h))


def behind(d, reached):
    """The route itself, stood in for: an answer says that the check let the request by."""
    def route(handler, method):
        reached.append((method, handler.path))
        handler.rfile.read(int(handler.headers.get("Content-Length") or 0))
        handler.send_json({"reached": handler.path})
    return mock.patch.object(d.serve.Handler, "_dispatch_request", route)


@test("every route that writes")
def _(t):
    d, reached = t.door(), []
    with behind(d, reached):
        for what, h in REFUSED:
            got = [asked(d, m, p, h) for m, p in WRITES]
            t.all(got, lambda r: r.status == 403 and r.json["ok"] is False and ONLY in r.json["error"], "refused, in words, on every route: " + what)
        t.eq(reached, [], "no refused request reached its route")
        for what, h in ALLOWED:
            reached.clear()
            got = [asked(d, m, p, h).status for m, p in WRITES]
            t.eq((set(got), reached), ({200}, WRITES), "goes on to every route: " + what)


@test("every verb that writes, whichever they are")
def _(t):
    import crosssite
    d, reached = t.door(), []
    verbs = [v for v in sorted(n[3:] for n in dir(d.serve.Handler) if n.startswith("do_")) if v not in crosssite.SAFE]
    t.ok({"POST", "PUT", "PATCH", "DELETE"} <= set(verbs), "the four usual ones are among them", verbs)
    with behind(d, reached):
        for v in verbs:
            t.eq([asked(d, v, "/anything", {"Sec-Fetch-Site": s}).status for s in ("cross-site", "same-origin")], [403, 200], "%s is asked where it comes from" % v)


@test("what only reads is answered to another site too")
def _(t):
    d = t.door()
    got = [(m, p, asked(d, m, p, h).status) for _w, h in REFUSED for m, p in (("GET", "/__activity"), ("GET", "/__prefs"), ("GET", "/licences/"), ("HEAD", "/__activity"))]
    t.all(got, lambda x: x[2] == 200, "every read is answered")


@test("a refused write changes nothing, and ours does")
def _(t):
    import network
    d = t.door()
    token = network.remember("a phone", "192.168.1.20")
    everyone = json.dumps({"all": True}).encode()
    for _w, h in REFUSED:
        asked(d, "POST", "/settings/api/forget", h, everyone)
    t.ok(token in network.settings()["devices"], "the device is still let in after five refusals")
    r = asked(d, "POST", "/settings/api/forget", OURS, everyone)
    t.eq((r.json, network.settings()["devices"]), ({"ok": True, "forgotten": 1}, {}), "from our own page it is forgotten")

    dark = json.dumps({"settings": {"parseh_theme": {"v": "dark"}}, "by": "a test"}).encode()
    kept = lambda: d.get("/__prefs").json["settings"].get("parseh_theme", {}).get("v")
    for _w, h in REFUSED:
        asked(d, "POST", "/__prefs", h, dark)
    t.eq(kept(), None, "the theme is as it was after five refusals")
    asked(d, "POST", "/__prefs", OURS, dark)
    t.eq(kept(), "dark", "from our own page it is written")

    d.serve.DICT_JOBS.clear()
    for _w, h in REFUSED:
        asked(d, "POST", "/lookup/api/getdict", h, b'{"code": "en"}')
    t.eq(dict(d.serve.DICT_JOBS), {}, "no download was started")


@test("Parseh is stopped only by its own pages and its own commands")
def _(t):
    d, stops = t.door(), []

    def stop(handler):
        stops.append(handler.path)
        handler.send_json({"stopping": True})
    with mock.patch.object(d.serve.Handler, "_shutdown", stop):
        for _w, h in REFUSED:
            asked(d, "POST", "/__shutdown", h, b"")
        t.eq(stops, [], "no other site stops it")
        for h in ({}, {"Sec-Fetch-Site": "same-origin"}):
            asked(d, "POST", "/__shutdown", h, b"")
        t.eq(len(stops), 2, "the command and the page's button do")


@test("an update's door says the same, and keeps its own kinds of body")
def _(t):
    d = t.door()
    r = asked(d, "POST", "/settings/api/update/upload?name=x.zip", {"Sec-Fetch-Site": "cross-site", "Content-Type": "application/zip"}, b"PK\x03\x04")
    t.eq((r.status, "another site" in r.json["error"]), (403, True), "a zip from another site is refused")
    r = asked(d, "POST", "/settings/api/update/daily", {"Content-Type": "text/plain"})
    t.eq((r.status, "application/json" in r.json["error"]), (403, True), "a body of the kind any page may send is refused, and says which is wanted")


@test("a refused body is never read as the next request")
def _(t):
    d, stops = t.door(), []
    inner = b"POST /__shutdown HTTP/1.1\r\nHost: x\r\nContent-Length: 0\r\n\r\n"
    with mock.patch.object(d.serve.Handler, "_shutdown", lambda h: (stops.append(1), h.send_json({"ok": True}))):
        r = asked(d, "POST", "/__prefs", {"Sec-Fetch-Site": "cross-site"}, inner)
    t.eq((r.status, r.body.count(b"HTTP/1.1 "), stops), (403, 0, []), "one answer, the connection closed, and what the body asked for not done")


@test("the studio run alone asks the same")
def _(t):
    import crosssite
    t.door()
    import server
    studio = server.Handler

    def ask(verb, h):
        data = b"" if verb in ("GET", "HEAD") else b"{}"
        raw = "%s /api/no-such-thing HTTP/1.1\r\n" % verb + "".join("%s: %s\r\n" % kv for kv in dict(
            {"Host": "127.0.0.1:%d" % door.PORT, "Connection": "close", "Content-Type": "application/json", "Content-Length": len(data)}, **h).items())
        wire = door._Wire(raw.encode() + b"\r\n" + data)
        err, sys.stderr = sys.stderr, io.StringIO()
        try:
            studio(wire, ("127.0.0.1", 50000), door._Nobody())
        finally:
            sys.stderr = err
        return door.Answer(bytes(wire.heard))
    verbs = [v for v in sorted(n[3:] for n in dir(studio) if n.startswith("do_")) if v not in crosssite.SAFE]
    t.ok({"POST", "PUT", "PATCH", "DELETE"} <= set(verbs), "it answers the four verbs that write", verbs)
    t.all([ask(v, h) for v in verbs for _w, h in REFUSED], lambda r: r.status == 403 and ONLY in r.json["error"], "each is refused to another site, in words")
    t.eq({ask(v, h).status for v in verbs for _w, h in ALLOWED}, {404}, "each goes on from our own page, here to a route that is not there")
    t.eq([ask(v, REFUSED[0][1]).status for v in ("GET", "HEAD")], [404, 404], "a read is not asked")
