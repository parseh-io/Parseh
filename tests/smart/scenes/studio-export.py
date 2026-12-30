# SPDX-License-Identifier: GPL-3.0-or-later
"""What Parseh exports as one page for a website (page/studio-export.mjs): the studio's pages that make it, and the file
made, opened as a student without Parseh opens it."""
import os
import re

import scene as S
from scene import scene

STARTERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "markdown", "exlex", "starters")
D = S.LOADED["exercises-decks"]


def italian():
    """The Italian starter: an exercise of every kind, pictures, a recording and a clip of it, a formula, a video, notes, glosses."""
    with open(os.path.join(STARTERS, "it.md"), encoding="utf-8") as f:
        return f.read()


def exercises():
    return re.findall(r"^:::exercise[^\n]*\n.*?^:::\s*$", italian(), re.S | re.M)


def document(s, markdown):
    return s.note("doc", s.doors.post("/studio/api/docs", {"markdown": markdown}).json["meta"]["id"])


@scene("studio/export: a document's page")
def page(s):
    os.environ["PATH"] = ""
    s.door()
    s.opens("/studio/doc/" + document(s, italian()))


def the_file(name, video):
    @scene("studio/export: " + name)
    def at(s):
        os.environ["PATH"] = ""
        d = s.door()
        text = italian()
        film = re.search(r"^@\[[^\n]*\]\(https?://(?:www\.)?youtu[^\n]*$", text, re.M).group(0)
        # the video far below the rest: its player is asked for only when it comes near the screen
        text = text.replace(film, "") + ("\n" + "A line of its own.\n\n" * 200 + film + "\n" if video else "")
        s.note("file", ["GET", "/studio/download/%s/html" % document(s, text)])


the_file("a document, the file", True)
the_file("a document with no video, the file", False)


THREE = [""":::exercise single-choice
prompt: The first question?
- [x] [sì]{tl}
- [ ] [no]{tl}
:::""", """:::exercise match-translations
prompt: The second question?
- [cane]{tl} => dog
- [gatto]{tl} => cat
:::""", """:::exercise flashcard
card-type: vocab
target: [mela]{tl}
meaning: apple
:::""", """:::exercise yes-no
prompt: Never picked?
- Is it? => yes
:::"""]


@scene("studio/export: a deck's page")
def deck(s):
    s.door()
    s.opens("/exercises/deck/%s/" % D.deck(s, "Esercizi di prova", "it", [(m, []) for m in THREE]))


def pages_of(name, exercises):
    @scene("studio/export: " + name)
    def at(s):
        os.environ["PATH"] = ""
        d = s.door()
        path = D.deck(s, "Esercizi di prova", "it", [])
        for kind in ("images", "audio"):
            for f in sorted(os.listdir(os.path.join(STARTERS, "assets", kind))):
                with open(os.path.join(STARTERS, "assets", kind, f), "rb") as fh:
                    data = fh.read()
                r = d.raw("POST", "/exercises/api/decks/%s/%s?name=%s" % (path, kind, f), data,
                          {"host": "127.0.0.1:8000", "content-type": "application/octet-stream", "content-length": len(data)})
                if r.status >= 300:
                    raise AssertionError(r.text)
        ids = [d.post("/exercises/api/decks/%s/items" % path, {"markdown": m}).json["item"]["id"] for m in exercises()]
        s.note("file", ["POST", "/exercises/api/decks/%s/export-html" % path, {"ids": ids[:-1]}])


# the last one of each is left out of the page
pages_of("a deck, the file", lambda: THREE)
pages_of("a deck of every kind, the file", lambda: exercises() + THREE[-1:])
