# SPDX-License-Identifier: GPL-3.0-or-later
"""ONE TASK REGISTRY (a0.7.5, P0): long work that outlives the server, lifted from lib/appadd.py's.

A TASK is a record, kept in memory while this process runs and written atomically to <where()>/<id>.json at each
change (keys that begin with "_" stay in memory only: a thread's handles, a token, an activity name):

    {"id", "kind", "state": running | waiting | paused | done | failed | stopped, "line": what it is doing now,
     "label": what it is called, "done", "total" (items; "unit": "bytes" where they are bytes), "at": its start,
     "expect": the path its work makes (relative to ROOT()) or None, "result" | "error",
     "resume": {"kind": <a resumer's name>, ...its args} or None, "resumed": True once resumed after a start,
     "waiting": the reason while it waits, "unmetered": True when that wait is for an unmetered network}

THE API
    start(kind, line, work, expect=None, resume=None, label=None, act="install", **fields) -> id
        `work(t)` runs in a daemon thread and answers the result (a dict; its "line" is the last line).  `t` is the
        task: t(line, done=None, total=None) says how far it is; t.wait(reason, unmetered=False) blocks it as
        `waiting` until wake(reason); t.args is its resume recipe; t.record the live record.  It is registered in
        /__activity (lib/activity.py, kind `act`) while it runs.  Raising ends it `failed` with the sentence.
    resumer(name, fn)        fn(t) goes on with a task whose recipe says {"kind": name}: the same `t` as work's.
    load()                   at a start: reads the records; each one left running or waiting is kept to resume
                             (a resumer is registered for its recipe) or closed (see below).  Cheap, synchronous.
    start_up()               load(), then each record kept to resume runs its resumer in its own thread.
    get(tid, root=None, also=())   a record (no "_" keys) or None; `also`: older folders to look in too.
    each()                   the records in memory, "_" keys included: for a module's own lookups.
    find(**fields)           the records, in memory and on disk (a task that ended before a restart is only there),
                             whose fields equal these: e.g. a finished add found again by its token's hash.
    live()                   the running and waiting ones, for lib/workstate.py (GET /__work).
    wake(reason, tid=None)   wakes the tasks waiting for `reason` (or the one `tid`, whatever it waits for).
    pending()                {"pending": n, "needs_unmetered": bool}: GET /__work/pending.
    sweep(now=None)          records that ended more than KEEP_DAYS ago go.
    on_change(fn)            fn() after every change (lib/workstate.py's long poll).

A RECORD LEFT RUNNING THAT NO RESUMER TAKES is closed: if what it was to make (`expect`) is there and newer than the
task, it is `done` ("recovered"); otherwise `stopped`, with a sentence that says what stopped ("Stopped when Parseh
closed — 40 % was done").  A module may say it in its own words when it reads the record (lib/appadd.py does).

WHERE: config/tasks/ beside lib/drafts.py's store, so every harness that points drafts.STORE into its tree (they
all must: tests/test_harness_stores.py) has its tasks there too.  STORE, when set, is the folder itself.
Nothing here syncs (config/tasks/ is no unit of lib/syncunits.py) and nothing is served.
"""

import json
import os
import secrets
import threading
import time

import activity
import background
import drafts

KEEP_DAYS = 7
STORE = None                 # the folder; None: <drafts.STORE's folder>/tasks
ROOT = None                  # a function -> the toolbox's root, where a relative `expect` is (serve.py sets it)
TASK_ID = "0123456789abcdef"
LIVE = ("running", "waiting")
ENDED = ("done", "failed", "stopped")

_LOCK = threading.RLock()
_COND = threading.Condition(_LOCK)
_TASKS = {}
_RESUMERS = {}
_LISTENERS = []
_STATE = {"loaded": False}
_LOAD = threading.Lock()


def where():
    return STORE or os.path.join(os.path.dirname(os.path.abspath(drafts.STORE)), "tasks")


def _root(root=None):
    if root:
        return root
    if ROOT:
        return ROOT()
    return os.path.dirname(os.path.dirname(where()))


def _valid(tid):
    return isinstance(tid, str) and len(tid) == 16 and all(c in TASK_ID for c in tid)


def _clean(t):
    return {k: v for k, v in t.items() if not k.startswith("_")}


