# SPDX-License-Identifier: GPL-3.0-or-later
"""The learner's language written correctly in a composed gloss (a0.8.7, lane `forms`).

English as the text, glossed in the learner's own language: where no piece of a translation fits a chunk, the gloss
is composed word by word, and a composed line used to say every verb as its infinitive and every noun bare
(«و من دوست داشتن بزرگ مهمانی» for "And I like large parties.").  This module gives the learner language's FORM of
a word the composer has already chosen:

    finite(code, lemma, features)   a verb conjugated as the English parse asks (tense, aspect, person, number,
                                    negation, ability, mood, voice); a compound or light-verb lemma on its verb
    noun(code, lemma, features)     plural, the case an unsaid English preposition becomes, a possessive suffix,
                                    the definite object where the language marks it
    degree(code, lemma, degree)     comparative and superlative
    article(code, noun, features)   the article agreeing with its noun (fr, es, ca, it, de)

Each returns a `Form`: the form, whether it is SURE, where it came from, and its parts (an analytic form's words with
their roles, for the word-order lane).  Unsure means the caller keeps today's line; a form is never a guess
presented as sure.

SOURCES, in this order, per language (the brief's 2):
 (a) the form table of the learner language's own dictionary (`dict/<code>.db`, table `form`);
 (b) regular rules where the language is regular (Turkish, Persian), written from the grammar: vowel harmony,
     consonant softening, the buffer letters, the Persian present and past stems read from the dictionary;
 (c) nothing: an irregular form no source gives answers unsure.
Turkish and Persian are built by rule and CHECKED against the dictionary's forms of that lemma: tr.db's person tags
are shifted by one row (gelirim is filed "aorist singular third-person") and fa.db files the colloquial forms under
the same tags as the written ones (میرم beside میروم), so the tags are not read, the set of forms is: a rule's form
that the set holds is sure; where the set holds the lemma's forms and not the rule's, the rule's softened or
buffered variant the set does hold wins, else unsure.  French, Spanish, Catalan, Italian and German read the tags.

Languages: tr, fa (rule + table), fr, es, ca, de (table + periphrasis), it (article only), zh (no finite form: the lemma is
the form, said so), ja, ar, hi: not built, every call unsure, so their lines stay byte-equal.

The seam (PROPOSED to the coordinator, not built here): where `glossphrase.agree` or the composer holds an English
verb with its parse and the learner-language lemma chosen for it, it asks `finite(g, lemma, en_features(pw, P,
kids))`; where an English preposition is left unsaid and a noun follows, `noun(g, lemma, {"case": ...})`."""
import functools
import json
import os
import re
import sqlite3
import unicodedata
from dataclasses import dataclass

FORMS = True                     # the one switch: False, and every function answers unsure

BUILT = {"tr", "fa", "fr", "es", "ca", "de", "it"}
# Italian: it.db's rows carry the stress marks of a dictionary (partìto, vàdo, èssere); they are written as Italian
# writes them (_it_spelling: only a stressed final vowel keeps its accent) and the archaic, dialect, poetic rows
# are dropped (_IT_DROP)
INVARIANT = {"zh"}               # no finite form, no case: the lemma is the form


@dataclass(frozen=True)
class Form:
    form: str = None             # None: no form
    sure: bool = False
    source: str = ""             # "table", "rule", "rule+table", "invariant"
    parts: tuple = ()            # ((word, role), ...): finite, aux, participle, infinitive, neg, stem, light
    why: str = ""

    def __bool__(self):
        return bool(self.sure and self.form)


def _unsure(why, form=None, parts=()):
    return Form(form, False, "", tuple(parts), why)


ZWNJ = "\u200c"
_PL = {"sg": 0, "pl": 3}


def _slot(f):
    p, n = f.get("person"), f.get("number")
    if p not in (1, 2, 3) or n not in ("sg", "pl"):
        return None
    return (p - 1) + _PL[n]


# ------------------------------------------------------------------------------------------------ the dictionary
def _db(code):
    try:
        import lookup
        return lookup._conn(code)
    except Exception:            # noqa: BLE001  no lookup, no dictionary: rules only
        return None


# THE DICTIONARY AS IT IS NOW.  Five caches below hold what was read from dict/<code>.db (_ENTRY_CACHE, _FORMS_CACHE,
# _FORMSET_CACHE, _own_senses, _fa_zwnj_headword), keyed by language and not by file.  A glossing job is a thread of
# the server, and a person can fetch a dictionary again from Settings while it runs: a new file os.replace'd in, its
# entry ids renumbered, so an id kept from the old file would serve another word's forms.  Each way in takes the
# file's stamp (name, size, mtime, inode) and, where it changed since that language was last read, empties what
# those caches hold for that language.  All five are filled lazily; nothing built at import is emptied.
_DB_STAMPS = {}
_UNSEEN = object()


def _db_stamp(code):
    try:
        import lookup
        p = lookup.path_for(code)
        st = os.stat(p)
        return (os.path.basename(p), st.st_size, st.st_mtime_ns, st.st_ino)
    except Exception:                   # noqa: BLE001  no file (or no lookup): a stamp of its own
        return None


def _fresh(code):
    stamp = _db_stamp(code)
    was = _DB_STAMPS.get(code, _UNSEEN)
    if was is stamp or was == stamp:
        return
    _DB_STAMPS[code] = stamp
    if was is _UNSEEN:
        return
    for cache in (_ENTRY_CACHE, _FORMS_CACHE, _FORMSET_CACHE):
        for k in [k for k in list(cache) if k[0] == code]:
            cache.pop(k, None)
    _own_senses_read.cache_clear()
    if code == "fa":
        _fa_zwnj_headword_read.cache_clear()


_ENTRY_CACHE = {}


def _entries(code, lemma, pos):
    """[(entry id, head JSON)] of `lemma` with part of speech `pos` in dict/<code>.db, the dictionary's order."""
    _fresh(code)
    key = (code, lemma, pos)
    if key in _ENTRY_CACHE:
        return _ENTRY_CACHE[key]
    c, out = _db(code), []
    if c is not None:
        try:
            has_head = any(r[1] == "head" for r in c.execute("PRAGMA table_info(entry)"))
            sql = "SELECT id, %s FROM entry WHERE headword = ? AND pos = ? ORDER BY id" % ("head" if has_head
                                                                                           else "''")
            out = c.execute(sql, (lemma, pos)).fetchall()
        except sqlite3.Error:
            out = []
    if len(_ENTRY_CACHE) > 20000:
        _ENTRY_CACHE.clear()
    _ENTRY_CACHE[key] = out
    return out


_FORMS_CACHE = {}


_IT_OLD = {"ò", "ài", "à", "ànno"}       # avere's old h-less spellings beside hò hài hà hànno
_IT_MONO = {"è", "dà", "sì", "sé", "là", "lì", "né", "ché", "tè", "più", "può", "già", "ciò", "giù", "piè"}
_IT_DROP = re.compile(r"archaic|dialect|poetic|literary|obsolete|rare|regional|apocopated|elided|Tuscany")


def _it_spelling(form):
    """An it.db row as Italian writes it: the dictionary's stress marks off (andàto -> andato, vàdo -> vado,
    èssere -> essere), the accent kept only on a stressed final vowel of a word of more than one syllable (andò,
    andrà, potè -> poté stays as written) or on the monosyllables that write it (è, dà, può, più)."""
    out = []
    for w in (form or "").split(" "):
        base = unicodedata.normalize("NFD", w)
        letters = [c for c in base if not unicodedata.combining(c)]
        plain = unicodedata.normalize("NFC", "".join(letters))
        nfc = unicodedata.normalize("NFC", w)
        vowels = [i for i, c in enumerate(plain) if c in "aeiouAEIOU"]
        if nfc in _IT_MONO or (nfc.casefold() in _IT_MONO):
            out.append(nfc)
        elif nfc[-1:] in "àèéìòóù" and len(vowels) > 1:
            out.append(plain[:-1] + nfc[-1])          # andò, andrà, perché: the final accent stays
        else:
            out.append(plain)
    return " ".join(out)


def _rows(code, eid):
    _fresh(code)
    key = (code, eid)
    if key not in _FORMS_CACHE:
        c = _db(code)
        try:
            _FORMS_CACHE[key] = c.execute("SELECT form, note FROM form WHERE entry_id = ? ORDER BY rowid",
                                          (eid,)).fetchall() if c is not None else []
        except sqlite3.Error:
            _FORMS_CACHE[key] = []
        if code == "it":
            # two sources in it.db: plain rows with comma tags (fai: «present, second-person, singular») in the
            # standard spelling, and the dictionary's accented table (fài, and old forms untagged: fàci).  By tag
            # set: the plain rows, narrowed to those the table confirms where it speaks; the table's own where
            # no plain row has that tag set
            def ts(n):
                return frozenset((n or "").replace(",", " ").split())
            plain, table = {}, {}
            for f, n in _FORMS_CACHE[key]:
                if "'" in (f or "") or _IT_DROP.search(n or "") or (f or "") in _IT_OLD:
                    continue                          # và', dialect and archaic rows
                (plain if ", " in (n or "") else table).setdefault(ts(n), []).append(_it_spelling(f))
            rows, seen = [], set()
            for t in list(plain) + [t for t in table if t not in plain]:
                cand = plain.get(t) or table.get(t, [])
                if t in plain and t in table:
                    both = [x for x in cand if x in table[t]]
                    cand = both or cand
                for f in cand:
                    r = (f, " ".join(sorted(t)))
                    if r not in seen:
                        seen.add(r)
                        rows.append(r)
            _FORMS_CACHE[key] = rows
        if len(_FORMS_CACHE) > 20000:
            _FORMS_CACHE.clear()
    return _FORMS_CACHE[key]


_HARAKAT = re.compile("[\u064b-\u065f\u0670]")


def _plain(s):
    """Without the joiners and the Arabic script's vowel marks (en.db writes گُفْتَن, fa.db گفتن)."""
    return _HARAKAT.sub("", unicodedata.normalize("NFC", (s or "").replace(ZWNJ, "").replace("\u200d", ""))).strip()


def _unmarked(s):
    """Without the vowel marks only: the joiner stays (غنی‌سازی, تهیه‌کننده are written with it)."""
    return _HARAKAT.sub("", unicodedata.normalize("NFC", (s or "").replace("\u200d", ""))).strip()


# Persian verbs that take no object (fa.db tags 309 of 1,418 verbs, کشتن not among them): no passive
_FA_INTRANSITIVE = {"رفتن", "آمدن", "افتادن", "نشستن", "خوابیدن", "مردن", "دویدن", "رسیدن", "ماندن", "گشتن",
                    "رفتن", "ایستادن", "شدن", "بودن", "گریستن", "خندیدن", "پریدن", "لرزیدن", "جوشیدن", "رستن",
                    "روییدن", "غلتیدن", "چکیدن", "تابیدن", "درخشیدن", "نالیدن", "ترسیدن", "رنجیدن", "گذشتن"}


def _transitive(code, lemma):
    """Some sense of a verb entry of `lemma` is tagged transitive in the learner's dictionary (tr yazmak, kırmak);
    None where the dictionary has no such verb or no tag says (tr.db tags 641 of 2,904 verbs, fa.db 309 of 1,418)."""
    c = _db(code)
    if c is None:
        return None
    try:
        rows = c.execute("SELECT sense_tags FROM entry WHERE headword = ? AND pos = 'verb'", (lemma,)).fetchall()
    except sqlite3.Error:
        return None
    for (t,) in rows:
        for ln in (t or "").split("\n"):
            if {"transitive", "ditransitive"} & set(ln.split(",")):
                return True
    return None


_FORMSET_CACHE = {}


def _formset(code, lemma, pos):
    """Every form the dictionary has for `lemma` (any of its entries of `pos`), without the joiners."""
    _fresh(code)
    key = (code, lemma, pos)
    if key not in _FORMSET_CACHE:
        if len(_FORMSET_CACHE) > 20000:
            _FORMSET_CACHE.clear()
        _FORMSET_CACHE[key] = _formset_read(code, lemma, pos)
    return _FORMSET_CACHE[key]


def _formset_read(code, lemma, pos):
    out = set()
    for eid, _h in _entries(code, lemma, pos):
        for form, note in _rows(code, eid):
            if "romanization" in note or "canonical" in note:
                continue
            out.add(_plain(form))
    return out


def _checked(code, lemma, pos, candidates, why_rule):
    """A rule's candidates (most regular first) against the dictionary's set of forms of `lemma`:
    -> (form, source, sure)."""
    cands = [c for c in candidates if c]
    if not cands:
        return None, "", False
    fs = _formset(code, lemma, pos)
    if fs and len(fs) > 3:
        for c in cands:
            if all(_plain(w) in fs for w in c.split(" ")) or _plain(c) in fs:
                return c, "rule+table", True
        return cands[0], "rule", False          # the table has the word and not this form: an irregular one
    return cands[0], "rule", why_rule


# ------------------------------------------------------------------------------------------------ English parse
_EN_PRON = {"i": (1, "sg", None), "you": (2, "sg", None), "he": (3, "sg", "m"), "she": (3, "sg", "f"),
            "it": (3, "sg", None), "we": (1, "pl", None), "they": (3, "pl", None), "one": (3, "sg", None),
            "this": (3, "sg", None), "that": (3, "sg", None), "these": (3, "pl", None), "those": (3, "pl", None),
            "who": (3, None, None), "which": (3, None, None)}
_EN_MODAL = {"can": ("can", "pres"), "could": ("can", "past"), "must": ("must", "pres"),
             "should": ("should", "pres"), "may": ("may", "pres"), "might": ("may", "past")}


def _d_is_had(a, pw, P, auxes):
    """THE CONTRACTED AUXILIARY 'd, would or had, by what follows it as written (the parse reads most 'd would):
    after 'd a be decides by its own form (been: had been calling; be: would be passing); with no be, the verb
    written as a form of its lemma other than the lemma itself is a participle and 'd is had (they'd found: the
    parse gives found an infinitive of find, but an infinitive is written as its lemma), where the dictionary
    lists that form for the lemma (swing parsed as a form of 'sw' is no form of it: would).  Never with have
    after it (would have), nor before a written «of» (you'd of thought: would have).  Undecided where the
    participle is the base (they'd put, they'd come): the parse's reading stays."""
    if (getattr(a, "surface", "") or "").casefold().replace("\u2019", "'") != "'d" or pw is None or pw.upos != "VERB":
        return False
    after = [x for x in P.values() if getattr(x, "start", None) is not None and getattr(a, "start", None) is not None
             and x.start > a.start]
    nxt = min(after, key=lambda x: x.start) if after else None
    if nxt is not None and (getattr(nxt, "surface", "") or "").casefold() == "of":
        return False
    be = [x for x in auxes if (x.lemma or "").casefold() == "be"]
    if be:
        return (getattr(be[0], "surface", "") or "").casefold() == "been"
    sv, lv = (getattr(pw, "surface", "") or "").casefold(), (pw.lemma or "").casefold()
    return bool(sv) and sv != lv and _plain(sv) in {_plain(x).casefold() for x in _formset("en", pw.lemma, "verb")}


def en_features(pw, P, kids, _going=False):
    """The bundle an English verb's parse asks of the learner's verb, or None where the verb is not finite (a to-
    infinitive, a participle or gerund with no auxiliary) or the parse does not say enough.  `pw`: the analyzer's
    Word (id, lemma, upos, feats, relation, head); `P`: id -> Word; `kids`: head id -> [Word].
    -> {"tense": pres|past|fut, "aspect": simple|prog|perf|perfprog, "mood": ind|cond|imp, "person", "number",
        "gender", "neg", "never", "modal", "voice"}"""
    if pw is None or pw.upos not in ("VERB", "AUX"):
        return None
    f = dict(pw.feats or {})
    if pw.relation == "cop" and (pw.lemma or "").casefold() == "be" and not _going and P.get(pw.head) is not None:
        # was certain, were out: the copula's own bundle, its subject and auxiliaries the predicate's
        h = P[pw.head]
        try:
            import dataclasses
            be = dataclasses.replace(pw, id=h.id, upos="AUX", relation=h.relation, head=h.head)
        except (TypeError, ValueError):
            return None
        return en_features(be, P, kids, _going=True)
    if (pw.relation or "").startswith("aux") or pw.relation == "cop":
        return None
    ks = kids.get(pw.id, ())
    if not _going and (pw.lemma or "").casefold() == "go" and any(
            k.relation == "xcomp" and any(m.relation == "mark" and (m.lemma or "").casefold() == "to"
                                          for m in kids.get(k.id, ())) for k in ks):
        return None                         # going to: says nothing of its own, its verb carries the future
    if not _going and (pw.lemma or "").casefold() == "use" and (pw.feats or {}).get("Tense") == "Past" and any(
            k.relation == "xcomp" and any(m.relation == "mark" and (m.lemma or "").casefold() == "to"
                                          for m in kids.get(k.id, ())) for k in ks):
        return None                         # used to: its verb carries the habitual past
    if not _going and (pw.lemma or "").casefold() == "have" and any(
            k.relation == "xcomp" and any(m.relation == "mark" and (m.lemma or "").casefold() == "to"
                                          for m in kids.get(k.id, ())) for k in ks):
        return None                         # had to go: its verb carries must
    auxes = sorted((k for k in ks if (k.relation or "") in ("aux", "aux:pass")
                    or (k.relation == "cop" and pw.upos == "VERB" and (k.lemma or "").casefold() == "be")),
                   key=lambda k: _num(k.id))
    out = {"tense": None, "aspect": "simple", "mood": "ind", "neg": False, "never": False, "modal": None,
           "voice": "act"}
    for k in ks:
        lem = (k.lemma or "").casefold()
        if _no_longer(k, kids):
            out["neg"] = True                                       # no longer came: artık gelmiyordu
        if (k.relation or "").startswith("advmod") and lem in ("not", "n't", "never"):
            out["neg"] = True
            out["never"] = out["never"] or lem == "never"
    if any(k.relation == "mark" and (k.lemma or "").casefold() == "to" for k in ks):
        go = P.get(pw.head) if pw.relation == "xcomp" else None
        if go is not None and (go.lemma or "").casefold() == "go" and (go.feats or {}).get("VerbForm") in ("Ger",
                                                                                                           "Part"):
            g = en_features(go, P, kids, _going=True)              # are going to play: the play's future
            if g and g.get("aspect") == "prog":
                return dict(g, tense="fut" if g["tense"] == "pres" else "futpast", aspect="simple")
        if go is not None and (go.lemma or "").casefold() == "use" and (go.feats or {}).get("Tense") == "Past":
            g = en_features(go, P, kids, _going=True)              # used to walk: the habitual past
            if g:
                return dict(g, tense="past", aspect="hab")
        if go is not None and (go.lemma or "").casefold() == "have" and not (go.relation or "").startswith("aux"):
            g = en_features(go, P, kids, _going=True)              # had to go back: must, in have's tense
            if g and not g.get("modal") and g.get("aspect") == "simple" and g.get("mood") == "ind":
                own = {k: v for k, v in _extras(pw, kids).items() if v}
                return dict(g, modal="must", **own)
        return None
    finite_tense = None
    has_be = has_have = False
    for a in auxes:
        lem, af = (a.lemma or "").casefold(), a.feats or {}
        if a.relation in ("aux:pass", "cop"):         # cop: the parse's be on a participle tagged VERB
            out["voice"] = "pass"
            if af.get("VerbForm") in (None, "Fin") and finite_tense is None:
                finite_tense = af.get("Tense")
            continue
        if lem in ("will", "shall"):
            out["tense"] = "fut"
        elif lem == "would" and not any((x.lemma or "").casefold() == "have" for x in auxes) and (
                (f.get("VerbForm") == "Part" and f.get("Tense") == "Past") or _d_is_had(a, pw, P, auxes)):
            has_have = True                 # he'd fallen: 'd before a past participle is had, never would
            finite_tense = finite_tense or "Past"
            continue
        elif lem == "would":
            out["mood"] = "cond"
        elif lem in _EN_MODAL:
            out["modal"], t = _EN_MODAL[lem]
            finite_tense = finite_tense or ("Past" if t == "past" else "Pres")
        elif lem == "be":
            has_be = True
        elif lem == "have":
            has_have = True
        elif lem == "do":
            pass
        else:
            return None
        if af.get("VerbForm") in (None, "Fin") and finite_tense is None and af.get("Tense"):
            finite_tense = af.get("Tense")
    vf = f.get("VerbForm")
    if has_be and out["voice"] != "pass" and (vf == "Ger" or (vf == "Part" and f.get("Tense") == "Pres")):
        out["aspect"] = "prog"
    if has_have:
        out["aspect"] = "perfprog" if out["aspect"] == "prog" else "perf"
    if not auxes:
        if vf not in (None, "Fin"):
            return None
        if f.get("Mood") == "Imp":
            out["mood"], out["person"], out["number"] = "imp", 2, "sg"
            out["tense"] = "pres"
            return out
        finite_tense = f.get("Tense")
    if out["tense"] is None:
        if out["mood"] == "cond":
            out["tense"] = "pres"
        elif finite_tense == "Past":
            out["tense"] = "past"
        elif finite_tense == "Pres":
            out["tense"] = "pres"
        else:
            return None
    subj = next((k for k in ks if (k.relation or "").startswith("nsubj")), None)
    if subj is not None and (subj.lemma or "")[:1] in "'\"\u201c\u2018":
        after = [k for k in ks if k.relation == "obj" and k.upos == "PROPN" and _num(k.id) > _num(pw.id)]
        subj = after[0] if after else None                         # 'Rats!' yelled Sid: Sid speaks
    up = pw
    while subj is None and up is not None and up.relation == "conj":   # reminded me … and had: the first verb's
        up = P.get(up.head)
        if up is not None:
            subj = next((k for k in kids.get(up.id, ()) if (k.relation or "").startswith("nsubj")), None)
    person = number = gender = None
    if subj is not None:
        person, number, gender = _EN_PRON.get((subj.lemma or "").casefold(), (None, None, None))
        if person is None and subj.upos in ("NOUN", "PROPN", "PRON", "NUM", "DET"):
            person = 3                      # something, nobody, Sir William: the third person
            number = "pl" if (subj.feats or {}).get("Number") == "Plur" else "sg"
        if person == 3 and number is None:
            ante = P.get(pw.head) if pw.relation == "acl:relcl" else None     # the man who faced: the man's
            src = ante if ante is not None else subj
            number = "pl" if (src.feats or {}).get("Number") == "Plur" else "sg"
    if person is None:
        src = next((a for a in auxes if (a.feats or {}).get("Person")), pw)
        sf = src.feats or {}
        if sf.get("Person") and sf.get("Number"):
            person, number = int(sf["Person"]), "pl" if sf["Number"] == "Plur" else "sg"
    if person is None or number is None:
        return None
    out.update(person=person, number=number, gender=gender, clause=_clause(pw, P, kids, subj))
    out.update(_extras(pw, kids))
    return out


def _no_longer(k, kids):
    return (k.lemma or "").casefold() == "longer" and any((x.lemma or "").casefold() == "no"
                                                          for x in kids.get(k.id, ()))


_EN_REFL = {"myself", "yourself", "himself", "herself", "itself", "ourselves", "yourselves", "themselves", "oneself"}
_EN_HAS_OBJ = ("obj", "iobj", "ccomp", "xcomp", "obl", "advcl", "csubj")


