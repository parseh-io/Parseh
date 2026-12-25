# SPDX-License-Identifier: GPL-3.0-or-later
"""A copy of an own-language dictionary from a paired computer (a0.8.7, docs/dictionary.md "A copy from a paired
computer"; the owner, 2026-12-25: "Yes, allow the copy").

Asked by a button, never synced: a dictionary is not a sync unit (docs/sync.md).  The file travels over the pairing
(lib/syncpeer.py call, lib/syncroutes.py register), in pieces the shape of the jobs' jobs.blob, each piece checked
by its sha256, into <sync home>/owncopy/<key>.<sha256>.part -- outside dict/ -- and only once the whole is the file
the giving computer stated, and its own meta is this language's, this source's, by rules this Parseh reads, is it
moved into dict/.  A cut keeps the .part: the next press continues from it.

Giving side, three ops (register() at start, beside syncjobs.register()):
    owndict.have   {}                                    -> {"ok", "files": [{"key", "file", "size", "mtime", "meta"}]}
    owndict.digest {"key"}                               -> {"ok", "key", "size", "sha256"}
    owndict.blob   {"id": key, "inner", "offset", "length"} -> {"ok", "size", "chunk"}, the bytes

Taking side, for the page (lib/dictdoor.py routes /dictionary/api/copies, copy, stop, copying):
    copies(code) -> {key: {"from": [...], "source_newer"}}
    start(key, computer) / stop(key) / states()
"""
import hashlib
import os
import shutil
import sqlite3
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

PIECE = int(os.environ.get("OWNCOPY_PIECE") or (1 << 20))     # bytes asked a call (the jobs' CHUNK)
PIECE_MAX = 8 << 20                                            # the most one owndict.blob answers with
WAIT = float(os.environ.get("OWNCOPY_WAIT") or 30)             # seconds a call may take before it is a cut
ASK_WAIT = 5.0                                                 # the page's listing: what each computer holds
SLOW = float(os.environ.get("OWNCOPY_SLOW") or 0)              # tests: each piece given this late
_DIGESTS = {}                                                  # path -> ((mtime_ns, size), sha256)
_LOCK = threading.Lock()
_STATES = {}                                                   # key -> the copy's state, for the page
_STOP = {}                                                     # key -> threading.Event


class Refused(Exception):
    """A copy that will not be made, in words."""


# ---------------------------------------------------------------- what a file is
def _meta(path):
    try:
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        try:
            return dict(c.execute("SELECT key, value FROM meta"))
        finally:
            c.close()
    except sqlite3.Error:
        return None


def _own_keys():
    """Every own-language source this install declares (key "fa.wiktionary", its file path)."""
    import languages
    import owndict
    out = []
    for code in languages.LANGS:
        for x in owndict.fetched(code):
            key = "%s.%s" % (code, x["key"])
            out.append((key, owndict.path_for(key)))
    return out


NOT_FOUND = "not found"


def _path_of(key):
    """The file of an own-language dictionary the registry declares, by its key ("fa.wiktionary") -> its path, or
    None. The path is the registry's (owndict.path_for of a key found in the list): nothing from a request is ever
    joined into a path."""
    return dict(_own_keys()).get(str(key or ""))


def _giving():
    """This install gives files only where it accepts jobs from paired devices (lib/syncjobs.py switches()
    "accept", Settings -> Devices): the same switch, no new one."""
    import syncjobs
    return syncjobs.switches().get("accept") is True


NOT_GIVING = ("it gives no files to paired devices: its \"accept jobs from paired devices\" is off "
              "(Settings -> Devices)")


def _stamp(path):
    st = os.stat(path)
    return (st.st_mtime_ns, st.st_size)


def digest(path):
    """sha256 of the file as it is now, kept while its size and time do not change."""
    st = os.stat(path)
    stamp = (st.st_mtime_ns, st.st_size)
    with _LOCK:
        got = _DIGESTS.get(path)
    if got and got[0] == stamp:
        return got[1]
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    with _LOCK:
        _DIGESTS[path] = (stamp, h.hexdigest())
    return h.hexdigest()


