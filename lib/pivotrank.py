# SPDX-License-Identifier: GPL-3.0-or-later
"""The order of a word's senses and equivalents where the pair has no English: Persian -> Italian, Turkish -> Italian.

Such a pair is reached through English twice.  The learner's dictionary names an English equivalent for each sense
("کردن: to do"), and en.db's translation tables give that English word's Italian ("do: fare").  Each step alone
picks badly:
- the first table read is often a row the dump could not place ("do": andare), and
- a preposition's English ("to", "by") reaches a noun's or an adverb's table ("by": vicino, accanto).
The senses are then written in the dictionary's order, with a vulgar sense ("to fuck": fottere, scopare) or a rare
homograph's entry (به "quince") listed like any other.

`order(code, gloss, text, w)` re-ranks one compiled word (lib/glosslexicon.py's `_Word`), in place, from evidence
already on the computer:
- the English step: the order of the English equivalents in the line, the line's place in the dictionary, and the
  sentence counts the pair's collection gave each English word (dict's L2, xx-en);
- the Italian step: the English entry's part of speech and its sense's labels, whether the dump placed the row under
  a sense, and the counts English -> Italian (L2, en-yy);
- the labels on the learner's sense: a sense labelled vulgar, slang, archaic, rare (MARKED) never comes before an
  unlabelled one;
- agreement: an Italian word reached through two English equivalents of the same sense comes before one reached
  through one;
- the pair's composed counts (L2, xx-yy).

What it changes:
- each bilingual sense's equivalents are re-pivoted with the sense's part of speech, the ones its old pivot alone
  gave and this one does not are dropped (do: andare), and they are ordered by the score below;
- the senses are ordered: unmarked before marked; for a grammar word its function senses first; then in the
  dictionary's order, a sense moving ahead of an earlier one only on five times its sentences (the English step's
  counts folded by English headword, wrapped -> wrap, a grammar word's forms never: is is not "to be").
Every sense is marked `ranked`: its `eq` is already in order, and the writer keeps that order (see docs, hand-over).

Nothing is fetched, nothing is learned from a model; English as either side is left as it was."""
import collections
import math
import re
import sqlite3

import glossline

RULES = 4

# A sense or a table so labelled is a register or a time the learner does not meet first.
MARKED = ("vulgar", "slang", "archaic", "obsolete", "dated", "rare", "historical", "dialectal", "offensive",
          "derogatory", "slur", "euphemistic", "humorous", "poetic", "Classical-Persian", "uncommon", "nonstandard",
          "childish", "Internet", "proscribed")
# A domain in the line's own leading brackets: "(botany) quince", "(zoology) ..."
DOMAIN = re.compile(r"^\s*\((?:[^()]*\b(?:botany|zoology|plant|animal|bird|fish|insect|mineral|chemistry|anatomy|"
                    r"medicine|music|law|military|nautical|astronomy|mythology|religion|Islam|card games?|chess|"
                    r"sports?|mathematics|geometry|physics|grammar|linguistics|computing|finance)\b[^()]*)\)", re.I)
# The parts of speech one family each: a preposition's English reaches a preposition's table, never a noun's
_POS_FAMILY = {"prep": "prep", "postp": "prep", "circumpos": "prep", "conj": "conj", "verb": "verb", "noun": "noun",
               "name": "noun", "adj": "adj", "adv": "adv", "pron": "pron", "det": "det", "article": "det",
               "num": "num", "particle": "particle", "intj": "intj", "phrase": "phrase"}
FUNCTION = ("prep", "conj", "det", "pron", "particle")
MODIFIERS = ("det", "pron", "adj", "adv", "num")
NARROWED = set()       # (English item, gloss) read in only some of its tables by `near`: a word of two senses

_L2 = {}
_ROWS = {}
_TAGS = {}


def _fam(pos):
    return _POS_FAMILY.get((pos or "").split()[0] if pos else "", (pos or "").split()[0] if pos else "")


def marked(labels, definition=""):
    """Is a sense of this label line (comma-separated tags) or this definition one the learner does not meet
    first?"""
    tags = {t.strip() for t in re.split(r"[,;]", labels or "")}
    if tags & set(MARKED):
        return True
    return bool(DOMAIN.match(definition or ""))


