# SPDX-License-Identifier: GPL-3.0-or-later
"""SENTENCES CUT INTO WORDS BY AN OLDER PARSEH (lib/corpus.py cut_older, lib/recut.py): the Japanese pair of the words shelf, whose
corpus says nothing of how it was cut, on a computer whose Parseh cuts it by rules 2.  The cutter is the test's own: it finds
what the dictionary's longest match does, so nothing here depends on what is installed."""
import scene as sc
from scene import scene


def older(s):
    import corpus
    import lookup
    corpus._cut_here = lambda code: 2 if code == "ja" else 1
    lookup._cutter_words = lambda text, L: []


def pack(s):
    import words_fixture
    import wordpack
    words_fixture.japanese(wordpack.path_for("ja", "en")).close()
    built, build = [], wordpack.build

    def kept(code, gloss, *a, **k):
        import corpus
        built.append([code, gloss, corpus.cut_rules(code, gloss)])
        return build(code, gloss, *a, **k)
    wordpack.build = kept
    sc.LOADED["words"].later("built")(lambda: built)


def at(name, path, app=False, and_=lambda s: None):
    @scene("words-cut/" + name, shelf="words")
    def go(s):
        sc.LOADED["words"].stand(s, app)
        older(s)
        and_(s)
        s.opens(path)


at("pair", "/words/ja-en/")
at("pair, a pack", "/words/ja-en/", and_=pack)
at("Settings", "/settings/reading-help/")
