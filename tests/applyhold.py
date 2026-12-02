# SPDX-License-Identifier: GPL-3.0-or-later
"""A SYNC'S WRITE HELD, so a suite can kill the server in the middle of it (a0.7.5, P1).  Internal: tests only.

install(tree) wraps lib/syncexchange.py's _apply -- the write of one unit, after its journal
(config/sync/applying.json) is on disk -- with three marker files in <tree>:
    hold-apply       holds the first write of a unit whose id contains its text (empty: any unit): it writes
                     apply-held (the unit's id) and waits until release-apply exists (at most five minutes).
                     The suite kills the server meanwhile: the journal is left, and the next start recovers it.
    recover-delay    seconds the first write AFTER a held one waits before it begins (the start's recovery,
                     made long enough to be seen in /__work); once (recover-delayed says it was).
tests/app_device.py and tests/sync_harness.py install it when SYNC_APPLY_HOLD=1."""
import time
from pathlib import Path


def install(tree):
    import syncexchange
    tree = Path(tree)
    real = syncexchange._apply

    def held(u, info, staged, partner, absent=None):
        hold, mark = tree / "hold-apply", tree / "apply-held"
        if hold.exists() and not mark.exists():
            want = hold.read_text(encoding="utf-8").strip()
            if not want or want in u.id:
                mark.write_text(u.id, encoding="utf-8")
                end = time.monotonic() + 300
                while not (tree / "release-apply").exists() and time.monotonic() < end:
                    time.sleep(0.05)
        elif mark.exists() and (tree / "recover-delay").exists() and not (tree / "recover-delayed").exists():
            (tree / "recover-delayed").write_text(u.id, encoding="utf-8")
            try:
                time.sleep(float((tree / "recover-delay").read_text(encoding="utf-8")))
            except ValueError:
                pass
        return real(u, info, staged, partner, absent)

    syncexchange._apply = held
