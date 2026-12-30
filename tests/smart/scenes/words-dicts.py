# SPDX-License-Identifier: GPL-3.0-or-later
"""THE DICTIONARY'S ENTRIES IN A PACK (tests/words_dicts_fixture.py): banca with two taught lines, cane with five entries, gatto whose meaning no
entry names, uva taught by its gloss; en-fa stays a pack built before the entries were kept."""
import scene as sc
from scene import scene, shelf


@shelf("words-dicts")
def tree(tree):
    import words_dicts_fixture as F
    A().tree(tree)
    F.add(str(tree / "corpus" / "it-en.words.db"))
    for p in ("fa-en", "en-it", "ja-en"):
        F.add_all(str(tree / "corpus" / (p + ".words.db")))


def A():
    return sc.LOADED["words-after"]


C, P = {"direction": "comprehension"}, {"direction": "production"}


def at(name, p, key=None, n=5, how="mature", path="study", app=False, unit=None, text="", **changes):
    def go(s):
        A().stand(s, app)
        if key:
            A().draw(s, p, unit or key, lambda r: r["form"] == n and text in str((r.get("sentence_view") or {}).get("text")), how, **changes)
        s.opens("/words/%s/%s" % (p, path))
    scene("words-dicts/" + name, shelf="words-dicts")(go)


at("cane 5", "it-en", "cane", text=" cane ", **C)
at("app/cane 5", "it-en", "cane", app=True, text=" cane ", **C)
at("banca 5", "it-en", "banca", unit="banca|bank", **C)
at("cane 1", "it-en", "cane", 1, "kept", **P)
at("gatto 2", "it-en", "gatto", 2, "learning", **P)
at("cane 4", "it-en", "cane", 4, **P)
at("ja 3", "ja-en", "犬", 3, build_sentence=True, typed=False, **P)
at("fa 6", "fa-en", "نان", 6, "learning", **C)
at("en 9", "en-it", "run", 9, practice="recall")
at("an older pack", "en-fa", "dog", 5, **C)
at("banca", "it-en", path="word/banca")
at("dog, an older pack", "en-fa", path="word/dog")
at("the pair", "it-en", path="")
at("the pair, an older pack", "en-fa", path="")
