#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""ENDINGS NAMED BY TEMPLATE (a0.8.7, workstream D): what docs/lang/<code>.md calls "name what was stripped".

    import glossendings
    glossendings.of_word("tr", word)            # a word of lib/glossunits.py's read(), before it is cleaned

An LLM writes `\\dw{evlerimizden}{ev-ler-imiz-den} house + plural + our + from`, `\\textit{-aš} his`, `here
\\pw{piace}, 3sg pres.`.  Every piece of that is a fact about the form, and the facts are here already: the
analyzer's features (UDPipe; Starlang's parses for Turkish, the one consistent with UDPipe's reading chosen), the
dictionary's own form notes (`first-person indicative past singular`), the look-up's peel of a Persian ending
(lib/lang/fa.lookup.json `affixes`) and its spoken pass (lib/spoken.py's pieces).  So the names are written by a
table, in the learner's language (NAMES; English where a language has no table yet, and the answer says so).

WHAT IT RETURNS, per word:

    {"base": the dictionary form, "pieces": [{"text": the piece as written, "key": what it is, "name": its name}],
     "segmentation": "ev-ler-imiz-den" (Turkish: joins back to the word), "form": "1sg past" (a verb's form, where
     it is none of the citation forms), "parts": ["in", "il"] (a contraction or a clitic cluster taken apart),
     "source": analyzer | dictionary | rule | "", "names_in": the language the names are written in}

or {} for a word with nothing to name (a grammar word, a word as the dictionary has it).  Nothing here is chosen
among meanings: that is the chooser's (workstream E).
"""
import os
import re

import languages
import lookup

ZWNJ = "‌"

# ------------------------------------------------------------------------------------------ the names
# THE GLOSS LANGUAGE'S OWN WORD where a suffix has one, the plain grammatical name where it has not -- "the everyday
# word, never the grammarian's" (docs/lang/tr.md): object, not accusative; oggetto, not accusativo.
NAMES = {
    "en": {"plural": "plural", "indefinite": "a, one", "ezafe": "of (ezafe)", "comparative": "more", "superlative":
           "most", "copula": "is", "object": "object", "to": "to", "in": "in", "from": "from", "of": "of",
           "with": "with", "without": "without", "like": "like", "ness": "-ness", "one who": "one who",
           "which is": "which is", "not": "not", "can": "can", "must": "must", "past": "past",
           "reported": "past, reported", "will": "will", "ing": "-ing", "aorist": "aorist", "if": "if",
           "let": "let", "to-inf": "to …", "verbal noun": "…ing", "when": "when", "by": "by …ing",
           "and then": "and then", "while": "while", "who": "who", "passive": "passive", "causative": "make …",
           "reflexive": "oneself", "reciprocal": "each other", "is (cop.)": "is", "become": "become",
           "my": "my", "your": "your", "his": "his, her, its", "our": "our", "your-pl": "your (pl.)", "their": "their",
           "I": "I", "you": "you", "he": "he, she", "we": "we", "you-pl": "you (pl.)", "they": "they",
           "present": "present", "subjunctive": "subjunctive", "imperative": "imperative", "conditional":
           "conditional", "imperfect": "imperfect", "future": "fut.", "remote past": "p.r.", "gerund": "gerund",
           "infinitive": "infinitive", "participle": "participle", "feminine": "feminine", "diminutive":
           "diminutive", "adverb": "-ly", "progressive": "progressive", "perfect": "perfect", "habitual":
           "habitual", "past continuous": "past continuous", "pluperfect": "pluperfect", "past subjunctive": "past subjunctive", "negative": "not", "emphatic": "emphatic", "colloquial": "coll.", "or": "or"},
    "it": {"plural": "plurale", "indefinite": "un, uno", "ezafe": "di (ezafe)", "comparative": "più",
           "superlative": "il più", "copula": "è", "object": "oggetto", "to": "a", "in": "in", "from": "da",
           "of": "di", "with": "con", "without": "senza", "like": "come", "ness": "-ità", "one who": "chi",
           "which is": "che è", "not": "non", "can": "potere", "must": "dovere", "past": "passato",
           "reported": "passato, riferito", "will": "futuro", "ing": "in corso", "aorist": "aoristo", "if": "se",
           "let": "che", "to-inf": "infinito", "verbal noun": "il …re", "when": "quando", "by": "…ando",
           "and then": "e poi", "while": "mentre", "who": "che", "passive": "passivo", "causative": "far …",
           "reflexive": "sé", "reciprocal": "l'un l'altro", "is (cop.)": "è", "become": "diventare",
           "my": "mio", "your": "tuo", "his": "suo", "our": "nostro", "your-pl": "vostro", "their": "loro",
           "I": "io", "you": "tu", "he": "lui, lei", "we": "noi", "you-pl": "voi", "they": "loro",
           "present": "presente", "subjunctive": "congiuntivo", "imperative": "imperativo", "conditional":
           "condizionale", "imperfect": "imperfetto", "future": "fut.", "remote past": "p.r.", "gerund":
           "gerundio", "infinitive": "infinito", "participle": "participio", "feminine": "femminile",
           "diminutive": "diminutivo", "adverb": "-mente", "progressive": "progressivo", "perfect": "perfetto",
           "habitual": "abituale", "past continuous": "imperfetto", "pluperfect": "trapassato", "past subjunctive": "congiuntivo passato", "negative": "non", "emphatic": "enfatico", "colloquial": "coll.", "cannot": "non potere", "or": "o"},
}
NAMES["en"].update({"unreal": "here: would …"})
NAMES["it"].update({"unreal": "qui: condizionale"})
NAMES["en"].update({"full of": "full of", "little": "little, few", "same": "same, fellow"})
NAMES["it"].update({"full of": "pieno di", "little": "poco", "same": "stesso, compagno"})
NAMES["en"].update({"should": "should", "past counterfactual": "would have", "could": "could", "will be able": "will be able", "own": "own",
                    "past habitual": "past habitual", "completed": "completed", "having": "having …",
                    "oblique": "oblique", "agent": "agent (ने)"})
NAMES["it"].update({"should": "dovere", "past counterfactual": "condizionale passato", "could": "potere (passato)", "will be able": "potrà", "own": "proprio",
                    "past habitual": "imperfetto abituale", "completed": "compiuto", "having": "dopo aver …",
                    "oblique": "obliquo", "agent": "agente (ने)"})
NAMES["en"].update({"obj-me": "me", "obj-you": "you (obj.)", "obj-him": "him, her, it", "obj-us": "us", "obj-you-pl": "you (pl., obj.)", "obj-them": "them"})
NAMES["en"].update({"his or object": "his, or object", "as soon as": "as soon as",
                    "past progressive": "past progressive", "compound": "compound", "its": "its"})
NAMES["it"].update({"obj-me": "mi", "obj-you": "ti", "obj-him": "lo, la", "obj-us": "ci", "obj-you-pl": "vi", "obj-them": "li"})
NAMES["it"].update({"his or object": "suo, o oggetto", "as soon as": "appena", "past progressive": "stava …ndo",
                    "compound": "composto", "its": "suo"})
# THE SHORT LABELS of an Italian verb's form, which docs/lang/it.md writes the same in every gloss language
IT_FORM = {"Pres": "pres.", "Imp": "imperfect", "Fut": "fut.", "Past": "p.r."}


def names(gloss):
    """The table of names for a learner's language, and the language it is in (English where there is none)."""
    G = languages.get_or_default(gloss or "en")
    return (NAMES[G.code], G.code) if G.code in NAMES else (NAMES["en"], "en")


def _piece(text, key, table, written=None):
    """`text` as a gloss writes it (-hā, ler); `written` as the word spells it where that differs (ها)."""
    out = {"text": text, "key": key, "name": table.get(key, key)}
    if written is not None:
        out["written"] = written
    return out


def of_word(code, w, gloss="en", register=None):
    """The endings of one word of glossunits.read (`w` with its look-up `_hits`, `_via` and the parse `_parse`,
    `_token`, before they are cleaned)."""
    L = languages.get_or_default(code)
    named = _grammar_name(L, w, gloss)
    tab = lookup.rules(L.code).get("grammar") or {}
    row = tab.get(w["word"]) or tab.get(((w.get("lemmas") or [""])[0]) or "") or {}
    if named and row.get("after") in ("te", "verb") and L.code == "ja":
        # an auxiliary keeps its own endings beside its name (いなかった: -ing; not, past)
        got = _japanese(L, w, names(gloss)[0]) or {}
        return dict(got, grammar=named, names_in=names(gloss)[1])
    if named:
        return {"grammar": named, "names_in": names(gloss)[1]}
    if w.get("never_gloss"):
        return {}
    if w.get("_name") and not re.search(r"['’]", w["word"]):
        return {}               # a name has no ending to name (هری is no هر + ی), but İstanbul'da has its own
    table, names_in = names(gloss)
    if register is not None and "_register" not in w:
        w = dict(w, _register=register)
    # (Catalan, French, Spanish, German: Italian's reading -- the parse's features, else the dictionary's English
    # form note, «first-person imperfect indicative plural»)
    fn = {"fa": _persian, "tr": _turkish, "it": _italian, "hi": _hindi, "ar": _arabic, "ca": _italian,
          "fr": _italian, "es": _italian, "de": _italian, "en": _italian, "ja": _japanese}.get(L.code)
    if fn is None:
        return {}
    out = fn(L, w, table) or {}
    if out:
        out["names_in"] = names_in
    return out


def _grammar_name(L, w, gloss):
    """A GRAMMAR WORD NAMED BY WHAT IT DOES, from the look-up's table (lib/lang/<code>.lookup.json `grammar`):
    的 «of, 's», 了 «done», は «(topic)», を «(object)»; an auxiliary only where it follows its verb (いる after a
    て-form: -ing; にくい after a stem: hard to), a measure word only after a number, 在 before a verb «-ing (now)».
    None where the word is none, or stands where it is another word (给 before no noun is «give»)."""
    table = lookup.rules(L.code).get("grammar") or {}
    if not table or w.get("_name"):
        return None
    row = table.get(w["word"]) or table.get(w.get("fold") or "")
    if row is None:
        lem = ((w.get("lemmas") or [""])[0]) or ""
        row = table.get(lem) if lem and (table.get(lem) or {}).get("after") in ("te", "verb") else None
    if row is None:
        return None
    prev, nxt = w.get("_before"), w.get("_after")

    def pos(x):
        """The word's part of speech here: its own, else any its dictionary gives that is not a character's."""
        x = x or {}
        if x.get("grammar") == "PRON":
            return "pron"
        own = x.get("pos") or ""
        if own and own != "character":
            return own
        got = next((h.get("pos") for h in x.get("_hits") or () if (h.get("pos") or "") not in ("", "character")), "")
        if not got and x.get("_hits"):
            # a character dictionary gives no part of speech: its first sense says it (吃 «to eat»: a verb)
            first = ((x["_hits"][0].get("senses") or [""])[0] or "")
            first = first if isinstance(first, str) else str(first)
            got = "verb" if re.match(r"(\(\w+\) )?to \w", first.strip()) else "noun"
        return got
    after = row.get("after")
    if after == "te" and not (prev and re.search(r"[てで]$", prev.get("word") or "")):
        return None
    if after == "verb" and not (prev and (pos(prev) in ("verb", "adj") or (prev.get("upos") or "") in ("VERB", "AUX"))
                                and not re.search(r"[てで]$", prev.get("word") or "")):
        return None
    if after == "number" and not (prev and re.search(r"[\d一二三四五六七八九十百千万两几这那每]$", prev.get("word") or "")):
        return None
    if row.get("before_noun"):
        # a coverb before its noun and a verb after it (给他打电话: to him); with no verb after, the verb (给我一本书)
        later, cur = [], nxt
        while cur is not None and len(later) < 4:
            later.append(cur)
            cur = cur.get("_after")
        if not (nxt and pos(nxt) in ("noun", "pron", "name", "num") and any(pos(x) == "verb" for x in later[1:])):
            return None
    if row.get("only_before_verb") and not (nxt and pos(nxt) == "verb"):
        return None
    if row.get("after_verb") and prev and (pos(prev) in ("verb", "adj") or (prev.get("upos") or "") in ("VERB", "AUX")):
        # (と after a verb quotes or sets a condition: 言うと, と思う; の after a verb makes a noun: 聴くのが)
        return row["after_verb"].get(gloss) or row["after_verb"].get("en")
    if row.get("before_verb") and nxt and pos(nxt) == "verb":
        return row["before_verb"].get(gloss) or row["before_verb"].get("en")
    return row.get(gloss) or row.get("en")


# ------------------------------------------------------------------------------------------ Persian
# the endings after a noun, in the order they stand (plural, degree, the indefinite or the ezafe glide, the
# possessive clitic, the copula), each with its key; longest first in each place
FA_SLOTS = (
    (("انه", ("adverb",)),),        # (the adverb -āne on a word the dictionary lacks so: مشتاقانه, eagerly)
    (("هایی", ("plural", "indefinite")), ("های", ("plural",)), ("ها", ("plural",)), ("ان", ("plural",)),
     ("ات", ("plural",))),
    (("ترین", ("superlative",)), ("تر", ("comparative",))),
    (("ای", ("indefinite",)), ("یی", ("indefinite",)), ("ی", ("indefinite",))),
    (("مان", ("our",)), ("تان", ("your-pl",)), ("شان", ("their",)), ("مون", ("our", "colloquial")),
     ("تون", ("your-pl", "colloquial")), ("شون", ("their", "colloquial")), ("ام", ("my",)), ("ات", ("your",)),
     ("اش", ("his",)), ("یم", ("my",)), ("یت", ("your",)), ("یش", ("his",)), ("م", ("my",)), ("ت", ("your",)),
     ("ش", ("his",))),
    (("است", ("copula",)), ("ست", ("copula",)), ("ه", ("copula", "colloquial"))),
)
FA_SOUND = {"انه": "-āne", "هایی": "-hāyi", "های": "-hā", "ها": "-hā", "ان": "-ān", "ات": "-āt", "ترین": "-tarin", "تر": "-tar",
            "ای": "-i", "یی": "-yi", "ی": "-i", "مان": "-emān", "تان": "-etān", "شان": "-ešān", "مون": "-emun",
            "تون": "-etun", "شون": "-ešun", "ام": "-am", "ات2": "-at", "اش": "-aš", "یم": "-yam", "یت": "-yat",
            "یش": "-yaš", "م": "-am", "ت": "-at", "ش": "-aš", "است": "ast", "ست": "-st", "ه": "-e"}
FA_PERSON = (("first-person", "singular", "I"), ("second-person", "singular", "you"),
             ("third-person", "singular", "he"), ("first-person", "plural", "we"),
             ("second-person", "plural", "you-pl"), ("third-person", "plural", "they"))
FA_TENSE_NOTE = (("progressive", "progressive"), ("imperfect", "past continuous"), ("future", "future"),
                 ("imperative", "imperative"),
                 ("preterite", "past"), ("past", "past"), ("present", "present"), ("perfect", "perfect"),
                 ("subjunctive", "subjunctive"), ("aorist", "subjunctive"))


def _fa_peel(rest):
    """The endings `rest` is made of, slot by slot: [(text, keys)], or None where it is not all endings."""
    best = None

    def go(s, slot, got):
        nonlocal best
        if not s:
            if best is None or len(got) < len(best):
                best = list(got)
            return
        for k in range(slot, len(FA_SLOTS)):
            for text, keys in FA_SLOTS[k]:
                if s.startswith(text):
                    go(s[len(text):], k + 1, got + [(text, keys)])
    go(rest, 0, [])
    if best:
        # one ending of two meanings is two pieces, each with its own sound (هایی: -hā plural, -yi a, one), never
        # the one sound twice
        best = [x for text, keys in best for x in (FA_TWO.get(text) or [(text, keys)])]
    return best


FA_SPOKEN_OWNERS = ("مون", "تون", "شون")
FA_BE_IMPERATIVE = {"باش": "you", "باشید": "you-pl", "باشین": "you-pl"}
FA_SUBJUNCTIVE_ASKERS = ("باید", "نباید", "بایست", "بایستی", "شاید", "اگر", "اگه", "تا", "که", "کاش", "کاشکی",
                         "مبادا", "بگذار", "بذار", "ممکن", "امیدوارم", "بهتر", "لازم", "قبل", "پیش", "بی‌آنکه",
                         "بدون", "مگر")


def _fa_wants_subjunctive(L, w):
    """Does a word before `w` in its clause ask for a subjunctive (باید, اگر, که, a form of خواستن)?"""
    b, n = w.get("_before"), 0
    if b is not None:
        f = lookup._fold(b.get("word") or "", L).replace(ZWNJ, "")
        if f.endswith("ه") and f not in ("داشته", "نداشته") and any(
                (h.get("pos") or "") == "verb" for h in b.get("_hits") or ()):
            return True         # after a participle: the perfect's subjunctive (لذت برده باشین: that you enjoyed)
    while b is not None and n < 8:
        f = lookup._fold(b.get("word") or "", L).replace(ZWNJ, "")
        if f in FA_SUBJUNCTIVE_ASKERS or re.match(r"(ن|نمی|می|ب)?(خواه|توان)|(ن)?(خواست|توانست)", f):
            return True
        b, n = b.get("_before"), n + 1
    return False


FA_TWO = {"هایی": [("ها", ("plural",)), ("یی", ("indefinite",))]}


FA_EZAFE_SIGNS = ("\u0650", "ۀ", "هٔ", "\u0654")      # a kasra, the ezafe's hamza on ه: the ezafe, written
FA_PERFECT_ENDS = ("ام", "ای", "است", "ایم", "اید", "اند", "ه")
# the person a perfect's ending says, written apart by a joiner (رفته‌اند), formal and spoken (رفته‌ن, اومده‌م)
# (no lone ی: شکسته‌ی is the participle with its ezafe, «the broken … of»)
FA_PERFECT_PERSON = {"ام": "I", "م": "I", "ای": "you", "است": "he", "ایم": "we", "یم": "we",
                     "اید": "you-pl", "ید": "you-pl", "ین": "you-pl", "اند": "they", "ن": "they"}


def _fa_form_hit(code, w, verb):
    """The dictionary's form row of the word under `verb` (نبود of بودن), as a hit: [hit] or []."""
    L = languages.get_or_default(code)
    c = lookup._conn(code)
    if c is None:
        return []
    word = w["word"]
    fs = [word, lookup._fold(word, L), lookup._fold(word, L).replace(ZWNJ, "")]
    if not verb.startswith("ن"):
        fs += [f[1:] for f in fs if f.startswith("ن")]       # the negative's: نبود as بود
    for f in dict.fromkeys(fs):
        row = c.execute("SELECT e.id, f.note FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? AND "
                        "e.headword = ? AND e.pos = 'verb' LIMIT 1", (f, verb)).fetchone()
        if row:
            return [{"headword": verb, "pos": "verb", "entry": row[0], "note": row[1] or ""}]
    return []


_FA_PRESENT_STEMS = {}


def _fa_two_way(L, word, head):
    """Is (ن)می + the past stem a shape of two tenses for this verb: "3sg" where the past stem is the present stem +
    د (خورد: خور + د, present «he eats»), "2pl" where it is the present stem + ید (رسید: رس + ید, «you (pl.)
    arrive»); else None.  The present stem is the dictionary's form row noted «present stem»."""
    if not head.endswith("ن") or len(head) < 3:
        return None
    w = word[1:] if word.startswith("نمی") and not head.startswith("ن") else word
    past = head[:-1]
    if not (w.startswith("می") and w[2:] == past):
        return None
    # (keyed by the dictionary file's stamp too, as lookup's connections are: a dictionary fetched again from
    # Settings while the server runs is read at once; tests-py, test_caches_see_a_changed_file)
    key = (head, lookup._stamp(lookup.path_for(L.code)))
    if key not in _FA_PRESENT_STEMS:
        c = lookup._conn(L.code)
        _FA_PRESENT_STEMS[key] = {r[0] for r in c.execute(
            "SELECT f.form FROM form f JOIN entry e ON e.id = f.entry_id WHERE e.headword = ? AND e.pos = 'verb' "
            "AND f.note LIKE '%present%stem%' AND f.note NOT LIKE '%past%'", (head,))} if c else set()
    pres = _FA_PRESENT_STEMS[key]
    if any(p + "د" == past for p in pres):
        return "3sg"
    if any(p + "ید" == past for p in pres):
        return "2pl"
    return None


FA_PAST_TENSES = ("past", "past continuous", "pluperfect", "past progressive")
FA_PRESENT_TENSES = ("present", "progressive", "future", "imperative")


def _fa_near_tense(L, w):
    """"past" or "present": the tense of the nearest finite verb of one shape in the same sentence (no stop between,
    nearest first, before or after), or None."""
    befores, afters = [], []
    b, a = w.get("_before"), w.get("_after")
    while b is not None and len(befores) < 12:
        befores.append(b)
        b = b.get("_before")
    while a is not None and len(afters) < 12:
        afters.append(a)
        a = a.get("_after") if not a.get("_stop") else None
    order = [x for pair in zip(befores + [None] * 12, afters + [None] * 12) for x in pair if x is not None]
    for v in order:
        hv = next((h for h in v.get("_hits") or () if (h.get("pos") or "") == "verb"), None)
        if hv is None or v is w:
            continue
        head = lookup._fold(hv.get("headword") or "", L)
        f = lookup._fold(v.get("word") or "", L).replace(ZWNJ, "")
        if _fa_two_way(L, f, head):
            continue
        t = (v.get("_perf") or (None,))[0] or v.get("_prog") or _fa_tense_by_shape(f, head)
        if t in FA_PAST_TENSES:
            return "past"
        if t in FA_PRESENT_TENSES:
            return "present"
    return None


FA_UNREAL = ("اگر", "اگه", "کاش", "کاشکی")         # (ای کاش: its کاش; اگرچه is no word of these)


def _fa_unreal(L, w):
    """Does the word's sentence hold اگر or کاش (اگه, کاشکی, ای کاش)?"""
    if w.get("_folds") is not None:
        fs = w["_folds"]
        at = [i for i, x in enumerate(fs) if x in FA_UNREAL]
        # (اگرچه, اگر چه: although, no condition)
        at = [i for i in at if not (fs[i] in ("اگر", "اگه") and i + 1 < len(fs) and fs[i + 1] == "چه")]
        if not at:
            return False
        # a present subjunctive in the sentence makes the condition real (می‌ترسیدم اگر فرار بکنم: if I ran, I was
        # afraid): no unreal one
        for v in w.get("_sentence_words") or ():
            hv = next((x for x in v.get("_hits") or () if (x.get("pos") or "") == "verb"), None)
            f = (v.get("fold") or "").replace(ZWNJ, "")
            if hv and f.startswith("ب") and not lookup._fold(hv.get("headword") or "", L).startswith("ب") and \
                    "subjunctive" in (hv.get("note") or "") and "past" not in (hv.get("note") or ""):
                return False
        return True
    for step in ("_before", "_after"):
        v = w.get(step)
        n = 0
        while v is not None and n < 60:
            if lookup._fold(v.get("word") or "", L).replace(ZWNJ, "") in FA_UNREAL:
                return True
            v = v.get(step)
            n += 1
    return False


def _fa_note(L, h, shape):
    """The form note of a verb's hit; for a negative the dictionary lists only without ن (نمی‌رسید: the look-up found
    رسید, «aorist you-pl, past he»), the note of the positive form as the dictionary writes it (می‌رسید: imperfect,
    third-person singular), which tells what the shape alone cannot."""
    note = h.get("note") or ""
    head = h.get("headword") or ""
    w = (shape or "").replace(ZWNJ, "")
    if not (w.startswith("نمی") and not head.startswith("ن")) or "imperfect" in note:
        return note
    c = lookup._conn(L.code)
    if c is None:
        return note
    for f in ("می" + ZWNJ + w[3:], "می" + w[3:]):
        row = c.execute("SELECT f.note FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? AND "
                        "e.headword = ? AND f.note != '' LIMIT 1", (f, head)).fetchone()
        if row:
            return row[0]
    return note


_FA_PASTS = None


def _fa_past_stems(head):
    """A Persian verb's past stems, the formal one first, then the spoken ones lib/lang/fa.spoken.verbs.tsv gives
    (اومد for آمد, تونست, خوند) and the rule's (-ān → -un: رسوند; -st without its t: خواس)."""
    global _FA_PASTS
    if _FA_PASTS is None:
        got = {}
        try:
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang", "fa.spoken.verbs.tsv")
            with open(path, encoding="utf-8") as f:
                rows = [ln.rstrip("\n").split("\t") for ln in f if ln.strip() and not ln.startswith("#")]
            for r in rows[1:]:
                if len(r) > 4 and r[4]:
                    got.setdefault(r[0], []).extend(x for x in r[4].split("|") if x)
        except OSError:
            pass
        _FA_PASTS = got
    past = head[:-1]
    out = [past] + _FA_PASTS.get(head, [])
    if past.endswith("اند"):
        out.append(past[:-3] + "وند")
    if past.endswith("ست"):
        out.append(past[:-1])
    # (after می a stem's first ا is often not written: میومد, میوفتاد; the stems here stand only after می)
    out += [x[1:] for x in out if x[:1] in ("ا", "آ") and len(x) > 3]
    return list(dict.fromkeys(x for x in out if len(x) > 1))


def _fa_tense_by_shape(word, head):
    """THE TENSE A PERSIAN VERB'S SHAPE SAYS, or None: the dictionary's form note merges every reading of one
    spelling (گرفتم is the past, and also a colloquial perfect; نمی‌کنم the present, and also an aorist and a
    subjunctive), so the shape decides where it can.  `word` folded without joiners, `head` the infinitive."""
    head = (head or "").split()[-1] if head else ""
    if not head.endswith("ن") or len(head) < 3:
        return None
    past = head[:-1]                                   # گرفتن -> گرفت, کردن -> کرد
    w = word
    if (w.startswith("ن") and not head.startswith("ن")) or (w.startswith("نمی") and not head.startswith("نمی")):
        w = w[1:]                                      # the negative: the tense is the rest's (نمی‌نویسم too)
    if w.startswith("می"):
        if w[2:] == past and past.endswith("د"):
            return None                                # می‌خواند: he reads, or he was reading (خوان + د)
        # (a spoken past stem too: می‌اومدم, می‌تونستم, می‌خوندن)
        return "past continuous" if any(w[2:].startswith(p) for p in _fa_past_stems(head)) else "present"
    if w.startswith("خواه"):
        return "future"
    if w.startswith(past):
        rest = w[len(past):]
        if rest.startswith("ه") and rest[1:] in FA_PERFECT_ENDS + ("",):
            return "perfect"
        if rest in ("", "م", "ی", "یم", "ید", "ند"):
            return "past"
        return None
    if w.startswith("ب") and not head.startswith("ب"):
        return "subjunctive"
    return None


def _fa_not(word, head):
    """A participle without its «not» (ندیده: دیده, نیامده: آمده), or the word itself: the head's own past stem has to
    follow the ن, so that نوشته of نوشتن keeps its letter."""
    past = head[:-1] if head.endswith("ن") else ""
    if past and word.startswith("نیا") and past.startswith("آ"):
        return "آ" + word[3:] if ("آ" + word[3:]).startswith(past) else word
    return word[1:] if past and word.startswith("ن") and word[1:].startswith(past) else word


def _fa_verb_form(note, table, word="", head="", tense=None):
    note = note or ""
    who = next((k for a, b, k in FA_PERSON if a in note and b in note), None)
    if tense is None:
        tense = _fa_tense_by_shape(word, head) if word else None
        if tense == "past" and head.endswith("ن"):
            # the past's person is its ending, whatever else the note merges in (نوشید: he drank, never «you»)
            w = word[1:] if word.startswith("ن") and not head.startswith("ن") else word
            rest = w[len(head) - 1:] if w.startswith(head[:-1]) else None
            who = {"": "he", "م": "I", "ی": "you", "یم": "we", "ید": "you-pl", "ند": "they"}.get(rest, who)
    m = re.fullmatch(r"(ن)?باش(یم|ید|ین|ند|م|ی|د)", word or "") if head == "بودن" else None
    if m:
        # بودن's subjunctive is باش + the person (باشند: they be), whatever the note says (the dictionary: «past»)
        tense = "subjunctive"
        who = {"م": "I", "ی": "you", "د": "he", "یم": "we", "ید": "you-pl", "ین": "you-pl", "ند": "they"}[m.group(2)]
    if tense is None and head == "داشتن" and word and not word.startswith(("داشت", "نداشت", "بدار")):
        # داشتن'S PRESENT IS WRITTEN WITHOUT می (دارند, دارم, داره: they have, I have, he has), and its
        # subjunctive is داشته باشد: the dictionary calls دار- the aorist and merges a «past» into its note.  (Any
        # other verb without می or ب is its subjunctive, کار کند, as the note's aorist says)
        tense = "present"
    if tense is None:
        # by the note, word by word («imperfect» holds no «perfect»): the plainest reading first, a reading the
        # note merges in after it (perfect, subjunctive, aorist) only where nothing plainer is there
        said = set(re.findall(r"[\w-]+", note))
        tense = next((k for a, k in FA_TENSE_NOTE if a in said), None)
    if tense == "present" and word and head.endswith("ن") and head not in ("داشتن", "بودن") and \
            "aorist" in re.findall(r"[\w-]+", note) and not (word[1:] if word.startswith("ن") else word).startswith("می"):
        # A FORM WITHOUT می THE NOTE CALLS BOTH AORIST AND PRESENT (شوم: aorist …, present) is the subjunctive, as
        # every verb but داشتن makes its present with می (بلند شوم: that I get up)
        tense = "subjunctive"
    if tense == "subjunctive" and "imperative" in note and word and head:
        # THE IMPERATIVE: ب and the present stem with no person's ending (بگیر, بخوان); the dictionary's note
        # merges it with the subjunctive, the shape tells them apart
        w = word[1:] if word.startswith("ب") else word
        if not w.endswith(("م", "ی", "د", "یم", "ید", "ند")) or "subjunctive" not in note:
            tense = "imperative"
    if who is None and word and head and tense in ("present", "past continuous") and \
            (word[1:] if word.startswith("ن") else word).startswith("می"):
        # THE PERSON THE ENDING SPELLS, where the note names none (توانم: I)
        w = word[1:] if word.startswith("ن") and not head.startswith("ن") else word
        w2 = w[2:] if w.startswith("می") else w
        stem_end = w2[len(head) - 1:] if tense in ("past", "past continuous") and w2.startswith(head[:-1]) else None
        if tense == "present":          # می‌تواند: توان + د, he, never «they» (the stem's own ن before the د)
            import glossforms
            stem = glossforms._fa_stems(head)
            stem_end = w2[len(stem[0]):] if stem and stem[0] and w2.startswith(stem[0]) else None
        for end, k in (("یم", "we"), ("ید", "you-pl"), ("ند", "they"), ("م", "I"), ("ی", "you"), ("د", "he")):
            if (stem_end if stem_end is not None else w).endswith(end) and len(w) > len(end) + 1:
                who = k
                break
        else:
            if tense in ("past", "past continuous") and stem_end == "":
                who = "he"
    if tense == "subjunctive" and word and word.startswith("ب") and not head.startswith("ب"):
        # THE PERSON A SUBJUNCTIVE'S ENDING SPELLS, where its stem is known: the note merges several (بیاید: he, never
        # «you»; بیایید: you)
        import glossforms
        stem, said = (glossforms._fa_stems(head) or ("", ""))[:2]
        w = "آ" + word[3:] if word.startswith("بیا") and stem.startswith("آ") else word[1:]
        rest = w[len(stem):] if stem and w.startswith(stem) else ""
        if len(rest) > 1 and rest[0] == "ی" and glossforms._fa_vowel_end(stem, said):
            rest = rest[1:]             # (the glide: بیا-ی-د he comes, بیا-ی-ید you come)
        who = {"م": "I", "ی": "you", "د": "he", "یم": "we", "ید": "you-pl", "ند": "they"}.get(rest, who)
    bits = [table.get(x, x) for x in (who, tense) if x]
    return ", ".join(bits)


# AN OBJECT CLITIC ON A VERB (گرفتمش: I took it, نمی‌رسوندمت: I wouldn't bring you): the pronoun it stands for
FA_OBJECT = {"مان": "obj-us", "تان": "obj-you-pl", "شان": "obj-them", "مون": "obj-us", "تون": "obj-you-pl",
             "شون": "obj-them", "م": "obj-me", "ت": "obj-you", "ش": "obj-him"}
FA_CLITIC_SOUND = {"am": "م", "at": "ت", "aš": "ش", "emān": "مان", "etān": "تان", "ešān": "شان", "mān": "مان",
                   "tān": "تان", "šān": "شان"}


def _fa_verb_object(L, w, word, spoken):
    """(the verb's shape without its object clitic, the clitic or "").  The spoken pass says it in its parts
    (نمی‌رساندم + ت); the dictionary's affix rules in their route ("the -aš clitic taken off")."""
    note = ((w.get("_hits") or [{}])[0].get("note") or "")
    who = next((k for x, y, k in FA_PERSON if x in note and y in note), None)
    # the person's own ending must be there before it: نمی‌رساند + م is the 1sg, not an object «me»
    ending = {"I": ("م",), "you": ("ی",), "we": ("یم",), "you-pl": ("ید", "ین"), "they": ("ند", "ن")}.get(who, ("",))
    parts = spoken.get("parts") or []
    if len(parts) == 2 and lookup._fold(parts[1], L) in FA_OBJECT:
        shape = lookup._fold(parts[0], L).replace(ZWNJ, "")
        if shape.endswith(ending):
            return shape, lookup._fold(parts[1], L)
        return word, ""
    m = re.match(r"the -(\w+) clitic taken off", w.get("_via") or "")
    obj = FA_CLITIC_SOUND.get(m.group(1)) if m else None
    if obj and word.endswith(obj) and word[:-len(obj)].endswith(ending):
        return word[:-len(obj)], obj
    return word, ""


FA_PREPOSITIONS = ("با", "از", "به", "در", "بی", "برای", "بدون", "تا", "پس از", "بر")
# the words that show a thing (here it is, there it is), whose clitic is what they show
FA_PRESENTATIVES = ("ایناها", "اوناها", "اینهاها", "آنهاها")


def _fa_parse_noun_whole(L, w):
    """Does the parse call the word a NOUN whose lemma is the whole word as written (برخورداری: برخورداری)."""
    return any((pw.upos or "") == "NOUN" and lookup._fold(pw.lemma or "", L) == w["fold"]
               for pw in w.get("_parse") or ())


def _fa_noun_place(L, w):
    prev, nxt = w.get("_before"), w.get("_after")
    if nxt is not None and lookup._fold(nxt.get("word") or "", L) == "را":
        return True
    if prev is None:
        return True
    return lookup._fold(prev.get("word") or "", L) in FA_PREPOSITIONS or \
        ((prev.get("_hits") or [{}])[0].get("pos") or "") == "prep"


def _persian(L, w, table):
    hits = w.get("_hits") or []
    word = lookup._fold(w["word"], L)
    out = {"pieces": [], "source": ""}
    # the ezafe the group put on this word (glossunits: written, or the parse's)
    if w.get("_ezafe"):
        raw = w["word"]
        sign = next((x for x in ("\u200cی", "\u200cي", "\u0650", "\u0654") if raw.endswith(x)), "")
        if not sign and raw.endswith("ی") and raw[:-1].endswith(("ا", "و")) and len(raw) > 2:
            sign = "ی"          # after ا or و the ezafe's glide is written on (صدای, موی)
        out["pieces"].append(_piece("-e", "ezafe", table, written=sign.lstrip("\u200c")))
        out["source"] = "rule"
    if not hits:
        return out if out["pieces"] else {}
    h = hits[0]
    head = lookup._fold(h.get("headword") or "", L)
    out["base"] = h.get("headword") or ""
    if h.get("composed"):
        # A PREFIX AND A NOUN, COMPOSED (glossunits._fa_prefixed: پرمعنی «full of meaning», بی‌نورش «without
        # light, his», کم‌سن‌وسال‌ترین «the least aged»): the prefix named, the noun's own endings, the degree
        c = h["composed"]
        out["pieces"].append(_piece({"پر": "por-", "بی": "bi-", "کم": "kam-", "هم": "ham-"}.get(c["prefix"], c["prefix"]),
                                    c["key"], table, written=c["prefix"]))
        if c.get("and"):
            out["base"] += " و " + c["and"]
        rest = lookup._fold(c.get("rest") or "", L).replace(ZWNJ, "")
        head0 = head.replace(ZWNJ, "")
        for text, keys in (_fa_peel(rest[len(head0):]) or []) if rest.startswith(head0) and rest != head0 else []:
            for k in keys:
                out["pieces"].append(_piece(FA_SOUND.get(text, "-" + text), k, table, written=text))
        if c.get("degree"):
            d = c["degree"]
            out["pieces"].append(_piece(FA_SOUND.get(d, "-" + d), "superlative" if d == "ترین" else "comparative",
                                        table, written=d))
        out["source"] = "rule"
        out["composed"] = True
        return out
    spoken = h.get("spoken") or {}
    perf = w.get("_perf")
    if perf and perf[0] == "aux":
        return {}               # بودن after a participle: the participle carries the group's one name
    if perf:
        out["base"] = next((x.get("headword") for x in hits if (x.get("pos") or "") == "verb"), out.get("base"))
        out["form"] = ", ".join(table.get(x, x) for x in (perf[1], perf[0]) if x)
        verb = lookup._fold(out["base"] or "", L).split(" ")[-1]
        if _fa_not(word.replace(ZWNJ, ""), verb) != word.replace(ZWNJ, ""):
            out["pieces"].append(_piece("-na-", "negative", table, written="ن"))    # ندیده بودم: I had NOT seen
        out["source"] = "rule"
        return out
    if (h.get("pos") or "") == "verb":
        if w.get("_prog") == "aux":
            return {}           # داشتن of the progressive: the group's verb carries the one name
        prog = w.get("_prog")
        shape, obj = _fa_verb_object(L, w, word.replace(ZWNJ, ""), spoken)
        form = _fa_verb_form(_fa_note(L, h, shape), table, shape, lookup._fold(h.get("headword") or "", L),
                             tense=prog if prog in ("progressive", "past progressive") else None)
        two = None if prog else _fa_two_way(L, shape.replace(ZWNJ, ""), lookup._fold(h.get("headword") or "", L))
        if two:
            # A SHAPE THAT IS BOTH (نمی‌خورد: he does not eat / he was not eating; می‌رسید: you (pl.) arrive / he was
            # arriving): the tense of the nearest verb of one shape in the sentence; with none, both
            near = _fa_near_tense(L, w)
            present = ", ".join(table.get(x, x) for x in (("he" if two == "3sg" else "you-pl"), "present"))
            past = ", ".join(table.get(x, x) for x in ("he", "past continuous"))
            # (with none, the likelier first: where a neighbour decides in the collections, the past 30 to 15 for
            # نمی‌خورد's kind, 57 to 11 for می‌رسید's)
            form = past if near == "past" else present if near == "present" else \
                past + " " + table["or"] + " " + (table["present"] if two == "3sg" else present)
        b = w.get("_before")
        hb = ((b or {}).get("_hits") or [{}])[0]
        if b is not None and hb.get("headword") == "خواستن" and \
                lookup._fold(b.get("word") or "", L).replace(ZWNJ, "").startswith(("خواه", "نخواه")) and \
                word.replace(ZWNJ, "") == lookup._fold(h.get("headword") or "", L)[:-1]:
            # THE FUTURE'S VERB is its past stem, no past of its own (خواهند ماند: they will remain, not «he
            # remained»): its person and tense are the auxiliary's, named on it too
            bw = lookup._fold(b.get("word") or "", L).replace(ZWNJ, "")
            form = _fa_verb_form(hb.get("note"), table, bw[1:] if bw.startswith("ن") else bw, "خواستن")
        if lookup._fold(h.get("headword") or "", L) == "بودن" and shape in FA_BE_IMPERATIVE and \
                not _fa_wants_subjunctive(L, w):
            # بودن'S IMPERATIVE is its subjunctive's shape (زود باشین!: be quick): where nothing before it in its
            # clause asks for a subjunctive (باید, اگر, تا, که, شاید, a form of خواستن)
            form = ", ".join(table.get(x, x) for x in (FA_BE_IMPERATIVE[shape], "imperative"))
        if w.get("_joined") and b is not None and (prog is None) and form and "perfect" in form and \
                word.replace(ZWNJ, "").endswith("ه") and any("participle" in (x.get("note") or "") for x in
                                                             (w.get("_hits") or ()) if (x.get("pos") or "") == "verb"):
            # A PARTICIPLE WRITTEN ONTO THE NOUN BEFORE IT (کرم‌خورده: worm-eaten, دل‌شکسته) is the compound
            # adjective's participle, no person's perfect
            form = table.get("participle", "participle")
        joined = [lookup._fold(x, L) for x in w["word"].split(ZWNJ)]
        if len(joined) == 2 and joined[1] in FA_PERFECT_PERSON and joined[0].endswith("ه") and not prog and \
                not w.get("_ezafe") and \
                any(joined[0].lstrip("ن")[:-1] == p or _fa_not(joined[0], p + "ن")[:-1] == p
                    for p in _fa_past_stems(lookup._fold(h.get("headword") or "", L))):
            # A PERFECT WRITTEN WITH ITS ENDING APART (رفته‌اند, spoken اومده‌م, گفته‌ن): the ending's person, perfect
            form = ", ".join(table.get(x, x) for x in (FA_PERFECT_PERSON[joined[1]], "perfect"))
        sw = shape.replace(ZWNJ, "")
        sw = sw[1:] if sw.startswith("نمی") else sw
        hv = lookup._fold(h.get("headword") or "", L)
        stem = next((p for p in (_fa_past_stems(hv) if len(hv) > 2 else ()) if sw[2:].startswith(p)), None)
        if form and not two and not prog and sw.startswith("می") and stem and \
                sw[2:][len(stem):] in ("", "م", "ی", "یم", "ید", "ند", "ین", "ن") and \
                "past continuous" not in form and table.get("present", "present") not in form and \
                form.split(";")[0].endswith(table.get("past", "past")):
            # (ن)می + THE PAST STEM is the past continuous where no present shares the shape (می‌شد: شو is شدن's
            # present stem), whatever the dictionary's merged note says
            head_, _sep, tail_ = form.partition(";")
            form = head_[:-len(table.get("past", "past"))] + table.get("past continuous", "past continuous") + \
                (_sep + tail_ if _sep else "")
        if form and table.get("past continuous", "past continuous") in form and _fa_unreal(L, w):
            # A PAST CONTINUOUS IN A SENTENCE WITH اگر OR کاش is the unreal condition's, in its if-clause and its
            # main clause alike (اگر می‌دانستم، می‌گفتم: if I knew, I would say)
            form += "; " + table.get("unreal", "here: would …")
        if obj:
            out["pieces"].append(_piece(FA_SOUND.get(obj, "-" + obj), FA_OBJECT[obj], table, written=obj))
        if spoken:
            form = (form + "; " if form else "") + table["colloquial"]
        if form and lookup._fold(h.get("headword") or "", L) != word:
            out["form"] = form
            out["source"] = "dictionary"
        if word.startswith("نمی") or (word.startswith("ن") and not head.startswith("ن")):
            out["pieces"].append(_piece("ne-" if word.startswith("نمی") else "na-", "negative", table,
                                         written="نمی" if word.startswith("نمی") else "ن"))
        return out if (out.get("form") or out["pieces"]) else {}
    written_ezafe = w["word"].endswith(FA_EZAFE_SIGNS)
    parts = spoken.get("parts") or []
    if len(parts) == 2 and lookup._fold(parts[1], L) in FA_OBJECT and (h.get("pos") or "") in ("prep", "pron"):
        # a preposition or a pronoun with its clitic written straight on (برات: برای + ت, «you»), on any page
        ob = lookup._fold(parts[1], L)
        out["pieces"].append(_piece(FA_SOUND.get(ob, "-" + ob), FA_OBJECT[ob], table, written=ob))
        out["source"] = "dictionary"
        return out
    rest = lookup._fold(parts[1], L) if len(parts) == 2 else (word[len(head):] if word.startswith(head) else "")
    if head in FA_PRESENTATIVES and rest in FA_OBJECT:
        # A PRESENTATIVE'S CLITIC IS THE THING SHOWN, never a possessor: ایناهاش is «here it is», اوناهاش «there
        # he is» (no «his»)
        out["pieces"].append(_piece(FA_SOUND.get(rest, "-" + rest), FA_OBJECT[rest], table, written=rest))
        out["source"] = "dictionary"
        return out
    if len(parts) == 2 and lookup._fold(parts[1], L) == "را" and w["fold"].endswith(("و", "رو")):
        # the object marker said -o (چیو, اینو: چی را), on any page
        out["pieces"].append(_piece("-o", "object", table, written="رو" if w["fold"].endswith("رو") else "و"))
        out["source"] = "dictionary"
        return out
    if w.get("_register", "spoken") != "spoken" and spoken:
        # A WRITTEN PAGE names no spoken ending: اینکه, تخم‌مرغ are no این + که + «coll.»; the word as written
        spoken = {}
        if lookup._fold(w["word"], L) == head or not w["fold"].startswith(head):
            return out if out["pieces"] else {}
    formal = lookup._fold(spoken.get("as") or w["word"], L) if not written_ezafe else lookup._fold(w["word"], L)
    if spoken.get("parts") and len(spoken["parts"]) > 1 and not written_ezafe:
        # (a written kasra is the ezafe, never the spoken copula -e the spoken pass would read in it: جایِ)
        # the spoken pass took it apart: its formal pieces, named
        for part in spoken["parts"][1:]:
            got = _fa_peel(lookup._fold(part, L))
            for text, keys in got or [(part, ("colloquial",))]:
                if (h.get("pos") or "") == "prep" and text in FA_OBJECT:
                    keys = (FA_OBJECT[text],)       # بهش: to him
                for k in keys:
                    out["pieces"].append(_piece(FA_SOUND.get(text, "-" + text), k, table, written=text))
        out["pieces"].append(_piece("", "colloquial", table)) if spoken.get("kind") else None
        out["source"] = "dictionary"
        return out
    if formal.startswith(head) and len(formal) > len(head):
        got = _fa_peel(formal[len(head):])
        if got and w.get("_ezafe") and got[-1][0] in ("ی", "یی") and got[-1][1] == ("indefinite",):
            got = got[:-1]          # خانه‌ی: the ی after ه is the ezafe's glide, already named
        elif got == [("ی", ("indefinite",))] and head.endswith(("ا", "و")):
            # جای, سزای: after ا or و the indefinite is written یی (جایی); a lone ی is the ezafe's glide
            out["pieces"].append(_piece("-ye", "ezafe", table, written="ی"))
            out["source"] = "rule"
            got = []
        elif got == [("ی", ("indefinite",))] and (h.get("pos") or "") == "adj" and _fa_noun_place(L, w):
            # THE ی THAT MAKES A NOUN OF AN ADJECTIVE (با خوشحالی: with happiness, شادمانی: joy): where only a noun
            # stands (after a preposition, before را, opening the sentence); after a noun it is the indefinite
            # (مرد خوشحالی: a happy man)
            got = [("ی", ("ness",))]
        elif got == [("ی", ("indefinite",))] and (h.get("pos") or "") == "adj" and _fa_parse_noun_whole(L, w):
            # the parse's NOUN with the whole word its lemma, of an adjective's head: the noun the ی makes
            # (سلامتی و برخورداری: «possessing», no «a possessing one»); an adjective's indefinite is ADJ (مرد خاصی)
            got = [("ی", ("ness",))]
        if got and w.get("_register", "spoken") != "spoken":
            # (on a written page no spoken copula -ه, which a word's own letters can be; a spoken possessive -شون,
            # -مون, -تون nothing else spells is still the person's, without «coll.»: بچه‌شون is «their child»)
            got = [(t, tuple(x for x in k if x != "colloquial")) for t, k in got
                   if "colloquial" not in k or t in FA_SPOKEN_OWNERS]
        if got:
            for text, keys in got:
                for k in keys:
                    if (h.get("pos") or "") == "prep" and text in FA_OBJECT:
                        k = FA_OBJECT[text]         # after a preposition the clitic is its object (ازت: from you)
                    out["pieces"].append(_piece(FA_SOUND.get(text, "-" + text), k, table, written=text))
            out["source"] = "dictionary"
    return out if out["pieces"] else {}


# ------------------------------------------------------------------------------------------ Turkish
_V = "aeıioöuü"
_FRONT = "eiöü"


def _alts(*forms):
    return tuple(forms)


# Starlang's tags (lib/analyzer_starlang.py) -> (key, written shapes); a shape "" is a tag with no letters
TR_MORPH = {
    "A3PL": ("plural", _alts("ler", "lar")),
    "P1SG": ("my", _alts("im", "ım", "um", "üm", "m")), "P2SG": ("your", _alts("in", "ın", "un", "ün", "n")),
    "P3SG": ("his", _alts("i", "ı", "u", "ü", "si", "sı", "su", "sü")),
    "P1PL": ("our", _alts("imiz", "ımız", "umuz", "ümüz", "miz", "mız", "muz", "müz")),
    "P2PL": ("your-pl", _alts("iniz", "ınız", "unuz", "ünüz", "niz", "nız", "nuz", "nüz")),
    "P3PL": ("their", _alts("leri", "ları")),
    "P3SG|ACC": ("his or object", ()),
    "ACC": ("object", _alts("i", "ı", "u", "ü", "yi", "yı", "yu", "yü", "ni", "nı", "nu", "nü")),
    "DAT": ("to", _alts("e", "a", "ye", "ya", "ne", "na")),
    "LOC": ("in", _alts("de", "da", "te", "ta", "nde", "nda")),
    "ABL": ("from", _alts("den", "dan", "ten", "tan", "nden", "ndan")),
    "GEN": ("of", _alts("in", "ın", "un", "ün", "nin", "nın", "nun", "nün", "im", "ım")),
    "INS": ("with", _alts("le", "la", "yle", "yla")), "EQU": ("like", _alts("ce", "ca", "ça", "çe")),
    "NEG": ("not", _alts("me", "ma", "mi", "mı", "mu", "mü", "m")),
    "PAST": ("past", _alts("di", "dı", "du", "dü", "ti", "tı", "tu", "tü", "ydi", "ydı", "ydu", "ydü")),
    "NARR": ("reported", _alts("miş", "mış", "muş", "müş", "ymiş", "ymış", "ymuş", "ymüş")),
    "FUT": ("will", _alts("ecek", "acak", "yecek", "yacak", "eceğ", "acağ", "yeceğ", "yacağ")),
    "PROG1": ("ing", _alts("iyor", "ıyor", "uyor", "üyor", "yor")),
    "PROG2": ("ing", _alts("mekte", "makta")),
    "AOR": ("aorist", _alts("r", "ir", "ır", "ur", "ür", "er", "ar", "z", "")),
    "COND": ("if", _alts("se", "sa", "yse", "ysa")),
    "ABLE": ("can", _alts("ebil", "abil", "yebil", "yabil", "e", "a", "ye", "ya")),
    "NEC": ("must", _alts("meli", "malı")), "OPT": ("let", _alts("e", "a", "ye", "ya")),
    "DESR": ("if", _alts("se", "sa")),
    "A1SG": ("I", _alts("m", "im", "ım", "um", "üm", "yim", "yım", "yum", "yüm")),
    "A2SG": ("you", _alts("n", "sin", "sın", "sun", "sün", "")),
    "A1PL": ("we", _alts("k", "iz", "ız", "uz", "üz", "yiz", "yız", "yuz", "yüz", "lim", "lım")),
    "A2PL": ("you-pl", _alts("niz", "nız", "nuz", "nüz", "siniz", "sınız", "sunuz", "sünüz", "in", "ın", "un",
                             "ün", "yin", "yın", "iniz", "ınız")),
    "INF": ("to-inf", _alts("mek", "mak")), "INF2": ("verbal noun", _alts("me", "ma")),
    "INF3": ("verbal noun", _alts("iş", "ış", "uş", "üş", "yiş", "yış")),
    "WITH": ("with", _alts("li", "lı", "lu", "lü")), "WITHOUT": ("without", _alts("siz", "sız", "suz", "süz")),
    "NESS": ("ness", _alts("lik", "lık", "luk", "lük", "liğ", "lığ", "luğ", "lüğ")),
    "AGT": ("one who", _alts("ci", "cı", "cu", "cü", "çi", "çı", "çu", "çü")),
    "REL": ("which is", _alts("ki", "kü")),
    "PASS": ("passive", _alts("il", "ıl", "ul", "ül", "in", "ın", "un", "ün", "n", "l")),
    "CAUS": ("causative", _alts("t", "dir", "dır", "dur", "dür", "tir", "tır", "tur", "tür", "ir", "ır", "ur",
                                "ür", "ar", "er")),
    "REFLEX": ("reflexive", _alts("in", "ın", "un", "ün", "n")), "RECIP": ("reciprocal", _alts("iş", "ış", "uş", "üş", "ş")),
    "WHEN": ("when", _alts("ince", "ınca", "unca", "ünce", "yince", "yınca", "yunca", "yünce")),
    "BYDOINGSO": ("by", _alts("erek", "arak", "yerek", "yarak")),
    "AFTERDOINGSO": ("and then", _alts("ip", "ıp", "up", "üp", "yip", "yıp", "yup", "yüp")),
    "WHILE": ("while", _alts("ken", "yken")),
    "PRESPART": ("who", _alts("en", "an", "yen", "yan")),
    "IMP3": ("let", _alts("sin", "sın", "sun", "sün")),
    # the copula's past, reported and if on a word that is not a verb (sivri-ydi, güzel-di, ev-miş)
    "CPAST": ("past", _alts("ydi", "ydı", "ydu", "ydü", "di", "dı", "du", "dü", "ti", "tı", "tu", "tü")),
    "CNARR": ("reported", _alts("ymiş", "ymış", "ymuş", "ymüş", "miş", "mış", "muş", "müş")),
    "CCOND": ("if", _alts("yse", "ysa", "se", "sa")),
    "PASTPART": ("which is", _alts("dik", "dık", "duk", "dük", "tik", "tık", "tuk", "tük", "diğ", "dığ", "duğ",
                                   "düğ", "tiğ", "tığ", "tuğ", "tüğ")),
    "FUTPART": ("will", _alts("ecek", "acak", "yecek", "yacak", "eceğ", "acağ", "yeceğ", "yacağ")),
    "NARRPART": ("reported", _alts("miş", "mış", "muş", "müş")),
    "COP": ("is (cop.)", _alts("dir", "dır", "dur", "dür", "tir", "tır", "tur", "tür")),
    "BECOME": ("become", _alts("leş", "laş")),
    "ADAMANTLY": ("while", _alts("cesine", "casına")),
    "SINCEDOINGSO": ("when", _alts("eli", "alı", "yeli", "yalı")),
    "WITHOUTHAVINGDONESO": ("without", _alts("meden", "madan")),
    "PROB": ("will", _alts("ebil", "abil")),
    "DIM": ("diminutive", _alts("cik", "cık", "cuk", "cük", "ciğ", "cığ", "çik", "çık")),
}
# tags with no letters of their own (they say what the word is, or the zero of a person)
TR_ZERO = {"A3SG", "PNON", "NOM", "POS", "ZERO", "IMP", "PRES", "NOUN", "VERB", "ADJ", "ADVERB", "ADV", "PRON",
           "PROP", "NUM", "CARD", "ORD", "CONJ", "POSTP", "DET", "INTERJ", "QUES", "PERS", "DEMONSP", "REFLEXP",
           "QUANTP", "QUESP", "DUP", "PUNC", "REAL", "DATE", "TIME", "PERCENT", "RANGE", "FRACTION", "DISTRIB",
           "SINCE", "INSTEADOFDOINGSO", "STARTCOMPOUND", "PCDAT", "PCACC", "PCGEN", "PCINS", "PCABL", "PCNOM",
           "HASTILY", "JUSTLIKE", "AS", "ASIF", "LY", "RELATED", "ACQUIRE", "FEELLIKE", "NOTSTATE", "ABBR",
           "PERSONAL", "TOOLIKE", "QUESTION", "EVERYTIME", "REPEAT", "STAY", "START", "ALMOST", "NEGPRES"}
_VOICED = {"p": "b", "t": "d", "ç": "c", "k": "ğ", "g": "ğ"}


def _tr_stems(root):
    """The shapes a root takes in a word: as it is, its last p t ç k voiced (kitap -> kitab), a two-syllable
    root's last high vowel dropped (burun -> burn), su/ne with a y (handled by the suffix's y)."""
    out = [root]
    if root and root[-1] in _VOICED:
        out.append(root[:-1] + _VOICED[root[-1]])
        if root[-1] == "k":
            out.append(root[:-1] + "g")
    m = re.match(r"^(.*[^aeıioöuü])([ıiuü])([^aeıioöuü])$", root)
    if m and sum(ch in _V for ch in root) >= 2:
        out.append(m.group(1) + m.group(3))
    if root in ("de", "ye"):
        out.append(root[0] + "i")
    return out


def _tr_segment(surface, root, tags):
    """The word cut into the root and one piece per tag that has letters: [(text, tag)] joining back to
    `surface`, or None where the tags' shapes cannot make it."""
    s = surface
    extra = [root[:-1]] if "PROG1" in tags and root[-1:] in ("a", "e") else []    # iste: ist-iyor
    for stem in _tr_stems(root) + extra:
        if not s.startswith(stem):
            continue
        rest = s[len(stem):]
        seq = [t for t in tags if t in TR_MORPH]
        if "IMP" in tags and "A3SG" in tags and "IMP3" not in seq:
            seq = seq + ["IMP3"]        # the order's third person is written: gel-sin «let him come» (Gelsin)
        got = _tr_fit(rest, seq, 0)
        if got is not None:
            return [(stem, "ROOT")] + got
    return None


def _tr_fit(rest, tags, k):
    if k == len(tags):
        return [] if not rest else None
    tag = tags[k]
    if tag in TR_ZERO and tag not in TR_MORPH:
        return _tr_fit(rest, tags, k + 1)
    shapes = TR_MORPH.get(tag, (tag, ("",)))[1]    # a tag this table lacks is taken to have no letters
    for shape in sorted(shapes, key=len, reverse=True):
        if rest.startswith(shape):
            nxt = _tr_fit(rest[len(shape):], tags, k + 1)
            if nxt is not None:
                return ([(shape, tag)] if shape else []) + nxt
    # a person's zero (A3SG has none; A2SG of the imperative) or an aorist's zero shape
    if "" in shapes:
        return _tr_fit(rest, tags, k + 1)
    return None


_AGREE = ("Case", "Number", "Person[psor]", "Number[psor]", "Tense", "Polarity", "Person", "Mood", "VerbForm",
          "Evident", "Aspect")


def _tr_choose(cands, syntax_word):
    """Starlang's parse most consistent with UDPipe's reading of the sentence: the same part of speech, then the
    most features in common; Starlang's own first where UDPipe says nothing."""
    if not cands:
        return None, "none"
    if syntax_word is None:
        return cands[0], "first"
    up = syntax_word.upos or ""
    feats = dict(syntax_word.feats or {})
    lemma = (syntax_word.lemma or "").lower()

    def score(c):
        cf = dict(c.feats or {})
        same = sum(1 for k in _AGREE if k in feats and cf.get(k) == feats[k])
        diff = sum(1 for k in _AGREE if k in feats and k in cf and cf[k] != feats[k])
        nominal = {"NOUN", "ADJ", "PROPN", "PRON"}
        kin = (c.upos or "") == up or ((c.upos or "") in nominal and up in nominal)
        # the features before the root: UDPipe's lemma of an unknown word is a guess (taşı for taşına), its case
        # and possessive are what it read
        return ((c.upos or "") == up, kin, same - diff, (c.root or "").lower() == lemma, -c.rank)
    best = max(cands, key=score)
    return best, "udpipe"


def _tr_tags(cand):
    groups = (cand.raw or {}).get("groups") or ()
    tags = []
    for g in groups:
        tags.extend(g.split("+"))
    return tags


def _turkish(L, w, table):
    word = w["word"]
    low = lookup._fold(word, L)
    m = re.match(r"^(.+?)(['’])(.+)$", word)
    if m:
        # a name's apostrophe is already the seam (İstanbul'da, İstanbul'da-ki): the rest is endings only
        head, mark, tail = m.groups()
        got = _tr_bare(lookup._fold(tail, L), False)
        if not got:
            return {}
        texts, k = [], 0
        for shape, _t in got:
            texts.append(tail[k:k + len(shape)])
            k += len(shape)
        return {"base": head, "segmentation": head + mark + "-".join(texts),
                "pieces": [_piece(x, TR_MORPH[t][0], table) for x, (_s, t) in zip(texts, got)], "source": "rule",
                "chosen_by": "rule"}
    first = (w.get("_hits") or [None])[0]
    if first and first.get("with"):
        tail = re.search(r"(y?l[ae])$", low)
        return {"base": first.get("headword"), "pieces": [_piece("-" + tail.group(1), "with", table)],
                "source": "rule", "chosen_by": "rule"}    # onunla: o + with
    if first and first.get("pos") in TR_AS_ITSELF and lookup._fold(first.get("headword") or "", L) == low:
        return {}               # the dictionary's word as written, one that takes no ending: yazın "in summer" is
                                # no yaz + -ın, gene "again" no gen + -e
    return _tr_beside(w, _turkish_cut(L, w, table, word, low), table)


TR_YOU_WORDS = ("sen", "senin", "seni", "sana", "sende", "senden", "seninle", "siz", "sizin", "sizi", "size",
                "sizde", "sizden", "sizinle")
TR_YOU_ENDS = ("sın", "sin", "sun", "sün", "dın", "din", "dun", "dün", "tın", "tin", "tun", "tün", "sınız", "siniz",
               "sunuz", "sünüz")
TR_CASES = ("to", "in", "from", "object", "of", "with")
TR_OWNERS = {"benim": "my", "senin": "your", "onun": "his", "bizim": "our", "sizin": "your-pl", "onların": "their"}


def _tr_no_you(w, out, table):
    """-(I)n BEFORE A CASE IN A SENTENCE WITH NO «YOU»: the third person's -I and its n (üzer-i-n-e, alt-ı-n-da-ki:
    on it, under it), never «your», which the analyzer gives where it has no third person's parse; after a genitive
    always (masanın üzerine)."""
    pieces = (out or {}).get("pieces") or []
    k = next((n for n, p in enumerate(pieces[:-1]) if p["key"] == "your" and pieces[n + 1]["key"] in TR_CASES
              and p["text"].strip("-") in ("n", "ın", "in", "un", "ün")), None)
    if k is None:
        return out
    seen, cur = [], w.get("_before")
    while cur is not None and len(seen) < 30:
        seen.append(cur)
        cur = cur.get("_before")
    cur = w.get("_after")
    while cur is not None and len(seen) < 60:
        seen.append(cur)
        cur = cur.get("_after")
    folds = [(x.get("fold") or "").lower() for x in seen]
    after_of = ((w.get("_before") or {}).get("endings") or {}).get("pieces") or []
    if not (after_of and after_of[-1]["key"] == "of") and \
            any(f in TR_YOU_WORDS or (len(f) > 4 and f.endswith(TR_YOU_ENDS)) for f in folds):
        return out
    pieces = list(pieces)
    pieces[k] = _piece(pieces[k]["text"], "his", table, pieces[k].get("written"))
    return dict(out, pieces=pieces)


def _tr_beside(w, out, table):
    """THE THIRD PERSON BY ITS NEIGHBOUR: after a bare noun it is the compound's mark (dere kenar-ı, the creek
    edge: no one's), after a genitive the thing owned (hayvan-ın üst-ü, its top); alone, his, her or its."""
    prev = w.get("_before")
    out = _tr_no_you(w, out, table)
    if not out or not prev:
        return out
    pieces = out.get("pieces") or []
    owner = TR_OWNERS.get((prev.get("fold") or "").lower())
    k = next((n for n, p in enumerate(pieces) if p["key"] in ("his", "your", "my", "our", "your-pl", "their")), None)
    if owner and k is not None:
        # after a personal pronoun's genitive the possessive is that person's (senin ev-in-de: your)
        pieces = list(pieces)
        pieces[k] = _piece(pieces[k]["text"], owner, table, pieces[k].get("written"))
        return dict(out, pieces=pieces)
    k = next((n for n, p in enumerate(pieces) if p["key"] == "his"), None)
    if k is None or any(p["key"] in ("my", "your", "our", "your-pl", "their") for p in pieces):
        return out
    before = (prev.get("endings") or {}).get("pieces") or []
    if before and before[-1]["key"] == "of":
        key = "its"
    elif not before and not prev.get("grammar") and (prev.get("upos") in ("NOUN", "PROPN") or (
            not prev.get("upos") and (prev.get("_hits") or [{}])[0].get("pos") in ("noun", "name"))):
        key = "compound"
    else:
        return out
    pieces = list(pieces)
    pieces[k] = _piece(pieces[k]["text"], key, table, pieces[k].get("written"))
    return dict(out, pieces=pieces)


def _tr_analyzed(L, word, cands, syntax, table):
    """The endings by the analyzer: Starlang's parse UDPipe's reading agrees with (_tr_choose)."""
    low = lookup._fold(word, L)
    chosen, how = _tr_choose(cands, syntax)
    root = lookup._fold(chosen.root or "", L)
    seg = _tr_segment(low, root, _tr_tags(chosen))
    if not seg or len(seg) <= 1:
        return {}
    seg = _tr_mend(seg, root)
    if seg[-1][1] == "NEG" and syntax is not None and ((syntax.upos or "") in ("NOUN", "PROPN") or (
            syntax.relation or "").split(":")[0] in ("nsubj", "obj", "obl", "nmod", "compound")):
        # -mA ending the word where the parse has a noun (Bu konuşma uzun sürdü: the talk): the verbal noun, never
        # the negative imperative «don't talk»
        seg = seg[:-1] + [(seg[-1][0], "INF2")]
    last = seg[-1][1]
    if last in ("P3SG", "ACC") and syntax is not None:
        # -ı AFTER A CONSONANT, THE THIRD PERSON OR THE OBJECT: where Starlang has both of one root and shape, UDPipe
        # chooses only when its case and its relation agree (obj and Acc: the object; an owner's Nom with no obj:
        # the third person); «Kitabı okudum», obj but Nom, is named both ways
        other = "ACC" if last == "P3SG" else "P3SG"
        for c in cands:
            if c is chosen or lookup._fold(c.root or "", L) != root:
                continue
            s2 = _tr_segment(low, root, _tr_tags(c))
            if s2 and [x for x, _t in s2] == [x for x, _t in seg] and s2[-1][1] == other and \
                    [t for _x, t in s2[:-1]] == [t for _x, t in seg[:-1]]:
                feats = dict(syntax.feats or {})
                case, rel = feats.get("Case"), (syntax.relation or "").split(":")[0]
                if case == "Acc" and rel == "obj":
                    want = "ACC"
                elif case == "Nom" and rel != "obj" and feats.get("Person[psor]"):
                    want = "P3SG"
                else:
                    want = "P3SG|ACC"
                seg = seg[:-1] + [(seg[-1][0], want)]
                break
    return _tr_answer(word, seg, chosen.lemma or chosen.root, table, "analyzer", how)


def _tr_mend(seg, root):
    """What the analyzer's first parse gets wrong that the shapes settle:
      - -mA and -(y)A with no person after is the verbal noun and the dative (ağla-ma-ya başladım: began to cry),
        not the negative and the optative, whose third person is -mAsIn (ağla-ma-sın);
      - -n and -In after a vowel is the genitive's -nIn (dere-nin, zavallı-nın: of the creek), not «your» and «of»."""
    tags = [t for _x, t in seg]
    if len(tags) >= 3 and tags[-2:] == ["NEG", "OPT"]:
        seg = seg[:-2] + [(seg[-2][0], "INF2"), (seg[-1][0], "DAT")]
    out = []
    for x, t in seg:
        if t == "GEN" and out and out[-1][1] == "P2SG" and out[-1][0] == "n" and len(out) >= 2 and \
                out[-2][0][-1:] in _V:
            out[-1] = (out[-1][0] + x, "GEN")
            continue
        out.append((x, t))
    return out


TR_AS_ITSELF = ("adv", "conj", "postp", "intj", "particle", "det")


def tr_longest_head(L, low):
    """Where the look-up found nothing: the longest beginning of the word that is a headword with only endings after
    it (its last letter unvoiced back: kitab -> kitap; a verb's root: oku-ma-yı), as a hit, or None."""
    c = lookup._conn(L.code)
    for n in range(len(low) - 1, 1, -1):
        pre = low[:n]
        tries = [pre] + ([pre[:-1] + {"b": "p", "d": "t", "c": "ç", "ğ": "k"}[pre[-1]]]
                         if pre[-1] in "bdcğ" else []) + [pre + "mak", pre + "mek"]
        row = next((r for r in (c.execute("SELECT headword, pos FROM entry WHERE headword = ? LIMIT 1",
                                          (t,)).fetchone() for t in tries) if r), None) if c else None
        if row and _tr_bare(low[len(lookup._fold(row[0], L)):] if low.startswith(lookup._fold(row[0], L))
                            else low[n:], row[1] == "verb"):
            return {"headword": row[0], "pos": row[1] or ""}
    return None


def _turkish_cut(L, w, table, word, low):
    t = w.get("_token")
    cands = list(t.candidates) if t is not None else []
    lemma = lookup._fold(((w.get("lemmas") or [""])[0]) or "", L)
    root = lemma[:-3] if lemma.endswith(("mek", "mak")) else lemma
    same = [c for c in cands if lookup._fold(c.root or "", L) == root]
    if same and len(same) < len(cands):
        cands = same            # the unit's lemma, which the dictionary chose (oyun, çiftlik), its parse first
    if cands:
        return _tr_analyzed(L, word, cands, (w.get("_parse") or [None])[0], table)
    # no analyzer: the dictionary's lemma, and the shapes of the endings; where the look-up found nothing, the
    # longest beginning of the word that is a headword (its last letter unvoiced back: kitab -> kitap)
    hits = list(w.get("_hits") or [])
    if not hits:
        got = tr_longest_head(L, low)
        hits = [got] if got else []
    lem = lookup._fold(((w.get("lemmas") or [""])[0]) or "", L)
    if any(lookup._fold(h.get("headword") or "", L) == low == lem and h.get("pos") != "verb" for h in hits):
        return {}               # the word as the dictionary has it (sorun, kalem: no soru + «your», kale + «my»)
    for h in hits[:2]:
        head = lookup._fold(h.get("headword") or "", L)
        root = head[:-3] if (h.get("pos") == "verb" and head.endswith(("mek", "mak"))) else head
        if not root or root == low:
            continue
        stems = _tr_stems(root)
        if h.get("pos") == "verb" and root[-1:] in ("a", "e") and \
                re.match(r"[ıiuü]yor", low[len(root) - 1:]):
            stems = stems + [root[:-1]]     # a verb's last a or e before the progressive's -Iyor (iste: ist-iyor)
        for stem in stems:
            if low.startswith(stem) and len(low) > len(stem):
                got = _tr_bare(low[len(stem):], h.get("pos") == "verb", stem)
                if got:
                    seg = [(stem, "ROOT")] + got
                    return _tr_answer(word, seg, h.get("headword"), table, "rule", "dictionary")
    return {}


# the noun's and the verb's slots, in order, for a word with no analyzer (the shapes alone)
# no -ları "their" by the shapes alone: kitap-lar-ı is the commoner reading, and the analyzer names a "their"
TR_NOUN_SLOTS = (("A3PL",), ("P1SG", "P2SG", "P1PL", "P2PL", "P3SG"),
                 ("ABL", "LOC", "DAT", "ACC", "GEN", "INS", "EQU"), ("REL",), ("CPAST", "CNARR", "CCOND"))
TR_VERB_NOMINAL = 3            # the verb slots a verbal noun may follow: voice, ability, negation
TR_VERB_SLOTS = (("PASS", "CAUS"), ("ABLE",), ("NEG",), ("PROG1", "FUT", "NARR", "PAST", "AOR", "COND", "NEC"),
                 ("A3PL",), ("PAST", "NARR", "COND"), ("A1SG", "A2SG", "A1PL", "A2PL", "A3PL"))
                # (the plural may stand before the copula's past: in-miş-ler-di)
# what may follow a verbal noun: the infinitive takes a case (yazmak-tan, okumak-ta); the -ma and -ış nouns a
# possessive and a case (okuma-sı-nı, geliş-i)
TR_AFTER_INF = {"INF": (("ABL", "LOC", "DAT", "INS"),), "INF2": TR_NOUN_SLOTS[:-1], "INF3": TR_NOUN_SLOTS[:-1],
                "PRESPART": TR_NOUN_SLOTS[1:4], "PASTPART": TR_NOUN_SLOTS[1:4]}
TR_TENSES = ("PROG1", "FUT", "NARR", "PAST", "AOR", "COND", "NEC")


def _tr_bare(rest, verb, stem=""):
    """A word's endings with no parse, by the slots alone: the cut with the fewest pieces, or None where two cuts
    of that size disagree (the analyzer is the one to ask then)."""
    best = _tr_cuts(rest, verb, stem)
    if not best:
        return None
    if len({tuple(t for _s, t in f) for f in best}) > 1:
        best = _tr_settle(best)
    if not best or len({tuple(t for _s, t in f) for f in best}) > 1:
        return None
    return best[0]


# what the slots cannot tell apart, settled by what the text is likelier to hold
_PERSON2 = {"P2SG": "P3SG", "P2PL": "P3SG"}


def _tr_settle(cuts):
    """Shortest cuts that disagree: the third person before the second (taş-ı-na before taş-ın-a: «to his stone»
    is the commoner reading of taşına), and the -ı that is his or the object, one piece named both ways
    (kitap-lar-ı: their books, his books or the books as object)."""
    tagsets = [tuple(t for _s, t in c) for c in cuts]
    third = [c for c, t in zip(cuts, tagsets) if not any(x in _PERSON2 for x in t)]
    if third and len(third) < len(cuts):
        cuts = third
        tagsets = [tuple(t for _s, t in c) for c in cuts]
    if len(set(tagsets)) > 1 and all(len(t) == len(tagsets[0]) for t in tagsets):
        diff = [k for k in range(len(tagsets[0])) if len({t[k] for t in tagsets}) > 1]
        shapes = {tuple(sh for sh, _t in c) for c in cuts}
        if len(diff) == 1 and len(shapes) == 1 and {t[diff[0]] for t in tagsets} <= {"ACC", "P3SG"}:
            k = diff[0]
            c = list(cuts[0])
            c[k] = (c[k][0], "P3SG|ACC")
            return [c]
    return cuts


def _tr_fits_stem(tag, shape, before):
    """May this voice suffix stand after `before` (the stem and what came first)?  The causative -t and the passive
    -n only after a vowel (or the causative's -t after r or l of a longer stem: oturt-), the passive -l only after
    a consonant that is not l: «ettim» is et-ti-m, never et-t-im."""
    if not before:
        return True
    last = before[-1]
    if tag == "CAUS" and shape == "t":
        return last in _V or (last in "rl" and sum(ch in _V for ch in before) >= 2)
    if tag == "PASS" and shape == "n":
        return last in _V or last == "l"
    if tag == "PASS" and shape == "l":
        return last not in _V and last != "l"
    return True


def _tr_cuts(rest, verb, stem=""):
    """Every cut of `rest` into endings with the fewest pieces, by the slots alone ([] where there is none); `stem`
    what stands before `rest`, for the voice suffixes' shapes."""
    found = []

    def go(s, k, got, slots):
        if not s:
            found.append(list(got))
            return
        for j in range(k, len(slots)):
            for tag in slots[j]:
                for shape in TR_MORPH[tag][1]:
                    if shape and s.startswith(shape) and _tr_fits_stem(tag, shape, stem + rest[:len(rest) - len(s)]):
                        if tag == "A2SG" and shape.startswith("s") and not any(t in TR_TENSES for _x, t in got):
                            continue    # -sIn «you» follows a tense (gel-ir-sin); with none it is the 3rd's imperative
                        go(s[len(shape):], j + 1, got + [(shape, tag)], slots)
        if slots is TR_VERB_SLOTS and s in TR_MORPH["IMP3"][1] and not any(t in TR_TENSES for _x, t in got):
            found.append(got + [(s, "IMP3")])           # gel-me-sin: let him not come
        # A VERB MADE A NOUN after its voice, ability and negation (yaz-mak, oku-ma-yı, gel-iş-i): then a noun's
        # endings follow, never a tense -- so «okumayı» is no «not» + object, «yazmak» no «not» + «we»; and a
        # participle (gel-me-yen, gel-diğ-i), which takes a noun's possessive and case
        if slots is TR_VERB_SLOTS and k <= TR_VERB_NOMINAL and s in TR_MORPH["WITHOUTHAVINGDONESO"][1]:
            found.append(got + [(s, "WITHOUTHAVINGDONESO")])    # -mAdAn, one piece: without …ing (gel-meden)
        if slots is TR_VERB_SLOTS and k <= TR_VERB_NOMINAL:
            for tag in ("INF", "INF2", "INF3", "PRESPART", "PASTPART"):
                for shape in TR_MORPH[tag][1]:
                    if s.startswith(shape) and not (tag == "PASTPART" and s == shape):
                        # (-DIk with nothing after is the past's «we», konuş-tu-k; the participle takes its
                        # owner: konuş-tuğ-umuz)
                        go(s[len(shape):], 0, got + [(shape, tag)], TR_AFTER_INF[tag])
    go(rest, 0, [], TR_VERB_SLOTS if verb else TR_NOUN_SLOTS)
    if not found:
        return []
    least = min(len(f) for f in found)
    return [f for f in found if len(f) == least]


def _tr_answer(word, seg, base, table, source, how):
    """The segmentation as docs/lang/tr.md writes it -- hyphens that join back to the word as the text spells it,
    the pieces named in the same order -- and what chose the parse."""
    pieces = []
    pos = 0
    out_seg = []
    for text, tag in seg:
        real = word[pos:pos + len(text)]
        pos += len(text)
        out_seg.append(real)
        if tag != "ROOT":
            pieces.append(_piece(real, TR_MORPH[tag][0], table))
    if pos != len(word):
        return {}
    # the inability is one piece, as the editions write it: bin-eme-z-di, uyu-yama-dı-m (ABLE's e + NEG's me)
    tags = [t for _x, t in seg]
    k = 1
    while k + 1 < len(tags):
        if tags[k] == "ABLE" and tags[k + 1] == "NEG" and len(out_seg[k]) <= 2:
            out_seg[k:k + 2] = [out_seg[k] + out_seg[k + 1]]
            tags[k:k + 2] = ["CANNOT"]
            pieces[k - 1:k + 1] = [_piece(out_seg[k], "cannot", table)]
        k += 1
    return {"base": base or seg[0][0], "segmentation": "-".join(out_seg), "pieces": pieces, "source": source,
            "chosen_by": how}


# ------------------------------------------------------------------------------------------ Hindi
HI_POSSESSOR = {"मैं": "my", "तू": "your", "तुम": "your", "आप": "your", "वह": "his", "यह": "his", "वो": "his",
                "ये": "his", "हम": "our", "वे": "their"}
HI_BEFORE_SUBJUNCTIVE = ("कि", "अगर", "ताकि", "जो", "चाहे", "शायद")
HI_POSTPOSITIONS = ("में", "से", "को", "का", "के", "की", "पर", "तक", "ने", "लिए", "बिना", "साथ", "बाद", "पास")
HI_COPULA = ("है", "हैं", "हूँ", "हूं", "हो", "था", "थे", "थी", "थीं")
HI_VERB_NOTE = (("conjunctive", "having"), ("perfective", "past"), ("habitual", "habitual"), ("future", "future"),
                ("imperative", "imperative"), ("subjunctive", "subjunctive"))


def _hindi(L, w, table):
    """A Hindi word's endings, by the dictionary's form note (and the parse where there is one): a verb group's one
    name on its verb (glossunits._hindi_tenses) and nothing on its auxiliaries; a verb alone by its form (किया past,
    करता habitual, करके having …, करेगा future); a noun's plural and oblique; a pronoun's possessive (मेरा my) and
    agent (तुमने)."""
    hv = w.get("_hv")
    if hv == "aux":
        return {}
    hits = w.get("_hits") or []
    if not hits:
        return {}
    h = hits[0]
    head = h.get("headword") or ""
    out = {"pieces": [], "source": "dictionary", "base": head}
    if h.get("possessor"):
        return dict(out, pieces=[_piece("", h["possessor"], table)])     # मेरी: my (glossunits' recipe)
    pos = h.get("pos") or ""
    if w["fold"] == "चाहिए":
        return dict(out, form=table.get("should", "should"))     # चाहिए: should, never चाहना's imperative
    if hv and pos == "verb":
        out["form"] = table.get(hv, hv)
        out["source"] = "rule"
        return out
    if w["fold"] in ("है", "हैं", "हूँ", "हूं", "था", "थे", "थी", "थीं"):
        return {}               # the copula alone: is, am, are, was (its own word in the gloss)
    if lookup._fold(head, L) == w["fold"]:
        return {}               # the word as the dictionary has it: nothing to name
    note = h.get("note") or ""
    first = note.split(",")[0]
    if pos == "verb" and (w.get("_stem") or first.strip() == "stem" or
                          (head.endswith("ना") and w["fold"] == lookup._fold(head, L)[:-2])):
        return {}               # a bare stem (जा of जा रहा, हो of हो गया, जला of जला दी): its group names it
    if pos == "verb":
        if hv:
            out["form"] = table.get(hv, hv)
            out["source"] = "rule"
            return out
        key = next((k for a, k in HI_VERB_NOTE if a in first), None) or \
            next((k for a, k in HI_VERB_NOTE if a in note), None)
        if key == "future" and not w["fold"].endswith(("गा", "गे", "गी", "गीं")):
            key = "subjunctive" if "subjunctive" in note else None
        prev = lookup._fold((w.get("_before") or {}).get("word") or "", L)
        if key == "subjunctive" and w["fold"].endswith(("ओ", "ो")) and prev not in HI_BEFORE_SUBJUNCTIVE:
            key = "imperative"  # पढ़ो, बताओ: the तुम imperative, spelled as its subjunctive
        if key:
            out["form"] = table.get(key, key)
            return out
        return {}
    if pos == "pron":
        if "genitive" in note and head in HI_POSSESSOR:
            out["pieces"].append(_piece("", HI_POSSESSOR[head], table))
        elif "ergative" in note:
            out["pieces"].append(_piece("", "agent", table))
        elif "dative" in note or "accusative" in note:
            out["pieces"].append(_piece("", "to", table))
        elif "instrumental" in note:
            out["pieces"].append(_piece("", "from", table))
        return out if out["pieces"] else {}
    if pos in ("noun", "adj"):
        nxt = lookup._fold((w.get("_after") or {}).get("word") or "", L)
        if "plural" in first and w["fold"].endswith("े") and head.endswith("ा") and (
                nxt in HI_POSTPOSITIONS or (pos == "adj" and nxt not in HI_COPULA)):
            # बच्चे को, अगले हफ़्ते: the oblique singular, spelled as the plural (an adjective agrees with the oblique
            # noun after it)
            out["pieces"].append(_piece("", "oblique", table))
            return out
        if "plural" in first:
            out["pieces"].append(_piece("", "plural", table))
        if "oblique" in first:
            out["pieces"].append(_piece("", "oblique", table))
        return out if out["pieces"] else {}
    return {}


# ------------------------------------------------------------------------------------------ Arabic
# WHAT THE LOOK-UP TOOK OFF (lib/lang/ar*.lookup.json's notes, in `_via`): the pieces before the word, as written
AR_FRONT = ("and", "so", "with", "for", "like", "will", "the", "on", "in-ar", "not", "present-b")
AR_PEELED = (("wa- with the article", (("and", "و"), ("the", "ال"))),
             ("li- with the article", (("for", "ل"), ("the", "ل"))),
             ("bi- with the article", (("with", "ب"), ("the", "ال"))),
             ("conjunction wa-", (("and", "و"),)), ("conjunction fa-", (("so", "ف"),)),
             ("preposition bi-", (("with", "ب"),)), ("preposition li-", (("for", "ل"),)),
             ("preposition ka-", (("like", "ك"),)), ("future sa-", (("will", "س"),)),
             ("the article al-", (("the", "ال"),)), ("(على ال-)", (("on", "ع"), ("the", "ال"))),
             ("(على)", (("on", "ع"),)), ("(في ال-)", (("in-ar", "ف"), ("the", "ال"))), ("(في)", (("in-ar", "ف"),)),
             ("the future's", (("will", ""),)), ("the present's", (("present-b", ""),)),
             ("ما +", (("not", "ما"), ("present-b", ""))), ("of a negation", (("not", ""),)))
# the pronoun taken off the end: (on a noun, on a verb or a preposition)
AR_PRONOUN = {"-hu": ("his-m", "him", "ه"), "-hā": ("her", "her-obj", "ها"), "-hum": ("their", "them", "هم"),
              "-hunna": ("their", "them", "هن"), "-kum": ("your-pl", "you-pl-obj", "كم"),
              "-ka, -ki": ("your", "you-obj", "ك"), "-ka": ("your", "you-obj", "ك"), "-ki": ("your", "you-obj", "ك"),
              "-nā": ("our", "us", "نا"), "-nī": ("my", "me", "ني"), "-ī": ("my", "me", "ي")}
AR_OBJECT = {"I": "me", "we": "us", "you": "you-obj", "you-pl": "you-pl-obj", "he-m": "him", "she": "her-obj",
             "they": "them", "you two": "you two", "they two": "they two"}
AR_BEFORE_SUBJUNCTIVE = ("أن", "ان", "لن", "كي", "لكي", "حتى")
AR_BEFORE_JUSSIVE = ("لم", "لما")
AR_PERSON = (("first-person", "singular", "I"), ("first-person", "plural", "we"),
             ("second-person", "dual", "you two"), ("second-person", "plural", "you-pl"),
             ("second-person", "singular", "you"), ("third-person", "dual", "they two"),
             ("third-person", "plural", "they"), ("third-person", "feminine singular", "she"),
             ("third-person", "masculine singular", "he-m"))
NAMES["en"].update({"not-š": "not (…ش)", "and": "and", "so": "so, then", "the": "the", "for": "for, to", "on": "on", "in-ar": "in",
                    "present-b": "present", "his-m": "his, its", "her": "her", "him": "him", "her-obj": "her",
                    "them": "them", "you-pl-obj": "you (pl.)", "you-obj": "you", "us": "us", "me": "me",
                    "you two": "you two", "they two": "they two", "she": "she", "he-m": "he", "dual": "two (dual)",
                    "jussive past": "past (لم)"})
NAMES["it"].update({"not-š": "non (…ش)", "and": "e", "so": "e poi, quindi", "the": "il, la", "for": "per, a", "on": "su", "in-ar": "in",
                    "present-b": "presente", "his-m": "suo", "her": "suo (di lei)", "him": "lo", "her-obj": "la",
                    "them": "li", "you-pl-obj": "vi", "you-obj": "ti", "us": "ci", "me": "mi", "you two": "voi due",
                    "they two": "loro due", "she": "lei", "he-m": "lui", "dual": "due (duale)",
                    "jussive past": "passato (لم)"})


def _ar_alts(note):
    """The form note's readings, each a set of its words («active indicative masculine past perfective singular
    third-person, ...»); a variety's dictionary heads its note with the variety («Egyptian Arabic; first-person
    future ...»), which is no reading."""
    note = re.sub(r"^[^;,]*Arabic;\s*", "", note or "")
    return [set(a.split()) for a in note.split(", ") if a.strip()]


def _ar_verb(alts, prev, table, word=""):
    """A verb's form, by every reading of its spelling the dictionary gives (an unvowelled verb is often several:
    كتبت I, you, she wrote): the tense of the first reading -- the mood by the word before (أن subjunctive, لم the
    past) -- and every person that reading's tense has, in order."""
    if not alts:
        return None
    first = alts[0]
    if "perfective" in first and "past" in first:
        same = [a for a in alts if "perfective" in a and "past" in a]
        tense = "past"
    elif "imperative" in first:
        same = [a for a in alts if "imperative" in a]
        tense = "imperative"
    elif "future" in first or ("present" in first and "past" not in first):
        # a variety's dictionary lists its forms whole, the tense in the note (هقول: first-person future; بيفهم:
        # indicative present)
        tense = "future" if "future" in first else "present"
        same = [a for a in alts if tense in a]
    elif "non-past" in first or "imperfective" in first:
        same = [a for a in alts if "non-past" in a or "imperfective" in a]
        mood = "jussive" if prev in AR_BEFORE_JUSSIVE else "subjunctive" if prev in AR_BEFORE_SUBJUNCTIVE else \
            "indicative"
        nonpast = [a for a in alts if "perfective" not in a and "imperative" not in a]
        same = [a for a in same if mood in a] or same
        if mood == "indicative" and not any("active" in a for a in same):
            # the note lists only a passive indicative; the active one is spelled as its subjunctive (يحب)
            same = [a for a in nonpast if "active" in a and "subjunctive" in a] or \
                [a for a in nonpast if "active" in a] or same
        tense = {"jussive": "jussive past", "subjunctive": "subjunctive"}.get(mood, "present")
        if mood == "jussive" and prev not in AR_BEFORE_JUSSIVE:
            tense = "subjunctive"
    else:
        return None
    if all("passive" in a for a in same):
        tense = tense + ", passive"
    who = []
    for a in same:
        if "active" not in a and "passive" not in a and "imperative" not in a and \
                tense not in ("imperative", "future", "present"):
            continue
        for p, n, key in AR_PERSON:
            if p in a and all(x in a for x in n.split()):
                if key not in who:
                    who.append(key)
                break
    if tense == "past" and word.endswith("ت") and ("I" in who or "you" in who or "she" in who):
        # unvowelled, -tu, -ta, -ti and -at are one spelling (كتبت: I, you, she wrote)
        who = ["I", "you", "she"] + [k for k in who if k not in ("I", "you", "she")]
    names_ = [table.get(k, k) for k in who]
    return ", ".join(names_ + [", ".join(table.get(t, t) for t in tense.split(", "))])


def _arabic(L, w, table):
    """An Arabic word's endings (standard and the varieties alike, by what the look-up took off, `_via`, and the
    dictionary's form note): the pieces before it (و and, ف so, ب with, ل for, ك like, س will, ال the; a variety's
    ع on, ف in, ب- present, ح- will, ما…ش not), the pronoun after it (his on a noun, him on a verb), a noun's plural
    or dual, a verb's tense and its person (every person its unvowelled spelling can be)."""
    hits = w.get("_hits") or []
    if not hits:
        return {}
    h = hits[0]
    head = h.get("headword") or ""
    pos = h.get("pos") or ""
    if w.get("_filed_under"):
        pos = "noun"            # a verbal noun or participle filed under its verb: ظنُّها «her opinion»
    via = w.get("_via") or ""
    out = {"pieces": [], "source": "dictionary", "base": head}
    front, back = [], []
    for step in via.split(", then "):
        if "-š of a negation" in step:
            back.append(("not-š", "ش"))     # the negation's -š, at the end (ما…ش): placed from the end
            continue
        if "the ما of a negation" in step:
            front.append(("not", "ما"))
            continue
        mark_of = re.search(r"the (present|future)'s (\S+?)-", step)
        if mark_of:
            key = "will" if mark_of.group(1) == "future" else "present-b"
            mark = mark_of.group(2)
            mark = {"ka": "ك", "ta": "ت", "ġa": "غ"}.get(mark, mark)     # Moroccan's notes name the mark in Latin
            if not any(k == key for k, _ in front):
                front.append((key, mark))
            continue
        for mark, keys in AR_PEELED:
            if mark in step:
                for key, written in keys:
                    if not any(k == key for k, _ in front):
                        front.append((key, written))
                break
        m = re.search(r"the pronoun (-[^ ]+(?:, -[^ ]+)?) taken off", step)
        if m and m.group(1) in AR_PRONOUN:
            own, obj, written = AR_PRONOUN[m.group(1)]
            back.append((obj if pos in ("verb", "prep") else own, written))
        if "plural -āt" in step or "plural -īn" in step:
            back.insert(0, ("plural", ""))
    if pos != "verb":
        # a verb's prefix on a noun is the preposition spelled so (بشكل: with, never the present's ب-)
        front = [("with", "ب") if k == "present-b" and lookup._bare(w["word"], L).startswith("ب") else (k, wr)
                 for k, wr in front if k not in ("will",) and not (k == "present-b" and
                                                                   not lookup._bare(w["word"], L).startswith("ب"))]
    bare = lookup._bare(w["word"], L)
    rest = bare
    for key, written in front:
        if written and rest.startswith(written) and key != "the":
            rest = rest[len(written):]
    if not any(k == "the" for k, _ in front) and rest.startswith("ال") and not head.startswith("ال") \
            and len(rest) > 3:
        front.append(("the", "ال"))
    alts = _ar_alts(h.get("note"))
    if pos == "verb":
        prev = (w.get("_before") or {}).get("fold") or ""
        if w.get("_voice") == "passive":
            alts = [a for a in alts if "passive" in a] or alts      # the passive the text's vowels write
        form = _ar_verb(alts, lookup._bare(prev, L), table, lookup._bare(w["word"], L))
        if w.get("_voice") == "passive" and table.get("passive", "passive") not in (form or ""):
            # يُعرفَ, تُقهرَ: the text's vowels; أُطلق, whose row is the headword itself: the passive alone
            form = (form + ", " if form else "") + table.get("passive", "passive")
        if form:
            out["form"] = form
    elif pos in ("prep", "particle", "conj") and alts and not back and lookup._fold(head, L) != lookup._fold(rest, L):
        # a preposition with its pronoun, which the dictionary lists as a form (عليه: on him)
        for p, n, key in AR_PERSON:
            if p in alts[0] and all(x in alts[0] for x in n.split()):
                back.append((AR_OBJECT.get(key, key), ""))
                break
    elif pos in ("noun", "adj") and alts and lookup._fold(head, L) != lookup._fold(rest, L):
        first = alts[0]
        if "dual" in first and "construct" not in first:
            back.insert(0, ("dual", ""))
        elif "plural" in first and not any(k == "plural" for k, _ in back):
            back.insert(0, ("plural", ""))
    out["pieces"] = [_piece("", k, table, written=wr) for k, wr in front] + \
        [_piece("", k, table, written=wr) for k, wr in back]
    return out if out["pieces"] or out.get("form") else {}


# ------------------------------------------------------------------------------------------ Japanese
# the look-up's de-inflection tags its found form (kaikki's: past, negative, conjunctive ...); the word's own ending
# says what a tag alone does not (いなかった: negative and past)
JA_TAGS = (("causative", "causative"), ("passive", "passive"), ("potential", "can"), ("desiderative", "want"),
           ("volitional", "let's"), ("imperative", "imperative"), ("conditional", "if"), ("hypothetical", "if"),
           ("conjunctive", "te"), ("negative", "negative"), ("polite", "polite"), ("formal", "polite"),
           ("past", "past"))
JA_ENDINGS = (("ていなかった", ("progressive", "negative", "past")), ("ていた", ("progressive", "past")),
              ("ている", ("progressive",)), ("てる", ("progressive",)), ("なかった", ("negative", "past")),
              ("ませんでした", ("polite", "negative", "past")), ("ました", ("polite", "past")),
              ("ません", ("polite", "negative")), ("ます", ("polite",)), ("たい", ("want",)), ("ない", ("negative",)),
              ("かった", ("past",)), ("った", ("past",)), ("んだ", ("past",)), ("いた", ("past",)), ("した", ("past",)),
              ("た", ("past",)), ("て", ("te",)), ("で", ("te",)))
NAMES["en"].update({"polite": "polite (-masu)", "te": "-te (and, …ing)", "want": "want to", "let's": "let's",
                    "progressive": "progressive"})
NAMES["it"].update({"polite": "cortese (-masu)", "te": "-te (e, …ndo)", "want": "volere", "let's": "facciamo"})


def _japanese(L, w, table):
    """A Japanese verb's or adjective's form, by the look-up's de-inflection (its tag) and the word's own ending; a
    word as the dictionary has it names nothing."""
    hits = w.get("_hits") or []
    if not hits:
        return {}
    h = hits[0]
    pos = h.get("pos") or ""
    head = h.get("headword") or ""
    word = w["word"]
    if pos not in ("verb", "adj") or word == head:
        return {}
    note = h.get("note") or ""
    keys = []
    for ending, ks in JA_ENDINGS:
        if word.endswith(ending) and not head.endswith(ending):
            keys = list(ks)
            break
    by_ending = bool(keys)
    for tag, k in JA_TAGS:
        if by_ending and k not in ("causative", "passive", "can"):
            continue            # the ending says the rest (してない: not, never the note's «desiderative»)
        if tag in note and k not in keys and not (k == "te" and keys):
            keys.append(k)
    keys = [k for k in keys if not (k == "te" and ("past" in keys or "progressive" in keys))]
    if not keys:
        return {}
    return {"pieces": [], "source": "dictionary", "base": head,
            "form": ", ".join(table.get(k, k) for k in keys)}


# ------------------------------------------------------------------------------------------ Italian
IT_PERSON = {("1", "Sing"): "1sg", ("2", "Sing"): "2sg", ("3", "Sing"): "3sg", ("1", "Plur"): "1pl",
             ("2", "Plur"): "2pl", ("3", "Plur"): "3pl"}
IT_NOTE_PERSON = (("first-person", "singular", "1sg"), ("second-person", "singular", "2sg"),
                  ("third-person", "singular", "3sg"), ("first-person", "plural", "1pl"),
                  ("second-person", "plural", "2pl"), ("third-person", "plural", "3pl"))
IT_NOTE_TENSE = (("imperfect subjunctive", "subj. imperfect"), ("imperfect plural subjunctive", "subj. imperfect"),
                 ("imperfect singular subjunctive", "subj. imperfect"), ("preterite", "p.r."), ("historic past", "p.r."), ("past historic", "p.r."), ("imperfect", "imperfect"),
                 ("future", "fut."), ("conditional", "cond."), ("subjunctive", "subj."), ("imperative", "imper."),
                 ("gerund", "gerund"), ("present", "pres."), ("past", "past"))     # (English: «first-person past»)


def _it_form_feats(f):
    vf = f.get("VerbForm")
    if vf == "Inf":
        return ""
    if vf == "Ger":
        return "gerund"
    if vf == "Part":
        return "pres. part." if f.get("Tense") == "Pres" else ""     # (German's participle has no tense)
    who = IT_PERSON.get((f.get("Person"), f.get("Number")), "")
    mood = f.get("Mood")
    tense = f.get("Tense")
    if mood == "Sub":
        what = "subj." + (" imperfect" if tense == "Imp" else "")
    elif mood == "Cnd":
        what = "cond."
    elif mood == "Imp":
        what = "imper."
    else:
        what = IT_FORM.get(tense, "")
    return " ".join(x for x in (who, what) if x)


def _it_form_note(note):
    """A verb's form by the dictionary's note.  Where the note lists whole readings («first-person indicative present
    singular, indicative present singular third-person, ...»): the first indicative reading's tense (else the first
    reading's), with every person that tense has among them -- one spelling is often several (touche: 1sg/3sg
    pres.); an imperative or a subjunctive only where no indicative reading is listed."""
    note = note or ""
    if "infinitive" in note or ("participle" in note and "past" in note):
        return ""
    alts = [a for a in note.split(", ") if len(a.split()) >= 3]
    if alts:
        tense_of = lambda a: next((k for t, k in IT_NOTE_TENSE if t in a), "")
        ind = [a for a in alts if "indicative" in a and tense_of(a)]
        pick = ind or [a for a in alts if tense_of(a)]
        if pick:
            tense = tense_of(pick[0])
            who = []
            for a in pick:
                if tense_of(a) != tense:
                    continue
                k = next((k for p, n, k in IT_NOTE_PERSON if p in a.split() and n in a.split()), "")
                if k and k not in who:
                    who.append(k)
            return " ".join(x for x in ("/".join(who), tense) if x)
    # a flat list of tags («past, first-person, preterite, singular, third-person»: hielt): every person it names
    tags = set(note.split(", "))
    who = "/".join(k for a, b, k in IT_NOTE_PERSON if a in tags and b in tags) if len(tags) > 2 else ""
    who = who or next((k for a, b, k in IT_NOTE_PERSON if a in note and b in note), "")
    what = next((k for a, k in IT_NOTE_TENSE if a in note), "")
    if "participle" in note and "past" in note:
        return ""
    if "infinitive" in note:
        return ""
    return " ".join(x for x in (who, what) if x)


CA_PERIPHRASTIC = {"vaig": "1sg", "vas": "2sg", "vares": "2sg", "va": "3sg", "vam": "1pl", "vàrem": "1pl",
                   "vau": "2pl", "vàreu": "2pl", "van": "3pl", "varen": "3pl"}


FR_CLITICS = ("ne", "me", "te", "le", "la", "les", "lui", "leur", "nous", "vous", "y", "en", "se")
FR_SUBJECTS = ("je", "j'", "tu", "il", "elle", "on", "nous", "vous", "ils", "elles", "ce", "ça", "cela", "qui")


def _fr_imperative(L, w, hits, word):
    """French: a verb with no subject before it in its clause (only ne and object pronouns: Ne touche pas, Regarde,
    Ne le mangez pas) is the imperative its form allows -- the parse's «3sg pres.» is no reading, French says its
    subject.  The form's person by its ending: -ons 1pl, -ez 2pl, else 2sg."""
    if L.code != "fr" or not any((h.get("pos") or "") == "verb" and (
            "imperative" in (h.get("note") or "") or (word.endswith("e") and "present singular" in (h.get("note") or "")))
            for h in hits[:3]):
        return ""               # (the -er verbs' 2sg imperative is their 1sg present, which the dictionary lists alone)
    if hits and (hits[0].get("pos") or "") != "verb":
        return ""
    prev = w.get("_before")
    if prev is None and w.get("i", 0) > 0:
        return ""               # after a comma or a stop: a clause's start we cannot see whole
    while prev is not None:
        f = lookup._fold(prev.get("word") or "", L)
        if f in FR_SUBJECTS and (f not in ("nous", "vous") or prev.get("_before") is None):
            return ""           # (nous, vous: the subject at the clause's start, an object after ne)
        if f not in FR_CLITICS:
            return ""
        prev = prev.get("_before")
    return "1pl imper." if word.endswith("ons") else "2pl imper." if word.endswith("ez") else "2sg imper."


def _simple_past(L, form, table):
    """English's simple past is «past» (docs/lang/en.md), never Italian's passato remoto «p.r.»."""
    if L.code == "en" and form:
        return re.sub(r"\bp\.r\.", table.get("past", "past"), form)
    return form


def _italian(L, w, table):
    out = _italian_word(L, w, table)
    if L.code == "de" and lookup._fold(out.get("base") or ((w.get("lemmas") or [""])[0]) or "", L) == "werden":
        what = _de_werden(L, w)
        form = out.get("form") or ""
        if what == "passive":
            out = dict(out or {"pieces": []}, form=(form + " passive").strip(), source=out.get("source") or "rule")
        elif what == "future" and ("pres." in form or not form):
            out = dict(out or {"pieces": []}, form=form.replace("pres.", "fut.") if form else "fut.",
                       source=out.get("source") or "rule")
    return out


def _de_werden(L, w):
    """GERMAN werden by what its clause holds: a past participle makes it the passive (wurde gebaut, wird
    angeboten), an infinitive the future (wird kommen); else it is «become» (wird kalt)."""
    nxt = w.get("_after")
    seen = 0
    while nxt is not None and seen < 8:
        seen += 1
        parse = nxt.get("_parse") or ()
        f = next((dict(x.feats or {}) for x in parse if (x.upos or "") in ("VERB", "AUX")), None)
        if f is not None:
            if f.get("VerbForm") == "Part":
                return "passive"
            if f.get("VerbForm") == "Inf":
                return "future"
        hits = nxt.get("_hits") or ()
        word = lookup._fold(nxt.get("word") or "", L)
        verbs = [h for h in hits if (h.get("pos") or "") == "verb"]
        if not parse and verbs:
            if any("participle" in (h.get("note") or "") and "past" in (h.get("note") or "") for h in verbs):
                return "passive"
            if any(lookup._fold(h.get("headword") or "", L) == word for h in verbs) and word.endswith("n"):
                return "future"
        if nxt.get("_stop"):
            break
        nxt = nxt.get("_after")
    return ""


def _italian_word(L, w, table):
    out = {"pieces": [], "source": ""}
    parse = w.get("_parse") or []
    t = w.get("_token")
    hits = w.get("_hits") or []
    word = lookup._fold(w["word"], L)
    # Catalan's periphrastic past, at both levels (the parse names va a present): a present of anar before an
    # infinitive is a past (va dir: he said)
    nxt = w.get("_after") or {}
    if L.code == "ca" and word in CA_PERIPHRASTIC and any(
            "infinitive" in (h.get("note") or "") or ((h.get("pos") or "") == "verb" and
                                                       lookup._fold(h.get("headword") or "", L) ==
                                                       lookup._fold(nxt.get("word") or "", L))
            for h in (nxt.get("_hits") or [])[:3]) or (
            L.code == "ca" and word in CA_PERIPHRASTIC and
            any(dict(x.feats or {}).get("VerbForm") == "Inf" for x in nxt.get("_parse") or ())):
        out["form"] = CA_PERIPHRASTIC[word] + " past"
        out["source"] = "dictionary"
        return out
    imp = _fr_imperative(L, w, hits, word)
    if imp:
        out["form"] = imp
        out["source"] = "dictionary"
        return out
    # a contraction or a clitic cluster the analyzer took apart (nel = in + il, cantarla = cantare + la)
    if t is not None and len(t.words) > 1:
        out["parts"] = [x.lemma or x.surface or "" for x in t.words]
        out["source"] = "analyzer"
    if w.get("_clitics"):
        # the dictionary's «compound of the infinitive vedere with la»: the clitics as written, never their lemmas
        out["parts"] = [(hits[0].get("headword") if hits else "") or ""] + list(w["_clitics"])
        out["source"] = "dictionary"
    main = next((x for x in parse if (x.upos or "") in ("VERB", "AUX", "NOUN", "ADJ")), None)
    if main is not None and hits and (main.upos or "") in ("VERB", "AUX") and (hits[0].get("pos") or "") == "verb" \
            and hits[0].get("note") and lookup._fold(main.lemma or "", L) != lookup._fold(hits[0].get("headword") or "", L):
        main = None             # the parse's lemma is no headword of the dictionary's (Arrivo: «arrivere»,
                                # imperfect): its tense with it; the dictionary's form note names the form
    if main is not None and len(parse) > 1 and (main.upos or "") == "AUX" and main is not parse[0]:
        main = None             # an auxiliary written onto another word (I've, we'd) names nothing of it
    if main is not None:
        f = dict(main.feats or {})
        out["base"] = main.lemma or ""
        if (main.upos or "") in ("VERB", "AUX"):
            form = _it_form_feats(f)
            if L.code == "en" and form in ("gerund", "pres. part."):
                form = ""       # English -ing: the participle, unnamed like the others
            form = _simple_past(L, form, table)
            # the citation forms the \vb prints need no naming: the infinitive, the 1sg present, the participle
            if form and form != "1sg pres.":
                out["form"] = form
                out["source"] = "analyzer"
        elif f.get("Number") == "Plur" and not (
                L.code == "de" and ((main.upos or "") == "ADJ" or any(
                    lookup._fold(h.get("headword") or "", L) == word and (h.get("pos") or "") in ("noun", "adj")
                    for h in hits))):
            # (German: the parse's plural on a noun the dictionary has spelled as written is no witness -- Fenster,
            # Trottel, Hintern, Futter -- and an adjective's ending names its case as often as its number)
            out["pieces"].append(_piece("", "plural", table))
            out["source"] = "analyzer"
        return out if (out.get("form") or out["pieces"] or out.get("parts")) else {}
    # no analyzer: the dictionary's form note
    if hits:
        h = hits[0]
        out["base"] = h.get("headword") or ""
        note = h.get("note") or ""
        if (h.get("pos") or "") == "verb" and lookup._fold(out["base"], L) != word:
            form = _it_form_note(note)
            if L.code == "en" and form in ("gerund", "pres. part."):
                form = ""
            form = _simple_past(L, form, table)
            if form and form != "1sg pres.":
                out["form"] = form
                out["source"] = "dictionary"
        elif "plural" in note and lookup._fold(out["base"], L) != word and not (
                (h.get("pos") or "") in ("det", "pron", "article", "adj") and "singular" in note):
            # (a determiner's or adjective's ending that is also a singular's -- deine, diesen -- names no plural)
            # (a word as the dictionary has it is no plural: see, whatever its note says)
            out["pieces"].append(_piece("", "plural", table))
            out["source"] = "dictionary"
        if (w.get("_via") or "") and "taken off" in w["_via"]:
            out["parts"] = [out["base"]] + [p.strip() for p in re.findall(r"-(\w+)", w["_via"])]
            out["source"] = out["source"] or "dictionary"
    return out if (out.get("form") or out["pieces"] or out.get("parts")) else {}


# ------------------------------------------------------------------------------------------ the contract
# docs/glossing.md "What units gives (D)": endings(code, gloss, unit) -> [Ending], each with its span in the
# sentence's characters.  `feature` is the Universal Dependencies feature the piece stands for, where there is one.
FEATURE = {"plural": "Number=Plur", "indefinite": "Definite=Ind", "comparative": "Degree=Cmp",
           "superlative": "Degree=Sup", "object": "Case=Acc", "to": "Case=Dat", "in": "Case=Loc", "from": "Case=Abl",
           "of": "Case=Gen", "with": "Case=Ins", "without": "Case=Abe", "like": "Case=Equ",
           "my": "Number[psor]=Sing|Person[psor]=1", "your": "Number[psor]=Sing|Person[psor]=2",
           "his": "Number[psor]=Sing|Person[psor]=3", "our": "Number[psor]=Plur|Person[psor]=1",
           "your-pl": "Number[psor]=Plur|Person[psor]=2", "their": "Number[psor]=Plur|Person[psor]=3",
           "I": "Number=Sing|Person=1", "you": "Number=Sing|Person=2", "he": "Number=Sing|Person=3",
           "we": "Number=Plur|Person=1", "you-pl": "Number=Plur|Person=2", "they": "Number=Plur|Person=3",
           "past": "Tense=Past", "reported": "Evident=Nfh", "will": "Tense=Fut", "future": "Tense=Fut",
           "aorist": "Aspect=Hab", "progressive": "Aspect=Prog", "perfect": "Aspect=Perf", "habitual": "Aspect=Hab",
           "past continuous": "Aspect=Prog|Tense=Past",
           "imperfect": "Tense=Imp", "present": "Tense=Pres", "not": "Polarity=Neg", "negative": "Polarity=Neg",
           "can": "Mood=Pot", "cannot": "Mood=Pot|Polarity=Neg", "must": "Mood=Nec", "if": "Mood=Cnd",
           "conditional": "Mood=Cnd", "subjunctive": "Mood=Sub", "imperative": "Mood=Imp", "let": "Mood=Opt",
           "passive": "Voice=Pass", "causative": "Voice=Cau", "reflexive": "Voice=Rfl", "reciprocal": "Voice=Rcp",
           "infinitive": "VerbForm=Inf", "participle": "VerbForm=Part", "gerund": "VerbForm=Ger",
           "verbal noun": "VerbForm=Vnoun", "to-inf": "VerbForm=Inf", "copula": "VerbForm=Fin"}
_JOINERS = "\u200c\u200d\u0640-'’"


def _place(word, pieces, prefixes):
    """Where each piece stands in the word: [(start, end) | None], prefixes from the front, the rest anchored
    right to left from the end (an ending is at the end, in the order it is written)."""
    where = [None] * len(pieces)
    front = 0
    for n, p in enumerate(pieces):
        if p["key"] in prefixes:
            w = p.get("written", p["text"]).strip("-")
            if w and word.startswith(w, front):
                where[n] = (front, front + len(w))
                front += len(w)
    end = len(word)
    for n in range(len(pieces) - 1, -1, -1):
        p = pieces[n]
        if p["key"] in prefixes:
            continue
        w = p.get("written", p["text"]).strip("-")
        if not w:
            continue
        while end > front and word[end - 1] in _JOINERS:
            end -= 1
        if word.endswith(w, front, end) and end - len(w) >= front:
            where[n] = (end - len(w), end)
            end -= len(w)
        else:
            break               # a piece not found as written: the ones before it are not placed either
    return where


_names_table = names    # (endings() takes names=, the names heard, which hides names() inside it)


def endings(code, gloss, unit, analysis=None, sentence=None, variety=None, register=None, names=None, bounds=None):
    """THE ENDINGS OF A UNIT, named in the learner's language (docs/glossing.md).  `unit` is one of
    glossunits.units(); its sentence is found among the last ones read, or given (`sentence`, or the analysis's
    text).  -> [Ending], in the order the words stand:

    Ending = {"span", "piece", "name", "feature"} as the contract fixes them, and beside them: "key" (a stable name
    whatever the learner's language: plural, my, from, past, form, parts ...) and "label" (as a gloss writes it:
    -hā, ler, where it differs from the piece as spelled).  A piece the word does not spell (a verb's person and
    tense, the ezafe a reading edition does not write) spans the whole word, with "piece" "".  A grammar word's
    ending is named too (ona: o + to); [] for a never-gloss word or a word as the dictionary has it.

    `names` and `register` are the ones units() was given for this sentence: the words are taken from the read
    made with them (none given: the read with none), so a name the read was told of has no ending, whatever was
    read before.  `bounds` too: the chunks units() was given, so no ezafe crosses a chunk's end."""
    import glossunits
    heard, names = names, _names_table     # (the parameter is the names heard; names() the table, below)
    if unit.get("sort") == "as soon as":
        table, _n = names(gloss)
        return [{"span": list(unit["span"]), "piece": "", "name": table["as soon as"], "feature": "",
                 "key": "as soon as"}]
    out = []
    at_words = glossunits._words_at(code, unit, analysis, sentence, variety, register, heard, bounds)
    heads = (unit.get("lemma") or "").split()
    verbal = len(at_words) > 1 and len(heads) == len(at_words) and \
        (unit.get("kind") in ("compound-verb", "idiom") or (unit.get("entry") or {}).get("pos") == "verb")
    if languages.get_or_default(code).code == "hi" and unit.get("kind") == "phrase" and unit.get("pos") != "verb":
        return []           # के लिए, के बारे में: a compound postposition, its pieces named by nothing
    # MI OR NAMI WRITTEN APART FROM ITS VERB (می داند, نمی توانم): the prefix is the verb's, which takes its tense
    # from the two together (the present, never the subjunctive داند says alone); نمی names «not», nothing else
    # (in a compound verb too: صدق می کند)
    fa = languages.get_or_default(code).code == "fa"
    prefixes = {n for n, (w, _a) in enumerate(at_words[:-1]) if fa and w["fold"] in ("می", "نمی")}
    for n, (w, at) in enumerate(at_words):
        if n in prefixes:
            if w["fold"].startswith("ن"):
                table, _n = names(gloss)
                out.append({"span": [at, at + len(w["word"])], "piece": w["word"], "name": table["negative"],
                            "feature": FEATURE.get("negative", ""), "key": "negative"})
            continue
        own_word = None
        if n - 1 in prefixes:
            pre = at_words[n - 1][0]["fold"]
            own_word = w["word"]
            w = dict(w, word=pre + ZWNJ + w["word"], fold=pre + ZWNJ + w["fold"])
        if verbal and n < len(at_words) - 1:
            # A NON-FINAL PIECE OF A VERB ENTRY is the entry's noun, never a verb's form: خوابم in خوابم برد is
            # خواب + my («my sleep took»), not «that I sleep»
            hits = [h for h in (w.get("_hits") or []) if (h.get("pos") or "") != "verb"]
            # the entry's own noun first: devam in devam etmek is devam, never deva + «my»
            own = [h for h in hits if (h.get("headword") or "").casefold() == heads[n].casefold()]
            hits = own + [h for h in hits if h not in own]
            if not hits and w["fold"] != heads[n] and w["fold"].startswith(heads[n]):
                hits = [{"headword": heads[n], "pos": "noun", "note": "", "entry": None}]
            w = dict(w, _hits=hits, _parse=[p for p in (w.get("_parse") or []) if (p.upos or "") not in
                                            ("VERB", "AUX")])
        elif verbal:
            # the last piece is the entry's verb: برد in خواب بردن is بردن's past, not رفتن's subjunctive
            hits = w.get("_hits") or []
            own = [h for h in hits if (h.get("headword") or "") == heads[-1]]
            if not own and fa:
                own = _fa_form_hit(code, w, heads[-1])
                if own:
                    # THE ENTRY'S VERB in a form the look-up read as something else (نبود, a grammar word: بودن's
                    # past with its «not», in بهتر نبود: wasn't better)
                    w = dict(w, grammar="", never_gloss=False)
            if own and own[0] is not (hits[0] if hits else None):
                w = dict(w, _hits=own + [h for h in hits if h is not own[0]])
        got = of_word(glossunits._key_of(code, variety), w, gloss=gloss)
        if not got:
            continue
        word = w["word"]
        if own_word is not None:
            word = own_word
            got = dict(got, pieces=[p for p in got.get("pieces") or [] if p["key"] != "negative"])
        whole = [at, at + len(word)]
        pieces = got.get("pieces") or []
        where = _place(word, pieces, {"fa": ("negative",), "ar": AR_FRONT}.get(languages.get_or_default(code).code, ()))
        for p, loc in zip(pieces, where):
            e = {"span": [at + loc[0], at + loc[1]] if loc else whole, "piece": word[loc[0]:loc[1]] if loc else "",
                 "name": p["name"], "feature": FEATURE.get(p["key"], ""), "key": p["key"]}
            if p["text"] and p["text"].strip("-") != e["piece"]:
                e["label"] = p["text"]
            out.append(e)
        if got.get("grammar"):
            out.append({"span": whole, "piece": "", "name": got["grammar"], "feature": "", "key": "grammar"})
        if got.get("form"):
            out.append({"span": whole, "piece": "", "name": got["form"], "feature": "", "key": "form"})
        if got.get("parts"):
            out.append({"span": whole, "piece": word, "name": " + ".join(x for x in got["parts"] if x),
                        "feature": "", "key": "parts"})
    return out


# ------------------------------------------------------------------------------------------ the other learners' names
# THE NAMES IN A LEARNER'S LANGUAGE BEYOND ENGLISH AND ITALIAN: lib/lang/<code>.names.json, each name a word of that
# language's own Wiktionary as installed (owndict) or of English Wiktionary's translation tables (dict/en.db), chosen
# by a reader among them.  A key a table does not hold keeps its English name, and
# ENGLISH_KEPT[code] says which.
ENGLISH_KEPT = {}


def _load_names():
    import json
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang")
    for f in sorted(os.listdir(here)):
        if not f.endswith(".names.json"):
            continue
        code = f[:-len(".names.json")]
        try:
            with open(os.path.join(here, f), encoding="utf-8") as fh:
                own = {k: v for k, v in (json.load(fh).get("names") or {}).items() if v}
        except (OSError, ValueError):
            continue
        NAMES[code] = dict(NAMES["en"], **{k: v for k, v in own.items() if k in NAMES["en"]})
        ENGLISH_KEPT[code] = sorted(k for k in NAMES["en"] if k not in own)


_load_names()
