# SPDX-License-Identifier: GPL-3.0-or-later
"""CRAM… and STUDY AGAIN (a0.8.5), over the tree of scenes/words-list.py: a set of four words (three of them answered), a set of
words never answered, an empty set."""
import hashlib

import scene as sc
from scene import scene


def L():
    return sc.LOADED["words-list"]


def files(s):
    d = s.tree / "words" / "it-en"
    return {str(f.relative_to(d)): hashlib.sha1(f.read_bytes()).hexdigest() for f in sorted(d.rglob("*")) if f.is_file()}


def sets(s):
    pair = sc.LOADED["words"].pair
    learning = [r["key"] for r in L().rows(s, stage="learning", order="alpha", limit=6)["rows"]]
    fresh = [r["key"] for r in L().rows(s, stage="known", order="alpha", limit=2)["rows"]]
    for name, words in (("Kitchen", learning[:3] + fresh[:1]), ("Never met", fresh[1:2]), ("Empty one", [])):
        i = s.doors.post("/words/api/set-make", pair("it-en", name=name)).json["id"]
        for w in words:
            s.doors.post("/words/api/set-put", pair("it-en", id=i, word=w))
        s.note(name, i)


def again(s):
    rows = [r for r in L().rows(s, limit=400)["rows"] if r["kind"] == "studied"]
    s.note("moot", next(r for r in rows if r.get("again_moot")))
    s.note("word", next(r for r in rows if not r.get("again_moot") and r["stage"] != "new" and not r.get("again")))


for app in (False, True):
    for name, path, set_up in (("pair", "/words/it-en/", sets), ("list", "/words/it-en/list", again)):
        def go(s, app=app, path=path, set_up=set_up):
            L().stand(s, app)
            set_up(s)
            sc.LOADED["words"].later("what is on the disk")(lambda: files(s))
            s.opens(path)
        scene("words-cram/" + ("app/" if app else "") + name, shelf="words-list")(go)
