#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The translations of a word, read off the sentences people translated.

THE TRANSLATOR HAS ALREADY TOLD THE SENSES APART.  Italian `banca` and
`riva` are both English `bank`; turn it round and English `bank` is Italian
`banca` in one sentence and `riva` in another, and the person who
translated each sentence chose.  So the senses of a word that matter to a
learner are the different words its translations use -- found without a
chatbot and without a guess, in the corpus the reading help already has.

Two ways in, and the pack uses both where it can:

CORPUS-LED, for every pair.  A gloss-language word that turns up in the
word's translations far more often than in the corpus as a whole is one of
its translations: `dog` is in a third of the sentences holding `cane` and in
one in two hundred of all sentences.  `the` is in most of both, and is
nothing.  A word that turns up only alongside a stronger one (`barked`
beside `dog`) is a collocate, not a sense, and is folded into it.

DICTIONARY-LED, where the dictionary's senses are written in the gloss
language (English, for the dictionaries Parseh fetches).  Each sense line's
own words, widened with WordNet's synonym table, are looked for in the
translation: the dictionary names the senses, the corpus confirms which of
them the sentences use.  Two dictionary senses that come out as the same
translation are one unit, because recalling them is the same task.

A sentence goes to the first translation it contains; one that contains
none is UNSORTED, which the door may use to review a word and never to
introduce one.

The module reads no file of its own: the builder hands it the gloss
language's counts (GlossIndex, made in one pass over the corpus) and, where
there is one, the dictionary's senses and the synonym table.
"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages                                              # noqa: E402

# fixes.md 7 gloss-first (lane 2's one change to this file, in shown_forms): a dictionary line's translation is shown
# as its own word -- the shortest spelling of it the sentences write (snore, not snored) -- not its commonest
RULE_SHOWN_OWN_WORD = True
# a0.8.5 (the meanings brief D): a dictionary meaning is shown as the dictionary writes it (dictionary_spelling), and one
# only the sentences name in lower case (shown_forms)
RULE_SHOWN_DICTIONARY = True

# A gloss word is a translation when at least this share of the word's
# sentences hold it (and never fewer than two of them) ...
MIN_SHARE = 0.15
MIN_HITS = 3
# Where the dictionary has named the senses, a translation it does not name
# needs this much more evidence: the corpus confirms the dictionary's senses
# and adds one only where the translators plainly agree on it.
EXTRA_SHARE = 0.3
# ... and it is this many times likelier in them than in the corpus.
MIN_LIFT = 3.0
CONFIRMED_HITS = 2          # sentences that keep a translation Wiktionary's tables confirm (C10)
# A candidate whose sentences are mostly (this share) sentences of a stronger
# one is that one's collocate, not a sense of its own.
COLLOCATE_SHARE = 0.6
MAX_TRANSLATIONS = 6
# The commonest gloss words of the corpus are its function words; the
# dictionary's sense lines are full of them ("to be", "a kind of") and they
# name no sense.
FUNCTION_WORDS = 60
STOP_MIN_CORPUS = 2000
TOKEN_MEMO = 400000         # unspaced translations kept cut (tokens): 280,000 in en-ja
_PIECE_SEP, _KEY_SEP = "\x1f", "\x1e"     # (the memo's string: see tokens)

# THE SORTER'S STRICTER RULES (a0.8.3, fixes.md 1 `sorter`, the evaluation's dry run built as measured; each on its
# own constant; A and C on, B off).  A sentence a rule touches is KEPT, unsorted: it shows no meaning and nothing highlighted.
# (A) a sentence stays under a meaning only where its highlighted word is that meaning's own word -- not another
#     word of the same dictionary line or a synonym that stood for it ("do" under make, "want" under joy);
RULE_SORT_HIGHLIGHT = True
# (B) no meaning only the sentences gave (dict_sense -1), for a word whose dictionary names a meaning the sentences
#     have: what recurs in translations is as often a collocate, an auxiliary or one inflected form as the word's
#     meaning.  BUILT, AND OFF BY THE OWNER'S DECISION OF 2026-12-11 (after the Words evaluation's second run): on the
#     first run's readings, the meanings it drops were 90 right for 35 wrong (28 % faulted, against 13.5 % for the
#     dictionary's own); with A and C on it takes wrong meanings from 15.8 % to 15.0 % per condition, but doubles
#     the sorted sentences left with no meaning (8.4 % to 16.9 %) and raises the words with no sorted sentence from
#     2.4 % to 3.3 %.  Nothing the pack knows of a meaning separates the right ones from the wrong ones, so no
#     selective form, and not the wide one (every meaning only the sentences gave), is built;
RULE_SORT_DICTIONARY_ONLY = False
# (C) no meaning whose key is one of the gloss language's commonest words (GlossIndex.stop) or, in English, of its
#     closed classes and be, have, do, go: "come out" became `out`, "over, gone" `go`.
RULE_SORT_NOT_COMMON = True


def own_hit(trans, hit, gx, verb_of=None):
    """Whether the highlighted word `hit` is the translation's own word (fixes.md 1 (A)), as the evaluation's dry run
    read it: its key is the translation's; for a phrase, every word of the phrase is among the hit's; outside
    English (no stemmer), the same word but for a short ending; `verb_of(hit)` names a verb of the gloss language
    whose keys are the phrase's (fixes.md 10: بالا بروید is بالا رفتن's).  True where there is no hit to judge."""
    if not trans or not hit:
        return True
    if " " in trans:
        noise = gx.noise()
        ks = [k for _s, k in gx.tokens(hit) if k not in noise]
        if all(x in ks for x in trans.split(" ")):
            return True
        head = verb_of(hit) if verb_of else None
        return bool(head) and " ".join(k for _s, k in gx.tokens(head)) == trans
    toks = gx.tokens(hit)
    hk = toks[0][1] if len(toks) == 1 else gx.fold(hit)
    if hk == trans:
        return True
    return (not gx.english and len(trans) >= 4 and (
        (hk.startswith(trans[:max(4, len(trans) - 1)]) and 0 <= len(hk) - len(trans) <= 3)
        or (trans.startswith(hk[:max(4, len(hk) - 1)]) and 0 <= len(trans) - len(hk) <= 3)))


def common_keys(gx):
    """The keys rule (C) keeps no meaning of: the gloss language's commonest words, and in English its closed
    classes and the bases of be, have, do, go (and not)."""
    got = set(gx.stop())
    if gx.english:
        got |= {gx.fold(w) for w in _EN_CLOSED} | _EN_CLOSED | set(_EN_BASE.values())
    return frozenset(got)


def strict_sort(cands, translations, gx, verb_of=None, lost=None):
    """The sorter's stricter rules on a word's assigned sentences (fixes.md 1): -> the translations kept.  Each
    sentence of `cands` ({"trans", "hit"}) that a rule touches is unsorted in place (trans and hit ''); a
    translation (B) or (C) leaves out is dropped from the list.  `lost(rule)` is told each sentence touched."""
    drop = set()
    if RULE_SORT_DICTIONARY_ONLY and any(t.dict_sense >= 0 for t in translations):
        # (as the dry run measured it: only for a word whose dictionary named a meaning the sentences have)
        drop |= {t.trans for t in translations if t.dict_sense < 0}
    if RULE_SORT_NOT_COMMON:
        common = common_keys(gx)
        drop |= {t.trans for t in translations if t.trans in common and not t.small}
    for s in cands:
        t = s.get("trans")
        if not t:
            continue
        why = ("B" if t in drop and RULE_SORT_DICTIONARY_ONLY and any(
                   x.trans == t and x.dict_sense < 0 for x in translations)
               else "C" if t in drop
               else "A" if RULE_SORT_HIGHLIGHT and not own_hit(t, s.get("hit"), gx, verb_of)
               else "")
        if why:
            # kept: the builder still counts it under the meaning it had (its cap), and shows none
            s["trans"], s["hit"], s["was"] = "", "", t
            if lost:
                lost(why)
    return [t for t in translations if t.trans not in drop]


# THE ENGLISH FORMS lib/getsyn.py's stem leaves apart and a translation must
# not be split on: `essere` is `is` in one sentence and `was` in the next,
# and those are one meaning in two tenses.  Kept here, not in getsyn.stem,
# whose keys must stay identical to lib/mt.js's.
_EN_BASE = {}
for _base, _forms in (("be", "is am are was were been being 's 're 'm isn't aren't wasn't weren't"),
                      ("have", "has had having 've hasn't haven't hadn't"),
                      ("do", "does did done doing doesn't don't didn't"),
                      ("go", "goes going gone went"),
                      ("not", "n't")):
    for _f in _forms.split():
        _EN_BASE[_f] = _base
_EN_NOISE = frozenset(("a", "an", "the", "to", "of", "one", "someone", "something",
                       "somebody", "used", "etc", "or", "and", "in", "on", "by",
                       "for", "with", "as", "e", "g", "eg", "ie", "sth", "sb"))
