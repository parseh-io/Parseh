# SPDX-License-Identifier: GPL-3.0-or-later
"""The studio's pages in a narrow window (page/studio-narrow.mjs): a short document in its editor, in Persian and in Japanese (whose
bar has a button more); flashcards written before a card held blocks; a note long enough to scroll."""
import os

import scene as S
from scene import scene

SHORT = "---\ntitle: Greetings doc\ntarget: %s\n---\n\nSome text.\n\n:::exercise true-false\nprompt: Judge it\n- Water is wet => true\n:::\n"
JOLLY = """:::exercise flashcard
prompt: Say it.
card-type: jolly
front-primary: [سلام]{tl}
front-primary-size: 140
front-secondary: salâm
back-primary: **hello**
back-secondary: the everyday greeting
back-secondary-shade: accent
:::"""
VOCAB = """:::exercise flashcard
card-type: vocab
target: [خداحافظ]{tl}
transliteration: xodâhâfez
meaning: goodbye
context: said on leaving
:::"""
OPPOSITES = """:::exercise flashcard
card-type: opposites
target: [بزرگ]{tl}
opposite: [کوچک]{tl}
:::"""
BLOCKS = """:::exercise flashcard
card-type: jolly
front-primary: [سلام]{tl}
back-primary: |
  **hello**, the everyday greeting.

  - said on arriving
  - answered with [سلام]{tl} too
:::"""
CARDS = "---\ntitle: Old cards\ntarget: fa\n---\n\n" + "\n\n".join([JOLLY, VOCAB, OPPOSITES, BLOCKS]) + "\n"
LONG = "---\ntitle: A long note read on a phone\ntarget: it\nlang: en\n---\n\n" + "".join(
    "## Section %d\n\n%s\n\n" % (i, "Some prose with [parola]{tl} = *word* in it, long enough to wrap onto several lines on a narrow screen. " * 6) for i in range(1, 13))


def of(name, markdown, where=""):
    @scene("studio/narrow: " + name)
    def at(s):
        os.environ["PATH"] = ""
        s.door()
        s.note("doc", s.doors.post("/studio/api/docs", {"markdown": markdown}).json["meta"]["id"])
        s.opens("/studio/doc/%s%s" % (s.notes["doc"], where))


of("the editor", SHORT % "fa", "/edit")
of("the editor of a Japanese document", SHORT % "ja", "/edit")
of("old cards in the editor", CARDS, "/edit")
of("a long note", LONG)


@scene("studio/narrow: old cards in a deck")
def deck(s):
    os.environ["PATH"] = ""
    s.door()
    s.opens("/exercises/deck/%s/" % S.LOADED["exercises-decks"].deck(s, "Old cards", "fa", [(m, []) for m in (JOLLY, VOCAB, OPPOSITES)]))
