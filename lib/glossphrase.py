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
           "voi": ("you", 2, "pl"), "loro": ("they", 3, "pl"),
           "she": ("he/she", 3, "sg"), "they two": ("they", 3, "pl")}     # Arabic: "you, she" (one spelling, two
# persons: the first wins), the dual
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
          "gerund": ("form", "gerund"), "participle": ("form", "participle"),
          "causative": ("voice", "causative"), "make …": ("voice", "causative"),
          "if": ("clause", "if"), "should": ("modal", "should"), "let's": ("mood", "lets"),
          "having …": ("form", "having"), "pres. part.": ("form", "gerund"), "-te (and, …ing)": ("form", "gerund")}
# a name that is SEVERAL features at once
TOKENS_MANY = {"pluperfect": {"aspect": "perfect", "tense": "past"}, "could": {"able": "can", "tense": "past"},
               "would have": {"mood": "conditional", "aspect": "perfect"},
               "past counterfactual": {"mood": "conditional", "aspect": "perfect"},
               "past progressive": {"aspect": "progressive", "tense": "past"},
               "will be able": {"able": "can", "tense": "future"}, "completed": {"aspect": "perfect"},
               "past habitual": {"aspect": "habitual", "tense": "past"}}
# the names that say nothing to the verb's words on purpose: the register, the politeness, the source's own particle
SILENT = {"coll.", "colloquial", "emphatic", "polite (-masu)"}
_SILENT_RE = re.compile(r"^\(.*\)$|^[1-3](sg|pl)(/[1-3](sg|pl))+$")    # (لم); 2sg/3sg: two persons, none said
# Turkish "let" (bakayım "let me look", baksın "let him look"): the optative, said with let
TOKENS["let"] = ("mood", "let")
TOKENS.update({"want": ("modal", "want"), "want to": ("modal", "want"), "not-š": ("negative", True)})
PERSONS["you two"] = ("you", 2, "pl")
SILENT |= {"polite"}
# the endings that are NO verb form: said by the composition itself (glossing._phrase before the word,
# glossing._learner_rules, the Turkish clause words), never by the verb's template.  A name units add that is in
# neither this set nor read by the writer fails tests/test_glossing.py "every form name units give"
NOT_A_FORM = frozenset((
    "plural", "indefinite", "ezafe", "comparative", "superlative", "copula", "is (cop.)", "become", "object",
    "to", "in", "from", "of", "with", "without", "like", "by", "for", "on", "in-ar", "the", "and", "so", "and then",
    "ness", "one who", "which is", "when", "while", "who", "as soon as", "reflexive", "reciprocal", "own",
    "my", "your", "his", "our", "your-pl", "their", "its", "his-m", "her", "his or object", "him", "her-obj",
    "them", "us", "me", "obj-me", "obj-you", "obj-him", "obj-us", "obj-you-pl", "obj-them",
    "feminine", "diminutive", "adverb", "oblique", "agent", "compound", "dual",
    "full of", "little", "same", "unreal",      # units' پر / کم / هم before a noun (said before it), اگر's "would"
    "or"))                              # joins the two forms of a shape of two tenses: the writer takes the first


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
            # a person wins (loro: they), then a form over a piece the composition says (che: let, not who)
            for k, v in sorted(tab.items(), key=lambda kv: (kv[0] in persons, kv[0] not in NOT_A_FORM)):
                if v not in TOKENS and v not in PERSONS:
                    eng = names.get("en", {}).get(k, k)
                    _ALIEN[v] = k if _read(eng) is None and _read(k) is not None else eng
                    pv, pe = _pieces(v), _pieces(eng)
                    if len(pv) > 1 and len(pv) == len(pe):      # passato, riferito: riferito is reported
                        for a, b in zip(pv, pe):
                            if a not in TOKENS and a not in PERSONS:
                                _ALIEN.setdefault(a, b)
    return _ALIEN


def _split(name):
    return [b.strip() for b in re.split(r"\s*[,;]\s*(?![^()]*\))", name or "") if b.strip()]


def _pieces(name):
    """A name's pieces: split at its commas and semicolons, never inside brackets ("-te (and, …ing)").  A name of two
    forms ("he, she, present or past continuous", "you (pl.), present or he, she, past continuous": a shape of two
    tenses units could not settle) gives its first form's pieces, never a mix of both; an or that joins no second
    form ("his or object") stays."""
    for sep in (" or ", " o "):
        if sep in (name or ""):
            head, _, tail = name.partition(sep)
            first = _split(tail)[:1]
            if first and (_read(first[0]) is not None or _read(_alien().get(first[0], "")) is not None):
                return _split(head)
    return _split(name)


