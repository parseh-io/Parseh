# SPDX-License-Identifier: GPL-3.0-or-later
"""THE ONE READER OF lib/letters.json (a0.8.7, the lookup mend; the contract is core's, the file the dict lane's).

    fold(code, word)     -> str                 `same`, then `drop`: idempotent, no case folding (the caller does,
                                                Turkish-aware).  It is applied to OUTPUT too (the meaning line as
                                                written), so it maps only letters never right in the language.
    variants(code, word) -> [(spelling, why)]   the other spellings to TRY, in the table's row order, each with its
                                                why; never fold(word) itself, never applied to output.

A variety ("ar-eg", "ar.egy") falls back to its base unless it has a block of its own; a language with no block has
fold = identity and no variants.  A row changes ONE place of the word at a time (موثر has one و to try as ؤ, not
every و of a longer word at once); a row with "both" is also tried from `to` back to `from`; "before" names a class
of letters that must follow the place; "at": "end" holds the row to the word's last letters.  A language's
"provider" answers by code: "bilingual_forms" (zh) gives the spellings the installed bilingual dictionary pairs with
the word in its form rows, traditional and simplified, word-level, one-to-many as given."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "letters.json")
MAX_VARIANTS = 40           # a guard: variants() answers at most this many, the rest cut without a word (a long
#                             word with many places a row applies to); none of the measure's 2,000 forms a language
#                             comes near it
_DATA = None


def _data():
    global _DATA
    if _DATA is None:
        with open(PATH, encoding="utf-8") as fh:
            _DATA = json.load(fh)
    return _DATA


def _block(code):
    d = _data()
    code = (code or "").strip()
    for k in (code, code.replace("-", "."), code.split("-")[0].split(".")[0]):
        if k in d and isinstance(d[k], dict) and not k.startswith("_") and k != "classes":
            return d[k]
    return {}


def fold(code, word):
    """`word` in the language's canonical letters: its `same` letters mapped, its `drop` characters removed."""
    b = _block(code)
    w = word or ""
    same = b.get("same") or {}
    if same:
        w = "".join(same.get(ch, ch) for ch in w)
    for ch in b.get("drop") or ():
        w = w.replace(ch, "")
    return w


def _places(word, a, b, before, at):
    """Each spelling of `word` with ONE occurrence of `a` written `b` (where `before` and `at` allow)."""
    out, i = [], word.find(a) if a else -1
    while i >= 0:
        j = i + len(a)
        nxt = word[j:j + 1]
        if (before is None or (nxt and nxt in before)) and (at != "end" or j == len(word)):
            out.append(word[:i] + b + word[j:])
        i = word.find(a, i + 1)
    return out


def variants(code, word):
    """[(spelling, why)]: the other spellings of `word` to try, in the table's order, deduplicated; at most
    MAX_VARIANTS of them (the rest are cut, silently)."""
    b = _block(code)
    base = fold(code, word)
    classes = _data().get("classes") or {}
    out, seen = [], {base, word}
    for r in b.get("variants") or ():
        before = classes.get(r["before"]) if r.get("before") else None
        ways = [(r["from"], r["to"])] + ([(r["to"], r["from"])] if r.get("both") and r["to"] else [])
        for a, z in ways:
            for v in _places(base, a, z, before, r.get("at")):
                if v not in seen:
                    seen.add(v)
                    out.append((v, r["why"]))
    if b.get("provider") == "bilingual_forms":
        for v, why in _bilingual_forms(code, base):
            if v not in seen:
                seen.add(v)
                out.append((v, why))
    return out[:MAX_VARIANTS]


_PAIRS = {}
_PAIRS_SEEN = {}


def _bilingual_forms(code, word):
    """The traditional and simplified spellings the installed bilingual dictionary pairs with `word` in its form rows
    (a form row noted "Simplified-Chinese" of a traditional headword, and the other way), cached per process."""
    k = (code, word)
    try:
        import lookup
        st = lookup._stamp(lookup.path_for(code.split("-")[0]))
    except Exception:            # noqa: BLE001
        st = None
    if _PAIRS_SEEN.get(code) != st:      # the bilingual dictionary installed or rebuilt while the server runs
        for x in [x for x in _PAIRS if x[0] == code]:
            del _PAIRS[x]
        _PAIRS_SEEN[code] = st
    if k in _PAIRS:
        return _PAIRS[k]
    got = []
    try:
        import lookup
        c = lookup._conn(code.split("-")[0]) if lookup.available(code.split("-")[0]) else None
    except Exception:            # noqa: BLE001  no bilingual dictionary: no pairs
        c = None
    if c is not None:
        for h, note in c.execute("SELECT e.headword, x.note FROM form x JOIN entry e ON e.id = x.entry_id "
                                 "WHERE x.form = ? AND (x.note LIKE '%Simplified-Chinese%' "
                                 "OR x.note LIKE '%Traditional-Chinese%')", (word,)):
            got.append((h, "the %s spelling of %s" % ("traditional" if "Simplified" in note else "simplified", word)))
        for f, note in c.execute("SELECT x.form, x.note FROM form x JOIN entry e ON e.id = x.entry_id "
                                 "WHERE e.headword = ? AND (x.note LIKE '%Simplified-Chinese%' "
                                 "OR x.note LIKE '%Traditional-Chinese%')", (word,)):
            got.append((f, "the %s spelling of %s" % ("simplified" if "Simplified" in note else "traditional", word)))
    if len(_PAIRS) > 20000:
        _PAIRS.clear()
    _PAIRS[k] = [g for i, g in enumerate(got) if g[0] != word and g[0] not in [x[0] for x in got[:i]]]
    return _PAIRS[k]
