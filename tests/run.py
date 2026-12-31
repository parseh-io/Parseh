#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE RUNNER of the unit tests (a0.8.7, the tests reworked, P2).

    python3 tests/run.py [MODULE ...] [--tier gate|full|installed|timing|lint|release] [--jobs N] [--copies N]
                         [--timeout S] [--record FILE] [--python EXE] [--setup bare|full] [--list]
                         [--files auto|memory|disk]

Each module in a process of its own (tests/runone.py), several at once with --jobs, each in its own sandbox
(tests/sandbox.py) with its own temporary folder and its own timeout; at the timeout the module's whole process group
is killed, so nothing it started outlives it.  Around the run, the checkout guard (tests/checkoutguard.py) compares
everything git ignores or does not track, and every tracked file edited: a module that leaves anything behind makes
the run red and is named (one at a time, each module is watched on its own).  The record
(tests/testrecord.py, parseh-test-record/1) says the commit, the Python, the tier, the seconds of each module, every
skip with its reason, the modules and tests a tier left out.  --copies N runs N copies of each module at once, each
in its own sandbox, to find what copies do to each other.

--setup bare|full declares the run's set-up: the copy's own installs, or a parts folder where PARSEH_TEST_PARTS names
one (tests/setups.py).  The runner reads it first and refuses a declaration it does not match (exit 2, nothing run),
shows it in every module's sandbox, the record holds the set-up and what it found, and every line printed begins
with the set-up's name.  The final run is made in two throwaway copies, one of each.

--files says where the modules' sandboxes are: in memory where the computer has it (tests/memfiles.py; the timing tier
on the disk), or `disk`, the old place, TMPDIR.  The record and the logs are on the disk either way.  The run says the
most its files took, and is refused (exit 2) where there is less memory free than it needs.

Exit 0 green (everything ran), 1 red (a module red, killed, broken, or the checkout changed), 77 any check skipped.
The runner takes no lock: what runs beside what is suite-run.sh's business.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import checkoutguard  # noqa: E402
import laysetup  # noqa: E402
import leftovers  # noqa: E402
import memfiles  # noqa: E402
import parts as testparts  # noqa: E402
import reach  # noqa: E402
import sandbox  # noqa: E402
import setups  # noqa: E402
import testrecord  # noqa: E402
import tiers  # noqa: E402


# WHAT A RUN'S FILES NEED IN MEMORY: once a run (the prepared readers, Python's compiled files) and for each module at
# once.  Measured 2026-12-28 (d1f7a671, the full tier): 143 MB at the most at four modules at once, 140 MB at eight; what is
# asked for leaves room for a module that grows.
NEED, NEED_EACH = memfiles.GB // 2, memfiles.GB // 8


def _modules(tests_dir, names):
    if not names:
        return sorted(p for p in Path(tests_dir).glob("test_*.py"))
    out = []
    for n in names:
        p = Path(n)
        if not p.suffix:
            p = p.with_suffix(".py")
        if not p.is_absolute() and not p.exists():
            p = Path(tests_dir) / p.name
        if not p.is_file():
            raise SystemExit("run.py: no module %s" % n)
        out.append(p.resolve())
    return out


def _table(arg):
    if not arg:
        return None
    text = Path(arg).read_text(encoding="utf-8") if os.path.isfile(arg) else arg
    return {k: tuple(v) for k, v in json.loads(text).items()}


def _kill(pgid):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(pgid, sig)
        except ProcessLookupError:
            return
        for _ in range(50):
            try:
                os.killpg(pgid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.1)


_SUMMARY = re.compile(r"^(\d+) passed, (\d+) failed, (\d+) skipped\s*$", re.M)


def _first_start(checkout, python):
    """Lay what git ignores and Parseh's first start makes (tests/laysetup.py) -> how many files that added.  It builds
    those paths at run time from its own code folders, so no sandbox can show a test another place for them; on a
    fresh copy every module that starts the studio wrote 22 files into the checkout, and the guard said so.  Laid here
    before the guard's snapshot: what a test then writes there is a change the guard sees."""
    try:
        return laysetup.lay_ignored(checkout, python)
    except (RuntimeError, OSError, subprocess.SubprocessError) as e:
        print("run.py: the studio's first start could not be laid (%s): the guard will name what a module adds" % e, flush=True)
        return 0


