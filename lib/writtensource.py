# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WRITTEN DATABASE AS A DICTIONARY OF ITS OWN (a0.8.7, lane written-use; the owner, 2026-12-26: "words must use
the database ... it's additional dictionary entries no? (I mean both vocabulary within books and videos as well as the
dictdoor)").

The written database (docs/written-database.md) is a shipped file per pair, data/written/<code>-<gloss>.written.tsv:
entries an AI model wrote once and a second model checked, for heads whose meaning the dictionaries on the computer do
not give in the gloss language.  THE FILE IS THE WHOLE DECLARATION: a new file, or a larger one, reaches every place
with no change of code and no list of languages (files()).  This module makes it ONE MORE DICTIONARY SOURCE, read through lib/owndict.py like the
language's own dictionaries: owndict's source of format "written", key "written-<gloss>" ("fa.written-en"), whose connection is
an in-memory SQLite in owndict's own schema compiled here from the file, so every reader owndict has (entries, entry,
starting, units, multiword, the resolver) reads it unchanged.

TWO FACTS, KEPT APART.  *Shown as a source* is this module: the shipped file, read from SHIPPED, asked for by name
(owndict's written=True) by the Dictionary door, the word panel and Vocabulary of books and videos, and the Words
door's pack builder.  *Used by the glossing engine* is lib/written.py's WRITTEN_ENTRIES and DIR, off, untouched here:
owndict's default sources never include this one, so the engine, which never asks for it, reads nothing of it.

WHAT IS DATA.  Which languages have the source, and in which gloss language: the files' names.  Its name, what it is,
its credit and licence, the collections an example may be quoted from, and a head's placeholder words per language:
data/written/source.json, one record for all files.  Nothing here names a word.

AN ENTRY'S ID IS WHAT THE ROW IS (entry_id): kept through rows added, re-sorted, a meaning mended.

AN ENTRY, AS OWNDICT GIVES IT.  A row becomes one entry: its head (kind word | phrase | idiom | proverb |
compound-verb; its pos in UD's lower case), ONE sense whose definition is the meanings as the row writes them, joined
"; ", its `when` as the sense's note (`gov`), its tag (colloquial, literary, vulgar) and, for a row that reads a
form (form_of), "form of <lemma>: <tags>" as labels; the example sentence with its human translation, credited to
its collection, only where that collection is one the record names (a sentence of the pilot's prose or of an unnamed
table is left out, the entry kept).  An entry of several words has its parts, so the units of a word find it.
A head whose proof names its spelling in another script (Chinese) is found by that one too: a redirect to the head,
as a dictionary's page that only sends to another.
"""
import hashlib
import json
import os
import sqlite3
import sys
import threading

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

SHIPPED = os.path.join(ROOT, "data", "written")    # where the files ship; a test points it elsewhere
SUFFIX = ".written.tsv"                            # <code>-<gloss>.written.tsv: THE FILE IS THE WHOLE DECLARATION
RECORD = "source.json"
_LOCAL = threading.local()
_RECORD = {}


def files(code=None):
    """{(code, gloss): path} of every file in SHIPPED, or of one language's (a variety's key reads its language's):
    the language and the language its meanings are written in, both read from the file's name, nothing else."""
    base = (code or "").split("-")[0]
    try:
        names = sorted(os.listdir(SHIPPED))
    except OSError:
        return {}
    out = {}
    for n in names:
        if not n.endswith(SUFFIX):
            continue
        c, _, g = n[:-len(SUFFIX)].partition("-")
        if c and g and (not base or c == base) and os.path.isfile(os.path.join(SHIPPED, n)):
            out[(c, g)] = os.path.join(SHIPPED, n)
    return out


def glosses(code):
    """The languages `code`'s files explain it in, sorted: ["en"] today for the five with a file."""
    return sorted(g for (_c, g) in files(code))


def path_for(code, gloss):
    """The file of the pair, or None where there is none."""
    return files(code).get(((code or "").split("-")[0], gloss))


def languages_with():
    return sorted({c for (c, _g) in files()})


KEY = "written"              # the record's key (data/written/source.json): a source is "written-<gloss>"


def is_key(name):
    """Is a source key one of the written files' ("written-en")?  Asked of every key owndict reads: the record is
    not opened for it."""
    return bool(name) and name.startswith(KEY + "-")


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


def source(code, gloss):
    """The source as owndict declares one, for the pair's file: {"key": "written-<gloss>", "format": "written",
    "gloss", "name", "what", "explained_in": the gloss, "credit", "file"}; None where the pair has no file."""
    p = path_for(code, gloss)
    r = record()
    if not p or r.get("key") != KEY:
        return None
    import languages
    L = languages.LANGS.get((code or "").split("-")[0])
    what = r.get("what") or ""
    if "%s" in what:
        what = what % (L.name if L else code)
    return {"key": "%s-%s" % (r["key"], gloss), "format": r.get("format") or "written", "gloss": gloss,
            "name": r.get("name") or r["key"], "what": what, "explained_in": gloss,
            "credit": dict(r.get("credit") or {}), "file": p}


def sources_of(code, gloss=None):
    """Every file's source of `code`, or the one pair's for a gloss: [] where there is none."""
    gs = [gloss] if gloss else glosses(code)
    return [x for x in (source(code, g) for g in gs) if x]


def stamp(code, gloss):
    """What a pack built from the pair's file records of it: {"rows", "digest"} (the digest of its bytes, the same on
    every computer), or None where there is no file."""
    p = path_for(code, gloss)
    if not p:
        return None
    h = hashlib.sha256()
    n = 0
    with open(p, "rb") as f:
        for line in f:
            h.update(line)
            n += 1
    return {"rows": max(0, n - 1), "digest": h.hexdigest()[:16]}


def fold(word, code):
    """A head folded as the source's index folds it (owndict's own fold), for a caller that reads no dictionary."""
    import owndict
    return owndict.fold(word, code)


def entry_id(r):
    """AN ENTRY'S ID, KEPT THROUGH GROWTH: a number from the digest of what the row is -- its head, kind, part of
    speech, and its band (`batch`) and `rank`, which the ledger keeps for ever (docs/written-database.md, "What a
    recount keeps") -- never its place in the file, so rows added, re-sorted or a meaning mended leave every id as it
    was.  48 bits: owndict's ids are numbers."""
    k = "\t".join((r.get("head") or "", r.get("kind") or "", (r.get("pos") or "").upper(), r.get("batch") or "",
                    r.get("rank") or ""))
    return int(hashlib.sha256(k.encode("utf-8")).hexdigest()[:12], 16)


def credit():
    """{"name", "by", "short", "licence", "home"}: the one credit, the same wherever an entry of this source is shown;
    `by` whole where a person goes to read it (the Dictionary's section, Licences), `short` its one line for a panel."""
    r = record()
    c = r.get("credit") or {}
    return {"name": r.get("name") or "", "by": c.get("by") or "", "short": c.get("short") or "",
            "licence": c.get("licence") or "", "home": c.get("home") or ""}


def rows(code, gloss, dropped=None):
    """The pair's file rows as dicts (JSON cells read, `line` its line in the file), in file order; [] where there is
    no file.  A row with no head or no meanings is left out, and named in `dropped` (a list) with its reason."""
    p = path_for(code, gloss)
    if not p:
        return []
    out = []
    with open(p, encoding="utf-8") as fh:
        names = None
        for no, line in enumerate(fh, 1):
            cells = line.rstrip("\n").split("\t")
            if names is None:
                names = cells
                continue
            r = dict(zip(names, cells), line=no)
            if not r.get("head") or not r.get("meanings"):
                if dropped is not None:
                    dropped.append({"line": no, "head": r.get("head") or "", "why": "no head" if not r.get("head")
                                    else "no meanings"})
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
    return {"id": entry_id(r), "word": r["head"], "pos": (r.get("pos") or "").lower(), "kind": kind, "page": r["head"],
            "senses": [{"gloss": "; ".join(meanings), "labels": labels, "gov": r.get("when") or "",
                        "examples": _example(r, named)}]}


def other_spellings(r):
    """The row's head in the language's other scripts, as its proof says them (`scripts`: a Chinese word's traditional
    and simplified spellings, written only where the pair is sure: tools/written/scripts.py); [] for every other row."""
    got = (r.get("proof") or {}).get("scripts") if isinstance(r.get("proof"), dict) else None
    return [v for v in (got or {}).values() if isinstance(v, str) and v and v != r["head"]] if isinstance(got, dict) else []


def _compile(code, gloss, p):
    import owndict
    named = record().get("examples_from") or {}
    w = owndict.Writer(":memory:", code)
    w.gloss_max = 10 ** 6                       # written whole: an entry is never cut
    dropped, seen = [], {}
    for r in rows(code, gloss, dropped):
        e = entry_of(r, code, named)
        if e["id"] in seen:
            dropped.append({"line": r["line"], "head": r["head"], "why": "the same id as line %d" % seen[e["id"]]})
            continue
        if w.add(e):
            seen[e["id"]] = r["line"]
            for other in other_spellings(r):
                w.redirect(other, r["head"])
        else:
            dropped.append({"line": r["line"], "head": r["head"], "why": "nothing left of its head once folded"})
    c = w.close({"name": record().get("name") or "", "format": "written", "rules": str(owndict.OWN_RULES),
                 "source": os.path.basename(p), "gloss": gloss,
                 "dropped": json.dumps(dropped, ensure_ascii=False)}, keep=True)
    return c


def dropped(code, gloss):
    """The rows of the pair's file the source left out, each {"line", "head", "why"}: [] for every shipped file."""
    c = connection(code, gloss)
    if c is None:
        return []
    return json.loads(dict(c.execute("SELECT key, value FROM meta")).get("dropped") or "[]")


def connection(code, gloss):
    """The pair's file compiled into owndict's schema, in memory, one per thread and per state of the file; None
    where the pair has no file."""
    p = path_for(code, gloss)
    if not p:
        return None
    st = os.stat(p)
    st_ = (p, st.st_mtime_ns, st.st_size)
    have = getattr(_LOCAL, "map", None)
    if have is None:
        have = _LOCAL.map = {}
    got = have.get((code, gloss))
    if got and got[0] == st_:
        return got[1]
    c = _compile(code, gloss, p)
    have[(code, gloss)] = (st_, c)
    return c
