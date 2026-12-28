# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PROGRAM A LANGUAGE MODEL RUNS IN (llama.cpp, through llama-cpp-python): where it lives, whether it is here,
installing it, removing it, and its Python.  Nothing else in Parseh decides any of that (a0.8.8).

    llm-scoring/runtime/        an environment of its own, never Parseh's: llama-cpp-python and numpy
    llm-scoring/install.log     what the last install printed, for the page's "What it said"
    llm-scoring/tmp/            pip's scratch, gone when the install ends

Two parts of Parseh use it, neither of them the other's: the writing model (lib/glossmodelwrite.py) and the
transcript review (lib/lmlikelihoodconfig.py).  The folder keeps the name it had, so a computer that has the program
already goes on with it.  The program inside is started with lib/llamabackend.py, which both workers load.

THE ROADS.  road() is how this computer gets it:
    "ready"   ready-made files, each pinned by address, size and SHA-256 (READY): no compiler
    "build"   llama-cpp-python compiled here from its source (lib/lm-scoring-requirements.txt): a C/C++ compiler
`build()` is the one install, whoever asks; it says how far it is, stops when told, and leaves a program that was
STARTED once, or raises ModelError with a sentence a person can act on.  status() reads files only.
"""
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time

LIB = os.path.dirname(os.path.abspath(__file__))
if LIB not in sys.path:
    sys.path.insert(0, LIB)
ROOT = os.path.dirname(LIB)
HOME = os.path.join(ROOT, "llm-scoring")
FOLDER = os.path.join(ROOT, "llm-scoring", "runtime")       # the program; HOME holds the log and the scratch beside it
BACKEND = os.path.join(LIB, "llamabackend.py")
REQUIREMENTS = os.path.join(LIB, "lm-scoring-requirements.txt")
PIN = "0.3.35"
VERSIONS = ("0.3.35",)              # the versions Parseh's workers were run with (lib/llamabackend.py asks this list)
# the ready-made files, {kind of computer: [(file, address, bytes, SHA-256)]}: none until an address is allowed
READY = {}
# the source road's sizes: what pip fetches (the source 74.9 MB, numpy, the small packages, the build's own tools)
# and what is kept, measured 2026-12-28 on Linux x86-64, where it took under 3 minutes on an i9-12900K
BUILD_DOWNLOAD = 130 * 1000 * 1000
KEPT = 240 * 1000 * 1000
DISK_MARGIN = 500 * 1000 * 1000
BUILD_SECONDS = 3600

LOCK = threading.RLock()
# the state the pages draw while an install runs; the same dict for its whole life (lib/lmlikelihoodconfig.py names it)
INSTALL = {"state": "not-requested"}
_BUSY = threading.Lock()
_PROBE = {}
_SIZE = {}


class ModelError(ValueError):
    """Said to a person as it is."""


# ---------------------------------------------------------------- where, and whether it is here

def folder():
    return FOLDER


def python():
    """The program's Python: where it is, or will be."""
    return os.path.join(folder(), "Scripts", "python.exe") if os.name == "nt" else os.path.join(folder(), "bin", "python")


def log_file():
    return os.path.join(HOME, "install.log")


def version():
    """The version installed, or None: from its record, which pip writes last (a half-made one has none)."""
    base = os.path.join(folder(), "Lib") if os.name == "nt" else os.path.join(folder(), "lib", "python*")
    for rec in glob.glob(os.path.join(base, "site-packages", "llama_cpp_python-*.dist-info", "RECORD")):
        return os.path.basename(os.path.dirname(rec))[len("llama_cpp_python-"):-len(".dist-info")]
    return None


def here():
    """The program can be started: its Python, and a version Parseh's workers know."""
    return os.path.isfile(python()) and version() in VERSIONS and INSTALL.get("state") != "installing"


def interpreter():
    """The Python to start a worker with, or None where the program is not here."""
    return python() if here() else None


