# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT PARSEH CHOSE, ON A DEVICE (lib/glosspage.py): a book, a video and a Persian exercise, and study-pc, linked, that reads a word in its sentence with
tests/glossjob_harness.py's stand-in chooser (a word's meaning is the word in brackets), at lib/syncjobs.py's doors.  The rules: tests/test_choose_job.py."""
import json
import os
import time

import scene as sc
from scene import scene

VIDEO = "persian-words-b2c3d4"


def computer(s, how):
    import glosspage
    import glossjob_harness
    import syncjobs
    glossjob_harness.fake_seam(0)
    jobs = {}
    said = {"accepts": how != "accepts nothing"}
    syncjobs._partners = lambda: [] if how == "none" else [{"id": "pc", "name": "study-pc", "reachable": True}]
    syncjobs.switches = lambda: {"send": True, "accept": False}

    def caps():
        syncjobs._CAPS["pc"] = {"at": time.time() + 10 ** 6, "name": "study-pc",
                                "caps": {"accepts": said["accepts"], "choose": True, "gloss": {"fa-en": ["dictionary"]}}}
    caps()

    def ask(kind, args, title, **_more):
        jobs["j%d" % len(jobs)] = {"kind": kind, "args": args, "result": glosspage.here(args)}
        return {"id": "j%d" % (len(jobs) - 1)}
    syncjobs.ask = ask
    syncjobs.view = lambda i: {"state": "done", "taken_by_name": "study-pc", "result": jobs[i]["result"]}
    syncjobs.cancel = lambda i: None
    syncjobs.forget_result = lambda i: jobs[i].update(args={}, result=None)
    sc.LOADED["words"].later("it accepts no more jobs")(lambda: (said.update(accepts=False), caps()) and None)
    sc.LOADED["words"].later("the jobs")(lambda: jobs)

    def same():
        """It chooses for a word the one meaning the device's dictionary has (words.py's: "a word")."""
        real = glosspage.for_word
        glosspage.for_word = lambda *a, **k: (lambda c: c and dict(c, equivalent="a word", definition="", explanation="", endings=[], alts=[]))(real(*a, **k))
    sc.LOADED["words"].later("it chooses the meaning the cloud has")(lambda: same() and None)


def dictionary(s):
    """The device's own dictionary, which knows a few words of the book and the video."""
    import lookup
    from test_wordpack import make_dict
    make_dict(lookup.path_for("fa"), [(1, "مثل", "noun", "like", []), (2, "ایران", "name", "Iran", []), (3, "دیدن", "verb", "to see", ["دیدم"]), (4, "کتاب", "noun", "book", [])])


def video(s):
    import vocab_harness as V
    d = s.tree / "root" / "youtube" / "videos" / "persian" / VIDEO
    d.mkdir(parents=True)
    film = next((s.tree / "root" / "youtube" / "videos").glob("*/*/media.mp4"))
    os.symlink(os.path.realpath(film), d / "media.mp4")
    (d / "video.json").write_text(json.dumps({"id": VIDEO, "url": "", "title": "Persian words", "title_native": "Persian words", "channel": "", "language": "fa",
                                              "gloss": "en", "duration": "0:08"}), encoding="utf-8")
    segs = [{"start": at, "text": text, "chunks": [dict({"fa": c[0], "en": c[1]}, **({"voc": c[2]} if c[2] else {})) for c in chunks]} for at, text, chunks in V.FA_CAPS]
    (d / "annotations.json").write_text(json.dumps({"video": VIDEO, "language": "fa", "segments": segs}, ensure_ascii=False), encoding="utf-8")


def at(what, how):
    def go(s):
        if what == "words":
            A = sc.LOADED["words-after"]
            A.stand(s, True, translator="")
            computer(s, how)
            A.draw(s, "fa-en", "سگ", A.form(5, "خانه"), "new", direction="comprehension")
            s.opens("/words/fa-en/study")
            return
        s.door(app=True)
        dictionary(s)
        computer(s, how)
        if what == "video":
            video(s)
        s.opens(s.made()["readers"]["fa"] if what == "book" else "/youtube/v/%s/" % VIDEO)
    scene("words-chose/%s, %s" % (what, how), shelf="words-after" if what == "words" else "device")(go)


for w in ("words", "book", "video"):
    for h in ("none", "reads"):
        at(w, h)