_PAREN = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
# THE ENGLISH CLOSED CLASSES: pronouns, auxiliaries and their contractions,
# prepositions, determiners, conjunctions.  Word alignment links them to a word
# as readily as its meaning ("I'm not FROM AROUND here", "SHE'D rather"), so
# they come off the ends of an aligned phrase (wordpack.aligned_for).  Other
# gloss languages use their commonest words (GlossIndex.stop) instead.
_DEMONSTRATIVE = frozenset(("this", "that", "these", "those", "here", "there"))
_EN_CLOSED = frozenset((
    "i me my mine myself you your yours yourself yourselves he him his himself she her hers herself "
    "it its itself we us our ours ourselves they them their theirs themselves this that these those "
    "who whom whose which what there here "
    "i'm i've i'd i'll you're you've you'd you'll he's he'd he'll she's she'd she'll it's it'd it'll "
    "we're we've we'd we'll they're they've they'd they'll that's there's what's who's let's "
    "be is am are was were been being have has had having do does did done doing "
    "will would shall should can could may might must ought "
    "isn't aren't wasn't weren't hasn't haven't hadn't doesn't don't didn't won't wouldn't "
    "shan't shouldn't can't cannot couldn't mightn't mustn't needn't "
    "not no nor a an the some any every each all both either neither "
    "of to in on at by for with from than as about into onto upon per via over under "
    "up down out off around through across along after before between among against "
    "and or but if so because while though although "
    "very too just quite").split())

# A SENSE OF TWO WORDS IS ONE TRANSLATION.  sfiga is "bad luck", paghetta
# "pocket money", cavia "guinea pig": taught as the one word the sentences use
# most, the pack said `luck`, `pocket`, `guinea` -- the meaning lost or turned
# round (measured on Italian-English 2026-12-03: 324 words, nearly every one
# wrong).  A part of a sense line with two to four words (function words and
# placeholders aside) is a PHRASE; where the sentences write it, the phrase is
# the translation and its words are not translations of their own.
PHRASE_MAX = 4
PHRASE_SHARE = 0.5
_PLACEHOLDER = frozenset(("one's", "oneself", "someone's", "somebody's", "something's", "anyone", "anything"))
# A TRANSLATION ANOTHER WORD OF THE SENTENCE ACCOUNTS FOR IS THAT WORD'S.  The
# corpus-led way takes a gloss word the word's sentences hold far more often
# than the corpus does -- and a word that keeps company with another inherits
# that one's translation: cognizione got `lost` ("Ho perso la cognizione del
# tempo", perdere), novello `beach` (spiaggia), orologeria `bomb` (bomba),
# cucchiaino `tea` (tè).  Where, in at least this share of the sentences that
# hold the candidate, another word of the source sentence has it among its own
# dictionary senses, the candidate is explained away (measured 2026-12-03: 613
# of Italian's 3 616 corpus-led translations, nearly all wrong).
EXPLAINED_SHARE = 0.5


def phrases(text, gx):
    """The phrases of a sense line: [key sequence] for each of its comma parts
    that is two to four words once function words and placeholders are off."""
    noise = gx.noise()
    out = []
    for part in re.split(r"[,;]", _PAREN.sub(" ", text or "")):
        seq = [k for _s, k in gx.tokens(part)
               if k not in noise and k not in _PLACEHOLDER and len(k) >= 2 and not k.isdigit()]
        if 2 <= len(seq) <= PHRASE_MAX and seq not in out:
            out.append(seq)
    return out


def _phrase_at(toks, seq, noise):
    """(first, last) token indexes of `seq` written in order in `toks` (function
    words skipped, one other word allowed between two of its words), or None."""
    pos = [i for i, (_s, k) in enumerate(toks) if k not in noise]
    keys = [toks[i][1] for i in pos]
    for start in range(len(keys)):
        if keys[start] != seq[0]:
            continue
        j, ok = start, True
        for want in seq[1:]:
            nxt = [x for x in range(j + 1, min(j + 3, len(keys))) if keys[x] == want]
            if not nxt:
                ok = False
                break
            j = nxt[0]
        if ok:
            return pos[start], pos[j]
    return None


def _span(dst, toks, first, last):
    """The text of a sentence from its token `first` to `last`, as written."""
    at = 0
    a = b = None
    for i, (surface, _k) in enumerate(toks):
        j = dst.find(surface, at)
        if j < 0:
            return " ".join(s for s, _k in toks[first:last + 1])
        if i == first:
            a = j
        at = j + len(surface)
        if i == last:
            b = at
            break
    return dst[a:b] if a is not None and b is not None else ""


def _lookup():
    import lookup                                             # noqa: E402
    return lookup


class GlossIndex:
    """The gloss language's words as the sense finder compares them.

    `fold(word)` is the key two spellings of one translation share: the
    dictionary's own folding, and for English also getsyn's stem (dog and
    dogs, went and go are one translation).  `df` counts how many of the
    corpus's translations hold each key, `n` how many translations there
    were; add() feeds it one translation at a time, so the builder makes it
    in the same pass that reads the corpus and holds no text.
    """

    def __init__(self, gloss):
        self.G = languages.get_or_default(gloss)
        self.english = self.G.code == "en"
        self.df = {}
        self.n = 0
        self._stop = None
        # a0.8.4 (E1): the gloss language's function words counted on a larger source than this corpus (the
        # builder's: the largest corpus here that holds the language, its frequency list, wordpack._GLUE)
        self.wide = None
        self._cache = {}
        self._lk = _lookup()
        if self.english:
            import getsyn                                     # noqa: E402
            self._stem = getsyn.stem
        else:
            self._stem = None

    def fold(self, word):
        got = self._cache.get(word)
        if got is not None:
            return got
        lk = self._lk
        w = lk._fold(lk._bare(word, self.G), self.G)
        if w and self.english:
            w = w.replace("’", "'")
            w = _EN_BASE.get(w, w)
            if w not in _EN_BASE.values():
                w = self._stem(w) or w
        if len(self._cache) < 200000:
            self._cache[word] = w
        return w

    def tokens(self, text):
        """[(surface, key)] of a translation, in order, punctuation off."""
        if not text:
            return []
        if self.G.spaced:
            raw = text.split()
        else:
            # AN UNSPACED TRANSLATION IS CUT ONCE.  The cut asks the dictionary about every piece of the
            # sentence, and a pack reads the same translations many times (the gloss pass, each word's
            # candidates and sample, the aligner): en-ja spent 1,012 of its 1,065 s here
            #
            # KEPT AS ONE STRING A TRANSLATION (7.3): as a tuple of (surface, key) pairs each cut cost
            # some 2 KB of Python objects, and en-ja keeps 280,000 of them (1,281 MB at its peak).  The
            # pieces are joined by a control character no text holds, a key written only where it is
            # not its surface; it is split again on a hit, which costs far less than the cut
            memo = self.__dict__.setdefault("_cut", {})
            got = memo.get(text)
            if got is not None:
                return [(p, p) if _KEY_SEP not in p else tuple(p.split(_KEY_SEP, 1))
                        for p in got.split(_PIECE_SEP)] if got else []
            import corpus                                     # noqa: E402
            raw = corpus.words_of(self.G.code, text)
            out = self._tokens_of(raw)
            if len(memo) < TOKEN_MEMO and not any(_PIECE_SEP in s or _KEY_SEP in s for s, _k in out):
                memo[text] = _PIECE_SEP.join(s if s == k else s + _KEY_SEP + k for s, k in out)
            return out
        return self._tokens_of(raw)

    def _tokens_of(self, raw):
        out = []
        lk = self._lk
        for r in raw:
            s = lk._bare(r, self.G)
            if not s:
                continue
            k = self.fold(s)
            if k:
                out.append((s, k))
        return out

    def keys(self, text):
        return {k for _s, k in self.tokens(text)}

    def keys_cased(self, text, caps):
        """keys(text), and into `caps` {key: [mid-sentence, capitalised]}:
        a gloss word written with a capital inside its sentences every time
        is a name (Australia, Tom), which is never a translation however
        often Tatoeba's translators reach for it."""
        out = set()
        for i, (s, k) in enumerate(self.tokens(text)):
            out.add(k)
            if i > 0:
                c = caps.get(k)
                if c is None:
                    c = caps[k] = [0, 0]
                c[0] += 1
                if s[:1] != s[:1].lower():
                    c[1] += 1
        return out

    def add(self, text):
        self.n += 1
        df = self.df
        for k in self.keys(text):
            df[k] = df.get(k, 0) + 1
        self._stop = None

    def share(self, key):
        return self.df.get(key, 0) / float(self.n or 1)

    def noise(self):
        """The function words a sense line is padded with (to, a, the, one)."""
        if not hasattr(self, "_noise"):
            self._noise = frozenset(self.fold(w) for w in _EN_NOISE) if self.english else frozenset()
        return self._noise

    def closed(self):
        """Keys of the gloss language's closed-class words (pronouns, auxiliaries,
        prepositions, determiners, conjunctions): English's list, else stop()."""
        if not hasattr(self, "_closed"):
            got = set(self.stop())
            if self.english:
                got |= {self.fold(w) for w in _EN_CLOSED} | _EN_CLOSED
            self._closed = frozenset(got)
        return self._closed

    def set_function_words(self, words):
        """The gloss language's function words from a larger source (a0.8.4, E1): their keys stand for this
        corpus's commonest from now on."""
        self.wide = frozenset(k for k in (self.fold(w) for w in words) if k)
        self._stop = None
        self.__dict__.pop("_closed", None)

    def stop(self):
        """The commonest keys: the gloss language's function words.  Counted on a larger source where the builder
        gave one (set_function_words); else on this corpus, where it is large enough; else English's noise (the
        builder gives another gloss language its frequency list's or wordpack._GLUE's, function_words_wide)."""
        if self._stop is None and self.wide:
            self._stop = self.wide | (frozenset(self.fold(w) for w in _EN_NOISE) if self.english else frozenset())
        if self._stop is None and self.n < STOP_MIN_CORPUS:
            # a corpus this small cannot tell its function words from the rest
            self._stop = self.noise()
        if self._stop is None:
            top = sorted(self.df.items(), key=lambda kv: -kv[1])[:FUNCTION_WORDS]
            self._stop = frozenset(k for k, _n in top) | (
                frozenset(self.fold(w) for w in _EN_NOISE) if self.english else frozenset())
        return self._stop


