# SPDX-License-Identifier: GPL-3.0-or-later
"""Two installs: tests/smart/two/pairing.py now, run by tests/smart/journey/sync-together.mjs (a0.8.8).
Here for the suites not converted yet, which take its helpers from this name; it goes with the last of them."""
import os
import sys

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "smart"))
from two.pairing import Install, _die_with_parent  # noqa: E402,F401
