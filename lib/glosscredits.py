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
import sys

RECORD = "glossing.json"
# THE PRINTED BOOK'S LINE (a0.8.7): written by the build beside main.tex, printed by lib/frank-preamble.tex after the
# last chapter.  A dotfile with no .tex ending: sync skips it (syncunits._skip), a bundle does not carry it
# (bundle._owned takes a book's *.tex), and nothing that reads a book's chapters takes it for one.
TEX = ".glossing-credits"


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


def tex(credits):
    """The printed book's paragraph for these credits (LaTeX, for lib/frank-preamble.tex's \\AtEndDocument): "Words
    from: <name, linked to its home>, by <whose> · <licence>; ...", in the document's English (left to right in a
    right-to-left book), at footnote size in the gloss colour, ragged, on the page where the text ends."""
    import texesc
    parts = []
    for c in credits:
        name = texesc.escape(c.get("name") or c.get("key") or "")
        if c.get("home"):
            url = c["home"].replace("\\", "/").replace("#", "\\#").replace("%", "\\%")
            name = "\\href{%s}{%s}" % (url, name)
        tail = (", by " + texesc.escape(c["by"]) if c.get("by") else "") + \
               (" · " + texesc.escape(c["licence"]) if c.get("licence") else "") + \
               (" (" + texesc.escape(c["note"]) + ")" if c.get("note") else "")
        parts.append(name + tail)
    return ("% written by lib/glosscredits.py from glossing.json at each build: whose dictionaries Parseh's own\n"
            "% glossing took this book's words from.  Not the book's: never edit it, never carry it.\n"
            "\\par\\vspace{2\\baselineskip}\n"
            "{\\begin{otherlanguage}{\\FrankRomanLang}\\raggedright\\footnotesize\\color{gloss}%\n"
            "Words from: " + "; ".join(parts) + "\\par\\end{otherlanguage}}\n")


def write_tex(book_dir):
    """Write the book's TEX from its glossing record -> True; with no record, or one that names no dictionary, no
    file (one left from before is removed) -> False, and the PDF is as it was before a0.8.7."""
    p = os.path.join(book_dir, TEX)
    try:
        got = of("book", book_dir)
    except ValueError:
        got = []                    # a record naming a source never derived from: the bundle refuses it, not the PDF
    if not got:
        if os.path.exists(p):
            os.remove(p)
        return False
    body = tex(got)
    try:
        with open(p, encoding="utf-8") as f:
            if f.read() == body:
                return True         # as it was: its time not moved, a cached PDF kept
    except OSError:
        pass
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        f.write(body)
    os.replace(p + ".tmp", p)
    return True


if __name__ == "__main__":                       # build.sh: python3 lib/glosscredits.py --tex <book>
    if len(sys.argv) == 3 and sys.argv[1] == "--tex":
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        write_tex(sys.argv[2])
    else:
        sys.exit("usage: glosscredits.py --tex <book directory>")
