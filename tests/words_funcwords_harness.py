#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_funcwords.mjs drives (a0.8.5, TODOs/PROMPT-a0.8.5-words-function-words.md D and C's tap):
tests/words_harness.py's tree -- the real hub -- with a Persian-English practice pack made by THE REAL BUILDER from
tests/test_words_function_words.py's sentences (در the preposition and the door, و, را, «من خوب می دانم …» with the
verb's prefix written apart), and a stand-in analyzer at the build (the door's در read NOUN at a sentence's start,
ADP elsewhere; را PART), so the pack holds `role` rows as a build with the analyzer makes them.

    python3 tests/words_funcwords_harness.py build <tmp>
    python3 tests/words_funcwords_harness.py serve <tmp> <port>
    python3 tests/words_funcwords_harness.py sents <tmp> <code> <gloss> <key>
    python3 tests/words_funcwords_harness.py device <tree>     a device's tree: the same pack, no dictionary, no
                                                               analyzer (tests/app_words_funcwords.mjs)

Never touches the checkout's words/, corpus/, dict/, books/, videos/ or config/ (words_harness.point)."""
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402  (puts lib/ and the rest on the path)
import words_f_harness                                       # noqa: E402

APART = [("من خوب می دانم که دفتر اینجاست.", "I know well that the notebook is here."),
         ("او می داند که من اینجا هستم.", "He knows that I am here.")]


def make_pack(corpus_path, dict_path):
    import analyzer
    import wordpack
    import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import paths; paths.put()  # noqa: E401,E702  (lib/ as for every test: tests/paths.py)
    from test_wordpack import FA, FakeAnalyzer, make_corpus, make_dict
    import test_words_function_words as T
    make_corpus(corpus_path, "fa", T.DAR + T.VA_SENTS + FA + T.RA + APART)
    make_dict(dict_path, T.DICT + [(90, "را", "particle", "marks the definite direct object", []),
                                   (91, "دفتر", "noun", "notebook", [])])
    # the fixture is small: a reading is trusted on two sentences, half of them agreeing
    wordpack.ROLE_MIN, wordpack.ROLE_TRUST = 2, 0.5
    # c) drives a piece written apart: a pack of rules 5 keeps the text as written (a0.8.5's mend joins it at
    # the build, wordpack.RULE_MEND_TEXT; tests/test_words_line_ezafe.py MendAtBuild)
    wordpack.RULE_MEND_TEXT = False
    analyzer.reset([FakeAnalyzer(("fa",), {"در": lambda prev: ("در", "NOUN" if prev == "" else "ADP"),
                                           "را": lambda _p: ("را", "PART")})])
    wordpack.build("fa", "en", say=lambda *_a: None)


def build(tmp):
    import corpus
    import lookup
    import wordpack
    words_harness.build(tmp)
    words_f_harness.shelf(tmp)
    words_f_harness.no_written(tmp)
    for p in (lookup.path_for("fa"), wordpack.path_for("fa", "en")):
        if os.path.isfile(p):
            os.remove(p)
    make_pack(corpus.path_for("fa", "en"), lookup.path_for("fa"))
    print("{}")


def device(tree):
    """A device's tree: the pack its computer's sync brings, and no dictionary and no analyzer: what the cloud says
    of the word here comes from the pack alone."""
    import corpus
    import lookup
    import wordpack
    import wordstore
    tree = Path(tree)
    work = tree.parent / (tree.name + "-make")
    for d in ("corpus", "dict", "words"):
        (work / d).mkdir(parents=True, exist_ok=True)
    corpus.CORPUS_DIR = wordpack.CORPUS_DIR = str(work / "corpus")
    lookup.DICT_DIR = str(work / "dict")
    wordstore.WORDS_DIR = str(work / "words")
    words_f_harness.no_written(work)
    make_pack(corpus.path_for("fa", "en"), lookup.path_for("fa"))
    (tree / "corpus").mkdir(parents=True, exist_ok=True)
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
