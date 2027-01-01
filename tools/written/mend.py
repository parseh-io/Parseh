# SPDX-License-Identifier: GPL-3.0-or-later
"""Mend a row already kept, where its use showed a fault (Japanese 昔, 2027-01-01: "used to", which is how English says the
whole sentence, reached a learner as the word's own meaning).  Nobody edits the data: a checker judges the row again.
    mend.py ask <code> <band> "<the fault to look for>" <head> [<head> ...]
                           the item its band's checker was given, out of the band's work files, with the entry as the data has
                           it now -> <work>/<code>-mend.in.json and the checker's brief, <code>-mend.txt (one checker, started by
                           prompts/dispatch.md); the fault is told as a rule for every item, never as "this row is wrong"
    mend.py take <code>    its verdicts: "mended" changes the row's meanings, when, teach or example, its proof, the
                           ledger's fate and the band's figures in the record; "kept" and "thrown" change nothing and are
                           printed (an entry once kept never leaves by this door)
    mend.py take <code> "<head>=<meaning>"
                           the same, and for a row of the last release judged "thrown" as "too free" and "partly" right: that
                           one meaning taken out, where others stay (Turkish eskiden, "used to": what is left is right but the
                           dictionary has it, and a learner's card may point at the row).  Nothing is put in its place; a
                           `when` that names it is emptied; the proof and the record say the verdict as it was

The row's head, kind and part of speech stay, so its id does (lib/writtensource.py entry_id).  Run twice, the files are
the same.  After it: coverage.py keep <code>."""
import collections
import glob
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import ledger  # noqa: E402

FIELDS = ("meanings", "when", "teach", "example")


def stem(code):
    return os.path.join(common.work(code), code + "-mend")


def data(code):
    return ledger.read_tsv(os.path.join(common.DATA, "%s-en.written.tsv" % code))


def ask(code, b, fault, heads):
    import bands
    D = {r["head"]: r for r in data(code) if r["batch"].rstrip("e") == "%s-b%02d" % (code, b)}
    L = {r["head"]: r["entry_head"] for r in ledger.ledger(code) if int(r["band"]) == b and r["fate"] in ledger.KEPT}
    items = []
    for p in sorted(glob.glob("%s/%s-b%02d.c*.in.json" % (common.work(code), code, b))):
        with open(p, encoding="utf-8") as f:
            items += [x for x in json.load(f)["items"] if x["met"] in heads and x["met"] in L]
    if sorted(x["met"] for x in items) != sorted(heads):
        raise SystemExit("not a kept head of band %d, or not in its work files: %s" % (b, sorted(set(heads) - {x["met"] for x in items})))
    for k, x in enumerate(items, 1):
        r = D[L[x["met"]]]
        ex = json.loads(r["example"])["id"] if r["example"] else ""
        x["k"] = k
        x["entry"] = {"head": r["head"], "kind": r["kind"], "pos": r["pos"], "form_of": json.loads(r["form_of"]) if r["form_of"] else None,
                      "meanings": r["meanings"].split(" ; "), "when": r["when"], "teach": r["teach"],
                      "example": next((n for n, s in enumerate(x["sentences"]) if s["id"] == ex), -1)}
    with open(stem(code) + ".in.json", "w", encoding="utf-8") as f:
        json.dump({"pair": code + "-en", "band": b, "fault": fault, "items": items}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(common.PROMPTS, "checker.md"), encoding="utf-8") as f:
        brief = f.read()
    for a, x in (("⟨LANG⟩", bands.LANG[code]), ("⟨IN⟩", stem(code) + ".in.json"), ("⟨OUT⟩", stem(code) + ".out.json"), ("⟨N⟩", str(len(items)))):
        brief = brief.replace(a, x)
    with open(stem(code) + ".txt", "w", encoding="utf-8") as f:
        f.write(brief.rstrip("\n") + "\n\nOne thing more to look for, in every item: %s Where a meaning has it, `right` is \"partly\", and the "
                "verdict is \"mended\" (only meanings, when, teach or example may change) if what is left is right and adds.\n" % fault)
    print(len(items), "to judge:", stem(code) + ".txt")


def published(code, row):
    """was this row in the data file of the last release? (its tag, the newest one this checkout descends from)"""
    def git(*a):
        return subprocess.run(["git", "-C", common.ROOT] + list(a), capture_output=True, text=True, encoding="utf-8").stdout
    tag = git("describe", "--tags", "--abbrev=0", "--match", "a[0-9]*", "--exclude", "*-rc*").strip()
    lines = git("show", "%s:data/written/%s-en.written.tsv" % (tag, code)).splitlines() if tag else []
    if not lines:
        return False
    cols = lines[0].split("\t")
    return any(all(r.get(k) == row[k] for k in ("head", "kind", "pos", "batch", "rank")) for r in (dict(zip(cols, x.split("\t"))) for x in lines[1:]))


