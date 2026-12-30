# SPDX-License-Identifier: GPL-3.0-or-later
"""REVIEW LATER ON THE COMPUTER: the flags kept (lib/later.py, in lib/prefs.py's file), their door /__later, the files other apps send, the hub's door,
and the flags going from one computer to another."""
import hashlib
import json
import math
import os
import re
import sys
import threading
import urllib.parse
from unittest.mock import patch

from fn import ROOT, test
from scene import LOADED

A = LOADED["app"]
BOOK, OTHER, VIDEO = "/books/english/mini-en/reader/", "/books/persian/mini-fa/reader/", "street-market-a1b2c3"
FIX = ROOT / "tests/fixtures/later-exchange"
SAMPLE = (FIX / "sample.parseh-later.json").read_bytes()
SRC = {"id": "org.example.reader", "name": "Example Reader", "link": "https://example.org/reader"}
q = lambda s: urllib.parse.quote(s, safe="")     # noqa: E731


def store(t):
    d = A.door(t)
    import later
    import prefs
    return d, later, prefs


def file(prefs):
    return json.loads(open(prefs.STORE, encoding="utf-8").read())


def flag(n, at=None, ref=BOOK, **more):
    import time
    r = {"id": "later:book:%s:1.%d-1ac09deff425:%d:h%d" % (ref, n, n, n), "kind": "book", "ref": ref, "lang": "en", "glossLang": "fa", "title": "Mini", "at": time.time() if at is None else at,
         "by": "Linux computer", "where": {"sub": "1.%d-1ac09deff425" % n, "k": n, "para": "1:%d" % n, "label": "1.%d" % n, "chapter": "Chapter 1", "t": None}, "text": "wound the clock %d" % n,
         "en": "bound the watch", "sentence": "He wound the clock."}
    return dict(r, **more)


def film(j=0, start=2.0, at=0.0):
    return {"id": "later:video:%s:%s:%d:h%d" % (VIDEO, start, j, j), "kind": "video", "ref": VIDEO, "lang": "en", "glossLang": "fa", "title": "Street market", "at": at,
            "where": {"start": start, "j": j, "text": "The market opens early."}, "text": "opens early"}


add = lambda r, **more: {"op": "add", "record": dict(r, **more)}     # noqa: E731
off = lambda r, at: {"op": "remove", "id": r["id"], "at": at}     # noqa: E731


def why(fn, *a):
    try:
        fn(*a)
    except ValueError as e:
        return str(e)
    return ""


# ---------------------------------------------------------------- the flags
@test("review later: flags, removals and the newest change")
def _(t):
    _, later, prefs = store(t)
    T = t.clock.now() - 7200
    r = flag(1, T + 100)
    t.eq([later.apply_ops([add(r)])[k] for k in ("added", "removed", "live")], [1, 0, 1], "one is added")
    t.eq([(x["id"], x["text"], x["where"]["label"]) for x in later.all_of()], [(r["id"], "wound the clock 1", "1.1")], "and listed, with its place")
    was = os.stat(prefs.STORE).st_mtime_ns
    t.eq([later.apply_ops([add(r)])[k] for k in ("added", "ignored")] + [os.stat(prefs.STORE).st_mtime_ns == was], [0, 1, True], "told twice, nothing is written")
    later.apply_ops([add(r, at=T + 50, en="older")])
    t.eq(later.all_of()[0]["en"], "bound the watch", "an older telling of it changes nothing")
    t.eq([later.apply_ops([off(r, T + 90)])["removed"], len(later.all_of())], [0, 1], "nor does a removal older than it")
    later.apply_ops([off(r, T + 110)])
    gone = {"id": r["id"], "gone": T + 110, "kind": "book", "ref": BOOK}
    t.eq([later.all_of(), later.counts()["total"], later.all_of(tombstones=True), later.all_of(OTHER, tombstones=True)], [[], 0, [gone], []], "removed: gone from the list, told as removed to who asks")
    for at, n, what in ((105, 0, "a device that was away sends it as old as it was: it stays removed"), (110, 0, "as old as the removal: the removal wins"), (120, 1, "flagged again after: it is back")):
        later.apply_ops([add(r, at=T + at)])
        t.eq(len(later.all_of()), n, what)
    later.apply_ops([off(flag(5), T + 110)])
    later.apply_ops([add(flag(5, T + 100))])
    t.eq(len(later.all_of()), 1, "a removal heard of before its flag keeps the late flag out")


