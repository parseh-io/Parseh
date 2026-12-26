# SPDX-License-Identifier: GPL-3.0-or-later
"""Written entries (a0.8.7, the trial): dictionary entries an LLM wrote ONCE, for heads no source on the computer
gives in English, shipped as plain data.  The one exception to "a meaning comes from a source": the owner reopened
it on condition it is measured before anything is kept (docs/glossing.md, B "Written entries").

What a written entry may do: fill an ABSENCE -- a head or a unit with no English from any source.  It never displaces
or reorders a meaning a source gives; the caller asks it only when no source gave English.  Every meaning carries
the mark `written`, so a page can say where it came from, and one switch removes them all.

The file, one per pair, `<code>-<gloss>.written.tsv` in DIR: a header line, then one row a head, tab-separated:
    head  pos  meanings (joined by " ; ", commonest first)  tag  class (a | b)  agreement
`head` as a dictionary writes it (Persian: the infinitive «دست کردن», a preposition pair as written, the ezafe
unwritten, کسی / چیزی standing for any one word); `tag` colloquial | vulgar | literary | empty; `class` a = a head a
dictionary defines in its own language only, b = a pair no source lists; `agreement` how the two writers agreed
("same first" or "first among"); `batch`, optional, the run that wrote the row (a file of six columns, and a row with
none, is `enum`, the first: the enumerated heads; `stage1` the Persian-definition batch), so a run can switch one
batch on alone (BATCHES).

THE STATE IN a0.8.7 -- OFF, AND NOT A ONE-LINE SWITCH.  Measured, and kept off: WRITTEN_ENTRIES False, DIR None,
BESIDE_SOURCES False, and no product code sets any of the three (only tests and the trial's tools do).  The files
ship (data/written/: ar, fa, hi, ja, tr into English; lib/release.py MUST_SHIP), but DIR names no folder, so even with
WRITTEN_ENTRIES True this module reads nothing.  Switching them on needs all three: DIR set to that folder (the
checkout's data/written/), WRITTEN_ENTRIES True (BESIDE_SOURCES too only if written senses beside sourced ones are
wanted), and the measurement of docs/glossing.md B "Written entries" passed on those files for each pair turned on --
the measure that kept it off in a0.8.7."""
import json
import os

import owndict

# OFF by default: written entries reach no gloss until this is turned on, and with it off nothing reads the file.
WRITTEN_ENTRIES = False
# Where the files are; None = nowhere (decided at the integration: where they ship).
DIR = None
# Which batches are read: None = every one; a set = those only ({"enum"}, {"stage1"}).
BATCHES = None
# A WRITTEN SENSE BESIDE SOURCED ONES (the written-senses database, a0.8.7): OFF by default, and nothing without
# WRITTEN_ENTRIES, its master.  On, glosslexicon reads a head's written entries even where a source gave it English:
# a sense of its own, last, or the meanings of the own sense its `own_sense` names (beside(), below).
BESIDE_SOURCES = False
COLUMNS = ("head", "pos", "meanings", "tag", "class", "agreement", "batch")
# The database's columns (agreed with lane distil 2026-12-24; ~/.cache/parseh-a087-distil/targeted/FORM.md), read by
# the header's names; a file of COLUMNS still reads.  form_of, proof, example: JSON cells.
DATABASE = ("head", "kind", "parts", "pos", "form_of", "meanings", "when", "own_sense", "proof", "tag", "teach",
            "example", "rank", "batch")
_JSON = ("form_of", "proof", "example")
FIRST = "enum"


def beside():
    """Is a written sense read beside sourced ones?"""
    return bool(WRITTEN_ENTRIES and BESIDE_SOURCES)


def stamp_part(code, gloss):
    """What sources_stamp holds of the written entries: '' while WRITTEN_ENTRIES is off (the stamp as it was), else
    the file's name, time and size, the BESIDE switch and the batches read, so a new band compiles the pair again."""
    if not WRITTEN_ENTRIES:
        return ""
    p = path_for(code, gloss) or ""
    try:
        st = os.stat(p)
        f = "%s:%d:%d" % (os.path.basename(p), st.st_mtime_ns, st.st_size)
    except OSError:
        f = ""
    return f + ("+beside" if BESIDE_SOURCES else "") + ("+b=" + ",".join(sorted(BATCHES)) if BATCHES is not None else "")

_cache = {}


def path_for(code, gloss):
    return os.path.join(DIR, "%s-%s.written.tsv" % (code, gloss)) if DIR else None


def _table(code, gloss):
    p = path_for(code, gloss)
    if not p or not os.path.isfile(p):
        return {}
    st = os.stat(p)
    key = (p, st.st_mtime_ns, st.st_size)
    if key not in _cache:
        rows = {}
        names = COLUMNS
        with open(p, encoding="utf-8") as fh:
            for n, line in enumerate(fh):
                cells = line.rstrip("\n").split("\t")
                if n == 0:
                    if "head" in cells and "meanings" in cells:
                        names = tuple(cells)        # by the header's names (the database's fourteen, or COLUMNS)
                    continue
                if names == COLUMNS and len(cells) < len(COLUMNS) - 1:
                    continue
                r = dict(zip(names, cells))
                if not r.get("head") or "meanings" not in r:
                    continue
                r["batch"] = r.get("batch") or FIRST
                r["meanings"] = [m.strip() for m in r["meanings"].split(";") if m.strip()]
                for k in _JSON:
                    try:
                        r[k] = json.loads(r[k]) if r.get(k) else None
                    except ValueError:
                        r[k] = None
                r["line"] = n
                if r["meanings"]:
                    rows.setdefault(owndict.fold(r["head"], code), []).append(r)
        _cache.clear()
        _cache[key] = rows
    return _cache[key]


def entries(code, gloss, head):
    """The written entries for `head` (any spelling owndict.fold meets): [{head, pos, meanings, tag, class,
    agreement, source: "written"}], or [] when the switch is off or there is no file."""
    if not WRITTEN_ENTRIES:
        return []
    return [dict(r, source="written") for r in _table(code, gloss).get(owndict.fold(head, code), ()) if _on(r)]


def _on(r):
    return BATCHES is None or r["batch"] in BATCHES


def heads(code, gloss):
    """The pair's whole table, for a caller that matches heads itself (units' joiner): {folded head: [rows as
    entries() gives them]}, or {} when the switch is off or there is no file."""
    if not WRITTEN_ENTRIES:
        return {}
    out = {k: [dict(r, source="written") for r in v if _on(r)] for k, v in _table(code, gloss).items()}
    return {k: v for k, v in out.items() if v}


def units(code, gloss, word):
    """A unit found from any of its parts: every written entry of more than one word whose `parts` (or, without
    them, its head's words), folded, hold `word` folded: [rows as entries() gives them], or [] while off."""
    f = owndict.fold(word, code)
    if not f:
        return []
    out = []
    for rows in heads(code, gloss).values():
        for r in rows:
            parts = (r.get("parts") or "").split() or owndict.fold_words(r["head"], code)
            if len(owndict.fold_words(r["head"], code)) > 1 and f in [owndict.fold(x, code) for x in parts]:
                out.append(r)
    return out


def write(path, rows):
    """Write a file of `rows` (dicts with COLUMNS; meanings a list)."""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\t".join(COLUMNS) + "\n")
        for r in rows:
            cells = [r.get(c) or "" for c in COLUMNS]
            cells[2] = " ; ".join(r.get("meanings") or ())
            fh.write("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in cells) + "\n")
