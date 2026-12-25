# SPDX-License-Identifier: GPL-3.0-or-later
"""GLOSSING BY PARSEH, ONE PAIR AT A TIME (a0.8.7, part C; the owner, 2026-12-25: "Yes, all four").

The summary at the top of Settings -> Reading help: for each pair the person reads, the LADDER of the parts Parseh's
own glossing uses, each step with what it adds, its size, "installed" or how to install it, and a link to its own
row (each part stays where it is: Reading help, Linguistic analysis, Models).  Under the ladder: the time a page takes
on this computer (measured, kept per computer and per set of parts: glossjob's pace), what was measured for the pair
(lib/glossquality.json), and ONE button, "Install what this pair needs", whose total is said before it starts.

`ladder(code, gloss, variety)` is the whole answer for a pair; the page draws it and installs through each part's
own door (`install`: the route and body it posts), one after another.  On another device nothing is installed for
glossing: the device's page shows what its computer has (`/__glossjob/installed`) and offers no button.

RECOMMENDED is what "Install what this pair needs" installs where it is missing: the parts that need no choice of the
person's (the analyzers are ticked on their own page; a writing model is seconds a sentence and gigabytes, chosen
there too).  It is data, here, so the owner's change is one line."""
import languages

STEPS = ("dictionary", "analyzer", "corpus", "translator", "sentence", "writing")
RECOMMENDED = ("dictionary", "corpus", "translator", "sentence")
PAGE_WORDS = 250                        # "a page of a book": the words the time is said for

ADDS = {
    "dictionary": "the meaning of every word, from a dictionary: without it Parseh glosses nothing",
    "analyzer": "word forms: an ending or a prefix read back to the word the dictionary has",
    "corpus": "sentences people translated: how a word was translated in context",
    "translator": "the whole sentence translated, and the meaning that fits the translation",
    "sentence": "a sentence model: the meaning that fits the sentence, where a word has several",
    "writing": "a writing model: natural English where the parts above hesitate (seconds a sentence)",
}

READING = "/settings/reading-help/"
WHERE = {
    "dictionary": lambda code, gloss, key: READING + "#lang-" + code,
    "analyzer": lambda code, gloss, key: "/settings/analysis/",
    "corpus": lambda code, gloss, key: READING + "#sentences-%s-%s" % (key, gloss),
    "translator": lambda code, gloss, key: READING + "#translators-%s-%s" % (code, gloss),
    "sentence": lambda code, gloss, key: "/settings/sentence-model/",
    "writing": lambda code, gloss, key: "/settings/sentence-model/",
}


def _plan_size(kind, key):
    try:
        import lookuppage
        got = lookuppage.known_plan(kind, key) or {}
        n = got.get("download")
        return int(n) if isinstance(n, (int, float)) and n >= 0 else None
    except Exception:                   # noqa: BLE001 -- a size is a courtesy
        return None


def _sentence(code):
    """The sentence model this pair would be given: the light one where it knows the language, else LaBSE."""
    try:
        import glossmodelsent
        if glossmodelsent.knows(code):
            rt = glossmodelsent.runtime_plan()
            size = glossmodelsent.download_size() + (rt or 0)
            return {"model": "light"}, size, "the light sentence model"
    except Exception:                   # noqa: BLE001
        pass
    try:
        import getsentmodel
        s = getsentmodel.sizes() or {}
        return {}, s.get("download"), "LaBSE"
    except Exception:                   # noqa: BLE001
        return {}, None, "LaBSE"


def _writing():
    try:
        import glossmodelwrite
        small = glossmodelwrite.SIZES.get("small") or {}
        return {"model": "writing", "size": "small"}, small.get("size"), small.get("name") or "the small writing model"
    except Exception:                   # noqa: BLE001
        return {"model": "writing", "size": "small"}, None, "the small writing model"


