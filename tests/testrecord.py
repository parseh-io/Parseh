# SPDX-License-Identifier: GPL-3.0-or-later
"""THE RECORD OF A RUN (a0.8.7, the tests reworked, section 4: one shape for the Python runner and the browser
suites' launcher).

    python3 tests/testrecord.py validate FILE        exit 0 valid, 1 not (each problem on a line)

A run writes ONE JSON file:

    {"schema": "parseh-test-record/1", "side": "py" | "browser", "tier": "gate" | ... | "release",
     "commit": "<sha>", "dirty": bool, "python": "3.12.13", "deno": "2.x" | null,
     "host": {"cpus": 24, "load": 1.5}, "started": "<ISO time>", "seconds": 61.2,
     "checkout": {"before": "<digest>", "after": "<digest>", "changed": ["books/x: appeared", ...]},
     "left_out": [{"name": "test_x.py", "tier": "timing"}, ...],
     "items": [{"name": "tests/test_x.py", "tier": "gate", "parts": [], "status": "pass", "exit": 0,
                "seconds": 1.2, "copy": 0,
                "counts": {"run": 3, "failures": 0, "errors": 0, "skipped": 1},
                "skips": [{"test": "Class.method" | null, "reason": "..."}],
                "left_out": ["Class.method", ...], "checkout": [...] | null,
                "numbers": {"<name>": {"value": 0.4, "bound": 1.0, "unit": "s"}}, "log": "<path>"}]}

`status`: pass (everything ran and passed: exit 0, no skip), partial (some passed, at least one skipped, none red:
exit 77), skip (nothing passed, skipped whole: exit 77), fail (a check said no), error (it could not run, or
crashed), timeout (killed, with every process it started).  A skip is never green and always has its reason.
Optional, checked when present (the browser runner's, agreed 2026-12-23): top level "alone" (bool), "slots" (int),
"guard" ("checkoutguard.py" | "git-status"); per item "old_skip" (bool: exit 0 with a SKIP line, counted as skip),
"tmp_left" (count of entries left in its TMPDIR); per left_out entry "why" (str); top level "parts"
({part: {"from", "at", "sha256"}}: the copies the installed tests ran on); top level "memory" ({"files": "memory" |
"disk", "folder", "peak"}: where the run's files were and the most they took, in bytes).  A number's bound may be null.
Top level "against" ({"record", "commit", "new", "before", "mended", "less"}: `--against`, below).
An item's `checkout` is the guard's lines for that item alone, when items ran one at a time (else null).
The run's exit code is `exit_code(record)`: 1 when anything is red or the checkout moved, 77 when any check was
skipped, else 0; `summary(record)` is its four lines (green, skipped in part, skipped whole, red).

AGAINST AN EARLIER RUN (a0.8.8, both runners' `--against <record.json>`): `read_base(path)` reads the earlier record,
`against(rec, base)` puts beside the reds which are NEW (not red there, or not in it) and which are AS BEFORE; besides,
what was red there and is not here, and what ran whole there and was skipped here.  A red is still red: the run's exit
code does not change.  Standard library only.
"""
import datetime
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

SCHEMA = "parseh-test-record/1"
TIERS = ("lint", "gate", "full", "installed", "timing")
RUN_TIERS = TIERS + ("release",)
STATUSES = ("fail", "error", "timeout", "pass", "partial", "skip")
SKIPPED = ("partial", "skip")
RED = ("fail", "error", "timeout")
GUARDS = ("checkoutguard.py", "git-status")
ROOT = Path(__file__).resolve().parents[1]


def _commit(root):
    try:
        sha = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True,
                             timeout=60).stdout.strip()
        dirty = bool(subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
                                    capture_output=True, text=True, timeout=120).stdout.strip())
        return sha, dirty
    except (OSError, subprocess.SubprocessError):
        return "", False


def new(side, tier, commit=None, dirty=None, root=ROOT, deno=None):
    if commit is None:
        commit, dirty = _commit(root)
    try:
        load = round(os.getloadavg()[0], 2)
    except OSError:
        load = None
    return {"schema": SCHEMA, "side": side, "tier": tier, "commit": commit, "dirty": bool(dirty),
            "python": "%d.%d.%d" % sys.version_info[:3], "deno": deno,
            "host": {"cpus": os.cpu_count(), "load": load, "system": platform.system()},
            "started": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "_t0": time.monotonic(), "seconds": None, "checkout": None, "left_out": [], "items": []}


