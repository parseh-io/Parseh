# SPDX-License-Identifier: GPL-3.0-or-later
"""Heads from the translation tables (a0.8.7): a language's heads of two or more words that the English dictionary's
translation tables give (en.db `translation`: به نظر رسیدن under "seem" and "look", gibi görünmek under "seem") and
that no entry table of the language holds (its dictionary's headwords and forms, its own dictionaries' entries and
forms).  A SOURCE, not written by anyone here: the head, the English headwords it translates (its meanings, in the
table's order) and the table's sense line (its gloss).

Why: the joiner (lib/glossunits.py) makes a unit only of what an entry table holds, so به نظر رسیدن -- side by side
2,268 times in the Persian collections -- was never one, though the lexicon (lib/glosslexicon.py, "en-tables")
already reads its English backwards from the same tables once it is a unit.  It fills an ABSENCE only: a head an
entry table holds is never listed.

By the tables' own labels, not a word list (RULES 4, LABELS, _labelled): an English side labelled offensive,
derogatory or vulgar lends no meaning, and a head with no other side is none (مادر قحبه "motherfucker"; French
coucher avec keeps "go to bed with" and loses "screw"); a side labelled a slur makes it never a head, whatever its
other sides (هندي أحمر "redskin").  A hedged label ("possibly offensive": Indian summer) is no verdict.

Left out, as plain sums (RULES 3): ONE word that has an entry of its own (or is a form of one) plus only the
copula, whatever the English side (معتقد بودن "believe", بهتر بودن "ought": its parts gloss it, the join only hides
them); and a head that is a word plus only the copula (جالب بودن "to be interesting") or the
article or numeral one plus a noun (یک روز "one day") -- the copula and the articles as the tables themselves
give them (_sum_words) -- where the English side says the same shape (a sense line "to be ...", an English head
"one ...") or one English entry gives two or more such heads; a head whose first word is a degree word (SKIP_FIRST: çok sıcak "sweltering", خیلی گرم) -- the table's
way of saying an English word the language has no single word for, a plain sum whose parts gloss it better;
heads of more than five words, and any with brackets, slashes, commas or an ellipsis, or that opens on a
note's word ("but see Kuchen"): a note, not a head.
Languages written without spaces (zh, ja) have next to none.

On by default for the languages whose heads passed a read (READ), off for the rest; TABLE_HEADS True or False
overrides that for every language.  `stamp(code)` is "" when off, so a cache keyed on it is the same as before; on, it
changes with RULES and with the files read, and whatever caches the joiner's units must be made again."""
import os
import re
import sqlite3

import languages
import lookup
import owndict

# None: on for the languages in READ, off for the rest.  True or False: every language, whatever READ says (for measuring).
TABLE_HEADS = None
# The languages whose heads passed a read THROUGH the translation guard (core: a table head is joined only where a
# machine translation of the sentence confirms one of its meanings, none where no translator exists): thirty kept
# joins in sixty collection sentences, drawn at random with a fixed seed, read against the human English side; at
# least 27 right or usable and at most 1 wrong.  Without the guard every language failed but Hindi.
READ = frozenset({"fa", "tr", "ar", "hi", "fr", "ca"})
# Raise by hand when what heads() gives changes (another filter, another field): a cache keyed on stamp() is redone.
RULES = 4
MAX_WORDS = 5
SKIP_FIRST = {
    "fa": {"خیلی", "بسیار", "کمی", "یه کم", "زیاد"},
    "tr": {"çok", "daha", "en", "pek", "biraz", "fazla", "gayet"},
    "ar": {"جدا", "جدًا", "أكثر", "اكثر"},
    "hi": {"बहुत", "ज़्यादा", "ज्यादा", "थोड़ा"},
    "de": {"sehr", "ganz", "ziemlich", "zu", "mehr", "etwas"},
    "fr": {"très", "trop", "plus", "assez", "peu"},
    "es": {"muy", "más", "demasiado", "bastante", "poco"},
    "it": {"molto", "troppo", "più", "abbastanza", "poco"},
    "ca": {"molt", "massa", "més", "força", "poc"},
}
_NOTE = re.compile(r"[()\[\]/,;…]|\.\.\.|^(?:but|see|also|cf\.?|e\.g\.|i\.e\.|compare) ", re.I)
_cache = {}


def _stamp(p):
    try:
        st = os.stat(p)
        return "%d.%d" % (st.st_mtime_ns, st.st_size)
    except OSError:
        return ""


