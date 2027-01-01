# SPDX-License-Identifier: GPL-3.0-or-later
"""The count's expressions: what several words together mean, where a dictionary NAMES the expression and the bilingual
one gives no English for it.  Called by count.py after its words (one line: heads.update(expressions.add(globals()))).

Which ones: the headwords of several words of the language's own dictionary (زیر پا گذاشتن, به چشم خوردن) and those the
bilingual dictionary lists with no meaning; an expression the bilingual dictionary or the English tables give English
for is not one (glosslexicon.senses: its senses of origin "bilingual" and "en").  A pair of words no dictionary names
is never one.

How each is found in a sentence, as the reading finds its units (lib/glossunits.py, the same list of entries and the
same spellings of each): its words in order, each as written or as a form of its headword (گذاشت, نمی‌گذارد), side by
side.  An expression with a verb may also have up to the recipe's `gap_parse` words between its parts; the reading asks
the parse whether they belong together, the count asks the English: it must be one the expression has side by side
(twice at least), and not its words' own.  Never across a stop.  Where two overlap, the one of more words holds the words, a known expression as well as an unknown one.

What a gap is, the words' own measure on the whole expression: the English aligned to all its words meets no sense known
for the expression, and it is not just its words' own meanings side by side (an expression that says what its words say
leaves no reader without a meaning).

A gap that belongs to an expression of the list is no longer counted for its single words: the sentence is asked once.
Nor is a gap inside an expression the dictionaries DO give English for, where the English aligned to all its words meets
that meaning (Catalan de vegades, "sometimes": no gap of vegada): the reader has it. With words between the parts, only
by an English the expression also has side by side, twice at least, and not its words' own.
Same keep rule as the words: 3 gaps, a gap share of 0.15, a name in under half."""
import array
import collections
import json
import os
import re

import common
import examples
import glosslexicon
import glossunits
import headwords
import languages
import lookup

STOPS = re.compile(r"[.!?…;:,،؛؟»«\"“”()\[\]。、！？；：，「」『』（）]+")
MIN_GAPS, MIN_SHARE = 3, 0.15


def entries(code):
    """{id: (headword, is a verb's, [pieces, each way it is written], as the dictionary writes it)}: the spaced languages' from glossunits' list"""
    E = glossunits._entries(code)
    mine = tuple("%s.%s:" % (code, k) for k in common.OWN.get(code, ("wiktionary",)))
    out = {}
    for eid, (head, pos, pieces) in E.entry.items():
        if isinstance(eid, tuple) and not (eid[0] == "own" and str(eid[1]).startswith(mine)):
            continue
        if any(p in E.place for p in pieces) or "…" in head or "..." in head:
            continue                                    # an open place (به کسی آمدن): any word would fill it
        verb = pos == "verb" or glossunits._ends_in_verb(code, head)
        # (the own dictionary sets a joiner between the words of many, اداره‌شدن; the sentences where it is met write a space)
        out[eid] = (" ".join(x for x in glossunits.OWN_SPLIT.split(head) if x), verb, E.spellings.get(eid) or [pieces], head)
    return out


def entries_unspaced(code, cut):
    """the same for a language written without spaces: a headword of the dictionaries the word cut takes apart"""
    out, seen = {}, set()
    for p, col in ((os.path.join(common.DICT_DIR, "%s.db" % code), "headword"),) + tuple(
            (p, "word") for p in common.own_paths(code)):
        if not os.path.exists(p):
            continue
        for eid, head, pos in common.ro(p).execute("SELECT id, %s, pos FROM entry" % col):
            if head in seen or len(head) < 3:
                continue
            seen.add(head)
            pieces = tuple(cut(head))
            if 2 <= len(pieces) <= glossunits.MAX_PIECES and "".join(pieces) == head:
                out[(os.path.basename(p), eid)] = (head, (pos or "") == "verb", [pieces], head)
    return out


