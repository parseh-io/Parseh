# SPDX-License-Identifier: GPL-3.0-or-later
"""Decks of exercises on a computer (page/exercises-desk.mjs, -study, -bulk, -linked, -from-page): each scene a store of
its own, made through the deck's own door.  Only an exercise with errors is written straight to disk: no door takes one."""
import base64
import json
import os
import secrets
from datetime import datetime, timezone

import scene as S
from scene import scene

D = S.LOADED["exercises-decks"]
SALAM, KETAB = "[سلام]{tl}", "[کتاب]{tl}"


def ex(kind, *lines):
    return "\n".join([":::exercise " + kind, *lines, ":::"])


FLASH = ex("flashcard", "card-type: vocab", "target: " + SALAM, "meaning: hello")
CAT = ex("flashcard", "card-type: vocab", "target: [گربه]{tl}", "meaning: cat")
MATCH = ex("match-translations", "prompt: Match them", "explanation-incorrect: " + SALAM + " is a greeting", "- " + SALAM + " => hello", "- " + KETAB + " => book")
MATCH_PIC = MATCH.replace("prompt: Match them\n", "prompt: Match them\nimage: images/cat.png\nimage-answer: images/dog.png\n")
FILL = ex("fill-blanks", "prompt: Fill it", "text: [[slot]] means hello", "- [slot] " + SALAM, "- [ ] " + KETAB)
PICK = ex("single-choice", "prompt: Pick the greeting", "- [x] " + SALAM, "- [ ] " + KETAB)
ORDER = ex("order-sentences", "prompt: Put them in order", "- [1] first", "- [2] second", "- [3] third")
TRUE = ex("true-false", "prompt: True or false?", "- " + SALAM + " is a greeting => true")
YES = ex("yes-no", "prompt: Yes or no?", "- Is " + KETAB + " a book? => yes")
TYPED = ex("fill-blanks", "prompt: Type it", "text: [[w]] means hello", "answer-mode: typed", "hint: first-letter", "- [w] " + SALAM)
TRANS = ex("translate-sentence", "prompt: Translate it", "text: The book.", "- [x] " + KETAB, "- [x] [این کتاب]{tl}")
MYSTERY = ex("mystery-type", "prompt: What is this?")
DOC = "---\ntitle: Greetings doc\ntarget: fa\n---\n\nSome text.\n\n" + ex("true-false", "prompt: Judge it", "- " + SALAM + " is a greeting => true", "- " + KETAB + " is water => false") + "\n"
NOTE = "---\ntitle: Arabic grammar notes\ntarget: ar\n---\n\n" + ex("true-false", "prompt: صح أم خطأ", "- [نعم]{tl} means yes => true", "- [لا]{tl} means yes => false") \
    + "\n\n" + ex("single-choice", "prompt: أي كلمة تعني نعم؟", "- [ ] [لا]{tl}", "- [x] [نعم]{tl}") + "\n"
NOTES = "/books/arabic/grammar/notes"
PNG_A = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
PNG_B = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=")


def desk(s, app=False):
    os.environ["PATH"] = ""                         # what a scene asks for starts no program
    return s.door(app=app)


def deck(s, name, lang, exercises, note="deck"):
    return D.deck(s, name, lang, [e if isinstance(e, tuple) else (e, []) for e in exercises], note)


def broken(s, path, markdown=MYSTERY):
    """An exercise written past validation, as an older or a hand-edited store may hold one."""
    import decks
    ident, stamp = secrets.token_hex(6), datetime.now(timezone.utc).isoformat(timespec="microseconds")
    folder = decks.deck_dir(*path.split("/")) / "items"
    folder.mkdir(exist_ok=True)
    (folder / (ident + ".json")).write_text(json.dumps({"id": ident, "created": stamp, "updated": stamp, "markdown": markdown, "footnotes": "", "origin": None}), encoding="utf-8")
    return ident


