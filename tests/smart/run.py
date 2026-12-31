#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SMART TESTS, RUN (a0.8.8).  Internal: under tests/, which no release carries.  How one is written: README.md.

    python3 tests/smart/run.py                       everything: the lint, the function tests, the page tests
    python3 tests/smart/run.py words kit             the files whose name has one of these words
    python3 tests/smart/run.py --only "the pair"     the tests whose name has it
    python3 tests/smart/run.py --journeys            the journeys too (kind C: a real server and a real browser)
    python3 tests/smart/run.py --old                 the old suites of carries.txt too (riding.py)
    python3 tests/smart/run.py --modules             the plain Python modules too, tests/test_*.py (modules.py)
    python3 tests/smart/run.py --all                 THE WHOLE CHECK: all of these, and one summary at its end
    python3 tests/smart/run.py --prove words         each fault of faults/ put in: its checks must go red (prove.py)
    python3 tests/smart/run.py --prove words --find 8    and a fault looked for, for each check that has none
    -v names every check; --at-once N; --record FILE

WHAT IT DOES.  Parseh's modules are read once, with the clock already standing still; each file of function tests runs
in a fork of that process, behind the guard (fn.py).  Then one deno and one Chromium play the page tests, each page with
a fork of its own behind it that answers what it asks (scene.py).  Exit 0: every check green.  1: a red, named with what was seen.  Nothing is run twice
and nothing is skipped: what could not be asked on this computer (no translator, no dictionary) is said at the end, NOT RUN
HERE, with why.  A run takes the processors that are free when it starts, and ends with all it started, however it is ended.
"""
import argparse
import contextlib
import json
import os
import pickle
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import clock  # noqa: E402

RUN = [None]
REAL, REAL_SLEEP = clock.REAL["perf_counter"], clock.REAL["sleep"]


LINES = "PARSEH_SMART_LINES"             # (its name in the environment: run.mjs writes there too)
KEEPER = [None]                         # the end of a pipe: while it is held this run is alive (keeper)


def end(pid):
    """This program of the run's and all it started, also what has a session of its own."""
    kids, tree = {}, [pid]
    for p in filter(str.isdigit, os.listdir("/proc") if os.path.isdir("/proc") else ()):
        try:
            with open("/proc/%s/stat" % p) as f:
                kids.setdefault(int(f.read().rsplit(")", 1)[1].split()[1]), []).append(int(p))
        except (OSError, IndexError, ValueError):
            pass
    for p in tree:                                    # (it grows as it is read)
        tree += kids.get(p, [])
    for kill, p in ((os.killpg, pid), *((os.kill, p) for p in tree)):
        try:
            kill(p, signal.SIGKILL)
        except OSError:
            pass


def keeper(folder):
    """A process beside the run that waits for its end, also one it does not know of (kill -9): then it ends what the run
    started and has not ended, and takes its folder away."""
    r, w = os.pipe()
    pid = os.fork()
    if pid:
        os.close(r)
        KEEPER[0] = w
        return pid
    code = 1
    try:
        os.close(w)
        os.setsid()
        for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(s, signal.SIG_IGN)
        live = set()
        with os.fdopen(r) as f:
            for line in f:
                (live.add if line[0] == "+" else live.discard)(int(line[1:]))
        for g in live:
            end(g)
        REAL_SLEEP(0.2)
        shutil.rmtree(folder, ignore_errors=True)
        code = 0
    finally:
        os._exit(code)


@contextlib.contextmanager
def started(p):
    """A program of the run's, the first of a group of its own: it and all it started end with this block, and with the run."""
    os.write(KEEPER[0], b"+%d\n" % p.pid) if KEEPER[0] is not None else None
    try:
        yield p
    finally:
        end(p.pid)
        p.wait()
        os.write(KEEPER[0], b"-%d\n" % p.pid) if KEEPER[0] is not None else None


def with_us():
    """Called in a fork of the run's: it ends when the run ends."""
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, signal.SIG_DFL)
    if KEEPER[0] is not None:
        os.close(KEEPER[0])
        KEEPER[0] = None
    if PRCTL:
        PRCTL(1, signal.SIGKILL, 0, 0, 0)         # PR_SET_PDEATHSIG


