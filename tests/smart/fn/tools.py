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
    t.has(raised(fn.Refused, lambda: socket.socket().connect(("127.0.0.1", 9))), "refused a connection, and none was made", "a connection is refused")
    t.has(raised(fn.Refused, lambda: socket.socket().bind(("127.0.0.1", 0))), "refused a connection, and none was made", "a port is refused")
    t.has(raised(fn.Refused, lambda: subprocess.run(["true"])), "refused a program, and it was not started", "a program is refused")
    out = str(fn.ROOT / "tests" / "smart" / "written-by-a-test")
    t.has(raised(fn.Refused, lambda: open(out, "w")), "and nothing was written", "a file written in the checkout is refused")
    t.has(raised(fn.Refused, lambda: sqlite3.connect(out)), "refused a database outside", "a database opened there is refused")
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


@test("the clock: who has just been woken, or given work, is not at rest")
def _(t):
    from concurrent.futures import ThreadPoolExecutor
    for k in range(60):
        said, a, b = [], threading.Event(), threading.Event()
        first = threading.Thread(target=lambda: (a.wait(), said.append("woken")))       # noqa: B023 -- joined in this turn
        second = threading.Thread(target=lambda: (time.sleep(1), a.set(), b.wait()))    # noqa: B023
        late = threading.Timer(300, lambda: said.append("late"))
        for x in (first, second, late):
            x.start()
        clock.move(1)
        late.cancel()
        clock.rest()
        if said != ["woken"] or late.is_alive() or first.is_alive():
            break
        b.set()
        second.join()
    t.eq([said, late.is_alive(), first.is_alive()], [["woken"], False, False], "sixty times over: woken by one that waits itself by then, and told to end")
    with ThreadPoolExecutor(2) as pool:
        got = [pool.submit(lambda k: (time.sleep(1), k)[1], k).result() for k in range(200)]
    t.eq(got, list(range(200)), "and two hundred pieces of work waited for, none taken for a wait that nobody ends")


@test("the clock: a pool's worker told to end is not at rest")
def _(t):
    from concurrent.futures import ThreadPoolExecutor
    pool = ThreadPoolExecutor(1)
    pool.submit(abs, 1).result()
    clock.rest()
    worker = next(iter(pool._threads))
    t.ok(clock._waits(worker), "with its pool open it waits for work")
    pool._shutdown = True                     # closed, and the worker has not had its turn yet
    t.ok(not clock._waits(worker), "with its pool closed it is on its way out")
    pool.shutdown()
    t.ok(not worker.is_alive(), "and it ends")


@test("what another thread prints while a request is answered is its own")
def _(t):
    import contextlib
    import io
    import sys
    door, inside, out, heard = t.door(), threading.Event(), threading.Event(), io.StringIO()
    handler = door.serve.Handler

    class Slow(handler):
        def do_GET(self):
            print("the request's")
            inside.set()
            out.wait()
            print("the request's too")
            handler.do_GET(self)

    def beside():
        inside.wait()
        print("the tool's")
        out.set()
    door.serve.Handler = Slow
    try:
        x = threading.Thread(target=beside)
        with contextlib.redirect_stdout(heard):
            x.start()
            got = door.get("/__ping")
            x.join()
            t.ok(sys.stdout is heard, "what was there before the request is there after it")
    finally:
        door.serve.Handler = handler
    t.eq([heard.getvalue(), "the request's\nthe request's too" in got.printed, "tool" in got.printed], ["the tool's\n", True, False], "each where it belongs")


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


@test("a wait for a thread that a plain lock holds is ended, and says which")
def _(t):
    held = threading.Lock()
    held.acquire()
    x = threading.Thread(target=held.acquire, name="the held one", daemon=True)
    x.start()
    was, clock.STOP = clock.STOP, 0.2
    try:
        said = raised(RuntimeError, lambda: x.join(2))
    finally:
        clock.STOP = was
        held.release()
        x.join()
    t.has(said or "", "the held one", "never at rest, and its name")


@test("a test that waits for ever is ended")
def _(t):
    import signal
    held = threading.Lock()
    held.acquire()
    signal.setitimer(signal.ITIMER_REAL, 0.1)
    t.has(raised(TimeoutError, held.acquire) or "", "for ever", "it is red, and the next one is played")


# ---------------------------------------------------------------- two computers (partner.py)
def _doc(text):
    import store
    store.create("# %s\n\nbuongiorno\n" % text)


