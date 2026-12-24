#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The translators that run in CTranslate2 on this computer: their program, their worker, their files (a0.8.3).

WHAT THIS IS.  The common part of every translator whose models CTranslate2 runs (a provider of
lib/translators.py with `runs: "server"`): it names no translator, no model and no maker -- each provider's own
module does, and hands this one a folder and the style of its model.

ONE PROGRAM, NOT TWO.  The speech program (lib/getstt.py: stt/runtime/<generation>-<python>/, hash-pinned
wheels, CTranslate2 among them) is the program these translators run in.  What they need beyond speech,
SentencePiece, is in the same pinned list (getstt.TRANSLATE_REQUIRED).  A person who never installed speech
gets the program with the first translator's Get, its size said first by the translator's plan, and no speech
model with it; a person whose program an earlier Parseh made gets the one small addition.

THE WORKER (lib/ct2worker.py) is a child process, as the analyzers' (lib/getanalysis.py) and speech's are: it
is started the first time a sentence is asked for, holds ONE model, keeps it while it is used, and ends after
IDLE_MINUTES without a sentence, which gives its memory back.  A sentence for another model ends it and starts
it again with that one.  Before a model is loaded, the memory it needs (the provider's `memory`) is compared
with what this computer has free, and where it will not fit nothing is loaded and the reason is said in a
sentence (Refused) -- which reaches the page as the error of POST /mt/api/translate, the seam's fall-back to
the next translator, and a line of the fault log.  Its process is registered with lib/getstt.py's children, so
stopping Parseh stops it (getstt.stop_all); a server killed outright closes the worker's stdin, and it ends.
It never runs in the app mode: an embedded Python starts no other program (docs/app.md).

THE FILES of a model are fetched through lib/download.py -- size said first, stoppable, resumed, each file
checked against the size and SHA-256 pinned in the provider's module at a repository's commit -- into
<folder>.part/, which becomes <folder> by one rename when the last file is in and its meta.json written.
"""
import io
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import download       # noqa: E402  resumable, stoppable, and says how far
import project        # noqa: E402  who is asking: UA
import version        # noqa: E402

WORKER = os.path.join(HERE, "ct2worker.py")
HF_URL = "https://huggingface.co/%(repo)s/resolve/%(revision)s/%(file)s"
UA = project.agent(version.VERSION)

# ---------------------------------------------------------------- how a sentence is translated
# Every number the worker uses, with its default beside it.  They are the published remedies for what these
# sentence models do wrong on short input (a sentence continued, a phrase repeated): beam search, a cap on the
# answer's length in proportion to the sentence's, and a bar on repeated runs of pieces.
IDLE_MINUTES = 10           # default 10: a model nobody asked of for this long is let go, its memory given back
BEAM_SIZE = 4               # default 4: beam search, so the same sentence gets the same answer every time
LENGTH_RATIO = 2.0          # default 2.0: the answer is at most twice the sentence's pieces...
LENGTH_EXTRA = 10           # default 10: ...and ten more, so a two-word sentence may still become five words
LENGTH_CAP = 512            # default 512: and never more than this many pieces
NO_REPEAT_NGRAM = 4         # default 4: no run of four pieces twice in one answer
MAX_INPUT_PIECES = 256      # default 256: a longer sentence is read up to there (the models learnt on sentences)
COPY_GUARD = True           # default True: an answer that is the sentence itself with more beside it (the sentence
                            # copied, then translated: English to Japanese did it on the drive of 2026-12-11) gives
                            # way to the next answer of the beam
THREADS = 4                 # default 4: fixed, so every answer is made the same way; fewer where the computer
                            # has fewer cores
COMPUTE = "int8"            # default int8: the processor, 8-bit weights (the smallest in memory)
MEMORY_MARGIN = 256_000_000  # default 256 MB: left free beside the model, for the rest of the computer
LOAD_SECONDS = 300          # default 300: how long a model may take to load before the worker is given up
SENTENCE_SECONDS = 60       # default 60: and each sentence of an ask, at most, before it is


class Refused(Exception):
    """A translator that cannot run here now, in a sentence a person can read (no memory, no program).

    `facts` says the same for a page to act on (a0.8.4, the refusal in the reader): {"kind": "memory", "need":
    bytes it needs with the margin, "free": bytes free now} for the memory rule, {"kind": "program"} for a program
    that is not there or cannot start, {"kind": "app"} in the app mode.  The page links the memory one to the
    pair's row of Settings -> Reading help and names a smaller translator for the pair (lib/mt.js failure)."""

    def __init__(self, sentence, **facts):
        super().__init__(sentence)
        self.facts = facts


def _mb(n):
    return ("%.1f GB" % (n / 1e9)) if n >= 1e9 else ("%d MB" % max(1, round(n / 1e6)))


def app_mode():
    try:
        import appmode
        return bool(appmode.on())
    except Exception:                                          # noqa: BLE001
        return False


def present():
    """Do these translators exist on this machine: everywhere but the app mode."""
    return not app_mode()


# ---------------------------------------------------------------- the memory there is
def free_memory():
    """Bytes of memory a new program could have now, where the system says (Linux, macOS, Windows), else None.
    (lib/latexbatch.py's available_mb says Linux and Windows; this one says macOS too.)"""
    try:
        if sys.platform.startswith("linux"):
            with io.open("/proc/meminfo", encoding="ascii") as fh:
                for line in fh:
                    if line.startswith("MemAvailable:"):
                        return int(line.split()[1]) * 1024
        elif os.name == "nt":
            import ctypes

            class Memory(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong),
                            ("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong),
                            ("ptotal", ctypes.c_ulonglong), ("pfree", ctypes.c_ulonglong),
                            ("vtotal", ctypes.c_ulonglong), ("vfree", ctypes.c_ulonglong),
                            ("xfree", ctypes.c_ulonglong)]
            m = Memory()
            m.length = ctypes.sizeof(Memory)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return int(m.free)
        elif sys.platform == "darwin":
            # what vm_stat counts as free, inactive, speculative and purgeable: what the system hands a
            # new program without pushing anything out to disk
            out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=10).stdout
            size = 4096
            pages = {}
            for line in out.splitlines():
                if "page size of" in line:
                    size = int(line.split("page size of")[1].split()[0])
                elif ":" in line:
                    k, _, v = line.partition(":")
                    v = v.strip().rstrip(".")
                    if v.isdigit():
                        pages[k.strip()] = int(v)
            got = sum(pages.get(k, 0) for k in ("Pages free", "Pages inactive", "Pages speculative",
                                                 "Pages purgeable"))
            return got * size if got else None
    except (OSError, ValueError, AttributeError, IndexError, subprocess.SubprocessError):
        pass
    return None


