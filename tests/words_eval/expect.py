# SPDX-License-Identifier: GPL-3.0-or-later
"""The Words improvements brief's named words (0.5), checked on a folder of packs measure.py wrote.

    python3 tests/words_eval/expect.py <out-dir> [--json]

One line per check: PASS, FAIL (with what the pack holds) or SKIP (no pack of that pair in the folder);
a last line counts them.  The checks are tests/words_eval/expect.json.
"""
import json
import os
import sqlite3
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1]
checks = json.load(open(os.path.join(HERE, "expect.json"), encoding="utf-8"))["checks"]
packs = {}


def pack(pair):
    if pair not in packs:
        p = os.path.join(OUT, pair + ".db")
        packs[pair] = sqlite3.connect("file:%s?mode=ro" % p, uri=True) if os.path.isfile(p) else None
    return packs[pair]


def word(c, k):
    return c.execute("SELECT key, head, level, nsent, gloss FROM word WHERE key = ?", (k,)).fetchone()


def key_of(c, f):
    r = c.execute("SELECT key FROM form WHERE form = ?", (f,)).fetchall()
    return sorted({x[0] for x in r})


def main_of(c, k):
    r = c.execute("SELECT shown, trans FROM trans WHERE key = ? ORDER BY rowid LIMIT 1", (k,)).fetchone()
    return ((r[0] or r[1]) or "").lower() if r else ""


def latin(s):
    return any(ch.isalpha() and unicodedata.name(ch, "").startswith("LATIN") for ch in s)


def latin_only(s):
    """Written in Latin letters only (so, OK, AIDS): a head that also holds a letter of another script is the
    language's word written with a Latin letter (T恤, Eメール), an entry of its dictionary, and passes."""
    return latin(s) and not any(ch.isalpha() and not unicodedata.name(ch, "").startswith("LATIN") for ch in s)


def run(ch):
    c = pack(ch["pair"])
    if c is None:
        return "SKIP", "no pack"
    k, w = ch.get("kind"), ch.get("word")
    if k == "nsent_min":
        r = word(c, w)
        return ("PASS" if r and r[3] >= ch["n"] else "FAIL"), ("%s sentences" % r[3] if r else "no such word")
    if k == "key":
        ks = key_of(c, ch["form"])
        return ("PASS" if w in ks else "FAIL"), "is %s" % (ks or "no word's")
    if k == "not_key":
        ks = key_of(c, ch["form"])
        return ("PASS" if w not in ks else "FAIL"), "is %s" % (ks or "no word's")
    if k == "no_word":
        ks = key_of(c, ch["form"])
        return ("PASS" if not ks else "FAIL"), "is %s" % (ks or "no word's")
    if k == "absent":
        r = word(c, w)
        return ("PASS" if not r else "FAIL"), ("level %s, %s sentences" % (r[2], r[3]) if r else "absent")
    if k == "present":
        r = word(c, w)
        return ("PASS" if r else "FAIL"), ("level %s, %s sentences" % (r[2], r[3]) if r else "absent")
    if k == "level_min":
        r = word(c, w)
        return ("PASS" if not r or r[2] >= ch["level"] else "FAIL"), ("level %s" % r[2] if r else "absent")
    if k == "level_max":
        r = word(c, w)
        return ("PASS" if r and r[2] <= ch["level"] else "FAIL"), ("level %s" % r[2] if r else "absent")
    if k in ("main", "not_main"):
        m = main_of(c, w)
        ok = m in ch["any"]
        return ("PASS" if ok == (k == "main") else "FAIL"), "main %r" % m
    if k == "meaning":
        r = word(c, w)
        m = main_of(c, w)
        ok = bool(r and (r[4] or m))
        return ("PASS" if ok else "FAIL"), ("gloss %r, main %r" % (r[4][:30], m) if r else "absent")
    if k == "no_affix_heads":
        # only a head written as an affix (-gate, de-): German Suffix, das Suffix, is an ordinary noun and a
        # word (decided by the owner 2026-12-05), whatever its gloss says
        bad = [h for (h,) in c.execute("SELECT head FROM word") if len(h) > 1 and (h.startswith("-") or h.endswith("-"))]
        return ("PASS" if not bad else "FAIL"), "%d: %s" % (len(bad), bad[:8])
    if k == "no_other_script":
        bad = [h for (h,) in c.execute("SELECT head FROM word") if latin_only(h)]
        return ("PASS" if not bad else "FAIL"), "%d: %s" % (len(bad), bad[:8])
    if k == "no_slash_heads":
        bad = [h for (h,) in c.execute("SELECT head FROM word") if "/" in h]
        return ("PASS" if not bad else "FAIL"), "%d: %s" % (len(bad), bad[:8])
    if k == "no_core_deeper":
        r = c.execute("SELECT value FROM meta WHERE key = 'core'").fetchone()
        core = json.loads(r[0]) if r else {}
        bad = [m.get("word") for m in core.get("missing", ()) if m.get("status") == "deeper"]
        return ("PASS" if not bad else "FAIL"), "%d deeper: %s" % (len(bad), bad[:8])
    return "SKIP", "unknown kind %s" % k


res = []
for ch in checks:
    st, said = run(ch)
    res.append(dict(ch, result=st, holds=said))
if "--json" in sys.argv:
    print(json.dumps(res, ensure_ascii=False, indent=1))
else:
    for r in res:
        print("%-4s %-4s %-6s %-14s %-12s %s" % (r["result"], r["item"], r["pair"], r["kind"],
                                                 r.get("form") or r.get("word") or "", r["holds"]))
    n = {s: sum(1 for r in res if r["result"] == s) for s in ("PASS", "FAIL", "SKIP")}
    print("%(PASS)d passed, %(FAIL)d failed, %(SKIP)d skipped" % n)
