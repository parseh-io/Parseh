# SPDX-License-Identifier: GPL-3.0-or-later
"""RUN THE BROWSER SUITES BY TIER, EACH IN A COPY OF THE CHECKOUT (a0.8.7 tests rework, B4).

    python3 tests/run_browser.py --tier gate|full|timing|installed|lint [--slots 4] [--only a,b] [--list]
                                 [--timeout 900] [--out DIR] [--root CHECKOUT]

Its tests: tests/test_run_browser.py.  The tiers (TODOs/PROMPT-a0.8.7-tests-rework.md, section 4; tests/lib/tiers.json):
  lint       tests/lib/browserlint.py over tests/*.mjs (seconds; a report until the suites are migrated)
  gate       the suites tiers.json names "gate": one per page x form, a person's main path (about 15 minutes)
  full       every suite but the timing and installed ones (and the gate's): before a release, four at once
  timing     the suites that assert on seconds, ALONE on the computer, one after another; their numbers recorded
  installed  the suites that need a named real part (models, the network); run where the parts are

WHERE A SUITE RUNS.  Never in the checkout.  Each slot is a `git worktree` of the checkout's HEAD made in the run's
folder, with the few ignored files the suites need copied in (tests/lib/copy-ignored.txt: fonts, lib/langs.css;
never the owner's data).  Before every suite the slot is put back to that state (`git reset --hard`, `git clean
-ffdx` but for those files), so each suite starts from a pristine copy; after it, what the suite left in its copy is
compared (tests/checkoutguard.py when the checkout has it, else git's own list of what differs from the pristine copy,
__pycache__ aside) and anything it wrote is a red that names the paths.  The copies are removed at the end: only those
this run made.  Uncommitted changes are NOT in the copies: the run says so.

THE SLOTS are suite-run.sh's (the same lock files in PARSEH_LOCK_DIR, default ~/.cache): a slot each, the suite lock
shared; the timing tier takes it whole (--alone), so nothing else runs beside it.

VERDICTS.  exit 0 green; 77 skipped (the line `SKIP: <reason>`); exit 0 with a SKIP line is skipped too, never green
(the old way; the lint names those suites); a timeout (tiers.json "slow" multiplies it per suite) or any other exit is
red.  The run exits 0 when all is green, 1 when anything is red, 77 when nothing is red but something was skipped.

THE RECORD: <out>/record.jsonl, one line for the run ({"kind": "run", commit, tier, python, host, started, alone,
dirty, left_out}) and one per suite ({"kind": "browser", name, tier, verdict, exit, seconds, skip_reason, checkout,
numbers, log, copy}); <out>/logs/<suite>.log; <out>/summary.txt.  The format is shared with tests/run.py (tests-py).
"""
import argparse
import contextlib
import datetime
import fcntl
import json
import os
import platform
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXIT = {"green": 0, "red": 1, "skipped": 77}
TIERS = ("lint", "gate", "full", "timing", "installed")


def git(root, *args, check=True):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=check).stdout


# ---------------------------------------------------------------- what runs

def load_lint(root):
    sys.path.insert(0, str(Path(root) / "tests" / "lib"))
    sys.path.insert(0, str(HERE / "lib"))
    import browserlint
    return browserlint


def choose(root, tier, only=None):
    """(the suites of the tier, in order; what is left out and why)."""
    root = Path(root)
    tiers = json.loads((root / "tests" / "lib" / "tiers.json").read_text(encoding="utf-8"))
    lint = load_lint(root)
    files = sorted((root / "tests").glob("*.mjs"))
    modules = {f.path for f in lint.lint_files(files, root) if f.rule == "no-checks"}
    suites, left = [], []
    for f in files:
        name, rel = f.stem, f"tests/{f.name}"
        head = "\n".join(f.read_text(encoding="utf-8", errors="replace").split("\n")[:14])
        if "Not a suite" in head:
            left.append(f"{name}: Not a suite")
            continue
        if rel in modules:
            left.append(f"{name}: a shared module (imported by other suites)" if _imported(name, files)
                        else f"{name}: a shared module (it runs nothing)")
            continue
        own = "timing" if name in tiers.get("timing", []) else "installed" if name in tiers.get("installed", []) else "full"
        if tier == "gate":
            if name in tiers.get("gate", []):
                suites.append(name)
        elif tier == own:
            suites.append(name)
        elif tier == "full":
            left.append(f"{name}: {own} tier")
    if only:
        want = set(only)
        suites = [s for s in suites if s in want]
    return suites, left


