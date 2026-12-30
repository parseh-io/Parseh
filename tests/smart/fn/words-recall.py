# SPDX-License-Identifier: GPL-3.0-or-later
"""RECALL, A WAY OF PRACTISING CHOSEN PER PAIR (a0.8.1), on English glossed in Italian (words_sentence_harness.py's pair:
run and table with sentences a person translated, window with only a sentence nobody translated, chair with none).

  * a pair never set is "door", and its draws are the door's;
  * recall goes from the translation to the language practised, whatever the pair's direction: a word met for the first
    time in the typed cloze (the translation its cue), then the recall card (form 9), graded by the person;
  * only sentences a person translated: a word with none is not asked, not brought in as new, and counted per level;
  * the machine says only whether the word, in any of its forms, is in what was typed (wordgen.found_in);
  * switching loses no schedule; another pair keeps its own way."""
from fn import test
import json
import os
import scene
import wordgen
import words_sentence_harness as H
import wordstore

W = scene.LOADED["words-rules"]
Case, on = W.Case, W.on

LEARNING = {"state": {"state": "learning", "step": 0, "due": None}, "history": [{"rating": "good", "form": 2}]}
MATURE = {"state": {"state": "review", "interval": 40, "ease": 2.5, "due": None, "reps": 6},
          "history": [{"rating": "good", "form": 4}]}


class Base(W.Store):
    pair = ("en", "it")
    builder = staticmethod(H.english_italian)

    def make(self, unit, sched=None, seed="s", **cfg):
        c = wordstore._open_pack(*self.pair)
        try:
            return wordgen.make(c, unit, sched, dict({"lang": "en", "gloss": "it"}, **cfg), set(), seed)
        finally:
            c.close()


class Card(Base):
    pass


@test("recall: the default way is the door's")
@on(Card)
def _(t, me):
    me.look.eq(wordstore.settings("en", "it")["practice"], "door")
    # the door's way asks window from its sentence nobody translated, and the word alone for chair
    me.look.ok(me.make("window") is not None)
    me.look.ok(me.make("chair") is not None)
    for i in range(20):
        me.look.ok(me.make("run", MATURE, "d%d" % i)["form"] != 9)


@test("recall: a new word first in the typed cloze then the recall card")
@on(Card)
def _(t, me):
    for direction in ("production", "comprehension"):
        ex = me.make("run", None, practice="recall", direction=direction)
        me.look.eq((ex["form"], ex["direction"]), (2, "production"), direction)
        me.look.ok(ex["translation"]["text"] in ("Lei corre a scuola ogni mattina.", "Corro nel parco la domenica."))
        # the bank where typing is off
        me.look.eq(me.make("run", None, practice="recall", typed=False)["form"], 1)
    for sched in (LEARNING, MATURE):
        for i in range(10):
            ex = me.make("run", sched, "r%d" % i, practice="recall", direction="comprehension")
            me.look.eq(ex["form"], 9)
            me.look.eq(ex["graded"], "self")
            me.look.eq(ex["direction"], "production")
            # the translation is the prompt (the card's word marked in it), the sentence is the answer
            me.look.ok("scuola ogni mattina" in ex["markdown"] or "nel parco la domenica" in ex["markdown"])
            me.look.has("Say it in English: write the sentence, or think it, then show the answer.", ex["markdown"])
            me.look.has(ex["sentence_view"]["text"], ("She runs to school every morning.", "I run in the park on Sundays."))
            me.look.eq(ex["answer"], ex["sentence_view"]["text"])
            me.look.ok({"run", "runs", "ran"} <= set(ex["recall"]["forms"]), ex["recall"])
    me.look.eq(wordgen.label_of({"form": 9, "markdown": ""}), "Recall the sentence")


@test("recall: only sentences a person translated")
@on(Card)
def _(t, me):
    t.eq(me.make("window", None, practice="recall"), None, "only a sentence nobody translated")
    me.look.eq(me.make("window", MATURE, practice="recall"), None)
    t.eq(me.make("chair", None, practice="recall"), None, "no sentence: not taught another way")


@test("recall: the word in what was typed")
@on(Card)
def _(t, me):
    forms = ["run", "runs", "ran"]
    me.look.eq(wordgen.found_in("Yesterday she RAN home!", forms, "en"), "ran")
    me.look.eq(wordgen.found_in("She runs to school.", forms, "en"), "runs")
    t.eq(wordgen.found_in("She is running to school.", forms, "en"), None, "running is not one of its forms")
    me.look.eq(wordgen.found_in("She jogs to school.", forms, "en"), None)
    me.look.eq(wordgen.found_in("", forms, "en"), None)


class Store(Base):
    def units(self):
        got, skip = [], set()
        for _ in range(10):
            r = wordstore.next("en", "it", {}, W.T0, skip=skip)
            if r["state"] != "ok":
                break
            got.append((r["unit"], r["exercise"]["form"]))
            skip.add(r["unit"])
        return got


@test("recall: it brings in only words it can ask")
@on(Store)
def _(t, me):
    door = {u for u, _f in me.units()}
    me.look.ok({"window", "chair"} & door, door)
    wordstore.set_settings("en", "it", {"practice": "recall"})
    got = me.units()
    me.look.eq({u for u, _f in got}, {"run", "table", "water"})
    t.eq({f for _u, f in got}, {2}, "each met first in the typed cloze")


@test("recall: how much of each level recall reaches")
@on(Store)
def _(t, me):
    me.look.eq(wordstore.recall_reach("en", "it"), [{"level": 1, "words": 5, "without": 2}])


@test("recall: switching loses no schedule and another pair keeps its way")
@on(Store)
def _(t, me):
    r = wordstore.next("en", "it", {}, W.T0)
    wordstore.answer("en", "it", r["unit"], {"form": r["exercise"]["form"], "result": "right"}, W.T0)
    d = os.path.join(wordstore.pair_dir("en", "it"), "schedule")

    def files():
        out = {}
        for n in sorted(os.listdir(d)):
            with open(os.path.join(d, n), encoding="utf-8") as f:
                out[n] = json.load(f)
        return out
    before = files()
    me.look.ok(before)
    wordstore.set_settings("en", "it", {"practice": "recall"})
    me.look.eq(files(), before)
    t.eq(wordstore.settings("it", "en")["practice"], "door", "another pair keeps its own way")
    # the word already met is a recall card when it comes back; graded by the person, scheduled by the grade
    wordstore._SCHED.clear()
    sched = next(iter(before.values()))
    ex = me.make(sched["key"], sched, practice="recall")
    me.look.eq(ex["form"], 9)
    out = wordstore.answer("en", "it", sched["key"], {"form": 9, "result": "self", "rating": "good"}, W.T0)
    me.look.eq(out["rating"], "good")
    me.look.eq(out["schedule"]["history"][-1]["form"], 9)
    wordstore.set_settings("en", "it", {"practice": "door"})
    t.eq(files()[next(iter(before))]["history"][-1]["form"], 9, "and back: nothing lost either way")
    with open(os.path.join(wordstore.pair_dir("en", "it"), "pair.json"), encoding="utf-8") as f:
        me.look.eq(json.load(f)["settings"]["practice"], "door")
