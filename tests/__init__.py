# SPDX-License-Identifier: GPL-3.0-or-later
"""python3 -m unittest tests.test_x: the tests' sys.path, set in one place (tests/paths.py)."""
import os as _os
import sys as _sys

_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import paths as _paths  # noqa: E402

_paths.put()
