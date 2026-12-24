#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE READER OF A DICTIONARY LINE (lane dict, a0.8.7): what a sense's line gives as equivalents, and what it only
explains.  The owner, 2026-12-23: "the thing that cuts the dictionary line should be smarter".

The compiled lexicon (lib/glosslexicon.py, lane core) used to cut a line at every comma and keep the short pieces:
"Used other than figuratively or idiomatically: see live, in." gave `in`, "God, seen as self-sufficient and
self-existent." gave `God`, "name of the letter K, k" gave `k`, "To rely on, trust, or expect." gave `or expect`.
This module reads the line instead, by three things in this order, and says which decided (`why`):

1 what the line itself says it is: a pointer to the unit's parts (owndict.unpoint), a form of another word ("plural
  of X"), a letter's or a sign's name, or an explanation by its opening words ("Used to ...", "Indicating ...");
2 its grammar: `;` parts before `,` pieces, a parenthesis is a note, coordination read ("to rely on, trust, or
  expect" -> to rely on, to trust, to expect), pieces a list only when parallel (all "to ..." or all bare, none a
  clause); a clause after the comma ("God, seen as ...") makes the line an explanation (its `head` is said, no
  equivalent); a qualifier ("dog, especially a small one") keeps the head;
3 the English dictionary on the computer (dict/en.db) as a check: a one-word piece is kept only when the English
  dictionary has it with a part of speech the entry's can have.  Without that dictionary the reader still works by
  1 and 2, and keeps what they keep.

Unsure means `explanation`, never an equivalent.

