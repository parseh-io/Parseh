#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""tests/sync_harness.py's install, that waits less after a change: 5 s and 2 s of rest after the last write are a person's typing, and no
test types.  What is waited for, and what happens then, is Parseh's own."""
import os
import sys

TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [TESTS, os.path.join(os.path.dirname(TESTS), "lib")]
import sync_harness

if __name__ == "__main__":
    import syncexchange
    import synclog
    syncexchange.CHANGE_DEBOUNCE = 0.4
    synclog.start.__defaults__ = (None, 0.2)
    sync_harness.die_with_parent()
    sync_harness.serve_tree(sys.argv[2], int(sys.argv[3]))
