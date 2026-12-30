# SPDX-License-Identifier: GPL-3.0-or-later
"""The Anki decks, there and back: one fixture deck a language, exported as a package, brought in again, and the store's layout.
(The old sweep's section: tests/smart/whole.py; the round trip itself is tests/fixtures/anki/roundtrip.py, a tool of its own.)"""
import os
import sys

import whole as W
from fn import test


@test("the Anki decks, there and back")
def _(t):
    W.use(t)
    rc, out = W.run([sys.executable, os.path.join(W.FIX, "anki", "roundtrip.py")], cwd=W.ROOT)
    W.check(rc == 0 and out.rstrip().endswith("all good"), "anki round trip (one fixture deck per language, and the store's layout)", out)
