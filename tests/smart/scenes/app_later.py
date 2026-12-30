# SPDX-License-Identifier: GPL-3.0-or-later
"""Review later with what another app sent it (docs/later-exchange.md), and the end of a job another computer did."""
from pathlib import Path

from scene import LOADED, scene

FIX = Path(__file__).resolve().parents[2] / "fixtures" / "later-exchange"
KIND = "application/vnd.parseh.later+json"


def files():
    return {n: (FIX / (n + ".parseh-later.json")).read_text(encoding="utf-8") for n in ("sample", "other-sender", "refused-version-2")}


def sent(s):
    """What Example Reader sends, and a flag of a book's own."""
    r = s.doors.ask("POST", "/__later/receive?by=Linux%20computer", files()["sample"].encode(), headers={"Content-Type": KIND}).json
    assert r["added"] == 5, r
    book = s.made()["readers"]["en"]
    s.doors.post("/__later", {"by": "test", "ops": [{"op": "add", "record": {
        "id": "later:book:%s:1.1-1ac09deff425:0:x1" % book, "kind": "book", "ref": book, "lang": "en", "glossLang": "fa", "title": "Mini", "at": 1768467000,
        "where": {"sub": "1.1-1ac09deff425", "k": 0, "para": "1:1", "label": "1.1", "chapter": "Chapter 1"}, "text": "wound the clock", "en": "bound the watch",
        "sentence": "He wound the clock.", "sentenceEn": "ساعت را کوک کرد."}}]})


@scene("later/nothing", shelf="device")
def nothing(s):
    s.door()
    s.opens("/later/")


@scene("later/from another app", shelf="device")
def another(s):
    s.door()
    sent(s)
    s.note("files", files())
    s.note("reader", s.made()["readers"]["en"])
    s.opens("/later/")


@scene("later/shared on a device", shelf="device")
def shared(s):
    """Shared into Parseh by the app: the good file taken in, the one of a newer Parseh refused."""
    LOADED["app"].phone(s)
    for name in ("sample", "refused-version-2"):
        (s.tree / "inbox" / (name + ".parseh-later.json")).write_text(files()[name], encoding="utf-8")
    s.doors.post("/__later/inbox")
    s.note("files", files())
    s.opens("/later/")


THING = "Drawing for a lesson"


@scene("app/a job's end", shelf="device")
def ends(s):
    """What this device asked of a computer ends while it is away, or while a page is open."""
    LOADED["app"].phone(s)
    s.note("thing", THING)
    s.note("editor", "/studio/doc/%s/edit" % s.made()["docs"][0]["id"])


def ended(s, ago):
    import time
    import syncjobs
    at, i = int(time.time()) - ago, "%024x" % (ago + 1)
    syncjobs._doc()["asked"][i] = {"id": i, "kind": "latex-draw", "state": "done", "at": at, "asked_at": at, "taken_by_name": "Desk", "title": THING,
                                   "meta": {"thing": THING, "link": "/m/settings/jobs/"}, "news": True, "drops": []}


ends.later("it ended two minutes ago")(lambda s: ended(s, 120))
ends.later("it ends now")(lambda s: ended(s, 0))


@scene("app/without the optional parts", shelf="device")
def limited(s):
    """An app built without the two optional programs: one reads iPhone pictures, the other divides Chinese into words."""
    import sys
    sys.modules.update(pillow_heif=None, spacy_pkuseg=None)
    LOADED["app"].phone(s)
    s.note("editor", "/studio/doc/%s/edit" % s.made()["docs"][0]["id"])
    s.note("chinese", next(b for b in ("/books/%s/%s/reader/" % (p.parent.parent.name, p.parent.name) for p in s.tree.glob("root/books/chinese/*/book.json"))))
