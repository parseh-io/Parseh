# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT FOLLOWS A PERSON FROM ONE DEVICE TO ANOTHER, THE SERVER'S SIDE (lib/prefs.py): which settings do, what is kept of
them, and that the last change wins.  The page's side: page/settings-prefs.mjs."""
import json
import re
import time
from unittest import mock

from fn import test
from scene import LOADED

A = LOADED["app"]

NAME = "bk_lvl:fa:vocal"


def prefs(t):
    A.door(t)
    import prefs as P
    return P


def put(P, key, v, ago=0, by="a computer"):
    return P.set_settings({key: {"v": v, "at": time.time() - ago}}, by)


def kept(P):
    return {k: e["v"] for k, e in P.settings().items()}


@test("which settings follow a person")
def _(t):
    P = prefs(t)
    for key in ("bk_rate", "bk_gap", "bk_skip", "bk_stopbnd", "bk_cont", "parseh_theme", NAME, "bk_lvl:ja:aloud", "bk_lvl:zh:alt", "bk_lvl:nap:bare", "bk_lvl:fa:a1_b2"):
        t.ok(P.follows(key), "%s does" % key)
    for key in ("bk_no1", "bk_no5", "bk_nogloss", "bk_typo", "bk_hoverpause", "bk_pos:/books/x/", "parseh_zoom", "parseh_typo"):
        t.ok(not P.follows(key), "%s stays on its device" % key)
    for key in ("bk_lvl:", "bk_lvl:fa", "bk_lvl:fa:", "bk_lvl::vocal", "bk_lvl:../x", "bk_lvl:fa:../x", "bk_lvl:fa:vocal/x", "bk_lvl:fa:vocal ", " bk_lvl:fa:vocal", "bk_lvl:FA:vocal",
                "bk_lvl:fa:Vocal", "bk_lvl:f:vocal", "bk_lvl:fran:vocal", "bk_lvl:fa:1vocal", "bk_lvl:fa:" + "a" * 17, "bk_lvl:fa:vocal:x", "bk_lvl:fa:vocal\n", "xbk_lvl:fa:vocal", "bk_lvl:fa:vo cal", "BK_CONT", "", None, 7):
        t.ok(not P.follows(key), "%r is no key" % (key,))
        put(P, key, "x")
    P.set_settings({NAME: "Mine", "bk_cont": 1, "bk_rate": ["1"]})
    t.eq(kept(P), {}, "and nothing is kept of what is no key, or no table")


@test("what is kept of a setting")
def _(t):
    P = prefs(t)
    for v, want in (("0", "0"), ("1", "1"), (0, "0"), ("2", "0"), ("yes", "0"), ("", "0"), (None, "0"), ("on", "0")):
        time.sleep(1)
        put(P, "bk_cont", v)
        t.eq(kept(P)["bk_cont"], want, "keep going, %r written: 1 or 0 and nothing else" % (v,))
    now = time.time()
    P.set_settings({NAME: {"v": "Mine", "at": now}}, "Android phone · Chrome")
    t.eq(P.settings()[NAME], {"v": "Mine", "at": now, "by": "Android phone · Chrome"}, "a level's name, with its moment and its device")
    t.eq(P.all_of()["settings"][NAME]["v"], "Mine", "and every page is given it")
    wide = "\U0001D4D0"
    for v, want in (("  با‌اعراب  ", "با‌اعراب"), ("ふりがな", "ふりがな"), ("Twelve chars", "Twelve chars"), ("Thirteen char", "Twelve chars"), ("   Twelve again   ", "Twelve again"),
                    (wide * 12, wide * 12), (wide * 13, wide * 12), ("x" * 5000, wide * 12), ("two\nlines", "two lines")):
        time.sleep(1)
        put(P, NAME, v)
        t.eq(kept(P)[NAME], want, "a name is trimmed, one line, and of at most twelve characters: %r" % v[:20])


@test("the last change wins")
def _(t):
    P = prefs(t)
    for key, first, second in (("bk_cont", "1", "0"), (NAME, "Old", "New"), ("bk_stopbnd", "1", "0"), ("bk_lvl:fa:bare", "Mine", "")):
        put(P, key, first, ago=100)
        put(P, key, second, ago=90)
        t.eq(kept(P)[key], second, "%s: the newer one" % key)
        put(P, key, first, ago=95)
        t.eq(kept(P)[key], second, "%s: a device that was away does not undo it" % key)
    put(P, "bk_lvl:fa:chunks", "C", ago=99)
    t.eq([kept(P)[k] for k in (NAME, "bk_lvl:fa:chunks")], ["New", "C"], "each name on its own")
    t.eq(kept(P)["bk_lvl:fa:bare"], "", "a name taken away is kept as taken away")
    t.ok(P.set_settings({"bk_cont": {"v": "1", "at": time.time() + 10 ** 6}}, "x")["bk_cont"]["at"] <= time.time() + 120, "a device whose clock is ahead does not win for ever")


@test("how many names, and the file an older Parseh finds")
def _(t):
    P = prefs(t)
    import version
    with mock.patch.object(P, "MAX_LEVEL_KEYS", 3):
        for code in ("aa", "bb", "cc", "dd"):
            put(P, "bk_lvl:%s:vocal" % code, code)
        time.sleep(1)
        put(P, "bk_lvl:aa:vocal", "Changed")
        put(P, "bk_rate", "1.25")
    t.eq(kept(P), {"bk_lvl:aa:vocal": "Changed", "bk_lvl:bb:vocal": "bb", "bk_lvl:cc:vocal": "cc", "bk_rate": "1.25"}, "no name more than the most, and those kept still change")
    P.set_place("/books/english/x/reader/", 3, "1.2", 40, "a computer")
    put(P, "bk_cont", "1")
    with open(P.STORE, encoding="utf-8") as f:
        doc = json.load(f)
    t.eq([sorted(doc), {tuple(sorted(e)) for e in doc["settings"].values()}, version.formats()["parseh-prefs"]], [["places", "settings"], {("at", "by", "v")}, 1], "the file is of the shape it always had")
    with mock.patch.object(P, "KEYS", tuple(k for k in P.KEYS if k != "bk_cont")), mock.patch.object(P, "LEVEL_KEY", re.compile(r"(?!)")):
        time.sleep(1)
        put(P, "bk_rate", "1.5")
        put(P, "bk_lvl:aa:vocal", "Theirs")
    t.eq([kept(P)[k] for k in ("bk_rate", "bk_lvl:aa:vocal", "bk_cont")], ["1.5", "Changed", "1"], "a Parseh that does not know a name leaves it where it is")
