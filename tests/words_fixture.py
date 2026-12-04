# SPDX-License-Identifier: GPL-3.0-or-later
"""Practice packs made by hand for the Words door's unit tests.

The builder (lib/wordpack.py's build) is another lane's and is not needed: a
pack is wordpack.create(path) and INSERTs, exactly the schema the builder
fills, so these tests pin the contract and not one builder's output."""
import json
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
for p in ("lib", "markdown/app", "markdown/exlex", "markdown"):
    sys.path.insert(0, os.path.join(ROOT, p))
import wordpack                                                # noqa: E402


def W(key, rank, trans=(), *, head=None, pos="", gloss="", forms=(), topics=(), pict=(), sents=(),
      syn=(), level=None):
    """One word of a fixture.  trans: (trans, shown, n, split); sents: dicts with
    src, dst, form, trans?, hit?, whole?, source?, others?, ref?, origin?"""
    return {"key": key, "head": head or key, "rank": rank, "pos": pos, "gloss": gloss,
            "forms": tuple(forms) or (key,), "trans": list(trans), "topics": list(topics),
            "pict": list(pict), "sents": list(sents), "syn": list(syn),
            "level": level or wordpack.level_of(rank)}


def S(src, dst, form, trans="", hit="", *, whole=1, source=1, others=(), ref=None, origin=None, help=()):
    """help: [(word as written, its gloss)], a harder word of the sentence tapped for its meaning"""
    return {"src": src, "dst": dst, "form": form, "trans": trans, "hit": hit, "whole": whole,
            "source": source, "others": list(others), "ref": ref, "origin": origin,
            "help": [list(h) for h in help]}


def SOLO(src, form, no, by="ann", *, sense="one", trans="", help=(), native=False, collection="tatoeba",
         group=1, ref=None, lang="it", origin=None):
    """A sentence with no translation (source 5, PACK_FORMAT 3), as docs/words.md pins its row: no `dst`, no
    `hit`, `whole` 0, `ref` solo:<number>, an origin naming the collection, the number and the author.
    help: [(word as written, its gloss)] -- every other word the pack can gloss."""
    o = origin or {"source": "solo", "collection": collection, "group": group, "licence": "CC BY 2.0 FR",
                   "sense": sense, "tatoeba": [{"no": no, "by": by, "lang": lang}]}
    if native and "native" not in o:
        o["native"] = True
    return S(src, "", form, trans, "", whole=0, source=5, ref=ref or "solo:%d" % no, origin=o, help=help)


def solo_words():
    """Italian words whose sentences have no translation (the improvements' workstream 5):
    `forno` has ONE meaning and no translated sentence at all (its meaning is the dictionary's gloss);
    `riva` has two meanings and only unsorted sentences with no translation (reviews only);
    `gatto`'s own fixture word gets one too, beside its translated pair, in tests that add it."""
    return [
        W("forno", 180, [], pos="noun", gloss="oven", topics=["noun.artifact"], sents=[
            SOLO("Metto la torta nel forno caldo adesso.", "forno", 7001, "lucia", native=True,
                 help=[("Metto", "I put"), ("torta", "cake"), ("caldo", "hot"), ("adesso", "now")]),
            SOLO("Il forno della nonna è molto vecchio.", "forno", 7002, "marco",
                 help=[("nonna", "grandmother"), ("vecchio", "old")])]),
        W("riva", 190, [("shore", "shore", 2), ("bank", "bank", 2)], pos="noun", gloss="shore",
          topics=["noun.artifact"], sents=[SOLO("Camminiamo lungo la riva del fiume.", "riva", 7003, "lucia", sense="several",
                      help=[("fiume", "river")])]),
    ]


_TEMPLATES = {}


def _forget():
    for t in _TEMPLATES.values():
        try:
            os.unlink(t)
        except OSError:
            pass


import atexit                                                  # noqa: E402
atexit.register(_forget)


