# SPDX-License-Identifier: GPL-3.0-or-later
"""A computer that makes PDFs (page/studio-pdf-options.mjs).  Only XeLaTeX is stood in for: a page of black ink where its PDF would be.
The .tex, the record of the build, what the page is told are Parseh's; that a real XeLaTeX sets them: tests/test_studio_pdf_print.py."""
import os
from types import SimpleNamespace

from fn import ROOT
from scene import scene

DOC = """---
title: Printed exercises
lang: en
---

A [coloured]{teal} word and a [hex]{#8E2B34} one.

:::exercise true-false
prompt: True or false?
- The sky is green. => false
- Water is wet. => true
:::
"""


def a_printer(s):
    os.environ["PATH"] = ""
    d = s.door()
    server = d.serve.studio
    fonts = s.tree / "exlex" / "assets" / "fonts"
    fonts.parent.mkdir(parents=True)
    fonts.symlink_to(ROOT / "lib" / "fonts")
    server.EXLEX = s.tree / "exlex"
    server.envsetup.copy_bundled_fonts = lambda verbose=True: None

    def xelatex(cmd, cwd=None, **_how):
        if cmd[0] != "xelatex":
            raise AssertionError("not a program of this scene: %s" % cmd[0])
        import pymupdf
        pdf = pymupdf.open()
        pdf.new_page().insert_text((72, 72), "Printed exercises")
        pdf.save(os.path.join(cwd, "main.pdf"))
        with open(os.path.join(cwd, "main.log"), "w", encoding="utf-8") as f:
            f.write("Output written on main.pdf (1 page).\n")
        return SimpleNamespace(args=cmd, returncode=0, stdout="", stderr="")
    server.stopping.run = xelatex
    return d


def of(name, built=None):
    @scene("studio/pdf options: " + name)
    def at(s):
        d = a_printer(s)
        doc = s.note("doc", d.post("/studio/api/docs", {"markdown": DOC}).json["meta"]["id"])
        if built:
            r = d.post("/studio/api/docs/%s/build" % doc, built)
            if r.status != 200:
                raise AssertionError(r.text)
        s.opens("/studio/doc/" + doc)


of("a document with no PDF yet")
of("a document printed large, in black and white", {"size": 17, "mono": True})
