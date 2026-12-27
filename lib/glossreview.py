# SPDX-License-Identifier: GPL-3.0-or-later
"""THE REVIEW OF THE DOUBTFUL PASSAGES BY AN AI ASSISTANT (a0.8.7; the owner, 2026-12-24/25: "the LLM review skill is
super simple to implement and extremely important for the functionality of this update"; docs/glossing.md "The
review by an AI assistant").

    glossreview.select(surface, where, share=None, count=None, part=None) -> {"chunks", "glossed", "doubtful", "tokens"}
    glossreview.prepare(surface, where, share=None, count=None, replace=False, part=None) -> {"folder", "chunks", ...}
    glossreview.take(surface, where) -> {"changed": [...], "kept": [...], "dropped": [...]}
    glossreview.take_back(surface, where, n) -> {"ok", "line"}
    glossreview.state(surface, where) -> {"folder", "asked", "waiting", "applied": [...]}
    glossreview.held(surface, where, glossed, before)   # an engine re-gloss keeps a reviewed chunk as it stands

`surface` is "book" (where: the book's folder), "video" (the video's folder), "text" (where: "<folder>/<id>" of a
text on the Texts shelf) or "entry" (where: "<code>/<gloss>/<entry id>", a dictionary entry at the Dictionary door,
its texts glossed into the same sentence store under the source "dictionary:<entry id>"; a0.8.7).  ONE MECHANISM: each is read as units (a sentence or a caption) of chunks,
each chunk with its fields and its stored record (glossing.json's chunks for a book or a video; the sentence store's
chunk for a text), and everything below works on that.

THE SELECTION is the doubt record alone (glossing.doubt_stored, dv 1): the reasons glossdoubt marks (the check refused
the translation's words, they name none of the chunk's words, the translations do not say it, the weakest fifth), and
four more that only the review reads (the two translations give it different words; a word group is cut across
chunks; the line is the dictionary's alone; a meaning from the written entries).  Ranked by the reasons' weight and
then the weakest share first; a chunk reviewed already (kept or changed) is never offered again.  The budget is a
share of the text's glossed chunks or a count; never the whole text.

A PART (a0.8.7, the owner 2026-12-26: "focus on part of the book instead of reviewing it all"): `part` is
{"first", "last", "said"?}, the stretch "gloss a stretch" takes -- a book's chunks and a video's captions as
glossjob numbers them, a text's sentences counted from 0 -- and everything is counted INSIDE it: the chunks glossed,
the doubtful, the budget's share, the tokens.  None: the whole text.  The folder is one per text: while a review of
one part is asked and not all taken in, another part is refused, in words (take its answers in, or remove the folder,
first); REVIEW.md says which part was asked.

THE FOLDER Parseh hands over (Parseh never launches the agent: the a0.4.2 rule): REVIEW.md (what to do, the pair, the
text's names), chunks.jsonl (one compact line per chunk asked), answers.jsonl (empty: the agent's), skill/SKILL.md
(the parseh-review skill, so an agent with nothing installed has it).  Parseh's own copy of what it asked is kept
OUTSIDE the folder (state.json beside it), so an answer is held to that and never to what the folder says now.

THE WAY BACK: each answer line is held to what was asked (the id, the chunk's text, its gloss as it was when asked:
a chunk edited since is left alone), its fields to their shape; then it is written through the door the parseh-gloss
answer takes (glossregion.book_apply / video_apply, a re-gloss of its one sentence confirmed, every other chunk given
as it stands, so only the fields the answer changed land, through the surface's own checks), or into the text's
sentence record.  Every chunk answered carries the reviewed mark (glossing.reviewed: "changed" or "kept"), and every
change is listed with what it replaced, to be taken back one by one.

A DICTIONARY MARKED "derive": false (owndict.whole_only: the Chinese Ministry's) is never cut, reworded or translated
here: its entries go into the folder whole, with their credit, or not at all.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (HERE, os.path.join(ROOT, "youtube", "lib")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import glossing                                                 # noqa: E402
import glossjob                                                 # noqa: E402
import languages                                                # noqa: E402

STORE = os.path.join(ROOT, "review")        # review/<name>/{state.json, folder/}: a harness points it at its own tree
STATE_V = 1
FIELDS = ("kana", "tr", "voc", "en")
SURFACES = ("book", "video", "text", "entry")
STORED = ("text", "entry")                  # the surfaces whose chunks live in the sentence store (lib/texts.py)
BY = "an AI assistant"                      # the reviewed mark's `by`
SHARE_DEFAULT = 0.10                        # a tenth of the glossed chunks, at most the doubtful ones
COUNT_MOST = 400                            # never more chunks than this in one folder
FIELD_MOST = 400                            # characters a field of an answer may hold
# TOKENS: what an agent reads.  Measured on the real run (docs/glossing.md "The review by an AI assistant"): the
# skill and REVIEW.md once, then each chunk's line; a line's tokens from its UTF-8 bytes
BYTES_PER_TOKEN = 3.0
FIXED_TOKENS_MEASURED = None                # set from the run when it is measured; None: counted from the files
CLASSES = ("choice", "dictionary", "missing", "free", "cut", "grammar", "name", "voc", "other")

# THE REASONS, in plain words, and their weight in the ranking
SAY_MORE = {
    "disagree": "the two translations give it different words",
    "cut": "a word group is cut across chunks here",
    "own": "its line comes from the dictionary alone, no translation gave it",
    "written": "a meaning comes from Parseh's written entries, not from a dictionary",
}
WEIGHT = {"phrase": 30.0, "refuse": 4.0, "silent": 3.0, "unexpressed": 3.0, "weak": 2.0, "disagree": 1.5, "cut": 1.0, "own": 1.0,
          "written": 0.5, "left": 4.0, "refused": 3.0, "unfound": 3.0, "thin": 1.0}


class Refused(ValueError):
    """What cannot be done, in words worth showing."""


# ------------------------------------------------------------------------------------------- reading the text
def _text_where(where):
    folder, _s, tid = str(where or "").partition("/")
    return folder, tid


def _entry_where(where):
    code, _s, rest = str(where or "").partition("/")
    gloss, _s, eid = rest.partition("/")
    return code, gloss, eid


def _entry_sentences(where):
    """A dictionary entry's texts in its headword's language, as the sentence store holds them (lib/dictdoor.py: what
    its Gloss with Parseh glossed) -> (code, gloss, [sentence, ...]).  A dictionary marked "derive": false is never reviewed."""
    import dictdoor
    import owndict
    code, gloss, eid = _entry_where(where)
    e = dictdoor.any_entry(code, eid) if code and gloss and eid else None
    if e is None:
        lent = _read_state("entry", where).get("lent") if code and gloss and eid else None
        if lent:                        # a device's entry (keep_lent): its sentences, sent with the job
            return code, gloss, list(lent)
        raise Refused("no such entry")
    src = e.get("source")
    src = src.get("id") if isinstance(src, dict) else src
    if src and owndict.whole_only(str(src)):
        raise Refused("this dictionary's entries are given whole, with their credit: they are not reviewed")
    # the texts written in the headword's language (a bilingual dictionary's English definitions are not this
    # surface's: they are glossed, where a reader asks, as English)
    lang = dictdoor.base_code(code)
    out = [x for t in dictdoor._work(e, code, gloss) if t["lang"] == lang for x in dictdoor._parts(t["text"])]
    return code, gloss, list(dict.fromkeys(out))


def language(surface, where):
    """-> (code, gloss, variety)."""
    if surface == "entry":
        code, gloss, _eid = _entry_where(where)
        return code, gloss, None
    if surface == "text":
        import texts
        t = texts.read_text(*_text_where(where))
        if t is None:
            raise Refused("no such text")
        return t["code"], t["gloss"], t.get("variety")
    return glossjob.language_of(surface, where)


def entry_sentences(where):
    """An entry's sentences as they are reviewed, for a device that sends its review to a computer; Refused for a
    dictionary that is never reviewed."""
    return _entry_sentences(where)[2]


def keep_lent(where, sentences):
    """The sentences of an entry that is on a device and not here (read there from an online dictionary), kept with
    its review: the job brings them, as its gloss job did, so the answers can be checked when they are taken in."""
    st = _read_state("entry", where)
    st["lent"] = [s for s in sentences if isinstance(s, str) and s][:2000]
    _write_state("entry", where, st)


def _part(part):
    """-> (first, last, said) of a part, or None for the whole text; Refused for one that is not a stretch."""
    if part is None:
        return None
    if not isinstance(part, dict):
        raise Refused("a part is a stretch: its first and its last")
    a, b = part.get("first"), part.get("last")
    for v in (a, b):
        if not isinstance(v, int) or isinstance(v, bool) or v < 0:
            raise Refused("a part's first and last are whole numbers")
    if b < a:
        raise Refused("a part ends after it starts")
    said = part.get("said")
    return a, b, (str(said).strip()[:120] if isinstance(said, str) and said.strip() else "")


def units(surface, where, part=None):
    """The text as units: [{"key", "address", "chunks": [{"j", "fa", "vals", "glossable", "n"?}], "sentence"}], and
    the records by chunk address "<key>#<j>" (the stored chunk record: {"fa", "en"?, "evidence": {"en": {...}},
    "words"}), and the names: -> (units, records, names)."""
    p = _part(part)
    if surface == "text":
        return _text_units(where, p)
    if surface == "entry":
        return _entry_units(where, p)
    if surface not in SURFACES:
        raise Refused("no surface %r" % surface)
    import glossland
    first, last = glossjob.whole(surface, where)
    if p:                                   # the stretch, inside the whole
        first, last = max(first, p[0]), min(last, p[1])
        if last < first:
            raise Refused("that part is outside this %s" % surface)
    ctx, us = glossland._units(surface, where, first, last)
    out = []
    for u in us:
        # a part's sentences are whole (the context the assistant reads), but only its own chunks are counted and
        # offered: a book's chunk is inside by its number; a video's caption is a unit of its own
        chunks = [{"j": c["j"], "fa": c["fa"], "vals": dict(c["vals"]), "glossable": c.get("glossable", True),
                   "n": c.get("n"),
                   "inside": not p or surface != "book" or not isinstance(c.get("n"), int) or p[0] <= c["n"] <= p[1]}
                  for c in u["chunks"]]
        out.append({"key": u["key"], "address": {"at": u["at"]} if surface == "book" else
                    {"i": u["i"], "start": u["start"]}, "chunks": chunks,
                    "sentence": ctx["L"].word_sep.join(c["fa"] for c in u["chunks"]), "first": chunks[0].get("n"),
                    "last": chunks[-1].get("n")})
    doc = glossjob.read_record(where)
    names = glossjob._names_current(doc.get("names"))
    return out, dict(doc.get("chunks") or {}), names


def _text_units(where, p=None):
    import texts
    t = texts.read_text(*_text_where(where))
    if t is None:
        raise Refused("no such text")
    return _store_units(texts.code_of(t["code"], t.get("variety")), t["gloss"], _in_part(texts.text_sentences(t), p))


def _in_part(pairs, p):
    """A stored surface's sentences, counted from 0, inside a part (its sentences alone); all of them without one."""
    return [x for k, x in enumerate(pairs) if not p or p[0] <= k <= p[1]]