def _write(t):
    d = where()
    with _LOCK:
        try:
            os.makedirs(d, exist_ok=True)
            tmp = os.path.join(d, t["id"] + ".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(_clean(t), f)
            os.replace(tmp, os.path.join(d, t["id"] + ".json"))
        except (OSError, TypeError, ValueError):
            pass


def _changed():
    for fn in list(_LISTENERS):
        try:
            fn()
        except Exception:                                        # noqa: BLE001 -- a listener is not the work
            pass


def on_change(fn):
    if fn not in _LISTENERS:
        _LISTENERS.append(fn)


def resumer(name, fn):
    _RESUMERS[name] = fn


def _resumer_of(t):
    r = t.get("resume")
    return _RESUMERS.get(r.get("kind")) if isinstance(r, dict) else None


# ------------------------------------------------------------------------------------------------ the work
class Task(object):
    """What `work` and a resumer are handed."""

    def __init__(self, t):
        self.record = t
        self.id = t["id"]
        self.args = dict(t.get("resume") or {})

    def __call__(self, line, done=None, total=None):
        t = self.record
        with _LOCK:
            t["line"] = line
            if done is not None:
                t["done"] = done
            if total is not None:
                t["total"] = total
        activity.progress(t.get("_act"), stage=line)
        _write(t)
        _changed()

    def update(self, **fields):
        with _LOCK:
            self.record.update(fields)
        _write(self.record)
        _changed()

    def wait(self, reason, unmetered=False):
        """Blocks as `waiting` (the reason is /__work's phase) until wake(reason) or wake(reason, this id)."""
        t = self.record
        with _COND:
            t.update(state="waiting", waiting=reason, unmetered=bool(unmetered), _woken=False)
        activity.progress(t.get("_act"), stage=reason)
        _write(t)
        _changed()
        with _COND:
            while not t.get("_woken"):
                _COND.wait()
            t.update(state="running")
            t.pop("waiting", None)
            t.pop("unmetered", None)
            t.pop("_woken", None)
        activity.progress(t.get("_act"), stage=t.get("line"))
        _write(t)
        _changed()


def _run(t, fn):
    background.lower_this_thread()      # long work gives way to the pages (a0.7.5 P2, lib/background.py)
    act = activity.begin(t.get("act") or "install", t.get("label") or t.get("line") or "", stage="starting")
    with _LOCK:
        t["_act"] = act
        t["state"] = "running"
        t.pop("waiting", None)              # a resumed task that waited before decides afresh (t.wait)
        t.pop("unmetered", None)
    _write(t)
    _changed()
    try:
        res = fn(Task(t)) or {}
        with _LOCK:
            t.update(state="done", result=res, line=res.get("line") or "Done", done=t.get("total") or 1,
                     total=t.get("total") or 1)
    except Exception as e:                                       # noqa: BLE001 -- a sentence, said where it began
        with _LOCK:
            t.update(state="failed", error=str(e), line=str(e))
        extra = getattr(e, "answer", None)
        if callable(extra):
            try:
                t["detail"] = extra()
            except Exception:                                    # noqa: BLE001
                pass
    finally:
        with _LOCK:
            t.pop("_act", None)
        activity.end(act, ok=t["state"] == "done")
        _write(t)
        _changed()


def _thread(t, fn):
    th = threading.Thread(target=_run, args=(t, fn), name="parseh-task-" + t["id"], daemon=True)
    t["_thread"] = th
    th.start()


def start(kind, line, work, expect=None, resume=None, label=None, act="install", **fields):
    tid = secrets.token_hex(8)
    t = dict(fields)
    t.update(id=tid, kind=kind, state="running", line=line, label=label or line, done=0, total=0, at=time.time(),
             expect=expect, resume=resume, act=act)
    with _LOCK:
        _TASKS[tid] = t
    _write(t)
    _thread(t, work)
    return tid


# ------------------------------------------------------------------------------------------------ a start
def _close(t, root=None):
    """A record left running or waiting that nothing goes on with: done if what it made is there, else stopped."""
    e = t.get("expect")
    p = os.path.join(_root(root), e) if e and not os.path.isabs(e) else e
    t.pop("waiting", None)
    t.pop("unmetered", None)
    if p and os.path.exists(p) and os.path.getmtime(p) >= (t.get("at") or 0) - 1:
        t.update(state="done", line="Done", result={"dir": e, "recovered": True})
    else:
        total = t.get("total") or 0
        line = ("Stopped when Parseh closed — %d %% was done" % int(100 * (t.get("done") or 0) / total)
                if total else "Stopped when Parseh closed")
        t.update(state="stopped", line=line, error=line, stopped=True)
    _write(t)
    return t


def _records():
    d = where()
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return []
    out = []
    for n in names:
        if n.endswith(".json") and _valid(n[:-5]):
            try:
                with open(os.path.join(d, n), encoding="utf-8") as f:
                    t = json.load(f)
            except (OSError, ValueError):
                continue
            if isinstance(t, dict) and t.get("id") == n[:-5]:
                out.append(t)
    return out


def load():
    """Reads the records once, at a start: a live one is kept to resume, or closed.  `loaded` is said only once
    every record is in memory, so get() never closes one this is about to keep."""
    with _LOAD:
        if _STATE["loaded"]:
            return
        for t in _records():
            if t.get("state") not in LIVE:
                continue
            with _LOCK:
                if t["id"] in _TASKS:
                    continue
                if _resumer_of(t):
                    t.update(resumed=True, _pending=True)
                    _TASKS[t["id"]] = t
                    continue
            _close(t)
        _STATE["loaded"] = True
    _changed()


def start_up():
    """load(), then every record kept to resume goes on, each in its own thread."""
    load()
    with _LOCK:
        todo = [t for t in _TASKS.values() if t.pop("_pending", False)]
    for t in todo:
        _thread(t, _resumer_of(t))


# ------------------------------------------------------------------------------------------------ reading
def get(tid, root=None, also=()):
    if not _valid(tid):
        return None
    with _LOCK:
        t = _TASKS.get(tid)
        if t:
            return _clean(t)
    for d in (where(),) + tuple(also):
        try:
            with open(os.path.join(d, tid + ".json"), encoding="utf-8") as f:
                t = json.load(f)
            break
        except (OSError, ValueError):
            t = None
    if not isinstance(t, dict):
        return None
    t["id"] = tid
    if t.get("state") in LIVE and not (_resumer_of(t) and not _STATE["loaded"]):
        # no thread runs it, and none will: the server was stopped while it ran
        _close(t, root)
    return _clean(t)


def each():
    with _LOCK:
        return [dict(t) for t in _TASKS.values()]


def find(**fields):
    """The records (no "_" keys) whose fields are these, in memory first, then on disk; a live record on disk that
    no thread runs is read as get() reads it."""
    def ok(t):
        return all(t.get(k) == v for k, v in fields.items())
    with _LOCK:
        out = [_clean(t) for t in _TASKS.values() if ok(t)]
        known = set(_TASKS)
    for t in _records():
        if t["id"] not in known and ok(t):
            t = get(t["id"])
            if t:
                out.append(t)
    return out


def live():
    with _LOCK:
        return [dict(t) for t in _TASKS.values() if t.get("state") in LIVE]


def wake(reason, tid=None):
    n = 0
    with _COND:
        for t in _TASKS.values():
            if t.get("state") == "waiting" and (t["id"] == tid if tid else t.get("waiting") == reason):
                t["_woken"] = True
                n += 1
        if n:
            _COND.notify_all()
    return n


def pending():
    """Whether anything waits to resume: the live records a resumer goes on with, in memory or (before a start
    has read them) on disk; and whether every one of them waits for an unmetered network."""
    with _LOCK:
        mine = [dict(t) for t in _TASKS.values() if t.get("state") in LIVE and _resumer_of(t)]
        known = set(_TASKS)
    if not _STATE["loaded"]:
        mine += [t for t in _records() if t["id"] not in known and t.get("state") in LIVE and _resumer_of(t)]
    return {"pending": len(mine),
            "needs_unmetered": bool(mine) and all(t.get("state") == "waiting" and t.get("unmetered") for t in mine)}


def sweep(now=None):
    """Records that ended (and leftover .tmp files) older than KEEP_DAYS go; live ones stay whatever their age."""
    now = now or time.time()
    d = where()
    try:
        names = os.listdir(d)
    except OSError:
        return
    for n in names:
        p = os.path.join(d, n)
        try:
            if not os.path.isfile(p) or now - os.path.getmtime(p) <= KEEP_DAYS * 86400:
                continue
            if n.endswith(".json"):
                with _LOCK:
                    t = _TASKS.get(n[:-5])
                    if t and t.get("state") not in ENDED:
                        continue
                try:
                    with open(p, encoding="utf-8") as f:
                        if json.load(f).get("state") not in ENDED:
                            continue
                except (OSError, ValueError, AttributeError):
                    pass
                with _LOCK:
                    _TASKS.pop(n[:-5], None)
            os.unlink(p)
        except OSError:
            pass
