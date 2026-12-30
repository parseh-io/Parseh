# SPDX-License-Identifier: GPL-3.0-or-later
"""The studio's documents, for its pages (page/studio-*.mjs, page/print-*.mjs): each scene a library of its own, empty but
for what it is about."""
import os
import urllib.parse

from scene import scene

LESSON = """---
title: Persian at the bookshop
lang: en
target: fa
---

# Persian at the bookshop

A short lesson for a learner who reads the script already. Every Persian line is marked as the language
being learnt, so it is drawn right to left in its own face, whatever the prose around it does.

## The words

[کتاب]{tl} — a book. The middle letters coloured: [[ک[تا]{crimson}ب]]{translit:ketāb}.

[کتاب‌فروشی]{tl} — a bookshop; the half-space keeps [کتاب]{tl} and [فروشی]{tl} one word.[^1]

[ورق زدن]{tl} — to leaf through.

## At the counter

The customer asks for a book and the bookseller answers. Read the lines aloud before you look at the glosses.

[سلام، این کتاب را دارید؟]{tl} — Hello, do you have this book?

[بله، در قفسه‌ی دوم است.]{tl} — Yes, it is on the second shelf.

کتاب را باز کن. A line typed without its mark, to be wrapped by touch.

## A picture of the shelf

::::latex
\\begin{tikzpicture}
  \\draw (0,0) rectangle (4,2);
  \\draw (0,1) -- (4,1);
\\end{tikzpicture}
::::

The two shelves are [2 \\times 1.2]{math} metres.

## Practise

:::exercise single-choice
prompt: What does [کتاب‌فروشی]{tl} mean?
- [x] a bookshop
- [ ] a library
- [ ] a bookshelf
:::

## More reading

The bookshop is a good place to hear everyday Persian: the questions are short and the answers are polite.
Many shops have a corner of children's books, which are the easiest to begin with, and a shelf of poetry, which
is the hardest and the most loved. Ask for [حافظ]{tl} and you will be shown a dozen editions.

When you pay, the bookseller may say [قابلی ندارد]{tl}, "it is not worthy of you"; it is politeness, and you
pay all the same.

[^1]: ZWNJ, the zero-width non-joiner, is typed with the insert row's ZWNJ button.
"""
PERSIAN = """---
title: سلام، از نو
lang: fa
---

# سلام و احوالپرسی

[سلام! حال شما چطور است؟]{tl}

یک.

دو.

:::exercise single-choice
prompt: What does [ممنون]{tl} mean?
- [x] thank you
- [ ] hello
:::
"""


def doc(s, markdown, note="doc"):
    r = s.doors.post("/studio/api/docs", {"markdown": markdown}).json
    return s.note(note, (r.get("meta") or r)["id"])


def draft(s, key, value):
    r = s.doors.put("/__drafts/" + urllib.parse.quote(key, safe=""), {"value": value})
    if r.status != 200:
        raise AssertionError(r.text)


def no_programs():
    """A device's PATH: none of what a computer has (no LaTeX, no ffmpeg, no pdftotext)."""
    os.environ["PATH"] = ""


def on_the_device(name, markdown, where="edit", more=None):
    """A document in the app mode's studio, its editor (or its page) open."""
    @scene("studio/app: " + name)
    def at(s):
        no_programs()
        s.door(app=True)
        one = doc(s, markdown)
        if more:
            more(s, one)
        s.opens({"edit": "/studio/doc/%s/edit", "page": "/studio/doc/%s", "shelf": "/studio/%.0s"}[where] % one)
    return at


on_the_device("the lesson", LESSON)
on_the_device("the lesson, and another document", LESSON,
              more=lambda s, _one: doc(s, "---\ntitle: A taken name\nlang: en\ntarget: fa\n---\n\nAnother.\n", "other"))
kept = lambda s, one: draft(s, "editor:/studio/doc/" + one, {"text": LESSON + "\nKept as a draft.\n", "sel": [0, 0], "pane": "a", "scroll": 0})
on_the_device("the lesson, half written: its page", LESSON, "page", kept)
on_the_device("the lesson, half written: the shelf", LESSON, "shelf", kept)
on_the_device("a Persian document", PERSIAN)
on_the_device("a Persian document, its text read right to left", "---\ntitle: Persian face\nlang: fa\ntarget: fa\n---\n\nسلام دنیا، این یک متن است.\n\nدو.\n\nسه.\n\nچهار.\n")
on_the_device("English about Italian", "---\ntitle: Quotes\nlang: en\ntarget: it\n---\n\n# Quotes\n\nOne line.\n\nTwo.\n\nThree.\n\nFour.\n\nFive.\n")
on_the_device("a drawing nobody has drawn", "---\ntitle: Undrawn here\nlang: en\n---\n# Undrawn here\n\nOne.\n\n::::latex\n\\fbox{no partner}\n::::\n")
# a letter of three bytes: over the 2 MB a draft holds in a third of the letters, so the browser has a third to lay out
on_the_device("a document of 2.1 MB", "---\ntitle: A very long note\nlang: ja\n---\n# Long\n\n" + ("長い本の一行、とても長い覚え書き。" * 700 + "\n\n") * 60)


@scene("studio/app: a book", shelf="device")
def book(s):
    no_programs()
    s.door(app=True)
    s.opens(s.made()["readers"]["en"])
