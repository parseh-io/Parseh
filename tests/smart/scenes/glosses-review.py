# SPDX-License-Identifier: GPL-3.0-or-later
"""Glosses Parseh was not sure of, in the glossed Persian book and video (scenes/glosses-row.py): of the book the first three
phrases that have one and the last two, of the video those of its first caption and of its last.  "on a device": the app,
paired with a computer that glosses."""
import json
import os

import scene as scenes
from scene import scene

BOOK, VIDEO = "root/books/persian/mini-fa", "root/youtube/videos/persian/fA6bK2mQ8sT"


def doubts(tree):
    import glossjob
    import glossland
    import test_glossdoubt as D
    out = {}
    for surface, where in (("book", str(tree / BOOK)), ("video", str(tree / VIDEO))):
        _c, units = glossland._units(surface, where, *glossjob.whole(surface, where))
        said = [(u, c) for u in units for c in u["chunks"] if c["fa"].strip() and c["vals"]["en"].strip()]
        if surface == "book":
            pick = said[:3] + said[-2:]
        else:
            pick = [(u, c) for u, c in said if u is said[0][0] or u is said[-1][0]]
        out[surface] = [{"at": c["n"] if surface == "book" else u["i"], "fa": c["fa"]} for u, c in pick]
        with open(os.path.join(where, glossjob.RECORD), "w", encoding="utf-8") as f:
            json.dump({"v": 1, "chunks": {"%s#%s" % (u["key"], c["j"]): D.record(c, D.doubt(silent=True)) for u, c in pick}}, f, ensure_ascii=False)
    return out


def at(name, app):
    @scene(name, shelf="glosses-row")
    def _(s):
        import glossreview
        s.door(app=app)
        glossreview.STORE = str(s.tree / "review")
        if app:
            scenes.LOADED["glosses-pages"].partners([{"name": "Study computer", "can": True}])
        s.note("doubts", doubts(s.tree))
        s.note("reader", "/books/persian/mini-fa/reader/")
        s.note("film", "/youtube/v/fA6bK2mQ8sT/")

    @_.later("the folder")
    def folder(s):
        got = list((s.tree / "review").rglob("chunks.jsonl"))
        return [{"asked": [json.loads(x)["fa"] for x in p.read_text(encoding="utf-8").split("\n") if x.strip()], "says": (p.parent / "REVIEW.md").read_text(encoding="utf-8")} for p in got]


at("glosses-review", False)
at("glosses-review/on a device", True)
