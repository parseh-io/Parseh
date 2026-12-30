# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WORDS DOOR'S PAIR AND ITS TOPICS (a0.8.1): never one language twice and never a dead end; the topics everyday first, a
sensitive kind never among the first, at read time.  Its pages: tests/smart/page/words-topics.mjs."""
from datetime import datetime, timezone
from fn import test
import json
import os
import scene
import syncunits
import topicorder
from unittest import mock
import words_pair_harness as H
import wordspage
import wordstore

W = scene.LOADED["words-rules"]
Case, on = W.Case, W.on

NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)


class Refused(W.Store):
    """8.3: a pair that cannot be is refused where it is read, in words; nothing is stored of it."""


@test("pair: one language twice and a language removed are refused in words")
@on(Refused)
def _(t, me):
    me.look.has("English cannot be learned with its meanings shown in English", wordspage.refusal("en-en"))
    me.look.has("Arabic cannot be learned", wordspage.refusal("ar.egy-ar"))
    me.look.has("no language with the code “xx”", wordspage.refusal("xx-en"))
    me.look.eq(wordspage.refusal("it-en"), None)
    me.look.eq(wordspage.refusal("ar.egy-en"), None)
    for name in ("en-en", "xx-en", "ar.egy-ar"):
        with me.look.raises(wordspage.PageError):
            wordspage.parse_pair(name)
        me.look.eq(bool(wordstore.pair_ok(name)), False, name)
    me.look.eq(bool(syncunits.word_pair_ok("en-en") or syncunits.word_pair_ok("ar.egy-ar")), False)
    # the sync does not ask the registry: a language this Parseh lacks still travels between two that have it
    me.look.ok(syncunits.word_pair_ok("xx-en"))
    me.look.ok(wordstore.pair_ok("it-en") and syncunits.word_pair_ok("it-en"))


@test("pair: the refusal is the door's page with its line")
@on(Refused)
def _(t, me):
    page = wordspage.door_page(wordspage.refusal("en-en"), "en")
    me.look.has('data-words-page="door" data-why="English cannot be learned', page)
    me.look.has('data-want="en"', page)
    t.eq('id="langs-json"' in page, True, "the chooser can be drawn even when the overview cannot be had")


@test("pair: the door never offers a language in itself")
@on(Refused)
def _(t, me):
    # an English book glossed in English (a monolingual reader): the door once sent English to /words/en-en/
    os.makedirs(os.path.join(wordstore.WORDS_DIR, "en-en", "schedule"))
    os.makedirs(os.path.join(wordstore.WORDS_DIR, "xx-en", "schedule"))
    with open(os.path.join(wordstore.WORDS_DIR, "en-en", "pair.json"), "w") as f:
        f.write('{"settings": {"new_per_day": 7}}')
    with me.look.raises(KeyError):
        wordspage.languages.get("xx")
    out = wordspage.overview({"en": "en", "fa": "en"}, NOW)
    by = {L["code"]: L for L in out["languages"]}
    for L in out["languages"]:
        me.look.ok(L["glossed"] != L["code"], L["code"])
        me.look.eq([p["pair"] for p in L["pairs"] if p["gloss"] == p["code"].split(".")[0]
                          or p["code"] not in wordspage.languages.LANGS], [], L["code"])
    me.look.eq(by["en"]["glossed"], "it")
    t.eq("xx-en" in ([p["pair"] for p in by["fa"]["pairs"]]), False, "a removed language is not Persian's")
    me.look.lacks("en-en", wordstore.hub_stats(NOW)["by_pair"])
    with open(os.path.join(wordstore.WORDS_DIR, "en-en", "pair.json")) as f:
        t.eq(f.read(), '{"settings": {"new_per_day": 7}}', "left as it was")
    me.look.eq(wordspage.first_gloss("en", "en"), "it")
    me.look.eq(wordspage.first_gloss("en", "en", ["en-it"]), "it")
    me.look.eq(wordspage.first_gloss("en", "en", ["en-fa"]), "fa")
    me.look.eq(wordspage.first_gloss("fa", "it"), "it")
    me.look.eq(wordspage.first_gloss("fa", None), "en")


@test("pair: the chooser offers every other language with its state")
@on(Refused)
def _(t, me):
    got = wordspage.pair_choices("it")
    codes = [G["code"] for G in got["glosses"]]
    me.look.lacks("it", codes)
    me.look.eq(len(codes), len(wordspage.languages.LANGS) - 1)
    by = {G["code"]: G for G in got["glosses"]}
    me.look.eq(by["en"]["state"], "pack")                    # the Italian fixture pack
    me.look.eq(by["de"]["state"], "get")
    me.look.ok(all(G["state"] in wordspage.PAIR_STATES and G["say"] for G in got["glosses"]))
    dialect = {G["code"]: G for G in wordspage.pair_choices("ar.gulf")["glosses"]}
    t.eq(dialect["it"]["state"], "none", "no sentences exist for a dialect glossed in Italian")
    with me.look.raises(wordspage.PageError):
        wordspage.pair_choices("xx")


@test("pair: on a device the chooser says where a pack comes from")
@on(Refused)
def _(t, me):
    import syncpacks
    offered = lambda code, gloss: [{"name": "the office", "size": 1}] if gloss == "fa" else []
    with mock.patch.object(wordspage, "device", return_value=True), \
            mock.patch.object(syncpacks, "offers", side_effect=offered):
        by = {G["code"]: G for G in wordspage.pair_choices("it")["glosses"]}
    me.look.eq((by["en"]["state"], by["fa"]["state"], by["de"]["state"]), ("pack", "offered", "computer"))
    me.look.eq(by["fa"]["say"], "a pack on the office")


class Order(Case):
    """9.2: one rule for every language, at read time."""


@test("pair: everyday first by turns then own then by commonness then sensitive")
@on(Order)
def _(t, me):
    rows = [{"topic": x, "name": x} for x in ("Islam", "accessories", "act", "food", "fruit", "family", "war",
                                               "book:x", "anatomy", "color", "vulgar", "astronomy",
                                               "basic concepts", "core vocabulary-time", "noun.body")]
    common = {"Islam": 1, "act": 50, "astronomy": 10, "war": 5, "anatomy": 2}
    got = [r["topic"] for r in topicorder.order(rows, common)]
    me.look.eq(got[:5], ["basic concepts", "food", "family", "noun.body", "color"])
    me.look.ok(got.index("food") < got.index("fruit"))
    me.look.ok(got.index("book:x") < got.index("astronomy"))
    t.ok(got.index("astronomy") < got.index("act"), "the commoner words first, not the larger topic")
    me.look.eq(set(got[-4:]), {"Islam", "war", "anatomy", "vulgar"})
    t.eq(sorted(got), sorted(r["topic"] for r in rows), "nothing hidden")
    me.look.eq(topicorder.sensitive_kind("Roman-Catholicism"), "religion")
    me.look.eq(topicorder.sensitive_kind("religious act"), "religion")
    me.look.eq(topicorder.everyday_place("Islam"), None)


class Pack(W.Store):
    """The order on a fixture pack whose largest topic is a religion: 9.2's "Done looks like"."""

    pair = ("es", "en")

    builder = staticmethod(H.spanish)


@test("pair: a sensitive topic the largest is never among the first")
@on(Pack)
def _(t, me):
    tp = wordstore.topics("es", "en", NOW)
    names = [x["name"] for x in tp["topics"]]
    me.look.eq(max(tp["topics"], key=lambda x: x["words"])["topic"], "Islam")
    me.look.eq(names[:4], ["food", "family", "animal", "verb.motion"])
    t.eq(names[4], "Cien años de soledad", "a book's own topic, by its title, after the everyday ones")
    t.eq(names[-3:], ["heraldry", "Islam", "war"], "sensitive last, the commoner words first")
    islam = [x for x in tp["topics"] if x["topic"] == "Islam"][0]
    me.look.eq(islam["sources"], ["wiktionary"])
    r = wordstore.next("es", "en", {"topic": "Islam"}, NOW)
    me.look.eq(r["state"], "ok")
    me.look.ok(r["unit"].startswith("islam"), r["unit"])
