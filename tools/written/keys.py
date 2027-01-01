# SPDX-License-Identifier: GPL-3.0-or-later
"""English word keys, both sides alike: how the gap count tells that an aligned English word is one the dictionary
gives.  A word is taken to every headword it is an inflection of, by the form table of the English dictionary
(load_english: used -> use, lives -> life and live, children -> child, better -> good and well: nothing listed by hand),
and each is cut to a light stem's first five letters without a last e (plain), which joins most derived words too.
Until a0.8.11 the stem alone was the key: it kept the e of use and not of used, and the commonest words of a language
were gaps the dictionary does not have."""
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


# ---- the English dictionary's own forms (lane db-ja, a0.8.11) ---------------------------------------------------
INFLECTION = re.compile(r"\b(plural|past|participle|gerund|comparative|superlative|third-person)\b")
NOT_ONE = re.compile(r"spelling|alternative|abbreviation|obsolete|archaic|misspelling|dialectal")
# English words that name no meaning in a dictionary's line: never what two texts are said to share
STOP = set("the a an of to in on at by for with from is are was were be been am it its this that these those and or "
           "but as so if than then there here he she they we you i me him her them us my your his our their s t d ll "
           "m re ve".split())
EN = {}                 # form -> {headword: how many of its entries say so}


def load_english(path):
    """the forms of en.db (Settings' English dictionary), once; every key rests on them"""
    import sqlite3
    if EN:
        return
    c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        for f, h, n in c.execute("SELECT f.form, e.headword, f.note FROM form f JOIN entry e ON e.id = f.entry_id"):
            if n and INFLECTION.search(n) and not NOT_ONE.search(n):
                d = EN.setdefault(fold(f), {})
                d[fold(h)] = d.get(fold(h), 0) + 1
    finally:
        c.close()


def bases(w):
    """every headword an English word is an inflection of, and itself (left: leave, left)"""
    return set(EN.get(w) or ()) | {w}


def base(w):
    """the one most entries name, for a count by word"""
    b = EN.get(w)
    return max(sorted(b), key=b.get) if b else w


def plain(w):
    """the key of a headword: an -ly off, the light stem without its last e, five letters (the e before the cut: planet
    is not plan)"""
    if len(w) > 4 and w.endswith("ily"):
        w = w[:-3] + "y"
    elif len(w) > 4 and w.endswith("ly"):
        w = w[:-2]
    k = stem(w)
    return (k[:-1] if len(k) > 3 and k.endswith("e") else k)[:5]


def ekeys(w):
    """every key of an English word: two words meet when their sets do"""
    return {plain(b) for b in bases(w)}


def joined2(text):
    """the keys of two words of a dictionary's line written as one (cell phone -> cellphone; lane db-zh)"""
    ws = words(text)
    return {k for a, b in zip(ws, ws[1:]) for k in ekeys(a + b)}


def text_keys(text):
    """every key of a dictionary's line, or of an entry's meanings"""
    return {k for w in words(text) if w not in STOP for k in ekeys(w)} | joined2(text)
