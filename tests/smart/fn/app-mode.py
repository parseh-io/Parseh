# SPDX-License-Identifier: GPL-3.0-or-later
"""THE APP MODE, ASKED OF THE SERVER (lib/appmode.py, lib/inproc.py, lib/appframe.py; docs/network.md "The app mode",
docs/app.md): the switch and the launch key, what each answer carries, what a device does not run, where a page typed by
hand leads.  The pages themselves: tests/app_launch.mjs and its neighbours."""
import json
import os
import sys
import threading
import time
from unittest import mock

import door
import fn
from fn import test
from scene import LOADED

A = LOADED["app"]

HOST = "127.0.0.1:%d" % door.PORT


def env(**more):
    """The app mode as an app sets it, and nothing else of it."""
    import appmode
    door.paths()
    for k in [k for k in os.environ if k.startswith("PARSEH_APP")]:
        del os.environ[k]
    os.environ.update(more)
    appmode.reload()
    return appmode


APP = dict(PARSEH_APP="android", PARSEH_APP_KEY=door.KEY, PARSEH_APP_DEVICE="a-device")


@test("the switch and the key")
def _(t):
    m = env()
    t.eq([m.on(), m.platform(), m.key(), m.device_id(), m.port(), m.key_ok(""), m.problem()], [False, "", "", "", None, True, ""],
         "off unless the app says so, and then nothing is asked")
    m = env(PARSEH_APP_PORT="7711", **APP)
    t.eq([m.on(), m.platform(), m.key(), m.device_id(), m.port(), m.problem(), m.cookie_header()],
         [True, "android", door.KEY, "a-device", 7711, "", "parseh_app=android; Path=/; SameSite=Strict"], "on, with its platform, key, device and port")
    k = door.KEY
    t.eq([x for x in (k, "", k[:-1], k + "x", k.upper(), "k" * len(k)) if m.key_ok(x)], [k], "the key is compared whole")
    for bad in ("", "short", "x" * 31, "x" * 30 + "; y", "x" * 40 + " "):
        t.has(env(**dict(APP, PARSEH_APP_KEY=bad)).problem(), "PARSEH_APP_KEY", "a key that is too short or no cookie is refused: %r" % bad)
    t.has(env(**dict(APP, PARSEH_APP="Android; Path=/x")).problem(), "platform", "and so is a platform that is no word")


@test("who the device is")
def _(t):
    import syncid
    env(**APP)
    t.eq([syncid._machine_raw(), syncid._mint_openssl in syncid._minters()], ["app:a-device", False], "a device is what the app says it is, and is never asked for openssl")
    env()
    t.eq([syncid._machine_raw() == "app:a-device", syncid._mint_openssl in syncid._minters()], [False, True], "a computer is itself, and has it")


SCRIPT = '''import os, sys
print("argv", sys.argv[1:])
print("cwd", os.getcwd())
sys.stderr.write("said on stderr\\n")
if "--raise" in sys.argv:
    raise RuntimeError("the book is broken")
if "--exit" in sys.argv:
    sys.exit(int(sys.argv[-1]))
'''


@test("a tool run in the server's own process")
def _(t):
    env()
    import inproc
    tool, work = t.tmp / "tool.py", t.tmp / "work"
    tool.write_text(SCRIPT, encoding="utf-8")
    work.mkdir()
    before = list(sys.argv), os.getcwd(), list(sys.path)
    r = inproc.run_main(str(tool), ["a", "b"], cwd=str(work))
    t.eq([r.returncode, r.stdout, r.stderr], [0, "argv ['a', 'b']\ncwd %s\n" % os.path.realpath(work), "said on stderr\n"], "it runs as a second Python would run it")
    t.eq([list(sys.argv), os.getcwd(), list(sys.path)], list(before), "and what it changed is put back")
    t.eq(inproc.run_main("tool.py", [], cwd=str(t.tmp)).returncode, 0, "a script named from its own folder is found")
    t.eq([inproc.run_main(str(tool), ["--exit", n]).returncode for n in ("3", "0")], [3, 0], "its exit code is given")
    r = inproc.run_main(str(tool), ["--raise"])
    t.eq([r.returncode, "RuntimeError: the book is broken" in r.stderr], [1, True], "and what it raised is said, not raised")


@test("a tool's words are its own, another thread's are not")
def _(t):
    env()
    import io
    import inproc
    slow, seen, go = t.tmp / "slow.py", io.StringIO(), threading.Event()
    slow.write_text("import threading, time\nprint('mine')\nthreading.go.set()\ntime.sleep(1)\nprint('mine again')\n", encoding="utf-8")
    threading.go = go

    def other():
        go.wait()
        print("the server's own line")
    with mock.patch.object(sys, "stdout", seen):
        inproc._install()
        th = threading.Thread(target=other)
        th.start()
        r = inproc.run_main(str(slow))
        th.join()
    del threading.go
    t.eq([r.stdout, "the server's own line" in seen.getvalue()], ["mine\nmine again\n", True], "each says its own")