def put(s, address, data, kind="image/png"):
    r = s.doors.raw("POST", address, data, {"host": "127.0.0.1:8000", "content-type": kind, "content-length": str(len(data))})
    if r.status not in (200, 201):
        raise AssertionError(address + ": " + r.text)
    return r.json


def document(s, markdown, base="/studio", note="doc"):
    meta = s.doors.post(base + "/api/docs", {"markdown": markdown}).json["meta"]
    s.note(note, meta["id"])
    return meta


def copied(s, path, meta, ordinal, subtype, **more):
    r = s.doors.post("/exercises/api/decks/%s/copy" % path, dict({"doc_id": meta["id"], "ordinal": ordinal, "subtype": subtype, "updated": meta["updated"]}, **more))
    if r.status != 201:
        raise AssertionError(r.text)
    return r.json


def grammar_book(s):
    """A book on the shelf, for the notes beside it."""
    book = s.tree / "root" / "books" / "arabic" / "grammar"
    book.mkdir(parents=True)
    (book / "book.json").write_text(json.dumps({"title": "Arabic grammar", "lang": "ar"}), encoding="utf-8")


def four(s):
    """Four decks: Persian practice (five exercises, one of them learning and due, one with errors, one copied from a
    document), Persian study (four new, one with errors), Arabic basics (one copied from notes beside a book), an empty one."""
    import clock
    desk(s)
    p = deck(s, "Persian practice", "fa", [ex("single-choice", "prompt: Pick the right one", "- [ ] wrong", "- [x] right"), FLASH,
                                           ex("match-translations", "prompt: Match them", "- " + SALAM + " => hello", "- " + KETAB + " => book")], "practice")
    copied(s, p, document(s, DOC), 1, "true-false")
    broken(s, p)
    clock.set("2026-01-15T08:55:00")
    s.doors.post("/exercises/api/decks/%s/review" % p, {"item": s.notes["practice-ids"][2], "rating": "again", "result": False, "reps": 0})
    clock.move(300)
    d = deck(s, "Persian study", "fa", [ex("single-choice", "prompt: Choose the greeting", "- [ ] " + KETAB, "- [x] " + SALAM), FLASH], "study")
    broken(s, d)
    s.doors.post("/exercises/api/decks/%s/items" % d, {"markdown": ex("true-false", "prompt: True or not?", "- The sky is green => false", "- Water is wet => true")})
    a = deck(s, "Arabic basics", "ar", [ex("single-choice", "prompt: اختر", "- [x] نعم", "- [ ] لا")], "arabic")
    grammar_book(s)
    copied(s, a, document(s, NOTE, NOTES, "note"), 1, "true-false", source=NOTES)
    deck(s, "Empty deck", "fa", [], "empty")


for name, where in (("the decks", ""), ("a deck", "deck/persian/persian-practice/"), ("a deck from notes", "deck/arabic/arabic-basics/"),
                    ("studying", "deck/persian/persian-study/study")):
    @scene("exercises/desk: " + name)
    def at(s, where=where):
        four(s)
        s.opens("/exercises/" + where)


@scene("exercises/desk: no deck")
def none(s):
    desk(s)
    s.opens("/exercises/")


def one(name, exercises, page="study", title=None, lang="fa", more=None):
    @scene("exercises/desk: " + name)
    def at(s):
        desk(s)
        path = deck(s, title or name.capitalize(), lang, exercises)
        if more:
            more(s, path)
        s.opens("/exercises/deck/%s/%s" % (path, page))


def the_pictures(s, path):
    for name, data in (("cat.png", PNG_A), ("dog.png", PNG_B)):
        put(s, "/exercises/api/decks/%s/images?name=%s" % (path, name), data)


one("a wrong match", [MATCH_PIC, FILL], more=the_pictures)
one("typed answers", [TYPED, TRANS])
one("typed answers, cramming", [TRANS], "cram?all=1")
one("an order", [ORDER])
one("slow answers", [PICK, TRUE, YES])
one("two tabs", [PICK, YES])
one("a deck of one card", [CAT], "")