def _entry_units(where, p=None):
    """An entry's part is a stretch of its sentences as its texts are glossed, counted from 0, as a short text's."""
    import texts
    code, gloss, sentences = _entry_sentences(where)
    c = texts.code_of(code)
    return _store_units(c, gloss, _in_part([(texts.sentence_hash(c, gloss, s), s) for s in sentences], p))


def _store_of(surface, where):
    """The sentence store's pair of a stored surface -> (code as the store keys it, gloss)."""
    import texts
    if surface == "entry":
        code, gloss, _eid = _entry_where(where)
        return texts.code_of(code), gloss
    t = texts.read_text(*_text_where(where))
    return texts.code_of(t["code"], t.get("variety")), t["gloss"]


def _store_units(c, gloss, pairs):
    """Units of sentences the sentence store holds, [(key, sentence)] -> (units, records, names)."""
    import texts
    L = languages.get_or_default(c)
    out, recs = [], {}
    for h, s in pairs:
        rec = texts.sentence(c, gloss, s) or {}
        chunks = []
        for j, ch in enumerate(rec.get("chunks") or ()):
            vals = {f: ch.get(f) or "" for f in FIELDS}
            chunks.append({"j": j, "fa": ch.get("fa") or "", "vals": vals, "glossable": bool((ch.get("fa") or "").strip())})
            en = {}
            if isinstance(ch.get("doubt"), dict):
                en["doubt"] = ch["doubt"]
            if isinstance(ch.get("reviewed"), dict):
                en["reviewed"] = ch["reviewed"]
            recs["%s#%d" % (h, j)] = {"fa": ch.get("fa") or "", "en": vals["en"], "evidence": {"en": en},
                                      "words": list(ch.get("words_kept") or ()), "by": rec.get("by") or "parseh"}
        if chunks:
            out.append({"key": h, "address": {"h": h}, "chunks": chunks, "s": s, "translation": rec.get("translation"),
                        "sentence": L.word_sep.join(x["fa"] for x in chunks)})
    return out, recs, {"names": [], "book_names": {}}


