# SPDX-License-Identifier: GPL-3.0-or-later
"""WORDS IN A CHUNK, AS THE BUILD WRITES THEM (lib/tex2html.py worded): in every language's book, and in a language that has none.  What the page does with them: page/reader-words.mjs."""
import json
import re

import languages
import tex2html
from fn import test
from scene import LOADED

READERS = LOADED["reader-shelf"]


@test("the languages divided into words, and the others")
def _(t):
    t.shelf("readers")
    for code in ("ar", "ca", "de", "en", "es", "fa", "fr", "hi", "it", "ja", "tr", "zh"):
        html = READERS.text_of(t, code)
        rows = json.loads(re.search(r"const SRC=(.*?);</script>", html, re.S).group(1))
        t.eq([{len(r) for r in rows}, 'id="chwordsrow"' in html], [{7}, bool(languages.get(code).words)], code + ": every chunk has a place for its line; the sheet has a row for words where the language is divided into them")
        t.ok(html.index("/lib/wordline.js") < html.index("/lib/parseh.js"), code + ": what reads a line is there before the page that draws it")
    tex2html.set_lang("fa")
    t.eq(tex2html.worded("آب", "آب"), None, "a language with no words of this kind draws none")
