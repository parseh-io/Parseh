# SPDX-License-Identifier: GPL-3.0-or-later
"""`python3 lib/release.py links`: EVERY ADDRESS PARSEH NAMES, ASKED BEFORE A RELEASE.  What it makes of each answer, over a table of
answers; nothing is asked of anybody.  The addresses are lib/project.py's, never written here (fn/install-project.py forbids the old ones)."""
import contextlib
import dis
import io
import json
import re
import struct
import sys
from types import SimpleNamespace as Bag
from unittest import mock

from fn import ROOT, test
import mobile
import project as P

TAG, S, G, W = "a0.4.4", P.SITE, P.GITHUB_URL, P.WEBSITE_URL
ICONS = {"parseh-192.png": 192, "parseh-512.png": 512, "parseh-maskable-512.png": 512, "apple-touch-icon.png": 180}
DEEP, HTTP, WWW = S + "site/reference/whats-new.html", "http://" + P.GUIDE_URL[8:], "https://www." + S[8:]
ORG, OURS = "https://%s/%s/" % (P.SITE_REPO.split("/")[1], P.GUIDE_REPO.split("/")[1]), W + P.NAME + "/"
OLD = "Addicted2" + "Bayesian" + "Epistemology"          # (in halves: the old place is nowhere in this tree)
AWAY, HTML, PNG = "https://elsewhere.example/", "text/html", "image/png"


def png(n):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", n, n) + b"\x08\x06\0\0\0\0\0\0\0"


def page(version=TAG, bar='<header class="bar"><a class="logo" href="%s"><img alt="Parseh" src="x.png"></a></header>' % W, filler=0):
    return ("<!doctype html><html><head><style>%s</style></head><body class=\"guide\"><p>%s</p>%s<main><h2>%s &mdash; 5 October 2026</h2></main></body></html>" % ("x{}" * 200, "." * filler, bar, version)).encode()


def feed(tag):
    return 200, "application/json", json.dumps({"tag_name": tag, "assets": []}).encode()


def well(**changed):
    """Every address answering as it should: address -> (status, where a redirect leads or what kind it is, the bytes)."""
    return {P.FEED: feed(TAG), P.LATEST_URL: (302, P.RELEASES_URL + "/tag/" + TAG), P.RELEASES_URL + "/tag/" + TAG: (200, HTML), W: (200, HTML, b"Parseh"), P.GUIDE_URL: (301, S), S: (200, HTML, b"guide"),
            HTTP: (301, P.GUIDE_URL), WWW: (301, S), DEEP: (200, "text/html; charset=utf-8", page()), ORG: (301, S), OURS: (404, HTML, b"no"), G: (200, HTML), **{P.ICONS_URL + n: (200, PNG, png(k)) for n, k in ICONS.items()}}


class Net:
    def __init__(self, table):
        self.table, self.asked, self.agents, self.whole = table, [], [], []

    def once(self, url, keep=0, agent=None, timeout=15):
        import release
        self.asked.append(url)
        self.agents.append(agent)
        got = self.table.get(url)
        if isinstance(got, Exception):
            raise got
        if got is None:
            return release.Hop(url, None, None, "", "nobody answers"), b""
        status, where, body = (tuple(got) + (b"",))[:3]
        if 300 <= status < 400:
            return release.Hop(url, status, where, "", None), b""
        return release.Hop(url, status, None, release._ctype({"Content-Type": where or ""}), None), body[:keep]

    def fetch(self, url, keep=0, agent=None):
        self.whole.append(url)
        return FETCH(url, keep, agent, once=self.once)


import release                                          # noqa: E402
FETCH = release.fetch


def judged(t, change=None, expect=None, old=False):
    """live_checks over the well table with `change` in it -> ({label: result}, the labels that failed)."""
    net = Net({**well(), **(change or {})})
    got = release.live_checks(str(t.tmp), expect, old, net.fetch, P, "Parseh/test", 0)
    judged.net, judged.all = net, got
    return {r.label: r for r in got}, [r.label for r in got if r.failed]


