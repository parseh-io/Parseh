# SPDX-License-Identifier: GPL-3.0-or-later
"""Live device work. Readers never take an exchange, job or filesystem lock."""
import contextlib
import threading
import time
import uuid

import synclog
import tasks

_active = {}
_results = {}
_remote = {}
_epoch = uuid.uuid4().hex
_revision = 0


def _changed():
    global _revision
    _revision += 1
    _condition.notify_all()


_condition = threading.Condition()


def new_id():
    """A record's id: stable while its work goes on (a0.7.5)."""
    return uuid.uuid4().hex[:16]


class Work:
    """One record of work on this install.  Its `id` (a0.7.5) is given -- a sync session's, which the partner
    shows too and which a restart keeps (lib/syncexchange.py) -- or made here; it does not change while it lives."""

    def __init__(self, what, partner, **fields):
        self.home = synclog.home()
        self.key = object()
        self.fields = dict(what=what, partner=partner, kind="", title="", done=0, total=0,
                           bytes_done=0, bytes_total=0)
        self.fields.update(fields)
        if not self.fields.get("id"):
            self.fields["id"] = new_id()
        self.id = self.fields["id"]
        self.update()

    def update(self, **fields):
        with _condition:
            if getattr(self, "closed", False):
                return                                  # a word from a thread still finishing never opens it again
            if self.key in _active and all(self.fields.get(k) == v for k, v in fields.items()):
                return
            self.fields.update(fields)
            _active[self.key] = (self.home, self.fields)
            _changed()

    def close(self):
        with _condition:
            self.closed = True
            if _active.pop(self.key, None):
                _changed()


@contextlib.contextmanager
def working(what, partner, **fields):
    work = Work(what, partner, **fields)
    try:
        yield work
    finally:
        work.close()


def remote_chunk(partner, phase, item, have, size, session=None):
    """The other end of a transfer. A vanished caller cannot leave a busy indication behind."""
    if not isinstance(item, dict):
        return
    remote(partner, session, phase, phase, item=item, have=have, size=size)


# THE PARTNER'S WORK, SEEN FROM HERE (a0.7.5, P1).  A partner that calls this install shows here as one record
# that lapses REMOTE_LAPSE seconds after its last call.  A caller from a0.7.5 names its sync SESSION in every call:
# the record is then keyed by that id and carries it as its `id`, so one sync is one record here from its first call
# to its last, whatever it does (asking, sending, receiving, waiting, its own apply); a chunk-less step of the
# caller's sends keep-alives (`keep`: the deadline moves, nothing else changes, and nothing is made).  An older
# caller names none: its records are keyed by phase, as before.  A record of this install's own with the same id
# (the session itself, or the apply a device's send ends with) hides the partner's: one record, never two.
REMOTE_LAPSE = 32.0


def remote(partner, session, phase, direction=None, item=None, have=None, size=None, keep=False, **extra):
    """-> True when a record of the partner's is (still) here."""
    home = synclog.home()
    key = (home, partner, session or phase)
    with _condition:
        old = _remote.get(key)
        if keep:
            if old is None:
                return False
            fields = old[1]
            if phase and fields.get("phase") != phase:
                fields = dict(fields, phase=phase)     # what the caller does now, in its own words
                _changed()
            _remote[key] = (time.monotonic() + REMOTE_LAPSE, fields)
            return True
        fields = dict(old[1]) if old else {"id": session or new_id(), "what": "sync", "partner": partner,
                                           "kind": "", "title": "", "done": 0, "total": 0,
                                           "bytes_done": 0, "bytes_total": 0}
        if phase:
            fields["phase"] = phase
        if direction or phase in ("sending", "receiving"):
            fields["direction"] = direction or phase
        if isinstance(item, dict):
            fields.update({k: item.get(k) for k in ("kind", "title", "done", "total")})
            fields.update(bytes_done=have or 0, bytes_total=size or 0)
        elif have is not None:
            fields.update(kind="", title="", done=0, total=0, bytes_done=have or 0, bytes_total=size or 0)
        fields.update(extra)
        _remote[key] = (time.monotonic() + REMOTE_LAPSE, fields)
        _changed()
        return True


def remote_end(partner, phase, session=None):
    with _condition:
        if _remote.pop((synclog.home(), partner, session or phase), None):
            _changed()


def forget_remote(rid):
    """Every partner's record with this id goes (this install's own record of that id lives on, or has ended)."""
    with _condition:
        gone = [k for k, (until, fields) in _remote.items() if fields.get("id") == rid]
        for k in gone:
            del _remote[k]
        if gone:
            _changed()



def direction(fields):
    """"receiving" or "sending": which way a sync record moves things, as seen from here."""
    d = fields.get("direction")
    if d in ("receiving", "sending"):
        return d
    return "sending" if fields.get("phase") == "sending" else "receiving"


def result(partner, line):
    with _condition:
        _results[(synclog.home(), partner)] = line
        _changed()