def _belongs(rec, ch):
    import glossdoubt
    return glossdoubt.belongs(rec, ch["fa"], ch["vals"].get("en", ""))


def _reviewed(rec):
    return isinstance((((rec or {}).get("evidence") or {}).get("en") or {}).get("reviewed"), dict)


# ------------------------------------------------------------------------------------------- the selection
def reasons(doubt, cut):
    """[(key, words)]: why the review would read this chunk, from its stored doubt alone; [] where it would not."""
    import glossdoubt
    if not isinstance(doubt, dict):
        return []
    back = {v: k for k, v in glossdoubt.SAY.items()}
    out = [(back[w], w) for w in glossdoubt.reasons(doubt, cut, page=False)]
    if doubt.get("joint") != "whole":
        return out
    share = doubt.get("share") if isinstance(doubt.get("share"), dict) else {}
    ch = share.get("chooser") if isinstance(share.get("chooser"), dict) else {}
    cands = share.get("cands") if isinstance(share.get("cands"), dict) else {}
    texts_ = {_fold(x.get("text") if isinstance(x, dict) else x) for x in cands.values()}
    if (share.get("translators") == "disagree" or ch.get("agreed") is False
            or (len(cands) == 2 and len(texts_) == 2)) and not share.get("unexpressed"):
        out.append(("disagree", SAY_MORE["disagree"]))
    if doubt.get("links"):
        out.append(("cut", SAY_MORE["cut"]))
    if doubt.get("spoke") == "own":
        out.append(("own", SAY_MORE["own"]))
    if doubt.get("written_sense"):
        out.append(("written", SAY_MORE["written"]))
    return out


def _fold(s):
    return re.sub(r"\W+", " ", str(s or "").lower()).strip()


def _fifth(live):
    """The weakest fifth's strength over (unit, chunk, address, doubt)s, as the page's marks draw it."""
    import glossdoubt
    return glossdoubt._fifth((d.get("share") or {}).get("strength") for _u, _c, _a, d in live
                             if d.get("joint") == "whole" and isinstance(d.get("share"), dict)
                             and not d["share"].get("unexpressed"))


def candidates(surface, where, us=None, recs=None, whole=None):
    """Every chunk the review could read, ranked: [{"unit", "chunk", "addr", "why": [(key, words)], "marked": the page
    marks it (a reason of lib/glossdoubt.py's), "score", "strength"}]; and the number of glossed chunks.  `whole`: the
    whole text's units where `us` is a part's, so its weakest fifth is the one the page marks by."""
    import glossdoubt
    if us is None:
        us, recs, _names = units(surface, where)
    live, glossed = _live(us, recs)
    cut = _fifth(_live(whole, recs)[0] if whole is not None else live)
    out = []
    for u, ch, addr, doubt in live:
        why = reasons(doubt, cut)
        if not why or not ch["vals"].get("en", "").strip():
            continue
        s = (doubt.get("share") or {}).get("strength")
        s = float(s) if isinstance(s, (int, float)) else 0.0
        out.append({"unit": u, "chunk": ch, "addr": addr, "why": why, "doubt": doubt, "strength": s,
                    "marked": bool(glossdoubt.reasons(doubt, cut)),
                    "score": sum(WEIGHT[k] for k, _w in why) + (1.0 - min(1.0, max(0.0, s)))})
    out.sort(key=lambda c: (-c["score"], c["strength"]))
    return out, glossed


def _live(us, recs):
    """([(unit, chunk, address, doubt)] of the chunks with a doubt not reviewed yet, how many chunks are glossed)."""
    live, glossed = [], 0
    for u in us:
        for ch in u["chunks"]:
            if not ch.get("inside", True):          # a part's sentence's chunk outside the part
                continue
            if ch["vals"].get("en", "").strip():
                glossed += 1
            addr = "%s#%s" % (u["key"], ch["j"])
            rec = recs.get(addr)
            if rec is None or not _belongs(rec, ch) or _reviewed(rec) or not ch.get("glossable", True):
                continue
            doubt = ((rec.get("evidence") or {}).get("en") or {}).get("doubt")
            if isinstance(doubt, dict):
                live.append((u, ch, addr, doubt))
    return live, glossed


def line_said(surface, where, us=None, recs=None, part=None):
    """WHY NOTHING MAY BE MARKED (a0.8.7): the old line records no doubt, so where a text was glossed on it the review
    has nothing to read and the quiet mark nothing to draw -> {"recorded": the chunks whose doubt the joint line kept,
    "own": the chunks whose gloss, as it stands, Parseh itself wrote (0: an AI assistant or a person did),
    "pair_doubt": its row has the old line record what it knows (glossing.OLD_DOUBT: then a text with nothing recorded was
    not glossed by Parseh, or before that), "pair_joint": the pair's row has the joint line at all (lib/glosspairs.json; a pair kept on the old line by measure
    has not), "pair_key": "<code>-<gloss>", the id of its card in Settings -> Reading help}."""
    if us is None:
        us, recs, _names = units(surface, where, part)
    n = own = 0
    for u in us:
        for ch in u["chunks"]:
            if not ch.get("inside", True):
                continue
            rec = recs.get("%s#%s" % (u["key"], ch["j"]))
            own += bool(rec and _belongs(rec, ch) and rec.get("by", "parseh") == "parseh")
            doubt = (((rec or {}).get("evidence") or {}).get("en") or {}).get("doubt")
            if isinstance(doubt, dict) and (doubt.get("joint") == "whole" or isinstance(doubt.get("old"), dict)):
                n += 1
    code, gloss, _variety = language(surface, where)
    try:
        import glossing
        row = glossing._pair_rows().get("%s-%s" % (code, gloss)) or {}
        joint, old = bool(row.get("joint")), bool(row.get("doubt"))
    except Exception:                   # noqa: BLE001  no answer: said as a pair kept on the old line
        joint = old = False
    return {"recorded": n, "own": own, "pair_joint": joint, "pair_doubt": old, "pair_key": "%s-%s" % (code, gloss)}