def elsewhere(s, path):
    """Cards made in a book and in a video, each with where it was made: what can be linked is kept, the rest dropped."""
    made = []
    for markdown, origin in (
            (PICK, {"book": "/books/persian/tale", "label": "3.2", "title": "A tale", "url": "/books/persian/tale/reader/#p3.2", "page": "dropped"}),
            (TRUE, {"video": "abc_DEF-123", "time": 65.9, "label": "1:05", "title": "A film"}),
            (YES, {"book": "/books/persian/other", "url": "javascript:alert(1)", "label": "<b>7</b>"}),
            (CAT, {"video": "abc_DEF-123", "url": "//evil.example/watch", "time": -4}),
            (MATCH, {"video": "abc_DEF-123", "time": 65, "label": "1:05", "url": "https://www.youtube.com/watch?v=abc_DEF-123&t=65s"}),
            (FILL, {"video": "abc_DEF-123", "url": "https://www.youtube.com/watch?v=abc_DEF-123"})):
        r = s.doors.post("/exercises/api/decks/%s/items" % path, {"markdown": markdown, "origin": origin})
        made.append((r.json["items"][0] if "items" in r.json else r.json["item"]))
    s.note("made", [[m["id"], m["origin"]] for m in made])
    # one hand-edited past the store's own cleaning: the page links no other computer either
    import decks
    f = decks.deck_dir(*path.split("/")) / "items" / (made[3]["id"] + ".json")
    kept = json.loads(f.read_text(encoding="utf-8"))
    kept["origin"]["url"] = "/\\evil.example/x"
    f.write_text(json.dumps(kept), encoding="utf-8")


one("made elsewhere", [], "", more=elsewhere)

RICH = "\n".join([":::exercise flashcard", "card-type: jolly", "front-primary: |", "  ### " + SALAM, "", "  ![a greeting](images/pic.png){width=60 align=center}", "", "  ![said slowly](audio/salam.mp3)",
                  "front-secondary: salām, the everyday greeting[^n1]", "back-primary: |", "  **hello** — said on arriving", "", "  | when | what is said |", "  |---|---|", "  | morning | [صبح بخیر]{tl} |",
                  "  | any hour | " + SALAM + " |", "", "  - to a friend", "  - to a stranger", "", "  > The reply is the same word.", "back-secondary: |", "  see the note", "", "  [^n1]: the long a of the Persian word", ":::"])


def picture(width=320, height=200):
    """A plain picture of that size, as a PNG."""
    import struct
    import zlib
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))  # noqa: E731
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)) + part(b"IDAT", zlib.compress((b"\0" + b"\x90" * width) * height)) + part(b"IEND", b"")


