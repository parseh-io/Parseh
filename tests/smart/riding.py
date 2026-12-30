# SPDX-License-Identifier: GPL-3.0-or-later
"""The old browser suites that are still there, as a kind of their own in the one check (run.py --old, --all).  Internal: under tests/.

Which, and how, is said by carries.txt, a line for each:

    app_settings                                     on the test's clock (under.mjs)
    mobile_pages real MOBILE_PARTS=background,app    in real time, alone; and what it finds in its environment
    parseh_link never it installs ...                never started by the run: it says so, with the reason, at its end

Each has a copy of this checkout, as it stands now, for itself, made anew and thrown away: a suite that builds readers writes
into its own.  A suite is red as it always was, by its own word (its exit); what it says it could not ask here (SKIP: ...)
is said at the end of the run.  Those on the clock run several at once; a real one runs alone, after everything.
"""
import os
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LONG = 900                              # seconds after which a suite in real time is ended (one on the clock ends itself: under.mjs)
GIT = ["git", "-c", "user.name=a test", "-c", "user.email=test@localhost", "-c", "gc.auto=0"]


def listed(text=None):
    """-> [{"suite", "real", "env"}], a line of carries.txt each."""
    out = []
    for line in (text if text is not None else (HERE / "carries.txt").read_text(encoding="utf-8")).splitlines():
        words = line.split("#")[0].split()
        if not words:
            continue
        name, more = words[0], words[1:]
        never = " ".join(more[1:]) if more[:1] == ["never"] else None
        if never is not None:
            more = [] if never else ["never (with no reason)"]
        env = dict(w.split("=", 1) for w in more if "=" in w)
        odd = [w for w in more if "=" not in w and w != "real"]
        if odd or not (ROOT / "tests" / (name + ".mjs")).is_file():
            raise SystemExit("carries.txt: %s" % ("%s is not a word of its lines" % odd[0] if odd else "there is no tests/%s.mjs" % name))
        out.append({"suite": name, "real": "real" in more, "env": env, "never": never})
    return out


def first(folder):
    """This checkout as it stands, with the few files git ignores that the suites need, as a repository of its own."""
    at = os.path.join(folder, "checkout")
    os.makedirs(at)
    files = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, check=True).stdout
    files = b"\0".join(f for f in files.split(b"\0") if f and os.path.lexists(os.path.join(os.fsencode(ROOT), f)))
    tar = subprocess.Popen(["tar", "-c", "--null", "-T", "-"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    un = subprocess.Popen(["tar", "-x"], cwd=at, stdin=tar.stdout)
    tar.stdout.close()
    tar.stdin.write(files)
    tar.stdin.close()
    if un.wait() or tar.wait():
        raise RuntimeError("the checkout could not be copied for the old suites")
    for rel in (ROOT / "tests/lib/copy-ignored.txt").read_text(encoding="utf-8").splitlines():
        rel = rel.split("#")[0].strip().rstrip("/")
        if rel and (ROOT / rel).is_dir():
            shutil.copytree(ROOT / rel, os.path.join(at, rel), dirs_exist_ok=True)
        elif rel and (ROOT / rel).exists():
            shutil.copy2(ROOT / rel, os.path.join(at, rel))
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "as it stands"]):
        subprocess.run(GIT + args, cwd=at, check=True, stdout=subprocess.DEVNULL)
    return at


def read(text, code, changed):
    """What a suite said -> (its checks, what it could not ask)."""
    checks = [{"name": m.group(1).strip()[:300], "ok": True, "seen": None} for m in re.finditer(r"^ *ok +(.*)$", text, re.M)]
    skipped = [x.strip() for x in re.findall(r"^SKIP: *(.*)$", text, re.M)]
    if code not in (0, 77):
        fails = [x.strip()[:600] for x in re.findall(r"^.*(?:\bFAIL\b|^error: |the clock stands).*$", text, re.M)]
        checks.append({"name": "the suite ran to its end, and nothing failed", "ok": False,
                       "seen": "\n".join(["exit %s" % code, *dict.fromkeys(fails), "...", *text.rstrip().splitlines()[-25:]])[-5000:]})
    elif not checks and not skipped:
        skipped.append("it asked nothing, and did not say why")
    if changed:
        checks.append({"name": "the checkout is as it was", "ok": False, "seen": changed[:2000]})
    return checks, skipped


