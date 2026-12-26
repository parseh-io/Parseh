# SPDX-License-Identifier: GPL-3.0-or-later
"""A BOOK'S OWN LIST OF NAMES, as a person sees and changes it (a0.8.7; the owner, 2026-12-26: "Do also create the
page for the list of names").  The page is lib/namespage.py; the list itself is lib/glossjob.py's.

WHERE IT LIVES.  In the book's or the video's glossing.json, key "names" (lib/glossjob.py, book_names_kept):

    {"v": the names pass's version,  "names": [each name as the text writes it],
     "book_names": {a name: how a gloss spells it},
     "by_hand": {a name: the spelling the person gave},        <- the page
     "added": [a name the person typed],                       <- the page
     "not_names": [a word the person took off: never a name of this list again]}     <- the page

What the page writes ("by_hand", "added", "not_names") is kept whatever the pass's version (glossjob._names_current),
and every later job leaves a word taken off out of the list it hands the engine.  The list travels inside the book
or the video (glossing.json is one of its files, lib/syncunits.py): an edit on one install reaches the other as any
change of the book does, and a removal is a change of this side alone, so the other side's older list does not
bring the name back (docs/sync.md, the rule "choice").

WHERE A NAME WAS MET.  The list keeps no place.  The text is read here: the first passage (a book's sentence, a
video's caption) that holds the word is where it was first met, and the passages that hold it and are already
glossed are what "Gloss those passages again" glosses.  A word is held where it stands as a whole word (its marks
of vowels and its case set aside); a language written without spaces holds it anywhere.

NOTHING IS REWRITTEN BY AN EDIT.  A change of the list changes the next glossing only; the page says how many glossed
passages hold the word and offers glossing them again (glossjob.start with `only`, a re-gloss that asks before it
replaces anything)."""
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
YT_LIB = os.path.join(os.path.dirname(HERE), "youtube", "lib")
for _p in (HERE, YT_LIB):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import glossjob                                                 # noqa: E402
import pathlock                                                 # noqa: E402

MOST = 80               # a name's length, as typed
DOES = ("add", "off", "back", "spell")


class Refused(ValueError):
    pass


def _fold(s):
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return unicodedata.normalize("NFC", s).replace("\u200c", " ").casefold()


def _holder(name, spaced):
    w = re.escape(_fold(name))
    return re.compile(r"(?<!\w)" + w + r"(?!\w)") if spaced else re.compile(w)


def _passages(surface, where):
    """Every passage of the book or the video, in order -> [{key, text, glossed, place}]."""
    import glossland
    import languages
    first, last = glossjob.whole(surface, where)
    ctx, units = glossland._units(surface, where, first, last)
    L = ctx.get("L") or languages.get_or_default(glossjob.language_of(surface, where)[0])
    out = []
    for u in units:
        chunks = [c for c in u["chunks"] if (c.get("fa") or "").strip()]
        if not chunks:
            continue
        text = L.word_sep.join(c["fa"] for c in chunks)
        glossed = any((c.get("vals") or {}).get("en", "").strip() for c in chunks)
        if surface == "book":
            # its number as the reader prints it beside the passage: Latin digits (texparse.latin_digits), ۱.۱ -> 1.1
            place = {"n": chunks[0].get("n"), "label": languages.any_to_latin_digits(str(u.get("label") or u.get("at")))}
        else:
            place = {"i": u.get("i"), "start": u.get("start")}
        out.append({"key": str(u["key"]), "text": text, "glossed": glossed, "place": place})
    return out, bool(L.word_sep)


def _stored(where):
    with pathlock.held(where):
        return glossjob.read_record(where).get("names") or {}


def _row(name, shown, by_hand, added, passages, spaced):
    rx = _holder(name, spaced)
    holding = [p for p in passages if rx.search(_fold(p["text"]))]
    glossed = [p for p in holding if p["glossed"]]
    return {"name": name, "shown": shown or "", "by_hand": by_hand, "added": added,
            "first": holding[0]["place"] if holding else None, "met": len(holding), "glossed": len(glossed)}