def _bits(endings):
    alien = _alien()
    for e in endings or ():
        key, name = e.get("key") or "", e.get("name") or ""
        if key and key != "form":
            yield key
        if name:
            if name in TOKENS or name in PERSONS or name in TOKENS_MANY:
                yield name
            if name in alien:
                yield alien[name]
            for b in _pieces(name):
                yield b
                bs = [b]
                if b in alien:
                    yield alien[b]
                    bs.append(alien[b])
                for y in bs:
                    for x in y.split():
                        yield x


def _read(b):
    """What one bit says: a person, features, or nothing (None)."""
    if b in PERSONS:
        return {"person": b}
    if b in TOKENS_MANY:
        return dict(TOKENS_MANY[b])
    if b in TOKENS:
        k, v = TOKENS[b]
        return {k: v}
    return None


def unread(name):
    """The pieces of a form's name the writer reads nothing from (none on purpose: SILENT): what a test walks."""
    alien = _alien()
    if name in alien and (_read(alien[name]) is not None or all(_read(x) is not None for x in _pieces(alien[name]))):
        return []                       # passato, riferito: past, reported
    out = []
    for b in _pieces(name):
        cands = [b] + ([alien[b]] if b in alien else [])
        if any(c in SILENT or _SILENT_RE.match(c) for c in cands):
            continue
        if any(_read(c) is not None for c in cands):
            continue
        words = [x for c in cands for x in c.split()]
        if words and all(_read(x) is not None or x in SILENT or _SILENT_RE.match(x) for x in words[:len(b.split())]):
            continue
        if b in alien and all(_read(x) is not None for x in alien[b].split()):
            continue
        out.append(b)
    return out


def features(endings, extra=()):
    """The endings' names and keys read into one bundle; `extra`, more endings (a verb group's auxiliary)."""
    f = Feats()
    for b in list(_bits(endings)) + list(_bits(extra)):
        if b in PERSONS:
            word, p, num = PERSONS[b]
            if "person" not in f or b in ("he, she", "you (pl.)", "lui, lei"):
                f.update(person=word, p=p, num=num)
        elif b in TOKENS_MANY:
            f.update(TOKENS_MANY[b])
        elif b in TOKENS:
            k, v = TOKENS[b]
            if k == "tense" and f.get("tense") in ("past-continuous", "imperfect") and v in ("past", "present"):
                continue
            if k == "tense" and f.get("aspect") == "perfect" and f.get("tense") == "past" and v == "present":
                continue
            if k == "mood" and f.get("mood") in ("lets", "let") and v == "imperative":
                continue            # しよう "let's, imperative": let's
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
        if main.get("aspect") == "perfect" and main.get("tense") == "past" and not at:
            pass                        # the participle named the group's pluperfect (units: شده بود)
        elif main.get("aspect") == "perfect" or main.get("form") == "participle":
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


# ENGLISH AS THE TEXT (lane entext, a0.8.7; en-AS-THE-TEXT.md G2): English's grammar words in each learner's language,
# {gloss: {word: its word there}}.  '' says nothing there: the article before a Persian or Turkish noun, `to` before an
# infinitive (the learner's verb is given in its own infinitive), the auxiliaries of a verb group (had been waiting:
# the verb carries it), `it` and `there` as a dummy subject.  A key "word|UPOS" is the word in that part of speech
# (to|ADP: به, to|PART: nothing), read where the caller names one; the bare key is the reading where it does not.
# A Turkish case is an ending on the noun (-e, -de, -den, -in), never a word: those prepositions say nothing as words.
_EN_NEG = ("not", "n't", "don't", "doesn't", "didn't", "isn't", "aren't", "wasn't", "weren't", "haven't", "hasn't",
           "hadn't", "won't", "wouldn't", "shan't")
_EN_BE = ("am", "is", "are", "was", "were", "be", "been", "being", "'m", "'re", "'s")
_EN_HAVE = ("have", "has", "had", "having", "'ve", "'d")
_EN_DO = ("do", "does", "did")
_EN_WILL = ("will", "would", "shall", "'ll")


def _en_table(words, **groups):
    t = dict(words)
    for name, value in groups.items():
        for w in {"neg": _EN_NEG, "be": _EN_BE, "have": _EN_HAVE, "do": _EN_DO, "will": _EN_WILL}[name]:
            t.setdefault(w, value)
    return t


