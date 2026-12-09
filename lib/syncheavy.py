# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A DEVICE HOLDS: a unit without its heavy files (a0.7.1, lane 4A; docs/sync.md "What a device holds").

Standard library only.  A device (syncid.device()["holds_little"]) may hold a book without its narration, a video
without its film, a note or a document without its recordings.  The unit counts as held; each missing file is named
by its sha and size in `<unit folder>/.held-without.json` (syncunits.HELD_WITHOUT, read by syncunits.absent_of), so
the unit's hash is the full unit's and the absence is NEVER a change, a deletion, or a reason to send anything.

  heavy(uid, inner)          the predicate: a sound or a film of a book, a video, a note or a document
  light(uid)                 does this device take `uid` from its partners without its heavy files?
  listing(uid)               each heavy file: {"inner", "sha", "size", "here", "state", "where", "error"}
  fetch_file(uid, inner)     queue one heavy file; one fetch runs at a time, the rest wait in order
  fetching()                 the queue, for the pages and the app's notification
  drop_file(uid, inner)      free one (refused for a unit made here, or when no partner agreed on its version)
  forget(path)               a Parseh writer deleted a heavy file: its entry goes too, so the deletion travels
  stream(uid, inner, start, end, write)   play a heavy file from a partner, by range; nothing written here

The bytes come through the exchange's own `sync.blob` (by sha, offset, length): the device calls, so this works for
a device that only calls, and needs no new op.  A fetch uses `<sync home>/heavy/`, never `incoming/`, and never the
partner's sync lock: a 300 MB film must not stop syncing.

THE QUEUE OUTLIVES THE SERVER (a0.7.5, P4.3).  While anything is in it, the queue is ONE task of lib/tasks.py
(recipe "fetch-queue") whose record holds the files still to fetch; a start after a kill puts them back in order and
goes on from each `.part`'s offset, after the mobile-data rule (lib/metered.py) lets it.  `sweep_parts`, at a start,
throws away the parts and the whole files waiting in heavy/ that no queue owns.
"""
import hashlib
import json
import os
import secrets
import shutil
import threading
import time

import tasks
import workstate
import synclock
import synclog
import syncunits

SOUNDS = (".mp3", ".m4a", ".ogg", ".opus", ".wav", ".flac")     # lib/offline.py SOUNDS
FILMS = (".mp4", ".webm", ".mkv", ".mov")                       # lib/offline.py FILMS
HEAVY_KINDS = ("book", "video", "note", "doc")
LIGHT_KINDS = ("book", "video", "doc")      # the policy's kinds; a note follows its book's or video's
PART_DAYS = 7
STREAM_TIMEOUT = 8.0        # seconds one range of a streamed film may take before the partner is said away
INLINE = False              # tests: fetch_file runs the fetch in the caller's thread
FETCH_CUT = None            # a test's seam: fn(sha, offset) may raise, as a link cut mid-fetch does
ON_END = []                 # callbacks(job) when a fetch ends (done or failed): the app's notification

_LOCK = threading.RLock()
_Q = []                     # the queue, in order: dicts (see fetching())
_RUN = {"thread": None, "task": None}     # the queue's task (lib/tasks.py Task) while it runs
_WAITING = {}               # uid -> [jobs] whose file is whole in heavy/ and waits for an editor to close


def _x():
    import syncexchange
    return syncexchange


# ------------------------------------------------------------------ the predicate and the policy
def heavy(uid, inner):
    """True when `inner` is a heavy file of unit `uid`: a sound or a film of a book, a video, a note or a document.
    A deck's recordings are never heavy (decision 1); pictures and builds never are."""
    return syncunits.kind_of(uid) in HEAVY_KINDS and str(inner).lower().endswith(SOUNDS + FILMS)


def light(uid):
    """Does this device take `uid` from its partners WITHOUT its heavy files?  Never for a unit made here."""
    if syncunits.kind_of(uid) not in HEAVY_KINDS:
        return False
    if synclog.made_here(uid):
        return False
    pol = _x().holding()["light"]
    owner = _x().owner_of(uid)
    if owner in pol["units"]:
        return bool(pol["units"][owner])
    return bool(pol["kinds"].get(syncunits.kind_of(owner), False))


