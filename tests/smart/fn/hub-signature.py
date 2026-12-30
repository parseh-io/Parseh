# SPDX-License-Identifier: GPL-3.0-or-later
"""THE AUTHOR'S SIGNATURE (lib/author.py): the name and the links the owner asked for, where they were asked for and nowhere else; above all, in nothing a person makes or keeps.
Which links stand at which foot: fn/install-project.py, install-version.py, install-licences.py; how they are drawn: page/hub-signature.mjs."""
import ast
import os
import re

import author
import project
from fn import ROOT, test
from scene import LOADED

HIS, SITE = "https://github.com/Addicted2BayesianEpistemology", "https://imbrunoursino.net/"
SAYS = re.compile(r"Bruno Ursino|imbrunoursino|github\.com/Addicted2BayesianEpistemology")
# where the owner asked for them, and what documents it
PLACES = ("lib/author.py", "README.md", "html-guide/index.html", "html-guide/markdown/getting-started/the-hub.md", "html-guide/markdown/getting-started/this-guide.md", "html-guide/markdown/reference/licences.md", "tests/")
# what draws Parseh's own pages, and the guide's: widening this is the owner's decision
IMPORTERS = {"serve.py", "lib/notices.py", "lib/settingspage.py", "lib/aboutpage.py", "html-guide/engine/studio.py", "html-guide/engine/site.py"}
NOT_OURS = {".git", ".claude", "__pycache__", "node_modules", "TODOs", "site", "reader", "dist", "books", "library", "videos", "exercises", "texmf", "words", "texts", "review", "llm-scoring", "aligner-models"}


def ours(*kinds):
    for at, dirs, files in os.walk(ROOT):
        here = os.path.relpath(at, ROOT)
        dirs[:] = sorted(d for d in dirs if d not in NOT_OURS and not os.path.islink(os.path.join(at, d)))
        for f in files:
            if f.endswith(kinds):
                yield os.path.normpath(os.path.join(here, f)).replace(os.sep, "/"), (ROOT / here / f).read_text(encoding="utf-8", errors="replace")


@test("the name and the links")
def _(t):
    t.eq([author.NAME, author.GITHUB_URL, author.SITE_URL, author.YEAR], ["Bruno Ursino", HIS, SITE, 2026], "the owner's own")
    a = lambda url, label, text: '<a href="%s" target="_blank" rel="noopener noreferrer" aria-label="%s" title="%s">%s</a>' % (url, label, label, text)      # noqa: E731
    his, site = a(HIS, "Bruno Ursino on GitHub", "GitHub"), a(SITE, "imbrunoursino.net, Bruno Ursino&#x27;s website", "imbrunoursino.net")
    ours_, web = a(project.GITHUB_URL, "Parseh on GitHub", "GitHub"), a("https://parseh.io/", "parseh.io, Parseh&#x27;s website", "parseh.io")
    where = (project.GITHUB_URL, project.NAME, project.WEBSITE_URL)
    t.eq(author.links(), his + author.SEP + site, "beside the name: the person's; each opens apart, tells the site nothing, and says whose it is")
    t.eq(author.foot_links(*where), author.SEP.join((ours_, web, site)), "at a foot: Parseh's, its site, the person's")
    t.eq(author.foot_row(*where), '<span aria-hidden="true">&middot;</span>'.join((ours_, web, site)), "in a row, the dots are drawn and not read")
    t.eq(author.link('https://x.test/?a=1&b="2"', "<b>", "it's"), '<a href="https://x.test/?a=1&amp;b=&quot;2&quot;" target="_blank" rel="noopener noreferrer" aria-label="it&#x27;s" title="it&#x27;s">&lt;b&gt;</a>', "whatever is in one is text")
    t.eq(author.notice("Parseh"), "Copyright &copy; 2026 Bruno Ursino, the author of Parseh &mdash; " + author.links(), "the licences' line")


@test("the pages that name the person")
def _(t):
    import aboutpage
    page = aboutpage.page("host")
    main = page[page.index('<main class="settings tools">'):page.index("</main>")]
    t.has(main, "<dt>Author</dt><dd><code>Bruno Ursino</code></dd>", "About says who the author is")
    t.eq([page.count(HIS), page.count(SITE)], [1, 1], "with the two links, once")
    head, licence = (ROOT / "README.md").read_text(encoding="utf-8").split("\n## License", 1)
    t.eq([bool(SAYS.search(head)), "Copyright © 2026 Bruno Ursino, the author of Parseh —" in licence], [False, True], "the README, where it speaks of the licence and not before")


@test("nothing a person makes carries it")
def _(t):
    import htmlgen
    import webexport
    t.shelf("readers")
    for code in ("ar", "ca", "de", "en", "es", "fa", "fr", "hi", "it", "ja", "tr", "zh"):
        t.eq(SAYS.findall(LOADED["reader-shelf"].text_of(t, code)), [], "a book: " + code)
    md = "---\ntitle: Plain\ntarget: it\n---\n\nUn testo.\n"
    t.eq([SAYS.findall(htmlgen.render_document(md, colophon=c)["html"]) for c in (False, True)], [[], []], "a document of the studio")
    page = webexport.document_html("plain-0a1b2c", {"title": "Plain"}, md, lambda p: None)[1].decode("utf-8")
    t.eq(["This page was exported from Parseh." in page, SAYS.findall(page)], [True, []], "a page exported: it says that Parseh made it, and no more")


@test("it is written where it was asked for")
def _(t):
    found = [rel for rel, text in ours(".py", ".js", ".mjs", ".css", ".html", ".md", ".sh", ".bat", ".yml", ".json", ".tex", ".sty", ".txt", ".toml") if SAYS.search(text)]
    t.ok("lib/author.py" in found and "README.md" in found, "(Parseh's files were read)", found)
    t.eq([rel for rel in found if not rel.startswith(PLACES)], [], "no other file has the name or the addresses")

    def imports(source):
        for n in ast.walk(ast.parse(source)):
            names = [a.name for a in n.names] if isinstance(n, (ast.Import, ast.ImportFrom)) else []
            if isinstance(n, ast.ImportFrom):
                names.append(n.module or "")
            if isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", "")) in ("import_module", "__import__") and n.args and isinstance(n.args[0], ast.Constant):
                names.append(str(n.args[0].value))
            if any(x.split(".")[-1] == "author" for x in names):
                return True
        return False
    ways = ("import author", "def f():\n    import author as a\n", "from author import links", "from .studio import GUIDE, author", "import importlib\nimportlib.import_module('author')", "__import__('author')")
    t.eq([[imports(s) for s in ways], [imports(s) for s in ("import authors", "from authorship import links", "author = 'the person'")]], [[True] * 6, [False] * 3], "(every way to take it is seen)")
    t.eq({rel for rel, text in ours(".py") if not rel.startswith("tests/") and rel != "lib/author.py" and imports(text)}, IMPORTERS, "and only Parseh's own pages and the guide take it")
