# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT PARSEH'S OWN GLOSSING WAS MEASURED TO GIVE (a0.8.7, part D; docs/glossing.md "What was measured").

One data file ships with Parseh, lib/glossquality.json, read here and nowhere else:

    {"v": 1, "about": "...",
     "rows": [{"pair": "fa-en", "variety": null,
               "parts": ["dictionary", "analyzer", "translator"],     # the set of parts the measure was made with
               "set": "sentences of books",                           # what was measured, in words
               "chunks": 150, "right": 84, "usable": 44, "wrong": 22,  # the count, and how many of each verdict
               "default": true}]}                                     # this level is good enough to be the default

Two things read it (the owner, 2026-12-25, questions 2 and 5):

- WHAT THE PAGES SAY about quality: only where a row exists, plainly, the measure of the largest set of parts this
  install has (`said`); nothing for a pair never measured.
- THE DEFAULT WAY (`way`): Parseh itself where what is installed for the pair reaches a row marked `default`, the LLM
  elsewhere. A person's own choice on a glossing sheet always stands (the pages keep it in localStorage).

A row is REACHED when every part it names is installed for the pair (more installed is fine), where it says
"line": "joint", only where the joint division applies for the pair on this install (glossing.line_for), and only
where each side of the pair that declares an own dictionary has one installed (`own_missing`: every row was measured
with them). Rows are filled at
integration from the final measures, and which ones count as the default is put to the owner then: until then the
file has no rows and nothing changes for anyone.  Tests point FILE at a fixture."""
import json
import os

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "glossquality.json")
V = 1
PARTS = ("dictionary", "analyzer", "corpus", "translator", "sentence", "writing")   # glossjob.LEVELS_ORDER

LINES = ("joint",)                      # the line a row was measured on (absent: any): glossing.line_for says which
_CACHE = {}                             # (FILE, mtime) -> rows


def _on_its_line(code, gloss, r):
    """A row measured on the joint line is reached only where the joint division applies for the pair here (its
    translators installed, lib/glosspairs.json): with fewer the reader gets the old line, which the row says nothing of."""
    if r.get("line") != "joint":
        return True
    try:
        import glossing
        return bool(glossing.line_for(code, gloss)["joint"])
    except Exception:                   # noqa: BLE001  no answer: the row is not reached
        return False


def own_missing(code, gloss):
    """The languages of the pair (the text's, the learner's) that declare an own dictionary (lib/languages.json, a
    source of a format other than "bilingual") and have none installed: every row was measured with them (the
    evaluation lanes' heads), and they move the gloss line, so a row is not reached without them."""
    try:
        import owndict
    except ImportError:                 # noqa: BLE001
        return []
    out = []
    for c in dict.fromkeys(x.split("-")[0] for x in (code, gloss)):
        try:
            declared = [x for x in owndict._all(c) if x.get("format") != "bilingual"]
            here = [x for x in owndict.installed_sources(c) if x.get("format") != "bilingual"]
        except Exception:               # noqa: BLE001  a language the registry does not know: nothing declared
            declared, here = [], []
        if declared and not here:
            out.append(c)
    return out


def _clean(r):
    """A row as it is used, or None for one that cannot be (a hand edit, a newer Parseh's field is only ignored)."""
    if not isinstance(r, dict) or not isinstance(r.get("pair"), str) or "-" not in r["pair"]:
        return None
    parts = r.get("parts")
    if not isinstance(parts, list) or not parts or any(p not in PARTS for p in parts):
        return None
    n = {k: r.get(k) for k in ("chunks", "right", "usable", "wrong")}
    if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in n.values()) or not n["chunks"]:
        return None
    if n["right"] + n["usable"] + n["wrong"] > n["chunks"]:
        return None
    v = r.get("variety")
    return dict(n, pair=r["pair"], variety=v if isinstance(v, str) and v else None,
                parts=[p for p in PARTS if p in parts], set=str(r.get("set") or "").strip(),
                default=r.get("default") is True, line=r.get("line") if r.get("line") in LINES else None)


