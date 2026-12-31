# SPDX-License-Identifier: GPL-3.0-or-later
"""RUN THE BROWSER SUITES BY TIER, EACH IN A COPY OF THE CHECKOUT (a0.8.7 tests rework, B4).

    python3 tests/run_browser.py --tier gate|full|timing|installed|lint [--slots 4] [--only a,b] [--list]
                                 [--timeout 900] [--out DIR] [--root CHECKOUT] [--setup bare|full]
                                 [--parts dict:fa,analysis:fa] [--files auto|memory|disk]

THE TWO SET-UPS (one shape with tests/run.py, the coordinator's ruling 12-25).  `--setup bare|full` declares the
set-up of the checkout the run is started in (--root): a throwaway copy laid as a first install (bare) or with
everything Parseh can install (full).  The runner reads what that copy has installed (tests/setups.py: dict/<code>.db, analysis/,
stt/, sentmodel/, glossmodel/, corpus/, mt/), refuses a declaration it does not match (exit 2, nothing run), writes
the set-up and what it found into the record, names it on every line it prints, and LINKS each of those installs into
every slot copy at its own place (a link, never a copy: a suite that writes there writes into the laid copy, which is
why a set-up is a throwaway copy, never a worktree).  Without --setup the copies hold only what git and
copy-ignored.txt give, no dictionary, analyzer or model, and a suite that needs one says SKIP.  --parts is the other
way to give the copies parts (each named part of tests/parts.py's kept copies, PARSEH_TEST_PARTS, copied in); it is
not a set-up of its own and is refused beside --setup.

WHAT A SUITE NEEDS OF ITS SET-UP (the coordinator, 12-26; as tests/installed.py's needs_dictionaries for Python): a
line `// Needs: dict:fa, corpus:fa-en.db` in a suite's first 14 lines, each part named as tests/setups.py's probe
names it (a kind alone, or kind:what).  Before anything runs: in a set-up that lacks a part BY DESIGN (the bare one:
no analyzer, corpus, translator, models, and only the dictionaries it was laid with; no --setup: nothing but git's),
the suite is left out, "not in this set-up", with what it needs; in a set-up that should hold the part (the full one
holds every part) and does not, it is a RED of the set-up, not run.  A suite whose needs are held and that still
skips is red too: a part it needs was missing where the set-up says it is there.  A skip is never green.

Its tests: tests/test_run_browser.py.  The tiers (TODOs/PROMPT-a0.8.7-tests-rework.md, section 4; tests/lib/tiers.json):
  lint       tests/lib/browserlint.py over tests/*.mjs (seconds); red on any finding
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

WHERE THE COPIES AND THE SUITES' FILES ARE: in memory where the computer has it (tests/memfiles.py), in one folder of
the run's own, removed at the end; under TMPDIR for the timing tier, on a computer without, and with `--files disk`.
Each suite's TMPDIR is short, for the browser's socket: where TMPDIR is long the suites' files are in a second folder of
the run's, in memory when the run's files are, and the first lines and the record say where.  The record, the logs and
the numbers are in --out either way.  A set-up's installs
stay links: gigabytes of models are never copied into memory.  The run says the most its files took, and is refused
(exit 2) where there is less memory free than it needs.

THE SLOTS are suite-run.sh's (the same lock files in PARSEH_LOCK_DIR, default ~/.cache): a slot each, the suite lock
shared; the timing tier takes it whole (--alone), so nothing else runs beside it.  Before those, with PARSEH_RUN_LOCKS naming the parallel lanes'
lock folder, the timing tier takes every *.lock there, in name order (tests/README.md): it is not wrapped in flock as well.

VERDICTS.  exit 0 green; 77 skipped (the line `SKIP: <reason>`); exit 0 with a SKIP line is skipped too, never green
(the old way; the lint names those suites); a timeout (tiers.json "slow" multiplies it per suite) or any other exit is
red.  A suite that ran its checks but skipped some (check.mjs's skipped(), its last line COUNTS {...} with passed > 0)
is "partial", skipped in part.  The run's exit is the shared rule (tests/testrecord.py, exit_code): 1 when anything is
red or the checkout changed, 77 when anything was skipped in part or whole (or nothing ran), 0 only when every suite
ran everything.  The summary has four lines: green, skipped in part, skipped whole, red.

THE RECORD: <out>/record-browser.json, one JSON document in tests-py's schema "parseh-test-record/1" (side
"browser"; each suite an item, named tests/<suite>.mjs, status pass|partial|skip|fail|timeout); beside it tests/run.py
writes record-py.json, and a reader globs record-*.json.  Fields of this side's own, beyond the schema: the run's
"alone", "slots" and "guard"; each item's "old_skip" (exit 0 with a SKIP line) and "tmp_left" (what it left in its
TMPDIR); each left-out entry's "why".  When the checkout has tests/testrecord.py, the record is validated with it
and an invalid record makes the run red.  <out>/logs/<suite>.log; <out>/summary.txt.
"""
import argparse
import contextlib
import datetime
import fcntl
import hashlib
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
sys.path.insert(0, str(HERE))
import laysetup  # noqa: E402
import memfiles  # noqa: E402
import reach  # noqa: E402
import testrecord  # noqa: E402