def one(line, model, folder, k, clock, started):
    """One suite, in a copy of its own."""
    own = os.path.join(folder, "old-%d" % k)
    tmp, at = os.path.join(own, "t"), os.path.join(own, "c")
    os.makedirs(tmp)
    subprocess.run(["cp", "-a", model, at], check=True)
    out, t0 = os.path.join(own, "said"), clock()
    env = {**os.environ, "NO_COLOR": "1", "TMPDIR": tmp, **line["env"]}
    how = [] if line["real"] else ["--preload", "tests/smart/under.mjs"]
    with open(out, "wb") as f:
        p = subprocess.Popen(["deno", "run", "--allow-all", *how, "tests/%s.mjs" % line["suite"]], cwd=at, env=env, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        with started(p):
            try:
                code = p.wait(LONG if line["real"] else None)
            except subprocess.TimeoutExpired:
                code = "none: ended after %d seconds" % LONG
    text = Path(out).read_text(encoding="utf-8", errors="replace")
    changed = subprocess.run(GIT + ["status", "--porcelain"], cwd=at, capture_output=True, text=True).stdout
    checks, skipped = read(text, code, changed)
    shutil.rmtree(own, ignore_errors=True)
    name = " ".join([line["suite"], *("%s=%s" % kv for kv in line["env"].items())])
    return {"file": "tests/%s.mjs" % line["suite"], "test": name + (", in real time" if line["real"] else ""), "kind": "D", "ms": (clock() - t0) * 1000,
            "checks": checks, "notRun": skipped}


# the longest first (a minute and a half and more, 2026-12-30): one that starts last is waited for by itself
FIRST = ("where_pages", "app_add", "app_settings", "gear_reader", "page_zoom", "app_takebar", "app_back_home", "app_frame", "app_android_findings", "video_language", "mobile_pages")


def beside(jobs, play, room, nap):
    """Each of these played, the next begun when there is room for it beside those that run -> what they said, in their order."""
    with ThreadPoolExecutor(max(1, len(jobs))) as pool:
        going = []
        for j in jobs:
            while not room(sum(not f.done() for f in going)):
                nap(1)
            going.append(pool.submit(play, j))
        return [f.result() for f in going]


def everything(words, folder, room, clock, started, say=print, wrote=lambda *_said: None):
    lines = [x for x in listed() if not words or any(w in x["suite"] for w in words)]
    apart = [{"file": "tests/%s.mjs" % x["suite"], "test": x["suite"], "kind": "D", "ms": 0, "checks": [], "notRun": [x["never"]]} for x in lines if x["never"]]
    lines = [x for x in lines if not x["never"]]
    if not lines:
        return {"said": apart, "seconds": {}}
    t0, model = clock(), first(folder)

    def play(k):
        r = one(lines[k], model, folder, k, clock, started)
        wrote(r)
        say("%s %s (%.1f s)" % ("RED  " if any(not c["ok"] for c in r["checks"]) else "green" if r["checks"] else "NOT RUN", r["test"], r["ms"] / 1000))
        return r
    said = beside(sorted((k for k, x in enumerate(lines) if not x["real"]), key=lambda k: FIRST.index(lines[k]["suite"]) if lines[k]["suite"] in FIRST else len(FIRST)),
                  play, room, time.sleep)
    said += [play(k) for k, x in enumerate(lines) if x["real"]]
    shutil.rmtree(model, ignore_errors=True)
    return {"said": said + apart, "seconds": {"old suites": round(clock() - t0, 2)}}