def _l2(code, gloss, word):
    """{equivalent: count} the pair's sentence collection gave `word` (dict's L2), {} where it has none."""
    _fresh(code, gloss)
    key = (code, gloss, word)
    if key not in _L2:
        try:
            import glosscorpus
            d = glosscorpus.details(code, gloss, word) or {}
        except Exception:               # noqa: BLE001  no collection: no counts
            d = {}
        _L2[key] = {e["text"].casefold(): e["count"] for e in d.get("equivalents") or ()}
        if len(_L2) > 100000:
            _L2.clear()
    return _L2[key]


_SEEN = {}


def _fresh(*codes):
    """Empty every cache made of these languages' dictionaries when one of them changed (installed or rebuilt from
    Settings while the server runs): the English dictionary for _ROWS, _TAGS, _FOLD; the gloss language's for _BACK;
    the pair's collection for _L2 (its file is the gloss language's dictionary's neighbour, rebuilt with it)."""
    import owndict
    for code in codes:
        st = owndict.stamp(code)
        if _SEEN.get(code) != st:
            if code in _SEEN:
                for cache in (_ROWS, _TAGS, _FOLD, _BACK, _LINE, _L2):
                    cache.clear()
            _SEEN[code] = st


def _en_entries(word):
    """English entries headed `word` -> [(id, pos, [tags per line])]."""
    _fresh("en")
    if word in _ROWS:
        return _ROWS[word]
    import lookup
    c = lookup._conn("en")
    out = []
    if c is not None:
        try:
            for eid, pos, tags in c.execute("SELECT id, pos, sense_tags FROM entry WHERE headword = ? ORDER BY id",
                                            (word,)):
                out.append((eid, pos or "", (tags or "").split("\n")))
        except sqlite3.Error:
            out = []
    if len(_ROWS) > 50000:
        _ROWS.clear()
    _ROWS[word] = out
    return out


def _tables(word, gloss):
    """[(entry id, entry order, pos, line, heading, word, line tags)] of the English `word`'s rows into `gloss`."""
    _fresh("en", gloss)
    key = (word, gloss)
    if key in _TAGS:
        return _TAGS[key]
    import lookup
    c = lookup._conn("en")
    out = []
    if c is not None:
        for k, (eid, pos, tags) in enumerate(_en_entries(word)):
            try:
                rows = c.execute("SELECT line, sense, word FROM translation WHERE entry_id = ? AND lang = ? "
                                 "ORDER BY rowid", (eid, gloss)).fetchall()
            except sqlite3.Error:
                rows = []
            for line, heading, w in rows:
                t = tags[line] if line is not None and 0 <= line < len(tags) else ""
                for x in glossline.table_items(w):
                    out.append((eid, k, pos, line if line is not None else -1, heading or "", x, t))
    if len(_TAGS) > 50000:
        _TAGS.clear()
    _TAGS[key] = out
    return out


def _bare(item):
    return item[3:] if item.lower().startswith("to ") else item


_STOP = {"the", "and", "for", "with", "from", "that", "which", "who", "something", "someone", "one", "used", "also",
         "into", "than", "very", "more", "most", "not", "any", "such"}


def _words(t):
    return {x for x in re.findall(r"[a-z]+", (t or "").lower()) if len(x) > 2 and x not in _STOP}


