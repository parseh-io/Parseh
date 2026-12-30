# SPDX-License-Identifier: GPL-3.0-or-later
"""The pictures and the recording the starters show, in the hands of the programs that read them: the pictures made into
PDF, the recording's length by ffmpeg, and a document with them printed by the real XeLaTeX.  All the rest of them:
tests/smart/fn/studio-starters.py and page/studio-starters.mjs.

    python3 -m unittest discover -s tests -p test_starter_media.py
"""
import json
import shutil
import subprocess
import tempfile
import unittest
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

import clips      # noqa: E402
import server     # noqa: E402
import store      # noqa: E402

ASSETS = ROOT / "markdown" / "exlex" / "starters" / "assets"
APPLE = ASSETS / "images" / "starter-apple.svg"
HOUSE = ASSETS / "images" / "starter-house.svg"
CHIME = ASSETS / "audio" / "starter-chime.mp3"

try:
    import pymupdf
except ImportError:
    pymupdf = None

HEAD = """---
title: Starter pictures
subtitle: a picture and a recording everywhere
note: a test document
lang: en
target: %s
---
"""
# everywhere the dialect puts a picture or a recording, naming the starter's
# files -- and one picture of the document's own, which it does not hold
EVERYWHERE = """
![an apple](images/starter-apple.svg)

![a chime](audio/starter-chime.mp3)

![a cat of its own](images/cat.png)

:::exercise flashcard
card-type: vocab
target: [house]{tl}
meaning: a building to live in
front-image: images/starter-house.svg
back-audio: audio/starter-chime.mp3
:::

:::exercise single-choice
image: images/starter-apple.svg
audio: audio/starter-chime.mp3
prompt: What is it?
- [x] an apple
- [ ] a house
:::
"""


class Fake:
    """What the studio's routes use of a handler, recording the answer."""

    def __init__(self, body=None, query=""):
        self.body = body
        self.query = urllib.parse.parse_qs(query)
        self.sent = None

    def _json_body(self):
        return self.body

    def send_json(self, payload, status=200):
        self.sent = (status, payload)

    def send_file(self, path, download_name=None, inline_type=None):
        # read now: a route may delete its temporary file once the answer is sent (the studio's Backup)
        self.sent = ("file", Path(path), download_name, Path(path).read_bytes())

    def send_bytes(self, data, ctype, status=200, headers=None):
        self.sent = (status, ctype, data)


class LibraryCase(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(prefix="parseh-starter-media-")
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)
        self.lib = self.tmp / "library"
        self.lib.mkdir()
        was = store.use_library(self.lib)
        self.addCleanup(store.use_library, was)
        # an empty clip tray: nothing here may come from the real one
        (self.tmp / "clips").mkdir()
        was_tray = store.CLIPS_DIR
        store.set_clips_dir(self.tmp / "clips")
        self.addCleanup(store.set_clips_dir, was_tray)

    @staticmethod
    def head(target, title="Starter pictures"):
        """HEAD under another title: a document's name is its title, and no
        two documents of one library share one (store, "names")."""
        return (HEAD % target).replace("title: Starter pictures", "title: " + title, 1)

    def create(self, body="", target="en"):
        # the first document is "Starter pictures", the next ones numbered
        self.made = getattr(self, "made", 0) + 1
        title = "Starter pictures" if self.made == 1 else "Starter pictures %d" % self.made
        h = Fake({"markdown": self.head(target, title) + body})
        server.api_create(h)
        self.assertEqual(h.sent[0], 201, h.sent)
        return h.sent[1]["meta"]["id"]

    def save(self, doc, body, target="en"):
        # saved under the name it has, so a save is never a rename
        h = Fake({"markdown": self.head(target, store.get(doc)[0]["title"]) + body})
        server.api_save(h, doc)
        self.assertEqual(h.sent[0], 200, h.sent)

# ---------------------------------------------------------------- the files

