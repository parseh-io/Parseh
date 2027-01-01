# SPDX-License-Identifier: GPL-3.0-or-later
"""The count's single words taken to their headword, and names set aside, by rules measured on the list (never a list
of words).  Called by count.py: more() inside lemmas(), names() after its heads are built.

more       a word the pair's dictionary has no headword for (نشنیدم, کشورهایی, آورده‌اید) goes to the headword the
           engine's own lookup finds (lib/glossunits.py, as the reading does it): its first answer, unless the step that
           found it is a guess (GUESS: read as spoken, two words written together, a word composed of others) or leaves
           a stem of two letters.  A word no dictionary knows in any way goes to itself without its plural or the
           endings a joiner sets off (ENDINGS), where the sentences also write it so (ژانرهای: ژانر).
names      a word no dictionary has, whose aligned English holds a name (written with a capital inside sentences) in at
           least NAME_SHARE of its gaps, is a name: out.
Which languages use them: common.HEADWORDS."""
import common
import glossunits
import languages
import lookup

glossunits._LOOKED_MAX = 10 ** 6      # every word of the sentences is looked up twice, here and by expressions.py: once read
GUESS = ("spoken", "written together", "composed", "a letter a keyboard")
ENDINGS = {"fa": ("هایشان هایمان هایتان هایی هایم هایت هایش های ها \u200cای \u200cام \u200cات \u200cاش \u200cشان \u200cمان \u200cتان "
                  "\u200cاند \u200cایم \u200cاید \u200cتر \u200cترین").split(" ")}
NAME_SHARE = 0.5


def more(code, w, found, met):
    """the headwords of w, those the count's own endings found first (کاری is کار, not کشتن's), then the engine's; `met`: the words of the sentences and how often each"""
    if code not in common.HEADWORDS or met.get(w, 0) < 2:       # (met once: the alignment has no link for it)
        return found
    L = languages.get_or_default(code)
    got = glossunits._looked_up(code, w, None)
    hits = [h for h in got.get("hits") or () if h.get("headword")]
    f = lookup._fold(w, L)
    if not hits:
        for e in ENDINGS.get(code, ()):
            s = w[:-len(e)].rstrip("\u200c") if w.endswith(e) else ""
            if len(s) >= 3 and met.get(s):
                return [s]
        return found
    if any(lookup._fold(h["headword"], L) == f for h in hits) or any(g in (got.get("via") or "") for g in GUESS):
        return found
    hs = [h["headword"] for h in hits if " " not in h["headword"] and len(h["headword"]) > 2]
    return list(dict.fromkeys(found + hs))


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
