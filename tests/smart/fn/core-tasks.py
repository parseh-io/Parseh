# SPDX-License-Identifier: GPL-3.0-or-later
"""LONG WORK THAT OUTLIVES PARSEH (lib/tasks.py, lib/tasksay.py, lib/workstate.py): what is kept of it, what a start makes of what was
left open, how it waits, what Stop and Cancel mean, and what /__work says.  A worker here waits on an Event (`go`): the
test says when it goes on, and the clock when it sleeps."""
import ast
import json
import os
import re
import shutil
import threading
import time
from pathlib import Path
from unittest import mock

from fn import ROOT, test

TID, OTHER = "0123456789abcdef", "fedcba9876543210"
RECIPE = {"kind": "fetch-film", "url": "u"}


class Kept:
    """The registry as a Parseh just started has it, over the test's own tree."""
    def __init__(self, t, app=True):
        import tasks
        import workstate
        self.tasks, self.d, self.clock = tasks, t.door(app=app), t.clock
        self.root, self.dir, self.go = t.tmp / "root", Path(tasks.where()), threading.Event()
        tasks.ROOT, workstate.LOCAL = lambda: str(self.root), None
        self.killed()
        tasks._RESUMERS.clear()
        tasks._CANCELLERS.clear()

    def killed(self):
        """Parseh started again: nothing in memory, only what is on the disk."""
        self.tasks._TASKS.clear()
        self.tasks._STATE["loaded"] = False

    def disk(self, tid=TID):
        return json.loads((self.dir / (tid + ".json")).read_text(encoding="utf-8"))

    def left(self, tid=TID, **fields):
        """A record that a Parseh now closed left behind, a minute ago."""
        self.dir.mkdir(parents=True, exist_ok=True)
        rec = dict(id=tid, kind="fetch", state="running", line="Fetching", label="Fetching a film", done=2, total=5, at=time.time() - 60, expect=None, act="download")
        (self.dir / (tid + ".json")).write_text(json.dumps(dict(rec, **fields)), encoding="utf-8")

    def end(self):
        self.go.set()
        self.clock.rest()

    state = lambda self, tid=TID: self.tasks.get(tid)["state"]
    pending = lambda self: self.d.get("/__work/pending").json

    def work(self, tid=TID, after=None):
        got = self.d.get("/__work" + ("?after=" + after if after else "")).json
        return got, [w for w in got["work"] if w["id"] == tid]


@test("a task is written at each change")
def _(t):
    k = Kept(t)

    def work(say):
        say("Unpacking", 1, 4)
        k.go.wait()
        return {"dir": "books/x", "line": "Added"}
    tid = k.tasks.start("book", "Adding X", work, expect="books/x", _token="secret")
    t.clock.rest()
    got = k.disk(tid)
    t.eq([got[x] for x in ("kind", "state", "line", "done", "total", "expect")], ["book", "running", "Unpacking", 1, 4, "books/x"], "the file says how far it is")
    t.ok("_token" in [x for r in k.tasks.each() for x in r], "what is only for this run is kept in memory")
    t.eq([x for r in (got, k.tasks.get(tid)) for x in r if x.startswith("_")], [], "and neither written nor handed out")
    k.end()
    k.killed()
    got = k.tasks.get(tid)
    t.eq([got["state"], got["line"], got["result"]["dir"]], ["done", "Added", "books/x"], "its end is read back after a restart")
    t.eq(os.listdir(k.dir), [tid + ".json"], "nothing half-written is left beside it")
    t.eq([k.tasks.get(x) for x in ("zz", "../" + tid)], [None, None], "a name that is no task's is not looked for")


@test("work that fails says why")
def _(t):
    k = Kept(t)

    def work(_say):
        raise ValueError("that zip is damaged")
    tid = k.tasks.start("deck", "Adding a deck", work)
    t.clock.rest()
    t.eq([[x[f] for f in ("state", "error", "line")] for x in (k.tasks.get(tid), k.disk(tid))], [["failed", "that zip is damaged", "that zip is damaged"]] * 2,
         "it failed, in the work's own sentence, in memory and in its file")


