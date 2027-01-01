# SPDX-License-Identifier: GPL-3.0-or-later
"""THE GUIDE AS A SITE (html-guide/build.py, html-guide/engine/, lib/guidebuild.py): its order, addresses, search and foot over a small tree;
the guide Parseh carries; the folders a compile may take; what the server gives of it.  What a page becomes: fn/install-guide-pages.py.
Somebody else's copy is compiled last: from then on `engine` is the copy's."""
import ast
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import sys
from pathlib import Path

from fn import ROOT, test

GUIDE = ROOT / "html-guide"
sys.path.insert(0, str(GUIDE))
import engine.drawings, engine.export, engine.fingerprint, engine.manifest, engine.render, engine.shortcodes, engine.site, engine.studio      # noqa: E401,E402,F401 -- (read once: a fault is put into what is there)
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c63f8cfc0f01f0005000201a5f3c1a50000000049454e44ae426082")


def write(at, files):
    for rel, x in files.items():
        p = Path(at) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(x if isinstance(x, bytes) else x.encode())
    return Path(at)


files_of = lambda at: {p.relative_to(at).as_posix(): p.read_bytes() for p in sorted(Path(at).rglob("*")) if p.is_file()}
js = lambda site, name: json.loads((site / name).read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))


def script(at):
    spec = importlib.util.spec_from_file_location("guide_build", at / "build.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    return b


OURS = sys.modules["guide_build"] = script(GUIDE)


def build(*args, at=GUIDE):
    """`build.py args` -> (how it ended, what it printed)."""
    b = OURS if at == GUIDE else script(at)
    said = io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
        try:
            return b.main(list(map(str, args))), said.getvalue()
        except SystemExit as e:
            return e.code, said.getvalue()


def compiled(t, files, to="site"):
    from engine.site import Site
    return t.tmp / to, [str(p) for p in Site(GUIDE, src=write(t.tmp / "markdown", files)).build(t.tmp / to).problems]


def small(t):
    """A guide of two pages beside Parseh's own code, the test's to change."""
    at = t.tmp / "small"
    shutil.copytree(GUIDE, at / "html-guide", ignore=shutil.ignore_patterns("site", "vendor", "__pycache__", "markdown"))
    write(at / "html-guide/markdown", {"_index.md": "---\ntitle: Guide\n---\n", "showcase.md": "---\ntitle: Showcase\n---\nWords.\n"})
    (at / "markdown").mkdir()
    for d in ("markdown/exlex", "markdown/app", "lib"):
        os.symlink(ROOT / d, at / d)
    return at / "html-guide"


TREE = {"_index.md": "---\ntitle: My guide\n---\n", "b.md": "---\ntitle: Bee\n---\nNo weight.\n", "a.md": "---\ntitle: Ay\nweight: 5\n---\nWeight 5.\n",
        "z.md": "---\ntitle: Zed\nweight: 1\n---\nWeight 1. [Dead](doc:Nobody) [Live](doc:Bee) [Up](sec/deep/leaf.md) ![gone](nothere.png)\n", "draft.md": "---\ntitle: Draft\ndraft: true\n---\nHidden.\n",
        "sec/_index.md": "---\ntitle: The Section\nweight: 3\n---\nIntro.\n", "sec/deep/leaf.md": "---\ntitle: Leaf\naliases: [old/leaf.md]\n---\nBack [home](../../z.md), a picture ![p](../../img/p.png).\n", "img/p.png": PNG}


@test("a site: its order and its addresses")
def _(t):
    site, said = compiled(t, TREE)
    page = lambda rel: (site / rel).read_text(encoding="utf-8")
    nav = js(site, "nav.js")
    sec = nav["tree"][1]
    t.eq((nav["title"], [n["t"] for n in nav["tree"]]), ("My guide", ["Zed", "The Section", "Ay", "Bee"]), "by weight, then by title")
    t.eq((sec["u"], sec["c"][0]["t"], sec["c"][0]["c"][0]["u"]), ("site/sec/index.html", "Deep", "site/sec/deep/leaf.html"), "a folder holds its pages")
    t.eq((site / "draft.html").exists(), False, "one not finished is left out")
    leaf = page("sec/deep/leaf.html")
    for what, x in (("to another page", '<a href="../../z.html">home</a>'), ("to a picture", 'src="../../img/p.png"'), ("to the guide's look", '<link rel="stylesheet" href="../../../assets/guide.css">'), ("to the studio's", '<link rel="stylesheet" href="../../_parseh/studio.css">'),
                    ("to the front page", '<a class="g-link g-home" href="../../../index.html">Home</a>'), ("to itself", 'aria-current="page">Leaf</a>'), ("to where the guide begins", '<html lang="en" data-guide-root="../../../">')):
        t.has(leaf, x, "from a page two folders down: " + what)
    t.eq([h for h in re.findall(r'(?:href|src)="([^"]+)"', leaf) if not h.startswith(("http", "#", "mailto:")) and h != "/" and (h[0] == "/" or h[-1] == "/")], [], "each is a file's, from the page: it opens from a disk too")
    sec = page("sec/index.html")
    t.eq([x in sec for x in ('<a class="g-prev" href="../z.html"><span>Previous</span>Zed</a>', '<a class="g-next" href="deep/leaf.html"><span>Next</span>Leaf</a>', '<nav class="g-children"')], [True] * 3, "the page before, the page after, and what is in a section")
    z = page("z.html")
    t.eq(['<a class="doclink" href="b.html">Live</a>' in z, '<span class="doclink-dead" title="No page of this guide is called “Nobody”">Dead</span>' in z], [True] * 2, "a link by a page's title, and one to no page")
    t.eq([any(p.startswith(x) for p in said) for x in ("warning: markdown/z.md:5: no such file: nothere.png", "warning: markdown/z.md:5: doc: link to a page that is not there: 'Nobody'")], [True] * 2, "who compiles is told what is missing, with its line")
    t.eq((site / "img/p.png").read_bytes(), PNG, "a picture goes with the pages")
    t.has(page("old/leaf.html"), 'content="0; url=../sec/deep/leaf.html"', "an old address leads to the new one")
    again, _said = compiled(t, TREE, "again")
    t.eq([k for k, v in files_of(site).items() if files_of(again).get(k) != v], [], "compiled twice it is the same")


@test("a site: what goes with its pages")
def _(t):
    import author
    import project as P
    site, _said = compiled(t, {**TREE, "long.md": "---\ntitle: Long\n---\n" + "Filler words for the index. " * 1200 + "\n\nThe very last word is zymurgy.\n"})
    index = {e["t"]: e for e in js(site, "search-index.js")}
    t.eq((index["Leaf"]["u"], "Back home, a picture" in index["Leaf"]["x"]), ("site/sec/deep/leaf.html", True), "the search has each page's words")
    t.eq((len(index["Long"]["x"]) > 30000, index["Long"]["x"][-30:]), (True, "The very last word is zymurgy."), "to the last of a long one")
    info = json.loads((site / "build.json").read_text(encoding="utf-8"))
    t.eq((info["pages"], len(info["fingerprint"])), (6, 64), "it says how many it is, and what it was made from")
    run = site / "_parseh"
    t.eq([n for n in ("studio.css", "langs.css", "app.js", "mathjax.js", "mathjax/tex-svg.js", "fonts/Vazirmatn-Regular.ttf") if not (run / n).is_file()], [], "what its pages are drawn with")
    t.lacks((run / "app.js").read_text(encoding="utf-8"), "__FOLD__", "the studio's script as the server gives it")
    t.eq([n for n in ("OFL.txt", "GUST-FONT-LICENSE.txt", "README.md") if (run / "fonts" / n).read_bytes() != (ROOT / "lib/fonts" / n).read_bytes()], [], "the fonts with their licences")
    foot = {p: re.findall(r'<footer class="g-foot">(.*?)</footer>', x.decode(), re.S) for p, x in files_of(site).items() if p.endswith(".html") and b'http-equiv="refresh"' not in x}
    foot["the front page"] = re.findall(r'<footer class="g-foot">(.*?)</footer>', (GUIDE / "index.html").read_text(encoding="utf-8"), re.S)
    want = author.foot_links(P.GITHUB_URL, P.NAME, P.WEBSITE_URL)
    t.eq((len(foot), [p for p, x in foot.items() if len(x) != 1 or not x[0].endswith("<br>" + want)]), (7, []), "every page ends with the same three links, the front page too")
    t.eq((re.findall(r'href="(https?://[^"]*)"', want), re.findall(r'aria-label="([^"]*)"', want)[0], want.count('rel="noopener noreferrer"'), want.count('target="_blank"')), ([P.GITHUB_URL, P.WEBSITE_URL, author.SITE_URL], "Parseh on GitHub", 3, 3), "Parseh's code, its site and its author's, each in a tab of its own")


@test("a warning names its own line")
def _(t):
    _s, said = compiled(t, {"lines.md": "---\ntitle: Lines\n---\n| a | b |\n|---|---|\n| [x](doc:Nope1) | y |\n| z | [w](doc:Nope2) |\n| [x](doc:Nope1) | y |\n\n- [l](doc:Nope3)\n- [m](doc:Nope4)\n\nTerm [t](doc:Nope5)\n: [d](doc:Nope6)\n: [e](doc:Nope7)\n"})
    t.eq(sorted((int(re.search(r"lines\.md:(\d+):", p)[1]), re.search(r"'(\w+)'", p)[1]) for p in said), [(6, "Nope1"), (7, "Nope2"), (8, "Nope1"), (10, "Nope3"), (11, "Nope4"), (13, "Nope5"), (14, "Nope6"), (15, "Nope7")], "in a table, in a list, in a list of terms")


@test("the guide Parseh carries")
def _(t):
    import changelog
    from engine.site import Site
    from engine import drawings as D
    out = t.tmp / "site"
    site = Site(GUIDE)
    t.eq([str(p) for p in site.build(out).problems], [], "it compiles with nothing to say")
    t.eq([x for x in ("showcase.html", "images/flashcard.gif") if not (out / x).is_file()], [], "whole")
    front = (GUIDE / "index.html").read_text(encoding="utf-8")
    want = re.findall(r'<a href="([^"]+)"', re.search(r'<ul class="g-doors">(.*?)</ul>', front, re.S)[1])
    t.eq([n["u"] for n in js(out, "nav.js")["tree"]], want, "its sections stand as its front page lists them")
    fresh, tops = Site(GUIDE), []
    fresh.discover()
    for p in fresh.reading_order(fresh.tree()):
        top = p.rel.split("/")[0].removesuffix(".md")
        tops += [top] if top not in tops[-1:] else []
    t.eq(["site/" + (x + ".html" if x == "showcase" else x + "/index.html") for x in tops], want, "and are read in that order, from page to page")
    told = [(s.version, changelog.said(s.date)) for s in changelog.read()]
    heads, before = changelog.whats_new((GUIDE / "markdown/reference/whats-new.md").read_text(encoding="utf-8"))
    t.eq(([(h.version, changelog.said(h.date)) for h in heads], before), (told, told[-1][0]), "what is new names the versions the change log does, with their days")
    for rel in ("dialect-exercises/latex.html", "dialect/latex-drawings.html"):
        x = (out / rel).read_text(encoding="utf-8")
        t.eq(([y for y in ("latex-fail", "latex-inline-src", "shown here as it is written") if y in x], x.count('<figure class="latex') > 2, x.count('class="latex-inline"') > 2), ([], True, True), "its drawings are drawn: " + rel)
    chips = re.findall(r'<(?:button|span)[^>]*class="ex-(?:item|option)[^"]*"[^>]*>(.*?)</(?:button|span)>', (out / "dialect-exercises/latex.html").read_text(encoding="utf-8"), re.S)
    t.eq((len(chips) > 10, [c for c in chips if "$" in re.sub(r"<img[^>]*>", "", c)]), (True, []), "on an exercise's pieces too")
    folder = GUIDE / "markdown/drawings"
    here = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("*.json")}
    t.eq((set(here), {p.stem for p in folder.glob("*.svg")}), (set(site.drawings.wanted),) * 2, "each has its picture, and no picture is left over")
    t.eq([k for k, m in here.items() if not (m["w"] > 0 and m["h"] > 0 and m["theme"] in D.THE_STARTERS and ("d" in m) == m["inline"] and (folder / (k + ".svg")).read_text(encoding="utf-8").lstrip().startswith("<svg"))], [], "with its measures")
    before = files_of(folder)
    code, said = build("--draw", "--check")
    t.eq((code, bool(re.search(r"asks for (\d+) drawings: \1 there, 0 to draw, 0 nobody asks for", said)), files_of(folder) == before), (0, True, True), "asked what there is to draw, it says none and touches none")
    t.eq(build("--draw", "--strict")[0], 2, "drawing is asked for alone")
    source = {p.relative_to(GUIDE / "markdown").as_posix(): p.read_text(encoding="utf-8") for p in (GUIDE / "markdown").rglob("*.md")}
    t.eq([p for p, x in source.items() if re.search(r"!\[[^\]]*\]\(images/latex-", x) or [1 for f in re.finditer(r"(?ms)^```(\w[\w-]*)[^\n]*\n(.*?)^```", x) if f[1] in ("markdown", "text", "md") and re.search(r"^::::latex\b|\]\{latex", f[2], re.M)]], [],
         "an example of a drawing is shown with what it becomes")
    t.eq(["(latex.md)" in source["dialect-exercises/_index.md"], "dialect-exercises/latex.md" in source["dialect/latex-drawings.md"]], [True] * 2, "the pages about drawings lead to each other")


