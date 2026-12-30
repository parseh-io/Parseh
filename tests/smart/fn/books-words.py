# SPDX-License-Identifier: GPL-3.0-or-later
"""A BOOK WITH WORD LINES (\\chw and \\chrw: lib/wordline.py), read by everything that reads a book's text and judged by everything that judges it.  A reader that knows one of the two macros
less does not complain, it leaves the chunk out: so each is made to count.  The books are tests/fixtures' Japanese and Chinese ones, three chunks of each given a line."""
import contextlib
import io
import json
import os
import re
import runpy
import shutil
import sys
from unittest import mock

import books
import bundle
import inject_parstart
import texparse
import verify_book
import words as analyzers
from fn import ROOT, test

FIX = ROOT / "tests" / "fixtures" / "books"
WORDS = {"japanese/mini-ja": {"むかしむかし、": "むかし むかし 、", "山へ柴刈りに、": "山(やま) へ 柴刈り(しばかり) に 、", "大切に育てました。": "大切(たいせつ) に 育てました(そだてました) 。"},
         "chinese/mini-zh": {"从前，": "从前(cóngqián) ，", "有一个小村子。": "有(yǒu) 一(yí) 个(ge) 小(xiǎo) 村子(cūnzi) 。", "打水。": "打(dǎ) 水(shuǐ) 。"}}
# a line that is not its text, and one that is and is doubted (characters with no reading)
BAD = {"japanese/mini-ja": ("山へ柴刈りに、", "山(やま) へ 柴刈り(しばかり) に"), "chinese/mini-zh": ("从前，", "从前(cóngqián)")}
DOUBTED = {"japanese/mini-ja": ("山へ柴刈りに、", "山 へ 柴刈り(しばかり) に 、"), "chinese/mini-zh": ("从前，", "从前 ，")}
MADE = [0]


def lined(tex, lines):
    out = []
    for line in tex.split("\n"):
        m = re.match(r"\\(chr|ch)\{", line)
        if m and inject_parstart.arg_at(line, 1) in lines:
            line = "\\%sw%s{%s}" % (m.group(1), line[m.end() - 1:], lines[inject_parstart.arg_at(line, 1)])
        out.append(line)
    return "\n".join(out)


def book(t, which, lines=None, **meta):
    MADE[0] += 1
    d = t.tmp / ("copy%d" % MADE[0]) / which
    shutil.copytree(FIX / which, d)
    ch = d / "ch1.tex"
    ch.write_text(lined(ch.read_text(encoding="utf-8"), WORDS[which] if lines is None else lines), encoding="utf-8")
    if meta:
        (d / "book.json").write_text(json.dumps(dict(json.loads((d / "book.json").read_text(encoding="utf-8")), **meta), ensure_ascii=False), encoding="utf-8")
    return books.Book(str(d))


def answer(b, **change):
    """The first paragraph as an annotator answers it; `change`: a chunk's text -> the words it is given instead."""
    sents = []
    for s in texparse.parse_book(b.main, b.lang)[0].paragraphs[0].subs:
        out = []
        for c in s.chunks:
            d = {"fa": c.fa, "tr": c.tr, "voc": c.voc, "en": c.en}
            if c.kana:
                d["kana"] = c.kana
            if c.fa in change or c.wordline:
                d["words"] = change.get(c.fa, c.wordline)
            out.append(d)
        sents.append({"chunks": out})
    return {"idx": 0, "ch": 1, "ann": {"sentences": sents}}


def tool(name, *args, cwd):
    """One of lib/'s programs, run here -> (how it ended, what it said)."""
    was, said = os.getcwd(), io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said), mock.patch.object(sys, "argv", [name, *map(str, args)]):
        os.chdir(cwd)
        try:
            runpy.run_path(str(ROOT / "lib" / name), run_name="__main__")
            rc = 0
        except SystemExit as e:
            rc = e.code if isinstance(e.code, int) else 0 if e.code is None else 1
            if isinstance(e.code, str):
                said.write(e.code)
        finally:
            os.chdir(was)
    return rc, said.getvalue()


def check(t, b, pj):
    p = t.tmp / "ch1_p00.json"
    p.write_text(json.dumps(pj, ensure_ascii=False), encoding="utf-8")
    return tool("check_batch.py", p, "--book", b.dir, cwd=b.dir)


def assemble(t, b, pj):
    batch, out = t.tmp / "batch.json", t.tmp / "out.tex"
    batch.write_text(json.dumps({"paragraphs": [pj]}, ensure_ascii=False), encoding="utf-8")
    rc, said = tool("assemble.py", batch, os.path.join(b.source_dir, "src_ch1.json"), "1", out, "--partial", "--book", b.dir, cwd=b.dir)
    return rc, said, out.read_text(encoding="utf-8"), out