@test("a start goes on with what was left running")
def _(t):
    k, seen = Kept(t), []

    def go_on(say):
        seen.append((say.id, say.args, say.record.get("resumed")))
        k.go.wait()
        return {"line": "Fetched"}
    k.tasks.resumer("fetch-film", go_on)
    k.left(resume=RECIPE)
    k.tasks.start_up()
    t.clock.rest()
    t.eq(seen, [(TID, RECIPE, True)], "the same task goes on, by its recipe, and knows that it was resumed")
    t.eq([k.disk()["state"], k.disk().get("resumed")], ["running", True], "the file says so")
    k.end()
    got = k.tasks.get(TID)
    t.eq([got["state"], got["line"], got["resumed"]], ["done", "Fetched", True], "and it ends as the same task")


@test("a start closes what nothing goes on with")
def _(t):
    k = Kept(t)
    k.left(resume={"kind": "nobody-knows-this"})
    k.left(OTHER, total=0, done=0)
    k.tasks.start_up()
    got = k.tasks.get(TID)
    t.eq([got["state"], got["line"], got["stopped"]], ["stopped", "Stopped when Parseh closed — 40 % was done", True], "stopped, and how much was done")
    t.eq(k.disk()["state"], "stopped", "written")
    t.eq(k.tasks.get(OTHER)["line"], "Stopped when Parseh closed", "with nothing counted no share is said")
    t.eq(k.pending(), {"pending": 0, "needs_unmetered": False}, "nothing waits to go on")


@test("what a task was to make is there")
def _(t):
    k = Kept(t)
    made = k.root / "books/german/x"
    made.mkdir(parents=True)
    for how in ("a start", "a look with no start"):
        os.utime(made, (time.time(),) * 2)
        k.left(expect="books/german/x")
        k.killed()
        if how == "a start":
            k.tasks.start_up()
        got = k.tasks.get(TID)
        t.eq([got["state"], got["line"], got.get("result")], ["done", "Done", {"dir": "books/german/x", "recovered": True}], "%s: newer than the task, so it is done" % how)
        os.utime(made, (time.time() - 3600,) * 2)
        k.left(expect="books/german/x")
        k.killed()
        if how == "a start":
            k.tasks.start_up()
        t.eq(k.state(), "stopped", "%s: older than the task, so it is another's" % how)


@test("a record in the folder of an older Parseh")
def _(t):
    k, old = Kept(t), t.tmp / "config/adding/tasks"
    old.mkdir(parents=True)
    (old / (TID + ".json")).write_text(json.dumps({"id": TID, "state": "running", "at": time.time()}), encoding="utf-8")
    t.eq([k.tasks.get(TID), (k.tasks.get(TID, also=(str(old),)) or {}).get("state")], [None, "stopped"], "it is read where the caller says to look too")


@test("a task waits till it is woken")
def _(t):
    k, steps = Kept(t), []

    def work(say):
        say("Fetching", 1, 10)
        say.wait("waiting for Wi-Fi", unmetered=True)
        steps.append("woken")
        k.go.wait()
    k.tasks.resumer("fetch-film", work)
    tid = k.tasks.start("fetch", "Fetching a film", work, resume=RECIPE)
    t.clock.rest()
    t.eq([[x["state"], x["waiting"], x["unmetered"]] for x in (k.tasks.get(tid), k.disk(tid))], [["waiting", "waiting for Wi-Fi", True]] * 2, "it waits, and for what, in memory and in its file")
    t.eq(k.pending(), {"pending": 1, "needs_unmetered": True}, "one waits, for a network with no meter")
    got, mine = k.work(tid)
    t.eq([(w["phase"], w["waiting"]) for w in mine], [("waiting for Wi-Fi", True)], "the work list says what it waits for")
    t.eq(got["busy"], True, "and Parseh is busy, so that a device does not close it")
    t.eq([k.tasks.wake("waiting for a person"), steps], [0, []], "another reason wakes nothing")
    t.eq(k.tasks.wake("waiting for Wi-Fi"), 1, "its own does")
    t.clock.rest()
    got = k.tasks.get(tid)
    t.eq([steps, got["state"], "waiting" in got, k.work(tid)[0]["busy"]], [["woken"], "running", False, True], "it runs again and says no reason")
    t.eq(k.pending(), {"pending": 1, "needs_unmetered": False}, "any network will do now")
    k.end()
    t.eq([k.state(tid), k.pending()], ["done", {"pending": 0, "needs_unmetered": False}], "it ends, and nothing is left to go on with")


