# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A DECK NEEDS, IN ONE PLACE (a0.8.11; docs/words.md "What this deck needs"), a computer's only: the sentences, the
dictionary, English's material for a pair without English, the frequency list, the list of sounds, the pictures, and the two
parts chosen on a page of their own (the word analyzer, the sentence model), each here or not, with its size and its door.

`needs(state)` reads what the pair's page has already (wordspage.state): every part keeps its own rule of when it is offered.
`fetch(...)` is "Get everything": the parts of `get` the build does not get by itself (a build gets English's material, and
a thin pair's dictionary and frequency list), one after another, inside the build's own task: one bar, one Stop, and a
restart goes on with it.  The pictures come last, once the pack names them, as Settings' own job."""

CHOSEN = ("analyzer", "model")  # installed from a page of their own, never by "Get everything": each is a choice


def _plan(kind, key):
    import lookuppage
    return lookuppage.known_plan(kind, key) or {}


def needs(s, plan=_plan):
    """{"rows": [{"id", "have", "again": here but to be got again, "download": bytes or None, "door": (kind, key) the reading
    help fetches it with, or None}], "missing": how many are not here (the two that are a choice apart), "after": the part that comes first, "get": the ids "Get everything" gets, in its order,
    "download": what they come to, "unknown": how many of them have no size}."""
    code, gloss = s["code"], s["gloss"]
    rows = []

    def row(ident, have, door=None, again=False, size=None, **more):
        rows.append(dict({"id": ident, "have": bool(have), "again": bool(again), "download": size, "door": door}, **more))

    def size(kind, key, known=None):
        n = (known or {}).get("download")
        return n if n is not None else plan(kind, key).get("download")
    cs, dp, pp = s["corpus"], s.get("dict_plan") or {}, s.get("pack_plan") or {}
    import languages
    import lookup
    here = dp["have"] if "have" in dp else lookup.available(code)
    row("dictionary", here, ("dict", code), dp.get("again"), None if here and not dp.get("again") else size("dict", code, dp.get("plan")))
    row("sentences", cs.get("installed"), ("corpus", s["pair"]),
        cs.get("installed") and (cs.get("old") or cs.get("changed") or cs.get("new") or cs.get("older")
                                 or any(x.get("state") in ("could not be had", "cannot be had") for x in cs.get("collections") or ())),
        cut=bool(cs.get("cut_older")),        # here, and to be cut into words again where they are (lib/recut.py)
        after="" if here or languages.get_or_default(code).spaced else "dictionary",        # (cut into words by it: serve.py)
        size=None if cs.get("installed") else size("corpus", s["pair"], s.get("corpus_plan")))
    bridge = s.get("bridge_plan") or s.get("bridge_ahead") or {}
    for r in bridge.get("pieces") or ():
        if r["id"] in ("dictionary:" + code, "sentences:" + s["pair"]):
            continue                    # the pair's own, above
        row("english:" + r["id"], r["have"], ("dict", r["lang"]) if r["piece"] == "dictionary" else ("corpus", "-".join(r["pair"])),
            size=r.get("download"), name=r["name"], skip=r.get("skip") or "")
    f = s.get("freq") or {}
    if f.get("have") or f.get("available"):
        # "cut apart" (Chinese, Japanese): the list's words are not the dictionary's, and a build does not rank by it
        row("freq", f.get("have"), ("freq", code), size=(f.get("plan") or {}).get("download"), spare=pp.get("why") == "cut apart")
    for x in s.get("sound_lists") or ():
        row("sounds:" + x["key"], x.get("have"), ("sounds", x["key"]), size=x.get("download"), name=x["name"])
    pv, p = s.get("pictures") or {}, s.get("pack") or {}
    # (`spare`: the pack here names no pictogram, so there is nothing to get for it)
    row("pictures", s.get("pictograms") and not pv.get("missing"), None, s.get("pictograms") and pv.get("missing"),
        (pv.get("plan") or {}).get("download"), named=bool(pv.get("ids")), spare=not pv.get("ids") and p.get("state") in ("current", "behind"))
    an, sm = s.get("analysis") or {}, s.get("sentmodel") or {}
    if an.get("offered"):
        row("analyzer", an.get("have"), page=an.get("page"))
    if sm.get("knows"):
        row("model", sm.get("installed"), page=sm.get("page"))
    get = [r for r in rows if not r["have"] and r["id"] not in CHOSEN and not r.get("skip") and not r.get("spare")]
    known = [r["download"] for r in get if r["download"]]
    return {"rows": rows, "get": [r["id"] for r in get], "download": sum(known), "unknown": len(get) - len(known),
            "missing": sum(1 for r in rows if not r["have"] and r["id"] not in CHOSEN and not r.get("skip") and not r.get("spare"))}


def _free():
    import corpus
    import wordbridge
    return wordbridge._free(corpus.path_for("fa", "en"))


def fetch(s, say, progress=None, cancel=None, hold=None, build=None, free=_free, plan=_plan):
    """Get the parts of needs(s)["get"] a build does not get by itself -> {"fetched": [ids], "missing": {id: why}}.  A part
    that cannot be had is said and passed, as a build passes one; the sentences alone are needed, and their failure is the
    build's (RuntimeError).  A Stop (download.Cancelled) goes up."""
    import download
    import lookuppage
    import wordbridge
    had = needs(s, plan)

    def getter(kind, key):
        lookuppage.module_for(kind).build(*lookuppage.args_for(kind, key), say=lambda *_a: None, progress=progress, cancel=cancel)
    build = build or getter
    out, offline = {"fetched": [], "missing": {}}, False
    todo = [r for r in had["rows"] if r["id"] in had["get"] and r["door"] and not r["id"].startswith("english:")]
    for i, r in enumerate(todo, 1):
        kind, key = r["door"]
        why, name = "", NAMES.get(r["id"]) or r.get("name") or r["id"]
        peak, room = plan(kind, key).get("disk_peak"), free()
        if offline:
            why = wordbridge.NO_NETWORK
        elif peak and room is not None and room < peak:
            why = "too little disk: %s needed" % wordbridge.size_text(peak)
        else:
            if hold:
                hold(r["download"] or 0)
            say("Getting everything, %d of %d: %s%s" % (i, len(todo), name, " (%s)" % wordbridge.size_text(r["download"]) if r["download"] else ""))
            try:
                build(kind, key)
            except download.Cancelled:
                raise
            except (SystemExit, Exception) as e:                # noqa: BLE001 -- the pack is built without it
                why = wordbridge._why(e)
                offline = why == wordbridge.NO_NETWORK
        if not why:
            out["fetched"].append(r["id"])
        elif r["id"] == "sentences":
            raise RuntimeError("the sentences could not be got (%s), and the pack is made from them" % why)
        else:
            out["missing"][r["id"]] = why
    return out


NAMES = {"dictionary": "the dictionary", "sentences": "the sentences", "freq": "the frequency list"}
