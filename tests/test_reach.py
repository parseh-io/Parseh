# SPDX-License-Identifier: GPL-3.0-or-later
"""What a change reaches (tests/reach.py, a0.8.8): the recorder, the map and the answer, on a small repository."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import reach

LIB = '''"""A module."""
TABLE = {"a": 1}
DERIVED = sorted(TABLE)
OTHER = 5


def one():
    """Says one."""
    return TABLE["a"]


def two():
    return OTHER


class Box:
    SIZE = 3

    def big(self):
        def inner():
            return self.SIZE
        return inner()


def derived():
    return DERIVED
'''
USER = '''import thing


def third():
    return thing.OTHER
'''


class Repo(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.top = Path(d.name)
        self.root = self.top / "repo"
        for p, text in {"lib/thing.py": LIB, "lib/user.py": USER, "lib/page.js": "1", "lib/data/x.json": "{}",
                        "tests/test_a.py": "import thing\n", "tests/lib/tiers.json": "{}"}.items():
            self.write(p, text)
        self.git("init", "-q")
        self.base = self.commit()

    def write(self, path, text):
        f = self.root / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")

    def git(self, *a):
        return subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True,
                              capture_output=True, text=True).stdout.strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "x", "--allow-empty")
        return self.git("rev-parse", "HEAD")

    def map(self, **items):
        """{item: {"ran": {...}, "got": [...], "read": [...], "list": [...]}} -> a map, through its file."""
        empty = {"ran": {}, "got": [], "read": [], "list": []}
        m = reach.make([{"side": "py", "commit": "c", "setup": "bare", "started": "s",
                         "items": {"tests/%s.py" % n: {**empty, **i} for n, i in items.items()}}])
        return reach.load(reach.save(m, self.top / "map.gz"))

    def ask(self, m, path=None, text=None):
        if path:
            self.write(path, text)
        self.commit()
        r = reach.reach(m, self.root, self.base, "HEAD")
        return {n[6:-3] for n in r["who"]}, r

    # ------------------------------------------------ a Python file

    def python_map(self):
        got = ["lib/thing.py"]
        return self.map(test_one={"ran": {"lib/thing.py": ["one"]}, "got": got},
                        test_two={"ran": {"lib/thing.py": ["two"]}, "got": got},
                        test_box={"ran": {"lib/thing.py": ["Box.big"]}, "got": got},
                        test_der={"ran": {"lib/thing.py": ["derived"]}, "got": got},
                        test_user={"ran": {"lib/user.py": ["third"]}, "got": got + ["lib/user.py"]},
                        test_got={"got": got})

    def test_a_function_changed_names_who_ran_it(self):
        who, r = self.ask(self.python_map(), "lib/thing.py", LIB.replace("return OTHER", "return OTHER + 1"))
        self.assertEqual(who, {"test_two"})
        self.assertEqual(r["unknown"], [])

    def test_a_function_inside_another_is_the_outer_ones(self):
        who, _r = self.ask(self.python_map(), "lib/thing.py", LIB.replace("return self.SIZE", "return -self.SIZE"))
        self.assertEqual(who, {"test_box"})

    def test_a_comment_or_a_docstring_changed_names_nobody_and_is_no_unknown(self):
        who, r = self.ask(self.python_map(), "lib/thing.py", LIB.replace("Says one.", "Says 1.") + "# more\n")
        self.assertEqual((who, r["unknown"], r["quiet"]), (set(), [], ["lib/thing.py"]))

    def test_a_table_changed_names_who_ran_what_uses_it_through_another_name_too(self):
        who, _r = self.ask(self.python_map(), "lib/thing.py", LIB.replace('{"a": 1}', '{"a": 2}'))
        self.assertEqual(who, {"test_one", "test_der"})

    def test_a_name_changed_names_who_uses_it_in_another_file(self):
        who, _r = self.ask(self.python_map(), "lib/thing.py", LIB.replace("OTHER = 5", "OTHER = 6"))
        self.assertEqual(who, {"test_two", "test_user"})

    def test_a_class_name_changed(self):
        who, _r = self.ask(self.python_map(), "lib/thing.py", LIB.replace("SIZE = 3", "SIZE = 4"))
        self.assertEqual(who, {"test_box"})

    def test_another_statement_at_the_top_names_who_imported_it(self):
        who, _r = self.ask(self.python_map(), "lib/thing.py", LIB + "print(1)\n")
        self.assertEqual(who, {"test_one", "test_two", "test_box", "test_der", "test_user", "test_got"})

    def test_a_function_nobody_ran_is_said(self):
        m = self.map(test_two={"ran": {"lib/thing.py": ["two"]}, "got": ["lib/thing.py"]})
        who, r = self.ask(m, "lib/thing.py", LIB.replace('return TABLE["a"]', "return 9"))
        self.assertEqual((who, r["nobody"]), (set(), {"lib/thing.py": ["one()"]}))

    # ------------------------------------------------ the rest

    def test_a_script_changed_names_who_opened_it(self):
        who, r = self.ask(self.map(test_a={"read": ["lib/page.js"]}, test_b={"read": ["lib/data/x.json"]}),
                          "lib/page.js", "2")
        self.assertEqual((who, r["unknown"]), ({"test_a"}, []))

    PAGE = """(function () {
  var N = 1;
  // a word
  function draw(x) {
    x.forEach(function (e) {
      e.go();
    });
  }
  function other() { return N; }
  draw([]);
})();
"""

    def pages(self):
        """What two pages ran, as Chromium says it (tests/reachsite/playwright.mjs): one drew, one did not; a third suite
        opened the script and its page was not seen, and a fourth reads its text itself."""
        self.write("lib/page.js", self.PAGE)
        self.base = self.commit()
        at = {}
        for name, start in (("", "(function () {"), ("draw", "function draw"), ("in", "function (e)"), ("other", "function other")):
            s = self.PAGE.index("function", self.PAGE.index(start))
            d = 0
            for k in range(self.PAGE.index("{", s), len(self.PAGE)):
                d += {"{": 1, "}": -1}.get(self.PAGE[k], 0)
                if not d:
                    break
            at[name] = [s, k + 1]
        lists = {}
        for who, ran in (("draws", {"", "draw", "in"}), ("opens", {"", "other"}), ("unseen", None), ("reads", {"", "draw"})):
            out = self.top / who
            out.mkdir()
            (out / "1").write_text("read lib/page.js\tlib/serve.py:send\n", encoding="utf-8")
            if ran is not None:
                (out / "js-1.jsonl").write_text(json.dumps({"path": "/a/lib/page.js", "length": len(self.PAGE), "fns": [
                    [0, len(self.PAGE), 1, ""]] + [[*at[n], int(n in ran), n] for n in at]}) + "\n", encoding="utf-8")
            if who == "reads":
                (out / "deno.jsonl").write_text(json.dumps({"permission": "read", "value": "lib/page.js"}) + "\n", encoding="utf-8")
            lists["tests/%s.mjs" % who] = reach.fold(out, self.root)
        self.assertNotIn("js", lists["tests/reads.mjs"])
        m = reach.make([{"side": "browser", "commit": self.base, "setup": "bare", "started": "s", "items": lists}])
        return reach.load(reach.save(m, self.top / "map.gz"))

    def who_of(self, m, old, new):
        self.write("lib/page.js", self.PAGE.replace(old, new))
        self.commit()
        r = reach.reach(m, self.root, self.base, "HEAD")
        return {n[6:-4] for n in r["who"]}, r

    def test_a_scripts_function_changed_names_whose_page_ran_it_and_who_was_not_seen(self):
        m, always = self.pages(), {"unseen", "reads"}
        for old, new, who in (("e.go()", "e.went()", {"draws"}), ("x.forEach", "y.forEach", {"draws"}),
                              ("return N;", "return N + 1;", {"opens"}), ("var N = 1", "var N = 2", {"draws", "opens"}),
                              ("  draw([]);", "  draw([1]);", {"draws", "opens"}),
                              ("    });\n", "    });\n    x.push(1);\n", {"draws"})):
            with self.subTest(new):
                got, r = self.who_of(m, old, new)
                self.assertEqual((got, r["unknown"]), (who | always, []))

    def test_a_scripts_comment_or_a_new_function_names_only_who_was_not_seen(self):
        m = self.pages()
        for old, new in (("// a word", "// another"),
                         ("  draw([]);", "  /* new */\n  function third() {\n    return 3;\n  }\n  draw([]);")):
            with self.subTest(new):
                self.assertEqual(self.who_of(m, old, new)[0], {"unseen", "reads"})

    def test_a_script_that_moved_since_the_map_was_made_is_followed(self):
        m = self.pages()
        self.PAGE = self.PAGE.replace("  // a word", "  var M = 2;\n  var O = 3;\n  // a word")
        self.write("lib/page.js", self.PAGE)
        self.base = self.commit()
        self.assertEqual(self.who_of(m, "return N;", "return M;")[0], {"opens", "unseen", "reads"})

    def test_a_commit_of_the_map_that_is_gone_goes_by_who_opened_the_script(self):
        m = self.pages()
        m["js"]["lib/page.js"] = {"0" * 40: v for v in m["js"]["lib/page.js"].values()}
        self.assertEqual(self.who_of(m, "e.go()", "e.went()")[0], {"draws", "opens", "unseen", "reads"})

    def test_a_file_nobody_is_known_to_read_is_said_and_the_gate_is_part_of_the_answer(self):
        who, r = self.ask(self.map(test_b={"read": ["lib/data/x.json"]}), "lib/page.js", "2")
        self.assertEqual((who, r["unknown"]), (set(), [("lib/page.js", "no test is known to read it")]))
        self.assertIn("python3 tests/run.py --tier gate --jobs 8", reach.commands(who, True))

    def test_a_new_data_file_names_who_listed_its_folder(self):
        who, r = self.ask(self.map(test_b={"list": ["lib/data"]}), "lib/data/y.json", "{}")
        self.assertEqual((who, r["unknown"]), ({"test_b"}, []))

    def test_a_file_gone_names_who_read_it(self):
        (self.root / "lib/data/x.json").unlink()
        who, r = self.ask(self.map(test_b={"read": ["lib/data/x.json"]}))
        self.assertEqual((who, r["unknown"]), ({"test_b"}, []))

    def test_a_test_changed_names_itself_and_a_new_one_is_said(self):
        self.write("tests/test_a.py", "import thing  # noqa\nX = 1\n")
        who, r = self.ask(self.map(test_a={}), "tests/test_new.py", "")
        self.assertLessEqual({"test_new"}, who)
        self.assertEqual([p for p, _w in r["unknown"] if "new" in p], ["tests/test_new.py"])

    def test_a_shared_module_of_the_suites_names_every_suite_that_imports_it(self):
        self.write("tests/lib/check.mjs", "export const c = 1;\n")
        self.write("tests/half.mjs", "// Not a suite\nimport {c} from './lib/check.mjs';\nexport const h = c;\n")
        self.write("tests/s1.mjs", "import {h} from './half.mjs';\n")
        self.write("tests/s2.mjs", "\n")
        self.assertEqual(reach.importers(self.root, "lib/check.mjs"), {"half.mjs", "s1.mjs"})

    # ------------------------------------------------ the map

    def test_two_set_ups_are_joined_and_a_run_of_some_keeps_the_others(self):
        one = {"ran": {"lib/a.py": ["f"]}, "got": ["lib/a.py"], "read": [], "list": []}
        two = {"ran": {"lib/a.py": ["g"]}, "got": ["lib/a.py"], "read": ["d"], "list": []}
        doc = {"side": "py", "commit": "1", "setup": "bare", "started": ""}
        m = reach.make([{**doc, "items": {"tests/x.py": one, "tests/y.py": one}},
                        {**doc, "setup": "full", "items": {"tests/x.py": two}}])
        m = reach.load(reach.save(m, self.top / "m.gz"))
        self.assertEqual({f: set(w) for f, w in m["files"]["lib/a.py"]["ran"].items()},
                         {"f": {"tests/x.py", "tests/y.py"}, "g": {"tests/x.py"}})
        later = reach.make([{**doc, "commit": "2", "items": {"tests/x.py": {**one, "ran": {"lib/a.py": ["h"]}}}}], m)
        self.assertEqual({f: set(w) for f, w in later["files"]["lib/a.py"]["ran"].items()},
                         {"f": {"tests/y.py"}, "h": {"tests/x.py"}})
        self.assertEqual(later["files"].get("d", {"read": set()})["read"], set())
        self.assertEqual([(r["setup"], r["commit"]) for r in later["runs"]], [("bare", "2"), ("full", "1")])

    def test_what_git_does_not_know_is_not_kept(self):
        m = reach.make([{"side": "py", "commit": "gone", "setup": None, "started": "", "items": {"tests/test_a.py": {
            "ran": {}, "got": [], "read": ["VERSION", "file:/home/somebody/x.js", "a-note-1"], "list": ["tests", "store"]}}}])
        got = reach.only_known(m, Path(reach.ROOT))
        self.assertEqual(sorted(got["files"]), ["VERSION", "tests"])

    def test_two_set_ups_differ_where_an_item_ran_something_else(self):
        same = {"ran": {"lib/a.py": ["f"]}, "got": [], "read": ["lib/x.js"], "list": ["dict"]}
        more = {**same, "ran": {"lib/a.py": ["f", "g"]}}
        tests = {**same, "ran": {**same["ran"], "tests/t.py": ["h"]}}
        got = reach.differ({"items": {"s": same, "d": same, "t": same, "one": same}},
                           {"items": {"s": {**same, "list": []}, "d": more, "t": tests}})
        self.assertEqual(got, {"d": ["lib/a.py: g()"], "one": ["in one run only"]})

    def test_the_commands_name_the_script_apart(self):
        self.assertEqual(reach.commands({"tests/smoke.py", "tests/test_a.py", "tests/s1.mjs"}, False),
                         ["python3 tests/run.py --tier full --jobs 8 --script tests/smoke.py test_a",
                          "python3 tests/run_browser.py --tier full --only s1"])

    # ------------------------------------------------ the recorder

    def test_a_python_and_the_program_it_starts_write_what_they_ran_and_opened(self):
        out = self.top / "out"
        env = {**os.environ, **reach.env(out, self.root, {"PYTHONPATH": ""})}
        code = ("import subprocess, sys, os\nsys.path.insert(0, 'lib')\nimport thing\nthing.Box().big()\nthing.one()\n"
                "open('lib/page.js').read()\nos.listdir('lib/data')\nopen('made.txt', 'w').close()\n"
                "if len(sys.argv) < 2:\n    subprocess.run([sys.executable, '-c', 'import sys; sys.path.insert(0, \"lib\"); "
                "import user; user.third()'], check=True)\n")
        subprocess.run([sys.executable, "-c", code], cwd=self.root, env=env, check=True)
        got = reach.fold(out, self.root)
        self.assertEqual(got["ran"], {"lib/thing.py": ["Box.big", "one"], "lib/user.py": ["third"]})
        self.assertEqual(got["got"], ["lib/thing.py", "lib/user.py"])
        self.assertEqual((got["read"], got["list"]), (["lib/page.js"], ["lib/data"]))

    def test_the_sandbox_stays_first_on_the_path(self):
        site = str(Path(reach.__file__).parent / "sandboxsite")
        env = reach.env(self.top / "o", self.root, {"PYTHONPATH": os.pathsep.join([site, "/x"])})
        self.assertEqual(env["PYTHONPATH"].split(os.pathsep), [site, str(reach.SITE), "/x"])

    def test_more_than_a_lane_runs_is_said_and_the_gate_named_in_its_place(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, d)
        kept = d / "browser-bare.json"
        kept.write_text(json.dumps({"items": [{"name": "tests/a.mjs", "seconds": 1800}, {"name": "tests/b.mjs", "seconds": 1801}]}))
        self.assertEqual(reach.own_minutes(["tests/a.mjs", "tests/new.mjs"], kept), 30)
        self.assertIsNone(reach.own_minutes(["tests/a.mjs"], d / "none.json"))
        said = lambda own, *more: self.said(own, *more)
        few, many = said(59), said(61)
        self.assertNotIn("MORE THAN A LANE RUNS", few)
        self.assertIn("--only lookup_pages", few)
        self.assertIn("MORE THAN A LANE RUNS", many)
        self.assertNotIn("--only lookup_pages", many)
        self.assertIn("run_browser.py --tier gate", many)
        self.assertIn("--only lookup_pages", said(61, "--all"))

    def said(self, own, *more):
        """What the command prints for a change one Python module and one browser suite read, which take `own` minutes."""
        got = {"who": {"tests/test_lookup.py": {"x"}, "tests/lookup_pages.mjs": {"x"}}, "unknown": [], "nobody": {}, "quiet": []}
        out = io.StringIO()
        with contextlib.redirect_stdout(out), unittest.mock.patch.multiple(
                reach, load=lambda _p: {"names": list(got["who"]), "runs": []}, reach=lambda *a: got, changes=lambda *a: [],
                own_minutes=lambda _s: own):
            root = Path(tempfile.mkdtemp())
            self.addCleanup(__import__("shutil").rmtree, root)
            (root / "tests").mkdir()
            for n in got["who"]:
                (root / n).write_text("")
            self.assertEqual(reach.main(["base", "--root", str(root), *more]), 0)
        return out.getvalue()

    def test_no_map_is_said_and_exits_2(self):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(reach.main(["HEAD~1", "--map", str(self.top / "none.gz")]), 2)
        self.assertIn("no map", said.getvalue())


if __name__ == "__main__":
    unittest.main()
