# SPDX-License-Identifier: GPL-3.0-or-later
"""Paths for the lookup tools (docs/lookup-by-language.md).  Not shipped: tools/ is in git, never in a release.

PARSEH_LOOKUP_WORK    work folder (default ~/.cache/parseh-lookup): forms/<code>.json, diff/<code>.jsonl, reads
PARSEH_LOOKUP_DICT    the bilingual dictionaries, dict/<code>.db (default: this checkout's dict/)
PARSEH_LOOKUP_OWNDB   the own dictionaries, <code>.own.<key>.db (default: this checkout's dict/)
PARSEH_LOOKUP_CORPUS  the Words door's pair databases <code>-en.db with their `df` table (default: this checkout's
                      words/ store, as the Words door fetched it)"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIB = os.path.join(ROOT, "lib")
WORK = os.environ.get("PARSEH_LOOKUP_WORK") or os.path.expanduser("~/.cache/parseh-lookup")
DICT = os.environ.get("PARSEH_LOOKUP_DICT") or os.path.join(ROOT, "dict")
OWNDB = os.environ.get("PARSEH_LOOKUP_OWNDB") or os.path.join(ROOT, "dict")
CORPUS = os.environ.get("PARSEH_LOOKUP_CORPUS") or os.path.join(ROOT, "words")
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state")


def setup(lib=None):
    """Import the engine from `lib` (default this checkout's), pointed at the dictionaries named above."""
    sys.path.insert(0, lib or LIB)
    import lookup
    import owndict
    lookup.DICT_DIR = DICT
    owndict._dict_dir = lambda: OWNDB
    return lookup, owndict


def work(*parts):
    p = os.path.join(WORK, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p
