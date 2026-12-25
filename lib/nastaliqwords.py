#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE INTERFACE'S NASTALIQ WORDS, ALREADY SHAPED (a0.7.3).

Parseh writes a few fixed Persian words of its own interface in Nastaliq: the پ of the home link in every bar, the
brand پارسه on the hubs and the guide's front page, and the Persian names of the hub's doors.  Shaping Nastaliq is
heavy (its cascade, its dots, its contextual forms): measured on another device in the app (a0.7.2), a hub drawn
after the font had to be shaped again held the page's renderer for 15 s -- every tap, back and home waited behind it.

So these words are not shaped by the page any more.  They are shaped ONCE, here, by Chromium in the same font
(lib/fonts/NotoNastaliqUrdu.woff2), and each whole word is drawn into ONE glyph of a small font of its own,
lib/fonts/ParsehNastaliqWords.woff2 ("Parseh Nastaliq Words"):

* a ligature (rlig, liga, ccmp) turns the word's letters into its glyph, so the page keeps the real Persian text --
  read by a screen reader, found by a search, copied as it is -- and shaping it is one substitution;
* the glyph is the shaped word itself: the glyphs Chromium chose and where it put them, read back from a PDF of it
  (the PDF keeps the font's own glyph numbers), drawn from the font's own outlines -- the look does not change;
* the font keeps Nastaliq's vertical metrics, so a line set in it is exactly as tall, with its baseline where it was;
* each letter alone keeps its plain Nastaliq form, so a browser that did not form the ligature still writes the word,
  only unjoined.

A word missing from WORDS would be written in those plain forms: tests/test_nastaliq_words.py checks that every
element the stylesheets give this face holds one of the words, and that the font holds every word of WORDS.

The font is built by `python3 lib/nastaliqwords.py` (a step for whoever changes WORDS; the font is committed, the
person never runs it).  It needs the tests' toolchain: deno and Chromium (CHROME_BIN) for the shaping, fontTools
and PyMuPDF for the drawing.  Nothing here runs when Parseh serves a page.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = HERE / "fonts" / "NotoNastaliqUrdu.woff2"
OUT = HERE / "fonts" / "ParsehNastaliqWords.woff2"
FAMILY = "Parseh Nastaliq Words"
# the one place the face is named in a stylesheet: every rule that gives it is checked by the tests
CSS_FAMILY = "'%s'" % FAMILY

# key -> the word, as the pages write it (the ZWNJ of کتاب‌ها and تمرین‌ها included)
WORDS = (
    ("pe", "پ"),                                                   # پ, the home link's mark
    ("parseh", "پارسه"),                       # پارسه
    ("books", "کتاب‌ها"),            # کتاب‌ها
    ("videos", "ویدیوها"),           # ویدیوها
    ("notebook", "دفتر"),                           # دفتر
    ("exercises", "تمرین‌ها"),  # تمرین‌ها
    ("later", "بعداً"),                        # بعداً
    ("words", "واژه‌ها"),                 # واژه‌ها, the Words door (a0.8.0)
    ("texts", "متن‌ها"),                   # متن‌ها, the Texts shelf (a0.8.7)
    ("dictionary", "فرهنگ"),               # فرهنگ, the Dictionary door (a0.8.7)
    ("guide", "راهنما"),                  # راهنما
    ("settings", "تنظیمات"),         # تنظیمات
)


def word_set():
    return {w for _k, w in WORDS}


def font_words(path=OUT):
    """The words the built font turns into one glyph each (its ligatures, and a word of one letter by its cmap)."""
    from fontTools.ttLib import TTFont
    f = TTFont(str(path))
    cmap = f.getBestCmap()
    back = {g: chr(c) for c, g in cmap.items()}
    got = set()
    for c, g in cmap.items():
        if g.startswith("word_"):
            got.add(chr(c))
    for lookup in f["GSUB"].table.LookupList.Lookup:
        for st in lookup.SubTable:
            for first, ligs in getattr(st, "ligatures", {}).items():
                for lig in ligs:
                    got.add("".join(back[g] for g in [first] + list(lig.Component)))
    return got


def _shape(tmp):
    """Chromium's shaping of every word: a PDF each, and where each run stands (tests/nastaliq_words_shape.mjs)."""
    words = tmp / "words.json"
    words.write_text(json.dumps([list(w) for w in WORDS], ensure_ascii=False), encoding="utf-8")
    deno = os.environ.get("DENO", "deno")
    subprocess.run([deno, "run", "--allow-all", str(ROOT / "tests" / "nastaliq_words_shape.mjs"), str(words), str(tmp)],
                   check=True)
    return json.loads((tmp / "shape.json").read_text(encoding="utf-8"))


def _placed(pdf, geo):
    """The glyphs of one shaped word: (glyph number, x, y) in font units from the run's origin, y up."""
    import pymupdf
    page = pymupdf.open(str(pdf))[0]
    k_pt = 0.75                                     # a CSS pixel is 3/4 of a point in Chromium's PDF
    left, base = geo["left"] * k_pt, geo["base"] * k_pt
    out = []
    for span in page.get_texttrace():
        if "Nastaliq" not in span["font"]:
            raise SystemExit("an unexpected face in %s: %s" % (pdf, span["font"]))
        units = 1000.0 / span["size"]
        for _u, gid, origin, _bbox in span["chars"]:
            out.append((gid, (origin[0] - left) * units, (base - origin[1]) * units))
    if not out:
        raise SystemExit("no glyphs in %s" % pdf)
    return out


def build():
    from fontTools.fontBuilder import FontBuilder
    from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont

    src = TTFont(str(SOURCE))
    upem = src["head"].unitsPerEm
    if upem != 1000:
        raise SystemExit("the build reads the PDF in thousandths of an em; this Nastaliq has %d units" % upem)
    order, gs, hm = src.getGlyphOrder(), src.getGlyphSet(), src["hmtx"]
    scmap = src.getBestCmap()

    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        geo = _shape(tmp)
        placed = {k: _placed(tmp / (k + ".pdf"), geo[k]) for k, _w in WORDS}

    def draw(parts):
        pen = TTGlyphPen(None)
        for gid, x, y in parts:
            gs[order[gid]].draw(TransformPen(pen, (1, 0, 0, 1, round(x), round(y))))
        return pen.glyph()

    chars = sorted({c for _k, w in WORDS for c in w})
    single = {w: k for k, w in WORDS if len(w) == 1}
    names, glyphs, metrics, cmap = [".notdef"], {}, {}, {}
    glyphs[".notdef"] = TTGlyphPen(None).glyph()
    metrics[".notdef"] = (500, 0)
    for c in chars:
        cp = ord(c)
        if c in single:                              # a word of one letter: the letter IS the word's glyph
            name = "word_" + single[c]
        else:
            name = "uni%04X" % cp
            sg = scmap.get(cp)
            if sg is None or cp == 0x200C:           # ZWNJ: nothing, and no width
                glyphs[name] = TTGlyphPen(None).glyph()
                metrics[name] = (0, 0)
            else:                                    # its plain form, should a browser not join the word
                pen = TTGlyphPen(None)
                gs[sg].draw(pen)
                glyphs[name] = pen.glyph()
                metrics[name] = (hm[sg][0], 0)
        names.append(name)
        cmap[cp] = name
    for k, w in WORDS:
        name = "word_" + k
        if name not in names:
            names.append(name)
        glyphs[name] = draw(placed[k])
        metrics[name] = (round(geo[k]["width"] * upem / geo[k]["size"]), 0)

    fb = FontBuilder(upem, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    glyf = fb.font["glyf"]
    lsb = {}
    for n in names:
        g = glyf[n]
        g.recalcBounds(glyf)
        lsb[n] = g.xMin if g.numberOfContours else 0
    fb.setupHorizontalMetrics({n: (metrics[n][0], lsb[n]) for n in names})
    h = src["hhea"]
    fb.setupHorizontalHeader(ascent=h.ascent, descent=h.descent, lineGap=h.lineGap)
    sn = src["name"]
    copyright_ = (sn.getDebugName(0) or "") + " Words drawn from it by Parseh (lib/nastaliqwords.py)."
    fb.setupNameTable({"familyName": FAMILY, "styleName": "Regular", "copyright": copyright_,
                       "uniqueFontIdentifier": FAMILY + " " + (sn.getDebugName(5) or ""),
                       "fullName": FAMILY, "psName": FAMILY.replace(" ", ""),
                       "version": sn.getDebugName(5) or "Version 1.0",
                       "licenseDescription": sn.getDebugName(13) or "", "licenseInfoURL": sn.getDebugName(14) or ""})
    o = src["OS/2"]
    fb.setupOS2(sTypoAscender=o.sTypoAscender, sTypoDescender=o.sTypoDescender, sTypoLineGap=o.sTypoLineGap,
                usWinAscent=o.usWinAscent, usWinDescent=o.usWinDescent, fsSelection=o.fsSelection,
                achVendID=o.achVendID, usWeightClass=o.usWeightClass, fsType=o.fsType, version=o.version)
    fb.setupPost()
    fb.setupHead(unitsPerEm=upem, created=src["head"].created, modified=src["head"].created)
    fea = ["languagesystem DFLT dflt;", "languagesystem arab dflt;", "lookup WORDS {"]
    # the longest first, should one word ever begin another
    for k, w in sorted(WORDS, key=lambda kw: -len(kw[1])):
        if len(w) > 1:
            fea.append("  sub %s by word_%s;" % (" ".join(cmap[ord(c)] for c in w), k))
    fea += ["} WORDS;", "feature rlig { lookup WORDS; } rlig;", "feature liga { lookup WORDS; } liga;",
            "feature ccmp { lookup WORDS; } ccmp;"]
    addOpenTypeFeaturesFromString(fb.font, "\n".join(fea) + "\n")
    fb.font.flavor = "woff2"
    fb.save(str(OUT))
    missing = word_set() - font_words(OUT)
    if missing:
        raise SystemExit("the built font lacks: %s" % ", ".join(sorted(missing)))
    print("%s: %d words, %d bytes" % (OUT.relative_to(ROOT), len(WORDS), OUT.stat().st_size))


if __name__ == "__main__":
    sys.exit(build())
