# SPDX-License-Identifier: GPL-3.0-or-later
"""The gap count of a language whose text the line's own cutter cuts (common.CUTTER; Japanese since a0.8.11), no tokens.
count.py hands such a language here; every other language's count is count.py's, unchanged.  What differs, and why:

  words      cut by the engine's cutter (lib/words.py, SudachiPy), which is how the engine reads a sentence; longest
             match left pieces of other words (にな of に|なった, はまだ).  A word is counted under its DICTIONARY FORM by
             the cutter; a dependent verb after it (食べて|しまう) is a word of its own; a name by its tag is none.
  the test   an occurrence is a gap when its aligned English meets none of what the reader already has for it:
               the senses of the LEMMA (never an inflected form's own "past tense of ..."), through the spellings and
               "plural of ..." the dictionary names; of its PIECES where the dictionary has not the whole (数|時間);
               of an EXPRESSION of the dictionary that holds it in that sentence (お腹が空く over すく);
               of the WRITTEN entries already kept (the word's, or an expression's that holds it there);
               or an English word the dictionary itself gives beside one of those, as another word for the same thing,
               under two headwords or more (SYN: angry, mad) -- a translator's other word is no missing meaning.
  English    both sides taken to the headword by the form table of dict/en.db (lives, lived: live; bought: buy), an
             -ly taken off, then keys.key.
  twins      a word in kana is counted under a kanji headword only where the dictionary says the kana is that word's
             own spelling AND the same English goes to both in the sentences; never by the spelling alone (になった is
             not 担う).
  out        the grammar table's words, particles and auxiliaries by the cutter's tag, one kana, a name's English in
             half the occurrences, fewer than 3 gaps, a gap share under 0.15 (count.py's keep rule).
  examples   the shortest sentence of each of the commonest unmet English words first, so that a writer sees the
             meaning that is missing and not one chance translation.
An alignment step trains both ways in two processes; the rest in common.WORKERS."""
import collections
import hashlib
import json
import os
import random
import re
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import glosslexicon  # noqa: E402
import keys  # noqa: E402
import ledger  # noqa: E402
import lookup  # noqa: E402
import wordalign  # noqa: E402
import words  # noqa: E402
lookup.DICT_DIR = common.DICT_DIR

AUX = set("be is are was were been being am have has had having do does did will would shall should can could may might "
          "must not".split())
STOP = set("the a an of to in on at by for with from is are was were be been am it its this that these those and or "
           "but as so if than then there here he she they we you i me him her them us my your his our their s t d ll "
           "m re ve don didn doesn isn wasn weren aren ain won wouldn couldn shouldn haven hasn hadn mustn needn".split())
WORD = re.compile(r"^[\u3041-\u30ff\u3400-\u9fff\uf900-\ufaff\u30fc々]+$")
KANA1 = re.compile(r"^[\u3040-\u30ff]$")
KANA = re.compile(r"^[\u3040-\u30ff]+$")
INFLECTS = ("動詞", "形容詞")
CLOSED = ("助動詞", "助詞", "補助記号", "記号", "空白")
ENINFL = re.compile(r"\b(plural|past|participle|gerund|comparative|superlative|third-person)\b")
NOTEN = re.compile(r"spelling|alternative|abbreviation|obsolete|archaic|misspelling|dialectal")
FORMOF = re.compile(r"(?:form|plural|spelling|inflection) of ([^\s(),;“]+)")
SYN = 2          # headwords that must give two English words side by side
MINGAPS, MINSHARE = 3, 0.15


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


# ---- the language's words ------------------------------------------------------------------------------------------
FORMS = set()


def load_forms(code):
    c = common.ro(os.path.join(common.DICT_DIR, "%s.db" % code))
    FORMS.update(r[0] for r in c.execute("SELECT form FROM form"))
    FORMS.update(r[0] for r in c.execute("SELECT headword FROM entry"))


def tokens(code, text):
    """[(lemma, surface, closed?, name?)] of a sentence, by the line's cutter"""
    out = []
    for _sf, _r, _oov, ms in words._japanese_words(text, words.rules(code)):
        ms = [(m[0], m[1][0], m[1][1], m[2] or m[0]) for m in ms]
        n = 0
        while n < len(ms) and ms[n][1] == "接頭辞":
            n += 1
        n = n if n < len(ms) else 0
        k = n + 1
        while k < len(ms) and ms[k][1] == "接尾辞":
            k += 1
        core, surf = ms[:k], "".join(m[0] for m in ms[:k])
        name = all(m[2] == "固有名詞" for m in core)
        last = core[-1]
        lem = "".join(m[0] for m in core[:-1]) + (last[3] if last[1] in INFLECTS + ("接尾辞",) else last[0])
        if k > 1 and lem not in FORMS:          # a prefix or suffix the dictionary does not join: the pieces
            out += [(m[3] if m[1] in INFLECTS + ("接尾辞",) else m[0], m[0], m[1] in CLOSED, m[2] == "固有名詞") for m in core]
        else:
            out.append((lem, surf, ms[n][1] in CLOSED, name))
        out += [(m[3] if m[1] in INFLECTS else m[0], m[0], False, False) for m in ms[k:] if m[1] not in CLOSED]
    return [t for t in out if WORD.match(t[0])]


