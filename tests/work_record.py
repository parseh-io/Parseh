#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""EVERY ANSWER OF /__work, WRITTEN DOWN (a0.7.5, P1): a recorder for the suites that hold a sync to "one record
from its start to its end" (tests/app_sync_progress.mjs, tests/app_sync_record.mjs, tests/test_sync_one_record.py).

    python3 tests/work_record.py <base> <out.jsonl> [--key <launch key>] [--devices] [--stop <file>]

<base> is http://127.0.0.1:<port> or https://… (a computer of the harnesses: its certificate is not checked).
The device's keyed GET /__work (--key: the launch key, as the shell sends it) or, with --devices, a computer's
POST /settings/api/devices/state {"progress": true} -- the same snapshot, the one its Devices page reads.  Two
loops at once, as the shell has them: a SNAPSHOT every 0.2 s, and the LONG POLL (?after=<the last cursor>), each
answer one line:
    {"t": <unix time of the answer>, "kind": "snap" | "poll", "busy": bool, "cursor", "work": [...records]}
and a request that failed (the server killed and starting again) one line {"t", "kind", "error"}.  It runs until
<file> (--stop) exists, or until it is killed; every line is flushed as written.

analyse(lines) (used by tests/test_sync_one_record.py; the .mjs suites have the same in JavaScript) -> what the
suites check: the answers in time order, busy -> idle transitions after the first busy one, the ids seen.
"""
import http.client
import json
import os
import ssl
import sys
import threading
import time
import urllib.parse


def _conn(base, timeout):
    u = urllib.parse.urlsplit(base)
    if u.scheme == "https":
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return http.client.HTTPSConnection(u.hostname, u.port, timeout=timeout, context=ctx)
    return http.client.HTTPConnection(u.hostname, u.port, timeout=timeout)


def ask(base, after=None, key=None, devices=False, timeout=40):
    c = _conn(base, timeout)
    try:
        if devices:
            body = {"progress": True}
            if after:
                body["after"] = after
            c.request("POST", "/settings/api/devices/state", body=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json"})
        else:
            path = "/__work" + ("?after=" + urllib.parse.quote(after) if after else "")
            c.request("GET", path, headers={"Cookie": "parseh_app_key=" + key} if key else {})
        r = c.getresponse()
        raw = r.read()
        if r.status != 200:
            raise OSError("HTTP %d" % r.status)
        doc = json.loads(raw)
        return doc.get("progress", doc) if devices else doc
    finally:
        c.close()


def record(base, out, key=None, devices=False, stop=None):
    lock = threading.Lock()
    state = {"cursor": None, "done": False}
    fh = open(out, "a", encoding="utf-8")

    def write(kind, doc=None, error=None):
        line = {"t": time.time(), "kind": kind}
        if error is not None:
            line["error"] = error
        else:
            line.update(busy=bool(doc.get("busy")), cursor=doc.get("cursor"), work=doc.get("work") or [])
        with lock:
            if fh.closed:
                return
            fh.write(json.dumps(line, ensure_ascii=False) + "\n")
            fh.flush()

    def stopped():
        return state["done"] or (stop and os.path.exists(stop))

    def snaps():
        while not stopped():
            try:
                doc = ask(base, key=key, devices=devices, timeout=10)
                write("snap", doc)
                state["cursor"] = state["cursor"] or doc.get("cursor")
            except Exception as e:                     # noqa: BLE001 -- a server down is a line too
                write("snap", error=str(e) or e.__class__.__name__)
            time.sleep(0.2)

    def polls():
        while not stopped():
            try:
                doc = ask(base, after=state["cursor"], key=key, devices=devices, timeout=40)
                write("poll", doc)
                state["cursor"] = doc.get("cursor")
            except Exception as e:                     # noqa: BLE001
                write("poll", error=str(e) or e.__class__.__name__)
                state["cursor"] = None
                time.sleep(0.2)

    threads = [threading.Thread(target=snaps, daemon=True), threading.Thread(target=polls, daemon=True)]
    for t in threads:
        t.start()
    try:
        while not stopped():
            time.sleep(0.1)
    finally:
        state["done"] = True
        with lock:
            fh.close()


def load(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def current(lines):
    """The answers, in time order, that say the state as it was when they came (a0.8.0): the snapshot and the long poll run at once,
    so a snapshot asked a moment before a change can arrive just after the poll's answer that says the change; its
    cursor (<epoch>-<revision>, lib/workstate.py) is then older than one already written, and it is left out -- the
    state it says had already passed (it read as "idle for an instant" at a sync's start, 2 runs in 12 under load)."""
    seen, out = {}, []
    for x in sorted((x for x in lines if "error" not in x), key=lambda x: x["t"]):
        epoch, _, rev = str(x.get("cursor") or "").rpartition("-")
        if epoch and rev.isdigit():
            if int(rev) < seen.get(epoch, -1):
                continue
            seen[epoch] = max(int(rev), seen.get(epoch, -1))
        out.append(x)
    return out


def analyse(lines, what=("sync",)):
    """-> {"answers": n, "errors": n, "busy_first": t (the first answer with a record of `what`), "idle_after": [t of
    each busy -> idle after it], "end_busy": bool,
    "ids": [the ids of the records of kind `what`, in the order first seen]}"""
    answers = current(lines)
    out = {"answers": len(answers), "errors": sum(1 for x in lines if "error" in x), "busy_first": None,
           "idle_after": [], "end_busy": False, "ids": []}
    # ... and up to the answer after the last one that shows it: other work after its end is not its either
    last = max([i for i, x in enumerate(answers) if any(w.get("what") in what for w in x["work"])], default=-1)
    prev = None
    for i, x in enumerate(answers[:last + 2]):
        # the answer after its end counts as idle when the sync is gone from it (other work may have begun there)
        busy = x["busy"] if i <= last else any(w.get("what") in what for w in x["work"])
        for w in x["work"]:
            if w.get("what") in what and w.get("id") not in out["ids"]:
                out["ids"].append(w.get("id"))
        # from the first answer that shows the sync: other work before it (the start's own) is not its
        if out["busy_first"] is None and any(w.get("what") in what for w in x["work"]):
            out["busy_first"] = x["t"]
        if out["busy_first"] is None:
            continue
        if prev is True and not busy:
            out["idle_after"].append(x["t"])
        prev = busy
    out["end_busy"] = bool(prev)
    return out


if __name__ == "__main__":
    if os.environ.get("PARSEH_TEST_CLOCK"):            # a suite on the test's clock (tests/smart/under.mjs): its hours are what is written
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "smart"))
        import under
        under.attach()
    args = sys.argv[1:]
    if len(args) < 2:
        sys.exit(__doc__)
    base, out = args[0], args[1]
    key = args[args.index("--key") + 1] if "--key" in args else None
    stop = args[args.index("--stop") + 1] if "--stop" in args else None
    record(base, out, key=key, devices="--devices" in args, stop=stop)