def _docs(s):
    return sorted(json.loads(p.read_text(encoding="utf-8"))["title"] for p in (s.tree / "library").glob("**/meta.json"))


@test("two computers: paired, synced, and each with its own")
def _(t):
    import partner
    import syncid
    s = t.stand()
    _doc("One")
    desk = s.partner("Desk")
    t.eq([syncid.name(), desk.do(lambda s: __import__("syncid").name())], ["Here", "Desk"], "each is itself")
    t.eq(s.doors.post("/settings/api/devices/state", {}).json["partners"][0]["name"], "Desk", "paired: this one knows the other")
    t.eq(desk.post("/settings/api/devices/state", {}).json["partners"][0]["name"], "Here", "and the other this one")
    t.eq(desk.do(_docs), [], "nothing has gone over by itself")
    desk.sync()
    t.eq(desk.do(_docs), ["One"], "synced from there, the document is there")
    t.ok(("Desk", "Here", "sync.have") in partner.said() or partner.SAID == [], "what was asked is written down", partner.SAID)
    desk.do(lambda s: _doc("Two"))
    s.sync()
    t.eq(_docs(s), ["One", "Two"], "synced from here, theirs is here")


@test("two computers: one gone, one silent, an answer lost")
def _(t):
    import partner
    import syncpeer
    s = t.stand()
    desk = s.partner("Desk")
    pid = syncpeer.partners()[0]["id"]

    def asked():
        t0 = t.clock.now()
        try:
            syncpeer.call(pid, "sync.alive", {"session": "x"}, timeout=10)
            return "answered", round(t.clock.now() - t0)
        except (syncpeer.Unreachable, syncpeer.Refused) as e:
            return type(e).__name__, round(t.clock.now() - t0)
    t.eq(asked(), ("answered", 0), "there, it answers")
    desk.gone()
    t.eq(asked(), ("Unreachable", 0), "gone, it refuses at once")
    desk.silent()
    t.eq(asked(), ("Unreachable", 3), "silent, it costs what one address is given")
    desk.back()
    desk.loses("sync.alive", after=True)
    partner.said()
    t.eq(asked()[0], "Unreachable", "its answer lost: the caller has none")
    t.eq(partner.said(), [("Here", "Desk", "sync.alive")], "though it was asked")
    t.eq(asked(), ("answered", 0), "once, and then it answers again")


@test("two computers: who is not paired is refused, and a third is reached")
def _(t):
    import syncpeer
    s = t.stand()
    s.partner("Desk")
    other = s.partner("Other", paired=False)
    t.eq(len(syncpeer.partners()), 1, "one is paired")

    def pair_the_two(s, code, at):
        return s.doors.post("/settings/api/devices/pair-enter", {"code": code, "address": at}).json
    code = s.doors.post("/settings/api/devices/pair-start").json
    no = other.do(pair_the_two, "WRONGONE", code["addresses"][0])
    t.ok(not no.get("ok") and no.get("error"), "a wrong code pairs nobody, and says so", no)
    t.ok(other.do(pair_the_two, code["code"], code["addresses"][0]).get("ok"), "the right one does")
    t.eq(sorted(p["name"] for p in syncpeer.partners()), ["Desk", "Other"], "and both are partners")
    other.do(lambda s: [__import__("syncpeer").remove(p["id"]) for p in __import__("syncpeer").partners()])
    pid = next(p["id"] for p in syncpeer.partners() if p["name"] == "Other")
    try:
        syncpeer.call(pid, "sync.alive", {}, timeout=5)
        said = "answered"
    except syncpeer.Refused as e:
        said = str(e)
    except syncpeer.Unreachable as e:
        said = "unreachable: %s" % e
    t.ok(said != "answered", "one that has forgotten this computer does not answer it", said)


@test("two computers: a device calls and is never called")
def _(t):
    import syncpeer
    s = t.stand()
    _doc("One")
    phone = s.partner("Phone", app=True)
    try:
        syncpeer.call(syncpeer.partners()[0]["id"], "sync.alive", {}, timeout=5)
        said = "answered"
    except syncpeer.Unreachable as e:
        said = type(e).__name__
    t.eq(said, "Away", "called, it is away")
    phone.sync()
    t.eq(phone.do(lambda s: __import__("syncpeer").partners()[0]["name"]), "Here", "and it calls")