def _budget(glossed, doubtful, share=None, count=None):
    if count is not None:
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise Refused("the number of passages is a whole number from 1")
        n = count
    else:
        share = SHARE_DEFAULT if share is None else share
        if isinstance(share, bool) or not isinstance(share, (int, float)) or not 0 < share <= 1:
            raise Refused("the share of the text is between 1 and 100 %")
        n = max(1, int(round(glossed * share)))
    return max(0, min(n, doubtful, COUNT_MOST))


def select(surface, where, share=None, count=None, part=None):
    """The chunks worth an AI assistant's look, within the budget -> {"chunks": [candidate], "glossed", "doubtful",
    "marked": those of the doubtful the page marks (the others have a reason only the review reads), "tokens": about how many an agent reads}.  `tokens` counts the lines as prepare writes them.  With a part, all of
    it is the part's: its glossed chunks, its doubtful, the share of it, its tokens."""
    us, recs, names = units(surface, where, part)
    cands, glossed = candidates(surface, where, us, recs, units(surface, where)[0] if _part(part) else None)
    n = _budget(glossed, len(cands), share, count)
    chosen = cands[:n]
    code, gloss, variety = language(surface, where)
    lines = [_line(surface, us, recs, c, code, gloss, variety, "r%d" % (k + 1)) for k, c in enumerate(chosen)]
    return {"chunks": chosen, "lines": lines, "glossed": glossed, "doubtful": len(cands),
            "marked": sum(1 for c in cands if c["marked"]),
            "tokens": tokens(lines, _review_md(surface, where, code, gloss, variety, names, len(lines), part)),
            "names": names}


def tokens(lines, review_md=""):
    """About how many tokens an agent reads: the skill and REVIEW.md once, each chunk's line."""
    fixed = FIXED_TOKENS_MEASURED
    if fixed is None:
        fixed = (len(_skill_text().encode("utf-8")) + len(review_md.encode("utf-8"))) / BYTES_PER_TOKEN
    per = sum(len(json.dumps(l, ensure_ascii=False).encode("utf-8")) for l in lines) / BYTES_PER_TOKEN
    return int(round(fixed + per))


