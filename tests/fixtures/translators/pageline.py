# SPDX-License-Identifier: GPL-3.0-or-later
"""A MADE-UP TRANSLATOR THAT RUNS IN THE PAGE, living only in the tests (a0.8.3, more translators 5.5): beside
fixedline.py (which runs on the server) it lets a test install two translators for the same direction, one of
each kind, and see every caller of the seam make its line with the one chosen.  Registered by the environment
(PARSEH_TRANSLATORS=<this file>), never by an edit of Parseh's own files.

It has one direction, Italian into English.  Its page-side adapter (pageline.js beside it, served by the seam at
/mt/api/adapter/pageline.js) answers every line with the same fixed line, in the page.  It is installed when its
folder holds the direction's file (mt/pageline/it-en): a test writes it, or a Get on the Reading help page does
(build writes it, nothing is fetched); Remove deletes it.
"""
import os

LINE = "THE PAGE LINE OF THE MADE-UP TRANSLATOR"

PROVIDER = {
    "id": "pageline",
    "name": "The made-up translator that runs in the page",
    "source": "The tests' second made-up translator", "licence": "CC0 (a test fixture)",
    "engine": "pageline", "engine_name": "", "engine_licence": "",
    "runs": "page",
    "script": "tests/fixtures/translators/pageline.js",
    "reliability": "THE PAGE-RUN MADE-UP TRANSLATOR'S OWN LINE.",
}

SIZE = 21_000_000           # what the page is told it keeps (its file is a few bytes)


def _dir():
    import translators
    return os.path.join(translators.MT_DIR, "pageline")


def _file(a, b):
    return os.path.join(_dir(), "%s-%s" % (a, b))


def can(a, b):
    return (a, b) == ("it", "en")


def installed():
    return [("it", "en")] if os.path.isfile(_file("it", "en")) else []


def available(a, b):
    return can(a, b) and os.path.isfile(_file(a, b))


def about(a, b):
    return {"version": "1", "built": "2026-12-11"} if available(a, b) else {}


def size(a, b):
    return SIZE if available(a, b) else 0


def plan(a, b, probe=True):
    return {"download": SIZE, "measured": True, "disk_peak": SIZE, "kept": SIZE, "have": 0}


def build(a, b, say=print, progress=None, cancel=None):
    os.makedirs(_dir(), exist_ok=True)
    with open(_file(a, b), "w", encoding="utf-8") as f:
        f.write("made up\n")
    return 0


def discard(a, b):
    return 0


def remove(a, b):
    if os.path.isfile(_file(a, b)):
        os.unlink(_file(a, b))
        return SIZE
    return 0


def engine():
    return None


def files(a, b):
    return {}
