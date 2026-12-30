# SPDX-License-Identifier: GPL-3.0-or-later
"""A document with an exercise of every kind, for "Check as I answer" (page/exercises-autocheck.mjs)."""
import os

from scene import scene

EVERY = """---
title: Check as I answer
target: it
---

:::exercise single-choice
prompt: SINGLE which is right?
- [x] right
- [ ] wrong
explanation-correct: SINGLE-RIGHT said.
explanation-incorrect: SINGLE-WRONG said.
:::

:::exercise true-false
prompt: TWOQ decide.
- The sky is blue. => true
- Fire is cold. => false
:::

:::exercise fill-blanks
prompt: BLANKS fill them.
text: A [[one]] and a [[two]].
- [one] cat
- [two] dog
- [ ] bird
:::

:::exercise match-translations
prompt: MATCH them.
- uno => one
- due => two
:::

:::exercise choose-all
prompt: ALL pick every right one.
- [x] yes one
- [x] yes two
- [ ] no
:::

:::exercise order-sentences
prompt: ORDER them.
- [1] first
- [2] second
- [3] third
:::

:::exercise follow-up
prompt: CHAIN look.
::::exercise single-choice
prompt: STEPONE which?
- [x] a
- [ ] b
::::
::::exercise true-false
- yes => true
::::
:::

:::exercise flashcard
card-type: vocab
target: [binario]{tl}
meaning: platform
:::
"""


@scene("exercises/autocheck")
def every(s):
    os.environ["PATH"] = ""
    d = s.door()
    s.opens("/studio/doc/" + s.note("doc", d.post("/studio/api/docs", {"markdown": EVERY}).json["meta"]["id"]))
