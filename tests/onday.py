#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run a command as on another day: does what it checks depend on the calendar?

    python3 tests/onday.py 2026-12-31 deno run --allow-all tests/words_door.mjs
    python3 tests/onday.py 2027-03-28,2027-01-02 python3 tests/repeat.py words_door -n 1
    python3 tests/onday.py 2026-12-29T23:58 python3 tests/run.py --tier full --jobs 8

A day alone keeps the hour of now.  With several days, the command runs once for each, and the exit status is 0 when
every run's was.  The clock moves for the command and all it starts (tests/lib/onday.c, built when it is first asked
for; Linux and a C compiler, cc), the dates of files with it; every wait lasts as long as it does.
"""
import datetime
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / "lib" / "onday.c"


def shift(day, now=None):
    """The seconds from now to `day` ("2026-12-31", at this hour; or "2026-12-31T23:58")."""
    now = now or datetime.datetime.now()
    at = datetime.datetime.fromisoformat(day)
    if "T" not in day:
        at = datetime.datetime.combine(at.date(), now.time())
    return round(at.timestamp() - now.timestamp())


def built(folder):
    if not sys.platform.startswith("linux") or not shutil.which("cc"):
        sys.exit("onday.py needs Linux and a C compiler (cc)")
    out = os.path.join(folder, "onday.so")
    subprocess.run(["cc", "-O2", "-shared", "-fPIC", "-o", out, str(SOURCE), "-ldl"], check=True)
    return out


def on(day, command, lib, **kw):
    env = dict(kw.pop("env", os.environ))
    # this process may itself be on another day (a test of this file in a run on one): the clock moves from the true one
    already = int(os.environ.get("PARSEH_CLOCK_SHIFT") or 0) if os.environ.get("LD_PRELOAD") else 0
    env.update(LD_PRELOAD=lib, PARSEH_CLOCK_SHIFT=str(already + shift(day)))
    return subprocess.run(command, env=env, **kw)


def main(argv):
    if len(argv) < 2 or argv[0].startswith("-"):
        sys.exit(__doc__)
    days, command, bad = argv[0].split(","), argv[1:], 0
    with tempfile.TemporaryDirectory(prefix="parseh-onday-") as folder:
        lib = built(folder)
        for day in days:
            code = on(day, command, lib).returncode
            print("on %s: exit %s" % (day, code), flush=True)
            bad = bad or code
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
