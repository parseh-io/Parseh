# SPDX-License-Identifier: GPL-3.0-or-later
"""THE BROWSER SUITES' RUNNER (a0.8.7 tests rework, B4; tests/run_browser.py, tests/suite-run.sh).

Driven on a scratch git repository made here, with suites that are a few lines of Deno each -- one green, one red,
one that skips the old way (SKIP, then exit 0), one that skips the new way (exit 77), one that writes into its
checkout, one that never ends, one that measures, and a shared module -- never on the real suites (they are run in
the tiers themselves).  Each run's copies of the checkout, its locks and its record are in temporary folders.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNNER = HERE / "run_browser.py"
SUITE_RUN = HERE / "suite-run.sh"
# what a full set-up holds, as tests/setups.py (the file --setup loads) says; its older form named three folders
import memfiles  # noqa: E402  (tests/ is on the path as for every test module: tests/paths.py)
import setups  # noqa: E402  (tests/ is on the path as for every test module: tests/paths.py)
FULL_FOLDERS = getattr(setups, "FULL_FOLDERS", ("analysis", "sentmodel", "mt"))
FULL_DICTIONARIES = setups.full_dictionaries() if hasattr(setups, "full_dictionaries") else []
DENO = shutil.which("deno")
GIT_ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")

SUITES = {
    "green.mjs": "console.log('  ok one');\nDeno.exit(0);\n",
    "red.mjs": "throw new Error('FAIL: the bar is not shown');\n",
    "oldskip.mjs": "console.log('SKIP: no xelatex on this computer');\nDeno.exit(0);\n",
    "newskip.mjs": "console.log('SKIP: no WebKit here');\nDeno.exit(77);\n",
    "partskip.mjs": ("console.log('  ok one');\nconsole.log('  ok two');\nconsole.log('SKIP: the phone form: no phone here');\n"
                     "console.log('COUNTS {\\\"passed\\\":2,\\\"failed\\\":0,\\\"skipped\\\":1}');\nDeno.exit(77);\n"),
    "writer.mjs": "await Deno.writeTextFile('books/index.html', 'STALE');\nconsole.log('  ok wrote');\n",
    "hangs.mjs": "await new Promise(() => setInterval(() => {}, 1000));\n",
    "measures.mjs": ("await Deno.writeTextFile(Deno.env.get('PARSEH_NUMBERS'), JSON.stringify({name: 'first frame', value: 41, "
                     "unit: 'ms', bound: 1000}) + '\\n', {append: true});\nconsole.log('  ok fast');\n"),
    "common.mjs": "export const eq = (a, b) => a === b;\n",
    "uses.mjs": "import { eq } from './common.mjs';\nif (!eq(1, 1)) throw new Error('FAIL');\nconsole.log('  ok');\n",
    "notasuite.mjs": "// Not a suite: a step of a build\nconsole.log('built');\n",
}


def shape_problems(doc):
    """The parts of tests-py's schema (tests/testrecord.py, problems()) this runner must fill; its own validator is
    run too when the checkout has it (PARSEH_TESTRECORD names it here)."""
    said = []
    for k, kind in (("schema", str), ("side", str), ("tier", str), ("commit", str), ("dirty", bool), ("python", str),
                    ("started", str), ("seconds", (int, float)), ("host", dict), ("checkout", dict), ("items", list),
                    ("left_out", list)):
        if not isinstance(doc.get(k), kind):
            said.append(k)
    if doc.get("schema") != "parseh-test-record/1" or doc.get("side") != "browser":
        said.append("schema/side")
    for i in doc.get("items", []):
        if i.get("status") not in ("pass", "partial", "fail", "error", "skip", "timeout"):
            said.append(i.get("name", "?") + ".status")
        if i.get("status") in ("skip", "partial") and not all((s.get("reason") or "").strip() for s in i.get("skips") or [{}]):
            said.append(i.get("name", "?") + ".skips")
        for k in ("exit", "copy"):
            if not isinstance(i.get(k), int):
                said.append(i.get("name", "?") + "." + k)
        for n in (i.get("numbers") or {}).values():
            if "value" not in n or "bound" not in n:
                said.append(i.get("name", "?") + ".numbers")
    # tests-py's own validator: the one beside this file, else the one PARSEH_TESTRECORD names
    v = str(HERE / "testrecord.py") if (HERE / "testrecord.py").is_file() else os.environ.get("PARSEH_TESTRECORD")
    if v:
        tmp = Path(tempfile.mkdtemp(dir=os.environ.get("TMPDIR") or None)) / "r.json"
        tmp.write_text(json.dumps(doc))
        r = subprocess.run([sys.executable, "-I", v, "validate", str(tmp)], capture_output=True, text=True)
        shutil.rmtree(tmp.parent, ignore_errors=True)
        if r.returncode:
            said.append("testrecord.py: " + r.stdout.strip())
    return said


@unittest.skipUnless(DENO, "deno is not on PATH")
class Runner(unittest.TestCase):
    def setUp(self):
        base = os.environ.get("TMPDIR") or None
        self.tmp = Path(tempfile.mkdtemp(prefix="run-browser-test-", dir=base))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo = self.tmp / "repo"
        (self.repo / "tests" / "lib").mkdir(parents=True)
        (self.repo / "books").mkdir()
        (self.repo / "books" / ".gitkeep").write_text("")
        (self.repo / "lib").mkdir()
        (self.repo / "lib" / "langs.css").write_text("/* built */")
        (self.repo / ".gitignore").write_text("books/index.html\nlib/langs.css\n")
        for n, t in SUITES.items():
            (self.repo / "tests" / n).write_text(t)
        (self.repo / "tests" / "lib" / "copy-ignored.txt").write_text("# kept in every copy\nlib/langs.css\n")
        (self.repo / "tests" / "lib" / "tiers.json").write_text(json.dumps({
            "gate": ["green", "uses"], "timing": ["measures"], "installed": [], "slow": {"hangs": 3}}))
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True, env=GIT_ENV)
        subprocess.run(["git", "add", "-A"], cwd=self.repo, check=True, env=GIT_ENV)
        subprocess.run(["git", "commit", "-qm", "one"], cwd=self.repo, check=True, env=GIT_ENV)
        self.locks = self.tmp / "locks"
        self.locks.mkdir()
        self.out = self.tmp / "out"

    def run_tier(self, *args):
        env = dict(os.environ, PARSEH_LOCK_DIR=str(self.locks))
        p = subprocess.run([sys.executable, str(RUNNER), "--root", str(self.repo), "--out", str(self.out), *args],
                           capture_output=True, text=True, env=env, timeout=300)
        f = self.out / "record-browser.json"
        doc = json.loads(f.read_text()) if f.exists() else {}
        if doc:
            self.assertEqual(shape_problems(doc), [], "the record has tests-py's shape (parseh-test-record/1)")
        # the old call sites read rec[0] (the run) and rec[1:] (the suites, by their short name)
        items = [dict(i, short=i["name"][len("tests/"):-len(".mjs")]) for i in doc.get("items", [])]
        return p, [doc] + items

    def test_a_deep_out_folder_still_gives_each_suite_a_short_tmpdir(self):
        # Chromium puts its SingletonSocket under TMPDIR, and a unix socket's path is at most 107 bytes: a TMPDIR
        # under a deep --out made every browser abort with "Socket path too long" (found driving the gate)
        (self.repo / "tests" / "socketpath.mjs").write_text(
            "const p = Deno.env.get('TMPDIR') + '/org.chromium.Chromium.XXXXXX/SingletonSocket';\n"
            "if (p.length > 100) throw new Error('FAIL: ' + p.length + ' bytes: ' + p);\nconsole.log('  ok ' + p.length);\n")
        subprocess.run(["git", "add", "-A"], cwd=self.repo, check=True, env=GIT_ENV)
        subprocess.run(["git", "commit", "-qm", "two"], cwd=self.repo, check=True, env=GIT_ENV)
        self.out = self.tmp / ("a-deep-folder-" * 6) / "out"
        p, rec = self.run_tier("--tier", "full", "--only", "socketpath", "--slots", "1")
        self.assertEqual(rec[1]["status"], "pass", Path(rec[1]["log"]).read_text())

    def deep(self, *args, where=None):
        """A suite that says its TMPDIR, run under a TMPDIR too long for the browser's socket -> (the run, the record,
        the suite's TMPDIR)."""
        # under tests/run.py the runner's own TMPDIR is the module's sandbox, deep by design (tests-py, 12-25)
        (self.repo / "tests" / "socketpath.mjs").write_text(
            "const t = Deno.env.get('TMPDIR'), p = t + '/org.chromium.Chromium.XXXXXX/SingletonSocket';\n"
            "if (p.length > 100) throw new Error('FAIL: ' + p.length + ' bytes: ' + p);\n"
            "console.log('  ok ' + p.length);\nconsole.log('TMPDIR ' + t);\n")
        subprocess.run(["git", "add", "-A"], cwd=self.repo, check=True, env=GIT_ENV)
        subprocess.run(["git", "commit", "-qm", "two"], cwd=self.repo, check=True, env=GIT_ENV)
        deep = Path(where or self.tmp) / ("a-deep-tmpdir-" * 6)
        deep.mkdir(parents=True)
        with mock.patch.dict(os.environ, TMPDIR=str(deep)):
            p, rec = self.run_tier("--tier", "full", "--only", "socketpath", "--slots", "1", *args)
        log = Path(rec[1]["log"]).read_text()
        self.assertEqual(rec[1]["status"], "pass", log)
        return p, rec, next(line[7:] for line in log.splitlines() if line.startswith("TMPDIR "))

    @unittest.skipUnless(os.path.isdir(memfiles.SHM) and memfiles.in_memory(memfiles.SHM), "no memory folder (/dev/shm)")
    def test_files_in_memory_stay_there_under_a_deep_tmpdir(self):
        # until 2026-12-29 the runner said "files in memory already" and put each suite's files in ~/.cache/pb, on
        # the disk: a lane's words_door went past a wait of 5 s for the disk's slowness alone
        where = tempfile.mkdtemp(prefix="deep-", dir=memfiles.SHM)
        self.addCleanup(shutil.rmtree, where, True)
        p, rec, tmp = self.deep(where=where)
        self.assertTrue(memfiles.in_memory(Path(tmp).parents[1]), tmp)
        self.assertTrue(tmp.startswith(memfiles.SHM + "/parseh-run-"), tmp)
        said = next(line for line in p.stdout.splitlines() if "files in memory" in line)
        self.assertIn("files in memory already", said)
        self.assertIn("the suites' own in memory too, in /dev/shm", said)
        self.assertIn("(memory)", p.stdout)
        self.assertEqual((rec[0]["memory"]["files"], rec[0]["memory"]["short"]), ("memory", memfiles.SHM))
        self.assertFalse(Path(tmp).parent.exists(), "the short folder is removed at the run's end")

    @unittest.skipUnless(os.path.isdir(memfiles.SHM), "no memory folder (/dev/shm)")
    def test_files_on_the_disk_are_said_to_be_there_under_a_deep_tmpdir(self):
        disk = os.environ.get("PARSEH_TEST_DISK") or tempfile.gettempdir()
        if memfiles.in_memory(disk):
            self.skipTest("no disk is known here (PARSEH_TEST_DISK)")
        where = tempfile.mkdtemp(prefix="deep-", dir=disk)
        self.addCleanup(shutil.rmtree, where, True)
        home = Path(tempfile.mkdtemp(prefix="h-", dir=memfiles.SHM))      # a home short enough for a socket
        self.addCleanup(shutil.rmtree, home, True)
        with mock.patch.dict(os.environ, HOME=str(home)):
            p, rec, tmp = self.deep("--files", "disk", where=where)
        short = str(home / ".cache" / "pb")
        self.assertTrue(tmp.startswith(short + "/"), tmp)
        self.assertIn("in %s: " % short, next(line for line in p.stdout.splitlines() if "files where TMPDIR says" in line))
        self.assertEqual(rec[0]["memory"]["short"], short)
        self.assertEqual(os.listdir(short), [], "the short folder is removed at the run's end")

    def lay(self, *folders):
        """The checkout laid as a set-up: dict/xx.db, every dictionary tests/setups.py counts in a full set-up
        (full_dictionaries(), where it has one), each named installed folder with a file in it, and lib/ stubs that
        answer setups.writer() (a write job, a runtime)."""
        with open(self.repo / ".gitignore", "a") as f:
            f.write("dict/*.db\n" + "".join(d + "/\n" for d in FULL_FOLDERS))
        (self.repo / "dict").mkdir(exist_ok=True)
        (self.repo / "dict" / ".gitkeep").write_text("")
        (self.repo / "tests" / "seesparts.mjs").write_text(
            "const t = Deno.readTextFileSync('dict/xx.db');\n"
            "if (t !== 'the dictionary') throw new Error('FAIL: ' + t);\n"
            "for (const d of Deno.args.length ? [] : ['analysis']) { try { Deno.statSync(d + '/m'); } catch { console.log('SKIP: no ' + d); Deno.exit(77); } }\n"
            "console.log('  ok the parts are here');\n")
        # the copy's own code answers tests/setups.py's writer(): a writing record that earns a write job, a runtime
        (self.repo / "lib").mkdir(exist_ok=True)
        (self.repo / "lib" / "glossmodel.py").write_text(
            "def writing_record():\n    return {'name': 'm'}\n\n\n"
            "def earned_jobs(code, variety, rec):\n    return ['write']\n")
        (self.repo / "lib" / "glossmodelwrite.py").write_text("def runtime_python():\n    return 'python3'\n")
        (self.repo / "lib" / "languages.py").write_text("LANGS = {'xx': None}\n")
        subprocess.run(["git", "add", "-A"], cwd=self.repo, check=True, env=GIT_ENV)
        subprocess.run(["git", "commit", "-qm", "laid"], cwd=self.repo, check=True, env=GIT_ENV)
        (self.repo / "dict" / "xx.db").write_text("the dictionary")
        for name in FULL_DICTIONARIES:
            (self.repo / "dict" / (name + ".db")).write_text("a dictionary")
        for d in folders:
            (self.repo / d).mkdir()
            (self.repo / d / "m").write_text("a model")

    def test_a_declared_setup_the_copy_does_not_match_runs_nothing(self):
        self.lay("analysis")
        p, rec = self.run_tier("--tier", "full", "--only", "seesparts", "--setup", "bare")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("[bare] NOT BARE: the analyzer is in it", p.stdout)
        self.assertEqual(rec, [{}], "nothing ran, no record")
        p, rec = self.run_tier("--tier", "full", "--only", "seesparts", "--setup", "full")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("[full] NOT FULL: the sentence model is not in it", p.stdout)
        p, rec = self.run_tier("--tier", "full", "--only", "seesparts", "--setup", "full", "--parts", "dict:xx")
        self.assertEqual(p.returncode, 2, "--parts is no second set-up beside --setup")

    def test_a_laid_copys_installs_are_no_uncommitted_change(self):
        import run_browser
        self.assertEqual(run_browser.LAID, FULL_FOLDERS)
        self.assertEqual(run_browser.uncommitted("?? analysis\n?? corpus/\n?? mt\n M lib/lookup.py\n?? tests/new.mjs\n"),
                         [" M lib/lookup.py", "?? tests/new.mjs"])

    def test_a_declared_setup_is_linked_into_every_copy_and_recorded(self):
        self.lay(*FULL_FOLDERS)
        p, rec = self.run_tier("--tier", "full", "--only", "seesparts", "--setup", "full", "--slots", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(rec[1]["status"], "pass", Path(rec[1]["log"]).read_text())
        self.assertEqual(rec[0]["setup"]["name"], "full")
        self.assertIn("xx", rec[0]["setup"]["probe"]["kinds"]["dict"])
        self.assertTrue(all(l.startswith("[full] ") for l in p.stdout.splitlines() if l.strip()), p.stdout)
        self.assertEqual(rec[1]["checkout"], [], "the links are the set-up's, never what a suite left")
        self.assertEqual((self.repo / "dict" / "xx.db").read_text(), "the dictionary")

    def test_the_full_tier_says_each_verdict_truly(self):
        p, rec = self.run_tier("--tier", "full", "--slots", "2", "--timeout", "4")
        head, rows = rec[0], {r["short"]: r for r in rec[1:]}
        self.assertEqual(head["tier"], "full")
        self.assertEqual(len(head["commit"]), 40)
        self.assertEqual(rows["green"]["status"], "pass")
        self.assertEqual(rows["red"]["status"], "fail")
        self.assertEqual(rows["red"]["exit"], 1)
        # skipped the old way is NOT green: it is skipped, with its reason
        self.assertEqual((rows["oldskip"]["status"], rows["oldskip"]["skips"][0]["reason"]), ("skip", "no xelatex on this computer"))
        self.assertTrue(rows["oldskip"]["old_skip"])
        self.assertEqual((rows["newskip"]["status"], rows["newskip"]["exit"]), ("skip", 77))
        # skipped in part: some checks ran, one could not be made here -- 77, its counts and reason kept
        self.assertEqual((rows["partskip"]["status"], rows["partskip"]["exit"]), ("partial", 77))
        self.assertEqual(rows["partskip"]["counts"], {"run": 3, "failures": 0, "errors": 0, "skipped": 1})
        self.assertEqual(rows["partskip"]["skips"], [{"test": None, "reason": "the phone form: no phone here"}])
        # tests-py's four lines, exactly: a count each, the names after it for all but green
        for line in ("green: 2 (everything ran)", "skipped in part: 1  partskip", "skipped whole: 2  newskip, oldskip",
                     "red: 3  hangs, red, writer"):
            self.assertIn("\n" + line + "\n", p.stdout)
        # a suite that writes into its checkout is red, and the path is said
        self.assertEqual(rows["writer"]["status"], "fail")
        self.assertIn("books/index.html", " ".join(rows["writer"]["checkout"]))
        self.assertEqual(rows["green"]["checkout"], [])
        # the one that never ends: its own longer timeout from tiers.json ("slow": 3 x), then killed, red
        self.assertEqual(rows["hangs"]["status"], "timeout")
        self.assertGreaterEqual(rows["hangs"]["seconds"], 11)
        # not in this tier: the timing suite, the module (imported by uses), the build step
        for n in ("measures", "common", "notasuite"):
            self.assertNotIn(n, rows)
        self.assertEqual(sorted((l["name"], l["why"]) for l in head["left_out"]),
                         [("tests/common.mjs", "a shared module (imported by other suites)"),
                          ("tests/measures.mjs", "timing tier"), ("tests/notasuite.mjs", "Not a suite")])
        self.assertEqual(head["checkout"]["changed"], [], "the checkout the run was started from is as it was")
        # the real checkout is untouched; the copies are gone
        self.assertFalse((self.repo / "books" / "index.html").exists())
        self.assertEqual(subprocess.run(["git", "worktree", "list"], cwd=self.repo, capture_output=True, text=True).stdout.count("\n"), 1)
        # every suite ran in a copy that had the kept ignored file
        self.assertTrue(all(r["copy"] >= 1 for r in rows.values()))
        self.assertEqual(p.returncode, 1, "a red makes the run red")
        self.assertIn("oldskip: no xelatex on this computer -- skipped the old way (SKIP, then exit 0)", p.stdout)

    def test_against_an_earlier_run_the_new_reds_are_told_from_the_old(self):
        self.run_tier("--tier", "full", "--only", "green,red")
        old = self.tmp / "old.json"
        shutil.copy(self.out / "record-browser.json", old)
        p, rec = self.run_tier("--tier", "full", "--only", "green,red,writer", "--against", str(old))
        self.assertIn("  red, NEW: 1  tests/writer.mjs", p.stdout)
        self.assertIn("  red, as before: 1  tests/red.mjs", p.stdout)
        self.assertEqual((rec[0]["against"]["new"], rec[0]["against"]["before"]), (["tests/writer.mjs"], ["tests/red.mjs"]))
        self.assertEqual(p.returncode, 1)
        p, _rec = self.run_tier("--tier", "full", "--only", "green", "--against", str(self.tmp / "none.json"))
        self.assertEqual(p.returncode, 2)
        self.assertIn("NOT STARTED: --against: ", p.stdout)

    def test_the_gate_runs_its_set_and_a_run_of_skips_only_is_77(self):
        p, rec = self.run_tier("--tier", "gate")
        self.assertEqual(sorted(r["short"] for r in rec[1:]), ["green", "uses"])
        self.assertEqual(p.returncode, 0)
        (self.repo / "tests" / "lib" / "tiers.json").write_text(json.dumps({"gate": ["green", "newskip"], "timing": [], "installed": []}))
        subprocess.run(["git", "commit", "-qam", "two"], cwd=self.repo, check=True, env=GIT_ENV)
        p, rec = self.run_tier("--tier", "gate")
        self.assertEqual(p.returncode, 77, "a pass and a skip: 77, never 0 (the owner: a skip is never green)")
        self.assertIn("skipped whole: 1  newskip", p.stdout)
        (self.repo / "tests" / "lib" / "tiers.json").write_text(json.dumps({"gate": ["newskip"], "timing": [], "installed": []}))
        subprocess.run(["git", "commit", "-qam", "three"], cwd=self.repo, check=True, env=GIT_ENV)
        p, rec = self.run_tier("--tier", "gate")
        self.assertEqual(p.returncode, 77, "nothing passed: skipped, never green")

    def test_the_timing_tier_runs_alone_and_keeps_the_numbers(self):
        p, rec = self.run_tier("--tier", "timing")
        rows = {r["short"]: r for r in rec[1:]}
        self.assertEqual(list(rows), ["measures"])
        self.assertEqual(rows["measures"]["numbers"], {"first frame": {"value": 41, "unit": "ms", "bound": 1000}})
        self.assertTrue(rec[0]["alone"])

    def test_a_run_of_one_suite_takes_any_of_the_four_slots(self):
        # the first is another lane's: a run with --slots 1 waited for it with three free (12-29)
        holder = subprocess.Popen(["flock", "-x", str(self.locks / "parseh-suite-slot1.lock"), "sleep", "60"])
        self.addCleanup(holder.wait)
        self.addCleanup(holder.kill)
        time.sleep(0.3)
        t = time.time()
        p, _rec = self.run_tier("--tier", "full", "--only", "green", "--slots", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertLess(time.time() - t, 50)

    def test_a_timing_run_waits_for_the_slots_to_empty(self):
        # a slot held by someone else (as suite-run.sh holds one): the alone run waits for it
        holder = subprocess.Popen(["flock", "-s", str(self.locks / "parseh-suite.lock"), "sleep", "3"])
        time.sleep(0.3)
        t = time.time()
        self.run_tier("--tier", "timing")
        holder.wait()
        self.assertGreaterEqual(time.time() - t, 2.0)

    def test_a_leftover_of_parseh_itself_is_red_and_said_as_parsehs(self):
        # markdown/exlex/texput.log is the xelatex probe's (markdown/exlex/envsetup.py), not the suite's: still a
        # write into the checkout, so still red -- but labelled, so that nobody mends the suite for it
        (self.repo / "markdown" / "exlex").mkdir(parents=True)
        (self.repo / "markdown" / "exlex" / ".gitkeep").write_text("")
        (self.repo / "tests" / "probe.mjs").write_text(
            "await Deno.writeTextFile('markdown/exlex/texput.log', 'This is XeTeX');\n"
            "await Deno.writeTextFile('books/index.html', 'STALE');\nconsole.log('  ok probed');\n")
        subprocess.run(["git", "add", "-A"], cwd=self.repo, check=True, env=GIT_ENV)
        subprocess.run(["git", "commit", "-qm", "two"], cwd=self.repo, check=True, env=GIT_ENV)
        p, rec = self.run_tier("--tier", "full", "--only", "probe", "--slots", "1")
        row = rec[1]
        self.assertEqual(row["status"], "fail")
        self.assertEqual(row["checkout"], ["books/index.html: appeared",
                                           "markdown/exlex/texput.log: appeared (Parseh's xelatex probe, not the suite's)"])
        self.assertIn("(Parseh's xelatex probe, not the suite's)", p.stdout)
        self.assertEqual(p.returncode, 1)

    def test_a_process_that_outlives_its_suite_is_red_and_stopped(self):
        # 12-26: a server a suite started outlived it for an hour, holding the lanes' run lock it inherited
        (self.repo / "tests" / "leaves.mjs").write_text(
            "// one child in the suite's own group, one that left it and works in its TMPDIR, as a harness server does\n"
            "const t = Deno.env.get('TMPDIR');\n"
            "new Deno.Command('sleep', {args: ['600'], stdout: 'null', stderr: 'null'}).spawn();\n"
            "new Deno.Command('python3', {args: ['-c', 'import os,time; os.setsid(); time.sleep(600)'], cwd: t, stdout: 'null', stderr: 'null'}).spawn();\n"
            "await new Promise(r => setTimeout(r, 500));\n"
            "console.log('  ok it started two'); console.log('COUNTS {\"passed\":1,\"failed\":0,\"skipped\":0}');\n"
            "Deno.exit(0);\n")
        subprocess.run(["git", "add", "-A"], cwd=self.repo, check=True, env=GIT_ENV)
        subprocess.run(["git", "commit", "-qm", "two"], cwd=self.repo, check=True, env=GIT_ENV)
        p, rec = self.run_tier("--tier", "full", "--only", "leaves", "--slots", "1")
        item = rec[1]
        self.assertEqual(item["status"], "fail", p.stdout)
        self.assertEqual(sorted(Path(a["args"].split()[0]).name for a in item["outlived"]), ["python3", "sleep"], item["outlived"])
        self.assertIn("outlived the suite", p.stdout)
        for o in item["outlived"]:                       # and they are gone
            self.assertFalse(Path(f"/proc/{o['pid']}").exists(), o)

    def test_the_processes_a_run_works_under_are_never_taken_for_leftovers(self):
        # 12-26: a wrapper given its parent's folder stopped the shell and the flock it ran under
        import run_browser as rb
        here = Path.cwd()
        sh = subprocess.Popen([sys.executable, "-c", "import os, sys, run_browser as rb; "
                               "print([p for p, _ in rb.outlived(os.getpgid(0), os.getcwd())])"],
                              cwd=here, env=dict(os.environ, PYTHONPATH=str(RUNNER.parent)), stdout=subprocess.PIPE, text=True)
        out, _ = sh.communicate(timeout=60)
        self.assertNotIn(os.getpid(), eval(out), "the test itself, working in the same folder, is the run's ancestor")

    def test_list_says_what_would_run(self):
        p, _ = self.run_tier("--tier", "full", "--list")
        self.assertIn("green", p.stdout)
        self.assertNotIn("measures", p.stdout.split("left out")[0])

    def test_a_tool_is_never_run_as_a_check(self):
        t = self.repo / "tests" / "lib" / "tiers.json"
        t.write_text(json.dumps(dict(json.loads(t.read_text()), tools={"green": "takes pictures"})))
        subprocess.run(["git", "commit", "-qam", "a tool"], cwd=self.repo, check=True, env=GIT_ENV)
        p, _ = self.run_tier("--tier", "full", "--list")
        run, left = p.stdout.split("left out")
        self.assertNotIn("green", run)
        self.assertIn("green: a tool, not a suite", left)
        p, rec = self.run_tier("--tier", "full", "--only", "green")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("green is a tool, not a suite", p.stdout + p.stderr)
        self.assertEqual(rec[1:], [], "nothing ran, nothing counted")


class Needs(unittest.TestCase):
    """A suite's `// Needs:` line (what it needs of the set-up) read and held against the set-up's probe."""

    def setUp(self):
        sys.path.insert(0, str(HERE))
        import run_browser
        self.rb = run_browser
        self.d = Path(tempfile.mkdtemp(prefix="needs-", dir=os.environ.get("TMPDIR") or None))
        self.addCleanup(shutil.rmtree, self.d, True)
        (self.d / "tests").mkdir()
        for n, head in (("plain", "// SPDX\n"), ("fa", "// SPDX\n// Needs: dict:fa\n"),
                        ("both", "// SPDX\n// Needs: dict:fa, corpus:fa-en.db\n//   (why)\n"),
                        ("model", "// SPDX\n// Needs: glossmodel\n"),
                        ("late", "\n" * 14 + "// Needs: dict:fa\n")):
            (self.d / "tests" / f"{n}.mjs").write_text(head + "await run();\n")

    def test_the_line_is_read_in_the_first_14_lines_only(self):
        self.assertEqual(self.rb.needs_of(self.d / "tests" / "both.mjs"), ["dict:fa", "corpus:fa-en.db"])
        self.assertEqual(self.rb.needs_of(self.d / "tests" / "late.mjs"), [])
        self.assertEqual(self.rb.lacking(["dict:fa", "corpus", "mt:x"], {"dict": ["fa"], "corpus": ["fa-en.db"]}), ["mt:x"])

    def test_each_set_up_sorts_the_suites(self):
        names = ["plain", "fa", "both", "model"]
        full = {"dict": ["fa"], "corpus": ["fa-en.db"], "glossmodel": ["writing"]}
        self.assertEqual(self.rb.sort_by_setup(self.d, names, "full", full), (names, [], {}))
        # the full set-up holds every part: one it lacks is the set-up's red, the suite not run
        run, left, red = self.rb.sort_by_setup(self.d, names, "full", {"dict": ["fa"]})
        self.assertEqual((run, left, sorted(red)), (["plain", "fa"], [], ["both", "model"]))
        self.assertIn("corpus:fa-en.db", red["both"])
        # the bare set-up has no corpus and no writing model by design: those suites are not in it, listed
        run, left, red = self.rb.sort_by_setup(self.d, names, "bare", {"dict": ["fa"]})
        self.assertEqual((run, red), (["plain", "fa"], {}))
        self.assertEqual([l.split(":")[0] for l in left], ["both", "model"])
        self.assertTrue(all("not in this set-up" in l for l in left))
        # no set-up declared: the copies hold only git's, every suite with a need is left out, said so
        run, left, red = self.rb.sort_by_setup(self.d, names, None, {})
        self.assertEqual((run, len(left), red), (["plain"], 3, {}))


class RunLocks(unittest.TestCase):
    """A timing run takes the lanes' three run locks itself, in order, and lets them go at its end."""

    def test_a_timing_run_holds_the_three(self):
        import fcntl
        sys.path.insert(0, str(HERE))
        import run_browser
        d = Path(tempfile.mkdtemp(prefix="locks-", dir=os.environ.get("TMPDIR") or None))
        self.addCleanup(shutil.rmtree, d, True)

        def free(n):
            with open(d / n, "a+") as f:
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return True
                except BlockingIOError:
                    return False
        names = ["family-run.lock", "product-run.lock", "py-run.lock", "sweep-run.lock"]
        for n in names:
            (d / n).touch()
        (d / "slots").mkdir()                                # the suite lock and slots: another folder
        env = {"PARSEH_RUN_LOCKS": str(d), "PARSEH_LOCK_DIR": str(d / "slots")}
        self.assertEqual([p.name for p in run_browser.run_locks(d)], names, "every *.lock, in name order")
        with mock.patch.dict(os.environ, env):
            with run_browser.slot_lock(True, 1):
                self.assertEqual([free(n) for n in names], [False] * 4)
                # no child the run starts inherits a lock (the shell's `flock -o`)
                held = [l for l in os.listdir("/proc/self/fd") if os.path.realpath("/proc/self/fd/" + l).endswith(".lock")]
                self.assertTrue(held and not any(os.get_inheritable(int(l)) for l in held), held)
            self.assertEqual([free(n) for n in names], [True] * 4)
            with run_browser.slot_lock(False, 1):           # the full tier: none of the three
                self.assertEqual([free(n) for n in names], [True] * 4)


class SuiteRun(unittest.TestCase):
    """tests/suite-run.sh: the script of ~/.cache/parseh-tests-tmp, brought into the repository, its locks shared."""

    def test_it_runs_the_command_and_gives_its_code(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
            env = dict(os.environ, PARSEH_LOCK_DIR=d)
            self.assertEqual(subprocess.run(["bash", str(SUITE_RUN), "sh", "-c", "exit 3"], env=env).returncode, 3)
            self.assertEqual(subprocess.run(["bash", str(SUITE_RUN), "--alone", "true"], env=env).returncode, 0)
            self.assertEqual(subprocess.run(["bash", str(SUITE_RUN)], env=env, capture_output=True).returncode, 64)


if __name__ == "__main__":
    unittest.main()
