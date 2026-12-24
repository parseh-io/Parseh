# SPDX-License-Identifier: GPL-3.0-or-later
"""WHERE lib/langs.css IS WRITTEN (a0.8.7, the tests reworked, stage 3).

languages.write_css() wrote os.path.join(HERE, "langs.css"), a path made inside the function, so a harness or the
tests' sandbox could not point it: every run that wrote a shelf page (make_index), reloaded the registry, or started
the server left lib/langs.css in the checkout -- the runner's guard caught it in phase 2a.  It is one module-level
place now, languages.CSS_FILE, beside the code by default (a real install unchanged).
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
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(HERE))
import languages                                               # noqa: E402
import sandbox                                                 # noqa: E402


class ThePlace(unittest.TestCase):
    def test_it_is_beside_the_code_by_default(self):
        # lib/langs.css in a plain run; under the runner the sandbox's lib/, where the hook points it
        self.assertEqual(languages.CSS_FILE, str(sandbox.place("lib/langs.css")))

    def test_a_harness_points_it_and_the_write_follows(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as td:
            where = os.path.join(td, "elsewhere", "langs.css")
            was = languages.CSS_FILE
            languages.CSS_FILE = where
            try:
                self.assertEqual(languages.write_css(), where)
            finally:
                languages.CSS_FILE = was
            with open(where, encoding="utf-8") as f:
                self.assertEqual(f.read(), languages.css())

    def test_under_a_sandbox_nothing_is_written_beside_the_code(self):
        page = ROOT / "lib" / "langs.css"
        was = page.read_bytes() if page.exists() else None
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as td:
            sb = sandbox.make(Path(td) / "root")
            code = textwrap.dedent("""
                import json, sys
                sys.path.insert(0, %r)
                import languages
                print(json.dumps({"css": languages.CSS_FILE, "wrote": languages.write_css()}))
            """ % str(ROOT / "lib"))
            r = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), env=sb.env(dict(os.environ)),
                               capture_output=True, text=True, timeout=300)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            got = json.loads(r.stdout.strip().splitlines()[-1])
            self.assertEqual(got["wrote"], str(sb.root / "lib" / "langs.css"))
            self.assertTrue((sb.root / "lib" / "langs.css").is_file())
        self.assertEqual(page.read_bytes() if page.exists() else None, was, "lib/langs.css in the checkout untouched")


if __name__ == "__main__":
    unittest.main()