def listing(surface, where):
    """The page's list: the names, each with how a gloss shows it and where it was first met; the words taken off."""
    if surface not in glossjob.SURFACES:
        raise Refused("no surface %r" % surface)
    stored = _stored(where)
    cur = glossjob._names_current(stored)
    try:
        passages, spaced = _passages(surface, where)
    except Exception:                   # noqa: BLE001 -- a text that will not read: the list without places
        passages, spaced = [], True
    hand, added = cur["by_hand"], set(cur["added"])
    names = [_row(n, cur["book_names"].get(n), n in hand, n in added, passages, spaced) for n in cur["names"]]
    off = [_row(n, "", False, False, passages, spaced) for n in cur["not_names"]]
    code, gloss, variety = glossjob.language_of(surface, where)
    return {"ok": True, "surface": surface, "code": code, "gloss": gloss, "variety": variety,
            "names": names, "off": off, "passages": len(passages),
            "glossed": sum(1 for p in passages if p["glossed"])}


def _clean(s, what):
    s = unicodedata.normalize("NFC", (s or "")).strip()
    s = re.sub(r"\s+", " ", s)
    if len(s) > MOST:
        raise Refused("%s is longer than %d letters" % (what, MOST))
    return s


def _bare(name):
    """A name without the punctuation typed or copied around it (سلام، «Sara»): a text's punctuation is no part of a
    name."""
    i, j = 0, len(name)
    while i < j and unicodedata.category(name[i])[0] in "PZ":
        i += 1
    while j > i and unicodedata.category(name[j - 1])[0] in "PZ":
        j -= 1
    return name[i:j]


def change(surface, where, do, name, shown=None):
    """One edit of the list -> the list as it now is.  Nothing else is written: no gloss is touched."""
    if do not in DOES:
        raise Refused("no such change %r (the changes: %s)" % (do, ", ".join(DOES)))
    name = _bare(_clean(name, "A name"))
    if not name:
        raise Refused("Type the name as the text writes it")
    shown = _clean(shown, "How it is shown") if shown is not None else None
    with pathlock.held(where):
        doc = glossjob.read_record(where)
        kept = dict(doc.get("names") or {})
        cur = glossjob._names_current(kept)
        hand = dict(cur["by_hand"])
        added, off = set(cur["added"]), set(cur["not_names"])
        names = set(n for n in (kept.get("names") or ()) if isinstance(n, str))
        spelt = dict(kept.get("book_names") or {})
        if do == "add":
            added.add(name)
            off.discard(name)
            if shown:
                hand[name] = shown
        elif do == "back":
            if name not in off:
                raise Refused("«%s» was not taken off this list" % name)
            off.discard(name)
            added.add(name)
        elif do == "off":                   # any word: one the engine takes for a name off the list too
            off.add(name)
            added.discard(name)
            hand.pop(name, None)
            names.discard(name)
            spelt.pop(name, None)
        elif do == "spell":
            if name not in cur["names"]:
                raise Refused("«%s» is not on this list" % name)
            if shown:
                hand[name] = shown
            else:
                hand.pop(name, None)        # back to the spelling Parseh found
        kept["names"] = sorted(names)
        kept["book_names"] = spelt
        for k, v in (("by_hand", hand), ("added", sorted(added)), ("not_names", sorted(off))):
            if v:
                kept[k] = v
            else:
                kept.pop(k, None)
        doc["names"] = kept
        glossjob._write_record(where, doc)
    return dict(listing(surface, where), name=name)     # the name as kept: without the punctuation typed around it


def passages_holding(surface, where, name):
    """(first, last, keys) of the glossed passages that hold the word, for "Gloss those passages again"."""
    passages, spaced = _passages(surface, where)
    rx = _holder(_bare(_clean(name, "A name")), spaced)
    keys = [p["key"] for p in passages if p["glossed"] and rx.search(_fold(p["text"]))]
    first, last = glossjob.whole(surface, where)
    return first, last, keys
