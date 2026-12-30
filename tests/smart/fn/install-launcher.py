# SPDX-License-Identifier: GPL-3.0-or-later
"""WINDOWS' WINDOW, serve.bat (lib/launcher.py start()): the server it starts, Ctrl-C, a failure, an update in the same window.  The
server is an object that ends as the test says; how a real one's words reach the log: fn/core-faultlog.py."""
from unittest import mock

from fn import test

CTRL_C, UP = 0xC000013A, "http://localhost:7654/"       # what Windows says of a program ended by Ctrl-C


class Server:
    """What each wait for it gives, in turn: how it ended, or what cuts the wait short."""
    def __init__(self, *waits):
        self.waits, self.did, self.ended = list(waits), [], None

    def wait(self, timeout=None):
        self.did.append(timeout)
        got = self.waits.pop(0)
        if got is KeyboardInterrupt:
            raise got
        self.ended = got
        return got

    poll = lambda self: self.ended
    terminate = lambda self: self.did.append("ended")
    kill = lambda self: self.did.append("killed")


def starts(servers, urls, helper=None):
    """start() -> (what serve.bat is told, what was said last, what happened in order, whether each start began a new log)."""
    import launcher
    import updater
    happened, said, new, servers, urls = [], [], [], list(servers), list(urls)

    class Log:
        join = lambda self, timeout=None: happened.append("log whole")

    def serve(_cmd, rotate=True):
        happened.append("server")
        new.append(rotate)
        return servers.pop(0), Log()

    def url(_port):
        got = urls.pop(0) if urls else None
        if got is KeyboardInterrupt:
            raise got
        return got
    stands = {"say": lambda s="": said.append(s), "find_tailscale": lambda: None, "have_cert": lambda: True, "server_url": url, "serve_logged": serve}
    on = [mock.patch.object(launcher, k, v) for k, v in stands.items()] + [mock.patch.object(launcher.webbrowser, "open", lambda _u: happened.append("browser")),
          mock.patch.object(updater, "running", lambda _root: helper and "job-1"), mock.patch.object(updater, "run_helper", lambda _root: happened.append("update") or 0)]
    for p in on:
        p.start()
    try:
        return launcher.start(7654), said[-1], happened, new
    finally:
        for p in on:
            p.stop()


@test("Windows' window: Ctrl-C and a failure")
def _(t):
    code, last, happened, _new = starts([Server(CTRL_C)], [None, KeyboardInterrupt])
    t.eq((code, last, happened), (0, "stopped.", ["server", "log whole"]), "Ctrl-C while it starts: it stops, in words, its log whole")
    for name, ended in (("as asked", 0), ("as Windows ends it", CTRL_C)):
        one = Server(KeyboardInterrupt, ended)
        code, _last, happened, new = starts([one], [None, UP])
        t.eq((code, happened, new), (0, ["server", "browser", "log whole"], [True]), "once it is up, the browser opened: a stop is no failure, " + name)
        t.eq(one.did, [None, 10], "and it is given ten seconds to stop by itself, " + name)
    t.eq(starts([Server(1)], [None, UP])[0], 1, "a server that fails is a failure, so that the window stays")


@test("Windows' window: an update")
def _(t):
    import updater
    code, _last, happened, new = starts([Server(updater.LAUNCHER_EXIT), Server(0)], [None, UP, None, UP], helper=True)
    t.eq((code, happened), (0, ["server", "browser", "log whole", "update", "server", "log whole"]), "it stops, is updated and starts again in the same window, the browser opened once")
    t.eq(new, [True, False], "and the log goes on where it was")
