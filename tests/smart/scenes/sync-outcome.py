# SPDX-License-Identifier: GPL-3.0-or-later
"""How the last sync ended, as each page says it (page/sync-outcome.mjs): a computer paired with another and with a device, and a device
paired with its computer, all of them real Parsehs (partner.py)."""
import syncid

from scene import LOADED, StillOpen, scene


def ids(s):
    import syncpeer
    s.note("ids", {p["name"]: p["id"] for p in syncpeer.partners()})


def kept_open():
    """The page's question for news (lib/syncprogress.js) waits for some: a POST that only reads, kept open as a GET's is (scene.py)."""
    import clock
    import workstate
    real = workstate.snapshot

    def snapshot(after=None):
        was, clock.nobody[0] = clock.nobody[0], StillOpen
        try:
            return real(after)
        finally:
            clock.nobody[0] = was
    workstate.snapshot = snapshot


@scene("outcome/a computer")
def computer(s):
    kept_open()
    s.door()
    s.desk = s.partner("Study desk")
    s.phone = s.partner("Tablet", app=True)
    s.phone.sync()
    ids(s)
    s.opens("/settings/devices/")


@scene("outcome/a device")
def device(s):
    kept_open()
    LOADED["app"].phone(s)
    syncid.set_device(holds_little=True, calls_only=True)
    s.desk = s.partner("Study desk")
    s.sync()
    ids(s)
    s.opens("/m/settings/devices/")


for one in (computer, device):
    one.later("the other goes silent")(lambda s: s.desk.silent())
    one.later("the other is switched off")(lambda s: s.desk.gone())
    one.later("the other is back")(lambda s: s.desk.back())
