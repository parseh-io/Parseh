# SPDX-License-Identifier: GPL-3.0-or-later
"""Documents for the form of follow-up questions, in the editor (page/exercises-chain.mjs)."""
import scene as S
from scene import scene

DOC = """---
title: Chain form
target: it
---

Intro.

:::exercise single-choice
prompt: Where are the speakers?
- [ ] at home
- [x] at the station
:::

:::exercise true-false
- The train leaves at nine. => false
:::

:::exercise yes-no
- Is the platform the second? => yes
:::

:::exercise flashcard
card-type: vocab
target: [binario]{tl}
meaning: platform
:::
"""
CHAIN = """:::exercise follow-up
prompt: Read the dialogue.
explanation-incorrect: Read it again.
::::exercise single-choice
prompt: Where?
- [x] at the station
- [ ] at home
::::
::::exercise true-false
prompt: Decide.
- The train is late. => true
::::
::::exercise flashcard
card-type: vocab
target: [binario]{tl}
meaning: platform
::::
:::
"""
# the first step's drawing is fenced as one is on a page of its own, the second's one colon deeper
DRAWN = r"""---
title: Chain with drawings
target: it
---

:::exercise follow-up
prompt: Look at the two drawings, then answer about them.
::::exercise single-choice
prompt: |
  Which one is it?
  ::::latex
  \textbf{ciao} $E=mc^2$
  ::::
- [x] ciao
- [ ] addio
::::
::::exercise true-false
prompt: |
  Decide.
  :::::latex
  \textit{arrivederci}
  :::::
- It is a greeting. => true
::::
:::
"""


def written(name, markdown):
    @scene("exercises/chain: " + name)
    def at(s):
        L = S.LOADED["studio-latex"]
        L.a_tex(s)
        s.note("source", markdown)
        s.opens("/studio/doc/" + L.document(s, markdown) + "/edit")


written("four exercises", DOC)
written("four exercises and a follow-up", DOC + "\n" + CHAIN)
written("a follow-up with drawings", DRAWN)
