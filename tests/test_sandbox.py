# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SANDBOX (a0.8.7, the tests reworked, P1; tests/sandbox.py, tests/sandboxsite/sitecustomize.py).

Every place the product keeps a person's things or an installed part -- a module constant whose path is inside the
checkout and is not the toolbox's own code (git tracks nothing there but a .gitkeep or a README) -- is pointed at a
temporary root, in the test's process and in every Python it starts.  Nothing is listed by hand but the three
toolbox assets that are fetched, not kept by a person.  Each check that imports the product does it in a child
process, so this module leaves its own process as it found it.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
import sandbox  # noqa: E402


class Classify(unittest.TestCase):
    def setUp(self):
        self.known = sandbox.tracked()

    def test_a_person_s_things_and_installed_parts_are_data(self):
        for rel in ("config/prefs.json", "config/sync", "books", "youtube/videos", "markdown/library", "exercises",
                    "words", "dict", "corpus", "mt/engine", "analysis", "sentmodel", "lexicon", "glossmodel", ".tls",
                    "books/index.html"):
            self.assertEqual(sandbox.classify(rel, self.known), "data", rel)

    def test_the_toolbox_s_code_and_its_fetched_assets_are_not(self):
        for rel in ("lib", "lib/languages.json", "lib/lang", "docs/lang", "markdown/exlex/starters", "tests/fixtures",
                    "LICENSE"):
            self.assertEqual(sandbox.classify(rel, self.known), "code", rel)
        for rel in (".runtime/env", "llm-scoring/runtime/bin/python", "markdown/exlex/assets/fonts"):
            self.assertEqual(sandbox.classify(rel, self.known), "asset", rel)

    def test_the_assets_each_say_why(self):
        for rel, why in sandbox.ASSETS.items():
            self.assertGreater(len(why), 20, rel)

    def test_a_path_is_moved_under_the_root_keeping_its_type(self):
        sb = Path("/x/sandbox")
        self.assertEqual(sandbox.repoint(str(ROOT / "config" / "prefs.json"), sb, self.known),
                         str(sb / "config" / "prefs.json"))
        self.assertEqual(sandbox.repoint(ROOT / "dict", sb, self.known), sb / "dict")
        self.assertIs(sandbox.repoint(str(ROOT / "lib"), sb, self.known), None)
        self.assertIs(sandbox.repoint(str(ROOT), sb, self.known), None)
        self.assertIs(sandbox.repoint("/etc/passwd", sb, self.known), None)


def child(code, sb, cwd=None, extra=None, timeout=300):
    """Run `code` in a fresh Python under the sandbox `sb` (None: under none) -> its JSON answer (the last line it
    prints)."""
    env = dict(os.environ, **(extra or {}))
    env = sb.env(env) if sb else {k: v for k, v in env.items() if not k.startswith("PARSEH_SANDBOX")}
    r = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], cwd=str(cwd or ROOT), env=env,
                       capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise AssertionError("the child failed:\n" + r.stdout + r.stderr)
    return json.loads(r.stdout.strip().splitlines()[-1])


