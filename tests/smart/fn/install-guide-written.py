# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WRITTEN ENTRIES' FIGURES ON THE GUIDE (html-guide/engine/written.py, tools/written/guide.py): none is typed, the copy an install reads
is what the state files say today, and an install, which has no tools/, compiles the same page."""
import importlib.util
import json
import re
import sys

from fn import ROOT, test

GUIDE = ROOT / "html-guide"
PAGE = GUIDE / "markdown/lookup-and-languages/written-entries.md"
sys.path.insert(0, str(GUIDE))
from engine import site, written      # noqa: E402
spec = importlib.util.spec_from_file_location("written_guide", written.TOOL)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)           # (here, not as the program a compile runs: a test starts none)


@test("the kept figures are today's, and hold every language with entries")
def _(t):
    now = json.loads(tool.said())
    t.eq(json.loads(written.KEPT.read_text(encoding="utf-8")), now, "html-guide/written.json (python3 html-guide/build.py brings it up to date)")
    t.eq(sorted(x["code"] for x in now["languages"]), sorted(p.name.split("-")[0] for p in (ROOT / "data/written").glob("*-en.written.tsv")), "languages")
    for x in now["languages"]:
        rows = (ROOT / "data/written" / (x["code"] + "-en.written.tsv")).read_text(encoding="utf-8").splitlines()
        t.eq(x["entries"], len(rows) - 1, x["code"])


@test("an install without the tools compiles the same page")
def _(t):
    src = t.tmp / "markdown"
    src.mkdir()
    text = re.sub(r"\]\((?!#)[^)]*\)", "]", PAGE.read_text(encoding="utf-8"))       # (the pages it links to are not here)
    (src / "_index.md").write_text("---\ntitle: G\n---\n", encoding="utf-8")
    (src / "w.md").write_text(text, encoding="utf-8")
    measure, made = written.measure, []
    for name, says in (("here", tool.said), ("there", lambda: None)):
        written.measure = says
        written._read.clear()
        try:
            said = [str(p) for p in site.Site(GUIDE, src=src).build(t.tmp / name).problems if "written" in str(p)]
        finally:
            written.measure = measure
            written._read.clear()
        t.eq(said, [], name)
        made.append(re.search(r"<article.*</article>", (t.tmp / name / "w.html").read_text(encoding="utf-8"), re.S)[0])
    t.eq(made[0] == made[1], True, "the same article")
    t.has(made[1], "g-curves-all", "the curves")


@test("no figure of them is typed on the page")
def _(t):
    words = re.sub(r"\{\{<.*?>\}\}|\]\([^)]*\)|\{#.*?\}", "", PAGE.read_text(encoding="utf-8").split("---", 2)[2])
    t.eq(set(re.findall(r"\d[\d,.]*\d", words)), {"1,000", "100"}, "numbers of two figures and more, but for 'in 100' and 'in 1,000'")
