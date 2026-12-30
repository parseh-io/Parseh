# SPDX-License-Identifier: GPL-3.0-or-later
"""WHICH SENTENCES THE DOOR MAY USE, AND WHAT IT SHOWS OF THEM: Italian's mela without a sentence of Tatoeba's nor a meaning, its picture here; English
glossed in Persian, dog's sentence with its Persian."""
import sqlite3

import scene as sc
from scene import scene


def shape(s):
    import words_fixture as F
    import words_harness
    import wordpack
    c = sqlite3.connect(wordpack.path_for("it", "en"))
    c.execute("DELETE FROM trans WHERE key = 'mela'")
    c.execute("UPDATE word SET gloss = '' WHERE key = 'mela'")
    c.execute("DELETE FROM topic WHERE topic = 'noun.food' AND key != 'mela'")
    c.commit()
    c.close()
    d = s.tree / "arasaac" / "pictograms"
    d.mkdir(parents=True, exist_ok=True)
    (d / "2500.png").write_bytes(words_harness.PNG)
    F.make(wordpack.path_for("en", "fa"), "en", "fa", [
        F.W("dog", 50, [("سگ", "سگ", 3)], pos="noun", gloss="سگ", sents=[
            F.S("The dog sleeps in the garden.", "سگ در باغ می‌خوابد.", "dog", "سگ", "سگ")]),
        F.W("cat", 55, [("گربه", "گربه", 3)], pos="noun", gloss="گربه"),
        F.W("bird", 56, [("پرنده", "پرنده", 3)], pos="noun", gloss="پرنده"),
        F.W("fish", 57, [("ماهی", "ماهی", 3)], pos="noun", gloss="ماهی")]).close()


def at(name, path, set_up, app=False):
    def go(s):
        W = sc.LOADED["words"]
        W.stand(s, app)
        shape(s)
        set_up(s, W)
        s.opens(path)
    scene("words-sources/" + name, shelf="words")(go)


def dog(s, W):
    """dog met for the first time, as a gap filled from a few words."""
    W.settings(s, "en-fa", direction="production")
    for k in range(1, 60):
        later = W.mature("bread", k)
        later["state"]["due"] = "2099-01-01T09:00:00+00:00"
        W.put(s, "en-fa", "bread", later)
        r = W.nxt(s, "en-fa")
        if r.get("unit") == "dog" and r.get("form") == 1:
            return
    raise AssertionError("dog is never drawn as a gap")


FOOD = "/words/it-en/study?topic=noun.food"
at("Tatoeba only", FOOD, lambda s, W: W.settings(s, "it-en", direction="production", lowest_source=1))
at("a picture card", FOOD, lambda s, W: W.settings(s, "it-en", direction="production", lowest_source=6, pictures=False, cards="flip"))
at("dog", "/words/en-fa/study", dog)
at("app/dog", "/words/en-fa/study", dog, True)
