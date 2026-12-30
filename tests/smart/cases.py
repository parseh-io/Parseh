# SPDX-License-Identifier: GPL-3.0-or-later
"""A CLASS OF unittest's, INSIDE A FUNCTION TEST (a0.8.8): the methods of a class as they stood, each one check, on the door's stores and
under the fork's guard.  Internal: under tests/, which no release carries.

    @test("the shelf on another device")
    def _(t):
        cases(t, ShelfTests)
"""
import tempfile
import unittest


def cases(t, *classes, module=None):
    """`module`: the file's own globals(), for its setUpModule."""
    tempfile.tempdir = str(t.tmp)
    t.door()
    if (module or {}).get("setUpModule"):
        module["setUpModule"]()
    for c in classes:
        names = unittest.defaultTestLoader.getTestCaseNames(c)
        got = Said()
        unittest.TestSuite(map(c, names)).run(got)
        for name in names:
            wrong = got.wrong.get(name)
            t.ok(wrong is None, "%s: %s" % (c.__name__, name[5:].replace("_", " ")), wrong)
        for what, wrong in got.wrong.items():
            if what not in names:
                t.ok(False, "%s: %s" % (c.__name__, what), wrong)
        t.ok(got.testsRun == len(names) and names, "%s: all %d of them ran" % (c.__name__, len(names)), got.testsRun)


class Said(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.wrong = {}

    def _wrong(self, test, err):
        name = getattr(test, "_testMethodName", None) or str(test)
        self.wrong.setdefault(name, self._exc_info_to_string(err, test)[-900:])

    addError = addFailure = _wrong

    def addSubTest(self, test, subtest, err):
        if err:
            self._wrong(test, err)

    def addSkip(self, test, reason):
        self.wrong.setdefault(getattr(test, "_testMethodName", None) or str(test), "skipped, and a skipped check says nothing: " + reason)

    def addUnexpectedSuccess(self, test):
        self.wrong.setdefault(test._testMethodName, "expected to fail, and did not")
