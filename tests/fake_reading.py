# SPDX-License-Identifier: GPL-3.0-or-later
"""A reading-help downloader for tests (a0.7.5 P4): one file fetched through lib/download.py from the test's own
server, in the shape lib/lookuppage.py MODULES names (plan / build).  tests/appmode_harness.py puts it in place of
the dictionaries' (getdict) when APPTEST_FAKE_READING=<url> is set; the file lands in <tree>/fake-reading/<code>.bin.
"""
import os

import download

URL = os.environ.get("APPTEST_FAKE_READING") or ""
DIR = os.environ.get("APPTEST_FAKE_READING_DIR") or ""
SIZE = int(os.environ.get("APPTEST_FAKE_READING_SIZE") or 0)


def dest(*args):
    return os.path.join(DIR, "-".join(args) + ".bin")


def plan(*args, probe=True, **kw):
    code = "-".join(args)
    have = 0
    if os.path.exists(dest(code)):
        have = SIZE
    else:
        try:
            have = os.path.getsize(download.part_of(dest(code)))
        except OSError:
            have = 0
    return download.plan(download=SIZE, kept=SIZE, have=have)


def build(*args, say=None, progress=None, cancel=None, **kw):
    code = "-".join(args)
    if os.path.exists(dest(code)):
        return dest(code)
    return download.fetch(URL + "/" + code + ".bin", dest(code), say=say, progress=progress, cancel=cancel,
                          size=SIZE)
