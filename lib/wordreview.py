# SPDX-License-Identifier: GPL-3.0-or-later
"""A PRACTICE PACK'S LEAST SURE MEANINGS, READ BY AN AI ASSISTANT (a0.8.11; docs/words.md "A meaning corrected").

The surface "deck" of lib/glossreview.py, which keeps the folder, the request, the answers and their list as for a
book; here is only what a deck is: which meanings are doubtful and why, a meaning's line for the assistant, and where
an answer is kept (lib/wordfixes.py: beside the pack, so a pack built again has it too).

`where` is the pair's name ("hi-en").  A unit is a word, its chunk `j` a meaning by the pack's folded form; the record
of a chunk is what wordfixes keeps of it.  Nothing else of the pack is offered: "only the doubtful meanings" (the
brief), so a deck has the first two levels and no "everything".

WHEN A MEANING IS DOUBTED.  A pack takes a meaning from the dictionary's senses or, where its sentences say another,
from them; few sentences are weak evidence.  Two signs, each only where the word's own gloss does not say the same:
  few     the sentences alone gave it: no sense of the dictionary has it, and FEW sentences at most say it
  late    the dictionary has it, but not first, and one sentence at most says it
On the Hindi pack of the public collections (4,534 words, 3,811 meanings): 168 first meanings and 271 others.  Without
the word's gloss in the rule it was 1,352 first meanings, three in four of them simply the dictionary's first sense.
A written entry's meaning (checked when it was written) and a name are not asked about."""
import re

import languages
import wordfixes
import wordgen
import wordstore

LEVELS = ("doubted", "odd")
LEVEL_NAME = {"doubted": "The first meaning of a word", "odd": "Every doubtful meaning"}
LEVEL_SAY = {
    "doubted": "The words whose first meaning Parseh is least sure of: that is the one a card teaches first. The "
               "assistant corrects one only where it is wrong.",
    "odd": "Those, and the doubtful second and third meanings. The assistant corrects what is wrong, and improves a "
           "meaning that is only near.",
}
ASKS = {        # what REVIEW.md says under "The level"
    "doubted": "These are first meanings Parseh was least sure of: what a card teaches for the word. Correct one only "
               "where it is WRONG. One that is right, or only usable, is kept.",
    "odd": "These are all the meanings Parseh was least sure of, a word's first and its others. Correct one that is "
           "WRONG, and improve one that is only USABLE. One that is right is kept.",
}
SAY = {
    "few": "no dictionary here gives this meaning, and few of the collection's sentences say it",
    "late": "the dictionary has this meaning, but not as its first, and one sentence at most says it",
}
WEIGHT = {"few": 2.0, "late": 1.0}
FEW = 3
SENTS, SENTS_OTHER = 3, 2       # a line's sentences with the meaning asked, and with the word's others
LINES = 6                       # dictionary lines a word's line carries
SKIP = ("written", "name")
_LIGHT = frozenset("to a an the be of in on at".split())


def _words(s):
    return {w for w in re.findall(r"\w+", re.sub(r"\([^)]*\)", " ", s or "").casefold()) if w not in _LIGHT}


def why_doubted(t, gloss, kind):
    """A meaning's sign, or None: `t` a row of wordgen._trans as the pack has it, `gloss` the word's own."""
    if kind in SKIP or _words(t["shown"]) & _words(gloss) or (t["shown"] or "").casefold() == (gloss or "").casefold():
        return None
    if t["dict_sense"] < 0 and t["n"] <= FEW:
        return "few"
    return "late" if t["dict_sense"] > 0 and t["n"] <= 1 else None


def pair_of(where):
    import glossreview
    if not wordstore.pair_ok(where):
        raise glossreview.Refused("no such pair")
    code, _, gloss = where.rpartition("-")
    return code, gloss


def _open(where):
    import glossreview
    c = wordstore._open_pack(*pair_of(where))
    if c is None:
        raise glossreview.Refused("there is no practice pack for this pair here")
    return c


def language(where):
    code, gloss = pair_of(where)
    base, _, var = code.partition(".")
    return base, gloss, var or None