@test("one task woken by its name")
def _(t):
    k = Kept(t)
    work = lambda say: say.wait("waiting for Wi-Fi", unmetered=True)
    a, b = k.tasks.start("fetch", "A", work), k.tasks.start("fetch", "B", work)
    t.clock.rest()
    t.eq(k.tasks.wake("waiting for Wi-Fi", tid=b), 1, "Go on over mobile data wakes one")
    t.clock.rest()
    t.eq([k.state(a), k.state(b)], ["waiting", "done"], "that one, and the other still waits")
    k.tasks.wake("waiting for Wi-Fi")
    t.clock.rest()


@test("what waits is known before the start has gone on with it")
def _(t):
    k = Kept(t)
    k.tasks.resumer("fetch-film", lambda _say: {})
    k.left(state="waiting", waiting="waiting for Wi-Fi", unmetered=True, resume=RECIPE)
    t.eq(k.pending(), {"pending": 1, "needs_unmetered": True}, "read from the disk")


@test("Stop keeps what arrived, and Start again goes on from it")
def _(t):
    k, thrown, got = Kept(t), [], []
    k.tasks.canceller("fetch-file", lambda rec: thrown.append(rec["id"]))

    def work(say):
        while len(got) < 50:
            say.check()
            got.append(1)
            say("Fetching", len(got) * 1000, 50000)
            time.sleep(1)
        return {"line": "Done"}
    k.tasks.resumer("fetch-file", work)
    tid = k.tasks.start("fetch", "Fetching", work, resume={"kind": "fetch-file", "url": "u"}, unit="bytes")
    t.clock.move(5)
    card = lambda: k.d.get("/settings/api/tasks/state?kinds=fetch-file").json["tasks"]
    press = lambda do: k.d.post("/settings/api/tasks/act", {"task": tid, "do": do}).status
    offers = lambda: [o["label"] for o in card()[0]["offers"]]
    t.eq([card()[0]["done"], offers()], [6000, ["Stop"]], "while it runs its card counts, and offers Stop")
    press("stop")
    t.clock.move(2)
    t.eq([k.state(tid), k.tasks.get(tid).get("dismissed"), thrown], ["stopped", None, []], "it stops, and nothing that arrived is thrown away")
    t.eq([card()[0]["say"], offers()], ["Stopped: 6.0 kB of 50 kB arrived and are kept", ["Start again", "Close"]], "the card says so, and offers Start again")
    press("go-on")
    t.clock.move(60)
    t.eq([k.state(tid), len(got)], ["done", 50], "started again it goes on from the seventh, not from the first")


@test("Cancel throws away what arrived")
def _(t):
    k, thrown = Kept(t), []
    k.tasks.canceller("fetch-file", lambda rec: thrown.append(rec["id"]))

    def work(say):
        while True:
            say.check()
            time.sleep(1)
    tid = k.tasks.start("fetch", "Fetching", work, resume={"kind": "fetch-file"})
    k.tasks.cancel(tid)
    t.clock.move(2)
    got = k.tasks.get(tid)
    t.eq([got["state"], got["line"], got["dismissed"], thrown], ["stopped", "Cancelled", True, [tid]], "it is cancelled, off the page, and its leftovers go")


@test("a failure offers Start again, and the same work anew takes its place")
def _(t):
    k = Kept(t)

    def work(say):
        say("Fetching", 10, 100)
        raise RuntimeError("the host did not answer")
    k.tasks.resumer("fetch-file", work)
    how = dict(resume={"kind": "fetch-file", "url": "u"}, unit="bytes")
    first = k.tasks.start("fetch", "Fetching", work, **how)
    t.clock.rest()
    card = lambda: k.d.get("/settings/api/tasks/state?kinds=fetch-file").json["tasks"]
    t.eq([(c["say"], c["failed"], [o["label"] for o in c["offers"]]) for c in card()], [("the host did not answer", True, ["Start again", "Close"])], "its card says why, and offers Start again")
    k.tasks.start("fetch", "Fetching", lambda _say: {}, **how)
    t.clock.rest()
    t.eq([k.tasks.get(first).get("dismissed"), card()], [True, []], "the same work done, the failed card is gone")