GRAMMAR["en"] = {
    "fa": _en_table({"did|VERB": "کردن", "does|VERB": "کردن", "do|VERB": "کردن", "having|VERB": "داشتن",
        "had|VERB": "داشتن", "has|VERB": "داشتن", "have|VERB": "داشتن",
        "the": "", "a": "یک", "an": "یک",
        "to": "", "to|PART": "", "to|ADP": "به", "of": "", "at": "در", "in": "در",
        "into": "به", "on": "روی", "onto": "روی", "from": "از",
        "with": "با", "without": "بدون", "for": "برای",
        "about": "درباره", "before": "قبل از",
        "after": "بعد از", "until": "تا", "till": "تا",
        "under": "زیر", "between": "بین", "among": "میان",
        "behind": "پشت", "beside": "کنار", "near": "نزدیک",
        "like": "مثل", "than": "از", "toward": "به سوی",
        "towards": "به سوی", "around": "دور", "during": "در طول",
        "upon": "بر",
        "and": "و", "or": "یا", "but": "اما", "if": "اگر",
        "because": "چون", "that": "که", "that|DET": "آن", "that|PRON": "آن",
        "though": "اگرچه", "although": "اگرچه",
        "while": "در حالی که", "nor": "نه",
        "when": "وقتی", "where": "کجا", "why": "چرا",
        "how": "چطور", "what": "چه", "who": "که", "which": "که",
        "i": "من", "me": "من", "my": "من", "you": "تو", "your": "تو",
        "he": "او", "him": "او", "his": "او", "she": "او", "her": "او",
        "it": "", "it|PRON": "", "its": "آن", "we": "ما", "us": "ما", "our": "ما",
        "they": "آن‌ها", "them": "آن‌ها",
        "their": "آن‌ها", "myself": "خودم",
        "yourself": "خودت", "himself": "خودش", "herself": "خودش",
        "itself": "خودش", "ourselves": "خودمان",
        "themselves": "خودشان", "this": "این", "these": "این",
        "those": "آن", "there": "", "there|ADV": "آنجا", "here": "اینجا",
        "can": "توانستن", "could": "توانستن",
        "can't": "نتوانستن", "cannot": "نتوانستن",
        "couldn't": "نتوانستن", "may": "شاید",
        "might": "شاید", "must": "باید", "should": "باید",
        "ought": "باید", "shouldn't": "نباید",
        "mustn't": "نباید", "all": "همه", "every": "هر",
        "each": "هر", "no": "هیچ", "very": "خیلی",
        "also": "هم", "only": "فقط"},
        neg="نه", be="", have="", do="", will=""),
    "tr": _en_table({"did|VERB": "yapmak", "does|VERB": "yapmak", "do|VERB": "yapmak", "having|VERB": "sahip olmak",
        "had|VERB": "sahip olmak", "has|VERB": "sahip olmak", "have|VERB": "sahip olmak",
        "the": "", "a": "bir", "an": "bir",
        "to": "", "to|PART": "", "to|ADP": "", "of": "", "at": "", "in": "içinde", "into": "içine",
        "on": "üstünde", "onto": "üzerine", "from": "", "with": "ile", "without": "olmadan",
        "for": "için", "about": "hakkında", "before": "önce", "after": "sonra", "until": "kadar",
        "till": "kadar", "under": "altında", "between": "arasında", "among": "arasında",
        "behind": "arkasında", "beside": "yanında", "near": "yakınında", "like": "gibi",
        "than": "", "toward": "doğru", "towards": "doğru", "against": "karşı",
        "around": "etrafında", "during": "sırasında", "upon": "üzerine",
        "and": "ve", "or": "veya", "but": "ama", "if": "eğer", "because": "çünkü",
        "that": "ki", "that|DET": "o", "that|PRON": "o", "though": "gerçi", "although": "gerçi",
        "while": "iken", "nor": "ne de", "when": "zaman", "where": "nerede", "why": "neden", "how": "nasıl",
        "what": "ne", "who": "kim", "which": "hangi",
        "i": "ben", "me": "beni", "my": "benim", "you": "sen", "your": "senin", "he": "o", "him": "onu",
        "his": "onun", "she": "o", "her": "onun", "it": "", "it|PRON": "", "its": "onun", "we": "biz",
        "us": "bizi", "our": "bizim", "they": "onlar", "them": "onları", "their": "onların",
        "myself": "kendim", "yourself": "kendin", "himself": "kendisi", "herself": "kendisi", "itself": "kendisi",
        "ourselves": "kendimiz", "themselves": "kendileri", "this": "bu", "these": "bu", "those": "o",
        "there": "", "there|ADV": "orada", "here": "burada",
        "may": "belki", "might": "belki", "must": "zorunda", "should": "gerek", "ought": "gerek",
        "all": "bütün", "every": "her", "each": "her", "no": "hiç", "very": "çok",
        "also": "ayrıca", "only": "sadece"},
        neg="değil", be="", have="", do="", will=""),
    "ar": _en_table({"did|VERB": "فعل", "does|VERB": "فعل", "do|VERB": "فعل", "having|VERB": "ملك", "had|VERB": "ملك",
        "has|VERB": "ملك", "have|VERB": "ملك", "weren't": "لم يكن", "wasn't": "لم يكن", "aren't": "ليس",
        "isn't": "ليس", "won't": "لن", "didn't": "لم", "the": "", "a": "", "an": "", "to": "", "to|PART": "",
        "to|ADP": "إلى", "of": "", "at": "عند",
        "in": "في", "into": "إلى", "on": "على", "from": "من", "with": "مع", "without": "بدون", "for": "من أجل",
        "about": "عن", "before": "قبل", "after": "بعد", "until": "حتى", "under": "تحت", "between": "بين",
        "behind": "خلف", "near": "قرب", "like": "مثل", "than": "من", "and": "و", "or": "أو", "but": "لكن",
        "if": "إذا",
        "because": "لأن", "that": "أن", "that|DET": "ذلك", "that|PRON": "ذلك", "when": "عندما", "where": "أين",
        "why": "لماذا", "how": "كيف", "what": "ماذا", "who": "من", "which": "أي", "i": "أنا", "me": "أنا", "my": "لي",
        "you": "أنت", "your": "لك", "he": "هو", "him": "هو", "his": "له", "she": "هي", "her": "هي", "it": "",
        "its": "له", "we": "نحن", "us": "نحن", "our": "لنا", "they": "هم", "them": "هم", "their": "لهم",
        "myself": "نفسي", "yourself": "نفسك", "himself": "نفسه", "herself": "نفسها", "themselves": "أنفسهم",
        "this": "هذا", "these": "هؤلاء", "those": "أولئك", "there": "", "there|ADV": "هناك", "here": "هنا",
        "can": "يستطيع", "could": "استطاع", "can't": "لا يستطيع", "cannot": "لا يستطيع", "couldn't": "لا يستطيع",
        "may": "ربما", "might": "ربما", "must": "يجب", "should": "ينبغي", "all": "كل", "every": "كل", "each": "كل",
        "no": "لا", "very": "جدا", "also": "أيضا", "only": "فقط"},
        neg="لا", be="", have="", do="", will=""),
    "hi": _en_table({"did|VERB": "करना", "does|VERB": "करना", "do|VERB": "करना", "having|VERB": "रखना",
        "had|VERB": "रखना", "has|VERB": "रखना", "have|VERB": "रखना", "the": "", "a": "एक", "an": "एक", "to": "",
        "to|PART": "", "to|ADP": "को", "of": "का", "at": "पर",
        "in": "में", "into": "में", "on": "पर", "from": "से", "with": "के साथ", "without": "बिना", "for": "के लिए",
        "about": "के बारे में", "before": "पहले", "after": "बाद", "until": "तक", "under": "नीचे", "between": "बीच",
        "behind": "पीछे", "near": "पास", "like": "जैसा", "than": "से", "and": "और", "or": "या", "but": "लेकिन",
        "if": "अगर", "because": "क्योंकि", "that": "कि", "that|DET": "वह", "that|PRON": "वह", "when": "जब",
        "where": "कहाँ", "why": "क्यों", "how": "कैसे", "what": "क्या", "who": "कौन", "which": "कौन सा", "i": "मैं",
        "me": "मुझे", "my": "मेरा", "you": "तुम", "your": "तुम्हारा", "he": "वह", "him": "उसे", "his": "उसका",
        "she": "वह", "her": "उसका", "it": "यह", "its": "उसका", "we": "हम", "us": "हमें", "our": "हमारा", "they": "वे",
        "them": "उन्हें", "their": "उनका", "myself": "खुद", "yourself": "खुद", "himself": "खुद", "herself": "खुद",
        "themselves": "खुद", "this": "यह", "these": "ये", "those": "वे", "there": "", "there|ADV": "वहाँ",
        "here": "यहाँ", "can": "सकना", "could": "सकना", "can't": "नहीं सकना", "cannot": "नहीं सकना",
        "couldn't": "नहीं सकना", "may": "शायद", "might": "शायद", "must": "चाहिए", "should": "चाहिए", "all": "सब",
        "every": "हर", "each": "हर", "no": "कोई नहीं", "very": "बहुत", "also": "भी", "only": "सिर्फ़"},
        neg="नहीं", be="", have="", do="", will=""),
    "de": _en_table({"did|VERB": "tun", "does|VERB": "tun", "do|VERB": "tun", "having|VERB": "haben",
        "had|VERB": "haben", "has|VERB": "haben", "have|VERB": "haben", "the": "", "a": "", "an": "", "to": "zu",
        "to|PART": "zu", "to|ADP": "zu", "of": "von",
        "at": "an", "in": "in", "into": "in", "on": "auf", "from": "von", "with": "mit", "without": "ohne",
        "for": "für", "about": "über", "before": "vor", "after": "nach", "until": "bis", "under": "unter",
        "between": "zwischen", "behind": "hinter", "near": "nahe", "like": "wie", "than": "als", "and": "und",
        "or": "oder", "but": "aber", "if": "wenn", "because": "weil", "that": "dass", "that|DET": "jener",
        "that|PRON": "das", "when": "wenn", "where": "wo", "why": "warum", "how": "wie", "what": "was", "who": "wer",
        "which": "welcher", "i": "ich", "me": "mich", "my": "mein", "you": "du", "your": "dein", "he": "er",
        "him": "ihn", "his": "sein", "she": "sie", "her": "ihr", "it": "es", "its": "sein", "we": "wir", "us": "uns",
        "our": "unser", "they": "sie", "them": "sie", "their": "ihr", "myself": "mich", "yourself": "dich",
        "himself": "sich", "herself": "sich", "themselves": "sich", "this": "dieser", "these": "diese",
        "those": "jene", "there": "", "there|ADV": "dort", "here": "hier", "can": "können", "could": "können",
        "can't": "nicht können", "cannot": "nicht können", "couldn't": "nicht können", "may": "vielleicht",
        "might": "vielleicht", "must": "müssen", "should": "sollen", "all": "alle", "every": "jeder", "each": "jeder",
        "no": "kein", "very": "sehr", "also": "auch", "only": "nur"},
        neg="nicht", be="", have="", do="", will="werden"),
    "fr": _en_table({"did|VERB": "faire", "does|VERB": "faire", "do|VERB": "faire", "having|VERB": "avoir",
        "had|VERB": "avoir", "has|VERB": "avoir", "have|VERB": "avoir", "the": "", "a": "", "an": "", "to": "",
        "to|PART": "", "to|ADP": "à", "of": "de", "at": "à",
        "in": "dans", "into": "dans", "on": "sur", "from": "de", "with": "avec", "without": "sans", "for": "pour",
        "about": "sur", "before": "avant", "after": "après", "until": "jusqu'à", "under": "sous", "between": "entre",
        "behind": "derrière", "near": "près de", "like": "comme", "than": "que", "and": "et", "or": "ou",
        "but": "mais", "if": "si", "because": "parce que", "that": "que", "that|DET": "ce", "that|PRON": "cela",
        "when": "quand", "where": "où", "why": "pourquoi", "how": "comment", "what": "quoi", "who": "qui",
        "which": "quel", "i": "je", "me": "moi", "my": "mon", "you": "tu", "your": "ton", "he": "il", "him": "lui",
        "his": "son", "she": "elle", "her": "son", "it": "il", "its": "son", "we": "nous", "us": "nous",
        "our": "notre", "they": "ils", "them": "les", "their": "leur", "myself": "moi-même", "yourself": "toi-même",
        "himself": "lui-même", "herself": "elle-même", "themselves": "eux-mêmes", "this": "ce", "these": "ces",
        "those": "ces", "there": "", "there|ADV": "là", "here": "ici", "can": "pouvoir", "could": "pouvoir",
        "can't": "ne pas pouvoir", "cannot": "ne pas pouvoir", "couldn't": "ne pas pouvoir", "may": "peut-être",
        "might": "peut-être", "must": "devoir", "should": "devoir", "all": "tout", "every": "chaque",
        "each": "chaque",
        "no": "aucun", "very": "très", "also": "aussi", "only": "seulement"},
        neg="pas", be="", have="", do="", will=""),
    "es": _en_table({"did|VERB": "hacer", "does|VERB": "hacer", "do|VERB": "hacer", "having|VERB": "tener",
        "had|VERB": "tener", "has|VERB": "tener", "have|VERB": "tener", "the": "", "a": "", "an": "", "to": "",
        "to|PART": "", "to|ADP": "a", "of": "de", "at": "en",
        "in": "en", "into": "en", "on": "sobre", "from": "de", "with": "con", "without": "sin", "for": "para",
        "about": "sobre", "before": "antes de", "after": "después de", "until": "hasta", "under": "bajo",
        "between": "entre", "behind": "detrás de", "near": "cerca de", "like": "como", "than": "que", "and": "y",
        "or": "o", "but": "pero", "if": "si", "because": "porque", "that": "que", "that|DET": "ese",
        "that|PRON": "eso", "when": "cuando", "where": "donde", "why": "por qué", "how": "cómo", "what": "qué",
        "who": "quién", "which": "cuál", "i": "yo", "me": "me", "my": "mi", "you": "tú", "your": "tu", "he": "él",
        "him": "lo", "his": "su", "she": "ella", "her": "su", "it": "", "its": "su", "we": "nosotros", "us": "nos",
        "our": "nuestro", "they": "ellos", "them": "los", "their": "su", "myself": "yo mismo",
        "yourself": "tú mismo", "himself": "él mismo", "herself": "ella misma", "themselves": "ellos mismos",
        "this": "este", "these": "estos", "those": "esos", "there": "", "there|ADV": "allí", "here": "aquí",
        "can": "poder", "could": "poder", "can't": "no poder", "cannot": "no poder", "couldn't": "no poder",
        "may": "quizás", "might": "quizás", "must": "deber", "should": "deber", "all": "todo", "every": "cada",
        "each": "cada", "no": "ningún", "very": "muy", "also": "también", "only": "solo"},
        neg="no", be="", have="", do="", will=""),
    "ca": _en_table({"did|VERB": "fer", "does|VERB": "fer", "do|VERB": "fer", "having|VERB": "tenir",
        "had|VERB": "tenir", "has|VERB": "tenir", "have|VERB": "tenir", "the": "", "a": "", "an": "", "to": "",
        "to|PART": "", "to|ADP": "a", "of": "de", "at": "a",
        "in": "a", "into": "a", "on": "sobre", "from": "de", "with": "amb", "without": "sense", "for": "per",
        "about": "sobre", "before": "abans de", "after": "després de", "until": "fins a", "under": "sota",
        "between": "entre", "behind": "darrere", "near": "a prop de", "like": "com", "than": "que", "and": "i",
        "or": "o", "but": "però", "if": "si", "because": "perquè", "that": "que", "that|DET": "aquell",
        "that|PRON": "allò", "when": "quan", "where": "on", "why": "per què", "how": "com", "what": "què",
        "who": "qui", "which": "quin", "i": "jo", "me": "em", "my": "meu", "you": "tu", "your": "teu", "he": "ell",
        "him": "el", "his": "seu", "she": "ella", "her": "seu", "it": "", "its": "seu", "we": "nosaltres",
        "us": "ens", "our": "nostre", "they": "ells", "them": "ells", "their": "seu", "myself": "jo mateix",
        "yourself": "tu mateix", "himself": "ell mateix", "herself": "ella mateixa", "themselves": "ells mateixos",
        "this": "aquest", "these": "aquests", "those": "aquells", "there": "", "there|ADV": "allà", "here": "aquí",
        "can": "poder", "could": "poder", "can't": "no poder", "cannot": "no poder", "couldn't": "no poder",
        "may": "potser", "might": "potser", "must": "haver de", "should": "haver de", "all": "tot", "every": "cada",
        "each": "cada", "no": "cap", "very": "molt", "also": "també", "only": "només"},
        neg="no", be="", have="", do="", will=""),
    "ja": _en_table({"did|VERB": "する", "does|VERB": "する", "do|VERB": "する", "having|VERB": "持つ", "had|VERB": "持つ",
        "has|VERB": "持つ", "have|VERB": "持つ", "the": "", "a": "", "an": "", "to": "", "to|PART": "", "to|ADP": "に",
        "of": "の", "at": "で",
        "in": "で", "into": "に", "on": "の上に", "from": "から", "with": "と", "without": "なしで", "for": "のために",
        "about": "について", "before": "前に", "after": "後で", "until": "まで", "under": "の下に", "between": "の間に",
        "behind": "の後ろに", "near": "の近くに", "like": "のように", "than": "より", "and": "と", "or": "または", "but": "しかし",
        "if": "もし", "because": "なぜなら", "that": "", "that|DET": "あの", "that|PRON": "あれ", "when": "時", "where": "どこ",
        "why": "なぜ", "how": "どう", "what": "何", "who": "誰", "which": "どれ", "i": "私", "me": "私", "my": "私の",
        "you": "あなた", "your": "あなたの", "he": "彼", "him": "彼", "his": "彼の", "she": "彼女", "her": "彼女", "it": "",
        "its": "その", "we": "私たち", "us": "私たち", "our": "私たちの", "they": "彼ら", "them": "彼ら", "their": "彼らの",
        "myself": "自分", "yourself": "自分", "himself": "自分", "herself": "自分", "themselves": "自分", "this": "この",
        "these": "これら", "those": "あれら", "there": "", "there|ADV": "そこ", "here": "ここ", "can": "できる", "could": "できる",
        "can't": "できない", "cannot": "できない", "couldn't": "できない", "may": "かもしれない", "might": "かもしれない", "must": "なければならない",
        "should": "べき", "all": "すべて", "every": "毎", "each": "各", "no": "ない", "very": "とても", "also": "も",
        "only": "だけ"},
        neg="ない", be="", have="", do="", will=""),
    "zh": _en_table({"did|VERB": "做", "does|VERB": "做", "do|VERB": "做", "having|VERB": "有", "had|VERB": "有",
        "has|VERB": "有", "have|VERB": "有", "wouldn't": "不会", "won't": "不会", "the": "", "a": "一个", "an": "一个", "to": "",
        "to|PART": "", "to|ADP": "到", "of": "的", "at": "在",
        "in": "在", "into": "进", "on": "在", "from": "从", "with": "和", "without": "没有", "for": "为", "about": "关于",
        "before": "之前", "after": "之后", "until": "直到", "under": "下", "between": "之间", "behind": "后面", "near": "附近",
        "like": "像", "than": "比", "and": "和", "or": "或者", "but": "但是", "if": "如果", "because": "因为", "that": "",
        "that|DET": "那", "that|PRON": "那", "when": "当", "where": "哪里", "why": "为什么", "how": "怎么", "what": "什么",
        "who": "谁", "which": "哪个", "i": "我", "me": "我", "my": "我的", "you": "你", "your": "你的", "he": "他", "him": "他",
        "his": "他的", "she": "她", "her": "她", "it": "它", "its": "它的", "we": "我们", "us": "我们", "our": "我们的",
        "they": "他们",
        "them": "他们", "their": "他们的", "myself": "自己", "yourself": "自己", "himself": "自己", "herself": "自己",
        "themselves": "自己", "this": "这", "these": "这些", "those": "那些", "there": "", "there|ADV": "那里", "here": "这里",
        "can": "能", "could": "能", "can't": "不能", "cannot": "不能", "couldn't": "不能", "may": "可能", "might": "可能",
        "must": "必须", "should": "应该", "all": "所有", "every": "每", "each": "每", "no": "没有", "very": "很", "also": "也",
        "only": "只", "didn't": "没", "hadn't": "没", "haven't": "没", "hasn't": "没"},
        neg="不", be="", have="", do="", will="会"),
}


