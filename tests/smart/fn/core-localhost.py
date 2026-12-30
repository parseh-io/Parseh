# SPDX-License-Identifier: GPL-3.0-or-later
"""THIS COMPUTER ON PLAIN http://localhost (lib/localhttp.py): who is served without TLS, who is only sent to https, what the old
address hands over and how often, and every address Parseh writes for itself.  (Both ways on one real port: journey/core-localhost.mjs)"""
import io
import json
import re
from types import SimpleNamespace as Bag
from unittest import mock

import door
from fn import ROOT, test

NAV = {"Accept": "text/html", "Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Site": "none"}
PING, HERE = "/settings/api/ping", "http://localhost:%d" % door.PORT
READ = lambda rel: (ROOT / rel).read_text(encoding="utf-8")


def over_tls(d, method, path, body=b"", **headers):
    """The same request as it arrives inside TLS."""
    h = {"Host": "localhost:%d" % door.PORT, **({"Content-Length": str(len(body))} if body else {}), **{k.replace("_", "-"): v for k, v in headers.items()}}
    with mock.patch.object(d.serve.ssl, "SSLSocket", door._Wire):
        return d.raw(method, path, body, h)


@test("which address is this computer")
def _(t):
    import localhttp as h
    t.eq([h.is_loopback(x) for x in ("127.0.0.1", "127.9.9.9", "::1", "::ffff:127.0.0.1", "192.168.1.20", "::ffff:192.168.1.20", "", None, "x")], [True] * 4 + [False] * 5, "who asks")
    t.eq([x for x in ("localhost", "localhost:1", "127.0.0.1:7654", "[::1]:7654", "LOCALHOST.") if not h.host_is_loopback(x)], [], "the names it is called by")
    t.eq([x for x in ("", None, "evil.example", "localhost.evil.example", "192.168.1.2:7654", "[::2]") if h.host_is_loopback(x)], [], "and no other")
    t.eq([h.address_for("https", x, 9) for x in ("127.0.0.1", "localhost", "::1", "100.1.2.3")], ["http://localhost:9/"] * 3 + ["https://100.1.2.3:9/"], "what a person types")
    t.eq([h.safe_next(x) for x in ("/books/?a=1", "", "//evil.example/", "https://evil.example/", "/\\evil", h.MOVE, h.MOVE_TAKE + "?t=1")], ["/books/?a=1"] + ["/"] * 6, "after the move nobody is sent elsewhere")


@test("plain http")
def _(t):
    d = t.door()
    t.has(d.get("/", headers=NAV).text, "opens Parseh at <code>http://localhost:", "the first page names this computer's address")
    t.eq([d.get(PING, headers={"Host": x}).status for x in ("localhost:8000", "127.0.0.1:8000", "127.1.2.3")], [200] * 3, "this computer, by its own names")
    r = d.get(PING, headers={"Host": "evil.example:8000"})
    t.eq((r.status, "updating" in r.text), (421, False), "a site whose name was pointed here is refused, and told nothing")

    def knocks(ip, said):
        wire, seen = door._Wire(said), []
        wire.recv, wire.close = lambda n, *_peek: said[:n], lambda: None
        here = Bag(ssl_ctx=object(), server_address=("0.0.0.0", door.PORT), RequestHandlerClass=lambda *_a: seen.append("served"))
        here._plain_http = lambda *a: d.serve.Server._plain_http(here, *a)
        d.serve.Server.finish_request(here, wire, (ip, 40000))
        return seen, wire.heard.decode()
    ask = b"GET /books/?a=1 HTTP/1.1\r\nHost: 192.168.1.20:8000\r\n\r\n"
    seen, said = knocks("192.168.1.20", ask)
    t.eq(seen, [], "another device over plain http reaches no page")
    t.has(said, re.compile(r"^HTTP/1\.1 301 .*\r\nLocation: https://192\.168\.1\.20:8000/books/\?a=1\r\n"), "it is sent to https, to the same page")
    t.eq(knocks("127.0.0.1", ask), (["served"], ""), "this computer is served on the same port")
    t.eq(knocks("192.168.1.20", b"\0\0\0\0"), ([], ""), "and what is no request is not answered")


