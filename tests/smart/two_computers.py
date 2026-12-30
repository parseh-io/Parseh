# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TESTS OF tests/smart/two/, run: one file a process.  Internal: under tests/, which no release carries.

    python3 tests/smart/two_computers.py NAME [Class.method ...]     NAME: a file of tests/smart/two/, without .py
    -> its last line: {"checks": [{"name", "ok", "seen", "seconds"}], "skipped": [why]}
"""
import importlib
import json
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import door

door.paths()
from cases import Said


SKIPPED = []                        # what this computer cannot be asked: said, never red


class Timed(Said):
    def addSkip(self, test, reason):
        SKIPPED.append(reason)
        self.skipped_names = getattr(self, "skipped_names", set()) | {getattr(test, "_testMethodName", "")}

    def startTest(self, test):
        super().startTest(test)
        self.at = time.time()

    def stopTest(self, test):
        self.took = getattr(self, "took", {})
        self.took[test._testMethodName] = round(time.time() - self.at, 1)
        super().stopTest(test)


def main(name, only=()):
    module, out = importlib.import_module("two." + name), []
    load = unittest.defaultTestLoader
    load.suiteClass = unittest.TestSuite
    for c in [v for v in vars(module).values() if isinstance(v, type) and issubclass(v, unittest.TestCase) and v.__module__ == module.__name__]:
        names = [n for n in load.getTestCaseNames(c) if not only or c.__name__ + "." + n in only]
        got = Timed()
        unittest.TestSuite(map(c, names)).run(got)
        for n in [n for n in names if n not in getattr(got, "skipped_names", ())]:
            out.append({"name": "%s, %s: %s" % (name, c.__name__, n[5:].replace("_", " ")), "ok": n not in got.wrong and n in getattr(got, "took", {}), "seen": got.wrong.get(n) or "it did not run",
                        "seconds": getattr(got, "took", {}).get(n)})
        out += [{"name": "%s, %s" % (name, w), "ok": False, "seen": s} for w, s in got.wrong.items() if w not in names]
    print("\n" + json.dumps({"checks": out, "skipped": SKIPPED}, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
