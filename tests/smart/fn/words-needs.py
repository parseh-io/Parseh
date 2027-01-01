# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A DECK NEEDS (a0.8.11, lib/deckneeds.py): what is here and what is not, what "Get everything" gets and in what order,
what cannot be had is passed and said."""
from fn import test
import deckneeds
import download

MB = 1000000
SIZES = {("dict", "fa"): 90, ("corpus", "fa-it"): 20, ("dict", "ja"): 50, ("corpus", "ja-en"): 30, ("corpus", "fa-en"): 20}


def plan(kind, key):
    return {"download": SIZES.get((kind, key), 7) * MB, "disk_peak": 100 * MB}


def state(code="fa", gloss="en", **more):
    s = {"code": code, "gloss": gloss, "pair": "%s-%s" % (code, gloss), "corpus": {"installed": False}, "pack": {"state": "missing"}, "dict_plan": {"have": False},
         "freq": {"available": True, "plan": {"download": 1 * MB}}, "pack_plan": {}, "pictograms": False}
    return dict(s, **more)


def of(n):
    return {r["id"]: r for r in n["rows"]}


@test("needs: nothing here yet, and everything in the order it is got")
def _(t):
    n = deckneeds.needs(state(), plan)
    t.eq([n["get"], n["missing"], n["download"], n["unknown"]], [["dictionary", "sentences", "freq", "pictures"], 4, 111 * MB, 1], "the dictionary, the sentences, the list, and last the pictures, whose size is not known")
    t.eq([deckneeds.needs(state("ja"), plan)["rows"][1]["after"], of(n)["sentences"]["after"]], ["dictionary", ""], "Japanese's sentences are cut by its dictionary, which comes first; Persian's are not")
    t.eq("freq" in of(deckneeds.needs(state("ja", pack_plan={"why": "cut apart"}, freq={}), plan)), False, "no list for a language that has none")


@test("needs: all of it here, and the parts that are a choice")
def _(t):
    full = state(corpus={"installed": True}, dict_plan={"have": True}, freq={"have": True}, pictograms=True, pack={"state": "current"},
                 analysis={"offered": True, "have": False, "page": "/a/"}, sentmodel={"knows": True, "installed": False, "page": "/m/"})
    n = deckneeds.needs(full, plan)
    t.eq([n["get"], n["missing"], [r["id"] for r in n["rows"] if not r["have"]]], [[], 0, ["analyzer", "model"]], "nothing is missing: what is a choice is shown, and never got by itself")
    for why in ({"old": True}, {"changed": True}, {"new": [1]}, {"older": [1]}, {"collections": [{"state": "could not be had"}]}):
        t.eq(of(deckneeds.needs(dict(full, corpus=dict(why, installed=True)), plan))["sentences"]["again"], True, "sentences to be got again: %s" % list(why))
    t.eq(of(n)["sentences"]["again"], False, "and not otherwise")


@test("needs: English's material is a part each, and the pair's own are not said twice")
def _(t):
    pieces = [{"id": "sentences:fa-en", "piece": "sentences", "pair": ["fa", "en"], "have": True, "name": "a"},
              {"id": "dictionary:en", "piece": "dictionary", "lang": "en", "have": False, "name": "b", "download": 5 * MB},
              {"id": "sentences:en-it", "piece": "sentences", "pair": ["en", "it"], "have": False, "name": "c", "skip": "too few"}]
    n = deckneeds.needs(state("fa", "it", bridge_plan={"pieces": pieces}), plan)
    t.eq([of(n)["english:dictionary:en"]["door"], of(n)["english:sentences:fa-en"]["have"], [i for i in n["get"] if i.startswith("english:")]], [("dict", "en"), True, ["english:dictionary:en"]], "each with its door; what is not to be had is not asked for")
    t.eq("english:dictionary:fa" in of(deckneeds.needs(state("fa", "it", bridge_plan={"pieces": [dict(pieces[1], id="dictionary:fa", lang="fa")]}), plan)), False, "the dictionary of the pair's language is one part")


def fetch(s, fail={}, free=1000 * MB):
    got, said = [], []

    def build(kind, key):
        got.append((kind, key))
        if (kind, key) in fail:
            raise fail[(kind, key)]
    try:
        out = deckneeds.fetch(s, said.append, build=build, free=lambda: free, plan=plan)
    except Exception as e:
        out = "%s: %s" % (type(e).__name__, e)
    return got, out, said


@test("needs: everything is got one after another, and what cannot be had is passed and said")
def _(t):
    got, out, said = fetch(state())
    t.eq([got, out], [[("dict", "fa"), ("corpus", "fa-en"), ("freq", "fa")], {"fetched": ["dictionary", "sentences", "freq"], "missing": {}}], "each by its own getter")
    t.eq(said[0], "Getting everything, 1 of 3: the dictionary (90 MB)", "and said as it goes")
    got, out, _ = fetch(state(), {("dict", "fa"): ValueError("a page that is not there")})
    t.eq([len(got), out["missing"]], [3, {"dictionary": "it could not be fetched"}], "one fails: the others are still got")
    here = state(corpus={"installed": True})
    got, out, _ = fetch(here, {("dict", "fa"): SystemExit("could not download it")})
    t.eq([got, out["missing"]], [[("dict", "fa")], {"dictionary": "no network", "freq": "no network"}], "no network: the rest is not tried")
    t.eq(fetch(here, free=10 * MB)[1]["missing"]["dictionary"], "too little disk: 100 MB needed", "no room: nothing is fetched, and the reason is said")
    t.eq(fetch(state(), {("corpus", "fa-en"): SystemExit("could not download it")})[1], "RuntimeError: the sentences could not be got (no network), and the pack is made from them", "without the sentences there is no pack")
    t.has(fetch(state(), {("dict", "fa"): download.Cancelled()})[1], "Cancelled", "Stop stops it all")
