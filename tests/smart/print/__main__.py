# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TESTS OF tests/smart/print/, run: the classes of one file, or some of them, a process.  Internal: under tests/, which no release carries.

    python3 tests/smart/print NAME [Class ...]     NAME: a file of this folder, without .py
    -> its last line: {"checks": [{"name", "ok", "seen"}], "skipped": [why]}      a program that is not on this computer is said, never red
"""
import importlib.util
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[0] = os.path.dirname(HERE)            # and not this folder, whose files have names of Parseh's own
import door

door.paths()
from cases import Said
import latexdraw

NO = "skipped, and a skipped check says nothing: "


def main(name, only=()):
    spec = importlib.util.spec_from_file_location("print_" + name, os.path.join(HERE, name + ".py"))
    module, out, skipped = importlib.util.module_from_spec(spec), [], []
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    for c in [v for v in vars(module).values() if isinstance(v, type) and issubclass(v, unittest.TestCase) and v.__module__ == spec.name]:
        names = unittest.defaultTestLoader.getTestCaseNames(c)
        if not names or only and c.__name__ not in only:
            continue
        got = Said()
        unittest.TestSuite(map(c, names)).run(got)
        # a class skipped whole says so of itself, not of each test
        gone = [w[len(NO):] for n, w in got.wrong.items() if w.startswith(NO)]
        skipped += sorted(set(gone))
        for n, w in got.wrong.items():
            if n not in names and not w.startswith(NO):
                out.append({"name": "%s: %s" % (c.__name__, n), "ok": False, "seen": w})
        for n in names if got.testsRun else ():
            w = got.wrong.get(n, "")
            if not w.startswith(NO):
                out.append({"name": "%s: %s" % (c.__name__, n[5:].replace("_", " ")), "ok": not w, "seen": w})
        if got.testsRun != len(names) and not gone:
            out.append({"name": "%s: all %d of them ran" % (c.__name__, len(names)), "ok": False, "seen": got.testsRun})
    print("\n" + json.dumps({"checks": out, "skipped": skipped}, ensure_ascii=False))


with tempfile.TemporaryDirectory(prefix="parseh-print-") as own:
    latexdraw.DRAWN = own                   # the drawings, and the books of whose they are: never the checkout's
    main(sys.argv[1], sys.argv[2:])