def add(rec, name, tier, status, exit, seconds, counts=None, skips=(), parts=(), copy=0, log="", left_out=(),
        checkout=None, numbers=None):
    item = {"name": name, "tier": tier, "parts": list(parts), "status": status, "exit": exit,
            "seconds": round(float(seconds), 3), "copy": copy,
            "counts": dict(counts or {"run": 0, "failures": 0, "errors": 0, "skipped": 0}),
            "skips": [dict(s) for s in skips], "left_out": list(left_out), "checkout": checkout,
            "numbers": dict(numbers or {}), "log": str(log)}
    rec["items"].append(item)
    return item


def finish(rec, checkout):
    t0 = rec.pop("_t0", None)
    rec["seconds"] = round(time.monotonic() - t0, 3) if t0 is not None else float(rec.get("seconds") or 0.0)
    rec["checkout"] = checkout
    return rec


def _need(said, where, doc, key, kind=None, choices=None):
    if not isinstance(doc, dict) or key not in doc:
        said.append("%s%s: missing" % (where, key))
        return None
    v = doc[key]
    if kind is not None and not isinstance(v, kind):
        said.append("%s%s: %r is not %s" % (where, key, v, getattr(kind, "__name__", kind)))
    if choices is not None and v not in choices:
        said.append("%s%s: %r is not one of %s" % (where, key, v, ", ".join(choices)))
    return v


def problems(rec):
    """What is wrong with a record -> [] when it is valid."""
    said = []
    if _need(said, "", rec, "schema") not in (SCHEMA, None):
        said.append("schema: %r is not %s" % (rec["schema"], SCHEMA))
    _need(said, "", rec, "side", choices=("py", "browser", "android"))
    _need(said, "", rec, "tier", choices=RUN_TIERS)
    _need(said, "", rec, "commit", str)
    _need(said, "", rec, "dirty", bool)
    _need(said, "", rec, "python", str)
    _need(said, "", rec, "started", str)
    _need(said, "", rec, "seconds", (int, float))
    host = _need(said, "", rec, "host", dict)
    if isinstance(host, dict):
        _need(said, "host.", host, "cpus")
    if "setup" in rec:          # a run that declared its set-up (tests/setups.py, run.py --setup)
        st = _need(said, "", rec, "setup", dict)
        if isinstance(st, dict):
            _need(said, "setup.", st, "name", choices=("bare", "full"))
            _need(said, "setup.", st, "probe", dict)
    ck = _need(said, "", rec, "checkout", dict)
    if isinstance(ck, dict):
        _need(said, "checkout.", ck, "before", str)
        _need(said, "checkout.", ck, "after", str)
        _need(said, "checkout.", ck, "changed", list)
    for key, kind, choices in (("alone", bool, None), ("slots", int, None), ("guard", None, GUARDS)):
        if key in rec:
            _need(said, "", rec, key, kind, choices)
    if "memory" in rec:         # where the run's files were (tests/memfiles.py)
        mem = _need(said, "", rec, "memory", dict)
        if isinstance(mem, dict):
            _need(said, "memory.", mem, "files", choices=("memory", "disk"))
            _need(said, "memory.", mem, "folder", str)
            _need(said, "memory.", mem, "peak", int)
    if "against" in rec:        # the run read beside an earlier one's record
        ag = _need(said, "", rec, "against", dict)
        if isinstance(ag, dict):
            _need(said, "against.", ag, "commit", str)
            for k in ("new", "before", "mended", "less"):
                _need(said, "against.", ag, k, list)
    if "parts" in rec:
        for name, p in (_need(said, "", rec, "parts", dict) or {}).items():
            for k in ("from", "at", "sha256"):
                _need(said, "parts.%s." % name, p, k, str)
    for i, left in enumerate(rec.get("left_out") or []):
        if isinstance(left, dict) and "why" in left:
            _need(said, "left_out[%d]." % i, left, "why", str)
        _need(said, "left_out[%d]." % i, left, "name", str)
        _need(said, "left_out[%d]." % i, left, "tier", choices=TIERS)
    items = _need(said, "", rec, "items", list)
    for n, it in enumerate(items or []):
        w = "items[%d]." % n
        _need(said, w, it, "name", str)
        _need(said, w, it, "tier", choices=TIERS)
        st = _need(said, w, it, "status", choices=STATUSES)
        _need(said, w, it, "exit", int)
        _need(said, w, it, "seconds", (int, float))
        if "old_skip" in it:
            _need(said, w, it, "old_skip", bool)
        if "tmp_left" in it and not (isinstance(it["tmp_left"], int) and it["tmp_left"] >= 0):
            said.append("%stmp_left: %r is not a count" % (w, it["tmp_left"]))
        counts = _need(said, w, it, "counts", dict)
        if isinstance(counts, dict):
            for k in ("run", "failures", "errors", "skipped"):
                _need(said, w + "counts.", counts, k, int)
        skips = _need(said, w, it, "skips", list)
        for k, s in enumerate(skips or []):
            if isinstance(s, dict) and not str(s.get("reason") or "").strip():
                said.append("%sskips[%d].reason: empty" % (w, k))
            elif not isinstance(s, dict):
                said.append("%sskips[%d]: not an object" % (w, k))
        if st in SKIPPED and not skips:
            said.append("%sskips: a skipped item says why" % w)
        if st == "pass" and skips:
            said.append("%sskips: a pass ran everything, so it has no skip" % w)
        for name, num in (it.get("numbers") or {}).items():
            for k in ("value", "bound"):
                _need(said, "%snumbers.%s." % (w, name), num, k)
    return said


