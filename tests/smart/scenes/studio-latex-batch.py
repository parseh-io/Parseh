# SPDX-License-Identifier: GPL-3.0-or-later
"""Documents whose drawings are not made yet, for the button that makes them all (page/studio-latex-batch.mjs).  The helper is
lib/latexbatch.py's own work(), run in a thread of this server instead of a program of its own, a second and a half a document read, a
second a drawing, one at a time.  That the helper is a program, of the lowest priority, that ends with the server: tests/test_latex_batch.py."""
import json
import threading
import time
from types import SimpleNamespace

import scene as S
from scene import scene

SHARED = "::::latex\n\\textbf{shared one}\n::::\n\n::::latex\n\\textbf{shared two}\n::::"


def head(title, body):
    return "---\ntitle: %s\nlang: en\ntarget: it\n---\n\n%s\n" % (title, body)


@scene("studio/latex-batch: six documents, nothing drawn")
def six(s):
    L = S.LOADED["studio-latex"]
    L.a_tex(s, takes=1)
    import latexbatch
    latexbatch.workers = lambda *a: 1
    reads = latexbatch._wanted_of_studio

    def slowly(spec):
        read = reads(spec)
        return lambda one: (time.sleep(1.5), read(one))[1]

    def launch(path):
        with open(path, encoding="utf-8") as f:
            spec = json.load(f)
        # what the helper is told of the documents and the drawings, and no parent to watch: it is this very process
        t = threading.Thread(target=latexbatch.work, args=(dict(spec, parent=None), latexbatch.Writer(spec["status"])), kwargs={"wanted_of": slowly(spec), "free_mb": lambda: None}, daemon=True)
        t.start()
        return SimpleNamespace(poll=lambda: None if t.is_alive() else 0)
    latexbatch._launch = launch
    for n in range(2):
        L.document(s, head("Gamma %d" % n, "\n\n".join("::::latex\n\\textbf{gamma %d %d}\n::::\n\nWith a mark [$x_%d^%d$]{latex} in it." % (n, k, n, k) for k in range(2))), "gamma-%d" % n)
    L.document(s, head("Plain", "No drawing here."))
    L.document(s, head("Shared A", SHARED))
    L.document(s, head("Shared B", SHARED))
    L.document(s, head("Broken", "::::latex\n\\undefinedcommandxyz\n::::"))
    s.opens("/studio/")
