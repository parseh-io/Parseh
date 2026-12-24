# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SERVER KEEPS ANSWERING (a0.7.5 P2, docs/responsive.md).

* `import serve` stays under a budget of modules really run (lib/lazymod.py), and the studio, the decks, the exports,
  LaTeX and the analyzers are not among them;
* lib/inproc.py runs a tool the first way that is there -- the Android shell's :build process
  (io.parseh.app.BuildProcess, stood in for by tests/fake_buildprocess.py), a second Python, this process -- and
  each way answers what the caller reads;
* every module made lazy is driven through the real server at least once, in the app mode and with it off: its
  pages and doors answer, none with a 500;
* the start's steps after the bind (serve._after_bind) run, each a record of work while it runs;
* a reader is built through the :build stand-in by the real server, into its own tree.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in ("markdown/exlex", "markdown/app", "lib", "youtube/lib", "tests", "."):
    if str(ROOT / p) not in sys.path:
        sys.path.insert(0, str(ROOT / p))
import appmode                                                 # noqa: E402
import inproc                                                  # noqa: E402
import lazymod                                                 # noqa: E402
import fake_buildprocess                                       # noqa: E402
from test_appmode import APP_ENV, KEY, Booted, app_on, tmp_tree  # noqa: E402

# what `import serve` may run (a0.7.5: 153 on this computer, 320 before); a change that pulls the studio or another
# heavy part back into the start shows here first
MODULE_BUDGET = 175
NOT_AT_START = ("parseh_studio", "htmlgen", "mdparser", "texgen", "decks", "deckroutes", "webexport", "texzip",
                "notes", "latexdraw", "latexbatch", "latexpage", "skills", "getanalysis", "analyzer", "pymupdf",
                "bundle", "lookup", "getstt", "glossregion", "chunker")

PROBE = r'''
import json, sys, time
sys.path.insert(0, %r)
t = time.perf_counter()
before = set(sys.modules)
import serve, lazymod
took = time.perf_counter() - t
run = [n for n in lazymod.loaded_names() if n not in before]
print(json.dumps({"run": run, "seconds": took, "pending_studio": lazymod.pending(serve.studio)}))
'''


class ImportBudget(unittest.TestCase):
    def probe(self, env):
        e = {k: v for k, v in os.environ.items() if not k.startswith("PARSEH_APP")}
        e.update(env)
        out = subprocess.run([sys.executable, "-c", PROBE % str(ROOT)], cwd=str(ROOT), env=e,
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])
        return json.loads(out.stdout.strip().splitlines()[-1])

    def test_import_serve_runs_few_modules_in_the_app_mode_and_out_of_it(self):
        for env in (APP_ENV, {}):
            got = self.probe(env)
            self.assertLessEqual(len(got["run"]), MODULE_BUDGET,
                                 "import serve ran %d modules (budget %d)" % (len(got["run"]), MODULE_BUDGET))
            self.assertTrue(got["pending_studio"], "the studio is loaded on first use")
            ran = set(got["run"])
            self.assertEqual([m for m in NOT_AT_START if m in ran], [], "loaded at import")


    def test_the_decks_folder_sync_names_before_they_load_is_theirs(self):
        # serve.main() names the exercises' folder to sync without loading the decks (decks.DIR's default)
        # (and the studio's library without loading the store: store.LIB's default)
        # (serve's own module-level defaults, EXERCISES, LIBRARY and WORDS, which a harness or the tests' sandbox
        # points like any store: a path made inside main() was the checkout's under a sandbox, phase 2a)
        code = ("import sys, os; sys.path.insert(0, %r); import serve, lazymod; "
                "assert lazymod.pending(sys.modules['decks']) and lazymod.pending(serve.store); "
                "a, b, c = serve.EXERCISES, serve.LIBRARY, serve.WORDS; import wordstore; "
                "print(a == str(sys.modules['decks'].DIR) and b == str(serve.store.LIB) "
                "and c == wordstore.WORDS_DIR)" % str(ROOT))
        out = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), capture_output=True, text=True, timeout=120)
        self.assertEqual(out.stdout.strip(), "True", out.stderr[-2000:])


