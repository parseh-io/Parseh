# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TESTS' sys.path, SET IN ONE PLACE (a0.8.7, the tests reworked, P1/P5).

A test module edits no sys.path of its own: the folders below are put first, once, by
    tests/sandboxsite/sitecustomize.py   every Python the runner starts (tests/run.py), the programs a test starts too
    tests/__init__.py                    python3 -m unittest tests.test_x, from the checkout
No two of these folders hold a module of the same name (TheTestsPath in test_paths.py holds it), so their order
decides nothing.  A child program a test writes out and runs keeps its own sys.path lines: it is its own program."""
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
FOLDERS = ("tests", "lib", "youtube/lib", "markdown/app", "markdown/exlex", ".")


def folders(root=ROOT):
    return [os.path.normpath(os.path.join(root, f)) for f in FOLDERS]


def put(root=ROOT):
    """Every folder first on sys.path, once (the first listed first)."""
    want = folders(root)
    have = [p for p in sys.path if os.path.abspath(p or ".") not in want]
    sys.path[:] = want + have