def word_keys(code, L, met=None):
    """word -> the pieces it can be: itself, its headwords, itself without a pronoun written on it (as glossunits
    reads a word; a grammar word only as itself); a word `met` once alone is only itself (the alignment has no link
    for it, and it is half of all the words to look up)"""
    gram, clitics, memo = glossunits._unit_grammar(code), glossunits.recipe(code).get("clitics") or (), {}
    pieces = glossunits._entries(code).by_piece if L.spaced else {}

    def of(w):
        if w not in memo:
            f = lookup._fold(w, L).replace("’", "'")
            ks, g = {f}, gram.get(f)
            if not (g and g["class"] not in glossunits.EDGE_OK) and (met is None or met.get(w, 0) > 1):
                x = {"i": 0, "at": 0, "len": len(w), "word": w, "fold": f}
                lem = glossunits._lemmas(code, x, None)
                if not any(g in x["_via"] for g in headwords.GUESS):       # never by a guess (جارو is no جا + را)
                    ks |= {lookup._fold(y, L) for y in lem}
                # (a pronoun comes off only a word rarer than what is left: سرم is سر, but اخم is no اخ)
                ks |= {f[:-len(c)] for c in clitics if f.endswith(c) and len(f) - len(c) >= 2 and f[:-len(c)] in pieces
                       and (met is None or met.get(f[:-len(c)], 0) > met.get(w, 0))}
            memo[w] = frozenset(ks)
        return memo[w]
    return of


def find(ents, sents, keys, gap_most, apart):
    """(n, id, (word indexes), widest gap) over the sentences: [(words, {index a stop follows})].  Those with words between
    their parts take only what no expression side by side holds"""
    first = collections.defaultdict(list)               # each spelling under its rarest piece
    held = collections.Counter(p for _h, _v, sp, *_x in ents.values() for v in sp for p in set(v))
    for eid, (_h, _v, sp, *_x) in ents.items():
        for v in sp:
            first[min(v, key=lambda p: (held[p], p))].append((eid, v))

    def walk(v, K, words, stops, most):
        out = []

        def go(pi, k0, chosen, wide):
            if pi == len(v):
                out.append((wide, tuple(chosen)))
                return
            k, skipped = k0, 0
            while k < len(words) and skipped <= most:
                if v[pi] in K[k]:
                    go(pi + 1, k + 1, chosen + [k], max(wide, skipped))
                if k in stops:
                    return
                skipped += words[k] not in apart        # a prefix written apart (می, نمی) takes no room
                k += 1
        for k in range(len(words)):
            if v[0] in K[k] and k not in stops:
                go(1, k + 1, [k], 0)
        return out

    for n, (words, stops) in enumerate(sents):
        K = [keys(w) for w in words]
        have = set().union(*K) if K else set()
        got = []
        for p in have:
            for eid, v in first.get(p, ()):
                if all(x in have for x in v):
                    for wide, at in walk(v, K, words, stops, gap_most if ents[eid][1] else 0):
                        got.append((-len(at), wide, at, eid, -sum(map(len, v))))
        used = set()
        # (of two on the same words the one of longer pieces: اخم کردن, not اخ with a pronoun on it)
        for ln, wide, at, eid, _l in sorted(got, key=lambda x: (x[1] > 0, x[0], x[1], x[4], x[2], str(x[3]))):
            if used & set(at):
                continue
            used |= set(at)
            yield n, eid, at, wide


