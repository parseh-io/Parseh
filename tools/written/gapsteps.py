# SPDX-License-Identifier: GPL-3.0-or-later
"""The steps of a gap count that are any language's: what a reader HAS for a word already, and whether the English a
sentence gave it is among that.  Nothing here names a language: what differs is given by the caller (the lemmas) or read
from the language's own dictionary.  cutcount.py counts with them.  A count that is to use them:

    load_english()                     once: dict/en.db's form table (lives, lived: live; bought: buy)
    ekeys(word), text_keys(text)       an English word's, or a text's, keys by headword, -ly off, then keys.key
    known((code, n, words, folder))    what the dictionary says for each LEMMA: its English texts, through the spellings
                                       and "plural of ..." it names, and its pieces' where it has not the whole; give it
                                       lemmas, never an inflected form, whose own line is only "past tense of ..."
    synonyms(code)                     English words the dictionary itself gives side by side
    expressions(code, lemmas)          its expressions, and the written entries, as lemmas; covered(): those in a sentence
    top_english(), examples()          the meanings that are missing, commonest first, and a sentence of each"""
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import glosslexicon  # noqa: E402
import keys  # noqa: E402
import ledger  # noqa: E402
import lookup  # noqa: E402
lookup.DICT_DIR = common.DICT_DIR

STOP = set("the a an of to in on at by for with from is are was were be been am it its this that these those and or "
           "but as so if than then there here he she they we you i me him her them us my your his our their s t d ll "
           "m re ve don didn doesn isn wasn weren aren ain won wouldn couldn shouldn haven hasn hadn mustn needn".split())
ENINFL = re.compile(r"\b(plural|past|participle|gerund|comparative|superlative|third-person)\b")
NOTEN = re.compile(r"spelling|alternative|abbreviation|obsolete|archaic|misspelling|dialectal")
FORMOF = re.compile(r"(?:form|plural|spelling|inflection) of ([^\s(),;“]+)")
SYN = 2          # headwords that must give two English words side by side


# ---- English -------------------------------------------------------------------------------------------------------
EN = {}


def load_english():
    p = os.path.join(common.DICT_DIR, "en.db")
    for f, h, n in common.ro(p).execute("SELECT f.form, e.headword, f.note FROM form f JOIN entry e ON e.id = f.entry_id"):
        if n and ENINFL.search(n) and not NOTEN.search(n):
            EN.setdefault(f.lower(), {}).setdefault(h.lower(), 0)
            EN[f.lower()][h.lower()] += 1


def bases(w):
    """every headword an English word is an inflection of, and itself (left: leave, left)"""
    return set(EN.get(w) or ()) | {w}


def base(w):
    b = EN.get(w)
    return max(sorted(b), key=b.get) if b else w


def plain(w):
    if len(w) > 4 and w.endswith("ily"):
        w = w[:-3] + "y"
    elif len(w) > 4 and w.endswith("ly"):
        w = w[:-2]
    k = keys.key(w)
    return k[:-1] if len(k) > 3 and k.endswith("e") else k


def ekeys(w):
    return {plain(b) for b in bases(w)}


def text_keys(t):
    return set().union(*[ekeys(w) for w in keys.words(t) if w not in STOP] or [set()])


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
                texts += [d] + [q.get("text") or "" for q in s.get("equivalents") or []]
                m = FORMOF.search(d)
                if m and m.group(1) not in ask and len(ask) < 14:
                    ask.append(m.group(1))
            k += 1
        out[w] = (twins, texts)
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


def expressions(code, lemmas, with_written=True):
    """{first two lemmas: [(lemmas, English keys)]}: the dictionary's expressions of two words or more, and the written ones.
    lemmas: a function, [texts] -> [[lemma of each word of the text]], the language's own way of cutting and lemmatising"""
    c = common.ro(os.path.join(common.DICT_DIR, "%s.db" % code))
    E = collections.defaultdict(list)
    for h, s in c.execute("SELECT headword, sense FROM entry WHERE sense != '' AND length(headword) > 2"):
        E[h].append(s)
    for f, s in c.execute("SELECT f.form, e.sense FROM form f JOIN entry e ON e.id = f.entry_id WHERE e.sense != '' AND "
                          "length(f.form) > 2 AND f.note LIKE '%another spelling%'"):
        E[f].append(s)
    for r in ledger.read_tsv(os.path.join(common.DATA, "%s-en.written.tsv" % code)) if with_written else []:
        E[r["head"]].append(r["meanings"])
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
