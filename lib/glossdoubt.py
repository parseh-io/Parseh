# SPDX-License-Identifier: GPL-3.0-or-later
"""THE QUIET MARK ON A GLOSS PARSEH WAS NOT SURE OF (a0.8.7, workstream I, second round; the owner, 2026-12-23:
"Yes, mark them").

A book's or a video's glossing.json keeps, for each chunk Parseh wrote, its evidence; with the joint division on,
`evidence.en.doubt` in its STORED form (glossing.doubt_stored, dv 1,
"THE STORED FORM OF THE DOUBT RECORD").  This module reads that record, and only that, to say which chunks of the
page carry the quiet mark:

    marks(surface, where) -> {"ok", "chunks": {<the page's chunk id>: {"why": [<a sentence>, ...]}},
                              "pending": <the chunks a review would read: glossing.review_pending>}

The page's chunk id is the reader's data-c number (a book) or "<caption>:<chunk>" (a video).

WHAT IS MARKED (the measured rule of lane A's joined doubt table, round 485: the dictionary-silent flag OR the
weakest fifth of the shares; plus the two outcomes that need no measure):
- the check refused the translation's words for it (judge.outcome "refuse");
- the translation's words for it name none of its words (judge.silent, the stored form of that flag);
- the translations do not say it (share.unexpressed);
- it is a verb phrase in its dictionary form (پی افکندن) that no dictionary here has and no two translations agree on
  ("phrase", lib/glossverbphrase.py): marked also where the division fell back;
- its share is among the weakest fifth of this book's or video's shares (share.strength, a NUMBER the contract lets a
  page threshold), counted only where there are five shares or more.

WHAT IS NEVER MARKED:
- a chunk with no doubt (written with the division off, or before a0.8.7): nothing is said, never "sure";
- a chunk the division fell back on ("joint": "fell back"): there `from` is the only signal and nothing measured
  says which of its lines are wrong;
- a chunk `reviewed` (kept or changed): not marked and not counted for a review again;
- a record that no longer belongs to the chunk at its address: its text (fa) or its gloss line (en) is not what
  Parseh wrote there, because somebody edited it, the LLM's door wrote it, or the captions moved.

Every OPEN field (why, repairs, fell, by, way) is a reason, never compared; a key not known here is ignored.
"""
import json
import os

import glossing
import glossjob

FIFTH = 0.2             # the weakest fifth of the shares
FIFTH_LEAST = 5         # fewer shares than this: no fifth is drawn

SAY = {
    "refuse": "the translation's words for it did not pass the check",
    "silent": "the translation's words for it name none of its words",
    "unexpressed": "the translations do not say it",
    "phrase": "no dictionary here has this verb phrase, and no two translations agree on it",
    "refused": "the translation's words for it did not fit it, so its line was made without them",
    "unfound": "no words of the translation were found for it, so its line was made without them",
    "left": "a word of it is not in its line: nothing here reads it",
    "thin": "its words' meanings were chosen on little evidence",
    "weak": "its words are among the least certain fifth here",
}


def _record_en(rec):
    return (((rec or {}).get("evidence") or {}).get("en") or {})


def belongs(rec, fa, en):
    """Is this stored chunk record still about the chunk at its address: the same text and the same gloss line
    Parseh wrote there?  A record without its line (written before the quiet mark) belongs by its text alone."""
    if not isinstance(rec, dict) or rec.get("fa") != fa:
        return False
    return "en" not in rec or rec.get("en") == en


def reasons(doubt, cut, page=True):
    """The reasons one stored doubt is marked, in SAY's words: [] where it is not.  `cut` the weakest fifth's
    strength (None: no fifth here).  `page` False: the review's, which reads every kind of an old line's doubt."""
    if not isinstance(doubt, dict):
        return []
    out = [SAY["phrase"]] if isinstance(doubt.get("phrase"), dict) else []
    old = doubt.get("old")                  # a pair kept on the old line by measure (glossing._old_doubt)
    if isinstance(old, dict):
        return out + [SAY[k] for k in glossing.OLD_DOUBT if old.get(k) and (not page or k in (doubt.get("page") or ()))]
    if doubt.get("joint") != "whole":
        return out
    judge = doubt.get("judge") if isinstance(doubt.get("judge"), dict) else {}
    share = doubt.get("share") if isinstance(doubt.get("share"), dict) else {}
    if judge.get("outcome") == "refuse":
        out.append(SAY["refuse"])
    if judge.get("silent") is True:
        out.append(SAY["silent"])
    if share.get("unexpressed") is True:
        out.append(SAY["unexpressed"])
    s = share.get("strength")
    if cut is not None and isinstance(s, (int, float)) and not share.get("unexpressed") and s <= cut:
        out.append(SAY["weak"])
    return out