class Translation:
    # `kind` (a0.8.5, the meanings brief): where the meaning comes from -- "gloss" (a short part of a dictionary line,
    # or a phrase of it), "head" (the head of a line's explanation, A), "synonym" (a word the synonym table adds to a
    # gloss), "corpus" (the sentences alone) or "table" (a translation table's word, a gloss made by the builder);
    # `spelled` the dictionary's own spelling of it, its bracket kept where the word has several lines (D)
    # `whole`: a dictionary meaning found anywhere in its sentences, not only at the word (a table's or a bridge's
    # words, where B does not hold: find's at_word)
    # `kind` "name" (B of the function-words brief): a gloss word the sentences write with a capital every time, which
    # a translation table ties to the word (جان "John"): a name, shown with its capital, its own unit
    # `small`: a small word of the gloss language a closed-class line names (در "in", و "and":
    # RULE_CLOSED_SMALL_WORDS), which the sorter's rule against the commonest words leaves alone
    __slots__ = ("trans", "shown", "n", "dict_sense", "variants", "k", "kind", "spelled", "whole", "small")

    def __init__(self, trans, dict_sense=-1, variants=(), kind=None, spelled=""):
        self.trans = trans
        self.shown = trans
        self.n = 0
        self.k = 0
        self.dict_sense = dict_sense
        self.variants = set(variants) | {trans}
        self.kind = kind or ("gloss" if dict_sense >= 0 else "corpus")
        self.spelled = spelled or ""
        self.whole = False
        self.small = False

    def __repr__(self):
        return "Translation(%r, n=%d, sense=%d)" % (self.trans, self.n, self.dict_sense)


def sense_words(text, gx, synonyms=None):
    """The keys a dictionary sense line names: its words without what is in
    brackets (a qualifier, not the meaning) and without function words,
    widened with the synonym table where one is given."""
    text = _PAREN.sub(" ", text or "")
    # only the closed class: `go` is among English's commonest words and is
    # still the whole of `andare`'s sense "to go"
    stop = gx.noise()
    out = []
    for _s, k in gx.tokens(text):
        if k in stop or len(k) < 2 or k.isdigit():
            continue
        if k not in out:
            out.append(k)
    wide = set(out)
    if synonyms:
        for k in out:
            for o in synonyms.get(k, ()):
                wide.add(o)
    return out, wide


# A DICTIONARY LINE NAMES ITS GLOSSES, NOT THE WORDS OF ITS EXPLANATION (a0.8.5, the meanings brief A).  Every word of
# a line was a key it "named", and one sentence that held one was enough: عده's "waiting period upon a woman after her
# marriage has ended" taught "woman", صاف's "Having small or invisible breasts" taught "small", شور's "one of the seven
# dastgahs" taught "seven" (177 translations of the owner's fa-en pack, 82 of them on one sentence).  A line is read
# part by part (commas, semicolons and slashes; brackets out).  A part of at most GLOSS_WORDS content words, or one of
# at most PHRASE_MAX with no word that opens an explanation, is a GLOSS: its words name the meaning, as before.  A
# longer part is an EXPLANATION: it names only its HEAD, the words before the first one that opens the rest (a closed
# word -- of, upon, who, which, for, or --, a participle, an -ing after the first word): "mat woven of rushes" names
# mat, "waiting period upon a woman ..." waiting period.  A part that opens with such a word ("Having small ...", "one
# of the seven ...", "not having eaten ...", "of or pertaining to ...") names nothing, and so does a head that is a
# verb's -ing ("taking off from fright") or a GENUS, the word a definition starts from ("a person who is guilty of a
# major crime", "the act of tuning", "name of a fruit", "place reserved for ...").  The synonym table widens a gloss,
# never an explanation's head.  Chosen by reading the 177 and a sample of the gloss-led ones (hand-over).  Every
# dictionary Parseh fetches writes its senses in English: the rule is English's; another gloss language's lines are
# read as before (the translation tables name its words).
RULE_EXPLANATION_HEAD = True
# B (see find): a meaning the dictionary names counts, and sorts a sentence, only where the alignment puts it at the word
RULE_MEANING_AT_WORD = True
GLOSS_WORDS = 2
HEAD_WORDS = 3
# A FUNCTION WORD'S OWN MEANING (a0.8.5; the owner, 2026-12-18): a part
# that is only small words of the gloss language ("in", "and", "except for") names them where the line is a
# closed-class entry's (a preposition, a conjunction, a pronoun...: `closed`), so Persian در earns "in" from "at, in,
# inside, within", و "and".  A content entry's line never does: a content word is never taught "the" or "of" (a0.8.4).
# At most CLOSED_SMALL_WORDS words: "in front of" is one gloss, "as well as" another
RULE_CLOSED_SMALL_WORDS = True
CLOSED_SMALL_WORDS = 3
# A NAME IS A NAME (B): a translation the tables confirm that the sentences write with a capital (NAME_CAPS of the times
# it stands inside a sentence) is a name -- جان "John" -- shown with its capital and never one unit with a meaning
RULE_NAME_APART = True
NAME_CAPS = 0.8
# THE GLOSS AFTER THE COLON (B): Wiktionary writes a function word's lines as an explanation, a colon and the gloss
# ("connecting two clauses: and"); its explanation names nothing (و was taught "two" and "numbers" by it), the part
# after the colon is the line.  A line that ends at its colon introduces the lines after it and names nothing.  Only
# where the explanation has two words at least and the gloss is short (PHRASE_MAX): "ratio: proportion" is no such line
RULE_COLON_GLOSS = True
# (a line ending at its colon whose first part has at most this many words is a gloss heading the lines under it)
COLON_HEAD_WORDS = 3
# A GLOSS WITH ITS EXPLANATION AFTER A COLON names by the gloss (a0.8.11): हम "we: first-person plural personal pronoun,
# plural of मैं" was taught as "plural of मैं".  Only words alone before the colon ("through, via:"), and only where what
# follows opens as an explanation does ("marks purpose: for, to" has its gloss after the colon); and a heading in the
# word's own writing (Japanese kana's "霊媒: A spiritualist or medium") is no gloss, what follows is
RULE_HEAD_EXPLAINED = True
_LATIN = re.compile(r"[A-Za-z]")
_HEAD_WRITING = re.compile(r"^\s*(?P<hd>[^:;()]+?)\s*:\s*(?P<gl>\S.*)$")
_HEAD_EXPLAINED = re.compile(r"^\s*(?P<hd>(?:(?:to|an?|the)\s+)?[^\s:;,()\"“]+(?:,\s*(?:(?:to|an?|the)\s+)?[^\s:;,()\"“]+)*)\s*:\s+"
                             r"(?P<gl>(?:an?|the|any|one who|someone|something|used|followed|being|denoting|"
                             r"(?:first|second|third|general)[- ]\S+)\s+\S.*)$", re.I)
_COLON_LINE = re.compile(r"^\s*(?P<ex>[^:()]*?\S\s+\S[^:()]*?)\s*:\s*(?P<gl>[^:]*?)\s*\.?\s*$")
_EN_GENUS = frozenset((
    "person people someone somebody something thing things one act action activity state quality condition kind "
    "type sort variety form part piece portion place area region way manner method means name term word instance "
    "case example process result object item member group set amount degree level use fact matter time man woman "
    "child animal plant substance material device tool structure unit system feeling sensation situation event "
    "practice art science study field branch period").split())
_EN_OPENERS = frozenset(("where", "when", "whereby", "wherein", "until", "since", "within", "without", "like", "such",
                         "not", "having", "being", "relating", "pertaining", "resembling", "used", "made", "e", "g",
                         "eg", "ie", "etc", "i.e.", "e.g.", "esp", "especially", "usually", "often", "also", "said",
                         "denoting", "expressing", "indicating", "marking", "describing", "referring"))
_LEAD_SKIP = frozenset(("a", "an", "the"))


def _parts(text):
    """The parts of a sense line as written, split at commas, semicolons and slashes outside brackets, each with
    its brackets: "number (of people), figure" -> ["number (of people)", "figure"]."""
    out, depth, cur = [], 0, []
    for ch in text or "":
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if depth == 0 and (ch in ",;" or (ch == "/" and cur and cur[-1].isspace())):
            out.append("".join(cur).strip())
            cur = []
            continue
        cur.append(ch)
    out.append("".join(cur).strip())
    return [p for p in out if p]


def _opener(word, i):
    """Does an English word at place `i` of a part open an explanation (end its head)?"""
    w = word.lower().replace("’", "'")
    if w in _EN_CLOSED or w in _EN_NOISE or w in _PLACEHOLDER or w in _EN_OPENERS:
        return True
    if len(w) > 4 and w.endswith("ly") and w not in ("family", "belly", "jelly", "bully", "lily", "rally", "ally"):
        return True                         # an adverb: "notably breaking the law", "especially of a horse"
    if i > 0 and (w in _EN_PARTICIPLES or (len(w) > 4 and w.endswith("ed")) or (len(w) > 5 and w.endswith("ing"))):
        return True
    return False


