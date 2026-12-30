# SPDX-License-Identifier: GPL-3.0-or-later
"""A GLOSSING OR A REVIEW DONE ON ANOTHER COMPUTER, AND AN EDIT MADE HERE MEANWHILE (docs/sync.md, "A lent job's writing that was not
kept"): the job there and the end of it here are Parseh's own, over a real sync; what writes the glosses is a stand-in of a line.
An alignment: sync-align-edit.py."""
import os
import time

from fn import test

SAID = {"it": ["Il gatto dorme.", "Il cane abbaia."]}
BOOK, VIDEO = "book:english/mini-en", "video:english/aaaaaaaaaaa"


def shelf(tree):
    import json
    import shutil
    from pathlib import Path
    shutil.copytree(Path(__file__).resolve().parents[2] / "fixtures/books/english/mini-en", tree / "root/books/english/mini-en", ignore=shutil.ignore_patterns(".*"))
    d = tree / "root/youtube/videos/english/aaaaaaaaaaa"
    d.mkdir(parents=True)
    (d / "video.json").write_text(json.dumps({"id": "aaaaaaaaaaa", "title": "A film", "language": "en", "gloss": "it"}), encoding="utf-8")


def write(s, what, words):
    """`words` written into the thing now, by whoever it is: a book's text, a video's file, or the sentences of a text."""
    import json
    import os
    import time
    if what in ("text", "entry"):
        import texts
        for x in words if isinstance(words, list) else ():
            texts.keep_sentence("it", "en", x[0], {"chunks": [{"fa": x[0], "en": x[1]}], "by": "llm"}, None)
        return
    p = s.tree / ("root/books/english/mini-en/ch1.tex" if what == "book" else "root/youtube/videos/english/aaaaaaaaaaa/video.json")
    if what == "book":
        p.write_text(p.read_text(encoding="utf-8") + "%% %s\n" % words, encoding="utf-8")
    else:
        p.write_text(json.dumps(dict(json.loads(p.read_text(encoding="utf-8")), title=words)), encoding="utf-8")
    os.utime(p, (time.time(), time.time()))


def read(s, what):
    import json
    if what in ("text", "entry"):
        import texts
        return [((texts.sentence("it", "en", x) or {}).get("chunks") or [{}])[0].get("en") for x in SAID["it"]]
    if what == "book":
        t = (s.tree / "root/books/english/mini-en/ch1.tex").read_text(encoding="utf-8")
        return [w for w in ("glossed-first", "glossed-there", "edited-here") if w in t]
    return json.loads((s.tree / "root/youtube/videos/english/aaaaaaaaaaa/video.json").read_text(encoding="utf-8"))["title"]


def begin(s, kind, what, unit):
    """The job taken there, to its end."""
    import time
    import glossjob
    import glossreview
    import syncjobs
    import tasks
    import texts
    words = [(x, "glossed-there") for x in SAID["it"]] if what in ("text", "entry") else "glossed-there"

    def started(*_a, **_k):
        write(s, what, words)
        return "t1"

    def taken(*_a, **_k):
        write(s, what, words)
        return {"changed": [1], "kept": [], "dropped": [], "line": "1 changed"}
    glossjob.start = texts.gloss_sentences = started
    glossjob.view = lambda _t: {"state": "done", "landed": {}, "done": 1, "total": 1}
    glossjob.act = lambda *_a: None
    tasks.get = lambda _tid: {"state": "done", "total": 2}
    glossreview.take = taken
    glossreview.sent_entry = lambda where, *_a: where
    glossreview._entry_sentences = lambda _w: ("it", "en", SAID["it"])
    glossreview.keep_records = lambda *_a: None
    syncjobs._built_files = lambda *_a: {}
    rec = {"id": "aaaabbbbcccc", "kind": kind, "unit": unit, "asked_by": s.asker, "asked_by_name": "Here", "state": "taken", "say": "", "at": time.time(),
           "result": None, "outputs": {}, "inputs": {}, "args": args(kind, what)}
    syncjobs._doc()["doing"][rec["id"]] = rec
    syncjobs._work(rec["id"])
    return [rec["state"], rec.get("reason")]


def args(kind, what):
    if kind == "review":
        return {"surface": what, "do": "take", "where": "it/en/x:1", "headword": "gatto", "sentences": SAID["it"]}
    return {"surface": "sentences" if what == "entry" else what, "code": "it", "gloss": "en", "sentences": SAID["it"], "source": "dictionary:x:1"}


