# SPDX-License-Identifier: GPL-3.0-or-later
"""NOTHING LOST WHEN ANDROID ENDS PARSEH (a0.7.5): long work killed in the middle and Parseh started again goes on from what
arrived, says so, and does nothing twice; on mobile data it waits.  A kill here is what one leaves: the disk as it was at that
moment, and nothing in memory (killed()).  How a file is asked for from its middle: lib/download.py's own tests; one real kill of
a real server: journey/kit.mjs."""
import contextlib
import io
import json
import shutil
import tempfile
import threading
import types
import zipfile
from pathlib import Path
from unittest import mock

import time

from fn import test
from scene import LOADED

A = LOADED["app"]
MB = 1 << 20
SIZE = 40                                               # of a file fetched: a byte on this disk for each MB of it
OFF = [False]                                           # the power: work that finds it off is dead


def dead():
    if OFF[0]:
        raise SystemExit("killed")


def fresh():
    """What a process that begins knows of long work: nothing."""
    import activity
    import metered
    import serve
    import tasks
    tasks._TASKS.clear()
    tasks._STATE["loaded"] = False
    metered._STATE["metered"], metered._STARTED = None, None
    metered._FORCED.clear()
    for table in ("DICT_JOBS", "CORPUS_JOBS", "MT_JOBS", "QUEUES", "CANCELS", "PLANS"):
        getattr(serve, table).clear()
    del serve.QUEUE[:]
    serve.QUEUE_WORKER["running"] = False
    serve.QUEUE_TASK.update(t=None, now=None)
    activity.clear()


def killed(t):
    """Everything in memory gone at once, the disk as it was at that moment."""
    import tasks
    disk = Path(tempfile.mkdtemp(dir=t.tmp.parent)) / "disk"
    shutil.copytree(t.tmp, disk, symlinks=True)
    OFF[0] = True
    with tasks._COND:
        for x in tasks._TASKS.values():
            x["_cancel"] = True
        tasks._COND.notify_all()
    t.clock.move(5)                                     # (what ran finds it out, and what it still writes is thrown away)
    OFF[0] = False
    fresh()
    for p in list(t.tmp.iterdir()):
        shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()
    shutil.copytree(disk, t.tmp, symlinks=True, dirs_exist_ok=True)
    shutil.rmtree(disk.parent)


def started(d, metered=None):
    """Parseh again -> what the shell is told first.  `metered`: what the shell says of its network at once."""
    import metered as M
    import tasks
    M.bound()
    tasks.load()
    first = d.get("/__work").json
    if metered is not None:
        d.post("/__network", {"metered": metered})
    tasks.start_up()
    return first


@contextlib.contextmanager
def shop(t, steps=()):
    """The dictionaries and the translated sentences, a MB a second -> (what was asked for: [(name, from which MB)], its file)."""
    import sys
    import download
    import lookuppage
    import serve
    asked, m = [], types.ModuleType("fetch_stand_in")
    at = lambda *a: t.tmp / "fetched" / ("-".join(a) + ".bin")                                                          # noqa: E731
    part = lambda *a: t.tmp / "fetched" / ("-".join(a) + ".bin.part")                                                   # noqa: E731

    def have(*a):
        return next((p.stat().st_size for p in (at(*a), part(*a)) if p.exists()), 0)

    def build(*a, say=None, progress=None, cancel=None, **_k):
        if at(*a).exists():
            return
        n = have(*a)
        asked.append(("-".join(a), n))
        at(*a).parent.mkdir(exist_ok=True)
        while n < SIZE:
            time.sleep(1)
            dead()
            if cancel is not None and cancel.is_set():
                raise download.Cancelled()
            with open(part(*a), "ab") as fh:
                fh.write(bytes([65 + n % 26]))
            n += 1
            if progress:
                progress(n * MB, SIZE * MB, "download")
        part(*a).rename(at(*a))
    m.build, m.plan = build, lambda *a, probe=True, **_k: download.plan(download=SIZE * MB, measured=True, kept=SIZE * MB, have=have(*a) * MB)
    left = lambda code, gloss: [s for s in steps if not at(*s[1].split("-")).exists()]                                  # noqa: E731
    fresh()
    with mock.patch.dict(sys.modules, {"fetch_stand_in": m}), mock.patch.dict(lookuppage.MODULES, {"dict": "fetch_stand_in", "corpus": "fetch_stand_in"}), \
            mock.patch.object(serve, "queue_steps", left):
        try:
            yield asked, at
        finally:
            killed(t)                                   # (nothing of a test that stopped half way outlives it)


WHOLE = bytes(65 + n % 26 for n in range(SIZE))
rows = lambda d, kind="reading": d.get("/settings/api/tasks/state?kinds=" + kind).json["tasks"]                         # noqa: E731
work = lambda first, name: [w for w in first["work"] if w.get("title") == name]                                         # noqa: E731
GERMAN = "Getting the German dictionary"