def make(path, lang, gloss, words, bands=None):
    """The pack at `path`.  Creating a pack's tables costs a second on a disk
    that syncs every statement, so each distinct pack is made once per run and
    copied after."""
    import hashlib
    import shutil
    import sqlite3
    import tempfile
    sig = hashlib.sha1(json.dumps([lang, gloss, words, bands], sort_keys=True).encode()).hexdigest()
    if sig in _TEMPLATES and os.path.isfile(_TEMPLATES[sig]):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        shutil.copyfile(_TEMPLATES[sig], path)
        return sqlite3.connect(path)
    c = _make(path, lang, gloss, words, bands)
    keep = os.path.join(tempfile.gettempdir(), "words-fixture-%s-%d.db" % (sig[:12], os.getpid()))
    shutil.copyfile(path, keep)
    _TEMPLATES[sig] = keep
    return c


def _make(path, lang, gloss, words, bands=None):
    c = wordpack.create(path)
    c.execute("INSERT INTO meta VALUES ('lang', ?)", (lang,))
    c.execute("INSERT INTO meta VALUES ('gloss', ?)", (gloss,))
    c.execute("INSERT INTO meta VALUES ('bands', ?)", (json.dumps(bands or []),))
    # what the pack used, as wordpack counts it: the pair's page says it in words
    used = {"tatoeba": 0, "examples": 0, "chunks": 0, "pivots": 0, "solo": 0}
    for w in words:
        for s in w["sents"]:
            k = {1: "tatoeba", 2: "examples", 3: "chunks", 4: "pivots", 5: "solo"}.get(s["source"])
            if k:
                used[k] += 1
    has = {"numbers": True, "dictionary": True, "examples": True, "topics": True,
           "senses_by": "dictionary+corpus" if gloss == "en" else "corpus", "used": used,
           "topics_by": {"wiktionary": 0, "wordnet": sum(1 for w in words if w["topics"]),
                         "arasaac": 0, "shelf": 0},
           "pictograms": "en" if any(w["pict"] for w in words) and lang != "en" else False,
           # the words a sentence with no translation helps (the pair's page says how many)
           "solo_words": sum(1 for w in words if any(s["source"] == 5 for s in w["sents"]))}
    c.execute("INSERT INTO meta VALUES ('has', ?)", (json.dumps(has),))
    n = 0
    for w in words:
        c.execute("INSERT INTO word VALUES (?,?,?,?,?,?,?,?)",
                  (w["key"], w["head"], w["pos"], w["rank"], w["level"], 1 if " " in w["head"] else 0,
                   w["gloss"], len(w["sents"])))
        for f in w["forms"]:
            c.execute("INSERT INTO form VALUES (?,?)", (f, w["key"]))
        for t in w["trans"]:
            t = tuple(t) + (0,) * (4 - len(t))
            c.execute("INSERT INTO trans VALUES (?,?,?,?,?,?)", (w["key"], t[0], t[1], t[2], -1, t[3]))
        for o in w["syn"]:
            c.execute("INSERT INTO syn VALUES (?,?)", (w["key"], o))
        for t in w["topics"]:
            c.execute("INSERT INTO topic VALUES (?,?,?)", (w["key"], t, "wordnet"))
        for p in w["pict"]:
            p = tuple(p)
            c.execute("INSERT INTO pict VALUES (?,?,?,?)", (w["key"], p[0], p[1] if len(p) > 1 else 1,
                                                             p[2] if len(p) > 2 else 0))
        for s in w["sents"]:
            n += 1
            at = s["src"].find(s["form"])
            assert at >= 0, (s["src"], s["form"])
            origin = s["origin"] if s["origin"] is not None else (
                {"tatoeba": [{"no": 1000 + n, "by": "ann", "lang": lang},
                             {"no": 5000 + n, "by": "bob", "lang": gloss}]} if s["source"] == 1 else {})
            helps = []
            for word, gloss_ in s.get("help") or ():
                h = s["src"].find(word)
                while h >= 0 and at <= h < at + len(s["form"]):          # not inside the word asked
                    h = s["src"].find(word, h + 1)
                assert h >= 0, (s["src"], word)
                helps.append({"key": word.lower(), "at": h, "len": len(word), "gloss": gloss_})
            c.execute("INSERT INTO sent VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (n, w["key"], s["trans"], s["source"], s["src"], s["dst"], s["form"], at,
                       len(s["form"]), s["hit"], w["level"], len(s["src"].split()), s["whole"],
                       s["ref"] or "tatoeba:%d-%d" % (1000 + n, 5000 + n), json.dumps(origin),
                       json.dumps(s["others"]), json.dumps(helps, ensure_ascii=False) if helps else ""))
    c.commit()
    return c