# ---------------------------------------------------------------- the models (models.py)
@test("a program that is a function: asked, answered, stopped")
def _(t):
    t.models.program("a-worker.py", lambda q: {"twice": q["n"] * 2})
    p = subprocess.Popen(["python", "a-worker.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    p.stdin.write(b'{"n": 4}\n')
    p.stdin.flush()
    t.eq(json.loads(p.stdout.readline()), {"twice": 8}, "a line in, a line out")
    t.models.stops("a-worker.py")
    p.stdin.write(b'{"n": 5}\n')
    t.eq((p.stdout.readline(), p.poll()), (b"", -11), "it stops with no word, and its code says so")
    t.eq([q for _n, q in t.models.asked], [{"n": 4}, {"n": 5}], "what it was asked is written down")
    q = subprocess.Popen(["a-worker.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    t.eq(q.communicate('{"n": 1}\n{"n": 2}\n')[0], '{"twice": 2}\n{"twice": 4}\n', "and asked all at once")
    said = raised(AssertionError, lambda: subprocess.Popen(["another.py"]))
    t.has(said or "", "another.py", "a program the test gives nothing for is a red that names it")


@test("the analyzers: what the test says they know, by Parseh's own road")
def _(t):
    import getanalysis
    t.models.analyzer({"gatti": ("gatto", "NOUN", {"Number": "Plur"})})
    udpipe = next(b for b in getanalysis.backends() if b.name == "udpipe")
    t.eq(udpipe.status("it")["usable"], True, "installed, as Parseh itself finds it")
    got = udpipe.analyze("it", "I gatti!")
    t.eq([(x.surface, x.words[0].lemma) for x in got.tokens], [("I", None), ("gatti", "gatto"), ("!", None)], "each word, known or not")
    t.eq(dict(got.tokens[1].words[0].feats), {"Number": "Plur"}, "with what it says of it")
    t.models.stops("analyzerworker.py")
    t.ok(raised(Exception, lambda: udpipe.analyze("it", "gatti")), "stopped, Parseh is told")
    t.eq(udpipe.analyze("it", "gatti").tokens[0].words[0].lemma, "gatto", "and starts it again")


@test("a translator: chosen, asked sentence by sentence or whole, and failing")
def _(t):
    import translators
    t.models.translator(lambda a, b, x: "<%s>" % x, pairs=[("it", "en")])
    t.eq(translators.can("it", "en") and translators.describe("it", "en")["provider"], "a-test", "it serves the pair")
    t.eq(translators.translate("a-test", "it", "en", ["ciao", "sì"]), ["<ciao>", "<sì>"], "and says what the test says")
    t.models.stops("a-test")
    t.ok(raised(Exception, lambda: translators.translate("a-test", "it", "en", ["ciao"])), "stopped, it fails")


@test("the writing model: weighs and writes")
def _(t):
    import glossmodel
    t.models.glossing(score=lambda _p, option: 0.0 if "cat" in option else -9.0, write=lambda _p: "the cats")
    t.eq(sorted(glossmodel.earned_jobs("it", "en")), ["divide", "order", "pick", "smooth", "write", "write_alone"], "installed, and it has earned its jobs")
    t.eq(glossmodel.pick("it", "en", "I gatti", [2, 7], [{"equivalent": "the dogs"}, {"equivalent": "the cats"}]), 1, "it chooses the likelier")
    ops = [q["op"] for n, q in t.models.asked]
    t.eq(ops, ["load", "score"], "its program loaded once, asked once")


@test("speech to text: a film, heard")
def _(t):
    import getstt
    import sttjobs
    t.models.speech([(0.0, 2.0, " uno due"), (2.5, 4.0, " tre")])
    t.eq(getstt.runtime_ready() and getstt.model_ready(getstt.DEFAULT_MODEL), True, "installed, as Parseh itself finds it")
    film = t.tmp / "film.mp4"
    film.write_bytes(b"\0" * 1000)
    job = sttjobs.start({"kind": "film", "path": str(film)}, "it", getstt.DEFAULT_MODEL, "cpu", exact=False)["job"]
    t.clock.move(1.5)
    t.eq(sttjobs.status(job)["state"], "transcribing", "a second and a half later it is at it")
    t.clock.move(10)
    got = sttjobs.status(job)
    t.eq(got["state"], "done", "and then it is done")
    t.has(sttjobs.result(job)["text"], "uno due", "with what was heard")


# ---------------------------------------------------------------- what there is to run (run.py)
for _word in ("uno", "due"):
    @test("made in a loop: %s" % _word)
    def _(t, word=_word):
        t.ok(True, word)


@test("a test made in a loop is one of those that are run")
def _(t):
    run = sys.modules["__main__"]
    names = [x["name"] for x in run.told([run.HERE / "fn" / "tools.py"])[str(run.HERE / "fn" / "tools.py")]]
    t.eq([n for n in names if n.startswith("made in a loop")], ["made in a loop: uno", "made in a loop: due"], "both are there")
    t.eq(len(names), len({*names}), "each once")


@test("a program that only speaks: its lines by the test's clock, its end, and one that never ends until it is stopped")
def _(t):
    import subprocess
    import time
    t.stand()
    ran = t.models.runs("ffmpeg", says=["frame=1", "frame=2"], takes=3, code=1)
    t0 = time.time()
    r = subprocess.run(["ffmpeg", "-i", "a.mp3"], capture_output=True, text=True, env={"A": "1"}, cwd="/")
    t.eq((r.stdout, r.returncode, round(time.time() - t0)), ("frame=1\nframe=2\n", 1, 6), "what it said, how it ended, six seconds later")
    t.eq((ran[0].words, ran[0].env, ran[0].cwd, ran[0].stopped), (["ffmpeg", "-i", "a.mp3"], {"A": "1"}, "/", False), "how it was started")
    ran = t.models.runs("latexmk", ends=False)
    p = subprocess.Popen(["latexmk", "x.tex"], stdout=subprocess.DEVNULL)
    t.eq(p.poll(), None, "it runs")
    p.terminate()
    t.eq((ran[0].returncode, ran[0].stopped), (-15, True), "and it was stopped")


@test("a site that is asked the whole question, and a fault that reaches the studio's own server")
def _(t):
    import urllib.request
    import broken
    import serve
    import web

    class Site:
        def asked(self, req):
            return web.Answer(req.full_url, req.get_header("X-a").encode())
    web.answers((r"^https://x\.org/", Site()))
    t.eq(urllib.request.urlopen(urllib.request.Request("https://x.org/1", headers={"X-a": "whole"})).read(), b"whole", "its headers too")
    t.door()
    line = [x for x in (broken.ROOT / "markdown/app/server.py").read_text(encoding="utf-8").split("\n") if x.startswith("def set_base(")][0]
    broken.put([{"file": "markdown/app/server.py", "from": line, "to": "FAULTY = 88\n\n\n" + line}])
    t.eq(serve.studio.FAULTY, 88, "what is broken in its file is broken in what serve.py asks")


@test("a file of scenes/ that cannot be read, and a shelf that cannot be made, stop only who asks for them")
def _(t):
    import scene
    R = sys.modules["__main__"]
    at = t.tmp
    (at / "scenes").mkdir()
    (at / "scenes" / "zz-half.py").write_text("from scene import scene, shelf\n@shelf('zz')\ndef _(t): pass\n@scene('zz')\ndef _(s): pass\nraise ValueError('no yeast')\n")
    (at / "scenes" / "zz-whole.py").write_text("from scene import scene\n@scene('zz/whole')\ndef _(s): pass\n")
    was, R.HERE = R.HERE, at
    try:
        R.scenes()
        t.has(scene.BROKEN["scenes/zz-half.py"], "ValueError: no yeast", "why it could not be read is kept")
        t.eq(("zz" in scene.SCENES, "zz" in scene.SHELVES, "zz/whole" in scene.SCENES), (False, False, True), "nothing of half a file, and the next one is read")
        t.eq([[x["file"] for x in R.unread(w)] for w in ([], ["zz-ha"], ["settings"])], [["scenes/zz-half.py"], ["scenes/zz-half.py"], []],
             "a red in the whole run and in one that asks for it, not in another's")
    finally:
        R.HERE = was
    scene.BROKEN["the shelf zz"] = "no flour"
    t.eq(raised(RuntimeError, lambda: scene.copied("zz", str(at), str(at / "x"))), "the shelf zz could not be made: no flour", "who asks for the shelf is told")


@test("an old suite: its line of the list, and what it says")
def _(t):
    import riding
    t.eq(riding.listed("# all of them\n\napp_settings   # why\nmobile_pages real MOBILE_PARTS=background,app\n"),
         [{"suite": "app_settings", "real": False, "env": {}, "never": None}, {"suite": "mobile_pages", "real": True, "env": {"MOBILE_PARTS": "background,app"}, "never": None}], "a name, and what it needs")
    t.ok(riding.listed(), "the list there is can be read")
    for line, why in (("no_such_suite", "there is no tests/no_such_suite.mjs"), ("app_settings alone", "alone is not a word of its lines"), ("app_settings never", "never (with no reason) is not")):
        t.has(raised(SystemExit, lambda: riding.listed(line)) or "", why, "refused, with why: " + line)     # noqa: B023 -- called at once
    # those that put the extension into a real Firefox: named, and nothing of them started (no copy of the checkout, no program)
    was, riding.first = riding.first, None
    try:
        got = riding.everything(["parseh_link"], None, None, None, None)
    finally:
        riding.first = was
    t.eq([(x["test"], x["checks"], "real Firefox" in x["notRun"][0]) for x in got["said"]], [("parseh_link", [], True), ("parseh_link_dict", [], True)], "one that no run may start is said, not started")
    out = "  ok the first\n  ok   the second\nSKIP: no dictionary here\n"
    t.eq(riding.read(out, 0, ""), ([{"name": "the first", "ok": True, "seen": None}, {"name": "the second", "ok": True, "seen": None}], ["no dictionary here"]), "its checks, and what it could not ask")
    red, _none = riding.read(out + "  FAIL the third: 3, not 4\nmore\n", 1, "")
    t.eq([c["ok"] for c in red], [True, True, False], "ended red, it is red")
    t.has(red[-1]["seen"], "FAIL the third: 3, not 4", "with the line that says why")
    t.eq(riding.read(out, 77, "")[0][-1]["ok"], True, "77 is not a red: it asked what it could")
    t.eq(riding.read("", 0, ""), ([], ["it asked nothing, and did not say why"]), "one that asks nothing is not green")
    t.eq(riding.read(out, 0, " M books/index.html\n")[0][-1], {"name": "the checkout is as it was", "ok": False, "seen": " M books/index.html\n"}, "what it changed in its checkout is a red")


@test("a function test does not know what this computer has installed")
def _(t):
    import fn
    t.eq([n for n in fn.INSTALLED if n in os.environ], [], "none of the names run.py gives the kept installs")


@test("old suites beside each other: the next begins when there is room, asked each time, and what they say comes in order")
def _(t):
    import threading

    import clock
    import fn
    import riding
    doors, begun, asked = [threading.Event() for _ in range(4)], [], []

    def play(k):
        begun.append(k)
        doors[k].wait(10)
        return "said %d" % k

    def room(running):
        asked.append(running)
        return running < 2

    def nap(_s):                                    # (no room: one of those that run ends)
        for d in doors:
            if not d.is_set():
                d.set()
                break
        clock.REAL["sleep"](.002)
    doors[3].set()
    t.eq(riding.beside([0, 1, 2, 3], play, room, nap), ["said 0", "said 1", "said 2", "said 3"], "in the order they were given")
    t.ok(max(asked) == 2 and sorted(begun) == [0, 1, 2, 3], "never a third beside two", asked)
    t.ok(all((fn.ROOT / "tests" / (x + ".mjs")).is_file() for x in riding.FIRST), "the long ones that go first are there", riding.FIRST)


@test("the rows of a suite that is gone are taken out, those of one that is there stay, and a lane's list goes in once")
def _(t):
    import rows
    at = t.tmp / "tests"
    for d in ("lib", "baseline"):
        (at / d).mkdir(parents=True)
    (at / "here.mjs").write_text("", encoding="utf-8")
    (at / "tiers_table.py").write_text("TABLE = {\n    'test_gone.py': ('gate', 'x'),\n    'test_never.py': ('gate', 'x'),\n}\n", encoding="utf-8")
    (at / "lib" / "tiers.json").write_text('{"gate": ["gone", "here"],\n "slow": {"here": 2, "gone": 3}}\n', encoding="utf-8")
    (at / "baseline" / "b.json").write_text(json.dumps({"items": [{"name": "tests/gone.mjs"}, {"name": "tests/here.mjs"}]}, indent=1), encoding="utf-8")
    drops, lane = at / "DROPPED-a0.8.8.tsv", t.tmp / "1.tsv"
    drops.write_text("suite\tcheck\twhy\tnow\na\tb\tc\td\n", encoding="utf-8")
    lane.write_text("suite\tcheck\twhy\tnow\na\tb\tother\twords\nx\ty\tz\tw\n", encoding="utf-8")
    said = []
    for _k in range(2):
        rows.rows(t.tmp, [lane], {"gone", "test_gone"}, said.append)
    t.eq((at / "tiers_table.py").read_text(encoding="utf-8"), "TABLE = {\n    'test_never.py': ('gate', 'x'),\n}\n", "the table: a name nobody ever had is left alone")
    t.eq((at / "lib" / "tiers.json").read_text(encoding="utf-8"), '{"gate": ["here"],\n "slow": {"here": 2}}\n', "the tiers, their lines as they were")
    t.eq([x["name"] for x in json.loads((at / "baseline" / "b.json").read_text(encoding="utf-8"))["items"]], ["tests/here.mjs"], "the record")
    t.eq(drops.read_text(encoding="utf-8"), "suite\tcheck\twhy\tnow\na\tb\tc\td\nx\ty\tz\tw\n", "the dropped checks")
    t.eq(said[-1], "nothing to take out or put in", "and a second time there is nothing to do")


@test("the plain modules: each of their tiers once, what is said as it ends, and what one could not be asked with why")
def _(t):
    import contextlib
    import io
    from unittest import mock

    import modules
    said, asked = [], []

    def one(name, *not_run):
        return {"file": "tests/%s.py" % name, "test": name, "kind": "E", "ms": 1, "checks": [{"name": "x", "ok": True, "seen": None}], "notRun": list(not_run)}

    def play(mine, tier, at_once, _folder, _started):
        asked.append((list(mine), tier, at_once))
        return [one("test_a", "no web"), one("test_b")] if tier == "full" else []
    with mock.patch.object(modules, "play", play), mock.patch.object(modules, "names", lambda: ["test_a", "test_b"]), contextlib.redirect_stdout(io.StringIO()):
        got = modules.everything([], str(t.tmp), 3, lambda: 0, None, lambda *x: said.extend(x))["said"]
    t.eq(asked, [(["test_a", "test_b"], "full", 3), (["test_a", "test_b"], "installed", 3), (["test_a", "test_b"], "timing", 1)], "all of them, each tier")
    t.eq([(x["test"], x["notRun"]) for x in got], [("test_a", ["no web"]), ("test_b", [])], "what it wanted is said")
    t.eq(said, got, "each is written as it ends")


def the_run():
    """tests/smart/run.py, by its file: tests/ has a run.py too."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("smart_run", os.path.join(os.path.dirname(fn.__file__), "run.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@test("the last line of a run: how many checks, how many red, how many could not be asked here")
def _(t):
    run = the_run()
    ok, bad = {"name": "x", "ok": True, "seen": None}, {"name": "y", "ok": False, "seen": 1}
    rec = {"said": [{"file": "a", "test": "a", "kind": "A", "ms": 1, "checks": [ok, ok]}, {"file": "b", "test": "b", "kind": "C", "ms": 1, "checks": [], "notRun": ["no Safari", "no model"]}], "seconds": {"all": 2}}
    said = []
    t.eq(run.tell(rec, say=said.append), 0, "no red")
    t.eq(said, ["NOT RUN HERE: b · b: no Safari", "NOT RUN HERE: b · b: no model", "green: 2 checks (2 of functions, 0 of pages, 0 of journeys), 0 red, 2 not run here; all 2.0 s"], "each named, then all counted")
    del said[:]
    run.tell({**rec, "said": rec["said"][:1]}, say=said.append, part="journeys")
    t.eq(said, ["green: journeys, 2 checks, 0 red, 0 not run here; all 2.0 s"], "a part of it the same")
    del said[:]
    t.eq(run.tell({"said": [{"file": "a", "test": "a", "kind": "A", "ms": 1, "checks": [ok, bad]}], "seconds": {}}, say=said.append), 1, "a red")
    t.has(said[-1], "RED: 2 checks (2 of functions, 0 of pages), 1 red, 0 not run here", "is counted")


@test("the kept installs' writing model is handed over where both of its parts are there")
def _(t):
    import modules
    t.eq(modules.writer(str(t.tmp)), None, "none")
    for rel, text in (("glossmodel/writing.json", '{"path": "m.gguf"}'), ("glossmodel/m.gguf", "x"), ("llm-scoring/runtime/bin/python3", "")):
        t.eq(modules.writer(str(t.tmp)), None, "not all of it: before " + rel)
        (t.tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        (t.tmp / rel).write_text(text, encoding="utf-8")
    t.eq(modules.writer(str(t.tmp)), (str(t.tmp / "glossmodel/m.gguf"), str(t.tmp / "llm-scoring/runtime/bin/python3")), "its file, from the folder its record is in, and its Python")