def _ro(p):
    return sqlite3.connect("file:%s?mode=ro" % os.path.abspath(p), uri=True)


def _own_paths(code):
    try:
        return [owndict.path_for("%s.%s" % (code, x["key"])) for x in owndict.installed_sources(code)
                if x.get("format") != "bilingual"]
    except Exception:
        return []


def on(code):
    """Are the table heads on for language `code`?"""
    return TABLE_HEADS if TABLE_HEADS is not None else code in READ


def _files(code):
    return [lookup.path_for("en"), lookup.path_for(code)] + _own_paths(code)


def stamp(code):
    """What a cache of the joiner's units for `code` must be keyed on: "" when the switch is off."""
    if not on(code):
        return ""
    return "th%d:" % RULES + ",".join(_stamp(p) for p in _files(code))


def _sum_words(en, code):
    """The language's copula and its articles and numeral one, as the English dictionary's own tables give them: the
    one-word translations of "be" on its linking senses ("used to indicate that the subject ...", "used to declare
    ..."), of "a", "an", "the" as articles and of "one" as a numeral."""
    f = lambda x: owndict.fold(x, code)
    try:
        cop = {f(w) for (w,) in en.execute(
            "SELECT t.word FROM translation t JOIN entry e ON e.id = t.entry_id WHERE e.headword = 'be' AND "
            "e.pos = 'verb' AND t.lang = ? AND (t.sense LIKE 'used to indicate that the subject%' OR "
            "t.sense LIKE 'used to declare%')", (code,)) if len(w.split()) == 1}
        art = {f(w) for (w,) in en.execute(
            "SELECT t.word FROM translation t JOIN entry e ON e.id = t.entry_id WHERE t.lang = ? AND "
            "((e.headword IN ('a', 'an', 'the') AND e.pos = 'article') OR (e.headword = 'one' AND e.pos = 'num'))",
            (code,)) if len(w.split()) == 1}
    except sqlite3.Error:
        return set(), set()
    return cop, art


LABELS = frozenset({"offensive", "derogatory", "vulgar", "slur"})
HEDGES = frozenset({"possibly", "sometimes"})       # "possibly offensive" (Indian summer): no verdict


def _line_of(sense, esense, line):
    """Which of the entry's sense lines a table hangs from: the first whose text holds the table's own sense line
    ("domesticated bovine animals" in "Domesticated bovine animals."), the table's `line` where none does -- the
    number alone sometimes points past it (cattle's table at the figurative "people who resemble" line)."""
    t = re.sub(r"\([^)]*\)", "", sense or "").strip().lower()
    if len(t) >= 6:
        for i, x in enumerate((esense or "").split("\n")):
            if t in x.lower():
                return i
    return line


def _labelled(line, ttags, stags):
    """What the tables say of this English side: 2 a slur, 1 offensive, derogatory or vulgar, 0 neither.  By the
    translation's own tags, by the tags of the sense line it hangs from (`line`), or, where it names no line the
    entry has, by the labels every sense of the entry shares (the rule getdict keeps for an entry it will not lead
    with).  A label hedged on the same line ("possibly", "sometimes") is no verdict."""
    def say(tags):
        t = set((tags or "").split(","))
        return 0 if t & HEDGES else 2 if "slur" in t else 1 if t & LABELS else 0
    got = say(ttags)
    per = (stags or "").split("\n")
    if line is not None and 0 <= line < len(per):
        return max(got, say(per[line]))
    if stags:
        return max(got, min(say(x) for x in per))
    return got


def _has_word(word, d, owns, code):
    """Has this one word an entry of its own, or is it a form of one (بهتر of خوب)?"""
    if d is not None:
        for q in ("SELECT 1 FROM entry WHERE headword = ? LIMIT 1", "SELECT 1 FROM form WHERE form = ? LIMIT 1"):
            try:
                if d.execute(q, (word,)).fetchone():
                    return True
            except sqlite3.Error:
                pass
    k = owndict.fold(word, code)
    for o in owns:
        try:
            if o.execute("SELECT 1 FROM entry WHERE folded = ? LIMIT 1", (k,)).fetchone():
                return True
        except sqlite3.Error:
            pass
    return False


