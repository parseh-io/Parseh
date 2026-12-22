#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""HOW A CHUNK'S `en` IS SAID in the learner's language (docs/glossing.md section G): the verb's form by template per
feature bundle, the grammar words from a closed list per language, the order inside a chunk of a verb-final language.

    glossphrase.features(endings, extra=())     # the endings' names and keys -> a feature bundle (Feats)
    glossphrase.verb(gloss, base, feats, say_subject)   # "had gone down", "could not sleep", "was opening"
    glossphrase.grammar(code, gloss, word, lemma)       # a grammar word's gloss from the closed list, or None
    glossphrase.AUX, MODALS, COPULA             # the words a verb group takes into its verb

NOTHING HERE IS GUESSED FROM THE TEXT.  The features are the endings lane's names (lib/glossendings.py: "I, past",
"3sg pres.", Turkish keys "cannot aorist past I") read into one bundle; a template turns a bundle into the learner's
language's words, the verb's forms taken from that language's own dictionary (`lookup` en.db's form table) and the
regular endings where it lists none.  Only English has templates for now: a learner's language without them gets the
base form with "non" for a negative, as before.
"""
import re

# -------------------------------------------------------------------- the feature bundle
PERSONS = {"I": ("I", 1, "sg"), "you": ("you", 2, "sg"), "he, she": ("he/she", 3, "sg"), "he": ("he/she", 3, "sg"),
           "we": ("we", 1, "pl"), "you (pl.)": ("you", 2, "pl"), "you-pl": ("you", 2, "pl"),
           "they": ("they", 3, "pl"), "1sg": ("I", 1, "sg"), "2sg": ("you", 2, "sg"), "3sg": ("he/she", 3, "sg"),
           "1pl": ("we", 1, "pl"), "2pl": ("you", 2, "pl"), "3pl": ("they", 3, "pl"),
           "io": ("I", 1, "sg"), "tu": ("you", 2, "sg"), "lui": ("he/she", 3, "sg"), "lei": ("he/she", 3, "sg"),
           "noi": ("we", 1, "pl"), "voi": ("you", 2, "pl"),
           "io": ("I", 1, "sg"), "tu": ("you", 2, "sg"), "lui, lei": ("he/she", 3, "sg"), "noi": ("we", 1, "pl"),
           "voi": ("you", 2, "pl"), "loro": ("they", 3, "pl")}
# a word of an ending's name -> (feature, value)
TOKENS = {"past": ("tense", "past"), "preterite": ("tense", "past"), "p.r.": ("tense", "past"),
          "remote past": ("tense", "past"), "passato": ("tense", "past"),
          "present": ("tense", "present"), "pres.": ("tense", "present"),
          "perfect": ("aspect", "perfect"), "perfetto": ("aspect", "perfect"),
          "imperfect": ("tense", "imperfect"), "imperf.": ("tense", "imperfect"),
          "past continuous": ("tense", "past-continuous"),
          "progressive": ("aspect", "progressive"), "ing": ("aspect", "progressive"), "-ing": ("aspect", "progressive"),
          "future": ("tense", "future"), "fut.": ("tense", "future"), "will": ("tense", "future"),
          "conditional": ("mood", "conditional"), "cond.": ("mood", "conditional"),
          "subjunctive": ("mood", "subjunctive"), "subj.": ("mood", "subjunctive"), "let": ("mood", "subjunctive"),
          "imperative": ("mood", "imperative"), "imper.": ("mood", "imperative"),
          "aorist": ("aspect", "habitual"), "habitual": ("aspect", "habitual"),
          "reported": ("evidence", "reported"), "past, reported": ("evidence", "reported"),
          "not": ("negative", True), "negative": ("negative", True),
          "cannot": ("able", "cannot"), "can": ("able", "can"), "must": ("modal", "must"),
          "passive": ("voice", "passive"), "infinitive": ("form", "infinitive"), "to-inf": ("form", "infinitive"),
          "to …": ("form", "infinitive"), "verbal noun": ("form", "infinitive"), "…ing": ("form", "infinitive"),
          "gerund": ("form", "gerund"), "participle": ("form", "participle")}


class Feats(dict):
    """{"person": "I" | ..., "num": "sg" | "pl", "p": 1..3, "tense", "aspect", "mood", "negative", "able", "modal",
    "evidence", "voice", "form"}: whatever the endings named, nothing else."""

    def __getattr__(self, k):
        return self.get(k)


_ALIEN = None


def _alien():
    """The endings' names in a learner's language other than English, read back to their English keys
    ("loro, passato" → they, past), from the endings' own table."""
    global _ALIEN
    if _ALIEN is None:
        _ALIEN = {}
        try:
            import glossendings
            names = glossendings.NAMES
        except (ImportError, AttributeError):
            names = {}
        persons = {"I", "you", "he", "we", "you-pl", "they"}
        for g, tab in names.items():
            if g == "en":
                continue
            for k, v in sorted(tab.items(), key=lambda kv: kv[0] in persons):    # a person wins (loro: they)
                if v not in TOKENS and v not in PERSONS:
                    _ALIEN[v] = names.get("en", {}).get(k, k)
    return _ALIEN