def _extras(pw, kids):
    """refl: its object is the subject (flung himself: se jeta, sich); yet: not yet (noch nicht, pas encore);
    proverb: do standing for a verb with no object (he did: lo hizo, l'a fait, tat es)."""
    ks = kids.get(pw.id, ())
    out = {}
    if any(k.relation in ("obj", "iobj") and ((k.lemma or "").casefold() in _EN_REFL
                                             or (k.feats or {}).get("Reflex") == "Yes") for k in ks):
        out["refl"] = True
    if any((k.relation or "").startswith("advmod") and (k.lemma or "").casefold() == "yet" for k in ks):
        out["yet"] = True
    if (pw.lemma or "").casefold() == "do" and not any((k.relation or "").split(":")[0] in _EN_HAS_OBJ for k in ks):
        out["proverb"] = True
    return out


_REL = {"who", "which", "that", "whom"}
_SAY = set("""say tell think know believe hope see hear feel suppose realize realise notice remember forget
understand wonder find learn decide promise expect fear guess claim admit mean show explain doubt agree reply answer
ask write read sense imagine assure swear yell shout cry whisper murmur insist suggest report announce declare
pretend wish deny confess warn reckon recall discover""".split())


def _clause(pw, P, kids, subj):
    """What kind of clause the verb heads, where a language says it with a non-finite form (Turkish: the man who
    left: ayrılan; the letter you sent: gönderdiğin; said that he would: söyleyeceğini; when you twitch:
    oynattığında; since he'd shaved: tıraş ettiğinden beri) -> rel-subj, rel-obj, comp, when, since or None."""
    rel = pw.relation or ""
    marks = {(k.lemma or "").casefold() for k in kids.get(pw.id, ()) if k.relation == "mark"}
    ks = kids.get(pw.id, ())
    if rel == "acl:relcl":
        if subj is not None and (subj.lemma or "").casefold() in _REL:
            return "rel-subj"
        has_rel = any((k.lemma or "").casefold() in _REL or (k.feats or {}).get("PronType") == "Rel" for k in ks)
        that_kid = any(any(m.relation == "mark" and (m.lemma or "").casefold() == "that" for m in kids.get(k.id, ()))
                       for k in ks)
        if not has_rel and (that_kid or any((k.relation or "").split(":")[0] in ("obj", "ccomp", "xcomp") for k in ks)):
            return "?"                      # she filled it, she had decided that …: no gap, a parse's relative
        return "rel-obj"
    if rel == "ccomp" and not (marks - {"that"}):
        up = P.get(pw.head)
        if "that" not in marks and (up is None or (up.lemma or "").casefold() not in _SAY):
            return "?"                      # His tanned skin was drawn: a parse's ccomp under no verb of saying
        return "comp"
    first = P.get(pw.head) if rel == "conj" and not marks else None
    if first is not None and first.relation == "ccomp":
        return "comp"                       # that he knew … and was going to tell: the second verb reports too
    if rel in ("advcl", "conj") and "when" in marks:
        return "when"
    if rel in ("advcl", "conj") and "since" in marks:
        return "since"
    if "if" in marks:
        return "if"
    if marks & {"until", "till", "before"}:
        return "until"
    return None


def _num(i):
    """a word id's order: 1.4 and s0.w4 alike -> (1, 4), (0, 4)."""
    return tuple(int(x) for x in re.findall(r"\d+", str(i))) or (0,)


# ------------------------------------------------------------------------------------------------ Turkish
_TR_BACK, _TR_FRONT = set("aıou"), set("eiöü")
_TR_VOWELS = _TR_BACK | _TR_FRONT | set("âîû")
_TR_VOICELESS = set("fstkçşhp")
_TR_SOFTEN_VERB = {"et": "ed", "git": "gid", "tat": "tad", "güt": "güd", "dit": "did"}
# the thirteen monosyllables whose aorist is -Ir, not -Ar
_TR_AOR_IR = {"al", "bil", "bul", "dur", "gel", "gör", "kal", "ol", "öl", "san", "var", "ver", "vur"}


def _tr_last(s):
    for ch in reversed(s):
        if ch in _TR_VOWELS:
            return {"â": "a", "î": "i", "û": "u"}.get(ch, ch)
    return None


def _A(s):
    v = _tr_last(s)
    return "e" if v in _TR_FRONT else "a"


def _I(s):
    v = _tr_last(s)
    return {"a": "ı", "ı": "ı", "o": "u", "u": "u", "e": "i", "i": "i", "ö": "ü", "ü": "ü"}.get(v, "i")


def _tr_endv(s):
    return bool(s) and s[-1] in _TR_VOWELS


def _tr_voiceless(s):
    return bool(s) and s[-1] in _TR_VOICELESS


def _tr_syllables(s):
    return sum(1 for ch in s if ch in _TR_VOWELS)


def _tr_D(s):
    return "t" if _tr_voiceless(s) else "d"


def _tr_vowel_suffix(stem):
    """The stem before a suffix that begins with a vowel: et- ed-, git- gid- (and in a compound: temin et-)."""
    head, _, last = stem.rpartition(" ")
    soft = _TR_SOFTEN_VERB.get(last)
    if soft:
        return (head + " " if head else "") + soft
    return stem


# person endings: k-type (after -dI, -sA, and the -dI copula), z-type (after -yor, -AcAk, -mIş, the aorist)
def _tr_k(base, slot):
    I = _I(base)
    return base + ("m", "n", "", "k", "n" + I + "z", "l" + _A(base) + "r")[slot]


def _tr_z(base, slot):
    I, A = _I(base), _A(base)
    if slot == 0:
        if base.endswith("k") and _tr_endv(base[:-1]):          # -acak-ım: -acağım
            return base[:-1] + "ğ" + I + "m"
        return base + ("y" if _tr_endv(base) else "") + I + "m"
    if slot == 3:
        if base.endswith("k") and _tr_endv(base[:-1]):
            return base[:-1] + "ğ" + I + "z"
        return base + ("y" if _tr_endv(base) else "") + I + "z"
    return base + ("", "s" + I + "n", "", "", "s" + I + "n" + I + "z", "l" + A + "r")[slot]


def _tr_pastk(stem_tense, slot):
    """A tense stem with the past copula -DI and the person: -iyordu-m; the third plural puts -lAr before the
    copula (-iyorlardı, -mışlardı, -eceklerdi, -ırlardı), never after it (-mıştılar)."""
    if slot == 5:
        b = stem_tense + "l" + _A(stem_tense) + "r"
        return b + "d" + _I(b)
    b = stem_tense + _tr_D(stem_tense) + _I(stem_tense)
    return _tr_k(b, slot)


def _tr_iyor(stem):
    """stem + -Iyor: a vowel at the stem's end falls (söyle: söylüyor, ara: arıyor, de: diyor)."""
    if _tr_endv(stem):
        cut = stem[:-1]
        if _tr_last(cut.split(" ")[-1]) is None:                # de, ye: the fallen vowel's own narrow one
            return cut + {"e": "i", "a": "ı"}.get(stem[-1], "i") + "yor"
        return cut + _I(cut) + "yor"
    s = _tr_vowel_suffix(stem)
    return s + _I(s) + "yor"


def _tr_y(stem):
    return stem + "y" if _tr_endv(stem) else _tr_vowel_suffix(stem)


def _tr_acak(stem):
    if stem in ("de", "ye") or stem.endswith((" de", " ye")):
        stem = stem[:-1] + "i"
    s = _tr_y(stem)
    A = _A(stem)
    return s + A + "c" + A + "k"


def _tr_aorist(stem, neg):
    """-> the aorist stem and whether the rule is sure (a monosyllable not on the -Ir list may still be one)."""
    if neg:
        return stem + "m" + _A(stem) + "z", True
    last = stem.split(" ")[-1]
    if _tr_endv(stem):
        return stem + "r", True
    if _tr_syllables(last) == 1:
        if last in _TR_AOR_IR:
            s = _tr_vowel_suffix(stem)
            return s + _I(s) + "r", True
        s = _tr_vowel_suffix(stem)
        return s + _A(s) + "r", False                         # most monosyllables: -Ar; the table confirms
    s = _tr_vowel_suffix(stem)
    return s + _I(s) + "r", True


_TR_POSS_END = ("m", "n", "", "m%sz", "n%sz", "")


def _tr_nominal(lemma, stem, f, slot):
    """The Turkish verb of an embedded clause: -(y)An for a subject relative, -DIK / -(y)AcAK + the subject's
    possessive for an object relative, + the accusative for a complement, + -DA for when, + -DAn beri for since."""
    neg = bool(f.get("neg"))
    base = _tr_vowel_suffix(stem) if not neg else stem
    if neg:
        base = stem + "m" + _A(stem)
    kind, fut = f.get("clause"), f.get("tense") in ("fut", "futpast")
    if kind == "rel-subj":
        form = (_tr_acak(base) if fut else _tr_y(base) + _A(base) + "n")
        return _tr_done_nonfinite(lemma, form)
    if slot is None:
        return _unsure("no person for the participle's possessive")
    if fut:
        p = _tr_acak(base)                                    # söyleyecek
    else:
        b = stem if not neg else base                         # et + -DIK: ettiği (the t softens only before a vowel)
        p = b + _tr_D(b) + _I(b) + "k"                        # gönderdik
    I = _I(p)
    if slot == 5:
        w = p + "l" + _A(p) + "r" + _I(p + "l" + _A(p) + "r")  # yakaladıkları
        third = True
    else:
        soft = p[:-1] + "ğ"                                   # -dığ-, -eceğ- before a vowel
        w = soft + I + (_TR_POSS_END[slot] % I if "%s" in _TR_POSS_END[slot] else _TR_POSS_END[slot])
        if slot == 2:
            w = soft + I                                      # gönderdiği
        third = slot == 2
    if kind == "comp":
        w = w + ("n" if third else "") + _I(w)                # söyleyeceğini, geçirdiğimi
    elif kind == "when":
        w = w + ("n" if third else "") + _tr_D(w) + _A(w)     # oynattığında, geldiğimde
    elif kind == "since":
        w = w + ("n" if third else "") + _tr_D(w) + _A(w) + "n beri"
    return _tr_done_nonfinite(lemma, w)


def _tr_done_nonfinite(lemma, form):
    head = lemma.rsplit(" ", 1)[0] + " " if " " in lemma else ""
    form = head + form if head and not form.startswith(head) else form
    return Form(form, True, "rule", ((form, "participle"),), "an embedded clause's verb: a participle")


def _tr_stem(lemma):
    if lemma.endswith(("mak", "mek")) and len(lemma) > 3:
        return lemma[:-3]
    return None


def _tr_passive(stem):
    last = stem.split(" ")[-1]
    if last == "et" and " " in stem:
        return stem[:-2] + "edil"                             # temin edilmek
    if _tr_endv(stem):
        return stem + "n"
    I = _I(stem)
    return stem + I + ("n" if stem.endswith("l") else "l")


def _tr_finite(lemma, f):
    stem = _tr_stem(lemma)
    if stem is None:
        return _unsure("not an infinitive in -mak / -mek")
    slot = _slot(f)
    mood = f.get("mood", "ind")
    if slot is None and mood != "imp":
        return _unsure("no person and number")
    if f.get("voice") == "pass" and " " not in lemma and not _transitive("tr", lemma):
        return _unsure("%s: the dictionary does not say it takes an object (yoğuşmak): no personal passive" % lemma)
    if f.get("voice") == "pass":
        if " " in stem and not stem.endswith(" et"):
            return _unsure("a compound's passive (ilaç yazmak): its noun is the object, not a part of the verb")
        stem = _tr_passive(stem)
    neg, modal, tense, aspect = bool(f.get("neg")), f.get("modal"), f.get("tense"), f.get("aspect", "simple")
    clause = f.get("clause")
    if clause == "?":
        return _unsure("the parse's clause is doubtful (a relative with no gap, a ccomp under no verb of saying)")
    if clause == "comp" and mood == "cond" and modal is None:
        f = dict(f, mood="ind", tense="futpast")       # (he said) he would speak: konuşacağını
        mood, tense = "ind", "futpast"
    if clause in ("rel-subj", "rel-obj", "comp", "when", "since") and mood == "ind" and modal is None:
        return _tr_nominal(lemma, stem, f, slot)
    if modal == "must":                                               # açmalısın, açmamalısın
        b = stem + ("m" + _A(stem) if neg else "")
        b = b + "m" + _A(b) + "l" + _I(b + "a" if _A(b) == "a" else b + "e")
        if tense == "past":
            return _tr_done(lemma, [_tr_pastk(b, slot)], True, dict(f, modal=None))
        return _tr_done(lemma, [_tr_z(b, slot)], True, dict(f, modal=None))
    if aspect == "hab" and tense == "past":                           # used to walk: yürürdü
        ao, ok = _tr_aorist(stem, neg)
        return _tr_done(lemma, [_tr_pastk(ao, slot)], ok, f)
    if modal == "can":
        if neg:
            base = _tr_y(stem) + _A(stem) + "m" + _A(stem)            # tutama-, söyleyeme-
        else:
            base = _tr_y(stem) + _A(stem) + "bil"                     # tutabil-
        neg = False
    elif modal:
        return _unsure("modal %s: a word of its own (lazım, gerek), not a suffix" % modal)
    else:
        base = stem + ("m" + _A(stem) if neg else "")
    if mood == "imp":
        if f.get("number") == "pl":
            v = _tr_y(base)
            form = v + _I(base) + "n"                                # gelin, söyleyin
        else:
            form = base
        return _tr_done(lemma, [form], True, f)
    if mood == "cond":                                                # would: the aorist's past (giderdi)
        if modal == "can" and not f.get("neg"):
            ao, ok = base + _I(base) + "r", True                     # tutabilirdi
        elif modal == "can":
            ao, ok = base + "z", True
        else:
            ao, ok = _tr_aorist(stem, neg)
        d = _tr_D(ao)
        return _tr_done(lemma, [_tr_pastk(ao, slot)], ok, f)
    if tense == "futpast":                                            # was going to tell: söyleyecekti
        return _tr_done(lemma, [_tr_pastk(_tr_acak(base), slot)], True, f)
    if tense == "fut":
        b = _tr_acak(base)
        return _tr_done(lemma, [_tr_z(b, slot)], True, f)
    if tense == "pres" and aspect in ("simple", "prog"):
        b = _tr_iyor(base)
        return _tr_done(lemma, [_tr_z(b, slot)], True, f)
    if tense == "pres" and aspect == "perf":                          # has done: the past in -dI
        b = base + _tr_D(base) + _I(base)
        return _tr_done(lemma, [_tr_k(b, slot)], True, f)
    if tense == "past" and aspect == "simple":
        b = base + _tr_D(base) + _I(base)
        return _tr_done(lemma, [_tr_k(b, slot)], True, f)
    if tense == "past" and aspect == "prog":
        return _tr_done(lemma, [_tr_pastk(_tr_iyor(base), slot)], True, f)
    if tense == "past" and aspect == "perf":                          # had done: -mIştI
        return _tr_done(lemma, [_tr_pastk(base + "m" + _I(base) + "ş", slot)], True, f)
    return _unsure("Turkish: no rule for %s %s" % (tense, aspect))


# VERBS WHOSE ENGLISH SUBJECT IS THE EXPERIENCER, a pronoun before a third-person verb (I liked: mi piaceva, me
# gustaba, m'agradava, il me plaisait, es gefiel mir): data per language; finite is unsure for persons 1 and 2
EXPERIENCER_VERBS = {
    "it": {"piacere", "mancare", "interessare", "servire", "bastare", "sembrare", "dispiacere"},
    "es": {"gustar", "encantar", "importar", "interesar", "doler", "faltar", "molestar", "parecer", "apetecer"},
    "ca": {"agradar", "encantar", "importar", "interessar", "faltar", "semblar", "venir de gust"},
    "fr": {"plaire", "manquer", "falloir"},
    "de": {"gefallen", "schmecken", "fehlen", "gehören", "leidtun"},
}