@test("a dictionary, killed three times")
def _(t):
    d = A.door(t, app=True)
    with shop(t) as (asked, at):
        t.eq(d.post("/lookup/api/getdict", {"code": "de"}).json["ok"], True, "begun")
        t.clock.move(6.5)
        name = rows(d)[0]["label"]
        for n in (1, 2, 3):
            killed(t)
            first = started(d, metered=False)
            t.eq([first["busy"], [w.get("resumed") for w in work(first, name)]], [True, [True]], "started again, the first thing the shell hears is that it goes on (%d)" % n)
            t.clock.move(2.5)
            t.eq([(r["state"], r["say"], [o["do"] for o in r["offers"]]) for r in rows(d)], [("running", "Resumed after Parseh restarted", ["stop"])], "and the page that began it says so, with Stop (%d)" % n)
            t.clock.move(6)
        t.clock.move(60)
        t.eq(at("de").read_bytes(), WHOLE, "it arrives whole")
        starts = [n for _name, n in asked]
        t.ok(len(starts) == 4 and starts[0] == 0 and starts == sorted(set(starts)) and starts[1] >= 5, "each time from where it was: nothing is fetched twice", starts)
        t.eq([d.get("/__work").json["busy"], [(r["state"], r["say"], r["offers"]) for r in rows(d)]], [False, [("done", "Done — it went on after Parseh restarted", [])]], "then it is over, and the page says once that it is done")


@test("what was on its way waits for Wi-Fi")
def _(t):
    d = A.door(t, app=True)
    for how in ("the person says go on", "Wi-Fi again", "the setting allows it"):
        with shop(t) as (asked, at):
            d.post("/lookup/api/getdict", {"code": "de"})
            t.clock.move(12.5)
            killed(t)
            started(d, metered=True)
            t.clock.move(30)
            r = rows(d)[0]
            t.eq([r["state"], r["say"], [o["do"] for o in r["offers"]], len(asked)], ["waiting", "Waiting for Wi-Fi — 28 MB left", ["mobile", "cancel"], 1], "on mobile data: it waits, says how much is left, and asks for nothing")
            w = work(d.get("/__work").json, r["label"])[0]
            t.eq([w["phase"], w.get("waiting"), w.get("unmetered"), d.get("/__work/pending").json], ["waiting for Wi-Fi", True, True, {"pending": 1, "needs_unmetered": True}], "and the shell is told what for")
            if how == "the person says go on":
                t.eq(d.post("/settings/api/tasks/act", {"task": r["id"], "do": "mobile"}).json["ok"], True, "Go on over mobile data")
            elif how == "Wi-Fi again":
                d.post("/__network", {"metered": False})
            else:
                t.eq(d.post("/settings/api/mobile-data", {"on": True}).json, {"ok": True, "on": True}, "the setting is turned on")
            t.clock.move(40)
            t.eq([asked, at("de").exists() and at("de").read_bytes()], [[("de", 0), ("de", 12)], WHOLE], "%s: it goes on from there" % how)
            at("de").unlink(missing_ok=True)


@test("the network the shell reports")
def _(t):
    d = A.door(t, app=True)
    fresh()
    t.eq([d.post("/__network", b).status for b in ({"metered": True}, {"metered": False}, {"metered": "yes"}, {})], [204, 204, 400, 400], "it is yes or no, and nothing else")
    t.eq([d.ask("POST", "/__network", {"metered": True}, headers={"Cookie": "a=b"}).status, d.get("/__network").status], [403, 405], "only the shell says it, and it is not asked")
    on = lambda: "data-mobile-resume checked" in d.get("/settings/network/").text                                       # noqa: E731
    was, _x = on(), d.post("/settings/api/mobile-data", {"on": True})
    now, _x = on(), d.post("/settings/api/mobile-data", {"on": False})
    t.eq([was, now, on()], [False, True, False], "Resume large downloads on mobile data: off until chosen, then on, then off")
    t.has(d.get("/settings/network/").text, "Resume large downloads on mobile data", "by its name")