def made_here(uid):
    return synclog.made_here(uid)


# ------------------------------------------------------------------ the record
def _record_path(u):
    return os.path.join(u.where, syncunits.HELD_WITHOUT)


def write_record(u, files):
    """The unit's record becomes `files` {inner: {"sha", "size"}}; none -> no record at all."""
    p = _record_path(u)
    if not files:
        try:
            os.unlink(p)
        except FileNotFoundError:
            pass
        return
    os.makedirs(u.where, exist_ok=True)
    tmp = "%s.%s.tmp" % (p, secrets.token_hex(4))
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"format": 1, "files": {k: {"sha": v["sha"], "size": v.get("size")} for k, v in files.items()}},
                  fh, ensure_ascii=False, sort_keys=True, indent=1)
    os.replace(tmp, p)


def _present(u, inner):
    try:
        return os.path.isfile(syncunits.path_of(u, inner))
    except (KeyError, ValueError):
        return False


def missing(uid):
    """{inner: {"sha", "size"}} of the heavy files of `uid` absent here (its record, as it stands)."""
    try:
        u = syncunits.locate(uid)
    except KeyError:
        return {}
    return {k: v for k, v in syncunits.absent_of(u).items() if not _present(u, k)}


# ------------------------------------------------------------------ the partners that hold a version
def agreed_partners(uid, hsh=None):
    """The partners whose last sync agreed with this unit's version here (newest first) -> [(partner, at)]."""
    if hsh is None:
        row = synclog.get(uid)
        hsh = row["hash"] if row and not row["deleted"] else None
    if not hsh:
        return []
    return _x().agreed(uid, hsh)


def _partner_order(uid):
    ag = [p for p, _ in agreed_partners(uid)]
    rest = []
    try:
        import syncpeer
        rest = [p["id"] for p in syncpeer.partners() if not p.get("removed_you") and p["id"] not in ag]
    except Exception:                                  # noqa: BLE001 -- a test's transport, or none
        pass
    return ag + rest


def _sizes(u, files):
    out = {}
    for inner in files:
        try:
            out[inner] = os.path.getsize(syncunits.path_of(u, inner))
        except (OSError, KeyError, ValueError):
            continue
    return out


def listing(uid):
    """Each heavy file of `uid` -> [{"inner", "sha", "size", "here", "state", "where", "error"}], in the unit's
    order (a book's narrations in reading order, with the chapter and section lib/offline.py writes for each)."""
    row = synclog.get(uid)
    if row is None or row["deleted"]:
        return []
    try:
        u = syncunits.locate(uid)
    except KeyError:
        return []
    absent = syncunits.absent_of(u)
    wheres = _wheres(u) if syncunits.kind_of(uid) == "book" else {}
    jobs = {(j["unit"], j["inner"]): j for j in fetching()}
    out = []
    for inner, sha in sorted((row["files"] or {}).items()):
        if not heavy(uid, inner):
            continue
        here = _present(u, inner)
        size = None
        if here:
            try:
                size = os.path.getsize(syncunits.path_of(u, inner))
            except OSError:
                size = None
        elif inner in absent:
            size = absent[inner].get("size")
        j = jobs.get((uid, inner))
        out.append({"inner": inner, "sha": sha, "size": size, "here": here,
                    "state": (j["state"] if j else ("here" if here else "away")),
                    "have": j["have"] if j else 0, "error": j["error"] if j else None,
                    "where": wheres.get(inner, {"chapter": "", "section": "", "line": ""})})
    order = {k: i for i, k in enumerate(wheres)}
    out.sort(key=lambda r: (order.get(r["inner"], len(order)), r["inner"]))
    return out