# What a slot's files need in memory (its copy of the checkout, its suite's TMPDIR and browser profile).  Measured
# 2026-12-28 (d1f7a671, the full tier): 1.1 GB at the most at four slots in the full set-up, 1.5 GB at eight in the bare one.
NEED_EACH = 3 * memfiles.GB // 4
EXIT = {"green": 0, "red": 1, "skipped": 77}
TIERS = ("lint", "gate", "full", "timing", "installed")


# WHAT PARSEH ITSELF LEAVES IN THE FOLDER IT RUNS FROM, not the suite: a changed path named here is still a red (it
# must stay seen, and it is a write into the checkout all the same), but it is said as the product's, so that nobody
# mends the suite for it.  markdown/exlex/texput.log: the xelatex font probe (markdown/exlex/envsetup.py
# _italian_registered) compiles .probe.tex with -output-directory markdown/exlex, and xelatex names its log texput.log
# when it never got to read the file (two probes at once, one deleting the other's .probe.tex).  Take a path out
# of this list when the product stops leaving it.
PRODUCT_LEFTOVERS = {
    "markdown/exlex/texput.log": "Parseh's xelatex probe, not the suite's",
}


def labelled(lines):
    """The guard's lines ("path: what"), each of PRODUCT_LEFTOVERS with its "(whose)" after it."""
    out = []
    for line in lines:
        path = line.split(": ", 1)[0].rstrip("/")
        why = PRODUCT_LEFTOVERS.get(path)
        out.append(f"{line} ({why})" if why and not line.endswith(f"({why})") else line)
    return out


def git(root, *args, check=True):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=check).stdout


# ---------------------------------------------------------------- what runs

def load_lint(root):
    sys.path.insert(0, str(Path(root) / "tests" / "lib"))
    sys.path.insert(0, str(HERE / "lib"))
    import browserlint
    return browserlint


