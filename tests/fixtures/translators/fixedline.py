# SPDX-License-Identifier: GPL-3.0-or-later
"""A MADE-UP TRANSLATOR that lives only in the tests (the after-the-second-evaluation brief, 5.1): it proves the
translators' seam (lib/translators.py, lib/mt.js) by being a second provider that nothing outside the registry
and this file knows about.  Registered by the environment (PARSEH_TRANSLATORS=<this file>), never by an edit of
Parseh's own files.

It has one direction, Italian into English, and answers every line with the same fixed line.  It runs "on the
server", as a later model in a runtime of its own would: the page's seam asks POST /mt/api/translate, and the
answer is made here.  It has no files and fetches nothing: it is installed as soon as it is registered, unless
the test says otherwise with PARSEH_FIXEDLINE_ABSENT=1.
"""
import os

LINE = "THE FIXED LINE OF THE MADE-UP TRANSLATOR"
# ITS OWN WORDS ON ITS RELIABILITY (lib/translators.py `reliability`): the Words door shows these, not the first
# translator's "often wrong" -- one line, which the card and the sheet fall back to
RELIABILITY = "THE MADE-UP TRANSLATOR'S OWN LINE ON ITS RELIABILITY."

PROVIDER = {
    "id": "fixedline",
    "name": "The made-up translator of the tests",
    "source": "The made-up translator of the tests", "licence": "CC0 (a test fixture)",
    "engine": "fixedline", "engine_name": "", "engine_licence": "",
    "runs": "server",
    "reliability": RELIABILITY,
}

ASKED = []                                  # every list of lines it was asked, in this process


def _pairs():
    # its one direction, or those a suite names (tests/where_pages.mjs: "en-it"), "a-b" between commas
    return [tuple(x.split("-")) for x in (os.environ.get("PARSEH_FIXEDLINE_PAIRS") or "it-en").split(",")]


def can(a, b):
    return (a, b) in _pairs()


def _here():
    return not os.environ.get("PARSEH_FIXEDLINE_ABSENT")


def installed():
    return _pairs() if _here() else []


def available(a, b):
    return can(a, b) and _here()


def about(a, b):
    return {"version": "1", "built": "2026-12-04"} if available(a, b) else {}


def size(a, b):
    return 0


def plan(a, b, probe=True):
    return {"download": 0, "measured": True, "disk_peak": 0, "kept": 0, "have": 0}


def build(a, b, say=print, progress=None, cancel=None):
    return 0


def discard(a, b):
    return 0


def remove(a, b):
    return 0


def engine():
    return None


def translate(a, b, texts):
    # A SLOW OR REFUSING TRANSLATOR, on a suite's word (tests/words_machine_pack.mjs: a pack's readings stopped, cut by a
    # restart, refused for memory): PARSEH_FIXEDLINE_CONTROL names a folder whose `delay` holds the seconds each line
    # takes and whose `short` makes it refuse as the translation program does when memory is short
    ctl = os.environ.get("PARSEH_FIXEDLINE_CONTROL")
    if ctl:
        if os.path.isfile(os.path.join(ctl, "short")):
            import ct2translate
            raise ct2translate.Refused("The made-up translator of the tests needs about 3.0 GB of memory while it "
                                       "works, and this computer has 1.0 GB free now. Close a program or two and ask "
                                       "again, or use another translator for this pair.")
        try:
            with open(os.path.join(ctl, "delay"), encoding="utf-8") as f:
                import time
                time.sleep(float(f.read().strip() or 0) * len(texts))
        except (OSError, ValueError):
            pass
    ASKED.append(list(texts))
    return [LINE for _t in texts]
