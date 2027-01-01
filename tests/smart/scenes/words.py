# SPDX-License-Identifier: GPL-3.0-or-later
"""The Words door over tests/words_harness.py's tree (hand-made packs of tests/words_fixture.py): Italian-English with its
sentences, Persian-English behind and without them, Japanese, Catalan and Turkish with sentences and no pack, German
with nothing.  What builds a pack is a stand-in of four steps a second apart (the builder's own tests are the unit
modules'); the network is web.py's."""
import json
import os
import shutil
import sqlite3
import time

from scene import SCENES, scene, shelf

OLD = "2026-01-10T09:00:00+00:00"


@shelf("words")
def tree(tree):
    import words_harness
    words_harness.build(tree)


# ---------------------------------------------------------------- the words' files, as answers would have left them
def mature(head, k, interval=40):
    """`head` studied and due, with `k` answers behind it (the draw of an exercise is seeded by the word, the day and
    the answers: `drawn` asks which k gives the form wanted)."""
    return {"head": head, "trans": "", "level": 1, "rank": 40, "introduced": OLD,
            "state": {"state": "review", "due": "2026-01-11T09:00:00+00:00", "step": 0, "interval": interval, "ease": 2.5,
                      "reps": 6, "lapses": 0, "last_review": OLD},
            "history": [{"at": "2026-01-0%dT09:00:00+00:00" % (1 + i % 9), "rating": "good", "result": "right",
                         "before": "review", "form": 2, "ref": "", "trans": ""} for i in range(k)]}


def learning(head, k):
    return mature(head, k, 3)


def put(s, pair, key, sched):
    import wordstore
    d = s.tree / "words" / pair / "schedule"
    d.mkdir(parents=True, exist_ok=True)
    (d / wordstore.file_of(key)).write_text(json.dumps(sched, ensure_ascii=False), encoding="utf-8")


def pair(p, **more):
    code, gloss = p.split("-")
    return dict({"code": code, "gloss": gloss}, **more)


def nxt(s, p, **flt):
    return s.doors.post("/words/api/next", pair(p, filter=flt)).json


def settings(s, p, **changes):
    s.doors.post("/words/api/settings", pair(p, changes=changes))


def word(s, p, key):
    import urllib.parse
    return s.doors.get("/words/api/word?code=%s&gloss=%s&key=%s" % (*p.split("-"), urllib.parse.quote(key))).json


def drawn(s, p, key, want, make=mature, **more):
    """The first number of answers behind `key` with which the door draws what the test is about."""
    for k in range(60):
        put(s, p, key, dict(make(key, k), **more))
        r = nxt(s, p)
        if r.get("unit") == key and want(r):
            s.note("drawn", {k: v for k, v in r.items() if k not in ("html", "line")})
            return r
    raise AssertionError("%s %s: the wanted exercise is never drawn" % (p, key))


# ---------------------------------------------------------------- the door, with what stands in for the big files
CORE = {"list": "the Swadesh list (207 basic concepts)", "source": "Wiktionary, Appendix:English Swadesh list",
        "licence": "CC BY-SA 4.0", "levels": 2, "concepts": 207, "covered": 151, "seeded": 1, "moved": 40,
        "missing": [{"n": 86, "concept": "guts", "status": "seeded", "word": "interiora"},
                    {"n": 56, "concept": "leaf", "status": "deeper", "word": "foglia", "level": 3}]}


def extract(word_, code, gloss, text, english):
    return (json.dumps({"word": word_, "pos": "noun", "lang_code": code,
                        "senses": [{"glosses": [gloss], "examples": [{"text": text, "english": english}]}]}) + "\n").encode()


def later(label):
    """A step made while a scene is set, for the test to call by its label: each page test has a process of its own, with one scene in it."""
    def put(fn):
        for one in SCENES.values():
            one.steps[label] = lambda _s: fn()
        return fn
    return put


