# SPDX-License-Identifier: GPL-3.0-or-later
"""The printed book names whose dictionaries Parseh's glossing took its words from (a0.8.7, the coordinator's go).

    python3 -m unittest discover -s tests -p test_glosscredits_tex.py

The build writes .glossing-credits beside main.tex from the book's glossing.json (lib/glosscredits.py write_tex), and
lib/frank-preamble.tex prints it after the last chapter (\\AtEndDocument): one small paragraph, left to right whatever
the book's direction, each name a link to its home.  A book with no record gets no file -- and one left from before
goes -- so its PDF is as it was.  The file is a dotfile with no .tex ending: sync skips it, a bundle does not carry
it, and nothing that reads a book's .tex files takes it for a chapter.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in ("lib", "youtube/lib"):
    sys.path.insert(0, str(ROOT / folder))
import bundle  # noqa: E402
import glosscredits  # noqa: E402
import owndict  # noqa: E402
import syncunits  # noqa: E402

MINI_FA = ROOT / "tests" / "fixtures" / "books" / "persian" / "mini-fa"
RECORD = {"v": 1, "chapters": {}, "chunks": {"ch1:1.1#0": {"fa": "x", "evidence": {"v": 1, "words": [0]}, "words": [
    {"lemma": "دست", "equivalent": "hand", "sense": {"source": "fa.wiktionary", "entry": "fa.wiktionary:4", "line": 1}}]}}}


class PrintedCredits(unittest.TestCase):
    def setUp(self):
        td = tempfile.mkdtemp(prefix="parseh-credits-tex-")
        self.addCleanup(shutil.rmtree, td, True)
        self.book = Path(td) / "books" / "persian" / "mini-fa"
        shutil.copytree(MINI_FA, self.book, ignore=shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log"))
        self.file = self.book / glosscredits.TEX

    def test_a_record_writes_the_paragraph_with_its_links_and_licence(self):
        (self.book / "glossing.json").write_text(json.dumps(RECORD, ensure_ascii=False), encoding="utf-8")
        self.assertTrue(glosscredits.write_tex(str(self.book)))
        tex = self.file.read_text(encoding="utf-8")
        cr = owndict.credit("fa.wiktionary")
        self.assertIn(r"\href{%s}{%s}" % (cr["home"], cr["name"]), tex)
        self.assertIn(cr["licence"], tex)
        self.assertIn("Words from:", tex)
        # left to right whatever the book's direction, in the document's own English
        self.assertIn(r"\begin{otherlanguage}{\FrankRomanLang}", tex)
        self.assertIn(r"\color{gloss}", tex)

    def test_no_record_no_file_and_one_left_from_before_goes(self):
        self.file.write_text("old", encoding="utf-8")
        self.assertFalse(glosscredits.write_tex(str(self.book)))
        self.assertFalse(self.file.exists())
        (self.book / "glossing.json").write_text(json.dumps({"v": 1, "chunks": {}}), encoding="utf-8")
        self.assertFalse(glosscredits.write_tex(str(self.book)))
        self.assertFalse(self.file.exists())

    def test_the_tex_special_characters_of_a_credit_are_escaped(self):
        got = glosscredits.tex([{"key": "x.y", "name": "A & B_C", "by": "50% of #1", "licence": "CC BY-SA 4.0",
                                 "home": "https://example.org/a_b#c"}])
        self.assertIn(r"A \& B\_C", got)
        self.assertIn(r"50\% of \#1", got)
        self.assertIn(r"\href{https://example.org/a_b\#c}", got)

    def test_the_preamble_prints_it_after_the_last_chapter(self):
        pre = (ROOT / "lib" / "frank-preamble.tex").read_text(encoding="utf-8")
        self.assertIn(r"\AtEndDocument{\IfFileExists{%s}" % glosscredits.TEX, pre)

    def test_the_file_never_travels(self):
        (self.book / "glossing.json").write_text(json.dumps(RECORD, ensure_ascii=False), encoding="utf-8")
        glosscredits.write_tex(str(self.book))
        self.assertTrue(self.file.exists())
        self.assertNotIn(glosscredits.TEX, syncunits._files_under(str(self.book), "book"), "sync carries it")
        take, _left = bundle._carried("book", str(self.book), "text")
        self.assertNotIn(glosscredits.TEX, take, "a bundle carries it")
        self.assertFalse(glosscredits.TEX.endswith(".tex"), "it is never read as a chapter")

    def test_both_builds_write_it_first(self):
        sh = (ROOT / "build.sh").read_text(encoding="utf-8")
        self.assertIn("glosscredits.py", sh)
        self.assertIn(glosscredits.TEX, sh, "build.sh's PDF key holds it")
        py = (ROOT / "lib" / "bookbuild.py").read_text(encoding="utf-8")
        self.assertIn("glosscredits.write_tex", py)


if __name__ == "__main__":
    unittest.main()
