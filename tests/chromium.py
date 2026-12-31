# SPDX-License-Identifier: GPL-3.0-or-later
"""THE BROWSER OF THE TESTS (a0.8.9): which one it is, where it is found, and how any computer gets it.

    python3 tests/chromium.py            the one the tests would use here
    python3 tests/chromium.py FOLDER     the one they are made for, put there (tests/laystore.py does it with the rest)

It is Chrome for Testing, the build Google publishes for tests: a zip at a public address, pinned here by its bytes and its SHA-256;
it installs nothing and is no part of the computer's own browser.  NEVER `playwright install`: before it fetches, it deletes the
browsers of every other version of Playwright (2026-12-24: the tests' own went so).
"""
import glob
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
import zipfile

VERSION = "151.0.7922.34"
URL = "https://storage.googleapis.com/chrome-for-testing-public/%s/%s/chrome-%s.zip"
PINS = {        # platform: (bytes, sha256, the program in the zip)
    "linux64": (193282658, "ae8736ac28bc69278551500f219fc749575648263c43ec5990749eff43b9fcf8", "chrome-linux64/chrome"),
    "mac-arm64": (187406357, "01a23ef9501b2745e0c2944c2e583207e6f6132d8d91c3a87ff65b5079e438ef",
                  "chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"),
    "mac-x64": (196858455, "69bcc853db975a2380767e9ff36da17f1d7b782fbbe191a210f676d2d5967d3e",
                "chrome-mac-x64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"),
    "win64": (201068834, "045621e45a9dd27002c7fc1d8e10fe9f5f71f4cadbf44ec6f397f56f0179725c", "chrome-win64/chrome.exe"),
}
NONE = ("the tests need a Chromium, and none is named or found. This fetches the one they are made for (190 MB), into a folder of yours:\n"
        "    python3 tests/laystore.py FOLDER            (and then: export PARSEH_TEST_STORE=FOLDER)\n"
        "or name one that is here: export CHROME_BIN=/path/to/chrome.  Not `playwright install`: it deletes other browsers.")


def kind():
    """This computer's name among the published builds, or None."""
    arm = platform.machine().lower() in ("arm64", "aarch64")
    return {"linux": None if arm else "linux64", "darwin": "mac-arm64" if arm else "mac-x64", "win32": "win64"}.get(sys.platform)


def find(env=None):
    """The Chromium to use: the one CHROME_BIN names, the kept installs' (PARSEH_TEST_STORE), or the newest a Playwright left here;
    '' where there is none.  Never the person's own browser, unless CHROME_BIN names it."""
    env = os.environ if env is None else env
    if env.get("CHROME_BIN"):
        return env["CHROME_BIN"]
    for store in filter(None, env.get("PARSEH_TEST_STORE", "").split(os.pathsep)):
        for _bytes, _sum, program in PINS.values():
            if os.path.isfile(os.path.join(store, "chromium", program)):
                return os.path.abspath(os.path.join(store, "chromium", program))
    found = glob.glob(os.path.join(env.get("HOME") or os.path.expanduser("~"), ".cache", "ms-playwright", "chromium-*", "chrome-linux*", "chrome"))
    return max(found, key=lambda p: int("".join(filter(str.isdigit, p.split("chromium-")[-1].split(os.sep)[0])) or 0), default="")


def get(folder, say=print):
    """The pinned build in FOLDER -> its program.  A zip that is not the pinned one is refused, and nothing is left."""
    k = kind()
    if not k:
        raise SystemExit("Chrome for Testing is not made for this kind of computer: name a Chromium in CHROME_BIN")
    size, want, program = PINS[k]
    to = os.path.join(folder, program)
    if os.path.isfile(to):
        return to
    os.makedirs(folder, exist_ok=True)
    zipped, h, n = os.path.join(folder, "chrome.zip.part"), hashlib.sha256(), 0
    try:
        say("  Chrome for Testing %s, %s, %.0f MB" % (VERSION, k, size / 1e6))
        with urllib.request.urlopen(URL % (VERSION, k, k), timeout=60) as r, open(zipped, "wb") as f:
            for block in iter(lambda: r.read(1 << 20), b""):
                f.write(block)
                h.update(block)
                n += len(block)
        if (n, h.hexdigest()) != (size, want):
            raise SystemExit("what came is not the pinned browser (%d bytes, %s): it is not used" % (n, h.hexdigest()))
        if shutil.which("unzip"):               # (it keeps what may be run, and a Mac program's links)
            subprocess.run(["unzip", "-q", "-o", zipped, "-d", folder], check=True)
        else:
            with zipfile.ZipFile(zipped) as z:
                z.extractall(folder)
    finally:
        if os.path.exists(zipped):
            os.unlink(zipped)
    return to


if __name__ == "__main__":
    print(get(os.path.abspath(sys.argv[1])) if len(sys.argv) > 1 else find() or NONE)