def _bits(endings):
    alien = _alien()
    for e in endings or ():
        key, name = e.get("key") or "", e.get("name") or ""
        if key and key != "form":
            yield key
        if name:
            if name in TOKENS or name in PERSONS:
                yield name
            if name in alien:
                yield alien[name]
            for b in re.split(r"\s*,\s*", name):
                b = b.strip()
                yield b
                if b in alien:
                    yield alien[b]
                for x in b.split():
                    yield x


def features(endings, extra=()):
    """The endings' names and keys read into one bundle; `extra`, more endings (a verb group's auxiliary)."""
    f = Feats()
    for b in list(_bits(endings)) + list(_bits(extra)):
        if b in PERSONS:
            word, p, num = PERSONS[b]
            if "person" not in f or b in ("he, she", "you (pl.)", "lui, lei"):
                f.update(person=word, p=p, num=num)
        elif b in TOKENS:
            k, v = TOKENS[b]
            if k == "tense" and f.get("tense") in ("past-continuous", "imperfect") and v in ("past", "present"):
                continue
            f[k] = v
    if not f.get("person") and any(b == "plural" for b in _bits(endings)) and (f.get("tense") or f.get("aspect")):
        f.update(person="they", p=3, num="pl")      # Turkish -ler on a verb: they
    if f.get("able") == "can" and f.get("negative"):
        f["able"], f["negative"] = "cannot", False
    return f


def combine(main, aux, code):
    """A verb group: the main verb's bundle with the auxiliary's (Persian شده بود, Italian ha finito, è iniziato)."""
    f = Feats(main)
    for k in ("person", "p", "num"):
        if aux.get(k) and not f.get(k):
            f[k] = aux[k]
    if aux.get("negative"):
        f["negative"] = True
    at = aux.get("tense")
    if code == "it":                    # avere / essere + participle
        f["aspect"] = "perfect"
        f["tense"] = {"present": "present", "imperfect": "past", "past": "past", "future": "future"}.get(at, "present")
        if aux.get("mood"):
            f["mood"] = aux["mood"]
    elif code == "fa":                  # the participle (perfect) + بودن
        if main.get("aspect") == "perfect" or main.get("form") == "participle":
            f["aspect"] = "perfect"
            f["tense"] = "past" if at in ("past", "past-continuous") else "present"
        if aux.get("mood") == "subjunctive":
            f["mood"] = "subjunctive"
    return f


# -------------------------------------------------------------------- the words a group takes into its verb
AUX = {"it": {"avere", "essere", "stare"}, "fa": {"بودن", "است", "هست", "باشد"}, "tr": set(),
       "hi": {"होना"}}
COPULA = {"it": {"essere"}, "fa": {"بودن", "است", "هست", "هستن", "استن"}, "tr": set(), "hi": {"होना"}}
HAVE = {"it": {"avere"}}
MODALS = {"fa": {"توانستن": "can", "بایستن": "must", "باید": "must", "خواستن": "want"},
          "it": {"potere": "can", "dovere": "must", "volere": "want"}, "tr": {}}
