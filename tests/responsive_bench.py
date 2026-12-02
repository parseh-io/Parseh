#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""HOW QUICKLY A DEVICE'S SERVER ANSWERS, MEASURED ON THIS COMPUTER (a0.7.5 P2; docs/responsive.md).  Internal:
under tests/, which no release carries.  It measures; it checks nothing (tests/test_responsive.py holds the
checks that guard the work, tests/app_latency.mjs the device's own rules).

No emulator here.  A slow device is stood in for by an INSTALL OF ITS OWN -- a copy of this checkout's files (the
tracked ones and the new ones, as they are on disk) in a temporary folder, its config/ its own, nothing of the
checkout's touched -- whose server runs in the app mode (PARSEH_APP=android) pinned to ONE processor
(`taskset -c <cpu>`), optionally slowed further to 1/N of that processor's speed (SIGSTOP/SIGCONT, 20 ms in
every 20*N: --slow N).

    python3 tests/responsive_bench.py cold [--runs 7] [--cpu 0] [--slow 1] [--keep DIR]
        cold starts: the process started -> `import serve` done -> each of main()'s steps -> the socket bound ->
        the first answered GET /__ready -> the first page (GET /) answered.  The copy is started once before the
        runs and thrown away (Python's .pyc are written then, as an app ships them).
    python3 tests/responsive_bench.py add [--chapters 300] [--cpu 0] [--slow 1] [--every 0.2] [--keep DIR]
        a book of <chapters> chapters made up (copies of the English fixture's one chapter), packed as a bundle,
        and added through the add flow's real doors (POST /__add/file, GET /__add/look, POST /__add/install,
        GET /__add/task/<id> until it ends): meanwhile a page is asked for every <every> s -- `/` and
        `/m/books/` in turn -- and its first byte and whole answer timed.

Both print one JSON line (and a table) to stdout.  BENCH_TOOLS=java|process|here is passed to the server as
PARSEH_TOOLS (lib/inproc.py), to measure one way of running the reader's build against another; BENCH_REF=<commit>
measures that commit's files instead of the checkout's (the "before" of docs/responsive.md: BENCH_REF=d411776).
"""
import argparse
import http.client
import json
import os
import random
import re
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
KEY = "bench-" + "k" * 40
PY = os.environ.get("PARSEH_PYTHON") or sys.executable

# THE CHILD: serve.main() as the app starts it, with its steps timed.  Each step is a callable reached from main();
# a step whose module is not loaded yet when main() starts (a lazy one, lib/lazymod.py) is not wrapped -- loading it
# to wrap it would measure the wrapper.
CHILD = r'''
import json, os, sys, time, threading
T0 = time.time()
MARKS = [["process", 0.0]]
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1]
sys.argv = [os.path.join(HERE, "serve.py")]
sys.path.insert(0, HERE)
def mark(what):
    MARKS.append([what, round(time.time() - T0, 4)])
import serve
mark("import serve")
mods_after_import = len(sys.modules)

def loaded(obj):
    try:
        import lazymod
    except ImportError:
        return True
    return not lazymod.pending(obj)

def wrap(owner, name, label):
    fn = getattr(owner, name, None)
    if fn is None or not callable(fn):
        return
    def timed(*a, **k):
        t = time.time()
        try:
            return fn(*a, **k)
        finally:
            STEPS.append([label, round(time.time() - t, 4), round(t - T0, 4), threading.current_thread().name])
    setattr(owner, name, timed)

STEPS = []
studio = serve.__dict__.get("studio")
if studio is not None and loaded(studio):
    for n in ("ensure_web_fonts", "seed_example", "migrate_library"):
        wrap(studio, n, "studio." + n)
    wrap(studio.openfile, "sweep", "openfile.sweep")
import languages, scratch
wrap(languages, "migrate", "languages.migrate")
wrap(languages, "write_css", "languages.write_css")
wrap(scratch, "sweep", "scratch.sweep")
import synclog, syncexchange, syncjobs, syncrules
wrap(syncexchange, "recover", "syncexchange.recover")
wrap(synclog, "start", "synclog.start")
wrap(syncrules, "install", "syncrules.install")
wrap(syncexchange, "start", "syncexchange.start")
wrap(syncjobs, "start", "syncjobs.start")
for n in ("_after_bind_steps",):
    pass

real_init = serve.Server.__init__
def init(self, *a, **k):
    mark("main: before the bind")
    real_init(self, *a, **k)
    mark("bound")
    dump()
serve.Server.__init__ = init

def dump():
    with open(OUT, "w") as f:
        json.dump({"marks": MARKS, "steps": STEPS, "t0": T0, "modules_after_import": mods_after_import,
                   "modules_at_bind": len(sys.modules),
                   "after_bind": getattr(serve, "START_STEPS", None)}, f)

def late():
    time.sleep(8)
    dump()
threading.Thread(target=late, daemon=True).start()
mark("main: called")
serve.main()
'''


def copy_install(dest):
    """This checkout's files as they are on disk -- tracked and new, not ignored -- copied into `dest`; or, with
    BENCH_REF=<commit>, that commit's files (`git archive`), to measure a version before a change."""
    ref = os.environ.get("BENCH_REF")
    if ref:
        Path(dest).mkdir(parents=True, exist_ok=True)
        tar = subprocess.run(["git", "archive", "--format=tar", ref], cwd=str(REPO), capture_output=True,
                             check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(dest)], input=tar, check=True)
        (Path(dest) / "bench_child.py").write_text(CHILD, encoding="utf-8")
        return -1
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=str(REPO),
                         capture_output=True, check=True).stdout.decode().split("\0")
    n = 0
    for rel in out:
        if not rel:
            continue
        src = REPO / rel
        if not src.is_file() or rel.startswith(("tests/", "docs/")) and not rel.startswith("tests/fixtures/books"):
            continue
        d = Path(dest) / rel
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(src), str(d))
        n += 1
    (Path(dest) / "bench_child.py").write_text(CHILD, encoding="utf-8")
    return n


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def app_env(port):
    e = {k: v for k, v in os.environ.items() if not k.startswith(("PARSEH_APP", "APPDEV_", "APPTEST_"))}
    e.update(PARSEH_APP="android", PARSEH_APP_KEY=KEY, PARSEH_APP_DEVICE="bench-device",
             PARSEH_APP_NAME="Bench device", PARSEH_APP_PORT=str(port), PYTHONUNBUFFERED="1")
    e.pop("PARSEH_LAUNCHER", None)
    # the copy's .pyc are written (an app ships them compiled): with PYTHONDONTWRITEBYTECODE every start would
    # compile all of Parseh again, two thirds of `import serve` on this computer
    e.pop("PYTHONDONTWRITEBYTECODE", None)
    if os.environ.get("BENCH_TOOLS"):
        e["PARSEH_TOOLS"] = os.environ["BENCH_TOOLS"]
    return e


