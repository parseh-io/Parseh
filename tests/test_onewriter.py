# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/onewriter.py between two real processes: a second one waits its turn, and one killed leaves nothing held.
(The rest of it: tests/smart/fn/core-one-writer.py.)"""
import os
import subprocess
import sys
import tempfile
import unittest

LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib")
sys.path.insert(0, LIB)
import onewriter                                                                    # noqa: E402

HOLDS = ("import sys; sys.path.insert(0, %r); import onewriter\n"
         "with onewriter.Lock(sys.argv[1]):\n    print('held', flush=True); sys.stdin.read()" % LIB)


class TwoProcesses(unittest.TestCase):
    def start(self, path):
        p = subprocess.Popen([sys.executable, "-c", HOLDS, path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             text=True)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.stdin.close)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        return p

    def test_a_killed_holder_holds_nobody(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, ".store.lock")
            first = self.start(path)
            self.assertEqual(first.stdout.readline().strip(), "held")
            second = self.start(path)           # it waits: it can say "held" only after the first is gone
            first.kill()                        # no clean end: nothing of its own runs after this
            first.wait()
            self.assertEqual(second.stdout.readline().strip(), "held")
            self.assertTrue(os.path.exists(path), "the file stays, and holds nobody")
            second.stdin.close()
            second.wait()
            with onewriter.Lock(path) as lock:
                self.assertIsNotNone(lock._fh, "held by the system's lock, not by this process's alone")


if __name__ == "__main__":
    unittest.main()
