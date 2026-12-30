# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT PARSEH IS DOING, SAID (lib/workstate.py, lib/activity.py, serve.work_here: /__work, which the app's shell waits on), and
HOW A DEVICE RUNS PARSEH'S TOOLS (lib/inproc.py: the shell's :build process, or this one)."""
import contextlib
import io
import json
import os
import sys
import time
import types
from unittest import mock

from fn import test
from scene import LOADED

A = LOADED["app"]


def record(t, *a, **k):
    import activity
    return activity.entry(*a, **k)


def here(snap):
    return [w for w in snap["work"] if w.get("phase") == "here"]


@contextlib.contextmanager
def doing(fn):
    """The pages' own list of long work is what `fn` gives."""
    import workstate
    with mock.patch.object(workstate, "LOCAL", fn), mock.patch.object(workstate, "LOCAL_TICK", 0.1):
        yield workstate


@test("one piece of work, as it is told")
def _(t):
    A.door(t, app=True)
    import workstate
    r = workstate.local_record(record(t, "r1", "upload", "Copying in a.zip (4 MB)", 1.0, done=10, total=40, stage="receiving"))
    t.eq({k: r[k] for k in ("what", "phase", "partner", "partner_name", "kind", "title", "stage", "id", "bytes_done", "bytes_total", "done", "total")},
         {"what": "job", "phase": "here", "partner": "", "partner_name": "this device", "kind": "upload", "title": "Copying in a.zip (4 MB)", "stage": "receiving", "id": "r1",
          "bytes_done": 10, "bytes_total": 40, "done": 0, "total": 0}, "what it is, where, and how many bytes of how many")
    for done, want in ((1, (1, 3, 0)), (9, (3, 3, 0))):
        r = workstate.local_record(record(t, "r2", "install", "x", 1.0, done=done, total=3, unit="items"))
        t.eq((r["done"], r["total"], r["bytes_total"]), want, "things counted, never more than there are (%d of 3)" % done)
    r = workstate.local_record(record(t, "r3", "build", "x", 1.0))
    t.eq([r[k] for k in ("done", "total", "bytes_total", "stage")], [0, 0, 0, ""], "not counted: no number is made up")


@test("what is told and what is not")
def _(t):
    A.door(t, app=True)
    entries = [record(t, "a", "build", "Rebuilding the reader of A", 1.0, stage="tex2html"), record(t, "b", "build", "Built", 1.0, finished=2.0, ok=True),
               record(t, "job-1", "job", "A PDF — on Desk", 1.0), dict(record(t, "c", "narration", "Record it", 1.0), waits="person")]
    with doing(lambda: list(entries)) as W:
        s = W.snapshot()
        t.eq([s["busy"], [w["id"] for w in here(s)]], [True, ["a"]], "not what has ended, nor what waits for a person, nor a job said elsewhere")
        entries.clear()
        s = W.snapshot()
        t.eq([s["busy"], s["work"]], [False, []], "and nothing once it has ended")

    def broken():
        raise RuntimeError("a table half written")
    with doing(broken) as W:
        t.eq(W.snapshot()["busy"], False, "a list that cannot be read is no work")


@test("the shell waits for a change, and hears it")
def _(t):
    A.door(t, app=True)
    now, asked = [record(t, "a", "lookup", "Getting the Persian dictionary", 1.0, done=5, total=50)], []

    def table():
        asked.append(1)
        if len(asked) == 5:
            now[0] = dict(now[0], done=25)
        return [dict(e) for e in now]
    with doing(table) as W:
        first = W.snapshot()
        at = t.clock.now()
        second = W.snapshot(first["cursor"])
        t.eq([len(asked), [w["bytes_done"] for w in here(second)], second["cursor"] != first["cursor"]], [5, [25], True], "it is held while nothing changes, and answered when the count moves")
        t.ok(t.clock.now() - at < 2, "within a moment", t.clock.now() - at)
        t.eq(W.snapshot()["cursor"], second["cursor"], "no change, no new mark")
        at = t.clock.now()
        W.snapshot(second["cursor"])
        t.near(t.clock.now() - at, 20, 1, "and with none it is answered after 20 s all the same")


