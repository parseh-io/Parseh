# SPDX-License-Identifier: GPL-3.0-or-later
"""The pictures and the recording the starters show, in the studio's editor and on a document's page (page/studio-starters.mjs)."""
import os

from scene import scene

# everywhere the dialect puts a picture or a recording, and a picture of the document's own that it does not hold
MEDIA = """
![an apple](images/starter-apple.svg){width=40 align=center offset=0}

![a chime](audio/starter-chime.mp3)

![a cat of its own](images/cat.png)

:::exercise flashcard
card-type: vocab
target: [house]{tl}
meaning: a building to live in
front-image: images/starter-house.svg
back-audio: audio/starter-chime.mp3
:::

:::exercise single-choice
image: images/starter-apple.svg {width=30 align=center}
audio: audio/starter-chime.mp3
prompt: What is it?
- [x] an apple
- [ ] a house
:::
"""


def head(title, target="fa"):
    return "---\ntitle: %s\nlang: en\ntarget: %s\n---\n" % (title, target)


def studio(s):
    os.environ["PATH"] = ""
    s.note("media", MEDIA)
    return s.door()


@scene("studio/starters: a new document")
def new(s):
    d = studio(s)
    import languages
    s.note("languages", list(languages.LANGS))
    s.opens("/studio/new?target=fa")


def document(name, text):
    @scene("studio/starters: " + name)
    def at(s):
        d = studio(s)
        r = d.post("/studio/api/docs", {"markdown": head("Starter media") + text})
        s.opens("/studio/doc/%s/edit" % s.note("doc", r.json["meta"]["id"]))


document("a document that names them", MEDIA)
document("a document that names none", "\nNothing yet.\n")
