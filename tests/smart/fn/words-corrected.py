# SPDX-License-Identifier: GPL-3.0-or-later
"""A MEANING OF A PRACTICE PACK, CORRECTED (a0.8.11; lib/wordreview.py, lib/wordfixes.py, docs/words.md "A meaning
corrected"): which meanings are doubted, the folder an AI assistant gets, its answers on the cards, the way back, a pack
built again, and the unit that syncs.  The pack is made by hand: Italian, with `acciuga` taught as "earth"."""
import json
import os
import sqlite3

from fn import test
import glossreview
import scene
import syncjobs
import syncrules
import syncunits
import words_fixture as F
import wordfixes
import wordgen
import wordpack
import wordreview
import wordspage
import wordstore

W = scene.LOADED["words-rules"]
on, T0 = W.on, W.T0
ANCHOVY = F.W("acciuga", 300, [("earth", "earth", 2)], pos="noun", gloss="anchovy", forms=("acciuga", "acciughe"),
              pict=[(2600, 1, 0)], sents=[
                  F.S("L'acciuga vive nel mare freddo.", "The anchovy lives in the cold sea.", "acciuga", "earth", "sea"),
                  F.S("Mangio le acciughe con il pane.", "I eat anchovies with bread.", "acciughe", "earth", "")])
CLAY = F.W("creta", 310, [("earth", "earth", 9)], pos="noun", gloss="earth, clay")
PAIR = "it-en"


class Deck(W.Store):
    builder = staticmethod(lambda path: F.italian(path, [ANCHOVY, CLAY]))

    def setUp(self):
        super().setUp()
        # (the review is a door's: it says the time itself, and here the time is T0)
        for mod, name, value in ((glossreview, "STORE", os.path.join(self.tmp, "review")), (wordstore, "_wall", lambda: T0)):
            self.after(setattr, mod, name, getattr(mod, name))
            setattr(mod, name, value)
        self.after(syncunits.SHELVES.__setitem__, "words", syncunits.SHELVES["words"])
        syncunits.SHELVES["words"] = os.path.join(self.tmp, "words")

    def asked(self, level=None):
        d = glossreview.prepare("deck", PAIR, share=1, level=level)["folder"]
        with open(os.path.join(d, "chunks.jsonl"), encoding="utf-8") as f:
            return [json.loads(l) for l in f]

    def answers(self, *lines):
        with open(glossreview._answers_path("deck", PAIR), "w", encoding="utf-8") as f:
            f.writelines(json.dumps(l, ensure_ascii=False) + "\n" for l in lines)
        return glossreview.take("deck", PAIR)

    def corrected(self, en="anchovy"):
        rid = {l["fa"]: l["id"] for l in self.asked()}["acciuga"]
        return self.answers({"id": rid, "fa": "acciuga", "en": en, "class": "choice", "why": "It is a fish."})

    def pack(self):
        c = wordstore._open_pack(*self.pair)
        self.after(c.close)
        return c

    def shown(self, key="acciuga"):
        return [t["shown"] for t in wordgen._trans(self.pack(), key)]


@test("corrected: a meaning is doubted where the word's own gloss does not say it and little else does")
def _(t):
    def sign(shown, n, sense, gloss, kind="corpus"):
        return wordreview.why_doubted({"shown": shown, "n": n, "dict_sense": sense}, gloss, kind)
    t.eq([sign("earth", 3, -1, "to hit, to hold"), sign("earth", 4, -1, "to hit, to hold")], ["few", None],
         "a meaning of the sentences alone: three of them are few, four are not")
    t.eq([sign("hire", 1, 7, "to do, to perform"), sign("hire", 2, 7, "to do, to perform"), sign("hire", 1, 0, "to do, to perform")],
         ["late", None, None], "one of the dictionary's: only a later sense, with one sentence")
    t.eq([sign("to do", 1, 3, "to do, to perform"), sign("together", 0, 2, "together (with)")], [None, None],
         "what the word's own gloss says is never doubted")
    t.eq([sign("earth", 1, -1, "to hit", "written"), sign("earth", 1, -1, "to hit", "name")], [None, None],
         "nor a written entry's, nor a name")


