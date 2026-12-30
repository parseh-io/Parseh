# SPDX-License-Identifier: GPL-3.0-or-later
"""A document's exercises and the decks they are copied into (page/exercises-copying.mjs)."""
import os

import scene as S
from scene import scene

# the fourth is larger than a deck takes, the picture of the sixth is not there, the seventh has no answer
DOC = """A word: کتاب = *book*.

:::exercise fill-blanks
prompt: Complete it.
text: I [[v]] books.
- [v] read
- [ ] write
:::

:::exercise single-choice
prompt: Pick one.
- [ ] wrong
- [x] right
:::

:::exercise choose-all
prompt: Pick both.
- [x] a
- [ ] b
- [x] c
:::

:::exercise match-translations
prompt: Match these. """ + "A long passage. " * 4200 + """
- [سلام]{tl} => hello
- [کتاب]{tl} => book
:::

:::exercise construct-sentence
prompt: Order.
- [1] one
- [2] two
:::

:::exercise flashcard
card-type: vocab
target: گربه
meaning: cat
front-image: images/cat.png
:::

:::exercise single-choice
prompt: Nothing is right.
- [ ] this
- [ ] that
:::
"""


@scene("exercises/copying: a document and its decks")
def document(s):
    D, K = S.LOADED["exercises-decks"], S.LOADED["exercises-kinds"]         # (read after this file)
    os.environ["PATH"] = ""
    s.door()
    choice = DOC[DOC.index(":::exercise single-choice"):]
    D.deck(s, "Persian basics", "fa", [], "basics")
    D.deck(s, "Verbs", "fa", [(choice[:choice.index("\n:::\n") + 5], [])], "verbs")
    D.deck(s, "English words", "en", [], "english")
    s.opens("/studio/doc/" + K.document(s, K.front("Exercises to copy", "fa", DOC)))


@scene("exercises/copying: a note beside a book")
def note(s):
    os.environ["PATH"] = ""
    s.door()
    book = s.tree / "root" / "books" / "persian" / "tale"
    book.mkdir(parents=True)
    (book / "book.json").write_text('{"title": "A tale", "lang": "fa"}', encoding="utf-8")
    shelf = s.note("shelf", "/books/persian/tale/notes")
    two = DOC[DOC.index(":::exercise fill-blanks"):DOC.index(":::exercise choose-all")]
    made = s.doors.post(shelf + "/api/docs", {"markdown": S.LOADED["exercises-kinds"].front("Notes on a tale", "fa", two)})
    S.LOADED["exercises-decks"].deck(s, "Persian basics", "fa", [], "basics")
    s.opens("%s/doc/%s" % (shelf, s.note("doc", made.json["meta"]["id"])))
