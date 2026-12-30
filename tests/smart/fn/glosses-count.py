# SPDX-License-Identifier: GPL-3.0-or-later
"""How common each meaning is (lib/glosscount.py), for every language Parseh reads.  The task, its stop and going on, and
the routes: tests/test_glosscount.py.  The row on the page: page/glosses-count.mjs."""
import scene
from fn import test
C = scene.LOADED["glosses-count"]
NAMES = {"fa": "Persian", "ar": "Arabic", "tr": "Turkish", "it": "Italian", "fr": "French", "es": "Spanish", "de": "German",
         "ca": "Catalan", "hi": "Hindi", "zh": "Chinese", "ja": "Japanese"}


@test("every language is counted from its own sentences")
def _(t):
    d = t.door()
    ask = lambda c, g="en": d.post("/lookup/api/countstate", {"code": c, "gloss": g}).json["count"]
    for c, name in NAMES.items():
        r = ask(c)
        t.eq((r["can"], name + " → English" in r["why"], "Sentences people translated" in r["why"]), (False, True, True),
             "%s: with no sentences it is refused, by its name and with the row that fetches them" % c)
    for c in NAMES:
        C.sentences(t.tmp, c + "-en", [("a", "b")] * 3)
    for c in NAMES:
        r = ask(c)
        t.eq((r["can"], r["why"]), (True, ""), "%s: with its sentences it can be counted" % c)
    r = ask("en")
    t.eq((r["can"], r["why"]), (False, "A language glossed in itself has no translations to count."), "English in English has nothing to count")