def rich(s, path):
    put(s, "/exercises/api/decks/%s/images?name=pic.png" % path, picture())
    put(s, "/exercises/api/decks/%s/audio?name=salam.mp3" % path, b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x64" + b"\0" * 413, "audio/mpeg")
    r = s.doors.post("/exercises/api/decks/%s/items" % path, {"markdown": RICH})
    s.note("warnings", r.json["warnings"])


one("a rich card", [], "", more=rich)

FROM = [("notebook one alpha", {"doc_uid": "notebook-one-uid", "doc_id": "notebook-one", "title": "Notebook one"}, "lesson"),
        ("notebook one beta", {"doc_uid": "notebook-one-uid", "doc_id": "notebook-one", "title": "Notebook one"}, "detail"),
        ("notebook two", {"doc_uid": "notebook-two-uid", "doc_id": "notebook-two", "title": "Notebook two"}, "lesson"),
        ("A book-source exercise", {"book": "/books/persian/grammar", "title": "Persian grammar"}, "lesson"),
        ("A video-source exercise", {"video": "provenance-video", "title": "Lesson video"}, "video"), ("A local-source exercise", None, "local")]


def sources(s, path):
    for what, origin, tag in FROM:
        words = what if what.startswith("A ") else "Common provenance: " + what
        s.doors.post("/exercises/api/decks/%s/items" % path, dict({"markdown": PICK.replace("Pick the greeting", words), "tags": [tag]}, **({"origin": origin} if origin else {})))


one("where they came from", [], "", more=sources)

FRUIT, MOON = ex("flashcard", "front: apple", "back: fruit"), ex("flashcard", "front: moon", "back: satellite")
SKY, PAIRS = ex("true-false", "- sky is blue => true"), ex("match-translations", "- cat => feline", "- dog => canine")


def beside(s, path):
    deck(s, "Bulk target", "en", [], "target")


one("many exercises", [FRUIT, MOON, SKY], "", lang="en", more=beside)
one("many exercises, cramming", [FRUIT, MOON, SKY, PAIRS], "", lang="en")


@scene("exercises/desk: a card pasted")
def pasted(s):
    """An empty deck, and a recording cut on a card sheet still waiting in the tray."""
    desk(s)
    path = deck(s, "Clock deck", "en", [])
    s.note("clip", put(s, "/clips/api/upload?kind=audio&hint=wound&lang=en&text=wound", b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x64" + b"\0" * 413, "audio/mpeg")["clip"])
    s.opens("/exercises/deck/%s/" % path)


def pair(word, meaning=None):
    return ex("flashcard", "card-type: vocab", "target: [%s]{tl}" % word, "meaning: " + (meaning or "the " + word), "direction: both-repeat")


def paired(name, words, page="", more=None):
    """A deck of cards that ask both sides: each is two cards, linked.  notes.pairs: [[front, back], ...]"""
    @scene("exercises/desk: " + name)
    def at(s):
        desk(s)
        path = deck(s, "Linked pairs", "fa", [pair(w) for w in words])
        ids = s.notes["deck-ids"]
        s.note("pairs", [ids[i:i + 2] for i in range(0, len(ids), 2)])
        if more:
            more(s, path)
        s.opens("/exercises/deck/%s/%s" % (path, page))


def yesterday(s, path):
    import clock
    clock.set("2026-01-14T09:00:00")
    s.doors.post("/exercises/api/decks/%s/review" % path, {"item": s.notes["pairs"][0][0], "rating": "easy", "result": None, "reps": 0})
    clock.set("2026-01-15T09:00:00")


paired("a pair", ["گربه"])
paired("many pairs", ["مداد", "میز", "خانه", "پنجره", "درخت"])
paired("a pair, studying", ["ماهی"], "study")
paired("a pair, its front answered yesterday", ["ماهی"], "study", yesterday)


@scene("exercises/desk: a document with a pair")
def with_a_pair(s):
    desk(s)
    deck(s, "Linked pairs", "fa", [])
    s.opens("/studio/doc/" + document(s, "---\ntitle: A pair\ntarget: fa\n---\n\n" + pair("گربه") + "\n")["id"])


LESSON = """---
title: Saluti e case
target: it
---

""" + ex("match-translations", "prompt: Match them.", "- [ciao]{tl} => hello", "- [x]{tl} => the letter x") + "\n\n" \
    + ex("flashcard", "card-type: vocab", "target: [casa]{tl}", "meaning: house") + "\n\n> " \
    + ex("true-false", "prompt: In a box", "- [pane]{tl} is bread => true", "- [acqua]{tl} is wine => false").replace("\n", "\n> ") + "\n\n" \
    + ex("single-choice", "prompt: Which is a greeting[^n2]?", "- [x] [ciao]{tl}", "- [ ] [casa]{tl}") + "\n\nA line[^n1].\n\n[^n1]: of the document alone\n[^n2]: said to anyone, at any hour\n"


@scene("exercises/desk: a document with exercises")
def lesson(s):
    """No deck of its language yet, and one of another."""
    desk(s)
    deck(s, "Persian practice", "fa", [PICK], "practice")
    meta = document(s, LESSON)
    s.note("updated", meta["updated"])
    s.opens("/studio/doc/" + meta["id"])


@scene("exercises/desk: a document already copied")
def already(s):
    four(s)
    s.opens("/studio/doc/" + s.notes["doc"])


@scene("exercises/desk: notes beside a book")
def beside_a_book(s):
    four(s)
    put(s, "/exercises/api/decks/%s/images?name=cat.png" % s.notes["arabic"], PNG_A)
    s.doors.post("/exercises/api/decks/%s/items" % s.notes["arabic"], {"markdown": ex("single-choice", "prompt: أي صورة؟", "image: images/cat.png", "- [x] هذه", "- [ ] تلك")})
    s.opens("%s/doc/%s" % (NOTES, s.notes["note"]))


@scene("exercises/desk: a document to load into")
def load_into(s):
    """A deck whose exercise has a picture and a note, and a document that has another picture and another note of the
    same names."""
    four(s)
    src = document(s, "---\ntitle: Source page\ntarget: fa\n---\n\n" + ex("single-choice", "prompt: Which cat?", "image: images/cat.png", "- [x] this one[^n1]", "- [ ] that one") + "\n\n[^n1]: the deck’s own note\n", note="source")
    put(s, "/studio/api/docs/%s/images?name=cat.png" % src["id"], PNG_A)
    mine = deck(s, "To load from", "fa", [])
    s.note("copied", copied(s, mine, src, 1, "single-choice")["item"]["footnotes"])
    doc = s.notes["doc"]
    put(s, "/studio/api/docs/%s/images?name=cat.png" % doc, PNG_B)
    had = s.doors.get("/studio/api/docs/" + doc).json["markdown"]
    s.doors.put("/studio/api/docs/" + doc, {"markdown": had + "\nA line calling a note[^n1].\n\n[^n1]: the document’s own note\n"})
    s.opens("/studio/doc/%s/edit" % doc)


one("an empty deck", [], "")


@scene("exercises/desk: the start page")
def start(s):
    """Three Italian decks, six exercises new in one of them, the others with nothing due."""
    desk(s)
    deck(s, "Italian drills", "it", [ex("true-false", "- [pane]{tl} is bread, %d => true" % n) for n in range(6)])
    deck(s, "Second", "it", [], "second")
    deck(s, "Third", "it", [], "third")
    document(s, DOC)                                # so that Persian is a language of this Parseh
    s.opens("/")


@scene("exercises/desk: three documents")
def three_documents(s):
    """The studio's library: a Persian document and two Italian, one tagged review and one reference."""
    desk(s)
    head = "---\ntitle: %s\ntarget: %s\n---\n\nA line%s\n"
    for note, title, lang, words, tag in (("fa", "Salam", "fa", ".", None), ("other", "Nota", "it", ".", "reference"), ("lesson", "Saluti e case", "it", " of Saluti.", "review")):
        meta = document(s, head % (title, lang, words), note=note)
        if tag:
            s.doors.ask("PATCH", "/studio/api/docs/%s/meta" % meta["id"], {"tags": [tag]})
    s.opens("/studio/")


@scene("exercises/desk: due around a change of the clocks")
def due_days(s):
    """Three exercises answered before the clocks of Rome changed: two due at the hour a day begins on, one at an instant."""
    import decks
    desk(s)
    dues = {"summer": "2026-11-02T04:00:00+02:00", "winter": "2027-03-28T04:00:00+01:00", "instant": "2026-11-02T03:00:00Z"}
    path = deck(s, "Due days", "fa", [ex("true-false", "- it is %s => true" % what) for what in dues])
    folder = decks.deck_dir(*path.split("/")) / "schedule"
    folder.mkdir(exist_ok=True)
    for what, ident in zip(dues, s.notes["deck-ids"]):
        s.note(what, ident)
        (folder / (ident + ".json")).write_text(json.dumps({"state": {"state": "review", "due": dues[what], "interval": 13, "ease": 2.5, "reps": 3, "lapses": 0, "step": 0}, "history": []}), encoding="utf-8")
    s.opens("/exercises/deck/%s/" % path)
