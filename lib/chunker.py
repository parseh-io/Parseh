#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Cut a sentence into the phrases a reader should meet it in.

    chunker.chunk(text, "fa")                 -> one chunk per sentence
    chunker.chunk(text, "fa", "phrase")       -> sense groups
    chunker.WAYS                              -> what may be asked for

WHAT A CHUNK IS FOR.  In Frank's method the reader meets a piece of the
foreign text and then its gloss, and the chunk is the unit of that mapping.
That fixes what a good one is from both sides at once: it has to be small
enough to hold in the head while the eye moves to the gloss, and whole
enough that the gloss is a natural translation OF EXACTLY THAT SPAN.  A cut
through the middle of a phrase fails the second test -- half a prepositional
phrase has no honest gloss -- and a whole sentence fails the first, because
the reader stops mapping and starts reading the translation.

So the rule is: CUT AT THE EDGES OF PHRASES, NEVER INSIDE ONE, and aim for
two to five words.  Everything below is that rule made mechanical.

WHAT HOLDS A PHRASE TOGETHER, in the order the rules are worth:

  1  A FUNCTION WORD IS NEVER ALONE.  An adposition goes with its object
     (`in the house`, `به خانه`, `家に`), a particle or case marker with the
     word before it, an article or determiner with its noun, a Persian ezafe
     with what it governs.  Alone, none of them can be glossed at all.  This
     is the highest-frequency rule there is and the cheapest to get right.
  2  A FIXED EXPRESSION IS ONE CHUNK even where that breaks the syntax.  A
     light-verb compound (`فکر کردن`, `勉強する`), an idiom, a phrasal verb:
     the meaning is not in the pieces, and showing the pieces teaches a
     reader something untrue.  This one needs the dictionary, and where the
     dictionary is silent it is the model's job -- the prompts say so.
  3  THE VERB GROUP IS THE UNIT, NOT THE VERB.  Auxiliaries, negation, a
     separable prefix, the light verb of a compound: a tense is one thing.
     `نمی‌روم` is one word; `می‌خواهم بروم` and `食べている` are one verb each
     in two pieces, and cutting between them leaves two halves that mean
     nothing on their own.
  4  A NOUN KEEPS ITS MODIFIERS.  Adjectives, numerals, demonstratives,
     possessives -- on whichever side the language puts them.
  5  A CLAUSE BOUNDARY IS ALWAYS A CHUNK BOUNDARY, and a conjunction or
     relativiser opens the chunk it introduces rather than closing the one
     before it.
  6  AN ADVERB JOINS THE VERB IT MODIFIES when it stands next to it, and
     otherwise stands on its own: a manner adverb belongs to the verb group,
     a sentence adverb (`yesterday`, `فردا`) modifies the whole clause and
     glosses perfectly well alone.

AND WHAT A CHUNK MUST NOT BE.  Not one word per word -- that is a dictionary
with the text interleaved, and the reader never learns how the language
phrases anything.  Not a whole clause.  A one-word chunk is right only when
the word IS the utterance (`Yes`, `Stop`, `بله`) or when nothing may attach
to it.

HOW MUCH OF THAT CAN BE DONE WITHOUT A PARSER.  None is required: this
toolbox is stdlib Python.  What there is instead, asked in this order:

  * PUNCTUATION, in every language and with nothing installed.  A comma, a
    semicolon, a colon, a 、 or a ， ends a clause, and rule 5 makes that a
    chunk boundary.  It is the one cue every writer prints, and a cut blind
    to it lands inside the next phrase instead: `寒い朝に、窓を | 開ける。`,
    `When I got | home, my mother`.
  * THE LANGUAGE'S OWN FUNCTION WORDS, listed in lib/lang/<code>.chunk.json:
    its articles, prepositions, conjunctions, pronouns and auxiliaries, a
    closed list of a few hundred words that a dictionary is the wrong
    authority on -- Wiktionary files `man` under an interjection and `not`
    under a conjunction, and whichever reading it listed first used to decide
    the cut.  A word under two headings is read in its place: `that man`,
    `that he`, `that is`; `la casa`, `la vedo`.
  * THE DICTIONARY the reading panel already uses, for everything else: a
    part of speech for every word it holds, weighted by how many senses it
    gives each reading, and an inflected form reached through the language's
    own affix rules.  Parts of speech plus adjacency get rules 1, 3, 4, 5 and
    6 right most of the time; rule 2 needs more than a word list and is left
    to the model, which is why the offline cut is offered as a CHOICE and
    never imposed.  A spaced language with neither a list nor a dictionary is
    cut at its punctuation and nowhere else, rather than at random.
  * FOR A LANGUAGE WRITTEN WITHOUT SPACES, the words lib/words.py divides it
    into where its analyzer is installed -- SudachiPy for Japanese, pkuseg
    with its part-of-speech model for Chinese: the words the word strip shows
    -- with the part of speech it names for each piece, so that a chunk never
    ends inside a word and a particle, a modifier, a coverb and a verb's
    auxiliaries are known for what they are.  Without it the characters are
    read against the language's own lists (lib/lang/<code>.chunk.json):
    Japanese's particles and marks, Chinese's punctuation.

THE INVARIANT.  Chunks are slices of the source, joined by the language's
own separator, and `chunk()` is checked against the text it was given: the
whole toolbox rests on a chunk sequence reproducing what it came from, so a
chunker that cannot promise that returns one chunk and says nothing clever.
"""
import json
import bisect
import collections
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import languages                                              # noqa: E402
import lookup                                                 # noqa: E402
import words                                                  # noqa: E402

WAYS = ("sentence", "phrase")
DEFAULT_WAY = "sentence"

# What each way is called where somebody has to choose one.
WAY_LABEL = {
    "sentence": "one chunk per sentence",
    "phrase": "sense groups (the dictionary reads the parts of speech)",
}

# The dictionary's own parts of speech, in the handful of classes the rules
# above are written in.  Anything unlisted is a content word, which is the
# safe answer: content words are what chunks are built around.
CLASS = {
    "prep": "ADP", "postp": "ADP",
    "particle": "PART", "suffix": "PART", "affix": "PART", "prefix": "PART",
    "conj": "CONJ",
    "det": "DET", "article": "DET", "num": "NUM",
    "adj": "ADJ", "adnominal": "ADJ",
    "verb": "VERB", "aux": "VERB",
    "adv": "ADV",
    "pron": "PRON",
    "intj": "INTJ",
    "noun": "NOUN", "name": "NOUN", "counter": "NOUN",
}

JOIN, LEAN, CUT = 0, 45, 100      # how willing the gap is to be a boundary
HOLD = 1                          # a unit's inside, a negation and its verb: never a boundary, whatever the size
                                  # (a split there once a chunk ran past `max` parted weit und breit, नहीं हो सकता:
                                  # reverted)
CUT_AT = 55                       # a gap at least this willing becomes one
FIRM = 70                         # unspaced: a seam only a last short piece crosses

# The marks a spaced language ends a clause with inside a sentence.  They are
# written against the word before them (`home,`), so they are looked for at
# the END of a token, under any quote or bracket closing there (`said,"`).
# The full stop is not here: inside one sentence it is an abbreviation --
# `Mr.`, `e.g.` -- which ends nothing.
CLAUSE_MARKS = ",;:،؛"
STOP_MARKS = "!?…؟।॥۔"

_RULES = {}


def _read_rules(key):
    try:
        with open(os.path.join(HERE, "lang", "%s.chunk.json" % key), encoding="utf-8") as f:
            got = json.load(f)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def rules(code):
    """What this language says about its own phrases: lib/lang/<code>.chunk.json,
    optional like every file of that name.

    A VARIETY'S FILE IS READ FIRST AND THE LANGUAGE'S AFTER IT, as lookup reads
    ar.egy.lookup.json before ar.lookup.json: `code` is then the variety's key
    (ar.egy, lib/languages.py with_variety).  Its function words join the
    language's under the same headings, its lists (question words, ties ...)
    come before the language's, and whatever else it does not say is the
    language's.  A language with no variety reads its own file only, as always."""
    if code not in _RULES:
        _RULES[code] = variety_first(code, _read_rules)
    return _RULES[code]


def variety_first(code, read):
    """THE ONE WAY A VARIETY'S FILE AND ITS LANGUAGE'S ARE JOINED, for every file of this shape (this module's rules,
    glossunits' <code>.grammar.json): `read(key)` gives one file's data, {} where there is none.  Words under headings
    (`function_words`, `grammar_words`) are joined heading by heading, the variety's first; a list goes in front of the
    language's; any other key of the variety replaces the language's.  A language with no variety: its own file."""
    d = read(code)
    base, dot, _v = code.partition(".")
    if not dot:
        return d
    own, d = d, dict(read(base))
    for k, v in own.items():
        if k in ("function_words", "grammar_words") and isinstance(v, dict):
            fw = {c: list(ws) for c, ws in (d.get(k) or {}).items() if isinstance(ws, list)}
            for c, ws in v.items():
                if isinstance(ws, list):
                    fw[c] = list(ws) + [w for w in fw.get(c, []) if w not in ws]
            d[k] = fw
        elif isinstance(v, list) and isinstance(d.get(k), list):
            d[k] = list(v) + [w for w in d[k] if w not in v]
        else:
            d[k] = v
    return d


def _is_punct(tok):
    return all(unicodedata.category(ch)[0] in "PSZ" for ch in tok) and bool(tok)


def _closing(ch):
    """A quote or a bracket that closes, and so stands after the mark it
    closes on."""
    return unicodedata.category(ch) in ("Pe", "Pf") or ch in "\"'"


def _mark_gap(tok):
    """What punctuation at the end of a spaced token says of the gap after
    it: CUT after a stop, a cut after a clause mark or a dash standing on its
    own, and None where it says nothing."""
    bare = tok.rstrip()
    while bare and _closing(bare[-1]):
        bare = bare[:-1]
    end = bare[-1:]
    if end and end in STOP_MARKS:
        return CUT
    if end and end in CLAUSE_MARKS:
        return LEAN + 20
    if tok and all(unicodedata.category(ch) == "Pd" for ch in tok):
        return LEAN + 20
    return None


