# SPDX-License-Identifier: GPL-3.0-or-later
"""Run a test harness so that ITS server binds a port of the system's choosing, and say which.

    python3 tests/lib/bindfree.py <portfile> <harness.py> [args...]
    python3 tests/lib/bindfree.py <portfile> -c <code> [args...]

Internal to tests/lib/server.mjs (a0.8.7 tests rework B2), applaunch.mjs, words_f_common.mjs and tests/heldport.py.
Each "{port}" in args is given to the harness as 1, a
port no test server is ever really given; the first server that asks to bind port 1 binds port 0 instead, and the
port the system chose is written to <portfile> (atomically) and put back into serve.RUN["port"] when serve is loaded,
so the server's own idea of its port is the real one.  There is no moment between choosing the port and binding it:
the free-then-bind race of the suites' freePort() is gone.  A server that asks for 7654 or 7655 (the owner's Parseh
and its rehearsal) is refused.

A GIVEN PORT (PARSEH_BIND_PORT=<n>, set by server.mjs for `port: n` and for a restart on the port a first run bound):
"{port}" is given as n itself, and the first bind of n writes <portfile> as above.  The variable is taken out of the
environment, so a child the server starts does not inherit it.

THE PORT HELD (PARSEH_BIND_HOLD=1, set by applaunch.mjs and words_f_common.mjs; a0.8.8): this process binds a port of
the system's choosing (or PARSEH_BIND_PORT) BEFORE the harness is read, keeps the socket, writes <portfile> at once,
and the server that asks for that port is given the socket itself.  So the number is the real one from the first line
of the harness on -- in "{port}" and in an environment variable that is exactly "{port}" -- for what is read before
the bind (lib/appmode.py's PARSEH_APP_PORT, serve.py's syncjobs.LOCAL_BASE), and at no moment is the port free.  Until
the server listens it refuses, as a port nobody has.  PARSEH_BIND_FD=<n> (tests/heldport.py): the same with a socket
the test bound and kept, inherited as file descriptor n; a <portfile> of "-" is not written.
"""
import os
import runpy
import socket
import socketserver
import sys
import types

PLACEHOLDER = 1
OWNERS = (7654, 7655)


def tell(portfile, port):
    if portfile == "-":
        return
    part = portfile + ".part"
    with open(part, "w", encoding="utf-8") as f:
        f.write(str(port))
    os.replace(part, portfile)


def refuse_owners(port):
    if port in OWNERS:
        raise OSError(f"refused: {port} is the owner's port (tests/lib/bindfree.py)")


def hold(port=0):
    """A socket bound to 127.0.0.1 on `port` (0: the system chooses), kept and not listened on."""
    refuse_owners(port)
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if port:                                # a start again on its own port, whose last connections still linger
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", port))
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)          # and what lingers of it lets it start again
    return s


def give(held):
    """The first server of this process that asks for the held socket's port is given the socket."""
    original = socketserver.TCPServer.server_bind
    mine = held.getsockname()[1]
    left = [held]

    def server_bind(self):
        host, port = self.server_address[0], self.server_address[1]
        refuse_owners(port)
        if left and port == mine:
            s = left.pop()
            if host == "127.0.0.1" and self.socket.family == s.family:
                self.socket.close()
                self.socket, self.server_address = s, s.getsockname()
                print(f"bindfree: bound {host}:{port}, held since the start", file=sys.stderr, flush=True)
                return
            s.close()                       # another address of this computer: bound by the server itself, at once
        original(self)

    socketserver.TCPServer.server_bind = server_bind


def choose(portfile, given):
    """The first server that asks for `given`, or for PLACEHOLDER (then the system chooses), tells its port."""
    asked = given or PLACEHOLDER
    original = socketserver.TCPServer.server_bind
    told = []

    def server_bind(self):
        host, port = self.server_address[0], self.server_address[1]
        refuse_owners(port)
        if port == PLACEHOLDER and not given and not told:
            self.server_address = (host, 0) + tuple(self.server_address[2:])
        original(self)
        if port == asked and not told:
            real = self.socket.getsockname()[1]
            told.append(real)
            serve = sys.modules.get("serve")
            if serve is not None and getattr(serve, "RUN", {}).get("port") == PLACEHOLDER:
                serve.RUN["port"] = real
            tell(portfile, real)
            print(f"bindfree: bound {host}:{real}", file=sys.stderr, flush=True)

    socketserver.TCPServer.server_bind = server_bind
    return asked


def run(harness, args):
    if harness == "-c":                     # as `python -c <code> args...` runs it
        code = args[0]
        sys.argv = ["-c"] + args[1:]
        sys.path[0] = ""
        main_module = types.ModuleType("__main__")
        sys.modules["__main__"] = main_module
        exec(compile(code, "<string>", "exec"), main_module.__dict__)
        return
    sys.argv = [harness] + args
    here = os.path.dirname(os.path.abspath(harness))
    if here not in sys.path:
        sys.path.insert(0, here)
    runpy.run_path(harness, run_name="__main__")


def main():
    if os.environ.get("PARSEH_TEST_CLOCK"):     # the suite runs on the test's clock (tests/smart/under.mjs), and so does its server
        sys.path.insert(1, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "smart"))
        import under
        under.attach()
    import drawday                          # tests/lib/drawday.py: the Words door draws as on one day, in every suite
    drawday.install()
    portfile, harness, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    given = int(os.environ.pop("PARSEH_BIND_PORT", "0") or 0)
    if given in OWNERS:
        raise SystemExit(f"refused: {given} is the owner's port (tests/lib/bindfree.py)")
    held, fd = None, os.environ.pop("PARSEH_BIND_FD", "")
    if os.environ.pop("PARSEH_BIND_HOLD", ""):
        held = hold(given)
    elif fd:
        held = socket.socket(fileno=int(fd))
        held.set_inheritable(False)         # no program this one starts keeps the port
    if held is not None:
        asked = held.getsockname()[1]
        for k, v in list(os.environ.items()):
            if v == "{port}":
                os.environ[k] = str(asked)
        tell(portfile, asked)
        give(held)
    else:
        asked = choose(portfile, given)
    kept = 1 if harness == "-c" else 0      # the code is not an argument: an f-string of its own may say {port}
    run(harness, args[:kept] + [a.replace("{port}", str(asked)) for a in args[kept:]])


_THIS = sys.modules[__name__] if __name__ in sys.modules else None      # `run -c` puts another __main__ in its place
if __name__ == "__main__":
    main()
