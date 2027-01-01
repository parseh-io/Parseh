#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""UNITS BEFORE WORDS (a0.8.7, workstream D): what in a sentence is ONE thing to gloss, found by Parseh itself.

    import glossunits
    glossunits.read("fa", "من فکر می‌کنم که او به خانه برگشت.")
    glossunits.read("tr", sentence, analysis=False)        # the dictionary alone, no analyzer asked

A sentence's words are not its units.  فکر می‌کنم is one verb (to think), «teşekkür ettim» one verb (to thank),
«ho bisogno» one verb (to need), کتاب ها one word written in two, خانه‌ی بزرگ پدرش one noun phrase held by the
ezafe.  Whoever glosses word by word glosses فکر as "thought" and می‌کنم as "I do", which is wrong twice.  An LLM
is told to keep these together (docs/lang/<code>.md "Chunking", docs/book-method/fields.md "What a chunk is"); this
finds them with what Parseh already holds, and says how sure it is.

WHERE A UNIT COMES FROM, in this order:
- THE DICTIONARY'S ENTRIES OF SEVERAL WORDS (lib/lookup.py's file; the own-language dictionary's idioms and
  compound verbs the day lane `dict` lands them, through the same seam `_entries`): a run of words that is one of
  their FORMS as written (تماس گرفتم is a form row of تماس گرفتن), or their pieces found over the sentence's LEMMAS
  (فکر + کردن in «فکر نمی‌کنم», avere + bisogno in «ho bisogno»), in order, with the gaps the language's recipe
  allows.  A placeholder piece (کسی, qualcuno, birini) stands for any one word.
- A PACK'S `compound` table, where a pack is installed for the language: the compounds the pack found standing in
  its sentences.  It adds no unit of its own; a unit it holds is marked `attested`.
- THE PARSE, where an analyzer is installed (lib/analyzer.py): it CHECKS every unit above -- its pieces linked by
  the dependencies, or not -- and adds the light verbs the dictionary does not list (`compound:lvc`) and the fixed
  expressions (`fixed`).  A unit the dictionary found with a gap is kept only where the parse links its pieces.
- THE LANGUAGE'S OWN RULES (RECIPES below): an ending written apart from its word (کتاب ها), a verb prefix written
  apart (نمی سوزانند), the ezafe group (lib/wordezafe.py's parse, or the kasra a reading edition writes), the
  verb group of an auxiliary and its participle.

EVERY UNIT SAYS WHICH IT WAS.  `source` (dictionary | pack | parse | rule), `check` (parse: the pieces are linked;
split: the parse does not link them; none: nothing could check it), and `sure`: true where a form of the entry
stands as written, or the parse links the pieces; false where the dictionary's pieces were found over lemmas with no
parse to say so.  With no analyzer it still works, less surely, and says so: `level` is "dictionary" or
"dictionary+analyzer".

WHAT IT RETURNS (the seam the chooser reads; docs/glossing.md, lane core, names it):

    {"lang", "level", "analyzer": the backend or "", "sentence",
     "words": [{"i", "at", "len", "word", "lemmas": [headwords, best first], "pos", "unit": index or None,
                "groups": [indexes], "grammar": the closed class or "", "never_gloss": bool,
                "endings": glossendings' answer}],
     "units": [{"kind", "layer", "head", "entry": the dictionary's id or None, "pos", "pieces": [word indexes],
                "spans": [[at, len], ...], "words": [as written], "source", "check", "relation", "sure",
                "attested", "apart", "note"}]}

A word belongs to at most one unit of the layer "lexical" (glossed as one thing: a compound verb, an idiom, a set
phrase) or "word" (one word written in several), and to any number of the layer "phrase" (an ezafe group, a verb
group), which is glossed word by word with the order and the endings it gives.

NOTHING HERE WRITES ANYTHING, and the look-up's answer to the pages is not changed: this module is beside it.  It
imports no analyzer: lib/analyzer.py is asked through its own door, and a refusal of any kind is the dictionary
level.
"""
import collections
import contextvars
import json
import os
import re
import sqlite3
import threading
import unicodedata

import languages
import langstamp
import lookup

LIB = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(LIB)

MAX_RUN = 5                  # a dictionary form of several words: at most this many written words
MAX_PIECES = 6               # an entry of more pieces than this is a proverb, matched only as a form
MAX_HITS = 4                 # the look-up's entries per word that count as its lemmas

# THE RECIPES: one code path, a setting per language.  A language with none is read with DEFAULT: the dictionary's
# entries, adjacent only, and the parse where there is one.
#   gap        the words a VERB entry's pieces may have between them with no parse (0: adjacent only)
#   gap_parse  ... where the parse links them
#   gap_other  the same for an entry that is not a verb (an idiom, a set phrase), no parse / parse
#   placeholders  the words an entry writes for "somebody", "something": any one word stands for them
#   slots         of the placeholders, those that stand for one closed set only (one's: my ... their)
#   apart      the endings written as a word of their own after their word (layer "word")
#   prefix_apart  the verb prefixes written as a word of their own before their verb (layer "word")
#   verb_group the auxiliaries of a verb group; `aux_forms` its written forms (with no parse)
#   ezafe      the language's ezafe group (Persian)
_EN_POSSESSIVES = ("my", "your", "his", "her", "its", "our", "their", "one's")
DEFAULT = {"gap": 0, "gap_parse": 2, "gap_other": (0, 0), "placeholders": (), "apart": (), "prefix_apart": (),
           "verb_group": False, "ezafe": False, "inflected_pieces": False, "stressed_forms": False,
           "parse_fixed": False, "auxiliaries": ()}
#   auxiliaries  the verbs that count with the grammar words: an entry of grammar words and one of these is no unit
#                («non essere» over «non sono andato»)
#   parse_fixed  the parse's `fixed` arcs make units of their own (off for Persian: Seraji's are pairs of grammar words,
#                «و یا», «تا از», «برنامه رو»)
#   stressed_forms  the dictionary's forms of several words write a stress the text does not (Italian «me ne vàdo»):
#                   they are also matched with every accent off
#   inflected_pieces  a piece written inflected in the headword (Turkish «aklına gelmek») matches a word of the same
#                   lemma and the same case ending (aklıma), never another case (evlerimizden is no «eve»)
# AN ARTICLED PREPOSITION and its preposition: a set phrase ending on the preposition takes it (fino alle: fino a)
_IT_CONTRACTIONS = {p + a: base for base, p in (("di", "de"), ("a", "a"), ("da", "da"), ("in", "ne"), ("su", "su"))
                    for a in ("l", "llo", "lla", "ll", "i", "gli", "lle")}
_IT_CONTRACTIONS.update({"col": "con", "coi": "con", "dei": "di", "ai": "a", "dai": "da", "nei": "in", "sui": "su",
                         "degli": "di", "agli": "a", "dagli": "da", "negli": "in", "sugli": "su"})

# THE HINDI POSSESSIVE PRONOUNS, which the dictionary lists under no pronoun: their pronoun and person
_HI_POSSESSIVES = {}
for _stem, _pron, _who in (("मेर", "मैं", "my"), ("तेर", "तू", "your"), ("तुम्हार", "तुम", "your"),
                           ("हमार", "हम", "our"), ("अपन", "अपना", "own"), ("आपक", "आप", "your"), ("उसक", "वह", "his"),
                           ("इसक", "यह", "his"), ("उनक", "वे", "their"), ("इनक", "ये", "their")):
    for _end in ("ा", "ी", "े"):
        _HI_POSSESSIVES[_stem + _end] = (_pron, _who)

RECIPES = {
    "fa": dict(DEFAULT, gap=0, gap_parse=5, gap_other=(0, 1),
               placeholders=("کسی", "چیزی", "کسیرا", "جایی", "فلان"),
               apart=("ها", "های", "هایی", "هایم", "هایت", "هایش", "هایمان", "هایتان", "هایشان", "ای", "ام", "ات",
                      "اش", "تر", "ترین", "شان", "مان", "تان", "ست", "اند", "ایم", "اید"),
               prefix_apart=("می", "نمی"), verb_group=True, ezafe=True, lvc_strict=True, same_spelling=(("ئی", "یی"),),
               object_markers=("را", "رو"), auxiliaries=("بودن", "است", "هست", "نیست"), participle=("ه", "ن"),
               stem_fit=True,
               clitics=("مان", "تان", "شان", "مون", "تون", "شون", "ام", "ات", "اش", "م", "ت", "ش"),
               # the ezafe as the writing shows it on a piece (اندازهٔ, اندازهِ; اندازه‌ی, بنای, روی: ی after these)
               ezafe_endings=("ٔ", "ِ"), ezafe_y_after=("ه", "ا", "و"),
               titles=("پروفسور", "آقای", "آقا", "خانم", "دکتر", "استاد", "عمو", "خاله", "دایی", "عمه", "مادام",
                       "مستر", "میس", "لرد", "شاهزاده", "ملکه", "پادشاه")),
    "hi": dict(DEFAULT, gap=0, gap_parse=2, gap_other=(0, 1), verb_group=True, possessives=_HI_POSSESSIVES,
               copulas=("है", "हैं", "हूँ", "हूं", "था", "थे", "थी", "थीं"), verb_first_same=True,
               vectors=("देना", "लेना", "जाना", "डालना", "बैठना", "उठना", "पड़ना", "आना", "रखना")),
    "ar": dict(DEFAULT, gap=0, gap_parse=2, gap_other=(0, 1), verb_first_same=True),
    "es": dict(DEFAULT, literal_grammar=True, gap=1, gap_parse=3, gap_other=(0, 1), parse_fixed=True, verb_group=True, plural_beats=True,
               auxiliaries=("haber", "ser", "estar"), contractions={"al": "a", "del": "de"}, adverb_gaps=True,
               verb_first_same=True,
               aux_forms={"ser": ("es", "soy", "eres", "somos", "sois", "son", "era", "eras", "éramos", "eran", "fue",
                                  "fueron", "sea", "sean"),
                          "haber": ("he", "has", "ha", "hemos", "habéis", "han", "había", "habían", "hay")},
               placeholders=("alguien", "algo", "alguno", "alguna"),
               titles=("señor", "señora", "señorita", "don", "doña", "doctor", "doctora", "profesor", "profesora",
                       "san", "santa", "tío", "tía", "rey", "reina")),
    "ca": dict(DEFAULT, literal_grammar=True, elisions={"l'": "el", "d'": "de", "n'": "en", "s'": "es", "m'": "em", "t'": "et"},
               gap=1, gap_parse=3, gap_other=(0, 1), parse_fixed=True, verb_group=True, plural_beats=True,
               auxiliaries=("haver", "ser", "estar"), verb_first_same=True, personal_articles=("en", "na", "la", "el"),
               aux_forms={"ser": ("és", "sóc", "ets", "som", "sou", "són", "era", "eres", "érem", "eren", "fou",
                                  "sigui"),
                          "haver": ("he", "has", "ha", "hem", "heu", "han", "havia", "havien"),
                          # the periphrastic past's anar (va dir: he said), never the adjective va (vain)
                          "anar": ("vaig", "vas", "va", "vam", "vau", "van", "vares", "vàrem", "vàreu", "varen")},
               contractions={"al": "a", "als": "a", "del": "de", "dels": "de", "pel": "per", "pels": "per",
                             "can": "ca"}, adverb_gaps=True, placeholders=("algú", "alguna cosa", "res"),
               titles=("senyor", "senyora", "senyoreta", "en", "na", "doctor", "doctora", "sant", "santa", "rei",
                       "reina")),
    "fr": dict(DEFAULT, literal_grammar=True, elisions={"l'": "le", "d'": "de", "j'": "je", "n'": "ne", "s'": "se", "qu'": "que", "m'": "me", "t'": "te",
                         "c'": "ce", "jusqu'": "jusque", "lorsqu'": "lorsque", "puisqu'": "puisque", "quoiqu'": "quoique"},
               gap=1, gap_parse=3, gap_other=(0, 1), parse_fixed=True, verb_group=True, plural_beats=True,
               auxiliaries=("avoir", "être"), verb_first_same=True,
               subjects=("je", "j'", "tu", "il", "elle", "on", "nous", "vous", "ils", "elles"), verb_after=("ne",),
               idiom_openers=("ça", "cela", "ce", "c'", "il y"),
               aux_forms={"être": ("suis", "es", "est", "sommes", "êtes", "sont", "était", "étaient", "fut", "soit"),
                          "avoir": ("ai", "as", "a", "avons", "avez", "ont", "avait", "avaient")},
               contractions={"au": "à", "aux": "à", "du": "de", "des": "de"}, adverb_gaps=True,
               placeholders=("quelqu'un", "quelque chose", "qqn", "qqch"),
               titles=("monsieur", "madame", "mademoiselle", "docteur", "professeur", "saint", "sainte", "oncle",
                       "tante", "roi", "reine", "m.", "mme")),
    "en": dict(DEFAULT, literal_grammar=True, subjects=("i", "you", "he", "she", "it", "we", "they"), gap=1, gap_parse=3, gap_other=(0, 1), parse_fixed=True, verb_group=True, plural_beats=True,
               verb_first_same=True, auxiliaries=("be", "have", "do"),
               aux_forms={"be": ("is", "are", "was", "were", "been", "am", "being"),
                          "have": ("has", "had", "having")},
               placeholders=("someone", "something", "somebody", "one's", "someone's", "somebody's", "oneself",
                             "sb", "sth"),
               # a placeholder that stands for a possessive or a reflexive only: «made up their mind» is make up
               # one's mind, «behaved herself» behave oneself (a plain placeholder takes no determiner)
               slots={"one's": _EN_POSSESSIVES, "someone's": _EN_POSSESSIVES, "somebody's": _EN_POSSESSIVES,
                      "oneself": ("myself", "yourself", "himself", "herself", "itself", "oneself", "ourselves",
                                  "yourselves", "themselves")},
               titles=("Mr", "Mr.", "Mrs", "Mrs.", "Ms", "Ms.", "Miss", "Dr", "Dr.", "Professor", "Prof.", "Uncle",
                       "Aunt", "Sir", "Lady", "Lord", "King", "Queen", "Saint", "St.")),
    "de": dict(DEFAULT, literal_grammar=True, gap=1, gap_parse=4, gap_other=(0, 1), parse_fixed=True, verb_group=True,
               auxiliaries=("haben", "sein", "werden"), capital_nouns=True, verb_first_same=True,
               aux_forms={"sein": ("bin", "bist", "ist", "sind", "seid", "war", "warst", "waren", "wart"),
                          "haben": ("habe", "hast", "hat", "haben", "habt", "hatte", "hatten"),
                          "werden": ("werde", "wirst", "wird", "werden", "werdet", "wurde", "wurden")},
               contractions={"am": "an", "ans": "an", "im": "in", "ins": "in", "zum": "zu", "zur": "zu",
                             "vom": "von", "beim": "bei", "aufs": "auf", "fürs": "für"},
               placeholders=("jemand", "jemanden", "jemandem", "etwas", "jmdn.", "jmdm.", "etw."),
               titles=("Herr", "Herrn", "Frau", "Fräulein", "Doktor", "Dr.", "Professor", "Prof.", "Onkel", "Tante",
                       "König", "Königin", "Sankt", "St.")),
    "tr": dict(DEFAULT, gap=0, gap_parse=2, gap_other=(0, 1), parse_fixed=True,
               # a personal or demonstrative pronoun with -(y)lA, «with» (onunla: o, no on + your + with)
               with_pronoun={"onunla": "o", "bununla": "bu", "şununla": "şu", "benimle": "ben", "seninle": "sen",
                             "bizimle": "biz", "sizinle": "siz", "onlarla": "onlar", "bunlarla": "bunlar",
                             "şunlarla": "şunlar", "kiminle": "kim", "neyle": "ne"},
               placeholders=("birini", "birine", "birinin", "birinden", "biriyle", "bir şey", "bir şeyi",
                             "bir şeye", "bir şeyden", "kimseyi", "kimseye", "bir yere", "bir yeri"),
               verb_group=True, inflected_pieces=True, auxiliaries=("olmak", "imek", "değil"),
               titles=("profesör", "doktor", "dr", "sayın"), titles_after=("bey", "hanım", "efendi", "paşa", "ağa"),
               ar_maz=True),
    "it": dict(DEFAULT, elisions={"l'": "il", "un'": "uno", "dell'": "della", "all'": "alla", "dall'": "dalla", "nell'": "nella",
                         "sull'": "sulla", "coll'": "colla", "quest'": "questo", "quell'": "quello", "d'": "di",
                         "bell'": "bello", "sant'": "santo", "dov'": "dove", "com'": "come", "anch'": "anche",
                         # the elided clitics (m'ero: mi + ero, c'era: ci + era, s'alzò, v'era, n'ebbe) and conjunctions
                         "m'": "mi", "t'": "ti", "s'": "si", "c'": "ci", "v'": "vi", "n'": "ne", "ch'": "che",
                         "quand'": "quando", "cos'": "cosa", "tutt'": "tutto", "senz'": "senza", "mezz'": "mezzo",
                         "quand’": "quando", "quegl'": "quegli", "begl'": "begli", "degl'": "degli", "agl'": "agli",
                         "dagl'": "dagli", "negl'": "negli", "sugl'": "sugli", "gl'": "gli"},
               gap=2, gap_parse=3, gap_other=(0, 1), parse_fixed=True,
               placeholders=("qualcuno", "qualcosa", "qualche", "qlcu", "qlco", "qualcun", "qualcuna"),
               verb_group=True, stressed_forms=True, auxiliaries=("essere", "avere", "stare"), plural_beats=True,
               aux_forms={"avere": ("ho", "hai", "ha", "abbiamo", "avete", "hanno", "avevo", "avevi", "aveva",
                                    "avevamo", "avevate", "avevano", "ebbi", "ebbe", "ebbero", "avrò", "avrai", "avrà",
                                    "avremo", "avrete", "avranno", "abbia", "abbiano", "avessi", "avesse", "avessero"),
                          "essere": ("sono", "sei", "è", "siamo", "siete", "ero", "eri", "era", "eravamo", "eravate",
                                     "erano", "fui", "fu", "furono", "sarò", "sarai", "sarà", "saremo", "sarete",
                                     "saranno", "sia", "siano", "fossi", "fosse", "fossero")},
               titles=("signor", "signore", "signora", "signorina", "dottor", "dottore", "dottoressa", "professor",
                       "professore", "professoressa", "zio", "zia", "papa", "re", "regina", "principe", "san"),
               contractions=_IT_CONTRACTIONS, adverb_gaps=True),
}

# what the parse says about two pieces it links: a relation that MAKES them one thing, beside one that only links
JOINING = {"compound:lvc": "compound verb", "compound": "compound", "fixed": "fixed expression",
           "compound:prt": "split verb", "flat": "name"}
LINKING = {"obj", "nmod", "nmod:poss", "obl", "amod", "advmod", "case", "det", "iobj", "xcomp", "nsubj", "dep",
           "compound:redup", "aux", "cop", "mark"} | set(JOINING)
AUX_RELATIONS = {"aux", "aux:pass", "cop"}
# what the parse says of a noun and a verb STANDING APART that makes them two things, for a recipe with `lvc_strict`
# (side by side the treebank often calls a light verb's noun its object: the rule would cost true units there)
NOT_A_COMPOUND = {"nsubj", "nsubj:pass", "csubj", "obj", "xcomp"}


def recipe(code):
    """The language's settings (RECIPES), or DEFAULT."""
    return RECIPES.get(languages.get_or_default(code).code, DEFAULT)


# ------------------------------------------------------------------------------------------ the closed lists
_GRAMMAR = {}
_GRAMMAR_LOCK = threading.Lock()
# THE EIGHT LANGUAGES' LISTS (lib/lang/<key>.grammar.json: fr es ca de hi ar ja zh) MAKE A WORD A GRAMMAR WORD only when
# this is on (coordinator, after c410d177: off until de-en's and fr-en's 150 are read on against off).  grammar_words()
# holds them either way; an entry is never refused for their sake, on or off.
GRAMMAR_FILE_KINDS = False


def _ra_after(words, i):
    """را closes the phrase that word i opens: within four words, no verb and no stop before it."""
    for m in range(i, min(i + 5, len(words))):
        x = words[m]
        if x["fold"] == "را" and m > i:
            return True
        if x.get("_stop") or x.get("pos") == "verb":
            return False
    return False


def _clause_after(words, i):
    """The words after the i-th up to the next stop (a comma, a full stop, a chunk's bound)."""
    out = []
    for x in words[i + 1:]:
        out.append(x)
        if x.get("_stop"):
            break
    return out


def _never_gloss_block(code):
    """The words of docs/lang/<code>.md's "## Never gloss" block, the list an LLM is told never to give an entry."""
    path = os.path.join(ROOT, "docs", "lang", "%s.md" % code)
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return []
    return langstamp.never_gloss(text)


def _grammar_file(key):
    """lib/lang/<key>.grammar.json, {} where there is none."""
    try:
        with open(os.path.join(LIB, "lang", "%s.grammar.json" % key), encoding="utf-8") as f:
            got = json.load(f)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def grammar_words(code, files=True):
    """THE GRAMMAR WORDS, from the closed lists the language's files already hold: lib/lang/<key>.chunk.json's
    `function_words` (their class: ADP, CONJ, PRON, AUX, ...), lib/lang/<key>.grammar.json's `grammar_words` (the
    same, read here alone and never by the chunker, so a language's cut does not move with them) and
    docs/lang/<code>.md's never-gloss list.  `files=False`: without the grammar files (what the units read while
    GRAMMAR_FILE_KINDS is off, and what refuses an entry, always).
    -> {folded word: {"class": the chunk file's class or "", "never_gloss": bool}}."""
    L = languages.get_or_default(code)
    key = (L.key, bool(files))
    with _GRAMMAR_LOCK:
        if key in _GRAMMAR:
            return _GRAMMAR[key]
    out = {}
    # a variety (ar.egy) has its own words first and its language's after them, as the chunker joins them
    import chunker
    data = chunker.rules(L.key)
    own = (chunker.variety_first(L.key, _grammar_file).get("grammar_words") or {}) if files else {}
    for cls, words in list((data.get("function_words") or {}).items()) + list(own.items()):
        if cls.startswith("_") or not isinstance(words, list):
            continue
        for w in words:
            k = lookup._fold(w, L)
            out.setdefault(k, {"class": cls, "never_gloss": False})
    for w, row in (lookup.rules(L.code).get("grammar") or {}).items():
        # the look-up's table of grammar words named by what they do (lib/lang/zh.lookup.json, ja: 的, は)
        k = lookup._fold(w, L)
        if not row.get("after") and not row.get("before_noun") and not row.get("only_before_verb"):
            out.setdefault(k, {"class": row.get("class") or "", "never_gloss": False})["class"] = row.get("class") or ""
    for w in _never_gloss_block(L.code):
        k = lookup._fold(w, L)
        out.setdefault(k, {"class": "", "never_gloss": True})["never_gloss"] = True
    with _GRAMMAR_LOCK:
        _GRAMMAR[key] = out
    return out


def _unit_grammar(code):
    """The grammar words a unit's kind is read by: the grammar files' only while GRAMMAR_FILE_KINDS is on."""
    return grammar_words(code, files=GRAMMAR_FILE_KINDS)


# ------------------------------------------------------------------------------------------ the entries
class _Entries:
    """The dictionary's entries of several words, indexed by their pieces (folded), read once per language."""

    def __init__(self, code, table=False, written=""):
        L = languages.get_or_default(code)
        self.L = L
        self.entry = {}                         # id -> (headword, pos, pieces folded)
        self.open = set()                       # the entries written with «...» between their pieces (دنبال ... بودن)
        self.spellings = {}                     # id -> its pieces written every way (_spellings), where more than one
        self.need = {}                          # id -> per spelling, the pieces a sentence must hold (no placeholder)
        self.by_piece = collections.defaultdict(set)
        self.piece_lemmas = {}                  # a piece written inflected (aklına) -> its own lemmas
        place = {lookup._fold(p, L) for p in recipe(code)["placeholders"]}
        self.place = place
        self.gram = grammar_words(code, files=False)  # (a listed entry is never refused for the grammar files)
        self.aux = {lookup._fold(x, L) for x in recipe(code).get("auxiliaries") or ()}
        self.aux_all = self.aux | {lookup._fold(f, L) for fs in (recipe(code).get("aux_forms") or {}).values()
                                   for f in fs}
        self.literal_grammar = bool(recipe(code).get("literal_grammar"))
        self.refused = set()                    # the pieces of the entries refused as literal (de la, I am)
        seen = set()
        c = lookup._conn(code)
        rows = c.execute("SELECT id, headword, pos FROM entry WHERE headword LIKE '% %'") if c is not None else ()
        for eid, head, pos in rows:
            self._add(eid, head, pos or "", seen)
        # THE LANGUAGE'S OWN DICTIONARY (lane `dict`, docs/glossing.md "What dict gives"): its idioms and compound
        # verbs, keyed ("own", id); an entry the bilingual one already has, by the same pieces, is not added twice
        for oid, head, kind, pos in _own_multiword(code):
            self._add(("own", oid), head, _own_pos(kind, pos), seen,
                      split=OWN_SPLIT)
        # TRANSLATION-TABLE HEADS (lane `dict`, lib/tableheads.py): the language's heads of several words English
        # Wiktionary's translation tables give and no entry table holds (به نظر رسیدن), keyed ("table", head); a head
        # ending in a verb of the dictionary's is a compound verb, the rest a phrase; nothing while its switch is off
        # THE GRAMMAR DATA'S COMPOUND PREPOSITIONS (lane `grammar`, glossgrammar.compounds), behind GRAMMAR_COMPOUNDS:
        # a head with "…" between its pieces (von … an) is an open entry, as the dictionaries' are
        for head, pieces, pos in (_grammar_compounds(code) if GRAMMAR_COMPOUNDS else ()):
            self._add(("grammar", head), head if "…" in head or "..." in head else " ".join(pieces), pos, seen,
                      split=OWN_SPLIT)
        for head in (_table_multiword(code) if table else ()):
            self._add(("table", head), head, "verb" if _ends_in_verb(code, head) else "phrase", seen,
                      split=OWN_SPLIT)
        # WRITTEN ENTRIES (lib/written.py): one more list read as a dictionary's, keyed ("written", head); only under a
        # Guard, whose caller confirms each such unit against a translation of the sentence; last, so that a head
        # another source gives is read as it was
        for head, pos in (_written_multiword(code, written) if written else ()):
            self._add(("written", head), head, _written_pos(pos), seen, split=OWN_SPLIT)

    def _article(self, piece):
        c = lookup._conn(self.L.code)
        return bool(c and c.execute("SELECT 1 FROM entry e JOIN form f ON f.entry_id = e.id WHERE f.form = ? AND "
                                    "e.pos = 'article' LIMIT 1", (piece,)).fetchone())

    def _add(self, eid, head, pos, seen, split=None):
        L = self.L
        words = [lookup._bare(w, L) for w in (split.split(head or "") if split else (head or "").split())]
        pieces = tuple(lookup._fold(w, L) for w in words if w)
        if len(pieces) < 2 or len(pieces) > MAX_PIECES or (isinstance(eid, tuple) and pieces in seen):
            return
        gram = self.gram
        if pos != "verb" and all(gram.get(p, {}).get("class") in ("DET", "PRON") for p in pieces):
            return              # an article and a possessive (i suoi) are no unit, from either dictionary
        # (a compound preposition of the grammar lane's tables is one by construction: «davant de», «invece di»,
        # «zusammen mit» are grammar words side by side and end in one; neither rule below refuses it)
        preposition = isinstance(eid, tuple) and eid[0] == "grammar" and pos in ("prep", "postp")
        if isinstance(eid, tuple) and not preposition and _all_grammar(pieces, gram, self.place | self.aux):
            return              # grammar words side by side are no unit: «non essere», «i suoi», «است که»
        if self.literal_grammar and len(pieces) == 2 and _all_grammar(pieces, gram, self.place | self.aux_all) and (
                any(p in self.place or p in self.aux_all for p in pieces) or self._article(pieces[1])):
            self.refused.add(pieces)
            return              # nor, in these languages, the bilingual one's grammar words with an auxiliary, a
                                # placeholder or an article (I am, je suis, be to, something to, de la, a la): what
                                # the sentence says word by word
        markers = {lookup._fold(x, L) for x in recipe(L.code).get("object_markers") or ()}
        if isinstance(eid, tuple) and not preposition and (
                _edge_word(gram.get(pieces[-1])) or _edge_word(gram.get(pieces[0]), True)
                or pieces[0] in markers or pieces[-1] in markers):
            return              # an own entry ending in a grammar word (آید و, آدم رو, او را), or opening with a
                                # conjunction or the object marker (رو داشتن): the edition's phrase, not a unit
        spellings = self._spellings(head, pos, pieces)
        if isinstance(eid, tuple) and any(v in seen for v in spellings):
            return              # the bilingual dictionary has it, written another way (hiçbir şey, hiç bir şey)
        seen.update(spellings)
        self.entry[eid] = (head, pos, pieces)
        if len(spellings) > 1:
            self.spellings[eid] = spellings
        if "..." in head or "…" in head:
            self.open.add(eid)
        self.need[eid] = [frozenset(p for p in v if p not in self.place) for v in spellings]
        for v in spellings:
            for p in v:
                if p not in self.place:
                    self.by_piece[p].add(eid)

    def rarest(self):
        """{piece: [(id, the pieces a spelling needs)]}, each spelling of each entry under its piece the fewest
        entries hold (a spelling of placeholders only is under none, as by_piece has it): made once."""
        if getattr(self, "_rarest", None) is None:
            out = collections.defaultdict(list)
            for eid, needs in self.need.items():
                for n in needs:
                    if n:
                        out[min(n, key=lambda p: (len(self.by_piece[p]), p))].append((eid, n))
            self._rarest = out
        return self._rarest

    def _spellings(self, head, pos, pieces):
        """THE ENTRY'S PIECES WRITTEN EVERY WAY A TEXT WRITES THEM: each space or zero-width joiner between two of
        its words kept as a cut or closed (چشم به راه: چشم به‌راه, چشم بهراه; hiç bir şey: hiçbir şey; the
        bilingual dictionary's سر به‌زیر: سر به زیر), the pieces as read first.  A verb entry's verb stays a piece
        of its own (its form is found by its lemma).  At least two pieces: one word is the look-up's."""
        L = self.L
        if "..." in head or "…" in head:
            return [pieces]
        atoms, cuts = [], []
        for m in re.finditer(r"([^\s\u200c]+)([\s\u200c]*)", head or ""):
            a = lookup._fold(lookup._bare(m.group(1), L), L)
            if not a:
                continue
            atoms.append(a)
            cuts.append(bool(m.group(2)))
        if L.code == "fa" and len(atoms) >= 2:
            # A CLOSED NOUN THE TEXT WRITES IN TWO WORDS (خاطرنشان کردن: «خاطر نشان کرد»): each atom but a verb's
            # last split where both halves are words of the dictionary
            heads = _fa_headwords(L.code)
            split = []
            for k, a in enumerate(atoms):
                if pos == "verb" and k == len(atoms) - 1:
                    continue
                if a not in heads:
                    continue        # (only a closed noun the dictionary has as a word: خاطرنشان, never ازکسی)
                for c in range(3, len(a) - 2):      # (halves of three letters at least: آشنا is no آش + نا)
                    if a[:c] in heads and a[c:] in heads and not (self.gram.get(a[:c]) or self.gram.get(a[c:])) \
                            and a[:c] not in self.place and a[c:] not in self.place:
                        split.append(tuple(atoms[:k]) + (a[:c], a[c:]) + tuple(atoms[k + 1:]))
            extra = [v for v in split if 2 <= len(v) <= MAX_PIECES]
        else:
            extra = []
        if len(atoms) < 2 or len(atoms) > MAX_PIECES + 2 or not all(cuts[:-1]):
            return [pieces] + [v for v in extra if v != pieces]
        n = len(atoms) - 1
        out = [pieces]
        for mask in range(1 << n):
            if pos == "verb" and mask >> (n - 1) & 1:
                continue        # the verb never closed onto the word before it
            v, cur = [], atoms[0]
            for b in range(n):
                if mask >> b & 1:
                    cur += atoms[b + 1]
                else:
                    v.append(cur)
                    cur = atoms[b + 1]
            v.append(cur)
            v = tuple(v)
            if len(v) >= 2 and len(v) <= MAX_PIECES and v not in out:
                out.append(v)
        return out + [v for v in extra if v not in out]


def _form_keeps_words(head, pieces, words, gram, R, L):
    """Is each content word of the headword among the written pieces, as itself or as one's lemma?  (for a moment is
    no «for a minute»; went to bed is go to bed; a placeholder or a grammar word of the headword asks nothing.)"""
    have = set()
    for p in pieces:
        have.add(words[p]["fold"])
        have.update(lookup._fold(x, L) for x in words[p].get("lemmas") or ())
        have.update(lookup._fold(h.get("headword") or "", L) for h in words[p].get("_hits") or ())
    loose = {lookup._fold(x, L) for x in (R.get("placeholders") or ())} | \
        {lookup._fold(x, L) for x in (R.get("slots") or {})}
    for x in (head or "").split():
        f = lookup._fold(lookup._bare(x, L), L)
        if not f or f in have or f in loose or f in gram or not re.search(r"\w", f):
            continue
        if any(f in h or h in f for h in have if len(h) > 3 and len(f) > 3):
            continue            # (a joined or hyphenated spelling: everyday, every day)
        import difflib
        if any(difflib.SequenceMatcher(None, f, h).ratio() >= 0.75 for h in have if len(h) > 1):
            continue            # (another spelling of the same word: meters, metres; a spoken فک for فکر)
        return False
    return True


_FA_HEADS = {}


def _fa_headwords(code):
    """The dictionary's headwords of one word, folded, made once (the halves a closed noun may be written as)."""
    if code not in _FA_HEADS:
        c = lookup._conn(code)
        L = languages.get_or_default(code)
        _FA_HEADS[code] = {lookup._fold(h, L) for (h,) in c.execute(
            "SELECT DISTINCT headword FROM entry WHERE headword NOT LIKE '% %' AND length(headword) > 1")} \
            if c is not None else set()
    return _FA_HEADS[code]


def _all_grammar(pieces, gram, also):
    """Are these folded pieces all grammar words (or of `also`: placeholders, auxiliaries)?  Then an own entry is
    no unit: «non essere», «است که».  (Not asked of the bilingual dictionary's, whose set phrases of grammar words
    are chosen: به سوی, با هم, bir daha.)"""
    return all(p in gram or p in also for p in pieces)


# the closed classes a unit may end in (a light verb or an auxiliary is no fault there: ...کردن, ... essere)
EDGE_OK = ("AUX", "VERB")


def _edge_word(g, first=False):
    """Is a grammar word at this edge of an own entry a sign that the entry is a phrase, not a unit?  At the end any
    closed-class word but a verb; at the start a conjunction or a particle, not a preposition (به دنیا آمدن).
    The object marker (the recipe's `object_markers`: را, رو) at either edge is checked by the caller."""
    if not g:
        return False
    if first:
        return g["class"] in ("CONJ", "CCONJ", "SCONJ", "PART")
    return g["class"] not in EDGE_OK


# an own dictionary's kind, as the part of speech the bilingual one would write; a `phrase` by its own part of speech
OWN_POS = {"compound-verb": "verb", "idiom": "phrase", "proverb": "proverb"}
OWN_PHRASE_POS = {"noun": "noun", "propn": "name", "name": "name", "adv": "adv", "adj": "adj", "verb": "verb",
                  "adp": "prep", "prep": "prep", "conj": "conj", "cconj": "conj", "sconj": "conj", "intj": "intj",
                  "pron": "pron", "det": "det", "num": "num"}
# an own headword's pieces: a Persian compound verb may be written with a joiner (فکر‌کردن), as the file's parts are
def _own_pos(kind, pos):
    """An own entry's part of speech for the matcher: a verb's idiom (rahat durmak, ödü kopmak) is a verb, so its
    last piece is matched inflected; another idiom a phrase."""
    if (pos or "").lower() == "verb":
        return "verb"
    return OWN_POS.get(kind or "") or OWN_PHRASE_POS.get((pos or "").lower(), "phrase")


OWN_SPLIT = re.compile(r"[\s\u200c]+")


def _own_multiword(code):
    """owndict.multiword(code) with each entry's part of speech: [(id, headword, kind, pos)], or nothing where lane
    `dict`'s module or the language's own dictionary is absent."""
    try:
        import owndict
    except ImportError:
        return ()
    try:
        if not owndict.available(code):
            return ()
        pos = {}
        for x, c in owndict._open(code):            # the part of speech, which multiword() does not carry
            for eid, p in c.execute("SELECT e.id, e.pos FROM entry e JOIN part p ON p.entry_id = e.id "
                                    "WHERE p.n = 1"):
                pos[owndict._id(code, x, eid)] = p
        return [(eid, head, kind, pos.get(eid, "")) for eid, head, kind in owndict.multiword(code)]
    except Exception:            # a broken own dictionary is "not installed" (docs/glossing.md)
        return ()


_ENTRIES = {}
_ENTRIES_LOCK = threading.Lock()


def _written_pos(pos):
    """A written entry's part of speech as the dictionary writes one: lib/written.py writes UD tags (VERB: verb, ADV:
    adv, AUX: verb), a dictionary's own word stays as it is, none is a phrase."""
    if not pos:
        return "phrase"
    return UPOS_POS[pos][0] if pos in UPOS_POS and pos != "PROPN" else "name" if pos == "PROPN" else pos


def _written_multiword(code, gloss):
    """The pair's written entries of several words: [(head, pos)], nothing where its switch is off or no file is there."""
    try:
        import written
    except ImportError:
        return ()
    try:
        out = {}
        for rows in written.heads(code, gloss).values():
            for r in rows:
                if OWN_SPLIT.search(r["head"].strip()):
                    out.setdefault(r["head"].strip(), r.get("pos") or "")
        return sorted(out.items())
    except Exception:           # a broken file is no file
        return ()


# THE GRAMMAR LANE'S COMPOUND PREPOSITIONS (glossgrammar.compounds: به صورت, در مورد, के लिए, على الرغم من, à cause
# de), rows of the language's own grammar data where no dictionary gives the unit: one more list of heads, keyed
# ("grammar", head).  On since a0.8.11 (docs/glossing.md: 72 passages, 71 better, 1 worse); off, as before.
GRAMMAR_COMPOUNDS = True


def _grammar_compounds(code):
    """The grammar data's compounds for this language: [(head, pieces, pos)], nothing where glossgrammar has none,
    lacks the function or fails."""
    try:
        import glossgrammar
        fn = getattr(glossgrammar, "compounds", None)
        rows = fn(code) if fn else ()
        return [((r.get("head") or "").strip(), [p for p in r.get("pieces") or () if p], r.get("pos") or "prep")
                for r in rows or () if (r.get("head") or "").strip() and len([p for p in r.get("pieces") or () if p]) >= 2]
    except Exception:           # a broken source is no source
        return []


def _table_multiword(code):
    """The translation-table heads of several words for this language: [head], nothing where lib/tableheads.py is
    absent or its switch off."""
    try:
        import tableheads
    except ImportError:
        return ()
    try:
        out = set()
        for rows in tableheads.heads(code).values():
            for r in rows:
                if OWN_SPLIT.search((r.get("head") or "").strip()):
                    out.add(r["head"].strip())
        return sorted(out)
    except Exception:           # a broken source is no source
        return ()


def _ends_in_verb(code, head):
    """Is the head's last word a verb the dictionary has as such (به نظر رسیدن: رسیدن)?"""
    last = OWN_SPLIT.split(head.strip())[-1]
    c = lookup._conn(code)
    return bool(c and c.execute("SELECT 1 FROM entry WHERE headword = ? AND pos = 'verb' LIMIT 1",
                                (last,)).fetchone())


def _sources_stamp(code):
    """What the entry lists hang on beyond the dictionaries: the switches of the written and the table heads ("" and
    "" while both are off)."""
    out = []
    try:
        import tableheads
        out.append(tableheads.stamp(code))
    except Exception:
        out.append("")
    out.append("g:%d" % len(_grammar_compounds(code)) if GRAMMAR_COMPOUNDS else "")
    return tuple(out)


# THE TRANSLATION GUARD: a translation-table head joins only in a read whose caller confirms each such unit against
# a translation of the sentence (core's guard, translation_guard=True); a bare read joins none, whatever
# tableheads.READ says, and is the same byte for byte as with the switch off
_GUARD = contextvars.ContextVar("glossunits_translation_guard", default=False)
# A Guard given as `translation_guard` lets the pair's written entries of several words join too (lib/written.py), less
# the heads in `refused`: those the caller found no translation of the sentence to say.  A plain True joins none of them.
# `readings`: {(word index, headword)} a word is read as, where a translation of the sentence decides between the
# readings of its spelling (other_readings, glossing._units_confirmed)
Guard = collections.namedtuple("Guard", "gloss refused readings", defaults=(frozenset(), frozenset()))


def _entries(code):
    """THE SEAM for every list of entries of several words: today the bilingual dictionary's (dict/<code>.db).
    Lane `dict`'s own-language dictionary adds its idioms and compound verbs here, keyed the same way."""
    L = languages.get_or_default(code)
    table = _GUARD.get()
    with _ENTRIES_LOCK:
        stamp = _sources_stamp(code)
        gloss = table.gloss if isinstance(table, Guard) else ""
        if gloss:
            import written
        key = (L.key,) + ((stamp[0] if table else ""),) + stamp[1:] + (
            (gloss, written.stamp_part(L.code, gloss)) if gloss else ())
        got = _ENTRIES.get(key)
        if got is None:
            got = _ENTRIES[key] = _Entries(code, table=bool(table and stamp[0]), written=gloss)
        return got


def _pack_compounds(code):
    """The compounds a pack of this language found standing in its sentences (lib/wordpack.py's `compound`), any
    pair: a set of headwords, empty where no pack is installed.  Read only."""
    L = languages.get_or_default(code)
    out = set()
    folder = os.path.join(ROOT, "corpus")
    try:
        names = os.listdir(folder)
    except OSError:
        return out
    for name in names:
        if not (name.startswith(L.key + "-") and name.endswith((".words.db", ".chunks.db"))):
            continue
        try:
            c = sqlite3.connect("file:%s?mode=ro" % os.path.join(folder, name), uri=True)
            try:
                out.update(r[0] for r in c.execute("SELECT DISTINCT key FROM compound"))
            finally:
                c.close()
        except sqlite3.Error:
            continue
    return out


_PACKS = {}


def _attested(head, packs, words, pieces, L):
    """A pack found the compound standing in its sentences: a help only where the compound's first word is the
    sentence's word as written (آشنا کردم: the pack's شنا کردن, the look-up's peel of آشنا, never beats آشنا کردن)."""
    if head not in packs or not pieces:
        return False
    first = lookup._fold(head.split(" ")[0], L).replace("\u200c", "")
    w = words[sorted(pieces)[0]]
    seen = {w["fold"].replace("\u200c", ""), lookup._fold(w["word"], L).replace("\u200c", "")}
    if any((x.upos or "") in ("VERB", "AUX") for x in w.get("_parse") or ()) or \
            any((h.get("pos") or "") == "verb" for h in (w.get("_hits") or ())[:1]):
        seen |= {lookup._fold(x, L).replace("\u200c", "") for x in w.get("lemmas") or ()}   # (gave up: give up)
    return first in seen


def pack_compounds(code):
    L = languages.get_or_default(code)
    if L.key not in _PACKS:
        _PACKS[L.key] = _pack_compounds(code)
    return _PACKS[L.key]


# ------------------------------------------------------------------------------------------ one word's look-up
_LOOKED = collections.OrderedDict()
_LOOKED_LOCK = threading.Lock()
_LOOKED_MAX = 20000


def _contraction(hit):
    """The dictionary's entry is a contraction of two words (n'ai: «contraction of ne + ai», s'est: «se + est»)."""
    sense = (hit.get("senses") or [""])[0]
    sense = sense if isinstance(sense, str) else str((sense or {}).get("definition") or sense)
    return (hit.get("pos") or "") == "contraction" or "contraction" in (hit.get("note") or "") or \
        bool(re.match(r"contraction of\b", sense))


# ------------------------------------------------------------------- the text's own vowels choose the form (Arabic)
_AR_VOWEL = re.compile("[\u064e-\u0652]")          # fatha, damma, kasra, shadda, sukun (never a tanwin alone)
_AR_MARK_VOWEL = {"\u064e": "a", "\u064f": "u", "\u0650": "i", "\u0652": "", "\u064b": None, "\u064c": None,
                  "\u064d": None, "\u0670": "a"}
_AR_TL = {"b": "ب", "t": "ت", "ṯ": "ث", "j": "ج", "ǧ": "ج", "g": "ج", "ḥ": "ح", "ḫ": "خ", "ḵ": "خ", "x": "خ",
          "d": "د", "ḏ": "ذ", "r": "ر", "z": "ز", "s": "س", "š": "ش", "ṣ": "ص", "ḍ": "ض", "ṭ": "ط", "ẓ": "ظ",
          "ʿ": "ع", "ʕ": "ع", "ġ": "غ", "ḡ": "غ", "f": "ف", "q": "ق", "k": "ك", "l": "ل", "m": "م", "n": "ن",
          "h": "ه", "w": "و", "y": "ي", "ʾ": "ء", "ʔ": "ء", "’": "ء", "p": "ب", "v": "ف"}
_AR_TL_VOWEL = {"a": "a", "ā": "a", "e": "i", "i": "i", "ī": "i", "ē": "i", "u": "u", "ū": "u", "o": "u", "ō": "u"}
_AR_SEATS = "أإؤئءآ"


def _ar_sound_tokens(translit):
    """A form's transliteration (tulqā) as its consonants, each with its doubling and the vowel after it."""
    import unicodedata
    t = unicodedata.normalize("NFC", (translit or "").casefold()).replace("-", "")
    out, k = [], 0
    if t[:1] in _AR_TL_VOWEL:
        out.append(("ء", False, _AR_TL_VOWEL[t[0]]))     # the opening vowel is its hamza's (أَنَمُّ: no unammi)
        k = 1
    while k < len(t):
        c = t[k]
        if c in _AR_TL:
            gem = k + 1 < len(t) and t[k + 1] == c
            k += 2 if gem else 1
            v = _AR_TL_VOWEL.get(t[k]) if k < len(t) else None
            out.append((_AR_TL[c], gem, v if v is not None else ""))
        else:
            k += 1
    return out


def _ar_text_tokens(word):
    """The word as written: each letter with its vowel mark ("" for a sukun, None unwritten) and its shadda."""
    out = []
    for c in word:
        if c in _AR_MARK_VOWEL or c == "\u0651":
            if out:
                letter, v, gem = out[-1]
                if c == "\u0651":
                    gem = True
                elif _AR_MARK_VOWEL[c] is not None:
                    v = _AR_MARK_VOWEL[c]
                out[-1] = (letter, v, gem)
        elif "\u0621" <= c <= "\u064a":
            out.append((c, None, False))
    return out


def _ar_vowel_fit(word, translit, strict=False):
    """How a form's sound agrees with the vowels the text writes on the word: (disagreements, agreements), or None
    where the two cannot be laid side by side. The last consonant's vowel is the case or the mood: not compared. A
    shadda written must be the form's doubling; `strict` (a sentence that writes its vowels writes its shaddas) also
    counts a doubling the word leaves unwritten, never on its last letter."""
    text, sound = _ar_text_tokens(word), _ar_sound_tokens(translit)
    if not sound:
        return None
    same = lambda a, b: a == b or (a in _AR_SEATS + "ا" and b == "ء") or (a == "ة" and b == "ت")
    for start in range(len(text)):
        pairs, i, j = [], start, 0
        while i < len(text) and j < len(sound):
            if same(text[i][0], sound[j][0]):
                pairs.append((text[i], sound[j]))
                i, j = i + 1, j + 1
            elif text[i][0] in "اويىآة" and pairs:
                i += 1              # a long vowel's letter
            else:
                break
        if j == len(sound) and pairs:
            break
    else:
        return None
    bad = good = 0
    for n, ((_, tv, tgem), (_, sgem, sv)) in enumerate(pairs):
        last = n == len(pairs) - 1
        if tgem != sgem and (tgem or (strict and not last)):
            bad += 1
        if not last and tv is not None:
            if tv == sv:
                good += 1
            else:
                bad += 1
    return bad, good


def _ar_by_vowels(word, got):
    """THE TEXT'S OWN VOWELS CHOOSE THE FORM (diag-b's S-ar-text-vowels): each form the spelling can be is laid
    against the vowels the text writes, by its sound (the dictionary's transliteration). Kept for the sentence to
    decide (`_ar_vowels_choose`), in two readings: lax (an unwritten shadda says nothing: a modern text writes a
    damma alone, يُغير for يُغيّر) and strict (a sentence that writes its vowels writes its shaddas: يُعرفَ is no
    يُعرّف). Each: the headwords that agree, in the look-up's order, those every row of which disagrees, and the
    passive where no listed form agrees and the verb opens on a damma with no kasra before its last letter."""
    hits = list(got.get("hits") or ())
    out = {}
    for mode in ("lax", "strict"):
        fits = [_ar_vowel_fit(word, h.get("translit") or "", mode == "strict") for h in hits]
        if not any(f is not None for f in fits):
            return got
        agree = [k for k, f in enumerate(fits) if f is not None and f[0] == 0 and f[1] > 0]
        agree.sort(key=lambda k: (-fits[k][1], k))
        heads = [hits[k].get("headword") for k in agree]
        refused = {h.get("headword") for h in hits} - {hits[k].get("headword") for k, f in enumerate(fits)
                                                        if f is None or f[0] == 0}
        voice = None
        if not agree and (hits[0].get("pos") or "") == "verb" and _ar_opens_on_damma(word):
            before_last = [v for _, v, _ in _ar_text_tokens(word)[:-1] if v is not None]
            if before_last[-1] != "i" or len(before_last) == 1:
                voice = "passive"
        out[mode] = {"agree": heads, "refused": refused, "voice": voice}
    return dict(got, vowels=out)


def _ar_vowelled_text(words):
    """A sentence that writes its vowels: a vowel inside at least a third of its Arabic words, or a shadda written
    and two words vowelled inside (لسنا على غارة نُغيِرُها، بل على نفوس نُغيِّرُها: its writer writes the doubling)."""
    ar = [w for w in words if re.search("[\u0621-\u064a]", w["word"])]
    inside = [w for w in ar if re.search("[\u064e-\u0652][\u0621-\u064a]", w["word"])]
    shadda = any("\u0651" in w["word"] for w in ar)
    return len(ar) >= 3 and (len(inside) * 3 >= len(ar) or (shadda and len(inside) >= 2))


def _ar_vowels_choose(w, strict):
    """After the lemma is chosen: a choice whose every row the text's vowels refuse gives way to the first form they
    agree with (تُلقَى is ألقى's tulqā, whatever the parse's تَلَقَّى); a choice they do not refuse stands (لِيناً:
    لين). Where they agree with no listed form, the text writes the passive (يُعرفَ, تُقهرَ)."""
    v = (w.get("_vowels") or {}).get("strict" if strict else "lax")
    if not v or w.get("_filed_under"):
        return
    ups = _ar_readings(w)
    verb_read = not ups or bool(ups & {"VERB", "AUX"})     # (a passive only where the parse reads a verb: مُسْتَنْبَطٌ
    if v["voice"] and not w.get("_voice") and verb_read:     # and حُبا open on a damma too)
        w["_voice"] = v["voice"]
    if v["agree"] and (w.get("lemmas") or [""])[0] in v["refused"]:
        if not strict and not w["_vowels"]["strict"]["agree"] and _ar_opens_on_damma(w["word"]) and verb_read:
            # (only a form whose doubling the text leaves out agrees: the choice stands, its passive written by the
            # opening damma; أُطلق is أطلق's ʔuṭliqa «was launched», no طلّق uṭalliqu «I divorce»)
            w["_voice"] = w.get("_voice") or "passive"
            return
        first = v["agree"][0]
        w["lemmas"] = [first] + [x for x in w.get("lemmas") or [] if x != first]
        h = next((h for h in w.get("_hits") or () if h.get("headword") == first), None)
        if h is not None:
            w["_hits"] = [h] + [x for x in w["_hits"] if x is not h]
            w["pos"] = h.get("pos") or w.get("pos")


def _ar_opens_on_damma(word):
    """The verb's first letter carries a damma (يُعرفَ, حُرقت; after an unmarked و ف ل س: وتُعيد), never the
    ending's vowel alone (يأكلُ)."""
    text = _ar_text_tokens(word)
    k = 1 if len(text) > 2 and text[0][0] in "وفلس" and text[0][1] is None else 0
    return len(text) > k + 1 and text[k][1] == "u"


def _looked_up(code, word, register):
    key = (code, word, register or "")
    with _LOOKED_LOCK:
        if key in _LOOKED:
            _LOOKED.move_to_end(key)
            return _LOOKED[key]
    # a variety (ar.egy) is looked up as the look-up does it for a page in it: its dictionary first, then the
    # standard language's (الجهاز is in the standard one only)
    V = languages.get_or_default(code)
    base, var = (V.code, V.variety) if getattr(V, "variety", None) else (code, None)
    full = (recipe(code).get("elisions") or {}).get(lookup._fold(word, V).replace("’", "'"))
    if full:
        # an elided word cut off its next (n', l', qu'): its full form's page (ne, le, que)
        got = dict(_looked_up(code, full, register))
        got["via"] = "elided (%s)" % full
        hits = list(got.get("hits") or ())
        # (its full word, never a name the same letters spell: C’ is ce, never the head CE «EC»)
        hits = [h for h in hits if (h.get("pos") or "") not in NAME_POS] or hits
        hits.sort(key=lambda h: (h.get("headword") or "") != full)
        got["hits"] = hits
        with _LOOKED_LOCK:
            _LOOKED[key] = got
        return got

    if V.code == "fa" and FA_MARKS.search(word or ""):
        # A PERSIAN WORD WITH ITS VOWELS WRITTEN (a book's reading help: بَر, زَنِ, بالایِ, کُلّی) is the word without
        # them: the dictionary keeps the marks on a verb's inflected forms only, so as written بَر met بردن's stem
        # «بَر» and never the preposition, and a final zir (the ezafe) was read as the spoken copula
        bare = FA_MARKS.sub("", word)
        got = _looked_up(code, bare, register)
        if got.get("hits"):
            got = dict(got, word=word)
            with _LOOKED_LOCK:
                _LOOKED[key] = got
            return got

    whole = None
    if not languages.get_or_default(code).spaced and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", word or ""):
        whole = [{"word": word}]        # a Latin word in an unspaced sentence is looked up whole (Tim: no T)

    def look(text):
        return lookup.look_up(base, text, pieces=whole, register=register, variety=var) if var else \
            lookup.look_up(code, text, pieces=whole, register=register)
    res = look(word) or {}
    if not any(w.get("hits") for w in res.get("words") or ()) and "\u0902" in word and \
            languages.get_or_default(code).code == "hi":
        # Hindi's anusvara where the dictionary writes the candrabindu (जाएंगे, पकाएं: जाएँगे, पकाएँ)
        alt = look(word.replace("\u0902", "\u0901")) or {}
        if any(w.get("hits") for w in alt.get("words") or ()):
            for w in alt["words"]:
                w["word"] = word
            res = alt
    if not any(w.get("hits") for w in res.get("words") or ()) and word.startswith("لل") and len(word) > 4 and \
            languages.get_or_default(code).code == "ar":
        # li- before the article, its alif dropped (للسياسة: ل + السياسة)
        alt = look("ال" + word[2:]) or {}
        if any(w.get("hits") for w in alt.get("words") or ()):
            for w in alt["words"]:
                w["word"] = word
                w["via"] = "li- with the article (لل) taken off" + (", then " + w["via"] if w.get("via") and
                                                                      w["via"] != "as written" else "")
            res = alt
    if languages.get_or_default(code).code == "fa":
        ws = [w for w in res.get("words") or () if w.get("hits")]
        spoken = ws and "written together" in (ws[0].get("via") or "") and \
            [lookup._fold(x, languages.get_or_default(code)) for x in
             ((ws[0]["hits"][0].get("spoken") or {}).get("parts") or ())]
        if spoken and word.endswith("ی") and len(word) > 3:
            # A WORD AND ITS EZAFE is no two words written together (بنای: بنا + ی, never به + نای)
            alt = look(word[:-1]) or {}
            got = next((w for w in alt.get("words") or () if w.get("hits") and
                        (w.get("via") or "as written") == "as written"), None)
            if got is not None:
                res = {"words": [dict(got, word=word, via="-ی (ezafe) taken off")]}
                ws = []
                spoken = None
        via0 = (ws[0].get("via") or "") if ws else ""
        steps = [x.strip() for x in re.sub(r"\(.*?\)", "", via0).replace("then", ",").split(",") if x.strip()]
        if ws and any(re.search(r"-\S+ (clitic )?taken off", x) and "negative" not in x and "be-" not in x
                      for x in steps) and all(
                (h.get("pos") or "") == "verb" and "present stem" in (h.get("note") or "") and
                not re.search(r"past|person|singular|plural|imperative", h.get("note") or "")
                for w in ws for h in w["hits"]):
            # A VERB'S BARE STEM GUESSED by taking an ending off is no word where the own dictionary has the word
            # whole (دایم: always, never دانستن's stem with -im off; گسترش, ندرت); a stem as written (کن) or with
            # only a prefix off (نباش, بفرما) stays the verb
            alt = _fa_spellings(code, word, look, {}, whole=True)
            if alt.get("words"):
                res, ws = alt, []
        if not ws and not any(w.get("hits") for w in res.get("words") or ()):
            res = _fa_spellings(code, word, look, res)
        elif len(ws) == 1 and "taken off" in (ws[0].get("via") or "") and \
                len(lookup._fold(ws[0]["hits"][0].get("headword") or "", languages.get_or_default(code))) <= 2:
            # an ending taken off to leave a stem of two letters (جرئت: جر + ات) is a guess a whole word in another
            # spelling beats (جرأت)
            alt = _fa_spellings(code, word, look, {}, whole=True)
            res = alt if alt.get("words") else res
    if not any(w.get("hits") for w in res.get("words") or ()) and word[:1] != word[:1].lower():
        low = word[:1].lower() + word[1:]
        if languages.get_or_default(code).code == "tr":
            low = word[:1].replace("I", "ı").replace("İ", "i").lower() + word[1:]
        res = look(low) or res
        word = low if res.get("words") else word
    got = None
    for w in res.get("words") or ():
        if lookup._bare(w.get("word") or "", languages.get_or_default(code)) == word:
            got = w
            break
    if got is None and res.get("words"):
        got = res["words"][0]
    got = got or {"word": word, "hits": [], "via": "", "kind": ""}
    if languages.get_or_default(code).code == "fa" and not got.get("hits") and word.count("\u200c") == 1:
        # A PARTICIPLE AND A PERFECT'S ENDING WRITTEN APART that the dictionary does not list (اومده‌ن, گفته‌ن): the
        # participle's verb
        left, right = word.split("\u200c")
        if lookup._fold(right, V) in ("ام", "م", "ای", "است", "ایم", "یم", "اید", "ید", "ین", "اند", "ن") and \
                lookup._fold(left, V).endswith("ه"):
            part = _looked_up(code, left, register)
            hv = [h for h in part.get("hits") or () if (h.get("pos") or "") == "verb" and
                  "participle" in (h.get("note") or "")]
            if hv:
                got = dict(part, word=word, hits=hv, via="a participle and the perfect's -%s" % lookup._fold(right, V))
    if languages.get_or_default(code).code == "fa" and (not got.get("hits") or (
            "written together" in (got.get("via") or "") and
            lookup._fold(((got["hits"][0].get("spoken") or {}).get("parts") or [""])[0], V) in
            {p for p, _k in FA_PREFIXES})):
        # (a prefix the spoken pass took for a word of its own, هم + گروهها + تون: the composed word first)
        got = _fa_prefixed(code, word, register) or got
    if languages.get_or_default(code).code == "fa" and "\u200c" in word and got.get("hits") and \
            any((h.get("pos") or "") == "verb" for h in got["hits"]):
        # A VERB WRITTEN WITH A JOINER that the dictionary lists under one verb, and without it under more (می‌کنم:
        # کردن; میکنم: کردن and کندن, «I dig»): the other verbs' readings after its own, so an entry of theirs can
        # match (گودال کندن); the first reading stays
        flat = _looked_up(code, word.replace("\u200c", ""), register)
        have = {h.get("headword") for h in got["hits"]}
        more = [h for h in flat.get("hits") or () if (h.get("pos") or "") == "verb" and h.get("headword") not in have
                and " " not in (h.get("headword") or "")
                and (flat.get("via") or "as written") == "as written"]
        if more:
            got = dict(got, hits=list(got["hits"]) + more)
    if languages.get_or_default(code).code == "fa" and len(got.get("hits") or ()) > 1:
        # ONE VERB'S PAST BEFORE ANOTHER'S PRESENT SUBJUNCTIVE OF THE SAME SPELLING (برد: بردن's «he carried», never
        # رفتن's «that he go», written برود; بافتم: بافتن, not افتادن): the subjunctive reading is dropped, with the
        # compounds it would join (بالا برد is no بالا رفتن)
        verb = lambda h: (h.get("pos") or "") == "verb"
        note = lambda h: h.get("note") or ""
        pasts = {h.get("headword") for h in got["hits"] if verb(h) and "past" in note(h) and
                 "subjunctive" not in note(h)}
        if pasts:
            keep = [h for h in got["hits"] if not (verb(h) and h.get("headword") not in pasts and
                                                   "subjunctive" in note(h) and "past" not in note(h) and
                                                   "indicative" not in note(h) and "imperative" not in note(h))]
            if keep and len(keep) < len(got["hits"]):
                got = dict(got, hits=keep)
    if V.code == "ar" and _AR_VOWEL.search(word or "") and got.get("hits"):
        got = _ar_by_vowels(word, got)
    with _LOOKED_LOCK:
        _LOOKED[key] = got
        while len(_LOOKED) > _LOOKED_MAX:
            _LOOKED.popitem(last=False)
    return got


# ------------------------------------------------------------------------------------------ the parse
def _analysis(code, sentence, analysis):
    """The parse, or None: `analysis` False asks nothing; an analyzer.Result is used as given; else the installed
    analyzer is asked, with syntax, and any refusal is None."""
    if analysis is False or analysis is None:
        return None
    if analysis is not True and analysis != "auto":
        return analysis if getattr(analysis, "ok", False) else None
    try:
        import analyzer
        if not analyzer.available(code):
            return None
        res = analyzer.analyze(code, sentence, syntax=True)
    except Exception:            # the parse is a help, never a fault
        return None
    return res if res.ok else None


def _attach(words, res):
    """Each word's parsed words (the syntax backend's where there is one), by span; and an id -> (word index,
    Word) map.  A word the analyzer cut differently keeps what overlaps it."""
    by_id = {}
    for w in words:
        w["_parse"] = []
        w["_token"] = None
    if res is None:
        return by_id
    toks = list(res.tokens)
    for w in words:
        a, b = w["at"], w["at"] + w["len"]
        for t in toks:
            if t.start < b and t.end > a:
                if w["_token"] is None:
                    w["_token"] = t
                for pw in t.parsed():
                    w["_parse"].append(pw)
                    by_id[pw.id] = (w["i"], pw)
    return by_id


def _parse_lemmas(code, w):
    """Lemmas the parse gives a word, in the dictionary's spelling (a Persian verb's رفت#رو is رفتن)."""
    out = []
    import lookupassist
    t = w.get("_token")
    if t is not None:
        for lem in t.lemmas():
            out.extend(lookupassist._forms(code, lem))
    for pw in w.get("_parse") or ():
        if pw.lemma:
            out.extend(lookupassist._forms(code, pw.lemma))
    if code == "fa":
        # THE PARSE'S کردن FOR A FORM OF شدن (شد, شده, شود as the copula: its lemma کرد#کن), and the other way: the
        # look-up's own light verb wins, so خاموش شد is never خاموش کردن
        heads = {(h.get("headword") or "") for h in w.get("_hits") or ()}
        for mine, other in (("شدن", "کردن"), ("کردن", "شدن")):
            if mine in heads and other not in heads:
                out = [x for x in out if x != other]
    return list(dict.fromkeys(x for x in out if x))


def _links(pieces, words, by_id):
    """How the parse links a unit's pieces: (linked, the relations between them).  Linked where the pieces' parsed
    words, joined by the arcs that run between two of them, are one tree."""
    ids = {}
    for p in pieces:
        for pw in words[p]["_parse"]:
            ids[pw.id] = p
    if not ids:
        return None, []
    parent = {p: p for p in pieces}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    rels = []
    for pid, p in ids.items():
        pw = by_id[pid][1]
        if pw.head in ids and ids[pw.head] != p:
            a, b = find(p), find(ids[pw.head])
            if a != b:
                parent[a] = b
            rels.append(pw.relation or "")
    roots = {find(p) for p in pieces}
    return len(roots) == 1, rels


# ------------------------------------------------------------------------------------------ reading
_DASHES = "\u2014\u2013\u2015"     # the em dash, the en dash, the horizontal bar


def _dash_cut(code, spans, L):
    """A DIALOGUE DASH WRITTEN ONTO THE WORDS joins nothing: «कहा—मेरा» is two words, and so is «पूछा-कैसे», a
    hyphen standing for the dash.  A dash is always cut; a hyphen where the next piece opens with a capital or a
    quote (said-"Come"), or where the dictionary has neither the whole (जान-बूझकर as जानबूझकर) nor the joined
    spelling but has each piece."""
    out = []
    for w, at, n in spans:
        parts = [p for p in re.split("([%s]+)" % _DASHES, w)]
        if len(parts) > 1:
            k = at
            for p in parts:
                if p and not re.fullmatch("[%s]+" % _DASHES, p):
                    b = lookup._bare(p, L)
                    if b:
                        out.append((b, k + p.find(b), len(b)))
                k += len(p)
            continue
        if "-" in w.strip("-") and w.count("-") == 1:
            a, b = w.split("-")
            if b[:1].isupper() or b[:1] in "\"'«“‘" or (
                    L.script == "devanagari" and not (_looked_up(code, w, None).get("hits"))
                    and _looked_up(code, a, None).get("hits") and _looked_up(code, b, None).get("hits")):
                bb = lookup._bare(b, L)
                out.append((a, at, len(a)))
                if bb:
                    out.append((bb, at + len(a) + 1 + b.find(bb), len(bb)))
                continue
        out.append((w, at, n))
    return out


def _words_of(code, sentence, names=None):
    L = languages.get_or_default(code)
    latin = [x for x in names or () if re.fullmatch(r"[A-Za-zÀ-ÿ'’\-]+", x or "")] if code in ("fa", "ar", "ur", "ps") \
        else []
    out = []
    spans = lookup._spans(sentence, L)
    if not L.spaced:
        # AN UNSPACED LANGUAGE (Japanese, Chinese): each run between punctuation cut into words as the look-up cuts
        # it, by the dictionary (彼 は ラジオ を 聴く の が 好きだ), each word at its own place
        c = lookup._conn(code)
        spans = []
        for m in re.finditer(r"[A-Za-z0-9][A-Za-z0-9'’\-]*|[^\W\dA-Za-z_]+", sentence):
            at = m.start()
            if m.group()[:1].isascii():
                spans.append((m.group(), at, len(m.group())))   # Latin letters and figures: one word (Tim, 250)
                continue
            for piece in _cut_unspaced(c, m.group(), L) if c else [m.group()]:
                k = sentence.find(piece, at)
                if k < 0:
                    continue
                spans.append((piece, k, len(piece)))
                at = k + len(piece)
    if code == "ja":
        # THE POLITE COPULA cut as で + す…: です, でした, でしょう are one word, and か after it the question
        # (本ですか: 本 です か, no で «at» + すか)
        cut, k = [], 0
        while k < len(spans):
            w, at, n = spans[k]
            nxt = spans[k + 1] if k + 1 < len(spans) else None
            m = re.match(r"(す|した|しょう)(か|ね|よ)?$", nxt[0]) if w == "で" and nxt and nxt[1] == at + n else None
            if m:
                cop = "で" + m.group(1)
                cut.append((cop, at, len(cop)))
                if m.group(2):
                    cut.append((m.group(2), at + len(cop), 1))
                k += 2
                continue
            cut.append((w, at, n))
            k += 1
        spans = cut
    eli = recipe(code).get("elisions") or {}
    if eli:
        # AN ELIDED WORD written onto the next (n'ai, s'est, l'homme, qu'il, dell'anno) is a word of its own: cut at
        # its apostrophe, the longest elision first (jusqu' before qu'), where something follows
        cut = []
        for w, at, n in spans:
            low = lookup._fold(w, L).replace("’", "'")
            pre = next((e for e in sorted(eli, key=len, reverse=True)
                        if low.startswith(e) and len(low) > len(e) and low[len(e)].isalpha()), None)
            whole = _looked_up(code, low, None)
            hits = [h for h in whole.get("hits") or () if "taken off" not in (whole.get("via") or "taken off")]
            own = [h for h in hits if lookup._fold(h.get("headword") or "", L).replace("’", "'") == low]
            if pre and not any(low.startswith(k) for k in recipe(code).get("elisions_kept") or ()) and (not any(
                    (h.get("pos") or "") == "verb" for h in hits) or any(_contraction(h) for h in hits)) and not (
                    own and not any(_contraction(h) for h in own) and "-" in low):
                # (a whole the dictionary lists as a verb's form stays one: c'era, c’è are esserci; m'ero, v'era are
                # cut; so does a word of hyphens the dictionary has as its own headword: c’est-à-dire; one the dictionary calls a contraction is cut whatever its part of speech: n'ai «contraction of
                # ne + ai», s'est «se + est»)
                cut.append((w[:len(pre)], at, len(pre)))
                cut.append((w[len(pre):], at + len(pre), n - len(pre)))
            else:
                cut.append((w, at, n))
        spans = cut
    if L.spaced:
        spans = _dash_cut(code, spans, L)
    as_word = {}
    if L.code == "fa":
        cut = []
        for w, at, n in spans:
            pieces = [(w, 0)] if any(_heard(lookup._fold(w, L), n) for n in latin) else _fa_glued(code, w, L)
            for piece, k in pieces:     # (a name the translation gives is no two words: هرمیون)
                cut.append((piece, at + k, len(piece)))
                if lookup._fold(piece, L) == "ب" and len(pieces) > 1 and k == 0:
                    as_word[at] = "به"  # (بپایش: به, never the letter)
        spans = cut
    for i, (w, at, n) in enumerate(spans):        # (a sentence of any length, whole: the cost is linear, ~1.3 s a
                                                  # thousand Persian words on the dictionary alone)
        # (a curly apostrophe, as books are typeset, is the closed lists' and the dictionary's straight one: don’t,
        # the man’s, c’era)
        f = lookup._fold(w, L).replace("’", "'")
        out.append({"i": i, "at": at, "len": n, "word": w, "fold": f})
        if at in as_word and f == "ب":
            out[-1].update(fold=as_word[at], _as=as_word[at])
    return out


FA_LIGHT_GLUED = ("شدن", "کردن", "بودن")
# THE PRODUCTIVE PREFIXES that make an adjective of a noun (پرمعنی, بی‌مقصد, کم‌حرف, هم‌سن), each with the key of
# its name (lib/glossendings.py NAMES): پر full of, بی without, کم little, هم same (fellow)
FA_PREFIXES = (("پر", "full of"), ("بی", "without"), ("کم", "little"), ("هم", "same"))


def _fa_prefixed(code, word, register):
    """A WORD NO SOURCE KNOWS, A PRODUCTIVE PREFIX AND A NOUN THE DICTIONARY HAS (پرمعنی: پر + معنی; with its own
    endings, بی‌نورش, پرمعنای; two nouns joined by و, کم‌سن‌وسال‌ترین): the noun's hit, marked `composed` with the
    prefix, so its name says «full of meaning»; the word is composed, never an entry of its own.  None where it is
    no such word."""
    L = languages.get_or_default(code)
    mark = lambda ch: "\u064b" <= ch <= "\u0652" or ch in "\u0670\u0654"
    plain = "".join(ch for ch in word if not mark(ch))
    for pre, key in FA_PREFIXES:
        if not plain.startswith(pre):
            continue
        rest = plain[len(pre):].lstrip("\u200c")
        if len(rest.replace("\u200c", "")) < 2:
            continue
        first = plain.split("\u200c")[0]
        if "\u200c" in plain and first != pre:
            continue            # the joiner after a longer first word: همه‌جا is همه + جا, never هم + هجا
        if pre == "بی" and plain.startswith("بیا"):
            continue            # بیا, come (بیابریم: بیا بریم, come let's go), never بی + a noun in ا
        # the noun with its endings as the look-up peels them, a degree on the composed adjective first
        degree = next((d for d in ("ترین", "تر") if rest.endswith(d) and len(rest) > len(d) + 1), "")
        stem = rest[:len(rest) - len(degree)].rstrip("\u200c") if degree else rest
        # (two nouns joined by و with a joiner beside it, سن‌وسال, only where the whole is no noun: گروه‌هاتون is گروه)
        pair = re.fullmatch(r"([^\u200c\s]{2,})(?:\u200cو\u200c?|و\u200c)([^\u200c\s]{2,})", stem)
        tries = [(stem, None)] + ([(pair.group(1), pair)] if pair else [])
        for t, pair in tries:
            got = _looked_up(code, t, register)
            hits = got.get("hits") or []
            via = got.get("via") or "as written"
            if not hits or (hits[0].get("pos") or "") != "noun" or "written together" in via:
                continue
            if pair and not any((h.get("pos") or "") == "noun" for h in _looked_up(code, pair.group(2),
                                                                                    register).get("hits") or ()):
                continue
            noun = [h for h in hits if (h.get("pos") or "") == "noun"][:1]
            h = dict(noun[0], composed={"prefix": pre, "key": key, "rest": t, "degree": degree,
                                        "and": pair.group(2) if pair else ""})
            return {"word": word, "hits": [h], "via": "composed: %s + %s" % (pre, stem), "kind": "composed"}
    return None


def _fa_light_glued(code, w, L):
    """A NOUN OR AN ADJECTIVE AND A FORM OF شدن / کردن / بودن WRITTEN WITHOUT A SPACE (کندشده: کند + شده), where no
    source knows the word: read as the two words, as with a half-space.  The left part is a headword of the
    dictionary as written (a noun or an adjective), the right a form of one of the three verbs the dictionary lists;
    the longest right part first.  -> [(piece, offset)] or []."""
    c = lookup._conn(code)
    if c is None:
        return []
    mark = lambda ch: "\u064b" <= ch <= "\u0652" or ch in "\u0670\u0654"
    bare = lookup._fold("".join(ch for ch in w if not mark(ch)), L)
    if len(bare) < 5 or len(bare) != sum(1 for ch in w if not mark(ch)):
        return []
    for n in range(len(bare) - 2, 1, -1):
        left, right = bare[:n], bare[n:]
        if len(right) < 3 or len(left) < 2:
            continue
        # (a past or a participle only: کو, شو, کنی are other words' endings too: دراکو, واقعیشو, قبرکنی)
        if not c.execute("SELECT 1 FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? AND e.headword IN "
                         "(%s) AND (f.note LIKE '%%past%%' OR f.note LIKE '%%participle%%') LIMIT 1"
                         % ",".join("?" * len(FA_LIGHT_GLUED)), (right,) + FA_LIGHT_GLUED).fetchone():
            continue
        if not c.execute("SELECT 1 FROM entry WHERE headword = ? AND pos IN ('noun', 'adj') LIMIT 1",
                         (left,)).fetchone():
            continue
        # the pieces at their places in the word as written (its vowel marks kept on each)
        k, seen = 0, 0
        while k < len(w) and seen < n:
            if not mark(w[k]):
                seen += 1
            k += 1
        while k < len(w) and mark(w[k]):
            k += 1          # a mark on the left part's last letter stays with it
        return [(w[:k], 0), (w[k:], k)] if w[k:] else []
    return []


FA_MARKS = re.compile("[\u064b-\u0652\u0670]")     # the vowel marks, tanwin, tashdid and sukun a Persian book writes
FA_GLUED_PREPS = ("به", "در", "بر", "از", "ب")
FA_FUTURE_PREVERBS = ("بر", "باز", "در", "فرو", "فرا", "وا")     # a verb's own first part, before its future's خواهم
FA_NUMBERS = set("""یک دو سه چهار پنج شش هفت هشت نه ده یازده دوازده سیزده چهارده پانزده شانزده هفده هجده نوزده بیست سی
چهل پنجاه شصت هفتاد هشتاد نود صد دویست سیصد چهارصد پانصد ششصد هفتصد هشتصد نهصد هزار میلیون میلیارد""".split())      # (ب: به as older books write it onto its noun, بپایش)


def _fa_prep_glued(code, w, L, got):
    """A PREPOSITION OR و WRITTEN ONTO A WORD (به‌حلق, بپایش, دربر, هزارو) that no source knows whole: the two words,
    where the rest is a word the dictionary has (a noun, an adjective, a pronoun or a number, its endings allowed:
    به‌دنیای, به‌چوبۀ), never a verb (بردار, بخورم are a verb's own).  Only a token with no hit, or one the spoken
    pass reads only as words written together, is cut.  -> [(piece, offset)] or []."""
    hits = got.get("hits") or []
    via = got.get("via") or ""
    if hits and not ("written together" in via or "object marker" in via):
        return []
    mark = lambda ch: "\u064b" <= ch <= "\u0652" or ch in "\u0670\u0654\u200c"
    letters = [(k, ch) for k, ch in enumerate(w) if not mark(ch)]
    bare = lookup._fold("".join(ch for _k, ch in letters), L)
    if len(bare) != len(letters):
        return []
    # never a word a dictionary has, its ezafe or ending off (درباره‌ی: درباره; بنای: بنا)
    c = lookup._conn(code)
    stems = {bare, bare[:-1] if bare.endswith(("ی", "ۀ")) else bare, bare[:-2] if bare.endswith("هی") else bare,
             bare[:-1] + "ه" if bare.endswith("ۀ") else bare}
    if any(lookup._fold(h.get("headword") or "", L).replace("\u200c", "") in stems and
           (h.get("pos") or "") not in ("prep", "conj") for h in hits):
        return []
    for x in stems:
        if c is not None and c.execute("SELECT 1 FROM entry WHERE replace(headword, char(8204), '') = ? LIMIT 1",
                                       (x,)).fetchone():
            return []
        try:
            import owndict
            if owndict.entries(code, x, via_forms=False):
                return []
        except Exception:
            pass

    def nominal(x, p):
        g = _looked_up(code, x, None)
        if "written together" in (g.get("via") or ""):
            return False
        hs = g.get("hits") or []
        if not hs:
            return False
        fx = lookup._fold(x, L)
        if p == "ب" and fx.endswith(("م", "ی", "د", "ن")) and any(
                (h.get("pos") or "") == "verb" and "present stem" in (h.get("note") or "") for h in hs):
            return False        # بگریزم is گریختن's subjunctive, never به + گریزم (بپایش is به پایش)
        verb = lambda v: c is not None and c.execute(
            "SELECT 1 FROM entry WHERE headword = ? AND pos = 'verb' LIMIT 1", (v,)).fetchone()
        if c is not None and c.execute("SELECT 1 FROM form WHERE form = ? AND note LIKE '%participle%' LIMIT 1",
                                       (fx,)).fetchone() or fx.endswith("ه") and verb(fx[:-1] + "ن"):
            return False        # (a participle after بر / در is a compound verb's: برافروخته, افروختن)
        if p == "ب" and any(fx.endswith(e) and verb(fx[:-len(e)] + "دن") for e in ("م", "ی", "د", "یم", "ید", "ند")):
            return False        # (بچکانم: چکاندن's subjunctive)
        pos = hs[0].get("pos") or ""
        joiner = "\u200c" in w[:at(len(p)) + 1]
        if not joiner and p != "ب" and len(lookup._fold(hs[0].get("headword") or "", L)) < 3:
            return False        # (دریل‌ها, درچه: a short word after در with no joiner is the one word's end)
        return pos in ("noun", "adj", "pron", "num", "propn") or (
            p != "ب" and (pos in ("prep", "adv") or fx in ("این", "آن", "اینها", "آنها", "همه", "همین", "همان")))

    def at(n):              # the offset in w after its first n letters (and a joiner after them)
        k = letters[n][0] if n < len(letters) else len(w)
        return k

    cut = next((len(p) for p in FA_FUTURE_PREVERBS if re.fullmatch(p + "ن?خواه(م|ی|د|یم|ید|ند)", bare)), None)
    for p in sorted(FA_GLUED_PREPS, key=len, reverse=True) if cut is None else ():      # (برخواهم گشت: بر + خواهم)
        if bare.startswith(p):
            rest = w[at(len(p)):].lstrip("\u200c")
            if len(bare) - len(p) >= (3 if p == "ب" else 2) and nominal(rest, p):
                cut = len(p)
                break
    if cut is None and bare.endswith("و") and len(bare) >= 4 and "\u200c" not in w:
        head = bare[:-1]
        g = _looked_up(code, head, None)
        if head in FA_NUMBERS:
            cut = len(bare) - 1      # هزارو یک: هزار و یک
    if cut is None:
        return []
    k = at(cut)
    left = w[:k].rstrip("\u200c")
    right_at = k
    while right_at < len(w) and w[right_at] == "\u200c":
        right_at += 1
    return [(left, 0), (w[right_at:], right_at)] if w[right_at:] and left else []


def _fa_glued(code, w, L):
    """WORDS WRITTEN TOGETHER that no dictionary has whole (ازمیان, کرم‌خورده): each piece a word of its own, where
    the look-up found the word only as the pieces the spoken pass names and neither dictionary spells them as one;
    two short grammar words (اینکه) stay one.  -> [(piece, offset in w)], [(w, 0)] where it stays whole."""
    got = _looked_up(code, w, None)
    hits = got.get("hits") or []
    if not hits and "\u200c" not in w:
        light = _fa_light_glued(code, w, L)
        if light:
            return light
    prep = _fa_prep_glued(code, w, L, got)
    if prep:
        return prep
    if "written together" not in (got.get("via") or "") or not hits:
        return [(w, 0)]
    parts = [lookup._fold(p, L) for p in (hits[0].get("spoken") or {}).get("parts") or []]
    flat = lookup._fold(w, L).replace("\u200c", "")
    if len(parts) != 2 or min(len(p) for p in parts) < 2 or "".join(p.replace("\u200c", "") for p in parts) != flat or \
            all((h.get("pos") or "") in ("det", "pron", "conj", "prep", "particle", "adv", "num") for h in hits):
        return [(w, 0)]
    c = lookup._conn(code)
    for joined in (" ".join(parts), "".join(parts), "\u200c".join(parts)):
        if c is not None and c.execute("SELECT 1 FROM entry WHERE headword = ? LIMIT 1", (joined,)).fetchone():
            return [(w, 0)]
        try:
            import owndict
            if owndict.entries(code, joined, via_forms=False):
                return [(w, 0)]
        except Exception:
            pass
    out, k = [], 0
    for p in parts:
        start = k
        left = len(p.replace("\u200c", ""))
        while k < len(w) and left:
            if w[k] != "\u200c":
                left -= 1
            k += 1
        out.append((w[start:k], start))
        while k < len(w) and w[k] == "\u200c":
            k += 1
    return out if all(x for x, _k in out) and k == len(w) else [(w, 0)]


JA_PARTICLES = "はがをにでとものへや"


def _is_kana(ch):
    return "\u3040" <= ch <= "\u309f"


def _cut_unspaced(c, run, L):
    """The look-up's cut of a run, mended where it takes a particle with the first kana of the next word (車に鍵|はか|
    かって: the particle は, then かかって...): a piece of kana that begins with a particle, after a word that does not
    end in kana, is cut again from the particle on when the word after the particle then reaches further."""
    pieces = lookup._segment(c, run, L, cutter=True)
    if L.code != "ja":
        return pieces
    out, at = [], 0
    while pieces:
        p = pieces.pop(0)
        if out and len(p) >= 2 and p[0] in JA_PARTICLES and all(_is_kana(x) for x in p) and \
                not _is_kana(out[-1][-1]):
            again = lookup._segment(c, run[at + 1:], L, cutter=True)
            if again and len(again[0]) > len(p) - 1:
                out.append(p[0])
                at += 1
                pieces = again
                continue
        out.append(p)
        at += len(p)
    return out


FA_ENDS = ("هایی", "های", "ها", "ترین", "تر", "ای", "یی", "ی", "مان", "تان", "شان", "ام", "ات", "اش", "م", "ت", "ش")


def _fa_variants(word):
    """The spellings the dictionaries may write a Persian word in: ئی as یی (دلجوئی: دلجویی), ئ as أ (جرئت: جرأت)
    or ی, به written on where the text writes it apart (به‌کلی: بکلی)."""
    out = []
    for v in (word.replace("ئی", "یی"), word.replace("ئ", "أ"), word.replace("ئ", "ی")):
        out.append(v)
    for sep in ("\u200c", " "):
        if word.startswith("به" + sep) and len(word) > 4:
            out.append("ب" + word[3:])
    return [v for v in dict.fromkeys(out) if v != word]


def _own_whole(code, word, res, token=None):
    """A WORD THE BILINGUAL DICTIONARY LACKS, THE LANGUAGE'S OWN HAS (Kuşpalazı: difteri): its entry, or the one it
    is a written form of, as the word's hit, so it is a word with its own-language definition and no name; a name
    there stays out (Ankara).  `res` as it was where no own dictionary is installed or none has the word.  `token`:
    the word's Token in its sentence's analysis (w["_token"]), so the lookup reads it as the sentence does."""
    try:
        import owndict
        if not owndict.available(code):
            return res
        es = [e for e in owndict.entries(code, word, token=token)
              if not re.search(r"name|proper|propn", (e.get("pos") or "").lower())]
    except Exception:           # a broken own dictionary is "not installed"
        return res
    if not es:
        return res
    e = es[0]
    hit = {"headword": e["headword"], "pos": e.get("pos") or "", "entry": ("own", e["id"]), "note": "", "own": True}
    return {"words": [{"word": word, "hits": [hit], "kind": "own", "via": "the language's own dictionary" + (
        " (a form of %s)" % e.get("of") if e.get("via") == "form" and e.get("of") else "")}]}


# ------------------------------------------------------------------------------------------ forms no dictionary lists
def _listed(code, word, register, pos):
    """The entries `word` is itself (no ending guessed) in the bilingual dictionary, else the language's own, of one
    of the parts of speech `pos` (all where empty): [hit]."""
    pos = tuple(p.lower() for p in pos or ())
    ok = lambda p: not pos or (p or "").lower() in pos
    L = languages.get_or_default(code)
    got = _looked_up(code, word, register)
    hs = [h for h in got.get("hits") or () if ok(h.get("pos")) and "taken off" not in (got.get("via") or "")
          and lookup._fold(h.get("headword") or "", L) == lookup._fold(word, L)]
    if hs:
        return hs
    try:
        import owndict
        if not owndict.available(code):
            return []
        es = [e for e in owndict.entries(code, word, via_forms=False) if ok(e.get("pos"))]
    except Exception:           # a broken own dictionary is "not installed"
        return []
    return [{"headword": e["headword"], "pos": e.get("pos") or "", "entry": ("own", e["id"]), "note": "",
             "own": True} for e in es[:1]]


def _unlisted(code, word, register, upos=()):
    """A WORD NO DICTIONARY LISTS, READ AS A FORM OF ONE THAT IS LISTED, by the language's data ("unlisted" in
    lib/lang/<code>.lookup.json; a language whose file says nothing gets nothing):
      "endings":   [{"suffix", "base", "pos", "note"}]: a gender or number ending on a base listed only as itself
                   (Spanish hospiciana: hospiciano, an adjective the own dictionary has);
      "separable": {"prefixes": [...], "pos": [...]}: a prefix written onto a listed verb (herüberjazzen: jazzen);
      "compound":  {"links": [...], "first_add": [...], "head_pos": [...], "min": n, "head_case": "title"}: the
                   word as two listed words, the last the head (Hinhaltezug: hinhalten + Zug), a linking element
                   between (Tag-es-zeit) and the first a verb's stem where `first_add` puts its ending back.
    -> {"hits", "via"} or None.  Tried in that order, each only once the ones before found nothing.  `upos`, the
    parse's parts of speech for the word where there is a parse: an ending or a compound is read only on a word it
    calls a noun or an adjective (Catalan redreça is redreçar's, never a redreç), an ending only on an adjective (a
    feminine noun is mostly a noun of its own: saca, perola, jaça, censa, measured), a prefix only on a verb."""
    spec = (lookup.rules(code).get("unlisted") or {}) if word else {}
    if not spec:
        return None
    upos = set(upos or ())
    nominal = not upos or bool(upos & {"NOUN", "ADJ", "PROPN"})
    verbal = not upos or bool(upos & {"VERB", "AUX", "ADJ"})       # (a participle: ausgewetzt)
    low = word[:1].lower() + word[1:]
    for r in (spec.get("endings") or ()) if nominal and not upos & {"PROPN", "NOUN"} else ():
        suf = r["suffix"]
        if low.endswith(suf) and len(low) - len(suf) >= 3:
            base = low[:len(low) - len(suf)] + r.get("base", "")
            hs = _listed(code, base, register, r.get("pos"))
            if hs:
                return {"hits": [dict(h, note=r.get("note") or "") for h in hs],
                        "via": "%s of %s (%s)" % (r.get("note") or "a form", base, "no dictionary lists the form")}
    sep = spec.get("separable") or {}
    for pre in sorted(sep.get("prefixes") or (), key=len, reverse=True) if verbal else ():
        if low.startswith(pre) and len(low) - len(pre) >= 3:
            rest = low[len(pre):]
            hs = [h for h in (_looked_up(code, rest, register).get("hits") or ())
                  if (h.get("pos") or "").lower() in tuple(sep.get("pos") or ("verb",))] or \
                _listed(code, rest, register, sep.get("pos") or ("verb",))
            if hs:
                return {"hits": [dict(h, prefix=pre) for h in hs[:MAX_HITS]],
                        "via": "the separable prefix %s- on %s" % (pre, hs[0].get("headword") or rest)}
    comp = spec.get("compound") or {}
    if comp and nominal:
        m = int(comp.get("min") or 3)
        for k in range(m, len(low) - m + 1):              # the longest head first
            head = low[k:]
            head = head[:1].upper() + head[1:] if comp.get("head_case") == "title" else head
            hh = _listed(code, head, register, comp.get("head_pos"))
            if not hh:
                continue
            first = low[:k]
            for link in sorted(set([""] + list(comp.get("links") or ())), key=len):
                if link and not first.endswith(link):
                    continue
                stem = first[:len(first) - len(link)] if link else first
                if len(stem) < m:
                    continue
                for add in [""] + list(comp.get("first_add") or ()):
                    title = stem[:1].upper() + stem[1:] + add
                    # (where nouns are written with a capital, a noun first: Guts- is Gut's, the estate, not gut)
                    for cand in dict.fromkeys((title, stem + add) if comp.get("head_case") == "title" and not add
                                              else (stem + add, title)):
                        fh = [h for h in _listed(code, cand, register, ("verb",) if add else ())
                              if not (h.get("headword") or "").isupper()]     # (an abbreviation is no part: KRA;
                        #  an ending put back makes a verb's stem a verb, never a noun: Kra-n is no Kran)
                        if fh:
                            return {"hits": [dict(h, compound=[fh[0].get("headword") or cand, h.get("headword")])
                                             for h in hh[:MAX_HITS]],
                                    "via": "a compound: %s + %s" % (fh[0].get("headword") or cand,
                                                                    hh[0].get("headword") or head)}
    return None


def _fa_spellings(code, word, look, res, whole=False):
    """A PERSIAN WORD NOTHING READS AS WRITTEN: the dictionary's spelling of it (_fa_variants), else the language's
    own dictionary (lane dict's lib/owndict.py), the word or a variant with its endings taken off (گودیهای: گودی,
    the plural).  -> the look-up's answer, or `res` as it was."""
    for v in _fa_variants(word):
        alt = look(v) or {}
        got = next((w for w in alt.get("words") or () if w.get("hits")), None)
        if got is not None and "taken off" not in (got.get("via") or "") and "spoken" not in (got.get("via") or ""):
            # (the spelling as an entry or a form of one, not a guess of the endings or of speech on it)
            return {"words": [dict(got, word=word, via="spelled %s" % v + (
                ", then " + got["via"] if got.get("via") and got["via"] != "as written" else ""))]}
    try:
        import owndict
    except ImportError:
        return res
    import glossendings
    for v in [word] + _fa_variants(word):
        bare = v.replace("\u200c", "")
        for k in range(len(bare), 1, -1):
            stem, rest = bare[:k], bare[k:]
            if len(stem) < 2 or (rest and (whole or not glossendings._fa_peel(rest))):
                continue
            try:
                es = [e for e in owndict.entries(code, stem) if e.get("via") in ("", "redirect")]
            except Exception:           # a broken own dictionary is "not installed"
                return res
            if rest.startswith("تر"):
                # the degree only on an adjective or an adverb (اسلیترین, Slytherin, is no اسلی «fair-faced» + -tarin)
                es = [e for e in es if (e.get("pos") or "").lower() in ("", "adj", "adjective", "adv", "adverb")]
            if es:
                e = es[0]
                hit = {"headword": e["headword"], "pos": e.get("pos") or "", "entry": ("own", e["id"]), "note": "",
                       "own": True}
                return {"words": [{"word": word, "hits": [hit], "kind": "own",
                                   "via": "the language's own dictionary" + (", -%s taken off" % rest if rest else "")}]}
    return res


def _script_spellings(code, word):
    """{spelling: why}: the other script's spellings of `word` the one place for them gives (letters.variants: the
    bilingual dictionary's pairs, then Unihan), only those that are a script spelling."""
    try:
        import letters
    except ImportError:
        return {}
    return {v: why for v, why in letters.variants(code, word) if why.startswith(("script:", "the traditional",
                                                                                  "the simplified"))
            and "unconfirmed" not in why}       # 都 / 嘟: a pair the dictionary gives and Unihan does not make


# WIKTIONARY'S PLACEHOLDER IS NO MEANING: a page whose every sense is its "The meaning of this term is uncertain."
# (170 of zh.db's character pages: 远, 叹) is no candidate of its own where the word's other spelling has a page.
_NO_MEANING = re.compile(r"^\s*the meaning of this term is uncertain\.?\s*$", re.I)


def _no_meaning(hit):
    senses = [x for x in (hit.get("senses") or ()) if (x or "").strip()]
    return bool(senses) and all(_NO_MEANING.match(x) for x in senses)


def _several_characters(code, word, hits, register):
    """The pages a single character may be: its other-script spellings' character pages (letters.variants:
    后 -> 後), then its own page where letters names the character among its own
    counterparts ("one of several: 后: 后 後": the queen's 后) and that page has a meaning.  [] where it is one page
    (叹 -> 嘆; 远 -> 遠 where 远's own page is Wiktionary's placeholder)."""
    own = [h for h in hits if (h.get("pos") or "") == "character" and h.get("headword") == word
           and not h.get("other_script")]
    heads, itself = [], False
    for v, why in _script_spellings(code, word).items():
        if "traditional" not in why:
            continue
        got = [h for h in hits if (h.get("pos") or "") == "character" and (h.get("other_script") or
                                                                          h.get("headword")) == v]
        if not got:
            got = [h for h in (_looked_up(code, v, register).get("hits") or ())
                   if (h.get("headword") or "") == v and (h.get("pos") or "") == "character"]
        if got and not all(_no_meaning(h) for h in got):
            heads.append(v)
        for m in re.finditer(r"one of several: [^:;,]+: ([^;,]*)", why):     # 后: 后 後, or 後: 後 后
            itself = itself or word in m.group(1).split()
    if itself and own and not all(_no_meaning(h) for h in own):
        heads.append(word)
    heads = list(dict.fromkeys(heads))
    return heads if len(heads) > 1 else []


def _lemmas(code, w, register):
    L0 = languages.get_or_default(code)
    got = _looked_up(code, w.get("_as") or w["word"], register)
    if "’" in w["word"]:
        # (a curly apostrophe looked up as the dictionary writes it, where that finds the word whole: c’era, c'era)
        straight = _looked_up(code, w["word"].replace("’", "'"), register)
        if straight.get("hits") and "taken off" not in (straight.get("via") or "taken off") or not got.get("hits"):
            got = straight
    hits = got.get("hits") or []
    lemmas = [h["headword"] for h in hits[:MAX_HITS] if h.get("headword")]
    if any((h.get("pos") or "") == "character" for h in hits):
        # A LETTER OF THE ALPHABET IS NO STEM: تام is no ت + ام; the letter is the word only where it stands alone --
        # or where the page is the word's own other spelling, as the one place for script spellings says (letters:
        # 买 is 買's simplified spelling, its page 買's)
        other = _script_spellings(code, w["word"]) if not L0.spaced else {}
        hits = [h for h in hits if (h.get("pos") or "") != "character"
                or lookup._fold(h.get("headword") or "", languages.get_or_default(code)) == w["fold"]
                or (h.get("headword") or "") in other]
        # THE HEADWORD AS THE TEXT WRITES IT (the coordinator, 12-25): a learner reading simplified text sees 说 as
        # the entry's word, the page's own spelling 說 beside it as its other-script spelling (`other_script`)
        hits = [dict(h, headword=w["word"], other_script=h["headword"])
                if (h.get("pos") or "") == "character" and (h.get("headword") or "") in other else h for h in hits]
        lemmas = [h["headword"] for h in hits[:MAX_HITS] if h.get("headword")]
    if not L0.spaced and len(w["word"]) == 1 and any((h.get("pos") or "") == "character" for h in hits):
        several = _several_characters(code, w["word"], hits, register)
        if several:
            w["_several"] = several
        # never a page with no meaning where another remains (远's placeholder, 遠 «far»); the order is the look-up's
        # (a character's own page first), so no entry a reader was shown changes: the several are only made unsure
        meant = [h for h in hits if not ((h.get("pos") or "") == "character" and _no_meaning(h))]
        if meant and len(meant) < len(hits):
            hits = meant
            lemmas = [h["headword"] for h in hits[:MAX_HITS] if h.get("headword")]
    if not hits and code == "tr":
        hits = _tr_hatted_hits(code, w["word"], register)
        lemmas = [h["headword"] for h in hits[:MAX_HITS] if h.get("headword")]
        if hits:
            got = dict(got, via="with its circumflexes")
    if code == "fa" and len(hits) > 1 and any("obsolete" in (h.get("note") or "") for h in hits):
        # an obsolete reading never stands beside a living one (بهتر: خوب's comparative, no obsolete به's)
        live = [h for h in hits if "obsolete" not in (h.get("note") or "")]
        if live:
            hits = live
            lemmas = [h["headword"] for h in hits[:MAX_HITS] if h.get("headword")]
    if code == "fa" and len(hits) > 1 and any(re.search(r"\bdialectal\b", h.get("note") or "") for h in hits):
        # nor a dialect's spelling of another word beside a reading of the word itself (کلی: Kabuli's کلید, never
        # before کلی «wholly»)
        live = [h for h in hits if not re.search(r"\bdialectal\b", h.get("note") or "")]
        if live:
            hits = live
            lemmas = [h["headword"] for h in hits[:MAX_HITS] if h.get("headword")]
    if code == "fa" and hits and len(w["fold"]) >= 3:
        stem = ""
        if w["fold"].endswith("ی") and all("alternative" in (h.get("note") or "") and
                                           lookup._fold(h.get("headword") or "", L0) != w["fold"] for h in hits):
            stem = FA_MARKS.sub("", w["word"])[:-1]     # بالای, بالایِ: بالا and its ezafe, no پالاد's alternative spelling
        elif w["fold"].endswith("ش") and "own dictionary" in (got.get("via") or ""):
            stem = FA_MARKS.sub("", w["word"])[:-1]     # چپش: چپ and his, before a page of the language's own dictionary
        if stem:
            sg = _looked_up(code, stem, register)
            own = [h for h in sg.get("hits") or () if lookup._fold(h.get("headword") or "", L0) == lookup._fold(stem, L0)]
            if own:
                hits = own if w["fold"].endswith("ی") else own
                lemmas = [h["headword"] for h in hits[:MAX_HITS] if h.get("headword")]
                got = dict(got, via="the -aš clitic taken off" if w["fold"].endswith("ش") else "its ezafe taken off")
    word = w.get("_as") or w["word"]
    if not hits and code not in ("fa", "tr") and len(word) > 3 and (code == "de" or word[:1] == word[:1].lower()):
        # A WORD NOTHING ELSE READS THAT THE LANGUAGE'S OWN DICTIONARY HAS (entrungen: entringen's participle; de-en
        # group D), in every language with one: its lemma's page.  (Persian asks it in _fa_spellings; Turkish's
        # stems are read after this, so not there; a capital elsewhere is the names' to read, _own_hit)
        own = (_own_whole(code, lookup._bare(word, L0), {}, w.get("_token")).get("words") or [None])[0]
        if own and own.get("hits"):
            hits = own["hits"]
            lemmas = [h["headword"] for h in hits if h.get("headword")]
            got = dict(got, via=own["via"])
    if not hits and len(word) > 3:
        # A FORM NO DICTIONARY LISTS (_unlisted): a feminine or plural of a base only listed, a compound of listed
        # parts, a verb with a separable prefix on it -- each by the language's own data, after everything else
        un = _unlisted(code, lookup._bare(word, L0), register,
                       upos={pw.upos for pw in w.get("_parse") or () if pw.upos})
        if un:
            hits, got = un["hits"], dict(got, via=un["via"])
            lemmas = [h["headword"] for h in hits if h.get("headword")]
    w["_hits"] = hits[:MAX_HITS]
    w["_via"] = got.get("via") or ""
    if got.get("vowels"):
        w["_vowels"] = got["vowels"]        # how each form agrees with the vowels the text writes (_ar_by_vowels)
    w["pos"] = hits[0].get("pos", "") if hits else ""
    return lemmas


_TR_HAT = {"a": "â", "i": "î", "u": "û"}


def _tr_hatted(x, cap=5):
    """A Turkish word as a dictionary may write it with its circumflexes (pekala: pekâlâ, hala: hâlâ), fewest first."""
    at = [k for k, c in enumerate(x) if c in _TR_HAT][:cap]
    out = []
    for n in range(1, 1 << len(at)):
        y = list(x)
        for b, k in enumerate(at):
            if n >> b & 1:
                y[k] = _TR_HAT[y[k]]
        out.append("".join(y))
    return sorted(out, key=lambda z: sum(c in "âîû" for c in z))


def _tr_hatted_hits(code, word, register):
    """A Turkish word the look-up finds only with its circumflexes (Pekala: pekâlâ): their hits."""
    L = languages.get_or_default(code)
    low = _tr_lower(lookup._bare(word, L))
    for form in _tr_hatted(low):
        hs = (_looked_up(code, form, register).get("hits") or [])
        if hs:
            return hs
    return []


def _tr_stem_hits(code, word, register):
    """A TURKISH WORD THE LOOK-UP FINDS IN NO FORM, found by its stem and its endings (Zavallının: zavallı + nın,
    Çiftlikteki: çiftlik + te + ki): the stem's own hits, the longest stem first whose rest is a chain of endings;
    nothing where none is (Kuşpalazı stays what no dictionary has).  Asked only of a capital that might be a name:
    the endings' own search (glossendings) reads the word."""
    import glossendings
    L = languages.get_or_default(code)
    low = _tr_lower(lookup._bare(word, L))
    for cut in range(len(low) - 1, 2, -1):
        stem, rest = low[:cut], low[cut:]
        for form in [stem] + _tr_hatted(stem, 3):
            hs = [h for h in (_looked_up(code, form, register).get("hits") or [])
                  if _tr_lower(lookup._fold(h.get("headword") or "", L)) == form and (h.get("pos") or "") != "verb"]
            if hs and (glossendings._tr_bare(rest, False, stem) or re.fullmatch(r"[dt][ıiuü]r", rest)):
                return hs       # (a noun's endings, or the copula -DIr: var-dır «there is», no var-mak's causative)
    for cut in range(len(low) - 1, 2, -1):
        stem, rest = low[:cut], low[cut:]
        for inf in (stem + "mak", stem + "mek"):
            hs = [h for h in (_looked_up(code, inf, register).get("hits") or [])
                  if (h.get("pos") or "") == "verb" and lookup._fold(h.get("headword") or "", L) == inf]
            if hs and glossendings._tr_bare(rest, True, stem):
                return hs
    return []


def _unit(kind, layer, pieces, words, **kw):
    u = {"kind": kind, "layer": layer, "head": kw.get("head", ""), "entry": kw.get("entry"), "pos": kw.get("pos", ""),
         "pieces": list(pieces), "spans": [[words[p]["at"], words[p]["len"]] for p in pieces],
         "words": [words[p]["word"] for p in pieces],
         "source": {"written": "written", "table": "translation table"}.get(kw["entry"][0])
         if isinstance(kw.get("entry"), tuple) and kw["entry"][0] in ("written", "table") else
         kw.get("source", "dictionary"),
         "check": kw.get("check", "none"), "relation": kw.get("relation", ""), "sure": bool(kw.get("sure")),
         "attested": bool(kw.get("attested")), "apart": bool(kw.get("apart")), "note": kw.get("note", "")}
    if kind == "name":
        u["name_by"] = kw.get("name_by") or "entry"     # (a name of several words the dictionary has: its entry)
    return u


_KIND_OF_POS = {"verb": "compound verb", "proverb": "proverb", "phrase": "idiom", "intj": "idiom",
                "prep": "set phrase", "prep_phrase": "set phrase", "adv": "set phrase", "adv_phrase": "set phrase",
                "conj": "set phrase", "postp": "set phrase", "noun": "compound noun", "name": "name",
                "adj": "set phrase", "pron": "set phrase", "det": "set phrase", "num": "set phrase"}


def _kind(pos):
    return _KIND_OF_POS.get(pos or "", "idiom")


def _literal_pronoun(R, words, first, last, entry_gram=None):
    """An idiom a pronoun opens (you see, you know what), in the languages that read grammar words literally
    (`literal_grammar`), is the sentence's own words where an auxiliary comes before it (did you see, do you know
    what) or where it does not stand apart, ending the sentence or followed by a comma (you know the answer).
    Only in a language whose recipe names its `subjects` (English, French): a Spanish, Catalan, German clitic or
    pronoun opens its idioms as any word does (lo que, me gusta, es war einmal); nor where the recipe's
    `idiom_openers` open the run (French ça va, il y a)."""
    if not R.get("literal_grammar") or not R.get("subjects"):
        return False
    if entry_gram is None:
        entry_gram = R.get("_entry_gram")
    if entry_gram is not None:          # (the grammar files never refuse an entry: rien que)
        if (entry_gram.get(words[first]["fold"]) or {}).get("class") != "PRON":
            return False
    elif (words[first].get("grammar") or "") != "PRON":
        return False
    two = " ".join(words[k]["fold"] for k in range(first, min(first + 2, last + 1)))
    if any(words[first]["fold"] == o or two == o for o in R.get("idiom_openers") or ()):
        return False
    prev = words[first - 1] if first > 0 else None
    if prev is not None and not prev.get("_stop") and (
            (entry_gram.get(prev["fold"]) or {}).get("class") if entry_gram is not None else prev.get("grammar")) == "AUX":
        return True
    return not (words[last].get("_stop") or last == len(words) - 1)


def _form_runs(code, words, L):
    """Runs of written words that are a FORM of an entry as written (تماس گرفتم of تماس گرفتن, «فکر می‌کنم» of
    فکر کردن, «teşekkür ettim» of teşekkür etmek, «mi alzo» of alzarsi).  -> [(first, last, hit)], longest
    first."""
    c = lookup._conn(code)
    rule = lookup._join_rule(L)
    R = recipe(code)
    refused = _entries(code).refused
    out = []
    n = len(words)
    for size in range(min(MAX_RUN, n), 1, -1):
        for first in range(0, n - size + 1):
            if any(words[k].get("_stop") for k in range(first, first + size - 1)):
                continue        # never across a stop or a comma
            run = [words[k]["word"].replace("’", "'") for k in range(first, first + size)]
            if tuple(lookup._fold(lookup._bare(x, L), L) for x in run) in refused or \
                    _literal_pronoun(R, words, first, first + size - 1, grammar_words(code, files=False)):
                continue        # what the entries refuse (de la, something to) is no form of one either
            forms = lookup._run_forms(run, L, rule)
            forms += [f for f in (lookup._unmarked(x, L) for x in list(forms)) if f not in forms]
            hit = None
            for form in forms:
                hits = [h for h in lookup._hits_for(c, form)
                        # (never an entry's ellipsis of its own words: «the house» of «the house down»)
                        if not (re.search(r"\b(ellipsis|abbreviation)\b", h.get("note") or "") and
                                lookup._fold(h.get("headword") or "", L).startswith(lookup._fold(form, L) + " "))]
                if hits:
                    hit = (hits[0], hits)
                    break
            if hit is None and recipe(code)["stressed_forms"]:
                ids = _stressed(code, L).get(_plain(lookup._fold(" ".join(run), L)))
                if ids:
                    row = c.execute("SELECT id, headword, pos FROM entry WHERE id = ?", (ids[0],)).fetchone()
                    if row:
                        h = {"entry": row[0], "headword": row[1], "pos": row[2] or "", "note": ""}
                        hit = (h, [h])
            if hit is not None:
                out.append((first, first + size - 1, hit[0], hit[1]))
    return out


def _plain(s):
    return "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")


_STRESSED = {}


def _stressed(code, L):
    """{a form of several words with every accent off: [entry ids]}, read once (Italian: 156,696 rows)."""
    if L.key not in _STRESSED:
        idx = collections.defaultdict(list)
        c = lookup._conn(code)
        if c is not None:
            for form, eid in c.execute("SELECT form, entry_id FROM form WHERE form LIKE '% %'"):
                k = _plain(lookup._fold(form, L))
                if eid not in idx[k]:
                    idx[k].append(eid)
        _STRESSED[L.key] = idx
    return _STRESSED[L.key]


OPEN_GAP = 6                 # an entry written «دنبال ... بودن» says something stands between: up to this many words


_VERBS = {}


def _a_verb(code, head):
    """Is `head` a verb the dictionary has (stata's essere, by the parse's lemma)."""
    k = (code, head)
    if k not in _VERBS:
        c = lookup._conn(code)
        _VERBS[k] = bool(c and c.execute("SELECT 1 FROM entry WHERE headword = ? AND pos = 'verb' LIMIT 1",
                                         (head,)).fetchone())
    return _VERBS[k]


def _same_piece(L, R, w, piece):
    """Is word `w` the entry's piece as the entry writes it, but for what an idiom takes in any person: a pronoun's
    clitic (خوابم برد: خواب بردن; اسمشو: اسم + ش + و) or a written ezafe in Persian, a possessive of another person
    in Turkish (ödümüz koptu: ödü kopmak), never another number or case (gözleri: no gözü)."""
    f = w["fold"].replace("\u200c", "")
    piece = piece.replace("\u200c", "")
    if f == piece:
        return True
    f = f.rstrip("\u0650")
    if f == piece:
        return True
    m = re.match(r"^\w{1,4}['’](.+)$", f)
    if m and m.group(1) == piece:
        return True             # an elided article on it (l'open of open source)
    for cl in R.get("clitics") or ():
        for tail in (cl, cl + "و", cl + "رو"):
            if f.endswith(tail) and f[:-len(tail)] in (piece, piece + "ه") and len(f) > len(tail):
                return True
    if any(lookup._fold((h.get("spoken") or {}).get("as") or "", L).replace("\u200c", "") == piece
           and not (h.get("spoken") or {}).get("parts") for h in w.get("_hits") or ()):
        return True             # the piece in its spoken spelling (بمبارون: بمباران), no ending on it
    if L.code == "tr":
        return _tr_same_shape(w, f, piece, L)
    return False


def _tr_same_shape(w, f, piece, L):
    import glossendings

    def sig(cut):
        tags = [t for _s, t in cut]
        return ("A3PL" in tags, any(t.startswith("P") and t[1:2].isdigit() for t in tags),
                next((t for t in tags if t in ("ABL", "LOC", "DAT", "ACC", "GEN", "INS", "EQU")), None))
    roots = [lookup._fold(x, L) for x in w.get("lemmas") or ()]
    n = 0
    while n < min(len(f), len(piece)) and f[n] == piece[n]:
        n += 1
    roots += [f[:k] for k in range(n, max(1, n - 2), -1)]
    for root in roots:
        for stem in glossendings._tr_stems(root):
            if not (f.startswith(stem) and piece.startswith(stem)):
                continue
            a = glossendings._tr_cuts(f[len(stem):], False, stem)
            b = glossendings._tr_cuts(piece[len(stem):], False, stem)
            if a and b and {sig(x) for x in a} & {sig(x) for x in b}:
                return True
    return False


# THE PIECES THAT STAND FOR THE SENTENCE'S OWN PRONOUN (a reflexive agrees with its subject: sich is mich, se is me):
# matched by their lemma like a content word
_REFLEXIVE_PIECES = {"sich", "se", "s'", "s’", "si", "es", "s", "oneself", "himself", "herself", "itself",
                     "themselves", "myself", "yourself", "kendi", "kendini", "خود", "خودش", "خویش", "نفسه", "अपना",
                     "अपने", "अपनी", "खुद", "ख़ुद"}


# THE PARTS OF SPEECH THAT DO NOT INFLECT: an entry of one of them (de nouveau, en grande, amb tot, dire que) is
# written in the sentence as the dictionary writes it, every piece; an adjective opened by a preposition too (a juego)
_FIXED_POS = {"adv", "prep", "conj", "intj", "prep_phrase", "pron", "det", "particle"}
_CLOSED_PIECE = {}


def _closed_piece(code, piece):
    """The dictionary's first entry for the piece is a closed word (todo, suyo: a determiner, a pronoun)."""
    if not code:
        return False
    key = (code, piece)
    if key not in _CLOSED_PIECE:
        hits = (_looked_up(code, piece, None) or {}).get("hits") or []
        _CLOSED_PIECE[key] = bool(hits) and (hits[0].get("pos") or "") in CLOSED_POS and \
            lookup._fold(hits[0].get("headword") or "", languages.get_or_default(code)) == piece
    return _CLOSED_PIECE[key]


def _as_the_entry_writes(head, pieces, words, L):
    """The unit's words are the headword's, written as it writes them and side by side (no gap): «por supuesto»,
    «fin de semana»; not «fines de semana» (a lemma), not «se fue … cuenta»."""
    hp = [lookup._fold(x, L) for x in re.split(r"[\s]+", head or "") if x]
    return len(hp) == len(pieces) > 1 and all(b - a == 1 for a, b in zip(pieces, pieces[1:])) and \
        all(words[p]["fold"] == h for p, h in zip(pieces, hp))


def _grammar_as_written(chosen, pieces, words, R, pos=""):
    """THE SURFACE RULE for an entry of several words: a grammar word among its pieces (an article, a preposition, a
    possessive, a conjunction, a pronoun) stands in the sentence as the entry writes it; only a content word may
    match by its lemma.  «de su» is no «de suyo», «de todos» no «de todo», «Uno de» no «una de», «is thinking» no
    «I think».  In an entry of a part of speech that does not inflect every piece stands as written: «de nouvelles»
    is no «de nouveau», «en gran» no «en grande», «dis que» no «dire que».  A reflexive agrees (sich: mich), a
    placeholder is a slot, an elision is its full word (d' for de, l' for le), a contraction its two words (à cause
    du bruit: à cause de) in a prepositional entry only (histoire du is no «histoire de», a conjunction)."""
    gram = R.get("_gram_all") or R.get("_entry_gram") or {}
    place = R.get("_place", ())
    slots = R.get("slots") or {}
    code = R.get("_code") or ""
    fixed = pos in _FIXED_POS or (pos == "adj" and bool(pieces) and pieces[0] in gram)
    if pos == "verb" and chosen and not any(p in _REFLEXIVE_PIECES for p in pieces):
        w0, p0 = words[chosen[0]]["fold"], pieces[0]
        if w0 != p0 and (w0 in (p0 + "se", p0 + "-se", p0 + "'s", p0 + "’s") or
                         (p0.endswith("e") and w0 == p0[:-1] + "si")):
            return False        # darse is the pronominal verb's (darse cuenta), never «dar cuenta de»'s; lavarsi
    contract_ok = pos != "conj"     # (bisogno della: avere bisogno di; histoire du is no «histoire de»)
    clitics = tuple(R.get("clitics") or ()) + (tuple(c for c in AR_ENCLITICS if c) if R.get("_code") == "ar" else ())
    for k, piece in zip(chosen, pieces):
        if piece in place or piece in slots or piece in _REFLEXIVE_PIECES:
            continue
        if (gram.get(piece) or {}).get("class") in ("AUX", "VERB") or (pos == "verb" and k == chosen[0]):
            continue            # a verb matches by its lemma, an auxiliary too (wasn't able to: be able to)
        if piece not in gram and not fixed and not _closed_piece(code, piece):
            continue
        w = words[k]
        written = w["fold"]
        if written == piece or piece in w.get("_exact", ()):
            continue
        if written.endswith(("'", "’")) and piece.startswith(written[:-1]) and len(piece) - len(written) <= 2:
            continue            # d' de, l' le, qu' que
        if any(written == piece + c for c in clitics):
            continue            # the grammar word with its pronoun (أنهم: أن + هم; همش: هم + ش)
        if any(written == piece + e for e in R.get("ezafe_endings") or ()) or (
                written == piece + "ی" and piece.endswith(tuple(R.get("ezafe_y_after") or ()))):
            continue            # the piece with its written ezafe (به اندازهٔ هزار کلمه: به اندازه); an indefinite
                                # ی after a consonant is not one (به نظری is no به نظر)
        if contract_ok and piece in gram:
            tok = w.get("_token")
            parts = list(getattr(tok, "words", None) or ()) if tok is not None else []
            if len(parts) > 1 and any((pw.lemma or "").casefold() == piece for pw in parts):
                continue        # a contraction the parse splits: au is à + le, vom von + dem, del de + el
            if (R.get("contractions") or {}).get(written) == piece:
                continue        # (the same with no parse: the recipe's contractions, alle a, du de, zum zu)
        return False
    return True


def _peel_contested(w, L):
    """Did the look-up reach the word only by taking an ending off (its via), while the parse reads the whole word
    as its own lemma, of a part of speech no hit of the peeled word has: the peel a guess the parse says no to
    (مراقبت NOUN, مراقب only an adjective; خاطرش NOUN keeps خاطر, a noun: از خاطرش رفتن)."""
    if "taken off" not in (w.get("_via") or ""):
        return False
    have = {(h.get("pos") or "") for h in w.get("_hits") or ()}
    want = {"NOUN": ("noun",), "ADJ": ("adj",), "PROPN": NAME_POS}
    return any(pw.lemma and lookup._fold(pw.lemma, L) == w["fold"] and (pw.upos or "") in want and
               not (have & set(want[pw.upos])) for pw in w.get("_parse") or ())


def _match_entry(eid, ent, words, keys, R, by_id, parsed, used, open_=False):
    """The entry's pieces over the sentence's words, in order: [(pieces, gaps, linked, rels)] -- each piece a word
    whose folded spelling or one of whose lemmas is the piece; a placeholder any one word."""
    head, pos, pieces = ent
    verb = pos == "verb"
    gap = R["gap"] if verb else R["gap_other"][0]
    gap_p = R["gap_parse"] if verb else R["gap_other"][1]
    if open_:
        gap = gap_p = OPEN_GAP
    most = max(gap, gap_p if parsed else gap)
    slots = R.get("slots") or {}
    results = []

    def fits(piece, k, last):
        if piece in slots:
            return words[k]["fold"] in slots[piece]
        if piece in R.get("_place", ()):
            # a placeholder stands for what "someone", "something" can be: never an article, a preposition, an
            # auxiliary or a verb (you know the, this is called: no «you know something», «this is someone»)
            return not ((words[k].get("grammar") or "") in ("DET", "ADP", "AUX", "CONJ", "CCONJ", "SCONJ", "PART",
                                                            "PREF")
                        or (words[k].get("pos") or "") in ("verb", "article", "prep", "adv"))
            # (nor an adverb: «به اینجا آمده بود» is no به کسی آمدن, «to suit someone»)
        if R.get("inflected_pieces") and not last:
            # Turkish: a noun of a verb entry stands with the ending the entry writes (taş koymak is no «taşına
            # koydum»); its own lemma with the same case only through the widening (aklına / aklıma)
            return piece in words[k]["_exact"]
        return piece in keys[k]

    def walk(pi, start, chosen, gaps):
        if pi == len(pieces):
            results.append((tuple(chosen), tuple(gaps)))
            return
        if chosen and words[chosen[-1]].get("_stop"):
            return              # the piece before ends at a stop or a comma: nothing after it belongs
        lo = start
        extra = 0
        if verb and pi == len(pieces) - 1:
            while start + extra < len(words) and words[start + extra]["fold"] in prefix_apart:
                extra += 1      # (the prefixes written apart before the verb take no room of the gap)
        hi = len(words) if pi == 0 else min(len(words), start + most + extra + 1)
        for k in range(lo, hi):
            if k in used:
                continue
            if fits(pieces[pi], k, pi == len(pieces) - 1 and verb):
                g = (k - chosen[-1] - 1) if chosen else 0
                if chosen and verb and pi == len(pieces) - 1:
                    g -= len(_prefixes_before(k, chosen[-1]))     # (نمی written apart is the verb's, no gap)
                walk(pi + 1, k + 1, chosen + [k], gaps + [g])
                if len(results) > 8:
                    return
            if pi > 0 and words[k].get("_stop"):
                break           # never across a stop or a comma
    prefix_apart = set(R.get("prefix_apart") or ())       # (written as they fold: می, نمی)

    def _prefixes_before(k, after):
        """The prefixes written apart (می, نمی) standing right before the verb at k, after the word at `after`."""
        got = []
        p = k - 1
        while p > after and words[p]["fold"] in prefix_apart and not words[p]["_stop"]:
            got.insert(0, p)
            p -= 1
        return got

    if pieces and slots.get(pieces[-1]) is _EN_POSSESSIVES:
        return []               # a possessive slot ends no entry: «her» in «get her a present» is the next noun's
                                # determiner, no «one's» of «get one's» (which would be «get hers»)
    walk(0, 0, [], [])
    out = []
    for chosen, gaps in results:
        # every piece a placeholder but one is no match: کسی alone is not دست کسی نیست
        real = [k for k, p in zip(chosen, pieces) if p not in R.get("_place", ()) or p in slots]
                                # (a slot is a closed set: behave oneself is behaved + herself)
        if len(real) < 2:
            continue
        if not verb and _literal_pronoun(R, words, chosen[0], chosen[-1]):
            continue
        if not verb and R.get("literal_grammar") and any(
                (words[k].get("pos") or "") == "article" or
                any((h.get("pos") or "") == "article" for h in words[k].get("_hits") or ())
                for k in range(chosen[0], chosen[-1] + 1) if k not in chosen):
            continue            # an article between the pieces of a phrase is no phrase of it (a la casa: no a casa)
        if not _grammar_as_written(chosen, pieces, words, R, pos):
            continue            # de su is no «de suyo», de todos no «de todo», histoire du no «histoire de»
        biggest = max(gaps[1:]) if len(gaps) > 1 else 0
        if verb and len(chosen) > 1:
            # the prefix written apart joins its verb's unit: «تلاش می کنی» is تلاش کردن, as «تلاش می‌کنی» is
            chosen = tuple(chosen[:-1]) + tuple(_prefixes_before(chosen[-1], chosen[-2])) + (chosen[-1],)
        linked, rels = _links(list(chosen), words, by_id) if parsed else (None, [])
        if biggest > gap and not (parsed and linked and biggest <= gap_p):
            continue
        out.append((chosen, biggest, linked, rels))
    return out


def read(code, sentence, analysis="auto", register=None, gloss="en", endings=True, _keep=False, names=None,
         bounds=None, translation_guard=False):
    """(`translation_guard`: the caller confirms every translation-table unit against a translation of the
    sentence, so those heads may join; without it none does.)"""
    _fresh_dictionaries()
    token = _GUARD.set(translation_guard)
    try:
        return _read(code, sentence, analysis, register, gloss, endings, _keep, names, bounds)
    finally:
        _GUARD.reset(token)


def _read(code, sentence, analysis="auto", register=None, gloss="en", endings=True, _keep=False, names=None,
          bounds=None):
    """The sentence's words, its units and each word's endings.  `analysis`: "auto" (the installed analyzer, if
    any), False (the dictionary alone), or an analyzer.Result already made for this sentence.  `register` is the
    page's ("spoken" for a video's subtitles: lib/lookup.py).  `gloss` the learner's language, for the endings'
    names (lib/glossendings.py).  `bounds`: the chunks' [start, end] in the sentence, where the seam has cut it
    already: no unit and no group crosses one.  Returns None where the language has no dictionary."""
    if not lookup.available(code):
        return None
    L = languages.get_or_default(code)
    sentence = unicodedata.normalize("NFC", sentence or "")
    R = dict(recipe(code))
    ents = _entries(code)
    R["_place"] = ents.place if hasattr(ents, "place") else set()
    R["_entry_gram"] = grammar_words(code, files=False)
    R["_gram_all"] = grammar_words(code)     # (the closed lists with the language's files: the surface rule)
    R["_code"] = code
    words = _words_of(code, sentence, names)
    res = _analysis(code, sentence, analysis) if L.spaced else None
    by_id = _attach(words, res)
    gram = _unit_grammar(code)
    entry_gram = grammar_words(code, files=False)
    # a stop or a comma right after a word: no unit runs across it
    for w in words:
        tail = sentence[w["at"] + w["len"]:w["at"] + w["len"] + 2]
        w["_stop"] = bool(re.match(r"\s*[.!?…;:,،؛؟»«\"“”()]", tail))
        w["_cut"] = bool(re.match(r"\s*[.!?…;؛؟]", tail))     # a sentence's end: no group across it either
        end = re.search(r"[.!?…؟]", sentence[w["at"] + w["len"]:])
        w["_ask"] = bool(end) and end.group(0) in "?!؟"          # in a question or an exclamation
        w["_joined"] = w["at"] > 0 and (sentence[w["at"] - 1] == "\u200c" or not sentence[w["at"] - 1].isspace())
        w["_char_before"] = sentence[w["at"] - 1] if w["at"] > 0 else ""
        # (a dash before the word after a space, or opening the sentence, is the dialogue's: -Mireu.-; no hyphen)
        w["_dash_before"] = w["_char_before"] == "-" and (w["at"] == 1 or sentence[w["at"] - 2].isspace())
        # (written onto the word before: کرم‌خورده, or with no space at all, کندشده)
    # A CHUNK'S BOUND given by the seam: a stop no unit and no group crosses («gioco | da tavolo» is two units when
    # the chunks cut there; the cut is the chunker's to choose, and the units keep to it)
    edges = sorted({int(e) for b in bounds or () for e in b})
    for k, w in enumerate(words[:-1]):
        end, nxt = w["at"] + w["len"], words[k + 1]["at"]
        if any(end <= e <= nxt for e in edges):
            w["_stop"] = w["_cut"] = True
    keys = []
    for w in words:
        lem = _lemmas(code, w, register)
        plem = _parse_lemmas(code, w) if res is not None else []
        w["lemmas"] = list(dict.fromkeys(lem + plem))
        g0 = gram.get(w["fold"])
        if g0:
            _lemma_of_class(w, g0["class"])
        if g0 and g0["class"] not in EDGE_OK:
            # a grammar word is matched as itself, never through another headword it shares a spelling with:
            # «dei» is no di (di nuovo) and no dio (Dio cane), «ne» no in; an articled preposition is its
            # preposition too, but only as an entry's last piece (fino alle: fino a), below
            ks = {w["fold"]}
            prep = (R.get("contractions") or {}).get(w["fold"])
            if prep:
                ks.add(prep)
        else:
            ks = {w["fold"]} | {lookup._fold(x, L) for x in w["lemmas"]}
            if _peel_contested(w, L):
                # A PEEL THE PARSE CONTESTS IS NO PIECE: an ending the look-up guessed off a word the dictionary
                # lacks, where the parse reads the whole word as its own lemma (مراقبت, «care», is no مراقب + -at:
                # «گروه مراقبت بود» is no مراقب بودن); the word and the parse's lemma stay its keys
                ks = {w["fold"]} | {lookup._fold(x, L) for x in plem}
            # A PRONOUN CLITIC ON A PIECE (خوابم برد: خواب بردن, «my sleep took»): the word without it, where an
            # entry of several words has that as a piece
            for cl in R.get("clitics") or () if not _peel_contested(w, L) else ():
                if w["fold"].endswith(cl) and len(w["fold"]) - len(cl) >= 2:
                    stem = w["fold"][:-len(cl)]
                    if stem in ents.by_piece:
                        ks.add(stem)
                        break
        keys.append(ks)
        g = gram.get(w["fold"])
        w["grammar"] = g["class"] if g else ""
        if g:
            _lemma_of_class(w, g["class"])
        if _fa_perfect_ending(L, w, words):
            # THE PERFECT'S PERSON ENDING WRITTEN APART (گم کرده ام, بوده ای): بودن's, never آمدن's ام or the
            # vocative ای; only where it ends its clause (ارزنده ای در, تحسین شده ای بود: the indefinite)
            hits = w.get("_hits") or []
            be = [h for h in hits if (h.get("headword") or "") == "بودن"] or \
                [{"headword": "بودن", "pos": "verb", "note": "the perfect's person ending", "entry": None}]
            w["_hits"] = be + [h for h in hits if h not in be]
            w["lemmas"] = ["بودن"] + [x for x in w["lemmas"] if x != "بودن"]
            w["pos"] = "verb"
            w["_perf_ending"] = True
        w["never_gloss"] = bool(g and g["never_gloss"])
        if res is not None and w["_parse"]:
            w["upos"] = w["_parse"][0].upos or ""
            if w["upos"] == "PROPN" and (w.get("_via") or "").startswith("elided ("):
                w["upos"] = ""      # (an elided word the language's table knows is never a name: J’ is je,
                                    # whatever the parse says)
    for w in words:
        w["_register"] = register or "written"
        pron = (R.get("with_pronoun") or {}).get(w["fold"].lower())
        if pron:
            w["_hits"] = [{"headword": pron, "pos": "pron", "note": "instrumental", "entry": None, "with": True}]
            w["lemmas"] = [pron]
            w["pos"] = "pron"
        got = (R.get("possessives") or {}).get(w["fold"])
        if got:
            # a possessive pronoun (मेरी, तुम्हारे): its pronoun, the person named as its ending
            w["_hits"] = [{"headword": got[0], "pos": "pron", "note": "genitive", "entry": None, "possessor": got[1]}]
            w["lemmas"] = [got[0]]
            w["pos"] = "pron"
    _names(code, words, R, L, gram, names)
    strict = L.code == "ar" and _ar_vowelled_text(words)
    for w in words:
        if not w.get("_name"):
            _choose_lemma(code, w, words, R, L, gram, register)
            if w.get("_vowels"):
                _ar_vowels_choose(w, strict)
    for i, head in sorted(getattr(_GUARD.get(), "readings", ())):
        if i < len(words) and not words[i].get("_name"):
            hit = _reading_hit(code, words[i], head, register, L)
            if hit is not None:
                _front(words[i], hit, L)
    if L.script == "devanagari":
        for w in words:
            _nuqta_first(w)
    if L.code == "fa":
        for w in words[:-1]:
            nxt = words[w["i"] + 1]
            if nxt["at"] == w["at"] + w["len"] and any(
                    (h.get("headword") or "") in FA_LIGHT_GLUED for h in nxt.get("_hits") or ()):
                # THE NOUN OR ADJECTIVE CUT FROM ITS LIGHT VERB (کندشده: کند, blunt, + شده) stays the headword the
                # cut found, whatever the parse makes of the first piece (کند as کردن's aorist)
                own = [h for h in w.get("_hits") or () if (h.get("pos") or "") in ("noun", "adj") and
                       lookup._fold(h.get("headword") or "", L) == w["fold"]]
                if own:
                    w["_hits"] = own + [h for h in w["_hits"] if h not in own]
                    w["lemmas"] = list(dict.fromkeys([own[0]["headword"]] + list(w.get("lemmas") or ())))
                    w["pos"] = own[0].get("pos") or w.get("pos")
        _fa_glide_nouns(code, words, register)
    _future_verbs(code, words, register, L)
    _participle_verbs(code, words, register, L)
    for w in words:
        if w["never_gloss"] and L.code == "fa" and w["fold"] == "دیگر" and any(
                re.match(r"ن(?!ه$)\S{2,}", x["fold"]) and (x.get("pos") == "verb" or any(h.get("pos") == "verb" for h in x.get("_hits") or ())) or x["fold"].startswith("نمی")
                for x in _clause_after(words, w["i"])):
            # دیگر with a negated verb is «any more», a meaning of its own (دیگر او را ندیدم: I didn't see him any more)
            w["never_gloss"] = False
    if R.get("inflected_pieces"):
        _widen_inflected(code, ents, keys, words, L)
    units = []
    taken = {}                  # word index -> unit index, layers lexical and word
    packs = pack_compounds(code)
    parsed = res is not None

    def claim(u):
        for p in u["pieces"]:
            if p in taken:
                return False
        if any(words[k]["_stop"] for k in range(u["pieces"][0], u["pieces"][-1])):
            return False        # never across a stop, a comma or a chunk's bound (the parse's own units included)
        units.append(u)
        for p in u["pieces"]:
            taken[p] = len(units) - 1
        return True

    # ALL THE CANDIDATES FIRST, then the best claim their words: a longer entry beats a shorter one standing inside
    # it (صرف نظر کردن over صرف نظر), the parse's light verb beats an adjacent entry it contradicts (وادار … کند
    # over حرکت کند), a form as written beats pieces found over lemmas
    pool = []                   # (score, unit, layer)
    verb_groups = []

    markers = {lookup._fold(x, L) for x in R.get("object_markers") or ()}
    # 1. A FORM OF SEVERAL WORDS AS WRITTEN: the surest of all
    for first, last, hit, hits in _form_runs(code, words, L):
        pieces = list(range(first, last + 1))
        head = hit.get("headword") or ""
        pos = hit.get("pos") or ""
        multi = " " in head
        if not multi and pos != "verb":
            continue            # a contraction spelled as one word is no unit
        if multi and pos != "verb" and all(entry_gram.get(words[p]["fold"], {}).get("class") in ("DET", "PRON")
                                           for p in pieces):
            continue            # «i suoi», written as the dictionary has it, is an article and a possessive
        other = ""
        if multi and pos != "verb" and not _form_keeps_words(head, pieces, words, entry_gram, R, L):
            # (a verb's form is its stems and endings, which the content-word test cannot read: نام بر, care a damn)
            # A FORM THE DICTIONARY FILES UNDER ANOTHER PHRASE: a misspelling (do to: due to) or a phrase cut short
            # (when it's: when it's at home) gives no entry; an alternative form with another content word (for a
            # moment, filed under «for a minute»; heaven knows: God knows) keeps that entry's senses but is named as
            # written, the entry it was filed under said in the note
            if "misspelling" in (hit.get("note") or "") or len(pieces) < len(head.split()):
                continue
            other = head
            written = " ".join(words[p]["word"] for p in pieces)
            head = written[:1].lower() + written[1:] if written[1:2].islower() or len(written) < 2 else written
        linked, rels = _links(pieces, words, by_id) if parsed else (None, [])
        check = ("parse" if linked else "split") if parsed and linked is not None else "none"
        if check == "none" and _as_the_entry_writes(head, pieces, words, L):
            check = "written"   # no parse to link it, but every piece written as the entry writes it, side by side
        if not multi:
            # one verb's form of several words: a verb group (شده بود, خواهند ماند), a pronominal verb (me ne vado),
            # or a converb said twice (ağlaya ağlaya)
            if len({words[p]["fold"] for p in pieces}) == 1:
                kind, layer = "doubled word", "lexical"
            elif _is_pronominal(L, words, pieces, gram):
                kind, layer = "pronominal verb", "lexical"
                nxt = pieces[-1] + 1
                if head == "starsi" and nxt < len(words) and words[nxt]["fold"].endswith(("ando", "endo")):
                    # STARE + A GERUND is the progressive of the gerund's verb, and the clitic is that verb's: «mi sto
                    # stancando» is stancarsi, never starsi
                    verb = next((h.get("headword") for h in words[nxt].get("_hits") or () if h.get("pos") == "verb"),
                                "") or (words[nxt]["lemmas"] or [""])[0]
                    if verb.endswith(("are", "ere", "ire")):
                        refl = verb[:-1] + "si"
                        c = lookup._conn(code)
                        row = c.execute("SELECT id FROM entry WHERE headword = ? LIMIT 1", (refl,)).fetchone() \
                            if c else None
                        pool.append(((len(pieces) + 1, False, 2, 1, 0, True, False),
                                     _unit("pronominal verb", "lexical", pieces + [nxt], words, head=refl,
                                           entry=row[0] if row else None, pos="verb", source="rule",
                                           check=check, sure=True, note="stare + gerund: progressive")))
                    continue
            else:
                verb_groups.append(_unit("verb group", "phrase", pieces, words, head=head, entry=hit.get("entry"),
                                         pos=pos, source="dictionary", check=check, sure=True,
                                         note=hit.get("note") or ""))
                continue
        else:
            kind, layer = _kind(pos), "lexical"
        lvc = "compound:lvc" in rels
        u = _unit(kind, layer, pieces, words, head=head, entry=hit.get("entry"), pos=pos, source="dictionary",
                  check=check, relation=",".join(r for r in rels if r), sure=True, attested=_attested(head, packs, words, pieces, L),
                  note=("an alternative form of «%s»" % other) if other else (hit.get("note") or ""))
        if other:
            u["filed_under"] = other
        pool.append(((len(pieces), lvc, 2, 1, 0, pos == "verb", _attested(head, packs, words, pieces, L)), u))

    def adverbs_between(chosen):
        # (Italian: an adverb or a negation inside a verb's idiom leaves it whole: ha ancora intenzione, non stanno
        # più insieme; the recipe's `adverb_gaps`)
        if not R.get("adverb_gaps") or not parsed:
            return False
        gap = [k for k in range(chosen[0], chosen[-1] + 1) if k not in chosen]
        return bool(gap) and all((words[k].get("upos") or "") in ("ADV",) for k in gap)

    def open_unjoined(chosen, pieces, pos, biggest):
        # (an entry written with its slot, منتظر ... بودن, has its gap: only its pieces' shapes are asked)
        if biggest > 0:
            return False
        place = R.get("_place", ())
        for k, p in zip(chosen, pieces):
            if p in place:
                continue
            fp = lookup._fold(p, L)
            if any((h.get("pos") or "") == "verb" and lookup._fold(h.get("headword") or "", L) == fp
                   for h in words[k].get("_hits") or ()) or (fp in {lookup._fold(x, L) for x in words[k]["lemmas"]}
                                                             and _a_verb(code, p)):
                continue        # the entry's verb, in whatever form (abbiamo of avere bisogno di, attım; è of the
                                # own dictionary's «essere in grado», a phrase)
            if not _same_piece(L, R, words[k], fp):
                return False
        return True

    # 2. AN ENTRY'S PIECES OVER THE LEMMAS, in order, with the recipe's gaps
    ez_ends = _ezafe_carried(sentence, words, res) if R.get("ezafe") else set()
    present = set().union(*keys) if keys else set()
    for w in words:
        present |= w.get("_exact") or set()
    place_all = R.get("_place", ())
    cands = set()
    refused = getattr(_GUARD.get(), "refused", ())      # the written heads no translation of the sentence says (Guard)
    # ONLY THE ENTRIES ONE OF WHOSE SPELLINGS HAS EVERY PIECE IN THE SENTENCE, found by each spelling's rarest
    # piece: a piece as common as le, de, la made every entry holding it a candidate (18,000 a French sentence)
    rare = ents.rarest()
    for p in present:
        cands.update(e for e, n in rare.get(p, ()) if n <= present)
    if R.get("ezafe") and any(w["fold"] in markers for w in words):
        # (the ezafe's object, below, holds a noun by spellings no key carries: where the object marker stands, every
        # verb entry whose verb is in the sentence is asked too)
        for k in set().union(*keys):
            cands.update(e for e in ents.by_piece.get(k, ()) if ents.entry[e][1] == "verb" and ents.entry[e][2][-1] == k)
    # in a fixed order, the bilingual dictionary's first: of two entries equal in everything (hoşuna gitmek, the
    # own hoşa gitmek) the one with a meaning in the learner's language is kept, the same on every run
    for eid in sorted(cands, key=lambda e: (isinstance(e, tuple), str(e))):
        head, pos, _first = ents.entry[eid]
        if isinstance(eid, tuple) and eid[0] == "written" and head in refused:
            continue
        matched = []
        for spelled in ents.spellings.get(eid, (_first,)):
            if any(p not in present and p not in place_all for p in spelled):
                continue        # a piece no word of the sentence can be: no walk can match it (the walk's fits
                                # asks keys, or _exact, or a placeholder; a common piece made every entry with
                                # le, de, la a candidate, walked in full: 98,000 walks a French sentence)
            ent = (head, pos, spelled)
            matched += [(m, spelled) for m in _match_entry(eid, ent, words, keys, R, by_id, parsed, set(),
                                                           open_=eid in ents.open)
                        if all(m[0] != x[0][0] for x in matched)]
        ez_chosen = set()
        if R.get("ezafe") and pos == "verb" and markers:
            for chosen in _ezafe_object(_first, words, keys, markers, ez_ends):
                ez_chosen.add(chosen)   # (the same words matched over the gap are this match: the parse's obj is
                                        # the noun's, which the object marker closes)
                fit = 1 if not R.get("stem_fit") else \
                    int(_stem_fits(words[chosen[-1]]["fold"], lookup._fold(_first[-1], L)))
                u = _unit(_kind(pos), "lexical", list(chosen), words, head=head, entry=eid, pos=pos,
                          source="dictionary", check="parse" if parsed else "none", sure=False,
                          attested=_attested(head, packs, words, chosen, L), apart=True, note="ezafe complement and the object marker between")
                pool.append(((len(chosen), True, 1, fit, -(chosen[-1] - chosen[-2] - 1), True, _attested(head, packs, words, chosen, L)), u))
        if L.code == "fa" and pos == "verb" and len(_first) == 2:
            for chosen in _fa_benefactive_between(_first, words, keys):
                ez_chosen.add(chosen)
                u = _unit(_kind(pos), "lexical", list(chosen), words, head=head, entry=eid, pos=pos,
                          source="dictionary", check="parse" if parsed else "none", sure=False,
                          attested=_attested(head, packs, words, chosen, L), apart=True, note="a benefactive or addressee between")
                pool.append(((len(chosen), True, 1, 1, -(chosen[-1] - chosen[0] - 1), True, _attested(head, packs, words, chosen, L)), u))
        for (chosen, biggest, linked, rels), _pieces in matched:
            if tuple(chosen) in ez_chosen:
                continue
            # A PARSE THAT TAKES THE PREFIX WRITTEN APART FOR A NOUN (می, نمی as nmod:poss) has not read this verb:
            # its relations here are no witness against the compound («تلاش می کنی»: تلاش its obj)
            misread = pos == "verb" and any(
                words[p]["fold"] in (R.get("prefix_apart") or ()) and
                any((pw.upos or "") in ("NOUN", "PROPN", "ADJ", "PRON") for pw in words[p].get("_parse") or ())
                for p in chosen)
            if misread:
                linked, rels = None, []
                lead = [k for k in chosen[:-1] if words[k]["fold"] not in (R.get("prefix_apart") or ())]
                if any(lookup._fold(piece, L) not in (words[k].get("_exact") or {words[k]["fold"]})
                       for k, piece in zip(lead, _pieces[:-1])):
                    continue    # with no parse to say, the noun stands as written: «درمان نمی شود» is no در شدن
                                # (در + مان), «زبان درازی می کنم» no دراز کردن
            if parsed and linked is False and biggest > 0:
                continue
            if R.get("lvc_strict") and parsed and pos == "verb" and biggest > 0 and set(rels) & NOT_A_COMPOUND:
                continue        # the parse links them as a subject or an object of the verb, not as its noun:
                                # «غول … کرد» is no گوش کردن, «صورت … کرده» no صورت کردن
            if words[chosen[0]]["fold"] in markers:
                continue        # the object marker opens no unit (رو … بگیره is تصمیم … گرفتن's)
            if L.code == "fa" and pos == "verb" and chosen[0] > 0 and not words[chosen[0] - 1].get("_stop") and \
                    not (chosen[0] > 1 and words[chosen[0] - 2]["fold"] == "هر") and \
                    ((gram.get(words[chosen[0] - 1]["fold"]) or {}).get("class") == "NUM" or
                     words[chosen[0] - 1]["fold"] in ("چندین", "چند", "هر", "چندتا", "اولین", "آخرین")):
                continue        # A COUNTED NOUN IS NO COMPOUND'S NOUN, which stands bare: چندین بار خواستم is «several
                                # times I wanted», no بار خواستن; یک کار کرد «did a thing»; هر دو, هر سه is «both»,
                                # «all three», no count (هر دو جا بخورند: both were startled)
            if pos == "verb" and len(chosen) > 1 and words[chosen[-1]]["fold"] in (R.get("copulas") or ()):
                continue        # a noun and the copula is no compound verb: «धर्म है» is no धर्म होना
            if parsed and not misread and R.get("refuse_unjoined", True) and not set(rels) & set(JOINING) and not open_unjoined(
                    chosen, _pieces, pos, 0 if eid in ents.open or adverbs_between(chosen) else biggest):
                continue        # THE PARSE DOES NOT JOIN THEM: a match with a gap, or with a piece inflected
                                # otherwise than the entry writes it, is refused («gözleri bana döndü» is no gözü
                                # dönmek); side by side and as the entry writes them, it stands
            if any(words[p]["fold"] in (R.get("contractions") or {}) and p != chosen[-1] and
                   words[p]["fold"] not in {lookup._fold(x, L) for x in _pieces} for p in chosen):
                continue        # an articled preposition inside an entry is no preposition: «dei nuovi» no di nuovo
            check = ("parse" if linked else "split") if parsed and linked is not None else "none"
            if check == "none" and _as_the_entry_writes(head, list(chosen), words, L):
                check = "written"   # (no parse, but written as the entry writes it, side by side)
            lvc = "compound:lvc" in rels
            u = _unit(_kind(pos), "lexical", chosen, words, head=head, entry=eid, pos=pos, source="dictionary",
                      check=check, relation=",".join(r for r in rels if r), sure=bool(linked) if parsed else False,
                      attested=_attested(head, packs, words, chosen, L), apart=biggest > 0)
            # the verb written in the sentence is this entry's verb by its stem (برد: بردن, not رفتن, of which برد
            # is a form too: خوابم برد is خواب بردن)
            fit = 1 if not R.get("stem_fit") or pos != "verb" else \
                int(_stem_fits(words[chosen[-1]]["fold"], lookup._fold(_pieces[-1], L)))
            pool.append(((len(chosen), lvc, 1 if linked else 0, fit, -biggest, pos == "verb", _attested(head, packs, words, chosen, L)), u))

    if L.code == "fa":              # THE FUTURE PARTS A VERB FROM ITS OWN FIRST PART (بر خواهم گشت: برگشتن, to return)
        for a, b, v in zip(words, words[1:], words[2:]):
            if a["fold"] in FA_FUTURE_PREVERBS and re.fullmatch("ن?خواه(م|ی|د|یم|ید|ند)", b["fold"]) and not (
                    a.get("_stop") or b.get("_stop")):
                hit = _reading_hit(code, dict(v, _hits=[], _parse=None), a["fold"] + v["fold"] + "ن", register, L)
                if hit is not None and (hit.get("pos") or "") == "verb":
                    got = _unit(_kind("verb"), "lexical", [a["i"], v["i"]], words, head=hit["headword"],
                                entry=hit.get("entry"), pos="verb", source="dictionary", check="written", sure=True,
                                apart=True, note="parted by its future")
                    pool.append(((3, True, 1, 1, 0, True, False), got))

    # 3. THE PARSE'S OWN: a light verb (or, where the recipe says, a fixed expression) the dictionary does not list
    if parsed:
        light = _light_verbs(L)
        if L.code == "fa":
            for u in _fa_shodan(code, words, by_id, L, gram):
                pool.append(((2, True, 1, 1, 0, True, False), u))
        for w in words:
            for pw in w["_parse"]:
                if L.code == "fa" and pw.relation in ("fixed", "compound") and pw.head in by_id:
                    u = _fa_noun_pair_verb(code, words, w["i"], by_id[pw.head][0], light, L, gram)
                    if u is not None:
                        pool.append(((3, True, 1, 1, 0, True, False), u))
                if L.code == "fa" and pw.relation == "compound:lvc" and pw.head in by_id and \
                        by_id[pw.head][0] == w["i"] + 2 and any(
                            x.relation == "compound:lvc" and x.head == pw.head for x in words[w["i"] + 1]["_parse"]):
                    # (two nouns the parse gives the one light verb: عقب نشینی کرد is عقب‌نشینی کردن, never عقب کردن
                    # over نشینی)
                    u = _fa_noun_pair_verb(code, words, w["i"], w["i"] + 1, light, L, gram) if _fa_has_entry(
                        code, words[w["i"]]["word"] + "\u200c" + words[w["i"] + 1]["word"]) else None
                    if u is not None:   # (only a pair the dictionary has as one word: the parse gives many
                                        # nouns the light verb, قصد اخراج کرد, باعث کم شد)
                        pool.append(((3, True, 1, 1, 0, True, False), u))
                if pw.relation not in ("compound:lvc", "compound:prt") and not (
                        pw.relation == "fixed" and R.get("parse_fixed")):
                    continue
                if pw.head not in by_id:
                    continue
                h = by_id[pw.head][0]
                if h == w["i"]:
                    continue
                pieces = sorted({w["i"], h})
                split = _split_verb_spec(code) if pw.relation == "compound:prt" else {}
                if pieces[1] - pieces[0] - 1 > R["gap_parse"] and not (split and split.get("reach") is None):
                    continue            # (a particle the parse itself gives its verb is no guess across words:
                                        # «gab meiner Denkfähigkeit die … Sicherheit zurück», where the data says so)
                if pw.relation == "compound:lvc":
                    verb, other = (words[h], w) if h != w["i"] else (w, words[h])
                    if light and not any(rx.match(lookup._fold(verb["word"], L)) for rx in light):
                        continue        # a verb not on the language's list of light verbs: هری داشت is no compound
                    if (pw.upos or "") not in ("NOUN", "ADJ", "ADV"):
                        continue        # a name or a pronoun is no light verb's noun (ریزعلی می‌دانست)
                    if not _a_word_of(other, L):
                        continue        # nor a word the dictionary does not have as itself (هری داشت, برات)
                    if gram.get(other["fold"]):
                        continue        # nor a grammar word (رو گرفتن)
                    if any(x.head in by_id and by_id[x.head][0] == other["i"] and
                           ((x.relation or "").split(":")[0] in ("amod", "advmod") or (x.upos or "") in ("ADJ", "ADV"))
                           for k in range(pieces[0] + 1, pieces[1]) for x in words[k]["_parse"]):
                        continue        # nor a noun whose own modifier stands between it and the verb: «دست بالا
                                        # می کنیم» is a phrase of three, no دست کردن (its complement between is
                                        # the compound's: «تسلیم وی کنم», surrender to him)
                    heads = {_same_spelling(lookup._fold(h.get("headword") or "", L), R)
                             for h in other.get("_hits") or ()}
                    if R.get("lvc_strict") and heads and _same_spelling(other["fold"], R) not in heads:
                        continue        # nor a noun with an ending on it (خانه‌ام کردم: the light verb's noun is bare)
                    if any((x.feats or {}).get("Case") not in (None, "Nom") for x in other["_parse"]):
                        continue        # a light verb's noun carries no case: «ahıra koşuyorduk» is no compound
                    if R.get("inflected_pieces") and any(_case_of(other["fold"], lookup._fold(x, L))
                                                         for x in other["lemmas"][:1]):
                        continue        # ... nor by the shape of its ending, where the parse says nothing
                kind = JOINING.get(pw.relation, "compound")
                head, eid = _parse_head(code, words, pieces, by_id)
                if split and eid is None:
                    head, eid = _split_verb_headword(code, words, h, w["i"], by_id, split, (head, eid))
                if pw.relation == "compound:lvc" and eid is None and L.code == "fa" and \
                        not _fa_light_partner(code, head):
                    continue            # the parse's light verb no dictionary knows with that noun (گل داشتن)
                u = _unit(kind, "lexical", pieces, words, head=head, entry=eid,
                          pos="verb" if pw.relation != "fixed" else "", source="parse" if eid is None else
                          "parse+dictionary", check="parse", relation=pw.relation, sure=eid is not None,
                          apart=pieces[1] - pieces[0] > 1)
                if L.code == "fa" and eid is None:
                    _fa_passive_of(code, u)
                pool.append(((len(pieces), pw.relation == "compound:lvc", 1, 1, -(pieces[1] - pieces[0] - 1),
                              True, False), u))

    if L.code == "it":
        # ITALIAN CLITICS CLIMBED OVER THE AUXILIARIES to their verb, before any shorter reading of their words
        # («se ne sarebbe dovuto andare», «se ne vuole andare», «se ne è andato»: andarsene, never volerne)
        for u in _it_climbed(code, words, taken):
            claim(u)
    pool.sort(key=lambda x: x[0], reverse=True)
    for _score, u in pool:
        if u["kind"] == "name" and L.code not in ("fa", "ar", "hi", "ja", "zh") and not all(w[:1].isupper() for w in u["words"]):
            continue            # a name stands with its capitals: «della vita» is no Di Vita
        claim(u)

    # 3b. A NAME OF SEVERAL WORDS (هری پاتر, Maria Rossi): one unit, written as a name
    k = 0
    while k < len(words):
        j = k
        while j + 1 < len(words) and words[j].get("_name") and words[j + 1].get("_name") and not words[j]["_stop"] \
                and not re.search(r"['’]", words[j]["word"]):       # Hasan'la Dadaruh: two names, joined by -la
            j += 1
        # (Catalan: the personal article before a name is the name's, never «the» nor «in»: en Joan, la Mary)
        art = k - 1 if words[k].get("_name") and k > 0 and words[k - 1]["fold"] in (R.get("personal_articles") or ()) \
            and not words[k - 1]["_stop"] and k - 1 not in taken and not _a_place(words[k], L) else None
        if (j > k or art is not None) and all(p not in taken for p in range(k, j + 1)):
            claim(_unit("name", "lexical", list(range(k if art is None else art, j + 1)), words,
                        head=" ".join(words[p]["word"] for p in range(k, j + 1)), source="rule",
                        sure=any(words[p]["_name"] == "sure" for p in range(k, j + 1)),
                        name_by=min((words[p].get("_name_by") or "guess" for p in range(k, j + 1)
                                     if words[p].get("_name")), key=NAME_BY.index, default="guess")))
        k = j + 1

    # 4. A WORD SAID TWICE (pırıl pırıl, şaşkın şaşkın, رفته رفته, piano piano): one thing, never two
    for w in words[1:]:
        i = w["i"]
        prev = words[i - 1]
        if w["fold"] == prev["fold"] and len(w["fold"]) > 1 and not w["grammar"] and not prev["_stop"] \
                and i not in taken and i - 1 not in taken:
            claim(_unit("doubled word", "lexical", [i - 1, i], words, head=prev["word"] + " " + w["word"],
                        source="rule", sure=True))

    # 4b. TURKISH -AR … -MAZ: the aorist and its negative of one verb, side by side, are one construction (dalar
    # dalmaz, «as soon as he dived»), named as one
    if R.get("ar_maz"):
        for w in words[1:]:
            i = w["i"]
            prev = words[i - 1]
            f, g = prev["fold"], w["fold"]
            if g.endswith(("maz", "mez")) and len(g) > 4 and not prev["_stop"] and i not in taken \
                    and i - 1 not in taken:
                stem = g[:-3]
                if f.startswith(stem) and f[len(stem):] in ("ar", "er", "ır", "ir", "ur", "ür", "r"):
                    head = next((h.get("headword") for h in (w.get("_hits") or prev.get("_hits") or [])
                                 if h.get("pos") == "verb"), "") or stem + ("mak" if stem[-1:] in "aıou" or
                                                                         any(c in "aıou" for c in stem) else "mek")
                    claim(_unit("as soon as", "lexical", [i - 1, i], words, head=head, pos="verb", source="rule",
                                sure=True, note="-ar … -maz"))

    # 4c. A HINDI STEM AND ITS VECTOR VERB (जला दी, बैठ गया, कर दिया): one compound verb, the stem's verb; the vector
    # carries the tense
    if R.get("vectors"):
        c = lookup._conn(code)
        vec = {lookup._fold(x, L) for x in R["vectors"]}
        for w in words[:-1]:
            i = w["i"]
            nxt = words[i + 1]
            if w["_stop"] or i in taken or i + 1 in taken or w.get("_name"):
                continue
            stem_of = [h.get("headword") for h in w.get("_hits") or () if (h.get("pos") or "") == "verb"
                       and (h.get("note") or "").startswith("stem")]
            row = c.execute("SELECT headword FROM entry WHERE headword = ? AND pos = 'verb' LIMIT 1",
                            (w["fold"] + "ना",)).fetchone() if c else None
            verb = (stem_of or [row[0] if row else None])[0]
            if not verb or not any(lookup._fold(h.get("headword") or "", L) in vec and (h.get("pos") or "") == "verb"
                                   and h.get("note") for h in nxt.get("_hits") or ()):
                continue
            if lookup._fold(verb, L) in vec and w["fold"] + "ना" == lookup._fold(verb, L) and nxt["fold"] in HI_PROG:
                continue
            linked, rels = _links([i, i + 1], words, by_id) if parsed else (None, [])
            if parsed and linked is False:
                continue
            claim(_unit("compound verb", "lexical", [i, i + 1], words, head=verb, pos="verb", source="rule",
                        check="parse" if linked else "none", sure=bool(linked) if parsed else False,
                        note="stem + vector verb"))
            w["_stem"] = True

    # 5. THE LANGUAGE'S RULES: an ending or a prefix written apart (layer word)
    if R["apart"] or R["prefix_apart"]:
        for w in words:
            i = w["i"]
            prev_verb = i > 0 and (words[i - 1].get("upos") in ("VERB", "AUX") or words[i - 1]["pos"] == "verb")
            if w["fold"] in {lookup._fold(x, L) for x in R["apart"]} and i > 0 and i - 1 not in taken \
                    and i not in taken and not words[i - 1]["_stop"] and not words[i - 1]["grammar"] \
                    and not prev_verb:      # ها after a verb is the spoken emphasis (نیستن ها), no plural
                claim(_unit("ending written apart", "word", [i - 1, i], words, head=words[i - 1]["word"],
                            source="rule", sure=True, note=w["word"]))
            elif w["fold"] in {lookup._fold(x, L) for x in R["prefix_apart"]} and i + 1 < len(words) \
                    and i not in taken and i + 1 not in taken and not w["_stop"]:
                nxt = words[i + 1]
                if nxt["pos"] == "verb" or any(h.get("pos") == "verb" for h in nxt.get("_hits") or ()) \
                        or (nxt.get("upos") in ("VERB", "AUX")):
                    claim(_unit("prefix written apart", "word", [i, i + 1], words, head=nxt["lemmas"][0]
                                if nxt["lemmas"] else nxt["word"], pos="verb", source="rule", sure=True,
                                note=w["word"]))

    # 5b. A GRAMMAR WORD AND که WRITTEN APART are the word the look-up reads written together (مثل این که: اینکه, as
    # مثل اینکه; همین که, وقتی که, چون که): the same unit whichever way the writer spaced it
    if L.code == "fa":
        for w in words[:-1]:
            i = w["i"]
            nxt = words[i + 1]
            if nxt["fold"] != "که" or i in taken or i + 1 in taken or w["_stop"] or w["grammar"] not in ("DET", "CONJ"):
                continue
            joined = w["fold"] + "که"
            got = _looked_up(code, joined, register)
            if any(((h.get("spoken") or {}).get("parts") or [None])[0] == w["fold"] or
                   lookup._fold(h.get("headword") or "", L) == joined for h in got.get("hits") or ()):
                claim(_unit("word written apart", "word", [i, i + 1], words, head=joined, source="rule", sure=True,
                            note=w["word"] + " " + nxt["word"]))

    # 6. PHRASES: the ezafe group, the verb group
    def whole(g):
        return not any(words[k]["_cut"] for k in range(g["pieces"][0], g["pieces"][-1]))

    if R["ezafe"]:
        for u in units:
            if u["kind"] in ("compound verb", "split verb"):
                for p in u["pieces"][:-1]:
                    words[p]["_lv_noun"] = True     # a light verb's noun: no ezafe holds it (تدریج | نقل مکان کند)
        for g in _ezafe_groups(code, sentence, words, res):
            if whole(g):
                units.append(g)
    if R["verb_group"]:
        have = set()
        for g in verb_groups + _verb_groups(code, words, by_id, parsed, gram, taken, units):
            key = tuple(g["pieces"])
            if not whole(g):
                continue
            if key in have or any(set(g["pieces"]) <= set(x["pieces"]) for x in units if x["layer"] == "phrase"
                                  and x["kind"] == "verb group"):
                continue
            have.add(key)
            units.append(g)
    for w in words:
        w["unit"] = taken.get(w["i"])
        w["groups"] = [k for k, u in enumerate(units) if u["layer"] == "phrase" and w["i"] in u["pieces"]]
    for u in units:
        for p in u.get("ezafe_on") or ():
            words[p]["_ezafe"] = True
    if endings:
        import glossendings
        folds = tuple(w["fold"].replace("\u200c", "") for w in words)
        for w in words:
            i = w["i"]
            w["_folds"] = folds                 # the sentence's words, folded (a Persian unreal condition: اگر, کاش)
            w["_sentence_words"] = words
            if i > 0 and not words[i - 1]["_stop"]:
                w["_before"] = words[i - 1]     # the word before, its endings named: the Turkish third person's
            if i + 1 < len(words) and not w["_stop"]:
                w["_after"] = words[i + 1]      # the word after: a Hindi oblique before its postposition
            w["endings"] = glossendings.of_word(code, w, gloss=gloss, register=register)
            b = w.get("_before")
            if L.code == "fa" and b is not None and b["fold"].startswith(("خواه", "نخواه")) and \
                    (b.get("endings") or {}).get("form", "").endswith("fut.") and w["pos"] == "verb" and \
                    isinstance(w.get("endings"), dict) and not w["fold"].startswith(("می", "ب")):
                # THE FUTURE'S VERB is its past stem, no past of its own (خواهند ماند: they will remain, not «he
                # remained»): its person and tense are the auxiliary's
                w["endings"] = dict(w["endings"], form=b["endings"]["form"], pieces=[])
    for w in words:
        if _keep:
            break
        for k in [k for k in w if k.startswith("_")]:
            w.pop(k)
        w.pop("fold", None)
    return {"lang": L.code, "level": "dictionary+analyzer" if parsed else "dictionary",
            "analyzer": (res.backend if res is not None else ""), "sentence": sentence, "words": words,
            "units": units}


NAME_POS = ("name", "propn", "proper noun")
NAME_BY = ("entry", "title", "propn", "beside", "names", "guess")      # a name's witnesses, the strongest first


PLACE_WORDS = re.compile(r"\b(city|town|village|province|country|capital|region|river|island|state|county|"
                         r"municipality|comarca|mountain|lake|sea|continent)\b")


def _ezafe_carried(sentence, words, res):
    """The words (indices) that carry an ezafe the writing shows -- a kasra, ۀ, هٔ or ه‌ی at the end, or ی after a
    final ا or و (بنای, روی) -- or the parse gives (lib/wordezafe.py); a vowelled word without a kasra carries none."""
    ends, held = set(), set()
    if res is not None:
        try:
            import wordezafe
            ends = set(wordezafe.ezafe_ends(res))
        except Exception:
            ends = set()
        pws = [x for t in res.tokens for x in t.words]
        for a, b in zip(pws, pws[1:]):
            if a.upos == "ADP" and a.head == b.id:
                held.add(a.end)     # a word the parse makes a preposition of the word after it (پی خیالات)
    out = set()
    for w in words:
        raw = sentence[w["at"]:w["at"] + w["len"]]
        end = w["at"] + w["len"]
        if raw.endswith((KASRA, "ۀ", "هٔ", "ه\u200cی", "ه\u200cي")) or re.search("[اوآ]ی$", w["fold"]):
            out.add(w["i"])
        elif re.search("[\u064e-\u0652]", raw):
            continue
        elif end in ends:
            out.add(w["i"])
        elif end in held and any((h.get("pos") or "") == "noun" and h.get("headword") == w["word"]
                                 for h in w.get("_hits") or ()):
            # A NOUN THE PARSE TAKES FOR A PREPOSITION carries its ezafe unwritten (پیِ خیالات, دنبالِ کار): the
            # word as written a noun of the dictionary's, whatever the parse made it; a true preposition (با, از)
            # is none and takes none
            out.add(w["i"])
    return out


def _ezafe_object(pieces, words, keys, markers, carried):
    """A COMPOUND VERB WHOSE NOUN HOLDS A COMPLEMENT BY ITS EZAFE, THE OBJECT MARKER AFTER IT: «X-e … rā V» (بنای
    التماس و تضرع را گذاشت: بنا گذاشتن; فکر آینده را کرد: فکر کردن).  The entry's pieces before its verb side by
    side, the last carrying an ezafe (_ezafe_carried), one to four words of no verb and no stop after it, را, and the
    entry's verb at once: [chosen indices], each its own match."""
    noun, verb = pieces[:-1], pieces[-1]
    out = []
    n = len(noun)
    for k in range(len(words) - n - 2):
        last = k + n - 1
        if last not in carried or any(words[j].get("_stop") for j in range(k, last + 1)):
            continue

        def holds(j, p):
            f = words[j]["fold"]
            return p in keys[j] or f in (p + "ی", p + "\u200cی", p + "ِ")
        if not all(holds(k + i, p) for i, p in enumerate(noun)):
            continue
        if k > 0 and k - 1 in carried and not words[k - 1].get("_stop"):
            continue            # the noun is held by an ezafe before it: حسابِ کارِ خود را کرده is حساب کردن's, no کار
                                # کردن
        first = words[last + 1]
        if first.get("_name") or first.get("grammar") == "PRON" or first.get("upos") in ("PROPN", "PRON"):
            continue            # A PERSON AFTER THE EZAFE IS ITS NOUN'S OWNER, the noun a thing of theirs: دستِ رون را
                                # کشید (pulled Ron's hand, no دست کشیدن), جای او را گرفت, رویِ فیلچ را دیدند
        for r in range(last + 2, min(len(words) - 1, last + 6)):
            between = words[last + 1:r]
            if words[r]["fold"] not in markers:
                if words[r].get("_stop") or words[r]["fold"] in markers or _verbish(words[r]):
                    break
                continue
            if any(_verbish(x) or x.get("_stop") for x in between) or words[r].get("_stop"):
                break
            if verb in keys[r + 1]:
                out.append(tuple(range(k, k + n)) + (r + 1,))
            break
    return out


def _verbish(w):
    """A verb's form: by the parse where there is one, else every hit a verb written otherwise than its headword
    (تضرع, a noun some dictionaries list as «to implore», is none)."""
    if w.get("upos"):
        return w["upos"] in ("VERB", "AUX")
    hits = w.get("_hits") or ()
    return bool(hits) and all(h.get("pos") == "verb" for h in hits) and \
        all(lookup._fold(h.get("headword") or "", languages.get_or_default("fa")) != w["fold"] for h in hits)


def _a_place(w, L):
    """The dictionary's name entry for this word is a place (Barcelona: «the capital city of Catalonia»): «en
    Barcelona» is the preposition, not the personal article."""
    for h in w.get("_hits") or ():
        if (h.get("pos") or "") in NAME_POS and lookup._fold(h.get("headword") or "", L) == w["fold"]:
            senses = h.get("senses") or ()
            return bool(senses) and bool(PLACE_WORDS.search(senses[0] if isinstance(senses[0], str) else str(senses[0])))
    return False


# A NAME OF THE TRANSLATION HEARD IN THE SENTENCE (Tom: تام, Mary: ماری): the consonants each spells, in order
_AR_SOUND = {"ب": "b", "پ": "p", "ت": "t", "ط": "t", "ث": "s", "س": "s", "ص": "s", "ج": "j", "چ": "C", "ح": "h",
             "ه": "h", "خ": "x", "د": "d", "ذ": "z", "ز": "z", "ض": "z", "ظ": "z", "ر": "r", "ژ": "j", "ش": "S",
             "غ": "k", "ق": "k", "ف": "f", "ک": "k", "ك": "k", "گ": "g", "ل": "l", "م": "m", "ن": "n", "و": "v",
             "ی": "y", "ي": "y", "ى": "y"}
_LATIN_PAIRS = (("sch", "S"), ("sh", "S"), ("ch", "C"), ("kh", "x"), ("gh", "k"), ("th", "t"), ("ph", "f"),
                ("ck", "k"), ("qu", "kv"), ("x", "ks"), ("w", "v"), ("q", "k"), ("dj", "j"))


def _latin_sound(name):
    s = unicodedata.normalize("NFKD", name.casefold())
    s = "".join(c for c in s if c.isalpha() and c.isascii())
    for a, b in _LATIN_PAIRS:
        s = s.replace(a, b)
    out = []
    for i, c in enumerate(s):
        nxt = s[i + 1] if i + 1 < len(s) else ""
        if c in "aeiou" or (c == "y" and i) or (c == "h" and i):
            continue
        if c == "c":
            c = "s" if nxt in ("e", "i", "y") else "k"
        if out and out[-1] == c:
            continue        # Tommy: one m
        out.append(c)
    return out


def _script_sound(word):
    out = []
    for i, c in enumerate(word):
        if c in ("و", "ی", "ي", "ى") and i:
            continue        # a long vowel inside the word
        if c == "ه" and i == len(word) - 1 and i:
            continue        # the silent final ه
        if c in _AR_SOUND:
            out.append(_AR_SOUND[c])
    return out


def _heard(word, latin):
    """The word in an Arabic script sounds as the Latin name: the same consonants in the same order (a written
    doubled letter stays two: تمام is no Tom); g and j, k and g (George: جرج) are near enough."""
    a, b = _script_sound(word), _latin_sound(latin)
    if not a or len(a) != len(b):
        return False
    near = ({"g", "j"}, {"k", "g"}, {"z", "s"}, {"j", "z"})
    return all(x == y or {x, y} in near for x, y in zip(a, b))


def _own_hit(code, w, L):
    """A capital no bilingual dictionary has that the language's own dictionary has as a common word: its entry
    becomes the word's hit and lemma (Kuşpalazı: kuşpalazı, difteri).  False where none is installed."""
    got = _own_whole(code, lookup._bare(w["word"], L), {}, w.get("_token"))
    ws = got.get("words") or ()
    if not ws:
        return False
    w["_hits"] = ws[0]["hits"]
    w["lemmas"] = [ws[0]["hits"][0]["headword"]]
    w["_via"] = ws[0]["via"]
    return True


def _parts_known(code, w, L):
    """A word written in parts the dictionary has (Parlaient-ils: parler + ils), or in Turkish a stem and its
    endings (Zavallının), so no name for having a capital."""
    if code == "tr" and _tr_stem_hits(code, w["word"], None):
        return True
    bits = [b for b in re.split(r"[-‐'’]", lookup._bare(w["word"], L)) if len(b) > 1]
    return len(bits) > 1 and any(_looked_up(code, b, None).get("hits") for b in bits)


def _romanised(code, w):
    """A name's sound in Latin letters: the dictionary's transliteration of it whole, else of each character."""
    got = w.get("_spell") or ""
    if not got:
        bits = []
        for ch in w["word"]:
            hs = (_looked_up(code, ch, None).get("hits") or [])
            bits.append((hs[0].get("translit") or "") if hs else "")
        got = "".join(bits)
    return got


def _heard_latin(rom, latin):
    """The translation's name in a romanised name: its consonants in order inside the other's, the first the same
    or near (Tom in Tāngmǔ, Mary in Mǎlì, John in Yuēhàn)."""
    a, b = _latin_sound(rom), _latin_sound(latin)
    if not a or not b:
        return False
    near = ({"g", "j"}, {"k", "g"}, {"z", "s"}, {"j", "z"}, {"r", "l"}, {"j", "y"}, {"v", "f"}, {"b", "p"},
            {"t", "d"}, {"S", "s"}, {"C", "j"}, {"C", "S"})
    same = lambda x, y: x == y or {x, y} in near
    if not same(a[0], b[0]):
        return False
    k = 0
    for c in b:
        while k < len(a) and not same(a[k], c):
            k += 1
        if k == len(a):
            return False
        k += 1
    return True


def _names_spelled(code, words, latin, L):
    """A NAME IN CHARACTERS TAKES THE TRANSLATION'S SPELLING (汤姆: Tom, トム: Tom), where the translation's names
    are given and one sounds as it; each Latin name once, in order."""
    left = list(latin)
    for w in words:
        if not w.get("_name") or re.fullmatch(r"[A-Za-z'’\-]+", w["word"]):
            continue
        rom = _romanised(code, w)
        hit = next((n for n in left if _heard_latin(rom, n)), None)
        if hit:
            w["lemmas"] = [hit]
            left.remove(hit)


def _en_common_capital(code, words, i, L):
    """AN ENGLISH CAPITAL THAT IS AN ORDINARY WORD (en-tr group E: Said, War, Black kept as names and left untranslated):
      - after the, a or an: the capital's own common entry (the German language), or, where it has no name entry
        of its own spelled so, the small word (the Internet, the Earth); a name entry spelled so stays the name (the
        Japan sea, and so the War);
      - opening the sentence, where the look-up met a name first and the small word's first reading is no noun
        (Said: say; Black clouds: black): the small word, unless the parse calls it PROPN, or, with no parse or a
        noun's tag, a verb follows it (a name opening a sentence is its subject).
    The word then takes the small word's hits.  True when it is no name."""
    w = words[i]
    if not w["word"][:1].isupper() or w["word"].isupper() or not w["word"][1:2].islower():
        return False
    small = [h for h in _looked_up(code, w["word"].lower(), None).get("hits") or ()
             if (h.get("pos") or "") not in NAME_POS and
             not re.search(r"alternative|obsolete|misspelling", h.get("note") or "")]
    prev = words[i - 1] if i else None
    after_article = prev is not None and not prev["_stop"] and prev["fold"] in ("the", "a", "an")
    if not small and not (after_article and any((h.get("headword") or "") == w["word"] and
                                                (h.get("pos") or "") not in NAME_POS for h in w.get("_hits") or ())):
        return False
    opening = prev is None or prev.get("_cut") or re.search(r"[“\"«(]$", prev["word"]) or \
        not prev["word"][-1:].isalnum() and prev["_stop"]
    parse = w.get("_parse") or ()
    hits = w.get("_hits") or []
    if after_article:
        caps = [h for h in hits if (h.get("headword") or "") == w["word"] and (h.get("pos") or "") not in NAME_POS]
        if not caps and hits and (hits[0].get("pos") or "") in NAME_POS:
            return False            # (the dictionary's name first: the Japan Times, Hollywood, the Black Hand)
        if caps:
            small = caps            # (the German language, a Canadian girl: the capital's own adjective or noun)
        elif any((h.get("headword") or "") == w["word"] and (h.get("pos") or "") in NAME_POS and
                 not re.search(r"alternative|another spelling", h.get("note") or "") for h in hits):
            return False            # (a name entry spelled so: the Japan sea; so «the War» too, which the dictionary
                                    # cannot tell from it)
    elif opening:
        if not any((h.get("pos") or "") in NAME_POS for h in hits):
            return False            # (no name to be taken for)
        if (small[0].get("pos") or "") == "noun":
            return False            # (a name that is also a common noun stays the name: Tom, Rose, Will)
        tags = {pw.upos or "" for pw in parse}
        if "PROPN" in tags:
            return False
        if not tags or tags & {"NOUN", "X", ""}:
            nxt = words[i + 1] if i + 1 < len(words) else None
            if nxt is not None and not w["_stop"] and any((h.get("pos") or "") in ("verb", "aux")
                                                          for h in nxt.get("_hits") or ()):
                return False        # (a name opening the sentence, its subject: Rose came in, Tom left)
    else:
        return False
    w["_hits"] = small
    w["lemmas"] = list(dict.fromkeys([h["headword"] for h in small if h.get("headword")]))
    w["pos"] = small[0].get("pos") or ""
    return True


# ---------------------------------------------------------------------------------- the book's own names list
# THE BOOK'S NAMES, ONE MECHANISM FOR EVERY LANGUAGE, the differences as data (BOOK_NAME_SIGNS):
#   verbs     the verbs only a person does (saying, asking, thinking, teasing, laughing, crying, running, shouting,
#             smiling, answering, whispering), as the parse gives their lemma; the parse's subject of one of them acts
#   stems     (written forms, where the parse is not to be relied on) the verbs' stems a written form begins with,
#             followed by `endings` (Hindi कह: कहा, कही, कहने; Persian گفت: گفتند)
#   marker    the word written after a subject that acts (Hindi and Urdu ने)
#   opens     a word opening the clause (or after one of `openers`) with a verb of `stems` in the next words acts
#   verb_first  the verb stands before its subject (Arabic قالت لولو)
# What every language shares: the translation's capital inside a sentence that sounds as the word (_sounds_as: a
# Latin-script text by its letters, Devanagari by its romanisation, an Arabic script by its consonants, Japanese and
# Chinese by the analyzer's reading where it gives one), two acts and one capital.
_HI_ENDINGS = ("ा", "ी", "े", "ीं", "ता", "ती", "ते", "तीं", "ना", "नी", "ने", "कर", "ो", "ें", "ूँ", "ूं", "ेगा",
               "ेगी", "ेंगे", "ोगे", "ोगी", "या", "यी", "ये", "ई", "ए", "")
_HI_VERBS = ("कह", "बोल", "पूछ", "सोच", "छेड़", "दौड़", "हँस", "हंस", "रो", "मुस्कुरा", "मुस्करा", "चिल्ला", "देख", "सुन",
             "समझ", "लग", "पुकार", "डाँट", "डांट", "झिड़क", "मना", "रुला")
_FA_VERBS = ("گفت", "گو", "پرسید", "پرس", "اندیشید", "اندیش", "خندید", "خند", "گریست", "گری", "دوید", "دو",
             "نگریست", "نگر", "نالید", "نال", "فریاد", "جواب", "زمزمه")
BOOK_NAME_SIGNS = {
    "hi": {"verbs": _HI_VERBS, "stems": _HI_VERBS, "endings": _HI_ENDINGS, "marker": ("ने",),
           "opens": True, "openers": ("और", "तो", "फिर", "पर", "तब"),
           "not_before": ("का", "के", "की", "को", "से", "में", "पर", "तक", "वाला", "वाली", "वाले")},
    "ur": {"verbs": ("کہ", "بول", "پوچھ", "سوچ", "چھیڑ", "دوڑ", "ہنس", "رو", "مسکرا", "چلا", "دیکھ", "سن", "سمجھ"),
           "stems": ("کہ", "بول", "پوچھ", "سوچ", "چھیڑ", "دوڑ", "ہنس", "رو", "مسکرا", "چلا", "دیکھ", "سن", "سمجھ"),
           "endings": ("ا", "ی", "ے", "یں", "تا", "تی", "تے", "نا", "نی", "نے", "کر", "و", "یا", "ئی", "ئے", ""),
           "marker": ("نے",), "opens": True, "openers": ("اور", "تو", "پھر", "تب"),
           "not_before": ("کا", "کے", "کی", "کو", "سے", "میں", "پر", "تک", "والا", "والی", "والے")},
    "fa": {"verbs": _FA_VERBS, "stems": _FA_VERBS, "prefixes": ("نمی\u200c", "می\u200c", "نمی", "می", "ن", "ب"),
           "endings": ("", "م", "ی", "یم", "ید", "ند", "د", "ه"), "opens": True, "openers": ("و",), "within": 4},
    "ar": {"verbs": ("قال", "سأل", "ظن", "فكر", "ضحك", "بكى", "صاح", "صرخ", "أجاب", "ابتسم", "همس", "ركض", "جرى",
                     "نادى", "رد"), "verb_first": True},
    "en": {"verbs": ("say", "ask", "think", "tease", "laugh", "cry", "weep", "run", "shout", "smile", "answer", "reply",
                     "whisper", "murmur", "exclaim", "sigh", "nod", "grin")},
    "de": {"verbs": ("sagen", "fragen", "denken", "necken", "lachen", "weinen", "laufen", "rennen", "rufen",
                     "schreien", "lächeln", "antworten", "flüstern", "murmeln", "seufzen", "nicken")},
    "fr": {"verbs": ("dire", "demander", "penser", "taquiner", "rire", "pleurer", "courir", "crier", "sourire",
                     "répondre", "murmurer", "chuchoter", "soupirer", "s'écrier")},
    "es": {"verbs": ("decir", "preguntar", "pensar", "bromear", "reír", "llorar", "correr", "gritar", "sonreír",
                     "responder", "contestar", "susurrar", "murmurar", "suspirar")},
    "ca": {"verbs": ("dir", "preguntar", "pensar", "riure", "plorar", "córrer", "cridar", "somriure", "respondre",
                     "contestar", "xiuxiuejar", "murmurar", "sospirar")},
    "it": {"verbs": ("dire", "chiedere", "domandare", "pensare", "ridere", "piangere", "correre", "gridare", "urlare",
                     "sorridere", "rispondere", "sussurrare", "mormorare", "sospirare")},
    "tr": {"verbs": ("de", "demek", "söyle", "söylemek", "sor", "sormak", "düşün", "düşünmek", "gül", "gülmek", "ağla",
                     "ağlamak", "koş", "koşmak", "bağır", "bağırmak", "gülümse", "gülümsemek", "yanıtla", "yanıtlamak",
                     "fısılda", "fısıldamak")},
    "ja": {"verbs": ("言う", "いう", "聞く", "尋ねる", "思う", "考える", "笑う", "泣く", "走る", "叫ぶ", "答える", "微笑む",
                     "ささやく", "囁く"),
           # a name's own script: a katakana run of three or more no entry has whole, in two sentences or more, is a
           # name for the book (ジョバンニ, カムパネルラ; ラップ, a headword, needs another witness)
           "name_run": "[\u30a1-\u30fa\u30fc]{3,}",
           # a run that IS a headword (ラップ «wrap», «rap») is a name only with a title after it in one sentence or
           # more (トック君); という «called» is no sign (リアリズムという: «realism» became a name)
           "name_after": ("さん", "君", "くん", "様", "さま", "ちゃん", "氏")},
    "zh": {"verbs": ("说", "說", "问", "問", "想", "笑", "哭", "跑", "喊", "叫", "回答", "答", "微笑", "低声")},
}


BOOK_NAME_HEARD_ALONE = 3     # the translation's capitals alone, for a language with no BOOK_NAME_SIGNS
BOOK_NAME_RUN = 2             # sentences a name_run must recur in (a sign's "name_run": the script names are written in)


def _book_tokens(L, sentence, a):
    """The sentence's words: the analyzer's where it gives them (a script with no spaces), else by the spaces."""
    if a is not None and getattr(a, "tokens", None):
        return [t.surface for t in a.tokens if re.search(r"\w", t.surface or "")]
    if not L.spaced:
        got = lookup._cutter_words(sentence, L)     # no spaces to go by: the line's cutter's words, where installed
        if got:
            return [w for w in got if re.search(r"\w", w)]
    return re.findall(r"[^\s\-–—.,;:!?؟،\"“”«»()\[\]।|‘’]+", sentence)


def _stem_form(sign, L, token):
    """A written form of one of the signs' verbs (कहा, بولی, گفتند, قالت)."""
    f = lookup._fold(token, L)
    if L.code == "ar":
        f = re.sub("^[وف]", "", lookup._bare(f, L))
        return any(f in (v, v + "ت", v + "وا", v + "ت") or (len(v) == 3 and f in ("ي" + v[1:], "ت" + v[1:]))
                   for v in sign.get("verbs", ()))
    for pre in sorted(sign.get("prefixes", ()), key=len, reverse=True) + [""]:
        if pre and not f.startswith(pre):
            continue
        g = f[len(pre):]
        if any(g == v + e for v in sign.get("stems", ()) for e in sign.get("endings", ("",))):
            return True
    return False


def _sounds_as(L, word, latin, reading=""):
    """The text's word sounds as the translation's Latin name, the same for every language by its consonants in
    order: a Latin-script word by its own letters, Devanagari by its romanisation, Japanese and Chinese by the
    analyzer's reading (romanised) where it gives one, an Arabic script as the names' rule hears it (_heard).  One
    consonant of slack on a name of four or more (विश्वमोहन: Vishwamohan, Vishwasmohan, Vishwamon)."""
    if L.script in ("arabic",) or (L.dir == "rtl" and L.script != "hebrew"):
        return _heard(lookup._fold(word, L), latin)
    if L.script == "devanagari":
        import translit
        rom = translit.deva_to_iast(word) or ""
    elif re.search(r"[A-Za-zÀ-ɏ]", word):
        rom = word
    else:
        rom = reading or ""
    a = [c.lower() for c in _latin_sound(rom)]
    b = [c.lower() for c in _latin_sound(latin)]
    if len(a) < 2 or not b:
        return False
    if a == b:
        return True
    if min(len(a), len(b)) < 4 or abs(len(a) - len(b)) > 1:
        return False
    import difflib
    m = difflib.SequenceMatcher(None, a, b)
    return sum(x.size for x in m.get_matching_blocks()) >= max(len(a), len(b)) - 1


def _mid_capitals(translation):
    """The capitalised words inside the translation's sentences, never one opening a sentence or a quotation
    (Faizhu is sitting next to Sona: Sona; «Visva - mohan» is one name)."""
    t = re.sub(r"\b([A-Z][a-z]+)\s*-\s*([a-z]+)\b", r"\1\2", translation or "")
    out = []
    for m in re.finditer(r"[A-Z][A-Za-z'’]+", t):
        before = t[:m.start()].rstrip()
        if not before or before[-1] in ".!?\"“”«»‘'(:;—–-":
            continue
        out.append(m.group(0))
    return out


def _acts(L, sign, toks, folds, a, verbs, gram):
    """The words of one sentence that do what only a person does, by the parse and by the signs' places."""
    did = set()
    if a is not None:
        ids = {x.id: x for t in a.tokens for x in (list(t.syntax or ()) or list(t.words or ()))}
        for t in a.tokens:
            for x in list(t.syntax or ()) or list(t.words or ()):
                h = ids.get(x.head)
                if (x.relation or "").startswith("nsubj") and (x.upos or "") in ("NOUN", "PROPN", "X") and h is not None \
                        and any(lookup._fold(p, L) in verbs for p in re.split("#", lookup._bare(h.lemma or "", L))):
                    did.add(lookup._fold(t.surface, L))
    markers = {lookup._fold(m, L) for m in sign.get("marker", ())}
    not_before = {lookup._fold(m, L) for m in sign.get("not_before", ())}
    openers = {lookup._fold(m, L) for m in sign.get("openers", ())}
    within = sign.get("within", 7)
    for k, f in enumerate(folds):
        if f in gram or len(f) < 2:
            continue
        nxt = folds[k + 1] if k + 1 < len(folds) else ""
        later = toks[k + 1:k + 1 + within]
        if sign.get("verb_first") and k and _stem_form(sign, L, toks[k - 1]):
            did.add(f)
        if (markers and nxt in markers) or (sign.get("opens") and (k == 0 or folds[k - 1] in openers)
                                             and nxt not in not_before):
            if any(_stem_form(sign, L, x) for x in later):
                did.add(f)
    return did


def book_names(code, sentences, analysis="auto", evidence=False):
    """THE BOOK'S OWN NAMES LIST, written by one pass over the book before it is glossed (the coordinator's rule after
    the Hindi read on 21a766a2: सोना is Sona, not «gold», through the whole book), the same mechanism for every
    language with the differences as data (BOOK_NAME_SIGNS).  `sentences`: the book's sentences, each a string or
    (sentence, its translation).  A word is a name for the whole book where, in two sentences or more, it does what
    only a person does (the parse's subject of a verb of saying, asking, thinking, laughing, running...; the language's
    own places: Hindi's ने, the verb before its subject in Arabic) AND in one sentence or more the translation writes
    it with a capital inside a sentence in a spelling that sounds as it.  A vocative is no evidence (भौजी).  The list
    goes to `units(..., names=)` for every sentence of the book; it is the caller's to keep per book and per video.
    Returns the names as the text writes them, folded (evidence=True: every word with a sign, {word: {"acts": n,
    "heard": n, "name": bool}})."""
    L = languages.get_or_default(code)
    sign = BOOK_NAME_SIGNS.get(L.code, {})
    verbs = {lookup._fold(v, L) for v in sign.get("verbs", ())}
    gram = grammar_words(code)
    acts, heard, runs, seen, signed = {}, {}, {}, {}, set()
    run = re.compile(sign["name_run"]) if sign.get("name_run") else None
    capped = set()          # (a cased script: the words the book itself writes with a capital inside a sentence)
    cased = L.code.split(".")[0] not in ("fa", "ar", "hi", "ja", "zh", "ur", "ps")
    for item in sentences:
        sentence, translation = (item, None) if isinstance(item, str) else (item[0], item[1] if len(item) > 1 else None)
        if not sentence:
            continue
        a = _analysis(code, sentence, analysis)
        toks = _book_tokens(L, sentence, a)
        folds = [lookup._fold(t, L) for t in toks]
        if cased:
            for t, f in zip(toks, folds):
                if t[:1].isupper() and any(_inside(sentence, m.start()) for m in re.finditer(re.escape(t), sentence)):
                    capped.add(f)
        for f in _acts(L, sign, toks, folds, a, verbs, gram):
            acts[f] = acts.get(f, 0) + 1
        if run is not None:
            here = {}
            for t in toks:
                m = run.match(t)
                rest = t[m.end():] if m else None
                if m and (rest == "" or rest in sign.get("name_after", ())):   # (the cutter keeps ラップさん whole)
                    name = m.group(0)
                    titled = bool(rest) or any(sentence[k + len(name):].startswith(x) for x in sign.get("name_after", ())
                                               for k in [x.start() for x in re.finditer(re.escape(name), sentence)])
                    here[lookup._fold(name, L)] = (name, here.get(lookup._fold(name, L), (name, False))[1] or titled)
            for f, (name, titled) in here.items():
                if f in gram:
                    continue
                if not lookup.known(code, name):
                    runs[f] = runs.get(f, 0) + 1
                else:
                    seen[f] = seen.get(f, 0) + 1
                    if titled:
                        signed.add(f)
        if translation:
            caps = _mid_capitals(translation)
            readings = {}
            if a is not None:
                for t in a.tokens:
                    r = getattr(t, "reading", "") or ""
                    readings[t.surface] = r
            for t, f in zip(toks, folds):
                if f not in gram and any(_sounds_as(L, t, c, readings.get(t, "")) for c in caps):
                    heard[f] = heard.get(f, 0) + 1
    # A NAME: two acts and one capital heard; or, in every language (and alone where it has no signs yet), the
    # translation's capital heard in three sentences or more, never on a word the dictionary gives a common meaning
    # first (francese, «French», is heard as French in every sentence).  (Measured: Tatoeba's ماري, توم, مری act once
    # each and are heard 6 to 10 times; r21's three Hindi books have no word heard three times, so nothing is added there.)
    def named(f):
        if cased and f not in capped:
            return False        # a cased script writes its names with a capital: one the translation alone gives a
                                # common word is none (l'oncle Ventura, «Uncle Ventura»: oncle)
        if sign and acts.get(f, 0) >= 2 and heard.get(f, 0) >= 1:
            return True
        if runs.get(f, 0) >= BOOK_NAME_RUN or (f in signed and seen.get(f, 0) >= BOOK_NAME_RUN):
            return True
        if heard.get(f, 0) < BOOK_NAME_HEARD_ALONE:
            return False
        hits = (_looked_up(code, f, None) or {}).get("hits") or []
        return not _common_referent(hits, f[:1].upper() + f[1:], L) and not _common_referent(hits, f, L)
    every = {f: {"acts": acts.get(f, 0), "heard": heard.get(f, 0), "name": named(f)} | (
        {"run": runs[f]} if f in runs else {}) for f in set(acts) | set(heard) | set(runs) | signed}
    return every if evidence else sorted(f for f, e in every.items() if e["name"])


def _inside(sentence, at):
    """Does the word at `at` stand inside its sentence: after a word, with no sentence's end, quote or dialogue's
    dash just before it (Ventura in «amb l'oncle Ventura», not «-Mireu» nor a sentence's first word)?"""
    before = sentence[:at].rstrip()
    return bool(before.strip(" \"'“«—–-¿¡(")) and not re.search(r"[.!?…:;«\"“‘(¡¿—–]$|(^|\s)-$", before)


# A CAPITAL WITH A COMMON MEANING (S-day-names): the dictionary's first sense for it names a day, a month, a language,
# a people or a festival.  Every dictionary's senses are written in English, so the one list serves every language.
_COMMON_REFERENT = re.compile(
    r"\b(day of the week|month of the|(the )?\w+ month\b|\blanguage\b|\bdialect\b|festival|holiday|\bfeast\b|"
    r"\bfeast day\b|christmas|easter|ramadan|nowruz|diwali|\b(native|inhabitant|citizen|resident)s? of\b|"
    r"\bpeople of\b|\bperson from\b|of or (pertaining|relating) to (the )?\w+ (people|language)|"
    r"\bnationality\b|weekday|new year)", re.I)
_PERSON_OR_PLACE = re.compile(r"(given name|surname|family name|nickname|\bcity\b|\btown\b|\bcountry\b|"
                              r"\bcapital\b|\bisland\b|\briver\b|\bstate\b|\bprovince\b|\bregion\b)", re.I)


def _common_referent(hits, word, L):
    """The word's first entry spelled as it (case aside) gives a common meaning first: January, June (the month
    before the girl's name), English, Monday, Navidad, Natale.  A person or a place stays a name (Mary, Paris)."""
    exact = [h for h in hits if (h.get("headword") or "") == word]     # Natale's own entry, after natale's
    if exact:
        first = ((exact[0].get("senses") or [""])[0] or "")
        if _PERSON_OR_PLACE.search(first.split(",")[0].split(";")[0]) or \
                re.match(r"(alternative|obsolete|archaic)?\s*(form|spelling) of\b", first, re.I):
            return False        # its first entry a person or a place (Green, a surname), or a pointer (Miami)
    if word[:1].isupper() and any((h.get("pos") or "") == "adj" for h in exact):
        return True             # a capitalised adjective: a people's, a language's (English, French)
    for h in exact[:3] or hits[:2]:
        if lookup._fold(h.get("headword") or "", L) != lookup._fold(word, L):
            continue
        senses = h.get("senses") or []
        first = senses[0] if senses else ""
        if _PERSON_OR_PLACE.search(first.split(",")[0].split(";")[0]):
            return False
        if any(_COMMON_REFERENT.search(x) for x in senses[:2]):
            return True         # (Navidad: «Nativity» first, «Christmas; the feast day» second)
    return False


def _names(code, words, R, L, gram, known=None):
    """WHICH WORDS ARE NAMES (هری, دامبلدور, Maria): marked `_name` "sure" or "guess", their lemma the word itself,
    their look-up's peel dropped.  A word that is whole in no dictionary and peels only to a grammar word plus an
    ending (هری: هر + ی, "a every") is not that grammar word: it is a name, a guess.  The witnesses that make it
    sure: the analyzer's PROPN, a title before it (the recipe's `titles`: پروفسور, signor) or after it (`titles_after`:
    Ali Bey), the dictionary's own name entry, the caller's `known` (a word recurring as a name through the book)."""
    titles = {lookup._fold(x, L) for x in R.get("titles") or ()}
    after = {lookup._fold(x, L) for x in R.get("titles_after") or ()}
    # the caller's names: the book's recurring ones in the sentence's script, and the translation's, in Latin
    # letters, heard by their sound where the sentence's script is Arabic (Tom: تام)
    known_latin = [x for x in known or () if re.fullmatch(r"[A-Za-zÀ-ÿ'’\-]+", x or "")]
    if L.script != "latin":
        # (a Latin word the sentence writes itself, in another script, is its own text, never a name to hear in
        # it: Tatoeba's transliteration in brackets «(Bastani …)» is بستنی, ice cream, whatever the translation
        # copies of it)
        own = {w["word"].casefold() for w in words if re.fullmatch(r"[A-Za-zÀ-ÿ'’\-]+", w["word"])}
        known_latin = [x for x in known_latin if x.casefold() not in own]
        known = [x for x in known or () if not re.fullmatch(r"[A-Za-zÀ-ÿ'’\-]+", x or "")] + known_latin
    latin = known_latin if L.code in ("fa", "ar", "ur", "ps") else []
    known = {lookup._fold(x, L) for x in known or () if x not in latin}
    if latin:
        known |= {w["fold"] for w in words if any(_heard(w["fold"], n) for n in latin)}
    if L.script == "devanagari" and known_latin:
        # (Devanagari: the word's sound in Latin letters, its consonants in order, as the translation's name:
        # सोना is Sona, दुलारे Dulare or Dulaire -- the common words gold and caressed where the translation names
        # nobody so)
        import translit
        for w in words:
            got = _latin_sound(translit.deva_to_iast(w["word"]) or "")
            if len(got) >= 2 and any(got == _latin_sound(n) for n in known_latin):
                known.add(w["fold"])
    cased = L.code not in ("fa", "ar", "hi", "ja", "zh", "ur", "ps")
    nouns_capped = bool(R.get("capital_nouns"))     # German: every noun has its capital, no name's witness
    for i in range(len(words) - 1):
        # (a name of the book's list written in two words: विश्व मोहन is the book's विश्वमोहन)
        a, b = words[i], words[i + 1]
        if not a["_stop"] and a["fold"] + b["fold"] in known and a["fold"] not in known:
            known |= {a["fold"], b["fold"]}
    for i, w in enumerate(words):
        if L.code == "en" and w["fold"] not in known and _en_common_capital(code, words, i, L):
            continue
        if (w.get("_via") or "").startswith("elided ("):
            continue            # (an elided word the language's table knows is its full word, never a name: J’, C’)
        hits = w.get("_hits") or []
        same = [h for h in hits if lookup._fold(h.get("headword") or "", L).replace(lookup.NUQTA, "") ==
                w["fold"].replace(lookup.NUQTA, "")]       # (दिमाग is दिमाग़, the same word: no name for the nuqta)
        if not L.spaced and hits and not same and (
                (lookup.cut_name(w["word"]) and not lookup.known(code, w["word"]) and
                 not all((h.get("pos") or "") == "num" for h in hits))
                or (lookup.cut_lemma(w["word"]) and all((h.get("pos") or "") in NAME_POS for h in hits))):
            # the cutter's word found only by a piece of it: a name the cutter tags that no entry has whole, its piece
            # no figure (二十歩 «twenty steps», which SudachiPy tags a surname, stays 二十)
            # (ジョバンニ: no ジョ; カムパネルラ: no カム, カメラ), or a word
            # the cutter lemmatises whose only hits are a piece's names (ありません: no ありま, 有馬) -- the piece
            # is no lemma of it
            hits = w["_hits"] = []
            w["lemmas"] = []
        via = w.get("_via") or ""
        # whole: as written, or with only its vowel marks taken off (گُفت is گفت, a form of گفتن)
        whole = bool(same) or (bool(hits) and (via in ("", "as written") or via.startswith("without the marks")
                                                or "zir on the last letter" in via)) or \
            w["fold"].lower() in (R.get("with_pronoun") or {})
        # (a comitative pronoun the recipe names whole, onunla: o + with, is whole however the look-up reached it:
        # tr's reduction rules take -nunla off, and the capital opening the sentence made it a guessed name)
        named = [h for h in hits if (h.get("pos") or "") in NAME_POS]
        # the grammar word plus an ending (هری: هر + ی), not another spelling of it (رو, spoken را)
        # (a word with a joiner or a written ezafe is a grammar word with its ezafe, never a name: همه‌یِ)
        orphan = bool(hits) and not whole and "\u200c" not in w["word"] and \
            not w["word"].endswith(("\u0650", "\u0654")) and \
            not any(w["fold"] == lookup._fold(h.get("headword") or "", L) + cl for h in hits
                    for cl in R.get("clitics") or ()) and all(
            lookup._fold(h.get("headword") or "", L) in gram and w["fold"] != lookup._fold(h.get("headword") or "", L)
            and w["fold"].startswith(lookup._fold(h.get("headword") or "", L)) for h in hits)
        # A WORD THE PARSE KEEPS WHOLE that the dictionary reads only as spoken Persian, on a written page (تام:
        # the parse's noun تام, the look-up's spoken تا + م «my fold»): a name, a guess, where it stands as a
        # subject, an object or a name's part and the spoken pass's stem is a conjunction, which takes no clitic
        # (پام stays پا + م, «my foot»)
        stems = {lookup._fold(((h.get("spoken") or {}).get("parts") or [""])[0], L) for h in hits}
        if L.code == "fa" and not whole and via.startswith("by reading it as spoken") and \
                w.get("_register", "written") != "spoken" and \
                any(gram.get(x, {}).get("class") in ("CONJ", "CCONJ", "SCONJ") for x in stems) and (any(
                (pw.lemma or "") == w["word"] and (pw.upos or "") in ("NOUN", "PROPN") and
                (pw.relation or "") in ("nsubj", "nsubj:pass", "obj", "flat", "conj")
                for pw in w.get("_parse") or ()) or (
                not w.get("_parse") and (i == 0 or words[i - 1]["_stop"] or words[i - 1]["fold"] == "و"))):
            own = (_own_whole(code, lookup._bare(w["word"], L), {}, w.get("_token")).get("words") or [{}])[0].get("hits") or []
            if own and (own[0].get("pos") or "") == "noun" and \
                    lookup._fold(own[0].get("headword") or "", L).replace(" ", "\u200c") == w["fold"].replace(" ", "\u200c") \
                    and _own_hit(code, w, L):
                w["pos"] = "noun"
                continue        # the language's own dictionary has it whole as a noun: that word (تابلو, signboard),
                                # no name (تام, «complete» there, an adjective, stays Tom)
            orphan = True       # (with no parse: where a subject stands, opening the sentence or after و)
        # (the parse's PROPN on a word the dictionary has as a pronoun or another closed word is the parse's slip:
        # मेरी before केन is "my", not Mary)
        propn = any((pw.upos or "") == "PROPN" for pw in w.get("_parse") or ()) and \
            not any((h.get("pos") or "") in CLOSED_POS for h in hits)
        if not L.spaced and not hits and re.fullmatch(r"[A-Z][a-z][A-Za-z'’\-]*", w["word"]):
            propn = True        # a capitalised Latin word no dictionary has, in an unspaced sentence (Tim, Tatoeba)
        if not L.spaced and lookup.cut_name(w["word"]) and not any((h.get("pos") or "") in CLOSED_POS for h in hits):
            propn = True        # the line's cutter tagged it a name (ブルック 固有名詞, 海吉拉 nr)
        if w["fold"] in (R.get("possessives") or {}):
            continue
        prev = words[i - 1] if i else None
        nxt = words[i + 1] if i + 1 < len(words) else None
        titled = (prev is not None and prev["fold"] in titles and not prev["_stop"]) or \
            (nxt is not None and nxt["fold"] in after and not w["_stop"])
        unknown = not hits or orphan
        if cased and not w["word"][:1].isupper():
            if not (w["fold"] in known):
                continue        # a name in a cased script has its capital
        if w["fold"] in gram and not orphan:
            continue
        if w["fold"] not in known and _common_referent(hits, w["word"], L):
            continue            # a day, a month, a language, a people, a festival: a word with its meaning (June)
        # in a cased script, a capital inside the sentence that the dictionary has as a name, spelled so (Roma,
        # Rossi): its name entry, whatever comes first in the look-up's order
        cap_named = cased and i > 0 and not prev["_stop"] and w["word"][:1].isupper() and \
            any((h.get("headword") or "") == w["word"] for h in named)
        if nouns_capped and named and len(named) < len(hits):
            # (German: a noun is no name because the dictionary also has a surname Haus)
            cap_named, named = False, []
        # a capital the dictionary has as a name, spelled so, where its first reading is another word's spelling
        # (Mary: no marry)
        cap_named = cap_named or (cased and w["word"][:1].isupper() and hits and named and not nouns_capped and
                                  (hits[0].get("headword") or "").casefold() != w["word"].casefold() and
                                  any((h.get("headword") or "") == w["word"] for h in named))
        # (where there are no capitals, the parse's PROPN alone never makes a name of a word the dictionary has as
        # written, its own headword or another's spelling: भौजी, भौजाई's, is «sister-in-law»; the book's list does)
        dict_word = bool(same) or (not cased and whole)
        # A PARSE'S PROPN IS A NAME'S WITNESS only where neither the word nor any lemma the look-up gives it is a
        # common word of the dictionary: the word as written or a form of it the form table lists (Himbeeren:
        # Himbeere's plural, which UDPipe calls PROPN), or the analyzer's lemma, a headword of the dictionary that
        # is no name.  A word the dictionary also has as a name keeps the parse's witness (named, below)
        # (an opening sign before it: a quote, ¡ ¿, a bracket, the dialogue's dash, -Mireu.-)
        signed_open = w.get("_char_before", "") in "—–«\"“‘'¡¿(" or bool(w.get("_dash_before")) or \
            (prev is not None and prev["word"] in ("—", "–", "«", "\"", "“", "¡", "¿", "("))
        opens = i == 0 or prev is None or prev["_stop"] or signed_open or \
            (len(w["word"]) > 1 and w["word"].isupper())         # (a heading in capitals: EGUA, JUTGE)
        common = dict_word or (whole and any((h.get("pos") or "") not in NAME_POS and _form_fits(h, w)
                                             for h in hits)) or \
            (propn and _parse_lemma_common(code, w, L))
        # (only where the capital says nothing: no capitals, a sentence or a quote it opens, a language that writes
        # its nouns with one: Denkst, Lavori, Venís, Himbeeren; inside a sentence a capital is the stronger witness,
        # seu Tirá, Joskins, Day's Lock: 6 of 11 demoted there were names, blind read 2026-12-25)
        common = common and (opens or bool(nouns_capped))
        # a name written onto another name with a hyphen is one name with it, whatever the
        # dictionary has (Hohen-Cremmen: no «hoch»)
        hyphened = cased and any(
            x is not None and (x is nxt and nxt.get("_char_before") == "-" and not nxt.get("_dash_before") or
                               x is prev and w.get("_char_before") == "-" and not w.get("_dash_before")) and
            x["word"][:1].isupper() and
            (any((pw.upos or "") == "PROPN" for pw in x.get("_parse") or ()) or
             not _looked_up(code, x["word"], None).get("hits"))
            for x in (prev, nxt))       # (the other half a name too: the parse's, or a capital no dictionary has)
        # A SCRIPT WITHOUT CAPITALS keeps the parse's name as before (a word the dictionary has is no name, unless
        # it also has the name): the parse alone gave 9 right to 7 wrong there (कलुआ, बरकतउल्ला names, मालती,
        # गुल words both ways), under the bar; a sign beyond the parse (a title, the book's list, a recurrence) is
        # a later item.  The property is the script's (no case), no language's
        if cased:
            propn = propn and (not common or bool(named) or hyphened)
        else:
            propn = propn and (not dict_word or bool(named))
        parse_sure = propn
        sure = parse_sure or (titled and unknown) or cap_named or \
            bool(named and named[0] is hits[0] and ((cased and not nouns_capped) or len(named) == len(hits))) or \
            w["fold"] in known
        # (with no capitals a name entry first is a witness only where the dictionary has nothing else: آمد is
        # آمدن's past before it is Amed)
        # beside a name: a word whole in no dictionary (هری پاتر: پاتر is no پا + تر), or in a cased script a
        # capital inside the sentence that the dictionary has only in lower case (Maria Rossi, il signor Bianchi)
        # (never across an opening sign: en València- ¡Mireu is València alone)
        beside = prev is not None and prev.get("_name") and not prev["_stop"] and not signed_open
        # WHY IT IS A NAME (the unit's name_by), the first witness of: the dictionary's name entry, a title, the
        # analyzer, beside another name, the caller's names (the translation's capitals), else a guess
        why = "entry" if (cap_named or bool(named and named[0] is hits[0] and
                                            ((cased and not nouns_capped) or len(named) == len(hits)))) else \
            "title" if titled else "propn" if propn else ""        # (propn: the parse's, as weighed above)
        inner_cap = cased and i > 0 and not prev["_stop"] and not signed_open and w["word"][:1].isupper() and \
            not named \
            and not any((h.get("headword") or "")[:1].isupper() for h in hits) and not (nouns_capped and hits)
        # (where there are no capitals, only a word the dictionary has nothing for: دستش, توی beside هری are words)
        plain = "\u200c" not in w["word"] and not w["word"].endswith(("\u0650", "\u0654"))
        if w["fold"] in titles or re.split(r"['’]", w["fold"])[0] in titles | after:
            continue            # a title is none (Sayın, Bey'e)
        # (a letter's short name after an abbreviation written with its sign: डी० एस पी, D.S.P., no पीना «drink»)
        abbrev = beside and not cased and len(w["word"]) <= 2 and any("\u0970" in x["word"] or "०" in x["word"]
                                                                      for x in words[max(0, i - 3):i])
        if beside and not cased and prev["fold"] in known and w["fold"] not in known and not propn and not abbrev:
            beside = False      # beside a name of the book's list only another of its names or the parse's (هری پاتر
                                # is heard in the translation's Harry Potter): ماری گقت, سامي المزيد stay apart
        if beside and ((not whole and (cased or ((not hits or orphan) and (prev["_name"] == "sure" or plain))))
                       or inner_cap or abbrev):
            sure = sure or prev["_name"] == "sure"
            why = why or "beside"
        elif inner_cap and titled:
            sure = True
        elif not (sure or orphan or inner_cap) and cased and not nouns_capped and not hits and \
                len(w["word"]) > 1 and w["word"][:1].isupper() and not _parts_known(code, w, L) and \
                _own_hit(code, w, L):
            continue            # an own dictionary has it as a common word: a word with that definition (Kuşpalazı)
        elif not (sure or orphan or inner_cap or propn or (cased and not nouns_capped and not hits and len(w["word"]) > 1
                                                    and w["word"][:1].isupper() and not _parts_known(code, w, L))
                  or (L.code == "tr" and re.fullmatch(r"[A-ZÇĞİÖŞÜ][^\s'’]*['’][a-zçğıöşü]+", w["word"]))):
            # (a capital no dictionary has at all, even opening the sentence: Tom, Taro; a guess; Turkish writes a
            # name's endings after an apostrophe: Tom'un, Avustralya'da)
            continue
        w["_name"] = "sure" if sure else "guess"
        w["_name_by"] = why or ("names" if w["fold"] in known else "guess")
        w["lemmas"] = [re.split(r"['’]", lookup._bare(w["word"], L))[0] or w["word"]]     # Dadaruh'a: Dadaruh
        w["_spell"] = " ".join(h.get("translit") or "" for h in hits[:1]).strip()
        w["_hits"] = named
        w["pos"] = "name"
        w["grammar"], w["never_gloss"] = "", False
    if not L.spaced and known_latin:
        _names_spelled(code, words, known_latin, L)


CLOSED_POS = ("pron", "det", "postp", "prep", "conj", "particle", "article")


CASE_OF_RELATION = {"nsubj": "nominative", "nsubj:pass": "nominative", "obj": "accusative", "iobj": "dative"}
_NOTE_CASES = ("nominative", "accusative", "dative", "genitive", "instrumental", "locative", "ablative", "vocative")


def _form_fits(h, w):
    """Can the form the form table names stand where the parse puts the word: a form whose note names only cases
    none of which the parse's relation takes is another word's (Holmes as a subject: no genitive of Holm)."""
    cases = {c for c in _NOTE_CASES if c in (h.get("note") or "")}
    want = {CASE_OF_RELATION.get(pw.relation or "") for pw in w.get("_parse") or ()} - {None}
    return not cases or not want or bool(cases & want)


# a parse's class that names a common word, never a name's (PROPN) nor an unread one (X)
COMMON_UPOS = ("NOUN", "ADJ", "VERB", "ADV")


def _parse_reads_common(code, w, L):
    """Does the parse read the word as a common word the dictionary has: a reading of COMMON_UPOS whose lemma, bare of
    its vowel marks, the look-up finds as a word that is no name (الفضائل: NOUN فَضِيلَة, virtue)?  Where the parse
    also reads it PROPN, no."""
    tok = w.get("_token")       # the syntax's reading and the token's own (its morphology: فَضِيلَة)
    ps = list(w.get("_parse") or ()) + list(getattr(tok, "words", ()) or ())
    if any((pw.upos or "") == "PROPN" for pw in ps):
        return False
    for pw in ps:
        if (pw.upos or "") in COMMON_UPOS and pw.lemma:
            lem = "".join(ch for ch in unicodedata.normalize("NFC", pw.lemma) if unicodedata.category(ch) != "Mn")
            if len(lookup._fold(lem, L)) >= 2 and any((h.get("pos") or "") not in NAME_POS
                                                    for h in _looked_up(code, lem, None).get("hits") or ()):
                return True
    return False


def _parse_lemma_common(code, w, L):
    """Is a lemma the analyzer gives the word a headword of the dictionary that is no name (Himbeeren: Himbeere)."""
    lems = {pw.lemma for pw in w.get("_parse") or () if pw.lemma}
    lems = {x for lem in lems for x in lem.split("|")} - {w["word"]}
    for lem in lems:
        for h in _looked_up(code, lem, None).get("hits") or ():
            if lookup._fold(h.get("headword") or "", L) == lookup._fold(lem, L) and \
                    (h.get("pos") or "") not in NAME_POS + ("character",):
                return True
    return False
UPOS_POS = {"VERB": ("verb",), "AUX": ("verb", "aux"), "NOUN": ("noun",), "ADJ": ("adj",), "ADV": ("adv",),
            "PROPN": NAME_POS, "PRON": ("pron",), "DET": ("det", "article", "pron"), "ADP": ("prep", "postp"),
            "NUM": ("num",), "CCONJ": ("conj",), "SCONJ": ("conj",), "INTJ": ("intj",)}
PLAIN_POS = ("noun", "adj", "intj", "name", "adv")


def _tr_lower(x):
    return x[:1].replace("I", "ı").replace("İ", "i").lower() + x[1:].lower()


def _tr_longest(w, hits, L):
    """The hit whose word leaves the fewest endings after it, where that is fewer than the first hit's (oyun-dan: one
    ending, before oy-u-ndan: two; çiftlik-te-ki before çift-lik-te-ki); None where the first hit is as good: yazı-nın
    and yazın-ın are one ending each, and the dictionary's order stands."""
    import glossendings

    def cost(h):
        head = lookup._fold(h.get("headword") or "", L)
        verb = (h.get("pos") or "") == "verb"
        root = head[:-3] if verb and head.endswith(("mek", "mak")) else head
        if " " in root or len(root) < 2 or root == low:
            return None
        for stem in glossendings._tr_stems(root):
            if low.startswith(stem) and len(low) > len(stem):
                got = glossendings._tr_bare(low[len(stem):], verb, stem)
                if got:
                    # (a converb is one piece and a verb's: gel-meden «without coming» before gelme-den)
                    return len(got) - (0.5 if verb and got[-1][1] == "WITHOUTHAVINGDONESO" else 0)
        return None
    low = _tr_lower(w["fold"])
    if w.get("grammar") or any(_tr_lower(lookup._fold(h.get("headword") or "", L)) == low for h in hits[:MAX_HITS]):
        return None             # the word's own page (Dere: no der-e), a grammar word (ona: o + na)
    first = cost(hits[0])
    if first is None:
        return None
    n0 = hits[0].get("note") or ""
    if (hits[0].get("pos") or "") == "verb" and w.get("_stop") and re.search(r"aorist|past|present|future", n0) and \
            re.search(r"person", n0):
        return None             # a finite verb the dictionary lists the word as, closing its clause (derdi: demek)
    scored = [(cost(h), k, h) for k, h in enumerate(hits[:MAX_HITS])
              # (never a verb's wish or order over a noun's case the dictionary lists first: taşına is taş-ı-na)
              if k == 0 or not ((h.get("pos") or "") == "verb" and (hits[0].get("pos") or "") == "noun" and
                                (h.get("note") or "").startswith(("optative", "imperative")) and n0)]
    scored = [x for x in scored if x[0] is not None]
    if not scored:
        return None
    best = min(scored, key=lambda x: (x[0], x[1]))
    return best[2] if first is None or best[0] < first else None


def _participle_verbs(code, words, register, L):
    """THE PARTICIPLE BEFORE ITS AUXILIARY (the grammar data's `passive`, Persian شدن, or a form of بودن) is its verb's,
    also where the dictionary has it as a noun (نوشته شد «was written», no «writing»; نوشته است «has written»); never
    one it has as an adjective (خسته شد «became tired»; before بودن the parse says which: گذشته است «has passed»), one
    the parse calls a noun before بودن, or one counted (یک نوشته است «is a writing»)."""
    import glossgrammar
    become = glossgrammar.table(code)["data"].get("passive")
    for w in words if become else ():
        k = w["i"] + 1
        if k < len(words) and re.match("ن?خواه(م|ی|د|یم|ید|ند)$", words[k]["fold"]):
            k += 1
        hits = w.get("_hits") or []
        if k >= len(words) or w["_stop"] or w.get("_name") or not w["fold"].endswith("ه") or not hits or \
                (hits[0].get("pos") or "") not in ("noun", "adj", "verb"):
            continue
        heads = {h.get("headword") or "" for h in words[k].get("_hits") or ()}
        if (hits[0].get("pos") or "") == "verb":
            w["_participle"] = bool({become, "بودن"} & heads) or words[k]["fold"] in FA_COPULA
            continue
        if any((h.get("pos") or "") == "adj" for h in hits) and (become in heads or not any(
                (x.upos or "") == "VERB" for x in w.get("_parse") or ())):
            continue
        if become not in heads and ("بودن" not in heads and words[k]["fold"] not in FA_COPULA or any(
                (x.upos or "") == "NOUN" for x in w.get("_parse") or ()) or w["i"] and words[w["i"] - 1]["fold"] == "یک"):
            continue
        verb = _reading_hit(code, dict(w, _parse=None), w["fold"][:-1] + "ن", register, L)
        if verb is not None and (verb.get("pos") or "") == "verb":
            _front(w, verb if verb in hits else dict(verb, note="participle past"), L)
            w["_participle"] = True


def _future_verbs(code, words, register, L):
    """THE VERB OF A FUTURE MADE WITH A VERB OF WANTING (the grammar data's `future`, Persian خواستن): after خواهم the
    past stem is the verb, also where the dictionary has those letters as a noun only (خواهم برگشت «I will return», no
    «return»; دریافت «receipt», درگذشت «death»).  Never after می‌خواهم, whose خواه is no first letter."""
    import glossgrammar
    wanting = glossgrammar.table(code)["data"].get("future")
    for a, w in zip(words, words[1:]) if wanting else ():
        if a.get("_stop") or w.get("_name") or not re.match("ن?خواه", a["fold"]) or \
                ((a.get("_hits") or [{}])[0].get("headword") or "") != wanting or \
                any((h.get("pos") or "") == "verb" for h in w.get("_hits") or ()):
            continue
        hit = _reading_hit(code, dict(w, _hits=[], _parse=None), w["fold"] + "ن", register, L)
        if hit is not None and (hit.get("pos") or "") == "verb":
            _front(w, hit, L)
            w["never_gloss"] = False


def _fa_glide_nouns(code, words, register):
    """A NOUN AND ITS EZAFE'S GLIDE THAT THE DICTIONARY ALSO HAS AS A WORD OF ITS OWN (پای او: پا + ی «his foot», no
    «pie»; تایِ نامه: تا + ی «the fold of the letter», no «Thai»): where a word follows it in the same phrase, the
    noun first -- where the whole word has no meaning in the learner's language or the own dictionary glosses it as
    the noun itself.  The word ends in ی after ا or و (the glide, never the indefinite there: جایی), the rest is a noun
    of the dictionary's, the word is not taken for a name, and what follows is no verb, preposition or conjunction."""
    for k, w in enumerate(words[:-1]):
        f = w["fold"]
        if not re.fullmatch(r".+[اوآ]ی", f) or w.get("_stop") or w.get("_name"):
            continue
        hits = w.get("_hits") or []
        if not hits or (hits[0].get("pos") or "") != "noun" or hits[0].get("headword") != f:
            continue            # (the word's first reading is already another, or not a whole noun of its own)
        nxt = words[k + 1]
        if (nxt.get("grammar") or "") in ("ADP", "CONJ", "CCONJ", "SCONJ", "PART") or \
                (nxt.get("pos") or "") in ("prep", "conj"):
            continue
        if (nxt.get("pos") or "") == "verb" and not any(
                (h.get("pos") or "") in ("noun", "adj", "pron", "name") and h.get("headword") == nxt["fold"]
                for h in nxt.get("_hits") or ()):
            continue            # a verb after it, unless the word as written is a noun too (نامه: نامیدن, نامه)
        alt = _alternative_of(code, f, f[:-1])
        if hits[0].get("senses") and not _own_glosses_as(f, f[:-1]) and not alt:
            continue            # the dictionary's word of its own (جوی: brook, گوی: ball), unless the language's own
                                # dictionary says it is the noun itself (پای: «پا.»); one with no meaning in the
                                # learner's language is the noun's (تای: تا + ی, the fold)
        nouns = [h for h in hits if h.get("headword") == f[:-1] and (h.get("pos") or "") == "noun"] or \
            [h for h in _looked_up(code, f[:-1], register).get("hits") or ()
             if h.get("headword") == f[:-1] and (h.get("pos") or "") == "noun"]
        own = {str(x).strip().casefold() for x in hits[0].get("senses") or ()}
        # of the noun's homographs, the one that means what the whole word does (جوی «stream»: جو the stream, never
        # جو the barley); else the first
        noun = next((h for e in alt for h in nouns if h.get("entry") == e), None) or \
            next((h for h in nouns if own & {str(x).strip().casefold() for x in h.get("senses") or ()}),
                 nouns[0] if nouns else None)
        if noun is not None:
            _front(w, noun, None)


def _alternative_of(code, word, noun):
    """The entries of the noun `noun` of which the bilingual dictionary lists `word` as an alternative form (پای:
    «alternative archaic» of پا «foot»): what tells the noun's ezafe from a word of its own where the language's own
    dictionary is absent, and which of the noun's homographs it is (لای: لا «fold», never لا the note)."""
    c = lookup._conn(code)
    if not c:
        return []
    rows = c.execute("SELECT e.id, f.note FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? AND "
                     "e.headword = ? AND e.pos = 'noun' AND f.note LIKE '%alternative%'", (word, noun)).fetchall()
    # an alternative FORM before an alternative SPELLING (لای: لا «fold» before لا the note, spelt both ways)
    return list(dict.fromkeys(r[0] for r in sorted(rows, key=lambda r: ("spelling" in (r[1] or ""), r[0]))))


def _own_glosses_as(word, other):
    """Does the language's own dictionary give `word` first as just `other` (پای: «پا.»)?"""
    try:
        import owndict
        es = owndict.entries("fa", word, via_forms=False) if owndict.available("fa") else []
    except Exception:
        return False
    for e in es:
        for sn in (e.get("senses") or ())[:1]:
            if re.sub(r"[.\s،]+$", "", sn.get("definition") or "") == other:
                return True
    return False


# GERMAN'S PERSONAL PRONOUNS, a closed paradigm: de.db's inflection rows file every one of these forms under er, du,
# ich and wir alike (Wiktionary's whole table on each page), so a form says nothing there of its own pronoun; ihr,
# sie, es and Ihr are ambiguous and left to the parse
DE_PERSONAL = {"mich": "ich", "mir": "ich", "dich": "du", "dir": "du", "ihn": "er", "ihm": "er", "uns": "wir",
               "euch": "ihr", "ihnen": "sie", "Ihnen": "Sie"}
_DE_BAD = re.compile(r"error-unrecognized-form|\bobsolete\b")


def _de_headword_hit(code, head, register, L):
    """The dictionary's own page of `head` (a parse's lemma, a pronoun's): its first hit spelled as the headword."""
    got = _looked_up(code, head, register)
    return next((h for h in got.get("hits") or () if (h.get("headword") or "") == head), None)


def _de_closed(code, w, words, hits, L, register):
    """German: the dictionary's inflection rows never overrule what the word is (de-en group B).
      - a row the dump marks its own error (error-unrecognized-form) or obsolete stands behind a clean one (unsere:
        unser, never sein or Ihr);
      - a personal pronoun's unambiguous form its pronoun from the paradigm (euch: ihr, ihnen: sie);
      - with the parse, any other pronoun's, possessive's or determiner's lemma is the parse's;
      - a capital at a sentence's start whose rows are all another word's old or alternative spellings is the word
        in small letters (Man: man, never Mann; Mag: mögen, never Mage).
    True when the word is settled."""
    upos = w.get("upos") or ""
    pro = DE_PERSONAL.get(w["word"]) or (DE_PERSONAL.get(w["word"].lower()) if w["word"] != "Ihnen" else None)
    if pro and all((h.get("pos") or "") == "pron" for h in hits):
        own = next((h for h in hits if (h.get("headword") or "") == pro), None) or \
            _de_headword_hit(code, pro, register, L)
        if own is not None:
            if own is not hits[0]:
                _front(w, own, L)
            return True
    if upos in ("PRON", "DET"):
        for lem in _parse_lemmas(code, w):
            own = next((h for h in hits if (h.get("headword") or "") == lem), None) or \
                _de_headword_hit(code, lem, register, L)
            if own is not None:
                if own is not hits[0]:
                    _front(w, own, L)
                return True
    if len(hits) > 1 and _DE_BAD.search(hits[0].get("note") or "") and \
            lookup._fold(hits[0].get("headword") or "", L) != w["fold"]:        # (Mann's own page stays)
        clean = next((h for h in hits if not _DE_BAD.search(h.get("note") or "")), None)
        if clean is not None:
            _front(w, clean, L)
    first = w["i"] == 0 or words[w["i"] - 1].get("_cut") or re.search(r"[.!?:»«\"“”]$", words[w["i"] - 1]["word"])
    if first and w["word"][:1].isupper() and w["word"].lower() != w["word"] and \
            not any((h.get("headword") or "") == w["word"] for h in w["_hits"]) and all(
            re.search(r"alternative|obsolete|error-unrecognized", h.get("note") or "") for h in w["_hits"]):
        small = [h for h in _looked_up(code, w["word"].lower(), register).get("hits") or ()
                 if not re.search(r"alternative|obsolete|error-unrecognized", h.get("note") or "")]
        if small:
            w["_hits"] = small + [h for h in w["_hits"] if h not in small]
            w["lemmas"] = list(dict.fromkeys([h["headword"] for h in small if h.get("headword")] + w["lemmas"]))
            w["pos"] = small[0].get("pos") or ""
    return False


def _front(w, h, L):
    """Put hit `h` first, and its headword first among the lemmas."""
    hits = w.get("_hits") or []
    w["_hits"] = [h] + [x for x in hits if x is not h]
    head = h.get("headword") or ""
    if head:
        w["lemmas"] = [head] + [x for x in w["lemmas"] if x != head]
    w["pos"] = h.get("pos") or ""


NOMINAL = ("noun", "adj")


def _reading_hit(code, w, head, register, L):
    """The look-up's hit of the word that has the headword `head`, else the dictionary's own entry of `head` (a lemma
    only the parse gives), of the parse's part of speech first; None where the dictionary has none."""
    fold = lookup._fold(head, L)
    want = UPOS_POS.get(((w.get("_parse") or [None])[0] and w["_parse"][0].upos) or "", ())
    for hits, own in ((w.get("_hits") or (), True), (_looked_up(code, head, register).get("hits") or (), False)):
        got = [h for h in hits if lookup._fold(h.get("headword") or "", L) == fold and
               (h.get("pos") or "") not in NAME_POS + ("character",)]
        if got:
            best = next((h for h in got if (h.get("pos") or "") in want), got[0])
            return best if own else dict(best, note="", spoken={})
    return None


def other_readings(code, sentence, unit, analysis=None, variety=None, register=None, names=None, bounds=None, guard=False):
    """THE OTHER READINGS OF A WORD that is a unit alone -> (its index, [(headword, contested)]): the headwords of one
    word the look-up or the parse gives its spelling beside the one chosen, of the parse's part of speech (a noun and an
    adjective are one here: خوشبخت, خوشبختی).  `contested`: the look-up's own readings are all verbs where the parse
    has none (or the other way) and this one is the parse's own lemma (سرش: سرشتن's form by the table, سر + his by the
    parse)."""
    L = languages.get_or_default(code)
    r = _kept(code, sentence, analysis, variety, register, names, bounds, guard)
    w = next((w for w in (r or {}).get("words") or () if w["at"] == unit["span"][0]), None)
    if w is None or not w.get("_parse") or w.get("_name") or w["grammar"] or w["never_gloss"]:
        return None, []
    want = UPOS_POS.get(w["_parse"][0].upos if w["_parse"][0].upos in ("NOUN", "ADJ", "VERB", "ADV", "PRON") else "", ())
    want = NOMINAL if set(want) & set(NOMINAL) else want
    hits = w.get("_hits") or []
    mine = unit.get("lemma") or ""
    plem = {lookup._fold(x, L) for x in _parse_lemmas(code, w)}
    other = NOMINAL if "verb" in want else ("verb",)
    none_fits = bool(hits) and all((h.get("pos") or "") in other for h in hits)
    out = []
    for head in dict.fromkeys(w["lemmas"]):
        if not head or head == mine or " " in head:
            continue
        hit = _reading_hit(code, w, head, register, L)
        if hit is None or (hit.get("pos") or "") not in want:
            continue
        fold = lookup._fold(hit.get("headword") or "", L)
        out.append((hit["headword"], none_fits and fold in plem and fold[:2] == w["fold"][:2]))
    return w["i"], out


def _stem_fits(form, verb):
    """A Persian verb's form begins with its stem, after the prefixes می, ب, ن (برد: بردن; نمی‌رفت: رفتن)."""
    stem = verb[:-1] if verb.endswith("ن") else verb
    stems = (stem,)
    rest = [form]
    for pre in ("نمی\u200c", "نمی", "می\u200c", "می", "ن", "ب"):
        if form.startswith(pre):
            rest.append(form[len(pre):])
    return any(r.startswith(st) for r in rest for st in stems)


def _is_spoken(h):
    return bool(h.get("spoken")) or (h.get("note") or "").startswith("spoken")


def _aux_before(w, words, R, L, gram):
    """Does an auxiliary stand before this word, grammar words between (n'ai pas vu, ha già scritto, hat es gesehen)?"""
    aux = {lookup._fold(x, L) for x in R.get("auxiliaries") or ()}
    forms = {lookup._fold(f, L) for fs in (R.get("aux_forms") or {}).values() for f in fs}
    i = w["i"]
    # (German's verb bracket: the auxiliary anywhere in its clause before the participle, ist dem Herrn
    # Landvermesser angeboten)
    bracket = L.code == "de"
    for k in range(i - 1, max(-1, i - (9 if bracket else 4)), -1):
        p = words[k]
        if p.get("_stop"):
            return False
        if p["fold"] in forms or any(lookup._fold(h.get("headword") or "", L) in aux for h in p.get("_hits") or ()):
            return True
        if p["fold"] not in gram and not bracket:
            return False
    return False


AR_PROCLITICS = ("و", "ف", "ب", "ل", "ك", "س")
AR_ENCLITICS = ("", "ه", "ها", "هم", "هما", "هن", "ك", "كم", "كما", "كن", "ي", "ني", "نا")
# the particles and function words a proclitic may stand before that are never read as a content word of the same
# letters there (وهل: and + هل, never وهل "to be weak"; فلا: so + لا, never "valley"; وقد: قد, never "to ignite")
AR_PARTICLES = ("لا", "هل", "قد", "لم", "لن", "ما", "من", "في", "إن", "أن", "إذا", "إذ", "لو", "لقد", "ثم", "بل",
                "كي", "حتى", "عن", "على", "إلى", "مع", "أو", "أم", "إلا", "ليس", "هو", "هي", "هم", "هذا", "هذه", "ذلك")
_AR_HOST_POS = {"PART": ("particle", "intj", "adv"), "AUX": ("particle", "verb"), "ADP": ("prep", "particle", "noun"),
                "CCONJ": ("conj", "particle"), "SCONJ": ("conj", "particle"), "PRON": ("pron",),
                "DET": ("det", "pron"), "NOUN": ("noun",), "VERB": ("verb",), "ADJ": ("adj",), "ADV": ("adv",),
                "INTJ": ("intj", "particle")}
_AR_FUNCTION = ("PART", "AUX", "ADP", "CCONJ", "SCONJ", "PRON", "DET", "INTJ")


_AR_FITS = {"NOUN": ("noun", "adv"), "ADJ": ("adj",), "VERB": ("verb",), "AUX": ("verb",), "ADV": ("adv", "noun"),
             "ADP": ("prep", "prep_phrase"), "PRON": ("pron", "prep_phrase"), "NUM": ("num", "noun", "adj")}


def _ar_readings(w):
    """The parts of speech the analyzer gives the word in the reading the parse uses."""
    xs = [x for x in w.get("_parse") or () if (x.upos or "X") != "X"]   # (the reading the parse uses: the syntax
    if not xs:                                                           # backend's, where it names one)
        t = w.get("_token")
        xs = list(getattr(t, "words", ()) or ()) if t is not None else []
    return {x.upos for x in xs if x.upos}


def _ar_fits_reading(h, w):
    """A whole entry fits the analyzer: its part of speech is one the analyzer reads (قانونية read ADJ is the
    adjective's form, no قانونية «legality»), or the analyzer says nothing that names one."""
    ups = _ar_readings(w) - {"X", "PART", "PUNCT", "SYM"}
    return not ups or any((h.get("pos") or "") in _AR_FITS.get(u, (u.lower(),)) for u in ups)


_AR_NOUN_AFTER = {"كيف", "ما"}       # كيف ظنها بنا: «how is her opinion of us», no «how did he think her»


def _ar_verbal_noun(w, words, hits, L):
    """A VERB'S VERBAL NOUN OR PARTICIPLE IS LISTED AS ITSELF (diag-b ar-en S-ar-noun-pronoun): where the parse reads
    a noun and the look-up found the word only as a form of a verb, the word is named as written and filed under that
    verb's entry, with the relation the dictionary's own note gives (عناء: «noun-from-verb» of عنى; خاطف: «active
    participle» of خطف; موجع of أوجع). A verb's headword with a pronoun ending, read a noun by the parse where the
    text writes its case vowel or after كيف / ما, is the verbal noun spelled as the verb (ظنُّها: ظنّ «opinion» +
    her). The endings then read the pronoun as the noun's (her, never him)."""
    h = hits[0]
    if (h.get("pos") or "") != "verb" or any((x.get("pos") or "") != "verb" for x in hits[1:2]):
        return False
    ups = _ar_readings(w)
    if not ups or ups & {"VERB", "AUX", "ADP", "CCONJ", "SCONJ", "DET", "PART"} or not ups & {"NOUN", "ADJ"}:
        return False                # (no proclitic the parse cuts off: بروح is بِ + روح)
    note = h.get("note") or ""
    via = w.get("_via") or ""
    head = h.get("headword") or ""
    if "noun-from-verb" in note or "verbal noun" in note:
        rel = "verbal noun"
    elif "participle" in note:
        rel = "active participle" if "active" in note else "passive participle" if "passive" in note else "participle"
    else:
        rel = None
    if rel and via.startswith("as written"):
        form = lookup._bare(w["word"], L)
    elif not note and re.search(r"the pronoun -\S+ taken off", via):
        before = words[w["i"] - 1]["word"] if w.get("i") else ""
        mark = re.search("([\u064f\u0650])[^\u0621-\u064a]*[\u0647\u0643\u064a][\u064e-\u0652]*[\u0627]?$",
                         w["word"])
        if not (lookup._bare(before, L) in _AR_NOUN_AFTER or mark):
            return False
        rel, form = "verbal noun", head
    else:
        return False
    w["lemmas"] = [form] + [x for x in w.get("lemmas") or [] if x != form]
    w["pos"] = "noun"
    w["_filed_under"] = (head, h.get("entry"), "the %s of «%s»" % (rel, head))
    return True


def _ar_host(code, w, L, register, gram=None):
    """THE WORD UNDER ITS ARABIC CLITICS, as the analyzer reads it, before a content word of the same bare letters
    (ar-en group D).  Each of the analyzer's readings in turn (the token's own, then the syntax backend's words): its
    host, the first word that is no proclitic (وهل: وَ + هَل; فيها: في + ها), is taken where a dictionary entry has
    its letters and
      (a) the word is proclitics and the host (وهل, فلا, وقد, بمثل, فسُرّ: سَرَّ, no فسر «to explain»), or
      (b) the analyzer calls the host a function word (قد, نعم, من, ما, the auxiliary كان of تكون), or
      (c) the host is the whole word (ألمَ: ألم «pain», no لم) -- a word of two letters only where the sound of the
          analyzer's vowelled lemma names the entry (مَنْ: man «who», no min «from», no mann «favor»);
    of the entries of those letters, the one the vowelled lemma sounds as (qad, naʕam, kāna), else the part of
    speech the host's upos puts first.  With no analyzer, a proclitic before a word of AR_PARTICLES is that particle
    (وهل, فلا, وقد).  -> True where it chose."""
    raw = lookup._fold(w["word"], L)
    seated = bool(re.search("[أإآ]", raw))     # (a seat the text writes is read as written: إنك is إن, no أن)
    # (and a word the look-up finds as written keeps its own spelling: خُطَا is خطوة's plural, never خطأ)
    as_written = (w.get("_via") or "") == "as written" and bool(w.get("_hits"))
    key = (lambda x: x) if seated or (as_written and re.search("[\u064b-\u0652]", w["word"])) else _ar_key
    f = key(raw)
    # A FORM THE DICTIONARY LISTS WHOLE, as its own entry and no name (فكرة «idea», شرطي «policeman», اليوم «today»,
    # أشق «toughest», إليه «to him»), stands against a reading that cuts it, whatever the analyzer says -- unless the
    # cut is one proclitic letter before a function word (فلا, وما, وقد: the closed lists' evidence that the rest is the
    # commoner reading there)
    # (where the text writes its vowels or a shadda on the word, those and the analyzer's vowelled reading decide:
    # فسُرّ is no فسّر «to explain»)
    marked = bool(re.search("[\u064b-\u0652]", w["word"]))
    listed = [h for h in w.get("_hits") or () if lookup._fold(h.get("headword") or "", L) == raw and
              not (h.get("note") or "") and (h.get("pos") or "") not in NAME_POS and
              _ar_fits_reading(h, w)] if not marked else []
    whole_listed = bool(listed)
    listed_content = any((h.get("pos") or "") in ("noun", "adj", "verb") for h in listed)
    # A FUNCTION WORD THE DICTIONARY HAS WHOLE stands against a reading that splits it (لماذا, كذلك, ولكن, ولا, مما,
    # لما, كأن: no ماذا, ذل, لكن, لا, من, ما, أن); a reading of the whole word still chooses among its entries
    whole_function = any(_ar_key(lookup._fold(h.get("headword") or "", L)) == _ar_key(raw) and
                         (h.get("pos") or "") in ("particle", "conj", "prep", "pron", "adv", "det", "intj")
                         for h in w.get("_hits") or ())
    t = w.get("_token")
    readings = [[x for x in (list(t.words) if t is not None and getattr(t, "words", None) else []) if x.lemma],
                list(w.get("_parse") or [])]
    parse = [x for r in readings for x in r]
    if not parse:
        rest = f[1:] if f[:1] in ("و", "ف") else ""
        if rest in AR_PARTICLES:
            return _ar_take(code, w, rest, ("particle", "prep", "conj", "pron", "det", "adv"), L, register)
        return False
    # THE QUESTION'S أ BEFORE A NEGATION (ألم أقل «didn't I say», أليس): the negation, unless the analyzer reads a
    # noun (ألمَ الذبح: ألم «pain»)
    if raw[:1] == "أ" and raw[1:] in ("لم", "لن", "ليس") and not whole_function and \
            not any(x.upos == "NOUN" for x in parse):
        if _ar_take(code, w, raw[1:], ("particle", "verb", "conj"), L, register, key=key):
            return True
    # A ONE-LETTER PREPOSITION WITH ITS PRONOUN ENDING as the look-up reads it (لي «to me», بك, لها), whatever noun the
    # analyzer reads in its letters (لي: no لَيّ «twisting», no ولي)
    first = (w.get("_hits") or [{}])[0]
    if raw[:1] in ("ب", "ل", "ك") and raw[1:] in AR_ENCLITICS and raw[1:] and not whole_listed and \
            lookup._fold(first.get("headword") or "", L) == raw[:1] and (first.get("pos") or "") in ("prep", "particle"):
        return True
    # A PREPOSITION WITH ITS PRONOUN (بهم «with them»: ب + هم, no هم «worry»), where a reading cuts it so
    for r in readings:
        if len(r) > 1 and r[0].upos == "ADP" and lookup._fold(r[0].lemma or "", L) in ("ب", "ل", "ك") and \
                all(x.upos == "PRON" for x in r[1:]):
            if _ar_take(code, w, lookup._fold(r[0].lemma, L), ("prep", "particle"), L, register, key=key):
                return True
    # A FUNCTION WORD AFTER و OR ف (فلما: لمّا, no ما; ولكن is the dictionary's whole word, above)
    rest = raw[1:] if raw[:1] in ("و", "ف") and len(raw) > 3 else ""
    if rest and not whole_function and _ar_take(code, w, key(rest), ("conj", "particle", "adv", "prep"), L,
                                                    register, rest, key=key):
        return True
    # a reading that cuts the word (أمامي: أمام + me) before one that leaves it whole (أمامي «frontal»)
    readings.sort(key=lambda r: -len(r))
    tried = set()
    # each reading's HOST only, its first word that is no proclitic: the pronoun ending after it (ننعتها: هو) is
    # never the word
    hosts = [next((x for x in r if x.lemma and lookup._fold(x.lemma, L) not in AR_PROCLITICS + ("ال",)), None)
             for r in readings]
    for pw in hosts:
        if pw is None or not pw.upos:
            continue
        if (pw.lemma, pw.upos) in tried:
            continue
        tried.add((pw.lemma, pw.upos))
        spelled = lookup._fold(pw.lemma, L)
        hf = key(spelled)
        want = _AR_HOST_POS.get(pw.upos)
        if not want or len(hf) < 2:
            continue            # (one letter is no host: الأديب is no أ + أديب)
        k = f.find(hf)
        clitics = f[:k] if k > 0 else ""
        tail = f[k + len(hf):] if k >= 0 else ""
        # (k == 1 after a bare alef with a VERB: the imperative's alef of joining, اذهب is ذهب, no أذهب)
        bare = clitics[:-2] if clitics.endswith("ال") else clitics      # (the article after the clitics: الأديب)
        segmented = k >= 0 and (k > 0 or tail) and all(ch in "وفبلكس" for ch in bare) and \
            tail in AR_ENCLITICS and not (tail and f[len(clitics):].startswith("ال")) and \
            not (tail and clitics.endswith("ال")) and \
            not (tail == "ي" and re.search("ي[\u064b\u064c\u064d\u0651]", w["word"]))
        # (an article takes no possessive; a ي written with its shadda or tanwin is the adjective's: جُنْديٌ «soldier»)
        # (حَسْبُه: حسب + ه; وفيها: و + في + ها; an article takes no possessive: الامي is no إلام + my)
        whole = hf == f or (k == 1 and f[:1] == "ا" and pw.upos == "VERB" and not tail)
        if not (segmented or whole or pw.upos == "AUX"):
            continue            # (the auxiliary's verb, whatever its person: يكون, تكون are كان)
        if whole_function and not whole:
            continue
        first = (w.get("_hits") or [{}])[0]
        fh = key(lookup._fold(first.get("headword") or "", L))
        # (so does a form the dictionary's form table lists as written, of another headword than the cut's host:
        # نسلك is سلك's «we take», never نسل + ك; لصين is لص's dual, never ل + صين)
        rows = {key(lookup._fold(h.get("headword") or "", L)) for h in w.get("_hits") or ()}
        form_listed = as_written and not marked and bool(first.get("note")) and fh != hf and \
            bool(bare or tail) and not (bare and tail) and bare not in ("و", "ف") and _ar_fits_reading(first, w) and \
            hf not in rows and not re.search(r"alternative|misspelling|obsolete|dialect", first.get("note") or "") \
            and not (gram or {}).get(lookup._fold(spelled, L))
        # (unless the analyzer's host is itself one of the form rows' headwords, قررنا: قرّر; an alternative
        # spelling's row is no evidence, لومي is no ليمون; a rest the closed lists hold stands, وأي: و + أيّ)
        # (the article alone is no clitic cut: السيدة is سيدة whatever the form table's first row says)
        # (the cut stands where its host is a function word with a pronoun ending and the whole is a content word:
        # أمامي is أمام + me, no «frontal»; إليه, a preposition's own entry, stays whole)
        function_cut = pw.upos in _AR_FUNCTION and ((len(bare) == 1 and not tail) or
                                                     (tail and not bare and listed_content))
        # (a ي ending is «my» unless the analyzer's lemma is the whole word: رأسي is رأس + my, قانوني «legal»)
        nisba = tail == "ي" and not any(lookup._fold(x.lemma or "", L) == raw for x in w.get("_parse") or ())
        # (a preposition letter both readings cut off: باسم is بِ + اسم «in the name of», no باسم «smiler»)
        t = w.get("_token")
        both = [list(getattr(t, "words", ()) or ()), list(getattr(t, "syntax", ()) or ())] if t is not None else []
        prep_cut = bare in ("ب", "ل", "ك") and not tail and len(both) == 2 and all(
            any(lookup._fold(x.lemma or "", L) == hf for x in r) for r in both) and \
            any((x.upos or "") == "ADP" for x in both[1])
        nisba = nisba or prep_cut
        if (whole_listed or form_listed) and segmented and not whole and not function_cut and not nisba:
            continue        # (a clitic or article cut only: تكون read as the auxiliary is كان, whatever تكوّن says)
        named = [h for h in _looked_up(code, spelled, register).get("hits") or ()
                 if lookup._fold(h.get("headword") or "", L) == spelled]
        if not whole and (first.get("pos") or "") not in NAME_POS and first.get("headword") and named and all(
                (h.get("pos") or "") in NAME_POS for h in named):
            continue            # (a host the dictionary has only as a name, against the look-up's common word: فمي is
                                # فم + my, never ف + the name مي)
        first = (w.get("_hits") or [{}])[0]
        fh = key(lookup._fold(first.get("headword") or "", L))
        if not whole and fh != hf and hf in fh and (first.get("pos") or "") in (
                "particle", "conj", "prep", "pron", "adv", "det"):
            continue            # (the dictionary's longer function word holding the host stands: كأنها is كأن, إنما)
        if pw.upos == "PRON" and not whole:
            continue            # (a pronoun the analyzer reads in place of the word: هي is no هو)
        if _ar_take(code, w, hf, want, L, register, spelled, pw.lemma, need_sound=whole and len(f) < 3 and
                    not segmented and pw.upos not in _AR_FUNCTION, key=key):
            return True
    return False


_AR_TRANSLIT = {"ب": "b", "ت": "t", "ث": "t", "ج": "j", "ح": "h", "خ": "k", "د": "d", "ذ": "d", "ر": "r", "ز": "z",
             "س": "s", "ش": "s", "ص": "s", "ض": "d", "ط": "t", "ظ": "z", "ع": "c", "غ": "g", "ف": "f", "ق": "q",
             "ك": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h", "ء": "'", "أ": "'", "إ": "'", "ؤ": "'", "ئ": "'"}


def _ar_sound(vowelled):
    """A vowelled Arabic word as the dictionary's transliteration sounds it, reduced (_ar_reduced): كَانَ kana, مَنْ
    man, سَرَّ sarra, نَعَمْ nacam.  "" where it has no vowel mark."""
    if not re.search("[\u064e\u064f\u0650\u0651\u0652]", vowelled or ""):
        return ""
    out, last = [], ""
    for i, ch in enumerate(vowelled):
        nxt = vowelled[i + 1] if i + 1 < len(vowelled) else ""
        if ch == "\u064e":
            last = "a"; out.append("a")
        elif ch == "\u0650":
            last = "i"; out.append("i")
        elif ch == "\u064f":
            last = "u"; out.append("u")
        elif ch == "\u0651":
            cons = next((x for x in reversed(out) if x not in ("a", "i", "u")), "")
            if cons:            # (the shadda doubles the consonant, written before or after its vowel: سَرَّ sarra)
                k = len(out) - 1 - out[::-1].index(cons)
                out.insert(k + 1, cons)
        elif ch in "\u0652\u064b\u064c\u064d":
            continue
        elif ch == "\u0670":
            last = "a"; out.append("a")
        elif ch == "آ":
            out.append("'a"); last = "a"
        elif ch in "اى":
            if i == 0 or last == "a":
                continue
            out.append("a"); last = "a"
        elif ch == "ة":
            if last != "a":
                out.append("a")
        elif ch in "وي":
            if last == ("u" if ch == "و" else "i") and nxt not in "\u064e\u064f\u0650\u0651\u0652":
                continue            # a long vowel
            out.append("w" if ch == "و" else "y"); last = ""
        elif ch in _AR_TRANSLIT:
            out.append(_AR_TRANSLIT[ch]); last = ""
    return "".join(out)


def _ar_reduced(translit):
    s = unicodedata.normalize("NFD", (translit or "").lower()).replace("ʔ", "'").replace("ʕ", "c")
    return "".join(c for c in s if not unicodedata.combining(c))


def _ar_sounds_as(vowelled, hit):
    a = _ar_sound(vowelled).replace("'", "")       # (a hit's transliteration may leave the hamza off: alā)
    b = re.sub(r"^al-", "", _ar_reduced(hit.get("translit") or "")).replace("'", "").replace("ʾ", "")
    if not a or not b:
        return False
    return a == b or (a[:-1] == b and a[-1:] in "aiu") or (b[:-1] == a and b[-1:] in "aiu")


def _ar_key(x):
    """Arabic letters compared with the hamza's seat folded (ألم, الم; إلا, الا; آن, ان)."""
    return re.sub("[أإآٱ]", "ا", x or "")


def _ar_take(code, w, head, want, L, register, spelled=None, vowelled="", need_sound=False, key=None):
    """The entry of `head`'s letters the vowelled lemma sounds as, else the one whose part of speech comes first in
    `want` (قد as AUX: the particle before the verb «to cut»), among the word's hits and `head`'s own entries."""
    key = key or _ar_key
    hits = w.get("_hits") or []
    c = lookup._conn(code)
    forms = list(dict.fromkeys(x for x in (spelled, head, "أ" + head[1:] if head[:1] == "ا" else None,
                                           "إ" + head[1:] if head[:1] == "ا" else None) if x))
    every = list(hits) + ([h for x in forms for h in ([dict(y) for y in lookup._hits_for(c, x)] +
                                                       lookup.heads_beyond(c, x))] if c is not None else [])
    mine = [h for h in every if key(lookup._fold(h.get("headword") or "", L)) == head]
    heard = [h for h in mine if vowelled and _ar_sounds_as(vowelled, h)]
    # (of several the lemma sounds as, the part of speech the analyzer wants first: فضحك's ضَحِكَ is the verb
    # «laughed», no ḍaḥik «laughter», the final vowel being dropped from both)
    heard = min(heard, key=lambda h: (want.index(h.get("pos") or "") if (h.get("pos") or "") in want
                                      else len(want), heard.index(h))) if heard else None
    if heard is None and need_sound:
        return False
    if heard is not None:
        heard.pop("_tier", None)
        if heard not in hits:
            w["_hits"] = [heard] + hits
        _front(w, heard, L)
        return True

    def best(hs):
        ok = [h for h in hs if key(lookup._fold(h.get("headword") or "", L)) == head and
              (h.get("pos") or "") in want]
        return min(ok, key=lambda h: want.index(h.get("pos") or "")) if ok else None
    pick = best(hits)
    # (every entry of the letters, past the look-up's four: نعم "yes" is the dictionary's sixth)
    own = best(every[len(hits):])
    if own is not None:
        own.pop("_tier", None)
    if own is not None and (pick is None or want.index(own.get("pos") or "") < want.index(pick.get("pos") or "")):
        w["_hits"] = [own] + hits
        pick = own
    if pick is None:
        return False
    if pick is not w["_hits"][0] or (w.get("lemmas") or [""])[0] != pick.get("headword"):
        _front(w, pick, L)
    return True


AR_JUSSIVE_BEFORE = ("لم", "لا", "لما", "إن", "ان", "ولم", "فلم", "ولا", "فلا", "لن")


def _ar_verb_reading(w, words, hits, L):
    """ARABIC VERB READINGS the look-up's order gets wrong:
      - a jussive only after its particle (لم، لا، إن): elsewhere تخطط is خطط's «she plans», never خط's jussive;
        a written shadda says the letter is doubled (تخطّط: خطّط, form II);
      - a 1sg imperfective before a form IV spelled the same (أكتب: «I write», كتب; أذهب: ذهب), the commoner."""
    def readings(h):
        return [x for x in (h.get("note") or "").split(", ") if x]

    def only_jussive(h):
        r = readings(h)
        return bool(r) and all("jussive" in x for x in r)
    i = w["i"]
    prev = words[i - 1]["fold"] if i > 0 and not words[i - 1]["_stop"] else ""
    first = hits[0]
    if (first.get("pos") or "") == "verb" and only_jussive(first) and prev not in AR_JUSSIVE_BEFORE:
        other = next((h for h in hits[1:] if (h.get("pos") or "") == "verb" and readings(h) and not only_jussive(h)),
                     None)
        if other is not None:
            _front(w, other, L)
            return True
    if (first.get("pos") or "") == "verb" and not first.get("note") and w["fold"].startswith(("أ", "ا")) and \
            lookup._fold(first.get("headword") or "", L) == w["fold"]:
        other = next((h for h in hits[1:] if (h.get("pos") or "") == "verb" and
                      "first-person imperfective" in (h.get("note") or "")), None)
        if other is not None:
            _front(w, other, L)
            return True
    return False


FA_COPULA = ("است", "هست", "نیست", "بود", "نبود", "باشد", "نباشد")
FA_NOUN_BEFORE = ("چنین", "چه", "هر", "یک", "این", "آن", "همان", "همین", "هیچ", "چنان", "کدام", "فلان", "عجب")


def _fa_noun_cue(w, words, gram):
    """Does the sentence say a word in ی is a noun, beside the parse's tag (which alone is weak, in verse above all):
    a determiner or a quantifier before it (چنین کاری, هر آن کاری), از after it (بخشی از), or the parse's object or
    subject of the finite verb right after it (کاری داری, پیچی زد)."""
    i = w["i"]
    prev = words[i - 1] if i else None
    nxt = words[i + 1] if i + 1 < len(words) else None
    if prev is not None and not prev["_stop"] and (prev["fold"] in FA_NOUN_BEFORE or
                                                   (gram.get(prev["fold"]) or {}).get("class") in ("DET", "NUM")):
        return True
    if prev is not None and not prev["_stop"] and _fa_ezafe_before(prev, w):
        return True     # (after a noun's ezafe a modifier or a noun, never a finite verb: اثرِ چاپی)
    if nxt is None or w["_stop"]:
        return False
    if nxt["fold"] == "از" or nxt["fold"] in FA_COPULA:
        return True     # (before the copula a predicate, never a finite verb: این کتاب چاپی است)
    rel = {pw.relation for pw in w.get("_parse") or ()}
    return bool(rel & {"obj", "nsubj"}) and any((pw.upos or "") in ("VERB", "AUX") for pw in nxt.get("_parse") or ())


FA_EZAFE_MARKS = ("\u0650", "\u0654")     # the kasra (اثرِ), the hamza of a ‑ه's ezafe (خانهٔ)
FA_EZAFE_PARSE = False      # (the parse's ezafe too: off, measured below in IMPLEMENTED)


def _fa_ezafe_before(prev, w):
    """Is the word before a noun with its ezafe on it: written (a kasra, a hamza on its ‑ه), or, measuring only, the
    parse's noun that this word modifies right after it."""
    if (prev.get("word") or "").endswith(FA_EZAFE_MARKS):
        return True
    if not FA_EZAFE_PARSE:
        return False
    rel = {pw.relation for pw in w.get("_parse") or ()}
    return bool(rel & {"amod", "nmod", "nmod:poss"}) and \
        any((pw.upos or "") == "NOUN" for pw in prev.get("_parse") or ())


def _fa_noun_under(code, w, want, register, L):
    """The noun or adjective entry under a Persian word less its ی (the indefinite or the adjective's), of the part
    of speech the parse wants: its hit, or None."""
    fold = w["fold"]
    if not fold.endswith("ی") or len(fold) < 3:
        return None
    for stem in (fold[:-1],):
        for h in _looked_up(code, stem, register).get("hits") or ():
            if (h.get("pos") or "") in want and lookup._fold(h.get("headword") or "", L) == stem:
                return h
    return None


def _choose_lemma(code, w, words, R, L, gram, register):
    """WHICH OF THE LOOK-UP'S HITS IS THIS WORD HERE.  The look-up puts the entry the word IS first (lib/lookup.py
    _hits_for), which is right for the panel and wrong for a gloss where the same spelling is a form of a commoner
    word: نشست is the past of نشستن before it is "session", finito the participle of finire, mani the hands.
      - with the analyzer: its lemma, or else its part of speech, overrules the order (a parse lemma never stands
        alone where the dictionary has no headword of its part of speech: برخاسته is no برن, Bern);
      - without: a verb form the dictionary knows comes before a noun, adjective or interjection spelled as the
        word (not after an article: la porta), and a noun's own form (mani: mano; evimiz: ev) before a headword
        spelled as the form; on a spoken page a spoken reading of a grammar word before a noun (منو: من + را);
      - an auxiliary the dictionary lists only as itself takes its verb (the recipe's `aux_forms`: ha, era)."""
    if w.get("_perf_ending"):
        return          # (the perfect's person ending written apart is بودن's, chosen in _read: no parse moves it)
    hits = w.get("_hits") or []
    low = w["word"].lower()
    if L.code == "de" and hits:
        if _de_closed(code, w, words, hits, L, register):
            return
        hits = w.get("_hits") or []
    aux = (lookup.rules(L.code).get("grammar") or {}).get(w["word"]) if not L.spaced else None
    if aux and aux.get("after") in ("te", "verb") and w["i"] > 0:
        prev = words[w["i"] - 1]
        verbal = re.search(r"[てで]$", prev["word"]) if aux["after"] == "te" else (
            (prev.get("pos") or "") in ("verb", "adj") and not re.search(r"[てで]$", prev["word"]))
        if verbal:
            # AN AUXILIARY AFTER ITS VERB is itself (暮らし にくい: hard to, no 憎い «hateful»)
            own = next((h for h in hits if (h.get("headword") or "") == w["word"]), None)
            w["_hits"] = ([own] if own else [{"headword": w["word"], "pos": "aux", "note": "", "entry": None}]) + \
                [h for h in hits if h is not own]
            w["lemmas"] = [w["word"]] + [x for x in w.get("lemmas") or [] if x != w["word"]]
            w["pos"] = "aux"
            return
    kana = lookup.cut_kana(w["word"]) if not L.spaced else ""
    if kana and hits:
        # a word written in kana: the page of the cutter's spelling of it, else the kana page itself, never a kanji
        # homograph read the same (ひげ: 髭 or ひげ, no 卑下; よい: 良い, no 宵)
        cut = lookup.cut_lemma(w["word"]) or kana
        own = next((h for h in hits if (h.get("headword") or "") in (cut, kana)), None) or \
            next((h for h in hits if (h.get("headword") or "") == w["word"]), None)
        if own is not None:
            if own is not hits[0]:
                _front(w, own, L)
            return
    cut = lookup.cut_lemma(w["word"]) if not L.spaced else ""
    if cut and cut != w["word"]:
        # THE CUTTER'S LEMMA (Japanese: SudachiPy's dictionary form): a page that is only this form's own (言った
        # «past tense of 言う», している) gives way to the verb, the dictionary's where it has it
        own = next((h for h in hits if (h.get("headword") or "") == cut), None)
        if own is None:
            got = _looked_up(code, cut, register)
            own = next((h for h in got.get("hits") or [] if (h.get("headword") or "") == cut), None)
            if own is not None:
                own = dict(own, note=(hits[0].get("note") if hits else "") or own.get("note") or "")
                w["_hits"] = hits = [own] + hits
        if own is not None:
            if own is not hits[0]:
                _front(w, own, L)
            w["lemmas"] = [cut] + [x for x in w.get("lemmas") or [] if x != cut]
            w["pos"] = own.get("pos") or w.get("pos")
            return
    if L.code == "ar" and hits and _ar_verbal_noun(w, words, hits, L):
        return
    passive_read = [x for x in w.get("_parse") or () if (x.feats or {}).get("Voice") == "Pass"]
    own_agrees = passive_read and (w.get("lemmas") or [""])[0] in (
        ((w.get("_vowels") or {}).get("strict") or {}).get("agree") or ())
    if L.code == "ar" and hits and _AR_VOWEL.search(w["word"]) and _ar_opens_on_damma(w["word"]) and \
            passive_read and not own_agrees:
        # (unless an active row of the parse's own lemma agrees with the vowels: كُنْت is كان's kuntu)
        # (the parse reads the passive the text's damma writes: يُكتب «is written» is كتب, never أكتب «to dictate»,
        # whose form IV the lone damma would fit as well)
        w["_voice"] = "passive"
        w.pop("_vowels", None)
    if L.code == "ar" and _ar_host(code, w, L, register, gram):
        return
    if L.code == "ar":
        raw = lookup._fold(w["word"], L)
        listed = next((h for h in hits if lookup._fold(h.get("headword") or "", L) == raw and not (h.get("note") or "")
                       and (h.get("pos") or "") not in NAME_POS and _ar_fits_reading(h, w)), None) if not re.search(
            "[\u064b-\u0652]", w["word"]) and _ar_readings(w) and not (_ar_readings(w) & {"VERB", "AUX"}) else None
        # (only with the analyzer's reading: لم أكتب with none is كتب, never the elative أكتب)
        if listed is not None:      # (no verb the parse reads: تكون is كان, no تكوّن «formation»)
            # (the form the dictionary lists whole is the word, against another reading of its letters: أشق
            # «toughest», no شقّ; اليوم «today», no يوم; إليه «to him», no إلى)
            if listed is not hits[0]:
                _front(w, listed, L)
            return
    if L.code == "ar" and len(hits) > 1 and _ar_verb_reading(w, words, hits, L):
        return
    if L.code == "fa" and len(hits) > 1 and (hits[0].get("pos") or "") == "noun":
        # THE COLLOQUIAL SPELLING OF A GRAMMAR WORD that the dictionary gives beside a noun spelled the same (منو:
        # مرا, "menu"): the grammar word, unless the noun's company says otherwise (را after it, an ezafe, a
        # preposition, determiner or number before it)
        col = next((h for h in hits[1:] if (h.get("pos") or "") in ("pron", "particle", "prep")
                    and "colloquial" in (h.get("note") or "")
                    and lookup._fold(h.get("headword") or "", L) != w["fold"]), None)
        i = w["i"]
        nxt = words[i + 1]["fold"] if i + 1 < len(words) else ""
        prv = words[i - 1] if i > 0 else None
        if col is not None and nxt not in ("را", "رو") and not w.get("_ezafe") and not (
                prv is not None and gram.get(prv["fold"], {}).get("class") in ("DET", "NUM", "ADP")):
            _front(w, col, L)
            return
    second_past = bool(hits) and (hits[0].get("pos") or "") == "verb" and \
        re.search(r"past second-person singular", hits[0].get("note") or "") and \
        w["i"] + 1 < len(words) and ((words[w["i"] + 1].get("_hits") or [{}])[0].get("pos") or "") == "verb"
    if L.code == "fa" and hits and len(w["fold"]) >= 3 and w["fold"].endswith("ی") and (second_past or (
            lookup._fold(hits[0].get("headword") or "", L) == w["fold"] and (hits[0].get("pos") or "") == "noun")):
        # (also a «you …ed» before another verb: رفتار کُندی داشت is کند + a, no «you dug»)
        # AN ADJECTIVE AND THE INDEFINITE AFTER A NOUN (فکر خوبی: a good thought), not the noun the two make
        # (خوبی, goodness): the noun before it, with nothing between, holds it
        i = w["i"]
        prv = words[i - 1] if i > 0 and not words[i - 1]["_stop"] else None
        if prv is not None and not prv["grammar"] and (prv.get("pos") or "") == "noun" and \
                not prv["fold"].endswith("ی"):
            got = _looked_up(code, w["word"][:-1], register)
            adj = next((h for h in got.get("hits") or () if (h.get("pos") or "") == "adj" and
                        lookup._fold(h.get("headword") or "", L) == w["fold"][:-1]), None)
            if adj is not None:
                adj = dict(adj, note="")
                w["_hits"] = [adj] + hits
                w["lemmas"] = [adj["headword"]] + [x for x in w.get("lemmas") or [] if x != adj["headword"]]
                w["pos"] = "adj"
                return
    part = next((h for h in hits if (h.get("pos") or "") == "verb" and "participle" in (h.get("note") or "")
                 and "past" in (h.get("note") or "") and lookup._fold(h.get("headword") or "", L) != w["fold"]),
                None) if R.get("literal_grammar") else None
    if part is not None and part is not hits[0] and _aux_before(w, words, R, L, gram):
        # A PARTICIPLE AFTER ITS AUXILIARY is the verb's (ai vu: voir, ha escrito: escribir, ist geschrieben,
        # està cansat); with none before it, an adjective or noun the dictionary has spelled as it stays (un fait)
        _front(w, part, L)
        return
    if hits and w["fold"] in gram and (hits[0].get("pos") or "") not in CLOSED_POS + ("prep", "adv", "num"):
        # A GRAMMAR WORD is its closed class's word, never another word's form the dictionary lists first (eine:
        # ein, not einen; meinen: mein); of several pronouns that list the same form, the one whose own table
        # writes it: the word's own headword where there is one (je, los, sie), else the one whose note adds
        # readings of its own beyond the table's shared one, a spelling variant's not counted (mich is ich's,
        # not er's; mir not wir's "dialectal spelling")
        closed = [h for h in hits if (h.get("pos") or "") in CLOSED_POS]
        if closed:
            _front(w, closed[0], L)
            hits = w["_hits"]
    prons = [h for h in hits if (h.get("pos") or "") == "pron"]
    if w["fold"] in gram and len({h.get("headword") for h in prons}) > 1 and hits and hits[0] is prons[0]:
        el = re.match(r"elided \((.+)\)$", w.get("_via") or "")
        mine = lookup._fold(el.group(1), L) if el else w["fold"]      # (m': mi's own table, never io's)

        def own(h):
            if lookup._fold(h.get("headword") or "", L) == mine:
                return 1000
            extra = [r for r in (h.get("note") or "").split(", ")[1:]
                     if not re.search(r"alternative|colloquial|dialectal|error-unrecognized|spelling", r)]
            # (an object pronoun's own table names its case: ti is tu's «accusative, dative», never si's second
            # person)
            case = 0.5 if re.search(r"\b(accusative|dative|objective|clitic)\b", h.get("note") or "") else 0
            return len(extra) + case
        best = max(prons, key=own)
        if best is not hits[0]:
            _front(w, best, L)
            hits = w["_hits"]
    if hits and w["fold"] in gram and (hits[0].get("pos") or "") in NAME_POS:
        # a grammar word is never the name the dictionary lists first (die: no CIA)
        other = next((h for h in hits if (h.get("pos") or "") not in NAME_POS), None)
        if other is not None:
            _front(w, other, L)
            hits = w["_hits"]
    for verb, forms in (R.get("aux_forms") or {}).items():
        own = next((h for h in hits if h.get("headword") == verb), None)
        if low in forms and own is not None:
            if own is not hits[0]:
                _front(w, own, L)       # es: ser's, never the letter e's plural
            return
        if low in forms and own is None:
            h = {"headword": verb, "pos": "verb", "note": "auxiliary", "entry": None}
            w["_hits"] = [h] + hits
            w["lemmas"] = [verb] + [x for x in w["lemmas"] if x != verb]
            w["pos"] = "verb"
            return
    got = _compound_of(code, hits[0]) if hits else None
    if got and got[0] == "see":
        # «Used other than figuratively: see c', è»: the word is the form of the verb beside it (c'è: esserci)
        other = next((h for h in hits[1:] if (h.get("pos") or "") == (hits[0].get("pos") or "") and h.get("note")),
                     None)
        if other is not None:
            _front(w, other, L)
            return
    elif got:
        # A VERB AND ITS CLITICS WRITTEN AS ONE (farlo, vederla, andandomene), which the dictionary keeps as «compound
        # of the infinitive fare with lo»: the verb, and the clitics as its parts
        _kind, verb, form, clitics = got
        c = lookup._conn(code)
        row = c.execute("SELECT headword, id FROM entry WHERE headword = ? LIMIT 1", (verb,)).fetchone() if c else None
        if row:
            h = {"headword": row[0], "pos": hits[0].get("pos") or "", "note": form, "entry": row[1]}
            w["_hits"] = [h] + hits
            w["lemmas"] = [row[0]] + [x for x in w["lemmas"] if x != row[0]]
            w["pos"] = h["pos"]
            w["_clitics"] = clitics
            return
    if "written together" in (w.get("_via") or ""):
        # A WORD WRITTEN WHOLE that the look-up finds only in its pieces (اینکه, تخم‌مرغ): on a written page it is
        # one word, its lemma the pieces as the dictionary spells them together, else the word as written
        joined = " ".join(dict.fromkeys(h.get("headword") or "" for h in hits))
        c = lookup._conn(code)
        row = c.execute("SELECT headword FROM entry WHERE headword = ? LIMIT 1", (joined,)).fetchone() if c else None
        w["lemmas"] = [row[0] if row else lookup._bare(w["word"], L)]
        w["_hits"] = [dict(hits[0], headword=w["lemmas"][0], spoken={}, note="")]
        return
    if register != "spoken" and len(hits) > 1 and _is_spoken(hits[0]):
        plain = [h for h in hits if not _is_spoken(h)]
        sp = hits[0].get("spoken") or {}
        if plain and (hits[0].get("pos") or "") in ("prep", "pron") and len(sp.get("parts") or []) == 2 and \
                lookup._fold(sp["parts"][1], L) in ("م", "ت", "ش", "مان", "تان", "شان", "مون", "تون", "شون") and \
                all(lookup._fold(h.get("headword") or "", L) != w["fold"] for h in plain):
            # A PREPOSITION OR A PRONOUN WITH ITS CLITIC written straight on (برام, برات: برای + م): before a guess
            # of the written rules that makes another word with an ending of it (بر and a plural ات)
            plain = []
        if plain and (hits[0].get("pos") or "") in ("noun", "adj") and len(sp.get("parts") or []) == 2 and \
                lookup._fold(sp["parts"][1], L) in ("مان", "تان", "شان", "مون", "تون", "شون", "م", "ت", "ش") and \
                lookup._fold(plain[0].get("headword") or "", L) == lookup._fold(hits[0].get("headword") or "", L) and \
                (gram.get(lookup._fold(plain[0].get("headword") or "", L)) or {}).get("class") != "ADP":
            # A NOUN WITH ITS POSSESSIVE written straight on (جلوی پاتون: پا + تان, «your feet»): no reading of the
            # same headword that leaves the clitic unread (پا the dialect's preposition, دست a classifier); a
            # preposition of the language keeps its clitic as its object (بهش: to him, never «quince + his»)
            plain = []
        if plain:
            # on a written page a spoken reading (برخاست as برخ + ا + ست) comes after a written one (برخاستن)
            _front(w, plain[0], L)
            hits = w["_hits"]
    part = R.get("participle")
    if part and hits and lookup._fold(hits[0].get("headword") or "", L) != w["fold"] \
            and not any((h.get("headword") or "") == w["fold"] + part[1] for h in hits):
        # a past stem the look-up peeled into something else (برخاست: برخ + ...): the verb it is the stem of
        c = lookup._conn(code)
        row = c.execute("SELECT headword, id FROM entry WHERE headword = ? AND pos = 'verb' LIMIT 1",
                        (w["fold"] + part[1],)).fetchone() if c else None
        if row:
            h = {"headword": row[0], "pos": "verb", "note": "past, third-person singular", "entry": row[1]}
            w["_hits"] = [h] + hits
            w["lemmas"] = [row[0]] + [x for x in w["lemmas"] if x != row[0]]
            w["pos"] = "verb"
            return
    if not hits and part and w["fold"].endswith(part[0]) and len(w["fold"]) > len(part[0]) + 1:
        # a past participle the dictionary does not list (برخاسته): its verb, where the dictionary has that verb
        c = lookup._conn(code)
        verb = w["fold"][:-len(part[0])] + part[1]
        row = c.execute("SELECT headword, id FROM entry WHERE headword = ? AND pos = 'verb' LIMIT 1",
                        (verb,)).fetchone() if c else None
        if row:
            h = {"headword": row[0], "pos": "verb", "note": "past participle", "entry": row[1]}
            w["_hits"] = [h]
            w["lemmas"] = [row[0]] + [x for x in w["lemmas"] if x != row[0]]
            w["pos"] = "verb"
            return
    if R.get("plural_beats") and w.get("_ask") and len(hits) > 1 and (hits[0].get("pos") or "") == "noun":
        ask = next((h for h in hits[1:] if (h.get("pos") or "") in ("adj", "det", "pron") and re.match(
            r"(which|what|who|whom|whose|how)\b", ((h.get("senses") or [""])[0] or "").lower())), None)
        if ask is not None:
            _front(w, ask, L)   # in a question the asking word (Quina és..? quin, which), never fivesome
            w["lemmas"] = [ask["headword"]] + [x for x in w.get("lemmas") or [] if x != ask["headword"]]
            return
    if L.code == "it" and w["fold"] in ("lo", "la", "li", "le", "gli", "l'") and w["i"] + 1 < len(words) and \
            not w["_stop"]:
        art = next((h for h in hits if (h.get("pos") or "") == "article"), None)
        pro = next((h for h in hits if (h.get("pos") or "") == "pron"), None)
        if art is not None and w["fold"] == "gli" and art.get("headword") != "il":
            # (gli is il's: the dictionary files its article under la, «masculine plural»)
            c = lookup._conn(code)
            row = c.execute("SELECT id FROM entry WHERE headword = 'il' AND pos = 'article' LIMIT 1").fetchone() \
                if c else None
            if row:
                art = dict(art, headword="il", entry=row[0], note="masculine")
                w["_hits"] = [h if h is not next(x for x in hits if (x.get("pos") or "") == "article") else art
                              for h in hits]
                hits = w["_hits"]
        nh = words[w["i"] + 1].get("_hits") or []
        npos = (nh[0].get("pos") or "") if nh else ""
        parsed = (w.get("upos") or "") in ("DET", "PRON")
        before_verb = npos == "verb" or (words[w["i"] + 1].get("grammar") or "") == "AUX"
        if art is not None and pro is not None and parsed:
            # (the parse's tag tells them, gli studenti DET; but no article stands before a verb: come gli stava,
            # which UDPipe tags DET, is «to him»)
            pick = pro if w["upos"] == "PRON" or before_verb else art
            if pick is not hits[0]:
                _front(w, pick, L)
            return
        if art is not None and pro is not None and not parsed:
            # THE ARTICLE OR THE OBJECT PRONOUN BY THE WORD AFTER IT, where no parse tells them (lo vedevo: him; gli
            # studenti: the): before a verb the pronoun, before a noun, an adjective or a number the article
            pick = pro if npos == "verb" or (words[w["i"] + 1].get("grammar") or "") == "AUX" else \
                art if npos in ("noun", "adj", "num", "name", "propn") else None
            if pick is not None:
                if pick is not hits[0]:
                    _front(w, pick, L)
                return
    if L.code == "en" and len(hits) > 1 and (hits[0].get("pos") or "") == "adj" and w["i"] > 0 and \
            lookup._fold(hits[0].get("headword") or "", L) == w["fold"]:
        past = next((h for h in hits[1:] if (h.get("pos") or "") == "verb" and
                     re.search(r"\bpast\b", h.get("note") or "")), None)
        prev = words[w["i"] - 1]
        if past is not None and not prev.get("_stop") and not w.get("_stop") and w["i"] + 1 < len(words) and (
                (prev.get("pos") or "") in ("noun", "pron", "name", "propn") or prev.get("_name") or
                (prev.get("grammar") or "") == "PRON"):
            # A PAST AFTER ITS SUBJECT (the old man opened the door): the verb, never the adjective spelled as it
            # (the opened door, was opened stay the adjective)
            _front(w, past, L)
            return
    if L.code == "tr" and hits:
        adj = next((h for h in hits if (h.get("pos") or "") in ("adj", "noun") and
                    _tr_lower(lookup._fold(h.get("headword") or "", L)) == _tr_lower(w["fold"])), None)
        nxt = words[w["i"] + 1] if w["i"] + 1 < len(words) else None
        if adj is not None and any((h.get("pos") or "") == "verb" and "aorist negative" in (h.get("note") or "")
                                   for h in hits) and nxt is not None and not w["_stop"] and \
                ((nxt.get("_hits") or [{}])[0].get("pos") or "") in ("noun", "adj"):
            # A NEGATIVE AORIST THE DICTIONARY HAS AS AN ADJECTIVE, before a noun (utanmaz yalancı: shameless), is
            # the adjective; at its clause's end it is the verb (o utanmaz: he is not ashamed)
            if adj is not hits[0]:
                _front(w, adj, L)
            return
        longer = _tr_longest(w, hits, L)
        if longer is not None:
            # THE DICTIONARY'S LONGER WORD the rest of the word is endings of (oyun-dan, no oy-u-ndan; çiftlik-te-ki,
            # no çift), before a shorter one or the parse's
            if longer is not hits[0]:
                _front(w, longer, L)
            return
        post = next((h for h in hits if (h.get("pos") or "") == "postp" and
                     lookup._fold(h.get("headword") or "", L) == w["fold"]), None)
        if post is not None:
            # a postposition spelled as the word (hakkında «about», yüzünden «because of»): itself, never the
            # parse's noun with its endings (hak-kı-nda)
            if post is not hits[0]:
                _front(w, post, L)
            return
        own = next((h for h in hits if (h.get("pos") or "") == "adv" and lookup._fold(h.get("headword") or "", L) == w["fold"]), None)
        if own is not None and own is not hits[0] and w.get("_parse"):
            # an adverb spelled as the word (yazın «in summer», kışın) before the parse's noun with a genitive
            # (yazın «of literature»), unless the next word is owned
            nxt = words[w["i"] + 1] if w["i"] + 1 < len(words) else None
            owned = nxt is not None and any(dict(x.feats or {}).get("Person[psor]") for x in nxt.get("_parse") or ())
            if not owned:
                _front(w, own, L)
                return
    if L.code == "tr" and hits and w.get("_parse") and (hits[0].get("pos") or "") in ("noun", "adj") and \
            lookup._fold(hits[0].get("headword") or "", L) == w["fold"] and \
            "nominative singular" in (hits[0].get("note") or ""):
        ud = {lookup._fold(pw.lemma or "", L) for pw in w["_parse"]}
        ud |= {x + y for x in ud for y in ("mak", "mek")}
        if not any(lookup._fold(h.get("headword") or "", L) in ud for h in hits[1:]):
            return              # the parse's lemma names no other reading (Yardım: UDPipe's «y»): the word as written
    parse = w.get("_parse") or []
    if parse:
        plem = {lookup._fold(x, L) for x in _parse_lemmas(code, w)}
        upos = parse[0].upos or ""
        want = UPOS_POS.get(upos, ())
        by_lemma = [h for h in hits if lookup._fold(h.get("headword") or "", L) in plem
                    and (not want or (h.get("pos") or "") in want)]
        if any(dict(x.feats or {}).get("Poss") == "Yes" for x in parse):
            # a possessive is its own word, whatever lemma the parse gives it (my, her: no I, she)
            own = [h for h in hits if lookup._fold(h.get("headword") or "", L) == w["fold"]
                   and (h.get("pos") or "") in ("det", "pron", "adj")]
            by_lemma = own or by_lemma
        by_pos = [h for h in hits if (h.get("pos") or "") in want]
        if L.code == "fa" and upos in ("NOUN", "ADJ") and hits and not by_pos and not by_lemma and \
                all((h.get("pos") or "") == "verb" for h in hits):
            # A NOUN OR ADJECTIVE + ی THE FORM TABLE READS AS A VERB (کاری: کشتن's «you kill»; بخشی, پیچی, چاپی):
            # where the parse says noun or adjective, the noun or adjective under the word less its endings, the
            # indefinite or the adjective's ی, is the word (چنین کاری: کار + ی)
            under = _fa_noun_under(code, w, want, register, L) if _fa_noun_cue(w, words, gram) else None
            if under is not None:
                w["_hits"] = hits = [under] + hits
                w["lemmas"] = [under["headword"]] + [x for x in w.get("lemmas") or () if x != under["headword"]]
                w["pos"] = under.get("pos") or w.get("pos")
                return
        sp = (hits[0].get("spoken") or {}) if hits else {}
        if not by_lemma and sp.get("parts") and (
                lookup._fold(sp["parts"][0], L) == lookup._fold(hits[0].get("headword") or "", L) or
                ((hits[0].get("pos") or "") in ("prep", "pron") and len(sp["parts"]) == 2 and
                 lookup._fold(sp["parts"][1], L) in ("م", "ت", "ش", "مان", "تان", "شان", "مون", "تون", "شون"))):
            # a parse lemma the dictionary has not (ايناهاو) gives no part of speech to choose by over the dictionary's own
            # word with a clitic on it (ایناهاش: ایناها + ش)
            by_pos = []
        head0 = lookup._fold(hits[0].get("headword") or "", L) if hits else ""
        if sp.get("parts") and (hits[0].get("pos") or "") in want and \
                any(p and head0.startswith(p) and head0 != p for p in plem):
            # the parse's lemma only the first letters of the dictionary's spoken reading (بر of برات: برای + ت)
            by_lemma = [hits[0]]
        if upos == "ADP" and not by_lemma and by_pos and all(lookup._fold(h.get("headword") or "", L) != w["fold"]
                                                            for h in by_pos) and \
                lookup._fold(hits[0].get("headword") or "", L) == w["fold"]:
            # A NOUN THE PARSE TAKES FOR A PREPOSITION (پی خیالات: «after his fancies») is the word as written, never
            # another headword's preposition reached by its spelling (پا «with», used only before a possessive)
            by_pos = []
            by_lemma = [hits[0]]
        pick = (by_lemma or by_pos or [None])[0]
        if pick is not None:
            if pick is not hits[0]:
                _front(w, pick, L)
            return
        if not hits and L.code == "tr":
            # (and in Turkish only a lemma the word begins with, the dictionary's longest: sivriydi is no «i»,
            # çiftlikteki no çift)
            import glossendings
            longest = glossendings.tr_longest_head(L, w["fold"])
            w["lemmas"] = ([longest["headword"]] if longest else []) + [
                x for x in w["lemmas"] if len(x) >= 2 and w["fold"].startswith(lookup._fold(x, L)[:2])
                and not (longest and len(x) < len(longest["headword"]))]
        if not hits and want:
            # a parse lemma alone is kept only where the dictionary has it with the parse's part of speech
            c = lookup._conn(code)
            keep = []
            for x in w["lemmas"]:
                row = c.execute("SELECT 1 FROM entry WHERE headword = ? AND pos IN (%s) LIMIT 1" %
                                ",".join("?" * len(want)), (x,) + tuple(want)).fetchone() if c else None
                if row:
                    keep.append(x)
            w["lemmas"] = keep
        return
    if len(hits) < 2:
        return
    first = hits[0]
    if lookup._fold(first.get("headword") or "", L) != w["fold"] or (first.get("pos") or "") not in PLAIN_POS:
        return
    i = w["i"]
    after_article = i > 0 and gram.get(words[i - 1]["fold"], {}).get("class") in ("DET",)
    prev = words[i - 1] if i > 0 and not words[i - 1]["_stop"] else None
    if L.code == "fa" and prev is not None and gram.get(prev["fold"], {}).get("class") == "ADP":
        after_article = True    # (Persian: after a preposition a noun, never a verb: به شکست is no شکستن)
    after_subject = prev is not None and (prev.get("pos") == "name" or (
        gram.get(prev["fold"], {}).get("class") == "PRON" and prev["fold"] in (R.get("subjects") or ())))
    for h in hits[1:]:
        hp = h.get("pos") or ""
        if not h.get("note"):
            continue
        if hp == "verb" and L.code == "fa" and re.fullmatch(r"(present|past),? stem", h.get("note") or ""):
            continue            # (a bare stem is no word of its own: نام is the noun, not نامیدن's present stem;
                                # the dictionary also writes «present, stem»: کار is no کشتن)
        if hp == "verb" and L.code == "fa" and w["word"].endswith("\u0650"):
            continue            # (a word written with the ezafe's kasra is a noun's or an adjective's: کارِ)
        if hp == "verb" and prev is not None and prev["fold"] in (R.get("verb_after") or ()):
            _front(w, h, L)     # after ne a verb (Ne touche pas: toucher, never la touche)
            return
        if hp == "verb" and after_subject and "past" in (h.get("note") or "") and \
                lookup._fold(h.get("headword") or "", L) != w["fold"]:
            _front(w, h, L)     # after its subject a past is the verb's (I saw, Tom said: no saw, no said)
            return
        if hp == "verb" and L.code == "tr" and "nominative singular" in (first.get("note") or "") and \
                not w["_stop"] and i + 1 < len(words):
            continue            # (Turkish: a noun the dictionary gives as its own nominative is no verb's form
                                # before its clause's end, where the verb stands: Yardım istedi, «help», no yar-dı-m
                                # «I split»; kapıdan çıktı stays çıkmak's past)
        if hp == "verb" and L.code == "tr" and not re.search(
                r"\b(past|present|future|aorist|progressive|participle|conditional|necessitative|infinitive)\b",
                h.get("note") or ""):
            continue            # (Turkish: a noun is no other verb's wish or order -- dere is no der-e, kasa no kas-a)
        if hp == "verb" and L.code == "fa" and (first.get("pos") or "") in ("noun", "intj", "adj") and (
                (i + 1 < len(words) and not w["_stop"] and
                 ((words[i + 1].get("_hits") or [{}])[0].get("pos") or "") == "verb")
                or (i == 0 and w["_stop"])):
            continue            # (Persian: a verb stands at its clause's end; before another verb, or opening the
                                # sentence before a comma, a noun spelled as the word is it: درود فرستاد, درود، …)
        if hp == "verb" and (first.get("pos") or "") in ("adv", "prep", "conj", "pron", "det", "particle") and \
                not _aux_before(w, words, R, L, gram):
            continue            # (an adverb's or a grammar word's own entry stays: subito is «at once», never subire's
                                # participle; after its auxiliary it is the verb: ho subito un torto)
        if hp == "verb" and not after_article and not (
                R.get("verb_first_same") and lookup._fold(h.get("headword") or "", L) != w["fold"]):
            # (Hindi, Arabic: only a verb spelled as the word; जन्म is no जन्मना's stem, يد no ودى's jussive)
            _front(w, h, L)
            return
        note = h.get("note") or ""
        note = h.get("note") or ""
        if (hp == (first.get("pos") or "") or (first.get("pos") or "") in ("intj", "name")) and hp in ("noun", "adj") \
                and (R.get("plural_beats") or (L.code == "tr" and "possessive" in note and
                                               "nominative singular" not in (first.get("note") or ""))) and \
                ("plural" in note or "-person" in note):
            # (Turkish: evimiz is ev's, «our house», before a page of its own; never before a word the dictionary
            # gives as its own nominative singular: sorun «problem», kalem «pen», no soru + «your», kale + «my»)
            # (Italian: mani is mano's; never Persian, where کتاب is a word before it is کاتب's broken plural)
            _front(w, h, L)
            return
        if register == "spoken" and h.get("spoken") and lookup._fold(h.get("headword") or "", L) in gram:
            _front(w, h, L)
            return


# the dictionary's parts of speech a closed class is
CLASS_POS = {"PRON": ("pron",), "DET": ("det", "article", "pron"), "CONJ": ("conj",), "CCONJ": ("conj",), "SCONJ": ("conj",),
             "ADP": ("prep", "postp", "adp"), "NUM": ("num",), "ADV": ("adv",), "AUX": ("verb", "aux"),
             "PART": ("particle",), "INTJ": ("intj",)}


COMPOUND_OF = re.compile(r"^(?:Used other than figuratively or idiomatically: )?compound of (?:the (?:infinitive|gerund) )?"
                         r"([^\s,]+)(?:, the (.+?) of ([^\s,]+),)? with (.+?)\.?$")
SEE_OTHER = re.compile(r"^Used other than figuratively or idiomatically: see ")
_COMPOUND_OF = {}


def _compound_of(code, hit):
    """What the dictionary's first sense of a hit says it is made of: ("compound", verb, form, [clitics]) for «compound
    of the infinitive fare with lo» (form: infinitive, gerund, the imperative's person), ("see", ...) for a page that
    only sends the reader to its pieces, or None."""
    eid = hit.get("entry")
    if eid is None or isinstance(eid, tuple):
        return None
    k = (code, eid)
    if k not in _COMPOUND_OF:
        c = lookup._conn(code)
        row = c.execute("SELECT sense FROM entry WHERE id = ?", (eid,)).fetchone() if c else None
        first = ((row[0] if row else "") or "").split("\n")[0].strip()
        m = COMPOUND_OF.match(first)
        if m:
            base, form, verb, rest = m.groups()
            rest = re.sub(r"\s*\([^)]*\)", "", rest)
            clitics = [x.strip() for x in re.split(r",\s*|\s+and\s+", rest) if x.strip()]
            _COMPOUND_OF[k] = ("compound", verb or base, form or ("infinitive" if "infinitive" in first else ""),
                               clitics)
        elif SEE_OTHER.match(first):
            _COMPOUND_OF[k] = ("see", None, None, None)
        else:
            _COMPOUND_OF[k] = None
    return _COMPOUND_OF[k]


SPELLING_OF = re.compile(r"\balternative\b|\bvariant\b|\bobsolete\b")


def _lemma_of_class(w, cls):
    """A word of a closed list takes the reading of its class first: «ona» is o (a pronoun) with the dative, which
    the dictionary lists after on (ten).  The closed lists are the authority there (lib/lang/<key>.chunk.json)."""
    want = CLASS_POS.get(cls, ())
    hits = w.get("_hits") or []
    best = [h for h in hits if (h.get("pos") or "") in want]
    # of the class's readings, the word's own first (the: the article, never thee)
    # (an elided word's own is its full form's: m' is mi, never io)
    el = re.match(r"elided \((.+)\)$", w.get("_via") or "")
    own = (el.group(1) if el else w.get("word") or "").casefold()
    best.sort(key=lambda h: (h.get("headword") or "").casefold() != own)
    mine = [h for h in hits if (h.get("headword") or "").casefold() == own]
    if mine and all((h.get("pos") or "") == "character" for h in mine):
        # A CHARACTER'S OWN ROWS name no part of speech: the class's reading is never another headword the
        # dictionary reaches only as a spelling of it (才 «only then», ADV, stays 才, never 儕 chái, a Wu adverb
        # «all» also written 才).  A word whose own rows have a part of speech keeps the class's reading as it was
        # (towards: toward's preposition; mü: the particle mi)
        best = [h for h in best if (h.get("headword") or "").casefold() == own
                or not SPELLING_OF.search(h.get("note") or "")]
    if not best or best[0] is (hits[0] if hits else None):
        return
    w["_hits"] = best + [h for h in hits if h not in best]
    head = best[0].get("headword") or ""
    if head:
        w["lemmas"] = [head] + [x for x in w["lemmas"] if x != head]
    w["pos"] = best[0].get("pos") or ""


IT_CLITIC = {"mi": "mi", "ti": "ti", "si": "si", "ci": "ci", "vi": "vi", "me": "mi", "te": "ti", "se": "si",
             "ce": "ci", "ve": "vi"}
IT_CLIMB_OVER = re.compile(r"(sar|sarebb|sare|fosse|foss|sono|sei|è|siamo|siete|era|ero|eri|erano|stat|ha|hai|ho|"
                           r"abbiamo|avete|hanno|aveva|avev|avrebb|avr|dovut|dovev|dovr|dev|dobbiamo|potut|potev|potr|"
                           r"può|posso|possiamo|volut|volev|vorr|vuol|voglio|vogliamo|sapev|sap)\w*$")


def _it_climbed(code, words, taken):
    """Italian clitics before an auxiliary or a modal belong to the infinitive after them (clitic climbing): «se ne
    sarebbe dovuto andare» is andarsene, «se lo deve ricordare» ricordarselo; a unit of the clitics and the
    infinitive, where the dictionary has the pronominal verb."""
    c = lookup._conn(code)
    if c is None:
        return []
    out = []
    n = len(words)
    for i in range(n - 2):
        w = words[i]
        if w["fold"] not in IT_CLITIC or i in taken or w["_stop"]:
            continue
        cl = [i]
        j = i + 1
        if words[j]["fold"] in ("ne", "lo", "la", "li", "le") and w["fold"] in ("me", "te", "se", "ce", "ve"):
            cl.append(j)
            j += 1
        elif w["fold"] in ("me", "te", "se", "ce", "ve"):
            continue            # se alone is "if"
        k = j
        while k < n and k - j < 3 and IT_CLIMB_OVER.match(words[k]["fold"]) and not words[k - 1]["_stop"]:
            k += 1
        if k == j or k >= n or words[k - 1]["_stop"]:
            continue
        inf = words[k]["fold"]
        if not re.search(r"(are|ere|ire|rre)$", inf):
            # a participle after its auxiliary (se ne è andato): its verb's infinitive
            inf = next((x for x in words[k].get("lemmas") or () if re.search(r"(are|ere|ire|rre)$", x)), "") \
                if re.search(r"(at|ut|it|ss|st|rt|lt|nt|ov|ess|ott)[oaie]$", inf) else ""
            if not inf:
                continue
        # andare + se ne -> andarsene; ricordare + se lo -> ricordarselo; pentire + si -> pentirsi
        tail = (w["fold"] if len(cl) > 1 else IT_CLITIC[w["fold"]]) + "".join(words[p]["fold"] for p in cl[1:])
        head = inf[:-1] + tail
        row = c.execute("SELECT id FROM entry WHERE headword = ? LIMIT 1", (head,)).fetchone()
        if not row or any(p in taken for p in cl + [k]):
            continue
        out.append(_unit("pronominal verb", "lexical", cl + [k], words, head=head, pos="verb", source="rule",
                         entry=row[0], sure=True, note="clitics climbed over the auxiliaries"))
    return out


def _is_pronominal(L, words, pieces, gram):
    return L.code == "it" and any(gram.get(words[p]["fold"], {}).get("class") == "PRON" for p in pieces)


def _widen_inflected(code, ents, keys, words, L):
    """A piece written inflected in the headword (Turkish `aklına gelmek`, `hoşuna gitmek`) stands in the text with
    another person on it (aklıma geldi): the piece also matches a word whose lemma is the piece's own lemma AND
    whose case ending is the piece's (aklıma and aklına both «to»; evlerimizden «from» is no «eve»)."""
    idx = _lemma_index(code, ents)
    for k, ks in enumerate(keys):
        words[k]["_exact"] = {words[k]["fold"]}
        extra = set()
        fold = words[k]["fold"]
        # the word's own beginnings too, where the look-up found no lemma for it (Hoşuma: hoş)
        heads = set(ks) | {fold[:n] for n in range(2, len(fold))} | \
            {fold[:n - 1] + {"b": "p", "d": "t", "c": "ç", "ğ": "k"}[fold[n - 1]]
             for n in range(2, len(fold)) if fold[n - 1] in "bdcğ"}
        for x in heads:
            for piece, case in idx.get(x, {}).items():
                if _case_of(words[k]["fold"], x) == case:
                    extra.add(piece)
        ks.update(extra)
        words[k]["_exact"].update(extra)


_CASES = ("ABL", "LOC", "DAT", "ACC", "GEN", "INS", "EQU")


def _case_of(form, lemma):
    """The case ending a Turkish word ends in, by the shapes alone (lib/glossendings.py), "" for none."""
    import glossendings
    root = lemma[:-3] if lemma.endswith(("mek", "mak")) else lemma
    for stem in glossendings._tr_stems(root):
        if form.startswith(stem):
            cuts = glossendings._tr_cuts(form[len(stem):], False) if len(form) > len(stem) else [[]]
            if not cuts:
                continue
            last = {([t for _s, t in cut if t in _CASES] or [""])[-1] for cut in cuts}
            if last == {"", "ACC"} and any("P3SG" in [t for _s, t in cut] for cut in cuts):
                return ""               # ödü: his (a headword's piece is the possessive), or the object: possessive
            if len(last) == 1:          # every shortest cut ends in the same case: aklına is «to» either way
                return last.pop()
            return None
    return None


_LEMMA_INDEX = {}


def _lemma_index(code, ents):
    """{a piece's own lemma (folded): {the piece as the headword writes it: its case ending}} for the entries'
    inflected pieces (a piece of a verb entry that is a form of another headword), made once per language."""
    L = ents.L
    if L.key in _LEMMA_INDEX:
        return _LEMMA_INDEX[L.key]
    c = lookup._conn(code)
    idx = collections.defaultdict(dict)
    if c is None:
        _LEMMA_INDEX[L.key] = idx
        return idx
    pieces = set()
    for head, pos, ps in ents.entry.values():
        if pos == "verb":
            pieces.update(ps[:-1])
    for p in pieces:
        if p in ents.place:
            continue
        rows = c.execute("SELECT e.headword FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? "
                         "AND e.headword NOT LIKE '% %' LIMIT 4", (p,)).fetchall()
        if not rows:
            # hoşuna is no form row of hoş: the longest beginning of it that is a headword (its last letter
            # unvoiced back: kitab -> kitap), with what follows all endings
            for n in range(len(p) - 1, 1, -1):
                pre = p[:n]
                tries = [pre] + ([pre[:-1] + {"b": "p", "d": "t", "c": "ç", "ğ": "k"}[pre[-1]]]
                                 if pre[-1] in "bdcğ" else [])
                hit = next((t for t in tries if c.execute(
                    "SELECT 1 FROM entry WHERE headword = ? LIMIT 1", (t,)).fetchone()), None)
                if hit and _case_of(p, hit) is not None:
                    rows = [(hit,)]
                    break
        for (h,) in rows:
            hf = lookup._fold(h, L)
            if hf != p:
                case = _case_of(p, hf)
                if case is not None:        # "" : a possessive and no case (ödü), matched by the same: ödümüz
                    idx[hf][p] = case
    _LEMMA_INDEX[L.key] = idx
    return idx


def _parse_head(code, words, pieces, by_id):
    """A light verb the parse found, named as a dictionary would: the noun's own lemma (غلتی is غلت) and the verb's
    headword (the look-up's verb entry first, then the parse's lemma).  -> (head, the entry's id where the
    dictionary has that headword after all, or None)."""
    c = lookup._conn(code)
    out = []
    for p in pieces:
        w = words[p]
        is_verb = any((x.upos or "") in ("VERB", "AUX") for x in w["_parse"])
        if is_verb:
            known = [h["headword"] for h in w.get("_hits") or () if h.get("pos") == "verb"]
            for x in _parse_lemmas(code, w):
                if c is not None and c.execute("SELECT 1 FROM entry WHERE headword = ? AND pos = 'verb' LIMIT 1",
                                               (x,)).fetchone():
                    known.append(x)
            out.append((known or [w["word"]])[0])
        else:
            out.append(None)
    # the other piece: as written, or the lemma of it that makes a dictionary entry with the verb, or the lemma
    # that is the word less an ending (غلتی is غلت + the indefinite), or as written
    for k, p in enumerate(pieces):
        if out[k] is not None:
            continue
        w = words[p]
        verb = " ".join(x for x in out if x)
        lem = [h["headword"] for h in w.get("_hits") or () if h.get("pos") in ("noun", "adj", "adv", "name")
               and " " not in h["headword"]]
        pick = next((x for x in [w["word"]] + lem if c is not None and c.execute(
            "SELECT 1 FROM entry WHERE headword = ? LIMIT 1", (x + " " + verb,)).fetchone()), None)
        if pick is None:
            import glossendings
            fold = lookup._fold(w["word"], words and languages.get_or_default(code))
            pick = next((x for x in lem if fold.startswith(lookup._fold(x, languages.get_or_default(code)))
                         and glossendings._fa_peel(fold[len(lookup._fold(x, languages.get_or_default(code))):])),
                        None) if languages.get_or_default(code).code == "fa" else None
        if pick is None and w["fold"] in (recipe(code).get("contractions") or {}):
            pick = recipe(code)["contractions"][w["fold"]]      # prima del: prima di, the article off
        if pick is None:
            el = re.match(r"elided \((.+)\)$", w.get("_via") or "")
            if el and k == len(pieces) - 1:
                pick = el.group(1)      # (an elided word closing the expression is its full word: c’est-à-dire que)
            elif k == 0 and w["word"][:1].isupper() and (w.get("lemmas") or [""])[0] == w["word"].lower():
                pick = w["word"].lower()        # (a capital that only opens the sentence: en va «in vain»)
        out[k] = pick or w["word"]
    # (pieces the sentence writes together are joined so: l’on, never «l’ on»)
    head = "".join(x if not k else ("" if words[p]["at"] == words[pieces[k - 1]]["at"] + words[pieces[k - 1]]["len"]
                                    and pieces[k - 1] == p - 1 else " ") + x for k, (p, x) in enumerate(zip(pieces, out)))
    eid = None
    if c is not None:
        for x in dict.fromkeys((head, head.replace("’", "'"))):
            row = c.execute("SELECT id FROM entry WHERE headword = ? LIMIT 1", (x,)).fetchone()
            if row:
                head, eid = x, row[0]
                break
    return head, eid


def _split_verb_spec(code):
    """THE HEADWORD OF A SEPARABLE VERB as the language's dictionary writes it: `"split_verb"` in
    lib/lang/<code>.lookup.json, {"headword": a template of {verb} (the infinitive) and {particle}, "reach": null
    where no count of words between the two parts them, the parse having given the particle its verb}.  German:
    "{particle}{verb}", fauchte … an is anfauchen.  A language whose file says nothing gets nothing."""
    return lookup.rules(code).get("split_verb") or {}


def _split_verb_headword(code, words, verb_i, prt_i, by_id, spec, before):
    """(head, entry id) of the verb at `verb_i` and its particle at `prt_i` under the spelling `spec` gives, where
    the dictionary has that headword; else `before`, the parse's own naming, unchanged."""
    c = lookup._conn(code)
    if c is None or not spec.get("headword"):
        return before
    verb, _ = _parse_head(code, words, [verb_i], by_id)
    form = spec["headword"].format(verb=verb, particle=words[prt_i]["fold"])
    row = c.execute("SELECT id FROM entry WHERE headword = ? ORDER BY pos != 'verb' LIMIT 1", (form,)).fetchone()
    return (form, row[0]) if row else before


_LIGHT = {}


def _a_word_of(w, L):
    """Is the word the dictionary's noun, adjective or adverb, as written or less an ending of its own (غلتی)?"""
    fold = w["fold"]
    for h in w.get("_hits") or ():
        if h.get("pos") not in ("noun", "adj", "adv"):
            continue
        hf = lookup._fold(h.get("headword") or "", L)
        if hf == fold or _same_spelling(hf, RECIPES.get(L.code) or {}) == _same_spelling(fold, RECIPES.get(L.code) or {}):
            return True
        if L.code == "fa" and fold.startswith(hf):
            import glossendings
            if glossendings._fa_peel(fold[len(hf):]):
                return True
        if L.code == "tr" and fold.startswith(hf[:max(2, len(hf) - 1)]):
            return True
        if L.code not in ("fa", "tr") and (h.get("note") or ""):
            return True             # a form the dictionary lists of it
    return False


def _fa_has_entry(code, head):
    c = lookup._conn(code)
    if c is None:
        return False
    for h in {head, head.replace("\u200c", " "), head.replace("\u200c", "")}:
        if c.execute("SELECT 1 FROM entry WHERE headword = ? LIMIT 1", (h,)).fetchone():
            return True
    return False


def _fa_entry_id(code, head):
    c = lookup._conn(code)
    for h in ((head, head.replace("\u200c", " ")) if c is not None else ()):
        r = c.execute("SELECT id FROM entry WHERE headword = ? ORDER BY id LIMIT 1", (h,)).fetchone()
        if r:
            return r[0]
    try:                        # (the own Wiktionary's: ملحق کردن, طی کردن)
        import owndict
        own = owndict.entries(code, head) or []
    except Exception:
        own = []
    e = next((e for e in own if e.get("headword") == head and e.get("id")), None)
    return ("own", e["id"]) if e else None


def _fa_passive_of(code, u):
    """X شدن THE DICTIONARY LACKS, BESIDE ITS X کردن: the unit stays X شدن (never the کردن headword: خاموش شد is no
    «to turn off») and says whose passive it is -- `passive_of`, the کردن entry's id, and `note`, for the gloss to
    turn that entry's senses (be turned off, go out; be forced; be strengthened)."""
    bits = (u.get("head") or "").rsplit(" ", 1)
    if len(bits) != 2 or bits[1] != "شدن" or u.get("entry") is not None:
        return u
    eid = _fa_entry_id(code, bits[0] + " کردن")
    if eid is not None:
        u["passive_of"] = eid
        u["note"] = "the passive of «%s کردن»" % bits[0]
    return u


def _fa_shodan(code, words, by_id, L, gram):
    """A FORM OF شدن ON THE WORD BEFORE IT (خاموش شد, مجبور شده, تقویت شود: the parse's copula, its lemma wrongly
    کرد#کن): one compound verb X شدن where a dictionary has X شدن, or X کردن (then X شدن as its passive,
    _fa_passive_of); a word no dictionary has with either stays itself and شدن «become» (معلم شد)."""
    import glossgrammar
    wanting = glossgrammar.table(code)["data"].get("future")
    out = []
    for w in words:
        i = w["i"]
        if i == 0 or not any((h.get("headword") or "") == "شدن" for h in w.get("_hits") or ()):
            continue
        k = i - 1
        if i > 1 and wanting and re.match("ن?خواه", words[k]["fold"]) and any(
                (h.get("headword") or "") == wanting for h in words[k].get("_hits") or ()):
            k = i - 2                               # (the future's word between them: انتخاب خواهیم شد)
        prev = words[k]
        if prev.get("_stop") or not prev["_parse"] or gram.get(prev["fold"]) or not _a_word_of(prev, L):
            continue
        if not any(pw.relation in ("cop", "compound:lvc") and pw.head in by_id and by_id[pw.head][0] == k
                   for pw in w["_parse"]):
            continue
        if not any((x.upos or "") in ("ADJ", "NOUN") for x in prev["_parse"]):
            continue
        head, eid = _parse_head(code, words, [k, i], by_id)
        if not head.endswith(" شدن"):
            continue
        if eid is None:
            eid = _fa_entry_id(code, head)          # (the own Wiktionary's X شدن)
        if eid is None and _fa_entry_id(code, head[:-len("شدن")] + "کردن") is None:
            continue
        u = _unit("compound verb", "lexical", [k, i], words, head=head, entry=eid, pos="verb",
                  source="parse" if eid is None else "parse+dictionary", check="parse", relation="cop",
                  sure=eid is not None)
        out.append(_fa_passive_of(code, u))
    return out


def _same_spelling(fold, R):
    """A spelling as its language's ways of writing the same letters make it one (`same_spelling`, a recipe's pairs:
    Persian دلجوئی and دلجویی, the hamza's seat), its spaces and joiners gone (دل جویی): the bare noun of a compound
    verb is still bare when written another way."""
    for a, b in R.get("same_spelling") or ():
        fold = fold.replace(a, b)
    return fold.replace("\u200c", "").replace(" ", "")


def _fa_light_partner(code, head):
    """A LIGHT VERB'S NOUN THE PARSE FOUND, believed (docs/glossing.md D): with کردن, the commonest light verb,
    any noun the dictionary has; with شدن, a noun the dictionary has with کردن (درست شدن beside درست کردن); with
    any other light verb, only where the dictionary has the two together (it did not: گل داشتن, شکست شدن)."""
    bits = (head or "").rsplit(" ", 1)
    if len(bits) != 2:
        return True
    noun, verb = bits
    if verb == "کردن":
        return True
    if verb == "شدن":
        return _fa_has_entry(code, noun + " کردن")
    return False


def _fa_noun_pair_verb(code, words, i, j, light, L, gram):
    """TWO NOUNS THE PARSE MAKES ONE (fixed, compound) AND THE LIGHT VERB AFTER THEM: one compound verb (ثبت نام
    کرد: ثبت‌نام کردن, «to register»), where کردن or شدن follows the pair at once."""
    a, b = sorted((i, j))
    if b != a + 1 or b + 1 >= len(words):
        return None
    v = words[b + 1]
    if any(words[k]["_stop"] for k in (a, b)) or any(gram.get(words[k]["fold"]) for k in (a, b)):
        return None
    if not (_a_word_of(words[a], L) and _a_word_of(words[b], L)) and \
            not _fa_has_entry(code, words[a]["word"] + "\u200c" + words[b]["word"]):
        return None             # (a piece that is no word alone, where the two are one: عقب‌نشینی)
    verb = next((h.get("headword") for h in v.get("_hits") or () if (h.get("pos") or "") == "verb"
                 and (h.get("headword") or "") in ("کردن", "شدن")), None)
    if verb is None:
        return None
    head = words[a]["word"] + "\u200c" + words[b]["word"] + " " + verb
    return _unit("compound verb", "lexical", [a, b, b + 1], words, head=head, pos="verb", source="parse",
                 check="parse", relation="compound:lvc", sure=_fa_has_entry(code, head))


def _light_verbs(L):
    """The language's light verbs, as lib/lang/<key>.chunk.json writes them for the chunker (`light_verbs`)."""
    if L.key not in _LIGHT:
        import chunker
        _LIGHT[L.key] = [re.compile(p) for p in chunker.rules(L.key).get("light_verbs") or []]
    return _LIGHT[L.key]


# ------------------------------------------------------------------------------------------ phrases
KASRA = "ِ"


FA_OWNER_CLITICS = ("شان", "تان", "مان", "شون", "تون", "مون", "ش", "ت", "م")


def _owner_clitic_on(w):
    """Does the word end in a possessive clitic past its noun (پسرشون: پسر + شون)?  By its first reading's
    headword, the rest of the word a clitic and nothing else."""
    hits = w.get("_hits") or ()
    if not hits or (hits[0].get("pos") or "") not in ("noun", "adj"):
        return False
    head = lookup._fold(hits[0].get("headword") or "", languages.get_or_default("fa")).replace("\u200c", "")
    f = w["fold"].replace("\u200c", "")
    if not f.startswith(head) or f == head:
        return False
    rest = f[len(head):]
    if rest == "ات" and "plural" in (hits[0].get("note") or ""):
        return False            # -ات the plural (تغییرات, اطلاعات), not «your»
    return rest in FA_OWNER_CLITICS or (rest[:1] in ("ا", "ی") and rest[1:] in FA_OWNER_CLITICS)


FA_BENEFACTIVE_ONE = {p + c for p in ("برا", "برای", "به") for c in ("م", "ت", "ش", "مون", "تون", "شون", "مان", "تان",
                                                                    "شان")} | {"بهم", "بهت", "بهش", "بهمون", "بهتون",
                                                                               "بهشون"}
FA_BENEFACTIVE_PRONOUNS = ("من", "تو", "او", "ما", "شما", "آنها", "اونا", "اون", "ایشان", "وی", "آن", "این")


def _first_pos(w):
    return ((w.get("_hits") or [{}])[0].get("pos") or "")


def _fa_benefactive_between(pieces, words, keys):
    """A COMPOUND VERB WITH ONE BENEFACTIVE OR ADDRESSEE BETWEEN ITS NOUN AND ITS VERB (اتفاقی برام افتاد, نگاهی به
    او انداخت, سری بهت می‌زنم): a preposition with its clitic, or به / برای and a pronoun, and nothing else.
    -> the (noun, verb) word positions."""
    noun, verb = pieces
    out = []
    if verb in ("دادن", "گفتن"):
        return out              # «آب به او داد», «شکلات بهم بده»: a giving or a saying to someone is the verb's own
                                # indirect object, the noun its object (except their compounds side by side)
    for i, w in enumerate(words):
        if noun not in keys[i] or w["_stop"] or _first_pos(w) != "noun":
            continue            # (an adjective is no compound's noun: «توجه بیشتری به آن می‌شد»)
        b = words[i - 1] if i > 0 and not words[i - 1]["_stop"] else None
        if b is not None and b["fold"] not in ("یک", "یه") and (
                b["fold"] in ("چندین", "چند", "هر") or (b.get("grammar") or "") == "NUM" or
                _first_pos(b) in ("num", "numeral") or b["fold"].isdigit()):
            continue            # counted (بیست بار به شما خواهند گفت: twenty times); «یک سری بهت می‌زنم» is سر زدن
        for gap in (1, 2):
            j = i + gap + 1
            if j >= len(words) or any(words[k]["_stop"] for k in range(i, j)):
                continue
            mid = [words[k]["fold"].replace("\u200c", "") for k in range(i + 1, j)]
            if gap == 1 and mid[0] not in FA_BENEFACTIVE_ONE:
                continue
            if gap == 2 and not (mid[0] in ("به", "برای", "برا") and mid[1] in FA_BENEFACTIVE_PRONOUNS):
                continue
            if verb in keys[j] and any((h.get("pos") or "") == "verb" and h.get("headword") and
                                       lookup._fold(h["headword"], languages.get_or_default("fa"))
                                       == verb for h in words[j].get("_hits") or ()):
                out.append((i, j))
    return out


def _ezafe_groups(code, sentence, words, res):
    """PERSIAN'S EZAFE GROUP: a head and the modifiers it holds by the ezafe (خانه‌ی بزرگ پدرش), as one phrase.
    The places come from lib/wordezafe.py's rules over the parse where it is installed (`check` parse), else from
    what the writing says: a kasra at a word's end, ۀ, or ه with ی or ٔ written on (`check` none, the rule
    wordgen's written signs follow)."""
    ends = set()
    how = "none"
    if res is not None:
        import wordezafe
        try:
            ends = set(wordezafe.ezafe_ends(res))
            how = "parse"
        except Exception:
            ends = set()
    # what the writing says is surer than the parse, and is kept beside it: خانه‌ی is an ezafe even where the
    # parse reads its ی as the indefinite
    written = set()
    for w in words:
        raw = sentence[w["at"]:w["at"] + w["len"]]
        if raw.endswith(KASRA) or raw.endswith("ۀ") or raw.endswith("هٔ") or raw.endswith("ه‌ی") \
                or raw.endswith("ه‌ي"):
            written.add(w["at"] + w["len"])
        elif re.search("[\u064e-\u0652]", raw):
            # a word the writer vowelled with no kasra at its end takes no ezafe, whatever the parse guesses
            ends.discard(w["at"] + w["len"])
    if not ends:
        how = "written" if written else how
    ends |= written
    gram = _unit_grammar(code)

    def verbish(w):
        hits = w.get("_hits") or ()
        return (w.get("upos") in ("VERB", "AUX")) or (hits and all(h.get("pos") == "verb" for h in hits))

    def can_link(k):
        """May word k take the ezafe onto word k + 1?  Not a grammar word or a greeting (سلام دوستان), not a verb,
        not before a verb (ناهار بخوای), not the indefinite (دختری احمق: lib/wordezafe.py indefinite)."""
        w, nxt = words[k], words[k + 1]
        if w.get("_stop") or w["at"] + w["len"] not in ends:
            return False
        if w["at"] + w["len"] in written and not gram.get(w["fold"]):
            return True         # the writer wrote the ezafe: what follows is held by it (صورتِ لاغرِ ورزیده, جلویِ در)
        if gram.get(w["fold"]) or gram.get(nxt["fold"]) and gram[nxt["fold"]]["class"] not in ("PRON", "DET", "NUM"):
            return False
        if verbish(w) or verbish(nxt) or any(h.get("pos") == "intj" for h in (w.get("_hits") or ())[:1]):
            return False
        import wordezafe
        lemma = (w.get("lemmas") or [None])[0]
        if how == "parse" and w["at"] + w["len"] not in written and wordezafe.indefinite(w["word"], lemma):
            return False
        if how == "parse" and (not w.get("_hits") or w.get("_name")) and _ra_after(words, k + 1):
            return False        # A NAME, OR A WORD NO DICTIONARY HAS, before an object را closes takes no ezafe the
                                # writer did not write: the parse ties a name to the object after it (هرمیون کتاب
                                # را: Hermione + the book; 35 of 35 wrong on the sample, elsewhere half are right:
                                # نظاره‌گرِ ناتوانی)
        if how == "parse" and nxt.get("_lv_noun"):
            return False        # the noun of a compound verb is the verb's, never another noun's modifier
        if how == "parse" and _owner_clitic_on(w):
            return False        # A POSSESSIVE ENDING CLOSES THE NOUN: no ezafe after it (پسرشون هری: their son,
                                # Harry; the ezafe stands before the clitic, پسرِ آنها)
        if how == "parse" and not _held_by(k, k + 1):
            return False        # THE PARSE'S EZAFE, BELIEVED only where the word after hangs from this one
        return True

    at_of = {pw.id: w["i"] for w in words for pw in w.get("_parse") or ()}

    def _held_by(k, m):
        """Does word m hang from word k in the parse, at once or through the words of its own phrase (عکس یک گربه:
        یک hangs from گربه, گربه from عکس)?  A word the parse says nothing of is believed."""
        pws = words[m].get("_parse") or ()
        if not pws:
            return True
        cur = m
        for _ in range(4):
            pw = next(iter(words[cur].get("_parse") or ()), None)
            if pw is None or pw.head is None or pw.head not in at_of:
                return False
            cur = at_of[pw.head]
            if k - 3 <= cur <= k:
                return True     # this word, or one before it in the same chain (خانه‌ی بزرگ پدرش)
            if cur < k - 3:
                return False
        return False
    out = []
    i = 0
    while i < len(words) - 1:
        if can_link(i):
            j = i
            while j + 1 < len(words) - 1 and can_link(j + 1):
                j += 1
            pieces = list(range(i, j + 2))
            seen = all(words[k]["at"] + words[k]["len"] in written for k in pieces[:-1])
            u = _unit("ezafe group", "phrase", pieces, words, head=words[i]["word"],
                      source="parse" if how == "parse" else "rule", check="parse" if how == "parse" else "none",
                      sure=seen,                   # the parse's ezafe is a guess (lib/wordezafe.py says so)
                      note="ezafe after: " + ", ".join(words[k]["word"] for k in pieces[:-1]))
            u["ezafe_on"] = pieces[:-1]
            out.append(u)
            i = j + 2
        else:
            i += 1
    return out


FA_HAVE = {"دار": "progressive", "داشت": "past progressive", "دا": "progressive"}     # دارم, داشتم, داره (spoken)


# THE PERSIAN PERFECTS: بودن after a past participle, by its stem, and the person its ending says
FA_BE_PERSON = {"": "he", "م": "I", "ی": "you", "یم": "we", "ید": "you-pl", "ند": "they"}
FA_BE_AUX = (("بود", "pluperfect", FA_BE_PERSON), ("باش", "past subjunctive", dict(FA_BE_PERSON, **{"": None, "د": "he"})))
FA_COPULA = {"است": "he", "ام": "I", "ای": "you", "ایم": "we", "اید": "you-pl", "اند": "they", "ست": "he"}


def _fa_participle(w):
    """A Persian past participle: the word is a verb's past stem and ه (رفته of رفتن, شده of شدن), by its hits."""
    f = w["fold"].replace("\u200c", "")
    if not f.endswith("ه") or f.startswith("می") or len(f) < 3:
        return None
    for h in w.get("_hits") or ():
        head = (h.get("headword") or "").split()[-1:] or [""]
        if (h.get("pos") or "") == "verb" and head[0].endswith("ن") and \
                (f[:-1] == head[0][:-1] or (f.startswith("ن") and f[1:-1] == head[0][:-1]) or
                 "participle past" in (h.get("note") or "")):
            # (the dictionary's own word for it: the spoken اومده of آمدن, whose stem the text does not write)
            return h.get("headword")
    return None


def _fa_perfect_ending(L, w, words):
    """Is the word a person ending of the perfect written apart (ام, ای, ایم, اید, اند) right after a past
    participle, ending its clause (the sentence's end, a stop after it)."""
    if L.code != "fa" or w["fold"].replace("\u200c", "") not in ("ام", "ای", "ایم", "اید", "اند"):
        return False
    i = w["i"]
    if i == 0 or words[i - 1]["_stop"] or _fa_participle(words[i - 1]) is None:
        return False
    return i + 1 == len(words) or bool(w["_stop"])


def _perfect(code, words):
    """THE PERSIAN PERFECTS: a past participle and the بودن after it are one verb group with one name, on the
    participle, in the person بودن's ending says: رفته بود the pluperfect, رفته است the perfect, رفته باشد the past
    subjunctive; بودن names nothing.  A participle before a form of شدن is the passive (نوشته شده بود)."""
    if languages.get_or_default(code).code != "fa":
        return []
    out = []
    for w in words:
        head = _fa_participle(w)
        if head is None or w.get("_perf"):
            continue
        i = w["i"]
        k = i + 1
        if k >= len(words) or w["_stop"]:
            continue
        g = words[k]["fold"].replace("\u200c", "")
        if re.match("ن?خواه(م|ی|د|یم|ید|ند)$", g) and k + 1 < len(words):
            k += 1              # کشته خواهد شد: the future's word between
        if any((h.get("headword") or "") == "شدن" for h in words[k].get("_hits") or ()) and head != "شدن":
            w["_perf"] = ("passive", None)
            continue        # شدن's own form names the tense: شده بود, below
        tense = who = None
        for stem, t, person in FA_BE_AUX:
            if g.startswith(stem) and person.get(g[len(stem):]):
                tense, who = t, person[g[len(stem):]]
                break
        if tense is None and g in FA_COPULA:
            tense, who = "perfect", FA_COPULA[g]
        if tense is None:
            continue
        if (w["_hits"][0].get("pos") or "") in ("noun", "adj"):
            continue        # (یک نوشته است: a writing, and «is»; خسته است: is tired)
        w["_perf"] = (tense, who)
        words[k]["_perf"] = ("aux", None)
        out.append(_unit("verb group", "phrase", [i, k], words, head=head, pos="verb", source="rule",
                         check="none", sure=True, note=tense))
    return out


# THE HINDI TENSES: a participle (or a bare stem before रह-) and the auxiliaries after it
HI_BE_PRESENT = ("है", "हैं", "हूँ", "हूं", "हो")
HI_BE_PAST = ("था", "थे", "थी", "थीं")
HI_PROG = ("रहा", "रही", "रहे", "रहीं")
HI_DONE = ("चुका", "चुकी", "चुके", "चुकीं")
HI_HUA = ("हुआ", "हुए", "हुई", "हुईं")
HI_WOULD = ("होता", "होती", "होते", "होतीं")
HI_CAN = ("सकता", "सकती", "सकते", "सकतीं", "सका", "सकी", "सके", "सकीं", "सकेगा", "सकेगी", "सकेंगे", "सकूँगा", "सकोगे")


def _hi_aspect(w):
    """A Hindi verb's aspect by its form note or its parse: "habitual" (करता), "perfective" (किया), "stem" (जा, the
    bare stem before रहा or चुका), or None."""
    for x in w.get("_parse") or ():
        a = dict(x.feats or {}).get("Aspect")
        if a == "Imp" and (x.upos or "") in ("VERB", "AUX"):
            return "habitual"
        if a == "Perf" and (x.upos or "") in ("VERB", "AUX"):
            return "perfective"
    for h in (w.get("_hits") or [])[:1]:      # the reading chosen (की is का's before it is करना's)
        if (h.get("pos") or "") != "verb":
            continue
        first = (h.get("note") or "").split(",")[0]
        if "habitual" in first:
            return "habitual"
        if "perfective" in first:
            return "perfective"
        head = h.get("headword") or ""
        if head.endswith("ना") and w["fold"] == head[:-2]:
            return "stem"
    return None


def _hindi_tenses(code, words):
    """THE HINDI VERB GROUP: a participle and the auxiliaries after it are one group with one name on the verb --
    करता है present, करता था past habitual, किया है perfect, किया था pluperfect, जा रहा है progressive, जा रहा था
    past progressive, कर चुका है completed; the auxiliaries name nothing (a bare participle is named by its own form:
    किया past, करता habitual)."""
    if languages.get_or_default(code).code != "hi":
        return []
    out = []
    for w in words:
        i = w["i"]
        if w.get("_hv") or w["fold"] in HI_BE_PRESENT + HI_BE_PAST + HI_PROG + HI_DONE + HI_CAN:
            continue
        aspect = _hi_aspect(w)
        if aspect is None:
            continue
        nxt = words[i + 1] if i + 1 < len(words) and not w["_stop"] else None
        if aspect == "stem" and nxt is not None and nxt["fold"] in ("कर", "के", "करके"):
            w["_hv"], nxt["_hv"] = "having", "aux"         # ले कर: having taken
            continue
        if aspect == "perfective" and nxt is not None and nxt["fold"] in HI_WOULD:
            w["_hv"], nxt["_hv"] = "past counterfactual", "aux"     # पहुँचा होता: would have reached
            out.append(_unit("verb group", "phrase", [i, i + 1], words, head=w["word"], pos="verb", source="rule",
                             check="none", sure=True, note="past counterfactual"))
            continue
        aux = []
        k = i + 1
        while k < len(words) and not words[k - 1]["_stop"] and len(aux) < 3:
            f = words[k]["fold"]
            if f in HI_HUA and not (aspect == "perfective" and not aux):
                break           # हुआ only right after a perfective participle (बसे हुए हैं)
            if f in HI_CAN and not (aspect == "stem" and not aux):
                break           # सकना only right after a bare stem (जा सकता है)
            if f not in HI_BE_PRESENT + HI_BE_PAST + HI_PROG + HI_DONE + HI_HUA + HI_CAN:
                break
            if f == "हो" and aspect == "stem" and not aux:
                break           # जा हो: no auxiliary after a bare stem
            aux.append(k)
            k += 1
        if not aux:
            continue
        folds = [words[k]["fold"] for k in aux]
        past = any(f in HI_BE_PAST for f in folds)
        present = any(f in HI_BE_PRESENT for f in folds)
        if any(f in HI_CAN for f in folds):
            can = next(f for f in folds if f in HI_CAN)
            tense = "could" if past or can in ("सका", "सकी", "सके", "सकीं") else \
                ("will be able" if "ग" in can[3:] else "can")
            past = present = True
        elif any(f in HI_PROG for f in folds):
            tense = "past progressive" if past else "progressive"
        elif any(f in HI_DONE for f in folds):
            tense = "completed"
        elif aspect == "habitual":
            tense = "past habitual" if past else "present"
        elif aspect == "perfective":
            tense = "pluperfect" if past else "perfect"
            if not (past or present) and any(f in HI_HUA for f in folds):
                tense, present = "perfect", True        # बसे हुए: settled (stative)
        else:
            continue
        if not (past or present or tense in ("progressive", "completed")):
            continue
        w["_hv"] = tense
        for k in aux:
            words[k]["_hv"] = "aux"
        out.append(_unit("verb group", "phrase", [i] + aux, words,
                         head=next((h["headword"] for h in w.get("_hits") or () if h.get("pos") == "verb"),
                                   w["word"]), pos="verb", source="rule", check="none", sure=True, note=tense))
    return out


def _progressive(code, words, gram):
    """THE PERSIAN PROGRESSIVE: داشتن in the present or the past before a می- verb of the same person, up to five
    words apart in the same clause (دارم کتاب می‌خوانم, داشت می‌رفت, داره شروع می‌شه, داشت نامه را باز می‌کرد), is one verb group with one name: the verb's,
    progressive or past progressive; داشتن itself names nothing."""
    if languages.get_or_default(code).code != "fa":
        return []
    out = []
    ents = _entries(code)
    light = getattr(ents, "_have_nouns", None)
    if light is None:
        light = ents._have_nouns = {(p[0], p[1]) for eid, (h, pos, p) in ents.entry.items()
                                    if pos == "verb" and len(p) == 2 and p[1] == "داشتن"}
    for w in words:
        if not any((h.get("headword") or "") == "داشتن" for h in w.get("_hits") or ()):
            continue
        f = w["fold"].replace("\u200c", "")
        tense = next((t for st, t in sorted(FA_HAVE.items(), key=lambda x: -len(x[0])) if f.startswith(st)), None)
        if tense is None or f.startswith("ن"):
            continue
        i = w["i"]
        if i > 0 and not words[i - 1]["_stop"] and (words[i - 1]["fold"], "داشتن") in light:
            continue            # the light verb of a compound (دوست دارن: to love), no auxiliary
        for k in range(i + 1, min(i + 7, len(words))):
            if words[k - 1]["_stop"] or (k - 1 > i and (words[k - 1]["fold"] in ("و", "که") or (
                    words[k - 1].get("grammar") or "") in ("CONJ", "CCONJ", "SCONJ"))):
                break       # (its object and more may stand between, داشت نامه را باز می‌کرد; never a clause's end:
                            # و, که, چون, اما)
            g = words[k]["fold"].replace("\u200c", "")
            if g.startswith("می") and any((h.get("pos") or "") == "verb" for h in words[k].get("_hits") or ()):
                w["_prog"] = "aux"
                words[k]["_prog"] = tense
                out.append(_unit("verb group", "phrase", [i, k], words,
                                 head=next(h["headword"] for h in words[k]["_hits"] if h.get("pos") == "verb"),
                                 pos="verb", source="rule", check="none", sure=True, note=tense))
                break
    return out


def _verb_groups(code, words, by_id, parsed, gram, taken, units):
    """A VERB AND ITS AUXILIARIES as one phrase (ho visto, è andata, رفته است, خواهم رفت, gelmiş olabilir): by the
    parse's `aux` / `aux:pass` / `cop` arcs where it is installed; else an auxiliary of the closed list (the chunk
    file's AUX) standing next to a word the dictionary calls a participle (or, in Persian, before a verb for
    خواستن's future)."""
    out = []
    L = languages.get_or_default(code)
    out.extend(_progressive(code, words, gram))
    out.extend(_perfect(code, words))
    out.extend(_hindi_tenses(code, words))
    if parsed:
        groups = collections.defaultdict(set)
        for w in words:
            for pw in w["_parse"]:
                if pw.relation in AUX_RELATIONS and pw.head in by_id and (pw.relation != "cop"):
                    h = by_id[pw.head][0]
                    if abs(h - w["i"]) <= 3 and h != w["i"]:
                        groups[h].add(w["i"])
        for h, auxes in groups.items():
            pieces = sorted(auxes | {h})
            out.append(_unit("verb group", "phrase", pieces, words, head=(words[h]["lemmas"] or [words[h]["word"]])[0],
                             pos="verb", source="parse", check="parse", relation="aux", sure=True))
        return out
    for w in words:
        if gram.get(w["fold"], {}).get("class") != "AUX":
            continue
        i = w["i"]
        for k in (i + 1, i - 1, i + 2):
            if not (0 <= k < len(words)) or k == i:
                continue
            notes = " ".join((h.get("note") or "") for h in words[k].get("_hits") or () if h.get("pos") == "verb")
            if "participle" in notes or (L.code == "fa" and k == i + 1 and w["fold"].startswith("خواه")
                                          and "past stem" in notes):
                if k == i + 2 and gram.get(words[i + 1]["fold"], {}).get("class") not in ("ADV", "NEG", None) \
                        and not words[i + 1].get("grammar"):
                    continue
                pieces = sorted({i, k} | ({i + 1} if k == i + 2 else set()))
                out.append(_unit("verb group", "phrase", pieces, words,
                                 head=next((h["headword"] for h in words[k]["_hits"] if h.get("pos") == "verb"), ""),
                                 pos="verb", source="rule", check="none", sure=False))
                break
    return out


# ------------------------------------------------------------------------------------------ the contract
# docs/glossing.md "What units gives (D)": units() and groups() here, glossendings.endings() beside.  Spans are
# [start, end] in characters of the sentence as given (NFC); every word is in exactly one Unit.

# the contract's kind for each of read()'s; `sort` keeps read()'s own, finer one
KIND = {"compound verb": "compound-verb", "split verb": "split-verb", "pronominal verb": "compound-verb",
        "idiom": "idiom", "set phrase": "phrase", "compound noun": "phrase", "name": "name",
        "fixed expression": "phrase", "compound": "phrase", "proverb": "proverb", "doubled word": "idiom",
        "ending written apart": "clitic", "prefix written apart": "word", "word written apart": "word",
        "as soon as": "idiom"}
GROUP_KIND = {"ezafe group": "ezafe", "verb group": "verb-group"}

_READS = collections.OrderedDict()      # (key, sentence, level) -> read(..., _keep=True): endings() reads them back
_READS_MAX = 64
_READS_LOCK = threading.Lock()


# THE DICTIONARIES AS THEY ARE NOW.  Every cache of this module holds what was read from the dictionary files
# (entry lists, look-ups, kept reads, indexes) and is keyed by language, not by file; a long process (the server)
# in which a dictionary is built or rebuilt (the Settings door, a new edition, a test's fixture) would go on reading
# the old one.  The files' stamp (folder; each .db's name, size, mtime) is taken at every way in to a reading, and
# where it changed every cache is emptied: a sentence reads the same whatever was read before it.
_DICT_STAMP = [None]
_DICT_LOCK = threading.Lock()


def _dictionaries_stamp():
    d = lookup.DICT_DIR
    out = []
    try:
        entries = list(os.scandir(d))
    except OSError:
        return (d, ())
    for e in entries:
        if e.name.endswith(".db"):
            try:
                s = os.stat(e.path)
            except OSError:
                continue
            out.append((e.name, s.st_size, s.st_mtime_ns, s.st_ino))
    return (d, tuple(sorted(out)))


def _fresh_dictionaries():
    """Empty every cache read from the dictionaries where a dictionary file changed since the last reading."""
    stamp = _dictionaries_stamp()
    if stamp == _DICT_STAMP[0]:
        return
    with _DICT_LOCK, _ENTRIES_LOCK, _READS_LOCK:
        if stamp != _DICT_STAMP[0]:
            if _DICT_STAMP[0] is not None:
                # (only the caches filled lazily from the files; never a table built at import, as _HI_POSSESSIVES,
                # which Hindi's recipe holds: emptied, मेरी lost its pronoun for good)
                for cache in (_GRAMMAR, _FA_HEADS, _ENTRIES, _PACKS, _LOOKED, _STRESSED, _VERBS,
                              _CLOSED_PIECE, _COMPOUND_OF, _LEMMA_INDEX, _LIGHT, _READS):
                    cache.clear()
            _DICT_STAMP[0] = stamp


def _key_of(code, variety):
    if variety:
        L = languages.get_or_default(code)
        if L.variety_of(variety):
            return L.code + "." + L.variety_of(variety)["key"]
    return code


def _analysis_key(code, analysis):
    """The analysis part of a kept read's key.  An analyzer.Result: its id (safe: the kept read holds the object,
    got["_analysis"], so no other object takes that id while the read is kept).  "auto": the installed analyzer AS IT
    IS NOW (lib/analyzer.py about(): package, model, version; ~0.4 ms), so a read kept before an analyzer is
    installed or updated from Settings is never served after.  False or None: itself."""
    if analysis is None or isinstance(analysis, bool):
        return analysis
    if isinstance(analysis, str):
        try:
            import analyzer
            about = analyzer.about(code) or {}
            return (analysis, json.dumps({k: {x: y for x, y in (v or {}).items() if x != "loaded"}
                                          if isinstance(v, dict) else v for k, v in about.items()},
                                         sort_keys=True, default=str))
        except Exception:       # noqa: BLE001 (an analyzer that cannot say is none)
            return (analysis, "")
    return id(analysis)


def _kept(code, sentence, analysis, variety=None, register=None, names=None, bounds=None, guard=False):
    """read() with its insides kept, once per sentence and analysis (the last _READS_MAX)."""
    _fresh_dictionaries()
    key = _key_of(code, variety)
    sentence = unicodedata.normalize("NFC", sentence or "")
    k = (key, sentence, _analysis_key(code, analysis), register or "",
         tuple(sorted(names)) if names else (), tuple(tuple(int(x) for x in b) for b in bounds or ()), guard,
         (GRAMMAR_FILE_KINDS, GRAMMAR_COMPOUNDS))
    with _READS_LOCK:
        if k in _READS:
            _READS.move_to_end(k)
            return _READS[k]
    got = read(key, sentence, analysis=analysis if analysis is not None else False, register=register,
               endings=True, _keep=True, names=names, bounds=bounds, translation_guard=guard)
    if got is not None:
        got["_analysis"] = analysis
        with _READS_LOCK:
            _READS[k] = got
            while len(_READS) > _READS_MAX:
                _READS.popitem(last=False)
    return got


def _written_joiner(head, written, L):
    """A Persian lemma with the zero-width joiner its sentence writes (راه‌اندازی کرد: راه‌اندازی کردن, where the
    dictionary has راهاندازی کردن): a lemma word that is a written word less its joiners takes the written one."""
    if L.code != "fa" or not head:
        return head
    joined = {x.replace("\u200c", ""): x for x in written or () if "\u200c" in x}
    return " ".join(joined.get(t, t) for t in head.split(" ")) if joined else head


def _entry_of(eid, head):
    if eid is None:
        return None
    if isinstance(eid, tuple):
        return {"dict": {"written": "written", "table": "translation table", "grammar": "grammar"}.get(eid[0], "own"),
                "id": eid[1],
                "headword": head}
    return {"dict": "bilingual", "id": eid, "headword": head}


def _single_kind(L, w):
    if w.get("_name"):
        return "name"
    if w["grammar"] or w["never_gloss"] or w.get("_perf") == ("aux", None) or w.get("_prog") == "aux":
        return "grammar"        # (the auxiliary of a Persian perfect or progressive: its verb carries the one name)
    e = w.get("endings") or {}
    if L.code == "tr" and e.get("pieces"):
        return "suffix-chain"
    t = w.get("_token")
    if e.get("parts") and (t is None or any((x.upos or "") == "PRON" for x in t.words[1:])):
        return "clitic"         # cantarla, dimmelo: a verb and its pronouns written as one
    return "word"


def units(code, sentence, analysis=None, variety=None, register=None, names=None, bounds=None,
          translation_guard=False):
    """THE SENTENCE AS UNITS, every word in exactly one (docs/glossing.md "What units gives").  `analysis` is
    lib/analyzer.py's Result for the sentence, or None: the dictionary alone, less surely (`checked` and `sure`
    say so).  -> [Unit] in the order of their first piece; [] where the language has no dictionary.

    Unit = {"span", "pieces", "kind", "lemma", "entry", "checked"} as the contract fixes them, and beside them:
    "words" (the pieces as written), "sort" (the finer kind: compound noun, name, doubled word, ending written
    apart ...), "sure" (false: the dictionary's pieces found over lemmas with no parse to link them), "source"
    (dictionary | parse | parse+dictionary | rule), "relation" (the parse's, where it linked them), "attested" (a
    pack's sentences hold it).  `bounds`: the chunks' [start, end], where the seam has cut the sentence already: no
    unit crosses one (a unit that would is read in its words); a unit never crosses a stop either."""
    got = _kept(code, sentence, analysis, variety, register, names, bounds, translation_guard)
    if not got:
        return []
    L = languages.get_or_default(_key_of(code, variety))
    words, lex = got["words"], got["units"]
    out = []
    done = set()
    for w in words:
        k = w["unit"]
        if k is not None:
            if k in done:
                continue
            done.add(k)
            u = lex[k]
            pieces = [[words[p]["at"], words[p]["at"] + words[p]["len"]] for p in u["pieces"]]
            kind = KIND.get(u["kind"], "phrase")
            if kind == "compound-verb" and u["apart"]:
                kind = "split-verb"
            out.append({"span": [pieces[0][0], pieces[-1][1]], "pieces": pieces, "kind": kind,
                        "lemma": _written_joiner(u["head"], u["words"], L), "entry": _entry_of(u["entry"], u["head"]),
                        "checked": "parse" if u["check"] == "parse" else "dictionary",
                        "words": list(u["words"]), "sort": u["kind"], "sure": u["sure"], "source": u["source"],
                        "relation": u["relation"], "attested": u["attested"]})
            if kind == "name":
                out[-1]["name_by"] = u.get("name_by") or "entry"
            if u.get("filed_under"):
                # (an alternative form named as written: the entry it is filed under, whose senses it has)
                out[-1]["entry"] = _entry_of(u["entry"], u["filed_under"])
                out[-1]["note"] = u["note"]
            if u.get("passive_of") is not None:
                # (X شدن the dictionary lacks: the X کردن entry whose passive it is, for the gloss to turn)
                out[-1]["passive_of"] = _entry_of(u["passive_of"], u["head"][:-len("شدن")] + "کردن")
                out[-1]["note"] = u["note"]
            continue
        hits = w.get("_hits") or []
        lemma = w["lemmas"][0] if w["lemmas"] else ((w.get("endings") or {}).get("base") or w["word"])
        hit = next((h for h in hits if h.get("headword") == lemma), None)
        filed = w.get("_filed_under")
        span = [w["at"], w["at"] + w["len"]]
        out.append({"span": span, "pieces": [span], "kind": _single_kind(L, w), "lemma": lemma,
                    "entry": _entry_of(hit.get("entry") if hit else None, lemma),
                    "checked": "parse" if w.get("_parse") else "dictionary", "words": [w["word"]],
                    "sort": "name" if w.get("_name") else "composed" if hit and hit.get("composed") else "word",
                    "sure": w["_name"] == "sure" if w.get("_name") else bool(hits), "source": "dictionary" if hits else "",
                    "relation": "", "attested": False})
        if filed and out[-1]["kind"] == "word":
            # (a verbal noun or participle named as written, filed under its verb: عناء, the verbal noun of «عنى»)
            out[-1]["entry"] = _entry_of(filed[1], filed[0])
            out[-1]["note"] = filed[2]
        if out[-1]["kind"] == "name":
            out[-1]["name_by"] = w.get("_name_by") or ("entry" if hits else "guess")
        if hit and (hit.get("compound") or hit.get("prefix")):
            # (a form no dictionary lists, _unlisted: the parts the gloss says it with, hinhalten + Zug, herüber- jazzen)
            out[-1]["parts"] = list(hit["compound"]) if hit.get("compound") else [hit["prefix"] + "-", lemma]
            out[-1]["note"] = w.get("_via") or ""
        elif hit and w.get("_via", "").endswith("(no dictionary lists the form)"):
            out[-1]["note"] = w["_via"]
        if w.get("_participle"):
            out[-1]["participle"] = True    # (its verb's, whatever noun is spelled the same: نوشته شد)
        if _passive(w, words, L):
            # THE PASSIVE (`voice`): the gloss says the lemma's meaning in the passive; the entry stays the lemma's.
            # Where the entry is a passive verb itself (Turkish seçilmek «to be chosen»), `voice_in_entry`: its
            # meaning says the passive already, the gloss turns nothing
            out[-1]["voice"] = "passive"
            first = ((hit or {}).get("senses") or [""])[0] if isinstance((hit or {}).get("senses"), list) else ""
            if re.match(r"\(?(?:passive\b|to be [a-z]+(?:ed|en|t|wn)\b)", (first or "").strip(), re.I):
                out[-1]["voice_in_entry"] = True
    if L.code == "en":
        out = _en_contractions(code, out, words, L)
        out = _en_periphrastic(code, out, L)
    out = _held_compounds(code, out)
    if L.code == "hi":
        out = _hi_auxiliaries(code, out, words, L)
    _grade(code, out, words, lex, L)
    return out


def _passive(w, words, L):
    """Is this word a passive?  By the parse, in every language: Voice=Pass on it (an unvowelled Arabic قتل, a
    Turkish -il-), or a child of it the parse calls aux:pass, nsubj:pass, csubj:pass or expl:pass (Italian «fu
    costruita», German «wurde gebaut», French «se vend»); else by the text's own writing where the language's data
    says how it shows (`passive_written` in lib/lang/<code>.lookup.json: Arabic's vowelled فُعِلَ / يُفْعَل,
    اسْتُطِيرَ), on a word the parse does not call a name, pronoun or particle.  A language whose parser's passive was
    measured wrong says `"passive_parse": false` (Hindi, Italian, Arabic) and
    is read by its writing alone.  An auxiliary is never the passive word."""
    mine = list(w.get("_parse") or ())
    if mine and all((pw.upos or "") == "AUX" for pw in mine if pw.surface):
        return False                    # (the auxiliary is no passive word: wird, worden; its verb is)
    by_parse = lookup.rules(L).get("passive_parse", True) is not False
    if by_parse and any((pw.feats or {}).get("Voice") == "Pass" for pw in mine):
        return True
    ids = {(pw.source, pw.id) for pw in mine} if by_parse else set()
    for o in words:
        for pw in o.get("_parse") or ():
            if (pw.source, pw.head) in ids and (pw.relation or "") in ("aux:pass", "nsubj:pass", "csubj:pass",
                                                                         "expl:pass"):
                return True
    pats = lookup.rules(L).get("passive_written") or ()
    if pats and not any((pw.upos or "") in ("PROPN", "PRON", "ADP", "PART", "DET") for pw in mine if pw.surface):
        # (the pattern is a verb's own: the parse may call a vowelled passive a noun, اسْتُطِيرَ)
        return any(re.search(p, w["word"]) for p in pats)
    return False


# HOW SURE A UNIT IS (the span lane's judgement reads it), one graded field per unit:
#   certainty  "exact"   the entry's headword is the text's word(s) as written (case and vowel marks aside)
#              "parse"   the parse confirms it: its lemma is the unit's, or it links the unit's words
#              "form"    the dictionary's form table, a peeled ending or clitic, a rule of the language
#              "guessed" spoken reading, a composition, a name by guess, or no entry at all
#   senses_one  true where the unit's entry gives one sense, or senses that all say the same thing
_GRADE = ("exact", "parse", "form", "guessed")


def _one_sense(senses):
    """One sense, or senses whose first gloss is the same («to give», «to give (to someone)»)."""
    heads = set()
    for x in senses or ():
        x = re.sub(r"\([^)]*\)", "", x or "").strip().casefold()
        x = re.split(r"[;,.:]", x)[0].strip()
        x = re.sub(r"^(to|a|an|the)\s+", "", x)
        if x:
            heads.add(x)
    return len(heads) == 1


def _entry_senses(code, eid):
    c = lookup._conn(code)
    row = c.execute("SELECT sense FROM entry WHERE id = ?", (eid,)).fetchone() if c and eid is not None else None
    return [x for x in (row[0] if row else "").split("\n") if x.strip()]


def _grade(code, out, words, lex, L):
    by_at = {w["at"]: w for w in words}
    for u in out:
        eid = (u.get("entry") or {}).get("id")
        if len(u["words"]) > 1:
            src = next((x for x in lex if [words[p]["at"] for p in x["pieces"]] == [p[0] for p in u["pieces"]]), None)
            check = (src or {}).get("check", "none")
            u["certainty"] = "parse" if check == "parse" else "exact" if check == "written" else \
                "form" if (u.get("sure") or u.get("source") == "rule") else "guessed"
            if u["kind"] == "name":
                u["certainty"] = "guessed" if u.get("name_by") == "guess" else "exact"
            u["senses_one"] = _one_sense(_entry_senses(code, eid)) if eid is not None else False
            continue
        w = by_at.get(u["span"][0])
        if w is None:
            u["certainty"], u["senses_one"] = "form", False
            continue
        hits = w.get("_hits") or []
        hit = next((h for h in hits if h.get("headword") == u["lemma"]), None)
        if u["kind"] == "name":
            by = u.get("name_by") or ""
            u["certainty"] = "guessed" if by in ("guess", "") else "parse" if by == "propn" else "exact"
            u["senses_one"] = False
            continue
        via = w.get("_via") or ""
        same = hit is not None and not hit.get("other_script") and \
            lookup._fold(lookup._bare(hit.get("headword") or "", L), L) == \
            lookup._fold(lookup._bare(w["word"], L), L)
        lem = lookup._fold(u["lemma"], L)
        parsed = any(lookup._fold(pw.lemma or "", L) == lem or any(
            p == lem or (len(p) >= 2 and lem.startswith(p) and len(lem) - len(p) <= 2)     # گذاشت#گذار: گذاشتن
            for p in lookup._fold(pw.lemma or "", L).split("#")) for pw in w.get("_parse") or ())
        if hit is None and u["kind"] != "grammar":
            grade = "guessed"
            if not u.get("entry") and _parse_reads_common(code, w, L):
                u["common"] = True      # a common word whose entry was not found: no name to count (الفضائل)
        elif same and (via in ("", "as written") or via.startswith("without the marks")):
            grade = "exact"
        elif parsed:
            grade = "parse"
        elif via.startswith(("by reading it as spoken", "composed")) or (hit or {}).get("composed"):
            grade = "guessed"
        else:
            grade = "form"
        u["certainty"] = grade
        u["senses_one"] = _one_sense((hit or {}).get("senses")) if hit else False
        if hit is not None and hit.get("other_script"):
            u["other_script"] = hit["other_script"]
        if w.get("_several") and u["kind"] != "grammar":      # 了 the grammar word is named by its table, never 瞭
            # one of several characters: every candidate kept, none certain
            u["certainty"], u["senses_one"], u["candidates"] = "guessed", False, list(w["_several"])


# HINDI'S AUXILIARIES AFTER A VERB, a closed set: (the auxiliary's verb, the shape of the verb before it, the key,
# the meaning).  The shapes: "obl" the oblique infinitive (उड़ने), "impf" the imperfective participle (पढ़ता),
# "inf" the infinitive (जाना, जानी, जाने), "stem" the bare stem (जा, पहुँचा).
HI_AUXILIARIES = (("लगना", "obl", "-ने लगना", "begin"), ("देना", "obl", "-ने देना", "let"),
                  ("रहना", "impf", "-ता रहना", "keep on"), ("रहना", "stem", "रहा (progressive)", "-ing"),
                  ("सकना", "stem", "सकना", "can"), ("चुकना", "stem", "चुकना", "already"),
                  ("पड़ना", "inf", "-ना पड़ना", "have to"))
_HI_SHAPES = {"obl": ("ने",), "impf": ("ता", "ती", "ते", "तीं"), "inf": ("ना", "नी", "ने")}


def _nuqta_first(w):
    """A LEMMA WHOSE PAGES ONLY POINT AT THE NUQTA'S SPELLING, or are obsolete, gives way to that spelling (the
    parse's लायक, "nuqtaless form of लायक़" and an obsolete "bringing": लायक़ "fit, worthy")."""
    lem = w.get("lemmas") or []
    if len(lem) < 2 or lookup.NUQTA in lem[0]:
        return
    alt = next((x for x in lem[1:] if lookup.NUQTA in x and x.replace(lookup.NUQTA, "") == lem[0]), None)
    mine = [h for h in w.get("_hits") or () if h.get("headword") == lem[0]]
    if alt and mine and all(lookup._nuqtaless(h) or (h.get("marks") and all(
            re.search(r"\b(obsolete|archaic|dated)\b", m or "") for m in h["marks"])) for h in mine):
        w["lemmas"] = [alt] + [x for x in lem if x != alt]


def _hi_verb_of(words_by_at, u, shape, L):
    """The verb (its hit) a one-word unit is the `shape` of, or None: उड़ने is उड़ना's oblique infinitive, पहुँचा
    the stem of पहुँचाना (a stem is X with X + ना a verb of the dictionary, the perfective of another verb or not)."""
    if len(u["words"]) != 1 or u["kind"] in ("name", "grammar"):
        return None
    w = words_by_at.get(u["span"][0])
    if w is None:
        return None
    f = w["fold"]
    if shape == "stem":
        want = f + "ना"
    else:
        end = next((e for e in _HI_SHAPES[shape] if f.endswith(e) and len(f) > len(e)), None)
        if end is None:
            return None
        want = f[:-len(end)] + "ना"
    hit = next((h for h in w.get("_hits") or () if (h.get("pos") or "") == "verb" and h.get("headword") == want), None)
    if hit is None and shape == "stem":
        hit = _hi_entry(want, "verb")
    return hit


def _hi_auxiliaries(code, out, words, L):
    """AN AUXILIARY OF HINDI'S CLOSED SET AFTER ITS VERB (HI_AUXILIARIES) is a unit of its own, kind grammar, its lemma
    the construction's key and its `note` the meaning: «उड़ने लगेंगे» उड़ना + -ने लगना "begin" (लगना's own senses are
    seem, be hit, take); «जा सकता हूँ» जाना + सकना "can"; «पहुँचा रहा था» पहुँचाना + progressive (the stem before रहा
    is पहुँचाना's, no perfective of पहुँचना).  The verb before it takes the verb the shape gives.  Also two words read
    by their place: चाहे, not after a verb, is the conjunction "even if"; दो before तो, न, ना, कि or a stop is देना's
    imperative, not the number."""
    by_at = {w["at"]: w for w in words}
    res = list(out)
    for k in range(len(res)):
        u = res[k]
        if len(u["words"]) != 1:
            continue
        w = by_at.get(u["span"][0])
        if w is None:
            continue
        heads = {h.get("headword") for h in w.get("_hits") or () if (h.get("pos") or "") == "verb"}
        if k > 0:
            for aux, shape, key, meaning in HI_AUXILIARIES:
                if aux not in heads:
                    continue
                v = res[k - 1]
                last = dict(v, words=v["words"][-1:], span=v["pieces"][-1]) if v["kind"] == "compound-verb" else v
                verb = _hi_verb_of(by_at, last, shape, L)
                if verb is None:
                    continue
                if last is v:           # (a compound keeps its own entry: इस्तीफ़ा देना | पड़ा, "to resign" | had to)
                    res[k - 1] = dict(v, lemma=verb["headword"], entry=_entry_of(verb.get("entry"), verb["headword"]),
                                      kind="word")
                res[k] = dict(u, kind="grammar", lemma=key, entry=_entry_of(None, key), source="rule", sure=True,
                              note=meaning)
                break
        f = w["fold"]
        prev = by_at.get(res[k - 1]["span"][0]) if k > 0 else None
        after_verb = prev is not None and prev["fold"].endswith(("ना", "नी", "ने")) and any(
            (h.get("pos") or "") == "verb" for h in prev.get("_hits") or ())
        if f == "चाहे" and res[k]["kind"] != "grammar" and not after_verb:
            hit = next((h for h in w.get("_hits") or () if h.get("headword") == "चाहे" and
                        (h.get("pos") or "") == "conj"), None) or _hi_entry("चाहे", "conj")
            if hit:
                res[k] = dict(res[k], lemma="चाहे", entry=_entry_of(hit.get("entry"), "चाहे"), kind="grammar")
        if f == "दो" and res[k]["kind"] != "grammar":
            nxt = by_at.get(res[k + 1]["span"][0]) if k + 1 < len(res) else None
            if w.get("_stop") or nxt is None or nxt["fold"] in ("तो", "न", "ना", "कि"):
                hit = _hi_entry("देना", "verb")
                if hit:
                    res[k] = dict(res[k], lemma="देना", entry=_entry_of(hit.get("entry"), "देना"), kind="word")
    return res


def _held_compounds(code, out):
    """A COMPOUND POSTPOSITION WHOSE FIRST WORD THE WORD BEFORE HOLDS (the grammar data's `holds`; Hindi: उनके is "of
    them", so उनके बारे में has the के of के बारे में "about" in itself): what stands after is that compound, with its
    entry, and not its words one by one (बारे "time", लिए "to take").  The possessive stays a unit of its own.  A unit
    that reaches further (साथ आया: to come along) is left as it is."""
    import glossgrammar
    c = lookup._conn(code)
    try:
        holds = glossgrammar.table(code)["data"].get("holds") or {}
    except Exception:           # noqa: BLE001  no table: nothing held
        holds = {}
    if not holds or c is None:
        return out
    first = {f: w for w, forms in holds.items() for f in forms}
    res, k = [], 0
    while k < len(out):
        u = out[k]
        res.append(u)
        k += 1
        held = first.get(u["words"][-1])
        if not held or u["kind"] == "name":
            continue
        for n in (3, 2, 1):             # the longest: के बारे में before के बारे
            us = out[k:k + n]
            words = [w for x in us for w in x["words"]]
            if len(us) < n or len(words) > 3 or any(x["kind"] == "name" for x in us):
                continue
            head = " ".join([held] + words)
            row = c.execute("SELECT id FROM entry WHERE headword = ? AND pos = 'postp' LIMIT 1", (head,)).fetchone()
            if row:
                pieces = [list(p) for x in us for p in x["pieces"]]
                res.append({"span": [pieces[0][0], pieces[-1][1]], "pieces": pieces, "kind": "phrase", "lemma": head,
                            "entry": _entry_of(row[0], head), "checked": "dictionary", "words": words,
                            "sort": "set phrase", "sure": True, "source": "dictionary", "relation": "",
                            "attested": False, "certainty": "exact"})
                k += n
                break
    return res


def _hi_entry(headword, pos):
    c = lookup._conn("hi")
    r = c.execute("SELECT id FROM entry WHERE headword = ? AND pos = ? LIMIT 1", (headword, pos)).fetchone() \
        if c is not None else None
    return {"headword": headword, "pos": pos, "entry": r[0]} if r else None


EN_CONTRACTED = {"n't": "not", "'ll": "will", "'re": "are", "'ve": "have", "'m": "am"}
EN_NOT_STEM = {"ca": "can", "wo": "will", "sha": "shall", "ai": "be"}
EN_S_HOSTS = {"it", "he", "she", "that", "there", "here", "what", "who", "where", "how", "when", "why", "this",
              "everything", "nothing", "something", "everyone", "someone", "nobody", "somebody", "let"}


def _en_participle(code, w):
    """The verb whose past participle this word is (gone: go), or None."""
    return next((h for h in w.get("_hits") or () if (h.get("pos") or "") == "verb" and
                 re.search(r"\bparticiple\b", h.get("note") or "") and re.search(r"\bpast\b", h.get("note") or "")),
                None) if w else None


# a contraction's piece spelled out -> its citation form (the lemma a learner looks up)
EN_CITATION = {"is": "be", "am": "be", "are": "be", "was": "be", "were": "be", "has": "have", "had": "have",
               "does": "do", "did": "do"}


def _en_contractions(code, out, words, L):
    """AN ENGLISH CONTRACTION STANDING AS A UNIT OF ITS OWN is its two words (en-tr group D: he'd, couldn't, I'll,
    it's; the negation or the modal was lost where the gloss language has no row for the contraction): he + had
    before a past participle, else he + would; could + not; it + is, or has before a participle; let's: let + us.  A
    possessive 's (the man's) stays; a contraction inside a longer entry (I don't know) is that entry's.  Split
    after the units are made, so every entry holding a contraction is matched first."""
    at = {(w["at"], w["at"] + w["len"]): w for w in words}
    by_start = {w["at"]: w for w in words}
    res = []
    for k, u in enumerate(out):
        w = at.get(tuple(u["span"])) if len(u["pieces"]) == 1 else None
        if w is None or u["kind"] == "name":
            res.append(u)
            continue
        f = w["fold"]
        m = re.match(r"(.+?)(n't|'ll|'re|'ve|'m|'d|'s)$", f)
        if not m or not m.group(1).isalpha():
            res.append(u)
            continue
        stem, tail = m.group(1), m.group(2)
        nxt = next((x for x in words if x["at"] > w["at"] + w["len"] - 1 and x["i"] == w["i"] + 1), None)
        if nxt is not None and (nxt.get("grammar") == "ADV" or nxt["fold"] in ("not", "never", "just", "already")):
            nxt = words[nxt["i"] + 1] if nxt["i"] + 1 < len(words) else None
        part = _en_participle(code, nxt)
        if tail == "n't":
            first, second = EN_NOT_STEM.get(stem, stem), "not"
            cut = len(stem)
        elif tail == "'s":
            if stem not in EN_S_HOSTS:
                res.append(u)           # (the man's: the possessive)
                continue
            first, second = stem, "us" if stem == "let" else "has" if part else "is"
            cut = len(stem)
        elif tail == "'d":
            first, second = "I" if stem == "i" else stem, "had" if part or (nxt and nxt["fold"] == "better") else "would"
            cut = len(stem)
        else:
            first, second = "I" if stem == "i" else stem, EN_CONTRACTED[tail]
            cut = len(stem)
        a, b = u["span"]
        for text, form, span in ((w["word"][:cut], first, [a, a + cut]), (w["word"][cut:], second, [a + cut, b])):
            # the piece's lemma is its citation form, as every unit's is (is: be, had: have); the form spelled out
            # stays beside it (`expanded`), the tense with it
            lem = EN_CITATION.get(form, form)
            got = _looked_up(code, lem, None)
            hit = next((h for h in got.get("hits") or () if (h.get("headword") or "") == lem), None)
            g = _unit_grammar(code).get(lookup._fold(form, L)) or _unit_grammar(code).get(lookup._fold(lem, L))
            res.append({"span": span, "pieces": [span], "kind": "grammar" if g else "word", "lemma": lem,
                        "entry": _entry_of(hit.get("entry") if hit else None, lem), "checked": u["checked"],
                        "words": [text], "sort": "word", "sure": bool(hit), "source": "rule", "relation": "",
                        "attested": False, "contraction": w["word"], "expanded": form})
        if part is not None and second in ("had", "has", "have"):
            # (the participle after it is its verb's: he'd gone, go)
            for v in out[k + 1:k + 3]:
                if len(v["pieces"]) == 1 and tuple(v["span"]) == (nxt["at"], nxt["at"] + nxt["len"]) and \
                        v["kind"] != "name":
                    v["lemma"] = part["headword"]
                    v["entry"] = _entry_of(part.get("entry"), part["headword"])
    return res


# ENGLISH AUXILIARIES OF SEVERAL WORDS (the second engine lane's table, glossphrase.PERIPHRASTIC; its keys are the
# lemmas): the auxiliary's words as written, the contraction split's pieces among them, folded and joined by spaces
_EN_BE = r"(?:be|am|is|are|was|were|been|being|'m|'s|'re)"
EN_PERIPHRASTIC = [(re.compile(r"%s going to|(?:%s )?gonna" % (_EN_BE, _EN_BE)), "be going to"),
                   (re.compile(r"(?:have|has|had|having) to|(?:have|has|had|'ve|'s|'d) got to|gotta"), "have to"),
                   (re.compile(r"used to"), "used to"),
                   (re.compile(r"%s able to" % _EN_BE), "be able to"),
                   (re.compile(r"ought to"), "ought to"),
                   (re.compile(r"(?:would|'d) rather"), "would rather"),
                   (re.compile(r"%s about to" % _EN_BE), "be about to")]
_EN_NOT_HABIT = re.compile(r"%s|get|gets|got|getting|become|became" % _EN_BE)


def _en_bare_verb(code, word, L):
    """The verb `word` is the bare infinitive of (its headword hit), or None."""
    f = lookup._fold(word, L).replace("\u2019", "'")
    for h in _looked_up(code, f, None).get("hits") or ():
        if (h.get("pos") or "") == "verb" and lookup._fold(h.get("headword") or "", L) == f:
            return h
    return None


def _en_periphrastic(code, out, L):
    """AN ENGLISH AUXILIARY OF SEVERAL WORDS BEFORE A BARE INFINITIVE is one unit, kind grammar, its lemma the table's
    key (are going to play: «are going to» be going to + play; I had to go; I'd rather stay; they were about to leave;
    I'm gonna win), the verb after it a unit of its own (a dictionary's «to go» parted: to inside the auxiliary).  Its
    words are the units' own, so an entry the matching gave (am used to: be used to; to do with; going to the
    station: go to) is left where no bare infinitive follows; «used to» after be or get (is used to cut) is the
    passive's.  A negation inside (isn't going to) leaves it as it was."""
    toks = [(k, j, lookup._fold(w, L).replace("\u2019", "'"), u["pieces"][j] if len(u["pieces"]) == len(u["words"])
             else None) for k, u in enumerate(out) for j, w in enumerate(u["words"])]
    res, k = [], 0
    while k < len(out):
        u = out[k]
        start = next(i for i, t in enumerate(toks) if t[0] == k)
        found = None
        # a negation after the auxiliary's first word (isn't going to, wasn't able to) stays a unit of its own,
        # in the auxiliary's gap
        neg = start + 1 < len(toks) and toks[start + 1][2] in ("not", "n't") and toks[start][0] == k and \
            len(out[toks[start + 1][0]]["words"]) == 1 and len(u["words"]) == 1
        for n, skip in [(n, s) for n in range(5, 0, -1) for s in ((False, True) if neg else (False,))]:
            if start + n > len(toks) or toks[start + n - 1][3] is None or (skip and n < 3):
                continue
            mine = [t for i, t in enumerate(toks[start:start + n]) if not (skip and i == 1)]
            text = " ".join(t[2] for t in mine)
            key = next((key for rx, key in EN_PERIPHRASTIC if rx.fullmatch(text)), None)
            if not key or start + n >= len(toks):
                continue
            if key == "used to" and start > 0 and _EN_NOT_HABIT.fullmatch(toks[start - 1][2]):
                continue
            nk, nj = toks[start + n][0], toks[start + n][1]
            rest = out[nk]["words"][nj:]
            if (len(rest) != 1 and nj) or (nj and toks[start + n - 1][0] != nk):
                continue        # the verb is one word, the end of its unit (to go: go), or opens a unit of its own
                                # that stays whole (had to go back: have to + go back)
            verb = _en_bare_verb(code, rest[0], L)
            if verb is None or any(out[x]["kind"] == "name" for x in range(k, nk + 1)):
                continue
            found = (n, key, nk, nj, verb, mine, skip)
            break
        if not found:
            res.append(u)
            k += 1
            continue
        n, key, nk, nj, verb, mine, skip = found
        pieces = [list(t[3]) for t in mine]
        res.append({"span": [pieces[0][0], pieces[-1][1]], "pieces": pieces, "kind": "grammar", "lemma": key,
                    "entry": _entry_of(None, key), "checked": u["checked"],
                    "words": [out[t[0]]["words"][t[1]] for t in mine], "sort": "word", "sure": True,
                    "source": "rule", "relation": "", "attested": False})
        if skip:
            res.append(out[toks[start + 1][0]])
        if nj:                  # the verb parted from the dictionary's «to go»
            v = out[nk]
            span = list(v["pieces"][nj])
            res.append({"span": span, "pieces": [span], "kind": "word", "lemma": verb["headword"],
                        "entry": _entry_of(verb.get("entry"), verb["headword"]), "checked": v["checked"],
                        "words": [v["words"][nj]], "sort": "word", "sure": True, "source": "rule", "relation": "",
                        "attested": False})
            k = nk + 1
        else:
            k = nk
    return res


def groups(code, sentence, analysis=None, variety=None, register=None, names=None, bounds=None,
           translation_guard=False):
    """THE PHRASES above the units, glossed word by word with the order and the endings they give: the Persian
    ezafe group (خانه‌ی بزرگ پدرش), the verb group of an auxiliary and its participle (شده بود, ha detto).
    -> [{"span", "pieces", "kind": "ezafe" | "verb-group", "units": [indexes into units()], "sure", "source"}].
    A group is never a Unit: its words are each a unit of their own, and a group may hold a unit."""
    got = _kept(code, sentence, analysis, variety, register, names, bounds, translation_guard)
    if not got:
        return []
    us = units(code, sentence, analysis, variety, register, names, bounds, translation_guard)
    at = {tuple(p): k for k, u in enumerate(us) for p in u["pieces"]}
    words = got["words"]
    out = []
    for g in got["units"]:
        if g["layer"] != "phrase":
            continue
        pieces = [[words[p]["at"], words[p]["at"] + words[p]["len"]] for p in g["pieces"]]
        out.append({"span": [pieces[0][0], pieces[-1][1]], "pieces": pieces,
                    "kind": GROUP_KIND.get(g["kind"], g["kind"]),
                    "units": sorted({at[tuple(p)] for p in pieces if tuple(p) in at}), "sure": g["sure"],
                    "source": g["source"]})
    return out


def _words_at(code, unit, analysis=None, sentence=None, variety=None, register=None, names=None, bounds=None):
    """The kept words of read() standing at a unit's pieces: from the sentence's read when it is known (given, the
    analysis's text, or one of the last reads holding these words there), else each piece read alone.

    The sentence's read is the one made with THESE names and register (none given: none), never the last one kept
    whatever its names: a name the read was told of has no ending, the same word read without it may peel one
    (تام: تا + م), and which of the two was kept last is an accident of the order units(), groups() and
    unit_links() ran in.  So with the chunks' `bounds` too: an ezafe is put on a word by its GROUP, and a group
    never crosses a chunk, so the read without bounds has an «-e of» at the end of a chunk that the read with them
    has not, and a sentence read a second time ended differently (a0.8.7).  The read made with THESE bounds first;
    then, as where none are given, the one without bounds or guard."""
    _fresh_dictionaries()
    want = [tuple(p) for p in unit.get("pieces") or [unit["span"]]]
    texts = unit.get("words") or []
    if sentence is None and analysis is not None:
        sentence = getattr(analysis, "text", None)
    reads = []
    key = _key_of(code, variety)
    reg, nm = register or "", tuple(sorted(names)) if names else ()
    want_b = tuple(tuple(int(x) for x in b) for b in bounds or ())
    if sentence is not None:
        norm = unicodedata.normalize("NFC", sentence)
        aid = _analysis_key(code, analysis)
        with _READS_LOCK:
            found = sorted((b != want_b, bool(b or g), n) for n, ((k, s_, a_, r_, n_, b, g, kinds), r)
                           in enumerate(_READS.items())
                           if (k, s_, a_, r_, n_, kinds) == (key, norm, aid, reg, nm,
                                                            (GRAMMAR_FILE_KINDS, GRAMMAR_COMPOUNDS)))
            items = list(_READS.values())
            reads = [items[n] for *_order, n in found[:1]]
        if not reads:
            got = _kept(code, sentence, analysis, variety, register, names)
            reads = [got] if got else []
    else:
        # no sentence known: the last reads of the language made with these names and register (the last first)
        with _READS_LOCK:
            reads = [r for (k, _s, _a, r_, n_, *_rest), r in reversed(_READS.items())
                     if k == key and (r_, n_) == (reg, nm)]
    for r in reads:
        by = {(w["at"], w["at"] + w["len"]): w for w in r["words"]}
        if all(p in by for p in want) and (not texts or [by[p]["word"] for p in want] == list(texts)):
            return [(by[p], p[0]) for p in want]
    out = []
    for n, p in enumerate(want):
        text = texts[n] if n < len(texts) else ""
        got = _kept(code, text, None, variety, register, names) if text else None
        if got and got["words"]:
            out.append((got["words"][0], p[0]))
    return out


def _cli(argv):
    import sys
    if len(argv) < 3:
        print("usage: glossunits.py <code> <sentence> [--no-analyzer] [--gloss it]", file=sys.stderr)
        return 2
    code, sentence = argv[1], argv[2]
    analysis = False if "--no-analyzer" in argv else "auto"
    gloss = argv[argv.index("--gloss") + 1] if "--gloss" in argv else "en"
    print(json.dumps(read(code, sentence, analysis=analysis, gloss=gloss), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(_cli(sys.argv))


# ------------------------------------------------------------------------------------------------------------ clauses
# THE SENTENCE CUT INTO ITS CLAUSES (a0.8.7 6.M.1): a stretch a translator can take alone comes out shorter and closer
# to the source's words, and core takes a chunk's piece from it.  At the analyzer level by the parse, at the
# dictionary level by punctuation and the language's conjunctions; never through a unit or a group, only at a chunk
# boundary where the chunks are given, and a clause with no verb, or of one or two words, joins its neighbour.

CLAUSE_RELATIONS = ("root", "ccomp", "advcl", "acl", "csubj", "parataxis", "conj", "list")
CLAUSE_MARKS = ",;:—–،؛、，；：()（）"
OPEN_QUOTES = "«“„\"'‘「『（("
CLOSE_QUOTES = "»”\"'’」』）)"
# the words that open a clause at the dictionary level, beyond the grammar tables' CCONJ and SCONJ (a word the
# table names otherwise, or a table that names none)
CLAUSE_OPENERS = {
    "fa": ("که", "و", "ولی", "اما", "اگر", "وقتی", "چون", "زیرا", "تا", "یا", "پس", "بلکه", "چونکه", "درحالیکه"),
    "tr": ("ve", "ama", "fakat", "çünkü", "ki", "ya", "veya", "ancak", "eğer", "oysa", "yoksa", "halbuki"),
    "hi": ("कि", "और", "लेकिन", "पर", "क्योंकि", "जब", "अगर", "तो", "या", "जो", "जिसे", "जिसने", "जहाँ"),
    "ar": ("و", "ثم", "لكن", "لكنّ", "أن", "أنّ", "إن", "إنّ", "لأن", "لأنّ", "إذا", "عندما", "الذي", "التي", "حتى", "أو"),
    "fr": ("et", "mais", "ou", "car", "donc", "que", "qu'", "qui", "quand", "si", "parce", "lorsque", "puisque", "dont"),
    "es": ("y", "pero", "o", "que", "porque", "cuando", "si", "aunque", "donde", "pues", "mientras"),
    "ca": ("i", "però", "o", "que", "perquè", "quan", "si", "encara", "on", "mentre"),
    "it": ("e", "ma", "o", "che", "perché", "quando", "se", "anche", "dove", "mentre", "però"),
    "en": ("and", "but", "or", "that", "because", "when", "if", "although", "while", "which", "who", "where", "so"),
    "de": ("und", "aber", "oder", "dass", "weil", "wenn", "als", "ob", "obwohl", "denn", "sondern", "der", "die",
           "das", "wo"),
    "zh": ("但是", "但", "可是", "因为", "所以", "如果", "虽然", "而且", "然后", "或者", "并且", "要是", "因此"),
}
# an infinitive opens a clause of its own only after these (a purpose)
PURPOSE_MARKS = ("per", "pour", "para", "afin", "to", "um", "in order", "perché")
# Japanese: a clause ends AFTER these, where a predicate stands before them (読むから, 高いけど, 来たので)
JA_CLAUSE_ENDERS = ("から", "ので", "けど", "けれど", "けれども", "が", "のに", "ば", "たら", "なら", "と")


def clauses(code, text, cuts=None, variety=None, analysis="auto"):
    """THE SENTENCE'S CLAUSES as character ranges [(start, end)] that cover `text` in order, each a stretch that can
    be translated alone.  `cuts`: the chunks' boundaries as character offsets (where each chunk starts, or ends):
    a clause is cut only where one lies between two words, so every chunk is whole in one clause.  `analysis` as
    read's ("auto": the installed analyzer; False: the dictionary alone).  A sentence of one clause answers
    [(0, len(text))]; a language with no dictionary too."""
    text = text or ""
    whole = [(0, len(text))]
    if not text.strip():
        return whole
    key = _key_of(code, variety)
    got = _kept(code, text, analysis, variety, None, None, None)
    if not got or len(got["words"]) < 3:
        return whole
    L = languages.get_or_default(key)
    words, lex = got["words"], got["units"]
    n = len(words)
    # (1) where a cut may fall: before word k, never through a unit, a group or a stop's other side
    tied = set()
    for u in lex:
        ps = sorted(u["pieces"])
        tied |= set(range(ps[0] + 1, ps[-1] + 1))
    for k in range(1, n):
        if set(words[k - 1].get("groups") or ()) & set(words[k].get("groups") or ()):
            tied.add(k)

    def gap(k):
        return text[words[k - 1]["at"] + words[k - 1]["len"]:words[k]["at"]]

    def at_cut(k):
        if cuts is None:
            return True
        lo, hi = words[k - 1]["at"] + words[k - 1]["len"], words[k]["at"]
        return any(lo <= c <= hi for c in cuts)
    # a quotation (« … », “ … ”, 「 … 」) of up to a dozen words is one stretch, cut at its edges: its «he said» apart
    edges = set()
    for m in re.finditer(r"«[^»]*»?|“[^”]*”?|„[^“”]*[“”]?|「[^」]*」?|『[^』]*』?", text):
        inside = [k for k in range(n) if m.start() <= words[k]["at"] < m.end()]
        if not inside:
            continue
        if len(inside) <= 12:
            tied |= set(range(inside[0] + 1, inside[-1] + 1))
        edges |= {inside[0], inside[-1] + 1}
    edges = {k for k in edges if 0 < k < n}
    allowed = {k for k in range(1, n) if k not in tied and at_cut(k)}
    # (2) the cuts the parse or the dictionary propose
    parsed = sum(1 for w in words if w.get("_parse")) >= n * 0.7
    want = _clause_cuts_parsed(words) if parsed else _clause_cuts_listed(code, L, words, gap)
    for k in range(1, n if not parsed else 1):
        # (the dictionary level only: with a parse, a comma inside a clause is no boundary -- مردی که دیروز آمد،
        # دوست من است keeps its relative clause with its noun)
        g = gap(k)
        if any(c in g for c in CLAUSE_MARKS) or any(c in OPEN_QUOTES for c in g.strip()[-1:]) or \
                any(c in CLOSE_QUOTES for c in g.strip()[:1]) and g.strip()[:1] not in ("'",):
            want.add(k)         # punctuation between clauses, a quotation apart from its «he said»
    want |= edges
    closers = _clause_closers(code, L, words, gap, parsed)
    want |= closers
    ks = sorted(k for k in want if k in allowed)
    # (3) the stretches, and those too small or with no verb joined to a neighbour
    spans = [[a, b] for a, b in zip([0] + ks, ks + [n])]

    def verbal(s):
        return any(_clause_verb(words[i]) or (i + 1 in closers and i + 1 < n) for i in range(s[0], s[1]))
    changed = True
    while changed and len(spans) > 1:
        changed = False
        for j, s in enumerate(spans):
            if s[1] - s[0] == 1 or (s[1] - s[0] == 2 and s[1] not in closers and not _finite(words[s[1] - 1])) \
                    or not verbal(s):
                # (two words stand where a verb closes them: Eve gelince | yemek yedim, | …; مادرم گفت | که …)
                # into the next where the language puts its verb last (a verbless stretch waits for its verb),
                # else into the one before; the last always into the one before
                nxt_first = L.code in ("fa", "tr", "hi", "ja", "ko", "ur", "ps") and not verbal(s)
                t = j + 1 if (j + 1 < len(spans) and (nxt_first or j == 0)) else j - 1
                a, b = sorted((j, t))
                spans[a:b + 1] = [[spans[a][0], spans[b][1]]]
                changed = True
                break
    if len(spans) < 2:
        return whole
    out, start = [], 0
    for s in spans[:-1]:
        end = _clause_end(text, words, s[1])
        out.append((start, end))
        start = end
    out.append((start, len(text)))
    return out


def _clause_end(text, words, k):
    """Where the clause ending before word k ends: after word k-1 and the marks that close it (the comma, a closing
    quote), and the space after them; an opening quote stays with the next clause."""
    p = words[k - 1]["at"] + words[k - 1]["len"]
    stop = words[k]["at"]
    opening = OPEN_QUOTES.replace('"', "").replace("'", "") + "—–-"
    last = p
    while p < stop and text[p] not in opening and (
            text[p].isspace() or text[p] in CLAUSE_MARKS or text[p] in CLOSE_QUOTES or text[p] in ".!?…؟।"):
        p += 1
        if not text[p - 1].isspace():
            last = p        # (frère », dit-il: the closing mark and its comma stay with the quotation)
    while last < stop and text[last].isspace():
        last += 1
    return last if text[last:stop].strip() == "" or text[last] in opening else p


def _clause_verb(w):
    """A word that can carry a clause: a verb or an auxiliary by the parse or the dictionary (Japanese: an adjective
    ending a clause too)."""
    p = (w.get("_parse") or [None])[0]
    if p is not None and (p.upos or "") in ("VERB", "AUX"):
        return True
    pos = w.get("pos") or ""
    hits = (w.get("_hits") or ())[:2]
    if pos in ("verb", "aux") or any((h.get("pos") or "") in ("verb", "aux") for h in hits):
        return True
    # a character dictionary names no part of speech: its first sense says it (下雨 «to rain», 去 «to go»)
    return any((h.get("pos") or "") == "character" and re.match(r"(\([^)]*\) )?to \w", str(
        (h.get("senses") or [""])[0] or "").strip()) for h in hits)


def _clause_cuts_parsed(words):
    """BY THE PARSE: each word belongs to the nearest clause head above it (a verb heading the root, a complement, an
    adverbial or relative clause, a conjunct, a parataxis), its subordinator and its «and» with it; a cut where the
    clause changes and neither side comes back later (an embedded clause stays inside the one around it)."""
    at = {}
    for i, w in enumerate(words):
        for p in w.get("_parse") or ():
            at[p.id] = i
    head = {}
    for i, w in enumerate(words):
        p = (w.get("_parse") or [None])[0]
        head[i] = (at.get(p.head) if p is not None and p.head else None,
                   ((p.relation or "") if p is not None else "").split(":")[0],
                   (p.upos or "") if p is not None else "")

    feats = {i: dict(((w.get("_parse") or [None])[0].feats or {}) if (w.get("_parse") or [None])[0] is not None
                     else {}) for i, w in enumerate(words)}

    def is_head(i):
        h, rel, upos = head[i]
        form = feats[i].get("VerbForm") or ""
        if rel == "acl" and form == "Part":
            return False        # a participle stays with its noun (Turkish gelen adam, -DIğI, -AcAk; the man sitting)
        if form == "Inf" and rel != "root" and not any(
                head[j][0] == i and head[j][1] == "mark" and words[j]["fold"]
                in PURPOSE_MARKS for j in head):
            return False        # an infinitive the verb or phrase needs (in grado di fare, fare vedere), unless
                                # it is a purpose (per fare, pour voir, to see)
        return rel in CLAUSE_RELATIONS and (upos in ("VERB", "AUX") or rel == "root" or
                                            upos in ("ADJ", "NOUN", "PROPN", "PRON") and
                                            any(head[j][0] == i and head[j][1] == "cop" for j in head) or
                                            (rel != "conj" and upos in ("ADJ", "NOUN", "PROPN")) and
                                            any(head[j][0] == i and head[j][1] == "nsubj" for j in head))

    def owner(i):
        seen = 0
        while seen < 40:
            if is_head(i):
                return i
            h = head[i][0]
            if h is None:
                return i
            i, seen = h, seen + 1
        return i
    lab = [owner(i) for i in range(len(words))]
    runs = []
    for i, x in enumerate(lab):
        if not runs or runs[-1][0] != x:
            runs.append([x, i])
    out = set()
    for r in range(1, len(runs)):
        left, right = runs[r - 1][0], runs[r][0]
        later = {x for x, _i in runs[r:]}
        earlier = {x for x, _i in runs[:r]}
        if left not in later and right not in earlier:
            out.add(runs[r][1])
    return out


# Turkish: the ending that makes a verb form close its clause (glossendings' piece keys), and the postpositions that
# close one after a verbal noun or participle (geldikten sonra, gittiği için, okumak için, gitmeden önce)
TR_CONVERB_KEYS = ("when", "and then", "while", "by", "if")
TR_CLAUSE_POSTP = ("sonra", "önce", "için", "zaman", "kadar", "beri", "diye", "halde", "rağmen", "gibi")
FA_SUBORDINATORS = ("وقتی", "اگر", "چون", "هنگامی", "تا", "زیرا", "چونکه", "وقتیکه", "هرگاه", "درحالیکه", "اگرچه")


def _ending_keys(w):
    e = w.get("endings") or {}
    return [x.get("key") for x in (e.get("pieces") or ())] if isinstance(e, dict) else []


def _finite(w):
    """A finite verb: by the parse a verb or auxiliary with no non-finite form; by the dictionary a verb."""
    p = (w.get("_parse") or [None])[0]
    if p is not None:
        form = dict(p.feats or {}).get("VerbForm") or ""
        return (p.upos or "") in ("VERB", "AUX") and form in ("", "Fin")
    return _clause_verb(w)


def _converb(code, w, nxt):
    """A verb form that closes its clause without being finite: Turkish -(y)Ip -(y)IncA -(y)ArAk -(y)ken -mAdAn
    -sA (by the parse's VerbForm=Conv or the ending's name), Hindi -कर / -के and -ते हुए, Japanese a て-form before
    anything but a verb (拾って 家に: no 持って帰る)."""
    p = (w.get("_parse") or [None])[0]
    form = dict(p.feats or {}).get("VerbForm") if p is not None else ""
    if code == "tr":
        keys = _ending_keys(w)
        verbal = (p is not None and (p.upos or "") == "VERB") or _clause_verb(w)
        if form == "Conv" or bool(keys) and verbal and (keys[-1] in TR_CONVERB_KEYS or keys[-1] == "without"
                                                         and re.search(r"m[ae]d[ae]n$", w["fold"])):
            return True
        # with no parse, by its shape where the dictionary has a verb for it (gelince, alıp, açarken, gitmeden)
        hits = w.get("_hits") or ()
        return p is None and any((h.get("pos") or "") == "verb" or "converb" in (h.get("note") or "") for h in hits) \
            and bool(re.search(r"(y?[ıiuü]p|y?[ıiuü]nc[ae]|y?[ae]r[ae]k|y?ken|m[ae]d[ae]n|m[ae]ks[ıi]z[ıi]n)$",
                               w["fold"]))
    if code == "hi":
        # (कर after a verb's stem, not before its auxiliary: खा कर | …, never ऐसा कर रहा है; के is the genitive)
        aux = nxt is not None and re.match(r"(रह|सक|चुक|दि|ली|लि|जा|पा|गय|गई|गए)", nxt["fold"])
        return (w["fold"] in ("कर", "करके") and nxt is not None and not aux and w["i"] > 0) or \
            (w["fold"] == "हुए" and nxt is not None) or \
            bool(re.search(r"(कर|करके)$", w["fold"])) and len(w["fold"]) > 3 and _clause_verb(w) and not aux
    if code == "ja":
        if w["word"] in ("について", "によって", "として", "にとって", "に対して", "において", "をもって", "によると",
                         "に関して", "にわたって", "に従って", "に応じて", "に沿って", "にして", "で", "て"):
            return False        # a particle made of a て-form is no clause (マリファナについて トムと議論した)
        if w["word"] in ("ついて", "よって", "とって", "対して", "おいて", "関して", "わたって", "従って", "応じて",
                         "沿って", "もって"):
            return False
        return bool(re.search(r"[てで]$", w["word"])) and _clause_verb(w) and nxt is not None and \
            not _clause_verb(nxt) and nxt["word"] not in ("いる", "ある", "おく", "しまう", "みる", "くる", "いく",
                                                          "もらう", "くれる", "あげる", "ください", "から", "も", "は")
    return form == "Conv" and code not in ("fr", "es", "it", "ca", "en", "de")


def _clause_closers(code, L, words, gap, parsed):
    """Where a clause closes whatever the parse joins (a cut before k): after a converb; after a postposition that
    follows a verbal noun or participle (Turkish); after a finite verb before a comma, a relative clause excepted
    (its noun comes back after it)."""
    base = code.split(".")[0]
    out = set()
    n = len(words)
    for i in range(n - 1):
        w, nxt = words[i], words[i + 1]
        if _converb(base, w, nxt):
            out.add(i + 1)
        if base == "tr" and w["fold"] in TR_CLAUSE_POSTP and i > 0 and not gap(i).strip() and not \
                (words[i - 1].get("_parse") and _finite(words[i - 1])) and re.search(
                    r"([dt][ıiuü]kt[ae]n|m[ae]k|m[ae]d[ae]n|[dt][ıiuü]ğ[ıiuü]?n?[ıiuü]?|[ae]c[ae]ğ[ıiuü]?n?[ıiuü]?)$",
                    words[i - 1]["fold"]):
            # (a postposition after a verbal noun or participle closes its clause: gittikten sonra, okumak için)
            out.add(i + 1)
        if "," in gap(i + 1) or "،" in gap(i + 1) or "、" in gap(i + 1) or "，" in gap(i + 1):
            p = (w.get("_parse") or [None])[0]
            rel = ((p.relation or "") if p is not None else "").split(":")[0]
            if _finite(w) and rel not in ("acl",):
                out.add(i + 1)
    return out


def _clause_cuts_listed(code, L, words, gap):
    """BY THE DICTIONARY: before a conjunction or subordinator (the language's list and its grammar table's CCONJ
    and SCONJ); Japanese after a clause-ending particle that follows a predicate, Chinese before its own."""
    base = code.split(".")[0]
    gram = _unit_grammar(code)
    opens = {lookup._fold(x, L) for x in CLAUSE_OPENERS.get(base, ())}
    out = set()
    for k in range(1, len(words)):
        w = words[k]
        if base == "ja":
            prev = words[k - 1]
            if prev["word"] in JA_CLAUSE_ENDERS and k >= 2 and (
                    _clause_verb(words[k - 2]) or (words[k - 2].get("pos") or "") == "adj" or
                    re.search(r"[いただすくるうつむぶぬぐ]$", words[k - 2]["word"])):
                out.add(k)
            elif re.search(r"[てで]$", prev["word"]) and _clause_verb(prev) and "、" in gap(k):
                out.add(k)
            continue
        cls = (gram.get(w["fold"]) or {}).get("class") or ""
        if w["fold"] in opens or cls in ("CCONJ", "SCONJ"):
            out.add(k)
    return out


# ------------------------------------------------------------------------------------------ units over chunks
def unit_links(code, sentence, spans, analysis=None, variety=None, names=None):
    """THE UNITS THE CUT PARTED (lane A's division takes them: the unit's translation words go to its head's chunk,
    the other chunk's piece is "said with" it).  `spans`: the chunks' [start, end] in the sentence, as core hands
    them to glossdistribute.  -> [{"lemma", "kind", "certainty", "senses_one", "entry", "source",
    "head": {"chunk", "span", "word"}, "others": [{"chunk", "span", "word"}], "chunks": [chunk indexes]}],
    one per SURE unit the parse joins whose pieces lie in more than one chunk (source "units"), and one per word
    that cannot be said without its head and was cut from it (kind "bound", source "parse", its "relation":
    BOUND_RELATIONS below), in the order of their first piece; [] where none is.

    The units are read WITHOUT the chunks' bounds (with them no unit crosses a chunk: units(bounds=)).  The HEAD is
    the piece the parse makes the unit's root -- the one whose parsed head lies outside the unit's pieces (the verb
    of es handelte sich um, توضیح دادن's دادن); with no parse to say, the first."""
    spans = [list(s) for s in spans or ()]

    def chunk_of(at):
        return next((c for c, (a, b) in enumerate(spans) if a <= at < b), None)

    out = []
    for u in units(code, sentence, analysis=analysis, variety=variety, names=names):
        pieces = u.get("pieces") or []
        if len(pieces) < 2 or not u.get("sure") or (u.get("checked") != "parse" and u.get("kind") != "name"):
            continue            # (as the cut's hold: a phrase the parse does not join is none, encore que over ne … que)
        where = [chunk_of(p[0]) for p in pieces]
        if None in where or len(set(where)) < 2:
            continue
        head = _link_head(sentence, pieces, analysis, u)
        out.append({"lemma": u.get("lemma"), "kind": u.get("kind"), "certainty": u.get("certainty"),
                    "senses_one": u.get("senses_one"), "entry": u.get("entry"),
                    "head": {"chunk": where[head], "span": pieces[head], "word": sentence[pieces[head][0]:pieces[head][1]]},
                    "others": [{"chunk": where[k], "span": p, "word": sentence[p[0]:p[1]]}
                               for k, p in enumerate(pieces) if k != head],
                    "chunks": sorted(set(where)), "source": "units"})
    out += _bound_links(sentence, spans, analysis, chunk_of, {tuple(p) for x in out for p in
                                                             [x["head"]["span"]] + [o["span"] for o in x["others"]]},
                        code=_key_of(code, variety))
    return sorted(out, key=lambda x: min([x["head"]["span"][0]] + [o["span"][0] for o in x["others"]]))


# A WORD THAT CANNOT BE SAID WITHOUT ITS HEAD, by the parse's relation (every language, UD's names): the reflexive or
# expletive of a verb (sich halten, s'en aller), a verb's particle (schüttelte … ab), a modal or auxiliary before its
# verb (باید … توضیح بدهم), a fixed or flat piece (Herr Vorsteher, ne … que), a negation.  Where the cut has put it in
# another chunk than its head, unit_links gives it as a link of kind "bound" with the relation (certainty "parse").
BOUND_RELATIONS = ("expl", "expl:pv", "expl:pass", "expl:impers", "compound:prt", "compound:lvc", "aux", "aux:pass",
                   "fixed", "flat", "flat:name", "flat:foreign", "goeswith")


def _bound_links(sentence, spans, analysis, chunk_of, taken, code=None):
    """The "bound" links of unit_links: BOUND_RELATIONS, a negation, a reflexive (Reflex=Yes: sich, uns of a
    reflexive verb, which UD calls obj), and the preposition a verb governs where the dictionary has the two
    together (venir de: «Cela vient, | … de ce»), with the reflexive where the verb has one (sich handeln um)."""
    if analysis is None or not getattr(analysis, "ok", False):
        return []
    words = {}
    for t in analysis.tokens:
        for w in t.parsed():
            if w.start is not None and w.end is not None:
                words[(w.source, w.id)] = w
    out = []
    for w in words.values():
        rel = w.relation or ""
        feats = w.feats or {}
        neg = feats.get("Polarity") == "Neg" and rel.startswith("advmod")
        reflexive = feats.get("Reflex") == "Yes" and rel.split(":")[0] in ("obj", "iobj", "expl")
        h = words.get((w.source, w.head))
        if h is None:
            continue
        if rel == "case" and code:
            # the preposition of a verb's oblique: linked to the verb where the dictionary has them together
            v = words.get((h.source, h.head))
            if v is not None and (v.upos or "") in ("VERB", "AUX") and (h.relation or "").split(":")[0] in \
                    ("obl", "obj", "iobj", "nmod") and _has_head(code, (v.lemma or "") + " " + (w.lemma or w.surface or ""),
                                                                 refl=_reflexive_of(words, v)):
                h, rel = v, "governs"
            else:
                continue
        elif rel not in BOUND_RELATIONS and not neg and not reflexive:
            continue
        a, b = chunk_of(w.start), chunk_of(h.start)
        if a is None or b is None or a == b or (w.start, w.end) in taken:
            continue
        out.append({"lemma": "%s … %s" % (w.lemma or w.surface, h.lemma or h.surface) if w.start < h.start else
                    "%s … %s" % (h.lemma or h.surface, w.lemma or w.surface),
                    "kind": "bound", "relation": "reflexive" if reflexive else rel or "advmod:neg", "certainty": "parse",
                    "senses_one": None,
                    "entry": None, "source": "parse",
                    "head": {"chunk": b, "span": [h.start, h.end], "word": sentence[h.start:h.end]},
                    "others": [{"chunk": a, "span": [w.start, w.end], "word": sentence[w.start:w.end]}],
                    "chunks": sorted({a, b})})
    return out


def _link_head(sentence, pieces, analysis, u):
    """Which piece of a unit is its head (unit_links): by the parse, else the first."""
    if analysis is not None and getattr(analysis, "ok", False):
        words = []
        for t in analysis.tokens:
            for w in t.parsed():
                if w.start is not None and w.end is not None:
                    words.append(w)
        inside = {}
        for k, (a, b) in enumerate(pieces):
            for w in words:
                if a <= w.start < b:
                    inside.setdefault(w.id, k)
        roots = [inside[w.id] for w in words if w.id in inside and (w.head is None or w.head not in inside)]
        if roots:
            return roots[0]
    return 0


def _reflexive_of(words, v):
    """The reflexive pronoun's lemma a verb takes in this sentence (sich, se), or ''."""
    for w in words.values():
        if w.head == v.id and w.source == v.source and (w.feats or {}).get("Reflex") == "Yes":
            return w.lemma or w.surface or ""
    return ""


def _has_head(code, head, refl=""):
    """Does the bilingual dictionary have this headword (or it with the verb's reflexive before it: sich handeln um,
    se moquer de)?"""
    c = lookup._conn(code)
    if c is None or not head.strip():
        return False
    for h in ([refl + " " + head] if refl else []) + [head]:
        if c.execute("SELECT 1 FROM entry WHERE headword = ? LIMIT 1", (h,)).fetchone():
            return True
    return False
