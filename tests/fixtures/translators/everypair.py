# SPDX-License-Identifier: GPL-3.0-or-later
"""A MADE-UP TRANSLATOR WHOSE ONE DOWNLOAD SERVES EVERY PAIR, living only in the tests (a0.8.3, more translators
5.5): the shape of a multilingual model -- `shared`, run on the server, a licence for non-commercial use only, the
memory it needs said -- so that the Reading help's rows for it (the same download under every pair, counted once,
removed everywhere, said before) are tested before any real one is merged.  Registered by the environment
(PARSEH_TRANSLATORS=<this file>), never by an edit of Parseh's own files.

It translates any two of Parseh's languages, English or not, answering "EVERY PAIR: " and the text.  It is
installed when mt/everypair/model holds its one file: a test writes it, or a Get on the Reading help page does
(build writes it, nothing is fetched); Remove deletes it, for every pair.
"""
import os

PREFIX = "EVERY PAIR: "

PROVIDER = {
    "id": "everypair",
    "name": "The made-up translator of every pair",
    "source": "The tests' third made-up translator", "licence": "CC-BY-NC-4.0 (a test fixture)",
    "engine": "everypair", "engine_name": "", "engine_licence": "",
    "runs": "server",
    "shared": True,
    "sentences": True,
    "memory": 2_400_000_000,
}

SIZE = 1_380_000_000        # what the page is told it keeps (its file is a few bytes)


def _file():
    import translators
    return os.path.join(translators.MT_DIR, "everypair", "model")


def _langs():
    import languages
    return set(languages.LANGS)


def can(a, b):
    return a != b and a in _langs() and b in _langs()


def installed():
    if not os.path.isfile(_file()):
        return []
    return sorted((a, b) for a in _langs() for b in _langs() if a != b)


def available(a, b):
    return can(a, b) and os.path.isfile(_file())


def about(a, b):
    return {"version": "1", "built": "2026-12-11"} if available(a, b) else {}


def size(a, b):
    return SIZE if available(a, b) else 0


def plan(a, b, probe=True):
    return {"download": SIZE, "measured": True, "disk_peak": SIZE, "kept": SIZE, "have": 0}


def build(a, b, say=print, progress=None, cancel=None):
    os.makedirs(os.path.dirname(_file()), exist_ok=True)
    with open(_file(), "w", encoding="utf-8") as f:
        f.write("made up\n")
    return 0


def discard(a, b):
    return 0


def remove(a, b):
    if os.path.isfile(_file()):
        os.unlink(_file())
        return SIZE
    return 0


def engine():
    return None


def translate(a, b, texts):
    return [(PREFIX + t) if t else "" for t in texts]
