# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT EACH TEST REACHES, WRITTEN DOWN WHILE IT RUNS (a0.8.8, T3; tests/reach.py reads it).

On PYTHONPATH of everything a module or a suite starts, when a run records (tests/run.py and tests/run_browser.py,
`--reach`): every Python started there -- the module, its server, the programs that server starts -- writes, once each,
into a file of its own in PARSEH_REACH_OUT:

    ran <file>\t<function>       a function of the checkout that was called (its class before it; a function inside
                                 another is the outer one's), by sys.monitoring, which costs one call a function
    got <file>\t                 a module that was imported
    read <file>\t<by>            a file of the checkout that was opened: the pages, scripts and data a server served;
                                 by: the function of the checkout that opened it (<file>:<function>)
    list <folder>\t<by>          a folder whose names were asked for

Paths are from PARSEH_REACH_ROOT (the copy the suite runs in), links followed.  A Python started with -I or -E, or one
older than 3.12 (no sys.monitoring), writes less or nothing: the map is evidence of what was seen, never a proof that
nothing else was.  Then the sitecustomize this one hides is run, as tests/sandboxsite does.
"""
import os
import sys


def _start(out, root):
    root = os.path.realpath(root) + os.sep
    state = {"fd": None, "pid": 0}
    seen, where = set(), {}
    real, isdir = os.path.realpath, os.path.isdir

    def put(kind, path, name=""):
        key = (kind, path, name)
        if key in seen:
            return
        seen.add(key)
        if state["pid"] != os.getpid():                 # the first line, or a child made by fork: a file of its own
            state["pid"] = os.getpid()
            state["fd"] = os.open(os.path.join(out, "%d-%x" % (os.getpid(), id(state))),
                                  os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        os.write(state["fd"], ("%s %s\t%s\n" % (kind, path, name)).encode("utf-8", "replace"))

    def of(path):
        """The path from the root, or '' for one outside it."""
        got = where.get(path)
        if got is None:
            p = real(path)
            got = where[path] = p[len(root):] if p.startswith(root) else ""
        return got

    def ran(code, _offset):
        path = of(code.co_filename) if code.co_filename[:1] != "<" else ""
        if path:
            name = code.co_qualname.split(".<locals>")[0]
            if name != "<module>" and ("<" in name or not code.co_flags & 1):
                return mon.DISABLE                      # a class's body or a table's own comprehension: the import's
            put("got" if name == "<module>" else "ran", path, "" if name == "<module>" else name)
        return mon.DISABLE

    busy = []

    def asked(event, args):
        if event not in ("open", "os.listdir", "os.scandir") or busy:
            return
        busy.append(1)
        try:
            path = args[0] if args else None
            if event != "open" and path is None:
                path = "."
            if isinstance(path, bytes):
                path = os.fsdecode(path)
            if not isinstance(path, str) or path.endswith(".pyc"):
                return
            if event == "open":
                mode, flags = args[1], args[2]
                if (isinstance(mode, str) and mode[:1] in "wax") or \
                        (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_CREAT)):
                    return
                if mode is None and path.endswith(".py"):
                    return                              # an import, not a reading: "got" says it
            rel = of(path) or ("." if real(path) + os.sep == root else "")
            if not rel:
                return
            f = sys._getframe(1)
            if f.f_code.co_filename.startswith("<frozen importlib"):
                return                                  # an import, or its look through the folder
            for _n in range(12):
                if f is None:
                    break
                if f.f_code.co_filename[:1] != "<" and of(f.f_code.co_filename):
                    put("list" if event != "open" else "read", rel,
                        "%s:%s" % (of(f.f_code.co_filename), f.f_code.co_qualname.split(".<locals>")[0]))
                    return
                f = f.f_back
            put("list" if event != "open" else "read", rel)
        except Exception:                               # noqa: BLE001  never the test's failure
            pass
        finally:
            busy.pop()

    mon = getattr(sys, "monitoring", None)
    if mon is not None:
        try:
            mon.use_tool_id(4, "parseh-reach")
            mon.register_callback(4, mon.events.PY_START, ran)
            mon.set_events(4, mon.events.PY_START)
        except ValueError:                              # the id is somebody else's in this process
            pass
    sys.addaudithook(asked)


if os.environ.get("PARSEH_REACH_OUT") and os.environ.get("PARSEH_REACH_ROOT"):
    try:
        _start(os.environ["PARSEH_REACH_OUT"], os.environ["PARSEH_REACH_ROOT"])
    except Exception as e:                              # noqa: BLE001
        sys.stderr.write("tests/reachsite: nothing is recorded: %s\n" % e)


def _hand_on():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in sys.path:
        if p and os.path.abspath(p) != here and os.path.basename(os.path.abspath(p)) != "sandboxsite":
            f = os.path.join(p, "sitecustomize.py")
            if os.path.isfile(f):
                import runpy
                runpy.run_path(f, run_name="sitecustomize")
                return


_hand_on()