# ------------------------------------------------------------------------------------------- one chunk's line
def _clip(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def _gloss_of(ch, L):
    v = ch["vals"]
    out = {"en": v.get("en", "")}
    if v.get("tr"):
        out["tr"] = v["tr"]
    if v.get("voc"):
        out["voc"] = v["voc"]
    if getattr(L, "reading", False) and v.get("kana"):
        out["kana"] = v["kana"]
    return out


def _line(surface, us, recs, c, code, gloss, variety, rid):
    """One chunk asked, as the folder's line holds it (the keys are the skill's: references in SKILL.md)."""
    L = languages.get_or_default(code)
    u, ch, doubt = c["unit"], c["chunk"], c["doubt"]
    chs = u["chunks"]
    k = next(i for i, x in enumerate(chs) if x is ch)
    sep = L.word_sep
    marked = sep.join(("⟦%s⟧" % x["fa"]) if x is ch else x["fa"] for x in chs)
    line = {"id": rid, "fa": ch["fa"], "s": marked, "now": _gloss_of(ch, L),
            "why": [w for _k, w in c["why"]]}
    if k > 0:
        line["before"] = "%s = %s" % (chs[k - 1]["fa"], chs[k - 1]["vals"].get("en", ""))
    if k + 1 < len(chs):
        line["after"] = "%s = %s" % (chs[k + 1]["fa"], chs[k + 1]["vals"].get("en", ""))
    share = doubt.get("share") if isinstance(doubt.get("share"), dict) else {}
    tl = _sentence_tl(u, recs)
    if not tl and isinstance(u.get("translation"), dict) and u["translation"].get("text"):
        tl = {u["translation"].get("by") or "translator": u["translation"]["text"]}
    if tl:
        line["tl"] = {str(p): _clip(t, 400) for p, t in tl.items()}
    cands = share.get("cands") if isinstance(share.get("cands"), dict) else {}
    if cands:
        line["shares"] = {str(p): ("%s (%.2f)" % (x.get("text") or "—", x["strength"])
                                   if isinstance(x, dict) and isinstance(x.get("strength"), (int, float))
                                   else (x.get("text") if isinstance(x, dict) else str(x)) or "—")
                          for p, x in cands.items()}
        if share.get("by"):
            line["took"] = str(share["by"])
    elif not tl:
        line["shares"] = "not recorded"
    rec = recs.get(c["addr"]) or {}
    words = _dict_lines(code, gloss, variety, rec.get("words") or [], ch["fa"], L)
    if words.get("lines"):
        line["dict"] = words["lines"]
    if words.get("whole"):
        line["quoted"] = words["whole"]
    links = doubt.get("links") or []
    if links:
        line["units"] = ["%s (%s) said with %s" % (x.get("lemma"), x.get("kind"),
                                                   ", ".join("«%s»" % chs[w]["fa"] for w in x.get("with") or ()
                                                             if isinstance(w, int) and 0 <= w < len(chs)) or "—")
                         for x in links if isinstance(x, dict)]
    return line


def _sentence_tl(u, recs):
    """The sentence's translations: kept ONCE, on the doubt of its first chunk Parseh wrote (glossing._joint_chunk)."""
    for c in u["chunks"]:
        d = (((recs.get("%s#%s" % (u["key"], c["j"])) or {}).get("evidence") or {}).get("en") or {}).get("doubt")
        if isinstance(d, dict) and isinstance(d.get("tl"), dict) and d["tl"]:
            return d["tl"]
    return {}


SENSES_MOST, OWN_MOST, DEF_MOST = 4, 2, 90


def _dict_lines(code, gloss, variety, words, fa, L):
    """The dictionary lines of a chunk's words: {"lines": ["lemma (pos): the equivalent kept; other senses: …"],
    "whole": [an entry of a source never derived from, WHOLE, with its credit]}.  The words the engine kept where
    the record has them, else the chunk's own words."""
    lemmas = []
    for w in words or ():
        if isinstance(w, dict) and w.get("lemma"):
            lemmas.append((w["lemma"], w.get("upos") or "", w.get("equivalent") or "",
                           ((w.get("sense") or {}).get("definition") or "")))
    if not lemmas:
        parts = fa.split(L.word_sep) if L.word_sep else [fa]
        lemmas = [(re.sub(r"[^\w\u200c-]+", "", p), "", "", "") for p in parts[:6]]
        lemmas = [x for x in lemmas if x[0]]
    out, whole = [], []
    for lemma, upos, eq, sense in lemmas[:8]:
        bits = []
        if eq:
            bits.append("kept: " + _clip(eq, 60))
        elif sense:
            bits.append("kept: " + _clip(sense, 60))
        others = []
        try:
            import glosslexicon
            for s in glosslexicon.senses(code, gloss, lemma, variety)[:SENSES_MOST]:
                e = [x.get("text") for x in s.get("equivalents") or () if x.get("text")][:2]
                if e:
                    others.append(_clip(", ".join(e), 50))
        except Exception:                               # noqa: BLE001 -- a lexicon not there: none of its lines
            pass
        if others:
            bits.append("senses: " + "; ".join(dict.fromkeys(others)))
        own = []
        try:
            import owndict
            for e in owndict.entries(code, lemma, quoted=True)[:OWN_MOST]:
                if owndict.whole_only(e.get("source") or ""):
                    cr = owndict.credit(e.get("source") or "")
                    if cr:                              # WHOLE and credited, or not at all
                        whole.append({"entry": {"headword": e.get("headword"), "pos": e.get("pos"),
                                                "senses": [s.get("definition") for s in e.get("senses") or ()],
                                                "examples": [x for s in e.get("senses") or ()
                                                             for x in s.get("examples") or ()]},
                                      "credit": cr})
                    continue
                defs = [_clip(s.get("definition"), DEF_MOST) for s in (e.get("senses") or ())[:3]
                        if s.get("definition")]
                if defs:
                    own.append("%s%s: %s" % (e.get("headword") or lemma, " (%s)" % e["pos"] if e.get("pos") else "",
                                             " | ".join(defs)))
        except Exception:                               # noqa: BLE001 -- no own dictionary: none of its lines
            pass
        if own:
            bits.append("own dictionary: " + " / ".join(own))
        if bits:
            out.append("%s%s: %s" % (lemma, " (%s)" % upos.lower() if upos else "", " — ".join(bits)))
    return {"lines": out, "whole": whole}


# ------------------------------------------------------------------------------------------- the folder
def name_of(surface, where):
    """review/<this>: the surface and a short name, and a hash of where it is, so two never meet."""
    real = where if surface in STORED else os.path.realpath(where)
    base = re.sub(r"[^A-Za-z0-9_-]+", "-", os.path.basename(str(real).rstrip("/")))[:40].strip("-") or "text"
    return "%s-%s-%s" % (surface, base, hashlib.sha1(str(real).encode("utf-8")).hexdigest()[:6])


def _home(surface, where):
    return os.path.join(STORE, name_of(surface, where))


def folder_of(surface, where):
    return os.path.join(_home(surface, where), "folder")


def _state_path(surface, where):
    return os.path.join(_home(surface, where), "state.json")


def _read_state(surface, where):
    try:
        with open(_state_path(surface, where), encoding="utf-8") as f:
            st = json.load(f)
        if isinstance(st, dict) and st.get("v") == STATE_V:
            return st
    except (OSError, ValueError):
        pass
    return {"v": STATE_V, "asked": {}, "applied": [], "taken": []}


def _write_state(surface, where, st):
    p = _state_path(surface, where)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


WHAT = {"book": "a book", "video": "a video", "text": "a short text", "entry": "a dictionary entry"}
NOUN = {"book": "book", "video": "video", "text": "text", "entry": "entry"}


def request(surface, where, code, gloss, variety):
    """THE ONE LINE that calls the skill, as every Parseh request begins, with the folder's path in it."""
    import skills
    sk = skills.build("parseh-review")
    fields = ([("variety", variety)] if variety else []) + [("folder", folder_of(surface, where))]
    # an entry is read as a short text is (skills.WHAT has no wording of its own for it)
    what = skills.WHAT.get(surface + "-review") or skills.WHAT["text-review"]
    return skills.render_header(sk.name, sk.version, sk.hash, what, (code, gloss),
                                fields=fields, note=False)


def remove(surface, where):
    """The folder taken away (Remove this review folder); the list of changes made, and their Take back, stay."""
    d = folder_of(surface, where)
    if os.path.isdir(d):
        shutil.rmtree(d)
    st = _read_state(surface, where)
    st["asked"], st["taken"] = {}, []
    _write_state(surface, where, st)
    return {"ok": True}


def part_said(surface, part):
    """A part in words, for REVIEW.md and the page: the page's own words where it sent them."""
    p = _part(part)
    if not p:
        return "the whole %s" % NOUN[surface]
    what = {"book": ("chunk", "chunks"), "video": ("caption", "captions")}.get(surface, ("sentence", "sentences"))
    n = "%s %d" % (what[0], p[0] + (surface in STORED)) if p[0] == p[1] else \
        "%s %d to %d" % (what[1], p[0] + (surface in STORED), p[1] + (surface in STORED))
    return "%s (%s)" % (p[2], n) if p[2] else n


def _review_md(surface, where, code, gloss, variety, names, n, part=None):
    L, G = languages.get_or_default(code), languages.get_or_default(gloss)
    import skills
    try:
        head = request(surface, where, code, gloss, variety)
    except Exception:                                   # noqa: BLE001 -- the folder still says what to do
        head = "Parseh request · parseh-review"
    lines = [head, "", "# Review of the doubtful passages of %s" % WHAT[surface], "",
             "Language: %s (%s), glossed in %s (%s)%s." % (L.name, code, G.name, gloss,
                                                          ", variety %s" % variety if variety else ""),
             "Part of the %s asked: %s." % (NOUN[surface],
                                            part_said(surface, part)),
             "Passages to review: %d, in chunks.jsonl, one JSON object a line." % n,
             "Follow skill/SKILL.md. Write your answers into answers.jsonl, one JSON object a line, then say so to "
             "the person: they take the answers in from Parseh's page.", ""]
    block = glossjob.names_block(names, "book" if surface == "book" else "text", G.name)
    if block:
        lines.extend(block)                             # the one writer, as the outside AI's gloss request has it
    else:
        lines.append("No names are kept for this %s." % ("book" if surface == "book" else "text"))
    return "\n".join(lines) + "\n"


def _skill_text():
    import skills
    try:
        return skills.build("parseh-review").files["SKILL.md"]
    except Exception:                                   # noqa: BLE001
        return ""


def _answers_path(surface, where):
    return os.path.join(folder_of(surface, where), "answers.jsonl")


def _waiting(surface, where):
    """How many answer lines the folder holds that were not taken in."""
    st = _read_state(surface, where)
    taken = set(st.get("taken") or ())
    n = 0
    for x in _answer_lines(surface, where)[0]:
        if isinstance(x, dict) and x.get("id") in st.get("asked", {}) and x.get("id") not in taken:
            n += 1
    return n


def _same_part(a, b):
    pa, pb = _part(a), _part(b)
    return (pa and pa[:2]) == (pb and pb[:2])


def prepare(surface, where, share=None, count=None, replace=False, part=None):
    """Write the folder for the chunks select() chooses -> {"folder", "chunks", "glossed", "doubtful", "tokens"}.
    Answers in the folder not taken in yet are not thrown away unless `replace`.  ANOTHER PART while one is asked and
    not all taken in is refused, `replace` or not: the assistant may be writing that one's answers now."""
    st0 = _read_state(surface, where)
    open_ = [i for i in (st0.get("asked") or {}) if i not in set(st0.get("taken") or ())]
    if open_ and os.path.isdir(folder_of(surface, where)) and not _same_part(st0.get("part"), part):
        raise Refused("the folder holds a review of %s still open (%d passage%s asked): take its answers in, or "
                      "remove the folder, before preparing %s" % (
                          part_said(surface, st0.get("part")), len(open_), "" if len(open_) == 1 else "s",
                          part_said(surface, part)))
    if not replace and _waiting(surface, where):
        raise Refused("the folder holds answers not taken in yet: take them in first")
    code, gloss, variety = language(surface, where)
    got = select(surface, where, share, count, part)
    if not got["lines"]:
        raise Refused("nothing here is doubtful enough to review: every passage Parseh was unsure of has been "
                      "reviewed, or none was" if got["doubtful"] == 0 else "nothing to review")
    d = folder_of(surface, where)
    if os.path.isdir(d):
        for n in ("REVIEW.md", "chunks.jsonl", "answers.jsonl", os.path.join("skill", "SKILL.md")):
            p = os.path.join(d, n)
            if os.path.isfile(p):
                os.remove(p)
    os.makedirs(os.path.join(d, "skill"), exist_ok=True)
    md = _review_md(surface, where, code, gloss, variety, got["names"], len(got["lines"]), part)
    with open(os.path.join(d, "REVIEW.md"), "w", encoding="utf-8") as f:
        f.write(md)
    with open(os.path.join(d, "chunks.jsonl"), "w", encoding="utf-8") as f:
        for l in got["lines"]:
            f.write(json.dumps(l, ensure_ascii=False) + "\n")
    with open(os.path.join(d, "answers.jsonl"), "w", encoding="utf-8") as f:
        f.write("")
    with open(os.path.join(d, "skill", "SKILL.md"), "w", encoding="utf-8") as f:
        f.write(_skill_text())
    st = _read_state(surface, where)
    st.update(surface=surface, where=where, code=code, gloss=gloss, made=time.time(), taken=[], part=part,
              asked={l["id"]: {"addr": c["addr"], "key": c["unit"]["key"], "j": c["chunk"]["j"], "fa": c["chunk"]["fa"],
                               "now": dict(c["chunk"]["vals"]), "why": [k for k, _w in c["why"]]}
                     for l, c in zip(got["lines"], got["chunks"])})
    _write_state(surface, where, st)
    return {"ok": True, "folder": d, "chunks": len(got["lines"]), "glossed": got["glossed"],
            "doubtful": got["doubtful"], "tokens": got["tokens"], "part": part_said(surface, part)}


# ------------------------------------------------------------------------------------------- the way back
def _answer_lines(surface, where):
    """-> ([object or the line's fault], [faults]) of answers.jsonl, read leniently: a JSON array, or a fenced
    block, is read too."""
    p = _answers_path(surface, where)
    try:
        with open(p, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return [], []
    text = re.sub(r"^\s*```[a-z]*\s*$", "", text, flags=re.M).strip()
    if not text:
        return [], []
    if text.startswith("["):
        try:
            got = json.loads(text)
            return [x for x in got], []
        except ValueError:
            pass
    out, bad = [], []
    for n, l in enumerate(text.split("\n"), 1):
        l = l.strip().rstrip(",")
        if not l:
            continue
        try:
            out.append(json.loads(l))
        except ValueError:
            bad.append({"where": "line %d of answers.jsonl" % n, "why": "it is not one JSON object"})
    return out, bad


def _norm(s):
    import unicodedata
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s or ""))).strip()


