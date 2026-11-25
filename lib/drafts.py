# SPDX-License-Identifier: GPL-3.0-or-later
"""DRAFTS KEPT ON THE SERVER (a0.7.1, the device kit; docs/app-ui.md section 3.5 and "6. The kit, as built").

On a device the person leaves Parseh to paste a prompt into a chatbot app and comes back, and Android may have
stopped Parseh meanwhile.  So whatever is being typed in the app mode is kept HERE as it is typed (lib/devkit.js's
Devkit.draft saves it a moment after the last key and at once when the page is hidden), and the page brings it back
on a reload, a resume, or after the server was killed and started again.

WHERE: `config/drafts.json`, one file, beside the other things this Parseh keeps for itself.  Not `.tmp/`: that is
swept of anything older than a day at every start (lib/scratch.py), and a draft left for a weekend must still be
there on Monday.

DRAFTS NEVER SYNC.  They are this device's half-typed work, not a unit: lib/syncunits.py's config_files() names the
config stores that sync, and this is not one of them, so lib/synclog.py never sees it (tests/test_drafts.py holds
that).  Nor is it in a bundle or a shelf backup (those walk the shelves).

    drafts.get(key)            -> {"value": ..., "at": seconds} or None
    drafts.put(key, value)     -> the time it was kept
    drafts.drop(key)           -> True when there was one
    drafts.keys()              -> [{"key", "at", "size"}], newest first

A key is the page's own name for a field (`studio:notes/a.md`, `kit:sample`): 1-200 printable characters.  A value
is anything JSON holds, at most MAX_VALUE bytes once written; at most MAX_DRAFTS are kept (the oldest goes) and a
draft untouched for MAX_AGE is dropped the next time the file is written.  Served by serve.py at /__drafts/<key>
(GET, PUT, DELETE) in the app mode only.  Standard library only: a phone runs this.
"""
import json
import os
import re
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = os.path.join(ROOT, "config", "drafts.json")
STORE_FORMAT = 1
MAX_VALUE = 2 * 1024 * 1024
MAX_DRAFTS = 200
MAX_AGE = 60 * 24 * 3600
_KEY = re.compile(r"[^\x00-\x1f\x7f]{1,200}")
_LOCK = threading.Lock()


def check_key(key):
    """The key as it is kept -> str; ValueError for one that cannot be."""
    key = str(key or "")
    if not _KEY.fullmatch(key) or key.strip() != key:
        raise ValueError("a draft's key is 1 to 200 printable characters, without spaces at its ends")
    return key


def _read():
    try:
        with open(STORE, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    items = data.get("drafts") if isinstance(data, dict) else None
    return items if isinstance(items, dict) else {}


def _write(items):
    now = time.time()
    items = {k: v for k, v in items.items() if isinstance(v, dict) and now - float(v.get("at") or 0) < MAX_AGE}
    if len(items) > MAX_DRAFTS:
        # the newest by time, and among equal times the one written last (a dict keeps its order)
        order = sorted(enumerate(items), key=lambda p: (items[p[1]].get("at") or 0, p[0]), reverse=True)
        keep = {k for _i, k in order[:MAX_DRAFTS]}
        items = {k: v for k, v in items.items() if k in keep}
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    tmp = STORE + ".part"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"format": STORE_FORMAT, "drafts": items}, fh, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, STORE)


def get(key):
    key = check_key(key)
    with _LOCK:
        d = _read().get(key)
    return {"value": d.get("value"), "at": d.get("at")} if isinstance(d, dict) else None


def put(key, value):
    key = check_key(key)
    size = len(json.dumps(value, ensure_ascii=False).encode("utf-8"))
    if size > MAX_VALUE:
        raise ValueError("a draft is at most %d MB" % (MAX_VALUE // (1024 * 1024)))
    at = round(time.time(), 3)
    with _LOCK:
        items = _read()
        items[key] = {"value": value, "at": at, "size": size}
        _write(items)
    return at


def drop(key):
    key = check_key(key)
    with _LOCK:
        items = _read()
        if key not in items:
            return False
        del items[key]
        _write(items)
    return True


def keys():
    with _LOCK:
        items = _read()
    out = [{"key": k, "at": v.get("at"), "size": v.get("size")} for k, v in items.items() if isinstance(v, dict)]
    return sorted(out, key=lambda d: d["at"] or 0, reverse=True)
