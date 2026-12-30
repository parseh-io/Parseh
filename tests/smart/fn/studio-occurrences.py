# SPDX-License-Identifier: GPL-3.0-or-later
"""A word coloured where it stands, asked by the routes a page asks (markdown/app/server.py api_color, api_recolor), and a word that
stands beside a formula, in every language's starter.  How the page and the source count a word's places, construct by construct:
tests/test_run_occurrences.py; the editors a person opens over a word: page/studio-occurrences.mjs."""
import re
from html import unescape

import door
from fn import ROOT, test

door.paths()
STARTERS = ROOT / "markdown" / "exlex" / "starters"


def changed(before, after):
    a, b = before.split("\n"), after.split("\n")
    return [b[i] for i in range(len(b)) if a[i] != b[i]] if len(a) == len(b) else ["%d lines are %d" % (len(a), len(b))]


@test("the second place of a word, coloured by the routes")
def _(t):
    d = t.door()
    md = (STARTERS / "fr.md").read_text(encoding="utf-8")
    doc = d.post("/studio/api/docs", {"markdown": md}).json["meta"]["id"]
    want = ["- [le]{tl} + [homme]{tl} \\=> [l'homme]{teal}, because the h is silent. => true"]
    # (the first is in a note written above it)
    r = d.post("/studio/api/docs/%s/color" % doc, {"text": "l'homme", "occurrence": 1, "color": "teal"})
    t.eq((r.status, changed(md, d.get("/studio/api/docs/" + doc).json["markdown"])), (200, want), "in a document that is kept, it alone changes")
    r = d.post("/studio/api/recolor", {"markdown": md, "text": "l'homme", "occurrence": 1, "color": "teal"})
    t.eq((r.status, changed(md, r.json["markdown"])), (200, want), "and in a text not saved yet")


@test("a word coloured beside a formula")
def _(t):
    import htmlgen
    import store
    maths = lambda html: [unescape(x) for x in re.findall(r'data-tex="([^"]*)"', html)]
    words = lambda html: re.sub(r"<[^>]*>", "", html)
    asked = {}
    for f in sorted(STARTERS.glob("*.md")):
        md = f.read_text(encoding="utf-8")
        html = htmlgen.render_document(md)["html"]
        for p in re.findall(r"<p\b.*?</p>", html, re.S):
            if 'class="math"' not in p:
                continue
            for word, occ in re.findall(r'data-fa="([^"]*)" data-occ="(\d+)"', p):
                after = htmlgen.render_document(store.recolor_markdown(md, unescape(word), int(occ), "teal"))["html"]
                asked.setdefault(f.stem, []).append(("%s #%s" % (unescape(word), occ), maths(after) == maths(html), words(after) == words(html),
                                                    len(re.findall("fac-teal", after)) - len(re.findall("fac-teal", html))))
    t.eq(sorted(set(["fa", "hi", "ja", "zh"]) - set(asked)), [], "words stand beside formulae in the languages whose words need no mark")
    for code, got in asked.items():
        t.eq([x for x in got if x[1:] != (True, True, 1)], [], "%s: each of them takes the colour, and every formula and every word is still drawn as it was" % code)
