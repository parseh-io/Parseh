#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""DO TWO WORDS OF THE LEARNER'S LANGUAGE AGREE IN MEANING? (a0.8.7, the brief's 6.M.3; lane pages; core wires it)

A chunk takes a piece of its sentence's translation where the piece's content word IS an equivalent the lexicon lists
for the chunk's word (lib/glossing.py `_claims` / `_found`, by `_same`).  A third of the refusals are a right
translation whose word the dictionaries do not list: the translation says "glanced", the lexicon "to look".  This
module says whether a word of the translation agrees with any of the lexicon's equivalents for the source word, and by
which KIND of agreement, each named with what proves it.  It does not decide: core counts a piece confirmed on two
confirmations of different kinds, of which `same` alone is enough, as today.

    agree(gloss, word, equivalents, pos=None, sentence=None, at=None, model=None, kinds=None)
        -> [{"kind", "with", "proof"}]   the kinds found, at most one entry per kind (the first equivalent that shows
                                         it); [] where none.  `word` one word of the translation as it is written
                                         there; `equivalents` the lexicon's texts ("to look", "look at"); `pos` the
                                         source word's part of speech, where known (a hint, never a filter yet);
                                         `sentence` the translation and `at` the word's (start, end) in it, for
                                         `near`; `model` an open sentence model (glossmodel.sentence), for `near`.