def on_disk():
    try:
        key = (python(), os.stat(folder()).st_mtime_ns, version())
    except OSError:
        return 0
    if key not in _SIZE:
        total = 0
        for base, _dirs, files in os.walk(folder()):
            for f in files:
                try:
                    total += os.lstat(os.path.join(base, f)).st_size
                except OSError:
                    pass
        _SIZE.clear()
        _SIZE[key] = total
    return _SIZE[key]


# ---------------------------------------------------------------- how this computer gets it

def road():
    return "ready" if ready_files() else "build"


def ready_files():
    return []


def compiler_missing():
    """True where this computer clearly has no C++ compiler; None where only trying can say (Windows)."""
    if os.name == "nt":
        return None
    if sys.platform == "darwin":        # /usr/bin/c++ is there on every Mac: the tools behind it may not be
        try:
            return subprocess.run(["xcode-select", "-p"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  timeout=10).returncode != 0
        except (OSError, subprocess.SubprocessError):
            return None
    named = [os.environ.get(k) for k in ("CC", "CXX")]
    if all(named):
        return not all(shutil.which(n.split()[0]) for n in named)
    return not (any(map(shutil.which, ("cc", "gcc", "clang"))) and any(map(shutil.which, ("c++", "g++", "clang++"))))


COMPILER = {
    "nt": "On Windows it is Microsoft’s free Build Tools for Visual Studio, with “Desktop development with C++” ticked",
    "darwin": "On a Mac it is Apple’s free Command Line Tools",
}


def compiler_words():
    return COMPILER.get("nt" if os.name == "nt" else sys.platform,
                        "On Linux it is the package named gcc-c++, g++ or build-essential, in this computer’s own software "
                        "installer")


def cannot():
    """Why it cannot be installed here now, as a sentence, or ""."""
    import importlib.util
    if importlib.util.find_spec("ensurepip") is None:
        return ("This computer’s Python cannot make the separate folder the program lives in (it lacks ensurepip). "
                "Installing Parseh again with its own installer gives it one that can.")
    if road() == "build" and compiler_missing():
        return ("Here the program has to be built from its source, and this computer has no C++ compiler to do it. %s; "
                "once it is installed, come back to this page." % compiler_words())
    return ""


def plan():
    """What an install does here, before it starts -> {"road", "download", "kept", "from", "time"}."""
    if road() == "ready":
        return {"road": "ready", "download": sum(f[2] for f in ready_files()), "kept": KEPT, "from": "GitHub and PyPI",
                "time": "about a minute"}
    return {"road": "build", "download": BUILD_DOWNLOAD, "kept": KEPT, "from": "PyPI, the public store of Python’s programs,",
            "time": "a few minutes on a fast computer, up to half an hour on a slow one"}


def status():
    """Everything a page says about the program, from files alone."""
    with LOCK:
        job = dict(INSTALL)
    is_here = here()
    return {"here": is_here, "version": version() if is_here else None, "on_disk": on_disk() if is_here else 0,
            "plan": None if is_here else plan(), "cannot": "" if is_here else cannot(), "job": job,
            "log": os.path.isfile(log_file()), "folder": folder()}


def log_text(most=20000):
    """The end of what the last install printed, for the page."""
    try:
        with open(log_file(), "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - most))
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


# ---------------------------------------------------------------- does it start

def probe(interpreter_, fresh=False):
    """What the program says of itself when started: {"available", "version", "gpu_supported", "gpu_devices"} or
    {"available": False, "why": "missing" | "stopped" | "version"}.  Kept for 15 seconds."""
    try:
        stamp = (str(interpreter_), os.stat(interpreter_).st_mtime_ns)
    except OSError:
        return {"available": False, "why": "missing"}
    kept = _PROBE.get(stamp)
    if kept and not fresh and time.monotonic() - kept[0] < 15:
        return kept[1]
    try:
        p = subprocess.run([str(interpreter_), "-I", BACKEND, "--probe"], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, timeout=60 if fresh else 15)
        if p.returncode:
            out = {"available": False, "why": "stopped"}
        else:
            out = json.loads(p.stdout)
            if out.get("version") not in VERSIONS:
                out = {"available": False, "why": "version"}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        out = {"available": False, "why": "version"}
    _PROBE[stamp] = (time.monotonic(), out)
    return out


# ---------------------------------------------------------------- installing it

def busy():
    return INSTALL.get("state") == "installing"


def _let_go():
    """End every process running in the program before it changes, whoever started it."""
    for name, call in (("glossmodel", "close_writer"), ("lmlikelihood", "unload_all")):
        m = sys.modules.get(name)
        if m is not None:
            getattr(m, call)()


def cpu_flags():
    """The source build for this processor alone, no graphics card."""
    return "-DGGML_NATIVE=on -DGGML_CUDA=off -DGGML_METAL=off -DGGML_VULKAN=off"


def build(say=lambda line, done=None, total=None: None, cancel=None, flags=None, backend="cpu"):
    """Install the program; it returns once the program was started.  `say(line, done, total)`: how far; `cancel`: an
    Event.  `flags`: the source build's own (the transcript review's graphics cards), which always builds from source."""
    if not _BUSY.acquire(blocking=False):
        raise ModelError("The program is being installed already. Wait until that is done.")
    try:
        with LOCK:
            INSTALL.clear()
            INSTALL.update(state="installing")
        _let_go()
        _build(say, cancel, flags)
        with LOCK:
            INSTALL.clear()
            INSTALL.update(state="complete", backend=backend)
    except BaseException as e:
        import download
        with LOCK:
            INSTALL.clear()
            if isinstance(e, download.Cancelled):
                INSTALL.update(state="stopped")
            else:
                INSTALL.update(state="failed", error=str(e)[:600])
        raise
    finally:
        _PROBE.clear()
        shutil.rmtree(os.path.join(HOME, "tmp"), ignore_errors=True)
        _BUSY.release()


def _room():
    parent = HOME if os.path.isdir(HOME) else ROOT
    import download
    need = plan()["download"] * 3 + KEPT + DISK_MARGIN      # the source, unpacked and compiled, before it is cleared
    free = shutil.disk_usage(parent).free
    if free < need:
        raise ModelError("The disk has %s free, and installing the program needs about %s for a while. Free some space, "
                         "then try again." % (download.size_text(free), download.size_text(need)))


def _build(say, cancel, flags):
    import venv
    os.makedirs(HOME, exist_ok=True)
    source = flags is not None or road() == "build"
    why = "" if flags is not None else cannot()
    if why:
        raise ModelError(why)
    _room()
    tmp = os.path.join(HOME, "tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    say("Preparing the program’s folder")
    whole = version() is not None and os.path.isfile(python())
    try:
        # a half-made one is not worth mending; a whole one is kept until pip has its replacement ready
        venv.EnvBuilder(with_pip=True, clear=not whole).create(folder())
    except (OSError, subprocess.SubprocessError) as e:
        raise ModelError("The program’s folder could not be made on this computer: %s" % str(e)[:200])
    env = dict(os.environ, TMPDIR=tmp, TEMP=tmp, TMP=tmp, PIP_NO_INPUT="1", PIP_DISABLE_PIP_VERSION_CHECK="1",
               PYTHONNOUSERSITE="1", PYTHONUNBUFFERED="1", CMAKE_BUILD_PARALLEL_LEVEL="2", FORCE_CMAKE="1",
               CMAKE_ARGS=flags or cpu_flags())
    say("Fetching the program’s source")
    try:
        _run([python(), "-m", "pip", "install", "-v", "--no-cache-dir", "--force-reinstall",
              "--no-binary=llama-cpp-python", "-r", REQUIREMENTS], env, say, cancel)
    except BaseException:
        if not whole:                   # half of a program is no program: the log stays, the folder goes
            shutil.rmtree(folder(), ignore_errors=True)
        raise
    say("Starting the program once, to be sure it runs")
    if not probe(python(), fresh=True).get("available"):
        shutil.rmtree(folder(), ignore_errors=True)
        raise ModelError("The program was installed but does not start on this computer, so it was taken away again.")


def _run(command, env, say, cancel):
    """One program, its words in the log, how far the compiler is on the page, stoppable at any moment."""
    import download
    kw = {"start_new_session": True} if os.name != "nt" else {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    with open(log_file(), "w", encoding="utf-8") as log:
        p = subprocess.Popen(command, env=env, cwd=env["TMPDIR"], text=True,
                             encoding="utf-8", errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
        ended = threading.Event()
        late = [False]

        def watch():
            until = time.monotonic() + BUILD_SECONDS
            while not ended.wait(0.3):
                late[0] = time.monotonic() > until
                if late[0] or (cancel is not None and cancel.is_set()):
                    _end(p)
                    return
        threading.Thread(target=watch, daemon=True, name="llama-install-watch").start()
        try:
            for line in p.stdout:
                log.write(line)
                log.flush()
                got = _progress(line)
                if got:
                    say(*got)
            code = p.wait()
        finally:
            ended.set()
            if p.poll() is None:
                _end(p)
    if cancel is not None and cancel.is_set():
        raise download.Cancelled()
    if late[0]:
        raise ModelError("Building the program took more than an hour, so it was stopped.")
    if code:
        raise ModelError(why_failed(log_text(200000)))


def _end(p):
    """pip and the compilers it started."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=30)
        else:
            os.killpg(p.pid, signal.SIGTERM)
    except (OSError, subprocess.SubprocessError):
        pass


_STEP = re.compile(r"\[\s*(\d+)(?:%|/(\d+))\]")         # make's "[ 12%]", ninja's "[12/345]"


def _progress(line):
    m = _STEP.search(line)
    if m:
        n, of = int(m.group(1)), int(m.group(2) or 100)
        if of and n <= of:
            return "Building the program on this computer: %d %%" % (100 * n // of), n, of
    if "Building wheel for llama-cpp-python" in line and "started" in line:
        return "Building the program on this computer", None, None
    if line.startswith("Installing collected packages"):
        return "Putting the program in place", None, None
    return None


def why_failed(log):
    """What stopped pip, as a sentence that says what to do."""
    low = log.lower()
    if "cmake_c_compiler not set" in low or "cmake_cxx_compiler not set" in low or "no cmake_c_compiler" in low \
            or "no cmake_cxx_compiler" in low or "could not find any instance of visual studio" in low \
            or "could not find compiler" in low or "nmake" in low and "no such file" in low:
        return ("The program has to be built from its source here, and this computer has no C++ compiler to do it. %s; "
                "once it is installed, try again." % compiler_words())
    if "no space left on device" in low or "not enough space on the disk" in low:
        return "The disk is full. Free some space, then try again."
    if any(s in low for s in ("name resolution", "newconnectionerror", "connection refused", "read timed out",
                              "network is unreachable", "getaddrinfo failed", "max retries exceeded",
                              "could not find a version that satisfies")):
        return "The program could not be fetched. Check the internet connection, then try again."
    if "killed signal" in low or "out of memory" in low or "internal compiler error: killed" in low:
        return "This computer ran out of memory while building the program. Close other programs, then try again."
    return "Building the program stopped with an error this page does not know. What it said is below."


def remove():
    """The program and its log; nothing else in llm-scoring/ is touched."""
    if busy():
        raise ModelError("The program is being installed: stop that first.")
    _let_go()
    shutil.rmtree(folder(), ignore_errors=True)
    if os.path.exists(folder()):
        raise ModelError("Some of the program could not be removed: something may still be using it. Try again in a moment.")
    try:
        os.remove(log_file())
    except OSError:
        pass
    _PROBE.clear()
    with LOCK:
        INSTALL.clear()
        INSTALL.update(state="not-requested")
    return True
