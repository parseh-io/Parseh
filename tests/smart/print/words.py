# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WORDS OF A LINE IN A BOOK (Japanese, Chinese), BY THE PROGRAMS THAT READ IT: the pass that reads aloud in Lua and in JavaScript as in
Python (fn/print-words.py), the reader built whole, and the PDF by LuaLaTeX."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[3])
LIB = os.path.join(ROOT, "lib")
import languages
import wordline as W


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


FIX = json.loads(read(os.path.join(ROOT, "tests", "fixtures", "wordline.json")))
BOOKS = os.path.join(ROOT, "tests", "fixtures", "books")
DENO = shutil.which("deno") or os.path.expanduser("~/miniconda3/envs/ilya-frank/bin/deno")
TEXLUA = shutil.which("texlua")


def lua_str(s):
    return '"' + "".join("\\%d" % b for b in s.encode("utf-8")) + '"'


def run(cmd, cwd=None, env=None, timeout=900):
    r = subprocess.run(cmd, cwd=cwd, env=dict(os.environ, **(env or {})),
                       capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


class Aloud(unittest.TestCase):
    """One chunk as the reading pass reads it, the same in all three."""


    @unittest.skipUnless(TEXLUA, "no texlua")
    def test_lua(self):
        lines = ["local W = dofile(%s)" % lua_str(os.path.join(LIB, "wordline.lua"))]
        lines += ["print(W.aloud(%s, %s))" % (lua_str(c["reading"]), lua_str(c["fa"]))
                  for c in FIX["aloud"]]
        # what the preamble prints: the reading in \FrankAloudText, the closing
        # punctuation after it as TeX would print its source -- a syntax
        # character as \char, an escaped one as the one character it stands
        # for, a control symbol that prints none left out -- and a chunk
        # without a reading as its text
        said = [("やまへ", "山へ、", "\\FrankAloudText{やまへ}、"),
                ("x", "a%#", "\\FrankAloudText{x}\\char37 \\char35 "),
                (" ", "ab", "ab"),
                ("wǔshí", "占50\\%。", "\\FrankAloudText{wǔshí}\\char37 。"),
                ("x", "「おい\\,」", "\\FrankAloudText{x}」"),
                ("x", "a~」", "\\FrankAloudText{x}」"),
                ("x", "{おい！}", "\\FrankAloudText{x}！\\char125 ")]
        lines += ["print(W.tex_aloud(%s, %s))" % (lua_str(r), lua_str(fa)) for r, fa, _ in said]
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False, encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        try:
            rc, out = run([TEXLUA, f.name], timeout=60)
        finally:
            os.unlink(f.name)
        self.assertEqual(rc, 0, out)
        got = out.split("\n")
        for k, c in enumerate(FIX["aloud"]):
            with self.subTest(fa=c["fa"], reading=c["reading"]):
                self.assertEqual(got[k], c["aloud"])
        n = len(FIX["aloud"])
        self.assertEqual(got[n:n + len(said)], [want for _, _, want in said])

    @unittest.skipUnless(TEXLUA, "no texlua")
    def test_lua_tex_keeps_punctuation_with_its_word(self):
        """No \\FrankWordSep before closing punctuation nor after an opening
        bracket: beside a ruby box that break was a line beginning with 。.  The
        marks ride inside their word, as \\FrankWordP, so the preamble can
        measure the word and its marks together: set as two boxes, a long word
        and its comma ran past the chunk column."""
        script = ("local W = dofile(%s)\nprint(W.tex(%s, %s))\nprint(W.tex(%s, %s))\n"
                  % (lua_str(os.path.join(LIB, "wordline.lua")),
                     lua_str("「おい」と行きました。"), lua_str("「 おい 」 と 行きました(いきました) 。"),
                     lua_str("山へ"), lua_str("山(やま) へ")))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False, encoding="utf-8") as f:
            f.write(script)
        try:
            rc, out = run([TEXLUA, f.name], timeout=60)
        finally:
            os.unlink(f.name)
        self.assertEqual(rc, 0, out)
        self.assertEqual(out.split("\n")[:2], [
            "\\FrankWordP{「}{おい}{}{」}{}\\FrankWordSep "
            "\\FrankWord{と}{}\\FrankWordSep \\FrankWordP{}{行きました}{いきました}{}{。}",
            "\\FrankWord{山}{やま}\\FrankWordSep \\FrankWord{へ}{}"])

    @unittest.skipUnless(os.path.exists(DENO), "no deno")
    def test_js(self):
        js = ("await import(%s);\nconst W = globalThis.ParsehWordline, F = %s;\n"
              "console.log(JSON.stringify(F.map(c => W.aloud(c.reading, c.fa))));\n"
              % (json.dumps("file://" + os.path.join(LIB, "wordline.js")), json.dumps(FIX["aloud"])))
        with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False, encoding="utf-8") as f:
            f.write(js)
        try:
            rc, out = run([DENO, "run", "--quiet", "--allow-read", f.name], timeout=120)
        finally:
            os.unlink(f.name)
        self.assertEqual(rc, 0, out)
        got = json.loads(out.strip().split("\n")[-1])
        for g, c in zip(got, FIX["aloud"]):
            with self.subTest(fa=c["fa"], reading=c["reading"]):
                self.assertEqual(g, c["aloud"])


