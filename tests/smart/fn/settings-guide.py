# SPDX-License-Identifier: GPL-3.0-or-later
"""The guide's own door (serve._guide, lib/guidebuild.py), and its compile: what is given, what is not, and that the sources that
stand compile with nothing to say.  What its pages do: page/settings-guide.mjs."""
import json
import shutil

from fn import test
from scene import LOADED

A = LOADED["app"]


def door(t):
    import guidebuild
    t.shelf("guide")
    d = A.door(t)
    guidebuild.GUIDE = str(t.tmp / "html-guide")
    return d


@test("the guide's sources compile clean")
def _(t):
    t.shelf("guide")
    c = json.loads((t.tmp / "compile.json").read_text(encoding="utf-8"))
    t.eq([c["code"], "0 warnings, 0 errors" in c["said"][0]], [[0, 0], True], "every page of it, with no warning and no error: %s" % c["said"][0][-200:])
    pages = t.tmp / "pages"
    t.eq([(pages / p).is_file() for p in ("index.html", ".nojekyll", "site/nav.js", "lib/icons/parseh-192.png", "lib/icons/make.mjs")], [True, True, True, True, False],
         "laid out for the website: its pages, the app's icons, and not the script that draws them")
    t.eq((t.tmp / "html-guide" / "site" / "index.html").exists() or (t.tmp / "html-guide" / "site" / "nav.js").exists(), True, "and Parseh's own are beside it")
    import re
    asks = [(p.relative_to(pages).as_posix(), x) for p in pages.rglob("*.html") for x in re.findall(r'\s(?:href|src)="(/[^"]+)"', p.read_text(encoding="utf-8")) if not x.startswith("/guide/assets/favicon.svg?")]
    t.eq([len(list(pages.rglob("*.html"))) > 60, asks[:5]], [True, []], "but for the way back to Parseh (\"/\", hidden there) no page asks for an address from the root, so the site stands under any folder's name")


@test("every language has a word to point at")
def _(t):
    t.shelf("guide")
    text = "".join(p.read_text(encoding="utf-8") for p in (t.tmp / "html-guide" / "site").rglob("*.html"))
    import re
    there = {m.group(1) for w in re.findall(r'<span class="fac[^"]*"[^>]*\sdata-(?:translit|kana)=[^>]*>(<span class="fa[^>]*>)', text) for m in [re.search(r'\slang="([a-z-]+)"', w)] if m}
    t.eq(sorted({k for k, v in json.loads((LOADED["settings_guide"].ROOT / "lib" / "languages.json").read_text(encoding="utf-8")).items() if isinstance(v, dict) and v.get("folder")} - there), [], "each of the languages Parseh teaches is shown with its transliteration")


@test("no star of the sources is left round a word on a page")
def _(t):
    # the dialect puts no word of the target language in italics (dialect/paragraphs-and-emphasis.html says so, and shows it)
    t.shelf("guide")
    out = []
    for p in (t.tmp / "html-guide" / "site").rglob("*.html"):
        if p.name in ("paragraphs-and-emphasis.html", "whats-new.html"):
            continue
        h = re.sub(r"<(pre|code|script|style|textarea)\b.*?</\1>", "", p.read_text(encoding="utf-8"), flags=re.S)
        out += [(p.name, x) for x in re.findall(r"\*[^*\n]{0,110}[\u0600-\u06ff][^*\n]{0,110}\*", re.sub(r"<[^>]+>", "", h))]
    t.eq(out, [], "written bare, or in quotation marks")


@test("what the guide's address gives")
def _(t):
    d = door(t)
    for path, want in (("/guide", 302), ("/guide/", 200), ("/guide/site/showcase.html", 200), ("/guide/assets/guide.css", 200), ("/guide/site/writing-this-guide/", 200),
                       ("/guide/engine/site.py", 404), ("/guide/markdown/showcase.md", 404), ("/guide/build.py", 404), ("/guide/%2e%2e/serve.py", 404), ("/guide/site/.hidden", 404)):
        t.eq(d.get(path).status, want, "GET %s" % path)
    r = d.get("/guide.pdf")
    t.eq([r.status, r.headers["location"]], [302, "/guide/"], "the old PDF's address leads there")
    t.eq([d.post("/guide/site/showcase.html").status, d.get("/guide/__compile").status, d.post("/guide/__status").status], [405, 405, 405], "a page takes nothing, and nothing is compiled by looking")
    t.eq(d.get("/guide/site/images/flashcard.gif").headers["content-type"], "image/gif", "a moving picture is sent as one")
    shutil.rmtree(t.tmp / "html-guide" / "site")
    r = d.get("/guide/site/showcase.html")
    t.eq([r.status, r.headers["location"], d.get("/guide/site/nav.js").status, d.get("/guide/__status").json["built"]], [302, "/guide/", 404, False], "never compiled, a page leads to the front page, which says so")
