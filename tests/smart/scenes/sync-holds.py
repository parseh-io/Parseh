# SPDX-License-Identifier: GPL-3.0-or-later
"""A device paired with a computer that has more than it (page/sync-holds-*.mjs): the seeded shelf on both, and on the computer alone a
narrated book of six recordings and two videos, which the first sync brings without their recordings and film."""
import json
import math
import shutil
import struct
import wave

from scene import LOADED, scene

BOOK, FILM, OTHER = "book:english/mini-far", "video:english/far-market-c0ffee", "video:english/far-other-c0ffee"
DECK = "deck:english/everyday-english"


def far(tree):
    """What the computer alone has: copies of the seeded book and video under names of their own."""
    books, videos = tree / "root/books/english", tree / "root/youtube/videos/english"
    shutil.copytree(books / "mini-en", books / "mini-far")
    b = books / "mini-far"
    (b / "audio/slow.wav").unlink(missing_ok=True)
    one = (b / "audio/part1.mp3").read_bytes()
    for i in range(2, 7):
        (b / ("audio/far%d.mp3" % i)).write_bytes(one + b"0" * i)
    m = json.loads((b / "book.json").read_text())
    subs = ["1.1", "1.2", "2.1", "2.2", "2.2", "2.2"]
    m.update(title="A Book Far Away", title_latin="A Book Far Away", slug="mini-far", audio="audio/part1.mp3", narrations=[
        {"id": "n%d" % (i + 1), "audio": "audio/part1.mp3" if i == 0 else "audio/far%d.mp3" % (i + 1), "transcript": "", "from": subs[i], "to": ""} for i in range(6)])
    (b / "book.json").write_text(json.dumps(m))
    seeded = next(p for p in sorted(videos.iterdir()) if p.is_dir())
    for slug, more in (("far-market-c0ffee", {"title": "Far market", "kind": "audio"}), ("far-other-c0ffee", {"title": "Far other", "channel": "Another channel far away"})):
        shutil.copytree(seeded, videos / slug, ignore=shutil.ignore_patterns("media.*"))
        v = videos / slug / "video.json"
        v.write_text(json.dumps({**json.loads(v.read_text()), "id": slug, **more}))
    with wave.open(str(videos / "far-market-c0ffee/media.wav"), "wb") as w:        # twenty minutes of a note, small
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(3000)
        w.writeframes(b"".join(struct.pack("B", int(128 + 60 * math.sin(2 * math.pi * 300 * i / 3000))) for i in range(3000)) * 1250)


def builds(s):
    """It accepts jobs, and has the LaTeX a reader needs."""
    import syncjobs
    s.doors.post("/settings/api/devices/switches", {"accept": True})
    real = syncjobs._caps_here
    syncjobs._caps_here = lambda: {**real(), "latex": True, "reader": True, "compilers": ["lualatex"]}
    syncjobs._HERE.clear()


def device(s, desk=None):
    import scratch
    import syncid
    LOADED["app"].phone(s)
    scratch.ROOT = str(s.tree)                              # (serve.main's: lib/make_index.py, run in this process, takes the checkout otherwise)
    LOADED["app"].here(s.tree)
    syncid.set_device(holds_little=True, calls_only=True)
    s.desk = s.partner("Study desk", far, shelf="device")
    if desk:
        s.desk.do(desk)
    s.doors.post("/m/holds/api/mode", {"mode": "all"})      # what comes onto this device: everything
    shutil.copytree(s.tree / "root/books/english/mini-en/reader", s.tree / "root/books/english/mini-far/reader")     # its reader: a build, which the computer lends (journey/sync-lent.mjs)
    s.sync()
    made = s.made()
    s.note("doc", made["docs"][1]["id"])
    s.note("unbuilt", made["unbuilt"].removeprefix("/books/").strip("/"))
    import readerpass
    readerpass.paid(str(s.tree / "root/books" / s.notes["unbuilt"]), "ValueError: line 3 is not closed")      # its reader: this device tried
    import re
    name = next(json.loads(p.read_text()).get("channel") for p in sorted((s.tree / "root/youtube/videos/english").glob("*/video.json")) if "far-" not in str(p)) or "Unknown channel"
    s.note("channel", re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60])
    s.opens("/m/books/")


def files(s, *bases):
    return sorted(str(p.relative_to(s.tree)) for b in bases for p in (s.tree / b).rglob("*") if p.is_file())


def log(_s, unit):
    import synclog
    r = synclog.get(unit)
    return r and [r["hash"], r["vv"], bool(r["deleted"])]


def there(s, what, *args):
    """The same, asked of the computer."""
    return s.desk.do(files if what == "files" else log, *args)


@scene("holds/a device and its computer", shelf="device")
def both(s):
    device(s)


