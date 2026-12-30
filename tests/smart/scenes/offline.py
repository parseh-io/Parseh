# SPDX-License-Identifier: GPL-3.0-or-later
"""The seeded shelf (scenes/device.py) in a phone's browser, for page/offline-away.mjs: what the page says of a computer that does not answer."""
from scene import scene


@scene("offline/pages", shelf="device")
def pages(s):
    import activity
    activity.clear()
    s.door()
    made = s.made()
    en = made["decks"]["en"]
    s.note("deck", "/exercises/deck/%s/%s/" % (en["folder"], en["slug"]))
    s.opens("/?mode=mobile")
