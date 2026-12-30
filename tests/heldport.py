# SPDX-License-Identifier: GPL-3.0-or-later
"""A PORT FOR A TEST'S SERVER, HELD FROM THE MOMENT IT IS CHOSEN (a0.8.8).

A port that is opened, closed and hoped for can be taken by another program before the server binds it, and with
eight tests at once one is.  Here the socket is never closed: the test keeps it, and the server is handed the socket
itself, through tests/lib/bindfree.py (THE PORT HELD), which the browser suites' launchers use too.  Until the server
listens on it the port refuses, as one nobody has.

    held = heldport.Held()                      held.port is the server's from here on: write it into its config
    proc = held.popen([sys.executable, "tests/x_harness.py", "serve", tree, str(held.port)], env=..., stdout=...)
                                                a Python server in a process of its own, started from a file or `-c`
    with held.here():                           ... or one this process makes itself: the first server that asks for
        srv = Server(("127.0.0.1", held.port))  the port is given the socket
    heldport.Held(port)                         the same port again, for a server that is started again
    heldport.nobody(test)                       a port that nobody answers on, until the test ends

tests/test_heldport.py refuses the old way in any file of tests/.
"""
import contextlib
import importlib.util
import os
import socket
import subprocess
from pathlib import Path

BINDFREE = Path(__file__).resolve().parent / "lib" / "bindfree.py"


def _bindfree():
    spec = importlib.util.spec_from_file_location("parseh_bindfree", str(BINDFREE))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Held:
    def __init__(self, port=0):
        self.sock = _bindfree().hold(port)
        self.port = self.sock.getsockname()[1]

    def popen(self, argv, env=None, **kw):
        """subprocess.Popen of a Python server that will bind this port; the socket is the child's from then on."""
        argv = [str(a) for a in argv]
        at = 1 + next(i for i, a in enumerate(argv) if os.path.basename(a).startswith("python"))
        while argv[at].startswith("-") and argv[at] != "-c":            # the interpreter's own flags (-u)
            at += 1
        env = dict(os.environ if env is None else env, PARSEH_BIND_FD=str(self.sock.fileno()))
        try:
            return subprocess.Popen(argv[:at] + [str(BINDFREE), "-"] + argv[at:], env=env,
                                    pass_fds=(self.sock.fileno(),), **kw)
        finally:
            self.sock.close()

    @contextlib.contextmanager
    def here(self):
        b = _bindfree()
        was = b.socketserver.TCPServer.server_bind
        b.give(self.sock)
        try:
            yield self
        finally:
            b.socketserver.TCPServer.server_bind = was

    def close(self):
        self.sock.close()


def nobody(test):
    """A port that refuses: bound, never listened on, kept until the test (or its class) ends."""
    s = _bindfree().hold()
    getattr(test, "addCleanup" if not isinstance(test, type) else "addClassCleanup")(s.close)
    return s.getsockname()[1]
