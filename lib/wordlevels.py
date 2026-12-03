# SPDX-License-Identifier: GPL-3.0-or-later
"""A CEFR list a person imports for a language, and the names it gives the Words door's levels (a0.8.0, lane I).

THE LEVELS ARE NOT CEFR LEVELS.  The door's levels are bands of rarity (lib/wordpack.py BAND_EDGES): level 1 the
500 commonest words of the pair, level 2 the next thousand, and so on.  They are called Level 1 to Level 6 and
claim nothing more (the owner's decision of 2 December 2026).  CEFR names appear only when the person has given
Parseh a CEFR list for the language -- a file of their own (a textbook's, a school's, an exam board's word list):
nothing such is shipped or fetched, because the free lists are few, uneven and each tied to one course.

THE LIST NAMES THE BANDS, IT MOVES NOTHING.  Each band keeps its cut by rank and its words; the list only says
what to call it: the CEFR level most of the band's listed words carry ("Level 2 · A2").  A band with fewer than
NAME_MIN listed words keeps its plain name, since a handful of words is no evidence about five hundred.  Two
bands may get the same name (a list that stops at B1 calls every rarer band B1, or nothing): what is said is
what the person's list says, no more.  So the pack is never built again for a list: the names are worked out
when the page asks, from the pack's words and forms and the list as it is now.

WHERE IT LIVES.  corpus/<key>.cefr.txt, one per LANGUAGE (Italian's list names the levels of Italian-English
and Italian-Persian alike), beside the frequency list (corpus/<key>.freq.txt): local, never synced, like the
rest of corpus/.  It is written in one form whatever came in: a comment line saying where it came from, then
"word<TAB>level" a line.

WHAT IS READ.  Plain text, CSV or TSV, a word and a level A1 to C2 a line, the two in either order, other columns
(a part of speech, a translation) let be; a header line tolerated; a level written "a2", "A2.1" or "A2+" read as
A2.  A line with no level, or two different ones, is refused and said, never guessed at.  A word listed at two
levels (a list by senses) keeps the lower.
"""
import io
import os
import re
import sqlite3
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import corpus                                                  # noqa: E402
import languages                                               # noqa: E402

CEFR = ("A1", "A2", "B1", "B2", "C1", "C2")
NAME_MIN = 20                    # listed words a band needs before the list may name it
MAX_BYTES = 4 * 1024 * 1024      # a word list is kilobytes; anything near this is not one
REFUSED_SHOWN = 50               # refused lines handed back to the page, the rest only counted
LEVEL_RE = re.compile(r"^(?:cefr[ :_-]?)?([abc])\s?([12])(?:[.+][0-9]?|\+)?$", re.I)


class ListError(ValueError):
    """A file that is no CEFR list at all, said in words."""


def path_for(code):
    """corpus/<key>.cefr.txt (asked each time: a test points CORPUS_DIR elsewhere)."""
    return os.path.join(corpus.CORPUS_DIR, "%s.cefr.txt" % languages.get_or_default(code).key)


def level_of(field):
    """"A2" for a field that is a CEFR level ("a2", "A2.1", "A2+", "CEFR A2"), else None."""
    m = LEVEL_RE.match(field.strip().strip('"\'').strip())
    return (m.group(1).upper() + m.group(2)) if m else None


def _fields(line):
    """A line cut into its fields: by tab, else semicolon, else comma (a CSV's quotes taken off), else spaces."""
    for sep in ("\t", ";", ","):
        if sep in line:
            return [f.strip().strip('"').strip() for f in line.split(sep)], sep
    return line.split(), " "


