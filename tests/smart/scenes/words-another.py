# SPDX-License-Identifier: GPL-3.0-or-later
"""ANOTHER SENTENCE FOR THE SAME WORD, AND YOUR OWN SENTENCES ON THE STUDY PAGE (a0.8.5), over the words tree with the packs of
tests/words_another_harness.py: Spanish-English (perro, level 1, four sentences, one a video's; gato, level 2, one), and
Arabic-English (كلب, three)."""
import json

import scene as sc
from scene import scene, shelf

SRC, DST = "Mi perro come pan.", "My dog eats bread."


@shelf("words-another")
def tree(tree):
    import words_another_harness
    words_another_harness.build(tree)


def W():
    return sc.LOADED["words"]


def at(name, path, set_up, app=False):
    for a, n in ((False, "words-another/" + name), (True, "words-another/app/" + name))[:2 if app else 1]:
        def go(s, a=a):
            W().stand(s, a)
            set_up(s)
            s.opens(path)
        scene(n, shelf="words-another")(go).later("what is blocked")(
            lambda s: list(json.loads((s.tree / "words" / "es-en" / "blocked.json").read_text(encoding="utf-8"))["refs"]))


def level(p, n, topic=""):
    return lambda s: W().settings(s, p, direction="comprehension", new_per_day=50, own_sentences_first=True,
                                  study_choice={"topic": topic, "levels": [n]})


def own(meaning, typed):
    """One sentence of the person's own for perro: a meaning typed by them, or the pack's."""
    def go(s):
        r = s.doors.post("/words/api/own-save", W().pair("es-en", src=SRC, dst=DST, id=None, words=[
            {"at": 3, "len": 5, "meaning": meaning, "own": typed, "ties": [[3, 3]]}]))
        assert r.status == 200, r.json
        s.note("mine", r.json["id"])
        level("es-en", 1)(s)
    return go


at("four sentences", "/words/es-en/study", level("es-en", 1), app=True)
at("one sentence", "/words/es-en/study", level("es-en", 2, "animal"))
at("a cram", "/words/es-en/study?topic=animal&cram=all", level("es-en", 2, "animal"))
at("right to left", "/words/ar-en/study", level("ar-en", 1))
at("own, typed", "/words/es-en/study", own("doggy", True))
at("own, the pack's meaning", "/words/es-en/study", own("dog", False))
