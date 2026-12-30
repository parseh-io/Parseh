# SPDX-License-Identifier: GPL-3.0-or-later
"""Glosses written by Parseh itself, as a job (lib/glossjob.py, docs/glossing.md "I. The pages"), on copies of the Persian
fixture book and video.  What glosses is a stand-in (glossing.gloss_units: a made-up gloss for each chunk to do, two
seconds a sentence of the clock); the landing, the record, the stop and the going on are Parseh's own."""
import json
import os
import shutil
import sys
import time
import types

from fn import test

SECONDS = 2
AS_IT_WAS = {}


def door(t):
    """Every stand-in of the test before put back (the tests of a file share a process), and the tree's door."""
    import glossing
    import glossjob
    import glosslevels
    import glossquality
    for m in (glossing, glossjob, glosslevels, glossquality):
        AS_IT_WAS.setdefault(m, dict(m.__dict__))
        m.__dict__.update(AS_IT_WAS[m])
    t.door()
    glossjob.PACE_STORE = str(t.tmp / "config" / "glosspace.json")
    glossjob._PACE.clear()


class Seam:
    """`during(n)`: called while the n-th sentence, counted from 1, is being glossed; `short`: the sentence whose last chunk
    is left with no meaning."""
    def __init__(self):
        self.batches, self.times, self.n, self.during, self.short = [], {}, 0, None, None

    keys = property(lambda self: [k for b in self.batches for k in b])

    def __call__(self, code, gloss, units, variety=None, context=None, say=None, cancel=None, levels=None):
        out = []
        self.batches.append([u["key"] for u in units])
        for u in units:
            if cancel and cancel():
                break
            self.n += 1
            if self.during:
                self.during(self.n)
            time.sleep(SECONDS)
            self.times[u["key"]] = self.times.get(u["key"], 0) + 1
            chunks = []
            for c in u["chunks"]:
                d = {"j": c["j"], "fa": c["fa"]}
                if c["todo"]:
                    d.update(tr="t", voc="", en="e-%s-%d#%d" % (u["key"], c["j"], self.times[u["key"]]),
                             evidence={"v": 1, "level": ["dictionary"], "words": [0], "en": {"from": "composed"}, "weak": True})
                chunks.append(d)
            if u["key"] == self.short:
                [c for c in chunks if "en" in c][-1]["en"] = ""
            out.append({"key": u["key"], "address": u["address"], "chunks": chunks,
                        "words": [{"span": [0, 1], "lemma": "x", "voc": "\\dw{x}{x} x", "how": "the first sense"}]})
            if say:
                say(len(out), len(units))
        return out


