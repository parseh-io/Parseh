#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A LANGUAGE'S DATA FILE WITH A FAULT IN IT costs that fault alone, and says so.

A file that is no JSON counts as absent: the language is looked up without it, as one that never had it.  A row that
cannot be used is left out and the others are kept.  Either way one line goes to the server's log, once a run, and
`python3 lib/newlang.py --check` finds the same faults (faults()) before a server does."""
import json
import os
import re
import sys

LIB = os.path.dirname(os.path.abspath(__file__))
_SAID = set()


def say(msg):
    """One line in the server's log, the first time this run meets it."""
    if msg not in _SAID:
        _SAID.add(msg)
        print("language data: " + msg, file=sys.stderr, flush=True)


def _name(path):
    return "/".join(os.path.abspath(path).split(os.sep)[-3:])


def read(path, say=say):
    """The file's object; {} where there is none, or where it is no JSON object (said)."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        say("%s cannot be read and is left out: %s" % (_name(path), e))
        return {}
    if not isinstance(d, dict):
        say("%s is not a JSON object and is left out" % _name(path))
        return {}
    return d


def _text(r, *keys):
    for k in keys:
        if not isinstance(r.get(k), str) or not r[k]:
            return "no `%s`" % k
    return ""


def _affix(r):
    if not any(isinstance(r.get(k), str) and r[k] for k in ("suffix", "prefix")):
        return "neither `suffix` nor `prefix`"
    return ""


def _pointer(r):
    try:
        if "to" not in re.compile(r.get("pattern") or "").groupindex:
            return "a `pattern` without a group `to`"
    except (re.error, TypeError) as e:
        return "its `pattern` is no regular expression: %s" % e
    return _text(r, "why")


def _pair(r):
    n = r.get("translators", 2)
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        return "`translators` is not a number of translators"
    return _text(r, "pair") or ("" if "-" in r["pair"] else "`pair` is not two languages")


# what a row of each list must hold to be used: a list -> what is wrong with the row, "" where nothing is
WANTS = {"affixes": _affix, "pointers": _pointer, "derived": lambda r: _text(r, "ends", "label"), "rows": _pair}


def rows(d, key, path, say=say):
    """d[key]'s rows that can be used, in their order; each of the others said."""
    got = d.get(key) or []
    if not isinstance(got, list):
        say("%s: `%s` is not a list and is left out" % (_name(path), key))
        return []
    out = []
    for i, r in enumerate(got, 1):
        why = WANTS[key](r) if isinstance(r, dict) else "not an object"
        if why:
            say("%s: row %d of `%s` is left out: %s" % (_name(path), i, key, why))
        else:
            out.append(r)
    return out


def faults(lib=LIB):
    """Every fault of the files shipped, in the words the log would have: [str]."""
    out = []
    folder = os.path.join(lib, "lang")
    for n in sorted(os.listdir(folder)):
        if n.endswith(".json"):
            p = os.path.join(folder, n)
            d = read(p, out.append)
            for key in {"lookup": ("affixes", "pointers", "derived"), "ownwiki": ("pointers",)}.get(n.split(".")[-2], ()):
                rows(d, key, p, out.append)
    p = os.path.join(lib, "glosspairs.json")
    rows(read(p, out.append), "rows", p, out.append)
    read(os.path.join(lib, "letters.json"), out.append)
    return out
