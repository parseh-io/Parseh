# SPDX-License-Identifier: GPL-3.0-or-later
"""A PAIR WITHOUT ENGLISH, AND A COMPOUND IN A SENTENCE (the Words door, a0.8.4), over the words tree with two changes:
Persian-Italian has its own sentences and none of English's material (no fa-en or en-it sentences, no English or Italian
dictionary); Persian-English's pack is THE REAL BUILDER's, from tests/words_compound_fixture.py: «من دیروز آن را برای او
سفارش دادم.», a sentence of دیروز's card whose harder word is the compound سفارش دادن.  What fetches a piece is a stand-in of
four steps a second apart (six for a dictionary)."""
import json
import os
import sqlite3
import time

import scene as sc
from scene import scene, shelf

DAY = "2026-12-13"
CHECK = {"meanings": {"words": 875, "function": 509, "examples": ["non", "il"]}, "helps": {"helps": 1204, "unsaid": 3},
         "aligned": 0, "through_english": False, "compounds": {"found": 17, "kept": 1, "sentences": 2}, "piece_cards": 0,
         "over": ["meanings"]}
TARGET = "من دیروز آن را برای او سفارش دادم."


def words():
    return sc.LOADED["words"]


def meta(path, **more):
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT)")
    c.executemany("INSERT OR REPLACE INTO meta VALUES (?, ?)", more.items())
    c.commit()
    c.close()


@shelf("words-bridge")
def tree(tree):
    import corpus
    import lookup
    import test_words_compound_sentence
    import wordpack
    import words_harness
    words_harness.build(tree)
    t = test_words_compound_sentence.CompoundInASentence("test_persian_sefaresh_dadan")
    t.setUp()
    try:
        t.built("fa")[1].close()
        made = [open(p, "rb").read() for p in (wordpack.path_for("fa", "en"), lookup.path_for("fa"))]
    finally:
        t.doCleanups()
        t.tearDown()
    words_harness.point(tree)
    for p, b in zip((wordpack.path_for("fa", "en"), lookup.path_for("fa")), made):
        with open(p, "wb") as f:
            f.write(b)
    for p in (corpus.path_for("fa", "en"), corpus.path_for("en", "it"), lookup.path_for("en"), lookup.path_for("it")):
        if os.path.isfile(p):
            os.remove(p)
    c = corpus.create(corpus.path_for("fa", "it"))
    c.executemany("INSERT OR REPLACE INTO meta VALUES (?, ?)", (("pairs", "271"), ("built", "2026-12-12")))
    c.commit()
    c.close()


def stand(s, app=False, fails=()):
    """`fails`: the pieces ("dictionary:en") the network does not give."""
    import download
    import getcorpus
    import getdict
    import corpus
    import lookup
    import wordbridge
    import wordpack
    words().stand(s, app)

    def piece(pid, path, progress, cancel, steps):
        for k in range(steps):
            if cancel and cancel():
                raise download.Cancelled()
            if pid in fails:
                raise SystemExit("could not download (<urlopen error [Errno 111] Connection refused>)")
            if progress:
                progress(k, steps, "download")
            time.sleep(1)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        meta(path, built=DAY, pairs="12")

    def sentences(code, gloss="en", keep=False, say=print, progress=None, cancel=None, collections=None):
        piece("sentences:%s-%s" % (code, gloss), corpus.path_for(code, gloss), progress, cancel, 4)
        return 12
    getcorpus.build = sentences
    getdict.build = lambda code, say=print, progress=None, cancel=None, **_k: piece(
        "dictionary:" + code, lookup.path_for(code), progress, cancel, 6)
    plain = wordpack.build

    def built(code, gloss, say=print, progress=None, cancel=None, missing=None, **k):
        path = plain(code, gloss, say=say, progress=progress, cancel=cancel)
        if wordbridge.needs(code, gloss):
            had = {p["id"]: {"built": DAY} if os.path.isfile(p["path"]) else {"missing": (missing or {}).get(p["id"]) or "not on this computer"}
                   for p in wordpack.bridge_pieces(code, gloss)}
            meta(path, bridge=json.dumps(had), check=json.dumps(CHECK), gloss=gloss)
        return path
    wordpack.build = built
    return s


def here(s, _r=None):
    """Which of the pieces' files, and the pack, are on the computer."""
    return [n for n in ("corpus/fa-en.db", "corpus/en-it.db", "dict/en.db", "dict/it.db", "corpus/fa-it.words.db") if (s.tree / n).is_file()]


@scene("words/bridge", shelf="words-bridge")
def bridge(s):
    stand(s)
    s.opens("/words/fa-it/")


bridge.later("what is here")(here)


@scene("words/bridge, no English dictionary", shelf="words-bridge")
def without(s):
    s.fails = ["dictionary:en"]
    stand(s, fails=s.fails)
    s.opens("/words/fa-it/")


without.later("what is here")(here)


@without.later("the English dictionary is got from Settings")
def got(s):
    s.fails.clear()
    meta(str(s.tree / "dict" / "en.db"), built=DAY)


@scene("words/bridge, a device", shelf="words-bridge")
def device(s):
    """What a computer's sync brings: a pack built without the English dictionary, its check over the limit."""
    import corpus
    import shutil
    stand(s, app=True)
    os.remove(corpus.path_for("fa", "it"))
    pack = str(s.tree / "corpus" / "fa-it.words.db")
    shutil.copy(str(s.tree / "corpus" / "fa-en.words.db"), pack)
    meta(pack, gloss="it", check=json.dumps(CHECK), bridge=json.dumps(
        {"sentences:fa-en": {"built": DAY}, "sentences:en-it": {"built": DAY}, "dictionary:en": {"missing": "no network"}}))
    s.opens("/words/fa-it/")


def compound(one_word=False, app=False):
    """دیروز's meaning choice on its sentence with the compound: its other sentences called bad."""
    def go(s):
        W = words()
        stand(s, app)
        c = sqlite3.connect(str(s.tree / "corpus" / "fa-en.words.db"))
        if one_word:
            for i, h in c.execute("SELECT id, help FROM sent WHERE src = ?", (TARGET,)).fetchall():
                one = [dict({k: v for k, v in x.items() if k not in ("pieces", "compound")}, len=len("سفارش")) for x in json.loads(h or "[]")]
                c.execute("UPDATE sent SET help = ? WHERE id = ?", (json.dumps(one, ensure_ascii=False), i))
                c.execute("DELETE FROM compound WHERE sent = ?", (i,))
            c.commit()
        rows = c.execute("SELECT ref, src FROM sent WHERE key = 'دیروز'").fetchall()
        c.close()
        assert TARGET in [r[1] for r in rows], "دیروز's card has lost its sentence"
        W.settings(s, "fa-en", direction="comprehension")
        for ref, src in rows:
            if src != TARGET:
                s.doors.post("/words/api/block", W.pair("fa-en", ref=ref, src=src))
        W.drawn(s, "fa-en", "دیروز", lambda r: r["form"] == 5 and r.get("help"))
        s.opens("/words/fa-en/study")
    return go


scene("words/bridge, a compound", shelf="words-bridge")(compound())
scene("words/bridge, app/a compound", shelf="words-bridge")(compound(app=True))
scene("words/bridge, a harder word", shelf="words-bridge")(compound(one_word=True))
