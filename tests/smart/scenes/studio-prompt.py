# SPDX-License-Identifier: GPL-3.0-or-later
"""The studio's prompt page, and the dialog that asks a chatbot for exercises (page/studio-prompt.mjs)."""
import json
import os

from scene import scene

# a table, a word coloured in parts and one exercise: what the dialog finds the page to use
LESSON = """---
title: A page
target: fa
---

## کتاب | ketâb | عربی | = *book*

| a | b |
|---|---|
| 1 | 2 |

The middle of the word: [[ک[تا]{crimson}ب]].

:::exercise fill-blanks
prompt: Fill the blank
text: این [[کتاب]] است
:::
"""


@scene("studio/prompt")
def prompt(s):
    s.door()
    s.opens("/studio/prompt")


@scene("studio/prompt: one of your own, copied whole")
def own(s):
    d = s.door()
    r = d.post("/studio/api/prompts/save", {"surface": "studio-doc", "name": "Mine", "kind": "replace", "text": "Write me a poem."})
    if not r.json.get("ok"):
        raise AssertionError(r.text)
    s.note("prompt", r.json["id"] if "id" in r.json else r.json["prompt"]["id"])
    s.opens("/studio/prompt")


def anki(tree, name, lang, n):
    """A deck of cards as Parseh keeps it beside its videos."""
    folder = tree / "anki-decks" / {"fa": "persian", "ja": "japanese"}[lang] / name.lower().replace(" ", "-")
    (folder / "cards").mkdir(parents=True)
    (folder / "deck.json").write_text(json.dumps({"name": name, "lang": lang}), encoding="utf-8")
    for i in range(n):
        (folder / "cards" / ("%d.json" % i)).write_text(json.dumps({"fa": "واژه‌ی %d" % i, "tr": "vâže", "en": "word %d" % i}), encoding="utf-8")


@scene("studio/prompt: the dialog")
def dialog(s):
    os.environ["PATH"] = ""
    d = s.door()
    d.serve.studio.ANKI_DIR = s.tree / "anki-decks"
    anki(s.tree, "Persian basics", "fa", 2)
    anki(s.tree, "Persian verbs", "fa", 1)
    anki(s.tree, "Japanese nouns", "ja", 1)
    s.opens("/studio/doc/%s/edit" % d.post("/studio/api/docs", {"markdown": LESSON}).json["meta"]["id"])
