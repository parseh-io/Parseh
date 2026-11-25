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
  * `sys.exit(n)` ends the run with n; an exception ends it with 1 and its
    traceback in stderr, as a second Python would have; KeyboardInterrupt
    and the like are not caught;
  * a timeout cannot be enforced on code in this process: it is ignored.

`run_main` is usable on its own (the tests, a caller that wants the
in-process run whatever the mode).
"""

import io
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
        return self._to().write(s)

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


def run_python(script, args=(), cwd=None, timeout=None, **kw):
    """One of Parseh's Python tools -> subprocess.CompletedProcess, text.

    Off: `subprocess.run([sys.executable, script, *args], cwd=cwd,
    capture_output=True, timeout=timeout, **kw)` -- `text=True` and the like as
    the caller passes them -- raising what it raises.  On: `run_main`, whose
    output is always text."""
    if appmode.on():
        return run_main(script, args, cwd)
    return subprocess.run([sys.executable, script] + [str(a) for a in args], cwd=cwd,
                          capture_output=True, timeout=timeout, **kw)
