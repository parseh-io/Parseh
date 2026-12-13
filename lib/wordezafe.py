#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PERSIAN EZAFE BY THE PARSER, for the Words door's transliteration line (a0.8.4).

The line under a Persian sentence (lib/wordgen.py sentence_reading) says each word's own sound, and the ezafe
where it is sure.  Two things make it sure, and a wrong sound stays worse than a gap:

- WRITTEN SIGNS (wordgen.ezafe_sound, RULE_TRANSLIT_EZAFE_WRITTEN): a kasra at the end of a word (کتابِ), ۀ, or ه
  with the hamza above (خانهٔ).  They need no parser and are drawn on every install.
- THE PARSE (this module, RULE_TRANSLIT_EZAFE_PARSED): where the Persian analyzer (UDPipe, persian-seraji) is
  installed on the computer that assembles a pack, the builder parses each sentence once and keeps, in the
  pack's table `ezafe`, the places where a word takes it (`ezafe_ends`).  A device then draws the same line with
  no analyzer.  The ی written after ا or و (صدای, نیروهای) is the ezafe's glide OR the indefinite -i, written
  alike: it is taken as an ezafe only where the parse says so.

THE RULE, over the Seraji treebank's relations (checked on the model's own parses; docs/words.md "The ezafe"):

- A NOUN, PROPN, ADJ or PRON takes the ezafe when a word AFTER it depends on it as `amod` (an adjective) or
  `nmod:poss` / `nmod` (a possessor, a noun that qualifies it) -- the modifier itself a NOUN, PROPN, ADJ, PRON
  or NUM, with no adposition of its own (`case`: an nmod with one is a prepositional phrase, دانشجو در تهران).
- THE CHAIN: the head and its modifiers, each with what depends on it, follow one another without a gap; the
  last word of every piece but the last takes the ezafe (xāne-ye bozorg-e pedaram).  The chain stops at the
  first piece that does not follow on.