# THE MAC CHECK'S SWITCH (a0.8.4, TODOs/PROMPT-a0.8.4-translator-refusal-in-the-reader.md 3.3): while a file of
# this name is in Parseh's mt/ folder, the memory rule says in the log what it would have refused, and loads the
# model all the same.  For the owner's one check on macOS (is vm_stat's count too low where the system would make
# room?), made by hand in the folder; never offered on a page, and nothing in Parseh makes it.  Removed, the rule is
# back at the next sentence.
TRY_ANYWAY = "memory-rule-off.txt"


def _try_anyway():
    try:
        import translators
        return os.path.isfile(os.path.join(translators.MT_DIR, TRY_ANYWAY))
    except Exception:                                          # noqa: BLE001
        return False


def memory_sentence(name, need, free, where=""):
    """The memory rule's sentence: `need` with the margin, `free` now; `where` names another computer (a job
    between computers: "bruno-mac"), "" this one."""
    if where:
        return ("On %s, %s needs about %s of memory while it works, and %s has %s free now. Close a program or two "
                "there and ask again, or use another translator for this pair." % (where, name, _mb(need), where,
                                                                                     _mb(free)))
    return ("%s needs about %s of memory while it works, and this computer has %s free now. Close a program "
            "or two and ask again, or use another translator for this pair." % (name, _mb(need), _mb(free)))


def memory_check(need, name):
    """None where a model that needs `need` bytes fits (or where the system does not say what is free: it is
    tried), else Refused(sentence, kind="memory", need=need with the margin, free=free now)."""
    free = free_memory()
    if not need or free is None or free >= need + MEMORY_MARGIN:
        return None
    return Refused(memory_sentence(name, need + MEMORY_MARGIN, free), kind="memory", need=need + MEMORY_MARGIN,
                   free=free)


def memory_refusal(need, name):
    """The sentence refusing to load a model that needs `need` bytes, or "" where it fits (or where the
    system does not say what is free: it is tried)."""
    e = memory_check(need, name)
    return str(e) if e else ""


# ---------------------------------------------------------------- the program it runs in
def _getstt():
    import getstt
    return getstt


def runtime_path():
    """The program's folder, to put on the worker's path, or None while it is not ready for translating."""
    g = _getstt()
    return g.runtime_folder() if g.translating_ready() else None


