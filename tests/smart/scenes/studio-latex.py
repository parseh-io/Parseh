# SPDX-License-Identifier: GPL-3.0-or-later
"""A computer with a TeX, for the LaTeX drawings (page/studio-latex*.mjs, page/exercises-chain.mjs).  Only the programs are stood in
for: latexdraw's one function that runs a compiler (tex() below: a picture for a block it knows, the log of a mistake for one it does
not), kpsewhich's answer, and tlmgr.  The keys, the frames, the words made of a log, the queue of the packages are Parseh's own.
That a real TeX draws: tests/test_latex_inline.py and tests/test_latex_batch.py; the real tlmgr's answers read: tests/test_texpackages.py."""
import json
import os
import re
import time

import scene as S
from scene import scene

XETEX = "XeTeX 3.141592653-2.6-0.999997 (TeX Live 2026)"
OPENING = ["This is XeTeX, Version 3.141592653-2.6-0.999997 (TeX Live 2026) (preloaded format=xelatex 2026.3.1)", "entering extended mode",
           " restricted \\write18 enabled.", " file:line:error style messages enabled.", "**d.tex", "(./d.tex", "LaTeX2e <2025-11-01>"]
OPENING += ["(/usr/share/texlive/texmf-dist/tex/latex/%s/%s.sty\nPackage: %s 2026/01/0%d v1.%d" % (n, n, n, i % 9 + 1, i) + ")"
            for i, n in enumerate("standalone shellesc xkeyval amsmath amstext amsgen amsbsy amsopn amsfonts amssymb mathtools calc".split())]


def picture(words, wide):
    """One page of black ink, as large as its words."""
    import pymupdf
    d = pymupdf.open()
    p = d.new_page(width=wide, height=21)
    p.draw_rect(pymupdf.Rect(2, 2, 9, 19), color=(0, 0, 0), fill=(0, 0, 0))
    p.insert_text((12, 15), re.sub(r"[^ -~]", "?", words)[:60], fontsize=10)
    return d.tobytes()


def tex(work, filename, info, limit, takes=0):
    """What latexdraw._run_tex answers: (the program's end, what it printed, how long)."""
    time.sleep(takes)
    with open(os.path.join(work, filename), encoding="utf-8") as f:
        doc = f.read()
    if filename == "p.tex":                     # how far an inline drawing hangs under its line
        with open(os.path.join(work, "pdepth.txt"), "w") as f:
            f.write("1.5pt\n")
        return 0, "", takes
    pre, body = doc.split("\\begin{document}\n")
    body, wrong = body.rpartition("\n\\end{document}")[0], None
    for n, line in enumerate(body.split("\n"), pre.count("\n") + 2):
        m = re.search(r"\\undefinedcommandxyz|\\ce(?=\{)" if "mhchem" not in pre else r"\\undefinedcommandxyz", line)
        f = re.search(r"\\input\{(\w+)\}", line)
        if m:
            wrong = ["./d.tex:%d: Undefined control sequence." % n, "l.%d %s" % (n, line[:m.end()]), " " * 8 + line[m.end():], "The control sequence at the end of the top line", "of your error message was never \\def'ed."]
        elif f:
            wrong = ["./d.tex:%d: LaTeX Error: File `%s.tex' not found." % (n, f[1]), "", "Type X to quit or <RETURN> to proceed,", "l.%d %s" % (n, line)]
        if wrong:
            break
    end = ["Here is how much of TeX's memory you used:", " 4212 strings out of 476106", " 81231 string characters out of 5794081", " 422831 words of memory out of 5000000"]
    end += [" %d words of font info for %d fonts, out of 8000000 for 9000" % (52213 + i, i) for i in range(20)]
    end.append("No pages of output." if wrong else "Output written on d.pdf (1 page).")
    with open(os.path.join(work, "d.log"), "w", encoding="utf-8") as f:
        f.write("\n".join(OPENING + (wrong or ["[1]"]) + end) + "\n")
    if wrong:
        return 1, "", takes
    with open(os.path.join(work, "d.pdf"), "wb") as f:
        f.write(picture(body, 40 if body.startswith("$") else 90))
    return 0, "", takes


class InTurn:
    """latexdraw's pool, one drawing after the other: how many are made side by side is nothing a page can see."""
    def submit(self, fn, *a, **k):
        from concurrent.futures import Future
        f = Future()
        try:
            f.set_result(fn(*a, **k))
        except Exception as e:  # noqa: BLE001 -- the asker's, as a pool gives it
            f.set_exception(e)
        return f


