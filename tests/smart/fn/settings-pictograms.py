# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings -> Pictograms (ARASAAC) as the server answers it (lib/arasaacpage.py, serve.py): which routes there are and who may
ask them, that nothing a client sends becomes a path or an address, and the job.  ARASAAC's hosts are scenes/settings.py's.
What is drawn from the answers is page/settings-pictograms.mjs."""
import json
from pathlib import Path
from unittest import mock

from fn import test
from scene import LOADED

A = LOADED["app"]

API = "/settings/api/arasaac/"
OPEN = {}
KEYS = ("arasaac.get", "arasaac.remove", "arasaac.stop")


def door(t, n=25, each=0.0):
    import network
    settings = LOADED["settings"]
    for k in ("where", "may_connect", "let_in"):                # (a test before this one had let the device in)
        setattr(network, k, OPEN.setdefault(k, getattr(network, k)))
    d = A.door(t)
    return d, settings.hosts(Path(d.tree), n, each=each), settings


def state(d):
    return d.post(API + "state", {}).json


@test("the page opens at its address and is not posted to")
def _(t):
    d, _h, _s = door(t)
    r = d.get("/settings/arasaac/")
    t.eq((r.status, '<h1 class="idx">pictograms (ARASAAC)</h1>' in r.text), (200, True), "the page opens")
    t.has(r.text, 'data-layout="mobile"', "with a phone's bar, like the other doors")
    r = d.get("/settings/arasaac")
    t.eq((r.status, r.headers.get("location")), (302, "/settings/arasaac/"), "its address without the slash leads to it")
    t.eq(d.post("/settings/arasaac/", {}).status, 405, "it is not posted to")
    t.eq({w: d.get(API + w).status for w in ("state", "plan", "get", "update", "stop", "remove")},
         dict.fromkeys(("state", "plan", "get", "update", "stop", "remove"), 405), "and its requests are not opened as pages")
    r = d.post(API + "everything", {})
    t.eq((r.status, "not in the table" in r.json["error"]), (404, True), "a request nobody wrote down is refused")
    t.lacks(d.post(API + "state", {"device": "the owner's tablet"}).json["device"], "the owner's tablet", "a page cannot name the device it is on")


@test("any device let in may get, update, stop and remove")
def _(t):
    d, h, s = door(t)
    s.let_in()
    got = state(d)
    t.eq((got["where"], got["may"]), ("lan", dict.fromkeys(KEYS, True)), "it is told it may")
    t.eq(d.post(API + "get", {"locales": ["en"], "resolution": 300}).json, {"ok": True}, "it may get")
    t.clock.move(60)
    a = state(d)["arasaac"]
    t.eq((a["state"], a["files"], a["pictograms"], a["pending"]), ("installed", 25, 25, 0), "and they come")
    t.eq(d.post(API + "update", {}).json, {"ok": True}, "it may update")
    t.clock.move(60)
    t.eq(state(d)["arasaac"]["job"]["error"], "", "which ends well")
    t.eq(d.post(API + "stop", {}).json, {"ok": True, "stopped": False}, "Stop with nothing running is no error")
    t.eq((d.post(API + "remove", {"locale": "en"}).status, state(d)["arasaac"]["locales"]), (200, {}), "it may take a language's words away")
    t.eq((d.post(API + "remove", {"all": True}).status, (Path(d.tree) / "arasaac").exists()), (200, False), "and everything")


@test("a device that has not been let in gets nothing")
def _(t):
    import network
    d, h, _s = door(t)
    with mock.patch.multiple(network, where=lambda ip, doc=None: network.LAN, may_connect=lambda ip, doc=None: True, needs_code=lambda ip, doc=None: True,
                             let_in=lambda *a, **k: False):
        for what in ("get", "state", "remove"):
            r = d.post(API + what, {"locales": ["en"]})
            t.eq((r.status, "this device has not been let in" in r.json["error"]), (403, True), "%s is refused, and it says why" % what)
        r = d.get("/settings/arasaac/")
    t.eq((r.status, "ar-state" in r.text), (403, False), "the page is the locked one")
    t.eq(h.asked, [], "and nothing is fetched for it")


@test("another site's page can start nothing and take nothing away")
def _(t):
    d, h, _s = door(t)
    red = []
    for what, body in (("get", {"locales": ["en"]}), ("update", {}), ("stop", {}), ("remove", {"all": True}), ("plan", {"locales": ["en"]}), ("state", {})):
        for hd in ({"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}, {"Sec-Fetch-Site": "", "Origin": "http://evil.example"}, {"Sec-Fetch-Site": "", "Origin": "null"},
                   {"Sec-Fetch-Site": "cross-site", "Content-Type": "text/plain"}):
            r = d.post(API + what, body, headers=hd)
            if r.status != 403 or "only Parseh's own pages may change anything in it" not in r.json["error"]:
                red.append((what, hd, r.status))
    t.eq(red, [], "each of its requests is refused, and it says why")
    t.eq((h.asked, (Path(d.tree) / "arasaac").exists()), ([], False), "nothing is fetched and nothing made")
    t.eq(d.post(API + "state", {}, headers={"Sec-Fetch-Site": "same-origin"}).status, 200, "Parseh's own page is let through")


@test("a name that is not ARASAAC's is refused before anything is made or asked")
def _(t):
    d, h, _s = door(t)
    red = []
    for what, bodies in (("get", ({"locales": ["ja"]}, {"locales": ["hi"]}, {"locales": ["../../etc"]}, {"locales": ["en/../x"]}, {"locales": "en"},
                                  {"locales": [5]}, {"locales": []}, {"locales": ["en"], "resolution": 2500}, {"locales": ["en"], "resolution": "300"},
                                  {"locales": ["en"], "resolution": 300.5}, {})),
                         ("remove", ({}, {"locale": "../x"}, {"locale": 5}, {"locale": ""}, {"all": "yes"}, {"all": 1})),
                         ("plan", ({"locales": ["en", "x"]},))):
        for body in bodies:
            r = d.post(API + what, body)
            if r.status != 400 or r.json["ok"] or not r.json["error"].strip() or "Traceback" in r.json["error"]:
                red.append((what, body, r.status, r.text[:80]))
    t.eq(red, [], "each is answered with a sentence")
    t.eq((h.asked, (Path(d.tree) / "arasaac").exists()), ([], False), "nothing is asked of ARASAAC and nothing made")


@test("what it costs is known without asking anybody, and too little room starts nothing")
def _(t):
    import getarasaac as ga
    d, h, _s = door(t)
    p = d.post(API + "plan", {"locales": ["en", "fr"], "resolution": 500}).json
    t.eq((p["measured"], p["pictures"]["files"], sorted(p["words"]), p["resolution"], p["room"]), (True, 13829, ["en", "fr"], 500, ""),
         "the plan is of what was asked for, by the measured sizes")
    full = mock.patch.object(ga, "disk_free", lambda _p: 5 * 1000 * 1000)
    full.start()
    r = d.post(API + "get", {"locales": ["en"]})
    t.eq((r.status, "not enough room" in r.json["error"]), (507, True), "with 5 MB free nothing starts, and it says why")
    t.has(d.post(API + "plan", {"locales": ["en"]}).json["room"], "not enough room", "the plan says so before the button is pressed")
    full.stop()
    t.eq(h.asked, [], "nobody was asked anything")


@test("the job is in the list of what runs, and a second press is the same job")
def _(t):
    d, _h, _s = door(t, each=0.5)
    d.post(API + "get", {"locales": ["en"]})
    t.clock.move(4)
    t.eq(d.post(API + "get", {"locales": ["en", "fr"]}).json, {"ok": True, "already": True}, "a second press is the same job")
    mine = [e for e in d.get("/__activity").json["running"] if e["id"].startswith("arasaac:get@")]
    t.eq([(e["kind"], e["label"], e["page"], e["total"]) for e in mine], [("lookup", "Getting the ARASAAC pictograms", "/settings/arasaac/", 25)],
         "it is in the list once, named, with its page")
    r = d.post(API + "remove", {"all": True})
    t.eq((r.status, "stop that first" in r.json["error"]), (409, True), "nothing is taken away while it is being fetched")
    t.eq(d.post(API + "stop", {}).json, {"ok": True, "stopped": True}, "Stop stops it")
    t.clock.move(4)
    act = d.get("/__activity").json
    t.eq([[e.get("ok") for e in act[k] if e["id"].startswith("arasaac:get@")] for k in ("running", "finished")], [[], [False]],
         "it is over, and not said to be done")
    a = state(d)["arasaac"]
    t.eq((a["state"], a["job"]["stopped"], a["job"]["error"]), ("partial", True, ""), "part of it is here, stopped and not failed")


@test("the credit goes with the pictures")
def _(t):
    import getarasaac as ga
    d, _h, _s = door(t)
    d.post(API + "get", {"locales": ["en", "fr"], "resolution": 300})
    t.clock.move(60)
    t.has((Path(d.tree) / "arasaac" / "LICENSE-ARASAAC.txt").read_text(encoding="utf-8"), ga.CREDIT, "it is in their folder")
    got = state(d)
    row = {r["code"]: r for r in got["languages"]}
    t.eq([sorted(got["arasaac"]["locales"]), [row[c]["here"] for c in ("en", "fr", "es")], row["en"]["kept_bytes"] > 0], [["en", "fr"], [True, True, False], True], "and which languages are here, with what they take")