def units(where):
    """glossreview.units of a deck: every word with a meaning of its own, commonest first."""
    c = _open(where)
    code, gloss = pair_of(where)
    try:
        c.fixes = {}                    # the pack's own rows, whatever was corrected
        bare = {key: [t for t in wordgen._trans(c, key) if wordgen.trans_ok(t)]
                for (key,) in c.execute("SELECT DISTINCT key FROM trans").fetchall()}
        try:
            kinds = {(k, t): x for k, t, x in c.execute("SELECT key, trans, kind FROM meaning")}
        except Exception:               # noqa: BLE001 -- a pack built before a0.8.5 does not say where a meaning is from
            kinds = {}
        words = c.execute("SELECT key, head, pos, gloss FROM word ORDER BY rank, key").fetchall()
    finally:
        c.close()
    fixed = wordfixes.every(code, gloss)
    us, recs = [], {}
    for key, head, pos, wgloss in words:
        chunks = []
        for i, t in enumerate(bare.get(key) or ()):
            doc = fixed.get((key, t["trans"])) or {}
            now = {"changed": doc.get("now"), "dropped": ""}.get(doc.get("outcome"), t["shown"])
            sign = why_doubted(t, wgloss, kinds.get((key, t["trans"]), ""))
            chunks.append({"j": t["trans"], "fa": head, "vals": {"en": now}, "glossable": True, "first": i == 0, "drop": True,
                           "was": t["shown"], "sign": sign, "n_sent": t["n"]})
            mark = {"reviewed": {k: doc[k] for k in ("by", "outcome", "level") if doc.get(k)}} \
                if doc.get("outcome") in ("changed", "dropped", "kept") else {}
            if mark.get("reviewed", {}).get("outcome") == "dropped":
                mark["reviewed"]["outcome"] = "changed"         # (to the review, a change)
            recs["%s#%s" % (key, t["trans"])] = {"fa": head, "en": now, "by": "parseh", "evidence": {"en": mark}}
        if chunks:
            us.append({"key": key, "address": {"key": key}, "chunks": chunks, "sentence": head, "pos": pos, "gloss": wgloss})
    return us, recs, {"names": [], "book_names": {}}


def candidates(us, recs, level):
    """glossreview.candidates: the surest to be wrong first, and among them the commonest word's."""
    import glossreview
    out, n = [], 0
    for u in us:
        for ch in u["chunks"]:
            n += 1
            addr = "%s#%s" % (u["key"], ch["j"])
            if not ch["sign"] or (level == "doubted" and not ch["first"]) \
                    or glossreview._standing(recs.get(addr)) >= LEVELS.index(level):
                continue
            out.append({"unit": u, "chunk": ch, "addr": addr, "why": [(ch["sign"], SAY[ch["sign"]])], "doubt": {},
                        "strength": 0.0, "marked": ch["first"], "place": len(out), "score": WEIGHT[ch["sign"]]})
    # the order of the words is theirs (the commonest first), within a sign's weight; a second meaning after the firsts
    out.sort(key=lambda c: (not c["marked"], -c["score"], c["place"]))
    return out, n


def _sents(c, key, trans):
    """A word's sentences for its line: those of the meaning asked, then a few of its others, each saying whose."""
    rows = c.execute("SELECT trans, src, dst, at, len FROM main.sent WHERE key = ? AND source != 3 ORDER BY id", (key,)).fetchall()
    mine = [r for r in rows if r[0] == trans][:SENTS]
    rest = [r for r in rows if r[0] != trans][:SENTS_OTHER if mine else SENTS + SENTS_OTHER]
    out = []
    for t, src, dst, at, n in mine + rest:
        s = {"s": "%s⟦%s⟧%s" % (src[:at], src[at:at + n], src[at + n:]), "tl": dst}
        if t != trans:
            s["for"] = t or "none"
        out.append(s)
    return out


def line(where, c, rid, conn):
    """One doubtful meaning as chunks.jsonl has it.  The dictionary's lines are the pack's own (Wiktionary's, by way of
    lib/getdict.py): nothing of a dictionary that may only be given whole is ever in a pack."""
    key, trans = c["unit"]["key"], c["chunk"]["j"]
    out = {"id": rid, "fa": c["chunk"]["fa"], "pos": c["unit"]["pos"], "now": {"en": c["chunk"]["vals"]["en"]},
           "why": [k for k, _w in c["why"]]}
    others = [x["vals"]["en"] for x in c["unit"]["chunks"] if x is not c["chunk"] and x["vals"]["en"]]
    if others:
        out["others"] = others
    got = wordgen.entries(conn, key)
    out["dict"] = ["%s (%s): %s" % (e["head"], e["pos"], "; ".join(l.get("t") or "" for l in e["lines"][:LINES]))
                   for e in got["entries"][:3] if e["lines"]] + \
                  ["%s (%s): %s (a written entry)" % (e["head"], e["pos"], e["meaning"]) for e in got["written"][:2]]
    if not out["dict"]:
        g = conn.execute("SELECT gloss FROM word WHERE key = ?", (key,)).fetchone()
        out["dict"] = ["%s: %s" % (c["chunk"]["fa"], g[0])] if g and g[0] else []
    out["sentences"] = _sents(conn, key, trans)
    return {k: v for k, v in out.items() if v}


