# SPDX-License-Identifier: GPL-3.0-or-later
"""A VOCABULARY LINE AS THE COMPUTER READS IT (lib/texparse.py, lib/tex2html.py, lib/chunkdiv.py), and a book's vocabulary with
each chunk's address (lib/vocab.py).  The cases are tests/fixtures/vocline.json, which fn/reader-vocab.mjs holds the page to."""
import json
import re

import scene
from fn import ROOT, test
V = scene.LOADED["reader-vocab"]

CASES = json.loads((ROOT / "tests/fixtures/vocline.json").read_text(encoding="utf-8"))


def differ(cases, got, want):
    return [(c["lang"], c["voc"], got(c)) for c in cases if got(c) != want(c)][:3]


@test("vocabulary: a line in macros, read by the computer")
def _(t):
    cases = CASES["cases"]
    read = lambda c: V.read(c["voc"], c["lang"])
    good = [c for c in cases if "error" not in c]
    t.eq(differ(good, lambda c: read(c)["runs"], lambda c: c["runs"]), [], "each is cut into its words, sounds and text")
    t.eq(differ(good, lambda c: read(c)["html"], lambda c: c["html"]), [], "and drawn with each part in its language and direction")
    t.eq(differ(good, lambda c: read(c)["text"], lambda c: c["text"]), [], "and said as plain text")
    t.eq(differ(cases, lambda c: read(c)["macro"], lambda c: c["macro"]), [], "a line in macros is known from a plain one")
    t.eq(differ([c for c in cases if "error" in c], lambda c: read(c).get("error"), lambda c: c["error"]), [],
         "one with a group missing, or never closed, is refused")


@test("vocabulary: a line cut by the computer into the words it lists")
def _(t):
    import texparse as T
    t.eq(differ(CASES["entries"], lambda c: V.entries(c["voc"], c["lang"]), lambda c: {k: c[k] for k in ("entries", "error") if k in c}), [],
         "a line in macros gives its words, or why it cannot be read")
    t.eq(differ(CASES["plain"], lambda c: T.voc_plain_entries(c["voc"], c["lang"], c["text"], c["tr"]), lambda c: c["entries"]), [],
         "a plain line gives its words by its shape, and none where it would be a guess")


@test("vocabulary: which reader a line goes to")
def _(t):
    import languages
    import texparse as T
    fa, it = languages.get("fa"), languages.get("it")
    macro, plain = "\\dw{کتاب}{ketāb} book", "کتاب ketāb book"
    t.eq(T.voc_line_entries(macro, fa, "کتاب"), T.voc_entries(macro, fa), "a line in macros goes to the one for macros")
    t.eq(T.voc_line_entries(plain, fa, "کتاب"), T.voc_plain_entries(plain, fa, "کتاب"), "a plain one to the other")
    t.eq(T.voc_line_entries("casa \\textit{kàsa} house", it, "la casa")[0]["rom"], "kàsa", "one whose only macro is an italic is plain, with its sound in it")
    t.eq(T.voc_entries(macro, fa)[0]["key"], T.voc_plain_entries("كتاب ketāb book", fa, "")[0]["key"], "the same word in both is one word")


@test("vocabulary: two spellings of one word")
def _(t):
    import languages
    import texparse as T
    key = lambda w, c: T.vocab_key(w, languages.get(c))
    for a, b, code, what in (("كتاب", "کِتاب", "fa", "Persian: an Arabic keyboard's kaf, a vowel mark"), ("می‌کنم", "میکنم", "fa", "Persian: the narrow space"),
                             ("Old", "old ", "en", "English: capitals and a space"), ("Işık", "ışık", "tr", "Turkish: I is ı"), ("İyi", "iyi", "tr", "Turkish: İ is i")):
        t.eq(key(a, code), key(b, code), what)
    t.ok(key("على", "ar") != key("علي", "ar"), "Arabic: على and علي stay two words")


@test("vocabulary: the consonants vouch for a sound written bare")
def _(t):
    import texparse as T
    yes = [("کم", "kam"), ("مهم", "mohemm"), ("خوب", "xub"), ("دیگه", "dige"), ("اکثر", "aksar"), ("نان", "nan"), ("واقعاً", "vaqean")]
    no = [("تا", "the"), ("تعجب", "to"), ("مثلا", "for"), ("نیستی", "you")]
    t.all(yes, lambda x: T._arabic_fits(*x), "a sound that fits the word is taken for its sound")
    t.all(no, lambda x: not T._arabic_fits(*x), "and an English word beside it is not")


@test("vocabulary: every chunk of a book is where the reader has it")
def _(t):
    import vocab
    t.shelf("readers")
    book = t.tmp / "root/books/english/multi-en"
    html = (book / "reader/index.html").read_text(encoding="utf-8")
    src, times = (json.loads(re.search(r"const %s=(\[.*?\]);" % n, html, re.S).group(1)) for n in ("SRC", "TIMES"))
    before = sorted((str(p), p.stat().st_mtime_ns) for p in book.rglob("*"))
    got = vocab.book_vocabulary(str(book))
    t.eq((got["ok"], got["lang"]), (True, "en"), "the book's vocabulary is read, in its language")
    t.eq([c["n"] for c in got["chunks"]], [n for n, s in enumerate(src) if s[4].strip()], "every chunk with a line, and none other")
    t.eq([(c["voc"], c["text"]) for c in got["chunks"]], [(src[c["n"]][4], src[c["n"]][1]) for c in got["chunks"]], "each with the reader's own line and text")
    t.eq([c["ci"] for c in got["chunks"]], [times[c["n"]][3] for c in got["chunks"]], "each in the reader's own chapter")
    t.eq((sorted({c["ci"] for c in got["chunks"]}), [c["ci"] for c in got["chapters"]]), ([0, 1, 2], [0, 1, 2]), "the chapters fetched later are read too")
    t.eq(got["chunks"][0]["entries"][0]["key"], "old", "and each line is cut into its words")
    t.eq(sorted((str(p), p.stat().st_mtime_ns) for p in book.rglob("*")), before, "and the book is left as it was")


@test("vocabulary: the examples of the four buttons are lines both doors take")
def _(t):
    import check_annotations
    import chunkdiv
    import languages
    import texwrite
    # a language's own examples are its row's; the page keeps those of the languages of a0.6.0 (lib/vocbuttons.js EXAMPLES)
    js = (ROOT / "lib/vocbuttons.js").read_text(encoding="utf-8")
    js = js[js.index("var EXAMPLES = {"):]
    js = js[:js.index("\n  };")]
    kept = {m[1]: {k: v.replace("\\\\", "\\") for k, v in re.findall(r"(\w\w): '((?:[^'\\]|\\.)*)'", m[2])}
            for m in re.finditer(r"\n    (\w\w): \{(.*?)\}(?=,\n    \w\w: |$)", js, re.S)}
    lines = [(c, ((languages.get(c).examples or {}).get("macros") or kept[c])[k]) for c in languages.CODES for k in ("dw", "vb", "bw", "pw")]

    def refused(voc):
        try:
            return texwrite._check_voc(voc, "example")
        except texwrite.Refused as e:
            return str(e)

    def errors(voc):
        out = []
        check_annotations.check_voc(voc, "example", out.append)
        return out
    t.all(lines, lambda x: chunkdiv.is_macro_line(x[1]), "each language's examples are written in the books' macros")
    t.all(lines, lambda x: not errors(x[1]), "a video takes them")
    t.all(lines, lambda x: not refused(x[1]), "and a book does")