def _tokens(text, L):
    """(token, start, end) over the source, so every chunk is a SLICE of it
    and the invariant is kept by construction rather than by rejoining."""
    if L.spaced:
        return [(m.group(0), m.start(), m.end())
                for m in re.finditer(r"\S+", text or "")]
    # an unspaced language is cut by the dictionary's own word list, which is
    # the same cut the reading panel shows
    at, out = 0, []
    for piece in lookup._segment(lookup._conn(L.code), text or "", L) or []:
        i = (text or "").find(piece, at)
        if i < 0:
            continue
        out.append((piece, i, i + len(piece)))
        at = i + len(piece)
    return out


def _class(tok, code):
    """One of the classes above for one token read on its own: the
    language's own list of function words first, then the dictionary.  The
    cut itself reads every token in its place (_spaced)."""
    L = languages.get_or_default(code)
    return _candidates(tok, False, L, rules(L.key), _lexicon(L.key),
                       _have_dict(L))[0]


# THE LANGUAGE'S OWN FUNCTION WORDS.  A dictionary is the wrong authority on
# them.  Wiktionary files `man` under an interjection and a pronoun as well as
# a noun, `not` under a conjunction, Italian `la` with more senses as a
# pronoun than as the article, Turkish `için` as a noun before the
# postposition it nearly always is -- and whichever reading it listed first
# used to decide the cut: `The old | man wound the clock`.  The articles,
# prepositions, conjunctions, pronouns and auxiliaries of a language are a
# closed list of a few hundred words that do not change, so lib/lang/<code>.
# chunk.json lists them ("function_words"), and the dictionary is asked about
# the open classes only, each reading weighted by how many senses it has.  A
# word under two headings is read in its place (_in_context).
_LEXICONS = {}
_LISTS = {}
_LIGHT = {}
_CLOSED_CLASSES = ("ADP", "DET", "CONJ", "PRON", "PART", "AUX", "NEG", "PREF", "PRT")
_NOMINAL = ("NOUN", "ADJ", "NUM", "OTHER", "DET", "PRON")


def _key(word, L):
    """A word as the lists and the dictionary are searched for it: folded,
    and with the typewriter's apostrophe."""
    return lookup._fold(word, L).replace("’", "'")


def _lexicon(code):
    """{word: [class, ...]} from the language's "function_words", the classes
    in the order the file gives their headings."""
    if code not in _LEXICONS:
        L = languages.get_or_default(code)
        lex = {}
        for cls, ws in (rules(L.key).get("function_words") or {}).items():
            if cls.startswith("_") or not isinstance(ws, list):
                continue
            for w in ws:
                got = lex.setdefault(_key(w, L), [])
                if cls not in got:
                    got.append(cls)
        _LEXICONS[code] = lex
    return _LEXICONS[code]


def _listed(L, R, name):
    """One of the language's word lists ("ties", "closing"), as a set."""
    k = (L.key, name)
    if k not in _LISTS:
        _LISTS[k] = frozenset(_key(w, L) for w in (R.get(name) or []))
    return _LISTS[k]


def _light(L, R, word):
    """Is this a light verb, the half of a compound verb that makes a verb of
    the noun before it (فکر کردن, teşekkür etmek)?"""
    if L.key not in _LIGHT:
        _LIGHT[L.key] = [re.compile(p) for p in (R.get("light_verbs") or [])]
    key = _key(lookup._bare(word, L), L)
    return any(p.search(key) for p in _LIGHT[L.key])


def _cased(word):
    ch = word[:1]
    return ch.lower() != ch.upper()


def _clitics(tok, L, R):
    """(clitic before, the word, clitic after) of one token, a clitic being
    one the language writes into the word it leans on -- `l'uomo`,
    `dell'anno`, `don't`, `he's` -- and ("", token, "") where there is none."""
    bare = lookup._bare(tok, L)
    low = _key(bare, L)
    for pre in sorted(R.get("elisions") or [], key=len, reverse=True):
        if low.startswith(pre) and len(low) > len(pre):
            return pre, low[len(pre):], ""
    for post in sorted(R.get("enclitics") or {}, key=len, reverse=True):
        if low.endswith(post) and len(low) > len(post):
            return "", low[:-len(post)], post
    return "", tok, ""


def _candidates(tok, first, L, R, lex, have_dict):
    """The classes one token may be, likeliest first."""
    bare = lookup._bare(tok, L)
    if not bare:
        return ["PUNCT"]
    key = _key(bare, L)
    if key in lex:
        return list(lex[key])
    got = []
    # the LANGUAGE's own list decides how the dictionary is read, not a
    # variety's: Arabic lists no function words, so a word Egyptian's list
    # does not name is read exactly as it is in standard Arabic
    own = _lexicon(L.code) if L.key != L.code else lex
    if have_dict and L.key != L.code and _marked_verb(L, bare):
        return ["VERB"]
    if have_dict:
        for pos, _n in _dictionary_classes(L, bare, bool(own)):
            cls = CLASS.get(pos)
            if cls is None or cls in got:
                continue
            if own and cls in _CLOSED_CLASSES:
                continue            # the language's own list is the authority
            if pos == "name" and _cased(bare) and (first or not bare[:1].isupper()):
                continue            # a name is a capital inside the sentence
            got.append(cls)
    return got or ["OTHER"]


def _dictionary_classes(L, bare, weighed):
    """[(part of speech, senses)] the dictionary gives one word, the likeliest
    first: pos_weights() where the language lists its own closed classes
    (`weighed`), pos_of()'s order where it does not.

    A TEXT IN A VARIETY (L.key ar.mor, L.code ar) asks the variety's own
    dictionary first, along the variety's roads (lookup.rules: its prefixes
    before the language's), as the reading panel puts the variety's entries
    first (lookup._with_variety): Moroccan's verbs, its adverbs and its
    prepositions are in no standard dictionary (مشا, دابا, حدا).  Where the
    variety's dictionary is not installed, or does not have the word, the
    language's answers exactly as it did before (read along the variety's
    prefixes instead, tests/dialect_bench.py --chunks put no seam more in the
    right place on any set, one fewer on the Levantine and the Moroccan); a
    word only the variety's verb marks explain is _marked_verb()'s."""
    def ask(code, dictionary=None):
        if weighed:
            return lookup.pos_weights(code, bare, dictionary=dictionary)
        return [(p, 0) for p in lookup.pos_of(code, bare, dictionary=dictionary)]
    if L.key == L.code:
        return ask(L.code)
    return ask(L.key) or ask(L.code)


def _marked_verb(L, bare):
    """A word of a text in a variety that only its verb prefix explains: in
    neither dictionary as written, it loses a prefix the variety's lookup
    rules mark as one only a verb takes (`verb` in lib/lang/ar.<v>.lookup.
    json: Moroccan ka-, ta-, ġa-; the b- and ḥa- of Egypt and the Levant)
    and what is left is a verb in one of them -- كيخدم is كي + يخدم, so it
    is a verb whatever else يخدم may also be filed under.  A word a
    dictionary has as written keeps the classes it gives (shallowest first,
    as lookup reads it)."""
    marks = [r for r in lookup.rules(L.key).get("affixes") or [] if r.get("verb") and r.get("prefix")]
    if not marks:
        return False
    conns = [c for c in (lookup._conn(L.key), lookup._conn(L.code)) if c is not None]
    forms = [f for f, _why, _k in lookup._folded_variants(bare, L, "")]
    if any(lookup._known(c, f) for c in conns for f in forms):
        return False
    for rule in marks:
        for f in forms:
            stem = lookup._peel(f, rule)
            if stem and any("verb" in lookup.pos_of(L.key, stem, dictionary=d) for d in (L.key, L.code)):
                return True
    return False


def _have_dict(L):
    """Is there a dictionary to read a class from: the language's, or a
    variety's own (dict/ar.mor.db)?"""
    return lookup.available(L.code) or (L.key != L.code and lookup.available(L.key))


def _in_context(c, prev, nxt, after, particle=False):
    """One class for a token that may be several, from its neighbours: the
    class of the token before it, as already read, and the class of the one
    after it.  `after` is whether the language's adpositions follow their
    noun, and `particle` whether this word is one of the language's verb
    particles ("particles": `up`, `in`, `off`)."""
    s = set(c)
    if len(s) < 2 and "ADP" not in s:
        return c[0]
    if "PREF" in s and nxt in ("VERB", "AUX", "OTHER"):
        return "PREF"                        # `to go`
    if "DET" in s and (nxt in ("NOUN", "ADJ", "NUM", "OTHER")
                       or (c[0] == "DET" and nxt == "DET")):
        return "DET"                         # `that man`, `la casa`, `le sue emozioni`
    if "PRON" in s and nxt in ("VERB", "AUX", "NEG"):
        return "PRON"                        # `that is`, `la vedo`
    if c[0] == "DET" and "PRON" in s:
        return "PRON"                        # with no noun after it, it stands for one: `در آن`
    if "ADP" in s:
        if after or nxt in _NOMINAL:
            return "ADP"
        if particle or nxt in (None, "PUNCT", "CONJ", "AUX"):
            # a preposition with no noun after it is the verb's particle, or
            # an adverb: `came in and`, `put it down.`, `given up counting`,
            # `the wind outside had` -- where one before a verb is a
            # preposition still: `di fare`, `of having stolen`
            rest = [x for x in c if x not in ("ADP", "PREF")]
            return rest[0] if rest and rest[0] in ("CONJ", "ADV") else "PRT"
        return "ADP"
    if "NOUN" in s and "VERB" in s:
        if prev in ("DET", "ADJ", "NUM"):
            return "NOUN"
        if prev in ("PRON", "AUX", "NEG", "PREF"):
            return "VERB"
    if "ADJ" in s and nxt == "NOUN":
        return "ADJ"
    return c[0]