THE KINDS, each from a source independent of the translator, each answering alone:

    same      the word is a form of one of an equivalent's content words (looked / look): glossing's own matcher,
              `glossing._same` over `glossing._content`, called, not copied.  It knows a word's listed forms (the
              English dictionary's form table for English, the learner's own dictionary's for another language),
              the regular English endings, and a form one letter off at the end of a word of five letters or more.
    defined   one is in the other's definition in the learner's own dictionary, depth one: glance "To look briefly
              at (something)", occhiata "veloce sguardo".  The definition is read through lane dict's
              `glossline.read`: a line that is a pointer to a unit's parts, a form of another word or a letter's name
              gives nothing; an explanation's words count, at its head only (HEAD_WORDS) and only in a short part
              (SHORT_PART content words: a definition that explains, whose genus is a broader word, gives nothing).
              Never through a grammar word, nor through a light word (make, thing, someone: LIGHT), nor a sense
              marked obsolete, archaic or rare.  A translation word that is a light word or a form of one (sarà,
              hai) agrees by no kind but `same`.  For English the learner's
              own dictionary is dict/en.db (English Wiktionary); for another language its own dictionaries
              (lib/owndict.py: the Wiktionary in that language, and its second source where it has one).
    synonym   the dictionary gives one as a synonym of the other.  English: WordNet's first-sense synsets
              (mt/synonyms.en.json, lib/getsyn.py: both words must hold that synset as their OWN first sense);
              dict/en.db keeps no synonyms.  Another language: its own dictionary's synonyms per sense and per
              entry (`related` rel "syn"), where the source keeps them (the Wiktionaries of Italian, French, German,
              Spanish, Catalan, Turkish and the others read from kaikki; KeNet for Turkish), and a definition that is
              itself a list of synonyms (glossline.synonyms).  Where the learner's own dictionary is not installed,
              none.
    shared    the English dictionary's translation tables give both the same word in a third language, in at least
              SHARED_LANGS languages (two English words that translate alike are near: glance and look are both
              "guardare" and "regarder").  A learner whose language is not English: both words stand in the rows of
              the same English headwords, at least SHARED_HEADS of them (occhiata and sguardo are both rows of
              "glance" and of "look").  Rows of more than one word do not count.
    near      the sentence model (glossmodel.sentence, where one is installed) puts the word and the equivalent's
              content words close, each read alone: their cosine at least NEAR[learner's language].  Measured on
              core's working samples (TODOs/a0.8.7-pages/m3/): the translation with the word replaced by the
              equivalent does NOT separate (pairs from another chunk passed 29-69 % at 0.95-0.98), the bare words do.
              English 0.55 (a form of the equivalent passes 47-62 %, another chunk's equivalent 2-6 %); Italian 0.85
              (the model's Italian words lie closer: another chunk's passes 1 % there, 39 % at 0.55); a learner's
              language not measured takes the strictest, 0.85.  Absent with no model.

Every answer is cached per (kind, learner's language, word, equivalent); nothing here writes anything.
"""
import json
import os
import re
import sqlite3
import sys
import threading
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

KINDS = ("same", "defined", "synonym", "shared", "near")

# `shared`: in how many third languages two English words must translate alike; for another learner's language, how
# many English headwords must hold both words in their rows
SHARED_LANGS = 2
SHARED_HEADS = 2
# for another learner's language, the rows are asked with the word's lemmas too, as its own dictionary gives them
# (aspettavo is aspettare's, and the rows hold aspettare).  Measured for an Italian learner on core's refused fa-it
# pieces with blind readers (TODOs/a0.8.7-pages/m3/italian.md): the new agreements read right and no control passed
# wrongly.  Measured there and left out: one English headword of the same part of speech instead of two, and two
# words en.db gives for one English sense -- each let controls through.
HEADS_BY_LEMMA = True
# `near`: the sentence model's cosine between the word and the equivalent, per learner's language (measured)
NEAR = {"en": 0.55, "it": 0.85}
NEAR_ELSE = 0.85

# words a definition is made of whatever it defines: never the word two words agree through (with the grammar words)
LIGHT = {
    "en": set("""make makes made making do does did done get gets got gotten give gives gave given take takes took
        taken have has had put puts set sets go goes went gone come comes came become becomes became cause causes
        caused causing thing things something someone somebody anything anyone person people one ones way kind sort
        type act action state quality manner part form use used using especially usually often sometimes certain
        particular other another such very much many more most less least also within without upon out up down off
        away back over around about along through across two three four five first second now then just even
        still yet already again""".split()),
    "it": set("""fare fa fatto avere essere dare dato prendere andare venire cosa qualcosa qualcuno persona modo tipo
        parte atto azione stato forma uso usato particolare altro altra molto più meno anche uno due tre stare
        potere dovere volere ora poi già ancora""".split()),
}
_OBSOLETE = re.compile(r"\b(?:obsolete|archaic|rare|dated|historical)\b", re.I)
# an own dictionary's placeholder sense: "definizione mancante; se vuoi, aggiungila tu"
_PLACEHOLDER = re.compile(r"definizione mancante|définition manquante|definición faltante|fehlende bedeutung|"
                          r"tanım eksik|^\s*$", re.I)

_INFLECTION = re.compile(r"\b(?:plural|past|participle|third-person|gerund|comparative|superlative)\b")
# how many content words of a definition's head are read: the genus ("To look briefly at": look), never the words a
# definition goes on to explain with (summer "One of four seasons ... of the year")
HEAD_WORDS = 3
# a definition's part (between `;`) counts only when it is short: a near-synonym ("veloce sguardo", "To look briefly
# at"), not an explanation whose genus is a broader word (notte "periodo compreso tra il tramonto e l'alba")
SHORT_PART = 3

_CACHE = {}
_LOCK = threading.Lock()
_SYN = {}


def _cached(key, fn):
    with _LOCK:
        if key in _CACHE:
            return _CACHE[key]
    got = fn()
    with _LOCK:
        if len(_CACHE) > 200000:
            _CACHE.clear()
        _CACHE[key] = got
    return got


def clear():
    """Forget every cached answer (a dictionary installed or removed meanwhile; the tests)."""
    with _LOCK:
        _CACHE.clear()
        _SYN.clear()


# ----------------------------------------------------------------------------------- the words, folded

def _fold(gloss, w):
    w = unicodedata.normalize("NFC", (w or "").strip()).casefold()
    w = w.replace("’", "'")
    return w


def _grammar(gloss):
    import glossing
    out = set(glossing._stop(gloss))
    try:
        import languages
        out |= {_fold(gloss, x) for x in (getattr(languages.get_or_default(gloss), "function_words", None) or ())}
    except Exception:
        pass
    return out


def _content(gloss, text):
    """The content words of an equivalent, as the matcher reads them ("to take (something) away" -> take, away)."""
    import glossing
    return glossing._content(gloss, text)


def _words(gloss, text):
    """The content words of a definition, grammar and light words out."""
    import glossline
    t = glossline._strip_notes(text or "")
    out = []
    stop = _grammar(gloss) | LIGHT.get(gloss, set())
    for x in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", t):
        f = _fold(gloss, x)
        if f not in stop and len(f) > 1:
            out.append(f)
    return out


def _is_same(gloss, a, b):
    import glossing
    return glossing._same(gloss, a, b) or glossing._same(gloss, b, a)


def _is_form(gloss, a, b):
    """`a` and `b` the same word by its listed forms and regular endings only: the matcher's lists without its
    rule for a form the lists lack (ghost is not ghostly)."""
    import glossing                 # glossing._form_of: the forms read by the word as written, then unaccented
    a, b = _fold(gloss, a), _fold(gloss, b)
    return glossing._form_of(gloss, a, b) or glossing._form_of(gloss, b, a)


# ----------------------------------------------------------------------------------- the sources (patched by tests)

def _en_conn():
    import lookup
    return lookup._conn("en")


def _own_entries(gloss, word):
    """A learner's language's own dictionary entries for `word` (its forms followed): [Entry] as owndict gives."""
    try:
        import owndict
        return owndict.entries(gloss, word)
    except Exception:
        return []


def _syn_table():
    """WordNet's first-sense synonyms, {stem: [stem]}, or {} where mt/synonyms.en.json is not here.

    Kept while the file is the one read (its size and time): got again or removed from Settings while the server
    runs, it is read anew, and every answer worked out with the old table is forgotten (the tests-py audit, 12-25)."""
    try:
        import getsyn
        p = os.path.join(getsyn.MT_DIR, "synonyms.en.json")
        st = os.stat(p)
        stamp = (p, st.st_size, st.st_mtime_ns)
    except Exception:
        p, stamp = None, None
    with _LOCK:
        got = _SYN.get("en")
        if got is not None and got[0] == stamp:
            return got[1]
    table = {}
    if stamp:
        try:
            with open(p, encoding="utf-8") as fh:
                table = getsyn.keyed_now(json.load(fh))
        except Exception:
            table = {}
    with _LOCK:
        if got is not None:
            _CACHE.clear()              # answers worked out with the table that was
        _SYN["en"] = (stamp, table)
    return table


def _stem(word):
    import getsyn
    return getsyn.stem(word)


# ----------------------------------------------------------------------------------- English's own dictionary

def _en_lemmas(word):
    """The English headwords `word` is or is a form of (glanced -> glance)."""
    w = _fold("en", word)

    def get():
        c = _en_conn()
        out = [w]
        if c is None:
            return out
        try:
            for h, note in c.execute("SELECT DISTINCT e.headword, f.note FROM form f JOIN entry e ON "
                                     "e.id = f.entry_id WHERE f.form = ? LIMIT 40", (w,)):
                # an inflection only: the table's other rows are spellings, abbreviations, compounds (box: horsebox)
                if not _INFLECTION.search(note or "") or re.search(r"spelling|abbreviation|obsolete|archaic|"
                                                                    r"misspelling", note or ""):
                    continue
                h = _fold("en", h)
                if h not in out and " " not in h:
                    out.append(h)
        except sqlite3.Error:
            pass
        return out
    return _cached(("lemmas", "en", w), get)


def _en_definitions(word):
    """[(line, pos, tags)] of the English entries headed `word` (its senses one a line)."""
    w = _fold("en", word)

    def get():
        c = _en_conn()
        out = []
        if c is None:
            return out
        try:
            rows = c.execute("SELECT pos, sense, sense_tags FROM entry WHERE headword = ? ORDER BY id LIMIT 12",
                             (w,)).fetchall()
        except sqlite3.Error:
            return out
        for pos, sense, tags in rows:
            lines = (sense or "").split("\n")
            tl = (tags or "").split("\n")
            for i, ln in enumerate(lines):
                out.append((ln, pos or "", tl[i] if i < len(tl) else ""))
        return out
    return _cached(("defs", "en", w), get)


def _definitions(gloss, word):
    """[(definition, pos, labels)] of the learner's own dictionary for `word` and its lemmas, usable senses only."""
    def get():
        out = []
        if gloss == "en":
            for lemma in _en_lemmas(word):
                for ln, pos, tags in _en_definitions(lemma):
                    if not _OBSOLETE.search(tags or ""):
                        out.append((ln, pos, tags, lemma))
            return out
        for e in _own_entries(gloss, word):
            for s in e.get("senses") or ():
                d = s.get("definition") or ""
                labels = " ".join(s.get("labels") or ())
                if _PLACEHOLDER.search(d) or _OBSOLETE.search(labels):
                    continue
                out.append((d, e.get("pos") or "", labels, _fold(gloss, e.get("headword") or "")))
        return out
    return _cached(("definitions", gloss, _fold(gloss, word)), get)


def _lemmas(gloss, word):
    if gloss == "en":
        return _en_lemmas(word)
    out = [_fold(gloss, word)]
    for e in _own_entries(gloss, word):
        h = _fold(gloss, e.get("headword") or "")
        if h and h not in out and " " not in h:
            out.append(h)
    return out


# ----------------------------------------------------------------------------------- the kinds

def _same_kind(gloss, word, eq):
    for a in _content(gloss, eq):
        if _is_same(gloss, a, _fold(gloss, word)):
            return "%s is a form of %s (the matcher's own rule)" % (word, a)
    return None


def _head(gloss, line, r):
    """The words of a definition two words may agree through: what glossline reads as its equivalents, and the
    first HEAD_WORDS content words of each short part (SHORT_PART content words at most) of the line, its leading
    label taken off ("In weaker sense: to bother")."""
    out = []
    for e in r.get("equivalents") or ():
        if len(_words(gloss, e)) <= SHORT_PART:
            out += _words(gloss, e)
    t = re.sub(r"^[^:;]{0,30}:\s*", "", line.strip()) if ":" in line[:32] else line
    for part in re.split(r"[;；؛]", t):
        ws = _words(gloss, part)
        if 0 < len(ws) <= SHORT_PART:
            out += ws[:HEAD_WORDS]
    return list(dict.fromkeys(out))


def _light_word(gloss, word):
    """A grammar or light word, or a form of one (sarà: essere; hai: avere): it agrees through nothing."""
    stop = _grammar(gloss) | LIGHT.get(gloss, set())
    return any(x in stop for x in _lemmas(gloss, word))


def _defined_one(gloss, a, b_words):
    """Does a definition of `a` hold one of `b_words` at its head (forms allowed)? -> the proof, or None."""
    import glossline
    for line, pos, tags, lemma in _definitions(gloss, a):
        r = glossline.read(line, pos, tags, lang=gloss)
        if r["kind"] in ("parts", "form", "name"):
            continue
        for x in _head(gloss, line, r):
            for b in b_words:
                if _is_form(gloss, b, x):
                    return "%s: “%s”" % (lemma, line.strip()[:120])
    return None


def _defined_kind(gloss, word, eq):
    stop = _grammar(gloss) | LIGHT.get(gloss, set())
    eqw = [x for x in _content(gloss, eq) if x not in stop]
    w = _fold(gloss, word)
    if not eqw or w in stop:
        return None
    # the translation's word defined by the equivalent: glance "To look briefly at"
    got = _defined_one(gloss, w, eqw)
    if got:
        return got
    # the equivalent defined by the translation's word: depth one, each content word of the equivalent alone
    lem = _lemmas(gloss, w)
    for a in eqw:
        got = _defined_one(gloss, a, lem)
        if got:
            return got
    return None


def _synonyms_of(gloss, word):
    """The synonyms the learner's dictionary gives `word` (its lemmas): a set of folded words."""
    def get():
        out = set()
        if gloss == "en":
            t = _syn_table()
            if t:
                for lemma in _en_lemmas(word):
                    out |= set(t.get(_stem(lemma)) or ())
            return out
        import glossline
        for e in _own_entries(gloss, word):
            for rel, w in e.get("related") or ():
                if rel == "syn":
                    out.add(_fold(gloss, w))
            for s in e.get("senses") or ():
                if _OBSOLETE.search(" ".join(s.get("labels") or ())):
                    continue
                out |= {_fold(gloss, x) for x in s.get("synonyms") or ()}
                out |= {_fold(gloss, x) for x in glossline.synonyms(s.get("definition") or "", gloss)}
        return out
    return _cached(("syn", gloss, _fold(gloss, word)), get)


def _synonym_kind(gloss, word, eq):
    stop = _grammar(gloss) | LIGHT.get(gloss, set())
    w = _fold(gloss, word)
    if w in stop:
        return None
    eqw = [x for x in _content(gloss, eq) if x not in stop]
    if gloss == "en":                   # the table is keyed by stems
        if not _syn_table():
            return None
        ws = {_stem(x) for x in _en_lemmas(w)}
        for a in eqw:
            sa = {_stem(x) for x in _en_lemmas(a)}
            if ws & sa:
                continue                # the same word: `same`'s, not a synonym
            if any(s in ws for s in _synonyms_of(gloss, a) if s not in stop) or \
                    any(s in sa for s in _synonyms_of(gloss, w) if s not in stop):
                return "%s and %s: one sense, WordNet" % (w, a)
        return None
    for a in eqw:
        if a in _synonyms_of(gloss, w) or any(_is_form(gloss, a, s) for s in _synonyms_of(gloss, w)):
            return "the dictionary gives %s as a synonym of %s" % (a, w)
        if any(_is_form(gloss, w, s) for s in _synonyms_of(gloss, a)):
            return "the dictionary gives %s as a synonym of %s" % (w, a)
    return None


def _rows_en(word):
    """An English word's translation rows: {(lang, folded)} of one-word rows, its lemmas' included."""
    def get():
        c = _en_conn()
        out = set()
        if c is None:
            return out
        for lemma in _en_lemmas(word):
            try:
                for lang, folded in c.execute(
                        "SELECT t.lang, t.folded FROM translation t JOIN entry e ON e.id = t.entry_id "
                        "WHERE e.headword = ? LIMIT 4000", (lemma,)):
                    if folded and " " not in folded.strip():
                        out.add((lang, folded))
            except sqlite3.Error:
                pass
        return out
    return _cached(("rows-en", _fold("en", word)), get)


def _row_folds(gloss, word):
    """How en.db's rows into `gloss` would write `word` and its lemmas (the own dictionary's forms: guardava is
    guardare's, and the rows hold guardare)."""
    out = []
    for w in ([word] + ([x for x in _lemmas(gloss, word)] if HEADS_BY_LEMMA else [])):
        try:
            import lookup
            import languages
            f = lookup._fold(w, languages.get_or_default(gloss))
        except Exception:
            f = _fold(gloss, w)
        if f and f not in out:
            out.append(f)
    return out


def _rows_of(gloss, word):
    """en.db's translation rows into `gloss` that hold `word` or one of its lemmas, one-word rows only:
    {(entry id, heading, sense, English headword, its part of speech, the row's word)}."""
    def get():
        c = _en_conn()
        out = set()
        if c is None:
            return out
        for f in _row_folds(gloss, word):
            try:
                for eid, hd, sense, h, pos, fo in c.execute(
                        "SELECT t.entry_id, t.heading, t.sense, e.headword, e.pos, t.folded FROM translation t "
                        "JOIN entry e ON e.id = t.entry_id WHERE t.lang = ? AND t.folded = ? LIMIT 400", (gloss, f)):
                    out.add((eid, hd, sense, _fold("en", h), (pos or "").lower(), fo))
            except sqlite3.Error:
                pass
        return out
    return _cached(("rows-of", gloss, _fold(gloss, word)), get)


def _heads_of(gloss, word):
    """The English headwords whose translation rows into `gloss` hold `word` (one-word rows)."""
    return {r[3] for r in _rows_of(gloss, word)}


def _shared_kind(gloss, word, eq):
    stop = _grammar(gloss) | LIGHT.get(gloss, set())
    w = _fold(gloss, word)
    if w in stop:
        return None
    for a in _content(gloss, eq):
        if a in stop or _is_same(gloss, a, w):
            continue
        if gloss == "en":
            both = _rows_en(w) & _rows_en(a)
            langs = sorted({lang for lang, _ in both})
            if len(langs) >= SHARED_LANGS:
                show = []
                for lang in langs[:4]:
                    show.append("%s %s" % (lang, sorted(f for l2, f in both if l2 == lang)[0]))
                return "%s and %s translate alike in %d languages (%s)" % (w, a, len(langs), ", ".join(show))
        else:
            heads = sorted(_heads_of(gloss, w) & _heads_of(gloss, a))
            if len(heads) >= SHARED_HEADS:
                return "%s and %s both translate English %s" % (w, a, ", ".join(heads[:4]))
    return None


def _near_kind(gloss, word, eq, sentence, at, model):
    if model is None or _fold(gloss, word) in _grammar(gloss):
        return None
    s = score_near(gloss, word, eq, model=model)
    t = NEAR.get(gloss, NEAR_ELSE)
    if s is not None and s >= t:
        return "the sentence model: %.2f between %s and %s (%.2f needed)" % (
            s, word, " ".join(x for x in _content(gloss, eq) if x not in _grammar(gloss)), t)
    return None


def score_near(gloss, word, eq, sentence=None, at=None, model=None, substituted=False):
    """The `near` cosine itself, for measuring: the bare words (as `near` asks), or, substituted, the translation
    against the translation with the word replaced (the reading measured and set aside).  None where it cannot be
    asked."""
    if model is None:
        return None
    cw = [x for x in _content(gloss, eq) if x not in _grammar(gloss)]
    if not cw:
        return None
    key = ("near", gloss, _fold(gloss, word), " ".join(cw), bool(substituted), sentence if substituted else None)
    def get():
        try:
            if substituted:
                if not sentence or not at:
                    return None
                a, b = at
                return model.near(sentence, [sentence[:a] + " ".join(cw) + sentence[b:]])[0]
            return model.score([(word, " ".join(cw))])[0]
        except Exception:
            return None
    return _cached(key, get)


def agree(gloss, word, equivalents, pos=None, sentence=None, at=None, model=None, kinds=None):
    """The kinds of agreement between the translation's `word` and the lexicon's `equivalents` (module doc)."""
    gloss = (gloss or "en").split("-")[0]
    want = kinds or KINDS
    out = []
    eqs = [e for e in (equivalents or ()) if e and e.strip()]
    if not word or not word.strip() or not eqs:
        return out
    if _light_word(gloss, word) and not any(_same_kind(gloss, word, e) for e in eqs):
        return out                      # a form of a light word agrees only by being the equivalent itself
    for kind in KINDS:
        if kind not in want:
            continue
        for eq in eqs:
            if kind == "near":
                proof = _near_kind(gloss, word, eq, sentence, at, model)
            else:
                fn = {"same": _same_kind, "defined": _defined_kind, "synonym": _synonym_kind,
                      "shared": _shared_kind}[kind]
                proof = _cached((kind, gloss, _fold(gloss, word), eq), lambda: fn(gloss, word, eq))
            if proof:
                out.append({"kind": kind, "with": eq, "proof": proof})
                break
    return out