@test("read by the reader's parser")
def _(t):
    for which, lines in WORDS.items():
        plain, b = books.Book(str(FIX / which)), book(t, which)
        old, new = (texparse.all_chunks(texparse.parse_book(x.main, x.lang)) for x in (plain, b))
        what = lambda c: [c.col, c.fa, c.kana, c.tr, c.voc, c.en, c.glossed, c.line, c.words]            # noqa: E731
        t.eq([what(c) for c in new], [what(c) for c in old], which + ": every chunk is read, and is what it was")
        t.eq({c.fa: c.wordline for c in new if c.wordline}, lines, which + ": with its line")
        try:
            x = book(t, which, lines={next(iter(lines)): "  "})
            texparse.parse_book(x.main, x.lang)
            t.ok(False, which + ": a line with nothing in it is refused")
        except ValueError as e:
            t.has(str(e), "without words", which + ": a line with nothing in it is refused")


@test("a line written over two lines, and one that is missing")
def _(t):
    def chapter(body):
        p = t.tmp / "ch1.tex"
        p.write_text("\\chapopen{1}\n\\parnum{1.1}\n\\begin{frank}\n%s\n\\end{frank}\n\\chapend\n" % body, encoding="utf-8")
        return texparse.parse_chapter(str(p), "zh")
    c = chapter("\\chw{}{从前，}{cóngqián}{}{once}{从前(cóngqián)\n ，}\n\\ch{}{有}{yǒu}{}{there is}")
    t.eq([(x.fa, x.wordline, x.en) for x in c.subs[0].chunks], [("从前，", "从前(cóngqián)\n ，", "once"), ("有", "", "there is")], "over two lines it is one")
    try:
        chapter("\\chw{}{从前，}{cóngqián}{}{once}\n\\ch{}{有}{yǒu}{}{there is}")
        t.ok(False, "missing, the next chunk is not taken for it: it stops")
    except (AssertionError, ValueError):
        t.ok(True, "missing, the next chunk is not taken for it: it stops")


@test("read by the check of the source, and by what writes the incipits")
def _(t):
    for which in WORDS:
        b, said = book(t, which), io.StringIO()
        with contextlib.redirect_stdout(said):
            rc = verify_book.main(b.dir)
        t.eq([rc, " 0 mismatched" in said.getvalue()], [0, True], which + ": the book is its source")
        path = os.path.join(b.dir, "ch1.tex")
        tex = open(path, encoding="utf-8").read()
        want = re.findall(r"^\\parstart\{.*\}$", tex, re.M)
        with open(path, "w", encoding="utf-8") as f:
            f.write(re.sub(r"^\\parstart\{.*\}\n", "", tex, flags=re.M))
        t.eq([inject_parstart.process(path, b.lang, False), re.findall(r"^\\parstart\{.*\}$", open(path, encoding="utf-8").read(), re.M)], [(len(want), 0), want], which + ": the incipits taken away come back the same")
    import check_batch
    for line, name, fa in (("\\chrw{}{山へ}{やまへ}{yama e}{}{to the hill}{山(やま) へ}", "rw", "山へ"), ("\\chw{}{从前，}{cóngqián}{}{once}{从前(cóngqián) ，}", "w", "从前，")):
        t.eq([check_batch.CHUNK_RE.findall(line), verify_book.CHUNK_RE.findall(line), bool(inject_parstart.CHUNK.match(line)), inject_parstart.arg_at(line, 1)], [[(name, "", fa)], [("", fa)], True, fa], "\\ch%s: each finds it" % name)