said = lambda r: " ".join(r.problems)


def plant(t, files):
    for rel, text in files.items():
        p = t.tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


@test("an address is followed hop by hop")
def _(t):
    def follow(table, url="http://x/a", keep=0):
        net = Net(table)
        got = release.fetch(url, keep, "Parseh/test", once=net.once)
        return [(h.url[8:], h.status) for h in got.hops], got.hops[-1].error or "", got.body, net
    t.eq(follow({"http://x/a": (200, HTML, b"0123456789")})[:3], ([("/a", 200)], "", b""), "one answer, its bytes left alone")
    t.eq(follow({"http://x/a": (200, HTML, b"0123456789")}, keep=4)[2], b"0123", "or as many as are asked for")
    hops, why, body, net = follow({"http://x/a": (301, "http://x/dir/b"), "http://x/dir/b": (302, "c"), "http://x/dir/c": (301, "/top"), "http://x/top": (200, "text/plain", b"end")}, keep=9)
    t.eq((hops, why, body), ([("/a", 301), ("/dir/b", 302), ("/dir/c", 301), ("/top", 200)], "", b"end"), "each is kept, an address that is part of one joined to where it came from")
    t.eq(net.agents, ["Parseh/test"] * 4, "each is told who asks")
    chain = lambda n: {**{"http://x/%d" % i: (302, "http://x/%d" % (i + 1)) for i in range(n)}, "http://x/%d" % n: (200, HTML)}
    t.eq([(len(h), "more than 6 redirects" in w) for h, w, *_r in (follow(chain(6), "http://x/0"), follow(chain(7), "http://x/0"))], [(7, False), (7, True)], "six are followed, a seventh is a fault")
    hops, why, _b, net = follow({"http://x/a": (302, "http://x/b"), "http://x/b": (302, "http://x/a")})
    t.eq(("loop" in why, len(net.asked) <= 3), (True, True), "going round is seen at once")
    t.has(follow({"http://x/a": (301, None)})[1], "Location", "one that leads nowhere says so")
    t.eq(follow({"http://x/a": (301, "http://x/gone")})[:2], ([("/a", 301), ("/gone", None)], "nobody answers"), "so does one where nobody answers")
    t.eq([x for x in ("file:///etc/passwd", "ftp://example.org/x", "not an address") if "http" not in (release.fetch(x).hops[0].error or "")], [], "nothing but http is asked")


@test("one request")
def _(t):
    import urllib.error

    class Page:
        status, headers = 200, {"Content-Type": "text/html; charset=utf-8"}
        read = lambda self, n: b"0123456789"[:n]
        __enter__ = lambda self: self
        __exit__ = lambda self, *_a: None

    def asked(answer, **kw):
        req = []

        def opened(r, timeout):
            req.append((r.full_url, r.get_header("User-agent"), timeout))
            if isinstance(answer, Exception):
                raise answer
            return answer
        with mock.patch.object(release, "_OPENER", Bag(open=opened)):
            hop, body = release._once("https://x.example/a", **kw)
        return (hop.status, hop.location, hop.ctype, bool(hop.error)), body, req, hop.error
    refusal = lambda code, **h: urllib.error.HTTPError("https://x.example/a", code, "", {k.replace("_", "-"): v for k, v in h.items()}, io.BytesIO(b""))
    t.eq(asked(Page(), keep=4, agent="Parseh/test", timeout=3)[:3], ((200, None, HTML, False), b"0123", [("https://x.example/a", "Parseh/test", 3)]), "it says who asks, and reads no more than it needs")
    t.eq(asked(Page())[1], b"", "or nothing")
    t.eq(release._NoFollow().redirect_request(None, None, 301, "", {}, "x"), None, "a redirect is handed back, not followed")
    t.eq(asked(refusal(301, Location="/b"))[0], (301, "/b", "", False), "with where it leads")
    t.eq(asked(refusal(404, Content_Type=HTML))[0], (404, None, HTML, False), "a page that is not there is an answer")
    status, _b, _r, why = asked(TimeoutError("timed out"), timeout=3)
    t.eq((status[0], "no answer" in why), (None, True), "silence is none, and says so")
    t.eq(asked(ConnectionRefusedError(111, "Connection refused"))[0], (None, None, "", True), "nor is a door that is shut")


