# SPDX-License-Identifier: GPL-3.0-or-later
"""THE STEPS OF A READY-MADE PACK (lib/packbuild.py, a0.8.11), which pack.py of the packs' repository runs one at a time: the
pairs worked out from the registry; the lines it prints, which are a contract with a file that is not in this repository; the
refusal of a tree with anything of a person's; the same pack whatever was built before it; and a pack split, guarded and tried
through the very lines pack.py reads."""
import contextlib
import io
import json
import os
import sqlite3
from unittest.mock import patch

from fn import test
import corpus
import languages
import lookup
import packbuild as pb
import packpublish as pp
import scene

W = scene.LOADED["words-rules"]
on = W.on


def run(*argv):
    """packbuild.py with this line -> (exit status, [what it printed, read])."""
    screen = io.StringIO()
    with contextlib.redirect_stdout(screen), contextlib.redirect_stderr(io.StringIO()):
        code = pb.main(list(argv))
    return code, [json.loads(x) for x in screen.getvalue().splitlines()]


def answer(said):
    return next(x for x in said if x["event"] in ("result", "stop"))


@test("the pairs of ready-made packs: every language to English and back, and Egyptian to English, worked out")
def _(t):
    got = pb.pairs()
    shipped = [c for c in languages.LANGS if c != "en"]
    t.eq(len(got), 2 * len(shipped) + 1, "two for each language, and the one variety")
    t.eq(len(set(got)), len(got), "each once")
    t.eq([p for p in got if "en" not in p], [], "each with English on a side")
    t.eq([p for p in got if "." in p[1]], [], "a variety is taught, never taught in")
    with patch.dict(languages.LANGS, {"xx": languages.get("it")}):
        t.ok(("xx", "en") in pb.pairs() and ("en", "xx") in pb.pairs(), "a language put in the registry is there by itself")
    code, said = run("needs", "fa", "it")
    t.eq((code, answer(said)["event"]), (1, "stop"), "another pair is refused")
    t.has(answer(said)["why"], "ar.egy en", "and the pairs are named")
    t.eq((pb.name_of("ar.egy", "en"), pb.name_of("ar", "en")), ("Egyptian Arabic to English", "Arabic to English"), "a variety by its own name")


@test("what the steps print is what pack.py reads: the names of the lines and of their parts")
def _(t):
    code, said = run("pairs")
    t.eq((code, [x["event"] for x in said]), (0, ["result", "used"]), "the answer, then the memory")
    t.eq(sorted(said[0]), ["contract", "event", "format", "keeps", "pairs", "rules", "version"], "of the pairs")
    t.eq(said[0]["contract"], 1, "a change pack.py cannot read raises this number, and pack.py's CONTRACT with it")
    t.eq(sorted(said[0]["pairs"][0]), ["code", "gloss", "name", "pair"], "of one pair")
    with patch.object(pb, "personal", lambda: []), patch.object(pb, "_pieces", lambda *a: [{
            "id": "a", "kind": "wordnet", "title": "a", "files": [], "here": False, "licence": "L", "get": None,
            "plan": lambda: {"download": 5, "kept": 6, "disk_peak": 7, "have": 1}}]):
        code, said = run("needs", "tr", "en")
    t.eq(sorted(answer(said)), ["cannot", "contract", "environment", "environment_costs", "event", "format", "name", "pack_room",
                                "pair", "pieces", "rules", "version"], "of what is needed")
    p = answer(said)["pieces"][0]
    t.eq({k: p[k] for k in p if k != "recipe"}, {"id": "a", "kind": "wordnet", "title": "a", "here": False, "licence": "L",
                                                 "maybe": False, "download": 5, "kept": 6, "peak": 7, "have": 1}, "of one piece")
    t.eq(len(p["recipe"]), 16, "and the print of the code that makes it")
    code, said = run("nothing")
    t.eq((code, said[0]["event"]), (1, "stop"), "a step there is not is said in words")