class LazyModules(unittest.TestCase):
    def test_a_lazy_module_is_the_module_and_loads_once_under_threads(self):
        name = "lazyprobe_%d" % os.getpid()
        d = tmp_tree()
        self.addCleanup(shutil.rmtree, str(d), True)
        (d / (name + ".py")).write_text("import time\nLOADS = []\ntime.sleep(0.2)\nLOADS.append(1)\nX = 7\n",
                                        encoding="utf-8")
        sys.path.insert(0, str(d))
        self.addCleanup(sys.path.remove, str(d))
        self.addCleanup(sys.modules.pop, name, None)
        mod = lazymod.module(name)
        self.assertIs(mod, sys.modules[name])
        self.assertTrue(lazymod.pending(mod))
        seen = []
        ts = [threading.Thread(target=lambda: seen.append(mod.X)) for _ in range(6)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(seen, [7] * 6)
        self.assertEqual(mod.LOADS, [1], "run once")
        self.assertFalse(lazymod.pending(mod))
        self.assertIs(__import__(name), mod)

    def test_later_loads_once_and_forwards(self):
        calls = []

        class Thing(object):
            a = 1
        t = Thing()

        def load():
            calls.append(1)
            time.sleep(0.1)
            return t
        later = lazymod.Later(load, "a thing")
        self.assertTrue(lazymod.pending(later))
        ts = [threading.Thread(target=lambda: later.a) for _ in range(5)]
        for x in ts:
            x.start()
        for x in ts:
            x.join()
        later.b = 2
        self.assertEqual((calls, t.b, later.a), ([1], 2, 1))
        self.assertFalse(lazymod.pending(later))


SCRIPT = '''import os, sys
print("argv", sys.argv[1:])
print("cwd", os.getcwd())
sys.stderr.write("said\\n")
if "--exit" in sys.argv:
    sys.exit(int(sys.argv[-1]))
if "--sleep" in sys.argv:
    import time
    time.sleep(5)
'''


class Ways(unittest.TestCase):
    """lib/inproc.py: java, then process, then here -- each driven, the Java class a stand-in."""

    def setUp(self):
        self.dir = tmp_tree()
        self.addCleanup(shutil.rmtree, str(self.dir), True)
        self.script = self.dir / "tool.py"
        self.script.write_text(SCRIPT, encoding="utf-8")
        undo = app_on()
        self.addCleanup(undo)
        self.addCleanup(fake_buildprocess.uninstall)
        self.addCleanup(setattr, inproc, "FORCE", None)
        self.addCleanup(inproc._NO_SPAWN.update, refused=False)
        fake_buildprocess.CALLS.clear()
        fake_buildprocess.FAIL["raise"] = None
        self.addCleanup(fake_buildprocess.FAIL.update, {"raise": None})
        os.environ.pop("APPDEV_TOOL_TREE", None)

    def test_the_mode_off_is_always_a_subprocess(self):
        with mock.patch.dict(os.environ, {"PARSEH_APP": ""}):
            appmode.reload()
            fake_buildprocess.install()
            self.assertEqual(inproc.way(), "process")
        appmode.reload()

    def test_java_first_when_the_shell_has_it(self):
        self.assertEqual(inproc.way(), "process", "a computer: no Chaquopy")
        fake_buildprocess.install()
        self.assertEqual(inproc.way(), "java")
        with mock.patch.object(subprocess, "run", wraps=subprocess.run) as run, \
                mock.patch.object(inproc, "run_main", side_effect=AssertionError("in this process")):
            r = inproc.run_python(str(self.script), ["a", 2, "--exit", "3"], cwd=str(self.dir), text=True)
        self.assertEqual(r.returncode, 3)
        self.assertIn("argv ['a', '2', '--exit', '3']", r.stdout)
        self.assertIn("cwd %s" % os.path.realpath(self.dir), r.stdout.replace(str(self.dir), os.path.realpath(self.dir)))
        self.assertEqual(r.stderr, "said\n")
        call = fake_buildprocess.CALLS[-1]
        self.assertEqual((call["script"], call["argv"], call["timeout_ms"]),
                         (str(self.script), ["a", "2", "--exit", "3"], 0), "no timeout -> 0")
        # only the stand-in's own subprocess ran: inproc asked for none of its own
        self.assertEqual(run.call_count, 1)

    def test_java_timeout_in_milliseconds_and_its_stop_is_a_failed_run(self):
        fake_buildprocess.install()
        r = inproc.run_python(str(self.script), ["--sleep"], cwd=str(self.dir), timeout=0.5)
        self.assertEqual(fake_buildprocess.CALLS[-1]["timeout_ms"], 500)
        self.assertEqual(r.returncode, -9)
        self.assertIn("stopped", r.stderr)

    def test_a_relative_script_goes_to_java_absolute(self):
        fake_buildprocess.install()
        r = inproc.run_python("tool.py", [], cwd=str(self.dir))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(fake_buildprocess.CALLS[-1]["script"], str(self.script))

    def test_a_java_call_that_raises_is_run_here(self):
        fake_buildprocess.install()
        fake_buildprocess.FAIL["raise"] = RuntimeError("the :build process died")
        with mock.patch.object(subprocess, "run", side_effect=AssertionError("a second Python")):
            r = inproc.run_python(str(self.script), ["--exit", "4"])
        self.assertEqual(r.returncode, 4)

    def test_process_when_there_is_no_java(self):
        self.assertEqual(inproc.way(), "process")
        r = inproc.run_python(str(self.script), ["--exit", "5"], cwd=str(self.dir), text=True, timeout=30)
        self.assertEqual(r.returncode, 5)
        self.assertEqual(r.stderr, "said\n")

    def test_a_refused_second_python_falls_back_here_for_good(self):
        with mock.patch.object(subprocess, "run", side_effect=PermissionError("not on a device")) as run:
            r = inproc.run_python(str(self.script), ["--exit", "6"])
            self.assertEqual(r.returncode, 6)
            self.assertEqual(inproc.way(), "here")
            inproc.run_python(str(self.script), ["--exit", "0"])
        self.assertEqual(run.call_count, 1, "asked once")

    def test_forced(self):
        fake_buildprocess.install()
        for asked, got in (("java", "java"), ("process", "process"), ("here", "here")):
            with mock.patch.dict(os.environ, {"PARSEH_TOOLS": asked}):
                self.assertEqual(inproc.way(), got)
        inproc.FORCE = "here"
        self.assertEqual(inproc.way(), "here")
        fake_buildprocess.uninstall()
        inproc.FORCE = "java"
        self.assertEqual(inproc.way(), "process", "java asked, not there: the next way")

    def test_never_a_subprocess_on_android(self):
        with mock.patch.object(sys, "getandroidapilevel", lambda: 35, create=True):
            self.assertEqual(inproc.way(), "here")


# every page and door of a module made lazy (serve.py, ytpages.py), asked of the real server
ROUTES = ["/", "/__ready", "/__hub/counts", "/studio/", "/studio/api/library", "/exercises/", "/settings/latex/",
          "/settings/skills/", "/settings/prompts/", "/settings/speech/", "/settings/backups/", "/settings/devices/",
          "/settings/languages/", "/settings/reading-help/", "/settings/lm-likelihood/", "/settings/arasaac/",
          "/settings/about/", "/settings/analysis/", "/licences/", "/later/", "/lookup/", "/books/add/",
          "/m/books/", "/m/videos/", "/youtube/", "/youtube/add/", "/clips/", "/anki/sync/", "/__shell",
          "/__prompt/options", "/__work", "/m/settings"]


class Drive(object):
    def drive(self, key=None):
        bad = []
        for path in ROUTES:
            code, data, _ = self.srv.ask("GET", path, key=key)
            if code >= 500:
                bad.append((path, code, data[:300]))
        self.assertEqual(bad, [], self.srv.said()[-3000:])


class AppRoutes(unittest.TestCase, Drive):
    @classmethod
    def setUpClass(cls):
        cls.srv = Booted(dict(APP_ENV, APPTEST_BUILD_PROCESS="1"),
                         books=[(ROOT / "tests/fixtures/books/english/mini-en", "english/mini-en")], second_python=True)

    @classmethod
    def tearDownClass(cls):
        cls.srv.stop()

    def test_every_lazy_route_answers(self):
        self.drive(KEY)

    def test_a_reader_built_in_the_build_process(self):
        code, data, _ = self.srv.ask("POST", "/books/english/mini-en/__build", {"what": "html"}, key=KEY)
        self.assertEqual(code, 200, data[:300])
        end = time.time() + 120
        st = {}
        while time.time() < end:
            code, data, _ = self.srv.ask("GET", "/books/english/mini-en/__build/status", key=KEY)
            st = json.loads(data)
            if st.get("state") in ("done", "failed"):
                break
            time.sleep(0.3)
        self.assertEqual(st.get("state"), "done", st)
        reader = self.srv.tmp / "root" / "books" / "english" / "mini-en" / "reader" / "index.html"
        self.assertIn("The Clock and the Wind", reader.read_text(encoding="utf-8"))
        runs = [json.loads(x) for x in (self.srv.tmp / "build-process.log").read_text().splitlines()]
        scripts = [os.path.basename(r["script"]) for r in runs]
        self.assertIn("tex2html.py", scripts)
        self.assertIn("make_index.py", scripts)
        self.assertTrue(all(r["returncode"] == 0 for r in runs), runs)
        # the library page was written into the tree, never the checkout's
        self.assertIn("mini-en", (self.srv.tmp / "root" / "books" / "index.html").read_text(encoding="utf-8"))


class AfterBind(unittest.TestCase):
    def test_each_step_is_a_record_of_work_while_it_runs_and_a_failure_stops_nothing(self):
        import serve
        import workstate
        seen = []

        def step_one():
            seen.append([w["title"] for w in workstate.snapshot()["work"] if w.get("kind") == "start"])

        def boom():
            raise RuntimeError("a step that fails")
        n = len(serve.START_STEPS)
        serve._after_bind_steps([("Step one", step_one, False), ("Step two", boom, False),
                                 ("Step three", step_one, False)])
        self.assertEqual(seen, [["Step one"], ["Step three"]])
        self.assertEqual([x[0] for x in serve.START_STEPS[n:]], ["Step one", "Step two", "Step three"])
        self.assertEqual([w for w in workstate.snapshot()["work"] if w.get("kind") == "start"], [])

    def test_the_list_names_the_studio_and_the_sweep(self):
        import serve
        labels = [x[0] for x in serve.START_AFTER_BIND]
        self.assertIn("Getting the studio ready", labels)
        self.assertTrue(all(callable(x[1]) for x in serve.START_AFTER_BIND))
        self.assertIn("start-steps", [x[0] for x in serve.AFTER_BIND], "run by P0's _after_bind()")


class OffRoutes(unittest.TestCase, Drive):
    @classmethod
    def setUpClass(cls):
        cls.srv = Booted({"APPTEST_ARGS": "--http --local"}, network={"lan": False, "vpn": False})

    @classmethod
    def tearDownClass(cls):
        cls.srv.stop()

    def test_every_lazy_route_answers(self):
        self.drive()


class LoweredOnlyInTheAppMode(unittest.TestCase):
    """Long work gives way to the pages in the app mode; on the computer a build, and every process a worker
    thread starts, keeps its normal priority (owner, 2026-12-03).  Read from the system, in a thread of its own."""

    def nice_after_lowering(self):
        import background
        got = {}

        def run():
            got["lowered"] = background.lower_this_thread()
            got["nice"] = os.getpriority(os.PRIO_PROCESS, threading.get_native_id())
            got["child"] = int(subprocess.run([sys.executable, "-c", "import os; print(os.nice(0))"],
                                              capture_output=True, text=True).stdout)
        t = threading.Thread(target=run)
        t.start()
        t.join(30)
        return got

    @unittest.skipUnless(sys.platform == "linux", "a thread's own priority is Linux's")
    def test_the_computer_keeps_normal_priority(self):
        start = os.getpriority(os.PRIO_PROCESS, 0)
        with mock.patch.dict(os.environ, {"PARSEH_APP": ""}):
            appmode.reload()
            got = self.nice_after_lowering()
        appmode.reload()
        self.assertEqual(got, {"lowered": False, "nice": start, "child": start})

    @unittest.skipUnless(sys.platform == "linux", "a thread's own priority is Linux's")
    def test_the_app_mode_lowers_the_thread_and_what_it_starts(self):
        undo = app_on()
        self.addCleanup(undo)
        got = self.nice_after_lowering()
        self.assertEqual(got, {"lowered": True, "nice": 19, "child": 19})
        self.assertEqual(os.getpriority(os.PRIO_PROCESS, threading.get_native_id()),
                         os.getpriority(os.PRIO_PROCESS, 0), "the thread that asked is untouched")


if __name__ == "__main__":
    unittest.main()