class Registry(unittest.TestCase):


    def test_check_agrees(self):
        rc, out = run([sys.executable, os.path.join(LIB, "newlang.py"), "--check"], cwd=ROOT)
        self.assertEqual(rc, 0, out[-1500:])
        self.assertIn("passes vocal/aloud/chunks/bare/alt: the registry and the .tex agree", out)


class Reader(unittest.TestCase):
    """The reading pass in the built reader: a p5 block right after each p1,
    its own toggle, and nothing at all in a language without words."""

    def build(self, rel):
        td = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, td, True)
        d = os.path.join(td, os.path.basename(rel))
        shutil.copytree(os.path.join(BOOKS, rel), d,
                        ignore=shutil.ignore_patterns("reader", "*.pdf", "*.log", "*.aux",
                                                      "*.toc", "*.out"))
        # the copy's main.tex keeps the relative \FrankLib, which the reader
        # does not read
        rc, out = run([sys.executable, os.path.join(LIB, "tex2html.py"), "--book", d], cwd=d)
        self.assertEqual(rc, 0, out[-1500:])
        return read(os.path.join(d, "reader", "index.html"))

    def test_words_languages(self):
        import texparse as T
        for rel, code in (("japanese/mini-ja", "ja"), ("chinese/mini-zh", "zh")):
            with self.subTest(code=code):
                L0 = languages.get(code)
                html = self.build(rel)
                p1 = html.count('<div class="pass p1"')
                self.assertGreater(p1, 0)
                self.assertEqual(html.count('<div class="pass p5"'), p1)
                self.assertEqual(len(re.findall(r'<div class="pass p1"[^>]*>.*?</div>\n'
                                                r'<div class="pass p5"', html, re.S)), p1)
                # a button wears its level's NAME, never a digit (a0.5.0), and says what it shows in its title
                self.assertRegex(html, r'<button data-toggle="no5" title="the reading alone, in [^"]*">'
                                       + re.escape(L0.passes[1]["name"]) + '</button>')
                self.assertIn("body.no5 .p5{display:none}", html)
                # Hover mode brings the text passes back -- but not over a
                # toggle switched off WHILE it is on: reading the hoverable
                # text alone is exactly what the others are turned off for.
                self.assertIn("body.hovermode:not(.no5) .p5{display:block}", html)
                # and the toggles come out as one group, named once for the
                # group rather than each button explaining itself
                self.assertIn('<span class="pgrp"', html)
                self.assertIn('<span class="pgrpc">levels</span>', html)
                self.assertNotIn('which passes you see', html)
                names = [p["name"] for p in languages.get(code).passes]
                for n, name in zip((1, 5, 2, 3, 4), names):
                    self.assertRegex(html, r'<button data-toggle="no%d" title="[^"]*">%s</button>' % (n, re.escape(name)))
                self.assertIn('title="the text alone (the levels %s, %s and %s)'
                              % (names[0], names[1], names[3]), html)
                L = languages.get(code)
                chs = T.parse_book(os.path.join(BOOKS, rel, "main.tex"))
                first = chs[0].subs[0].chunks[0]
                said = W.aloud(first.kana if L.reading else first.tr, first.fa)
                self.assertIn('<span class="w" data-c="0">%s</span>' % said, html)
        self.assertIn("cóngqián，", said)

    def test_a_language_without_words(self):
        html = self.build("persian/mini-fa")
        self.assertNotIn('class="pass p5"', html)
        self.assertNotIn('data-toggle="no5"', html)
        self.assertIn('title="the text alone (the levels With vowels and Plain)', html)
        self.assertIn('<button data-toggle="no3" title="the sentence as Persian is ordinarily printed, with no '
                      'marks">Plain</button>', html)
        self.assertNotRegex(html, r'<button data-toggle="no\d">\d</button>|<button data-toggle="no\d" title="[^"]*">\d</button>')


JA_WORDS = {"山へ柴刈りに、": "山(やま) へ 柴刈り(しばかり) に 、",
            "住んでいました。": "住んでいました(すんでいました) 。",
            "むかしむかし、": "むかし むかし 、"}
ZH_WORDS = {"从前，": "从前(cóngqián) ，",
            "有一个小村子。": "有(yǒu) 一个(yí ge) 小(xiǎo) 村子(cūnzi) 。"}


def flat(txt):
    """pdftotext's words run together: a line may break anywhere in kana, and
    a page's number may fall inside a pass."""
    return re.sub(r"[\s0-9]", "", txt)