def check(asked, live, a, L):
    """One answer held to what was asked -> (verdict, values or why): ("keep", None), ("change", {field: value}),
    or ("drop", why).  `live` is the chunk as it stands now (None: not there any more)."""
    if live is None:
        return "drop", "the passage is not in the text any more"
    if a.get("fa") is not None and _norm(a.get("fa")) != _norm(asked["fa"]):
        return "drop", "the answer is about other words («%s»), not «%s»" % (_clip(a.get("fa"), 30), asked["fa"])
    if _norm(live["fa"]) != _norm(asked["fa"]):
        return "drop", "the passage's words changed since the folder was made"
    if any(_norm(live["vals"].get(f)) != _norm(asked["now"].get(f)) for f in FIELDS):
        return "drop", "the gloss was changed since the folder was made: the change made meanwhile stays"
    if a.get("keep") is True:
        return "keep", None
    new = {}
    for f in FIELDS:
        if f not in a:
            continue
        v = a[f]
        if not isinstance(v, str):
            return "drop", "%s must be text" % f
        if "\n" in v or len(v) > FIELD_MOST:
            return "drop", "%s must be one line of at most %d characters" % (f, FIELD_MOST)
        if f == "kana" and not getattr(L, "reading", False):
            continue
        new[f] = v.strip()
    if not new:
        return "drop", "the answer says neither keep nor any gloss"
    if "en" in new and not new["en"]:
        return "drop", "the answer leaves the meaning empty"
    changes = {f: v for f, v in new.items() if _norm(v) != _norm(live["vals"].get(f))}
    if not changes:
        return "keep", None
    return "change", changes