@test("corrected: the folder holds the doubtful meanings alone, each with its sentences and what is known of the word")
@on(Deck)
def _(t, me):
    lines = me.asked()
    t.eq([l["fa"] for l in lines], ["acciuga"], "the first meanings: one is doubted")
    one = lines[0]
    t.eq([one["now"], one["why"], one["dict"]], [{"en": "earth"}, ["few"], ["acciuga: anchovy"]], "what it says now, why, and the dictionary's line")
    t.eq(one["sentences"][0], {"s": "L'⟦acciuga⟧ vive nel mare freddo.", "tl": "The anchovy lives in the cold sea."}, "its sentence, the word marked")
    with open(os.path.join(glossreview.folder_of("deck", PAIR), "REVIEW.md"), encoding="utf-8") as f:
        md = f.read()
    t.ok("least sure meanings of a practice deck" in md.split("\n")[0] and "Meanings to review: 1," in md, "the request says it is a deck's", md[:300])
    glossreview.remove("deck", PAIR)
    t.eq([(l["fa"], l["now"]["en"]) for l in me.asked("odd")], [("acciuga", "earth"), ("banca", "bench")], "the second level: the others after the firsts")
    t.eq([l["id"] for l in glossreview.offer("deck", PAIR)["levels"]], ["doubted", "odd"], "and no level asks for every meaning")


@test("corrected: the cards say the assistant's meaning, in every place the pack's stood")
@on(Deck)
def _(t, me):
    got = me.corrected()
    t.eq([got["line"], me.shown()], ["1 changed, 0 found right, 0 not taken in", ["anchovy"]], "the word's meaning is the corrected one")
    c = me.pack()
    t.eq([s["hit"] for s in wordgen._sentences(c, "acciuga")], ["anchovy", "anchovies"], "its own word is marked in the translations")
    t.eq([k["key"] for k in wordgen.gap_others(c, "creta", "earth", "creta", "it")], [], "it shares no meaning with creta any more")
    t.eq(wordstore.word_page(*me.pair, "acciuga")["senses"][0]["shown"], "anchovy", "the word's page says it")
    t.eq([h["key"] for h in wordstore.add_word(*me.pair, "anchovy").get("found") or []][:1], ["acciuga"], "and the word is found by it")
    wordstore.set_settings(*me.pair, {"direction": "comprehension"})
    seen = []
    for k in range(40):
        r = wordstore.next(*me.pair, {}, T0, skip=seen)
        if r.get("state") != "ok":
            break
        seen.append(r["unit"])
        if r["unit"].startswith("acciuga"):
            break
    t.eq([r.get("unit"), r["exercise"]["accept"], r["exercise"]["near"]], ["acciuga", ["anchovy"], []], "its card takes the new meaning, and not the old")


@test("corrected: a wrong meaning whose right one is taught already is not taught any more")
@on(Deck)
def _(t, me):
    got = {l["fa"]: l["id"] for l in me.asked("odd")}
    r = me.answers({"id": got["banca"], "drop": True, "why": "It is panca."})
    t.eq([r["line"], r["changed"][0]["after"]], ["1 changed, 0 found right, 0 not taken in", {"en": ""}], "it is a change")
    page = wordstore.word_page(*me.pair, "banca")
    t.eq([[x["shown"] for x in page["senses"]], [x["trans"] for x in page["sentences"]]], [["bank"], ["bank", "bank", ""]], "the word keeps its other meaning, without the sentences of that one")
    t.has(wordspage.word_page(*me.pair, "banca"), "The pack also says &ldquo;bench&rdquo;: an AI assistant found it wrong, and it is not taught.", "its page says so")
    wordfixes.take_back(*me.pair, "banca", "bench")
    t.eq(me.shown("banca"), ["bank", "bench"], "and it is taken back as any other")


@test("corrected: a sentence of the old meaning that does not say the new one is not shown for it")
@on(Deck)
def _(t, me):
    me.corrected("salt")
    t.eq([wordgen._sentences(me.pack(), "acciuga"), me.shown()], [[], ["salt"]], "another meaning: neither sentence says it")
    wordfixes.save(*me.pair, [{"key": "banca", "trans": "bench", "head": "banca", "was": "bench", "now": "bench (to sit on)", "outcome": "changed", "by": "assistant"}])
    t.eq(len([s for s in wordgen._sentences(me.pack(), "banca") if s["trans"] == "bench"]), 2, "the same meaning better said keeps its sentences")


