# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT THE LAST LAUNCH KNEW (a0.8.0, the owner's "the app should be useful from the start", docs/app.md "The launch").

On a device the start is busy -- sync's walk and its first exchange, the studio loaded, the tidying -- and the answers
the pages ask for at load (the hub's counts, Settings' lines, the computers on Devices, the Words door's languages and a
pair's pack) came a second or more after the page, on a slow device several: empty tags, "Loading…", a list with no
second lines.  So the server keeps the last answer it gave to each of those, here, and writes it INTO the page it
serves next (`tag()`, one `<script type="application/json" id="parseh-last-known">`): the page draws it at once,
marked as last known (`data-last-known`, drawn a little faded and not tappable where a tap would act on it), asks as
before, and draws the fresh answer in the same place when it comes.  Nothing stops being done; it is only no longer
waited for.

  * In the app mode only (the computer's pages are unchanged): `remember()` and `tag()` do nothing with it off.
  * On the device, never in the WebView's storage: a launch on another port (the app keeps its port when it can)
    would find the WebView's storage empty, and the server knows the answers anyway.
  * Kept in one small file beside the personal settings (`config/lastknown.json`, following prefs.STORE, as the
    tests' trees point it), written only when an answer changed, and never synced nor backed up (lib/syncunits.py
    lists the files it syncs).  An answer written by another version of Parseh is not used.
  * What is never taken from here: whether a computer can be reached and whether a sync is running now (the pages
    leave those out of a last-known drawing and wait for the fresh answer: an offline verdict is reached anew, never
    inherited), and anything a tap would act on (the drawing is inert until the fresh one replaces it).
"""

import json
import os
import threading
import time

STORE = None                  # None: lastknown.json beside prefs.STORE (config/), wherever that points
MAX_KEYS = 40                 # a pair's state is one key per pair studied: the oldest go first
_LOCK = threading.Lock()
_MEM = {"path": None, "doc": None}


def _on():
    try:
        import appmode
        return appmode.on()
    except ImportError:
        return False


def _version():
    try:
        import version
        return version.VERSION
    except Exception:                       # noqa: BLE001
        return ""


def path():
    if STORE:
        return STORE
    import prefs
    return os.path.join(os.path.dirname(prefs.STORE), "lastknown.json")


def _doc():
    """The answers as the file holds them (read once per path, then kept in memory) -> dict; caller holds _LOCK."""
    p = path()
    if _MEM["path"] != p:
        doc = {}
        try:
            with open(p, encoding="utf-8") as fh:
                got = json.load(fh)
            if isinstance(got, dict) and got.get("version") == _version() and isinstance(got.get("answers"), dict):
                doc = got["answers"]
        except (OSError, ValueError):
            pass
        _MEM.update(path=p, doc=doc)
    return _MEM["doc"]


def remember(key, answer):
    """The answer just given for `key`, kept for the next launch's page (app mode only).  Written to disk only when
    it differs from what is kept; a failure to write is said and forgotten (the page then simply waits, as before)."""
    if not _on():
        return False
    try:
        text = json.dumps(answer, sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError):
        return False
    with _LOCK:
        doc = _doc()
        old = doc.get(key)
        if old is not None and old.get("text") == text:
            return False
        doc[key] = {"at": time.time(), "text": text}
        if len(doc) > MAX_KEYS:
            for k, _v in sorted(doc.items(), key=lambda kv: kv[1].get("at") or 0)[:len(doc) - MAX_KEYS]:
                doc.pop(k, None)
        out = {"version": _version(), "answers": dict(doc)}
        p = path()
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = "%s.%d.%d.tmp" % (p, os.getpid(), threading.get_ident())
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False)
        os.replace(tmp, p)
    except OSError as e:
        print("!! could not keep what the pages last knew: %s" % e, flush=True)
        return False
    return True


def recall(key):
    """{"at", "answer"} last remembered for `key`, or None."""
    with _LOCK:
        got = _doc().get(key)
    if not got:
        return None
    try:
        return {"at": got["at"], "answer": json.loads(got["text"])}
    except (KeyError, ValueError):
        return None


def tag(*keys):
    """The page's last-known answers for `keys`, as one JSON script element ("" with the app mode off or nothing kept):
    {key: {"at", "answer"}}.  Safe inside HTML: "<" is escaped."""
    if not _on():
        return ""
    out = {}
    for k in keys:
        got = recall(k)
        if got is not None:
            out[k] = got
    if not out:
        return ""
    return ('<script type="application/json" id="parseh-last-known">%s</script>'
            % json.dumps(out, ensure_ascii=False).replace("<", "\\u003c"))


def reset():
    """Forget what is in memory (the tests move STORE about)."""
    with _LOCK:
        _MEM.update(path=None, doc=None)