def _wheres(u):
    """{inner: {"chapter", "section", "line"}} for a book's narrations, from lib/offline.py's places."""
    try:
        import offline
        meta = {}
        try:
            with open(os.path.join(u.where, "book.json"), encoding="utf-8") as fh:
                meta = json.load(fh)
        except (OSError, ValueError):
            meta = {}
        narrs = offline._narrations(u.where, meta)
        said = offline._wheres(u.where, meta, narrs)
    except Exception:                                  # noqa: BLE001 -- a place not said is not an error
        return {}
    out = {}
    for n in narrs:
        p = os.path.abspath(n.get("path") or "")
        if not p.startswith(os.path.abspath(u.where) + os.sep):
            continue
        inner = os.path.relpath(p, u.where).replace(os.sep, "/")
        line = said.get(n["id"], "") or ""
        parts = [x.strip() for x in line.split("·")]
        out[inner] = {"chapter": parts[0] if parts else "", "section": " · ".join(parts[1:]) if len(parts) > 1 else "",
                      "line": line, "id": n["id"], "from": n.get("from") or "", "to": n.get("to") or ""}
    return out


# ------------------------------------------------------------------ fetching, one at a time
def _home():
    d = os.path.join(synclog.home(), "heavy")
    os.makedirs(d, exist_ok=True)
    return d


def fetching():
    """The queue -> [{"unit", "inner", "sha", "have", "size", "partner", "state", "error", "at"}], in order.
    state: "waiting", "fetching", "editor" (whole, waiting for an editor to close), "done", "failed"."""
    with _LOCK:
        return [dict(j) for j in _Q]


def _job(uid, inner):
    for j in _Q:
        if j["unit"] == uid and j["inner"] == inner and j["state"] in ("waiting", "fetching", "editor", "failed"):
            return j
    return None


def fetch_file(uid, inner, partner=None, bg=False):
    """Queue one heavy file of `uid` -> the job (a dict as fetching() gives it).  Fetched alone, one at a time, the
    others waiting in order; a cut fetch continues from its part."""
    with _LOCK:
        rec = missing(uid)
        if inner not in rec:
            return {"unit": uid, "inner": inner, "state": "done", "error": None, "have": 0, "size": 0}
        j = _job(uid, inner)
        if j is None:
            j = {"unit": uid, "inner": inner, "sha": rec[inner]["sha"], "size": rec[inner].get("size"), "have": 0,
                 "partner": partner, "state": "waiting", "error": None, "at": time.time(), "bg": bool(bg)}
            _Q.append(j)
        elif j["state"] == "failed":
            j.update(state="waiting", error=None)
        t = _RUN["task"]
    if t is not None:
        # the person asked for it: a queue resumed after a restart and waiting for Wi-Fi goes now (lib/metered.py)
        import metered
        metered.force(t.id)
    _save()
    if INLINE:
        _drain()
        with _LOCK:
            return dict(j)
    _kick()
    with _LOCK:
        return dict(j)


def stop(uid, inner):
    """Take a waiting or failed fetch off the queue (one running ends at its next piece) -> True when found."""
    with _LOCK:
        j = _job(uid, inner)
        if j is None:
            return False
        j["state"], j["error"] = "failed", "stopped"
        j["stopped"] = True
    _save()
    return True


def _queued():
    """What the queue's record keeps: the files still to fetch, in order."""
    with _LOCK:
        return [{k: j.get(k) for k in ("unit", "inner", "sha", "size", "partner", "bg")}
                for j in _Q if j["state"] in ("waiting", "fetching")]


def _left(q):
    """Bytes still to fetch for these files: each one's size less its part."""
    n = 0
    for e in q:
        try:
            have = os.path.getsize(os.path.join(_home(), e["sha"] + ".part"))
        except OSError:
            have = 0
        n += max(0, int(e.get("size") or 0) - have)
    return n


def _save():
    t = _RUN["task"]
    if t is None:
        return
    q = _queued()
    total = sum(int(e.get("size") or 0) for e in q)
    t.update(queue=q, total=total, done=max(0, total - _left(q)) if q else 0,
             line="Fetching %d file%s" % (len(q), "" if len(q) == 1 else "s") if q else "Done")


