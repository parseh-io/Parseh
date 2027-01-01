# SPDX-License-Identifier: GPL-3.0-or-later
"""THE CARD "YOUR BOOKS AND VIDEOS" WHATEVER THE READING IS AT (a0.8.11): lib/wordown.py answering what each test sets -- a title being read, one
that could not be, one with two hundred and fifty words the deck does not have.  The real reading is words-shelf's."""
import sys
import types

import scene as sc
from scene import scene

BOOK, VIDEO = "book:cane-gatto", "video:vgood"


class Own:
    """lib/wordown.py's four doors, over two titles."""

    def __init__(self, words=3):
        self.busy, self.asks, self.calls = False, 0, []
        self.choice = {"off": [], "videos": True}
        self.added = set()
        self.rows = [dict(topic=BOOK, kind="book", title="Il cane e il gatto", chunks=12, asked=7, state="ready", why=""),
                     dict(topic=VIDEO, kind="video", title="Un buon film", chunks=4, asked=2, state="ready", why="")]
        self.words = [{"word": "parola%03d" % n, "times": max(1, words - n),
                       "chunk": {"src": "La parola%03d del pastore." % n, "dst": "The shepherd's word %d." % n, "ref": "chunk:cane-gatto:%d" % n, "start": 3, "end": 12}}
                      for n in range(words)]

    def on(self, topic):
        return topic not in self.choice["off"] and (self.choice["videos"] or not topic.startswith("video:"))

    def missing(self, code, gloss, topic):
        return [w for w in self.words if w["word"] not in self.studied()] if topic == BOOK else []

    def studied(self):
        import wordstore
        return {s["key"].partition("|")[0] for s in wordstore._active(wordstore._schedules(wordstore.pair_dir("it", "en"))).values()} if self.words else set()

    def state(self, code, gloss):
        self.asks += 1
        return {"busy": self.busy, "titles": [dict(r, on=self.on(r["topic"]), asked=r["asked"] if self.on(r["topic"]) else 0,
                                                   missing=len(self.missing(code, gloss, r["topic"]))) for r in self.rows]}

    def wanted(self, code, gloss, topic=None):
        self.calls.append(["wanted", topic])
        for r in self.rows:
            if r["topic"] == topic:
                r.update(state="reading", why="")
        self.busy = True

    def choose(self, code, gloss, choice):
        self.calls.append(["choose", choice])
        self.choice = {"off": list(choice["off"]), "videos": bool(choice["videos"])}
        import wordstore
        wordstore.set_settings(code, gloss, {"shelf_study": self.choice, "shelf_build": self.choice})


def at(name, path="/words/it-en/", app=False, **kw):
    def go(s):
        W = sc.LOADED["words"]
        W.stand(s, app)
        own = Own(**kw)
        mod = sys.modules.get("wordown")
        if mod is None:
            try:
                import wordown as mod
            except ImportError:
                mod = sys.modules["wordown"] = types.ModuleType("wordown")
        for f in ("state", "missing", "wanted", "choose"):
            setattr(mod, f, getattr(own, f))

        def reading(busy, **row):
            own.busy = busy
            own.rows[0].update(row)
        W.later("the book is being read")(lambda: reading(True, state="reading"))
        W.later("the book has been read")(lambda: reading(False, state="ready", chunks=13, asked=8))
        W.later("the book cannot be read")(lambda: reading(False, state="failed", why="its chapter 2 is damaged"))
        W.later("the book is gone")(lambda: own.rows.pop(0) and None)
        W.later("what was asked of it")(lambda: own.calls)
        W.later("how often")(lambda: own.asks)
        s.opens(path)
    scene("words-titles/" + name, shelf="words")(go)


at("two titles")
at("many words", words=250)
at("in the app", app=True)
