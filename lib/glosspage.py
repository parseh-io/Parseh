# SPDX-License-Identifier: GPL-3.0-or-later
"""What Parseh itself chooses for the words of one chunk, in its sentence: the vocabulary tools' second answer.

a0.8.7, workstream I (B): the dictionary panel of books and videos, the sources column of their chunk editors and the
Vocabulary list show, beside the bare look-up and after it, what `glossing.choose_at` chose for each word or unit of
the chunk IN ITS SENTENCE -- the unit first, the sense chosen with a line saying what chose it, the definition in the
language with its rendering, the other candidates, and the ready vocabulary line to take with one click.

It calls `glossing.choose_at` only, once per word of the chunk: the first call reads the sentence (a few tenths of a
second, more for a cold language), the others are answered from that reading (some hundredths each).  That is why a
page asks for it AFTER the bare look-up has been drawn, never in its place.

    choices(code, gloss, sentence, text, at=None, variety=None, surface="book")
        -> [{"written", "span", "unit", "lemma", "sound", "equivalent", "how", "definition", "source",
             "explanation", "alts", "endings", "voc"}]

A word nothing chose is left out: no equivalent (را, در; a lemma with no meaning), or evidence that says nothing
chose it (`chose: none`), so a chunk nothing is known about gives [] and the page draws nothing.  The seam's `how`
is not read for it: its words are for a reader and change ("nothing in the dictionaries" comes only with one of
those two) -- the bare look-up drawn below it is the answer there.  `voc` is the TeX line for a book and its plain text for a video
(texparse.voc_text), as each page's own vocabulary box holds it.
"""
import time

import glossing

# a sentence or a chunk longer than this is not read for the panel (a pasted page in a box, not a sentence)
LONGEST = 2000


def chosen(w):
    """Is this a meaning something chose?  Not without a meaning (a lemma the look-up below may not even have, with
    no meaning, is no answer to show), nor where the evidence says nothing chose it."""
    return bool(w.get("equivalent")) and (w.get("evidence") or {}).get("chose") != "none"


def _span_of(sentence, text, at):
    """Where the chunk lies in its sentence: at `at` where the page knows it and it matches, else its first place,
    else nowhere (None) -- then the chunk is read as its own sentence."""
    if isinstance(at, int) and not isinstance(at, bool) and 0 <= at and sentence[at:at + len(text)] == text:
        return at, at + len(text)
    k = sentence.find(text)
    if k >= 0:
        return k, k + len(text)
    return None


def _plain(code, voc):
    import texparse
    try:
        return texparse.voc_text(voc, code)
    except Exception:                                            # noqa: BLE001 -- a line it cannot read is not offered
        return ""


def choices(code, gloss, sentence, text, at=None, variety=None, surface="book", levels=None):
    text = (text or "").strip()
    sentence = (sentence or "").strip() or text
    if not text or len(sentence) > LONGEST:
        return []
    where = _span_of(sentence, text, at)
    if where is None:
        sentence, where = text, (0, len(text))
    start, end = where
    out, seen, pos = [], set(), start
    while pos < end:
        if not sentence[pos].isalnum():
            pos += 1
            continue
        w = glossing.choose_at(code, gloss, sentence, [pos, pos + 1], variety=variety, levels=levels)
        if not w:
            pos += 1
            continue
        s, e = w["span"]
        pos = max(pos + 1, e)
        unit = w.get("unit") or {}
        pieces = [tuple(p) for p in unit.get("pieces") or [w["span"]]]
        key = tuple(pieces)
        if key in seen:
            continue
        seen.add(key)
        sense = w.get("sense") or {}
        voc = w.get("voc") or ""
        if not chosen(w):
            continue
        written = " … ".join(sentence[a:b] for a, b in pieces) if len(pieces) > 1 else sentence[s:e]
        # A UNIT OVER TWO CHUNKS (گردن … زد over a cut) is the same unit from either chunk, shown once; its meaning
        # and its vocabulary line belong to the chunk of its first piece (glossing gives a piece in another chunk
        # its own form there, evidence `piece_of`), so a chunk holding a later piece offers neither, and says where
        # the others are.  The span is the part of the unit in this chunk.
        inside = [(a, b) for a, b in pieces if a < end and b > start]
        before = [sentence[a:b] for a, b in pieces if b <= start]
        after = [sentence[a:b] for a, b in pieces if a >= end]
        lo = min(a for a, _ in inside) if inside else max(s, start)
        hi = max(b for _, b in inside) if inside else min(e, end)
        out.append({
            "written": written,
            "span": [lo - start, hi - start],
            "before": before,
            "after": after,
            "unit": {"kind": unit.get("kind") or "word", "lemma": unit.get("lemma") or w.get("lemma") or "",
                     "several": len(pieces) > 1},
            "lemma": w.get("lemma") or "",
            "sound": w.get("sound") or "",
            "equivalent": w.get("equivalent") or "",
            "how": w.get("how") or "",
            "definition": sense.get("definition") or "",
            "source": sense.get("source") or "",
            "explanation": w.get("explanation") or "",
            "alts": [a.get("equivalent") for a in (w.get("alts") or []) if a.get("equivalent")][:6],
            "endings": [x.get("name") for x in (w.get("endings") or []) if x.get("name")],
            "voc": "" if before else (voc if surface == "book" else _plain(code, voc)),
            # the line as a reader reads it, for the places that only show and copy it (a book's line is TeX)
            "voc_shown": "" if before else _plain(code, voc),
        })
        if before:
            out[-1]["equivalent_here"] = False
    return out


def answer(code, gloss, body, variety=None, surface="book"):
    """The door's answer to a page's {"text", "sentence", "at"?}: {"ok", "choices", "ms"}."""
    t = time.time()
    got = choices(code, gloss, str(body.get("sentence") or ""), str(body.get("text") or ""), body.get("at"),
                  variety, surface)
    return {"ok": True, "choices": got, "ms": int((time.time() - t) * 1000)}