@test("a batch checked")
def _(t):
    for which in WORDS:
        b, (fa, bad), (dfa, doubted) = book(t, which), BAD[which], DOUBTED[which]
        rc, out = check(t, b, answer(b))
        t.eq([rc, "0 errors, 0 warnings" in out], [0, True], which + ": right, nothing is said")
        for line, says in ((bad, "ERROR words of %r: the words do not reproduce the text" % fa), ("", "ERROR blank words for %r" % fa), (None, "ERROR blank words for %r" % fa),
                           ([fa], "ERROR words of %r: words must be text" % fa), (WORDS[which][fa] + " {x}", "LaTeX reads it as an instruction")):
            rc, out = check(t, b, answer(b, **{fa: line}))
            t.eq([rc, says in out], [1, True], "%s: %r is refused, and why" % (which, line))
        rc, out = check(t, b, answer(b, **{dfa: doubted}))
        t.eq([rc, "warn  words of %r: " % dfa in out, "has no reading" in out], [0, True, True], which + ": a word with no reading is a doubt, not a fault")
        r = book(t, which, reorders=True)
        rc, out = check(t, r, answer(r, **{dfa: doubted}))
        t.eq([r.reorders, b.reorders, rc, "0 errors, 0 warnings" in out], [True, False, 0, True], which + ": in a book read in another order it is none")
        pj = answer(b, **{fa: bad})
        chunks = [c for s in pj["ann"]["sentences"] for c in s["chunks"]]
        for c in chunks:
            if c["fa"] == fa:
                c.update(tr="", voc="", en="", kana="")
        rc, out = check(t, b, pj)
        t.eq([rc, "ERROR words of %r: the words do not reproduce" % fa in out, "note  1 of %d chunks have no gloss yet" % len(chunks) in out, "empty en" in out], [1, True, True, False],
             which + ": a chunk with no gloss yet is only counted; its line has to be right all the same")
        d = book(t, which, draft=True)
        t.eq(check(t, d, pj), (rc, out), which + ": the word \"draft\" an older Parseh left changes nothing")
    b = book(t, "persian/mini-fa", lines={})
    fa = texparse.parse_book(b.main, b.lang)[0].paragraphs[0].subs[0].chunks[0].fa
    rc, out = check(t, b, answer(b, **{fa: fa}))
    t.eq([rc != 0, "ERROR words of %r: Persian has no word layer" % fa in out], [True, True], "a language not divided into words takes no line")


@test("a batch made into the book's text")
def _(t):
    for which, lines in WORDS.items():
        b, (fa, bad), (dfa, doubted) = book(t, which), BAD[which], DOUBTED[which]
        w, wo = ("\\chrw{", "\\chr{") if b.lang.reading else ("\\chw{", "\\ch{")
        rc, out, tex, path = assemble(t, b, answer(b, **{fa: lines[fa].replace(" ", "\n", 1)}))
        chunks = [c for s in answer(b)["ann"]["sentences"] for c in s["chunks"]]
        t.eq([rc, "ALL PARAGRAPHS CLEAN" in out, tex.count(w) + tex.count(wo)], [0, True, len(chunks)], which + ": every chunk is written")
        given = sum("words" in c for c in chunks)
        t.ok(tex.count(w) == given or analyzers.available(b.lang.code) and tex.count(w) > given, which + ": with a line where one was given (and where an analyzer is there to propose one)", [tex.count(w), given])
        back = texparse.all_chunks([texparse.parse_chapter(str(path), b.lang)])
        t.eq([len(back), {c.fa: c.wordline for c in back if c.fa in lines}], [len(chunks), {k: v for k, v in lines.items() if k in {c.fa for c in back}}], which + ": and reads back the same, one written over two lines too")
        rc, out, _tex, _p = assemble(t, b, answer(b, **{fa: bad}))
        t.eq([rc, "words of %r: the words do not reproduce the text" % fa in out, "1 PROBLEMS" in out], [1, True, True], which + ": a line that is not its text is a problem")
        rc, out, tex, _p = assemble(t, b, answer(b, **{fa: "  "}))
        line = next(x for x in tex.split("\n") if "{%s}" % fa in x and x.startswith("\\ch"))
        t.eq([rc, "blank words for %r" % fa in out, line.startswith(wo)], [1, True, True], which + ": one with nothing in it too, and no macro is written that nothing could read")
        rc, out, _tex, _p = assemble(t, b, answer(b, **{dfa: doubted}))
        t.eq([rc, "ALL PARAGRAPHS CLEAN" in out, "warn  words of %r: " % dfa in out, bool(re.search(r"P0 .*  OK  \(\d+ warning\(s\)\)", out))], [0, True, True, True], which + ": a doubt is said and counted")


@test("a book taken in from a file")
def _(t):
    def install(b, name):
        root = t.tmp / name
        (root / "books").mkdir(parents=True)
        return bundle.install(bundle.pack_book(b.dir)[0], root=str(root))
    for which in WORDS:
        slug, (fa, bad), (dfa, doubted) = which.split("/")[1], BAD[which], DOUBTED[which]
        r = install(book(t, which), "right-" + slug)
        t.eq([r["ok"], [n for n in r["notes"] if "word lines" in n]], [True, []], which + ": taken, with nothing to say")
        r = install(book(t, which, lines=dict(WORDS[which], **{dfa: doubted})), "doubted-" + slug)
        t.eq([r["ok"], any("warning(s) on the word lines" in n for n in r["notes"])], [True, True], which + ": with a doubt, taken and said")
        try:
            install(book(t, which, lines=dict(WORDS[which], **{fa: bad})), "wrong-" + slug)
            t.ok(False, which + ": one whose line is not its text is refused")
        except bundle.BundleError as e:
            t.eq(["word line(s) cannot be set" in str(e), "ch1.tex line" in str(e)], [True, True], which + ": one whose line is not its text is refused, and where it is")