# ---------------------------------------------------------------- the giving side
def op_have(partner, payload, body):
    if not _giving():
        return {"ok": False, "error": NOT_GIVING, "files": []}, None
    files = []
    for key, path in _own_keys():
        if not os.path.isfile(path):
            continue
        meta = _meta(path)
        if meta is None:
            continue
        st = os.stat(path)
        files.append({"key": key, "file": os.path.basename(path), "size": st.st_size, "mtime": st.st_mtime,
                      "meta": meta})
    return {"ok": True, "files": files}, None


def op_digest(partner, payload, body):
    if not _giving():
        return {"ok": False, "error": NOT_GIVING}, None
    path = _path_of(payload.get("key"))
    if not path or not os.path.isfile(path):
        return {"ok": False, "error": NOT_FOUND}, None
    return {"ok": True, "key": payload.get("key"), "size": os.path.getsize(path), "sha256": digest(path)}, None


def op_blob(partner, payload, body):
    """A piece of the file whose digest the taker was given: the giver checks that the file is still that one
    (its size and time as when the digest was stated), so a file rebuilt or updated meanwhile ends the copy and
    never gives a piece of another file."""
    if not _giving():
        return {"ok": False, "error": NOT_GIVING}, None
    path = _path_of(payload.get("id"))
    if not path or payload.get("inner") != os.path.basename(path) or not os.path.isfile(path):
        return {"ok": False, "error": NOT_FOUND}, None
    want = str(payload.get("sha") or "")
    with _LOCK:
        known = _DIGESTS.get(path)
    if want and known is None:                                # this giver restarted since it stated the digest
        digest(path)
        with _LOCK:
            known = _DIGESTS.get(path)
    if want and (known is None or known[1] != want or known[0] != _stamp(path)):
        return {"ok": False, "error": "changed", "said": "the file changed there while it was being copied"}, None
    off = max(0, int(payload.get("offset") or 0))
    n = max(1, min(int(payload.get("length") or PIECE), PIECE_MAX))
    if SLOW:
        time.sleep(SLOW)
    with open(path, "rb") as fh:
        fh.seek(off)
        data = fh.read(n)
    if want and _stamp(path) != known[0]:                     # changed while this piece was read
        return {"ok": False, "error": "changed", "said": "the file changed there while it was being copied"}, None
    return {"ok": True, "size": os.path.getsize(path), "chunk": hashlib.sha256(data).hexdigest()}, data


OPS = {"owndict.have": op_have, "owndict.digest": op_digest, "owndict.blob": op_blob}


def register():
    import syncroutes
    for op, h in OPS.items():
        syncroutes.register(op, h)


# ---------------------------------------------------------------- the taking side
def _computers():
    """The paired computers that could give a file: as the jobs see them (none that removed this one, none that
    only calls)."""
    import syncjobs
    return syncjobs._partners()


def _call(pid, op, payload, timeout):
    import syncpeer
    return syncpeer.call(pid, op, payload, timeout=timeout)


def _name(p):
    return p.get("name") or p["id"][:8]


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def why_not(code, x, meta, name):
    """Why a file a computer holds cannot be taken here, in words ("" where it can)."""
    import owndict
    if meta.get("language") and meta.get("language") != code:
        return "%s's file is not in this language" % name
    if meta.get("format") and x.get("format") and meta.get("format") != x.get("format"):
        return "%s's file is not the dictionary this Parseh reads (%s)" % (name, x.get("name") or x["key"])
    licence = (x.get("credit") or {}).get("licence", "")
    if licence and meta.get("licence") and meta.get("licence") != licence:
        return "%s's file names another licence (%s) than its source's (%s)" % (name, meta["licence"], licence)
    if _int(meta.get("rules")) < owndict.OWN_RULES:
        return ("%s's copy was built by older rules (%s; this Parseh reads %d): update it there, or get it from its "
                "source" % (name, meta.get("rules") or "?", owndict.OWN_RULES))
    return ""


def _newer(theirs, mine):
    """Their file newer than mine: a later revision, or the same one built by newer rules."""
    a, b = str(theirs.get("revision") or ""), str(mine.get("revision") or "")
    if a != b:
        return a > b
    return _int(theirs.get("rules")) > _int(mine.get("rules"))