# The auxiliaries as written, where the units give the word as its own lemma (ha, era): -> (lemma, the ending's name)
AUX_FORMS = {"it": {"stato": ("essere", "participle"), "stata": ("essere", "participle"),
                    "stati": ("essere", "participle"), "state": ("essere", "participle"),
                    "ho": ("avere", "1sg pres."), "hai": ("avere", "2sg pres."), "ha": ("avere", "3sg pres."),
                    "abbiamo": ("avere", "1pl pres."), "avete": ("avere", "2pl pres."), "hanno": ("avere", "3pl pres."),
                    "avevo": ("avere", "1sg imperfect"), "aveva": ("avere", "3sg imperfect"),
                    "avevano": ("avere", "3pl imperfect"), "avrà": ("avere", "3sg fut."),
                    "avrebbe": ("avere", "3sg cond."), "sono": ("essere", "1sg pres."), "sei": ("essere", "2sg pres."),
                    "è": ("essere", "3sg pres."), "siamo": ("essere", "1pl pres."), "siete": ("essere", "2pl pres."),
                    "ero": ("essere", "1sg imperfect"), "eri": ("essere", "2sg imperfect"),
                    "era": ("essere", "3sg imperfect"), "eravamo": ("essere", "1pl imperfect"),
                    "erano": ("essere", "3pl imperfect"), "sarà": ("essere", "3sg fut."),
                    "sarebbe": ("essere", "3sg cond."), "fu": ("essere", "3sg p.r."), "ebbe": ("avere", "3sg p.r.")}}
PROGRESSIVE = {"fa": {"داشتن"}}
PROGRESSIVE_AFTER = {"hi": {"रहना"}}
# A negation said by its own words beside a finite verb: the verb's own negative ("does not touch"), the words nothing.
# French says it on both sides (ne … pas), the spoken language after only (c'est pas)
NEG_BEFORE = {"it": {"non"}, "ca": {"no"}, "es": {"no"}, "fr": {"ne", "n'", "n’", "n"}}
NEG_AFTER = {"fr": {"pas", "point"}}
# A negation that is "never" (non … mai, ne … jamais, no … nunca): left as the words say it, for the translation
NEVER_AFTER = {"it": {"mai"}, "ca": {"mai", "mai més"}, "es": {"nunca", "jamás"}, "fr": {"jamais"}}
# Catalan's past: anar in the present + an infinitive (va enviar: sent)
GO_PAST = {"ca": {"anar"}}
# The Romance perfect: the auxiliary + a participle, where the units name no ending on the participle (a fait: has done)
PERFECT_AUX = {"fr": {"avoir", "être"}, "ca": {"haver"}, "es": {"haber"}}   # खा रहा हूँ: after a verb the units call progressive, it says nothing
# The languages whose grammar words follow their noun (घर पर, house on): said before it in the learner's language
POSTPOSITIONAL = {"hi"}       # داشت … می‌کرد: داشتن before a continuous verb of the same person
VERB_FINAL = {"fa", "tr", "ja", "hi", "ko"}


