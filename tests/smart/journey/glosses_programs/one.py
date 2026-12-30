# SPDX-License-Identifier: GPL-3.0-or-later
"""One of these modules, its classes of unittest's as they stand, in this process: started by journey/glosses-programs.mjs.
Internal: under tests/, which no release carries.

    python3 one.py MODULE FOLDER     -> its last line: {"checks": [{"name", "ok", "seen"}], "skipped": ["what: why"]}
"""
import importlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


class Said(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.checks, self.wrong = [], {}

    def stopTest(self, test):
        super().stopTest(test)
        if not any(test is s for s, _why in self.skipped):
            wrong = self.wrong.get(test.id())
            self.checks.append({"name": name(test), "ok": wrong is None, "seen": wrong})

    def _bad(self, test, err):
        if not isinstance(test, unittest.TestCase):         # a class that could not be set up
            self.checks.append({"name": str(test), "ok": False, "seen": self._exc_info_to_string(err, test)[-900:]})
            return
        self.wrong.setdefault(test.id(), self._exc_info_to_string(err, test)[-900:])

    addError = addFailure = _bad

    def addSubTest(self, test, _subtest, err):
        if err:
            self._bad(test, err)

    def addUnexpectedSuccess(self, test):
        self.wrong.setdefault(test.id(), "expected to fail, and did not")


def name(test):
    return test._testMethodName[5:].replace("_", " ")


def main(module, folder):
    sys.path[:0] = [str(HERE), str(ROOT / "tests" / "smart"), str(ROOT), str(ROOT / "lib"), str(ROOT / "tests")]
    import door
    door.paths()
    os.environ["TMPDIR"] = tempfile.tempdir = folder
    os.chdir(ROOT)
    store = os.environ.get("PARSEH_TEST_STORE", "").split(os.pathsep)[0]
    if store:                                               # (the kept analyzers, where run.py was told of them)
        import getanalysis
        getanalysis.FOLDER = os.path.join(store, "analysis")
    got = Said()
    unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(module)).run(got)
    print("\n" + json.dumps({"checks": got.checks, "skipped": ["%s: %s" % (name(t), why) for t, why in got.skipped]}), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
