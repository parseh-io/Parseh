# SPDX-License-Identifier: GPL-3.0-or-later
"""ONE EXERCISE AT A TIME over tests/words_fixes_page_harness.py's Spanish pack: mama with a pictogram and two words of its meaning (rizo, lumo),
tilo whose one sentence is an example of its own Wiktionary entry, hablar with 125 forms."""
import scene as sc
from scene import scene, shelf

ALL = ["meaning", "bank", "typed", "build", "whole", "word", "word_meaning", "picture_word", "picture_choice", "picture_name", "match", "match_pictures"]


@shelf("words-fixes")
def tree(tree):
    import words_fixes_page_harness as H
    import words_harness
    words_harness.point(tree)
    H.build(tree)


def at(name, types, key, form, due=False, app=False, **changes):
    """The study page with only `types` ticked, on `key`: due, or met for the first time."""
    def go(s):
        W = sc.LOADED["words"]
        W.stand(s, app)
        import words_f_harness
        words_f_harness.shelf(s.tree)
        W.settings(s, "es-en", types_off=[t for t in ALL if t not in types], **dict({"direction": "production"}, **changes))
        if due:
            W.put(s, "es-en", key, W.learning(key, 1))
        for k in range(60):
            if not due:
                later = W.mature("sivesi", k)
                later["state"]["due"] = "2099-01-01T09:00:00+00:00"
                W.put(s, "es-en", "sivesi", later)
            r = W.nxt(s, "es-en")
            if r.get("unit") == key and r.get("form") == form:
                break
        else:
            raise AssertionError("%s, type %d: never drawn" % (key, form))
        s.opens("/words/es-en/study")
    scene("words-fixes/" + name, shelf="words-fixes")(go)


at("meaning", ["meaning"], "mama", 5)
at("bank", ["bank"], "tilo", 1, due=True)
at("typed", ["typed"], "mama", 2)
at("app/typed", ["typed"], "mama", 2, app=True)
at("build", ["build"], "mama", 3, build_sentence=True)
at("word", ["word"], "hablar", 6, due=True)