def read_part(part, gx, closed=False):
    """One part of a sense line, read (A): ("gloss", [(key, as written)]) for a gloss, every content word; ("head",
    [(key, as written)]) for an explanation's head, one entry, a phrase's keys joined by spaces; ("none", []) for
    an explanation that names nothing.  Outside English every part is a gloss (as before).  `closed`: the line is a
    closed-class entry's, whose part of small words alone names them (RULE_CLOSED_SMALL_WORDS)."""
    bare = _PAREN.sub(" ", part or "")
    toks = gx.tokens(bare)
    noise = gx.noise()
    content = [(k, s) for s, k in toks if k not in noise and k not in _PLACEHOLDER and len(k) >= 2
               and not k.isdigit()]
    if closed and RULE_CLOSED_SMALL_WORDS and not content and toks and len(toks) <= CLOSED_SMALL_WORDS:
        # a function word's gloss of small words: "in", "and", "in front of" (one phrase, its keys joined)
        small = [(k, s) for s, k in toks if k and k not in _PLACEHOLDER and not k.isdigit()]
        if len(small) == 1:
            return "small", small
        if small:
            return "small", [(" ".join(k for k, _s in small), " ".join(s for _k, s in small))]
    if not RULE_EXPLANATION_HEAD or not gx.english or len(content) <= GLOSS_WORDS:
        return "gloss", content
    i = 0
    while i < len(toks) and toks[i][0].lower() in _LEAD_SKIP:
        i += 1
    if i < len(toks) and toks[i][0].lower() == "to":
        i += 1                              # a verb's infinitive: "to go", "to be pleasing to"
        if i + 1 < len(toks) and toks[i][0].lower() == "be":
            i += 1
    rest = toks[i:]
    if not rest:
        return "gloss", content
    last = max((j for j, (_s, k) in enumerate(rest) if k not in noise), default=0)
    # (a function word at the end opens nothing: "in front of", "pleasing to")
    opens = [j for j, (s, _k) in enumerate(rest) if 0 < j < last and _opener(s, j)]
    first = rest[0][0]
    if _opener(first, 0):
        return "none", []                   # "Having small ...", "one of the seven ...", "of or pertaining to ..."
    if not opens and len(content) <= PHRASE_MAX:
        return "gloss", content
    head = rest[:opens[0]] if opens else rest
    if not head or len(head) > HEAD_WORDS:
        return "none", []
    if len(head) == 1 and len(head[0][0]) > 5 and head[0][0].lower().endswith("ing"):
        return "none", []                   # a verb's -ing leads: "taking off from fright"
    keys = [k for _s, k in head]
    genus = genus_keys(gx)
    if all(k in genus or k in gx.stop() for k in keys):
        return "none", []                   # "a person who ...", "the act of ...", "place reserved for ..."
    written = " ".join(s for s, _k in head)
    return "head", [(" ".join(keys), written)]


def _phrase_written(text, seq, gx):
    """A phrase of a sense line as the line writes it ("pocket money"), or its keys joined."""
    bare = _PAREN.sub(" ", text or "")
    toks = gx.tokens(bare)
    at = _phrase_at(toks, seq, gx.noise())
    return _span(bare, toks, at[0], at[1]) if at else " ".join(seq)


def genus_keys(gx):
    """The keys of the words a definition starts from (_EN_GENUS), folded as the index folds."""
    got = getattr(gx, "_genus", None)
    if got is None:
        got = frozenset(gx.fold(w) for w in _EN_GENUS) | _EN_GENUS if gx.english else frozenset()
        try:
            gx._genus = got
        except AttributeError:
            pass
    return got


def colon_gloss(text):
    """The line read for its names (B, RULE_COLON_GLOSS): "connecting two clauses: and" -> "and"; a line that ends at
    its colon -> ""; any other line as it is."""
    if not RULE_COLON_GLOSS or ":" not in (text or ""):
        return text
    if RULE_HEAD_EXPLAINED:
        m = _HEAD_WRITING.match(text)
        if m and not _LATIN.search(m.group("hd")) and _LATIN.search(m.group("gl")):
            return m.group("gl")
        m = _HEAD_EXPLAINED.match(text)
        if m and len(m.group("gl").split()) >= 3:
            return m.group("hd").strip()
    m = _COLON_LINE.match(text)
    if not m:
        return text
    gl = m.group("gl").strip()
    if len(gl.split()) > PHRASE_MAX:
        return text
    if not gl and len(m.group("ex").split(",")[0].split()) <= COLON_HEAD_WORDS:
        # a short gloss that heads the lines under it is the word's own: رفیق "a companion:", بلند شدن "to rise, in
        # particular:"; only an explanation ("expressing two elements to be taken together ...:") names nothing
        return m.group("ex")
    return gl


def line_names(text, gx, synonyms=None, several=False, closed=False):
    """What a sense line names (A): (names, wide, kinds, spelled).  `names` the keys in order (a head of two or three
    words one key, its words joined by spaces); `wide` those widened with the synonym table, only a gloss's; `kinds`
    {key: "gloss" | "head"}; `spelled` {key: the dictionary's spelling} -- a part that is the word alone written whole,
    its bracket kept where the word has `several` lines ("number (of people)"), else the word as the line writes it.
    `closed`: a closed-class entry's line, which may name the gloss language's small words (RULE_CLOSED_SMALL_WORDS)."""
    names, kinds, spelled = [], {}, {}
    wide = set()
    text = colon_gloss(text)
    alone = alone_word(text, gx)
    if alone and alone[0] in gx.noise():
        # A LINE THAT IS ONE WORD ALONE names it, though the index counts it noise (یک "one"); any other one-word
        # line is read as every line is (its bracket, its synonyms)
        k, s = alone
        return [k], {k}, {k: "gloss"}, {k: s}
    for i, part in enumerate(_parts(text)):
        kind, got = read_part(part, gx, closed)
        if kind == "none":
            continue
        if i and gx.english:
            part = re.sub(r"^\s*(?:or|and)\s+", "", part)      # the last of a list: "a means, method, or trick"
        if kind == "small":
            kind = "gloss"              # (find marks it: small_names)
        whole = re.sub(r"^(?:(?:a|an|the)\s+)?(?:to\s+)?", "", part.strip(), flags=re.I).strip(" .:")
        if not several:
            whole = _PAREN.sub(" ", whole)
            whole = " ".join(whole.split())
        only = len(got) == 1
        for k, s in got:
            if k in names:
                continue
            names.append(k)
            kinds[k] = kind
            spelled[k] = whole if (only and whole and kind == "gloss") else s
            if kind == "gloss":
                wide.add(k)
                if synonyms:
                    for o in synonyms.get(k, ()):
                        wide.add(o)
            else:
                wide.add(k)
    return names, wide, kinds, spelled


# A LINE THAT IS ONE WORD ALONE (the function-words brief, second round) is the dictionary's whole gloss: یک "one",
# چطور "how", Turkish değil "not (negates ...)".  It names that word though the gloss index counts it noise, and the
# meaning is kept as a function word's small word is (`small`), though the word is one of the gloss language's
# commonest: nothing in such a line can be a slip.  A line of more words names its common words as before
RULE_ALONE_WORD = True
# ... A VERB'S "TO" AND AN ARTICLE ASIDE (a0.8.11): "to go" is one word alone as "go" is, and so is the first of a list that opens with one
# ("to come, move closer"; "to know, be informed of").  go, come, know, say, want are among English's commonest words: left
# out, gitmek "to go" was taught as "lead", "deteriorate" and "pass away"; थोड़ा "some, a little" as "not the case"
RULE_ALONE_TO = True
# (never named alone: the English articles, prepositions and placeholders of the noise list; "one" is a numeral's gloss)
_ALONE_NEVER = _EN_NOISE - {"one"}


def alone_word(text, gx):
    """(key, spelling) where line `text` is one word alone (its brackets and a leading "to" aside), else None."""
    if not RULE_ALONE_WORD:
        return None
    bare = " ".join(_PAREN.sub(" ", text or "").split()).strip(" .;:,")
    if RULE_ALONE_TO and gx.english:
        m = re.match(r"(?:to|an?|the)\s+(?=\S)", bare)
        bare = bare[m.end():] if m else bare
    if not bare or any(ch in bare for ch in ",;:"):
        return None
    toks = [(w, k) for w, k in gx.tokens(bare) if k]
    if len(toks) != 1 or toks[0][1] in _PLACEHOLDER or toks[0][1].isdigit() or len(bare.split()) != 1:
        return None
    if bare.lower() in _ALONE_NEVER:
        return None                 # an article or a preposition alone is no content word's gloss (a0.8.4)
    return toks[0][1], bare


def alone_list(text, gx):
    """The keys of a line whose first part (to its first ";") lists one word alone at each comma -- هم's "also, too;
    either, neither" -- else (): with RULE_ALONE_WORD, the one of them the sentences say, where it is one of the gloss
    language's commonest, is the dictionary's whole gloss as one word alone is."""
    first = _PAREN.sub(" ", colon_gloss(text or "")).split(";")[0]
    parts = [p for p in first.split(",") if p.strip()]
    if len(parts) < 2:
        return ()
    got = [alone_word(p, gx) for p in parts]
    if RULE_ALONE_TO and gx.english and got[0] is not None and parts[0].strip()[:3] == "to ":
        return tuple(g[0] for g in got if g is not None)
    return () if any(g is None for g in got) else tuple(g[0] for g in got)


def small_names(text, gx):
    """The keys a closed-class line names that are the gloss language's small words (RULE_CLOSED_SMALL_WORDS): "in"
    of "at, in, inside, within", "o" of "o, od, oppure"."""
    out = set()
    for part in _parts(colon_gloss(text)):
        kind, got = read_part(part, gx, True)
        if kind == "small":
            out.update(k for k, _s in got)
    return out