try:
    import ctypes
    PRCTL = ctypes.CDLL(None).prctl
except (ImportError, OSError, AttributeError):    # (not Linux: it ends when it has done what it was given)
    PRCTL = None


def idle():
    """(what the processors had nothing to do for, all they had) since the computer was started, in its own ticks."""
    try:
        with open("/proc/stat") as f:
            n = [int(x) for x in f.readline().split()[1:9]]
        return n[3] + n[4], sum(n)
    except OSError:
        return None


def free(before):
    """How many processors had nothing to do since `before`."""
    cpus, now = os.cpu_count() or 4, idle()
    return cpus if not (before and now) or now[1] == before[1] else cpus * (now[0] - before[0]) / (now[1] - before[1])


def share(before):
    """How many tests at once: half the processors that had nothing to do since `before`, and at least 2, at most 8."""
    return max(2, min(8, round(free(before) / 2)))


def memory():
    """The run's folder, in memory where the computer has it."""
    shm = "/dev/shm"
    return tempfile.mkdtemp(prefix="ps-", dir=shm if os.access(shm, os.W_OK) else None)


def first_start():
    """What Parseh makes at its first start in a new checkout (the studio's faces, the languages' stylesheet: files git
    ignores), made once, by its own functions (tests/lib/firststart.py), before anything is forked: tests started together in a new
    checkout would each be making them, and stop on each other's half-made files."""
    sys.path.insert(0, str(ROOT / "tests" / "lib"))
    import firststart
    subprocess.run([sys.executable, "-c", firststart.IGNORED_CODE], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


def warm():
    """Parseh read once, on the standing clock; the forks start from here."""
    os.environ["TZ"] = "UTC"
    clock.REAL_TZSET()
    clock.install()
    import compileall
    import door
    door.paths()
    for d in ("lib", "markdown/app", "markdown/exlex", "youtube/lib", "tests"):
        compileall.compile_dir(ROOT / d, maxlevels=1, quiet=2)      # what a fork reads later is compiled already
    sys.dont_write_bytecode = True
    import serve                                      # noqa: F401
    import tree                                       # noqa: F401
    import stores
    import importlib
    found = stores.stores_of(ROOT / "lib")
    stores.stores_of = lambda _lib=None: found        # read once: 2 s of the run
    for m, _ in sorted(found):
        try:
            importlib.import_module(m)
        except Exception:                             # noqa: BLE001 -- an optional part that is not here
            pass
    del stores
    # what serve.py loads at its first use, loaded now: a fork starts with it
    for x in list(vars(serve).values()):
        if type(x).__name__ in ("_LazyModule", "Later"):
            try:
                getattr(x, "__file__", None)
            except Exception:                         # noqa: BLE001 -- an optional part that is not here
                pass


def fork(jobs, run, many):
    """Each job (a function and its arguments) in a fork -> its answer, in order; `many` at a time."""
    out, live, waiting = {}, {}, list(enumerate(jobs))
    while waiting or live:
        while waiting and len(live) < many:
            k, (fn, args) = waiting.pop(0)
            keep = os.path.join(run, "job-%d" % k)
            sys.stdout.flush()
            pid = os.fork()
            if pid == 0:
                code = 0
                with_us()
                try:
                    os.makedirs(keep)
                    tempfile.tempdir = keep
                    os.environ["TMPDIR"] = keep
                    t0 = REAL()
                    got = fn(*args, keep)
                    with open(keep + "/=out", "wb") as f:
                        pickle.dump((got, REAL() - t0), f)
                except BaseException:                 # noqa: BLE001
                    import traceback
                    code = 1
                    with open(keep + "/=err", "w") as f:
                        traceback.print_exc(file=f)
                finally:
                    os._exit(code)
            live[pid] = (k, keep)
        pid, status = os.wait()
        k, keep = live.pop(pid)
        if os.path.exists(keep + "/=out"):
            with open(keep + "/=out", "rb") as f:
                out[k] = pickle.load(f)
        else:
            why = open(keep + "/=err").read() if os.path.exists(keep + "/=err") else ("it ran for ever" if os.WIFSIGNALED(status) and os.WTERMSIG(status) in (9, 24) else "it died (status %d)" % status)
            out[k] = (Exception(why), 0)
        shutil.rmtree(keep, ignore_errors=True)
    return [out[k] for k in range(len(jobs))]


def load(path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("smart_" + path.stem.replace("-", "_") + "_" + path.parent.name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def no_more_than(seconds):
    """This process is ended after so many seconds of the PROCESSOR's: a loop without an end is a red, and a slow computer
    is not one."""
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds + 1))


def play_file(path, only, out, faults, cover, folder):
    import broken
    import fn
    fn.guard(folder)
    if faults:
        broken.short()
        fn.STOP = 30
    else:
        no_more_than(120)
    broken.put(faults or [])
    if cover:
        broken.cover()
    fn.SHELVES = out
    fn.TESTS.clear()
    load(path)
    said = fn.play([(n, f) for n, f in fn.TESTS if only is None or n in only], folder)
    if cover:
        said[0]["cover"] = broken.covered()
    return said


def make_shelf(name, out, _folder):
    import io
    import scene
    tree = os.path.join(out, "shelf-" + name)
    os.makedirs(tree)
    with contextlib.redirect_stdout(io.StringIO()):
        scene.SHELVES[name](Path(tree))


def attended(shares, run, folder, many=0):
    """The page tests' processes, one for each share, each with its browser, and a fork of this one behind each page they
    open (scene.attend)."""
    import select
    import socket
    import scene
    path = os.path.join(run, "line")
    door = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    door.bind(path)
    door.listen(64)
    said = os.path.join(run, "deno.txt")
    outs = [str(a[-1]) for a in shares]
    for o in outs:                                    # (what an earlier round of this run said is not this one's)
        for old in (o, o + ".n", o + ".l"):
            if os.path.exists(old):
                os.unlink(old)
    end, theirs = os.pipe()                           # read to its end when the last process of theirs has ended
    with open(said, "wb") as out:
        ps = [subprocess.Popen(DENO + ["play", path, *map(str, args)], cwd=ROOT, stdout=out, stderr=subprocess.STDOUT, pass_fds=[theirs], start_new_session=True) for args in shares]
    for p in ps:
        os.write(KEEPER[0], b"+%d\n" % p.pid) if KEEPER[0] is not None else None
    os.close(theirs)
    kids, notes, told, written = set(), [], REAL(), None

    def played():
        return sum(int(Path(o + ".n").read_text() or 0) for o in outs if os.path.exists(o + ".n"))
    while True:
        ready, _, _ = select.select([door, end], [], [], 2)
        if many and REAL() - told > 30:
            told = REAL()
            print("… %d of %d page tests" % (played(), many), file=sys.stderr, flush=True)
        if all(p.poll() is not None for p in ps):
            break                                       # (a browser that outlives them holds the pipe: it is not waited for)
        if all(os.path.exists(o) for o in outs):        # all is said: what does not end by itself is ended
            written = written or REAL()
            if REAL() - written > 20:
                notes.append("the page tests had said all they had to, and their process did not end: it was ended")
                for p in ps:
                    p.kill()
        if door in ready:
            line, _ = door.accept()
            sys.stdout.flush()
            pid = os.fork()
            if pid == 0:
                code = 1
                with_us()
                try:
                    door.close()
                    keep = tempfile.mkdtemp(prefix="page-", dir=run)
                    tempfile.tempdir = os.environ["TMPDIR"] = keep
                    import fn
                    fn.guard(keep)
                    clock.set()
                    no_more_than(120)
                    scene.attend(line, folder, keep)
                    shutil.rmtree(keep, ignore_errors=True)
                    code = 0
                finally:
                    os._exit(code)
            kids.add(pid)
            line.close()
        for pid in list(kids):
            if os.waitpid(pid, os.WNOHANG)[0]:
                kids.discard(pid)
        if end in ready:
            break
    for p in ps:
        p.wait()
        os.write(KEEPER[0], b"-%d\n" % p.pid) if KEEPER[0] is not None else None
    t0 = REAL()
    while kids:
        kids -= {pid for pid in kids if os.waitpid(pid, os.WNOHANG)[0]}
        if kids and REAL() - t0 > 20:
            notes.append("%d processes behind the pages did not end with them: they were ended" % len(kids))
            for pid in kids:
                os.kill(pid, 9)
                os.waitpid(pid, 0)
            break
        if kids:
            select.select([], [], [], 0.02)
    os.close(end)
    door.close()
    os.unlink(path)
    return Path(said).read_text(encoding="utf-8", errors="replace") + "".join(n + "\n" for n in notes)


DENO = ["deno", "run", "--allow-all", "--no-lock", str(HERE / "run.mjs")]


BROWSERS = 2
TESTS = {}                              # what there is to run: file -> [{"file", "name", "kind", "scene"}]
MADE = set()                            # the shelves this run has


def scenes():
    import scene
    for f in sorted(HERE.glob("scenes/*.py")):
        name = "scenes/" + f.name
        if f.stem not in scene.LOADED and name not in scene.BROKEN:
            had = dict(scene.SCENES), dict(scene.SHELVES)
            try:
                scene.LOADED[f.stem] = load(f)
            except Exception:                         # noqa: BLE001 -- a red of its own (unread) and of who names it: the others go on
                import traceback
                scene.BROKEN[name] = traceback.format_exc()[-1500:]
                for d, was in zip((scene.SCENES, scene.SHELVES), had):       # nothing of half a file
                    d.clear()
                    d.update(was)
    return scene


def unread(words):
    """The files of scenes/ that could not be read, a red each, in a run of everything and in one that asks for them."""
    return [{"file": f, "test": "the file", "kind": "A", "ms": 0, "checks": [{"name": "it can be read", "ok": False, "seen": why}]}
            for f, why in scenes().BROKEN.items() if f.endswith(".py") and (not words or any(w in Path(f).stem for w in words))]


def told(files):
    """The tests the Python files say they have, each file loaded in a fork: so a test made in a loop, one for each language, is
    one like the others."""
    scenes()                                          # which some of them name
    r, w = os.pipe()
    pid = os.fork()
    if not pid:
        code = 1
        with_us()
        try:
            os.close(r)
            import fn
            import inspect
            out = {}
            for f in files:
                fn.TESTS.clear()
                load(f)
                out[str(f)] = [{"file": str(f.relative_to(HERE)), "name": n, "kind": "A", "python": True, "src": n + "\n" + inspect.getsource(x)} for n, x in fn.TESTS]
            with os.fdopen(w, "wb") as pipe:
                pickle.dump(out, pipe)
            code = 0
        except BaseException:                         # noqa: BLE001
            import traceback
            traceback.print_exc()
            sys.stderr.flush()
        finally:
            os._exit(code)
    os.close(w)
    with os.fdopen(r, "rb") as pipe:
        said = pipe.read()
    if os.waitpid(pid, 0)[1]:
        raise SystemExit("the function tests could not be read (above: why)")
    return pickle.loads(said)


def named(journeys, old, plain):
    """The names a word on the command line may be a part of."""
    yield from (f.stem for d in ("fn", "page", "scenes") for f in HERE.glob(d + "/*"))
    if journeys:
        yield from (f.stem for f in HERE.glob("journey/*.mjs"))
    if old:
        import riding
        yield from (x["suite"] for x in riding.listed())
    if plain:
        import modules
        yield from modules.names()


def tests_of(words, only):
    """Every test of the files whose name has one of `words`: what each file says it has, asked once a run."""
    files = sorted(f for f in [*HERE.glob("fn/*"), *HERE.glob("page/*.mjs")] if f.suffix in (".py", ".mjs") and (not words or any(w in f.stem for w in words)))
    js = [f for f in files if f.suffix == ".mjs" and f not in TESTS]
    if js:
        got = subprocess.run(DENO + ["list", *[str(f.relative_to(HERE)) for f in js]], cwd=ROOT, capture_output=True, text=True)
        line = [x for x in got.stdout.splitlines() if x.startswith("TESTS ")]
        if not line:
            raise SystemExit("the page tests could not be read:\n" + got.stderr[-3000:])
        for f in js:
            TESTS[f] = [t for t in json.loads(line[0][6:]) if t["file"] == str(f.relative_to(HERE))]
    py = [f for f in files if f.suffix == ".py" and f not in TESTS]
    if py:
        got = told(py)
        TESTS.update({f: got[str(f)] for f in py})
    for f in files:
        names = [t["name"] for t in TESTS[f]]
        twice = sorted({n for n in names if names.count(n) > 1})
        if twice:
            raise SystemExit("%s: two tests are called %s" % (f.relative_to(HERE), "; ".join(twice)))
    return [t for f in files for t in TESTS[f] if not only or any(x in t["name"] for x in only)]


def shelves_for(tests, run, many):
    scene = scenes()
    folder = os.path.join(run, "scenes")
    os.makedirs(folder, exist_ok=True)
    want = {scene.SCENES[t["scene"]].shelf for t in tests if t.get("scene") in scene.SCENES}
    for f in {t["file"] for t in tests if t.get("python")}:
        want |= set(re.findall(r't\.shelf\("([\w-]+)"', (HERE / f).read_text(encoding="utf-8")))
    jobs = [(make_shelf, (n, folder)) for n in sorted(want - {None} - MADE)]
    for (_, args), (r, _s) in zip(jobs, fork(jobs, run, many)):
        if isinstance(r, Exception):
            scene.BROKEN["the shelf " + args[0]] = str(r)[-1500:]          # a red of each test that asks for it
        MADE.add(args[0])
    return folder


def play(jobs, run, many, say=print):
    """Each job {"test": one of tests_of(), "faults": [...], "cover": bool} played -> what each said, in the jobs' order:
    {"file", "test", "kind", "checks", "ms"}.  Python files with no fault are played whole, in one fork each."""
    folder = shelves_for([j["test"] for j in jobs], run, many)
    said = [None] * len(jobs)
    py, whole = [], {}
    for k, j in enumerate(jobs):
        if j["test"].get("python"):
            if j.get("faults") or j.get("cover"):
                py.append(((play_file, (HERE / j["test"]["file"], [j["test"]["name"]], folder, j.get("faults"), j.get("cover"))), [k]))
            else:
                whole.setdefault(j["test"]["file"], []).append(k)
    py += [((play_file, (HERE / f, [jobs[k]["test"]["name"] for k in ks], folder, None, False)), ks) for f, ks in whole.items()]
    for (_, ks), (r, s) in zip(py, fork([p for p, _ in py], run, many)):
        for i, k in enumerate(ks):
            t = jobs[k]["test"]
            x = r[i] if not isinstance(r, Exception) and i < len(r) else {"checks": [{"name": "the test ran to its end", "ok": False, "seen": str(r)[-2500:]}]}
            said[k] = {"file": t["file"], "test": t["name"], "kind": "A", "ms": s * 1000 / len(ks), "checks": x["checks"], "cover": x.get("cover")}
            wrote(said[k])
    js = [k for k, j in enumerate(jobs) if not j["test"].get("python")]
    if len(js) > 100 and py:                          # (a long run: what is known by now is said now)
        tell({"said": [x for x in said if x], "seconds": {}}, say=say, part="the Python functions")
    if js:
        # two browsers: what drives a page is one thread, and it is what the pages wait for (they are not waits for a time)
        n = min(BROWSERS, len(js), max(1, many // 2))
        shares = [(os.path.join(run, "jobs-%d.json" % i), os.path.join(run, "said-%d.json" % i)) for i in range(n)]
        for i, (what, _out) in enumerate(shares):
            mine = js[i::n]
            Path(what).write_text(json.dumps({"many": max(1, many // n), "files": sorted({jobs[k]["test"]["file"] for k in mine}),
                                              "jobs": [{"job": k, "file": jobs[k]["test"]["file"], "test": jobs[k]["test"]["name"],
                                                        "faults": jobs[k].get("faults") or None, "cover": bool(jobs[k].get("cover"))} for k in mine]}), encoding="utf-8")
        text = attended(shares, run, folder, len(js))
        for _what, out in shares:
            if os.path.exists(out):
                got = json.loads(Path(out).read_text(encoding="utf-8"))
                os.unlink(out)
            else:                                     # it stopped: what was played by then is there, a line for each
                got = [json.loads(x) for x in Path(out + ".l").read_text(encoding="utf-8").splitlines()] if os.path.exists(out + ".l") else []
                left = [k for k in (j["job"] for j in json.loads(Path(_what).read_text(encoding="utf-8"))["jobs"]) if k not in {x["job"] for x in got}]
                got.append({"job": left[0] if left else js[-1], "file": "run.mjs", "test": "the pages", "kind": "B", "ms": 0, "cover": None, "checks": [
                    {"name": "the page tests went to their end (%d were not played)" % len(left), "ok": False, "seen": text[-3000:].strip() or "their process ended and said nothing: something from outside ended it"}]})
            for x in got:
                said[x.pop("job")] = x
        if text.strip():
            say(text.rstrip())                        # what a test printed, while it is being written
    return said


@contextlib.contextmanager
def folder():
    """A folder for a part of the run, and who sees to its end."""
    run = memory()
    pid = keeper(run)
    try:
        yield run
    finally:
        shutil.rmtree(run, ignore_errors=True)
        MADE.clear()
        os.close(KEEPER[0])
        KEEPER[0] = None
        os.waitpid(pid, 0)


def everything(words=(), only=(), many=8, run=None):
    """-> the record: {"said": [...], "seconds": {...}}"""
    t0 = REAL()
    with contextlib.nullcontext(run) if run else folder() as run:
        said = [x for x in play([{"test": t} for t in tests_of(words, only)], run, many) if x] + unread(words)
        return {"said": said, "seconds": {"functions and pages": round(REAL() - t0, 2)}}


def apart(words, only, many, before):
    """The functions and the pages, in a process of their own -> the record, as everything()'s.  Parseh is read there, and the
    clock of the tests put in the place of the computer's: whoever starts the other parts, and waits for them, has neither."""
    with folder() as run:
        out = os.path.join(run, "=record")
        sys.stdout.flush()
        pid = os.fork()
        if pid == 0:
            code = 1
            try:
                os.setpgid(0, 0)
                for s in (signal.SIGTERM, signal.SIGINT):
                    signal.signal(s, signal.SIG_DFL)
                if PRCTL:
                    PRCTL(1, signal.SIGKILL, 0, 0, 0)     # (it ends with the run; and keeps the keeper's pipe, to tell it what it starts)
                t0 = REAL()
                first_start()
                warm()
                first = REAL() - t0
                rec = everything(words, only, many or share(before), run)
                with open(out + "-", "wb") as f:
                    pickle.dump({**rec, "seconds": {"Parseh read": round(first, 2), **rec["seconds"]}}, f)
                os.rename(out + "-", out)
                code = 0
            except SystemExit as e:
                print(e, file=sys.stderr)
            except BaseException:                         # noqa: BLE001 -- said, and the others go on (part)
                import traceback
                traceback.print_exc()
            finally:
                sys.stdout.flush()
                sys.stderr.flush()
                os._exit(code)
        done = [None]
        try:
            done[0] = os.waitpid(pid, 0)[1]
        finally:
            if done[0] is None:
                end(pid)
                os.waitpid(pid, 0)
        if not os.path.exists(out):
            raise RuntimeError("they ended with no record (status %s); what they said is above" % done[0])
        with open(out, "rb") as f:
            return pickle.load(f)


def wrote(*said):
    """With --record FILE, FILE.lines has what each test said as soon as it has said it, a line each: of a run that is ended
    from outside, or dies, that is what was asked."""
    if os.environ.get(LINES):
        with open(os.environ[LINES], "a", encoding="utf-8") as f:
            f.write("".join(json.dumps({k: v for k, v in x.items() if k != "cover"}, ensure_ascii=False) + "\n" for x in said))


def tell(rec, verbose=False, say=print, part=""):
    """What was red, what could not be asked here, and one line: of the whole run, or of a `part` of it, as that ends."""
    red = 0
    for x in sorted(rec["said"], key=lambda x: (x["file"], x["test"])):
        bad = [c for c in x["checks"] if not c["ok"]]
        red += len(bad)
        if bad or verbose:
            say("%s  %s  · %s" % (x["kind"], x["file"], x["test"]))
        for c in x["checks"]:
            if not c["ok"]:
                say("   RED  %s\n        %s" % (c["name"], str(c["seen"]).replace("\n", "\n        ")))
            elif verbose:
                say("   ok   %s" % c["name"])
    away = [(x["file"], x["test"], why) for x in rec["said"] for why in x.get("notRun") or []]
    for x in away:
        say("NOT RUN HERE: %s · %s: %s" % x)
    if part:
        say("%s: %s, %d checks, %d red, %d not run here%s" % ("RED" if red else "green", part, sum(len(x["checks"]) for x in rec["said"]), red, len(away), "".join("; %s %.1f s" % kv for kv in rec["seconds"].items())))
        return red
    n = {k: sum(len(x["checks"]) for x in rec["said"] if x["kind"] == k) for k in "ABCDE"}
    of = [(n[k], what) for k, what in zip("ABCDE", ("functions", "pages", "journeys", "old suites", "plain modules")) if k in "AB" or any(x["kind"] == k for x in rec["said"])]
    say("%s: %d checks (%s), %d red, %d not run here; %s" % ("RED" if red else "green", sum(n.values()), ", ".join("%d of %s" % x for x in of), red, len(away),
        ", ".join("%s %.1f s" % kv for kv in rec["seconds"].items())))
    return red


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("words", nargs="*")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--at-once", type=int, help="tests at once (by itself: half the processors that are free, 2 to 8)")
    ap.add_argument("--journeys", action="store_true")
    ap.add_argument("--old", action="store_true")
    ap.add_argument("--modules", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--prove", action="store_true")
    ap.add_argument("--find", type=int, default=0, metavar="ROUNDS")
    ap.add_argument("-v", action="store_true")
    ap.add_argument("--record")
    ap.add_argument("--rows", action="store_true", help="take the rows of deleted files out of the lists; the words are lanes' drops.tsv")
    a = ap.parse_args()
    sys.path.append(str(ROOT / "tests"))
    import chromium
    os.environ["CHROME_BIN"] = chromium.find()
    os.environ.setdefault("PARSEH_PYTHON", sys.executable)
    if not os.environ["CHROME_BIN"] or not shutil.which("deno"):
        print(chromium.NONE if shutil.which("deno") else "the tests need deno on the path: it is in Parseh's own environment (docs/releasing.md, Before you start)")
        return 1
    a.journeys, a.old, a.modules = a.journeys or a.all, a.old or a.all, a.modules or a.all
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))       # (its end is an end like the others: what it started goes with it)
    before = idle()
    if a.rows:
        import rows
        rows.rows(ROOT, a.words)
        return 0
    import leftovers
    leftovers.clear()
    import lint
    found = lint.everything()
    for f in found:
        print("LINT", f)
    if found:
        return 1
    lost = [w for w in a.words if not any(w in x for x in named(a.journeys, a.old, a.modules))]
    if lost:
        print("no test has %s in its name: %s%s" % ("this" if len(lost) == 1 else "these", " ".join(lost), "" if a.journeys and a.old and a.modules else " (the journeys are asked with --journeys, the old suites with --old, tests/test_*.py with --modules)"))
        return 1
    if a.old:
        import riding
        riding.listed()                               # a line that names no suite is said now, not after all the rest
    if a.prove:
        first_start()
        warm()
        import prove
        return prove.main(sys.modules[__name__], a.words, a.only, a.at_once or share(before), a.find)
    t0 = REAL()
    store = os.environ.get("PARSEH_TEST_STORE", "").split(os.pathsep)[0]
    for name, rel in (("PARSEH_TEST_MT", "mt"), ("PARSEH_MT_FROM", "mt")) if store else ():
        if os.path.exists(os.path.join(store, rel)):      # (the one name says it to all: README.md)
            os.environ.setdefault(name, os.path.join(os.path.abspath(store), rel))
    if store:
        import modules
        kept = modules.as_they_were([store])
        for name, path in zip(("PARSEH_TEST_GGUF", "PARSEH_TEST_LLAMA_PY"), modules.writer(store) or ()):
            os.environ.setdefault(name, path)
    os.environ.pop(LINES, None)
    if a.record:
        os.environ[LINES] = os.path.abspath(a.record) + ".lines"
        open(os.environ[LINES], "w").close()

    def many():
        was = idle()
        REAL_SLEEP(2)
        return a.at_once or share(was)

    def plain():
        import modules
        with folder() as run:
            return modules.everything(a.words, run, many(), REAL, started, wrote)

    def room(running):
        """Whether one more old suite may begin: asked before each, since what else the computer does changes in ten minutes.
        (They wait more than they work: three are always let be; more of them while a quarter of the processors has nothing to do.)"""
        if a.at_once:
            return running < max(1, a.at_once // 2)
        if running < 3:
            return True
        was = idle()
        REAL_SLEEP(2)
        return running < 8 and free(was) >= (os.cpu_count() or 4) / 4

    def old():                                        # (those on the clock first, then the real ones; the journeys want the computer to themselves)
        import riding
        with folder() as run:
            return riding.everything(a.words, run, room, REAL, started, wrote=wrote)

    def journeys():
        import journeys
        with folder():
            return journeys.everything(a.words, REAL, started, wrote)
    parts = [("functions and pages", lambda: apart(a.words, a.only, a.at_once, before))]
    parts += [(n, f) for n, f, asked in (("plain modules", plain, a.modules), ("old suites", old, a.old), ("journeys", journeys, a.journeys)) if asked]
    rec = {"said": [], "seconds": {}}
    for name, play_it in parts:
        t1 = REAL()
        try:
            c = play_it()
            if clock._on[0]:                          # (2026-12-30: it was, and a wait of the run's own was judged by it, 41 minutes later)
                raise RuntimeError("the tests' clock is in the run's own process")
        except Exception:                             # noqa: BLE001 -- a part that breaks is a red, and the others are asked all the same
            import traceback
            c = {"said": [{"file": "run.py", "test": name, "kind": "D" if name == "old suites" else "E" if name == "plain modules" else "C" if name == "journeys" else "A",
                           "ms": 0, "checks": [{"name": "this part of the run went to its end", "ok": False, "seen": traceback.format_exc()[-3000:]}]}],
                 "seconds": {name: round(REAL() - t1, 2)}}
            wrote(*c["said"])
        rec = {"said": rec["said"] + c["said"], "seconds": {**rec["seconds"], **c["seconds"], "all": round(REAL() - t0, 2)}}
        if a.record:
            Path(a.record).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        if len(parts) > 1 and c["said"]:
            tell(c, part=name)
            sys.stdout.flush()
    if store:                                         # (they are read through links: whoever writes there writes into what is kept)
        now = modules.as_they_were([store])
        odd = sorted(p for p in kept.keys() | now.keys() if kept.get(p) != now.get(p))
        rec["said"].append({"file": "run.py", "test": "the kept installs", "kind": "E", "ms": 0, "checks": [
            {"name": "the kept installs are as they were (%d files)" % len(kept), "ok": not odd, "seen": "\n".join(odd)[:2000] or None}]})
        wrote(rec["said"][-1])
        if a.record:
            Path(a.record).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    if len(parts) > 1:
        print("\nTHE WHOLE RUN")
    if not rec["said"]:
        print("no test has that name")
        return 1
    red = tell(rec, a.v)
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
