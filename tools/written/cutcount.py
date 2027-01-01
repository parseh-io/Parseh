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
  expressions  one a dictionary names and gives no English for (expressions.py's rules, on the cutter's lemmas): its words
             side by side and only the last inflected, never across a stop, the one of more words first. A gap when the English aligned to all its
             words is none known for it and not just what its words say; such a gap leaves its single words.
  examples   the shortest sentence of each of the commonest unmet English words first, so that a writer sees the
             meaning that is missing and not one chance translation.
An alignment step trains both ways in two processes; the rest in common.WORKERS."""
import collections
import json
import os
import random
import re
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
from expressions import STOPS, find  # noqa: E402
from gapsteps import covered, entries, examples, expressions, known, named, nameless, synonyms, top_english  # noqa: E402
import keys  # noqa: E402
from keys import STOP, base, ekeys, text_keys  # noqa: E402
import ledger  # noqa: E402
import lookup  # noqa: E402
import wordalign  # noqa: E402
import words  # noqa: E402
lookup.DICT_DIR = common.DICT_DIR

AUX = set("be is are was were been being am have has had having do does did will would shall should can could may might "
          "must not".split())
NEG = set("don didn doesn isn wasn weren aren ain won wouldn couldn shouldn haven hasn hadn mustn needn".split())   # of don't ...
WORD = re.compile(r"^[\u3041-\u30ff\u3400-\u9fff\uf900-\ufaff\u30fc々]+$")
KANA1 = re.compile(r"^[\u3040-\u30ff]$")
KANA = re.compile(r"^[\u3040-\u30ff]+$")
INFLECTS = ("動詞", "形容詞")
CLOSED = ("助動詞", "助詞", "補助記号", "記号", "空白")
MINGAPS, MINSHARE = 3, 0.15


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


# ---- the count -----------------------------------------------------------------------------------------------------
def _train(a):
    return wordalign.train(*a)


def occurrences(code, maxp=10 ** 9, say=print):
    """(rows, {lemma: [(row, surface, closed?, [English bases], met?, a name's English?, met without the written entries?,
    its place)]}, {lemma: kanji headwords}, {expression without English: the same, its places})"""
    t0 = time.time()
    c = common.ro(common.corpus(code))
    rows = [("tatoeba:pair:%d" % i, s, t) for i, s, t in c.execute("SELECT id, src, dst FROM pair")]
    rows += [("%s:xpair:%d" % (k, i), s, t) for i, s, t, k in c.execute("SELECT id, src, dst, coll FROM xpair")
             if k not in common.SKIP_COLL.get(code, ())]
    random.Random(8721).shuffle(rows)
    rows = rows[:maxp]
    load_forms(code)
    common.need_dictionaries(code)
    keys.load_english(os.path.join(common.DICT_DIR, "en.db"))
    with Pool(common.WORKERS) as pool:
        S = pool.map(_tokens, [(code, r[1]) for r in rows], chunksize=500)
        say("cut", len(rows), "pairs %.0f s" % (time.time() - t0), flush=True)
        def lemmas(H):
            return [[x[0] for x in t] for t in pool.map(_tokens, [(code, h) for h in H], chunksize=500)]
        expr, mine = expressions(code, lemmas), entries(code, lemmas)
        many = named(code, lemmas)
        met = collections.Counter(x[0] for s in S for x in s if not x[3])
        ws = [w for w, k in sorted(met.items(), key=lambda x: (-x[1], x[0])) if k >= MINGAPS and not KANA1.match(w)]
        lex = os.path.join(common.work(code), "lex-count")
        KN = {}
        n = common.WORKERS
        for r in pool.map(known, [(code, k, ws[k::n], lex) for k in range(n)], chunksize=1):
            KN.update(r)
        at, own = expressions_met(code, *many, rows, S, pool, lex)
        say("expressions without English", len(own), "%.0f s" % (time.time() - t0), flush=True)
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
    O, X = collections.defaultdict(list), collections.defaultdict(list)
    for n, (a, b) in enumerate(P):
        by = collections.defaultdict(list)
        for i, j in wordalign.links(a, b, fwd, bwd, NS, NT):
            by[i].append(j)
        lem = [x[0] for x in S[n]]
        cover, more = covered(lem, expr), covered(lem, mine)
        for h, places in at.get(n, ()):
            en = [T[n][j] for j in sorted({j for i in places for j in by.get(i, ())}) if T[n][j] not in STOP and T[n][j] not in NEG]
            if not en or all(x in AUX for x in en):
                continue
            ks = [set(ekeys(x)) for x in en]
            ks = [k.union(*[syn[x] for x in k if x in syn]) for k in ks]
            words = set().union(*[K.get(lem[i], set()) | set(cover.get(i, ())) for i in places])
            new = set().union(*[more.get(i, set()) for i in places])
            ok = any(k & own[h] for k in ks) or all(k & words for k in ks)
            X[h].append((n, "".join(S[n][i][1] for i in places), False, [base(x) for x in en if x not in AUX],
                         ok or any(k & new for k in ks), all(x in names for x in en), ok, places))
        for i, (w, sf, closed, name) in enumerate(S[n]):
            if name or w not in K or a[i] == US:
                continue
            en = [T[n][j] for j in sorted(by.get(i, ())) if T[n][j] not in STOP and T[n][j] not in NEG]
            if not en or all(x in AUX for x in en):
                continue
            ks = set().union(*[ekeys(x) for x in en])
            ks |= set().union(*[syn[x] for x in ks if x in syn])
            ok = not ks.isdisjoint(K[w]) or not ks.isdisjoint(cover.get(i, ()))
            O[w].append((n, sf, closed, [base(x) for x in en if x not in AUX], ok or not ks.isdisjoint(more.get(i, ())),
                         all(x in names for x in en), ok, i))
    say("linked %.0f s" % (time.time() - t0), flush=True)
    return rows, O, {w: v[0] for w, v in KN.items()}, X


def expressions_met(code, many, silent, rows, S, pool, lex):
    """({row: [(expression, its places)]}, {expression: its English keys}) of those met MINGAPS times with no English.
    A known expression holds its words too: what it covers is no other's"""
    ents = {t: (h, False, [t], h) for t, h in many.items()}
    at, met = collections.defaultdict(list), collections.Counter()
    one = {}
    for n, t, places, _wide in find(ents, [([x[0] for x in s], ()) for s in S], lambda w: one.setdefault(w, frozenset({w})), 0, ()):
        if many[t] not in silent or not stands(many[t], rows[n][1], S[n], places):
            continue
        at[n].append((many[t], places))
        met[many[t]] += 1
    hs = sorted(h for h, k in met.items() if k >= MINGAPS)
    own = {}
    for r in pool.map(nameless, [(code, k, hs[k::common.WORKERS], lex) for k in range(common.WORKERS)], chunksize=1):
        own.update({h: set().union(*[text_keys(x) for x in v] or [set()]) for h, v in r.items()})
    return {n: kept for n, v in at.items() if (kept := [x for x in v if x[0] in own])}, own


