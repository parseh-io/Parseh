# SPDX-License-Identifier: GPL-3.0-or-later
"""TINY STAND-INS FOR OPUS-MT'S MODEL FILES, for the tests that drive the app's translator (lib/getopusmt.py) on the
device without its 300 MB a model (a0.8.3, more translators 5.6 (b)).

Registered by the environment (PARSEH_TRANSLATORS=<this file>) beside PARSEH_OPUSMT_FROM=<a folder>: when the
registry loads it (the first time the device's server asks which translators there are), it PINS, in place of the
real hashes, the SHA-256 and bytes of the files the folder holds at that moment, for each model folder found there
(lib/opusmtpins.py's names: `opus-mt-roa-en/`, ...).  Everything after is the real provider's real path: the get
through lib/download.py from file:// addresses, the hash check (a file changed after the load is refused), the
rename into mt/opusmt/<folder>/, the spec read from the folder's meta.json.

A model the folder does NOT hold has its revision EMPTIED, as if not published: a test never fetches from the
network, and the page's "not published" sentence stays drivable now that the real models are (2026-12-11).

It is not a translator itself: present() is False, so it is never listed, offered or credited.
"""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
LIB = os.path.join(os.path.dirname(os.path.dirname(HERE)), "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)
import opusmtpins       # noqa: E402

PROVIDER = {"id": "opusmttiny", "name": "The tests' tiny OPUS-MT files", "source": "", "licence": "CC0 (a test fixture)",
            "engine": "opusmttiny", "engine_name": "", "engine_licence": "", "runs": "server"}

PINNED = []


def _pin():
    base = (os.environ.get("PARSEH_OPUSMT_FROM") or "").strip()
    if not base:
        return
    for folder in sorted(opusmtpins.PINS):
        d = os.path.join(base, folder)
        if not all(os.path.isfile(os.path.join(d, f)) for f in opusmtpins.FILES):
            opusmtpins.PINS[folder] = dict(opusmtpins.PINS[folder], revision="")
            continue
        files = {}
        for f in opusmtpins.FILES:
            with open(os.path.join(d, f), "rb") as fh:
                data = fh.read()
            files[f] = (hashlib.sha256(data).hexdigest(), len(data))
        opusmtpins.PINS[folder] = dict(opusmtpins.PINS[folder], files=files)
        PINNED.append(folder)


_pin()


def present():
    return False


def can(a, b):
    return False


def installed():
    return []


def available(a, b):
    return False