def load_setups(root):
    """tests/setups.py of the run's checkout (tests-py's: what a copy has installed, and what a set-up must hold)."""
    import importlib.util
    for d in (Path(root) / "tests", HERE):
        f = d / "setups.py"
        if f.exists():
            sys.path.insert(0, str(d))
            spec = importlib.util.spec_from_file_location("setups", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise SystemExit("--setup: no tests/setups.py in the checkout")


def choose(root, tier, only=None):
    """(the suites of the tier, in order; what is left out and why)."""
    root = Path(root)
    tiers = json.loads((root / "tests" / "lib" / "tiers.json").read_text(encoding="utf-8"))
    lint = load_lint(root)
    files = sorted((root / "tests").glob("*.mjs"))
    modules = {f.path for f in lint.lint_files(files, root) if f.rule == "no-checks"}
    tools = tiers.get("tools", {})
    # a tool (tiers.json "tools": guide_shots, which takes the guide's pictures) is never run as a check
    asked = sorted(set(only or ()) & set(tools))
    if asked:
        raise SystemExit("--only: " + ", ".join(f"{n} is a tool, not a suite ({tools[n]})" for n in asked) +
                         "; run it yourself with deno, it is never counted as a check")
    suites, left = [], []
    for f in files:
        name, rel = f.stem, f"tests/{f.name}"
        if name in tools:
            left.append(f"{name}: a tool, not a suite (tests/lib/tiers.json tools)")
            continue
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


# ---------------------------------------------------------------- what a suite needs of its set-up

# A suite says what it needs of the set-up in its first 14 lines, as a Python test says it with tests/installed.py:
#     // Needs: dict:fa, dict:fa.sounds.kaamel, corpus, mt
# each a part as tests/setups.py's probe names it: a kind alone (its folder holds something: analysis, corpus, mt,
# sentmodel, glossmodel, stt) or kind:what (dict:<name> is dict/<name>.db; corpus:fa-en.db a file of corpus/).
NEEDS = re.compile(r"^\s*//\s*Needs:\s*(.+?)\s*$")
# what a set-up lacks BY DESIGN (tests/setups.py SETUPS): there a suite that needs it is "not in this set-up", listed
# before anything runs.  A part a set-up should hold and does not is the SET-UP's red.  The full set-up holds every
# part (setups.problems: every folder, every dictionary Parseh can install); the bare one dictionaries only, and of
# those the ones it was laid with.  Without --setup the copies hold only what git tracks: every part is lacking.
ABSENT_BY_DESIGN = {"bare": {"analysis", "sentmodel", "glossmodel", "corpus", "mt", "stt", "dict"}, "full": set()}


def needs_of(path):
    """The parts a suite says it needs (its `// Needs:` line), in order."""
    try:
        head = Path(path).read_text(encoding="utf-8", errors="replace").split("\n")[:14]
    except OSError:
        return []
    out = []
    for line in head:
        m = NEEDS.match(line)
        if m:
            out += [n.strip() for n in m.group(1).split(",") if n.strip()]
    return out


def lacking(needs, kinds):
    """The needs the set-up's probe (its "kinds": {kind: [what, ...]}) does not hold."""
    out = []
    for n in needs:
        kind, _sep, what = n.partition(":")
        have = kinds.get(kind) or []
        if not have or (what and what not in have):
            out.append(n)
    return out


def sort_by_setup(root, suites, setup, kinds):
    """(the suites that run, [left-out lines: not in this set-up], {suite: why it is the set-up's red})."""
    run, left, red = [], [], {}
    for name in suites:
        lacks = lacking(needs_of(Path(root) / "tests" / f"{name}.mjs"), kinds)
        if not lacks:
            run.append(name)
            continue
        if setup is None:
            left.append(f"{name}: not in this set-up (it needs {', '.join(lacks)}; no --setup: the copies hold only "
                        "what git tracks)")
        elif all(n.partition(":")[0] in ABSENT_BY_DESIGN[setup] for n in lacks):
            left.append(f"{name}: not in this set-up (it needs {', '.join(lacks)}; the {setup} set-up has none by design)")
        else:
            red[name] = (f"the {setup} set-up lacks what this suite needs and the set-up should hold: {', '.join(lacks)} "
                         "(the set-up's red: lay it again)")
    return run, left, red


def _imported(name, files):
    pat = re.compile(r"""['"]\./%s\.mjs['"]""" % re.escape(name))
    return any(pat.search(f.read_text(encoding="utf-8", errors="replace")) for f in files if f.stem != name)


# ---------------------------------------------------------------- the slots

# the run locks of the parallel lanes (the coordinator, 12-26): one run at a time on each, and a timing run takes
# every *.lock in their folder, in name order (family-run, product-run, py-run, sweep-run, ...), so nothing runs beside it
def run_locks(folder):
    return sorted(Path(folder).glob("*.lock"))


@contextlib.contextmanager
def slot_lock(alone, slots):
    """suite-run.sh's locks: the suite lock (shared, or whole when alone) and, when not alone, a free slot.  Alone (the
    timing tier) and with PARSEH_RUN_LOCKS naming the lanes' lock folder: first every *.lock there, in name order."""
    d = Path(os.environ.get("PARSEH_LOCK_DIR") or Path.home() / ".cache")
    held = []
    # (Python opens these files non-inheritable, PEP 446: a suite or a server it starts never holds a lock -- the
    # runner's own form of `flock -o`)
    if alone and os.environ.get("PARSEH_RUN_LOCKS"):
        for n in run_locks(os.environ["PARSEH_RUN_LOCKS"]):
            f = open(n, "a+")
            print(f"timing tier: waiting for {f.name}", flush=True)
            fcntl.flock(f, fcntl.LOCK_EX)
            held.append(f)
    main = open(d / "parseh-suite.lock", "a+")
    slot = None
    try:
        if alone:
            fcntl.flock(main, fcntl.LOCK_EX)
        else:
            # any of the computer's four, as suite-run.sh: a run of one suite waited for the first, held by another
            # lane, with three free
            many, since = max(slots, int(os.environ.get("PARSEH_SUITE_SLOTS") or 4)), time.monotonic()
            told = False
            while slot is None:
                for s in range(1, many + 1):
                    f = open(d / f"parseh-suite-slot{s}.lock", "a+")
                    try:
                        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        slot = f
                        break
                    except BlockingIOError:
                        f.close()
                if slot is None:
                    if not told and time.monotonic() - since > 5:
                        told = True
                        print(f"waiting for a slot: other runs hold all {many} ({d}/parseh-suite-slot*.lock)", flush=True)
                    time.sleep(2)
            fcntl.flock(main, fcntl.LOCK_SH)
        yield
    finally:
        main.close()
        if slot:
            slot.close()
        for f in reversed(held):
            f.close()


class Copy:
    """One slot's copy of the checkout: made once, put back to pristine before each suite."""

    def __init__(self, root, where, commit, keep, parts=None, links=None):
        self.root, self.path, self.commit = Path(root), Path(where), commit
        git(self.root, "worktree", "add", "-q", "--detach", str(self.path), commit)
        self.keep, self.src = [], {}
        # the declared set-up's installs (--setup): each linked to its place, put back if a suite took it away
        self.links = dict(links or {})
        self._link()
        # the installed parts of the full set-up (--parts): each unit copied from the tests' kept copies to its place
        # in the copy, and kept like the ignored files (put back if a suite changed it, never counted as left)
        for rel, base in (parts or {}).items():
            self.src[rel] = Path(base)
        for rel in list(keep) + list(self.src):
            src = self.src.get(rel, self.root) / rel
            if src.is_dir():
                shutil.copytree(src, self.path / rel, dirs_exist_ok=True, symlinks=True)
            elif src.exists():
                (self.path / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, self.path / rel)
            else:
                continue
            self.keep.append(rel)
        self.kept = self._hash_keep()

    def _link(self):
        for rel, target in self.links.items():
            at = self.path / rel
            if at.is_symlink() and os.readlink(at) == target:
                continue
            if at.is_symlink() or at.is_file():
                at.unlink()
            elif at.is_dir():
                shutil.rmtree(at)
            at.parent.mkdir(parents=True, exist_ok=True)
            at.symlink_to(target, target_is_directory=os.path.isdir(target))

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
        for rel in list(self.keep) + list(self.links):
            args += ["-e", "/" + rel.rstrip("/")]
        git(self.path, *args)
        self._link()
        if self._hash_keep() != self.kept:            # a suite rewrote a kept file: copy it again
            for rel in self.keep:
                src, dst = self.src.get(rel, self.root) / rel, self.path / rel
                if src.is_dir():
                    shutil.rmtree(dst, ignore_errors=True)
                    shutil.copytree(src, dst, symlinks=True)
                else:
                    shutil.copy2(src, dst)

    def guard_save(self, file):
        g = self.path / "tests" / "checkoutguard.py"
        if g.exists():
            subprocess.run([sys.executable, str(g), "save", str(file), "--root", str(self.path)], cwd=self.path,
                           check=True, capture_output=True)
            return "checkoutguard.py"
        return "git-status"

    def guard_check(self, how, file):
        """What changed in the copy, one line a path ("path: what"); [] when it is as it was."""
        if how == "checkoutguard.py":
            p = subprocess.run([sys.executable, str(self.path / "tests" / "checkoutguard.py"), "check", str(file),
                                "--root", str(self.path)], cwd=self.path, capture_output=True, text=True)
            if p.returncode == 0:
                return []
            return labelled([l for l in (p.stdout + p.stderr).splitlines() if l.strip()]
                            or [f"the guard said nothing (exit {p.returncode})"])
        out = git(self.path, "status", "--porcelain=v1", "--ignored=matching", "-uall")
        moved = []
        for line in out.splitlines():
            path = line[3:].strip().strip('"')
            if "__pycache__" in path.split("/") or path.endswith(".pyc"):
                continue
            if any(path == k.rstrip("/") or path.startswith(k.rstrip("/") + "/") for k in list(self.keep) + list(self.links)):
                continue
            moved.append(f"{path}: {'appeared' if line.startswith(('??', '!!')) else 'changed'}")
        if self._hash_keep() != self.kept:
            moved.append("(a kept ignored file): changed: " + ", ".join(self.keep))
        return labelled(sorted(moved))

    def remove(self):
        git(self.root, "worktree", "remove", "--force", str(self.path), check=False)
        shutil.rmtree(self.path, ignore_errors=True)


# ---------------------------------------------------------------- one suite

# the suite's own folder ("pb-" and 8 letters) and what Chromium puts in it, after the root
SOCKET_TAIL = len("/pb-XXXXXXXX/org.chromium.Chromium.XXXXXX/SingletonSocket")


ENDING = 3.0        # seconds a program that is ending has, once its suite has ended, before it is one that outlived it


def outlived(pgid, *folders):
    """The processes still alive once a suite has ended: of its own process group, or working in its copy or its TMPDIR
    (a server that left the group still works there) -> [(pid, its command line)].  Linux's /proc; elsewhere []."""
    roots = [str(Path(f)) for f in folders]
    # never this process nor one it runs under (the flock and the shell that started the runner may work in the
    # same folder: they are not the suite's)
    mine_up, pid = set(), os.getpid()
    while pid > 1 and pid not in mine_up:
        mine_up.add(pid)
        try:
            pid = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    left = []
    for d in Path("/proc").glob("[0-9]*"):
        try:
            pid = int(d.name)
            if pid in mine_up:
                continue
            mine = os.getpgid(pid) == pgid
            if not mine:
                cwd = os.readlink(d / "cwd").replace(" (deleted)", "")
                mine = any(cwd == r or cwd.startswith(r + "/") for r in roots)
            if mine:
                args = (d / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace").strip()
                left.append((pid, args[:160]))
        except (OSError, ValueError):
            continue
    return left


def stop_all(procs):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        for pid, _ in procs:
            with contextlib.suppress(OSError):
                os.kill(pid, sig)
        time.sleep(1)


ON_CLOCK = set()                    # --clock test: the suites that carry on the test's clock (tests/smart/carries.txt)


def run_one(copy, name, tier, timeout, out, slot, at, reached=None):
    copy.reset()
    # the suite's TMPDIR is SHORT, in the run's short folder (tests/memfiles.py: in memory when the run's files are) and
    # never under --out: Chromium puts its SingletonSocket there, and a unix socket's path is at most 107 bytes
    # ("Socket path too long", then abort)
    tmp = Path(tempfile.mkdtemp(prefix="pb-", dir=str(at.short)))
    numbers = out / "numbers" / f"{name}.jsonl"
    numbers.parent.mkdir(parents=True, exist_ok=True)
    log = out / "logs" / f"{name}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    before = out / "guard" / f"{name}.before"
    before.parent.mkdir(parents=True, exist_ok=True)
    how = copy.guard_save(before)
    env = dict(os.environ, TMPDIR=str(tmp), NO_COLOR="1", PARSEH_NUMBERS=str(numbers))
    env["PARSEH_TEST_DISK"] = str(at.disk)
    seen = None
    if reached is not None:                 # --reach: what the suite, its server and their programs run and open
        seen = Path(tempfile.mkdtemp(prefix="reach-", dir=str(at.path)))
        env.update(reach.env(seen, copy.path, env))
    t0 = time.time()
    timed_out = False
    with open(log, "w", encoding="utf-8") as lf:
        p = subprocess.Popen(["deno", "run", "--allow-all", *reach.deno(seen),
                              *(["--preload", "tests/smart/under.mjs"] if name in ON_CLOCK else []), f"tests/{name}.mjs"], cwd=copy.path, env=env,
                             stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)
        memfiles.LIVE.add(p.pid)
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
    memfiles.LIVE.discard(p.pid)
    # A SERVER THAT OUTLIVES ITS SUITE is red, and stopped here: an orphan of a run once held the lanes' run lock for
    # an hour (12-26; tests/lib/server.mjs reaps its own on every exit, a suite's own spawn may not)
    # -- one that is ENDING is not one that lives on: a worker told to stop puts a model of 2 GB down after its server is
    # gone, and is let do it for ENDING seconds; the row says how long it took
    seconds = round(time.time() - t0, 1)
    over = time.time()
    stray = first = outlived(p.pid, copy.path, tmp)
    while stray and time.time() - over < ENDING:
        time.sleep(0.02)
        stray = outlived(p.pid, copy.path, tmp)
    # in every row: 0 where nothing was left at the first look
    ending = {"seconds": round(time.time() - over, 2) if first else 0, "programs": [a for _pid, a in first]}
    if stray:
        stop_all(stray)
    text = log.read_text(encoding="utf-8", errors="replace")
    skips = [l[5:].strip() for l in text.splitlines() if l.startswith("SKIP:")]
    skip = skips[0] if skips else ""
    told = None                     # tests/lib/check.mjs's last line: COUNTS {"passed": n, "failed": n, "skipped": n}
    for l in reversed(text.splitlines()):
        if l.startswith("COUNTS "):
            with contextlib.suppress(ValueError):
                told = json.loads(l[7:])
            break
    if timed_out:
        verdict = "timeout"
    elif code == EXIT["skipped"] or (code == 0 and skip):
        verdict = "skipped"
    elif code == 0:
        verdict = "green"
    else:
        verdict = "red"
    checkout = copy.guard_check(how, before)
    if checkout and verdict in ("green", "skipped"):
        verdict = "red"
    if stray and verdict in ("green", "skipped"):
        verdict = "red"
    nums = []
    if numbers.exists():
        nums = [json.loads(l) for l in numbers.read_text().splitlines() if l.strip()]
    if seen:
        reached[f"tests/{name}.mjs"] = reach.fold(seen, copy.path)
        shutil.rmtree(seen, ignore_errors=True)
    left = sum(1 for _ in tmp.rglob("*"))
    shutil.rmtree(tmp, ignore_errors=True)
    status = {"green": "pass", "red": "fail", "skipped": "skip", "timeout": "timeout"}[verdict]
    if status == "skip" and told and told.get("passed"):
        status = "partial"           # skipped in part: checks ran and passed, at least one could not be made here
    if told:
        counts = {"run": told.get("passed", 0) + told.get("failed", 0) + told.get("skipped", 0),
                  "failures": told.get("failed", 0), "errors": 0, "skipped": told.get("skipped", 0)}
    else:                           # a suite not yet migrated: one item
        counts = {"run": 1, "failures": int(status in ("fail", "timeout")), "errors": 0, "skipped": int(status == "skip")}
    return {"name": f"tests/{name}.mjs", "short": name, "tier": tier, "parts": [], "status": status, "exit": code,
            "seconds": seconds, "copy": slot, **({"clock": "test"} if name in ON_CLOCK else {}),
            "counts": counts,
            "skips": ([{"test": None, "reason": r} for r in skips] or [{"test": None, "reason": "exit 77 without a SKIP line"}])
                     if status in ("skip", "partial") else [],
            "left_out": [], "checkout": checkout,
            "outlived": [{"pid": pid, "args": a} for pid, a in stray], "ending": ending,
            "numbers": {n["name"]: {k: n.get(k) for k in ("value", "bound", "unit")} for n in nums},
            "log": str(log), "old_skip": bool(code == 0 and skip), "tmp_left": left}


# ---------------------------------------------------------------- the run

LAID = ("analysis", "stt", "sentmodel", "glossmodel", "corpus", "mt")        # tests/setups.py FULL_FOLDERS


def uncommitted(status):
    """git's list -> the lines that are changes: a laid copy's installed folders, links git does not know, are not."""
    return [l for l in status.splitlines() if l.strip()
            and not (l.startswith("?? ") and l[3:].strip().strip('"').rstrip("/") in LAID)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--tier", choices=TIERS, required=True)
    ap.add_argument("--slots", type=int, default=int(os.environ.get("PARSEH_SUITE_SLOTS", 4)))
    ap.add_argument("--only", default="")
    ap.add_argument("--list", action="store_true", help="say what would run, run nothing")
    ap.add_argument("--timeout", type=int, default=900, help="seconds a suite may take (tiers.json 'slow' multiplies it)")
    ap.add_argument("--out", default="")
    ap.add_argument("--root", default=str(HERE.parent))
    ap.add_argument("--setup", choices=["bare", "full"], default=None,
                    help="the set-up of the copy the run is started in: refused where the copy does not match")
    ap.add_argument("--parts", default="", help="the full set-up: kind:what,... copied into each copy from "
                                                 "PARSEH_TEST_PARTS (tests/parts.py); the bare set-up has none")
    ap.add_argument("--reach", action="store_true",
                    help="write down what each suite's server runs and opens, for the map of tests/reach.py (--keep)")
    ap.add_argument("--clock", choices=("own", "test"), default="own",
                    help="test: the suites of tests/smart/carries.txt run on the test's clock (tests/smart/under.mjs), the others as ever")
    ap.add_argument("--against", default="",
                    help="an earlier run's record-browser.json, or `release` (tests/baseline/): say which reds are new and which are as before")
    ap.add_argument("--files", choices=("auto", "memory", "disk"), default="auto",
                    help="where the copies and the suites' files are (tests/memfiles.py): in memory where the computer has it")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    if a.clock == "test":
        if a.reach:
            ap.error("--reach gives the suites a browser library of its own: not with --clock test")
        lines = [l.split("#")[0].split() for l in (root / "tests" / "smart" / "carries.txt").read_text().splitlines()]
        ON_CLOCK.update(w[0] for w in lines if len(w) == 1)           # (a line that needs more is tests/smart/riding.py's)
    tag = f"[{a.setup}] " if a.setup else ""

    if a.tier == "lint":
        lint = load_lint(root)
        found = lint.lint_files(sorted((root / "tests").glob("*.mjs")), root)
        for f in found:
            print(f)
        print(f"\nlint: {len(found)} findings")
        return EXIT["red"] if found else EXIT["green"]

    suites, left = choose(root, a.tier, [s for s in a.only.split(",") if s])
    tiers = json.loads((root / "tests" / "lib" / "tiers.json").read_text(encoding="utf-8"))
    kinds = load_setups(root).probe_checkout(root)["kinds"] if a.setup else {}
    suites, not_here, setup_red = sort_by_setup(root, suites, a.setup, kinds)
    left += not_here
    if a.list:
        print(f"{a.tier}: {len(suites)} suites\n  " + "\n  ".join(suites))
        if setup_red:
            print(f"red of the set-up: {len(setup_red)}\n  " + "\n  ".join(f"{n}: {w}" for n, w in sorted(setup_red.items())))
        print(f"left out: {len(left)}\n  " + "\n  ".join(left))
        return 0

    alone = a.tier == "timing"
    slots = 1 if alone else max(1, a.slots)
    files = memfiles.asked(a.files, a.tier)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = Path(a.out) if a.out else Path(os.environ.get("TMPDIR") or "/tmp") / f"parseh-browser-run-{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    commit = git(root, "rev-parse", "HEAD").strip()
    dirty = uncommitted(git(root, "status", "--porcelain"))
    keepfile = root / "tests" / "lib" / "copy-ignored.txt"
    keep = [l.strip() for l in keepfile.read_text().splitlines() if l.strip() and not l.startswith("#")] if keepfile.exists() else []
    # A COPY LAID WRONG IS REFUSED HERE, before the first suite: the slots copy these files from it, and without
    # lib/langs.css a whole tier was once red for that alone (2026-12-28, an hour and a half)
    missing = laysetup.ignored_missing(root)
    if missing:
        for line in laysetup.refusal(root, missing):
            print(f"{tag}{line}", flush=True)
        return 2
    parts, part_names = {}, [n for n in a.parts.split(",") if n]
    links, probed = {}, None
    if a.setup:
        if part_names:
            print(f"{tag}--parts beside --setup: the set-up is the copy's own installs; lay the copy, then run in it")
            return 2
        setups = load_setups(root)
        probed = setups.probe_checkout(root)              # the copy's own installs, never a parts folder
        wrong = setups.problems(a.setup, probed)
        print(f"{tag}setup {a.setup}: {setups.say(probed)}", flush=True)
        if wrong:
            for line in wrong:
                print(f"{tag}NOT {a.setup.upper()}: {line}", flush=True)
            return 2
        for p in sorted((root / "dict").glob("*.db")):
            links[p.relative_to(root).as_posix()] = os.path.realpath(p)
        for d in setups.INSTALLED:
            if setups._full(root / d):
                links[d] = os.path.realpath(root / d)
    if part_names:
        folder = Path(os.environ.get("PARSEH_TEST_PARTS") or "")
        man = folder / "parts.json"
        have = json.loads(man.read_text(encoding="utf-8"))["parts"] if os.environ.get("PARSEH_TEST_PARTS") and man.is_file() else {}
        missing = [n for n in part_names if n not in have or not all((folder / r).exists() for r in have[n]["files"])]
        if missing:
            print(f"--parts: not filled in PARSEH_TEST_PARTS ({folder or 'not set'}): {', '.join(missing)} "
                  "(python3 tests/parts.py fill ... --from <a Parseh tree>)")
            return EXIT["red"]
        for n in part_names:
            for rel in have[n]["files"]:
                parts[rel] = folder
    earlier = None
    if a.against:
        earlier, whynot = testrecord.read_base(a.against, "browser", a.setup)
        if whynot:
            print(f"{tag}NOT STARTED: --against: {whynot}", flush=True)
            return 2
    at_once = min(slots, max(1, len(suites)))
    need = at_once * (NEED_EACH + sum(memfiles.size_of(base / rel) if (base / rel).is_dir() else (base / rel).stat().st_size
                                      for rel, base in parts.items()))       # --parts copies them into every slot
    try:
        base_, mem_, _ = memfiles.choose(need, files)
        memfiles.short_base(base_, mem_, SOCKET_TAIL, need, files)
    except memfiles.Refused as e:
        print(f"{tag}NOT STARTED: {e}", flush=True)
        return 2
    py = subprocess.run([os.environ.get("PARSEH_PYTHON", sys.executable), "--version"], capture_output=True, text=True).stdout
    deno = subprocess.run(["deno", "--version"], capture_output=True, text=True).stdout.split("\n")[0].split(" ")[1:2]
    try:
        load = round(os.getloadavg()[0], 2)
    except OSError:
        load = None
    t0 = time.monotonic()

    def left_entry(text):
        name, why = text.split(": ", 1)
        return {"name": f"tests/{name}.mjs", "tier": why.split(" ")[0] if why.endswith(" tier") else a.tier, "why": why}

    rec = {"schema": "parseh-test-record/1", "side": "browser", "tier": a.tier, "commit": commit, "dirty": bool(dirty),
           "python": (py.split() or ["", ""])[-1], "deno": deno[0] if deno else None,
           "host": {"cpus": os.cpu_count(), "load": load, "system": platform.system()},
           "started": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "seconds": None,
           "checkout": None, "left_out": [left_entry(t) for t in left], "items": [],
           "alone": alone, "slots": slots}
    if part_names:                  # tests-py's schema: {part: {"from", "at", "sha256"}}, the copies the suites ran on
        rec["parts"] = {n: {k: str(have[n].get(k) or "") for k in ("from", "at", "sha256")} for n in part_names}
    if a.setup:                     # tests-py's schema: a "setup" is a declared one, with its name and probe
        rec["setup"] = {"name": a.setup, "probe": probed}
    # the checkout the run was started from, compared whole: the suites run in copies, so it must not change at all
    guard = Copy.__new__(Copy)
    guard.path, guard.keep, guard.kept = root, [], None
    run_before = out / "guard" / "run.before"
    run_before.parent.mkdir(parents=True, exist_ok=True)
    rec["guard"] = (root / "tests" / "checkoutguard.py").exists() and "checkoutguard.py" or "git-status"
    if rec["guard"] == "checkoutguard.py":
        guard.guard_save(run_before)
    else:
        run_status = git(root, "status", "--porcelain=v1", "--ignored=matching", "-uall")
    record_file = out / "record-browser.json"

    def write_record():
        doc = {k: v for k, v in rec.items()}
        doc["items"] = [{k: v for k, v in i.items() if k != "short"} for i in rec["items"]]
        part = record_file.with_name(record_file.name + ".part")
        part.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(part, record_file)

    if dirty:
        print(f"note: the checkout has {len(dirty)} uncommitted change(s); the copies are of {commit[:10]} without them")

    todo = queue.Queue()
    for s in suites:
        todo.put(s)
    rows, lock, lists = [], threading.Lock(), {}
    for name, why in sorted(setup_red.items()):
        row = {"name": f"tests/{name}.mjs", "short": name, "tier": a.tier, "parts": [], "status": "fail", "exit": 1,
               "seconds": 0.0, "copy": 0, "counts": {"run": 1, "failures": 1, "errors": 0, "skipped": 0},
               "skips": [], "left_out": [], "checkout": None, "numbers": {}, "log": "", "old_skip": False,
               "tmp_left": 0, "why": why}
        rows.append(row)
        rec["items"].append(row)
        print(f"{tag}fail        0.0s  {name}  ({why})", flush=True)
    copies = []
    at = None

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
                        copy = Copy(root, at.path / f"copy{n}", commit, keep, parts, links)
                        with lock:
                            copies.append(copy)
                    t = a.timeout * float(tiers.get("slow", {}).get(name, 1))
                    row = run_one(copy, name, a.tier, t, out, n, at, lists if a.reach else None)
                    row["parts"] = list(part_names)
                    need = needs_of(root / "tests" / f"{name}.mjs")
                    if need and row["status"] in ("skip", "partial"):
                        # it says what it needs and the set-up holds it: a part it still found missing is a red
                        row["why"] = (f"it needs {', '.join(need)}, which this set-up holds, and still skipped: "
                                      + "; ".join(k["reason"] for k in row["skips"]))
                        row["status"] = "fail"
                        row["counts"]["failures"] += 1
                with lock:
                    rows.append(row)
                    rec["items"].append(row)
                    print(f"{tag}{row['status']:8} {row['seconds']:7.1f}s  {name}" +
                          (f"  ({row['skips'][0]['reason']})" if row["skips"] else "") +
                          (f"  checkout: {'; '.join(row['checkout'])}" if row["checkout"] else "") +
                          (f"  OUTLIVED its suite, stopped: {'; '.join(f'{o['pid']} {o['args']}' for o in row['outlived'])}"
                           if row.get("outlived") else f"  (its programs took {row['ending']['seconds']} s to end)" if row["ending"]["seconds"] else ""),
                          flush=True)
        finally:
            pass

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(1, min(slots, max(1, len(suites))) + 1)]
    with memfiles.place(need, files, tail=SOCKET_TAIL) as at:
        at.at_end.append(lambda: [c.remove() for c in copies])
        print(f"{tag}{at.said}", flush=True)
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    rec["memory"] = at.record()
    print(f"{tag}{at.peak_line()}", flush=True)
    if rec["guard"] == "checkoutguard.py":
        changed = guard.guard_check("checkoutguard.py", run_before)
        digest = lambda: subprocess.run([sys.executable, str(root / "tests" / "checkoutguard.py"), "check", str(run_before),
                                         "--root", str(root), "--json"], capture_output=True, text=True).stdout
        try:
            d = json.loads(digest())
            before_d, after_d = d.get("before", ""), d.get("after", "")
        except ValueError:
            before_d = after_d = ""
    else:
        after_status = git(root, "status", "--porcelain=v1", "--ignored=matching", "-uall")
        was, now = set(run_status.splitlines()), set(after_status.splitlines())
        changed = labelled(sorted(f"{l[3:]}: changed" for l in (was ^ now) if "__pycache__" not in l and not l.endswith(".pyc")))
        h = lambda t: hashlib.sha256(t.encode()).hexdigest()[:16]
        before_d, after_d = h(run_status), h(after_status)
    parts_unrun = testrecord.parts_left("browser", [r["name"] for r in rows])
    rec["left_out"] += parts_unrun
    rec["seconds"] = round(time.monotonic() - t0, 3)
    rec["checkout"] = {"before": before_d, "after": after_d, "changed": changed}
    if earlier:
        rec["against"] = testrecord.against(rec, earlier, a.against)
    write_record()
    if a.reach:
        print(f"{tag}what each reached: {reach.write_lists(out / 'record-browser-reach.json.gz', rec, lists)}", flush=True)
    invalid = []
    validator = root / "tests" / "testrecord.py"
    if validator.exists():
        v = subprocess.run([sys.executable, "-I", str(validator), "validate", str(record_file)], capture_output=True, text=True)
        if v.returncode:
            invalid = [l for l in v.stdout.splitlines() if l.strip()]

    count = lambda *v: sum(1 for r in rows if r["status"] in v)
    names = lambda *v: ", ".join(sorted(r["short"] for r in rows if r["status"] in v))
    four = lambda label, n, *v: f"{label}: {n}" + (f"  {names(*v)}" if n else "")
    why = [f"  {r['short']}: " + (r["why"] if r.get("why") else "; ".join(k["reason"] for k in r["skips"]) if r["skips"] else r["status"]) +
           (" -- skipped the old way (SKIP, then exit 0)" if r["old_skip"] else "") +
           (f" -- checkout: {'; '.join(r['checkout'])}" if r["checkout"] else "") +
           (f" -- {len(r['outlived'])} process(es) outlived the suite and were stopped: {r['outlived'][0]['args'][:80]}"
            if r.get("outlived") else "")
           for r in sorted(rows, key=lambda r: r["short"]) if r["status"] != "pass"]
    lines = [f"{a.tier}: {len(rows)} suites, {sum(r['seconds'] for r in rows):.0f} s of suites; record {record_file}",
             f"green: {count('pass')} (everything ran)",
             four("skipped in part", count("partial"), "partial"),
             four("skipped whole", count("skip"), "skip"),
             four("red", count("fail", "error", "timeout"), "fail", "error", "timeout"),
             *(["why:"] + why if why else []),
             *([f"parts no run makes here (tests/notrun.json): {len(parts_unrun)}"]
               + [f"  {p['name'][6:-4]}: {p['part']}" for p in parts_unrun] if parts_unrun else [])]
    if changed:
        lines.append("THE CHECKOUT THE RUN STARTED FROM CHANGED: " + "; ".join(changed))
    if invalid:
        lines.append("THE RECORD IS NOT VALID (tests/testrecord.py): " + "; ".join(invalid))
    if earlier:
        lines += testrecord.against_lines(rec, rec["against"])
    lines = [tag + l for l in lines]                  # the set-up named on every line, as tests/run.py does
    (out / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    if count("fail", "error", "timeout") or changed or invalid:
        return EXIT["red"]
    # any skip, in part or whole, is never green (the owner); 0 only when every suite ran all its checks
    return EXIT["skipped"] if count("partial", "skip") or not rows else EXIT["green"]

if __name__ == "__main__":
    sys.exit(main())