@test("a job a computer does for this device")
def _(t):
    A.door(t, app=True)
    import syncjobs
    import workstate

    def told():
        return [(w["stage"], w["done"], w["total"], w["partner_name"]) for w in workstate.snapshot()["work"] if w.get("phase") == "job"]
    rec = {"id": "j1", "kind": "latex-draw", "title": "The drawings of A", "state": "taken", "taken_by": "p-desk", "taken_by_name": "Desk"}
    for change, want, what in (({}, [("taken by Desk", 0, 0, "Desk")], "taken: who has it, and no count"),
                               ({"their_say": "drawing 3 of 5…", "progress": [2, 5]}, [("drawing 3 of 5…", 2, 5, "Desk")], "then what that computer says"),
                               ({"their_say": "building the PDF…", "progress": None}, [("building the PDF…", 0, 0, "Desk")], "a step it does not count"),
                               ({"progress": [12.7, 190.4]}, [("building the PDF…", 12, 190, "Desk")], "a transcript's seconds"), ({"state": "done"}, [], "and nothing at the end")):
        rec.update(change)
        syncjobs._job_work(rec)
        t.eq(told(), want, what)
    syncjobs._job_work(dict(rec, id="j2", state="taken", waits="person"))
    t.eq(told(), [], "one that waits for a person is not work")


@test("the computer keeps what its runner counts, for the device that asked")
def _(t):
    A.door(t)
    import syncexchange
    import syncjobs as J
    seen = []

    def runner(rec, say):
        for words, count in (("drawing 1 of 3…", [0, 3]), ("drawing 2 of 3…", [1, 3]), ("checking…", None)):
            say(words, progress=count) if count else say(words)
            got = J.op_state("p-phone", {"id": rec["id"]}, None)[0]
            seen.append((got["say"], got["progress"]))
        return {}
    J._doc()["doing"]["j3"] = {"id": "j3", "kind": "smart-test", "state": "taken", "asked_by": "p-phone", "say": "starting…", "outputs": {}, "args": {}}
    with mock.patch.dict(J.RUNNERS, {"smart-test": runner}), mock.patch.object(syncexchange, "request"):
        J._work("j3")
    t.eq(seen, [("drawing 1 of 3…", [0, 3]), ("drawing 2 of 3…", [1, 3]), ("checking…", None)], "its words and its count, step by step")
    t.eq(J.op_state("p-phone", {"id": "j3"}, None)[0]["state"], "done", "and that it is done")


@test("everything long the device does is told")
def _(t):
    A.door(t, app=True)
    import activity
    import appmode
    import serve
    import tasks
    import workstate
    tok = activity.begin("upload", "Copying in a.zip (3 MB)", total=3 << 20, stage="receiving")
    activity.progress(tok, done=1 << 20)
    analyzers = types.SimpleNamespace(job=lambda: {"state": "running", "items": ["udpipe", "farahidi", "starlang"], "done": ["udpipe"], "now": "Farahidi", "started": 5.0})
    load = {"id": "0123456789abcdef", "kind": "restore", "act": None, "state": "running", "label": "Loading books.zip…", "line": "Loading books.zip…", "at": 3.0, "done": 0, "total": 1}
    with mock.patch.dict(tasks._TASKS, {load["id"]: load}), mock.patch.dict(sys.modules, {"getanalysis": analyzers}), doing(serve.work_here):
        by = {w["title"]: w for w in here(workstate.snapshot())}
        with mock.patch.object(appmode, "on", return_value=False):
            t.eq(serve.work_here(), [], "a computer, which has no shell, is told nothing")
    t.eq([by["Copying in a.zip (3 MB)"][k] for k in ("bytes_done", "bytes_total", "stage")], [1 << 20, 3 << 20, "receiving"], "a file copied in")
    t.eq(by["Loading books.zip…"]["id"], load["id"], "a backup loaded, by its task")
    t.eq([by["Getting the word analyzers"][k] for k in ("done", "total", "stage")], [1, 3, "Farahidi"], "the analyzers fetched")
    activity.end(tok)
    with doing(serve.work_here):
        t.eq(workstate.snapshot()["busy"], False, "all ended: nothing")


@test("the tidying after the start is told only when it is long")
def _(t):
    A.door(t, app=True)
    import activity
    import serve
    import synclog
    for slow, want in ((30, ["1 of 3: the films and sounds sent and never adopted", "2 of 3: ", "3 of 3: the counts kept for readers that are gone"]), (0, [None, None, None])):
        seen, kept = [], []

        def step(*_a, **_k):
            t.clock.move(slow)
            seen.append(next((e["stage"] for e in activity.snapshot()["running"] if e["kind"] == "tidy"), None))
        with mock.patch.object(synclog, "wait_for_page", lambda: None), mock.patch.object(serve.prefs, "all_of", lambda **k: kept.append(k) or {}), mock.patch.object(serve.filmdoor, "sweep", step), \
                mock.patch.object(serve, "_repair_latex_cache", step), mock.patch.object(serve.make_index, "prune_reader_meta", step):
            serve.shelf_housekeeping(True)
        t.clock.move(0)                                 # (the timer it called off is told so, and ends)
        t.eq([s and s[:len(w or s)] for s, w in zip(seen, want)], want, "%d s a step" % slow)
        t.eq(kept, [{"seed_app_theme": True}], "the first colours are kept before it, for a page with no script")
        t.eq([e for e in activity.snapshot()["running"] if e["kind"] == "tidy"], [], "and it ends")


