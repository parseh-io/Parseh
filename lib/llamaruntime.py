# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PROGRAM A LANGUAGE MODEL RUNS IN (llama.cpp, through llama-cpp-python): where it lives, whether it is here,
installing it, removing it, and its Python.  Nothing else in Parseh decides any of that (a0.8.8).

    llm-scoring/runtime/        an environment of its own, never Parseh's: llama-cpp-python and numpy
    llm-scoring/install.log     what the last install printed, for the page's "What it said"
    llm-scoring/wheels/         the ready-made files while they arrive (Stop keeps them), gone once installed
    llm-scoring/tmp/            pip's scratch, gone when the install ends
    llm-scoring/ready-failed    the ready-made file that did not start on this computer: it is built from source since

Two parts of Parseh use it, neither of them the other's: the writing model (lib/glossmodelwrite.py) and the
transcript review (lib/lmlikelihoodconfig.py).  The folder keeps the name it had, so a computer that has the program
already goes on with it.  The program inside is started with lib/llamabackend.py, which both workers load.

THE ROADS.  road() is how this computer gets it:
    "ready"   ready-made files, each pinned by address, size and SHA-256 (lib/llamapins.py): no compiler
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
import llamapins      # noqa: E402
import stopping       # noqa: E402  Parseh stopped in the middle of an install ends it
ROOT = os.path.dirname(LIB)
HOME = os.path.join(ROOT, "llm-scoring")
FOLDER = os.path.join(ROOT, "llm-scoring", "runtime")       # the program; HOME holds the log and the scratch beside it
BACKEND = os.path.join(LIB, "llamabackend.py")
REQUIREMENTS = os.path.join(LIB, "lm-scoring-requirements.txt")
PIN = "0.3.35"
VERSIONS = ("0.3.35", "0.3.38")     # the versions Parseh's workers were run with (lib/llamabackend.py asks this list)
# the source road's sizes: what pip fetches (the source 74.9 MB, numpy, the small packages, the build's own tools)
# and what is kept, measured 2026-12-28 on Linux x86-64, where it took under 3 minutes on an i9-12900K
BUILD_DOWNLOAD = 130 * 1000 * 1000
KEPT = 250 * 1000 * 1000
DISK_MARGIN = 500 * 1000 * 1000
BUILD_SECONDS = 3600
CPUINFO = "/proc/cpuinfo"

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
    return "build" if no_ready() else "ready"


def ready_files():
    """[(file, address, bytes, SHA-256)] of this computer's ready-made program, or [] where it is built."""
    import getsentmodel
    return [] if no_ready() else list(llamapins.WHEELS[getsentmodel.platform_key()])


def no_ready():
    """Why this computer cannot use the ready-made program, as a sentence, or "".  Asked before anything is fetched."""
    import getsentmodel
    key = getsentmodel.platform_key()
    if key == "macOS x86_64":
        return "The ready-made program is for Macs with an Apple chip, and this Mac has an Intel processor."
    if key not in llamapins.WHEELS:
        return "Parseh knows no ready-made program for this kind of computer."
    if "%d.%d" % sys.version_info[:2] != llamapins.RUNTIME_PYTHON:
        return "The ready-made program is for Python %s, and this Parseh runs on Python %d.%d." % (
            (llamapins.RUNTIME_PYTHON,) + sys.version_info[:2])
    if key.startswith("linux") and not _glibc_ok(getsentmodel._glibc()):
        return "The ready-made program needs a newer or another Linux than this one (glibc %d.%d)." % llamapins.GLIBC
    if key.startswith("macOS") and 0 < getsentmodel._mac_major() < llamapins.MACOS_FLOOR:
        return "The ready-made program needs macOS %d or newer." % llamapins.MACOS_FLOOR
    if key in ("linux x86_64", "windows amd64") and avx2() is False:
        return "The ready-made program needs a newer processor than this computer has (one with AVX2)."
    if _ready_failed() == llamapins.WHEELS[key][0][0]:
        return "The ready-made program did not start on this computer."
    return ""


def _glibc_ok(got):
    try:
        return got[0] == "glibc" and tuple(int(n) for n in got[1].split(".")[:2]) >= llamapins.GLIBC
    except (ValueError, IndexError):
        return False