# WORK ON THIS INSTALL (a0.7.3, P4).  The install's own long work -- a reader built or repaired, an import, a speech
# pack or an analyzer fetched, a long tidying at the start -- lives in the tables that already say it on the pages
# (lib/activity.py's list and the job tables serve.py merges into it).  serve.py hands them in through LOCAL, a
# function -> [entries in lib/activity.py's shape], and snapshot() makes each RUNNING one a record: nothing is kept
# twice, and no table needs to call this module.  Such a record is
#     {"what": "job", "phase": "here", "partner": "", "partner_name": "this device", "kind": <the entry's kind>,
#      "title": <its label>, "stage": <what it is doing now, or "">, "done", "total" (items), "bytes_done",
#      "bytes_total" (bytes), "id": <the entry's id>}
# -- "job" with a partner_name, so that a shell built for a0.7.2 (Parseh for Android build 3) shows it as work it
# follows ("Following work on this device"), keeps its service while it runs and lets it go when it ends.
# The long wait of snapshot(after) looks at LOCAL every LOCAL_TICK seconds, in this process, and only while a
# caller waits: the shell's own long poll is the only loop.
LOCAL = None
LOCAL_TICK = 2.0
HERE = "this device"
_local = {"seen": None}


def _number(v):
    try:
        return max(0, int(v or 0))
    except (TypeError, ValueError):
        return 0


def local_record(e):
    """One running entry of lib/activity.py's shape -> a record of work on this install."""
    rec = dict(what="job", phase="here", partner="", partner_name=HERE, kind=e.get("kind") or "",
               title=e.get("label") or "", stage=e.get("stage") or "", done=0, total=0, bytes_done=0,
               bytes_total=0, id=e.get("id") or "")
    done, total = _number(e.get("done")), _number(e.get("total"))
    if total:
        if e.get("unit"):
            rec.update(done=min(done, total), total=total)
        else:
            rec.update(bytes_done=min(done, total), bytes_total=total)
    return rec


def _local_items():
    if LOCAL is None:
        return []
    try:
        entries = LOCAL() or []
    except Exception:                                   # noqa: BLE001 -- a table that failed is not work
        return []
    out = []
    for e in entries:
        # a job asked of another computer is its own "job" record, with its partner; an entry that waits for a
        # person keeps nothing busy (docs/app.md)
        if not isinstance(e, dict) or e.get("finished") is not None or e.get("kind") == "job" or e.get("waits"):
            continue
        out.append(local_record(e))
    return out


# THE TASK REGISTRY (a0.7.5, P0; lib/tasks.py): its running and waiting tasks are records of their own, from the
# first answer after a start -- a task kept to resume is listed before its thread has begun.  A resumed one says
# `resumed: true`; a waiting one has its reason as `phase` and `waiting: true`, and is busy too: the device's shell
# keeps Parseh running while work left open waits (it lets the engine stop on an idle first answer after a start).  The activity entry a running task has (its `_act`) is not listed twice:
# the record keeps that entry's kind (`act`) and takes the task's id, which a restart does not change.
def task_record(t):
    rec = dict(what="job", phase=t.get("waiting") or "here", partner="", partner_name=HERE,
               kind=t.get("act") or t.get("kind") or "",
               title=t.get("label") or t.get("line") or "", stage=t.get("line") or "", done=0, total=0,
               bytes_done=0, bytes_total=0, id=t.get("id") or "", task=True)
    done, total = _number(t.get("done")), _number(t.get("total"))
    if total:
        if t.get("unit") == "bytes":
            rec.update(bytes_done=min(done, total), bytes_total=total)
        else:
            rec.update(done=min(done, total), total=total)
    if t.get("resumed"):
        rec["resumed"] = True
    if t.get("state") == "waiting":
        rec["waiting"] = True
        if t.get("unmetered"):
            rec["unmetered"] = True
    return rec


def _work_here():
    """This install's work: the tasks' records, then the tables' entries that are no task's."""
    # THE TABLES ARE READ FIRST (a0.7.5): a task names its table's entry (`shown_as`) before that entry is made, so
    # tasks read after the tables always know every entry the tables showed -- read the other way round, a resumed
    # download's new entry could come in between and be listed beside its task
    local = _local_items()
    try:
        # a task whose own work is shown by a record of its own just now (`_quiet`: a fetch from the queue) once
        mine = [t for t in tasks.live() if not t.get("_quiet")]
    except Exception:                                   # noqa: BLE001
        mine = []
    # a task with no activity entry of its own is shown on the list by its module's table (lib/tasks.py `shown_as`)
    acts = {t.get("_act") for t in mine if t.get("_act")} | {t.get("shown_as") for t in mine if t.get("shown_as")}
    return [task_record(t) for t in mine] + [r for r in local if r["id"] not in acts]


def _poke():
    with _condition:
        _changed()


tasks.on_change(_poke)


def _note_local(items):
    """Under the condition: a change in the work on this install is a change of the cursor."""
    seen = repr(items)
    if seen != _local["seen"]:
        _local["seen"] = seen
        _changed()


def snapshot(after=None):
    """An immediate snapshot, or a bounded wait for a change to a known cursor."""
    home = synclog.home()
    deadline = time.monotonic() + 20
    while True:
        local = _work_here()                            # outside the condition: the tables take their own locks
        with _condition:
            def cursor():
                return '%s-%s' % (_epoch, _revision)
            _note_local(local)
            left = deadline - time.monotonic()
            if after == cursor() and left > 0:
                _condition.wait(timeout=min(left, LOCAL_TICK) if LOCAL is not None else left)
                continue
            items = [dict(fields) for tree, fields in _active.values() if tree == home]
            mine = {f.get("id") for f in items}
            now = time.monotonic()
            for key, (until, fields) in list(_remote.items()):
                if now > until:
                    del _remote[key]
                    _changed()
                elif key[0] == home and fields.get("id") not in mine:
                    items.append(dict(fields))
            items.extend(local)
            return dict(busy=bool(items), work=items, cursor=cursor(),
                        last={peer: line for (tree, peer), line in _results.items() if tree == home})