def _fifth(strengths):
    xs = sorted(x for x in strengths if isinstance(x, (int, float)))
    if len(xs) < FIFTH_LEAST:
        return None
    return xs[max(0, int(len(xs) * FIFTH) - 1)]


def drawn(en):
    """The strength one chunk gives to the draw of the weakest fifth, or None.  A REVIEWED chunk gives its own still
    (a0.8.8): drawn over the ones left alone, each review made the next weakest ones doubted, and there was no end to
    it.  One a review changed has no doubt any more, and its mark keeps the number (glossing.reviewed).  `en`: a
    record's evidence.en, or a stored chunk of a text, where the two lie side by side."""
    d, mark = (en or {}).get("doubt"), (en or {}).get("reviewed")
    if isinstance(d, dict):
        s = d.get("share")
        return s.get("strength") if d.get("joint") == "whole" and isinstance(s, dict) and not s.get("unexpressed") else None
    return mark.get("strength") if isinstance(mark, dict) else None


def unsure(texts_chunks):
    """The sentence store's chunks of one text (a Texts page's, a dictionary entry's), a list a sentence, each chunk
    Parseh was not sure of with `unsure`, its reasons: marks()'s decision for a page answered from the store, where a
    chunk's `doubt` and `reviewed` lie side by side.  A doubt record alone is no mark (a sure chunk has one too), nor
    is a reviewed chunk's; the weakest fifth is drawn over all of them.  Copies: the chunks given are not changed."""
    def live(c):
        d = c.get("doubt") if isinstance(c, dict) and "reviewed" not in c else None
        return d if isinstance(d, dict) else None
    cut = _fifth(drawn(c) for cs in texts_chunks for c in cs if isinstance(c, dict))
    out = []
    for cs in texts_chunks:
        why = [reasons(d, cut) if d else [] for d in map(live, cs)]
        out.append([dict(c, unsure=w) if w else c for c, w in zip(cs, why)])
    return out


def _page_id(surface, u, ch):
    return ch["n"] if surface == "book" else "%d:%d" % (u["i"], ch["j"])


def marks(surface, where):
    """Which chunks of a book or a video carry the quiet mark, read from its glossing.json alone; and, beside them,
    `credits`: whose dictionaries the glossing took its words from (lib/glosscredits.py), which the page draws in
    one line at the end of the book or under the transcript -- [] where none."""
    out = {"ok": True, "chunks": {}, "pending": 0, "credits": []}
    try:
        import glosscredits
        out["credits"] = glosscredits.of(surface, where)
    except Exception as e:                                       # noqa: BLE001 -- the page draws no line
        out["credits_error"] = str(e)[:200]
    if not os.path.isfile(os.path.join(where, glossjob.RECORD)):
        return out
    doc = glossjob.read_record(where)
    recs = doc.get("chunks") or {}
    if not recs:
        return out
    import glossland
    try:
        first, last = glossjob.whole(surface, where)
        _ctx, units = glossland._units(surface, where, first, last)
    except Exception as e:                                       # noqa: BLE001 -- the page draws no mark
        return dict(out, ok=False, error=str(e)[:200])
    live, strengths = [], []
    for u in units:
        for ch in u["chunks"]:
            rec = recs.get("%s#%s" % (u["key"], ch["j"]))
            if rec is None or not belongs(rec, ch["fa"], (ch.get("vals") or {}).get("en", "")):
                continue
            strengths.append(drawn(_record_en(rec)))
            if not glossing.review_pending(rec):                # no doubt, or reviewed already
                continue
            doubt = _record_en(rec).get("doubt")
            if isinstance(doubt, dict):                         # a higher dv: only the keys known here are read
                live.append((u, ch, doubt))
    cut = _fifth(strengths)
    for u, ch, doubt in live:
        why = reasons(doubt, cut)
        if why:
            out["chunks"][str(_page_id(surface, u, ch))] = {"why": why}
    out["pending"] = len(live)
    return out


if __name__ == "__main__":                                       # python3 lib/glossdoubt.py book|video <dir>
    import sys
    print(json.dumps(marks(sys.argv[1], sys.argv[2]), ensure_ascii=False, indent=1))
