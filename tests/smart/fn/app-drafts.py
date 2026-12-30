# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A DEVICE KEEPS FOR A PAGE (lib/drafts.py: what is half written; lib/answers.py: a chatbot's answer shared to the
app; docs/app-ui.md, docs/chatbot-round-trip.md), asked of the modules and of the server's two doors.  The pages: page/device.mjs,
page/app-add.mjs."""
import json
import os
import urllib.parse
from unittest import mock

from fn import test
from scene import LOADED

A = LOADED["app"]

Q = lambda key: urllib.parse.quote(key, safe="")


def refused(do, *a):
    try:
        do(*a)
    except ValueError as e:
        return str(e)
    return None


@test("a draft is kept, read, and gone")
def _(t):
    A.door(t, app=True)
    import drafts
    t.eq(drafts.get("kit:a"), None, "there is none before")
    at = drafts.put("kit:a", {"text": "سلام‌دنیا", "sel": [1, 3]})
    got = drafts.get("kit:a")
    t.eq([got["value"], got["at"] == at, [x["key"] for x in drafts.keys()]], [{"text": "سلام‌دنیا", "sel": [1, 3]}, True, ["kit:a"]], "it is read back as it was written")
    t.eq([drafts.drop("kit:a"), drafts.drop("kit:a"), drafts.get("kit:a")], [True, False, None], "dropped once, it is gone")
    for bad in ("", " a", "a ", "x" * 201, "a\nb", "a\x00"):
        t.ok(refused(drafts.put, bad, 1), "a key that is no key is refused: %r" % bad[:8])
    with mock.patch.object(drafts, "MAX_VALUE", 1000):
        t.ok(refused(drafts.put, "big", "x" * 2000), "and what is too big")
    t.eq([x["key"] for x in drafts.keys()], [], "none of them was kept")
    with mock.patch.object(drafts, "MAX_DRAFTS", 3):
        for k in "abcde":
            drafts.put(k, k)
    t.eq(sorted(x["key"] for x in drafts.keys()), ["c", "d", "e"], "past the most there may be, the oldest go")
    with open(drafts.STORE, "w", encoding="utf-8") as f:
        f.write("{not json")
    t.eq(drafts.get("a"), None, "a damaged file is an empty one")
    drafts.put("a", 1)
    t.eq(drafts.get("a")["value"], 1, "and can be written again")


@test("a whole video's answer in a draft")
def _(t):
    A.door(t, app=True)
    import drafts
    side = lambda: os.listdir(os.path.join(os.path.dirname(drafts.STORE), "drafts"))
    answer = json.dumps({"captions": [{"i": i, "chunks": [{"fa": "سلام" * 40}]} for i in range(7000)]}, ensure_ascii=False)
    drafts.put("add:video", {"fields": {"v-ans": answer}, "i": 6})
    t.eq([len(answer.encode()) > 2 << 20, os.path.getsize(drafts.STORE) < 4096, len(side())], [True, True, 1], "over two megabytes, it is kept in a file of its own")
    t.ok(drafts.get("add:video")["value"]["fields"]["v-ans"] == answer, "and read back whole", "not the same")
    drafts.put("add:video", {"fields": {"v-ans": "short"}})
    t.eq([side(), drafts.get("add:video")["value"]["fields"]["v-ans"]], [[], "short"], "small again, its file goes")
    drafts.put("add:video", {"fields": {"v-ans": answer}})
    t.eq([drafts.drop("add:video"), side()], [True, []], "dropped, its file goes with it")


@test("a draft never leaves the device")
def _(t):
    t.shelf("device")
    A.door(t, app=True)
    import drafts
    import prefs
    import syncunits
    prefs.set_settings({"parseh_theme": {"v": "dark"}}, "test")
    drafts.put("kit:draft", {"text": "a draft nobody else may see"})
    where = [os.path.abspath(str(getattr(u, "where", ""))) for u in syncunits.walk()]
    t.eq([os.path.abspath(prefs.STORE) in where, os.path.abspath(drafts.STORE) in where], [True, False], "what is sent to the other computers holds the settings, and not the drafts")
    t.eq([syncunits.units_for(drafts.STORE), syncunits.is_synced_path(drafts.STORE), "drafts.json" in syncunits.config_files()], [[], False, False], "a draft written is no change to send")


@test("the drafts' door")
def _(t):
    d, key = A.door(t, app=True), "kit:door/سلام"
    at = "/__drafts/" + Q(key)
    t.eq([d.get(at).status, d.get(at).json["draft"]], [200, None], "there is none before")
    t.eq(d.put(at, {"value": {"text": "نوشته"}}).status, 200, "it is taken")
    r = d.get(at).json
    t.eq([r["draft"]["value"], "now" in r, [x["key"] for x in d.get("/__drafts").json["drafts"]]], [{"text": "نوشته"}, True, [key]], "read back with the server's hour, and listed")
    t.eq([d.put(at, {"nothing": 1}).status, d.post(at, {"value": 1}).status], [400, 405], "what is no draft is refused")
    t.eq([d.delete(at).json["removed"], d.get(at).json["draft"]], [True, None], "and it is dropped")
    t.eq(d.put(at, {"value": 1}, headers={"Cookie": "a=b"}).status, 403, "behind the launch key")


def wait(drafts, key, href, title="t"):
    drafts.put(key, {"waiting": {"href": href, "title": title}})


@test("which page an answer is for")
def _(t):
    A.door(t, app=True)
    import answers
    import drafts
    drafts.put("add:video", {"i": 5, "waiting": {"href": "/m/videos/add/", "title": "the video", "what": "x"}})
    drafts.put("add:doc", {"i": 1})
    drafts.put("bad", {"waiting": {"href": "//elsewhere.example/"}})
    t.eq([(w["key"], w["href"]) for w in drafts.waiting()], [("add:video", "/m/videos/add/")], "the pages that wait are known, and none of another site")
    r = answers.receive("﻿```json\n{}\n```".encode("utf-8"), "../../parseh-answer.json")
    t.eq([r["for"], r["name"], answers.get(r["token"])["text"]], ["add:video", "parseh-answer.json", "```json\n{}\n```"], "one page waits: it is that page's, its name without a path, its text without a mark")
    t.eq([answers.open_url(r), [a["token"] for a in answers.listing("add:video")]], ["/m/videos/add/?answer=" + r["token"], [r["token"]]], "and that page opens with it")
    t.eq([answers.claim(r["token"]), answers.listing("add:video")], [True, []], "taken, it is not offered twice")
    drafts.put("add:video", {"i": 5})
    t.eq(drafts.waiting(), [], "a page that no longer waits is forgotten")
    r = answers.receive(b"{}", "a.json")
    code, page, _to = answers.choose_page(r["token"])
    t.eq([r["for"], answers.open_url(r).startswith("/__answers/choose?token="), [a["token"] for a in answers.listing("any")], code], ["", True, [r["token"]], 200], "none waits: it is given to nobody, and offered")
    t.has(page, "No page is waiting", "and the page that opens says so")
    wait(drafts, "add:video", "/m/videos/add/", "Add a video")
    wait(drafts, "llm:chunk:/youtube/v/abc/", "/youtube/v/abc/?x=1", "This video")
    r = answers.receive(b"{}", "b.json")
    page = answers.choose_page(r["token"])[1]
    t.eq([r["for"], "Add a video" in page, "This video" in page], ["", True, True], "two wait: the page asks which")
    t.eq(list(answers.choose_page(r["token"], "llm:chunk:/youtube/v/abc/"))[::2], [303, "/youtube/v/abc/?x=1&answer=" + r["token"]], "and the one chosen opens with it")
    t.eq(answers.get(r["token"])["for"], "llm:chunk:/youtube/v/abc/", "it is that page's")
    t.eq(answers.choose_page("0" * 24)[0], 404, "an answer that is not there is not found")


@test("what is no answer")
def _(t):
    A.door(t, app=True)
    import answers
    for raw in (b"", b"   \n", b"PK\x03\x04\x00\x00binary", b"\xff\xd8\xff\xe0 jpeg"):
        t.ok(refused(answers.receive, raw, "x"), "refused in words: %r" % raw[:8])
    t.eq([answers.type_ok(x) for x in ("application/json; charset=utf-8", "text/plain", "image/png")], [True, True, False], "text is taken, a picture is not")
    with mock.patch.object(answers, "MAX_KEPT", 3):
        toks = [answers.receive(b"{}", "%d.json" % i)["token"] for i in range(5)]
    t.eq([len(os.listdir(answers.store_dir())), answers.get(toks[-1]) is None, answers.drop(toks[-1]), answers.get(toks[-1])], [3, False, True, None], "the newest are kept, and one can be thrown away")


@test("the answers' door")
def _(t):
    d = A.door(t, app=True)

    def send(body, name="parseh-answer.json", kind="application/json", **k):
        return d.post("/__answers/incoming?name=" + Q(name), body, headers=dict({"Content-Type": kind}, **k))
    r = send(b'{"captions": []}')
    t.eq([r.status, r.json["waiting"], "No page is waiting" in d.get(r.json["open"]).text], [200, 0, True], "with no page waiting, the page that opens says so")
    d.put("/__drafts/" + Q("add:video"), {"value": {"i": 6, "waiting": {"href": "/m/videos/add/", "title": "Add a video"}}})
    j = send("```json\n{}\n```".encode(), kind="text/plain").json
    listed = lambda: [a["token"] for a in d.get("/__answers/?for=add%3Avideo").json["answers"] if a["for"] == "add:video"]
    t.eq([j["waiting"], j["open"], listed(), d.get("/__answers/" + j["token"]).json["text"]], [1, "/m/videos/add/?answer=" + j["token"], [j["token"]], "```json\n{}\n```"], "with one, it opens with the answer")
    t.eq([d.post("/__answers/%s/claim" % j["token"]).status, listed()], [200, []], "taken by it, the answer is not offered again")
    book = "llm:chunk:/books/persian/x/reader/"
    d.put("/__drafts/" + Q(book), {"value": {"copied": True, "waiting": {"href": "/books/persian/x/reader/", "title": "This book"}}})
    j = send(b"{}").json
    page = d.get(j["open"]).text
    t.eq([j["waiting"], "Which page is this answer for?" in page, "This book" in page], [2, True, True], "with two, the page asks which")
    r = d.get(j["open"] + "&pick=" + Q(book))
    t.eq([r.status, r.headers.get("location")], [303, "/books/persian/x/reader/?answer=" + j["token"]], "and goes there")
    t.eq(send(b"{}", Cookie="a=b").status, 403, "behind the launch key")
    t.eq(send(b"\x89PNG\r\n", kind="image/png").status, 415, "a picture is refused by its kind")
    r = send(b"PK\x03\x04\x00\xff\xfe", kind="application/octet-stream")
    t.eq([r.status, "not text" in r.json["error"]], [400, True], "a file that is not text is refused in words")
    t.eq([send(b"").status, d.get("/__answers/incoming").status], [400, 405], "and so is nothing at all")
    import answers
    r = d.ask("POST", "/__answers/incoming?name=big.json", b"", headers={"Content-Length": str(answers.MAX_BYTES + 1)})
    t.eq([r.status, "at most 16 MB" in r.json["error"]], [413, True], "one too big is refused before it is read")


@test("what an answer covers of a video")
def _(t):
    d = A.door(t, app=True)
    import ytpages
    caps = ytpages.parse_transcript_text("\n".join("0:%02d\nسلام دنیا شماره %d" % (i * 2, i) for i in range(25)), "fa")
    want = [c for c in caps if not c["plain"]]

    def block(idx):
        return "```json\n" + json.dumps({"captions": [{"i": i, "start": want[i]["start"], "chunks": [{"fa": want[i]["text"], "en": "x"}]} for i in idx]}, ensure_ascii=False) + "\n```"
    look = lambda *b: ytpages.answer_coverage(caps, "\n\n".join(b))
    c = look(block(range(25)))
    t.eq([c["want"], c["covered"], c["missing"], c["broken"]], [25, 25, [], []], "a whole answer covers every caption")
    c = look(block([i for i in range(25) if i not in (3, 10, 11, 12)]))
    t.eq([c["missing"], c["missing_text"], c["problems"]], [[3, 10, 11, 12], "[3], [10]–[12]", []], "what is missing is named")
    t.eq(look(block(range(12)), block(range(12, 25)))["covered"], 25, "a later block adds to the first")
    c = look(block(range(12)), block(range(12, 25))[:-200])
    t.eq([c["covered"], "not closed" in (c["broken"] or [{"error": ""}])[0]["error"]], [12, True], "a block cut at its end is said, and not counted")
    c = look(block(range(12)), "```json\n{\"captions\": [{\"i\": 20, \"start\"\n```")
    t.eq([c["covered"], ["block 2" in b["error"] for b in c["broken"]]], [12, [True]], "a broken block does not hide the others")
    ask = {"transcript": "\n".join("0:%02d\nhello there number %d" % (i * 2, i) for i in range(5)), "lang": "en",
           "answer": "```json\n" + json.dumps({"captions": [{"i": i, "chunks": [{"fa": "x"}]} for i in (0, 1, 3)]}) + "\n```"}
    j = d.post("/youtube/api/coverage", ask).json
    t.eq([j["want"], j["covered"], j["missing"]], [5, 3, [2, 4]], "and the add page's own question is answered so")