class NothingOutside(unittest.TestCase):
    """In every process of a sandbox a socket connects to this computer only and no pip starts; each refusal is said
    to the code that tried and written where the runner reads it (tests/sandbox.py, after test_settings_risk in a full
    tree installed the speech program from the network)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sandbox-test-", dir=os.environ.get("TMPDIR")))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.sb = sandbox.make(self.tmp / "root")

    def test_a_connection_outside_the_computer_is_refused_in_words_and_written_down(self):
        got = child("""
            import json, socket, threading
            out = {}
            s = socket.socket()
            try:
                s.connect(("192.0.2.1", 9))           # TEST-NET-1: outside, and never answered
                out["outside"] = "connected"
            except OSError as e:
                out["outside"] = str(e)
            out["outside_ex"] = socket.socket().connect_ex(("198.51.100.7", 80))
            srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
            c = socket.create_connection(srv.getsockname(), timeout=5)
            out["loopback"] = "ok"; c.close(); srv.close()
            import urllib.request
            try:
                urllib.request.urlopen("http://203.0.113.5/x", timeout=5)
            except OSError as e:
                out["urlopen"] = str(e)
            print(json.dumps(out))
        """, self.sb)
        self.assertIn("The test sandbox refuses this: a connection to 192.0.2.1:9, outside this computer", got["outside"])
        self.assertEqual(got["outside_ex"], 101)
        self.assertEqual(got["loopback"], "ok", "this computer is always reachable")
        self.assertIn("203.0.113.5:80", got["urlopen"])
        said = sandbox.reached(self.sb.root)
        self.assertEqual(len(said), 3, said)
        self.assertTrue(all("outside this computer" in x for x in said), said)

    def test_pip_that_may_fetch_is_not_started_and_another_program_is(self):
        got = child("""
            import json, subprocess, sys
            sys.path.insert(0, "lib")
            import getstt
            out = {}
            for name, argv in (("m", [sys.executable, "-m", "pip", "--version"]), ("prog", ["pip3", "install", "x"]),
                               ("shell", "pip install x"), ("speech", getstt.pip_command("/nowhere")),
                               ("ensure", [sys.executable, "-m", "ensurepip", "--version"]),
                               ("noindex", [sys.executable, "-m", "pip", "--no-index", "--version"])):
                try:
                    subprocess.run(argv, capture_output=True, shell=isinstance(argv, str))
                    out[name] = "started"
                except OSError as e:
                    out[name] = str(e)
            out["other"] = subprocess.run([sys.executable, "-c", "print('fine')"], capture_output=True,
                                          text=True).stdout.strip()
            print(json.dumps(out))
        """, self.sb)
        for name in ("m", "prog", "shell", "speech"):
            self.assertIn("The test sandbox refuses this: starting", got[name], name)
        # ensurepip installs the pip Python carries, and --no-index reads only the files it is given: neither fetches
        # (the sentence model's installer makes its environment so, test_sentmodel, from a made-up local download)
        self.assertEqual(got["ensure"], "started")
        self.assertEqual(got["noindex"], "started")
        self.assertEqual(got["other"], "fine", "a program that is not pip runs (tests/test_download's fake pip is one)")
        self.assertEqual(len(sandbox.reached(self.sb.root)), 4)

    def test_a_datagram_socket_connects_anywhere_and_sends_to_this_computer_only(self):
        got = child("""
            import json, socket
            out = {}
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.connect(("192.0.2.1", 9))             # sends nothing: how a test learns its own address
                out["connected"] = "yes"
            except OSError as e:                        # a computer with no route out says so itself
                out["connected"] = str(e)
            calls = [("sendto", lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(
                         b"x", ("198.51.100.7", 53))),
                     ("sendmsg", lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendmsg(
                         [b"x"], [], 0, ("203.0.113.9", 53)))]
            if out["connected"] == "yes":
                calls += [("send", lambda: s.send(b"x")), ("sendall", lambda: s.sendall(b"x")),
                          ("sendmsg_connected", lambda: s.sendmsg([b"x"]))]
            for name, call in calls:
                try:
                    call()
                    out[name] = "sent"
                except OSError as e:
                    out[name] = str(e)
            here = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); here.bind(("127.0.0.1", 0))
            socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b"hi", here.getsockname())
            out["loopback"] = here.recv(10).decode()
            print(json.dumps(out))
        """, self.sb)
        self.assertNotIn("refuses", got["connected"], "a datagram socket's connect is let through")
        self.assertIn("sendto", got, "a sendto to a documentation address is always tried")
        sent = [n for n in ("sendto", "sendmsg", "send", "sendall", "sendmsg_connected") if n in got]
        for name in sent:
            self.assertIn("The test sandbox refuses this: a datagram to", got[name], name)
        self.assertEqual(got["loopback"], "hi")
        self.assertEqual(len(sandbox.reached(self.sb.root)), len(sent))

    def test_an_address_of_one_of_this_computers_interfaces_is_this_computer(self):
        # the sync calls its own server at the addresses serve.py addresses() finds (a docker bridge, a tailnet
        # address): they are this computer's, read from its interfaces, and another address of the same network is not
        import unittest.mock
        was = list(sandbox._OWN)
        sandbox._OWN[:] = []
        self.addCleanup(lambda: sandbox._OWN.__setitem__(slice(None), was))
        said = subprocess.CompletedProcess(["hostname", "-I"], 0, stdout="10.169.253.54 172.18.0.1 100.86.243.109 \n")
        with unittest.mock.patch("subprocess.run", return_value=said):
            for ip in ("172.18.0.1", "100.86.243.109", "10.169.253.54", "127.0.0.1", "::1"):
                self.assertTrue(sandbox._local_host(ip), ip)
            for ip in ("172.18.0.2", "100.86.243.110", "192.0.2.1"):
                self.assertFalse(sandbox._local_host(ip), ip)

    def test_a_child_of_the_child_is_guarded_and_writes_to_the_same_place(self):
        got = child("""
            import json, subprocess, sys
            code = "import socket\\ntry:\\n    socket.socket().connect(('192.0.2.2', 9))\\nexcept OSError as e:\\n    print(e)"
            print(json.dumps(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout))
        """, self.sb)
        self.assertIn("refuses", got)
        self.assertEqual(len(sandbox.reached(self.sb.root)), 1)

    def test_without_a_sandbox_nothing_is_refused(self):
        # a plain run (no runner) keeps its own ways: the guard is the sandbox's
        got = child("""
            import json, subprocess, sys
            print(json.dumps(subprocess.run([sys.executable, "-m", "pip", "--version"], capture_output=True,
                                            text=True).returncode))
        """, None)
        self.assertIsInstance(got, int)


class Place(unittest.TestCase):
    """sandbox.place(rel): where a test finds a data place -- the sandbox's under one, the checkout's in a plain run --
    so that a migrated test still runs plainly (P5)."""

    def test_plain_it_is_the_checkout_s_and_in_a_sandbox_the_sandbox_s(self):
        plain = child("""
            import json, sys
            sys.path.insert(0, %r)
            import sandbox
            print(json.dumps([str(sandbox.place("config/languages.json")), str(sandbox.place("lib/languages.py"))]))
        """ % str(HERE), None)
        self.assertEqual(plain, [str(ROOT / "config" / "languages.json"), str(ROOT / "lib" / "languages.py")])
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as td:
            sb = sandbox.make(Path(td) / "root")
            got = child("""
                import json, sys
                sys.path.insert(0, %r)
                import sandbox
                print(json.dumps([str(sandbox.place("config/languages.json")), str(sandbox.place("lib/languages.py"))]))
            """ % str(HERE), sb)
            self.assertEqual(got, [str(sb.root / "config" / "languages.json"), str(ROOT / "lib" / "languages.py")],
                             "code stays where it is")


class InAChild(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sandbox-test-", dir=os.environ.get("TMPDIR")))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.sb = sandbox.make(self.tmp / "root")

    def test_the_stores_and_folders_a_module_keeps_are_pointed_when_it_is_imported(self):
        got = child("""
            import json, sys
            sys.path[:0] = [%r + "/lib", %r + "/youtube/lib"]
            import prefs, network, lookup, books, wordstore, syncunits, getmt, corpus
            print(json.dumps({"prefs": prefs.STORE, "network": network.STORE, "dict": lookup.DICT_DIR,
                              "books": books.BOOKS_DIR, "words": wordstore.WORDS_DIR, "mt": getmt.MT_DIR,
                              "engine": getmt.ENGINE_DIR, "corpus": corpus.CORPUS_DIR,
                              "shelves": sorted(syncunits.SHELVES.values()), "lib": books.ROOT}))
        """ % (str(ROOT), str(ROOT)), self.sb)
        root = str(self.sb.root)
        self.assertEqual(got["prefs"], os.path.join(root, "config", "prefs.json"))
        self.assertEqual(got["network"], os.path.join(root, "config", "network.json"))
        self.assertEqual(got["dict"], os.path.join(root, "dict"))
        self.assertEqual(got["books"], os.path.join(root, "books"))
        self.assertEqual(got["words"], os.path.join(root, "words"))
        self.assertEqual(got["engine"], os.path.join(root, "mt", "engine"))
        self.assertEqual(got["corpus"], os.path.join(root, "corpus"))
        self.assertTrue(all(s.startswith(root + os.sep) for s in got["shelves"]), got["shelves"])
        self.assertEqual(got["lib"], str(ROOT), "the checkout's root itself is not a place: code is found by it")

    def test_a_module_put_off_stays_put_off(self):
        # phase 2a: test_responsive's import budget went red in the sandbox only -- reading the globals of serve to
        # repoint them asked each lazy module its __class__ (isinstance does), and that ran it
        got = child("""
            import json, sys
            sys.path.insert(0, %r)
            import serve, lazymod
            print(json.dumps({"decks": lazymod.pending(sys.modules["decks"]), "store": lazymod.pending(serve.store)}))
        """ % str(ROOT), self.sb)
        self.assertEqual(got, {"decks": True, "store": True})

    def test_no_place_of_any_module_is_left_in_the_checkout(self):
        """Every module of the product imported, every module-level path read: none of them is a person's or an
        installed part's place inside the checkout.  The list is found, not kept: a store added next year is
        pointed the day it is added, or this says which."""
        got = child("""
            import contextlib, glob, importlib, io, json, os, pathlib, sys
            root = %r
            dirs = ["lib", "youtube/lib", "markdown/app", "markdown/exlex"]
            sys.path[:0] = [os.path.join(root, d) for d in dirs] + [root]
            import sandbox
            known = sandbox.tracked()
            left, failed = [], []
            # a file another module RUNS in its own namespace (exec(compile(<that file>)), as glossing.py runs
            # lib/glossspan.py, "THE SEAM") is not a module: its names are that module's, read with it; found by
            # reading the few lines before each exec(compile(
            import re
            run_in = set()
            for d in dirs:
                for p in glob.glob(os.path.join(root, d, "*.py")):
                    lines = open(p, encoding="utf-8").read().splitlines()
                    for i, ln in enumerate(lines):
                        if "exec(compile(" in ln:
                            for back in lines[max(0, i - 5):i + 1]:
                                run_in.update(re.findall(r'"([A-Za-z_][A-Za-z0-9_]*)\\.py"', back))
            for d in dirs:
                for p in sorted(glob.glob(os.path.join(root, d, "*.py"))):
                    name = os.path.basename(p)[:-3]
                    if name in run_in:
                        continue
                    try:
                        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                            m = importlib.import_module(name)
                    except BaseException as e:
                        failed.append("%%s: %%s" %% (name, type(e).__name__))
                        continue
                    for k, v in list(vars(m).items()):
                        for x in sandbox.paths_in(v):
                            if not os.path.isabs(str(x)):
                                continue
                            s = os.path.normpath(str(x))
                            if s.startswith(root + os.sep) and \\
                                    sandbox.classify(os.path.relpath(s, root), known) == "data":
                                left.append("%%s.%%s = %%s" %% (name, k, os.path.relpath(s, root)))
            print(json.dumps({"left": sorted(set(left)), "failed": failed}))
        """ % str(ROOT), self.sb, extra={"PYTHONPATH": str(HERE)})
        self.assertEqual(got["failed"], [])
        self.assertEqual(got["left"], [])

    def test_a_python_the_test_starts_is_in_the_same_sandbox(self):
        got = child("""
            import json, os, subprocess, sys
            out = subprocess.run([sys.executable, "-c",
                                  "import sys; sys.path.insert(0, 'lib'); import prefs; print(prefs.STORE)"],
                                 capture_output=True, text=True, cwd=%r).stdout.strip()
            print(json.dumps({"grandchild": out, "sandbox": os.environ["PARSEH_SANDBOX"]}))
        """ % str(ROOT), self.sb)
        self.assertEqual(got["grandchild"], os.path.join(got["sandbox"], "config", "prefs.json"))

    def test_the_shelf_page_is_written_in_the_sandbox_never_the_checkout(self):
        page = ROOT / "books" / "index.html"
        was = page.read_bytes() if page.exists() else None
        # make_index also writes lib/langs.css, by a path it makes inside languages.write_css, which no sandbox
        # reaches (the guard caught it, 2026-12-23): that one write is stubbed here, as the subject is the shelf page
        run = ("import runpy, sys; sys.path.insert(0, 'lib'); import languages; "
               "languages.write_css = lambda path=None: path; "
               "sys.argv = ['lib/make_index.py']; runpy.run_path('lib/make_index.py', run_name='__main__')")
        r = subprocess.run([sys.executable, "-c", run], cwd=str(ROOT),
                           env=self.sb.env(dict(os.environ)), capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.sb.root / "books" / "index.html").is_file())
        self.assertEqual(page.read_bytes() if page.exists() else None, was)

    def test_the_folders_a_fresh_checkout_has_are_there_and_empty(self):
        for rel in ("books", "books/persian", "youtube/videos", "dict", "config", "exercises", "markdown/library",
                    "markdown/library/english"):
            self.assertTrue((self.sb.root / rel).is_dir(), rel)
            files = [os.path.join(d, f) for d, _, fs in os.walk(self.sb.root / rel) for f in fs]
            self.assertEqual(files, [], rel)

    def test_python_writes_no_cache_into_the_checkout(self):
        env = self.sb.env(dict(os.environ))
        self.assertTrue(env["PYTHONPYCACHEPREFIX"].startswith(str(self.sb.root)))
        self.assertTrue(env["TMPDIR"].startswith(str(self.sb.root)))

    def test_a_harness_s_own_shelf_is_not_overridden(self):
        # phase 2a: the sandbox set PARSEH_BOOKS_DIR, which make_index.shelf_dir() puts before a harness's own tree:
        # every test that writes the page of a shelf of its own (test_book_build, test_no_terminal, test_appmode,
        # test_responsive, smoke.py) found it written in the sandbox's books/ instead.  The hook points books.BOOKS_DIR
        # already, and serve.py hands its own to each make_index it starts.
        env = self.sb.env({k: v for k, v in os.environ.items() if k != "PARSEH_BOOKS_DIR"})
        self.assertNotIn("PARSEH_BOOKS_DIR", env)

    def test_the_site_file_hands_on_to_the_one_it_hides(self):
        other = self.tmp / "other-site"
        other.mkdir()
        mark = self.tmp / "other-ran"
        (other / "sitecustomize.py").write_text("open(%r, 'w').write('yes')\n" % str(mark), encoding="utf-8")
        got = child("""
            import json, os
            print(json.dumps({"sb": os.environ["PARSEH_SANDBOX"]}))
        """, self.sb, extra={"PYTHONPATH": str(other)})
        self.assertTrue(got["sb"])
        self.assertEqual(mark.read_text(encoding="utf-8"), "yes")

    def test_ensure_points_what_was_imported_before_it(self):
        got = child("""
            import json, os, sys
            sys.path[:0] = [%r + "/lib", %r + "/tests"]
            import prefs
            before = prefs.STORE
            import sandbox
            sb = sandbox.ensure()
            import lookup
            print(json.dumps({"before": before, "after": prefs.STORE, "dict": lookup.DICT_DIR, "root": str(sb.root),
                              "env": os.environ["PARSEH_SANDBOX"], "under": str(sb.root).startswith(os.environ["TMPDIR"])}))
        """ % (str(ROOT), str(ROOT)), None, extra={"TMPDIR": str(self.tmp)})
        self.assertTrue(got["under"], "made in the temporary folder")
        self.assertFalse(os.path.exists(got["root"]), "and removed when the process ends")
        self.assertEqual(got["before"], str(ROOT / "config" / "prefs.json"))
        self.assertEqual(got["after"], os.path.join(got["root"], "config", "prefs.json"))
        self.assertEqual(got["dict"], os.path.join(got["root"], "dict"))
        self.assertEqual(got["env"], got["root"])


if __name__ == "__main__":
    unittest.main()
