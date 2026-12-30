# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WORDS OF A LINE IN A BOOK (Japanese, Chinese): the pass that reads aloud, the registry's passes, and the macros of the preamble.  The
same line read by Lua and by JavaScript, the reader built and the PDF: print/words.py."""
import contextlib
import io
import json
import os
import re
import unittest
from unittest import mock

import cases
import whole
from fn import ROOT, test
LIB = os.path.join(ROOT, "lib")
import languages
import newlang
import wordline as W


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


FIX = json.loads(read(os.path.join(ROOT, "tests", "fixtures", "wordline.json")))
PREAMBLE = read(os.path.join(LIB, "frank-preamble.tex"))


class Aloud(unittest.TestCase):
    """One chunk as the reading pass reads it, the same in all three."""

    def test_python(self):
        for c in FIX["aloud"]:
            with self.subTest(fa=c["fa"], reading=c["reading"]):
                self.assertEqual(W.aloud(c["reading"], c["fa"]), c["aloud"])


class Registry(unittest.TestCase):
    def test_words_languages_have_five_passes(self):
        for code in languages.CODES:
            L = languages.get(code)
            with self.subTest(code=code):
                if L.words:
                    self.assertEqual(L.pass_keys, ["vocal", "aloud", "chunks", "bare", "alt"])
                    self.assertEqual([p["label"] for p in L.passes], ["1", "2", "3", "4", "5"])
                else:
                    self.assertNotIn("aloud", L.pass_keys)
        self.assertEqual(languages.get("ja").passes[1]["title"], "the reading alone, in kana")
        self.assertEqual(languages.get("zh").passes[1]["title"], "the reading alone, in pinyin")

    def test_pass_classes_are_not_renumbered(self):
        import tex2html
        got = {k: tex2html.pass_class({"key": k}) for k in ("vocal", "chunks", "bare", "aloud")}
        self.assertEqual(got, {"vocal": "p1", "chunks": "p2", "bare": "p3", "aloud": "p5"})
        self.assertEqual(tex2html.pass_class({"key": "alt", "kind": "vertical"}), "p4 vert")


    def test_check_faults_a_disagreement(self):
        """A .tex that does not switch on the reading pass its registry entry
        lists, and an entry that lists it without its words, are both faults."""
        real_switches, real_entries = newlang.tex_switches, newlang.entries

        def no_aloud(code):
            got = real_switches(code)
            if code == "zh":
                got["Aloud"] = False
            return got

        def no_words(reg):
            langs = dict(real_entries(reg))
            langs["ja"] = dict(langs["ja"], words=False)
            return langs

        for patch, want in (
                (mock.patch.object(newlang, "tex_switches", no_aloud),
                 "lib/lang/zh.tex switches aloud the other way"),
                (mock.patch.object(newlang, "entries", no_words),
                 "words is False and the passes are vocal/aloud/chunks/bare/alt")):
            with self.subTest(want=want):
                buf = io.StringIO()
                with patch, contextlib.redirect_stdout(buf):
                    rc = newlang.check()
                self.assertEqual(rc, 1)
                self.assertIn(want, buf.getvalue())

    def test_newlang_derives_the_order(self):
        """A language scaffolded with --words gets the passes ja and zh have."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            newlang.main(["qx", "--name", "Testish", "--native", "Testish", "--script", "cjk",
                          "--words", "--vertical", "--translit-label", "pinyin", "--dry-run"])
        text = buf.getvalue()
        entry = json.loads(text[text.index("\n{") + 1:text.index("\n--dry-run")])["qx"]
        self.assertTrue(entry["words"])
        self.assertEqual([p["key"] for p in entry["passes"]], languages.get("zh").pass_keys)
        self.assertEqual([p["label"] for p in entry["passes"]], ["1", "2", "3", "4", "5"])
        self.assertEqual(entry["passes"][1]["title"], "the reading alone, in pinyin")
        # and the names its buttons wear are Chinese's own, by the one rule that names them
        self.assertEqual([p["name"] for p in entry["passes"]],
                         [p["name"] for p in languages.get("zh").passes])
        self.assertEqual([p["title"] for p in entry["passes"]],
                         [p["title"] for p in languages.get("zh").passes][:3]
                         + ["plain, as Testish is written", languages.get("zh").passes[4]["title"]])
        tex = newlang.render_tex("qx", entry)
        self.assertIn("\\FrankHasAloudtrue", tex)
        self.assertIn("\\FrankHasBaretrue", tex)
        self.assertIn("Every passage comes five times.", tex)
        # and nothing changes for a language without words
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            newlang.main(["qy", "--name", "Testy", "--native", "Testy", "--dry-run"])
        text = buf.getvalue()
        entry = json.loads(text[text.index("\n{") + 1:text.index("\n--dry-run")])["qy"]
        self.assertEqual([(p["key"], p["label"]) for p in entry["passes"]],
                         [("vocal", "1"), ("chunks", "2")])
        self.assertEqual([(p["key"], p["name"]) for p in entry["passes"]],
                         [("vocal", "Sentence"), ("chunks", "Chunks")])
        self.assertIn("\\FrankHasAloudfalse", newlang.render_tex("qy", entry))

    def test_words_refused_for_a_spaced_language(self):
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as cm:
                newlang.main(["qy", "--name", "Testy", "--native", "Testy", "--words",
                              "--dry-run"])
        self.assertEqual(cm.exception.code, 2)
        self.assertIn("--words on a language written with spaces", err.getvalue())