def a_tex(s, own=True, base=True, takes=0, compilers=("xelatex", "lualatex")):
    """The door, on a computer with this TeX.  own: Parseh has got what the themes add; base: the computer has LaTeX's own files."""
    os.environ["PATH"] = ""
    d = s.door()
    import latexdraw
    import texpackages
    said = {"xelatex": XETEX, "lualatex": "LuaHBTeX, Version 1.24.0 (TeX Live 2026)", "pdflatex": "pdfTeX 3.14 (TeX Live 2026)"}
    latexdraw.compiler = lambda name, fresh=False: {"path": "/test/" + name, "version": said[name], "miktex": False} if name in compilers else None
    latexdraw._POOL = InTurn()
    latexdraw._run_tex = lambda *a: tex(*a, takes=takes)
    texpackages.distribution = lambda: {"kind": "texlive", "year": 2026, "tool": "/test/tlmgr", "said": "TeX Live 2026"}
    texpackages._KIND[:] = ["texlive"]
    texpackages.installed_many = lambda files: {f: base for f in files}
    texpackages.installed = lambda _file: base
    if not own:
        with open(texpackages.manifest_path(), "w", encoding="utf-8") as f:
            json.dump({"format": texpackages.MANIFEST_FORMAT, "packages": {}}, f)
    return d


def document(s, markdown, note="doc"):
    return s.note(note, s.doors.post("/studio/api/docs", {"markdown": markdown}).json["meta"]["id"])


def written(name, markdown, where="edit", **how):
    @scene("studio/latex: " + name)
    def at(s):
        a_tex(s, **how)
        one = document(s, markdown)
        s.opens("/studio/doc/" + one + ("/edit" if where == "edit" else ""))
    return at


written("a document with drawings", """---
target: it
---
# Disegni

Una formula ordinaria: [E = mc^2]{math}.

::::latex chemistry {width=45 align=center}
\\ce{2H2 + O2 -> 2H2O}
::::

Un blocco rotto:

::::latex
\\undefinedcommandxyz
::::

Un blocco con un tema che non esiste:

::::latex nosuchtheme
x
::::
""")
INSIDE = """---
target: it
title: Drawings inside exercises
---

Intro.

:::exercise single-choice
prompt: |
  Which one?
  ::::latex
  \\textbf{PLAIN}
  ::::
- [x] a
- [ ] b
:::

:::exercise follow-up
prompt: Look.
::::exercise single-choice
prompt: |
  And this?
  :::::latex
  \\textbf{STEP}
  :::::
- [x] a
- [ ] b
::::
::::exercise true-false
prompt: Decide.
- yes => true
::::
:::
"""
written("drawings inside exercises", INSIDE)
written("a document, the packages not got", "---\ntitle: Own\nlang: en\ntarget: it\n---\n\n::::latex chemistry\n\\ce{H2O}\n::::\n\n::::latex\n$x^2$\n::::\n", "page", own=False)
# the sheet itself, and what a drawing was made from (page/studio-latex-sheet.mjs, page/studio-latex-views.mjs)
written("a drawing with a caption", """---
title: Captions
lang: en
target: it
---

::::latex chemistry {width=45 caption="Kept *as* written"}
\\ce{2H2 + O2 -> 2H2O}
::::
""")
written("the editor, on a computer with no package", "---\ntitle: Bare\nlang: en\ntarget: it\n---\n\nNothing yet.\n", own=False, base=False)
written("two drawings that cannot be drawn", """---
target: it
---
# Disegni

Un blocco rotto:

::::latex
\\undefinedcommandxyz
::::

Un blocco con un tema che non esiste:

::::latex nosuchtheme
x
::::
""")


