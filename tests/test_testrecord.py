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
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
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


class Against(unittest.TestCase):
    """A run beside an earlier one (`--against`): which reds are new and which are as before."""

    @staticmethod
    def rec(setup=None, **items):
        r = testrecord.new("py", "full", commit="1" * 40, dirty=False)
        for name, (status, failed) in items.items():
            skips = [{"test": None, "reason": "no model"}] if status in testrecord.SKIPPED else []
            testrecord.add(r, name=name, tier="full", status=status, exit=0, seconds=1, skips=skips,
                           counts={"run": 9, "failures": failed, "errors": 0, "skipped": len(skips)})
        if setup:
            r["setup"] = {"name": setup, "probe": {}}
        return testrecord.finish(r, {"before": "a", "after": "a", "changed": []})

    def test_new_as_before_worse_mended_and_no_longer_run(self):
        base = self.rec(a=("fail", 1), b=("fail", 1), c=("fail", 1), d=("pass", 0), e=("pass", 0), h=("timeout", 0))
        now = self.rec(a=("fail", 1), b=("fail", 4), c=("pass", 0), d=("error", 1), e=("partial", 0), f=("fail", 1),
                       h=("fail", 1))
        got = testrecord.against(now, base, "/r.json")
        self.assertEqual((got["new"], got["unknown"]), (["d", "f"], ["f"]))
        self.assertEqual((got["before"], got["worse"]), (["a", "b", "h"], ["b", "h"]))
        self.assertEqual((got["mended"], got["less"]), (["c"], ["e"]))
        said = testrecord.against_lines(now, got)
        self.assertEqual(said[:3], ["against /r.json (commit 1111111111)", "  red, NEW: 2  d f",
                                    "  red, as before: 3  a b h"])
        now["against"] = got
        self.assertEqual(testrecord.problems(now), [])
        self.assertEqual(testrecord.exit_code(now), 1, "a red as before is still red")

    def test_a_releases_record_is_kept_without_this_computers_paths_and_read_as_release(self):
        with tempfile.TemporaryDirectory() as d:
            rec = self.rec("full", a=("pass", 0), b=("partial", 0))
            home = str(testrecord.Path.home())
            rec["items"][0]["log"] = home + "/x.log"
            rec["items"][1]["skips"][0]["reason"] = "no %s/mt" % home
            rec["setup"]["probe"] = {"root": home}
            p = testrecord.write(rec, testrecord.Path(d) / "r.json")
            said = testrecord.keep([p], d)
            self.assertEqual(said, ["py-full.json: 2 items, commit 1111111111"])
            text = testrecord.kept_path("py", "full", d).read_text(encoding="utf-8")
            self.assertNotIn(home, text)
            with mock.patch.object(testrecord, "KEPT", testrecord.Path(d)):
                base, why = testrecord.read_base("release", "py", "full")
                red = self.rec("full", a=("fail", 1), b=("partial", 0))
                self.assertEqual((why, testrecord.against(red, base)["new"]), (None, ["a"]))
                self.assertIsNone(testrecord.read_base("release", "py", "bare")[0])
            gate = testrecord.write({**rec, "tier": "gate"}, testrecord.Path(d) / "g.json")
            self.assertRaises(ValueError, testrecord.keep, [gate], d)
            rec["items"][0]["status"] = "fail"
            with self.assertRaisesRegex(ValueError, "a release's record has no red, this has 1: a"):
                testrecord.keep([testrecord.write(rec, testrecord.Path(d) / "red.json")], d)

    def test_another_set_up_is_said(self):
        now, base = self.rec("full", a=("pass", 0)), self.rec("bare", a=("pass", 0))
        self.assertIn("NOT THE SAME SET-UP: this run's is full", testrecord.against_lines(now, testrecord.against(now, base))[1])

    def test_a_copy_red_among_green_ones_is_the_red(self):
        now = self.rec(a=("pass", 0))
        now["items"].append(dict(now["items"][0], copy=1, status="fail"))
        now["items"].append(dict(now["items"][0], copy=2))
        self.assertEqual(testrecord.against(now, self.rec(a=("pass", 0)))["new"], ["a"])

    def test_what_is_no_record_of_this_side_is_refused_with_why(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td, "r.json")
            self.assertIn("cannot be read", testrecord.read_base(p, "py")[1])
            p.write_text("{}", encoding="utf-8")
            self.assertIn("is no record of a run", testrecord.read_base(p, "py")[1])
            testrecord.write(self.rec(a=("pass", 0)), p)
            self.assertIn("of the py side, this run is the browser side", testrecord.read_base(p, "browser")[1])
            self.assertEqual(testrecord.read_base(p, "py")[0]["side"], "py")


