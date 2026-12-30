# SPDX-License-Identifier: GPL-3.0-or-later
"""An add whose work was going on when the system killed Parseh, on each of the four add pages: the drafts the page had written
by then, the record on the disk, the file, each as far as it had come.  What is added is on this device already, changed here
since, and the person chose to have it replaced: `what is here` tells whether it was."""
import base64
import json
import os
import re
import shutil
import time
import zipfile
from pathlib import Path

from scene import LOADED, scene

FIX = Path(__file__).resolve().parents[2] / "fixtures"
FLOWS = Path(__file__).resolve().parents[3] / "lib" / "addflow"
PLAIN = shutil.ignore_patterns("reader", "main.pdf")
VIDEO = "eN5wX7zA9bC"
# a page: its address, the draft's slot for the file, the way chosen, the step of the file and the one of the work
PAGES = {"book": ("/m/books/add/", "file", {}, "s-file", "s-adding"), "deck": ("/m/decks/add/", "file", {"way": "zip"}, "s-file", "s-adding"),
         "doc": ("/m/docs/add/", "backup", {"way": "backup"}, "s-backup", "s-restoring"), "video": ("/m/videos/add/", "zip", {"src": "zip"}, "s-zip", "s-adding")}


def root():
    import serve
    return Path(serve.ROOT)


def marked(p, key):
    p.write_text(json.dumps(dict(json.loads(p.read_text(encoding="utf-8")), **{key: "MINE"}), ensure_ascii=False), encoding="utf-8")


def book(s):
    import shelf
    for b in ("german/mini-de", "french/mini-fr"):
        shutil.copytree(FIX / "books" / b, s.tree / "packed" / "books" / b, ignore=PLAIN)
    here = root() / "books" / "german" / "mini-de"
    shutil.copytree(FIX / "books" / "german" / "mini-de", here, ignore=PLAIN)
    marked(here / "book.json", "title_en")
    p = Path(shelf.pack("book", root=str(s.tree / "packed"))[0])
    made = p.read_bytes()
    p.unlink()
    return made, {"kind": "shelf", "of": "book", "restored": ["one", "two"], "kept": [], "warnings": []}, \
        lambda: json.loads((here / "book.json").read_text(encoding="utf-8"))["title_en"] == "MINE"


def deck(s):
    import decks
    d = decks.create_deck("Travel words", "en")
    card = ":::exercise flashcard\ncard-type: vocab\ntarget: [%s]{tl}\nmeaning: %s\n:::"
    decks.add_item(d["folder"], d["slug"], card % ("ticket", "what you buy to travel"))
    made = decks.export_zip(d["folder"], d["slug"], True)[0]
    decks.add_item(d["folder"], d["slug"], card % ("platform", "MINE"))
    return made, {"kind": "deck", "deck": {"folder": d["folder"], "slug": d["slug"], "name": "Travel words"}, "imported": 1}, \
        lambda: any("MINE" in p.read_text(encoding="utf-8", errors="ignore") for x in decks.list_decks() if x["name"].startswith("Travel words")
                    for p in Path(decks.deck_dir(x["folder"], x["slug"])).rglob("*") if p.is_file())


def doc(s):
    import store
    m = store.create("---\ntitle: A backed-up note\nlang: en\ntarget: en\n---\n\n# A backed-up note\n\nKept in a backup.\n")
    [src] = [p for p in Path(store.LIB).rglob("*.md") if m["id"] in str(p)]
    z = s.tree / "library.zip"
    with zipfile.ZipFile(z, "w") as out:
        for p in sorted(src.parent.rglob("*")):
            if p.is_file():
                out.write(p, p.relative_to(store.LIB).as_posix())
    src.write_text(src.read_text(encoding="utf-8").replace("Kept in a backup", "MINE"), encoding="utf-8")
    return z.read_bytes(), {"kind": "library", "restored": [m["id"]], "kept": []}, lambda: "MINE" in src.read_text(encoding="utf-8")