# ENGLISH AUXILIARIES OF SEVERAL WORDS (en-tr #9 «are going to play»: going -> kalkış, the noun): read as one unit,
# the phrase is one grammar word, keyed by its lemma; each language's word where it has one, else its modal's
PERIPHRASTIC = {
    "be going to": dict(fr="aller", es="ir a", ca="anar a", ja="つもり", zh="要", like="will"),
    "have to": dict(es="tener que", like="must"),
    "used to": dict(fa="قبلاً", tr="eskiden", ar="كان", hi="पहले", de="früher", fr="autrefois", es="soler",
                    ca="soler", ja="以前", zh="以前"),
    "be able to": dict(tr="", like="can"),
    "ought to": dict(like="should"),
    "would rather": dict(fa="ترجیح دادن", tr="tercih etmek", ar="يفضل", hi="बेहतर", de="lieber", fr="préférer",
                         es="preferir", ca="preferir", ja="むしろ", zh="宁愿"),
    "be about to": dict(fa="در شرف", tr="üzere", ar="على وشك", hi="वाला", de="gleich", fr="sur le point de",
                        es="a punto de", ca="a punt de", ja="ところ", zh="即将"),
}
for _p, _w in PERIPHRASTIC.items():
    for _g, _t in GRAMMAR["en"].items():
        _t[_p] = _w[_g] if _g in _w else _t[_w["like"]]
