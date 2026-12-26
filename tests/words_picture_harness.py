#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_picture_open.mjs drives (a0.8.4, the word of a picture card opens after the answer):
tests/words_f_harness.py's tree -- the real hub, the Spanish pack of tests/words_f_fixture.py with eight pictograms --
and a PERSIAN pack glossed in English made by hand the same way: eight words of the topic "place", each with a
pictogram of its own (the owner's example, داخل "inside", among them) and a sentence, so every picture type can be
drawn for it; the Persian dictionary knows داخل, and the Persian sentences hold it twice, so the help after the
answer has the readers' entry and the sentences somebody translated to add under the pack's own.

    python3 tests/words_picture_harness.py build <tmp>
    python3 tests/words_picture_harness.py serve <tmp> <port>

Never touches the checkout's words/, corpus/, dict/, books/, videos/ or config/ (words_harness.point)."""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_f_harness                                       # noqa: E402
import words_harness                                         # noqa: E402

PERSIAN = [("داخل", "inside"), ("بیرون", "outside"), ("بالا", "up"), ("پایین", "down"), ("کنار", "beside"),
           ("جلو", "in front"), ("پشت", "behind"), ("میان", "between")]


def persian(path):
    import wordpack
    import words_f_fixture
    from words_fixture import S, W, make
    words = []
    for i, (w, mean) in enumerate(PERSIAN, 1):
        words.append(W(w, i * 10, [(mean, mean, 1)], pos="adverb", gloss=mean, topics=["place"],
                       sents=[S("کتاب %s است." % w, "The book is %s." % mean, w, mean, mean,
                                ref="tatoeba:%d-%d" % (700 + i, 750 + i))],
                       pict=[(words_f_fixture.PICTS[i - 1], 1)], level=1))
    c = make(path, "fa", "en", words, bands=[{"level": 1, "words": len(words), "usable": len(words), "ready": True}])
    c.execute("INSERT OR REPLACE INTO meta VALUES ('rules', ?)", (str(wordpack.PACK_RULES),))
    c.commit()
    return c


# what the readers' door finds for داخل (lib/wordsafter.py dictionary): an entry of the dictionary, and two sentences
DAKHEL_DICT = (90, "داخل", "adverb", "inside, within\ninterior", ["دَاخِل", "dakhel"])
DAKHEL_SENTS = [("کتاب داخل کیف است.", "The book is inside the bag."),
                ("بچه‌ها داخل خانه بازی می‌کنند.", "The children are playing inside the house.")]


def build(tmp):
    import os
    import corpus
    import lookup
    import wordpack
    import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import paths; paths.put()  # noqa: E401,E702  (lib/ as for every test: tests/paths.py)
    from test_wordpack import make_corpus, make_dict
    from test_wordpack_meaning import DUST, DUST_DICT, FA
    words_f_harness.build(tmp)
    for p in (lookup.path_for("fa"), corpus.path_for("fa", "en"), wordpack.path_for("fa", "en")):
        if os.path.isfile(p):
            os.remove(p)
    make_dict(lookup.path_for("fa"), list(DUST_DICT) + [DAKHEL_DICT])
    make_corpus(corpus.path_for("fa", "en"), "fa", DUST + FA + DAKHEL_SENTS)
    persian(wordpack.path_for("fa", "en")).close()


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "build":
        words_harness.point(tmp)
        build(tmp)
    else:
        words_f_harness.shelf(tmp)
        words_harness.serve_it(tmp, int(sys.argv[3]))
