# SPDX-License-Identifier: GPL-3.0-or-later
"""The direction the studio's source is written in (page/studio-editor-dir.mjs): documents in the four ways a page's prose and
the language it teaches can go."""
import os

from scene import scene

PARA = ("فعل [to take off]{tl} یعنی «بلند شدن» هواپیما، یا «درآوردن» لباس. مثال: [The plane took off at six.]{tl} این جمله را چند بار "
        "بخوانید تا خوب یاد بگیرید.")
# a Persian writing to teach English
PERSIAN = """---
title: English for Persians
lang: fa
target: en
---

:::exercise flashcard
prompt: این واژه را به یاد بسپارید.
card-type: vocab
target: [to take off]{tl}
meaning: بلند شدن، درآوردن
context: The plane took off at six.
:::
""" + "".join("\n## درس %d\n\n%s\n\n- [to give up]{tl} = دست کشیدن\n- [to find out]{tl} = فهمیدن\n\n%s %s\n" % (i, PARA, PARA, PARA) for i in range(1, 9))
ENGLISH = """---
title: Persian for English speakers
lang: en
target: fa
---

## Greetings

The everyday greeting is سلام, answered with سلام too.

خداحافظ is what is said on leaving.
"""
ARABIC = """---
title: Le français pour les arabophones
lang: ar
target: fr
---

## التحية

نقول [bonjour]{tl} في الصباح و[bonsoir]{tl} في المساء.
"""
JAPANESE = """---
title: Giapponese per italiani
lang: it
target: ja
---

## Saluti

Si dice [こんにちは]{kana:こんにちは translit:konnichiwa} di giorno.
"""


@scene("studio/direction")
def documents(s):
    os.environ["PATH"] = ""
    d = s.door()
    s.note("para", PARA)
    for name, text in (("Persian", PERSIAN), ("Arabic", ARABIC), ("English", ENGLISH), ("Japanese", JAPANESE)):
        s.note(name, d.post("/studio/api/docs", {"markdown": text}).json["meta"]["id"])
