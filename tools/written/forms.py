# SPDX-License-Identifier: GPL-3.0-or-later
"""Which word a form is counted under, by the language's own dictionary's form table (count.py): no rule names a word."""
import collections

MEANT = 0.15        # the share of a form's occurrences that must mean the other word: the keep rule's own share


def table(connections, most=4):
    """form -> its first lemmas in each own dictionary, read once (the form column has no index).  Two spellings the
    dictionary writes as one lemma (heure/haure/haver) are two lemmas."""
    out = {}
    for c in connections:
        seen = collections.Counter()
        for f, l in c.execute("SELECT form, lemma FROM form"):
            if seen[f] < most:
                out.setdefault(f, []).extend(x for x in l.split("/") if x)
                seen[f] += 1
    return out


def lemmas(w, forms, known):
    """the lemmas of a form, those the dictionary has senses for first.  A lemma that has none and is itself a form
    (Catalan diverses -> diversa -> divers) is followed one step."""
    ls = []
    for l in forms.get(w, ()):
        ls.append(l)
        if l not in known:
            ls += forms.get(l, ())
    ls = [l for l in dict.fromkeys(ls) if l != w]
    return [l for l in ls if l in known] + [l for l in ls if l not in known]


def by_meaning(candidates, met):
    """the words a form can be of, the one its sentences mean most often first (Catalan altres is listed under altro before
    altre); `met`: how often each one's meanings are met; the look-up's own order where they are met alike"""
    return sorted(candidates, key=lambda l: -met.get(l, 0))


def meant(met_own, met_lemmas, occ):
    """the other word a headword's sentences mean, or None: met more often than the word's own meanings, and in MEANT of
    the occurrences (Catalan des, "since", met desar "to save" a few times in 600 by chance)"""
    for l, n in collections.Counter(met_lemmas).most_common(1):
        if n > met_own and n >= MEANT * occ:
            return l
    return None