_BE_FORMS = r"(?:be|am|is|are|was|were|been|being|'m|'s|'re|ain't|isn't|aren't|wasn't|weren't)"
_PERIPHRASTIC_FORMS = [(re.compile(r"(?:%s )?(?:going to|gonna)" % _BE_FORMS), "be going to"),
                       (re.compile(r"(?:have|has|had|having|hafta|hasta) to|hafta|hasta|gotta|ha(?:ve|s|d) got to"),
                        "have to"),
                       (re.compile(r"used to|use to"), "used to"),
                       (re.compile(r"(?:%s )?able to" % _BE_FORMS), "be able to"),
                       (re.compile(r"ought to|oughtn't to"), "ought to"),
                       (re.compile(r"(?:would|'d) rather|had rather"), "would rather"),
                       (re.compile(r"(?:%s )?about to" % _BE_FORMS), "be about to")]


def periphrastic(surface, lemma=None):
    """An English auxiliary of several words (are going to, 'd rather, gonna), by its surface or its lemma: its key in
    PERIPHRASTIC, or None.  The caller asks it of a unit, never of a word with the next word beside it."""
    if (lemma or "").casefold() in PERIPHRASTIC:
        return lemma.casefold()
    s = " ".join((surface or "").casefold().replace("\u2019", "'").split())
    if " " not in s and s not in ("gonna", "gotta", "hafta", "hasta"):
        return None
    for rx, key in _PERIPHRASTIC_FORMS:
        if rx.fullmatch(s):
            return key
    return None


