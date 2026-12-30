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
    # one that was read from its file and is not in sys.modules: serve.studio, the studio's own server, behind what stands in for it
    # until it is asked for (lib/lazymod.py)
    serve = sys.modules.get("serve")
    if serve is not None and file == "markdown/app/server.py":
        return serve.studio._get()
    return None


def short():
    """A fault can make a loop without an end: 20 seconds of the processor, and the process is ended.  Or a thread that
    waits for ever, which costs the processor nothing: the clock says so after 6 seconds in place of 30."""
    import resource
    import clock
    clock.STOP = 6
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
        told = given(m, file)
        exec(compile(text, str(ROOT / file), "exec"), m.__dict__)
        m.__dict__.update(told)


def given(m, file):
    """What another file has set in the module since it was read (a mount's path, a folder): plain values that are not
    what the file itself gives them.  Reading the file again must not take them away."""
    own = {k: v for k, v in m.__dict__.items() if k.startswith("__")}
    exec(compile((ROOT / file).read_text(encoding="utf-8"), str(ROOT / file), "exec"), own)
    plain = (str, int, float, bool, bytes, Path, type(None))
    return {k: v for k, v in m.__dict__.items()
            if not k.startswith("__") and isinstance(v, plain) and k in own and isinstance(own[k], plain) and own[k] != v}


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
