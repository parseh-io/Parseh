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


def _context(translation):
    """`choose_at`'s context from the sentence's translation where the page has one: the translation's names reach
    the reading (هرمیون گرنجر a name, never هر "every" + میون), and nothing else is taken from it here."""
    t = (translation or "").strip() if isinstance(translation, str) else ""
    return {"translation": t[:LONGEST * 4]} if t else None


def choices(code, gloss, sentence, text, at=None, variety=None, surface="book", levels=None, translation=None):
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
        w = glossing.choose_at(code, gloss, sentence, [pos, pos + 1], variety=variety, context=_context(translation),
                               levels=levels)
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
        # pieces apart are joined by " … "; pieces side by side (خواهش کردم) are written as the sentence writes them
        written = sentence[s:e]
        if len(pieces) > 1:
            written = sentence[pieces[0][0]:pieces[0][1]]
            for (_, b0), (a1, b1) in zip(pieces, pieces[1:]):
                written += (sentence[b0:a1] if not sentence[b0:a1].strip() else " … ") + sentence[a1:b1]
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
                     "several": len(pieces) > 1, "pieces": len(pieces)},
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


def _fold(t):
    import unicodedata
    t = unicodedata.normalize("NFC", str(t or ""))
    t = "".join(ch for ch in t if not unicodedata.category(ch).startswith("M"))
    return " ".join(t.replace("\u200c", " ").split()).casefold()


def _meanings(t):
    """The meanings a gloss lists ("to love; to like, adore" -> {"to love", "to like", "adore"}), folded."""
    import re
    # "to talk" is the card's "talk": a verb's "to" is the gloss's way of saying it, not another meaning
    return {re.sub(r"^to ", "", m) for m in (_fold(x) for x in re.split(r"[;,/]|\s\u00b7\s", str(t or ""))) if m}


def for_word(code, gloss, sentence, at, text, hidden=(), closed="", card=None, variety=None, translation=None):
    """THE WORDS DOOR'S TAP (a0.8.7, workstream J1): what Parseh chose for the word tapped at `at` of a Words
    sentence, as the readers' cloud shows it -- the unit (a compound verb whole), its meaning with its endings named,
    what chose it, the definition and explanation -- or None.

    None where nothing chose (`chosen`), where the unit touches what the exercise hides before its answer (`hidden`,
    spans of the sentence; `closed`, the asked word's key), and where the card already teaches that meaning
    (`card` {key, trans}: the unit is the card's word and the meaning chosen is one of the card's).  A learned
    equivalent is never asked for: `choose_at` reads the sentence whole, and the two witnesses' word lives only in a
    chunk's `en`, never in a word's choice.  `translation`: the sentence's translation as a person wrote it, where the
    exercise has one: it is read for its names only (`_context`), never shown from here."""
    text = (text or "").strip()
    sentence = (sentence or "").strip()
    if not text or not sentence or not isinstance(at, int) or isinstance(at, bool):
        return None
    got = choices(code, gloss, sentence, text, at, variety, surface="video", translation=translation)
    if not got:
        return None
    c = got[0]
    w = glossing.choose_at(code, gloss, sentence, [at + c["span"][0], at + c["span"][0] + 1], variety=variety,
                           context=_context(translation))
    pieces = [tuple(p) for p in ((w or {}).get("unit") or {}).get("pieces") or [(at + c["span"][0], at + c["span"][1])]]
    for a, b in hidden or ():
        if any(x < b and y > a for x, y in pieces):
            return None
    heads = {_fold(c["lemma"]), _fold(c["written"]), _fold(c["unit"].get("lemma"))} - {""}
    if closed and _fold(closed.partition("|")[0]) in heads:
        return None
    card = card if isinstance(card, dict) else {}
    if card.get("key") and _fold(str(card["key"]).partition("|")[0]) in heads \
            and _meanings(c["equivalent"]) & _meanings(card.get("trans") or str(card["key"]).partition("|")[2]):
        return None
    # no vocabulary line: the door teaches words, it fills no box
    out = {k: v for k, v in c.items() if k not in ("span", "before", "after", "equivalent_here", "voc", "voc_shown")}
    out["pieces"] = [list(p) for p in pieces]
    return out