class Slower(object):
    """1/N of the processor: the process -- and every process it started, a tool's second Python among them (its
    own session) -- stopped (N-1)*20 ms of every N*20 ms."""

    def __init__(self, pid, n):
        self.pid, self.n, self.on = pid, n, n > 1
        if self.on:
            threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while self.on:
            try:
                os.killpg(self.pid, signal.SIGCONT)
                time.sleep(0.02)
                if not self.on:
                    break
                os.killpg(self.pid, signal.SIGSTOP)
                time.sleep(0.02 * (self.n - 1))
            except OSError:
                return
        try:
            os.killpg(self.pid, signal.SIGCONT)
        except OSError:
            pass

    def stop(self):
        self.on = False
        time.sleep(0.05)
        try:
            os.killpg(self.pid, signal.SIGCONT)
        except OSError:
            pass


def start(install, cpu, port, marks, log):
    argv = ["taskset", "-c", str(cpu), PY, os.path.join(install, "bench_child.py"), marks]
    t = time.time()
    p = subprocess.Popen(argv, cwd=install, env=app_env(port), stdout=log, stderr=subprocess.STDOUT,
                         start_new_session=True)
    return p, t


def ask(port, method, path, body=None, headers=None, timeout=120):
    """One request -> (status, first byte s, whole s, body bytes)."""
    t = time.perf_counter()
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    h = {"Cookie": "parseh_app_key=" + KEY}
    h.update(headers or {})
    c.request(method, path, body=body, headers=h)
    r = c.getresponse()
    first = time.perf_counter() - t
    data = r.read()
    whole = time.perf_counter() - t
    c.close()
    return r.status, first, whole, data


