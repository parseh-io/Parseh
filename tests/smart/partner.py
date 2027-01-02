# SPDX-License-Identifier: GPL-3.0-or-later
"""TWO COMPUTERS, OR THREE, IN ONE TEST (kinds A and B; a0.8.8).  Internal: under tests/, which no release carries.

    s.door(words_tree)                              the Parseh the test (or its page) is at
    desk = s.partner("Desk", fill)                  another one, paired with it; fill(tree) fills its folder first
    phone = s.partner("Phone", app=True)            a device: it calls and is never called
    s.partner("Stranger", paired=False)             one that is there and not paired

    desk.get("/words/api/state?...").json           its own door, asked as its own page would ask
    desk.do(lambda s: s.tree.joinpath("x").exists())     anything, done over there: `s` is ITS Stand (a scene's `s`)
    s.sync()  desk.sync()                           "Sync now" pressed here, or over there
    desk.gone()  desk.silent()  desk.back()         it is switched off (refuses at once), it answers nothing, it is there again
    desk.loses("sync.unit", after=True, times=1)    its answer to that step never arrives (after=False: the question does not)
    partner.said()                                  what was asked between them: [(from, to, step), …], emptied by the asking

In a function test, `s = t.stand()`; a page test's scene has its `s` already.

Each computer is Parseh whole: a process of its own (a fork) with its own tree, its own memory, locks and threads, and its
own clock, which stands where the asker's stands.  A question goes through lib/syncpeer.py as it is, its request written
by it and read by the other's serve.Handler, byte for byte; a partner may ask back while it is asked.  What is stood in for
is TLS and the wire: who has which certificate, who refuses whom and what a silent one costs are kept (`_Conn.connect`);
that OpenSSL says the same is a journey's to show (two computers joined for real).
"""
import base64
import http.client
import io
import marshal
import os
import pickle
import socket
import ssl
import sys
import threading
import types

ME = [None]                             # the name of the computer this process is
LINES = {}                              # the first process: name -> Line; a partner's: "" -> the line to the first
HOSTS, STATE, LOSSES, SAID = {}, {}, [], []
STANDS = {}


class Line:
    """The pipe between two computers' processes.  One of the two has the word: whoever asks gives it away until it is
    answered, and may be asked something meanwhile, which is answered on a thread of its own, as a server does."""
    def __init__(self, sock):
        self.sock, self.turn = sock, _Turn()

    def say(self, *m):
        b = pickle.dumps(m)
        self.sock.sendall(len(b).to_bytes(4, "big") + b)

    def hear(self):
        def exact(n):
            out = b""
            while len(out) < n:
                x = self.sock.recv(n - len(out))
                if not x:
                    raise EOFError("the other computer's process is gone")
                out += x
            return out
        return pickle.loads(exact(int.from_bytes(exact(4), "big")))

    def ask(self, what, *args):
        import clock
        with self.turn:
            outer, self.turn = self.turn, _Turn()
            try:
                self.say("ask", clock.now(), what, args)
                while True:
                    kind, at, *m = self.hear()
                    _catch_up(at)
                    if kind == "answer":
                        ok, value = m
                        break
                    got = []
                    th = threading.Thread(target=lambda: got.append(answered(*m)), name="asked", daemon=True)
                    th.start()
                    th.join()
                    with self.turn:
                        self.say("answer", clock.now(), *got[0])
            finally:
                self.turn = outer
        if not ok:
            raise value
        return value


class _Turn:
    """A lock whose waiting the test's clock knows of: one that waits for it is at rest."""
    def __init__(self):
        self.lock = threading.Lock()

    def __enter__(self):
        import clock
        me = threading.current_thread()
        clock._at_rest[me] = (None, self.lock.locked)
        try:
            if not self.lock.acquire(timeout=clock.STOP):
                raise RuntimeError("two computers of a test wait for each other")
        finally:
            clock._at_rest.pop(me, None)

    def __exit__(self, *_a):
        self.lock.release()