def add(G):
    """The expressions that are gaps, as the count's heads; G: count.py's own names.  The words' counts lose the gaps
    an expression explains (G's gap, occ, eng, ex and heads are changed).  Another count (cutcount.py) hands over a dict
    of the same names: code, rows, S and T (the words of each pair), LINKS, fs, src_words, english, rare, NEG, STOP, AUX,
    NAMEW, dict_keys, form_lemmas, lemmas, moved, heads, gap, occ, eng, ex."""
    code, S, T, rows = G["code"], G["S"], G["T"], G["rows"]
    L = languages.get_or_default(code)
    ents = entries(code) if L.spaced else entries_unspaced(code, G["src_words"])
    R = glossunits.recipe(code)
    sents = []
    for n, (_r, s, _t) in enumerate(rows):              # where a stop follows a word: the sentence cut at its stops
        stops, k = set(), 0
        for part in STOPS.split(s):
            k += len(G["src_words"](part))
            stops.add(k - 1)
        sents.append((S[n], stops if k == len(S[n]) else {i for i in stops if i < len(S[n])}))
    links = {}

    def aligned(n):
        if n not in links:
            by = collections.defaultdict(set)
            ij = array.array("H", G["LINKS"][n])
            for i, j in zip(ij[::2], ij[1::2]):
                by[i].add(j)
            links.clear()                               # one sentence at a time
            links[n] = by
        return links[n]

    def english(n, at):
        js, en = sorted(set().union(*(aligned(n).get(i, set()) for i in at))), []
        for j in js:
            x = T[n][j]
            en += ["not", G["NEG"][x]] if x in G["NEG"] else ([] if x in G["STOP"] else [x])
        return js, en

    kn, also = {}, collections.defaultdict(set)
    for head, _v, _sp, written in ents.values():
        also[head].add(written)

    def sense(head):
        """(the bilingual dictionary or the English tables give it a meaning, every English key known for it)"""
        if head not in kn:
            ss = [s for h in {head, *also[head]} for s in G["english"](glosslexicon.senses(code, "en", h))]
            pool = set()
            for s in ss:
                for q in s.get("equivalents") or []:
                    pool |= G["rare"].text_keys(q.get("text"))
                pool |= G["rare"].text_keys(s.get("definition"))
            kn[head] = (any(s.get("origin") in ("bilingual", "en") and (s.get("equivalents") or s.get("definition"))
                            for s in ss), pool)
        return kn[head]

    occ, gaps, names, met = (collections.Counter() for _ in range(4))
    said = collections.defaultdict(collections.Counter)  # head -> English key -> the gaps that hold it
    eng, forms = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    ex, where, apart_n = collections.defaultdict(dict), collections.defaultdict(list), collections.Counter()
    step = collections.Counter()

    def count(n, head, at, apart):
        js, en = english(n, at)
        if not en or all(x in G["AUX"] or x == "not" for x in en):
            return
        ks = {x: set(G["rare"].ekeys(x)) for x in en if x != "not"}
        theirs = set().union(*(G["dict_keys"](S[n][i])[1] for i in at))
        if apart and not any(k & own[head] - theirs for k in ks.values()):
            return                                      # its English here is none it has side by side: chance neighbours
        occ[head] += 1
        caps = [j for j in js if T[n][j] in G["NAMEW"]]
        names[head] += bool(caps) and len(caps) == len([j for j in js if T[n][j] not in G["STOP"]])
        forms[head][(" " if L.spaced else "").join(S[n][i] for i in at)] += 1
        if any(k & sense(head)[1] for k in ks.values()):
            step["says a meaning known for it"] += 1
            return
        if all(k & theirs for k in ks.values()):
            step["says what its words say"] += 1
            return
        gaps[head] += 1
        apart_n[head] += apart
        eng[head][" ".join(en)] += 1
        said[head].update({k for x in ks.values() for k in x})
        where[head].append((n, at))
        examples.add(ex[head], " ".join(en), *rows[n])

    later, known, known_wide = [], [], []
    has = collections.defaultdict(collections.Counter)  # an expression with English -> the keys of it met side by side
    for n, eid, at, wide in find(ents, sents, word_keys(code, L, G["fs"]), R.get("gap_parse") or 0,
                                 set(R.get("prefix_apart") or ())):
        head = ents[eid][0]
        met[head] += 1
        if sense(head)[0]:
            ks = {k for x in english(n, at)[1] if x != "not" for k in G["rare"].ekeys(x)} & sense(head)[1]
            if ks and wide:
                known_wide.append((n, head, at, ks))
            elif ks:
                has[head].update(ks)
                known += [(n, i) for i in at]
            continue
        if wide:
            later.append((n, head, at))
        else:
            count(n, head, at, False)
    own = {h: {k for k, m in c.items() if m >= 2} for h, c in said.items()}
    for n, head, at in later:
        if own.get(head):
            count(n, head, at, True)
    for n, head, at, ks in known_wide:
        if any(has[head][k] >= 2 for k in ks - set().union(*(G["dict_keys"](S[n][i])[1] for i in at))):
            known += [(n, i) for i in at]
    new, gram = {}, glossunits._unit_grammar(code)
    grammar = {h: any(lookup._fold(p, L) in gram for p in sp[0]) for h, _v, sp, _w in ents.values()}
    for h, g in gaps.items():
        if grammar[h] and max(said[h].values()) < 0.3 * g:
            step["noise"] += 1      # a grammar word and its neighbour (در خانه), their English scattered: as the words' rule
            continue
        if g >= MIN_GAPS and g / occ[h] >= MIN_SHARE and names[h] < 0.5 * occ[h]:
            new[h] = {"head": h, "source": "expression", "gaps": g, "occ": occ[h], "per1000": 1000.0 * g / len(rows),
                      "forms": [f for f, _k in forms[h].most_common(5)], "english": [e for e, _k in eng[h].most_common(5)],
                      "examples": examples.pick(ex[h], eng[h], G["rare"].base), "dict_any": False,
                      "apart": apart_n[h]}
    G["EXPR_APART"] = [(h, x) for h in new for x in where[h] if x[1][-1] - x[1][0] >= len(x[1])]      # to look at
    answered = words_lose(G, set(known), aligned, 0)
    moved = words_lose(G, {(n, i) for h in new for n, at in where[h] for i in at}, aligned, 1)
    G["EXPR_ENGLISH"] = {h: dict(eng[h]) for h in new}
    G["EXPRESSIONS"] = {"step": "expressions", "named by a dictionary": len(ents), "met in the sentences": len(met),
                        "with English already": sum(1 for h in met if sense(h)[0]), "with a gap": len(gaps), "with a grammar word, their English scattered": step["noise"],
                        "occurrences that say a meaning known": step["says a meaning known for it"],
                        "occurrences that say what the words say": step["says what its words say"],
                        "added": len(new), "gaps taken from single words": moved[0], "single words that leave the list": moved[1],
                        "gaps of single words an expression with English answers": answered[0], "single words that leave the list by it": answered[1]}
    print(code, json.dumps(G["EXPRESSIONS"], ensure_ascii=False), flush=True)
    return new


