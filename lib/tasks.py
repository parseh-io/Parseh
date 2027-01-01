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
    resumer(name, fn, final=False)   fn(t) goes on with a task whose recipe says {"kind": name}: the same `t` as
                             work's.  `final`: A PRESS IS FINAL (below) for this kind.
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
    stop(tid)                **Stop** (a0.8.3 item 6): a live task is asked to stop as Cancel asks it, but it ends
                             `stopped`, not dismissed, its leftovers kept: what arrived stays where it resumes, and
                             the page offers **Start again** (again()), which goes on from there.
    cancel(tid)              **Cancel**: a live task is asked to stop (t.cancelled() answers True, a wait wakes and
                             raises Cancelled); an ended one is dismissed (no page offers it again).  Either way the
                             canceller its recipe names (canceller(name, fn), fn(record)) throws its leftovers away.
    again(tid, fresh=False)  **Go on** (or, fresh, **Start again**): a stopped or failed record whose recipe has a
                             resumer runs again under the same id, `fresh` in its recipe's args.
    A PRESS IS FINAL (a0.8.8), for the kinds that say so (resumer(..., final=True)): it is on the disk before stop() or
    cancel() answers (`asked`, "stop" or "cancel", until the work has ended), so work killed before it noticed is closed
    at the next start as it was asked, never gone on with.  Every other kind goes on: a backup's load, which runs to its
    end whatever is pressed, must not be left half loaded.  tests/smart/fn/core-tasks.py lists which kind is which.
    THE LOCK (a0.8.8): _LOCK (_COND's too) is the innermost lock there is.  Nothing is called with it held that could
    take another -- no hook, no listener, no work -- so whoever holds a lock of their own may call this module.
    raise Stopped(line, **fields)   from work: ends the task `stopped` with that sentence (and fields: an offer).

act=None starts a task with no /__activity entry of its own: for work a module's own table already shows there (the
reading help's downloads); `shown_as` names that entry, so /__work lists it once.
    on_change(fn)            fn() after every change (lib/workstate.py's long poll).

A RECORD LEFT RUNNING THAT NO RESUMER TAKES is closed: if what it was to make (`expect`) is there and newer than the
task, it is `done` ("recovered"); otherwise `stopped`, with a sentence that says what stopped ("Stopped when Parseh
closed — 40 % was done").  A module may say it in its own words when it reads the record (lib/appadd.py does).

WHERE: config/tasks/, the folder STORE names: a module constant, so tests/test_harness_stores.py asks every harness
to point it (a0.8.7: a folder the check could not see was written into a checkout by unit runs).  Left at its default
it still follows lib/drafts.py's store, so a harness that points only drafts.STORE has its tasks in its tree too.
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
STORE_FORMAT = 1                # a record per task, <id>.json, as the docstring says (lib/version.py "parseh-tasks")
STORE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "tasks")   # the folder
_DEFAULT_STORE = STORE
ROOT = None                  # a function -> the toolbox's root, where a relative `expect` is (serve.py sets it)
TASK_ID = "0123456789abcdef"
LIVE = ("running", "waiting")
ENDED = ("done", "failed", "stopped")

_LOCK = threading.RLock()
_COND = threading.Condition(_LOCK)
_TASKS = {}
_RESUMERS = {}
_FINAL = set()               # the recipes' kinds whose Stop and Cancel are final on the disk (resumer(final=True))
_CANCELLERS = {}
_LISTENERS = []
_STATE = {"loaded": False}
_LOAD = threading.Lock()


def where():
    if STORE and STORE != _DEFAULT_STORE:
        return STORE
    return os.path.join(os.path.dirname(os.path.abspath(drafts.STORE)), "tasks")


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


def resumer(name, fn, final=False):
    _RESUMERS[name] = fn
    (_FINAL.add if final else _FINAL.discard)(name)


def canceller(name, fn):
    _CANCELLERS[name] = fn


class Stopped(Exception):
    """Raised by work: it ends `stopped` with this sentence, and these fields (what the page offers)."""

    def __init__(self, line, **fields):
        Exception.__init__(self, line)
        self.fields = fields


class Cancelled(Exception):
    """Raised in work that was cancelled (Task.check, Task.wait)."""


def _resumer_of(t):
    r = t.get("resume")
    return _RESUMERS.get(r.get("kind")) if isinstance(r, dict) else None


def _auto(t):
    """Goes on by itself at a start: a resumer, and a recipe that is not `manual` (work that cannot go on from
    where it was -- a pip install -- is closed at the start and offered again, by its page, with again())."""
    return bool(_resumer_of(t)) and not (t.get("resume") or {}).get("manual")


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
        # the Working… indicator's bar (a0.8.3 item 6): a download's bytes, or a count, wherever a total is known
        activity.progress(t.get("_act"), stage=line, done=t.get("done") if t.get("total") else None,
                          total=t.get("total") or None)
        _write(t)
        _changed()

    def on_cancel(self, fn):
        """What Stop and Cancel call, besides waking the task: the work's own stop."""
        with _LOCK:
            self.record["_on_cancel"] = fn

    def cancelled(self):
        return bool(self.record.get("_cancel"))

    def check(self):
        if self.cancelled():
            raise Cancelled("Cancelled")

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
            while not t.get("_woken") and not t.get("_cancel"):
                _COND.wait()
            t.update(state="running")
            t.pop("waiting", None)
            t.pop("unmetered", None)
            t.pop("_woken", None)
        activity.progress(t.get("_act"), stage=t.get("line"))
        _write(t)
        _changed()
        self.check()


def _run(t, fn):
    background.lower_this_thread()      # long work gives way to the pages (a0.7.5 P2, lib/background.py)
    act = (activity.begin(t.get("act") or "install", t.get("label") or t.get("line") or "", stage="starting",
                          unit=t.get("unit") if t.get("unit") in ("bytes", "items") else None)
           if t.get("act") is not None else None)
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
    except Cancelled:
        if t.get("_stop"):
            # **Stop**: kept, with what arrived, for Start again (no canceller throws the parts away)
            with _LOCK:
                t.update(state="stopped", line=_stopped_line(t), stopped=True)
        else:
            with _LOCK:
                t.update(state="stopped", line="Cancelled", error="Cancelled", cancelled=True, dismissed=True)
            _cleanup(t)
    except Stopped as e:
        with _LOCK:
            t.update(state="stopped", line=str(e), error=str(e), stopped=True, **e.fields)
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
            t.pop("_cancel", None)
            t.pop("_stop", None)
            t.pop("asked", None)
            t["ended"] = time.time()
        activity.end(act, ok=t["state"] == "done")
        _write(t)
        _changed()
        for told in AFTER_END:
            told()


AFTER_END = []          # fn(): called after any task ended, however it ended (a0.8.11)


def _cleanup(t):
    r = t.get("resume")
    fn = _CANCELLERS.get(r.get("kind")) if isinstance(r, dict) else None
    if fn:
        try:
            fn(_clean(t))
        except Exception:                                        # noqa: BLE001 -- leftovers stay for a sweep
            pass


def _thread(t, fn):
    th = threading.Thread(target=_run, args=(t, fn), name="parseh-task-" + t["id"], daemon=True)
    t["_thread"] = th
    th.start()


def _same(t):
    """What work a record is (a0.8.3 item 6): its `same` field, else its recipe without `fresh`."""
    if t.get("same"):
        return str(t["same"])
    r = t.get("resume")
    if not isinstance(r, dict):
        return None
    return json.dumps({k: v for k, v in r.items() if k != "fresh"}, sort_keys=True)


def _replace_ended(same):
    """The same work started anew: its stopped or failed records leave the pages (no Start again beside a running
    one).  Each is dismissed, not cancelled: nothing of what arrived is thrown away."""
    if not same:
        return
    with _LOCK:
        mem = {k: v for k, v in _TASKS.items()}
    seen = set()
    for t in list(mem.values()) + _records():
        if t["id"] in seen:
            continue
        seen.add(t["id"])
        t = mem.get(t["id"], t)
        if t.get("state") in ("stopped", "failed") and not t.get("dismissed") and _same(t) == same:
            with _LOCK:
                t["dismissed"] = True
            _write(t)


def held(tid):
    """The Task of a record in memory: for the code that has just started it (a queue names its task at once)."""
    with _LOCK:
        return Task(_TASKS[tid])


def start(kind, line, work, expect=None, resume=None, label=None, act="install", **fields):
    _replace_ended(_same(dict(fields, resume=resume)))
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
    asked = t.pop("asked", None)
    t.pop("waiting", None)
    t.pop("unmetered", None)
    if p and os.path.exists(p) and os.path.getmtime(p) >= (t.get("at") or 0) - 1:
        t.update(state="done", line="Done", result={"dir": e, "recovered": True})
    elif asked == "stop":
        t.update(state="stopped", line=_stopped_line(t), stopped=True)
    elif asked:
        t.update(state="stopped", line="Cancelled", error="Cancelled", cancelled=True, dismissed=True)
        _cleanup(t)
    else:
        total = t.get("total") or 0
        line = ("Stopped when Parseh closed — %d %% was done" % int(100 * (t.get("done") or 0) / total)
                if total else "Stopped when Parseh closed")
        line = t.get("closing_line") or line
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
                if _auto(t) and not t.get("asked"):         # (asked: stopped by the person before the kill)
                    t.update(resumed=True, _pending=True)
                    t.pop("again", None)            # a restart, not a press (a resumer reads which)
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
    if t.get("state") in LIVE and not (_auto(t) and not _STATE["loaded"]):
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


def _stopped_line(t):
    done, total = t.get("done") or 0, t.get("total") or 0
    if t.get("unit") == "bytes" and done:
        return "Stopped: %s of %s arrived and are kept" % (activity.size(done), activity.size(total)) \
            if total else "Stopped: %s arrived and are kept" % activity.size(done)
    if done and total:
        return "Stopped: %d of %d are here and are kept" % (done, total)
    return "Stopped"


def _ask(tid, how):
    """Stop or Cancel said to a live task: its mark on the disk where a press is final for its kind, a wait woken, the work's own hook called --
    the hook with no lock held (the module's docstring, THE LOCK) -> the task, or None when it is not live here."""
    with _COND:
        t = _TASKS.get(tid)
        if not t or t.get("state") not in LIVE:
            return None
        if how == "stop":
            t["_stop"] = True
        t["_cancel"] = True
        r = t.get("resume")
        final = isinstance(r, dict) and r.get("kind") in _FINAL
        if final:
            t["asked"] = "stop" if t.get("_stop") else how
        _COND.notify_all()
        hook = t.get("_on_cancel")
    if final:
        _write(t)
    if hook:
        try:
            hook()                          # the work's own stop (a download's cancel event)
        except Exception:                   # noqa: BLE001
            pass
    return t


def stop(tid):
    """**Stop** -> the record, or None when it is not running here.  The work sees it as Cancel (t.check(),
    t.cancelled(), a wait woken, its own `_on_cancel` hook) and ends `stopped`, kept for again()."""
    t = _ask(tid, "stop")
    if t is None:
        return None
    with _LOCK:
        return _clean(t)


def cancel(tid):
    """**Cancel** -> the record after it, or None."""
    t = _ask(tid, "cancel")
    if t is not None:
        with _LOCK:
            return _clean(t)
    t = get(tid)
    if not t:
        return None
    with _LOCK:
        t = _TASKS.get(tid) or t
        t.update(dismissed=True)
        if t.get("state") in LIVE:
            t.update(state="stopped", line="Cancelled", cancelled=True)
    _write(t)
    _cleanup(t)
    _changed()
    return _clean(t)


def again(tid, fresh=False):
    """**Go on** / **Start again** -> the record, running again under its id, or None when it cannot."""
    with _LOCK:
        t = _TASKS.get(tid)
    if t is None:
        t = get(tid)
        if t is None:
            return None
    if t.get("state") in LIVE or not _resumer_of(t):
        return None
    with _LOCK:
        t = _TASKS.get(tid) or t
        for k in ("error", "result", "stopped", "dismissed", "cancelled", "_cancel", "asked"):
            t.pop(k, None)
        r = dict(t.get("resume") or {})
        r["fresh"] = bool(fresh)
        t.update(state="running", resume=r, resumed=False, again=True, at_again=time.time())
        _TASKS[tid] = t
    _write(t)
    _thread(t, _resumer_of(t))
    return _clean(t)


def shown(kinds=None, since=None):
    """What a page that started such work shows (P4.6): the live ones, and the ones that stopped or failed and were
    not dismissed, of these recipe kinds, newest first."""
    out = {}
    with _LOCK:
        for t in _TASKS.values():
            out[t["id"]] = _clean(t)
    for t in _records():
        if t["id"] not in out:
            out[t["id"]] = t
    keep = []
    for t in out.values():
        r = t.get("resume") if isinstance(t.get("resume"), dict) else {}
        if kinds and r.get("kind") not in kinds:
            continue
        if t.get("dismissed"):
            continue
        if t.get("state") in LIVE or t.get("state") in ("stopped", "failed") \
                or (t.get("resumed") and t.get("state") == "done" and time.time() - (t.get("ended") or 0) < 3600):
            keep.append(t)
    return sorted(keep, key=lambda t: -(t.get("at") or 0))


def pending():
    """Whether anything waits to resume: the live records a resumer goes on with, in memory or (before a start
    has read them) on disk; and whether every one of them waits for an unmetered network."""
    with _LOCK:
        mine = [dict(t) for t in _TASKS.values() if t.get("state") in LIVE and _auto(t)]
        known = set(_TASKS)
    if not _STATE["loaded"]:
        mine += [t for t in _records() if t["id"] not in known and t.get("state") in LIVE and _auto(t)
                 and not t.get("asked")]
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