def many(tree):
    """A computer with a shelf too long to stand open: thirty Italian books more."""
    far(tree)
    books = tree / "root/books"
    for i in range(1, 31):
        b = books / "italian" / ("far-%02d" % i)
        shutil.copytree(books / "english/mini-en", b, ignore=shutil.ignore_patterns("audio", "reader"))
        m = json.loads((b / "book.json").read_text())
        m.update(title="Libro %d" % i, title_latin="Libro %d" % i, slug=b.name, lang="it")
        m.pop("audio", None)
        m.pop("narrations", None)
        (b / "book.json").write_text(json.dumps(m))


@scene("holds/a computer with a long shelf", shelf="device")
def long(s):
    """A few books here, many there, and nothing of them taken."""
    LOADED["app"].phone(s)
    LOADED["app"].here(s.tree)
    s.desk = s.partner("Study desk", many, shelf="device")
    s.doors.post("/m/holds/api/mode", {"mode": "chosen"})
    s.sync()
    s.opens("/m/books/")


def lots(tree):
    """A computer whose every shelf is a long one: to the thirty books, as many videos, documents and decks."""
    many(tree)
    videos, decks = tree / "root/youtube/videos", tree / "exercises"
    doc = sorted((tree / "library/persian").iterdir())[0]
    for i in range(1, 27):
        v, d, k = videos / "italian" / ("far-%02d-c0ffee" % i), tree / "library/italian" / ("far-%02d-c0ffee" % i), decks / "italian" / ("far-%02d" % i)
        shutil.copytree(videos / "english/far-other-c0ffee", v)
        shutil.copytree(doc, d)
        shutil.copytree(decks / "english/everyday-english", k)
        for f, m in ((v / "video.json", {"id": v.name, "title": "Film %d" % i, "lang": "it"}), (d / "meta.json", {"id": d.name, "uid": "fa%010d" % i, "title": "Carta %d" % i, "target": "it"}),
                     (k / "deck.json", {"id": "fa%010d" % i, "name": "Mazzo %d" % i, "lang": "it"})):
            f.write_text(json.dumps({**json.loads(f.read_text()), **m}))


@scene("holds/a computer with long shelves", shelf="device")
def shelves(s):
    LOADED["app"].phone(s)
    LOADED["app"].here(s.tree)
    s.desk = s.partner("Study desk", lots, shelf="device")
    s.doors.post("/m/holds/api/mode", {"mode": "chosen"})
    s.sync()
    s.opens("/m/books/")


def another(s):
    import shutil as sh
    far = s.tree / "root/books/italian/far-01"
    sh.copytree(far, far.with_name("far-99"))
    m = json.loads((far / "book.json").read_text())
    (far.with_name("far-99") / "book.json").write_text(json.dumps({**m, "title": "Libro 99", "title_latin": "Libro 99", "slug": "far-99"}))


@shelves.later("the computer has a book more")
def more(s):
    s.desk.do(another)
    s.desk.sync()
    s.sync()


@scene("holds/its computer builds readers", shelf="device")
def able(s):
    device(s, builds)


FAR = ("root/books/english/mini-far", "root/youtube/videos/english/far-market-c0ffee")


@both.later("what is where")
def where(s):
    """The files of the book and of the film's video, here and there, and what each log says of the two."""
    seen = lambda fs: [f.split("/", 4)[-1] if "/mini-far/" in f else f.rsplit("/", 1)[-1] for f in fs if "/reader/" not in f and f.endswith((".mp3", ".wav"))]
    return {"here": seen(files(s, *FAR)), "there": seen(there(s, "files", *FAR)), "book": files(s, FAR[0])[:1] != [],
            "same": [log(s, u)[0] == there(s, "log", u)[0] for u in (BOOK, FILM) if log(s, u)], "desk": there(s, "log", BOOK)}


@both.later("what became of the rest")
def rest(s):
    doc = s.notes["doc"]
    has = lambda fs: {"deck": "exercises/english/everyday-english/deck.json" in fs, "words": "exercises/persian/persian-words/deck.json" in fs,
                      "doc": any("/%s/" % doc in f and "/.trash/" not in f for f in fs), "unbuilt": "root/books/%s/book.json" % s.notes["unbuilt"] in fs}
    here, over = files(s, "exercises", "library", "root/books"), there(s, "files", "exercises", "library", "root/books")
    return {"here": has(here), "there": has(over), "docs in the bin": len({f.split("/")[2] for f in here if f.startswith("library/.trash/")}),
            "books in the bin": len({f.split("/")[3] for f in here if f.startswith("root/books/.trash/") and f.count("/") > 3}), "only here": sum("/only-here" in f and f.endswith(".md") and "/.trash/" not in f for f in here)}


@both.later("a sync, twice")
def syncs(s):
    s.sync()
    s.desk.sync()
    s.sync()


@both.later("the computer goes silent")
@shelves.later("the computer goes silent")
def silent(s):
    s.desk.silent()


@both.later("the computer is back")
def back(s):
    s.desk.back()


@both.later("a fetch stops after a megabyte")
def held(s):
    import time
    import syncheavy
    s.held = True

    def cut(_sha, offset):
        while s.held and offset:
            time.sleep(.1)
    syncheavy.FETCH_CUT = cut


@both.later("the fetch goes on")
def goes(s):
    s.held = False
