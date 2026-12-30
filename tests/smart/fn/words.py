# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WORDS DOOR'S RULES (lib/wordstore.py, lib/wordspage.py, lib/wordjobs.py), asked of the door itself with no page:
what is drawn next, what an answer does, what is counted, what a job leaves.  The pages: page/words.mjs, page/words-study.mjs.
The tree and the helpers: scenes/words.py."""
import json
import os
import sqlite3

import scene
from fn import test
W = scene.LOADED["words"]

it = "code=it&gloss=en"


def stand(t):
    """The words tree, its door, and what stands in for the big files."""
    t.shelf("words")
    s = scene.Stand(t.tmp)
    return W.stand(s)


def answer(s, pair, r, **outcome):
    p = r["post"]
    return s.doors.post("/words/api/answer", W.pair(pair, unit=r["unit"], reps=p["reps"],
                                                    outcome=dict({"form": p["form"], "ref": p["ref"], "trans": p["trans"]}, **outcome))).json


@test("a word chosen, never typed, is a bank cloze whatever its age")
def _(t):
    s = stand(t)
    W.settings(s, "it-en", direction="production", cards="typed")
    s.doors.post("/words/api/form1", W.pair("it-en", word="cane", on=True))
    import wordstore
    f = s.tree / "words" / "it-en" / "schedule" / wordstore.file_of("cane")
    kept = json.loads(f.read_text(encoding="utf-8"))["form1"]
    drawn = []
    for k in range(8):
        W.put(s, "it-en", "cane", dict(W.mature("cane", k), form1=kept))
        r = W.nxt(s, "it-en")
        drawn.append((r["unit"], r["form"]))
    t.eq(drawn, [("cane", 1)] * 8, "cane, the one word due, was drawn each of the 8 times, each time a bank cloze")
    s.doors.post("/words/api/form1", W.pair("it-en", word="cane", on=False))
    forms = set()
    for k in range(8):
        W.put(s, "it-en", "cane", W.mature("cane", k))
        forms.add(W.nxt(s, "it-en")["form"])
    t.ok(forms - {1}, "typed again, a mature word is asked in other ways too", forms)


@test("a word chosen, never typed, before it was ever studied")
def _(t):
    s = stand(t)
    s.doors.post("/words/api/form1", W.pair("it-en", word="lupo", on=True))
    got = s.doors.post("/words/api/add-confirm", W.pair("it-en", word="lupo", meaning="wolf")).json
    t.lacks(json.dumps(got), "already", "a word kept on the bank but never studied is added, not \"already\"")
    u = W.word(s, "it-en", "lupo")["units"]
    t.eq([len(u), bool(u[0]["added"]), bool(u[0]["form1"])], [1, True, True], "it is an added word, and still kept on the bank")


@test("the full sentence lists every person's translation")
def _(t):
    s = stand(t)
    W.settings(s, "it-en", direction="production", cards="typed")
    r = W.drawn(s, "it-en", "cane", lambda x: x["form"] == 4 and "red sofa" in x["markdown"])
    for x in ("Il cane dorme sul divano rosso.", "Sul divano rosso dorme il cane."):
        t.has(r["markdown"], x, "the full sentence lists every known human translation: " + x)


@test("a harder word is marked exactly where a sentence holds one")
def _(t):
    s = stand(t)
    W.settings(s, "fa-en", direction="production")
    seen = {}
    for k in range(1, 61):
        m = W.mature("نان", k)
        m["state"]["due"] = "2099-01-01T09:00:00+00:00"
        W.put(s, "fa-en", "نان", m)
        r = W.nxt(s, "fa-en")
        if r.get("sentence"):
            seen[r["unit"]] = [h["word"] for h in r.get("help") or []]
        if len(seen) == 2:
            break
    t.eq(seen, {"سگ": ["خواب"], "میکنم": []}, "Persian: a harder word is marked exactly when the sentence holds one")


@test("a level holds for the reviews and the counts")
def _(t):
    s = stand(t)
    W.put(s, "it-en", "gatto", W.mature("gatto", 0))
    r = W.nxt(s, "it-en", level="2")
    t.ok(r["unit"] != "gatto" and r["kind"] != "review", "level 2: a review due at level 1 is not studied", [r["unit"], r["kind"]])
    t.eq(r["counts"].get("review", 0), 0, "level 2: nor counted")
    r = W.nxt(s, "it-en")
    t.eq([r["unit"], r["kind"], r["counts"]["review"]], ["gatto", "review", 1], "the whole pair: it comes, and is counted")


@test("what an answer is worth")
def _(t):
    s = stand(t)
    W.settings(s, "it-en", direction="production", cards="typed")
    want = {("right", False, False): "good", ("hint", False, False): "hard", ("wrong", False, False): "again",
            ("wrong", True, False): "good", ("wrong", True, True): "hard"}
    for (result, override, hinted), rating in want.items():
        W.put(s, "it-en", "cane", W.learning("cane", 3))
        r = W.nxt(s, "it-en")
        got = answer(s, "it-en", r, result=result, override=override, hinted=hinted)
        t.eq(got["rating"], rating, "%s%s%s is %s" % (result, ", \"I was right\"" if override else "", ", after a hint" if hinted else "", rating))
    before = W.word(s, "it-en", "cane")["units"][0]["answers"]
    W.put(s, "it-en", "cane", W.learning("cane", 3))
    r = W.nxt(s, "it-en")
    answer(s, "it-en", r, result="right")
    t.eq(W.word(s, "it-en", "cane")["units"][0]["answers"], before, "one answer is one row of the word's history")
    again = answer(s, "it-en", r, result="right")
    t.ok(not again.get("rating"), "the same exercise answered a second time is not counted twice", again)


@test("the first answer keeps the pair from the word to the meaning")
def _(t):
    s = stand(t)
    r = W.nxt(s, "it-en")
    answer(s, "it-en", r, result="right")
    state = s.doors.get("/words/api/state?" + it).json
    t.eq(state["settings"]["direction"], "comprehension", "comprehension first lasts after the first answer")
    W.settings(s, "it-en", direction="production")
    t.eq(s.doors.get("/words/api/state?" + it).json["settings"]["direction"], "production", "till the learner turns to production")


@test("a bad sentence is never drawn again")
def _(t):
    s = stand(t)
    W.settings(s, "it-en", direction="production", cards="typed")
    W.put(s, "it-en", "gatto", W.learning("gatto", 1))
    r = W.nxt(s, "it-en")
    t.ok(r.get("sentence"), "gatto comes with its one sentence", r.get("form"))
    s.doors.post("/words/api/block", W.pair("it-en", ref=r["sentence"]))
    t.ok([x for x in W.word(s, "it-en", "gatto")["sentences"] if x["ref"] == r["sentence"] and x["blocked"]], "it is on the blocked list")
    seen = []
    for k in range(12):
        W.put(s, "it-en", "gatto", W.learning("gatto", k))
        seen.append(W.nxt(s, "it-en").get("sentence"))
    t.all(seen, lambda x: x != r["sentence"], "it is drawn no more, twelve draws of its word")


@test("an exercise copied into a deck")
def _(t):
    s = stand(t)
    W.settings(s, "it-en", direction="production", cards="typed")
    r = W.drawn(s, "it-en", "cane", lambda x: x["form"] == 2 and (x["origin"] or {}).get("tatoeba"), W.learning)
    got = s.doors.post("/words/api/keep", W.pair("it-en", unit=r["unit"], ref=r["sentence"], markdown=r["markdown"], footnotes=r.get("footnotes"), origin=r["origin"])).json
    t.ok(got.get("ok"), "it is copied", got)
    ds = s.doors.get("/exercises/api/decks").json
    mine = [d for d in ds.get("decks", ds) if d["name"] == "Words · Italian"]
    t.eq([(d["lang"], d["counts"]["total"]) for d in mine], [("it", 1)], "it is an exercise of an ordinary Italian deck of the Exercises door")
    items = s.doors.get("/exercises/api/decks/%s/%s" % (mine[0]["folder"], mine[0]["slug"])).json["items"]
    t.has(items[0].get("footnotes") or "", __import__("re").compile(r"Tatoeba #\d+ by \w+"), "with its origin in its footnotes")
    s.doors.post("/words/api/keep", W.pair("it-en", unit=r["unit"], ref=r["sentence"], markdown=r["markdown"], footnotes=r.get("footnotes"), origin=r["origin"]))
    ds = s.doors.get("/exercises/api/decks").json
    t.eq(len([d for d in ds.get("decks", ds) if d["name"] == "Words · Italian"]), 1, "a second one goes into the same deck")


def dictionary(s, code):
    p = s.tree / "dict" / (code + ".db")
    if not os.path.isfile(p):
        return None
    c = sqlite3.connect(str(p))
    has = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    out = c.execute("SELECT COUNT(*) FROM example").fetchone()[0] if "example" in has else "no examples"
    c.close()
    return out


@test("a dictionary fetched again")
def _(t):
    s = stand(t)
    t.eq(dictionary(s, "it"), "no examples", "the Italian dictionary here has no examples (made before a0.8.0)")
    s.doors.post("/lookup/api/getdict", {"code": "it"})
    t.clock.move(30)
    t.eq(dictionary(s, "it"), 1, "the job ran: the dictionary here now keeps its example")
    pack = s.doors.get("/words/api/state?" + it).json["pack"]
    t.eq(pack["state"], "behind", "the pack is behind the new dictionary")
    t.has(pack["why"], "dictionary was fetched again", "and says why")


@test("a thin pair's pack: its dictionary first")
def _(t):
    s = stand(t)
    t.eq(dictionary(s, "ca"), None, "no Catalan dictionary before")
    s.doors.post("/words/api/build", W.pair("ca-en"))
    t.clock.move(60)
    t.eq(dictionary(s, "ca"), 1, "the dictionary came before the pack")
    t.eq(s.doors.get("/words/api/state?code=ca&gloss=en").json["pack"]["state"], "current", "and the pack is built")


@test("a thin pair's pack without a network")
def _(t):
    s = stand(t)
    s.doors.post("/words/api/build", W.pair("tr-en"))
    t.clock.move(600)
    p = s.doors.get("/words/api/state?code=tr&gloss=en").json["pack"]
    t.ok(p["state"] != "missing", "the pack is built without the dictionary", p)
    t.eq(dictionary(s, "tr"), None, "and nothing half-made is left as a dictionary")
    t.eq([f for f in os.listdir(s.tree / "dict") if f.startswith("tr")], [], "nor as a part of one")


@test("the sentences fetched again build the pack again")
def _(t):
    s = stand(t)
    import wordpack
    was = wordpack.path_for("it", "en")
    before = os.path.getmtime(was)
    t.eq(s.doors.post("/lookup/api/getcorpus", {"code": "it", "gloss": "en"}).status, 200, "the Italian sentences fetched again (the reading help's Rebuild)")
    t.clock.move(60)
    t.ok(os.path.getmtime(was) > before, "the pack is another")
    t.eq(s.doors.get("/words/api/state?" + it).json["pack"]["state"], "current", "the pack current")
