# SPDX-License-Identifier: GPL-3.0-or-later
"""What the stage's own tests stand on (page/tools.mjs)."""
import time

from scene import scene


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


@scene("tools/cannot be set")
def cannot(s):
    raise ValueError("no such shelf")
