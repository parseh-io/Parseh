# SPDX-License-Identifier: GPL-3.0-or-later
"""A DEVICE'S LIMITS, for the app launcher's device server (tests/app_device.py,
docs/app.md).  Internal: under tests/, which no release carries.

An Android app carries one embedded Python and nothing else: no openssl, no
TeX, no ffmpeg, no Whisper, no pdftotext on its PATH, though `sh` is there
(toybox).  And an embedded Python cannot start another Python.  So that what
would fail on a device fails here, on the first day:

    shim_dir(path)      a folder to be the device server's whole PATH: `sh` and
                        the toybox commands Android has, linked to this
                        computer's own, and none of FORBIDDEN
    install(log_path)   from now on, in this process, a subprocess (Popen, and
                        so run/call/check_output; os.system; os.posix_spawn;
                        os.exec*/spawn*) of sys.executable -- or of any Python
                        -- raises PermissionError naming the caller; every
                        other subprocess is let through; each is written down,
                        one JSON line, in log_path

It is put in by the device harness itself, first thing, rather than by a
sitecustomize.py on PYTHONPATH: the server is that very process, so the effect
is the same, and a sitecustomize of ours would hide the interpreter's own
(this machine's system Python has one).  Children the server starts inherit
the shim PATH; a Python child is never started, so nothing more is needed.
"""
import contextlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback

# what a device does not have (the brief: "What a device can and cannot run")
FORBIDDEN = ("openssl", "xelatex", "lualatex", "pdflatex", "latexmk", "kpsewhich", "tlmgr", "ffmpeg",
             "ffprobe", "whisper", "pdftotext", "pdftoppm", "python", "python3", "git", "deno", "node")
# what Android's toybox gives a shell (a fair part of it); linked to this computer's own
TOYBOX = ("sh", "ls", "cat", "cp", "mv", "rm", "mkdir", "rmdir", "ln", "chmod", "touch", "date", "env", "echo",
          "grep", "sed", "head", "tail", "wc", "sort", "uniq", "cut", "tr", "find", "xargs", "sleep", "id",
          "uname", "basename", "dirname", "readlink", "realpath", "stat", "df", "du", "tar", "gzip", "gunzip",
          "md5sum", "sha256sum", "true", "false", "test", "printf", "which", "kill", "ps")

_LOCK = threading.Lock()
LOG = None
ON = False
_DOOR = threading.local()


@contextlib.contextmanager
def build_process():
    """The one Python a device may start: the shell's :build process (a0.7.5 P2), stood in for by
    tests/fake_buildprocess.py on the thread that runs it -- let through, and written down as such."""
    _DOOR.on = True
    try:
        yield
    finally:
        _DOOR.on = False


def shim_dir(path):
    """Make `path` a PATH of a device's commands -> path."""
    os.makedirs(path, exist_ok=True)
    for name in TOYBOX:
        if name in FORBIDDEN:
            continue
        real = shutil.which(name)
        dest = os.path.join(path, name)
        if real and not os.path.lexists(dest):
            os.symlink(real, dest)
    return path


def _pythons():
    out = {os.path.realpath(sys.executable), os.path.realpath(getattr(sys, "_base_executable", sys.executable))}
    return {p for p in out if p}


def _is_python(prog):
    if not prog:
        return False
    prog = os.fspath(prog)
    real = os.path.realpath(prog if os.sep in prog else (shutil.which(prog) or prog))
    if real in _pythons():
        return True
    base = os.path.basename(real).lower()
    return base.startswith("python") or base in ("pypy", "pypy3")


def _caller():
    """The first frame that is not subprocess, os or this module: 'file:line in func'."""
    here = os.path.abspath(__file__)
    for fr in reversed(traceback.extract_stack()[:-2]):
        f = os.path.abspath(fr.filename)
        if f == here or os.path.basename(f) in ("subprocess.py", "os.py", "threading.py"):
            continue
        rel = os.path.relpath(f, os.path.dirname(os.path.dirname(here)))
        return "%s:%d in %s()" % (rel if not rel.startswith("..") else f, fr.lineno, fr.name)
    return "?"


def _note(rec):
    if not LOG:
        return
    rec["at"] = round(time.time(), 3)
    with _LOCK:
        with open(LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _check(argv, shell, how):
    if isinstance(argv, (str, bytes, os.PathLike)):
        words = [os.fsdecode(argv)] if not shell else os.fsdecode(argv).split()
    else:
        words = [os.fsdecode(a) if isinstance(a, (bytes, os.PathLike)) else str(a) for a in argv]
    prog = words[0] if words else ""
    if getattr(_DOOR, "on", False):
        _note({"refused": False, "build_process": True, "how": how, "argv": words[:8], "caller": _caller()})
        return
    if shell and words:
        # `sh -c "python3 x.py"`: every word that names a Python counts
        bad = any(_is_python(w) for w in words)
    else:
        bad = _is_python(prog)
    who = _caller()
    if bad:
        _note({"refused": True, "how": how, "argv": words[:8], "caller": who})
        raise PermissionError("a device cannot start another Python: %s asked to run %s (%s). "
                              "On the app this must run in-process." % (who, " ".join(words[:4]), how))
    found = shutil.which(prog) if prog and os.sep not in prog else prog
    _note({"refused": False, "how": how, "argv": words[:8], "caller": who,
           "found": bool(found and os.path.exists(found))})


def install(log_path=None):
    """Refuse a Python subprocess from now on in this process (see the module)."""
    global LOG, ON
    LOG = log_path
    if ON:
        return
    ON = True
    real_init = subprocess.Popen.__init__

    def init(self, args, *a, **k):
        shell = k.get("shell", False) or (len(a) > 8 and a[8])
        _check(k.get("executable") or args if not shell else args, shell, "subprocess.Popen")
        return real_init(self, args, *a, **k)
    subprocess.Popen.__init__ = init

    real_system = os.system

    def system(cmd):
        _check(cmd, True, "os.system")
        return real_system(cmd)
    os.system = system

    for name in ("posix_spawn", "posix_spawnp"):
        real = getattr(os, name, None)
        if real:
            def spawn(path, argv, *a, _real=real, _name=name, **k):
                _check([path] + list(argv[1:]), False, "os." + _name)
                return _real(path, argv, *a, **k)
            setattr(os, name, spawn)
    for name in ("execv", "execve", "execvp", "execvpe", "execl", "execle", "execlp", "execlpe",
                 "spawnv", "spawnve", "spawnvp", "spawnvpe", "spawnl", "spawnle", "spawnlp", "spawnlpe"):
        real = getattr(os, name, None)
        if not real:
            continue

        def wrapped(*a, _real=real, _name=name, **k):
            args = a[1:] if _name.startswith("spawn") else a
            prog = args[0] if args else ""
            _check([prog], False, "os." + _name)
            return _real(*a, **k)
        setattr(os, name, wrapped)


if __name__ == "__main__":
    # python3 tests/app_limits.py shims <dir>: make <dir> a device's PATH (used by tests/lib/applaunch.mjs)
    if len(sys.argv) == 3 and sys.argv[1] == "shims":
        print(shim_dir(sys.argv[2]))
    else:
        sys.exit("python3 tests/app_limits.py shims <dir>")
