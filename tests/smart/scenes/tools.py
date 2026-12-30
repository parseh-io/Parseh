# SPDX-License-Identifier: GPL-3.0-or-later
"""What the stage's own tests stand on (page/tools.mjs)."""
import time

from scene import LOADED, scene


@scene("tools")
def tools(s):
    s.door(app=True)
    s.opens("/m/__kit/")
    s.note("hour", round(time.time()))


@tools.later("what time it is")
def hour(s):
    return round(time.time())


@scene("tools/computer")
def computer(s):
    s.door()
    s.opens("/dictionary/")


@scene("tools/paired")
def paired(s):
    s.door()
    s.partner("Desk")
    s.opens("/settings/devices/")


@scene("tools/app/paired")
def app_paired(s):
    LOADED["app"].phone(s)
    s.desk = s.partner("Desk")
    s.opens("/m/settings/")


app_paired.later("silent")(lambda s: s.desk.silent())
app_paired.later("gone")(lambda s: s.desk.gone())
app_paired.later("back")(lambda s: s.desk.back())


@scene("tools/cannot be set")
def cannot(s):
    raise ValueError("no such shelf")