def rows():
    """Every usable row of the file ([] with no file, a broken one, or one of another version)."""
    try:
        key = (FILE, os.stat(FILE).st_mtime_ns)
    except OSError:
        return []
    if key not in _CACHE:
        try:
            with open(FILE, encoding="utf-8") as f:
                doc = json.load(f)
        except (OSError, ValueError):
            doc = {}
        got = []
        if isinstance(doc, dict) and doc.get("v") == V:
            got = [c for c in (_clean(r) for r in doc.get("rows") or []) if c]
        _CACHE.clear()
        _CACHE[key] = got
    return list(_CACHE[key])


def of_pair(code, gloss, variety=None):
    """The rows measured for the pair (its variety's own, or the language's when it has none), fewest parts first."""
    pair = "%s-%s" % (code, gloss)
    mine = [r for r in rows() if r["pair"] == pair and r["variety"] == (variety or None)]
    if variety and not mine:
        mine = [r for r in rows() if r["pair"] == pair and r["variety"] is None]
    return sorted(mine, key=lambda r: (len(r["parts"]), r["parts"]))


def missing_for(code, gloss, r, installed):
    """What the row `r` was measured with that is not here -> {"parts": [the row's parts not installed],
    "translators": how many server translators the joint line is short of (0 where the row is not of that line, or
    the line applies), "own": [the pair's languages lacking their own dictionary, where the row names "dictionary"]}.
    Nothing missing in all three: the row is reached.  THE ONE ANSWER: reached(), way() and needs() all read it."""
    have = set(installed or ())
    short = 0
    if r.get("line") == "joint" and not _on_its_line(code, gloss, r):
        try:                            # the joint line counts SERVER translators (glossing.line_for)
            import glossing
            import glosstranslate
            prow = glossing._pair_rows().get("%s-%s" % (code, gloss)) or {}
            here = (1 if glosstranslate.translator(code, gloss) else 0) + len(glosstranslate.others(code, gloss))
            short = max(1, int(prow.get("translators") or 2) - here)
        except Exception:               # noqa: BLE001  no answer: one more at least
            short = 1
    return {"parts": [p for p in r["parts"] if p not in have], "translators": short,
            "own": own_missing(code, gloss) if "dictionary" in r["parts"] else []}


def _met(m):
    return not (m["parts"] or m["translators"] or m["own"])


def reached(code, gloss, installed, variety=None):
    """The measure that speaks for what is installed: of the rows nothing of which is missing here (missing_for), the
    one with the most parts -> the row, or None (nothing measured that this install reaches)."""
    got = [r for r in of_pair(code, gloss, variety) if _met(missing_for(code, gloss, r, installed))]
    return got[-1] if got else None


def way(code, gloss, installed, variety=None):
    """The default way of glossing for the pair: "own" (Parseh itself) where what is installed reaches a row marked
    default, "llm" elsewhere."""
    return "own" if any(r["default"] and _met(missing_for(code, gloss, r, installed))
                        for r in of_pair(code, gloss, variety)) else "llm"


def needs(code, gloss, installed, variety=None):
    """WHAT THIS PAIR NEEDS TO BE GLOSSED BY PARSEH AS MEASURED (a0.8.7: the reading-help card "Install what this pair
    needs" takes its list from here and from nowhere else): the default row aimed at, and what of it is missing.
    -> {"row": the row (a reached default one, else the default one with the least missing; None: no default row,
    nothing measured to aim at), "parts": [...], "translators": n, "own": [codes] (missing_for's), "ready": bool:
    way() says "own"}."""
    rows_ = [r for r in of_pair(code, gloss, variety) if r["default"]]
    if not rows_:
        return {"row": None, "parts": [], "translators": 0, "own": [], "ready": False}
    got = [(r, missing_for(code, gloss, r, installed)) for r in rows_]
    r, m = min(got, key=lambda x: (not _met(x[1]), len(x[1]["parts"]) + x[1]["translators"] + len(x[1]["own"])))
    return dict(m, row=r, ready=_met(m))


def said(row, words=None):
    """The measure in words: "On 150 chunks of sentences of books, with dictionaries and a translator: 84 right,
    44 usable, 22 wrong."  `words` names the parts (glossjob._LEVEL_WORDS)."""
    if not row:
        return ""
    words = words or {}
    names = [words.get(p, p) for p in row["parts"]]
    parts = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    of = " of %s" % row["set"] if row["set"] else ""
    return "On %d chunks%s, with %s: %d right, %d usable, %d wrong." % (
        row["chunks"], of, parts, row["right"], row["usable"], row["wrong"])