@unittest.skipUnless(shutil.which("lualatex"), "needs lualatex: the PDF builds")
class Pdf(unittest.TestCase):
    """lualatex as build.sh runs it, over copies of the two fixture editions
    with a few chunks given their words by hand."""

    def build(self, rel, words, name, flow=False, rewrite=None):
        td = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, td, True)
        d = os.path.join(td, name)
        shutil.copytree(os.path.join(BOOKS, rel), d,
                        ignore=shutil.ignore_patterns("reader", "*.pdf", "*.log", "*.aux",
                                                      "*.toc", "*.out"))
        main = os.path.join(d, "main.tex")
        s = read(main)
        s = re.sub(r"\\newcommand\{\\FrankLib\}\{[^}]*\}",
                   lambda m: "\\newcommand{\\FrankLib}{%s}" % LIB, s)
        if flow:                                         # the inline-gloss layout
            s = s.replace("\\input{\\FrankLib/frank-preamble.tex}",
                          "\\input{\\FrankLib/frank-preamble.tex}\n\\FrankFlowtrue")
        write(main, s)
        ch = os.path.join(d, "ch1.tex")
        lines = []
        for ln in read(ch).split("\n"):
            m = re.match(r"\\(chr|ch)\{\}\{([^}]*)\}", ln)
            if m and m.group(2) in words:
                ln = "\\%sw%s{%s}" % (m.group(1), ln[len(m.group(1)) + 1:], words[m.group(2)])
            lines.append(ln)
        write(ch, "\n".join(rewrite(lines) if rewrite else lines))
        osf = "%s/fonts:/usr/share/fonts:/usr/local/share/fonts:%s/.local/share/fonts" % (
            LIB, os.path.expanduser("~"))
        run(["lualatex", "-interaction=nonstopmode", "main.tex"], cwd=d, env={"OSFONTDIR": osf})
        log = read(os.path.join(d, "main.log"))
        txt = ""
        if os.path.exists(os.path.join(d, "main.pdf")) and shutil.which("pdftotext"):
            txt = run(["pdftotext", os.path.join(d, "main.pdf"), "-"])[1]
        return log, txt

    def clean(self, log):
        bang = [l for l in log.splitlines() if l.startswith("!")]
        lua = [l for l in log.splitlines() if l.startswith("[\\directlua]") or "attempt to " in l]
        self.assertIn("Output written on", log)
        self.assertEqual(bang + lua, [])

    def test_japanese(self):
        log, txt = self.build("japanese/mini-ja", JA_WORDS, "mini-ja")
        self.clean(log)
        self.assertIn("やまへしばかりに、", flat(txt))     # the kana alone, its 、 given back
        self.assertIn("いきました。", flat(txt))           # a \chr's reading, in the same pass

    def test_chinese(self):
        log, txt = self.build("chinese/mini-zh", ZH_WORDS, "mini-zh")
        self.clean(log)
        self.assertIn("cūnzi。", flat(txt))

    def test_japanese_flow_and_a_chw(self):
        """The inline layout, and a Japanese chunk with words and no kana:
        its reading pass gives back its text."""
        def chw(lines):
            return [re.sub(r"^\\chr\{\}\{川へ洗濯に\}\{[^}]*\}(.*)$",
                           lambda m: "\\chw{}{川へ洗濯に}%s{川 へ 洗濯 に}" % m.group(1), ln)
                    for ln in lines]
        log, txt = self.build("japanese/mini-ja", JA_WORDS, "mini-ja-flow", flow=True, rewrite=chw)
        self.clean(log)
        self.assertIn("やまへしばかりに、おばあさんは川へ洗濯にいきました。", flat(txt))

    def test_chinese_flow_a_chrw_and_an_escape(self):
        """The inline layout, a \\chrw in a language with no reading (its tr is
        the pass's), and a chunk closing on 50\\% -- a percent in the reading
        pass, not a backslash and a percent."""
        def crossed(lines):
            out = []
            for ln in lines:
                m = re.match(r"^\\ch\{\}\{从前，\}(.*)$", ln)
                if m:
                    ln = "\\chrw{}{从前，}{}%s{从前(cóngqián) ，}" % m.group(1)
                out.append(ln)
                if "{有一个小村子。}" in ln:
                    out.append("\\ch{}{占50\\%。}{zhàn wǔshí}{}{half of it.}")
            return out
        words = {"有一个小村子。": ZH_WORDS["有一个小村子。"]}
        log, txt = self.build("chinese/mini-zh", words, "mini-zh-flow", flow=True, rewrite=crossed)
        self.clean(log)
        self.assertIn("cóngqián，", flat(txt))
        self.assertIn("zhànwǔshí%。", flat(txt))
        self.assertNotIn("\\%", txt)

    def test_blank_words_is_refused(self):
        log, _ = self.build("chinese/mini-zh", {"从前，": ""}, "mini-zh-blank")
        self.assertIn("\\chw has blank words", log)
        self.assertIn("use \\ch, which is this chunk without words", log)
        log, _ = self.build("japanese/mini-ja", {"山へ柴刈りに、": ""}, "mini-ja-blank")
        self.assertIn("\\chrw has blank words", log)
        self.assertIn("use \\chr, which is this chunk without words", log)