@test("where all is well")
def _(t):
    for expect in (None, TAG, "refs/tags/" + TAG):
        got, bad = judged(t, expect=expect)
        t.eq((bad, {"feed", "latest", "site", "guide", "guide/", "deep link"} - set(got)), ([], set()), "every address passes, a tag expected or not: %s" % expect)
    t.eq([h.url for h in got["guide"].answer.hops], [P.GUIDE_URL, S], "the guide's may add its last stroke")
    t.eq([h.url for h in got["guide typed with http"].answer.hops], [HTTP, P.GUIDE_URL, S], "typed with http it goes to https first")
    t.eq(judged(t, {HTTP: (301, S)})[1], [], "or in one step")
    t.eq([u for u in judged.net.asked if OLD.lower() in u.lower()], [], "nothing is asked at the old place")
    stand = Bag(**{k: getattr(P, k) for k in dir(P) if k.isupper()}, agent=P.agent)
    stand.SITE, stand.GUIDE_URL = "http://127.0.0.1:9/guide/", "http://127.0.0.1:9/guide"
    t.eq([r.label for r in release.live_checks(str(t.tmp), None, False, Net({}).fetch, stand, "a", 0) if "typed" in r.label], [], "a guide that is not on https has no other spellings")


@test("what each address must be")
def _(t):
    old = {P.LATEST_URL: (302, P.RELEASES_URL + "/tag/a0.4.3"), P.RELEASES_URL + "/tag/a0.4.3": (200, HTML)}
    ids = "https://api.github.com/repositories/1/releases/latest"
    down = "http://" + S[8:]
    fine = png(512)
    typed = ["guide typed with http"]
    for what, change, expect, bad, words in (
            ("the feed names another release", {P.FEED: feed("a0.4.3")}, TAG, ["feed"], TAG), ("... and none is expected", {P.FEED: feed("a0.4.3")}, None, [], ""),
            ("the feed is not there", {P.FEED: (404, "application/json", b"{}")}, None, ["feed"], ""), ("the feed is a page", {P.FEED: (200, HTML, b"<html>")}, None, ["feed"], ""),
            ("the feed is a list", {P.FEED: (200, "application/json", b"[1]")}, None, ["feed"], ""), ("the feed has no tag", {P.FEED: (200, "application/json", b'{"name":"x"}')}, None, ["feed"], ""),
            ("nobody answers for the feed", {P.FEED: None}, None, ["feed"], ""), ("the feed leans on a redirect", {P.FEED: (301, ids), ids: feed(TAG)}, TAG, ["feed"], "redirect"),
            ("no latest release", {P.LATEST_URL: (404, HTML)}, None, ["latest"], ""), ("the latest is an older one", old, TAG, ["latest"], TAG), ("... and none is expected", old, None, [], ""),
            ("no site", {W: (404, HTML)}, None, ["site"], ""), ("the site leads elsewhere", {W: (301, S)}, None, ["site"], ""),
            ("the guide on GitHub's own address", {P.GUIDE_URL: (301, ORG), ORG: (200, HTML)}, None, ["guide", *typed], ORG.split("/")[2]), ("no guide", {S: (404, HTML)}, None, ["guide", "guide/", *typed, "guide typed with www"], ""),
            ("the guide sent on to a page of it", {P.GUIDE_URL: (301, S + "index.html"), S + "index.html": (200, HTML)}, None, ["guide", *typed], "index.html"),
            ("the guide by way of another site", {P.GUIDE_URL: (301, AWAY), AWAY: (301, S)}, None, ["guide", *typed], ""), ("the guide by way of another page", {P.GUIDE_URL: (301, W + "else"), W + "else": (301, S)}, None, ["guide", *typed], "else"),
            ("the guide by way of http", {P.GUIDE_URL: (301, down), down: (301, S)}, None, ["guide", *typed], ""), ("http that stays http", {HTTP: (200, HTML)}, None, typed, ""), ("http that goes elsewhere", {HTTP: (301, ORG), ORG: (200, HTML)}, None, typed, ""),
            ("www that stays", {WWW: (200, HTML)}, None, ["guide typed with www"], ""), ("nobody at www", {WWW: None}, None, ["guide typed with www"], ""),
            ("no page of what is new", {DEEP: (404, HTML)}, None, ["deep link"], ""), ("that page moved", {DEEP: (301, S)}, None, ["deep link"], ""), ("that page with no bar", {DEEP: (200, HTML, page(bar=""))}, TAG, ["deep link"], "no bar"),
            ("... and no tag is expected", {DEEP: (200, HTML, page(bar=""))}, None, [], ""), ("its bar far down", {DEEP: (200, HTML, page(filler=20000))}, TAG, ["deep link"], ""),
            ("a link home that is not the bar", {DEEP: (200, HTML, page(bar='<header><a href="../../index.html">Guide</a></header>'))}, TAG, ["deep link"], ""), ("a guide published before", {DEEP: (200, HTML, page("a0.4.3"))}, TAG, ["deep link"], TAG),
            ("one that names a longer number", {DEEP: (200, HTML, page("a0.4.40"))}, TAG, ["deep link"], ""), ("an icon behind a redirect", {P.ICONS_URL + "parseh-512.png": (301, AWAY), AWAY: (200, PNG, fine)}, None, ["icon parseh-512.png"], "redirect"),
            *(("an icon that is " + k, {P.ICONS_URL + "parseh-512.png": v}, None, ["icon parseh-512.png"], "") for k, v in {"not there": (404, HTML), "a page": (200, HTML, b"<html>"), "called something else": (200, "application/octet-stream", fine),
              "called a PNG and is none": (200, PNG, b"<html>nothing like a png, said to be one</html>"), "of another size": (200, PNG, png(192)), "answered by nobody": None}.items()),
            ("an icon's kind in capitals", {P.ICONS_URL + "parseh-512.png": (200, "Image/PNG; charset=binary", fine)}, None, [], ""), ("a check that breaks", {P.ICONS_URL + "parseh-192.png": RuntimeError("boom")}, None, ["icon parseh-192.png"], "boom"),
            ("several at once", {P.FEED: None, W: (500, HTML), P.ICONS_URL + "parseh-512.png": (404, HTML)}, None, ["feed", "site", "icon parseh-512.png"], "")):
        got, failed = judged(t, change, expect)
        t.eq((failed, not bad or words in said(got[bad[0]])), (bad, True), what + (" (none expected)" if what.startswith("...") and change is old else ""))
    t.has(" ".join(judged(t, {P.FEED: feed("a0.4.3")})[0]["feed"].notes), "a0.4.3", "a tag nobody asked about is said all the same")


