# SPDX-License-Identifier: GPL-3.0-or-later
"""Books and videos whose chunks are flagged to review later (page/reader-later.mjs): tests/later_harness.py's shelf, a book of three
chapters in Persian and one in English, two videos on a film, and a reader built by a0.4.4."""
import contextlib
import io
import json

from scene import LOADED, scene, shelf


@shelf("later")
def tree(tree):
    import later_harness
    with contextlib.redirect_stdout(io.StringIO()) as said:
        later_harness.build(tree)
    (tree / "later-made.json").write_text(said.getvalue().strip().splitlines()[-1], encoding="utf-8")


def flag(kind, ref, at, text, where, **more):
    return {"op": "add", "record": dict({"id": "later:%s:%s:%s" % (kind, ref, at), "kind": kind, "ref": ref, "lang": "en", "glossLang": "en", "title": "A " + kind,
                                         "at": 1768467000 + at, "text": text, "where": where}, **more)}


def page(name, url, flags=lambda m: []):
    @scene("flags/" + name, shelf="later")
    def at(s):
        s.door()
        LOADED["reader-shelf"].shelf_of(s)
        m = s.kept = json.loads((s.tree / "later-made.json").read_text(encoding="utf-8"))
        s.note("url", url(m))
        s.note("made", m)
        ops = flags(m)
        if ops:
            s.doors.post("/__later", {"by": "another device", "ops": ops})
        s.opens(url(m))

    @at.later("another device takes every flag off")
    def off(s):
        items = s.doors.get("/__later?all=1").json["items"]
        s.doors.post("/__later", {"by": "another device", "ops": [{"op": "remove", "id": r["id"], "at": r["at"] + 1e7} for r in items]})
    return at


def video(m):
    return "/youtube/v/%s/" % m["en_video"]


page("book", lambda m: m["readers"]["en"])
page("three chapters", lambda m: m["multi_fa"])
page("video", video)
page("an old reader", lambda m: m["old_fa"])
page("book, one flagged elsewhere", lambda m: m["readers"]["en"], lambda m: [flag("book", m["readers"]["en"], 1, "The old man", {"sub": "x", "k": 0, "para": "1:1", "label": "1.1", "chapter": "chapter 1"})])
page("the list, both", lambda m: "/later/", lambda m: [
    flag("book", m["multi_fa"], 1, "تَروُ خُشک را", {"sub": "x", "k": 1, "para": "3:3", "label": "3.2", "chapter": "3"}, lang="fa"),
    flag("video", m["en_video"], 2, "Bring a bag", {"start": 4, "j": 0, "text": "Bring a bag today."})])