class Preamble(unittest.TestCase):
    def macro(self, name):
        m = re.search(r"\\newcommand\{\\%s\}\[(\d)\]\{%%\n(.*?)\n\n" % name, PREAMBLE + "\n\n", re.S)
        self.assertIsNotNone(m, "\\%s is not defined" % name)
        return int(m.group(1)), m.group(2)

    def test_the_two_new_chunks(self):
        self.assertEqual(self.macro("chw")[0], 6)
        self.assertEqual(self.macro("chrw")[0], 7)
        self.assertIn("\\FrankNeedWords{\\chw}{\\ch}{#2}{#6}", self.macro("chw")[1])
        self.assertIn("\\FrankNeedWords{\\chrw}{\\chr}{#2}{#7}", self.macro("chrw")[1])
        # the pass-1 copy is appended unexpanded, never with \xappto
        for name, words in (("chw", "#6"), ("chrw", "#7")):
            body = self.macro(name)[1]
            self.assertIn("\\FrankVocAppend{#1}{\\FrankWords{#2}{%s}}" % words, body)
            self.assertNotIn("\\xappto\\FrankVocBuf", body)
            self.assertIn("\\FrankChunkRow{\\FrankWords{#2}{%s}}" % words, body)

    def test_every_chunk_feeds_the_reading_pass(self):
        want = {"ch": "{}{#3}{#2}", "chr": "{#3}{#4}{#2}", "chp": "{}{}{#2}",
                "chw": "{}{#3}{#2}", "chrw": "{#3}{#4}{#2}"}
        for name, args in want.items():
            with self.subTest(macro=name):
                self.assertIn("\\FrankAloudAppend" + args, self.macro(name)[1])
        self.assertIn("\\gdef\\FrankAloudBuf{}", PREAMBLE)
        self.assertIn("\\FrankVocalPass\n  \\ifFrankHasAloud\\FrankAloudPass\\fi\n", PREAMBLE)
        self.assertEqual(PREAMBLE.count("dofile("), 1)

    def test_language_files(self):
        ja = read(os.path.join(LIB, "lang", "ja.tex"))
        zh = read(os.path.join(LIB, "lang", "zh.tex"))
        for code in ("ja", "zh"):
            self.assertEqual(newlang.tex_switches(code), {"Bare": True, "Aloud": True, "Vert": True})
        self.assertIn("\\newcommand{\\FrankRuby}[2]", zh)
        self.assertIn("\\newcommand{\\FrankAloudText}[1]{\\FrankRoman{#1}}", zh)
        for text in (ja, zh):
            self.assertIn("Every passage comes five times.", text)


@test("words of a line: read aloud")
def _(t):
    cases.cases(t, Aloud)


@test("words of a line: the registry and its passes")
def _(t):
    with whole.no_programs():
        cases.cases(t, Registry)


@test("words of a line: the macros of the PDF")
def _(t):
    cases.cases(t, Preamble)
