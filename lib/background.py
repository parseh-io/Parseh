# SPDX-License-Identifier: GPL-3.0-or-later
"""WORK IN THE BACKGROUND GIVES WAY TO THE PAGES (a0.7.5 P2, docs/responsive.md).

The server answers every request on a thread of its own (serve.py's ThreadingTCPServer), and long work -- a book
being added, a reader being made, a sync's build, a tidying at the start -- runs on threads of the same process.
On a device with few and slow processors a tap's request then waits behind that work.  Two things help, and every
long worker thread does both:

  * `lower_this_thread()`, first thing, in the app mode only: the thread drops to the lowest priority the system gives (Linux and
    Android name a thread by its own id for this; elsewhere nothing changes), so whatever it does outside the
    interpreter -- reading and writing files, unpacking, hashing -- waits for the pages' threads;
  * `breathe()` between two units of its work (a chapter, a file, a book): the interpreter's lock is let go and
    the system asked to run whoever waits, so a page's request takes its turn there rather than at the next
    forced switch.

Neither makes a worker in this process cheaper: work that is pure Python holds the interpreter's lock while it
runs.  The reader's build therefore runs in a process of its own where it can (lib/inproc.py).
"""

import os
import sys
import threading
import time

LOWEST = 19


def lower_this_thread():
    """This thread alone to the lowest priority -> True when it was lowered.

    In the app mode only (owner, 2026-12-03): on the computer a book's build keeps its normal priority, and so
    does every process a lowered thread would start (a child inherits the thread's priority)."""
    if sys.platform not in ("linux", "android"):
        return False
    try:
        import appmode
        if not appmode.on():
            return False
    except ImportError:
        return False
    try:
        os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), LOWEST)
        return True
    except (AttributeError, OSError):
        return False


def breathe():
    """Between two units of long work: let the interpreter's lock go, and the pages' threads run first."""
    time.sleep(0)


def thread(target, name, *args, **kwargs):
    """A daemon thread that lowers itself before it runs `target(*args, **kwargs)`, started -> the thread."""
    def run():
        lower_this_thread()
        target(*args, **kwargs)
    t = threading.Thread(target=run, name=name, daemon=True)
    t.start()
    return t
