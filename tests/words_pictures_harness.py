#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_pictures.mjs drives (a0.8.5, a word's picture is a picture of the meaning its card teaches):
tests/words_harness.py's tree -- the real hub -- with a Persian-English pack BUILT by lib/wordpack.py from the owner's
four words of tests/test_words_pictures.py (his dictionary's entries of پیش, دور, پر and بخش, and his ARASAAC lists'
pictograms of them, each a PNG of its own colour in the tree's arasaac/), and a house and a book for a match of four.

    python3 tests/words_pictures_harness.py build <tmp>
    python3 tests/words_pictures_harness.py serve <tmp> <port>

Never touches the checkout's words/, corpus/, dict/, arasaac/ or config/ (words_harness.point)."""
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "lib"))
import words_harness                                         # noqa: E402


def build(tmp):
    import corpus
    import lookup
    import wordpack
    import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import paths; paths.put()  # noqa: E401,E702  (lib/ as for every test: tests/paths.py)
    from test_wordpack import FA, make_corpus, make_dict
    from test_words_pictures import DICT, PICTS, ROWS
    from words_f_harness import square
    words_harness.build(tmp)
    for p in (lookup.path_for("fa"), corpus.path_for("fa", "en"), wordpack.path_for("fa", "en")):
        if os.path.isfile(p):
            os.remove(p)
    make_dict(lookup.path_for("fa"), DICT)
    make_corpus(corpus.path_for("fa", "en"), "fa", ROWS + FA)
    ara = tmp / "arasaac"
    for loc, at in (("fa", 0), ("en", 1)):
        words = {str(p): [{"k": k, "t": t} for k, t in kw[at]] for p, kw in PICTS.items()}
        (ara / ("index.%s.json" % loc)).write_text(json.dumps({"format": 1, "locale": loc, "words": words},
                                                              ensure_ascii=False), encoding="utf-8")
    (ara / "pictograms.json").write_text(json.dumps({"format": 1, "pictograms": {str(p): {"f": 0} for p in PICTS}}),
                                         encoding="utf-8")
    for n, pid in enumerate(sorted(PICTS)):
        (ara / "pictograms" / ("%d.png" % pid)).write_bytes(square(n))
    wordpack.build("fa", "en", say=lambda *_a: None)
    # the pack's units, for the page test's schedules (a word in units of its own: پر|full, پر|feather)
    import sqlite3
    import wordgen
    c = sqlite3.connect(wordpack.path_for("fa", "en"))
    units = []
    for (key,) in c.execute("SELECT key FROM word ORDER BY rank"):
        um = wordgen.unit_map(c, key)
        trans = [t for (t,) in c.execute("SELECT trans FROM trans WHERE key = ?", (key,))]
        if not um or any(t not in um for t in trans):
            units.append(key)
        units += ["%s|%s" % (key, u) for u in sorted(set(um.values()))]
    c.close()
    (tmp / "units.json").write_text(json.dumps(units, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "build":
        words_harness.point(tmp)
        build(tmp)
    else:
        words_harness.serve_it(tmp, int(sys.argv[3]))