def words_lose(G, taken, aligned, occurrence):
    """the single words' counts less the gaps their expression explains: (gaps moved, heads that leave the list);
    `occurrence`: 1 if the occurrence is another head's now, 0 if it stays the word's, with a meaning"""
    S, T, heads, moved, gone, touched = G["S"], G["T"], G["heads"], 0, 0, set()
    under = {w: l for w, l, _g in G["moved"]}           # a form the count put under the word it is a form of
    for n, i in sorted(taken):
        w = S[n][i]
        ls = G["lemmas"](w)
        h = ls[0] if ls else w
        h = under.get(h, h)
        if h not in heads:
            continue
        en = []
        for j in sorted(aligned(n).get(i, ())):
            x = T[n][j]
            en += ["not", G["NEG"][x]] if x in G["NEG"] else ([] if x in G["STOP"] else [x])
        if not en or all(x in G["AUX"] or x == "not" for x in en):
            continue
        have, pool = G["dict_keys"](w)
        ks = {k for x in en for k in G["rare"].ekeys(x)}
        if have and ks & pool or any(ks & G["dict_keys"](l)[1] for l in G["form_lemmas"](w)):
            continue
        moved += 1
        ref = G["rows"][n][0]
        H = heads[h]
        H["gaps"] -= 1
        H["occ"] -= occurrence
        H["per1000"] = 1000.0 * H["gaps"] / len(S)
        touched.add(h)
        G["eng"][h][" ".join(en)] -= 1
        examples.drop(G["ex"][h], ref)
        G["gap"][h] -= 1
        G["occ"][h] -= occurrence
    for h in touched:
        G["eng"][h] = +G["eng"][h]                      # (those at nought leave)
        heads[h]["english"] = [e for e, _k in G["eng"][h].most_common(5)]
        heads[h]["examples"] = examples.pick(G["ex"][h], G["eng"][h], G["rare"].base)
    for h in [h for h, x in heads.items() if x["source"] == "alignment" and (
            x["gaps"] < MIN_GAPS or x["gaps"] < MIN_SHARE * x["occ"])]:
        del heads[h]
        gone += 1
    return moved, gone
