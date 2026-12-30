# SPDX-License-Identifier: GPL-3.0-or-later
"""The line of words under a piece; words cut by themselves.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import json
import os
import shutil
import sys
import tempfile

import whole as W
from fn import test
from whole import check, LIB, ROOT, skip


def test_wordline():
    """The word line's three parsers against one fixture: lib/wordline.py
    here, lib/wordline.lua through texlua, lib/wordline.js through deno.
    Compared by code, never by sentence."""
    import languages
    import wordline as W
    F = json.load(open(os.path.join(ROOT, "tests", "fixtures", "wordline.json"), encoding="utf-8"))

    def parsed(line):
        try:
            return [list(p) for p in W.parse(line)]
        except W.WordsError as e:
            return e.code
    for c in F["parse"]:
        check(parsed(c["line"]) == c.get("error", c.get("words")),
              "wordline.py parses %r" % c["line"], repr(parsed(c["line"])))
    for c in F["render"]:
        try:
            got = W.render([tuple(p) for p in c["words"]])
        except W.WordsError as e:
            got = e.code
        check(got == c.get("error", c.get("line")), "wordline.py renders %r" % c["words"], repr(got))
    for c in F["align"]:
        try:
            got = [list(s) for s in W.align(c["fa"], [tuple(p) for p in c["words"]])]
        except W.WordsError as e:
            got = e.code
        check(got == c.get("error", c.get("spans")), "wordline.py aligns %r" % c["fa"], repr(got))
    for c in F["check"]:
        errs, warns = W.check(c["fa"], c["line"], languages.get(c["lang"]), c.get("reading", ""),
                              c.get("reorders", False), c.get("door", "book"))
        got = [[e.code for e in errs], [w.code for w in warns]]
        check(got == [c["errors"], c["warnings"]],
              "wordline.py checks %s %r" % (c["lang"], c["line"]), "%r %s" % (got, errs + warns))
    for c in F["divide"]:
        a, b, notes = W.divide(c["line"], c["a"])
        check((a, b, len(notes)) == (c["first"], c["second"], c["notes"]),
              "wordline.py divides %r after %r" % (c["line"], c["a"]), repr((a, b, notes)))

    # lib/wordline.js on the same fixture: core-whole.mjs; lib/wordline.lua: journey/core-programs.mjs


def test_words():
    """The automatic cut: always a proposal that rejoins its text, where the
    analyzers are installed in the running Python, and nothing where not."""
    import languages
    import segmenter
    import words
    import wordline as W
    for code, text in (("ja", "山へ柴刈りに、"), ("zh", "我想要一杯茶")):
        if not words.available(code):
            skip("%s: %s is not importable in %s -- nothing cut"
                 % (code, segmenter.about(code)["packages"], sys.executable))
            check(words.line(text, code) == "", "%s: no analyzer, so no proposal" % code)
            continue
        L = languages.get(code)
        for sample, want in {
                "ja": (("おじいさんとおばあさんが住んでいました。",
                        "おじいさん と おばあさん が 住んでいました(すんでいました) 。"),
                       ("今日は良い天気ですね", "今日(きょう) は 良い(よい) 天気(てんき) です ね"),
                       # a number and its counter are one word, read with the counter's sound (a0.8.5, J3)
                       ("テレビを15台買った", "テレビ を 15台(じゅうごだい) 買った(かった)")),
                "zh": (("请等一下", "请(qǐng) 等(děng) 一下(yíxià)"),
                       ("我要一杯茶", "我(wǒ) 要(yào) 一(yì) 杯(bēi) 茶(chá)"),
                       ("西安 很好", None))}[code]:
            got = words.line(sample, code)
            if want is not None:
                check(got == want, "%s cuts %s" % (code, sample), got)
            errs, _ = W.check(sample, got, L, door=W.VIDEO)
            check(got and not errs, "%s: the proposal for %s rejoins its text" % (code, sample),
                  "%r %s" % (got, errs))
        check("xī'ān" in words.line("西安", code) if code == "zh" else True,
              "zh: a syllable opening on a vowel is set off by an apostrophe (xī'ān)")


@test("the line of words under a piece")
def _(t):
    W.use(t)
    test_wordline()


@test("words cut by themselves")
def _(t):
    W.use(t)
    test_words()