def _families(keys):
    """For a gloss language with no stemmer: `chien` and `chiens`, `perro`
    and `perros` are one translation when one is the other plus a short
    ending.  -> {key: the shortest of its family}."""
    fam, buckets = {}, {}
    for k in sorted(keys, key=lambda x: (len(x), x)):
        if len(k) < 4:
            continue
        for r in buckets.get(k[:4], ()):
            if k.startswith(r[:max(4, len(r) - 1)]) and len(k) - len(r) <= 3:
                fam[k] = r
                break
        else:
            buckets.setdefault(k[:4], []).append(k)
    return fam


def find(dsts, gx, senses=None, synonyms=None, sample=(), explained=None, base_keys=None, aligned=None,
         confirmed=None, at_word=True, closed_lines=frozenset(), capital=None, unmarked=None):
    """The translations of one word: [Translation], strongest first.

    `dsts` are the gloss sides of its sentences; `sample` more of them, only
    counted (the sentences a pack keeps for a word are those of its own band,
    and a common word's are all alike -- `andare` kept only for "Tom went to
    Paris" -- so its translations are counted over a wider sample);
    `senses` the dictionary's sense lines as [(line, text)] where they are
    written in the gloss language (None otherwise); `synonyms` WordNet's
    table {stem: [stem]} where the gloss is English; `explained` {dst: keys}
    the gloss keys another word of that sentence's source side names in its
    own dictionary senses (EXPLAINED_SHARE); `base_keys` the keys of the word
    a compound is built on (chiamarla: chiamare's), never explained away;
    `aligned` {dst: (keys, phrases, written)}, the gloss words word alignment
    gives the word in that sentence (lib/wordalign.py); `confirmed` the gloss
    keys an English entry's translation table ties the word to (C10: dog for
    cane), kept on CONFIRMED_HITS sentences, with no lift asked and never
    explained away; `closed_lines` the lines that are a closed-class entry's, which may name the gloss
    language's small words (RULE_CLOSED_SMALL_WORDS); `capital(shown)` whether the gloss language writes a word
    with its capital (a name, B); `unmarked` the lines no dialect, region or age marks (None: all), the only ones
    whose one word alone is kept though common (RULE_ALONE_WORD).

    WITH AN ALIGNMENT, A SENTENCE COUNTS ONLY THE WORDS THAT ARE THIS WORD'S.
    The rest of its translation is the other words' (novello's sentences are
    about a beach; `beach` is spiaggia's), and a phrase the alignment keeps
    whole is one translation ("guinea pig").  A sentence the alignment says
    nothing about counts as before; of the wider sample, only its aligned
    sentences count once any of the word's own sentences is aligned.
    """
    caps = {}
    texts = list(dsts)
    seen = set(dsts)
    al = aligned or {}
    # the wider sample counts too; once the word's own sentences are aligned, only the
    # sample's aligned ones (an unaligned sentence would bring its neighbours' words back)
    any_al = any(d in al for d in dsts)
    texts += [d for d in sample if d not in seen and (d in al or not any_al)]
    # two views of each sentence: the whole translation, which confirms what the
    # dictionary names (it named it; a phrase the alignment cut, "fountain pen", is still
    # written there), and the words aligned to this word, which alone may propose a
    # translation the dictionary did not name
    full_docs, docs = [], []
    for d in texts:
        full = gx.keys_cased(d, caps)
        a = al.get(d)
        full_docs.append(full)
        docs.append(set(a[0]) | set(a[1]) if a else full)
    n = len(docs)
    # the senses' phrases, written as one key ("pocket money") in the sentences that hold them
    phr = {}
    # each line read once (A): its names, widened names, kinds and spellings
    several = len(senses or ()) > 1
    read = [(line, text) + line_names(text, gx, synonyms, several, closed=line in closed_lines)
            for line, text in (senses or ())]
    if senses:
        noise = gx.noise()
        for _line, text, names, _w, _k, _s in read:
            for seq in phrases(text, gx):
                phr[" ".join(seq)] = seq
            for k in names:
                if " " in k:
                    phr.setdefault(k, k.split(" "))      # an explanation's head of two or three words
        if phr:
            for i, d in enumerate(texts):
                toks = None
                for pk, seq in phr.items():
                    if all(k in full_docs[i] for k in seq):
                        toks = toks if toks is not None else gx.tokens(d)
                        if _phrase_at(toks, seq, noise):
                            full_docs[i].add(pk)
                            if any(k in docs[i] for k in seq):
                                docs[i].add(pk)
    fam = {}
    if not gx.english:
        fam = _families({k for d in docs for k in d})
        if fam:
            docs = [d | {fam[k] for k in d if k in fam} for d in docs]
            full_docs = [d | {fam[k] for k in d if k in fam} for d in full_docs]
    members = {}
    for k, r in fam.items():
        members.setdefault(r, set()).add(k)
    count = {}
    for d in docs:
        for k in d:
            count[k] = count.get(k, 0) + 1
    count_full = {}
    for d in full_docs:
        for k in d:
            count_full[k] = count_full.get(k, 0) + 1
    # A DICTIONARY MEANING IS FOUND AT THE WORD'S PLACE (a0.8.5, the meanings brief B): in a sentence the alignment
    # speaks of, only the words it gives this word count for a meaning the dictionary names, and a phrase of the line
    # written whole ("fountain pen", which the alignment may cut); elsewhere in the translation they are another
    # word's (عده's "number" was شماره's, in "Number One").  A sentence it says nothing of counts whole, as before.
    # B holds where the senses are lines of the gloss language's own dictionary (`at_word`: fa-en, tr-en); a
    # translation table's or a bridge's words (en-it, fa-it) are found anywhere, as before: read on en-it, B there left
    # out three right meanings for each wrong one (focaccia, notevole, polvere da sparo)
    if RULE_MEANING_AT_WORD and al and at_word:
        dict_docs = [docs[i] | {pk for pk in phr if pk in full_docs[i]} if texts[i] in al else full_docs[i]
                     for i in range(len(texts))]
        count_dict = {}
        for d in dict_docs:
            for k in d:
                count_dict[k] = count_dict.get(k, 0) + 1
    else:
        dict_docs, count_dict = full_docs, count_full
    stop = gx.stop()
    common = common_keys(gx)
    # A TABLE'S SMALL WORD IS FOUND AT THE WORD'S PLACE (a0.8.5, the function-words brief, round three): where the
    # lines are a translation table's (en-it, fa-it) a content word is found anywhere, as above, but the gloss
    # language's small and common words are in nearly every sentence (Italian a, in, di, con, fare): counted anywhere
    # they taught on "a, con, di" and have "fare".  They count only where the alignment puts them.
    small_docs = None
    if RULE_TABLE_SMALL_AT_WORD and al and dict_docs is full_docs and any(t in al for t in texts):
        small_docs = [docs[i] if texts[i] in al else set() for i in range(len(texts))]
        small_count = {}
        for d in small_docs:
            for k in d:
                small_count[k] = small_count.get(k, 0) + 1
        small_keys = stop | common | gx.noise()

    def dict_hits(k):
        if small_docs is not None and k in small_keys:
            return small_count.get(k, 0)
        return count_dict.get(k, 0)
    closed = gx.closed() if al else frozenset()
    demonstrative = {gx.fold(x) for x in _DEMONSTRATIVE} | _DEMONSTRATIVE if al else frozenset()
    out = []

    # THE DICTIONARY NAMES THE SENSES.  Each sense's translation is the word
    # of it the sentences use most; senses that come out the same are one.
    by_trans = {}
    if senses:
        for line, text, names, wide, kinds, spelled in read:
            # A FUNCTION WORD NAMES A SENSE ONLY WHEN IT IS A GLOSS OF ITS OWN.  "to be pleasing to" is
            # piacere's sense of pleasing, not of "be", which every sentence holds; "pleased to meet you"
            # is not "you"; and a stem can fall on one ("the third note, mi" stems to "not", and mi was
            # taught as "not").  "that, those" for quello and "to be" for essere keep theirs: there the
            # function word is the whole gloss.
            drop = set()
            for part in re.split(r"[,;]", _PAREN.sub(" ", colon_gloss(text or ""))):
                keys = sense_words(part, gx)[0]
                if any(k not in stop for k in keys):
                    drop |= {k for k in keys if k in stop}
            if drop:
                names = [k for k in names if k not in drop]
                wide = set(wide) - drop
            best, hits = None, 0
            for k in names:
                if dict_hits(k) > hits:
                    best, hits = k, dict_hits(k)
            kind = kinds.get(best, "gloss") if best is not None else None
            said = spelled.get(best, "") if best is not None else ""
            # a phrase of the line that holds the best word, written in at least half of
            # the sentences that hold it, is the translation: "bad luck", not `luck`
            if best is not None and " " not in best:
                ph = [(count_dict.get(" ".join(seq), 0), " ".join(seq)) for seq in phrases(text, gx)
                      if best in seq and (" ".join(seq)) not in drop]
                ph = [x for x in ph if x[0] >= max(1, PHRASE_SHARE * hits)]
                if ph:
                    hits, best = max(ph)
                    wide = {best}
                    kind, said = "gloss", _phrase_written(text, best.split(" "), gx)
            if best is None:
                # a synonym the sentences use still confirms the sense (a gloss's only: A)
                for k in sorted(wide - set(names)):
                    if count_dict.get(k, 0) > hits:
                        best, hits = k, count_dict[k]
                        kind, said = "synonym", ""
            if best is None:
                continue
            t = by_trans.get(best)
            if t is None:
                t = by_trans[best] = Translation(best, line, wide, kind=kind, spelled=said)
                t.whole = dict_docs is full_docs and bool(al)
                out.append(t)
            else:
                t.variants |= wide
            if (alone_word(colon_gloss(text or ""), gx) or ("",))[0] == best and (
                    best in gx.noise() or best in common) and (unmarked is None or line in unmarked):
                # (only where the word would be dropped as noise or common: "one", "how"; a content word's
                # one-word line, "hour", is an ordinary meaning)
                t.small = True
            lst = alone_list(text, gx) if (unmarked is None or line in unmarked) else ()
            if best in lst and (best in gx.noise() or best in common):
                t.small = True          # هم "also, too": a list of words alone, the one taken common, as one word alone
            if line in closed_lines:
                # a closed-class line's word is the function word's own, whatever the gloss index counts small: en-it
                # but's "ma" is in no Italian list, and the preposition's page left but out (round three)
                t.small = True

    # the word's own dictionary words are never explained away by another word's
    own_keys = set()
    if explained:
        docs_of = dict(zip(texts, docs))
        for _line, _text, _n, wide, _k, _s in read:
            own_keys |= wide
        own_keys |= set(base_keys or ())

    # THE CORPUS NAMES THE REST, for every pair: over-represented words.
    need = max(MIN_HITS, int(math.ceil((EXTRA_SHARE if out else MIN_SHARE) * n)))
    cands = []
    sure = confirmed or frozenset()
    for k, c in count.items():
        if k in sure and c >= CONFIRMED_HITS and k not in stop and len(k) >= 2 \
                and not any(k in t.variants for t in out):
            # WIKTIONARY NAMES IT TOO: a word of few sentences keeps a translation two of them
            # write, where the corpus alone asks three and a share of them
            cands.append(Translation(k, variants=members.get(k, ())))
            cands[-1].k = c
            cs = caps.get(k)
            if RULE_NAME_APART and cs and cs[0] >= 1 and cs[1] >= NAME_CAPS * cs[0]:
                # a name (B): written as the sentences write it, never joined to a meaning (units) -- where the gloss
                # language's dictionary, asked (`capital`), has it with its capital: "the Tablet of ...", "the
                # Killer" are common nouns written as titles (لوح, آدمکش), John and India are names
                shown = next((w for d in texts for w, x in gx.tokens(d)[1:] if x == k
                              and w[:1] != w[:1].lower()), k)
                if capital is None or capital(shown) is not False:
                    cands[-1].kind = "name"
                    cands[-1].shown = shown
            continue
        if c < need or k in stop or len(k) < 2 or k.isdigit():
            continue
        if " " in k:
            # a phrase the alignment kept whole: a translation where it recurs and is not
            # only one of the dictionary's own phrases (those were named above)
            if not al or c < max(2, need) or k in phr or any(k in t.variants for t in out):
                continue
            parts = k.split(" ")
            if all(p in stop for p in parts):
                continue
            p = min(gx.share(x) for x in parts)
            if p > 0 and (c / float(n)) / p < MIN_LIFT:
                continue
            t = Translation(k)
            t.k = c
            cands.append(t)
            continue
        if al and k in closed and k not in demonstrative:
            continue                    # aligned to a pronoun or an auxiliary: "wouldn't" is not vinto
        cs = caps.get(k)
        if cs and cs[0] >= 2 and cs[1] >= 0.8 * cs[0]:
            continue
        if k in fam:
            continue                    # counted under the family's shortest
        p = gx.share(k) + sum(gx.share(m) for m in members.get(k, ()))
        if p <= 0 or (c / float(n)) / p < MIN_LIFT:
            continue
        if any(k in t.variants for t in out):
            continue
        if explained and k not in own_keys:
            have = [d for d in dsts if k in docs_of[d]]
            if have and sum(1 for d in have if k in explained.get(d, ())) >= EXPLAINED_SHARE * len(have):
                continue
        cands.append(Translation(k, variants=members.get(k, ())))
        cands[-1].k = c
    # a phrase that holds most of its word's sentences takes the word in: "remote control"
    # and "the remote" are one translation of telecomando, and `guinea` is no sense of cavia
    for ph in [t for t in cands if " " in t.trans]:
        for t in list(cands):
            if t is not ph and " " not in t.trans and t.trans in ph.trans.split(" ") \
                    and ph.k >= PHRASE_SHARE * t.k:
                cands.remove(t)
                ph.variants.add(t.trans)
    cands.sort(key=lambda t: (-t.k, t.trans))
    for t in cands:
        mine = [d for d in docs if t.variants & d]
        if not mine:
            continue
        stronger = [o for o in out if o.k >= t.k or o.dict_sense >= 0]
        shared = sum(1 for d in mine if any(o.variants & d for o in stronger))
        if stronger and shared >= COLLOCATE_SHARE * len(mine) and t.trans not in sure:
            continue
        out.append(t)
    for t in out:
        on = dict_docs if t.dict_sense >= 0 else docs
        if small_docs is not None and t.dict_sense >= 0 and t.trans in small_keys:
            on = small_docs
        t.k = sum(1 for d in on if t.variants & d)
    out = [t for t in out if t.k > 0]
    out.sort(key=lambda t: (-t.k, t.dict_sense if t.dict_sense >= 0 else 1 << 30, t.trans))
    return out[:MAX_TRANSLATIONS]