def _kick():
    with _LOCK:
        th = _RUN["thread"]
        if th is not None and th.is_alive():
            return
        # one task holds the queue while anything is in it: on disk, so a restart puts it back (lib/tasks.py)
        _RUN["thread"] = threading.current_thread()           # taken: a second _kick waits for the task's thread
        q = [{k: j.get(k) for k in ("unit", "inner", "sha", "size", "partner", "bg")}
             for j in _Q if j["state"] in ("waiting", "fetching")]
    tasks.start("fetch", "Fetching from your computers", _queue_work, act=None, unit="bytes",
                label="Fetching from your computers", queue=q, home=synclog.home(),
                resume={"kind": "fetch-queue"})


def _queue_work(t, resumed=False):
    with _LOCK:
        _RUN["thread"] = threading.current_thread()
        _RUN["task"] = t
    # its Stop and Cancel reach the files at once (a0.8.3 item 6: set only on a resume before, so a queue just
    # started ran to its end)
    t.record["_on_cancel"] = _stop_all
    try:
        _save()
        _drain(t)
    finally:
        with _LOCK:
            _RUN["task"] = None
            if _RUN["thread"] is threading.current_thread():
                _RUN["thread"] = None
    if t.cancelled():
        # what stopped stays in the record, each from its part, for Start again (resume)
        with _LOCK:
            kept = [{k: j.get(k) for k in ("unit", "inner", "sha", "size", "partner", "bg")}
                    for j in _Q if j.get("stopped_all")]
        t.update(queue=kept)
        raise tasks.Cancelled("Cancelled")
    return {"line": "Done"}


def resume(t):
    """The queue after a restart (lib/tasks.py resumer "fetch-queue", registered by serve.py): its files back in
    order, each from its part; over a metered network it waits first, unless the setting or the person says go."""
    import metered
    with _LOCK:
        _RUN["thread"] = threading.current_thread()
        _RUN["task"] = t                    # a press while it waits for Wi-Fi forces it (fetch_file)
        known ={(j["unit"], j["inner"]) for j in _Q if j["state"] in ("waiting", "fetching", "editor")}
        for j in _Q:
            j.pop("stopped_all", None)      # a Stop's files come back below, from the record, once
        for e in t.record.get("queue") or []:
            if (e.get("unit"), e.get("inner")) in known or not e.get("sha"):
                continue
            try:
                have = os.path.getsize(os.path.join(_home(), e["sha"] + ".part"))
            except OSError:
                have = 0
            _Q.append({"unit": e["unit"], "inner": e["inner"], "sha": e["sha"], "size": e.get("size"),
                       "have": have, "partner": e.get("partner"), "state": "waiting", "error": None,
                       "at": time.time(), "bg": bool(e.get("bg")), "resumed": True})
    t.record["_on_cancel"] = _stop_all
    t.record["_quiet"] = False
    metered.hold(t, _left(_queued()))
    return _queue_work(t, resumed=True)


def _stop_all():
    """The queue's **Cancel**: every file in it stops (a running one at its next piece); the parts stay."""
    with _LOCK:
        for j in _Q:
            if j["state"] in ("waiting", "fetching", "editor"):
                j.update(state="failed", error="stopped", stopped=True, stopped_all=True)


def _drain(t=None):
    while True:
        with _LOCK:
            j = next((x for x in _Q if x["state"] == "waiting"), None)
            if j is None:
                done = [x for x in _Q if x["state"] == "done"]
                for x in done[:-20]:                    # the last few ends stay readable for the pages
                    _Q.remove(x)
                if t is None and _RUN["thread"] is threading.current_thread():
                    _RUN["thread"] = None
                return
            j["state"] = "fetching"
        if t is not None:
            # while a file moves, its own record (what="fetch") is the one /__work shows, not the queue's
            t.record["_quiet"] = True
        _fetch_one(j)
        if t is not None:
            t.record["_quiet"] = False
        _save()
        for cb in list(ON_END) if j["state"] in ("done", "failed") else ():
            try:
                cb(dict(j))
            except Exception as e:                      # noqa: BLE001
                print("!! heavy: a listener failed: %s" % e, flush=True)


