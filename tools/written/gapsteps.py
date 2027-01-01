# SPDX-License-Identifier: GPL-3.0-or-later
"""The steps of a gap count that are any language's: what a reader HAS for a word already, and whether the English a
sentence gave it is among that.  Nothing here names a language: what differs is given by the caller (the lemmas) or read
from the language's own dictionary.  cutcount.py counts with them.  A count that is to use them:

    keys.load_english(path)            once, before any of these: every key rests on dict/en.db's form table
    known((code, n, words, folder))    what the dictionary says for each LEMMA: its English texts, through the spellings
                                       and "plural of ..." it names, and its pieces' where it has not the whole; give it
                                       lemmas, never an inflected form, whose own line is only "past tense of ..."
    synonyms(code)                     English words the dictionary itself gives side by side
    expressions(code, lemmas)          its expressions as lemmas, and entries() the written ones; covered(): those in a sentence
    named(), nameless()                its expressions whether or not they have English, and those without any
    top_english(), examples()          the meanings that are missing, commonest first, and a sentence of each"""
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import glosslexicon  # noqa: E402
import glossunits  # noqa: E402
import keys  # noqa: E402
from keys import STOP, base, plain, text_keys  # noqa: E402
import ledger  # noqa: E402
import lookup  # noqa: E402
lookup.DICT_DIR = common.DICT_DIR

FORMOF = re.compile(r"(?:form|plural|spelling|inflection) of ([^\s(),;“]+)")
SYN = 2          # headwords that must give two English words side by side


# ---- what the reader has ------------------------------------------------------------------------------------------
def known(a):
    """{word: ([(headword, is the word its own spelling?)], [its English texts])} for a part of the words"""
    code, n, ws, lex = a
    glosslexicon.LEXICON_DIR = os.path.join(lex, str(n))        # one compiled lexicon a process
    os.makedirs(glosslexicon.LEXICON_DIR, exist_ok=True)
    out = {}
    for w in ws:
        found = (lookup.look_up(code, w) or {}).get("words") or []
        twins, ask = [], [w]
        for x in found:                                         # one word; or the pieces of one the dictionary lacks
            for h in (x.get("hits") or [])[:6]:
                hw = h.get("headword")
                if hw and hw not in ask:
                    ask.append(hw)
                if hw and hw != w and len(found) == 1 and ("another spelling" in (h.get("note") or "") or w == h.get("kana")):
                    twins.append(hw)
        texts, k = [], 0
        while k < len(ask):
            for s in glosslexicon.senses(code, "en", ask[k]):
                d = s.get("definition") or ""
                # a sense of the language's own dictionary says something in English by its equivalents alone
                texts += [d if s.get("origin") != "own" else ""] + [q.get("text") or "" for q in s.get("equivalents") or []]
                m = FORMOF.search(d)
                if m and m.group(1) not in ask and len(ask) < 14:
                    ask.append(m.group(1))
            k += 1
        out[w] = (twins, texts)
    return out


def nameless(a):
    """{head: its English texts} of the heads no bilingual or English sense gives a meaning for (an own dictionary's
    equivalents are its texts), for a part of the heads"""
    code, n, hs, lex = a
    glosslexicon.LEXICON_DIR = os.path.join(lex, str(n))
    os.makedirs(glosslexicon.LEXICON_DIR, exist_ok=True)
    out = {}
    for h in hs:
        ss = glosslexicon.senses(code, "en", h)
        if not any(s.get("origin") != "own" and (s.get("equivalents") or s.get("definition")) for s in ss):
            out[h] = [q.get("text") or "" for s in ss for q in s.get("equivalents") or []]
    return out


def synonyms(code):
    """{key: {key}}: English words the dictionary gives side by side, one word each, under SYN headwords or more"""
    pair = collections.defaultdict(set)
    for h, sense in common.ro(os.path.join(common.DICT_DIR, "%s.db" % code)).execute("SELECT headword, sense FROM entry WHERE sense != ''"):
        for line in sense.split("\n"):
            one = set()
            for x in re.split(r"[,;/]| or ", re.sub(r"\([^)]*\)", "", line)):
                w = keys.words(re.sub(r"^\s*(to be|to|an|a|the|be)\s+", "", x))
                if len(w) == 1 and w[0] not in STOP:
                    one.add(plain(base(w[0])))
            for a in one:
                for b in one:
                    if a < b:
                        pair[(a, b)].add(h)
    S = collections.defaultdict(set)
    for (a, b), hs in pair.items():
        if len(hs) >= SYN:
            S[a].add(b)
            S[b].add(a)
    return S