@test("which programs a device starts")
def _(t):
    env()
    import bookbuild
    import inproc
    import runtime
    tool = t.tmp / "tool.py"
    tool.write_text(SCRIPT, encoding="utf-8")
    t.eq(inproc.way(), "process", "a computer runs a tool in a second Python")
    env(PARSEH_TOOLS="here", **APP)
    # (the guard refuses a program started here: a second Python would be this test's red)
    t.eq(inproc.run_python(str(tool), ["--exit", "4"], timeout=1).returncode, 4, "a device that has no second Python runs it in this one")
    env(**APP)
    with mock.patch("shutil.which", lambda name, *a, **k: "/system/bin/" + name):
        t.eq([bookbuild.command(str(t.tmp), "html")[0] == "sh", bookbuild.available("draft")[0], runtime._app_mode()], [False, False, True], "a device builds with no shell, and offers no draft PDF")
    env()
    if not runtime.WIN:
        with mock.patch("shutil.which", lambda name, *a, **k: "/bin/" + name):
            t.eq(bookbuild.command(str(t.tmp), "html")[0], "sh", "a computer builds with its shell")
    del os.environ["PARSEH_TOOLS"]


ASKS = [("GET", "/", None), ("GET", "/lib/parseh.js", None), ("GET", "/studio/static/app.css", None), ("GET", "/__prefs", None),
        ("POST", "/__prefs", {"by": "test", "settings": {"parseh_theme": {"v": "dark", "at": 1}}})]


@test("no key, no answer")
def _(t):
    d = A.door(t, app=True)
    said = []
    for key in (None, "", door.KEY[:-1], door.KEY + "0", "x" * len(door.KEY)):
        for method, path, body in ASKS:
            r = d.ask(method, path, body, headers={"Cookie": "a=b" if key is None else "parseh_app_key=" + key})
            if [r.status, r.body.count(b"\n"), r.body.startswith(b"Forbidden"), r.headers["content-type"]] != [403, 1, True, "text/plain; charset=utf-8"]:
                said.append([key, method, path, r.status])
    t.eq(said, [], "a page, a script, a style, an API and a write are refused in one line, without the key and with a wrong one")
    t.lacks(json.dumps(d.get("/__prefs").json), '"dark"', "and the write refused wrote nothing")


@test("what the app's pages are made of")
def _(t):
    d = A.door(t, app=True)
    t.has(d.get("/m/__kit/").text, "/lib/devkit.js", "the page of samples is there, with the kit")
    for path in ("/lib/devkit.js", "/lib/devkit.css", "/lib/appbar.js", "/lib/appbar.css", "/lib/appsettings.js", "/lib/appsettings.css", "/lib/appshelf.js", "/lib/appshelf.css"):
        t.eq(d.get(path).status, 200, "the app is given " + path)


@test("with the key every answer says it is the app's")
def _(t):
    d = A.door(t, app=True)
    for method, path, body in ASKS:
        r = d.ask(method, path, body)
        t.eq([r.status, "parseh_app=android; Path=/; SameSite=Strict" in r.cookies], [200, True], "%s %s is answered, and says so" % (method, path))
    t.eq(d.get("/", headers={"Host": "evil.example:%d" % door.PORT}).status, 421, "asked by another name it answers nothing")
    for path in ("/__shutdown", "/studio/api/shutdown", "/exercises/api/shutdown", "/settings/api/update/check"):
        t.eq(d.post(path).status, 404, "a page cannot stop or update the app: " + path)


@test("a computer, the app mode off")
def _(t):
    d = A.door(t)
    t.eq([c for c in d.get("/lib/parseh.js").cookies if c.startswith("parseh_app")], [], "it is answered with no key, and nothing says app")
    t.has(d.get("/lib/parseh.js", cookies={"parseh_app": "android"}).cookies, "parseh_app=; Path=/; SameSite=Strict; Max-Age=0", "what an app left in the browser is taken away")
    t.eq(d.get("/__shutdown").status, 405, "its stop button's route is there, for a press")
    for path in ("/__drafts/kit:x", "/__answers/", "/m/settings/", "/m/settings/devices/", "/m/settings/api/summary", "/m/__kit/"):
        t.eq(d.get(path).status, 404, "what only the app has is not there: " + path)
    t.eq([d.put("/__drafts/kit:x", {"value": 1}).status, d.delete("/__drafts/kit:x").status, (t.tmp / "config" / "drafts.json").exists()], [404, 404, False], "and nothing is written")
    t.eq(d.post("/__answers/incoming?name=a.json", {}).status, 404, "nor an answer taken in")
    t.lacks(d.get("/").text, "/m/settings/", "the hub has no door to the app's Settings")


