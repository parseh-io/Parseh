#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SMART TESTS, RUN (a0.8.8).  Internal: under tests/, which no release carries.  How one is written: README.md.

    python3 tests/smart/run.py                       everything: the lint, the function tests, the page tests
    python3 tests/smart/run.py words kit             the files whose name has one of these words
    python3 tests/smart/run.py --only "the pair"     the tests whose name has it
    python3 tests/smart/run.py --journeys            the journeys too (kind C: a real server and a real browser)
    python3 tests/smart/run.py --prove words         each fault of faults/*.py put in: its checks must go red (prove.py)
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

LOADED = {}
RUN = [None]
REAL = clock.REAL["perf_counter"]


def memory():
    """The run's folder, in memory where the computer has it."""
    shm = "/dev/shm"
    return tempfile.mkdtemp(prefix="ps-", dir=shm if os.access(shm, os.W_OK) else None)


def warm():
    """Parseh read once, on the standing clock; the forks start from here."""
    os.environ["TZ"] = "UTC"
    clock.REAL_TZSET()
    clock.install()
    import door
    door.paths()
    import serve                                      # noqa: F401
    import cardkit_harness                            # noqa: F401
    import stores
    import test_harness_stores
    import importlib
    found = test_harness_stores.stores_of(ROOT / "lib")
    test_harness_stores.stores_of = lambda _lib=None: found        # read once: 2 s of the run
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
                    with open(keep + ".out", "wb") as f:
                        pickle.dump((got, REAL() - t0), f)
                except BaseException:                 # noqa: BLE001
                    import traceback
                    with open(keep + ".err", "w") as f:
                        traceback.print_exc(file=f)
                    code = 1
                os._exit(code)
            live[pid] = (k, keep)
        pid, status = os.wait()
        k, keep = live.pop(pid)
        if os.path.exists(keep + ".out"):
            with open(keep + ".out", "rb") as f:
                out[k] = pickle.load(f)
        else:
            why = open(keep + ".err").read() if os.path.exists(keep + ".err") else "it died (status %d)" % status
            out[k] = (Exception(why), 0)
        shutil.rmtree(keep, ignore_errors=True)
    return [out[k] for k in range(len(jobs))]


def load(path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("smart_" + path.stem.replace("-", "_") + "_" + path.parent.name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def play_file(path, only, out, folder):
    import fn
    fn.guard(folder)
    fn.SHELVES = out
    fn.TESTS.clear()
    load(path)
    return fn.play([(n, f) for n, f in fn.TESTS if not only or any(x in n for x in only)], folder)


def make_shelf(name, out, _folder):
    import contextlib
    import io
    import scene
    tree = os.path.join(out, "shelf-" + name)
    os.makedirs(tree)
    with contextlib.redirect_stdout(io.StringIO()):
        scene.SHELVES[name](Path(tree))


def attended(args, run, folder):
    """The page tests' process, its browser with it, and a fork of this one behind each page it opens (scene.attend)."""
    import select
    import socket
    import scene
    path = os.path.join(run, "line")
    door = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    door.bind(path)
    door.listen(64)
    said = os.path.join(run, "deno.txt")
    end, theirs = os.pipe()                           # read to its end when the last process of theirs has ended
    with open(said, "wb") as out:
        p = subprocess.Popen(DENO + ["play", path, *map(str, args)], cwd=ROOT, stdout=out, stderr=subprocess.STDOUT, pass_fds=[theirs])
    os.close(theirs)
    kids = set()
    while True:
        ready, _, _ = select.select([door, end], [], [])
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
    p.wait()
    for pid in kids:
        os.waitpid(pid, 0)
    os.close(end)
    door.close()
    return Path(said).read_text(encoding="utf-8", errors="replace")


DENO = ["deno", "run", "--allow-all", "--no-lock", str(HERE / "run.mjs")]


def everything(words=(), only=(), many=8, faults=None, say=print, run=None):
    """-> the record: {"checks": [...], "seconds": {...}}"""
    t0, spent, own = REAL(), {}, run is None
    run = run or memory()
    try:
        pick = lambda fs: sorted(f for f in fs if not words or any(w in f.stem for w in words))
        py, js = pick(HERE.glob("fn/*.py")), pick([*HERE.glob("fn/*.mjs"), *HERE.glob("page/*.mjs")])
        tests, reds = [], []
        if js:
            got = subprocess.run(DENO + ["list", *[str(f.relative_to(HERE)) for f in js]], cwd=ROOT, capture_output=True, text=True)
            line = [x for x in got.stdout.splitlines() if x.startswith("TESTS ")]
            if not line:
                raise SystemExit("the page tests could not be read:\n" + got.stderr[-3000:])
            tests = [t for t in json.loads(line[0][6:]) if not only or any(x in t["name"] for x in only)]
        wanted = sorted({t["scene"] for t in tests if t["kind"] == "B"})
        folder = os.path.join(run, "scenes")
        os.makedirs(folder, exist_ok=True)
        spent["read"] = REAL() - t0
        t1 = REAL()
        import scene
        for f in sorted(HERE.glob("scenes/*.py")):
            if f.stem not in LOADED:
                LOADED[f.stem] = load(f)
        shelves = {scene.SCENES[n].shelf for n in wanted if n in scene.SCENES} | {w for f in py for w in re.findall(r't\.shelf\("([\w-]+)"', f.read_text(encoding="utf-8"))}
        said = []
        jobs = [(make_shelf, (n, folder)) for n in sorted(shelves - {None})]
        for (_, args), (r, _s) in zip(jobs, fork(jobs, run, many)):
            if isinstance(r, Exception):
                raise SystemExit("the shelf %s could not be made: %s" % (args[0], r))
        jobs = [(play_file, (f, only, folder)) for f in py]
        got = fork(jobs, run, many)
        for (fn_, args), (r, s) in zip(jobs, got):
            what = str(args[0].relative_to(HERE))
            if isinstance(r, Exception):
                reds.append({"file": str(what), "test": "file", "kind": "A", "ms": s * 1000,
                             "checks": [{"name": "it could be read", "ok": False, "seen": str(r)[-2500:]}]})
            else:
                said += [{"file": str(what), "kind": "A", "ms": 0, **x} for x in r]
        spent["functions"] = REAL() - t1
        t2 = REAL()
        if tests:
            out, ff = os.path.join(run, "pages.json"), "-"
            if faults:
                ff = os.path.join(run, "faults.json")
                Path(ff).write_text(json.dumps(faults), encoding="utf-8")
            text = attended([out, many, ff, json.dumps([t["name"] for t in tests]), *[f.relative_to(HERE) for f in js]], run, folder)
            if not os.path.exists(out):
                raise SystemExit("the page tests stopped:\n" + text[-3000:])
            said += json.loads(Path(out).read_text(encoding="utf-8"))
            if text.strip():
                say(text.rstrip())                    # what a test printed, while it is being written
        spent["pages"] = REAL() - t2
        spent["all"] = REAL() - t0
        return {"said": said + reds, "seconds": {k: round(v, 2) for k, v in spent.items()}}
    finally:
        if own:
            shutil.rmtree(run, ignore_errors=True)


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
    ap.add_argument("-v", action="store_true")
    ap.add_argument("--record")
    a = ap.parse_args()
    import lint
    found = lint.everything()
    for f in found:
        print("LINT", f)
    if found:
        return 1
    t0 = REAL()
    warm()
    if a.prove:
        import prove
        return prove.main(a, REAL)
    first = REAL() - t0
    rec = everything(a.words, a.only, a.at_once)
    rec["seconds"] = {"Parseh read": round(first, 2), **rec["seconds"]}
    red = tell(rec, a.v)
    if a.record:
        Path(a.record).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.journeys:
        import journeys
        red += journeys.main(a.words)
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
