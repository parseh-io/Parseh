# SPDX-License-Identifier: GPL-3.0-or-later
"""The guide (html-guide/): compiled from its sources once a run, served by Parseh, not compiled yet, and laid out as the website
publishes it."""
import json
import mimetypes
import re
import shutil
from pathlib import Path

from scene import LOADED, scene, shelf

ROOT = Path(__file__).resolve().parents[3]
MARKED = re.compile(r'<span class="fac[^"]*"[^>]*\sdata-(?:translit|kana)=[^>]*><span class="fa[^"]*"[^>]*\sdata-fa=')


def compiled(guide, *words):
    """build.py run in this process, as a device does -> (its exit status, what it said)."""
    import inproc
    r = inproc.run_main(str(guide / "build.py"), list(words), cwd=str(guide.parent))
    return r.returncode, r.stdout + r.stderr


@shelf("guide")
def guide(tree):
    """html-guide/ with nothing of an earlier compile, compiled; and pages/, the same as the website has it."""
    tree = Path(tree)
    (tree / "markdown").mkdir(parents=True, exist_ok=True)
    for d in ("markdown/exlex", "markdown/app", "lib"):
        (tree / d).symlink_to(ROOT / d)
    shutil.copytree(ROOT / "html-guide", tree / "html-guide", ignore=lambda d, names: [n for n in names if (Path(d).name, n) in (("html-guide", "site"), ("engine", "vendor"))])
    code, said = compiled(tree / "html-guide")
    code2, said2 = compiled(tree / "html-guide", "--pages", str(tree / "pages"))
    # (a player of YouTube's asks YouTube for it: here its address is one of this door's, with the same words in it)
    for top in ("html-guide", "pages"):
        for p in (tree / top / "site").rglob("*.html"):
            text = p.read_text(encoding="utf-8")
            if "<iframe " in text:
                p.write_text(re.sub(r'(<iframe [^>]*src=")https://', r"\1/guide/assets/favicon.svg?", text), encoding="utf-8")
    (tree / "compile.json").write_text(json.dumps({"code": [code, code2], "said": [said, said2]}), encoding="utf-8")


def at(s):
    """Parseh, with that guide as its own."""
    import guidebuild
    s.door()
    LOADED["app"].bare()
    guidebuild.GUIDE = str(s.tree / "html-guide")
    with guidebuild.LOCK:
        guidebuild.JOB.clear()
    site, md = s.tree / "html-guide" / "site", s.tree / "html-guide" / "markdown"
    s.note("python", re.search(r"```python[^\n]*\n(.*?)\n```", (md / "showcase.md").read_text(encoding="utf-8"), re.S).group(1))
    s.note("make", re.search(r"```make\n(.*?)\n```", (md / "writing-this-guide" / "code-blocks.md").read_text(encoding="utf-8"), re.S).group(1))
    s.note("marked", sorted(p.relative_to(site).as_posix() for p in site.rglob("*.html") if MARKED.search(p.read_text(encoding="utf-8"))) if site.exists() else [])
    langs = json.loads((ROOT / "lib" / "languages.json").read_text(encoding="utf-8"))
    s.note("langs", {k: {"tr": v["translit_label"], "kana": v.get("reading_label") if v.get("reading") else None} for k, v in langs.items() if isinstance(v, dict) and v.get("translit_label")})
    return s


@scene("guide/served", shelf="guide")
def served(s):
    at(s).opens("/guide/")


@scene("guide/not compiled yet", shelf="guide")
def not_yet(s):
    """The button's compile runs in this process, and takes four seconds before it begins."""
    import time
    import guidebuild
    import inproc
    shutil.rmtree(s.tree / "html-guide" / "site")
    at(s)
    whole = inproc.run_main

    def slow(*a, **k):
        time.sleep(4)
        return whole(*a, **k)
    inproc.run_main, guidebuild._app_mode = slow, lambda: True
    s.opens("/guide/")


@not_yet.later("a page is changed")
def changed(s):
    with open(s.tree / "html-guide" / "markdown" / "writing-this-guide" / "code-blocks.md", "a", encoding="utf-8") as fh:
        fh.write("\nA line added after the compile.\n")


@not_yet.later("a page is broken")
def broken(s):
    (s.tree / "html-guide" / "markdown" / "broken.md").write_text('---\ntitle: A broken page\n---\n\nSee {{< ref "nowhere.md" >}}.\n', encoding="utf-8")


def hosted(s, under):
    """A host that is not Parseh: the published files under one folder, and nothing else."""
    import door
    import project
    at(s)
    pages = s.tree / "pages"

    def files(method, path, data, h):
        rel = path.split("?")[0]
        p = pages / (rel[len(under):] or "index.html") if rel.startswith(under) else None
        if p is not None and p.is_dir():
            p = p / "index.html"
        ok = p is not None and p.is_file() and method == "GET"
        # (the address the scene gave the film's player, in this folder too)
        body = p.read_bytes().replace(b'src="/guide/assets/favicon.svg?', b'src="%sassets/favicon.svg?' % under.encode()) if ok else b"not found"
        kind = mimetypes.guess_type(str(p))[0] or "application/octet-stream" if ok else "text/plain"
        return door.Answer(("HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %d\r\n\r\n" % ("200 OK" if ok else "404 Not Found", kind, len(body))).encode() + body, "")
    s.doors.raw = files
    s.note("website", project.WEBSITE_URL)
    s.opens(under)


@scene("guide/on the web", shelf="guide")
def web(s):
    hosted(s, "/guide/")


@scene("guide/on the web, another folder", shelf="guide")
def another_folder(s):
    """A folder of a name that no page can have been written for."""
    hosted(s, "/Parseh/")