def parse(text):
    """The list in `text` -> {"entries": {word: level}, "read": lines read, "refused": [{"line", "text", "why"}],
    "refused_count"}.  Blank lines and lines starting with # are not counted; the first line is a header when it
    holds no level."""
    entries, refused, read, nref = {}, [], 0, 0
    first = True
    for n, raw in enumerate(text.lstrip("﻿").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        fields, sep = _fields(line)
        levels = [lv for lv in (level_of(f) for f in fields) if lv]
        words = [f for f in fields if f and not level_of(f)]
        if first:
            first = False
            if not levels:
                continue                                    # a header: "word,level", "lemma\tCEFR" ...
        read += 1
        why = ""
        if not levels:
            why = "no level A1 to C2"
        elif len(set(levels)) > 1:
            why = "two levels (%s)" % ", ".join(sorted(set(levels)))
        elif not words:
            why = "no word"
        if why:
            nref += 1
            if len(refused) < REFUSED_SHOWN:
                refused.append({"line": n, "text": raw[:120], "why": why})
            continue
        # spaces join the words of a phrase ("give up A2"); a column-separated line's word is its first column
        word = " ".join(words) if sep == " " else words[0]
        lv = levels[0]
        if word not in entries or CEFR.index(lv) < CEFR.index(entries[word]):
            entries[word] = lv
    return {"entries": entries, "read": read, "refused": refused, "refused_count": nref}


def _folder(code):
    """The language's own folding, the pack's (lib/wordpack.py _Builder.fold / fold_head), so a listed word
    meets the word the pack ranks: case, marks and the script's variants folded alike."""
    import lookup
    L = languages.get_or_default(code)

    def fold(w):
        if L.spaced and " " in w.strip():
            return " ".join(x for x in (lookup._fold(lookup._bare(p, L), L) for p in w.split()) if x)
        return lookup._fold(lookup._bare(w, L), L)
    return fold


def load(code):
    """The imported list of `code` as {word as written: level}, {} where there is none."""
    p = path_for(code)
    if not os.path.isfile(p):
        return {}
    out = {}
    with io.open(p, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            w, _, lv = line.rstrip("\n").partition("\t")
            if w and lv in CEFR:
                out[w] = lv
    return out


def about(code):
    """{"have", "name", "imported", "words"}: what the page says of the list here."""
    p = path_for(code)
    if not os.path.isfile(p):
        return {"have": False}
    name, when = "", ""
    with io.open(p, encoding="utf-8") as fh:
        head = fh.readline()
    m = re.match(r"^# CEFR list imported from (.*) on (\d{4}-\d{2}-\d{2})$", head.rstrip("\n"))
    if m:
        name, when = m.group(1), m.group(2)
    return {"have": True, "name": name, "imported": when, "words": len(load(code))}


def _pack_words(code, gloss):
    """(key -> level, form -> key) of the pair's pack, or None where there is no pack to read."""
    import wordpack
    c = wordpack.open(code, gloss)
    if c is None:
        return None
    try:
        levels = {r[0]: r[1] for r in c.execute("SELECT key, level FROM word")}
        forms = {}
        for f, k in c.execute("SELECT form, key FROM form"):
            forms.setdefault(f, k)
        return levels, forms
    except sqlite3.Error:
        return None
    finally:
        c.close()


def _match(entries, fold, pack):
    """{pack key: level} for the listed words the pack holds, by headword or by a form of it."""
    levels, forms = pack
    out = {}
    for w, lv in entries.items():
        f = fold(w)
        key = f if f in levels else forms.get(f)
        if key is None:
            continue
        if key not in out or CEFR.index(lv) < CEFR.index(out[key]):
            out[key] = lv
    return out


def import_list(code, text, name="", gloss=None):
    """Read `text` as a CEFR list for `code` and keep it (replacing any before).  -> {"read", "kept", "matched",
    "refused", "refused_count", "about"}: `matched` counts the listed words the pair's pack (code, gloss) holds,
    None where there is no pack to count against.  ListError when nothing in it is a word and a level."""
    languages.get(code)                                     # KeyError: no such language
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ListError("this file is %.1f MB: a word list is far smaller, so it is not read"
                        % (len(text.encode("utf-8")) / 1e6))
    got = parse(text)
    if not got["entries"]:
        raise ListError("no line of this file holds a word and a level A1 to C2" +
                        (": %d lines were read, none of them" % got["read"] if got["read"] else ""))
    name = re.sub(r"[\r\n\t]+", " ", str(name or "a file")).strip()[:120] or "a file"
    os.makedirs(corpus.CORPUS_DIR, exist_ok=True)
    p = path_for(code)
    with io.open(p + ".part", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# CEFR list imported from %s on %s\n" % (name, time.strftime("%Y-%m-%d")))
        for w in sorted(got["entries"], key=lambda w: (CEFR.index(got["entries"][w]), w)):
            fh.write("%s\t%s\n" % (w.replace("\t", " "), got["entries"][w]))
    os.replace(p + ".part", p)
    matched = None
    pack = _pack_words(code, gloss) if gloss else None
    if pack is not None:
        matched = len(_match(got["entries"], _folder(code), pack))
    return {"read": got["read"], "kept": len(got["entries"]), "matched": matched,
            "refused": got["refused"], "refused_count": got["refused_count"], "about": about(code)}


def remove(code):
    """Take the language's list off disk.  -> whether there was one."""
    p = path_for(code)
    if os.path.isfile(p):
        os.unlink(p)
        return True
    return False


_CACHE = {}


def band_names(code, gloss):
    """{"have": bool, "matched": listed words the pack holds, "bands": {level: {"cefr": "A2" | None, "listed": n,
    "counts": {cefr: n}}}} for the pair's pack and the language's list.  `cefr` is the level most of the band's
    listed words carry (the lower on a tie), None for a band with fewer than NAME_MIN of them.  Worked out from
    the files as they are now, remembered until either changes."""
    p = path_for(code)
    if not os.path.isfile(p):
        return {"have": False, "matched": 0, "bands": {}}
    import wordpack
    pp = wordpack.path_for(code, gloss)
    try:
        stamp = (os.path.getmtime(p), os.path.getsize(p), os.path.getmtime(pp), os.path.getsize(pp))
    except OSError:
        return {"have": True, "matched": 0, "bands": {}}
    key = (languages.get_or_default(code).key, gloss)
    hit = _CACHE.get(key)
    if hit and hit[0] == stamp:
        return hit[1]
    pack = _pack_words(code, gloss)
    if pack is None:
        return {"have": True, "matched": 0, "bands": {}}
    matched = _match(load(code), _folder(code), pack)
    bands = {}
    for k, lv in matched.items():
        b = bands.setdefault(pack[0][k], {"cefr": None, "listed": 0, "counts": {}})
        b["listed"] += 1
        b["counts"][lv] = b["counts"].get(lv, 0) + 1
    for b in bands.values():
        if b["listed"] >= NAME_MIN:
            b["cefr"] = max(CEFR, key=lambda c: (b["counts"].get(c, 0), -CEFR.index(c)))
    out = {"have": True, "matched": len(matched), "bands": bands}
    _CACHE[key] = (stamp, out)
    return out