@test("corrected: a pack built again has the correction, and the assistant is not asked again")
@on(Deck)
def _(t, me):
    me.corrected()
    me.rebuild(lambda c: c.execute("UPDATE trans SET n = 3 WHERE key = 'acciuga'"))
    t.eq(me.shown(), ["anchovy"], "the new pack shows it too")
    t.eq(wordreview.summary(PAIR), {"doubted": 0, "odd": wordreview.summary(PAIR)["odd"], "corrected": 1}, "nothing is left to ask at the first level")
    c = sqlite3.connect(wordpack.path_for(*me.pair))
    t.eq(c.execute("SELECT shown FROM trans WHERE key = 'acciuga'").fetchone()[0], "earth", "and nothing was written into the pack")
    c.close()
    me.rebuild(lambda c: c.execute("UPDATE trans SET trans = 'fish', shown = 'fish' WHERE key = 'acciuga'"))
    t.eq(me.shown(), ["fish"], "a pack that has another meaning there shows its own: the correction was of the old one")


@test("corrected: what was found right is kept, and not offered again at that level")
@on(Deck)
def _(t, me):
    rid = me.asked()[0]["id"]
    got = me.answers({"id": rid, "keep": True})
    t.eq([len(got["kept"]), me.shown(), wordreview.summary(PAIR)["doubted"]], [1, ["earth"], 0], "the meaning stays, and is asked no more")
    t.ok("acciuga" in [l["fa"] for l in me.asked("odd")], "the higher level asks it again")


@test("corrected: taken back, the pack's own meaning is on the cards and is offered again")
@on(Deck)
def _(t, me):
    me.corrected()
    t.eq(glossreview.take_back("deck", PAIR, 1)["ok"], True, "from the review's list")
    t.eq([me.shown(), wordreview.summary(PAIR)["doubted"]], [["earth"], 1], "the pack's own again")
    doc = wordfixes.every(*me.pair)[("acciuga", "earth")]
    t.eq(doc["outcome"], "back", "its file stays and says so: the newest change wins on another device")


@test("corrected: an answer that is no card's meaning is not taken in")
@on(Deck)
def _(t, me):
    got = me.corrected("x" * 121)
    t.eq([len(got["changed"]), me.shown()], [0, ["earth"]], "one longer than a card's")
    t.has(json.dumps(got["dropped"]), "at most 120 characters", "and it says why")


@test("corrected: each correction is a unit of its own for the sync, said by its word")
@on(Deck)
def _(t, me):
    me.corrected()
    us = [u for u in syncunits.walk() if u.kind == "wordmean"]
    t.eq([u.id for u in us], ["wordmean:it-en/acciuga%7Cearth"], "one file, one unit")
    u = syncunits.locate(us[0].id)
    t.eq(list(syncunits.files_of(u)), ["meanings/acciuga%7Cearth.json"], "found again by its name")
    t.eq(syncrules.title(u.id), "Words, Italian–English: the meaning of acciuga (anchovy)", "and called so")
    try:
        syncunits.locate("wordmean:it-en/../x")
        t.ok(False, "never a path")
    except KeyError:
        t.ok(True, "never a path")


@test("corrected: the word's page says what was corrected, with the way back")
@on(Deck)
def _(t, me):
    me.corrected()
    html = wordspage.word_page(*me.pair, "acciuga")
    t.has(html, "was corrected by an AI assistant: the pack says &ldquo;earth&rdquo;.", "what it was")
    t.has(html, 'data-key="acciuga" data-trans="earth">Take back</button>', "and its Take back")


@test("corrected: a device's review is made on a computer that knows decks, and its corrections come back")
@on(Deck)
def _(t, me):
    t.eq([syncjobs._need_review({"reviews": n}, {"surface": "deck", "level": "doubted"}) for n in (False, True, 2, 3)],
         [False, False, False, True], "an older Parseh is sent none")
    t.eq(syncjobs._need_review({"reviews": 2}, {"surface": "book", "level": "all"}), True, "and still has a book's")
    job = lambda do, **more: syncjobs._run_review({"unit": None, "args": dict({"surface": "deck", "where": PAIR, "do": do}, **more)}, lambda x: None)
    got = job("prepare", share=1, level="doubted")["result"]
    t.eq([got["chunks"], got["level_name"]], [1, "The first meaning of a word"], "the computer prepares the folder from its own pack")
    with open(glossreview._answers_path("deck", PAIR), "w", encoding="utf-8") as f:
        f.write(json.dumps({"id": "r1", "fa": "acciuga", "en": "anchovy"}) + "\n")
    back = job("take")
    t.eq([back["result"]["line"], back["sentences"]], ["1 changed, 0 found right, 0 not taken in", ["wordmean:it-en/acciuga%7Cearth"]], "takes the answers in, and says which units to wait for")
