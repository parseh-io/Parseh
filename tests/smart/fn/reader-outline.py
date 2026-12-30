# SPDX-License-Identifier: GPL-3.0-or-later
"""Chapters and sections named in the .tex, in every language (lib/structure.py), and the paragraphs the page is told of."""
import json
import re
import shutil

import scene
from fn import ROOT, test
S = scene.LOADED["reader-shelf"]
CODES = ("ar", "ca", "de", "en", "es", "fa", "fr", "hi", "it", "ja", "tr", "zh")


def shape(d):
    import texparse
    ch = texparse.parse_chapter(str(d / "ch1.tex"))
    return ch, [[p.no for p in ch.paragraphs], [s.label for s in ch.subs], len(texparse.all_chunks([ch]))]


@test("a chapter named and a section started move nothing of the book, in every language")
def _(t):
    import structure
    got, want = {}, {}
    for src in sorted((ROOT / "tests/fixtures/books").glob("*/mini-*")):
        code = src.name[5:]
        d = t.tmp / src.name
        shutil.copytree(src, d, ignore=shutil.ignore_patterns("reader", "audio"))
        before = shape(d)[1]
        structure.set_chapter_name(str(d), 1, "Water & Waste")
        structure.set_section(str(d), 1, 2, "The Spillway")
        ch, after = shape(d)
        got[code] = [after == before, ch.name, {str(p.no): p.section for p in ch.paragraphs if p.section}]
        want[code] = [True, "Water \\& Waste", {"2": "The Spillway"}]
    t.eq(sorted(got), sorted(CODES), "every language has its book")
    t.eq({c: v for c, v in got.items() if v != want[c]}, {}, "the names are where they were asked for, and every number is as it was")


@test("a reader names every paragraph it has, and each once, in every language")
def _(t):
    t.shelf("readers")
    odd = {}
    for code in CODES + ("lazy-fa", "lazy-ar"):
        page = S.text_of(t, code)
        named = json.loads(re.search(r"PARAS\s*=\s*(\[.*?\]);", page, re.S)[1])
        here = re.findall(r'class="para[^"]*"[^>]*data-p="([^"]+)"', page)
        spans = [n for _k, a, b in named for n in range(a, b + 1)]
        if [k for k, _a, _b in named][:len(here)] != here or not here or spans != list(range(len(spans))):
            odd[code] = [named, here]
    t.eq(odd, {}, "the page's list is the page's paragraphs, in order, and no line is left out")
