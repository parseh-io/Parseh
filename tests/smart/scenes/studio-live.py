# SPDX-License-Identifier: GPL-3.0-or-later
"""A document to be edited with its preview beside it or in a window of its own (page/studio-live.mjs)."""
import os

from scene import scene

TEXT = """---
title: Live preview
lang: en
target: fa
---

The cat sat. A cat again, and apple here.

## A section

Second paragraph: the word apple appears, and apple again, and apple a third time.

- list item one
- list item two with pear

[سلام دنیا]{tl} نوشته شد.

سلام دوباره دوست من.

:::exercise true-false
prompt: True or false?
- [پدر لیلا تکنولوژی را دوست دارد.]{tl} => false
:::

%s

Last paragraph, here at the end.
""" % "\n\n".join("Filler paragraph %d takes up room, so that the page is longer than the window." % (n + 1) for n in range(40))
# one that takes little room on the page at first and much later: the page gets room above it to stand beside the text
LONG = TEXT.split("Filler")[0] + "One paragraph\n" + "\n".join("of many short lines, the %dth" % n for n in range(60)) + "\n\n" + "\n\n".join("## A heading, the %dth" % n for n in range(30)) + "\n"


def live(name, where, text=None):
    @scene("studio/live: " + name)
    def at(s):
        os.environ["PATH"] = ""                     # what a scene asks for starts no program
        d = s.door()
        s.note("text", TEXT)
        ident = s.note("doc", d.post("/studio/api/docs", {"markdown": text() if text else TEXT}).json["meta"]["id"])
        s.opens(where % ident)


live("the editor", "/studio/doc/%s/edit")
live("the preview, alone", "/studio/doc/%s?live=1")
live("the document read", "/studio/doc/%s")
live("a long document edited", "/studio/doc/%s/edit", lambda: LONG)
