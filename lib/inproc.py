# SPDX-License-Identifier: GPL-3.0-or-later
"""ONE PROCESS (a0.7.1, the app mode): a Parseh tool run without a second Python.

Parseh's own tools -- lib/tex2html.py, lib/make_index.py, lib/timestamp.py,
youtube/lib/merge_parts.py, youtube/lib/check_annotations.py -- are scripts,
and the server runs them as `[sys.executable, script, …]`: a book that makes one
raise fails that one request, not the server.  An app's embedded Python cannot
start another Python.  So every such call goes through `run_python` here:

  * the app mode OFF (lib/appmode.py): `subprocess.run` exactly as before --
    a0.7.0 unchanged, timeout and all;
  * the app mode ON: the script is run in this process (`run_main`) as
    `python script args…` would run it -- `runpy.run_path(..., "__main__")`,
    fresh each time, with `sys.argv` set, the working directory changed to
    `cwd`, its own folder first on `sys.path`, and what it prints captured --
    and the answer is the same `subprocess.CompletedProcess` a caller reads.

What a run in this process has to be careful about, and how it is:

  * sys.argv, the working directory and sys.path are the process's: runs are
    taken one at a time (an RLock, so a tool that runs a tool does not wait
    for itself) and each is put back in a `finally`.  The rest of the server
    never relies on the working directory (serve.py works in absolute paths);
  * stdout and stderr are the process's too: they are replaced once by a
    stream that writes to the capturing run's buffer on the thread that runs
    it and to the real stream on every other thread, so a request served
    meanwhile still logs where it always did;
    `captured` is the same for one of Parseh's own functions that prints
    (lib/bundle.py, lib/languagespage.py).  Nothing in the server may use
    contextlib.redirect_stdout: it takes every thread's words, and puts back
    at its end whatever stream it found, this one or not;
  * `sys.exit(n)` ends the run with n; an exception ends it with 1 and its
    traceback in stderr, as a second Python would have; KeyboardInterrupt
    and the like are not caught;
  * a timeout cannot be enforced on code in this process: it is ignored.

`run_main` is usable on its own (the tests, a caller that wants the
in-process run whatever the mode).

A SECOND PROCESS WHERE THERE IS ONE (a0.7.5 P2, docs/responsive.md).  A tool
run in this process shares the interpreter's lock with every request: a
reader's build of a long book, pure Python, held the pages for seconds.  So in
the app mode `run_python` takes the first of three ways that is there
(`way()`):

  * "java": the Android shell's `:build` process -- a second interpreter in a
    process of its own, the same files and storage -- reached through Chaquopy:
    `jclass("io.parseh.app.BuildProcess").run(script, argvJson, cwd,
    timeoutMs)` -> JSON {returncode, stdout, stderr}, blocking the calling
    thread only.  Shells before build 4 have no such class;
  * "process": a real Python beside this one (the app mode emulated on a
    computer): a subprocess, as with the mode off;
  * "here": this process, as above (an older shell, or a second Python
    refused).

PARSEH_TOOLS=java|process|here (or `FORCE`, for a test) names the way; one
that is not there falls to the next.  A Java call that raises, and a
subprocess the system refuses to start, fall back to this process: the build
is done either way.
"""

import contextlib
import io
import json
import os
import runpy
import subprocess
import sys
import threading
import traceback

import appmode

_LOCK = threading.RLock()
_LOCAL = threading.local()


class _Switch(io.TextIOBase):
    """sys.stdout / sys.stderr while a tool may be running in this process:
    the running thread's buffer when it has one, the real stream otherwise."""

    def __init__(self, which, real):
        super().__init__()
        self._which, self._real = which, real

    def _to(self):
        buf = getattr(_LOCAL, self._which, None)
        return buf if buf is not None else self._real

    def write(self, s):
        to = self._to()
        return len(s) if to is None else to.write(s)    # None: a Python started with no console (Windows)

    def flush(self):
        try:
            self._to().flush()
        except Exception:                               # noqa: BLE001 -- a closed real stream
            pass

    def writable(self):
        return True

    def isatty(self):
        to = self._to()
        return bool(getattr(to, "isatty", lambda: False)())

    def reconfigure(self, *a, **kw):
        to = self._to()
        if to is self._real and hasattr(to, "reconfigure"):
            to.reconfigure(*a, **kw)

    @property
    def encoding(self):
        return getattr(self._real, "encoding", None) or "utf-8"

    @property
    def buffer(self):
        return getattr(self._real, "buffer", None)

    def fileno(self):
        return self._real.fileno()


def _install():
    for which in ("stdout", "stderr"):
        cur = getattr(sys, which)
        if not isinstance(cur, _Switch):
            setattr(sys, which, _Switch(which, cur))


@contextlib.contextmanager
def captured():
    """What THIS thread prints meanwhile, and no other's: `with captured() as (out, err)`, two io.StringIO.
    One inside another, or round a run_main, each keeps its own."""
    _install()
    saved = getattr(_LOCAL, "stdout", None), getattr(_LOCAL, "stderr", None)
    out, err = _LOCAL.stdout, _LOCAL.stderr = io.StringIO(), io.StringIO()
    try:
        yield out, err
    finally:
        _LOCAL.stdout, _LOCAL.stderr = saved


def _code(e):
    c = e.code
    if c is None:
        return 0, ""
    if isinstance(c, int):
        return c, ""
    return 1, str(c) + "\n"