def exit_code(rec):
    """1 when anything is red or the checkout moved; 77 when any check was skipped (in part or whole); else 0.
    The owner: a skip is never reported as green."""
    items = rec.get("items") or []
    if any(i["status"] in RED for i in items) or (rec.get("checkout") or {}).get("changed"):
        return 1
    if not items or any(i["status"] in SKIPPED for i in items):
        return 77
    return 0


def summary(rec):
    """The run's four lines: green, skipped in part, skipped whole, red; a count each and, but for green, the
    names."""
    items = rec.get("items") or []

    def names(sts):
        got = [i["name"] for i in items if i["status"] in sts]
        return "%d%s" % (len(got), ("  " + " ".join(got)) if got else "")
    return ["green: %d (everything ran)" % sum(1 for i in items if i["status"] == "pass"),
            "skipped in part: " + names(("partial",)),
            "skipped whole: " + names(("skip",)),
            "red: " + names(RED)]


# THE RELEASE'S OWN RECORDS, kept in the repository, so that every lane's worktree has what `--against release` reads:
# one of the full tier for each side and set-up, made by `keep` below (docs/releasing.md, step 1)
KEPT = Path(__file__).resolve().parent / "baseline"


def kept_path(side, setup, folder=None):
    return Path(folder or KEPT) / ("%s-%s.json" % (side, setup or "bare"))


def slim(rec):
    """A record as it is kept: what a comparison reads and how long each took; no log, no path of this computer."""
    home = str(Path.home())

    def clean(x):
        if isinstance(x, str):
            return x.replace(home, "~")
        if isinstance(x, dict):
            return {k: clean(v) for k, v in x.items()}
        return [clean(v) for v in x] if isinstance(x, list) else x
    out = clean({k: v for k, v in rec.items() if k not in ("against", "host", "parts") and not k.startswith("_")})
    out["host"] = {k: v for k, v in (rec.get("host") or {}).items() if k in ("cpus", "load", "system")}
    if out.get("setup"):
        out["setup"] = {"name": out["setup"]["name"], "probe": {}}
    if out.get("checkout"):
        out["checkout"]["changed"] = out["checkout"].get("changed") or []
    for i in out["items"]:
        i["log"] = ""
        for k in ("numbers", "outlived", "ending", "tmp_left", "old_skip"):
            i.pop(k, None)
    return out