class Verdict(unittest.TestCase):
    """May this commit be released?  Every record of the whole check read together: nothing red, and nothing left unrun
    without a word."""
    LISTED = {"skips": [{"side": "browser", "name": "tests/ipad.mjs", "reason": "WebKit", "why": "none here"}],
              "parts": [{"side": "browser", "name": "tests/a.mjs", "part": "the real thing", "switch": "REAL", "why": "fetches"}]}

    def whole(self):
        """Eight records of a commit that may be released: a method of the full set-up alone, a module of each other
        tier, a listed skip and a listed part."""
        recs = []
        for side in ("py", "browser"):
            ext = "test_%s.py" if side == "py" else "%s.mjs"
            for tier, setup in (("full", "bare"), ("full", "full"), ("installed", "full"), ("timing", None)):
                r = testrecord.new(side, tier, commit="2" * 40, dirty=False)
                if setup:
                    r["setup"] = {"name": setup, "probe": {}}
                if tier == "full":
                    gone = [{"test": "A.test_real", "reason": "needs a model"}] if (side, setup) == ("py", "bare") else []
                    testrecord.add(r, "tests/" + ext % "a", "full", "partial" if gone else "pass", 0, 1, skips=gone)
                    r["left_out"] += [{"name": ("" if side == "py" else "tests/") + ext % t, "tier": t} for t in ("installed", "timing")]
                    r["left_out"].append({"name": "tests/shots.mjs", "tier": "full", "why": "Not a suite"})
                    r["left_out"] += testrecord.parts_left(side, ["tests/a.mjs"], self.LISTED)
                    if side == "browser":
                        testrecord.add(r, "tests/ipad.mjs", "full", "skip", 77, 1,
                                       skips=[{"test": None, "reason": "Playwright's WebKit is not here"}])
                else:
                    testrecord.add(r, "tests/" + ext % tier, tier, "pass", 0, 1)
                recs.append(testrecord.finish(r, {"before": "a", "after": "a", "changed": []}))
        return recs

    def says(self, recs, *want):
        got = testrecord.verdict(recs, self.LISTED)
        self.assertEqual(len(got), len(want), got)
        for g, w in zip(got, want):
            self.assertIn(w, g)

    def test_green_with_every_skip_run_elsewhere_or_listed_may_be_released(self):
        self.says(self.whole())

    def test_one_red_in_any_record_and_it_may_not(self):
        recs = self.whole()
        recs[7]["items"][0]["status"] = "timeout"
        self.says(recs, "browser timing: tests/timing.mjs is red (timeout)")

    def test_a_check_that_ran_in_no_record_is_said(self):
        recs = self.whole()
        full = recs[1]["items"][0]
        full.update(status="partial", skips=[{"test": "A.test_real", "reason": "PARSEH_X is not set"}])
        self.says(recs, "py bare full: tests/test_a.py A.test_real ran in no record",
                  "py full full: tests/test_a.py A.test_real ran in no record, and tests/notrun.json does not have it: PARSEH_X is not set")

    def test_a_module_skipped_whole_elsewhere_did_not_run_the_check(self):
        recs = self.whole()
        recs[1]["items"][0].update(status="skip", skips=[{"test": None, "reason": "no model"}])
        self.says(recs, "py bare full: tests/test_a.py A.test_real ran in no record")
        recs[0]["items"][0].update(status="skip", skips=[{"test": None, "reason": "no dictionary"}])
        self.says(recs, "py bare full: tests/test_a.py ran in no record", "py full full: tests/test_a.py ran in no record")

    def test_a_tier_not_run_and_what_it_left_out_are_said(self):
        recs = self.whole()
        del recs[2]
        self.says(recs, "no record of py installed", "py bare full: test_installed.py was left out (installed)",
                  "py full full: test_installed.py was left out (installed)")

    def test_a_method_of_another_tier_must_have_run_there(self):
        recs = self.whole()
        for r in recs[:2]:
            r["items"][0]["left_out"] = ["A.test_slow"]
        self.says(recs, "py bare full: tests/test_a.py A.test_slow is of another tier", "py full full: tests/test_a.py A.test_slow")
        testrecord.add(recs[3], "tests/test_a.py", "timing", "pass", 0, 1)
        self.says(recs)

    def test_two_commits_an_uncommitted_change_and_a_moved_checkout(self):
        recs = self.whole()
        recs[0]["commit"], recs[1]["dirty"] = "3" * 40, True
        recs[2]["checkout"]["changed"] = ["x: appeared"]
        self.says(recs, "of 2 commits: 2222222222, 3333333333", "py full full: run with changes", "py installed: the checkout changed")

    def test_what_came_after_the_check_undoes_it_but_for_the_releases_own_words(self):
        self.assertEqual(testrecord.after(["CHANGELOG.md", "html-guide/site/index.html", "tests/baseline/py-bare.json",
                                           "tests/reach.json.gz", "docs/releasing.md", ""]), [])
        self.assertEqual(testrecord.after(["CHANGELOG.md", "tests/fixtures/x.tex", "lib/lookup.py"]),
                         ["changed after the check, so the check is made again: tests/fixtures/x.tex, lib/lookup.py"])

    def test_a_listed_check_that_ran_leaves_the_list(self):
        recs = self.whole()
        for r in recs[4:6]:
            r["items"][1].update(status="pass", skips=[])
        self.says(recs, "tests/notrun.json has tests/ipad.mjs, and it ran: take it off the list")

    def test_the_list_names_what_is_there_with_why(self):
        listed = testrecord.not_run()
        for e in listed["skips"] + listed["parts"]:
            text = (HERE.parent / e["name"]).read_text(encoding="utf-8")
            self.assertTrue(e["why"].strip(), e)
            self.assertIn(e["switch"] if "switch" in e else e["reason"], text, e["name"])
        self.assertEqual(testrecord.not_run_lines(self.LISTED)[1:], ["  tests/ipad.mjs: none here", "  tests/a.mjs, the real thing: fetches"])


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