def without(code, x, v, meaning, row):
    """the entry's fields with one faulted meaning taken out, where the verdict and the row allow it"""
    e = x["entry"]
    left = [y for y in e["meanings"] if y != meaning]
    for ok, why in ((v.get("verdict") == "thrown" and v.get("cause") == "too free", "its verdict is not \"thrown\", \"too free\""),
                    (v.get("right") == "partly", "the verdict calls none of its meanings right"),
                    (len(left) == len(e["meanings"]) - 1 and left, "\"%s\" is not one of several meanings it has" % meaning),
                    (published(code, row), "it was in no release: nothing points at it")):
        if not ok:
            raise SystemExit("%s: nothing taken out, %s" % (x["met"], why))
    return dict({"meanings": left}, **({"when": ""} if meaning in e["when"] else {}))


def take(code, out=()):
    import record
    out = dict(o.split("=", 1) for o in out)
    with open(stem(code) + ".in.json", encoding="utf-8") as f:
        asked = json.load(f)
    with open(stem(code) + ".out.json", encoding="utf-8") as f:
        V = {v["id"]: v for v in json.load(f)["verdicts"]}
    b, L, done = asked["band"], ledger.ledger(code), []
    said = {}
    p = os.path.join(common.DATA, "%s-en.written.tsv" % code)
    D = data(code)
    for x in asked["items"]:
        v = V.get(x["id"]) or {}
        m = {k: y for k, y in (v.get("mend") or {}).items() if y != x["entry"].get(k)}
        row = next(r for r in D if r["batch"].rstrip("e") == "%s-b%02d" % (code, b) and r["head"] == x["entry"]["head"])
        gone = {}
        if x["met"] in out:
            m = without(code, x, v, out[x["met"]], row)
            gone = {"verdict": "thrown: too free", "taken_out": out[x["met"]]}
        elif v.get("verdict") != "mended":
            print("%s: %s %s, left as it is" % (x["met"], v.get("verdict") or "no verdict", v.get("cause") or ""))
            continue
        if set(m) - set(FIELDS):
            raise SystemExit("%s: a mend of %s is not for this door" % (x["met"], sorted(set(m) - set(FIELDS))))
        e = dict(x["entry"], **m)
        ms = [y.strip() for y in e["meanings"] if y.strip()]
        if not ms:
            raise SystemExit("%s: the mend left no meaning" % x["met"])
        s = x["sentences"][e["example"]] if "example" in m and e["example"] >= 0 else None
        row["meanings"], row["when"] = " ; ".join(ms), " ".join((e["when"] or "").split())
        row["teach"] = e["teach"] if e["teach"] in ms else ms[0]
        if "example" in m:
            row["example"] = json.dumps({k: s[k] for k in ("id", "text", "trans")}, ensure_ascii=False) if s else ""
        proof = json.loads(row["proof"])
        row["proof"] = json.dumps(dict(proof, check="mended", mended_since={"checker": common.CHECKER["model"], "fault": asked["fault"], **gone}),
                                  ensure_ascii=False)
        next(r for r in L if int(r["band"]) == b and r["head"] == x["met"])["fate"] = "mended"
        done.append(x["met"])
        said.update({x["met"]: gone} if gone else {})
        print("%s: %s" % (x["met"], row["meanings"]))
    if not done:
        return done
    with open(p, encoding="utf-8") as f:
        cols = f.readline().rstrip("\n").split("\t")
    ledger.write_tsv(p, cols, D)
    ledger.write_tsv(ledger.path(code, "ledger.tsv"), ledger.LEDGER_COLS, L)
    rec = record.load(code)
    e = next(y for y in rec["bands"] if y["band"] == b)
    fates = collections.Counter(r["fate"] for r in L if int(r["band"]) == b)
    e["kept"], e["mended"] = fates["kept"], fates["mended"]
    e["mended_since"] = sorted(set(e.get("mended_since", [])) | set(done))
    if said:
        e["taken_out"] = dict(e.get("taken_out") or {}, **said)
    record.save(code, rec)
    record.refresh(code)
    return done


if __name__ == "__main__":
    if sys.argv[1] == "ask":
        ask(sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5:])
    else:
        take(sys.argv[2], sys.argv[3:])