def said_already(c, entries):
    """Does the cloud the choice is put in already say it (a0.8.11)?  `entries`: the Words cloud's own, as
    wordspage.look_word gives them.  Its first entry is the unit chosen, and the meaning it has here (`here`), or the
    only one it has, is the one chosen: the block would say the same meaning twice.  Not where the entry lists several
    (the choice says which), nor where the choice says more: the endings, an explanation, a definition of its own."""
    e = entries[0] if entries else None
    if not c or not e or c.get("endings") or c.get("explanation") \
            or (c.get("definition") and c.get("source") not in (None, "", "bilingual")):
        return False
    means = [e["here"]] if e.get("here") else list(e.get("meanings") or ())
    heads = {_fold(c.get("lemma")), _fold(c.get("written")), _fold((c.get("unit") or {}).get("lemma"))} - {""}
    return len(means) == 1 and _fold(e.get("head")) in heads and bool(_meanings(means[0]) & _meanings(c.get("equivalent")))


LACKS = "%s cannot read this pair: it needs the dictionary, in its Settings \u2192 Reading help."


def here(q):
    """What this computer chooses, for its own page or for a paired device's (syncjobs.op_choose): `q` {code, gloss,
    variety, surface, text, sentence, at, translation} -> {"choices"}, or with `word` true (the Words door's tap, and
    its hidden, closed, card) -> {"chose"}."""
    code, gloss = str(q.get("code") or ""), str(q.get("gloss") or "en")
    text, sentence = str(q.get("text") or ""), str(q.get("sentence") or "")
    if q.get("word"):
        hidden = [tuple(x) for x in q.get("hidden") or [] if isinstance(x, list) and len(x) == 2
                  and all(isinstance(y, int) and not isinstance(y, bool) for y in x)]
        return {"chose": for_word(code, gloss, sentence[:LONGEST], q.get("at"), text[:200], hidden,
                                  str(q.get("closed") or ""), q.get("card"), variety=q.get("variety"),
                                  translation=q.get("translation"))}
    return {"choices": choices(code, gloss, sentence, text, q.get("at"), q.get("variety"),
                               q.get("surface") or "book", translation=q.get("translation"))}


def ask(q):
    """`here`'s answer wherever the page stands: on a computer, read here; on a device in the app mode, which has no
    analyzer and no models to read a sentence with, asked of a computer the person has paired (syncjobs.choose_now; the
    sentence goes nowhere else and is kept nowhere) -> (the answer, None) or (None, why in words)."""
    import appmode
    if not appmode.on():
        return here(q), None
    if not str(q.get("text") or "").strip() or len(str(q.get("sentence") or "")) > LONGEST:
        return here(dict(q, text="")), None
    import syncjobs
    got, why = syncjobs.choose_now(dict(q, surface=q.get("surface") or "book"), LACKS)
    on = got.pop("on", "") if isinstance(got, dict) else ""
    if on:
        # WHICH COMPUTER ANSWERED is said (a0.8.8): the page offered no choice, so it says who was asked
        for c in [got.get("chose")] + list(got.get("choices") or []):
            if isinstance(c, dict):
                c["on"] = on
        if not got.get("chose") and not got.get("choices"):
            why = "Parseh on %s chose nothing here: the dictionary is the answer." % on
    return got, why


def can(code, gloss):
    """May a page offer to ask?  A computer may; a device only where a computer paired with it said it can (a device
    never offers what it cannot get done)."""
    import appmode
    if not appmode.on():
        return True
    import syncjobs
    return syncjobs.switches()["send"] and any(w["can"] for w in syncjobs.who_can("choose", {"code": code, "gloss": gloss}))


def answer(code, gloss, body, variety=None, surface="book"):
    """The door's answer to a page's {"text", "sentence", "at"?}: {"ok", "choices", "ms"}."""
    t = time.time()
    got, why = ask({"code": code, "gloss": gloss, "variety": variety, "surface": surface,
                    "text": str(body.get("text") or ""), "sentence": str(body.get("sentence") or ""),
                    "at": body.get("at"), "translation": body.get("translation")})
    out = {"ok": True, "choices": (got or {}).get("choices") or [], "ms": int((time.time() - t) * 1000)}
    return dict(out, why=why) if why else out