def _closes_adposition(cls, k, reach=4):
    """Does token k end a phrase an adposition opened (`در تاریکی`), rather
    than stand as an argument of the verb after it?  Looked for back across
    the nominal words before it, a few at most."""
    for j in range(k - 1, max(-1, k - 1 - reach), -1):
        if cls[j] == "ADP":
            return True
        if cls[j] not in ("NOUN", "ADJ", "DET", "NUM", "OTHER", "PRON", "PART"):
            return False
    return False


def _gap(toks, left, right, lead, i, L, R, have_dict):
    """How willing the space before token i is to become a boundary.

    left[k] is token k's class as the token before it sees it and right[k]
    as the one after it does -- the two differ only where a clitic is written
    into the token: `l'uomo` is an article to what precedes it and a noun to
    what follows.  lead[k] is the word the token begins with, as the
    language's lists spell it."""
    head_final = (R.get("np_head") or "final") == "final"
    after = (R.get("adposition") or ("after" if head_final else "before")) == "after"
    verb_final = bool(R.get("verb_final"))
    a = toks[i - 1][0]
    ca, cb = right[i - 1], left[i]
    word = i

    if cb == "PUNCT":                       # punctuation stays with its words
        return JOIN
    marked = _mark_gap(a)
    if marked is not None:
        # 5 -- the mark a writer ends a clause with, and it is written against
        # the word before it: `home,` is a noun to the dictionary, and a cut
        # that asked only the dictionary went `When I got | home, my mother`
        return marked
    if not L.spaced:
        # AN UNSPACED LANGUAGE BREATHES AFTER ITS PARTICLES.  Japanese
        # is read in bunsetsu -- a content word with the particles that
        # follow it -- and that is exactly `cut after a particle, and after a
        # finished verb'.  Saying it this way round also keeps the offline
        # cut from AMPLIFYING a bad segmentation: where longest-match has
        # split a word into pieces the dictionary happens to hold, those
        # pieces stay in one chunk instead of becoming three.
        if "OTHER" in (ca, cb):
            return LEAN
        if ca == "PART" and cb != "PART":
            return CUT
        if ca == "VERB" and cb not in ("VERB", "PART", "PUNCT"):
            return CUT
        if cb == "CONJ":
            return CUT
        return JOIN
    if ca == "PUNCT":
        # a full stop inside a caption ends the phrase; a comma leans that way
        return CUT if a[-1:] in ".!?…؟۔。！？।" else LEAN + 20
    if ca == "PREF":
        return JOIN                          # می, `to`: bound to the word after
    if cb == "PREF" and i + 1 < len(toks):
        word = i + 1                         # the seam before a prefix is the
        cb = left[word]                      # seam before the word it binds to
    # 1 -- a function word is never alone
    if cb in ("PART", "PRT"):
        return JOIN                          # را, the clitics, `put it down`
    if ca == "PART":
        return CUT if lead[i - 1] in _listed(L, R, "closing") else LEAN
    # 5 -- a clause boundary, and the conjunction opens what follows, whatever
    # follows it: `and to the sea`, `یا به هیچ چیز`
    if cb == "CONJ":
        return CUT
    if ca == "CONJ":
        return JOIN
    if cb == "ADP" and ca in ("NOUN", "PRON", "NUM", "ADJ", "OTHER") \
            and lead[i] in _listed(L, R, "ties"):
        return LEAN - 10                     # un pezzo di legno, a pound of apples
    if ca == "ADP":
        return CUT if after else JOIN        # a preposition binds forward
    if cb == "ADP":
        return JOIN if after else CUT_AT     # a postposition binds back
    if ca in ("DET", "NUM"):
        return LEAN if cb in ("VERB", "AUX") else JOIN   # this/three + what it counts
    for pat in (R.get("bind_forward") or []):
        if re.search(pat, a):
            return JOIN                      # the Persian ezafe, marked
    # 3 -- the verb group: its negation, its auxiliaries, a compound's noun
    verbal = ("VERB", "AUX")
    if ca == "NEG":
        return JOIN
    if cb == "NEG":
        return JOIN if after or ca in verbal else LEAN
    if cb in ("VERB", "AUX", "OTHER") and ca in ("NOUN", "ADJ", "ADV", "OTHER") \
            and _light(L, R, toks[word][0]):
        return JOIN                          # فکر کردن, teşekkür etmek
    if ca in verbal and cb in verbal:
        return JOIN
    if (ca == "ADV" and cb in verbal) or (ca in verbal and cb == "ADV"):
        return JOIN                          # 6 -- adjacent, so it is the verb's
    if ca == "PRON" and cb in verbal:
        return LEAN - 10                     # he said, lo vedo -- closer than
    if ca in verbal and cb == "PRON":
        return LEAN                          # saw him
    # 4 -- a noun keeps its modifiers, on the side this language puts them
    if head_final and ca == "ADJ" and cb in ("NOUN", "PRON"):
        return JOIN
    if not head_final and ca in ("NOUN", "PRON") and cb == "ADJ":
        return JOIN
    if ca in ("NOUN", "PRON") and cb == "DET":
        return LEAN if verb_final else CUT_AT   # a new noun phrase begins
    if "OTHER" in (ca, cb):
        # a word nobody knows.  With a dictionary it is one word it lacks, and
        # the rules around it still stand; with none, two unknown words side
        # by side are all there is to go on, and a cut between them would be
        # made at random
        return LEAN if have_dict or ca != cb else JOIN
    if verb_final:
        if ca in ("NOUN", "PRON", "ADJ") and cb in verbal:
            # the object, with its verb -- but a noun that closes a phrase an
            # adposition opened is not the verb's object: در تاریکی | نشسته بود
            return CUT_AT if _closes_adposition(right, i - 1) else LEAN
        if ca in verbal and cb in ("NOUN", "PRON", "ADJ"):
            return CUT                       # the verb closed its clause
    else:
        if ca in verbal and cb in ("NOUN", "ADJ", "NUM"):
            return LEAN                      # the verb, with its object
        if ca == "NOUN" and cb in verbal:
            return CUT_AT                    # the subject, and its verb
    # two content words with nothing binding them: the likeliest boundary
    if ca in ("NOUN", "PRON", "VERB") and cb in ("NOUN", "PRON", "VERB"):
        return CUT
    return LEAN


def _counted(g):
    """How many words a group is: a mark standing on its own (`Oui , monsieur`)
    is a token and no word."""
    return sum(1 for m in g if not _is_punct(m[0]))


def _ends_clause(g):
    """Does this group end on a mark that closes a clause?"""
    return _mark_gap(g[-1][0]) is not None


def _alone(g):
    """A group of one interjection: `Yes,`, `Buongiorno,`.  Standing
    between marks, or last, it is a chunk of its own however short, the word
    being the utterance; `Thanks | to today's sponsor` is not that."""
    said = [m for m in g if not _is_punct(m[0])]
    return len(said) == 1 and len(said[0]) > 4 and said[0][4] == "INTJ"


def _sized(groups, lo, hi):
    """Merge what is too small and split what is too large -- the size band
    is a preference and the rules above are not, so nothing here may cut a
    gap the rules called JOIN.

    A group too small goes to a neighbour: the one it shares no mark with,
    where one side has a mark and the other has not (`tired and hungry, |
    sat | in the darkness` gives `sat` to the darkness), and else the
    smaller.  A clause of one interjection stands alone and takes nobody in.
    A group too large is split at its strongest seam, and of seams equally
    strong at the one that halves it most evenly."""
    out = [list(g) for g in groups]

    def stands(k):
        return _alone(out[k]) and (_ends_clause(out[k]) or k == len(out) - 1)

    i = 0
    while i < len(out):                      # too small: fold into a neighbour
        if _counted(out[i]) >= lo or len(out) == 1 or stands(i):
            i += 1
            continue
        sides = []                           # (crosses a mark, its size, which)
        if i and not stands(i - 1):
            sides.append((_ends_clause(out[i - 1]), _counted(out[i - 1]), 0))
        if i + 1 < len(out) and not stands(i + 1):
            sides.append((_ends_clause(out[i]), _counted(out[i + 1]), 1))
        if not sides:
            i += 1
            continue
        if min(sides)[2] == 0:
            out[i - 1] = out[i - 1] + out[i]
            del out[i]
            i = max(0, i - 1)
        else:
            out[i] = out[i] + out[i + 1]
            del out[i + 1]
    i = 0
    while i < len(out):                      # too large: split at the strongest
        g = out[i]
        if _counted(g) <= hi:
            i += 1
            continue
        best, where = None, None
        for k in range(1, len(g)):
            if lo <= k <= len(g) - lo:
                gap = g[k][3]
                if gap > HOLD and len(g[k]) > 5 and g[k][5]:
                    gap += UNIT_EDGE         # beside what is held, before the words next to it
                key = (gap, -abs(len(g) - 2 * k))
                if best is None or key > best:
                    best, where = key, k
        if where is None or best[0] <= HOLD:
            i += 1                           # nothing may be cut; leave it long (a unit held is never parted)
            continue
        out[i:i + 1] = [g[:where], g[where:]]
    return out


def _clauses(text, L, R):
    """A spaced sentence cut at its punctuation and nowhere else -> [chunk],
    or [] where it has none to cut at: what can be said with no dictionary to
    read a part of speech from.  A clause shorter than the language's `min`
    (`Yes,`) goes to its neighbour, as in the dictionary's cut."""
    toks = _tokens(text, L)
    if len(toks) < 2:
        return []
    marked = [toks[0] + (CUT,)] + [toks[i] + (JOIN if never_ends(toks[i - 1][0], toks[i][0], L) else
                                              _mark_gap(toks[i - 1][0]) or JOIN,)
                                   for i in range(1, len(toks))]
    groups, cur = [], [marked[0]]
    for m in marked[1:]:
        if m[3] >= CUT_AT:
            groups.append(cur)
            cur = [m]
        else:
            cur.append(m)
    groups.append(cur)
    if len(groups) > 1:
        groups = _sized(groups, int(R.get("min") or 2), len(toks))
    return [text[g[0][1]:g[-1][2]] for g in groups if g] if len(groups) > 1 else []


