# SPDX-License-Identifier: GPL-3.0-or-later
"""WHERE PARSEH LIVES (lib/project.py): one module says it, and everything that sends a person or a request there agrees.  A
move is a decision, so the addresses are written down here once more, letter by letter."""
import ast
import os
import re
import sys
from unittest import mock

import project
from fn import ROOT, test

HOME = "https://github.com/parseh-io/Parseh"
TEXT = {".py", ".js", ".mjs", ".css", ".html", ".md", ".sh", ".bat", ".ps1", ".yml", ".yaml", ".toml", ".txt", ".json", ".tex", ".sty", ".svg", ".in", ""}
NOT_OURS = {".git", ".claude", "__pycache__", "node_modules", "TODOs", "videos", "library", "reader", "site", "aligner-models"}
HELD = {"books", "clips", "config", "corpus", "dict", "mt", "stt", "components", "arasaac", "analysis", "sentmodel", "lexicon", "glossmodel", "review", "texts", "words", "texmf", "exercises", "llm-scoring", "dist"}
OLD = re.compile(r"Addicted2BayesianEpistemology/Parseh|addicted2bayesianepistemology\.github\.io", re.I)
# the files that describe the old address, or the organisation's own at GitHub, which only sends on to the domain
DESCRIBE_OLD = {"tests/test_project.py", "tests/smart/fn/install-project.py", "docs/releasing.md"}
DESCRIBE_IO = DESCRIBE_OLD | {"lib/release.py", "tests/test_release_links.py", "lib/project.py", "html-guide/README.md", "html-guide/markdown/writing-this-guide/compiling.md",
                              ".github/workflows/guide-pages.yml", "html-guide/engine/bar.py", "tests/test_guide_published.py"}


def texts():
    """Every text of Parseh's own: (its place, its words)."""
    for at, dirs, files in os.walk(ROOT):
        here = os.path.relpath(at, ROOT)
        dirs[:] = sorted(d for d in dirs if d not in NOT_OURS and not (here == "." and d in HELD) and not os.path.islink(os.path.join(at, d)))
        for f in sorted(files):
            if os.path.splitext(f)[1].lower() in TEXT and not os.path.islink(os.path.join(at, f)):
                try:
                    yield os.path.normpath(os.path.join(here, f)), (ROOT / here / f).read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    pass


def outside(src):
    """What a module asks for at its top that is not Python's own."""
    names = [n for node in ast.parse(src).body if isinstance(node, (ast.Import, ast.ImportFrom)) for n in ([a.name for a in node.names] if isinstance(node, ast.Import) else [node.module])]
    return [n for n in names if n.split(".")[0] not in sys.stdlib_module_names]


@test("the addresses")
def _(t):
    for name, said in (("REPO", "parseh-io/Parseh"), ("GITHUB_URL", HOME), ("RELEASES_URL", HOME + "/releases"), ("LATEST_URL", HOME + "/releases/latest"),
                       ("FEED", "https://api.github.com/repos/parseh-io/Parseh/releases/latest"), ("WEBSITE_URL", "https://parseh.io/"), ("GUIDE_URL", "https://parseh.io/guide"), ("SITE", "https://parseh.io/guide/"),
                       ("ICONS_URL", "https://parseh.io/guide/lib/icons/"), ("GUIDE_REPO", "parseh-io/guide"), ("SITE_REPO", "parseh-io/parseh-io.github.io")):
        t.eq(getattr(project, name), said, name)
    t.eq(project.agent("a0.4.4"), "Parseh/a0.4.4 (+%s)" % HOME, "how Parseh introduces itself to a server")
    src = (ROOT / "lib/project.py").read_text(encoding="utf-8")
    t.eq((outside(src), re.findall(r"\ba\d+\.\d+\.\d+\b", src)), ([], []), "the module needs nothing else, and names no version")


@test("no text of Parseh's sends anywhere else")
def _(t):
    all_ = dict(texts())
    t.ok(len(all_) > 500 and "README.md" in all_ and "lib/project.py" in all_, "the texts were read", len(all_))
    t.eq([rel for rel, x in all_.items() if rel not in DESCRIBE_OLD and OLD.search(x)], [], "the old address is named by nothing")
    t.eq([rel for rel, x in all_.items() if rel not in DESCRIBE_IO and "parseh-io.github.io" in x.lower()], [], "nor the one that only sends on to the domain")
    repo = re.compile(r"https?://(?:www\.)?(?:api\.)?github\.com/(?:repos/)?parseh-io/([A-Za-z0-9_.-]+)", re.I)
    domain = re.compile(r"(https?://(?:www\.)?parseh\.io)(?![A-Za-z0-9.-])", re.I)
    right = ("https://github.com/parseh-io/Parseh", "https://api.github.com/repos/parseh-io/Parseh")
    wrong = []
    for rel, x in all_.items():
        if rel not in DESCRIBE_OLD:
            wrong += [(rel, m.group(0)) for m in repo.finditer(x) if m.group(1).lower() == "parseh" and m.group(0) not in right]
            wrong += [(rel, m.group(0)) for m in domain.finditer(x) if m.group(1) != "https://parseh.io"]
    t.eq(wrong, [], "and every address is spelt as the module spells it")


