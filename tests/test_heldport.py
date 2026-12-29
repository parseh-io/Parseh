# SPDX-License-Identifier: GPL-3.0-or-later
"""A TEST'S PORT IS HELD FROM THE MOMENT IT IS CHOSEN (a0.8.8; tests/heldport.py, tests/lib/bindfree.py).

    python3 -m unittest tests.test_heldport

A port opened, closed and hoped for can be taken by another program before the server binds it: a red from nowhere, on
a day when suites run side by side.  The last test reads every Python file of tests/ and refuses that; the browser
suites' lint (tests/lib/browserlint.py, port-range) does the same for the .mjs.
"""
import ast
import http.server
import os
import re
import socket
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

import heldport

HERE = Path(__file__).resolve().parent
SERVER = """
import http.server, os, sys
port = int(sys.argv[1])
inherited = sorted(k for k in os.environ if k.startswith("PARSEH_BIND"))
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        b = repr((sys.argv, __name__, f"{port}", inherited)).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
"""


def taken(port):
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", port))
    except OSError:
        return True
    finally:
        s.close()
    return False


class HeldPort(unittest.TestCase):
    def answer(self, proc, port):
        end = time.time() + 30
        while time.time() < end:
            self.assertIsNone(proc.poll(), "the server stopped")
            try:
                with urllib.request.urlopen("http://127.0.0.1:%d/" % port, timeout=5) as r:
                    return r.read().decode()
            except OSError:
                self.assertTrue(taken(port), "nobody else can have it while the server starts")
                time.sleep(0.02)
        self.fail("the server did not answer")

    def ended(self, proc):
        if proc.poll() is None:
            proc.kill()
        proc.wait()

    def test_code_and_a_file_are_handed_the_port_the_test_kept(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = os.path.join(tmp.name, "a_harness.py")
        Path(path).write_text(SERVER, encoding="utf-8")
        for argv, name in ((["-u", "-c", SERVER], "-c"), ([path], path)):
            held = heldport.Held()
            self.assertTrue(taken(held.port), "held before anything is started")
            proc = held.popen([sys.executable] + argv + [str(held.port)])
            self.addCleanup(self.ended, proc)
            said = self.answer(proc, held.port)
            self.assertEqual(said, repr(([name, str(held.port)], "__main__", str(held.port), [])))
            # killed, and started again on the port its last connections still linger on
            self.ended(proc)
            again = heldport.Held(held.port)
            proc = again.popen([sys.executable] + argv + [str(again.port)])
            self.addCleanup(self.ended, proc)
            self.assertEqual(self.answer(proc, held.port), said)

    def test_a_server_of_this_process(self):
        held = heldport.Held()
        was = http.server.HTTPServer.server_bind
        with held.here():
            srv = http.server.HTTPServer(("127.0.0.1", held.port), http.server.BaseHTTPRequestHandler)
        self.addCleanup(srv.server_close)
        self.assertEqual((srv.socket, srv.server_address[1]), (held.sock, held.port))
        self.assertIs(http.server.HTTPServer.server_bind, was)

    def test_nobody_answers_there(self):
        port = heldport.nobody(self)
        self.assertTrue(taken(port))
        with self.assertRaises(ConnectionRefusedError):
            socket.create_connection(("127.0.0.1", port), timeout=5)

    def test_the_owner_s_ports_are_refused(self):
        for port in (7654, 7655):
            self.assertRaises(OSError, heldport.Held, port)


def hoped_for(source):
    """The lines where a socket is bound to a port of the system's choosing in a function that closes it itself (a
    `with`, or a `.close()` in the same function) and never listens on it -> [line]."""
    out = []
    tree = ast.parse(source)
    for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))] + [tree]:
        inner = {id(x) for f in ast.walk(fn) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f is not fn
                 for x in ast.walk(f)}
        nodes = [n for n in ast.walk(fn) if id(n) not in inner]
        calls = {}
        for n in nodes:
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                calls.setdefault((ast.unparse(n.func.value), n.func.attr), n)
        withs = {ast.unparse(i.optional_vars) for n in nodes if isinstance(n, ast.With) for i in n.items if i.optional_vars}
        for (who, what), n in calls.items():
            if (what == "bind" and n.args and re.search(r", 0\)$", ast.unparse(n.args[0])) and (who, "listen") not in calls
                    and (who in withs or (who, "close") in calls)):
                out.append(n.lineno)
    return sorted(out)


class NoneIsHopedFor(unittest.TestCase):
    def test_the_rule_finds_the_old_ways_and_no_other(self):
        for old in ("def free_port():\n    s = socket.socket()\n    s.bind(('127.0.0.1', 0))\n    p = s.getsockname()[1]\n"
                    "    s.close()\n    return p\n",
                    "def f():\n    with socket.socket() as s:\n        s.bind(('', 0))\n        return s.getsockname()[1]\n",
                    "s = socket.socket()\ns.bind(('127.0.0.1', 0))\np = s.getsockname()[1]\ns.close()\n"):
            self.assertEqual(len(hoped_for(old)), 1, old)
        self.assertEqual(hoped_for("def f():\n    s = socket.socket(); s.bind(('127.0.0.1', 0)); s.listen(1); s.close()\n"), [])
        self.assertEqual(hoped_for("def f(self):\n    s.bind(('127.0.0.1', 0))\n    self.addCleanup(s.close)\n"), [])

    def test_no_file_of_tests_picks_a_port_and_lets_it_go(self):
        found = {}
        for p in sorted(HERE.glob("*.py")) + sorted((HERE / "lib").glob("*.py")):
            lines = hoped_for(p.read_text(encoding="utf-8"))
            if lines:
                found[p.name] = lines
        self.assertEqual(found, {})


if __name__ == "__main__":
    unittest.main()
