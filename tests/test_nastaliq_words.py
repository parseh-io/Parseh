#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The interface's Nastaliq words, already shaped (lib/nastaliqwords.py, a0.7.3).

* the committed font holds every word of WORDS, one glyph each, with Nastaliq's own vertical metrics (a line set in
  it is as tall as it was, its baseline where it was);
* no stylesheet gives Nastaliq ITSELF to an element of the interface any more: what still names it is a font rule or
  content a person reads in it (a book's fourth level, a title in its own language), listed here one by one;
* every rule that gives the words' face names one of the elements that hold one of the words.

The browser half (tests/nastaliq_words.mjs) checks what the pages do: what they ask for, what each element holds,
and that the words look as Nastaliq draws them.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))

import nastaliqwords  # noqa: E402

SHEETS = ["lib/parseh.css", "lib/mobile.css", "lib/tex2html.py", "youtube/lib/style.css",
          "markdown/app/static/app.css", "markdown/app/static/mobile.css", "markdown/app/static/sheet.css",
          "html-guide/assets/guide.css", "html-guide/engine/bar.py"]

# what may still be drawn in Nastaliq: content, never the interface's own words
CONTENT_NASTALIQ = {
    "a.book .fa",                       # a book's title in its own language, on the computer's shelf
    ".m-book .m-btitle",                # the same on a device's shelf
    ".p4",                              # a reader's fourth level (the sentence in Nastaliq)
    "header .ttl .fa-ttl",              # a video's title in its own language, in the player's header
    ".rtl-modal .rtlbox.alt",           # the studio: a document's own text in its alternative face
    ".sheet .fa-alt",                   # the same, on the document's page
    ".sheet .fa-nasta",                 # its first name, still written beside it
}
# the elements of the interface given the words' face, and the words each of them holds
WORDS_ELEMENTS = {
    ".parseh-bar .home .glyph", "html header a.home.glyph", "header a.home.glyph", ".hub .brand .fa",
    "a.door .dfa", ".m-brand .fa", ".m-door .m-dfa", ".m-topbar .m-home .glyph", ".hublink .glyph",
    ".ps-glyph", ".g-glyph", ".g-hero .g-hero-fa",
}


def rules(text):
    """(selector, declarations) of every rule of a stylesheet (or of CSS inside a Python file's strings)."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", text):
        # CSS written in a Python file's strings (engine/bar.py): the selector is what follows the last quote
        sel = m.group(1).replace("\\n", "\n").split('"')[-1]
        yield " ".join(sel.split()), m.group(2)


class TheFont(unittest.TestCase):
    def test_every_word_is_in_the_font(self):
        self.assertTrue(nastaliqwords.OUT.is_file(), "lib/fonts/ParsehNastaliqWords.woff2 is committed")
        missing = nastaliqwords.word_set() - nastaliqwords.font_words()
        self.assertFalse(missing, "the font lacks %s: run python3 lib/nastaliqwords.py" % sorted(missing))

    def test_nastaliqs_metrics(self):
        from fontTools.ttLib import TTFont
        a, b = TTFont(str(nastaliqwords.SOURCE)), TTFont(str(nastaliqwords.OUT))
        self.assertEqual(a["head"].unitsPerEm, b["head"].unitsPerEm)
        for t, keys in (("hhea", ("ascent", "descent", "lineGap")),
                        ("OS/2", ("sTypoAscender", "sTypoDescender", "sTypoLineGap", "usWinAscent", "usWinDescent"))):
            for k in keys:
                self.assertEqual(getattr(a[t], k), getattr(b[t], k), "%s.%s as Nastaliq's" % (t, k))

    def test_each_word_one_glyph(self):
        from fontTools.ttLib import TTFont
        f = TTFont(str(nastaliqwords.OUT))
        order = set(f.getGlyphOrder())
        for key, _w in nastaliqwords.WORDS:
            self.assertIn("word_" + key, order)
            self.assertGreater(f["hmtx"]["word_" + key][0], 0, key + " has its width")

    def test_licensed_and_listed(self):
        import notices
        files = [x for fam in notices.FONTS for x in fam[3]]
        self.assertIn("ParsehNastaliqWords.woff2", files)
        self.assertIn("`ParsehNastaliqWords.woff2`", (ROOT / "lib/fonts/README.md").read_text(encoding="utf-8"))
        # held on a device for the computer's absence, with the other faces
        self.assertIn('"/lib/fonts/ParsehNastaliqWords.woff2"', (ROOT / "lib/offline.py").read_text(encoding="utf-8"))


class TheSheets(unittest.TestCase):
    def test_nastaliq_names_content_only(self):
        for path in SHEETS:
            text = (ROOT / path).read_text(encoding="utf-8")
            for sel, decl in rules(text):
                if "Nastaliq Urdu" not in decl or sel.startswith("@font-face"):
                    continue
                for one in sel.split(","):
                    one = one.strip()
                    self.assertIn(one, CONTENT_NASTALIQ,
                                  "%s: %s draws in Nastaliq itself -- content only, or the words' face" % (path, one))

    def test_alt_face_names_content_only(self):
        # --tl-alt is Nastaliq for Persian: a rule that takes it draws a person's content, never the interface
        for path in SHEETS:
            for sel, decl in rules((ROOT / path).read_text(encoding="utf-8")):
                if not re.search(r"font-family\s*:\s*var\(--tl-alt", decl):
                    continue
                for one in sel.split(","):
                    self.assertIn(one.strip(), CONTENT_NASTALIQ, "%s: %s takes the alternative face" % (path, one))

    def test_words_face_on_known_elements(self):
        seen = set()
        for path in SHEETS:
            for sel, decl in rules((ROOT / path).read_text(encoding="utf-8")):
                if "Parseh Nastaliq Words" not in decl or sel.startswith("@font-face"):
                    continue
                for one in sel.split(","):
                    self.assertIn(one.strip(), WORDS_ELEMENTS, "%s: %s is given the words' face" % (path, one))
                    seen.add(one.strip())
        self.assertEqual(seen, WORDS_ELEMENTS, "every element of the list still takes the face")

    def test_the_markup_writes_the_words(self):
        # the hubs' brand and doors, the settings door, the guide's front page: their Persian is one of the words
        words = nastaliqwords.word_set()
        import html as H
        for path in ("serve.py", "lib/appsettings.py", "html-guide/index.html"):
            text = (ROOT / path).read_text(encoding="utf-8")
            for m in re.finditer(r'class="(?:fa|dfa|m-dfa|g-hero-fa)"[^>]*>([^<]*)<', text):
                self.assertIn(H.unescape(m.group(1)).strip(), words, "%s writes %r" % (path, m.group(1)))


if __name__ == "__main__":
    unittest.main()
