# SPDX-License-Identifier: GPL-3.0-or-later
"""THE RECORD A RUN WRITES (a0.8.7, the tests reworked, section 4; tests/testrecord.py).

One shape for both sides of Parseh (the Python runner and the browser suites' launcher): commit, Python, tier,
seconds per item, every skip with its reason, the checkout before and after.  What is refused is said by field.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import testrecord  # noqa: E402


def a_record():
    rec = testrecord.new("py", "gate", commit="0" * 40, dirty=False)
    testrecord.add(rec, name="tests/test_a.py", tier="gate", status="partial", exit=77, seconds=1.25,
                   counts={"run": 3, "failures": 0, "errors": 0, "skipped": 1},
                   skips=[{"test": "A.test_x", "reason": "no ffmpeg here"}])
    testrecord.add(rec, name="tests/test_b.py", tier="gate", status="skip", exit=77, seconds=0.2,
                   skips=[{"test": None, "reason": "PARSEH_TEST_PARTS is not set"}])
    testrecord.finish(rec, checkout={"before": "a", "after": "a", "changed": []})
    return rec


class Shape(unittest.TestCase):
    def test_a_whole_record_is_valid(self):
        self.assertEqual(testrecord.problems(a_record()), [])

    def test_it_says_where_it_ran(self):
        rec = a_record()
        self.assertEqual(rec["schema"], "parseh-test-record/1")
        self.assertEqual(rec["python"], "%d.%d.%d" % sys.version_info[:3])
        self.assertIsInstance(rec["seconds"], float)
        self.assertIn("cpus", rec["host"])

    def test_a_skip_without_a_reason_is_refused(self):
        rec = a_record()
        rec["items"][0]["skips"].append({"test": "A.test_y", "reason": ""})
        self.assertIn("items[0].skips[1].reason: empty", testrecord.problems(rec))

    def test_a_status_and_a_tier_outside_the_lists_are_refused(self):
        rec = a_record()
        rec["items"][0]["status"] = "green"
        rec["items"][1]["tier"] = "smoke"
        said = testrecord.problems(rec)
        self.assertIn("items[0].status: 'green' is not one of fail, error, timeout, pass, partial, skip", said)
        self.assertIn("items[1].tier: 'smoke' is not one of lint, gate, full, installed, timing", said)

    def test_a_missing_field_is_named(self):
        rec = a_record()
        del rec["commit"], rec["items"][0]["seconds"]
        said = testrecord.problems(rec)
        self.assertIn("commit: missing", said)
        self.assertIn("items[0].seconds: missing", said)

    def test_the_checkout_block_is_required_once_finished(self):
        rec = a_record()
        del rec["checkout"]["after"]
        self.assertIn("checkout.after: missing", testrecord.problems(rec))

    def test_a_timing_number_has_its_bound(self):
        rec = a_record()
        rec["items"][0]["numbers"] = {"first answer": {"value": 0.4, "bound": 1.0, "unit": "s"},
                                      "broken": {"value": 2}}
        self.assertIn("items[0].numbers.broken.bound: missing", testrecord.problems(rec))


    def test_the_browser_runner_s_own_fields_are_known_and_checked(self):
        rec = a_record()
        rec.update({"side": "browser", "alone": True, "slots": 2, "guard": "checkoutguard.py"})
        rec["items"][0].update({"old_skip": False, "tmp_left": 0, "numbers": {"x": {"value": 1, "bound": None}}})
        rec["left_out"] = [{"name": "tests/x.mjs", "tier": "timing", "why": "a timing suite"}]
        self.assertEqual(testrecord.problems(rec), [])
        rec.update({"alone": "yes", "guard": "eyes"})
        rec["items"][0]["tmp_left"] = -1
        said = testrecord.problems(rec)
        self.assertIn("alone: 'yes' is not bool", said)
        self.assertIn("guard: 'eyes' is not one of checkoutguard.py, git-status", said)
        self.assertIn("items[0].tmp_left: -1 is not a count", said)


def green(rec, name="tests/test_c.py"):
    testrecord.add(rec, name=name, tier="gate", status="pass", exit=0, seconds=0.5,
                   counts={"run": 2, "failures": 0, "errors": 0, "skipped": 0})


class ExitCode(unittest.TestCase):
    """The owner: a skip is never reported as green.  Any check skipped, and the run does not exit 0."""

    def test_only_everything_run_is_0_any_skip_is_77_any_red_is_1(self):
        rec = testrecord.new("py", "gate", commit="0" * 40, dirty=False)
        green(rec)
        testrecord.finish(rec, checkout={"before": "a", "after": "a", "changed": []})
        self.assertEqual(testrecord.exit_code(rec), 0)
        rec = a_record()                                  # one skipped in part, one skipped whole
        green(rec)
        self.assertEqual(testrecord.exit_code(rec), 77)
        rec["items"][1]["status"] = "timeout"
        self.assertEqual(testrecord.exit_code(rec), 1)

    def test_a_pass_with_a_skip_or_a_partial_without_one_is_refused(self):
        rec = a_record()
        rec["items"][0]["status"] = "pass"
        self.assertIn("items[0].skips: a pass ran everything, so it has no skip", testrecord.problems(rec))
        rec = a_record()
        rec["items"][0]["skips"] = []
        self.assertIn("items[0].skips: a skipped item says why", testrecord.problems(rec))

    def test_the_summary_has_four_lines_with_the_names(self):
        rec = a_record()
        green(rec)
        testrecord.add(rec, name="tests/test_d.py", tier="gate", status="fail", exit=1, seconds=0.1)
        self.assertEqual(testrecord.summary(rec), [
            "green: 1 (everything ran)",
            "skipped in part: 1  tests/test_a.py",
            "skipped whole: 1  tests/test_b.py",
            "red: 1  tests/test_d.py"])

    def test_a_checkout_that_moved_is_red(self):
        rec = a_record()
        rec["checkout"]["changed"] = ["books/x: appeared"]
        self.assertEqual(testrecord.exit_code(rec), 1)


class CommandLine(unittest.TestCase):
    def test_validate(self):
        with tempfile.TemporaryDirectory() as td:
            good, bad = os.path.join(td, "good.json"), os.path.join(td, "bad.json")
            testrecord.write(a_record(), good)
            broken = a_record()
            del broken["tier"]
            Path(bad).write_text(json.dumps(broken), encoding="utf-8")
            run = lambda p: subprocess.run([sys.executable, str(HERE / "testrecord.py"), "validate", p],
                                           capture_output=True, text=True, timeout=60)
            r = run(good)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = run(bad)
            self.assertEqual(r.returncode, 1)
            self.assertIn("tier: missing", r.stdout)
            self.assertEqual([n for n in os.listdir(td) if n.endswith(".tmp")], [], "written whole or not at all")


if __name__ == "__main__":
    unittest.main()