def copies(code):
    """{key: {"from": [{"id", "name", "size", "revision", "built", "rules", "newer", "refused"}], "source_newer"}}
    for the own-language sources of `code`: what each reachable paired computer holds, asked now (ASK_WAIT)."""
    import concurrent.futures
    import owndict
    xs = {"%s.%s" % (code, x["key"]): x for x in owndict.fetched(code)}
    parts = _computers()

    def ask(p):
        try:
            got, _ = _call(p["id"], "owndict.have", {}, ASK_WAIT)
            return p, {f["key"]: f for f in got.get("files") or []}
        except Exception:                                      # noqa: BLE001 -- silent or refusing: nothing listed
            return p, {}
    if parts:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(parts))) as ex:
            held = list(ex.map(ask, parts))
    else:
        held = []
    out = {}
    for key, x in xs.items():
        path = owndict.path_for(key)
        mine = _meta(path) if os.path.isfile(path) else None
        rows = []
        for p, files in held:
            f = files.get(key)
            if not f:
                continue
            meta = f.get("meta") or {}
            rows.append({"id": p["id"], "name": _name(p), "size": f.get("size") or 0,
                         "revision": meta.get("revision", ""), "built": meta.get("built", ""),
                         "rules": _int(meta.get("rules")), "licence": meta.get("licence", ""),
                         "newer": bool(mine) and _newer(meta, mine), "refused": why_not(code, x, meta, _name(p))})
        source_newer = bool(mine) and (_int(mine.get("rules")) < owndict.OWN_RULES
                                       or (bool(x.get("revision")) and str(x.get("revision")) > str(mine.get("revision") or "")))
        out[key] = {"from": rows, "source_newer": source_newer, "have": bool(mine)}
    return out


def _home():
    import synclog
    d = os.path.join(synclog.home(), "owncopy")
    os.makedirs(d, exist_ok=True)
    return d


def _say(key, **kw):
    with _LOCK:
        st = _STATES.setdefault(key, {})
        st.update(kw, at=time.time())


def states():
    with _LOCK:
        return {k: dict(v) for k, v in _STATES.items()}


def _mb(n):
    return "%.1f MB" % (n / 1e6) if n >= 1e5 else "%d KB" % max(1, round(n / 1e3))


def start(key, computer):
    """The copy of `key` from paired computer `computer`, on a thread (a cut one continues) -> its state."""
    import owndict
    code, x = owndict.declared(key)
    if not x or x.get("format") == "bilingual":
        raise Refused("%s is not a dictionary in its own language" % key)
    p = next((p for p in _computers() if p["id"] == computer), None)
    if p is None:
        raise Refused("That computer is not paired with this one")
    with _LOCK:
        busy = (_STATES.get(key) or {}).get("state") in ("asking", "copying", "checking")
    if busy:
        return states()[key]
    ev = _STOP[key] = threading.Event()
    _say(key, state="asking", computer=p["id"], name=_name(p), done=0, size=0, said="Asking %s…" % _name(p),
         resumed_from=0)
    threading.Thread(target=_run, args=(key, code, x, p, ev), name="owncopy-" + key, daemon=True).start()
    return states()[key]


def stop(key):
    ev = _STOP.get(key)
    if ev:
        ev.set()


def _drop_parts(key, keep=None):
    d = _home()
    for n in os.listdir(d):
        if n.startswith(key + ".") and n.endswith(".part") and n != keep:
            os.unlink(os.path.join(d, n))


def _run(key, code, x, p, ev):
    import syncpeer
    name = _name(p)
    try:
        _copy(key, code, x, p, ev)
    except Refused as e:
        _say(key, state="refused", said=str(e))
    except syncpeer.Unreachable:
        st = states().get(key) or {}
        _say(key, state="stopped", said="%s stopped answering after %s of %s: continuing later picks up from "
             "there" % (name, _mb(st.get("done") or 0), _mb(st.get("size") or 0)))
    except syncpeer.Refused as e:
        _say(key, state="refused", said="%s said no: %s" % (name, e))
    except Exception as e:                                     # noqa: BLE001 -- said, never a traceback on a page
        _say(key, state="refused", said="The copy failed: %s" % e)