def _tokens(a):
    return tokens(*a)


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


def expressions(code, pool, with_written=True):
    """{first two lemmas: [(lemmas, English keys)]}: the dictionary's expressions of two words or more, and the written ones"""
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
    for h, t in zip(H, pool.map(_tokens, [(code, h) for h in H], chunksize=500)):
        t = tuple(x[0] for x in t)
        if t:
            out[t[:2]].append((t, set().union(*[text_keys(s) for s in E[h]])))
    return out


# ---- the count -----------------------------------------------------------------------------------------------------
def _train(a):
    return wordalign.train(*a)


def occurrences(code, maxp=10 ** 9, with_written=True, say=print):
    """(rows, {lemma: [(row, surface, closed?, [English bases], met?, a name's English?)]}, {lemma: kanji headwords})"""
    t0 = time.time()
    c = common.ro(common.corpus(code))
    rows = [("tatoeba:pair:%d" % i, s, t) for i, s, t in c.execute("SELECT id, src, dst FROM pair")]
    rows += [("%s:xpair:%d" % (k, i), s, t) for i, s, t, k in c.execute("SELECT id, src, dst, coll FROM xpair")
             if k not in common.SKIP_COLL.get(code, ())]
    random.Random(8721).shuffle(rows)
    rows = rows[:maxp]
    load_forms(code)
    load_english()
    with Pool(common.WORKERS) as pool:
        S = pool.map(_tokens, [(code, r[1]) for r in rows], chunksize=500)
        say("cut", len(rows), "pairs %.0f s" % (time.time() - t0), flush=True)
        expr = expressions(code, pool, with_written)
        met = collections.Counter(x[0] for s in S for x in s if not x[3])
        ws = [w for w, k in sorted(met.items(), key=lambda x: (-x[1], x[0])) if k >= MINGAPS and not KANA1.match(w)]
        lex = os.path.join(common.work(code), "lex-count")
        KN = {}
        n = common.WORKERS
        for r in pool.map(known, [(code, k, ws[k::n], lex) for k in range(n)], chunksize=1):
            KN.update(r)
        say("senses of", len(ws), "words %.0f s" % (time.time() - t0), flush=True)
    K = {w: set().union(*[text_keys(x) for x in v[1]] or [set()]) for w, v in KN.items()}
    syn = synonyms(code)
    RAW = [re.findall(r"[^\W\d_]+", r[2]) for r in rows]
    T = [[keys.fold(w) for w in x] for x in RAW]
    mid, cap = collections.Counter(), collections.Counter()
    for x in RAW:
        for w in x[1:]:
            mid[keys.fold(w)] += 1
            cap[keys.fold(w)] += w[:1].isupper()
    names = {w for w, k in mid.items() if k >= 2 and cap[w] >= 0.9 * k}
    TB = [[base(w) for w in x] for x in T]
    fs, ft = collections.Counter(x[0] for s in S for x in s), collections.Counter(w for x in TB for w in x)
    vs = {w: n for n, w in enumerate(w for w, k in fs.items() if k >= 2)}
    vt = {w: n for n, w in enumerate(w for w, k in ft.items() if k >= 2)}
    US, UT = len(vs), len(vt)
    NS, NT = US + 1, UT + 1
    P = [([vs.get(x[0], US) for x in a], [vt.get(w, UT) for w in b]) for a, b in zip(S, TB)]
    with Pool(2) as pool:
        fwd, bwd = pool.map(_train, [(P, NS, NT), ([(b, a) for a, b in P], NT, NS)])
    say("trained %.0f s" % (time.time() - t0), flush=True)
    O = collections.defaultdict(list)
    for n, (a, b) in enumerate(P):
        by = collections.defaultdict(list)
        for i, j in wordalign.links(a, b, fwd, bwd, NS, NT):
            by[i].append(j)
        lem = [x[0] for x in S[n]]
        cover = collections.defaultdict(set)            # token -> English of the expressions that hold it here
        for i, w in enumerate(lem):
            for t, k in expr.get((w,), []) + expr.get(tuple(lem[i:i + 2]), []):
                if tuple(lem[i:i + len(t)]) == t:
                    for z in range(i, i + len(t)):
                        cover[z] |= k
        for i, (w, sf, closed, name) in enumerate(S[n]):
            if name or w not in K or a[i] == US:
                continue
            en = [T[n][j] for j in sorted(by.get(i, ())) if T[n][j] not in STOP]
            if not en or all(x in AUX for x in en):
                continue
            ks = set().union(*[ekeys(x) for x in en])
            ks |= set().union(*[syn[x] for x in ks if x in syn])
            ok = not ks.isdisjoint(K[w]) or not ks.isdisjoint(cover.get(i, ()))
            O[w].append((n, sf, closed, [base(x) for x in en if x not in AUX], ok, all(x in names for x in en)))
    say("linked %.0f s" % (time.time() - t0), flush=True)
    return rows, O, {w: v[0] for w, v in KN.items()}