def grammar(code, gloss, word, lemma, upos=None):
    """A grammar word's gloss from the language's closed list (the surface first, then the lemma): '' says nothing
    (Persian's indefinite ی), None where the list does not hold it.  English as the text: GRAMMAR["en"][gloss], a
    key "word|UPOS" first where `upos` is named."""
    base = code.split(".")[0]
    if base == "en":
        if gloss == "en":
            return None
        table = GRAMMAR["en"].get(gloss.split(".")[0], {})
        keys = [k.replace("\u2019", "'") for k in ((word or "").casefold(), (lemma or "").casefold()) if k]
        phrase = periphrastic(word, lemma)
        if phrase:                      # an auxiliary of several words: the phrase, never its pieces
            return table.get(phrase)
        if upos:
            keys = ["%s|%s" % (k, upos) for k in keys] + keys
        for k in keys:
            if k in table:
                return table[k]
        return None
    if gloss != "en":
        return None
    table = GRAMMAR.get(base, {})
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
IT_MODAL = {"can": "potere", "cannot": "potere", "must": "dovere", "should": "dovere"}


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


_IT_LEMMA = {}


def _it_lemma(word):
    """An Italian verb as the dictionary heads it: an equivalent the pack gives already conjugated (legge, gioca) is
    read back to its infinitive by the dictionary's form table -- only where the word is no verb's headword itself
    and names one verb only; else the word as it is."""
    if word in _IT_LEMMA:
        return _IT_LEMMA[word]
    out = word
    try:
        import lookup
        c = lookup._conn("it")
    except Exception:       # noqa: BLE001  no Italian dictionary: the word as given
        c = None
    if c is not None and not word.endswith(("are", "ere", "ire", "rre")):
        heads = {r[0] for r in c.execute("SELECT e.headword FROM form f JOIN entry e ON e.id = f.entry_id"
                                         " WHERE f.form = ? AND e.pos = 'verb'", (word,))}
        if len(heads) == 1:
            out = heads.pop()
    _IT_LEMMA[word] = out
    return out