def _catch_up(at):
    """The other's clock has gone on while it worked: this one's too."""
    import clock
    import time
    late = at - clock._now[0] / 1000000
    if late > 0:
        time.sleep(late)


def answered(what, args):
    try:
        return True, DOES[what](*args)
    except (OSError, http.client.HTTPException) as e:
        return False, e
    except BaseException as e:              # noqa: BLE001 -- said where it was asked
        import traceback
        return False, AssertionError("at %s: %s" % (ME[0], "".join(traceback.format_exception(e))[-2500:]))


# ---------------------------------------------------------------- what one computer does when another asks
def _door():
    return STANDS[ME[0]].doors


def hello(cert):
    """The handshake: this computer's certificate, or its refusal of the caller's."""
    import syncid
    import syncpeer
    if syncid.calls_only() or not (syncpeer.wants_network() and syncpeer.door_open()):
        raise ConnectionRefusedError(111, "Connection refused")
    if cert is not None and not _known(cert):
        raise ssl.SSLError(1, "tlsv1 alert unknown ca")
    syncid.ensure()
    with open(syncid.paths()["cert"], encoding="ascii") as fh:
        return fh.read()


def _known(cert):
    import syncpeer
    return syncpeer.partner_of(_Tls(cert)) is not None


class _Tls:
    """The connection serve.Handler is given for a partner's request (door.py's piece of memory, and who is at its end)."""
    context = types.SimpleNamespace(_parseh_sync=True)

    def __init__(self, cert):
        self.cert = cert

    def getpeercert(self, binary_form=False):
        import syncpeer
        return syncpeer._pem_der(self.cert) if self.cert else b""


def request(raw, cert, ip):
    import door
    wire = type("_Partners", (_Tls, door._Wire), {"__init__": lambda self: (_Tls.__init__(self, cert), door._Wire.__init__(self, raw))[0]})()
    return _door().through(wire, "a partner's request", (ip, 50000))


def do(module, code, defaults, cells, args):
    g = vars(sys.modules[module])
    fn = types.FunctionType(marshal.loads(code), g, "over there", defaults, tuple(types.CellType(c) for c in cells))
    return fn(STANDS[ME[0]], *args)


def hour():
    import clock
    clock.rest()


def carry(to, what, *args):
    """In the first process: a partner's question to a third one, or to this one."""
    who = HOSTS.get(to)
    if who is None:
        raise socket.gaierror(-2, "Name or service not known")
    asker = args[-1]
    for n in (asker, who):
        if STATE.get(n) == "gone":
            raise ConnectionRefusedError(111, "Connection refused")
        if STATE.get(n) == "silent":
            raise TimeoutError("timed out")
    lost = None
    if what == "request":
        step = args[0].split(b" ", 2)[1].decode("ascii")
        SAID.append((asker, who, step.replace("/sync/api/", "")))
        lost = next((x for x in LOSSES if x[0] == who and x[1] in step and x[3] > 0), None)
        if lost:
            lost[3] -= 1
            if not lost[2]:
                raise ConnectionResetError(104, "Connection reset by peer")
        args = (args[0], args[1], "10.0.0.%d" % (1 + list(HOSTS.values()).index(asker)))
    else:
        args = args[:-1]
    if who == ME[0]:
        ok, value = answered(what, args)
        if not ok:
            raise value
    else:
        value = LINES[who].ask(what, *args)
    if lost:
        raise ConnectionResetError(104, "Connection reset by peer")
    return value


def scan():
    import synclog
    synclog.scan()


DOES = {"scan": scan, "hello": hello, "request": request, "do": do, "hour": hour, "carry": carry}


# ---------------------------------------------------------------- this computer's side of a call to another
def _ask(to, what, *args):
    if "" in LINES:
        return LINES[""].ask("carry", to, what, *args, ME[0])
    return carry(to, what, *args, ME[0])


