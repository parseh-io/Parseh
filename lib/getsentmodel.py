#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The optional sentence model (LaBSE on PyTorch): getting it, knowing what is here, removing it, and the program
that runs it.  The Words builder reaches it only through lib/sentmodel.py (docs/words.md, "The sentence model").

    python3 lib/getsentmodel.py                 what is here
    python3 lib/getsentmodel.py get             the program and the model, as the page's Install does
    python3 lib/getsentmodel.py remove          the whole sentmodel/ folder
    python3 lib/getsentmodel.py measure         the pins of a new PyTorch, transformers or LaBSE (a developer's)

Nothing here is imported, fetched or started until somebody asks on Settings -> Sentence model
(lib/sentmodelpage.py) or a Words build finds the model installed; a person who never presses Install has the
Parseh they had.  PyTorch is not a dependency of Parseh and does not become one.

THE ANALYZERS' WAY (lib/getanalysis.py), with one change.  `sentmodel/`, kept by every update and left out of
backups, books and releases:

    runtime/     an environment of its own, made with this Python's `venv`; PyTorch's CPU build, `transformers`
                 and what they need, every wheel pinned by URL, size and SHA-256 in lib/sentmodelpins.py
    wheels/      the wheels while they are being fetched, gone once they are installed
    models/<id>/ LaBSE's files at a pinned revision, each checked by its size and SHA-256 before it is put in place
    tmp/         pip's scratch, gone when the job ends

THE CHANGE: the analyzers let pip fetch (a few MB, started again from nothing after a stop).  PyTorch is some
hundreds of MB and the model nearly two GB, so every file is fetched by lib/download.py -- resumed after Stop, a
failure or a restart, its bytes on the page's bar -- and pip then installs the checked wheels from the folder with
the network shut (`--no-index --no-deps --require-hashes`).  Nothing a client sends becomes a path or an address.

THE MODEL RUNS IN ITS OWN PROGRAM (lib/sentmodelworker.py), in that environment.  A build that needs it starts it
(lib/sentmodel.open) and ends it; status() reads files and starts nothing.
"""
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import time
import venv

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import download                # noqa: E402
import project                 # noqa: E402
import sentmodelpins as pins   # noqa: E402
import version                 # noqa: E402

LIB = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(LIB)
FOLDER = os.path.join(ROOT, "sentmodel")
WORKER = os.path.join(LIB, "sentmodelworker.py")
LOAD_SECONDS = 300          # the model is read from disk once, about 1.9 GB
CALL_SECONDS = 120          # one call's floor; each item adds ITEM_SECONDS
ITEM_SECONDS = 2.0
MAX_LINE = 1 << 28
DISK_MARGIN = 500 * 1000 * 1000     # room left over after an install, besides what it needs
RUNTIME_MARK = "parseh-sentmodel.json"
MODEL_MARK = "parseh-model.json"


class ModelError(ValueError):
    """Something a person can be told."""


# ---------------------------------------------------------------- where

def runtime_dir():
    return os.path.join(FOLDER, "runtime")


def wheels_dir():
    return os.path.join(FOLDER, "wheels")


def models_dir():
    return os.path.join(FOLDER, "models")


def model_dir():
    return os.path.join(models_dir(), pins.MODEL_ID)


def tmp_dir():
    return os.path.join(FOLDER, "tmp")


def python():
    return os.path.join(runtime_dir(), "Scripts", "python.exe") if os.name == "nt" \
        else os.path.join(runtime_dir(), "bin", "python")


# ---------------------------------------------------------------- this computer

def platform_key():
    """The kind of computer, as lib/sentmodelpins.py WHEELS names it, or None where PyTorch has no wheel."""
    machine = platform.machine().lower()
    arch = {"x86_64": "x86_64", "amd64": "x86_64", "arm64": "arm64", "aarch64": "aarch64"}.get(machine)
    if sys.platform.startswith("linux"):
        return ("linux " + arch) if arch in ("x86_64", "aarch64") else None
    if sys.platform == "darwin":
        return "macOS arm64" if arch == "arm64" else ("macOS x86_64" if arch == "x86_64" else None)
    if sys.platform == "win32":
        return "windows amd64" if arch == "x86_64" else None
    return None


def _glibc():
    try:
        return platform.libc_ver()
    except OSError:
        return ("", "")


def _mac_major():
    try:
        return int((platform.mac_ver()[0] or "0").split(".")[0])
    except ValueError:
        return 0


def cannot_run(python=None):
    """Why the model cannot be installed on this computer, in a sentence a person can act on, or "".  `python`: the
    (major, minor) Parseh will run on, where it is asked before its environment exists (lib/packbuild.py)."""
    import importlib.util
    want = tuple(int(n) for n in pins.RUNTIME_PYTHON.split("."))
    if tuple(python or sys.version_info[:2]) != want:
        return ("PyTorch is fetched for Python %s, and this Parseh runs on Python %d.%d. Installing Parseh again "
                "with its own installer gives it Python %s." % (pins.RUNTIME_PYTHON, sys.version_info[0],
                                                                sys.version_info[1], pins.RUNTIME_PYTHON))
    key = platform_key()
    if key == "macOS x86_64":
        return ("PyTorch is no longer made for Macs with an Intel processor, so the sentence model cannot run on "
                "this Mac. A Words pack is built as before, without it.")
    if key is None or key not in pins.WHEELS:
        return ("PyTorch is not made for this kind of computer (%s, %s), so the sentence model cannot run here. "
                "A Words pack is built as before, without it." % (sys.platform, platform.machine() or "unknown"))
    if key.startswith("linux"):
        libc, ver = _glibc()
        if libc and libc != "glibc":
            return "PyTorch needs the GNU C library, and this Linux uses another."
        try:
            major, minor = (int(n) for n in (ver.split(".") + ["0"])[:2])
        except ValueError:
            major, minor = pins.GLIBC
        if libc and (major, minor) < pins.GLIBC:
            return "PyTorch needs glibc %d.%d or newer; this computer has %s." % (pins.GLIBC + (ver,))
    if key.startswith("macOS") and _mac_major() and _mac_major() < pins.MACOS_FLOOR:
        return "PyTorch needs macOS %d or newer; this Mac has macOS %d." % (pins.MACOS_FLOOR, _mac_major())
    if python is None and importlib.util.find_spec("ensurepip") is None:
        return ("This Python (%s) has no ensurepip, which making the model's environment needs. "
                "On Debian and Ubuntu, that is the python3-venv package." % sys.executable)
    return ""


def wheels():
    """[(filename, url, bytes, sha256)] for this computer, or []."""
    return list(pins.WHEELS.get(platform_key() or "", ()))


# ---------------------------------------------------------------- what is here

def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            got = json.load(f)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def runtime_here():
    """The environment pip finished, of this generation: written last, after torch and transformers imported."""
    mark = _read_json(os.path.join(runtime_dir(), RUNTIME_MARK))
    return os.path.isfile(python()) and mark.get("generation") == pins.GENERATION


def _file_here(name):
    sha, size = pins.MODEL_FILES[name]
    try:
        return os.path.getsize(os.path.join(model_dir(), *name.split("/"))) == size
    except OSError:
        return False


def model_here():
    """Every file at its size, and the mark written after the last one was checked."""
    mark = _read_json(os.path.join(model_dir(), MODEL_MARK))
    return mark.get("revision") == pins.MODEL_REVISION and all(_file_here(n) for n in pins.MODEL_FILES)


def installed():
    return runtime_here() and model_here()


def _worker_digest():
    try:
        with open(WORKER, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()[:8]
    except OSError:
        return "none"


def pin():
    """What changes whenever a score or a link can change: the model's revision, PyTorch's and transformers'
    versions, and the worker's own code (its digest: any edit of it scores again).  Opaque to the builder."""
    return "LaBSE@%s torch %s transformers %s worker %s" % (pins.MODEL_REVISION[:12], pins.TORCH_VERSION,
                                                            pins.TRANSFORMERS_VERSION, _worker_digest())


def _tree_size(folder):
    total = 0
    for base, _dirs, files in os.walk(folder):
        for f in files:
            try:
                total += os.lstat(os.path.join(base, f)).st_size
            except OSError:
                pass
    return total


def _have_bytes():
    """The bytes of this install's downloads already here: whole files and the .part of a stopped one."""
    have = 0
    if not runtime_here():
        for name, _url, size, _sha in wheels():
            dest = os.path.join(wheels_dir(), name)
            have += size if _whole(dest, size) else download.leftover(dest)
    for name, (_sha, size) in pins.MODEL_FILES.items():
        dest = os.path.join(model_dir(), *name.split("/"))
        have += size if _whole(dest, size) else download.leftover(dest)
    return have


def _whole(path, size):
    try:
        return os.path.getsize(path) == size
    except OSError:
        return False


def sizes():
    """{download, have, kept, measured_on}: what this computer's install fetches in bytes, from the pins -- the program
    only while it is not installed -- and how much of that is here; what the install keeps on disk, measured
    (lib/sentmodelpins.py KEPT)."""
    runtime = 0 if runtime_here() else sum(w[2] for w in wheels())
    model = sum(size for _sha, size in pins.MODEL_FILES.values())
    key = platform_key() or ""
    kept = pins.KEPT.get(key)
    return {"download": runtime + model, "runtime_download": runtime, "model_download": model,
            "have": _have_bytes(), "kept": kept, "kept_measured_on": key if kept else pins.KEPT_ON,
            "kept_fallback": pins.KEPT.get(pins.KEPT_ON)}


def status():
    """Everything the page draws, from files alone.  It loads nothing."""
    now = job()             # before the files (a0.8.8): an install that ends meanwhile is still running in this answer, and
    here = os.path.isdir(FOLDER)                            # the page asks again; "done, not installed" was its last word
    return {"folder": FOLDER, "python": python(), "serving_python": sys.executable, "platform": platform_key(),
            "cannot": cannot_run(), "runtime": runtime_here(), "model": model_here(), "installed": installed(),
            "pin": pin() if installed() else None, "sizes": sizes(), "on_disk": _tree_size(FOLDER) if here else 0,
            "job": now, "in_use": in_use(), "worker_running": WORKER_PROGRAM.alive(),
            "model_id": pins.MODEL_REPO, "revision": pins.MODEL_REVISION, "torch": pins.TORCH_VERSION,
            "transformers": pins.TRANSFORMERS_VERSION}


# ---------------------------------------------------------------- getting it

_JOB = {"state": "idle"}
_JOB_LOCK = threading.Lock()
_cancel = threading.Event()
_thread = None
_pip = None
KIND = "sentmodel-install"


def job():
    with _JOB_LOCK:
        return dict(_JOB)


def running():
    return job().get("state") == "running"


def _note(**kw):
    with _JOB_LOCK:
        _JOB.update(kw)


def _begin():
    with _JOB_LOCK:
        if _JOB.get("state") == "running":
            return False
        _JOB.clear()
        _JOB.update(state="running", now="", error="", done=0, total=0, started=time.time())
    _cancel.clear()
    return True


def start():
    """Begin the install in the background -> (answer, status)."""
    why = cannot_run()
    if why:
        raise ModelError(why)
    if in_use():
        raise ModelError("A Words pack is being built with the model now. Install again once it is done.")
    if not _begin():
        return {"ok": False, "error": "The model is being installed already.", "code": "busy"}, 409
    import tasks
    tid = tasks.start("sentmodel", "Installing the sentence model", _task, act=None,
                      label="Installing the sentence model", unit="bytes", fresh_only=True, again_label="Go on",
                      same=KIND, shown_as="sentmodel@%.3f" % _JOB["started"], closing_line=STOPPED,
                      resume={"kind": KIND, "manual": True})
    _note(task=tid)
    return {"ok": True, "job": job()}, 202


STOPPED = ("The sentence model was not finished: Parseh closed while it was being installed. What arrived is kept, "
           "and Go on fetches the rest.")


def _task(t):
    global _thread
    _thread = threading.current_thread()
    t.record["_on_cancel"] = stop
    last = [0.0]

    def told(line, done=None, total=None):
        now = time.monotonic()
        if done is None or now - last[0] >= 1.0 or (total and done >= total):
            last[0] = now
            t(line, done=done, total=total)
    _work(told)
    st = job()
    if t.cancelled() or st.get("state") == "stopped":
        import tasks
        raise tasks.Cancelled("Stopped")
    if st.get("state") == "failed":
        raise RuntimeError(st.get("error") or "it failed")
    try:                                # a sentence model arrived after the writing model: its pairs earn
        import glossmodelwriteget
        glossmodelwriteget.poke(force=True)
    except Exception:                   # noqa: BLE001
        pass
    return {"line": "Done"}


def _again(t):
    """**Go on** on a record a kill left (lib/tasks.py again()): the downloads go on from what arrived."""
    if not _begin():
        raise RuntimeError("The model is being installed already.")
    _note(task=t.id)
    t.update(shown_as="sentmodel@%.3f" % _JOB["started"], line="Going on")
    return _task(t)


def stop():
    global _pip
    if not running():
        return False
    _cancel.set()
    p = _pip
    if p is not None:
        try:
            p.terminate()
        except OSError:
            pass
    return True


def stop_all(wait=2.0):
    stop()
    if _thread is not None:
        _thread.join(wait)
    stop_worker()


def _work(told=None):
    try:
        import background
        background.lower_this_thread()
    except Exception:
        pass
    try:
        build(say=lambda s, done=None, total=None: (_note(now=s, **({} if done is None else {"done": done, "total": total})),
                                                    told and told(s, done, total)))
        end = {"state": "done"}
    except download.Cancelled:
        end = {"state": "stopped"}
    except (ModelError, OSError, subprocess.SubprocessError, ValueError) as e:
        end = {"state": "failed", "error": _in_words(e)}
    finally:
        shutil.rmtree(tmp_dir(), ignore_errors=True)
    # said only now (a0.8.8): once it is, Go on may begin, and the folder put away after it was the new install's
    _note(now="", **end)


def _in_words(e):
    """An error as a sentence a person can act on."""
    if isinstance(e, ModelError):
        return str(e)
    if isinstance(e, download.Mismatch):
        return ("A file arrived different from the one Parseh knows, and it was thrown away. Go on fetches it again; "
                "if it happens again, the server sent something else.")
    import urllib.error
    if isinstance(e, urllib.error.HTTPError):
        return ("The server answered %d %s. What arrived is kept: Go on fetches the rest, later."
                % (e.code, e.reason or ""))
    if isinstance(e, (urllib.error.URLError, OSError)) and not isinstance(e, PermissionError) \
            and getattr(e, "errno", None) not in (28,):
        why = getattr(e, "reason", None) or e
        return ("The download stopped (%s). Check the internet connection; what arrived is kept, and Go on fetches "
                "the rest." % str(why)[:200])
    if getattr(e, "errno", None) == 28:
        return "The disk is full. Free some space, then Go on: what arrived is kept."
    return str(e)[:400]


def _room(needed):
    """Refuse, in words, an install the disk cannot hold."""
    parent = FOLDER if os.path.isdir(FOLDER) else os.path.dirname(FOLDER)
    try:
        free = shutil.disk_usage(parent).free
    except OSError:
        return
    if free < needed + DISK_MARGIN:
        raise ModelError("The disk has %s free, and the sentence model needs about %s. Free some space, then Install "
                         "again." % (download.size_text(free), download.size_text(needed + DISK_MARGIN)))


def build(say=print):
    """The program, then the model.  Each file whole or absent; Stop keeps what arrived and the next run goes on
    from it."""
    stop_worker()
    os.makedirs(tmp_dir(), exist_ok=True)
    s = sizes()
    need_runtime = not runtime_here()
    files = [(n, u, b, h) for n, u, b, h in wheels()] if need_runtime else []
    model_files = [(n,) + pins.MODEL_FILES[n] for n in pins.MODEL_FILES if not _file_here(n)]
    total = sum(f[2] for f in files) + sum(f[2] for f in model_files)
    have = s["have"]
    kept = s["kept"] or s["kept_fallback"] or 0
    _room(max(total - have, 0) + (kept if need_runtime else 0))
    base = [0]                                          # bytes of the files already finished in this run
    for name, url, size, sha in files:
        dest = os.path.join(wheels_dir(), name)
        if not _whole(dest, size):
            _fetch(url, dest, sha, size, "Fetching PyTorch and transformers", base, total, say)
        base[0] += size
    if need_runtime:
        _install_runtime(files, say, base[0], total)
    for name, sha, size in model_files:
        dest = os.path.join(model_dir(), *name.split("/"))
        _fetch(pins.MODEL_URL % {"repo": pins.MODEL_REPO, "revision": pins.MODEL_REVISION, "file": name},
               dest, sha, size, "Fetching the model (LaBSE)", base, total, say)
        base[0] += size
    _write_json(os.path.join(model_dir(), MODEL_MARK),
                {"repo": pins.MODEL_REPO, "revision": pins.MODEL_REVISION, "licence": pins.MODEL_LICENCE,
                 "credit": pins.MODEL_CREDIT, "files": sorted(pins.MODEL_FILES)})
    say("Done", total, total)


def _fetch(url, dest, sha, size, line, base, total, say):
    if _cancel.is_set():
        raise download.Cancelled()

    def progress(done, _whole_size, _phase):
        say("%s: %s of %s" % (line, download.size_text(base[0] + done), download.size_text(total)), base[0] + done, total)
    say(line, base[0] + download.leftover(dest), total)
    download.fetch(url, dest, cancel=_cancel, sha256=sha, size=size, limit=size + 1, progress=progress,
                   headers={"User-Agent": project.agent(version.VERSION)})


def _write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def _pip_env():
    return dict(os.environ, TMPDIR=tmp_dir(), TEMP=tmp_dir(), TMP=tmp_dir(), PIP_NO_INPUT="1",
                PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_NO_CACHE_DIR="1", PYTHONNOUSERSITE="1")


def _run(args, say, what):
    """One program of the environment -> its output, or ModelError with the line that says why."""
    global _pip
    if _cancel.is_set():
        raise download.Cancelled()
    _pip = subprocess.Popen(args, cwd=tmp_dir(), env=_pip_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, errors="replace")
    out = _pip.communicate()[0]
    code, _pip = _pip.returncode, None
    if _cancel.is_set():
        raise download.Cancelled()
    if code:
        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        useful = [ln for ln in lines if "rror" in ln] or lines[-1:]
        raise ModelError("%s stopped: %s" % (what, useful[-1][:300] if useful else "no message"))
    return out


def _install_runtime(files, say, done, total):
    """The environment, made again from nothing (a half-installed one is not worth mending), and the checked wheels
    put in it with the network shut."""
    say("Making the model's environment", done, total)
    shutil.rmtree(runtime_dir(), ignore_errors=True)
    venv.EnvBuilder(with_pip=True).create(runtime_dir())
    req = os.path.join(tmp_dir(), "wheels.txt")
    with open(req, "w", encoding="utf-8") as f:
        for name, _url, _size, sha in files:
            f.write("%s --hash=sha256:%s\n" % (os.path.join(wheels_dir(), name), sha))
    say("Installing PyTorch and transformers (a minute or two)", done, total)
    _run([python(), "-m", "pip", "install", "--no-index", "--no-deps", "--require-hashes", "--only-binary=:all:",
          "-r", req], say, "Installing PyTorch")
    say("Checking that PyTorch starts", done, total)
    got = _run([python(), "-I", "-c", "import torch, transformers; print(torch.__version__, transformers.__version__)"],
               say, "PyTorch").split()
    if len(got) < 2 or got[-2].split("+")[0] != pins.TORCH_VERSION or got[-1] != pins.TRANSFORMERS_VERSION:
        raise ModelError("PyTorch started as another version than the one Parseh fetched (%s)." % " ".join(got)[:80])
    _write_json(os.path.join(runtime_dir(), RUNTIME_MARK),
                {"generation": pins.GENERATION, "platform": platform_key(), "torch": pins.TORCH_VERSION,
                 "transformers": pins.TRANSFORMERS_VERSION})
    shutil.rmtree(wheels_dir(), ignore_errors=True)


def remove():
    """The whole sentmodel/ folder -> True.  Nothing else is ever touched."""
    if running():
        raise ModelError("The model is being installed: stop it first.")
    if in_use():
        raise ModelError("A Words pack is being built with the model now. Remove it once that is done.")
    stop_worker()
    shutil.rmtree(FOLDER, ignore_errors=True)
    if os.path.exists(FOLDER):
        raise ModelError("Some of %s could not be removed: a program may still hold a file in it." % FOLDER)
    return True


# ---------------------------------------------------------------- the program that runs it

_USE = {"n": 0}
_USE_LOCK = threading.Lock()


def in_use():
    with _USE_LOCK:
        return _USE["n"] > 0


def threads():
    """The worker's CPU threads: fixed for this computer, so that the same input gives the same output."""
    return max(1, min(8, os.cpu_count() or 1))


class _Worker:
    """lib/sentmodelworker.py: one program, the model loaded once, one request at a time."""

    def __init__(self):
        self.lock = threading.Lock()
        self.process = None

    def alive(self):
        return self.process is not None and self.process.poll() is None

    def _start(self):
        env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                   TOKENIZERS_PARALLELISM="false", OMP_NUM_THREADS=str(threads()), MKL_NUM_THREADS=str(threads()),
                   PYTHONNOUSERSITE="1")
        self.process = subprocess.Popen(
            [python(), "-I", "-u", "-W", "ignore", WORKER, model_dir(), str(threads())],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
            start_new_session=os.name != "nt")
        threading.Thread(target=self._drain, args=(self.process,), daemon=True, name="sentmodel-err").start()

    def _drain(self, proc):
        self.err = []
        try:
            for line in proc.stderr:
                self.err = (self.err + [line.decode("utf-8", "replace").strip()])[-20:]
        except (OSError, ValueError):
            pass

    def ask(self, body, seconds, cancel=None):
        with self.lock:
            if not self.alive():
                try:
                    self._start()
                except OSError as e:
                    raise ModelError("The sentence model's program could not start: %s" % e)
            answer, done, proc = {}, threading.Event(), self.process

            def read():
                try:
                    line = proc.stdout.readline(MAX_LINE)
                    answer.update(json.loads(line) if line else {"ok": False, "error": "it stopped"})
                except (OSError, ValueError) as e:
                    answer.update(ok=False, error=str(e))
                done.set()
            try:
                proc.stdin.write((json.dumps(body, ensure_ascii=True) + "\n").encode())
                proc.stdin.flush()
            except (OSError, ValueError) as e:
                self._stop()
                raise ModelError("The sentence model's program stopped: %s" % e)
            threading.Thread(target=read, daemon=True, name="sentmodel-read").start()
            until = time.monotonic() + seconds
            while not done.wait(0.25):
                if download.stopped(cancel):
                    self._stop()
                    raise download.Cancelled()
                if time.monotonic() > until:
                    self._stop()
                    raise ModelError("The sentence model gave no answer in %d seconds." % seconds)
            if answer.get("error") == "it stopped":
                tail = " ".join(getattr(self, "err", [])[-3:])
                self._stop()
                raise ModelError("The sentence model's program stopped%s." % (": " + tail[-300:] if tail else ""))
        if not answer.get("ok"):
            raise ModelError(answer.get("error") or "no answer")
        return answer

    def _stop(self):
        p, self.process = self.process, None
        if p is not None:
            try:
                p.stdin.close()
            except OSError:
                pass
            try:
                p.terminate()
                p.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    p.kill()
                    p.wait(5)
                except (OSError, subprocess.TimeoutExpired):
                    pass
            for pipe in (p.stdout, p.stderr):
                try:
                    pipe.close()
                except OSError:
                    pass

    def stop(self):
        with self.lock:
            self._stop()


