#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SMART TESTS, RUN (a0.8.8).  Internal: under tests/, which no release carries.  How one is written: README.md.

    python3 tests/smart/run.py                       everything: the lint, the function tests, the page tests
    python3 tests/smart/run.py words kit             the files whose name has one of these words
    python3 tests/smart/run.py --only "the pair"     the tests whose name has it
    python3 tests/smart/run.py --journeys            the journeys too (kind C: a real server and a real browser)
    python3 tests/smart/run.py --prove words         each fault of faults/ put in: its checks must go red (prove.py)
    python3 tests/smart/run.py --prove words --find 8    and a fault looked for, for each check that has none
    -v names every check; --at-once N; --record FILE

WHAT IT DOES.  Parseh's modules are read once, with the clock already standing still; each file of function tests runs
in a fork of that process, behind the guard (fn.py).  Then one deno and one Chromium play the page tests, each page with
a fork of its own behind it that answers what it asks (scene.py).  Exit 0: every check green.  1: a red, named with what was seen.  Nothing is run twice
and nothing is skipped.
"""
import argparse
import json
import os
import pickle
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import clock  # noqa: E402

RUN = [None]
REAL = clock.REAL["perf_counter"]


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
    import contextlib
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
        for old in (o, o + ".n"):
            if os.path.exists(old):
                os.unlink(old)
    end, theirs = os.pipe()                           # read to its end when the last process of theirs has ended
    with open(said, "wb") as out:
        ps = [subprocess.Popen(DENO + ["play", path, *map(str, args)], cwd=ROOT, stdout=out, stderr=subprocess.STDOUT, pass_fds=[theirs]) for args in shares]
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
        if f.stem not in scene.LOADED:
            scene.LOADED[f.stem] = load(f)
    return scene


def told(files):
    """The tests the Python files say they have, each file loaded in a fork: so a test made in a loop, one for each language, is
    one like the others."""
    scenes()                                          # which some of them name
    r, w = os.pipe()
    pid = os.fork()
    if not pid:
        code = 1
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
            raise SystemExit("the shelf %s could not be made: %s" % (args[0], r))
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
    js = [k for k, j in enumerate(jobs) if not j["test"].get("python")]
    if js:
        # two browsers: what drives a page is one thread, and it is what the pages wait for (they are not waits for a time)
        n = min(BROWSERS, len(js))
        shares = [(os.path.join(run, "jobs-%d.json" % i), os.path.join(run, "said-%d.json" % i)) for i in range(n)]
        for i, (what, _out) in enumerate(shares):
            mine = js[i::n]
            Path(what).write_text(json.dumps({"many": max(1, many // n), "files": sorted({jobs[k]["test"]["file"] for k in mine}),
                                              "jobs": [{"job": k, "file": jobs[k]["test"]["file"], "test": jobs[k]["test"]["name"],
                                                        "faults": jobs[k].get("faults") or None, "cover": bool(jobs[k].get("cover"))} for k in mine]}), encoding="utf-8")
        text = attended(shares, run, folder, len(js))
        for _what, out in shares:
            if not os.path.exists(out):
                raise SystemExit("the page tests stopped:\n" + text[-3000:])
            for x in json.loads(Path(out).read_text(encoding="utf-8")):
                said[x.pop("job")] = x
            os.unlink(out)
        if text.strip():
            say(text.rstrip())                        # what a test printed, while it is being written
    return said


def everything(words=(), only=(), many=8, run=None):
    """-> the record: {"said": [...], "seconds": {...}}"""
    t0, own = REAL(), run is None
    run = run or memory()
    try:
        tests = tests_of(words, only)
        said = play([{"test": t} for t in tests], run, many)
        return {"said": said, "seconds": {"all": round(REAL() - t0, 2)}}
    finally:
        if own:
            shutil.rmtree(run, ignore_errors=True)
            MADE.clear()


def tell(rec, verbose=False, say=print):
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
    n = {k: sum(len(x["checks"]) for x in rec["said"] if x["kind"] == k) for k in "AB"}
    say("%s: %d checks (%d of functions, %d of pages), %d red; %s" % ("RED" if red else "green", sum(n.values()), n["A"], n["B"], red,
        ", ".join("%s %.1f s" % kv for kv in rec["seconds"].items())))
    return red


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("words", nargs="*")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--at-once", type=int, default=max(2, min(8, (os.cpu_count() or 4) // 2)))
    ap.add_argument("--journeys", action="store_true")
    ap.add_argument("--prove", action="store_true")
    ap.add_argument("--find", type=int, default=0, metavar="ROUNDS")
    ap.add_argument("-v", action="store_true")
    ap.add_argument("--record")
    ap.add_argument("--rows", action="store_true", help="take the rows of deleted files out of the lists; the words are lanes' drops.tsv")
    a = ap.parse_args()
    if a.rows:
        import rows
        rows.rows(ROOT, a.words)
        return 0
    import lint
    found = lint.everything()
    for f in found:
        print("LINT", f)
    if found:
        return 1
    t0 = REAL()
    first_start()
    warm()
    if a.prove:
        import prove
        return prove.main(sys.modules[__name__], a.words, a.only, a.at_once, a.find)
    first = REAL() - t0
    rec = everything(a.words, a.only, a.at_once)
    rec["seconds"] = {"Parseh read": round(first, 2), **rec["seconds"]}
    if not rec["said"] and not a.journeys:
        print("no test has that name")
        return 1
    if a.journeys:
        import journeys
        c = journeys.everything(a.words, REAL)
        rec = {"said": rec["said"] + c["said"], "seconds": {**rec["seconds"], **c["seconds"], "all": round(REAL() - t0, 2)}}
    red = tell(rec, a.v)
    if a.record:
        Path(a.record).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
