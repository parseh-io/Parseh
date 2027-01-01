# SPDX-License-Identifier: GPL-3.0-or-later
"""Take out the written entries that only repeat what the dictionaries now show, after the program's own look-up was mended
so that it shows more of them (Chinese, 2027-01-01: 后 never led to 後 "after", and an entry said so in its place).
    takeout.py <code> <before.stats.json> <after.stats.json> "<why>" [--write]

The two files are count.py's, of the SAME sentences and the same way of counting, before the mend and with it: the only
difference is what the look-up shows.  An entry goes for either of two reasons:
- its meanings explained gaps before (coverage.py's test, on every occurrence; at least the keep rule's 3) and explain
  fewer than that now: the sentences that asked for it are answered by the dictionary;
- each of its meanings is now in one of the word's senses in the dictionaries, and before not every one was (the lexicon
  each count compiled beside its file; the own-language dictionary's senses are not asked, as in the count).
An entry with a meaning the dictionary still lacks stays while the sentences still show it.

Without --write it prints them and changes nothing.  With it: the rows leave data/written, the ledger's fate becomes
"taken out: <why>" (the head stays considered, and is never asked again), the band's record keeps the share it was taken in
with and says how many left it since.  Run twice, the files are the same."""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import coverage  # noqa: E402
import keys  # noqa: E402
import ledger  # noqa: E402

OUT = "taken out: "


def english(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)["english_by_head"]


def senses(path, head):
    """the English words of each sense the lexicon file holds for a word, the own-language dictionary's left out; None: not compiled"""
    c = common.ro(path)
    ids = [r[0] for r in c.execute("SELECT id FROM head WHERE text = ? AND kind = 'word'", (head,))]
    if not ids:
        return None
    out = []
    for i in ids:
        for s, d in c.execute("SELECT id, definition FROM sense WHERE head_id = ? AND origin != 'own'", (i,)).fetchall():
            out.append(keys.text_keys(d).union(*(keys.text_keys(e) for (e,) in c.execute(
                "SELECT text FROM equivalent WHERE sense_id = ?", (s,)))))
    return out


def all_said(path, head, meanings):
    """does the dictionary say every meaning of the entry, each in one sense?  None: the word is not in that lexicon"""
    have = senses(path, head)
    want = [m for m in map(keys.text_keys, meanings.split(";")) if m]
    return None if have is None or not want else all(any(m <= s for s in have) for m in want)


def which(code, before, after, lex=None):
    """[(ledger row, gaps the entry explained, explains now)] of the entries that only repeat the dictionary now;
    lex: the two lexicon files, before and after (without them, the gaps alone)"""
    was, now = coverage.explained(code, before), coverage.explained(code, after)
    data = {(r["batch"].rstrip("e"), r["head"]): r["meanings"] for r in
            ledger.read_tsv(os.path.join(common.DATA, "%s-en.written.tsv" % code))}
    out = []
    for r in ledger.ledger(code):
        if r["fate"] not in ledger.KEPT:
            continue
        ms = data["%s-b%02d" % (code, int(r["band"])), r["entry_head"]]
        if was[r["head"]] >= coverage.MIN_GAPS > now[r["head"]] or lex and (
                all_said(lex[1], r["entry_head"], ms) and all_said(lex[0], r["entry_head"], ms) is False):
            out.append((r, was[r["head"]], now[r["head"]]))
    return out


def take_out(code, heads, why):
    """the entries of these ledger heads out of the data; the ledger and the bands' record say so"""
    import record
    p = os.path.join(common.DATA, "%s-en.written.tsv" % code)
    L = ledger.ledger(code)
    gone = [r for r in L if r["head"] in heads and r["fate"] in ledger.KEPT]
    left = collections.Counter(("%s-b%02d" % (code, int(r["band"])), r["entry_head"]) for r in gone)
    data = ledger.read_tsv(p)
    stay = []
    for d in data:
        k = (d["batch"].rstrip("e"), d["head"])
        if left[k]:
            left[k] -= 1
        else:
            stay.append(d)
    if +left:
        raise SystemExit("no row in the data for %s" % sorted(+left))
    for r in gone:
        r["fate"] = OUT + why
    with open(p, encoding="utf-8") as f:
        cols = f.readline().rstrip("\n").split("\t")
    ledger.write_tsv(p, cols, stay)
    ledger.write_tsv(ledger.path(code, "ledger.tsv"), ledger.LEDGER_COLS, L)
    rec = record.load(code)
    for b in rec["bands"]:
        fates = collections.Counter(r["fate"] for r in L if int(r["band"]) == b["band"])
        b["kept"], b["mended"] = fates["kept"], fates["mended"]
        out = sum(n for f, n in fates.items() if f.startswith(OUT))
        if out:
            b["taken_out_since"] = out
    record.save(code, rec)
    record.refresh(code)
    return len(gone)


if __name__ == "__main__":
    code, before, after, why = sys.argv[1:5]
    keys.load_english(os.path.join(common.DICT_DIR, "en.db"))
    got = which(code, english(before), english(after),
                [os.path.join(os.path.dirname(p), "lex", "%s-en.db" % code) for p in (before, after)])
    for r, a, b in got:
        print("%s\t%s\tband %s\texplained %d, now %d" % (r["head"], r["entry_head"], r["band"], a, b))
    if "--write" in sys.argv[5:]:
        print("taken out:", take_out(code, {r["head"] for r, _a, _b in got}, why))
    else:
        print("%d would be taken out (--write does it)" % len(got))
