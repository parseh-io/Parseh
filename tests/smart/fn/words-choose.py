# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A CHOICE DRAWS, AND WHEN A MATCH IS DRAWN (lib/wordstore.py), asked of the door with no page.  The scenes' tree:
scenes/words-choose.py; the page: page/words-choose.mjs."""
import scene
from fn import test
W, C = scene.LOADED["words"], scene.LOADED["words-choose"]


def stand(t):
    t.shelf("words-f")
    return C.stand(scene.Stand(t.tmp))


@test("a video's own sentences at two levels: its words, and no other")
def _(t):
    s = stand(t)
    C.choice(s, "video:v1", [2, 3], True)
    asked, wrong = [], []
    for _k in range(40):
        r = s.doors.post("/words/api/next", W.pair("es-en", skip=asked, filter={})).json
        if r.get("state") != "ok":
            break
        asked.append(r["unit"])
        if not (r["sentence"].startswith("chunk:v1:") and C.WORDS.index(r["unit"]) >= 12):
            wrong.append((r["unit"], r["sentence"]))
    t.eq(sorted(asked), sorted(C.WORDS[12:18] + C.WORDS[24:28]), "the ten words of levels 2 and 3 with a sentence of the video, once each")
    t.eq(wrong, [], "each asked from a sentence of the video")


@test("a match: with pictures, of meanings, or not at all")
def _(t):
    s = stand(t)
    W.settings(s, "es-en", direction="production")
    r = C.match(s, "es-en", C.WORDS[0], C.WORDS[:8])
    m = r["match"]
    t.eq([m["pictures"], len(m["rows"]), m["topic"]], [True, 4, ""], "four words met, with pictures, no topic named")
    t.eq([x["key"] for x in m["rows"] if x.get("card")], [C.WORDS[0]], "one row is the word that is due")
    W.settings(s, "es-en", types_off=["match_pictures"])
    t.eq(C.match(s, "es-en", C.WORDS[0], C.WORDS[:8])["match"]["pictures"], False, "the pictures taken off: a match of meanings")
    W.settings(s, "es-en", types_off=["match", "match_pictures"])
    t.eq(C.match(s, "es-en", C.WORDS[0], C.WORDS[:8]), None, "both taken off: none in 120 draws")