# WHAT A DEPENDENCY MAY SAY OF A SEAM (a0.6.0, lib/analyzer.py), and it says only this.  Dependencies are not
# reading groups: a subtree can be a whole clause, so no boundary is ever made from one.  These few say that
# a seam lies inside what cannot be glossed apart, or that a word opens what follows.  Each is here because of
# a sentence that needed it: `die alte Frau` (det, amod), `in dem Haus` (case), `has been seen` (aux),
# `فکر کردم` and `teşekkür ederim` (compound, compound:lvc), `New York` (flat), `because of` (fixed).
_DEP_JOIN = ("det", "det:predet", "case", "amod", "nummod", "aux", "aux:pass", "cop", "compound", "compound:lvc", "compound:prt",
             "compound:svc", "fixed", "flat", "flat:name", "goeswith", "clitic")
_DEP_REACH = 4                                  # a seam this many tokens from its head is not held by it
_DEP_OPENS = ("cc", "mark")                     # `and`, `because`: what opens the chunk it introduces
_UPOS_CLASS = {"NOUN": "NOUN", "PROPN": "NOUN", "VERB": "VERB", "AUX": "AUX", "ADJ": "ADJ", "ADV": "ADV", "PRON": "PRON",
               "DET": "DET", "ADP": "ADP", "CCONJ": "CONJ", "SCONJ": "CONJ", "NUM": "NUM", "PUNCT": "PUNCT"}


def _token_at(toks, spans):
    """{word's token id: index in toks}, for the analyzer's tokens wholly inside one of ours."""
    out = {}
    for t in spans:
        for i, (_w, s, e) in enumerate(toks):
            if s <= t.start and t.end <= e:
                out[t.id] = i
                break
    return out


def _elided(w):
    """An elided or contracted piece of a written token: J’ s’ qu’ n’ l’ (French, Italian, Catalan), ’d ’s (English),
    -ils (an inverted French pronoun)."""
    f = (w.surface or "").replace("’", "'").replace("ʼ", "'")
    return f.endswith("'") or f.startswith(("'", "-"))


def _feat(w, name):
    f = w.feats or {}
    if isinstance(f, str):
        f = dict(x.split("=", 1) for x in f.split("|") if "=" in x)
    return f.get(name, "")


def _assist(toks, analysis):
    """What an analysis says of these tokens -> ({seam index: "join" or "opens"}, {token index: class}).  A seam
    is the one before token i.  Only what proved to be inside our tokens counts; nothing here can move a token.

    ONE OF OUR TOKENS MAY HOLD SEVERAL OF THE PARSE'S WORDS, a contraction (s’était, qu’elle, n’eussent-ils, I'd):
    it is its host's, the word that is not the elided piece -- its class, and what a clitic says of it:
      - an elided pronoun (s’, t’, m’) is its verb's, as a clitic is (s’était servie, t’en ailles);
      - a subject pronoun and its verb (or its predicate's copula) are one where only clitics, auxiliaries and the
        negation stand between them (que tu t’en ailles, que ce n’était, il ne le sait);
      - a relative pronoun is the pronoun's it follows (ce qu’, ce que, ciò che).
    And in every language: a negation particle is its verb's (لا أكاد); a mark that follows its head closes on it."""
    seams, classes = {}, {}
    at = _token_at(toks, analysis.tokens)
    words = {}
    inside = collections.defaultdict(list)
    for t in analysis.tokens:
        if t.id in at:
            for w in t.parsed():
                words[(w.source, w.id)] = (at[t.id], w)
                inside[at[t.id]].append(w)
    for i, ws in inside.items():
        host = next((w for w in ws if not _elided(w) and w.upos in _UPOS_CLASS and w.upos != "PUNCT"), None) or \
            next((w for w in ws if w.upos in _UPOS_CLASS), None)
        if host is not None:
            classes[i] = _UPOS_CLASS[host.upos]
    cop_at = {}                         # a predicate's copula: the token it stands in (ce n’était que l’ombre)
    for (source, _id), (i, w) in words.items():
        if (w.relation or "") == "cop":
            cop_at[(source, w.head)] = i

    def bound(x):
        return x.upos in ("PRON", "PART", "AUX") or (x.upos == "ADV" and (_elided(x) or _feat(x, "Polarity") == "Neg"))

    for (source, _id), (i, w) in words.items():
        target = words.get((source, w.head))
        if target is None or target[0] == i:
            continue
        lo, hi = sorted((i, target[0]))
        rel = w.relation or ""
        clitic = w.upos == "PRON" and _elided(w) and target[1].upos in ("VERB", "AUX") and hi - lo <= 2
        # a subject pronoun and its verb, or its predicate's copula, with only clitics,
        # auxiliaries and the negation between them
        verb = target[0] if target[1].upos in ("VERB", "AUX") else cop_at.get((source, w.head))
        subject = False
        if rel.startswith("nsubj") and w.upos == "PRON" and verb is not None and i < verb <= i + 3 \
                and all(all(bound(x) for x in inside[k]) for k in range(i + 1, verb)):
            subject, lo, hi = True, i, verb
        # a negation before its verb is the verb's (لا أكاد, non vedevano, न दो)
        negation = w.upos == "PART" and (_feat(w, "Polarity") == "Neg" or rel.startswith("advmod")) and \
            target[1].upos in ("VERB", "AUX", "X") and i < target[0] <= i + 2
        # a mark or conjunction opens only what comes AFTER it; one after its head is a postposition and closes on it
        # (Hindi आने में: «in coming», UD's mark after the infinitive)
        closing = rel == "mark" and target[0] < i and hi - lo <= _DEP_REACH and len(inside[i]) == 1
        #   (a word of its own only: a proclitic و, ف is its host's, and a cc after its head is the parse's slip)
        if rel in _DEP_JOIN and hi - lo <= _DEP_REACH or clitic or subject:
            for seam in range(lo + 1, hi + 1):
                seams[seam] = "join"
        elif negation or closing:
            for seam in range(lo + 1, hi + 1):
                if seams.get(seam) != "join":
                    seams[seam] = "hold"
        elif rel in _DEP_OPENS and seams.get(i) not in ("join", "hold"):
            seams[i] = "opens"
    # a relative pronoun right after the pronoun it is said of: ce qu’, ce que, ciò che, lo que
    for i, ws in inside.items():
        if i and ws and _feat(ws[0], "PronType") == "Rel" and inside.get(i - 1) and \
                inside[i - 1][-1].upos in ("PRON", "DET"):
            seams[i] = "join"
    return seams, classes


# A UNIT IS NEVER CUT (every language; what differs is data): the units lib/glossunits.py finds in the sentence -- a
# compound verb (make up one's mind, fare a meno, تصمیم گرفتن, karar vermek), a dictionary phrase (at once, de que),
# an idiom, a split verb, a name of several words -- hold every seam between their first and last piece, where they
# span no more than a language's `unit_reach` tokens (lib/lang/<code>.chunk.json; UNIT_REACH where it says nothing)
# and no mark of the writer's stands between; a language whose file says "units_hold": false holds none.  A unit units
# are not sure of holds nothing.  Anything that goes wrong there leaves the cut as it would have been.
#   BESIDE AN ANALYSIS (the assisted cut) a unit holds where the parse joins its pieces (a name needs no parse):
#   «n’a connu encore que le succès» is ne … que, no encore que «although».
#   WITHOUT ONE the dictionary alone speaks, and it finds the words of an entry where the sentence has two things:
#   _stands_alone() says which of its units may hold.
UNITS_HOLD = True
UNITS_HOLD_ALONE = True
UNIT_REACH = 5
UNIT_EDGE = 1                   # of two seams equally strong, a chunk that is too long is parted at a held unit's edge
                                # (no analyzer; beside a parse blind readers saw no gain).  At 20, as strong as the
                                # next kind of seam, the readers' better and worse went from 89 and 14 to 91 and 18


def _entry_pos(L, u):
    """The part of speech the bilingual dictionary files a unit's entry under, "" where it is another source's."""
    e = u.get("entry") or {}
    if e.get("dict") != "bilingual" or not isinstance(e.get("id"), int):
        return ""
    c = lookup._conn(L.code)
    row = c.execute("SELECT pos FROM entry WHERE id = ?", (e["id"],)).fetchone() if c is not None else None
    return (row[0] or "") if row else ""


def _stands_alone(u, first, last, toks, L):
    """May this unit hold with no parse to join its pieces?  Only where the text writes it as the dictionary does, its
    pieces side by side, and its last word is not the opening of what comes after it:
      - a verb and a preposition with a noun after them are the verb and that noun's phrase (look at | other girls:
        the preposition is the girls'); with a verb after them they are one (hem de passar, acabo de llegar);
      - words that end in a conjunction are one only where the dictionary has them as a conjunction (dès que, even
        if), and one that opens with a verb only where it opens its clause (Visto che piove; ho visto | che);
      - after an article there is a noun, never a verb and its preposition (lo Stato | a occuparsi);
      - what a language's own list says is two, is two ("units_apart": ne veux pas | que);
      - words that end in a determiner with a noun after it are not one (take that | risk);
      - a grammar word written twice is two (Kabylen, die | die meisten ...)."""
    if u.get("certainty") not in ("exact", "form"):
        return False
    n = last - first + 1
    if n != len(u["pieces"]) and u.get("sort") != "pronominal verb":
        return False
    lex = _lexicon(L.key)
    keys = [_key(lookup._bare(t[0], L), L) for t in toks[first:last + 1]]
    if u.get("sort") == "doubled word" or len(set(keys)) == 1:
        return keys[0] not in lex
    if (u.get("lemma") or "").lower() in (rules(L.key).get("units_apart") or ()):
        return False
    ends = lex.get(keys[-1]) or [CLASS.get(p, "") for p in lookup.pos_of(L.code, keys[-1])[:1]]
    after = toks[last + 1][0] if last + 1 < len(toks) and _mark_gap(toks[last][0]) is None else ""
    nxt = _class(after, L.key) if after else ""
    opens = first == 0 or _mark_gap(toks[first - 1][0]) is not None
    if "CONJ" in ends[:1]:
        return _entry_pos(L, u) in ("conj", "adv") and (opens or _class(toks[first][0], L.key) != "VERB")
    if u.get("kind") in ("compound-verb", "split-verb"):
        if not opens and "DET" in (lex.get(_key(lookup._bare(toks[first - 1][0], L), L)) or [])[:1]:
            return False
        if "ADP" in ends and after and nxt != "VERB":
            return False
    if "DET" in ends and nxt in ("NOUN", "ADJ", "NUM"):
        return False
    return True


