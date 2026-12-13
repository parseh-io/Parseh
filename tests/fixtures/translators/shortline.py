# SPDX-License-Identifier: GPL-3.0-or-later
"""A MADE-UP TRANSLATOR THAT NEEDS MUCH MEMORY, living only in the tests (a0.8.4, a translator that refuses for
memory in the reader): it runs "on the server" as NLLB-200 does, and before each answer it asks the REAL memory rule
(lib/ct2translate.py memory_check) with NLLB's figure.  Where the computer says less is free than that and the
margin, it refuses with the rule's own sentence and facts, exactly as the translators' program does before it loads a
model; else it answers every line with a fixed line.  The suite says what is free by patching
ct2translate.free_memory (tests/mt_refusal.mjs, a file holding a number of bytes).  Registered by the environment
(PARSEH_TRANSLATORS=<this file>), never by an edit of Parseh's own files.

It has Persian and Italian into English, installed as soon as it is registered.  It has no files and fetches
nothing.
"""
LINE = "THE LINE OF THE MADE-UP TRANSLATOR THAT NEEDS MUCH MEMORY"
NAME = "The made-up translator that needs much memory"
MEMORY = 2_600_000_000                       # NLLB-200's figure (lib/getnllb.py MEMORY)
PAIRS = (("fa", "en"), ("it", "en"))

PROVIDER = {
    "id": "shortline",
    "name": NAME,
    "source": NAME, "licence": "CC0 (a test fixture)",
    "engine": "shortline", "engine_name": "", "engine_licence": "",
    "runs": "server",
    "memory": MEMORY,
}


def can(a, b):
    return (a, b) in PAIRS


def installed():
    return list(PAIRS)


def available(a, b):
    return can(a, b)


def about(a, b):
    return {"version": "1", "built": "2026-12-13"} if available(a, b) else {}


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
    import ct2translate
    check = getattr(ct2translate, "memory_check", None)
    if check is None:
        # a Parseh before a0.8.4 (the suite run red on it): the rule's sentence alone, as it refused then
        said = ct2translate.memory_refusal(MEMORY, NAME)
        if said:
            raise ct2translate.Refused(said)
    else:
        refused = check(MEMORY, NAME)
        if refused:
            raise refused
    return [LINE for _t in texts]