# AN AUXILIARY NAMES NO MEANING (a0.8.1, workstream 3).  English writes "I AM going", "it WAS opened", "I HAVE
# eaten": there `am`, `was` and `have` only help the verb after them and say nothing of what the word of the
# other language means.  Taken for a meaning they taught Persian داشتن (the progressive's helper: "دارم
# می‌روم", "I am going") and شدن ("از هم باز شد", "they are separated") as "be".  So a translation that is one
# of these, standing only as a helper in the sentence, is not found there; the same test reads the sentence of
# a pack whose LEARNED language is English (en-it's *have* in "I have eaten" is no "avere").  Only English is
# described: it glosses nearly every pack, and a gloss language with no table here is read as before.
_EN_AUX_BE = frozenset("be is am are was were been being 's 're 'm".split())
_EN_AUX_HAVE = frozenset("have has had having 've".split())
_EN_AUX_DO = frozenset("do does did".split())
# what may stand between a helper and its verb ("is not going", "have already eaten", "are all gone")
_EN_AUX_GAP = frozenset("not n't never always also just still already really often ever only all both "
                        "even yet soon then now".split())
_EN_SUBJECT = frozenset("i you he she it we they".split())
# the past participles English does not write with -ed (the commonest irregular verbs')
_EN_PARTICIPLES = frozenset((
    "been done gone seen given taken made born known written broken spoken told found left kept held brought "
    "bought thought built sent spent lost paid said put set cut hit shut let read run come become begun sung "
    "drunk swum eaten fallen forgotten gotten got hidden ridden risen shaken stolen chosen frozen driven worn "
    "torn thrown grown drawn flown shown blown sold taught caught fought sought felt meant met slept won "
    "understood stood heard hung led fed fled bent lent dealt dug struck stuck sat spun hurt quit beaten "
    "bitten forbidden forgiven mistaken woken sworn laid lain sunk shrunk swept wept woven burnt learnt").split())
# words in -ing and -ed that are no verb form ("there is nothing", "it is a wedding", "he is hundred")
_EN_NOT_VERB = frozenset(("nothing something anything everything morning evening ceiling building wedding "
                          "meeting during king ring spring string thing sing bring wing sibling darling "
                          "pudding shilling ending feeling indeed hundred bed red need seed speed").split())


def _en_verb_after(words, i, have=False):
    """Is the verb form after `i` (words between allowed) one the word at `i` helps?"""
    j = i + 1
    while j < len(words) and words[j] in _EN_AUX_GAP:
        j += 1
    if j >= len(words):
        return False
    nxt = words[j]
    if nxt in ("been", "being"):
        return True                 # "has been", "is being": a helper of a helper
    if nxt in _EN_NOT_VERB:
        return False
    if nxt in _EN_PARTICIPLES or (len(nxt) > 4 and nxt.endswith("ed")):
        return True                 # "was opened", "have eaten", "are separated"
    if not have and len(nxt) > 4 and nxt.endswith("ing"):
        return True                 # "am going", "was running"
    return not have and nxt == "to" and j + 1 < len(words)     # "is to be done", "was to leave"


def en_helper(words, i):
    """True where the English word at `i` of `words` (lower case, in order, as _en_words cuts them) only
    helps a verb after it: be + -ing / participle / to, have + participle, do + not / a subject
    ("don't know", "did you see")."""
    w = words[i]
    if w in _EN_AUX_BE:
        return _en_verb_after(words, i)
    if w in _EN_AUX_HAVE:
        return _en_verb_after(words, i, have=True)
    if w in _EN_AUX_DO:
        return i + 1 < len(words) and (words[i + 1] in ("not", "n't") or words[i + 1] in _EN_SUBJECT)
    return False


def en_words(text):
    """The words of an English sentence, lower case, in order: "I'm" is i, 'm; "don't" is do, n't."""
    out = []
    for raw in re.findall(r"[A-Za-z]+(?:['’][A-Za-z]+)?", text or ""):
        low = raw.lower().replace("’", "'")
        if "'" not in low:
            out.append(low)
            continue
        head, tail = low.split("'", 1)
        if tail == "t" and head.endswith("n") and head not in ("can", "won", "shan"):
            out += [head[:-1], "n't"]
        elif tail == "t":
            out += [{"won": "will", "shan": "shall"}.get(head, head), "n't"]
        else:
            out += [head, "'" + tail]
    return out


