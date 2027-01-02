# SPDX-License-Identifier: GPL-3.0-or-later
"""THE BROWSER SUITES' LINT (a0.8.7 tests rework, B3; tests/lib/browserlint.py).

Each rule refuses one way a browser suite can be green without testing anything, or red without a fault -- the
kinds the browser audit counted (TODOs/tests-audit/AUDIT-browser.md, W1-W8).  For each rule: a fixture written the
OLD way, which the lint must name (file and line), and the same fixture MENDED, which it must pass.

The last tests run the lint over today's tests/*.mjs and print its list.  Any finding is red (stage 3, a0.8.7): a
suite is moved onto the toolbox and the launcher, or named in tests/lib/lint-left.json with the reason it is not.
"""
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "lib"))
import browserlint  # noqa: E402


def rules_of(text, name="tests/fixture.mjs", toolbox=False):
    """The findings in a fixture; no-toolbox left out unless asked for (each fixture is a few lines of one rule)."""
    return [(f.rule, f.line) for f in browserlint.lint_text(name, text) if toolbox or f.rule != "no-toolbox"]


class EachRule(unittest.TestCase):
    """A pair per rule: (old, mended).  The old one is named at its line; the mended one is clean."""

    def pair(self, rule, old, mended, line):
        got = rules_of(old)
        self.assertIn((rule, line), got, f"{rule} not found in the old pattern: {got}")
        self.assertEqual([r for r in rules_of(mended) if r[0] == rule], [], f"{rule} on the mended one")

    def test_async_wait_for_function(self):
        self.pair("async-wait",
                  "await page.tap('#go');\nawait page.waitForFunction(async () => (await (await fetch('/x')).json()).ok);\n",
                  "await page.tap('#go');\nawait until(async () => (await (await fetch(base + '/x')).json()).ok, 'x ok');\n",
                  2)

    def test_skip_is_not_green(self):
        self.pair("skip-exit-0",
                  "if (!hasTeX) {\n  console.log('SKIP: no xelatex');\n  Deno.exit(0);\n}\n",
                  "if (!hasTeX) skip('no xelatex on this computer');\n",
                  3)
        self.pair("skip-exit-0",
                  "if (!hasTeX) {\n  console.log('SKIP: no xelatex');\n  Deno.exit(0);\n}\n",
                  "if (!hasTeX) {\n  console.log('SKIP: no xelatex');\n  Deno.exit(77);\n}\n",
                  3)

    def test_a_part_not_driven_is_counted_not_printed(self):
        for old in ("console.log('  skipped: no dictionary here');", "console.log('no base: the comparisons are skipped');",
                    "console.log('webkit: not run here');"):
            self.pair("silent-skip", "if (!DATA) " + old + "\n", "if (!DATA) skipped('the panel', 'no dictionary here');\n", 1)
        self.pair("silent-skip", "console.log('webkit: not run here');\n",
                  "console.log('webkit: not run here');   // listed: tests/notrun.json\n", 1)
        self.assertNotIn("silent-skip", [r for r, _l in rules_of("console.log('uploads: a skipped file left');\n")])

    def test_check_true_needs_a_wait_that_throws_right_before(self):
        self.pair("check-true",
                  "await pairBtn.tap();\ncheck(true, 'the button opens Settings');\n",
                  "await pairBtn.tap();\nawait page.waitForURL(/settings/);\ncheck(true, 'the button opens Settings');\n",
                  2)
        # after a wait that passes at once it is still refused
        self.assertIn(("check-true", 2), rules_of(
            "await page.waitForFunction(async () => (await fetch('/p')).ok);\ncheck(true, 'synced');\n"))
        # assert(true, …) the same
        self.assertIn(("check-true", 1), rules_of("assert(true, 'and it opens the add page');\n"))

    def test_a_file_with_no_checks_is_not_a_suite(self):
        old = "// a helper\nexport function tap(page, sel) { return page.tap(sel); }\n"
        self.assertIn(("no-checks", 1), rules_of(old))
        self.assertEqual(rules_of("// Not a suite: a step of a build\n" + old), [])
        self.assertEqual(rules_of("import { eq } from './lib/check.mjs';\neq(1, 1, 'one');\n"), [])
        self.assertEqual(rules_of("throw new Error('FAIL: the bar is not shown');\n"), [], "a top-level throw runs")
        # under tests/lib/ a module is a module
        self.assertEqual(rules_of(old, name="tests/lib/gear.mjs"), [])

    def test_a_file_the_suites_import_is_a_module_even_with_top_level_code(self):
        import tempfile
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
            t = Path(d) / "tests"
            t.mkdir()
            (t / "common.mjs").write_text("export const ROOT = await Deno.realPath('.');\nexport const eq = () => 1;\n")
            (t / "suite.mjs").write_text("import { eq } from './common.mjs';\nawait main();\neq(1, 1, 'one');\n")
            found = [(f.rule, f.path) for f in browserlint.lint_files(sorted(t.glob("*.mjs")), d)]
            self.assertIn(("no-checks", "tests/common.mjs"), found)
            self.assertNotIn(("no-checks", "tests/suite.mjs"), found)

    def test_a_discarded_until_that_does_not_throw(self):
        old = ("async function until(fn, ms = 20000) {\n  const t = Date.now();\n  for (;;) {\n    const v = await fn();\n"
               "    if (v) return v;\n    if (Date.now() - t > ms) return v;\n    await sleep(60);\n  }\n}\n"
               "await until(() => page.$('[data-vl=ask]'));\nawait page.click('x');\n")
        self.assertIn(("discarded-until", 10), rules_of(old))
        self.assertEqual([r for r in rules_of(old.replace("await until(() => page.$('[data-vl=ask]'));",
                                                          "assert(await until(() => page.$('[data-vl=ask]')), 'asked');"))
                          if r[0] == "discarded-until"], [])
        # an until that returns, local to one block, does not stand for the file's own throwing one elsewhere
        scoped = ("async function until(fn, what) {\n  for (;;) {\n    if (await fn()) return true;\n"
                  "    throw Error('FAIL: ' + what);\n  }\n}\n"
                  "async function part() {\n  const until = async (fn, ms = 8000) => {\n    return await fn();\n  };\n"
                  "  await until(() => 1);\n}\n"
                  "await until(() => page.$('x'), 'x');\n")
        self.assertEqual([r for r in rules_of(scoped) if r[0] == "discarded-until"], [("discarded-until", 11)])
        # the toolbox's until throws: discarding it is fine
        self.assertEqual([r for r in rules_of("import { until } from './lib/check.mjs';\nawait until(() => x, 'x');\n")
                          if r[0] == "discarded-until"], [])

    def test_a_port_opened_closed_and_hoped_for(self):
        self.pair("port-range",
                  "const l = Deno.listen({hostname: '127.0.0.1', port: 0});\nconst p = l.addr.port;\nl.close();\nserve(p);\n",
                  "const l = Deno.listen({hostname: '127.0.0.1', port: 0});\nfor await (const c of l) answer(c);\n", 1)
        # the launchers of tests/lib/ hold their port from the start; none goes back to hoping
        for p in sorted((HERE / "lib").glob("*.mjs")):
            found = [str(f) for f in browserlint.lint_text("tests/lib/" + p.name, p.read_text(encoding="utf-8"))
                     if f.rule == "port-range"]
            self.assertEqual(found, [])

    def test_a_long_sleep_says_why(self):
        self.pair("long-sleep",
                  "await tap(page, '#go');\nawait sleep(1500);\n",
                  "await tap(page, '#go');\nawait sleep(1500);   // the toast's own 1.2 s, measured on the page: nothing to wait for\n",
                  2)
        self.pair("long-sleep", "await page.waitForTimeout(800);\n",
                  "// the server writes once a second: two writes\nawait page.waitForTimeout(800);\n", 1)
        self.assertEqual(rules_of("await sleep(200);\n"), [], "a short sleep is let be")

    def test_a_port_from_a_range(self):
        self.pair("port-range",
                  "const PORT = 8830 + Math.floor(Math.random() * 60);\n",
                  "const srv = await startServer({harness: 'tests/outline_harness.py', args: ['{port}']});\n",
                  1)

    def test_a_suite_on_the_toolbox(self):
        old = "import { chromium } from 'npm:playwright-core@1.52.0';\nawait run();\n"
        new = "import { until, done } from './lib/check.mjs';\nawait run();\n"
        self.assertIn(("no-toolbox", 1), rules_of(old, toolbox=True))
        self.assertNotIn("no-toolbox", [r for r, _ in rules_of(new, toolbox=True)])
        self.assertEqual(rules_of(old, "tests/lib/module.mjs", toolbox=True), [], "a module of tests/lib/ is not a suite")

    def test_a_suite_writes_no_helper_of_its_own(self):
        self.pair("own-helper",
                  "import { done } from './lib/check.mjs';\nconst eq = (a, b, m) => { if (a !== b) throw Error(m); };\nawait run();\n",
                  "import { eq, done } from './lib/check.mjs';\nawait run();\n", 2)
        self.pair("own-helper",
                  "import { done } from './lib/check.mjs';\nasync function until(fn, ms) { for (;;) if (await fn()) return; }\nawait run();\n",
                  "import { until, done } from './lib/check.mjs';\nawait run();\n", 2)

    def test_a_server_through_the_launcher(self):
        self.pair("own-server",
                  "import { done } from './lib/check.mjs';\nconst p = new Deno.Command(PY, {args: ['tests/x_harness.py', port]}).spawn();\n",
                  "import { done } from './lib/check.mjs';\nconst srv = await startServer({harness: 'tests/x_harness.py', args: ['{port}']});\n", 2)
        self.pair("own-server",
                  "import { done } from './lib/check.mjs';\nconst port = freePort();\n",
                  "import { done } from './lib/check.mjs';\n// own child: ffmpeg writing the clip, no server\nconst p = new Deno.Command('ffmpeg', {args}).spawn();\n", 2)

    def test_a_helper_s_result_is_read(self):
        # app_restart's backup (the old lane, a0.8.7): the helper failed and nothing looked
        self.pair("helper-unread",
                  "import { done } from './lib/check.mjs';\nawait new Deno.Command(PY, {args: ['-c', MAKE, zip]}).output();\n",
                  "import { done, helper } from './lib/check.mjs';\nawait helper('the backup file', PY, ['-c', MAKE, zip], {makes: zip});\n", 2)
        self.pair("helper-unread",
                  "import { done } from './lib/check.mjs';\n// own child: a recorder\nconst rec = new Deno.Command('arecord', {args}).spawn();\nrec.kill();\n",
                  "import { done } from './lib/check.mjs';\n// own child: a recorder\nconst rec = new Deno.Command('arecord', {args}).spawn();\nrec.kill();\nconst st = await rec.status;\n", 3)

    def test_the_tiers_name_suites_once(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "tests" / "lib").mkdir(parents=True)
            for n in ("a", "b", "c"):
                (Path(d) / "tests" / f"{n}.mjs").write_text("")
            (Path(d) / "tests" / "lib" / "tiers.json").write_text(json.dumps(
                {"gate": ["a", "b"], "timing": ["b", "c"], "installed": ["c", "gone"]}))
            got = sorted(f.text for f in browserlint.lint_tiers(d, set()))
            self.assertEqual(got, ["c is in two tiers: timing and installed",
                                   "gate: b is a timing suite, not one of the full tier's",
                                   "installed: gone is not a suite of tests/"])
            (Path(d) / "tests" / "lib" / "tiers.json").write_text(json.dumps({"gate": ["a"], "timing": ["b"], "installed": ["c"]}))
            self.assertEqual(browserlint.lint_tiers(d, set()), [])
            # a suite left on its old parts is not linted; a name there that is no suite is said
            (Path(d) / "tests" / "a.mjs").write_text("const eq = (a, b) => a === b;\nawait run();\n")
            self.assertTrue(browserlint.lint_files([Path(d) / "tests" / "a.mjs"], d))
            (Path(d) / "tests" / "lib" / "lint-left.json").write_text(json.dumps({"_what": "x", "a": "its own server", "gone": "y"}))
            got = [(f.rule, f.text) for f in browserlint.lint_files([Path(d) / "tests" / "a.mjs"], d)]
            self.assertEqual(got, [("tiers", "gone is not a suite of tests/")])

    def test_a_tool_is_no_suite_and_is_not_linted(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "tests" / "lib").mkdir(parents=True)
            # a picture-taking tool: fixed pauses and no checks, which in a suite would be findings
            (Path(d) / "tests" / "shots.mjs").write_text("await new Promise(r => setTimeout(r, 900));\nawait run();\n")
            (Path(d) / "tests" / "a.mjs").write_text("")
            tiers = Path(d) / "tests" / "lib" / "tiers.json"
            tiers.write_text(json.dumps({"gate": [], "timing": [], "installed": [], "tools": {"shots": "takes the pictures"}}))
            self.assertEqual(browserlint.lint_files([Path(d) / "tests" / "shots.mjs"], d), [])
            # the list itself: a tool that is not there, says no reason, or stands in a tier too is said
            tiers.write_text(json.dumps({"gate": [], "timing": ["shots"], "installed": [],
                                         "tools": {"shots": "takes the pictures", "gone": "x", "a": ""}}))
            got = sorted(f.text for f in browserlint.lint_tiers(d, set()))
            self.assertEqual(got, ["timing: shots is a tool, not a suite", "tools: a says no reason",
                                   "tools: gone is not a program of tests/"])