@test("review later: two devices, the oldest go")
def _(t):
    _, later, prefs = store(t)
    T = t.clock.now() - 7200
    one = flag(1, T)
    later.apply_ops([add(one, by="phone", at=T + 101), add(flag(2, T))], "phone")
    later.apply_ops([add(one, by="computer", at=T + 102), add(flag(3, T))], "computer")
    t.eq([(x["where"]["k"], x["by"]) for x in later.all_of() if x["where"]["k"] == 1], [(1, "computer")], "a chunk flagged on two devices is one flag, the newest telling of it")
    t.eq(len(later.all_of()), 3, "and each has the other's")
    doc = file(prefs)
    doc["something_new"] = {"a": 1}
    doc["later"]["items"].update({"later:book:x": {"future": "shape"}, "junk": 5})
    prefs._write(doc)
    later.apply_ops([add(flag(4, T))])
    prefs.set_settings({"bk_rate": {"v": "1.5", "at": T}}, "x")
    prefs.set_place(BOOK, 3, "1.3", 10, "x")
    doc = file(prefs)
    t.eq([doc["something_new"], doc["later"]["items"]["junk"], doc["settings"]["bk_rate"]["v"], len(later.all_of()), later.counts()["total"]], [{"a": 1}, 5, "1.5", 4, 4], "what this Parseh cannot read is kept and not shown, and the file's other writers leave the flags alone")
    now = t.clock.now()
    old, young = flag(21, 1.0), flag(22, 1.0)
    later.apply_ops([off(old, now - 91 * 86400), off(young, now - 89 * 86400)])
    t.eq([old["id"] in file(prefs)["later"]["items"], young["id"] in file(prefs)["later"]["items"]], [False, True], "a removal is remembered 90 days")
    t.clock.move(2 * 86400)
    later.apply_ops([add(flag(6))])
    t.eq(young["id"] in file(prefs)["later"]["items"], False, "and no longer")
    t.eq(later.MAX_LIVE, 5000, "five thousand flags are kept")
    with patch.object(later, "MAX_LIVE", 12):
        later.apply_ops([add(flag(n, 1000.0 + n)) for n in range(30, 60)])
        kept = sorted(x["at"] for x in later.all_of())
        t.eq([len(kept), 1030.0 in kept, 1059.0 in kept], [12, False, True], "past that the oldest go")
    with patch.object(later, "MAX_TOMBS", 5):
        later.apply_ops([off(flag(n), t.clock.now() - 100 + n) for n in range(70, 79)])
        t.eq(len([x for x in later.all_of(tombstones=True) if "gone" in x]), 5, "and the oldest removals")


@test("review later: what a flag may hold")
def _(t):
    _, later, prefs = store(t)
    now = t.clock.now()
    r = flag(1, now + 1e9, text="x" * 900, kana="k" * 900, tr="t" * 900, en="e" * 900, voc="v" * 1500, sentence="s" * 1200, title="T" * 900, by="b" * 200)
    r["where"].update(label="L" * 200, chapter="C" * 500, k=10 ** 9, t=math.inf)
    later.apply_ops([add(r)])
    g = later.all_of()[0]
    t.eq([len(g[k]) for k in ("text", "kana", "tr", "en", "voc", "sentence", "title", "by")] + [len(g["where"]["label"]), len(g["where"]["chapter"])], [600, 600, 600, 600, 1200, 800, 600, 60, 80, 300], "each text is cut at its length")
    t.eq([g["at"] <= now + 61, g["where"]["k"], g["where"]["t"]], [True, 100000, None], "a clock set wrong is at most a minute ahead, and no number is endless")
    later.apply_ops([add(flag(2, now + 5, text="  the \t clock\n\x00 wound  ", voc="one  line\r\n\r\ntwo\x07 lines", tr="a\nb")), add(film(1, 12.5, now + 6), lang="not a language!")])
    g = {x["where"].get("k", x["where"].get("j")): x for x in later.all_of() if x["at"] > now + 4 and x["at"] < now + 7}
    t.eq([g[2][k] for k in ("text", "voc", "tr")], ["the clock wound", "one line\ntwo lines", "a b"], "its text in one piece, the vocabulary in its lines")
    t.eq([g[1]["where"], g[1]["lang"]], [{"start": 12.5, "j": 1, "text": "The market opens early."}, ""], "a video's has its caption, and a language that is none is none")
    ref = "/texts/persian/0a1b2c3d4e5f/"
    text = {"id": "later:text:%s:%s:2:k1" % (ref, "a" * 20), "kind": "text", "ref": ref, "lang": "fa", "title": "سلام", "at": now, "where": {"h": "a" * 20, "j": 2}, "text": "به بازار"}
    later.apply_ops([add(text), add(text, id="later:text:%s:x:0:k2" % ref, where={"h": "not a hash", "j": 0})])
    t.eq(sorted(x["where"]["h"] for x in later.all_of(ref)), ["", "a" * 20], "a text's has its sentence")
    for bad in ("/texts/persian/0a1b/", "/texts/Persian/0a1b2c3d4e5f/", OTHER):
        t.ok(why(later.clean_record, dict(text, ref=bad, id="later:text:%s:x:0:k" % bad)), "%s is no text" % bad)
    later.apply_ops([{"op": "add", "record": flag(8, "yesterday")}, off(flag(9), math.nan)])
    items = file(prefs)["later"]["items"]
    t.eq([abs(items[flag(8)["id"]]["at"] - now) < 5, abs(items[flag(9)["id"]]["gone"] - now) < 5], [True, True], "a time that is no number is now")
    t.eq([later.check_ref(BOOK), later.check_ref(VIDEO)], [BOOK, VIDEO], "a book's place and a video's")
    t.all([None, "", 5, "/books/x", "a b", "../x", BOOK[:-1]], lambda x: why(later.check_ref, x), "and nothing else is one")