def _say_partner(pid):
    try:
        return _x()._name(pid)
    except Exception:                                  # noqa: BLE001
        return (pid or "")[:8]


def _fetch_work(j, partner, phase):
    return workstate.working("fetch", partner, phase=phase, title=_x()._title(j["unit"], {}),
                             kind=syncunits.kind_of(j["unit"]), partner_name=_say_partner(partner),
                             file=j["inner"], done=1, total=1, bytes_done=j.get("have") or 0,
                             bytes_total=j.get("size") or 0)


def _fetch_one(j):
    uid, inner, sha = j["unit"], j["inner"], j["sha"]
    order = [j["partner"]] if j.get("partner") else _partner_order(uid)
    if not order:
        j.update(state="failed", error="no paired computer has this recording")
        return
    now = missing(uid)                      # the record as it stands: the unit may have changed since it was asked
    if inner not in now:
        try:
            here = _present(syncunits.locate(uid), inner)
        except KeyError:
            here = False
        j.update(state="done" if here else "failed",
                 error=None if here else "this recording is no longer part of it")
        return
    if now[inner]["sha"] != sha:
        sha = now[inner]["sha"]
        j.update(sha=sha, size=now[inner].get("size"), have=0)
    final = os.path.join(_home(), sha)
    errors = []
    for pid in order:
        if j.get("stopped"):
            return
        with _fetch_work(j, pid, "receiving") as work:
            try:
                _pull_blob(pid, sha, final, j, work)
            except _Gone:
                errors.append("%s no longer has this recording: sync, then fetch again" % _say_partner(pid))
                continue
            except Exception as e:                      # noqa: BLE001 -- the next partner, or said in words
                if getattr(e, "transport", False):
                    errors.append("on %s, who is away" % _say_partner(pid))
                else:
                    errors.append("%s: %s" % (_say_partner(pid), e))
                continue
            j["partner"] = pid
            work.update(phase="saving", bytes_done=j.get("size") or j.get("have") or 0)
            _place_or_wait(j, final)
            return
    j.update(state="failed", error=errors[0] if errors else "it could not be fetched")


class _Gone(Exception):
    pass


def _pull_blob(pid, sha, final, j, work):
    if os.path.isfile(final) and syncunits.sha256_file(final) == sha:
        j["have"] = j["size"] = os.path.getsize(final)
        work.update(bytes_done=j["have"], bytes_total=j["size"])
        return
    X = _x()
    part = final + ".part"
    offset = os.path.getsize(part) if os.path.isfile(part) else 0
    size = None
    work.update(bytes_done=offset, bytes_total=j.get("size") or 0, resumed=bool(offset))
    with open(part, "ab") as fh:
        while size is None or offset < size:
            if j.get("stopped"):
                raise RuntimeError("stopped")
            if FETCH_CUT is not None:
                FETCH_CUT(sha, offset)
            meta, data = X._call(pid, "sync.blob", {"sha": sha, "offset": offset, "length": X.CHUNK})
            if not meta.get("ok"):
                if meta.get("error") == "no such file":
                    raise _Gone(sha)
                raise RuntimeError(meta.get("error") or "refused")
            size = int(meta.get("size") or 0)
            data = data or b""
            if hashlib.sha256(data).hexdigest() != meta.get("chunk"):
                raise RuntimeError("a piece arrived damaged")
            if not data and offset < size:
                raise RuntimeError("the partner sent nothing")
            fh.write(data)
            fh.flush()
            offset += len(data)
            j["have"], j["size"] = offset, size
            work.update(bytes_done=offset, bytes_total=size)
        os.fsync(fh.fileno())
    if syncunits.sha256_file(part) != sha:
        os.unlink(part)
        raise RuntimeError("its content does not match its name")
    os.replace(part, final)