# A PRESS IS FINAL on the disk for these kinds (tasks.resumer(..., final=True)) ...
FINAL = {"reading", "reading-queue", "glosscount", "gloss", "textgloss"}
# ... and these, pressed and then killed before the work noticed, go on at the next start.  A NEW KIND GOES IN ONE OF THE
# TWO, by what a person who pressed Stop or Cancel would find after a kill.
GOES_ON = {"wordpack", "words-pack-get", "wordmachine", "take-all", "arasaac", "analysis-install", "sentmodel-install", "fetch-queue", "backup-load"}


def registered():
    """What goes on with a task, as the modules said when they were read."""
    import glosscount                                   # noqa: F401
    import glossjob                                     # noqa: F401
    import serve                                        # noqa: F401
    import tasks
    import texts                                        # noqa: F401
    return set(tasks._RESUMERS), set(tasks._FINAL)


REGISTERED = registered()                               # before any test empties it


def started():
    """-> {kind of a recipe that some file starts}, read from the code."""
    kinds = set()
    for path in [ROOT / "serve.py"] + [p for d in ("lib", "markdown", "youtube") for p in sorted((ROOT / d).rglob("*.py"))]:
        text = path.read_text(encoding="utf-8")
        if "tasks" not in text or path == ROOT / "lib/tasks.py":
            continue
        nodes, names, dicts = list(ast.walk(ast.parse(text))), {}, {}
        for n in nodes:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                if isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                    names[n.targets[0].id] = n.value.value
                elif isinstance(n.value, ast.Dict):
                    dicts[n.targets[0].id] = n.value
        word = lambda v: v.value if isinstance(v, ast.Constant) else names.get(getattr(v, "id", None), "%s:%d cannot be read" % (path.name, v.lineno))
        for n in nodes:
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)):
                continue
            if n.func.attr == "start" and (getattr(n.func.value, "id", None) == "tasks" or any(x.arg == "resume" for x in n.keywords)):
                recipe = next((x.value for x in n.keywords if x.arg == "resume"), None)
                recipe = dicts.get(recipe.id) if isinstance(recipe, ast.Name) else recipe
                if recipe is not None:
                    kinds.add(next(word(v) for q, v in zip(recipe.keys, recipe.values) if getattr(q, "value", None) == "kind"))
    return kinds


@test("every kind of work is on one of the two lists")
def _(t):
    t.eq(sorted(REGISTERED[0]), sorted(FINAL | GOES_ON), "a new kind says which it is, in this file")
    t.eq(sorted(REGISTERED[1]), sorted(FINAL), "the final ones say so in the code")
    t.eq(sorted(started()), sorted(REGISTERED[0]), "whatever is started with a recipe has what goes on with it")


@test("Parseh killed right after Stop or Cancel")
def _(t):
    k = Kept(t)
    with mock.patch.object(k.tasks, "_FINAL", set(FINAL)):
        for kind in sorted(FINAL | GOES_ON):
            found = []
            for press in (k.tasks.stop, k.tasks.cancel):
                go = threading.Event()
                k.tasks._RESUMERS[kind] = lambda _say: {}
                tid = k.tasks.start("fetch", "Fetching", lambda _say, go=go: go.wait() and {}, act=None, resume={"kind": kind})
                t.clock.rest()
                press(tid)                              # and the work has not looked yet
                there = t.tmp / "killed" / tid
                shutil.copytree(k.dir, there)
                go.set()
                t.clock.rest()
                with mock.patch.object(k.tasks, "STORE", str(there)), mock.patch.object(k.tasks, "_TASKS", {}), mock.patch.object(k.tasks, "_STATE", {"loaded": False}):
                    k.tasks.load()
                    found.append(k.state(tid))
            want = "stopped" if kind in FINAL else "running"
            t.eq(found, [want, want], "%s: %s" % (kind, "the press holds" if kind in FINAL else "it goes on"))