@test("review later: a refusal says which and why, and nothing is applied")
def _(t):
    _, later, prefs = store(t)
    later.apply_ops([add(flag(7))])
    before, g, v = file(prefs), flag(1), film(1)
    gid = g["id"]
    for ops, words in (({"op": "add"}, "list of changes"), ("add", "list of changes"), (None, "list of changes"), ([5], "change 1: a change is an object"), ([{"op": "frobnicate"}], "'add' or 'remove'"), ([{}], "'add' or 'remove'"),
                       ([off(flag(n), 1) for n in range(later.MAX_OPS + 1)], "1001 changes at once"), ([add(g), add(flag(2), kind="movie")], "change 2: a flag's kind"), ([add(g, ref="/etc/passwd")], "a book's reader path"),
                       ([add(g, ref=BOOK + "../../x/reader/")], "a book's reader path"), ([add(g, ref="/books/english/mini-en/")], "a book's reader path"), ([add(g, kind="video")], "a book's reader path"),
                       ([add(g, text="")], "chunk's text"), ([add(g, text="   \n")], "chunk's text"), ([add(g, text=None)], "chunk's text"), ([add(g, id="x" * 301)], "not a flag's id"), ([add(g, id="book:1")], "not a flag's id"),
                       ([add(g, id=gid + " space")], "not a flag's id"), ([add(g, id=flag(1, ref=OTHER)["id"])], "another place"), ([add(g, id=5)], "not a flag's id"), ([{"op": "add", "record": "a flag"}], "a flag is an object"),
                       ([{"op": "add"}], "a flag is an object"), ([add(v, ref="../x")], "a video's id"), ([add(v, ref=BOOK)], "none of them"), ([{"op": "remove"}], "not a flag's id"),
                       ([{"op": "remove", "id": "later:book:nowhere:1:0:h"}], "not a flag's id"), ([{"op": "remove", "id": ["a"]}], "not a flag's id")):
        said = why(later.apply_ops, ops)
        t.eq([words in said, file(prefs) == before], [True, True], "%s: %s" % (words, str(ops)[:60]))


@test("review later: several pages writing at once lose nothing")
def _(t):
    _, later, prefs = store(t)
    errors, gate, T = [], threading.Barrier(8), t.clock.now()

    def one(k):
        gate.wait()
        try:
            for i in range(30):
                if i % 3 == 0:
                    prefs.set_settings({"bk_rate": {"v": str(i), "at": T + i}}, "dev%d" % k)
                elif i % 3 == 1:
                    prefs.set_place("/books/english/b%d/reader/" % k, i, "label %d" % i, 10, "dev%d" % k, T + i)
                else:
                    later.apply_ops([add(flag(i + 100 * k, T + i))], "dev%d" % k)
        except Exception as e:                              # noqa: BLE001 -- what is counted
            errors.append(repr(e))
    all_ = [threading.Thread(target=one, args=(k,)) for k in range(8)]
    [x.start() for x in all_]
    [x.join() for x in all_]
    t.eq([errors, len(later.all_of()), len(prefs.places()), prefs.settings()["bk_rate"]["v"]], [[], 80, 8, "27"], "eight at a time, places, speeds and flags: every one is there")
    t.eq([n for n in os.listdir(os.path.dirname(prefs.STORE)) if n.startswith("prefs")], ["prefs.json"], "and nothing is left beside the file")