def ready():
    """Can a translator of this kind run here now (the program and its addition are in place)?"""
    return not app_mode() and runtime_path() is not None


def why_not():
    """Why the program cannot be had on this computer, in a sentence, or ""."""
    if app_mode():
        return "It runs a program of its own, which the app does not."
    return _getstt().unavailable_reason()


def runtime_plan():
    """(download, kept) of what is still to come of the program: (0, 0) where it is ready."""
    return _getstt().translating_plan()


def get_runtime(say, progress, cancel, base=0, whole=None):
    return _getstt().get_translating(say=say, progress=progress, cancel=cancel, base=base, whole=whole)


# ---------------------------------------------------------------- the worker
def _threads():
    try:
        cores = _getstt().physical_cores() or os.cpu_count() or 1
    except Exception:                                          # noqa: BLE001
        cores = os.cpu_count() or 1
    return max(1, min(THREADS, cores))


def _spec(folder, style):
    return {"folder": folder, "style": style, "threads": _threads(), "compute": COMPUTE, "beam": BEAM_SIZE,
            "ratio": LENGTH_RATIO, "extra": LENGTH_EXTRA, "cap": LENGTH_CAP, "no_repeat": NO_REPEAT_NGRAM,
            "max_input": MAX_INPUT_PIECES, "copy_guard": COPY_GUARD}


def _env(where):
    env = dict(os.environ)
    for k in ("PYTHONHOME", "PYTHONSTARTUP"):
        env.pop(k, None)
    env.update({"PYTHONPATH": where, "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONSAFEPATH": "1", "PYTHONIOENCODING": "utf-8", "HF_HUB_OFFLINE": "1",
                "HF_HUB_DISABLE_TELEMETRY": "1", "TOKENIZERS_PARALLELISM": "false",
                "OMP_NUM_THREADS": str(_threads())})
    return env


def _popen_kwargs():
    """Its own process group (stopped as a group; no console window on Windows) -- and NOT getstt's death signal:
    Linux sends that when the THREAD that started the child ends, and this child outlives the request that
    started it.  It ends with the server another way: its stdin is the server's pipe, and when the server is
    gone, killed or not, the pipe closes and the worker's loop ends (lib/ct2worker.py)."""
    if os.name == "nt":
        return {"creationflags": (getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                                  | getattr(subprocess, "CREATE_NO_WINDOW", 0))}
    return {"start_new_session": True}


