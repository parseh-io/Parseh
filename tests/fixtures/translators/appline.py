# SPDX-License-Identifier: GPL-3.0-or-later
"""A MADE-UP TRANSLATOR THAT THE APP RUNS, living only in the tests (a0.8.3, more translators 5.5): the shape of the
app's own translator (`needs: "app"`, docs/app.md "The app's translator") before the real one is built, so that the
device's Reading help is seen to list it where the page has window.ParsehApp.translator and to leave it out where it
has not.  Registered by the environment (PARSEH_TRANSLATORS=<this file>); present only in the app mode.

Italian into English; installed when mt/appline/it-en is there.  Its adapter (appline.js) sends the text to the app
(the launcher's stand-in, tests/app_bridge.js, answers from the test's table).
"""
import os

PROVIDER = {
    "id": "appline",
    "name": "The made-up translator the app runs",
    "source": "The tests' fourth made-up translator", "licence": "CC0 (a test fixture)",
    "engine": "appline", "engine_name": "", "engine_licence": "",
    "runs": "page",
    "needs": "app",
    "script": "tests/fixtures/translators/appline.js",
    "memory": 150_000_000,
}

SIZE = 560_000_000


def present():
    return bool(os.environ.get("PARSEH_APP"))


def _file(a, b):
    import translators
    return os.path.join(translators.MT_DIR, "appline", "%s-%s" % (a, b))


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
    os.makedirs(os.path.dirname(_file(a, b)), exist_ok=True)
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
    return {"model": "mt/appline/%s-%s" % (a, b)}
