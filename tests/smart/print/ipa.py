# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SOUNDS OF A BOOK (IPA) ON THE PAPER: LuaLaTeX makes a small book, and no letter of them is missing from the PDF."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
import texwrite

FIXTURE = ROOT / "tests" / "fixtures" / "books" / "persian" / "mini-fa"


def has_font(name):
    fc = shutil.which("fc-list")
    return bool(fc and subprocess.run([fc, name], capture_output=True, text=True).stdout.strip())


TOOLS = all(shutil.which(t) for t in ("lualatex", "pdftotext"))
# a line of Persian in IPA, with the letters the roman lacks -- and the stress and length marks
LINES = ("ˈʃoɾuːʔ ʒɒːle ɡæɾm", "ˈtʃeʃm ɪn ʊ ɔ ʌ ɑː", "xejli ˈχub e ɒːn")
MISSING = "ʃʒɒɔɪʊɑʌɡɾʔˈː"


@unittest.skipUnless(TOOLS, "needs lualatex and pdftotext")
@unittest.skipUnless(has_font("DejaVu Serif"), "DejaVu Serif is not installed: the roman has no fallback face here")
class AnIpaEditionInThePdf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.td.cleanup)
        root = Path(cls.td.name)
        (root / "lib").symlink_to(ROOT / "lib")
        # the fixture's main.tex reaches lib/ by climbing five levels from the book: two more than the tree
        # of the books has under its root, so the book stands two levels down
        cls.book = root / "a" / "b" / "books" / "persian" / "mini-fa"
        shutil.copytree(FIXTURE, cls.book, ignore=shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
        chunks = [r for r in texwrite.read_chunks(str(cls.book / "ch1.tex")) if r["macro"] != "chp"]
        for r, line in zip(chunks, LINES):
            texwrite.edit_chunk(str(cls.book / "ch1.tex"), r["index"], {"tr": line})
        cls.built = subprocess.run(["lualatex", "-interaction=nonstopmode", "main.tex"], cwd=str(cls.book),
                                 capture_output=True, text=True, timeout=900)
        cls.log = (cls.book / "main.log").read_text(encoding="utf-8", errors="replace") if (cls.book / "main.log").exists() else ""

    def test_it_builds(self):
        self.assertTrue((self.book / "main.pdf").exists(), self.built.stdout[-1500:])

    def test_no_letter_of_the_ipa_is_a_hole_in_the_page(self):
        holes = [l for l in self.log.splitlines() if l.startswith("Missing character")]
        mine = [l for l in holes if any(c in l for c in MISSING)]
        self.assertEqual(mine, [], "the roman has no glyph for these and nothing took over:\n" + "\n".join(mine[:6]))

    def test_the_letters_are_in_the_pdfs_text(self):
        text = subprocess.run(["pdftotext", "-layout", str(self.book / "main.pdf"), "-"], capture_output=True, text=True).stdout
        flat = re.sub(r"\s+", "", text)
        for c in "ʃʒɒɔɪʊɑʌɡɾʔː":
            self.assertIn(c, flat, "%r is not in the PDF" % c)