@test("the pieces of a pair: both dictionaries, a variety's two, a frequency list only when it is known to be wanted")
def _(t):
    ids = lambda *a: [p["id"] for p in pb._pieces(*a)]                                # noqa: E731
    with patch.object(pb, "wants_list", lambda *a: False):
        egy = ids("ar.egy", "en")
        t.eq([x for x in egy if x.startswith("dictionary")], ["dictionary:ar.egy", "dictionary:ar", "dictionary:en"],
             "a variety is looked up in its own dictionary and in its language's")
        t.eq([p["title"] for p in pb._pieces("ar.egy", "en") if p["kind"] == "dictionary"],
             ["the dictionary of Egyptian Arabic", "the dictionary of Arabic", "the dictionary of English"], "and each is said by its name")
        t.eq([x for x in ids("fa", "en") if x.startswith("analyzer")], ["analyzer:udpipe:fa"], "the analyzer of what is taught")
        t.eq([x for x in ids("en", "fa") if x.startswith("analyzer")], ["analyzer:udpipe:en"], "and not of the other side")
        t.eq([x for x in ids("fa", "en", ("model", "analyzer")) if x.startswith(("analyzer", "model"))], [], "left out when told")
        t.eq([x for x in ids("tr", "en") if x.startswith("pictograms")], ["pictograms:en+tr"], "ARASAAC's words in both languages")
    with patch.object(pb, "wants_list", lambda *a: None):
        row = next(p for p in pb._pieces("tr", "en") if p["kind"] == "frequency")
        t.ok(row["maybe"], "before the sentences are here nobody knows, and it is said so")
    for kind, names in pb.RECIPES.items():
        for n in names:
            t.ok(os.path.exists(os.path.join(pb.LIB, n)), "the code of %s is at lib/%s" % (kind, n))
    late = [(c, g) for c, g in pb.pairs() if ids(c, g).index("dictionary:%s" % languages.get(c).key)
            > next(i for i, x in enumerate(ids(c, g)) if x.startswith("sentences:"))]
    t.eq(late, [], "the dictionary of what is taught comes before its sentences: it cuts those written without spaces")
    for c, g in (("zh", "en"), ("en", "zh")):
        got = [x.split(":")[0] for x in ids(c, g)]
        t.ok(got.index("cutter") < got.index("sentences"), "what cuts Chinese fetches its models before the sentences (%s, %s)" % (c, g), got)
    t.eq([x for x in ids("ja", "en") + ids("fa", "en") if x.startswith("cutter")], [], "a language whose cutter needs none has no such step")
    kinds = {p["kind"] for c, g in pb.pairs() for p in pb._pieces(c, g)}
    t.eq(kinds - set(pb.RECIPES), set(), "every kind of piece has its recipe")


@test("sentences written without spaces and not cut by their own program stop the work, and are not kept")
def _(t):
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        for code, rule, words, stops in (("zh", "2", ["我", "喝茶"], False), ("zh", "1", ["我", "喝茶"], True), ("zh", "2", [], True),
                                         ("ja", "2", [], True), ("fa", None, [], False)):
            path = os.path.join(d, "c.db")
            c = sqlite3.connect(path)
            c.executescript("CREATE TABLE meta (key TEXT, value TEXT); CREATE TABLE pair (src TEXT); INSERT INTO pair VALUES ('x');")
            if rule:
                c.execute("INSERT INTO meta VALUES ('cut_rules', ?)", (rule,))
            c.commit()
            c.close()
            why = ""
            with patch.object(lookup, "_cutter_words", lambda *_a, words=words: words):
                try:
                    pb._well_cut(code, path)
                except pb.Stop as e:
                    why = str(e)
            t.eq(("did not do it" in why, os.path.exists(path)), (stops, not stops),
                 "%s, the cut of rule %s, %d words from the program" % (code, rule, len(words)))
            if os.path.exists(path):
                os.unlink(path)