@test("who asks the module")
def _(t):
    import updater
    with mock.patch.dict(os.environ):
        os.environ.pop("PARSEH_UPDATE_FEED", None)
        t.eq(updater.feed_url(), project.FEED, "the updater, for what is new")
        os.environ["PARSEH_UPDATE_FEED"] = "http://127.0.0.1:1/feed"
        t.eq(updater.feed_url(), "http://127.0.0.1:1/feed", "or where it is told to look")
    (t.tmp / "copy/.git").mkdir(parents=True)
    t.has(updater.installed(str(t.tmp / "copy"))["refused"], project.RELEASES_URL, "a copy made with git is sent to the releases")
    src = (ROOT / "lib/updater.py").read_text(encoding="utf-8")
    t.eq((outside(src), "github.com/" in src.replace("https://api.github.com", "")), ([], False), "the updater runs alone beside a Parseh half replaced: it needs nothing at its top, and holds no address")
    import getarasaac
    import getcorpus
    import getmt
    import getstt
    import getsyn
    import version
    t.eq({m.__name__: m.UA for m in (getarasaac, getcorpus, getmt, getstt, getsyn)}, {n: project.agent(version.VERSION) for n in ("getarasaac", "getcorpus", "getmt", "getstt", "getsyn")}, "every download")
    import mobile
    t.eq(mobile.PUBLIC_ICONS, project.ICONS_URL, "the phone's icons")


@test("the links at the foot of a page")
def _(t):
    import author
    import settingspage
    import webexport
    away = lambda html: re.findall(r'href="(https?://[^"]*)"', html)
    t.eq(away(webexport._footer()), [project.GITHUB_URL, project.GUIDE_URL], "a page made for a website: Parseh and its guide")
    page, three = settingspage.hub(), [project.GITHUB_URL, project.WEBSITE_URL, author.SITE_URL]
    foot = re.search(r'<p class="foot">(.*?)</p>', page[page.index('<main class="settings">'):], re.S).group(1)
    t.eq(away(foot), three, "Settings: Parseh's repository, its site, the author's")
    t.has(foot, 'aria-label="%s on GitHub"' % project.NAME, "said in words too")
    t.lacks(page, author.GITHUB_URL, "never the author's own repositories")
    t.eq(away(re.search(r'<footer class="g-foot">(.*?)</footer>', (ROOT / "html-guide/index.html").read_text(encoding="utf-8"), re.S).group(1)), three, "the guide's front page: the same three")
    t.eq(away(author.links()), [author.GITHUB_URL, author.SITE_URL], "where the author is named, the author's own")


@test("the site has what the addresses say")
def _(t):
    sys.path.insert(0, str(ROOT / "html-guide"))
    import build
    import mobile
    site = t.tmp / "guide"
    build.assemble_pages(site)

    def there(url):
        p = site / re.split(r"[#?]", url[len(project.SITE):], maxsplit=1)[0]
        return p.is_file() or (p / "index.html").is_file()
    pat = re.compile(re.escape(project.GUIDE_URL) + r"/[^\s\"'<>)\]`]*")
    links = {(rel, u) for rel, x in texts() if rel == "README.md" or rel.startswith(("docs/", "html-guide/markdown/")) for u in pat.findall(x) if u.rstrip("/.") != project.GUIDE_URL}
    t.ok(links, "the documents link to the guide", links)
    t.eq(sorted(x for x in links if not there(x[1])), [], "every such link is a page of it")
    icons = [i for i in mobile.manifest("Mozilla/5.0 (Linux; Android 14) Chrome/126.0.0.0 Mobile")["icons"] if i["src"].startswith(project.ICONS_URL)]
    t.eq(len(icons), 3, "a phone is given three icons from it")
    for i in icons:
        p = site / "lib/icons" / i["src"][len(project.ICONS_URL):]
        data = p.read_bytes() if p.is_file() else b""
        t.eq((data[:8], "%dx%d" % (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"))), (b"\x89PNG\r\n\x1a\n", i["sizes"]), "a picture of the size it is said to be: " + i["sizes"])