def _place_or_wait(j, final):
    """Place the fetched file inside the unit's sync write; an editor open -> it waits whole in heavy/."""
    uid, inner = j["unit"], j["inner"]
    try:
        u = syncunits.locate(uid)
    except KeyError:
        j.update(state="failed", error="this thing is no longer on this device")
        return
    try:
        with synclock.sync_write(uid):
            rec = syncunits.absent_of(u)
            e = rec.get(inner)
            if e is None:
                if _present(u, inner):
                    j.update(state="done")
                else:
                    j.update(state="failed", error="this recording is no longer part of it")
                return
            if e["sha"] != j["sha"]:
                # the unit changed meanwhile: the person asked for THIS recording, so its new version is fetched
                j.update(sha=e["sha"], size=e.get("size"), have=0, state="waiting", error=None)
                return
            row = synclog.get(uid)
            dst = syncunits.path_of(u, inner)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            tmp = "%s.%s.tmp" % (dst, secrets.token_hex(4))
            shutil.copyfile(final, tmp)
            os.replace(tmp, dst)
            rest = {k: v for k, v in rec.items() if k != inner}
            write_record(u, rest)
            snap = syncunits.snapshot(u, synclog.filehash)
            if row is not None and (snap or {}).get("hash") != row["hash"]:
                write_record(u, rec)                    # put back as it was
                os.unlink(dst)
                j.update(state="failed", error="it did not match this version: sync, then fetch again")
                return
        try:
            os.unlink(final)
        except OSError:
            pass
        j.update(state="done", have=j.get("size") or j.get("have"))
    except synclock.Busy:
        j.update(state="editor")
        with _LOCK:
            _WAITING.setdefault(uid, []).append((j, final))


def _on_close(uid):
    with _LOCK:
        waits = _WAITING.pop(uid, [])
    for j, final in waits:
        with _fetch_work(j, j["partner"], "saving"):
            _place_or_wait(j, final)
        if j["state"] == "waiting":
            _kick() if not INLINE else _drain()


synclock.on_close(_on_close)


def _owned():
    """The shas a live queue task (in memory or on disk) still means to fetch."""
    out = set()
    for t in tasks.find(kind="fetch"):
        if t.get("state") in tasks.LIVE:
            out.update(e.get("sha") for e in t.get("queue") or [])
    with _LOCK:
        out.update(j["sha"] for j in _Q if j["state"] in ("waiting", "fetching", "editor"))
    return out


def sweep_parts(now=None, start=False):
    """Parts not continued for PART_DAYS go; at a START (a0.7.5), every part and whole file in heavy/ that no
    queue owns goes too: nothing will ever continue it."""
    now = time.time() if now is None else now
    d = os.path.join(synclog.home(), "heavy")
    try:
        names = os.listdir(d)
    except OSError:
        return
    owned = _owned() if start else set()
    for n in names:
        p = os.path.join(d, n)
        sha = n[:-5] if n.endswith(".part") else n
        try:
            if start and sha not in owned and os.path.isfile(p):
                os.unlink(p)
            elif now - os.path.getmtime(p) > PART_DAYS * 86400:
                os.unlink(p)
        except OSError:
            continue


# ------------------------------------------------------------------ freeing one
class Refused(Exception):
    pass


def can_free(uid):
    """None when its heavy files may be freed here, else the words why not."""
    if synclog.made_here(uid):
        return "made on this device: its recordings stay"
    if not agreed_partners(uid):
        return "no paired computer is known to hold this version: sync first"
    return None


def drop_file(uid, inner):
    """Free one heavy file here: the record names it FIRST, then the file goes.  No change is recorded (the hash is
    the same) and nothing is kept for a day (the partner has it).  Refused (Refused) for a unit made here, or when
    no partner's agreed version holds it.  -> the bytes freed."""
    why = can_free(uid)
    if why:
        raise Refused(why)
    if not heavy(uid, inner):
        raise Refused("only a recording or a film can be freed")
    u = syncunits.locate(uid)
    row = synclog.get(uid)
    sha = ((row or {}).get("files") or {}).get(inner)
    if not sha:
        raise Refused("this recording is not part of it")
    try:
        with synclock.sync_write(uid):
            p = syncunits.path_of(u, inner)
            if not os.path.isfile(p):
                return 0
            if synclog.filehash(p) != sha:
                raise Refused("this recording was changed here and not yet synced: sync first")
            size = os.path.getsize(p)
            rec = syncunits.absent_of(u)
            rec[inner] = {"sha": sha, "size": size}
            write_record(u, rec)
            os.unlink(p)
            return size
    except synclock.Busy:
        raise Refused("it is open in an editor: close it first")


