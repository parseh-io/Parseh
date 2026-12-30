# SPDX-License-Identifier: GPL-3.0-or-later
"""The form exercises are written in (page/exercises-form.mjs), in the editor of a document and in a deck, and what the server's
own reader of the same Markdown (markdown/exlex/mdparser.py) makes of what the form reads and writes."""
import os
import re

import scene as S
from scene import scene

D = S.LOADED["exercises-decks"]
# (exercises-kinds is read after this file: asked for when a scene is set)
K = lambda: S.LOADED["exercises-kinds"]

ONE = """:::exercise single-choice
prompt: Existing question
- [x] answer
- [ ] distractor
:::"""
PAIRS = """:::exercise match-translations
prompt: Match.
- [سلام]{tl} => hello
- [x]{tl} => the letter x
:::

:::exercise
type: true-false
prompt: Judge.
- The sky is green. => false
:::

:::exercise fill-blanks
prompt: Complete.
text: [أنا هنا [[slot]]]{tl}
- [slot] [الآن]{tl}
- [ ] [غداً]{tl}
:::

:::exercise construct-sentence
prompt: Make a sentence.
content-direction: ltr
answer-direction: rtl
- [1] first
- [2] middle
- [3] last
:::"""
# a field over several lines, with `|` and its own dedent, and one that a hand simply went on writing
CARDS = {
    "blocks": "\n".join([
        ":::exercise flashcard", "card-type: jolly",
        "front-primary: |", "    ### سلام", "    ![](audio/word.mp3){width=50 align=center offset=0}", "",
        "back-primary: |", "    **hello**", "  ", "    | Persian | English |", "    |---|---|", "    | سلام | hello |", "",
        "    - said on arriving", "    - answered", "        - nested once", "          and continued", "\t",
        "back-secondary: |", "\t- a tab-indented list", "\t- second", ":::"]),
    "by hand": "\n".join([
        ":::exercise flashcard", "card-type: jolly", "front-primary: 今日は", "いい 天気ですね",
        "front-secondary: kyō wa ii tenki desu ne", "back-primary: It is fine weather today.", "",
        "| word | meaning |", "|---|---|", "| 天気 | weather |", "back-secondary: b", ":::"]),
}


def read(markdown):
    """What the server reads: {field: its text}, and what it says is wrong."""
    import mdparser
    b = mdparser.parse(markdown)[1][-1]
    return [b["raw_fields"], b["errors"]]


def editor(name, target, body, saved=True):
    @scene("exercises/form: " + name)
    def at(s):
        os.environ["PATH"] = ""
        s.door()
        if saved:
            s.opens("/studio/doc/%s/edit" % K().document(s, K().front("Authoring", target, body)))
        else:
            s.opens("/studio/new?target=" + target)
        s.note("read", {k: read(v) for k, v in CARDS.items()})
        s.note("cards", CARDS)
    return at


editor("a document", "ar", ONE)
editor("four exercises", "ar", PAIRS)
editor("a document not saved yet", "ar", "", saved=False)


@scene("exercises/form: the names of recordings")
def names(s):
    os.environ["PATH"] = ""
    s.door()
    import audiofile
    s.opens("/studio/doc/%s/edit" % K().document(s, K().front("Authoring", "ar", ONE)))
    files = [w + "." + e for e in audiofile.EXTS for w in ("word", "Word")] + ["word." + e.upper() for e in audiofile.EXTS] + [
        "word.mp4", "word.ogv", "word.wma", "word.mp3x", "mp3", "word.mp3.txt"]
    paths = ["audio/" + n for n in files] + ["images/word.mp3", "audio/-word.mp3", "audio/sub/word.mp3", "sounds/word.mp3"]
    ends = re.compile(r"\.(?:%s)$" % "|".join(audiofile.EXTS), re.I)
    s.note("files", [[n, bool(ends.search(n))] for n in files])
    s.note("paths", [[p, bool(audiofile.PATH_RE.match(p))] for p in paths])
    s.note("accept", audiofile.ACCEPT)


@scene("exercises/form: a deck")
def deck(s):
    os.environ["PATH"] = ""
    s.door()
    s.opens("/exercises/deck/%s/" % D.deck(s, "Everyday English", "en", D.ENGLISH[1:2]))
