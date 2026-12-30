# SPDX-License-Identifier: GPL-3.0-or-later
"""A document with formulae in it: in a line, on their own, and in an exercise (page/studio-math.mjs)."""
import os

from scene import scene

BODY = """
# Formule

Einstein wrote [E=mc^2]{math} on the board, and an interval [x \\in [0,1]]{math} too.

:::math
\\int_0^1 x^2\\,dx = \\tfrac13
:::

:::exercise fill-blanks
prompt: Completa
text: La derivata di [x^2]{math} è [[d]].
- [d] [2x]{math}
:::
"""


PERSIAN = """
A formula stands in a sentence that is read right to left.

:::exercise fill-blanks
prompt: کامل کنید
content-direction: rtl
text: مشتق [x^2+1]{math} برابر است با [[d]].
- [d] [2x]{math}
:::
"""


def of(name, front, where, body=BODY):
    @scene("studio/math: " + name)
    def at(s):
        os.environ["PATH"] = ""
        s.door()
        doc = s.note("doc", s.doors.post("/studio/api/docs", {"markdown": "---\ntitle: Maths\n%s\n---\n%s" % (front, body)}).json["meta"]["id"])
        s.opens("/studio/doc/%s%s" % (doc, where))


of("an Italian document", "target: it", "")
of("a document in Persian", "lang: fa\ntarget: fa", "", PERSIAN)
of("the editor", "target: it", "/edit")
