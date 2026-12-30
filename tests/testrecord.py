# SPDX-License-Identifier: GPL-3.0-or-later
"""THE RECORD OF A RUN (a0.8.7, the tests reworked, section 4: one shape for the Python runner and the browser
suites' launcher).

    python3 tests/testrecord.py validate FILE        exit 0 valid, 1 not (each problem on a line)
    python3 tests/testrecord.py release FILE...      may this commit be released?  exit 0 yes, 1 no (each reason on a line)
    python3 tests/testrecord.py keep FILE...         the release's four full-tier records into tests/baseline/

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
"disk", "folder", "peak"[, "short"]}: where the run's files were, "memory" when all of them, the most they took, in
bytes, and where the suites' own were when that is another folder).  A number's bound may be null.
Top level "against" ({"record", "commit", "new", "before", "mended", "less"}: `--against`, below).
An item's `checkout` is the guard's lines for that item alone, when items ran one at a time (else null).
The run's exit code is `exit_code(record)`: 1 when anything is red or the checkout moved, 77 when any check was
skipped, else 0; `summary(record)` is its four lines (green, skipped in part, skipped whole, red).

AGAINST AN EARLIER RUN (a0.8.8, both runners' `--against <record.json>`): `read_base(path)` reads the earlier record,
`against(rec, base)` puts beside the reds which are NEW (not red there, or not in it) and which are AS BEFORE; besides,
what was red there and is not here, and what ran whole there and was skipped here.  A red is still red: the run's exit
code does not change.

THE RELEASE'S VERDICT (a0.8.8; the owner, 2026-12-29: "If this passes, it means it passes"): `release` reads every
record of the whole check together -- both sides in both set-ups of the full tier, and the installed and timing tiers
of both sides -- and says yes only when all are of one clean commit, nothing is red, and NOTHING WAS LEFT UNRUN
WITHOUT A WORD: each skipped check ran in another of these records, or is in tests/notrun.json, the short list of what
this computer cannot run, which the records name.  An entry of the list that did run is refused too, so that the
list does not outlive its reason.  Standard library only.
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
            if "short" in mem:      # the suites' own folder, where it is another
                _need(said, "memory.", mem, "short", str)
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
        if isinstance(left, dict) and "part" in left:
            _need(said, "left_out[%d]." % i, left, "part", str)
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
        red = [i["name"] for i in rec["items"] if i["status"] in RED]
        if red:
            raise ValueError("%s: a release's record has no red, this has %d: %s" % (p, len(red), ", ".join(red)))
        to = kept_path(rec["side"], rec["setup"]["name"], folder)
        write(slim(rec), to)
        said.append("%s: %d items, commit %s" % (to.name, len(rec["items"]), rec["commit"][:10]))
    return said


# WHAT NO RUN ON THIS COMPUTER MAKES, each with why: {"skips": checks that say so themselves, "parts": parts of a suite
# that need a switch no run gives, which the runner says for it}.  tests/test_testrecord.py holds the file to the suites
NOTRUN = Path(__file__).resolve().parent / "notrun.json"
NOT_TESTS = ("Not a suite", "(tests/lib/tiers.json tools)")      # why a file of tests/ is no test: nothing was left unrun


def not_run(path=None):
    return json.loads(Path(path or NOTRUN).read_text(encoding="utf-8"))


def parts_left(side, names, listed=None):
    """The listed parts of the modules or suites `names` -> entries for a record's `left_out`."""
    names = set(names)
    return [{"name": p["name"], "tier": p.get("tier", "full"), "part": p["part"], "why": p["why"]}
            for p in (listed or not_run())["parts"] if p["side"] == side and p["name"] in names]


def _is(entry, side, setup, name, skip):
    return (entry["side"] == side and entry["name"] == name and (entry.get("test") or None) == (skip.get("test") or None)
            and entry.get("reason", "") in skip["reason"] and setup in entry.get("setups", ("bare", "full")))


