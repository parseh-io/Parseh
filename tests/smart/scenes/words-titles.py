# SPDX-License-Identifier: GPL-3.0-or-later
"""THE CARD "YOUR BOOKS AND VIDEOS" WHATEVER THE READING IS AT (a0.8.11): lib/wordown.py answering what each test sets -- a title being read, one
that could not be, one with two hundred and fifty words the deck does not have.  The real reading is words-shelf's."""
import sys
import types

import scene as sc
from scene import scene

BOOK, VIDEO = "book:cane-gatto", "video:vgood"
# what lib/wordown.py says of a file whose name no line can break at a space
LONG = "its file italian_text/capitolo_primo_il_cane_del_pastore_guarda_le_pecore_nel_prato.tex is missing. Put it back, or bring the book here again from a good copy"


class Own:
    """lib/wordown.py's four doors, over two titles."""

    def __init__(self, words=3):
        self.busy, self.asks, self.calls = False, 0, []
        self.choice = {"off": [], "videos": True}
        self.pair = {}                  # what is true of the whole pair: why its reading stopped, whether it can tell a deck's words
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
        return {**self.pair, "busy": self.busy, "titles": [dict(r, on=self.on(r["topic"]), asked=r["asked"] if self.on(r["topic"]) else 0,
                                                   missing=len(self.missing(code, gloss, r["topic"]))) for r in self.rows]}

    def wanted(self, code, gloss, topic=None):
        self.calls.append(["wanted", topic])
        self.pair.pop("why", None)
        for r in self.rows:
            if topic in (None, r["topic"]):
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
        W.later("a file of a long name is missing")(lambda: reading(False, state="failed", why=LONG))
        W.later("the pair stops at a long name")(lambda: own.pair.update(why=LONG))
        def stopped():
            own.pair["why"] = "there is no room left on the disk"
            own.busy = False
            own.rows[0].update(state="waiting")                     # its last change
            own.rows[1].update(state="waiting", chunks=0, asked=0)  # never read
        W.later("no title can be read")(stopped)
        W.later("the book waits")(lambda: reading(False, state="waiting"))
        W.later("nobody can tell")(lambda: own.pair.update(cannot_tell=True) or own.words.clear())
        W.later("the book is gone")(lambda: own.rows.pop(0) and None)
        W.later("what was asked of it")(lambda: own.calls)
        W.later("how often")(lambda: own.asks)
        s.opens(path)
    scene("words-titles/" + name, shelf="words")(go)


at("two titles")
at("many words", words=250)
at("in the app", app=True)


def studied(s):
    """A session whose books are being read into the deck again: lib/wordstore.py's answer as it is then, until they are read."""
    import wordstore
    W, real, now = sc.LOADED["words"], wordstore.next, {"reading": True, "asks": 0}
    W.stand(s, False)

    def next_(*a, **k):
        now["asks"] += 1
        return {"state": "done", "counts": {}, "next_due": None, "filter": {"topic": BOOK, "name": BOOK, "levels": [], "count": {"words": 0}}, **({"why": now["why"]} if now.get("why") else {"reading": True}),
                "widen": [{"topic": "", "levels": [], "count": {"words": 3}}]} if now["reading"] else real(*a, **k)
    wordstore.next = next_
    W.later("the books have been read")(lambda: now.update(reading=False))
    W.later("the reading stopped")(lambda: now.update(why="there is no room left on the disk"))
    W.later("a file of a long name is missing")(lambda: now.update(why=LONG))
    W.later("the reading goes on")(lambda: now.pop("why"))
    W.later("how often")(lambda: now["asks"])
    s.opens("/words/it-en/study")


scene("words-titles/a session", shelf="words")(studied)