def stand(s, app=False, turkish=None):
    import corpus
    import getfreq
    import lookup
    import serve
    import web
    import wordpack
    import words_fixture
    import words_harness
    import writtensource
    s.door(app=app)
    words_harness.point(s.tree)
    later("what was learnt")(lambda: {d.parent.name: {doc["head"] + ("|" + doc["trans"] if doc.get("trans") else ""): doc for doc in
                                                      (json.loads(f.read_text(encoding="utf-8")) for f in d.glob("*.json"))}
                                      for d in (s.tree / "words").glob("*/schedule")})

    def written_grew(code, gloss):
        """The written entries grew after the pack was built: it is behind them."""
        c = sqlite3.connect(wordpack.path_for(code, gloss))
        has = json.loads(c.execute("SELECT value FROM meta WHERE key = 'has'").fetchone()[0])
        has["written"] = dict(has["written"], digest="before")
        c.execute("UPDATE meta SET value = ? WHERE key = 'has'", (json.dumps(has),))
        c.commit()
        c.close()
    later("the Japanese written entries grew")(lambda: written_grew("ja", "en"))

    def build_pack(code, gloss, say=print, progress=None, cancel=None, **_k):
        for k in range(4):
            if cancel and cancel():
                raise RuntimeError("cancelled")
            say("Reading the sentences (%d of 4)" % (k + 1))
            if progress:
                progress(k, 4)
            time.sleep(1)
        path = wordpack.path_for(code, gloss)
        c = {"it": words_fixture.italian, "fa": words_fixture.persian, "ca": words_fixture.italian,
             "tr": words_fixture.italian}.get(code, words_fixture.japanese)(path)
        meta = {"lang": code, "built": time.strftime("%Y-%m-%d"), "core": json.dumps(CORE), "corpus_built": (corpus.about(code, gloss) or {}).get("built", ""),
                "corpus_cut": str(corpus.cut_rules(code, gloss)),
                "dict_built": (lookup.about(code) or {}).get("built", "") if os.path.isfile(lookup.path_for(code)) else ""}
        # (the written entries a pair has are put down as a build puts them down, wordpack.written_table: whichever pairs
        # Parseh brings them for, a pack just built is not behind them)
        has = json.loads((c.execute("SELECT value FROM meta WHERE key = 'has'").fetchone() or ["{}"])[0] or "{}")
        meta["has"] = json.dumps(dict(has, written=writtensource.stamp(code, gloss) or {}))
        c.executemany("INSERT OR REPLACE INTO meta VALUES (?, ?)", meta.items())
        c.commit()
        c.close()
        return path
    wordpack.build = build_pack
    plan, module = serve.reading_plan, serve._reading_module
    serve.reading_plan = lambda kind, key, fresh=False: {"download": 12 * 1048576, "kept": 30 * 1048576, "disk_peak": 40 * 1048576,
                                                         "solo": 3 * 1048576, "solo_measured": False} if kind == "corpus" else plan(kind, key, fresh)

    class FakeCorpus:
        @staticmethod
        def build(code, gloss="en", keep=False, say=print, progress=None, cancel=None):
            say("downloading")
            time.sleep(1)
            path = corpus.path_for(code, gloss)
            made = corpus.create(path + ".part")
            made.executemany("INSERT OR REPLACE INTO meta VALUES (?, ?)", (("built", "2026-12-09"), ("pairs", "12")))
            made.commit()
            made.close()
            shutil.move(path + ".part", path)
    serve._reading_module = lambda kind, *a, **k: FakeCorpus if kind == "corpus" else module(kind, *a, **k)
    s.web((r"kaikki\.org/.*Catalan", extract("gos", "ca", "dog", "El gos dorm.", "The dog sleeps."), 1),
          (r"kaikki\.org/.*Italian", extract("cane", "it", "dog", "Il cane dorme.", "The dog sleeps."), 1),
          (r"kaikki\.org/.*Turkish", web.LOST if turkish is None else turkish),
          ("^" + getfreq.BASE.replace(".", r"\."), web.REFUSED))
    return s


def at(name, path, set_up=None, app=False):
    """The scene words/<name>; `app`: its twin words/app/<name> too, the same on a phone's Parseh in the app mode."""
    for a, n in ((False, "words/" + name), (True, "words/app/" + name))[:2 if app else 1]:
        def go(s, a=a):
            stand(s, a)
            if set_up:
                set_up(s)
            s.opens(path)
        scene(n, shelf="words")(go)


for p in ("it-en", "de-en", "ja-en", "fa-en", "ca-en", "tr-en"):
    at(p, "/words/%s/" % p, app=p == "it-en")
at("hub", "/")
at("door", "/words/")


def two_glosses(s):
    """Italian glossed in French too: "glossed in French" beside its English pair."""
    import words_fixture
    import wordpack
    words_fixture.italian(wordpack.path_for("it", "fr")).close()
    put(s, "it-fr", "cane", mature("cane", 1))
    put(s, "it-en", "cane", mature("cane", 1))
    put(s, "fa-en", "نان", mature("نان", 1))


at("every language", "/words/?all", two_glosses)
for w in ("cane", "topo"):
    at("word " + w, "/words/it-en/word/" + w, app=True)


# ---------------------------------------------------------------- a day of study
def studied(s):
    """The word added by hand first, then a new word."""
    settings(s, "it-en", cards="flip")
    s.doors.post("/words/api/add-confirm", pair("it-en", word="mela", meaning="apple"))


at("study", "/words/it-en/study", studied, app=True)


def study(name, p, set_up, app=False):
    at(name, "/words/%s/study" % p, set_up, app)


def new_cloze(s):
    settings(s, "it-en", direction="production", typed=False)
    drawn(s, "it-en", "cane", lambda r: r["form"] == 1)


study("bank cloze", "it-en", new_cloze, app=True)


def wrong_then_next(s):
    new_cloze(s)
    put(s, "it-en", "pane", mature("pane", 1))


study("bank cloze, another waiting", "it-en", wrong_then_next)


def meaning(s):
    settings(s, "it-en", direction="comprehension")
    drawn(s, "it-en", "cane", lambda r: r["form"] == 5)


study("choice", "it-en", meaning)