def italian(path, extra=()):
    """A small Italian-English pack: animals and food (topics), a word split by
    translation (banca: bank / bench), synonyms that must never be distractors.
    `extra`: more words (solo_words(), sentences with no translation)."""
    words = [
        W("cane", 120, [("dog", "dog", 4)], pos="noun", gloss="dog", forms=("cane", "cani"),
          topics=["noun.animal"], pict=[(2317, 1, 0)], sents=[
              S("Il cane dorme sul divano rosso.", "The dog sleeps on the red sofa.", "cane", "dog", "dog",
                others=["il", "dormire", "sul", "divano", "rosso"], help=[("divano", "sofa, couch")]),
              S("Ho visto un cane nero ieri sera.", "I saw a black dog last night.", "cane", "dog", "dog",
                others=["ho", "visto", "un", "nero", "ieri", "sera"]),
              S("I cani abbaiano tutta la notte.", "The dogs bark all night long.", "cani", "dog", "dogs",
                others=["i", "abbaiare", "tutta", "la", "notte"]),
              S("Mio fratello ha un cane piccolo.", "My brother has a small dog.", "cane", "dog", "dog",
                others=["mio", "fratello", "ha", "un", "piccolo"], source=4, ref="pivot:1-2-3",
                origin={"via": "fra", "mid": "Mon frère a un petit chien.", "routes": 1,
                        "tatoeba": [{"no": 1, "by": "ann", "lang": "it"}, {"no": 2, "by": "carla", "lang": "fra"},
                                    {"no": 3, "by": "bob", "lang": "en"}]})]),
        W("gatto", 130, [("cat", "cat", 3)], pos="noun", gloss="cat", forms=("gatto", "gatti"),
          topics=["noun.animal"], pict=[(2318, 1, 0)], sents=[
              S("Il gatto mangia il pesce fresco.", "The cat eats the fresh fish.", "gatto", "cat", "cat")]),
        W("topo", 140, [("mouse", "mouse", 3)], pos="noun", gloss="mouse", forms=("topo", "topi"),
          topics=["noun.animal"], pict=[(2319, 1, 0)], sents=[
              S("Il topo corre sotto il tavolo.", "The mouse runs under the table.", "topo", "mouse", "mouse"),
              # one of the learner's own chunks, from a video: the ⓘ sheet names which
              S("un topo molto piccolo e grigio", "a very small grey mouse", "topo", "mouse", "mouse",
                whole=0, source=3, others=["un", "molto", "piccolo", "e", "grigio"], ref="chunk:abc123:1.0",
                origin={"source": "chunk", "kind": "video", "book": "Un video", "slug": "abc123",
                        "place": "1.0"})]),
        W("cavallo", 150, [("horse", "horse", 3)], pos="noun", gloss="horse", forms=("cavallo", "cavalli"),
          topics=["noun.animal"], pict=[(2320, 2, 0), (9999, 1, 1 << 5)], sents=[]),
        W("lupo", 160, [("wolf", "wolf", 1)], pos="noun", gloss="wolf", topics=["noun.animal"],
          pict=[(2321, 1, 1 << 6)]),
        W("pane", 125, [("bread", "bread", 3)], pos="noun", gloss="bread", forms=("pane",),
          topics=["noun.food"], pict=[(2400, 1, 0)], sents=[
              S("Compro il pane ogni mattina presto.", "I buy bread every morning early.", "pane", "bread",
                "bread")]),
        W("mela", 170, [("apple", "apple", 1)], pos="noun", gloss="apple", topics=["noun.food"],
          pict=[(2500, 1, 0)]),
        W("uva", 175, [("grape", "grapes", 1)], pos="noun", gloss="grapes", topics=["noun.food"],
          pict=[(2501, 1, 0)]),
        W("cagnolino", 122, [("dog", "puppy", 2)], pos="noun", gloss="puppy", topics=["noun.animal"]),
        W("banca", 400, [("bank", "bank", 3, 1), ("bench", "bench", 3, 1)], pos="noun", gloss="bank",
          sents=[S("La banca chiude alle cinque oggi.", "The bank closes at five today.", "banca", "bank",
                   "bank"),
                 S("Ho aperto un conto in banca ieri.", "I opened a bank account yesterday.", "banca",
                   "bank", "bank"),
                 S("Ci sediamo sulla banca del parco.", "We sit on the park bench.", "banca", "bench",
                   "bench"),
                 S("La banca di legno è rotta adesso.", "The wooden bench is broken now.", "banca",
                   "bench", "bench"),
                 S("Questa banca è molto vecchia davvero.", "This one is very old indeed.", "banca", "",
                   "")]),
        W("correre", 600, [("run", "run", 3)], pos="verb", gloss="to run", forms=("correre", "corre", "corro"),
          topics=["verb.motion"], sents=[
              S("Ogni giorno corro nel parco vicino.", "Every day I run in the nearby park.", "corro",
                "run", "run")]),
        W("camminare", 610, [("walk", "walk", 3)], pos="verb", gloss="to walk", topics=["verb.motion"],
          forms=("camminare", "cammino")),
        W("saltare", 620, [("jump", "jump", 3)], pos="verb", gloss="to jump", topics=["verb.motion"],
          forms=("saltare", "salto")),
        W("nuotare", 630, [("swim", "swim", 3)], pos="verb", gloss="to swim", topics=["verb.motion"],
          forms=("nuotare", "nuoto")),
    ]
    # cagnolino shares the translation "dog" with cane: a synonym, never a distractor
    words[0]["syn"] = ["cagnolino"]
    return make(path, "it", "en", words + list(extra))