def verdict(recs, listed=None):
    """The records of a release's whole check -> [why it may not be released]; empty when it may."""
    listed, no = listed or not_run(), []
    for rec in recs:
        wrong = problems(rec)
        if wrong:
            return ["a record is not valid: %s" % wrong[0]]

    def setup_of(rec):
        return (rec.get("setup") or {}).get("name")

    def called(rec):
        return "%s %s%s" % (rec["side"], (setup_of(rec) + " ") if rec["tier"] == "full" and setup_of(rec) else "", rec["tier"])
    have = [called(r) for r in recs]
    for want in [s + t for s in ("py ", "browser ") for t in ("bare full", "full full", "installed", "timing")]:
        if have.count(want) != 1:
            no.append("%s of %s" % ("no record" if want not in have else "%d records" % have.count(want), want))
    commits = sorted({r["commit"] for r in recs})
    if len(commits) != 1:
        no.append("the records are of %d commits: %s" % (len(commits), ", ".join(c[:10] for c in commits)))
    used = set()
    for rec in recs:
        side, others = rec["side"], [r for r in recs if r is not rec and r["side"] == rec["side"]]
        if rec["dirty"]:
            no.append("%s: run with changes that were not committed" % called(rec))
        if (rec.get("checkout") or {}).get("changed"):
            no.append("%s: the checkout changed" % called(rec))

        def ran(name, test, reason=None):
            """Another of the records ran that module, and this check is not among what was skipped or left out there."""
            for i in (i for r in others for i in r["items"] if i["name"] == name and i["status"] in ("pass", "partial")):
                if test in i["left_out"]:
                    continue
                if not any(s.get("test") == test if test else s["reason"] == reason for s in i["skips"]):
                    return True
            return False
        for i in rec["items"]:
            if i["status"] in RED:
                no.append("%s: %s is red (%s)" % (called(rec), i["name"], i["status"]))
            for s in i["skips"]:
                hit = [n for n, e in enumerate(listed["skips"]) if _is(e, side, setup_of(rec) or "full", i["name"], s)]
                used.update(hit)
                if not hit and not ran(i["name"], s.get("test"), s["reason"]):
                    no.append("%s: %s%s ran in no record, and tests/notrun.json does not have it: %s"
                              % (called(rec), i["name"], " " + s["test"] if s.get("test") else "", s["reason"]))
            no += ["%s: %s %s is of another tier, and no record ran it" % (called(rec), i["name"], t)
                   for t in i["left_out"] if not ran(i["name"], t)]
        for left in rec["left_out"]:
            if "part" in left or left.get("why", "").endswith(NOT_TESTS):
                continue
            if not any(i["name"] in (left["name"], "tests/" + left["name"]) for r in others for i in r["items"]):
                no.append("%s: %s was left out (%s), and no record ran it" % (called(rec), left["name"], left["tier"]))
    if not no:
        no = ["tests/notrun.json has %s%s, and it ran: take it off the list" % (e["name"], " " + e["test"] if e.get("test") else "")
              for n, e in enumerate(listed["skips"]) if n not in used]
    return no


# what may still change between the whole check and the tag: the release's own words, the guide, what the check itself
# leaves in the repository.  Anything else, and the check is made again (the tag a0.8.7 held a smoke.py that crashed:
# two fixtures had come after its last whole run)
AFTER = ("CHANGELOG.md", "README.md", "docs/", "html-guide/", "tests/baseline/", "tests/reach.json.gz")


def after(files):
    """The files changed since the commit that was checked -> why that commit's records no longer hold."""
    late = [f for f in files if f and not any(f == a or (a.endswith("/") and f.startswith(a)) for a in AFTER)]
    return ["changed after the check, so the check is made again: %s" % ", ".join(late[:6]) + (
        " and %d more" % (len(late) - 6) if len(late) > 6 else "")] if late else []


def not_run_lines(listed=None):
    """What a release names as not run on this computer, with why."""
    listed = listed or not_run()
    return (["not run on this computer (tests/notrun.json):"]
            + ["  %s%s: %s" % (e["name"], " " + e["test"] if e.get("test") else "", e["why"]) for e in listed["skips"]]
            + ["  %s, %s: %s" % (p["name"], p["part"], p["why"]) for p in listed["parts"]])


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
    if len(argv) > 1 and argv[0] == "release":
        try:
            recs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in argv[1:]]
        except (OSError, ValueError) as e:
            print("cannot read a record: %s" % e)
            return 1
        no = verdict(recs)
        for commit in {r.get("commit") for r in recs}:
            got = subprocess.run(["git", "diff", "--name-only", str(commit), "HEAD"], cwd=str(Path(__file__).resolve().parent.parent),
                                 capture_output=True, text=True)
            no += after(got.stdout.splitlines()) if got.returncode == 0 else ["commit %s is not in this repository" % str(commit)[:10]]
        if no:
            print("NOT TO BE RELEASED, %d reason%s:\n%s" % (len(no), "" if len(no) == 1 else "s", "\n".join("  " + n for n in no)))
            return 1
        print("MAY BE RELEASED: commit %s, nothing red, and everything run that this computer can run" % recs[0]["commit"][:10])
        print("\n".join(not_run_lines()))
        return 0
    if len(argv) != 2 or argv[0] != "validate":
        print("usage: python3 tests/testrecord.py validate FILE | release FILE... | keep FILE...")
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