# ---------------------------------------------------------------- the door
@test("review later: the door")
def _(t):
    d, later, prefs = store(t)
    T = t.clock.now() - 600
    ops = lambda *o, **k: d.post("/__later", {"by": "Linux computer", "ops": list(o)}, **k)     # noqa: E731
    r = ops(add(flag(1, T, title="Mini")), add(flag(2, T + 9)), add(flag(1, T + 5, ref=OTHER, lang="fa", title="Persian one")), add(film(0, at=T + 7))).json
    t.eq([r["ok"], r["added"], r["live"]], [True, 4, 4], "flags go in")
    got = d.get("/__later?ref=" + q(BOOK)).json
    t.eq([got["ok"], got["ref"], [x["where"]["k"] for x in got["items"]], abs(got["now"] - t.clock.now()) < 5], [True, BOOK, [2, 1], True], "a book's come out, the newest first, with the computer's own time")
    t.eq([len(d.get("/__later?ref=" + VIDEO).json["items"]), len(d.get("/__later?all=1").json["items"])], [1, 4], "a video's, and all of them")
    c = d.get("/__later?counts=1").json
    t.eq([c["total"], [(x["ref"], x["n"], x["kind"], x["title"], x["lang"]) for x in c["counts"]]], [4, [(BOOK, 2, "book", "Mini", "en"), (VIDEO, 1, "video", "Street market", "en"), (OTHER, 1, "book", "Persian one", "fa")]], "and how many each has")
    ops(off(flag(1), T + 10))
    t.eq([len(d.get("/__later?ref=%s" % q(BOOK)).json["items"]), [x["id"] for x in d.get("/__later?ref=%s&tomb=1" % q(BOOK)).json["items"] if "gone" in x]], [1, [flag(1)["id"]]], "a removal is told to who asks for removals")
    t.eq(sorted(d.get("/__prefs").json), ["ok", "places", "settings"], "the flags are on no other door")
    before = file(prefs)
    for body, words in (({"by": "x", "ops": "add"}, "list of changes"), ({"by": "x"}, "list of changes"), ({"ops": [add(flag(1), text="")]}, "chunk's text"), (b"[1, 2]", ""), (b"not json", "JSON")):
        a = d.post("/__later", body)
        t.eq([a.status, a.json["ok"], words in a.json["error"]], [400, False, True], "%s: refused in words" % str(body)[:40])
    for path, words in (("/__later", "?ref="), ("/__later?ref=../x", "book's reader path"), ("/__later?ref=%2Fetc%2Fpasswd", "book's reader path"), ("/__later?ref=a%20b", "book's reader path")):
        a = d.get(path)
        t.eq([a.status, words in a.json["error"]], [400, True], path + ": refused in words")
    t.eq([d.ask(v, "/__later", {}).status for v in ("PUT", "PATCH", "DELETE")], [405] * 3, "nothing else is done here")
    with patch.object(later, "apply_ops", side_effect=OSError("no space left")):
        a = ops(add(flag(3)))
        t.eq([a.status, "no space left" in a.json["error"]], [500, True], "a full disk is not a bad request: the page keeps what it holds")
    for h in ({"Sec-Fetch-Site": "cross-site", "Origin": "https://evil.example"}, {"Sec-Fetch-Site": "same-site", "Origin": "http://127.0.0.1:1"}):
        for path, data in (("/__later", {"ops": [add(flag(3))]}), ("/__later/receive", SAMPLE)):
            a = d.post(path, data, headers=h)
            t.eq([a.status, "only Parseh's own pages may change anything" in a.json["error"]], [403, True], "%s, from %s: refused" % (path, h["Origin"]))
    import network
    with patch.object(network, "needs_code", lambda *a, **k: True), patch.object(network, "let_in", lambda *a, **k: False):
        t.eq([ops(add(flag(3))).status, d.get("/__later?counts=1").status, d.post("/__later/receive", SAMPLE, headers={"Content-Type": later.MIME}).status], [403] * 3, "and a device not let in")
    t.eq(file(prefs), before, "none of it changed anything")