def persian(path):
    """Persian-English: RTL, a word written with the zero-width non-joiner."""
    zw = "‌"
    words = [
        W("سگ", 50, [("dog", "dog", 3)], gloss="dog", pict=[(2317, 1, 0)], sents=[
            S("سگ من در خانه خواب است.", "My dog is asleep at home.", "سگ", "dog", "dog",
              help=[("خواب", "sleep")])]),
        W("میکنم", 60, [("do", "I do", 3)], head="می" + zw + "کنم", gloss="I do",
          forms=("میکنم",), sents=[
              S("من این کار را می" + zw + "کنم امروز.", "I do this work today.", "می" + zw + "کنم", "do", "do")]),
        W("گربه", 70, [("cat", "cat", 3)], gloss="cat"),
        W("موش", 80, [("mouse", "mouse", 3)], gloss="mouse"),
        W("نان", 90, [("bread", "bread", 3)], gloss="bread"),
    ]
    return make(path, "fa", "en", words)


def japanese(path):
    words = [
        W("犬", 40, [("dog", "dog", 3)], gloss="dog", sents=[
            S("犬は庭で寝ています。", "The dog is sleeping in the garden.", "犬", "dog", "dog",
              help=[("庭", "garden")])]),
        W("猫", 45, [("cat", "cat", 3)], gloss="cat"),
        W("鼠", 46, [("mouse", "mouse", 3)], gloss="mouse"),
        W("パン", 47, [("bread", "bread", 3)], gloss="bread"),
    ]
    return make(path, "ja", "en", words)


def turkish(path):
    words = [
        W("ılık", 30, [("warm", "lukewarm", 3)], gloss="lukewarm", forms=("ılık",), sents=[
            S("Ilık su içmek bence daha iyi.", "Drinking lukewarm water is better I think.", "Ilık",
              "warm", "lukewarm")]),
        W("istanbul", 35, [("istanbul", "Istanbul", 3)], head="İstanbul", gloss="Istanbul", sents=[
            S("Yarın İstanbul şehrine gidiyorum ben.", "Tomorrow I am going to Istanbul city.",
              "İstanbul", "istanbul", "Istanbul")]),
        W("su", 36, [("water", "water", 3)], gloss="water"),
        W("ekmek", 37, [("bread", "bread", 3)], gloss="bread"),
    ]
    return make(path, "tr", "en", words)
