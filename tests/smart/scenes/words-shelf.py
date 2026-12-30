# SPDX-License-Identifier: GPL-3.0-or-later
"""WHICH BOOKS AND VIDEOS A PACK USES: tests/words_shelf_harness.py's tree -- Italian glossed in English by the real builder, a book and two videos, one of
them badly glossed -- and the real builder behind Build it again."""
import json

import scene as sc
from scene import scene, shelf


@shelf("words-shelf")
def tree(tree):
    import words_harness
    import words_shelf_harness as H
    words_harness.point(tree)
    H.build(tree)


def stand(s, app=False):
    import wordpack
    import words_shelf_harness as H
    W, real = sc.LOADED["words"], wordpack.build
    W.stand(s, app)
    wordpack.build = real
    H.shelf(s.tree)
    W.settings(s, "it-en", new_per_day=500)
    sc.LOADED["words"].later("every exercise")(lambda: study(s, {}))
    sc.LOADED["words"].later("the bad video")(lambda: study(s, {"topic": "video:vbad", "only": 1}))
    sc.LOADED["words"].later("the good video")(lambda: study(s, {"topic": "video:vgood", "only": 1}))
    sc.LOADED["words"].later("the pack's file")(lambda: (s.tree / "corpus" / "it-en.words.db").stat().st_mtime_ns)
    return W


def study(s, flt):
    """Every exercise the door gives, each skipped, to the end: [[word, where its sentence is from, all the page would be given of it]]."""
    out, skip = [], []
    while len(out) < 150:
        r = s.doors.post("/words/api/next", {"code": "it", "gloss": "en", "filter": flt, "skip": skip}).json
        if r.get("state") == "skip":
            skip.append(r["unit"])
            continue
        if not r.get("unit"):
            return out
        out.append([r["unit"], str(r.get("sentence") or ""), json.dumps(r, ensure_ascii=False)])
        skip.append(r["unit"])
    raise AssertionError("the study never ends")


def at(name, set_up=None):
    def go(s):
        W = stand(s)
        (set_up or (lambda s, W: None))(s, W)
        s.opens("/words/it-en/")
    scene("words-shelf/" + name, shelf="words-shelf")(go)


def held(s, W):
    """A build that ends only when the test says so."""
    import threading
    import wordpack
    go, real = threading.Event(), wordpack.build

    def build(*a, **k):
        go.wait(60)
        return real(*a, **k)
    wordpack.build = build
    W.later("the build may end")(lambda: go.set())


def later(s, W):
    """Books only at the build, the pack built, and then one more video glossed."""
    import words_shelf_fixture as SF
    import words_shelf_harness as H
    import wordpack
    W.settings(s, "it-en", shelf_build=dict(wordpack.SHELF_ALL, videos=False))
    wordpack.build("it", "en", say=lambda *_a, **_k: None)
    SF.video(H.shelf(s.tree)[1], "vlater", "Un film nuovo", SF.GOOD_CHUNKS)


at("pair")
at("a build held", held)
at("a video glossed later", later)