@test("review later: the hub's door, the page, the scripts")
def _(t):
    d, later, prefs = store(t)
    from hubcounts import filled
    tags = lambda: [(c.split(), json.loads(n.replace("&quot;", '"')), s) for c, n, s in re.findall(r'<span class="(tag[^"]*)" data-count-kind="later" data-counts="([^"]*)">([^<]*)</span>', filled(d.get("/").text, d.get("/__hub/counts").json))]     # noqa: E731
    t.eq([(n["all"], s) for _c, n, s in tags()], [("nothing marked yet",) * 2] * 2, "nothing flagged: the hub says so in both layouts")
    d.post("/__later", {"ops": [add(flag(1)), add(flag(2)), add(flag(1, ref=OTHER, lang="fa")), add(film(at=t.clock.now()))]})
    t.eq([("on" in c, s, n["all"], n["en"], n["fa"], n["it"]) for c, n, s in tags()], [(True, "4 chunks", "4 chunks", "3 chunks", "1 chunk", "nothing marked yet")] * 2, "four: counted, and under each language its own")
    for path in ("/later", "/later/index.html"):
        a = d.get(path)
        t.eq([a.status, a.headers.get("location")], [302, "/later/"], path + " goes to the page's one address")
    t.eq([d.get("/later/").status, d.post("/later/").status], [200, 405], "which is read, not written to")
    import offline
    shell = offline.shell()
    t.ok("/later/" in shell["pages"], "a device keeps the page")
    for n in ("later.js", "later.css", "later-reader.js", "later-cards.js"):
        t.eq([d.get("/lib/" + n).body == (ROOT / "lib" / n).read_bytes(), "/lib/" + n in shell["files"]], [True, True], n + " is handed out, and kept by a device")


# ---------------------------------------------------------------- a file from another app
def sent(entries=None, **top):
    return json.dumps(dict({"format": "parseh-later", "version": 1, "source": dict(SRC), "entries": entries if entries is not None else [{"lang": "fa", "glossLang": "en", "text": "سلام", "en": "hello"}]}, **top), ensure_ascii=False).encode("utf-8")


@test("review later: another app's file")
def _(t):
    d, later, prefs = store(t)
    give = lambda data, kind=later.MIME, by="": d.post("/__later/receive" + by, data, headers={"Content-Type": kind})     # noqa: E731
    r = give(SAMPLE, by="?by=Linux%20computer%20%C2%B7%20Chrome").json
    t.eq([r[k] for k in ("ok", "added", "ignored", "live", "source")] + [len(r["ids"])], [True, 5, 0, 5, {"id": "org.example.reader", "name": "Example Reader"}, 5], "its words are flags")
    flags = later.all_of()
    t.eq([[f["id"] for f in flags] == r["ids"], abs(flags[0]["at"] - t.clock.now()) < 5], [True, True], "in the file's order, of this moment")
    t.eq({k: flags[0][k] for k in ("kind", "ref", "lang", "glossLang", "title", "by", "text", "en", "sentenceEn", "where")},
         {"kind": "outside", "ref": "@org.example.reader", "lang": "fa", "glossLang": "en", "title": "Example Reader", "by": "Linux computer · Chrome", "text": "لبخند زدن", "en": "to smile", "sentenceEn": "When I saw her, she smiled.",
          "where": {"group": "Tuesday's conversation", "link": "exreader://item/118", "source": "https://example.org/reader"}}, "each with all it was sent with")
    t.eq([(x["ref"], x["kind"], x["title"], x["n"]) for x in later.counts()["counts"]] + [later.by_language()], [("@org.example.reader", "outside", "Example Reader", 5), ({"fa": 3, "it": 2}, 5)], "counted under the app that sent them")
    t.all(flags, lambda f: later.clean_record(f) == dict(f), "and as sound as a flag of Parseh's own")
    t.eq([why(later.check_ref, "@org.example.reader", "book") != "", why(later.clean_record, dict(flags[0], ref="@org.example.notes")) != ""], [True, True], "one app's flag is not a book's, nor another app's")
    t.eq(give(SAMPLE, "application/json; charset=utf-8").json["ignored"], 5, "sent again, nothing is twice there")
    t.eq([give((FIX / "other-sender.parseh-later.json").read_bytes()).json["added"], len({f["id"] for f in later.all_of() if f["text"] == "لبخند زدن"}), len(later.counts()["counts"])], [1, 2, 2], "the same word from another app is another flag")
    gone = r["ids"][0]
    t.clock.move(5)
    later.apply_ops([{"op": "remove", "id": gone, "at": t.clock.now()}])
    t.clock.move(5)
    t.eq([give(SAMPLE).json["added"], gone in [f["id"] for f in later.all_of()]], [1, True], "one removed and sent again is back")
    n = len(later.all_of())
    a = give((FIX / "refused-entry-3-no-text.parseh-later.json").read_bytes())
    t.eq([a.status, a.json["error"], len(later.all_of())], [400, "entry 3: an entry has the text to review", n], "one bad entry: refused whole, and why")
    t.eq([give(SAMPLE, "text/plain").status, later.MIME in give(SAMPLE, "text/plain").json["error"], d.get("/__later/receive").status], [415, True, 405], "another kind of file is not taken")
    a = d.raw("POST", "/__later/receive", b"", {"Host": "127.0.0.1", "Origin": "http://127.0.0.1", "Sec-Fetch-Site": "same-origin", "Content-Type": later.MIME, "Content-Length": str(later.MAX_FILE + 1)})
    t.eq([a.status, "at most 2 MB" in a.text], [413, True], "one over 2 MB is refused before it is read")
    data = sent([{"lang": "it", "text": "parola"}])
    t.eq(give(data[:-1] + b" " * (later.MAX_FILE - len(data)) + data[-1:]).status, 200, "one of 2 MB is taken")