# -------------------------------------------------------------------- the grammar words, by a closed list
GRAMMAR = {
    "fa": {"را": "(obj.)", "رو": "(obj.)", "ای": "", "ی": "", "در": "in", "به": "to", "از": "from", "با": "with",
           "بر": "on", "برای": "for", "بی": "without", "تا": "until", "که": "that", "و": "and", "یا": "or",
           "اما": "but", "ولی": "but", "هم": "also", "این": "this", "آن": "that", "همین": "this same",
           "همان": "that same", "من": "I", "تو": "you", "او": "he/she", "ما": "we", "شما": "you", "آنها": "they",
           "آن‌ها": "they", "ایشان": "they", "مثل": "like", "مانند": "like", "چون": "because", "اگر": "if",
           "هر": "every", "همه": "all", "هیچ": "no", "چه": "what", "چرا": "why", "کجا": "where", "کی": "who",
           "چطور": "how", "نه": "no", "بله": "yes", "خیلی": "very", "هنوز": "still", "دیگر": "other", "خود": "self",
           "پیش": "before", "پس": "then", "روی": "on", "زیر": "under", "کنار": "beside", "بین": "between",
           "میان": "among", "بعد": "after", "قبل": "before", "اینجا": "here", "آنجا": "there"},
    "tr": {"ve": "and", "ile": "with", "de": "also", "da": "also", "bu": "this", "şu": "that", "o": "that",
           "ben": "I", "sen": "you", "biz": "we", "siz": "you", "onlar": "they", "bir": "a", "ne": "what",
           "gibi": "like", "için": "for", "kadar": "as far as", "ama": "but", "fakat": "but", "çok": "very",
           "daha": "more", "en": "most", "hiç": "at all", "mı": "", "mi": "", "mu": "", "mü": "", "ki": "that",
           "ya": "or", "veya": "or", "her": "every", "hem": "both", "diye": "saying", "sonra": "then",
           "önce": "before", "şimdi": "now", "artık": "now", "bile": "even", "yine": "again", "gene": "again"},
    "hi": {"का": "of", "की": "of", "के": "of", "को": "to", "में": "in", "पर": "on", "से": "from", "ने": "",
           "तक": "until", "लिए": "for", "साथ": "with", "बाद": "after", "पहले": "before", "बिना": "without",
           "और": "and", "या": "or", "लेकिन": "but", "मगर": "but", "नहीं": "not", "न": "not",
           "भी": "also", "ही": "", "तो": "", "कि": "that", "अगर": "if", "क्योंकि": "because",
           "मैं": "I", "तुम": "you", "तू": "you", "आप": "you", "वह": "he/she", "वो": "he/she", "वे": "they",
           "हम": "we", "यह": "this", "ये": "these", "मुझे": "me", "मुझको": "me", "तुम्हें": "you", "आपको": "you",
           "उसे": "him/her", "उसको": "him/her", "हमें": "us", "उन्हें": "them", "इसे": "this",
           "मेरा": "my", "मेरी": "my", "मेरे": "my", "तुम्हारा": "your", "तुम्हारी": "your", "तुम्हारे": "your",
           "तेरा": "your", "तेरी": "your", "तेरे": "your", "आपका": "your", "आपकी": "your", "आपके": "your",
           "उसका": "his/her", "उसकी": "his/her", "उसके": "his/her", "हमारा": "our", "हमारी": "our",
           "हमारे": "our", "उनका": "their", "उनकी": "their", "उनके": "their", "इसका": "its", "इसकी": "its",
           "इसके": "its", "अपना": "own", "अपनी": "own", "अपने": "own", "कौन": "who", "क्या": "what",
           "कहाँ": "where", "क्यों": "why", "कैसे": "how", "कब": "when", "जो": "who", "बहुत": "very", "सब": "all"},
    "fr": {"ne": "", "n'": "", "n’": "", "pas": "not", "point": "not"},
    "it": {"il": "the", "lo": "the", "la": "the", "i": "the", "gli": "the", "le": "the", "l'": "the",
           "un": "a", "uno": "a", "una": "a", "un'": "a", "di": "of", "d'": "of", "a": "to", "ad": "to",
           "da": "from", "in": "in", "con": "with", "su": "on", "per": "for", "tra": "between", "fra": "between",
           "senza": "without", "del": "of the", "dello": "of the", "della": "of the", "dell'": "of the",
           "dei": "of the", "degli": "of the", "delle": "of the", "al": "to the", "allo": "to the",
           "alla": "to the", "all'": "to the", "ai": "to the", "agli": "to the", "alle": "to the",
           "dal": "from the", "dallo": "from the", "dalla": "from the", "dall'": "from the", "dai": "from the",
           "dagli": "from the", "dalle": "from the", "nel": "in the", "nello": "in the", "nella": "in the",
           "nell'": "in the", "nei": "in the", "negli": "in the", "nelle": "in the", "sul": "on the",
           "sullo": "on the", "sulla": "on the", "sull'": "on the", "sui": "on the", "sugli": "on the",
           "sulle": "on the", "col": "with the", "e": "and", "ed": "and", "o": "or", "ma": "but", "che": "that",
           "non": "not", "se": "if", "come": "as", "quando": "when", "dove": "where", "perché": "because",
           "mentre": "while", "anche": "also", "io": "I", "tu": "you", "lui": "he", "lei": "she", "noi": "we",
           "voi": "you", "loro": "they", "mi": "me", "ti": "you", "ci": "us", "vi": "you", "si": "", "ne": "",
           "gli'": "him", "mio": "my", "mia": "my", "miei": "my", "mie": "my", "tuo": "your", "tua": "your",
           "suo": "his", "sua": "his", "suoi": "his", "sue": "his", "nostro": "our", "nostra": "our",
           "questo": "this", "questa": "this", "quel": "that", "quello": "that", "quella": "that",
           "tutto": "all", "tutti": "all", "molto": "very", "più": "more", "già": "already", "ancora": "still",
           "sempre": "always", "mai": "ever", "qui": "here", "lì": "there", "là": "there", "c'": "there"}}


