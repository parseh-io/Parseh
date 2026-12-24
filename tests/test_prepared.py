# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PREPARED TREE (a0.8.7, the tests reworked, P5; tests/prepared.py).

A test that reads the fixture editions with their readers built (test_mobile_pages, test_author) found them only
where a person, or smoke.py, had built them into tests/fixtures/ -- a write into the checkout.  prepared.fixture_books()
builds a copy, once, where the runner says (PARSEH_TEST_PREPARED, the run's own folder) or in a temporary folder of
the process's own, and never in the checkout.
"""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FIX = HERE / "fixtures" / "books"
PARSEH_TIER = "full"


def child(code, env):
    r = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], cwd=str(ROOT), env=env,
                       capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise AssertionError("the child failed:\n" + r.stdout + r.stderr)
    return json.loads(r.stdout.strip().splitlines()[-1])


ASK = """
    import json, os, sys
    sys.path.insert(0, %r)
    import prepared
    a = prepared.fixture_books()
    stamp = os.stat(a / "english" / "mini-en" / "reader" / "index.html").st_mtime_ns
    b = prepared.fixture_books()
    print(json.dumps({"dir": str(a), "again": str(b), "readers": sorted(str(p.relative_to(a))
                      for p in a.glob("*/*/reader/index.html")),
                      "same": stamp == os.stat(b / "english" / "mini-en" / "reader" / "index.html").st_mtime_ns}))
""" % str(HERE)


class FixtureBooks(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="prepared-test-", dir=os.environ.get("TMPDIR")))
        self.addCleanup(__import__("shutil").rmtree, str(self.tmp), True)

    def test_every_fixture_edition_has_its_reader_built_outside_the_checkout(self):
        before = sorted(str(p) for p in FIX.glob("*/*/reader"))
        env = dict(os.environ, PARSEH_TEST_PREPARED=str(self.tmp / "prepared"))
        got = child(ASK, env)
        editions = sorted(str(p.relative_to(FIX)) for p in FIX.glob("*/*/book.json"))
        self.assertGreaterEqual(len(editions), 5, editions)
        self.assertEqual(got["readers"], [os.path.join(os.path.dirname(e), "reader", "index.html")
                                          for e in editions])
        self.assertTrue(got["dir"].startswith(str(self.tmp / "prepared")), got["dir"])
        self.assertEqual(got["again"], got["dir"])
        self.assertTrue(got["same"], "built once: the second ask finds it ready")
        self.assertEqual(sorted(str(p) for p in FIX.glob("*/*/reader")), before, "nothing built in tests/fixtures")

    def test_a_second_python_of_the_same_run_finds_it_ready(self):
        env = dict(os.environ, PARSEH_TEST_PREPARED=str(self.tmp / "prepared"))
        first = child(ASK, env)
        second = child(ASK, env)
        self.assertEqual(second["dir"], first["dir"])
        self.assertEqual(second["readers"], first["readers"])

    def test_without_the_runner_it_is_the_process_s_own_and_goes_with_it(self):
        env = {k: v for k, v in os.environ.items() if k != "PARSEH_TEST_PREPARED"}
        env["TMPDIR"] = str(self.tmp)
        got = child(ASK, env)
        self.assertTrue(got["dir"].startswith(str(self.tmp)), got["dir"])
        self.assertFalse(Path(got["dir"]).exists(), "removed when the process ended")


if __name__ == "__main__":
    unittest.main()