class ShippedFiles(unittest.TestCase):
    @unittest.skipUnless(pymupdf, "PyMuPDF is not installed: the PDF build cannot turn an SVG into a PDF")
    def test_the_pdf_build_can_read_the_pictures(self):
        # what envsetup.stage_images does with every SVG before XeLaTeX sees it
        for f in (APPLE, HOUSE):
            with pymupdf.open(str(f)) as svg:
                pdf = svg.convert_to_pdf()
            with pymupdf.open("pdf", pdf) as doc:
                self.assertEqual(doc.page_count, 1)
                self.assertTrue(doc[0].get_drawings(), "%s is drawn, not blank" % f.name)

    def test_the_recording_is_a_short_small_mp3(self):
        seconds = clips.plays(str(CHIME))
        if seconds is None:
            self.skipTest("no ffmpeg here to hear how long it is")
        self.assertAlmostEqual(seconds, 1.5, delta=0.3)
        ffprobe = shutil.which("ffprobe")
        if ffprobe:
            out = subprocess.run([ffprobe, "-v", "error", "-show_entries", "stream=channels",
                                  "-of", "csv=p=0", str(CHIME)], capture_output=True, text=True)
            self.assertEqual(out.stdout.strip(), "1", "mono")

# ---------------------------------------------------------------- the PDF

@unittest.skipUnless(shutil.which("xelatex"), "xelatex is not installed: no PDF to build")
@unittest.skipUnless(pymupdf, "PyMuPDF is not installed: the build cannot turn an SVG into a PDF")
class PdfTests(LibraryCase):
    def test_a_document_showing_the_starters_pictures_builds(self):
        # left to right and right to left alike: the picture is no language's
        for target in ("en", "fa"):
            with self.subTest(target=target):
                # the house on a line of its own too: a card's picture is
                # not printed (texgen), a figure and an exercise's are
                doc = self.create(EVERYWHERE.replace("\n![a cat of its own](images/cat.png)\n",
                                                     "\n![a house](images/starter-house.svg)\n"),
                                  target=target)
                build = server.build_pdf(doc, 1.52)
                self.assertEqual(build["status"], "ok", json.dumps(build)[:2000])
                out = store.doc_dir(doc) / "build"
                for name in ("starter-apple.svg.pdf", "starter-house.svg.pdf"):
                    self.assertTrue((out / "images" / name).is_file(), name)
                tex = (out / "main.tex").read_text(encoding="utf-8")
                self.assertIn("images/starter-apple.svg.pdf", tex)
                self.assertIn("images/starter-house.svg.pdf", tex)
                # the apple's red is on the first page: the picture was drawn
                # (some ten thousand such pixels at this size; the title and
                # the rules in the accent colour, a couple of hundred)
                with pymupdf.open(str(out / "main.pdf")) as pdf:
                    pix = pdf[0].get_pixmap(dpi=40)
                red = 0
                for i in range(0, len(pix.samples), pix.n):
                    r, g, b = pix.samples[i:i + 3]
                    if r > 180 and g < 110 and b < 100:
                        red += 1
                self.assertGreater(red, 2000, "no red apple on the page")

    def test_a_picture_deleted_since_the_last_build_is_not_printed(self):
        # the build's own copy of it stayed behind and went on being
        # printed, the reading view showing it missing; a picture the page
        # names and the document lacks stops the build instead, by name
        body = "\n![an apple](images/starter-apple.svg)\n\n![a house](images/starter-house.svg)\n"
        doc = self.create(body)
        self.assertEqual(server.build_pdf(doc, 1.52)["status"], "ok")
        staged = store.doc_dir(doc) / "build" / "images"
        self.assertTrue((staged / "starter-apple.svg.pdf").is_file())
        store.delete_image(doc, "starter-apple.svg")
        self.save(doc, body)
        build = server.build_pdf(doc, 1.52)
        self.assertEqual(build["status"], "error")
        self.assertIn("images/starter-apple.svg.pdf", build.get("error", ""))
        self.assertEqual(sorted(p.name for p in staged.iterdir()),
                         ["starter-house.svg", "starter-house.svg.pdf"])
        # the line taken out, it builds, the house alone
        self.save(doc, "\n![a house](images/starter-house.svg)\n")
        self.assertEqual(server.build_pdf(doc, 1.52)["status"], "ok")


if __name__ == "__main__":
    unittest.main()
