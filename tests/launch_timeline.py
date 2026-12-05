# SPDX-License-Identifier: GPL-3.0-or-later
"""THE LAUNCH'S TIMELINE (a0.8.0 U5, tests/app_launch.mjs and its measuring tool): every piece of work a start of
the device's server begins -- the repairs, the LaTeX drawings' cache, sync, the studio's start-up, the requests the
pages make -- written down as one JSON line each when it ends: {"what", "thread", "t0", "t1", "cpu"} (wall-clock
seconds since the epoch, and the CPU seconds of the thread that ran it).  Internal: tests/app_device.py installs it
when APPDEV_TIMELINE names a file; nothing in Parseh reads it."""
import functools
import json
import sys
import threading
import time

_LOCK = threading.Lock()
_OUT = {"f": None}


def note(what, t0, t1, cpu, **more):
    row = {"what": what, "thread": threading.current_thread().name, "t0": round(t0, 4), "t1": round(t1, 4),
           "cpu": round(cpu, 4)}
    row.update(more)
    with _LOCK:
        if _OUT["f"] is not None:
            _OUT["f"].write(json.dumps(row) + "\n")
            _OUT["f"].flush()


def mark(what, **more):
    t = time.time()
    note(what, t, t, 0.0, **more)


def timed(what, fn):
    if getattr(fn, "_timed", False):
        return fn

    @functools.wraps(fn)
    def run(*a, **k):
        t0, c0 = time.time(), time.thread_time()
        try:
            return fn(*a, **k)
        finally:
            note(what, t0, time.time(), time.thread_time() - c0)
    run._timed = True
    return run


def wrap(obj, attr, what):
    fn = getattr(obj, attr, None)
    if callable(fn):
        setattr(obj, attr, timed(what, fn))


def install(path, serve):
    _OUT["f"] = open(path, "a", encoding="utf-8", buffering=1)
    mark("serve imported")
    import synclog
    import syncexchange
    import syncjobs
    import tasks
    wrap(serve, "shelf_housekeeping", "housekeeping (all of it)")
    wrap(serve, "_repair_latex_cache", "housekeeping: the LaTeX drawings' cache")
    wrap(serve, "latex_used", "  latex_used (every document parsed)")
    wrap(serve, "studio_started", "the studio's start-up")
    wrap(serve, "later_inbox", "the Review later inbox")
    wrap(serve, "hub_counts", "hub counts (computed)")
    wrap(serve, "_sweep_scratch", "sweep .tmp/")
    wrap(serve, "_sweep_heavy_parts", "sweep heavy parts")
    wrap(synclog, "wait_for_page", "waits for the first page")
    wrap(serve, "launch_settled", "housekeeping waits for the rest of the launch")
    wrap(synclog, "_scan", "sync: walk of the shelves")
    wrap(syncexchange, "recover_at_start", "sync: recovery")
    wrap(syncexchange, "sync_with", "sync: an exchange with a partner")
    wrap(syncjobs, "start", "jobs: loop started")
    wrap(tasks, "start_up", "tasks: start-up")
    for lst in (serve.START_AFTER_BIND,):
        for i, row in enumerate(lst):
            lst[i] = (row[0], timed("start step: " + row[0], row[1])) + tuple(row[2:])
    real_bind = serve._after_bind

    def after_bind():
        mark("bound")
        return real_bind()
    serve._after_bind = after_bind
    real_route = serve.Handler._route

    def route(self, method, path):
        t0, c0 = time.time(), time.thread_time()
        try:
            return real_route(self, method, path)
        finally:
            note("request " + method + " " + path, t0, time.time(), time.thread_time() - c0, request=True)
    serve.Handler._route = route
    print("launch_timeline: writing to %s" % path, file=sys.stderr, flush=True)
