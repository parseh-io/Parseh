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


def door(owndict, resolve, code, form, on):
    with resolve.reader(code, on):
        return [(e["headword"], (e.get("pos") or "").lower()) for e in owndict.entries(code, form, quoted=True)]


def count(code, forms):
    _lookup, owndict = common.setup()
    import resolve
    answered, readings, lost = 0, 0, []
    for w in forms:
        old = door(owndict, resolve, code, w, False)
        if not old:
            continue
        answered += 1
        new = door(owndict, resolve, code, w, True)
        if [x for x in old if x not in new]:
            readings += 1
        gone = sorted({h for h, _p in old} - {h for h, _p in new})
        if not new or gone:
            lost.append({"form": w, "lost": gone, "established": old, "new": new})
    return {"code": code, "forms": len(forms), "answered": answered, "lost": len(lost),
            "readings_lost": readings, "rows": lost}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("code")
    ap.add_argument("--forms")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    r = count(a.code, forms_of(a.code, a.forms))
    out = a.out or common.work("lost", "%s.json" % a.code)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    print("%s forms %d answered %d lost %d (a reading of a kept headword: %d) -> %s" % (
        a.code, r["forms"], r["answered"], r["lost"], r["readings_lost"], out))


if __name__ == "__main__":
    main()
