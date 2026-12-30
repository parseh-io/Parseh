# SPDX-License-Identifier: GPL-3.0-or-later
"""Glosses Parseh was not sure of, in the glossed Persian book and video (scenes/glosses-row.py): of the book the first three
phrases that have one and the last two, of the video those of its first caption and of its last.  "on a device": the app,
paired with a computer that glosses.  "glosses-review/answered": three phrases of the book, two of the video, and one of a text
of two sentences; an assistant's answers are a step of the scene, and a folder holds five passages."""
import json
import os

import scene as scenes
from scene import scene

BOOK, VIDEO = "root/books/persian/mini-fa", "root/youtube/videos/persian/fA6bK2mQ8sT"


def doubts(tree, few=False):
    import glossjob
    import glossland
    import test_glossdoubt as D
    out = {}
    for surface, where in (("book", str(tree / BOOK)), ("video", str(tree / VIDEO))):
        _c, units = glossland._units(surface, where, *glossjob.whole(surface, where))
        said = [(u, c) for u in units for c in u["chunks"] if c["fa"].strip() and c["vals"]["en"].strip()]
        if few:
            pick = said[:3 if surface == "book" else 2]
        elif surface == "book":
            pick = said[:3] + said[-2:]
        else:
            pick = [(u, c) for u, c in said if u is said[0][0] or u is said[-1][0]]
        out[surface] = [{"at": c["n"] if surface == "book" else u["i"], "fa": c["fa"]} for u, c in pick]
        with open(os.path.join(where, glossjob.RECORD), "w", encoding="utf-8") as f:
            json.dump({"v": 1, "chunks": {"%s#%s" % (u["key"], c["j"]): D.record(c, D.doubt(silent=True)) for u, c in pick}}, f, ensure_ascii=False)
    return out


def at(name, app):
    @scene(name, shelf="glosses-row")
    def _(s):
        import glossreview
        s.door(app=app)
        glossreview.STORE = str(s.tree / "review")
        if app:
            scenes.LOADED["glosses-pages"].partners([{"name": "Study computer", "can": True}])
        s.note("doubts", doubts(s.tree))
        s.note("reader", "/books/persian/mini-fa/reader/")
        s.note("film", "/youtube/v/fA6bK2mQ8sT/")

    @_.later("the folder")
    def folder(s):
        got = list((s.tree / "review").rglob("chunks.jsonl"))
        return [{"asked": [json.loads(x)["fa"] for x in p.read_text(encoding="utf-8").split("\n") if x.strip()], "says": (p.parent / "REVIEW.md").read_text(encoding="utf-8")} for p in got]


at("glosses-review", False)
at("glosses-review/on a device", True)


@scene("glosses-review/answered", shelf="glosses-row")
def answered(s):
    import glossreview
    import test_glossdoubt as D
    import texts
    s.door()
    glossreview.STORE = str(s.tree / "review")
    glossreview.COUNT_MOST = 5
    scenes.LOADED["glosses-pages"].hub_rebuild()
    doubts(s.tree, few=True)
    s.note("reader", "/books/persian/mini-fa/reader/")
    s.note("film", "/youtube/v/fA6bK2mQ8sT/")
    t = s.doors.post("/texts/api/new", {"text": "Il gatto dorme. Il cane abbaia.", "code": "it", "gloss": "en", "title": "Gatto"}).json["text"]
    s.note("text", "/texts/%s/%s/" % (t["folder"], t["id"]))
    texts.keep_sentence("it", "en", "Il gatto dorme.", {"chunks": [{"fa": "Il gatto", "en": "the cat"}, {"fa": "dorme.", "en": "is asleep", "doubt": D.doubt(silent=True)}],
                                                       "by": "parseh", "translation": {"text": "The cat sleeps.", "by": "opus"}}, None)
    texts.keep_sentence("it", "en", "Il cane abbaia.", {"chunks": [{"fa": "Il cane", "en": "the dog"}, {"fa": "abbaia.", "en": "barks"}], "by": "parseh"}, None)


def the_folder(s):
    got, = (s.tree / "review").rglob("chunks.jsonl")
    return got.parent


@answered.later("the folder")
def asked(s):
    d = the_folder(s)
    return {"at": str(d), "asked": [json.loads(x)["fa"] for x in (d / "chunks.jsonl").read_text(encoding="utf-8").split("\n") if x.strip()],
            "says": (d / "REVIEW.md").read_text(encoding="utf-8"), "skill": "answers.jsonl" in (d / "skill" / "SKILL.md").read_text(encoding="utf-8")}


def answers(s, change):
    d = the_folder(s)
    lines = [json.loads(x) for x in (d / "chunks.jsonl").read_text(encoding="utf-8").split("\n") if x.strip()]
    out = [{"id": c["id"], "fa": c["fa"], "en": "AS REVIEWED", "class": "choice", "why": "the other share fits"} if change and not i else {"id": c["id"], "keep": True}
           for i, c in enumerate(lines)]
    (d / "answers.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out), encoding="utf-8")
    return len(lines)


@answered.later("an assistant corrects the first and keeps the rest")
def corrects(s):
    return answers(s, True)


@answered.later("an assistant keeps them all")
def keeps(s):
    return answers(s, False)


@answered.later("is the folder there")
def there(s):
    return bool(list((s.tree / "review").rglob("chunks.jsonl")))


@answered.later("the files")
def files(s):
    return {"book": (s.tree / BOOK / "ch1.tex").read_text(encoding="utf-8"), "video": (s.tree / VIDEO / "annotations.json").read_text(encoding="utf-8")}


@answered.later("glossed before Parseh kept its line")
def older(s):
    import glossjob
    p = s.tree / BOOK / glossjob.RECORD
    doc = json.loads(p.read_text(encoding="utf-8"))
    held = [r for r in doc["chunks"].values() if r.pop("en", None) is not None]
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return len(held)


@answered.later("every phrase glossed by Parseh, one of them changed by a person")
def all_its_own(s):
    import glossjob
    import glossland
    import test_glossdoubt as D
    where = str(s.tree / BOOK)
    _c, units = glossland._units("book", where, *glossjob.whole("book", where))
    said = [(u, c) for u in units for c in u["chunks"] if c["fa"].strip() and c["vals"]["en"].strip()]
    doc = {"v": 1, "chunks": {"%s#%s" % (u["key"], c["j"]): dict(D.record(c), en="what it was" if i == 8 else c["vals"]["en"]) for i, (u, c) in enumerate(said)}}
    with open(os.path.join(where, glossjob.RECORD), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
    return len(said)


@answered.later("asked from another device")
def another(s):
    scenes.LOADED["settings"].let_in()