@test("records that ended go after a week")
def _(t):
    k = Kept(t)
    k.dir.mkdir(parents=True, exist_ok=True)
    old = time.time() - (k.tasks.KEEP_DAYS + 1) * 86400
    for name, state, at in (("a" * 16, "done", old), ("b" * 16, "stopped", old), ("c" * 16, "waiting", old), ("d" * 16, "done", time.time())):
        p = k.dir / (name + ".json")
        p.write_text(json.dumps({"id": name, "state": state}), encoding="utf-8")
        os.utime(p, (at, at))
    half = k.dir / ("e" * 16 + ".tmp")
    half.write_text("{", encoding="utf-8")
    os.utime(half, (old, old))
    k.tasks.sweep()
    t.eq(sorted(os.listdir(k.dir)), ["c" * 16 + ".json", "d" * 16 + ".json"], "an old one that ended and a half-written one go; one that waits stays, whatever its age")


@test("the work list names what was left open, once")
def _(t):
    import activity
    import workstate
    k = Kept(t)

    def go_on(say):
        say("Fetching again")
        k.go.wait()
    k.tasks.resumer("fetch-film", go_on)
    k.left(resume=RECIPE)
    workstate.LOCAL = lambda: activity.snapshot()["running"]
    k.tasks.load()                                      # what serve.py does before its first answer
    got, mine = k.work()
    t.eq([[w.get(f) for f in ("resumed", "phase", "kind", "title", "done", "total")] for w in mine], [[True, "here", "download", "Fetching a film", 2, 5]], "it is in the first answer, before it has gone on")
    t.eq(got["busy"], True, "and Parseh says it is busy")
    k.tasks.start_up()
    t.clock.rest()
    got = k.work()[0]["work"]
    t.eq([(w["id"], w["stage"], w.get("resumed")) for w in got], [(TID, "Fetching again", True)], "gone on with, it is listed once, by the task's name")
    k.end()
    t.eq(k.work()[0]["busy"], False, "ended, Parseh is idle")


@test("the work list names what was left waiting")
def _(t):
    k = Kept(t)
    k.tasks.resumer("fetch-film", lambda _say: {})
    k.left(state="waiting", waiting="waiting for Wi-Fi", unmetered=True, resume=RECIPE)
    k.tasks.load()
    for after in (None, "an-older-engine-0"):
        got, mine = k.work(after=after)
        t.eq((got["busy"], [(w["phase"], w["waiting"], w["resumed"]) for w in mine]), (True, [("waiting for Wi-Fi", True, True)]),
             "busy, with what it waits for: %s" % ("the first question" if not after else "one that knew the Parseh before"))


@test("a question kept open hears a task begin")
def _(t):
    import workstate
    k, got = Kept(t), []
    cursor = workstate.snapshot()["cursor"]
    asker = threading.Thread(target=lambda: got.append((workstate.snapshot(cursor), time.time())))
    asker.start()
    t.clock.rest()
    t.eq(got, [], "nothing has changed, nothing is said")
    at = time.time()
    tid = k.tasks.start("book", "Adding X", lambda _say: k.go.wait() and {})
    t.clock.rest()
    t.ok(got and got[0][1] - at < 0.1 and tid in [w["id"] for w in got[0][0]["work"]], "it is answered at that moment, with the task", got)
    k.end()
    asker.join()


@test("a device asks for its work with its key")
def _(t):
    k = Kept(t, app=True)
    k.left(resume={"kind": "nobody-knows-this"})
    k.tasks.load()
    r = k.d.get("/__add/task/" + TID)
    t.eq((r.status, r.json["state"], r.json["stopped"]), (200, "failed", True), "the add page is told that what it began has stopped")
    t.eq([k.d.get(p).status for p in ("/__work/pending", "/__work")], [200, 200], "with the key it is answered")
    t.eq([k.d.get(p, cookies={"parseh_app_key": "x"}).status for p in ("/__work/pending", "/__work")], [403, 403], "without it, it is not")
