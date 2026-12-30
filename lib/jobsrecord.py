#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A YouTube video's sound recorded on this computer for a job a device sent
(a0.7.1, lane 4B; docs/app-ui.md "The jobs a device sends (4B)", built on the
1E probe: .claude/a071-build/1E-recorder-probe.md).

TWO WAYS, ONE PAGE.  The recording is always made by one page of this
computer's own server, /__jobs/record/<job>, through youtube/lib/tabcapture.js
(the add page's own embed + record): the sound goes to this server in pieces
(`piece`), with where the video was (`marks`), and the job's runner takes the
whole file once the page says it ended (`end`).

  * BY ITSELF.  A Chromium found on this computer (`find_chrome`) is started
    headless, with 1E's recipe -- a fresh profile, autoplay without a gesture,
    the tab's capture accepted, NO sound out of the speakers and never
    --mute-audio (which records silence) -- on that page with ?auto=1.  It plays
    the video by itself; nobody is asked.
  * BY A PERSON.  No Chromium, or the automatic take handed over (no progress
    for a minute, YouTube's error, an ad, the person's Stop): the job waits in
    this computer's Activity with "Record it now", which opens the same page;
    the person shares the tab as the add page asks today.

    find_chrome() -> path | None
    begin(jid) / piece(jid, offset, data) -> have / mark / progress / end(jid, reason) / failed(jid)
    state(jid) -> {"have", "at", "of", "ended", "reason", "touched"}
    headless(jid, url, stopped) -> (ok, why)

Standard library only.
"""
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

LIB = os.path.dirname(os.path.abspath(__file__))
STALL = 60.0            # seconds without a new piece before an automatic take is handed to a person
START_WAIT = 90.0       # seconds the headless browser has to start playing at all
FAKE = None             # a test's seam: a path served as the "video" instead of YouTube's embed (tests)

_LOCK = threading.Lock()
_PROFILES = set()       # the hidden Chrome's throwaway folders, while it runs
_STATE = {}             # job id -> {"have", "at", "of", "ended", "reason", "touched", "marks"}


# ------------------------------------------------------------------ where Chrome is
def _candidates():
    env = [os.environ.get(k) for k in ("PARSEH_CHROME", "CHROME_BIN", "CHROME_PATH")]
    out = [p for p in env if p]
    if sys.platform.startswith("linux"):
        out += ["/opt/google/chrome/chrome", "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable",
                "/usr/bin/chromium", "/usr/bin/chromium-browser", "/opt/microsoft/msedge/msedge",
                "/usr/bin/microsoft-edge", "/usr/bin/microsoft-edge-stable", "/usr/bin/brave-browser"]
    elif sys.platform == "darwin":
        for app in ("Google Chrome.app/Contents/MacOS/Google Chrome", "Chromium.app/Contents/MacOS/Chromium",
                    "Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                    "Brave Browser.app/Contents/MacOS/Brave Browser"):
            out += ["/Applications/" + app, os.path.expanduser("~/Applications/" + app)]
    elif os.name == "nt":
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                     os.environ.get("LocalAppData")):
            if base:
                out += [os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"),
                        os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe")]
    return out


def find_chrome():
    """A Chromium this computer has, by 1E's list -> its path, or None.  A
    snap's stub (confinement breaks the profile) and the headless shell
    (no getDisplayMedia) are never taken."""
    if os.environ.get("PARSEH_NO_RECORDER") == "1":
        return None
    for p in _candidates():
        if not p or "/snap/" in p or "headless-shell" in p or "headless_shell" in p:
            continue
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


# ------------------------------------------------------------------ the recording, as it arrives
def _dir(jid):
    import syncjobs
    return os.path.join(syncjobs._files_dir(jid), "in")


def pcm_path(jid):
    return os.path.join(_dir(jid), "audio.pcm")


def begin(jid):
    """A take starts: what an earlier one left is dropped."""
    d = _dir(jid)
    os.makedirs(d, exist_ok=True)
    for f in ("audio.pcm", "audio.pcm.up"):
        with contextlib.suppress(OSError):
            os.remove(os.path.join(d, f))
    with _LOCK:
        _STATE[jid] = {"have": 0, "at": 0.0, "of": None, "ended": False, "reason": "", "touched": time.time(),
                       "marks": [], "started": time.time()}


def state(jid):
    with _LOCK:
        s = _STATE.get(jid)
        return dict(s) if s else None


def piece(jid, offset, data, at=None, of=None):
    """A piece of 16 kHz mono 16-bit sound -> the bytes held so far (the page
    sends the next from there)."""
    with _LOCK:
        s = _STATE.get(jid)
        if s is None or s["ended"]:
            return -1
        part = pcm_path(jid) + ".up"
        have = os.path.getsize(part) if os.path.isfile(part) else 0
        if offset != have:
            return have
        with open(part, "ab") as fh:
            fh.write(data)
        s["have"] = have + len(data)
        s["touched"] = time.time()
        if at is not None:
            s["at"] = float(at)
        if of:
            s["of"] = float(of)
        return s["have"]


def progress(jid, at=None, of=None, marks=None):
    with _LOCK:
        s = _STATE.get(jid)
        if s is None:
            return
        if at is not None:
            s["at"] = float(at)
            s["touched"] = time.time()
        if of:
            s["of"] = float(of)
        if isinstance(marks, list):
            s["marks"] = marks[:20000]


def end(jid, reason, marks=None):
    """The page says the take is over: 'ended' (whole) keeps the file; any
    other reason drops it, and is the reason."""
    with _LOCK:
        s = _STATE.get(jid)
        if s is None:
            return False
        if isinstance(marks, list):
            s["marks"] = marks[:20000]
        s["ended"], s["reason"], s["touched"] = True, str(reason or "")[:200], time.time()
        part = pcm_path(jid) + ".up"
        if reason == "ended" and os.path.isfile(part) and os.path.getsize(part) > 0:
            os.replace(part, pcm_path(jid))
            return True
        with contextlib.suppress(OSError):
            os.remove(part)
        return False


def whole(jid):
    return os.path.isfile(pcm_path(jid))


def forget(jid):
    with _LOCK:
        _STATE.pop(jid, None)


# ------------------------------------------------------------------ by itself: a headless Chromium
def headless(jid, url, stopped, chrome=None):
    """Play the recorder page in a hidden, silent Chromium until the take
    ends -> (True, "") with the sound whole, or (False, why) to hand it to a
    person.  `stopped()` -> a reason to stop now ("" to go on)."""
    import getstt
    import ownprograms
    chrome = chrome or find_chrome()
    if not chrome:
        return False, "no Chrome found on this computer"
    begin(jid)
    prof = tempfile.mkdtemp(prefix="parseh-rec-")
    _PROFILES.add(prof)
    # --password-store=basic: the profile is a throwaway, and without it Chrome waits on the desktop's keyring
    # (KDE's wallet, GNOME's keyring: org.freedesktop.secrets) and, that one locked, never loads the page
    args = [chrome, "--headless", "--user-data-dir=" + prof, "--no-first-run", "--no-default-browser-check",
            "--password-store=basic",
            "--autoplay-policy=no-user-gesture-required", "--disable-audio-output",
            "--auto-accept-this-tab-capture", "--ignore-certificate-errors", "--disable-gpu", url]
    proc = None
    try:
        # a group of its own, and on Linux ended with Parseh even when that is killed outright (getstt.popen_kwargs)
        proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, **getstt.popen_kwargs())
        while True:
            time.sleep(0.5)
            s = state(jid) or {}
            if s.get("ended"):
                return (True, "") if whole(jid) else (False, s.get("reason") or "the recording stopped")
            why = stopped()
            if why:
                return False, why
            quiet = time.time() - (s.get("touched") or s.get("started") or time.time())
            limit = STALL if s.get("have") else START_WAIT
            if quiet > limit:
                return False, ("it stopped making progress" if s.get("have") else "the video did not start")
            if proc.poll() is not None:
                return False, "the hidden Chrome closed"
    except OSError as e:
        return False, "Chrome could not be started: %s" % e
    finally:
        if proc is not None:
            ownprograms.end([proc], 5)
        shutil.rmtree(prof, ignore_errors=True)
        _PROFILES.discard(prof)


def stopped():
    """Parseh is stopping, and the hidden Chrome is ended (lib/ownprograms.py): its folders go too.  The thread that
    waited for it is not given the time to."""
    for prof in list(_PROFILES):
        shutil.rmtree(prof, ignore_errors=True)


def marks_json(jid):
    s = state(jid) or {}
    return json.dumps(s.get("marks") or [])