WORKER_PROGRAM = _Worker()


def stop_worker():
    """Asked at shutdown, at the end of a build, and before anything in sentmodel/ is replaced."""
    WORKER_PROGRAM.stop()


def begin_use():
    with _USE_LOCK:
        _USE["n"] += 1


def end_use():
    with _USE_LOCK:
        _USE["n"] = max(0, _USE["n"] - 1)
        last = _USE["n"] == 0
    if last:
        stop_worker()


# ---------------------------------------------------------------- moving a pin (a developer's)

PIP_PLATFORMS = {
    "linux x86_64": ["manylinux2014_x86_64"] + ["manylinux_2_%d_x86_64" % n for n in (17, 24, 27, 28)],
    "linux aarch64": ["manylinux2014_aarch64"] + ["manylinux_2_%d_aarch64" % n for n in (17, 24, 27, 28)],
    "macOS arm64": ["macosx_%s_arm64" % v for v in ("11_0", "12_0", "13_0", "14_0")]
                   + ["macosx_%s_universal2" % v for v in ("10_9", "11_0")],
    "windows amd64": ["win_amd64"],
}
EXTRA = {"windows amd64": ["colorama"]}     # wanted there only (tqdm's and typer's markers), not seen from Linux
PYTORCH_INDEX = "https://download.pytorch.org/whl/cpu"


