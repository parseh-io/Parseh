# SPDX-License-Identifier: GPL-3.0-or-later
"""tests/paths.py, the tests' sys.path in one place: its folders hold no module of the same name twice, and no test
module edits sys.path at its top level with one of them again (P5: the modules' own edits were removed)."""
import ast
import glob
import os
import unittest

import paths

ROOT = paths.ROOT


def top_level_edits(path):
    """[(line, the folder's text)] of a module's top-level sys.path edits (insert, append, a slice)."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    out = []
    for node in tree.body:
        for n in ast.walk(node) if isinstance(node, (ast.For, ast.If, ast.Expr, ast.Assign)) else ():
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
                break
            call = isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("insert", "append")
            sl = isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Subscript)
            target = n.func.value if call else (n.targets[0].value if sl else None)
            if (isinstance(target, ast.Attribute) and target.attr == "path" and isinstance(target.value, ast.Name)
                    and target.value.id == "sys"):
                out.append((n.lineno, ast.unparse(n)))
    return out


# A FOLDER OF ITS OWN: a module that imports from a folder not in tests/paths.py's list keeps its own line for it,
# and says which here.  Every other top-level edit is one tests/paths.py makes.
OWN_FOLDERS = {
    "test_html_guide.py": "GUIDE",              # html-guide/ (engine)
    "test_guide_published.py": "GUIDE",         # html-guide/
    "test_project.py": "html-guide",            # html-guide/build.py, imported in a method
    "test_licences.py": "html-guide",
    "test_browser_lint.py": "HERE / 'lib'",     # tests/lib/ (browserlint.py, the browser lane's), not the product's lib
    "test_harness_stores.py": "TESTS / 'lib'",  # tests/lib/ (stores.py, the list of the product's stores)
    "test_sync_end_to_end.py": "'smart'",       # tests/smart/ (two/...): a name kept for the suites that borrow from it
    "test_sync_jobs_end_to_end.py": "'smart'",
    "test_sync_pairing.py": "'smart'",
}


class TheTestsPath(unittest.TestCase):
    def test_no_two_folders_hold_a_module_of_the_same_name(self):
        seen = {}
        for folder in paths.folders():
            for p in glob.glob(os.path.join(folder, "*.py")):
                seen.setdefault(os.path.basename(p), []).append(os.path.relpath(folder, ROOT))
        twice = {k: v for k, v in seen.items() if len(v) > 1}
        self.assertEqual(twice, {}, "a module name in two of tests/paths.py's folders: their order would decide")

    def test_put_puts_every_folder_first_once(self):
        import sys
        before = list(sys.path)
        try:
            sys.path.append(paths.folders()[1])
            paths.put()
            want = paths.folders()
            self.assertEqual(sys.path[:len(want)], want)
            self.assertEqual(sum(1 for p in sys.path if os.path.abspath(p or ".") in want), len(want))
        finally:
            sys.path[:] = before

    def test_no_module_edits_the_path_with_a_folder_of_the_list(self):
        names = [f.replace("/", " / ").split(" / ")[-1] for f in paths.FOLDERS if f != "."]
        bad = []
        for p in sorted(glob.glob(os.path.join(paths.TESTS, "test_*.py"))):
            for line, text in top_level_edits(p):
                own = OWN_FOLDERS.get(os.path.basename(p))
                if own and own in text:                     # a folder of its own, named above
                    continue
                bad.append("%s:%d %s" % (os.path.basename(p), line, text[:100]))
        self.assertEqual(bad, [], "a test module sets the path tests/paths.py sets (%s)" % ", ".join(names))


if __name__ == "__main__":
    unittest.main()
