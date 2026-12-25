# SPDX-License-Identifier: GPL-3.0-or-later
"""WHOSE WORDS PARSEH'S OWN GLOSSING TOOK (a0.8.7, the coordinator's ruling of 12-25).

    glosscredits.of_record(rec, code) -> [{"key", "name", "by"?, "home"?, "licence"?, "note"?}]

Where Parseh glossed a book or a video itself, its glossing.json (lib/glossjob.py) keeps each word's chosen sense by
where it stands: an own dictionary's sense as {"source": "<code>.<key>", "entry": "<code>.<key>:<n>", "line"} (or,
before entries, {"source", "definition"}, its words), a bilingual dictionary's as {"source": "bilingual", "entry",
"line", "dict": "<the dictionary file's code>"}.  The equivalents Parseh wrote into the text came from those
dictionaries, under their licences, so wherever the record goes the sources go with it, each with its credit:

  - a bundle writes them into parseh-bundle.json (lib/bundle.py), where a person opening the zip reads them;
  - the reader and the player draw them in one line at the end of the book and under the transcript, read through
    the doubt door (lib/glossdoubt.py marks), on a computer and on a device, where the record came by sync and the
    credits are worked out again from its keys against this install's lib/languages.json.

A source is credited whether the record holds its words or only points into it: a gloss chosen from an entry names
where the entry came from.  The credit is always the dictionaries' own function's, never copied: owndict.credit for
an own source, glosslexicon.dict_credit for a bilingual one.  A record with no "dict" on a bilingual sense (written
before the key) is read as the book's own language's dictionary.  A book glossed by an LLM or by the person has no
such record, and no line: Parseh copied nothing into it.

A source marked "derive": false (owndict.whole_only) is never derived from; a record naming it is a fault, and
ValueError says so rather than let its words travel under a line that would look like a licence."""
import json
import os

RECORD = "glossing.json"


def _senses(node, out):
    """Every kept sense in a record: a dict with a string "source" beside an "entry" or a "definition"."""
    if isinstance(node, dict):
        if isinstance(node.get("source"), str) and ("entry" in node or "definition" in node):
            out.append(node)
        for v in node.values():
            _senses(v, out)
    elif isinstance(node, list):
        for v in node:
            _senses(v, out)
    return out


def _bilingual_credit(code):
    try:
        import glosslexicon
    except ImportError:
        return None
    f = getattr(glosslexicon, "dict_credit", None)
    return f(code) if callable(f) else None


def of_record(rec, code):
    """-> the credits of the sources a glossing record took from, own ones first in the order of their keys, then
    the bilingual dictionaries; [] where it names none."""
    import owndict
    own, bil = {}, {}
    for s in _senses(rec, []):
        src = s["source"]
        entry = s.get("entry") if isinstance(s.get("entry"), str) else ""
        cr = next((c for c in (owndict.credit(entry), owndict.credit(src)) if c is not None), None)
        if cr is not None:
            if owndict.whole_only(cr["key"]):
                raise ValueError("this glossing record names %s, a dictionary Parseh never derives from" % cr["key"])
            own.setdefault(cr["key"], cr)
            continue
        if src == "bilingual" or "dict" in s:
            d = s.get("dict") if isinstance(s.get("dict"), str) and s.get("dict") else code
            if d and d not in bil:
                bil[d] = _bilingual_credit(d)
    return [own[k] for k in sorted(own)] + [bil[k] for k in sorted(bil) if bil[k]]


def of(surface, where):
    """The credits of a book's or a video's glossing.json, [] without one (or with one that cannot be read)."""
    p = os.path.join(where, RECORD)
    if not os.path.isfile(p):
        return []
    try:
        with open(p, encoding="utf-8") as f:
            rec = json.load(f)
    except (OSError, ValueError):
        return []
    import glossjob
    code = glossjob.language_of(surface, where)[0]
    return of_record(rec, code)