_EN_CLITIC_KEY = {"'s": "be", "'re": "be", "'m": "be", "'ve": "have"}


def helper_keys(dst, gx):
    """The keys of a translation that stand in it ONLY as helpers of another verb: a translation with such
    a key is not found there.  Empty for a gloss language with no table (English alone has one)."""
    if not getattr(gx, "english", False) or not dst:
        return frozenset()
    words = en_words(dst)
    helper, other = set(), set()
    for i, w in enumerate(words):
        if w == "n't":
            continue
        k = _EN_CLITIC_KEY.get(w, "") if w.startswith("'") else gx.fold(w)
        if k:
            (helper if en_helper(words, i) else other).add(k)
    return frozenset(helper - other)


def assign(dst, translations, gx, aligned=None, negative=False):
    """(trans, hit) for one sentence: the first translation it holds and the
    gloss word as the sentence writes it (what the page highlights), or
    ('', '') for an unsorted sentence.  With `aligned` (keys, phrases,
    written) from word alignment, only what is aligned to the word counts:
    a sentence that holds `beach` because it is about spiaggia is not
    novello's `beach`; a translation a dictionary sense named is then still
    looked for in the whole sentence.  A translation standing in the sentence
    only as a helper of another verb (helper_keys) is not found there.  `negative`: the word is "do not" (shown_forms):
    the sentence's "don't" is its translation, there the helper of every other word, and a "do" without it is not."""
    own = next((t.trans for t in translations if t.trans in ("do", "do not")), "") if negative and gx.english else ""
    if own:
        at = _EN_DO_NOT.search(dst)
        if at:
            return own, at.group(0)
        translations = [t for t in translations if t.trans != "do"]
    helpers = helper_keys(dst, gx)
    if helpers:
        translations = [t for t in translations if t.trans not in helpers]
    if aligned:
        keys, phrases, written = aligned
        for t in translations:
            if " " in t.trans and t.trans in phrases:
                return t.trans, written.get(t.trans, t.trans)
        for t in translations:
            if t.trans in keys:
                return t.trans, written.get(t.trans, t.trans)
            for v in sorted(t.variants):
                if v in keys or v in phrases:
                    return t.trans, written.get(v, v)
        # what the dictionary named is still found anywhere in the sentence, as
        # before alignment: the aligner may have missed it, the dictionary did not.
        # B (a0.8.5): only a phrase of the line written whole ("fountain pen"); a single
        # word found elsewhere in the translation is another word's (شماره's "Number")
        translations = [t for t in translations if t.dict_sense >= 0
                        and (" " in t.trans or t.whole or not RULE_MEANING_AT_WORD)]
        if not translations:
            return "", ""
    toks = gx.tokens(dst)
    # a phrase first: a sentence that says "pocket money" is the phrase's, not `pocket`'s
    noise = gx.noise()
    for t in translations:
        if " " in t.trans:
            at = _phrase_at(toks, t.trans.split(" "), noise)
            if at:
                return t.trans, _span(dst, toks, at[0], at[1])
    for t in translations:
        if " " in t.trans:
            continue
        # the translation's own word before a synonym that stood for it, and the word
        # before a contraction of it: "that" is highlighted, not "me" its synonym table
        # brought in; "done", not "don't", for do
        own = [s for s, k in toks if k == t.trans]
        if own:
            whole = [s for s in own if "'" not in s and "’" not in s]
            return t.trans, (whole or own)[0]
        for surface, k in toks:
            if k in t.variants:
                return t.trans, surface
    return "", ""


_EN_DO_NOT = re.compile(r"\b(?:do not|don['\u2019]t)\b", re.I)
_EN_DO_NOT_HIT = frozenset(("don't", "do not", "doesn't", "didn't"))


def shown_forms(dsts_hits, translations, gx=None, negative=False):
    """Each translation's `shown`: the spelling its sentences use most,
    in lower case wherever the sentences ever write it so.  `negative`: the word is no verb and its dictionary says "do not"
    (Hindi मत): the "do" of its sentences is their "don't", and is shown so, never as the verb (a0.8.11)."""
    tally = {}
    for trans, hit in dsts_hits:
        if trans and hit:
            tally.setdefault(trans, {})
            tally[trans][hit] = tally[trans].get(hit, 0) + 1
    for t in translations:
        got = tally.get(t.trans)
        if not got:
            continue
        if gx is not None:
            if negative and gx.english and t.trans == "do" \
                    and all(h.lower().replace("\u2019", "'") in _EN_DO_NOT_HIT for h in got):
                t.shown = "don't"
                continue
            if gx.english and t.trans in _EN_BASE.values():
                t.shown = t.trans              # be, not "isn't"; go, not "went"
                continue
            # the translation's own word before a synonym that stood for it
            own = {h: c for h, c in got.items() if gx.fold(h) == t.trans}
            got = own or got
            # the word, not a contraction of it with another ("that", not "that's")
            whole = {h: c for h, c in got.items() if "'" not in h and "’" not in h}
            got = whole or got
        lower = {}
        for h, c in got.items():
            lower[h.lower()] = lower.get(h.lower(), 0) + c
        # A DICTIONARY LINE'S TRANSLATION IS SHOWN AS ITS OWN WORD (fixes.md 7 `gloss-first`): a word on its own was
        # given the inflection its sentences use most -- "snored", "dogs" -- for a word whose dictionary says "to
        # snore", "dog".  Among the spellings of the translation's own word (folded to it) the shortest is the one
        # with no ending; a meaning only the sentences gave keeps its commonest spelling.
        own_word = RULE_SHOWN_OWN_WORD and t.dict_sense >= 0 and gx is not None
        if own_word:
            mine = {h: c for h, c in lower.items() if gx.fold(h) == t.trans}
            if mine:
                lower = mine
        # (a joiner is no ending: Persian's می‌خواهم and میخواهم are one length, and the commoner is shown)
        best = sorted(lower.items(), key=lambda kv: ((len(kv[0].replace("\u200c", "").replace("\u200d", "")),
                                                      -kv[1], kv[0]) if own_word
                                                     else (-kv[1], len(kv[0]), kv[0])))[0][0]
        if best not in got:
            # never written in lower case: a capital that is not the start of
            # a sentence (English `I`, German nouns) is kept as written
            written = sorted((h for h in got if h.lower() == best), key=lambda h: (-got[h], h))[0]
            # D (a0.8.5): a meaning only the sentences name is lower case in English unless it is "I": its one
            # sentence wrote "Number One" (a name is never such a meaning: wordsense.find leaves names out)
            if not (RULE_SHOWN_DICTIONARY and gx is not None and gx.english and t.dict_sense < 0
                    and best != "i" and t.kind != "name"):
                best = written
        t.shown = best


# ONE SENTENCE IS WEAK (a0.8.5, the meanings brief C).  A meaning that is not the word's first and rests on one sentence
# is kept only when it is a gloss of the dictionary itself (A: not an explanation's head, not a synonym, not the
# sentences' alone) and the alignment puts it at the word in that sentence (B).  Otherwise the sentence is unsorted:
# it reviews the word and never introduces it, and the meaning is not listed.
RULE_ONE_SENTENCE = True


def at_word(t, aligned):
    """Is translation `t` among the words the alignment gives the word in a sentence (`aligned`: (keys, phrases,
    written) or None)?"""
    if not aligned:
        return False
    keys, phrases_, _w = aligned
    return t.trans in keys or t.trans in phrases_ or any(v in keys or v in phrases_ for v in t.variants)


def one_sentence(cands, translations, aligned_of, first=None, lost=None):
    """The one-sentence rule (C) on a word's sorted sentences -> the translations kept.  `aligned_of(s)` the
    alignment of sentence `s` (or None); `first` the word's first translation (never touched); each sentence
    of a dropped meaning is unsorted in place, `lost()` told once a meaning."""
    if not RULE_ONE_SENTENCE:
        return translations
    first = first if first is not None else (translations[0] if translations else None)
    keep = []
    for t in translations:
        mine = [x for x in cands if x.get("trans") == t.trans]
        if t is first or len(mine) != 1:
            keep.append(t)
            continue
        al = aligned_of(mine[0])
        # B's "kept as today": a sentence the alignment says nothing about counts as found at the word (most of a big
        # pair's sentences are never aligned: en-it aligns 83,288 of 726,946)
        if t.dict_sense >= 0 and t.kind == "gloss" and (not al or t.whole or at_word(t, al)):
            keep.append(t)
            continue
        mine[0]["trans"], mine[0]["hit"], mine[0]["was"] = "", "", t.trans
        t.n = 0
        if lost:
            lost()
    return keep


# A STRAY SMALL WORD IS NO MEANING (the function-words brief, second round): a function word's small word (`small`)
# that is not its first meaning, held by fewer than RARE_SMALL_N sentences where the first holds RARE_SMALL_RATIO
# times as many among the word's drawn sentences (about thirty): و "by" (2, the oath's line) beside "and" (27; 3,042
# in the pack), ما "me" (1) beside "we" (23).  Its sentences are unsorted (they review the word).  A content meaning
# is the one-sentence rule's, not this one's
RULE_TABLE_SMALL_AT_WORD = True     # a table's small word counts only at the word's place (find)
RULE_RARE_SMALL = True
RARE_SMALL_N = 3
RARE_SMALL_RATIO = 10