def stop(p):
    try:
        p.send_signal(signal.SIGCONT)
        p.terminate()
        p.wait(10)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()


def cold(a):
    work = Path(a.keep or tempfile.mkdtemp(prefix="p2-bench-cold-", dir=os.environ.get("TMPDIR")))
    rows = []
    for i in range(a.runs + 1):
        install = work / ("install-%d" % i)
        if install.exists():
            shutil.rmtree(str(install))
        if i == 0:
            copy_install(str(install))
            # a shelf: the twelve fixture books (sources; their readers are made by the first start's nothing --
            # a start builds no reader), as an install that has been used has one
            for lang in (REPO / "tests/fixtures/books").iterdir():
                shutil.copytree(str(lang), str(install / "books" / lang.name), dirs_exist_ok=True)

        else:
            # a fresh install each run (nothing a previous start wrote), its .pyc from the first
            shutil.copytree(str(base0), str(install), ignore=shutil.ignore_patterns("config", ".tmp"))
        port = free_port()
        marks = str(work / ("marks-%d.json" % i))
        log = open(str(work / ("server-%d.log" % i)), "wb")
        p, t0 = start(str(install), a.cpu, port, marks, log)
        slow = Slower(p.pid, a.slow)
        ready = first = None
        while time.time() - t0 < 120:
            try:
                st, _f, _w, _d = ask(port, "GET", "/__ready", timeout=5)
                if st == 200:
                    ready = time.time() - t0
                    break
            except OSError:
                pass
            time.sleep(0.01)
        if ready is not None:
            st, _f, w, _d = ask(port, "GET", "/")
            first = time.time() - t0
        time.sleep(9 if i else 12)          # the child writes its marks again at 8 s: the steps after the bind
        slow.stop()
        stop(p)
        log.close()
        if i == 0:
            base0 = install
            continue
        try:
            m = json.loads(Path(marks).read_text())
        except (OSError, ValueError):
            m = {}
        rows.append({"ready": ready, "first_page": first, "marks": m.get("marks"), "steps": m.get("steps"),
                     "after_bind": m.get("after_bind"), "modules_after_import": m.get("modules_after_import"),
                     "modules_at_bind": m.get("modules_at_bind")})
        if not a.keep:
            shutil.rmtree(str(install), ignore_errors=True)
    if not a.keep:
        shutil.rmtree(str(work), ignore_errors=True)
    summary = summarize_cold(rows)
    print(json.dumps({"cold": summary, "runs": rows}))
    print_cold(summary)


def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 3) if xs else None


def summarize_cold(rows):
    out = {"runs": len(rows), "ready": med([r["ready"] for r in rows]),
           "ready_range": [round(min(r["ready"] for r in rows if r["ready"]), 3),
                           round(max(r["ready"] for r in rows if r["ready"]), 3)] if rows else None,
           "first_page": med([r["first_page"] for r in rows]),
           "modules_after_import": med([r["modules_after_import"] for r in rows]),
           "modules_at_bind": med([r["modules_at_bind"] for r in rows])}
    for label in ("import serve", "main: called", "main: before the bind", "bound"):
        out[label] = med([dict(r["marks"] or []).get(label) for r in rows])
    steps = {}
    for r in rows:
        for label, dur, at, thread in r["steps"] or []:
            steps.setdefault((label, thread == "MainThread"), []).append(dur)
    out["steps"] = {("%s%s" % (k[0], "" if k[1] else " (after the bind, in a thread)")): med(v)
                    for k, v in sorted(steps.items(), key=lambda kv: -med(kv[1]))}
    return out


