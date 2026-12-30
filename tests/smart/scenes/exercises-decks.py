# SPDX-License-Identifier: GPL-3.0-or-later
"""Decks of exercises, for the exercise pages (page/exercises-*.mjs): each scene a store of its own."""
import os

from scene import scene

# the seven first exercises of the deck, and each one's tags
ENGLISH = [
    (""":::exercise flashcard
card-type: vocab
target: [knight]{tl}
transliteration: naɪt
meaning: a soldier of high rank in the Middle Ages, who fought on horseback
context: [The knight rode home through the night.]{tl}
:::""", ["words"]),
    (""":::exercise single-choice
prompt: Which article goes before [apple]{tl}?
- [ ] [a]{tl}
- [x] [an]{tl}
- [ ] [the both]{tl}
explanation-correct: [an]{tl} comes before a vowel sound.
:::""", ["grammar"]),
    (""":::exercise fill-blanks
prompt: Complete the sentence with the past of [go]{tl} and of [buy]{tl}.
text: [Yesterday I [[go]] to the market and [[buy]] two apples.]{tl}
- [go] [went]{tl}
- [buy] [bought]{tl}
- [ ] [goed]{tl}
:::""", ["grammar", "verbs"]),
    (""":::exercise order-sentences
prompt: Put the steps in order.
- [1] [First, wash the apple.]{tl}
- [2] [Next, cut it into four pieces.]{tl}
- [3] [Finally, eat the pieces.]{tl}
:::""", []),
    (""":::exercise match-translations
prompt: Match each British word with the American one.
- [flat]{tl} => [apartment]{tl}
- [lift]{tl} => [elevator]{tl}
- [biscuit]{tl} => [cookie]{tl}
:::""", ["words"]),
    (""":::exercise true-false
prompt: True or false?
- A [flat]{tl} is an [apartment]{tl}. => true
- A [lift]{tl} is a [biscuit]{tl}. => false
:::""", []),
    (""":::exercise flashcard
card-type: vocab
target: [night]{tl}
meaning: the dark part of the day
:::""", ["words"]),
]


def deck(s, name, lang, exercises, note="deck"):
    """A deck made through the deck's own door; its path is noted, and its exercises' ids."""
    made = s.doors.post("/exercises/api/decks", {"name": name, "lang": lang}).json["deck"]
    api = "/exercises/api/decks/" + made["path"]
    ids = []
    for markdown, tags in exercises:
        r = s.doors.post(api + "/items", {"markdown": markdown, "tags": tags})
        if r.status != 201:
            raise AssertionError(r.text)
        ids += [i["id"] for i in r.json["items"]]
    s.note(note + "-ids", ids)
    return s.note(note, made["path"])


def on_the_device(name, page="", exercises=ENGLISH):
    @scene("exercises/app: " + name)
    def at(s):
        os.environ["PATH"] = ""                     # a device's: no LaTeX, no ffmpeg
        s.door(app=True)
        path = deck(s, "Everyday English", "en", exercises)
        s.opens("/exercises/deck/%s/%s" % (path, page))


on_the_device("a deck")
on_the_device("a deck, studying", "study")
on_the_device("a deck, cramming", "cram#all", ENGLISH[:1])
on_the_device("a deck of one choice, cramming", "cram#all", ENGLISH[1:2])


@scene("exercises/app: the decks")
def the_decks(s):
    s.door(app=True)
    deck(s, "Everyday English", "en", ENGLISH)
    s.opens("/exercises/")
