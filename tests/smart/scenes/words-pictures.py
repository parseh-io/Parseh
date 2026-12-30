# SPDX-License-Identifier: GPL-3.0-or-later
"""EXERCISES WITH PICTURES.  "words-pictures": tests/words_pictures_harness.py's Persian pack by the real builder, pictograms matched by MEANING (far, full,
feather); "words-picture": tests/words_picture_harness.py's eight Persian and eight Spanish words, each with its picture."""
import json

import scene as sc
from scene import scene, shelf

ALL = ["meaning", "bank", "typed", "build", "whole", "word", "word_meaning", "picture_word", "picture_choice", "picture_name", "match", "match_pictures"]
LATER = "2099-06-01T09:00:00+00:00"
FA = ["داخل", "بیرون", "بالا", "پایین", "کنار", "جلو", "پشت", "میان"]
ES = ["mama", "mape", "malo", "masi", "maru", "mata", "mano", "mave"]


@shelf("words-pictures")
def by_meaning(tree):
    import words_harness
    import words_pictures_harness as H
    words_harness.point(tree)
    H.build(tree)


@shelf("words-picture")
def eight(tree):
    import words_harness
    import words_picture_harness as H
    words_harness.point(tree)
    H.build(tree)


def stand(s, app):
    W = sc.LOADED["words"]
    W.stand(s, app)
    import words_f_harness
    words_f_harness.shelf(s.tree)
    return W


def met(s, W, p, words, but):
    for u in words:
        if u != but:
            m = W.mature(u.split("|")[0], 3)
            m["state"]["due"] = LATER
            W.put(s, p, u, dict(m, trans=u.partition("|")[2]))


def draw(s, W, p, unit, want, tries=120):
    for k in range(tries):
        W.put(s, p, unit, dict(W.mature(unit.split("|")[0], k), trans=unit.partition("|")[2]))
        r = W.nxt(s, p)
        if r.get("unit") == unit and want(r):
            return r
    return None


FORMS = {"picture_word": 7, "picture_choice": 8, "picture_name": 8}


def meaning(ty, unit, app):
    def go(s):
        W = stand(s, app)
        W.settings(s, "fa-en", types_off=[t for t in ALL if t != ty], new_per_day=0)
        met(s, W, "fa-en", json.loads((s.tree / "units.json").read_text(encoding="utf-8")), unit)
        sc.LOADED["words"].later("never")(lambda: [u for u in ("پیش", "بخش") if draw(s, W, "fa-en", u, lambda r: "arasaac-" in str(r.get("markdown")), 12)])
        r = draw(s, W, "fa-en", unit, lambda r: r["form"] == FORMS[ty] and "arasaac-" in str(r.get("markdown")))
        assert r, "%s of %s: never drawn" % (ty, unit)
        s.note("answer", r.get("answer"))
        s.opens("/words/fa-en/study")
    return go


for app in (False, True):
    a = "app/" if app else ""
    for ty, units in (("picture_word", ("دور", "پر|full", "پر|feather")), ("picture_choice", ("خانه", "کتاب")), ("picture_name", ("خانه", "کتاب"))):
        for u in units:
            scene("words-pictures/%s%s %s" % (a, ty, u), shelf="words-pictures")(meaning(ty, u, app))

    def match(s, app=app):
        W = stand(s, app)
        W.settings(s, "fa-en", types_off=[t for t in ALL if t not in ("match_pictures", "picture_word")], new_per_day=0)
        met(s, W, "fa-en", ["دور", "پر|full", "خانه", "کتاب"], "دور")
        assert draw(s, W, "fa-en", "دور", lambda r: r["form"] == 10 and "arasaac-" in str(r.get("markdown"))), "no match with pictures is drawn"
        s.opens("/words/fa-en/study")
    scene("words-pictures/%smatch" % a, shelf="words-pictures")(match)

    def word_page(s, app=app):
        stand(s, app)
        s.opens("/words/fa-en/word/%D9%BE%D8%B1")
    scene("words-pictures/%sa word's page" % a, shelf="words-pictures")(word_page)

    for p, words in (("fa-en", FA), ("es-en", ES)):
        for name, types, want, more in (
                ("choice", ["picture_choice"], lambda r: r["form"] == 8, {}), ("name", ["picture_name"], lambda r: r["form"] == 8, {}),
                ("typed", ["picture_word"], lambda r: r["form"] == 7 and r["graded"] == "auto", {"cards": "typed"}),
                ("card", ["picture_word"], lambda r: r["form"] == 7 and r["graded"] == "self", {"cards": "flip"}),
                ("match", ["match_pictures", "picture_word"], lambda r: r["form"] == 10 and r["match"].get("pictures"), {})):
            def go(s, app=app, p=p, words=words, types=types, want=want, more=more):
                W = stand(s, app)
                W.settings(s, p, types_off=[t for t in ALL if t not in types], **dict({"direction": "production"}, **more))
                met(s, W, p, words, words[0])
                if types == ["match_pictures", "picture_word"] or draw(s, W, p, words[0], want, 1) is None:
                    assert draw(s, W, p, words[0], want), "never drawn"
                s.opens("/words/%s/study" % p)
            scene("words-picture/%s%s %s" % (a, p, name), shelf="words-picture")(go)