class Stand:
    """A book with its first sentences blank (or as it is: blank=False), or a video with two captions blank."""
    def __init__(self, t, surface="book", blank=True):
        door(t)
        import annwrite
        import glossing
        import glossjob
        import glossland
        import tasks
        import test_glossregion as R
        import texwrite
        self.J, self.L, self.T, self.R, self.surface = glossjob, glossland, tasks, R, surface
        self.seam = glossing.gloss_units = Seam()
        glossjob.installed = lambda code, gloss, variety=None: {"can": True, "say": "dictionaries"}
        glossjob.BATCH, self.rebuilt = 2, []
        glossjob.REBUILD = lambda d: self.rebuilt.append(d) or {"ok": True}
        where = ("books", "persian", "mini-fa") if surface == "book" else ("videos", "persian", "fA6bK2mQ8sT")
        self.d = str(t.tmp / where[-1])
        shutil.copytree(os.path.join(R.FIX, *where), self.d, ignore=shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc"))
        empty = {f: "" for f in R.GLOSS}
        if surface == "video":
            self.last = len(annwrite.read(self.d)["segments"]) - 1
            for u in self.units()[:2]:
                for c in u["chunks"]:
                    annwrite.edit_chunk(self.d, u["address"]["i"], c["j"], empty)
        else:
            tex = os.path.join(self.d, "ch1.tex")
            chunks = texwrite.read_chunks(tex)
            self.last = 25                              # the first sentences, to the end of one: a few landings
            for k, r in enumerate(chunks[:self.last + 1]):
                if blank and r["macro"] != "chp":
                    texwrite.edit_chunk(tex, k, {f: "" for f in R.GLOSS if f in r["fields"]})

    def units(self, mode="fill", last=None):
        return self.L.region(self.surface, self.d, 0, self.last if last is None else last, mode)

    def blank(self):
        return [u["key"] for u in self.units() if any(c["todo"] for c in u["chunks"])]

    def start(self, mode="fill", last=None):
        return self.J.start(self.surface, self.d, 0, self.last if last is None else last, mode)

    def ended(self, tid):
        while self.T.get(tid)["state"] in self.T.LIVE:
            time.sleep(1)
        return self.T.get(tid)

    def record(self):
        return self.J.read_record(self.d)


@test("a book is glossed")
def _(t):
    s = Stand(t)
    units = s.units()
    tid = s.start()
    r = s.ended(tid)
    t.eq((r["state"], r["done"], r["total"]), ("done", len(units), len(units)), "it ends done, every sentence counted")
    t.eq(s.blank(), [], "every chunk is glossed")
    u = s.units("regloss")[0]
    t.eq(u["chunks"][0]["vals"]["en"], "e-%s-0#1" % u["key"], "what was written stands in the book's own file")
    t.eq(r["landed"]["filled"], sum(len(x["chunks"]) for x in units), "the job says how many it filled")
    t.ok(s.rebuilt, "the reader is built again")
    t.eq(max(map(len, s.seam.batches)), 2, "they land a few sentences at a time, never all at the end")
    rec, at = s.record(), "%s#0" % u["key"]
    t.eq((rec["v"], rec["chapters"]["ch1"]["by"], "level" in rec["chapters"]["ch1"]), (1, "parseh", True), "the record says Parseh wrote the chapter, and with what")
    t.eq((rec["chunks"][at]["fa"], rec["chunks"][at]["evidence"]["v"]), (u["chunks"][0]["fa"], 1), "and each chunk's words and evidence")
    t.eq("voc" in rec["chunks"][at]["words"][0], False, "a word is kept without what is read anew from the dictionaries")
    v = s.J.state("book", s.d)
    t.eq((v["id"], v["offers"], v["left_s"]), (tid, ["close"], None), "the page is offered to close it, with no time left said")
    t.ok(v["chunks"], "and given what was written, to draw it")


@test("a sentence Parseh could not finish")
def _(t):
    s = Stand(t)
    bad = s.seam.short = next(u["key"] for u in s.units() if len(u["chunks"]) >= 2)
    r = s.ended(s.start())
    t.eq(s.blank(), [bad], "it is the only one left to do")
    left = next(u for u in s.units() if u["key"] == bad)
    t.all(left["chunks"], lambda c: c["todo"], "and it is left whole: no chunk of it is written")
    t.has(json.dumps(r["lists"]["dropped"]), re_(bad), "the job names it, and says it is left whole")


def re_(key):
    import re
    return re.compile(re.escape(key) + ".*the sentence is left whole")


@test("a sentence is held back for what its language needs")
def _(t):
    door(t)
    import glossjob
    need = {c: ["en"] for c in ("it", "fr", "es", "de", "ca", "tr")}
    need.update({c: ["tr", "en"] for c in ("fa", "ar", "hi", "zh")}, ja=["kana", "tr", "en"])
    full = {"kana": "k", "tr": "t", "en": "e"}
    for c, fields in need.items():
        held = [f for f in full if glossjob._whole(c, [{"key": "1", "chunks": [dict(full, j=0, fa="x", **{f: ""})]}])[1]]
        t.eq(held, fields, "%s: a chunk without one of these holds its sentence back" % c)
        t.eq(len(glossjob._whole(c, [{"key": "1", "chunks": [dict({f: full[f] for f in fields}, j=0, fa="x")]}])[0]), 1, "%s: with them it is written" % c)


@test("how long it will take")
def _(t):
    s = Stand(t)
    units = s.units()
    words = lambda us: sum(len(c["fa"].split()) for u in us for c in u["chunks"])
    e = s.J.estimate("book", s.d, 0, s.last)
    k = min(len(units), s.J.PROBE_MOST)
    t.eq((e["basis"], e["timed"], e["sentences"]), ("measured", k, len(units)), "the first sentences are timed, for all of them")
    t.near(e["seconds"], SECONDS * (k - 1) / words(units[1:k]) * words(units), 0.2, "the seconds are those of the sentences timed, by their words")
    t.has(e["say"], "on this computer, with what is installed (timed on its first sentence", "it is said, with where and how it was measured")
    t.eq((len(s.blank()), os.path.exists(s.d + "/glossing.json")), (len(units), False), "an estimate writes nothing")
    n = s.seam.n
    again = s.J.estimate("book", s.d, 0, s.last)
    t.eq((again["basis"], s.seam.n), ("earlier", n), "asked again, nothing is timed again")
    t.has(again["say"], "(as the last stretch went)", "and it says so")
    s.J.write_cost = lambda _c, _g: 30.0
    t.near(s.J.estimate("book", s.d, 0, s.last)["seconds"], 30.0 * sum(len(u["chunks"]) for u in units), 0.2, "with a writing model it is no less than the model's own seconds a chunk")
    J = s.J
    t.eq([J.duration(x) for x in (20, 70, 600, 3600 + 25 * 60, 7200)],
         ["less than a minute", "about a minute", "about 10 minutes", "about 1 hour 30 minutes", "about 2 hours"], "a time is said as a person says it")


@test("the time left of a job that runs")
def _(t):
    s = Stand(t)
    n = len(s.units())
    tid = s.start()
    t.clock.move(SECONDS * 2 + 1)
    v = s.J.state("book", s.d)
    t.eq((v["state"], v["done"], v["offers"]), ("running", 2, ["stop"]), "after the first two sentences it runs still, and can be stopped")
    t.eq(v["pace_from"], "this job", "the time left is by this job's own pace")
    t.ok(0 < v["left_s"] and v["left_say"].endswith(" left"), "and is said", [v["left_s"], v["left_say"]])
    t.eq((s.ended(tid)["total"], s.blank()), (n, []), "it goes on to its end")


@test("nothing to gloss")
def _(t):
    s = Stand(t, blank=False)
    r = s.ended(s.start(last=3))
    t.eq((r["state"], r["line"]), ("done", "Nothing here needs glossing"), "it is said")
    t.eq((s.seam.n, os.path.exists(s.d + "/glossing.json")), (0, False), "and nothing is glossed or written")


@test("a job closed brings back no older one")
def _(t):
    s = Stand(t, blank=False)
    s.ended(s.start(last=3))
    t.clock.move(60)
    tid = s.start(last=3)
    s.ended(tid)
    t.eq(s.J.state("book", s.d)["id"], tid, "the newest is the one shown")
    s.J.act(tid, "close")
    t.eq(s.J.state("book", s.d), None, "closed, no job is shown")


@test("stopped in the middle, and gone on with")
def _(t):
    s = Stand(t)
    keys = [u["key"] for u in s.units()]
    tid = s.start()
    t.clock.move(SECONDS * 2 + 1)                       # the third sentence, the first of its two, is being glossed
    t.eq(s.J.act(tid, "stop"), (200, {"ok": True}), "Stop is taken")
    r = s.ended(tid)
    t.eq((r["state"], s.J.view(r)["offers"]), ("stopped", ["go-on", "close"]), "it stops, and can go on or be closed")
    now = s.units()
    t.eq([u["key"] for u in now if not any(c["todo"] for c in u["chunks"])], keys[:3], "the sentence being glossed is finished and written, and no other")
    t.eq([u["key"] for u in now if any(c["todo"] for c in u["chunks"]) and not all(c["todo"] for c in u["chunks"])], [], "no sentence is half written")
    before = len(s.seam.keys)
    s.J.act(tid, "go-on")
    r = s.ended(tid)
    t.eq((r["state"], r["total"], s.blank()), ("done", len(keys), []), "Go on does the rest, counted as it started")
    t.eq(s.seam.keys[before:], keys[3:], "and only the rest: nothing is glossed twice")


@test("one job at a time")
def _(t):
    s = Stand(t)
    tid = s.start()
    t.clock.move(1)
    try:
        s.start()
        said = "it was started"
    except s.J.Refused as e:
        said = str(e)
    t.eq(said, "Parseh is already glossing this book: stop that first", "a second one on the same book is refused, and says why")
    s.ended(tid)
    t.eq(s.J.act(tid, "confirm")[0], 409, "Replace is refused where nothing waits for it")


@test("glossed again: it asks first")
def _(t):
    s = Stand(t, blank=False)
    before = s.R.snap(s.d)
    tid = s.start("regloss", last=5)
    r = s.ended(tid)
    t.eq((r["state"], r["offer"], s.J.view(r)["offers"]), ("stopped", "confirm", ["confirm", "close"]), "it stops to ask")
    t.ok(r["replace"] > 0 and r["line"].startswith("%d glosses already written would be replaced" % r["replace"]), "and says how many glosses it would replace", r["line"])
    t.ok(s.R.snap(s.d) == before, "nothing is written before the answer")
    n = s.seam.n
    s.J.act(tid, "confirm")
    d = s.ended(tid)
    t.eq((d["state"], d["landed"]["replaced"], s.seam.n), ("done", r["replace"], n), "confirmed, that many are replaced by what was glossed already")
    u = s.units("regloss", last=5)[0]
    t.eq(u["chunks"][0]["vals"]["en"], "e-%s-0#1" % u["key"], "the new gloss stands in the book")


@test("a video is glossed")
def _(t):
    s = Stand(t, "video")
    keys = s.blank()
    r = s.ended(s.start())
    t.eq((r["state"], r["total"], s.blank()), ("done", 2, []), "its two blank captions are glossed")
    t.eq([s.record()["captions"][str(k)]["by"] for k in keys], ["parseh"] * 2, "the record says it, caption by caption")
    t.eq(sorted(s.J.state("video", s.d)["segments"]), sorted(map(str, keys)), "the player is given those captions to draw")
    t.eq(s.rebuilt, [], "there is no reader to build")


@test("an outside AI's gloss over Parseh's")
def _(t):
    s = Stand(t)
    s.ended(s.start())
    before = s.units("regloss")
    k = before[0]["key"]
    s.L.land("book", s.d, 0, s.last, [dict(before[0]["address"], chunks=[{"fa": c["fa"], "tr": "llm", "en": "llm"} for c in before[0]["chunks"]])], mode="regloss", confirm=True)
    s.J.record_llm("book", s.d, before, s.units("regloss"))
    rec = s.record()
    t.eq((rec["chapters"]["ch1"]["by"], rec["chapters"]["ch1"]["ways"]["parseh"] > 0), ("llm", True), "the chapter says both wrote in it, the AI last")
    t.eq(["%s#0" % x in rec["chunks"] for x in (k, before[1]["key"])], [False, True], "Parseh's evidence goes with the chunk written over, and stays with the others")


# ---------------------------------------------------------------- what the option says it will use
@test("the models in words")
def _(t):
    door(t)
    import glossjob as J
    earned = []
    J._write_jobs = lambda _c, _g: earned
    t.eq([J._sentence_words({"name": "multilingual MPNet", "kind": "light"}), J._sentence_words({"name": "LaBSE", "kind": "labse"})],
         ["a light sentence model (multilingual MPNet)", "a sentence model (LaBSE)"], "a sentence model by its kind and name")
    phi = {"name": "Phi-4-mini", "size": "large", "jobs": ["pick", "smooth"], "glosses": ["it"]}
    t.eq(J._writing_words({"name": "Qwen3 0.6B", "size": "small", "jobs": [], "glosses": []}, "fa", "en"),
         "a writing model (Qwen3 0.6B, small), which is not asked for Persian: it earned none of its questions here", "a writing model that earned nothing says it is not asked")
    t.eq([J._writing_words(phi, "es", g) for g in ("en", "it")],
         ["a writing model (Phi-4-mini, large), asked for picking a meaning", "a writing model (Phi-4-mini, large), asked for picking a meaning and smoothing the phrase"],
         "smoothing is said only for the languages it smooths")
    said = []
    for earned in (["write"], ["write", "write_alone"]):
        said.append(J._writing_words({"name": "Phi-4-mini", "size": "large", "jobs": [], "glosses": []}, "fa", "en").split("asked for ")[1])
    t.eq(said, ["writing a chunk's gloss from the translation", "writing a chunk's gloss, with or without a translation"], "writing a chunk is said, with a translation or without")


@test("a dictionary the measure was made with and that is missing")
def _(t):
    door(t)
    import glossjob as J
    import glosslevels
    import glossquality as Q
    glosslevels.installed = lambda _c, _g, _v=None: types.SimpleNamespace(names=lambda: ["dictionary", "translator"], as_json=lambda: {"dictionary": {"bilingual": True}})
    J._counts_line = lambda _c, _g: ""

    def said(pair, missing, measured=True):
        f = t.tmp / ("%s-%d-%d.json" % (pair, len(missing), measured))
        f.write_text(json.dumps({"v": 1, "rows": [{"pair": pair, "parts": ["dictionary", "translator"], "set": "s", "chunks": 60, "right": 40,
                                                   "usable": 10, "wrong": 10, "default": True}] if measured else []}))
        Q.FILE, Q.own_missing = str(f), lambda _c, _g: missing
        Q._CACHE.clear()
        return J.installed(*pair.split("-"))
    r = said("en-fr", ["fr"])
    t.eq(r["say"], "For English → French Parseh has dictionaries (bilingual) and a translator. Not installed: the French dictionary in French, the word analyzer, translated "
         "sentences (a corpus or a Words pack), a sentence model and a writing model. What was measured was measured with the French dictionary in French.",
         "the sentence names it first among what is missing, and says the measure was made with it")
    t.eq(r["own_missing"], [{"code": "fr", "name": "the French dictionary in French", "href": "/settings/reading-help/#lang-fr"}], "with the door it is fetched at")
    t.eq((bool(r["measured"]), r["way"]), (False, "llm"), "until then no measure is claimed, and an outside AI is offered first")
    r = said("fa-fr", ["fa", "fr"])
    t.has(r["say"], "Not installed: the Persian dictionary in Persian, the French dictionary in French, the word analyzer", "two missing are both named")
    t.has(r["say"], "measured with the Persian dictionary in Persian and the French dictionary in French.", "and both said of the measure")
    r = said("fa-en", ["fa"], measured=False)
    t.has(r["say"], "Not installed: the Persian dictionary in Persian,", "a pair never measured names it all the same")
    t.lacks(r["say"], "measured", "and says nothing of a measure")
    r = said("en-fr", [])
    t.eq((r["own_missing"], "What was measured" in r["say"], r["way"]), ([], False, "own"), "none missing: nothing is said, and Parseh is offered first")


# ---------------------------------------------------------------- what is kept
@test("where the pace is kept")
def _(t):
    door(t)
    import glossjob
    import prefs
    prefs.STORE, glossjob.PACE_STORE = str(t.tmp / "elsewhere" / "prefs.json"), None
    t.eq(glossjob._pace_file(), str(t.tmp / "elsewhere" / "glosspace.json"), "beside the settings, wherever they are")
    glossjob.PACE_STORE = "/else/pace.json"
    t.eq(glossjob._pace_file(), "/else/pace.json", "or where it is told")


@test("a doubt is kept in its stored form")
def _(t):
    door(t)
    import glossing
    import glossjob
    text = "Most of the remaining women were quarrelling."
    ctx = {"translation": "بيشتر زن هاي باقيمانده با هم دعوا ميکردن"}
    share = {"provider": "nllb", "text": "بيشتر زن هاي باقيمانده", "stretches": [[0, 22]], "strength": 0.8, "agreed": False, "unexpressed": False,
             "doubt": {"margin": 0.3, "sources": {"falls": 1.0}, "translators": "one translator"}}
    none = {"provider": None, "text": "", "stretches": [], "strength": 0.0, "agreed": False, "unexpressed": True, "doubt": {"translators": "neither says it"}}

    def read(joint, fail=False):
        def distribute(*_a, **_k):
            if fail:
                raise ZeroDivisionError
            return {"per": {}, "proposals": [share, none]}
        sys.modules["glossdistribute"] = types.SimpleNamespace(distribute=distribute)
        glossing.JOINT, glossing.JUDGE = joint, False
        return glossing.read_sentence("en", "fa", text, [[0, 27], [27, len(text)]], levels=["dictionary", "analyzer", "translator"], context=ctx)

    def land(*got):
        d = str(t.tmp / ("b%d" % len(list(t.tmp.iterdir()))))
        os.makedirs(d)
        units = [("ch1:%d" % i, r) for i, r in enumerate(got, 1)]
        glossjob.note_landing("book", d, [(k, j) for k, r in units for j in range(len(r["chunks"]))], "parseh", ["dictionary"],
                              [{"key": k, "chunks": [dict(c, j=j) for j, c in enumerate(r["chunks"])], "words": r["words"]} for k, r in units], 1)
        return glossjob.read_record(d)
    off = read(False)
    rec = land(read(True), read(True, fail=True), off)
    doubt = lambda a: rec["chunks"][a]["evidence"]["en"].get("doubt")
    one = doubt("ch1:1#0") or {}
    t.eq((one.get("dv"), one.get("joint"), one.get("spoke")), (1, "whole", "share"), "a chunk that took its share of the translation says so")
    t.eq(one.get("share"), {"by": "nllb", "strength": 0.8, "margin": 0.3, "stretches": 1, "unexpressed": False, "translators": "one translator", "sources": {"falls": 1.0}},
         "with what a review needs of it, and never its text")
    left = doubt("ch1:1#1") or {}
    t.ok(left.get("spoke") in ("written", "composed") and left["share"]["unexpressed"], "a chunk the translation does not say went the old way", left)
    t.eq(doubt("ch1:2#0"), {"dv": 1, "joint": "fell back", "fell": "ZeroDivisionError"}, "a division that fell is said to have fallen")
    t.eq((doubt("ch1:3#0"), doubt("ch1:3#1")), (None, None), "with the division off there is no doubt kept")
    new = land(off)
    glossing.evidence_stored = None                     # as it was before there was a stored form
    t.eq(new, land(off), "and the record is what it was before doubts were kept")
