# SPDX-License-Identifier: GPL-3.0-or-later
"""The shell's grace for the first network report counts from the BIND, not from the import (a0.7.5, the Android
session's finding 1): on a slow device serve.py is imported seconds before it listens, and the shell can say the
network only once it listens."""
import sys
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(ROOT / "tests"))

import metered                                                 # noqa: E402
from test_appmode import app_on                                # noqa: E402


class GraceFromTheBind(unittest.TestCase):
    def setUp(self):
        self.addCleanup(app_on())
        saved = (metered._STARTED, metered.REPORT_GRACE, dict(metered._STATE))

        def back():
            metered._STARTED, metered.REPORT_GRACE = saved[0], saved[1]
            metered._STATE.clear()
            metered._STATE.update(saved[2])
        self.addCleanup(back)
        metered._STATE["metered"] = None
        metered.REPORT_GRACE = 1.0
        metered._STARTED = None

    def waits_for(self, report_after):
        """A resumer's grace starts now; the shell reports `report_after` s later -> seconds the grace waited."""
        def shell():
            time.sleep(report_after)
            metered.report(True)
        threading.Thread(target=shell, daemon=True).start()
        t0 = time.monotonic()
        metered._grace()
        return time.monotonic() - t0

    def test_a_slow_start_before_the_bind_spends_none_of_the_grace(self):
        time.sleep(1.2)                        # longer than the grace, between the import and the bind
        metered.bound()
        waited = self.waits_for(0.3)
        self.assertGreaterEqual(waited, 0.25, "it waited for the report")
        self.assertIs(metered.is_metered(), True, "and the report came inside the grace")

    def test_the_grace_ends_one_grace_after_the_bind(self):
        metered.bound()
        time.sleep(1.1)
        self.assertLess(self.waits_for(0.5), 0.2, "spent: it no longer waits")

    def test_a_second_bound_does_not_restart_it(self):
        metered.bound()
        first = metered._STARTED
        time.sleep(0.05)
        metered.bound()
        self.assertEqual(metered._STARTED, first)


if __name__ == "__main__":
    unittest.main()
