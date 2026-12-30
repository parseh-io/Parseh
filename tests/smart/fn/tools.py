# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SMART TESTS' OWN TOOLS: the lint, the guard, the clock and its threads, the network that is not there, the door, the
faults.  The stage's: page/tools.mjs."""
import json
import os
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import date, datetime

import broken
import clock
import fn
import lint
import web
from fn import test


def raised(kind, do):
    try:
        do()
    except kind as e:
        return str(e) or kind.__name__
    return None


# ---------------------------------------------------------------- the checks
@test("a check that fails is said, and the next still speaks")
def _(t):
    c = fn.Checks()
    c.eq(1, 2, "eq")
    c.has("abc", "x", "has")
    c.lacks("", "x", "lacks, of nothing")
    c.all([], lambda _x: True, "all, of nothing")
    c.near(1, 2, 0.5, "near")
    t.eq([x["ok"] for x in c.out], [False] * 5, "each is red, an empty list and an empty text too")
    t.eq(c.out[0]["seen"], "got 1, want 2", "a red says what was seen and what was wanted")
    c = fn.Checks()
    c.eq([1], [1], "eq")
    c.has("abc", "b", "has")
    c.lacks("abc", "x", "lacks")
    c.all([2, 4], lambda x: not x % 2, "all")
    c.near(1, 1.2, 0.5, "near")
    t.eq([x["ok"] for x in c.out], [True] * 5, "and green when it is so")
    t.ok(raised(ValueError, lambda: c.ok(True, "")), "a check with no name is refused")


# ---------------------------------------------------------------- the lint
@test("the lint")
def _(t):
    bad = {"server": ("x.mjs", "const s = await startServer({});"), "program": ("x.py", "subprocess.run(['ls'])"), "network": ("x.py", "import socket"),
           "wait": ("x.mjs", "await new Promise(r => setTimeout(r, 50));"), "clock": ("x.mjs", "const t0 = Date.now();"),
           "typed": ("x.mjs", "await page.route('**', r => r.fulfill({body: '{}'}));"), "chance": ("x.mjs", "Math.random()"),
           "empty": ("x.mjs", "t.ok(list.every(x => x > 1), 'all of them');")}
    t.eq(sorted(bad), sorted(n for n, _p in lint.RULES), "each rule has a line it refuses here")
    for rule, (name, line) in bad.items():
        found = lint.lint(name, "one\n" + line + "\n")
        t.ok(len(found) == 1 and "%s:2: %s: " % (name, rule) in found[0], "refused, with its line: " + rule, found)
    t.eq(lint.lint("x.mjs", "// setTimeout is not used\n/* Date.now()\n startServer */ t.move(4);\n"), [], "a comment may name what a test may not do")
    t.eq(lint.lint("x.py", '"""socket and\nsubprocess"""\ntime.sleep(3)   # Popen\n'), [], "Python's sleep moves the clock: it may")
    t.eq(lint.everything(), [], "nothing of the kind in any test")


# ---------------------------------------------------------------- the guard
@test("the guard: nothing outside the run's folder")
def _(t):
    t.has(raised(fn.Refused, lambda: socket.socket().connect(("127.0.0.1", 9))), "opened a connection", "a connection is refused")
    t.has(raised(fn.Refused, lambda: socket.socket().bind(("127.0.0.1", 0))), "opened a connection", "a port is refused")
    t.has(raised(fn.Refused, lambda: subprocess.run(["true"])), "started a program", "a program is refused")
    out = str(fn.ROOT / "tests" / "smart" / "written-by-a-test")
    t.has(raised(fn.Refused, lambda: open(out, "w")), "wrote outside its folder", "a file written in the checkout is refused")
    t.has(raised(fn.Refused, lambda: sqlite3.connect(out)), "opened a database outside", "a database opened there is refused")
    t.ok(not os.path.exists(out), "and nothing of them is there")
    (t.tmp / "a").write_text("x")
    t.eq((t.tmp / "a").read_text(), "x", "the test's own folder is its own")
    t.ok(open(fn.ROOT / "serve.py").readline(), "and the checkout is there to be read")


# ---------------------------------------------------------------- the clock
@test("the clock stands, and is moved")
def _(t):
    a, b = time.time(), time.time()
    t.ok(0 < b - a < 0.001, "two looks are in order, and no time goes by between them", b - a)
    t.eq([date.today().isoformat(), datetime.now().isoformat()[:16]], ["2026-01-15", "2026-01-15T09:00"], "every test starts at the same hour")
    time.sleep(3600)
    t.eq(datetime.now().hour, 10, "an hour slept is an hour later, at once")
    clock.move(86400)
    t.eq(date.today().day, 16, "and so is a day")
    t.ok(raised(ValueError, lambda: clock.move(-1)), "it does not go back")


@test("the clock: a thread beside the request")
def _(t):
    said = []

    def work():
        for k in range(3):
            said.append((k, round(time.time() - t0)))
            time.sleep(2)
    t0 = time.time()
    w = threading.Thread(target=work)
    w.start()
    clock.rest()
    t.eq(said, [(0, 0)], "it runs as far as its first sleep, and waits")
    clock.move(3)
    t.eq(said, [(0, 0), (1, 2)], "three seconds later it has woken once, at ITS hour")
    w.join()
    t.eq(said, [(0, 0), (1, 2), (2, 4)], "waited for, it does the rest at its hours")
    t.eq(round(time.time() - t0), 6, "and the clock stands where it ended")


