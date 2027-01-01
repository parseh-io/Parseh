# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SCREEN'S EDGES, IN EVERY STYLE (docs/app-ui.md 3.7).  In the app's WebView env(safe-area-inset-*) is 0, and the app says
the size itself (--app-inset-*).  So a rule that asks env() alone keeps clear of nothing there: lib/devkit.css's --dk-safe-*
take the larger of the two, and every rule asks those, or writes the two out."""
import re

from fn import ROOT, test

WHERE = ["lib/*.css", "lib/*.js", "lib/*.py", "youtube/lib/*", "markdown/app/static/*.css", "markdown/app/static/*.js", "markdown/app/templates/*.html", "serve.py"]
ENV = re.compile(r"env\(\s*safe-area-inset-(top|right|bottom|left)\b")


def alone(text):
    """-> ([the edges asked of env() and of nothing else], how many were asked)."""
    out, asked = [], list(ENV.finditer(text))
    for m in asked:
        side, before, after = m[1], text[:m.start()], text[m.end():]
        beside = re.match(r"(?:\s*,\s*0(?:px)?)?\s*\)\s*,\s*var\(\s*--app-inset-%s\b" % side, after)
        fallback = re.search(r"var\(\s*--dk-safe-%s\s*,\s*$" % side[0], before)
        if not beside and not fallback:
            out.append(side)
    return out, len(asked)


@test("what counts as asking env() alone")
def _(t):
    t.eq(alone("padding:env(safe-area-inset-left)")[0], ["left"], "env() alone is found")
    t.eq(alone("padding:calc(4px + env(safe-area-inset-top,0px))")[0], ["top"], "in a sum too")
    t.eq(alone("max(env(safe-area-inset-left,0px),var(--app-inset-right,0px))")[0], ["left"], "and beside another edge's")
    t.eq(alone("max(env(safe-area-inset-left,0px),var(--app-inset-left,0px)) var(--dk-safe-b,env(safe-area-inset-bottom,0px))"), ([], 2), "the two together, and the kit's, are right")


@test("no style of the pages asks env() alone")
def _(t):
    bad, of = [], 0
    for pattern in WHERE:
        for f in sorted(ROOT.glob(pattern)):
            if f.is_file() and f.suffix in (".css", ".js", ".py", ".html"):
                out, n = alone(re.sub(r"/\*.*?\*/", "", f.read_text(encoding="utf-8"), flags=re.S))
                of += n
                bad += ["%s: %s" % (f.relative_to(ROOT), side) for side in out]
    t.ok(of > 20, "the styles were read", of)
    t.eq(bad, [], "no rule asks env() alone: it would keep clear of nothing in the app")