@test("review later: another app's file, the rules")
def _(t):
    _, later, prefs = store(t)
    take = lambda data: why(later.receive, data, "t")     # noqa: E731
    base = {"lang": "fa", "text": "سلام"}
    for name, words in (("wrong-format", "not a Review later file"), ("version-2", "made for a newer Parseh (version 2); this one reads version 1"), ("bad-source-id", "source.id"), ("entry-3-no-text", "entry 3: an entry has the text to review"),
                        ("1001-entries", "1001 entries; a Review later file holds at most 1000")):
        t.has(take((FIX / ("refused-%s.parseh-later.json" % name)).read_bytes()), words, name)
    rules = [(b"not json", "not JSON"), (b"[1]", "not a Review later file"), (b"\xff\xfe{}", "not JSON in UTF-8"), (sent(version=0), "version 0 is not one Parseh reads"), (sent(source="org.example.reader"), "which app sent it"),
             (sent(source={"id": "org.example.reader"}), "source: the sending app has a name"), (sent(source=dict(SRC, name="   ")), "source: the sending app has a name"), (sent(source=dict(SRC, name=5)), "source: name is text"),
             (sent([]), "no entries"), (sent({"text": "x"}), "no entries"), (sent([base, base, "an entry"]), "entry 3: an entry is an object"), (sent([base] * 4 + [{"lang": "fa"}]), "entry 5")]
    rules += [(sent(version=v), "version is a whole number") for v in ("1", 1.0, True, None)]
    rules += [(sent(source=dict(SRC, id=i)), "source.id") for i in ("Org.example", "example", "org..example", "org.example.", "1org.example", "org.ex-ample", "org." + "a" * 100, 7)]
    rules += [(sent([dict(base, **more)]), words) for more, words in (
        ({"text": ""}, "entry 1: an entry has the text to review"), ({"text": " \t\n "}, "an entry has the text to review"), ({"text": 5}, "text is text"), ({"lang": ""}, "says the language of its text"), ({"lang": "f a"}, "says the language"),
        ({"glossLang": "e n"}, "glossLang"), ({"glossLang": 3}, "glossLang"), ({"key": ""}, "key is 1 to 120"), ({"key": "a b"}, "key is 1 to 120"), ({"key": "k" * 121}, "key is 1 to 120"), ({"key": 7}, "key is 1 to 120"),
        ({"en": ["to smile"]}, "en is text"), ({"sentenceEn": {"x": 1}}, "sentenceEn is text"), ({"group": True}, "group is text"), ({"link": 1}, "link is text"))]
    for data, words in rules:
        t.has(take(data), words, "refused: " + data[-90:].decode("utf-8", "replace"))
    t.eq(later.all_of(tombstones=True), [], "and none of it left anything")
    t.eq([take(b"\xef\xbb\xbf" + sent()), take(sent(source=dict(SRC, id="o." + "a" * 98))), take(sent([dict(base, en=None, glossLang="", key="A-z0._:@%+=~/9", text="دو")])), take(sent([dict(base, lang="xx-test")]))], [""] * 4,
         "taken: a file with a mark at its head, a long id, a field left empty, a language Parseh has not")
    t.ok("xx-test" in later.by_language()[0], "which is kept as its code")
    long = {"lang": "it", "text": "a\x00b  c\x1f" + "x" * 700, "tr": "t" * 700, "en": "e" * 700, "kana": "k" * 700, "voc": "one\n\n  two  \n" + "v" * 1300, "sentence": "s\nt" + "s" * 900, "sentenceEn": "line one\nline two" + "y" * 900,
            "group": "g" * 400, "link": "https://example.org/" + "l" * 700, "extra": {"nested": [1, 2]}}
    later.receive(sent([long], future={"x": 1}, source=dict(SRC, id="org.long", name="N" * 80, link="https://e.org/" + "z" * 700)), "t")
    f = later.all_of("@org.long")[0]
    t.eq([len(f[k]) for k in ("text", "tr", "en", "kana", "voc", "sentence", "sentenceEn", "title")] + [len(f["where"][k]) for k in ("group", "link", "source")], [600, 600, 600, 600, 1200, 800, 800, 60, 300, 600, 600], "what is too long is cut")
    t.eq([f["text"][:4], f["voc"][:8], f["sentenceEn"][:17], "extra" in f], ["ab c", "one\ntwo\n", "line one\nline two", False], "its lines kept, control characters and what Parseh does not know left out")
    later.receive(sent([{"key": "w1", "lang": "fa", "text": "الف", "en": "hello"}, {"lang": "fa", "text": "لبخند  زدن", "en": " to smile "}, {"lang": "fa", "text": "لبخند زدن", "en": "to smile"}], source=dict(SRC, id="org.ids")), "t")
    key = lambda s: "later:outside:@org.ids:" + hashlib.sha256(("org.ids\n" + s).encode()).hexdigest()[:16]     # noqa: E731
    t.eq({f["id"] for f in later.all_of("@org.ids")}, {key("k:w1"), key("t:fa\nلبخند زدن\nto smile")}, "a flag is known by its key, or by its words: the same words twice are one")
    t.clock.move(5)
    later.receive(sent([{"key": "w1", "lang": "fa", "text": "الف", "en": "hi there"}, {"lang": "fa", "text": "لبخند زدن", "en": "to grin"}], source=dict(SRC, id="org.ids")), "t")
    t.eq(sorted(f["en"] for f in later.all_of("@org.ids")), ["hi there", "to grin", "to smile"], "the same key with a new meaning replaces it; without a key it is another")


