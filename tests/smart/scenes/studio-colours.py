# SPDX-License-Identifier: GPL-3.0-or-later
"""A document with words coloured in parts, in its editor, and the page it is exported as (page/studio-colours.mjs)."""
import os

from scene import scene

SOURCE = """---
title: Partial colour
lang: en
target: fa
---

Plain کتاب and العربية and decomposed e\u0301. Clusters نَ, कि, \u304b\u3099 and \U0001F469\u200d\U0001F4BB.

Segment [[ک[ت]{crimson}[ا]{indigo}ب]]{translit:ketāb} beside کتاب.
Arabic [[ا[لعر]{violet}بية]]{translit:al-ʿarabiyya} beside العربية.
"""


def of(name, fill):
    @scene("studio/colours: " + name)
    def at(s):
        os.environ["PATH"] = ""
        s.door()
        fill(s, s.doors.post("/studio/api/docs", {"markdown": SOURCE}).json["meta"]["id"])


of("the editor", lambda s, doc: s.opens("/studio/doc/%s/edit" % doc))
of("the exported page", lambda s, doc: s.note("file", "/studio/download/%s/html" % doc))
