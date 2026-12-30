# SPDX-License-Identifier: GPL-3.0-or-later
"""THE FIRST QUESTION THE APP'S SHELL ASKS ITS OWN PARSEH: is it ready?  Another program of the same phone gets no answer."""
from fn import test


@test("is it ready")
def _(t):
    d = t.door(app=True)
    t.eq((d.get("/__ready").status, d.get("/__ready").json["ok"]), (200, True), "the app is told so")
    r = d.raw("GET", "/__ready", b"", {"Host": "127.0.0.1:8000", "Connection": "close"})
    t.eq((r.status, b"version" in r.body), (403, False), "whoever has not its key is told nothing")