def _imported(name, files):
    pat = re.compile(r"""['"]\./%s\.mjs['"]""" % re.escape(name))
    return any(pat.search(f.read_text(encoding="utf-8", errors="replace")) for f in files if f.stem != name)


# ---------------------------------------------------------------- the slots

@contextlib.contextmanager
def slot_lock(alone, slots):
    """suite-run.sh's locks: the suite lock (shared, or whole when alone) and, when not alone, a free slot."""
    d = Path(os.environ.get("PARSEH_LOCK_DIR") or Path.home() / ".cache")
    main = open(d / "parseh-suite.lock", "a+")
    slot = None
    try:
        if alone:
            fcntl.flock(main, fcntl.LOCK_EX)
        else:
            while slot is None:
                for s in range(1, slots + 1):
                    f = open(d / f"parseh-suite-slot{s}.lock", "a+")
                    try:
                        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        slot = f
                        break
                    except BlockingIOError:
                        f.close()
                if slot is None:
                    time.sleep(2)
            fcntl.flock(main, fcntl.LOCK_SH)
        yield
    finally:
        main.close()
        if slot:
            slot.close()


class Copy:
    """One slot's copy of the checkout: made once, put back to pristine before each suite."""

    def __init__(self, root, where, commit, keep):
        self.root, self.path, self.commit = Path(root), Path(where), commit
        git(self.root, "worktree", "add", "-q", "--detach", str(self.path), commit)
        self.keep = []
        for rel in keep:
            src = self.root / rel
            if src.is_dir():
                shutil.copytree(src, self.path / rel, dirs_exist_ok=True, symlinks=True)
            elif src.exists():
                (self.path / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, self.path / rel)
            else:
                continue
            self.keep.append(rel)
        self.kept = self._hash_keep()

    def _hash_keep(self):
        import hashlib
        out = {}
        for rel in self.keep:
            p = self.path / rel
            for f in ([p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())):
                out[f.relative_to(self.path).as_posix()] = hashlib.md5(f.read_bytes()).hexdigest()
        return out

    def reset(self):
        git(self.path, "reset", "-q", "--hard", self.commit)
        args = ["clean", "-qffdx"]
        for rel in self.keep:
            args += ["-e", "/" + rel.rstrip("/")]
        git(self.path, *args)
        if self._hash_keep() != self.kept:            # a suite rewrote a kept file: copy it again
            for rel in self.keep:
                src, dst = self.root / rel, self.path / rel
                if src.is_dir():
                    shutil.rmtree(dst, ignore_errors=True)
                    shutil.copytree(src, dst, symlinks=True)
                else:
                    shutil.copy2(src, dst)

    def guard_save(self, file):
        g = self.path / "tests" / "checkoutguard.py"
        if g.exists():
            subprocess.run([sys.executable, str(g), "save", str(file)], cwd=self.path, check=True, capture_output=True)
            return "checkoutguard.py"
        return "git-status"

    def guard_check(self, how, file):
        """'same', or 'changed: <paths>'."""
        if how == "checkoutguard.py":
            p = subprocess.run([sys.executable, str(self.path / "tests" / "checkoutguard.py"), "check", str(file)],
                               cwd=self.path, capture_output=True, text=True)
            return "same" if p.returncode == 0 else "changed: " + " ".join((p.stdout + p.stderr).split())[:2000]
        out = git(self.path, "status", "--porcelain=v1", "--ignored=matching", "-uall")
        moved = []
        for line in out.splitlines():
            path = line[3:].strip().strip('"')
            if "__pycache__" in path.split("/") or path.endswith(".pyc"):
                continue
            if any(path == k.rstrip("/") or path.startswith(k.rstrip("/") + "/") for k in self.keep):
                continue
            moved.append(path)
        if self._hash_keep() != self.kept:
            moved.append("(a kept ignored file: " + ", ".join(self.keep) + ")")
        return "same" if not moved else "changed: " + " ".join(sorted(moved))[:2000]

    def remove(self):
        git(self.root, "worktree", "remove", "--force", str(self.path), check=False)
        shutil.rmtree(self.path, ignore_errors=True)


