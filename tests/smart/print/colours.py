# SPDX-License-Identifier: GPL-3.0-or-later
"""A WORD COLOURED IN PARTS, ON THE PAPER: XeLaTeX makes the PDF, and its colours are looked for in the picture of the page.  The rest:
fn/studio-segments.py."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

import htmlgen
import mdparser
import texgen


class RenderTests(unittest.TestCase):
    def setUp(self):
        texgen.set_target("fa")
        htmlgen.set_target("fa")
        htmlgen.reset_state()


    @unittest.skipUnless(shutil.which("xelatex") and shutil.which("pdftoppm"),
                         "needs xelatex and pdftoppm")
    def test_real_pdf_engine_renders_colours_in_every_container(self):
        word = "[[ک[ت]{teal}[ا]{indigo}ب]]"
        cases = {
            "paragraph": word + "\n",
            "heading": "## A %s title\n" % word,
            "target_mark": "[%s]{tl}\n" % word,
            "prompt": (":::exercise single-choice\n"
                       "prompt: Pick %s now.\n"
                       "- [x] yes\n- [ ] no\n:::\n" % word),
        }
        with tempfile.TemporaryDirectory(prefix="parseh-segcolour-") as td:
            fonts = Path(td) / "fonts"
            fonts.mkdir()
            for name in ("Vazirmatn-Regular.ttf", "Vazirmatn-Bold.ttf"):
                shutil.copy2(ROOT / "markdown" / "exlex" / "assets" / "fonts" / name,
                             fonts / name)
            for name, body in cases.items():
                with self.subTest(container=name):
                    md = "---\ntitle: T\nlang: en\ntarget: fa\n---\n\n" + body
                    tex = texgen.generate(*mdparser.parse(md), colophon=False)
                    self.assertEqual(1, tex.count(r"\segword{کتاب}"))
                    self.assertNotIn("[[", tex)
                    self.assertNotIn("\x05", tex)
                    main = Path(td) / (name + ".tex")
                    main.write_text(tex, encoding="utf-8")
                    done = subprocess.run(
                        [shutil.which("xelatex"), "-interaction=nonstopmode",
                         "-halt-on-error", main.name], cwd=td, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, text=True, timeout=90)
                    self.assertEqual(0, done.returncode, done.stdout[-4000:])
                    pdf = Path(td) / (name + ".pdf")
                    self.assertTrue(pdf.exists())
                    raster = subprocess.run(
                        [shutil.which("pdftoppm"), "-r", "220", "-f", "1",
                         "-singlefile", str(pdf), str(Path(td) / name)], cwd=td,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        text=True, timeout=90)
                    self.assertEqual(0, raster.returncode, raster.stdout[-2000:])
                    colours = list(_ppm_pixels(Path(td) / (name + ".ppm")))
                    teal = sum(g > 55 and b > 50 and r < g * .65
                               and abs(g - b) < 35 for r, g, b in colours)
                    indigo = sum(b > 70 and b > r * 1.45 and b > g * 1.35
                                 for r, g, b in colours)
                    self.assertGreater(teal, 20, "teal piece did not reach the PDF")
                    self.assertGreater(indigo, 8, "indigo piece did not reach the PDF")


def _ppm_pixels(path):
    """Read the P6 file emitted by pdftoppm without an optional image API."""
    raw = path.read_bytes()
    tokens, at = [], 0
    while len(tokens) < 4:
        while at < len(raw) and chr(raw[at]).isspace():
            at += 1
        if raw[at:at + 1] == b"#":
            at = raw.find(b"\n", at) + 1
            continue
        end = at
        while end < len(raw) and not chr(raw[end]).isspace():
            end += 1
        tokens.append(raw[at:end])
        at = end
    while at < len(raw) and chr(raw[at]).isspace():
        at += 1
    magic, width, height, maximum = tokens
    if magic != b"P6" or maximum != b"255":
        raise AssertionError("unexpected PPM header: %r" % (tokens,))
    pixels = raw[at:]
    expected = int(width) * int(height) * 3
    if len(pixels) != expected:
        raise AssertionError("PPM has %d bytes, expected %d" % (len(pixels), expected))
    return zip(pixels[0::3], pixels[1::3], pixels[2::3])
