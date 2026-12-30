# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT THE START OF THE APP LEAVES FOR LATER (serve.launch_settled), and that a tap is answered while the device works: every wait
here is of the standing clock, so what waited, waited by a rule and not by a slow computer."""
import contextlib
import threading
import time
from concurrent.futures import Future
from unittest import mock

from fn import test
from scene import LOADED

A = LOADED["app"]
TAPS = (("GET", "/m/books/"), ("GET", "/m/videos/"), ("GET", "/m/decks/add/"), ("GET", "/m/settings/"), ("GET", "/m/settings/api/summary"), ("PUT", "/__drafts/kit:tap"),
        ("GET", "/__activity"), ("GET", "/__work"), ("GET", "/"))


@contextlib.contextmanager
def launching(t, *going):
    """The server bound this moment, and of its start still going on what `going` names."""
    import serve
    import synclog
    import workstate
    steps, walk = threading.Event(), Future()
    if "steps" not in going:
        steps.set()
    if "walk" not in going:
        walk.set_result(None)
    work = ["sync"] if "sync" in going else []
    now = {"steps": steps.set, "walk": lambda: walk.set_result(None), "sync": work.clear}
    with mock.patch.dict(serve.LAUNCH, {"bound": t.clock.now(), "steps": steps, "open": 0, "last": t.clock.now()}), \
            mock.patch.dict(synclog._RUN, {"initial": walk}), mock.patch.object(workstate, "snapshot", lambda *a, **k: {"work": [{"what": w} for w in work]}):
        yield serve, now


@test("the start's tidying waits for the rest of the start")
def _(t):
    A.door(t, app=True)
    for what, says in (("steps", "the start's steps"), ("walk", "sync's walk of the shelves"), ("sync", "a sync")):
        with launching(t, what) as (serve, end):
            t.clock.move(10)
            t.eq(serve._launch_busy(), says, "it waits for %s" % says)
            end[what]()
            t.eq(serve._launch_busy(), "", "and, that over, for nothing")
    with launching(t) as (serve, _end):
        t.eq(serve._launch_busy(), "the pages", "a page just opened is waited for")
        t.clock.move(serve.LAUNCH_QUIET + .1)
        t.eq(serve._launch_busy(), "", "two quiet seconds are enough")
        t.eq([serve._launch_asked(p) for p in ("/__work?after=3", "/__activity", "/__ready", "/__network")] + [serve._launch_busy()], [False] * 4 + [""], "what the shell asks all the time is no page")
        t.eq([serve._launch_asked("/m/books/"), serve._launch_busy()], [True, "the pages"], "a page being answered is waited for")
        t.clock.move(30)
        t.eq(serve._launch_busy(), "the pages", "however long it takes")
        serve._launch_answered()
        t.eq(serve._launch_busy(), "the pages", "and its two seconds after")
    with launching(t, "sync") as (serve, _end):
        was = t.clock.now()
        t.eq(serve.launch_settled(), "a sync", "a sync that goes on for minutes does not put it off for ever")
        t.near(t.clock.now() - was, serve.LAUNCH_MOST, 1, "two minutes from the start is the most")
    with launching(t) as (serve, _end), mock.patch.dict(serve.LAUNCH, {"bound": None}):
        was = t.clock.now()
        t.eq([serve.launch_settled(), t.clock.now() - was < 1], ["", True], "with no server started it waits for nothing")


@test("a tap is answered while the device syncs")
def _(t):
    import syncpeer
    d = A.door(t, app=True)
    syncpeer._keep({"id": "c" * 32, "name": "Study desk", "cert": "", "addresses": ["10.0.0.9:7654"], "protocol": syncpeer.protocol()})
    called = []

    def silent(*a, **k):
        called.append(t.clock.now())
        time.sleep(600)
        raise syncpeer.Unreachable("nothing answered")
    with mock.patch.object(syncpeer, "call", silent):
        d.post("/settings/api/devices/sync-now", {})
        t.clock.move(5)
        t.eq(len(called) > 0, True, "a sync is under way, and the computer is slow to answer it")
        for method, path in TAPS:
            was = t.clock.now()
            r = d.ask(method, path, {"value": {"text": "x"}} if method == "PUT" else None)
            t.eq([r.status, t.clock.now() - was < .5], [200, True], "%s %s waits for nothing" % (method, path))
        t.clock.move(700)


@test("an answer leaves at once")
def _(t):
    """A small answer in two pieces waits 40 ms for the other end's word where the connection is not told otherwise (Nagle)."""
    import door
    import serve
    d, told = A.door(t, app=True), []
    with mock.patch.object(door._Wire, "setsockopt", lambda self, *a: told.append(a)):
        d.get("/__work")
    t.eq([serve.Handler.disable_nagle_algorithm, [a[-1] for a in told]], [True, [True]], "the connection is told not to wait")


# every page and question whose module is loaded at its first use
LATE = ("/", "/__ready", "/__hub/counts", "/studio/", "/studio/api/library", "/exercises/", "/settings/latex/", "/settings/skills/", "/settings/prompts/", "/settings/speech/",
        "/settings/backups/", "/settings/devices/", "/settings/languages/", "/settings/reading-help/", "/settings/lm-likelihood/", "/settings/arasaac/", "/settings/about/",
        "/settings/analysis/", "/licences/", "/later/", "/lookup/", "/books/add/", "/m/books/", "/m/videos/", "/youtube/", "/youtube/add/", "/clips/", "/anki/sync/", "/__shell",
        "/__prompt/options", "/__work", "/m/settings")


@test("what loads at its first use is there for whoever asks")
def _(t):
    import latexdraw
    for app in (True, False):
        d = A.door(t, app=app)
        latexdraw.compiler = lambda *_a, **_k: None     # (what this computer has installed is not asked)
        t.eq([(p, s) for p, s in ((p, d.get(p).status) for p in LATE) if s >= 500], [], "%s: every page and question answers" % ("the app" if app else "a computer"))