@test("what is only told")
def _(t):
    got, _bad = judged(t)
    told = {r.url: r for r in judged.all if r.report}
    t.eq((sorted(told), ["expected" in " ".join(r.notes) for r in told.values()]), (sorted([ORG, OURS]), [True] * 2), "GitHub's own address, and the path of Parseh's own")
    for name, x in (("a page", (200, HTML, b"x")), ("an error", (500, HTML)), ("nothing", None), ("a redirect", (301, AWAY)), ("a check that breaks", RuntimeError("boom"))):
        t.eq(judged(t, {ORG: x, OURS: x})[1], [], "they never fail the release: " + name)
    t.has(" ".join(judged.all[[r.url for r in judged.all].index(ORG)].notes), "boom", "and what broke is told")
    got, _bad = judged(t, old=True)
    urls = {k: r.url for k, r in got.items() if k.startswith("old ")}
    t.eq(urls, {"old repository": "https://github.com/%s/%s" % (OLD, P.NAME), "old feed": "https://api.github.com/repos/%s/%s/releases/latest" % (OLD, P.NAME), "old guide address": "https://%s.github.io/%s/" % (OLD.lower(), P.NAME)}, "the old places, when they are asked for")
    seven = "https://api.github.com/repositories/7/releases/latest"
    got, bad = judged(t, {urls["old repository"]: (301, G), urls["old feed"]: (301, seven), seven: feed(TAG), urls["old guide address"]: (404, HTML)}, TAG, True)
    t.eq((bad, [h.status for h in got["old feed"].answer.hops], TAG in " ".join(got["old feed"].notes), got["old guide address"].answer.hops[0].status), ([], [301, 200], True, 404), "what each of them leads to")
    t.eq(judged(t, dict.fromkeys(urls.values()), old=True)[1], [], "and they never fail it either")


