# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TWO SET-UPS A RUN IS MADE IN (a0.8.7, the coordinator's ruling for the final run, 12-25).

    PARSEH_TEST_PARTS=<a parts folder> python3 tests/run.py --setup bare ...     a first install
    PARSEH_TEST_PARTS=<a parts folder> python3 tests/run.py --setup full ...     the owner's computer

UNDER THE RUNNER A SET-UP IS A PARTS FOLDER, NEVER THE CHECKOUT'S OWN INSTALLS.  Every module runs in a sandbox
(tests/sandbox.py) whose dict/, analysis/, sentmodel/ ... are empty, whatever the checkout holds: what a module sees
installed comes only from the parts folder (tests/parts.py, PARSEH_TEST_PARTS).  So the final run is made twice, with
two parts folders, and each run DECLARES its set-up: the runner reads the folder's manifest, refuses a declaration
the folder does not match (exit 2, nothing run), shows EVERY part of the folder in every module's sandbox at the
product's own places (as parts.need does for one test), writes the set-up and the folder's parts into the record,
and names the set-up on every line it prints.

Every module is green in both, or red with its cause and owner named.  A test that can only run in one set-up says
so by tests/installed.py's markers (needs_dictionaries, needs_analyzer, needs_sentence_model, ...): it skips in the
other, it never fails there.  A test that needs a part to be ABSENT does not skip: it pins the part off for itself
(test_wordpack's Tree, test_words_transliteration's Tmp), so it holds in both.

    bare   dictionaries (dict:<code>), and no analyzer, no sentence model, no writing model
    full   dictionaries, the analyzer (analysis:<what>), the sentence model (sentmodel:<what>), a translator (mt:<what>)
"""
import os
import shutil
from pathlib import Path

import parts as testparts

SETUPS = {
    "bare": "dictionaries, and no analyzer, no sentence model, no writing model (a first install)",
    "full": "dictionaries, the analyzer, the sentence model and a translator (the owner's computer)",
}


def probe(folder=None):
    """What the parts folder holds -> {"folder": str, "parts": [names], "kinds": {kind: [what, ...]}}, or
    {"error": why} where there is no folder to read."""
    f = testparts.folder_of(folder)
    if f is None:
        return {"error": "PARSEH_TEST_PARTS is not set: under the runner a set-up is a parts folder (tests/parts.py)"}
    try:
        have = testparts.manifest(f)["parts"]
    except (OSError, ValueError, KeyError) as e:
        return {"error": "no manifest readable in %s: %s" % (f, e)}
    kinds = {}
    for name in sorted(have):
        kind, _sep, what = name.partition(":")
        kinds.setdefault(kind, []).append(what)
    return {"folder": str(f), "parts": sorted(have), "kinds": kinds}


def problems(name, got):
    """Why the folder is not the set-up `name` declares -> [] where it is."""
    if "error" in got:
        return [got["error"]]
    k = got.get("kinds") or {}
    said = []
    if not k.get("dict"):
        said.append("no dictionary part (dict:<code>): both set-ups have them")
    if name == "bare":
        for kind, what in (("analysis", "the analyzer"), ("sentmodel", "the sentence model"),
                           ("glossmodel", "the writing model")):
            if k.get(kind):
                said.append("%s is in it (%s): a bare set-up has none" % (
                    what, ", ".join("%s:%s" % (kind, w) for w in k[kind])))
    elif name == "full":
        for kind, what in (("analysis", "the analyzer"), ("sentmodel", "the sentence model"), ("mt", "a translator")):
            if not k.get(kind):
                said.append("%s is not in it (%s:<what>): a full set-up has it" % (what, kind))
    else:
        said.append("no set-up is called %r (%s)" % (name, ", ".join(sorted(SETUPS))))
    return said


def say(got):
    """One line of what the folder holds."""
    if "error" in got:
        return got["error"]
    return "%s: %s" % (got["folder"], "; ".join("%s %s" % (kind, ", ".join(w)) for kind, w in sorted(got["kinds"].items())))


def show(sandbox_root, folder=None):
    """Every part of the folder shown in a module's sandbox at its own place (a link to the folder's copy, as
    parts.need does) -> the number of units shown."""
    f = testparts.folder_of(folder)
    have = testparts.manifest(f)["parts"]
    n = 0
    for name in sorted(have):
        for rel in sorted(have[name]["files"]):
            at = Path(sandbox_root) / rel
            at.parent.mkdir(parents=True, exist_ok=True)
            if at.is_symlink() or at.is_file():
                at.unlink()
            elif at.is_dir():
                shutil.rmtree(at)
            src = f / rel
            at.symlink_to(src, target_is_directory=src.is_dir())
            n += 1
    return n