def _copy(key, code, x, p, ev):
    import owndict
    name = _name(p)
    have, _ = _call(p["id"], "owndict.have", {}, WAIT)
    if not have.get("ok"):
        raise Refused("%s: %s" % (name, have.get("error") or "it gives no files"))
    f = next((f for f in have.get("files") or [] if f["key"] == key), None)
    if f is None:
        raise Refused("%s no longer has %s" % (name, x.get("name") or key))
    why = why_not(code, x, f.get("meta") or {}, name)
    if why:
        raise Refused(why)
    dig, _ = _call(p["id"], "owndict.digest", {"key": key}, max(WAIT, 120))
    if not dig.get("ok"):
        raise Refused(dig.get("error") or "%s did not say what its file is" % name)
    size, want = int(dig["size"]), dig["sha256"]
    final = owndict.path_for(key)
    if os.path.isfile(final) and digest(final) == want:
        _say(key, state="done", done=size, size=size, said="Already here: the same file as on %s" % name)
        return
    import lookuppage
    free = lookuppage.disk_free(_home())
    part_name = "%s.%s.part" % (key, want)
    part = os.path.join(_home(), part_name)
    _drop_parts(key, keep=part_name)                           # a file rebuilt there since: start over
    off = os.path.getsize(part) if os.path.isfile(part) else 0
    if off > size:
        os.unlink(part)
        off = 0
    # the room, before the first piece: the rest of the .part, and the file itself where dict/ is on another disk
    # (there the file is copied beside before the move; on the same disk the .part becomes the file)
    need = size - off
    os.makedirs(os.path.dirname(final), exist_ok=True)
    try:
        if os.stat(_home()).st_dev != os.stat(os.path.dirname(final) or ".").st_dev:
            need += size
    except OSError:
        need += size
    if free is not None and free < need:
        raise Refused("%s are needed to copy %s here and this device has %s free: make room first"
                      % (_mb(need), x.get("name") or key, _mb(free)))
    _say(key, state="copying", size=size, done=off, resumed_from=off,
         said=("Continuing from %s, from %s…" % (_mb(off), name)) if off else "From %s…" % name)
    with open(part, "ab" if off else "wb") as out:
        while off < size:
            if ev.is_set():
                _say(key, state="stopped", said="Stopped at %s of %s: continuing later picks up from there"
                     % (_mb(off), _mb(size)))
                return
            got, data = _call(p["id"], "owndict.blob", {"id": key, "inner": f["file"], "offset": off,
                                                         "length": PIECE, "sha": want}, WAIT)
            if got.get("error") == "changed":
                out.close()
                os.unlink(part)
                raise Refused("The dictionary changed on %s while it was being copied (rebuilt or updated there): "
                              "nothing was kept; Get it from %s again starts over" % (name, name))
            if not got.get("ok"):
                raise Refused("%s said no: %s" % (name, got.get("error") or "the file was refused"))
            data = data or b""
            if not data:
                break
            if hashlib.sha256(data).hexdigest() != got.get("chunk"):
                raise Refused("a piece from %s arrived damaged" % name)
            out.write(data)
            out.flush()
            off += len(data)
            _say(key, done=off, said="%s of %s, from %s" % (_mb(off), _mb(size), name))
        os.fsync(out.fileno())
    _say(key, state="checking", said="Checking the file from %s…" % name)
    if digest(part) != want:
        os.unlink(part)
        raise Refused("The file from %s arrived damaged: nothing was kept; Get it again starts over" % name)
    meta = _meta(part)
    if meta is None:
        os.unlink(part)
        raise Refused("The file from %s is not a dictionary Parseh can read" % name)
    why = why_not(code, x, meta, name)
    if not why:
        c = sqlite3.connect("file:%s?mode=ro" % part, uri=True)
        try:
            ok = c.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        finally:
            c.close()
        why = "" if ok else "The file from %s is damaged inside" % name
    if why:
        os.unlink(part)
        raise Refused(why)
    os.makedirs(os.path.dirname(final), exist_ok=True)
    try:
        os.replace(part, final)
    except OSError:                                            # dict/ on another disk: a copy beside, then the move
        side = os.path.join(os.path.dirname(final), ".%s.incoming" % os.path.basename(final))
        shutil.copyfile(part, side)
        os.replace(side, final)
        os.unlink(part)
    with _LOCK:
        _DIGESTS.pop(final, None)                           # (owndict reopens a file whose size or time changed)
    _say(key, state="done", done=size, said="Here, from %s" % name)