@test("the addresses in the documents")
def _(t):
    a = lambda n: "%ssite/%s.html" % (S, n)
    plant(t, {"README.md": "[a](%s) and <%s>. %s#one %s#two\n" % (a("a"), a("b"), a("a"), a("a")), "CHANGELOG.md": "see %s,\n" % a("c"), "docs/releasing.md": "**%s** %s\n" % (a("d"), a("a")), "docs/deeper/x.txt": a("e"),
              "html-guide/markdown/start/a.md": "[x](%s#top)" % a("f"), "html-guide/README.md": a("g"), "html-guide/index.html": '<a href="%s">h</a>' % a("h"), "html-guide/site/a.html": a("made"), "lib/x.py": '"%s"' % a("code"),
              "tests/t.py": '"%s"' % a("test"), ".claude/worktrees/w/README.md": a("copy"),
              "docs/other.md": "\n".join(["(%s)." % a("p"), "see \"%s\";" % a("q"), "%s and `%s`" % (P.ICONS_URL, OURS), "`%s/releases/download/<version>/parseh-<version>.zip`" % G, "%s/releases/download/${TAG}/x.zip" % G, "%s/releases/..." % G, "%s/releases/…" % G,
                                         "%s-fork/issues" % G, "https://example.org/%s" % S, "https://github.com/someone-else/%s/issues" % P.NAME, "%s/issues." % G, W + "downloads/ and " + W])})
    found = release.scan_links(str(t.tmp), P)
    t.eq(sorted(found), sorted([a(x) for x in "abcdefghpq"] + [G + "/issues", W + "downloads/", W]), "read in what people read, and in no code; no pattern, no other place, no promise of a page")
    t.eq((sorted(found[a("a")]), found[a("f")]), (["README.md", "docs/releasing.md"], ["html-guide/markdown/start/a.md"]), "each once, with the files that name it")
    answers = {u: (200, HTML) for u in found if u not in (W, a("e"), G + "/issues")}
    answers[G + "/issues"] = (301, G)
    _got, bad = judged(t, answers)
    links = {r.url: r for r in judged.all if r.label == "link"}
    t.eq((bad, [u for u, r in links.items() if r.failed]), (["link"], [a("e")]), "one nobody answers fails; one that leads to a page does not")
    t.has(" ".join(links[a("e")].notes), "docs/deeper/x.txt", "it says which file names it")
    t.eq([judged.net.whole.count(u) for u in (a("a"), W)], [1, 1], "nothing is asked twice, nor what was asked before")