def top_english(oc, n=3):
    got = collections.Counter(x for o in oc for x in set(o[3]))
    return sorted(got, key=lambda w: (-got[w], w))[:n]                 # ties by the word: the same count every run


def heads(rows, O, twins, grammar, considered):
    """(the kept heads, the steps): twins joined, then what is out (above), then the keep rule"""
    steps, into = [], {}
    for w in sorted(O):
        if not KANA.match(w):
            continue
        en = top_english(O[w], 1)
        same = [h for h in twins.get(w, ()) if h in O and not KANA.match(h) and en and en[0] in top_english(O[h])]
        if same:
            into[w] = max(same, key=lambda h: (len(O[h]), h))
    groups = collections.defaultdict(list)
    for w in sorted(O):
        groups[into.get(w, w)].append(w)
    steps.append({"step": "a kana spelling counted with its kanji word, the same English going to both", "changed": len(into)})
    out, gone = [], collections.Counter()
    for h, ws in groups.items():
        oc = [o for w in ws for o in O[w]]
        gap = [o for o in oc if not o[4]]
        if len(gap) < MINGAPS or len(gap) / len(oc) < MINSHARE:
            gone["the dictionary's senses cover it (under 3 gaps, or a gap share under 0.15)"] += 1
            continue
        if any(w in grammar for w in ws) or sum(o[2] for o in oc) * 2 > len(oc):
            gone["grammar: the table's words, particles and auxiliaries by the cutter"] += 1
            continue
        if sum(o[5] for o in oc) * 2 >= len(oc):
            gone["a name"] += 1
            continue
        asked = [w for w in [h] + ws if w in considered]
        head = asked[0] if asked else h                 # a word asked before under either spelling is that head
        en = top_english(gap, 5)
        ex, seen = [], set()
        for e in en[:3] + [None, None, None]:
            for o in sorted((o for o in gap if e is None or e in o[3]), key=lambda o: (len(rows[o[0]][1]), rows[o[0]][0])):
                if rows[o[0]][1] not in seen:
                    seen.add(rows[o[0]][1])
                    ex.append({"id": rows[o[0]][0], "text": rows[o[0]][1], "trans": rows[o[0]][2]})
                    break
        surf = collections.Counter(o[1] for o in gap)
        out.append({"head": head, "source": "alignment", "gaps": len(gap), "occ": len(oc), "english": en,
                    "forms": [f for f, _k in surf.most_common(5)], "examples": ex})
    steps += [{"step": k, "removed": v} for k, v in gone.items()]
    out.sort(key=lambda x: (-x["gaps"], x["head"]))
    return out, steps


def dictionaries(code):
    """what the count read beside the collections, for its record"""
    out = []
    for p in [os.path.join(common.DICT_DIR, "%s.db" % code), os.path.join(common.DICT_DIR, "en.db")] + common.own_paths(code):
        if os.path.exists(p):
            with open(p, "rb") as f:
                out.append({"name": os.path.basename(p), "bytes": os.path.getsize(p), "sha256": hashlib.file_digest(f, "sha256").hexdigest()})
    return out


def main(code, out, maxp):
    import clean
    rows, O, twins = occurrences(code, maxp)
    hs, steps = heads(rows, O, twins, clean.grammar_words(code), ledger.considered(code))
    steps = [{"step": "cut by the line's cutter, counted by lemma (cutcount.py)", "lemmas_with_english": len(O)}] + steps
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"code": code, "pairs": len(rows), "cleaned": True, "dictionaries": dictionaries(code), "steps": steps, "heads": hs}, f, ensure_ascii=False, indent=0)
    print(code, "gap list", len(hs), json.dumps(steps, ensure_ascii=False))
