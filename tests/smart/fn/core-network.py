# SPDX-License-Identifier: GPL-3.0-or-later
"""WHO MAY REACH PARSEH (lib/network.py), the door asked its questions: this computer always, a VPN from the start, the Wi-Fi only when
it is opened and only a device let in once with a code; and only the computer itself may change it."""
import json
import os
import re
import time
from unittest import mock

import network
import settingspage
from fn import test

PHONE, SELF, TAIL = "192.168.1.20", "127.0.0.1", "100.101.102.103"
AGENT = "Mozilla/5.0 (Linux; Android 14; Pixel) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"


def fresh(t):
    """A new install, its settings in the test's own folder."""
    t.door()
    network._CODE.update({"code": "", "made": 0.0, "wrong": 0})
    network._RESOLVED.clear()
    store = t.tmp / "config/network.json"
    store.unlink(missing_ok=True)
    return store


def refused(do, *a, **k):
    try:
        do(*a, **k)
    except network.NetworkError as e:
        return str(e)
    return "let through"


@test("a fresh install")
def _(t):
    store = fresh(t)
    doc = network.settings()
    t.eq([doc["port"], doc["vpn"], doc["lan"], doc["paired"]], [7654, True, False, False], "port 7654, a VPN let in, the Wi-Fi and other computers not")
    t.eq({ip: network.may_connect(ip) for ip in (SELF, "::1", TAIL, PHONE, "8.8.8.8", "nonsense")},
         {SELF: True, "::1": True, TAIL: True, PHONE: False, "8.8.8.8": False, "nonsense": False}, "so this computer and a VPN reach it, the Wi-Fi and the internet do not")
    t.eq(store.exists(), False, "and nothing is written until something is saved")


@test("where a device knocks from")
def _(t):
    fresh(t)
    network.save({"lan": True})
    t.eq([network.where("::ffff:" + ip) for ip in (PHONE, "100.64.0.7", SELF)], ["lan", "vpn", "self"], "an older address seen through the newer kind is the same device")
    t.eq([network.needs_code(ip) for ip in (PHONE, SELF, TAIL)], [True, False, False], "only the Wi-Fi is asked for a code")
    t.eq([network.may_save(ip) for ip in (SELF, "::1", PHONE, TAIL)], [True, True, False, False], "only this computer may change the settings; a VPN may read them")
    t.eq(network.where("172.31.255.1"), "lan", "a private range nobody named is the Wi-Fi")
    network.save({"extra": ["172.31.0.0/16"]})
    t.eq([network.where("172.31.255.1"), network.needs_code("172.31.255.1")], ["vpn", False], "named by hand it is a VPN, and needs no code")
    t.has(refused(network.save, {"extra": ["not a range!!"]}), "neither an address range", "what is no range and no name is refused")
    t.eq(network.settings()["extra"], ["172.31.0.0/16"], "and what was kept stays")


@test("this computer only is a shut door, not a rule")
def _(t):
    fresh(t)
    bound = []
    for doors in ({"vpn": False, "lan": False}, {"vpn": True, "lan": False}, {"vpn": False, "lan": True}):
        network.save(doors)
        bound.append((network.bind_host(), settingspage.doors_said(network.settings())))
    network.save({"vpn": True, "lan": True})
    bound.append((network.bind_host(), settingspage.doors_said(network.settings())))
    t.eq(bound, [("127.0.0.1", "this computer only"), ("0.0.0.0", "this computer and a VPN"), ("0.0.0.0", "this computer and the Wi-Fi"),
                 ("0.0.0.0", "this computer, a VPN and the Wi-Fi")], "with both doors shut nothing outside can knock, and the page says who may")


@test("a device types the code once")
def _(t):
    store = fresh(t)
    network.save({"lan": True})
    code = network.code()["code"]
    token, _why = network.check_code(network.say_code(code), PHONE, AGENT)
    t.ok(token and network.let_in(token), "the code as it is read off the screen lets it in")
    t.eq([d["name"] for d in network.devices()], ["Android phone · Chrome"], "it is named as the reading place names it")
    t.has(json.loads(store.read_text(encoding="utf-8"))["devices"], token, "and is still in tomorrow")
    t.eq(network.check_code(code)[0], "", "the code is spent: it let one device in")
    t.has(network.check_code(code)[1], "run out", "and a second device is told where the next one is")
    t.eq([network.let_in(x) for x in ("", "x", "../../etc", "é" * 40, "A" * 200, token[:-1] + "!", "A" * 43)], [False] * 7, "a token nobody was given lets nobody in")


@test("a run of wrong guesses throws the code away")
def _(t):
    fresh(t)
    good = network.code()["code"]
    wrong = "AAAAAA" if good != "AAAAAA" else "BBBBBB"
    said = [network.check_code(wrong)[1] for _ in range(network.CODE_TRIES)]
    t.all(said[:-1], lambda x: re.search(r"wrong \(\d tries? left\)|wrong \(\d+ tries left\)", x), "each is told how many are left")
    t.has(said[-1], "thrown it away", "the last is told that the code is gone")
    t.eq(network.check_code(good)[0], "", "the right one opens nothing after that")