- Not across a punctuation mark; not on a word whose own piece ends in a clitic the parser splits off (پدرم:
  pedar-am, never pedar-am-e); not on the indefinite (ه‌ای, ـیی, a ی after a consonant its lemma has not: کتابی);
  not on a superlative (ـترین), which stands before its noun; not before an adjective that is the last word before a
  copula (کتاب خوب است is "the book is good", which the model often reads as amod), nor before a noun or adjective
  that is the last word before a verb (به پلیس گزارش کرد: a light verb's noun the model reads as nmod); not through
  بعد, قبل, پیش (یک سال بعد, a year later).  `flat` (a name, علی رضایی, said without it -- but also شهر تهران, said
  with it: missed rather than guessed), `compound`, `compound:lvc` (a light verb), `acl`, `appos`, `det`, `nummod`
  never make one.
- ها or های written apart after a noun (مرغ های) is part of that noun: the parser makes it a word of its own.

The parse is a machine's, and wrong at times: what the builder keeps is its guess, which a reader checks
(TODOs/PROMPT-a0.8.4-words-persian-ezafe.md, D).  Persian and its varieties only; Arabic's construct state has no
linking sound in the line's convention.
"""
import languages

HEADS = {"NOUN", "PROPN", "ADJ", "PRON"}
MODIFIERS = {"NOUN", "PROPN", "ADJ", "PRON", "NUM"}
RELATIONS = {"amod", "nmod", "nmod:poss"}
PLURAL_APART = {"ها", "های"}                  # the plural written as a word of its own after its noun
COPULAS = {"است", "هست", "هستند", "هستم", "هستی", "هستیم", "هستید", "بود", "بودند", "بودم", "بودی", "بودیم",
           "بودید", "نیست", "نیستند", "نبود", "نبودند", "شد", "شده", "باشد"}
NOT_MODIFIERS = {"بعد", "قبل", "پیش", "می", "نمی"}     # یک سال بعد: a year later, said without it
_ZWNJ = "‌"


def takes_parse(code):
    """Is the ezafe of this language made by the parse (Persian and its varieties)?"""
    return languages.get_or_default(code).code == "fa"


_YEH = ("ی", "ي")


def indefinite(surface, lemma=None):
    """Does this word end in the indefinite (or relative) -i, which never takes the ezafe: ه‌ای (خانه‌ای, a
    house; its ezafe is written ۀ or ه‌ی), ـیی after a vowel (صدایی, هایی), a ی after a consonant that the
    lemma has not (کتابی beside کتاب; فارسی keeps its own)."""
    s = (surface or "").rstrip()
    if not s.endswith(_YEH):
        return False
    if s[:-1].endswith(("ه" + _ZWNJ + "ا", "ه ا")):
        return True
    if s[:-1].endswith(_YEH):
        return True
    if len(s) >= 2 and s[-2] not in "اوؤ":
        return bool(lemma) and not lemma.endswith(_YEH) and lemma != s
    return False


def _rel(r):
    return (r or "").strip()


def ezafe_ends(result):
    """THE PLACES WHERE A WORD TAKES THE EZAFE, by the parse `result` (an analyzer.Result made with syntax):
    the sorted offsets, in the parsed text, of the END of each word (a token, or a noun with its ها written
    apart) that takes it.  [] where the parse has no dependencies."""
    out = set()
    sentences = {}
    for t in result.tokens:
        sentences.setdefault(t.sentence, []).append(t)
    for toks in sentences.values():
        out.update(_sentence_ends(result.text, toks))
    return sorted(out)


def _sentence_ends(text, toks):
    # units: tokens, with ها / های written apart joined to the noun before it
    units = []                                       # [{"toks": [...], "start", "end", "plural"}]
    for t in toks:
        prev = units[-1] if units else None
        if prev and t.surface in PLURAL_APART and text[prev["end"]:t.start].strip(_ZWNJ + " ") == "" \
                and prev["toks"][-1].words and prev["toks"][-1].words[-1].upos in ("NOUN", "PROPN", "ADJ") \
                and len(prev["toks"]) == 1:
            prev["toks"].append(t)
            prev["end"] = t.end
            prev["plural"] = True
            continue
        units.append({"toks": [t], "start": t.start, "end": t.end, "plural": False})
    unit_of, word = {}, {}
    for u, unit in enumerate(units):
        for t in unit["toks"]:
            for w in t.words:
                unit_of[w.id] = u
                word[w.id] = w
    if not any(w.head or w.relation for w in word.values()):
        return set()
    n = len(units)
    # each unit: its own word (the one whose head is outside it), its upos, its dependents (unit, relation)
    own, deps, parent = [None] * n, [[] for _ in range(n)], [None] * n
    for u, unit in enumerate(units):
        ws = [w for t in unit["toks"] for w in t.words]
        outside = [w for w in ws if not w.head or unit_of.get(w.head) != u]
        if unit["plural"]:
            own[u] = ws[0]                           # مرغ های: the noun; the plural's word belongs to it
        else:
            own[u] = outside[0] if outside else (ws[0] if ws else None)
        for w in outside:
            h = unit_of.get(w.head)
            if h is not None and h != u:
                parent[u] = h
                deps[h].append((u, _rel(w.relation), w))

    def upos(u):
        return own[u].upos if own[u] is not None else None

    def can_end(u):
        """May this unit carry the ezafe at its end: a head's part of speech, and its last word its own (not a
        clitic the parser split off: پدرم)."""
        if upos(u) not in HEADS and upos(u) not in MODIFIERS:
            return False
        if units[u]["plural"]:
            return True
        last = units[u]["toks"][-1].words
        if not (bool(last) and last[-1] is own[u]):
            return False
        return not indefinite(text[units[u]["start"]:units[u]["end"]], own[u].lemma)

    def punct(u):
        return upos(u) == "PUNCT"

    span = {}

    def subtree(u, seen=()):
        if u in span:
            return span[u]
        lo = hi = u
        members = {u}
        for d, _r, _w in deps[u]:
            if d in seen:
                continue
            a, b, m = subtree(d, seen + (u,))
            lo, hi = min(lo, a), max(hi, b)
            members |= m
        span[u] = (lo, hi, members)
        return span[u]

    def contiguous(u):
        lo, hi, members = subtree(u)
        return len(members) == hi - lo + 1

    def verb_after(u):
        nxt = u + 1
        if nxt >= n or own[nxt] is None:
            return False
        surface = units[nxt]["toks"][0].surface
        return (own[nxt].upos == "VERB" and surface not in COPULAS) or surface in ("می", "نمی") or \
            surface.startswith(("می" + _ZWNJ, "نمی" + _ZWNJ))

    def copula_after(u):
        nxt = u + 1
        if nxt >= n:
            return False
        w = own[nxt]
        if w is None:
            return False
        surface = units[nxt]["toks"][0].surface
        return _rel(w.relation) == "cop" or (w.upos == "AUX" and surface in COPULAS) or surface in COPULAS

    ends = set()
    for h in range(n):
        if upos(h) not in HEADS or units[h]["toks"][-1].surface.endswith("ترین"):
            continue                                 # نزدیک‌ترین پمپ: a superlative stands before its noun
        mods = []
        for d, r, w in deps[h]:
            if d <= h or r not in RELATIONS or upos(d) not in MODIFIERS:
                continue
            if units[d]["toks"][0].surface in NOT_MODIFIERS:
                continue
            if any(rr == "case" for _x, rr, _y in deps[d]):
                continue                             # a prepositional phrase: no ezafe in front of it
            mods.append(d)
        if not mods:
            continue
        mods.sort()
        prev_end = h
        for m in mods:
            if not contiguous(m):
                break
            lo, hi, _members = subtree(m)
            if lo != prev_end + 1:
                break                                # something else stands between: the chain stops
            if any(punct(x) for x in range(prev_end + 1, hi + 1)):
                break
            if upos(m) == "ADJ" and hi == m and copula_after(m) and m == mods[-1]:
                break                                # کتاب خوب است: the book is good
            if upos(m) in ("NOUN", "ADJ") and hi == m and verb_after(m) and m == mods[-1]:
                break                                # به پلیس گزارش کرد: the noun of a light verb
            if not can_end(prev_end):
                break
            ends.add(units[prev_end]["end"])
            prev_end = hi
    return ends


def parsed_ezafe(code, text):
    """[end offsets] of the words that take the ezafe in one sentence, by the installed analyzer's parse, or []
    where it is not installed, refuses, or the language is not Persian."""
    if not takes_parse(code) or not (text or "").strip():
        return []
    import analyzer                                              # noqa: E402
    try:
        if not analyzer.available(code, syntax=True):
            return []
        res = analyzer.analyze(code, text, syntax=True)
    except Exception:                                            # the ezafe is a help, never a fault
        return []
    if not res.ok:
        return []
    return ezafe_ends(res)
