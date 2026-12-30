# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT THE BUILD WRITES IN A BOOK'S HEADER (lib/tex2html.py): the levels' names, the controls' words.  The gear itself:
page/reader-gear.mjs."""
import re

import scene
from fn import test
S = scene.LOADED["reader-shelf"]


@test("the header a new reader is built with")
def _(t):
    import languages
    t.shelf("readers")
    number = {"vocal": 1, "chunks": 2, "bare": 3, "alt": 4, "aloud": 5}
    for code in ("fa", "ar", "it", "ja", "fr", "de", "tr", "en", "hi", "es", "zh", "ca"):
        html = S.text_of(t, code)
        head = html[html.index("<header"):html.index("</header>")]
        passes = languages.get(code).passes
        t.eq(re.findall(r'<button data-toggle="no(\d)" title="([^"]*)">([^<]*)</button>', head), [(str(number[p["key"]]), p["title"], p["name"]) for p in passes],
             "%s: each level's button wears its name and says what it shows" % code)
        keep = [p["name"] for p in passes if p["key"] in ("vocal", "aloud", "bare")]
        said = " and ".join(keep) if len(keep) < 3 else ", ".join(keep[:-1]) + " and " + keep[-1]
        t.has(head, 'title="the text alone (the level%s %s), the glosses in a hover cloud over it (H)"' % ("s" if len(keep) > 1 else "", said),
              "%s: hover mode says which levels it keeps" % code)
        t.lacks(head, re.compile(r"passes? \d|which passes"), "%s: no level is called by a number" % code)
    en = S.text_of(t, "en")
    t.all(('<span class="pgrpc">levels</span>', ">keep going</button>", ">highlight</button>", ">keep in view</button>", "between repeats\n",
           "&#8963; hide bars</button>", "&#8964; show bars</button>", "<b>the first level only</b>"), lambda w: w in en, "the words of its controls")


@test("what follows a person, and what stays on the device")
def _(t):
    import prefs
    follow = ["bk_rate", "bk_gap", "bk_skip", "bk_stopbnd", "bk_cont", "parseh_theme"]
    t.all(follow, lambda k: k in prefs.KEYS, "speed, skip, pauses, keep going and the theme follow the person")
    t.ok(prefs.LEVEL_KEY.fullmatch("bk_lvl:fa:vocal"), "and so do the levels' names")
    t.all(["bk_flow", "bk_marks", "bk_no2", "bk_hoverpause", "bk_typo", "bk_loop", "bk_hover"], lambda k: k not in prefs.KEYS and not prefs.LEVEL_KEY.fullmatch(k),
          "the levels hidden, the layout, the vowel marks, the text's size and hover pause stay on the device")


@test("the gear's scripts are served and kept for a device with no network")
def _(t):
    import offline
    import serve
    for f in ("/lib/pagesettings.js", "/lib/gear-reader.js", "/lib/chunkflow.js"):
        t.ok(serve.static_ok(f) and f in offline.SHARED, f)
