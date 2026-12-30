# SPDX-License-Identifier: GPL-3.0-or-later
"""Documents that link to one another by name (page/studio-names.mjs), and a book's notes that do."""
import base64
import json
import os

from scene import scene

# names a link has to write another way
AWKWARD = ["Plain", "Table 7-6 (percentages)", "a)b", "(a", "((a))", "(((a)))", "a\\b", "x (y (z (q) r) w) v", ")(", "شکل کلمهٔ فارسی", "日本語のノート", "two\nlines"]


def text(title, body, target="en"):
    return "---\ntitle: %s\nsubtitle:\nnote:\nlang: en\ntarget: %s\n---\n\n%s\n" % (title, target, body)


def new(s, note, title, body, target="en", base="/studio"):
    return s.note(note, s.doors.post(base + "/api/docs", {"markdown": text(title, body, target)}).json["meta"]["id"])


def linked(s):
    os.environ["PATH"] = ""                         # what a scene asks for starts no program
    s.door()
    verbs = new(s, "verbs", "Verbs of motion", "Going and coming. See also [myself](doc:Verbs of motion).")
    new(s, "taken", "Taken", "A document whose name is wanted.")
    new(s, "grammar", "Grammar", "The first chapter is about [the verbs](doc:Verbs of motion), and then [](doc:verbs OF motion) again, with its title.")
    new(s, "persian", "شکل کلمه", "کلمه‌ها در [فعل‌های حرکتی](doc:Verbs of motion) هم دیده می‌شوند.", "fa")
    uid = s.doors.get("/studio/api/docs/" + verbs).json["meta"]["uid"]
    new(s, "legacy", "Old links", "Written before names: [the verbs](doc:%s)." % uid)
    new(s, "lonely", "Lonely", "Nothing links here.")


def zipped(s, note):
    s.note(note, base64.b64encode(s.doors.get("/studio/api/export").body).decode())


for name, where in (("the library", "/studio/"), ("a document edited", "/studio/doc/{verbs}/edit"), ("a document read", "/studio/doc/{verbs}"), ("a lonely document edited", "/studio/doc/{lonely}/edit")):
    @scene("studio/names: " + name)
    def at(s, where=where):
        linked(s)
        import texgen
        s.note("escaped", {n: texgen.escape_doc_name(n) for n in AWKWARD})
        s.opens(where.format(**s.notes))


@scene("studio/names: a backup, and its name taken since")
def backed_up(s):
    linked(s)
    zipped(s, "backup")
    s.doors.ask("DELETE", "/studio/api/docs/" + s.notes["lonely"])
    new(s, "impostor", "Lonely", "Another one.")
    s.opens("/studio/")


@scene("studio/names: a backup, to replace what is here")
def replacing(s):
    """Alpha links to Delta; since the backup Alpha is called Gamma, Delta is deleted, and another one is called Delta."""
    os.environ["PATH"] = ""
    s.door()
    alpha = new(s, "alpha", "Alpha", "[the delta](doc:Delta)")
    delta = new(s, "delta", "Delta", "Backed up.")
    zipped(s, "backup")
    had = s.doors.get("/studio/api/docs/" + alpha).json["markdown"]
    s.doors.put("/studio/api/docs/" + alpha, {"markdown": had.replace("title: Alpha", "title: Gamma")})
    s.doors.ask("DELETE", "/studio/api/docs/" + delta)
    new(s, "newer", "Delta", "A newer one.")
    s.opens("/studio/")


@scene("studio/names: a book's notes")
def notes_of_a_book(s):
    linked(s)
    book = s.tree / "root" / "books" / "persian" / "reader"
    book.mkdir(parents=True)
    (book / "book.json").write_text(json.dumps({"title": "A Persian reader", "lang": "fa"}), encoding="utf-8")
    base = "/books/persian/reader/notes"
    new(s, "first", "A note", "Written by hand.", "fa", base)
    new(s, "second", "Another note", "About [the first note](doc:A note), written by hand.", "fa", base)
    s.opens("%s/doc/%s/edit" % (base, s.notes["second"]))