def _verb_it(base, f, form):
    """A learner's Italian: the verb conjugated from the dictionary's own forms by the feature bundle (disse, apriva,
    è andato, aveva detto, non poteva dormire), no subject pronoun (Italian says the person in the verb)."""
    words = base.split()
    head, rest = words[0], words[1:]
    head = _it_lemma(head)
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
    elif fm == "having":                    # ले: avendo preso
        pp = part(head)
        a = aux(head)
        out = (("avendo " if a == "avere" else "essendo ") + pp) if pp else head
    elif fm == "gerund":
        out = _plain(form("it", head, "verb", {"gerund"}, default=None) or head)
    elif f.get("able") or f.get("modal") in IT_MODAL:
        modal = IT_MODAL.get(f.get("able") or f.get("modal"), "potere")
        t = "imperfect" if tense in ("past", "past-continuous", "imperfect") else \
            "future" if tense == "future" else "conditional" if mood == "conditional" or \
            f.get("modal") == "should" else "present"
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


LET = {"I": "let me", "we": "let us", "he/she": "let him/her", "they": "let them", "you": "let you"}
IT_LET = {"I": "che io", "we": "che noi", "he/she": "che lui/lei", "they": "che loro", "you": "che tu"}


def verb(gloss, base, f, say_subject, form=None):
    """The verb said in the learner's language by its feature bundle: 'had gone down', 'could not sleep'."""
    if f.get("clause") == "if" and gloss in ("en", "it"):        # söylersem, 言えば: if I say
        g = Feats(f)
        g.pop("clause")
        if g.get("mood") == "conditional" and gloss == "en":
            g.pop("mood")
        return ("if " if gloss == "en" else "se ") + verb(gloss, base, g, say_subject, form)
    if f.get("voice") == "causative" and gloss in ("en", "it"):  # ezdirmiş: had made crush; fa far schiacciare
        g = Feats(f)
        g.pop("voice")
        if gloss == "en":
            return verb(gloss, "make", g, say_subject, form) + " " + base
        return verb(gloss, "fare", g, False, form) + " " + base
    if f.get("mood") in ("lets", "let") and gloss in ("en", "it"):
        who = f.get("person") or ("we" if f["mood"] == "lets" else "he/she")
        if f["mood"] == "lets" or who == "we":
            if gloss == "it":
                g = Feats(f, person="we", p=1, num="pl", mood="subjunctive")
                return _verb_it(base, g, form) if form is not None else base
            return ("let's not " if f.get("negative") else "let's ") + base
        if gloss == "it":
            g = Feats(f, mood="subjunctive")
            return IT_LET.get(who, "che") + " " + (_verb_it(base, g, form) if form is not None else base)
        return LET.get(who, "let") + (" not " if f.get("negative") else " ") + base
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
    if f.get("form") == "having":                   # ले, लेकर: having taken
        words = ("not having " if neg else "having ") + F("pp")
    elif f.get("form") == "gerund" and not f.get("person"):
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
    elif f.get("modal") == "want":     # 食べたい: want to eat
        w = "wanted" if past else "wants" if third and f.get("person") else "want"
        words = (("did not want" if past else "does not want" if third and f.get("person") else "do not want")
                 if neg else w) + " to " + base
    elif f.get("modal") == "should":
        words = ("should not " if neg else "should ") + (("have " + F("pp")) if aspect == "perfect" else base)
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
