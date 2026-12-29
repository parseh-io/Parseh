# SPDX-License-Identifier: GPL-3.0-or-later
"""The app mode (a0.7.1, lib/appmode.py, lib/inproc.py, docs/network.md "The app mode").

    python3 -m unittest tests/test_appmode.py

Parseh started inside an app on a device: the switch in the environment, the
launch key every request must carry, plain http on 127.0.0.1 whatever the
doors say, no certificate, no stop route, and every Python tool run in the
server's own process -- an embedded Python cannot start another one.

  * the switch and the key, as functions (off by default, a short key refused,
    the key compared whole);
  * lib/inproc.py: a script run in this process as a second Python would run
    it (argv, cwd, output, exit code, an exception), and the old subprocess
    untouched with the mode off; never `sh build.sh` in the app mode;
  * THROUGH THE REAL SERVER (tests/appmode_harness.py, the real serve.main in a
    temporary tree), started as an app starts it with config/network.json
    asking for every interface, a PATH whose only `openssl` writes down that it
    was called, and a subprocess that refuses this very Python: a page, a
    static file, an API and a POST are refused without the key and with a wrong
    one; with the key they are answered and carry the `parseh_app` cookie; the
    socket is 127.0.0.1's; openssl was never asked; the stop route is not
    there; a book's reader and the library page are built and a video's
    answer merged and checked, all in this one process;
  * the mode off: answered as before, and a stale `parseh_app` taken away;
  * the mode asked for without a key: the server does not start.
"""
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
import appmode                                                 # noqa: E402
import inproc                                                  # noqa: E402

KEY = "k" * 20 + "0123456789abcdefXYZ"                         # 39 characters
APP_ENV = {"PARSEH_APP": "android", "PARSEH_APP_KEY": KEY, "PARSEH_APP_DEVICE": "test-device-1"}
TMP_HOME = Path(os.environ.get("TMPDIR") or os.path.expanduser("~/.cache/parseh-tests-tmp"))


def app_on(**extra):
    """The app mode on for one test, as the app would set it."""
    env = dict(APP_ENV, **extra)
    patcher = mock.patch.dict(os.environ, env)
    patcher.start()
    appmode.reload()

    def undo():
        patcher.stop()
        appmode.reload()
    return undo


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def tmp_tree():
    TMP_HOME.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="appmode-", dir=str(TMP_HOME)))