def wholes(text, lang, names=None, analysis=None):
    """WHAT MUST NOT BE PARTED IN THIS TEXT, one rule for the phrases of a book or a video (_unit_seams), the lines of
    a transcript (youtube/lib/tidy.py) and the lines a person moves (youtube/lib/reflow.py)
    -> [{"start", "end", "said", "kind"}] in characters of `text`: an expression of several words the dictionary knows,
    a name of several words it knows or `names` holds (a book's or a video's own list, lib/booknames.py), a title or an
    abbreviation with the word it stands before (never_ends); and, for a language written without spaces, each word of
    several characters.  [] where nothing can be said: no dictionary, or anything that goes wrong."""
    L = languages.get_or_default(lang)
    R = rules(L.key)
    toks = _written_tokens(text) if L.spaced else []
    out = []
    for i in range(len(toks) - 1):
        if never_ends(toks[i][0], toks[i + 1][0], L):
            out.append({"start": toks[i][1], "end": toks[i + 1][2], "said": text[toks[i][1]:toks[i + 1][2]],
                        "kind": "title"})
    forms = [_key(lookup._bare(t[0], L), L) for t in toks] if names else ()
    for name in names or ():                # a name of several words on the list, wherever the text writes it
        want = [_key(w, L) for w in name.split()]
        for i in range(len(forms) - len(want) + 1) if len(want) > 1 else ():
            if forms[i:i + len(want)] == want:
                start, end = toks[i][1], toks[i + len(want) - 1][2]
                while end > start and not text[end - 1].isalnum() and not unicodedata.combining(text[end - 1]):
                    end -= 1                # the full stop after it is not the name's
                out.append({"start": start, "end": end, "said": text[start:end], "kind": "name"})
    if not UNITS_HOLD or R.get("units_hold") is False:
        return out
    try:
        import glossunits
        got = glossunits.units(L.key, text, analysis=analysis, names=names or None)
    except Exception:
        return out
    reach = int(R.get("unit_reach") or UNIT_REACH)
    starts = [t[1] for t in toks]
    for u in got or ():
        pieces = u.get("pieces") or []
        if not pieces or not u.get("sure"):
            continue
        start, end = pieces[0][0], pieces[-1][1]
        if not L.spaced:
            if end - start > 1 and (len(pieces) == 1 or u.get("checked") == "parse" or u.get("certainty") == "exact") \
                    and not any(_is_punct(ch) for ch in text[start:end]):
                out.append({"start": start, "end": end, "said": text[start:end], "kind": u.get("kind") or "word"})
            continue
        if len(pieces) < 2 or u.get("kind") in ("word", "grammar"):
            continue
        if analysis is not None and u.get("checked") != "parse" and u.get("kind") != "name":
            continue            # a phrase the parse does not join holds nothing: «n’a connu encore que le succès»
                                # is ne … que, no encore que «although»
        first = bisect.bisect_right(starts, start) - 1
        last = bisect.bisect_right(starts, pieces[-1][0]) - 1
        if first < 0 or last <= first or last - first + 1 > reach:
            continue
        if any(_mark_gap(toks[k][0]) is not None for k in range(first, last)):
            continue
        if analysis is None and u.get("kind") != "name":
            try:
                if not UNITS_HOLD_ALONE or not _stands_alone(u, first, last, toks, L):
                    continue
            except Exception:
                continue
        out.append({"start": toks[first][1], "end": toks[last][2], "said": text[toks[first][1]:toks[last][2]],
                    "kind": u.get("kind") or "phrase"})
        if analysis is None and u.get("kind") == "phrase":
            out[-1]["class"] = CLASS.get(_entry_pos(L, u), "")
    return out


def own_names(texts, lang):
    """The names of several words that a text not yet on the shelf repeats (Skura Zirani), for wholes(): words with a capital
    that stand together twice at least, inside a sentence.  A new book or video has no list of names yet; this is what
    its own words say.  [] in a script without capitals, in a language whose nouns have them, and in a text that
    writes capitals everywhere."""
    L = languages.get_or_default(lang)
    if not L.spaced or L.noun_capitals:
        return []
    seen, run, capitals, inner = collections.Counter(), [], 0, 0

    def over():
        if len(run) > 1:
            seen[" ".join(run)] += 1
        del run[:]
    for text in texts or ():
        opens = True
        for token, _a, _b in _written_tokens(text):
            bare = token.strip(_BEFORE_WORD + ".,;:!?…»”’\"')]")
            named = bare[:1].isupper() and bare[1:2].islower() and not opens
            inner += not opens
            capitals += named
            if not named or token[0] in _BEFORE_WORD:
                over()
            if named:
                run.append(bare)
            if not token[-1].isalnum():
                over()
            opens = token[-1:] in ".!?…:" and not never_ends(token, "X", L)
        over()
    return sorted(n for n, k in seen.items() if k > 1 and len(n.split()) < 5) if capitals * 4 < inner else []