class _Conn(http.client.HTTPConnection):
    """lib/syncpeer.py's connection, whose far end is another process of the test's."""
    def __init__(self, host, port, pinned, timeout):
        super().__init__(host, port, timeout=timeout)
        self.pinned = pinned

    def connect(self):
        import syncid
        import time
        mine = None
        if self.pinned:
            with open(syncid.paths()["cert"], encoding="ascii") as fh:
                mine = fh.read()
        try:
            theirs = _ask(self.host, "hello", mine)
        except TimeoutError:
            time.sleep(self.timeout)            # silence costs what the caller gives it
            raise
        if self.pinned and self.pinned.strip() != theirs.strip():
            raise ssl.SSLCertVerificationError(1, "certificate verify failed")
        self.sock = _Far(self.host, mine, theirs)


class _Far:
    def __init__(self, host, mine, theirs):
        self.host, self.mine, self.theirs, self.out = host, mine, theirs, b""

    def sendall(self, b):
        self.out += bytes(b)

    def makefile(self, *_a, **_k):
        return io.BytesIO(_ask(self.host, "request", self.out, self.mine))

    def getpeercert(self, binary_form=False):
        import syncpeer
        return syncpeer._pem_der(self.theirs)

    def settimeout(self, _s):
        pass

    def close(self):
        pass


def _mint(key, cert, cn):
    """An identity's two files, with no key in them: who a certificate is of is all that is asked of it here."""
    import storeguard
    storeguard.write_text(key, "-----BEGIN PRIVATE KEY-----\nbm9uZQ==\n-----END PRIVATE KEY-----\n", private=True)
    storeguard.write_text(cert, "-----BEGIN CERTIFICATE-----\n%s\n-----END CERTIFICATE-----\n" % base64.b64encode(("a test's " + cn).encode()).decode())


def become(stand, name):
    """This process is the computer `name`: its identity, and the sync set up as serve.main() sets it up, without its loops
    (a test says when a sync is; what the loops do by themselves is their own functions' test)."""
    import owncopy
    import serve
    import syncexchange
    import syncid
    import syncjobs
    import syncpeer
    import syncrules
    import door
    ME[0], STANDS[name] = name, stand
    import synclog
    synclog.close()
    syncid.MINTER = _mint
    syncid.MACHINE = lambda: ("smart:" + name, name)
    syncid.ensure()
    syncid.set_name(name)
    if not stand.doors.app:
        syncpeer.WHERE = lambda: {"port": door.PORT, "names": [host(name)]}
    syncpeer._Conn = _Conn
    syncpeer._client_context = lambda pinned=None: pinned
    if not _SET:
        _SET.append(1)
        syncexchange.prepare()
        syncexchange._READY.set()
        syncrules.install()
        syncjobs.register()
        owncopy.register()
        syncexchange.ON_TAKEN.append(serve.books_after_sync)
        syncexchange.ON_MOVED.append(serve.books_after_sync)
        syncexchange.ON_REMOVED.append(serve.books_after_sync)
        serve.readers_with_sync()


_SET = []


def host(name):
    return name.lower().replace(" ", "-") + ".test"


class Partner:
    """Another computer, as the test holds it."""
    def __init__(self, name):
        self.name = name

    def do(self, fn, *args):
        cells = [c.cell_contents for c in fn.__closure__ or ()]
        return LINES[self.name].ask("do", fn.__module__, marshal.dumps(fn.__code__), fn.__defaults__, cells, args)

    def ask(self, method, path, body=None, **k):
        return self.do(_asked, method, path, body, k)

    get = lambda self, path, **k: self.ask("GET", path, **k)
    post = lambda self, path, body=None, **k: self.ask("POST", path, {} if body is None else body, **k)
    def sync(self, partner=None):
        _seen()
        return self.do(_sync, partner)

    def gone(self):
        STATE[self.name] = "gone"

    def silent(self):
        STATE[self.name] = "silent"

    def back(self):
        STATE.pop(self.name, None)

    def loses(self, step, after=False, times=1):
        LOSSES.append([self.name, step, after, times])