@test("a tree with anything of a person's is refused, and the empty one Parseh ships is not")
def _(t):
    import tempfile
    with tempfile.TemporaryDirectory() as d, patch.object(pb, "ROOT", d):
        for rel in ("books/persian/.gitkeep", "clips/README.md", "config/.gitkeep", "corpus/fa-en.db"):
            os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
            open(os.path.join(d, rel), "w").close()
        t.eq(pb.personal(), [], "as it is shipped, with downloads in it")
        for rel in ("books/persian/x/x.tex", "youtube/videos/italian/y.json", "words/fa-en.db", "texts/a.md", "config/prefs.json"):
            p = os.path.join(d, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").close()
            t.eq(pb.personal(), [os.path.join(*rel.split("/"))], "found: %s" % rel)
            for step in (("needs", "tr", "en"), ("get", "tr", "en", "wordnet"), ("build", "tr", "en")):
                code, said = run(*step)
                t.has(answer(said).get("why") or "", "something of a person's", "%s stops at %s" % (step[0], rel))
            os.unlink(p)


@test("a collection that could not be had stops the work, and its sentences are not kept")
def _(t):
    import sqlite3
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.db")
        for state, stops in (("taken", False), ("left out by you", False), ("could not be had", True), ("cannot be had", True)):
            c = sqlite3.connect(p)
            c.execute("CREATE TABLE meta (key TEXT, value TEXT)")
            c.execute("INSERT INTO meta VALUES ('outside', ?)", (json.dumps({"covost": {"state": state, "why": "no answer"}}),))
            c.commit()
            c.close()
            why = ""
            try:
                pb._all_collections(p)
                os.unlink(p)
            except pb.Stop as e:
                why = str(e)
            t.eq("covost (no answer)" in why, stops, "a collection that is “%s”" % state)
            t.eq(os.path.exists(p), False, "the file is gone for the next try")


@test("what is another pair's waits aside while this one is built, and comes back for its own")
@on(W.Tree)
def _(t, me):
    def put(*names):
        for n in names:
            folder = corpus.CORPUS_DIR if n.startswith("c/") else lookup.DICT_DIR
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, n[2:]), "w") as f:
                f.write(n)
    here = lambda: sorted(["c/" + n for n in os.listdir(corpus.CORPUS_DIR)] + ["d/" + n for n in os.listdir(lookup.DICT_DIR)])  # noqa: E731
    put("c/tr-en.db", "c/tr-en.words.db", "c/fa-en.db", "c/en-it.db", "c/tr.freq.txt", "c/tr.freq.json", "d/tr.db", "d/en.db", "d/fa.db")
    with patch.object(pb, "wants_list", lambda *a: False):
        pb.set_aside("tr", "en")
        t.eq(here(), ["c/tr-en.db", "d/en.db", "d/tr.db"], "a list the pair does not want is set aside too")
        pb.set_aside("fa", "en")
        t.eq(here(), ["c/fa-en.db", "d/en.db", "d/fa.db"], "the next pair finds its own")
        with patch.object(pb, "personal", lambda: []), patch.object(pb, "cannot", lambda *a: []):
            got = {p["id"]: p["here"] for p in pb.needs("tr", "en")["pieces"]}
        t.eq((got["sentences:tr-en"], got["dictionary:tr"]), (True, True), "and the one before, asked for again, is not to fetch")
    with patch.object(pb, "wants_list", lambda *a: True):
        pb.set_aside("tr", "en")
        t.eq(here(), ["c/tr-en.db", "c/tr.freq.json", "c/tr.freq.txt", "d/en.db", "d/tr.db"], "and with its list where it wants it")


@test("a pack split, guarded and tried through the lines pack.py reads")
@on(W.Tree)
def _(t, me):
    me.corpus("it", "en", [("Il cane dorme in casa.", "The dog sleeps at home.", 1, 2, "ann", "bob"),
                           ("Il cane mangia la mela.", "The dog eats the apple.", 3, 4, "ann", "bob"),
                           ("La casa è grande.", "The house is big.", 5, 6, "ann", "bob"),
                           ("La mela è rossa.", "The apple is red.", 7, 8, "ann", "bob")], numbers=True)
    me.build("it", "en", sentence_model=False).close()
    folder = os.path.join(me.tmp, "out")
    inputs = os.path.join(me.tmp, "inputs.json")
    with open(inputs, "w") as f:
        json.dump([{"id": "sentences:it-en", "sha256": ["ab"]}], f)
    code, said = run("split", "it", "en", folder, "--build", "it-en-2027-01-02", "--parseh", "a0.8.11", "--inputs", inputs,
                     "--without", "model", "--without", "analyzer")
    a = answer(said)
    t.eq((code, a.get("why")), (0, None), "split")
    t.eq(sorted(a), ["build", "content", "event", "figures", "files", "pair"], "its parts")
    t.eq(sorted(a["files"]), ["pict", "words"], "Italian has no list of sounds, so there is no file of them")
    for what, f in a["files"].items():
        t.eq((f["bytes"], f["sha256"]), (os.path.getsize(os.path.join(folder, f["file"])), pp.sha256_of(os.path.join(folder, f["file"]))),
             "the size and the sha256 of the file of %s" % what)
        t.ok(f["licence"] and f["credits"], "its licence and its credits", f)
    t.ok({"words", "sentences", "translated", "pictures", "levels", "ready", "rules", "format", "built"} <= set(a["figures"]),
         "the figures the report shows", a["figures"])
    code, said = run("try", folder, "it-en", "--work", os.path.join(me.tmp, "try"))
    a = answer(said)
    t.eq((code, a["faults"]), (0, []), "tried")
    t.ok(a["made"] >= 10 and a["examples"] and sum(a["kinds"].values()) == a["made"], "with its exercises", a)
    t.eq(os.path.exists(os.path.join(me.tmp, "try")), False, "and the place it was tried in is gone")
    code, said = run("guard", folder, "it-en")
    t.eq((code, answer(said)["event"]), (0, "result"), "the guard lets it by")
    os.unlink(os.path.join(folder, "it-en.pict.db"))
    code, said = run("guard", folder, "it-en")
    t.has(answer(said)["why"], "it-en.pict.db is missing", "and stops a folder that lacks a file, naming it")
