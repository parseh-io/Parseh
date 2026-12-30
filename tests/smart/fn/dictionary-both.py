# SPDX-License-Identifier: GPL-3.0-or-later
"""Which of its two lookups each language's dictionaries are read by (lib/lookupboth.py, lib/resolve.py, lib/prefs.py),
asked at Parseh's own doors.  What the pages draw of it: page/dictionary-both.mjs."""
import urllib.parse

import scene
from fn import test

NEW = {"fr", "it", "de", "ca"}                      # the languages whose new lookup is their default (lib/languages.json)
WORD = {"fa": "خانه", "ar": "بيت", "it": "casa", "ja": "家", "fr": "maison", "de": "Haus", "tr": "ev", "hi": "घर", "es": "casa", "zh": "家",
        "ca": "casa", "en": "house"}


def standing(t, analyzers=()):
    import lookup
    made = scene.LOADED["dictionary-both"]
    made.dictionaries(t.tmp)
    for code, word in WORD.items():
        if code in ("fa", "fr", "en"):
            continue
        c = lookup.create(str(t.tmp / "dict" / (code + ".db")))
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (1,?,'noun','house')", (word,))
        c.execute("INSERT INTO form (form, entry_id) VALUES (?,1)", (word,))
        c.commit()
        c.close()
    d = t.door()
    made.no_analyzer(analyzers)
    return d


def search(d, code, word, **more):
    return d.get("/dictionary/api/search?" + urllib.parse.urlencode(dict({"lang": code, "q": word}, **more))).json


def choose(d, code, v):
    d.post("/__prefs", {"settings": {"dict_lookup:" + code: {"v": v}}, "by": "test"})


def found(a):
    return [(e["headword"], e["pos"]) for e in a.get("entries") or ()]


@test("each language's lookup")
def _(t):
    d = standing(t)
    for code, word in WORD.items():
        a = search(d, code, word)
        at = a.get("lookups") or {}
        if code == "en":
            t.eq((at["has"], "also" in search(d, code, word, lookup="other")), (False, False), "en: one lookup only, and no other is asked")
            continue
        t.eq((at["has"], at["used"]), (True, "new" if code in NEW else "established"), code + ": its default answers")
        t.eq(search(d, code, word, lookup="other")["also"], {"lookup": at["other"], "name": at["other_name"], "same": True},
             code + ": the other, asked for, agrees on a word written as it is")
        for v in ("established", "new"):
            choose(d, code, v)
            t.eq(search(d, code, word)["lookups"]["used"], v, "%s: %s chosen, it answers" % (code, v))
        choose(d, code, "both")
        a = search(d, code, word)
        mine = ("new", "established") if code in NEW else ("established", "new")
        t.eq((a["lookups"]["used"], a["also"]["lookup"]), mine, code + ": both chosen, its default answers first and the other is given")


@test("a language whose default hangs on its analyzer")
def _(t):
    d = standing(t, analyzers=("tr", "fa"))
    t.eq(search(d, "tr", "ev")["lookups"]["used"], "new", "tr: with its analyzer the new lookup is the default")
    t.eq(search(d, "fa", "خانه")["lookups"]["used"], "established", "fa: an analyzer changes nothing, its default hangs on none")


@test("the Dictionary by one lookup and by the other")
def _(t):
    d = standing(t)
    KITAB, SCRIBE, GO, WAY = ("کتاب", "noun"), ("کاتب", "noun"), ("aller", "verb"), ("aller", "noun")
    for code, word, ways in (("fa", "کتاب", {"established": [KITAB, SCRIBE], "new": [KITAB]}), ("fr", "allait", {"established": [GO], "new": [GO, WAY]})):
        for v, want in ways.items():
            other = "new" if v == "established" else "established"
            choose(d, code, v)
            t.eq(found(search(d, code, word)), want, "%s, %s: what it finds" % (code, v))
            t.lacks(str(sorted(search(d, code, word))), "also", "%s, %s: the other is not asked unless a person asks" % (code, v))
            a = search(d, code, word, lookup="other")
            t.eq((found(a), found(a["also"]), a["also"]["same"]), (want, ways[other], False), "%s, %s: asked for, the other's answer beside it" % (code, v))


@test("a choice changes only its language")
def _(t):
    d = standing(t)
    choose(d, "fa", "new")
    t.eq([search(d, c, WORD[c])["lookups"]["used"] for c in ("fa", "ar", "fr")], ["new", "established", "new"], "the others keep their own")
    choose(d, "fa", "perhaps")
    t.eq(search(d, "fa", WORD["fa"])["lookups"]["choice"], "new", "a value that is none of the three is not taken")
