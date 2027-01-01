# SPDX-License-Identifier: GPL-3.0-or-later
"""The count made a list to write from, token-free, and recorded as a new count beside the old ones:
    clean.py <code> [<count.json>]        (default WORK/<code>/count-<code>.json, what count.py wrote)
Steps, in this order, each with the heads it removed or merged (all DATA-driven; no rule names a word):
  grammar      every word of the language's grammar table (lib/lang/<code>.gloss.json) and its forms out
  ja lemma     Japanese: each head through the engine's lookup: an inflection the dictionary names -> its headword;
               several words found -> a joined piece, out; one kana -> a piece the cut left, out; a 1-2 kana particle
               of the grammar table stuck before or after a word -> the word; heads of one lemma merged
  joined       Chinese and Japanese: a head no dictionary of the language has that splits into two pieces that are, out
  twins        Chinese: the same word in the two scripts counted once (lib/lang/zh.simplified.json); the head keeps
               `scripts` {traditional, simplified} where the table pairs every character one to one
  cut note     Japanese: a head of 1-2 kana, or one met only as 1-2 kana, is MARKED (`cut_note`) for the writer's skip
               rule, never thrown here
Then: ranks, the count's record (ledger.add_count: id, when, engine commit, collections, pairs, steps, the gaps of
every 300th head) and the frontier (the count's heads the ledger does not hold)."""
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import ledger  # noqa: E402
import lookup  # noqa: E402
lookup.DICT_DIR = common.DICT_DIR

KANA = re.compile(r"^[\u3040-\u30ff]+$")
KANA1 = re.compile(r"^[\u3040-\u30ff]$")
KANA2 = re.compile(r"^[\u3040-\u30ff]{1,2}$")
NOTINFL = ("canonical", "another spelling", "historical", "abbreviation", "clipping", "alternative")


def grammar_words(code):
    p = os.path.join(common.LIB, "lang", "%s.gloss.json" % code)
    G = set()
    if os.path.exists(p):
        for r in json.load(open(p, encoding="utf-8")).get("rows") or []:
            G.add(r["word"])
            G |= set(r.get("forms") or [])
    return G


def merged(head, hs):
    m = dict(hs[0], head=head)
    m["gaps"] = sum(h["gaps"] for h in hs)
    m["occ"] = sum(h.get("occ", 0) or 0 for h in hs)
    m["forms"] = list(dict.fromkeys(f for h in hs for f in [h["head"]] + (h.get("forms") or [])))
    seen, ex = set(), []
    for h in hs:
        for x in h.get("examples") or []:
            if x["text"] not in seen:
                seen.add(x["text"])
                ex.append(x)
    m["examples"] = ex[:8]
    return m


def entries_of(code):
    ent = set()
    for p, col in ((os.path.join(common.DICT_DIR, "%s.db" % code), "headword"),) + tuple((p, "word") for p in common.own_paths(code)):
        if os.path.exists(p):
            ent |= {r[0] for r in common.ro(p).execute("SELECT %s FROM entry" % col)}
    return ent