def stands(head, text, toks, places):
    """is the expression there, and not only its lemmas: particles and names alone are none; only its last word inflects
    (する|ぬ|の of しないの is not しろぬの, "white cloth"); one in kana alone is its words as written, none left out, and
    does not begin with a particle (いる|か of いたか is not いたか, "a beggar monk"; は|あり is not はあり, "winged ant")"""
    if all(toks[i][2] or toks[i][3] for i in places) or KANA.match(head) and (
            toks[places[0]][2] or head != "".join(toks[i][1] for i in places)):
        return False
    return head.startswith("".join(toks[i][1] for i in places[:-1])) and joined(text, toks, places)


def joined(text, toks, places):
    """do these words stand in the text with no stop between them"""
    k, first, last = 0, 0, 0
    for i, x in enumerate(toks[:places[-1] + 1]):
        k = max(k, text.find(x[1], k))
        if i == places[0]:
            first = k
        last = k
        k += len(x[1])
    return not STOPS.search(text[first:last])


def expression_heads(rows, X, O, grammar):
    """(the heads, the words' occurrences less the gaps they explain, what was left out), by expressions.py's rules"""
    out, taken, gone = [], set(), collections.Counter()
    for h in sorted(X):
        oc, gap = X[h], [o for o in X[h] if not o[4]]
        if len(gap) < MINGAPS or len(gap) / len(oc) < MINSHARE:
            gone["covered, or under the keep rule"] += 1
            continue
        if h in grammar or sum(o[5] for o in oc) * 2 >= len(oc):
            gone["a name, or a grammar word"] += 1
            continue
        said = collections.Counter(x for o in gap for x in set(o[3]))
        if max(said.values()) < 0.3 * len(gap):         # its words' chance translations
            gone["their English scattered"] += 1
            continue
        en = top_english(gap, 5)
        out.append({"head": h, "source": "expression", "gaps": len(gap), "occ": len(oc), "english": en,
                    "forms": [f for f, _k in collections.Counter(o[1] for o in gap).most_common(5)], "examples": examples(gap, rows, en)})
        taken |= {(o[0], i) for o in gap for i in o[7]}
    left = {w: [o for o in oc if o[4] or (o[0], o[7]) not in taken] for w, oc in O.items()}
    return out, {w: oc for w, oc in left.items() if oc}, gone


