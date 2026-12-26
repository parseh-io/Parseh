# SPDX-License-Identifier: GPL-3.0-or-later
"""Run a test harness so that ITS server binds a port of the system's choosing, and say which.

    python3 tests/lib/bindfree.py <portfile> <harness.py> [args...]

Internal to tests/lib/server.mjs (a0.8.7 tests rework B2).  Each "{port}" in args is given to the harness as 1, a
port no test server is ever really given; the first server that asks to bind port 1 binds port 0 instead, and the
port the system chose is written to <portfile> (atomically) and put back into serve.RUN["port"] when serve is loaded,
so the server's own idea of its port is the real one.  There is no moment between choosing the port and binding it:
the free-then-bind race of the suites' freePort() is gone.  A server that asks for 7654 or 7655 (the owner's Parseh
and its rehearsal) is refused.

A GIVEN PORT (PARSEH_BIND_PORT=<n>, set by server.mjs for `port: n` and for a restart on the port a first run bound):
"{port}" is given as n itself, and the first bind of n writes <portfile> as above.  The variable is taken out of the
environment, so a child the server starts does not inherit it.
"""
import os
import runpy
import socketserver
import sys

PLACEHOLDER = 1
OWNERS = (7654, 7655)


def main():
    portfile, harness, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    given = int(os.environ.pop("PARSEH_BIND_PORT", "0") or 0)
    if given in OWNERS:
        raise SystemExit(f"refused: {given} is the owner's port (tests/lib/bindfree.py)")
    asked = given or PLACEHOLDER
    original = socketserver.TCPServer.server_bind
    told = []

    def server_bind(self):
        host, port = self.server_address[0], self.server_address[1]
        if port in OWNERS:
            raise OSError(f"refused: {port} is the owner's port (tests/lib/bindfree.py)")
        if port == PLACEHOLDER and not given and not told:
            self.server_address = (host, 0) + tuple(self.server_address[2:])
        original(self)
        if port == asked and not told:
            real = self.socket.getsockname()[1]
            told.append(real)
            serve = sys.modules.get("serve")
            if serve is not None and getattr(serve, "RUN", {}).get("port") == PLACEHOLDER:
                serve.RUN["port"] = real
            part = portfile + ".part"
            with open(part, "w", encoding="utf-8") as f:
                f.write(str(real))
            os.replace(part, portfile)
            print(f"bindfree: bound {host}:{real}", file=sys.stderr, flush=True)

    socketserver.TCPServer.server_bind = server_bind
    sys.argv = [harness] + [a.replace("{port}", str(asked)) for a in args]
    here = os.path.dirname(os.path.abspath(harness))
    if here not in sys.path:
        sys.path.insert(0, here)
    runpy.run_path(harness, run_name="__main__")


if __name__ == "__main__":
    main()
