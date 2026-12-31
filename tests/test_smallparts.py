# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SMALL PARTS THEMSELVES (tests/smallparts.py): what the repository keeps of the real dictionaries and models, and what a module that
shows them sees."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

import smallparts

SMALL = smallparts.SMALL


class WhatIsKept(unittest.TestCase):
    def test_nothing_that_may_not_be_excerpted_and_no_place_of_somebody_s_computer(self):
        files = sorted(SMALL.rglob("*.xz"))
        self.assertGreater(len(files), 20)
        self.assertEqual([f.name for f in files if f.name[:-len(".jsonl.xz")] in smallparts.NEVER], [])
        self.assertEqual([f.name for f in files if ".words." in f.name], [], "no pack of words")
        place = re.compile(r"/(?:home|Users)/[a-z][^/\s\"]*/|/run/media/|/dev/shm/|[A-Z]:\\\\Users")
        for name in ("answers.jsonl.xz", "files.jsonl.xz"):
            for line in smallparts._read(SMALL / name):
                self.assertIsNone(place.search(json.dumps(line, ensure_ascii=False)), name)

    def test_each_has_its_source_said(self):
        said = (SMALL / "README.md").read_text(encoding="utf-8")
        for f in sorted((SMALL / "dict").iterdir()):
            code, _, own = f.name[:-len(".jsonl.xz")].partition(".")
            want = "dict/<code>.own.wiktionary" if own == "own.wiktionary" else "dict/%s.%s" % (code, own) if own.startswith(("own.", "sounds.")) else "dict/<code>"
            self.assertIn("`%s`" % want, said)


class WhatIsShown(unittest.TestCase):
    def test_the_kept_entries_and_no_other_and_a_question_never_asked_is_refused(self):
        code = """
import smallparts, subprocess, sys, json, os
smallparts.show()
import lookup, installed
print(json.dumps([sorted(os.listdir(lookup.DICT_DIR)), installed.folder("dict"), bool(lookup.look_up("fa", "کتاب")["words"][0]["hits"]), lookup.look_up("fa", "ژژژقق")["words"][0]["hits"]]))
import analyzer
print(json.dumps(analyzer.analyze("ar", "لم يسألها أحد قط"), default=str))
"""
        with tempfile.TemporaryDirectory() as tmp:
            env = {k: v for k, v in os.environ.items() if not k.startswith(("PARSEH_SANDBOX", "PARSEH_TEST_PREPARED"))}
            r = subprocess.run([sys.executable, "-c", code], cwd=smallparts.ROOT, env=dict(env, TMPDIR=tmp, PYTHONPATH="tests" + os.pathsep + "lib"), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        first, _ = r.stdout.strip().split("\n")[-2:]
        names, folder, book, none = json.loads(first)
        self.assertEqual(names, sorted(f.name.replace(".jsonl.xz", ".db") for f in (SMALL / "dict").iterdir()))
        self.assertNotEqual(os.path.realpath(folder), os.path.realpath(smallparts.ROOT / "dict"), "the computer's own are not looked at")
        self.assertTrue(book)
        self.assertEqual(none, [])
        self.assertIn("no answer kept for analyzerworker.py", r.stderr)


if __name__ == "__main__":
    unittest.main()