@test("a page typed by hand, in the app")
def _(t):
    d = A.door(t, app=True)
    page = {"Sec-Fetch-Dest": "document"}
    to = {"/books/": "/m/books/", "/books/index.html": "/m/books/", "/youtube/": "/m/videos/", "/youtube/c/a-channel/": "/m/videos/a-channel/",
          "/m/install/": "/", "/m/kept/": "/", "/m/offline/": "/"}
    for path, want in to.items():
        r = d.get(path, headers=page)
        t.eq([r.status in (302, 303, 307), r.headers.get("location")], [True, want], "%s leads to %s" % (path, want))
    for path in ("/settings/", "/settings/devices/", "/youtube/add/", "/books/italian/no-such-book/"):
        r = d.get(path, headers=page)
        t.eq([r.status, "Not on this device" in r.text], [404, True], "a computer's page is said not to be on this device: " + path)
    t.eq(d.get("/settings/", headers={"Sec-Fetch-Dest": "empty"}).status, 200, "a script of the pages' own that asks one is answered")
    for path in ("/sw.js", "/manifest.webmanifest"):
        t.eq(d.get(path).status, 404, "no page of the app is kept for later: " + path)


@test("the far end has a name")
def _(t):
    A.door(t, app=True)
    import appframe
    import syncpeer

    def paired(partners):
        with open(syncpeer.store(), "w", encoding="utf-8") as f:
            json.dump({"format": syncpeer.FORMAT, "partners": partners}, f)
    t.eq([appframe.partner(), appframe.offline(), appframe.cookie_headers()[0].startswith("parseh_app_far=;")], ["", "no paired computer can be reached", True], "with no computer paired, none is named")
    t.eq(["does not have" in appframe.elsewhere("pdf"), "computer" in appframe.elsewhere("pdf")], [True, False], "and what the device cannot do is said of the device")
    paired({"p1": {"name": "Maya’s desk"}, "p2": {"name": "A tablet", "device": {"calls_only": True}}})
    t.eq([appframe.partner(), appframe.elsewhere("pdf"), appframe.cookie_headers()],
         ["Maya’s desk", "made on Maya’s desk", ["parseh_app_far=Maya%E2%80%99s%20desk; Path=/; SameSite=Strict"]], "one computer is named, and another device that only calls is none")
    paired({"p1": {"name": "One"}, "p3": {"name": "Two"}})
    t.eq(appframe.partner(), "a paired computer", "two are not told apart")


@test("a device is found by nobody, and takes no job")
def _(t):
    d = A.door(t, app=True)
    import syncjobs
    import syncpeer
    S, asked = d.serve, []
    import syncid
    os.makedirs(os.path.dirname(syncid.paths()["cert"]), exist_ok=True)
    with open(syncid.paths()["cert"], "w", encoding="ascii") as f:             # (the app's own wheel makes it; here there is none)
        f.write("a certificate")
    t.eq([S.cert_names(), S.addresses(), S._sync_where()["names"]], [(["localhost"], ["127.0.0.1"]), [("localhost", "this machine")], []], "it knows itself by no name another computer could use")
    was, syncpeer.WHERE = syncpeer.WHERE, lambda: asked.append("where") or {"port": 1, "names": ["somewhere"]}
    me = syncpeer._me()
    t.eq([me["names"], me["port"], asked], [[], 0, []], "pairing says no place where it could be found")
    env()
    t.eq([syncpeer._me()["names"], asked], [["somewhere"], ["where"]], "a computer says where it is")
    syncpeer.WHERE = was
    syncjobs.set_switches(send=True, accept=True)
    t.eq(syncjobs.switches(), {"send": True, "accept": True}, "a computer keeps its choice to take jobs")
    env(**APP)
    t.eq(syncjobs.switches(), {"send": True, "accept": False}, "a device takes none, whatever was stored")
    syncjobs.set_switches(accept=True)
    t.eq([syncjobs.switches()["accept"], syncjobs.capabilities()["accepts"]], [False, False], "turned on it does not hear, and the others are told so")
    env()
    t.eq(syncjobs.switches()["accept"], True, "the stored choice was left alone")


@test("a video's answer, merged and checked in this one process")
def _(t):
    d = A.door(t, app=True)
    v = fn.ROOT / "tests/fixtures/videos/english/eN5wX7zA9bC"
    parts = json.loads((v / "parts" / "01.json").read_text(encoding="utf-8"))
    answer = "```json\n%s\n```" % json.dumps({"video": {"level": "beginner"}, "captions": [{"i": i, "start": p["start"], "chunks": p["chunks"]} for i, p in enumerate(parts)]}, ensure_ascii=False)
    with mock.patch.dict(os.environ, {"PARSEH_TOOLS": "here"}):     # (the guard refuses a second Python: this test's red)
        r = d.post("/youtube/api/add", {"url": v.name, "lang": "en", "gloss": "en", "transcript": (v / "transcript.txt").read_text(encoding="utf-8"), "answer": answer})
    made = t.tmp / "root" / "youtube" / "videos" / "english" / v.name
    t.eq([r.status, r.json.get("ok"), (made / "annotations.json").is_file(), (made / "parts").exists()], [200, True, True, False], "the video is there, whole")
