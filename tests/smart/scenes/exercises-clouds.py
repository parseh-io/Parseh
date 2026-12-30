# SPDX-License-Identifier: GPL-3.0-or-later
"""A sentence with blanks and words to match (page/exercises-clouds.mjs): on a document's page, in a deck and in the file
exported for a website."""
import os

import scene as S
from scene import scene

FILL = """:::exercise fill-blanks
prompt: Complete the sentence with the past of [go]{tl} and of [buy]{tl}.
text: [Yesterday I [[go]] to the market and [[buy]] two apples.]{tl}
- [go] [went]{tl}
- [buy] [bought]{tl}
- [ ] [goed]{tl}
:::"""
MATCH = """:::exercise match-translations
prompt: Match each British word with the American one.
- [flat]{tl} => [apartment]{tl}
- [lift]{tl} => [elevator]{tl}
- [biscuit]{tl} => [cookie]{tl}
:::"""


def door(s):
    os.environ["PATH"] = ""
    s.door()


@scene("exercises/clouds: a document")
def page(s):
    door(s)
    K = S.LOADED["exercises-kinds"]
    one = K.document(s, K.front("Clouds", "en", "Some text first.\n\n" + FILL + "\n\n" + MATCH))
    s.note("file", "/studio/download/%s/html" % one)
    s.opens("/studio/doc/" + one)


def deck(name, exercise, where):
    @scene("exercises/clouds: " + name)
    def at(s):
        door(s)
        s.opens("/exercises/deck/%s/%s" % (S.LOADED["exercises-decks"].deck(s, "Clouds", "en", [(exercise, [])]), where))


deck("blanks, studied", FILL, "study")
deck("words to match, crammed", MATCH, "cram#all")
