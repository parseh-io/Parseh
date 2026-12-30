# SPDX-License-Identifier: GPL-3.0-or-later
"""The mathematics of the studio's pages: where its library is asked for, inside Parseh and with the studio on its own.
Drawn: page/studio-math.mjs."""
import re
from types import SimpleNamespace

from fn import ROOT, test


@test("the library that draws the formulae")
def _(t):
    d = t.door()
    server = d.serve.studio
    for name, handler, base in (("inside Parseh", d.serve.Handler, "/studio"), ("the studio on its own", server.Handler, "")):
        d.serve = SimpleNamespace(Handler=handler)
        server.set_base(base)
        doc = d.post(base + "/api/docs", {"markdown": "---\ntitle: Maths " + name + "\ntarget: it\n---\n\nA [x^2]{math}.\n"}).json["meta"]["id"]
        named = re.findall(r'(?:src|href)="([^"]*/mathjax\.(?:js|css))"', d.get("%s/doc/%s" % (base, doc)).text)
        t.eq(named, [base + "/static/mathjax.css", base + "/static/mathjax.js"], name + ": a document's page asks for the script and its styles")
        got = [d.get(p) for p in named + [base + "/static/mathjax/tex-svg.js"]]
        t.eq([(r.status, r.headers["content-type"].split(";")[0], r.body == (ROOT / "lib" / f).read_bytes())
              for r, f in zip(got, ("mathjax.css", "mathjax.js", "mathjax/tex-svg.js"))],
             [(200, "text/css", True), (200, "text/javascript", True), (200, "text/javascript", True)], name + ": and is given them, and MathJax beside them")
