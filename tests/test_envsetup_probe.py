# SPDX-License-Identifier: GPL-3.0-or-later
"""THE ITALIAN HYPHENATION PROBE writes nothing beside the code (a0.8.7, the tests reworked, stage 3).

markdown/exlex/envsetup.py asks xelatex whether \\l@italian is in its format, at every studio start.  It wrote its
.probe.tex in markdown/exlex/ itself and ran xelatex there: two servers starting at once (the sync end-to-end tests'
A and B) shared the one file, one deleted it while the other's xelatex opened it, and TeX, finding no file, wrote
markdown/exlex/texput.log -- caught by the runner's checkout guard in eight modules (phase 2a, 2026-12-23).
"""
import os
import shutil
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXLEX = ROOT / "markdown" / "exlex"
sys.path.insert(0, str(EXLEX))
import envsetup                                                 # noqa: E402


def beside_the_code():
    return {p.name for p in EXLEX.iterdir() if p.name.startswith(".probe") or p.name.startswith("texput")}


@unittest.skipUnless(shutil.which("xelatex"), "xelatex is not on this computer")
class TwoAtOnce(unittest.TestCase):
    def setUp(self):
        self.before = set(os.listdir(EXLEX))
        self.assertEqual(beside_the_code(), set(), "a probe's file was there before this test")

    def tearDown(self):
        for name in beside_the_code():                          # what a red run left, taken away again
            (EXLEX / name).unlink()

    def test_two_starts_at_once_leave_nothing_and_agree(self):
        answers, errors = [], []

        def probe():
            try:
                for _ in range(6):
                    answers.append(envsetup._italian_registered())
            except Exception as e:                              # noqa: BLE001
                errors.append(repr(e))

        threads = [threading.Thread(target=probe) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(300)
        self.assertEqual(errors, [])
        self.assertEqual(len(answers), 12)
        self.assertEqual(len(set(answers)), 1, "every probe gives the same answer: %r" % answers)
        self.assertEqual(beside_the_code(), set(), "nothing of the probe's in markdown/exlex/")
        self.assertEqual(set(os.listdir(EXLEX)) - self.before, set(), "nothing new beside the code")


if __name__ == "__main__":
    unittest.main()