def _class(code, name):
    """A closed class from lib/lang/<code>.forms.json (its pattern and how it was filled are written there)."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang", "%s.forms.json" % code),
                  encoding="utf-8") as f:
            return json.load(f).get(name, {}).get("members") or {}
    except (OSError, ValueError):
        return {}


# PERSIAN COMPOUNDS WHOSE EXPERIENCER IS A CLITIC on the non-verbal piece, the verb third person singular (I
# remember: یادم می‌آید, never یاد می‌آیم; she fell asleep: خوابش برد): fa.forms.json experiencer_clitic
FA_EXPERIENCER = set(_class("fa", "experiencer_clitic"))
# ENGLISH WORDS THAT ARE ONE VERB'S BASE AND ANOTHER'S PAST, decided by no object: en.forms.json past_is_base
EN_PAST_IS_BASE = dict(_class("en", "past_is_base"))
# GERMAN VERBS WHOSE INFINITIVE TAKES NO «zu» (ich will sehen, ich lasse ihn gehen): de.forms.json bare_infinitive
DE_BARE_INFINITIVE = set(_class("de", "bare_infinitive"))

# ENGLISH MODAL + PERFECT ("must have gone": an inference about the past), the gloss language's own form, as data:
# how the perfect after the modal is made (the participle, then the auxiliary's form that follows it)
MODAL_PERFECT = {
    "fa": {"must": ("باید", "participle", "باش-subjunctive")},   # باید رفته باشی
    "tr": {"must": (None, "participle-mIş", "olmalı")},          # gitmiş olmalısın
    "fr": {"must": ("devoir", "aux-infinitive", "participle")},  # dois être allé, dois avoir mangé
    "es": {"must": ("deber", "aux-infinitive", "participle")},   # debes haber ido
    "it": {"must": ("dovere", "aux-infinitive", "participle")},  # devi essere andato
    "de": {"must": ("müssen", "participle", "aux-infinitive")},  # musst gegangen sein
}
_FA_BASH = ("باشم", "باشی", "باشد", "باشیم", "باشید", "باشند")


def modal_perfect(code, lemma, f):
    """English modal + perfect by MODAL_PERFECT; unsure for a modal or a language it does not hold, for a
    negation outside Persian, and wherever a piece is missing.  -> Form."""
    code = (code or "").split(".")[0]
    how = MODAL_PERFECT.get(code, {}).get(f.get("modal"))
    if not how:
        return _unsure("%s + perfect not built for %s" % (f.get("modal"), code))
    if f.get("tense") not in (None, "pres") or f.get("voice") == "pass":
        return _unsure("modal + perfect: only the present active is built")
    slot = _slot(f)
    if slot is None:
        return _unsure("no person and number")
    neg = bool(f.get("neg"))
    plain = dict(f, modal=None, neg=False)
    if code == "fa":
        base = _fa_finite(lemma, dict(plain, tense="pres", aspect="perf", person=3, number="sg"))
        if not base.sure or not base.form:
            return _unsure("no Persian perfect of %s" % lemma)
        part = base.form.rsplit(" ", 1)[0] if base.form.endswith(" است") else re.sub(r"\s*است$", "", base.form)
        part = part.replace("\u200cاست", "")
        if part.startswith("ن") and not lemma.startswith("ن"):
            return _unsure("a negative participle")
        form = ("نباید " if neg else "باید ") + part + " " + _FA_BASH[slot]
        return Form(form, True, "rule", ((form.split(" ")[0], "modal"), (part, "participle"),
                                          (_FA_BASH[slot], "aux")), "")
    if neg:
        return _unsure("a negated modal + perfect is not built for %s" % code)
    if code == "tr":
        st = _tr_stem(lemma.strip())
        if not st:
            return _unsure("no Turkish stem")
        last = st.split(" ")[-1]
        part = st + "m" + _I(last) + "ş"
        form = part + " " + _tr_z("olmalı", slot)
        return Form(form, True, "rule", ((part, "participle"), (form.split(" ")[-1], "aux")), "")
    mv = how[0]
    inner = _romance_finite(code, mv, dict(plain, aspect="simple", tense="pres", mood="ind", voice="act"))
    if not inner.form:
        return _unsure("no form of %s" % mv)
    lem = lemma.strip()
    aux = _aux_of(code, lem, bool(f.get("transitive")))
    if not aux:
        return _unsure("the verb takes avere or essere by its sense")
    pp = _pp(code, lem)
    if not pp:
        return _unsure("no past participle row")
    sure, why = inner.sure, ""
    if aux in ("être", "essere"):
        pp = _agree_pp(code, pp, f)
        if f.get("gender") is None:
            sure, why = False, "the participle agrees with the subject, whose gender is unknown"
    parts = list(inner.parts) + ([(pp, "participle"), (aux, "infinitive")] if code == "de"
                                 else [(aux, "infinitive"), (pp, "participle")])
    return Form(_join(parts), sure, inner.source, tuple(parts), why)


def _tr_done(lemma, cands, sure_rule, f):
    if f.get("voice") == "pass":
        st = _tr_passive(_tr_stem(lemma))
        plemma = st + ("mek" if _A(st) == "e" else "mak")
        form, source, sure = _checked("tr", plemma, "verb", cands, sure_rule)
        if source == "rule" and not _formset("tr", plemma, "verb"):
            sure = sure_rule
        return Form(form, bool(sure), source, ((form, "finite"),), "")
    form, source, sure = _checked("tr", lemma, "verb", cands, sure_rule)
    if " " in lemma and source == "rule":
        sure = sure_rule                   # temin etmek: the table is the light verb's, not the compound's
        light = lemma.split(" ")[-1]
        lf, ls, lsure = _checked("tr", light, "verb", [form.split(" ")[-1]], sure_rule)
        if ls == "rule+table":
            source, sure = "rule+table", True
    nonverb = lemma.rsplit(" ", 1)[0] if " " in lemma else ""
    parts = ((nonverb, "stem"),) if nonverb else ()
    parts += ((form.split(" ")[-1], "finite"),)
    return Form(form, bool(sure), source, parts, "")


# ------------------------------------------------------------------------------------------------ Persian
_FA_END = ("م", "ی", "د", "یم", "ید", "ند")                       # present, after a consonant
_FA_END_V = ("یم", "یی", "ید", "ییم", "یید", "یند")              # present, after a vowel (گو: گویم)
_FA_PAST = ("م", "ی", "", "یم", "ید", "ند")
_FA_PERF = (ZWNJ + "ام", ZWNJ + "ای", " است", ZWNJ + "ایم", ZWNJ + "اید", ZWNJ + "اند")
_FA_BUDAN = ("بودم", "بودی", "بود", "بودیم", "بودید", "بودند")
_FA_KHAH = ("خواهم", "خواهی", "خواهد", "خواهیم", "خواهید", "خواهند")
_FA_TAVAN_PRES = tuple("می" + ZWNJ + "توان" + e for e in _FA_END)
_FA_TAVAN_PAST = tuple("توانست" + e for e in _FA_PAST)
_FA_HAST = ("هستم", "هستی", "است", "هستیم", "هستید", "هستند")
# the light verbs and the commonest verbs, their stems, for a compound the dictionary does not hold whole and a
# dictionary without the head column (present stem, its sound, past stem)
_FA_STEMS = {"کردن": ("کن", "kon", "کرد"), "زدن": ("زن", "zan", "زد"), "شدن": ("شو", "šav", "شد"),
             "داشتن": ("دار", "dâr", "داشت"), "دادن": ("ده", "deh", "داد"), "گرفتن": ("گیر", "gir", "گرفت"),
             "آمدن": ("آ", "â", "آمد"), "خوردن": ("خور", "xor", "خورد"), "کشیدن": ("کش", "keš", "کشید"),
             "بردن": ("بر", "bar", "برد"), "آوردن": ("آور", "âvar", "آورد"), "افتادن": ("افت", "oft", "افتاد"),
             "گذاشتن": ("گذار", "gozâr", "گذاشت"), "رفتن": ("رو", "rav", "رفت"), "ساختن": ("ساز", "sâz", "ساخت"),
             "یافتن": ("یاب", "yâb", "یافت"), "دیدن": ("بین", "bin", "دید"), "ماندن": ("مان", "mân", "ماند"),
             "بستن": ("بند", "band", "بست"), "نمودن": ("نما", "nemâ", "نمود"), "گشتن": ("گرد", "gard", "گشت"),
             "خواستن": ("خواه", "xâh", "خواست"), "گفتن": ("گو", "gu", "گفت"), "کشتن": ("کش", "koš", "کشت"),
             "دانستن": ("دان", "dân", "دانست"), "توانستن": ("توان", "tavân", "توانست"),
             "انداختن": ("انداز", "andâz", "انداخت"), "ریختن": ("ریز", "riz", "ریخت"),
             "نشستن": ("نشین", "nešin", "نشست"), "شنیدن": ("شنو", "šenav", "شنید")}
# a posture's "is / was doing" is its perfect: ایستاده بود, نشسته است (never می‌ایستاد)
_FA_POSTURE = {"ایستادن", "نشستن", "خوابیدن", "لمیدن", "آرمیدن"}
_FA_DROP_BE = {"کردن", "شدن", "نمودن", "داشتن"}               # a compound's subjunctive without ب: کار کنم


def _fa_stems(lemma):
    """(present stem, its romanisation, past stem) of a simple verb, from the dictionary's head line or its rows,
    else the table above; None where neither knows."""
    for eid, head in _entries("fa", lemma, "verb"):
        prs = prs_tr = ps = None
        if head:
            try:
                import json
                h = json.loads(head)
                prs, prs_tr, ps = h.get("prs"), h.get("prs_tr"), h.get("ps")
            except ValueError:
                pass
        if not (prs and ps):
            for form, note in _rows("fa", eid):
                if note == "present stem" and not prs:
                    prs = form
                elif note == "past stem" and not ps:
                    ps = form
        if prs and ps:
            if not prs_tr and lemma in _FA_STEMS:
                prs_tr = _FA_STEMS[lemma][1]
            return _plain(prs), prs_tr or "", _plain(ps)
    if lemma in _FA_STEMS:
        p, t, s = _FA_STEMS[lemma]
        return p, t, s
    if lemma.endswith(("دن", "تن")) and lemma[:-1].endswith(("د", "ت")):
        return None
    return None


def _fa_vowel_end(prs, prs_tr):
    if prs_tr:
        return prs_tr.rstrip()[-1:] in ("a", "â", "e", "i", "o", "u", "ā", "ō", "ū", "ī", "ē")
    return prs.endswith(("ا", "آ")) or (prs.endswith("و") and len(prs) <= 2 and prs not in ("رو", "شو"))


def _fa_prefix(pfx, stem):
    """ب or ن before a stem: before آ the prefix takes ی and آ is ا (بیا، نیامد); before ا, ی takes its place
    (بیفتد، نیفتاد)."""
    if stem.startswith("آ"):
        return pfx + "یا" + stem[1:]
    if stem.startswith("ا"):
        return pfx + "ی" + stem[1:]
    return pfx + stem


_FA_PREVERBS = ("بر", "در", "فرو", "باز", "وا")


def _fa_preverb(p, form, stems):
    """put the preverb on the word that carries the verb's stem: برمی‌گردد، برنگشت، برگردد (the subjunctive's ب
    gives way to it), برگشته است، باید برگردد."""
    words = form.split(" ")
    prs, _t, ps = stems
    for i, w in enumerate(words):
        if ps in w or prs in w:
            if w.startswith("ب") and not prs.startswith("ب") and not ps.startswith("ب"):
                w = w[1:]
            words[i] = p + w
            return " ".join(words)
    return None


_FA_VA = {"داشتن", "رفتن", "ماندن", "کردن", "زدن", "گذاشتن", "خوردن"}   # وا a preverb only before these
#                                                                      (واداشتن, وارفتن; واپاییدن is one verb)


def _fa_simple(lemma, f, compound, own=True):
    """`own`: the lemma is the whole verb (False: the rest after a preverb, برداشتن's داشتن, which is no «have»)."""
    st = _fa_stems(lemma)
    if " " not in lemma:
        for p in _FA_PREVERBS:                       # برگشتن = بر + گشتن: the prefix stands before می, ن and ب's place
            rest = lemma[len(p):]
            if lemma.startswith(p) and len(rest) > 2 and (st is None or st[0].replace(" ", "").startswith(p)) \
                    and (p != "وا" or rest in _FA_VA):
                rst = _fa_stems(rest)
                if rst:
                    form, why = _fa_simple(rest, f, compound, own=False)
                    return (_fa_preverb(p, form, rst) if form else None), why
    if st is None:
        return None, "no stems for %s" % lemma
    prs, prs_tr, ps = st
    if " " not in lemma:
        prs, ps = prs.replace(" ", ""), ps.replace(" ", "")
    slot = _slot(f)
    mood, tense, aspect = f.get("mood", "ind"), f.get("tense"), f.get("aspect", "simple")
    neg, modal, voice = bool(f.get("neg")), f.get("modal"), f.get("voice", "act")
    endv = _fa_vowel_end(prs, prs_tr)
    end = _FA_END_V if endv else _FA_END
    mi = "می" + ZWNJ
    if voice == "pass":
        g = dict(f, voice="act")
        if compound and lemma in ("کردن", "نمودن"):
            # محکوم کردن -> محکوم شدن: the light verb becomes شدن (never «محکوم کرده شد»)
            return _fa_simple("شدن", g, True)
        if compound:
            return None, "a compound's passive with %s is its own verb" % lemma
        part = ps + "ه"
        sub, why = _fa_simple("شدن", g, True)
        if sub is None:
            return None, why
        return part + " " + sub, ""
    if slot is None and mood != "imp":
        return None, "no person and number"
    if modal == "must":                                               # باید بروی (past: باید می‌رفت)
        sub = _fa_subjunctive(lemma, prs, end, slot, False, compound)
        return ("نباید " if neg else "باید ") + sub, ""                 # must not: نباید + the subjunctive
    if modal == "can":
        sub = _fa_subjunctive(lemma, prs, end, slot, False, compound)
        # could: the past continuous (نمی‌توانستم نگه دارم: an ability that held, the common reading)
        tav = (tuple(mi + x for x in _FA_TAVAN_PAST) if tense == "past" else _FA_TAVAN_PRES)[slot]
        if mood == "cond":
            tav = mi + "توانست" + _FA_PAST[slot]
        if neg:
            tav = "ن" + tav
        return tav + " " + sub, ""
    if modal:
        return None, "modal %s: باید / شاید, a word of its own" % modal
    if mood == "imp":
        if neg:
            base = _fa_prefix("ن", prs)
        else:
            base = prs if compound and lemma in _FA_DROP_BE else _fa_prefix("ب", prs)
        if lemma == "داشتن" and own:
            return None, "داشتن has no plain imperative"
        return base + ("" if f.get("number") != "pl" else end[4]), ""
    n = "ن" if neg else ""
    if mood == "subj":                                                # تا برگردد
        return _fa_subjunctive(lemma, prs, end, slot, neg, compound), ""
    if tense == "futpres":                                            # (he said) he is going to tell: می‌خواهد بگوید
        sub = _fa_subjunctive(lemma, prs, end, slot, False, compound)
        return n + mi + "خواه" + _FA_END[slot] + " " + sub, ""
    if lemma in _FA_POSTURE and aspect == "simple" and tense == "past" and voice == "act":
        return None, "stood: ایستاد (rose) or ایستاده بود (was standing): English does not say which"
    if tense == "futpast":                                            # was going to tell: می‌خواست بگوید
        sub = _fa_subjunctive(lemma, prs, end, slot, False, compound)
        return n + mi + "خواست" + _FA_PAST[slot] + " " + sub, ""
    if lemma in _FA_POSTURE and aspect == "prog":                     # was standing: ایستاده بود
        if tense == "past":
            return ps + "ه " + (n + _FA_BUDAN[slot] if neg else _FA_BUDAN[slot]), ""
        if tense == "pres":
            return ps + "ه" + _FA_PERF[slot], ""
    if lemma == "بودن":
        if tense == "pres" and aspect == "simple":
            return ("نیست" + ("م", "ی", "", "یم", "ید", "ند")[slot]) if neg else _FA_HAST[slot], ""
        if tense == "past" and aspect in ("simple", "prog"):
            return n + _FA_BUDAN[slot], ""
    if lemma == "داشتن" and own and aspect == "prog":
        aspect = "simple"                                             # «having»: داشتن has no continuous
    if tense == "fut" and mood == "ind":
        return n + _FA_KHAH[slot] + " " + ps, ""
    if mood == "cond":                                                # would: the past continuous (می‌رفت)
        if lemma == "داشتن" and own:
            return n + ps + _FA_PAST[slot], ""
        return n + mi + ps + _FA_PAST[slot], ""
    if tense == "pres" and aspect in ("simple", "prog"):
        if lemma == "داشتن" and own:
            return n + prs + end[slot], ""
        return (n + mi if neg else mi) + prs + end[slot], ""
    if tense == "pres" and aspect in ("perf", "perfprog"):
        return _fa_prefix("ن", ps) + "ه" + _FA_PERF[slot] if neg else ps + "ه" + _FA_PERF[slot], ""
    if tense == "past" and aspect == "simple":
        return (_fa_prefix("ن", ps) if neg else ps) + _FA_PAST[slot], ""
    if tense == "past" and aspect in ("prog", "hab"):
        if lemma == "داشتن" and own:
            return n + ps + _FA_PAST[slot], ""
        return n + mi + ps + _FA_PAST[slot], ""
    if tense == "past" and aspect in ("perf", "perfprog"):
        if lemma == "بودن":
            return None, "had been: بوده بود is rare, the plain بود a different tense"
        return (_fa_prefix("ن", ps) if neg else ps) + "ه " + _FA_BUDAN[slot], ""
    return None, "Persian: no rule for %s %s %s" % (tense, aspect, mood)


def _fa_subjunctive(lemma, prs, end, slot, neg, compound):
    if lemma == "داشتن" and not compound:
        return ("ن" if neg else "") + "داشته باش" + _FA_END[slot]
    if lemma == "بودن":
        return ("ن" if neg else "") + "باش" + _FA_END[slot]
    if neg:
        return _fa_prefix("ن", prs) + end[slot]
    if compound and lemma in _FA_DROP_BE:
        return prs + end[slot]
    return _fa_prefix("ب", prs) + end[slot]


def _fa_joiners(text):
    """The dictionary's half-spaces put back into a lemma whose source wrote its words joined (en.db: «ریشهکن کردن»
    for ریشه‌کن کردن): each piece that fa.db holds as a headword written with a ZWNJ takes that spelling."""
    out = []
    for piece in text.split(" "):
        if ZWNJ not in piece and len(piece) > 3:
            got = _fa_zwnj_headword(piece)
            if got:
                piece = got
        out.append(piece)
    return " ".join(out)


def _fa_zwnj_headword(piece):
    _fresh("fa")
    return _fa_zwnj_headword_read(piece)



@functools.lru_cache(maxsize=4096)
def _fa_zwnj_headword_read(piece):
    db = _db("fa")
    if db is None:
        return None
    try:
        rows = db.execute("SELECT DISTINCT headword FROM entry WHERE replace(headword, char(8204), '') = ? AND "
                          "instr(headword, char(8204)) > 0 LIMIT 2", (piece,)).fetchall()
    except Exception:                   # noqa: BLE001
        return None
    return rows[0][0] if len(rows) == 1 else None


def _fa_finite(lemma, f):
    lemma = _fa_joiners(" ".join(_unmarked(lemma).split()))
    if sum(1 for x in lemma.split() if x.endswith(("دن", "تن"))) > 1:
        return _unsure("two verbs in one lemma (یاد دادن درس دادن)")
    if f.get("voice") == "pass" and " " not in lemma and (lemma in _FA_INTRANSITIVE or any(
            lemma == p + x for p in _FA_PREVERBS for x in _FA_INTRANSITIVE)):
        return _unsure("%s takes no object: no passive (فرورفته شد)" % lemma)
    whole = _fa_stems(lemma) if " " in lemma else None
    if " " in lemma and whole is None:
        nonverb, light = lemma.rsplit(" ", 1)
    else:
        nonverb, light = "", lemma
    if " " in lemma and whole is not None:
        # the dictionary holds the compound whole (دوست داشتن: stems دوست دار, دوست داشت): conjugate its verb
        nonverb, light = lemma.rsplit(" ", 1)
    form, why = _fa_simple(light, f, bool(nonverb))
    if form is None:
        return _unsure(why)
    if nonverb and f.get("modal") == "can":                     # نتوانستم نگه دارم: the modal before the compound
        tav, sub = form.split(" ", 1)
        full = tav + " " + nonverb + " " + sub
        return Form(full, True, "rule", ((tav, "finite"), (nonverb, "stem"), (sub, "subjunctive")), "")
    full = (nonverb + " " if nonverb else "") + form
    # the check: the compound's own rows where the dictionary has them, else the light verb's
    fs = _formset("fa", lemma, "verb")
    target = full
    if not (fs and len(fs) > 3):
        fs, target = _formset("fa", light, "verb"), form
    ok_table = bool(fs) and len(fs) > 3 and (_plain(target) in fs or _plain(target.replace(" ", "")) in fs)
    sure = ok_table or _fa_stems(light) is not None or any(
        light.startswith(p) and len(light) - len(p) > 2 and _fa_stems(light[len(p):]) for p in _FA_PREVERBS)
    source = "rule+table" if ok_table else "rule"
    parts = ((nonverb, "stem"),) if nonverb else ()
    words = form.split(" ")
    parts += tuple((w, "finite") for w in words)
    return Form(full, bool(sure), source, parts, "" if ok_table else "not in the table's forms")


# ------------------------------------------------------------------------------------------------ tables (fr es ca it de)
_PERSON_TAG = {1: "first-person", 2: "second-person", 3: "third-person"}
_NUMBER_TAG = {"sg": "singular", "pl": "plural"}
_AVOID = ("archaic", "obsolete", "dialectal", "rare", "vos-form", "formal", "Rioplatense", "nonstandard",
          "error", "alternative", "colloquial", "multiword-construction", "Valencia", "Balearic", "dated",
          "poetic", "literary")
_MOOD_OTHER = {"subjunctive", "imperative", "conditional", "subjunctive-i", "subjunctive-ii", "participle",
               "gerund", "infinitive"}


def _tags(note):
    return frozenset(t for t in re.split(r"[,\s]+", note or "") if t)


def _table_form(code, lemma, want, avoid=(), pos="verb"):
    """The first row of `lemma`'s table whose tags hold every tag of `want` and none of `avoid` (and no mood the
    bundle did not ask for); -> (form, distinct count) or (None, 0)."""
    best = []
    for eid, _h in _entries(code, lemma, pos):
        for form, note in _rows(code, eid):
            t = _tags(note)
            if not want <= t:
                continue
            if t & set(avoid):
                continue
            if (t & _MOOD_OTHER) - want:
                continue
            if any(a in note for a in _AVOID):
                continue
            if form and " " not in form or code == "de":
                best.append(form)
        if best:
            break
    if not best:
        return None, 0
    return best[0], len(set(best))


def _pp(code, lemma):
    form, _n = _table_form(code, lemma, frozenset(("participle", "past")), ("feminine", "plural", "present"))
    return form


def _person_want(f, *tense):
    return frozenset((_PERSON_TAG[f["person"]], _NUMBER_TAG[f["number"]]) + tense)


_AUX = {"fr": {"have": "avoir", "be": "être"}, "es": {"have": "haber", "be": "ser"},
        "ca": {"have": "haver", "be": "ser"}, "it": {"have": "avere", "be": "essere"},
        "de": {"have": "haben", "be": "sein", "pass": "werden", "fut": "werden"}}
_CAN = {"fr": "pouvoir", "es": "poder", "ca": "poder", "it": "potere", "de": "können"}
_MUST = {"fr": "devoir", "es": "deber", "ca": "haver", "it": "dovere", "de": "müssen"}
_NEG = {"fr": ("ne", "pas"), "es": ("no", None), "ca": ("no", None), "it": ("non", None), "de": (None, "nicht")}
# tense name in each table: (simple past, imperfect, future, conditional, present)
_T = {"fr": {"pres": ("indicative", "present"), "impf": ("imperfect", "indicative"),
             "past": ("historic", "past"), "fut": ("future", "indicative"), "cond": ("conditional",)},
      "es": {"pres": ("present",), "impf": ("imperfect", "indicative"), "past": ("preterite",),
             "fut": ("future", "indicative"), "cond": ("conditional",)},
      "ca": {"pres": ("present", "indicative"), "impf": ("imperfect", "indicative"), "past": ("preterite",),
             "fut": ("future", "indicative"), "cond": ("conditional",)},
      "it": {"pres": ("present",), "impf": ("imperfect", "indicative"), "past": ("historic", "past"),
             "fut": ("future",), "cond": ("conditional",)},     # it.db's first persons lack «indicative»
      "de": {"pres": ("present",), "impf": ("preterite",), "past": ("preterite",), "fut": None, "cond": None}}


def _conj(code, lemma, f, tense):
    """One synthetic form: the table row for `tense` (a key of _T) and the bundle's person and number."""
    tags = _T[code].get(tense)
    if tags is None:
        return None
    if code == "es" and tense == "pres":
        avoid = ("subjunctive", "imperative", "informal") if f["person"] != 2 else ("subjunctive", "imperative")
    else:
        avoid = ("subjunctive",) if tense in ("pres", "impf", "past") else ()
        if code == "it" and tense == "pres":
            avoid = ("subjunctive", "imperative", "participle")
    if code == "de":
        avoid = avoid + ("subordinate-clause", "dependent", "subjunctive-i", "subjunctive-ii")
    form, _n = _table_form(code, lemma, _person_want(f, *tags), avoid)
    return form


def _aux_of(code, lemma, transitive=False):
    """The perfect's auxiliary of a verb: the table's own word (de 'auxiliary' row; fr «être + past participle»),
    else the language's default (avoir, haber, haver, avere, haben)."""
    said = []
    for eid, _h in _entries(code, lemma, "verb"):
        for form, note in _rows(code, eid):
            if code in ("de", "it") and note == "auxiliary" and form in ("haben", "sein", "avere", "essere"):
                said.append(form)
            if code == "fr" and "multiword-construction" in note and note.startswith("infinitive"):
                if form.startswith("être"):
                    said.append("être")
                elif form.startswith("avoir"):
                    said.append("avoir")
    said = list(dict.fromkeys(said))
    if len(said) == 1:
        return said[0]
    if len(said) > 1 and code == "it":                  # insegnare, riprendere: avere with an object, essere
        return {True: "avere", False: None, None: None}.get(transitive)   # by sense without one: unsure
    if len(said) > 1:                       # partir, sortir, monter: être when it takes no object
        return _AUX[code]["have"] if transitive else _AUX[code]["be"]
    return _AUX[code]["have"] if code != "es" else "haber"


def _agree_pp(code, pp, f):
    """A participle after être / essere (and every passive) agrees with its subject: fr allé allée allés, it andato
    andata andati andate, es (passive only) escrito escrita escritos."""
    g, n = f.get("gender"), f.get("number")
    if code == "fr":
        add = ("e" if g == "f" else "") + ("s" if n == "pl" and not pp.endswith(("s", "x")) else "")
        return pp + add
    if code in ("it", "es", "ca") and pp[-1:] == "o":
        return pp[:-1] + {("m", "sg"): "o", ("f", "sg"): "a", ("m", "pl"): "i" if code == "it" else "os",
                          ("f", "pl"): "e" if code == "it" else "as"}.get((g or "m", n), "o")
    return pp


_REFL = {"fr": ("me", "te", "se", "nous", "vous", "se"), "es": ("me", "te", "se", "nos", "os", "se"),
         "ca": ("em", "et", "es", "ens", "us", "es"), "it": ("mi", "ti", "si", "ci", "vi", "si")}


def _reflexive_base(code, lemma):
    """se jeter: jeter; contenerse: contener; queixar-se: queixar -> the verb without its pronoun, or None."""
    if code == "fr":
        for p in ("se ", "s'", "s’"):
            if lemma.startswith(p) and _entries("fr", lemma[len(p):], "verb"):
                return lemma[len(p):]
    if code == "es" and lemma.endswith("se") and _entries("es", lemma[:-2], "verb"):
        return lemma[:-2]
    if code == "ca":
        for p in ("-se", "'s", "’s"):
            if lemma.endswith(p) and _entries("ca", lemma[:-len(p)], "verb"):
                return lemma[:-len(p)]
    if code == "it" and lemma.endswith(("arsi", "ersi", "irsi")):
        base = lemma[:-2] + "e"                             # arrendersi: arrendere, lavarsi: lavare
        if _entries("it", base, "verb"):
            return base
    return None


def _romance(code, lemma, f):
    """The table verb, a reflexive one with its pronoun: fr se jeta / s'est jeté / ne pouvais pas me retenir, es se
    negaría / no podía contenerme, ca es va llançar."""
    base = _reflexive_base(code, lemma) if code in _REFL else None
    if f.get("tense") == "futpast":
        go = {"fr": "aller", "es": "ir", "ca": "anar"}.get(code)
        if go is None:
            return _unsure("%s: was going to is not built" % code)
        inner = _romance_finite(code, go, dict(f, tense="past", aspect="prog", modal=None))
        if not inner.form:
            return inner
        tail = [("a", "particle")] if code in ("es", "ca") else []
        verb = base or lemma
        parts = list(inner.parts) + tail + [(verb, "infinitive")]
        if base:
            parts = _with_pronoun(code, parts, f, infinitive=True)
        return Form(_join(parts), inner.sure, inner.source, tuple(parts), inner.why)
    if base is None:
        return _romance_finite(code, lemma, f)
    inner = _romance_finite(code, base, dict(f, _refl=True))
    if not inner.form:
        return inner
    parts = _with_pronoun(code, list(inner.parts), f, infinitive=bool(f.get("modal")))
    return Form(_join(parts), inner.sure, inner.source, tuple(parts), inner.why)


def _join(parts):
    return " ".join(w for w, _ in parts).replace("' ", "'").replace("’ ", "’")


def _with_pronoun(code, parts, f, infinitive=False):
    slot = _slot(f)
    pron = _REFL[code][slot if slot is not None else 2]
    if infinitive:
        i = max(i for i, (_w, r) in enumerate(parts) if r == "infinitive")
        if code == "fr":
            nxt = parts[i][0]
            p = (pron[0] + "'") if pron in ("me", "te", "se") and re.match(r"^[aeiouyhéèêâîôû]", nxt, re.I) else pron
            return parts[:i] + [(p, "pronoun")] + parts[i:]
        if code == "it":
            w = parts[i][0][:-1] + pron                           # deve arrendersi, può lavarsi
            return parts[:i] + [(w, "infinitive")] + parts[i + 1:]
        w = parts[i][0] + ("-" + {"em": "me", "et": "te", "es": "se", "ens": "nos", "us": "vos"}[pron]
                           if code == "ca" else pron)
        return parts[:i] + [(w, "infinitive")] + parts[i + 1:]
    i = next(i for i, (_w, r) in enumerate(parts) if r in ("finite", "aux"))
    nxt = parts[i][0]
    p = pron
    if code in ("fr", "ca") and pron in ("me", "te", "se", "em", "et", "es") and \
            re.match(r"^[aeiouyhéèêâîôûàòí]", nxt, re.I):
        p = {"me": "m'", "te": "t'", "se": "s'", "em": "m'", "et": "t'", "es": "s'"}[pron]
    return parts[:i] + [(p, "pronoun")] + parts[i:]


def _romance_finite(code, lemma, f):
    if _slot(f) is None and f.get("mood") != "imp":
        return _unsure("no person and number")
    tense, aspect, mood = f.get("tense"), f.get("aspect", "simple"), f.get("mood", "ind")
    modal, voice, neg = f.get("modal"), f.get("voice", "act"), bool(f.get("neg"))
    parts = []          # (word, role)
    unsure_why = ""
    lem = lemma
    if " " in lemma:
        head, _, rest = lemma.partition(" ")
        if code == "de":
            first, _, last = lemma.rpartition(" ")
            if not last.endswith("n"):
                return _unsure("a German lemma not ending in its verb (%s)" % lemma)
            lem, tail = last, first                              # springen lassen: lass springen, Rad fahren:
            #                                                      fährt Rad (the last word is the verb)
        elif not _entries(code, lemma, "verb"):
            lem, tail = head, rest                               # faire attention: faire conjugated
        else:
            tail = ""
    else:
        tail = ""
    if modal in ("can", "must"):
        mv = (_CAN if modal == "can" else _MUST)[code]
        g = dict(f, modal=None, voice="act")
        if modal == "can" and tense == "past" and code != "de":
            g["aspect"] = "prog"                                 # could: pouvait, podía
        inner = _romance_finite(code, mv, g)
        if not inner.form:
            return _unsure("no form of %s" % mv)
        inf = lemma
        if code == "de":
            parts = list(inner.parts) + [(inf, "infinitive")]
        else:
            parts = list(inner.parts) + [(inf, "infinitive")]
        return Form(" ".join(w for w, _ in parts), inner.sure, inner.source, tuple(parts))
    if modal:
        return _unsure("modal %s not built" % modal)
    if mood == "imp":
        tags = frozenset(("imperative", _PERSON_TAG[2], _NUMBER_TAG[f.get("number", "sg")]) +
                         (("negative",) if f.get("neg") and code == "es" else ()))
        form, _n = _table_form(code, lem, tags, ("formal", "vos-form") + (() if f.get("neg") else ("negative",)))
        if not form:
            return _unsure("no imperative row")
        parts = [(form, "finite")]
    elif voice == "pass":
        aux = _AUX[code]["pass" if code == "de" else "be"]
        pp = _pp(code, lem)
        if not pp:
            return _unsure("no past participle row")
        inner = _romance_finite(code, aux, dict(f, voice="act", neg=False))   # the negation is said once, below
        if not inner.form:
            return _unsure("no form of %s" % aux)
        if code == "de":
            pp_w = pp
            if aspect in ("perf",):
                return _unsure("German perfect passive (ist … worden) not built")
        else:
            pp_w = _agree_pp(code, pp, f)
            if f.get("gender") is None and code != "de":
                unsure_why = "the participle's gender is the subject's, unknown"
        parts = list(inner.parts) + [(pp_w, "participle")]
    elif aspect in ("perf", "perfprog") or (tense == "past" and aspect == "simple" and code in ("fr", "it", "ca")
                                            and False):
        aux = {"fr": "être", "it": "essere"}.get(code) if f.get("_refl") and code in ("fr", "it") else \
            _aux_of(code, lem, f.get("transitive"))
        if not aux:
            return _unsure("the verb takes avere or essere by its sense; this one's object is unknown")
        pp = _pp(code, lem)
        if not pp:
            return _unsure("no past participle row")
        at = "impf" if tense == "past" else "pres"
        if tense == "fut" or mood == "cond":
            at = "fut" if mood != "cond" else "cond"
        af = _conj(code, aux, f, at)
        if not af:
            return _unsure("no %s row of %s" % (at, aux))
        if aux in ("être", "essere"):
            pp = _agree_pp(code, pp, f)
            if f.get("gender") is None and not (f.get("person") in (1, 2) and False):
                unsure_why = "the participle agrees with the subject, whose gender is unknown"
        parts = [(af, "aux"), (pp, "participle")]
    elif mood == "cond":
        if code == "de":
            w = _conj("de", "werden", f, "impf")
            sub = {"wurde": "würde", "wurdest": "würdest", "wurden": "würden", "wurdet": "würdet"}.get(w)
            if not sub:
                return _unsure("no würde form")
            parts = [(sub, "aux"), (lem, "infinitive")]
        else:
            c = _conj(code, lem, f, "cond")
            if not c:
                return _unsure("no conditional row")
            parts = [(c, "finite")]
    elif tense == "fut":
        if code == "de":
            w = _conj("de", "werden", f, "pres")
            if not w:
                return _unsure("no werden form")
            parts = [(w, "aux"), (lem, "infinitive")]
        else:
            c = _conj(code, lem, f, "fut")
            if not c:
                return _unsure("no future row")
            parts = [(c, "finite")]
    elif tense == "pres":
        c = _conj(code, lem, f, "pres")
        if not c:
            return _unsure("no present row")
        parts = [(c, "finite")]
    elif tense == "past" and code == "de" and f.get("narrative") is False and aspect == "simple":
        # a German speaker's past is the Perfekt (habe geschworen, ist gegangen); a narrative's the Präteritum
        return _romance_finite(code, lemma, dict(f, tense="pres", aspect="perf"))
    elif tense == "past":
        if aspect in ("prog", "hab") or code == "de":
            c = _conj(code, lem, f, "impf")
            if not c:
                return _unsure("no imperfect row")
            parts = [(c, "finite")]
        elif code in ("fr", "it", "ca"):
            # the spoken narrative past: passé composé / passato prossimo / perfet perifràstic (fr: also the
            # passé simple, the books' own; the composed tense is what a learner says)
            if code == "ca":
                go = _conj("ca", "anar", f, "pres")
                vad = {"vaig": "vaig", "vas": "vas", "va": "va", "anem": "vam", "aneu": "vau", "van": "van"}.get(go)
                if not vad:
                    return _unsure("no anar row")
                parts = [(vad, "aux"), (lem, "infinitive")]
            elif code == "fr" and f.get("narrative"):
                c = _conj(code, lem, f, "past")                  # a book's narrative: the passé simple (assura)
                if not c:
                    return _unsure("no passé simple row")
                parts = [(c, "finite")]
            else:
                return _romance_finite(code, lemma, dict(f, tense="pres", aspect="perf"))
        else:
            c = _conj(code, lem, f, "past")
            if not c:
                return _unsure("no preterite row")
            parts = [(c, "finite")]
    else:
        return _unsure("no tense")
    if code == "de" and " " in parts[0][0]:
        w, sep = parts[0][0].split(" ", 1)                        # fängt an: the particle goes last
        parts = [(w, parts[0][1])] + parts[1:] + [(sep, "particle")]
    if neg:
        before, after = _NEG[code]
        if before:
            nb = "n'" if code == "fr" and re.match(r"^[aeiouyhéèêâîôû]", parts[0][0], re.I) else before
            parts = [(nb, "neg")] + parts
        if after:
            if code == "fr" and f.get("never"):
                after = "jamais"
            i = 2 if code == "fr" else len(parts)
            if code == "de":
                i = 1 if len(parts) == 1 else len(parts) - 1
            parts = parts[:i] + [(after, "neg")] + parts[i:]
        elif f.get("never") and code in ("es", "ca", "it"):
            parts = [({"es": "nunca", "ca": "mai", "it": "mai"}[code], "neg") if r == "neg" else (w, r)
                     for w, r in parts]
            if code in ("ca", "it"):
                parts = [(w, r) for w, r in parts] if code == "it" else parts
    if tail and code == "de" and len([r for _w, r in parts if r != "neg"]) > 1:
        if lem in ("lassen", "sehen", "hören", "helfen"):
            return _unsure("the substitute infinitive (hat springen lassen) not built")
        i = max(k for k, (_w, r) in enumerate(parts) if r != "neg")      # before the participle or infinitive
        parts = parts[:i] + [(tail, "stem")] + parts[i:]                 # ist Rad gefahren, wird Rad fahren
    elif tail:
        parts.append((tail, "stem"))
    form = " ".join(w for w, _ in parts).replace("' ", "'")
    return Form(form, not unsure_why, "table", tuple(parts), unsure_why)


# ------------------------------------------------------------------------------------------------ nouns
_TR_CASE = {"acc", "dat", "loc", "abl", "gen", "ins", "nom"}
_TR_POSS = {(1, "sg"): "1s", (2, "sg"): "2s", (3, "sg"): "3s", (1, "pl"): "1p", (2, "pl"): "2p", (3, "pl"): "3p"}


def _tr_noun_soft(stem):
    """The noun's stem before a vowel: the polysyllable's k after a vowel is ğ (çocuk: çocuğu), nk is ng (renk);
    p ç t: b c d, which loans refuse (saat: saati) and the table decides."""
    if not stem or _tr_syllables(stem) < 2 and not stem.endswith("nk"):
        return [stem]
    if stem.endswith("nk"):
        return [stem[:-1] + "g", stem]
    last = stem[-1]
    if last == "k" and _tr_endv(stem[:-1]):
        return [stem[:-1] + "ğ", stem]
    if last in "pçt":
        return [stem[:-1] + {"p": "b", "ç": "c", "t": "d"}[last], stem]
    return [stem]


_TR_FRONTED = str.maketrans("ıaou", "ieöü")


def _tr_variants(lemma, out):
    """What only the table may choose: su and ne take y before a vowel (suyun, neyi), and a loan keeps its front
    vowels after a back one (saat: saati, saatler; rol: rolü)."""
    more = []
    for o in out:
        if lemma in ("su", "ne") and o.startswith(lemma) and len(o) > len(lemma) and (o[len(lemma)] in _TR_VOWELS or o[len(lemma)] == "n"):
            rest = o[len(lemma):]
            if rest.startswith("n") and lemma == "su" and rest[1:2] in _TR_VOWELS:
                rest = rest[1:]                                  # sunun: suyun
            more.append(lemma + "y" + rest)
        if o.startswith(lemma):
            more.append(lemma + o[len(lemma):].translate(_TR_FRONTED))
    return [m for m in dict.fromkeys(more) if m not in out]


_TR_HARDEN = {"b": "p", "d": "t", "c": "ç", "ğ": "k"}


def _tr_compound_base(last):
    """The noun a compound's last word is the third-person possessive of (merkezi: merkez, makinesi: makine,
    sahibi: sahip, izi: iz), where tr.db has that noun; else None."""
    if len(last) < 3 or last[-1] not in "ıiuü":
        return None
    cands = []
    if last[-2] == "s" and _tr_endv(last[:-2]):
        cands.append(last[:-2])
    elif not _tr_endv(last[:-1]):
        b = last[:-1]
        cands.append(b)
        if b[-1] in _TR_HARDEN:
            cands.append(b[:-1] + _TR_HARDEN[b[-1]])
    for b in cands:
        if _entries("tr", b, "noun") and _I(b) == last[-1]:
            return b
    return None


def _tr_compound(lemma, head, last, base, f):
    """A compound whose last word holds the possessive (alışveriş merkezi): the case after the buffer n
    (merkezinde), the plural before the possessive (ayak izleri)."""
    n, case, poss = f.get("number", "sg"), f.get("case", "nom"), f.get("possessor")
    if poss:
        if tuple(poss) == (3, "sg") and case == "nom" and n == "sg":
            return Form(lemma, True, "rule", ((head, "stem"), (last, "noun")), "already its possessive")
        return _unsure("a compound's own possessor")
    w = base + "l" + _A(base) + "r" + _I(base + "l" + _A(base) + "r") if n == "pl" else last
    if case != "nom":
        I, A = _I(w), _A(w)
        suf = {"acc": "n" + I, "dat": "n" + A, "loc": "nd" + A, "abl": "nd" + A + "n", "gen": "n" + I + "n",
               "ins": "yl" + A}[case]
        w = w + suf
    form = head + " " + w
    return Form(form, True, "rule", ((head, "stem"), (w, "noun")), "a compound: the possessive's buffer n")


def _tr_noun(lemma, f):
    if " " in lemma:
        head, _, last = lemma.rpartition(" ")
        base = _tr_compound_base(last)
        c = _tr_compound(lemma, head, last, base, f) if base is not None else None
        r = _tr_noun(last, f)
        plain = Form(head + " " + r.form, r.sure, r.source, ((head, "stem"),) + r.parts, r.why) if r.form else r
        fs = _formset("tr", lemma, "noun")
        if len(fs) > 3:                  # the compound's own rows decide between the two readings
            for x in (c, plain):
                if x is not None and x.form and _plain(x.form) in fs:
                    return Form(x.form, True, "rule+table", x.parts, "")
            return _unsure("the compound's rows hold neither reading", (c or plain).form)
        if base is not None:
            return c                     # never the plain reading: göt deliği + -sI is «deliğisi»
        return plain
    n, case, poss = f.get("number", "sg"), f.get("case", "nom"), f.get("possessor")
    if case not in _TR_CASE:
        return _unsure("case %s" % case)
    cands = [lemma]
    if n == "pl":
        cands = [lemma + "l" + _A(lemma) + "r"]
    if poss:
        pk = _TR_POSS.get(tuple(poss)) if isinstance(poss, (tuple, list)) else None
        if pk is None:
            return _unsure("possessor %r" % (poss,))
        new = []
        for b in cands:
            I = _I(b)
            if pk == "3p":                                            # evleri: their house(s)
                new.append(b + _I(b) if n == "pl" else b + "l" + _A(b) + "r" + _I(b + "a" if _A(b) == "a" else b + "e"))
                continue
            elif _tr_endv(b):
                suf = {"1s": "m", "2s": "n", "3s": "s" + I, "1p": "m" + I + "z", "2p": "n" + I + "z"}[pk]
                new.append(b + suf)
            else:
                suf = {"1s": I + "m", "2s": I + "n", "3s": I, "1p": I + "m" + I + "z", "2p": I + "n" + I + "z"}[pk]
                for s in _tr_noun_soft(b) if n != "pl" else [b]:
                    new.append(s + suf)
        cands = new
    out = []
    third = bool(poss) and tuple(poss)[0] == 3
    for b in cands:
        I, A, D = _I(b), _A(b), _tr_D(b)
        v = _tr_endv(b)
        if case == "nom":
            out.append(b)
            continue
        if case in ("loc", "abl"):
            suf = D + A + ("" if case == "loc" else "n")
            out.append(b + ("n" if third else "") + suf)
            continue
        if case == "ins":
            out.append(b + ("y" if v else "") + "l" + A)
            continue
        buf = "n" if third else ("y" if v else "")
        if case == "gen":
            buf = "n" if v else ""
        vowel = {"acc": I, "dat": A, "gen": I + "n"}[case]
        if v or third:
            out.append(b + buf + vowel)
        else:
            for s in (_tr_noun_soft(b) if not poss and n != "pl" else [b]):
                out.append(s + vowel)
    # a final p ç t before a vowel: kitap kitabı but saat saati; with no table to say, not sure
    ambiguous = len(set(out)) > 1 and lemma[-1:] in "pçt"
    if case == "ins":
        # tr.db lists no instrumental (-lA is written onto the word from ile): the table is not asked, the harmony
        # is the table's locative's where it has one (saatte: saatle)
        form = out[0]
        fs = _formset("tr", lemma, "noun")
        loc = [x for x in fs if x.startswith(lemma) and x[len(lemma):] in ("da", "de", "ta", "te")]
        if loc and not poss and n != "pl":
            form = lemma + ("y" if _tr_endv(lemma) else "") + "l" + loc[0][-1]
        return Form(form, True, "rule", ((form, "noun"),), "")
    out += _tr_variants(lemma, out)
    form, source, sure = _checked("tr", lemma, "noun", out, not ambiguous)
    return Form(form, bool(sure), source, ((form, "noun"),), "")


def _fa_noun(lemma, f):
    lemma = _fa_joiners(_unmarked(lemma))
    n, case, poss = f.get("number", "sg"), f.get("case", "nom"), f.get("possessor")
    b = lemma
    if n == "pl":
        b = lemma + ZWNJ + "ها"
    if poss:
        pk = _TR_POSS.get(tuple(poss)) if isinstance(poss, (tuple, list)) else None
        if pk is None:
            return _unsure("possessor %r" % (poss,))
        end = {"1s": "م", "2s": "ت", "3s": "ش", "1p": "مان", "2p": "تان", "3p": "شان"}[pk]
        one = pk[1] == "s"
        if b.endswith("ه") and not b.endswith(("اه", "وه")):
            b = b + ZWNJ + ("ا" if one else "") + end                # خانه‌ام، خانه‌مان
        elif b.endswith(("ا", "و")):
            b = b + "ی" + end                                          # موهایم، پایش
        elif b.endswith("ی"):
            b = b + ZWNJ + ("ا" if one else "") + end                # صندلی‌ام، صندلی‌مان
        else:
            b = b + end                                                # کتابم، شوهرش
    if case == "acc":
        b = b + " را"
    elif case not in ("nom",):
        return _unsure("Persian marks no %s on the noun: a preposition does" % case)
    if f.get("definite") is False and not poss and case == "nom":
        b = b + (ZWNJ + "ای" if b.endswith("ه") else "ی")
    fs = _formset("fa", lemma, "noun")
    sure = True
    src = "rule"
    if fs and _plain(b.split(" ")[0]) in fs:
        src = "rule+table"
    return Form(b, sure, src, ((b, "noun"),), "")


def _table_noun(code, lemma, f):
    n, case = f.get("number", "sg"), f.get("case", "nom")
    if code == "de":
        if n == "sg" and case in ("nom", "acc"):
            return Form(lemma, True, "table", ((lemma, "noun"),))
        want = {"gen": "genitive", "dat": "dative", "nom": "nominative", "acc": "accusative"}.get(case)
        if want is None:
            return _unsure("case %s" % case)
        tags = frozenset((want, "plural" if n == "pl" else "singular"))
        form, _k = _table_form("de", lemma, tags, ("diminutive",), pos="noun")
        if not form and n == "sg" and case == "dat":
            return Form(lemma, True, "rule", ((lemma, "noun"),))
        if not form and n == "pl" and case in ("nom", "acc", "gen"):
            form, _k = _table_form("de", lemma, frozenset(("plural",)), ("diminutive", "dative"), pos="noun")
        if not form and case == "gen" and n == "sg":
            form, _k = _table_form("de", lemma, frozenset(("genitive",)), ("diminutive", "plural"), pos="noun")
        if not form:
            return _unsure("no %s row" % case)
        return Form(form, True, "table", ((form, "noun"),))
    if case not in ("nom", "acc"):
        return _unsure("%s marks case with a preposition" % code)
    if n == "sg":
        return Form(lemma, True, "table", ((lemma, "noun"),))
    form, _k = _table_form(code, lemma, frozenset(("plural",)), ("diminutive", "augmentative"), pos="noun")
    if not form:
        return _unsure("no plural row")
    return Form(form, True, "table", ((form, "noun"),))


# ------------------------------------------------------------------------------------------------ articles
def _sense_gender(code, noun_lemma):
    """The gender the noun's senses are tagged with (de.db Welt: feminine; Bett: mixed,neuter), where every tagged
    sense of its first entry that has one says the same -> m, f, n or None."""
    c = _db(code)
    if c is None:
        return None
    try:
        rows = c.execute("SELECT sense_tags FROM entry WHERE headword = ? AND pos = 'noun' ORDER BY id LIMIT 1",
                         (noun_lemma,)).fetchall()
    except sqlite3.Error:
        return None
    seen = set()
    for (tags,) in rows:
        for line in (tags or "").split("\n"):
            g = {t for t in line.split(",") if t in ("masculine", "feminine", "neuter")}
            if len(g) == 1:
                seen.add(next(iter(g))[0])
            elif len(g) > 1:
                return None
    return next(iter(seen)) if len(seen) == 1 else None


def gender(code, noun_lemma):
    """The noun's gender by the learner language's own dictionary (the gender its plural row is filed under: fr
    «maisons: feminine, plural», de «Teichen: dative, masculine, plural»), else en.db's translation rows
    (glosslexicon.gender) -> m, f, n or None; both sources must agree where both speak.  First of all the gender its
    senses are tagged with (de.db's sense_tags)."""
    tagged = _sense_gender(code, noun_lemma)
    if tagged:
        return tagged
    own = set()
    for eid, _h in _entries(code, noun_lemma, "noun"):
        for form, note in _rows(code, eid):
            t = _tags(note)
            if "plural" in t and not (t & {"diminutive", "augmentative", "slang", "obsolete"}):
                g = t & {"masculine", "feminine", "neuter"}
                if len(g) == 1:
                    own.add(next(iter(g))[0])
                elif len(g) > 1:
                    own.update(x[0] for x in g)
    other = None
    try:
        import glosslexicon
        other = glosslexicon.gender(code, noun_lemma)
    except Exception:          # noqa: BLE001  no en.db: the own dictionary alone
        other = None
    if len(own) == 1:
        g = next(iter(own))
        return g if other in (None, g) else None
    if len(own) > 1:
        return other if other in own else None
    return other


# the case a German preposition governs; the two-way ones (an, auf, in …) take the dative for a place and the
# accusative for a direction, which the English does not always say: None, and the article is unsure
_DE_PREP_CASE = {**{p: "dat" for p in ("aus", "bei", "mit", "nach", "seit", "von", "zu", "gegenüber", "außer", "ab")},
                 **{p: "acc" for p in ("durch", "für", "gegen", "ohne", "um", "bis", "entlang")},
                 **{p: "gen" for p in ("wegen", "während", "trotz", "statt", "anstatt", "innerhalb", "außerhalb")}}
_DE_TWO_WAY = {"an", "auf", "hinter", "in", "neben", "über", "unter", "vor", "zwischen"}
# verbs whose object is in the dative (versichern: «versicherte der Ärztin», de 64/69)
_DE_DAT_VERBS = {"helfen", "danken", "folgen", "gehören", "gefallen", "antworten", "begegnen", "gratulieren",
                 "vertrauen", "verzeihen", "widersprechen", "zuhören", "zustimmen", "schaden", "nützen", "drohen",
                 "versichern", "gehorchen", "fehlen", "passen", "schmecken", "ähneln", "imponieren"}


def de_case(after=None, verb=None, relation=None):
    """The case of a German noun phrase: the preposition before it governs it, else the verb its object belongs
    to (the dative verbs), else the relation (nsubj nominative, obj accusative, iobj dative) -> case or None."""
    a = (after or "").casefold()
    if a:
        return _DE_PREP_CASE.get(a)
    if relation in ("obj",) and (verb or "") in _DE_DAT_VERBS:
        return "dat"
    return {"nsubj": "nom", "nsubj:pass": "nom", "obj": "acc", "iobj": "dat"}.get(relation)


def article(code, noun_lemma, features):
    """The article of `noun_lemma` in the learner's language: features {"definite": True|False, "number": sg|pl,
    "case": nom|acc|dat|gen (de), "before": the word it stands before (elision), "after": the preposition before
    it (du, al, zum), "verb" and "relation" (de: the case the verb or the relation gives, see de_case), "gender":
    given (glossphrase.agree's own: the lexicon's or the translation's), "gender_guessed": True where that gender
    is agree's masculine fallback (then the article is unsure)}."""
    if not FORMS:
        return _unsure("FORMS is off")
    code = code.split(".")[0]
    if code not in ("fr", "es", "ca", "it", "de"):
        return _unsure("%s: no article here" % code)
    import glossphrase
    g = features.get("gender") or gender(code, noun_lemma)
    n = features.get("number", "sg")
    key = "the" if features.get("definite", True) else "a"
    if code == "it":
        r = _it_article(noun_lemma, g, n, key == "the", features.get("before") or noun_lemma)
        return _it_article_after(r.form, features.get("after")) if r.form else r
    case = features.get("case")
    if code == "de" and case is None:
        if (features.get("after") or "").casefold() in _DE_TWO_WAY:
            return _unsure("%s: the dative for a place, the accusative for a direction" % features["after"])
        case = de_case(features.get("after"), features.get("verb"), features.get("relation"))
    form = glossphrase.determiner(code, key, g, n, case, features.get("before") or noun_lemma)
    if form is None or (form == "" and not (code == "de" and key == "a" and n == "pl")):
        return _unsure("the noun's gender is not known")
    out = _contracted(code, form, features.get("after"))
    if features.get("gender_guessed") and not features.get("gender") is None and out.sure:
        return Form(out.form, False, out.source, out.parts, "the gender is agree's masculine fallback")
    return out


# a preposition and the article written as one word: the Form's one part stands for both
_JOIN = {"fr": {("de", "le"): "du", ("de", "les"): "des", ("à", "le"): "au", ("à", "les"): "aux"},
         "es": {("de", "el"): "del", ("a", "el"): "al"},
         "ca": {("de", "el"): "del", ("de", "els"): "dels", ("a", "el"): "al", ("a", "els"): "als",
                ("per", "el"): "pel", ("per", "els"): "pels"},
         "de": {("in", "dem"): "im", ("in", "das"): "ins", ("an", "dem"): "am", ("an", "das"): "ans",
                ("zu", "dem"): "zum", ("zu", "der"): "zur", ("von", "dem"): "vom", ("bei", "dem"): "beim"},
         "it": {(p, a): j + s for p, j in (("di", "de"), ("a", "a"), ("da", "da"), ("in", "ne"), ("su", "su"))
                for a, s in (("il", "l"), ("lo", "llo"), ("la", "lla"), ("l'", "ll'"), ("i", "i"), ("gli", "gli"),
                             ("le", "lle"))}}


def _contracted(code, form, after):
    if after:
        j = _JOIN.get(code, {}).get(((after or "").casefold(), form))
        if j:
            return Form(j, True, "rule", ((j, "preposition+article"),), "the preposition %s holds it" % after)
        a = (after or "").casefold()
        return Form(a + " " + form, True, "table", ((a, "preposition"), (form, "article")))
    return Form(form, True, "table", ((form, "article"),))


def _it_article(noun, g, n, definite, before):
    if g is None:
        return _unsure("the noun's gender is not known")
    s_imp = re.match(r"^(s[bcdfgklmnpqrstvz]|z|gn|ps|pn|x|y|i[aeiou])", before, re.I)
    vow = re.match(r"^[aeiouhàèéìòù]", before, re.I)
    if definite:
        if g in ("m", "n"):
            f = ("gli" if n == "pl" and (s_imp or vow) else "i" if n == "pl" else
                 "l'" if vow else "lo" if s_imp else "il")
        else:
            f = "le" if n == "pl" else ("l'" if vow else "la")
    else:
        if n == "pl":
            f = ("degli" if (s_imp or vow) else "dei") if g in ("m", "n") else "delle"
        elif g in ("m", "n"):
            f = "uno" if s_imp else "un"
        else:
            f = "un'" if vow else "una"
    return Form(f, True, "rule", ((f, "article"),))


def _it_article_after(form, after):
    return _contracted("it", form, after)


# ------------------------------------------------------------------------------------------------ the public calls
def finite(code, lemma, features):
    """The learner language's verb `lemma` in the form `features` asks (see en_features) -> Form."""
    if not FORMS:
        return _unsure("FORMS is off")
    code = (code or "").split(".")[0]
    if not lemma or not features:
        return _unsure("no lemma or no features")
    if code in INVARIANT:
        return Form(lemma, True, "invariant", ((lemma, "finite"),), "Chinese has no finite form; aspect is a word")
    if code not in BUILT:
        return _unsure("%s is not built" % code)
    cl = features.get("clause")
    if cl == "if" and features.get("tense") == "past" and features.get("aspect") in ("perf", "perfprog") \
            and code != "fr":
        return _unsure("if I had known: a counterfactual (hätte gewusst, hubiera sabido, bilseydim, می‌دانستم)")
    if cl == "until" and code != "de":
        if code != "fa" or features.get("tense") != "pres":
            return _unsure("until / before: the subjunctive or a verbal noun, not built for %s" % code)
        features = dict(features, mood="subj")                    # تا برگردد
    if code == "fa" and cl == "comp":                             # Persian reports in the speaker's own tense
        t, a, m = features.get("tense"), features.get("aspect"), features.get("mood")
        if m == "cond":
            features = dict(features, mood="ind", tense="fut")        # he said he would speak: صحبت خواهد کرد
        elif t == "futpast":
            features = dict(features, tense="futpres")                # was going to tell: می‌خواهد بگوید
        elif t == "past" and a == "perf":
            features = dict(features, tense="pres")                   # they'd got: گرفته‌اند
    if code == "fa" and _unmarked((lemma or "").strip()) in FA_EXPERIENCER and features.get("person") and \
            not features.get("experiencer_done"):
        r = finite(code, lemma, dict(features, person=3, number="sg", experiencer_done=True))
        if not r or not r.sure:
            return r
        form = _fa_clitic(r.form, features)
        first, rest = form.split(" ", 1) if " " in form else (form, "")
        return Form(form, True, r.source, ((first, "stem"), (rest, "finite")) if rest else r.parts,
                    r.why + "; the person a clitic on the first piece, the verb third person (یادم می‌آید)")
    if (lemma or "").strip().split(" ")[0].casefold() in EXPERIENCER_VERBS.get(code, ()) and \
            features.get("person") != 3:
        return _unsure("%s: the English subject is the experiencer, a pronoun before a third-person verb "
                       "(mi piaceva, me gusta)" % lemma)
    if features.get("modal") and features.get("aspect") in ("perf", "perfprog"):
        return modal_perfect(code, lemma, features)       # must have gone: never «must go»
    if code == "tr":
        return _tr_finite(lemma.strip(), features)
    if code == "fa":
        return _fa_finite(lemma, features)
    lemma = lemma.strip()
    if features.get("tense") in ("fut", "futpast") and lemma.casefold() in {"de": ("werden",), "fa": ("خواستن",),
                                                                       "ca": ("anar",)}.get(code, ()):
        return _unsure("the future's own auxiliary as the lemma (going to play: «werden werden»)")
    pk = features.get("past_kind")
    if pk and features.get("tense") == "past" and features.get("aspect", "simple") == "simple":
        features = dict(features, **{"ps": {"narrative": True}, "pret": {"narrative": True},
                                     "impf": {"aspect": "prog"},
                                     "pc": {"tense": "pres", "aspect": "perf"}}[pk])
    if features.get("refl") and code in _REFL and _reflexive_base(code, lemma) is None:
        r = {"fr": ("s'" if re.match(r"^[aeiouyhéèêâîôû]", lemma, re.I) else "se ") + lemma, "es": lemma + "se",
             "ca": lemma + "-se"}[code]
        if _reflexive_base(code, r):
            lemma = r                                             # flung himself: se jeter; afeitarse
    out = _romance(code, lemma, features) if code != "de" or not features.get("refl") else _de_refl(lemma, features)
    out = _particles(code, lemma, out, features)
    if out.form and out.sure and features.get("past_kind"):
        return out                                  # the translation's own verb said which past
    if out.form and out.sure and code in _ASPECT_BLIND and features.get("tense") == "past" and \
            features.get("aspect", "simple") == "simple" and features.get("mood", "ind") == "ind":
        return Form(out.form, False, out.source, out.parts,
                    "English's simple past does not say perfective or imperfective (prit / prenait, pude / podía)")
    return out


# where the learner's past must choose an aspect English does not mark: FORMS-TESTS fr, perfective right 3 of 9
_ASPECT_BLIND = {"fr", "es", "ca", "it"}


_DE_SICH = ("mich", "dich", "sich", "uns", "euch", "sich")
_PROVERB = {"fr": ("faire", "le"), "es": ("hacer", "lo"), "ca": ("fer", "ho"), "de": ("tun", "es")}
_YET = {"fr": ("pas", "pas encore"), "es": ("no", "todavía no"), "ca": ("no", "encara no"), "de": ("nicht", "noch nicht")}


def _de_refl(lemma, f):
    inner = _romance(code="de", lemma=lemma, f=f)
    if not inner.form:
        return inner
    slot = _slot(f)
    i = next(i for i, (_w, r) in enumerate(inner.parts) if r in ("finite", "aux"))
    parts = list(inner.parts[:i + 1]) + [(_DE_SICH[slot if slot is not None else 2], "pronoun")] + \
        list(inner.parts[i + 1:])
    return Form(_join(parts), inner.sure, inner.source, tuple(parts), inner.why)


def _particles(code, lemma, out, f):
    """yet with not (noch nicht, pas encore, todavía no) and the pro-verb's object (lo hizo, l'a fait, tat es)."""
    if not out.form:
        return out
    parts = list(out.parts)
    if f.get("yet") and f.get("neg") and code in _YET:
        was, now = _YET[code]
        parts = [(now if (r == "neg" and w == was) else w, r) for w, r in parts]
    if f.get("proverb") and code in _PROVERB and lemma == _PROVERB[code][0]:
        pron = _PROVERB[code][1]
        i = next(i for i, (_w, r) in enumerate(parts) if r in ("finite", "aux"))
        if code == "de":
            parts.insert(i + 1, (pron, "pronoun"))
        else:
            if code == "fr" and re.match(r"^[aeiouyhéèêâîôû]", parts[i][0], re.I):
                pron = "l'"
            parts.insert(i, (pron, "pronoun"))
    if parts == list(out.parts):
        return out
    return Form(_join(parts), out.sure, out.source, tuple(parts), out.why)


def noun(code, lemma, features):
    """The noun `lemma` in the number, case and possessor `features` asks: {"number": sg|pl, "case": nom|acc|dat|
    loc|abl|gen|ins, "possessor": (person, number), "definite": bool} -> Form."""
    if not FORMS:
        return _unsure("FORMS is off")
    code = (code or "").split(".")[0]
    if not lemma:
        return _unsure("no lemma")
    features = features or {}
    if code in INVARIANT:
        return Form(lemma, True, "invariant", ((lemma, "noun"),), "Chinese marks no number or case on the noun")
    if code == "tr":
        return _tr_noun(lemma.strip(), features)
    if code == "fa":
        return _fa_noun(lemma, features)
    if code in ("fr", "es", "ca", "it", "de"):
        if features.get("possessor"):
            return _unsure("%s: the possessive is a determiner (glossphrase.determiner)" % code)
        return _table_noun(code, lemma.strip(), features)
    return _unsure("%s is not built" % code)


_FA_FOLD = str.maketrans({"\u064a": "\u06cc", "\u0649": "\u06cc", "\u0643": "\u06a9", "\u0623": "\u0627",
                          "\u0625": "\u0627"})


def past_in_translation(code, lemma, translation):
    """Which past the sentence's translation gives `lemma` (fr, es, ca): a word of the translation that is one of
    its table's rows -> "ps" (passé simple), "pret" (es pretérito, ca va + infinitive), "impf" (imperfect), "pc"
    (passé composé, pretérito perfecto: the auxiliary before the participle), or None where the translation does
    not use the verb."""
    code = (code or "").split(".")[0]
    if code not in ("fr", "es", "ca", "it") or not translation:
        return None
    toks = [t.casefold() for t in re.findall(r"[\w'’-]+", translation)]
    toks = [t.split("'")[-1].split("’")[-1] for t in toks]
    base = _reflexive_base(code, lemma) or lemma
    rows = {}
    for eid, _h in _entries(code, base, "verb"):
        for form, note in _rows(code, eid):
            rows.setdefault((form or "").casefold(), set()).update(_tags(note))
    aux = {"fr": ("ai", "as", "a", "avons", "avez", "ont", "suis", "es", "est", "sommes", "êtes", "sont"),
           "es": ("he", "has", "ha", "hemos", "habéis", "han"), "ca": ("he", "has", "ha", "hem", "heu", "han"),
           "it": ("ho", "hai", "ha", "abbiamo", "avete", "hanno", "sono", "sei", "è", "siamo", "siete")}[code]
    va = ("vaig", "vas", "va", "vam", "vau", "van", "vàrem", "vàreu", "varen")
    for i, t in enumerate(toks):
        tags = rows.get(t)
        if not tags and not (code == "ca" and t == base.casefold()):
            continue
        prev = toks[i - 1] if i else ""
        prev2 = toks[i - 2] if i > 1 else ""
        if code == "ca" and (prev in va or prev2 in va) and t == base.casefold():
            return "pret"
        if not tags:
            continue
        if "participle" in tags and "past" in tags and (prev in aux or prev2 in aux):
            return "pc"
        if "imperfect" in tags and "subjunctive" not in tags:
            return "impf"
        if code in ("fr", "it") and "historic" in tags:
            return "ps"                                 # passé simple, passato remoto
        if code in ("es", "ca") and "preterite" in tags:
            return "pret"
    return None


def witnessed(code, lemma, translation):
    """Does the sentence's `translation` use `lemma` in some inflected form?  The stem at a word's start (tr:
    adamla, aldıklarını, yürüyüşlerden, duruyordu; the t, k, p, ç softened before a vowel), a Persian verb's
    present or past stem inside a word (می‌گفت, بگوید) with its compound's other words just before it, a noun at
    a word's start (مهمانی‌های).  The forms' side of the witness (core's glossuses.uses reads only what the
    dictionary lemmatises); True / False."""
    return bool(witness_spans(code, lemma, translation))


_LIGHT = {"tr": {"olmak", "etmek", "eylemek", "yapmak"}, "fa": {"کردن", "شدن", "بودن", "داشتن", "دادن", "زدن"},
          "de": {"sein", "haben", "werden", "machen"}, "fr": {"être", "avoir", "faire"},
          "es": {"ser", "estar", "haber", "hacer"}, "ca": {"ser", "estar", "haver", "fer"}}
_EN_LIGHT = {"be", "have", "do", "make", "get", "let", "will", "go", "come", "take", "give", "put", "can", "may",
             "must", "shall", "would", "could", "should", "might", "seem", "become", "keep"}


def senses(code, english):
    """The learner language's verbs that are a sense of the English verb in ANY dictionary here: en.db's
    translation rows (say: demek, söylemek) and the own-language dictionary's English senses (tr.db: yemin etmek
    "to swear", fa.db: فریاد زدن "to yell, shout").  -> frozenset; none for English's light verbs."""
    code = (code or "").split(".")[0]
    e = (english or "").casefold().strip()
    if not e or e in _EN_LIGHT:
        return frozenset()
    out = set()
    en = _db("en")
    if en is not None:
        try:
            for (w,) in en.execute("SELECT t.word FROM entry e JOIN translation t ON t.entry_id = e.id WHERE "
                                   "e.headword = ? AND e.pos = 'verb' AND t.lang = ?", (e, code)):
                w = re.sub(r"\s*\([^)]*\)", "", w or "").strip()
                if w:
                    out.add(w)
        except Exception:               # noqa: BLE001
            pass
    out |= _own_senses(code).get(e, set())
    return frozenset(x for x in out if x not in _LIGHT.get(code, ()) and _LEMMA_LIKE.match(x))


def _own_senses(code):
    """English verb -> {own verbs} of dict/<code>.db as it is now (_own_senses_read)."""
    _fresh(code)
    return _own_senses_read(code)



@functools.lru_cache(maxsize=16)
def _own_senses_read(code):
    """English verb -> {own verbs} from dict/<code>.db's verb senses: each "to X, Y; to Z" item of one or two
    words, its first word the English verb (to shout, yell suddenly: shout, yell)."""
    out = {}
    db = _db(code)
    if db is None:
        return out
    try:
        rows = db.execute("SELECT headword, sense FROM entry WHERE pos = 'verb'").fetchall()
    except Exception:                   # noqa: BLE001
        return out
    for head, sense in rows:
        for line in (sense or "").split("\n"):
            line = re.sub(r"\([^)]*\)", "", line)
            for item in re.split(r"[,;]", line):
                ws = item.strip().casefold().split()
                if ws[:1] == ["to"]:
                    ws = ws[1:]
                if 1 <= len(ws) <= 2 and ws[0].isalpha():
                    out.setdefault(ws[0], set()).add(head)
    return out


_TR_CASE_SUFFIX = re.compile(r"(d[ae]n|t[ae]n|n[ae]|y?[ae]|d[ae]|t[ae]|y?l[ae])$")   # -DAn, -(y)A, -DA, -(y)lA
_TR_POSS_CASE = re.compile(r"(ım|im|um|üm|m|ın|in|un|ün|n|ımız|imiz|umuz|ümüz|ınız|iniz|unuz|ünüz)"
                          r"(d[ae]n|t[ae]n|[ae]|d[ae]|t[ae]|l[ae])$")


def tr_case_from_translation(lemma, translation, taken=()):
    """The Turkish noun as the `translation` inflects it, where it holds `lemma` once with a case ending the
    preposition's word can give way to (-DAn, -(y)A, -DA, -(y)lA): (text, (start, end)), else None.  A genitive or
    the bare noun is no answer: a postposition or a compound follows it (suyun üstünde, hukuk meselesi), and
    today's rule decides those."""
    if " " in (lemma or "").strip():
        return None
    spans = [st for st in witness_spans("tr", lemma, translation)
             if not any(a < st[1] and st[0] < b for a, b in taken)]
    if len(spans) != 1:
        return None
    st = spans[0]
    text = translation[st[0]:st[1]]
    low = _unmarked(text).casefold()
    if low == _unmarked(lemma).casefold() or not _TR_CASE_SUFFIX.search(low) or len(low) <= len(lemma):
        return None
    if text[:1].isupper() and not lemma[:1].isupper():
        text = {"I": "ı", "İ": "i"}.get(text[0], text[0].lower()) + text[1:]    # the sentence's first word
    return text, st


# A NOUN AS THE TRANSLATION WRITES IT, per gloss language: the words around the noun that carry its marking
_ART = {
    "de": "der die das dem den des ein eine einem einen einer eines kein keine keinem keinen keiner keines mein meine "
          "meinem meinen meiner meines dein deine deinem deinen deiner deines sein seine seinem seinen seiner seines "
          "ihr ihre ihrem ihren ihrer ihres unser unsere unserem unseren unserer unseres euer eure eurem euren "
          "im am zum zur vom beim ins ans aufs",
    "fr": "le la les l un une des du au aux mon ma mes ton ta tes son sa ses notre nos votre vos leur leurs",
    "es": "el la los las un una unos unas al del mi mis tu tus su sus nuestro nuestra nuestros nuestras",
    "ca": "el la els les l un una uns unes al als del dels pel pels meu meva meus meves seu seva seus seves",
    "it": "il lo la i gli le l un uno una del dello della dei degli delle dell al allo alla ai agli alle all nel "
          "nello nella nei negli nelle nell sul sullo sulla sui sugli sulle sull dal dallo dalla dai dagli dalle "
          "dall col mio mia miei mie tuo tua tuoi tue suo sua suoi sue nostro nostra nostri nostre vostro vostra "
          "vostri vostre loro",
}
_ART = {g: frozenset(v.split()) for g, v in _ART.items()}
_CONTRACTED = {"de": {"im", "am", "zum", "zur", "vom", "beim", "ins", "ans", "aufs"}, "fr": {"du", "au", "aux", "des"},
               "es": {"al", "del"}, "ca": {"al", "als", "del", "dels", "pel", "pels"},
               "it": {"del", "dello", "della", "dei", "degli", "delle", "dell", "al", "allo", "alla", "ai", "agli",
                      "alle", "all", "nel", "nello", "nella", "nei", "negli", "nelle", "nell", "sul", "sullo", "sulla",
                      "sui", "sugli", "sulle", "sull", "dal", "dallo", "dalla", "dai", "dagli", "dalle", "dall",
                      "col"}}
_POSS_ART = {"de": {"mein", "dein", "sein", "ihr", "unser", "euer"}, "fr": {"mon", "ma", "mes", "ton", "ta", "tes",
             "son", "sa", "ses", "notre", "nos", "votre", "vos", "leur", "leurs"},
             "es": {"mi", "mis", "tu", "tus", "su", "sus", "nuestro", "nuestra", "nuestros", "nuestras"},
             "ca": {"meu", "meva", "meus", "meves", "teu", "teva", "teus", "teves", "seu", "seva", "seus", "seves",
                    "nostre", "nostra", "nostres", "vostre", "vostra", "vostres"},
             "it": {"mio", "mia", "miei", "mie", "tuo", "tua", "tuoi", "tue", "suo", "sua", "suoi", "sue", "nostr",
                    "vostr", "loro"}}
_TRANSL_PREPS = {     # the translation's prepositions that may stand before an article
    "de": set("in an auf zu von mit bei aus nach für über unter vor hinter neben zwischen durch gegen ohne um seit "
              "während wegen".split()),
    "fr": set("à de dans sur sous avec pour par sans chez vers entre contre devant derrière".split()),
    "es": set("a de en con por para sin sobre bajo entre hacia hasta desde contra".split()),
    "ca": set("a de en amb per sense sobre sota entre cap fins des contra".split()),
    "it": set("a di in con per su da tra fra senza".split())}
_HI_POST = {"में", "से", "को", "का", "की", "के", "पर", "ने", "तक"}
_FA_POSS = ("مان", "تان", "شان", "م", "ت", "ش")
NOUN_TAKE = {"tr", "fa", "de", "fr", "es", "ca", "it", "ar", "hi", "ja"}
TAKE_ALWAYS = {"ja", "zh", "ar", "hi"}   # no finite: a witnessed verb, too, as the translation writes it
_PREP_OF = {    # a contraction -> its preposition; a genitive article that says English «of» by itself
    "de": {"im": "in", "ins": "in", "am": "an", "ans": "an", "zum": "zu", "zur": "zu", "vom": "von", "beim": "bei",
           "aufs": "auf"},
    "fr": {"du": "de", "des": "de", "au": "à", "aux": "à"}, "es": {"al": "a", "del": "de"},
    "ca": {"al": "a", "als": "a", "del": "de", "dels": "de", "pel": "per", "pels": "per"},
    "it": {**{x: "di" for x in ("del", "dello", "della", "dei", "degli", "delle", "dell")},
           **{x: "a" for x in ("al", "allo", "alla", "ai", "agli", "alle", "all")},
           **{x: "in" for x in ("nel", "nello", "nella", "nei", "negli", "nelle", "nell")},
           **{x: "su" for x in ("sul", "sullo", "sulla", "sui", "sugli", "sulle", "sull")},
           **{x: "da" for x in ("dal", "dallo", "dalla", "dai", "dagli", "dalle", "dall")}, "col": "con"}}
_DE_GENITIVE = {"des", "eines", "meines", "deines", "seines", "ihres", "unseres", "eures", "keines"}
_INDEF = {"de": ("ein", "eine", "einem", "einen", "einer", "eines"), "fr": ("un", "une"), "es": ("un", "una", "unos", "unas"),
          "ca": ("un", "una", "uns", "unes"), "it": ("un", "uno", "una")}
_DE_ENDINGS = ("", "e", "n", "en", "s", "es", "er", "ern", "ns", "ens", "nen")


_ADJ_AGREE = {"fr", "es", "ca", "it", "de", "ar", "hi"}


def _adjective_crosses(code, words, kids, alone, chunk, j, translation, st):
    """True where an adjective of the noun at j, in its chunk, stands on one side of it in English and its agreeing
    form on the other in the translation (the solitary traveller: el viajero solitario): a noun take would keep
    English's order, which the line, saying the two as the translation does, had not."""
    for k in kids:
        if (k.relation or "") != "amod":
            continue
        ja = alone(k.id)
        if ja is None or chunk(ja) != chunk(j):
            continue
        got_a = adjective_from_translation(code, words[ja].get("equivalent") or "", translation, st)
        a = _near_at(translation, got_a, st) if got_a else None
        if a and (ja < j) != (a[0] < st[0]):
            return True
    return False


def _near_at(translation, text, near):
    """Where `text` stands in the `translation`, the occurrence nearest the stretch `near`: [start, end] or None."""
    hits = [m.start() for m in re.finditer(r"(?<!\w)" + re.escape(text) + r"(?!\w)", translation or "")]
    if not hits:
        return None
    a = min(hits, key=lambda h: min(abs(h - near[0]), abs(h - near[1])))
    return [a, a + len(text)]


def adjective_from_translation(code, lemma, translation, near):
    """An adjective of a noun taken from the translation, as the translation writes it, so that it agrees with
    that noun in gender, number (and German case): the one word within three words of the noun's stretch `near`
    that is the lemma with an agreement ending (público -> pública, public -> publique, öffentlich ->
    öffentlichen).  None where it is not there, is there twice, or the language does not inflect it."""
    if code not in _ADJ_AGREE or not lemma or " " in lemma.strip() or not translation:
        return None
    lem = _unmarked(lemma).casefold()
    stem = lem[:-1] if code in ("es", "it", "ca", "fr") and lem[-1:] in "oaeis" and len(lem) > 3 else lem
    if code == "ar":
        stem = lem[:-1] if lem.endswith("ة") else lem
    toks = [(m.start(), m.end(), _unmarked(m.group()).casefold()) for m in _WORD.finditer(translation)]
    at = [k for k, t in enumerate(toks) if t[0] < near[1] and t[1] > near[0]]
    if not at:
        return None
    lo, hi = max(0, at[0] - 3), min(len(toks), at[-1] + 4)
    if code == "ar":
        ok = lambda t: t in (lem, stem + "ة", "ال" + lem, "ال" + stem + "ة") or t.startswith(("ال" + stem, stem)) and len(t) - len(stem) <= 4
    elif code == "hi":
        ok = lambda t: t == lem or (len(lem) > 2 and t[:-1] == lem[:-1] and t[-1:] in "ाीे")
    elif code == "de":
        ok = lambda t: t in tuple(lem + e for e in ("", "e", "en", "er", "es", "em"))
    elif code == "fr":                  # its last consonant may change: public publique, blanc blanche, vif vive
        ok = lambda t: (t.startswith(stem) and len(t) - len(stem) <= 3) or \
            (len(lem) >= 4 and t.startswith(lem[:-1]) and len(t) - len(lem) + 1 <= 4)
    else:
        ok = lambda t: t.startswith(stem) and len(t) - len(stem) <= 3
    hits = [k for k in range(lo, hi) if k not in at and ok(toks[k][2])]
    if len(hits) != 1:
        return None
    return translation[toks[hits[0]][0]:toks[hits[0]][1]]


# WHAT A CASE ENDING (or a postposition, a prefix) SAYS of the English prepositions: a taken noun silences the
# English preposition only where its own marking says that preposition's meaning (akıntıya says no «against»)
CASE_SAYS = {
    "tr": {"dat": {"to", "into", "onto", "toward", "towards", "for"}, "loc": {"in", "at", "on", "inside", "within",
           "during", "among"}, "abl": {"from", "out", "off", "than", "through", "of"}, "ins": {"with", "by"}},
    "hi": {"में": {"in", "into", "inside", "at", "among", "within"}, "पर": {"on", "at", "upon", "onto"},
           "से": {"from", "with", "by", "than", "since", "through"}, "को": {"to"}, "तक": {"until", "till", "to"},
           "का": {"of"}, "के": {"of"}, "की": {"of"}},
    "ar": {"ب": {"with", "by", "in", "at"}, "ل": {"for", "to"}, "ك": {"like", "as"}},
    "ja": {"に": {"to", "at", "in", "into", "on", "onto", "for"}, "へ": {"to", "toward", "towards", "into"},
           "で": {"at", "in", "by", "with", "on"}, "から": {"from", "since", "out", "off"},
           "まで": {"until", "till", "to", "up"}, "と": {"with"}, "より": {"than"}, "の": {"of"}},
}
_JA_ROLE_PARTICLE = {"を": ("obj",), "が": ("nsubj", "nsubj:pass"), "は": ("nsubj", "nsubj:pass")}
_OBJECT_MARKER = {"fa": "را"}          # an object marker belongs to the verb's object only
_ELIDED_FULL = {"fr": {"m": "le", "f": "la"}, "ca": {"m": "el", "f": "la"}, "it": {"m": "il", "f": "la"}}
_VOWEL_START = re.compile(r"^[aeiouyhàâäéèêëîïôöùûüœæíóúAEIOUYHÀÂÉÈÊÎÔÛÍÓÚ]")


def _tr_case_of(text):
    low = _unmarked(text).casefold()
    if re.search(r"(d[ae]n|t[ae]n)$", low):
        return "abl"
    if re.search(r"y?l[ae]$", low):
        return "ins"
    if re.search(r"(d[ae]|t[ae])$", low):
        return "loc"
    return "dat"


def case_says(code, mark, en_prep):
    """Does the gloss language's case / postposition / prefix `mark` say the English preposition `en_prep`?
    None of English (no preposition) -> True; a language or mark without data -> True (today's rule)."""
    if not en_prep:
        return True
    table = CASE_SAYS.get(code)
    if not table or mark not in table:
        return True
    return en_prep.casefold() in table[mark]


def noun_from_translation(code, lemma, translation, taken=(), prep=False, det=None, en_prep=None, role=None):
    """THE NOUN AS THE TRANSLATION WRITES IT, the one mechanism for every gloss language that marks its nouns:
    the translation's stretch holding `lemma` once (witnessed by lemma) with what marks it there --
    tr: the word's case ending (-DAn, -(y)A, -DA, -(y)lA; a genitive or bare noun is no answer);
    fa: the word with its possessive suffix, and a را after it;  de: the article, possessive or contracted
    preposition before it (dem Mann, im Haus, seinem Bruder);  fr, es, ca, it: the article or the contracted one
    (du, al, del, pel);  hi: the postposition after it (घर में);  ar: the word with its article and prefixes.
    -> (text, (start, end), {"prep": the preposition is in it, "det": an article or possessive is, "poss": a
    possessive is}) or None where the translation has no such noun, has it twice, or has it bare.
    `prep`: the gloss of the English preposition before the noun ("" where it has none, None where English has
    no preposition, False: not checked), `det`: the English determiner ("a", "the", "poss" or None).  The article's case is the
    translation's preposition's: it is taken only where that preposition is the English one's gloss (zu einem,
    never «zu einen» from an «an einen»), or a genitive article says the «of» (des Hauses); an English «a»
    never takes «le», «the» never «un»; a German noun only as itself with its ending (Whisky, never
    «Whiskyflasche»).  `en_prep`: the English preposition itself (the case silences it only where CASE_SAYS has
    it); `role`: the English noun's relation (an object marker only on an object); the English determiner's kind
    and the translation's must agree (never «seinem dem Gesicht»); an elided article keeps its apostrophe."""
    code = (code or "").split(".")[0]
    if code == "ja":
        lem = (lemma or "").strip()
        hits = [m for m in re.finditer(re.escape(lem), translation or "")
                if not any(a < m.end() and m.start() < b for a, b in taken)] if lem else []
        if len(hits) != 1:
            return None
        s0, e0 = hits[0].start(), hits[0].end()
        part = next((p for p in sorted(list(CASE_SAYS["ja"]) + list(_JA_ROLE_PARTICLE), key=len, reverse=True)
                     if translation.startswith(p, e0)), None)
        if part is None:
            return None
        if part in _JA_ROLE_PARTICLE:
            if role not in _JA_ROLE_PARTICLE[part]:
                return None                         # を on an object only, が は on a subject
            info = {"prep": False, "det": False, "poss": False}
        else:
            if en_prep is None and part != "の":
                return None                         # a particle English says nothing of: today's line
            info = {"prep": case_says("ja", part, en_prep), "det": False, "poss": False}
        return translation[s0:e0 + len(part)], (s0, e0 + len(part)), info
    if code == "tr":
        got = tr_case_from_translation(lemma, translation, taken)
        if not got:
            return None
        text, st = got
        return text, st, {"prep": case_says("tr", _tr_case_of(text), en_prep), "det": False,
                          "poss": bool(_TR_POSS_CASE.search(_unmarked(text).casefold()))}
    if code not in NOUN_TAKE or " " in (lemma or "").strip() or not translation:
        return None
    spans = [st for st in witness_spans(code, lemma, translation)
             if not any(a < st[1] and st[0] < b for a, b in taken)]
    if len(spans) != 1:
        return None
    s0, e0 = spans[0]
    toks = [(m.start(), m.end(), _unmarked(m.group()).casefold()) for m in _WORD.finditer(translation)]
    i = next((k for k, t in enumerate(toks) if t[0] == s0), None)
    if i is None:
        return None
    word = toks[i][2]
    if code == "de" and not any(word == _unmarked(lemma).casefold() + e for e in _DE_ENDINGS):
        return None                                         # a compound holds it: no witness of this noun
    info = {"prep": False, "det": False, "poss": False}
    if code in _ART:
        if i == 0 or toks[i - 1][2] not in _ART[code]:
            j = i - 1           # an adjective between: dem alten Mann, la petite maison
            if not (i > 1 and toks[i - 2][2] in _ART[code] and len(toks[i - 1][2]) > 2):
                return None
            i -= 1
        a = toks[i - 1][2]
        s0 = toks[i - 1][0]
        ae = toks[i - 1][1]
        if translation[ae:ae + 1] in ("'", "\u2019"):
            ae += 1                                         # l'infirmière: the article keeps its apostrophe
            info["elided"] = True
        info["art"] = (toks[i - 1][0], ae)                 # the article's own stretch, and the noun's
        info["noun"] = spans[0]
        info["det"] = True
        info["prep"] = a in _CONTRACTED.get(code, ())
        info["poss"] = any(a.startswith(x) for x in _POSS_ART.get(code, ()))
        if info["poss"] and code in ("it", "ca") and i >= 2 and toks[i - 2][2] in _ART[code] and \
                not any(toks[i - 2][2].startswith(x) for x in _POSS_ART[code]):
            i -= 1                              # il suo libro, el seu germà, nel suo: the article before it
            a = toks[i - 1][2]
            s0 = toks[i - 1][0]
            info["art"] = (s0, info["art"][1])       # «il suo» together on the English possessive
            info["prep"] = a in _CONTRACTED.get(code, ())
        before = toks[i - 2][2] if i >= 2 else ""
        said = _PREP_OF.get(code, {}).get(a) if info["prep"] else (before if before in _TRANSL_PREPS.get(code, ()) else None)
        if code == "de" and a in _DE_GENITIVE and not said:
            said, info["prep"] = "of", True                 # des Hauses says the of
        if code == "fr" and a in ("du", "des") and prep is None:
            said, info["prep"] = None, False                # the partitive article: il mange du pain
        if prep is False:
            said = None                                     # not asked to check
        want = (prep or "").casefold() if prep else prep
        if prep is None and said and said != "of":
            return None                                     # the translation's preposition decides this case
        if prep not in (None, False) and said != "of" and (said or "") != (want or "") and \
                not (want == "" and said is None):
            return None                                     # another preposition there (an einen, not zu einem)
        if prep not in (None, False) and said == "of" and want not in ("von", "de", "di", "of", ""):
            return None
        if det in ("a", "the") and not info["poss"] and not info["prep"]:
            if (det == "a") != a.startswith(_INDEF.get(code, ("\0",))):
                return None                                 # a mist is never «le brouillard»
        if (det == "poss") != info["poss"] and det is not None:
            return None                                     # his face is never «seinem dem Gesicht»
    elif code == "fa":
        lem = _unmarked(lemma).replace(ZWNJ, "")
        rest = word.replace(ZWNJ, "")[len(lem):] if word.replace(ZWNJ, "").startswith(lem) else ""
        info["poss"] = bool(rest) and rest.endswith(_FA_POSS) and not rest.endswith(("ها", "های"))
        if i + 1 < len(toks) and toks[i + 1][2] == "را" and (role is None or role in ("obj", "iobj")):
            e0 = toks[i + 1][1]                              # را on the verb's object only
            info["det"] = True
        if not (info["poss"] or info["det"]):
            return None
    elif code == "hi":
        if i + 1 < len(toks) and toks[i + 1][2] in _HI_POST:
            e0 = toks[i + 1][1]
            info["prep"] = case_says("hi", toks[i + 1][2], en_prep)
        else:
            return None
    elif code == "ar":
        if word == _unmarked(lemma).casefold():
            return None
        info["det"] = word.startswith(("ال", "وال", "بال", "لل", "فال", "كال"))
        info["prep"] = word[:1] in ("ب", "ل", "ك") and not word.startswith("ال") and \
            case_says("ar", word[:1], en_prep)
    text = translation[s0:e0]
    if text[:1].isupper() and not lemma[:1].isupper() and code != "de":
        text = text[0].lower() + text[1:]
    if code == "de" and text[:1].isupper() and toks and toks[0][0] == s0:
        text = text[0].lower() + text[1:]
    return text, (s0, e0), info


# ENGLISH "TO + VERB" BY ITS USE, the pair's data (the function is one for the learner languages that have it):
# purpose after a verb of motion, purpose elsewhere, the complement of a verb that takes its verbal noun in the
# dative (begin to, try to), and obligation (is to be noted)
INFINITIVE = {
    "tr": {"purpose-motion": "dat", "purpose": "için", "xcomp-dat": "dat", "oblig": "must"},
    "fa": {"purpose-motion": "برای", "purpose": "برای", "xcomp-dat": "subj", "oblig": "must"},
}
_EN_MOTION = {"go", "come", "run", "hurry", "rush", "return", "walk", "climb", "set", "leave", "stop", "sit", "stand",
              "get", "turn", "lean", "bend", "reach", "move"}
_EN_XCOMP_DAT = {"begin", "start", "try", "attempt", "decide", "continue", "manage", "hurry", "rush", "prepare",
                 "learn", "struggle", "hesitate", "dare"}


def infinitive(code, lemma, use, features=None):
    """English «to + verb» by its `use` (INFINITIVE's keys), from the pair's data: tr -mAyA (gitmeye), -mAk için,
    -mAlI (edilmeli: finite's must); fa برای + the infinitive, the subjunctive (person from `features`, the head
    verb's), باید + the subjunctive.  -> Form."""
    code = (code or "").split(".")[0]
    how = INFINITIVE.get(code, {}).get(use)
    lemma = (lemma or "").strip()
    if not how or not lemma:
        return _unsure("no %s infinitive for %s" % (use, code))
    if how == "must":
        return finite(code, lemma, dict(features or {}, modal="must"))
    if code == "tr":
        if not lemma.endswith(("mak", "mek")):
            return _unsure("not an infinitive: %s" % lemma)
        if how == "için":
            return Form(lemma + " için", True, "rule", ((lemma, "verb"), ("için", "particle")))
        form = lemma[:-1] + ("ya" if lemma.endswith("mak") else "ye")        # gitmeye, almaya
        return Form(form, True, "rule", ((form, "verb"),))
    if code == "fa":
        if how == "برای":
            return Form("برای " + lemma, True, "rule", (("برای", "particle"), (lemma, "verb")))
        f = dict(features or {}, mood="subj", tense="pres", aspect="simple", modal=None, neg=False)
        if f.get("person") is None:
            return _unsure("the subjunctive's person: its head's subject unknown")
        return finite(code, lemma, f)
    return _unsure("no %s infinitive for %s" % (use, code))


def check_verb(code, lemma, features, share):
    """IS THIS SHARE'S VERB FORM THE ONE ENGLISH ASKS?  For a chunk's share of a distributed translation:
    `features` are English's (en_features on the chunk's verb), `lemma` the verb's lemma in the gloss language.
    -> True: the share holds the form finite() builds, surely; False: it holds the lemma in another form
    (the share's stretch is in the answer's why); None: not known (finite is unsure, or the lemma is not in
    the share).  Returns (verdict, expected form or None, the share's stretch or None)."""
    own = finite(code, lemma, features)
    spans = witness_spans(code, lemma, share or "")
    got = share[spans[0][0]:spans[0][1]] if spans else None
    if not own.sure or not own.form or got is None:
        return None, own.form if own.sure else None, got
    want = _unmarked(own.form).casefold()
    seen = _unmarked(share).casefold()
    if re.search(r"(?<!\w)" + re.escape(want) + r"(?!\w)", seen):
        return True, own.form, got
    return False, own.form, got


_FA_CLITICS = {(1, "sg"): "م", (2, "sg"): "ت", (3, "sg"): "ش", (1, "pl"): "مان", (2, "pl"): "تان", (3, "pl"): "شان"}


def experiencer(code, lemma, text):
    """A Persian compound whose person sits on its first piece as a clitic and whose verb stays third person
    (یادم می‌آید, خوشم می‌آید, سردم است): the translation's own stretch shows it.  -> True / False."""
    if code != "fa" or " " not in (lemma or "") or not text:
        return False
    first = _unmarked(lemma).translate(_FA_FOLD).split(" ")[0]
    tw = _unmarked(text).translate(_FA_FOLD).split(" ")
    if len(tw) < 2 or not tw[0].startswith(first) or tw[0] == first:
        return False
    rest = tw[0][len(first):].replace(ZWNJ, "")
    return rest in _FA_CLITICS.values() and tw[-1].endswith(("د", "است"))


def _fa_clitic(form, f):
    """English's person as a clitic on the compound's first piece: یاد می‌آید + I -> یادم می‌آید."""
    c = _FA_CLITICS.get((f.get("person"), f.get("number")))
    parts = form.split(" ")
    i = 1 if parts[0] in ("باید", "نباید") else 0
    if not c or len(parts) < i + 2:
        return form
    if parts[i].endswith("ه") and f.get("number") == "sg":
        c = ZWNJ + "ا" + c                                # after a silent ه: خنده‌ام, گریه‌ات, حوصله‌اش
    elif parts[i].endswith("ه"):
        c = ZWNJ + c                                      # خنده‌مان
    parts[i] = parts[i] + c
    return " ".join(parts)


def _en_verb_lemma(pw, kids, written=""):
    """The English verb's lemma for its senses.  A word of en.forms.json's past_is_base (lay: lay, and lie's past)
    that the parse reads as its base (who lay beneath them: lemma lay, Tense=Pres) is the other verb's past where,
    as `written`, it has no object and is active: the base verb needs one (the class's condition)."""
    lem = (pw.lemma or "").casefold()
    other = EN_PAST_IS_BASE.get(lem)
    if other and (written or "").strip().casefold() == lem and \
            (pw.feats or {}).get("VerbForm") not in ("Part", "Ger", "Inf") and \
            not any((k.relation or "") in ("obj", "iobj", "ccomp", "aux:pass", "nsubj:pass", "expl:pass")
                    for k in kids):
        STATS["English: base read as the other verb's past"] += 1
        return other
    return pw.lemma


def from_translation(code, english, lemma, translation, taken=()):
    """THE TRANSLATION'S OWN VERB, where the chosen `lemma` is not witnessed: the stretch of the `translation`
    that is a form of one of the English verb's senses (senses()), as it stands -> (text, its lemma), or None
    where none is there, or two different stretches are (no guess between them), or the stretch is one another
    word already took (`taken`: [(start, end)]) or is the dictionary form itself (demek istemedi)."""
    found = {}
    for cand in senses(code, english) | ({lemma} if lemma else set()):
        for st in witness_spans(code, cand, translation):
            if any(a < st[1] and st[0] < b for a, b in taken):
                continue
            text = translation[st[0]:st[1]]
            if _unmarked(text).casefold() == _unmarked(cand).casefold():
                continue
            found.setdefault(st, set()).add(cand)
    if not found:
        return None
    spans = sorted(found)
    if any(not (a[1] <= b[0] or b[1] <= a[0]) for a in spans for b in spans if a != b):
        spans = [max(spans, key=lambda x: x[1] - x[0])]           # güvence verdi holds verdi: the longer stretch
        if any(not (spans[0][0] <= a[0] and a[1] <= spans[0][1]) for a in found):
            return None
    if len(spans) != 1:
        return None
    st = spans[0]
    lem = sorted(found[st], key=lambda c: (-len(c.split()), c != lemma, c))[0]
    return translation[st[0]:st[1]], lem, st


_WORD = re.compile(r"[\w\u200c\u064b-\u065f\u0670\u0900-\u0903\u093a-\u094f\u0962\u0963]+")   # + Devanagari signs


_AR_NEG = {"لا", "لم", "لن", "ما", "ليس"}
_HI_VERB_ENDINGS = ("", "ता", "ती", "ते", "तीं", "ना", "नी", "ने", "या", "यी", "ये", "ई", "ए", "ा", "ी", "े", "ें", "ो",
                    "ेगा", "ेगी", "ेंगे", "ेंगी", "ूँगा", "ूंगा", "ूँगी", "ोगे", "ोगी", "एगा", "एगी", "एँगे", "ऊँगा",
                    "ऊंगा", "ओ", "इए", "िए", "कर", "के", "ओगे", "एंगे")
_HI_IRREGULAR = {"जाना": ("गया", "गई", "गए", "गयी", "गईं"), "करना": ("किया", "की", "किए", "कीं"),
                 "देना": ("दिया", "दी", "दिए", "दीं"), "लेना": ("लिया", "ली", "लिए", "लीं"),
                 "होना": ("हुआ", "हुई", "हुए", "हुईं"), "पीना": ("पिया", "पी", "पिए")}
_HI_AUX = {"है", "हैं", "था", "थी", "थे", "थीं", "हूँ", "हूं", "हो", "रहा", "रही", "रहे", "चुका", "चुकी", "चुके",
           "गया", "गई", "गए", "गयी", "सकता", "सकती", "सकते"}
_FA_ENDINGS = ("", "م", "ی", "د", "یم", "ید", "ند", "ه", "ن", "ین", "یی", "ست", "ه‌ام", "ه‌ای", "ه‌است")


def _fa_short_verb(stem, word):
    """A word that is a short Persian stem conjugated: (ن|نمی|می|ب)? + stem (آ also as ا, a glide ی allowed) +
    a personal ending, the whole word."""
    w = word.replace(ZWNJ, "")
    stems = {stem}
    if stem.startswith("آ"):
        stems |= {"ا" + stem[1:], "یا" + stem[1:]}
    for pre in ("نمی", "می", "ب", "ن", ""):
        if pre and not w.startswith(pre):
            continue
        tail = w[len(pre):]
        for st in stems:
            for glide in ("", "ی"):
                if tail.startswith(glide + st) and tail[len(glide + st):] in _FA_ENDINGS and \
                        (pre or tail[len(glide + st):]):
                    return True
    return False


# JAPANESE AND CHINESE, written without spaces: a word is found inside the text, not at a word's start
_HIRA = re.compile(r"[\u3041-\u309f]")
_JA_STOP = ("から", "ので", "のに", "けど", "けれど", "が", "と", "ば", "ね", "よ", "か", "な", "し", "て", "で", "は", "も",
            "を", "に", "の", "へ")
_ZH_ASPECT = ("了", "过", "過", "着", "著")
_ZH_NEG = ("没有", "沒有", "没", "沒", "不")


def _ja_stem(lemma):
    """The part of a Japanese verb that stays: 行く 行, 食べる 食べ, 見る 見; する and 来る by their own forms."""
    if lemma.endswith("する") and len(lemma) > 2:
        return lemma[:-2], ("し", "さ", "す", "せ", "しよ")
    if lemma in ("する",):
        return "", ("し", "さ", "す", "せ")
    if lemma in ("来る", "くる"):
        return "", ("来", "き", "こ", "く")
    if len(lemma) < 2 or not _HIRA.match(lemma[-1]):
        return None, ()
    return lemma[:-1], ()


def _cjk_spans(code, lemma, translation):
    out = []
    if code == "zh":
        for m in re.finditer(re.escape(lemma), translation):
            s0, e0 = m.start(), m.end()
            if translation[e0:e0 + 1] in _ZH_ASPECT:
                e0 += 1
            for n in _ZH_NEG:
                if translation[max(0, s0 - len(n)):s0] == n:
                    s0 -= len(n)
                    break
            out.append((s0, e0))
        return out
    stem, alts = _ja_stem(lemma)
    if stem is None:
        return [(m.start(), m.end()) for m in re.finditer(re.escape(lemma), translation)]   # a noun as it is
    heads = [stem + a for a in alts] if alts else [stem]
    for h in heads:
        if not h:
            continue
        for m in re.finditer(re.escape(h), translation):
            e0 = m.end()
            while e0 < len(translation) and _HIRA.match(translation[e0]) and e0 - m.end() < 8:
                e0 += 1
            tail = translation[m.end():e0]
            for stop in sorted(_JA_STOP, key=len, reverse=True):      # a particle after the verb is not its form
                if len(tail) > len(stop) and tail.endswith(stop) and stop not in ("て", "で"):
                    tail = tail[:-len(stop)]
            if not tail and not alts:
                continue                                    # the stem alone (a noun's kanji): no verb here
            out.append((m.start(), m.end() + len(tail)))
    return sorted(set(out))


def witness_spans(code, lemma, translation):
    """Where the `translation` uses `lemma` (see witnessed): [(start, end)] of each stretch, from the compound's
    first word (a Persian می or نمی written apart included) to the word holding the stem."""
    code = (code or "").split(".")[0]
    if not (translation or "").strip() or not lemma:
        return []
    if code in ("ja", "zh"):
        return _cjk_spans(code, lemma.strip(), translation)
    toks = []
    for m in _WORD.finditer(translation):
        k = _unmarked(m.group()).casefold()
        if code == "fa":
            k = k.translate(_FA_FOLD)
        toks.append((m.start(), m.end(), k, k.replace(ZWNJ, "")))
    lem = _unmarked(lemma).casefold()
    if code == "fa":
        lem = lem.translate(_FA_FOLD)
    *rest, last = lem.split()
    rest = [x.replace(ZWNJ, "") for x in rest]

    def holds(k, w, plain):
        if code == "tr":
            st = last[:-3] if last.endswith(("mak", "mek")) and len(last) > 4 else last
            cands = {st}
            if st[-1:] in "tkpç":
                cands.add(st[:-1] + {"t": "d", "k": "ğ", "p": "b", "ç": "c"}[st[-1]])
            if last.endswith(("mak", "mek")) and st[-1:] in _TR_VOWELS and len(st) > 3:
                cands.add(st[:-1])                                # söyle-: söylüyor
            if last in ("demek", "yemek"):
                cands.add(last[0] + "i")                          # diyor, yiyor
            verb = last.endswith(("mak", "mek"))
            if w in ("diye", "deyu"):
                return False                                      # the quotative, no verb of the sentence
            return any(w.startswith(c) for c in cands
                       if len(c) >= 3 or w == c or (len(c) == 2 and verb and len(w) >= 4))   # al-: aldı, de-: dedi
        if code == "fa":
            stems = _fa_stems(last) if last.endswith(("دن", "تن")) else None
            if stems:
                prs, _t, ps = stems
                if any(len(x) >= 3 and x in plain for x in (prs, ps)):
                    return True
                # a short stem (آ of آمدن, رو of رفتن, ده of دادن) is a verb only as a whole word: a prefix, the
                # stem (آ written ا after a prefix, as spoken: میاد), a personal ending; never inside a noun
                # (آبجو), never the colloquial را (رو) alone
                return any(_fa_short_verb(x, plain) for x in (prs, ps) if x and len(x) < 3)
            return plain.startswith(last.replace(ZWNJ, ""))
        if code == "ar":
            core = re.sub(r"^(و|ف)?(ب|ل|ك)?(ال)?", "", w)
            verb = re.sub(r"^(و|ف)?(س)?(ي|ت|أ|ن)", "", w)        # يذهب, سيذهب, تذهبين: the present's prefixes
            return core.startswith(last) or w.startswith(last) or (len(last) >= 3 and verb.startswith(last))
        if code == "hi":
            if last.endswith("ना") and len(last) > 2:          # a verb: जाना, खाना, करना
                stem = last[:-2]
                if w in _HI_IRREGULAR.get(last, ()):
                    return True                                # गया, किया, दिया
                return any(w == stem + e for e in _HI_VERB_ENDINGS if e) or \
                    (w == stem and k is not None and k + 1 < len(toks) and toks[k + 1][2] in _HI_AUX)
            stem = last[:-1] if last[-1:] in ("ा", "ी", "ु", "ू") and len(last) > 2 else last
            return w.startswith(stem)
        return w.startswith(last)

    out = []
    for i, (s0, e0, w, plain) in enumerate(toks):
        if not holds(i, w, plain):
            continue
        start, at, ok = s0, i, True
        for x in reversed(rest):                   # the compound's other words just before it (فریاد زد, güvence)
            back = next((j for j in range(at - 1, max(-1, at - 4), -1) if x in toks[j][3]), None)
            if back is None:
                ok = False
                break
            at, start = back, toks[back][0]
        if not ok:
            continue
        if code == "fa" and at > 0 and toks[at - 1][3] in ("می", "نمی") and at == i:
            start = toks[at - 1][0]                # می گفت written apart
        if code == "ar" and at > 0 and toks[at - 1][2] in _AR_NEG:
            start = toks[at - 1][0]                # لم يذهب, لا يعرف, لن يأتي
        if code == "hi":
            k = i + 1
            while k < len(toks) and toks[k][2] in _HI_AUX and k <= i + 3:
                e0 = toks[k][1]                    # जा रहा था, गया है: the auxiliaries after it
                k += 1
            if at > 0 and toks[at - 1][2] in ("नहीं", "न", "मत"):
                start = toks[at - 1][0]
        out.append((start, e0))
    return out


# English preposition -> the Turkish case that says it (the brief: of -in, on -de, to -e, from -den, with -le)
TR_CASE_OF = {"of": "gen", "in": "loc", "at": "loc", "on": "loc", "to": "dat", "into": "dat", "from": "abl",
              "with": "ins", "by": "ins"}
DE_CASE_OF = {"of": "gen"}


def case_of(code, preposition):
    """The case an English preposition becomes on its noun where the learner's language says it so, or None."""
    code = (code or "").split(".")[0]
    p = (preposition or "").casefold()
    if code == "tr":
        return TR_CASE_OF.get(p)
    if code == "de":
        return DE_CASE_OF.get(p)
    return None


_EXIST = {   # (tense, neg) -> the existential: there is / was / will be
    "tr": {("pres", False): "var", ("pres", True): "yok", ("past", False): "vardı", ("past", True): "yoktu",
           ("fut", False): "olacak", ("fut", True): "olmayacak"},
    "fa": {("pres", False): "هست", ("pres", True): "نیست", ("past", False): "بود", ("past", True): "نبود",
           ("fut", False): "خواهد بود", ("fut", True): "نخواهد بود"},
    "de": {("pres", False): "es gibt", ("past", False): "es gab", ("fut", False): "es wird geben"},
    "fr": {("pres", False): "il y a", ("pres", True): "il n'y a pas", ("fut", False): "il y aura",
           ("fut", True): "il n'y aura pas"},
    "es": {("pres", False): "hay", ("pres", True): "no hay", ("fut", False): "habrá", ("fut", True): "no habrá"},
    "ca": {("pres", False): "hi ha", ("pres", True): "no hi ha", ("fut", False): "hi haurà",
           ("fut", True): "no hi haurà"},
}
_EXIST_PAST = {     # a Romance past the translation says: the form it uses, else unsure (hubo / había)
    "fr": (("il y eut", "il y eut"), ("il y a eu", "il y a eu"), ("il y avait", "il y avait"),
           ("il n'y avait", "il n'y avait pas"), ("il n'y eut", "il n'y eut pas")),
    "es": (("no hubo", "no hubo"), ("no había", "no había"), ("hubo", "hubo"), ("había", "había")),
    "ca": (("no hi havia", "no hi havia"), ("no hi va haver", "no hi va haver"), ("hi va haver", "hi va haver"),
           ("hi havia", "hi havia")),
    "it": (("non c'era", "non c'era"), ("non c'erano", "non c'erano"), ("c'erano", "c'erano"), ("c'era", "c'era"),
           ("ci fu", "ci fu"), ("ci furono", "ci furono"), ("c'è stato", "c'è stato"), ("ci sono stati", "ci sono stati")),
}


_EXIST_DEFAULT_PAST = {    # (neg, plural) -> agree's own past of there-was, where the translation says none
    "fr": {(False, False): "il y avait", (False, True): "il y avait", (True, False): "il n'y avait pas",
           (True, True): "il n'y avait pas"},
    "es": {(False, False): "había", (False, True): "había", (True, False): "no había", (True, True): "no había"},
    "ca": {(False, False): "hi havia", (False, True): "hi havia", (True, False): "no hi havia",
           (True, True): "no hi havia"},
    "it": {(False, False): "c'era", (False, True): "c'erano", (True, False): "non c'era", (True, True): "non c'erano"},
}


def _agree_there(code, f):
    """Agree's own there-is / there-was, for where existential() is unsure: glossphrase's table (tr fa ar hi ja zh,
    the negation in the form) or its conjugate(there=True) (il y avait, hay, es gab: the negation word kept), then
    the Romance imperfect -> (form or None, whether the «not» keeps its own word)."""
    if f.get("tense") not in ("pres", "past") or f.get("modal") or f.get("clause") or \
            f.get("aspect", "simple") != "simple":
        return None, False
    past, neg = f.get("tense") == "past", bool(f.get("neg"))
    try:
        import glossphrase
    except ImportError:
        glossphrase = None
    table = getattr(glossphrase, "_THERE", {}) if glossphrase else {}
    if code in table:
        return table[code][past + 2 * neg], False
    conj = getattr(glossphrase, "conjugate", None) if glossphrase else None
    if conj is not None:
        try:
            form = conj(code, "be", "Past" if past else "Pres", 3, "sg", there=True)
        except (TypeError, KeyError):
            form = None
        if form:
            return form, True
    if past and code in _EXIST_DEFAULT_PAST:
        return _EXIST_DEFAULT_PAST[code][(neg, f.get("number") == "pl")], False
    return None, False


def existential(code, features, translation=None):
    """English «there is / was / will be» (be with the expletive there) in `code`: tr var / vardı / yoktu, fa
    هست / بود / نبود, de es gibt / es gab, fr il y a, es hay, ca hi ha; a Romance past only as the sentence's
    translation says it (il y avait or il y eut, había or hubo), else unsure; a German negation (es gibt kein…
    is the noun's) and a Persian plural (مردانی بودند or بود) unsure; an auxiliary or a perfect unsure.  -> Form."""
    code = (code or "").split(".")[0]
    tense, neg = features.get("tense"), bool(features.get("neg"))
    if features.get("clause"):
        return _unsure("there in a %s clause" % features["clause"])    # tr: olan, olduğu by the clause
    if features.get("aspect", "simple") != "simple" or features.get("modal") or features.get("mood") not in (None, "ind"):
        return _unsure("there with %s" % (features.get("modal") or features.get("aspect") or features.get("mood")))
    if code == "fa" and features.get("number") == "pl":
        return _unsure("a Persian plural there-were: بودند or بود by the noun")
    if tense == "past" and code in _EXIST_PAST:
        t = _unmarked(translation or "").casefold().replace("\u2019", "'")
        for said, form in _EXIST_PAST[code]:
            if re.search(r"(^|\W)" + re.escape(said) + r"(\W|$)", t) and \
                    (form.startswith(("no ", "non ", "il n'")) == neg):
                return Form(form, True, "rule", ((form, "verb"),))
        return _unsure("the past of there-was the translation does not say")
    if code == "it" and tense in ("pres", "fut"):        # c'è / ci sono: Italian's agrees with its noun
        if features.get("number") not in ("sg", "pl"):
            return _unsure("Italian there-is agrees with the noun: its number unknown")
        pl = features["number"] == "pl"
        form = {"pres": ("c'è", "ci sono"), "fut": ("ci sarà", "ci saranno")}[tense][pl]
        form = ("non " if neg else "") + form
        return Form(form, True, "rule", ((form, "verb"),))
    form = _EXIST.get(code, {}).get((tense, neg))
    if not form:
        return _unsure("no existential for %s %s%s" % (code, tense, " not" if neg else ""))
    return Form(form, True, "rule", ((form, "verb"),))


def copula(code, predicate, features):
    """be with a predicate (an adjective or a noun) where the learner's language writes it on the predicate or
    beside it: tr emin + was: emindi, değildi; fa خسته + was: خسته بود, نیست.  fr, es, ca, de: glossphrase.agree's
    conjugate already says be; elsewhere unsure."""
    if not FORMS:
        return _unsure("FORMS is off")
    code = (code or "").split(".")[0]
    slot, tense, neg = _slot(features or {}), (features or {}).get("tense"), bool((features or {}).get("neg"))
    if slot is None or not predicate:
        return _unsure("no person and number")
    if code == "tr":
        p = predicate.strip()
        if neg:
            base, word = "değil", p + " "
        else:
            base, word = p, ""
        y = "y" if _tr_endv(base) else ""
        if tense == "pres":
            I = _I(base)
            suf = (y + I + "m", "s" + I + "n", "", y + I + "z", "s" + I + "n" + I + "z", "l" + _A(base) + "r")[slot]
            form = word + base + suf
        elif tense == "past":
            b = base + y + _tr_D(base) + _I(base)
            form = word + _tr_k(b, slot)
        elif tense == "fut":
            form = p + " " + _tr_z(("olm" + "a" + "y" if neg else "ol") + "acak", slot)
        else:
            return _unsure("tense %s" % tense)
        return Form(form, True, "rule", ((form, "predicate"),))
    if code == "fa":
        p = predicate.strip()
        if tense == "pres":
            v = ("نیست" + ("م", "ی", "", "یم", "ید", "ند")[slot]) if neg else _FA_HAST[slot]
        elif tense == "past":
            v = ("ن" if neg else "") + _FA_BUDAN[slot]
        elif tense == "fut":
            v = ("ن" if neg else "") + _FA_KHAH[slot] + " بود"
        else:
            return _unsure("tense %s" % tense)
        return Form(p + " " + v, True, "rule", ((p, "predicate"), (v, "finite")))
    return _unsure("%s: be is glossphrase.conjugate's" % code)


def degree(code, lemma, deg):
    """`deg`: "cmp" or "sup" -> Form: tr daha X / en X, fa Xتر / Xترین, fr plus X / le plus X, es más X, de the
    table's comparative row, ca més X, it più X."""
    if not FORMS:
        return _unsure("FORMS is off")
    code = (code or "").split(".")[0]
    if deg not in ("cmp", "sup") or not lemma:
        return _unsure("no degree")
    if code == "tr":
        w = ("daha " if deg == "cmp" else "en ") + lemma
        return Form(w, True, "rule", ((w.split()[0], "degree"), (lemma, "adj")))
    if code == "fa":
        lem = _plain(lemma)
        irr = {"خوب": ("بهتر", "بهترین")}
        if lem in irr:
            w = irr[lem][deg == "sup"]
        else:
            w = lem + ("تر" if deg == "cmp" else "ترین")
        return Form(w, True, "rule", ((w, "adj"),))
    if code == "zh":
        w = ("更" if deg == "cmp" else "最") + lemma
        return Form(w, True, "rule", ((w, "adj"),))
    if code == "de":
        want = frozenset(("comparative",) if deg == "cmp" else ("superlative",))
        form, _n = _table_form("de", lemma, want, (), pos="adj")
        if not form:
            return _unsure("no comparative row")
        if deg == "sup" and not form.startswith("am "):
            form = "am " + form + ("n" if form.endswith("e") else "en") if not form.endswith("en") else "am " + form
        return Form(form, True, "table", ((form, "adj"),))
    word = {"fr": "plus", "es": "más", "ca": "més", "it": "più"}.get(code)
    if word is None:
        return _unsure("%s is not built" % code)
    irr = {"fr": {"bon": ("meilleur", "le meilleur")}, "es": {"bueno": ("mejor", "el mejor"),
                                                              "malo": ("peor", "el peor")},
           "it": {"buono": ("migliore", "il migliore")}, "ca": {"bo": ("millor", "el millor")}}
    if lemma in irr.get(code, {}):
        w = irr[code][lemma][deg == "sup"]
    else:
        w = word + " " + lemma if deg == "cmp" else {"fr": "le plus ", "es": "el más ", "ca": "el més ",
                                                     "it": "il più "}[code] + lemma
    return Form(w, True, "rule", ((w, "adj"),))


# ------------------------------------------------------------------------------------------------ the seam's body
WITNESS = True           # a form only on a lemma something confirms: the word's "confirmed" (core: the vote's strong
#                          choice or glossuses.uses), else the sentence's translation using it (glossuses.uses or
#                          witnessed); nothing confirms -> the word stays bare (eval-c: a right form on a wrong
#                          lemma reads worse than the bare wrong word, tr 10 of 12 such chunks, fa 6 of 6)
STATS = __import__("collections").Counter()     # what apply did and refused, for the measuring tools
TAKE = True              # the third case: an unconfirmed lemma takes the translation's own verb when that verb is
#                          a sense of the English word in some dictionary (from_translation), else stays bare
APPLY = {"tr", "fa", "es", "de", "fr"}             # the learner languages apply() changes; the rest are measured first, then added
_EN_POSSESSOR = {"my": (1, "sg"), "your": (2, "sg"), "his": (3, "sg"), "her": (3, "sg"), "its": (3, "sg"),
                 "our": (1, "pl"), "their": (3, "pl")}
_LEMMA_LIKE = re.compile(r"^[^\d\s.,;:!?«»\"“”()\[\]]+( [^\d\s.,;:!?«»\"“”()\[\]]+){0,2}$")


# Where apply's forms go.  "marker" (the default): on the words, as before; core's seam (870c7c12, FORMS_ASIDE) keeps
# each word as agree left it, sets apply's changes aside and lays them back on a chunk once its line has its source.
# "formed_marker": apply itself keeps them apart (w["marker"] as agree left it), for an engine that reads that key;
# never with FORMS_ASIDE, whose restore would then find nothing changed.
MARKER_KEY = "marker"


def apply(gloss, words, analysis, chunks=None, translation=None):
    """apply_forms() with its forms kept apart: every marker apply writes or changes goes to w[MARKER_KEY], and
    w["marker"] is given back as agree left it (a word apply did not touch has no MARKER_KEY)."""
    if MARKER_KEY == "marker":
        return apply_forms(gloss, words, analysis, chunks=chunks, translation=translation)
    before = [(("marker" in w), w.get("marker")) for w in words]
    for w in words:
        w.pop(MARKER_KEY, None)
    n = apply_forms(gloss, words, analysis, chunks=chunks, translation=translation)
    for (had, m0), w in zip(before, words):
        m1 = w.get("marker")
        if m1 != m0 or (w.get("formed") and m1 is not None):
            w[MARKER_KEY] = m1
            if had:
                w["marker"] = m0
            else:
                w.pop("marker", None)
    return n


def apply_forms(gloss, words, analysis, chunks=None, translation=None):
    """English as the text, after glossphrase.agree: each English verb whose chosen equivalent is still the learner
    language's dictionary form takes its finite form (its auxiliaries and «not» then say nothing: the form holds
    them); a noun takes the case its unsaid preposition becomes (tr), the possessive suffix its my / her becomes
    (tr, fa: the pronoun then says nothing) and its plural; be with a predicate goes onto the predicate (tr, fa).
    Only a SURE form is written; in place on `words` ("marker", and "formed" saying what was done).  `chunks`: the
    page's cuts [(start, end)] (glossing._read_bare's bounds): a form never takes a word of another chunk (It was |
    a question of law: the copula stays where the page cut it).  -> how many words were changed."""
    g = (gloss or "").split(".")[0]
    if not FORMS or analysis is None or g not in APPLY:
        return 0
    P, kids, at, surface = {}, {}, {}, {}
    for t in analysis.tokens:
        ps = t.parsed()
        for pw in ps:
            P[pw.id] = pw
            if len(ps) == 1:
                surface[pw.id] = getattr(t, "surface", None)
    for pw in P.values():
        kids.setdefault(pw.head, []).append(pw)
    for i, w in enumerate(words):
        ids = (w.get("_ud") or [[]])[0]
        if len(ids) == 1:
            at.setdefault(ids[0], i)

    def alone(pid):                     # the word that is this parse word and nothing else
        j = at.get(pid)
        return j if j is not None and len((words[j].get("_ud") or [[]])[0]) == 1 else None

    quotes = []                         # the sentence's quotation marks, by token order
    order = []
    for t in analysis.tokens:
        sfc = getattr(t, "surface", "") or ""
        for pw in t.parsed():
            order.append(pw.id)
        if any(c in sfc for c in "\u201c\u201d\""):
            quotes.append((len(order), sfc))

    def narrative(pid):                 # inside quotation marks: speech (False); outside, with some: True; none: None
        if not quotes:
            return None
        n = order.index(pid) if pid in order else 0
        opened = 0
        for at, sfc in quotes:
            if at > n:
                break
            for c in sfc:
                if c == "\u201c":
                    opened += 1
                elif c == "\u201d":
                    opened = max(0, opened - 1)
                elif c == '"':
                    opened = 0 if opened else 1
        return not opened

    def chunk(j):                       # which of the page's chunks word j lies in
        sp = words[j].get("span") if j is not None else None
        if not chunks or not sp:
            return 0
        return next((n for n, (a, b) in enumerate(chunks) if a <= sp[0] < b), -1)

    def together(j, pids):              # every word the form at j would silence lies in j's chunk
        return all(alone(x) is None or chunk(alone(x)) == chunk(j) for x in pids)

    def silence(pid):
        j = alone(pid)
        if j is not None and words[j].get("marker") != "":
            words[j]["marker"] = ""
            words[j]["formed"] = {"said by": "its head's form"}

    def lemma_of(w, confirm=True):
        if w.get("marker") is not None:
            return None                 # agree or a table already wrote this word's form
        eq = (w.get("equivalent") or "").strip()
        if not (eq and _LEMMA_LIKE.match(eq)):
            return None
        if confirm and WITNESS and not confirmed(w, eq):
            return None                 # nothing confirms this lemma: a form on it would teach a wrong word
        return eq

    def confirmed(w, eq):
        if w.get("confirmed") is not None:
            return bool(w["confirmed"])
        if not translation:
            return False
        try:
            import glossuses
            if glossuses.uses(g, [_unmarked(eq)], translation, weak=False):
                return True
        except Exception:               # noqa: BLE001  core's module absent: the forms' own witness
            pass
        return witnessed(g, eq, translation)

    changed = 0
    taken = []                          # the translation's stretches already taken for a word
    ends = [x.get("span") for x in words if isinstance(x.get("span"), (list, tuple))]
    length = max((e[1] for e in ends), default=0) or 1

    def far(wd, st, kind):              # the control: a taken stretch far from the word's place in the sentence
        sp = wd.get("span")
        if isinstance(sp, (list, tuple)) and translation:
            d = abs(sp[0] / length - st[0] / max(1, len(translation)))
            STATS["%s: taken" % kind] += 1
            if d > 0.35:
                STATS["%s: taken far from its place" % kind] += 1
    for pid, pw in sorted(P.items(), key=lambda kv: _num(kv[0])):
        j = alone(pid)
        if j is None:
            continue
        w = words[j]
        rel = pw.relation or ""
        there = next((k for k in kids.get(pid, ()) if (k.relation or "") == "expl" and
                      (k.lemma or "").casefold() == "there"), None) if (pw.lemma or "").casefold() == "be" else None
        if there is not None and not rel.startswith("aux") and rel != "cop":
            f = en_features(pw, P, kids)        # there was: no lemma to confirm, the form is the grammar's
            subj = next((k for k in kids.get(pid, ()) if (k.relation or "").startswith("nsubj")), None)
            # agree stands down for there-is where apply speaks and leaves be's marker '' (core, 74685209)
            if f and w.get("marker") in (None, "") and together(j, [there.id] + [
                    k.id for k in kids.get(pid, ()) if (k.relation or "").startswith("aux")]):
                f = dict(f, number="pl" if subj is not None and (subj.feats or {}).get("Number") == "Plur" else "sg")
                r = existential(g, f, translation)
                keep_neg = False
                if not r:                       # unsure: agree's own there-is (it stood down for apply), never nothing
                    d, keep_neg = _agree_there(g, f)
                    if d:
                        r = Form(d, True, "agree", ((d, "verb"),), "today's line's own there-is")
                if r:
                    w["marker"], w["formed"] = r.form, {"existential": f.get("tense")}
                    silence(there.id)
                    for k in kids.get(pid, ()):
                        if (k.relation or "").startswith("aux") or \
                                ((k.lemma or "").casefold() in ("not", "n't") and not keep_neg):
                            silence(k.id)
                    changed += 1
            continue
        to = next((k for k in kids.get(pid, ()) if k.relation == "mark" and (k.lemma or "").casefold() == "to"),
                  None)
        use = None
        if g in INFINITIVE and pw.upos == "VERB" and to is not None and lemma_of(w, confirm=False):
            hd = P.get(pw.head)
            hl = (hd.lemma or "").casefold() if hd is not None else ""
            be = [k for k in kids.get(pid, ()) if (k.relation or "") == "aux" and (k.lemma or "").casefold() == "be"
                  and (k.feats or {}).get("VerbForm") == "Fin"]
            if be:
                use = "oblig"                       # is to be noted, was to leave: not edilmeli, باید برود
            elif (pw.feats or {}).get("VerbForm") == "Inf" and rel == "advcl":
                use = "purpose-motion" if hl in _EN_MOTION else "purpose"
            elif (pw.feats or {}).get("VerbForm") == "Inf" and rel == "xcomp" and hl in _EN_XCOMP_DAT:
                use = "xcomp-dat"                   # began to cry: ağlamaya başladı, شروع کرد به گریه کردن
        if use:
            eq0 = lemma_of(w, confirm=False)
            hd = P.get(pw.head)
            if use == "oblig":
                b = be[0]
                f = en_features(b, P, kids) or {}
                subj = next((k for k in kids.get(pid, ()) if (k.relation or "").startswith("nsubj")), None)
                person, number, _gd = _EN_PRON.get((subj.lemma or "").casefold(), (None, None, None)) \
                    if subj is not None else (None, None, None)
                if person is None and subj is not None:
                    person, number = 3, "pl" if (subj.feats or {}).get("Number") == "Plur" else "sg"
                f = {"tense": "past" if (b.feats or {}).get("Tense") == "Past" else "pres", "aspect": "simple",
                     "mood": "ind", "person": person, "number": number, "modal": "must",
                     "voice": "pass" if any((k.relation or "") == "aux:pass" for k in kids.get(pid, ())) else "act",
                     "neg": any((k.lemma or "").casefold() in ("not", "n't") for k in kids.get(pid, ()))}
                hush = [to.id, b.id] + [k.id for k in kids.get(pid, ()) if (k.relation or "") == "aux:pass"
                                         or (k.lemma or "").casefold() in ("not", "n't")]
            else:
                f = (en_features(hd, P, kids) if hd is not None else None) or {}
                hush = [to.id]
            got = from_translation(g, pw.lemma, eq0, translation, taken) if TAKE and translation else None
            r = infinitive(g, eq0, use, f) if lemma_of(w) else None
            if got and together(j, hush):
                text, lem, st = got
                w["formed"] = {"taken": text, "lemma": lem, "was": w.get("equivalent"), "infinitive": use}
                w["marker"], w["equivalent"] = text, lem
                taken.append(st)
            elif r and together(j, hush):
                w["marker"], w["formed"] = r.form, {"infinitive": use}
            else:
                continue
            for x in hush:
                silence(x)
            changed += 1
            continue
        if pw.upos in ("VERB", "AUX") and not rel.startswith("aux") and rel != "cop":
            f = en_features(pw, P, kids)
            eq = lemma_of(w)
            if f and (not eq or g in TAKE_ALWAYS) and TAKE and translation and lemma_of(w, confirm=False):
                # unconfirmed: the translation's own verb where it is a sense of the English word (dedi for
                # said, söylemek unwitnessed), as it stands, and its lemma for the vocabulary line; else bare
                got = from_translation(g, _en_verb_lemma(pw, kids.get(pid, ()), " ".join(
                    str(x) for x in ((w.get("unit") or {}).get("words") or ()))), lemma_of(w, confirm=False),
                                       translation, taken)
                takes = [k.id for k in kids.get(pid, ()) if (k.relation or "") in ("aux", "aux:pass", "cop")
                         or ((k.relation or "").startswith("advmod") and (k.lemma or "").casefold() in ("not", "n't"))]
                if got and together(j, takes):
                    text, lem, st = got
                    # the translation gives the LEMMA; the English gives the form: its own tense, person, modal on
                    # that lemma where finite is sure (söyledim, not the translation's söylediğini); the
                    # translation's form as it stands only where English asks nothing it could have lost (a
                    # modal, a perfect, a conditional, a clause: «should care» is never «umursadığını»)
                    ff = dict(f, transitive=any((k.relation or "") == "obj" for k in kids.get(pid, ())))
                    if g in ("fr", "es", "ca", "de"):
                        ff["narrative"] = narrative(pid)
                    exp = experiencer(g, lem, text)
                    own = finite(g, lem, dict(ff, person=3, number="sg", experiencer_done=True) if exp else ff)
                    if own and own.sure and exp:
                        own = Form(_fa_clitic(own.form, ff), own.sure, own.source, own.parts, own.why)
                    if own and own.sure:
                        text = own.form
                    elif ff.get("modal") or ff.get("aspect") not in (None, "simple", "prog") or \
                            ff.get("mood") not in (None, "ind") or ff.get("clause"):
                        STATS["verb: taken refused, English asks more"] += 1
                        continue
                    w["formed"] = {"taken": text, "lemma": lem, "was": w.get("equivalent"),
                                   "form": "English's" if own and own.sure else "the translation's"}
                    w["marker"], w["equivalent"] = text, lem
                    taken.append(st)
                    far(w, st, "verb")
                    changed += 1
                    for k in kids.get(pid, ()):
                        kr, kl = k.relation or "", (k.lemma or "").casefold()
                        if kr in ("aux", "aux:pass") or (kr.startswith("advmod") and kl in ("not", "n't")):
                            silence(k.id)
                continue
            if not f or not eq:
                continue
            f = dict(f, transitive=any((k.relation or "") == "obj" for k in kids.get(pid, ())))
            if g in ("fr", "es", "ca", "de"):
                f["narrative"] = narrative(pid)
            if g in _ASPECT_BLIND and f.get("tense") == "past" and f.get("aspect") == "simple":
                pk = past_in_translation(g, eq, translation)
                if pk:
                    f["past_kind"] = pk
            r = finite(g, eq, f)
            if not r:
                continue
            takes = [k.id for k in kids.get(pid, ()) if (k.relation or "") in ("aux", "aux:pass", "cop")
                     or ((k.relation or "").startswith("advmod") and (k.lemma or "").casefold() in ("not", "n't"))]
            up = P.get(pw.head) if pw.relation == "xcomp" else None
            if up is not None and (up.lemma or "").casefold() in ("go", "have", "use"):
                takes += [up.id] + [k.id for k in kids.get(up.id, ()) if (k.relation or "") in ("aux",)]
            if not together(j, takes):
                continue                # its auxiliary is in another chunk: today's line
            w["marker"], w["formed"] = r.form, {"finite": {k: v for k, v in f.items() if v not in (None, False)}}
            changed += 1
            for k in kids.get(pid, ()):
                kr, kl = k.relation or "", (k.lemma or "").casefold()
                if kr in ("aux", "aux:pass") or (kr.startswith("advmod") and kl in ("not", "n't")):
                    silence(k.id)
            if f.get("modal") == "must" and up is not None and (up.lemma or "").casefold() == "have":
                silence(up.id)          # had to go: باید برود holds the have (never «باید باید»)
                for k in kids.get(pid, ()):
                    if k.relation == "mark" and (k.lemma or "").casefold() == "to":
                        silence(k.id)
            if f.get("tense") in ("fut", "futpast"):
                go = P.get(pw.head)
                if go is not None and (go.lemma or "").casefold() == "go":
                    silence(go.id)
                    for k in kids.get(go.id, ()):
                        if (k.relation or "") in ("aux",):
                            silence(k.id)
                for k in kids.get(pid, ()):
                    if k.relation == "mark" and (k.lemma or "").casefold() == "to":
                        silence(k.id)
            continue
        if pw.upos in ("ADJ", "NOUN") and any((k.relation or "") == "cop" for k in kids.get(pid, ())):
            cop = next(k for k in kids.get(pid, ()) if k.relation == "cop")
            eq = lemma_of(w, confirm=False)     # the copula is right whatever the adjective (fa 23, 52, 99)
            cf = cop.feats or {}
            subj = next((k for k in kids.get(pid, ()) if (k.relation or "").startswith("nsubj")), None)
            has_aux = any((k.relation or "").startswith("aux") for k in kids.get(pid, ()))
            iff = any(k.relation == "mark" and (k.lemma or "").casefold() in ("if", "unless", "as if", "though")
                      for k in kids.get(pid, ()))     # if you were young: gençsen, never gençtin
            if eq and not iff and subj is not None and cf.get("Tense") in ("Pres", "Past") and alone(cop.id) is not None \
                    and cf.get("VerbForm", "Fin") == "Fin" and not has_aux and together(j, [cop.id]):
                person, number, _gd = _EN_PRON.get((subj.lemma or "").casefold(), (None, None, None))
                if person is None and subj.upos in ("NOUN", "PROPN", "PRON"):
                    person, number = 3, "pl" if (subj.feats or {}).get("Number") == "Plur" else "sg"
                neg = any((k.lemma or "").casefold() in ("not", "n't") or _no_longer(k, kids)
                          for k in kids.get(pid, ()))         # no longer young: artık genç değildi
                if person and number:
                    r = copula(g, eq, {"tense": "past" if cf["Tense"] == "Past" else "pres", "person": person,
                                       "number": number, "neg": neg})
                    if r:
                        w["marker"], w["formed"] = r.form, {"copula": cf["Tense"]}
                        silence(cop.id)
                        changed += 1
                        for k in kids.get(pid, ()):
                            if (k.lemma or "").casefold() in ("not", "n't"):
                                silence(k.id)
            if pw.upos == "ADJ":
                continue
        if pw.upos != "NOUN":
            continue
        ck = next((k for k in kids.get(pid, ()) if k.relation == "case"), None)
        def said(k):                    # his: the parse's lemma is he; the surface says the possessive
            return (surface.get(k.id) or k.lemma or "").casefold()
        dk = [k for k in kids.get(pid, ()) if (k.relation or "") in ("det", "det:poss", "nmod:poss")
              and said(k) in (_EN_POSSESSOR.keys() | {"the", "a", "an"})]
        eq0 = lemma_of(w, confirm=False)
        if g in NOUN_TAKE and TAKE and translation and eq0 and \
                (ck is not None or dk or (g == "ja" and (pw.relation or "") in ("obj", "nsubj", "nsubj:pass"))) and \
                (g != "tr" or ck is not None):
            # the noun as the translation writes it (şaşkınlıkla, yüzüme, kitabش را, dem Mann, du pain):
            # witnessed by lemma, taken as it stands, the English words it holds silent; else today's line
            same = sum(1 for x in words if x is not w and _plain(x.get("equivalent") or "") == _plain(eq0))
            jc0 = alone(ck.id) if ck is not None else None
            pg = None if ck is None else ((words[jc0].get("marker") if words[jc0].get("marker") not in (None, "")
                                           else words[jc0].get("equivalent")) or "" if jc0 is not None else "")
            dw = next((("poss" if said(k) in _EN_POSSESSOR else "a" if said(k) in ("a", "an") else "the")
                       for k in dk), None)
            got = noun_from_translation(g, eq0, translation, taken, prep=pg, det=dw,
                                        en_prep=(ck.lemma or "") if ck is not None else None,
                                        role=pw.relation) if not same else None
            if same and witness_spans(g, eq0, translation):
                STATS["noun: another word has the lemma"] += 1     # the control: refused, not guessed
            heard = [x.id for x in ([ck] if ck is not None else []) + dk]
            if got and together(j, heard) and _adjective_crosses(g, words, kids.get(pid, ()), alone, chunk, j,
                                                                 translation, got[1]):
                STATS["noun: its adjective on the other side, left to the line"] += 1
                for k in kids.get(pid, ()):     # the adjective still as the translation writes it (l'âme humaine,
                    ja = alone(k.id) if (k.relation or "") == "amod" else None      # never «humain»)
                    if ja is None or chunk(ja) != chunk(j) or words[ja].get("marker") is not None:
                        continue
                    got_a = adjective_from_translation(g, words[ja].get("equivalent") or "", translation, got[1])
                    if got_a and got_a != (words[ja].get("equivalent") or "").strip():
                        words[ja]["marker"] = got_a
                        words[ja]["formed"] = {"taken": got_a, "agrees with": _unmarked(eq0)}
                        changed += 1
                continue                # the line says the two in the translation's order (el viajero solitario);
                                        # a take would freeze them in English's (never «el solitario viajero»)
            if got and together(j, heard):
                text, st, info = got
                jd = next((alone(k.id) for k in dk if alone(k.id) is not None), None)
                pre = None
                if info.get("art") and jd is None and not info.get("prep"):
                    # an article English has not: before the noun's first word of its own phrase (con el
                    # encrespado pelo, never «con encrespado el pelo»)
                    pre = min((x for x in (alone(k.id) for k in kids.get(pid, ())
                                           if (k.relation or "").split(":")[0] in ("amod", "nummod", "compound"))
                               if x is not None and x < j and chunk(x) == chunk(j) and
                               words[x].get("marker") is None and (words[x].get("equivalent") or "").strip()),
                              default=None)
                pre_form = None
                if pre is not None:
                    # the adjective as the translation writes it beside its noun: before it, said there in its
                    # agreeing form (une grande distinction, never «une grand»); after it, the article stays with
                    # its noun (la capacité pure, never «la pur»), whatever the parse calls the adjective
                    pre_form = words[pre]["equivalent"].strip()
                    got_p = adjective_from_translation(g, pre_form, translation, info["noun"])
                    at_p = _near_at(translation, got_p, info["noun"]) if got_p else None
                    if at_p and at_p[0] > info["noun"][0]:
                        pre = None
                    elif at_p:
                        pre_form = got_p
                if pre is not None:
                    art = translation[info["art"][0]:info["art"][1]]
                    nn = translation[info["noun"][0]:info["noun"][1]]
                    if not info.get("elided"):
                        words[pre]["marker"] = art + " " + pre_form
                        words[pre]["formed"] = {"article before": art, "article of": nn}
                        text = nn
                        info = dict(info, det=False)
                if info.get("art") and jd is not None and jd < j - 1 and chunk(jd) == chunk(j):
                    # a public school: the article on the English article's word, the noun on the noun, in the
                    # English order (una público escuela, never «público una escuela»)
                    art = translation[info["art"][0]:info["art"][1]]
                    nn = translation[info["noun"][0]:info["noun"][1]]
                    if info["prep"] and ck is not None and alone(ck.id) is not None:
                        words[alone(ck.id)]["marker"] = art             # al, del on the preposition's word
                        words[jd]["marker"] = ""
                    else:
                        words[jd]["marker"] = art
                    words[jd]["formed"] = {"taken": art, "article of": nn}
                    text = nn
                    info = dict(info, det=False, prep=False if info["prep"] else info["prep"])
                    dk = [k for k in dk if alone(k.id) != jd]
                w["marker"], w["formed"] = text, {"taken": text, "noun": {k: v for k, v in info.items()
                                                                            if k in ("prep", "det", "poss")}}
                taken.append(st)
                far(w, st, "noun")
                for k in kids.get(pid, ()):     # its adjectives as the translation writes them (una escuela pública)
                    ja = alone(k.id) if (k.relation or "") == "amod" else None
                    if ja is None or chunk(ja) != chunk(j):
                        continue
                    got_a = adjective_from_translation(g, words[ja].get("equivalent") or "", translation, st)
                    if got_a:
                        words[ja]["marker"] = got_a
                        words[ja]["formed"] = {"taken": got_a, "agrees with": text}
                if info.get("elided") and jd is not None and words[jd].get("formed", {}).get("article of"):
                    # l' kept before a vowel; before a consonant its full form by the noun's gender, else
                    # the article back on its noun (never a bare «l»)
                    nxt = next((x.get("marker") if x.get("marker") not in (None, "") else x.get("equivalent")
                                for x in words[jd + 1:j + 1]
                                if (x.get("marker") if x.get("marker") not in (None, "") else x.get("equivalent"))),
                               "")
                    if not _VOWEL_START.match(nxt or ""):
                        full = _ELIDED_FULL.get(g, {}).get(gender(g, eq0) or "")
                        if full:
                            words[jd]["marker"] = full
                            words[jd]["formed"] = dict(words[jd]["formed"], taken=full)
                        else:
                            w["marker"] = words[jd]["marker"] + w["marker"]
                            words[jd]["marker"] = ""
                if ck is not None and info["prep"]:
                    silence(ck.id)
                for k in dk:
                    poss = said(k) in _EN_POSSESSOR
                    if (poss and info["poss"]) or (not poss and info["det"]):
                        silence(k.id)   # yüzüme holds the my, dem Mann the the
                changed += 1
                continue
        eq = lemma_of(w)
        if not eq:
            continue
        nf = {}
        sf = (surface.get(pid) or "").casefold()
        counted = any(k.relation == "nummod" and (k.lemma or "").casefold() not in ("one", "1")
                      for k in kids.get(pid, ()))
        if (pw.feats or {}).get("Number") == "Plur" and sf != (pw.lemma or "").casefold() and not counted:
            nf["number"] = "pl"         # two hours: iki saat, دو ساعت (a numeral's noun is singular)
        case_kid = next((k for k in kids.get(pid, ()) if k.relation == "case"), None)
        said_case = None
        head_poss = None
        if case_kid is not None and g == "tr":
            said_case = case_of(g, case_kid.lemma)
            jc = alone(case_kid.id)
            # only where the preposition is unsaid or a word the suffix replaces (içinde, üstünde stay: «in»
            # as -de is the suffix's; a postposition the table chose is the table's)
            if said_case == "gen":
                # of: -In only for a definite possessor, the possessed noun beside it taking -(s)I (dünyanın
                # tarihi); a question of law, of glass, of madness: no genitive (hukuk sorusu, camdan)
                hd = P.get(pw.head)
                definite = pw.upos == "PROPN" or any(
                    (k.lemma or "").casefold() in ("the", "this", "that", "these", "those") or
                    (k.relation or "") == "nmod:poss" for k in kids.get(pid, ()))
                jh = alone(hd.id) if hd is not None and hd.upos == "NOUN" else None
                heq = lemma_of(words[jh]) if jh is not None and chunk(jh) == chunk(j) else None
                hr = noun(g, heq, {"possessor": (3, "sg"), **({"number": "pl"} if (hd.feats or {}).get(
                    "Number") == "Plur" else {})}) if heq and definite else None
                if hr is not None and hr.sure:
                    head_poss = (jh, hr)
                else:
                    said_case = None
            if said_case and jc is not None and chunk(jc) == chunk(j) and (words[jc].get("marker") == "" or not (words[jc].get("equivalent")
                                                                                      or "").strip()):
                nf["case"] = said_case
            else:
                said_case = None
        poss = next((k for k in kids.get(pid, ()) if (k.relation or "") in ("nmod:poss", "det:poss", "det")
                     and (k.lemma or "").casefold() in _EN_POSSESSOR), None) if g in ("tr", "fa") else None
        if poss is not None and alone(poss.id) is not None and chunk(alone(poss.id)) == chunk(j):
            nf["possessor"] = _EN_POSSESSOR[(poss.lemma or "").casefold()]
        if not nf:
            continue
        r = noun(g, eq, nf)
        if not r or r.form == eq:
            continue
        w["marker"], w["formed"] = r.form, {"noun": {k: v for k, v in nf.items()}}
        changed += 1
        if "case" in nf:
            silence(case_kid.id)
            if nf["case"] == "gen" and head_poss is not None:
                jh, hr = head_poss
                words[jh]["marker"], words[jh]["formed"] = hr.form, {"noun": {"possessor": [3, "sg"]}}
                changed += 1
        if "possessor" in nf:
            silence(poss.id)
    if g == "de":                       # English's «to» before an infinitive whose German head takes none
        for pid, pw in P.items():
            if (pw.lemma or "").casefold() != "to" or (pw.relation or "") != "mark" or pw.upos != "PART":
                continue
            j, inf = alone(pid), P.get(pw.head)
            if j is None or inf is None or words[j].get("marker") != "zu" or \
                    (inf.feats or {}).get("VerbForm") != "Inf":
                continue
            jh = alone(inf.head) if inf.head in P else None
            head = _unmarked((words[jh].get("equivalent") or "") if jh is not None else "").strip()
            if head in DE_BARE_INFINITIVE and (inf.relation or "").split(":")[0] == "xcomp":
                words[j]["marker"] = ""
                words[j]["formed"] = {"said by": "its head's government: %s takes no zu" % head}
                STATS["de: zu left unsaid after a bare-infinitive verb"] += 1
                changed += 1
    return changed
