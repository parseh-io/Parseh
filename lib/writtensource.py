# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WRITTEN DATABASE AS A DICTIONARY OF ITS OWN (a0.8.7, lane written-use; the owner, 2026-12-26: "words must use
the database ... it's additional dictionary entries no? (I mean both vocabulary within books and videos as well as the
dictdoor)").

The written database (docs/written-database.md) is a shipped file per language, data/written/<code>-en.written.tsv:
entries an AI model wrote once and a second model checked, for heads whose meaning the dictionaries on the computer do
not give in English.  This module makes it ONE MORE DICTIONARY SOURCE, read through lib/owndict.py like the
language's own dictionaries: owndict's source of format "written", key "written" ("fa.written"), whose connection is
an in-memory SQLite in owndict's own schema compiled here from the file, so every reader owndict has (entries, entry,
starting, units, multiword, the resolver) reads it unchanged.

TWO FACTS, KEPT APART.  *Shown as a source* is this module: the shipped file, read from SHIPPED, asked for by name
(owndict's written=True) by the Dictionary door, the word panel and Vocabulary of books and videos, and the Words
door's pack builder.  *Used by the glossing engine* is lib/written.py's WRITTEN_ENTRIES and DIR, off, untouched here:
owndict's default sources never include this one, so the engine, which never asks for it, reads nothing of it.

WHAT IS DATA.  Which languages have the source: those with a file.  Its name, what it is, its credit and licence, the
language its meanings are in, and the collections an example may be quoted from: data/written/source.json, one record
for all languages.  Nothing here names a word.

AN ENTRY, AS OWNDICT GIVES IT.  A row becomes one entry: its head (kind word | phrase | idiom | proverb |
compound-verb; its pos in UD's lower case), ONE sense whose definition is the meanings as the row writes them, joined
"; ", its `when` as the sense's note (`gov`), its tag (colloquial, literary, vulgar) and, for a row that reads a
form (form_of), "form of <lemma>: <tags>" as labels; the example sentence with its human translation, credited to
its collection, only where that collection is one the record names (a sentence of the pilot's prose or of an unnamed
table is left out, the entry kept).  An entry of several words has its parts, so the units of a word find it.
"""
import json
import os
import sqlite3
import sys
import threading

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

SHIPPED = os.path.join(ROOT, "data", "written")    # where the files ship; a test points it elsewhere
GLOSS = "en"                                       # the language the meanings are written in (every file is <code>-en)
RECORD = "source.json"
_LOCAL = threading.local()
_RECORD = {}


def path_for(code):
    """The shipped file of `code` (a variety's key reads its language's), or None where there is none."""
    base = (code or "").split("-")[0]
    p = os.path.join(SHIPPED, "%s-%s.written.tsv" % (base, GLOSS))
    return p if base and os.path.isfile(p) else None


def languages_with():
    try:
        names = os.listdir(SHIPPED)
    except OSError:
        return []
    suffix = "-%s.written.tsv" % GLOSS
    return sorted(n[:-len(suffix)] for n in names if n.endswith(suffix))


def record():
    """data/written/source.json, read once per change: {"key", "format", "name", "what", "explained_in", "credit",
    "examples_from"}; {} where it is missing."""
    p = os.path.join(SHIPPED, RECORD)
    try:
        st = os.stat(p)
    except OSError:
        return {}
    stamp = (p, st.st_mtime_ns, st.st_size)
    if _RECORD.get("stamp") != stamp:
        with open(p, encoding="utf-8") as f:
            r = json.load(f)
        _RECORD.clear()
        _RECORD.update(stamp=stamp, record={k: v for k, v in r.items() if not k.startswith("_")})
    return dict(_RECORD["record"])


def source(code):
    """The source as owndict declares one, for a language with a file: {"key": "written", "format": "written",
    "name", "what", "explained_in", "credit", "file"}; None where the language has no file."""
    p = path_for(code)
    r = record()
    if not p or not r.get("key"):
        return None
    import languages
    L = languages.LANGS.get((code or "").split("-")[0])
    what = r.get("what") or ""
    if "%s" in what:
        what = what % (L.name if L else code)
    return {"key": r["key"], "format": r.get("format") or "written", "name": r.get("name") or r["key"], "what": what,
            "explained_in": r.get("explained_in") or GLOSS, "credit": dict(r.get("credit") or {}), "file": p}


def credit():
    """{"name", "by", "licence", "home"}: the one credit, the same wherever an entry of this source is shown."""
    r = record()
    c = r.get("credit") or {}
    return {"name": r.get("name") or "", "by": c.get("by") or "", "licence": c.get("licence") or "",
            "home": c.get("home") or ""}


def rows(code):
    """The file's rows as dicts (JSON cells read), in file order; [] where there is no file."""
    p = path_for(code)
    if not p:
        return []
    out = []
    with open(p, encoding="utf-8") as fh:
        names = None
        for line in fh:
            cells = line.rstrip("\n").split("\t")
            if names is None:
                names = cells
                continue
            r = dict(zip(names, cells))
            if not r.get("head") or not r.get("meanings"):
                continue
            for k in ("form_of", "proof", "example"):
                try:
                    r[k] = json.loads(r[k]) if r.get(k) else None
                except ValueError:
                    r[k] = None
            out.append(r)
    return out


def _example(r, named):
    ex = r.get("example") or {}
    coll = (ex.get("id") or "").split(":")[0]
    if not ex.get("text") or coll not in named:
        return []
    return [{"text": ex["text"], "ref": "%s, %s" % (named[coll], ex["id"]), "trans": ex.get("trans") or ""}]


def entry_of(r, code, named):
    """One row as owndict.Writer.add takes an entry."""
    labels = [r["tag"]] if r.get("tag") else []
    fo = r.get("form_of") or {}
    if fo.get("lemma"):
        labels.append("form of %s%s" % (fo["lemma"], (": " + ", ".join(fo.get("tags") or [])) if fo.get("tags") else ""))
    meanings = [m.strip() for m in r["meanings"].split(";") if m.strip()]
    kind = r.get("kind") or "word"
    import owndict
    if kind not in owndict.KINDS:
        kind = "phrase" if " " in r["head"].strip() else "word"
    return {"word": r["head"], "pos": (r.get("pos") or "").lower(), "kind": kind, "page": r["head"],
            "senses": [{"gloss": "; ".join(meanings), "labels": labels, "gov": r.get("when") or "",
                        "examples": _example(r, named)}]}


def _compile(code, p):
    import owndict
    named = record().get("examples_from") or {}
    w = owndict.Writer(":memory:", code)
    w.gloss_max = 10 ** 6                       # written whole: an entry is never cut
    n = 0
    for r in rows(code):
        if w.add(entry_of(r, code, named)):
            n += 1
    c = w.close({"name": record().get("name") or "", "format": "written", "rules": str(owndict.OWN_RULES),
                 "source": os.path.basename(p)}, keep=True)
    return c


def connection(code):
    """The language's file compiled into owndict's schema, in memory, one per thread and per state of the file;
    None where the language has no file."""
    p = path_for(code)
    if not p:
        return None
    st = os.stat(p)
    stamp = (p, st.st_mtime_ns, st.st_size)
    have = getattr(_LOCAL, "map", None)
    if have is None:
        have = _LOCAL.map = {}
    got = have.get(code)
    if got and got[0] == stamp:
        return got[1]
    c = _compile(code, p)
    have[code] = (stamp, c)
    return c
