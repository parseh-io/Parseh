# SPDX-License-Identifier: GPL-3.0-or-later
"""The plain Python modules, tests/test_*.py, as a kind of their own in the one check (run.py --modules, --all).  Internal: under tests/.

They are run as they are, by their own runner (tests/run.py): each in a process and a sandbox of its own, several at once, and the
checkout watched.  Here its record is read, so that their tests are counted and their reds and skips said with all the others.
Those that ask for a time (its tier `timing`) run after the rest, one at a time.  They need nothing
installed (tests/smallparts.py) but for the two that ask a writing model itself: PARSEH_TEST_STORE's (writer).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NOT_OF_IT = "no test of this module is of the tiers"        # (a module that is only a name for others' helpers, or all of another tier)


def names():
    return [f.stem for f in sorted(ROOT.glob("tests/test_*.py"))]


def read(rec):
    """tests/run.py's record -> what run.py's tell() reads: one for each module, with a check for each of its tests."""
    said = []
    for x in rec["items"]:
        n, bad = x["counts"], x["status"] in ("fail", "error", "timeout")
        red = n["failures"] + n["errors"]
        skips = [s for s in x["skips"] if not s["reason"].startswith(NOT_OF_IT)]
        if not n["run"] and not bad and not skips:
            continue
        checks = [{"name": "a test of it (%d)" % (k + 1), "ok": True, "seen": None} for k in range(max(0, n["run"] - n["skipped"] - red))]
        if bad:
            try:
                log = Path(x["log"]).read_text(encoding="utf-8", errors="replace")
            except OSError:
                log = "(its log is gone)"
            at = log.find("\n======")
            checks += [{"name": "it ran to its end, and nothing failed (%d of %d)" % (k + 1, max(1, red)), "ok": False,
                        "seen": "%s, exit %s\n%s" % (x["status"], x["exit"], (log[at:] if at >= 0 else log[-3000:])[:4000]) if not k else "above"} for k in range(max(1, red))]
        said.append({"file": x["name"], "test": Path(x["name"]).stem, "kind": "E", "ms": x["seconds"] * 1000, "checks": checks,
                     "notRun": ["%s%s" % (s["test"] + ": " if s["test"] else "", s["reason"]) for s in skips]})
    changed = (rec.get("checkout") or {}).get("changed")
    if changed:
        said.append({"file": "tests/run.py", "test": "the modules", "kind": "E", "ms": 0,
                     "checks": [{"name": "the checkout is as it was", "ok": False, "seen": "\n".join(map(str, changed))[:2000]}]})
    return said


def as_they_were(stores):
    """Every file of the kept installs: its size and the last time it was written."""
    out, been = {}, set()
    for store in stores:
        for d, dirs, files in os.walk(store, followlinks=True):
            dirs[:] = [x for x in dirs if os.path.realpath(os.path.join(d, x)) not in been]       # (a link may lead back to where it is)
            been.update(os.path.realpath(os.path.join(d, x)) for x in dirs)
            for f in files:
                p = os.path.join(d, f)
                try:
                    x = os.stat(p)
                except OSError:
                    continue
                out[p] = (x.st_size, x.st_mtime_ns)
    return out


def writer(store):
    """The kept installs' writing model and the Python its program runs in, or None."""
    try:
        path = json.loads((Path(store) / "glossmodel" / "writing.json").read_text(encoding="utf-8")).get("path") or ""
    except (OSError, ValueError):
        return None
    model, python = Path(store) / "glossmodel" / path, Path(store) / "llm-scoring" / "runtime" / "bin" / "python3"
    return (str(model), str(python)) if model.is_file() and python.is_file() else None


def play(mine, tier, at_once, folder, started):
    """Their own runner, on these of them -> what they said."""
    record, out = os.path.join(folder, "record.json"), os.path.join(folder, "said.txt")
    for f in (record, out):
        if os.path.exists(f):
            os.unlink(f)
    own = os.path.join(folder, "t")                 # (their sandboxes, in the run's folder: whoever takes that away takes them)
    os.makedirs(own, exist_ok=True)
    with open(out, "wb") as f:
        p = subprocess.Popen([sys.executable, "tests/run.py", *mine, "--tier", tier, "--jobs", str(at_once), "--record", record], cwd=ROOT,
                             stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, env={**os.environ, "TMPDIR": own})
        with started(p):
            code = p.wait()
    try:
        got = read(json.loads(Path(record).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        got = []
    if code not in (0, 77) and all(c["ok"] for x in got for c in x["checks"]):
        got.append({"file": "tests/run.py", "test": "the modules", "kind": "E", "ms": 0, "checks": [
            {"name": "their runner ended well", "ok": False, "seen": "exit %s\n%s" % (code, Path(out).read_text(encoding="utf-8", errors="replace")[-3000:])}]})
    return got


def everything(words, folder, many, clock, started, wrote=lambda *_said: None):
    mine = [n for n in names() if not words or any(w in n for w in words)]
    said, t0 = [], clock()
    for tier, at_once in (("full", many), ("installed", many), ("timing", 1)) if mine else ():
        got = play(mine, tier, at_once, folder, started)
        wrote(*got)
        print("the plain modules, %s: %d tests of %d, %d red (%.0f s)" % (tier, sum(len(x["checks"]) for x in got), len(got),
              sum(not c["ok"] for x in got for c in x["checks"]), clock() - t0), flush=True)
        said += got
    return {"said": said, "seconds": {"plain modules": round(clock() - t0, 2)}}