def grammar(code, gloss, word, lemma):
    """A grammar word's gloss from the language's closed list (the surface first, then the lemma): '' says nothing
    (Persian's indefinite ی), None where the list does not hold it."""
    if gloss != "en":
        return None
    table = GRAMMAR.get(code.split(".")[0], {})
    for k in ((word or "").casefold(), (lemma or "").casefold()):
        if k in table:
            return table[k]
    return None


# -------------------------------------------------------------------- the English templates
BE = {("present", 1, "sg"): "am", ("present", 3, "sg"): "is", ("past", 1, "sg"): "was", ("past", 3, "sg"): "was"}


def _be(tense, f):
    p, num = f.get("p") or 3, f.get("num") or "sg"
    return BE.get((tense, p, num), "are" if tense == "present" else "were")


def _has(f):
    return "has" if (f.get("p") or 3) == 3 and (f.get("num") or "sg") == "sg" else "have"


def _forms(form, base):
    """form(lemma, pos, want) from the learner's language's dictionary, with the regular endings where it lists none."""
    head, _, rest = base.partition(" ")
    tail = (" " + rest) if rest else ""
    irregular = {"be": {"past": "was", "pp": "been", "ing": "being", "3sg": "is"},
                 "have": {"past": "had", "pp": "had", "ing": "having", "3sg": "has"}}

    def one(want):
        if head in irregular:
            return irregular[head][want]
        tags = {"past": {"past"}, "pp": {"past", "participle"}, "ing": {"present", "participle"},
                "3sg": {"present", "third-person", "singular"}}[want]
        got = form("en", head, "verb", tags, None) if form else None
        if got:
            return got
        if want == "past" or want == "pp":
            if want == "pp":
                got = form("en", head, "verb", {"past"}, None) if form else None
                if got:
                    return got
            return head + "d" if head.endswith("e") else (head[:-1] + "ied" if re.search(r"[^aeiou]y$", head)
                                                          else head + "ed")
        if want == "ing":
            return (head[:-1] if head.endswith("e") and not head.endswith("ee") else head) + "ing"
        return head + "es" if re.search(r"(s|sh|ch|x|o)$", head) else (
            head[:-1] + "ies" if re.search(r"[^aeiou]y$", head) else head + "s")
    return lambda want: one(want) + tail


# The subject pronouns of a learner's language other than English, by the English ones the endings give.
SUBJECTS = {"it": {"I": "io", "you": "tu", "he/she": "lui/lei", "he": "lui", "she": "lei", "it": "esso", "we": "noi",
                   "they": "loro"}}
NOT = {"it": "non"}


def aux_equivalent(base_code, gloss, lemma):
    """An auxiliary's or modal's word in the learner's language (English, Italian), or None to keep the
    dictionary's."""
    if gloss == "it":
        return ("essere" if lemma in COPULA.get(base_code, ()) else "avere" if lemma in HAVE.get(base_code, ()) else
                IT_WORD.get(MODALS.get(base_code, {}).get(lemma, "be"), "essere"))
    if gloss != "en":
        return None
    return ("to be" if lemma in COPULA.get(base_code, ()) else "to have" if lemma in HAVE.get(base_code, ()) else
            "to " + MODALS.get(base_code, {}).get(lemma, "be"))


IT_WORD = {"can": "potere", "must": "dovere", "want": "volere", "be": "essere"}


IT_PERSON = {1: "first-person", 2: "second-person", 3: "third-person"}
IT_MODAL = {"can": "potere", "cannot": "potere", "must": "dovere"}


