#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""What tests/app_words_own.mjs puts on its two installs: an Italian-English practice pack as it is PUBLISHED (built by the
real builder from tests/words_shelf_fixture.py's sentences, split and joined again by lib/packpublish.py), and the fixture's
videos.

    python3 tests/words_own_harness.py pack <dest>               the joined pack, at <dest>
    python3 tests/words_own_harness.py video <videos> <id> <title>   a glossed video on a shelf
    python3 tests/words_own_harness.py many <videos> <n> <chunks>    n of them, long: many0, many1 ...
    python3 tests/words_own_harness.py refs <corpus>             what the own file there holds, as JSON"""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths                                                    # noqa: E402
paths.put()
import words_shelf_fixture as SF                                # noqa: E402

NEW = [("Il cane mangia la pasta con il formaggio.", "The dog eats the pasta with cheese."),
       ("Una volpe guarda il gatto da lontano.", "A fox watches the cat from afar."),
       ("La volpe corre nel bosco ogni notte.", "The fox runs in the wood every night.")]


def pack(dest):
    import corpus
    import lookup
    import packpublish
    import wordpack
    import wordstore
    import books
    import ytpages
    from test_wordpack import make_corpus, make_dict
    tmp = tempfile.mkdtemp(prefix="parseh-own-")
    try:
        d = {k: os.path.join(tmp, k) for k in ("corpus", "dict", "words", "books", "videos")}
        for x in d.values():
            os.makedirs(x)
        with patch.object(corpus, "CORPUS_DIR", d["corpus"]), patch.object(wordpack, "CORPUS_DIR", d["corpus"]), \
                patch.object(lookup, "DICT_DIR", d["dict"]), patch.object(wordstore, "WORDS_DIR", d["words"]), \
                patch.object(books, "BOOKS_DIR", d["books"]), patch.object(ytpages, "VIDEOS", d["videos"]):
            rows, entries = SF.corpus_and_dict()
            make_corpus(corpus.path_for("it", "en"), "it", rows)
            make_dict(lookup.path_for("it"), entries + [(30, "il", "article", "the", ["la", "lo"]),
                                                        (31, "una", "article", "a", ["un"])])
            wordpack.build("it", "en", say=lambda *_a: None, sentence_model=False)
            got = packpublish.split(wordpack.path_for("it", "en"), os.path.join(tmp, "out"), "it-en-2027-01-02", "a0.8.11",
                                    [{"id": "sentences", "sha256": "ab"}], [])
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            packpublish.join(got["words"], dest, **{k: got[k] for k in ("pict", "sounds") if got.get(k)})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return {}


def refs(folder):
    path = os.path.join(folder, "it-en.chunks.db")
    if not os.path.isfile(path):
        return {"there": False, "sents": [], "lacks": [], "titles": [], "whole": False}
    c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        m = dict(c.execute("SELECT key, value FROM meta"))
        return {"there": True, "whole": m.get("left", "0") == "0" == m.get("choosing", "0"), "titles": [t for (t,) in c.execute("SELECT topic FROM title")], "sents": sorted([k, r, t, tgt] for k, r, t, tgt in c.execute("SELECT key, ref, trans, dst FROM sent")),
                "lacks": sorted({w for (w,) in c.execute("SELECT word FROM lacks")})}
    finally:
        c.close()


if __name__ == "__main__":
    what, args = sys.argv[1], sys.argv[2:]
    if what == "pack":
        out = pack(*args)
    elif what == "refs":
        out = refs(*args)
    elif what == "many":
        for i in range(int(args[1])):
            SF.video(args[0], "many%d" % i, "Un film lungo %d" % i, [
                ("Il gatto %d del film %d guarda il cane numero %d nel parco." % (n, i, n * 7),
                 "Cat %d of film %d watches dog number %d in the park." % (n, i, n * 7)) for n in range(int(args[2]))])
        out = {}
    else:
        SF.video(args[0], args[1], args[2], NEW)
        out = {}
    print(json.dumps(out, ensure_ascii=False))
