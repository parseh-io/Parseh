# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SHARED WAIT (a0.8.7, the tests reworked): wait for something to HAPPEN, with a ceiling that only says "it never
happened", never a guess at how fast.

    from wait import until
    t = until(lambda: tasks.get(tid) if (tasks.get(tid) or {}).get("state") == "done" else None, "the job's end")

A test that holds that something happens waits on it here: on a computer under load a deadline of a few seconds
was red where nothing was wrong (test_glossjob: three reds at 30 s at load ~40, green in 69 s).  The ceiling is
CEILING seconds (PARSEH_TEST_CEILING, else 300: the runner's own module ceiling is 900).  A test that holds that
something does NOT happen within a time keeps its own time: that time is what it asserts, and it belongs to the
timing tier when it is about seconds."""
import os
import time

CEILING = float(os.environ.get("PARSEH_TEST_CEILING") or 300)


def until(probe, what, ceiling=None, every=0.02):
    """probe() until it returns something true -> that value; AssertionError naming `what` and the last value at the
    ceiling."""
    end = time.monotonic() + (CEILING if ceiling is None else ceiling)
    last = None
    while True:
        last = probe()
        if last:
            return last
        if time.monotonic() >= end:
            raise AssertionError("%s did not happen within %.0f s (last: %r)" % (what, CEILING if ceiling is None
                                                                                   else ceiling, last))
        time.sleep(every)
