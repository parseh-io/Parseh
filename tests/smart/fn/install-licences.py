# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT PARSEH IS UNDER, AND WHAT IT CARRIES AND FETCHES UNDER OTHER LICENCES (lib/notices.py, /licences/): every file of its own
says its licence, every font travels with its own, and each thing a button fetches is credited in the words its maker asks."""
import html
import json
import re
import sys
from unittest import mock
from urllib.parse import urlparse

from fn import ROOT, test

FONTS = ROOT / "lib/fonts"
read = lambda rel: (ROOT / rel).read_text(encoding="utf-8", errors="replace")
plain = lambda x: re.sub(r"<[^>]+>", "", x)
# somebody else's work, and what is copied into a document its writer owns
THEIRS = ["lib/mathjax/tex-svg.js", "markdown/exlex/assets/hyph/hyph-it.tex", "markdown/exlex/template.tex", "markdown/app/templates/export_doc.html", "markdown/app/templates/export_deck.html"]


def sources():
    # (lib/langs.css is written by every start, from the languages; an empty file has nothing to be licensed)
    out = [p for p in ROOT.iterdir() if p.is_file()]
    for top in ("lib", "markdown/app", "markdown/exlex", "youtube/lib", "html-guide", "tests", "extensions", "tools", "docs"):
        out += (ROOT / top).rglob("*")
    skip = ("lib/mathjax/", "html-guide/site/", "tests/fixtures/", "markdown/app/static/fonts/")
    rel = (p.relative_to(ROOT).as_posix() for p in out if (p.suffix in (".py", ".js", ".mjs", ".css", ".sh", ".bat", ".lua", ".tex", ".html") or p.name == "Parseh.command") and p.is_file())
    return sorted({r for r in rel if not r.startswith(skip) and r not in THEIRS and "__pycache__" not in r and "node_modules" not in r and r != "lib/langs.css" and (ROOT / r).stat().st_size})


@test("every file of Parseh's own says its licence")
def _(t):
    heads = {r: read(r).splitlines()[:3] for r in sources()}
    t.ok(len(heads) > 200, "the files were read", len(heads))
    t.eq([r for r, h in heads.items() if not any("SPDX-License-Identifier: GPL-3.0-or-later" in x for x in h)], [], "in its first lines")
    t.eq([r for r, h in heads.items() if len(h) > 1 and h[1].startswith("#!")], [], "after the line that says what runs it")
    t.eq([r for r in THEIRS if "GPL-3.0-or-later" in read(r)], [], "and nobody else's work says it is Parseh's")


@test("the README and the licence")
def _(t):
    import author
    top = read("README.md")
    said = top[top.index("\n## License"):]
    for words in ("GPL-3.0-or-later", "Copyright © 2026 Bruno Ursino, the author of Parseh", "[GitHub](%s)" % author.GITHUB_URL, "[imbrunoursino.net](%s)" % author.SITE_URL):
        t.has(said, words, "the README: " + words[:30])
    t.has(read("markdown/README.md"), "GPL-3.0-or-later", "the studio's README too")
    t.has(read("LICENSE"), "GNU GENERAL PUBLIC LICENSE", "the licence is here")


@test("a list of sounds is credited as its card says now, with the day it was read and what its sources say")
def _(t):
    import notices
    import soundlist
    page = html.unescape(notices.page())
    for code in soundlist.languages_with():
        for x in soundlist.lists(code):
            cr = x["credit"]
            for k in ("said", "read", "note", "sources", "licence"):
                t.has(page, cr[k], "%s: the page gives its `%s`" % (x["name"], k))


@test("every font travels with its licence")
def _(t):
    import notices
    from fontTools.ttLib import TTFont
    here = sorted(p.name for p in FONTS.iterdir() if p.suffix in (".ttf", ".otf", ".woff2"))
    t.eq(sorted(f for fam in notices.FONTS + notices.GUST_FONTS for f in fam[3]), here, "each is credited, and none that is not here")
    readme, ofl, gust, page = read("lib/fonts/README.md"), read("lib/fonts/OFL.txt"), read("lib/fonts/GUST-FONT-LICENSE.txt"), html.unescape(notices.page())
    t.eq([f for f in here if "`%s`" % f not in readme], [], "the folder's README names each")
    t.eq([(fam, v) for fam, v, *_r in notices.FONTS + notices.GUST_FONTS if fam not in readme or v not in readme], [], "with its family and version")
    t.eq([n for _f, _v, n, *_r in notices.FONTS if n not in ofl], [], "the licence carries each one's copyright line")
    t.eq([fam for fam, v, n, *_r in notices.FONTS if "%s %s" % (fam, v) not in page or n not in page], [], "so does the page")
    t.eq([f for *_x, files, _h in notices.GUST_FONTS for f in files if f not in page], [], "and it names the TeX Gyre faces")
    wrong = []
    for family, version, notice, files, _home in notices.FONTS:
        for f in files:
            with TTFont(str(FONTS / f), lazy=True) as font:
                got = lambda i: str(font["name"].getName(i, 3, 1, 0x409) or font["name"].getName(i, 1, 0, 0) or "")
                if (got(1), got(0)) != (family, notice) or version not in got(5) or "SIL Open Font License" not in got(13):
                    wrong.append((f, got(1), got(0), got(5), got(13)))
    t.eq(wrong, [], "each font says the same of itself")
    t.eq([x for x in ("SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007", "PREAMBLE", "DEFINITIONS", "PERMISSION & CONDITIONS", "TERMINATION", "DISCLAIMER", "OTHER DEALINGS IN THE FONT SOFTWARE.") if x not in ofl], [], "the Open Font Licence is whole")
    t.eq([x for x in ("GUST Font License", "LaTeX Project Public License") if x not in gust], [], "so is the other")
    sys.path.insert(0, str(ROOT / "html-guide"))
    from engine import manifest
    t.eq([n for n in manifest.FONT_LICENCES if "lib/fonts/" + n not in manifest.RUNTIME_FILES or not (FONTS / n).is_file()], [], "the guide takes them along with the fonts")


@test("the face of Parseh's name")
def _(t):
    import notices
    import offline
    import server
    name, d = "texgyrechorus-mediumitalic.otf", t.door()
    t.has(plain(notices.page()), "no document is set in it, only the name Parseh, in the bar of every page of Parseh", "the page says where it is used")
    static = t.tmp / "static"
    static.mkdir()
    with mock.patch.object(server, "STATIC", static):
        server.ensure_web_fonts()
        t.eq((static / "fonts" / name).read_bytes(), (FONTS / name).read_bytes(), "the studio takes it from the one copy")
        with mock.patch.object(offline, "STUDIO_STATIC", str(static)), mock.patch.object(offline, "DIGESTS", str(t.tmp / "digests.json")):
            t.has([x["url"] for x in offline.studio_faces("/studio")], "/studio/static/fonts/" + name, "a device keeps the studio's")
    t.has(offline.SHARED, "/lib/fonts/" + name, "and the other pages'")
    t.eq(["url(fonts/%s)" % name in read(x) for x in ("markdown/app/static/app.css", "lib/parseh.css")], [True, True], "both sheets ask for it")
    t.eq(d.get("/youtube/lib/fonts/Vazirmatn.woff2").status, 404, "no second copy of a font is served from the player")


@test("the page")
def _(t):
    import author
    import notices
    page = notices.page()
    for words in ("GPL-3.0-or-later", '<p class="by">Copyright &copy; 2026 Bruno Ursino, the author of Parseh &mdash; %s</p>' % author.links(),
                  "either\nversion 3 of the License, or (at your option) any later version", "without any\nwarranty", 'href="/licences/LICENSE"'):
        t.has(page, words, "what the GPL asks for: " + words[:40])
    for words in ('<body class="index" data-mobile-page>', '<div class="parseh-bar" data-layout="browser">', '<div class="parseh-bar m-bar" data-layout="mobile">'):
        t.has(page, words, "on a computer and on a phone: " + words[:44])
    t.eq([w for w in ("<form", "<input", "<textarea", "data-parseh-stop", "data-del") if w in page], [], "nothing on it changes anything")
    t.has(read("lib/mathjax/README.md"), re.search(r"MathJax [\d.]+\d", page).group(0), "MathJax is the version that is here")
    for words in ("GUST Font License", "Apache License 2.0", "hyph-it.tex", "Claudio Beccari", "tests/fixtures/README.md"):
        t.has(page, words, "what Parseh carries: " + words)


@test("what a button fetches is credited as its maker asks")
def _(t):
    import decomposition
    import getarasaac
    import getcorpus
    import getdict
    import getmt
    import getstt
    import getsyn
    import notices
    text = html.unescape(notices.page())
    bare, licences = plain(text), []

    def credit(what, *words, licence=None):
        t.eq([w for w in words + ((licence,) if licence else ()) if w not in text and w not in bare], [], "credited: " + what)
        if licence:
            licences.append(licence)
    credit("the dictionaries", getdict.SOURCE, licence=getdict.LICENCE)
    credit("the sentences", getcorpus.SOURCE, licence=getcorpus.LICENCE)
    credit("the translation models", getmt.MODEL_SOURCE, licence=getmt.MODEL_LICENCE)
    credit("their program", "bergamot-translator " + getmt.ENGINE_VERSION, licence=getmt.ENGINE_LICENCE)
    credit("the synonyms", getsyn.SOURCE, getsyn.LICENCE)
    credit("the pictograms", getarasaac.CREDIT, "arasaac/LICENSE-ARASAAC.txt", "never for commercial use", "shared on the same licence", "api.arasaac.org", "static.arasaac.org", licence=getarasaac.LICENCE)
    credit("the speech program", getstt.SOURCE, getstt.RUNTIME_REST, "the codecs inside those libraries keep their own", "Intel MKL and oneDNN", "on an Intel Mac", getstt.ONNXRUNTIME_INTEL_MAC,
           "stt/runtime/", "stt/models/", licence=getstt.LICENCE)
    for what, licence in getstt.RUNTIME_LICENCES:
        credit("in the speech program, " + what, what, licence=licence)
    for m in getstt.MODELS:
        info, pin = getstt.MODEL_INFO[m], getstt.MODEL_PINS.get(m)
        credit("the speech model " + m, info["label"], info["source"], *([pin["repo"]] if pin else []), licence=info["licence"])
        licences.append(info.get("package_licence") or info["licence"])
        source, licence = notices.speech_credits()["speech:" + m]
        two = info.get("package_licence") not in (None, info["licence"])
        t.eq([info["source"] in source, notices.licence_link(info["licence"]) in licence, two == (notices.licence_link(info.get("package_licence") or "") + " (CTranslate2 package)" in licence)], [True] * 3,
             "its source's licence, and its package's where that is another: " + m)
    for pack in decomposition.PACKS.values():
        credit("the characters of " + pack["name"], pack["name"], pack["attribution"], licence=pack["licence"])
    credit("the practice packs", "Words: the practice packs", "Tatoeba’s contributors, named with each sentence’s number", "CC BY 2.0 FR (Tatoeba)", "CC BY-SA 4.0 (Wiktionary’s examples and topic labels)",
           getsyn.LICENCE + " (WordNet’s classes of words)", "CC BY-NC-SA 4.0 (the pictograms", "the book or video one of your own chunks is from")
    credit("the Parquet library", "The Parquet library (pyarrow)", "Apache License 2.0", "the recordings stored beside them are never downloaded")
    for name, licence in (("CoVoST 2", "CC0"), ("African Storybook", "CC BY 3.0"), ("StoryWeaver", "CC BY 4.0"), ("Global Voices", "CC BY 3.0"), ("Mizan", "CC BY 4.0"), ("Mozilla Common Voice", "CC0"),
                          ("UD_Persian-PerDT", "CC BY-SA 4.0"), ("UD_Persian-Seraji", "CC BY-SA 4.0"), ("UD_Catalan-AnCora", "CC BY 4.0")):
        t.has(bare, re.compile(re.escape(name) + r"[^\n]*? — " + re.escape(licence)), "a collection with its licence: " + name)
        licences.append(licence)
    credit("OPUS, as it asks", "Kashefi, O. (2018). MIZAN: a large persian-english parallel corpus. Computing Research Repository, arXiv:1801.02107", "Thanks to OPUS for providing this service",
           "Parallel Data, Tools and Interfaces in OPUS", 'href="http://www.opensubtitles.org/"', "P. Lison and J. Tiedemann, 2016, OpenSubtitles2016: Extracting Large Parallel Corpora from Movie and TV Subtitles")
    t.eq(sorted({x for x in licences if x not in notices.LICENCE_URLS}), [], "every licence named can be read")
    one = notices.licence_link
    t.eq([notices.licence_links(x) for x in ("CC-BY-4.0 or Apache-2.0, by model", "CC BY-SA 4.0", "a test fixture's own")],
         [one("CC-BY-4.0") + " or " + one("Apache-2.0") + ", by model", one("CC BY-SA 4.0"), "a test fixture&#x27;s own"], "where two are named, both are links")


@test("each dictionary is described by its own words")
def _(t):
    import notices
    import owndict
    works = {plain(re.search(r"<h3>(.*?)</h3>", s, re.S).group(1)): plain(s) for s in re.findall(r'<section class="work">.*?</section>', notices.page(), re.S)}
    seen = 0
    for code in owndict.languages_with():
        for x in owndict.fetched(code):
            title = html.escape("%s: %s" % (x.get("name") or x["key"], x.get("what") or "a dictionary"))
            text, seen = works.get(title, ""), seen + 1
            t.eq((bool(text), "kaikki.org every week" in text), (True, urlparse(x.get("url", "")).hostname == "kaikki.org"), "said to be made again every week only where it is: %s %s" % (code, title))
            if owndict.whole_only("%s.%s" % (code, x["key"])):
                t.eq(("Parseh never chooses" in text, "Parseh chooses" in text), (True, False), "and to be read whole, not chosen from: %s %s" % (code, title))
    t.ok(seen > 10, "there are such dictionaries", seen)
    t.eq([x for x, text in works.items() if "rebuilt by kaikki.org" in text and "https://kaikki.org/" not in text], [], "nothing else says so without that address")


@test("the guide credits the same")
def _(t):
    lic, helped, words = (" ".join(read("html-guide/markdown/" + x).split()) for x in ("reference/licences.md", "lookup-and-languages/reading-help.md", "words/practice-pack.md"))
    for w in ("**Words**", "(**CC BY 2.0 FR**)", "(**CC BY-SA 4.0**)", "(**CC BY-NC-SA 4.0**", "**CC0**", "Universal Dependencies", "J. Tiedemann, 2012, *Parallel Data, Tools and Interfaces in OPUS*",
              "Kashefi, O. (2018). *MIZAN: a large persian-english parallel corpus.* Computing Research Repository, arXiv:1801.02107", "thanks to OPUS for providing this service"):
        t.has(lic, w, "its page of licences: " + w[:40])
    for w in ("(http://www.opensubtitles.org/)", "P. Lison and J. Tiedemann, 2016"):
        t.has(helped, w, "where the frequency lists are told of: " + w)
    for w in ("CoVoST 2", "African Storybook", "StoryWeaver", "Global Voices", "Mizan", "Mozilla Common Voice", "Universal Dependencies"):
        t.eq((w in lic, "| **%s** |" % w in words), (True, True), "a collection, on both pages: " + w)


@test("the addresses of the licences")
def _(t):
    import author
    import notices
    d = t.door()
    r = d.get("/licences/LICENSE")
    t.eq((r.status, r.headers["content-type"], r.body), (200, "text/plain; charset=utf-8", (ROOT / "LICENSE").read_bytes()), "the GPL, to be read")
    for path in ("/lib/fonts/OFL.txt", "/lib/fonts/GUST-FONT-LICENSE.txt", "/lib/mathjax/LICENSE"):
        r = d.get(path)
        t.eq((r.status, r.headers["content-type"].split(";")[0], r.body), (200, "text/plain", (ROOT / path[1:]).read_bytes()), "read, not downloaded: " + path)
    where = lambda p: (lambda r: (r.status, urlparse(r.headers.get("location", "")).path))(d.get(p))
    t.eq([where(p) for p in ("/licences", "/licenses/", "/licences/index.html")], [(302, "/licences/")] * 3, "however it is spelt")
    t.eq([d.get(p).status for p in ("/licences/../serve.py", "/licences/README.md", "/licences/x")], [404] * 3, "and nothing else of Parseh is there")
    t.eq(where("/guide.pdf"), (302, "/guide/"), "the old PDF's address opens the guide")
    r = d.get("/licences/")
    t.eq((r.status, r.headers["content-type"]), (200, "text/html; charset=utf-8"), "the page")
    main = r.text[r.text.index('<main class="notices">'):r.text.index("</main>")]
    inside = sorted(set(re.findall(r'href="(/[^"]*)"', main)))
    t.ok("/licences/LICENSE" in inside and len(inside) > 5, "it links to pages of Parseh's", inside)
    t.eq([p for p in inside if d.get(p).status != 200], [], "and every one opens")
    away = re.findall(r'<a href="(https?://[^"]*)"([^>]*)>', main)
    own = [author.GITHUB_URL, author.SITE_URL]
    t.eq([u for u, a in away if 'target="_blank"' not in a or "noopener" not in a], [], "a link elsewhere opens apart")
    t.eq([u for u, a in away if "noreferrer" in a], own, "and the author's two are not told where this Parseh is")
    page = d.get("/").text
    cut = page.index('class="hub-mobile"')
    t.eq(['<a href="/licences/">licences</a>' in page[:cut], '<a href="/licences/">Licences</a>' in page[cut:]], [True, True], "the first page leads to it, on a phone too")


@test("the tests' own books say where their text is from")
def _(t):
    readme = read("tests/fixtures/README.md")
    books = sorted(p.name for p in (ROOT / "tests/fixtures/books").glob("*/*") if p.is_dir())
    t.eq([b for b in books if b.startswith("mini-")], sorted("mini-" + c for c in json.loads(read("lib/languages.json"))["_shipped"]), "one for every language")
    t.eq([b for b in books if "| `%s` |" % b not in readme] + [x for x in ("verbs/", "align/cases.json", "wordline.json", "Videos", "Anki decks", "Studio documents") if x not in readme], [], "each is told of")