@test("the start's steps, one that fails among them")
def _(t):
    A.door(t, app=True)
    import serve
    import workstate
    seen = []

    def step():
        seen.append([w["title"] for w in workstate.snapshot()["work"] if w.get("kind") == "start"])

    def fails():
        raise RuntimeError("a step that fails")
    serve._after_bind_steps([("Step one", step, False), ("Step two", fails, False), ("Step three", step, False)])
    t.eq(seen, [["Step one"], ["Step three"]], "each is told while it runs, and one that fails stops none")
    t.eq([w for w in workstate.snapshot()["work"] if w.get("kind") == "start"], [], "and nothing is left")
    t.has([x[0] for x in serve.START_AFTER_BIND], "Getting the studio ready", "the studio is one of them")


@test("a device takes no job, whatever was chosen")
def _(t):
    A.door(t)
    import appmode
    import syncjobs as J
    J.set_switches(send=True, accept=True)
    t.eq(J.switches(), {"send": True, "accept": True}, "a computer keeps its choice")
    with mock.patch.object(appmode, "on", return_value=True):
        J.set_switches(accept=True)
        t.eq([J.switches(), J.capabilities()["accepts"]], [{"send": True, "accept": False}, False], "a device sends and never takes, and says so to its computers")
    t.eq(J.switches()["accept"], True, "the choice is still there")


# ------------------------------------------------------------------------------- how a device runs a tool
TOOL = 'import os, sys\nprint("argv", sys.argv[1:])\nprint("cwd", os.getcwd())\nsys.stderr.write("said\\n")\nif "--exit" in sys.argv:\n    sys.exit(int(sys.argv[-1]))\n'


class Build:
    """The shell's io.parseh.app.BuildProcess."""
    calls, answer = [], {"returncode": 3, "stdout": "built", "stderr": "said"}

    @staticmethod
    def run(script, argv, cwd, ms):
        Build.calls.append([script, json.loads(argv), cwd, ms])
        if isinstance(Build.answer, Exception):
            raise Build.answer
        return json.dumps(Build.answer)


@test("a tool runs in the shell's build process, or here")
def _(t):
    A.door(t, app=True)
    import appmode
    import inproc
    tool = t.tmp / "tool.py"
    tool.write_text(TOOL, encoding="utf-8")
    Build.calls.clear()
    with mock.patch.dict(inproc._JAVA, {"cls": Build}):
        t.eq(inproc.way(), "java", "the shell has it: there")
        r = inproc.run_python("tool.py", ["a", 2], cwd=str(t.tmp), timeout=0.5)
        t.eq([r.returncode, r.stdout, r.stderr, Build.calls], [3, "built", "said", [[str(tool), ["a", "2"], str(t.tmp), 500]]], "given the whole path, its words as words, its folder and its time; its answer is the tool's")
        inproc.run_python(str(tool), [])
        t.eq(Build.calls[-1][3], 0, "no time named: none")
        Build.answer = RuntimeError("the :build process died")
        r = inproc.run_python(str(tool), ["--exit", "4"], cwd=str(t.tmp))
        t.eq([r.returncode, r.stdout, r.stderr], [4, "argv ['--exit', '4']\ncwd %s\n" % os.path.realpath(str(t.tmp)), "said\n"], "it dies: the tool is run here, and answers the same way")
        with mock.patch.object(appmode, "on", return_value=False):
            t.eq(inproc.way(), "process", "a computer has a Python beside this one")
        for asked in ("java", "process", "here"):
            with mock.patch.object(inproc, "FORCE", asked):
                t.eq(inproc.way(), asked, "the way can be named: %s" % asked)
    with mock.patch.dict(inproc._JAVA, {"cls": None}):
        with mock.patch.object(inproc, "FORCE", "java"):
            t.eq(inproc.way(), "process", "named and not there: the next")
        with mock.patch.object(sys, "getandroidapilevel", lambda: 35, create=True):
            t.eq(inproc.way(), "here", "an old shell on Android: here, never a second Python")
        with mock.patch.dict(inproc._NO_SPAWN, {"refused": True}):
            t.eq(inproc.way(), "here", "and here for good once the system refused one (journey/app-start.mjs: the refusal)")