def _step(name, code, gloss, variety, have):
    key = "%s.%s" % (code, variety) if variety else code
    out = {"level": name, "adds": ADDS[name], "installed": name in have, "href": WHERE[name](code, gloss, key),
           "recommended": name in RECOMMENDED, "size": None, "install": None, "what": ""}
    if name == "dictionary":
        out["size"] = _plan_size("dict", key)
        out["install"] = {"post": "/lookup/api/getdict", "body": {"code": key}}
    elif name == "corpus":
        out["size"] = _plan_size("corpus", "%s-%s" % (key, gloss))
        out["install"] = {"post": "/lookup/api/getcorpus", "body": {"code": key, "gloss": gloss}}
    elif name == "translator":
        import translators
        if translators.can(code, gloss):
            out["size"] = _plan_size("model", "%s-%s" % (code, gloss))
            out["install"] = {"post": "/lookup/api/getmodel", "body": {"code": code, "gloss": gloss}}
        else:
            out["what"] = "no translator Parseh knows does this pair"
    elif name == "sentence":
        body, size, what = _sentence(code)
        out.update(size=size, what=what, install={"post": "/settings/api/sentence-model/get", "body": body})
    elif name == "writing":
        body, size, what = _writing()
        out.update(size=size, what=what, install={"post": "/settings/api/sentence-model/get", "body": body})
    elif name == "analyzer":
        out["what"] = "chosen on its own page" if not variety else "none is made for a variety"
    if out["installed"]:
        out["install"] = None
    return out


def pace_said(code, gloss, variety):
    """The time a page of a book takes on this computer, with what is installed now: measured and kept (glossjob's
    pace, per computer and per set of parts), or None where it was never measured with this set."""
    import glossjob
    got = glossjob.pace_kept(glossjob._signature(code, gloss, variety))
    if not got:
        return None
    seconds = got["s_per_word"] * PAGE_WORDS
    per = glossjob.write_cost(code, gloss)
    if per:
        seconds = max(seconds, per * PAGE_WORDS / 4.0)       # about four words a chunk
    return {"seconds": round(seconds, 1), "at": got["at"],
            "say": "A page of a book (about %d words): %s on this computer, with what is installed now."
                   % (PAGE_WORDS, glossjob.duration(seconds))}


def ladder(code, gloss, variety=None):
    """The whole answer for one pair -> {"pair", "code", "gloss", "variety", "say", "can", "steps", "needs",
    "needs_size", "needs_unknown", "pace", "measured", "measures", "way"}."""
    import glossjob
    inst = glossjob.installed(code, gloss, variety)
    have = set(inst["levels"])
    steps = [_step(n, code, gloss, variety, have) for n in STEPS]
    needs = [s["level"] for s in steps if s["recommended"] and not s["installed"] and s["install"]]
    sizes = [s["size"] for s in steps if s["level"] in needs]
    return {"pair": inst.get("pair"), "code": code, "gloss": gloss, "variety": variety, "say": inst["say"],
            "can": inst["can"], "steps": steps, "needs": needs,
            "needs_size": sum(x for x in sizes if x), "needs_unknown": sum(1 for x in sizes if not x),
            "pace": pace_said(code, gloss, variety) if inst["can"] else None,
            "measured": inst.get("measured") or "", "measures": inst.get("measures") or [], "way": inst.get("way")}


def pair_name(code, gloss, variety=None):
    """"Persian → English": the card's heading, said as glossjob.installed says it (a device has no installed())."""
    L, G = languages.get_or_default(code), languages.gloss_or_default(gloss)
    lname = getattr(L, "variety_name", None) if variety else None
    return "%s → %s" % (lname or L.name, G.name)


def parse_pair(s):
    """"fa-en", "ar.egy-en" -> (code, gloss, variety), or ValueError."""
    a, _, gloss = str(s or "").partition("-")
    code, _, variety = a.partition(".")
    L = languages.LANGS.get(code)
    if L is None or gloss not in languages.GLOSSES or gloss == code:
        raise ValueError("no such pair: %s" % s)
    if variety and not L.variety_of(variety):
        raise ValueError("no such variety: %s" % s)
    return code, gloss, variety or None