def _plain(word):
    """An Italian form as written: the dictionary's stress marks off, a last accented vowel kept (dìssi: dissi)."""
    import unicodedata
    if not word:
        return word
    body = "".join(ch for ch in unicodedata.normalize("NFD", word[:-1]) if not unicodedata.combining(ch))
    out = unicodedata.normalize("NFC", body + word[-1])
    if out not in IT_KEEP_ACCENT and len(re.findall(r"[aeiouàèéìòù]+", out)) == 1:
        out = "".join(ch for ch in unicodedata.normalize("NFD", out) if not unicodedata.combining(ch))   # fù: fu
    return out


IT_KEEP_ACCENT = {"può", "più", "già", "giù", "ciò", "è", "dà", "là", "lì", "né", "sé", "sì", "tè", "dì"}


def _verb_it(base, f, form):
    """A learner's Italian: the verb conjugated from the dictionary's own forms by the feature bundle (disse, apriva,
    è andato, aveva detto, non poteva dormire), no subject pronoun (Italian says the person in the verb)."""
    words = base.split()
    head, rest = words[0], words[1:]
    p, num = f.get("p") or 3, "plural" if f.get("num") == "pl" else "singular"
    who = {IT_PERSON[p], num}

    def fin(lemma, tense):                  # a finite form of lemma, or None
        tags = {"present": {"present"}, "past": {"historic", "past"}, "imperfect": {"imperfect"},
                "future": {"future"}, "conditional": {"conditional"}, "subjunctive": {"present", "subjunctive"},
                "imperative": {"imperative"}}[tense]
        avoid = () if tense == "subjunctive" else ("subjunctive", "imperative") if tense != "imperative" else ()
        got = form("it", lemma, "verb", tags | who, default=None, avoid=avoid)
        if got is None and tense == "imperative":
            got = form("it", lemma, "verb", tags | {"second-person", num}, default=None)
        return _plain(got) if got else None

    def part(lemma):
        got = form("it", lemma, "verb", {"participle", "past"}, default=None)
        return _plain(got) if got else None

    def aux(lemma):
        got = form("it", lemma, "verb", {"auxiliary"}, default=None)
        return "essere" if got and _plain(got).startswith("ess") else "avere"
    tense, aspect, mood, fm = f.get("tense"), f.get("aspect"), f.get("mood"), f.get("form")
    if fm == "infinitive" or f.get("modal") == "want":
        out = head
    elif fm == "gerund":
        out = _plain(form("it", head, "verb", {"gerund"}, default=None) or head)
    elif f.get("able") or f.get("modal") in IT_MODAL:
        modal = IT_MODAL.get(f.get("able") or f.get("modal"), "potere")
        t = "imperfect" if tense in ("past", "past-continuous", "imperfect") else \
            "future" if tense == "future" else "conditional" if mood == "conditional" else "present"
        m = fin(modal, t)
        out = (m + " " + head) if m else None
    elif mood == "imperative":
        out = fin(head, "imperative")
    elif mood == "conditional":
        out = fin(head, "conditional")
    elif mood == "subjunctive":
        out = fin(head, "subjunctive")
    elif aspect == "perfect" or tense == "past-perfect" or f.get("evidence") == "reported":
        a, pp = aux(head), part(head)
        if pp and a == "essere" and num == "plural" and pp.endswith("o"):
            pp = pp[:-1] + "i"          # sono andati: the participle agrees with a plural subject
        t = "imperfect" if tense in ("past", "past-perfect", "imperfect", "past-continuous") or \
            f.get("evidence") == "reported" else "future" if tense == "future" else "present"
        av = fin(a, t)
        out = (av + " " + pp) if av and pp else None
    elif tense in ("past-continuous", "imperfect") or (aspect in ("progressive", "habitual") and tense == "past"):
        out = fin(head, "imperfect")
    elif aspect == "progressive" and tense != "past":
        st, g = fin("stare", "present"), form("it", head, "verb", {"gerund"}, default=None)
        out = (st + " " + _plain(g)) if st and g else fin(head, "present")
    elif tense == "past":
        out = fin(head, "past")
    elif tense == "future":
        out = fin(head, "future")
    elif tense == "present" or f.get("person"):
        out = fin(head, "present")
    else:
        out = head
    out = out or head
    if f.get("negative") or f.get("able") == "cannot":
        out = "non " + out
    return " ".join([out] + rest)


