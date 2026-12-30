# SPDX-License-Identifier: GPL-3.0-or-later
"""A document of the studio with a link of every kind, and all it is shown in: its page, its editor, the file exported for a website; and a
deck's page, where the row of an exercise names the document it is from."""
import os

from scene import scene

TEXT = """---
title: A page of links
subtitle: What the page says below its title
lang: it
target: it
---

A [link to a site](https://example.org/a) and one [to another document](doc:The other page), in a line of text.

> In a quotation, a [link to a site](https://example.org/b).

## First section

A note.[^1]

### A part of it

- in a list, a [link to a site](https://example.org/c)

[^1]: The note, with a [link to a site](https://example.org/d).

## Second section

:::exercise single-choice
prompt: Which is it? See [the site](https://example.org/e).
- [x] [sì]{tl}
- [ ] [no]{tl}
:::
"""


def made(s):
    os.environ["PATH"] = ""
    d = s.door()
    d.post("/studio/api/docs", {"markdown": "---\ntitle: The other page\nlang: it\ntarget: it\n---\n\nThe other page.\n"})
    return d.post("/studio/api/docs", {"markdown": TEXT, "tags": ["links"]}).json["meta"]["id"]


@scene("studio/links")
def _(s):
    doc = made(s)
    deck = s.doors.post("/exercises/api/decks", {"name": "Of the links", "lang": "it"}).json["deck"]
    at = "/exercises/deck/%(folder)s/%(slug)s/" % deck
    s.note("copied", s.doors.post("/exercises/api/decks/%(folder)s/%(slug)s/copy" % deck, {"doc_id": doc, "ordinal": 1, "subtype": "single-choice"}).status)
    s.note("at", {"its page": "/studio/doc/" + doc, "its editor": "/studio/doc/%s/edit" % doc, "the file exported for a website": "/studio/download/%s/html" % doc,
                  "a deck": at, "the library": "/studio/", "the prompt page": "/studio/prompt"})