The dump's own marks (each sense's `links`, `raw_glosses`) would say outright which piece is one linked term; a
dictionary as built today does not keep them (entry.sense_tags keeps the sense's tags and facts only), so this reader
works on the text alone and takes `links` when a caller has them.

`synonyms(definition, lang)` is the same question for a language's own dictionary: which words of a definition, in
the language itself, are its synonyms.
"""
import os
import re
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# RAISE IT when the reading changes: lib/glosslexicon.py's RULES follows it.
RULES = 4

KINDS = ("equivalents", "explanation", "parts", "form", "name")

_PAREN = re.compile(r"\([^()]*\)|\[[^\[\]]*\]|（[^（）]*）|【[^【】]*】")
# a form of another word: "plural of X", "Alternative spelling of X", "past participle of X", "synonym of X"
_FORM = re.compile(
    r"^(?:[\w'-]+\s+){0,5}(?:form(?!\s+of\s+address)|forms|spelling|plural|singular|variant|participle|stem|abbreviation|contraction|"
    r"romanization|romanisation|transliteration|inflection|tense|comparative|superlative|feminine|masculine|"
    r"neuter|gerund|imperative|infinitive|misspelling|synonym|initialism|acronym|clipping|ellipsis|apocope|"
    r"syncope|diminutive|augmentative|nominalization|conjugation|declension|causative|"
    # "person of high rank" is a person: only grammar's person, case, mood and aspect point to another word
    r"(?:first|second|third|nominative|accusative|genitive|dative|locative|ablative|instrumental|vocative|"
    r"subjunctive|conditional|indicative|perfective|imperfective|progressive)[\s-]+(?:[\w-]+\s+){0,2}"
    r"(?:person|case|mood|aspect|form)|"
    r"passive|reflexive|reciprocal|negative|potential|cooperative|compound|combination)\s+of\b|"
    r"^(?:see|cf\.?|compare)\s+(?!(?:you|ya|to|that|it|through|off|here|out|fit)\b)\S|^(?:only\s+)?used\s+(?:only\s+)?in\s+\S{1,12}(?:\s*\([^()]*\))?$", re.I)
# a letter's or a sign's name: "name of the letter K, k", "The twenty-first letter of the Persian alphabet"
_NAME = re.compile(
    r"^(?:the\s+|a\s+|an\s+)?name\s+of\b|"
    r"\b(?:letter|kana|syllable|digit|numeral|radical|glyph|ligature|diacritic|grapheme|character|symbol)s?\b.*"
    r"\b(?:alphabet|script|abjad|abugida|syllabary|writing|orthography)\b|"
    r"^(?:the\s+)?(?:[\w-]+\s+){0,3}(?:script\s+)?(?:letter|kana|syllable)\s+\S{1,3}(?:\s|,|$)|"
    r"^(?:the\s+)?(?:[\w-]+\s+){0,2}(?:hiragana|katakana)\b", re.I)
# the opening words of an explanation: what the word does or is, not what it means.  They make the whole `;` part
# an explanation.
_OPENERS = re.compile(
    r"^(?:(?:often|also|usually|chiefly|mainly|sometimes|frequently|generally|especially)\s+)?"
    r"(?:used\s+\w|indicat(?:es|ing)\b|express(?:es|ing)\b|denot(?:es|ing)\b|signif(?:ies|ying)\b|"
    r"marks?\s+(?:the|a|an|that|which|its|off|out)\b|marking\s+(?:the|a|an|that|which|its)\b|marker\s+(?:of|for|that)\b|introduc(?:es|ing)\b|forms\b|forming\b|turns\s+(?:a|an|the|into|it)\b|"
    r"a\s+(?:term|word|expression|particle|suffix|prefix|marker|title|form)\s+(?:of|for|used|that|which|indicating)\b|"
    r"an\s+(?:expression|interjection|exclamation|honorific|intensifier)\s+(?:of|for|used|that|which)\b|"
    r"to\s+do\s+with\b|belonging\s+to\s+(?:him|her|it|them|us|me|you|whom|one|oneself|themselves)\b|"            # "To do with time; Each, per, in, on, by": a label of the part
    r"(?:the\s+)?(?!state\s+of\s+the\s+art)(?:act|state|quality|condition|process|fact|practice)\s+of\b|"
    r"(?:one|someone|somebody|something|anyone|anything|a\s+person|a\s+thing|a\s+place)\s+"
    r"(?:who|that|which|whom|where)\b|"
    r"(?:interjection|exclamation|particle|suffix|prefix|infix|classifier|counter|measure\s+word)\b(?=\s*\S)|"
    # "The person spoken to, as an object", "The people spoken, or written to": who the word is, not a word for it
    r"(?:the\s+)?(?:person|persons|people|ones?)\s+(?:spoken|written|addressed|being|who|whom|that)\b|"
    # "Causative suffix.", "Sentence-final interrogative particle.": a word of grammar named, not translated
    r"(?!(?:a|an|the)\s)(?:[\w-]+\s+){1,3}(?:suffix|prefix|infix|particle|marker|classifier|enclitic|clitic|affix)\.?$|"
    # a place's line says what it is: "a river in Tuscany", "a municipality of Bavaria" (a name's label is read apart)
    r"(?:a|an|the)\s+(?:[\w-]+\s+){0,3}(?:town|city|village|hamlet|river|lake|mountain|island|county|province|"
    r"prefecture|district|region|state|country|municipality|comune|frazione|commune|suburb|neighbourhood|"
    r"neighborhood|capital|kingdom|dynasty|locality|settlement|township|ward|street|station|tribe|genus|"
    r"species|barangay|parish|borough|canton|oblast|raion|governorate|emirate|subprefecture|neighbourhood)"
    r"\s+(?:in|of|on|near|from|located|that|which|between)\b)", re.I)
# these begin a description when the piece is long ("having a hole in it", "relating to liberation"): that piece
# is left out, the others stay ("pierced, bored, perforated", "liberational")
_WEAK = re.compile(r"^(?:having|relating|related|pertaining|belonging|causing|consisting|resembling|referring|"
                   r"serving|said|applied|corresponding|similar|equivalent|being|made|done|full|capable|able|"
                   r"characteri[sz]ed|containing|lacking|without|like)\b", re.I)
# a name's line: "a male given name, Shakir", "a surname, Samii, Samiei": the label, then the name's forms
_NAME_LABEL = re.compile(r"^(?:a|an|the)\s+(?:[\w-]+\s+){0,2}(?:given\s+name|surname|"
                         r"patronymic|nickname|name)\b", re.I)
# a piece that begins this way after the head qualifies it: the head is still the equivalent
_QUALIFIER = re.compile(r"^(?:especially|specifically|esp\.?|usually|often|typically|generally|particularly|mainly|chiefly|"
                        r"mostly|commonly|normally|e\.g\.|i\.e\.|including|such\s+as|in\s+particular|"
                        r"etc\.?)\b", re.I)
# a piece that begins this way after the head is a clause about it: the line explains
_CLAUSE = re.compile(r"^(?:(?:seen|used|considered|regarded|known|called|given|taken|held|thought|believed)"
                     r"\s+(?:as|to|for|in|by|with|when|of|on|after|especially|chiefly|mainly|only)\b|"
                     r"which|who|whom|whose|when|where|whereby|because(?!\s+of\b)|since|although|though|whether)\b",
                     re.I)
# a piece beginning with one of these is a remark, left out alone: "not having had enough sleep", "but not ..."
_REMARK = re.compile(r"^(?:but|not|even|notably|formerly|originally|originating|native|present|closely|"
                     r"either|neither)\b", re.I)
# a piece beginning with one of these is a fragment for a noun, a verb or a name ("of Angola", "from Arabic"), and
# an equivalent for an adverb, an adjective or a preposition ("in power", "in short", "from the beginning")
_PREP = re.compile(r"^(?:of|in|on|at|from|by|with|for|into|onto|toward|towards|under|over|within|through|via|"
                   r"as|than|about|after|before|between|among|against|upon)\b", re.I)
_FINITE = re.compile(r"(?<![-\w])(?<!'s\s)(?:is|are|was|were|has|does|did|can|could|will|would|shall|should|may|might|"
                     r"must)(?![-\w])")         # written small: "May-December relationship" says no "may"
_SYNONYM = re.compile(r"^(?:(?:[\w-]+\s+){0,2}synonym|alternative\s+(?:form|spelling)|variant(?:\s+form)?|"
                      r"(?:[\w-]+\s+)?spelling)\s+of\b", re.I)
_ARTICLE = re.compile(r"^(?:a|an|the)\s+", re.I)
# a piece that names a word of grammar is a description of the word, not a word for it: "the indefinite article",
# "second-person personal pronoun", "a copula"
_GRAMMAR_NAME = re.compile(r"\b(?:article|pronoun|preposition|postposition|conjunction|particle|suffix|prefix|"
                           r"classifier|copula|auxiliary|determiner|interjection|demonstrative)s?$", re.I)
# "X, one who is hired ...", "passenger, someone who is riding": a description of X after it; X is the equivalent
_RELATIVE = re.compile(r"^(?:one|someone|somebody|something|a\s+person|a\s+thing|those|anyone)\s+(?:who|that|which|whom)"
                       r"\b|^(?:who|which|that)\s", re.I)
# the marks of gender and number a translation table writes between its forms: "tuo m tua f tuoi m pl tue"
_MARK = frozenset(("m", "f", "n", "c", "pl", "sg", "du", "or", "m pl", "f pl", "n pl", "mf", "m/f", "f/m"))
_BARE_JUNK = re.compile(r"[=\"“”«»<>|{}]|\d{3,}")

# which parts of speech a one-word English equivalent may have, for an entry of this part of speech (broad: an
# adjective's line gives participles, an adverb's a Japanese mimetic's -ing words); an entry of a part of speech not
# here (a phrase, an interjection, a particle, a character...) takes any.  A verb's one bare word must be a verb.
_POS_OK = {
    "verb": {"verb"},
    "noun": {"noun", "name", "pron", "num", "adj", "phrase"},
    "name": {"name", "noun", "adj"},
    "adj": {"adj", "verb", "noun", "num", "adv", "phrase", "prep_phrase"},
    "adv": {"adv", "adj", "prep_phrase", "phrase", "prep", "conj", "noun", "verb", "intj"},
    "num": {"num", "noun", "adj"},
}
# THE CHECK REFUSES A CONTRADICTION, NOT A STRANGER.  An English word the dictionary has only as a word of grammar
# (a preposition, a conjunction, an article...) is no equivalent of a noun, a verb, an adjective, an adverb or a name:
# "live in", a verb, never gives "in".  A word it does not have at all (wished-for, white-skinned) is not refused: the
# line's own grammar has already made it a piece of a list.
_CONTENT = {"noun", "verb", "adj", "adv", "name", "num", "phrase", "intj", "prep_phrase", "proverb", "character"}
_GRAMMAR = {"prep", "conj", "det", "article", "pron", "particle", "postp", "contraction", "prefix", "suffix",
            "infix", "interfix", "circumfix", "punct", "symbol"}


def _pos(p):
    p = (p or "").strip().lower()
    return {"adjective": "adj", "adverb": "adv", "preposition": "prep", "postposition": "postp",
            "conjunction": "conj", "pronoun": "pron", "determiner": "det", "proper noun": "name",
            "numeral": "num"}.get(p, p)


# ---------------------------------------------------------------- the English dictionary, as a check
_EN = {"conn": None, "path": None, "cache": {}}
_EN_LOCK = threading.Lock()


def _en_pos(word, exact=False):
    """The parts of speech dict/en.db gives `word` (as written, or lower-cased): a set, empty when it has none;
    None when the English dictionary is not installed."""
    import lookup
    path = lookup.path_for("en")
    with _EN_LOCK:
        if _EN["path"] != path:
            _EN.update(conn=None, path=path, cache={})
            if os.path.exists(path):
                import sqlite3
                try:
                    _EN["conn"] = sqlite3.connect("file:%s?mode=ro" % path, uri=True, check_same_thread=False)
                except Exception:                           # noqa: BLE001  unreadable: as if not installed
                    _EN["conn"] = None
        c = _EN["conn"]
        if c is None:
            return None
        key = (word, exact)
        if key not in _EN["cache"]:
            got = set()
            try:
                for w in dict.fromkeys([word] if exact else [word, word.lower()]):
                    got |= {p for (p,) in c.execute("SELECT pos FROM entry WHERE headword = ?", (w,))}
                    if not exact:                  # siblings, went, lips: a form of a headword, with the headword's
                        got |= {p for (p,) in c.execute("SELECT e.pos FROM form f JOIN entry e ON e.id = f.entry_id "
                                                         "WHERE f.form = ? LIMIT 20", (w,))}
            except Exception:                               # noqa: BLE001
                got = set()
            if len(_EN["cache"]) > 100000:
                _EN["cache"].clear()
            _EN["cache"][key] = got
        return _EN["cache"][key]


def _checked(piece, pos):
    """(the piece as the equivalent, or None when the English dictionary says it is none, why)."""
    if piece.startswith("-") or piece.endswith("-"):
        return piece, "an affix"               # "semi-, hemi-", "-like, quasi-": the dictionary has no part for it
    words = piece.split()
    verb = piece.lower().startswith("to ") and len(words) > 1 and _pos(pos) in ("verb", "")
    bare = " ".join(words[1:]) if verb else piece
    if not verb and _ARTICLE.match(piece) and not _en_pos(piece, exact=True):
        bare = _ARTICLE.sub("", piece)          # "a colt" is colt; "a posteriori" stays itself
    if len(bare.split()) > 1:
        # several words: kept as given unless the dictionary has the whole with another part of speech
        # "to be careful" (en.db has `be careful` as an interjection): the infinitive's first word is the verb
        if verb:
            ws = bare.split()
            head = ws[1] if len(ws) > 1 and ws[0].lower().endswith("ly") and "verb" not in (_en_pos(ws[0]) or {"verb"}) \
                else ws[0]
            got = _en_pos(head)              # "to utterly annihilate": the verb is the first word not an adverb
            if got and "verb" not in got:
                return None, "dictionary: %s is no verb" % head
            return piece, "several words"
        return bare, "several words"
    got = _en_pos(bare)
    plain = bare
    if verb:
        plain = piece
    if got is None:
        return plain, "no English dictionary"
    if not got:
        return plain, "not in the English dictionary"
    if verb:
        return (piece, "dictionary") if "verb" in got else (None, "dictionary: %s is no verb" % bare)
    ok = _POS_OK.get(_pos(pos))
    if bare != piece or (_pos(pos) == "noun" and bare.endswith("ing")):
        ok = None                       # "the sacred", "vanishing": a noun by its article, by its -ing
    if ok is not None and not (got & ok):
        return None, "dictionary: %s is no %s" % (bare, _pos(pos))
    return plain, "dictionary"


# ---------------------------------------------------------------- reading a line
def _strip_notes(t):
    prev = None
    while prev != t:
        prev, t = t, _PAREN.sub("", t)
    return re.sub(r"\s+", " ", t).strip()


def _pieces(segment):
    """A `;` part cut at its commas, with its coordination read: "to rely on, trust, or expect" ->
    ["to rely on", "trust", "expect"]."""
    out = []
    for p in re.split(r",", segment):
        p = p.strip().strip(".:!¡?¿").strip()
        p = re.sub(r"^(?:or|and)\s+", "", p, flags=re.I).strip()
        if p:
            out.append(p)
    # "to come or go", "big or large": two short sides of one `or` are two pieces
    spread = []
    for p in out:
        # only one word each side: "throbbing or shooting pain", "believe it or not" are one piece
        m = re.match(r"^(to\s+(?:be\s+|become\s+)?)?([\w'-]+)\s+or\s+([\w'-]+)$", p, re.I)
        if m and not _FINITE.search(p):
            spread += [(m.group(1) or "") + m.group(2), (m.group(1) or "") + m.group(3)]
        else:
            spread.append(p)
    return spread


_LABEL = re.compile(r"^([^:：]{1,120})[:：]\s*(\S.*)$")


def _too_long(p):
    return len(p.split()) > (5 if p.lower().startswith("to ") else 4)


def _segment(seg, pos, why, first=True):
    """One `;` part -> (equivalents, head or "", explanation?).  Each piece is judged on its own: one that is a
    fragment is left out and the list stays; a clause after the comma, or the opening words of an explanation, make
    the whole part an explanation."""
    P = _pos(pos)
    seg = seg.strip().strip(".").strip()
    if not seg:
        return [], "", False
    # "indicating possession: on, with", "鍍金, 滅金: plate": what stands before the colon is a note on the list
    # "connecting two clauses: and", "second-person personal pronoun: you", "combining numbers in addition: plus":
    # what stands before the colon describes the word, and the short list after it is its equivalent, whatever the
    # description says (a name's line, "seat: Bad Schwalbach", is read as before)
    m = _LABEL.match(seg)
    if m and P != "name":
        after = [x for x in _pieces(m.group(2)) if x]
        short = after and all(len(x.split()) <= 4 and not _FINITE.search(x) for x in after)
        if short or (len(m.group(1)) <= 40 and len(m.group(1).split()) <= 4 and (not re.search(r"[A-Za-z]", m.group(1)) or
                                                       _OPENERS.match(m.group(1)) or re.search(r"\bof\b", m.group(1)))):
            why.append("a note before the colon")
            seg = m.group(2).strip()
    ps = _pieces(seg)
    if not ps:
        return [], "", False
    # a name's label, then its forms: "a male given name, Shakir" -> Shakir ("from Arabic" left out)
    if _NAME_LABEL.match(ps[0]):
        forms = [p for p in ps[1:] if p[:1].isupper() and not _too_long(p) and not _PREP.match(p)]
        why.append("a name's label" + (", then its forms" if forms else ""))
        return forms, "", not forms
    # "act of announcing, announcement", "One who speaks truthfully, honest.", "Something that is rented, rental.":
    # the explaining head, then the word itself
    if len(ps) > 1 and re.match(r"^(?:the\s+)?(?:act|state|quality|condition|process|fact)\s+of\b|"
                                r"^(?:one|someone|something|a\s+person|a\s+thing)\s+(?:who|that|which)\b", ps[0], re.I) \
            and all(len(x.split()) <= 3 and not _FINITE.search(x) and not _OPENERS.match(x) and not _PREP.match(x)
                    for x in ps[1:]):
        why.append("an explaining head, then the word")
        ps = ps[1:]
    elif _OPENERS.match(ps[0]) or (P != "noun" and len(ps) == 1 and ps[0].lower() in (
            "interjection", "exclamation", "particle", "suffix", "prefix", "infix", "classifier", "counter")):
        why.append("opening words of an explanation")
        return [], "", True
    adv = P in ("adv", "adj", "prep", "postp", "conj", "intj", "phrase", "prep_phrase", "", "particle", "character",
                "det", "pron", "classifier", "contraction", "suffix", "prefix", "affix")
    alone = first and len(ps) == 1      # the line's first part, one piece: its own words, whatever they look like
    if P == "name" and re.match(r"^(?:a|an)\s", ps[0], re.I) and len(ps[0].split()) > 2:
        why.append("a name's description")         # "A barangay of Siquijor, Siquijor, Philippines"
        return [], "", True
    if P != "adv" and len(ps) > 1 and _QUALIFIER.match(ps[0]):
        ps = ps[1:]                     # "specifically, a Wiccan"
    keep, head = [], ""
    for i, p in enumerate(ps):
        if p[:3] == "To ":
            p = "to " + p[3:]
        elif (i == 0 and P != "name" and p[:1].isupper() and p[1:2].islower() and " " not in p
              and not _en_pos(p, exact=True) and _en_pos(p[:1].lower() + p[1:], exact=True)):
            p = p[:1].lower() + p[1:]   # the line's capital is the line's: "Water" is water
        inf = p.lower().startswith("to ")
        if i > 0 and (P != "adv" or re.match(r"^(?:such\s+as|e\.g\.|i\.e\.|including|etc\.?)", p, re.I)) \
                and _QUALIFIER.match(p):
            why.append("a qualifier after the head")
            break
        if re.match(r'^["“][^"“”]+["”]$', p) and len(ps) > 1:
            why.append("a quotation left out: " + p)      # '"lo! there it is", ta-da, presto, voilà'
            continue
        short = len(p.split()) <= 3 or (alone and P in ("adv", "intj", "conj", "phrase") and len(p.split()) <= 4)
        # "there is", "must", "had to", "everything one has", "that is to say": a phrase, not a sentence
        if i > 0 and _RELATIVE.match(p) and keep:
            why.append("a description of the head after it")    # "servant, one who is hired", "passenger, someone who"
            break
        if i > 0 and P in ("adv", "intj", "phrase") and _FINITE.search(p) and not _CLAUSE.match(p) and not short:
            why.append("a sentence left out: " + p)         # "anyway, ..., be that as it may"
            continue
        if _REMARK.match(p) and len(p.split()) > 1 and not (first and i == 0 and short):    # "not at all" is one
            why.append("a remark left out: " + p)         # "...; but not necessarily", "not having had enough sleep"
            continue
        if i == 0 and _CLAUSE.match(p) and len(p.split()) > 1 and not (short and P not in ("noun", "verb", "name")):
            # "because of, due to", "which one" are the word's own; "seen as the ruler" explains
            why.append("a clause, not a list")
            return [], "", True
        if i > 0 and keep and _FINITE.search(p) and not inf and not _CLAUSE.match(p) and not short:
            why.append("a sentence after the head left out: " + p)     # "should, it is good to" is should
            break
        if (i > 0 and _CLAUSE.match(p) and len(p.split()) > 2) or (_FINITE.search(p) and not inf and not short):
            if keep and i > 0 and re.match(r"^used\s", p, re.I):
                why.append("a note on its use after the head")    # "Am, used especially in I'm"
                break
            if keep and i > 0:
                why.append("a clause after the comma")
                return [], keep[0], True
            why.append("a sentence, not a list")
            return [], "", True
        if _too_long(p) or _BARE_JUNK.search(p) or ":" in p:
            if i:
                why.append("a long piece: the list ends")
                break
            # a long head ("to begin to show strong feelings, to burn, to rage", "the resin obtained of such a
            # plant, balsam, balm"): what follows is a list only when every piece of it is short; "To violate rules
            # in order to gain, or attempt to gain, advantage from a situation" is one sentence cut by commas
            rest = ps[1:]
            if rest and all(len(x.split()) <= (5 if x.lower().startswith("to ") else 3) and not _BARE_JUNK.search(x)
                            for x in rest):
                why.append("a long head left out")
                continue
            why.append("a sentence, not a list")
            return [], "", True
        if re.match(r"^(?:the\s+)?(?:opposite|antonym|synonym|kind|type|sort|variety)\s+of\b", p, re.I) or (
                not alone and re.match(r"^(?:the\s+)?(?:member|part)\s+of\b", p, re.I)) or (
                not (first and i == 0) and re.match(r"^(?:the\s+)?(?:son|daughter|wife|husband|brother|sister|"
                                                    r"step-\w+|father|mother|king|queen)\s+of\b", p, re.I)):
            # a kinship term has no word of its own: "husband of maternal aunt" (شوهرخاله) is the equivalent
            why.append("a description left out: " + p)     # "right; opposite of left", "son of King ..."
            continue
        dangling = re.search(r"\s(?:to|of|for|with|from|in|on|at|by)$", p)
        if (_WEAK.match(p) and (len(p.split()) >= 3 or dangling) and not (    # "done for", "consisting of" alone
                alone and len(p.split()) <= 2 and P != "noun"
                and not re.match(r"^(?:relat|pertain|belong|refer|resembl|similar|equivalent|like)", p, re.I))) or (
                P in ("noun", "name", "article", "det", "pron") and dangling and not (alone and _PREP.match(p))):
            # "intense opposition to", "unspecified example of"; "from now on", "thousands of" stay
            why.append("a description left out: " + p)
            continue
        if len(_ARTICLE.sub("", p).split()) > 1 and _GRAMMAR_NAME.search(p):
            why.append("a word of grammar named: " + p)  # "the indefinite article" is what `a` is, not a word for it
            continue
        if P != "verb" and not inf and re.search(r"\b(?:something|someone|somebody|anything)\b", p) \
                and len(p.split()) > 1 and (not first or any(not re.search(
                    r"\b(?:something|someone|somebody|anything)", x) for x in ps)):
            why.append("a description left out: " + p)     # "On top of something", "someone named", "Across something"
            continue
        lone = (alone or (P not in ("noun", "name", "verb") and all(_PREP.match(x) for x in ps))) \
            and P != "verb" and not re.search(r"\s[A-Z]", p)   # "at hand", "of the past, of old", not "of Lage"
        if not inf and _PREP.match(p) and (not adv or p.lower().startswith("of ")) and not lone:
            why.append("a fragment left out: " + p)
            continue
        keep.append(p)
    if P == "name":
        # the name and its other capitalised forms (Guyenne, Guienne; UNEP, United Nations Environment Programme),
        # until a piece that is not one ("Mary, mother of Jesus, ...")
        names = []
        for x in keep:
            if names and (not x[:1].isupper() or " of " in x):
                break                   # "Mary of Clopas" is another person
            names.append(x)
        keep = names[:1] if len(names) < len(keep) else names
    if P == "noun" and len(keep) > 1 and len(keep[-1].split()) > 1:
        # "a crisp, flat, round cookie": single adjectives before the noun phrase are its modifiers
        mods = [x for x in keep[:-1] if " " not in x and (_en_pos(x) or {"noun"}) <= {"adj"}]
        if mods:
            why.append("adjectives of the last piece")
            keep = [x for x in keep if x not in mods]
    # "to rely on, trust, expect": the infinitive's `to` carries over to the bare pieces
    verbish = P in ("verb", "")
    if keep and keep[0].lower().startswith("to be ") and verbish:
        keep = [p if p.lower().startswith("to ") else "to be " + p for p in keep]   # to be allowed, permitted
    elif keep and keep[0].lower().startswith("to ") and verbish:
        keep = [p if p.lower().startswith("to ") else "to " + p for p in keep]
    elif verbish and keep and any(p.lower().startswith("to ") for p in keep[1:]):
        why.append("pieces not parallel")   # a bare head and "to ..." pieces: the head's shape is kept
        keep = [p for p in keep if not p.lower().startswith("to ")]
    return keep, head, not keep


_UNIT_WORD = re.compile(
    r"^(?:(?:kilo|centi|milli|micro|nano|pico|femto|mega|giga|deci|hecto|square|cubic)[\s-]?)?"
    r"(?:years?|months?|weeks?|days?|hours?|minutes?|seconds?|times|-?fold|floors?|storeys?|stor(?:y|ies)|"
    r"degrees?|metres?|meters?|grams?|grammes?|litres?|liters?|tons?|tonnes?|watts?|volts?|amperes?|joules?|"
    r"hertz|teslas?|farads?|newtons?|pascals?|calories?|moles?|candelas?|kelvins?|siemens|ohms?|pints?|quarts?|"
    r"gallons?|inch(?:es)?|foot|feet|yards?|miles?|ounces?|pounds?|light[\s-]years?|yen|yuan|dollars?|cents?|"
    r"percent|per\s+cent|years?\s+old|years?\s+of\s+age)$", re.I)
_UNIT_SELF = re.compile(r"\((?:[\w-]+\s+){0,3}unit\b[^)]*\)|\bunit\s+of\s+(?:length|mass|weight|volume|time|"
                        r"area|capacity|energy|power|currency)\b", re.I)


def _units(line):
    """The units a counter's line gives: the pieces that are a unit of time, number or measure, or the whole first
    piece when the line calls it a unit ("joule (energy unit)", "kilometre/kilometer (SI unit)")."""
    if re.match(r"^\s*(?:counter|classifier|used|indicat|number|ordinal|suffixed)", line, re.I):
        return []
    got = []
    pieces = [p.strip() for p in re.split(r"[,;]", line) if p.strip()]
    for i, p in enumerate(pieces):
        bare = _ARTICLE.sub("", _PAREN.sub("", p)).strip(" .")
        if not bare:
            continue
        if i == 0 and _UNIT_SELF.search(line) and len(bare.split()) <= 3:
            got.append(bare.split("/")[0].strip())
        elif _UNIT_WORD.match(bare):
            got.append(bare)
    return got


def read(line, pos="", tags="", lang="en", n=3, links=None):
    """What a dictionary line gives: {"kind", "equivalents", "explanation", "head", "why"}.

    `line` one sense's line; `pos` the entry's part of speech (entry.pos); `tags` that line's tags (sense_tags);
    `lang` the line's language (the bilingual dictionaries write English); `links`, when a caller has the dump's,
    the terms the source linked in this gloss (each a piece that is one linked term is an equivalent)."""
    import owndict
    raw = (line or "").strip()
    out = {"kind": "explanation", "equivalents": [], "explanation": raw, "head": "", "why": []}
    why = out["why"]
    if not raw:
        why.append("empty")
        return out
    t = owndict.unpoint(raw)
    if not t:
        out["kind"] = "parts"
        why.append("a pointer to the parts")
        return out
    if t != raw:
        why.append("the pointer to the parts taken out")
    t = _strip_notes(t)
    fm = re.match(r"^((?:[\w'-]+\s+){0,3}(?:causative|passive|reflexive|reciprocal)\s+of\s+\S+)\s*[,:;]\s*(\S.*)$",
                  t, re.I)
    if fm:                              # "causative of öpmek, to let someone kiss": the pointer, then the meaning
        why.append("a form of another word, then its meaning")
        t = fm.group(2)
    elif _SYNONYM.match(t):
        # "synonym of قطار (qatâr, “train”)", "synonym of salatalık: cucumber": the other word's gloss is this one's
        got = []
        # the dumps write “…”; a line typed by hand may write '…' or "…" inside the parenthesis
        for q in (re.findall(r"“([^”]{1,60})”", raw) or re.findall(r"\([^()]*?,\s*['\"‘]([^'\"’]{1,60})['\"’]\s*\)", raw))[:1]:
            got = read(q, pos, tags, lang, n)["equivalents"]
        colon = re.match(r"^[^:：]{1,60}[:：]\s*(\S.*)$", t)
        if not got and colon:
            got = read(colon.group(1), pos, tags, lang, n)["equivalents"]
        out.update(kind="equivalents" if got else "form", equivalents=got[:n])
        why.append("a synonym, with its gloss" if got else "a form of another word")
        return out
    elif _FORM.match(t) or (len(t.split()) < 8 and re.search(r"\b(?:plural|form|spelling|participle) of\b(?! address)", t, re.I)):
        out["kind"] = "form"
        why.append("a form of another word")
        return out
    if _NAME.search(t):
        out["kind"] = "name"
        why.append("a letter's or sign's name")
        return out
    if _pos(pos) in ("counter", "classifier"):
        # a counter's line names what it counts (本: "long cylindrical things", "falcons", "films or TV shows"),
        # unless what it counts is a unit a learner reads there: 年 "years", 分 "minutes (duration)", 度 "times",
        # 公里 "kilometre/kilometer (SI unit)". "years" and "falcons" have the same shape, so a unit is known by a
        # closed list of units (time, times, measures) or by the line calling itself a unit
        units = _units(raw)
        out.update(kind="equivalents" if units else "explanation", equivalents=units[:n])
        why.append("a counter: the unit it is" if units else "a counter: what it counts")
        return out
    if lang != "en":
        eqs = synonyms(t, lang)
        out.update(kind="equivalents" if eqs else "explanation", equivalents=eqs[:n])
        why.append("read in its own language")
        return out
    # "Used as an initial interjection particle to express surprise. ah, oh, ha": an explaining sentence, then the
    # equivalents after its full stop
    # "Expresses an obligation or confident conjecture, equivalent to English must, have to, should": the words named
    eq = re.search(r"\b(?:equivalent|corresponding|similar)\s+(?:to|of)\s+(?:the\s+)?(?:English\s+)?(?:word\s+)?"
                   r"[\"“']?([\w' -]+(?:,\s*[\w' -]+){0,3})[\"”']?\.?$", t)
    if eq and _OPENERS.match(t) and all(len(x.split()) <= 3 for x in _pieces(eq.group(1))):
        why.append("an explanation that names the English word")
        t = eq.group(1)
    sm = re.match(r"^(.*\S)[.。]\s+([^.。]+?)\.?$", t)
    if sm and _OPENERS.match(sm.group(1)) and all(len(x.split()) <= 3 for x in _pieces(sm.group(2)) or ["x x x x"]):
        why.append("an explaining sentence, then the equivalents")
        t = sm.group(2)
    linked = set((x or "").strip().lower() for x in (links or ()) if x)
    eqs, head, explains = [], "", False
    parts = []
    for si, seg in enumerate(re.split(r";", t)):
        e, h, x = _segment(seg, pos, why, first=(si == 0))
        head = head or h
        explains = explains or x
        parts.append(e)
    # a line that is one word only ("since" for 以来, a noun) is the word's equivalent whatever else English makes
    # of it; the check judges a piece among others
    single = sum(len(e) for e in parts) == 1 and _pos(pos) != "verb"
    for e in parts:
        for p in e:
            if linked and p.lower() in linked:
                q, w = p, "linked by the source"
            elif single:
                q, w = _checked(p, "")
            else:
                q, w = _checked(p, pos)
            if q is None:
                why.append(w + ": " + p)
                continue
            if q.lower() not in [o.lower() for o in eqs]:
                eqs.append(q)
    if eqs:
        out.update(kind="equivalents", equivalents=eqs[:n])
        if explains:
            why.append("the explaining part gives none")
    else:
        out["head"] = head
    return out


def table_items(word):
    """A translation table's row as its forms: "tuo m tua f tuoi m pl tue" -> [tuo, tua, tuoi, tue], "chiaro m or f
    chiara" -> [chiaro, chiara], "colpo m di frusta" -> [colpo di frusta]: the marks of gender and number are notes.
    Cut at the marks only where every form before a mark is a word or two and what follows the last is one too;
    otherwise the marks are only taken out."""
    ws = (word or "").split()
    if not any(w in _MARK for w in ws):
        return [word.strip()] if word and word.strip() else []
    items, cur, marked = [], [], []
    for w in ws:
        if w in _MARK:
            if cur:
                items.append(" ".join(cur))
                marked.append(True)
                cur = []
            continue
        cur.append(w)
    if cur:
        items.append(" ".join(cur))
        marked.append(False)
    if len(items) > 1 and all(len(x.split()) <= 2 for x in items[:-1]) and len(items[-1].split()) == 1:
        out = []
        for x in items:
            if x not in out:
                out.append(x)
        return out
    plain = " ".join(w for w in ws if w not in _MARK)
    return [plain] if plain else []


# ---------------------------------------------------------------- an own dictionary's definition
# each language's separators between synonyms, its word for "or", and what a pointer to another entry says
_SEP = {"fa": r"[،؛;,]", "ar": r"[،؛;,]", "zh": r"[；;，,、]", "ja": r"[；;、,，]", "hi": r"[;,।]"}
_OR = {"fa": r"\s+یا\s+", "ar": r"\s+أو\s+", "it": r"\s+o\s+", "fr": r"\s+ou\s+", "de": r"\s+oder\s+",
       "es": r"\s+[ou]\s+", "ca": r"\s+o\s+", "tr": r"\s+(?:veya|ya\s+da|yahut)\s+", "hi": r"\s+(?:या|अथवा)\s+",
       "en": r"\s+or\s+"}
_SEE = re.compile(r"^\s*(?:see|cf\.?|vedi|v\.|voir|siehe|s\.|véase|vegeu|vegeu també|bkz\.?|bakınız|انظر|"
                  r"نگاه کنید|ببینید|رجوع|देखें|देखिए|參見|参见|參看|参看|见|見|→)\b", re.I)
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]")
_CJK_GRAMMAR = re.compile(r"[的之地得了着過过をがにでとはへもやの]|する$|れる$|られる$")
_DOT = re.compile(r"[.。．!！?？…]+$")


# what begins a description or a label in each language's own definitions: "Action d'encocher", "Que aúna", "chi
# annota", "Apellido", "deutscher Nachname", "Prénom masculin", "姓氏", "دے॰ 'मृग'" (see), "同南訛" (the same as)
_OWN_NOT = {
    "fr": r"^(?:action|fait|état|qualité|celui|celle|ceux|qui|personne|prénom|nom|patronyme|habitant|habitante)\b",
    "es": r"^(?:acción|efecto|acto|que|quien|persona|apellido|nombre|habitante|natural)\b",
    "it": r"^(?:atto|azione|chi|che|cognome|nome|persona|abitante|di|del|della|dei|degli|delle)\b",
    "ca": r"^(?:acció|efecte|que|qui|persona|cognom|nom|habitant|els|les|el|la)\b",
    "de": r"^(?:jemand|etwas|eine?|einer|der|die|das|person|\w*nachname|familienname|vorname|"
          r"euphemistisch|umgangssprachlich|veraltet|abwertend)\b",
    "tr": r"^(?:bir\s|soyadı|erkek\s+adı|kadın\s+adı|\S+\s+işi$)",
    "fa": r"^(?:جِ|ج\.?\s|جمع|نام|اسم|کسی\s+که|آنکه|آن\s+که)",
    "ar": r"^(?:جمع|اسم|مصدر|من\s)",
    "hi": r"^(?:दे॰|देखो|देखिए|वह\s|जो\s)",
    "zh": r"^(?:姓氏|姓|同[\u3400-\u9fff]|見|见|參見|参见|通)",
    "ja": r"^(?:姓|名字|人名|→)",
}


def synonyms(definition, lang):
    """The words of an own dictionary's definition that are its synonyms: [] when the definition explains.

    A definition is a list of synonyms when, its notes taken out, it is cut by the language's separators (Persian ،
    ؛, Chinese ；、，, Japanese 、；, Hindi ।, everywhere , ;) and its word for "or", into pieces that are all short
    (two words; in Chinese and Japanese four characters and no particle) and none a sentence."""
    import owndict
    d = owndict.unpoint((definition or "").strip())
    if not d:
        return []
    # A POINTER NAMES ITS HEAD, followed one step (a0.8.7, the tr-en diagnosis: kuşpalazı «Difteri»): "see X",
    # "synonym of X" -- X a word or two, else nothing (a pointer with words of its own is a definition)
    to = _pointed(d, lang)
    if to is not None:
        return [x for x in to if not _a_name(x, lang) and not _a_form(x, lang)]
    if _SEE.match(d):
        return []
    d = _strip_notes(d)
    d = re.sub(r"^[\s:：·•\-–—]+", "", d)
    m = _LABEL.match(d)                 # "مجازاً: تیزرو": a label, then the synonym
    if m and len(m.group(1).split()) <= 2 and not _CJK.search(m.group(1)):
        d = m.group(2)
    d = _DOT.sub("", d).strip()
    if not d:
        return []
    sep = _SEP.get(lang, r"[;,]")
    pieces = []
    for p in re.split(sep, d):
        p = p.strip().strip("「」『』\"'“”«»").strip()
        if not p:
            continue
        orr = _OR.get(lang)
        # "X oder Y" is two synonyms; "an Zahl oder Intensität zunehmen" is one phrase with a choice inside it
        two = [x.strip() for x in re.split(orr, p)] if orr else [p]
        pieces += two if len(two) > 1 and all(0 < len(x.split()) <= 1 for x in two) else [p]
    if not pieces:
        return []
    no = _OWN_NOT.get(lang)
    if no and any(re.match(no, x, re.I) for x in pieces):
        return []
    cjk = lang in ("zh", "ja")
    for p in pieces:
        if cjk:
            if not _CJK.search(p) or len(p) > 4 or _CJK_GRAMMAR.search(p) or " " in p:
                return []
        elif (len(p.split()) > 2 or _BARE_JUNK.search(p) or re.search(r"[:：]", p)
              or len(re.sub(r"[\u064b-\u065f\u0670\u0900-\u0903\u093c-\u094d]", "", p)) < 2):
            return []
    # a one-word definition written with the sentence's capital is that word (Difteri: difteri); German writes its
    # nouns so, and a script with no case has none
    # and so is a list's first piece (Keskin, acı: keskin), the others being written in lower case
    if pieces and lang != "de" and not cjk and " " not in pieces[0] and all(x[:1] == x[:1].lower() for x in pieces[1:]):
        w = pieces[0]
        if w[:1].isupper() and w[1:] == w[1:].lower():
            low = ({"I": "ı", "İ": "i"}.get(w[0], w[0].lower()) if lang in ("tr", "az") else w[0].lower()) + w[1:]
            pieces.insert(1, low)
    return [x for x in dict.fromkeys(pieces) if not _a_name(x, lang) and not _a_form(x, lang)][:8]


# A NAME IS NO SYNONYM (a0.8.7, diag-b's S-pivot-name-stays: विश्वमोहन «विष्णु ।» came out "Vishnu" for a character).
# A piece whose first bilingual entry -- the one the lexicon follows -- is a name, or whose own entries are all a
# proper noun or an epithet, names a person, a god or a place: it gives the head no equivalent, and the head keeps
# its sound. Every language, by the dictionaries' own parts of speech.
_NAME_POS = frozenset(("name", "propn", "proper noun", "proper-noun", "prop", "np"))
_NAMES = {}


def _a_name(word, lang):
    k = (lang, word)
    if k not in _NAMES:
        _NAMES[k] = _is_name(word, lang)
    return _NAMES[k]


# AN INFLECTED FORM IS NO SYNONYM (a0.8.7): Turkish defines an adverb by a converb (nöbetleşe «Değişerek, sıra
# ile») and an adjective by a participle (takılı «Takılmış»); followed to its lemma, the piece brought the lemma's
# English, another part of speech and often another meaning ("to change", "to stumble").  A piece the bilingual
# dictionary has only as a form, not as a headword of its own, gives the head no equivalent.  Measured on 104 fresh
# definition-only heads (tr 40, fr 24, hi 40, read by a reader): through a form only, 17 wrong, 1 rarer, 1 right;
# through a headword, 45 right, 16 rarer, 24 wrong.  A piece in no dictionary at all is kept: it reaches nothing.
_FORMS = {}


def _a_form(word, lang):
    k = (lang, word)
    if k not in _FORMS:
        _FORMS[k] = _is_form_only(word, lang)
    return _FORMS[k]


def _is_form_only(word, lang):
    try:
        import lookup
        c = lookup._conn(lang)
        if c is None or c.execute("SELECT 1 FROM entry WHERE headword = ? LIMIT 1", (word,)).fetchone():
            return False
        if lookup.headwords(lang, word):
            return True
        # the sentence's capital (Değişerek): its lower case decides
        if word[:1].isupper() and word[1:] == word[1:].lower():
            low = ({"I": "ı", "İ": "i"}.get(word[0], word[0].lower()) if lang in ("tr", "az") else word[0].lower()) + word[1:]
            if low != word:
                return _is_form_only(low, lang)
        return False
    except Exception:
        return False


def _is_name(word, lang):
    try:
        import lookup
        c = lookup._conn(lang)
        if c is not None:
            r = c.execute("SELECT pos FROM entry WHERE headword = ? ORDER BY id LIMIT 1", (word,)).fetchone()
            if r is None:
                ids = [h["entry"] for h in lookup.headwords(lang, word)][:1]
                r = c.execute("SELECT pos FROM entry WHERE id = ?", (ids[0],)).fetchone() if ids else None
            if r is not None:
                return (r[0] or "").strip().lower() in _NAME_POS
        import owndict
        es = owndict.entries(lang, word, via_forms=False) if owndict.available(lang) else []
        return bool(es) and all((e.get("pos") or "").lower() in _NAME_POS or
                                bool(e.get("senses")) and all(re.search(r"epithet|proper|name", ",".join(sn.get("labels") or ()), re.I)
                                    for sn in e.get("senses") or ()) for e in es)
    except Exception:            # no dictionary installed: a piece stays a piece
        return False


# "X kelimesinin eş anlamlısı", "sinonimo di X": each language's "synonym of", the target captured
_SYN_OF = {"tr": r"^(.+?)\s+(?:kelimesinin|sözcüğünün)\s+eş\s+anlamlısı$",
           "it": r"^sinonimo\s+di\s+(.+)$", "fr": r"^synonyme\s+de\s+(.+)$", "es": r"^sinónimo\s+de\s+(.+)$",
           "ca": r"^sinònim\s+de\s+(.+)$", "de": r"^(?:Synonym|sinnverwandt)\s+(?:zu|von|für)\s+(.+)$",
           "fa": r"^(?:مترادف|هم‌معنی|هم معنی|هم‌معنای)\s+(.+)$", "ar": r"^(?:مرادف|بمعنى)\s+(.+)$",
           "en": r"^synonym\s+of\s+(.+)$"}
_SEE_TO = re.compile(r"^\s*(?:see|cf\.?|vedi|v\.|voir|siehe|s\.|véase|vegeu també|vegeu|bkz\.?|bakınız|انظر|"
                     r"نگاه کنید به|نگاه کنید|ببینید|رجوع شود به|رجوع به|رجوع|نک\.?|دے॰|दे॰|देखें|देखिए|→)\s*:?\s*(.+)$", re.I)


# a pointer that says where to look, not what the word means ("siehe unten", "voir aussi", "vedi sopra")
_WHERE = frozenset(("unten", "oben", "auch", "dort", "da", "dies", "ci-dessous", "ci-dessus", "aussi", "plus haut",
                    "sotto", "sopra", "anche", "abajo", "arriba", "también", "més avall", "amunt", "below", "above",
                    "also", "aşağı", "yukarı", "aşağıya", "yukarıya", "ayrıca"))


def _pointed(d, lang):
    """The heads a pointer definition names ("bkz. difteri" -> [difteri]), [] when what it names is no word or two,
    None when `d` is no pointer."""
    d = _DOT.sub("", d.strip()).strip()
    m = _SEE_TO.match(d)
    syn = _SYN_OF.get(lang)
    m = m or (re.match(syn, d, re.I) if syn else None)
    if not m:
        return None
    out = []
    for p in re.split(_SEP.get(lang, r"[;,]"), m.group(1)):
        p = p.strip().strip("「」『』\"'“”«»‘’").strip(" .।\u200c")
        if not p:
            continue
        if len(p.split()) > 2 or _BARE_JUNK.search(p) or p.casefold() in _WHERE:
            return []
        out.append(p)
    return list(dict.fromkeys(out))[:8]
