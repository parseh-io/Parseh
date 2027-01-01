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

    takeout.py <code> --repeats <the released data file> [--write]

Or the entries not released yet whose every meaning another row of the same word has (a writer files one head under its
dictionary form, سرگرم‌کننده beside سرگرم‌کننده with no joiner, and the page shows both): the same word is the same as
the page folds it (owndict.fold) and the same part of speech.  A released row stays whatever it repeats; of two that
say the same, the one written first stays.  The ledger names the row that stays, and coverage.py counts the head by it.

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
import owndict  # noqa: E402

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


def repeats(code, released):
    """{(ledger head, band): "repeats <batch> <head>"} of the rows of batches `released` (a data file) has not, whose every
    meaning one other row that stays says of the same word and part of speech"""
    old = {r["batch"].rstrip("e") for r in ledger.read_tsv(released)}
    at = {("%s-b%02d" % (code, int(r["band"])), r["entry_head"], r["rank"]): (r["head"], int(r["band"]))
          for r in ledger.ledger(code) if r["fate"] in ledger.KEPT}
    same = collections.defaultdict(list)
    for d in ledger.read_tsv(os.path.join(common.DATA, "%s-en.written.tsv" % code)):
        b = d["batch"].rstrip("e")
        same[owndict.fold(d["head"], code), d["pos"]].append(
            {"batch": b, "head": d["head"], "rank": int(d["rank"]), "of": at[b, d["head"], d["rank"]],
             "says": {m.strip().casefold() for m in d["meanings"].split(";") if m.strip()}})
    out = {}
    for rows in same.values():
        rows.sort(key=lambda x: (x["batch"], x["rank"]))
        gone = {}
        for x in reversed(rows):
            by = x["batch"] not in old and next((y for y in rows if y is not x and id(y) not in gone and x["says"] <= y["says"]), None)
            if by:
                gone[id(x)] = by
        for x in rows:
            by = gone.get(id(x))
            while by is not None and id(by) in gone:        # what it was left out for went too, for one that says it all
                by = gone[id(by)]
            if by is not None:
                out[x["of"]] = "%s%s %s" % (ledger.REPEATS[len(OUT):], by["batch"], by["head"])
    return out


def take_out(code, heads, why):
    """the entries of these ledger heads out of the data; the ledger and the bands' record say so.  `heads`: heads, or
    (head, band) where a head was asked in two; `why`: one reason, or {(head, band): its own}"""
    import record
    p = os.path.join(common.DATA, "%s-en.written.tsv" % code)
    L = ledger.ledger(code)
    gone = [r for r in L if (r["head"] in heads or (r["head"], int(r["band"])) in heads) and r["fate"] in ledger.KEPT]
    left = collections.Counter(("%s-b%02d" % (code, int(r["band"])), r["entry_head"], r["rank"]) for r in gone)
    data = ledger.read_tsv(p)
    stay = []
    for d in data:
        k = (d["batch"].rstrip("e"), d["head"], d["rank"])
        if left[k]:
            left[k] -= 1
        else:
            stay.append(d)
    if +left:
        raise SystemExit("no row in the data for %s" % sorted(+left))
    for r in gone:
        r["fate"] = OUT + (why[r["head"], int(r["band"])] if isinstance(why, dict) else why)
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


if __name__ == "__main__" and "--repeats" in sys.argv:
    code = sys.argv[1]
    got = repeats(code, sys.argv[sys.argv.index("--repeats") + 1])
    for (h, b), w in got.items():
        print("%s\tband %d\t%s" % (h, b, w))
    print("taken out:", take_out(code, set(got), got)) if "--write" in sys.argv else print("%d would be taken out (--write does it)" % len(got))
elif __name__ == "__main__":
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
