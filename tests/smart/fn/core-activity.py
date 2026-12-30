# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT PARSEH IS WORKING ON (lib/activity.py, serve.py's long_work and /__activity): which requests are long work, in whose words, and
what the list says of each while it runs and for a while after.  What a page draws of it: page/core-activity.mjs."""
import io
import json
import os
import re
import shutil
import threading
import time
import types
from functools import partial
from unittest import mock

import activity
import door
from fn import ROOT, test

BOOK = "/books/english/mini-en"
NAMED = "“⁨The Clock and the Wind⁩”"


def shelf(t):
    """A Parseh with the English book on its shelf, and nothing going on."""
    import bookbuild
    import guidebuild
    activity.clear()
    bookbuild.JOBS.clear()
    guidebuild.JOB.clear()
    d = t.door()
    shutil.copytree(ROOT / "tests/fixtures/books/english/mini-en", t.tmp / "root/books/english/mini-en", ignore=shutil.ignore_patterns("reader"))
    d.now = lambda: d.get("/__activity").json
    return d


def the(entries, name):
    return next((e for e in entries if e["id"].startswith(name)), {})


@test("an entry begins, moves on and ends")
def _(t):
    activity.clear()
    tok = activity.begin("upload", "Uploading x.zip", page="/books/", job="abc123", total=1000, stage="receiving")
    pick = lambda e: [e[k] for k in ("id", "kind", "label", "page", "job", "done", "total", "stage")]
    run = lambda: activity.snapshot()["running"]
    t.eq([pick(e) for e in run()], [[tok, "upload", "Uploading x.zip", "/books/", "abc123", None, 1000, "receiving"]], "it is listed as it was said")
    activity.progress(tok, done=400)
    activity.progress(tok, stage="installing")
    t.eq([(e["done"], e["total"], e["stage"]) for e in run()], [(400, 1000, "installing")], "how far it is and what it does are each said alone")
    activity.progress(tok, stage="")
    t.eq(run()[0]["stage"], None, "nothing said is no stage")
    activity.end(tok, ok=True)
    activity.end(tok, ok=False)
    activity.progress(tok, done=5)
    for nothing in (None, "r-nothing"):
        activity.progress(nothing, done=1)
        activity.end(nothing)
    snap = activity.snapshot()
    t.eq((snap["running"], [(e["id"], e["ok"], e["done"]) for e in snap["finished"]]), ([], [(tok, True, 400)]), "ended once it is over, whatever is said of it later")
    t.clock.move(activity.KEEP - 0.5)
    t.eq(len(activity.snapshot()["finished"]), 1, "an ended one is still said for a while")
    t.clock.move(1)
    t.eq(activity.snapshot()["finished"], [], "and then forgotten")


@test("what a page says of itself is not believed")
def _(t):
    t.eq([activity.clean_job(x) for x in ("k3j9-x_Z", "", "a b", "<script>", "x" * 65, None, 7)], ["k3j9-x_Z"] + [None] * 6, "a page's own mark is letters and digits, or nothing")
    for said, page in (("https://10.0.0.2:8765/books/?x=1#top", "/books/?x=1"), ("http://h/studio/doc/abc", "/studio/doc/abc"),
                       ("http://h/books/persian/%D8%A8/reader/?q=//x", "/books/persian/%D8%A8/reader/?q=//x"), (None, None), ("", None), ("javascript:alert(1)", None), ("not a url", None),
                       ("http://a.example//evil.example/phish", None), ("http://h/\\evil.example/phish", None), ("http://h/\t/evil.example/phish", None), ("http://h/books/ x", None), ("http://h/books/\x7f", None)):
        t.eq(activity.clean_page(said), page, "%s from %r" % ("the page kept" if page else "no link", said))
    activity.clear()
    activity.begin("upload", "x", job="<b>")
    t.eq(activity.snapshot()["running"][0]["job"], None, "a mark that is none is not on the list")


@test("a size as a person says it")
def _(t):
    for n, said in ((0, "0 bytes"), (812, "812 bytes"), (812_000, "812 kB"), (2_300_000, "2.3 MB"), (219_000_000, "219 MB"), (4_400_000_000, "4.4 GB")):
        t.eq(activity.size(n), said, said)


@test("what other parts of Parseh are doing is on the same list")
def _(t):
    activity.clear()
    now = time.time()
    a = activity.begin("upload", "a")
    snap = activity.snapshot([activity.entry("build:x", "build", "b", now - 5), activity.entry("lookup:dict:fa", "lookup", "c", now - 4, finished=now - 1, ok=True),
                              activity.entry("old", "lookup", "d", now - 60, finished=now - 50, ok=True)])
    t.eq([e["id"] for e in snap["running"]], ["build:x", a], "the oldest first")
    t.eq([e["id"] for e in snap["finished"]], ["lookup:dict:fa"], "one that ended long ago is not said")


@test("many at once")
def _(t):
    activity.clear()
    toks, both = [], threading.Barrier(16)

    def work():
        both.wait()
        for i in range(50):
            tok = activity.begin("download", "x")
            activity.progress(tok, done=i, total=200)
            toks.append(tok)
            activity.snapshot()
            activity.end(tok)
    for x in [threading.Thread(target=work) for _ in range(16)]:
        x.start()
    t.clock.rest()
    t.eq([len(toks), len(set(toks)), activity.running(), activity.snapshot()["running"]], [800, 800, 0, []], "each has a name of its own, and none is left running")


YT, ST, DK, NARRATION = "/youtube", "/studio", "/exercises", BOOK + "/reader/__narration/"
LONG = {
    "backup": ["GET /books/__backup", "GET /youtube/api/backup", "GET /studio/api/export", "GET /exercises/api/backup", "GET %s/notes/api/export" % BOOK, "GET /youtube/v/abc/notes/api/export"],
    "download": ["GET %s/__download" % BOOK, "GET /books/mini-en/__download", "GET %sexport" % NARRATION, "GET /youtube/v/abc/__download", "POST /studio/api/download",
                 "GET /studio/download/note-abc123/zip", "GET /studio/download/note-abc123/pdf", "GET /studio/download/note-abc123/html", "GET /exercises/api/decks/italian/casa/export",
                 "POST /exercises/api/decks/italian/casa/export-html"],
    "build": ["GET /anki/build/italian/casa.apkg", "GET /anki/build/casa.apkg", "POST /books/__empty", "POST %s/__append" % BOOK],
    "upload": ["POST /books/__upload", "POST /youtube/api/upload", "POST /anki/sync/upload", "POST /studio/api/docs/zip", "POST /exercises/api/import", "POST %s/notes/api/docs/zip" % BOOK],
    "restore": ["POST /books/__restore", "POST /youtube/api/restore", "POST /studio/api/library/zip", "POST /exercises/api/restore", "POST %s/notes/api/library/zip" % BOOK,
                "POST /youtube/v/abc/notes/api/library/zip"],
    "install": ["POST /youtube/api/local", "POST /youtube/api/add", "POST /anki/sync/run", "POST /anki/sync/bootstrap"],
    "compile": ["POST /youtube/api/prepare", "POST /studio/api/docs/note-abc123/build"],
    "narration": ["POST %s%s" % (NARRATION, w) for w in ("audio", "import", "align", "spread", "region", "remove", "restore", "transcript")] + ["POST %s/reader/__save/subtimes.json" % BOOK]}
# (a build, a transcription and a dictionary are jobs of their own: they are merged in, below)
SHORT = ["GET /", "GET /__activity", "POST /__shutdown", "GET /lib/parseh.js", "GET /lib/activity.js", "GET /books/", "GET %s/reader/" % BOOK, "GET %sstatus" % NARRATION,
         "GET %s/__build/status" % BOOK, "POST %s/__build" % BOOK, "POST %s/reader/__edit/chunk" % BOOK, "POST %s/reader/__save/review-corrections.json" % BOOK,
         "GET %s/audio/part1.mp3" % BOOK, "GET /youtube/", "GET /youtube/v/abc/", "GET /youtube/videos/english/abc/media.mp4", "POST /youtube/api/edit", "POST /anki/cards",
         "POST /youtube/api/transcribe/start", "POST /youtube/api/transcribe/audio", "POST /youtube/api/transcribe/status", "GET /studio/", "GET /studio/download/note-abc123/md",
         "PUT /studio/api/docs/note-abc123", "GET /exercises/", "POST /exercises/api/decks/italian/casa/review", "POST /lookup/api/getdict", "GET /clips/"]


@test("which requests are long work")
def _(t):
    import serve
    kind = lambda x, n=10: (serve.long_work(*x.split(" "), {}, n) or [None])[0]
    for k, doors in LONG.items():
        t.eq({x: kind(x) for x in doors}, {x: k for x in doors}, "each is on the list as a %s" % k)
    t.eq({x: kind(x) for x in SHORT}, {x: None for x in SHORT}, "what is answered at once is not")
    small = ["POST /studio/api/docs/note-abc123/images", "POST /studio/api/docs/note-abc123/audio", "POST /exercises/api/decks/italian/casa/audio", "POST /studio/api/docs"]
    t.eq([[kind(x, 200_000), kind(x, serve.BIG_BODY + 1)] for x in small], [[None, "upload"]] * 4, "a picture or a recording is, when it is big")


@test("what long work is called")
def _(t):
    import serve
    say = lambda x, q=None, n=10: serve.long_work(*x.split(" "), q or {}, n)
    _k, label, after = say("POST /books/__upload", {"name": ["momotaro-book.zip"]}, 219_000_000)
    t.has(label, re.compile(r"momotaro-book\.zip.*\(219 MB\)"), "an upload: its file and its size")
    t.eq(after, "installing", "and what is done with it once it is in")
    t.has(say("GET /books/nowhere/x/__download", {"audio": ["full"]})[1], "(all of it)", "a download: how much of the book")
    t.lacks(say("POST /books/__restore", {"name": ["../../etc/passwd"]})[1], "..", "a file's name is a name, not a way to it")
    d = shelf(t)
    book = t.tmp / "root/books/persian/boof"
    book.mkdir(parents=True)
    (book / "book.json").write_text(json.dumps({"slug": "boof", "language": "fa", "title": "بوف کور"}), encoding="utf-8")
    t.has(d.serve.long_work("GET", "/books/persian/boof/__download", {}, 0)[1], "“⁨بوف کور⁩”", "a title that runs the other way is kept from turning the sentence round")
    asked = []
    with mock.patch.object(d.serve, "_video_named", lambda v: asked.append(v) or "V"), mock.patch.object(d.serve, "_book_named", lambda p: asked.append(p) or "B"):
        for path in ("/youtube/v/abc/notes/static/app.js", "/youtube/v/abc/notes/doc/x/edit", BOOK + "/notes/static/app.css", BOOK + "/notes/api/docs"):
            d.serve.long_work("GET", path, {}, 0)
        t.eq(asked, [], "a note's page and scripts never make Parseh look the book or the video up")
        t.eq((say("GET /youtube/v/abc/notes/api/export")[1], asked), ("Packing the backup of the notes on V", ["abc"]), "its backup does, once, and names the video")
        t.has(say("POST %s/notes/api/library/zip" % BOOK, {"name": ["b.zip"]})[1], "the notes on B", "a backup of a book's notes names the book")


@test("the list, asked with nothing going on")
def _(t):
    d = shelf(t)
    r = d.get("/__activity")
    t.eq([r.json["running"], r.json["finished"], r.json["ok"], isinstance(r.json["now"], float), r.headers["cache-control"]], [[], [], True, True, "no-store"], "empty, with the server's hour, and never kept by a browser")
    t.eq(d.post("/__activity").status, 405, "it is only read")


@test("a download is on it while it is packed")
def _(t):
    d, seen = shelf(t), []
    real = d.serve.bundle.pack_book

    def packed(*a, **k):
        seen.append(d.now()["running"])
        return real(*a, **k)
    with mock.patch.object(d.serve.bundle, "pack_book", packed):
        r = d.get(BOOK + "/__download?audio=text&job=tok42", headers={"Referer": "http://127.0.0.1%s/reader/" % BOOK})
    t.eq([[e[k] for k in ("kind", "label", "job", "page")] for e in seen[0]], [["download", "Packing %s to download (the text alone)" % NAMED, "tok42", BOOK + "/reader/"]],
         "with the book's title, the page's own mark and the page it came from")
    t.eq((r.status, r.headers["content-type"]), (200, "application/zip"), "the browser gets the zip")
    j = d.now()
    t.eq((j["running"], [(e["job"], e["ok"]) for e in j["finished"]]), ([], [("tok42", True)]), "and the answer written, it is over")


@test("an upload is on it while it arrives")
def _(t):
    d, seen = shelf(t), []
    body = b"x" * 3_000_000
    head = "POST /books/__upload?name=big-book.zip&job=up1 HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nConnection: close\r\nContent-Type: application/zip\r\nContent-Length: %d\r\n\r\n" % (door.PORT, len(body))

    class Slow(io.BytesIO):                              # looked at each time more of it is asked for
        def read(self, *a):
            seen.append(d.now()["running"])
            return super().read(*a)
    wire = types.SimpleNamespace(**{k: getattr(door._Wire(b""), k) for k in ("settimeout", "setsockopt", "gettimeout")})
    wire.heard, wire.sendall = bytearray(), lambda data: wire.heard.extend(data)
    wire.makefile = lambda *_a, **_k: Slow(head.encode() + body)
    with mock.patch.object(d.serve, "MAX_BODY", 1000), mock.patch.object(d.serve.sys, "stderr", io.StringIO()):
        d.serve.Handler(wire, ("127.0.0.1", 50000), door._Nobody())
    first, later = seen[0][0], [e[0]["done"] for e in seen if e and e[0]["done"]]
    t.eq([first[k] for k in ("kind", "job", "total", "stage")], ["upload", "up1", 3_000_000, "receiving"], "before the first of its bytes")
    t.has(first["label"], re.compile(r"big-book\.zip.*\(3\.0 MB\)"), "with its name and size")
    t.eq(later[:2], [1 << 20, 2 << 20], "and it counts what has come")
    t.eq(door.Answer(bytes(wire.heard)).status, 400, "it is no book, and is refused")
    t.eq([(e["ok"], e["done"], e["stage"]) for e in d.now()["finished"]], [(False, 3_000_000, "installing")], "every byte counted, and a refusal is no success")


@test("work that failed, said in a good answer")
def _(t):
    d, answers = shelf(t), iter([{"ok": False, "error": "spread failed"}, {"ok": True}])
    with mock.patch.object(d.serve.Handler, "_narration_spread", lambda h: h.send_json(next(answers))):
        got = [d.post(NARRATION + "spread").status for _ in range(2)]
    fin = d.now()["finished"]
    t.eq((got, [(e["kind"], e["ok"]) for e in fin]), ([200, 200], [("narration", False), ("narration", True)]), "the one that failed is not said to be done")
    t.has(fin[0]["label"], NAMED, "and names its book")


@test("a short request is never on it")
def _(t):
    d = shelf(t)
    with mock.patch.object(activity, "begin", wraps=activity.begin) as begin:
        for path in ("/", "/lib/langs.css", NARRATION + "status", "/__activity", "/studio/api/tags"):
            d.get(path)
        d.post(BOOK + "/reader/__edit/meta")
        t.eq(begin.call_count, 0, "a page, a style, a status, an edit")
        d.get("/books/__backup")
        t.eq(begin.call_count, 1, "a backup is")
    t.eq([e["label"] for e in d.now()["finished"]], ["Packing the backup of every book"], "in words")


@test("a book's build is on it")
def _(t):
    import bookbuild
    d, go = shelf(t), threading.Event()
    ask = lambda what: d.post(BOOK + "/__build", {"what": what})
    runner = lambda _cmd, say: (say("lualatex, pass 1"), go.wait(), 0)[-1]
    with mock.patch.object(bookbuild, "start", partial(bookbuild.start, runner=runner)):
        first = ask("pdf")
        t.clock.rest()
        name = first.json["activity"]
        e = the(d.now()["running"], name)
        t.eq([e.get(k) for k in ("kind", "label", "stage", "page")], ["build", "Building the PDF of " + NAMED, "lualatex, pass 1", "/books/"], "with its title and what it is doing")
        again = ask("html")
        t.eq((again.status, again.json["activity"]), (409, name), "asked again while it runs, the page is told which one to follow")
        go.set()
        t.clock.rest()
        t.eq([(e["id"], e["ok"]) for e in d.now()["finished"]], [(name, True)], "it ends as done")
        t.clock.move(1)
        second = ask("html")
        t.clock.rest()
    t.ok(second.json["activity"] != name, "the next build of the book is another", second.json)
    t.has(the(d.now()["finished"], second.json["activity"]).get("label", ""), "Rebuilding the reader of", "said in its own words")
    t.clock.move(activity.KEEP + 1)
    t.eq(d.now()["finished"], [], "and both are forgotten after a while")


@test("the guide's compile is on it")
def _(t):
    import guidebuild
    d, go, ends = shelf(t), threading.Event(), iter([0, 1])
    with mock.patch.object(guidebuild, "start", partial(guidebuild.start, runner=lambda _cmd, say: (say("reading markdown/"), go.wait(), next(ends))[-1])):
        first = d.post("/guide/__compile")
        t.clock.rest()
        name = first.json["activity"]
        e = the(d.now()["running"], name)
        t.eq([e.get(k) for k in ("kind", "label", "stage", "page")], ["compile", "Compiling the guide", "reading markdown/", "/guide/"], "with what it is doing")
        again = d.post("/guide/__compile").json
        t.eq([first.json["started"], again["started"], again["activity"]], [True, False, name], "asked again, the one that runs is the one to follow")
        go.set()
        t.clock.rest()
        t.eq([(e["id"], e["ok"]) for e in d.now()["finished"]], [(name, True)], "it ends as done")
        t.clock.move(1)
        second = d.post("/guide/__compile").json["activity"]
        t.clock.rest()
    t.eq((second != name, [(e["id"], e["ok"]) for e in d.now()["finished"]]), (True, [(second, False)]), "the next is another, and one that failed is not said to be done")
    t.clock.move(activity.KEEP + 1)
    t.eq(d.now()["finished"], [], "and it is forgotten after a while")


@test("what is fetched for reading is on it")
def _(t):
    d, now = shelf(t), time.time()
    job = lambda running=True, **k: dict({"running": running, "say": "reading the dump", "error": "", "started": now}, **k)
    with mock.patch.dict(d.serve.DICT_JOBS, {"fa": job(), "it": job(False, started=now - 60, finished=now - 1), "ja": {"running": False, "say": "done", "error": ""}}, clear=True), \
            mock.patch.dict(d.serve.MT_JOBS, {"fa-en": job(say="")}, clear=True), mock.patch.dict(d.serve.SYN_JOB, job(), clear=True):
        j = d.now()
    e = the(j["running"], "lookup:dict:fa")
    t.eq([e.get(k) for k in ("label", "stage", "page")], ["Getting the Persian dictionary", "reading the dump", "/settings/reading-help/"], "a dictionary, with its language")
    t.eq([the(j["running"], x).get("label") for x in ("lookup:model:fa-en", "lookup:synonyms:")], ["Getting the Persian–English translation model", "Getting the synonym table"], "a translator and the synonyms")
    t.eq([e["id"].split("@")[0] for e in j["finished"]], ["lookup:dict:it"], "one that has just ended, and none from before Parseh started")


@test("a transcription is on it")
def _(t):
    import sttjobs
    d, now, token = shelf(t), time.time(), "SECRETtoken12345"

    def seen(state, kind="youtube", **k):
        job = dict({"id": token, "kind": kind, "state": state, "created": now - 30, "finished": None, "model": "large-v3-turbo", "hint": 600.0, "have": 16000 * 2, "fell_back": False,
                    "device": "cpu", "device_name": "", "total": 100.0, "done": 39.0, "facts": None, "error": None}, **k)
        with mock.patch.dict(sttjobs.JOBS, {token: job}, clear=True):
            return d.now()
    j = seen("receiving")
    t.eq([[e[k] for k in ("kind", "label", "page", "stage", "job")] for e in j["running"]], [["narration", "Transcribing a YouTube video", "/youtube/add/", "Recording 0:02 / 10:00…", None]], "while it records, how much")
    t.lacks(json.dumps(j), token, "and its key, which opens it, is told to no page")
    t.eq([[e["label"], e["stage"]] for e in seen("transcribing", "film")["running"]], [["Transcribing a film on this machine", "Transcribing on CPU… 39%"]], "while it transcribes, how far")
    j = seen("done", "film", finished=now - 1, facts={"captions": 426}, done=100.0)
    t.eq((j["running"], [e["ok"] for e in j["finished"]]), ([], [True]), "and it ends as done")
    t.eq(seen("failed", finished=now - activity.KEEP - 5, error={"code": "failed", "say": "Transcription failed."})["finished"], [], "one that ended long ago is not said")


# the pages with no list: one that is answered where there is nothing to work on; a note, which opens over a reader that has
# it; and the two that are one file for a website, with no server behind them
NO_LIST = ("404.html", "note.html", "export_doc.html", "export_deck.html")


@test("which pages have the list")
def _(t):
    pages = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "markdown/app/templates").glob("*.html"))}
    has = [n for n, html in pages.items() if '<script src="/lib/activity.js" async></script>' in html]
    t.eq(has, [n for n in pages if n not in NO_LIST], "every page of the studio and of the exercises but four")
    # (an inline script's body is no tag: the app's own tags are words in it, written only in the app)
    outside = lambda html: re.findall(r'<script[^>]*\ssrc="([^"]+)"', re.sub(r"(<script(?![^>]*\ssrc=)[^>]*>).*?(</script>)", r"\1\2", html, flags=re.S))
    t.eq({n: outside(pages[n]) for n in NO_LIST[1:]}, {n: [] for n in NO_LIST[1:]}, "a note and the pages for a website fetch no script at all")


@test("the page zoom is on every page but those that travel")
def _(t):
    d = t.door()
    t.eq(d.get("/lib/pagezoom.js").status, 200, "it is served")
    import offline
    t.has(offline.SHARED, "/lib/pagezoom.js", "and kept with a page kept on a device")
    has = [p.name for p in sorted((ROOT / "markdown/app/templates").glob("*.html")) if '<script src="/lib/pagezoom.js"></script>' in p.read_text(encoding="utf-8")]
    t.eq(has, sorted(p.name for p in (ROOT / "markdown/app/templates").glob("*.html") if p.name not in NO_LIST), "every page of the studio and of the exercises but four")
    t.eq([p.name for p in (ROOT / "html-guide").glob("*.html") if "pagezoom" in p.read_text(encoding="utf-8")], [], "the guide has none")


FOLLOWED = [x[4:] for x in LONG["backup"][:1] + LONG["backup"][1:] + LONG["download"] + LONG["build"][:1] if x.startswith("GET ") and x != "GET /books/mini-en/__download"] + ["/settings/api/backups/everything"]


@test("a download a page follows is one the server lists, and the worker leaves it alone")
def _(t):
    import serve
    said = lambda f, name: re.compile(re.search(r"%s = /(.+)/;" % name, (ROOT / "lib" / f).read_text(encoding="utf-8")).group(1).replace("\\/", "/"))
    page, worker = said("activity.js", "var DOWNLOAD"), said("sw.js", "const MADE_ON_DEMAND")
    t.eq({p: [bool(page.search(p)), bool(serve.long_work("GET", p, {}, 0)), bool(worker.search(p))] for p in FOLLOWED}, {p: [True] * 3 for p in FOLLOWED}, "each address: the page follows it, the server lists it, the worker lets it by")
    t.eq([p for p in ("/studio/download/note-abc123/md", BOOK + "/reader/") if page.search(p)], [], "a small file and a page are not followed")
    t.eq([p for p in ["/settings/api/backups/settings", BOOK + "/notes/download/note-abc123/html"] + ["/studio/download/note-abc123/" + k for k in ("md", "tex", "pdf", "zip", "html")] if not worker.search(p)], [],
         "every kind of a document's download is left to the browser")
    t.eq([p for p in ("/studio/doc/note-abc123", "/studio/api/docs", BOOK + "/reader/", "/exercises/api/decks/italian/casa", "/studio/static/app.js", BOOK + "/audio/part1.mp3", "/studio/download/") if worker.search(p)], [],
         "a page, a list and a kept file are the worker's")