def video(s):
    here = root() / "youtube" / "videos" / "english" / VIDEO
    if not here.exists():
        shutil.copytree(FIX / "videos" / "english" / VIDEO, here)
    marked(here / "video.json", "title")
    return (FIX / "bundles" / (VIDEO + "-video.zip")).read_bytes(), {"kind": "video", "name": VIDEO, "href": "/youtube/v/%s/" % VIDEO, "title": "A market"}, \
        lambda: json.loads((here / "video.json").read_text(encoding="utf-8"))["title"] == "MINE"


MADE = {"book": book, "deck": deck, "doc": doc, "video": video}


def laid(s, kind):
    """The app's door, the zip, the device's own copy; and each ask for the work kept: its choice, and the step the page's draft was at."""
    from unittest import mock
    import appadd
    import drafts
    LOADED["app"].phone(s)
    at, slot, way, first, work = PAGES[kind]
    steps = re.findall(r'<section data-step[^>]*\bid="([\w-]+)"', (FLOWS / (kind + ".html")).read_text(encoding="utf-8"))
    made, result, mine = MADE[kind](s)
    asks, install = [], appadd.install
    appadd.HOOKS["reader"] = lambda full: {"ok": True}

    def asked(token, choice="", scheduling=True):
        i = ((drafts.get("add:" + kind) or {}).get("value") or {}).get("i")
        asks.append([choice, steps[i] if i is not None else None])
        return install(token, choice, scheduling)
    mock.patch.object(appadd, "install", asked).start()
    s.asks, s.mine = asks, mine
    s.opens(at)
    return made, result, steps


def left(s, kind, record, drafted, told, chosen=True):
    """record: 'cut' (running on the disk, no thread runs it), 'over' (ended just before); drafted: the page's own draft at the
    work, at the file, or none; told: the task's id in addtask:<kind>."""
    import appadd
    import tasks
    made, result, steps = laid(s, kind)
    at, slot, way, first, work = PAGES[kind]
    f = s.doors.ask("POST", "/__add/file?name=given.zip", made, headers={"Content-Type": "application/zip"}).json
    tid, token = "00112233445566aa", f["token"]
    t = {"id": tid, "kind": result["kind"], "label": "Adding", "line": "Unpacking", "state": "running", "done": 0, "total": 0, "at": time.time() - 20,
         "expect": "youtube/videos/english/" + VIDEO if kind == "video" else None, "replaces": kind == "deck", "resume": None, "act": "install", "token_sha": appadd._token_sha(token)}
    if kind == "video":
        os.utime(root() / t["expect"], (time.time() - 3600,) * 2)        # (what is here was here before)
    if record == "over":
        t.update(state="done", line="Done", done=1, total=1, ended=time.time() - 5, result=result)
        appadd.drop(token)
    os.makedirs(tasks.where(), exist_ok=True)
    with open(os.path.join(tasks.where(), tid + ".json"), "w", encoding="utf-8") as out:
        json.dump(t, out)
    if drafted:
        i = steps.index(work if drafted == "at the work" else first)
        state = dict(way, dup="replace") if drafted == "at the work" and chosen else way
        s.doors.ask("PUT", "/__drafts/add%3A" + kind, {"value": {"state": state, "fields": {}, "data": {slot: {"token": token, "name": f["name"], "bytes": f["bytes"]}}, "i": i,
                                                                "title": "What was given", "step": i + 1, "of": 4, "href": at, "tokens": [token]}})
    if told:
        s.doors.ask("PUT", "/__drafts/addtask%3A" + kind, {"value": {"id": tid}})


def later(sc):
    sc.later("what was asked")(lambda s: s.asks)

    @sc.later("the device's own copy is still here")
    def _(s):
        for t in list(__import__("tasks")._TASKS.values()):
            if t.get("_thread"):
                t["_thread"].join(20)
        return s.mine()