def clean(code, heads):
    steps = []
    G = grammar_words(code)
    if code == "ja":
        listed = {h["head"] for h in heads}
        PS = sorted((x for x in G if 1 <= len(x) <= 2 and all("\u3040" <= ch <= "\u309f" for ch in x)), key=len, reverse=True)
        n = {"one kana piece": 0, "particle stuck": 0, "joined, several words": 0, "lemmatised": 0, "grammar": 0, "merged": 0}
        keep, order = {}, []
        for h in heads:
            w = h["head"]
            if h.get("source") == "expression":         # several words on purpose (expressions.py)
                keep.setdefault(w, []).append(dict(h, orig=w))
                order += [w] * (len(keep[w]) == 1)
                continue
            if KANA1.match(w):
                n["one kana piece"] += 1
                continue
            for pz in PS:
                rest = w[len(pz):] if w.startswith(pz) else (w[:-len(pz)] if w.endswith(pz) else "")
                if rest and rest != w and not lookup.headwords("ja", w) and lookup.headwords("ja", rest):
                    n["particle stuck"] += 1
                    w = rest
                    break
            ws = (lookup.look_up("ja", w) or {}).get("words") or []
            if len(ws) > 1:
                n["joined, several words"] += 1
                continue
            hits = ws[0].get("hits") if ws else []
            lem = w
            infl = [x for x in hits if x.get("headword") and x.get("note") and not any(t in x["note"] for t in NOTINFL)]
            if infl:
                lem = infl[0]["headword"]
            else:
                sp = [x["headword"] for x in hits if "another spelling" in (x.get("note") or "") and x["headword"] in listed]
                if sp:
                    lem = sp[0]
            n["lemmatised"] += lem != w
            if KANA1.match(lem):
                n["one kana piece"] += 1
                continue
            if w in G or lem in G:
                n["grammar"] += 1
                continue
            if lem not in keep:
                keep[lem] = []
                order.append(lem)
            else:
                n["merged"] += 1
            keep[lem].append(dict(h, head=w, orig=h["head"]))
        out = []
        for lem in order:
            m = merged(lem, keep[lem])
            m["orig"] = [x["orig"] for x in keep[lem]]
            if KANA2.match(lem) or all(KANA2.match(o) for o in m["orig"]):
                m["cut_note"] = "the word cut may have made this from pieces of other words"
            out.append(m)
        steps += [{"step": "ja " + k, "removed" if k not in ("lemmatised", "merged", "particle stuck") else "changed": v}
                  for k, v in n.items()]
        steps.append({"step": "cut note", "marked": sum(1 for m in out if m.get("cut_note"))})
        return out, steps
    out = [h for h in heads if h["head"] not in G]
    steps.append({"step": "grammar", "removed": len(heads) - len(out)})
    if code == "zh":
        tw = next(v for k, v in json.load(open(os.path.join(common.LIB, "lang", "zh.simplified.json"), encoding="utf-8")).items()
                  if isinstance(v, dict) and len(v) > 100)
        simp = lambda h: "".join(tw.get(c, c) for c in h)  # noqa: E731
        rev = {}
        for t, s in tw.items():
            rev.setdefault(s, set()).add(t)
        ent = entries_of(code)
        ent |= {simp(e) for e in ent}
        j = [h for h in out if not (len(h["head"]) >= 2 and h["head"] not in ent and simp(h["head"]) not in ent and any(
            h["head"][:i] in ent and h["head"][i:] in ent for i in range(1, len(h["head"]))))]
        steps.append({"step": "joined", "removed": len(out) - len(j)})
        groups, order = {}, []
        for h in j:
            k = simp(h["head"])
            if k not in groups:
                groups[k] = []
                order.append(k)
            groups[k].append(h)
        out, pair = [], {"met in both": 0, "by the table": 0, "same in both": 0, "no pair": 0}
        for k in order:
            hs = groups[k]
            m = merged(hs[0]["head"], hs)
            trad = [h["head"] for h in hs if h["head"] != k]
            if trad:
                m["scripts"] = {"traditional": trad[0], "simplified": k}
                pair["met in both"] += 1
            elif all(not rev.get(ch) for ch in k):
                pair["same in both"] += 1
            elif all(len(rev.get(ch, ())) <= 1 for ch in k):
                m["scripts"] = {"traditional": "".join(next(iter(rev[ch])) if rev.get(ch) else ch for ch in k), "simplified": k}
                pair["by the table"] += 1
            else:
                pair["no pair"] += 1
            out.append(m)
        steps.append({"step": "twins", "merged": sum(len(v) - 1 for v in groups.values()), "scripts": pair})
    return out, steps


def register(code, raw, L, steps, made=None):
    """the count's record and its frontier"""
    pairs = raw["pairs"]
    L.sort(key=lambda h: (-h["gaps"], h["head"]))
    for n, h in enumerate(L, 1):
        h["rank"] = n
    made = made or datetime.datetime.now().astimezone().isoformat(timespec="minutes")
    cid = "%s-%s" % (code, made[:16].replace("-", "").replace(":", "").replace("T", "-"))
    path = os.path.join(common.work(code), "count-%s.json" % cid)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"id": cid, "heads": L}, f, ensure_ascii=False)
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    try:
        commit = subprocess.run(["git", "-C", common.ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        commit = ""
    c = common.ro(common.corpus(code))
    xp = dict(c.execute("SELECT coll, count(*) FROM xpair GROUP BY coll"))
    colls = [{"key": k, "name": nm, "licence": lic, "url": url, "fetched": f,
              "pairs_in_corpus": (
                  c.execute("SELECT count(*) FROM pair").fetchone()[0] if k == "tatoeba" else xp.get(k, 0))}
             for k, nm, lic, url, f, kind in c.execute("SELECT key, name, licence, url, fetched, kind FROM coll")
             if kind == "pairs" or k == "tatoeba"]
    ledger.add_count(code, {"id": cid, "made": made, "engine_commit": raw.get("engine_commit") or commit,
                            "collections": colls, "left_out": list(common.SKIP_COLL.get(code, ())), "pairs": pairs, "heads": len(L),
                            "list_sha256": digest, "dictionaries": raw.get("dictionaries") or common.dictionaries(code),
                            "steps": raw.get("steps", []) + steps,
                            "band_end_gaps": [L[k - 1]["gaps"] for k in range(common.BAND, len(L) + 1, common.BAND)]})
    ledger.write_frontier(code, cid, L, pairs)
    return cid


if __name__ == "__main__":
    code = sys.argv[1]
    src = sys.argv[2] if len(sys.argv) > 2 else os.path.join(common.work(code), "count-%s.json" % code)
    raw = json.load(open(src, encoding="utf-8"))
    L, steps = (raw["heads"], []) if raw.get("cleaned") else clean(code, raw["heads"])   # cutcount.py cleans as it counts
    print(code, "count", register(code, raw, L, steps), "heads", len(L), json.dumps(steps, ensure_ascii=False))