# ---------------------------------------------------------------- the switch
class Switch(unittest.TestCase):
    def test_off_unless_the_app_says_so(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(appmode.reload())
            self.assertEqual((appmode.platform(), appmode.key(), appmode.device_id(), appmode.port()),
                             ("", "", "", None))
            self.assertTrue(appmode.key_ok(""), "with the mode off nothing is asked")
            self.assertEqual(appmode.problem(), "")
        appmode.reload()

    def test_on_with_its_platform_key_device_and_port(self):
        undo = app_on(PARSEH_APP_PORT="7711")
        self.addCleanup(undo)
        self.assertTrue(appmode.on())
        self.assertEqual(appmode.platform(), "android")
        self.assertEqual(appmode.key(), KEY)
        self.assertEqual(appmode.device_id(), "test-device-1")
        self.assertEqual(appmode.port(), 7711)
        self.assertEqual(appmode.problem(), "")
        self.assertEqual(appmode.cookie_header(), "parseh_app=android; Path=/; SameSite=Strict")

    def test_a_key_too_short_or_not_a_cookie_is_refused(self):
        for bad in ("", "short", "x" * 31, "x" * 30 + "; y", "x" * 40 + " "):
            undo = app_on(PARSEH_APP_KEY=bad)
            try:
                self.assertIn("PARSEH_APP_KEY", appmode.problem(), repr(bad))
            finally:
                undo()
        undo = app_on(PARSEH_APP="Android; Path=/x")
        self.addCleanup(undo)
        self.assertIn("platform", appmode.problem())

    def test_the_key_is_compared_whole(self):
        undo = app_on()
        self.addCleanup(undo)
        self.assertTrue(appmode.key_ok(KEY))
        for wrong in ("", KEY[:-1], KEY + "x", KEY.upper(), "k" * len(KEY)):
            self.assertFalse(appmode.key_ok(wrong), repr(wrong))

    def test_the_device_is_the_apps_fingerprint(self):
        import syncid
        undo = app_on()
        try:
            self.assertEqual(syncid._machine_raw(), "app:test-device-1")
            self.assertNotIn(syncid._mint_openssl, syncid._minters(), "a device has no openssl")
        finally:
            undo()
        self.assertNotEqual(syncid._machine_raw(), "app:test-device-1")
        self.assertIn(syncid._mint_openssl, syncid._minters())


# ---------------------------------------------------------------- one process
SCRIPT = '''import os, sys
print("argv", sys.argv[1:])
print("cwd", os.getcwd())
sys.stderr.write("said on stderr\\n")
if "--raise" in sys.argv:
    raise RuntimeError("the book is broken")
if "--exit" in sys.argv:
    sys.exit(int(sys.argv[-1]))
'''


class InProcess(unittest.TestCase):
    def setUp(self):
        self.dir = tmp_tree()
        self.addCleanup(shutil.rmtree, str(self.dir), True)
        self.script = self.dir / "tool.py"
        self.script.write_text(SCRIPT, encoding="utf-8")
        self.work = self.dir / "work"
        self.work.mkdir()

    def test_run_as_a_second_python_would_run_it(self):
        before = (list(sys.argv), os.getcwd(), list(sys.path), sys.stdout)
        r = inproc.run_main(str(self.script), ["a", "b"], cwd=str(self.work))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("argv ['a', 'b']", r.stdout)
        self.assertIn("cwd %s" % os.path.realpath(self.work), r.stdout.replace(str(self.work), os.path.realpath(self.work)))
        self.assertEqual(r.stderr, "said on stderr\n")
        self.assertEqual((list(sys.argv), os.getcwd(), list(sys.path)), before[:3], "all put back")

    def test_a_relative_script_is_found_from_cwd(self):
        r = inproc.run_main("tool.py", [], cwd=str(self.dir))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_exit_codes_and_exceptions(self):
        self.assertEqual(inproc.run_main(str(self.script), ["--exit", "3"]).returncode, 3)
        self.assertEqual(inproc.run_main(str(self.script), ["--exit", "0"]).returncode, 0)
        r = inproc.run_main(str(self.script), ["--raise"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("RuntimeError: the book is broken", r.stderr)

    def test_another_threads_output_is_not_captured(self):
        import io
        seen = io.StringIO()
        go, done = threading.Event(), threading.Event()
        slow = self.dir / "slow.py"
        slow.write_text("import time\nprint('mine')\ntime.sleep(0.3)\nprint('mine again')\n", encoding="utf-8")

        def other():
            go.wait()
            print("the server's own log line")
            done.set()
        with mock.patch.object(sys, "stdout", seen):
            inproc._install()
            t = threading.Thread(target=other)
            t.start()
            threading.Timer(0.1, go.set).start()
            r = inproc.run_main(str(slow))
            t.join()
        self.assertEqual(r.stdout, "mine\nmine again\n")
        self.assertIn("the server's own log line", seen.getvalue())

    def test_off_it_is_the_subprocess_it_always_was(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PARSEH_APP", None)
            appmode.reload()
            # stopping.run_ours: subprocess.run, and ended with Parseh (a0.8.8; tests/test_stopping.py)
            with mock.patch.object(inproc.stopping, "run_ours", return_value="ran") as run:
                self.assertEqual(inproc.run_python("x.py", ["--y"], cwd="/w", timeout=9, text=True), "ran")
            run.assert_called_once_with([sys.executable, "x.py", "--y"], cwd="/w",
                                        capture_output=True, timeout=9, text=True)
        appmode.reload()

    def test_on_no_second_python(self):
        # a shell with no :build process on a device with no second Python (lib/inproc.py way() "here")
        undo = app_on(PARSEH_TOOLS="here")
        self.addCleanup(undo)
        with mock.patch.object(subprocess, "Popen", side_effect=AssertionError("a second Python")):     # run too starts it
            r = inproc.run_python(str(self.script), ["--exit", "4"], timeout=1)
        self.assertEqual(r.returncode, 4)

    def test_never_sh_in_the_app_mode(self):
        import bookbuild
        import runtime
        undo = app_on()
        try:
            with mock.patch("shutil.which", lambda name, *a, **k: "/system/bin/" + name):
                cmd = bookbuild.command(str(self.work), "html")
                self.assertNotEqual(cmd[0], "sh", cmd)
                self.assertFalse(bookbuild.available("draft")[0])
                self.assertTrue(runtime._app_mode())
        finally:
            undo()
        with mock.patch("shutil.which", lambda name, *a, **k: "/bin/" + name):
            if not runtime.WIN:
                self.assertEqual(bookbuild.command(str(self.work), "html")[0], "sh", "a computer: as before")


# ---------------------------------------------------------------- the real server
class Booted(object):
    """serve.main in a temporary tree through tests/appmode_harness.py."""

    def __init__(self, env, network=None, fake_openssl=True, books=(), wait=True, second_python=False):
        self.tmp = tmp_tree()
        self.port = free_port()
        (self.tmp / "config").mkdir()
        if network is not None:
            (self.tmp / "config" / "network.json").write_text(
                json.dumps(dict(network, port=self.port)), encoding="utf-8")
        for src, rel in books:
            shutil.copytree(str(src), str(self.tmp / "root" / "books" / rel))
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        self.openssl_mark = self.tmp / "openssl-was-called"
        if fake_openssl:
            fake = bin_dir / "openssl"
            fake.write_text("#!/bin/sh\necho \"$@\" >> '%s'\nexit 1\n" % self.openssl_mark, encoding="utf-8")
            fake.chmod(0o755)
        e = {k: v for k, v in os.environ.items() if not k.startswith("PARSEH_APP")}
        e.update(env)
        e["PATH"] = str(bin_dir)                 # no openssl but the one that tells, no sh, no TeX
        if not second_python:
            # an app's embedded Python, as before build 4 of the shell: no second Python, no :build process
            e["APPTEST_NO_SECOND_PYTHON"] = "1"
        e["PYTHONDONTWRITEBYTECODE"] = "1"
        self.log = open(self.tmp / "server.log", "wb")
        self.proc = subprocess.Popen([sys.executable, str(ROOT / "tests" / "appmode_harness.py"),
                                      "serve", str(self.tmp), str(self.port)],
                                     cwd=str(ROOT), env=e, stdout=self.log, stderr=subprocess.STDOUT)
        if wait:
            self.wait_up()

    def wait_up(self, limit=60):
        end = time.time() + limit
        while time.time() < end:
            if self.proc.poll() is not None:
                raise AssertionError("the server stopped: %s" % self.said())
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.5).close()
                return
            except OSError:
                time.sleep(0.2)
        raise AssertionError("the server did not start: %s" % self.said())

    def said(self):
        self.log.flush()
        return (self.tmp / "server.log").read_text(encoding="utf-8", errors="replace")[-3000:]

    def ask(self, method, path, body=None, key=None, cookie=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        h = {"Host": "127.0.0.1:%d" % self.port}
        cookies = []
        if key is not None:
            cookies.append("parseh_app_key=" + key)
        if cookie:
            cookies.append(cookie)
        if cookies:
            h["Cookie"] = "; ".join(cookies)
        h.update(headers or {})
        data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode("utf-8"))
        if data is not None:
            h.setdefault("Content-Type", "application/json")
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        out = (r.status, r.read(), r)
        c.close()
        return out

    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.log.close()
        shutil.rmtree(str(self.tmp), ignore_errors=True)


def listening(port):
    """The local addresses a socket listens on at `port`, read from the kernel."""
    out = []
    for name in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            rows = Path(name).read_text().splitlines()[1:]
        except OSError:
            continue
        for row in rows:
            f = row.split()
            local, state = f[1], f[3]
            ip_hex, port_hex = local.rsplit(":", 1)
            if state != "0A" or int(port_hex, 16) != port:
                continue
            if len(ip_hex) == 8:
                out.append(socket.inet_ntoa(bytes.fromhex(ip_hex)[::-1]))
            else:
                out.append("v6:" + ip_hex)
    return out


FIX = ROOT / "tests" / "fixtures"
VIDEO = FIX / "videos" / "english" / "eN5wX7zA9bC"


class AppServed(unittest.TestCase):
    """The app mode, through the real server: started once for the class."""

    @classmethod
    def setUpClass(cls):
        cls.srv = Booted(APP_ENV, network={"lan": True, "vpn": True},
                         books=[(FIX / "books" / "english" / "mini-en", "english/mini-en")])

    @classmethod
    def tearDownClass(cls):
        cls.srv.stop()

    ASKS = [("GET", "/", None), ("GET", "/lib/parseh.js", None), ("GET", "/studio/static/app.css", None),
            ("GET", "/__prefs", None),
            ("POST", "/__prefs", {"by": "test", "settings": {"parseh_theme": {"v": "dark", "at": 1}}})]

    def test_no_key_no_answer(self):
        for key in (None, "", KEY[:-1], KEY + "0", "x" * len(KEY)):
            for method, path, body in self.ASKS:
                code, data, r = self.srv.ask(method, path, body, key=key)
                self.assertEqual(code, 403, (key, method, path, data[:200]))
                self.assertEqual(data.count(b"\n"), 1, "one line")
                self.assertTrue(data.startswith(b"Forbidden"), data)
                self.assertEqual(r.getheader("Content-Type"), "text/plain; charset=utf-8")
        # nothing was written: the refused POST's dark is not in the reading place.  (Not the word "sepia", as before:
        # the server's start writes parseh_theme = sepia itself, "Initial app palette", some 5 s after it boots
        # (serve.shelf_housekeeping, synclog.wait_for_page), and a run slow enough found it; and the POST it sent,
        # {"theme": "sepia"}, was not a setting the store takes, so it could never have written anything.)
        prefs = self.srv.tmp / "config" / "prefs.json"
        doc = json.loads(prefs.read_text(encoding="utf-8")) if prefs.exists() else {}
        self.assertNotEqual(doc.get("settings", {}).get("parseh_theme", {}).get("v"), "dark", doc)

    def test_the_key_opens_and_every_answer_says_app(self):
        for method, path, body in self.ASKS:
            code, data, r = self.srv.ask(method, path, body, key=KEY,
                                         headers={"Sec-Fetch-Site": "same-origin"})
            self.assertEqual(code, 200, (method, path, data[:300]))
            cookies = [v for k, v in r.getheaders() if k.lower() == "set-cookie"]
            self.assertIn("parseh_app=android; Path=/; SameSite=Strict", cookies, (path, cookies))
        # what puts it on <html data-app> before the first paint, in the head
        code, js, _ = self.srv.ask("GET", "/lib/parseh.js", key=KEY)
        self.assertIn(b"setAttribute('data-app'", js)
        self.assertLess(js.index(b"setAttribute('data-app'"), js.index(b"function modeApply"))
        code, page, _ = self.srv.ask("GET", "/exercises/", key=KEY)
        self.assertEqual(code, 200, page[:300])
        head = page[:page.index(b"</head>")]
        self.assertIn(b"parseh_app=", head)
        self.assertLess(head.index(b"setAttribute('data-app'"), head.index(b'<link rel="stylesheet"'))
        code, page, _ = self.srv.ask("GET", "/", key=KEY)
        head = page[:page.index(b"</head>")]
        self.assertIn(b"/lib/parseh.js", head, "the hub loads the script that marks it in its head")

    def test_the_host_guard_stays(self):
        code, data, _ = self.srv.ask("GET", "/", key=KEY, headers={"Host": "evil.example:%d" % self.srv.port})
        self.assertEqual(code, 421, data[:200])

    def test_only_loopback_and_plain_http(self):
        self.assertEqual(listening(self.srv.port), ["127.0.0.1"],
                         "config/network.json asks for every interface; the app mode binds 127.0.0.1")
        code, _, _ = self.srv.ask("GET", "/", key=KEY)
        self.assertEqual(code, 200, "plain http")

    def test_no_openssl_was_asked(self):
        self.srv.ask("GET", "/", key=KEY)
        time.sleep(1.0)                           # the sync identity is made on a thread of its own
        self.assertFalse(self.srv.openssl_mark.exists(),
                         self.srv.openssl_mark.read_text() if self.srv.openssl_mark.exists() else "")
        self.assertFalse((self.srv.tmp / "tls").exists() and any((self.srv.tmp / "tls").iterdir()),
                         "no certificate made")

    def test_no_stop_route_and_no_updating(self):
        for path in ("/__shutdown", "/studio/api/shutdown", "/exercises/api/shutdown",
                     "/settings/api/update/check"):
            code, data, _ = self.srv.ask("POST", path, b"", key=KEY)
            self.assertEqual(code, 404, (path, data[:200]))
        code, _, _ = self.srv.ask("GET", "/", key=KEY)
        self.assertEqual(code, 200, "still running")

    def test_no_console_announcements(self):
        said = self.srv.said()
        self.assertNotIn("serving", said)
        self.assertNotIn("Ctrl-C", said)
        self.assertNotIn("reachable from", said)

    def build(self):
        code, data, _ = self.srv.ask("POST", "/books/english/mini-en/__build", {"what": "html"}, key=KEY)
        self.assertEqual(code, 200, data[:300])
        end = time.time() + 120
        while time.time() < end:
            code, data, _ = self.srv.ask("GET", "/books/english/mini-en/__build/status", key=KEY)
            st = json.loads(data)
            if st.get("state") in ("done", "failed"):
                return st
            time.sleep(0.3)
        self.fail("the build did not end")

    def test_a_reader_and_the_library_page_built_in_this_process(self):
        st = self.build()
        self.assertEqual(st["state"], "done", st)
        reader = self.srv.tmp / "root" / "books" / "english" / "mini-en" / "reader" / "index.html"
        self.assertTrue(reader.is_file(), st)
        self.assertIn("The Clock and the Wind", reader.read_text(encoding="utf-8"))
        library = self.srv.tmp / "root" / "books" / "index.html"
        self.assertTrue(library.is_file(), st)
        self.assertIn("mini-en", library.read_text(encoding="utf-8"))
        self.assertFalse((self.srv.tmp / "second-python.log").exists(),
                         (self.srv.tmp / "second-python.log").read_text()
                         if (self.srv.tmp / "second-python.log").exists() else "")

    def test_a_videos_answer_merged_and_checked_in_this_process(self):
        parts = json.loads((VIDEO / "parts" / "01.json").read_text(encoding="utf-8"))
        answer = "```json\n%s\n```" % json.dumps(
            {"video": {"level": "beginner"},
             "captions": [{"i": i, "start": p["start"], "chunks": p["chunks"]} for i, p in enumerate(parts)]},
            ensure_ascii=False)
        body = {"url": VIDEO.name, "lang": "en", "gloss": "en",
                "transcript": (VIDEO / "transcript.txt").read_text(encoding="utf-8"), "answer": answer}
        code, data, _ = self.srv.ask("POST", "/youtube/api/add", body, key=KEY)
        self.assertEqual(code, 200, data[:600])
        self.assertIs(json.loads(data)["ok"], True, data[:600])
        made = self.srv.tmp / "root" / "youtube" / "videos" / "english" / VIDEO.name
        self.assertTrue((made / "annotations.json").is_file(), sorted(os.listdir(made)) if made.exists() else "")
        self.assertFalse((made / "parts").exists(), "merge_parts and check_annotations both passed")
        self.assertFalse((self.srv.tmp / "second-python.log").exists(),
                         (self.srv.tmp / "second-python.log").read_text()
                         if (self.srv.tmp / "second-python.log").exists() else "")


class OffServed(unittest.TestCase):
    """The mode off: a0.7.0 exactly, and a stale parseh_app taken away."""

    @classmethod
    def setUpClass(cls):
        # serve_it's own way: --http --local, as every other suite boots it
        cls.srv = Booted({"APPTEST_ARGS": "--http --local"}, network={"lan": False, "vpn": False})

    @classmethod
    def tearDownClass(cls):
        cls.srv.stop()

    def test_answered_without_a_key_and_no_app_cookie(self):
        code, data, r = self.srv.ask("GET", "/lib/parseh.js")
        self.assertEqual(code, 200)
        cookies = [v for k, v in r.getheaders() if k.lower() == "set-cookie"]
        self.assertFalse([c for c in cookies if c.startswith("parseh_app")], cookies)

    def test_a_stale_app_cookie_is_taken_away(self):
        code, data, r = self.srv.ask("GET", "/lib/parseh.js", cookie="parseh_app=android")
        self.assertEqual(code, 200)
        cookies = [v for k, v in r.getheaders() if k.lower() == "set-cookie"]
        self.assertIn("parseh_app=; Path=/; SameSite=Strict; Max-Age=0", cookies)

    def test_the_stop_route_is_there(self):
        code, data, _ = self.srv.ask("GET", "/__shutdown")
        self.assertEqual(code, 405, "a computer's stop route answers (only to a POST)")


class NoKeyNoStart(unittest.TestCase):
    def test_the_app_mode_without_a_key_does_not_start(self):
        for env in ({"PARSEH_APP": "android"}, {"PARSEH_APP": "android", "PARSEH_APP_KEY": "too-short"}):
            srv = Booted(env, wait=False)
            try:
                code = srv.proc.wait(60)
                self.assertNotEqual(code, 0)
                self.assertIn("PARSEH_APP_KEY", srv.said())
                with self.assertRaises(OSError):
                    socket.create_connection(("127.0.0.1", srv.port), timeout=0.5).close()
            finally:
                srv.stop()


if __name__ == "__main__":
    unittest.main()