@test("review later: the folder another app leaves files in")
def _(t):
    d, later, prefs = store(t)
    import appmode
    box = t.tmp / "inbox"
    box.mkdir()

    def put(name, data, age=0):
        (box / name).parent.mkdir(exist_ok=True)
        (box / name).write_bytes(data)
        os.utime(box / name, (t.clock.now() - age,) * 2)
    put("b.parseh-later.json", SAMPLE, 10)
    put("a.parseh-later.json", (FIX / "refused-version-2.parseh-later.json").read_bytes(), 20)
    put("big.parseh-later.json", b" " * (later.MAX_FILE + 1), 5)
    put("notes.txt", b"hello")
    got = later.take_inbox(str(box), "Smart phone")
    t.eq([(r["name"][:-18], r["ok"]) for r in got], [("a", False), ("b", True), ("big", False)], "the oldest first, one bad file no harm to the next")
    t.eq(["made for a newer Parseh" in got[0]["error"], "at most 2 MB" in got[2]["error"], sorted(os.listdir(box))], [True, True, ["notes.txt", "refused"]], "what is no Review later file is left alone")
    t.eq([later.inbox_dismiss(str(box), "a.parseh-later.json"), later.inbox_dismiss(str(box), "a.parseh-later.json"), [r["name"] for r in later.inbox_refused(str(box))]], [True, False, ["big.parseh-later.json"]], "a refusal is dismissed once")
    t.all(["../x", "refused/x", "", ".hidden", "a.why.txt", None], lambda n: why(later.inbox_dismiss, str(box), n), "and no other file with it")
    put("c.parseh-later.json", sent([{"lang": "it", "text": "ciao"}]))
    with patch.object(later, "apply_ops", side_effect=OSError("no space left")):
        [r] = later.take_inbox(str(box))
    t.eq([r["ok"], "no space left" in r["error"], (box / "c.parseh-later.json").exists()], [False, True, True], "a full disk: the file waits")
    with patch.object(later, "_RECEIPTS", later.OrderedDict()):
        [r] = later.take_inbox(str(box))
        t.eq([later.take_inbox(str(t.tmp / "another"), receipts=True), later.take_inbox(str(box), receipts=True)], [[], [r]], "what was taken is told again to who asks after")
        t.clock.move(later.RECEIPT_SECONDS + 1)
        t.eq(later.take_inbox(str(box), receipts=True), [], "for a while")
    for i in range(205):
        put("f%03d.parseh-later.json" % i, sent([{"lang": "it", "text": "parola %d" % i}]), 1000 - i)
    put("refused/old.parseh-later.json", b"{}", 31 * 86400)
    put("refused/young.parseh-later.json", b"{}", 29 * 86400)
    t.eq([len(later.take_inbox(str(box))), (box / "refused/old.parseh-later.json").exists(), (box / "refused/young.parseh-later.json").exists(), len(later.take_inbox(str(box)))], [200, False, True, 5], "200 at a time, and a refused one is kept thirty days")
    t.eq([later.take_inbox(""), later.take_inbox(str(t.tmp / "none")), later.inbox_refused("")], [[], [], []], "no folder, no files")
    with patch.object(appmode, "inbox", lambda: str(box)), patch.object(appmode, "name", lambda: "Smart phone"):
        for path, word in (("/later/", "uno"), ("/", "due")):
            put("p.parseh-later.json", sent([{"lang": "it", "text": word}]))
            t.eq([d.get(path).status, (box / "p.parseh-later.json").exists(), word in [f["text"] for f in later.all_of()]], [200, False, True], path + " takes what is there as it opens")
    app = {"PARSEH_APP": "android", "PARSEH_APP_KEY": "k" * 40}
    try:
        for env, want, what in (({"PARSEH_APP_INBOX": str(box)}, "", "outside the app there is none"), (dict(app, PARSEH_APP_INBOX=" %s/ " % box), str(box), "in the app it is the one it was started with"),
                                (dict(app, PARSEH_APP_INBOX="inbox"), "", "a relative path is none"), (app, "", "nor is nothing")):
            appmode.reload(env)
            t.eq(appmode.inbox(), want, what)
    finally:
        appmode.reload({})
    t.eq([d.post("/__later/inbox").status, d.get("/__later/inbox").status, d.post("/__later/inbox/dismiss").status], [404] * 3, "and a computer has no such doors")