def forget(path):
    """A Parseh writer deleted (or is deleting) the heavy file at `path`: its record entry goes, so the unit's hash
    loses it and the deletion travels like any edit.  -> True when an entry was dropped."""
    path = os.path.abspath(os.fspath(path))
    done = False
    for u in syncunits.units_for(path):
        if u.kind not in HEAVY_KINDS:
            continue
        inner = os.path.relpath(path, u.where).replace(os.sep, "/")
        if inner.startswith(".."):
            continue
        rec = syncunits.absent_of(u)
        if inner in rec:
            rec.pop(inner)
            write_record(u, rec)
            done = True
    return done


def forget_films(folder):
    """A video's film is being replaced (youtube/lib/filmdoor.py): the record forgets every film it named."""
    folder = os.path.abspath(os.fspath(folder))
    for u in syncunits.units_for(folder):
        if u.kind == "video" and os.path.abspath(u.where) == folder:
            rec = syncunits.absent_of(u)
            keep = {k: v for k, v in rec.items() if not k.lower().endswith(FILMS)}
            if keep != rec:
                write_record(u, keep)


# ------------------------------------------------------------------ streaming (decision 7)
def stream_source(uid, inner):
    """What a streamed play needs -> {"sha", "size", "partners": [ids]} for a heavy file absent here, else None."""
    e = missing(uid).get(inner)
    if not e:
        return None
    return {"sha": e["sha"], "size": e.get("size"), "partners": _partner_order(uid)}


def stream(uid, inner, start, end, write, partners=None):
    """Pass the range [start, end] of a heavy file absent here on from a partner, piece by piece, to `write(bytes)`.
    Nothing is written to the device.  Raises the exchange's Failed (transport) when the partner cannot be reached."""
    X = _x()
    src = stream_source(uid, inner)
    if src is None:
        raise KeyError(inner)
    order = partners or src["partners"]
    last = None
    for pid in order:
        off = start
        try:
            while off <= end:
                n = min(X.CHUNK, end - off + 1)
                import syncpeer
                try:
                    meta, data = syncpeer.call(pid, "sync.blob", {"sha": src["sha"], "offset": off, "length": n},
                                               timeout=STREAM_TIMEOUT)
                except (syncpeer.Unreachable, syncpeer.Refused) as e:
                    raise X.Failed("%s cannot be reached" % _say_partner(pid), transport=True) from e
                if not isinstance(meta, dict) or not meta.get("ok"):
                    raise X.Failed("%s: %s" % (_say_partner(pid), (meta or {}).get("error") or "refused"))
                data = data or b""
                if not data:
                    break
                write(data)
                off += len(data)
            return off - start
        except X.Failed as e:
            last = e
            if off > start:                             # bytes already sent: the answer cannot change partner now
                raise
            continue
    raise last or X.Failed("no paired computer has it", transport=True)


def reach(uid):
    """Can a partner that holds `uid` be reached now?  A cheap ask (one sync.blob for a name no file has), with a
    short deadline -> {"reachable", "partner"}."""
    import syncpeer
    for pid in _partner_order(uid)[:2]:
        try:
            syncpeer.call(pid, "sync.blob", {"sha": "0" * 64, "offset": 0, "length": 1}, timeout=4.0)
        except syncpeer.Refused:
            pass                                        # "no such file": it answered, so it is there
        except Exception:                               # noqa: BLE001 -- silence, or no address
            continue
        return {"reachable": True, "partner": pid, "name": _say_partner(pid)}
    order = _partner_order(uid)
    return {"reachable": False, "partner": order[0] if order else None,
            "name": _say_partner(order[0]) if order else ""}