@test("what the command prints")
def _(t):
    plant(t, {"VERSION": "a9.9.9\n"})

    def run(change=None, **kw):
        net, lines = Net({**well(), **(change or {})}), []
        return release.links(str(t.tmp), TAG, False, net.fetch, P, None, lines.append, 0, **kw), lines, "\n".join(lines), net
    code, lines, text, net = run()
    t.eq((code, "FAIL" in text, "0 failed" in text), (0, False, True), "all well: it says so, and ends well")
    t.eq((P.agent("a9.9.9") in lines[0], set(net.agents), any(TAG in x and "expect" in x.lower() for x in lines[:4])), (True, {P.agent("a9.9.9")}, True), "who asks, this Parseh by its version, and what is expected")
    at = lambda what: next((i for i, x in enumerate(lines) if re.match(r"\s*(ok|info|FAIL)\s+%s\s" % re.escape(what), x)), None)
    i, j = at("guide"), at("icon parseh-192.png")
    t.eq([x in lines[i + n] for n, x in ((0, P.GUIDE_URL), (1, "301 -> " + S), (2, "200 text/html"), (2, "1 redirect"))], [True] * 4, "each step of an address on a line")
    t.eq(["200 image/png" in lines[j + 1], "no redirect" in lines[j + 1]], [True] * 2, "and that there was none")
    t.has(text, re.compile(r"(?m)^\s*info\s+default Pages address"), "what is only told is marked so")
    code, lines, text, _net = run({P.ICONS_URL + "parseh-512.png": (301, AWAY), AWAY: (200, PNG, png(512))})
    t.eq((code, "1 failed" in text, bool(re.search(r"FAIL\s+icon parseh-512.png", lines[-1]))), (1, True, True), "one that fails: it ends badly, and names it again at the end")
    t.has(text, re.compile(r"(?m)^\s*!\s+.*redirect"), "and says why")


@test("the command")
def _(t):
    plant(t, {"VERSION": "a9.9.9\n", "README.md": S + "site/x.html"})

    def main(*args, net=None):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(release, "ROOT", str(t.tmp)), mock.patch.object(release, "PAUSE", 0), mock.patch.object(release, "fetch", (net or Net({})).fetch), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                return release.main(list(args)), out.getvalue(), err.getvalue()
            except SystemExit as e:
                return e.code, out.getvalue(), err.getvalue()
    for tag in ("a0.4.4-rc1", "refs/tags/a0.4.4-rc2", "latest", "release-4"):
        net = Net({})
        code, _out, err = main("links", "--expect", tag, net=net)
        t.eq((code, bool(err.strip()), net.asked), (1, True, []), "what is no release is refused before anything is asked: " + tag)
    t.eq([main("links", "--expect", TAG, net=Net({**well(), **x}))[0] for x in ({}, {S + "site/x.html": (200, HTML)})], [1, 0], "it reads this checkout's documents, and ends as they do")
    t.has(main("--help")[1], "links", "it is among the commands")
    out = main("links", "--help")[1]
    t.eq(["--expect" in out, "--old" in out, "python3 lib/release.py links" in release.__doc__], [True] * 3, "and says what it takes")


@test("what the command leans on")
def _(t):
    codes, own = [f.__code__ for f in vars(release).values() if getattr(f, "__module__", None) == "release" and hasattr(f, "__code__")], {p.stem for p in (ROOT / "lib").glob("*.py")}
    asked = {x.split(".")[0] for c in codes for x in [op.argval for op in dis.get_instructions(c) if op.opname == "IMPORT_NAME"]} | {m.__name__.split(".")[0] for m in vars(release).values() if isinstance(m, type(dis))}
    t.eq((asked & own, asked - own - set(sys.stdlib_module_names)), ({"version", "changelog", "project"}, set()), "a bare Python starts it, as the workflows do")
    here = {p.name: struct.unpack(">II", p.read_bytes()[16:24]) for p in (ROOT / "lib/icons").glob("*.png")}
    t.eq((dict(release.ICON_FILES), here), (ICONS, {n: (k, k) for n, k in ICONS.items()}), "the icons it asks for are those there are, of their size")
    t.eq(set(re.findall(r"((?:parseh|apple)[\w-]*\.png)[\"']", json.dumps(mobile.manifest()) + mobile.app_head())), set(ICONS), "and those a device installs Parseh with")
    t.eq(release.OLD_ACCOUNT, OLD, "the old place it knows")
