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

WHAT "INSTALL WHAT THIS PAIR NEEDS" INSTALLS comes from ONE place, the engine's own answer (glossquality.needs: the
default row measured for the pair, the parts of it not here, the server translators the joint line is short of, each
side's own dictionary), never from a list of this file's (a0.8.7, the coordinator's finding 1: a list of four here
installed the page's translator, left the pair on the old line, and then said it was all there).  Of what is missing,
the button installs every part that needs no choice of the person's, each through its own door; a part chosen on its
own page (CHOICE: the analyzer) is a named step with a link to that page.  THE WRITING MODEL HAS ITS OWN BUTTON, on
its step (a0.8.8): no pair's measured way uses it, and it makes glossing slower, so "what this pair needs" never brings
it in unasked; its step says its two parts (the model's file, the program it runs in) and one press installs both.  "Everything this pair
needs is installed" is said only where needs() says the pair runs the line its row was measured on (`complete`);
elsewhere the card says which line it runs (glossing.line_for) and what is missing."""
import languages

STEPS = ("dictionary", "analyzer", "corpus", "translator", "sentence", "writing")
CHOICE = ("analyzer", "writing")      # never installed by the card's button: the analyzer is chosen on its own page,
                                      # the writing model has a button of its own on its step
PAGE_WORDS = 250                        # "a page of a book": the words the time is said for

ADDS = {
    "dictionary": "the meaning of every word, from a dictionary: without it Parseh glosses nothing",
    "analyzer": "word forms: an ending or a prefix read back to the word the dictionary has",
    "corpus": "sentences people translated: how a word was translated in context",
    "translator": "the whole sentence translated, and the meaning that fits it",
    "sentence": "a sentence model: the meaning that fits the sentence, where a word has several",
    "similar": "a second sentence model, which chooses between the two translations where they differ",
    "writing": "a small language model that makes a phrase read naturally where the parts above hesitate; optional, "
               "and slow: seconds more a sentence",
}

READING = "/settings/reading-help/"
WHERE = {
    "dictionary": lambda code, gloss, key: READING + "#lang-" + code,
    "analyzer": lambda code, gloss, key: "/settings/analysis/",
    "corpus": lambda code, gloss, key: READING + "#sentences-%s-%s" % (key, gloss),
    "translator": lambda code, gloss, key: READING + "#translators-%s-%s" % (code, gloss),
    "sentence": lambda code, gloss, key: "/settings/sentence-model/",
    "similar": lambda code, gloss, key: "/settings/sentence-model/",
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


def _labse():
    """LaBSE as the Sentence model page installs it -> (size, why this computer cannot run it, or "")."""
    try:
        import getsentmodel
        return (getsentmodel.sizes() or {}).get("download"), getsentmodel.cannot_run() or ""
    except Exception:                   # noqa: BLE001
        return None, ""


def _writing(where=None):
    """The writing model's step (glossmodelwriteget.step), said in plain words: its two parts, which are here, and what
    one press does -> {"parts": [{"name", "here", "say"}], "press": sentence, "busy", "failed", "log", "stop",
    "size", "install", "what"}.  `where`: whose browser asks (lib/network.py), None for this computer's own."""
    import download
    import glossmodelwriteget
    st = glossmodelwriteget.step()
    prog, f, job = st["program"], st["file"], st["job"]
    text = download.size_text
    here = "here already (%s)"
    parts = [{"name": "The model", "here": f["here"], "say": "a file, %s: %s" % (f["name"], (
                  here % text(f["size"])) if f["here"] else "not here yet, %s to fetch" % text(f["left"]))},
             {"name": "The program it runs in", "here": prog["here"], "say": "llama.cpp: %s" % (
                  here % text(prog["on_disk"]) if prog["here"]
                  else "not here yet, about %s to fetch" % text(prog["plan"]["download"]))}]
    out = {"parts": parts, "size": st["download"], "what": "", "install": None, "press": "", "busy": None, "failed": "",
           "log": False, "stop": None}
    if job["state"] == "running":
        out["busy"] = {"now": job["now"] or "Starting", "done": job["done"] or 0, "total": job["total"] or 0}
        out["stop"] = {"post": "/settings/api/sentence-model/stop", "body": {"model": "writing"}}
        return out
    if job["state"] == "failed":
        out["failed"] = job["error"] or "It could not be installed."
        out["log"] = job["failed_at"] == "program" and prog["log"]
    elif job["state"] == "stopped" and not st["ready"]:
        out["what"] = job.get("said") or "Stopped."
    if st["ready"]:
        return out
    if not prog["here"]:
        if prog["cannot"]:
            out["what"], out["link"] = prog["cannot"], prog["link"]
            return out
        if not may_install_program(prog, where):
            out["what"] = ("Its program has to be built from its source there, so it is installed at the computer Parseh "
                           "runs on: open this page there.")
            return out
    out["install"] = {"post": "/settings/api/sentence-model/get", "body": st["body"]}
    does = []
    if not prog["here"]:
        plan = prog["plan"]
        does.append("the program is fetched from %s%s" % (
            plan["from"], " and built on this computer: %s" % plan["time"] if plan["road"] == "build" else ""))
    if not f["here"]:
        does.append("the model is fetched from Hugging Face")
    if not st["body"].get("program"):
        does.append("Parseh tries the model on questions it knows the answers of: some minutes")
    order = ("First", "Then", "Last")
    out["press"] = "One press does it all. " + " ".join(
        "%s, %s." % (order[i] if i < len(does) - 1 else "Last", d) for i, d in enumerate(does)) if len(does) > 1 else \
        "%s%s." % (does[0][:1].upper(), does[0][1:])
    if not prog["here"] and prog["plan"]["because"]:
        out["press"] = prog["plan"]["because"] + " So it is built from its source here. " + out["press"]
    out["button"] = "Install both" if not prog["here"] and not f["here"] else \
        "Install its program" if not prog["here"] else "Install"
    return out


def _writing_idle(code, gloss, sentences):
    """Why an installed writing model does nothing for this pair, and what to do about it; "" where it does something.
    Parseh lets it do only what it got right on this computer, so "installed" alone would say too much."""
    import glossmodel
    if glossmodel.earned_jobs(code, gloss):
        return ""
    if not sentences:
        return ("It does nothing for this pair yet: Parseh tries it on sentences people translated, and none are here. "
                "Install “Translated sentences” above, then press “Ask it again” in Settings → Models.")
    if not ((glossmodel.writing_record() or {}).get("earned") or {}).get(glossmodel._base(code)):
        return ("It does nothing for this pair yet: Parseh has not tried it on this language. Press “Ask it again” in "
                "Settings → Models.")
    return "It does nothing for this pair: it was tried here, and was not right often enough to be used."


def may_install_program(prog, where=None):
    """May a browser at `where` start the program's install: ready-made files, whoever may fetch a model; a build
    from source, the computer alone (lib/settingspage.py)."""
    import network
    import settingspage
    key = "glossmodel.build" if (prog.get("plan") or {}).get("road") == "build" else "sentmodel.get"
    return settingspage.may(key, network.SELF if where is None else where)


def _translators(code, gloss, t):
    """The translators' step, from needs' `translators`: the ones the pair's glossing reads, each by name with whether
    it is here, and one press for the ones missing (a0.8.10; the owner: "the fact that one needs to install both … is
    not clear enough").  Until then one of two read "installed", and its button got the first translator Parseh knows,
    which runs inside the reader and no glossing reads."""
    here, fetch = list(t.get("have") or []), list(t.get("fetch") or [])
    if not here and not fetch:
        return {"installed": False, "what": "" if t.get("providers") else "no translator Parseh knows for glossing does this pair"}
    out = {"installed": not fetch, "two": [], "some": bool(here) and bool(fetch), "what": "", "install": None}
    sizes = []
    for pid in here + fetch:
        name, size = _translator_said(code, gloss, pid)
        if pid in fetch:
            sizes.append(size)
        out["two"].append({"name": name, "here": pid in here, "say": "here" if pid in here else "not here yet" + (
            ", %s to fetch" % _size_text(size) if size else "")})
    if len(here) + len(fetch) > 1:
        out["adds"] = "the whole sentence translated, and each chunk's meaning taken from it. " + (
            "Both are used, each checking the other: not one or the other" if len(here) + len(fetch) == 2 else
            "All are used, each checking the others")
    if fetch:
        body = lambda pid: {"post": "/lookup/api/getmodel",                 # noqa: E731
                            "body": {"code": code, "gloss": gloss, "provider": pid}}
        out.update(install=body(fetch[0]), installs=[body(p) for p in fetch], size=sum(sizes) if all(sizes) else None,
                   button="Install both" if len(fetch) == 2 else "Install the other" if here else "Install")
    return out


def _size_text(n):
    import download                     # as the page says a size (glossladder.js MB): 1.5 GB, never 1530 MB
    return "%s GB" % (round(n / 1e8) / 10) if n >= 1e9 else download.size_text(n)


def _step(name, code, gloss, variety, have, where=None, needs=None):
    key = "%s.%s" % (code, variety) if variety else code
    out = {"level": name, "adds": ADDS[name], "installed": name in have, "href": WHERE[name](code, gloss, key),
           "size": None, "install": None, "what": ""}
    if name == "dictionary":
        out["size"] = _plan_size("dict", key)
        out["install"] = {"post": "/lookup/api/getdict", "body": {"code": key}}
    elif name == "corpus":
        out["size"] = _plan_size("corpus", "%s-%s" % (key, gloss))
        out["install"] = {"post": "/lookup/api/getcorpus", "body": {"code": key, "gloss": gloss}}
    elif name == "translator":
        out.update(_translators(code, gloss, needs or {}))
    elif name == "sentence":
        body, size, what = _sentence(code)
        out.update(size=size, what=what, install={"post": "/settings/api/sentence-model/get", "body": body})
    elif name == "similar":
        size, why = _labse()
        out.update(size=size, what=why or "LaBSE",
                   install=None if why else {"post": "/settings/api/sentence-model/get", "body": {}})
    elif name == "writing":
        out.update(_writing(where))
        if out["installed"] and not out["busy"] and not out["failed"]:
            out["what"] = _writing_idle(code, gloss, "corpus" in have)
        elif out["press"] and "corpus" not in have:
            out["press"] += (" Install “Translated sentences” above first: they are what Parseh tries it on, and without "
                             "them it does nothing for this pair yet.")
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


def _own_sources(code):
    """The own dictionaries a language declares and has not (lib/languages.json, the getown door's body each)."""
    try:
        import owndict
        here = {x.get("key") for x in owndict.installed_sources(code)}
        return [x for x in owndict._all(code) if x.get("format") != "bilingual" and x.get("key") not in here]
    except Exception:                   # noqa: BLE001
        return []


def wanted(code, gloss, variety, have, steps):
    """What the pair needs, from glossquality.needs alone (core's contract, a7b66e17), as the card draws and installs
    it -> {"get": [{"level", "label", "size", "install"}...] (the button's, in order, the dictionary first), "choose":
    [steps chosen on their own page], "cannot": [a step this computer cannot run, `what` says why], "short": server translators the measured way wants that no install here gives
    (`reachable` false), "complete" (needs' own: measured and ready -- the only state the card says all is here),
    "has_row" (needs' measured: a default row exists for the pair), "runs": "joint" | "old" (needs' runs.line) | "none" (no dictionary: nothing is glossed), "aim": the
    row aimed at, in words}."""
    import glossquality
    n = glossquality.needs(code, gloss, variety, sorted(have))
    by = {s["level"]: s for s in steps}
    get, choose = [], []
    for p in n.get("parts") or []:
        part = p["part"]
        if p.get("have"):
            continue
        s = by.get(part)
        if p.get("choice"):
            choose.append({"level": part, "href": s["href"] if s else "", "what": s["what"] if s else ""})
        elif part != "translator" and s and s.get("install"):
            get.append({"level": part, "label": NAMES.get(part, part), "size": s["size"], "install": s["install"]})
    # LaBSE, which the pair's joint line asks beside the part "sentence" (the light model meets that one): its own step
    # and its own install, unless the part "sentence" is LaBSE itself here
    sim, cannot = by.get("similar"), []
    if sim and not sim["installed"]:
        if not sim["install"]:
            cannot.append({"level": "similar", "href": sim["href"], "what": sim["what"]})
        elif sim["install"] not in [g["install"] for g in get]:
            get.append({"level": "similar", "label": NAMES["similar"], "size": sim["size"], "install": sim["install"]})
    # THE SERVER TRANSLATORS TO GET, BY NAME (needs' translators.fetch, in its order, as many as are short): one
    # getmodel each; their names and sizes are the translators' own rows.  Never counted any other way.
    t = n.get("translators") or {}
    fetch = list(t.get("fetch") or [])        # on the old line too, where the row names a translator (core 78a44f4e)
    for pid in fetch:
        name, size = _translator_said(code, gloss, pid)
        get.append({"level": "translator", "label": "the translator %s" % name, "size": size, "provider": pid,
                    "install": {"post": "/lookup/api/getmodel", "body": {"code": code, "gloss": gloss, "provider": pid}}})
    short = 0 if t.get("reachable", True) else max(0, int(t.get("want") or 0) - len(t.get("have") or []) - len(fetch))
    for c in n.get("own_dictionaries") or []:
        for src in _own_sources(c):
            get.append({"level": "own", "label": "the own dictionary %s" % (src.get("name") or src.get("key")),
                        "size": src.get("size") if isinstance(src.get("size"), (int, float)) else None,
                        "install": {"post": "/lookup/api/getown", "body": {"code": c, "key": src.get("key")}}})
    get.sort(key=lambda g: g["level"] != "dictionary")
    # how the pair is glossed NOW (needs' runs.line), from what is installed now: with no dictionary, not at all
    runs = (n.get("runs") or {}).get("line") or "old"
    if "dictionary" not in have:
        runs = "none"
    return {"get": get, "choose": choose, "cannot": cannot, "short": short, "want": int(t.get("want") or 0),
            "complete": bool(n.get("complete")), "has_row": bool(n.get("measured")), "runs": runs, "readers": int((n.get("runs") or {}).get("translators") or 0),
            "aim": glossquality.said(n.get("row"), NAMES) if n.get("row") else "", "aim_line": n.get("line") or ""}


def _translator_said(code, gloss, pid):
    """A server translator's name and its download's size for the pair (lib/translators.py's own rows), or its id."""
    try:
        import translators
        a = languages_code(code)
        p = translators.get(pid)
        name = (p.PROVIDER.get("name") if p else None) or pid
        size = next((r.get("size") for r in translators.rows(a, gloss) if r.get("provider") == pid), None)
        # not here yet: what fetching it takes, as its own row on this page says it (a total of 417 MB "in all, and 2
        # more" stood over rows of 540 MB and 1.5 GB)
        size = size or _plan_size("model", "%s-%s~%s" % (a, gloss, pid))
        return name, size if isinstance(size, (int, float)) and size else None
    except Exception:                   # noqa: BLE001
        return pid, None


def languages_code(code):
    import languages
    return languages.get_or_default(code).code.split(".")[0]


NAMES = {"dictionary": "a dictionary", "analyzer": "the analyzer", "corpus": "sentences people translated",
         "translator": "a translator", "sentence": "the sentence model", "similar": "the second sentence model (LaBSE)", "writing": "a writing model"}


def ladder(code, gloss, variety=None, where=None):
    """The whole answer for one pair -> {"pair", "code", "gloss", "variety", "say", "can", "steps", "get", "choose",
    "short", "complete", "runs", "aim", "needs_size", "needs_unknown", "pace", "measured", "measures", "way"}."""
    import glossjob
    inst = glossjob.installed(code, gloss, variety)
    have = set(inst["levels"])
    import glossquality
    needs = glossquality.needs(code, gloss, variety, sorted(have))
    steps = [_step(n, code, gloss, variety, have, where, needs.get("translators")) for n in STEPS]
    sim = needs.get("similar") or {}
    if sim.get("want"):                 # a step only of the pairs read with it, after the part "sentence"
        steps.insert(STEPS.index("sentence") + 1,
                     _step("similar", code, gloss, variety, have | ({"similar"} if sim.get("have") else set())))
    w = wanted(code, gloss, variety, have, steps)
    sizes = [g["size"] for g in w["get"]]
    return dict(w, **{"pair": inst.get("pair"), "code": code, "gloss": gloss, "variety": variety, "say": inst["say"],
            "can": inst["can"], "steps": steps,
            "needs_size": sum(x for x in sizes if x), "needs_unknown": sum(1 for x in sizes if not x),
            "pace": pace_said(code, gloss, variety) if inst["can"] else None,
            "measured": inst.get("measured") or "", "measures": inst.get("measures") or [], "way": inst.get("way")})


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