@test("a code lives fifteen minutes")
def _(t):
    fresh(t)
    first = network.code()
    t.eq([first["left"], network.code()["code"] == first["code"]], [15 * 60, True], "asked again it is the same one")
    t.clock.move(15 * 60 + 1)
    t.eq(network.check_code(first["code"])[0], "", "after that it lets nobody in")
    again = network.code()
    t.ok(again["code"] != first["code"] and again["left"] == 15 * 60, "and the page shows a new one", again)


@test("a device is forgotten")
def _(t):
    fresh(t)
    a, b = network.remember("phone", PHONE), network.remember("laptop", "192.168.1.21")
    t.eq(network.forget(next(d["id"] for d in network.devices() if d["name"] == "phone")), 1, "one is forgotten by its line on the page")
    t.eq([network.let_in(a), network.let_in(b)], [False, True], "that one, and the other is still let in")
    t.eq([network.forget(""), network.devices()], [1, []], "or everybody at once")


@test("what a device is called")
def _(t):
    app = "Mozilla/5.0 (Linux; Android 16; sdk Build/BE2A; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/133.0.6943.137 Mobile Safari/537.36"
    for agent, name in ((app, "Android phone · Parseh app"), (app.replace(" Mobile", ""), "Android tablet · Parseh app"), (app.replace("; wv", ""), "Android phone · Chrome"),
                        ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Version/18.0 Mobile/15E148 Safari/604.1", "iPhone · Safari"),
                        ("Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0", "Linux computer · Firefox"),
                        ("Mozilla/5.0 (Windows NT 10.0) Chrome/133.0 Safari/537.36 Edg/133.0", "Windows computer · Edge"), ("", "a device")):
        t.eq(network.name_from_agent(agent), name, name)


@test("the port")
def _(t):
    store, asked = fresh(t), []
    t.ok(network.DEFAULT_PORT != network.ANKICONNECT_PORT, "Parseh's own is not AnkiConnect's")
    t.has(refused(network.save, {"port": 443}), "administrator", "one below 1024 is refused, and why")

    class Socket:                                       # what the system says of a port
        taken = True

        def __init__(self, *_a):
            pass

        def bind(self, where):
            asked.append(where)
            if self.taken:
                raise OSError(network.errno.EADDRINUSE, "Address already in use")
        setsockopt = close = lambda *_a: None
    with mock.patch.object(network.socket, "socket", Socket):
        said = refused(network.save, {"port": 7777, "vpn": False, "lan": False})
        t.has(said, "port 7777 is already taken by another program", "one that is taken is refused by its number")
        t.has(network.free_port(8765), "AnkiConnect", "and Anki's by its name")
        t.eq([asked[0], network.port()], [("127.0.0.1", 7777), 7654], "it is tried where Parseh would listen, before anything is saved")
        Socket.taken = False
        network.save({"port": 7777})
    t.eq(network.port(), 7777, "a free one is kept")
    t.eq(oct(store.stat().st_mode & 0o777), "0o600", "in a file nobody else on the computer may read: the devices' keys are in it")


@test("a certificate of your own")
def _(t):
    fresh(t)
    here = str(t.tmp / "mine.pem")
    open(here, "w").close()
    t.has(refused(network.save, {"cert": {"cert": "/nowhere/cert.pem", "key": "/nowhere/key.pem"}}), "no certificate at /nowhere/cert.pem", "one that is not there is refused")
    t.has(refused(network.save, {"cert": {"cert": here, "key": ""}}), "needs both files", "one without its key too")
    network.save({"cert": {"cert": here, "key": here}})
    t.eq(network.own_cert(), (here, here), "with both it is used")
    network.save({"cert": {}})
    t.eq(network.own_cert(), None, "and given up again")


@test("the pages of the door")
def _(t):
    fresh(t)
    page = settingspage.locked_page(network.WHERE_SAID[network.LAN])
    t.has(page, "<h1>This device has not been let in</h1>", "a device not let in is told so")
    t.has(page, "/settings/api/pair", "and may type the code there")
    t.eq([a for a in ("/lib/parseh.css", "/lib/parseh.js", "/lib/mobile.css") if a in page], [], "the page asks for nothing that device cannot have")
    state = {"settings": network.settings(), "code": network.code(), "code_said": "ABC-123", "left_said": "a while", "own_cert": None, "has_authority": True,
             "addresses": ["https://localhost:7654/"]}
    shut = re.compile(r"\sdisabled[\s>]")
    away = settingspage.network_page(dict(state, may_save=False, where=network.LAN))
    t.eq([x for x in ("doors", "code", "forget", "port", "cert") if 'data-lock="network.%s"' % x not in away], [], "from another device each part has its lock")
    t.has(away, "is changed on the computer Parseh runs on", "and says where it is changed")
    t.has(away, shut, "its controls are shut")
    t.eq([x for x in ("Save the network settings", "ABC-123") if x in away], [], "with no Save, and the code is not shown")
    here = settingspage.network_page(dict(state, may_save=True, where=network.SELF))
    t.eq([x for x in ("Save the network settings", "ABC-123") if x not in here], [], "on the computer there are both")
    t.eq([bool(shut.search(here)), "data-lock=" in here], [False, False], "and nothing is shut")
