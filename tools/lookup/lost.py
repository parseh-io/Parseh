# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT THE NEW LOOKUP LOSES at the Dictionary door, against the established one (docs/lookup-by-language.md "Nothing
lost").  Not shipped: tools/ never is.

    python tools/lookup/lost.py <code> [--forms FILE] [--out FILE]

For each form of the language's 2,000 (draw.py's forms/<code>.json under PARSEH_LOOKUP_WORK, or --forms: a draw.py
file, a reach run's .jsonl whose rows begin with the form, or one form a line), the door's entries
(owndict.entries(quoted=True), a word typed alone) by the established lookup and by the new one.  A form is LOST
where the established lookup answers it and either
  - the new one answers nothing, or
  - a headword the established lookup gives is not among the new one's (suis: suivre, the read of seed 1232).
A part of speech of a headword that stays is counted apart ("readings"), never as lost: the door shows the headword.
So is a form row's grammar ("notes": the door's "a form of X (ablative)") that the established lookup shows on an
entry both give and the new one leaves out.

PER DICTIONARY, ON THE PAGE (--page; the coordinator's ruling of 2026-12-26: every dictionary of a language is a
supported dictionary, none a fallback for another).  The Dictionary door's PAGE (dictdoor.search, a word typed
alone) under the established lookup and under the new one, each of its groups apart: a form is LOST FOR A SOURCE
where the established page showed an entry of that source and the new page shows none of it (Turkish evler: KeNet's
ev, the stop rule's blind spot until M41).  Counted per source beside the language's count; --bilingual passes the
door's flag (owndict's bilingual source too).

Prints one line of counts, and writes every lost form with what it lost to --out (default work/lost/<code>.json),
for the record's "lost" and for a reader to name each remaining loss's class.  The count was "a form left with no
answer" alone until 2026-12-25 and missed every headword taken from a form that still had one (M6)."""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common                                                  # noqa: E402


def forms_of(code, path):
    path = path or common.work("forms", "%s.json" % code)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if path.endswith(".json"):
        return [r["w"] for r in json.loads(text)["rows"]]
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line)[0] if line.startswith("[") else line)
    return out


def door(owndict, resolve, code, form, on, notes=False):
    with resolve.reader(code, on):
        es = owndict.entries(code, form, quoted=True)
    if notes:
        return {(e["id"], tuple(e.get("tags") or ())) for e in es if e.get("via") == "form"}
    return [(e["headword"], (e.get("pos") or "").lower()) for e in es]


def count(code, forms):
    _lookup, owndict = common.setup()
    import resolve
    answered, readings, notes, lost = 0, 0, 0, []
    for w in forms:
        old = door(owndict, resolve, code, w, False)
        if not old:
            continue
        answered += 1
        new = door(owndict, resolve, code, w, True)
        if [x for x in old if x not in new]:
            readings += 1
        on = door(owndict, resolve, code, w, True, notes=True)
        ids = {i for i, _t in on}
        if [x for x in door(owndict, resolve, code, w, False, notes=True) if x[1] and x[0] in ids and x not in on]:
            notes += 1
        gone = sorted({h for h, _p in old} - {h for h, _p in new})
        if not new or gone:
            lost.append({"form": w, "lost": gone, "established": old, "new": new})
    return {"code": code, "forms": len(forms), "answered": answered, "lost": len(lost),
            "readings_lost": readings, "notes_lost": notes, "rows": lost}


def page_sources(dictdoor, resolve, code, form, on):
    """{source: [headword, ...]} of the page's groups for `form` under the established (on False) or new lookup."""
    with resolve.reader(code, on):
        r = dictdoor.search(code, form)
    out = {}
    for e in r.get("entries") or ():
        out.setdefault(e.get("source") or "", []).append(e["headword"])
    return out


def count_sources(code, forms):
    _lookup, owndict = common.setup()
    import resolve
    import dictdoor
    lost, by = [], {}
    for w in forms:
        old = page_sources(dictdoor, resolve, code, w, False)
        if not old:
            continue
        new = page_sources(dictdoor, resolve, code, w, True)
        gone = sorted(s for s in old if old[s] and not new.get(s))
        if gone:
            for s in gone:
                by[s] = by.get(s, 0) + 1
            lost.append({"form": w, "sources_lost": gone, "established": old, "new": new})
    return {"code": code, "forms": len(forms), "lost_for_a_source": len(lost), "by_source": by, "rows": lost}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("code")
    ap.add_argument("--forms")
    ap.add_argument("--out")
    ap.add_argument("--page", action="store_true", help="per dictionary, on the page (dictdoor.search)")
    ap.add_argument("--bilingual", action="store_true", help="with --page: the door's bilingual source too")
    a = ap.parse_args(argv)
    if a.page:
        if a.bilingual:
            import owndict
            real = owndict.entries
            owndict.entries = lambda *x, **k: real(*x, **dict(k, bilingual=True))
        r = count_sources(a.code, forms_of(a.code, a.forms))
        out = a.out or common.work("lost", "%s.page.json" % a.code)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
        print("%s forms %d lost for a source %d %s -> %s" % (a.code, r["forms"], r["lost_for_a_source"],
                                                           json.dumps(r["by_source"]), out))
        return
    r = count(a.code, forms_of(a.code, a.forms))
    out = a.out or common.work("lost", "%s.json" % a.code)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    print("%s forms %d answered %d lost %d (a reading of a kept headword: %d; a form's grammar note: %d) -> %s" % (
        a.code, r["forms"], r["answered"], r["lost"], r["readings_lost"], r["notes_lost"], out))


if __name__ == "__main__":
    main()