@test("the old address hands over once")
def _(t):
    import localhttp as h
    d = t.door()
    page = over_tls(d, "GET", "/books/?x=1", **NAV).text
    for part in (HERE, "localStorage", '"/books/?x=1"'):
        t.has(page, part, "a visit to it gets the page that carries over what was kept: " + part)
    t.has(over_tls(d, "GET", PING, Accept="*/*").text, '"ok"', "a script of an old tab is still answered")
    send = lambda rec, site="same-origin": over_tls(d, "POST", h.MOVE, json.dumps(rec).encode(), Content_Type="application/json", Sec_Fetch_Site=site)
    kept = {"bk_rate": "1.25", "bk_edits:/books/fa/x/": '{"a":1}'}
    t.eq(send({"ls": kept}, "cross-site").status, 403, "another site cannot hand anything over")
    t.eq(send([1]).status, 400, "nor is anything else taken")
    r = send({"ls": dict(kept, bad=3), "app": True, "worker": True})
    t.eq((r.status, [bool(re.search(x, r.cookies[0])) for x in ("^parseh_moved_%d=1;" % door.PORT, "; Secure", "SameSite=Lax")]), (200, [True] * 3), "it is marked as moved")
    take = lambda token: d.get(h.MOVE_TAKE + "?t=" + token).json
    t.eq(take(r.json["token"]), {"ls": kept, "app": True, "worker": True}, "the new address takes it, words and words only")
    t.eq([take(r.json["token"]), take("x")], [{}, {}], "once")
    late = send({"ls": kept}).json["token"]
    t.clock.move(h.HOLD + 1)
    t.eq(take(late), {}, "and not after ten minutes")
    t.has(d.get(h.MOVE + "?t=x&next=/books/", headers=NAV).text.lower(), "install it", "the page it arrives at speaks of the installed app")
    r = over_tls(d, "GET", "/youtube/?a=b", Cookie="parseh_moved_%d=1" % door.PORT, **NAV)
    t.eq((r.status, r.headers.get("location")), (302, HERE + "/youtube/?a=b"), "from then on the old address goes straight on")


@test("the addresses that are printed and offered")
def _(t):
    import launcher
    serve = t.door().serve

    def said(host, **more):
        out = io.StringIO()
        with mock.patch.dict(serve.RUN, dict(host=host, port=7654, scheme="https")), mock.patch("sys.stdout", out), mock.patch.object(serve, "addresses", lambda: [("100.1.2.3", "tailscale"), ("localhost", "this machine")]):
            serve._announce(None, True)
            return list(serve.ADDRESSES), out.getvalue(), serve._where_to_go({"port": 7655, "vpn": True, "lan": False, "extra": []})[0]
    urls, out, first = said("127.0.0.1")
    t.eq((urls, first), (["http://localhost:7654/"], "http://localhost:7655/"), "this computer's, and where a change of the port leads")
    t.has(out, re.compile(r"http://localhost:7654/ +\(this machine\)"), "it is printed")
    t.lacks(out, "each browser warns once", "with no word of a warning")
    t.eq(said("0.0.0.0")[0], ["https://100.1.2.3:7654/", "http://localhost:7654/"], "another device's stays https")

    class Answers:
        def __init__(self, *_a, **_k):
            """Somebody is there."""
        __getattr__ = lambda self, _name: lambda *_a: self
    with mock.patch.object(launcher, "http", Bag(client=Bag(HTTPConnection=Answers))):
        t.eq(launcher.server_url(9), "http://localhost:9/", "the launcher finds it there")


@test("the addresses that are written")
def _(t):
    old = re.compile("https://(?:localhost|127[.]0[.]0[.]1)")
    t.eq([x for x in ("serve.sh", "serve.bat", "Parseh.command", "README.md") if old.search(READ(x))], [], "in the scripts and the README")
    t.has(READ("Parseh.command"), 'open "http://localhost:$PORT/"', "the Mac's opens it")
    pages = [p for d in ("html-guide/markdown", "docs") for p in sorted((ROOT / d).rglob("*.md"))]
    text = {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for p in pages}
    t.ok(len(text) > 60, "the guide and the docs were read", len(text))
    t.eq(["%s:%d" % (p, n) for p, x in text.items() for n, line in enumerate(x.splitlines(), 1) if old.search(line) and not re.search(r"\bold\b|Before a0\.7\.0|move of origin", line)], [],
         "they name the old one only where the move is told")
    t.eq([p for p, x in text.items() if p.startswith("html-guide/") and re.search(r"every browser warns(?! you\s+about it once\*\*, on each device other)", x)], [], "and warn only of the other devices")


@test("while Parseh is updated, its port still answers")
def _(t):
    import http.server
    import updater
    made = []

    class Port:
        def __init__(self, _where, handler):
            made.append(handler)
        __getattr__ = lambda self, _name: lambda: None           # started and stopped: nothing listens
    with mock.patch.object(http.server, "ThreadingHTTPServer", Port):
        updater._StatusServer(Bag(st={"said": "copying <b>"}, job={"from": "a0.6.4", "to": "a0.7.0"}), "127.0.0.1", door.PORT, "http", None).stop()

    def ask(path, method="GET", ip="127.0.0.1"):
        wire = door._Wire(("%s %s HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n" % (method, path)).encode())
        made[0](wire, (ip, 1), None)
        return door.Answer(bytes(wire.heard))
    t.eq(ask("/settings/api/update/state").json, {"ok": True, "helper": True, "update": {"said": "copying <b>"}}, "the page that asked for it is told how far it is")
    t.eq(ask("/settings/api/update/state", ip="192.168.1.20").status, 503, "another device is not")
    t.eq(ask(PING).json, {"ok": True, "updating": True}, "asked whether it is there, it says it is being updated")
    r = ask("/books/")
    t.eq((r.status, r.headers["retry-after"], ["copying &lt;b&gt;" in r.text, "From a0.6.4 to a0.7.0" in r.text, "http-equiv=refresh" in r.text]), (503, "3", [True] * 3), "any page says so, and comes back by itself")
    t.eq((ask("/x", "POST").status, ask("/books/", "HEAD").body), (503, b""), "and nothing is taken in meanwhile")