def keep(paths, folder=None):
    """The full-tier records of a release into tests/baseline/ -> [lines to print], refusing what is no whole run."""
    said = []
    for p in paths:
        rec = json.loads(Path(p).read_text(encoding="utf-8"))
        wrong = problems(rec)
        if wrong or rec["tier"] != "full" or not rec.get("setup"):
            raise ValueError("%s: %s" % (p, wrong[0] if wrong else "not a full-tier run in a declared set-up"))
        to = kept_path(rec["side"], rec["setup"]["name"], folder)
        write(slim(rec), to)
        red = sum(1 for i in rec["items"] if i["status"] in RED)
        said.append("%s: %d items, %d red, commit %s" % (to.name, len(rec["items"]), red, rec["commit"][:10]))
    return said


def read_base(path, side, setup=None):
    """The earlier record of `--against` -> (record, None), or (None, why it cannot be one).  `release` is the last
    release's own, kept in tests/baseline/."""
    if str(path) == "release":
        path = kept_path(side, setup)
    try:
        base = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return None, "%s cannot be read: %s" % (path, e)
    wrong = problems(base)
    if wrong:
        return None, "%s is no record of a run: %s" % (path, wrong[0])
    if base["side"] != side:
        return None, "%s is a record of the %s side, this run is the %s side" % (path, base["side"], side)
    return base, None


def _by_name(rec):
    """{name: (its worst status among its copies, its failed checks)}."""
    out = {}
    for i in rec.get("items") or []:
        c = i["counts"]
        got = (i["status"], c["failures"] + c["errors"])
        old = out.get(i["name"])
        if old is None or STATUSES.index(got[0]) < STATUSES.index(old[0]):
            out[i["name"]] = got
    return out


def against(rec, base, path=""):
    """This run's reds beside an earlier run's -> the `against` of its record: {"record", "commit", "setup",
    "new": [names], "before": [names], "mended": [red there, not here], "less": [ran whole there, skipped here],
    "unknown": [red here, not run there: a part of `new`], "worse": [red in both, more failed checks here]}."""
    here, there = _by_name(rec), _by_name(base)
    red = sorted(n for n, (s, _f) in here.items() if s in RED)
    return {"record": str(path), "commit": base["commit"], "setup": (base.get("setup") or {}).get("name"),
            "new": [n for n in red if n not in there or there[n][0] not in RED],
            "before": [n for n in red if n in there and there[n][0] in RED],
            "unknown": [n for n in red if n not in there],
            "worse": [n for n in red if n in there and there[n][0] in RED and here[n][1] > there[n][1]],
            "mended": sorted(n for n, (s, _f) in here.items() if s not in RED and n in there and there[n][0] in RED),
            "less": sorted(n for n, (s, _f) in here.items() if s in SKIPPED and n in there and there[n][0] == "pass")}


def against_lines(rec, got):
    """What `--against` prints, after the run's own lines."""
    def line(label, names):
        return "%s: %d%s" % (label, len(names), ("  " + " ".join(names)) if names else "")
    mine = (rec.get("setup") or {}).get("name")
    out = ["against %s (commit %s%s)" % (got["record"], got["commit"][:10],
                                          ", set-up " + got["setup"] if got["setup"] else "")]
    if mine != got["setup"]:
        out.append("  NOT THE SAME SET-UP: this run's is %s; a red may be the set-up's" % (mine or "none declared"))
    out += [line("  red, NEW", got["new"]), line("  red, as before", got["before"])]
    if got["unknown"]:
        out.append(line("  of the new, not in that record at all", got["unknown"]))
    if got["worse"]:
        out.append(line("  red as before, but with more failed checks than there", got["worse"]))
    if got["mended"]:
        out.append(line("  red there, not red here", got["mended"]))
    if got["less"]:
        out.append(line("  ran whole there, skipped here", got["less"]))
    return out


def write(rec, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {k: v for k, v in rec.items() if not k.startswith("_")}
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def main(argv):
    if len(argv) > 1 and argv[0] == "keep":
        try:
            print("\n".join(keep(argv[1:])))
        except (OSError, ValueError) as e:
            print("not kept: %s" % e)
            return 1
        return 0
    if len(argv) != 2 or argv[0] != "validate":
        print("usage: python3 tests/testrecord.py validate FILE | keep FILE...   (the release's records, tests/baseline/)")
        return 2
    try:
        rec = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print("cannot read %s: %s" % (argv[1], e))
        return 1
    said = problems(rec)
    for line in said:
        print(line)
    if not said:
        print("%s: a valid record, %d items" % (argv[1], len(rec.get("items") or [])))
    return 1 if said else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