# ---------------------------------------------------------------- Settings, LaTeX drawings
class Tlmgr:
    """The TeX Live repository, and the program that gets from it: 185 kB each and three steps of a second.  reached: whether the
    repository answers; down(name) and gone(name) say how each went, as the real one's own functions do."""
    reached = True

    def plan(self, names):
        import texpackages
        rows = []
        for i, n in enumerate(dict.fromkeys(names)):
            here = texpackages.availability(n)
            ok = self.reached and here["here"] == "missing" or here["here"] == "unknown" and self.reached
            rows.append({"name": n, "size": 185000 + i * 1000 if self.reached else None, "licence": texpackages.licence_of(n) or "gpl", "here": here["here"], "file": here["file"],
                         "repository": "available" if self.reached else "unreachable", "can_get": ok, "why": "" if ok else "The TeX Live repository could not be reached."})
        return {"packages": rows, "can": True, "why": "", "tex": "TeX Live 2026"}

    def down(self, job, name, _cmd):
        import texpackages
        for i in (1, 2, 3):
            if job.get("stopped"):
                return False
            texpackages._progress(job, "[%d/3, 00:00] install: %s [185k]" % (i, name))
            time.sleep(1)
        return True

    def gone(self, name):
        import texpackages
        doc = texpackages.manifest()
        doc["packages"].pop(name)
        texpackages._save_manifest(doc)
        texpackages.JOBS.pop(name, None)


def settings(name, path="", base=False, before=None, compilers=("xelatex", "lualatex")):
    @scene("studio/latex, Settings: " + name)
    def at(s):
        a_tex(s, own=False, base=base, compilers=compilers)
        import texpackages
        s.tlmgr = t = Tlmgr()
        texpackages.plan, texpackages._stream, texpackages.remove = t.plan, t.down, t.gone
        os.makedirs(os.path.join(texpackages.TREE, "tlpkg"), exist_ok=True)
        open(os.path.join(texpackages.TREE, "tlpkg", "texlive.tlpdb"), "w").close()
        if before:
            before(s)
        s.opens("/settings/latex/" + path)

    @at.later("the repository is away")
    def away(s):
        s.tlmgr.reached = False

    @at.later("the repository is back")
    def back(s):
        s.tlmgr.reached = True

    @at.later("one question is refused")
    def refused(s):
        import texpackages
        was, s.refused = texpackages.status, False

        def status():
            if not s.refused:
                s.refused = True
                raise ValueError("The server's own error.")
            return was()
        s.door_of = texpackages.start

        def start(name):
            texpackages.status = lambda: (setattr(texpackages, "status", status), was())[1]     # what Get it is answered; the next is refused
            texpackages.start = s.door_of
            return s.door_of(name)
        texpackages.start = start

    @at.later("one question is refused: was it?")
    def was_it(s):
        return s.refused
    return at


def getting(_s):
    import texpackages
    texpackages.start("mhchem")


settings("nothing is here")
settings("a full TeX, nothing got", base=True)
settings("a package on its way", before=getting)
settings("asked for from a drawing", "?install=mhchem,chemgreek,chemfig", base=True)

# what a document and an exercise of a deck draw: a block and a mark, and a block and two marks
SAVED = "---\ntarget: it\n---\n# Uno\n\n::::latex chemistry\n\\ce{H2O}\n::::\n\nUna [\\ce{CO2}]{latex chemistry} riga.\n"
EXERCISE = (":::exercise single-choice\nprompt: |\n  Pick.\n  ::::latex chemistry\n  \\ce{NaCl}\n  ::::\n"
            "- [x] [\\ce{Na}]{latex chemistry}\n- [ ] [\\ce{Cl}]{latex chemistry}\n:::\n")


@scene("studio/latex, Settings: drawings kept")
def kept(s):
    d = a_tex(s)
    one = document(s, SAVED)
    d.post("/studio/api/docs/%s/drawings" % one, {"batch": 8})
    path = S.LOADED["exercises-decks"].deck(s, "Geometry", "it", [(EXERCISE, [])])
    d.get("/exercises/api/decks/%s/items/%s" % (path, s.notes["deck-ids"][0]))
    s.opens("/settings/latex/")


@kept.later("the document is deleted, and the deck")
def deleted(s):
    said = [s.doors.delete(p).json.get("ok") for p in ("/studio/api/docs/" + s.notes["doc"], "/exercises/api/decks/" + s.notes["deck"])]
    return [said, sorted(p.name.split("-")[0] for p in (s.tree / "exercises" / ".trash").iterdir())]


@kept.later("the library cannot be read")
def broken(_s):
    import latexdraw

    def no(_used):
        raise ValueError("The library could not be read.")
    latexdraw.forget_unused = no


@kept.later("what is on the disk")
def on_disk(s):
    import latexdraw
    return [f for at, _d, files in os.walk(latexdraw.DRAWN) if ".preview" not in at for f in files if f != "owners.json"]