def _read_script(log, code):
    """A script of checks (tests/smoke.py) read by its own lines: '  ok    ', '  FAIL  ', '  --    ' (skipped, with
    its reason) and its last line 'N passed, M failed, K skipped'.  -> runone's result, or None when it never
    reached its summary."""
    text = Path(log).read_text(encoding="utf-8", errors="replace")
    m = list(_SUMMARY.finditer(text))
    if not m:
        return None
    passed, failed, skipped = (int(x) for x in m[-1].groups())
    skips = [{"test": None, "reason": line[8:].strip() or "skipped, no reason given"}
             for line in text.splitlines() if line.startswith("  --    ")]
    return {"counts": {"run": passed + failed + skipped, "failures": failed, "errors": 0, "skipped": skipped},
            "skips": skips, "left_out": [], "passed": passed, "import_error": None,
            "_code": 1 if failed or code not in (0, 77) else (77 if skipped else 0)}


def _one(job, a, rundir, logs, pycache):
    path, mtier, parts, copy = job
    tag = "%s-%d" % (path.stem, copy)
    sb = sandbox.make(Path(tempfile.mkdtemp(prefix="sb-%s-" % tag, dir=str(rundir))), pycache=pycache)
    if a.setup:
        setups.show(sb.root, checkout=a.checkout)                             # the declared set-up, whole, in every module's sandbox
    result = rundir / ("%s.result.json" % tag)
    log = logs / ("%s.log" % tag)
    env = sb.env(os.environ)
    # the run's prepared tree (tests/prepared.py: the fixture editions with their readers built), one for every module
    # and copy of the run, built by the first that asks, outside every sandbox and the checkout
    env["PARSEH_TEST_PREPARED"] = str(rundir / "prepared")
    env["PARSEH_TEST_COPY"] = str(copy)
    env["PARSEH_TEST_DISK"] = str(a.disk)
    # torch's compiler keeps its cache beside the temporary files, under the person's name: the run's own folder, so
    # that no module is said to have left it (test_booknames, test_getfreq, test_wordpack)
    env["TORCHINDUCTOR_CACHE_DIR"] = str(rundir / "torch")
    if a.reach:
        env.update(reach.env(rundir / "reach" / tag, Path(a.checkout).resolve(), env))
    script = path in a.scripts
    cmd = ([a.python, str(path)] if script else
           [a.python, str(HERE / "runone.py"), str(path), "--tier", a.tier, "--module-tier", mtier,
            "--result", str(result)] + (["--parts"] + list(parts) if parts else []))
    t0 = time.monotonic()
    with open(log, "w", encoding="utf-8") as fh:
        p = subprocess.Popen(cmd, cwd=str(a.checkout), env=env, stdout=fh, stderr=subprocess.STDOUT,
                             start_new_session=True)
        memfiles.LIVE.add(p.pid)
        timed_out = False
        try:
            p.wait(timeout=a.timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
        _kill(p.pid)                                     # the module's group, whatever it left running
        p.wait()
        memfiles.LIVE.discard(p.pid)
    seconds = time.monotonic() - t0
    got = json.loads(result.read_text(encoding="utf-8")) if result.is_file() else None
    if script and not timed_out:
        got = _read_script(log, p.returncode)
    if timed_out:
        status, code = "timeout", 1
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("\nrun.py: killed at its timeout of %d s, with every process it started\n" % a.timeout)
    elif got is None or (got.get("import_error")) or p.returncode not in (0, 1, 77):
        status, code = "error", p.returncode if p.returncode not in (0, 77) else 1
    else:
        rc = got.pop("_code", p.returncode)
        status, code = {0: "pass", 1: "fail", 77: "skip"}[rc], rc
        if status == "skip" and (got.get("passed") or 0) > 0:
            status = "partial"                           # some passed, some skipped: never green
    outside = sandbox.reached(sb.root)
    if outside:
        # it tried to reach outside the computer or to install (tests/sandbox.py): refused there, and never green
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("\nrun.py: the module tried to reach outside the computer or to install, refused:\n%s\n"
                     % "\n".join("  " + x for x in outside))
        if status in ("pass", "partial", "skip"):
            status, code = "fail", 1
    left = _left_in_tmp(sb.root)
    if left:
        # a folder or file the module made in its TMPDIR and never removed: in a plain run it stays in /tmp, a small
        # memory disk, for good (329 such folders in a day, a0.8.7); a module's own temporary store is
        # tests/modtemp.py folder(), removed when the module's process ends
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("\nrun.py: the module left in its TMPDIR, never removed:\n%s\n" % "\n".join("  " + x for x in left))
        if status in ("pass", "partial", "skip"):
            status, code = "fail", 1
    shutil.rmtree(sb.root, True)
    reached = None
    if a.reach:
        reached = reach.fold(rundir / "reach" / tag, Path(a.checkout).resolve())
        shutil.rmtree(rundir / "reach" / tag, True)
    result.unlink(missing_ok=True)
    got = got or {}
    return {"path": path, "tier": mtier, "parts": parts, "copy": copy, "status": status, "exit": code,
            "seconds": seconds, "counts": got.get("counts"), "skips": got.get("skips") or [],
            "left_out": got.get("left_out") or [], "log": str(log), "outside": outside,
            "left_tmp": left, "reached": reached}


def _left_in_tmp(root):
    """What a module left in its sandbox's TMPDIR when its process group had ended -> sorted names."""
    try:
        return sorted(p.name for p in (Path(root) / "tmp").iterdir())
    except OSError:
        return []


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tests/run.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("modules", nargs="*")
    ap.add_argument("--tier", choices=testrecord.RUN_TIERS,
                    help="the tier to run (default full); named beside --script, its modules run with the script")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--copies", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--record")
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--tests-dir", default=str(HERE))
    ap.add_argument("--checkout", default=str(ROOT))
    ap.add_argument("--table", help="module -> [tier, why] as JSON (or a file of it), instead of tests/tiers_table.py")
    ap.add_argument("--script", action="append", default=[],
                    help="a script of checks to run as itself, in a sandbox, read by its lines (tests/smoke.py)")
    ap.add_argument("--list", action="store_true", help="say each module's tier and where it came from, run nothing")
    ap.add_argument("--setup", choices=sorted(setups.SETUPS),
                    help="the set-up (the copy's installs, or PARSEH_TEST_PARTS), declared, checked and shown to every module")
    ap.add_argument("--files", choices=("auto", "memory", "disk"), default="auto",
                    help="where the modules' sandboxes are (tests/memfiles.py): in memory where the computer has it")
    ap.add_argument("--reach", action="store_true",
                    help="write down what each module runs and opens, for the map of tests/reach.py (--keep), beside the record")
    ap.add_argument("--against", help="an earlier run's record, or `release` (the last release's, tests/baseline/): say which reds are new and which are as before")
    a = ap.parse_args(argv)
    table = _table(a.table)
    a.scripts = [Path(x).resolve() for x in a.script]
    tier_named = a.tier is not None
    a.tier = a.tier or "full"
    # --script alone runs the script alone; with modules or a tier named, those run with it
    mods = _modules(a.tests_dir, a.modules) if (a.modules or tier_named or not a.scripts) else []
    mods += a.scripts
    if a.list and a.setup:                              # a laid copy checked before a run: the set-up first
        probed = setups.probe(checkout=a.checkout)
        wrong = setups.problems(a.setup, probed)
        print("[%s] setup %s: %s" % (a.setup, a.setup, setups.say(probed)), flush=True)
        for line in wrong:
            print("[%s] NOT %s: %s" % (a.setup, a.setup.upper(), line), flush=True)
        if wrong:
            return 2
    if a.list:
        for m in mods:
            t, parts, where = tiers.of_module(m, table)
            print("%s\t%s\t%s%s" % (t, where, m.name, ("\t" + " ".join(parts)) if parts else ""))
        return 0
    leftovers.clear(a.checkout)
    takes = tiers.runs(a.tier)
    tag = "[%s] " % a.setup if a.setup else ""
    probed = None
    if a.setup:
        probed = setups.probe(checkout=a.checkout)
        wrong = setups.problems(a.setup, probed)
        print("%ssetup %s: %s" % (tag, a.setup, setups.say(probed)), flush=True)
        if wrong:
            for line in wrong:
                print("%sNOT %s: %s" % (tag, a.setup.upper(), line), flush=True)
            return 2
    earlier = None
    if a.against:
        earlier, why = testrecord.read_base(a.against, "py", a.setup)
        if why:
            print("%sNOT STARTED: --against: %s" % (tag, why), flush=True)
            return 2
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    base = Path(os.environ.get("TMPDIR") or tempfile.gettempdir())
    need = NEED + NEED_EACH * max(1, a.jobs)
    files = memfiles.asked(a.files, a.tier)
    try:
        memfiles.choose(need, files, base)
    except memfiles.Refused as e:
        print("%sNOT STARTED: %s" % (tag, e), flush=True)
        return 2
    record = Path(a.record) if a.record else base / ("parseh-test-record-%s.json" % stamp)
    logs = record.with_name(record.stem + "-logs")
    logs.mkdir(parents=True, exist_ok=True)
    rec = testrecord.new("py", a.tier, root=a.checkout)
    # the Python the modules run under, not the runner's own (a run with --python said 3.12 for 3.14)
    said = subprocess.run([a.python, "-c", "import sys; print('%d.%d.%d' % sys.version_info[:3])"],
                          capture_output=True, text=True, timeout=120).stdout.strip()
    rec["python"] = said or rec["python"]
    if a.setup:
        rec["setup"] = {"name": a.setup, "probe": probed}
    jobs = []
    for m in mods:
        t, parts, _ = tiers.of_module(m, table)
        if t not in takes and m not in a.scripts:       # a script named runs whatever the tier
            rec["left_out"].append({"name": m.name, "tier": t})
            continue
        jobs += [(m, t, parts, c) for c in range(a.copies)]
    watch_each = a.jobs == 1
    laid = _first_start(Path(a.checkout), a.python)
    if laid:
        print("%slaid as at Parseh's first start: %d files (tests/lib/copy-ignored.txt)" % (tag, laid), flush=True)
    rec["first_start"] = laid
    before = checkoutguard.snapshot(Path(a.checkout))
    lock = threading.Lock()
    done = []

    def run(job):
        snap = checkoutguard.snapshot(Path(a.checkout)) if watch_each else None
        r = _one(job, a, rundir, logs, pycache)
        if watch_each:
            r["checkout"] = checkoutguard.changes(snap, checkoutguard.snapshot(Path(a.checkout)))
        with lock:
            done.append(r)
            print("%s%-7s %7.1f s  %s%s" % (tag, r["status"], r["seconds"], r["path"].name,
                                          ("  copy %d" % r["copy"]) if a.copies > 1 else ""), flush=True)
            for line in r.get("checkout") or []:
                print("%s        left in the checkout: %s" % (tag, line), flush=True)
            for line in r.get("outside") or []:
                print("%s        REACHED OUTSIDE, refused: %s" % (tag, line), flush=True)
            for line in r.get("left_tmp") or []:
                print("%s        LEFT IN ITS TMPDIR: %s" % (tag, line), flush=True)
            if r["status"] in testrecord.RED:
                print("%s        log: %s" % (tag, r["log"]), flush=True)
        return r

    with memfiles.place(need, files, base) as at:
        rundir, pycache, a.disk = at.path, at.path / "pycache", at.disk
        print("%s%s" % (tag, at.said), flush=True)
        if a.jobs > 1:
            with ThreadPoolExecutor(max_workers=a.jobs) as ex:
                list(ex.map(run, jobs))
        else:
            for j in jobs:
                run(j)
    rec["memory"] = at.record()
    print("%s%s" % (tag, at.peak_line()), flush=True)
    order = {(j[0], j[3]): n for n, j in enumerate(jobs)}
    lists = {}
    for r in sorted(done, key=lambda r: order[(r["path"], r["copy"])]):
        try:
            name = str(r["path"].relative_to(Path(a.checkout).resolve()))
        except ValueError:
            name = "%s/%s" % (r["path"].parent.name, r["path"].name)
        if r["reached"]:
            lists[name] = r["reached"]
        testrecord.add(rec, name, r["tier"], r["status"], r["exit"], r["seconds"], counts=r["counts"],
                       skips=r["skips"], parts=r["parts"], copy=r["copy"], log=r["log"], left_out=r["left_out"],
                       checkout=r.get("checkout"))
    rec["left_out"] += testrecord.parts_left("py", [i["name"] for i in rec["items"]])
    after = checkoutguard.snapshot(Path(a.checkout))
    changed = checkoutguard.changes(before, after)
    if testparts.folder_of():
        used = sorted({p for i in rec["items"] for p in i["parts"]})
        rec["parts"] = testparts.about(used)
        changed += ["PARSEH_TEST_PARTS: " + line for line in testparts.verify()]   # a copy a test wrote in
    testrecord.finish(rec, {"before": checkoutguard.digest(before), "after": checkoutguard.digest(after),
                            "changed": changed})
    if earlier:
        rec["against"] = testrecord.against(rec, earlier, a.against)
    testrecord.write(rec, record)
    if a.reach:
        print("%swhat each reached: %s" % (tag, reach.write_lists(record.with_name(record.stem + "-reach.json.gz"), rec, lists)))
    for line in changed:
        print("%sCHECKOUT CHANGED  %s" % (tag, line))
    for left in rec["left_out"]:
        print("%sleft out (%s): %s%s" % (tag, left["tier"], left["name"], ", " + left["part"] if "part" in left else ""))
    code = testrecord.exit_code(rec)
    for line in testrecord.summary(rec):
        print(tag + line)
        if line.startswith(("skipped in part:", "skipped whole:")):
            want = "partial" if line.startswith("skipped in part") else "skip"
            for i in rec["items"]:
                if i["status"] == want:
                    for sk in i["skips"]:
                        print("%s    %s%s: %s" % (tag, i["name"], (" " + sk["test"]) if sk["test"] else "", sk["reason"]))
    for line in testrecord.against_lines(rec, rec["against"]) if earlier else ():
        print(tag + line)
    print("%s%s  in %.0f s  record %s" % (tag, {0: "GREEN", 1: "RED", 77: "SKIPPED"}[code], rec["seconds"], record))
    return code


if __name__ == "__main__":
    sys.exit(main())
