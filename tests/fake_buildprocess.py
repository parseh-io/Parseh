# SPDX-License-Identifier: GPL-3.0-or-later
"""A STAND-IN FOR THE ANDROID SHELL'S :build PROCESS (a0.7.5 P2, lane A's contract).  Internal: under tests/.

On a device, Chaquopy gives Python a module `java` whose `jclass("io.parseh.app.BuildProcess")` is the shell's
class; its `run(script, argvJson, cwd, timeoutMs)` runs a Parseh tool in a second interpreter in the shell's
`:build` process and answers JSON {returncode, stdout, stderr}.  `install()` puts a module `java` with such a class
into this process, so lib/inproc.py finds it exactly as it would on a device; the run is a second Python here (the
real one, past tests/app_limits.py's refusal, which writes it down as {"build_process": true}), through
tests/toolchild.py so that it builds into the harness's tree.

    install(tree=None, log=None)   the module in place; `tree` -> APPDEV_TOOL_TREE; `log`: a JSON line per run
    CALLS                          every run, in order: {script, argv, cwd, timeout_ms, returncode, seconds}
    FAIL                           set to an exception to make the next runs raise it (a shell whose process died)
"""
import json
import os
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
CALLS = []
FAIL = {"raise": None}
LOG = {"path": None}
_LOCK = threading.Lock()


class BuildProcess(object):
    """What `jclass("io.parseh.app.BuildProcess")` gives: one static method."""

    @staticmethod
    def run(script, argv_json, cwd, timeout_ms):
        if FAIL["raise"] is not None:
            raise FAIL["raise"]
        argv = json.loads(argv_json)
        assert isinstance(argv, list) and all(isinstance(a, str) for a in argv), argv_json
        cmd = [sys.executable, str(HERE / "toolchild.py"), script] + argv
        t = time.time()
        allowed = _allowance()
        with allowed():
            try:
                p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                                   timeout=(timeout_ms / 1000.0) if timeout_ms else None)
                out = {"returncode": p.returncode, "stdout": p.stdout, "stderr": p.stderr}
            except subprocess.TimeoutExpired as e:
                out = {"returncode": -9, "stdout": e.stdout or "", "stderr": "the build process stopped it after "
                       "%d ms" % timeout_ms}
        rec = {"script": script, "argv": argv, "cwd": cwd, "timeout_ms": timeout_ms,
               "returncode": out["returncode"], "seconds": round(time.time() - t, 3)}
        with _LOCK:
            CALLS.append(rec)
            if LOG["path"]:
                with open(LOG["path"], "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec) + "\n")
        return json.dumps(out)


def _allowance():
    """tests/app_limits.py's door for the stand-in, when the limits are in; else nothing."""
    lim = sys.modules.get("app_limits")
    if lim is not None and getattr(lim, "ON", False):
        return lim.build_process
    import contextlib
    return contextlib.nullcontext


def jclass(name):
    if name != "io.parseh.app.BuildProcess":
        raise LookupError("no such class in this stand-in: %s" % name)
    return BuildProcess


def install(tree=None, log=None):
    """`java` with BuildProcess, importable from now on in this process."""
    if tree:
        os.environ["APPDEV_TOOL_TREE"] = str(tree)
    LOG["path"] = log
    mod = types.ModuleType("java")
    mod.jclass = jclass
    mod.__doc__ = "A stand-in for Chaquopy's java module (tests/fake_buildprocess.py)."
    sys.modules["java"] = mod
    import inproc
    inproc._JAVA.clear()
    return mod


def uninstall():
    sys.modules.pop("java", None)
    import inproc
    inproc._JAVA.clear()
