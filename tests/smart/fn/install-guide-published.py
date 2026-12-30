# SPDX-License-Identifier: GPL-3.0-or-later
"""THE GUIDE AS IT IS PUBLISHED, AS IT IS INSTALLED, AND AS SOMEBODY ELSE'S (html-guide/build.py --pages, a plain compile, --export): the
real guide compiled each way.  Only the published one wears the bar with Parseh's name, and holds the icons a device installs Parseh with."""
import importlib.util
import re
import sys
from pathlib import Path

from fn import ROOT, test
import project as P

GUIDE, FACE = ROOT / "html-guide", "texgyrechorus-mediumitalic.otf"
FONT = (ROOT / "lib/fonts" / FACE).read_bytes()
# type set in the face, or its file named: a page may say the face's name in words
DRAWN = re.compile(r"font(?:-family)?\s*:(?:&\w+;|[^;}<])*Chorus|texgyrechorus", re.I)
# (its address in no page here: a link from the root would leave the guide's folder on parseh.io)
AWAY = re.compile(r"""\s(?:href|src)="/[^"]|url\(\s*['"]?/(?!/)""")


def builder(at):
    """build.py of the guide in `at`, with that guide's own engine; Parseh's is read once, so that a fault is put into what is there."""
    if at == GUIDE and "guide_build" in sys.modules:
        return sys.modules["guide_build"]
    for k in [k for k in sys.modules if k.split(".")[0] == "engine"]:
        del sys.modules[k]
    sys.path.insert(0, str(at))
    spec = importlib.util.spec_from_file_location("guide_build", at / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    return build


sys.modules["guide_build"] = builder(GUIDE)
import engine.bar, engine.export, engine.render, engine.site, engine.studio      # noqa: E401,E402,F401


def pages(at):
    """Every page there -> its text; one that only sends on is apart."""
    text = {p.relative_to(at).as_posix(): p.read_text(encoding="utf-8") for p in sorted(Path(at).rglob("*.html"))}
    on = {p for p, x in text.items() if 'http-equiv="refresh"' in x}
    return {p: x for p, x in text.items() if p not in on}, [text[p] for p in on]


wrong = lambda have, ok: [p for p, x in have.items() if not ok(p, x)]


@test("the published guide: its bar")
def _(t):
    site = t.tmp / "_site"
    t.eq(builder(GUIDE).assemble_pages(site).errors, [], "it compiles")
    have, on = pages(site)
    t.eq((len(have) > 100, {"index.html", "site/showcase.html"} - set(have)), (True, set()), "whole, from its front page on")
    bars = {p: re.findall(r'<header class="ps-bar".*?</header>', x, re.S) for p, x in have.items()}
    t.eq(wrong(have, lambda p, x: len(bars[p]) == 1 and x.index('<header class="ps-bar"') < x.index('<header class="g-top"') and 'class="guide' in x), [], "one bar on every page, above the guide's own")
    t.eq([x for x in on if "ps-bar" in x], [], "none on what only sends on")
    bars = {p: x[0] for p, x in bars.items()}
    nav = lambda p: re.findall(r'<a href="([^"]*)"([^>]*)>([^<]*)</a>', re.search(r'<nav class="ps-nav"[^>]*>(.*?)</nav>', bars[p], re.S).group(1))
    home, more = [P.WEBSITE_URL], [P.WEBSITE_URL + "examples/", P.WEBSITE_URL + "downloads/"]
    t.eq(wrong(have, lambda p, x: re.findall(r'<a class="ps-home" href="([^"]*)"', x) == home and ">Parseh</span>" in bars[p]), [], "Parseh's name leads to its site")
    t.eq(wrong(have, lambda p, _x: [(a[2], "aria-current" in a[1]) for a in nav(p)] == [("Guide", True), ("Examples", False), ("Downloads", False)]), [], "with the site's own three links, the guide marked")
    t.eq(wrong(have, lambda p, _x: ((site / p).parent / nav(p)[0][0]).resolve() == site / "index.html" and [a[0] for a in nav(p)[1:]] == more), [], "the guide's to its front page, the others to the site")
    t.eq(wrong(have, lambda p, _x: bars[p].count('<button class="ps-lang"') == 1 and re.findall(r'<span class="ps-glyph"[^>]*><i>(.)</i>', bars[p]) == ["\u067e"]), [], "the flag and the letter of the logo")
    t.eq(wrong(have, lambda p, _x: re.findall(r'(?:href|src)="((?:[a-z]+:)?//[^"]*|https?:[^"]*)"', bars[p]) == home + more and "<img" not in bars[p]), [], "it fetches nothing from another place")
    css, js = ({p: (re.search(r'<%s id="ps-bar-%s">(.*?)</%s>' % (k, i, k), x, re.S) or [0, ""])[1] for p, x in have.items()} for k, i in (("style", "css"), ("script", "js")))
    faces = {p: re.findall(r"url\(([^)]*)\)", x) for p, x in css.items()}
    t.eq(wrong(have, lambda p, _x: js[p] and not re.search(r"https?:|//[a-z]|@import|fetch\(|XMLHttpRequest|url\([^)]", re.sub(r"url\([^)]*\)", "", css[p]) + js[p])), [], "nor does what draws it")
    t.eq(wrong(have, lambda p, _x: len(faces[p]) == 2 and not [f for f in faces[p] if not ((site / p).parent / f).resolve().is_file()]), [], "its two faces are found from every page")
    names = [re.search(r"@font-face\{font-family:'TeX Gyre Chorus';src:url\(([^)]+)\) format\('opentype'\)", x)[1] for x in css.values()]
    t.eq({((site / p).parent / n).resolve() for p, n in zip(css, names)}, {site / "site/_parseh/fonts" / FACE}, "Parseh's name in the site's own")
    t.eq((site / "site/_parseh/fonts" / FACE).read_bytes() == FONT, True, "the font that Parseh carries")
    t.has(css["index.html"], ".ps-name{font-family:'TeX Gyre Chorus','Apple Chancery',cursive;font-size:27px;line-height:1}", "set as the site sets it")
    letter = re.search(r"@font-face\{font-family:'Noto Nastaliq Urdu';\s*src:url\(([^)]+)\)", (site / "assets/guide.css").read_text(encoding="utf-8"))[1]
    t.eq((site / "assets" / letter).read_bytes()[:4], b"wOF2", "and the letter's is there too")
    t.eq(wrong(have, lambda _p, x: not AWAY.search(x)), [], "every link is from the page it is on, for the guide is not at the root")


@test("the published guide: the icons")
def _(t):
    site, icons = t.tmp / "_site", ROOT / "lib/icons"
    builder(GUIDE).assemble_pages(site)
    here = {p.name: p.read_bytes() for p in icons.glob("*.png")}
    size = lambda b: (int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big"))
    t.eq(P.ICONS_URL, P.SITE + "lib/icons/", "where a device's browser asks for them")
    t.eq({p.relative_to(site / "lib").as_posix(): p.read_bytes() == here.get(p.name) for p in (site / "lib").rglob("*") if p.is_file()}, {"icons/" + n: True for n in here}, "they are there, and nothing else of lib/")
    t.eq({n: size(b) for n, b in here.items()}, {"parseh-192.png": (192, 192), "parseh-512.png": (512, 512), "parseh-maskable-512.png": (512, 512), "apple-touch-icon.png": (180, 180)}, "each of its size")


@test("the installed guide")
def _(t):
    builder(GUIDE)
    from engine.site import Site
    out = t.tmp / "site"
    t.eq(Site(GUIDE).build(out).errors, [], "it compiles")
    for what, at in (("made now", out), ("the one Parseh carries", GUIDE / "site")):
        have, on = pages(at)
        t.eq((len(have) > 100, [p for p, x in have.items() if "ps-bar" in x], [x for x in on if "ps-bar" in x]), (True, [], []), "no bar: " + what)
        t.eq([p for p, x in have.items() if DRAWN.search(x)], [], "nothing in it is set in that face: " + what)
        css = (at / "_parseh/studio.css").read_text(encoding="utf-8")
        font = at / "_parseh/fonts" / FACE
        t.eq((FACE in css, font.is_file() and font.read_bytes() == FONT), (True, True), "the studio's sheet names it, so the font is there: " + what)
        t.has(css, re.compile(r':is\(\.pz,\.modal-overlay\) \.hublink\s*\{[^}]*"TeX Gyre Chorus"'), "and reaches nothing outside a document: " + what)
    front = [(GUIDE / x).read_text(encoding="utf-8") for x in ("index.html", "assets/guide.css", "assets/guide.js")]
    t.eq(["ps-bar" in x or bool(DRAWN.search(x)) for x in front], [False] * 3, "nor has its front page either")


@test("somebody else's guide, made from Parseh's")
def _(t):
    builder(GUIDE)
    from engine.export import export
    mine, out = t.tmp / "website", t.tmp / "_site"
    export(str(mine))
    t.eq(builder(mine).main(["--pages", str(out), "-q"]), 0, "it compiles by itself, out of Parseh's folder")
    t.has(sys.modules["engine.site"].__file__, str(mine), "with the engine it took along")
    have, _on = pages(out)
    t.eq((len(have) > 100, [p for p, x in have.items() if "ps-bar" in x or 'class="ps-home"' in x]), (True, []), "Parseh's bar is not on it")
    t.eq((out / "lib").exists(), False, "nor are its icons with it")