def _written_tokens(text):
    return [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\S+", text or "")]


def _unit_seams(toks, text, L, R, analysis, names=None, after=False):
    """({seam index: "hold", or "title" where the full stop there is a title's} for the seams inside what wholes()
    says is one, {seam: how willing} for a seam at its edge).  What is one is read as one: several words the dictionary has as a postposition close their phrase like
    को (भारत के लिए | रवाना), several it has as a conjunction open their clause like that (| de modo que no creo)."""
    starts = [t[1] for t in toks]
    out, edges = {}, {}
    for w in wholes(text, L.key, names, analysis):
        first = bisect.bisect_right(starts, w["start"]) - 1
        last = bisect.bisect_left(starts, w["end"]) - 1
        for seam in range(max(first, 0) + 1, last + 1):
            out[seam] = "title" if w["kind"] == "title" or out.get(seam) == "title" else "hold"
        if w.get("class") == "ADP" and after:
            edges[last + 1] = JOIN
        elif w.get("class") == "CONJ":
            edges[first] = LEAN
    return out, edges


# A FULL STOP THAT ENDS NO SENTENCE: a title before a name (Mr. Brown, Sig. Rossi, डॉ. शर्मा), an abbreviation that always
# has something after it (e.g., z.B.), one that is a number's (p. 12, n. 5).  ONE RULE AND ONE SET OF DATA for books
# (lib/draft.py sentences) and for videos (youtube/lib/tidy.py): each language's own, lib/lang/<code>.chunk.json
# "abbreviations": {"titles": [...], "never_last": [...], "before_number": [...]}, written without the full stop.
_ABBREVIATIONS = {}
_BEFORE_WORD = "(\"'«“‘¿¡[„"


def _abbreviations(L):
    """{kind: words} of one language, or of every language Parseh has where `L` is None (a text whose language the
    caller does not say)."""
    k = L.key if L is not None else tuple(languages.CODES)
    if k not in _ABBREVIATIONS:
        out = {"titles": set(), "never_last": set(), "before_number": set()}
        for key in ([L.key] if L is not None else languages.CODES):
            for kind, ws in (rules(key).get("abbreviations") or {}).items():
                if kind in out and isinstance(ws, list):
                    out[kind].update(w.rstrip(".") for w in ws if isinstance(w, str))
        _ABBREVIATIONS[k] = out
    return _ABBREVIATIONS[k]


def never_ends(token, following, L=None):
    """Is the full stop at the end of `token` an abbreviation's, with `following`, the word after it, so that no sentence,
    line or phrase ends between them?  `L` None: by every language's list.

    A title is one before a name: a capital where the script has them.  A transcript written in one case throughout
    writes "mr. brown": both words in small letters are a title and its name where the language is known."""
    token = (token or "").rstrip()
    if not token.endswith(".") or token.endswith("..") or not (following or "").strip():
        return False
    bare = token.lstrip(_BEFORE_WORD)[:-1]
    nxt = following.lstrip(_BEFORE_WORD)[:1]
    if not bare or not nxt:
        return False
    have = _abbreviations(L)
    low = L is not None and bare == bare.lower()

    def listed(kind):
        return bare in have[kind] or (low and any(bare == w.lower() for w in have[kind]))

    if nxt.isdigit():
        return listed("before_number") or listed("never_last")
    if not nxt.isalpha():
        return False
    if listed("never_last"):
        return True
    if nxt.islower():
        return low and listed("titles")
    return bare in have["titles"]


_PREPOSITIONS = {}      # {(language key, the dictionary's stamp): the prepositions of several words, folded}


def _said_prepositions(L):
    """The prepositions the language's dictionary writes in several words (قبل از, a causa de, out of), folded."""
    c = lookup._conn(L.code)
    if c is None:
        return frozenset()
    k = (L.code, lookup._stamp(lookup.path_for(L.code)))
    if k not in _PREPOSITIONS:
        try:
            rows = c.execute("SELECT DISTINCT headword FROM entry WHERE pos = 'prep' AND headword LIKE '% %'").fetchall()
        except Exception:               # a dictionary of another shape names none
            rows = []
        _PREPOSITIONS.clear()
        _PREPOSITIONS[k] = frozenset(tuple(_key(w, L) for w in r[0].split()) for r in rows)
    return _PREPOSITIONS[k]


def _preposition_seams(keys, L, R, ends):
    """The seams inside a preposition of several words that ends in one of the language's own (`قبل از ضبط`, before the
    taping: never قبل | از ضبط) -> {seam index}.  `keys`: the tokens, folded; `ends`: which of them are
    adpositions.  One that ends in another word (en face) may be an adverb and closes nothing."""
    said = _said_prepositions(L)
    out = set()
    if not said:
        return out
    for i in range(len(keys)):
        for n in (4, 3, 2):
            if i + n < len(keys) and ends(i + n - 1) and tuple(keys[i:i + n]) in said:
                out.update(range(i + 1, i + n))
                break
    return out


def _spaced(text, L, R, have_dict, analysis=None, names=None):
    """A sentence cut at the seams between its tokens -> [chunk]: its
    punctuation, the language's function words, and -- where a dictionary is
    installed -- the parts of speech it gives the rest.  `have_dict` False
    is a language cut by its lists alone.

    `analysis` is what an analyzer read in this very text, or nothing: a word the
    rules cannot place takes its part of speech from it, and a seam it
    speaks for moves the way it says, as long as the writer's punctuation
    has not already said otherwise."""
    toks = _tokens(text, L)
    if len(toks) < 2:
        return [text.strip()] if text.strip() else []
    lex = _lexicon(L.key)
    head_final = (R.get("np_head") or "final") == "final"
    after = (R.get("adposition") or ("after" if head_final else "before")) == "after"
    pieces, cands = [], []
    for i, (tok, _start, _end) in enumerate(toks):
        pre, word, post = _clitics(tok, L, R) if L.spaced else ("", tok, "")
        key = _key(lookup._bare(tok, L), L)
        if (pre or post) and key not in lex:
            cands.append(_candidates(word, i == 0, L, R, lex, have_dict))
        else:
            pre = post = ""
            cands.append(_candidates(tok, i == 0, L, R, lex, have_dict))
        pieces.append((pre, post, key))
    # read twice: the first pass guesses each token from its neighbours'
    # likeliest classes, the second from what the first made of them -- so
    # `in that tone` sees `that` already read as the determiner it is
    parts = [key in _listed(L, R, "particles") for _pre, _post, key in pieces]
    guess = []
    for i, c in enumerate(cands):
        nxt = cands[i + 1][0] if i + 1 < len(cands) else None
        guess.append(_in_context(c, guess[i - 1] if i else None, nxt, after, parts[i]))
    cls = []
    for i, c in enumerate(cands):
        nxt = guess[i + 1] if i + 1 < len(cands) else None
        cls.append(_in_context(c, cls[i - 1] if i else None, nxt, after, parts[i]))
    seams, known = _assist(toks, analysis) if analysis is not None else ({}, {})
    held, edges = _unit_seams(toks, text, L, R, analysis, names, after)
    cls = [known.get(i, c) if c == "OTHER" else c for i, c in enumerate(cls)]
    left, right, lead = list(cls), list(cls), []
    for i, (pre, post, key) in enumerate(pieces):
        if pre:
            left[i] = _in_context(lex.get(pre) or ["DET"], cls[i - 1] if i else None,
                                  cls[i], after)
        if post:
            right[i] = (R.get("enclitics") or {}).get(post) or cls[i]
        lead.append(pre or key)
    whole = _preposition_seams([key for _pre, _post, key in pieces], L, R, lambda k: "ADP" in cands[k]) \
        if have_dict and not after else ()
    lo = int(R.get("min") or (2 if L.spaced else 1))
    hi = int(R.get("max") or (5 if L.spaced else 4))

    def cut(held, edges):
        said = dict(seams)
        said.update((k, v) for k, v in held.items() if v == "hold" and seams.get(k) != "join")
        marked = [toks[0] + (CUT, right[0], False)]     # (tok, start, end, gap-before, class, at a held unit's edge)
        for i in range(1, len(toks)):
            gap = _gap(toks, left, right, lead, i, L, R, have_dict)
            if i in said and left[i] != "PUNCT" and _mark_gap(toks[i - 1][0]) is None:
                gap = JOIN if said[i] == "join" else HOLD if said[i] == "hold" else max(gap, CUT)
            if i in whole and _mark_gap(toks[i - 1][0]) is None:
                gap = JOIN
            if held.get(i) == "title":
                gap = JOIN                       # Mr. | Brown: the full stop is the title's
            if gap >= edges.get(i, CUT + 1) and i not in held:
                gap = max(gap, CUT)
            marked.append(toks[i] + (gap, right[i], analysis is None and i not in held and (i + 1 in held or i - 1 in held)))
        groups, cur = [], [marked[0]]
        for m in marked[1:]:
            if m[3] >= CUT_AT:
                groups.append(cur)
                cur = [m]
            else:
                cur.append(m)
        groups.append(cur)
        return [g for g in _sized(groups, lo, hi) if g]

    # With no analyzer the cut stays what it was unless it parts something: cut again there, readers preferred the new
    # one 109 times to 14; where nothing was parted, moving the cut helped as often as it hurt (22 to 20).
    groups = cut({}, {}) if analysis is None else None
    if groups is None or {g[0][1] for g in groups[1:]} & {toks[i][1] for i in held if i < len(toks)}:
        groups = cut(held, edges)
    return [text[g[0][1]:g[-1][2]] for g in groups]


def _weight(s):
    """How long a piece of an unspaced sentence is to read: its characters,
    the punctuation and the spacing not counted."""
    return sum(1 for ch in s if unicodedata.category(ch)[0] not in "PZC")


def _grow(texts, seams, most):
    """The pieces of an unspaced sentence joined into its chunks.  seams[k]
    says how firmly texts[k] is closed off from texts[k + 1].

    A JOIN seam is closed first, whatever comes of it.  Then, while a chunk
    can grow, the weakest seam left is closed, the smallest result first, as
    long as the two sides together stay within `most` characters.  Cut after
    every particle a sentence falls into a word and its particle at a time;
    grown, an object keeps its verb (窓を開ける。) and a chunk comes to the
    two to eight characters docs/lang/ja.md asks for.  A seam at CUT -- a
    clause's end -- is never closed.  One at FIRM, after a topic or a
    subject, is closed only for the sentence's last piece, so that 雨が降る。
    stays one chunk and おばあさんが | 川で two.  `most` 0 grows nothing but
    the JOIN seams."""
    texts, seams = list(texts), list(seams)
    k = 0
    while k < len(seams):
        if seams[k] <= JOIN:
            texts[k:k + 2] = [texts[k] + texts[k + 1]]
            del seams[k]
        else:
            k += 1
    while most:
        best = None
        for k, seam in enumerate(seams):
            if seam == FIRM and k + 2 == len(texts):
                seam = LEAN
            if seam >= FIRM:
                continue
            size = _weight(texts[k]) + _weight(texts[k + 1])
            if size <= most and (best is None or (seam, size) < best[0]):
                best = ((seam, size), k)
        if best is None:
            break
        k = best[1]
        texts[k:k + 2] = [texts[k] + texts[k + 1]]
        del seams[k]
    return texts


def _bunsetsu(text, R):
    """An unspaced language cut where it breathes -> [(piece, seam)]: after a
    mark, and after a particle when a content word begins next.  The seam is
    how firmly the piece is closed off from the next one, for _grow().

    Read off the CHARACTERS, deliberately, where lib/words.py has no analyzer
    to ask.  The dictionary's word list is matched longest-first, which reads
    `へし` as a verb and `ています` as a noun, and a cut that trusted it
    inherited both mistakes and turned one into three chunks.  The particles
    are a closed list of a dozen and a half, they are single characters or
    two, and they do not change.

    A MARK (the language's `marks`: 、 。 ！ ？) ends a clause and cuts
    whatever follows it, kana included -- `柴刈りに、| おばあさんは` -- and it
    is read before the particles, so that `に、` is closed by its comma rather
    than left open because a comma is no content word.  More punctuation
    stays with it; a quote or bracket closing on it cuts only where a content
    word follows, because Japanese quotes into a particle: `待ってくれ！」と`.
    """
    closes = sorted(R.get("closes") or [], key=len, reverse=True)
    marks = sorted(R.get("marks") or [], key=len, reverse=True)
    if not closes and not marks:
        return []
    firm = set(R.get("firm") or [])
    opens = re.compile(R.get("opens_content") or r"[^\u3040-\u309f]")
    wide = int(R.get("max_chars") or 12)
    out, start, i, n = [], 0, 0, len(text)
    while i < n:
        mark = next((p for p in marks if text.startswith(p, i)), "")
        if mark:
            j, quoted = i + len(mark), False
            while j < n:
                more = next((p for p in marks if text.startswith(p, j)), "")
                if more:
                    j += len(more)
                elif _closing(text[j]):
                    j, quoted = j + 1, True
                else:
                    break
            if (j < n and _weight(text[start:j])
                    and (not quoted or opens.match(text[j]))):
                out.append((text[start:j], CUT))
                start = j
            i = j
            continue
        hit = next((p for p in closes if text.startswith(p, i)), "")
        if hit:
            j = i + len(hit)
            grown = j - start
            if j < n and grown > 1 and (opens.match(text[j]) or grown >= wide):
                out.append((text[start:j], CUT if _is_punct(hit)
                            else FIRM if hit in firm else LEAN))
                start = j
            i = j
            continue
        i += 1
    if start < n:
        out.append((text[start:], CUT))
    return [(p, s) for p, s in out if p]


# SudachiPy's parts of speech, as lib/words.py hands them over: six fields,
# the first the part of speech and the sixth an inflected word's form.
_JA_MARK = ("補助記号", "記号")
_JA_FUNCTION = ("助詞", "助動詞", "接尾辞")
_JA_PREDICATE = ("動詞", "形容詞", "形状詞")
_JA_INFLECTS = ("動詞", "形容詞", "助動詞", "形状詞")


def _held(got, k, R):
    """Whether the seam before got[k] is one the language's "hold" (lib/lang/<code>.chunk.json) never cuts: a
    particle got[k - 1] and the predicate got[k] that finishes its phrase.  got is words.parsed()'s
    [(surface, [(morpheme, part_of_speech, dictionary_form)])]."""
    a, b = got[k - 1], got[k]
    if b[1] and list(b[1][0][1])[:2] in [list(x) for x in R.get("binds_back") or []]:
        return True
    hold = R.get("hold") or []
    if not hold or k < 2:
        return False
    ppos = R.get("hold_pos") or ""
    if not ppos or len(a[1]) != 1 or list(a[1][0][1])[:1] != [ppos] or not b[1]:
        return False
    said = a[0]
    neg = set(R.get("negation") or [])
    before = got[k - 2][1]
    for h in hold:
        if h.get("particle") != said:
            continue
        if h.get("negated"):
            if not any(d in neg for _m, _p, d in b[1][1:]) and not (b[1][0][2] in neg):
                continue
        elif b[1][0][2] not in (h.get("then") or []):
            continue
        if "after_sub" in h and (list(before[-1][1]) + ["*"] * 3)[2] != h["after_sub"]:
            continue
        if "after_prefix" in h and not (list(before[0][1])[:1] == ["接頭辞"] and before[0][0] in h["after_prefix"]):
            continue
        if "after_said" in h and got[k - 2][0] != h["after_said"]:
            continue
        if "after_lemma" in h:
            j = k - 2
            while j >= 0 and len(got[j][1]) == 1 and list(got[j][1][0][1])[:1] == [ppos]:
                j -= 1
            if j < 0 or got[j][1][-1][2] not in h["after_lemma"]:
                continue
        return True
    return False


def _neg_adverb(got, k, R):
    """Whether got[k - 1] closes one of the language's "neg_adverbs" (its text, or that of the last two words) and a
    negation follows in the clause: the seam before got[k] is then never cut."""
    adv = set(R.get("neg_adverbs") or [])
    if not adv:
        return False
    if got[k - 1][0] not in adv and not (k >= 2 and got[k - 2][0] + got[k - 1][0] in adv):
        return False
    neg = set(R.get("negation") or [])
    for _w, pieces in got[k:]:
        if pieces and list(pieces[0][1])[:1] == ["補助記号"]:
            return False                    # the clause ended first
        if any(d in neg for _m, _p, d in pieces):
            return True
    return False


def _ja_seam(a, b):
    """How firmly two neighbouring Japanese words hold together, from what
    SudachiPy says of their pieces: a, b are the [(morpheme, part_of_speech,
    dictionary_form)] of each, as words.parsed() gives them.

    JOIN where they may never be parted; CUT at the end of a clause; FIRM
    after a topic or a subject; and in between, the lower the likelier the
    two are one phrase -- a word leaning toward the verb after it most of
    all."""
    head, last, then = a[0][1], a[-1][1], b[0][1]
    said = a[-1][0]
    form = (tuple(last) + ("*",) * 6)[5]
    predicate = then[0] in _JA_PREDICATE
    # 1 -- punctuation, particles, the copula and suffixes attach back, and
    # an opening bracket or a prefix forward
    if head[0] == "補助記号" and head[1] == "括弧開":
        return JOIN
    if then[0] in _JA_MARK and then[1] != "括弧開":
        return JOIN
    if then[0] in _JA_FUNCTION or last[0] == "接頭辞":
        return JOIN
    if head[0] in _JA_MARK:
        return CUT                            # 5 -- 、 。 ！ 」 end a clause
    # 4 -- a modifier binds forward: この本, 大きな桃, 寒い朝, 元気な男の子,
    # 私の本, and a figure its counter, 三人
    if last[0] == "連体詞" or (last[0] in _JA_INFLECTS and form.startswith("連体形")):
        return JOIN
    if (last[0] == "助詞" and said == "の") or (last[0] == "名詞" and last[1] == "数詞"):
        return JOIN
    # 2, 3 -- a noun with the する that makes it a verb (勉強 している), and a
    # dependent verb after anything but a particle (ありがとう ございました)
    if last[0] == "名詞" and then[0] == "動詞" and b[0][2] in ("する", "出来る"):
        return JOIN
    if then[0] == "動詞" and then[1] == "非自立可能" and last[0] != "助詞":
        return JOIN
    if last[0] in ("名詞", "代名詞") and then[0] in ("名詞", "代名詞"):
        # a compound the analyzer left in two, unless the first is a noun
        # used as an adverb: 毎日 | 日本語を
        return LEAN if last[2] == "副詞可能" else JOIN
    if last[0] == "助詞":
        if last[1] == "係助詞":
            return FIRM                       # は も: the topic
        if last[1] == "格助詞":
            if said == "が":
                return CUT_AT if predicate else FIRM
            return LEAN - 5 if predicate else LEAN + 5
        if last[1] == "副助詞":
            return LEAN if predicate else LEAN + 5
        if last[1] == "接続助詞":
            if said in ("て", "で"):         # 持って帰る: a verb in two words
                return LEAN - 15 if predicate else CUT_AT
            return FIRM                       # ば と けど ながら: a clause
        if last[1] == "終助詞":
            return CUT
        return LEAN + 5
    if last[0] in _JA_INFLECTS:
        if form.startswith(("終止形", "命令形", "意志推量形")):
            return CUT                        # a finished clause
        if form.startswith("連用形"):
            return LEAN - 5 if predicate else CUT_AT   # 6 -- 大切に育てる
        return CUT_AT
    if head[0] == "副詞":
        return LEAN - 5 if predicate else LEAN + 5     # 6
    if head[0] == "接続詞":
        return LEAN + 15
    if head[0] == "感動詞":
        return CUT
    return LEAN + 5


# pkuseg's parts of speech (the PKU tag set), in the few kinds the Chinese cut
# is written in.  A time word, a place word, a localizer, a numeral and a
# measure word are nominal; an adjective is a predicate in Chinese as often as
# a modifier, and is read as one where no noun follows it.
_ZH_NOMINAL = frozenset("n nr ns nt nz nx s f t r vn an j i l m q b".split())
_ZH_VERBAL = frozenset("v vd vx a ad z".split())
_ZH_DET = frozenset("这 那 哪 每 某 各 该 此 这个 那个 这些 那些 哪个 哪些 "
                    "什么 其他 其它 有些 所有 任何 整个 一些".split())
_ZH_COORD = frozenset("和 与 跟 同 及 以及 或 或者 还是 并".split())
_ZH_OPEN = "「『（《〈【“‘"


def _zh_seam(a, ta, b, tb, tc, pred):
    """How firmly two neighbouring Chinese words hold, from their tags; tc
    is the tag of the word after b, and `pred` whether a verb or a coverb has
    already come in this clause before a."""
    nominal = ta in _ZH_NOMINAL
    if tb == "w":
        return CUT if b[:1] in _ZH_OPEN else JOIN   # a mark stays with its words
    if ta == "w":
        return JOIN if a[:1] in _ZH_OPEN else CUT   # 5 -- and ends the clause
    if tb in ("u", "y", "k"):
        return JOIN                           # 的 了 着 过, 吗 呢 吧, a suffix
    if ta in ("y", "e", "o"):
        return CUT                            # a sentence particle, an interjection
    if ta == "u":
        if a in ("的", "地", "之", "得"):
            return JOIN                       # the modifier, bound to its head
        return LEAN - 5 if tb in _ZH_NOMINAL else CUT_AT   # 住着 一位老人
    if tb == "c":
        return CUT_AT if b in _ZH_COORD else FIRM   # 和他的猫; 但是 opens a clause
    if ta in ("c", "p", "h"):
        return JOIN                           # a conjunction opens, a coverb takes its object
    if tb == "p":
        return JOIN if ta == "d" else LEAN    # 都在; 他 在灯下
    if tb == "a" and nominal and tc in _ZH_NOMINAL:
        return JOIN                           # 一个 小 村子: the adjective is its noun's
    if ta in ("m", "q"):
        return LEAN if tb in _ZH_VERBAL else JOIN   # 一位老人, 两分钟就好
    if ta == "r" and a in _ZH_DET:
        return JOIN                           # 什么茶, 这本书
    if ta in ("a", "b") and tb in _ZH_NOMINAL:
        return JOIN                           # 小村子
    if ta == "d":
        return JOIN if tb in _ZH_VERBAL or tb == "d" else LEAN   # 很好, 不去
    if ta == "f" and tb in _ZH_VERBAL:
        return FIRM                           # 村子里 | 住着
    if nominal and tb == "f":
        return JOIN                           # 桌子 上
    if nominal and tb in _ZH_NOMINAL:
        return LEAN if "t" in (ta, tb) else JOIN   # 我 昨天; 河边, 灯下
    if ta in _ZH_VERBAL and tb in _ZH_VERBAL:
        return LEAN - 15                      # 想要: two verbs, one predicate
    if ta in _ZH_VERBAL and tb in _ZH_NOMINAL:
        return LEAN - 5                       # 看书: the verb, with its object
    if nominal and tb in _ZH_VERBAL:
        # the subject leans toward its verb; a noun that already follows a
        # verb or a coverb in this clause ends that phrase, and the verb after
        # it begins the next: 他在灯下 | 看书, 老人去河边 | 打水
        return FIRM if pred else LEAN
    return LEAN + 5


def _zh_seams(tagged):
    """[(word, tag)] -> a seam for every gap between two words.

    A coverb binds its object and 的 its head, a measure word its number and
    its noun, an adverb the verb after it.  A verb takes its object, leaning;
    a subject leans toward its verb.  Where a verb or a coverb has already
    come in the clause, the noun before the next verb closes a phrase, FIRM,
    and the pieces grow no further across it than across a topic in
    Japanese.  Measured on this toolbox's own Chinese fixtures, the cut is
    the hand's: 每天早上， | 老人去河边 | 打水。 and 你好， | 我想要一杯茶."""
    seams, pred = [], False
    for k in range(1, len(tagged)):
        (a, ta), (b, tb) = tagged[k - 1], tagged[k]
        tc = tagged[k + 1][1] if k + 1 < len(tagged) else ""
        seams.append(_zh_seam(a, ta, b, tb, tc, pred))
        if ta == "w" and a[:1] not in _ZH_OPEN:
            pred = False
        elif ta in ("v", "vd", "vx", "p"):
            pred = True
    return seams


def _inside_entries(text, starts, L, R):
    """The seams (k: between word k-1 and word k) that fall inside a word the dictionary holds whole and that
    begins where one of the cutter's words begins: 走|不动 (走不动), 说|不出话来, 决|不是 (决不).  Only where the
    language's chunk rules ask for it ("whole_entries": the longest entry tried, in characters) and a dictionary is
    installed; never across a mark."""
    most = int(R.get("whole_entries") or 0)
    if most < 2 or not lookup.available(L.code):
        return set()
    c = lookup._conn(L.code)
    inside = set()
    for j, a in enumerate(starts):
        nxt = [k for k in range(j + 1, len(starts)) if starts[k] - a < most]
        if not nxt:
            continue
        for n in range(most, 1, -1):
            w = text[a:a + n]
            if len(w) < n or not all(ch.isalnum() for ch in w):
                continue
            ks = [k for k in nxt if starts[k] < a + n]
            if ks and lookup._known(c, w):
                inside.update(ks)
                break
    return inside


def _by_words(text, L, R):
    """A sentence cut between the words lib/words.py divides it into, by the
    parts of speech its analyzer names -> [chunk]; [] where no analyzer here
    names them, and the characters are read instead."""
    got = words.parsed(text, L.code)
    if not got:
        return []
    starts, at = [], 0
    for surface, _pieces in got:
        i = text.find(surface, at)
        if i < 0:
            return []
        starts.append(i)
        at = i + len(surface)
    ends = starts[1:] + [len(text)]
    texts = [text[(starts[k] if k else 0):ends[k]] for k in range(len(got))]
    if words.rules(L.code).get("analyzer") == "spacy_pkuseg":
        between = _zh_seams([(w, pieces[0][1][0] if pieces else "")
                             for w, pieces in got])
    else:
        between = [_ja_seam(got[k - 1][1], got[k][1]) for k in range(1, len(got))]
    for k in range(1, len(got)):
        if _held(got, k, R) or _neg_adverb(got, k, R):
            between[k - 1] = JOIN
    for k in _inside_entries(text, starts, L, R):
        between[k - 1] = JOIN
    seams = []
    for k in range(1, len(got)):
        seam = between[k - 1]
        if seam < CUT and text[starts[k - 1] + len(got[k - 1][0]):starts[k]].isspace():
            seam = max(seam, CUT_AT)          # a space the writer left: a seam, not a wall
        seams.append(seam)
    grown = _grow(texts, seams, int(R.get("grow_to") or 0))
    return [c.strip() for c in grown if c.strip()]


def phrase(text, lang, analysis=None, names=None):
    """The sense groups of one sentence -> [str], or [] where nothing can be
    said (a spaced sentence with no dictionary and no punctuation to cut at,
    or nothing to cut).  `analysis`, a good analyzer.Result of exactly this text,
    is listened to by a spaced language; Japanese and Chinese are cut by their
    own analyzers whatever is said here.  `names`: the book's or the video's own list of names, never parted."""
    L = languages.get_or_default(lang)
    if not (text or "").strip():
        return []
    R = rules(L.key)
    if not L.spaced and (R.get("closes") or R.get("marks")):
        got = _by_words(text, L, R)
        if not got:
            pieces = _bunsetsu(text, R)
            got = [c.strip() for c in _grow([p for p, _s in pieces],
                                            [s for _p, s in pieces[:-1]],
                                            int(R.get("grow_to") or 0))
                   if c.strip()]
        return got if len(got) > 1 else [text.strip()]
    have_dict = _have_dict(L)
    if L.spaced:
        if analysis is not None or have_dict or _lexicon(L.key):
            return _spaced(text, L, R, have_dict, analysis, names)
        # nothing to read a class from: the punctuation is all there is
        return _clauses(text, L, R)
    return _spaced(text, L, R, True) if have_dict else []


def phrase_short(lang, assisted=False, whole=False):
    """Why sense groups cannot be cut properly in this language on this machine, in a sentence a person reads
    beside the result -> str, or "" where nothing is missing.  `assisted`: an analyzer is helping (assisting()).

    The cases are the ones phrase() itself falls back in: a spaced language with no dictionary and no word lists
    of its own is cut at its punctuation only (French, German, Spanish, Catalan, Hindi and Arabic ship no
    lists), and an unspaced one with neither rules nor a dictionary is not cut at all.  Japanese and Chinese
    always have their rules (closes, marks), so their sense groups are cut with or without the analyzers.
    `whole`: every sentence of the text stayed one chunk, and that is said even where the lists were there."""
    L = languages.get_or_default(lang)
    R = rules(L.key)
    if not L.spaced and (R.get("closes") or R.get("marks")):
        return ""
    name = L.name
    if assisted or _have_dict(L):
        return "no sentence had a place to cut it at: each was short enough to be one sense group." if whole else ""
    if L.spaced and _lexicon(L.key):
        return ("no %s dictionary is installed, and the short list of words Parseh knows without one found no "
                "place to cut any sentence. A dictionary is fetched on Settings \u2192 Reading help." % name
                if whole else "")
    if L.spaced:
        return ("no %s dictionary is installed, and without one nothing here can tell its words' parts of speech "
                "apart, so a sentence was cut only at its commas and other punctuation, and a sentence with none "
                "stayed one chunk. A dictionary is fetched on Settings → Reading help." % name)
    return ("no %s dictionary is installed, and without one nothing here can find where its phrases end, so "
            "every sentence stayed one chunk. A dictionary is fetched on Settings → Reading help." % name)


def word_class(token, lang):
    """The class this chunker reads one word as -- "AUX", "VERB", "NOUN",
    "ADP" and the rest -- or "" where nothing can say.

    The cut itself reads every word IN ITS PLACE (_spaced), which is what
    makes `that man` and `that he` come out differently; this answers for a
    word standing alone, which is all a caller wants that is asking a
    different question about the same text.  The video door's transcript
    tidier asks it where a sentence ends: in a verb-final language a finite
    verb or a copula is the end of one, and that is a class away.
    """
    if not (token or "").strip():
        return ""
    try:
        return _class(token.strip(), languages.get_or_default(lang).code) or ""
    except Exception:
        return ""


def verb_final(lang):
    """Does this language put its verb at the end of the sentence?  The
    language's own rules say so (lib/lang/<code>.chunk.json)."""
    return bool(rules(languages.get_or_default(lang).code).get("verb_final"))


def chunk_all(texts, lang, how=DEFAULT_WAY, assist=None, names=None):
    """Every sentence of a text, cut the asked-for way -> [[chunk, ...], ...].

    One entry point for a whole text, so a caller cannot accidentally cut a
    book one way and one of its chapters another.  `assist` and `names` as in chunk().
    """
    if how not in WAYS:
        raise ValueError("no such way of chunking: %r (%s)"
                         % (how, ", ".join(WAYS)))
    return [chunk(t, lang, how, assist, names) for t in (texts or [])]


def exact(chunks, text):
    """Is each chunk a slice of `text`, in order, with only white space left
    between them?  `reproduces` folds white space, so it cannot say this."""
    at = 0
    for c in chunks:
        i = text.find(c, at)
        if i < 0 or text[at:i].strip():
            return False
        at = i + len(c)
    return not text[at:].strip()


def assisting(code, variety=None):
    """The `assist` of chunk() if somebody chose it on Settings -> Linguistic
    analysis and this language has an analyzer ready, else None.

    NOT FOR A VARIETY (`variety`, the book's or the video's: Arabic's egy, lev, gulf, mor): the analyzers read
    the standard language, and their reading of a dialect is not one to cut it by (as for lookup, serve.py)."""
    import analysisconfig
    import analyzer
    if variety or analysisconfig.choice("chunking") != "assist" or not analyzer.available(code, syntax=True):
        return None
    return lambda text: analyzer.analyze(code, text, syntax=True)


def chunk(text, lang, how=DEFAULT_WAY, assist=None, names=None):
    """One sentence, cut the asked-for way.  Always reproduces `text`.

    `assist`, a function from text to analyzer.Result, is for new text only: an
    edited chunk is never cut again by anything.  Whatever goes wrong with it
    -- no answer, an answer that fails, a cut that is not a slice of the text
    -- the cut is the one there would have been without it."""
    text = (text or "").strip()
    if not text:
        return []
    if how not in WAYS:
        raise ValueError("no such way of chunking: %r (%s)"
                         % (how, ", ".join(WAYS)))
    if how == "sentence":
        return [text]
    if assist is not None:
        result = assist(text)
        if result is not None and result.ok and result.text == text:
            got = phrase(text, lang, result, names) or []
            if got and exact(got, text):
                return got
    got = phrase(text, lang, None, names) or [text]
    return got if reproduces(got, text, lang) else [text]


def reproduces(chunks, text, lang):
    """Do these chunks add up to that text?  The invariant the whole toolbox
    rests on, asked here so that a chunker which loses a word can be caught
    by the thing that wrote it rather than by a checker two steps later."""
    L = languages.get_or_default(lang)
    if L.spaced:
        return " ".join(" ".join(chunks).split()) == " ".join((text or "").split())
    return re.sub(r"\s+", "", "".join(chunks)) == re.sub(r"\s+", "", text or "")


def _cli(argv):
    if not argv:
        print(__doc__.strip().split("\n\n")[0])
        print("\n  python3 lib/chunker.py <code> [--way sentence|phrase] <text>")
        return 2
    code, argv = argv[0], argv[1:]
    how = "phrase"
    if argv and argv[0] == "--way":
        how, argv = argv[1], argv[2:]
    text = " ".join(argv)
    for c in chunk(text, code, how):
        print("  |%s|" % c)
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv[1:]))
