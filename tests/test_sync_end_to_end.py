# SPDX-License-Identifier: GPL-3.0-or-later
"""Asking an install: tests/smart/two/exchange.py now, run by tests/smart/journey/sync-together.mjs (a0.8.8).
Here for the suites not converted yet, which take its helpers from this name; it goes with the last of them."""
import os
import sys

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "smart"))
from two.exchange import ask, edit_doc, make_doc, rules, sources, text, unit_of, until  # noqa: E402,F401