def answer(s):
    """What that computer says of the job when it is asked."""
    import syncjobs
    return syncjobs.op_state(s.asker, {"id": "aaaabbbbcccc"}, None)[0]


def knows(s, asker):
    s.asker = asker


def flush(_s):
    import synclog
    synclog.flush()


def end(s, kind, what, unit, ans, asked):
    """That answer come here -> how the job ends, and why."""
    import syncjobs
    import syncpeer
    pid = syncpeer.partners()[0]["id"]
    rec = {"id": "aaaabbbbcccc", "kind": kind, "unit": unit, "args": args(kind, what), "state": "taken", "taken_by": pid, "taken_by_name": "Desk",
           "drops": [], "at": asked, "asked_at": asked, "reason": "", "title": "", "news": False}
    syncjobs._doc()["asked"][rec["id"]] = rec
    syncjobs._collect(rec, pid, ans)
    return [rec["state"], rec["reason"]]


def two(t):
    t.clock.set("2090-01-15T09:00:00")          # (the disk's own hours are in the past: fn/sync-newest.py)
    s = t.stand(shelf)
    desk = s.partner("Desk")
    unit = {"book": BOOK, "video": VIDEO, "entry": None}
    r = s.doors.post("/texts/api/new", {"text": " ".join(SAID["it"]), "code": "it", "gloss": "en", "title": "Two"}).json["text"]
    unit["text"] = "text:%s/%s" % (r["folder"], r["id"])
    for one in (s, desk, s):
        one.sync()
    import syncid
    desk.do(knows, syncid.install_id())
    return s, desk, unit


WHY = {"gloss": ("glossed it", "the new glosses", "Gloss it again"), "review": ("taken the review's answers in", "the corrected glosses", "Prepare the review again")}


def lost(kind, what, some):
    did, those, again = WHY[kind]
    return "the %s was changed after Desk had %s, and the newer version is the one kept: %s are not %sin it. %s" % (what, did, those, "all " if some else "", again)


for kind, what in [("gloss", w) for w in ("book", "video", "text", "entry")] + [("review", w) for w in ("book", "video", "text", "entry")]:
    @test("a lent %s of a %s: an edit made here after it, before it came" % (kind, what))
    def _(t, kind=kind, what=what):
        s, desk, unit = two(t)
        asked = time.time()
        t.eq(desk.do(begin, kind, what, unit[what]), ["done", None], "it is done there")
        time.sleep(3)
        stored = what in ("text", "entry")
        write(s, what, [(SAID["it"][0], "edited-here")] if stored else "edited-here")
        flush(s)
        time.sleep(3)
        got = end(s, kind, what, unit[what], desk.do(answer), asked)
        t.eq(read(s, what), {"book": ["edited-here"], "video": "edited-here"}.get(what, ["edited-here", "glossed-there"]), "the edit is the one kept" + (", in its sentence" if stored else ""))
        t.eq(got, ["failed", lost(kind, what, stored)], "and the job says so")

    @test("a lent %s of a %s: nothing else changed it" % (kind, what))
    def _(t, kind=kind, what=what):
        s, desk, unit = two(t)
        asked = time.time()
        desk.do(begin, kind, what, unit[what])
        time.sleep(3)
        got = end(s, kind, what, unit[what], desk.do(answer), asked)
        t.eq([got, "glossed-there" in str(read(s, what))], [["done", ""], True], "it is done, and its glosses are here")


def halfway(s):
    write(s, "book", "glossed-first")
    import synclog
    synclog.flush()


@test("a lent glossing of a book of which a part had come before the edit")
def _(t):
    s, desk, unit = two(t)
    asked = time.time()

    desk.do(began)
    desk.do(halfway)
    s.sync()
    t.eq(read(s, "book"), ["glossed-first"], "a sync brings what is glossed so far")
    desk.do(begin_on, "gloss", "book", unit["book"])
    time.sleep(3)
    write(s, "book", "edited-here")
    flush(s)
    time.sleep(3)
    got = end(s, "gloss", "book", unit["book"], desk.do(answer), asked)
    t.eq(read(s, "book"), ["glossed-first", "edited-here"], "the edit, over that part, is the one kept")
    t.eq(got, ["failed", lost("gloss", "book", True)], "and the job says that not all of it is there")


def began(s):
    import synclog
    s.seq = synclog.last_seq()


def begin_on(s, kind, what, unit):
    """The same job, gone on with from where it was."""
    import syncjobs
    import synclog
    real, synclog.last_seq = synclog.last_seq, lambda: s.seq
    try:
        return begin(s, kind, what, unit)
    finally:
        synclog.last_seq = real