@test("everything for a language, killed in two steps")
def _(t):
    d = A.door(t, app=True)
    with shop(t, [("dict", "de"), ("corpus", "de-en")]) as (asked, at):
        d.post("/lookup/api/getall", {"code": "de", "gloss": "en"})
        for step in ("the first", "the second"):
            t.clock.move(20.5 if step == "the first" else 35)
            killed(t)
            first = started(d, metered=False)
            t.eq([first["busy"], [w.get("resumed") for w in first["work"] if "everything" in (w.get("title") or "").lower()]], [True, [True]], "%s step: it goes on as one thing, said once" % step)
        t.clock.move(100)
        t.eq([p.exists() and p.read_bytes() == WHOLE for p in (at("de"), at("de", "en"))], [True, True], "both arrive whole")
        of = lambda k: [n for name, n in asked if name == k and (n or name == "de")]                                 # noqa: E731  (the kill itself lets the next one ask from nothing)
        t.ok(len(of("de")) == 2 and of("de")[1] > 15 and len(of("de-en")) == 1 and of("de-en")[0] > 5, "each asked for twice, the second time from where it was", asked)
        t.eq(d.get("/__work").json["busy"], False, "and it is over")


@test("a step taken away before the kill stays away")
def _(t):
    d = A.door(t, app=True)
    with shop(t, [("dict", "de"), ("corpus", "de-en")]) as (asked, at):
        d.post("/lookup/api/getall", {"code": "de", "gloss": "en"})
        t.clock.move(5)
        t.eq(d.post("/lookup/api/stop", {"kind": "corpus", "key": "de-en"}).json, {"ok": True, "stopped": True}, "Stop on the one that waits")
        killed(t)
        started(d, metered=False)
        t.clock.move(100)
        t.eq([at("de").exists(), at("de", "en").exists(), {a[0] for a in asked}], [True, False, {"de"}], "the first is fetched, the other never")


# ---------------------------------------------------------------- a backup
PARTS = ["books", "videos", "studio", "decks"]


def everything():
    """A backup of everything with four shelves in it."""
    import hashlib
    inner = {}
    for p in PARTS:
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("x-%s.txt" % p, p)
        inner[p + ".zip"] = b.getvalue()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("parseh-everything.json", json.dumps({"format": "parseh-everything/1", "exported": "2026-01-02",
                                                         "files": {n: {"sha256": hashlib.sha256(b).hexdigest(), "size": len(b)} for n, b in inner.items()}}))
        for n, b in inner.items():
            z.writestr(n, b)
    return out.getvalue()


@contextlib.contextmanager
def slow_shelves(t, d):
    """Each shelf takes ten seconds to be put back -> the log of those that were."""
    import wholebackup
    H, log = d.serve.Handler, t.tmp / "restored.log"
    real = H._whole_env
    log.write_text("")

    def env(self):
        e = real(self)

        def put_back(part):
            def put(_path, _replace):
                time.sleep(10)
                dead()
                with open(log, "a", encoding="utf-8") as fh:
                    fh.write(part + "\n")
                return {"restored": [part], "kept": [], "warnings": []}
            return put
        return wholebackup.Env(pack=e.pack, restore={p: put_back(p) for p in e.restore}, anki=e.anki, clips=e.clips)
    fresh()
    with mock.patch.object(H, "_whole_env", env), mock.patch.object(H, "_write_library", lambda self: None):
        try:
            yield lambda: log.read_text(encoding="utf-8").split()
        finally:
            killed(t)


def load(d, again=""):
    r = d.ask("POST", "/m/settings/api/backup-look?name=all.zip", everything(), headers={"Content-Type": "application/zip"})
    assert r.status == 200, r.text
    r = d.post("/m/settings/api/backup-load", {"token": r.json["token"], "replace": False, "again": again})
    assert r.status == 202, r.text
    return r.json["task"]


def record(t, tid):
    return json.loads((t.tmp / "config" / "tasks" / (tid + ".json")).read_text(encoding="utf-8"))


@test("a backup, killed three times while it is loaded")
def _(t):
    d = A.door(t, app=True)
    with slow_shelves(t, d) as back:
        tid = load(d)
        kept = Path(record(t, tid)["resume"]["path"])
        t.lacks(str(kept), "/.tmp/", "the file is kept where nothing sweeps it")
        for n in (1, 2, 3):
            t.clock.move(15)
            killed(t)
            first = started(d)
            t.eq([first["busy"], [w.get("resumed") for w in first["work"] if w.get("id") == tid]], [True, [True]], "started again it goes on (%d)" % n)
            t.eq([d.get("/m/settings/api/task?id=" + tid).json["state"], [r["say"] for r in rows(d, "backup-load")]], ["running", ["Resumed after Parseh restarted"]], "and Settings says so (%d)" % n)
        t.clock.move(100)
        t.eq([back(), record(t, tid)["state"], kept.exists()], [PARTS, "done", False], "every shelf is put back, each once, and the file goes")