class Report(unittest.TestCase):
    """Today's suites: no finding, but in the suites tests/lib/lint-left.json names."""

    def test_todays_suites(self):
        files = sorted((HERE).glob("*.mjs"))
        findings = browserlint.lint_files(files, HERE.parent)
        by_rule = {}
        for f in findings:
            by_rule.setdefault(f.rule, []).append(f)
        print("\nbrowser lint on today's tests/*.mjs:", ", ".join(f"{k} {len(v)}" for k, v in sorted(by_rule.items())))
        # the cases the audit read by hand were found then (each rule's own test above keeps the lint from going
        # blind); stage 3 moved those suites, and a moved suite has no finding left
        for moved in ("tests/nastaliq_words.mjs", "tests/video_language.mjs"):
            self.assertEqual([str(f) for f in findings if f.path == moved], [], moved + " is moved")
        self.assertEqual([f for f in findings if f.rule == "no-checks"], [], "the shared modules are in tests/lib/")
        # strict since stage 3 (a0.8.7): every suite is moved, or named in tests/lib/lint-left.json with its reason
        self.assertEqual([str(f) for f in findings], [])

    def test_every_suite_is_in_the_whole_check(self):
        # a0.8.11: app_words_own was in no list, so the one check before a release never ran it, and said nothing
        no_suite = {"app_doors_measure": "measures, checks nothing", "app_launch_measure": "measures, checks nothing",
                    "nastaliq_words_shape": "a step of lib/nastaliqwords.py", "smart_tests": "starts tests/smart/run.py itself"}
        said = {line.split("#")[0].split()[0] for line in (HERE / "smart" / "carries.txt").read_text(encoding="utf-8").splitlines()
                if line.split("#")[0].split()}
        here = {f.stem for f in HERE.glob("*.mjs")} - set(no_suite) - set(browserlint.load_tools(HERE.parent))
        self.assertEqual(sorted(here - said), [], "in no line of tests/smart/carries.txt: real, on the tests' clock, or never and why")


if __name__ == "__main__":
    unittest.main()
