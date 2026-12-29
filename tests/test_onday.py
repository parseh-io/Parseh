# SPDX-License-Identifier: GPL-3.0-or-later
"""A COMMAND RUN AS ON ANOTHER DAY (tests/onday.py): the clock of all it starts, its files' dates, and no wait changed.

    python3 -m unittest tests.test_onday
"""
import datetime
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

import onday

SAYS = """
import datetime, json, os, sqlite3, subprocess, sys, tempfile, threading, time
f = tempfile.NamedTemporaryFile(); f.write(b"x"); f.flush()
new = os.stat(f.name).st_mtime - time.time()
os.utime(f.name, (time.time() - 60,) * 2)
told = os.stat(f.name).st_mtime - time.time()
t = time.monotonic(); threading.Event().wait(0.3); waited = time.monotonic() - t
print(json.dumps({"day": str(datetime.date.today()), "sql": sqlite3.connect(":memory:").execute("select date('now', 'localtime')").fetchone()[0],
                  "child": subprocess.run(["date", "+%F"], capture_output=True, text=True).stdout.strip(),
                  "new": new, "told": told, "waited": waited}))
"""


@unittest.skipUnless(sys.platform.startswith("linux") and shutil.which("cc"), "needs Linux and a C compiler (cc)")
class OnAnotherDay(unittest.TestCase):
    def test_the_clock_its_children_s_and_the_files_and_no_wait(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = onday.built(tmp)
            for day in ("2026-12-31", "2031-02-28"):
                got = json.loads(onday.on(day, [sys.executable, "-c", SAYS], lib, stdout=subprocess.PIPE, text=True,
                                          timeout=60).stdout)
                self.assertEqual((got["day"], got["sql"], got["child"]), (day,) * 3, got)
                self.assertAlmostEqual(got["new"], 0, delta=5)
                self.assertAlmostEqual(got["told"], -60, delta=5)
                self.assertTrue(0.25 < got["waited"] < 20, got)

    def test_the_seconds_to_a_day(self):
        now = datetime.datetime(2026, 12, 29, 14, 0)
        self.assertEqual(onday.shift("2026-12-31", now), 2 * 86400)
        self.assertEqual(onday.shift("2026-12-29T23:58", now), 9 * 3600 + 58 * 60)


if __name__ == "__main__":
    unittest.main()
