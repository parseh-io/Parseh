# SPDX-License-Identifier: GPL-3.0-or-later
"""READING HELP WITH BOOKS ON THE SHELF AND NOTHING INSTALLED, AND WHAT PARSEH'S OWN MEASURE SAYS OF PERSIAN INTO ENGLISH (lib/glossladder.py wanted,
lib/glossquality.json as it is shipped): t.notes.fa is the engine's own answer for the pair."""
from scene import scene


@scene("glosses-needs", shelf="readers")
def nothing(s):
    s.door()
    import glossladder
    import glossquality
    import noinstalls
    import serve
    noinstalls.models(s.tree)
    row = next(r for r in glossquality.rows() if r["pair"] == "fa-en" and r["default"])
    want = glossquality.needs("fa", "en", None, [])["translators"]
    s.note("fa", {"said": glossquality.said(row, glossladder.NAMES), "parts": row["parts"], "chunks": row["chunks"], "reachable": want["reachable"],
                  "fetch": [glossladder._translator_said("fa", "en", p)[0] for p in want["fetch"]]})
    s.opens("/settings/reading-help/")