def run_main(script, args=(), cwd=None):
    """Run `script` as `python script *args` would, in this process ->
    subprocess.CompletedProcess(argv, returncode, stdout, stderr) (text)."""
    # a relative script is found from `cwd`, as the second Python would find it
    script = os.path.abspath(os.path.join(cwd or os.getcwd(), script))
    argv = [script] + [str(a) for a in args]
    out, err = io.StringIO(), io.StringIO()
    with _LOCK:
        _install()
        saved = (sys.argv, list(sys.path), os.getcwd(),
                 getattr(_LOCAL, "stdout", None), getattr(_LOCAL, "stderr", None))
        _LOCAL.stdout, _LOCAL.stderr = out, err
        code = 0
        try:
            sys.argv = list(argv)
            sys.path.insert(0, os.path.dirname(script))
            if cwd:
                os.chdir(cwd)
            try:
                runpy.run_path(script, run_name="__main__")
            except SystemExit as e:
                code, said = _code(e)
                err.write(said)
            except Exception:                            # noqa: BLE001 -- the run fails, not the server
                traceback.print_exc(file=err)
                code = 1
        finally:
            sys.argv = saved[0]
            sys.path[:] = saved[1]
            try:
                os.chdir(saved[2])
            except OSError:
                pass
            _LOCAL.stdout, _LOCAL.stderr = saved[3], saved[4]
    return subprocess.CompletedProcess([sys.executable] + argv, code, out.getvalue(), err.getvalue())


WAYS = ("java", "process", "here")
FORCE = None            # a test's choice of way; else PARSEH_TOOLS; else the first that is there
CHILD = None            # a test harness's argv maker for the second process: CHILD(script, args) -> argv
_JAVA = {}              # the BuildProcess class once looked for: {"cls": class or None}
_NO_SPAWN = {"refused": False}      # a second Python the system refused once is not asked for again


def _build_process():
    """The Android shell's io.parseh.app.BuildProcess, or None (no Chaquopy, or a shell before build 4)."""
    if "cls" not in _JAVA:
        try:
            from java import jclass                    # Chaquopy's bridge; no such module elsewhere
            _JAVA["cls"] = jclass("io.parseh.app.BuildProcess")
        except Exception:                               # noqa: BLE001 -- ImportError, or the class is not there
            _JAVA["cls"] = None
    return _JAVA["cls"]


def _can_spawn():
    """A Python that can be started beside this one: never on Android (an app cannot exec a second Python)."""
    if _NO_SPAWN["refused"] or hasattr(sys, "getandroidapilevel"):
        return False
    exe = sys.executable
    return bool(exe) and os.path.isfile(exe) and os.access(exe, os.X_OK)


def way():
    """How a tool is run now: "java", "process" or "here" (see the module), the mode off being "process"."""
    if not appmode.on():
        return "process"
    asked = (FORCE or os.environ.get("PARSEH_TOOLS") or "").strip().lower()
    order = list(WAYS[WAYS.index(asked):]) if asked in WAYS else list(WAYS)
    for w in order:
        if w == "java" and _build_process() is not None:
            return w
        if w == "process" and _can_spawn():
            return w
        if w == "here":
            return w
    return "here"


def _argv(script, args):
    args = [str(a) for a in args]
    return CHILD(script, args) if CHILD else [sys.executable, script] + args


def _java(script, args, cwd, timeout):
    """The run in the shell's :build process -> CompletedProcess (text), or None when the call itself failed."""
    script = os.path.abspath(os.path.join(cwd or os.getcwd(), script))
    argv = [str(a) for a in args]
    try:
        said = _build_process().run(script, json.dumps(argv), os.path.abspath(cwd or os.getcwd()),
                                    int(timeout * 1000) if timeout else 0)
        r = json.loads(str(said))
        return subprocess.CompletedProcess([script] + argv, int(r.get("returncode", 1)),
                                           str(r.get("stdout") or ""), str(r.get("stderr") or ""))
    except Exception as e:                              # noqa: BLE001 -- the shell's process failed us: run it here
        print("inproc: the build process could not run %s (%s): running it here" % (os.path.basename(script), e),
              file=sys.stderr, flush=True)
        return None


def run_python(script, args=(), cwd=None, timeout=None, **kw):
    """One of Parseh's Python tools -> subprocess.CompletedProcess.

    Off: `subprocess.run([sys.executable, script, *args], cwd=cwd,
    capture_output=True, timeout=timeout, **kw)` -- `text=True` and the like as
    the caller passes them -- raising what it raises.  On: the way `way()`
    names -- the shell's :build process and this process answer text; a
    subprocess answers as with the mode off."""
    w = way()
    if w == "java":
        r = _java(script, args, cwd, timeout)
        if r is not None:
            return r
        w = "here"
    if w == "process":
        try:
            argv = _argv(script, args) if appmode.on() else [sys.executable, script] + [str(a) for a in args]
            return subprocess.run(argv, cwd=cwd, capture_output=True, timeout=timeout, **kw)
        except subprocess.SubprocessError:
            raise
        except OSError as e:
            if not appmode.on():
                raise
            # the system will not start a second Python after all: this process, from now on
            _NO_SPAWN["refused"] = True
            print("inproc: no second Python here (%s): tools run in this process" % e, file=sys.stderr, flush=True)
    return run_main(script, args, cwd)
