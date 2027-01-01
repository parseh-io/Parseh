# SPDX-License-Identifier: GPL-3.0-or-later
"""The count's single words taken to their headwords, and names set aside, by rules measured on the list (never a list
of words).  Called by count.py: answers() and bare() inside lemmas(), names() after its heads are built.

answers    A gap is what a READER would not find, so the words tried for a form are those the app's own look-up answers
           with (lib/glossunits.py _looked_up, as the reading does it: its form table, its spelling rules, its endings and
           prefixes), in every language written with spaces.  An answer reached by a guess (GUESS: read as spoken, two
           words written together, a word composed of others; STEM_MIN: a shorter stem than the language's) can meet a
           gap, since the reader is shown it, but the word is not counted under it.
bare       a word the look-up finds nothing for goes to itself without its plural or the endings a joiner sets off
           (ENDINGS), where the sentences also write it so (ژانرهای: ژانر).
names      a word no dictionary has, whose aligned English holds a name (written with a capital inside sentences) in at
           least NAME_SHARE of its gaps, is a name: out.  Which languages: common.HEADWORDS."""
import re

import common
import glossunits
import languages
import lookup

glossunits._LOOKED_MAX = 10 ** 6      # every word of the sentences is looked up twice, here and by expressions.py: once read
GUESS = ("spoken", "written together", "composed", "a letter a keyboard")
ENDINGS = {"fa": ("هایشان هایمان هایتان هایی هایم هایت هایش های ها \u200cای \u200cام \u200cات \u200cاش \u200cشان \u200cمان \u200cتان "
                  "\u200cاند \u200cایم \u200cاید \u200cتر \u200cترین").split(" ")}
STEM_MIN = {"fa": 3}        # Persian: جراتی is no جر (elsewhere a stem of two letters is a word: Arabic أب, Turkish ev)
OWN_ENDINGS_FIRST = ("fa",) # Persian: the count's own endings before the look-up's answers (کاری, "a job", is کار; alone it is answered
                            # as a form of کشتن and کاشتن); both are tried
NAME_SHARE = 0.5


def answers(code, w, met):
    """what the look-up answers for a word: (is the word itself a headword, the other headwords in the reader's order, is
    it a guess), or None where it finds nothing or is not asked; `met`: the words of the sentences and how often each"""
    if code in common.UNSPACED or met.get(w, 0) < 2:    # (the cut already chose the word; met once: the alignment has no link for it)
        return None
    if (code, w) not in _ANSWERS:
        L = languages.get_or_default(code)
        got = glossunits._looked_up(code, w, None)
        # (an Arabic headword as the count writes the text's words: without its vowel signs)
        hs = list(dict.fromkeys(MARKS.sub("", h["headword"]) if code == "ar" else h["headword"] for h in got.get("hits") or () if h.get("headword")))
        f = lookup._fold(w, L)
        own = any(lookup._fold(h, L) == f for h in hs)
        rest = [h for h in hs if lookup._fold(h, L) != f and " " not in h]
        long = [h for h in rest if len(h) >= STEM_MIN.get(code, 1)]
        guess = any(g in (got.get("via") or "") for g in GUESS) or bool(rest and not long and not own)
        _ANSWERS[code, w] = (own, long or rest, guess) if own or rest else None
    return _ANSWERS[code, w]


MARKS = re.compile(r"[\u064b-\u0652\u0640]")
_ANSWERS = {}


def bare(code, w, met):
    """a word the look-up finds nothing for, without its ending"""
    for e in ENDINGS.get(code, ()):
        s = w[:-len(e)].rstrip("\u200c") if w.endswith(e) else ""
        if len(s) >= 3 and met.get(s):
            return [s]
    return []


def names(G):
    """count.py's heads less the names; the step's line for the record"""
    code, heads = G["code"], G["heads"]
    if code not in common.HEADWORDS:
        return None
    gone = []
    for h, x in heads.items():
        if x["source"] != "alignment" or x["dict_any"] or any(
                c.execute("SELECT 1 FROM entry WHERE folded=? OR word=? LIMIT 1", (h, h)).fetchone() for c in G["own"]):
            continue
        n = sum(k for en, k in G["eng"][h].items() if any(y in G["NAMEW"] for y in en.split()))
        if n >= NAME_SHARE * sum(G["eng"][h].values()):
            gone.append(h)
    for h in gone:
        del heads[h]
    G["NAMES"] = {"step": "names no dictionary has", "removed": len(gone), "such as": sorted(gone, key=lambda h: -G["gap"][h])[:10]}
    G["NAMES_OUT"] = gone
    return G["NAMES"]