def measure(torch_version, transformers_version, say=print):
    """The WHEELS and MODEL_FILES blocks of lib/sentmodelpins.py for these versions, measured from the indexes.
    The closure is resolved once for Linux (whose markers pip reads), then each computer's files are named by an
    exact, dependency-free resolution of the same list for its own platform tags; sizes are asked of the servers."""
    import tempfile
    import urllib.request
    with tempfile.TemporaryDirectory() as tmp:
        def resolve(key, reqs, deps):
            report = os.path.join(tmp, "r.json")
            args = [sys.executable, "-m", "pip", "install", "--dry-run", "--ignore-installed", "--quiet",
                    "--report", report, "--only-binary=:all:", "--python-version", pins.RUNTIME_PYTHON,
                    "--implementation", "cp", "--target", os.path.join(tmp, "t"), "--index-url", PYTORCH_INDEX,
                    "--extra-index-url", "https://pypi.org/simple"]
            for p in PIP_PLATFORMS[key]:
                args += ["--platform", p]
            if not deps:
                args.append("--no-deps")
            subprocess.run(args + reqs, check=True)
            with open(report, encoding="utf-8") as f:
                return json.load(f)["install"]
        closure = resolve("linux x86_64", ["torch==%s" % torch_version, "transformers==%s" % transformers_version],
                          True)
        names = sorted("%s==%s" % (i["metadata"]["name"], i["metadata"]["version"].split("+")[0]) for i in closure)
        out = {}
        for key in PIP_PLATFORMS:
            say("resolving for %s" % key, file=sys.stderr)
            rows = []
            for i in resolve(key, names + EXTRA.get(key, []), False):
                url = i["download_info"]["url"]
                sha = i["download_info"]["archive_info"]["hashes"]["sha256"]
                size = download.probe(url)
                if not size:
                    raise ModelError("no size for %s" % url)
                rows.append((url.rsplit("/", 1)[-1].replace("%2B", "+"), url, size, sha))
            out[key] = sorted(rows)
        api = "https://huggingface.co/api/models/%s/revision/%s?blobs=true" % (pins.MODEL_REPO, pins.MODEL_REVISION)
        with urllib.request.urlopen(urllib.request.Request(api, headers={"User-Agent": "Parseh measure"}), timeout=60) as r:
            siblings = {s["rfilename"]: s for s in json.load(r)["siblings"]}
        files = {}
        for name in pins.MODEL_FILES:
            s = siblings[name]
            sha = (s.get("lfs") or {}).get("sha256")
            if not sha:
                url = pins.MODEL_URL % {"repo": pins.MODEL_REPO, "revision": pins.MODEL_REVISION, "file": name}
                with urllib.request.urlopen(url, timeout=60) as r:
                    sha = hashlib.sha256(r.read()).hexdigest()
            files[name] = (sha, s["size"])
    lines = ["WHEELS = {"]
    for key, rows in out.items():
        lines.append("    %r: (" % key)
        lines += ["        (%r,\n         %r,\n         %d, %r)," % r for r in rows]
        lines.append("    ),")
    lines.append("}")
    lines.append("MODEL_FILES = {")
    lines += ["    %r: (%r, %d)," % (n, sha, size) for n, (sha, size) in files.items()]
    lines.append("}")
    return "\n".join(lines)


def _cli(argv):
    if not argv:
        print(json.dumps(status(), indent=1, ensure_ascii=False))
        return 0
    try:
        if argv == ["get"]:
            why = cannot_run()
            if why:
                raise ModelError(why)
            build(say=lambda s, done=None, total=None: print(s))
        elif argv == ["remove"]:
            remove()
        elif argv[0] == "measure" and len(argv) == 3:
            print(measure(argv[1], argv[2]))
        else:
            print(__doc__)
            return 2
    except ModelError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_cli(sys.argv[1:]))
