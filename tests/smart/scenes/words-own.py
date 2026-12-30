# SPDX-License-Identifier: GPL-3.0-or-later
"""YOUR OWN SENTENCES (a0.8.5, lib/wordsentences.py), over the tree of scenes/words-list.py and the Japanese fixture pack; the
sentence model is a stand-in that answers `ties` (none: as on a computer without it)."""
import hashlib

import scene as sc
from scene import scene, shelf

SRC, DST = "Il cane dorme sulla banca del parco.", "The dog sleeps on the park bench."


@shelf("words-own")
def tree(tree):
    import words_list_harness
    import wordpack
    import words_fixture
    words_list_harness.build(tree)
    words_fixture.japanese(wordpack.path_for("ja", "en")).close()


def stand(s, app=False, ties=None):
    import wordsentences
    sc.LOADED["words"].stand(s, app)
    if ties is not None:
        assert hasattr(wordsentences, "align"), "lib/wordsentences.py asks the sentence model by another name"
        # (a sentence that begins with Oggi has every word one place further on)
        wordsentences.align = lambda *a, **k: {"ok": True, "available": True, "links": [
            [i + any("Oggi" in str(x) for x in [*a, *k.values()]), j] for i, j in ties]}
    d = s.tree / "words" / "it-en" / "schedule"
    sc.LOADED["words"].later("the schedules")(lambda: {f.name: hashlib.sha1(f.read_bytes()).hexdigest() for f in sorted(d.glob("*.json"))})

    def only(name):
        for f in d.glob("*.json"):
            if f.name != name:
                f.unlink()
    sc.LOADED["words"].later("mangia is the one word studied")(lambda: only("mangia.json"))
    return s


def save(s, words, src=SRC, dst=DST, **more):
    r = s.doors.post("/words/api/own-save", sc.LOADED["words"].pair("it-en", src=src, dst=dst, words=words, **more)).json
    assert r.get("ok"), r
    return r


def dog(s):
    save(s, [{"at": 3, "len": 4, "meaning": "dog", "ties": [[4, 3]]}, {"at": 20, "len": 5, "meaning": "bench", "ties": [[27, 5]], "key": "banca"}])


def two(s):
    dog(s)
    save(s, [{"at": 3, "len": 5, "meaning": "cat", "ties": [[4, 3]]}], "Il gatto mangia il pane.", "The cat eats the bread.")


def rebuilt(s):
    """The pack made again, and banca no longer has the meaning "bench" there."""
    import os
    import wordpack
    import words_fixture
    two(s)
    real, path = words_fixture.make, wordpack.path_for("it", "en")

    def without(p, lang, gloss, words, bands=None):
        for w in words:
            if w["key"] == "banca":
                w["trans"] = [("bank", "bank", 3, 0)]
        return real(p, lang, gloss, words, bands)
    words_fixture.make = without
    words_fixture.italian(path + ".new").close()
    os.replace(path + ".new", path)


def at(name, path, set_up=None, ties=None, app=False):
    for a in (False, True)[:2 if app else 1]:
        def go(s, a=a):
            stand(s, a, ties)
            if set_up:
                set_up(s)
            s.opens(path)
        scene("words-own/" + ("app/" if a else "") + name, shelf="words-own")(go)


at("list", "/words/it-en/sentences")
at("new", "/words/it-en/sentences/new", app=True)
at("two", "/words/it-en/sentences", two)
at("rebuilt", "/words/it-en/sentences", rebuilt)
at("the model", "/words/it-en/sentences/new", ties=[[0, 0], [1, 1], [2, 2], [4, 4]], app=True)
at("Persian", "/words/fa-en/sentences/new")
at("Japanese", "/words/ja-en/sentences/new")
