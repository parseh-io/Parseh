#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_bridge_page.mjs drives (a0.8.4, the Words alignment brief's A, D4-D5 and F2, the pages' side):
tests/words_harness.py's tree -- the real hub -- and

  * PERSIAN-ITALIAN with its own sentences (corpus/fa-it.db) and none of English's material: no corpus/fa-en.db, no
    corpus/en-it.db, no dict/en.db, no dict/it.db.  Its card lists the four pieces with their sizes (the getters' measured tables);
    a build fetches them through stand-ins of lib/getcorpus.py and lib/getdict.py (a few seconds each, on the bar,
    with Stop), and a file `fail-<piece id>` in the tree makes that piece fail as a network that is not there;
  * PERSIAN-ENGLISH's pack made by THE REAL BUILDER from the builder lane's fixture (tests/words_compound_fixture.py):
    «من دیروز آن را برای او سفارش دادم.», a sentence of دیروز's card whose harder word is the compound سفارش دادن.
    Its corpus is not kept (corpus/fa-en.db would be English's material for Persian-Italian).

A pack the stand-in builds records meta `bridge` (each piece: built, or why it was missing) and a `check` over the
meanings' limit, as a real build of a pair without English would.

    python3 tests/words_bridge_harness.py build <tmp>
    python3 tests/words_bridge_harness.py serve <tmp> <port>
    python3 tests/words_bridge_harness.py sents <tmp> <code> <gloss> <key>
"""
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402  (puts lib/ and the rest on the path)

CHECK = {"meanings": {"words": 875, "function": 509, "examples": ["non", "il"]},
         "helps": {"helps": 1204, "unsaid": 3}, "aligned": 0, "through_english": False,
         "compounds": {"found": 17, "kept": 1, "sentences": 2}, "piece_cards": 0, "over": ["meanings"]}


def build(tmp):
    import corpus
    import lookup
    import wordpack
    words_harness.build(tmp)
    # Persian-English's pack, by the real builder, from the compound fixture, in a tree of its own
    import unittest
    import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import paths; paths.put()  # noqa: E401,E702  (lib/ as for every test: tests/paths.py)
    import test_words_compound_sentence as TC
    t = TC.CompoundInASentence("test_persian_sefaresh_dadan")
    t.setUp()
    try:
        fx, c = t.built("fa")
        c.close()
        pack, fadict = wordpack.path_for("fa", "en"), lookup.path_for("fa")
        got = {"pack": open(pack, "rb").read(), "dict": open(fadict, "rb").read()}
    finally:
        t.doCleanups()
        t.tearDown()
    del unittest
    words_harness.point(tmp)
    with open(wordpack.path_for("fa", "en"), "wb") as f:
        f.write(got["pack"])
    with open(lookup.path_for("fa"), "wb") as f:
        f.write(got["dict"])
    # English's material, and Italian's own dictionary (the gloss language's piece; words_harness makes one)
    for p in (corpus.path_for("fa", "en"), corpus.path_for("en", "it"), lookup.path_for("en"), lookup.path_for("it")):
        if os.path.isfile(p):
            os.remove(p)
    # Persian-Italian's own sentences: here, so the pack can be built
    c = corpus.create(corpus.path_for("fa", "it"))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('pairs', '271')")
    c.execute("INSERT OR REPLACE INTO meta VALUES ('built', '2026-12-12')")
    c.commit()
    c.close()
    print(json.dumps({"target": fx["TARGET"][0], "card": fx["CARD"]}, ensure_ascii=False))


def sents(code, gloss, key):
    import wordpack
    c = sqlite3.connect(wordpack.path_for(code, gloss))
    print(json.dumps([{"ref": r[0], "src": r[1], "trans": r[2]} for r in c.execute(
        "SELECT ref, src, trans FROM sent WHERE key = ? ORDER BY id", (key,))], ensure_ascii=False))


def _write(path, meta_built="2026-12-13"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT)")
    c.execute("INSERT OR REPLACE INTO meta VALUES ('built', ?)", (meta_built,))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('pairs', '12')")
    c.commit()
    c.close()


def serve(tmp, port):
    import download
    import getcorpus
    import getdict
    import wordbridge
    import wordpack

    def piece(pid, path, progress, cancel, steps=4):
        for k in range(steps):
            if cancel and cancel():
                raise download.Cancelled()
            if (tmp / ("fail-" + pid.replace(":", "-"))).exists():
                raise SystemExit("could not download (<urlopen error [Errno 111] Connection refused>)")
            if progress:
                progress(k, steps, "download")
            time.sleep(1)
        _write(path)

    def corpus_build(code, gloss="en", keep=False, say=print, progress=None, cancel=None, collections=None):
        import corpus
        piece("sentences:%s-%s" % (code, gloss), corpus.path_for(code, gloss), progress, cancel)
        return 12

    def dict_build(code, say=print, progress=None, cancel=None, **_k):
        import lookup
        piece("dictionary:" + code, lookup.path_for(code), progress, cancel, steps=6)
    getcorpus.build = corpus_build
    getdict.build = dict_build

    def after(path, code, gloss, missing):
        if not wordbridge.needs(code, gloss):
            return
        rec = {}
        for p in wordpack.bridge_pieces(code, gloss):
            rec[p["id"]] = ({"built": "2026-12-13"} if os.path.isfile(p["path"])
                            else {"missing": missing.get(p["id"]) or "not on this computer"})
        c = sqlite3.connect(path)
        c.execute("INSERT OR REPLACE INTO meta VALUES ('bridge', ?)", (json.dumps(rec),))
        c.execute("INSERT OR REPLACE INTO meta VALUES ('check', ?)", (json.dumps(CHECK),))
        c.execute("UPDATE meta SET value = ? WHERE key = 'gloss'", (gloss,))
        c.commit()
        c.close()
    words_harness.AFTER_BUILD = after
    words_harness.serve_it(tmp, port)


def device(tree):
    """What a device holds for tests/app_words_bridge.mjs: Persian-English's pack of the compound fixture with the
    Persian dictionary (as its computer's sync and Settings bring them), and a Persian-Italian pack built without the
    English dictionary whose check is over its limit -- a device builds nothing, so its card says no material and
    the check's numbers alone."""
    import unittest
    import test_words_compound_sentence as TC
    import wordpack
    import lookup
    tree = Path(tree)
    (tree / "corpus").mkdir(parents=True, exist_ok=True)
    (tree / "dict").mkdir(parents=True, exist_ok=True)
    t = TC.CompoundInASentence("test_persian_sefaresh_dadan")
    t.setUp()
    try:
        _fx, c = t.built("fa")
        c.close()
        pack, fadict = open(wordpack.path_for("fa", "en"), "rb").read(), open(lookup.path_for("fa"), "rb").read()
    finally:
        t.doCleanups()
        t.tearDown()
    del unittest
    (tree / "corpus" / "fa-en.words.db").write_bytes(pack)
    (tree / "corpus" / "fa-it.words.db").write_bytes(pack)
    (tree / "dict" / "fa.db").write_bytes(fadict)
    c = sqlite3.connect(str(tree / "corpus" / "fa-it.words.db"))
    c.execute("UPDATE meta SET value = 'it' WHERE key = 'gloss'")
    c.execute("INSERT OR REPLACE INTO meta VALUES ('bridge', ?)", (json.dumps(
        {"sentences:fa-en": {"built": "2026-12-13"}, "sentences:en-it": {"built": "2026-12-13"},
         "dictionary:en": {"missing": "no network"}}),))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('check', ?)", (json.dumps(CHECK),))
    c.commit()
    c.close()
    print("{}")


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "device":
        device(tmp)
    elif what == "sents":
        words_harness.point(tmp)
        sents(*sys.argv[3:6])
    elif what == "build":
        words_harness.point(tmp)
        build(tmp)
    else:
        serve(tmp, int(sys.argv[3]))
