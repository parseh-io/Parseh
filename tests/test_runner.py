# SPDX-License-Identifier: GPL-3.0-or-later
"""THE RUNNER (a0.8.7, the tests reworked, P2 and P3; tests/run.py, tests/runone.py).

Driven on small modules written here into a folder of their own, with a scratch git repository standing for the
checkout the guard watches, so that the module that writes "into the checkout" writes into that one and never into
this one.  Each module runs in its own process, in its own sandbox, with its own timeout, and the record says what
each did: passed, failed, skipped with its reasons, or killed with every process it started.
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
import testrecord  # noqa: E402

MODULES = {
    "test_m_pass.py": """
        import unittest
        class A(unittest.TestCase):
            def test_one(self):
                self.assertEqual(1, 1)
            def test_two(self):
                self.skipTest("no ffmpeg here")
    """,
    "test_m_green.py": """
        import unittest
        class G(unittest.TestCase):
            def test_one(self):
                self.assertEqual(1, 1)
    """,
    "test_m_fail.py": """
        import unittest
        class B(unittest.TestCase):
            def test_red(self):
                self.assertEqual(1, 2, "one is not two")
    """,
    "test_m_skip_all.py": """
        import unittest
        raise unittest.SkipTest("PARSEH_TEST_PARTS is not set")
    """,
    "test_m_skip_class.py": """
        import unittest
        class C(unittest.TestCase):
            @classmethod
            def setUpClass(cls):
                raise unittest.SkipTest("needs the installed parts dict:fa")
            def test_never(self):
                pass
    """,
    "test_m_broken.py": """
        import nothing_by_this_name
    """,
    "test_m_hang.py": """
        import os, subprocess, sys, time, unittest
        class H(unittest.TestCase):
            def test_hangs_with_a_child(self):
                p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
                open(os.path.join(os.environ["RUNNER_TEST_OUT"], "child.pid"), "w").write(str(p.pid))
                time.sleep(600)
    """,
    "test_m_writes.py": """
        import os, unittest
        class W(unittest.TestCase):
            def test_writes_into_the_checkout(self):
                with open(os.path.join(os.environ["RUNNER_TEST_CHECKOUT"], "books", "left.txt"), "w") as fh:
                    fh.write("left behind")
    """,
    "test_m_where.py": """
        import json, os, sys, unittest
        class Where(unittest.TestCase):
            def test_says_its_sandbox(self):
                import helper_here                      # a helper of tests/: found with no sys.path line
                out = os.path.join(os.environ["RUNNER_TEST_OUT"], "where-%d.json" % os.getpid())
                json.dump({"sandbox": os.environ["PARSEH_SANDBOX"], "tmp": os.environ["TMPDIR"],
                           "helper": helper_here.X, "prepared": os.environ.get("PARSEH_TEST_PREPARED")},
                          open(out, "w"))
    """,
    "test_m_leaves_tmp.py": """
        import os, tempfile, unittest
        STORE = os.path.join(tempfile.mkdtemp(prefix="parseh-tasks-"), "tasks")      # made at import, never removed
        class L(unittest.TestCase):
            def test_green(self):
                self.assertTrue(STORE)
    """,
    "test_m_modtemp.py": """
        import os, sys, unittest
        sys.path.insert(0, os.environ["RUNNER_TEST_HELPERS"])
        import modtemp
        STORE = os.path.join(modtemp.folder("parseh-tasks-"), "tasks")
        class T(unittest.TestCase):
            def test_its_store_is_under_its_tmpdir(self):
                self.assertTrue(STORE.startswith(os.environ["TMPDIR"]), STORE)
    """,
    "helper_here.py": "X = 'found'\n",
    "smoke_like.py": """
        import os, sys
        print("  ok    one")
        print("  --    the player checks: no ffmpeg here")
        print("  ok    two")
        if os.environ.get("SMOKE_LIKE_OUTSIDE"):
            import socket
            try:
                socket.create_connection(("192.0.2.1", 9), timeout=2)     # a product that swallows the failure
            except OSError:
                pass
        bad = os.environ.get("SMOKE_LIKE_FAIL")
        if bad:
            print("  FAIL  three: " + bad)
        print("\\n%d passed, %d failed, %d skipped" % (2, 1 if bad else 0, 1))
        sys.exit(1 if bad else 0)
    """,
    "test_m_needs.py": """
        import unittest, parts
        PARSEH_TIER = "installed"
        PARSEH_PARTS = ("dict:fa",)
        class N(unittest.TestCase):
            def test_reads_its_part(self):
                got = parts.need("dict:fa")
                self.assertEqual(open(got["dict:fa"][0], "rb").read(), b"a dictionary")
    """,
    "test_m_timing.py": """
        import unittest
        PARSEH_TIER = "timing"
        class T(unittest.TestCase):
            def test_fast(self):
                pass
    """,
    "test_m_mixed.py": """
        import unittest, tiers
        class M(unittest.TestCase):
            def test_gate_part(self):
                pass
            @tiers.tier("timing")
            def test_timing_part(self):
                pass
    """,
    "test_m_meet_a.py": """
        import os, time, unittest
        class Meet(unittest.TestCase):
            def test_meets_b(self):
                d = os.environ["RUNNER_TEST_OUT"]
                open(os.path.join(d, "a.start"), "w").close()
                end = time.monotonic() + 60
                while not os.path.exists(os.path.join(d, "b.start")):
                    self.assertLess(time.monotonic(), end, "b never ran beside a")
                    time.sleep(0.05)
    """,
    "test_m_meet_b.py": """
        import os, time, unittest
        class Meet(unittest.TestCase):
            def test_meets_a(self):
                d = os.environ["RUNNER_TEST_OUT"]
                open(os.path.join(d, "b.start"), "w").close()
                end = time.monotonic() + 60
                while not os.path.exists(os.path.join(d, "a.start")):
                    self.assertLess(time.monotonic(), end, "a never ran beside b")
                    time.sleep(0.05)
    """,
}


class Runner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="runner-test-", dir=os.environ.get("TMPDIR")))
        cls.tests = cls.tmp / "tests"
        cls.tests.mkdir()
        for name, text in MODULES.items():
            (cls.tests / name).write_text(textwrap.dedent(text), encoding="utf-8")
        cls.checkout = cls.tmp / "checkout"
        (cls.checkout / "books").mkdir(parents=True)
        (cls.checkout / "books" / ".gitkeep").write_text("", encoding="utf-8")
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@t")
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "one"]):
            subprocess.run(["git", "-C", str(cls.checkout)] + args, check=True, capture_output=True, env=env)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, True)

    def run_runner(self, *args, timeout=300, parts_folder=None):
        out = Path(tempfile.mkdtemp(prefix="out-", dir=str(self.tmp)))
        rec = out / "record.json"
        env = dict(os.environ, RUNNER_TEST_OUT=str(out), RUNNER_TEST_CHECKOUT=str(self.checkout),
                   RUNNER_TEST_HELPERS=str(HERE))
        env.pop("PARSEH_TEST_PARTS", None)
        if parts_folder:
            env["PARSEH_TEST_PARTS"] = str(parts_folder)
        r = subprocess.run([sys.executable, str(HERE / "run.py"), "--tests-dir", str(self.tests),
                            "--checkout", str(self.checkout), "--record", str(rec)] + list(args),
                           capture_output=True, text=True, timeout=timeout, env=env)
        doc = json.loads(rec.read_text(encoding="utf-8")) if rec.exists() else None
        return r, doc, out

    def item(self, doc, name):
        got = [i for i in doc["items"] if i["name"].endswith(name)]
        self.assertEqual(len(got), 1, [i["name"] for i in doc["items"]])
        return got[0]

    def test_a_green_module_with_a_skip_says_both(self):
        r, doc, _ = self.run_runner("test_m_pass.py")
        self.assertEqual(r.returncode, 77, "a skip is never green: " + r.stdout + r.stderr)
        self.assertEqual(testrecord.problems(doc), [])
        it = self.item(doc, "test_m_pass.py")
        self.assertEqual((it["status"], it["exit"]), ("partial", 77))
        self.assertIn("skipped in part: 1  tests/test_m_pass.py", r.stdout)
        self.assertIn("    tests/test_m_pass.py A.test_two: no ffmpeg here", r.stdout)
        self.assertEqual(it["counts"], {"run": 2, "failures": 0, "errors": 0, "skipped": 1})
        self.assertEqual(it["skips"], [{"test": "A.test_two", "reason": "no ffmpeg here"}])
        self.assertEqual(doc["python"], "%d.%d.%d" % sys.version_info[:3])
        self.assertEqual(doc["side"], "py")

    def test_the_record_names_the_python_the_modules_ran_under(self):
        # phase 2a: a run under the system's 3.14 (--python) wrote the runner's own 3.12 in its record
        other = next((p for p in ("/usr/bin/python3", shutil.which("python3")) if p and os.path.realpath(p)
                      != os.path.realpath(sys.executable)), None)
        if not other:
            self.skipTest("no second Python on this computer")
        said = subprocess.run([other, "-c", "import sys; print('%d.%d.%d' % sys.version_info[:3])"],
                              capture_output=True, text=True, timeout=60).stdout.strip()
        r, doc, _ = self.run_runner("--python", other, "test_m_green.py")
        self.assertEqual(doc["python"], said, r.stdout + r.stderr)

    def test_a_red_module_makes_a_red_run_and_its_log_says_why(self):
        r, doc, _ = self.run_runner("test_m_pass.py", "test_m_fail.py")
        self.assertEqual(r.returncode, 1)
        it = self.item(doc, "test_m_fail.py")
        self.assertEqual((it["status"], it["exit"]), ("fail", 1))
        self.assertIn("one is not two", Path(it["log"]).read_text(encoding="utf-8"))
        self.assertIn("test_m_fail.py", r.stdout)

    def test_against_an_earlier_run_the_new_reds_are_told_from_the_old(self):
        _r, _doc, out = self.run_runner("test_m_fail.py", "test_m_green.py")
        old = out / "record.json"
        r, doc, _ = self.run_runner("--against", str(old), "test_m_fail.py", "test_m_broken.py", "test_m_green.py")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("red, NEW: 1  tests/test_m_broken.py", r.stdout)
        self.assertIn("red, as before: 1  tests/test_m_fail.py", r.stdout)
        self.assertEqual((doc["against"]["new"], doc["against"]["before"]),
                         (["tests/test_m_broken.py"], ["tests/test_m_fail.py"]))
        r, doc, _ = self.run_runner("--against", str(self.tmp / "none.json"), "test_m_green.py")
        self.assertEqual((r.returncode, doc), (2, None), "a record that is not there: refused before anything runs")
        self.assertIn("NOT STARTED: --against: ", r.stdout)

    def test_a_module_skipped_whole_is_skip_with_its_reason_never_green(self):
        r, doc, _ = self.run_runner("test_m_skip_all.py")
        self.assertEqual(r.returncode, 77, r.stdout + r.stderr)
        it = self.item(doc, "test_m_skip_all.py")
        self.assertEqual((it["status"], it["exit"]), ("skip", 77))
        self.assertEqual(it["skips"], [{"test": None, "reason": "PARSEH_TEST_PARTS is not set"}])

    def test_a_class_skipped_in_its_set_up_is_skip_never_green(self):
        r, doc, _ = self.run_runner("test_m_skip_class.py")
        self.assertEqual(r.returncode, 77, r.stdout + r.stderr)
        it = self.item(doc, "test_m_skip_class.py")
        self.assertEqual((it["status"], it["exit"]), ("skip", 77))
        self.assertEqual([s["reason"] for s in it["skips"]], ["needs the installed parts dict:fa"])

    def test_a_module_that_cannot_be_imported_is_an_error(self):
        r, doc, _ = self.run_runner("test_m_broken.py")
        self.assertEqual(r.returncode, 1)
        it = self.item(doc, "test_m_broken.py")
        self.assertEqual(it["status"], "error")
        self.assertIn("nothing_by_this_name", Path(it["log"]).read_text(encoding="utf-8"))

    def test_at_its_timeout_the_module_and_every_process_it_started_are_killed(self):
        t0 = time.monotonic()
        r, doc, out = self.run_runner("test_m_hang.py", "--timeout", "8")
        self.assertLess(time.monotonic() - t0, 120, "the runner did not wait for the sleep of 600 s")
        self.assertEqual(r.returncode, 1)
        it = self.item(doc, "test_m_hang.py")
        self.assertEqual(it["status"], "timeout")
        pid = int((out / "child.pid").read_text())
        gone = False
        for _ in range(100):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                gone = True
                break
            time.sleep(0.1)
        if not gone:
            os.kill(pid, signal.SIGKILL)
        self.assertTrue(gone, "the module's own child outlived the timeout")

    def test_the_guard_catches_a_module_that_writes_into_the_checkout_and_names_it(self):
        left = self.checkout / "books" / "left.txt"
        self.addCleanup(lambda: left.unlink() if left.exists() else None)
        r, doc, _ = self.run_runner("test_m_pass.py", "test_m_writes.py")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(doc["checkout"]["changed"], ["books/left.txt: appeared"])
        self.assertNotEqual(doc["checkout"]["before"], doc["checkout"]["after"])
        it = self.item(doc, "test_m_writes.py")
        self.assertEqual(it["checkout"], ["books/left.txt: appeared"], "one at a time, the module is named")
        self.assertEqual(self.item(doc, "test_m_pass.py")["checkout"], [])
        self.assertIn("books/left.txt", r.stdout)

    def test_copies_each_in_a_sandbox_of_its_own_with_the_test_folder_on_the_path(self):
        r, doc, out = self.run_runner("test_m_where.py", "--copies", "3", "--jobs", "3")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sorted(i["copy"] for i in doc["items"]), [0, 1, 2])
        seen = [json.loads(p.read_text()) for p in sorted(out.glob("where-*.json"))]
        self.assertEqual(len(seen), 3)
        self.assertEqual(len({s["sandbox"] for s in seen}), 3, "three copies, three sandboxes")
        self.assertTrue(all(s["tmp"].startswith(s["sandbox"]) for s in seen))
        self.assertEqual({s["helper"] for s in seen}, {"found"})
        self.assertFalse(any(os.path.exists(s["sandbox"]) for s in seen), "each sandbox is removed after")
        # one prepared tree for the run (tests/prepared.py builds the fixture readers in it once), outside every
        # sandbox and the checkout, and gone with the run
        prepared = {s["prepared"] for s in seen}
        self.assertEqual(len(prepared), 1, prepared)
        (p,) = prepared
        self.assertTrue(p and not any(p.startswith(s["sandbox"]) for s in seen), p)
        self.assertFalse(p.startswith(str(self.checkout)), p)
        self.assertFalse(os.path.exists(p), "removed with the run")

    def test_several_at_once_really_at_once(self):
        r, doc, _ = self.run_runner("test_m_meet_a.py", "test_m_meet_b.py", "--jobs", "2", timeout=200)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_tier_chooses_the_modules_and_the_rest_are_listed_as_left_out(self):
        r, doc, _ = self.run_runner("--tier", "gate", "test_m_green.py", "test_m_timing.py",
                                    "--table", json.dumps({"test_m_green.py": ["gate", "pure"]}))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([i["name"].rsplit("/", 1)[-1] for i in doc["items"]], ["test_m_green.py"])
        self.assertEqual(doc["left_out"], [{"name": "test_m_timing.py", "tier": "timing"}])
        self.assertEqual(doc["tier"], "gate")

    def test_a_test_marked_for_another_tier_is_left_out_of_its_module_and_counted(self):
        r, doc, _ = self.run_runner("--tier", "full", "test_m_mixed.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        it = self.item(doc, "test_m_mixed.py")
        self.assertEqual(it["counts"]["run"], 1)
        self.assertEqual(it["left_out"], ["M.test_timing_part"])

    def test_the_record_names_the_parts_a_run_used(self):
        folder = Path(tempfile.mkdtemp(prefix="parts-", dir=str(self.tmp)))
        tree = Path(tempfile.mkdtemp(prefix="tree-", dir=str(self.tmp)))
        (tree / "dict").mkdir()
        (tree / "dict" / "fa.db").write_bytes(b"a dictionary")
        import parts
        parts.fill(["dict:fa"], tree, folder=folder)
        r, doc, _ = self.run_runner("--tier", "installed", "test_m_needs.py", parts_folder=folder)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sorted(doc["parts"]), ["dict:fa"])
        self.assertEqual(doc["parts"]["dict:fa"]["from"], str(tree))
        self.assertEqual(self.item(doc, "test_m_needs.py")["parts"], ["dict:fa"])

    def test_a_script_of_checks_is_run_in_the_sandbox_and_read_by_its_lines(self):
        r, doc, _ = self.run_runner("--script", str(self.tests / "smoke_like.py"))
        self.assertEqual(r.returncode, 77, r.stdout + r.stderr)
        it = self.item(doc, "smoke_like.py")
        self.assertEqual((it["status"], it["exit"]), ("partial", 77))
        self.assertEqual(it["counts"], {"run": 3, "failures": 0, "errors": 0, "skipped": 1})
        self.assertEqual(it["skips"], [{"test": None, "reason": "the player checks: no ffmpeg here"}])
        self.assertEqual(testrecord.problems(doc), [])

    def test_a_tier_and_a_script_run_together(self):
        # docs/releasing.md runs `--tier full --script tests/smoke.py`: the tier's modules AND the script, one run
        # (the timing tier, which here is test_m_timing alone: the full tier would run test_m_writes, whose file
        # the guard's own test looks for)
        r, doc, _ = self.run_runner("--tier", "timing", "--script", str(self.tests / "smoke_like.py"))
        names = sorted(x["name"].rsplit("/", 1)[-1] for x in doc["items"])
        self.assertEqual(names, ["smoke_like.py", "test_m_timing.py"])
        # and a script alone is the script alone
        r, doc, _ = self.run_runner("--script", str(self.tests / "smoke_like.py"))
        self.assertEqual([x["name"].rsplit("/", 1)[-1] for x in doc["items"]], ["smoke_like.py"])

    def test_a_script_that_fails_is_red(self):
        os.environ["SMOKE_LIKE_FAIL"] = "it broke"
        self.addCleanup(os.environ.pop, "SMOKE_LIKE_FAIL", None)
        r, doc, _ = self.run_runner("--script", str(self.tests / "smoke_like.py"))
        self.assertEqual(r.returncode, 1)
        it = self.item(doc, "smoke_like.py")
        self.assertEqual(it["status"], "fail")
        self.assertEqual(it["counts"]["failures"], 1)

    def test_a_module_that_reached_outside_the_computer_is_red_whatever_it_said(self):
        # tests/sandbox.py refuses it and writes it down; the code that tried swallowed the refusal and the script
        # says nothing failed: the runner reads the sandbox's line and fails it (a release's tests download nothing)
        os.environ["SMOKE_LIKE_OUTSIDE"] = "1"
        self.addCleanup(os.environ.pop, "SMOKE_LIKE_OUTSIDE", None)
        r, doc, _ = self.run_runner("--script", str(self.tests / "smoke_like.py"))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        it = self.item(doc, "smoke_like.py")
        self.assertEqual(it["status"], "fail")
        self.assertIn("REACHED OUTSIDE, refused: a connection to 192.0.2.1:9, outside this computer", r.stdout)
        self.assertIn("tried to reach outside the computer or to install", Path(it["log"]).read_text(encoding="utf-8"))

    def test_a_module_that_leaves_a_folder_in_its_tmpdir_is_red_and_one_kept_by_modtemp_is_not(self):
        # a folder made at import and never removed stays in /tmp for good in a plain run (329 in a day, a0.8.7): the
        # runner fails it by name; tests/modtemp.py folder() gives one removed when the module's process ends
        r, doc, _ = self.run_runner("test_m_leaves_tmp.py", "test_m_modtemp.py")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        left = self.item(doc, "test_m_leaves_tmp.py")
        self.assertEqual(left["status"], "fail")
        self.assertEqual(r.stdout.count("LEFT IN ITS TMPDIR: parseh-tasks-"), 1, r.stdout)
        self.assertIn("left in its TMPDIR, never removed:\n  parseh-tasks-",
                      Path(left["log"]).read_text(encoding="utf-8"))
        kept = self.item(doc, "test_m_modtemp.py")
        self.assertEqual(kept["status"], "pass", kept)
        self.assertNotIn("left in its TMPDIR", Path(kept["log"]).read_text(encoding="utf-8"))

    def test_listing_says_each_module_s_tier_and_where_it_came_from(self):
        r = subprocess.run([sys.executable, str(HERE / "run.py"), "--tests-dir", str(self.tests), "--list"],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("timing\tmarker\ttest_m_timing.py", r.stdout)
        self.assertIn("full\tdefault\ttest_m_pass.py", r.stdout)


if __name__ == "__main__":
    unittest.main()