for kind in PAGES:
    for record in ("cut", "over"):
        for name, a in {"at the work, told": ("at the work", True), "at the work, not told": ("at the work", False), "at the file, told": ("at the file", True),
                        "nothing drafted, told": (None, True)}.items():
            @scene("app/killed while adding: %s, %s, %s" % (kind, record, name), shelf="device")
            def _(s, kind=kind, record=record, a=a):
                left(s, kind, record, *a)
            later(_)

    @scene("app/killed while adding: %s, cut, the choice lost" % kind, shelf="device")
    def _(s, kind=kind):
        left(s, kind, "cut", "at the work", False, chosen=False)
    later(_)

    @scene("app/to add and replace: " + kind, shelf="device")
    def _(s, kind=kind):
        s.note("zip", base64.b64encode(laid(s, kind)[0]).decode())
    later(_)


def drafted(s, kind, step, state, fields, data):
    steps = re.findall(r'<section data-step[^>]*\bid="([\w-]+)"', (FLOWS / (kind + ".html")).read_text(encoding="utf-8"))
    at = PAGES[kind][0]
    s.doors.ask("PUT", "/__drafts/add%3A" + kind, {"value": {"state": state, "fields": fields, "data": data, "i": steps.index(step), "title": "What was given", "step": 1, "of": 4,
                                                            "href": at, "tokens": []}})
    s.opens(at)


# a video made from its address or a film: one request, no record.  -> is it on the shelf, and since how long before the ask (seconds)
for name, vid, here, before in (("it is on the shelf", VIDEO, True, -5), ("the one before it is on the shelf", VIDEO, True, 3600), ("nothing is on the shelf", VIDEO, False, 0), ("a film", "", False, 0)):
    @scene("app/killed while adding: a video with no zip, " + name, shelf="device")
    def _(s, vid=vid, here=here, before=before):
        LOADED["app"].phone(s)
        asked = time.time() - 60
        d = root() / "youtube" / "videos" / "english" / VIDEO
        if here:
            shutil.copytree(FIX / "videos" / "english" / VIDEO, d, dirs_exist_ok=True)
            os.utime(d / "video.json", (asked - before,) * 2)
        drafted(s, "video", "s-adding", {"src": "youtube" if vid else "file", "gl": "none"}, {"v-url": "https://www.youtube.com/watch?v=" + VIDEO},
                {"vid": vid, "sent": True, "sentAt": asked, "film": None if vid else {"path": "/nowhere/film.mp4", "name": "film.mp4", "bytes": 9}})


@scene("app/to add: a video from its address", shelf="device")
def _(s):
    LOADED["app"].phone(s)
    s.note("url", "https://www.youtube.com/watch?v=" + VIDEO)
    s.note("transcript", (FIX / "videos" / "english" / VIDEO / "transcript.txt").read_text(encoding="utf-8"))
    s.opens("/m/videos/add/")


@scene("app/killed while copying a document's exercises", shelf="device")
def _(s):
    import decks
    import store
    LOADED["app"].phone(s)
    choice = ":::exercise single-choice\nprompt: What is a [%s]{tl}?\n- [x] a coffee\n- [ ] a wall\n:::\n\n"
    m = store.create("---\ntitle: Ordering coffee\nlang: en\ntarget: en\n---\n\n# Ordering coffee\n\n" + "".join(choice % w for w in ("flat white", "mocha", "latte")))
    d = decks.create_deck("Coffee words", "en")
    r = s.doors.get("/__add/exercises?doc=" + m["id"]).json
    s.note("ordinals", [x["ordinal"] for x in r["exercises"]])
    s.note("first", s.doors.post("/exercises/api/decks/%(folder)s/%(slug)s/copy" % d, {"doc_id": m["id"], "ordinal": s.notes["ordinals"][0], "subtype": "single-choice",
                                                                                      "updated": r["updated"]}).status)
    s.deck = (d["folder"], d["slug"])
    drafted(s, "deck", "s-adding", {"way": "doc"}, {}, {"doc": m["id"], "picked": s.notes["ordinals"], "deck": "%s/%s" % s.deck, "copied": {"ok": s.notes["ordinals"][:1], "dup": [], "bad": []}})