def heads(rows, O, twins, grammar, considered):
    """(the kept heads, the steps, the grammar words left out, {word: the head it is counted under}): twins joined,
    then what is out (above), then the keep rule"""
    steps, into, noise, under = [], {}, [], {}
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
        asked = [w for w in [h] + ws if w in considered]
        head = asked[0] if asked else h                 # a word asked before under either spelling is that head
        under.update((w, head) for w in ws)
        oc = [o for w in ws for o in O[w]]
        gap = [o for o in oc if not o[4]]
        if len(gap) < MINGAPS or len(gap) / len(oc) < MINSHARE:
            gone["the dictionary's senses cover it (under 3 gaps, or a gap share under 0.15)"] += 1
            continue
        if any(w in grammar for w in ws) or sum(o[2] for o in oc) * 2 > len(oc):
            gone["grammar: the table's words, particles and auxiliaries by the cutter"] += 1
            noise.append(head)
            continue
        if sum(o[5] for o in oc) * 2 >= len(oc):
            gone["a name"] += 1
            continue
        en = top_english(gap, 5)
        surf = collections.Counter(o[1] for o in gap)
        out.append({"head": head, "source": "alignment", "gaps": len(gap), "occ": len(oc), "english": en,
                    "forms": [f for f, _k in surf.most_common(5)], "examples": examples(gap, rows, en)})
    steps += [{"step": k, "removed": v} for k, v in gone.items()]
    out.sort(key=lambda x: (-x["gaps"], x["head"]))
    return out, steps, noise, under


def write(code, out, rows, O, twins, by_dictionary=False, X=None):
    """a count and what coverage.py reads of it (every word with a gap, before the keep rule).  by_dictionary: the gaps
    the dictionary leaves, as if no entry had been written; coverage.py measures the entries on those"""
    import clean
    if by_dictionary:
        O, X = ({w: [o[:4] + (o[6],) + o[5:] for o in oc] for w, oc in z.items()} for z in (O, X or {}))
    grammar, n = clean.grammar_words(code), sum(not o[4] for oc in O.values() for o in oc)
    units, O, gone = expression_heads(rows, X or {}, O, grammar)
    hs, steps, noise, under = heads(rows, O, twins, grammar, ledger.considered(code))
    steps = [{"step": "cut by the line's cutter, counted by lemma (cutcount.py)", "lemmas_with_english": len(O)},
             dict({"step": "expressions a dictionary names without English", "met": len(X or {}), "added": len(units),
                   "gaps taken from single words": n - sum(not o[4] for oc in O.values() for o in oc)}, **gone)] + steps
    words_listed = [h["head"] for h in hs]
    hs = sorted(hs + units, key=lambda x: (-x["gaps"], x["head"]))
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"code": code, "pairs": len(rows), "cleaned": True, "by_dictionary": by_dictionary, "closed_noise": noise,
                   "dictionaries": common.dictionaries(code), "steps": steps, "heads": hs}, f, ensure_ascii=False, indent=0)
    met, unmet = collections.Counter(), collections.defaultdict(list)
    for w, oc in O.items():
        met[under[w]] += len(oc)
        unmet[under[w]] += [o for o in oc if not o[4]]
    unmet = {w: g for w, g in unmet.items() if g}
    with open(out.replace(".json", ".stats.json"), "w", encoding="utf-8") as f:
        json.dump({"code": code, "pairs": len(rows), "gap_by_head": {w: len(g) for w, g in unmet.items()},
                   "occ_by_head": {w: met[w] for w in unmet}, "listed": words_listed,
                   "english_by_head": {w: dict(collections.Counter(" ".join(o[3]) for o in g)) for w, g in
                                       list(unmet.items()) + [(u["head"], [o for o in X[u["head"]] if not o[4]]) for u in units]}},
                  f, ensure_ascii=False)
    return hs, steps


def main(code, out, maxp):
    rows, O, twins, X = occurrences(code, maxp)
    hs, steps = write(code, out, rows, O, twins, False, X)
    write(code, out.replace(".json", ".dictionary.json"), rows, O, twins, True, X)
    print(code, "gap list", len(hs), json.dumps(steps, ensure_ascii=False))