@test("the clock: a thread that is being started is not at rest")
def _(t):
    for k in range(40):
        said = []
        ws = [threading.Thread(target=lambda: said.append(1)) for _ in range(4)]
        for w in ws:
            w.start()
        clock.rest()
        if len(said) != 4:
            break
    t.eq(len(said), 4, "forty times over: each of four has run when the clock says all rest")


@test("the clock: waits, their limits, and one that nobody can end")
def _(t):
    e, t0 = threading.Event(), time.time()
    threading.Thread(target=lambda: (time.sleep(5), e.set())).start()
    t.ok(e.wait(60), "an event another thread sets is waited for")
    t.eq(round(time.time() - t0), 5, "till the hour it is set at")
    said = []
    c = threading.Condition()

    def maker():
        for k in range(3):
            time.sleep(4)
            with c:
                said.append(k)
                c.notify_all()
    threading.Thread(target=maker).start()
    with c:
        ok = c.wait_for(lambda: len(said) == 3, timeout=60)
    t.eq([ok, said, round(time.time() - t0)], [True, [0, 1, 2], 17], "a condition told three times is heard three times")
    never = threading.Event()
    t.eq(never.wait(30), False, "one that nobody sets runs out")
    t.eq(round(time.time() - t0), 47, "at its limit by this clock")
    t.has(raised(RuntimeError, never.wait), "nobody can end", "and with no limit it is a red, not a test that hangs")


# ---------------------------------------------------------------- the network that is not there
@test("the network a test gives Parseh")
def _(t):
    ask = lambda u, **k: urllib.request.urlopen(urllib.request.Request(u, **k), timeout=20)
    web.answers((r"^https://a\.org/", b"0123456789", 2), (r"^https://b\.org/", web.SILENT), (r"^https://c\.org/", web.REFUSED), (r"^https://d\.org/", lambda url, data: url.encode()))
    t0 = time.time()
    t.eq(ask("https://a.org/x").read(), b"0123456789", "the bytes given")
    t.eq(round(time.time() - t0), 2, "after the seconds given")
    r = ask("https://a.org/x", headers={"Range": "bytes=4-"})
    t.eq([r.status, r.read()], [206, b"456789"], "a download that goes on where it stopped")
    t.eq(ask("https://a.org/x", method="HEAD").headers["Content-Length"], "10", "its size asked first")
    t.eq(ask("https://d.org/q").read(), b"https://d.org/q", "an answer made from the question")
    t0 = time.time()
    t.ok(raised(OSError, lambda: ask("https://b.org/").read()), "one that never answers runs out")
    t.eq(round(time.time() - t0), 20, "at the limit Parseh gave it")
    t.has(raised(AssertionError, lambda: urllib.request.urlopen("https://b.org/")) or "", "for ever", "and with no limit it is a red: Parseh would wait for ever")
    t.ok(raised(urllib.error.URLError, lambda: ask("https://c.org/")), "one that is not there refuses")
    t.has(raised(AssertionError, lambda: ask("https://e.org/z")) or "", "https://e.org/z", "an address nobody answers for is a red with its name")


# ---------------------------------------------------------------- a fault put into Parseh
@test("a fault is put in, and only where it is meant")
def _(t):
    import prove
    import wordstore                                 # any module of Parseh's
    file, was = "lib/wordstore.py", (fn.ROOT / "lib" / "wordstore.py").read_bytes()
    line = next(x for x in was.decode().split("\n") if x.startswith("def ") and was.decode().count(x) == 1)
    name = line[4:line.index("(")]
    path = next(k for k, v in vars(wordstore).items() if isinstance(v, str) and not k.startswith("__"))
    old = getattr(wordstore, path)
    setattr(wordstore, path, "set by another file")
    broken.put([{"file": file, "from": line, "to": "THERE = 7\n" + line}])
    t.eq([wordstore.THERE, callable(getattr(wordstore, name))], [7, True], "it is in the module that is already read")
    t.eq((fn.ROOT / "lib" / "wordstore.py").read_bytes(), was, "and the file is as it was")
    t.eq(getattr(wordstore, path), "set by another file", "what another file had set there stays: a mount's path, a folder")
    setattr(wordstore, path, old)
    t.has(raised(ValueError, lambda: broken.put([{"file": file, "from": "no such line", "to": ""}])), "is not once in", "a fault whose text has gone is said")
    here = {"file": "page/x.mjs", "name": "kit: a sheet, phone"}
    said = lambda *c: {"checks": [{"name": n, "ok": ok} for n, ok in c]}
    t.eq(prove.reds(here, said(("phone: a", False), ("b", True))), {prove.check_key(here, "tablet: a")}, "a check red in one form is proven for every form")
    t.eq(prove.reds(here, said(("a", False), ("the page threw and logged no error", False))), set(), "a fault that makes the page fall down proves nothing")
    t.eq(prove.reds(here, said(("a", False), ("the test ran to its end", False))), {prove.check_key(here, "a")}, "a check that said no before the test stopped has said it")
    kinds = lambda file, line: {k for k, _to in prove.changes(file, line)}
    t.eq(kinds("x.js", "    if (a && b) { go(); }"), {"if", "sign"}, "a condition can be turned over")
    t.eq(kinds("x.css", ".a{margin:4px}"), {"gone", "number", "rule"}, "a rule of a style taken away or changed")
    t.eq(kinds("x.py", "    # if a and b:"), set(), "a comment cannot")
    t.ok(all(json.dumps(x) for x in prove.changes("x.py", "    x = f(1)")) and sys.monitoring, "and a fault can be written down")
