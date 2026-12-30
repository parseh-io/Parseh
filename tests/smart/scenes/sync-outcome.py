# SPDX-License-Identifier: GPL-3.0-or-later
"""How the last sync ended, as each page says it (page/sync-outcome.mjs): a computer paired with another and with a device, and a device
paired with its computer, all of them real Parsehs (partner.py)."""
import syncid

from scene import LOADED, scene


def ids(s):
    import syncpeer
    s.note("ids", {p["name"]: p["id"] for p in syncpeer.partners()})


@scene("outcome/a computer")
def computer(s):
    s.door()
    s.desk = s.partner("Study desk")
    s.phone = s.partner("Tablet", app=True)
    s.phone.sync()
    ids(s)
    s.opens("/settings/devices/")


@scene("outcome/a device")
def device(s):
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