def rare_small(cands, translations):
    """The rare-small-word rule on a word's sorted sentences -> the translations kept (see RULE_RARE_SMALL)."""
    if not RULE_RARE_SMALL or not translations:
        return translations
    # a small meaning no sentence is left under is not taught (en-it at "in 0")
    said = [t for t in translations if not (t.small and t.n <= 0)]
    if said and len(said) < len(translations):
        translations = said
    first = translations[0]
    keep = []
    for t in translations:
        if t is first or not t.small or t.n >= RARE_SMALL_N or t.n * RARE_SMALL_RATIO > first.n:
            keep.append(t)
            continue
        for s in cands:
            if s.get("trans") == t.trans:
                s["trans"], s["hit"], s["was"] = "", "", t.trans
        t.n = 0
    return keep


def dictionary_spelling(translations, several=True):
    """D: a meaning the dictionary names is shown as the dictionary writes it ("number (of people)", never "Number",
    the bracket only where the word has `several` lines)."""
    if not RULE_SHOWN_DICTIONARY:
        return
    for t in translations:
        if t.dict_sense >= 0 and t.spelled and t.kind in ("gloss", "head") and (t.trans, t.shown) != ("do", "don't"):
            # (a negative word's "don't", shown_forms, is its "do not": the line's own "do" is the verb's)
            t.shown = t.spelled if several else " ".join(_PAREN.sub(" ", t.spelled).split()) or t.shown


# REVIEWED APART BY HOW FAR THE MEANINGS ARE (a0.8.5, the meanings brief E).  Two meanings are one unit when they are
# near, two when they are far, whatever their counts of sentences:
#   - from two entries of the dictionary (words written alike, بارون "baron" and "rain"): apart;
#   - from one line: together;
#   - from two lines of one entry: together where the lists say they are near -- a word one line names (its brackets
#     included, the commonest and definitions' words aside) is on the other, one is a synonym of the other (WordNet's
#     table, where installed), the gloss language's own dictionary names one in the other's first lines (summit:
#     "The highest point of a mountain; peak"), or one is the other plus an ending (oppression, oppressing); where the
#     lists are silent, the sentence model, where it is installed, compares the two lines (NEAR_SCORE); else apart
#     (دنده "rib" and "gear");
#   - a meaning only the sentences name goes with the nearest of the dictionary's by the same lists and the model,
#     else it is its own.
RULE_UNITS_BY_DISTANCE = True
NEAR_SCORE = 0.72           # the model's cosine of two lines above which they are one meaning (chosen by reading)
SPLIT_SENTENCES = 1         # good sentences each unit needs for a split by distance (the brief: one)
# a unit of meanings only the sentences name (none near a dictionary meaning) is apart only on this many good
# sentences, as every split was before: the sentences are all the evidence it has (fa-it: dell'acqua and acqua,
# "fan" and "morire" for جانی were units of one sentence each)
CORPUS_SPLIT_SENTENCES = 3
GLOSS_LINES = 4             # the gloss dictionary's first lines read for a word (near by the gloss dictionary)
FAMILY = 5                  # letters two words share at the start to be one word with another ending


_ELIDED = re.compile(r"^[^\W\d_]{1,5}['’]", re.U)


def _family(a, b):
    """Are two gloss words one word, an ending or an elided article apart (oppression and oppressing, acqua and
    l'acqua, dell'incidente and incidente)?"""
    a, b = _ELIDED.sub("", a), _ELIDED.sub("", b)
    if a == b:
        return True
    if len(a) > len(b):
        a, b = b, a
    if len(a) == len(b) >= 4 and a[:-1] == b[:-1]:
        return True                     # an ending of one letter: seme, semi; negozio, negozia
    if len(a) >= 4 and b.startswith(a[:max(4, len(a) - 1)]) and len(b) - len(a) <= 3:
        return True
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n >= FAMILY and n >= 0.6 * len(a)


class Meaning:
    """A meaning as the grouping sees it: its translation, its entry and line (None for the sentences'), the keys its
    line names (brackets included), the line's text and the meaning as a word of the gloss language."""
    __slots__ = ("trans", "entry", "line", "keys", "text", "word", "name", "pos")

    def __init__(self, trans, entry=None, line=None, keys=(), text="", word="", name=False, pos=""):
        self.trans, self.entry, self.line, self.keys, self.text = trans, entry, line, frozenset(keys), text
        self.word = word or trans
        self.name = name                # a name (RULE_NAME_APART): never joined
        self.pos = pos or ""            # the part of speech of its entry ('' for a meaning only the sentences name)


def line_keys(text, gx):
    """Every content key of a line, its brackets' words too, the commonest and definitions' words aside."""
    stop = gx.stop() | gx.noise() | genus_keys(gx)
    raw = (text or "").replace("(", " ").replace(")", " ").replace("[", " ").replace("]", " ")
    return {k for _s, k in gx.tokens(raw) if k not in stop and len(k) >= 3 and not k.isdigit()}


def near(a, b, synonyms=None, gloss_lines=None, score=None):
    """Are meanings `a` and `b` (Meaning) one meaning to a learner?  -> (bool, why).  `gloss_lines(word)` the keys
    of a gloss word's first lines in the gloss language's own dictionary; `score(text_a, text_b)` the sentence
    model's cosine, or None."""
    ta, tb = set(a.trans.split(" ")), set(b.trans.split(" "))
    if any(_family(x, y) for x in ta for y in tb):
        # before the entries: English Wiktionary has an entry per part of speech (shop's noun negozio, its verb
        # "andare per negozi"), and two forms of one gloss word are one meaning to a learner
        return True, "family"
    if a.entry is not None and b.entry is not None and a.entry != b.entry:
        return False, "entries"
    if a.entry is not None and a.entry == b.entry and a.line == b.line:
        return True, "line"
    ka = set(a.keys) | set(a.trans.split(" "))
    kb = set(b.keys) | set(b.trans.split(" "))
    if a.entry is not None and b.entry is not None and ka & kb:
        return True, "shared"
    if (a.entry is None or b.entry is None) and (ta & kb or tb & ka):
        return True, "shared"
    if synonyms:
        for x in ta | (ka if a.entry is not None else set()):
            got = synonyms.get(x) or ()
            if any(y in got for y in tb | (kb if b.entry is not None else set())):
                return True, "synonym"
    if gloss_lines:
        for x, other in ((a.word, tb), (b.word, ta)):
            ks = gloss_lines(x)
            if ks and any(y in ks or any(_family(y, k) for k in ks) for y in other):
                return True, "gloss dictionary"
    if score is not None and a.text and b.text:
        got = score(a.text, b.text)
        if got is not None:
            return got >= NEAR_SCORE, "model %.3f" % got
    return False, "far"


# a0.8.5, the seven points 4: a unit never holds meanings of two parts of speech
RULE_UNIT_ONE_POS = True
# the dictionary's labels that are one part of speech to a learner (a proper noun's page is a name's, never joined)
_POS_KINDS = {"proper noun": "noun", "propn": "noun", "n": "noun", "v": "verb", "adjective": "adj", "adverb": "adv",
              "preposition": "prep", "postposition": "prep", "postp": "prep", "pronoun": "pron", "determiner": "det",
              "article": "det", "numeral": "num", "conjunction": "conj", "particle": "particle"}


def _pos_kind(pos):
    p = (pos or "").strip().lower()
    return _POS_KINDS.get(p, p)


def units(meanings, synonyms=None, gloss_lines=None, score=None, why=None):
    """The units of a word's meanings (E): {trans: the leading trans of its unit}, in `meanings`' order (its first
    leads).  `why` {(a, b): reason} is filled for the pairs compared."""
    lead = {m.trans: m.trans for m in meanings}

    def root(t):
        while lead[t] != t:
            t = lead[t]
        return t

    names = {m.trans for m in meanings if m.name and RULE_NAME_APART}
    # a0.8.5, the seven points 4 (the owner: "the cases where it acts as a noun should be studied with a different
    # progression than the cases where it acts as a verb"): the parts of speech each unit holds, and no join of two
    # units of different ones (RULE_UNIT_ONE_POS): shop the noun and shop the verb, which the "family" rule joined
    kinds = {m.trans: ({_pos_kind(m.pos)} if m.pos and RULE_UNIT_ONE_POS else set()) for m in meanings}

    def join(x, y):
        if x in names or y in names:
            return False                # a name is its own unit (B)
        rx, ry = root(x), root(y)
        if rx == ry:
            return True
        if kinds[rx] and kinds[ry] and kinds[rx] != kinds[ry]:
            if why is not None:
                why[(x, y, "pos")] = "parts of speech"
            return False                # a noun's meaning and a verb's: two units
        order = [m.trans for m in meanings]
        a, b = sorted((rx, ry), key=order.index)
        lead[b] = a
        kinds[a] = kinds[a] | kinds[b]
        return True
    named = [m for m in meanings if m.entry is not None]
    corpus = [m for m in meanings if m.entry is None]
    for i, a in enumerate(named):
        for b in named[i + 1:]:
            ok, how = near(a, b, synonyms, gloss_lines, score)
            if why is not None:
                why[(a.trans, b.trans)] = how
            if ok:
                join(a.trans, b.trans)
    # the sentences' own meanings: the nearest of the dictionary's, else one of their own kind, else alone
    for c in corpus:
        for b in named + [x for x in corpus if x is not c]:
            ok, how = near(c, b, synonyms, gloss_lines, score)
            if why is not None:
                why[(c.trans, b.trans)] = how
            if ok and join(c.trans, b.trans):
                break
    return {m.trans: root(m.trans) for m in meanings}
