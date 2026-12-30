# SPDX-License-Identifier: GPL-3.0-or-later
"""The entries an AI model wrote (data/written, shipped with Parseh; lib/written.js), in a book's panel: the Persian, Arabic
and Japanese fixture books, their glosses blanked, with a small dictionary each.  Which phrase has such an entry is asked of
the server as the scene is set (t.notes.phrase)."""
import scene as scenes
from scene import scene, shelf

BOOKS = {"fa": ("persian", "mini-fa"), "ar": ("arabic", "mini-ar"), "ja": ("japanese", "mini-ja")}


@shelf("dictionary-written")
def books(tree):
    import lookup
    import mobile_harness
    both = scenes.LOADED["dictionary-both"]
    both.dictionaries(tree)
    for code, (folder, slug) in BOOKS.items():
        mobile_harness.built_reader(both.blank_book(tree, folder, slug))
        if code != "fa":
            c = lookup.create(str(tree / "dict" / (code + ".db")))
            c.execute("INSERT INTO meta VALUES ('source', 'Wiktionary, extracted by kaikki.org (wiktextract)')")
            c.commit()
            c.close()


def chunks(book):
    import texwrite
    for tex in sorted(book.glob("ch*.tex")):
        for r in texwrite.read_chunks(str(tex)):
            if r["macro"] != "chp" and r.get("fa"):
                yield r["fa"]


def phrase(s, code):
    """The first phrase of the book for which the reader's own door has written entries."""
    folder, slug = BOOKS[code]
    for text in chunks(s.tree / "root" / "books" / folder / slug):
        a = s.doors.post("/books/%s/%s/reader/__lookup" % (folder, slug), {"text": text}).json
        if any(r.get("written") for r in a.get("written_rows") or ()):
            return text
    raise AssertionError("no phrase of the %s book has a written entry" % code)


def opened(name, code, app=False, shelf="dictionary-written"):
    @scene("dictionary-written/" + name, shelf=shelf)
    def at(s):
        s.door(app=app)
        s.note("phrase", phrase(s, code))
        s.note("path", "/books/%s/%s/reader/" % BOOKS[code])


for code in BOOKS:
    opened(code, code)
    opened(code + ", the app", code, app=True)
opened("a reader of a0.8.6", "fa", shelf="dictionary-old-reader")


@scene("dictionary-written/door, the app")
def door(s):
    import writtensource
    s.door(scenes.LOADED["dictionary-both"].dictionaries, app=True)
    s.opens("/dictionary/fa/?q=" + writtensource.rows("fa", "en")[0]["head"])