@test("a backup, killed in the last moment of its loading")
def _(t):
    d = A.door(t, app=True)
    for gone in (False, True):
        with slow_shelves(t, d) as back:
            pages = []

            def library(_self):                             # the shelf's page is written again, once every part is in
                pages.append(1)
                time.sleep(10)
                dead()
            with mock.patch.object(d.serve.Handler, "_write_library", library):
                tid = load(d)
                t.clock.move(10 * len(PARTS) + 5)
                t.eq([back(), len(pages), record(t, tid)["state"]], [PARTS, 1, "running"], "every part is in, and it has not ended")
                killed(t)
                if gone:
                    Path(record(t, tid)["resume"]["path"]).unlink()
                started(d)
                t.clock.move(100)
                row = next(r for r in rows(d, "backup-load") if r["id"] == tid)
                t.eq([back(), len(pages), row["state"], row["say"], row["offers"]], [PARTS, 2, "done", "Done — it went on after Parseh restarted", []],
                     "it ends as loaded, nothing twice, nothing asked for, the shelf's page written" + (": its file gone" if gone else ""))


@test("a backup, Cancel pressed and then killed")
def _(t):
    d = A.door(t, app=True)
    with slow_shelves(t, d) as back:
        tid = load(d)
        t.clock.move(15)
        d.post("/settings/api/tasks/act", {"task": tid, "do": "cancel"})
        killed(t)
        t.eq(record(t, tid)["state"], "running", "killed in the second shelf")
        started(d)
        t.clock.move(100)
        t.eq([back(), record(t, tid)["state"]], [PARTS, "done"], "it is never left half loaded: every shelf is there")


@test("a backup whose file is gone")
def _(t):
    d = A.door(t, app=True)
    with slow_shelves(t, d) as back:
        tid = load(d)
        t.clock.move(25)
        killed(t)
        Path(record(t, tid)["resume"]["path"]).unlink()
        started(d)
        t.clock.move(5)
        r = rows(d, "backup-load")[0]
        t.eq([r["say"], [(o["do"], o["label"]) for o in r["offers"]]],
             ["Loaded the books and the videos; the studio's documents and the exercise decks were not loaded: the backup file is not here any more.",
              [("choose", "Choose the backup again"), ("cancel", "Cancel")]], "it says what was loaded, what was not, and asks for the file")
        t.eq([d.get("/__work/pending").json["pending"], load(d, again=tid)], [0, tid], "the same backup chosen again goes on with it")
        t.clock.move(100)
        t.eq([back(), rows(d, "backup-load")], [PARTS, []], "only the two that were missing are loaded")


# ---------------------------------------------------------------- a film
@test("a film sent in pieces, cut in the middle of one")
def _(t):
    d = A.door(t, app=True)
    fresh()
    size, step = 9 * MB + 12345, 4 * MB
    film = bytes(range(251)) * (size // 251 + 1)
    film = film[:size]
    begin = lambda: d.post("/youtube/api/film/begin", {"name": "talk.mp4", "bytes": size}).json                        # noqa: E731
    have = lambda: d.get("/youtube/api/film/have?up=" + up).json                                                        # noqa: E731

    def put(at, body):
        return d.ask("PUT", "/youtube/api/film/piece?up=%s&offset=%d" % (up, at), body, headers={"Content-Type": "application/octet-stream"}).json
    b = begin()
    up = b["up"]
    t.eq([b["have"], put(0, film[:step])["have"]], [0, step], "the first piece is in")
    killed(t)
    t.eq([have()["have"], have()["done"]], [step, False], "killed while the second came: what is there is the first, whole")
    t.eq(begin(), {"ok": True, "up": up, "have": step, "size": size}, "the same film chosen again goes on with it")
    t.eq([put(0, film[:step])["have"], have()["have"]], [step, step], "a piece it has already is not written twice")
    put(step, film[step:2 * step])
    r = put(2 * step, film[2 * step:])
    t.eq([r["done"], Path(r["path"]).read_bytes() == film, str(t.tmp) in r["path"]], [True, True, True], "and it is whole")


@test("the shell's first word of its network is waited for from the moment Parseh listens")
def _(t):
    A.door(t, app=True)
    import metered

    def waits(after):
        """What was on its way goes on now, and the shell says its network `after` s later -> how long it was waited for."""
        th = threading.Thread(target=lambda: (time.sleep(after), metered.report(True)))
        th.start()
        was = t.clock.now()
        metered._grace()
        out = t.clock.now() - was
        th.join()
        return out
    fresh()
    t.clock.move(60)                                    # a slow device: long between Parseh's first line and its listening
    metered.bound()
    t.near(waits(1), 1, .3, "it waits until the shell says it")
    t.eq(metered.is_metered(), True, "and it is heard")
    fresh()
    metered.bound()
    t.clock.move(metered.REPORT_GRACE - 1)
    metered.bound()                                     # (said again, it begins nothing anew)
    t.near(waits(3), 1, .3, "four seconds from the listening are the most")
    t.near(waits(0), 0, .1, "and then it is waited for no more")
    fresh()
