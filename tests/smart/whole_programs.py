# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SECTIONS OF THE OLD SWEEP THAT NEED A REAL PROGRAM (a0.8.8): LaTeX, texlua, fc-list, and a real dictionary where this
computer has one.  Started by journey/core-programs.mjs, one part a process, in a folder of its own; the rest of the sections are
fn/core-whole-….  Internal: under tests/, which no release carries.

    python3 tests/smart/whole_programs.py PART FOLDER     PART: scripts lua languages books studio build dictionary certificates
    -> its last line: {"checks": [{"name", "ok", "seen"}], "skipped": [...]}, or for `scripts` {name: the script}
"""
import glob
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import door

door.paths()
import fn
import whole as W
from whole import check, FIX, fixture_books, LIB, ROOT, skip, STUDIO

FONTS = {"OSFONTDIR": "%s/lib/fonts:/usr/share/fonts:/usr/local/share/fonts:%s/.local/share/fonts" % (ROOT, os.path.expanduser("~"))}


def run(cmd, cwd=None, env=None, timeout=300):
    r = subprocess.run(cmd, cwd=cwd, env=dict(os.environ, **(env or {})), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def scripts():
    """The scripts that are written in Python, for the journey to read."""
    import newbook
    import tex2html
    import ytpages
    pages = {"books": newbook.page(), "youtube": ytpages.add_page()}
    return {"reader JS (tex2html.JS)": tex2html.JS,
            **{"%s add page, script %d" % (k, i + 1): x for k, p in pages.items() for i, x in enumerate(re.findall(r"<script>(.*?)</script>", p, re.S))}}


def languages():
    # every registry entry's files, folders, fonts, ids and character class: the fonts by fc-list, the class by a real JS engine
    rc, out = run([sys.executable, os.path.join(LIB, "newlang.py"), "--check"], cwd=ROOT)
    check(rc == 0, "lib/newlang.py --check finds no fault in the registry", out[-700:])


def lua():
    """lib/wordline.lua on the fixture lib/wordline.py and lib/wordline.js are asked."""
    if not shutil.which("texlua"):
        return skip("no texlua: lib/wordline.lua not run against the fixture")
    F = json.load(open(os.path.join(FIX, "wordline.json"), encoding="utf-8"))
    said = lambda s: '"' + "".join("\\%d" % b for b in s.encode("utf-8")) + '"'
    lines = ["local W = dofile(%s)" % said(os.path.join(LIB, "wordline.lua")),
             "local SEP, REC = string.char(31), string.char(30)",
             "local function show(r, code)",
             "  if not r then print('ERR\\t' .. code) return end",
             "  local out = {}",
             "  for _, x in ipairs(r) do out[#out+1] = x[1] .. SEP .. x[2] .. SEP .. tostring(x[3]) end",
             "  print('OK\\t' .. table.concat(out, REC))",
             "end"]
    for c in F["parse"]:
        lines.append("show(W.parse(%s))" % said(c["line"]))
    for c in F["align"]:
        lines.append("show(W.align(%s, {%s}))" % (said(c["fa"]), ",".join("{%s,%s}" % (said(s), said(r)) for s, r in c["words"])))
    script = os.path.join(tempfile.gettempdir(), "wordline-test.lua")
    with open(script, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    rc, out = run(["texlua", script], timeout=60)
    got = iter(out.split("\n"))
    for what, rows, spans in (("parses", F["parse"], lambda c: "\x1e".join("%s\x1f%s\x1fnil" % (s, r) for s, r in c["words"])),
                              ("aligns", F["align"], lambda c: "\x1e".join("%s\x1f%s\x1f%s" % (t, r, "false" if i is None else i) for t, r, i in c["spans"]))):
        for c in rows:
            line = next(got, None)
            check(rc == 0 and line == ("ERR\t" + c["error"] if "error" in c else "OK\t" + spans(c)), "wordline.lua %s %r" % (what, c.get("line", c.get("fa"))), line or out[-300:])


def books():
    """Every fixture edition, by LuaLaTeX."""
    if not shutil.which("lualatex"):
        return skip("no lualatex: no edition is built")

    def one(b):
        main_tex = os.path.join(b.dir, "main.tex")            # the shelf is a copy elsewhere: the preamble by its own path
        with io.open(main_tex, encoding="utf-8", newline="") as fh:
            tex = fh.read()
        with io.open(main_tex, "w", encoding="utf-8", newline="") as fh:
            fh.write(re.sub(r"(\\newcommand\{\\FrankLib\}\{)[^}]*", lambda m: m.group(1) + LIB, tex))
        rc, out = run(["lualatex", "-interaction=nonstopmode", "main.tex"], cwd=b.dir, env=FONTS, timeout=900)
        log = open(os.path.join(b.dir, "main.log"), encoding="utf-8", errors="replace").read() if os.path.exists(os.path.join(b.dir, "main.log")) else ""
        bang = [x for x in log.splitlines() if x.startswith("!") or x.startswith("[\\directlua]") or "attempt to " in x]
        good = os.path.exists(os.path.join(b.dir, "main.pdf")) and "Output written on" in log and not bang
        check(good, "%s: lualatex builds cleanly" % b.slug, "\n".join(bang[:6]) or out[-500:])
        if good and shutil.which("pdftotext"):
            txt = run(["pdftotext", os.path.join(b.dir, "main.pdf"), "-"])[1]
            if b.lang.reading:
                check(len(re.findall(r"[\u3040-\u309F]{2,}", txt)) > 3, "%s: the PDF carries the kana" % b.slug)
            if b.lang.code == "ar":
                check(re.search(r"[\u0600-\u06FF]", txt) is not None, "%s: the PDF carries Arabic" % b.slug)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, fixture_books()))


def build():
    """build.sh, on the book a person has.  It builds the books/ beside it: a Parseh of the test's own, itself, lib/ and that
    one book copied, and everything else of the checkout a link, only read."""
    if not shutil.which("lualatex"):
        return skip("no lualatex: build.sh is not tried")
    import books as shelf
    book, tree = shelf.all_books(W.SHELF)[0], tempfile.mkdtemp(prefix="build-")
    big = ("fonts", "mathjax")                          # fetched, only read
    shutil.copytree(LIB, os.path.join(tree, "lib"), ignore=lambda d, names: [n for n in names if n == "__pycache__" or (n in big and os.path.samefile(d, LIB))])
    for n in big:
        if os.path.isdir(os.path.join(LIB, n)):
            os.symlink(os.path.join(LIB, n), os.path.join(tree, "lib", n))
    shutil.copy2(os.path.join(ROOT, "build.sh"), tree)
    for n in os.listdir(ROOT):
        if not n.startswith(".") and n not in ("lib", "books", "build.sh"):
            os.symlink(os.path.join(ROOT, n), os.path.join(tree, n))
    at = os.path.join(tree, os.path.relpath(book.dir, os.path.dirname(W.SHELF)))
    shutil.copytree(book.dir, at)
    rc, out = run(["./build.sh", book.slug], cwd=tree, timeout=1800)
    check(rc == 0 and "FAILED" not in out, "build.sh builds %s" % book.slug, out[-800:])
    check(os.path.isfile(os.path.join(at, "main.pdf")), "and its PDF is there", at)


def studio():
    """Every fixture document of the studio, by XeLaTeX, each string of it found again in the PDF."""
    if not shutil.which("xelatex"):
        return skip("no xelatex: no document is built")
    # A fixture's count is a property of that exact document, so it is pinned (docs/languages.md section 11): a number that moves
    # without the document moving is the regression these builds exist to catch.
    pinned = {"persiano.md": "186", "feature-test.md": "21", "audio.md": "8"}
    paths = sorted(glob.glob(os.path.join(STUDIO, "exlex", "examples", "*.md")) + glob.glob(os.path.join(FIX, "studio", "*", "*.md")))

    def one(path):
        name, base = os.path.relpath(path, ROOT), os.path.basename(path)
        with tempfile.TemporaryDirectory() as td:
            rc, out = run([sys.executable, os.path.join(STUDIO, "exlex", "exlex.py"), "build", path, "-o", td, "-q"], cwd=STUDIO, timeout=900)
            m = re.search(r"verify: (\d+)/(\d+)", out)
            check(rc == 0 and m and m.group(1) == m.group(2), "%s builds and verifies (%s)" % (name, m.group(0) if m else out[-300:]), out[-600:])
            if base in pinned and m:
                check(m.group(2) == pinned[base], "%s still checks %s strings" % (base, pinned[base]), m.group(0))
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(one, paths))


def dictionary():
    """The sections that ask a real dictionary, with those of this computer."""
    where = os.environ.setdefault("PARSEH_TEST_DICT", os.path.join(ROOT, "dict"))
    if not glob.glob(os.path.join(where, "*.db")):
        return skip("no dictionary on this computer: nothing is asked of a real one")
    for name in ("chunks", "lookup", "server"):
        spec = importlib.util.spec_from_file_location("whole_" + name, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fn", "core-whole-%s.py" % name))
        spec.loader.exec_module(importlib.util.module_from_spec(spec))
    for _say, f in fn.TESTS:
        f(T)


def certificates():
    """The authority of this computer's own and what it signs: serve.py with the real openssl."""
    if not shutil.which("openssl"):
        return skip("no openssl: no certificate is made")
    import cases
    import certificates as C
    cases.cases(T, C.CertificateTests)


if __name__ == "__main__":
    part, where = sys.argv[1:]
    T = fn.Checks()
    T.tmp = Path(where)
    if part not in ("dictionary", "scripts"):
        W.use(T)
    got = {"scripts": scripts, "lua": lua, "languages": languages, "books": books, "build": build, "studio": studio, "dictionary": dictionary, "certificates": certificates}[part]()
    print("\n" + json.dumps(got if part == "scripts" else {"checks": T.out, "skipped": W.SKIPPED}, ensure_ascii=False))