# ---------------------------------------------------------------- one suite

def run_one(copy, name, tier, timeout, out):
    copy.reset()
    # the suite's TMPDIR is SHORT, under the runner's own TMPDIR and never under --out: Chromium puts its
    # SingletonSocket there, and a unix socket's path is at most 107 bytes ("Socket path too long", then abort)
    tmp = Path(tempfile.mkdtemp(prefix="pb-", dir=os.environ.get("TMPDIR") or "/tmp"))
    numbers = out / "numbers" / f"{name}.jsonl"
    numbers.parent.mkdir(parents=True, exist_ok=True)
    log = out / "logs" / f"{name}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    before = out / "guard" / f"{name}.before"
    before.parent.mkdir(parents=True, exist_ok=True)
    how = copy.guard_save(before)
    env = dict(os.environ, TMPDIR=str(tmp), NO_COLOR="1", PARSEH_NUMBERS=str(numbers))
    t0 = time.time()
    timed_out = False
    with open(log, "w", encoding="utf-8") as lf:
        p = subprocess.Popen(["deno", "run", "--allow-all", f"tests/{name}.mjs"], cwd=copy.path, env=env,
                             stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            for sig in (signal.SIGTERM, signal.SIGKILL):
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(p.pid, sig)
                try:
                    p.wait(timeout=10)
                    break
                except subprocess.TimeoutExpired:
                    continue
            code = p.returncode if p.returncode is not None else -9
    seconds = round(time.time() - t0, 1)
    text = log.read_text(encoding="utf-8", errors="replace")
    skip = next((l[5:].strip() for l in text.splitlines() if l.startswith("SKIP:")), "")
    if timed_out:
        verdict = "timeout"
    elif code == EXIT["skipped"] or (code == 0 and skip):
        verdict = "skipped"
    elif code == 0:
        verdict = "green"
    else:
        verdict = "red"
    checkout = copy.guard_check(how, before)
    if checkout != "same" and verdict in ("green", "skipped"):
        verdict = "red"
    nums = []
    if numbers.exists():
        nums = [json.loads(l) for l in numbers.read_text().splitlines() if l.strip()]
    left = sum(1 for _ in tmp.rglob("*"))
    shutil.rmtree(tmp, ignore_errors=True)
    return {"kind": "browser", "name": name, "tier": tier, "verdict": verdict, "exit": code, "seconds": seconds,
            "skip_reason": skip if verdict == "skipped" else "", "old_skip": bool(code == 0 and skip),
            "checkout": checkout, "guard": how, "numbers": nums, "tmp_left": left, "tmp": str(tmp), "log": str(log), "copy": str(copy.path)}


# ---------------------------------------------------------------- the run

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--tier", choices=TIERS, required=True)
    ap.add_argument("--slots", type=int, default=int(os.environ.get("PARSEH_SUITE_SLOTS", 4)))
    ap.add_argument("--only", default="")
    ap.add_argument("--list", action="store_true", help="say what would run, run nothing")
    ap.add_argument("--timeout", type=int, default=900, help="seconds a suite may take (tiers.json 'slow' multiplies it)")
    ap.add_argument("--out", default="")
    ap.add_argument("--root", default=str(HERE.parent))
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()

    if a.tier == "lint":
        lint = load_lint(root)
        found = lint.lint_files(sorted((root / "tests").glob("*.mjs")), root)
        for f in found:
            print(f)
        print(f"\nlint: {len(found)} findings (a report: the suites are not migrated yet)")
        return 0

    suites, left = choose(root, a.tier, [s for s in a.only.split(",") if s])
    tiers = json.loads((root / "tests" / "lib" / "tiers.json").read_text(encoding="utf-8"))
    if a.list:
        print(f"{a.tier}: {len(suites)} suites\n  " + "\n  ".join(suites))
        print(f"left out: {len(left)}\n  " + "\n  ".join(left))
        return 0

    alone = a.tier == "timing"
    slots = 1 if alone else max(1, a.slots)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = Path(a.out) if a.out else Path(os.environ.get("TMPDIR") or "/tmp") / f"parseh-browser-run-{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    commit = git(root, "rev-parse", "HEAD").strip()
    dirty = [l for l in git(root, "status", "--porcelain").splitlines() if l.strip()]
    keepfile = root / "tests" / "lib" / "copy-ignored.txt"
    keep = [l.strip() for l in keepfile.read_text().splitlines() if l.strip() and not l.startswith("#")] if keepfile.exists() else []
    py = subprocess.run([os.environ.get("PARSEH_PYTHON", sys.executable), "--version"], capture_output=True, text=True).stdout.strip()
    head = {"kind": "run", "side": "browser", "commit": commit, "tier": a.tier, "python": py, "host": platform.node(),
            "started": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "alone": alone,
            "slots": slots, "dirty": bool(dirty), "left_out": left}
    record = open(out / "record.jsonl", "w", encoding="utf-8")
    record.write(json.dumps(head) + "\n")
    record.flush()
    if dirty:
        print(f"note: the checkout has {len(dirty)} uncommitted change(s); the copies are of {commit[:10]} without them")

    todo = queue.Queue()
    for s in suites:
        todo.put(s)
    rows, lock = [], threading.Lock()
    copies = []

    def worker(n):
        copy = None
        try:
            while True:
                try:
                    name = todo.get_nowait()
                except queue.Empty:
                    return
                with slot_lock(alone, a.slots if not alone else 1):
                    if copy is None:
                        copy = Copy(root, out / f"copy{n}", commit, keep)
                        with lock:
                            copies.append(copy)
                    t = a.timeout * float(tiers.get("slow", {}).get(name, 1))
                    row = run_one(copy, name, a.tier, t, out)
                with lock:
                    rows.append(row)
                    record.write(json.dumps(row) + "\n")
                    record.flush()
                    print(f"{row['verdict']:8} {row['seconds']:7.1f}s  {name}" +
                          (f"  ({row['skip_reason']})" if row["skip_reason"] else "") +
                          (f"  checkout {row['checkout']}" if row["checkout"] != "same" else ""), flush=True)
        finally:
            pass

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(1, min(slots, max(1, len(suites))) + 1)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    for c in copies:
        c.remove()
    record.close()

    count = lambda v: sum(1 for r in rows if r["verdict"] == v)
    old = sum(1 for r in rows if r["old_skip"])
    summary = (f"{a.tier}: {len(rows)} suites -- {count('green')} green, {count('red')} red, {count('timeout')} timed out, "
               f"{count('skipped')} skipped (not green{', ' + str(old) + ' skipped the old way' if old else ''}); "
               f"{sum(r['seconds'] for r in rows):.0f} s of suites; record {out / 'record.jsonl'}")
    lines = [summary] + [f"  {r['verdict']}: {r['name']}" + (f" ({r['skip_reason']})" if r["skip_reason"] else "") +
                         (f" -- checkout {r['checkout']}" if r["checkout"] != "same" else "")
                         for r in sorted(rows, key=lambda r: (r["verdict"] == "green", r["name"])) if r["verdict"] != "green"]
    (out / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    if count("red") or count("timeout"):
        return EXIT["red"]
    return EXIT["skipped"] if count("skipped") else EXIT["green"]


if __name__ == "__main__":
    sys.exit(main())