def take(surface, where):
    """Read answers.jsonl, check each answer, write what passes, mark every chunk answered as reviewed ->
    {"changed": [{"n", "fa", "before", "after", "why", "class"}], "kept": [...], "dropped": [{"where", "why"}]}."""
    import pathlock
    st = _read_state(surface, where)
    if not st.get("asked"):
        raise Refused("no folder was prepared for this %s" % ("text" if surface == "text" else surface))
    if surface == "entry":
        _entry_sentences(where)                     # an entry gone, or a dictionary never derived from: refused
    lines, bad = _answer_lines(surface, where)
    if not lines and not bad:
        raise Refused("answers.jsonl is empty: the AI assistant has not written its answers yet")
    code, _gloss, _v = language(surface, where)
    L = languages.get_or_default(code)
    taken = set(st.get("taken") or ())
    dropped, kept, plan = list(bad), [], {}
    seen = {}
    for n, a in enumerate(lines, 1):
        if not isinstance(a, dict) or not isinstance(a.get("id"), str):
            dropped.append({"where": "answer %d" % n, "why": "it has no \"id\""})
            continue
        if a["id"] not in st["asked"]:
            dropped.append({"where": "answer %d" % n, "why": "%s was not asked: only the passages in chunks.jsonl "
                            "are taken in" % _clip(a["id"], 20)})
            continue
        if a["id"] in taken:
            continue
        seen[a["id"]] = a                               # a later line about the same passage wins
    lock = pathlock.held(where) if surface not in STORED else _text_lock()
    with lock:
        us, recs, _names = units(surface, where)
        live = {"%s#%s" % (u["key"], c["j"]): (u, c) for u in us for c in u["chunks"]}
        for rid, a in seen.items():
            q = st["asked"][rid]
            u, c = live.get(q["addr"], (None, None))
            verdict, got = check(q, c, a, L)
            label = {"where": "«%s»" % q["fa"], "id": rid}
            if verdict == "drop":
                dropped.append(dict(label, why=got))
            elif verdict == "keep":
                kept.append(dict(label, why=_clip(a.get("why"), 200)))
                plan.setdefault(q["key"], []).append((rid, q, u, c, None, a))
            else:
                plan.setdefault(q["key"], []).append((rid, q, u, c, got, a))
        changed = []
        for key, items in plan.items():
            done, drop = _write(surface, where, items, recs)
            dropped += drop
            for rid, q, u, c, got, a, old in done:
                taken.add(rid)
                if got is None:
                    continue
                st["applied"].append({"n": len(st["applied"]) + 1, "id": rid, "addr": q["addr"], "fa": q["fa"],
                                      "before": {f: c["vals"].get(f, "") for f in got},
                                      "after": got, "record": old, "at": time.time(),
                                      "why": _clip(a.get("why"), 300),
                                      "class": a.get("class") if a.get("class") in CLASSES else "other"})
                changed.append(st["applied"][-1])
        st["taken"] = sorted(taken)
        _write_state(surface, where, st)
    if changed and surface == "book" and glossjob.REBUILD:
        glossjob.REBUILD(where)
    return {"ok": True, "changed": [_shown(x) for x in changed], "kept": kept, "dropped": dropped,
            "line": _said(len(changed), len(kept), len(dropped))}


def _said(c, k, d):
    return "%d changed, %d found right, %d not taken in" % (c, k, d)


def _shown(x):
    return {k: x.get(k) for k in ("n", "id", "fa", "before", "after", "why", "class", "undone")}


class _text_lock(object):
    def __enter__(self):
        import texts
        texts._LOCK.acquire()

    def __exit__(self, *a):
        import texts
        texts._LOCK.release()


def _write(surface, where, items, recs):
    """One sentence's answers written -> (done [(rid, q, u, c, changes or None, a, the record before)], dropped)."""
    if surface in STORED:
        return _write_text(surface, where, items)
    import glossregion as GR
    u = items[0][2]
    vals = {c["j"]: dict(c["vals"]) for c in u["chunks"]}
    for _rid, _q, _u, c, got, _a in items:
        if got:
            vals[c["j"]].update(got)
    dropped, done = [], []
    if any(got for *_x, got, _a in items):
        entry = {"chunks": [dict({"fa": c["fa"]}, **{f: vals[c["j"]].get(f, "") for f in FIELDS})
                            for c in u["chunks"]]}
        import glossland
        first, last = (u["first"], u["last"]) if surface == "book" else (u["key"], u["key"])
        before = glossland.region(surface, where, first, last, "regloss")
        if surface == "book":
            entry["at"] = u["address"]["at"]
            r = GR.book_apply(where, first, last, glossland.answer("book", [entry]), regloss=True, confirm=True)
            wrote = {(u["key"], c["j"]) for c in u["chunks"] if c.get("n") in set(r.get("written") or ())}
        else:
            entry.update(i=u["address"]["i"], start=u["address"]["start"])
            r = GR.video_apply(where, first, last, glossland.answer("video", [entry]), regloss=True, confirm=True)
            wrote = {(u["key"], j) for _i, j in r.get("written") or ()}
        after = glossland.region(surface, where, first, last, "regloss")
        glossjob.record_llm(surface, where, before, after)
        said = {x.get("chunk"): x.get("why") for x in r.get("dropped") or () if x.get("chunk") is not None}
    else:
        wrote, said = set(), {}
    doc = glossjob.read_record(where)
    chunks = doc.setdefault("chunks", {})
    for rid, q, uu, c, got, a in items:
        old = recs.get(q["addr"])
        if got and (u["key"], c["j"]) not in wrote:
            dropped.append({"where": "«%s»" % q["fa"], "id": rid,
                            "why": said.get(c["j"]) or "Parseh's checks did not take it"})
            continue
        base = old if isinstance(old, dict) else {"fa": c["fa"], "evidence": {}, "words": []}
        rec = glossing.reviewed(base, BY, "changed" if got else "kept")
        rec["fa"] = c["fa"]
        rec["en"] = (got or {}).get("en", c["vals"].get("en", ""))
        chunks[q["addr"]] = rec
        done.append((rid, q, uu, c, got, a, old))
    glossjob._write_record(where, doc)
    return done, dropped