# ---------------------------------------------------------------- from one computer to another
@test("review later: flags sync, and through an older Parseh")
def _(t):
    import importlib.util

    import later
    import prefs
    import syncexchange
    import synclog
    from syncfake import World
    spec = importlib.util.spec_from_file_location("later_a070", str(FIX / "later_a070.py"))
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    own = flag(1, t.clock.now(), sentenceEn="Il caricò l'orologio.")
    with World("A", "B", "C") as w:
        def items(at):
            with w.on(at):
                return (prefs._read().get("later") or {}).get("items") or {}

        def sync(a, b):
            with w.on(a):
                r = syncexchange.sync_with(b.id)
            t.eq([r["complete"], r["failed"]], [True, {}], "%s and %s sync" % (a.id, b.id))
            return r
        with w.on(w.A):
            ids = later.receive(SAMPLE, "A")["ids"]
            later.apply_ops([add(own)], "A")
        with w.on(w.B):
            theirs = later.receive((FIX / "other-sender.parseh-later.json").read_bytes(), "B")["ids"]
        r = sync(w.A, w.B)
        t.eq([r["taken"], items(w.A) == items(w.B), len(items(w.A))], [["later:" + i for i in theirs], True, 7], "each has the other's, word for word")
        sync(w.B, w.C)
        t.eq(items(w.C), items(w.A), "and what one only received it hands on whole")
        with w.on(w.B):
            synclog.scan()
            t.eq([any(x["deleted"] for x in synclog.rows("later:")), [syncexchange.describe("later:" + i)["deleted"] for i in ids]], [False, [False] * 5], "never as a deletion")
    with World("A", "B", "C") as w:
        with w.on(w.A):
            ids = later.receive(SAMPLE, "A")["ids"]
            t.ok(why(old.clean_record, later.all_of()[0]), "an older Parseh does not know another app's flags")
        with patch.dict(sys.modules, {"later": old}):
            sync(w.A, w.B)
        a = items(w.A)
        with w.on(w.B), patch.dict(sys.modules, {"later": old}):
            t.eq([items(w.B) == a, old.all_of(), old.apply_ops([add(own)], "B")["live"]], [True, [], 1], "it keeps them, shows none, and flags its own")
        with patch.dict(sys.modules, {"later": old}):
            sync(w.B, w.C)
        c = items(w.C)
        t.eq([set(c) == set(ids) | {own["id"]}, {i: c[i] for i in ids} == a], [True, True], "and hands them on whole")