def print_cold(s):
    print("cold start, median of %d:" % s["runs"])
    for k in ("import serve", "main: called", "main: before the bind", "bound", "ready", "first_page"):
        print("  %-28s %s s" % (k, s.get(k)))
    print("  ready range %s; modules after import %s, at the bind %s" % (s["ready_range"], s["modules_after_import"],
                                                                         s["modules_at_bind"]))
    for k, v in s["steps"].items():
        print("    step %-50s %s s" % (k, v))


# ------------------------------------------------------------------------------------------------ the big book
def make_book(dest, chapters, copies=10):
    """A book of `chapters` chapters in dest/english/<slug>: each the English fixture's one chapter, its paragraphs
    written `copies` times over and numbered anew (300 x 10: 12,000 subparagraphs, 39,000 chunks)."""
    src = REPO / "tests/fixtures/books/english/mini-en"
    book = Path(dest) / "english" / ("bench-%d" % chapters)
    if book.exists():
        shutil.rmtree(str(book))
    book.mkdir(parents=True)
    meta = json.loads((src / "book.json").read_text(encoding="utf-8"))
    meta.update(slug=book.name, title="A long bench book (%d chapters)" % chapters,
                title_latin="A long bench book (%d chapters)" % chapters)
    (book / "book.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    ch = (src / "ch1.tex").read_text(encoding="utf-8")
    body = ch[ch.index("\\chapopen{1}") + len("\\chapopen{1}"):]
    inputs = []
    for n in range(1, chapters + 1):
        parts = ["\\chapopen{%d}\n" % n]
        for c in range(copies):
            text = re.sub(r"\\parstart\{1\.(\d+)\}", lambda m: "\\parstart{%d.%d}" % (n, 2 * c + int(m.group(1))), body)
            text = re.sub(r"\\parnum\{(\d+)\.(\d+)\}",
                          lambda m: "\\parnum{%d.%s}" % (2 * c + int(m.group(1)), m.group(2)), text)
            parts.append(text)
        text = "".join(parts)
        (book / ("ch%d.tex" % n)).write_text(text, encoding="utf-8")
        inputs.append("\\input{ch%d.tex}" % n)
    main = (src / "main.tex").read_text(encoding="utf-8").replace("\\input{ch1.tex}", "\n".join(inputs))
    (book / "main.tex").write_text(main, encoding="utf-8")
    return book


def pack(book, to):
    sys.path[:0] = [str(REPO / "lib"), str(REPO / "markdown/app"), str(REPO / "markdown/exlex"),
                    str(REPO / "youtube/lib")]
    import bundle
    r = bundle.pack_book(str(book), to=str(to))
    return r if isinstance(r, str) else to


def stats(rows):
    if not rows:
        return {}
    f = sorted(r[1] for r in rows)
    w = sorted(r[2] for r in rows)
    return {"n": len(rows), "median_ms": round(1000 * statistics.median(w)), "worst_ms": round(1000 * w[-1]),
            "p90_ms": round(1000 * w[int(0.9 * (len(w) - 1))]),
            "first_byte_median_ms": round(1000 * statistics.median(f)), "first_byte_worst_ms": round(1000 * f[-1])}


def add(a):
    work = Path(a.keep or tempfile.mkdtemp(prefix="p2-bench-add-", dir=os.environ.get("TMPDIR")))
    install = work / "install"
    if not install.exists():
        copy_install(str(install))
    bundle_path = work / ("bench-%d-%d.parseh-book.zip" % (a.chapters, a.copies))
    if not bundle_path.exists():
        book = make_book(work / "made", a.chapters, a.copies)
        pack(book, bundle_path)
    data = bundle_path.read_bytes()
    # warm: the .pyc written, the install's config made
    port = free_port()
    log = open(str(work / "server.log"), "ab")
    p, t0 = start(str(install), a.cpu, port, str(work / "marks.json"), log)
    _wait(port, t0)
    time.sleep(3)
    stop(p)
    shutil.rmtree(str(install / "books" / "english" / ("bench-%d" % a.chapters)), ignore_errors=True)
    port = free_port()
    p, t0 = start(str(install), a.cpu, port, str(work / "marks.json"), log)
    _wait(port, t0)
    time.sleep(10)                          # the start's own work (the tidying after the first page) done
    slow = Slower(p.pid, a.slow)
    phase = {"now": "idle"}
    taps = []
    going = {"on": True}

    def tapper():
        pages = ["/", "/m/books/"]
        i = 0
        while going["on"]:
            t = time.time()
            try:
                st, f, w, _ = ask(port, "GET", pages[i % 2], timeout=60)
                taps.append((phase["now"], f, w, st, pages[i % 2], round(t - t0, 2)))
            except OSError as e:
                taps.append((phase["now"], 60, 60, str(e), pages[i % 2], round(t - t0, 2)))
            i += 1
            time.sleep(max(0, a.every - (time.time() - t)))
    th = threading.Thread(target=tapper, daemon=True)
    th.start()
    time.sleep(3)
    phase["now"] = "upload"
    t_up = time.time()
    st, _f, _w, d = ask(port, "POST", "/__add/file?name=" + bundle_path.name, body=data,
                        headers={"Content-Type": "application/octet-stream"}, timeout=600)
    tok = json.loads(d).get("token")
    st, _f, _w, d = ask(port, "GET", "/__add/look/" + tok + "?for=book", timeout=600)
    phase["now"] = "import"
    t_in = time.time()
    st, _f, _w, d = ask(port, "POST", "/__add/install", body=json.dumps({"token": tok}).encode(),
                        headers={"Content-Type": "application/json"}, timeout=600)
    tid = json.loads(d)["task"]
    end = None
    lines = []
    while time.time() - t_in < 1800:
        st, _f, _w, d = ask(port, "GET", "/__add/task/" + tid, timeout=600)
        t = json.loads(d)
        if not lines or lines[-1][1] != t.get("line"):
            lines.append((round(time.time() - t_in, 2), t.get("line")))
        if t.get("state") != "running":
            end = t
            break
        time.sleep(0.5)
    t_end = time.time()
    phase["now"] = "after"
    time.sleep(3)
    going["on"] = False
    th.join(70)
    slow.stop()
    stop(p)
    log.close()
    out = {"chapters": a.chapters, "slow": a.slow, "tools": os.environ.get("BENCH_TOOLS") or "",
           "upload_s": round(t_in - t_up, 2), "import_s": round(t_end - t_in, 2),
           "state": (end or {}).get("state"), "reader_ok": ((end or {}).get("result") or {}).get("reader"),
           "lines": lines,
           "idle": stats([r for r in taps if r[0] == "idle"]),
           "upload": stats([r for r in taps if r[0] == "upload"]),
           "import": stats([r for r in taps if r[0] == "import"]),
           "after": stats([r for r in taps if r[0] == "after"]),
           "slowest": sorted(taps, key=lambda r: -r[2])[:5]}
    print(json.dumps(out))
    for k in ("idle", "upload", "import", "after"):
        print("  %-7s %s" % (k, out[k]))
    print("  upload %.1f s, import %.1f s, %s" % (out["upload_s"], out["import_s"], out["state"]))
    if not a.keep:
        shutil.rmtree(str(work), ignore_errors=True)


def _wait(port, t0):
    while time.time() - t0 < 120:
        try:
            if ask(port, "GET", "/__ready", timeout=5)[0] == 200:
                return time.time() - t0
        except OSError:
            pass
        time.sleep(0.02)
    raise SystemExit("the server did not start")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("cold", "add"))
    ap.add_argument("--runs", type=int, default=7)
    ap.add_argument("--cpu", type=int, default=0)
    ap.add_argument("--slow", type=int, default=1)
    ap.add_argument("--chapters", type=int, default=300)
    ap.add_argument("--copies", type=int, default=10)
    ap.add_argument("--every", type=float, default=0.2)
    ap.add_argument("--keep")
    a = ap.parse_args()
    random.seed(1)
    (cold if a.what == "cold" else add)(a)