def pivot(item, gloss, hint="", pos="", n=2, near=""):
    """An English equivalent of a sense of part of speech `pos` -> its `n` best words in `gloss`, best first, each
    with its score: [(word, score)].  Scored by the L2 count English -> `gloss` (the witness), the table's place
    (placed by the dump, the entry's first sense), its heading sharing the line's words, and its labels; only the
    tables of the sense's part of speech where there are such (a preposition's "to" never reaches a noun).  `near`:
    the headings of the sense's first English item, for a later one: where some of this item's tables share their
    words, only those are read (çok "very, too": too's "(degree) more than enough", never "likewise")."""
    bare = _bare(item)
    rows = _tables(bare, gloss) or (_tables(item, gloss) if bare != item else [])
    if not rows:
        return []
    want = "verb" if item.lower().startswith("to ") and _fam(pos) in ("", "verb") else _fam(pos)
    if want:
        same = [r for r in rows if _fam(r[2]) == want]
        if not same and want in MODIFIERS:
            # a modifier's English never reaches a noun's or a verb's table: "much, plenty", never plenty's
            # cuccagna; تو "you, thou", never "to thou", dare del tu.  A verb's or a conjunction's still may reach
            # another's (var "there is": c'è, diye "in order to": per)
            same = [r for r in rows if _fam(r[2]) not in ("noun", "verb")]
            if not same:
                return []
        rows = same or rows
    nw = _words(near)
    if nw:
        close = [r for r in rows if nw & _words(r[4])]
        if close and len(close) < len(rows):
            NARROWED.add((item, gloss))
        rows = close or rows
    counts = _l2("en", gloss, bare)
    total = sum(counts.values()) or 0
    hw = set(re.findall(r"\w+", (hint or "").lower())) - set(re.findall(r"\w+", item.lower()))
    tables = list(collections.OrderedDict.fromkeys((r[0], r[3], r[4]) for r in rows))
    best = {}
    for eid, k, _pos, line, heading, w, tags in rows:
        t = tables.index((eid, line, heading))
        s = 0.0
        cnt = counts.get(w.casefold(), 0)
        if total:
            s += 2.0 * cnt / total + 0.5 * min(1.0, math.log1p(cnt) / 6)
        s += 1.2 * _back(gloss, w, bare)
        s += 0.5 / (1 + t) + 0.2 / (1 + k)
        s += 0.4 * min(2, len(hw & set(re.findall(r"\w+", heading.lower()))))
        # the sense's other words on the gloss word's own line (تو "you, thou (informal, singular)": tu "you
        # (singular); thou" before te "you, thee")
        s += 0.4 * min(2, len(hw & _LINE.get((gloss, w, bare), set())))
        if marked(tags, heading):
            s -= 1.5
        if _affix(w):
            continue                    # an affix ("-mente", "-are"): never a word's equivalent
        key = w.casefold()
        if key not in best or s > best[key][1]:
            best[key] = (w, s)
        else:
            best[key] = (best[key][0], best[key][1] + 0.1)     # a second table giving it: a little more
    got = sorted(best.values(), key=lambda x: -x[1])[:n]
    # a second word only near the first, or one the way back confirms (do: fare, never andare beside it)
    return got[:1] + [x for x in got[1:] if x[1] >= 0.6 * got[0][1] or _back(gloss, x[0], bare) > 0]


_BACK = {}
_LINE = {}               # (gloss, word, item) -> the words of the line the way back found item on
_FOLD = {}               # an English form -> its headwords (wrapped -> wrap)


def _back(gloss, word, item):
    """The way back: does the gloss language's own dictionary give `item` for `word` (or the headword it is a form
    of), and how early?  1 on its first line, 1/2 on its second..., half that where the item is only a word of the
    line ("fare: to do" 1, "andare: to go | to be agreeable" nothing for "do", "ti" -> tu: "you (singular)" 1)."""
    _fresh("en", gloss)
    key = (gloss, word, item)
    if key in _BACK:
        return _BACK[key]
    import lookup
    best = 0.0
    want = item.casefold()
    try:
        c = lookup._conn(gloss)
    except Exception:                   # noqa: BLE001
        c = None
    if c is not None:
        try:
            rows = c.execute("SELECT pos, sense, sense_tags FROM entry WHERE headword = ? ORDER BY id",
                             (word,)).fetchall()
            if not rows:
                ids = [h["entry"] for h in lookup.headwords(gloss, word)][:3]
                rows = [c.execute("SELECT pos, sense, sense_tags FROM entry WHERE id = ?", (i,)).fetchone()
                        for i in ids]
        except (sqlite3.Error, Exception):      # noqa: BLE001
            rows = []
        for r in [x for x in rows if x]:
            lines = (r[1] or "").split("\n")[:8]
            tags = (r[2] or "").split("\n")
            for i, ln in enumerate(lines):
                eqs = {_bare(x).casefold() for x in glossline.read(ln, r[0] or "", tags[i] if i < len(tags) else "")
                       ["equivalents"]}
                got = 1.0 / (1 + i) if want in eqs else 0.5 / (1 + i) if want in re.findall(r"\w+", ln.casefold()) \
                    else 0.0
                if got > best:
                    best = got
                    _LINE[key] = set(re.findall(r"\w+", ln.casefold())) - {want}
    if len(_BACK) > 100000:
        _BACK.clear()
        _LINE.clear()
    _BACK[key] = best
    return best


def _affix(word):
    w = (word or "").strip()
    return w.startswith("-") or w.endswith("-")


_VIA = re.compile(r" via (.+)$")


def _via(ref):
    m = _VIA.search(ref or "")
    return m.group(1) if m else None


def _grammar(code, text):
    try:
        import glossunits
        return text in glossunits.grammar_words(code)
    except Exception:                   # noqa: BLE001
        return False