@test("a book built through the shell's build process")
def _(t):
    import shutil
    import inproc
    import fn
    book = t.tmp / "root" / "books" / "english" / "mini-en"
    shutil.copytree(fn.ROOT / "tests/fixtures/books/english/mini-en", book, ignore=shutil.ignore_patterns("reader", ".*"))
    d, ran = A.door(t, app=True), []
    was = inproc.run_python
    try:
        A.here(t.tmp)
        tools = inproc.run_python                       # (the tools as they are, on this test's own shelf)
    finally:
        inproc.run_python = was

    class Shell:
        @staticmethod
        def run(script, argv, cwd, _ms):
            r = tools(script, json.loads(argv), cwd)
            ran.append([os.path.basename(script), r.returncode])
            return json.dumps({"returncode": r.returncode, "stdout": r.stdout, "stderr": r.stderr})
    with mock.patch.dict(inproc._JAVA, {"cls": Shell}):
        t.eq(d.post("/books/english/mini-en/__build", {"what": "html"}).status, 200, "it is taken")
        for _k in range(400):
            st = d.get("/books/english/mini-en/__build/status").json
            if st.get("state") in ("done", "failed"):
                break
            time.sleep(1)
    t.eq([st.get("state"), ran], ["done", [["tex2html.py", 0], ["make_index.py", 0]]], "its tools are run by the shell, and it ends")
    t.has((book / "reader" / "index.html").read_text(encoding="utf-8"), "The Clock and the Wind", "the reader is there")
    t.has((t.tmp / "root" / "books" / "index.html").read_text(encoding="utf-8"), "mini-en", "and the shelf's page names it")


@test("a module that waits for its first use is loaded once")
def _(t):
    import lazymod
    (t.tmp / "lazyprobe_smart.py").write_text("import builtins\nbuiltins.LAZY_SMART = getattr(builtins, 'LAZY_SMART', 0) + 1\nX = 7\n", encoding="utf-8")
    with mock.patch.object(sys, "path", [str(t.tmp)] + sys.path):
        m = lazymod.module("lazyprobe_smart")
        t.eq([m is sys.modules["lazyprobe_smart"], lazymod.pending(m)], [True, True], "it is the module, and not read yet")
        import builtins
        t.eq([m.X, m.X, builtins.LAZY_SMART, lazymod.pending(m)], [7, 7, 1, False], "its first use reads it, once")
    calls = []
    thing = types.SimpleNamespace(a=1)
    later = lazymod.Later(lambda: calls.append(1) or thing, "a thing")
    t.eq(lazymod.pending(later), True, "and so a thing made late")
    later.b = 2
    t.eq([calls, thing.b, later.a], [[1], 2, 1], "made once, and it is that thing")


@test("a file copied in from the device is told while it arrives")
def _(t):
    import door
    import workstate
    d, seen = A.door(t, app=True), []
    body = b"\0" * (4 << 20)

    class Wire(door._Wire):
        def makefile(self, *_a, **_k):
            class Slow(io.BytesIO):                     # looked at each time more of it is asked for
                def read(self, *a):
                    seen.append(workstate.snapshot())
                    return super().read(*a)
            return Slow(self.said)
    head = ("POST /__add/file?name=big-book.zip HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nConnection: close\r\nCookie: parseh_app_key=%s\r\nContent-Type: application/zip\r\nContent-Length: %d\r\n\r\n"
            % (door.PORT, door.KEY, len(body))).encode()
    with doing(d.serve.work_here):
        d.through(Wire(head + body), "a file copied in")
        up = [w for s in seen for w in here(s) if w["kind"] == "upload"]
        t.ok(up and "big-book.zip" in up[0]["title"], "by its name", [w["title"] for w in up[:1]])
        t.eq(sorted({(w["what"], w["partner_name"], w["bytes_total"]) for w in up}), [("job", "this device", 4 << 20)], "as work of this device, and how big it is")
        done = [w["bytes_done"] for w in up]
        t.ok(len(set(done)) > 2 and done == sorted(done), "what has come grows", sorted(set(done)))
        marks = [s["cursor"] for s in seen if s["busy"]]
        t.eq(len(set(marks)) >= len(set(done)), True, "each time with a new mark, which the shell waits for")
        t.eq(workstate.snapshot()["busy"], False, "and it ends")