def persian_new(s):
    """A Persian word never met with a sentence of its own: the pair's seed moved till one is drawn."""
    settings(s, "fa-en", direction="production")
    for k in range(1, 61):
        m = mature("نان", k)
        m["state"]["due"] = "2099-01-01T09:00:00+00:00"
        put(s, "fa-en", "نان", m)
        r = nxt(s, "fa-en")
        if r.get("form") == 1 and r.get("sentence") and "خواب" in json.dumps(r.get("help") or [], ensure_ascii=False):
            return
    raise AssertionError("no seed gives the dog's sentence")


study("fa new", "fa-en", persian_new)


def full(s):
    settings(s, "it-en", direction="production", cards="typed")
    drawn(s, "it-en", "cane", lambda r: r["form"] == 4 and "red sofa" in r["markdown"])


study("full sentence", "it-en", full, app=True)


def typed(s, **more):
    settings(s, "it-en", direction="production", cards="typed")
    drawn(s, "it-en", "cane", lambda r: r["form"] == 2 and "first-letter" in r["markdown"], learning, **more)


study("typed blank", "it-en", typed, app=True)


def typed_and_another(s):
    put(s, "it-en", "pane", mature("pane", 1))
    settings(s, "it-en", direction="production", cards="typed")
    for k in range(60):
        put(s, "it-en", "cane", learning("cane", k))
        r = nxt(s, "it-en")
        if r["unit"] == "cane" and r["form"] == 2:
            return
    raise AssertionError("cane's typed blank is never drawn first")


study("typed blank, another waiting", "it-en", typed_and_another)


def kept(s):
    settings(s, "it-en", direction="production", cards="typed")
    s.doors.post("/words/api/form1", pair("it-en", word="cane", on=True))
    import wordstore
    f = s.tree / "words" / "it-en" / "schedule" / wordstore.file_of("cane")
    was = json.loads(f.read_text(encoding="utf-8"))
    put(s, "it-en", "cane", dict(mature("cane", 2), form1=was["form1"]))


study("chosen, not typed", "it-en", kept)


def pictured(s):
    settings(s, "it-en", direction="production", cards="typed")
    drawn(s, "it-en", "cane", lambda r: (r.get("origin") or {}).get("pictogram"), learning)


study("pictogram", "it-en", pictured, app=True)


def mine(s):
    """A word added with a meaning of the learner's, and a review due."""
    put(s, "it-en", "cane", mature("cane", 1))
    s.doors.post("/words/api/add-confirm", pair("it-en", word="uva", meaning="a bunch of grapes", own=True))


study("added, typed by me", "it-en", mine)


def japanese(form):
    def go(s):
        import wordpack
        import words_fixture
        words_fixture.japanese(wordpack.path_for("ja", "en")).close()
        settings(s, "ja-en", direction="production", build_sentence=True, typed=False)
        drawn(s, "ja-en", "犬", lambda r: r["form"] == form)
    return go


study("ja bank cloze", "ja-en", japanese(1))
study("ja build", "ja-en", japanese(3))


def spoken(s):
    settings(s, "fa-en", direction="production", typed=True, cards="typed")
    drawn(s, "fa-en", "نان", lambda r: r["form"] == 6 and r["direction"] == "production", learning)


study("fa typed", "fa-en", spoken)


def fa_meaning(s):
    settings(s, "fa-en", direction="comprehension", typed=True, cards="typed")
    drawn(s, "fa-en", "گربه", lambda r: r["form"] == 6 and r["judge_lang"] == "en")


study("fa meaning", "fa-en", fa_meaning, app=True)


def fa_blank(s):
    settings(s, "fa-en", direction="production", typed=False)
    drawn(s, "fa-en", "سگ", lambda r: r["form"] == 1 and "\ntext: [[[w]]" in r["markdown"], learning)


study("fa blank", "fa-en", fa_blank)


def two_levels(s):
    put(s, "it-en", "gatto", mature("gatto", 0))


at("level 2", "/words/it-en/study?level=2", two_levels, app=True)


def shelf_moved(s):
    c = sqlite3.connect(str(s.tree / "corpus" / "it-en.words.db"))
    c.executemany("INSERT OR REPLACE INTO meta VALUES (?, ?)", (("shelf_read", '{"video:abc123": [1, "x", "Un video"]}'),
                                                                ("shelf", '{"video:abc123": "Un video"}')))
    c.commit()
    c.close()


at("it-en, shelf moved", "/words/it-en/", shelf_moved)
at("it-en, chosen 3", "/words/it-en/", lambda s: settings(s, "it-en", lowest_source=3))
at("hub, a review due", "/", lambda s: put(s, "it-en", "cane", mature("cane", 1)))


def one_met(s):
    s.doors.post("/words/api/add-confirm", pair("it-en", word="zzqparola", meaning="a made-up word", own=True))
    r = nxt(s, "it-en")
    s.doors.post("/words/api/answer", pair("it-en", unit=r["unit"], reps=r["post"]["reps"],
                                           outcome=dict(form=r["post"]["form"], result="right", ref=r["post"]["ref"], trans=r["post"]["trans"])))


at("it-en, one met", "/words/it-en/", one_met)