def verb(gloss, base, f, say_subject, form=None):
    """The verb said in the learner's language by its feature bundle: 'had gone down', 'could not sleep'."""
    if gloss == "it" and form is not None:
        return _verb_it(base, f, form)
    if gloss != "en":
        out = base
        if f.get("negative") or f.get("able") == "cannot":
            if gloss not in NOT:
                return out              # no English "not" in another language: the dictionary's word as it is
            out = NOT[gloss] + " " + out
        who = SUBJECTS.get(gloss, {}).get(f.get("person") or "") if say_subject else None
        return (who + " " + out) if who else out
    F = _forms(form, base)
    neg = bool(f.get("negative"))
    tense, aspect, mood = f.get("tense"), f.get("aspect"), f.get("mood")
    third = (f.get("p") or 3) == 3 and (f.get("num") or "sg") == "sg"
    is_be = base == "be"
    past = tense in ("past", "past-continuous", "imperfect") or (f.get("evidence") == "reported" and tense != "future")
    if f.get("form") == "gerund" and not f.get("person"):
        words = ("not " if neg else "") + F("ing")
    elif f.get("form") == "infinitive" and not f.get("person"):
        words = ("not to " if neg else "to ") + base
    elif mood == "imperative":
        words = ("do not " if neg else "") + base
    elif f.get("voice") == "passive":   # was dismissed, has been sent, will be done, can be seen
        n = " not" if neg else ""
        pp = F("pp")
        if f.get("able"):
            words = ("could" if past else "can") + (" not" if f.get("able") == "cannot" or neg else "") + " be " + pp
        elif tense == "future":
            words = "will" + n + " be " + pp
        elif aspect == "perfect" and past:
            words = "had" + n + " been " + pp
        elif aspect == "perfect":
            words = _has(f) + n + " been " + pp
        elif aspect == "progressive":
            words = _be("past" if past else "present", f) + n + " being " + pp
        else:
            words = _be("past" if past else "present", f) + n + " " + pp
    elif f.get("able"):
        can = f.get("able") == "cannot" or neg
        if past or aspect == "habitual" and tense == "past":
            words = ("could not " if can else "could ") + base
        elif tense == "future":
            words = ("will not be able to " if can else "will be able to ") + base
        else:
            words = ("cannot " if can else "can ") + base
    elif f.get("modal") == "must":
        words = ("must not " if neg else "must ") + base
    elif tense == "future" and aspect == "perfect":
        words = ("will not have " if neg else "will have ") + F("pp")
    elif tense == "future":
        words = ("will not " if neg else "will ") + base
    elif mood == "conditional":
        words = ("would not " if neg else "would ") + (("have " + F("pp")) if aspect == "perfect" else base)
    elif (aspect == "perfect" and past) or (f.get("evidence") == "reported" and tense == "past"):
        words = ("had not " if neg else "had ") + F("pp")
    elif aspect == "perfect":
        words = _has(f) + (" not " if neg else " ") + F("pp")
    elif f.get("evidence") == "reported" and tense != "past":
        words = ("did not " + base) if neg else F("past")
    elif aspect == "progressive":
        words = _be("past" if past else "present", f) + (" not " if neg else " ") + F("ing")
    elif tense == "past-continuous":
        words = _be("past", f) + (" not " if neg else " ") + F("ing")
    elif aspect == "habitual" and past:
        words = ("would not " if neg else "would ") + base
    elif past and is_be:
        words = _be("past", f) + (" not" if neg else "")
    elif past:
        words = ("did not " + base) if neg else F("past")
    elif mood == "subjunctive":
        words = ("not " if neg else "") + base
    elif is_be:
        words = _be("present", f) + (" not" if neg else "")
    elif f.get("person") or tense or aspect == "habitual":
        if neg:
            words = ("does not " if third else "do not ") + base
        else:
            words = F("3sg") if third and f.get("person") else base
    else:
        words = ("not " if neg else "") + base
    if say_subject and f.get("person"):
        words = f["person"] + " " + words
    return words