def avx2():
    """Has this x86-64 processor what the ready-made program was compiled for?  None where it cannot be told."""
    try:
        if os.name == "nt":
            import ctypes
            return bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(40))     # PF_AVX2_INSTRUCTIONS_AVAILABLE
        with open(CPUINFO, encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.startswith("flags"):
                    return {"avx2", "fma", "f16c", "bmi2"} <= set(line.split(":", 1)[1].split())
    except (OSError, AttributeError, IndexError):
        pass
    return None


def windows_lacks():
    """The files of Microsoft's C++ runtime this Windows cannot load, asked of the Python the program's starts from."""
    if os.name != "nt":
        return []
    import ctypes
    out = []
    for name in llamapins.WINDOWS_DLLS:
        try:
            ctypes.WinDLL(name)
        except OSError:
            out.append(name)
    return out


def _ready_failed():
    try:
        with open(os.path.join(HOME, "ready-failed"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _wheel(name):
    return os.path.join(HOME, "wheels", name)


def _arrived(name, size):
    """Bytes of a ready-made file that are here, whole or in part."""
    import download
    try:
        if os.path.getsize(_wheel(name)) == size:
            return size
    except OSError:
        pass
    return min(size, download.leftover(_wheel(name)))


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
    if road() == "build":
        if compiler_missing():
            return ("%s So it has to be built from its source here, and this computer has no C++ compiler to do it. "
                    "%s; once it is installed, come back to this page." % (no_ready(), compiler_words()))
    elif windows_lacks():
        return ("This Windows lacks a free part from Microsoft that the program needs, the Visual C++ Redistributable "
                "(%s). Take the X64 one on Microsoft’s page and install it, then come back to this page."
                % ", ".join(windows_lacks()))
    return ""


def cannot_link():
    """Where a person gets what cannot() says is missing -> {"href", "text"}, or None."""
    if road() == "ready" and windows_lacks():
        return {"href": llamapins.WINDOWS_PAGE, "text": "Microsoft’s page"}
    return None


def plan():
    """What an install does here, before it starts -> {"road", "download", "kept", "from", "time"}."""
    if road() == "ready":
        files = ready_files()
        return {"road": "ready", "download": sum(f[2] - _arrived(f[0], f[2]) for f in files), "kept": KEPT,
                "from": "GitHub and PyPI, two public stores of programs", "time": "", "because": ""}
    return {"road": "build", "from": "PyPI, the public store of Python’s programs,", "download": BUILD_DOWNLOAD, "kept": KEPT, "time": "it took under 3 minutes on the fast desktop it was timed on (Intel Core i9-12900K), and a slower "
                    "computer takes longer", "because": no_ready()}


def status():
    """Everything a page says about the program, from files alone."""
    with LOCK:
        job = dict(INSTALL)
    is_here = here()
    return {"here": is_here, "version": version() if is_here else None, "on_disk": on_disk() if is_here else 0,
            "plan": None if is_here else plan(), "cannot": "" if is_here else cannot(),
            "link": None if is_here else cannot_link(), "job": job,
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


def _room(passing):
    parent = HOME if os.path.isdir(HOME) else ROOT
    import download
    need = passing + KEPT + DISK_MARGIN
    free = shutil.disk_usage(parent).free
    if free < need:
        raise ModelError("The disk has %s free, and installing the program needs about %s for a while. Free some space, "
                         "then try again." % (download.size_text(free), download.size_text(need)))


def _scratch():
    tmp = os.path.join(HOME, "tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    return tmp


def _pip_env(tmp):
    return dict(os.environ, TMPDIR=tmp, TEMP=tmp, TMP=tmp, PIP_NO_INPUT="1", PIP_DISABLE_PIP_VERSION_CHECK="1",
                PYTHONNOUSERSITE="1", PYTHONUNBUFFERED="1")


def _fetch_ready(say, cancel):
    """The ready-made files, each checked, then put in place by pip with the network shut.  What was there stays until
    every file has arrived."""
    import download
    import project
    import venv
    import version as parseh
    files = ready_files()
    total, before = sum(f[2] for f in files), 0
    _room(total)
    os.makedirs(os.path.dirname(_wheel("x")), exist_ok=True)
    try:
        os.remove(log_file())           # an older install's words are not this one's
    except OSError:
        pass
    for name, url, size, sha in files:
        if _arrived(name, size) < size or not os.path.isfile(_wheel(name)):
            def progress(done, _whole, _phase, before=before):
                say("Fetching the program: %s of %s" % (download.size_text(before + done), download.size_text(total)),
                    before + done, total)
            try:
                progress(download.leftover(_wheel(name)), None, None)
                download.fetch(url, _wheel(name), cancel=cancel, sha256=sha, size=size, limit=size + 1, progress=progress,
                               headers={"User-Agent": project.agent(parseh.VERSION)})
            except download.Cancelled:
                raise
            except (OSError, ValueError) as e:
                raise ModelError(_fetch_words(e))
        before += size
    say("Putting the program in place", total, total)
    tmp = _scratch()
    try:
        venv.EnvBuilder(with_pip=True, clear=True).create(folder())
    except (OSError, subprocess.SubprocessError) as e:
        raise ModelError("The program’s folder could not be made on this computer: %s" % str(e)[:200])
    wanted = os.path.join(tmp, "files.txt")
    with open(wanted, "w", encoding="utf-8") as f:
        for name, _url, _size, sha in files:
            f.write("../wheels/%s --hash=sha256:%s\n" % (name, sha))    # from the scratch folder pip runs in: no space
    try:
        _run([python(), "-m", "pip", "install", "--no-index", "--no-deps", "--require-hashes", "--only-binary=:all:",
              "--no-cache-dir", "-r", wanted], _pip_env(tmp), say, cancel)
        say("Starting the program once, to be sure it runs", total, total)
        if not probe(python(), fresh=True).get("available"):
            with open(os.path.join(HOME, "ready-failed"), "w", encoding="utf-8") as f:
                f.write(files[0][0])
            raise ModelError("The ready-made program does not start on this computer, so it was taken away again. The "
                             "next press builds it from its source instead, which needs a C++ compiler.")
    except BaseException:
        shutil.rmtree(folder(), ignore_errors=True)
        raise
    shutil.rmtree(os.path.dirname(_wheel("x")), ignore_errors=True)


def _fetch_words(e):
    """What stopped a file on its way, as a sentence a person can act on."""
    import download
    import urllib.error
    if isinstance(e, download.Mismatch):
        return ("A file arrived different from the one Parseh knows, so it was thrown away and nothing was installed. Press "
                "again to fetch it anew; if it happens again, the server is sending something else.")
    if isinstance(e, urllib.error.HTTPError):
        return "The server answered %d. What arrived is kept: try again later." % e.code
    if getattr(e, "errno", None) == 28:
        return "The disk is full. Free some space, then try again: what arrived is kept."
    if isinstance(e, PermissionError):
        return "Parseh may not write in its own folder: %s" % str(e)[:200]
    if isinstance(e, OSError):
        return "The program could not be fetched. Check the internet connection, then try again: what arrived is kept."
    return "The program could not be fetched: %s" % str(e)[:200]


def _build(say, cancel, flags):
    import venv
    os.makedirs(HOME, exist_ok=True)
    source = flags is not None or road() == "build"
    why = "" if flags is not None else cannot()
    if why:
        raise ModelError(why)
    if not source:
        return _fetch_ready(say, cancel)
    _room(BUILD_DOWNLOAD * 3)       # the source, unpacked and compiled, before it is cleared
    tmp = _scratch()
    say("Preparing the program’s folder")
    whole = version() is not None and os.path.isfile(python())
    try:
        # a half-made one is not worth mending; a whole one is kept until pip has its replacement ready
        venv.EnvBuilder(with_pip=True, clear=not whole).create(folder())
    except (OSError, subprocess.SubprocessError) as e:
        raise ModelError("The program’s folder could not be made on this computer: %s" % str(e)[:200])
    env = dict(_pip_env(tmp), CMAKE_BUILD_PARALLEL_LEVEL="2", FORCE_CMAKE="1",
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
    with open(log_file(), "w", encoding="utf-8") as log, stopping.ours(), \
         stopping.started(command, env=env, cwd=env["TMPDIR"], text=True, encoding="utf-8", errors="replace",
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw) as p:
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
    return "Installing the program stopped with an error this page does not know. What it said is below."


def remove():
    """The program, its log and what had arrived of its files; nothing else in llm-scoring/ is touched."""
    if busy():
        raise ModelError("The program is being installed: stop that first.")
    _let_go()
    shutil.rmtree(folder(), ignore_errors=True)
    if os.path.exists(folder()):
        raise ModelError("Some of the program could not be removed: something may still be using it. Try again in a moment.")
    shutil.rmtree(os.path.join(HOME, "wheels"), ignore_errors=True)
    try:
        os.remove(log_file())
    except OSError:
        pass
    _PROBE.clear()
    with LOCK:
        INSTALL.clear()
        INSTALL.update(state="not-requested")
    return True
