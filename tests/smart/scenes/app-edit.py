# SPDX-License-Identifier: GPL-3.0-or-later
"""A device's edit mode in a video and in a book (page/app-edit*.mjs): the seeded shelf, with the Persian fixture video (a
model's note on two of its phrases) and the Japanese one, each with the seeded film as its picture."""
import json
import os
import shutil

from door import ROOT
from scene import LOADED, scene

FA, JA = "persian/fA6bK2mQ8sT", "japanese/aB3dE5fG7hI"


def set_up(s, notes=True, app=True):
    if app:
        LOADED["app"].phone(s)
    else:
        s.door()
    LOADED["reader-shelf"].built_here()
    m = s.made()
    root = s.tree / "root" / "youtube" / "videos"
    for v in (FA, JA):
        shutil.copytree(ROOT / "tests/fixtures/videos" / v, root / v)
        shutil.copy(root / "english/street-market-a1b2c3/media.mp4", root / v / "media.mp4")
        change(root / v / "video.json", lambda j: j.update(url=""))
    if notes:
        change(root / FA / "annotations.json", lambda j: (j["segments"][1]["chunks"][1].update(note="The model was unsure: “excuse me” or “sorry”?"),
                                                          j["segments"][2]["chunks"][0].update(note="toman, not rial: say so in the vocabulary?")))
    s.video, s.other, s.book = root / FA, root / JA, s.tree / "root" / os.path.dirname(m["readers"]["fa"].strip("/"))
    s.note("video", "/youtube/v/%s/" % FA.split("/")[1])
    s.note("japanese", "/youtube/v/%s/" % JA.split("/")[1])
    s.note("book", m["readers"]["fa"])
    s.note("books", m["readers"])
    s.opens(s.notes["video"])


def change(path, fn):
    j = json.loads(path.read_text(encoding="utf-8"))
    fn(j)
    path.write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")


def files(s):
    """What the video's and the book's own files hold."""
    read = lambda p: json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    return {"video": read(s.video / "annotations.json"), "about": read(s.video / "video.json"), "japanese": read(s.other / "annotations.json"), "japanese about": read(s.other / "video.json"),
            "book": "".join(p.read_text(encoding="utf-8") for p in sorted(s.book.rglob("*.tex"))), "book about": read(s.book / "book.json")}


def editing(name, **o):
    @scene("app-edit" + name, shelf="device")
    def at(s):
        set_up(s, **o)
    at.later("the files")(files)
    return at


editing("")
editing("/no notes", notes=False)
editing("/a computer", app=False)


@scene("app-edit/a dictionary", shelf="device")
def words(s):
    """The device's own Persian dictionary, with a word of the video's phrase and one of the book's chunk, and a sentence somebody translated."""
    set_up(s)
    import corpus
    import lookup
    c = lookup.create(str(s.tree / "dict" / "fa.db"))
    for word, said, pos, sense in (("ببخشید", "bebaxšid", "intj", "excuse me"), ("جان", "jân", "noun", "life, soul"), ("نمی", "nami", "noun", "moisture")):
        n = c.execute("INSERT INTO entry (headword, translit, ipa, pos, sense, sense_tags) VALUES (?,?,?,?,?,?)", (word, said, "", pos, sense, "")).lastrowid
        c.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (word, n, ""))
    c.commit()
    c.close()
    c = corpus.create(str(s.tree / "corpus" / "fa-en.db"))
    for i, (word, src, dst) in enumerate((("ببخشید", "ببخشید آقا", "Excuse me, sir."), ("جان", "جان من", "My soul."), ("نمی", "نمی ماند", "It does not stay.")), 1):
        c.execute("INSERT INTO pair (id, src, dst) VALUES (?,?,?)", (i, src, dst))
        c.execute("INSERT INTO tok (word, pair_id) VALUES (?,?)", (word, i))
        c.execute("INSERT INTO df (word, n) VALUES (?,1)", (word,))
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", [("source", "Tatoeba"), ("lang", "fa"), ("gloss", "en"), ("pairs", "100000")])     # (a word is offered sentences where it is rare)
    c.commit()
    c.close()


words.later("the files")(files)


@scene("app-edit/a partner", shelf="device")
def paired(s):
    """A computer that has the same video and the same book."""
    set_up(s)
    s.desk = s.partner("Study desk")
    s.desk.do(lambda _d: LOADED["reader-shelf"].built_here())       # (its Books page is written again in its own process)
    s.sync()


paired.later("the files")(files)


@paired.later("the video changed there")
def video_there(s):
    s.desk.do(lambda d: LOADED["app-edit"].change(next((d.tree / "root/youtube/videos/persian").glob("*/annotations.json")), lambda j: j["segments"][2]["chunks"][0].update(en="CHANGED ON THE PARTNER")))
    s.sync()
    return files(s)["video"]["segments"][2]["chunks"][0]["en"]


@paired.later("the book changed there")
def book_there(s):
    s.desk.do(lambda d: LOADED["app-edit"].change(next((d.tree / "root/books/persian").glob("*/book.json")), lambda j: j.update(blurb="CHANGED ON THE PARTNER")))
    s.sync()
    return files(s)["book about"]["blurb"]