class _Worker:
    """lib/ct2worker.py: one model at a time."""

    def __init__(self):
        self.lock = threading.Lock()
        self.process = None
        self.folder = None          # the model it holds
        self.last = 0.0
        self.timer = None
        self.loads = 0              # how many times a model was loaded (the tests count them)
        self.timing = None          # (name, seconds to load) while the first answer of a rule set aside is due

    def alive(self):
        return self.process is not None and self.process.poll() is None

    def _read(self, proc, seconds):
        answer = {}
        done = threading.Event()

        def read():
            try:
                line = proc.stdout.readline()
                answer.update(json.loads(line) if line else {"ok": False, "error": "it stopped"})
            except (OSError, ValueError) as e:
                answer.update(ok=False, error=str(e))
            done.set()
        threading.Thread(target=read, daemon=True, name="ct2-read").start()
        if not done.wait(seconds):
            return {"ok": False, "error": "no answer in %d seconds" % seconds, "late": True}
        return answer

    def _send(self, proc, body):
        proc.stdin.write(json.dumps(body, ensure_ascii=True) + "\n")
        proc.stdin.flush()

    def _start(self, folder, style, need, name):
        if app_mode():
            raise Refused("%s runs a program of its own, which the app does not." % name, kind="app")
        where = runtime_path()
        if not where:
            raise Refused("The program %s runs in is not installed: get it again from Settings, Reading help."
                          % name, kind="program")
        said = memory_check(need, name)
        anyway = bool(said) and _try_anyway()
        if said and not anyway:
            raise said
        if anyway:
            # the Mac check: what was refused, said, and the model loaded all the same (TRY_ANYWAY)
            sys.stderr.write("[translators] the memory rule is set aside (%s in mt/): it would have said: %s\n"
                             % (TRY_ANYWAY, said))
            sys.stderr.flush()
        started = time.monotonic()
        g = _getstt()
        try:
            proc = subprocess.Popen([sys.executable, "-B", "-u", WORKER], stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=_env(where),
                                    text=True, encoding="utf-8", errors="replace", bufsize=1,
                                    cwd=HERE, **_popen_kwargs())
        except OSError as e:
            raise Refused("The translators' program could not start (%s)." % e, kind="program")
        g.track(proc)
        self.process, self.folder = proc, folder
        try:
            self._send(proc, _spec(folder, style))
        except (OSError, ValueError) as e:
            self._stop()
            raise RuntimeError("the translators' program stopped: %s" % e)
        got = self._read(proc, LOAD_SECONDS)
        if not got.get("ok"):
            self._stop()
            if anyway:
                sys.stderr.write("[translators] %s did not load with the memory rule set aside: %s\n"
                                 % (name, got.get("error") or "no answer"))
                sys.stderr.flush()
            raise RuntimeError("the model could not be loaded: %s" % (got.get("error") or "no answer"))
        self.loads += 1
        # how long the load took, said where the rule was set aside (the Mac check reads it in the log); the first
        # sentence's time is said after it is answered
        self.timing = (name, time.monotonic() - started) if anyway else None

    def translate(self, folder, style, need, name, sentences, source_prefix=(), target_prefix=()):
        with self.lock:
            if self.alive() and self.folder != folder:
                self._stop()                      # one model in memory at a time
            if not self.alive():
                self._stop()
                self._start(folder, style, need, name)
            proc = self.process
            asked = time.monotonic()
            try:
                self._send(proc, {"sentences": list(sentences), "source_prefix": list(source_prefix),
                                  "target_prefix": list(target_prefix)})
            except (OSError, ValueError) as e:
                self._stop()
                raise RuntimeError("the translators' program stopped: %s" % e)
            got = self._read(proc, SENTENCE_SECONDS * max(1, len(sentences)))
            if got.get("late") or got.get("error") == "it stopped":
                self._stop()
            self.last = time.monotonic()
            self._arm()
            if self.timing:
                sys.stderr.write("[translators] %s loaded in %.1f s with the memory rule set aside; its first "
                                 "answer (%d sentence%s) took %.1f s more: %s\n"
                                 % (self.timing[0], self.timing[1], len(sentences), "" if len(sentences) == 1
                                    else "s", self.last - asked, "answered" if got.get("ok") else "failed"))
                sys.stderr.flush()
                self.timing = None
        if not got.get("ok"):
            raise RuntimeError(got.get("error") or "no answer")
        texts = got.get("texts")
        if not isinstance(texts, list) or len(texts) != len(sentences):
            raise RuntimeError("the translators' program answered out of turn")
        return [str(t or "") for t in texts]

    def translate_n(self, folder, style, need, name, sentences, n, prefixes, source_prefix=(), target_prefix=()):
        """lib/ct2worker.py's request for several answers, under the same lock: [[(text, score)]] per sentence."""
        with self.lock:
            if self.alive() and self.folder != folder:
                self._stop()
            if not self.alive():
                self._stop()
                self._start(folder, style, need, name)
            proc = self.process
            try:
                self._send(proc, {"sentences": list(sentences), "hypotheses": n,
                                  "prefix_text": None if prefixes is None else list(prefixes),
                                  "source_prefix": list(source_prefix), "target_prefix": list(target_prefix)})
            except (OSError, ValueError) as e:
                self._stop()
                raise RuntimeError("the translators' program stopped: %s" % e)
            got = self._read(proc, SENTENCE_SECONDS * max(1, len(sentences)))
            if got.get("late") or got.get("error") == "it stopped":
                self._stop()
            self.last = time.monotonic()
            self._arm()
        if not got.get("ok"):
            raise RuntimeError(got.get("error") or "no answer")
        out = got.get("answers")
        if not isinstance(out, list) or len(out) != len(sentences):
            raise RuntimeError("the translators' program answered out of turn")
        return [[(str(t or ""), float(sc)) for t, sc in a] for a in out]

    def score(self, folder, style, need, name, items, source_prefix=(), target_prefix=(), eos=True, per_piece=False):
        """lib/ct2worker.py's score request, by the same program and the same model as translate's, under the same
        lock: [(source, target)] -> [(log-probability, pieces counted)]."""
        with self.lock:
            if self.alive() and self.folder != folder:
                self._stop()
            if not self.alive():
                self._stop()
                self._start(folder, style, need, name)
            proc = self.process
            try:
                self._send(proc, {"score": [{"source": a, "target": b} for a, b in items],
                                  "source_prefix": list(source_prefix), "target_prefix": list(target_prefix),
                                  "eos": bool(eos), "per_piece": bool(per_piece)})
            except (OSError, ValueError) as e:
                self._stop()
                raise RuntimeError("the translators' program stopped: %s" % e)
            got = self._read(proc, SENTENCE_SECONDS * max(1, (len(items) + 15) // 16))
            if got.get("late") or got.get("error") == "it stopped":
                self._stop()
            self.last = time.monotonic()
            self._arm()
        if not got.get("ok"):
            raise RuntimeError(got.get("error") or "no answer")
        out = got.get("scores")
        if not isinstance(out, list) or len(out) != len(items):
            raise RuntimeError("the translators' program answered out of turn")
        if per_piece:
            return [(float(x[0]), int(x[1]), [float(v) for v in x[2]], [(int(a), int(b)) for a, b in x[3]])
                    for x in out]
        return [(float(a), int(n)) for a, n in out]

    def _arm(self):
        if self.timer is not None:
            self.timer.cancel()
        self.timer = threading.Timer(IDLE_MINUTES * 60, self._idle)
        self.timer.daemon = True
        self.timer.start()

    def _idle(self):
        with self.lock:
            if self.alive() and time.monotonic() - self.last >= IDLE_MINUTES * 60 - 1:
                self._stop()

    def _stop(self):
        p, self.process, self.folder = self.process, None, None
        if p is None:
            return
        g = _getstt()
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
        try:
            p.stdout.close()
        except OSError:
            pass
        g.untrack(p)

    def stop(self, folder=None):
        """End the program -- or only if it holds `folder` (a model about to be removed)."""
        with self.lock:
            if folder is not None and self.folder is not None and \
                    os.path.normcase(os.path.abspath(self.folder)) != os.path.normcase(os.path.abspath(folder)):
                return
            self._stop()
            if self.timer is not None:
                self.timer.cancel()
                self.timer = None


WORKER_PROGRAM = _Worker()


def translate(folder, style, need, name, sentences, source_prefix=(), target_prefix=()):
    """[sentence] -> [its translation], by the model in `folder` (style "pieces" or "tokenizer"), which needs
    `need` bytes of memory.  Refused: it cannot run here now, in a sentence; RuntimeError: it failed."""
    if not sentences:
        return []
    return WORKER_PROGRAM.translate(folder, style, need, name, sentences, source_prefix, target_prefix)


def translate_n(folder, style, need, name, sentences, n=4, prefixes=None, source_prefix=(), target_prefix=()):
    """[sentence] -> [[(answer, score)] up to n, in the beam's order] (a0.8.7, lib/glossown.py); `prefixes`: one text
    in the target language per sentence that every answer is forced to begin with, taken off the answers.  Refused and
    RuntimeError as translate's."""
    if not sentences:
        return []
    return WORKER_PROGRAM.translate_n(folder, style, need, name, sentences, n, prefixes, source_prefix, target_prefix)


def score(folder, style, need, name, items, source_prefix=(), target_prefix=(), eos=True, per_piece=False):
    """[(source, target)] -> [(the sum of the target's log-probabilities, how many pieces)], by the model in `folder`
    (a0.8.7, lib/glossscore.py).  `eos` False: the closing "</s>" is not counted (a phrase, not a sentence's end).
    per_piece: [(sum, n, [log p of each piece], [(start, end) of each piece in the target])].
    Refused and RuntimeError as translate's."""
    if not items:
        return []
    return WORKER_PROGRAM.score(folder, style, need, name, items, source_prefix, target_prefix, eos, per_piece)


def stop(folder=None):
    """The worker ended (the server stops, the program or a model is taken away)."""
    WORKER_PROGRAM.stop(folder)


def loaded():
    """The folder of the model in memory now, or None."""
    w = WORKER_PROGRAM
    return w.folder if w.alive() else None


# ---------------------------------------------------------------- a model's files
def files_size(files):
    """The bytes of a pin's files: {name: (sha256, size)}."""
    return sum(size for _sha, size in files.values())


def part_bytes(part):
    try:
        return sum(os.path.getsize(os.path.join(part, n)) for n in os.listdir(part)
                   if not n.endswith(".part.json"))
    except OSError:
        return 0


def folder_size(d):
    total = 0
    for here, _dirs, names in os.walk(d):
        for n in names:
            try:
                total += os.path.getsize(os.path.join(here, n))
            except OSError:
                pass
    return total


def model_ready(folder, files):
    """Are a model's files all here, by name and size, with its meta.json (the last thing written)?  Sizes,
    not hashes: every file was hashed when it came."""
    if not os.path.isfile(os.path.join(folder, "meta.json")):
        return False
    for name, (_sha, size) in files.items():
        try:
            if os.path.getsize(os.path.join(folder, name)) != size:
                return False
        except OSError:
            return False
    return True


def about(folder):
    try:
        with io.open(os.path.join(folder, "meta.json"), encoding="utf-8") as f:
            got = json.load(f)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def plan(folder, files):
    """lib/download.py's plan() of getting a model into `folder`: its files, and the program where it is
    still to come; nothing is asked of any server (the sizes are pinned)."""
    if why_not():
        return download.plan(None)
    here = model_ready(folder, files)
    size = 0 if here else files_size(files)
    have = 0 if here else part_bytes(folder + ".part")
    rt_dl, rt_kept = runtime_plan()
    if rt_dl is None:
        return download.plan(None)
    kept = files_size(files) + (rt_kept or 0)
    out = download.plan(size + rt_dl, measured=True, kept=kept, have=have,
                        peak=max(size - have, 0) + (rt_dl or 0) + (rt_kept or 0))
    # the program's share, said apart by the pages (lookuppage sizeLine): got once for every translator that needs
    # it and for speech, and not removed with a model -- so getting a model back is the model alone
    out["program"], out["program_kept"] = int(rt_dl or 0), int(rt_kept or 0)
    return out


def build(folder, repo, revision, files, meta, say=print, progress=None, cancel=None):
    """Get a model: the program first where it is still to come, then each pinned file -- all of it on ONE
    bar.  Resumed: a file already here whole is not fetched again, a cut one carries on.  -> bytes kept."""
    reason = why_not()
    if reason:
        raise SystemExit("ct2translate: %s" % reason)
    rt_dl, _rt_kept = runtime_plan()
    if rt_dl is None:
        raise SystemExit("ct2translate: %s" % (_getstt().unavailable_reason()
                                               or "there is no program for this kind of computer"))
    whole = files_size(files) + (rt_dl or 0)
    base = 0
    if rt_dl:
        say("  the program the translators run in (the speech program, without a speech model)")
        get_runtime(say, progress, cancel, base=0, whole=whole)
        base = rt_dl
    if model_ready(folder, files):
        say("  the model is already here")
        return folder_size(folder)
    part = folder + ".part"
    os.makedirs(part, exist_ok=True)
    keep = set()
    for n in files:
        keep.update((n, n + ".part", n + ".part.json"))
    for n in os.listdir(part):
        if n not in keep:
            _rm(os.path.join(part, n))
    before = 0
    for name, (sha, size) in sorted(files.items(), key=lambda kv: kv[1][1]):
        dest = os.path.join(part, name)
        say("    %s" % name)
        if os.path.isfile(dest) and os.path.getsize(dest) == size and download.digest(dest) == sha:
            say("    already here: %s" % name)
        else:
            url = HF_URL % {"repo": repo, "revision": revision, "file": name}
            try:
                download.fetch(url, dest, say=say, progress=download.shifted(progress, base + before, whole),
                               cancel=cancel, sha256=sha, size=size, headers={"User-Agent": UA},
                               timeout=180, limit=size)
            except (download.Mismatch, ValueError) as e:
                raise SystemExit("ct2translate: %s" % e)
            except urllib.error.HTTPError as e:
                raise SystemExit("ct2translate: could not download %s (%s)" % (url, e))
            except OSError as e:
                raise SystemExit("ct2translate: could not download (%s). What came is kept: the next try "
                                 "carries on from there." % e)
        before += size
    with io.open(os.path.join(part, "meta.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(dict(meta, repo=repo, revision=revision, built=time.strftime("%Y-%m-%d")), indent=1))
    if os.path.isdir(folder):
        stop(folder)
        _rm(folder)
    os.makedirs(os.path.dirname(folder), exist_ok=True)
    os.replace(part, folder)
    got = folder_size(folder)
    say("  %s" % _mb(got))
    return got


def discard(folder):
    """Throw away an interrupted get (<folder>.part).  -> bytes freed."""
    part = folder + ".part"
    freed = part_bytes(part)
    _rm(part)
    return freed


def remove(folder):
    """Throw away an installed model: the worker lets it go first.  -> bytes freed."""
    stop(folder)
    freed = folder_size(folder)
    _rm(folder)
    return freed


def _rm(path):
    import shutil
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        elif os.path.exists(path):
            os.unlink(path)
    except OSError:
        pass
