# SPDX-License-Identifier: GPL-3.0-or-later
"""The exercises of a studio's document, answered on its page (page/exercises-kinds.mjs, page/exercises-cards.mjs): each scene
one document, made through the studio's own door."""
import base64
import os

import scene as S
from scene import scene

D = S.LOADED["exercises-decks"]
HOST = {"host": "127.0.0.1:8000", "content-type": "application/octet-stream"}
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "markdown", "exlex", "starters",
                       "assets", "audio", "starter-chime.mp3"), "rb") as f:
    CHIME = f.read()                            # 1.5 s


def front(title, target, body):
    return "---\ntitle: %s\ntarget: %s\n---\n\n%s\n" % (title, target, body)


def document(s, markdown, note="doc"):
    r = s.doors.post("/studio/api/docs", {"markdown": markdown})
    if r.status != 201:
        raise AssertionError(r.text)
    return s.note(note, r.json["meta"]["id"])


def file(s, door, name, data):
    """A picture or a recording put where `door` keeps them (…/images, …/audio)."""
    r = s.doors.raw("POST", door + "?name=" + name, data, dict(HOST, **{"content-length": str(len(data))}))
    if r.status >= 300:
        raise AssertionError(r.text)


def page_of(name, target, body, files=()):
    @scene("exercises/kinds: " + name)
    def at(s):
        os.environ["PATH"] = ""
        s.door()
        one = document(s, front(name[:1].upper() + name[1:], target, body))
        for kind, f in files:
            file(s, "/studio/api/docs/%s/%s" % (one, kind), f, PNG if kind == "images" else CHIME)
        s.opens("/studio/doc/" + one)


# five that are scored and a card, each of another kind; the document is Arabic
SIX = """:::exercise fill-blanks
prompt: Complete [أنا]{tl}.
text: I [[v]] books.
- [v] read
- [ ] write
explanation-correct: Read is correct.
:::

:::exercise single-choice
prompt: Pick one.
- [ ] wrong
- [x] right
explanation-correct: The second answer is right.
explanation-incorrect: The first answer is wrong because it contradicts the page.
:::

:::exercise choose-all
prompt: Pick both.
- [x] a
- [ ] b
- [x] c
:::

:::exercise match-translations
prompt: Match.
- [سلام]{tl} => hello
- [كتاب]{tl} => book
:::

:::exercise construct-sentence
prompt: Order.
- [1] one
- [2] two
- [3] three
:::

:::exercise flashcard
card-type: jolly
front-primary: سؤال
front-secondary: suʾāl
back-primary: question
back-secondary: noun
:::"""
page_of("six exercises", "ar", SIX)
page_of("a line and a list in Spanish", "es", """:::exercise construct-sentence
prompt: Order.
- [1] uno
- [2] dos
- [3] tres
:::

:::exercise order-sentences
prompt: Order the lines.
- [1] uno
- [2] dos
:::""")
page_of("a passage in a prompt", "fa", """:::exercise true-false
prompt: |
  Decide whether each statement is True or False.
  [[دیروز دو شنبه بود.⏎امروز سه شنبه است.]{tl}]{no-bold}
- [فردا چهار شنبه است.]{tl} => true
:::""")
page_of("a long sentence in Arabic", "ar", ":::exercise construct-sentence\ncontent-direction: ltr\nprompt: Build it.\n" + "\n".join(
    "- [%d] [%s في المدينة الكبيرة القديمة]{tl}" % (i + 1, w) for i, w in enumerate(["الأول", "الثاني", "الثالث", "الرابع"])) + "\n:::")
page_of("three cards in Persian", "fa", """:::exercise flashcard
card-type: vocab
target: [کتاب]{tl}
reading: reading
transliteration: ketāb
meaning: book
:::

:::exercise flashcard
card-type: opposites
target: گرم
transliteration: garm
opposite: سرد
opposite-transliteration: sard
:::

:::exercise flashcard
card-type: vocab
target: ماه
meaning: moon
:::""")
page_of("typed answers", "ar", """:::exercise fill-blanks
prompt: Type it.
text: [أنا [[w]] الكتاب]{tl}
answer-mode: typed
hint: first-letter
- [w] [أَقْرَأُ]{tl}
- [w] [أطالع]{tl}
:::

""" + "A paragraph between them, long enough to push what follows down the page. " * 6 + """

:::exercise translate-sentence
prompt: Translate it.
text: I read the book.
- [x] [أنا أقرأ الكتاب.]{tl}
:::

:::exercise translate-sentence
prompt: And this one.
text: I read.
- [x] [أقرأ.]{tl}
- [x] [أنا أقرأ.]{tl}
:::""")
for code, answers in (("fa", ["می‌کنم"]), ("tr", ["İstanbul", "ılık"]), ("it", ["Città", "città"]), ("de", ["Straße"])):
    page_of("a typed blank, " + code, code, "\n\n".join(
        ":::exercise fill-blanks\ntext: [[w]]\nanswer-mode: typed\n- [w] [%s]{tl}\n:::" % a for a in answers))
page_of("a question with its own pictures and recordings", "ar", """:::exercise single-choice
prompt: Where is it?
image: images/map.png {width=40 align=center}
image-answer: images/key.png
audio: audio/where.mp3 {start=0.2 end=0.6}
audio-answer: audio/answer.mp3
explanation-correct: Yes, north.
explanation-incorrect: No, north.
- [x] north
- [ ] south
:::""", [("images", "map.png"), ("images", "key.png"), ("audio", "where.mp3"), ("audio", "answer.mp3")])


# flashcards that hold blocks and recordings: a document of them, on its page and in the editor
CARDS = """---
title: Cards with recordings
target: fa
---

![A recording on the page](audio/word.mp3){width=50 align=center offset=0}

:::exercise flashcard
card-type: jolly
front-primary: |
  ### سلام
  ![](audio/word.mp3)

  [ A Latin block on the card ]{la}
front-secondary: salâm
back-primary: |
  **hello**, the everyday greeting, as [the dictionary](https://example.org/) says.

  | Persian | English |
  |---|---|
  | سلام | hello |
  | خداحافظ | goodbye |

  - said on arriving
  - answered with سلام too
      - or with علیک سلام
back-secondary: |
  ![A recording on the back](audio/other.mp3){width=80 align=center offset=0}
:::

:::exercise flashcard
card-type: vocab
target: خداحافظ
meaning: goodbye
front-audio: audio/other.mp3
back-audio: audio/word.mp3
:::
"""


def cards(name, where):
    @scene("exercises/cards: " + name)
    def at(s):
        os.environ["PATH"] = ""
        s.door()
        one = document(s, CARDS)
        for f in ("word.mp3", "other.mp3"):
            file(s, "/studio/api/docs/%s/audio" % one, f, CHIME)
        s.opens("/studio/doc/%s%s" % (one, where))


cards("the page", "")
cards("the editor", "/edit")