def _held(code, words, d, owns):
    """Does an entry table of the language hold this head, spelt with spaces, a joiner or as one word?"""
    spellings = {" ".join(words), "\u200c".join(words), "".join(words)}
    if d is not None:
        for s in spellings:
            for q in ("SELECT 1 FROM entry WHERE headword = ? LIMIT 1", "SELECT 1 FROM form WHERE form = ? LIMIT 1"):
                try:
                    if d.execute(q, (s,)).fetchone():
                        return True
                except sqlite3.Error:
                    pass
    k = owndict.fold(" ".join(words), code)
    for o in owns:
        for q in ("SELECT 1 FROM entry WHERE folded = ? LIMIT 1", "SELECT 1 FROM form WHERE folded = ? LIMIT 1"):
            try:
                if o.execute(q, (k,)).fetchone():
                    return True
            except sqlite3.Error:
                pass
    return False


def heads(code):
    """{folded head: [{head (its marks off, as the language's entries are written), marked (the table's own
    vowelled spelling where it differs, "" else: the one place the tables give the vowels, a hint for the sound),
    meanings (the English headwords), gloss (the table's sense line), source "translation table"}]} for language `code`, or {} when the switch is off or there is no English dictionary."""
    if not on(code):
        return {}
    en_p = lookup.path_for("en")
    if not os.path.isfile(en_p):
        return {}
    key = (code, stamp(code))
    if key in _cache:
        return _cache[key]
    en = _ro(en_p)
    d_p = lookup.path_for(code)
    d = _ro(d_p) if os.path.isfile(d_p) else None
    owns = [_ro(p) for p in _own_paths(code) if os.path.isfile(p)]
    skip = SKIP_FIRST.get(code, set())
    L = languages.get_or_default(code)
    out = {}
    try:
        try:
            rows = en.execute("SELECT t.word, e.headword, t.sense, e.id, t.line, t.tags, e.sense_tags, e.sense "
                              "FROM translation t "
                              "JOIN entry e ON e.id = t.entry_id WHERE t.lang = ? ORDER BY t.rowid", (code,)).fetchall()
        except sqlite3.OperationalError:            # a dictionary built before the labels
            rows = [r + (0, "", "", "") for r in en.execute(
                "SELECT t.word, e.headword, t.sense, e.id FROM translation t JOIN entry e ON e.id = t.entry_id "
                "WHERE t.lang = ? ORDER BY t.rowid", (code,))]
    except sqlite3.Error:
        rows = []
    bad = set()
    cop, art = _sum_words(en, code)
    fw = lambda x: owndict.fold(x, code)
    shape = {}
    per_entry = {}
    for word, ehead, sense, eid, *_ in rows:
        ws = re.sub(r"\s+", " ", (word or "").strip()).split(" ")
        sh = (len(ws) >= 2 and fw(ws[-1]) in cop) or (len(ws) == 2 and fw(ws[0]) in art)
        shape[word] = sh
        if sh:
            per_entry[eid] = per_entry.get(eid, 0) + 1
    seen_no = set()
    for word, ehead, sense, eid, line, ttags, stags, esense in rows:
        w = re.sub(r"\s+", " ", (word or "").strip())
        words = w.split(" ")
        if not (2 <= len(words) <= MAX_WORDS) or _NOTE.search(w) or words[0] in skip or " ".join(words[:2]) in skip:
            continue
        marked, w = w, L.strip(w)
        words = w.split(" ")
        if len(words) == 2 and fw(words[1]) in cop and _has_word(words[0], d, owns, code):
            continue        # one word with an entry of its own + the copula: its parts gloss it (معتقد بودن)
        if shape.get(word) and (re.match(r"(?:to )?be ", (sense or "").strip(), re.I)
                                or re.match(r"(?:one|a|an|the) ", (ehead or ""), re.I) or per_entry.get(eid, 0) >= 2):
            continue
        k = owndict.fold(w, code)
        lab = _labelled(_line_of(sense, esense, line), ttags, stags)
        if lab == 2:
            bad.add(k)              # a slur on any side: never a head (هندي أحمر "redskin")
        if lab:
            continue                # an offensive side lends no meaning; a head none other gives is none
        if k in seen_no:
            continue
        if k not in out:
            if _held(code, words, d, owns):
                seen_no.add(k)
                continue
            out[k] = [{"head": w, "marked": marked if marked != w else "", "meanings": [],
                       "gloss": (sense or "").strip(), "source": "translation table"}]
        r = out[k][0]
        if ehead and ehead not in r["meanings"]:
            r["meanings"].append(ehead)
    for k in bad:
        out.pop(k, None)
    for c in [en, d] + owns:
        if c is not None:
            c.close()
    for k in [k for k in _cache if k[0] == code]:
        del _cache[k]
    _cache[key] = out
    return out
