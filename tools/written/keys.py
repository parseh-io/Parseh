# SPDX-License-Identifier: GPL-3.0-or-later
"""English word keys, both sides alike: a word folded, a light stemmer, a 5-letter key (the gap count's match)."""
import re
import unicodedata


def fold(w):
    w = unicodedata.normalize("NFKD", w.lower())
    return "".join(ch for ch in w if not unicodedata.combining(ch))



def words(text):
    return [fold(w) for w in re.findall(r"[^\W\d_]+", text or "")]



def stem(w):
    """a light English stemmer, both sides alike: doing/done/does -> do, hated -> hat, ness off."""
    for suf in ("ness", "ing", "ed", "es", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w



def key(w):
    return stem(w)[:5]


# THE SECOND KEY (a0.8.11, Chinese first; common.KEYS2 names the languages counted with it).  The light stemmer above
# never brings a word in -e or -y to one key with its own forms (stories / story, cities / city, apples / apple,
# moved / move, used / use, stopped / stop): each was a false gap, and the commonest words of a language filled the list.
IRR2 = {}
for _base, _forms in [("lie", "lying"), ("die", "dying"), ("tie", "tying"), ("become", "became"), ("light", "lit"),
                      ("feed", "fed"), ("lend", "lent"), ("bend", "bent"), ("stick", "stuck"), ("strike", "struck"),
                      ("shake", "shook shaken"), ("freeze", "froze frozen"), ("blow", "blew blown"), ("dig", "dug"),
                      ("shut", "shuts"), ("seek", "sought"), ("sweep", "swept"), ("weep", "wept"), ("shine", "shone"),
                      ("good", "better best"), ("bad", "worse worst"), ("wife", "wives"), ("knife", "knives"),
                      ("life", "lives"), ("leaf", "leaves"), ("half", "halves"), ("shelf", "shelves"), ("wolf", "wolves"),
                      ("thief", "thieves"), ("goose", "geese")]:
    for _f in _forms.split():
        IRR2[_f] = _base
_VOWEL = re.compile(r"[aeiouy]")


def stem2(w):
    """one stem for a word and its regular forms: -s -es -ies -ed -ied -ing -ness off, a doubled last consonant
    single, a last -e dropped, a last -y written i"""
    w = IRR2.get(w, w)
    if w.endswith("ness") and len(w) > 6:
        w = w[:-4]
    if w.endswith(("ies", "ied")):
        w = w[:-1] if len(w) == 4 else w[:-3] + "y"           # dies, died -> die; cities, cried -> city, cry
    elif w.endswith("s") and not w.endswith(("ss", "us", "is")) and len(w) > 3:
        w = w[:-2] if w.endswith(("sses", "shes", "ches", "xes", "zes")) else w[:-1]
    else:
        for suf in ("ing", "ed"):
            r = w[:-len(suf)]
            if w.endswith(suf) and len(r) >= 2 and _VOWEL.search(r) and not w.endswith("eed"):
                w = r[:-1] if len(r) > 3 and r[-1] == r[-2] and r[-1] not in "aeiouls" else r
                break
    if len(w) > 2 and w.endswith("e"):
        w = w[:-1]
    return w[:-1] + "i" if len(w) > 2 and w.endswith("y") else w


def key2(w):
    return stem2(w)[:5]


def same2(keys, pool):
    """do any of the aligned words' keys meet the dictionary's?  Alike, or one the start of the other from four
    letters up (math, mathe-matics)"""
    return bool(keys & pool) or any(len(a) == 4 and any(b.startswith(a) for b in pool) or
                                    len(a) == 5 and a[:4] in pool for a in keys)


def joined2(text):
    """the keys of two words of a dictionary's item written as one (cell phone -> cellphone)"""
    ws = words(text)
    return {key2(a + b) for a, b in zip(ws, ws[1:])}