def applies(code, gloss):
    """Only a pair reached through English: neither side English."""
    return code.split(".")[0] != "en" and gloss != "en"


def order(code, gloss, text, w):
    """Re-rank the compiled word `w` of `text` (glosslexicon._Word) in place, for a pair without English.  -> w."""
    if not applies(code, gloss):
        return w
    base = code.split(".")[0]
    xen = _fold(_l2(code, "en", text))      # the English step's witness: کردن -> do 3250, made 1490 (and make)
    xit = _l2(code, gloss, text)            # the composed counts: کردن -> fare 3250
    gram = _grammar(base, text)
    # a function word's own senses have no counts (the collection aligns no grammar word): its dictionary's order
    # stands, or بهتر's 1,476 sentences put به "better" before "to"
    first = next((x for x in w.senses if x["origin"] == "bilingual"), None)
    still = gram or (first is not None and _fam(first.get("pos")) in FUNCTION)
    for s in w.senses:
        _repivot(s, gloss, xen)
        _rank_eq(s, gloss, xit, xen)
        s["ranked"] = True
    ev = {id(s): _evidence(s, xen, xit) for s in w.senses}
    pos0 = {id(s): n for n, s in enumerate(w.senses)}

    def group(s):
        fam = _fam(s.get("pos"))
        return (marked(s.get("labels"), s.get("definition")),
                bool(gram) and fam not in FUNCTION,
                _ORIGIN.get(s["origin"], 3),
                not s["eq"])
    out = []
    for s in sorted(w.senses, key=lambda x: (group(x), pos0[id(x)])):
        # a sense moves ahead of an earlier one of its group only on clearly more sentences: five times as many,
        # and nine at least (پیچیدن: "turn" 105 stays after "wrap" 71; حال "mood" 55 after "condition" 12)
        i = len(out)
        movable = not (still or _fam(s.get("pos")) in FUNCTION)
        while movable and i and group(out[i - 1]) == group(s) and _fam(out[i - 1].get("pos")) not in FUNCTION \
                and ev[id(s)] >= max(9, 5 * ev[id(out[i - 1])]):
            i -= 1
        out.insert(i, s)
    w.senses[:] = out
    return w


_ORIGIN = {"pack": 0, "bilingual": 0, "corpus": 1, "own": 2, "en": 2}


def _fold(xen):
    """The English step's counts by headword as well as by form (wrapped 71 counts for wrap too)."""
    import lookup
    _fresh("en")
    out = collections.Counter()
    for k, c in xen.items():
        if k not in _FOLD:
            try:
                _FOLD[k] = {h["headword"].casefold() for h in lookup.headwords("en", k)} - {k}
                if _grammar("en", k) or any(_grammar("en", h) for h in _FOLD[k]):
                    _FOLD[k] = set()    # is, did, has: a grammar word's forms are its own (شدن "is" 20,885,
                    #                     passive, never the sense "to be")
            except Exception:           # noqa: BLE001
                _FOLD[k] = set()
            if len(_FOLD) > 100000:
                _FOLD.clear()
        out[k] += c
        for h in _FOLD.get(k, ()):
            out[h] += c
    return out


def _said(gloss, word, xen, own=()):
    """Do the sentences' own English words, beyond the sense's own English items `own`, say `word`?  The way back
    from `word` to the commonest of them, more where the count is larger (حدود "neighborhood, vicinity", read
    "about" 304 and "around" 23: intorno "around, round"; quartiere "district" nothing).  The sense's own items
    are left to the pivot: مورد's "case" would say cassa "box, case" as well as caso."""
    best = 0.0
    for h, c in sorted(xen.items(), key=lambda x: -x[1])[:12]:
        if c < 3:
            break
        if h in own or _FOLD.get(h, set()) & own:
            continue                    # wrapped: a form of the sense's own "to wrap"
        b = _back(gloss, word, h)
        if b:
            best = max(best, b * (0.5 + 0.5 * min(1.0, math.log10(1 + c) / 3)))
    return best


def _evidence(s, xen, xit):
    """Sentences that witness the sense: the English step's counts of its English equivalents, and the composed
    counts of its own words."""
    eng = {_bare(v).casefold() for e in s["eq"].values() for p in e["proof"] for v in [_via(p[1])] if v}
    return sum(xen.get(x, 0) for x in eng) + sum(xit.get(k, 0) for k in s["eq"])


