# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/onewriter.py between two real processes: a second one waits its turn, and one killed leaves nothing held; and a backup
being put back (lib/storeswap.py) while a second Parseh starts on the same folder.
(The rest of it: tests/smart/fn/core-one-writer.py.)"""
import os
import subprocess
import sys
import tempfile
import unittest

LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib")
import onewriter                                                                    # noqa: E402

HOLDS = ("import sys; sys.path.insert(0, %r); import onewriter\n"
         "with onewriter.Lock(sys.argv[1]):\n    print('held', flush=True); sys.stdin.read()" % LIB)

# a change of three files that stops after the first until it is told to go on
SWAPS = ("import os, sys; sys.path.insert(0, %r); import storeswap\nreal, n = os.replace, []\n"
         "def go(a, b, **k):\n    real(a, b, **k)\n    n.append(b) if b.endswith('.json') and '.swap-' not in b else None\n"
         "    if len(n) == 1 and b is n[0]:\n        print('half', flush=True); sys.stdin.readline()\n"
         "os.replace = go\nstoreswap.apply(sys.argv[1], {'a/%%d.json' %% i: b'new' for i in range(3)})\nprint('done', flush=True)" % LIB)
STARTS = ("import sys; sys.path.insert(0, %r); import storeswap\nprint('starts', flush=True)\n"
          "print(len(storeswap.recover(sys.argv[1]).back), flush=True)" % LIB)


class TwoProcesses(unittest.TestCase):
    def start(self, path, what=HOLDS):
        p = subprocess.Popen([sys.executable, "-c", what, path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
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

    def swap(self, d):
        """-> (the process half way through a change of d, a second one that starts beside it)."""
        os.makedirs(os.path.join(d, "a"))
        for i in range(3):
            with open(os.path.join(d, "a", "%d.json" % i), "w") as fh:
                fh.write("old")
        first = self.start(d, SWAPS)
        self.assertEqual(first.stdout.readline().strip(), "half")
        second = self.start(d, STARTS)
        self.assertEqual(second.stdout.readline().strip(), "starts")
        return first, second

    def has(self, d):
        self.assertEqual(sorted(os.listdir(d)), [".swap.lock", "a"])
        return [open(os.path.join(d, "a", "%d.json" % i)).read() for i in range(3)]

    def test_a_second_parseh_undoes_nothing_that_is_going_on(self):
        with tempfile.TemporaryDirectory() as d:
            first, second = self.swap(d)
            with self.assertRaises(subprocess.TimeoutExpired):
                second.wait(0.5)                # it waits for the first
            first.stdin.write("\n")
            first.stdin.flush()
            self.assertEqual(first.stdout.readline().strip(), "done")
            self.assertEqual(second.stdout.readline().strip(), "0", "there was nothing to undo")
            self.assertEqual(self.has(d), ["new"] * 3)

    def test_one_killed_half_way_is_undone_by_the_next(self):
        with tempfile.TemporaryDirectory() as d:
            first, second = self.swap(d)
            first.kill()
            first.wait()
            self.assertEqual(second.stdout.readline().strip(), "1", "the one file in place goes back")
            self.assertEqual(self.has(d), ["old"] * 3)


if __name__ == "__main__":
    unittest.main()
