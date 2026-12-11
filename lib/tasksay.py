# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A PAGE SAYS OF WORK LEFT OPEN BY A RESTART (a0.7.5, P4.6).

Every resumed or stopped task (lib/tasks.py) is shown where the person started it -- Settings' reading help, the
device's Settings, the add page, Your computers -- with ONE sentence and its own buttons, one per meaning:

    "Resumed after Parseh restarted"                          Cancel
    "Waiting for Wi-Fi — 340 MB left"                         Go on over mobile data · Cancel
    "Stopped when Parseh closed — 40 % was done"              Go on · Cancel        (it can go on from where it was)
    "Fetching … — 12 MB of 40 MB"   (a bar)                   Stop                  (a0.8.3 item 6: a download)
    "Stopped: 12 MB of 40 MB arrived and are kept"            Start again · Close   (it goes on from what arrived)
    "... It stopped when Parseh closed."                      Start again · Cancel  (a pip install: from the start)

ONE NAME PER ACTION (a0.8.3 phase 2, review-settings 13): what goes on with an unfinished download or install is
**Start again** on every page (the pieces here, Settings -> Pictograms, Speech to text, Linguistic analysis, the app's
Reading help, the Words door) -- never "Carry on", "Try again" or "Install again".  A stopped download's other button
is **Close**: the piece goes away and what arrived stays (it is not "Cancel", which sat beside "Remove…" and read as
throwing it away).
    "Loaded 3 of 5 parts; the backup file is not here any more."   Choose the backup again · Cancel

GET /settings/api/tasks/state?kinds=a,b answers view(); POST /settings/api/tasks/act {"task", "do"} does one of the
offers.  lib/tasklist.js draws them.
"""
import tasks

LABELS = {"go-on": "Go on", "again": "Start again", "stop": "Stop", "mobile": "Go on over mobile data", "cancel": "Cancel",
          "choose": "Choose the backup again", "close": "Close"}


def _resumable(t):
    r = t.get("resume")
    return isinstance(r, dict) and r.get("kind") in tasks._RESUMERS


def _download(t):
    """A download (a0.8.3 item 6): it counts bytes or items and goes on from what arrived -- Stop, then Start
    again, which goes on from there."""
    return _resumable(t) and not (t.get("resume") or {}).get("manual") and t.get("unit") in ("bytes", "items")


def say(t):
    """-> (sentence, [(do, label)])."""
    state = t.get("state")
    # one name for one action: a record's own label (an older Parseh's "Install again") gives way to Start again
    again_label = LABELS["again"]
    if _download(t) and state in tasks.LIVE and not (state == "waiting" and t.get("unmetered")):
        return ("Resumed after Parseh restarted" if t.get("resumed") else t.get("line") or ""), [("stop", LABELS["stop"])]
    if state == "waiting" and t.get("unmetered"):
        return t.get("line") or "Waiting for Wi-Fi", [("mobile", LABELS["mobile"]), ("cancel", LABELS["cancel"])]
    if state in tasks.LIVE:
        if t.get("resumed"):
            return "Resumed after Parseh restarted", [("cancel", LABELS["cancel"])]
        return t.get("line") or "", [("cancel", LABELS["cancel"])]
    if state == "done":
        return ("Done — it went on after Parseh restarted" if t.get("resumed") else "Done"), []
    offers = []
    if t.get("offer") == "choose":
        offers.append(("choose", LABELS["choose"]))
    elif _resumable(t):
        if t.get("fresh_only"):
            offers.append(("again", again_label))
        else:
            offers.append(("go-on", LABELS["again"] if _download(t) else LABELS["go-on"]))
    offers.append(("cancel", LABELS["close"] if _download(t) else LABELS["cancel"]))
    return t.get("line") or "Stopped when Parseh closed", offers


def view(kinds=None):
    out = []
    for t in tasks.shown(kinds):
        line, offers = say(t)
        out.append({"id": t["id"], "kind": (t.get("resume") or {}).get("kind"), "label": t.get("label") or "",
                    "state": t.get("state"), "say": line, "failed": t.get("state") == "failed", "pair": t.get("pair") or "",
                    "key": (t.get("resume") or {}).get("key") or "", "resumed": bool(t.get("resumed")),
                    "done": t.get("done") or 0, "total": t.get("total") or 0, "unit": t.get("unit") or "",
                    "offers": [{"do": d, "label": lab} for d, lab in offers],
                    "missing": t.get("missing") or [], "loaded": t.get("loaded") or []})
    return out


def act(tid, do):
    """-> (status, answer)."""
    import metered
    t = tasks.get(tid)
    if not t and do == "mobile":
        # a job sent to a computer (lib/syncjobs.py), whose files wait for Wi-Fi: not a task, the same button
        import syncjobs
        with syncjobs._LOCK:
            known = tid in syncjobs._doc()["asked"]
        if known:
            metered.force(tid)
            syncjobs.wake()
            return 200, {"ok": True}
    if not t:
        return 404, {"ok": False, "error": "that work is not known here"}
    if do == "mobile":
        if not metered.force(tid):
            # not waiting (any more): forced anyway, so a wait that is about to begin does not
            return 200, {"ok": True, "already": True}
        return 200, {"ok": True}
    if do == "stop":
        if not tasks.stop(tid):
            return 200, {"ok": True, "already": True}
        return 200, {"ok": True}
    if do == "cancel":
        tasks.cancel(tid)
        return 200, {"ok": True}
    if do in ("go-on", "again"):
        if not tasks.again(tid, fresh=(do == "again")):
            return 409, {"ok": False, "error": "this cannot be started again from here"}
        return 200, {"ok": True}
    return 400, {"ok": False, "error": "no such action"}