def _own(items):
    """A sense's English items as the counts key them: "to wrap" -> wrap."""
    return {_bare(it).casefold() for it in items}


def _items(s):
    out = []
    for e in s["eq"].values():
        for p in e["proof"]:
            v = _via(p[1]) if p[0] == "bilingual" else None
            if v and v not in out:
                out.append(v)
    return out


def _repivot(s, gloss, xen=None):
    """A bilingual sense's equivalents through each of its English items, chosen again with the sense's part of
    speech; a word the old pivot alone gave, and this one does not, goes."""
    items = _items(s)
    if not items:
        return
    chosen = collections.OrderedDict()
    text_of = {}
    own = _own(items)
    # the first English item names the sense: a later one is read in the tables that share its headings' words
    # (çok "very, too": very's "to a high degree" picks too's "(degree) more than enough", troppo, not "likewise")
    want = _fam(s.get("pos"))
    first = " ".join(r[4] for r in _tables(_bare(items[0]), gloss) if not want or _fam(r[2]) == want)
    for i, item in enumerate(items):
        for j, (word, sc) in enumerate(pivot(item, gloss, s.get("definition") or "", s.get("pos") or "",
                                             near="" if i == 0 else first)):
            chosen.setdefault(word.casefold(), []).append((item, i, sc, j))
            text_of.setdefault(word.casefold(), word)
    ref0 = next((p[1] for e in s["eq"].values() for p in e["proof"] if _via(p[1])), "")
    head = ref0.split(" via ")[0]
    for k in list(s["eq"]):
        e = s["eq"][k]
        keep = [p for p in e["proof"] if not (p[0] == "bilingual" and _via(p[1]))]
        if k in chosen or (xen and _said(gloss, e["text"], xen, own)):
            # a word the pivot passes over stays where the sentences' English says it (حدود: intorno "around")
            keep += [p for p in e["proof"] if p[0] == "bilingual" and _via(p[1])]
        if keep:
            e["proof"] = keep
        else:
            del s["eq"][k]
    for k, got in chosen.items():
        if k not in s["eq"]:
            word = text_of[k]
            s["eq"][k] = {"text": word, "proof": [("bilingual", "%s via %s" % (head, it), 1, None)
                                                  for it in {g[0] for g in got}]}
    s["_pivot"] = chosen


def _rank_eq(s, gloss, xit, xen=None):
    """The sense's equivalents in order: agreement across its English items, the first item's word first, the pivot's
    own score, the composed counts, other sources' proofs."""
    chosen = s.pop("_pivot", {}) or {}
    total = sum(xit.values()) or 0
    own = _own(_items(s) or [s.get("definition") or ""])

    def score(k, e):
        got = chosen.get(k, [])
        items = {g[0] for g in got}
        # agreement: each further English item that reaches it, the more where it is that item's first word
        routes = sorted((0.8 if any(g[3] == 0 for g in got if g[0] == it) else 0.5) for it in items)
        sc = 0.0
        sc += sum(routes[:-1])
        sc += max([0.7 / (1 + g[1]) + (0.3 if g[3] == 0 else 0.0) for g in got], default=0.0)
        sc += max([g[2] for g in got], default=0.0) * 0.5
        sc += 0.8 * max([_back(gloss, e["text"], _bare(it)) for it in items], default=0.0)
        c = xit.get(k, 0)
        if total:
            sc += 1.5 * c / total + 0.6 * min(1.0, math.log1p(c) / 6)
        kinds = {p[0] for p in e["proof"]}
        sc += 0.3 * len(kinds - {"bilingual"})
        if xen:
            sc += 0.6 * _said(gloss, e["text"], xen, own)     # a little: as a tier it lifted noise (impiego)
        return sc
    for k in [k for k, e in s["eq"].items() if _affix(e["text"])]:
        del s["eq"][k]                  # را: "-ere, -ire", the infinitive marker's table, never a word
    def later(kv):
        """Reached only through a later English item that is a word of two senses ("too": also, excessively): it
        stands after the words of the items that name the sense (çok "very, too": molto, estremamente, troppo)."""
        got = chosen.get(kv[0], [])
        if not got:
            return False
        return all(g[1] > 0 and (g[0], gloss) in NARROWED for g in got)

    def key(kv):
        return (later(kv), -score(*kv))
    ranked = sorted(s["eq"].items(), key=key)
    s["eq"] = collections.OrderedDict(ranked)
