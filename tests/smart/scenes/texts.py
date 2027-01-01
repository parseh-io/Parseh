# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TEXTS SHELF (lib/texts.js): one Italian text of four sentences in two paragraphs, all glossed; a Persian and a Chinese one
of one sentence; "in the app", a computer it is paired with, and things another app shares to Parseh (lib/answers.py)."""
import scene as scenes
from scene import scene

FOUR = "Il gatto dorme. Il cane abbaia.\n\nLa luna sorge. Il sole tramonta."


def kept(s, code, text, sentences, title):
    import texts
    t = s.doors.post("/texts/api/new", {"text": text, "code": code, "gloss": "en", "title": title}).json["text"]
    for sentence, chunks in sentences.items():
        texts.keep_sentence(code, "en", sentence, {"chunks": [dict(c, signs={}) for c in chunks], "by": "parseh"}, None)
    return s.note(code, "/texts/%s/%s/" % (t["folder"], t["id"]))


def fill(s, app):
    import glossreview
    s.door(app=app)
    glossreview.STORE = str(s.tree / "review")
    if app:
        import syncjobs
        scenes.LOADED["glosses-pages"].partners([{"name": "Study computer", "can": True, "levels": ["dictionary"]}])
        syncjobs._CAPS["aaaa0"]["caps"].update(own_missing=["it"])
    kept(s, "fa", "او به خانه رفت.", {"او به خانه رفت.": [{"fa": "او به خانه", "en": "he … home"}, {"fa": "رفت.", "en": "went"}]}, "خانه")
    s.note("new", "/texts/%s/%s/" % tuple((lambda t: (t["folder"], t["id"]))(s.doors.post("/texts/api/new", {
        "text": "Piove.", "code": "it", "gloss": "en", "title": "Piove"}).json["text"])))
    kept(s, "zh", "我看书。", {"我看书。": [{"fa": "我看书。", "en": "I read a book"}]}, "书")
    s.opens(kept(s, "it", FOUR, {
        "Il gatto dorme.": [{"fa": "Il gatto", "en": "the cat"}, {"fa": "dorme.", "en": "is asleep"}],
        "Il cane abbaia.": [{"fa": "Il cane", "en": "the dog"}, {"fa": "abbaia.", "en": "barks"}],
        "La luna sorge.": [{"fa": "La luna", "en": "the moon"}, {"fa": "sorge.", "en": "rises"}],
        "Il sole tramonta.": [{"fa": "Il sole", "en": "the sun"}, {"fa": "tramonta.", "en": "sets"}]}, "Quattro frasi"))


@scene("texts")
def computer(s):
    fill(s, False)


@scene("texts/in the app")
def app(s):
    fill(s, True)


def folder(s):
    """What the review's folder holds: the chunks asked, and the part REVIEW.md names."""
    import json
    got, = (s.tree / "review").rglob("chunks.jsonl")
    return {"asked": [json.loads(x)["fa"] for x in got.read_text(encoding="utf-8").split("\n") if x.strip()],
            "says": (got.parent / "REVIEW.md").read_text(encoding="utf-8")}


computer.later("the folder")(folder)


SHARED = "Il treno parte alle otto. Non fare tardi!"


@scene("texts/shared")
def shared(s):
    """Another app shares a text and an answer to the app, no page waiting."""
    s.door(app=True)
    send(s, "text alone", SHARED)
    send(s, "answer alone", '```json\n{"captions": []}\n```')
    send(s, "book", "parola " * 4000)


def send(s, key, body):
    r = s.doors.post("/__answers/incoming?name=", body.encode("utf-8"), headers={"Content-Type": "text/plain"})
    return s.note(key, r.json["open"])


@shared.later("a page waits, and both are shared again")
def again(s):
    s.doors.put("/__drafts/add%3Avideo", {"value": {"i": 6, "waiting": {"href": "/m/videos/add/", "title": "Gatti", "what": "Add a video"}}})
    return [send(s, "text, a page waits", SHARED), send(s, "answer, a page waits", '{"captions": []}')]


@shared.later("what is still offered as an answer")
def offered(s):
    return len([a for a in s.doors.get("/__answers/?for=x").json["answers"]])
