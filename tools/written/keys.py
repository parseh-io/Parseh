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
