# SPDX-License-Identifier: GPL-3.0-or-later
"""WHICH BOOKS AND VIDEOS A PACK USES: tests/words_shelf_harness.py's tree -- Italian glossed in English by the real builder, a book and two videos, one of
them badly glossed -- read into the deck by lib/wordown.py itself."""
import json
import os
import shutil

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
    import words_shelf_fixture as SF
    books_dir, videos_dir = H.shelf(s.tree)
    sc.LOADED["words"].later("everything is read")(lambda: read(s))
    sc.LOADED["words"].later("one more video is glossed")(lambda: SF.video(videos_dir, "vlater", "Un film nuovo", SF.GOOD_CHUNKS) and None)
    sc.LOADED["words"].later("the video is removed")(lambda: shutil.rmtree(os.path.join(videos_dir, "italian", "vlater")))
    sc.LOADED["words"].later("the book is changed")(lambda: changed(books_dir))
    sc.LOADED["words"].later("the pack's file")(lambda: (s.tree / "corpus" / "it-en.words.db").stat().st_mtime_ns)
    return W


def read(s):
    """The titles read as the page asks for them, to the end."""
    import time
    for _ in range(600):
        if not s.doors.get("/words/api/shelf?code=it&gloss=en").json["busy"]:
            return
        time.sleep(0.05)
    raise AssertionError("the titles are never read")


def changed(books_dir):
    import glob
    for p in glob.glob(books_dir + "/**/*.tex", recursive=True):
        with open(p, encoding="utf-8") as f:
            text = f.read()
        if "watches the sheep" in text:
            with open(p, "w", encoding="utf-8") as f:
                f.write(text.replace("watches the sheep", "watches the cows"))
            return
    raise AssertionError("the book has no such line")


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


at("pair")
