# SPDX-License-Identifier: GPL-3.0-or-later
"""A backup of everything as tests/app_restart.mjs loads it on a device.  Internal: under tests/, which no release carries.
(Parseh killed and started again over the same tree: tests/smart/fn/app-restart.py, and tests/smart/journey/ for a real kill.)"""
import hashlib
import json
import os


def everything_zip(parts=("books", "videos", "studio", "decks")):
    """A backup of everything with these shelves in it (each one a small zip the stand-in restore never opens)."""
    import io
    import zipfile
    inner = {}
    for p in parts:
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("x-%s.txt" % p, os.urandom(2000))
        inner[p + ".zip"] = b.getvalue()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("parseh-everything.json", json.dumps({
            "format": "parseh-everything/1", "exported": "2026-12-02",
            "files": {n: {"sha256": hashlib.sha256(d).hexdigest(), "size": len(d)} for n, d in inner.items()}}))
        for n, d in inner.items():
            z.writestr(n, d)
    return out.getvalue()