def expressions(code, lemmas):
    """{first two lemmas: [(lemmas, English keys)]}: the dictionary's expressions of two words or more.
    lemmas: a function, [texts] -> [[lemma of each word of the text]], the language's own way of cutting and lemmatising"""
    c = common.ro(os.path.join(common.DICT_DIR, "%s.db" % code))
    E = collections.defaultdict(list)
    for h, s in c.execute("SELECT headword, sense FROM entry WHERE sense != '' AND length(headword) > 2"):
        E[h].append(s)
    for f, s in c.execute("SELECT f.form, e.sense FROM form f JOIN entry e ON e.id = f.entry_id WHERE e.sense != '' AND "
                          "length(f.form) > 2 AND f.note LIKE '%another spelling%'"):
        E[f].append(s)
    return _index(E, lemmas)


def named(code, lemmas):
    """({lemmas: the expression} of every headword of two lemmas or more, the bilingual dictionary's and the own ones',
    those of them the bilingual one gives no sense for)"""
    c = common.ro(os.path.join(common.DICT_DIR, "%s.db" % code))
    H = {h for (h,) in c.execute("SELECT headword FROM entry")}
    said = {h for (h,) in c.execute("SELECT headword FROM entry WHERE sense != ''")}
    said |= {h for (h,) in c.execute("SELECT f.form FROM form f JOIN entry e ON e.id = f.entry_id WHERE e.sense != '' AND "
                                     "f.note LIKE '%another spelling%'")}
    for p in common.own_paths(code):
        H |= {h for (h,) in common.ro(p).execute("SELECT word FROM entry")}
    H = sorted(h for h in H if len(h) > 2)
    out = {}
    for h, t in zip(H, lemmas(H)):
        if 2 <= len(t) <= glossunits.MAX_PIECES:
            out.setdefault(tuple(t), h)
    return out, {h for h in out.values() if h not in said}


def entries(code, lemmas):
    """the same of the entries already written, a single word's too"""
    E = collections.defaultdict(list)
    for r in ledger.read_tsv(os.path.join(common.DATA, "%s-en.written.tsv" % code)):
        E[r["head"]].append(r["meanings"])
    return _index(E, lemmas)


def _index(E, lemmas):
    H = sorted(E)
    out = collections.defaultdict(list)
    for h, t in zip(H, lemmas(H)):
        t = tuple(t)
        if t:
            out[t[:2]].append((t, set().union(*[text_keys(s) for s in E[h]])))
    return out


def covered(lem, expr):
    """{place: English keys} of the expressions of expressions() that stand in a sentence, given as its lemmas"""
    cover = collections.defaultdict(set)
    for i, w in enumerate(lem):
        for t, k in expr.get((w,), []) + expr.get(tuple(lem[i:i + 2]), []):
            if tuple(lem[i:i + len(t)]) == t:
                for z in range(i, i + len(t)):
                    cover[z] |= k
    return cover


def top_english(oc, n=3):
    got = collections.Counter(x for o in oc for x in set(o[3]))
    return sorted(got, key=lambda w: (-got[w], w))[:n]                 # ties by the word: the same count every run


def examples(gap, rows, english, n=3):
    """[{id, text, trans}]: the shortest sentence of each of the commonest unmet English words, then the shortest left.
    gap: occurrences (row, surface, closed?, [English bases], ...); rows: (id, text, translation)"""
    ex, seen = [], set()
    for e in english[:n] + [None] * n:
        for o in sorted((o for o in gap if e is None or e in o[3]), key=lambda o: (len(rows[o[0]][1]), rows[o[0]][0])):
            if rows[o[0]][1] not in seen:
                seen.add(rows[o[0]][1])
                ex.append({"id": rows[o[0]][0], "text": rows[o[0]][1], "trans": rows[o[0]][2]})
                break
    return ex
