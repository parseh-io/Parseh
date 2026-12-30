# SPDX-License-Identifier: GPL-3.0-or-later
"""PARSEH WITH A FAULT IN IT (prove.py; a0.8.8).  Internal: under tests/, which no release carries.

put(faults): in this process alone, a fork, each file of Python named by a fault ({"file", "from", "to"}) is read again
with the fault in it, into the module that is already there.  The files on disk are never touched.  cover() and covered():
which lines of Parseh's run, for prove.py to put its faults where they can matter."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAN = {}


def module_of(file):
    path = str(ROOT / file)
    for m in list(sys.modules.values()):
        if getattr(m, "__file__", None) == path:
            return m
    return None


def short():
    """A fault can make a loop without an end: 20 seconds of the processor, and the process is ended."""
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))


def put(faults):
    for file in dict.fromkeys(f["file"] for f in faults):
        text = (ROOT / file).read_text(encoding="utf-8")
        for f in faults:
            if f["file"] == file:
                if text.count(f["from"]) != 1:
                    raise ValueError("the fault's text is not once in %s: %s" % (file, f["from"]))
                text = text.replace(f["from"], f["to"])
        m = module_of(file)
        if m is None:
            import importlib
            m = importlib.import_module(Path(file).stem)
        exec(compile(text, str(ROOT / file), "exec"), m.__dict__)


def cover():
    mon, here = sys.monitoring, str(ROOT) + os.sep
    mon.use_tool_id(3, "smart")

    def line(code, n):
        f = code.co_filename
        if f.startswith(here) and os.sep + "tests" + os.sep not in f[len(here) - 1:]:
            RAN.setdefault(f[len(here):], set()).add(n)
        return mon.DISABLE
    mon.register_callback(3, mon.events.LINE, line)
    mon.set_events(3, mon.events.LINE)


def covered():
    return {f: sorted(ns) for f, ns in RAN.items()}