@_.later("how many cards the deck has")
def _(s):
    import decks
    return len(decks.list_items(*s.deck)["items"] if isinstance(decks.list_items(*s.deck), dict) else decks.list_items(*s.deck))


# KEEP BOTH.  The work is really done, and then put back to what a kill leaves: the file still waiting, the record as it stood on the
# disk while it ran, the copy landed or not
def copies(kind):
    if kind == "deck":
        import decks
        return sorted(x["name"] for x in decks.list_decks() if x["name"].startswith("Travel words"))
    return sorted(json.loads(p.read_text(encoding="utf-8"))["title_en"] for p in root().glob("books/german/*/book.json"))


def both(s, kind, how, told):
    from unittest import mock
    import appadd
    import bundle
    import decks
    import tasks
    made, _result, steps = laid(s, kind)
    if kind == "book":
        made = bundle.pack_book(str(FIX / "books" / "german" / "mini-de"))[0]
    at, slot, way, first, work = PAGES[kind]
    shelf = lambda: {Path(decks.deck_dir(x["folder"], x["slug"])) for x in decks.list_decks()} | {p.parent for p in root().glob("books/*/*/book.json")}
    before = shelf()
    f = s.doors.ask("POST", "/__add/file?name=given.zip", made, headers={"Content-Type": "application/zip"}).json
    kept = {}

    def dropped(token):
        [p] = Path(tasks.where()).glob("*.json")
        kept[p] = p.read_text(encoding="utf-8")
    with mock.patch.object(appadd, "drop", dropped), mock.patch.object(appadd, "_mark_title", (lambda *a: None) if how == "landed, not named yet" else appadd._mark_title):
        tid = appadd.install(f["token"], "both")["task"]
        tasks._TASKS[tid]["_thread"].join(20)
    [(p, was)] = kept.items()
    if how == "an older Parseh's record":
        was = json.dumps(dict(json.loads(was), expect=None))
    p.write_text(was, encoding="utf-8")
    tasks._TASKS.clear()
    if how == "not landed":
        for d in shelf() - before:
            shutil.rmtree(d)
    elif kind == "book":                    # its reader is not made: what the kill leaves with the book says so
        import readerpass
        [s.book] = shelf() - before
        readerpass.owe(str(s.book))
    s.asks.clear()
    s.doors.ask("PUT", "/__drafts/add%3A" + kind, {"value": {"state": dict(way, dup="both"), "fields": {}, "data": {slot: {"token": f["token"], "name": f["name"], "bytes": f["bytes"]}},
                                                            "i": steps.index(work), "title": "What was given", "step": 1, "of": 4, "href": at, "tokens": [f["token"]]}})
    if told:
        s.doors.ask("PUT", "/__drafts/addtask%3A" + kind, {"value": {"id": tid}})


def start_makes(s, code):
    """What the start does for the book: a stand-in builds, or cannot."""
    from unittest import mock
    import make_index
    import serve

    def build(tool, args, **_k):
        if not code:
            (Path(args[1]) / "reader").mkdir(exist_ok=True)
            (Path(args[1]) / "reader" / "index.html").write_text("<head></head>")
        return __import__("types").SimpleNamespace(returncode=code, stdout="", stderr="ValueError: line 3 is not closed" if code else "")
    with mock.patch.object(serve.inproc, "run_python", build), mock.patch.object(make_index, "shelf_dir", lambda: str(root() / "books")):
        serve.readers_owed()


for kind in ("book", "deck"):
    for how, told in (("landed", True), ("landed", False), ("landed, not named yet", True), ("not landed", True), ("an older Parseh's record", True)):
        @scene("app/killed while keeping both: %s, %s%s" % (kind, how, "" if told else ", not told"), shelf="device")
        def _(s, kind=kind, how=how, told=told):
            both(s, kind, how, told)
        later(_)
        _.later("what is on the shelf")(lambda s, kind=kind: copies(kind))
        _.later("the start makes the reader")(lambda s: start_makes(s, 0))
        _.later("the start cannot make the reader")(lambda s: start_makes(s, 1))