def lines(where, chosen):
    conn = _open(where)
    try:
        return [line(where, c, "r%d" % (k + 1), conn) for k, c in enumerate(chosen)]
    finally:
        conn.close()


def write(where, items, level):
    """glossreview._write for one word's answers -> (done, dropped)."""
    code, gloss = pair_of(where)
    done, dropped, docs = [], [], []
    for rid, q, u, c, got, a in items:
        doc = {"key": q["key"], "trans": q["j"], "head": q["fa"], "was": c["was"], "outcome": "kept", "by": "assistant",
               "level": level}
        try:
            if got is not None:
                if "en" not in got:
                    raise ValueError("a word of a deck has a meaning alone: the answer gives none")
                if got["en"]:
                    doc.update(outcome="changed", now=wordfixes.clean(got["en"]))
                else:                   # {"drop": true}
                    if not u["gloss"] and not any(x["vals"]["en"] for x in u["chunks"] if x is not c):
                        raise ValueError("it is the word's only meaning: it cannot be left out")
                    doc["outcome"] = "dropped"
                doc.update(why=re.sub(r"\s+", " ", str(a.get("why") or "")).strip()[:300])
                if isinstance(a.get("class"), str):
                    doc["class"] = a["class"][:20]
                got = {"en": doc.get("now", "")}
        except ValueError as e:
            dropped.append({"where": "«%s»" % q["fa"], "id": rid, "why": str(e)})
            continue
        docs.append(doc)
        done.append((rid, q, u, c, got, a, None))
    if docs:
        wordfixes.save(code, gloss, docs)
    return done, dropped


def sync_units(where):
    """The sync units of the pair's corrections, for the job that took a device's review in (lib/syncjobs.py)."""
    import os
    code, gloss = pair_of(where)
    return ["wordmean:%s/%s" % (where, os.path.basename(wordfixes.path_of(code, gloss, k, t))[:-5])
            for k, t in wordfixes.every(code, gloss)]


def back(where, x):
    """One correction taken back, from the review's list."""
    import glossreview
    key, _, trans = x["addr"].partition("#")
    try:
        wordfixes.take_back(*pair_of(where), key, trans)
    except wordstore.WordsError as e:
        raise glossreview.Refused(str(e))


def summary(where):
    """What the pair's page says: {"doubted", "odd": how many each level would offer, "corrected"}; None with no pack."""
    import glossreview
    try:
        us, recs, _n = units(where)
    except glossreview.Refused:
        return None
    out = {k: len(candidates(us, recs, k)[0]) for k in LEVELS}
    out["corrected"] = sum(1 for d in wordfixes.every(*pair_of(where)).values() if d["outcome"] in wordfixes.TAKEN)
    return out


def review_md(head, L, G, variety, n, part_level, left, signs):
    """REVIEW.md of a deck, in a deck's own words."""
    code = L.code + ("." + variety if variety else "")
    return [head, "", "# Review of a practice deck's least sure meanings", "",
            "Language: %s (%s), meanings in %s (%s)." % (L.name, code, G.name, G.code),
            "Meanings to review: %d, in chunks.jsonl, one JSON object a line.%s" % (
                n, " %d more are left for another folder, after this one." % left if left else ""),
            "", "## What you do", "",
            "Parseh makes flash cards of a language's words from public sentences and a dictionary, and chose each word's "
            "meanings itself. Each line is ONE WORD with ONE MEANING Parseh is not sure of (`now`). Say whether a learner "
            "should be taught that meaning for that word.", "",
            ASKS[part_level], "",
            "- The meaning is the WORD'S, in its dictionary form, as a flash card says it: a word or two (`to put`, "
            "`respect`), never a sentence's translation, no note and no example.",
            "- Right means: a meaning the word really has, and not a rare one where a common one is missing. Look at "
            "`sentences` (the word between ⟦ and ⟧) and at `dict`; a sentence may hold another word of the same spelling, "
            "or a form of another word: then the meaning it gave is wrong.",
            "- A card teaches the meaning as it stands: another part of speech than the word's (a noun taught as `intend`) or an "
            "inflected form (`workers`, `reached`) is WRONG, not only usable.",
            "- `others` are the word's other meanings in the deck, each with its own card: do not say one of them again. Where the "
            "meaning is wrong and the right one is there already, answer `{\"id\": \"r7\", \"drop\": true, \"why\": \"…\"}`: the "
            "word is then not taught with this meaning.",
            "- Give the meaning in %s." % G.name, "",
            "Follow the skill/SKILL.md of this folder, its section \"A practice deck\". Write your answers into "
            "answers.jsonl, one JSON object a line, then say so to the person: they take the answers in from Parseh's "
            "page."] + signs + [""]
