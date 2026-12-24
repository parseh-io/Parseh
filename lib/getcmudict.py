#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The CMU Pronouncing Dictionary, the American source of the English sound line (a0.8.7; the owner allowed it,
2026-12-24).  Optional: without it the line reads en.db's IPA as before (lib/ensound.py).

python3 lib/getcmudict.py            fetch the pinned revision and build dict/en.sounds.cmudict.db
python3 lib/getcmudict.py --input cmudict.dict [--licence LICENSE]   build from a local copy, offline
python3 lib/getcmudict.py --remove   take it away

The download goes through lib/download.py (resumable, stoppable, refused unless it has the digest pinned here), is
built in a temporary file and published atomically.  The pack keeps the licence's notice whole in its manifest, as
the licence asks of a redistribution, and the same words are given to the licences page by `credits()`.
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path

REPO = "cmusphinx/cmudict"
REVISION = "74790861f652b15e4ac49015a90074ad62a27690"         # master, 2025-10-24
FILE = "cmudict.dict"
SHA256 = "81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22"
LICENCE_FILE = "LICENSE"
LICENCE_SHA256 = "bd4ce8e44170a5f9f481310ca85c51de3c4f851a65e679b40e603b143bd3542a"
# WHAT IT COSTS, MEASURED (the source is pinned by its digest): the file's bytes, the licence's, the built pack's,
# and the lines (a word's variants each a line) the pinned file holds
MEASURED = (3_618_488, 1_754, 6_946_816, 135_166)
LIMIT = 20_000_000
LICENCE = "BSD-style (CMU)"
CREDIT = "The CMU Pronouncing Dictionary, Copyright (C) 1993-2015 Carnegie Mellon University"
SOURCE = "https://github.com/%s" % REPO
PACK_FORMAT = 1


def _ua():
    import version
    return "Parseh/%s (local component installer)" % version.VERSION


def path():
    import lookup
    return Path(lookup.DICT_DIR) / "en.sounds.cmudict.db"


def installed():
    return path().is_file()


def _download_path(name):
    return path().parent / (".download-cmudict-%s" % name)


def plan(input_path=None, *, probe=True):
    """What installing costs before anything is fetched: lib/download.py's plan() shape (every size measured)."""
    import download
    size, notices, kept, _lines = MEASURED
    if input_path:
        return download.plan(0, kept=kept)
    dest = str(_download_path(FILE))
    have = os.path.getsize(dest) if os.path.isfile(dest) else download.leftover(dest)
    return download.plan(size + notices, measured=True, kept=kept, have=have)


def discard():
    """Throw away a half-done download; the installed pack is untouched.  -> bytes freed."""
    import download
    freed = 0
    for name in (FILE, LICENCE_FILE):
        dest = str(_download_path(name))
        freed += download.leftover(dest)
        download.discard(dest)
        if os.path.isfile(dest):
            freed += os.path.getsize(dest)
            os.unlink(dest)
    return freed


def remove():
    """Take the pack away (the line then reads en.db alone).  -> bytes freed."""
    p = path()
    freed = p.stat().st_size if p.is_file() else 0
    p.unlink(missing_ok=True)
    return freed + discard()


def parse(text):
    """(word, variant number, ARPAbet) of each line of cmudict.dict: `read(2) R IY1 D # comment` -> ("read", 2,
    "R IY1 D"); the first variant is number 1."""
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        m = re.match(r"^(\S+?)(?:\((\d+)\))?\s+([A-Z][A-Z0-9 ]*)$", line)
        if m:
            yield m.group(1).lower(), int(m.group(2) or 1), m.group(3).strip()


def _fetch(url, dest, say, progress=None, cancel=None, sha256=None, size=None):
    import download
    download.fetch(url, str(dest), say=say, progress=progress, cancel=cancel, sha256=sha256, size=size,
                   limit=LIMIT, headers={"User-Agent": _ua()}, timeout=120)


def build(input_path=None, licence_path=None, say=print, progress=None, cancel=None):
    """Install the pack.  -> the number of pronunciations."""
    target = path()
    target.parent.mkdir(parents=True, exist_ok=True)
    raw = "https://raw.githubusercontent.com/%s/%s/" % (REPO, REVISION)
    if input_path:
        data = Path(input_path)
        lic = Path(licence_path) if licence_path else data.parent / LICENCE_FILE
    else:
        data, lic = _download_path(FILE), _download_path(LICENCE_FILE)
        import download
        if not (data.is_file() and download.digest(data) == SHA256):
            say("Downloading the CMU Pronouncing Dictionary…")
            _fetch(raw + FILE, data, say, progress, cancel, SHA256, MEASURED[0])
        if not (lic.is_file() and download.digest(lic) == LICENCE_SHA256):
            _fetch(raw + LICENCE_FILE, lic, say, None, cancel, LICENCE_SHA256, MEASURED[1])
    body = data.read_bytes()
    digest = hashlib.sha256(body).hexdigest()
    if not input_path and digest != SHA256:
        raise ValueError("download checksum does not match the tested source revision")
    if not lic.is_file():
        raise ValueError("the licence must travel with the pronunciations: no %s beside the input" % LICENCE_FILE)
    notice = lic.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix=".build-", dir=target.parent) as tmp:
        db = Path(tmp) / "pack.db"
        with closing(sqlite3.connect(db)) as conn:
            conn.executescript("CREATE TABLE pron (word TEXT NOT NULL, n INTEGER NOT NULL, arpabet TEXT NOT NULL);"
                               "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);")
            rows = list(parse(body.decode("utf-8", "replace")))
            conn.executemany("INSERT INTO pron VALUES (?, ?, ?)", rows)
            conn.execute("CREATE INDEX pron_ix ON pron(word)")
            if not rows:
                raise ValueError("no pronunciations found; the previous pack has been kept")
            meta = {"name": "CMU Pronouncing Dictionary", "schema": PACK_FORMAT, "entries": len(rows),
                    "built": time.strftime("%Y-%m-%d"), "revision": REVISION if digest == SHA256 else "local import",
                    "sha256": digest, "source_url": raw + FILE, "licence": LICENCE, "credit": CREDIT,
                    "notices": {LICENCE_FILE: notice},
                    "transformation": "Parseh: the words lower-cased, each variant a row in the dictionary's own "
                                      "order; comments dropped. Read into IPA by lib/ensound.py."}
            conn.execute("INSERT INTO meta VALUES (?, ?)", ("manifest", json.dumps(meta, ensure_ascii=False)))
            conn.commit()
        os.replace(db, target)
    if not input_path:
        data.unlink(missing_ok=True)
        lic.unlink(missing_ok=True)
    say("Installed the CMU Pronouncing Dictionary: %d pronunciations" % len(rows))
    return len(rows)


def credits():
    """For the licences page: {"cmudict": (whose, the licence)} -- the same words as the pack's manifest."""
    return {"cmudict": (CREDIT, LICENCE + ": redistribution and use permitted with the copyright notice, the "
                                          "conditions and the disclaimer kept")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input")
    ap.add_argument("--licence")
    ap.add_argument("--remove", action="store_true")
    a = ap.parse_args()
    if a.remove:
        print("freed", remove(), "bytes")
    else:
        build(a.input, a.licence)


if __name__ == "__main__":
    main()