def _write_text(surface, where, items):
    import texts
    import check_annotations as CA
    c_, gloss = _store_of(surface, where)
    L = languages.get_or_default(c_)
    u = items[0][2]
    p = os.path.join(texts._pair_dir(c_, gloss), texts.sentence_hash(c_, gloss, u["s"]) + ".json")
    rec = texts._read(p) or {}
    chs = [dict(x) for x in rec.get("chunks") or ()]
    done, dropped = [], []
    for rid, q, uu, c, got, a in items:
        j = c["j"]
        if j >= len(chs):
            dropped.append({"where": "«%s»" % q["fa"], "id": rid, "why": "the passage is not in the text any more"})
            continue
        old = dict(chs[j])
        new = dict(old)
        if got:
            new.update(got)
            errs = []
            try:
                CA.check_chunk(dict(new), "the sentence's chunk %d" % (j + 1), errs.append, lambda w: None, L)
                before = []
                CA.check_chunk(dict(old), "the sentence's chunk %d" % (j + 1), before.append, lambda w: None, L)
                errs = [e for e in errs if e not in before]
            except Exception as e:                      # noqa: BLE001
                errs = [str(e)]
            if errs:
                dropped.append({"where": "«%s»" % q["fa"], "id": rid, "why": "; ".join(errs)[:300]})
                continue
            new.pop("doubt", None)
        new["reviewed"] = {"by": BY, "outcome": "changed" if got else "kept", "dv": glossing.DOUBT_V}
        chs[j] = new
        done.append((rid, q, uu, c, got, a, old))
    if done:
        rec["chunks"] = chs
        if any(d[4] for d in done):
            rec["by"] = "llm"
        rec["at"] = time.time()
        texts._write(p, rec)
    return done, dropped


def take_back(surface, where, n):
    """The change numbered n written back as it was before, its record as it was (so its doubt is marked again)."""
    import pathlock
    st = _read_state(surface, where)
    x = next((a for a in st.get("applied") or () if a.get("n") == n), None)
    if x is None:
        raise Refused("no such change")
    if x.get("undone"):
        raise Refused("that change was taken back already")
    lock = pathlock.held(where) if surface not in STORED else _text_lock()
    with lock:
        us, recs, _names = units(surface, where)
        live = {"%s#%s" % (u["key"], c["j"]): (u, c) for u in us for c in u["chunks"]}
        u, c = live.get(x["addr"], (None, None))
        if c is None or _norm(c["fa"]) != _norm(x["fa"]):
            raise Refused("the passage is not in the text as it was")
        if any(_norm(c["vals"].get(f)) != _norm(v) for f, v in x["after"].items()):
            raise Refused("the gloss was changed again since: it is left as it is now")
        if surface in STORED:
            _back_text(surface, where, u, c, x)
        else:
            _back_surface(surface, where, u, c, x)
        x["undone"] = time.time()
        st["taken"] = [i for i in st.get("taken") or () if i != x["id"]]
        _write_state(surface, where, st)
    if surface == "book" and glossjob.REBUILD:
        glossjob.REBUILD(where)
    return {"ok": True, "line": "«%s» is glossed as it was before the review" % x["fa"]}


def _back_surface(surface, where, u, c, x):
    import glossland
    import glossregion as GR
    vals = {k["j"]: dict(k["vals"]) for k in u["chunks"]}
    vals[c["j"]].update(x["before"])
    entry = {"chunks": [dict({"fa": k["fa"]}, **{f: vals[k["j"]].get(f, "") for f in FIELDS}) for k in u["chunks"]]}
    first, last = (u["first"], u["last"]) if surface == "book" else (u["key"], u["key"])
    if surface == "book":
        entry["at"] = u["address"]["at"]
        r = GR.book_apply(where, first, last, glossland.answer("book", [entry]), regloss=True, confirm=True)
    else:
        entry.update(i=u["address"]["i"], start=u["address"]["start"])
        r = GR.video_apply(where, first, last, glossland.answer("video", [entry]), regloss=True, confirm=True)
    if not r.get("wrote"):
        raise Refused("Parseh's checks would not write it back: %s" % "; ".join(
            str(d.get("why")) for d in r.get("dropped") or ()) or "nothing was written")
    doc = glossjob.read_record(where)
    chunks = doc.setdefault("chunks", {})
    if isinstance(x.get("record"), dict):
        chunks[x["addr"]] = x["record"]
    else:
        chunks.pop(x["addr"], None)
    glossjob._write_record(where, doc)


def _back_text(surface, where, u, c, x):
    import texts
    c_, gloss = _store_of(surface, where)
    p = os.path.join(texts._pair_dir(c_, gloss), texts.sentence_hash(c_, gloss, u["s"]) + ".json")
    rec = texts._read(p) or {}
    chs = [dict(k) for k in rec.get("chunks") or ()]
    chs[c["j"]] = dict(x["record"])
    rec["chunks"] = chs
    rec["at"] = time.time()
    texts._write(p, rec)


def state(surface, where):
    """What the page draws: the folder, how many were asked and how many answers wait, and every change made."""
    st = _read_state(surface, where)
    d = folder_of(surface, where)
    try:
        line = request(surface, where, *language(surface, where)) if os.path.isdir(d) else None
    except Exception:                                   # noqa: BLE001
        line = None
    return {"ok": True, "folder": d if os.path.isdir(d) else None, "request": line,
            "asked": len(st.get("asked") or {}),
            "asked_part": part_said(surface, st.get("part")) if st.get("asked") else None,
            "waiting": _waiting(surface, where) if st.get("asked") else 0,
            "applied": [_shown(x) for x in st.get("applied") or ()]}


# ------------------------------------------------------------------------------------------- the engine's re-gloss
def held(surface, where, glossed, before):
    """A re-gloss by the engine never overwrites a reviewed chunk: each glossed unit's chunk whose record carries the
    reviewed mark (and still belongs to it) is given back its fields as they stand (`before`, glossland.region's
    units) -> the units to land."""
    try:
        recs = glossjob.read_record(where).get("chunks") or {}
    except Exception:                                   # noqa: BLE001
        return glossed
    now = {(str(u["key"]), c["j"]): c for u in before or () for c in u["chunks"]}
    out = []
    for g in glossed or ():
        chunks = []
        for c in g.get("chunks") or ():
            rec = recs.get("%s#%s" % (g["key"], c.get("j")))
            cur = now.get((str(g["key"]), c.get("j")))
            # a person's own edit since (or an LLM's answer pasted for it) wins: the record no longer belongs
            if cur is not None and _reviewed(rec) and _belongs(rec, cur):
                c = dict(c, **{f: cur["vals"].get(f, "") for f in FIELDS if f in c or cur["vals"].get(f)})
            chunks.append(c)
        out.append(dict(g, chunks=chunks))
    return out


def reviewed_any(record):
    """A sentence record of the Texts shelf with a chunk an AI assistant reviewed: Gloss again leaves it whole."""
    return any(isinstance(c, dict) and isinstance(c.get("reviewed"), dict) for c in (record or {}).get("chunks") or ())