@test("no page of the guide waits for something to be written in: an @PLACE@ is no text")
def _(t):
    place = re.compile(r"@[A-Z][A-Z0-9_]*@")
    t.eq(place.findall("about @ROOM@ GB, by @B2_C@; somebody@example.org@, @media, a@B"), ["@ROOM@", "@B2_C@"], "what such a place is")
    pages = sorted((GUIDE / "markdown").rglob("*.md"))
    t.ok(len(pages) > 100, "the guide's pages are read", len(pages))
    left = ["%s, line %d: %s" % (p.relative_to(GUIDE).as_posix(), n, ", ".join(place.findall(line)))
            for p in pages for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if place.search(line)]
    t.eq(left, [], "none has a place left empty")


@test("the guide's look and theme are Parseh's")
def _(t):
    def values(css):
        out = {}
        for sel, body in re.findall(r"(:root(?:\[data-theme=\w+\])?(?::not\([^)]*\))*)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
            out.setdefault(sel, {}).update({k: v.strip().lower() for k, v in re.findall(r"(--[\w-]+):\s*([^;]+);", body) if not k.startswith("--g-")})
        return {k: v for k, v in out.items() if v}
    ours, theirs = (values(p.read_text(encoding="utf-8")) for p in (GUIDE / "assets/guide.css", ROOT / "lib/parseh.css"))
    for sel in (":root", ":root[data-theme=dark]", ":root[data-theme=sepia]", ":root:not([data-theme=light]):not([data-theme=sepia])"):
        t.eq((bool(ours.get(sel)), ours.get(sel)), (True, theirs.get(sel)), "its colours: " + sel)
    ours, theirs = ((GUIDE / "assets/guide.js").read_text(encoding="utf-8"), (ROOT / "lib/parseh.js").read_text(encoding="utf-8"))
    for what, x in (("where it is kept", r"var KEY = '(\w+)'"), ("the themes in turn", r"var ORDER = (\[[^\]]+\])"), ("their signs", r"var GLYPH = (\{[^}]+\})")):
        t.eq(re.search(x, ours)[1], re.search(x, theirs)[1], "the theme: " + what)


@test("the guide outside Parseh")
def _(t):
    import segcolour
    from engine.manifest import MODULE_FILES
    old = []
    for p in [ROOT / x for x in MODULE_FILES if x.endswith(".py")] + [GUIDE / "build.py", *(GUIDE / "engine").glob("*.py")]:
        try:
            ast.parse(p.read_text(encoding="utf-8"), feature_version=(3, 8))
        except SyntaxError as e:
            old.append((p.name, str(e)))
    t.eq((old, [a for c in (segcolour.Piece, segcolour.SegmentedColourRun) for a in c.__annotations__.values() if not isinstance(a, str)]), ([], []), "a Python of 2019 compiles it, as it promises")
    wf = (ROOT / ".github/workflows/guide-pages.yml").read_text(encoding="utf-8")
    t.eq([x for x in ("python3 html-guide/build.py --pages _site", "lib/icons/**", "lib/project.py", "contents: read", "branches: [main]") if x not in wf], [], "GitHub compiles it when what it is made of changes")
    t.eq([x for x in ("actions/upload-pages-artifact", "actions/deploy-pages", "pages: write", "id-token: write", "workflow_dispatch", "environment:", "concurrency") if x in wf], [], "and publishes nothing: another repository does")
    front = (ROOT / "index.html").read_text(encoding="utf-8")
    t.eq(((ROOT / ".nojekyll").is_file(), 'content="0; url=html-guide/index.html"' in front, 'href="html-guide/index.html"' in front), (True,) * 3, "the repository's own front page leads to it")


@test("a compile takes no folder but its own")
def _(t):
    g = small(t)
    for what, flag, files in (("a person's documents", "--out", {"thesis.txt": "four years", "notes/a.md": "# mine\n"}), ("a website", "--pages", {".git/HEAD": "ref: refs/heads/main\n", ".nojekyll": "", "about.html": "<p>about</p>\n"}),
                              ("a program that has a build.py", "--export", {"build.py": "print('mine')\n", "engine/core.py": "x = 1\n", "markdown/notes.md": "# mine\n", "README.md": "mine\n"})):
        at = write(t.tmp / "p" / flag[2:], files)
        code, said = build(flag, at, "-q", at=GUIDE if flag == "--export" else g)
        t.eq((code, "nothing was touched" in said, files_of(at)), (2, True, {k: v.encode() for k, v in files.items()}), "refused, and left as it was: " + what)
    t.eq(sorted(os.listdir(t.tmp / "p")), ["export", "out", "pages"], "nothing is left beside them")
    out = t.tmp / "o/out"
    out.mkdir(parents=True)
    t.eq([(build("--out", out, "-q", at=g), (out / "showcase.html").is_file()) for _n in "ab"], [((0, ""), True)] * 2, "an empty one, then the one it made")
    t.eq(os.listdir(t.tmp / "o"), ["out"], "nothing beside it")
    pages, was = t.tmp / "_site", os.umask(0o022)
    try:
        t.eq([build("--pages", pages, "-q", at=g) for _n in "ab"], [(0, "")] * 2, "a site to publish, twice in its folder")
    finally:
        os.umask(was)
    t.eq([x for x in (".parseh-guide-pages", ".nojekyll", "index.html", "assets/guide.js", "site/nav.js", "site/_parseh/studio.css", "site/showcase.html") if not (pages / x).is_file()], [], "all of it is there")
    t.eq([p.name for p in [pages, *pages.rglob("*")] if (p.stat().st_mode & (5 if p.is_dir() else 4)) != (5 if p.is_dir() else 4)], [], "and anybody's server can read it")


@test("what the server gives of the guide")
def _(t):
    import guidebuild
    g = write(t.tmp, {"index.html": "front", "assets/guide.css": "x", "site/index.html": "sec", "site/a/b.html": "b", "engine/site.py": "secret", "markdown/p.md": "src", "site/.hidden": "no", "build.py": "no"})
    gives = lambda rel: (lambda p: Path(p).read_text() if p else None)(guidebuild.file_for(rel, guide=str(g)))
    t.eq([gives(x) for x in ("", "index.html", "assets/guide.css", "site/a/b.html", "site/")], ["front", "front", "x", "b", "sec"], "its front page, its look, its pages")
    for bad in ("engine/site.py", "markdown/p.md", "build.py", "site/.hidden", "site/../engine/site.py", "assets/../build.py", "../serve.py", "site/nope.html"):
        t.eq(gives(bad), None, "and nothing else: " + bad)


@test("whether the guide is up to date, and its compiling")
def _(t):
    import guidebuild
    g = small(t)
    now = lambda *ks: tuple(guidebuild.status(str(g)).get(k) for k in ks)
    t.eq(now("parseh", "built", "stale"), (True, False, None), "never compiled")
    from engine.site import Site
    Site(g).build(g / "site")
    t.eq(now("built", "stale", "errors"), (True, False, 0), "compiled")
    with open(g / "markdown/showcase.md", "a", encoding="utf-8") as f:
        f.write("\nOne more line.\n")
    t.eq(now("stale"), (True,), "a page was changed since")
    asked = []
    _job, started = guidebuild.start(str(g), runner=lambda cmd, say: (asked.append(cmd), say("ok"), 0)[2])
    t.clock.rest()
    t.eq((started, now("state", "ok", "log")), (True, ("done", True, ["ok"])), "compiled from its front page, with what it said")
    t.eq((asked[0][-1], guidebuild.command(str(g))[-1]), (str(g / "build.py"),) * 2, "by its own program")


@test("somebody's copy of the guide compiles to the same pages")
def _(t):
    from engine.export import WORKFLOW
    from engine.site import Site
    here, dest = t.tmp / "here", t.tmp / "website"
    Site(GUIDE).build(here)
    t.eq(build("--export", dest)[0], 0, "the copy is made")
    t.eq([x for x in ("markdown/app/htmlgen.py", "lib/languages.json", "lib/author.py", "lib/project.py", "markdown/exlex/segcolour.py", "markdown/app/static/app.js") if not (dest / "engine/vendor" / x).is_file()], [], "with all of Parseh it needs")
    t.eq(("site/" in (dest / ".gitignore").read_text(encoding="utf-8"), (dest / ".github/workflows/pages.yml").read_text(encoding="utf-8") == WORKFLOW, "chmod -c -R +rX _site" in WORKFLOW), (True,) * 3, "and what publishes it")
    gone = [k for k, m in list(sys.modules.items()) if k.split(".")[0] == "engine" or str(getattr(m, "__file__", "") or "").startswith((str(ROOT / "markdown"), str(ROOT / "lib")))]
    for k in gone:
        del sys.modules[k]
    was, sys.path[:] = sys.path[:], [p for p in sys.path if not str(p).startswith(str(ROOT))]
    try:
        code, said = build(at=dest)
    finally:
        sys.path[:] = was
    t.eq((code, "the snapshot in engine/vendor/" in said), (0, True), "it compiles with nothing of Parseh beside it")
    a, b = files_of(here), files_of(dest / "site")
    t.eq((sorted(set(a) ^ set(b)), [k for k in a if a[k] != b.get(k)]), ([], []), "to the same files, every one")
