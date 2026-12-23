# SPDX-License-Identifier: GPL-3.0-or-later
"""One module of the unit tests, in a process of its own (a0.8.7, the tests reworked, P2): what tests/run.py starts.

    runone.py MODULE.py --tier T --module-tier MT [--parts P ...] --result FILE

The module is imported as unittest's discovery would (its folder and the checkout on sys.path), inside the sandbox
the runner made (PARSEH_SANDBOX); the tests of a tier the run does not take are left out and named; the result
(counts, every skip with its reason, the tests left out) is written as JSON.  Exit 0 everything ran and passed, 1 red, 77 any check skipped.
"""
import argparse
import importlib.util
import json
import os
import sys
import traceback
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _flat(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            yield from _flat(t)
        else:
            yield t


def _short(test, module):
    tid = test.id() if hasattr(test, "id") else str(test)
    if tid.startswith(module + "."):
        tid = tid[len(module) + 1:]
    return tid


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("module")
    ap.add_argument("--tier", default="full")
    ap.add_argument("--module-tier", default="full")
    ap.add_argument("--parts", nargs="*", default=[])
    ap.add_argument("--result", required=True)
    a = ap.parse_args(argv)
    path = Path(a.module).resolve()
    name = path.stem
    for p in (str(Path.cwd()), str(HERE), str(path.parent)):
        if p in sys.path:
            sys.path.remove(p)
        sys.path.insert(0, p)
    import sandbox
    import tiers
    sandbox.ensure()
    out = {"module": str(path), "counts": {"run": 0, "failures": 0, "errors": 0, "skipped": 0}, "skips": [],
           "left_out": [], "import_error": None}

    def done(code):
        Path(a.result).write_text(json.dumps(out), encoding="utf-8")
        sys.stdout.flush()
        sys.stderr.flush()
        return code

    try:
        spec = importlib.util.spec_from_file_location(name, str(path))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    except unittest.SkipTest as e:
        out["skips"] = [{"test": None, "reason": str(e) or "skipped whole, no reason given"}]
        print("module skipped whole: %s" % e, file=sys.stderr)
        return done(77)
    except BaseException as e:
        traceback.print_exc()
        out["import_error"] = "%s: %s" % (type(e).__name__, e)
        out["counts"]["errors"] = 1
        return done(1)

    takes = tiers.runs(a.tier)
    default = (a.module_tier, tuple(a.parts))
    keep = unittest.TestSuite()
    for t in _flat(unittest.defaultTestLoader.loadTestsFromModule(mod)):
        if isinstance(t, unittest.TestCase) and tiers.of_test(t, default)[0] not in takes:
            out["left_out"].append(_short(t, name))
        else:
            keep.addTest(t)
    r = unittest.TextTestRunner(stream=sys.stderr, verbosity=2).run(keep)
    out["counts"] = {"run": r.testsRun, "failures": len(r.failures) + len(r.unexpectedSuccesses),
                     "errors": len(r.errors), "skipped": len(r.skipped)}
    out["skips"] = [{"test": _short(t, name), "reason": str(why) or "no reason given"} for t, why in r.skipped]
    if r.failures or r.errors or r.unexpectedSuccesses:
        return done(1)
    skipped_tests = sum(1 for t, _ in r.skipped if isinstance(t, unittest.TestCase))
    out["passed"] = r.testsRun - skipped_tests            # a class skipped in its set-up counts no test
    if out["passed"] <= 0 and not out["skips"]:
        out["skips"] = [{"test": None, "reason": "no test of this module is of the tiers %s" % ", ".join(sorted(takes))}]
    return done(77 if out["skips"] else 0)                # any skip: never green


if __name__ == "__main__":
    sys.exit(main())
