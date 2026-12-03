# SPDX-License-Identifier: GPL-3.0-or-later
"""THE MOBILE-DATA RULE (a0.7.5, P4.5; decided with the owner 2026-12-02).

A large download, fetch or upload that RESUMES by itself after a restart does not spend a person's mobile data unless
they said it may:

  * the setting *Resume large downloads on mobile data* (Settings' network section; `mobile_resume` in
    config/network.json, this machine's file) is OFF by default;
  * the network is metered only when the device's shell says so: `POST /__network {"metered": true|false}` (the app
    mode only, behind the launch key) keeps the last report in this process.  Before the first report, and wherever
    nobody can tell (a computer, a plain browser), the network counts as Wi-Fi;
  * a RESUMED task over a metered network with the setting off waits: lib/tasks.py `waiting` with the reason
    WAIT ("waiting for Wi-Fi", unmetered=True) and the line "Waiting for Wi-Fi — 340 MB left"; it starts by itself
    when the network stops being metered or the setting is turned on, and its page's **Go on over mobile data**
    (`force(tid)`) lets that one task go now;
  * a download the person starts by pressing is never held back: hold() is called by the resumers only.

Nothing here is written to disk but the setting: the report is the shell's, sent again at each start and change.
"""
import threading
import time

import tasks

WAIT = "waiting for Wi-Fi"
REPORT_GRACE = 4.0                 # seconds after the server BINDS that a resumer waits for the shell's report
_STARTED = None                    # monotonic time of the bind (serve.py _after_bind -> bound()); the shell can
                                   # report only once the server listens, and a slow device spends seconds before it


def bound():
    """The server listens now (serve.py's _after_bind, before any resumer starts): the shell's grace begins."""
    global _STARTED
    with _LOCK:
        if _STARTED is None:
            _STARTED = time.monotonic()
_STATE = {"metered": None}
_FORCED = set()
_LOCK = threading.Lock()
_COND = threading.Condition(_LOCK)


def report(metered):
    """The shell's report.  Turning unmetered wakes every task waiting for Wi-Fi."""
    with _COND:
        _STATE["metered"] = bool(metered)
        _COND.notify_all()
    if not metered:
        tasks.wake(WAIT)
        _wake_jobs()


def _wake_jobs():
    """The jobs sent to a computer whose files wait for Wi-Fi look again at once (lib/syncjobs.py)."""
    import sys
    sj = sys.modules.get("syncjobs")
    if sj is not None:
        try:
            sj.wake()
        except Exception:                               # noqa: BLE001
            pass


def is_metered():
    return bool(_STATE["metered"])


def known():
    return _STATE["metered"] is not None


def allowed():
    """The setting: resume over mobile data with no button pressed."""
    try:
        import network
        return bool(network.settings().get("mobile_resume"))
    except Exception:                                   # noqa: BLE001 -- unreadable: the safe default, off
        return False


def setting_changed():
    """Called after the setting is saved: turned on, whatever waits for Wi-Fi goes."""
    if allowed():
        tasks.wake(WAIT)
        _wake_jobs()


def force(tid):
    """**Go on over mobile data**: that one task, now.  -> whether a waiting task was woken."""
    with _LOCK:
        _FORCED.add(tid)
    return bool(tasks.wake(WAIT, tid))


def _mb(n):
    n = max(0, int(n or 0))
    if n >= 1024 * 1024 * 1024:
        return "%.1f GB" % (n / 1024.0 ** 3)
    if n >= 1024 * 1024:
        return "%d MB" % round(n / 1024.0 ** 2)
    return "%d KB" % max(1, round(n / 1024.0))


def line(left):
    return "Waiting for Wi-Fi — %s left" % _mb(left) if left else "Waiting for Wi-Fi"


def _grace():
    """In the app mode, a resumer that runs before the shell's first report waits for it a moment: the shell says
    the network at its start, and a large resume must not begin over mobile data in the second before it does."""
    try:
        import appmode
        if not appmode.on():
            return
    except Exception:                                   # noqa: BLE001
        return
    with _COND:
        end = (_STARTED if _STARTED is not None else time.monotonic()) + REPORT_GRACE
        while _STATE["metered"] is None:
            left = end - time.monotonic()
            if left <= 0:
                return
            _COND.wait(left)


def hold(t, left=0):
    """In a resumer, before its bytes move: waits while the network is metered, the setting is off and the task
    was not forced.  `left`: the bytes still to move (said on the line).  Returns once it may go."""
    _grace()
    while is_metered() and not allowed() and t.id not in _FORCED:
        before = t.record.get("line")
        t.update(line=line(left), left=int(left or 0))
        t.wait(WAIT, unmetered=True)
        t.update(line=before or t.record.get("line"))
    t.record.pop("left", None)


def forced(tid):
    return tid in _FORCED
