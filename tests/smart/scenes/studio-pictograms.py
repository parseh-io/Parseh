# SPDX-License-Identifier: GPL-3.0-or-later
"""The frame that looks for a pictogram (page/studio-pictograms.mjs, fn/studio-pictograms.py): tests/pictogram_world.py's set
of 92 -- words in English, Spanish and Persian, a disc for each picture -- whole, in part, or not there at all."""
import os
from pathlib import Path

from scene import scene, shelf

CREDIT = "Pictograms author: Sergio Palao. Origin: ARASAAC (http://www.arasaac.org). License: CC (BY-NC-SA). Owner: Government of Aragon (Spain)"
FILE = {"host": "127.0.0.1:8000", "content-type": "application/octet-stream"}
# what is on the computer once they are fetched, and where they are put when they come later
HERE, AWAY = "arasaac", "arasaac-to-come"


@shelf("studio-pictograms")
def whole(tree):
    import door
    door.paths()
    import pictogram_world
    pictogram_world.install(os.path.join(tree, HERE))


@shelf("studio-pictograms in part")
def part(tree):
    import door
    door.paths()
    import pictogram_world
    pictogram_world.install(os.path.join(tree, HERE), complete=False, pictures=12)


def point(tree):
    """Parseh's pictograms are those of this tree."""
    import arasaacsearch
    import getarasaac
    getarasaac.ARASAAC_DIR = os.path.join(str(tree), HERE)
    getarasaac._FACTS.clear()
    arasaacsearch.forget()


def document(s, title="Houses", body="Una casa.", note="doc"):
    return s.note(note, s.doors.post("/studio/api/docs", {"markdown": "---\ntitle: %s\ntarget: es\n---\n\n%s\n" % (title, body)}).json["meta"]["id"])


def picture(tree, pid):
    return (Path(tree) / HERE / "pictograms" / ("%d.png" % pid)).read_bytes()


@scene("studio/pictograms: the settings", shelf="studio-pictograms")
def settings(s):
    s.door()
    point(s.tree)
    s.opens("/settings/arasaac/")


@scene("studio/pictograms: an editor", shelf="studio-pictograms")
def editor(s):
    s.door()
    point(s.tree)
    s.opens("/studio/doc/%s/edit" % document(s))


@scene("studio/pictograms: an editor, a deck's exercise with one", shelf="studio-pictograms")
def from_a_deck(s):
    d = s.door()
    point(s.tree)
    one = document(s, "Source", ":::exercise single-choice\nprompt: Which house?\nimage: images/arasaac-2317.png {width=20 align=center}\n- [x] la casa\n- [ ] el perro\n:::")
    data = picture(s.tree, 2317)
    d.raw("POST", "/studio/api/docs/%s/images?name=arasaac-2317.png" % one, data, {**FILE, "content-length": len(data)})
    deck = d.post("/exercises/api/decks", {"name": "Houses to load", "lang": "es"}).json["deck"]["path"]
    r = d.post("/exercises/api/decks/%s/copy" % deck, {"doc_id": one, "ordinal": 1, "subtype": "single-choice", "updated": d.get("/studio/api/docs/" + one).json["meta"]["updated"]})
    if "arasaac-2317.png" not in r.text:
        raise AssertionError(r.text)
    s.note("deck", deck)
    s.opens("/studio/doc/%s/edit" % document(s, "Target"))


@scene("studio/pictograms: a deck", shelf="studio-pictograms")
def deck(s):
    d = s.door()
    point(s.tree)
    s.opens("/exercises/deck/%s/" % s.note("deck", d.post("/exercises/api/decks", {"name": "Casa", "lang": "es"}).json["deck"]["path"]))


@scene("studio/pictograms: a document not saved yet", shelf="studio-pictograms")
def new(s):
    s.door()
    point(s.tree)
    s.opens("/studio/new?target=es")


@scene("studio/pictograms: none here", shelf="studio-pictograms")
def none(s):
    s.door()
    (s.tree / HERE).rename(s.tree / AWAY)
    point(s.tree)
    s.opens("/studio/doc/%s/edit" % document(s))


@none.later("they are fetched")
def come(s):
    (s.tree / AWAY).rename(s.tree / HERE)


@scene("studio/pictograms: a part of them here", shelf="studio-pictograms in part")
def in_part(s):
    s.door()
    point(s.tree)
    s.opens("/studio/doc/%s/edit" % document(s))
