# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PACK'S BUILD WITH THE OPTIONAL SENTENCE MODEL (a0.8.5; docs/words.md "The sentence model"): the real builder, on the fixtures of
test_words_bridge.py (Persian-Italian with pairs made through English) and test_outside_pack.py (Italian-English with
Global Voices), and a made-up scorer (fake_sentmodel.py).

- a pair made through English and under the threshold is out (no card, no alignment), a direct one of the same score stays;
- a higher band of one collection is drawn before a lower band of another, the group decides inside a band, a short pair is
  in the middle band; the ranking is made at the build, a fetch writes no score and the corpus's rows keep their groups;
- the model's links replace the statistical ones, and a compound found in a sentence is one token in them;
- scores are kept, read again on a rebuild and asked again under a new pin.
Without the model a pack is what a0.8.4 built: tests/smart/journey/words-sentmodel.mjs."""
import corpus
from fake_sentmodel import Fake
from fn import test
import json
import os
import scene
import sqlite3
import sys
from test_outside_pack import GV_CREDIT, GV_FORNO, TATOEBA_FORNO, add_outside
from test_wordpack import FILLER_IT
import test_words_bridge as TB
from unittest import mock
import web
import wordmodel
import wordpack
import wordsense

W = scene.LOADED["words-rules"]
Case, on = W.Case, W.on

def meta_of(c):
    return dict(c.execute("SELECT key, value FROM meta"))




class FaIt(W.Tree):
    """fa-it built with a made-up model: every pair scores 0.85 but those named."""

    material = TB.Bridged.material

    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(wordmodel, "THRESHOLD_MIN_SCORED", 5),):
            p.start()
            self.after(p.stop)

    def builder(self, english=True, model=None, again=False):
        if not again:
            self.material(english)
        # (before the builder is made: a pack writes down the rules it was made by, lib/madeof.py)
        for p in (mock.patch.object(wordpack, "ALIGN_MIN_PAIRS", 8), mock.patch.object(wordpack, "ALIGN_MIN_FREE_MB", 0),
                  mock.patch.object(wordpack, "RULE_NO_MEANING_FEW", False),
                  mock.patch.object(wordsense, "FUNCTION_WORDS", 5)):
            p.start()
            self.after(p.stop)
        b = wordpack._Builder("fa", "it", lambda *_a: None, None, None)
        b.missing = {} if english else {"sentences:fa-en": "no network", "sentences:en-it": "no network",
                                        "dictionary:en": "no network"}
        b.sm_choice = model if model is not None else False
        try:
            b.run(wordpack.path_for("fa", "it"))
        finally:
            b.model_close()
        c = wordpack.open("fa", "it")
        self.after(c.close)
        return b, c

    def linked(self, b, src, dst, en, word):
        toks = b.sent_toks(src)
        got = b.align_sentence(toks, dst, en, b.cpd_finds(toks), src=src)
        self.look.ok(got is not None, (src, dst, en))
        keys, dt, links = got
        return sorted({dt[j][0] for i, j in links if keys[i] == word})


@test("the model: a pivoted pair under the threshold is out and a direct one of the same score stays")
@on(FaIt)
def _(t, me):
    fake = Fake(scores={(TB.PIVOT[0], TB.PIVOT[1]): 0.2, (TB.SCREENSHOT[0], TB.SCREENSHOT[1]): 0.2})
    b, c = me.builder(model=fake)
    m = json.loads(meta_of(c)["model"])
    # fa-it has a few dozen direct pairs: its threshold comes from its two English legs (all 0.85 here)
    me.look.eq((m["used"], m["threshold_from"], m["threshold"]), (True, "english", 0.85), m)
    me.look.eq(m["pivots_out"], 1, m)
    me.look.eq(json.loads(meta_of(c)["check"])["pivots_out"], 1)
    srcs = {r[0] for r in c.execute("SELECT src FROM sent")}
    me.look.lacks(TB.PIVOT[0], srcs)
    me.look.has(TB.SCREENSHOT[0], srcs)
    # no alignment either: the pivots that trained the pair's model are ten, not eleven
    me.look.eq(json.loads(meta_of(c)["has"])["aligned_pivots"], 10)
    # the legs' scores are kept in the legs' own corpora, the pivots' in the pair's
    for pair, want in ((("fa", "en"), True), (("en", "it"), True), (("fa", "it"), True)):
        s = sqlite3.connect(corpus.path_for(*pair))
        me.look.eq(bool(s.execute("SELECT COUNT(*) FROM mscore").fetchone()[0]), want, pair)
        s.close()


@test("the model: without the model the pivot stays")
@on(FaIt)
def _(t, me):
    b, c = me.builder()
    me.look.has(TB.PIVOT[0], {r[0] for r in c.execute("SELECT src FROM sent")})
    me.look.eq(json.loads(meta_of(c)["has"])["aligned_pivots"], 11)
    me.look.eq(json.loads(meta_of(c)["model"]), {"used": False, "why": "off"})
    me.look.eq(json.loads(meta_of(c)["check"])["pivots_out"], 0)


@test("the model: the model's links replace the statistical ones")
@on(FaIt)
def _(t, me):
    # the made-up model links قهوه to "oggi" in the pair with no English: the statistical aligner said "caffè"
    fake = Fake(lexicon={"قهوه": "oggi"})
    b, _c = me.builder(model=fake)
    me.look.eq(me.linked(b, TB.NO_ENGLISH[0], TB.NO_ENGLISH[1], None, "قهوه"), ["oggi"])
    b2, _c = me.builder()
    me.look.eq(me.linked(b2, TB.NO_ENGLISH[0], TB.NO_ENGLISH[1], None, "قهوه"), ["caffè"])


@test("the model: a compound is one token in the links")
@on(FaIt)
def _(t, me):
    fake = Fake(lexicon={"سفارش دادم": "ordinato"})
    b, _c = me.builder(model=fake)
    me.look.eq(me.linked(b, TB.SCREENSHOT[0], TB.SCREENSHOT[1], None, "سفارش دادن"), ["ordinato"])
    asked = [it for items, _layer in fake.calls["links"] for it in items if it["a"] == TB.SCREENSHOT[0]]
    me.look.ok(asked)
    groups = [[asked[0]["a"][s:e] for s, e in g] for g in asked[0]["a_spans"]]
    me.look.has(["سفارش", "دادم."[:-1]], groups, groups)
    me.look.eq(fake.calls["links"][0][1], wordmodel.MODEL_LAYER)
    # the pair's page: the meaning the model gives the compound in its own sentence
    me.look.ok(fake.closed is False)


@test("the model: per word the model aligns its first sentences only")
@on(FaIt)
def _(t, me):
    every = Fake()
    me.builder(model=every)
    one = Fake()
    with mock.patch.object(wordmodel, "MODEL_LINKS_PER_WORD", 1):
        b, _c = me.builder(model=one)
    asked = [sum(len(items) for items, _l in f.calls["links"]) for f in (every, one)]
    me.look.ok(asked[1] < asked[0], asked)
    me.look.eq(b.model_ids, None)


@test("the model: scores are reused on a rebuild and asked again under a new pin")
@on(FaIt)
def _(t, me):
    one = Fake(pin="fake-1")
    me.builder(model=one)
    asked = sum(len(x) for x in one.calls["score"])
    me.look.ok(asked > 0)
    two = Fake(pin="fake-1")
    _b, c = me.builder(model=two, again=True)
    m = json.loads(meta_of(c)["model"])
    me.look.eq(sum(len(x) for x in two.calls["score"]), 0, m)
    me.look.eq(m["asked"]["scores"], 0, m)
    me.look.ok(m["asked"]["scores_kept"] > 0, m)
    t.eq(two.calls["links"], [], "the links are kept too")
    three = Fake(pin="fake-2")
    _b, c = me.builder(model=three, again=True)
    me.look.ok(sum(len(x) for x in three.calls["score"]) > 0)
    s = sqlite3.connect(corpus.path_for("fa", "it"))
    me.look.eq({r[0] for r in s.execute("SELECT DISTINCT pin FROM mscore")}, {"fake-2"})
    s.close()


@test("the model: a rebuild with the scores kept builds the same pack")
@on(FaIt)
def _(t, me):
    """A person who builds a pack again on a computer with the sentence model gets the pack the first build made:
    the second asks the model nothing ("scores": 0, "links": 0 in meta `model`'s `asked`) because the kept scores
    are read, and those are the scores the pack is made of -- the second model here would score the pivoted pair
    0.85 and keep it, the first scored it 0.2 and left it out.  Every table equal; meta equal but `built` and
    `model`'s `asked` and `seconds`, which say how the work was done."""
    def pack(c):
        out = {}
        for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"):
            out[t] = [tuple(r) for r in c.execute('SELECT * FROM "%s" ORDER BY rowid' % t)]
        meta = dict(out.pop("meta"))
        meta.pop("built", None)
        m = json.loads(meta.pop("model"))
        asked = m.pop("asked")
        m.pop("seconds", None)
        return out, meta, m, asked

    _b, c = me.builder(model=Fake(scores={(TB.PIVOT[0], TB.PIVOT[1]): 0.2}))
    first = pack(c)
    c.close()
    two = Fake(pin="fake-1")                        # the same pin; asked, it would keep the pivoted pair
    _b, c = me.builder(model=two, again=True)
    second = pack(c)
    me.look.eq(sum(len(x) for x in two.calls["score"]), 0)
    me.look.ok(first[3]["scores"] > 0, first[3])
    me.look.eq((second[3]["scores"], second[3]["links"]), (0, 0), second[3])
    me.look.eq(second[3]["scores_kept"], first[3]["scores"] + first[3]["scores_kept"], second[3])
    me.look.lacks(TB.PIVOT[0], {r[0] for r in c.execute("SELECT src FROM sent")})
    me.look.eq(sorted(first[0]), sorted(second[0]))
    for x in sorted(first[0]):
        me.look.eq(first[0][x], second[0][x], "table %s differs" % x)
    me.look.eq(first[1], second[1])
    me.look.eq(first[2], second[2])


@test("the model: a stopped build keeps what it scored and the next asks only the rest")
@on(FaIt)
def _(t, me):
    # B's step can be stopped and resumed: what was scored before Stop is kept, and the next build asks the rest
    import download

    class Stopping(Fake):
        def score(self, pairs):
            if len(self.calls["score"]) >= 2:
                raise download.Cancelled()
            return super().score(pairs)
    with mock.patch.object(wordmodel, "SCORE_CHUNK", 5):
        first = Stopping()
        with me.look.raises(download.Cancelled):
            me.builder(model=first)
        me.look.eq(bool(os.path.isfile(wordpack.path_for("fa", "it"))), False)
        kept = 0
        for pair in (("fa", "en"), ("en", "it"), ("fa", "it")):
            s = sqlite3.connect(corpus.path_for(*pair))
            try:
                kept += s.execute("SELECT COUNT(*) FROM mscore").fetchone()[0]
            except sqlite3.OperationalError:
                pass
            s.close()
        me.look.eq(kept, 10)
        again = Fake()
        _b, c = me.builder(model=again, again=True)
        m = json.loads(meta_of(c)["model"])
        me.look.eq(m["asked"]["scores_kept"], 10, m)
        me.look.lacks([], again.calls["score"])


class ItEn(W.Tree):
    """it-en with Global Voices (group 2) beside Tatoeba (group 0)."""

    def setUp(self):
        super().setUp()
        web.answers((".", web.REFUSED))
        for p in (mock.patch.object(wordpack, "RULE_NO_MEANING_FEW", False),
                  mock.patch.object(wordpack, "RULE_LEVEL1_LENGTH", False),
                  mock.patch.object(wordmodel, "THRESHOLD_MIN_SCORED", 5)):
            p.start()
            self.after(p.stop)
        self.corpus("it", "en", list(TATOEBA_FORNO) + FILLER_IT, solos=[])
        add_outside("it", "en", [(s, d, "globalvoices", 2, "globalvoices:a:%d" % i, GV_CREDIT, 0)
                                 for i, (s, d) in enumerate(GV_FORNO)],
                    [("globalvoices", 2, "Global Voices", "CC BY 3.0", "pairs", {"name": "Global Voices",
                                                                                 "licence": "CC BY 3.0"})])

    def forno(self, model):
        c = self.build("it", "en", sentence_model=model)
        return [(s["src"], json.loads(s["origin"]).get("collection") or "tatoeba") for s in self.sents(c, "forno")], c


@test("the model: without the model the groups rank as before")
@on(ItEn)
def _(t, me):
    got, c = me.forno(False)
    me.look.eq([x[1] for x in got], ["tatoeba"] * 3 + ["globalvoices"] * 2, got)


@test("the model: a higher band of one collection before a lower band of another")
@on(ItEn)
def _(t, me):
    # Tatoeba's two long forno sentences translated loosely (0.5), Global Voices' faithfully (0.95)
    scores = {TATOEBA_FORNO[0]: 0.5, TATOEBA_FORNO[1]: 0.5, TATOEBA_FORNO[2]: 0.5,
              GV_FORNO[0]: 0.95, GV_FORNO[1]: 0.95}
    got, c = me.forno(Fake(scores=scores))
    # (Tatoeba's short one, last now, is not needed: a 4-word sentence only while a word is short of three)
    me.look.eq(got, [(s, "globalvoices") for s, _d in GV_FORNO[::-1]] +
                     [(s, "tatoeba") for s, _d in TATOEBA_FORNO[:2]], got)
    m = json.loads(meta_of(c)["model"])
    me.look.eq(m["bands"], [0.5, 0.85], m)


@test("the model: the group decides inside a band")
@on(ItEn)
def _(t, me):
    scores = {TATOEBA_FORNO[0]: 0.95, TATOEBA_FORNO[1]: 0.5, TATOEBA_FORNO[2]: 0.5,
              GV_FORNO[0]: 0.95, GV_FORNO[1]: 0.95}
    got, _c = me.forno(Fake(scores=scores))
    me.look.eq(got[0], (TATOEBA_FORNO[0][0], "tatoeba"), got)
    me.look.eq([x[1] for x in got], ["tatoeba"] + ["globalvoices"] * 2 + ["tatoeba"], got)
    me.look.eq(got[-1][0], TATOEBA_FORNO[1][0], got)


@test("the model: a short pair is in the middle band")
@on(ItEn)
def _(t, me):
    b = wordpack._Builder("it", "en", None, None, None)
    b.wm, b.gx, b.model_edges = wordmodel, wordsense.GlossIndex("en"), (0.6, 0.8)
    me.look.eq(b.band_for("Il forno è molto caldo oggi.", "The oven is very hot today.", 0.1), 2)
    me.look.eq(b.band_for("Il forno è molto caldo oggi.", "The oven is very hot today.", 0.9), 0)
    me.look.eq(b.band_for("È caldo.", "It is hot.", 0.1), 1)
    me.look.eq(b.band_for("È caldo.", "It is hot.", 0.99), 1)
    me.look.eq(b.band_for("Il forno è molto caldo oggi.", "Hot.", 0.1), 1)


@test("the model: the ranking is made at the build and a fetch writes no score")
@on(ItEn)
def _(t, me):
    path = corpus.path_for("it", "en")
    fresh = corpus.create(os.path.join(me.dirs["corpus"], "xx-en.db"))
    me.look.eq(bool({"mscore", "mlink"} & {r[0] for r in fresh.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}), False)
    fresh.close()
    s = sqlite3.connect(path)
    before = (s.execute("SELECT * FROM pair ORDER BY id").fetchall(),
              s.execute("SELECT * FROM xpair ORDER BY id").fetchall())
    s.close()
    me.forno(Fake(scores={GV_FORNO[0]: 0.95}))
    s = sqlite3.connect(path)
    after = (s.execute("SELECT * FROM pair ORDER BY id").fetchall(),
             s.execute("SELECT * FROM xpair ORDER BY id").fetchall())
    me.look.eq(before, after)
    me.look.ok(s.execute("SELECT COUNT(*) FROM mscore").fetchone()[0] > 0)
    s.close()


@test("the model: the seam says why the model was not used")
@on(ItEn)
def _(t, me):
    c = me.build("it", "en", sentence_model=None)
    me.look.eq(json.loads(meta_of(c)["model"]), {"used": False, "why": "not installed"})
    data = os.path.join(me.tmp, "fake.json")
    with open(data, "w") as f:
        json.dump({"pin": "env-1", "unknown": ["it"]}, f)
    fake_mod = sys.modules.get("fake_sentmodel")
    with mock.patch.dict(sys.modules, {"sentmodel": fake_mod}), \
            mock.patch.dict(os.environ, {"PARSEH_SENTMODEL_FAKE_DATA": data}):
        c = me.build("it", "en")
        me.look.eq(json.loads(meta_of(c)["model"]), {"used": False, "why": "language not known: it"})
        with open(data, "w") as f:
            json.dump({"pin": "env-1"}, f)
        c = me.build("it", "en")
        m = json.loads(meta_of(c)["model"])
        me.look.eq((m["used"], m["pin"]), (True, "env-1"), m)
