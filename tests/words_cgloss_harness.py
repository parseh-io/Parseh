#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_cgloss.mjs drives (a0.8.5, the compound in a tapped word's cloud): tests/words_harness.py's
tree -- the real hub -- with practice packs made by THE REAL BUILDER (lib/wordpack.py build):

  * PERSIAN-ENGLISH from tests/words_cgloss_fixture.py: the owner's sentence «من سه ساعت پیش با شما تماس گرفتم.»
    (پیش's card, تماس گرفتن standing in it), فکر می کنم written with a space and with the non-joiner, the same
    compound twice, a sentence whose translation does not carry it; the dictionary with اندازه گرفتن's bare cell;
  * GERMAN-ENGLISH with the separable verb anrufen (tests/test_wordgen_compound.py ANRUFEN: «Ich rufe dich morgen
    früh wieder an.»).

    python3 tests/words_cgloss_harness.py build <tmp>
    python3 tests/words_cgloss_harness.py serve <tmp> <port>
    python3 tests/words_cgloss_harness.py sents <tmp> <code> <gloss> <key>    a word's sentences, as JSON
    python3 tests/words_cgloss_harness.py device <tree>                       a device's tree: the Persian pack, no
                                                                              dictionary (tests/app_words_cgloss.mjs)

Never touches the checkout's words/, corpus/, dict/, books/, videos/ or config/ (words_harness.point, and the
shelf pointed at the tree's root before anything is built)."""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402  (puts lib/ and the rest on the path)
import words_f_harness                                       # noqa: E402


def persian(corpus_path, dict_path=None):
    import words_cgloss_fixture as F
    import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import paths; paths.put()  # noqa: E401,E702  (lib/ as for every test: tests/paths.py)
    from test_wordpack import make_corpus
    make_corpus(corpus_path, "fa", F.ROWS)
    if dict_path:
        F.dictionary(dict_path)


def build(tmp):
    import corpus
    import lookup
    import wordpack
    from test_wordpack import make_corpus, make_dict
    from test_wordgen_compound import ANRUFEN, ANRUFEN_DICT
    words_harness.build(tmp)
    words_f_harness.shelf(tmp)
    words_f_harness.no_written(tmp)
    for p in (lookup.path_for("fa"), wordpack.path_for("fa", "en")):
        if os.path.isfile(p):
            os.remove(p)
    persian(corpus.path_for("fa", "en"), lookup.path_for("fa"))
    make_dict(lookup.path_for("de"), ANRUFEN_DICT)
    make_corpus(corpus.path_for("de", "en"), "de", ANRUFEN)
    for code in ("fa", "de"):
        wordpack.build(code, "en", say=lambda *_a: None)
    print("{}")


def device(tree):
    """A device's tree: the Persian-English pack its computer's sync brings, and NO dictionary (a device that has
    not fetched one): the pack's compounds open offline, a word of no row opens alone."""
    import corpus
    import lookup
    import wordpack
    tree = Path(tree)
    work = tree.parent / (tree.name + "-make")
    for d in ("corpus", "dict", "words"):
        (work / d).mkdir(parents=True, exist_ok=True)
    corpus.CORPUS_DIR = wordpack.CORPUS_DIR = str(work / "corpus")
    lookup.DICT_DIR = str(work / "dict")
    import wordstore
    wordstore.WORDS_DIR = str(work / "words")
    words_f_harness.no_written(work)
    persian(corpus.path_for("fa", "en"), lookup.path_for("fa"))
    wordpack.build("fa", "en", say=lambda *_a: None)
    (tree / "corpus").mkdir(parents=True, exist_ok=True)
    import shutil
    shutil.copy(wordpack.path_for("fa", "en"), str(tree / "corpus" / "fa-en.words.db"))
    shutil.rmtree(str(work))
    print("{}")


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "sents":
        words_harness.point(tmp)
        words_f_harness.sents(*sys.argv[3:6])
    elif what == "build":
        words_harness.point(tmp)
        build(tmp)
    elif what == "device":
        device(tmp)
    else:
        words_f_harness.shelf(tmp)
        words_harness.serve_it(tmp, int(sys.argv[3]))
