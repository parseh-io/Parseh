#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Two computers paired, for tests/shelf_after_sync.mjs (a0.8.5): A holds tests/app_device.py's seeded shelf (books,
a video, exercise decks, studio documents), B starts empty; both are tests/sync_harness.py's whole install, over
TLS, in their own trees under <tmp> (every store there, the Books page there too: never the checkout's).

    python3 tests/shelf_pair.py <tmp>

Prints one line, READY {"A": {"port", "tree"}, "B": {...}, "a_name", "b_name"}, once they are paired; stops both
when its standard input closes (the suite ends, or dies).
"""
import contextlib
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import paths; paths.put()  # noqa: E401,E702  (lib/ as for every test: tests/paths.py)
from test_sync_pairing import Install  # noqa: E402


def main(base):
    os.makedirs(base, exist_ok=True)
    import app_device
    with contextlib.redirect_stdout(io.StringIO()):
        app_device.build(os.path.join(base, "A"), "seeded")
        app_device.build(os.path.join(base, "B"), "empty")
    A, B = Install(base, "A"), Install(base, "B")
    try:
        A.wait()
        B.wait()
        st, offer = A.dev("pair-start")
        assert st == 200, offer
        st, out = B.dev("pair-enter", {"code": offer["said"], "address": "127.0.0.1:%d" % A.port,
                                       "fingerprint": offer["fingerprint"]})
        assert st == 200, out
        names = (B.dev("state")[1]["partners"][0]["name"], A.dev("state")[1]["partners"][0]["name"])
        print("READY " + json.dumps({"A": {"port": A.port, "tree": A.tree}, "B": {"port": B.port, "tree": B.tree},
                                     "a_name": names[0], "b_name": names[1]}), flush=True)
        sys.stdin.read()
    finally:
        A.stop()
        B.stop()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
