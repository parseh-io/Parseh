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
config stores that sync, and this is not one of them, so lib/synclog.py never sees it (tests/smart/fn/app-drafts.py holds
that).  Nor is it in a bundle or a shelf backup (those walk the shelves).

    drafts.get(key)            -> {"value": ..., "at": seconds} or None
    drafts.put(key, value)     -> the time it was kept
    drafts.drop(key)           -> True when there was one
    drafts.keys()              -> [{"key", "at", "size"}], newest first
    drafts.waiting()           -> [{"key", "at", "href", "title", "what"}], newest first: the pages waiting for a
                                  chatbot's answer (a value's "waiting"; docs/chatbot-round-trip.md, lib/answers.py)

A key is the page's own name for a field (`studio:notes/a.md`, `kit:sample`): 1-200 printable characters.  A value
is anything JSON holds, at most MAX_VALUE bytes once written; at most MAX_DRAFTS are kept (the oldest goes) and a
draft untouched for MAX_AGE is dropped the next time the file is written.  Served by serve.py at /__drafts/<key>
(GET, PUT, DELETE) in the app mode only.  Standard library only: a phone runs this.

A BIG VALUE IN A FILE OF ITS OWN (a0.7.3, docs/chatbot-round-trip.md section 5): a whole video's answer is a megabyte
or more, and drafts.json is read and rewritten at every save of every page.  A value over SIDE_FROM bytes is kept in
`config/drafts/<hash of the key>.json` and drafts.json holds only its place.
"""
import hashlib
import json
import os
import re
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = os.path.join(ROOT, "config", "drafts.json")
STORE_FORMAT = 1
MAX_VALUE = 16 * 1024 * 1024
SIDE_FROM = 256 * 1024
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


def _side_dir():
    """Beside the store and named after it (config/drafts/), so whatever points STORE at a test's tree points this
    there too."""
    return os.path.splitext(STORE)[0]


def _side_path(key):
    return os.path.join(_side_dir(), hashlib.sha1(key.encode("utf-8")).hexdigest() + ".json")


def _value(key, d):
    """An item's value, read from its own file when it is kept there (None when that file is gone)."""
    if not d.get("side"):
        return d.get("value")
    try:
        with open(_side_path(key), encoding="utf-8") as fh:
            return json.load(fh).get("value")
    except (OSError, ValueError, AttributeError):
        return None


def _drop_side(key):
    try:
        os.unlink(_side_path(key))
    except OSError:
        pass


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
    gone = [k for k, v in items.items() if not (isinstance(v, dict) and now - float(v.get("at") or 0) < MAX_AGE)]
    items = {k: v for k, v in items.items() if k not in gone}
    if len(items) > MAX_DRAFTS:
        # the newest by time, and among equal times the one written last (a dict keeps its order)
        order = sorted(enumerate(items), key=lambda p: (items[p[1]].get("at") or 0, p[0]), reverse=True)
        keep = {k for _i, k in order[:MAX_DRAFTS]}
        gone += [k for k in items if k not in keep]
        items = {k: v for k, v in items.items() if k in keep}
    for k in gone:
        _drop_side(k)
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    tmp = STORE + ".part"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"format": STORE_FORMAT, "drafts": items}, fh, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, STORE)


def get(key):
    key = check_key(key)
    with _LOCK:
        d = _read().get(key)
        return {"value": _value(key, d), "at": d.get("at")} if isinstance(d, dict) else None


def _waiting_of(value):
    """What a value says of a page waiting for a chatbot's answer, as the index keeps it -> dict or None."""
    w = value.get("waiting") if isinstance(value, dict) else None
    if not (isinstance(w, dict) and isinstance(w.get("href"), str) and w["href"].startswith("/")
            and not w["href"].startswith("//")):
        return None
    return {"href": w["href"][:500], "title": str(w.get("title") or "")[:200], "what": str(w.get("what") or "")[:80]}


def put(key, value):
    key = check_key(key)
    size = len(json.dumps(value, ensure_ascii=False).encode("utf-8"))
    if size > MAX_VALUE:
        raise ValueError("a draft is at most %d MB" % (MAX_VALUE // (1024 * 1024)))
    at = round(time.time(), 3)
    item = {"at": at, "size": size}
    w = _waiting_of(value)
    if w:
        # in the index too: the answers' door finds the waiting pages without opening every big value
        item["waiting"] = w
    with _LOCK:
        items = _read()
        if size > SIDE_FROM:
            os.makedirs(_side_dir(), exist_ok=True)
            tmp = _side_path(key) + ".part"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"key": key, "value": value}, fh, ensure_ascii=False, separators=(",", ":"))
            os.replace(tmp, _side_path(key))
            item["side"] = True
        else:
            item["value"] = value
            if (items.get(key) or {}).get("side"):
                _drop_side(key)
        items[key] = item
        _write(items)
    return at


def drop(key):
    key = check_key(key)
    with _LOCK:
        items = _read()
        if key not in items:
            return False
        del items[key]
        _drop_side(key)
        _write(items)
    return True


def keys():
    with _LOCK:
        items = _read()
    out = [{"key": k, "at": v.get("at"), "size": v.get("size")} for k, v in items.items() if isinstance(v, dict)]
    return sorted(out, key=lambda d: d["at"] or 0, reverse=True)


def waiting():
    """The pages waiting for a chatbot's answer, newest first: every draft whose value says
    "waiting": {"href", "title", "what"} (docs/chatbot-round-trip.md section 3)."""
    with _LOCK:
        items = _read()
    out = [dict(v["waiting"], key=k, at=v.get("at")) for k, v in items.items()
           if isinstance(v, dict) and isinstance(v.get("waiting"), dict)]
    return sorted(out, key=lambda d: d["at"] or 0, reverse=True)
