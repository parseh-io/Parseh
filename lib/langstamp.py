#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT THE COMPILED WORDS OWE TO THE LANGUAGE'S OWN DATA FILES, as one short digest a language (glosslexicon's
sources_stamp holds it, for the text's language and for the learner's).

A word is compiled from the dictionaries by the language's rules: its grammar words, its lookup rules, its letters.
Those are data, and a person improves them one language at a time (docs/language-data/).  A word compiled before the
improvement must be compiled again, and only that language's.

`COMPILED` names the kinds a compile reads.  Each kind in docs/language-data/kinds.json says the same of itself
("compiled"), and tests/test_glosslexicon.py holds the two together: a kind added there must say it.

WHAT COUNTS IS THE DATA: a key that begins with "_", a comment line of a table, the order of the keys and the spaces
change nothing, so a note put right offers nobody "Gloss again".  Of docs/lang/<code>.md only the "Never gloss" list
counts, of lib/letters.json and lib/languages.json only the language's own block and row.

ONCE A RUN.  The modules that use these files keep them in memory until Parseh starts again.  So the digest is of the
files as this run began with them, and it is kept too: were it read again after an edit, a word compiled by the old
rules would carry the new digest and never be mended.  A file edited after the start and before the digest was first
asked for may be held old or new: its part is then a mark no later run gives, so what was compiled meanwhile is
compiled again at the next start."""
import hashlib
import json
import os
import re
import threading

LIB = os.path.dirname(os.path.abspath(__file__))
LANG_DIR = os.path.join(LIB, "lang")
DOCS_DIR = os.path.join(os.path.dirname(LIB), "docs", "lang")
LETTERS = os.path.join(LIB, "letters.json")
REGISTRY = os.path.join(LIB, "languages.json")
PERSONAL = os.path.join(os.path.dirname(LIB), "config", "languages.json")

# lib/lang/<code>[.<variety>].<one of these>: read, straight or through a look-up, while a word is compiled
COMPILED = ("chunk.json", "grammar.json", "ipa.json", "lookup.json", "ownwiki.json", "romaji.json",
            "simplified.json", "spoken.verbs.tsv", "spoken.words.tsv", "unihan.json", "words.json")

_LOCK = threading.RLock()
_KEPT = {}
_START = {}


def _stat(path):
    try:
        st = os.stat(path)
        return "%d:%d" % (st.st_mtime_ns, st.st_size)
    except OSError:
        return ""


def counts(name, base):
    """Is lib/lang/<name> a file of the language `base`, or of a variety of it, that a word is compiled from?"""
    return any(re.fullmatch(r"%s(?:\.[a-z]+)?\.%s" % (re.escape(base), re.escape(k)), name) for k in COMPILED)


def files(code):
    """The files of the language that count, as they are on disk: its own in lib/lang, its varieties' with them."""
    base = (code or "").split(".")[0].split("-")[0]
    out = []
    try:
        names = sorted(os.listdir(LANG_DIR))
    except OSError:
        names = []
    for n in names:
        if counts(n, base):
            out.append(os.path.join(LANG_DIR, n))
    return out + [os.path.join(DOCS_DIR, base + ".md"), LETTERS, REGISTRY, PERSONAL]


def begin():
    """Remember how every file stands: called as this module is loaded, before any of its readers has read."""
    with _LOCK:
        _KEPT.clear()
        _START.clear()
        for d in (LANG_DIR, DOCS_DIR):
            try:
                for e in os.scandir(d):
                    _START[e.path] = _stat(e.path)
            except OSError:
                pass
        for p in (LETTERS, REGISTRY, PERSONAL):
            _START[p] = _stat(p)


def _bare(x):
    """The data without its notes."""
    if isinstance(x, dict):
        return {k: _bare(v) for k, v in x.items() if not k.startswith("_")}
    return [_bare(v) for v in x] if isinstance(x, list) else x


def never_gloss(text):
    """The words of a conventions file's "## Never gloss" list."""
    m = re.search(r"^## Never gloss\s*$(.*?)^## ", text, re.S | re.M)
    block = re.search(r"```\s*\n(.*?)```", m.group(1), re.S) if m else None
    return block.group(1).split() if block else []


def _data(path, base):
    """What of this file counts for the language, as one string; "" where there is nothing."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return ""
    if path.endswith(".md"):
        got = never_gloss(text)
    elif path.endswith(".tsv"):
        got = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
    else:
        try:
            got = json.loads(text)
        except ValueError:
            return text
        if path in (LETTERS, REGISTRY, PERSONAL):
            got = got if isinstance(got, dict) else {}
            got = {k: v for k, v in got.items() if k.split(".")[0] == base or (path == LETTERS and k == "classes")}
        got = _bare(got)
    return json.dumps(got, ensure_ascii=False, sort_keys=True) if got else ""


def says(path, base):
    """What this file says for the language, for lib/madeof.py: _data, or a mark of its own where the file was edited
    after this run began (its readers may hold the older one)."""
    was, now = _START.get(path), _stat(path)
    return _data(path, base) if was is None or was == now else "edited while running: %s, %s" % (was, now)


def digest(code):
    """The language's digest, the same for as long as this run lasts."""
    base = (code or "").split(".")[0].split("-")[0]
    with _LOCK:
        if base not in _KEPT:
            h = hashlib.sha1()
            here = set(files(base))
            gone = {p for p in _START if os.path.dirname(p) == LANG_DIR and counts(os.path.basename(p), base)}
            for p in sorted(here | gone):
                was, now = _START.get(p, ""), _stat(p)
                got = _data(p, base) if was == now else "edited while running: %s, %s" % (was, now)
                if got:
                    h.update(("%s\0%s\0" % (os.path.basename(p), got)).encode())
            _KEPT[base] = h.hexdigest()[:16]
        return _KEPT[base]


begin()