def _asked(s, method, path, body, k):
    return s.doors.ask(method, path, body, **k)


def _seen():
    """What a test put on the shelves by hand is known to each computer, as its first look at them would make it."""
    import synclog
    synclog.scan()
    for x in list(LINES.values()):
        x.ask("scan")


def sync(s, partner=None):
    _seen()
    return _sync(s, partner)


def _sync(s, partner=None):
    """"Sync now", at the door the page presses -> its answer."""
    import syncid
    import syncpeer
    pid = next((p["id"] for p in syncpeer.partners() if p["name"] == partner), None) if partner else None
    r = s.doors.post("/settings/api/devices/sync-now", {"partner": pid} if pid else {})
    if r.status != 200:
        raise AssertionError("sync now at %s: %d %s" % (syncid.name(), r.status, r.text[:500]))
    return r.json


def pair(one, other):
    """The code shown at one, typed at the other, at the doors of Settings, Devices."""
    code = one(lambda s: s.doors.post("/settings/api/devices/pair-start").json)
    r = other(lambda s, code, at: s.doors.post("/settings/api/devices/pair-enter", {"code": code, "address": at}).json, code["code"], code["addresses"][0])
    if not r.get("ok"):
        raise AssertionError("not paired: %s" % r)
    return r


def add(here, name, fill=None, app=False, paired=True, shelf=None):
    """here.partner(...): a fork of this process becomes the computer `name`."""
    if not here.doors:
        raise ValueError("s.door() first: a partner is somebody's partner")
    if not LINES:
        become(here, "Here")
        HOSTS[host("Here")] = "Here"
    if name in LINES or name == "Here":
        raise ValueError("two computers called " + name)
    mine, theirs = socket.socketpair()
    sys.stdout.flush()
    pid = os.fork()
    if pid == 0:
        code = 1
        try:
            mine.close()
            for x in LINES.values():
                x.sock.close()
            LINES.clear()
            _live(Line(theirs), here, name, fill, app, shelf)
            code = 0
        finally:
            os._exit(code)
    theirs.close()
    HOSTS[host(name)], LINES[name] = name, Line(mine)
    PIDS.append(pid)
    p = Partner(name)
    p.do(lambda s: None)                        # it is there, or it says why not
    if paired:
        at_here = lambda fn, *a: fn(here, *a)
        pair(at_here, p.do) if not here.doors.app else pair(p.do, at_here)
    return p


PIDS = []


def _live(line, here, name, fill, app, shelf):
    import clock
    import scene
    import synclog
    import tempfile
    synclog.close()
    tree = tempfile.mkdtemp(prefix="partner-", dir=str(here.tree.parent))
    if shelf:
        scene.copied(shelf, scene.FOLDER[0], tree)
    s = scene.Stand(tree)
    why = None
    LINES[""] = line
    try:
        s.door(fill, app=app)
        become(s, name)
    except BaseException as e:                  # noqa: BLE001 -- said at the first question
        import traceback
        why = AssertionError("%s could not be set up: %s" % (name, "".join(traceback.format_exception(e))[-2500:]))
    while True:
        try:
            _kind, at, what, args = line.hear()
        except EOFError:
            return
        if at > clock.now():
            clock.move(at - clock.now())
        got = (False, why) if why else answered(what, args)
        clock.rest()
        with line.turn:
            line.say("answer", clock.now(), *got)


def hours():
    """The clock was moved: the others' threads are as far as it has gone."""
    if ME[0] and "" not in LINES:
        for x in list(LINES.values()):
            x.ask("hour")


def said():
    out, SAID[:] = SAID[:], []
    return out


def end():
    """The test is over: the others' processes end."""
    if ME[0] is None:
        return
    for x in LINES.values():
        x.sock.close()
    for pid in PIDS:
        os.waitpid(pid, 0)
    for x in (LINES, HOSTS, STATE, STANDS):
        x.clear()
    for x in (LOSSES, SAID, PIDS):
        x.clear()
    ME[0] = None
