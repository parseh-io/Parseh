# SPDX-License-Identifier: GPL-3.0-or-later
"""The row beside a prompt (lib/llmrow.js) wherever Parseh hands one out: the Persian fixture book and video, glossed as they
are, a small dictionary (scenes/dictionary-both.py) and three sentence pairs, a film that is a few bytes, and a document
of the studio; and the studio run on its own (markdown/app/server.py), which has no address before its own."""
import re
import types

import scene as scenes
from door import ROOT
from scene import scene, shelf

READER, FILM = "/books/persian/mini-fa/reader/", "/youtube/v/fA6bK2mQ8sT/"
PAGE = "---\ntitle: A page\ntarget: fa\n---\n\n## A word\n\nHello.\n"


@shelf("glosses-row")
def tree(tree):
    import test_dialect_corpus
    import glossjob_harness
    glossjob_harness.build(tree)
    scenes.LOADED["dictionary-both"].dictionaries(tree)
    (tree / "films").mkdir()
    (tree / "films" / "lesson.mp4").write_bytes(b"not really a film")
    (tree / "corpus").mkdir(exist_ok=True)
    test_dialect_corpus.pairs_db(str(tree / "corpus" / "fa-en.db"), [("سیب چند است؟", "An apple is how much?"), ("دو کیلو سیب می\u200cخواهم", "I want two kilos of apples."),
                                                                      ("خشک است", "It is dry."), ("سی هزار تومان دارم", "I have thirty thousand tomans.")], code="fa")


@scene("glosses-row", shelf="glosses-row")
def parseh(s):
    s.door()
    import ytpages
    scenes.LOADED["app"].bare()                         # no ffmpeg to look at the film with, no graphics card
    ytpages.oembed = lambda _vid: {}
    s.note("reader", READER)
    s.note("film", FILM)
    s.note("lesson", str(s.tree / "films" / "lesson.mp4"))
    s.note("version", (ROOT / "VERSION").read_text().strip())
    s.note("base", "/studio")
    s.note("doc", s.doors.post("/studio/api/docs", {"markdown": PAGE}).json["meta"]["id"])


@scene("glosses-row/the studio on its own")
def alone(s):
    s.door()
    studio = s.doors.serve.studio
    studio.set_base("")
    s.doors.serve = types.SimpleNamespace(Handler=studio.Handler)
    whole = s.doors.raw

    def raw(method, path, data, h):
        """The studio's own answer; its pages ask for what is Parseh's under a name of their own (the stage keeps a file
        of /lib/ for every page after it, and here there is none)."""
        r = whole(method, path, data, h)
        if r.body.lstrip()[:9].lower() == b"<!doctype":
            r.body = re.sub(rb'(/lib/(?:activity|prefs|guidelink|syncpage)\.js)"', rb'\1?alone"', r.body)
        return r
    s.doors.raw = raw
    s.note("base", "")
    s.note("doc", s.doors.post("/api/docs", {"markdown": PAGE}).json["meta"]["id"])
