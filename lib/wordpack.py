#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The practice pack of the Words door: `corpus/<key>-<gloss>.words.db`.

A full corpus is large (Italian-English is 182 MB built) and the door needs
little of it: for each word its headword and forms, its level, its topics,
its translations, and the best few sentence pairs with where they came from.
That is this file.  It is DERIVED -- rebuilt from the corpus, the dictionary
and the rest whenever they change -- and never synced: each device builds
its own (or fetches one a paired computer built), and the schedules, which
are keyed by words and not by ids, survive every rebuild.

docs/words.md is the contract: SCHEMA below is it, word for word.
"""
import bisect
import builtins
import collections
import hashlib
import heapq
import io
import json
import math
import os
import re
import sqlite3
import statistics
import sys
import time
import unicodedata
import urllib.parse

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import languages                                              # noqa: E402
import madeof                                                 # noqa: E402

CORPUS_DIR = os.path.join(ROOT, "corpus")

# THE SHAPE OF THE PACK.  A pack of another format is built again, never read.
# 2: the `alt` table (every human translation of a kept sentence).
# 3 (a0.8.0 improvements, workstreams 5 and 6): sentences with no translation, source 5 (SOLO): a row with
# no `dst` and no `hit`, `whole` 0, a reference of its collection's kind (`solo:<Tatoeba's number>`), an
# origin naming the collection, the number and the author; the word alone moved from 5 to 6.  Raised once
# for this and for the outside collections, whose sentences carry their collection in the origin.
PACK_FORMAT = 3
# WHAT A PACK'S RULES ARE, apart from what it holds (meta `rules`).  A pack of the same format built by older
# rules is read as it is, and a computer calls it behind so that it is built again (lib/wordjobs.py _behind).
# 1 (a0.8.1, workstream 3): a sentence goes to a meaning only when its translation supports it -- a spelling
# that is also another word's form keeps only the sentences that name its own meaning, a word standing as
# the helper of another verb is not taught there, and a compound verb takes its sentences from its parts,
# every piece of it written in `span`.  A pack built before has no `rules` (read as 0) and no `span` table.
# 2 (a0.8.3, the fixes of the Words evaluation): a sentence is filed under a
# meaning only where its highlighted word is that meaning's own and a meaning only the sentences gave is kept no
# more (the RULE_SORT_* constants of lib/wordsense.py), a Persian compound verb keeps its light verb, CoVoST's
# translated half ranks below what was written in the language, Global Voices' cut sentences and dated or
# untranslated dictionary examples are refused, a level-1 sentence is short and a dictionary example is held to
# its word's level, a pictogram is matched more strictly (RULE_PICT_*), the blocked sentences of the block list
# are left out and the dictionary's vulgar, offensive and slur tags are carried (gloss `tags`).  Nothing of the
# schema changed: a pack of rules 1 is read as it is, and called behind.
# 3 since the owner's answers of 2026-12-11: the sorter's
# rule B is off, so the meanings only the sentences gave come back; and a Persian or Arabic pack keeps, in its
# `reading` table, the words of its sentences the transliteration line leaves unread, with the analyzer's reading
# of them where the analyzer was installed (RULE_READINGS).  A pack of rules 2 has no such table and is read as it
# is: its line has the table of affix sounds and no analyzer's readings.
# 4 (a0.8.4): a meaning comes from its sentence and a compound is
# one word wherever it stands -- every translated pair trains the alignment, a pair without English is aligned and
# given its senses through English, the gloss language's function words come from a large source, a help shows the
# meaning its sentence gives, and each sentence's compounds are written in `compound`, named in `others` and never
# asked as pieces; the pack measures itself (meta `check`, and `bridge` for a pair without English).  Nothing is
# taken away: a pack of rules 3 is read as it is (no `compound` table: its pieces are words of their own), and called
# behind.
# 5 (a0.8.5, the one raise of a0.8.5; docs/words.md "The sentence model" and the sections of the lanes built after it):
# where the optional sentence model is installed, a pivoted pair less faithful than the pair's own translations is left
# out, a more faithful translation is drawn first across every collection, and words are aligned by the model (meta
# `model`, check `pivots_out`); a pack built without the model is built as rules 4 built it.  The lanes built on it in
# a0.8.5 (meanings, pictures, transliteration) build under 5 too and say there what it covers of theirs.  Nothing is
# taken away: a pack of rules 4 is read as it is, and called behind.
# 6 (a0.8.5, the seven points; the owner built packs with rc1's rules 5, and
# they must show as behind): a Persian sentence's text is kept mended one letter for one (wordgen.mend_text: ك ي ە
# folded, the verb prefix and an ending written apart joined, a word the source split joined where sure; the text as
# the source wrote it in `origin.as_written`), the `reading` table counts the line's own gaps (wordgen.unread_words),
# the parse's ezafe is kept apart from a two-word entry and two names (wordezafe), and a unit never holds meanings of
# two parts of speech (wordsense.units: shop the noun and shop the verb are two cards).  Nothing is taken away: a pack
# of rules 5 is read as it is, and called behind.
# 8 (a0.8.8): a sentence reached only by the spoken pass's reading of a form is kept where its translation names a
# meaning of the word (RULE_SPOKEN_NAMED); only a language with spoken rules has such sentences (RULES_GATED).
PACK_RULES = 8
# a0.8.5, the seven points A5: the sentences' text kept mended (mend_texts)
RULE_MEND_TEXT = True
# WHAT A PACK BUILT BY OLDER RULES LACKS, in the learner's words: one sentence per rules number it is below
# (wordjobs.pack_state's "why").  Joined when it lacks more than one.
RULES_LACKED = {
    1: "before Parseh kept each sentence to the meaning its translation gives",
    2: "before Parseh's a0.8.3 rules for meanings, sentences and pictures",
    3: "before Parseh gave back the meanings that only the sentences show and read more of the words in the "
       "transliteration line",
    4: "before Parseh took each meaning from its sentence and read compound verbs as one word",
    5: "before Parseh's a0.8.5 rules for sentences and meanings",
    6: "before Parseh read more of the Persian transliteration line, its ezafe, and studied a word's noun and verb "
       "apart",
    7: "before Parseh read the written entries (an AI model's, checked) for meanings and words its sentences may earn",
    8: "before Parseh asked a sentence's translation whether a form read as everyday speech is that word",
}
# a rules number that changes a pack only in some cases: {number: f(meta) -> does building it again change it?}
RULES_GATED = {7: lambda meta: _written_would_change(meta), 8: lambda meta: _spoken_would_change(meta)}

# THE SOURCES OF A SENTENCE, `sent.source`, most trusted first (wordgen.SOURCES names them, the learner's
# "lowest source" caps them).  The word alone, with its dictionary meaning or a pictogram, is no sentence
# row: it is WORD_ALONE only in the settings and wordgen.
SOURCE_DIRECT, SOURCE_EXAMPLE, SOURCE_CHUNK, SOURCE_PIVOT, SOURCE_SOLO = 1, 2, 3, 4, 5
WORD_ALONE = 6
# A SENTENCE WITH NO TRANSLATION (source 5) in the pack, as docs/words.md "Sentences with no translation"
# pins it: `dst` '', `hit` '', `whole` 0, `ref` the corpus's own (`solo:<number>` for Tatoeba's), `trans`
# the word's one meaning where it has one (as any sorted sentence) and '' otherwise, `help` every other word
# of the sentence the pack can gloss, and `origin` {"source": "solo", "collection": "tatoeba", "group": 1,
# "licence", "sense": "one" | "several", "native": true?, "tatoeba": [{"no", "by", "lang"}]} -- another
# collection adds its own "credit", "link" and "cite" in place of "tatoeba".  `group` is the collection's
# order inside the source (corpus.SOLO_GROUPS): a later group's sentence is drawn after an earlier one's.
SOLO_ORIGIN = "solo"
# A NATIVE SPEAKER'S SENTENCE IS PREFERRED, NOT REQUIRED (the brief's Q2): its score is this much lower (a
# score is about 2 to 9; the rarest-first cost is 2), so it comes before a learner's of the same length and
# words, and a learner's still serves a word no native speaker wrote for.  The level is the author's own
# declaration in Tatoeba's user_languages export (corpus `solo.skill`, getcorpus.NATIVE_SKILL)
NATIVE_BONUS = 1.5
NATIVE_SKILL = 5
# THE GROUPS INSIDE A SOURCE (the improvements brief 6.8): source 1's pairs from outside Tatoeba carry their
# collection's group (corpus.PAIR_GROUPS: CoVoST's and the stories' 0, level with Tatoeba's;
# Global Voices' 2).  A later group's sentence only takes a place an earlier one left open: in a word's pool
# its score counts this much more for each group (a score is about 2 to 9, its costs at most some 20), so
# it never pushes an earlier group's out, and `choose` takes the groups one after the other.
GROUP_STEP = 100.0
# A SENTENCE A RULE OF THE a0.8.3 FIXES REFUSES IS RANKED LAST, not removed (the brief's section 2, rule 2: "a rank
# before a removal"): `choose` takes it only while the word has fewer than three sentences, so a word the rule
# would leave with fewer than three, or with none, keeps it.  In a word's pool it scores this much more.
LOW_STEP = 10 * GROUP_STEP
# C (a0.8.5, the sentence model): WITH THE MODEL, FAITHFULNESS COMES FIRST, ACROSS EVERY COLLECTION.  A pair's band
# (lib/wordmodel.py band_of: 0 the most faithful, 1 the middle, 2 the least) counts this much in a word's pool, more
# than any group (groups 0 to 3), less than LOW_STEP: a higher band of Global Voices or Mizan is drawn before a lower
# band of Tatoeba, the group decides inside a band, and a sentence a rule ranked last stays last.  Without the model
# every pair is band 0 and the groups rank as before.
BAND_STEP = 4 * GROUP_STEP
# fixes.md 20 gv-cut: a Global Voices pair one of whose sides ends in a colon or a comma (a lead-in to a quotation
# the import dropped, or Chinese cut at a comma) is ranked last (merge_outside, mend_outside)
RULE_GV_CUT = True
# fixes.md 10 compound-verb: an aligned phrase that is a verb of two words in the gloss language keeps both
# (aligned_for, gloss_verb): Persian's light verb, Hindi's, Turkish's, Japanese's する, English's particle.
RULE_COMPOUND_VERB = True
# fixes.md 26 matcher, the parts the a0.8.2 packs reproduced: an expression that is no verb only where its pieces
# stand side by side (multis; a verb's pieces may stand apart: "ruft dich morgen an", "put this fire out", a Persian
# compound verb with its object between) -- RULE_EXPRESSION_ADJACENT; and a name told sentence by sentence, not
# only word by word (name_here) -- RULE_NAME_PER_SENTENCE
RULE_EXPRESSION_ADJACENT = True
RULE_NAME_PER_SENTENCE = True
# fixes.md 29 block-list: the sentences the evaluation's readers settled to block, listed by language and text in
# lib/words-blocked.json (the one place a fix names sentences), are never used, whatever collection holds them and
# however the pack is rebuilt (choose) -- RULE_BLOCK_LIST.  Always removed, never ranked.
RULE_BLOCK_LIST = True
# a0.8.3 readings (the owner's decision that the
# builder may use the analyzer for this, and for this only): a Persian or Arabic pack keeps the words its sentences'
# transliteration line leaves unread (the `reading` table), and the analyzer's reading of each where the language's
# analyzer is installed and reads it (lib/wordsound.py analyzer_readings: Arabic).  Nothing else of the pack changes.
RULE_READINGS = True
BLOCKED_FILE = os.path.join(HERE, "words-blocked.json")


def blocked_key(text):
    """A sentence as the block list matches it: NFKC, case folded, its spaces one space."""
    import unicodedata
    return " ".join(unicodedata.normalize("NFKC", text or "").casefold().split())


def blocked_sentences(code):
    """The block list's keys for a language (frozenset); empty without the file."""
    try:
        with builtins.open(BLOCKED_FILE, encoding="utf-8") as fh:
            rows = json.load(fh).get("sentences") or []
    except (OSError, ValueError):
        return frozenset()
    return frozenset(blocked_key(r.get("src")) for r in rows if isinstance(r, dict) and r.get("lang") == code)


# and the dictionary's register tags carried in the pack, for the study page to say (the table `register`) --
# RULE_REGISTER_TAGS; it hides nothing itself
RULE_REGISTER_TAGS = True
REGISTER_TAGS = frozenset(("vulgar", "offensive", "slur", "derogatory", "ethnic slur"))
# fixes.md 29, the owner's answer of 2026-12-12 ("hide vulgar meanings, if possible", the word kept with its clean
# senses, best effort, the dictionaries' tags the only signal): the gloss WRITTEN to the pack (word.gloss) loses an
# item (the gloss cut at "," and ";") that (a) its own dictionary's sense line tags vulgar, offensive or a slur
# (GLOSS_BLOCKED_TAGS: "derogatory" is not one, it takes in ordinary words) -- the line the item was read from, a
# translation table under such a line, a table under the page's heading whose entry is so tagged on every line, the
# line of the gloss language's dictionary the backward reading took it from; an item every line holding it so tagged
# -- or (b) that the gloss language's dictionary so tags on its senses as GLOSS_ITEM_TAGGED_SENSES says (with and
# without an English "to ").  A word left with no item is written with gloss '', which the study page reads as it
# reads a gloss gloss_ok withholds.  A translation row from such an own line gets a register row with every 1 and
# share 1, which wordgen's trans_ok hides.  Every earlier decision of the builder (pictures, topics, RULE_NO_MEANING_FEW,
# lead_with_gloss, the sorting) reads the whole gloss (gloss_kept, own_tagged_lines) -- RULE_GLOSS_ITEM_TAGS
RULE_GLOSS_ITEM_TAGS = True
GLOSS_BLOCKED_TAGS = REGISTER_TAGS - {"derogatory"}              # wordgen.BLOCKED_TAGS
# (b)'s threshold, read by wordgen.senses_tagged_enough as trans_ok's TRANS_TAGGED_SENSES is: "every" as the owner
# chose for the gloss.  Not that constant: at "any" it would take "venire" from be and "palla" from ball
GLOSS_ITEM_TAGGED_SENSES = "every"
# and ARASAAC's categories joined to its violence and sex flags (getarasaac.FLAGS bits 5 and 6), measured on the
# list of 2026-12: "gender violence" gives 13 pictograms the violence flag, "sexual practice" 1 the sex flag
# (flags_of) -- RULE_PICT_CATEGORY_FLAGS
RULE_PICT_CATEGORY_FLAGS = True
_CATEGORY_FLAGS = {"gender violence": 1 << 5, "sexual crime": (1 << 5) | (1 << 6), "sexual practice": 1 << 6}
# fixes.md 27 spoken-candidate (the owner, 2026-12-10, reversing the decision of 2026-12-04 that kept the reader's
# normaliser out of the Words builder): a form the dictionary does not hold is first asked of the spoken pass
# (lib/spoken.py), and its reading is the form's word before the affix rules peel endings (peel_rest,
# spoken_entry); never for a form the door's own test takes for a name, nor one in another script (a romanisation
# in the text).  Persian only: no other language has spoken rules -- RULE_SPOKEN_CANDIDATE
RULE_SPOKEN_CANDIDATE = True
# a0.8.8: such a reading is a guess about the form, which no page of the dictionary backs, so EACH SENTENCE HAS TO SAY
# IT: one whose translation names no meaning of the word is left out for it (keep_to_meaning), as a sentence of a form
# that is another headword's too already was.  «من و تو آمدیم.» ("You and I came") stood under در "in" with no meaning
# in a pack whose dictionary lacks تو; full dictionaries showed it on names (بوساک "Boussac" under بساک "anther").  Not
# asked of the affix rules' readings: those are grammar, and most are right where a free translation names nothing
RULE_SPOKEN_NAMED = True
# fixes.md 28 no-meaning-words: a word with no meaning (no gloss, no translation) and fewer than three sentences is
# left out of the pack (per_word) -- RULE_NO_MEANING_FEW
RULE_NO_MEANING_FEW = True
# fixes.md 16 cue, the pack's side: a sentence with no translation is filed under a translation only where its
# sentences named it SOLO_CUE_MIN times or more, else it goes unsorted and the cue is the dictionary's gloss (a word
# with neither has none: no such sentence) -- RULE_SOLO_CUE_FROM_DICT, solo_meaning; and such a sentence is
# admitted only for a form no other headword and no name shares -- RULE_SOLO_OWN_FORM, solo_of, shared_form
RULE_SOLO_CUE_FROM_DICT = True
SOLO_CUE_MIN = 3
RULE_SOLO_OWN_FORM = True
# fixes.md 6 picture-match: a stricter match of a word to ARASAAC's pictograms (pictograms_of), five rules each on
# its constant.  E: through the English gloss only for a noun (or a name) whose gloss is one plain sense (no comma,
# semicolon, colon or bracket).  F: the part-of-speech test on the language's own list as on the English one.
# G: the own list by the spelling as written (case, width and Arabic vowel marks folded, not accents, hamza or
# final letters; Chinese and Japanese as before).  I: no pictogram for an adverb, a preposition, a conjunction, a
# determiner, a pronoun, a particle or an interjection.  J: none by a keyword of ARASAAC's types 5 and 6 only.
# (R, another order among a word's pictures, is the generator's.)  E is OFF: the owner's choice of 2026-12-10, after
# the measure of section 6 (it took 37 to 60 % of the pictured words of Arabic, Chinese, Japanese and Hindi).
RULE_PICT_EN_PLAIN_NOUN = False
RULE_PICT_OWN_POS = True
RULE_PICT_AS_WRITTEN = True
RULE_PICT_FUNCTION_WORDS = True
RULE_PICT_TYPE56 = True
_PICT_FUNCTION = frozenset(("adv", "prep", "postp", "conj", "det", "pron", "particle", "intj", "contraction"))
# A PICTURE IS A PICTURE OF THE MEANING THE CARD TEACHES (a0.8.5, the pictures-by-meaning brief; the owner's card: دور
# "far" showed a ring, پیش "ago" two discs "next to", بخش "part" a shop's departments).  A word's pictograms are still
# found by its spelling (pictograms_of), and at the assembly each one's keywords -- in the gloss language where its list
# is installed, and English's for the dictionary's English lines -- are compared with the meanings of each of the word's
# units (pict_meanings): the pack's `pict` row says which meaning it pictures (`meant`, a translation of the word, ''
# for the gloss alone) and how (`agree`, PICT_*).  The part of speech the picture rules use (I, F) is that of the
# dictionary entry that gives the unit's meaning, not the word's first entry's (پیش "ago" is an adverb: no picture).
# wordgen shows a card only a picture of the meaning of the unit it asks -- RULE_PICT_BY_MEANING
RULE_PICT_BY_MEANING = True
PICT_NONE, PICT_OTHER, PICT_TAUGHT, PICT_LONGER, PICT_SYNONYM = 0, 1, 2, 3, 4
# (a word of the meaning that is the whole keyword, or the reverse, "of" and the like aside: "piece" and "piece of")
_PICT_LIGHT = frozenset(("a", "an", "the", "to", "of", "in", "on", "at", "for", "with", "from", "by", "or", "and",
                         "something", "someone", "somebody", "one", "one's", "oneself", "be", "being", "is"))
_PICT_ARTICLES = {"en": ("to", "a", "an", "the"), "it": ("il", "lo", "la", "i", "gli", "le", "l'", "un", "uno",
                                                         "una", "un'"),
                  "fr": ("le", "la", "les", "l'", "un", "une", "des"), "es": ("el", "la", "los", "las", "un", "una"),
                  "de": ("der", "die", "das", "ein", "eine"), "ca": ("el", "la", "els", "les", "l'", "un", "una"),
                  "pt": ("o", "a", "os", "as", "um", "uma")}


def _pict_items(text, code):
    """A meaning or a keyword as written, for the comparison (pict_meanings): brackets off, each item of a list (, ; / or
    a dictionary line's |) folded as _exact_form folds, a leading article and "to" off, and an English plural's ending."""
    out = set()
    arts = _PICT_ARTICLES.get(code, ())
    for part in re.split(r"[;,/|\n]", _PAREN_RE.sub(" ", text or "")):
        p = " ".join(_exact_form(part).split())
        for _i in range(2):
            for a in arts:
                if a.endswith("'") and p.startswith(a):
                    p = p[len(a):].strip()
                elif p.startswith(a + " "):
                    p = p[len(a) + 1:].strip()
        if code == "en" and len(p) > 3 and not p.endswith("ss") and " " not in p:
            p = p[:-3] + "y" if p.endswith("ies") else p[:-1] if p.endswith("s") else p
        if p:
            out.add(p)
    return out


def _pict_light(item):
    return frozenset(x for x in re.split(r"[\s\-]+", item) if x and x not in _PICT_LIGHT)


_TASHKIL = re.compile("[\u064b-\u0652\u0670\u0640]")


def _exact_form(s):
    """A keyword or a form as written, for RULE_PICT_AS_WRITTEN: case and width folded, Arabic vowel marks
    dropped, a half-space a space -- nothing else (accents, hamza seats and final letters kept)."""
    import unicodedata
    return _TASHKIL.sub("", unicodedata.normalize("NFKC", s or "").casefold()).replace("\u200c", " ").strip()


def _pict_types_fit(pos, ts, want):
    """Fit of a pictogram's keyword types `ts` to a part of speech, on the own list: F's test (want: the
    part of speech's _PICT_TYPES, None for no test) and J's."""
    known = {t for t in ts if t}
    if RULE_PICT_TYPE56 and known and known <= {5, 6}:
        return False
    if not want:
        return True
    if not known:
        return pos != "verb"
    return bool(known & want)


# fixes.md 9 level1-length: at level 1 a sentence of more than LEVEL1_MAX_WORDS different words is ranked last (the
# entry measured 8 and 10), and a dictionary example is held to its word's level (more words harder than the word's
# band than HELP_WORDS: ranked last), as any other sentence is.  Rank before removal: a word they would leave
# with fewer than three keeps them (choose, too_hard).  A book's or a video's own chunk is not judged.
RULE_LEVEL1_LENGTH = True
LEVEL1_MAX_WORDS = 8
# ... counted as the language's sentences are (a0.8.11): Italian's 8 is two words above the shortest it prefers, and so is
# every language's (level1_max).  Japanese prefers nine words and more: none was short enough for level 1 and long enough
# for the pack, and its 490 commonest words had the three sentences of the last resort each.
RULE_LEVEL1_OWN_LENGTH = True
RULE_EXAMPLE_LEVEL = True
# fixes.md 17 helps: on a sentence with no translation (source 5) only its one harder word is helped, as on a
# translated sentence -- not every other word by its card's first meaning -- and never a form written with a
# capital in mid-sentence nor a word of a closed class (solo_of, place, no_help_here)
RULE_SOLO_ONE_HELP = True
_CLOSED_POS = frozenset(("pron", "det", "article", "prep", "postp", "conj", "particle", "intj", "contraction"))
# fixes.md 21 interjection-fallback: a form of an interjection left out (3.7) that the dictionary also makes a form
# of another word of the pack stays that word's (Spanish vamos, ir), instead of being counted a name's
# (leave_out_interjections, interjection_fallback).  Never a name's, an abbreviation's or a symbol's page.
RULE_INTERJECTION_FALLBACK = True
# fixes.md 2 covost-rank: the half of CoVoST 2 whose studied side is CoVoST's translation (a Persian, Arabic or
# Catalan sentence translated from Common Voice's English; for English learners, Common Voice's own Persian, Arabic
# or Catalan beside an English translation is the other half) goes to a group of its own, after every sentence
# written in the language (corpus.COVOST_TRANSLATED_GROUP): a rank, not a removal.  It reverses the rank decided
# with the owner in a0.8.0 ("keep them level"), which he asked to reverse knowing it (the brief, 4.1).
RULE_COVOST_RANK = True
# fixes.md 23 dated-examples: a dictionary example dated before 1900 (getdict.dated: Classical Chinese, Rumi, Dante)
# is ranked last (`examples`); and Wiktionary's placeholder "(please add an English translation of this example)"
# is no translation, so the example is not used (a dictionary built before a0.8.3 still holds it).  The
# placeholder is never ranked: shown, it would be the translation.
RULE_DATED_EXAMPLES = True
RULE_EXAMPLE_PLACEHOLDER = True
# how many of a word's sentences with no translation are read from the corpus (best groups and native
# speakers first) before the rules weigh them: the same bound as the pivoted pairs'
SOLO_READ = 200

# Measured 2026-12-03 (docs/words.md): bands of rarity by rank, most common first.
BAND_EDGES = (500, 1500, 3000, 6000, 12000)
LEVELS = 6
BAND_MIN_WORDS = 50          # words with three usable sentences for a band to be shown
FREQ_COVER = 0.8            # a frequency list is used only when it holds this share of ...
FREQ_COVER_OF = 500         # ... the corpus's commonest forms (level 1's size): see load_words
# 3.2: a word whose count in the corpus is below FREQ_TRUST times the median count of its FREQ_NEAR neighbours
# either side in the list ranks by the corpus (load_words, corpus_rank).  Fitted on the six deep pairs (de-en,
# fr-en, es-en, it-en, en-it, en-de): the log of that ratio over the list's first 3,000 words has a median of
# 0.00 and a robust deviation of 0.37-0.50; three deviations below is 0.03-0.08, mean 0.057 (4 December 2026)
FREQ_TRUST = 0.05
FREQ_NEAR = 50
SENSE_MIN = 3                # sentences each for a split by translation (owner, 2026-12-02); before a0.8.5's units
# a0.8.5 (the meanings brief G): the pack keeps every word's dictionary entries (`dentry`) and each meaning's source and
# unit (`meaning`)
RULE_PACK_ENTRIES = True
# a0.8.7, lane written-use (the owner, 2026-12-26: "words must use the database"): THE WRITTEN DATABASE'S ENTRIES
# (lib/writtensource.py) are candidate meanings beside the dictionary's lines, EARNED BY THE SAME RULE (wordsense.find:
# found at the word's place in its sentences, one sentence weak), for a pair glossed in English whose dictionary is
# written in English.  Never the word's gloss.  A meaning one of them names is stored as the sentences' (trans
# dict_sense -1, spelled as they spell it: what an older Parseh shows, "not in the dictionary", is then true) and as
# kind "written" in `meaning`, its entry in `wentry` and `wmeaning`: an AI model's entry is never shown as a
# dictionary's.  Rules 7.
RULE_WRITTEN_SENSES = False       # off until its measure passes (the coordinator, 2026-12-26); a test forces it on
WRITTEN_LINE = 1000000       # a written entry's line in `find`'s numbering: after every dictionary line
# a0.8.7, lane written-words (the owner, 2026-12-26: "this should also increase the number of words in the deck no?
# Because these were words that we did not have before"): A WRITTEN HEAD THE DICTIONARY HAS NO ENTRY FOR IS AN ENTRY
# OF ITS OWN, a headword like the dictionary's, so the pack's own doors take it in or leave it out by their own rules:
# a single word as load_words takes a headword the sentences write, a compound verb, phrase or idiom as the
# dictionary's expressions (expression_list, multis), with every cap, level and sentence rule theirs.  Its entry id
# is below WRITTEN_ENTRY (never a dictionary's); its meanings are the written entry's, earned by the sentences as
# RULE_WRITTEN_SENSES earns them, kind "written", the entry whole in `wentry`.  A head the dictionary has stays the
# dictionary's (RULE_WRITTEN_SENSES's business).  ON since a0.8.7: the blind measure of 2026-12-26 (seed 20261229, 30
# cards per group) found new words wrong 1 against 2 among existing words of the last level, new expressions wrong 0
# against 1 among the existing compounds; a kind failing a later measure is taken out of WRITTEN_UNIT_KINDS.
RULE_WRITTEN_UNITS = True
# THE KINDS A WRITTEN HEAD MAY ENTER AS (data, not code: a kind ships or stays out by its own measure, and a file that
# grows needs nothing more): the file's `kind` column.  A kind not named here (proverb) never enters.
WRITTEN_UNIT_KINDS = frozenset(("word", "compound-verb", "phrase", "idiom"))
# a0.8.11: A WRITTEN HEAD OF SEVERAL WORDS IN A SENTENCE WRITTEN WITHOUT SPACES (Chinese 没有人 "nobody", 过马路 "to cross the
# road").  The collection is indexed by the language's own cut, which never makes one word of it, and a head that is no word
# of the index never entered.  Found at the build, on the cut's boundaries (written_phrases); the index stays as it is.
RULE_WRITTEN_PHRASES = True
WRITTEN_ENTRY = -1000000     # a written head's own entry id is WRITTEN_ENTRY - n: no dictionary id is negative
# a written row's kind and part of speech -> the part of speech of its entry, as the dictionary's are named
_WRITTEN_KIND_POS = {"compound-verb": "verb", "phrase": "phrase", "idiom": "phrase", "proverb": "phrase"}
_WRITTEN_POS = {"NOUN": "noun", "PROPN": "name", "VERB": "verb", "AUX": "verb", "ADJ": "adj", "ADV": "adv",
                "ADP": "prep", "SCONJ": "conj", "CCONJ": "conj", "PRON": "pron", "DET": "det", "NUM": "num",
                "INTJ": "intj", "PART": "particle"}



def written_unit(w):
    """Is this word a written head the dictionary has no entry for (RULE_WRITTEN_UNITS)?"""
    return bool(w.entries) and all(e <= WRITTEN_ENTRY for e in w.entries)
SENT_MIN_WORDS, SENT_MAX_WORDS = 6, 15
SENT_SHORT_WORDS = 4         # 4-5 words: kept, scored lower, only for a word short of three
SENT_MID = (7, 10)           # the middling lengths the score prefers
# THE LENGTHS ABOVE ARE ITALIAN'S, and each corpus has its own: a Turkish word holds what two Italian
# ones do, a Japanese or Chinese sentence is counted in segmented pieces, particles and all.  So each
# corpus takes its range from its own sentences, at build time (`_Builder.lengths`): the cuts that leave
# the same share of ITS pairs below the short range, below the preferred range and above it as 4, 6 and
# 15 leave of Italian-English's (measured 3 December 2026 on its 721,766 pairs, in `tok`'s words: 17.0%
# have 3 words or fewer, 57.0% 5 or fewer, 0.5% more than 15; the middling 7 and 10 sit at 74.1% and
# 97.2%).  Shares, not words: a language that says in five words what Italian says in seven gets
# five-word sentences preferred.  The figures for every pair are in docs/words.md.
LENGTH_SHARES = {"short": 0.170, "min": 0.570, "max": 0.995, "mid_lo": 0.741, "mid_hi": 0.972}
# a corpus this small says nothing reliable about its lengths: it keeps Italian's
LENGTH_MIN_PAIRS = 2000
# never shorter than this, whatever the corpus: a sentence of two words teaches no word in use
LENGTH_FLOOR = 3
# A SENTENCE MAY SERVE A WORD OF A COMMONER BAND when it holds this many words harder than that word's
# band and no more, each one the dictionary (or the sentences) can gloss: the study page marks it and
# shows its meaning on a tap.  It is scored below the word's own-band sentences (HELP_COST for each
# harder word), so it is kept where a word is short of those.  Measured on Persian (docs/words.md): the
# band rule was what left its commonest words short.
HELP_WORDS = 1
HELP_COST = 6.0
# A SECOND HARDER WORD ONLY AS A FALLBACK (the owner, 2026-12-04, brief 1.4): a direct pair with up to
# HELP_FALLBACK harder words, each glossed on a tap, serves a word that every other sentence leaves short
# of three, at any level.  HELP_FALLBACK_COST puts such a sentence after every sentence with one (a score is
# about 2 to 21 with one harder word), in the pool and in `choose`, which takes it only while the word has
# fewer than three.  HELP_FALLBACK = HELP_WORDS turns it off.  The band rule was the first cause of a
# short word in 8 of the first evaluation's 14 pairs
HELP_FALLBACK = 2
HELP_FALLBACK_COST = 100.0
# TWO SENTENCES ARE NEAR-DUPLICATES when this share of their words is the same (shared words over all
# their words): "Il nostro piano è semplice" and "Il nostro piano è molto semplice" teach the same
# thing twice.  The same set of words alone missed every pair that differs by one word (a0.8.0 review)
NEAR_DUP = 0.7
# what a sentence costs a word that is not its rarest (a score is about 2 to 9; lower is better)
RAREST_FIRST = 2.0
KEEP_PER_SENSE = 5
KEEP_UNSORTED = 5
# YOUR OWN BOOKS FIRST (a0.8.5): a word's chunks of the shelf have
# places of their own, up to OWN_KEEP, chosen apart from its collections' sentences and counted in neither cap above;
# one of each book or video before a second of any.  Off, a0.8.1's rule: one chunk of each book first, inside the caps
RULE_OWN_APART = True
OWN_KEEP = 5
# HOW MANY SENTENCES OF ONE WORD ARE WEIGHED before the best are kept: the
# candidates the scan holds per word, which is also what its translations are
# counted over.  Bounded so that the commonest words of a 700 000-pair corpus
# cost what the rarest do -- the memory a device has is the reason.
POOL = 32
# The pairs word alignment trains on: each word's best few of its pool (all of
# a rare word's, a few of a common word's, which has plenty), about a hundred
# thousand pairs for Italian-English (lib/wordalign.py)
TRAIN_PER_WORD = 8
SAMPLE = 100
# a word with fewer aligned sentences of its own than this has its sample aligned as well
ALIGN_SAMPLE_BELOW = 8
# word alignment needs a few hundred MB more (measured 2026-12-03: Italian-English 224 -> 458 MB,
# Japanese-English 277 -> 666 MB); below this much free memory a build leaves it out
ALIGN_MIN_FREE_MB = 1000
# a translation model learns nothing from a handful of sentences
ALIGN_MIN_PAIRS = 2000

# a0.8.4: A MEANING COMES FROM ITS SENTENCE, AND A COMPOUND IS ONE WORD WHEREVER IT STANDS
# (docs/words.md "A compound in a sentence", "Which word went
# where", "The pack checks itself").  Each rule on its own constant, its default beside it.
# D: a compound of the pack (a word of several words, or a separable verb) is found in every sentence the pack keeps,
# its pieces in order (seq_at), and is one word there: one key for the aligner, one key in the sentence's word list,
# no card of a piece on that sentence, the harder word the compound and never a piece (default on)
RULE_COMPOUND_IN_SENTENCE = True
# ... AND FOUND AS THE READING FINDS IT (a0.8.11): lib/glossunits.py, by the dictionary alone, in every sentence that could hold
# one.  A unit it is sure of stands there whether or not the translation names it; the builder's own search is left what the
# reading cannot see without a parse, an expression of several words with others between, asked of the translation as ever.
# A one-word headword in pieces (rufe ... an) is found by that search only in a language whose verbs part (the `split_verb` of
# lib/lang/<code>.lookup.json): elsewhere its pieces were two words («गाड़ी चला» is no गाड़ना)
RULE_COMPOUNDS_AS_READ = True
# A TENSE WHOSE PARTICIPLE IS ANOTHER WORD HERE IS FOUND ONLY WHERE THE TRANSLATION NAMES THE VERB (a0.8.11).  Hindi's
# dictionary lists "गाड़ी है" among the forms of गाड़ना "to bury", and गाड़ी is "car": its two words stood for a separable
# verb's pieces, and "to bury" was taught on sentences about cars (फिरना on फिर "again", सारना on सारा "all").  "सोच रहा
# हूँ" is still सोचना's, though सोच is a noun's form here: "I'm thinking" names it
RULE_OWN_TENSE = True
_EN_HELPERS = frozenset(("be", "have", "do"))
# The part of speech written with a word is its shown gloss's (a0.8.11): Arabic رجل "man" was a verb, its first entry's
# ("to go on foot"), and its wrong answers were drawn among verbs first.
RULE_POS_OF_GLOSS = True
RULE_GLOSS_WHOLE = True             # a gloss of common words counts in a sentence that has all of one part (first_gloss)
# B1: the pivot pairs' two ends train the model too, and count with the rest against ALIGN_MIN_PAIRS (default on)
RULE_ALIGN_PIVOTS = True
TRAIN_PIVOTS = 50000         # the pivot pairs taken at most (Persian-Italian has 7,759)
# B2: a pair without English is aligned through English where xx-en's and en-yy's sentences are here (default on)
RULE_ALIGN_THROUGH_ENGLISH = True
BRIDGE_PER_WORD = 24         # each pack word's pairs (each English word's) read from the English corpora ...
BRIDGE_PAIRS = 110000        # ... and a corpus's pairs at most (the investigation trained on 92,663 and 110,000)
# C: a pair without English takes its senses from English Wiktionary's translation tables where they name both of
# its languages (default on)
RULE_TABLES_BRIDGED = True
# E1: the gloss language's function words are counted on the largest corpus here that holds that language, else its
# frequency list, else _GLUE; the gloss pass reads every translated sentence the pack draws from (default on)
RULE_FUNCTION_WORDS_WIDE = True
FUNCTION_SAMPLE = 60000      # the sentences of that corpus they are counted on
# E2: a function word of the gloss language is a meaning only where a dictionary or a table names it (default on)
RULE_FUNCTION_NAMED = True
# C of the function-words brief (a0.8.5): a verb's prefix written apart («می دانم») is the verb's, in every sentence the
# builder reads (a book's chunks, examples, pivoted pairs, sentences nobody translated, as the corpus's pairs were
# already: joins); می keeps only the sentences where it stands free (wordpack.prefix_free, joined_words)
RULE_PREFIX_APART = True
# THE ANALYZER AT THE BUILD (the function-words brief): its reading of each sentence is kept (`role`) where it agreed with
# the pack's filing, ROLE_TRUST of ROLE_MIN sentences or more (roles); it files no sentence
RULE_ANALYZER_ROLE = True
ROLE_TRUST = 0.8
ROLE_MIN = 3
# the analyzer's UPOS -> the dictionary's parts of speech it may be
_UPOS_CLASS = {"ADP": ("prep", "postp"), "CCONJ": ("conj",), "SCONJ": ("conj",), "PRON": ("pron",),
               "DET": ("det", "article"), "PART": ("particle",), "NOUN": ("noun",), "PROPN": ("name",),
               "NUM": ("num",), "ADV": ("adv",), "VERB": ("verb",), "AUX": ("aux", "verb"), "ADJ": ("adj",),
               "INTJ": ("intj",)}
# the classes a word the pack does not teach may be named in (را: "has no translation of its own")
_ROLE_NO_TRANSLATION = frozenset(("particle", "prep", "postp", "conj"))
# C2 for a pair without English (a0.8.4): where English's tables or a dictionary name senses of the word, a meaning
# from the alignment alone that none of them names is no sense (دادن is never "posso") (default on)
RULE_BRIDGED_NAMED_ONLY = True
# ... a meaning kept where it is a FORM of a named word: the gloss language's elided articles (l'acqua; the registry
# says nothing of them, so the languages that write them are listed here) and articled prepositions (sul is su)
# peeled, and its inflections read from its own dictionary's forms, else a pack of that language's (it-en's)
_ELIDING = frozenset(("it", "fr", "ca"))
_ELIDED_MAX = 5              # the letters before the apostrophe of an elided article or preposition (dell', quell')
_ARTICLED = {
    "it": dict([(f, "a") for f in ("al", "allo", "alla", "ai", "agli", "alle")] +
               [(f, "di") for f in ("del", "dello", "della", "dei", "degli", "delle")] +
               [(f, "da") for f in ("dal", "dallo", "dalla", "dai", "dagli", "dalle")] +
               [(f, "in") for f in ("nel", "nello", "nella", "nei", "negli", "nelle")] +
               [(f, "su") for f in ("sul", "sullo", "sulla", "sui", "sugli", "sulle")] + [("col", "con"), ("coi", "con")]),
    "fr": {"au": "à", "aux": "à", "du": "de", "des": "de"},
    "es": {"al": "a", "del": "de"},
    "ca": {"al": "a", "als": "a", "del": "de", "dels": "de", "pel": "per", "pels": "per"},
    "de": {"am": "an", "ans": "an", "im": "in", "ins": "in", "zum": "zu", "zur": "zu", "vom": "von", "beim": "bei",
           "aufs": "auf"},
}
# E3: a help's meaning is the one its sentence gives; none, and the sentence takes no help (default on)
RULE_HELP_FROM_SENTENCE = True
# F: the limits over which the pack card says the pack's meanings or helps are not to be trusted
CHECK_LIMITS = {"meanings": 0.05, "helps": 0.05}
CHECK_EXAMPLES = 3
# two gloss keys are one word's forms where they share this much of the shorter one's letters (cpd_carried, the
# help's meaning): Italian's rinunciare and rinuncerà share 6 of 9
KIN_SHARE = 0.6


# THE MEASURE'S HOOK (tests/words_eval, the brief's workstream 0.2): a measurement sets TRACE to a
# {key: Counter} before a build, and each step that turns a sentence away from a word counts it there under
# the step's name (STEPS).  None in Parseh itself, where every call below is one comparison
TRACE = None
# what the a0.8.3 fixes' rules did in the last build of this process (_Builder.rule_counts), for a measurement
RULE_COUNTS = None
STEPS = ("length", "band", "harder word unknown", "pivot of another band", "out of the pool",
         "harder word without a meaning", "same sentence again",
         "cap per translation", "not placed", "near-duplicate", "taken out at the end",
         # a sentence with no translation (source 5): another band than the word's with more than the one
         # harder word a pivot may hold; a word of it the pack does not know (it could not be tapped for
         # its meaning); the word's form is another headword's too and the collection's own analysis does not
         # say it is this word's;
         # the word has no meaning to show beside it (no dictionary gloss, no translation)
         "solo: another band", "solo: a word not known",
         "solo: a form another word or a name shares", "a name in this sentence",
         "no meaning and fewer than three", "blocked", "solo: a form another word shares",
         "solo: no meaning to show",
         # a0.8.1 (workstream 3): a sentence whose translation names none of the word's meanings while its form is
         # another headword's too; the word only helps another verb there (an auxiliary); the word stands inside a
         # compound whose meaning the translation names; an expression found by its pieces where the
         # translation does not name it
         "another word's form", "a helper of another verb", "inside an expression",
         "expression not in the translation",
         # a0.8.3, the fixes of the Words evaluation: a sentence a rule refuses is ranked last (LOW_STEP), and
         # taken only for a word the rest leave short of three -- counted either way, by the rule's name
         "ranked last: gv-cut", "ranked last: dated", "ranked last: level1-length", "ranked last: example-level",
         "example: no translation but a placeholder")


def _available_mb():
    """Memory free for a program, in MB, where the system says (Linux and Android), else None."""
    try:
        with io.open("/proc/meminfo", encoding="ascii") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        pass
    return None
# A word of a cased script written with a capital this often in the middle of
# its sentences is a name (Tom, Roma), not vocabulary.
NAME_SHARE = 0.8
NAME_BOTH = 0.3          # a name of an uncased script: its gloss word's sentences that hold it (gloss_name)
# A form peeled to a headword is first asked whether it is a name; neither test can call a form seen in
# fewer sentences one (is_name wants three in mid-sentence, gloss_name three both ways), so it is not asked.
PEEL_NAME_MIN = 3
# A word the corpus holds only through peeled forms, in a language written with spaces, needs a headword this
# long: a short word of such a language stands alone somewhere in its sentences, and one that never does was
# found by coincidence (Persian لغزش as لغز + ش, کوید as کو + ید, المانی as الم + انی: 7 of 10 such in a sample)
PEEL_NEW_MIN = 4
# A FORM WITH MORE THAN ONE POSSIBLE WORD (its own page, the words it is a form of, what the affix rules reach;
# never the reader's spoken pass: a colloquial form is a word of its own, S1 Decided 7) is given the one its
# sentences name (contest, 2.1): over CONTEST_SAMPLE of them, the candidate whose own meanings the translations
# name in at least CONTEST_HITS sentences, more than twice as often as any other reading, and CONTEST_Z
# deviations above chance (how often the corpus's translations name those meanings at all), wins.  The
# dictionary's first is given up without such a winner only where none of the sample names it (or one sentence,
# from CONTEST_OUT on) and another is named in a tenth (Catalan soc "stump" in 60 sentences of "I am").  From
# CONTEST_FEW to CONTEST_MIN sentences only all of them together decide (Catalan nena, girl, in 9, is not the
# doll nina's).  Never for a form more than CONTEST_MAX words share (a pronoun paradigm), nor among grammar's
# words only.  Else the dictionary's order stands.
CONTEST_SAMPLE = 60
CONTEST_FEW = 3
CONTEST_MIN = 10
CONTEST_HITS = 3
CONTEST_Z = 2.5
CONTEST_OUT = 20
CONTEST_MAX = 4
# Multi-word headwords (give up): at most this many sentences of its rarest word read for each, and
# no more once this many hold it (the pool keeps POOL of them; this many put its count within some 12 %).
# NO BUDGET FOR ALL OF THEM TOGETHER (the second evaluation, 2026-12-04): one of 400,000 sentences, the
# commonest first, was spent after some 1,300 expressions once CoVoST's pairs gave each its 300, and
# English in Persian lost 305 of its 400 of levels 1-3 (thank you, i think, a lot).  What an expression
# finds depends on its own sentences only; the cost is bounded per expression.
MULTI_SAMPLE = 300
MULTI_ENOUGH = 2 * POOL
# THE WORDS OF AN EXPRESSION MAY STAND APART (a0.8.1): Persian دوستت دارم and دوست ندارم are دوست داشتن with
# a clitic or a negation on its pieces, German "ruft dich morgen an" is anrufen, English "gave it up" is give
# up.  An expression is found by its pieces' WORDS (any form of each, as the pack groups forms), in order,
# with at most this many words between two of them; a find that is not one of the dictionary's own spellings
# written together is kept only where the translation names the expression's meaning
MULTI_GAP = 4
BY_KEYS = -2                 # a pool item's `first` for such a find (a direct pair's is its first tok row)
# Pictograms kept per word (`names` still counts them all).
PICT_KEEP = 6
_TABLE_NOT_A_WORD = re.compile(r"[.!?;:()\[\]]")     # a translation table's row that is a sentence
CORE_LEVELS = 2              # the levels the basic concepts are looked for in (C8)
# ARASAAC's keyword types (1 a name, 2 a common noun, 3 a verb, 4 a describing word, 5 social
# contents, 6 the rest: because, with, against) by a word's part of speech.  A noun takes 4 and 6
# too (ARASAAC files widow and fourth under 4, April under 6), an adjective 2 (alberghiero "hotel",
# orfano "orphan": a dictionary glosses many by the noun); a grammar word only 5 and 6, AAC's own
# pictures of them: از قبیل is "like" (such as), and ARASAAC's verb "like" is fondness.  Measured on
# Italian (no list of its own): of 30 words the filter took a pictogram from, half had a wrong one
# (stancarsi "to tire": a tyre; traccia "trace": to draw; programmare: a news programme)
_PICT_TYPES = {"noun": {1, 2, 4, 6}, "name": {1, 2}, "verb": {3}, "adj": {2, 4}, "adv": {4, 5, 6},
               "det": {4, 5, 6}, "pron": {4, 5, 6}, "prep": {5, 6}, "postp": {5, 6}, "conj": {5, 6},
               "particle": {5, 6}, "intj": {5, 6}, "contraction": {5, 6}}
_CHARACTER_WORDS = frozenset(("zh",))      # languages whose dictionary's "character" entries are words
# a form with a character's page of its own is that page's word, before any word that names it only as an alternative (a0.8.11)
RULE_CHARACTER_PAGE = True
TATOEBA_LICENCE = "CC BY 2.0 FR"
# EVERY KNOWN HUMAN TRANSLATION of a whole sentence, for the full sentence (form 4): what the corpus links to
# the same gloss sentence.  Capped only for sanity: Tatoeba's most translated short lines ("Thank you.") have
# dozens, a sentence of 6-15 words a handful; twenty is more than a learner reads in the list the answer is
# shown against, and keeps one runaway line from swelling the pack.
ALT_MAX = 20

SCHEMA = """
PRAGMA journal_mode = OFF;
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE word (
  key   TEXT PRIMARY KEY,
  head  TEXT NOT NULL,
  pos   TEXT NOT NULL DEFAULT '',
  rank  INTEGER NOT NULL,
  level INTEGER NOT NULL,
  multi INTEGER NOT NULL DEFAULT 0,
  gloss TEXT NOT NULL DEFAULT '',
  nsent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE form (form TEXT NOT NULL, key TEXT NOT NULL);
CREATE TABLE trans (
  key        TEXT NOT NULL,
  trans      TEXT NOT NULL,
  shown      TEXT NOT NULL,
  n          INTEGER NOT NULL DEFAULT 0,
  dict_sense INTEGER NOT NULL DEFAULT -1,
  split      INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE syn (key TEXT NOT NULL, other TEXT NOT NULL);
CREATE TABLE topic (key TEXT NOT NULL, topic TEXT NOT NULL, source TEXT NOT NULL);
CREATE TABLE sent (
  id     INTEGER PRIMARY KEY,
  key    TEXT NOT NULL,
  trans  TEXT NOT NULL DEFAULT '',
  source INTEGER NOT NULL,
  src    TEXT NOT NULL,
  dst    TEXT NOT NULL,
  form   TEXT NOT NULL,
  at     INTEGER NOT NULL,
  len    INTEGER NOT NULL,
  hit    TEXT NOT NULL DEFAULT '',
  level  INTEGER NOT NULL,
  words  INTEGER NOT NULL,
  whole  INTEGER NOT NULL DEFAULT 1,
  ref    TEXT NOT NULL,
  origin TEXT NOT NULL DEFAULT '{}',
  others TEXT NOT NULL DEFAULT '[]',
  help   TEXT NOT NULL DEFAULT ''
);
-- spelled, fits, first (fixes.md 6, read by wordgen's order R, a0.8.3): 1 where the keyword the word met is the word
-- as written (no fold of accents or hamza), where the pictogram's ARASAAC type fits the word's part of speech, where
-- the word is the pictogram's first keyword; a pack of a0.8.2 has none of the three.  meant, agree (a0.8.5, RULE_PICT_BY_MEANING):
-- the word's meaning the pictogram pictures (a `trans` of the word, '' the gloss alone) and how: 2 a meaning a unit of
-- the word teaches, its keyword as written; 3 the same by a word of the longer one; 4 by an English synonym; 1 another
-- translation of the word (not one a card teaches); 0 none; a pack built before has neither column
CREATE TABLE pict (key TEXT NOT NULL, pid INTEGER NOT NULL, names INTEGER NOT NULL, flags INTEGER NOT NULL DEFAULT 0,
                   spelled INTEGER NOT NULL DEFAULT 0, fits INTEGER NOT NULL DEFAULT 0, first INTEGER NOT NULL DEFAULT 0,
                   meant TEXT NOT NULL DEFAULT '', agree INTEGER NOT NULL DEFAULT -1);
CREATE TABLE alt (dst TEXT NOT NULL, src TEXT NOT NULL);
CREATE TABLE span (sent INTEGER NOT NULL, at INTEGER NOT NULL, len INTEGER NOT NULL);
-- fixes.md 29: what the dictionary says of a word's register (vulgar, offensive, slur, derogatory), for the word
-- itself (trans '') from its own language's dictionary, and for a translation row (trans = trans.trans) from the
-- gloss language's: `tags` the tags met on any of its senses, comma-joined, `every` 1 where every sense has one,
-- `share` the share of its senses tagged vulgar, offensive or a slur (wordgen.BLOCKED_TAGS; 1 for a row whose own
-- dictionary line is so tagged, RULE_GLOSS_ITEM_TAGS), which wordgen's TRANS_TAGGED_SENSES reads; and `own`, for a
-- translation row that is a sense of the word's own dictionary (trans.dict_sense >= 0): 1 where that line is so tagged,
-- 0 where it is not, -1 where the row's line cannot be read (no line tags, a table under the page's heading whose
-- entry is not tagged on every line) and for the word's own row
CREATE TABLE register (key TEXT NOT NULL, trans TEXT NOT NULL DEFAULT '', tags TEXT NOT NULL, every INTEGER NOT NULL DEFAULT 0,
                       share REAL NOT NULL DEFAULT 0, own INTEGER NOT NULL DEFAULT -1);
-- a0.8.3 (the transliteration line of a Persian or Arabic pack): per sentence (`src_h`, wordgen.sentence_hash of its
-- src: the text itself would make an Arabic pack a sixth larger), each word the dictionary and the table of affix
-- sounds leave unread (`at`, `len` in src), with the analyzer's reading of it in `sound`, '' where the analyzer was
-- not installed or did not read it (wordgen.pack_readings; RULE_READINGS)
CREATE TABLE reading (src_h INTEGER NOT NULL, at INTEGER NOT NULL, len INTEGER NOT NULL, sound TEXT NOT NULL DEFAULT '');
CREATE TABLE ezafe (src_h INTEGER NOT NULL, at INTEGER NOT NULL);
-- a0.8.5 (more Persian sounds, lib/soundlist.py): per sentence (`src_h`), each word the line leaves unread that a list
-- of sounds says (`at`, `len`), its `sound`, the others the list gives (`alts` JSON [{"sound", "pos", "meaning"}]),
-- whether they are other sounds and not one word said two ways (`several`: the line marks it a guess), and whose list
-- (`source` its key, `name`), and the stem the list held where the word is that stem with an ending (`stem`, "" for the
-- word itself: the line marks such a word a guess, "the list's word with an ending").  The table is there in every pack built since, empty where no list was installed: a
-- device then asks no list of its own (wordgen.pack_listed), and every device draws the same line
CREATE TABLE listed (src_h INTEGER NOT NULL, at INTEGER NOT NULL, len INTEGER NOT NULL, sound TEXT NOT NULL,
                     alts TEXT NOT NULL DEFAULT '[]', several INTEGER NOT NULL DEFAULT 0, source TEXT NOT NULL DEFAULT '',
                     name TEXT NOT NULL DEFAULT '', stem TEXT NOT NULL DEFAULT '');
-- a0.8.5 (the transliteration brief, A3): the analyzer's choice among a word's sounds, made at the assembly so a device
-- with no analyzer draws the same line.  Per sentence (`src_h`) a row per word the sentence chose for (`at`, `len`),
-- its `sound`, `how` (wordsound.HOW_*), the part of speech it chose by (`pos`), `alts` JSON [{"sound", "pos",
-- "meaning"}] where the analyzer gives sounds the dictionary does not (Arabic), and `full` the word written in full
-- with its case ending (Arabic; the line says it at a pause).  One row `at` -1 marks a sentence parsed with nothing to
-- choose.  A pack without it is drawn by the rules alone (wordgen.pack_choice)
CREATE TABLE choice (src_h INTEGER NOT NULL, at INTEGER NOT NULL, len INTEGER NOT NULL DEFAULT 0,
                     sound TEXT NOT NULL DEFAULT '', how TEXT NOT NULL DEFAULT '', pos TEXT NOT NULL DEFAULT '',
                     alts TEXT NOT NULL DEFAULT '[]', full TEXT NOT NULL DEFAULT '');
-- a0.8.4 (rules 4): every compound of the pack standing in a sentence, a row per piece (docs/words.md "A compound in a
-- sentence"); a pack built before has none, and its pieces are words of their own
CREATE TABLE compound (sent INTEGER NOT NULL, key TEXT NOT NULL, nth INTEGER NOT NULL DEFAULT 0,
                       at INTEGER NOT NULL, len INTEGER NOT NULL);
-- a0.8.5 (the meanings brief G; rules 5): where each meaning comes from, and its unit.  A row per `trans` row: `entry`
-- the dictionary entry's id and `line` its line there (0 the first; -1 and -1 for a meaning only the sentences name),
-- `via` the English line a translation table stood under for a pair without English (else ''), `unit` the leading
-- translation of the unit it is reviewed in ('' the word's own unit: not split), `kind` gloss | head | synonym |
-- corpus | table (wordsense.Translation).  A pack built before has none: each `split` row is a unit of its own
-- a0.8.5 (the function-words brief, the analyzer at the build): the role the analyzer reads a word in, in a sentence, as
-- the dictionary labels it (`pos`: prep, noun ...): a row per place (`src_h` the sentence's hash, `at`/`len` the word
-- as written, `key` the pack's word) only for a word that has entries of more than one part of speech and whose reading
-- agreed with the pack's own filing (roles: ROLE_TRUST); a row with `at` -1 per word the pack does not teach that the
-- reading confirmed as its dictionary's only class, a particle or a preposition with no translation of its own (را).
-- A pack built without the analyzer has the table, empty
CREATE TABLE role (src_h INTEGER NOT NULL, at INTEGER NOT NULL, len INTEGER NOT NULL DEFAULT 0,
                   key TEXT NOT NULL DEFAULT '', pos TEXT NOT NULL DEFAULT '');
CREATE INDEX role_ix ON role(src_h);
CREATE TABLE meaning (key TEXT NOT NULL, trans TEXT NOT NULL, entry INTEGER NOT NULL DEFAULT -1,
                      line INTEGER NOT NULL DEFAULT -1, via TEXT NOT NULL DEFAULT '', unit TEXT NOT NULL DEFAULT '',
                      kind TEXT NOT NULL DEFAULT '');
CREATE INDEX meaning_ix ON meaning(key);
-- the dictionary's entries of each word's spelling, whole, as the dictionary has them (the meanings brief G): `nth` the
-- entry's place among the word's (id order), `head` its headword, `sound` as the readers say it, `pos`, `parts` a verb's
-- parts as the readers' panel writes them, `lines` JSON [{"t": the line as written, "tags": its tags, "stale": 1 where
-- the dictionary marks it obsolete or archaic, "aux": 1 an auxiliary's}], `said` the language the lines are written
-- in, `words` JSON [the gloss language's words a translation table gives the entry] where the lines are not in it
CREATE TABLE dentry (key TEXT NOT NULL, entry INTEGER NOT NULL, nth INTEGER NOT NULL, head TEXT NOT NULL,
                     sound TEXT NOT NULL DEFAULT '', pos TEXT NOT NULL DEFAULT '', parts TEXT NOT NULL DEFAULT '',
                     lines TEXT NOT NULL DEFAULT '[]', said TEXT NOT NULL DEFAULT '', words TEXT NOT NULL DEFAULT '[]');
CREATE INDEX dentry_ix ON dentry(key);
-- a0.8.5 (more Persian sounds): a dictionary entry whose sound no dictionary gives, taken from a list of sounds at the
-- assembly (lib/soundlist.py): whose it is, so every device draws the one source mark (wordgen.entries "sound_from")
CREATE TABLE dsound (key TEXT NOT NULL, entry INTEGER NOT NULL, source TEXT NOT NULL);
-- a0.8.7, lane written-use (RULE_WRITTEN_SENSES): the written database's entries of each word (an AI model's, checked:
-- lib/writtensource.py), whole, credited by meta `written`; `wid` "<code>.written:<row>", `meaning` its meanings as
-- written, `note` its `when`, `labels` JSON, `example` JSON {"text", "ref", "trans"} or ''.  And which of the pack's
-- meanings one of them named (`wmeaning`: key, trans, wid).  An older Parseh reads neither
CREATE TABLE wentry (key TEXT NOT NULL, wid TEXT NOT NULL, nth INTEGER NOT NULL, head TEXT NOT NULL,
                     pos TEXT NOT NULL DEFAULT '', meaning TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
                     labels TEXT NOT NULL DEFAULT '[]', example TEXT NOT NULL DEFAULT '');
CREATE INDEX wentry_ix ON wentry(key);
CREATE TABLE wmeaning (key TEXT NOT NULL, trans TEXT NOT NULL, wid TEXT NOT NULL);
CREATE INDEX wmeaning_ix ON wmeaning(key);
-- a0.8.11 (the ready-made packs): the forms of the sentences the builder left out ON PURPOSE, and why (LEFT_OUT): what
-- a pack's own tables cannot tell from a word it simply lacks, and a page must, before it offers to add one.  A form
-- of a word of the pack is never here.  A pack built before has no such table, and nothing is then known of a form
CREATE TABLE leftout (form TEXT PRIMARY KEY, why TEXT NOT NULL);
-- a0.8.11 (the ready-made packs): the other words of the gloss language a translation is recognised by in a sentence
-- (wordsense.Translation.variants: its forms by that language's dictionary, a synonym that stands for it), so that a
-- sentence of somebody's own book can be given its meaning later, where no dictionary is (wordsense.assign)
CREATE TABLE variant (key TEXT NOT NULL, trans TEXT NOT NULL, word TEXT NOT NULL);
CREATE INDEX variant_ix ON variant(key);
CREATE INDEX compound_ix ON compound(sent);
CREATE INDEX form_ix ON form(form);
CREATE INDEX form_key_ix ON form(key);
CREATE INDEX trans_ix ON trans(key);
CREATE INDEX syn_ix ON syn(key);
CREATE INDEX topic_ix ON topic(key);
CREATE INDEX topic_name_ix ON topic(topic);
CREATE INDEX sent_ix ON sent(key);
CREATE INDEX sent_ref_ix ON sent(ref);
CREATE INDEX pict_ix ON pict(key);
CREATE INDEX alt_ix ON alt(dst);
CREATE INDEX span_ix ON span(sent);
CREATE INDEX word_level_ix ON word(level, rank);
CREATE INDEX reading_ix ON reading(src_h);
CREATE INDEX ezafe_ix ON ezafe(src_h);
CREATE INDEX choice_ix ON choice(src_h);
"""


# why a form is in `leftout`: a name of somebody or something; an article, a preposition or a particle whose whole use is
# grammar; an interjection that is not a social word; a page that is only an affix's, a letter's or a symbol's; another
# script, or no letter at all; what a text cut off a contraction
LEFT_OUT = ("name", "grammar", "interjection", "affix", "script", "contraction")


def level_of(rank):
    """The level (1..LEVELS) of a word of this rank (1 = most common)."""
    for i, edge in enumerate(BAND_EDGES):
        if rank <= edge:
            return i + 1
    return LEVELS


def lengths_from(hist):
    """The sentence lengths of a corpus whose pairs have these numbers of words
    ({words: pairs}): each cut where the corpus's share of pairs is closest to
    Italian-English's (LENGTH_SHARES), kept in order and above LENGTH_FLOOR.
    Italian's own (4, 6-15) for a corpus under LENGTH_MIN_PAIRS pairs."""
    pairs = sum(hist.values())
    default = {"short": SENT_SHORT_WORDS, "min": SENT_MIN_WORDS, "max": SENT_MAX_WORDS,
               "mid": list(SENT_MID), "by": "default", "pairs": pairs}
    if pairs < LENGTH_MIN_PAIRS:
        return default
    top = max(hist)
    cdf, acc = [0.0], 0
    for k in range(1, top + 1):
        acc += hist.get(k, 0)
        cdf.append(acc / float(pairs))

    def at(share):
        # the k whose share of pairs with k words or fewer is closest; the shorter on a tie
        return min(range(1, top + 1), key=lambda k: (abs(cdf[k] - share), k))
    short = max(LENGTH_FLOOR, at(LENGTH_SHARES["short"]) + 1)
    lo = max(short + 1, at(LENGTH_SHARES["min"]) + 1)
    # the ceiling only rises: it keeps out paragraphs, and fifteen words are none in any language.  Cut
    # to Turkish's 12 it took 71 of its rarest words' last sentences (docs/words.md); a long sentence
    # is scored lower anyway
    hi = max(lo + 4, SENT_MAX_WORDS, at(LENGTH_SHARES["max"]))
    mlo = min(max(lo, at(LENGTH_SHARES["mid_lo"]) + 1), hi)
    mhi = min(max(mlo, at(LENGTH_SHARES["mid_hi"])), hi)
    return {"short": short, "min": lo, "max": hi, "mid": [mlo, mhi], "by": "corpus", "pairs": pairs}


def path_for(code, gloss):
    """corpus/<key>-<gloss>.words.db, beside the corpus it is made from."""
    L = languages.get_or_default(code)
    G = languages.get_or_default(gloss)
    return os.path.join(CORPUS_DIR, "%s-%s.words.db" % (L.key, G.code))


# WHICH BOOKS AND VIDEOS A PACK USES (a0.8.3, item 8; docs/words.md): a pair's choice, at the build (`shelf_build`)
# and at study time (`shelf_study`), is {"off": [topic, ...], "videos": bool}; a topic is `book:<slug>` or
# `video:<id>`.  videos false is "Books only": every video left out, one added later too.
SHELF_ALL = {"off": [], "videos": True}


def shelf_choice(value):
    """A choice as stored, made sure of: {"off": sorted topics once each, "videos": bool}.  ValueError when it is
    not one."""
    if not isinstance(value, dict) or set(value) - {"off", "videos"}:
        raise ValueError("a choice of books and videos is {\"off\": [topics], \"videos\": true|false}")
    off, videos = value.get("off", []), value.get("videos", True)
    if not isinstance(off, list) or len(off) > 5000 or not isinstance(videos, bool) or any(
            not isinstance(t, str) or t.partition(":")[0] not in ("book", "video") or not t.partition(":")[2]
            for t in off):
        raise ValueError("off lists books and videos as book:<slug> and video:<id>")
    return {"off": sorted(set(off)), "videos": videos}


def shelf_left_out(choice, topic):
    """Whether a choice leaves this book or video (`book:<slug>`, `video:<id>`) out."""
    choice = choice or SHELF_ALL
    if topic.startswith("video:") and choice.get("videos") is False:
        return True
    return topic in (choice.get("off") or ())


def shelf_titles(lcode=None, gcode=None, say=None):
    """The books and videos on the shelf, their text not read: yields {"kind", "name", "title", "lang", "gloss", "folder"},
    books first; only those of this language and gloss language where they are named."""
    say = say or (lambda *_a: None)
    try:
        import books as booklib                           # noqa: E402
        dirs = booklib.book_dirs(booklib.BOOKS_DIR)
    except Exception:
        dirs = []
    for d in dirs:
        try:
            b = booklib.Book(d)
            t = {"kind": "book", "name": b.slug, "title": b.meta.get("title") or b.slug, "lang": b.language,
                 "gloss": b.gloss, "folder": d}
        except Exception as e:                            # a book that cannot be read
            say("    (book %s skipped: %s)" % (os.path.basename(d), e))
            continue
        if lcode in (None, t["lang"]) and gcode in (None, t["gloss"]):
            yield t
    ylib = os.path.join(ROOT, "youtube", "lib")
    try:
        if ylib not in sys.path:
            sys.path.insert(0, ylib)
        import ytpages                                    # noqa: E402
        vids = list(ytpages.video_dirs() or ())
    except Exception:
        vids = []
    for _folder, vid, path in vids:
        try:
            with builtins.open(os.path.join(path, "video.json"), encoding="utf-8") as fh:
                meta = json.load(fh)
            t = {"kind": "video", "name": meta.get("id") or vid, "title": meta.get("title") or vid,
                 "lang": meta.get("language"), "gloss": meta.get("gloss") or "en", "folder": path}
        except (OSError, ValueError, AttributeError) as e:
            say("    (video %s skipped: %s)" % (vid, e))
            continue
        if t["lang"] and lcode in (None, t["lang"]) and gcode in (None, t["gloss"]):
            yield t


def shelf_read(t):
    """The glossed text of one of shelf_titles: [(place, src, dst, first)].  Raises what reading it raises."""
    items = []
    if t["kind"] == "book":
        import texesc                                     # noqa: E402
        import vocab                                      # noqa: E402
        last_sub = None
        for n, _ci, _ch, s, c in vocab.book_chunks(t["folder"]):
            first = s is not last_sub
            last_sub = s
            if getattr(c, "glossed", True):
                items.append((n, texesc.unescape(c.fa or ""), texesc.unescape(c.en or ""), first))
        return items
    with builtins.open(os.path.join(t["folder"], "annotations.json"), encoding="utf-8") as fh:
        ann = json.load(fh)
    for si, seg in enumerate(ann.get("segments") or ()):
        for ci, ch in enumerate(seg.get("chunks") or ()):
            items.append(("%d.%d" % (si, ci), ch.get("fa") or "", ch.get("en") or "", ci == 0))
    return items


def shelf_items(lcode, gcode, say=None):
    """The glossed books and videos on the shelf in this language glossed in this gloss language:
    yields (kind, name, title, items), items [(place, src, dst, first)]."""
    say = say or (lambda *_a: None)
    for t in shelf_titles(lcode, gcode, say):
        try:
            items = shelf_read(t)
        except Exception as e:                            # noqa: BLE001 -- one that cannot be read: the others are
            say("    (%s %s skipped: %s)" % (t["kind"], t["name"], e))
            continue
        yield t["kind"], t["name"], t["title"], items


def shelf_list(code, gloss):
    """What the pair's page lists under "At the next build": [{"topic", "kind", "title", "chunks"}], the glossed books
    and videos on the shelf in this pair, books first, each with its chunks that have a meaning."""
    L, G = languages.get_or_default(code), languages.get_or_default(gloss)
    out = []
    for kind, name, title, items in shelf_items(L.code, G.code):
        n = sum(1 for _p, src, dst, _f in items if (src or "").strip() and
                _TEX_MACRO.sub("", dst or "").replace("{", "").replace("}", "").strip())
        out.append({"topic": "%s:%s" % (kind, name), "kind": kind, "title": title or name, "chunks": n})
    out.sort(key=lambda r: (r["kind"] != "book", r["title"].casefold()))
    return out


def _glossed(src, dst):
    """A shelf item with words and a meaning, as the pair's page and the builder count them."""
    return bool((src or "").strip() and _TEX_MACRO.sub("", dst or "").replace("{", "").replace("}", "").strip())


def shelf_print(items):
    """WHAT THE BUILDER READ OF ONE BOOK OR VIDEO (a0.8.5, own books first A3): [glossed chunks, a hash of them]."""
    h = hashlib.sha1()
    n = 0
    for place, src, dst, _first in items:
        if _glossed(src, dst):
            n += 1
            h.update(("%s\t%s\t%s\n" % (place, (src or "").strip(), (dst or "").strip())).encode("utf-8"))
    return [n, h.hexdigest()[:16]]


_SHELF_PRINTS = {}                 # (code, gloss) -> (the shelf's stamp, fingerprint)


def _shelf_stamp():
    """The times and sizes of the shelf's text files (a book's .tex and .json, a video's .json): reading them all
    again costs half a second on a shelf of twenty, a walk a few milliseconds."""
    import books
    roots = [books.BOOKS_DIR]
    try:
        ylib = os.path.join(ROOT, "youtube", "lib")
        if ylib not in sys.path:
            sys.path.insert(0, ylib)
        import ytpages                                    # noqa: E402
        roots.append(ytpages.VIDEOS)
    except Exception:                                     # noqa: BLE001
        pass
    h = hashlib.sha1()
    for root in roots:
        for d, dirs, files in os.walk(root):
            dirs.sort()
            for f in sorted(files):
                if f.endswith((".tex", ".json")):
                    try:
                        st = os.stat(os.path.join(d, f))
                    except OSError:
                        continue
                    h.update(("%s/%s %d %d\n" % (d, f, st.st_mtime_ns, st.st_size)).encode("utf-8", "replace"))
    return h.hexdigest()


def shelf_fingerprint(code, gloss):
    """{topic: [glossed chunks, hash, title]} of every book and video of this pair on the shelf now that has a glossed
    chunk -- what a build would read, before the pair's choice.  Kept while the shelf's text files are as they were."""
    stamp = _shelf_stamp()
    got = _SHELF_PRINTS.get((code, gloss))
    if got and got[0] == stamp:
        return got[1]
    out = _shelf_fingerprint(code, gloss)
    _SHELF_PRINTS[(code, gloss)] = (stamp, out)
    return out


def _shelf_fingerprint(code, gloss):
    L, G = languages.get_or_default(code), languages.get_or_default(gloss)
    out = {}
    for kind, name, title, items in shelf_items(L.code, G.code, lambda *_a: None):
        topic = "%s:%s" % (kind, name)
        fp = shelf_print(items)
        if fp[0]:
            out[topic] = fp + [title or name]
    return out


def shelf_moved(meta, now, choice=None):
    """The books and videos whose glossed chunks changed since the pack was built (meta `shelf_read`), by title: one
    the build read that changed or is gone, one glossed since that the pair's choice (`shelf_build`) does not leave out.
    A book or video the choice took in or out is not counted: the pair's page says that the pack does not follow the
    choice yet (a0.8.3).  [] where nothing moved or the pack was built before it recorded what it read."""
    try:
        read = json.loads(meta.get("shelf_read") or "null")
    except ValueError:
        read = None
    if not isinstance(read, dict):
        return []
    try:
        titles = json.loads(meta.get("shelf") or "{}") or {}
    except ValueError:
        titles = {}
    try:
        was_off = json.loads(meta.get("shelf_off") or "{}") or {}
    except ValueError:
        was_off = {}
    moved = []
    for topic in sorted(set(read) | set(now)):
        a, b = read.get(topic), now.get(topic)
        if a is None and (topic in was_off or shelf_left_out(choice, topic)):
            continue                       # left out at the build, or by the choice now: the choice's own line
        if a is not None and b is not None and a[:2] == b[:2]:
            continue
        moved.append((b or [None, None, None])[2] or titles.get(topic) or topic.partition(":")[2])
    return moved


def create(path):
    """A new, empty pack (the builder's start, and the tests' fixtures)."""
    d = os.path.dirname(os.path.abspath(path))
    if d:
        os.makedirs(d, exist_ok=True)
    if os.path.exists(path):
        os.unlink(path)
    c = sqlite3.connect(path)
    # DERIVED AND BUILT BESIDE THE OLD ONE: a pack cut short by a crash is
    # thrown away and built again, so nothing is waited for on the disk --
    # each CREATE of the schema was a sync of its own, seconds on a slow card.
    c.execute("PRAGMA synchronous = OFF")
    c.executescript(SCHEMA)
    c.execute("INSERT INTO meta VALUES ('format', ?)", (str(PACK_FORMAT),))
    c.execute("INSERT INTO meta VALUES ('rules', ?)", (str(PACK_RULES),))
    return c


def rules_of(meta):
    """The rules a pack was built by (PACK_RULES), from its meta: 0 for a pack built before they were counted."""
    try:
        return int((meta or {}).get("rules") or 0)
    except (TypeError, ValueError):
        return 0


def _written_would_change(meta):
    """Rules 7 matter to a pack only where building it again would change it: a written rule that reads the files is
    on, and its pair has a file (a0.8.7, the coordinator's ruling of 2026-12-26: a French deck, or any deck while both
    rules are off, is not behind for them)."""
    if not (RULE_WRITTEN_SENSES or RULE_WRITTEN_UNITS):
        return False
    try:
        import writtensource                                  # noqa: E402
        return bool(writtensource.path_for((meta or {}).get("lang") or "", (meta or {}).get("gloss") or "en"))
    except Exception:                                         # noqa: BLE001 -- no source: nothing to change
        return False


def _spoken_would_change(meta):
    """Rules 8 matter only to a pack of a language the spoken pass has rules for (RULE_SPOKEN_NAMED)."""
    if not (RULE_SPOKEN_CANDIDATE and RULE_SPOKEN_NAMED):
        return False
    try:
        import languages                                      # noqa: E402
        import lookup                                         # noqa: E402
        import spoken                                         # noqa: E402
        return bool(spoken.rules(lookup, languages.get((meta or {}).get("lang") or "")))
    except Exception:                                         # noqa: BLE001 -- a language not here: nothing to change
        return False


def rules_lacked(meta):
    """"" for a pack built by this version's rules, else why it is old, in words: "it was built before Parseh
    kept each sentence to the meaning its translation gives, and before Parseh's a0.8.3 rules for ..." --
    one clause per rules number it lacks (RULES_LACKED).  Read from the pack's own meta, so a pack carried by
    sync (wordjobs.install keeps the maker's meta) says it as well as the one built here."""
    have = rules_of(meta)
    # (a rules number whose rule changes a pack only in some cases says so only there: RULES_GATED)
    lack = [RULES_LACKED[n] for n in sorted(RULES_LACKED) if have < n <= PACK_RULES
            and (n not in RULES_GATED or RULES_GATED[n](meta))]
    return ("it was built " + ", and ".join(lack)) if lack else ""


def spans(pack, sent_id, at=None, length=None):
    """[(at, len)] in the sentence's `src`, in order: every piece of the card's word(s) in the sentence.  A
    sentence of an expression whose pieces stand apart or are written as words of their own (دوستت دارم,
    "ruft ... an") has a row per piece in `span`; any other sentence, and every sentence of a pack built
    before the table, is the one piece (`at`, `len`)."""
    try:
        got = [(a, n) for a, n in pack.execute("SELECT at, len FROM span WHERE sent = ? ORDER BY at", (sent_id,))]
    except sqlite3.Error:
        got = []
    return got or ([(at, length)] if at is not None else [])


def available(code, gloss):
    return os.path.isfile(path_for(code, gloss))


def _ro(path):
    """A database opened for reading only: the builder never writes into the
    corpus or the dictionary it reads, and on a device they may be another
    process's files."""
    c = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(os.path.abspath(path)),
                        uri=True, check_same_thread=False)
    return c


def _tables(c):
    return {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def _cols(c, table):
    try:
        return {r[1] for r in c.execute("PRAGMA table_info(%s)" % table)}
    except sqlite3.Error:
        return set()


def open(code, gloss):                                     # noqa: A001 -- the contract's name
    """The pack, read-only, or None where there is none (or it is of another
    format, which is built again and never read)."""
    path = path_for(code, gloss)
    if not os.path.isfile(path):
        return None
    try:
        c = _ro(path)
        c.row_factory = sqlite3.Row
        row = c.execute("SELECT value FROM meta WHERE key='format'").fetchone()
    except sqlite3.Error:
        return None
    if not row or row[0] != str(PACK_FORMAT):
        c.close()
        return None
    return c


def about(code, gloss):
    """What the pack says about itself: its meta, `bands` and `has` decoded,
    and how many words and sentences it holds.  {} where there is none."""
    c = open(code, gloss)
    if c is None:
        return {}
    try:
        out = {r[0]: r[1] for r in c.execute("SELECT key, value FROM meta")}
        for k in ("bands", "has", "lengths"):
            try:
                out[k] = json.loads(out.get(k) or "null")
            except ValueError:
                out[k] = None
        out["words"] = c.execute("SELECT COUNT(*) FROM word").fetchone()[0]
        out["sentences"] = c.execute("SELECT COUNT(*) FROM sent").fetchone()[0]
        out["path"] = path_for(code, gloss)
        out["size"] = os.path.getsize(out["path"])
        return out
    except sqlite3.Error:
        return {}
    finally:
        c.close()


# ------------------------------------------------------------------ building
class _Word:
    """One word while the pack is being built."""
    __slots__ = ("key", "head", "pos", "entries", "count", "rank", "level", "multi",
                 "forms", "pool", "in_pool", "freq", "pivot_finds")

    def __init__(self, key, head):
        self.key, self.head = key, head
        self.pos = ""
        self.entries = []
        self.count = 0
        self.rank = self.level = 0
        self.multi = 0
        self.forms = set()
        self.pool = []
        self.in_pool = set()        # the `dup` of each sentence in the pool (push)
        self.freq = None
        self.pivot_finds = 0        # a compound's finds in the pivoted pairs (multis, a0.8.4)


# What a form table's note says about a form nobody writes today: such a
# reading of a spelling loses to a living one (`sono` is essere, not the
# Latinate poetic `sono` of sonare).
# A form row that is the headword's ABBREVIATION is a spelling that happens to be another word in running
# text: Italian `ad` (to, before a vowel) is amministratore delegato's initialism, `c` (the elided c' of c'è)
# cavallo's and `l` (l'anno) lira's, German `km` Kaltmiete's; grouped, lira and cavallo ranked among the forty
# commonest Italian words (lane Q, a frequency list ranks a word by its best form).  Such rows group nothing.
_ABBREV_NOTE = re.compile(r"\b(abbreviation|initialism|acronym)\b", re.I)
def _a_symbol(form, head, note):
    """An abbreviation or a symbol Wiktionary files as a plain "alternative" form: a third of its
    headword's length or less (mr of milliroentgen, ne of Neuchâtel, so of Solothurn, dr of Doktor).
    Measured over ten languages' dictionaries and corpora: every such row was one; Mr. was level 1's
    "milliroentgen" in every English pack.  A headword of several words (any more) is not one."""
    return (bool(note) and "alternative" in note and " " not in head and "-" not in head
            and 3 * len(form) <= len(head))


# an entry's meaning that is only another word's spelling or form (spelling_pages): "nuqtaless form of ज़रूरत
# (zarūrat)", "alternative spelling of colour", "preconsonantal masculine singular form of bello"; a
# person's female form is a word apart (Gattin, "female form of Gatte")
_SPELLING_ONLY = re.compile(r"^([^()]*?\b)?(?:form|spelling)\s+of\s+(\S+)\s*(?:\([^()]*\))?\s*[.;:]?$", re.I)
# ... and a page that is only an inflected form of another word (a0.8.11), said in grammar's words alone: Japanese いた "past
# tense and perfective aspect of いる", くれ "imperfective and stem (or continuative) forms of くれる", している "-te iru form of する:
# is doing", Turkish dilinde "second-person singular (“your”) possessive form of dil in the locative case".  Each was a word
# of the deck, its "meaning" to be typed.  A participle or a plural is not in the list: it is often a word of its own.
RULE_FORM_PAGE = True
_FORM_ONLY = re.compile(r"^((?:[^();:]|\([^()]*\))+?)\s+of\s+(\S+?)\s*(?:\([^()]*\))?\s*(?:\bin the [a-z]+(?: and [a-z]+)?(?: case)?)?"
                        r"\s*(?::\s[^;]*)?[.;:]?$", re.I)
_FORM_WORDS = frozenset(("first-person second-person third-person singular plural possessive past present future tense "
                         "perfective imperfective aspect and stem polite hypothetical imperative volitional conditional "
                         "subjunctive indicative conjugation form forms -te iru negative").split())

_FORM_WORDS_WEAK = frozenset(("singular", "plural", "past", "present", "future", "and", "indicative", "imperative", "negative",
                              "polite", "possessive", "hypothetical", "conditional", "stem", "-te"))


def _only_a_form(line):
    """The word a dictionary's line says this is a form of, where it says nothing else (_FORM_ONLY); ''."""
    m = _FORM_ONLY.match(line) if RULE_FORM_PAGE else None
    said = {x.lower() for x in re.split(r"[\s/,]+", _PAREN_RE.sub(" ", m.group(1))) if x} if m else ()
    # ("plural of Madam", "Indicative of wrenching": one such word alone says too little)
    return m.group(2) if said and said <= _FORM_WORDS and said - _FORM_WORDS_WEAK else ""


# 3.7: the meanings that keep an interjection, read against the dictionary's English meaning whatever the
# gloss (hola, ciao, adeu, はい), and against the word itself in an English pack; and the Chinese dictionary's
# characters that are an interjection's (嗯 "Used as an interjection to express doubt")
_SOCIAL = frozenset(("hello", "hi", "goodbye", "good-bye", "good bye", "bye", "thanks", "thank you", "please",
                     "sorry", "excuse me", "yes", "no", "welcome", "you're welcome", "congratulations", "cheers",
                     "good morning", "good evening", "good night", "goodnight", "good-night",
                     "ok", "okay", "all right", "alright"))
def _social_tail(text):
    """A usage note that ends in a social word's gloss is that gloss (Persian باشه "Used to indicate
    acknowledgement or acceptance. OK" is "OK", and not its other page's "sparrowhawk"); any other line as
    it is."""
    if _USAGE.match(text.strip()) and ". " in text:
        tail = text.rsplit(". ", 1)[1].strip(" \t!?.\"'“”")
        if tail.lower() in _SOCIAL:
            return tail
    return text


_INTJ_CHARACTER = re.compile(r"^(used as an? (initial |final )?interjection|interjection\b)", re.I)
_PERSON_FORM = re.compile(r"\b(female|male|feminine|masculine|diminutive|augmentative)\b", re.I)
# a form row that is another word standing in for a paradigm (English able, "participle present suppletive"
# of can): no reading of the form for contest()
_SUPPLETIVE = re.compile(r"\bsuppletive\b", re.I)
# a form row of a gloss word that is no inflection a translation writes (gloss_forms)
_NOT_INFLECTED = re.compile(r"\b(humorous|internet|pronunciation|spelling|dialect\w*|nonstandard|colloquial|"
                            r"informal|slang|contraction|romanization|uk|us|scotland)\b", re.I)
_STALE_NOTE = re.compile(r"\b(archaic|obsolete|poetic|latinism|dated|rare|alternative|"
                         r"misspelling|nonstandard|eye dialect|apocopic|literary)\b", re.I)
# Entries that are not vocabulary to study: a kanji's own entry, an affix.
_NOT_WORDS = frozenset(("character", "syllable", "prefix", "suffix", "interfix", "infix", "symbol",
                        "punct", "abbrev", "romanization", "circumfix"))
# A PAGE THAT ONLY NAMES A LETTER ("The name of the Latin script letter V/v.") is a letter's page, as a "character" one is,
# where the word has another: Turkish ve "and", the fourth commonest word, was headed by it (Spanish de, Persian بی)
RULE_LETTER_PAGE = True
RULE_USAGE_FIRST = True             # a particle whose first line is a note on its use, and no meaning of it common (grammatical)
USAGE_FIRST_N = 3                   # the sentences a later meaning of it needs
_LETTER_PAGE = re.compile(r"\bname of the\b[^;,]*\bletter\b", re.I)
# the apostrophes a contraction is written with (contraction_pieces)
_APOSTROPHES = re.compile("[\'\u2019\u2018\u02bc]")
_SENT_END = re.compile(r"[.!?。！？؟…]+[\"'”’»)\]」』]*\s*$")
_ARTICLES = frozenset(("a", "an", "the"))
# grammatical(): the parts of speech that are grammar, the content ones, and the
# gloss languages' own articles and prepositions (a translation that is one of
# them is no meaning to learn)
_GRAMMAR_POS = frozenset(("prep", "postp", "particle", "contraction"))
# THE CLOSED CLASSES WHOSE LINES MAY NAME A SMALL WORD of the gloss language (the function-words brief A): a
# preposition, a postposition, a conjunction, a determiner or article, a pronoun, a particle, an auxiliary
_CLOSED_LINE_POS = frozenset(("prep", "postp", "conj", "det", "article", "pron", "particle", "aux", "contraction"))
_CONTENT_POS = frozenset(("noun", "verb", "adj", "adv", "num", "pron"))


def _content_line(pos):
    """Is a dictionary line of this part of speech a meaning to learn rather than grammar's (3.1)?  Every
    part of speech but grammar's and a conjunction's: out's only table in the English dictionary is the
    interjection's, fuori, which is what its sentences say."""
    return bool(pos) and pos not in _GRAMMAR_POS and pos not in ("article", "conj")


# grammar's word classes, whose forms contest() leaves to the dictionary's order
_CLOSED_POS = frozenset(("pron", "det", "article", "prep", "postp", "conj", "particle", "contraction"))
_GLUE = {"en": frozenset(("a", "an", "the", "of", "to", "in", "on", "at", "by", "for", "with", "from", "than",
                          "as", "about", "into", "onto", "upon", "per", "via")),
         # the gloss languages an English pack is glossed in, now that Wiktionary's translation tables
         # name its prepositions' translations (C10): "into" is no word to learn as in or di
         "it": frozenset(("il", "lo", "la", "i", "gli", "le", "l", "un", "uno", "una", "di", "a", "da", "in",
                          "con", "su", "per", "tra", "fra", "del", "della", "al", "alla", "nel", "nella")),
         "de": frozenset(("der", "die", "das", "den", "dem", "des", "ein", "eine", "einen", "einem", "einer",
                          "von", "zu", "in", "an", "auf", "mit", "bei", "aus", "nach", "um", "für", "im", "am",
                          "zum", "zur", "vom")),
         "fa": frozenset(("از", "به", "در", "با", "را", "برای", "تا", "بر", "که")),
         "ja": frozenset(("の", "に", "を", "は", "が", "で", "と", "へ", "から", "まで", "より"))}
GRAMMAR_RANK = 100
# lead_with_gloss() (4.1 of the improvements brief, the owner's decision of 2026-12-04): a closed-class
# word, and every word under GRAMMAR_RANK, is shown by the dictionary's gloss first.  Its sentences hold
# its translation among the gloss language's commonest words (und is "and", which every English
# sentence has), so the corpus cannot name it, and what the corpus named led: und "between", و "number",
# یک "boy", English "and" in Italian `andare`.
# backward_senses(): the line its one sense stands on, past any entry's own (a translation's dict_sense)
BACKWARD_LINE = 1000
_CLOSED_POS = frozenset(("conj", "pron", "det", "num", "particle"))
# base_entries(): a form row that is a spelling (d of the: "pronunciation-spelling"; d of dick: a
# clipping) is no inflection, and its headword's tables are not the form's meaning
_SPELLING_NOTE = re.compile(r"\b(spelling|clipping|slang|contraction)\b", re.I)
GLOSS_LEAD_RANK = GRAMMAR_RANK
# lead_with_gloss(): what the sentences must hold for a gloss none of them writes to give up the lead: two
# of them under another of the dictionary's translations (en-ja go: 行く in 3, en-ja get: もらう in 2; hi
# कर: "tax" in 1 of 33 is not), or a third of them under one only the corpus names (en-fa just: فقط in 11
# of its 22, oh: اوه in 1 of 2; en-de is: "tun" in 6 of 32, a stray from "do" questions, is not)
GLOSS_YIELDS_MIN = 2
GLOSS_YIELDS_SHARE = 1 / 3
# "connecting two clauses: and": Wiktionary explains a function word first and gives its gloss after the
# colon; a gloss that short is the gloss (first_gloss, closed-class words only)
_AFTER_COLON = re.compile(r"^(.*\S)\s*:\s+(\S.*)$")
# A sense the door holds back unless the sentences use it, besides lookup's marked tiers: a
# colloquial one, and one of a place (wiktextract's tags name it with a capital: Switzerland,
# Tuscany) -- zucchino's "German-speaking Swiss" is both
_MARKED_HERE = re.compile(r"\b(colloquial|informal)\b|(^|[,\s])[A-Z][a-z]")
# a line of a dialect, a region or a past state of the language (closed_lines): a place's name among its tags too
_DIALECT_TAG = re.compile(r"\b(dialectal|dialect|regional|archaic|obsolete|historical)\b|(^|[,\s])[A-Z][a-z]")
_KANA = re.compile(r"^[\u3040-\u30ff]+$")
# explained(): the commonest words name everything ("a", "essere") and explain nothing away
EXPLAIN_RANK = 100
_PAREN_RE = re.compile(r"\([^()]*\)")


def _tagset(line_tags):
    """A sense line's tags (entry.sense_tags, one line of it) as a set, lower case."""
    return {x.strip().lower() for x in (line_tags or "").split(",") if x.strip()}


def _gloss_items(text):
    """The items of a gloss or a sense line as the vulgar check compares them: cut at "," and ";", brackets out,
    lower case, without the marks around them."""
    return [x for x in (" ".join(p.strip(" .:").split()).lower()
                        for p in re.split(r"[,;]", _PAREN_RE.sub(" ", text or ""))) if x]
# "compound of the infinitive inviare with le", "compound of date, the second-person plural imperative
# form of dare, with mi": the base word, whose meaning the compound has (wiktextract's Italian clitics)
_COMPOUND = re.compile(r"^compound of .*?(?:infinitive|form of|gerund|participle)\s+([^\s,]+)", re.I)
_USAGE = re.compile(r"(Used|Denotes|Forms|Expresses|Indicates|Introduces|Marks|Follows|Precedes|Placed|"
                    r"Attached|Refers|Shows|Signals|Emphasizes|Emphasises|"
                    r"Alternative|Synonym|Abbreviation|Initialism|Clipping|Plural|"
                    r"Feminine|Masculine|Diminutive)\b")
_TEX_MACRO = re.compile(r"\\[a-zA-Z]+\*?")
# a dictionary's part of speech -> the prefix of WordNet's classes for it
_LEXNAME_POS = {"noun": "noun", "verb": "verb", "adj": "adj", "adjective": "adj", "adv": "adv",
                "adverb": "adv"}
_GENERIC_LEXNAMES = frozenset(("noun.Tops", "adj.all", "adj.pert", "adv.all", "adj.ppl",
                               "verb.stative"))


class _Toks(list):
    """A sentence's folded words, and the sentence (_Builder.sent_toks)."""
    src = None


class _Idx(list):
    """A compound's pieces, the indexes of its words; `sure` where the reading is (_Builder.cpd_read)."""
    sure = False


class _Placing:
    """WHERE A WORD STANDS IN A SENTENCE, how hard the sentence is for it and which of a book's chunks it takes: what the
    builder asks of a corpus's words, and the own file (lib/wordown.py) of a finished pack's tables.  Whoever has these
    gives `L`, `lookup`, `lens`, `flevel`, `frank`, `form_key`, `names`, `apart`, `_char_cache` and `_fold_cache`."""

    def lost(self, key, step, n=1):
        """A sentence of `key`'s turned away by `step` (one of STEPS): counted for a measurement only."""
        if self.why is not None and key is not None:
            self.why[key][step] += n

    def fold(self, w):
        got = self._fold_cache.get(w)
        if got is None:
            lk = self.lookup
            got = lk._fold(lk._bare(w, self.L), self.L)
            if len(self._fold_cache) < 300000:
                self._fold_cache[w] = got
        return got

    def fold_head(self, head):
        if self.L.spaced and " " in head.strip():
            return " ".join(x for x in (self.fold(p) for p in head.split()) if x)
        return self.fold(head)

    def locate(self, src, form, seq=None, forms=None, start=0):
        """(at, len) of `form` (folded) in `src`, as written; None where it
        is not there.  In a spaced language on word edges.  In an unspaced
        one by the sentence's own pieces (`seq`, its folded words in the order
        they first appear, as the index holds them): walking them in order
        finds `は` where it is a word and not inside `はな`.  `forms`
        instead of `form`: the first of any of them.  `start`: not before
        that character of `src` (an expression's next piece)."""
        chars, idx = [], []
        lk, L, cc = self.lookup, self.L, self._char_cache
        for i, ch in enumerate(src):
            f = cc.get(ch)
            if f is None:
                f = cc[ch] = lk._fold(ch, L)
            for x in f:
                chars.append(x)
                idx.append(i)
        folded = "".join(chars)
        keeps = lk._keeps
        if not L.spaced and seq and form:
            cursor = 0
            for p in seq:
                j = folded.find(p, cursor)
                if j < 0:
                    break
                if p == form:
                    return idx[j], idx[j + len(p) - 1] + 1 - idx[j]
                cursor = j + len(p)
        # nothing empty is looked for: a word with no forms (`place`'s second try passes w.forms) put None here,
        # and sorting it by length stopped the whole build (de-en, every outside collection ticked: a0.8.2)
        want = {f for f in (forms or (form,)) if f}
        # a word the sentence writes in two (Persian's می کنم, کتاب ها) is found as written: the joined form
        # the pack holds stands for its spellings with the space
        for x in list(want):
            want |= self.apart.get(x, set())
        for f in sorted(want, key=lambda x: (-len(x), x)):
            if not f:
                continue
            at = 0
            while True:
                j = folded.find(f, at)
                if j < 0:
                    break
                at = j + 1
                a, b = idx[j], idx[j + len(f) - 1] + 1
                if a < start:
                    continue
                if L.spaced:
                    # on a word's edge: no letter of a longer word beside it.  A mark that folds
                    # away (Persian's tanvin in کاملاً, which is کاملا folded) is no other letter:
                    # read as one, it lost کاملا, معمولا, واقعا every sentence they were in
                    ok = True
                    k = a - 1
                    while k >= 0 and not src[k].isspace():
                        if cc[src[k]] and keeps(src[k]):
                            ok = False
                            break
                        k -= 1
                    k = b
                    while ok and k < len(src) and not src[k].isspace():
                        if cc[src[k]] and keeps(src[k]):
                            ok = False
                            break
                        k += 1
                    if not ok:
                        continue
                return a, b - a
        return None

    def _join_rules(self):
        """The language's `join_next` (lookup._join_rule: Persian's می and
        نمی before a verb, with the part of speech the two must make) and the
        endings its spoken pass reads with the word before them
        (`spoken.join.suffix_words`: ها, های, هایم ... and the copula's
        ام, ای, اند written apart: کتاب ها is کتابها, as the reader shows it)."""
        L, lk = self.L, self.lookup
        if not L.spaced:
            return None, frozenset()
        cached = self.__dict__.get("_join_rules_got")
        if cached is not None:
            return cached
        R = lk.rules(L)
        sp = R.get("spoken") or {}
        suf = (sp.get("join") or {}).get("suffix_words") or ()
        nxt = lk._join_rule(L)
        if RULE_PREFIX_APART:
            # THE SAME WORDS IN THE LETTERS THE SPOKEN PASS CLEANS (C): «مي کنم» in the Arabic yeh is «می کنم» to the
            # reader, and was می "wine" in the pack (`_reader_joins` reads the two then)
            back = {}
            for bad, good in ((sp.get("clean") or {}).get("map") or {}).items():
                if len(bad) == 1 and len(good) == 1:
                    back.setdefault(good, []).append(bad)

            def spellings(w):
                out = {w}
                for good, bads in back.items():
                    for x in list(out):
                        if good in x:
                            out |= {x.replace(good, b) for b in bads}
                return out
            if nxt and nxt[0]:
                nxt = (frozenset(v for w in nxt[0] for v in spellings(w)),) + tuple(nxt[1:])
            suf = [v for w in suf for v in spellings(w)]
        got = nxt, frozenset(x for x in (lk._fold(w, L) for w in suf) if x)
        self._join_rules_got = got
        return got

    def score(self, others_ranks, nwords):
        """Lower is better: other words commoner, a middling length."""
        if others_ranks:
            s = sum(math.log(1 + r) for r in others_ranks) / len(others_ranks)
        else:
            s = 0.0
        lo, hi = self.lens["mid"]
        s += 0.15 * max(0, nwords - hi) + 0.1 * max(0, lo - nwords)
        if nwords < self.lens["min"]:
            s += 4.0
        return s

    def level_of_words(self, ws, w):
        """(sentence level, others' ranks, others' keys) of a sentence's words."""
        mine = w.forms
        top, ranks, keys = 0, [], []
        for f in ws:
            if f in mine:
                continue
            top = max(top, self.flevel.get(f, LEVELS))
            ranks.append(self.frank.get(f, 1 << 20))
            keys.append(self.form_key.get(f, f))
        return max(top, w.level), ranks, keys

    def harder(self, ws, w):
        """The words of a sentence harder than w's band, where they are few enough to
        gloss (HELP_WORDS) and each a word of the pack; () otherwise.  For the scarce
        sources (examples, chunks), which a harder word never kept out: their help
        is only offered, never a condition."""
        hard = tuple(f for f in dict.fromkeys(ws)
                     if f not in w.forms and self.flevel.get(f, LEVELS) > w.level)
        if len(hard) > HELP_WORDS or any(self.form_key.get(f) is None for f in hard):
            return ()
        return hard

    def others_of(self, s, w):
        if "words" in s:
            ws = s["words"]
        elif s.get("first", -1) >= 0:
            ws = self.joined(s["pid"], [r[0] for r in self.c.execute(
                "SELECT word FROM tok WHERE rowid >= ? AND rowid < ? AND pair_id = ?",
                (s["first"], s["first"] + s["n"], s["pid"]))], w)
        else:
            ws = [x for x in (self.fold(t) for t in s["src"].split()) if x]
        out, seen = [], set()
        skip = set(s["form_f"]) if isinstance(s["form_f"], tuple) else (
            set(s["form_f"].split()) if w.multi else ())
        for f in ws:
            if f in w.forms or f in skip:
                continue
            k = self.form_key.get(f, f)
            if k != w.key and k not in seen and f not in self.names:
                seen.add(k)
                out.append(k)
        return out

    def en_helper_here(self, s):
        """Is the word, in an English sentence of the language learned, a helper of the verb after it?"""
        f = s.get("form_f")
        if not isinstance(f, str) or f not in ("be", "is", "am", "are", "was", "were", "been", "being", "have",
                                               "has", "had", "having", "do", "does", "did"):
            return False
        words = self.ws.en_words(s["src"])
        return any(x == f and self.ws.en_helper(words, i) for i, x in enumerate(words))

    def name_here(self, s, w):
        """Is the word, where this sentence has it, part of a name (fixes.md 26, RULE_NAME_PER_SENTENCE)?  In a
        script with capitals: written with a capital in mid-sentence where the word is written small (Ester, a
        verb's form, in "Margarita Ester Zavala"), or standing beside a word written with a capital in
        mid-sentence, the three carried over unchanged into the translation ("Rio Grande do Norte").  A German
        noun, a pronoun and an expression are not judged."""
        if w is None or w.multi or self.L.re_chars is not None or not any(ch.lower() != ch.upper() for ch in w.key):
            return False
        src, at, n = s["src"], s.get("at", -1), s.get("len", 0)
        if at < 0 or not n or (w.pos or "") in ("pron", "name"):
            return False
        if w.head[:1] != w.head[:1].lower():
            return False
        form = src[at:at + n]
        before = src[:at].rstrip()

        def mid(text_before):
            t = text_before.rstrip()
            return bool(t) and not _SENT_END.search(t) and t[-1] not in "\"'“«:—-("

        if form[:1] != form[:1].lower() and mid(before) and not (self.L.noun_capitals and w.pos == "noun"):
            return True
        dst = s.get("dst") or ""
        if not dst:
            return False
        left = re.search(r"(\S+)\s+$", src[:at])
        right = re.match(r"\s+(\S+)", src[at + n:])
        for nb, phrase, nb_at in ((left, (left.group(1) + " " + form) if left else "", left.start(1) if left else 0),
                                  (right, (form + " " + right.group(1)) if right else "", at + n)):
            if nb is None:
                continue
            word = nb.group(1)
            if word[:1] != word[:1].lower() and mid(src[:nb_at] if nb is left else src[:at]) \
                    and re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", dst):
                return True
        return False

    def place(self, s, w):
        """Where the word stands in the sentence, as the sentence writes it
        (the answer): s["at"], s["len"], s["form"].  False where it cannot be
        found, and the sentence is not used."""
        if "words" not in s and s.get("first", -1) >= 0:
            s["words"] = self.joined(s["pid"], [r[0] for r in self.c.execute(
                "SELECT word FROM tok WHERE rowid >= ? AND rowid < ? AND pair_id = ?",
                (s["first"], s["first"] + s["n"], s["pid"]))], w)
        s["span"] = []
        if isinstance(s["form_f"], tuple):
            # AN EXPRESSION WHOSE PIECES STAND APART ("ruft dich morgen an"): each piece where it stands, in
            # order; the card's place (`at`, `len`, `form`, what a cloze asks) is the first piece, and `span`
            # every piece, which the study page marks
            start = 0
            for p in s["form_f"]:
                got = self.locate(s["src"], p, s.get("words"), start=start)
                if got is None:
                    return False
                s["span"].append(got)
                start = got[0] + got[1]
            got = s["span"][0]
        else:
            got = self.locate(s["src"], s["form_f"], s.get("words"))
            if got is None:
                got = self.locate(s["src"], None, None, w.forms)
            if got is None:
                return False
            if w.multi and self.L.spaced and " " in s["form_f"]:
                # an expression written together (باز شد, دوستت دارم): one place, and each of its words a piece
                start = got[0]
                for p in s["form_f"].split():
                    at = self.locate(s["src"], p, s.get("words"), start=start)
                    if at is None or at[0] >= got[0] + got[1]:
                        s["span"] = []
                        break
                    s["span"].append(at)
                    start = at[0] + at[1]
        s["at"], s["len"] = got
        s["form"] = s["src"][got[0]:got[0] + got[1]]
        # the harder words the study page glosses on a tap, where they stand: a sentence kept
        # for a commoner band only because of them is not used where one cannot be found
        s["help"] = []
        for f in s.get("hard") or ():
            at = self.locate(s["src"], f, s.get("words"))
            if at is None or (at[0] < s["at"] + s["len"] and s["at"] < at[0] + at[1]):
                if s.get("hard_optional"):
                    s["help"] = []
                    break
                return False
            s["help"].append({"key": self.form_key[f], "at": at[0], "len": at[1]})
        # a sentence with no translation: its harder word only the dictionary knows, glossed there (it
        # must be found), then every other word of the pack or the dictionary, each tapped for its
        # meaning where it can be found (one that cannot is simply not tappable)
        for f, g in s.get("help_dict") or ():
            at = self.locate(s["src"], f, s.get("words"))
            if at is None or (at[0] < s["at"] + s["len"] and s["at"] < at[0] + at[1]):
                return False
            s["help"].append({"key": f, "at": at[0], "len": at[1], "gloss": g})
        for f, g in s.get("help_dict_more") or ():
            at = self.locate(s["src"], f, s.get("words"))
            if at is None or (at[0] < s["at"] + s["len"] and s["at"] < at[0] + at[1]):
                continue
            s["help"].append({"key": f, "at": at[0], "len": at[1], "gloss": g})
        for f in s.get("help_more") or ():
            at = self.locate(s["src"], f, s.get("words"))
            if at is None or (at[0] < s["at"] + s["len"] and s["at"] < at[0] + at[1]) \
                    or any(h["at"] < at[0] + at[1] and at[0] < h["at"] + h["len"] for h in s["help"]):
                continue
            s["help"].append({"key": self.form_key[f], "at": at[0], "len": at[1]})
        if RULE_SOLO_ONE_HELP and s["source"] == SOURCE_SOLO and s["help"]:
            # no help on a form written with a capital in mid-sentence (a name: Tom is no tomcat) or on a word of a
            # closed class, whose card's first meaning is seldom the one the sentence uses (fixes.md 17)
            s["help"] = [h for h in s["help"] if not self.no_help_here(s["src"], h)]
        if s["span"]:
            # a piece of the expression is the card's own word, never a word tapped for its meaning
            pieces = s["span"]
            s["help"] = [h for h in s["help"] if not any(
                a < h["at"] + h["len"] and h["at"] < a + n for a, n in pieces)]
        s["help"].sort(key=lambda h: h["at"])
        return True

    def choose_own(self, chunks, w, kept):
        """A word's chunks of the shelf, beside the sentences `kept` (own books first, A2): up to OWN_KEEP; the best
        of each book or video before a second of any (a whole sentence first, then a long one, then the score);
        never one a kept sentence or another chunk already says (the same sentence, NEAR_DUP), nor one that cannot be
        placed or holds a name."""
        mn = self.lens["min"]
        dups = {k["dup"] for k in kept}
        srcs = {k["src"] for k in kept}
        bags = [frozenset(k.get("words") or ()) for k in kept]
        bags = [b for b in bags if b]
        by = {}
        for s in sorted(chunks, key=lambda s: (not s.get("whole"), s["n"] < mn, s["score"], s["ref"])):
            by.setdefault(s["ref"].rsplit(":", 1)[0], []).append(s)
        # round after round: each book's or video's next best, the books in the order of their best
        items = sorted(by.values(), key=lambda xs: (not xs[0].get("whole"), xs[0]["n"] < mn, xs[0]["score"],
                                                    xs[0]["ref"]))
        out = []
        rnd = 0
        while len(out) < OWN_KEEP and any(len(xs) > rnd for xs in items):
            for xs in items:
                if len(out) >= OWN_KEEP:
                    break
                if len(xs) <= rnd:
                    continue
                s = xs[rnd]
                if s["dup"] in dups or s["src"] in srcs:
                    self.lost(w.key, "same sentence again")
                    continue
                if not self.place(s, w):
                    self.lost(w.key, "not placed")
                    continue
                if RULE_NAME_PER_SENTENCE and self.name_here(s, w):
                    self.lost(w.key, "a name in this sentence")
                    continue
                bag = frozenset(s.get("words") or ())
                if bag and any(len(bag & b) >= NEAR_DUP * len(bag | b) for b in bags):
                    self.lost(w.key, "near-duplicate")
                    continue
                if bag:
                    bags.append(bag)
                dups.add(s["dup"])
                srcs.add(s["src"])
                out.append(s)
            rnd += 1
        return out


class _Builder(_Placing):
    blocked = frozenset()                  # fixes.md 29: set in run(); empty for a builder a test drives directly
    model_ids = None                                    # a0.8.5 D: the sentences the model aligns (None: any)
    scoring, model_meta, pivots_out = None, None, 0     # a0.8.5: no sentence model for a builder made without __init__

    def __init__(self, code, gloss, say, progress, cancel):
        import corpus                                         # noqa: E402
        import download                                       # noqa: E402
        import lookup                                         # noqa: E402
        import wordsense                                      # noqa: E402
        self.corpus, self.lookup, self.ws, self.download = corpus, lookup, wordsense, download
        self.L = languages.get_or_default(code)
        self.G = languages.get_or_default(gloss)
        self.say = say or (lambda *_a: None)
        self.meter = download.Meter(progress, cancel)
        self.cancel = cancel
        self.made_of = madeof.pack(self.L.key, self.G.code)                # what it is made with, as the build begins (lib/madeof.py)
        self.has = {}
        self.dsound = []                                      # (key, entry, source): rows of `dsound`
        self._sense_keys = {}
        self.own_trans = {}
        self.model, self.al = None, {}
        self.form_other = {}
        self.form_also = {}
        self.left_to_meaning, self.spanned = {}, 0        # keep_to_meaning's counts; sentences with a `span`
        self.line_pos, self.line_tier = {}, {}
        self.grammar_left_out = 0
        self.interjections_by_translation = 0
        self._fold_cache = {}
        self._char_cache = {}
        # the reader's affix rules and its joins (load_words): a form's headword through them, the pairs whose
        # words a join changes, and the joined forms' spellings with the space
        self.peeled, self._peel_cache, self._rh = {}, {}, {}
        self.rejoin, self.apart, self.join_entry = {}, {}, {}
        self.phrases = {}             # pair id -> [(a written head, its pieces)] (written_phrases)
        self.lk_conn = None
        # 2.1: the forms whose sentences were asked which word they are ({form: {key: hits}}), and those
        # given a word other than the dictionary's order gives them ({form: key})
        self.contested, self.regrouped = {}, {}
        self.spelled = {}
        # 2.2: {folded form: the capitalised word's entry} of a language that writes its nouns with a
        # capital, read sentence by sentence (split_by_case); 3.3: the forms that have a name's page
        self.case_split, self.name_pages, self.split_case = {}, set(), {}
        # forms that are no word of the pack (3.4 an affix's or a symbol's page only, 3.5 another script) and
        # the interjections left out (3.7)
        self.not_words, self.interjections = set(), set()
        self.left_why = {}            # form -> why it was left out on purpose (LEFT_OUT, table `leftout`)
        self.interjection_forms_kept = 0          # fixes.md 21: forms an interjection left that stay another word's
        self.lens = lengths_from({})          # Italian's, until the corpus's own are read
        self._early = {}
        self.why = TRACE
        # a0.8.4: the compounds of the pack (cpd_build), the alignment through English (bridge_pass) and what it
        # had (meta `bridge`), the pieces the caller could not get ({id: why}, build's `missing`)
        self._cpd_first, self._cpd_seqs, self._cpd_named, self._apart_rev = {}, {}, {}, {}
        self.cpd_seen = set()
        self.bridge, self.gx_en, self.en_by_src, self.en_by_dst = None, None, {}, {}
        self.bridge_meta, self.missing, self.bridged, self.bridged_sentences = {}, None, False, 0
        # a0.8.5, THE SENTENCE MODEL (lib/wordmodel.py, docs/words.md "The sentence model"): `sm_choice` is build's
        # `sentence_model` (False here: a builder a test drives directly is built without it); `scoring` the model's
        # scores and links with their stores, None without the model; a pair's band by its id (C), a pivoted pair's
        # score by its id (B), the bands' edges and the threshold; links asked ahead for a word's sentences (D)
        self.sm_choice, self.scoring, self.model_meta = False, None, None
        self.model_band, self.pivot_score, self.model_edges, self.threshold = {}, {}, None, None
        self.pivots_out, self.model_aligned, self.link_cache = 0, 0, {}

    # -- small tools ------------------------------------------------------
    def check(self):
        self.download.check(self.cancel)

    def words_of(self, text):
        # cut as the pair's index was (lib/corpus.py cut_rules): a pack's sentences meet the corpus's own words
        if not hasattr(self, "_cut"):
            self._cut = self.corpus.cut_rules(self.L.key, self.G.code)
        return self.corpus.words_of(self.L.code, text, cut=self._cut)

    def level_by_count(self, n):
        """The level of a form that is no word of the pack (a word the
        dictionary does not know): where its count would rank it."""
        import bisect
        # self.counts is ascending; how many words are commoner than n
        commoner = len(self.counts) - bisect.bisect_right(self.counts, n)
        return level_of(commoner + 1)

    # -- the build --------------------------------------------------------
    def run(self, out_path):
        L, G = self.L, self.G
        t0 = time.time()
        cpath = self.corpus.path_for(L.key, G.code)
        if not os.path.isfile(cpath):
            raise SystemExit("wordpack: there is no %s-%s corpus to build from"
                             % (L.key, G.code))
        self.c = _ro(cpath)
        cmeta = dict(self.c.execute("SELECT key, value FROM meta"))
        tabs = _tables(self.c)
        self.numbers = {"src_no", "dst_no"} <= _cols(self.c, "pair")
        self.pivots = {"pivot", "ptok"} <= tabs
        # the middle sentence's author came after the pivot table itself: a corpus built without the
        # column keeps working, and its middles are credited as "author not known" (None), never as
        # a sentence Tatoeba names nobody for ('')
        self.mid_by = self.pivots and "mid_by" in _cols(self.c, "pivot")
        # SENTENCES WITH NO TRANSLATION (corpus format 3): a corpus of an older format has none, and its
        # pack is built as before
        self.solo = {"solo", "stok"} <= tabs
        self.solo_need, self._dkey = {}, {}
        # PAIRS FROM OUTSIDE TATOEBA (lib/outside/, corpus `xpair`): merged with Tatoeba's for this build
        self.outside, self.x_offset, self.xgrp, self.x_piv, self.xcredit = False, 0, {}, False, {}
        # A SENTENCE A RULE REFUSES, RANKED LAST (the a0.8.3 fixes' rank before removal): {pair id: rule}, taken
        # by `choose` only while the word has fewer than three sentences (`low`)
        self.xlow = {}
        # WHAT EACH RULE OF THE a0.8.3 FIXES DID IN THIS BUILD, for a measurement (never written to the pack):
        # "sorter A" (a sentence left unsorted), "kept though ranked last: <rule>", ...
        self.rule_counts = collections.Counter()
        global RULE_COUNTS
        RULE_COUNTS = self.rule_counts
        self.blocked = blocked_sentences(L.code) if RULE_BLOCK_LIST else frozenset()
        if {"xpair", "xtok"} <= tabs and self.c.execute("SELECT 1 FROM xpair LIMIT 1").fetchone():
            self.merge_outside()
        if "coll" in tabs and "credit" in _cols(self.c, "coll"):
            for key, credit in self.c.execute("SELECT key, credit FROM main.coll WHERE credit != ''"):
                try:
                    self.xcredit[key] = json.loads(credit)
                except ValueError:
                    pass
        self.has.update(numbers=self.numbers, pivots=self.pivots, solo=self.solo)
        self.model_open()
        if self.scoring is None:
            step = [self.meter.share(a, b) for a, b in
                    ((0.0, 0.12), (0.12, 0.22), (0.22, 0.5), (0.5, 0.56), (0.56, 0.97))]
        else:
            # the model's two steps, scoring the pivoted pairs (B) and the pairs the words draw (C), are the long part
            step = [self.meter.share(a, b) for a, b in
                    ((0.12, 0.18), (0.18, 0.24), (0.24, 0.4), (0.4, 0.43), (0.62, 0.97), (0.0, 0.12), (0.43, 0.62))]
            self.pivot_check(step[5])

        self.say("  the gloss side of %s pairs" % cmeta.get("pairs", "?"))
        self.gloss_pass(step[0])
        self.say("  the words (%.0fs)" % (time.time() - t0))
        self.load_words(step[1])
        self.lengths()
        self.say("  %d words; reading the sentences of %d to %d words (%.0fs)" % (
            len(self.words), self.lens["short"], self.lens["max"], time.time() - t0))
        self.scan(step[2])
        if self.dict and L.spaced:
            self.say("  words of several words (%.0fs)" % (time.time() - t0))
            self.multis(step[3])
        if self.scoring is not None:
            self.rank_pass(step[6])
        self.load_helps()
        self.cpd_build()
        free = _available_mb()
        if free is not None and free < ALIGN_MIN_FREE_MB:
            # the model's tables take a few hundred megabytes: a device short of memory
            # builds as before alignment (has.aligned stays 0) rather than be stopped
            self.say("  which word went where: left out, %d MB free" % free)
            self.has["aligned"] = 0
        else:
            self.say("  which word went where (%.0fs)" % (time.time() - t0))
            self.align_pass()
        self.say("  choosing sentences (%.0fs)" % (time.time() - t0))
        part = out_path + ".part"
        self.out = create(part)
        try:
            self.per_word(step[4])
            self.alternatives()
            self.finish(cmeta)
            self.out.commit()
            self.out.execute("VACUUM")
            self.out.close()
            os.replace(part, out_path)
        except BaseException:
            try:
                self.out.close()
            except Exception:
                pass
            if os.path.isfile(part):
                os.unlink(part)
            raise
        finally:
            self.model_close()
            self.c.close()
            if self.tables is not None and self.tables is not self.dict:
                self.tables.close()
            if self.dict:
                self.dict.close()
            if self.__dict__.get("_gdict"):
                self._gdict.close()
        self.meter.end()
        return out_path

    def merge_outside(self):
        """THE PAIRS FROM OUTSIDE TATOEBA, MERGED FOR THIS BUILD.  The corpus keeps them in tables of their own
        (`xpair`, `xtok`), never in `pair`, so the reading help never shows one; the builder reads one `pair`
        and one `tok`.  So it makes temporary ones of the same names, which SQLite reads before the file's
        own: Tatoeba's rows as they are, then the outside ones with their ids moved past Tatoeba's
        (`x_offset`), each pair's words still one run of `tok` in pair order.  `df` gains their counts.  A
        Global Voices pair translated on both sides (`piv`) joins `pivot` instead: source 4.  The corpus file
        is not written (it is opened read-only); the temporary tables go with the connection.  A row of a
        collection corpus.PAIR_GROUPS does not name (one Words no longer uses) is never drawn."""
        c = self.c
        known = "p.coll IN (%s)" % ", ".join("'%s'" % k for k in sorted(self.corpus.PAIR_GROUPS))
        off = c.execute("SELECT COALESCE(MAX(id), 0) FROM main.pair").fetchone()[0]
        self.x_offset, self.outside = off, True
        nums = ", src_no, dst_no, src_by, dst_by" if self.numbers else ""
        c.execute("CREATE TEMP TABLE pair (id INTEGER PRIMARY KEY, src TEXT NOT NULL, dst TEXT NOT NULL, "
                  "src_no INTEGER, dst_no INTEGER, src_by TEXT, dst_by TEXT, coll TEXT, grp INTEGER, ref TEXT, "
                  "credit TEXT)")
        c.execute("INSERT INTO temp.pair (id, src, dst%s) SELECT id, src, dst%s FROM main.pair" % (nums, nums))
        c.execute("INSERT INTO temp.pair (id, src, dst, coll, grp, ref, credit) "
                  "SELECT id + ?, src, dst, coll, grp, ref, credit FROM main.xpair p WHERE piv = 0 AND " + known, (off,))
        c.execute("CREATE TEMP TABLE tok (word TEXT NOT NULL, pair_id INTEGER NOT NULL)")
        c.execute("INSERT INTO temp.tok (word, pair_id) SELECT word, pair_id FROM main.tok ORDER BY rowid")
        c.execute("INSERT INTO temp.tok (word, pair_id) SELECT t.word, t.xpair_id + ? FROM main.xtok t "
                  "JOIN main.xpair p ON p.id = t.xpair_id WHERE p.piv = 0 AND %s ORDER BY t.rowid" % known, (off,))
        c.execute("CREATE TEMP TABLE df (word TEXT PRIMARY KEY, n INTEGER NOT NULL)")
        c.execute("INSERT INTO temp.df SELECT word, n FROM main.df")
        c.execute("INSERT INTO temp.df (word, n) SELECT t.word, COUNT(*) FROM main.xtok t "
                  "JOIN main.xpair p ON p.id = t.xpair_id WHERE p.piv = 0 AND " + known + " GROUP BY t.word "
                  "ON CONFLICT(word) DO UPDATE SET n = n + excluded.n")
        self.mend_outside("pair")
        c.execute("CREATE INDEX temp.tok_ix ON tok(word)")
        # read from the build's own copy: mend_outside may have moved a pair to another group (fixes.md 2)
        self.xgrp = {pid: g for pid, g in c.execute("SELECT id, grp FROM temp.pair WHERE coll IS NOT NULL AND grp > 0")}
        if c.execute("SELECT 1 FROM main.xpair p WHERE piv = 1 AND %s LIMIT 1" % known).fetchone():
            poff = c.execute("SELECT COALESCE(MAX(id), 0) FROM main.pivot").fetchone()[0] if self.pivots else 0
            c.execute("CREATE TEMP TABLE pivot (id INTEGER PRIMARY KEY, src TEXT NOT NULL, dst TEXT NOT NULL, "
                      "src_no INTEGER, dst_no INTEGER, src_by TEXT, dst_by TEXT, via TEXT NOT NULL, mid TEXT NOT NULL, "
                      "mid_no INTEGER, routes INTEGER NOT NULL, mid_by TEXT, coll TEXT, grp INTEGER, ref TEXT, "
                      "credit TEXT)")
            c.execute("CREATE TEMP TABLE ptok (word TEXT NOT NULL, pivot_id INTEGER NOT NULL)")
            if self.pivots:
                c.execute("INSERT INTO temp.pivot (id, src, dst, src_no, dst_no, src_by, dst_by, via, mid, mid_no, "
                          "routes%s) SELECT id, src, dst, src_no, dst_no, src_by, dst_by, via, mid, mid_no, routes%s "
                          "FROM main.pivot" % ((", mid_by",) * 2 if self.mid_by else ("", "")))
                c.execute("INSERT INTO temp.ptok SELECT word, pivot_id FROM main.ptok ORDER BY rowid")
            c.execute("INSERT INTO temp.pivot (id, src, dst, via, mid, routes, coll, grp, ref, credit) "
                      "SELECT id + ?, src, dst, '', '', 1, coll, grp, ref, credit FROM main.xpair p WHERE piv = 1 "
                      "AND " + known,
                      (poff,))
            c.execute("INSERT INTO temp.ptok SELECT t.word, t.xpair_id + ? FROM main.xtok t "
                      "JOIN main.xpair p ON p.id = t.xpair_id WHERE p.piv = 1 AND %s ORDER BY t.rowid" % known, (poff,))
            c.execute("CREATE INDEX temp.ptok_ix ON ptok(word)")
            self.pivots, self.x_piv, self.mid_by = True, True, True
            self.mend_outside("pivot")

    def mend_outside(self, table):
        """WHAT A COLLECTION'S ROWS NEED BEFORE THEY ARE READ (the a0.8.3 fixes), on the build's temporary copy:
        the corpus file is never written, so a corpus fetched before a0.8.3 is mended as well as a new one.
          * CoVoST: a field wrapped in quotation marks is unquoted (fixes.md 22 `unquote`).
          * Global Voices: the split apostrophe of English ("haven’ t") is closed, and the sentence's words read
            again (fixes.md 20); a pair one of whose sides ends in a colon or a comma, a lead-in or a cut, is
            ranked last (RULE_GV_CUT, `xlow`).
          * CoVoST: the half whose studied side is CoVoST's translation (named by its ref) goes to a group of its
            own after everything written in the language (RULE_COVOST_RANK, corpus.COVOST_TRANSLATED_GROUP).
        `table` is "pair" (its words in `tok`, read again here) or "pivot" (read by its text, words_of)."""
        from outside import covost as _cov, globalvoices as _gv
        c = self.c
        fixes, retok, regroup = [], {}, []
        for pid, coll, src, dst, ref in c.execute(
                "SELECT id, coll, src, dst, ref FROM temp.%s WHERE coll IN ('covost', 'globalvoices')"
                % table).fetchall():
            if coll == "covost":
                s2, d2 = _cov.unquote(src), _cov.unquote(dst)
                if RULE_COVOST_RANK and _cov.studied_is_translation(self.L.code, self.G.code, ref):
                    regroup.append((self.corpus.COVOST_TRANSLATED_GROUP, pid))
            else:
                s2, d2 = _gv.close_apostrophe(src), _gv.close_apostrophe(dst)
                if RULE_GV_CUT and (_gv.cut_off(s2) or _gv.cut_off(d2)):
                    self.xlow[pid if table == "pair" else ("pivot", pid)] = "gv-cut"
            if (s2, d2) != (src, dst):
                fixes.append((s2, d2, pid))
                if table == "pair" and s2 != src:
                    retok[pid] = s2
        c.executemany("UPDATE temp.%s SET src = ?, dst = ? WHERE id = ?" % table, fixes)
        c.executemany("UPDATE temp.%s SET grp = ? WHERE id = ?" % table, regroup)
        if retok:
            c.execute("CREATE INDEX temp.tok_pair ON tok(pair_id)")     # (else each of them reads the whole table)
        for pid, text in retok.items():
            old = [w for (w,) in c.execute("SELECT word FROM temp.tok WHERE pair_id = ? ORDER BY rowid", (pid,))]
            new = self.words_of(text)
            if new == old:
                continue
            # the pair's words as one run again (scan reads a pair's words by its first rowid and their number)
            c.execute("DELETE FROM temp.tok WHERE pair_id = ?", (pid,))
            c.executemany("INSERT INTO temp.tok (word, pair_id) VALUES (?, ?)", [(w, pid) for w in new])
            c.executemany("UPDATE temp.df SET n = n - 1 WHERE word = ?", [(w,) for w in old])
            c.executemany("INSERT INTO temp.df (word, n) VALUES (?, 1) ON CONFLICT(word) DO UPDATE SET n = n + 1",
                          [(w,) for w in new])

    def outside_origin(self, coll, grp, credit, source, ref=""):
        """The origin of a pair from outside Tatoeba: its collection, group, licence and what it asks to be
        named (its own credit, else its collection's).  The a0.8.3 fixes (fixes.md 11): CoVoST's credit the
        right way round for the half whose studied side is its translation (named by the ref), and a Global
        Voices original no longer credited with the other side's translator -- mended here too, for a corpus
        fetched before."""
        try:
            extra = json.loads(credit) if credit else {}
        except ValueError:
            extra = {}
        if not extra:
            extra = self.xcredit.get(coll, {})
        if coll == "covost" and extra.get("credit"):
            from outside import covost as _cov
            import outside as _out
            extra = dict(extra, credit=_out.covost_credit(_cov.studied_is_translation(self.L.code, self.G.code, ref)))
        elif coll == "globalvoices" and source != "pivot" and extra.get("credit"):
            from outside import globalvoices as _gv
            extra = dict(extra, credit=_gv.mend_credit(extra["credit"]))
        o = {"source": source, "collection": coll, "group": grp or 0}
        for k in ("name", "credit", "link", "link_other", "cite", "licence"):
            if extra.get(k):
                o[k] = extra[k]
        return o

    def gloss_pass(self, at):
        """The gloss language's counts, for telling a translation from a word
        that is everywhere: one pass, no text kept.  Every translated sentence the pack
        draws from (E1, a0.8.4): the direct pairs, the outside collections' and the pivots'
        far ends; and the gloss language's function words from the largest corpus here
        that holds it (function_words)."""
        self.gx = self.ws.GlossIndex(self.G.code)
        total = self.c.execute("SELECT COUNT(*) FROM pair").fetchone()[0] or 1
        if RULE_FUNCTION_WORDS_WIDE and self.pivots:
            total += self.c.execute("SELECT COUNT(*) FROM pivot").fetchone()[0] or 0
        q = "SELECT dst FROM pair" + (" UNION ALL SELECT dst FROM pivot"
                                      if RULE_FUNCTION_WORDS_WIDE and self.pivots else "")
        for i, (dst,) in enumerate(self.c.execute(q)):
            if i % 5000 == 0:
                at(i / float(total))
            self.gx.add(dst)
        if RULE_FUNCTION_WORDS_WIDE:
            self.function_words_wide()

    def function_words_wide(self):
        """E1: the gloss language's FUNCTION_WORDS commonest words, counted on the largest corpus here that holds
        the language (on FUNCTION_SAMPLE of its sentences), where it is larger than this pair's; else this pair's
        own, where it is large enough (STOP_MIN_CORPUS); else wordpack._GLUE.  `has.function_words` says which."""
        G = self.G
        own = self.gx.n
        best, size = None, own
        try:
            names = os.listdir(self.corpus.CORPUS_DIR)
        except OSError:
            names = []
        for name in sorted(names):
            if not name.endswith(".db") or name.endswith(".words.db"):
                continue
            pair = name[:-3].split("-")
            if len(pair) != 2 or G.code not in (pair[0].split(".")[0], pair[1]):
                continue
            path = os.path.join(self.corpus.CORPUS_DIR, name)
            if os.path.abspath(path) == os.path.abspath(self.corpus.path_for(self.L.key, G.code)):
                continue
            try:
                c = _ro(path)
                n = int(dict(c.execute("SELECT key, value FROM meta")).get("pairs") or 0) or \
                    c.execute("SELECT COUNT(*) FROM pair").fetchone()[0]
                c.close()
            except (sqlite3.Error, ValueError):
                continue
            if n > size:
                best, size = (path, "src" if pair[0].split(".")[0] == G.code else "dst", name[:-3]), n
        words = None
        if best is not None:
            gx = self.ws.GlossIndex(G.code)
            c = _ro(best[0])
            try:
                for (t,) in c.execute("SELECT %s FROM pair LIMIT ?" % best[1], (FUNCTION_SAMPLE,)):
                    gx.add(t)
            finally:
                c.close()
            top = sorted(gx.df.items(), key=lambda kv: (-kv[1], kv[0]))[:self.ws.FUNCTION_WORDS]
            self.gx.wide = frozenset(k for k, _n in top)
            self.gx._stop = None
            self.has["function_words"] = best[2]
            return
        if own >= self.ws.STOP_MIN_CORPUS:
            self.has["function_words"] = "corpus"
            return
        # (not the language's frequency list: its commonest words are pronouns and verbs too, which a small pair's
        # sentences give as meanings -- English "he" is Persian او -- and nothing else here would)
        if _GLUE.get(G.code):
            words = sorted(_GLUE[G.code])
            self.has["function_words"] = "glue"
        if words:
            self.gx.set_function_words(words)

    def function_words(self):
        """The gloss language's function words: stop() and _GLUE's (E2)."""
        got = self.__dict__.get("_fw")
        if got is None:
            got = self._fw = self.gx.stop() | frozenset(
                k for k in (self.gx.fold(x) for x in _GLUE.get(self.G.code, ())) if k)
        return got

    def load_words(self, at):
        L, lk = self.L, self.lookup
        df = dict(self.c.execute("SELECT word, n FROM df"))
        if self.pivots:
            # a pivoted sentence is a sentence of the language too: its words
            # are words of the pack (Persian's rarer ones are only there)
            for f, n in self.c.execute("SELECT word, COUNT(DISTINCT pivot_id) FROM ptok GROUP BY word"):
                df[f] = df.get(f, 0) + n
        self.df = df
        dpath = lk.path_for(L.code)
        self.dict = _ro(dpath) if os.path.isfile(dpath) else None
        self.has["dictionary"] = bool(self.dict)
        self.has["multi"] = 0
        words = {}
        form_key = {}
        names = set()
        # A FORM IN ANOTHER SCRIPT IS NO WORD (3.5): the Chinese corpus's in, what, do, I, A are English in a
        # Chinese sentence.  In a sentence it counts as a name does: it makes none harder
        # (3.6) A FORM WITH NO LETTER is no word either: English 24/7 and 9/11 have pages, and are digits
        for f in df:
            if self.foreign(f) or not any(ch.isalpha() for ch in f):
                names.add(f)
                self.not_words.add(f)
                self.left_why[f] = "script"
        if self.dict is not None:
            dtabs = _tables(self.dict)
            self.has["examples"] = "example" in dtabs
            self.has["topics"] = "topic" in dtabs
            entries = {}                 # id -> (headword, pos)
            by_head = {}                 # folded headword -> [id]
            for eid, head, pos in self.dict.execute("SELECT id, headword, pos FROM entry"):
                entries[eid] = (head, pos)
                fh = self.fold_head(head)
                if fh:
                    by_head.setdefault(fh, []).append(eid)
            if RULE_LETTER_PAGE:
                for eid, sense in self.dict.execute(
                        "SELECT id, sense FROM entry WHERE pos = 'noun' AND sense LIKE '%name of the %letter%'").fetchall():
                    others = by_head.get(self.fold_head(entries[eid][0]), ())
                    if all(_LETTER_PAGE.search(x) for x in sense.split("\n") if x.strip()) and any(
                            entries[x][1] not in _NOT_WORDS and entries[x][1] != "name" for x in others if x != eid):
                        entries[eid] = (entries[eid][0], "character")
            self.written_heads(entries, by_head)
            at(0.3)
            self.entries, self.by_head = entries, by_head
            self.spelled = sp = self.spelling_pages()
            self.lk_conn = lk._conn(L.key)
            # words the text writes apart from the word they belong to, joined first: a join makes the
            # forms the matching below is asked about (میکنم from می کنم)
            self.joins(df)
            self.written_phrases(df)
            # what the text cut off a contraction (don t, didn\u2019 t, she\u2019 d) is no word (2.3)
            self.contraction_pieces(df, names)
            cands = {}                   # corpus form -> [(entry id, note)]
            # an entry that is only another word's spelling stands for that word (spelling_pages)
            for f, eid in ((f, ids) for f, ids in by_head.items() if f in df):
                cands.setdefault(f, []).extend((sp.get(e, e), "") for e in eid)
            for i, (form, eid, note) in enumerate(
                    self.dict.execute("SELECT form, entry_id, note FROM form")):
                if i % 50000 == 0:
                    self.check()
                f = self.fold(form)
                if f in df and eid in entries and not _ABBREV_NOTE.search(note or "") \
                        and not _a_symbol(f, entries[eid][0], note):
                    cands.setdefault(f, []).append((sp.get(eid, eid), note or ""))
            twin_rank = self.twin_pages(df, cands, entries, sp)
            if getattr(self, "written_units_of", None):
                # (b) A WRITTEN WORD ENTERS ONLY WHERE THE DICTIONARY HAS NEITHER ITS HEADWORD NOR IT AS A FORM: a
                # form of a dictionary's entry stays that entry's, by the pack's own rules
                for f, opts in cands.items():
                    if any(e > WRITTEN_ENTRY for e, _n in opts) and any(e <= WRITTEN_ENTRY for e, _n in opts):
                        cands[f] = [(e, n) for e, n in opts if e > WRITTEN_ENTRY]
                        self.written_units_of.pop(f, None)
                        self.rule_counts["written head: a dictionary's form"] += 1
            at(0.8)
            self._form_cands = cands              # (leave_out_interjections' fallback, fixes.md 21; dropped there)
            head_df = self.head_df
            for f, opts in cands.items():
                if f in self.not_words:
                    continue
                live = [(e, n) for e, n in opts if entries[e][1] not in _NOT_WORDS
                        and self.a_headword(entries[e][0])
                        and not (entries[e][1] == "num" and L.spaced and len(f) == 1 and f.isalpha())]
                if not live and L.spaced:
                    # ONLY AN AFFIX'S, A LETTER'S OR A SYMBOL'S PAGE (3.4): German de-, -al, -e, English -gate,
                    # Arabic ان "suffix" stood among the first words; in a spaced language such a form is no
                    # word of the pack, as a single letter that is only a letter's page was already not (the l
                    # of l'anno, the d of d'accord, once the elided word is cut off), nor is it peeled
                    # (peel_rest).  In Japanese and Chinese a character's entry is the written word itself,
                    # and stays one
                    self.not_words.add(f)
                    self.left_why[f] = "affix"
                    continue
                live = live or opts
                if RULE_CHARACTER_PAGE and L.code in _CHARACTER_WORDS \
                        and all(_STALE_NOTE.search(n or "") and self.fold_head(entries[e][0]) != f for e, n in live):
                    # A CHARACTER'S OWN PAGE IS ITS WORD (家 "home", 加 "to add"), however a rare word may also be
                    # written with it: 虼 "flea" names 家 as an alternative of its own, and 家 was a form of it
                    live = [(e, n) for e, n in opts if entries[e][1] == "character"
                            and self.fold_head(entries[e][0]) == f] + live
                if L.re_chars is not None:
                    # a headword in another script groups none of the language's own forms (3.5: Chinese 苏
                    # and 积 were the forms of so and J)
                    live = [(e, n) for e, n in live if L.has_script(entries[e][0])]
                    if not live:
                        continue
                words_ = [(e, n) for e, n in live if entries[e][1] != "name"]
                if len(words_) < len(live):
                    self.name_pages.add(f)
                if not words_:
                    names.add(f)         # only ever a proper noun: not vocabulary
                    continue
                rank = twin_rank.get(f, {})

                def by_dict(en):
                    if rank:             # 后 is 後 "after" before it is 后 "queen": the look-up's own order
                        return (rank.get(en[0], len(rank)), False, 0, en[0])
                    return (self.fold_head(entries[en[0]][0]) != f, bool(_STALE_NOTE.search(en[1])),
                            -head_df(en[0]), en[0])
                words_.sort(key=by_dict)
                best = words_[0]
                head = entries[best[0]][0]
                small = [en for en in words_ if entries[en[0]][0][:1] == entries[en[0]][0][:1].lower()
                         and entries[en[0]][0][:1] != entries[en[0]][0][:1].upper()]
                capital = [en for en in words_ if en not in small and entries[en[0]][0][:1].lower()
                           != entries[en[0]][0][:1]]
                nouns = [en for en in capital if small and entries[en[0]][1] == "noun"
                         and self.fold_head(entries[en[0]][0]) != self.fold_head(entries[small[0][0]][0])]
                if any(entries[en[0]][1] == "noun" and self.fold_head(entries[en[0]][0]) == f for en in capital):
                    # the noun headed so, before one that only has it as a form; one word with the small one (scheiß
                    # and Scheiß: one key), it leaves nothing to tell apart, and is not given Scheiße's sentences
                    nouns = [en for en in nouns if self.fold_head(entries[en[0]][0]) == f]
                if L.noun_capitals and small and nouns:
                    # CASE SAYS WHICH, SENTENCE BY SENTENCE (2.2), in a language that writes its nouns with a
                    # capital: German's macht is a form of machen where the text writes it small, and Macht
                    # "power" where it writes it with a capital in the middle of a sentence; at a sentence's
                    # start the translation says which (split_by_case).  The small reading is
                    # the form's own here, among the small words only.
                    # (a noun only: German's Ihnen and Sie are the polite pronouns, no noun to tell apart)
                    self.case_split[f] = nouns[0][0]
                    words_ = small
                    best = small[0]
                elif small and head[:1] != head[:1].lower() and self.written_small(f):
                    # CASE SAYS WHICH, form by form elsewhere: the folded form is the word written small
                    # where most of its sentences write it so
                    best = small[0]
                    words_.remove(best)
                    words_.insert(0, best)
                # THE FORM'S SENTENCES SAY WHICH WORD IT IS (2.1), where it could be more than one: its own
                # page, every word a form row makes it a form of, and what the affix rules reach (Arabic's
                # وقد is و + قد even though a verb is spelt so), with the dictionary's order as the
                # candidates' order.  Catalan's soc, estic, sap, vol had been the nouns stump, hockey
                # stick, heather and flight, with the verbs' ranks and no translation.
                ids_of, order, routes = {}, [], {}
                first_k = self.fold_head(entries[best[0]][0])
                for e, n in words_:
                    k = self.fold_head(entries[e][0])
                    if " " in k and " " not in f:
                        continue         # a phrase whose one word this is (विलायती पानी "soda water")
                    if k != first_k and (_STALE_NOTE.search(n) or _SUPPLETIVE.search(n)):
                        # a misspelling (there of their), a form nobody writes, another word standing in
                        # for a paradigm (able of can): no reading of the form to put to the sentences
                        continue
                    if k not in ids_of:
                        ids_of[k] = []
                        order.append(k)
                    ids_of[k].append(e)
                    if k != first_k and k != f and not _NOT_INFLECTED.search(n or ""):
                        routes[k] = "form"   # the dictionary's table inflects the form from it (contest)
                if order and order[0] != first_k:
                    order.remove(first_k) if first_k in order else None
                    order.insert(0, first_k)
                    ids_of.setdefault(first_k, [best[0]])
                if self.L.spaced and df.get(f, 0) >= CONTEST_FEW:
                    # the affix rules only: a spoken form is a word of its own (S1 Decided 7, 2026-12-04:
                    # Persian کنه stays کنه, never کردن's through the reader's normaliser, lib/spoken.py)
                    e = self.peel(f, beyond=True)
                    k = self.fold_head(entries[e][0]) if e is not None else None
                    if k and k not in ids_of and not self.form_is_name(f):
                        ids_of[k] = [x for x in self.by_head.get(k, ()) if entries[x][1] not in _NOT_WORDS
                                     and entries[x][1] != "name"] or [e]
                        order.append(k)
                        routes[k] = "affix"
                if self.L.spaced and len(order) > 1:
                    k = self.contest(f, order, ids_of, routes)
                    if k != first_k:
                        best = (ids_of[k][0], "")
                        self.regrouped[f] = k
                w = self._word_for(best[0], words)
                key = w.key
                w.forms.add(f)
                form_key[f] = key
                # a form another headword also has (chiese: churches, and "asked" of
                # chiedere): that headword's senses explain a sentence's translation away
                other = sorted({e for e, _n in words_ if self.fold_head(entries[e][0]) != key}
                               | {e for k in order if k != key for e in ids_of[k]})
                if other:
                    self.form_other[f] = tuple(other[:8])
                # ANOTHER WORD'S FORM AS WELL (a0.8.1, keep_to_meaning): a form row of another one-word headword
                # that is a reading of the form today -- not an archaic, poetic, literary or alternative
                # spelling (که is کاه "straw" only in poetry), and not a phrase whose one word this is
                also = {self.fold_head(entries[e][0]) for e, n in words_
                        if self.fold_head(entries[e][0]) != key and " " not in self.fold_head(entries[e][0])
                        and not _STALE_NOTE.search(n or "")}
                if also:
                    self.form_also[f] = also
            self.peel_rest(df, words, form_key, names)
            if self.case_split:
                self.split_by_case(df, words, form_key)
            self.leave_out_interjections(words, form_key, names)
            self.leave_out_other_script(words, form_key, names)
            at(0.9)
        else:
            self.has["examples"] = self.has["topics"] = False
            for f in df:
                if f in self.not_words:
                    continue
                words[f] = _Word(f, f)
                words[f].forms.add(f)
                form_key[f] = f
        for f, key in form_key.items():
            words[key].count += df[f]
        self.words, self.form_key, self.names = words, form_key, names

        # THE RANK: a frequency list where one is installed (Tatoeba
        # over-counts its own favourites), else how many sentences hold it.
        freq = os.path.join(CORPUS_DIR, "%s.freq.txt" % L.key)
        franks = {}
        if os.path.isfile(freq):
            with builtins.open(freq, encoding="utf-8") as fh:
                for i, line in enumerate(fh):
                    f = self.fold(line.strip())
                    if f and f not in franks:
                        franks[f] = i + 1
            # A LIST CUT INTO OTHER WORDS IS NOT USED.  Every word the list lacks ranks after all it holds, so a
            # list whose words are not the sentences' words empties the first levels: Japanese's (its subtitles
            # split into kanji and kana pieces, 言, 行, 知) holds 37% of the corpus's 500 commonest forms, and
            # ranked by it Japanese's levels 1-4 kept 0, 1, 0 and 8 words with three sentences (460, 983, 1487,
            # 2965 by the sentences).  Every other language's list holds 90-100% (measured 3 December 2026,
            # docs/words.md); below FREQ_COVER the pack ranks by its sentences and says how much it held.
            common = sorted(df, key=lambda f: (-df[f], f))[:FREQ_COVER_OF]
            cover = round(sum(1 for f in common if f in franks) / len(common), 3) if common else 0.0
            self.has["frequency_list_cover"] = cover
            if cover < FREQ_COVER:
                franks = {}
            # THE WORDS THE PACK JOINS (Persian's ها, می, ای ... written apart) are not ranked by the list:
            # subtitles write them apart, the list counts them there (ها 22nd, می 34th), and a word
            # of the dictionary spelt alike (ها "yeah") took the rank of every plural
            nxt, suf = self._join_rules() if self.dict is not None else (None, frozenset())
            apart = set(suf) | set(nxt[0] if nxt and nxt[0] else ())
            # A FORM CASE SPLIT (2.2) is one line of the list, which writes Macht and macht alike: its rank
            # goes to whichever of the two has more of its sentences (machen's macht; Haus, not hausen's haus)
            lent = {}
            for spelt, f in self.split_case.items():
                nk, sk = form_key.get(spelt), form_key.get(f)
                if df.get(spelt, 0) >= df.get(f, 0):
                    if sk is not None:
                        lent.setdefault(sk, set()).add(f)
                elif nk is not None:
                    lent.setdefault(nk, set()).add(f)
            for w in words.values():
                no = lent.get(w.key, ())
                # (the word's own spelling only where the form is the word's: Arabic كبيرة "great sin" kept the
                # list's line of كبيرة after the form went to كبير "big", 2.1, and stood at level 1 with one
                # sentence)
                mine = w.forms | ({w.key} if form_key.get(w.key, w.key) == w.key else set())
                # A FORM'S LINE RANKS THE WORD ONLY WHERE THE CORPUS WRITES THE FORM at least as often as the
                # word's own spelling (2.3): the subtitle list counts its captions, and gasps (1,144th) and
                # groans (1,314th) put gasp and groan at level 2, where gasp's own line is the 5,808th; the
                # corpus writes gasp more often than gasps.  Italian è, Spanish voy, English is are written
                # more often than their headwords, and rank them
                own = df.get(w.key, 0) if w.key in mine else 0
                got = [franks[x] for x in mine if x in franks and x not in apart and x not in no
                       and (x == w.key or df.get(x, 0) >= own)]
                w.freq = min(got) if got else None
            self.corpus_rank(words, {form_key.get(x) for x in self.split_case})
        self.has["frequency_list"] = bool(franks)
        order = sorted(words.values(), key=lambda w: (
            w.freq is None, w.freq or 0, -w.count, w.key))
        for i, w in enumerate(order):
            w.rank = i + 1
            w.level = level_of(w.rank)
        if self.dict is not None:
            order = self.core_moves(order)
        self.counts = sorted(w.count for w in words.values())
        # every corpus form's level and rank, for the level of a sentence
        flevel, frank = {}, {}
        for f, n in df.items():
            key = form_key.get(f)
            if key is not None:
                flevel[f], frank[f] = words[key].level, words[key].rank
            elif f in names:
                flevel[f], frank[f] = 0, 1       # a name makes no sentence harder
            else:
                lv = self.level_by_count(n)
                flevel[f] = lv
                frank[f] = len(self.counts) - __import__("bisect").bisect_right(self.counts, n) + 1
        self.flevel, self.frank = flevel, frank
        at(1.0)

    # -- forms no headword or form row names ------------------------------
    def says_do_not(self, w):
        """Whether the word is a negative one the dictionary gives as "do not" (Hindi मत, "not, do not"): no verb's page,
        where "don't" is the verb's own "do" negated."""
        if not self.gx.english or self.dict is None:
            return False
        pages = [e for e in w.entries if e in self.entries]
        if not pages or any(self.entries[e][1] == "verb" for e in pages):
            return False
        return any(self.ws._EN_DO_NOT.search(s or "") for (s,) in self.dict.execute(
            "SELECT sense FROM entry WHERE id IN (%s)" % ",".join("?" * len(pages)), pages))

    def twin_pages(self, df, cands, entries, sp):
        """The traditional pages a simplified form writes and the dictionary's rows do not name (后: 後, 里: 裡,
        仅: 僅; lookup.twin_entries), put among the form's candidates -> {form: {entry: place}}, the look-up's order,
        for those forms and for the ones whose traditional word comes first (异).  {} for any other language."""
        lk, out = self.lookup, {}
        first = lk._twin_first(self.L.code)
        if first is None:
            return out
        for f in df:
            twins = [e for e in lk.twin_entries(self.lk_conn, f) if e in entries]
            have = {e for e, _n in cands.get(f, ())}
            lack = [e for e in twins if sp.get(e, e) not in have]
            if not lack and not (twins and f in first):
                continue
            cands.setdefault(f, []).extend((sp.get(e, e), "Simplified-Chinese") for e in lack)
            out[f] = {}
            for h in lk.headwords(self.L.code, f):
                out[f].setdefault(sp.get(h["entry"], h["entry"]), len(out[f]))
        return out

    def head_df(self, e):
        """How many sentences hold this entry's headword as written."""
        return self.df.get(self.fold_head(self.entries[e][0]), 0)

    def _word_for(self, e, words):
        """The pack's word of this dictionary entry, made the first time."""
        entries = self.entries
        key = self.fold_head(entries[e][0])
        w = words.get(key)
        if w is None:
            w = words[key] = _Word(key, entries[e][0])
            ids = [x for x in self.by_head.get(key, ()) if entries[x][1] not in _NOT_WORDS
                   and entries[x][1] != "name" and x not in self.spelled] or [e]
            w.entries = sorted(ids)
            w.pos = entries[w.entries[0]][1]
            if entries[e][1] in _NOT_WORDS and w.entries[0] != e:
                # written as its word's page writes it, not as an affix's (gate, not -gate)
                w.head = entries[w.entries[0]][0]
            if w.head[:1] == "-" or w.head[-1:] == "-":
                # an affix's spelling of a page of another part of speech ("-gate", a scandal) heads nothing
                # where a page writes the word plainly (2.3: English in Italian taught gate as -gate)
                plain = [x for x in w.entries if entries[x][0][:1] != "-" and entries[x][0][-1:] != "-"]
                if plain:
                    w.head = entries[plain[0]][0]
        return w

    def _route_hits(self, form, rule):
        """The reader's own answer for one route (lookup._route_hits, the
        rule's part-of-speech guard applied), as (entry, headword, pos): a
        stem is reached from many forms, so each is asked once."""
        k = (form, id(rule) if rule else 0)
        got = self._rh.get(k)
        if got is None:
            got = tuple((h["entry"], h["headword"], h.get("pos") or "")
                        for h in self.lookup._route_hits(self.lk_conn, form, rule)
                        if not _ABBREV_NOTE.search(h.get("note") or "")
                        and not _a_symbol(form, h["headword"], h.get("note") or ""))
            if len(self._rh) < 200000:
                self._rh[k] = got
        return got

    def _best(self, opts):
        """Of (entry, headword, pos, the form that found it), the one a form
        belongs to: never a name, a letter or an affix's page; the entry the
        form IS before one it is only a form of; then the headword the corpus
        holds most.  None where nothing is left.

        Among answers of one depth: the entry the stem IS before one it is a
        form of (اوست is او + ست, not اوس, a form of استاد), then the longer
        stem, the one that leaves less to the affix (کجاست is کجا + ست, not
        کج + است; دارای دارا + ی, not دار + ای), then the commoner headword."""
        live = [o for o in opts if o[0] in self.entries and o[2] not in _NOT_WORDS
                and o[2] != "name"]
        if not live:
            return None
        got = min(live, key=lambda o: (self.fold_head(o[1]) != o[3], -len(o[3]),
                                       -self.head_df(o[0]), o[0]))[0]
        return self.spelled.get(got, got)

    def peel(self, f, beyond=False):
        """The entry a corpus form belongs to through the language's affix
        rules, as the reader's lookup reaches it (lib/lookup.py _routes and
        _route_hits, lib/lang/<code>.lookup.json `affixes` with their `pos`,
        `after` and `min_stem_length` guards); None where they reach nothing.

        THE SHALLOWEST DEPTH THAT FINDS ANYTHING, AND EVERY ANSWER OF IT.  The
        reader takes the first route that finds something, in the order the
        rules are written, and shows the four entries of that route; a pack has
        to give a form ONE word, and the first route was often not it: کجاست
        took the copula است off before ست (a crooked کج, not کجا "where"),
        برایم the past ending -im with the infinitive put back (بران, a form of
        راندن, not برای + م), اوست the clitic -t (اوس, a spoken استاد, not
        او + ست).  So every route of that depth is asked, and `_best` chooses:
        the entry the stem IS before one it is a form of, then the commoner
        headword.  A deeper route is never weighed against a shallower one.

        `beyond`: past the form as it is written, for a form whose own page is one candidate and the peeled
        word another (2.4: Arabic وقد "to kindle", and قد after the و)."""
        got = self._peel_cache.get((f, beyond) if beyond else f, False)
        if got is not False:
            return got
        depths = []
        routes = self.lookup._routes(f, self.L, depths)
        opts, at = [], None
        for rt, d in zip(routes, depths):
            if beyond and rt.form == f:
                continue
            if at is not None and d > at:
                break
            mine = [(e, head, pos, rt.form) for e, head, pos in self._route_hits(rt.form, rt.rule)]
            if self._best(mine) is not None:
                opts += mine
                at = d
        got = self._best(opts) if opts else None
        self._peel_cache[(f, beyond) if beyond else f] = got
        return got

    def split_by_case(self, df, words, form_key):
        """2.2: each sentence of a form that is a capitalised noun and a word written small (German Macht
        and macht, Glaube and glaube, Tat and tat) given to the one it is there.  In the middle of a
        sentence the capital says it; at its start the translation, by whose meanings it names (meaning_keys),
        else whichever the form is in the middle of its sentences more often.  Each word then ranks by its
        own count.

        THE CORPUS IS NOT CHANGED, as for the joins: a sentence that is the noun's reads, through `rejoin`,
        the capitalised spelling (Macht) where `tok` holds the folded form (macht); the spelling is the
        noun's form, counted in `df`, and `apart` finds it in the sentence as written."""
        lk, L = self.lookup, self.L
        forms = sorted(self.case_split)
        noun_of = {}
        for f in forms:
            e = self.case_split[f]
            nw = self._word_for(e, words)
            if nw.key == form_key.get(f):
                continue
            noun_of[f] = nw
        if not noun_of:
            return
        small_ks = {f: self.meaning_keys(form_key[f], [e for e in self.by_head.get(form_key[f], ())])[1]
                    for f in noun_of if form_key.get(f) in self.by_head}
        noun_ks = {f: self.meaning_keys(nw.key, nw.entries)[1] for f, nw in noun_of.items()}
        noun_pids, first, mid = {}, {}, {}
        rows = []
        want = sorted(noun_of)
        for k in range(0, len(want), 500):
            chunk = want[k:k + 500]
            rows += self.c.execute(
                "SELECT t.word, p.id, p.src, p.dst FROM tok t JOIN pair p ON p.id = t.pair_id "
                "WHERE t.word IN (%s)" % ",".join("?" * len(chunk)), chunk).fetchall()
        for f, pid, src, dst in rows:
            got = None
            for m in re.finditer(r"\S+", src):
                tok = lk._bare(m.group(0), L)
                if not tok or self.fold(tok) != f:
                    continue
                before = src[:m.start()].rstrip()
                if not before or _SENT_END.search(before) or before[-1] in "\"'“«:—-":
                    continue
                got = tok[0] != tok[0].lower()
                break
            if got is None:
                first.setdefault(f, []).append((pid, src, dst))
                continue
            c = mid.setdefault(f, [0, 0])
            c[0 if got else 1] += 1
            if got:
                noun_pids.setdefault(f, set()).add(pid)
        # a sentence's first word: the translation, else the form's habit
        for f, items in first.items():
            habit = (mid.get(f) or [0, 0])
            for pid, src, dst in items:
                ks = self.gx.keys(dst)
                a, b = bool(ks & noun_ks.get(f, frozenset())), bool(ks & small_ks.get(f, frozenset()))
                noun = a if a != b else habit[0] > habit[1]
                if noun:
                    noun_pids.setdefault(f, set()).add(pid)
        rejoin, apart = self.rejoin, self.apart
        for f, pids in noun_pids.items():
            spelt = f[:1].upper() + f[1:]
            if spelt == f:
                continue
            nw = noun_of[f]
            for pid in pids:
                add, drop = rejoin.get(pid, ((), frozenset()))
                rejoin[pid] = (tuple(add) + (spelt,), frozenset(drop) | {f})
            df[f] = df.get(f, 0) - len(pids)
            if df[f] <= 0:
                # every sentence was the noun's: the small word loses the form, and goes if it was its only one
                del df[f]
                sk = form_key.pop(f, None)
                sw = words.get(sk)
                if sw is not None:
                    sw.forms.discard(f)
                    if not sw.forms:
                        del words[sk]
            df[spelt] = df.get(spelt, 0) + len(pids)
            apart.setdefault(spelt, set()).add(f)
            nw.forms.add(spelt)
            # (the noun of one form may be the small word of another, which has just lost its last form and gone:
            # Scheiß and Scheiße are each the noun of the other's spelling, and the build ended there)
            words.setdefault(nw.key, nw)
            form_key[spelt] = nw.key
            self.split_case[spelt] = f
        self.has["split_by_case"] = sum(len(p) for p in noun_pids.values())

    def written_small(self, f):
        """Is this form written small in the middle of most of its sentences (a sample of SAMPLE)?"""
        rows = self.c.execute(
            "SELECT p.src FROM tok t JOIN pair p ON p.id = t.pair_id WHERE t.word = ? LIMIT %d" % SAMPLE,
            (f,)).fetchall()
        mid = small = 0
        for (src,) in rows:
            for m in re.finditer(r"\S+", src):
                tok = self.lookup._bare(m.group(0), self.L)
                if not tok or self.fold(tok) != f:
                    continue
                before = src[:m.start()].rstrip()
                if not before or _SENT_END.search(before) or before[-1] in "\"'“«:—-":
                    continue
                mid += 1
                small += tok[0] == tok[0].lower()
        return mid >= 3 and small >= 0.5 * mid

    def spelling_pages(self):
        """{entry: the entry it stands for} of the dictionary's entries whose every meaning is another
        word's spelling or form (2.5): Hindi जरूरत is "nuqtaless form of ज़रूरत", Persian استمنا an
        "unhamzated form of" استمناء, Italian bel a "preconsonantal masculine singular form of bello".
        Or an inflected form of one, said in grammar's words (_only_a_form): Japanese いた, "past tense and
        perfective aspect of いる".  Such a page is no word apart: its sentences, its rank and its gloss are the word's.  Not a
        person's female form (German Gattin "female form of Gatte" is a word of its own), nor a page
        whose word the dictionary does not have as a word (an affix, a name, a phrase)."""
        out = {}
        if self.dict is None:
            return out
        entries, by_head = self.entries, self.by_head
        for eid, sense in self.dict.execute("SELECT id, sense FROM entry WHERE sense LIKE '% of %'" if RULE_FORM_PAGE else
                                            "SELECT id, sense FROM entry WHERE sense LIKE '%form of %' OR sense LIKE '%spelling of %'"):
            if eid not in entries or entries[eid][1] in _NOT_WORDS or entries[eid][1] == "name":
                continue
            targets = set()
            for line in (sense or "").split("\n"):
                form = _only_a_form(line.strip())
                if form:
                    targets.add(form.strip(".,;:"))
                    continue
                m = _SPELLING_ONLY.match(line.strip())
                if not m or (entries[eid][1] == "noun" and _PERSON_FORM.search(m.group(1) or "")):
                    targets = None
                    break
                targets.add(m.group(2).strip(".,;:"))
            if not targets or len(targets) != 1:
                continue
            k = self.fold_head(targets.pop())
            if not k or k == self.fold_head(entries[eid][0]):
                continue
            to = [x for x in by_head.get(k, ()) if entries[x][1] not in _NOT_WORDS and entries[x][1] != "name"]
            to = [x for x in to if x not in out]
            if to:
                out[eid] = to[0]
        # a page that is a spelling of a spelling: the word at the end
        for e in list(out):
            seen = {e}
            while out[e] in out and out[e] not in seen:
                seen.add(out[e])
                out[e] = out[out[e]]
        return out

    # -- a form with more than one possible word (2.1) ---------------------
    def senses_in_gloss(self):
        """Are the dictionary's senses written in the gloss language (load_helps' dict_gloss, known
        before it)?"""
        if self.dict is None:
            return False
        lang = dict(self.dict.execute("SELECT key, value FROM meta")).get("senses_lang") or "en"
        return lang.strip().lower() == self.G.code

    def gloss_forms(self, word):
        """The gloss language's word and its forms, as gloss keys, from that language's own dictionary
        where it is on the disk (an English word glossed in Italian: essere is sono, sei, siamo in the
        sentences' translations).  Cached."""
        cache = self.__dict__.setdefault("_gforms", {})
        got = cache.get(word)
        if got is not None:
            return got
        got = set(self.gx.keys(word))
        gc = self.__dict__.get("_gdict", False)
        if gc is False:
            p = self.lookup.path_for(self.G.code)
            gc = self._gdict = _ro(p) if self.G.code != self.L.code and os.path.isfile(p) else None
        if gc is not None and " " not in word.strip():
            # every form: a verb has a few hundred (potere 256, posso after the 200th -- and can was
            # left out as grammar); the bound only guards against a broken dictionary
            for form, note in gc.execute(
                    "SELECT f.form, f.note FROM form f JOIN entry e ON e.id = f.entry_id WHERE e.headword = ? "
                    "AND e.pos NOT IN ('name', 'character', 'symbol') LIMIT 2000", (word,)):
                # its inflections only: not "whyght", "knowest", "more white"
                if " " not in form.strip() and form[:1] not in "'’" and len(form) > 1 \
                        and not _STALE_NOTE.search(note or "") \
                        and not _ABBREV_NOTE.search(note or "") and not _NOT_INFLECTED.search(note or ""):
                    got |= self.gx.keys(form)
        got = cache[word] = frozenset(got)
        return got

    def meaning_keys(self, key, ids):
        """(first, all): the gloss keys a candidate word's meanings name, its first meaning's apart.
        Its senses where they are in the gloss language, each gloss with its forms in that language's
        own dictionary where it is on the disk (gut "good" is "better" in a translation); else its
        translation tables' words in the gloss language with their forms (an English pack).  A gloss
        ("to have, to possess") keeps the gloss language's commonest words, a definition ("auxiliary
        verb to form compound tenses") only its rarer ones, and the padding (to, a, the) goes unless it
        is the whole meaning (ein "a, an").  Cached by the word."""
        cache = self.__dict__.setdefault("_mkeys", {})
        got = cache.get(key)
        if got is not None:
            return got
        noise, stop = self.gx.noise(), self.gx.stop()
        lines = []
        # every entry of the word, whichever of them the form was found under
        ids = sorted(set(ids) | {e for e in self.by_head.get(key, ()) if self.entries[e][1] not in _NOT_WORDS
                                 and self.entries[e][1] != "name"})
        qs = ",".join("?" * len(ids))
        if self.senses_in_gloss():
            for (sense,) in self.dict.execute("SELECT sense FROM entry WHERE id IN (%s) ORDER BY id" % qs, ids):
                # a line's parts: "to be; to currently be in a state or have a characteristic", "where, at
                # which place, whence"
                for line in (sense or "").split("\n"):
                    for x in re.split(r"[;,]", _PAREN_RE.sub(" ", line)):
                        toks = self.gx.tokens(x)
                        ks = {k for _s, k in toks}
                        if ks:
                            lines.append((ks, [w for w, k in toks if k not in noise]))
        else:
            try:
                rows = self.dict.execute("SELECT word FROM translation WHERE +lang = ? AND entry_id IN (%s) "
                                         "ORDER BY entry_id, line < 0, line, rowid" % qs,
                                         [self.G.code] + ids).fetchall()
            except sqlite3.Error:
                rows = []
            for (word,) in rows:
                if word.count(" ") <= 2 and not _TABLE_NOT_A_WORD.search(word):
                    lines.append((self.gx.keys(word), [word]))
        ks, first = set(), frozenset()
        for i, (x, ws) in enumerate(lines):
            x = (x - noise) or x
            if len(x) == 1:
                # a gloss of one word ("to have", "can", "where"), not "to be diffused" or "to be or become
                # general", whose meaning is the other word: in every form the gloss language's dictionary
                # gives it
                for w in ws:
                    x = x | self.gloss_forms(w)
            else:
                x = (x - stop) or x
            ks |= x
            if i == 0:
                first = frozenset(x)
        got = cache[key] = (first, frozenset(ks))
        return got

    def contest(self, f, order, ids_of, routes=None):
        """The word a form with more than one possible word belongs to (2.1): `order` the candidates'
        keys in the dictionary's order, `ids_of` {key: its entries}.  Its sentences decide, over a
        sample of CONTEST_SAMPLE: the candidate whose meanings (meaning_keys) the translations name
        clearly more often than every other, and more often than chance.  Candidates whose first
        meanings meet (ser and ésser, both "to be") are one reading, the dictionary's order choosing
        between them.  Where no candidate wins so, the dictionary's first is given up only where none
        of a large enough sample names it and another is named in a tenth of it (Catalan soc is "I
        am" in every sentence, never "stump").  Never for a form more than CONTEST_MAX words share (a
        paradigm: Catalan's pronoun en is listed under fifty other pronouns), nor among grammar's
        words only (German den: der's or das's): their sentences cannot tell them.  Else the
        dictionary's order.

        Word alignment is not asked here: it is trained on the pools this grouping makes, after it."""
        if len(order) < 2:
            return order[0] if order else None
        if len(order) > 2 * CONTEST_MAX:
            return order[0]
        closed = all(self.entries[e][1] in _CLOSED_POS for k in order for e in ids_of[k])
        if closed:
            return order[0]
        mk = {k: self.meaning_keys(k, ids_of[k]) for k in order}
        same = {k: {x for x in order if x == k or (mk[k][0] & mk[x][0])} for k in order}
        # the dictionary's readings are counted, not its headwords (the affix rules' guesses are not a
        # paradigm's): Persian نیست is a form of بودن, هستن and هست, all "to be", of است
        # and of its own page "annihilated"
        blocks = []
        for k in order:
            if (routes or {}).get(k) == "affix":
                continue
            if not any(k in b for b in blocks):
                blocks.append(same[k])
        if len(blocks) > CONTEST_MAX:
            return order[0]
        dsts = [d for (d,) in self.c.execute(
            "SELECT p.dst FROM tok t JOIN pair p ON p.id = t.pair_id WHERE t.word = ? LIMIT %d"
            % CONTEST_SAMPLE, (f,))]
        n = len(dsts)
        if n < CONTEST_FEW:
            return order[0]
        routes = routes or {}
        sets = [self.gx.keys(d) for d in dsts]
        hits = {k: sum(1 for s in sets if s & mk[k][1]) for k in order}
        self.contested[f] = dict(hits)
        first = order[0]
        if n < CONTEST_MIN:
            # A FEW SENTENCES decide only together: a candidate every one of them names, the dictionary's
            # first none (Persian برم, "I go", in three sentences, never the noun of its own page)
            if mk[first][1] and hits[first] == 0:
                for k in order:
                    if hits[k] == n and routes.get(k) != "affix":
                        return k
            return first
        win = sorted(order, key=lambda k: (-hits[k], order.index(k)))[0]
        second = max([hits[k] for k in order if k not in same[win]] or [0])
        # MORE OFTEN THAN CHANCE: a meaning that is a common word of the gloss language ("to be", "to
        # do") is in many translations whatever the form means (Catalan foto, a photograph, is no form
        # of fotre for its "to be irrelevant" in "the photo was a hoax"): the hits must stand CONTEST_Z
        # deviations above what the share of its words among all translations gives
        miss = 1.0
        for k in mk[win][1]:
            miss *= 1.0 - self.gx.share(k)
        p = min(1.0 - miss, 0.95)
        if hits[win] >= CONTEST_HITS and hits[win] >= 2 * second + 2 \
                and hits[win] - n * p >= CONTEST_Z * math.sqrt(n * p * (1 - p)):
            return next(k for k in order if k in same[win])
        if mk[first][1] and (hits[first] == 0 or (n >= CONTEST_OUT and hits[first] <= 1)):
            # THE DICTIONARY'S FIRST IS NAMED NOWHERE (or once, by chance: Hindi कर "tax" in 60 sentences of
            # कर "having done"): the reading the sentences do name, in a tenth of them, among the words the
            # dictionary makes this a form of -- never a guess of the affix
            # rules alone (Turkish işte "here is" is no locative of iş "work" for "work" in 15 of 60)
            # -- or, where the first is named in none, a reading the dictionary's own table inflects the form
            # from, named in CONTEST_HITS: Persian کرد, "Kurd" in none of 60, is the past of کردن, whose "to do"
            # a compound verb's translation seldom says (5 of 60: "tried", "invited", "began")
            left = [k for k in order if k not in same[first] and routes.get(k) != "affix"
                    and (hits[k] >= max(CONTEST_HITS, 0.1 * n)
                         or (hits[first] == 0 and routes.get(k) == "form" and hits[k] >= CONTEST_HITS))]
            if left:
                return max(left, key=lambda k: (hits[k], -order.index(k)))
        return first

    def corpus_rank(self, words, split):
        """3.2: THE LIST'S RANK IS BELIEVED ONLY WHERE THE CORPUS AGREES.  The list cuts at the apostrophe (don't
        is don and t), counts subtitle captions (gasp, cheering) and a site's boilerplate (ku, Ltée); the corpus
        does not.  A word whose own count is below FREQ_TRUST times the median count of its neighbours in the
        list ranks where that smoothed count falls to its own; so does a noun case split from a verb form
        (2.2: Macht, whose line of the list went to machen).  A social word keeps the list's rank: the corpus
        is written, and says yes, hello and thanks less than people do."""
        ranked = sorted((w for w in words.values() if w.freq), key=lambda w: (w.freq, w.key))
        if len(ranked) < 2 * FREQ_NEAR:
            return
        counts = [w.count for w in ranked]
        med, curve, low = [], [], None
        for i in range(len(ranked)):
            m = statistics.median(counts[max(0, i - FREQ_NEAR):i] + counts[i + 1:i + 1 + FREQ_NEAR])
            med.append(m)
            low = m if low is None else min(low, m)
            curve.append(-low)             # rising, for bisect: the smoothed count never climbs again
        # the list's ranks as they were: a word moved below (past the list's end, None) must not be read as
        # a neighbour's rank by a later one (German's split nouns)
        freqs = [w.freq for w in ranked]

        def rank_for(n):
            i = bisect.bisect_left(curve, -n)
            return freqs[i] + 0.5 if i < len(ranked) else None
        moved = []
        for i, w in enumerate(ranked):
            if w.count < FREQ_TRUST * med[i] and not self.social(w):
                r = rank_for(w.count)
                if r is None or r > w.freq:
                    w.freq = r
                    moved.append(w.key)
        for k in split:
            w = words.get(k)
            if w is not None and w.freq is None and w.count:
                w.freq = rank_for(w.count)
        self.has["list_ranks_not_believed"] = len(moved)
        self.list_moved = moved

    def foreign(self, f):
        """Is this form written in another script than the language's (3.5)?  A language with its own
        letters (lib/languages.json chars) asks for one of them; a Latin-script one for no letter of
        another script."""
        L = self.L
        if L.re_chars is not None:
            return not L.has_script(f)
        if (L.script or "").lower() == "latin":
            return any(ch.isalpha() and not unicodedata.name(ch, "").startswith("LATIN") for ch in f)
        return False

    def social(self, w):
        """Is one of the word's meanings a social word's (hello, thanks, sorry, yes ...: _SOCIAL)?  The
        dictionary's meanings are English whatever the gloss; an English pack's word is read itself."""
        if self.L.code == "en":
            return w.key in _SOCIAL or self.fold(w.head) in _SOCIAL
        if self.dict is None or not w.entries:
            return False
        q = "SELECT sense FROM entry WHERE id IN (%s)" % ",".join("?" * len(w.entries))
        for (sense,) in self.dict.execute(q, w.entries):
            for line in (sense or "").split("\n"):
                # (a usage note's own gloss after it too: باشه "Used to indicate acknowledgement. OK")
                for item in re.split(r"[;,/]|\.\s", _PAREN_RE.sub("", line)):
                    if item.strip(" \t!?.¡¿\"'“”").lower() in _SOCIAL:
                        return True
        return False

    def interjection(self, w):
        """Does the dictionary file the word as an interjection (3.7)?  By its first entry, the one a
        page puts first: uh, hmm, wow and oh have pages as a noun or a verb too ("an utterance of oh"),
        made from the interjection; yes, well and damn put another first.  A language whose dictionary
        has only characters (Chinese) says it in the character's first meaning."""
        entries = self.entries
        ids = sorted(e for e in self.by_head.get(w.key, ()) if entries[e][1] != "name")
        live = [e for e in ids if entries[e][1] not in _NOT_WORDS]
        if live:
            return entries[live[0]][1] == "intj"
        if ids and entries[ids[0]][1] == "character":
            row = self.dict.execute("SELECT sense FROM entry WHERE id = ?", (ids[0],)).fetchone()
            return bool(row and _INTJ_CHARACTER.match(row[0] or ""))
        return False

    def contraction_pieces(self, df, names):
        """2.3 (the second evaluation): WHAT A CONTRACTION IS CUT INTO IS NEVER A HEADWORD.  The corpus is cut at
        its spaces, and a text that writes a contraction apart (Global Voices' "didn\u2019 t", CoVoST's "i don t",
        Tatoeba's "I ' d") leaves its pieces as forms: English in Italian taught t, don, d at levels 2-3, and s,
        ll, ve, re, m stood with them.  The dictionary says what a piece is: a page written with an apostrophe
        ('ll, 's: the piece after it follows any word; qu', l': the piece before it precedes one; don't,
        you're: the two pieces stand together).  A form that is such a piece in nearly all its sentences
        (NAME_SHARE of SAMPLE) is no word, in every spaced language; its sentences count it as a name (it
        makes none harder).  English i and can are cut off I'm and can't too, and stand alone most of the
        time: they stay words."""
        L = self.L
        if not L.spaced:
            return
        after, before, pairs = set(), set(), set()
        for (head,) in self.dict.execute(
                "SELECT DISTINCT headword FROM entry WHERE instr(headword, ?) OR instr(headword, ?) "
                "OR instr(headword, ?)", ("'", "\u2019", "\u02bc")):
            parts = _APOSTROPHES.split(head)
            if len(parts) != 2 or " " in head:
                continue
            a, b = (self.fold(self.lookup._bare(x, L)) if x.strip() else "" for x in parts)
            if b and not a:
                after.add(b)
            elif a and not b:
                before.add(a)
            elif a and b:
                pairs.add((a, b))
        lefts, rights = {a for a, _b in pairs}, {b for _a, b in pairs}
        pieces = set()
        for f in sorted((after | before | lefts | rights) & set(df)):
            if f in self.not_words:
                continue
            n = cut = 0
            for (src,) in self.c.execute(
                    "SELECT p.src FROM tok t JOIN pair p ON p.id = t.pair_id WHERE t.word = ? LIMIT %d" % SAMPLE,
                    (f,)):
                toks = [x for x in (self.fold(self.lookup._bare(t, L)) for t in src.split()) if x]
                for i, t in enumerate(toks):
                    if t != f:
                        continue
                    n += 1
                    prev = toks[i - 1] if i else None
                    nxt = toks[i + 1] if i + 1 < len(toks) else None
                    if (prev is not None and (f in after or (prev, f) in pairs)) or \
                            (nxt is not None and (f in before or (f, nxt) in pairs)):
                        cut += 1
            if n and cut >= NAME_SHARE * n:
                pieces.add(f)
        for f in pieces:
            self.not_words.add(f)
            names.add(f)
            self.left_why[f] = "contraction"
        self.pieces = pieces
        self.has["contraction_pieces"] = len(pieces)

    @staticmethod
    def a_headword(head):
        """May a dictionary page head a word of the pack (2.3)?  Not one with no letter (English -2, "a bad
        joke": its forms 2's and 2s), not one written with a slash (n/t "no text", whose form is nt)."""
        return any(ch.isalpha() for ch in head) and "/" not in head

    def leave_out_other_script(self, words, form_key, names):
        """3.5 and 2.3: A WORD HEADED IN ANOTHER SCRIPT IS NO WORD, in a language with a script of its own: the
        dictionary gave Japanese web and AIDS the katakana ウェブ and エイズ as their spellings, and Chinese so,
        OK, G stood at levels 1-3.  A head that holds a character of the language's own script is its word
        written with a Latin letter (Tシャツ, T恤, X光) and stays.  Its forms count as a name's."""
        L = self.L
        if L.re_chars is None:
            return
        gone = 0
        for k, w in list(words.items()):
            if w.multi or L.has_script(w.head) or not any(ch.isalpha() for ch in w.head):
                continue
            for f in w.forms | {k}:
                if form_key.get(f) == k:
                    del form_key[f]
                    names.add(f)
                    self.left_why[f] = "script"
            del words[k]
            gone += 1
        self.has["other_script_left_out"] = gone

    def said_as_interjection(self, w, trs, cands):
        """2.3: AN INTERJECTION ITS DICTIONARY FILES AS ANOTHER WORD (Arabic أوه has one page, a verb "to
        moan, sigh", and stood at level 1): its sentences, three at least, nearly all (NAME_SHARE) translate
        it as one word that the gloss language's own dictionary files first as an interjection (oh).  Left
        out as the interjections are (3.7), unless its meaning is a social word's (hello, thanks)."""
        if len(cands) < 3 or not trs:
            return False
        top = max(trs, key=lambda t: t.n)
        if top.n < NAME_SHARE * len(cands):
            return False
        said = (top.shown or top.trans or "").strip()
        if not said or " " in said or not self.gloss_interjection(said):
            return False
        return not self.social(w)

    def gloss_interjection(self, word):
        """Does the gloss language's own dictionary, where it is on the disk, file this word first as an
        interjection (its first page that is no name's)?  Cached."""
        cache = self.__dict__.setdefault("_gintj", {})
        if word in cache:
            return cache[word]
        gc = self.__dict__.get("_gdict", False)
        if gc is False:
            p = self.lookup.path_for(self.G.code)
            gc = self._gdict = _ro(p) if self.G.code != self.L.code and os.path.isfile(p) else None
        got = False
        if gc is not None:
            for spelt in dict.fromkeys((word, word.lower(), word[:1].upper() + word[1:].lower())):
                row = gc.execute("SELECT pos FROM entry WHERE headword = ? AND pos != 'name' ORDER BY id LIMIT 1",
                                 (spelt,)).fetchone()
                if row is not None:
                    got = row[0] == "intj"
                    break
        cache[word] = got
        return got

    def leave_out_interjections(self, words, form_key, names):
        """3.7 (the owner): uh, hmm, ooh, wow, 嗯 are not taught; an interjection whose meaning is a social
        word's stays (hello, ciao, danke).  Its forms count as a name's in a sentence: they make none
        harder."""
        if self.dict is None:
            return
        out = [k for k, w in words.items() if not w.multi and self.interjection(w) and not self.social(w)]
        gone = set(out)
        for k in out:
            w = words[k]
            for f in w.forms | {k}:
                if form_key.get(f) == k:
                    del form_key[f]
                    other = self.interjection_fallback(f, k, words, gone) if RULE_INTERJECTION_FALLBACK else None
                    if other:
                        words[other].forms.add(f)
                        form_key[f] = other
                        self.interjection_forms_kept += 1
                    else:
                        names.add(f)
                        self.left_why[f] = "interjection"
            self.interjections.add(k)
            del words[k]
        self.__dict__.pop("_form_cands", None)
        self.has["interjections_left_out"] = len(self.interjections)

    def interjection_fallback(self, f, k, words, gone):
        """THE OTHER WORD AN INTERJECTION'S FORM BELONGS TO (fixes.md 21 interjection-fallback): Spanish vamos,
        whose first page is the interjection, is also a form of ir, and stays ir's instead of being added to the
        names (3,274 sentences counted it as a name).  The other headword is one the dictionary makes the form a
        form of, in its own order (the form's own page first, a stale spelling last, the commoner word first),
        a word of the pack -- never a name's page, an abbreviation's or a symbol's, nor another interjection left
        out -- and not where the form's own sentences take it for a name.  None: the form goes to the names, as
        before."""
        opts = (self.__dict__.get("_form_cands") or {}).get(f) or ()
        entries = self.entries
        live = sorted(((e, n) for e, n in opts
                       if entries[e][1] not in _NOT_WORDS and entries[e][1] not in ("name", "intj")
                       and not _ABBREV_NOTE.search(n or "") and not _a_symbol(f, entries[e][0], n)),
                      key=lambda en: (bool(_STALE_NOTE.search(en[1] or "")), -self.head_df(en[0]), en[0]))
        for e, _n in live:
            key = self.fold_head(entries[e][0])
            if key == k or key in gone or key not in words or words[key].multi:
                continue
            if f in self.name_pages or self.form_is_name(f):
                return None
            return key
        return None

    def form_is_name(self, f):
        """Is this form a name, by the tests a word is put to (is_name for a
        cased script, gloss_name for one without capitals), on its own
        sentences?  Asked before a form is peeled: ماری is Mary, and with its
        final -i taken off it would be مار, a snake -- and Mary's hundred
        sentences would then make the snake a name too."""
        if self.df.get(f, 0) < PEEL_NAME_MIN:
            return False
        rows = self.c.execute(
            "SELECT p.src, p.dst FROM tok t JOIN pair p ON p.id = t.pair_id WHERE t.word = ? LIMIT %d"
            % SAMPLE, (f,)).fetchall()
        w = _Word(f, f)
        w.forms, w.count = {f}, self.df[f]
        sents = [{"src": a, "dst": b} for a, b in rows]
        if self.is_name(w, sents) or self.gloss_name(w, sents):
            return True
        # A NAME BEHIND AN ELIDED WORD: dell'India and l'Italia are one token, written with a small letter
        # first, so is_name never sees the capital; the letter after the apostrophe is the name's
        if any(q in f for q in "'’"):
            tail = re.compile(r"^.*['’]")
            ws = [dict(s, src=" ".join(tail.sub("", t) if self.fold(self.lookup._bare(t, self.L)) == f else t
                                       for t in s["src"].split())) for s in sents]
            w2 = _Word(tail.sub("", f), tail.sub("", f))
            w2.forms, w2.count = {self.fold(tail.sub("", f))}, w.count
            return self.is_name(w2, ws)
        return False

    def spoken_entry(self, f):
        """The dictionary entry the reader's spoken pass (lib/spoken.py, through lookup.look_up) reads a form as, for a
        language with spoken rules (Persian today), or None: the first hit the pass itself made (it carries `spoken`),
        on a headword of the dictionary that is no name's page and no piece's.  Cached."""
        cache = self.__dict__.setdefault("_spoken_entry", {})
        if f in cache:
            return cache[f]
        got = None
        lk = self.lookup
        if "has_spoken" not in self.__dict__:
            try:
                import spoken
                self.has_spoken = bool(spoken.rules(lk, self.L))
            except Exception:
                self.has_spoken = False
        if self.has_spoken:
            try:
                rows = (lk.look_up(self.L.code, f) or {}).get("words") or []
            except Exception:
                rows = []
            for row in rows[:1]:
                for h in row.get("hits") or ():
                    if not h.get("spoken") or (h["spoken"].get("kind") == "entry"):
                        continue
                    ids = [e for e in self.by_head.get(self.fold_head(h.get("headword") or ""), ())
                           if self.entries[e][1] not in _NOT_WORDS and self.entries[e][1] != "name"]
                    pos = h.get("pos")
                    ids = [e for e in ids if self.entries[e][1] == pos] or ids
                    if ids:
                        got = ids[0]
                        break
        cache[f] = got
        return got

    def spoken_guess(self, f, w):
        """Is the form this word's by the spoken pass's reading alone (RULE_SPOKEN_NAMED)?  Not where the pass only
        cleaned the letters: تباهي, with the Arabic ي, is تباهی itself (wordgen.mend_text, as the pack writes it)."""
        if self.peeled.get(f) != "spoken":
            return False
        import wordgen                                        # noqa: E402
        g = self.fold(wordgen.mend_text(self.L.key, f))
        return not (g == w.key or (self.form_key.get(g) == w.key and self.peeled.get(g) != "spoken"))

    def peel_rest(self, df, words, form_key, names):
        """A1: every corpus form the dictionary names under no headword and in
        no form row is given the headword the reader's affix rules reach
        (`peel`), unless it is a name (`form_is_name`), an affix the text
        writes on its own (ها, ترین: the language's own prefixes and
        suffixes and join words), or a word written apart from its verb
        (نمی, می), which `joins` reads with its neighbour where it can.
        The words joined there go to the entry the join found."""
        L, lk = self.L, self.lookup
        for f, e in self.join_entry.items():
            if f not in form_key and f in df:
                w = self._word_for(e, words)
                w.forms.add(f)
                form_key[f] = w.key
                self.peeled[f] = "joined"
        R = lk.rules(L)
        affix = set()
        for r in R.get("affixes") or ():
            for x in (r.get("prefix"), r.get("suffix")):
                if x:
                    affix.add(self.fold(x))
        affix |= self._join_words()
        exact = set(words)
        for f in sorted(df):
            if f in form_key or f in affix or f in self.not_words:
                continue
            # A FORM THE DICTIONARY KNOWS ONLY AS A NAME, in a cased script, is peeled when its sentences do
            # not write it as one: dell'acqua is the surname Dell'Acqua's page, and in 488 Italian sentences
            # "of the water"
            if f in names and not (any(ch.lower() != ch.upper() for ch in f)
                                   and self.df.get(f, 0) >= PEEL_NAME_MIN
                                   and self.peel(f) is not None and not self.form_is_name(f)):
                continue
            if RULE_SPOKEN_CANDIDATE and f not in names and (self.L.re_chars is None or self.L.has_script(f)):
                # THE NORMALISER'S READING BEFORE THE AFFIX RULES (fixes.md 27, the owner 2026-12-10): a spoken form
                # the dictionary does not hold is the word the reader's spoken pass reads it as (نشیم: نشویم, شدن),
                # not what peeling endings reaches (نشی, a north-east wind); never for a name
                e = self.spoken_entry(f)
                if e is not None and not self.form_is_name(f):
                    w = self._word_for(e, words)
                    w.forms.add(f)
                    form_key[f] = w.key
                    self.peeled[f] = "spoken"
                    self.rule_counts["spoken candidate taken"] += 1
                    continue
            e = self.peel(f)
            if e is None:
                continue
            k = self.fold_head(self.entries[e][0])
            if k not in exact and L.spaced and len(k) < PEEL_NEW_MIN:
                continue
            if self.form_is_name(f):
                continue
            w = self._word_for(e, words)
            w.forms.add(f)
            form_key[f] = w.key
            names.discard(f)
            self.peeled[f] = "affix"
        # the joined forms' spellings with the space, for finding them in their sentences (locate) and
        # for the answer typed either way (wordgen: a form of the word)
        for f, spaced in self.apart.items():
            k = form_key.get(f)
            if k is not None:
                words[k].forms |= spaced

    # -- words written apart -----------------------------------------------
    def _join_words(self):
        """(the words joined to the NEXT one, those joined to the one BEFORE),
        folded, as one set: what is never a word to peel on its own."""
        nxt, suf = self._join_rules()
        return set(nxt[0] if nxt else ()) | suf

    def _join_at(self, toks, fs, i):
        """The joined form (folded) the words at i and i+1 make where the reader reads them as one (joins: می
        and نمی before a verb, the plural and the copula after their word), else None.  Asked once per pair of
        words (`_join_said`)."""
        L, lk = self.L, self.lookup
        if not hasattr(self, "_join_said"):
            self._join_nxt, self._join_suf = self._join_rules()
            self._join_firsts = set(self._join_nxt[0]) if self._join_nxt else set()
            self._join_said = {}
            if self.lk_conn is None:
                self.lk_conn = lk._conn(L.key)
        if self.lk_conn is None:
            # NO DICTIONARY OF THE LANGUAGE, NO JOIN: a join is read from the dictionary (load_words joins only with
            # one), and a build without it reads a chunk as it is written
            return None
        nxt, suf, firsts, said = self._join_nxt, self._join_suf, self._join_firsts, self._join_said
        a, b = toks[i], toks[i + 1]
        if fs[i] in firsts:
            k = (a, b)
            if k not in said:
                r = lk._joined(self.lk_conn, a, b, L, nxt)
                jf = self.fold(lk._bare(a, L) + "‌" + lk._bare(b, L))
                e = self._best([(h["entry"], h["headword"], h.get("pos") or "", jf)
                                for h in (r or {}).get("hits") or ()]) if jf else None
                if e is None and jf:
                    e = self._reader_joins(a, b, jf)
                said[k] = (jf, e) if e is not None else None
            got = said[k]
            if got:
                self.join_entry.setdefault(got[0], got[1])
                return got[0]
            return None
        if fs[i + 1] in suf and fs[i] and fs[i] not in suf and fs[i] not in firsts:
            if not (lk._keeps(a[-1]) and lk._keeps(b[0])):
                return None
            k = (fs[i], fs[i + 1])
            if k not in said:
                jf = self.fold(lk._bare(a, L) + "‌" + lk._bare(b, L))
                ok = bool(jf) and not self.form_is_name(fs[i]) and (
                    self.peel(jf) is not None or self._reader_joins(a, b, jf) is not None)
                said[k] = jf if ok else None
            return said[k]
        return None

    def _reader_joins(self, a, b, jf):
        """The entry the reader's own lookup reads `a b` as, ONE word over both (lookup.look_up with its spoken pass:
        «مي کنم» in the Arabic yeh, the colloquial «می ترسونه», «می یاد»), or None: where `_joined` and the affix rules
        found nothing, a piece is still joined where the reader joins it (C of the function-words brief)."""
        if not RULE_PREFIX_APART:
            return None
        lk, L = self.lookup, self.L
        try:
            rows = (lk.look_up(L.code, "%s %s" % (lk._bare(a, L), lk._bare(b, L))) or {}).get("words") or []
        except Exception:                                    # noqa: BLE001 -- a lookup's fault is no join
            return None
        if len(rows) != 1:
            return None
        return self._best([(h["entry"], h["headword"], h.get("pos") or "", jf)
                           for h in rows[0].get("hits") or () if h.get("entry") in self.entries])

    def joined_words(self, src, ws):
        """A sentence's words (`ws`, words_of) read as the reader reads them (joins): the joined forms added, a
        piece all of whose places went into a join taken out.  For the sentences that are no corpus pair (a book's
        chunks: «مَن می دانَم» is دانستن's, never می's; the function-words brief C)."""
        if not RULE_PREFIX_APART:
            return ws
        nxt, suf = self._join_rules()
        firsts = set(nxt[0]) if nxt and nxt[0] else set()
        if not (firsts or suf) or not any(x in firsts or x in suf for x in ws):
            return ws
        L, lk = self.L, self.lookup
        toks = L.split_words(src)
        fs = [self.fold(lk._bare(t, L)) for t in toks]
        used, add = set(), []
        i = 0
        while i + 1 < len(toks):
            jf = self._join_at(toks, fs, i) if fs[i] and fs[i + 1] else None
            if jf:
                add.append(jf)
                used |= {i, i + 1}
                self.apart.setdefault(jf, set()).add(fs[i] + " " + fs[i + 1])
                i += 2
            else:
                i += 1
        if not add:
            return ws
        rest = {fs[k] for k in range(len(fs)) if k not in used and fs[k]}
        drop = {fs[k] for k in used if fs[k] not in rest}
        return [x for x in ws if x not in drop] + [x for x in dict.fromkeys(add) if x not in ws]

    def prefix_free(self, w, cands):
        """C: a word the language writes apart before its verb (Persian می, نمی: `join_next`), or after its word (an
        ending: ها, ای, ام ...: `suffix_words`), keeps only the sentences where it stands free -- «تا مِی خوریم», «ای
        برادر» -- and not those where it is the verb's prefix or the word's ending written apart («می دانم», «گربه
        ای»), which are that word's.  The corpus's pairs were read so already (joins: `rejoin`); a
        book's chunk, a dictionary's example, a pivoted pair and a sentence nobody translated were not."""
        if not RULE_PREFIX_APART or w.multi:
            return cands
        nxt, suf = self._join_rules()
        firsts = set(nxt[0]) if nxt and nxt[0] else set()
        if not (set(w.forms) & (firsts | suf)):
            return cands
        L, lk = self.L, self.lookup
        out = []
        for c in cands:
            toks = L.split_words(c.get("src") or "")
            fs = [self.fold(lk._bare(t, L)) for t in toks]
            free = False
            for i, f in enumerate(fs):
                if f not in w.forms:
                    continue
                # the verb's prefix before its verb; an ending (ها, ای, ام ...) after its word
                if f in firsts and i + 1 < len(toks) and fs[i + 1] and self._join_at(toks, fs, i):
                    continue
                if f in suf and i > 0 and fs[i - 1] and self._join_at(toks, fs, i - 1):
                    continue
                free = True
                break
            if free:
                out.append(c)
            else:
                self.rule_counts["prefix apart: the verb's sentence, not the word's"] += 1
        return out

    def joins(self, df):
        """A2: words the text writes apart from the word they belong to, read
        as the reader reads them, kept per pair (`rejoin`) for the scan and
        everything else that reads a pair's words off `tok`.

        THE CORPUS IS NOT CHANGED.  `tok` holds each sentence's folded words
        once each, in the order they first appear (lib/corpus.py words_of),
        so which word stood next to which is gone there; a corpus format that
        kept it would have every installed corpus downloaded and built
        again.  Only the pairs holding a join word are read again, by their
        `src`: in the owner's Persian corpus 1,067 of 8,464.

        می AND نمی BEFORE THE NEXT WORD (`join_next`) are joined only where
        lookup._joined finds the two together to be what the rule asks (a
        verb): می ناب stays wine and pure.  THE PLURAL AND THE COPULA AFTER
        THE WORD BEFORE (`spoken.join.suffix_words`) are joined only where
        the joined word reaches an entry (`peel`, which asks the spellings
        first), and never onto a name.  Nothing but a space between them (
        `می،` is the wine and a comma), as in the reader.

        A pair's joined forms are added to its words, and a word all of whose
        places in the sentence went into a join is taken out of them; `df`
        follows, so a joined form is counted, ranked and grouped as any other.
        `apart` keeps the spelling with the space (`می کنم`) of each joined
        form (`میکنم`) for finding it where it stands."""
        L = self.L
        nxt, suf = self._join_rules()
        if not ((nxt and nxt[0]) or suf):
            return
        ask = sorted(x for x in (set(nxt[0] if nxt else ()) | suf) if x in df)
        if not ask:
            return
        pids = sorted({p for (p,) in self.c.execute(
            "SELECT DISTINCT pair_id FROM tok WHERE word IN (%s)" % ",".join("?" * len(ask)), ask)})
        lk = self.lookup
        at = self._join_at

        for n in range(0, len(pids), 900):
            self.check()
            chunk = pids[n:n + 900]
            for pid, src in self.c.execute("SELECT id, src FROM pair WHERE id IN (%s)"
                                           % ",".join("?" * len(chunk)), chunk):
                toks = L.split_words(src)
                fs = [self.fold(lk._bare(t, L)) for t in toks]
                used, add = set(), []
                i = 0
                while i + 1 < len(toks):
                    jf = at(toks, fs, i) if fs[i] and fs[i + 1] else None
                    if jf:
                        add.append(jf)
                        used |= {i, i + 1}
                        self.apart.setdefault(jf, set()).add(fs[i] + " " + fs[i + 1])
                        i += 2
                    else:
                        i += 1
                if not add:
                    continue
                rest = {fs[k] for k in range(len(fs)) if k not in used and fs[k]}
                orig = set(x for x in fs if x)
                add = tuple(dict.fromkeys(x for x in add if x not in orig))
                drop = frozenset(fs[k] for k in used if fs[k] not in rest)
                if not add and not drop:
                    continue
                self.rejoin[pid] = (add, drop)
                for x in drop:
                    if x in df:
                        df[x] -= 1
                        if df[x] <= 0:
                            del df[x]
                for x in add:
                    df[x] = df.get(x, 0) + 1
        self.has["joined"] = len(self.rejoin)

    def written_phrases(self, df):
        """RULE_WRITTEN_PHRASES: the written heads the index has no word for, found in the sentences of a language written
        without spaces: where the sentence's own cut (the one its index was made by) has the head as two or more whole
        pieces side by side, never inside a piece and never across a comma.  {pair id: [(head, its pieces)]} in
        `phrases`, and the head counted in `df`, so it is ranked, levelled and taken in as any word of the sentences.

        A PHRASE HAS ITS OWN READING OF THE SENTENCE, the pieces read as one word (`joined`, asked for its word); every
        other word's stays what it was, so 没有 and 人 keep their sentences.  A head a longer one holds there is not
        found.  A form of a dictionary's entry stays the dictionary's, as where the index has the word."""
        L, units = self.L, self.written_units_of
        if L.spaced or not units or not RULE_WRITTEN_PHRASES:
            return
        lk, by_two = self.lookup, {}
        for f in units:
            if len(f) > 1 and not lk.headwords(L.code, f):
                by_two.setdefault(f[:2], []).append(f)
        if not by_two:
            return
        cutter = (self.corpus.cut_rules(L.key, self.G.code) or 1) >= 2
        for n, (pid, src) in enumerate(self.c.execute("SELECT id, src FROM pair")):
            if n % 5000 == 0:
                self.check()
            text = self.fold(src)
            near = [f for i in range(len(text) - 1) for f in by_two.get(text[i:i + 2], ()) if text.startswith(f, i)]
            if not near:
                continue
            starts, ends, pieces, at = {}, {}, [], 0
            for x in lk._segment(self.lk_conn, lk._bare(src, L), L, cutter=cutter, alone=True):
                x = self.fold(lk._bare(x, L))
                i = text.find(x, at) if x else -1
                if i < 0:
                    continue
                starts[i], at = len(pieces), i + len(x)
                ends[at] = len(pieces)
                pieces.append((i, x))
            got = []                 # (from, to, head, first piece, last)
            for f in dict.fromkeys(near):
                i = text.find(f)
                while i >= 0:
                    a, b = starts.get(i), ends.get(i + len(f))
                    if a is not None and b is not None and b > a and "".join(x for _i, x in pieces[a:b + 1]) == f:
                        got.append((i, i + len(f), f, a, b))
                        break
                    i = text.find(f, i + 1)
            whole = {x for _i, x in pieces}
            kept = []
            for i, j, f, a, b in got:
                if f in whole or any(x <= i and j <= y and y - x > j - i for x, y, *_ in got):
                    continue
                kept.append((f, frozenset(x for _i, x in pieces[a:b + 1])
                             - {x for k, (_i, x) in enumerate(pieces) if not a <= k <= b}))
                df[f] = df.get(f, 0) + 1
            if kept:
                self.phrases[pid] = kept
        self.rule_counts["written phrases: sentences that hold one"] = len(self.phrases)

    def joined(self, pid, words, w=None):
        """A pair's words as `tok` holds them, with its joins (`rejoin`) made; for a written phrase (`w`, found in the
        pair by written_phrases) with its pieces read as the one word it is, where the first of them stands."""
        for f, drop in (self.phrases.get(pid) or ()) if w is not None and self.phrases else ():
            if f in w.forms:
                at = next((i for i, x in enumerate(words) if x in drop), len(words))
                return [x for x in words[:at] if x not in drop] + [f] + [x for x in words[at:] if x not in drop]
        r = self.rejoin.get(pid) if self.rejoin else None
        if not r:
            return words
        add, drop = r
        return [f for f in words if f not in drop] + [f for f in add if f not in words]

    def lengths(self):
        """The sentence lengths this corpus prefers (see LENGTH_SHARES): `self.lens`
        {short, min, max, mid: [lo, hi], by: corpus|default, pairs}, in `tok`'s words.
        One read of `tok` in row order, which is pair order (under a second for
        Italian-English's 700,000 pairs)."""
        hist, cur, n, pairs = {}, None, 0, 0
        # TATOEBA'S OWN: the pairs from outside (CoVoST's 250,000 short ones) never move the range
        for (pid,) in self.c.execute("SELECT pair_id FROM main.tok"):
            if pid != cur:
                if cur is not None:
                    hist[n] = hist.get(n, 0) + 1
                    pairs += 1
                cur, n = pid, 0
            n += 1
        if cur is not None:
            hist[n] = hist.get(n, 0) + 1
            pairs += 1
        self.lens = lengths_from(hist)
        return self.lens

    def level1_max(self):
        """The most different words a sentence of level 1 has without being ranked last (RULE_LEVEL1_LENGTH)."""
        if not RULE_LEVEL1_OWN_LENGTH:
            return LEVEL1_MAX_WORDS
        lens = getattr(self, "lens", None) or {"min": SENT_MIN_WORDS}
        return max(LEVEL1_MAX_WORDS, lens["min"] + LEVEL1_MAX_WORDS - SENT_MIN_WORDS)

    def push(self, w, item):
        """Weigh a candidate (-score, pid, first, n, dup, form, hard) for the word's pool of POOL.
        ONE ITEM PER SENTENCE OF THE LANGUAGE LEARNED: the corpus holds one row per translation, and
        one sentence may have eight (Italian's tu, Lei, voi, masculine, feminine: "Have you ever
        climbed Mt. Fuji?" is six rows), each with the same words and so the same score.  They
        filled the pool, and `choose` then kept one of them (en-it: *ever* 3,960 sentences in the
        corpus, 2 in the pack).  The first row stands for its sentence (one translation is what an
        exercise shows); the key is its `dup`, the set of its words, which `choose` never keeps twice."""
        dup = item[4]
        if dup in w.in_pool:
            self.lost(w.key, "same sentence again")
            return
        if len(w.pool) < POOL:
            heapq.heappush(w.pool, item)
            w.in_pool.add(dup)
        else:
            out = heapq.heappushpop(w.pool, item)
            if out is not item:
                w.in_pool.discard(out[4])
                w.in_pool.add(dup)
            if self.why is not None:
                self.lost(w.key, "out of the pool")

    def scan(self, at):
        """Every pair once, by its words: each pair is a candidate for the
        words of it in its own band (the rarest band it holds).  The pairs'
        words are read off `tok` in row order, which is pair order, so no
        sentence is read and nothing per pair is kept but the best few."""
        flevel, frank, fkey, words = self.flevel, self.frank, self.form_key, self.words
        joined = self.joined
        total = self.c.execute("SELECT MAX(rowid) FROM tok").fetchone()[0] or 1
        cur_pid, first, bag = None, 0, []

        short_n, max_n = self.lens["short"], self.lens["max"]
        xgrp, xlow, level1_max = self.xgrp, self.xlow, self.level1_max()
        # C (a0.8.5): with the sentence model a pool is weighed without the group, so that a later group's more
        # faithful pair is not pushed out before its score is known; rank_pass puts the band and the group in
        ranked_later = self.scoring is not None

        def done(pid, first, bag):
            n = len(bag)
            if n < short_n or n > max_n:
                if self.why is not None:
                    for k in {fkey.get(f) for f in joined(pid, bag)}:
                        self.lost(k, "length")
                return
            weigh(pid, first, joined(pid, bag), n)
            for f, drop in self.phrases.get(pid, ()):
                w = words.get(fkey.get(f))
                if w is not None:
                    weigh(pid, first, joined(pid, bag, w), n, only=w.key)

        def weigh(pid, first, bag, n, only=None):
            # `only`: a written phrase, in its own reading of the sentence (written_phrases)
            lv = [flevel.get(f, LEVELS) for f in bag]
            top = max(lv)
            if top <= 0:
                return
            dup = hash(frozenset(bag))
            # THE SENTENCE'S OWN BAND, and the bands below it while no more than HELP_WORDS of its
            # words are harder than the band (HELP_FALLBACK as a fallback, scored after), each one a
            # word of the pack (a form the dictionary does not know has no meaning to show): those
            # harder words are tapped for their meaning on the study page, and the sentence is scored
            # below the band's own
            hard = ()
            why, reached, offered = "band", set(), set()
            for band in sorted(set(lv), reverse=True):
                if band <= 0 or len(hard) > HELP_FALLBACK:
                    break
                if any(fkey.get(f) is None for f in hard):
                    why = "harder word unknown"
                    break
                reached.add(band)
                mine = {}
                for f, x in zip(bag, lv):
                    k = fkey.get(f)
                    if k is not None and x == band and k not in mine and only in (None, k):
                        mine[k] = f
                # THE WORD BEING TAUGHT IS THE RAREST IN IT (the specification) where the sentences
                # allow: the sentence's single rarest form (of those not glossed for it) is preferred,
                # by RAREST_FIRST, for its word; another word of the same band may still take it
                # after.  As a filter the rule took Persian from three levels to two and gave the
                # commonest words of every band almost nothing, since a common word is seldom the
                # rarest of a sentence (measured, docs/words.md)
                rarest = max(frank.get(x, 1 << 20) for x in bag if x not in hard)
                cost = HELP_COST * len(hard) + (HELP_FALLBACK_COST if len(hard) > HELP_WORDS else 0.0)
                for k, f in mine.items():
                    others = [frank.get(x, 1 << 20) for x in bag if fkey.get(x) != k]
                    s = self.score(others, n) + cost + (0.0 if frank.get(f) == rarest else RAREST_FIRST)
                    if xgrp and not ranked_later:
                        s += GROUP_STEP * xgrp.get(pid, 0)
                    if pid in xlow or (RULE_LEVEL1_LENGTH and band == 1 and n > level1_max):
                        s += LOW_STEP
                    self.push(words[k], (-s, pid, first, n, dup, f, hard))
                    offered.add(k)
                hard = hard + tuple(f for f, x in zip(bag, lv) if x == band)
            if self.why is not None and only is None:
                # the words of the bands the loop never reached: refused by the band rule, or because a
                # harder word has no word of the pack to gloss it
                for k in {fkey.get(f) for f, x in zip(bag, lv) if x > 0 and x not in reached} - offered:
                    self.lost(k, why)

        for i, (rowid, word, pid) in enumerate(
                self.c.execute("SELECT rowid, word, pair_id FROM tok")):
            if pid != cur_pid:
                if bag:
                    done(cur_pid, first, bag)
                cur_pid, first, bag = pid, rowid, []
            if i % 50000 == 0:
                at(rowid / float(total))
            bag.append(word)
        if bag:
            done(cur_pid, first, bag)

    def part_key(self, p):
        """The word of the pack a piece of an expression (folded) is a form of: داشتن for دارم, rufen for rufe;
        the piece itself where the pack groups it under none."""
        return p if p in self.words else self.form_key.get(p, p)

    def expression_list(self):
        """[(key, head, entry ids, multi, [(piece keys, ...)], {spellings written together})]: every expression
        the dictionary has, built once.  A headword of two to four words (دوست داشتن, give up, luna di miele) is
        an expression of its own (multi 1); a one-word headword whose form rows hold its pieces apart, none of
        them a form of the headword itself (German anrufen's "rufe an", "ruft an"), is an expression of that
        word (multi 0).  A verb's own forms with a helper (Persian کرده است of کردن, "خواهم کرد") are no
        expression: one of their pieces is the verb."""
        if getattr(self, "_expr_list", None) is not None:
            return self._expr_list
        df, entries = self.df, self.entries
        heads = {}
        for fh, ids in self.by_head.items():
            if " " not in fh:
                continue
            ids = [e for e in ids if entries[e][1] not in _NOT_WORDS and entries[e][1] != "name"]
            if ids and len(fh.split()) <= 4:
                heads[fh] = [fh, entries[ids[0]][0], ids, 1, set(), {fh}]
        want = {e: fh for fh, h in heads.items() for e in h[2]}
        single = {}
        # the headword's own forms of one word, as the dictionary lists them: a spelling that holds one is a tense of the
        # word (its participle given to another word here), no separable verb's pieces
        own, self._own_tense = {}, {}
        if RULE_OWN_TENSE:
            spaced = {e for (e,) in self.dict.execute("SELECT DISTINCT entry_id FROM form WHERE instr(form, ' ') > 0")} - set(want)
            for form, eid in self.dict.execute("SELECT form, entry_id FROM form WHERE instr(form, ' ') = 0"):
                if eid in spaced and eid in entries:
                    own.setdefault(self.fold_head(entries[eid][0]), set()).add(self.fold_head(form))
        for form, eid in self.dict.execute("SELECT form, entry_id FROM form WHERE instr(form, ' ') > 0"):
            f = self.fold_head(form)
            parts = f.split()
            if not 1 < len(parts) <= 4 or not all(p in df for p in parts):
                continue
            if eid in want:
                heads[want[eid]][5].add(f)
                continue
            if eid not in entries or entries[eid][1] in _NOT_WORDS or entries[eid][1] == "name":
                continue
            hk = self.fold_head(entries[eid][0])
            if not hk or " " in hk:
                continue
            if any(p == hk or self.part_key(p) == hk for p in parts):
                continue          # the verb's own form with its helper, not a separable verb's pieces
            h = single.get(hk)
            if h is None:
                h = single[hk] = [hk, entries[eid][0], [eid], 0, set(), set()]
            h[5].add(f)
            if any(p in own.get(hk, ()) for p in parts):
                self._own_tense.setdefault(hk, set()).add(f)
        out = []
        for h in list(heads.values()) + list(single.values()):
            spellings = {v for v in h[5] if all(p in df for p in v.split())}
            seqs = {tuple(self.part_key(p) for p in v.split()) for v in spellings}
            if h[3]:
                seqs.add(tuple(self.part_key(p) for p in h[0].split()))
            if not seqs:
                continue
            h[4], h[5] = sorted(seqs), spellings
            if not h[3] and h[0] in self._own_tense:
                # {the word: (the spellings that are its tenses, the pieces no separable spelling of it has)}
                mine = self._own_tense[h[0]] & spellings
                self._own_tense[h[0]] = (mine, seqs - {tuple(self.part_key(p) for p in v.split()) for v in spellings - mine})
            out.append(tuple(h))
        self._expr_list = out
        self._expr_ids = {e[0]: tuple(e[2]) for e in out}
        # each word's expressions, by the word of each piece: which of a sentence's words belong to one
        self._expr_by_key = {}
        for e in out:
            for seq in e[4]:
                for k in set(seq):
                    self._expr_by_key.setdefault(k, []).append((e[0], seq))
        return out

    def own_tense_unnamed(self, ek, ids, found, dst):
        """RULE_OWN_TENSE: is `found` (a spelling, or the piece keys) a tense of the one-word headword whose participle
        is another word's form here, in a sentence whose translation names none of the headword's meanings?"""
        mine = self._own_tense.get(ek)
        return bool(mine and found in mine[isinstance(found, tuple)]
                    and not self.meaning_keys(ek, ids)[1] & self.gx.keys(dst))

    def seq_at(self, toks, seq, gap=MULTI_GAP):
        """The indexes of an expression's pieces (`seq`, piece keys) in `toks` (a sentence's folded words, in
        order), each a word whose key or spelling is the piece's, at most `gap` words between two; None."""
        pk = self.part_key
        n = len(toks)
        for i in range(n):
            if toks[i] != seq[0] and pk(toks[i]) != seq[0]:
                continue
            idx = [i]
            for want in seq[1:]:
                j = idx[-1]
                nxt = next((x for x in range(j + 1, min(j + 2 + gap, n))
                            if toks[x] == want or pk(toks[x]) == want), None)
                if nxt is None:
                    break
                idx.append(nxt)
            else:
                return idx
        return None

    def in_expressions(self, src, w):
        """[(expression key, the indexes of its pieces)] for the expressions of the dictionary a word stands
        in, in a sentence: دوست in "تو را دوست دارم" stands in دوست داشتن."""
        self.expression_list()
        mine = self._expr_by_key.get(w.key)
        if not mine:
            return []
        toks = [x for x in (self.fold(t) for t in src.split()) if x]
        out = []
        for ek, seq in mine:
            if ek == w.key:
                continue
            idx = self.seq_at(toks, seq)
            if idx and any(toks[i] in w.forms or self.part_key(toks[i]) == w.key for i in idx):
                out.append((ek, idx))
        return out

    # -- a compound is one word wherever it stands (a0.8.4, D) ----------
    def cpd_build(self):
        """The compounds of the pack, indexed by their first piece's key (D1): every expression of the dictionary
        (expression_list) that is a word of the pack once `multis` has run -- a word of several words, or a
        separable verb (anrufen) whose pieces stand apart.  {first piece: [(compound key, piece keys, apart ok)]};
        empty where RULE_COMPOUND_IN_SENTENCE is off, for an unspaced language (its segmenter cuts a word whole) and
        without a dictionary."""
        self._cpd_first, self._cpd_seqs, self._cpd_named = {}, {}, {}
        # a language whose verbs part (German rufe ... an, English give ... up as one word's pieces)
        self._parts = bool(self.lookup.rules(self.L.code).get("split_verb"))
        self._apart_rev = {sp: j for j, sps in self.apart.items() for sp in sps}
        self.cpd_seen = set()
        if not RULE_COMPOUND_IN_SENTENCE or self.dict is None or not self.L.spaced:
            return
        for ek, head, ids, multi, seqs, spellings in self.expression_list():
            if ek not in self.words:
                continue
            verb = not multi or not RULE_EXPRESSION_ADJACENT or any(
                self.entries.get(x, ("", ""))[1] == "verb" for x in ids)
            for seq in seqs:
                if len(seq) < 2:
                    continue
                self._cpd_seqs.setdefault(ek, []).append(seq)
                self._cpd_first.setdefault(seq[0], []).append((ek, seq, verb))

    def sent_toks(self, src):
        """A sentence's folded words in order, each place it has one (the corpus's `tok` keeps each word once): the
        text's words as the builder folds them, with the joins the reader makes (`apart`: می کنم is میکنم).  A _Toks:
        the list, and the sentence it was read from (`src`: cpd_finds reads it)."""
        out = _Toks(self._sent_toks(src))
        out.src = src
        return out

    def _sent_toks(self, src):
        if not self.L.spaced:
            return [x for x in self.words_of(src) if x]
        lk, L = self.lookup, self.L
        fs = [x for x in (self.fold(lk._bare(t, L)) for t in L.split_words(src)) if x]
        rev = self._apart_rev
        if not rev:
            return fs
        out, i = [], 0
        while i < len(fs):
            j = rev.get(fs[i] + " " + fs[i + 1]) if i + 1 < len(fs) else None
            if j:
                out.append(j)
                i += 2
            else:
                out.append(fs[i])
                i += 1
        return out

    def _seq_from(self, toks, i, seq, gap=MULTI_GAP):
        """seq_at anchored at word i: the indexes of the pieces, or None."""
        pk = self.part_key
        idx = [i]
        for want in seq[1:]:
            j = idx[-1]
            nxt = next((x for x in range(j + 1, min(j + 2 + gap, len(toks)))
                        if toks[x] == want or pk(toks[x]) == want), None)
            if nxt is None:
                return None
            idx.append(nxt)
        return idx

    def cpd_finds(self, toks):
        """[(compound key, [indexes into toks])], in the order they stand: the compounds of the pack whose pieces
        stand in this sentence in order, together, or apart (MULTI_GAP words between two at most) for a verb.  The
        longer first, then the one together; no word is a piece of two.  With RULE_COMPOUNDS_AS_READ the reading's
        first (cpd_read), then what this search finds beside them."""
        first = self._cpd_first
        if not first or len(toks) < 2:
            return []
        pk = self.part_key
        cands = []
        as_read = RULE_COMPOUNDS_AS_READ and getattr(toks, "src", None) is not None
        read = self.cpd_read(toks) if as_read else []
        for i, t in enumerate(toks):
            for k in {t, pk(t)}:
                for ek, seq, verb in first.get(k, ()):
                    idx = self._seq_from(toks, i, seq)
                    if idx is None:
                        continue
                    together = idx[-1] - idx[0] == len(idx) - 1
                    if as_read and " " not in ek and not self._parts:
                        continue
                    if together or verb:
                        cands.append((-len(seq), not together, i, ek, idx))
        out, used = list(read), {i for _ek, idx in read for i in idx}
        for _n, _apart, _i, ek, idx in sorted(cands):
            if used & set(idx):
                continue
            used |= set(idx)
            out.append((ek, idx))
        out.sort(key=lambda x: x[1][0])
        return out

    def cpd_read(self, toks):
        """The compounds of the pack that the reading finds in this sentence (lib/glossunits.py units, the dictionary
        alone) -> [(compound key, _Idx)], each piece at its word; the auxiliaries a unit carries (दिखाई दे रहा है)
        are no pieces of the compound's card.  Asked only of a sentence that holds every piece of one."""
        memo = self.__dict__.setdefault("_read_memo", {})
        got = memo.get(toks.src)
        if got is not None:
            return got
        pk, first, out = self.part_key, self._cpd_first, []
        keys = [{t, pk(t)} for t in toks]
        have = set().union(*keys)
        if any(all(p in have for p in seq) for k in have for _ek, seq, _v in first.get(k, ())):
            import glossunits
            units = [u for u in glossunits.units(self.L.key, toks.src) or () if len(u["pieces"]) > 1 and u["kind"] != "name"]
            at, start = [], 0
            for t in toks if units else ():
                w = self.locate(toks.src, t, None, start=start)
                at.append(w)
                start = w[0] + w[1] if w else start
            used = set()
            for u in units:
                ek = self.fold_head(u["lemma"])
                seqs = self._cpd_seqs.get(ek)
                if not seqs:
                    continue
                idx = sorted({i for a, b in u["pieces"] for i, w in enumerate(at) if w and w[0] < b and a < w[0] + w[1]})
                if " " not in ek and any(ek in keys[i] for i in idx):
                    continue            # the verb with its own helper (खुल गया): one word, its helper's sentence no less
                own = {p for seq in seqs for p in seq}
                own = [i for i in idx if keys[i] & own]
                idx = _Idx(own if len(own) > 1 else idx)
                if len(idx) < 2 or used & set(idx):
                    continue
                idx.sure = bool(u["sure"])
                used |= set(idx)
                out.append((ek, idx))
        if len(memo) < 200000:
            memo[toks.src] = out
        return out

    def cpd_named(self, ek):
        """The compound's meanings, each as its gloss keys, function words off ({(key, ...)}): its dictionary
        senses where they are in the gloss language, and English's translation tables in the gloss language (C),
        one meaning per item of a table ("buona giornata" is one meaning of two keys, both to be in a sentence).
        Cached."""
        got = self._cpd_named.get(ek)
        if got is None:
            stop = self.gx.stop()
            ks = set()
            if self.dict_gloss:
                ks |= {(k,) for k in self.expr_keys_of(ek) if k not in stop}
            if self.tables is not None and self.G.code != "en":
                for _n, text in self.bridged_senses_of([ek]) if self.bridged else self.tables_by_entries(ek):
                    for item in text.split(","):
                        item = tuple(sorted(set(self.gx.keys(item)) - stop))
                        if item:
                            ks.add(item)
            got = self._cpd_named[ek] = frozenset(ks)
        return got

    def senses_keys(self, key):
        """Every gloss key of the senses a table or a dictionary names for the word, function words too (روی "su,
        sopra": sul is su).  Cached."""
        memo = self.__dict__.setdefault("_senses_keys", {})
        got = memo.get(key)
        if got is None:
            ks = set()
            if self.dict_gloss:
                ks |= set(self.expr_keys_of(key))
            if self.tables is not None and self.G.code != "en":
                for _n, text in self.bridged_senses_of([key]) if self.bridged else self.tables_by_entries(key):
                    ks |= self.gx.keys(text)
            got = memo[key] = frozenset(ks)
        return got

    def gloss_forms_db(self):
        """Where the gloss language's inflections are read: its own dictionary (form -> entry), else a pack of that
        language (G-xx.words.db: form -> key, it-en's for Italian); ("dictionary" | "pack:<pair>", connection,
        query) or None.  Said in has["gloss_forms"].  Cached."""
        got = self.__dict__.get("_gforms_db", False)
        if got is not False:
            return got
        got = None
        db = self.gloss_db()
        if db is not None:
            got = ("dictionary", db, "SELECT DISTINCT e.headword FROM form f JOIN entry e ON e.id = f.entry_id "
                                     "WHERE f.form = ? LIMIT 50")
        else:
            d = CORPUS_DIR
            for name in sorted(os.listdir(d)) if os.path.isdir(d) else ():
                if name.startswith(self.G.code + "-") and name.endswith(".words.db"):
                    try:
                        c = _ro(os.path.join(d, name))
                        c.execute("SELECT 1 FROM form LIMIT 1")
                    except sqlite3.Error:
                        continue
                    got = ("pack:" + name[:-len(".words.db")], c, "SELECT DISTINCT key FROM form WHERE form = ? LIMIT 50")
                    break
        self._gforms_db = got
        if got:
            self.has["gloss_forms"] = got[0]
        return got

    def gloss_heads(self, tok):
        """The gloss words a token of a translation may be: itself, with an elided article or an articled
        preposition peeled (l'acqua acqua, sul su), and the headwords whose form each is.  Cached."""
        memo = self.__dict__.setdefault("_gheads", {})
        got = memo.get(tok)
        if got is not None:
            return got
        bare = {tok}
        code = self.G.code
        if code in _ELIDING:
            for ap in "'\u2019":
                head, sep, rest = tok.rpartition(ap)
                if sep and rest and 0 < len(head) <= _ELIDED_MAX:
                    bare.add(rest)
        art = _ARTICLED.get(code, {})
        bare |= {art[x] for x in list(bare) if x in art}
        out = set(bare)
        src = self.gloss_forms_db()
        if src is not None:
            for x in bare:
                for spelt in dict.fromkeys((x, x.lower())):
                    out |= {r[0] for r in src[1].execute(src[2], (spelt,))}
        got = memo[tok] = frozenset(k for x in out for k in self.gx.keys(x))
        return got

    def named_form(self, key, trans):
        """Is this translation a form of a word a table or a dictionary names for the word (C2, a0.8.4): one of its
        words, its articles peeled and through the gloss language's forms, the named word or KIN of it?"""
        nk = self.senses_keys(key)
        if not nk:
            return False
        for _s, tok in self.gx.tokens(trans):
            for b in self.gloss_heads(tok):
                if any(self.kin(a, b) for a in nk):
                    return True
        return False

    def tables_by_entries(self, ek):
        """An English compound's tables in the gloss language (en-it's "give up": rinunciare): [(line, text)]."""
        ids = (getattr(self, "_expr_ids", None) or {}).get(ek)
        if not ids or not self.tr_senses:
            return []
        keep = self.line_pos, self.line_tier, getattr(self, "line_src", {})
        try:
            return self._tables_of(list(ids))
        finally:
            self.line_pos, self.line_tier, self.line_src = keep

    @staticmethod
    def kin(a, b):
        """Two gloss keys that are one word's forms: equal, or (an unstemmed gloss language) sharing the first
        KIN_SHARE of the shorter's letters, four at least (ordinare and ordinato, rinunciare and rinuncerà)."""
        if a == b:
            return True
        n = min(len(a), len(b))
        if n < 5:
            return False
        p = 0
        while p < n and a[p] == b[p]:
            p += 1
        return p >= max(4, math.ceil(KIN_SHARE * n))

    def cpd_carried(self, ek, dst, together, linked=None, idx=None):
        """Does a sentence carry the compound found in it (D1)?  One nobody translated: where its pieces stand
        together.  A translated one: where its translation holds a word that names one of the compound's meanings
        (cpd_named), or, where nothing names them, where the alignment links the compound (one token) to a word of
        the translation that is no function word (`linked`, those words' keys).  Else its pieces are words of
        their own there.  `idx`: the find; one the reading is sure of (cpd_read) asks nothing of the translation."""
        if getattr(idx, "sure", False):
            return True
        if not dst:
            return together
        named = self.cpd_named(ek)
        if named:
            dk = self.gx.keys(dst)
            return any(all(any(self.kin(a, b) for b in dk) for a in item) for item in named)
        if linked:
            return bool(set(linked) - self.gx.stop())
        return False

    def toks_finds(self, src):
        """(sent_toks, cpd_finds) of a sentence, kept for the build (a sentence is read by each of its words)."""
        memo = self.__dict__.setdefault("_tf_memo", {})
        got = memo.get(src)
        if got is None:
            toks = self.sent_toks(src)
            got = (toks, self.cpd_finds(toks))
            if len(memo) < 200000:
                memo[src] = got
        return got

    def piece_here(self, s, w):
        """The compound a word stands inside in this sentence, where every place it has there is a piece of one the
        sentence carries (D3: no card asks a piece of a compound in its sentence); None.  Never for the compound's
        own card."""
        if not self._cpd_first or not s.get("src"):
            return None
        toks, finds = self.toks_finds(s["src"])
        if not finds:
            return None
        if w.multi:
            return self.compound_inside(s, w, toks, finds)
        def its(t):
            return t in w.forms or t == w.key or self.part_key(t) == w.key
        # a token written in two (می کنم, read as one: sent_toks) holds the word where one of its parts is it
        mine = [i for i, t in enumerate(toks) if its(t) or (" " in t and any(its(x) for x in t.split()))]
        if not mine:
            return None
        inside = {}
        for ek, idx in finds:
            if ek == w.key:
                return None
            for i in idx:
                inside[i] = (ek, idx)
        if not all(i in inside for i in mine):
            return None
        dst = s.get("dst") or ""
        links = None
        for i in mine:
            ek, idx = inside[i]
            together = idx[-1] - idx[0] == len(idx) - 1
            linked = None
            if dst and not self.cpd_named(ek):
                if links is None:
                    links = self.links_of(toks, dst, self.english_of(s), finds, src=s.get("src")) or ()
                linked = links[1].get(ek) if links else None
            if not self.cpd_carried(ek, dst, together, linked, idx):
                return None
        return inside[mine[0]][0]

    def compound_inside(self, s, w, toks, finds):
        """The longer compound a compound's every place in this sentence stands inside (از دست دادن over دست
        دادن), where the sentence carries it: the sentence is the longest compound's (cpd_finds), and the shorter
        compound's card takes another (D3 for a compound's own card, a0.8.4); None."""
        if any(ek == w.key for ek, _idx in finds):
            return None
        pk, mine = self.part_key, []
        for i, t in enumerate(toks):
            for k in {t, pk(t)}:
                for ek, seq, _verb in self._cpd_first.get(k, ()):
                    if ek == w.key:
                        idx = self._seq_from(toks, i, seq)
                        if idx is not None and idx not in mine:
                            mine.append(idx)
        if not mine:
            return None
        over = []
        for idx in mine:
            got = next(((ek, ix) for ek, ix in finds if len(ix) > len(idx) and set(idx) <= set(ix)), None)
            if got is None:
                return None
            over.append(got)
        dst = s.get("dst") or ""
        links = None
        for ek, ix in over:
            linked = None
            if dst and not self.cpd_named(ek):
                if links is None:
                    links = self.links_of(toks, dst, self.english_of(s), finds, src=s.get("src")) or ()
                linked = links[1].get(ek) if links else None
            if not self.cpd_carried(ek, dst, ix[-1] - ix[0] == len(ix) - 1, linked, ix):
                return None
        return over[0][0]

    def cpd_in(self, src, dst, en=None):
        """[(compound key, [(at, len)] of its pieces in src, together)] that this sentence carries (D1)."""
        if not self._cpd_first:
            return []
        toks, finds = self.toks_finds(src)
        if not finds:
            return []
        out = []
        links = None
        # EACH WORD WHERE IT STANDS (a0.8.5): the sentence's words located once, in order, and each piece of a find at
        # its own word's place.  Looked for from the sentence's start for each find, the same compound twice was
        # written twice at the first one's place, and "had ... to" after an earlier «had» at that «had»
        at_tok, start = [], 0
        for t in toks:
            got = self.locate(src, t, None, start=start)
            at_tok.append(got)
            if got is not None:
                start = got[0] + got[1]
        for ek, idx in finds:
            together = idx[-1] - idx[0] == len(idx) - 1
            linked = None
            if dst and not self.cpd_named(ek):
                if links is None:
                    links = self.links_of(toks, dst, en, finds, src=src) or ()
                linked = links[1].get(ek) if links else None
            if not self.cpd_carried(ek, dst, together, linked, idx):
                continue
            places = [at_tok[i] for i in idx]
            if places and None not in places:
                out.append((ek, places, together))
        return out

    def multis(self, at):
        """The dictionary's expressions, found in the sentences (give up, دوست داشتن, anrufen's pieces).
        Bounded per expression, never for all of them together: each is looked for in at most MULTI_SAMPLE
        sentences of its rarest piece's word (any of its forms), and no more once MULTI_ENOUGH of them hold it
        (or, for an expression whose rarest piece is too rare to lift it above the last level, once POOL do:
        its count changes nothing).  What one finds does not depend on what the others have.  A sentence
        holds an expression where its pieces' words stand in order, at most MULTI_GAP words between two
        (seq_at); the find is marked BY_KEYS where it is not one of the dictionary's own spellings written
        together, and such a sentence is kept only where its translation names the expression (per_word).
        `multi_read` {expression: sentences read}."""
        df = self.df
        exprs = self.expression_list()

        def forms_of(k):
            w = self.words.get(k)
            return sorted(f for f in w.forms | {k} if f in df) if w is not None else ([k] if k in df else [])

        def bound_of(e):
            return max(min(sum(df.get(f, 0) for f in forms_of(k)) for k in seq) for seq in e[4])

        order = sorted(exprs, key=lambda e: (-bound_of(e), e[0]))
        flevel, frank = self.flevel, self.frank
        # the count a word needs to rank above the last level: an expression whose rarest word has fewer
        # sentences is of the last level whatever its count
        edge = BAND_EDGES[-1]
        last_count = self.counts[-edge] if len(self.counts) >= edge else 0
        self.multi_read = {}
        found = 0
        for i, e in enumerate(order):
            ek, head, ids, multi, seqs, spellings = e
            if i % 50 == 0:
                at(i / float(len(order) or 1))
            bound = bound_of(e)
            if not bound:
                continue
            enough = MULTI_ENOUGH if bound >= last_count else POOL
            pats = [re.compile(r"(?:^|\s)" + r"\s+".join(re.escape(p) for p in v.split()) + r"(?=\s|$)")
                    for v in sorted(spellings)]
            seen_pairs, read, checked = {}, set(), 0
            for seq in seqs:
                if len(seen_pairs) >= enough or checked >= MULTI_SAMPLE:
                    break
                rare = min(seq, key=lambda k: sum(df.get(f, 0) for f in forms_of(k)))
                fs = forms_of(rare)
                if not fs:
                    continue
                for pid, src, dst in self.c.execute(
                        "SELECT p.id, p.src, p.dst FROM tok t JOIN pair p ON p.id = t.pair_id WHERE t.word IN (%s) "
                        "LIMIT ?" % ",".join("?" * len(fs)), fs + [MULTI_SAMPLE - checked]):
                    if pid in read:
                        continue
                    read.add(pid)
                    checked += 1
                    toks = [x for x in (self.fold(t) for t in src.split()) if x]
                    joined = " ".join(toks)
                    lit = next((p for p in pats if p.search(joined)), None)
                    if lit is not None:
                        m = lit.search(joined)
                        v = m.group(0).strip()
                        if self.own_tense_unnamed(ek, ids, v, dst):
                            continue
                        # (a one-word headword's pieces are asked of the translation always: its form rows
                        # hold more than separable verbs)
                        seen_pairs[pid] = (src, toks, v, set(v.split()), not multi)
                    else:
                        idx = self.seq_at(toks, seq)
                        if idx is None or self.own_tense_unnamed(ek, ids, seq, dst):
                            continue
                        parts = tuple(toks[x] for x in idx)
                        together = idx == list(range(idx[0], idx[0] + len(idx)))
                        if not together and RULE_EXPRESSION_ADJACENT and multi and not any(
                                self.entries.get(x, ("", ""))[1] == "verb" for x in ids):
                            # fixes.md 26: the pieces of an expression that is no verb only side by side ("fire"
                            # and "out" in "a fire broke out", "es" and "que" in "no es importante que")
                            self.rule_counts["expression apart: not a verb"] += 1
                            continue
                        seen_pairs[pid] = (src, toks, " ".join(parts) if together else parts, set(parts), True)
                    if len(seen_pairs) >= enough:
                        break
            # D1 (a0.8.4): THE PIVOTED PAIRS TOO.  Persian-Italian has 271 direct pairs and 7,759 pivoted ones: an
            # expression looked for in the direct ones only was found 17 times and kept once.  Its pivoted finds
            # are counted (`pivot_finds`); its sentences come from them in per_word (pivoted)
            pivot_finds, p_checked = 0, 0
            if RULE_COMPOUND_IN_SENTENCE and self.pivots and len(seen_pairs) < enough:
                p_read = set()
                for seq in seqs:
                    if len(seen_pairs) + pivot_finds >= enough or p_checked >= MULTI_SAMPLE:
                        break
                    rare = min(seq, key=lambda k: sum(df.get(f, 0) for f in forms_of(k)))
                    fs = forms_of(rare)
                    if not fs:
                        continue
                    for pvid, src, dst in self.c.execute(
                            "SELECT p.id, p.src, p.dst FROM ptok t JOIN pivot p ON p.id = t.pivot_id WHERE t.word IN (%s) "
                            "LIMIT ?" % ",".join("?" * len(fs)), fs + [MULTI_SAMPLE - p_checked]):
                        if pvid in p_read:
                            continue
                        p_read.add(pvid)
                        p_checked += 1
                        toks = [x for x in (self.fold(t) for t in src.split()) if x]
                        joined = " ".join(toks)
                        lit = next((m for m in (p.search(joined) for p in pats) if m), None)
                        if self.own_tense_unnamed(ek, ids, lit.group(0).strip() if lit else seq, dst):
                            continue
                        if lit is None:
                            idx = self.seq_at(toks, seq)
                            if idx is None:
                                continue
                            if idx[-1] - idx[0] != len(idx) - 1 and RULE_EXPRESSION_ADJACENT and multi and not any(
                                    self.entries.get(x, ("", ""))[1] == "verb" for x in ids):
                                continue
                        pivot_finds += 1
                        if len(seen_pairs) + pivot_finds >= enough:
                            break
            self.multi_read[ek] = checked + p_checked
            if not seen_pairs and not pivot_finds:
                continue
            w = self.words.get(ek) if not multi else None
            if w is None:
                # (a separable verb whose infinitive no sentence writes, anrufen, is a word of its own too)
                w = _Word(ek, head)
                w.multi = multi
                w.entries = sorted(ids)
                w.pos = self.entries[w.entries[0]][1]
                w.forms = set(spellings) if multi else {ek}
                w.count = max(1, int(round((len(seen_pairs) + pivot_finds) * bound
                                           / float(max(checked + p_checked, 1)))))
                w.rank = len(self.counts) - bisect.bisect_right(self.counts, w.count) + 1
                w.level = level_of(w.rank)
            for pid, (src, toks, v, vparts, by_keys) in seen_pairs.items():
                n = len(toks) - len(vparts) + 1
                if n < self.lens["short"] or n > self.lens["max"]:
                    continue
                # (read as the reader reads it, joins and all (`rejoin`): once most of their places are joins, نمی
                # and توانم alone count as rare, and «نمی توانم ... تحمل کنم» was lost to تحمل کردن)
                add, drop = self.rejoin.get(pid, ((), ()))
                rest = [t for t in toks if t not in vparts and t not in drop] + [t for t in add if t not in vparts]
                if any(flevel.get(t, LEVELS) > w.level for t in rest):
                    continue
                s = self.score([frank.get(t, 1 << 20) for t in rest], n)
                self.push(w, (-s, pid, BY_KEYS if by_keys else -1, n, hash(frozenset(toks)), v, ()))
            w.pivot_finds = pivot_finds
            if (w.pool or pivot_finds) and ek not in self.words:
                self.words[ek] = w
                found += 1
        self.has["multi"] = found

    # -- the helps: chunks, pictograms, WordNet, synonyms ---------------
    def dictionary_helps(self):
        """What the dictionary gives besides its words: whether its senses are in the gloss language, and the
        translation tables.  Once, from load_words (the basic concepts a word is moved for need them, 7.2)
        or load_helps."""
        if getattr(self, "_dict_helps", False):
            return
        self._dict_helps = True
        # the dictionary's senses are in the gloss language? (English, as
        # Parseh fetches them): then they name senses and give word.gloss
        self.dict_gloss = bool(self.dict) and (
            (dict(self.dict.execute("SELECT key, value FROM meta")).get("senses_lang") or "en")
            .strip().lower() == self.G.code)
        self.dict_licence = (dict(self.dict.execute("SELECT key, value FROM meta")).get("licence", "")
                             if self.dict else "")
        self.has["senses_by"] = "dictionary+corpus" if self.dict_gloss else "corpus"
        self.load_tables()
        # the tables until load_helps reads the gloss language's dictionary backwards (core_moves asks first)
        self.en_senses = self.tr_senses or self.bridged

    def load_helps(self):
        G = self.G
        self.dictionary_helps()
        self.synonyms = None
        self.lexnames = None
        try:
            import getsyn                                     # noqa: E402
            mt = getsyn.MT_DIR
        except Exception:
            mt = os.path.join(ROOT, "mt")
        if G.code == "en":
            p = os.path.join(mt, "synonyms.en.json")
            if os.path.isfile(p):
                with builtins.open(p, encoding="utf-8") as fh:
                    doc = json.load(fh)
                try:
                    import getsyn                             # noqa: E402
                    self.synonyms = getsyn.keyed_now(doc)     # a table keyed before care left car
                except Exception:
                    self.synonyms = doc.get("synonyms") or {}
        p = os.path.join(mt, "lexnames.en.json")
        if os.path.isfile(p) and self.dict:
            with builtins.open(p, encoding="utf-8") as fh:
                self.lexnames = json.load(fh).get("classes") or {}
        self.has["synonyms"] = bool(self.synonyms)
        self.has["lexnames"] = bool(self.lexnames)
        self.load_pictograms()
        self.load_backward()
        # an English word's senses in the gloss language: the tables, else the backward reading
        self.en_senses = self.tr_senses or self.bridged or bool(self.backward)
        self.load_chunks()

    def load_pictograms(self):
        """The ARASAAC lists the words are looked up in: the language's own, and the English one for a
        word the own list does not name.  Word by word (owner, 2026-12-03): Persian's own list names
        about half of a level's words, and many of the others have an English gloss the English list
        names (the list of a language is far shorter than the English one)."""
        self.pict_by, self.pict_by_en = {}, {}
        self.pict_via_en = False
        self.pict_en_keys = set()
        self.pfacts = {}
        self.pict_first, self.pict_exact = {}, {}
        try:
            import getarasaac as ga                           # noqa: E402
            import arasaacsearch as asr                       # noqa: E402
        except Exception:
            self.has["pictograms"] = False
            return
        here = ga.locales_here() if os.path.isdir(ga.folder()) else []

        def index(loc, types=False):
            # folded keyword -> {pictogram: {keyword type}}; the own list also keeps each keyword as written
            # (exact_form), for RULE_PICT_AS_WRITTEN (fixes.md 6 G); and each pictogram's first keyword, folded
            # (the pack's `first` column)
            by, first, exact = {}, self.pict_first.setdefault(loc, {}), self.pict_exact.setdefault(loc, {})
            for pid, entries in (ga.words(loc) or {}).items():
                head = next((e.get("k") for e in entries if isinstance(e, dict) and e.get("k")), None)
                if head:
                    first[int(pid)] = asr.fold(head)
                for e in entries:
                    if not isinstance(e, dict):
                        continue
                    for k in (e.get("k"), e.get("p")):
                        if k:
                            exact.setdefault(int(pid), set()).add(_exact_form(k))
                        f = asr.fold(k)
                        if f and types:
                            by.setdefault(f, {}).setdefault(int(pid), set()).add(e.get("t"))
                        elif f:
                            by.setdefault(f, {}).setdefault(int(pid), set()).add((e.get("t"), _exact_form(k)))
            return by
        own = self.L.code in here
        # the English list through the English gloss needs the dictionary (its meanings are English
        # whatever the gloss language); an English word has nothing to go through
        via = "en" in here and self.L.code != "en" and self.dict is not None
        if not own and not via:
            self.has["pictograms"] = False
            return
        self.afold = asr.fold
        if own:
            self.pict_by = index(self.L.code)
        if via:
            self.pict_by_en = index("en", types=True)
        self.pict_via_en = not own
        facts = ga.facts() or {}
        self.pfacts = facts.get("pictograms", facts) if isinstance(facts, dict) else {}
        self.has["pictograms"] = self.L.code if own else "en"
        self.has["categories"] = any(isinstance(v, dict) and v.get("c")
                                     for v in list(self.pfacts.values())[:200])

    def load_tables(self):
        """Wiktionary's translation tables (lookup's `translation`, C10 of 2026-12-03), where the
        English dictionary has them.

        An ENGLISH word glossed in another language (en-it): its dictionary's meanings are English
        definitions, so the word had no gloss and its senses were split by the sentences alone.  The
        tables name its Italian words, a table a sense: they stand for the senses (`table_senses`),
        the sentences pick among them as among a dictionary's own lines, and the gloss is the
        table's words the sentences use.

        Another language glossed in English (fa-en, it-en), when the English dictionary is here
        too: an English entry whose table names the word confirms that English word as one of its
        translations, which is kept on fewer sentences than the corpus alone asks (wordsense.find's
        `confirmed`).  A dictionary built before the tables builds the pack as before."""
        self.tables, self.tr_senses = None, False
        self.table_glossed, self.table_confirmed = set(), set()
        self.has["translation_tables"] = False
        L, G = self.L, self.G

        def has_lang(c, code):
            try:
                return c.execute("SELECT 1 FROM translation WHERE lang = ? LIMIT 1", (code,)).fetchone()
            except sqlite3.Error:
                return None
        if L.code == "en" and G.code != "en" and self.dict is not None and not self.dict_gloss:
            if has_lang(self.dict, G.code):
                self.tables, self.tr_senses = self.dict, True
        elif G.code == "en" and L.code != "en":
            p = self.lookup.path_for("en")
            if os.path.isfile(p):
                c = _ro(p)
                if has_lang(c, L.code):
                    self.tables = c
                else:
                    c.close()
        elif RULE_TABLES_BRIDGED and L.code != "en" and not self.dict_gloss:
            # C (a0.8.4): A PAIR WITHOUT ENGLISH.  English's tables list words of many languages under one English
            # sense, so two words in the same table translate each other (سفارش دادن and ordinare under "order":
            # to request some product or service); a table that names the word and words of the gloss language is
            # a sense of the word (bridged_senses_of)
            p = self.lookup.path_for("en")
            if os.path.isfile(p):
                c = _ro(p)
                if has_lang(c, L.code) and has_lang(c, G.code):
                    self.tables, self.bridged = c, True
                else:
                    c.close()
        if self.tables is not None:
            self.has["translation_tables"] = ("bridged" if self.bridged else "senses" if self.tr_senses
                                              else "confirm")
            self.has["senses_by"] = ("tables+corpus" if (self.tr_senses or self.bridged)
                                     else self.has["senses_by"])

    def table_senses(self, w):
        """[(line, text)] for an English word glossed in another language: per table, its words
        in the gloss language ("cane, cagna").  `line` is the entry's sense line the table stands
        under, counted over the word's entries in id order as senses_of counts them, or for a
        table under the page a number past every entry's last line: it says which table a
        translation came from, as dict_sense says which line.

        A FORM TAKES ITS BASE WORD'S TABLES (4.2).  Wiktionary keeps the tables on the lemma's page:
        "is" has a page of its own and no table, "be" has twenty; "got", "him" and "them" are the same.
        Where the word's own entries have no table in the gloss language, those of the word it is a
        form of are read (base_entries), as base_gloss reads a dictionary's base word.  Where neither
        has one, the gloss language's own dictionary is read backwards (backward_senses)."""
        self.line_pos, self.line_tier = {}, {}
        if self.bridged:
            keys = [w.key]
            if w.entries and not w.multi:
                # A FORM TAKES ITS BASE WORD'S TABLES, here through its own dictionary's form rows
                keys += [self.fold_head(self.entries[e][0]) for e in self.base_entries(w) if e in self.entries]
            return self.bridged_senses_of(keys)
        if not w.entries:
            return []
        out = self._tables_of(w.entries) if self.tr_senses else []
        if not out and self.tr_senses:
            base = self.base_entries(w)
            if base:
                out = self._tables_of(base)
        if not out:
            out = self.backward_senses(w)
        return out

    def bridged_senses_of(self, keys):
        """[(line, text)] of a word of a pair without English (C, RULE_TABLES_BRIDGED): each table of English's
        dictionary (one sense of an English entry, or the table under its heading) that names the word (any of
        `keys`, folded as the tables fold) and words of the gloss language, those words its text ("ordinare").  The
        lines are numbered in the tables' order, the English entries' in id order; the English sense each stands
        under is kept as its origin (`line_origin`).  Cached per word."""
        keys = [k for k in dict.fromkeys(keys) if k]
        self.senses_from = "bridged"
        memo = self.__dict__.setdefault("_bridged_memo", {})
        mk = tuple(keys)
        if mk in memo:
            got, pos, origin, heads = memo[mk]
            self.line_pos, self.line_tier, self.line_src = dict(pos), {}, {}
            self.line_origin, self.line_head = dict(origin), dict(heads)
            return list(got)
        self.line_pos, self.line_tier, self.line_src, self.line_origin, self.line_head = {}, {}, {}, {}, {}
        out, pos, origin, heads = [], {}, {}, {}
        if self.tables is not None and keys:
            lk = self.lookup
            forms = set(keys)
            for k in keys:
                f = lk._fold(k, self.L)
                if f:
                    forms.add(f)
            groups, order = {}, []
            for eid, line, heading, sense in self.tables.execute(
                    "SELECT DISTINCT entry_id, line, heading, sense FROM translation WHERE lang = ? AND folded IN (%s) "
                    "ORDER BY entry_id, line, heading" % ",".join("?" * len(forms)), [self.L.code] + sorted(forms)):
                k = (eid, line, heading)
                if k not in groups:
                    groups[k] = [sense, []]
                    order.append(k)
            if order:
                eids = sorted({k[0] for k in order})
                epos, ehead = {}, {}
                for eid_, pos_, head_ in self.tables.execute("SELECT id, pos, headword FROM entry WHERE id IN (%s)" % (
                        ",".join("?" * len(eids))), eids):
                    epos[eid_], ehead[eid_] = pos_, head_
                for eid, line, heading, word in self.tables.execute(
                        "SELECT entry_id, line, heading, word FROM translation WHERE +lang = ? AND entry_id IN (%s) "
                        "ORDER BY entry_id, rowid" % ",".join("?" * len(eids)), [self.G.code] + eids):
                    g = groups.get((eid, line, heading))
                    if g is None or word.count(" ") > 2 or _TABLE_NOT_A_WORD.search(word) or word in g[1]:
                        continue
                    g[1].append(word)
                n = 0
                for k in order:
                    sense, words = groups[k]
                    if not words:
                        continue
                    out.append((n, ", ".join(words[:6])))
                    pos[n] = epos.get(k[0]) or ""
                    origin[n] = sense
                    heads[n] = ehead.get(k[0]) or ""
                    n += 1
        memo[mk] = (out, pos, origin, heads)
        self.line_pos, self.line_origin, self.line_head = dict(pos), dict(origin), dict(heads)
        return list(out)

    def _tables_of(self, entries):
        ids = ",".join("?" * len(entries))
        offset, total = {}, 0
        self.line_pos, self.line_tier = {}, {}
        self.line_src = {}                  # line -> (entry id, its line there or None under the page's heading)
        for eid, sense, pos in self.dict.execute(
                "SELECT id, sense, pos FROM entry WHERE id IN (%s) ORDER BY id" % ids, entries):
            offset[eid] = (total, pos or "")
            total += len((sense or "").split("\n"))
        groups, order = {}, []
        for eid, line, heading, word in self.dict.execute(
                # `+lang`: by the entry's index; the (lang, folded) one read every Italian row per word,
                # and en-it took 216 s instead of 37
                "SELECT entry_id, line, heading, word FROM translation WHERE +lang = ? AND entry_id IN (%s) "
                "ORDER BY entry_id, rowid" % ids, [self.G.code] + list(entries)):
            if eid not in offset or word.count(" ") > 2 or _TABLE_NOT_A_WORD.search(word):
                # a table's row that is an example, not a word ("would": "We sat on the bench")
                continue
            k = (eid, line if line >= 0 else None, heading if line < 0 else None)
            if k not in groups:
                groups[k] = []
                order.append(k)
            if word not in groups[k]:
                groups[k].append(word)
        out, past = [], total
        for k in order:
            base, pos = offset[k[0]]
            if k[1] is not None:
                n = base + k[1]
            else:
                n, past = past, past + 1
            self.line_pos[n] = pos
            self.line_src[n] = (k[0], k[1])
            out.append((n, ", ".join(groups[k][:6])))
        return out

    def base_entries(self, w):
        """The entries of the word this word is a form of: [entry id], one headword's ("is": be's verb).

        The dictionary's form rows say which (is: "present singular third-person" of be).  Of several
        (them: "objective" of they, "objective plural" of it; is: also the plural of the letter i), the
        base of the word's own part of speech, then the one whose note says least (the plainest
        relation), then the commonest headword.  A name, a letter, an abbreviation and an alternative
        or rare spelling are no base."""
        if self.dict is None:
            return []
        own = set(w.entries)
        pos_own = {self.entries[e][1] for e in w.entries if e in self.entries}
        forms = sorted({w.key, self.fold(w.head), w.head} - {""})
        best = None
        for eid, note in self.dict.execute("SELECT entry_id, note FROM form WHERE form IN (%s)" % (
                ",".join("?" * len(forms))), forms):
            if eid in own or eid not in self.entries:
                continue
            head, pos = self.entries[eid]
            if pos in _NOT_WORDS or pos == "name" or not note or _ABBREV_NOTE.search(note) \
                    or _STALE_NOTE.search(note) or _SPELLING_NOTE.search(note) \
                    or self.fold_head(head) == w.key:
                continue
            k = (pos not in pos_own, len(re.split(r"[,\s]+", note.strip())), -self.head_df(eid), eid)
            if best is None or k < best[0]:
                best = (k, head)
        if best is None:
            return []
        head = best[1]
        return sorted(e for e in self.by_head.get(self.fold_head(head), ())
                      if self.entries[e][0] == head and self.entries[e][1] not in _NOT_WORDS
                      and self.entries[e][1] != "name")

    def load_backward(self):
        """The gloss language's own dictionary, read backwards, for an English word glossed in it (4.2):
        {English word: [(gloss-language headword, part of speech)]}, commonest first.

        Wiktionary's tables leave out the commonest words' translations in many languages (no Persian
        row for "he", "do", "she" or "I"); the Persian dictionary glosses او "she, he, they" and کردن
        "to do".  A line counts where one of its parts IS the English word ("he", "to do"; a part
        after a colon too: و "connecting two clauses: and"), never where the word is only inside a
        longer gloss.  Only the pack's own words are kept.  None where that dictionary is not here."""
        self.backward = {}
        self.backward_glossed = 0
        self.has["backward"] = False
        if self.L.code != "en" or self.G.code == "en":
            return
        p = self.lookup.path_for(self.G.code)
        if not os.path.isfile(p):
            return
        want, heads = set(), set()
        for w in self.words.values():
            want.add(w.key)
            want.add((w.head or "").lower())
            heads.add(w.head or "")
        c = _ro(p)
        got = {}
        # (word, head, pos) the backward reading took from a line tagged GLOSS_BLOCKED_TAGS / from one that is not
        self.backward_tagged, self.backward_clean = {}, set()
        st = "sense_tags" if "sense_tags" in _cols(c, "entry") else "''"
        try:
            for head, pos, sense, stags in c.execute("SELECT headword, pos, sense, %s FROM entry" % st):
                if pos in _NOT_WORDS or pos == "name" or not sense:
                    continue
                tls = (stags or "").split("\n")
                for li, line in enumerate(sense.split("\n")):
                    t = _PAREN_RE.sub(" ", line)
                    parts = re.split(r"[,;]", t)
                    m = _AFTER_COLON.match(t.strip())
                    if m:
                        parts += re.split(r"[,;]", m.group(2))
                    for part in parts:
                        orig = " ".join(part.strip(" .:").split())
                        part = orig.lower()
                        if part.startswith("to "):
                            part = part[3:]
                        if len(part) == 1 and orig not in heads:
                            # one letter is the word only as it is written: Persian ر is the note
                            # "D", and no meaning of English d; من "I" is I
                            continue
                        if part in want:
                            lst = got.setdefault(part, [])
                            if (head, pos) not in lst:
                                lst.append((head, pos))
                            bt = _tagset(tls[li] if li < len(tls) else "") & GLOSS_BLOCKED_TAGS
                            if bt:
                                self.backward_tagged.setdefault((part, head, pos), set()).update(bt)
                            else:
                                self.backward_clean.add((part, head, pos))
        finally:
            c.close()
        rank = {}
        freq = os.path.join(CORPUS_DIR, "%s.freq.txt" % self.G.key)
        if got and os.path.isfile(freq):
            need = {h for lst in got.values() for h, _p in lst}
            lk = self.lookup
            with builtins.open(freq, encoding="utf-8") as fh:
                for i, line in enumerate(fh):
                    f = line.strip()
                    if f in need and f not in rank:
                        rank[f] = i
                    else:
                        g = lk._fold(lk._bare(f, self.G), self.G) if f else ""
                        if g in need and g not in rank:
                            rank[g] = i
        far = 1 << 30
        for k, lst in got.items():
            lst.sort(key=lambda hp: (rank.get(hp[0], far), hp[0]))
        self.backward = got
        self.has["backward"] = bool(got)

    def backward_senses(self, w):
        """[(line, text)]: the gloss-language words the backward reading gives this word or the word it
        is a form of, of its part of speech, commonest first, as one sense past its own lines."""
        if not getattr(self, "backward", None):
            return []
        pos_own = {self.entries[e][1] for e in w.entries if e in self.entries}
        keys = [w.key, (w.head or "").lower()]
        base = self.base_entries(w)
        if base:
            keys.append(self.entries[base[0]][0].lower())
            pos_own |= {self.entries[e][1] for e in base}
        heads, clean, met = [], set(), {}
        tagged, untagged = getattr(self, "backward_tagged", None) or {}, getattr(self, "backward_clean", ())
        for k in keys:
            for head, pos in self.backward.get(k, ()):
                if pos_own and pos not in pos_own:
                    continue
                if head not in heads:
                    heads.append(head)
                if (k, head, pos) in untagged or (k, head, pos) not in tagged:
                    clean.add(head)
                else:
                    met.setdefault(head, set()).update(tagged[(k, head, pos)])
        # {head: tags} of the heads that only lines tagged GLOSS_BLOCKED_TAGS gave (fixes.md 29, gloss_kept)
        self.backward_blocked = {h: met[h] for h in heads if h not in clean and h in met}
        if not heads:
            return []
        self.line_pos[BACKWARD_LINE] = next(iter(pos_own), "") if len(pos_own) == 1 else ""
        return [(BACKWARD_LINE, ", ".join(heads[:6]))]

    def confirmed_keys(self, w):
        """The gloss keys of the English entries whose translation table names this word (an
        English headword of one word: "dog" for cane)."""
        forms = sorted({w.key, self.fold(w.head)} - {""})
        if self.tables is None or self.tr_senses or self.bridged or not forms:
            return frozenset()
        out = set()
        for (hw,) in self.tables.execute(
                "SELECT DISTINCT e.headword FROM translation t JOIN entry e ON e.id = t.entry_id "
                "WHERE t.lang = ? AND t.folded IN (%s)" % ",".join("?" * len(forms)),
                [self.L.code] + forms):
            ks = self.gx.keys(hw)
            if len(ks) == 1 and " " not in hw.strip():
                out |= ks
        return frozenset(out)

    def load_chunks(self):
        """The learner's own glossed chunks, from every book and video on the
        shelf in this language glossed in this gloss language."""
        self.chunks = []                 # [(src, dst, ref, origin, whole, words)]
        self.chunk_ix = {}               # folded word -> [chunk index]
        self.shelf = {}                  # "book:<slug>" -> set of folded words
        # what each of those topics is called on the page: the book's or the video's own
        # title, since `book:<slug>` is an address and not a name (meta "shelf")
        self.shelf_titles = {}
        # THE PAIR'S CHOICE AT THE BUILD (a0.8.3, item 8): a book or a video it leaves out gives no chunk and no topic
        self.shelf_off = {}
        self.shelf_read = {}             # topic -> [glossed chunks, hash]: what this build read (meta shelf_read)
        try:
            import wordstore                                  # noqa: E402  (it imports this module)
            choice = wordstore.settings(self.L.key, self.G.code).get("shelf_build")
        except Exception:                                     # noqa: BLE001 -- no store: everything is used
            choice = None
        for kind, name, title, items in self._shelf():
            topic = "%s:%s" % (kind, name)
            if shelf_left_out(choice, topic):
                self.shelf_off[topic] = title or name
                continue
            self.shelf_titles[topic] = title or name
            fp = shelf_print(items)
            if fp[0]:
                self.shelf_read[topic] = fp
            seen = self.shelf.setdefault(topic, set())
            prev_end = True
            for place, src, dst, first in items:
                src = (src or "").strip()
                raw = self.words_of(src) if src else []
                # (the length is the words as written: «مَن می دانَم» is three, read as two)
                ws = self.joined_words(src, raw) if raw else []
                seen.update(ws)
                ends = bool(_SENT_END.search(src))
                whole = (prev_end or first) and ends
                prev_end = ends
                dst = _TEX_MACRO.sub("", dst or "").replace("{", "").replace("}", "").strip()
                if not dst or not (min(3, self.lens["short"]) <= len(raw) <= self.lens["max"]):
                    continue
                i = len(self.chunks)
                self.chunks.append((src, dst, "chunk:%s:%s" % (name, place),
                                    {"source": "chunk", "kind": kind, "book": title,
                                     "slug": name, "place": str(place)},
                                    1 if (whole and len(raw) >= self.lens["short"]) else 0, ws))
                for f in ws:
                    self.chunk_ix.setdefault(f, []).append(i)
        self.has["chunks"] = len(self.chunks)

    def _shelf(self):
        return shelf_items(self.L.code, self.G.code, self.say)

    def shelf_kept(self, o):
        """{topic: chunks the pack keeps} (meta shelf_kept, own books first A3)."""
        by_name = {t.partition(":")[2]: t for t in getattr(self, "shelf_titles", {})}
        out = {}
        try:
            rows = o.execute("SELECT ref FROM sent WHERE ref LIKE 'chunk:%'").fetchall()
        except Exception:                                     # noqa: BLE001
            rows = []
        for (ref,) in rows:
            name = ref.split(":")[1] if ref.count(":") >= 2 else ""
            t = by_name.get(name)
            if t:
                out[t] = out.get(t, 0) + 1
        return out

    # -- one word at a time -----------------------------------------------
    def senses_of(self, w):
        """[(line, text)] of the word's dictionary senses, all its entries in
        id order as one list, plainest-tier first within each entry, the
        stale ones (obsolete, archaic) left out."""
        if not self.dict or not w.entries:
            return []
        out, line = [], 0
        # each line's part of speech and tier, for grammatical() and first_gloss()
        self.line_pos, self.line_tier = {}, {}
        self.line_marked = {}               # line -> a dialect's, a region's or an old line (closed_lines)
        self.aux_here = set()
        self.line_src = {}                  # line -> (entry id, its line there), for own_tagged_lines
        q = "SELECT id, sense, %s, pos FROM entry WHERE id IN (%s) ORDER BY id" % (
            "sense_tags" if "sense_tags" in self._entry_cols() else "''",
            ",".join("?" * len(w.entries)))
        for _eid, sense, tags, pos in self.dict.execute(q, w.entries):
            lines = (sense or "").split("\n")
            tl = (tags or "").split("\n")
            for i, text in enumerate(lines):
                t = tl[i] if i < len(tl) else ""
                if "auxiliary" in (x.strip() for x in t.split(",")):
                    # A LINE THE DICTIONARY TAGS AS AN AUXILIARY'S is the word helping another verb, no meaning
                    # to teach (a0.8.1): داشتن's "to be (doing something)" is the progressive's helper, and
                    # named "be" in every "I am going".  Its gloss word is kept aside: a sentence whose
                    # translation holds it only as a helper is that use, and left out (keep_to_meaning)
                    head = [k for _s, k in self.gx.tokens(_PAREN_RE.sub(" ", text)) if k not in ("to",)]
                    if head:
                        self.aux_here.add(head[0])
                    continue
                tier = self.lookup._sense_rank(t)
                if tier == 0 and _MARKED_HERE.search(t):
                    tier = 1
                self.line_pos[line + i] = pos or ""
                # a dialect's or a region's line (از "I" in Dashtestan, می "but" in Shiraz), never an informal one:
                # نه's "no" is tagged informal and is the word's own
                self.line_marked[line + i] = bool(_DIALECT_TAG.search(t or ""))
                self.line_src[line + i] = (_eid, i)
                text = _social_tail(text)
                if tier < 2 and text.strip():
                    self.line_tier[text.strip()] = tier
                    out.append((line + i, text.strip()))
            line += len(lines)
        return out

    # -- a0.8.5, the meanings brief: where a meaning comes from (G), its unit (E) and the entries the pack keeps (G)
    def line_places(self, w, senses=()):
        """{line: (entry id, its line there, text)} of the word's own entries, counted as senses_of counts them (every
        line of every entry, in id order); a line of a translation table read through English (a pair without
        English) is none of them."""
        out = {}
        if getattr(self, "word_from", "") == "bridged" or not w.entries:
            return out
        db = self.dict if self.dict is not None else getattr(self, "tables", None)
        if db is None:
            return out
        line = 0
        for eid, sense in db.execute("SELECT id, sense FROM entry WHERE id IN (%s) ORDER BY id" % (
                ",".join("?" * len(w.entries))), list(w.entries)):
            lines = (sense or "").split("\n")
            for i, text in enumerate(lines):
                out[line + i] = (eid, i, text)
            line += len(lines)
        return out

    def meaning_via(self, t, place):
        """The English sense a translation table stood under, for a meaning of a pair without English (else '')."""
        if place is None and t.dict_sense >= 0 and getattr(self, "word_from", "") == "bridged":
            return (getattr(self, "word_origin", None) or {}).get(t.dict_sense, "") or ""
        return ""

    def gloss_lines(self, word):
        """The keys of a gloss word's first lines in the gloss language's own dictionary (near by the gloss
        dictionary, E); cached; empty where that dictionary is not here."""
        cache = self.__dict__.setdefault("_gloss_lines", {})
        word = " ".join(_PAREN_RE.sub(" ", word or "").split()).strip()
        word = re.sub(r"^to\s+", "", word)
        if word in cache:
            return cache[word]
        got = frozenset()
        db = self.gloss_db()
        if db is not None and word:
            lines = []
            for (sense,) in db.execute("SELECT sense FROM entry WHERE headword IN (?, ?) AND pos != 'name' ORDER BY id",
                                       (word, word.lower())):
                lines += [x for x in (sense or "").split("\n") if x.strip()]
                if len(lines) >= self.ws.GLOSS_LINES:
                    break
            ks = set()
            for x in lines[:self.ws.GLOSS_LINES]:
                ks |= self.ws.line_keys(x, self.gx)
            got = frozenset(ks)
        cache[word] = got
        return got

    def near_score(self):
        """The sentence model's cosine of two lines, where the model is used (E), else None."""
        if getattr(self, "scoring", None) is None:
            return None
        cpath = self.corpus.path_for(self.L.key, self.G.code)
        wm = self.wm

        def score(a, b):
            try:
                got = self.scoring.score(cpath, [(a, b)])
            except Exception:                                 # noqa: BLE001 -- the lists decide alone
                return None
            v = got.get(wm.pair_hash(a, b))
            self.rule_counts["units: lines compared by the model"] += 1
            return v
        return score

    def english_index(self):
        """A GlossIndex of English, for the English lines of a pair without English (E); its function words are
        English's noise, its definitions' words English's genus."""
        got = self.__dict__.get("_en_index")
        if got is None:
            got = self._en_index = self.gx if self.gx.english else self.ws.GlossIndex("en")
        return got

    def units_of(self, w, trs, lead, kept_by, places, senses=()):
        """The units of the word's meanings (E): ({trans: its unit's leading trans, for a meaning in a unit of its
        own}, {leading trans: 1}).  Without RULE_UNITS_BY_DISTANCE, by sentences as before (SENSE_MIN each)."""
        written = [t for t in trs if t.n or t is lead]
        ws_mod = self.ws
        if not ws_mod.RULE_UNITS_BY_DISTANCE:
            ok = [t for t in written if kept_by.get(t.trans, 0) >= SENSE_MIN]
            if len(ok) < 2:
                return {}, {}
            return {t.trans: t.trans for t in ok}, {t.trans: 1 for t in ok}
        if len(written) < 2:
            return {}, {}
        text_of = dict(senses or ())
        ms = []
        for t in written:
            if t.dict_sense >= 0:
                pl = places.get(t.dict_sense)
                # (a pair without English: the English sense its table stood under says what the line means)
                entry, line, text = pl if pl else (-1, t.dict_sense, self.meaning_via(t, None)
                                                   or text_of.get(t.dict_sense, ""))
                bridged = not pl and getattr(self, "word_from", "") == "bridged"
                # (a pair without English: its lines are English's, read as English is read)
                kx = self.english_index() if bridged else self.gx
                keys = set(ws_mod.line_keys(text, kx))
                if bridged:
                    # the English headword its table stands on: rain the noun and rain the verb are one meaning
                    hw = (getattr(self, "word_heads", None) or {}).get(t.dict_sense) or ""
                    keys |= ws_mod.line_keys(hw, kx)
                ms.append(ws_mod.Meaning(t.trans, entry, line, keys, text, word=t.shown or t.trans,
                                         pos=self.meaning_pos(entry, t.dict_sense, bridged)))
            else:
                ms.append(ws_mod.Meaning(t.trans, None, None, (), t.shown or t.trans, word=t.shown or t.trans,
                                         name=t.kind == "name"))
        why = {}
        unit = ws_mod.units(ms, self.synonyms, self.gloss_lines if self.gloss_db() is not None else None,
                            self.near_score(), why)
        if any(len(k) == 3 for k in why):
            self.rule_counts["units: kept apart by part of speech (words)"] += 1
        good, named = {}, set()
        for t, m in zip(written, ms):
            good[unit[t.trans]] = good.get(unit[t.trans], 0) + kept_by.get(t.trans, 0)
            if m.entry is not None:
                named.add(unit[t.trans])
        apart = [u for u in dict.fromkeys(unit[t.trans] for t in written)
                 if good.get(u, 0) >= (ws_mod.SPLIT_SENTENCES if u in named else ws_mod.CORPUS_SPLIT_SENTENCES)]
        if len(apart) < 2:
            if len(set(unit.values())) > 1:
                self.rule_counts["units: far meanings left together (a unit with no sentence)"] += 1
            return {}, {}
        self.rule_counts["units: words split by distance"] += 1
        return ({t.trans: unit[t.trans] for t in written if unit[t.trans] in apart}, {u: 1 for u in apart})

    def meaning_pos(self, entry, line, bridged):
        """The part of speech of a meaning from the dictionary (a0.8.5, the seven points 4): its entry's, or for a pair
        without English the English table's it stood under; '' where it is not known."""
        try:
            if bridged:
                return (getattr(self, "word_pos", None) or {}).get(line) or ""
            if entry is not None and entry >= 0:
                got = self.entries[entry] if isinstance(self.entries, dict) else None
                return (got[1] or "") if got else ""
        except (KeyError, IndexError, TypeError):
            return ""
        return ""

    # -- a0.8.7, lane written-use: the written database's entries (RULE_WRITTEN_SENSES)
    def written_table(self):
        """{folded head: [entry rows]} of the pair's written file (lib/writtensource.py: the file is the whole
        declaration, its gloss language in its name), read once a build; {} where the rule is off or the pair has no
        file.  The pack records the file's stamp (has.written: digest, rows), so a larger file shipped later makes
        the pack behind (wordjobs._written_behind) and the next build takes it in."""
        got = getattr(self, "_written", None)
        if got is not None:
            return got
        self._written = {}
        if not (RULE_WRITTEN_SENSES or RULE_WRITTEN_UNITS):
            return self._written
        try:
            import writtensource                              # noqa: E402
        except Exception:                                     # noqa: BLE001 -- a help, never a fault
            return self._written
        x = writtensource.source(self.L.code, self.G.code)
        c = writtensource.connection(self.L.code, self.G.code)
        if not x or c is None:
            return self._written
        code = self.L.code.split("-")[0]
        kinds, others = {}, {}
        for r in writtensource.rows(self.L.code, self.G.code):
            kinds.setdefault(r["head"], r.get("kind") or "word")
            for v in writtensource.other_spellings(r):        # the head in the other script (網絡 for 网络)
                others.setdefault(writtensource.fold(v, self.L.code), writtensource.fold(r["head"], self.L.code))
        for eid, word, pos in c.execute("SELECT id, word, pos FROM entry ORDER BY id"):
            rows = c.execute("SELECT gloss, labels, gov, id FROM sense WHERE entry_id = ? ORDER BY n", (eid,)).fetchall()
            for gloss, labels, gov, sid in rows:
                ex = c.execute("SELECT text, ref, trans FROM example WHERE sense_id = ? ORDER BY n LIMIT 1",
                               (sid,)).fetchone()
                self._written.setdefault(writtensource.fold(word, self.L.code), []).append(
                    {"wid": "%s.%s:%d" % (code, x["key"], eid), "head": word, "pos": pos or "", "meaning": gloss,
                     "kind": kinds.get(word, ""),
                     "note": gov or "", "labels": labels or "[]",
                     "example": json.dumps({"text": ex[0], "ref": ex[1], "trans": ex[2]}, ensure_ascii=False)
                     if ex else ""})
        for v, h in others.items():                           # a word the sentences write in the other script finds it too
            if h in self._written:
                self._written.setdefault(v, self._written[h])
        st = writtensource.stamp(self.L.code, self.G.code) or {}
        self.has["written"] = {"source": x.get("name") or "", "key": x["key"],
                               "entries": c.execute("SELECT COUNT(*) FROM entry").fetchone()[0],
                               "rows": st.get("rows", 0), "digest": st.get("digest", "")}
        return self._written

    def written_heads(self, entries, by_head):
        """RULE_WRITTEN_UNITS: each written head the dictionary has no headword for -> an entry of its own in
        `entries` (id WRITTEN_ENTRY - n, its part of speech from its kind and pos) and `by_head`; counted in has
        written.units by kind.  Nothing where the rule is off or the language has no file."""
        self.written_units_of = {}
        if not RULE_WRITTEN_UNITS:
            return
        table = self.written_table()
        n, others = 0, {}
        for v, rows in table.items():
            if v != self.fold_head(rows[0]["head"]):
                others.setdefault(self.fold_head(rows[0]["head"]), []).append(v)
        for fh, rows in sorted(table.items()):
            head = rows[0]["head"]
            fh = self.fold_head(head)
            if not fh or fh in by_head:
                continue
            kind = rows[0].get("kind") or "word"
            if kind not in WRITTEN_UNIT_KINDS:
                continue
            pos = _WRITTEN_KIND_POS.get(kind) or _WRITTEN_POS.get((rows[0].get("pos") or "").upper(), "") or \
                ("phrase" if " " in fh else "noun")
            if pos == "name":
                continue                    # a written entry is never a name of the pack's
            n += 1
            eid = WRITTEN_ENTRY - n
            entries[eid] = (head, pos)
            by_head[fh] = [eid]
            self.written_units_of[fh] = kind
            for v in others.get(fh, ()) if RULE_WRITTEN_PHRASES else ():
                if v not in by_head:        # the head in the language's other script (打給 of 打给): the same word
                    by_head[v] = [eid]
                    self.written_units_of[v] = kind
        if table:
            self.has["written"]["heads_offered"] = n

    def written_of(self, w):
        import writtensource                                  # noqa: E402
        return self.written_table().get(writtensource.fold(w.key, self.L.code), []) if self.written_table() else []

    def written_senses(self, w, named=()):
        """([(line, text)], {line: wid}): the word's written entries as `find` reads a dictionary's lines, numbered
        from WRITTEN_LINE; ([], {}) where it has none.

        ONLY WHAT THE DICTIONARY LACKS: of each entry's meanings, those no line of the word's dictionary already names
        (by its names or their synonyms, wordsense.line_names); an entry left with none is not offered.  The whole
        entry beside the lines changed what find made of them: "law; rule" put the dictionary's two meanings of
        قانون on one line, and its "rule" was lost (a fa-en draw of 2026-12-26: 167 dictionary meanings gone)."""
        lines, ids = [], {}
        if not RULE_WRITTEN_SENSES and not written_unit(w):
            return lines, ids               # RULE_WRITTEN_UNITS alone: a dictionary word keeps its dictionary's lines
        mine = self.written_of(w)
        if not mine:
            return lines, ids
        gx, syn = self.gx, self.synonyms
        said = set()
        for _n, text in named:
            got = self.ws.line_names(text, gx, syn, True)
            said |= set(got[0]) | set(got[1])
        for k, e in enumerate(mine):
            keep = []
            for part in e["meaning"].split(";"):
                part = part.strip()
                if not part:
                    continue
                got = self.ws.line_names(part, gx, syn, True)
                if got[0] and not (set(got[0]) & said):
                    keep.append(part)
            if not keep:
                continue
            n = WRITTEN_LINE + k
            lines.append((n, "; ".join(keep)))
            ids[n] = e["wid"]
        return lines, ids

    def written_rows(self, w):
        """The word's written entries, whole: rows of `wentry`."""
        if not RULE_WRITTEN_SENSES and not written_unit(w):
            return []
        return [(w.key, e["wid"], nth, e["head"], e["pos"], e["meaning"], e["note"], e["labels"], e["example"])
                for nth, e in enumerate(self.written_of(w))]

    def entry_rows(self, w):
        """The dictionary's entries of the word's spelling, whole (G): rows of `dentry`."""
        db = self.dict if self.dict is not None else getattr(self, "tables", None)
        if db is None or not w.entries or not RULE_PACK_ENTRIES:
            return []
        cols = self._entry_cols() if db is self.dict else _cols(db, "entry")
        tagcol = "sense_tags" if "sense_tags" in cols else "''"
        ipacol = "ipa" if "ipa" in cols else "''"
        trcol = "translit" if "translit" in cols else "''"
        out = []
        import translit                                       # noqa: E402
        said = (self.lookup.senses_language(self.L.code) or "en") if hasattr(self.lookup, "senses_language") else "en"
        other = said.split("-")[0] != self.G.code.split("-")[0]
        for nth, (eid, head, tr, ipa, pos, sense, tags) in enumerate(db.execute(
                "SELECT id, headword, %s, %s, pos, sense, %s FROM entry WHERE id IN (%s) ORDER BY id" % (
                    trcol, ipacol, tagcol, ",".join("?" * len(w.entries))), list(w.entries))):
            try:
                sound = translit.from_ipa(self.L.code, ipa or "", words=" " in (head or ""))
            except Exception:                                 # noqa: BLE001
                sound = ""
            if not sound:
                src = (tr or "").strip()
                try:
                    sound = translit.tidy_roman(self.L.code, src, head=head) if src else ""
                except Exception:                             # noqa: BLE001
                    sound = src
            if not sound:
                # a list of sounds (a0.8.5): the entry's headword as the list holds it, marked whose in `dsound`
                sound, whose = entry_list_sound(self.L.code, head)
                if sound:
                    self.dsound.append((w.key, eid, whose))
            lines = []
            tl = (tags or "").split("\n")
            for i, text in enumerate((sense or "").split("\n")):
                if not text.strip():
                    continue
                t = tl[i] if i < len(tl) else ""
                row = {"t": text, "tags": t}
                if self.lookup._sense_rank(t) >= 2:
                    row["stale"] = 1
                if "auxiliary" in (x.strip() for x in t.split(",")):
                    row["aux"] = 1
                lines.append(row)
            parts = self.verb_parts(eid, head, pos, ipa, tr, sense, tags) if (pos or "") == "verb" else ""
            words = []
            if other:
                try:
                    for x in self.lookup.translations(self.L.code, eid, self.G.code):
                        if x["word"] not in words:
                            words.append(x["word"])
                except Exception:                             # noqa: BLE001
                    words = []
            out.append((w.key, eid, nth, head or "", sound or "", pos or "", parts,
                        json.dumps(lines, ensure_ascii=False, separators=(",", ":")), said,
                        json.dumps(words[:12], ensure_ascii=False, separators=(",", ":"))))
        return out

    def verb_parts(self, eid, head, pos, ipa, tr, sense, tags):
        """A verb's parts as the readers' panel writes them (lib/verbs' short line), '' where the language has no
        recipe or it fails."""
        try:
            import verbs                                      # noqa: E402
            hit = {"entry": eid, "headword": head, "spelled": "", "translit": "", "of_form": "", "said": "",
                   "ipa": ipa or "", "head_sound": "", "reading": "", "pos": pos, "note": "",
                   "senses": [x for x in (sense or "").split("\n") if x.strip()], "marks": [], "buried": 0}
            vb = verbs.build(self.L.code, hit, head, head, self.G.code, "", None)
        except Exception:                                     # noqa: BLE001 -- an extra, never a fault
            return ""
        return (vb or {}).get("line") or "" if isinstance(vb, dict) else ""

    def sense_keys(self, key):
        """The gloss keys a pack word's own dictionary senses name (function words
        off), for explaining a neighbour's translation away; cached."""
        got = self._sense_keys.get(key)
        if got is not None:
            return got
        got = frozenset()
        w = self.words.get(key)
        if w is not None and w.rank <= EXPLAIN_RANK:
            # a common word's dictionary names everything ("a" is to, in, by, at ...): what it
            # explains is what its own sentences translate it as, known already, the commonest
            # words being built first (sempre `always`, libro `book`, loro `their`)
            return self.own_trans.get(key, frozenset())
        if self.dict is not None and w is not None and w.entries:
            stop = self.gx.stop()
            ks = set()
            for (sense,) in self.dict.execute("SELECT sense FROM entry WHERE id IN (%s)" % (
                    ",".join("?" * len(w.entries))), w.entries):
                ks |= {k for k in self.gx.keys(_PAREN_RE.sub(" ", sense or "")) if k not in stop}
            got = frozenset(ks)
        got = got | self.own_trans.get(key, frozenset())
        self._sense_keys[key] = got
        return got

    def base_of(self, text):
        """The word a "compound of the infinitive chiamare with la" line is built on, or None."""
        m = _COMPOUND.search(text or "")
        return m.group(1) if m else None

    def base_gloss(self, base):
        """The first plain gloss line of a base word's entries (for a compound's gloss)."""
        if self.dict is None:
            return ""
        for (sense,) in self.dict.execute("SELECT sense FROM entry WHERE headword = ? ORDER BY id", (base,)):
            for line in (sense or "").split("\n"):
                t = _PAREN_RE.sub("", line).strip(" ;,.")
                if t and not _USAGE.match(t) and not _COMPOUND.search(t) and ". " not in t:
                    return t[:120]
        return ""

    def align_keys(self, toks, finds=None):
        """The sentence's keys for the aligner, in order: each word's key, a compound found in it (cpd_finds) one
        key in its first piece's place (B3: سفارش دادم is سفارش دادن)."""
        fk = self.form_key
        if finds is None:
            finds = self.cpd_finds(toks)
        if not finds:
            return [fk.get(t, t) for t in toks]
        head = {idx[0]: ek for ek, idx in finds}
        inner = {i for _ek, idx in finds for i in idx[1:]}
        return [head[i] if i in head else fk.get(t, t) for i, t in enumerate(toks) if i not in inner]

    def through_english(self):
        """Is this a pair without English, aligned through English's sentences where they are here (B2)?"""
        return RULE_ALIGN_THROUGH_ENGLISH and self.L.code != "en" and self.G.code != "en"

    def english_of(self, s):
        """The English sentence between a sentence pair's two sides, where there is one (B2): a pivot's middle
        sentence through English, or the English translation Tatoeba's numbers find of a direct pair's either side."""
        if self.bridge is None:
            return None
        o = s.get("origin") or {}
        if isinstance(o, str):
            try:
                o = json.loads(o or "{}")
            except ValueError:
                o = {}
        if o.get("mid") and (o.get("via") or "") in ("eng", "en"):
            return o["mid"]
        m = re.match(r"tatoeba:(\d+)-(\d+)$", s.get("ref") or "")
        if m:
            return self.en_by_src.get(int(m.group(1))) or self.en_by_dst.get(int(m.group(2)))
        return None

    def align_sentence(self, toks, dst, en=None, finds=None, joined=True, src=None):
        """One sentence pair aligned (B): (keys, dt, links), keys the sentence's keys (align_keys; with `joined`
        False each word its own), dt the translation's [(surface, key)], links {(i, j)}.  By the sentence model
        where it is used and `src` (the sentence as written) is given (D, a0.8.5: its links replace the statistical
        ones, a pair without English aligned directly); else through English where there is an English sentence
        between them and the pair is bridged, else by the pair's own model; None where none can."""
        if self.scoring is not None and src:
            got = self.model_links(toks, dst, finds, joined, src)
            if got is not None:
                return got
        if self.model is None and self.bridge is None:
            return None
        keys = self.align_keys(toks, finds) if joined else [self.form_key.get(t, t) for t in toks]
        dt = self.gx.tokens(dst)
        if not keys or not dt:
            return None
        ts = [k for _s, k in dt]
        if self.bridge is not None and en:
            ms = self.mid_keys(en)
            self.bridged_sentences += 1
            return keys, dt, self.bridge.chain(keys, ms, ts)
        if self.model is None:
            return None
        return keys, dt, self.model.align(keys, ts)

    def links_of(self, toks, dst, en=None, finds=None, src=None):
        """(the alignment, {key: the translation's keys linked to it}) of a sentence, or None."""
        got = self.align_sentence(toks, dst, en, finds, src=src)
        if got is None:
            return None
        keys, dt, links = got
        by = {}
        for i, j in links:
            by.setdefault(keys[i], set()).add(dt[j][1])
        return got, by

    def align_pass(self):
        """Train word alignment on the pairs the pack draws from (lib/wordalign.py).

        Each word's best TRAIN_PER_WORD pairs of its pool, and (B1, RULE_ALIGN_PIVOTS) the pivot pairs' two ends, up
        to TRAIN_PIVOTS: the language learned as its keys, a compound found in a sentence one key (B3), the gloss
        side as GlossIndex keys, kept only as arrays of ids while the model trains (aligned_for reads a pair again
        when it is aligned).  They all count against ALIGN_MIN_PAIRS.  The dictionary seeds it where its senses are
        in the gloss language; for a pair without English, English's translation tables and the table composed
        through English's two models seed it too (C4, B2)."""
        import wordalign                                      # noqa: E402
        self.model, self.al = None, {}
        if self.through_english():
            self.bridge_pass()
        chosen, mine = {}, {}
        for w in self.words.values():
            for item in heapq.nsmallest(TRAIN_PER_WORD, w.pool):
                chosen[item[1]] = (item[2], item[3])
                if item[1] in self.phrases and any(f in w.forms for f, _d in self.phrases[item[1]]):
                    mine.setdefault(item[1], []).append(w)
        fk = self.form_key
        model = wordalign.Model(check=self.check)
        ids = list(chosen)
        spaced = self.L.spaced
        for k in range(0, len(ids), 900):
            self.check()
            chunk = ids[k:k + 900]
            words_of = {}
            if not spaced:
                # (the chunk's words in one reading: `tok` has no index by pair, and one reading a pair was the whole
                # table, 2.2 million rows, for each of Japanese's 150,000: hours)
                for pid, f in self.c.execute("SELECT pair_id, word FROM tok WHERE pair_id IN (%s) ORDER BY rowid" % (
                        ",".join("?" * len(chunk))), chunk):
                    words_of.setdefault(pid, []).append(f)
            for pid, src, dst in self.c.execute("SELECT id, src, dst FROM pair WHERE id IN (%s)" % (
                    ",".join("?" * len(chunk))), chunk):
                if spaced:
                    keys = list(dict.fromkeys(self.align_keys(self.sent_toks(src))))
                else:
                    keys = [fk.get(f, f) for f in self.joined(pid, words_of.get(pid, []))]
                model.add(keys, [key for _s, key in self.gx.tokens(dst)])
                for w in mine.get(pid, ()):         # a written phrase's own reading of the sentence
                    model.add([fk.get(f, f) for f in self.joined(pid, words_of.get(pid, []), w)],
                              [key for _s, key in self.gx.tokens(dst)])
        direct = len(model.pairs)
        if RULE_ALIGN_PIVOTS and self.pivots:
            for n, (src, dst) in enumerate(self.c.execute("SELECT src, dst FROM pivot ORDER BY id LIMIT ?",
                                                          (TRAIN_PIVOTS,))):
                if n % 5000 == 0:
                    self.check()
                keys = (self.align_keys(self.sent_toks(src)) if spaced else
                        [fk.get(f, f) for f in self.words_of(src)])
                model.add(list(dict.fromkeys(keys)), [key for _s, key in self.gx.tokens(dst)])
        n_pairs = len(model.pairs)
        self.has["aligned_pivots"] = n_pairs - direct
        chosen = ids = None
        if self.bridge is not None:
            self.has["aligned_through"] = "en"
        if n_pairs < ALIGN_MIN_PAIRS:
            # too few sentences to learn which word is which: as before alignment (through English still, where
            # the pair is bridged: those sentences have an English one between them)
            self.model = None
            self.has["aligned"] = 0
            return
        seed = {}
        stop = self.gx.stop()
        if self.dict_gloss and self.dict is not None:
            for w in self.words.values():
                if not w.entries or w.multi:
                    continue
                ks = set()
                for (sense,) in self.dict.execute("SELECT sense FROM entry WHERE id IN (%s)" % (
                        ",".join("?" * len(w.entries))), w.entries):
                    for line in (sense or "").split("\n"):
                        line = _PAREN_RE.sub(" ", line)
                        ks |= {k for k in self.gx.keys(line) if k not in stop}
                        # a form of another word ("compound of the infinitive dare with
                        # gli") is seeded with that word's meaning: a rare word has too few
                        # sentences to align on its own
                        b = self.base_of(line.strip())
                        if b:
                            ks |= {k for k in self.gx.keys(self.base_gloss(b)) if k not in stop}
                if ks:
                    seed[w.key] = ks
        if self.bridged:
            # C4: English's tables name the word's words in the gloss language
            for w in self.words.values():
                ks = set()
                for _n, text in self.bridged_senses_of([w.key]):
                    ks |= {k for k in self.gx.keys(text) if k not in stop}
                if ks:
                    seed.setdefault(w.key, set()).update(ks)
        if self.bridge is not None:
            # B2: the table composed through English's two models, for every word the pair's model has
            n0 = len(seed)
            for k, ks in self.bridge.seed(list(model.vf.ids)).items():
                ks = {x for x in ks if x not in stop}
                if ks:
                    seed.setdefault(k, set()).update(ks)
            self.has["bridge_seeded"] = len(seed) - n0
        model.fit(seed=seed)
        self.model = model
        self.has["aligned"] = n_pairs

    def bridge_record(self):
        """meta `bridge` for a pair without English: each piece of English's material (bridge_pieces) with its own
        built date, or why the build had to do without it (the caller's `missing`, else "not on this computer")."""
        if self.bridge_meta or not self.through_english():
            return bridge_pieces(self.L.key, self.G.code) if self.through_english() else []
        pieces = bridge_pieces(self.L.key, self.G.code)
        missing = self.missing or {}
        for p in pieces:
            if os.path.isfile(p["path"]):
                try:
                    c = _ro(p["path"])
                    built = dict(c.execute("SELECT key, value FROM meta")).get("built", "")
                    c.close()
                except sqlite3.Error:
                    built = ""
                self.bridge_meta[p["id"]] = {"built": built}
            else:
                self.bridge_meta[p["id"]] = {"missing": missing.get(p["id"]) or "not on this computer"}
        return pieces

    def bridge_pass(self):
        """B2: the two English models of a pair without English, from xx-en's and en-yy's sentences where they are
        here (bridge_pieces), and the English sentences Tatoeba's numbers find of the pair's direct pairs.  What it
        had goes in meta `bridge` (bridge_meta).  Each model is trained on a sample that covers the words the pack
        needs: BRIDGE_PER_WORD pairs of each pack word (of each English word the first model met), BRIDGE_PAIRS of a
        corpus at most, the pair's own pivots through English and its direct pairs' English sentences first."""
        import wordalign                                      # noqa: E402
        self.bridge, self.en_by_src, self.en_by_dst = None, {}, {}
        pieces = self.bridge_record()
        xe = next((p for p in pieces if p["id"].startswith("sentences:") and p["pair"][1] == "en"), None)
        ey = next((p for p in pieces if p["id"].startswith("sentences:") and p["pair"][0] == "en"), None)
        if not xe or not ey or "missing" in self.bridge_meta[xe["id"]] or "missing" in self.bridge_meta[ey["id"]]:
            return
        free = _available_mb()
        if free is not None and free < ALIGN_MIN_FREE_MB:
            for p in (xe, ey):
                self.bridge_meta[p["id"]]["used"] = "not used: %d MB free" % free
            return
        self.say("  English's sentences for which word went where")
        self.gx_en = gxe = self.ws.GlossIndex("en")
        corpus = self.corpus
        a, b = _ro(xe["path"]), _ro(ey["path"])
        try:
            # the English of this corpus's direct pairs, found by Tatoeba's numbers
            if self.numbers:
                want_s, want_d = set(), set()
                for sno, dno in self.c.execute("SELECT src_no, dst_no FROM main.pair"):
                    if sno is not None:
                        want_s.add(sno)
                    if dno is not None:
                        want_d.add(dno)
                if {"src_no"} <= _cols(a, "pair"):
                    for sno, en in a.execute("SELECT src_no, dst FROM pair"):
                        if sno in want_s:
                            self.en_by_src.setdefault(sno, en)
                if {"dst_no"} <= _cols(b, "pair"):
                    for dno, en in b.execute("SELECT dst_no, src FROM pair"):
                        if dno in want_d:
                            self.en_by_dst.setdefault(dno, en)
            fk = self.form_key
            # xx -> en: the pack's words' pairs, its pivots' first legs, its direct pairs' English
            first = wordalign.Model(check=self.check)
            english, seen = {}, set()

            def add_first(src, en):
                first.add(list(dict.fromkeys(self.align_keys(self.sent_toks(src)) if self.L.spaced else
                                             [fk.get(f, f) for f in self.words_of(src)])),
                          self.mid_keys(en))
                for f in corpus.words_of("en", en):
                    english[f] = english.get(f, 0) + 1
            mids = []
            if self.pivots:
                for src, mid, dst, via in self.c.execute("SELECT src, mid, dst, via FROM pivot"):
                    if (via or "") in ("eng", "en") and mid:
                        mids.append((src, mid, dst))
            for src, mid, _dst in mids:
                add_first(src, mid)
            for sno, dno, src, dst in (self.c.execute("SELECT src_no, dst_no, src, dst FROM main.pair")
                                       if self.numbers else ()):
                en = self.en_by_src.get(sno) or self.en_by_dst.get(dno)
                if en:
                    add_first(src, en)
            tabs = _tables(a)
            xq = {"xpair", "xtok"} <= tabs
            for w in sorted(self.words.values(), key=lambda w: w.rank):
                if len(first.pairs) >= BRIDGE_PAIRS:
                    break
                forms = sorted(f for f in (w.forms | {w.key}) if " " not in f)
                if not forms:
                    continue
                q = ",".join("?" * len(forms))
                got = a.execute("SELECT p.id, p.src, p.dst FROM tok t JOIN pair p ON p.id = t.pair_id "
                                "WHERE t.word IN (%s) LIMIT %d" % (q, BRIDGE_PER_WORD), forms).fetchall()
                if len(got) < BRIDGE_PER_WORD and xq:
                    got += [(-pid, s, d) for pid, s, d in a.execute(
                        "SELECT p.id, p.src, p.dst FROM xtok t JOIN xpair p ON p.id = t.xpair_id "
                        "WHERE t.word IN (%s) AND p.piv = 0 LIMIT %d" % (q, BRIDGE_PER_WORD - len(got)), forms)]
                for pid, src, en in got:
                    if pid not in seen:
                        seen.add(pid)
                        add_first(src, en)
            self.check()
            n_first = len(first.pairs)
            seed_first, seed_second = self.bridge_table_seeds(gxe)
            first.fit(seed=seed_first)
            # en -> yy: the pivots' second legs, then the pairs of the English words met, commonest first
            second = wordalign.Model(check=self.check)
            seen = set()
            for _src, mid, dst in mids:
                second.add(list(dict.fromkeys(self.mid_keys(mid))),
                           [k for _s, k in self.gx.tokens(dst)])
            for f in sorted(english, key=lambda f: (-english[f], f)):
                if len(second.pairs) >= BRIDGE_PAIRS:
                    break
                for pid, en, dst in b.execute("SELECT p.id, p.src, p.dst FROM tok t JOIN pair p ON p.id = t.pair_id "
                                              "WHERE t.word = ? LIMIT %d" % BRIDGE_PER_WORD, (f,)):
                    if pid not in seen:
                        seen.add(pid)
                        second.add(list(dict.fromkeys(self.mid_keys(en))),
                                   [k for _s, k in self.gx.tokens(dst)])
            self.check()
            n_second = len(second.pairs)
            second.fit(seed=seed_second)
            self.has["bridge_table_seeded"] = len(seed_first) + len(seed_second)
        finally:
            a.close()
            b.close()
        if n_first < ALIGN_MIN_PAIRS or n_second < ALIGN_MIN_PAIRS:
            for p, n in ((xe, n_first), (ey, n_second)):
                self.bridge_meta[p["id"]]["used"] = "not used: %d pairs" % n
            return
        self.bridge_meta[xe["id"]]["pairs"] = n_first
        self.bridge_meta[ey["id"]]["pairs"] = n_second
        self.bridge = wordalign.Bridge(first, second)

    def mid_keys(self, en):
        """The keys of an English middle sentence both English models read: its words but English's function
        words, through which a chain links anything to anything ("to order": سفارش دادن to "to", "to" to
        ordinare)."""
        stop = self.gx_en.stop()
        return [k for _s, k in self.gx_en.tokens(en) if k not in stop]

    def bridge_table_seeds(self, gxe):
        """B2 with C: English's tables seed both English models where they name a pack word: the word to its
        table's English headword ({key: {English keys}}: سفارش دادن to order), and that headword to the gloss
        language's words of the same table ({English key: {keys}}: order to ordinare).  Empty without the
        tables (RULE_TABLES_BRIDGED off, or English's dictionary has neither language)."""
        first, second = {}, {}
        if not self.bridged or self.tables is None:
            return first, second
        lk, stop, stop_en = self.lookup, self.gx.stop(), gxe.stop()
        of = {}
        for w in self.words.values():
            for f in {w.key, lk._fold(w.key, self.L)} - {""}:
                of.setdefault(f, w.key)
        groups = {}
        folded = sorted(of)
        for i in range(0, len(folded), 500):
            part = folded[i:i + 500]
            for eid, line, heading, f in self.tables.execute(
                    "SELECT entry_id, line, heading, folded FROM translation WHERE lang = ? AND folded IN (%s)" % (
                        ",".join("?" * len(part))), [self.L.code] + part):
                groups.setdefault((eid, line, heading), set()).add(of[f])
        if not groups:
            return first, second
        eids = sorted({g[0] for g in groups})
        head = {}
        for i in range(0, len(eids), 500):
            part = eids[i:i + 500]
            head.update(self.tables.execute("SELECT id, headword FROM entry WHERE id IN (%s)" % (
                ",".join("?" * len(part))), part))
            for eid, line, heading, word in self.tables.execute(
                    "SELECT entry_id, line, heading, word FROM translation WHERE +lang = ? AND entry_id IN (%s)" % (
                        ",".join("?" * len(part))), [self.G.code] + part):
                keys = groups.get((eid, line, heading))
                en = {k for k in gxe.keys(head.get(eid) or "") if k not in stop_en}
                if not keys or not en or word.count(" ") > 2 or _TABLE_NOT_A_WORD.search(word):
                    continue
                to = {k for k in self.gx.keys(word) if k not in stop}
                if not to:
                    continue
                for k in keys:
                    first.setdefault(k, set()).update(en)
                for e in en:
                    second.setdefault(e, set()).update(to)
        return first, second

    # ---- a0.8.5: THE SENTENCE MODEL (lib/wordmodel.py; docs/words.md "The sentence model") ----

    def model_open(self):
        """The model for this build, through the seam (wordmodel.resolve): `scoring` set where it is used, and meta
        `model` begun either way."""
        import wordmodel                                      # noqa: E402
        self.wm = wordmodel
        sm, why = wordmodel.resolve(self.sm_choice, self.L.key, self.G.code)
        self.sm_owned = sm is not None and (self.sm_choice is None or self.sm_choice is True)
        if sm is None:
            self.model_meta = {"used": False, "why": why}
            self.scoring = None
            return
        self.scoring = wordmodel.Scoring(sm, self.check, release=self._release)
        self.model_meta = {"used": True, "pin": self.scoring.pin, "percentile": wordmodel.PIVOT_PERCENTILE,
                           "short_words": wordmodel.SHORT_WORDS, "layer": wordmodel.MODEL_LAYER,
                           "threshold": None, "threshold_from": None, "direct_scored": 0, "pivots_scored": 0,
                           "pivots_out": 0, "bands": None, "aligned": 0, "seconds": {}}

    def model_meta_final(self):
        """meta `model` as docs/words.md writes it, at the end of a build that used the model."""
        mm = dict(self.model_meta or {})
        sc = self.scoring
        if sc is None:
            return mm
        mm["aligned"] = self.model_aligned
        mm["asked"] = {"scores": sc.asked, "scores_kept": sc.reused, "links": sc.links_asked,
                       "links_kept": sc.links_reused}
        return mm

    def _release(self):
        """The build's own connection ends its transaction, so the store may write the corpus (a closed one has none)."""
        try:
            self.c.commit()
        except (sqlite3.Error, AttributeError):
            pass

    def model_close(self):
        """The worker ends with the build (one this build opened; a scorer the caller gave is the caller's)."""
        sc = getattr(self, "scoring", None)
        if sc is None:
            return
        sc.close()
        if getattr(self, "sm_owned", False):
            try:
                sc.scorer.close()
            except Exception:
                pass
        self.sm_owned = False

    def _sample_pairs(self, c, n, table="pair"):
        """At most n (src, dst) of a corpus's `table`, spread evenly over it by id, of the lengths the pack takes."""
        total = c.execute("SELECT COUNT(*) FROM %s" % table).fetchone()[0] or 0
        if not total:
            return []
        k = max(1, total // max(1, n * 2))
        out = []
        short, mx = self.lens["short"], self.lens["max"]
        for src, dst in c.execute("SELECT src, dst FROM %s WHERE id %% ? = 0 ORDER BY id" % table, (k,)):
            if short <= len(self.words_of(src)) <= mx and dst:
                out.append((src, dst))
                if len(out) >= n:
                    break
        return out

    def model_edges_from(self, at):
        """B's threshold and C's bands, from the pair's directly translated pairs (a sample of THRESHOLD_SAMPLE), or,
        for a thin pair without English, from its two English legs' (a sample of each, scored in their own corpora)."""
        wm, mm = self.wm, self.model_meta
        cpath = self.corpus.path_for(self.L.key, self.G.code)
        n_direct = self.c.execute("SELECT COUNT(*) FROM pair").fetchone()[0] or 0
        scores, source = [], "direct"
        if n_direct < wm.THRESHOLD_MIN_DIRECT and self.through_english():
            legs = [p for p in bridge_pieces(self.L.key, self.G.code)
                    if p["piece"] == "sentences" and os.path.isfile(p["path"])]
            if len(legs) == 2:
                source = "english"
                for k, p in enumerate(legs):
                    c = _ro(p["path"])
                    try:
                        pairs = self._sample_pairs(c, wm.THRESHOLD_SAMPLE // 2)
                    finally:
                        c.close()
                    got = self.scoring.score(p["path"], pairs,
                                             at=lambda f, k=k: at(0.5 * (k + f) * 0.3))
                    scores += [got[wm.pair_hash(a, b)] for a, b in pairs]
        if source == "direct":
            pairs = self._sample_pairs(self.c, wm.THRESHOLD_SAMPLE)
            got = self.scoring.score(cpath, pairs, at=lambda f: at(f * 0.3))
            scores = [got[wm.pair_hash(a, b)] for a, b in pairs]
        mm["direct_scored"], mm["threshold_from"] = len(scores), source
        if len(scores) < wm.THRESHOLD_MIN_SCORED:
            # too few to say what this pair's translations score: nothing is left out, and every pair is in the middle
            self.threshold, self.model_edges = None, None
            mm["threshold_from"] = None
            return
        self.threshold = wm.percentile(scores, wm.PIVOT_PERCENTILE)
        self.model_edges = tuple(wm.percentile(scores, p) for p in wm.BAND_PERCENTILES)
        mm["threshold"], mm["bands"] = self.threshold, list(self.model_edges)

    def pivot_check(self, at):
        """B: every pivoted pair a rule would let into the pack (its length the pack's) scored, and those under the
        threshold left out of this build: out of the build's own copy of `pivot` and `ptok`, so that they give no card,
        no meaning, no alignment and no compound's find (the corpus file is not changed)."""
        wm, mm = self.wm, self.model_meta
        t0 = time.time()
        self.lengths()
        self.say("  the sentence model: what the pair's translations score")
        self.model_edges_from(at)
        if not self.pivots:
            mm["seconds"]["score"] = round(time.time() - t0)
            return
        short, mx = self.lens["short"], self.lens["max"]
        rows = [(pid, src, dst) for pid, src, dst in self.c.execute("SELECT id, src, dst FROM pivot ORDER BY id")
                if short <= len(self.words_of(src)) <= mx]
        self.say("  the sentence model: checking %d pivoted pairs" % len(rows))
        cpath = self.corpus.path_for(self.L.key, self.G.code)
        got = self.scoring.score(cpath, [(s, d) for _p, s, d in rows], at=lambda f: at(0.3 + 0.7 * f))
        self.pivot_score = {pid: got[wm.pair_hash(s, d)] for pid, s, d in rows}
        mm["pivots_scored"] = len(rows)
        out = sorted(pid for pid, sc in self.pivot_score.items()
                     if self.threshold is not None and sc < self.threshold)
        self.pivots_out = mm["pivots_out"] = len(out)
        if out:
            c = self.c
            if not self.x_piv:
                # the build's own copy, which SQLite reads before the file's (as merge_outside makes one)
                c.execute("CREATE TEMP TABLE pivot AS SELECT * FROM main.pivot")
                c.execute("CREATE UNIQUE INDEX temp.pivot_id ON pivot(id)")
                c.execute("CREATE TEMP TABLE ptok AS SELECT word, pivot_id FROM main.ptok ORDER BY rowid")
                c.execute("CREATE INDEX temp.ptok_ix ON ptok(word)")
                self.x_piv_copy = True
            for i in range(0, len(out), 500):
                part = out[i:i + 500]
                q = ",".join("?" * len(part))
                c.execute("DELETE FROM temp.pivot WHERE id IN (%s)" % q, part)
                c.execute("DELETE FROM temp.ptok WHERE pivot_id IN (%s)" % q, part)
        mm["seconds"]["score"] = round(time.time() - t0)
        self.say("  the sentence model: %d of %d pivoted pairs left out (under %s)" % (
            len(out), len(rows), self.threshold))

    def band_for(self, src, dst, score):
        """C: the band of a pair (wordmodel.band_of): a short pair (SHORT_WORDS on either side) in the middle."""
        wm = self.wm
        short = (len(self.words_of(src)) < wm.SHORT_WORDS or len(self.gx.tokens(dst)) < wm.SHORT_WORDS)
        return wm.band_of(score, self.model_edges, short)

    def rank_pass(self, at):
        """C: the pairs in the words' pools scored (the pairs this build can draw: nothing beyond a pool is scored),
        each given its band, and every pool ordered again with the band first, the group inside it
        (BAND_STEP, GROUP_STEP): one ranking over every collection, made here at the build."""
        wm, mm = self.wm, self.model_meta
        t0 = time.time()
        pids = sorted({item[1] for w in self.words.values() for item in w.pool})
        texts = {}
        for i in range(0, len(pids), 900):
            part = pids[i:i + 900]
            texts.update((pid, (src, dst)) for pid, src, dst in self.c.execute(
                "SELECT id, src, dst FROM pair WHERE id IN (%s)" % ",".join("?" * len(part)), part))
        self.say("  the sentence model: scoring the %d pairs the words can draw" % len(texts))
        cpath = self.corpus.path_for(self.L.key, self.G.code)
        got = self.scoring.score(cpath, list(texts.values()), at=at)
        self.model_band = {pid: self.band_for(src, dst, got.get(wm.pair_hash(src, dst)))
                           for pid, (src, dst) in texts.items()}
        mm["pairs_scored"] = len(texts)
        mm["bands_count"] = [sum(1 for b in self.model_band.values() if b == k) for k in (0, 1, 2)]
        xgrp, band = self.xgrp, self.model_band
        for w in self.words.values():
            if not w.pool:
                continue
            # the pool was weighed without the group (scan): the band, then the group, go in now
            w.pool = [(negs - BAND_STEP * band.get(pid, wm.BAND_MIDDLE) - GROUP_STEP * xgrp.get(pid, 0),
                       pid, first, n, dup, form, hard) for negs, pid, first, n, dup, form, hard in w.pool]
            heapq.heapify(w.pool)
        mm["seconds"]["rank"] = round(time.time() - t0)

    def pair_band(self, pid):
        """A direct pair's band (C): 0 without the model, as every pair was."""
        if self.scoring is None:
            return 0
        return self.model_band.get(pid, self.wm.BAND_MIDDLE)

    def pivot_band(self, pid, src, dst):
        if self.scoring is None:
            return 0
        sc = self.pivot_score.get(pid)
        return self.band_for(src, dst, sc)

    def src_groups(self, src, toks, finds, joined=True):
        """D: the character spans of each key align_keys gives the sentence (each word's own; a compound found in it
        the spans of all its pieces), or None where the words cannot be found in the text as the builder read them."""
        wm = self.wm
        if self.L.spaced:
            lk, L = self.lookup, self.L
            bares = [b for b in (lk._bare(t, L) for t in L.split_words(src)) if b and self.fold(b)]
            sp = wm.spans_of(src, bares)
            rev = self._apart_rev
            fs = [self.fold(b) for b in bares]
            groups, i = [], 0
            while i < len(fs):
                j = rev.get(fs[i] + " " + fs[i + 1]) if rev and i + 1 < len(fs) else None
                if j:
                    groups.append([x for x in (sp[i], sp[i + 1]) if x])
                    i += 2
                else:
                    groups.append([sp[i]] if sp[i] else [])
                    i += 1
        else:
            sp = wm.spans_of(src, list(toks))
            groups = [[x] if x else [] for x in sp]
        if len(groups) != len(toks):
            return None
        if not joined or not finds:
            return groups
        head = {idx[0]: idx for _ek, idx in finds}
        inner = {i for _ek, idx in finds for i in idx[1:]}
        out = []
        for i, g in enumerate(groups):
            if i in inner:
                continue
            out.append([x for k in head[i] for x in groups[k]] if i in head else g)
        return out

    def model_request(self, toks, dst, finds, joined, src):
        """(item, keys, dt) of the seam's links request for a sentence pair, or None where it cannot be made."""
        if self.scoring is None or not src or not dst:
            return None
        if finds is None:
            finds = self.cpd_finds(toks)
        keys = self.align_keys(toks, finds) if joined else [self.form_key.get(t, t) for t in toks]
        dt = self.gx.tokens(dst)
        if not keys or not dt:
            return None
        a_spans = self.src_groups(src, toks, finds, joined)
        if a_spans is None or len(a_spans) != len(keys) or sum(1 for g in a_spans if g) * 2 < len(keys):
            return None
        b_spans = [[x] if x else [] for x in self.wm.spans_of(dst, [s for s, _k in dt])]
        if sum(1 for g in b_spans if g) * 2 < len(dt):
            return None
        return {"a": src, "b": dst, "a_spans": a_spans, "b_spans": b_spans}, keys, dt

    def model_links(self, toks, dst, finds, joined, src):
        """D: (keys, dt, links) from the model's links, or None (the statistical aligner answers then)."""
        req = self.model_request(toks, dst, finds, joined, src)
        if req is None:
            return None
        item, keys, dt = req
        h = self.wm.link_hash(item["a"], item["b"], item["a_spans"], item["b_spans"])
        got = self.link_cache.get(h)
        if got is None:
            got = self.scoring.links(self.corpus.path_for(self.L.key, self.G.code), [item])[0]
            self.link_cache[h] = got
            self.model_aligned += 1
        return keys, dt, {(i, j) for i, j, _s in got or () if i < len(keys) and j < len(dt)}

    def model_prefetch(self, sents, w=None):
        """D, in one call: the links of a word's sentences, asked of the model together (each as aligned_for will
        ask it, and for a word that is a piece of a compound the sentence holds, its words one by one too), kept in
        link_cache."""
        if self.scoring is None:
            return
        items, hs = [], []
        for s in sents:
            src, dst = s.get("src"), s.get("dst")
            if not src or not dst or s.get("source") not in (SOURCE_DIRECT, SOURCE_PIVOT):
                continue
            if self.L.spaced:
                toks, finds = self.toks_finds(src)
            elif s.get("pid") is not None and s.get("first") is not None and s["first"] >= 0:
                toks, finds = self.joined(s["pid"], [f for (f,) in self.c.execute(
                    "SELECT word FROM tok WHERE rowid >= ? AND rowid < ?", (s["first"], s["first"] + s["n"]))], w), []
            else:
                continue
            req = self.model_request(toks, dst, finds, True, src)
            if req is None:
                continue
            reqs = [req]
            if w is not None and finds and w.key not in req[1]:
                # aligned_for asks again with the words one by one (a piece of a compound)
                reqs.append(self.model_request(toks, dst, [], True, src))
            for got in reqs:
                if got is None:
                    continue
                item = got[0]
                h = self.wm.link_hash(item["a"], item["b"], item["a_spans"], item["b_spans"])
                if h in self.link_cache or h in hs:
                    continue
                items.append(item)
                hs.append(h)
        if items:
            got = self.scoring.links(self.corpus.path_for(self.L.key, self.G.code), items)
            for h, ls in zip(hs, got):
                self.link_cache[h] = ls
            self.model_aligned += len(items)
        if len(self.link_cache) > 200000:
            self.link_cache.clear()

    def aligned_for(self, s, w):
        """(gloss keys, phrases, {key or phrase: as written}) the alignment gives the word
        in this sentence (trained on or not); None for a sentence from elsewhere (a
        dictionary's example) or where the word is linked to nothing (a sentence that says nothing about it).
        A compound found in the sentence is one key there (B3); a word that is one of its pieces is aligned on the
        sentence's words one by one.  Through English where the sentence has an English one between its sides."""
        bridge = getattr(self, "bridge", None)
        if self.model is None and bridge is None and getattr(self, "scoring", None) is None:
            return None
        held = (getattr(self, "al", None) or {}).get(s.get("pid"))
        # D: the model's links for the sentences per_word asked it for (model_ids), the statistics' for the rest
        msrc = s.get("src") if self.model_ids is None or id(s) in self.model_ids else None
        if held is not None and self.model is not None:
            # a pair whose keys and translation are held already (as before rules 4)
            got = (held[0], held[1], self.model.align(held[0], [k for _s, k in held[1]])) if held[1] else None
        elif not s.get("dst") or not s.get("src") or s.get("source") not in (SOURCE_DIRECT, SOURCE_PIVOT):
            return None
        elif not self.L.spaced and s.get("pid") is not None and s.get("first") is not None and s["first"] >= 0:
            toks = self.joined(s["pid"], [f for (f,) in self.c.execute(
                "SELECT word FROM tok WHERE rowid >= ? AND rowid < ?", (s["first"], s["first"] + s["n"]))], w)
            got = self.align_sentence(toks, s["dst"], self.english_of(s), finds=[], src=msrc)
        else:
            toks, finds = self.toks_finds(s["src"])
            got = self.align_sentence(toks, s["dst"], self.english_of(s), finds, src=msrc)
            if got is not None and w.key not in got[0] and finds:
                # a piece of a compound the sentence holds: the words one by one
                got = self.align_sentence(toks, s["dst"], self.english_of(s), finds=[], src=msrc)
        if got is None:
            return None
        src, dt, links = got
        parts = ({w.key} | set(w.key.split())) if w.multi else {w.key}
        mine = {i for i, k in enumerate(src) if k in parts}
        if not mine:
            return None
        js = sorted({j for i, j in links if i in mine})
        noise, closed = self.gx.noise(), self.gx.closed()
        js = [j for j in js if dt[j][1] not in noise]
        if not js:
            # linked to nothing: a rare word the model has too few sentences for, as often
            # as a sentence that does not translate it; the whole sentence counts, as before
            return None
        keys = {dt[j][1] for j in js}
        written = {dt[j][1]: dt[j][0] for j in js}
        phrases = set()
        run = [js[0]]
        for j in js[1:] + [None]:
            if j is not None and j - run[-1] <= 2 and all(dt[x][1] in noise for x in range(run[-1] + 1, j)):
                run.append(j)
                continue
            # the very common words come off a phrase's ends: "slapped my" is `slapped`
            while run and dt[run[0]][1] in closed:
                run = run[1:]
            # A VERB OF TWO WORDS KEEPS BOTH (fixes.md 10 compound-verb): the light verb of a Persian compound
            # verb (بالا رفتن, چشمک زدن), Hindi's करना, Turkish's etmek, Japanese's する are among the gloss
            # language's commonest words, and English's particle ("give up") is a closed word: taken off the end,
            # they left بالا "up" as the meaning of climb.  Where the phrase is a form of a verb of two to four
            # words in the gloss language's dictionary, the phrase is that verb, as the dictionary writes it;
            # else, outside English (whose closed verbs are auxiliaries), a common word at the end that is a
            # form of a verb stays on.
            span = self.ws._span(s["dst"], dt, run[0], run[-1]) if run else ""
            head = self.gloss_verb(span) if RULE_COMPOUND_VERB and 2 <= len(run) <= 4 else None
            if head:
                # its key is the dictionary's verb (every form of it one meaning); what the page highlights is
                # the sentence's own words
                pk = " ".join(k for _w, k in self.gx.tokens(head))
                phrases.add(pk)
                written[pk] = span
                if j is not None:
                    run = [j]
                continue
            while run and dt[run[-1]][1] in closed:
                if RULE_COMPOUND_VERB and len(run) >= 2 and not self.gx.english \
                        and self.gloss_verb(dt[run[-1]][0], whole=False):
                    break
                run = run[:-1]
            if 2 <= len(run) <= 4:
                pk = " ".join(dt[x][1] for x in run)
                span = self.ws._span(s["dst"], dt, run[0], run[-1])
                head = self.gloss_verb(span) if RULE_COMPOUND_VERB else None
                if head:
                    pk = " ".join(k for _w, k in self.gx.tokens(head))
                phrases.add(pk)
                written[pk] = span
            if j is not None:
                run = [j]
        return frozenset(keys), frozenset(phrases), written

    def register_of(self, db, written):
        """(tags, every) of a headword in `db` (fixes.md 29): the register tags (REGISTER_TAGS) met on its senses'
        tags (entry.sense_tags, a line a sense), and whether every sense of its pages (a name's aside) has one;
        ("", 0) for none or a dictionary without the column.  Cached per database."""
        cache = self.__dict__.setdefault("_register", {})
        k = (id(db), written)
        if k in cache:
            return cache[k]
        got = ("", 0)
        w = (written or "").strip()
        if db is not None and w:
            try:
                rows = db.execute("SELECT sense_tags, sense FROM entry WHERE headword = ? AND pos != 'name'",
                                  (w,)).fetchall()
            except sqlite3.Error:
                rows = []
            met, lines, tagged = set(), 0, 0
            for tags, sense in rows:
                tls = (tags or "").split("\n")
                for i, _line in enumerate((sense or "").split("\n")):
                    t = {x.strip() for x in (tls[i] if i < len(tls) else "").split(",")} & REGISTER_TAGS
                    lines += 1
                    tagged += bool(t)
                    met |= t
            if met:
                got = (",".join(sorted(met)), int(tagged == lines))
        cache[k] = got
        return got

    def gloss_db(self):
        db = self.__dict__.get("_gdict", False)
        if db is False:
            p = self.lookup.path_for(self.G.code)
            db = self._gdict = _ro(p) if self.G.code != self.L.code and os.path.isfile(p) else None
        return db

    def blocked_share(self, db, written, english=False):
        """The share of a headword's senses in `db` (a name's pages aside) tagged GLOSS_BLOCKED_TAGS (fixes.md 29,
        RULE_GLOSS_ITEM_TAGS), 0.0 for none or a dictionary without the column; with `english`, a "to ..." the
        verb's headword where it has no page of its own.  Cached per database."""
        cache = self.__dict__.setdefault("_blocked_share", {})
        w = (written or "").strip()
        k = (id(db), w, english)
        if k in cache:
            return cache[k]
        got = 0.0
        if db is not None and w:
            try:
                rows = db.execute("SELECT sense_tags, sense FROM entry WHERE headword = ? AND pos != 'name'",
                                  (w,)).fetchall()
            except sqlite3.Error:
                rows = []
            if not rows and english and w.lower().startswith("to "):
                cache[k] = got = self.blocked_share(db, w[3:])
                return got
            lines = tagged = 0
            for tags, sense in rows:
                tls = (tags or "").split("\n")
                for i, _line in enumerate((sense or "").split("\n")):
                    lines += 1
                    tagged += bool(_tagset(tls[i] if i < len(tls) else "") & GLOSS_BLOCKED_TAGS)
            got = tagged / lines if lines else 0.0
        cache[k] = got
        return got

    def _line_tags(self, eid):
        """[tags of each sense line] of an entry of the word's own dictionary (sets of GLOSS_BLOCKED_TAGS)."""
        cache = self.__dict__.setdefault("_entry_line_tags", {})
        if eid not in cache:
            got = []
            if self.dict is not None and "sense_tags" in self._entry_cols():
                r = self.dict.execute("SELECT sense, sense_tags FROM entry WHERE id = ?", (eid,)).fetchone()
                if r:
                    tls = (r[1] or "").split("\n")
                    got = [_tagset(tls[i] if i < len(tls) else "") & GLOSS_BLOCKED_TAGS
                           for i in range(len((r[0] or "").split("\n")))]
            cache[eid] = got
        return cache[eid]

    def own_tagged_lines(self, senses):
        """{line: its tags} of the word's senses (senses_of's or table_senses' lines, as they are numbered there)
        that its own dictionary tags GLOSS_BLOCKED_TAGS (fixes.md 29, RULE_GLOSS_ITEM_TAGS): a sense line by its own
        tags, a table by the line it stands under, a table under the page's heading where every line of its entry
        is tagged.  Read at once after the senses, as later steps read other words' senses over them."""
        out = {}
        if not RULE_GLOSS_ITEM_TAGS:
            return out
        src = getattr(self, "line_src", None) or {}
        for n, _text in senses:
            if n == BACKWARD_LINE or n not in src:
                continue
            eid, i = src[n]
            ls = self._line_tags(eid)
            if i is None:
                t = set().union(*ls) if ls and all(ls) else set()
            else:
                t = ls[i] if 0 <= i < len(ls) else set()
            if t:
                out[n] = t
        return out

    def own_lines_read(self, senses):
        """The lines of the word's senses whose own tags can be read (own_tagged_lines' lines, tagged or not): a sense
        line or a table under one, where the dictionary has sense_tags; a table under the page's heading only where
        its entry is tagged on every line (otherwise it names no one line).  Read at once, as own_tagged_lines."""
        out = set()
        if not RULE_GLOSS_ITEM_TAGS or "sense_tags" not in self._entry_cols():
            return out
        src = getattr(self, "line_src", None) or {}
        for n, _text in senses:
            if n in src:
                eid, i = src[n]
                ls = self._line_tags(eid)
                if (i is None and ls and all(ls)) or (i is not None and 0 <= i < len(ls)):
                    out.add(n)
        return out

    def gloss_kept(self, gloss, senses, tagged, backward_blocked=frozenset()):
        """The gloss as the pack writes it (fixes.md 29, RULE_GLOSS_ITEM_TAGS): without the items its own dictionary
        took from tagged lines only (`tagged`, own_tagged_lines; `backward_blocked` for the backward reading's line)
        and those the gloss language's dictionary tags on enough of their senses (GLOSS_ITEM_TAGGED_SENSES); the
        gloss unchanged where none goes, '' where all go."""
        if not RULE_GLOSS_ITEM_TAGS or not gloss:
            return gloss
        import wordgen                                                    # noqa: E402 -- (it never imports this)
        holders = {}
        for n, text in senses:
            if n == BACKWARD_LINE:
                continue
            for it in _gloss_items(text):
                holders.setdefault(it, set()).add(n)
        bb = {h.strip().lower() for h in backward_blocked}
        gdb = self.gloss_db()
        english = self.G.code == "en"
        pieces = re.split(r"\s*([,;])\s*", gloss)
        kept, gone = [], False
        for j in range(0, len(pieces), 2):
            item, sep = pieces[j], (pieces[j - 1] if j else "")
            k = " ".join(_PAREN_RE.sub(" ", item).strip(" .:").split()).lower()
            lines = holders.get(k)
            own = bool(lines) and all(n in tagged for n in lines) or (k in bb and not lines)
            dict_says = gdb is not None and k and wordgen.senses_tagged_enough(
                self.blocked_share(gdb, item.strip(" .:"), english), GLOSS_ITEM_TAGGED_SENSES)
            if k and (own or dict_says):
                gone = True
                self.rule_counts["gloss item tagged: left out"] += 1
                continue
            kept.append((sep, item))
        if not gone:
            return gloss
        if not kept:
            self.rule_counts["gloss with every item tagged: written empty"] += 1
            return ""
        return kept[0][1] + "".join("%s %s" % (sep or ",", item) for sep, item in kept[1:])

    def gloss_verb(self, written, whole=True):
        """The verb of the gloss language's own dictionary that `written` is a form of (fixes.md 10): with `whole`,
        a headword of two to four words (بالا رفتن for بالا بروید, give up for gave up), its headword; else any verb
        (کرد, する, करना: a light verb), True.  None where that dictionary is not here.  Cached."""
        cache = self.__dict__.setdefault("_gverb", {})
        k = (written, whole)
        if k in cache:
            return cache[k]
        db = self.__dict__.get("_gdict", False)
        if db is False:
            p = self.lookup.path_for(self.G.code)
            db = self._gdict = _ro(p) if self.G.code != self.L.code and os.path.isfile(p) else None
        got = None
        w = (written or "").strip()
        if db is not None and w and (" " in w) == whole:
            for f in dict.fromkeys((w, w.lower(), w.replace("\u200c", " "), w.replace("\u200c", ""))):
                try:
                    row = db.execute("SELECT e.headword FROM form f JOIN entry e ON e.id = f.entry_id "
                                     "WHERE f.form = ? AND e.pos = 'verb' LIMIT 1", (f,)).fetchone()
                except sqlite3.Error:
                    row = None
                if row:
                    got = row[0] if whole else True
                    break
            if whole and got and not 2 <= len(got.split()) <= 4:
                got = None
        cache[k] = got
        return got

    def expressions(self):
        """{word: [(its words, entry ids)]} of the dictionary's headwords of two to four
        words, built once: an expression a word stands in owns the translation it gives
        (orologeria in "bomba a orologeria" is `time` only as part of "time bomb")."""
        if getattr(self, "_exprs", None) is None:
            self._exprs = {}
            for fh, ids in (getattr(self, "by_head", None) or {}).items():
                parts = fh.split()
                if not 2 <= len(parts) <= 4:
                    continue
                ids = [e for e in ids if self.entries[e][1] not in _NOT_WORDS and self.entries[e][1] != "name"]
                if ids:
                    for p in set(parts):
                        self._exprs.setdefault(p, []).append((tuple(parts), tuple(ids)))
        return self._exprs

    def entry_keys(self, ids):
        """The gloss keys these dictionary entries' senses name (function words off); cached."""
        got = self._sense_keys.get(("entries", ids))
        if got is None:
            stop = self.gx.stop()
            ks = set()
            for (sense,) in self.dict.execute("SELECT sense FROM entry WHERE id IN (%s)" % (
                    ",".join("?" * len(ids))), ids):
                ks |= {k for k in self.gx.keys(_PAREN_RE.sub(" ", sense or "")) if k not in stop}
            got = self._sense_keys[("entries", ids)] = frozenset(ks)
        return got

    def expr_keys(self, parts, ids):
        key = " ".join(parts)
        got = self._sense_keys.get(("expr", key))
        if got is None:
            stop = self.gx.stop()
            ks = set()
            for (sense,) in self.dict.execute("SELECT sense FROM entry WHERE id IN (%s)" % (
                    ",".join("?" * len(ids))), ids):
                ks |= {k for k in self.gx.keys(_PAREN_RE.sub(" ", sense or "")) if k not in stop}
            got = self._sense_keys[("expr", key)] = frozenset(ks)
        return got

    def explained(self, cands, w):
        """{dst: gloss keys another word of the source sentence names, an expression of
        the dictionary the word stands in, or another headword the sentence's form is also
        a form of} (wordsense.find)."""
        if not self.dict_gloss:
            return None
        exprs = self.expressions()
        mine = [e for f in (w.forms | {w.key}) for e in exprs.get(f, ())
                if " ".join(e[0]) != w.key] if self.L.spaced else []
        # a form another headword also has gives that headword's meaning away only where
        # the word's own is in its sentences: chiesa is `church` there, so "chiese" in
        # "Tom chiese a Mary" is chiedere's `asked`; fiori, whose own senses (the suit of
        # clubs) no sentence names, keeps fiore's `flowers`, which is what it is read as
        homograph = set()
        own = None
        for f in {s.get("form_f") for s in cands} & set(self.form_other):
            if own is None:
                own = {k for k in self.sense_keys(w.key) if " " not in k}
            # the word's own meaning, not the one the two headwords share: venduto is
            # "sold" as a word and as vendere's form, and both are the same thing
            mine_only = own - self.entry_keys(self.form_other[f])
            if mine_only and any(mine_only & self.gx.keys(s["dst"]) for s in cands):
                homograph.add(f)
        out = {}
        for s in cands:
            ks = set()
            for k in self.others_of(s, w):
                ks |= self.sense_keys(k)
            other = self.form_other.get(s.get("form_f")) if s.get("form_f") in homograph else None
            if other:
                ks |= self.entry_keys(other)
            if mine:
                toks = [x for x in (self.fold(t) for t in self.words_of(s["src"])) if x]
                for parts, ids in mine:
                    n = len(parts)
                    if any(tuple(toks[i:i + n]) == parts for i in range(len(toks) - n + 1)):
                        ks |= self.expr_keys(parts, ids)
            if ks:
                out[s["dst"]] = out.get(s["dst"], frozenset()) | ks
        return out

    def grammatical(self, w, trs, senses=(), dsts=()):
        """An article, or a preposition, postposition or particle that is grammar
        rather than a word to learn (the owner, 2026-12-03: articles and
        prepositions are no use in the door).

        Every article goes.  A pronoun and a numeral stay (3.1: I and one were
        left out for a page as a particle or a noun's homograph), and so does a
        social word (yes, no: 3.7).  Another word with a page as a preposition
        (postposition, particle, contraction) goes only when the meanings ITS
        SENTENCES USE are grammar's (3.1: know, can, out were left out for one
        entry each): it stays where one of its sentences' translations is one
        the dictionary names and is a word of its own -- senza `without`, sotto
        `under`, だけ `only`, بدون `without` -- and not one of the gloss
        language's own articles and prepositions (di `of`, از `from`, の `of`)
        unless a content line names it (su "up" is the adverb's).  A translation
        the dictionary names in another form counts for that line: sai and posso
        are sapere's and potere's, which know's and can's verb lines name
        (`lines_named`).  Among the commonest words (GRAMMAR_RANK) the line must
        be a content word's, and a translation only found in another form must
        be in two sentences: their corpus translations are noise (a `but`, per
        `do`, に `see`), and kana alone is a particle's spelling, not a noun's
        homograph.

        NO EVIDENCE EITHER WAY (the second evaluation, 2026-12-04): a word with a
        content entry stays when its sentences name no meaning at all.  English
        come has a page as a preposition ("come Monday"); with CoVoST's colloquial
        Persian none of its sentences was matched to a meaning, and the verb left
        English in Persian (knowing, times and up too).  It goes only when a
        sentence names a meaning and that meaning is grammar's; a word with only
        grammar's entries goes as before.  A gloss-language article or preposition
        is no translation the sentences are counted for (_GLUE), so it is read in
        them here: Persian به is "quince" and "to; toward", and its sentences say
        "to" -- its grammar line, named in half of them at least (`dsts`)."""
        if self.dict is None or not w.entries:
            return False
        pos = {p for (p,) in self.dict.execute("SELECT DISTINCT pos FROM entry WHERE id IN (%s)" % (
            ",".join("?" * len(w.entries))), w.entries)}
        if "article" in pos:
            return True
        if not pos & _GRAMMAR_POS or pos & {"pron", "num"} or self.social(w):
            return False
        # the translations the dictionary names: più is "than" in most of its sentences ("more
        # than"), a collocate, and still "more", which is what makes it a word to learn
        glue = _GLUE.get(self.G.code, frozenset())
        named = None
        grammar_named = False
        for t in trs:
            if not t.n:
                continue
            lines = {t.dict_sense} if t.dict_sense >= 0 else set()
            if not lines or not _content_line(self.line_pos.get(t.dict_sense, "")):
                if named is None:
                    named = self.lines_named(senses)
                lines |= {n for k in self.gx.keys(t.trans) for n in named.get(k, ())}
            if not lines:
                continue
            content = any(_content_line(self.line_pos.get(n, "")) for n in lines)
            if getattr(t, "small", False):
                # A FUNCTION WORD'S OWN SMALL WORD (the function-words brief A) is a word to learn: English "or" (o)
                # has a page as a preposition too ("ere"); a preposition its own line names (با "with", برای "for",
                # English with "con") too -- the owner's aim of 2026-12-18 reverses, for these, the rule of
                # 2026-12-03 that a preposition is grammar.  An article still goes (above), and a particle with no
                # translation (را) has none to be small.  Nor is a stray one its word where its first line is a note on
                # its use: Turkish mı, "used to form interrogatives", was "once" (colloquial) on one sentence
                if RULE_USAGE_FIRST and t.n < USAGE_FIRST_N and senses and t.dict_sense > senses[0][0] \
                        and not any(_content_line(p) for p in pos) and _USAGE.match(senses[0][1] or ""):
                    grammar_named = True
                    continue
                return False
            if (t.shown or t.trans).lower() in glue and not content:
                grammar_named = True
                continue
            if w.rank <= GRAMMAR_RANK and (not content or _KANA.match(w.key)):
                grammar_named = True
                continue
            if w.rank <= GRAMMAR_RANK and t.dict_sense < 0 and t.n < 2:
                continue                  # noise, which names nothing either way
            return False
        if not grammar_named and any(_content_line(p) for p in pos):
            grammar_named = self.glue_named(senses, dsts, glue)
            if not grammar_named:
                return False
        return True

    def glue_named(self, senses, dsts, glue):
        """Do half the sentences' translations (`dsts`), one at least, hold a gloss-language article or
        preposition (_GLUE) that one of the word's grammar lines names (به "to; toward": "I go to school")?"""
        if not dsts or not glue:
            return False
        said = set()
        for line, text in senses or ():
            if _content_line(self.line_pos.get(line, "")):
                continue
            for item in re.split(r"[;,]", _PAREN_RE.sub("", text or "")):
                item = item.strip().lower()
                if item in glue:
                    said.add(item)
        if not said:
            return False
        hits = sum(1 for d in dsts if said & {x.lower() for x in re.findall(r"\w+", d or "")})
        return hits >= 1 and hits >= 0.5 * len(dsts)

    def lines_named(self, senses):
        """{gloss key: {line}}: the words each of the word's dictionary lines names (a gloss "to know,
        to be aware", a table "sapere, conoscere"), each with its forms in the gloss language's own
        dictionary (gloss_forms): the sentences' translations say sai, posso, sono."""
        out = {}
        noise = self.gx.noise()
        for line, text in senses or ():
            for item in re.split(r"[;,]", _PAREN_RE.sub("", text)):
                ks = self.gx.keys(item) - noise
                if not ks or len(ks) > 2:
                    continue
                got = set(ks)
                if len(ks) == 1:
                    word = re.sub(r"^\s*to\s+", "", item.strip(), flags=re.I).strip()
                    got |= self.gloss_forms(word)
                for k in got:
                    out.setdefault(k, set()).add(line)
        return out

    def _entry_cols(self):
        if not hasattr(self, "_ecols"):
            self._ecols = _cols(self.dict, "entry") if self.dict else set()
        return self._ecols

    def first_gloss(self, senses, dsts=(), closed=False):
        """The word's gloss: a sense that is a gloss and not a usage note ("Used as a
        copula."), without its brackets -- the one whose words the word's own
        translations use most, else the first; the first of any where all are notes.

        The first is the dictionary's order, not the language's: Persian به is "quince"
        before it is "to", and the door taught the fourth commonest word of Persian as
        a fruit.  The sentences say which sense is meant (here "to" in most of them).

        A line that ends in a colon heads the lines under it and is no gloss ("expressing
        two elements to be taken together or in addition to each other:" was Persian و's).
        For a closed-class word (`closed`), a line that explains and then glosses ("connecting
        two clauses: and") is its gloss after the colon."""
        plain, tier, at_line = [], {}, {}
        self.gloss_line = at_line               # {a gloss it may give: its line} (shown_pos)
        for _line, text in senses:
            t = re.sub(r"\([^()]*\)", "", text).strip(" ;,.")
            if t.endswith(":"):
                continue
            base = self.base_of(t)
            if base:
                # a compound's meaning is its base word's: inviarle is "to send", not a note
                t = self.base_gloss(base) or t
            if closed:
                m = _AFTER_COLON.match(t)
                after = re.split(r"[,;]", m.group(2)) if m else []
                # short after its explanation, or a list of a word or two each (من "having
                # partitive effect: of, some of, parts of, one of")
                if m and all(len(p.split()) <= 3 for p in after) and (
                        len(m.group(2).split()) < len(m.group(1).split())
                        or all(len(p.split()) <= 2 for p in after)):
                    t = m.group(2).strip(" ;,.")
            if t:
                plain.append(t)
                at_line.setdefault(t[:120], _line)
                tier[t] = min(tier.get(t, 9), self.line_tier.get(text.strip(), 0))
        glosses = [t for t in plain if not _USAGE.match(t) and ". " not in t]
        if not glosses:
            return plain[0][:120] if plain else ""
        if dsts:
            gx = self.gx
            stop = gx.stop()
            docs = [gx.keys(d) for d in dsts]
            need = max(2, 0.2 * len(docs))

            def hits(t, content_only):
                parts = []
                for part in re.split(r"[,;]", t):
                    pk = gx.keys(part) - _ARTICLES
                    content = {k for k in pk if k not in stop and not (RULE_GLOSS_WHOLE and gx.english and k in _EN_HELPERS)}
                    parts.append(content if content_only else pk)
                if not RULE_GLOSS_WHOLE:
                    parts = [set().union(*parts)]
                # by its best part (देना "to give" was "to lay (eggs), give birth to": a "lie" here and a "give" there)
                return max(sum(1 for d in docs if p & d) for p in parts)

            def whole(t, first=False):
                # (common words alone say a gloss only together: every other sentence has the "you" of şey's "uh, you
                # know", and the seventeenth word of Turkish was not "thing")
                parts = [p - {"to"} or p for p in (gx.keys(_PAREN_RE.sub(" ", x)) - _ARTICLES for x in re.split(r"[,;]", t)) if p]
                if gx.english and not first:
                    # (every other sentence has a "be": شدن "to become" is not pushed out by its "to be")
                    parts = [p for p in parts if not p <= _EN_HELPERS]
                return sum(1 for d in docs if any(p <= d for p in parts))
            # the dictionary's first stands where the sentences use it at all
            # (رجل "to go on foot, to walk": every other sentence has a "go", and the man of its sentences was a walk)
            if (whole(glosses[0], True) if RULE_GLOSS_WHOLE else hits(glosses[0], False)) < need:
                for content_only in (True, False):
                    scored = [((hits(t, content_only) if content_only or not RULE_GLOSS_WHOLE else whole(t)), -i, t) for i, t in enumerate(glosses)]
                    n, _i, t = max(scored)
                    if n >= need:
                        return t[:120]
            # A MARKED SENSE THE SENTENCES NEVER USE IS NO GLOSS.  zucchino's one line in the
            # dictionary is Swiss slang ("German-speaking Swiss": colloquial, Switzerland) and
            # its sentence says "Courgettes are green": a plain sense where there is one, else
            # none -- the word keeps its sentences and its corpus translation, if any.
            if not any(hits(t, True) for t in glosses):
                plain_ones = [t for t in glosses if tier.get(t, 0) == 0]
                return plain_ones[0][:120] if plain_ones else ""
        return glosses[0][:120]

    def shown_pos(self, w, gloss, lines):
        """The part of speech written with the word: that of the dictionary's entry its gloss is a line of, where the
        word's own dictionary gave it (RULE_POS_OF_GLOSS); else its first entry's.  `lines`: {gloss: line}."""
        if not RULE_POS_OF_GLOSS or self.word_from == "bridged" or not gloss or w.multi:
            return w.pos
        return (getattr(self, "word_line_pos", None) or {}).get(lines.get(gloss)) or w.pos

    def closed_lines(self, senses):
        """The word's lines that are a closed-class entry's (a preposition's, a conjunction's...): they may name
        the gloss language's small words (wordsense.RULE_CLOSED_SMALL_WORDS; the function-words brief A)."""
        pos = getattr(self, "line_pos", None) or {}
        marked = getattr(self, "line_marked", None) or {}
        # (a line the dictionary tags dialectal, regional, archaic...: از's "I" is a dialect's pronoun, می's "but" a
        # dialect's conjunction, and every sentence's translation holds "I" or "but")
        return frozenset(line for line, _t in senses or () if (pos.get(line) or "") in _CLOSED_LINE_POS
                         and not marked.get(line))

    def gloss_capital(self, shown):
        """Does the gloss language's own dictionary write `shown` with its capital -- a headword (John, India,
        Miss) or a form of one (Poles)?  None where that dictionary is not here (a name is then what the
        sentences write, as before).  B's name rule asks it: "Tablet" and "Killer" are only written small there."""
        db = self.gloss_db()
        if db is None or not shown or shown[:1] == shown[:1].lower():
            return None
        try:
            if db.execute("SELECT 1 FROM entry WHERE headword = ? LIMIT 1", (shown,)).fetchone():
                return True
            return bool(db.execute("SELECT 1 FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? "
                                   "AND substr(e.headword, 1, 1) != lower(substr(e.headword, 1, 1)) LIMIT 1",
                                   (shown,)).fetchone())
        except sqlite3.Error:
            return None

    def usage_glossed(self, line):
        """A closed-class entry's usage note with a gloss after its colon names that gloss (the function-words
        brief A): Wiktionary's به is "Expresses the indirect object: to; for", and the note alone kept به from
        every meaning.  A note with no such gloss ("Used to mark the direct object") still names nothing."""
        n, text = line
        ws_mod = self.ws
        if not ws_mod.RULE_COLON_GLOSS or (getattr(self, "line_pos", None) or {}).get(n) not in _CLOSED_LINE_POS:
            return False
        got = ws_mod.colon_gloss(text or "")
        return bool(got) and got != text and not _USAGE.match(got)

    def gloss_leads(self, w):
        """Is this word shown by its dictionary gloss first (4.1)?  A closed-class word, and every
        word under GRAMMAR_RANK (GLOSS_LEAD_RANK)."""
        return w.rank <= GLOSS_LEAD_RANK or (w.pos or "") in _CLOSED_POS

    def lead_forms(self, head):
        """The forms the gloss language's own dictionary gives a gloss word, as the gloss index keys them
        (Italian essere: è, sono, era ...) -> a frozenset, empty for English (the index stems it) or where
        that dictionary is not here.  A gloss that leads is counted in the sentences by them: an English
        pack glossed in Italian says "è", never "essere"."""
        if self.G.code == "en":
            return frozenset()
        cache = self.__dict__.setdefault("_lforms", {})
        if head in cache:
            return cache[head]
        db = self.__dict__.get("_gdict", False)
        if db is False:
            p = self.lookup.path_for(self.G.code)
            db = self._gdict = _ro(p) if os.path.isfile(p) else None
        got = set()
        if db is not None:
            for (f,) in db.execute("SELECT DISTINCT f.form FROM form f JOIN entry e ON e.id = f.entry_id "
                                   "WHERE e.headword = ? LIMIT 2000", (head,)):
                toks = self.gx.tokens(f)
                if len(toks) == 1:
                    got.add(toks[0][1])
        cache[head] = frozenset(got)
        return cache[head]

    def lead_with_gloss(self, gloss, senses, trs, cands):
        """Put the dictionary's gloss first among a word's translations: ([Translation] reordered, the
        one that leads), or (trs, None) where the gloss has no short part to lead with.

        THE GLOSS LEADS, AND A TRANSLATION FROM THE SENTENCES ONLY WHEN THE DICTIONARY NAMES IT (the
        owner, 2026-12-04).  The gloss's first part the translations hold is the main one; where none
        holds it (und "and": a gloss-language word too common for the corpus to name), it is made one,
        and the sentences that were unsorted or under a translation only the corpus named, and that
        write it, are put under it.  A sentence under another of the dictionary's senses keeps it
        (من "who" is not "of" because "of" is in the sentence).  The rest follow: the dictionary's
        senses, then the corpus's.  The main translation is written first and read first (the pack's
        row order), whatever its count: a sentence may say "an" where یک is "one".

        ONLY WITH A MEANING THE SENTENCES CARRY, WHEN THEY CARRY ONE (the coordinator, 2026-12-04, from
        the en-fa readings): where no sentence writes any part of the gloss, and GLOSS_YIELDS_MIN sentences
        write another of the dictionary's translations (en-ja go: 行く, where the gloss was 鳴く, an
        animal's cry) or a third of them or more (GLOSS_YIELDS_SHARE) one only the corpus names (just:
        عادل "righteous" is in no sentence, فقط in 11 of 22; oh: اِی "vocative" in none, اوه in one of
        two), the gloss does not lead.  A stray translation of the corpus's does not displace it (en-de
        is: "tun" in 6 of 32), nor one sentence (hi कर: "tax" in 1 of 33).  Where more than half of the
        word's sorted sentences write a translation the dictionary also names, GLOSS_YIELDS_MIN at least
        and twice as many as write the gloss, that one leads (en-de me: mir in 24, the gloss ich in 8)."""
        if not gloss or _USAGE.match(gloss):
            return trs, None
        gx = self.gx
        pieces = []
        for part in re.split(r"[,;]", _PAREN_RE.sub(" ", gloss)):
            part = re.sub(r"^(to|a|an|the)\s+", "", part.strip(), flags=re.I).strip(" .:")
            toks = gx.tokens(part)
            if toks and len(toks) <= 3:
                pieces.append((part, toks))
        if not pieces:
            return trs, None
        # the gloss's own line: where a sense names its first part (the gloss was made from it)
        first = pieces[0][0].lower()
        line = next((ln for ln, text in senses if first in text.lower()), senses[0][0] if senses else 0)
        # each part of the gloss as a translation: the one the translations already have, else a new
        # one; the part most sentences write leads ("you guys; you": you), the first of equals
        options = []
        for part, toks in pieces:
            keys = {k for _s, k in toks} - _ARTICLES
            whole = " ".join(k for _s, k in toks)
            have = next((t for t in trs if t.trans == whole or (
                len(toks) == 1 and (t.trans in keys or t.variants & keys))), None)
            if have is None:
                have = self.ws.Translation(whole, line,
                                           variants=self.lead_forms(part) if len(toks) == 1 else ())
                have.shown = part
            options.append(have)
        held = [sum(1 for s in cands if self.ws.assign(s["dst"], [t], gx)[0]) for t in options]
        best = max(range(len(options)), key=lambda i: (held[i], -i))
        lead = options[best]
        sorted_ = collections.Counter(s.get("trans", "") for s in cands if s.get("trans"))
        if held[best] == 0 and any(
                (t.dict_sense >= 0 and sorted_.get(t.trans, 0) >= GLOSS_YIELDS_MIN)
                or sorted_.get(t.trans, 0) >= GLOSS_YIELDS_SHARE * len(cands) for t in trs if t not in options):
            return trs, None                        # the sentences carry another meaning
        named = [t for t in trs if t.dict_sense >= 0 and t not in options and sorted_.get(t.trans)]
        if named:
            top = max(named, key=lambda t: sorted_[t.trans])
            # the gloss's own count: the sentences sorted under it where the translations had it (en-de me:
            # ich in 8, though 13 hold an "ich", the subject's), else those that write it
            own = sorted_.get(lead.trans, 0) if lead in trs else held[best]
            if sorted_[top.trans] * 2 > sum(sorted_.values()) and sorted_[top.trans] >= max(GLOSS_YIELDS_MIN, 2 * own):
                lead = top
        if lead.dict_sense < 0:
            lead.dict_sense = line
        open_ = {""} | {t.trans for t in trs if t.dict_sense < 0 and t is not lead}
        for s in cands:
            if s.get("trans", "") in open_:
                tr, hit = self.ws.assign(s["dst"], [lead], gx)
                if tr:
                    s["trans"], s["hit"] = tr, hit
        rest = [t for t in trs if t is not lead]
        out = [lead] + [t for t in rest if t.dict_sense >= 0] + [t for t in rest if t.dict_sense < 0]
        for t in out:
            t.n = sum(1 for s in cands if s.get("trans") == t.trans)
        return out, lead

    def ref_of(self, kind, nos, src, dst):
        if nos and all(x is not None for x in nos):
            return "%s:%s" % (kind, "-".join(str(x) for x in nos))
        return "text:" + hashlib.sha1((src + "\t" + dst).encode("utf-8")).hexdigest()[:12]

    def tatoeba(self, w):
        """The word's direct pairs, read for its pool."""
        if not w.pool:
            return []
        pool = {item[1]: item for item in w.pool}
        cols = "id, src, dst" + (", src_no, dst_no, src_by, dst_by" if self.numbers else ", 0, 0, 0, 0") + (
            ", coll, grp, ref, credit" if self.outside else "")
        rows = self.c.execute("SELECT %s FROM pair WHERE id IN (%s)" % (
            cols, ",".join("?" * len(pool))), list(pool)).fetchall()
        out = []
        for r in rows:
            negs, pid, first, n, dup, form, hard = pool[r[0]]
            src, dst = r[1], r[2]
            if self.outside and r[7]:
                # A PAIR FROM OUTSIDE TATOEBA: its collection named, its group kept for `choose`
                grp = r[8] or 0
                band = self.pair_band(pid)
                out.append({"src": src, "dst": dst, "form_f": form, "score": -negs - GROUP_STEP * grp
                            - BAND_STEP * band - (LOW_STEP if pid in self.xlow else 0.0), "n": n,
                            "dup": dup, "source": 1, "grp": grp, "band": band, "whole": 1, "pid": pid, "first": first,
                            "hard": hard, "ref": r[9], "origin": self.outside_origin(r[7], grp, r[10], "tatoeba", r[9]),
                            "low": self.xlow.get(pid, "")})
                continue
            origin = {"source": "tatoeba", "licence": TATOEBA_LICENCE}
            nos = None
            if self.numbers:
                nos = (r[3], r[4])
                if r[3] is not None:
                    origin["tatoeba"] = [{"no": r[3], "by": r[5] or "", "lang": self.L.code},
                                         {"no": r[4], "by": r[6] or "", "lang": self.G.code}]
            band = self.pair_band(pid)
            out.append({"src": src, "dst": dst, "form_f": form, "score": -negs - BAND_STEP * band, "n": n,
                        "dup": dup, "source": 1, "band": band, "whole": 1, "pid": pid, "first": first, "hard": hard,
                        "ref": self.ref_of("tatoeba", nos, src, dst), "origin": origin})
        return out

    def examples(self, w):
        if not (self.dict_gloss and self.has.get("examples") and w.entries):
            return []
        out = []
        q = ("SELECT entry_id, sense, text, trans, ref FROM example WHERE entry_id IN (%s) "
             "ORDER BY entry_id, sense, rowid" % ",".join("?" * len(w.entries)))
        counter = {}
        try:
            rows = self.dict.execute(q, w.entries).fetchall()
        except sqlite3.Error:
            return []
        import getdict
        for eid, sense, text, trans, ref in rows:
            key = (eid, sense)
            counter[key] = counter.get(key, 0) + 1
            if RULE_EXAMPLE_PLACEHOLDER and getdict.placeholder(trans):
                self.lost(w.key, "example: no translation but a placeholder")
                continue
            if not text or not trans:
                continue
            ws = self.words_of(text)
            if not (self.lens["short"] <= len(ws) <= self.lens["max"]):
                continue
            hit = [f for f in ws if f in w.forms]
            if not hit:
                continue
            lv, ranks, _keys = self.level_of_words(ws, w)
            s = self.score(ranks, len(ws)) + (1.0 if lv > w.level else 0.0)
            head = self.entries[eid][0]
            low = "dated" if RULE_DATED_EXAMPLES and getdict.dated(ref) else ""
            out.append({"src": text, "dst": trans, "form_f": hit[0], "score": s + (LOW_STEP if low else 0.0),
                        "n": len(ws),
                        "dup": hash(frozenset(ws)), "source": 2, "whole": 1, "words": ws,
                        "hard": self.harder(ws, w), "hard_optional": True,
                        "ref": "wiktionary:%s:%d:%d" % (head, sense, counter[key] - 1),
                        "origin": {"source": "wiktionary", "licence": self.dict_licence,
                                   "entry": head, "ref": ref or ""}, "low": low})
        return out

    def own_chunks(self, w):
        idx = set()
        for f in w.forms:
            idx.update(self.chunk_ix.get(f, ()))
        out = []
        for i in sorted(idx):
            src, dst, ref, origin, whole, ws = self.chunks[i]
            hit = [f for f in ws if f in w.forms]
            lv, ranks, _keys = self.level_of_words(ws, w)
            s = self.score(ranks, len(ws)) + (1.0 if lv > w.level else 0.0)
            out.append({"src": src, "dst": dst, "form_f": hit[0], "score": s, "n": len(ws),
                        "dup": hash(frozenset(ws)), "source": 3, "whole": whole, "words": ws,
                        "hard": self.harder(ws, w), "hard_optional": True,
                        "ref": ref, "origin": dict(origin)})
        return out

    def short_of_three(self, cands, w):
        """Whether `choose` would keep fewer than three sure sentences of these (a dry run: nothing
        counted for a measurement, and a sentence's `trans` is not needed below the cap of five)."""
        why, self.why = self.why, None
        try:
            kept = self.choose([dict(c, trans=c.get("trans", "")) for c in self.helpable(cands)
                                if not self.fallback(c)], w, 3)
            return sum(1 for k in kept if self.sure(k)) < 3
        finally:
            self.why = why

    def pivoted(self, w):
        """The word's pivoted pairs (source 4): in its own band, or with the one harder word a direct
        pair may hold (HELP_WORDS), glossed on a tap and scored after, as a direct pair's is."""
        if not self.pivots:
            return []
        seqs = self._cpd_seqs.get(w.key)
        if seqs and w.multi:
            return self.pivoted_compound(w, seqs)
        forms = sorted(w.forms)
        rows = self.c.execute(
            "SELECT DISTINCT p.id, p.src, p.dst, p.src_no, p.dst_no, p.src_by, p.dst_by, p.via, "
            "p.mid, p.mid_no, p.routes, %s, %s FROM ptok t JOIN pivot p ON p.id = t.pivot_id "
            "WHERE t.word IN (%s) LIMIT 200" % ("p.mid_by" if self.mid_by else "NULL",
                                               "p.coll, p.grp, p.ref, p.credit" if self.x_piv else
                                               "NULL, NULL, NULL, NULL",
                                               ",".join("?" * len(forms))), forms).fetchall()
        out = []
        for (pid, src, dst, sno, dno, sby, dby, via, mid, mno, routes, mby, xcoll, xgrp, xref, xcred) in rows:
            ws = self.words_of(src)
            if not (self.lens["short"] <= len(ws) <= self.lens["max"]):
                continue
            hit = [f for f in ws if f in w.forms]
            if not hit:
                continue
            lv, ranks, _keys = self.level_of_words(ws, w)
            hard = self.harder(ws, w) if lv != w.level else ()
            if lv != w.level and not hard:
                self.lost(w.key, "pivot of another band")
                continue
            s = (self.score(ranks, len(ws)) - (1.5 if (routes or 0) >= 2 else 0.0)
                 + (RAREST_FIRST if any(r > w.rank for r in ranks) else 0.0) + HELP_COST * len(hard))
            if xcoll:
                # a Global Voices pair whose two stories were each translated from a third language
                out.append({"src": src, "dst": dst, "form_f": hit[0], "score": s, "n": len(ws),
                            "dup": hash(frozenset(ws)), "source": 4, "grp": xgrp or 0,
                            "band": self.pivot_band(pid, src, dst), "whole": 0, "words": ws,
                            "hard": hard, "ref": xref,
                            "origin": dict(self.outside_origin(xcoll, xgrp, xcred, "pivot", xref), pivoted=True),
                            "low": self.xlow.get(("pivot", pid), "")})
                continue
            origin = {"source": "pivot", "licence": TATOEBA_LICENCE, "via": via or "",
                      "mid": mid or "", "routes": routes or 1}
            if sno is not None:
                origin["tatoeba"] = [{"no": sno, "by": sby or "", "lang": self.L.code},
                                     {"no": mno, "by": (mby or "") if self.mid_by else None,
                                      "lang": via or ""},
                                     {"no": dno, "by": dby or "", "lang": self.G.code}]
            out.append({"src": src, "dst": dst, "form_f": hit[0], "score": s, "n": len(ws),
                        "dup": hash(frozenset(ws)), "source": 4, "band": self.pivot_band(pid, src, dst), "whole": 0,
                        "words": ws, "hard": hard,
                        "ref": self.ref_of("pivot", (sno, mno, dno), src, dst),
                        "origin": origin})
        if seqs:
            # a separable verb (anrufen) has its pieces apart too: "ruft ... an"
            have = {x["ref"] for x in out}
            out += [x for x in self.pivoted_compound(w, seqs) if x["ref"] not in have]
        return out

    def pivoted_compound(self, w, seqs):
        """A compound's pivoted pairs (D1, a0.8.4): the sentences of its rarest piece's word in which the compound
        stands (cpd_finds) and which carry it (cpd_carried: the translation or the alignment gives it a meaning),
        each one as pivoted() makes a sentence, its form the pieces (together: one place; apart: a tuple)."""
        df = self.df

        def forms_of(k):
            x = self.words.get(k)
            return sorted((x.forms | {k}) & set(df)) if x is not None else ([k] if k in df else [])
        out, seen = [], set()
        for seq in seqs:
            rare = min(seq, key=lambda k: sum(df.get(f, 0) for f in forms_of(k)))
            fs = forms_of(rare)
            if not fs:
                continue
            rows = self.c.execute(
                "SELECT DISTINCT p.id, p.src, p.dst, p.src_no, p.dst_no, p.src_by, p.dst_by, p.via, "
                "p.mid, p.mid_no, p.routes, %s FROM ptok t JOIN pivot p ON p.id = t.pivot_id "
                "WHERE t.word IN (%s) LIMIT 200" % ("p.mid_by" if self.mid_by else "NULL", ",".join("?" * len(fs))),
                fs).fetchall()
            for (pid, src, dst, sno, dno, sby, dby, via, mid, mno, routes, mby) in rows:
                if pid in seen:
                    continue
                seen.add(pid)
                toks = self.sent_toks(src)
                finds = self.cpd_finds(toks)
                idx = next((ix for ek, ix in finds if ek == w.key), None)
                if idx is None:
                    continue
                together = idx[-1] - idx[0] == len(idx) - 1
                en = mid if (via or "") in ("eng", "en") else None
                linked = None
                if not self.cpd_named(w.key):
                    got = self.links_of(toks, dst, en if self.bridge is not None else None, finds, src=src)
                    linked = got[1].get(w.key) if got else None
                if not self.cpd_carried(w.key, dst, together, linked):
                    self.lost(w.key, "expression not in the translation")
                    continue
                parts = [toks[i] for i in idx]
                rest = [t for i, t in enumerate(toks) if i not in idx]
                n = len(rest) + 1
                if not (self.lens["short"] <= n <= self.lens["max"]):
                    continue
                # (its words as the reader reads them: نمی and توانم apart are نمیتوانم, no rare words; multis)
                read = [x for x in self.joined_words(src, rest) if x not in parts]
                lv, ranks, _keys = self.level_of_words(read, w)
                hard = self.harder(read, w) if lv != w.level else ()
                if lv != w.level and not hard:
                    self.lost(w.key, "pivot of another band")
                    continue
                sc = (self.score(ranks, n) - (1.5 if (routes or 0) >= 2 else 0.0)
                      + (RAREST_FIRST if any(r > w.rank for r in ranks) else 0.0) + HELP_COST * len(hard))
                origin = {"source": "pivot", "licence": TATOEBA_LICENCE, "via": via or "",
                          "mid": mid or "", "routes": routes or 1}
                if sno is not None:
                    origin["tatoeba"] = [{"no": sno, "by": sby or "", "lang": self.L.code},
                                         {"no": mno, "by": (mby or "") if self.mid_by else None, "lang": via or ""},
                                         {"no": dno, "by": dby or "", "lang": self.G.code}]
                out.append({"src": src, "dst": dst, "form_f": " ".join(parts) if together else tuple(parts),
                            "score": sc, "n": n, "dup": hash(frozenset(toks)), "source": 4,
                            "band": self.pivot_band(pid, src, dst), "whole": 0,
                            "words": toks, "hard": hard, "ref": self.ref_of("pivot", (sno, mno, dno), src, dst),
                            "origin": origin})
        return out

    @staticmethod
    def solo_meaning(trs, named):
        """THE SENSE RULE of a sentence with no translation, which no translation can tell: ("one",
        the translation it goes to or '') for a word of one meaning -- one dictionary sense line at most
        and one translation at most named by its translated sentences --, ("several", '') otherwise
        (unsorted: a review, never a word's first sentence), None where the word has no meaning to show
        beside it at all."""
        tr_n = [t for t in trs if t.n]
        if RULE_SOLO_CUE_FROM_DICT:
            # THE CUE IS THE DICTIONARY'S GLOSS (fixes.md 16 cue): a translation the sentences named fewer than
            # SOLO_CUE_MIN times is no meaning to file the sentence under (it is shown as the cue): the sentence
            # goes unsorted, and the study page says the word's gloss; a word with neither has nothing to say
            sure = [t for t in tr_n if t.n >= SOLO_CUE_MIN]
            if not named and not sure:
                return None
            if len(named) <= 1 and len(tr_n) <= 1:
                return "one", (sure[0].trans if sure else "")
            return "several", ""
        if not named and not tr_n:
            return None
        if len(named) <= 1 and len(tr_n) <= 1:
            return "one", (tr_n[0].trans if tr_n else "")
        return "several", ""

    def shared_form(self, f):
        """Is the form one that another headword or a name shares (fixes.md 16, RULE_SOLO_OWN_FORM): another
        headword's form too (form_other, form_also), a name's page, or a name in its own sentences?"""
        return bool(f in self.form_other or f in self.form_also or f in self.name_pages or self.form_is_name(f))

    def known_key(self, f):
        """The pack word a form belongs to: the pack's own (`form_key`), else, for a form no translated
        sentence holds, the dictionary's -- its form rows, its headwords, the reader's affix rules (`peel`)
        -- where they reach a word of the pack (the commonest of them).  A form found so is a form of that
        word from now on: its level and rank are the word's.  None: no word of the pack."""
        k = self.form_key.get(f)
        if k is not None or self.dict is None:
            return k
        got = self._dkey.get(f, False)
        if got is not False:
            return got
        ids = [e for (e,) in self.dict.execute("SELECT entry_id FROM form WHERE form = ?", (f,))]
        ids += self.by_head.get(f, []) + list(self.lookup.twin_entries(self.lk_conn, f))
        if not ids:
            e = self.peel(f)
            ids = [e] if e is not None else []
        best = None
        for e in ids:
            head, pos = self.entries.get(e, ("", ""))
            if pos in _NOT_WORDS or pos == "name":
                continue
            w = self.words.get(self.fold_head(head))
            if w is not None and (best is None or w.rank < best.rank):
                best = w
        got = best.key if best is not None else None
        self._dkey[f] = got
        if best is not None:
            self.form_key[f] = best.key
            self.flevel[f], self.frank[f] = best.level, best.rank
        return got

    def dict_gloss_of(self, f):
        """A form no word of the pack has that the dictionary knows (a verb form no translated sentence
        holds): its meaning there, the first gloss of its commonest entry, in the gloss language only
        (`dict_gloss`); '' where the dictionary does not know it or cannot gloss it."""
        if not self.dict_gloss:
            return ""
        got = self._dkey.get(("gloss", f))
        if got is None:
            ids = [e for (e,) in self.dict.execute("SELECT entry_id FROM form WHERE form = ?", (f,))]
            ids += self.by_head.get(f, [])
            if not ids:
                e = self.peel(f)
                ids = [e] if e is not None else []
            ids = [e for e in ids if self.entries.get(e, ("", "name"))[1] not in _NOT_WORDS
                   and self.entries[e][1] != "name"]
            got = ""
            if ids:
                keep = self.line_pos, self.line_tier          # the word being built uses them
                w = _Word(f, self.entries[ids[0]][0])
                w.entries = sorted(set(ids))
                senses = self.senses_of(w)
                got = self.first_gloss(senses) if senses else ""
                self.line_pos, self.line_tier = keep
            self._dkey[("gloss", f)] = got
        return got

    def own_forms(self, w):
        """The word's forms its dictionary entries list that no translated sentence holds (metto of
        mettere, where only mette is in a pair), and that no other headword also has: a sentence with no
        translation may hold one.  They become forms of the word."""
        if self.dict is None or not w.entries:
            return
        mine = set(w.entries)
        q = "SELECT form, entry_id FROM form WHERE entry_id IN (%s)" % ",".join("?" * len(mine))
        for raw, _e in self.dict.execute(q, sorted(mine)).fetchall():
            f = self.fold(raw)
            if not f or f in w.forms or f in self.form_key or (self.L.spaced and " " in f):
                continue
            owners = {e for (e,) in self.dict.execute("SELECT entry_id FROM form WHERE form = ?", (raw,))}
            if owners - mine:
                continue
            w.forms.add(f)
            self.form_key[f] = w.key
            self.flevel[f], self.frank[f] = w.level, w.rank

    def solo_of(self, w, trs, named):
        """The word's sentences with no translation (source 5), for a word the translated ones leave
        short of three: the corpus's `solo` rows holding one of its forms, the earlier collections and
        the native speakers' first.  Each is held to the rules of any sentence: the corpus's length range,
        the word's band with at most the one harder word a pivoted pair may hold (glossed on a tap), and
        every other word of it a word of the pack (or a name, or no word at all: a number), so that each
        can be tapped for its meaning.  A form another headword also has is used only where the
        collection's own analysis says it is this word's (`whose`).  Names and
        near-duplicates are `is_name`'s and `choose`'s, against every sentence of the word."""
        self.own_forms(w)
        forms = sorted(w.forms)
        rows = self.c.execute(
            "SELECT DISTINCT s.id, s.src, s.coll, s.grp, s.ref, s.src_no, s.src_by, s.skill, s.licence, "
            "s.credit, s.ana FROM stok t JOIN solo s ON s.id = t.solo_id WHERE t.word IN (%s) "
            "ORDER BY s.grp, (s.skill = ?) DESC, s.id LIMIT %d" % (",".join("?" * len(forms)), SOLO_READ),
            forms + [NATIVE_SKILL]).fetchall()
        if not rows:
            return []
        meaning = self.solo_meaning(trs, named)
        if meaning is None:
            self.lost(w.key, "solo: no meaning to show", len(rows))
            return []
        sense, trans = meaning
        out, shared = [], []
        names = self.names
        for (_id, src, coll, grp, ref, sno, sby, skill, lic, credit, ana) in rows:
            ws = self.words_of(src)
            if not (self.lens["short"] <= len(ws) <= self.lens["max"]):
                self.lost(w.key, "length")
                continue
            hit = [f for f in ws if f in w.forms]
            if not hit:
                continue
            if RULE_SOLO_OWN_FORM and any(self.shared_form(f) for f in hit):
                # fixes.md 16: no translation can say whose a form is that another headword or a name shares
                self.lost(w.key, "solo: a form another word or a name shares")
                continue
            others = [f for f in dict.fromkeys(ws) if f not in w.forms]
            # EVERY OTHER WORD KNOWN, to the pack or to the dictionary, so that each can be tapped for its
            # meaning: a word of the pack at its own level; a word only the dictionary knows (no
            # translated sentence holds it) as the rarest, so it can only be the one harder word, glossed
            # by the dictionary; a name or a number needs no meaning
            ranks, harder, by_dict, unknown = [], [], [], False
            for f in others:
                if self.known_key(f) is not None:
                    ranks.append(self.frank.get(f, 1 << 20))
                    if self.flevel.get(f, LEVELS) > w.level:
                        harder.append(f)
                elif f in names or not any(ch.isalpha() for ch in f):
                    ranks.append(1)
                else:
                    g = self.dict_gloss_of(f)
                    if not g:
                        unknown = True
                        break
                    ranks.append(1 << 20)
                    if w.level < LEVELS:
                        harder.append(f)
                    by_dict.append((f, g))
            if unknown:
                self.lost(w.key, "solo: a word not known")
                continue
            if len(harder) > HELP_WORDS:
                self.lost(w.key, "solo: another band")
                continue
            hard = tuple(f for f in harder if f in self.form_key)
            coll = coll or "tatoeba"
            native = skill == NATIVE_SKILL
            score = (self.score(ranks, len(ws)) + (RAREST_FIRST if any(r > w.rank for r in ranks) else 0.0)
                     + HELP_COST * len(hard) - (NATIVE_BONUS if native else 0.0))
            origin = {"source": SOLO_ORIGIN, "collection": coll, "group": grp,
                      "licence": lic or TATOEBA_LICENCE, "sense": sense}
            if native:
                origin["native"] = True
            if sno is not None and coll == "tatoeba":
                origin["tatoeba"] = [{"no": sno, "by": sby or "", "lang": self.L.code}]
            try:
                extra = json.loads(credit or "{}")
            except ValueError:
                extra = {}
            if not extra and coll != "tatoeba":
                extra = self.xcredit.get(coll, {})       # the collection's own credit, kept once in `coll`
            if isinstance(extra, dict):
                for k in ("credit", "link", "cite", "name"):
                    if extra.get(k):
                        origin[k] = extra[k]
            mine = [f for f in hit if f in self.form_other]
            item = {"src": src, "dst": "", "hit": "", "trans": trans, "form_f": (mine or hit)[0],
                    "score": score, "n": len(ws), "dup": hash(frozenset(ws)), "source": SOURCE_SOLO,
                    "grp": grp, "whole": 0, "words": ws, "hard": hard, "ana": ana or "",
                    # ONE HARDER WORD HELPED, as on a translated sentence (fixes.md 17 helps, RULE_SOLO_ONE_HELP):
                    # every other word glossed by its card's first meaning was wrong somewhere in 88 % of them
                    "help_more": () if RULE_SOLO_ONE_HELP else
                    tuple(f for f in others if f in self.form_key and f not in hard),
                    "help_dict": tuple(x for x in by_dict if x[0] in harder),
                    "help_dict_more": () if RULE_SOLO_ONE_HELP else tuple(x for x in by_dict if x[0] not in harder),
                    "ref": ref, "origin": origin}
            (shared if mine else out).append(item)
        if shared:
            out += self.whose(w, shared)
        return out

    def whose(self, w, cands):
        """Of sentences with no translation whose form another headword also has (chiese: churches, and
        "asked"), those that are this word's: the collection's own analysis where it has one (`ana`,
        [[form, lemma, upos], ...]: the treebanks').  Without it, none -- no translation tells which word
        it is, and the builder asks no analyzer."""
        keep = []
        for s in cands:
            said = None
            try:
                ana = json.loads(s.get("ana") or "[]")
            except ValueError:
                ana = []
            for row in ana if isinstance(ana, list) else ():
                if isinstance(row, list) and len(row) >= 2 and self.fold(str(row[0])) in w.forms and row[1]:
                    said = self.fold_head(str(row[1])) == w.key
                    break
            if said is True:
                keep.append(s)
            else:
                self.lost(w.key, "solo: a form another word shares")
        return keep

    def sample(self, w):
        """More of the word's translations, from any band, only counted."""
        if w.multi or not w.pool:
            return []
        forms = sorted(w.forms)
        return [r[0] for r in self.c.execute(
            "SELECT p.dst FROM tok t JOIN pair p ON p.id = t.pair_id WHERE t.word IN (%s) "
            "LIMIT %d" % (",".join("?" * len(forms)), SAMPLE), forms)]

    def sample_pairs(self, w, sample):
        """The sample's pairs as aligned_for takes them: {dst, pid, first, n}."""
        forms = sorted(w.forms)
        want = set(sample)
        out, seen = [], set()
        for rid, pid, dst, src in self.c.execute(
                "SELECT t.rowid, p.id, p.dst, p.src FROM tok t JOIN pair p ON p.id = t.pair_id "
                "WHERE t.word IN (%s) LIMIT %d" % (",".join("?" * len(forms)), SAMPLE), forms):
            if dst not in want or pid in seen:
                continue
            seen.add(pid)
            rows = [r for (r,) in self.c.execute(
                "SELECT rowid FROM tok WHERE rowid >= ? AND rowid < ? AND pair_id = ?",
                (rid - 64, rid + 64, pid))]
            out.append({"dst": dst, "src": src, "source": SOURCE_DIRECT, "pid": pid, "first": min(rows),
                        "n": max(rows) - min(rows) + 1})
        return out

    def is_name(self, w, sents):
        """A word of a cased script written with a capital in the middle of
        its sentences nearly every time is a name."""
        if w.multi or not any(ch.lower() != ch.upper() for ch in w.key):
            return False
        ents = getattr(self, "entries", None) or {}
        if any(ents[e][1] == "pron" for e in w.entries if e in ents):
            return False                 # English I, written with a capital everywhere, is a pronoun
        capital_noun = (w.head[:1] != w.head[:1].lower() and (w.pos or "") not in ("", "name")) or any(
            ents[e][1] == "noun" and ents[e][0][:1] != ents[e][0][:1].lower() for e in w.entries if e in ents)
        if self.L.noun_capitals and capital_noun:
            # (a noun among its pages is enough: German plan is the adjective "flat" and Plan "plan", one word)
            # THE DICTIONARY WRITES IT WITH A CAPITAL AND IT IS NO NAME, in a language that writes every noun
            # so (lib/languages.json noun_capitals): German's Frau, Kind, Haus are written so mid-sentence,
            # and the test below left the German pack without them.  Only there (English George, David and
            # Jesus have pages as nouns too, and came back as words to learn).  A form that has a name's page
            # as well (German Charlotte, Molly; but also Zeit, Gott, Buch) is put to the name test that a
            # capital cannot answer here: a name comes back in the translation as itself.  WITHOUT A NAME'S
            # PAGE (2.3: German Molly has only the drug's), the same, from three sentences, once in the middle
            # of one: Tennis is "Tennis is great" at a sentence's start, and tennis in the middle
            if not (w.forms | {w.key}) & self.name_pages:
                return len(sents) >= 3 and self.kept_in_translation(w, sents, mid=True)
            return self.kept_in_translation(w, sents)
        mid = caps = 0
        named = bool((w.forms | {w.key}) & self.name_pages)
        for s in sents:
            src = s["src"]
            for m in re.finditer(r"\S+", src):
                tok = self.lookup._bare(m.group(0), self.L)
                if not tok or self.fold(tok) not in w.forms:
                    continue
                before = src[:m.start()].rstrip()
                if not before or _SENT_END.search(before) or before[-1] in "\"'“«:—-":
                    continue
                mid += 1
                if tok[0] != tok[0].lower():
                    caps += 1
        if mid < 3 and named:
            # TOO SELDOM IN THE MIDDLE OF ITS SENTENCES FOR THE CAPITAL TO SAY, and the word has a name's page
            # (2.3: English Scott, a surname and the stamp catalogue, starts two of its three sentences): the
            # translations say it, as for a German noun -- a name comes back as itself
            return self.kept_in_translation(w, sents)
        return mid >= 3 and caps >= NAME_SHARE * mid

    def kept_in_translation(self, w, sents, mid=False):
        """A capitalised word whose translation writes it as it is, with a capital, in nearly all its
        sentences: a name (German Charlotte is Charlotte in English; Zeit is "time", Gott is "God").  `mid`:
        and in the middle of one of them at least, where a sentence's capital cannot be the reason."""
        n = same = inside = 0
        spelt = {self.fold(f) for f in w.forms | {w.key}}
        for s in sents:
            n += 1
            for m in re.finditer(r"\S+", s["dst"]):
                tok = self.lookup._bare(m.group(0), self.G)
                if tok and tok[0] != tok[0].lower() and self.fold(tok) in spelt:
                    same += 1
                    before = s["dst"][:m.start()].rstrip()
                    if before and not _SENT_END.search(before) and before[-1] not in "\"'“«:—-":
                        inside += 1
                    break
        return n >= 2 and same >= NAME_SHARE * n and (inside > 0 or not mid)

    def gloss_name(self, w, sents):
        """A word of a script with no capitals (Persian, Japanese) that is a name.

        is_name cannot see it: مری is written the same whether it is Mary or the
        oesophagus, and 東京 has no capital to show.  The translations can: a
        name comes back as one gloss word written with a capital inside its
        sentences every time (Mary, Tokyo), in nearly all the word's sentences,
        and nearly every sentence of the corpus holding that gloss word holds
        this word too -- which is what tells the name from Tom, who walks into
        a tenth of Tatoeba's sentences whatever they are about.  A dictionary
        sense that is not a name and says the same word keeps it (انگلیسی is
        English, خدا is God)."""
        if w.multi or len(sents) < 2 or any(ch.lower() != ch.upper() for ch in w.key):
            return False
        gx = self.gx
        # the pool is one band's sentences and they are alike (トムの… for の); the
        # sample is the word's sentences of any band
        dsts = [s["dst"] for s in sents] + self.sample(w)
        caps, seen = {}, {}
        for dst in dsts:
            for k in gx.keys_cased(dst, caps):
                seen[k] = seen.get(k, 0) + 1
        best = None
        for k, (mid, up) in caps.items():
            if len(k) < 2 or k == "i" or mid < 1 or up < NAME_SHARE * mid:
                continue
            if seen.get(k, 0) >= NAME_SHARE * len(dsts) and (best is None or seen[k] > seen[best]):
                best = k
        n = gx.df.get(best, 0) if best else 0
        if not n or not n / 3.0 <= w.count <= 3 * n:
            return False
        # then counted exactly, both ways: the gloss word in nearly all of the word's
        # sentences, and the word in a good share of the gloss word's.  A rare word whose
        # few sentences all name one man (相対性理論 and Einstein) is not his name.
        forms = sorted(w.forms)
        mine = [r[1] for r in self.c.execute(
            "SELECT DISTINCT p.id, p.dst FROM tok t JOIN pair p ON p.id = t.pair_id WHERE t.word IN (%s) "
            "LIMIT 3000" % ",".join("?" * len(forms)), forms)]
        both = sum(1 for dst in mine if best in gx.keys(dst))
        if both < 3 or both < NAME_SHARE * len(mine) or both < NAME_BOTH * n:
            return False
        if self.dict is not None and w.entries:
            q = "SELECT sense FROM entry WHERE id IN (%s) AND pos != 'name'" % ",".join("?" * len(w.entries))
            for (sense,) in self.dict.execute(q, w.entries):
                if best in gx.keys(sense or ""):
                    return False
        return True

    def per_word(self, at):
        ws_mod, gx = self.ws, self.gx
        words = sorted(self.words.values(), key=lambda w: w.rank)
        total = float(len(words) or 1)
        rows_word, rows_form, rows_trans, rows_sent, rows_topic, rows_pict = [], [], [], [], [], []
        rows_span = []
        rows_register = []
        rows_meaning, rows_entry, rows_variant = [], [], []
        rows_wentry, rows_wmeaning = [], []
        self.written_table()             # read once, and its stamp recorded, whatever the words reach
        self.trans_of = {}
        # WHAT THE PACK ENDED UP WITH, not what was installed: a dictionary's example table is there
        # whatever the gloss, a pivot table may be empty, and a topic source may name no word of
        # the pair; the pair's page says which sources and helps the words really have
        used = {"tatoeba": 0, "examples": 0, "chunks": 0, "pivots": 0, "solo": 0}
        solo_words = 0
        topics_by = {"wiktionary": 0, "wordnet": 0, "arasaac": 0, "shelf": 0}
        source_name = {1: "tatoeba", 2: "examples", 3: "chunks", 4: "pivots", 5: "solo"}
        sid = 0
        for i, w in enumerate(words):
            if i % 200 == 0:
                at(i / total)
                self.flush(rows_word, rows_form, rows_trans, rows_sent, rows_topic, rows_pict, rows_span)
            cands = self.tatoeba(w)
            if not w.multi and self.is_name(w, cands):
                self.leave_out(w, "name")
                continue
            cands += self.examples(w)
            cands += self.own_chunks(w)
            cands = self.prefix_free(w, cands)
            # PIVOTED PAIRS for a word the sources above leave short of three (brief 1.2): they were
            # read only for a word with no sentence at all, and Persian used 970 of its corpus's 6,973.
            # Short is what `choose` would keep of them; its cap per translation is five, so the
            # translations, not found yet, cannot change whether three are kept
            short = self.short_of_three(cands, w) if (self.pivots or self.solo) else False
            if self.pivots and short:
                more = self.prefix_free(w, self.pivoted(w))
                if more:
                    cands += more
                    short = self.short_of_three(cands, w) if self.solo else False
            if not w.multi and self.gloss_name(w, cands):
                self.leave_out(w, "name")
                continue
            self.line_pos, self.line_tier, self.aux_here = {}, {}, set()
            self.line_src, self.backward_blocked = {}, {}
            self.senses_from = ""           # "bridged" where bridged_senses_of gave them (a0.8.5, line_places)
            senses = (self.senses_of(w) if self.dict_gloss
                      else self.table_senses(w) if self.en_senses else [])
            # (held for the word: a later word's senses, read for its neighbours, replace the builder's own)
            self.word_from, self.word_heads = self.senses_from, dict(getattr(self, "line_head", None) or {})
            self.word_origin = dict(getattr(self, "line_origin", None) or {}) if self.senses_from == "bridged" else {}
            self.word_pos = dict(getattr(self, "line_pos", None) or {}) if self.senses_from == "bridged" else {}
            # fixes.md 29 (RULE_GLOSS_ITEM_TAGS): the own lines tagged vulgar, offensive or a slur, read now
            own_tagged, back_blocked = self.own_tagged_lines(senses), dict(self.backward_blocked)
            own_read = self.own_lines_read(senses)
            sample = self.sample(w)
            leads = self.gloss_leads(w)
            gloss = self.first_gloss(senses, [s["dst"] for s in cands] + sample, closed=leads) if senses else ""
            gloss_at = dict(getattr(self, "gloss_line", None) or {})
            self.word_line_pos = dict(getattr(self, "line_pos", None) or {})
            picts = self.pictograms_of(w, gloss)
            if not cands and not gloss and not picts:
                continue
            # a usage note ("Used to mark the direct object") names no
            # translation; its words would be taken for one
            named = [x for x in senses if not _USAGE.match(x[1]) or self.usage_glossed(x)]
            base_keys = set()
            for _line, text in senses:
                b = self.base_of(_PAREN_RE.sub("", text).strip())
                if b:
                    base_keys |= self.sense_keys(self.fold(b) or b)
                    base_keys |= gx.keys(self.base_gloss(b))
            aligned = {}
            # D (a0.8.5): the word's first sentences aligned by the model in one call, the rest by the statistics
            if self.scoring is not None:
                first = cands[:self.wm.MODEL_LINKS_PER_WORD]
                self.model_ids = {id(s) for s in first}
                self.model_prefetch(first, w)
            for s in cands:
                a = self.aligned_for(s, w)
                if a is not None:
                    aligned[s["dst"]] = a
            if (self.model is not None or self.scoring is not None) and len(aligned) < ALIGN_SAMPLE_BELOW:
                # a rare word: its wider sample is aligned too, or too few sentences are left
                # to name a translation (oltraggioso has two of its own)
                more = self.sample_pairs(w, sample)
                if self.model is None and self.scoring is not None:
                    # no statistical aligner in this pack: the model aligns the sample too
                    self.model_ids |= {id(s) for s in more}
                    self.model_prefetch(more, w)
                for s in more:
                    a = self.aligned_for(s, w)
                    if a is not None:
                        aligned[s["dst"]] = a
            self.model_ids = None
            confirmed = self.confirmed_keys(w) if self.tables is not None else frozenset()
            # RULE_WRITTEN_SENSES: the written entries' lines beside the dictionary's, for the earning only
            wlines, wids = self.written_senses(w, named)
            asked = named + wlines
            trs = ws_mod.find([s["dst"] for s in cands], gx, asked or None, self.synonyms, sample,
                              explained=self.explained(cands, w) if asked else None, base_keys=base_keys,
                              aligned=aligned or None, confirmed=confirmed or None,
                              at_word=bool(self.dict_gloss) and self.word_from != "bridged",
                              closed_lines=self.closed_lines(named), capital=self.gloss_capital,
                              unmarked=frozenset(n for n, _t in asked
                                                 if not (getattr(self, "line_marked", None) or {}).get(n)))
            if RULE_FUNCTION_NAMED and w.pos not in _PICT_FUNCTION:
                # E2: a function word of the gloss language is a meaning only where a dictionary line or a table
                # names it for the word (dict_sense): سفارش is never "non".  A word that is one itself (a pronoun,
                # a preposition: English "he" is Persian او) keeps what its sentences say
                fw = self.function_words()
                trs = [t for t in trs if t.dict_sense >= 0 or " " in t.trans or t.trans not in fw]
            if RULE_BRIDGED_NAMED_ONLY and getattr(self, "bridged", False):
                # C2 (a0.8.4): the sentences choose among the senses the tables or a dictionary name; one the
                # alignment alone gives, no form of any of them, is not added (نمی‌توانم … بدهم made دادن "posso";
                # سفارش دادن keeps "ordinato", a form of ordinare)
                named = self.cpd_named(w.key)
                if named:
                    keep = []
                    for t in trs:
                        if t.dict_sense >= 0 or self.named_form(w.key, t.trans):
                            keep.append(t)
                        else:
                            self.__dict__.setdefault("unnamed_dropped", []).append((w.key, t.trans))
                    trs = keep
            # a meaning a written entry named: the sentences' from here on (never a dictionary line), kind "written"
            wnamed = {}
            for t in trs:
                if t.dict_sense is not None and t.dict_sense >= WRITTEN_LINE:
                    wnamed[t.trans] = wids.get(t.dict_sense, "")
                    t.dict_sense, t.kind = -1, "written"
                    self.rule_counts["written entry: meaning earned"] += 1
            hits, negative = [], self.says_do_not(w)
            for s in cands:
                s["trans"], s["hit"] = ws_mod.assign(s["dst"], trs, gx, aligned.get(s["dst"]), negative=negative)
                hits.append((s["trans"], s["hit"]))
            ws_mod.shown_forms(hits, trs, gx, negative=negative)
            for t in trs:
                t.n = sum(1 for s in cands if s["trans"] == t.trans)
            if not w.multi and self.said_as_interjection(w, trs, cands):
                self.interjections.add(w.key)
                self.interjections_by_translation += 1
                self.leave_out(w, "interjection")
                continue
            if self.grammatical(w, trs, senses, [s["dst"] for s in cands]):
                self.grammar_left_out += 1
                self.leave_out(w, "grammar")
                continue
            # a translation only the sentences name that is one of the gloss language's own
            # articles and prepositions is a collocate where the dictionary names another:
            # più is "than" in "more than", and "more"
            glue = _GLUE.get(self.G.code, frozenset())
            if any(t.dict_sense >= 0 and t.n for t in trs):
                for t in trs:
                    if t.dict_sense < 0 and (t.shown or t.trans).lower() in glue and t.n:
                        for s in cands:
                            if s["trans"] == t.trans:
                                s["trans"], s["hit"] = "", ""
                        t.n = 0
            lead = None
            if leads and gloss:
                trs, lead = self.lead_with_gloss(gloss, senses, trs, cands)
            # A SENTENCE GOES TO A MEANING ONLY WHEN ITS TRANSLATION SUPPORTS IT (a0.8.1, workstream 3)
            cands = self.keep_to_meaning(w, cands, trs, senses)
            # THE SORTER'S STRICTER RULES (fixes.md 1, wordsense RULE_SORT_*): a sentence whose highlighted word
            # is not its meaning's own, or under a meaning only the sentences gave or one of the gloss
            # language's commonest words, is kept unsorted, and such a meaning is not kept
            trs = ws_mod.strict_sort(cands, trs, gx, self.gloss_verb,
                                     lambda rule: self.rule_counts.update(("sorter " + rule,)))
            if lead is not None and lead not in trs:
                lead = None
            for t in trs:
                t.n = sum(1 for s in cands if s["trans"] == t.trans)
            if ws_mod.RULE_ONE_SENTENCE and trs:
                # ONE SENTENCE IS WEAK (a0.8.5, the meanings brief C)
                trs = ws_mod.one_sentence(cands, trs, lambda s: aligned.get(s.get("dst") or ""),
                                          first=lead if lead is not None else trs[0],
                                          lost=lambda: self.rule_counts.update(("one sentence: meaning left out",)))
                for t in trs:
                    t.n = sum(1 for s in cands if s["trans"] == t.trans)
            if ws_mod.RULE_RARE_SMALL and len(trs) > 1:
                # A STRAY SMALL WORD IS NO MEANING (the function-words brief, second round): و "by", ما "me"
                n_before = len(trs)
                trs = ws_mod.rare_small(cands, trs)
                if len(trs) < n_before:
                    self.rule_counts["rare small word: meaning left out"] += n_before - len(trs)
            if not picts and not gloss and self.pict_by_en:
                # no dictionary gloss: the English list through the translation the sentences name
                picts = self.pictograms_of(w, gloss, trs)
            # SENTENCES NOBODY TRANSLATED (source 5), for a word the translated ones leave short of
            # three: read now that the word's meanings are known, since the sense rule needs them
            solos = self.prefix_free(w, self.solo_of(w, trs, named)) if (self.solo and short and not w.multi) else []
            if solos and self._cpd_first:
                kept_solos = [x for x in solos if not self.piece_here(x, w)]
                for _x in range(len(solos) - len(kept_solos)):
                    self.lost(w.key, "inside an expression")
                    self.left_to_meaning["inside an expression"] = self.left_to_meaning.get(
                        "inside an expression", 0) + 1
                solos = kept_solos
            if solos and self.is_name(w, cands + solos):
                self.leave_out(w, "name")
                continue
            cands = self.helpable(cands + solos, w.key)
            kept = self.choose(cands, w)
            if not gloss and written_unit(w):
                # a written unit's gloss is its entry's first meaning, as a dictionary's word has its dictionary's:
                # without it a card had no meaning to show, or the unit was dropped here after its pieces' words had
                # left it their sentences (piece_here).  Only now, the meanings settled: earlier it would pass for a
                # dictionary's line (dict_sense 0) and take the credit of what the entry earned
                gloss = next((x.strip() for e in self.written_of(w) for x in e["meaning"].split(";") if x.strip()), "")
            if RULE_NO_MEANING_FEW and not gloss and lead is None and len(kept) < 3 \
                    and not any(t.n for t in trs):
                # fixes.md 28: a word with no meaning to show and fewer than three sentences teaches nothing (en-fa:
                # 39,197 such words at level 6, CoVoST's rare English words, whose English definitions are no gloss)
                self.rule_counts["no meaning and fewer than three: left out"] += 1
                self.lost(w.key, "no meaning and fewer than three", len(kept) or 1)
                continue
            kept_by = {}
            for s in kept:
                kept_by[s["trans"]] = kept_by.get(s["trans"], 0) + 1
            # D: a meaning the dictionary names, shown as the dictionary writes it
            ws_mod.dictionary_spelling(trs, several=len(senses) > 1)
            places = self.line_places(w, senses)
            unit_of, split_of = self.units_of(w, trs, lead, kept_by, places, senses)
            for t in trs:
                if t.n == 0 and t is not lead:
                    # (the gloss that leads is written though no kept sentence says it: it is
                    # still the word's main translation, 4.1)
                    continue
                split = split_of.get(t.trans, 0)
                rows_trans.append((w.key, t.trans, t.shown, t.n, t.dict_sense, split))
                rows_variant += [(w.key, t.trans, v) for v in sorted(t.variants - {t.trans}) if v]
                place = places.get(t.dict_sense) if t.dict_sense >= 0 else None
                rows_meaning.append((w.key, t.trans, place[0] if place else -1, place[1] if place else -1,
                                     self.meaning_via(t, place), unit_of.get(t.trans, ""), t.kind or ""))
                if t.trans in wnamed:
                    rows_wmeaning.append((w.key, t.trans, wnamed[t.trans]))
                if confirmed and t.trans in confirmed:
                    self.table_confirmed.add((w.key, t.trans))
                if t.n >= 2:            # one stray sentence makes no synonym
                    self.trans_of.setdefault(t.trans, []).append(w.key)
                if t.n >= 2:
                    self.own_trans[w.key] = self.own_trans.get(w.key, frozenset()) | {t.trans}
            for s in kept:
                sid += 1
                lv = w.level if s["source"] in (1, 4, 5) else self.level_of_words(
                    s.get("words") or [], w)[0]
                rows_sent.append((sid, w.key, s["trans"], s["source"], s["src"], s["dst"],
                                  s["form"], s["at"], s["len"], s["hit"], lv, s["n"],
                                  s["whole"], s["ref"],
                                  json.dumps(s["origin"], ensure_ascii=False, sort_keys=True,
                                             separators=(",", ":")),
                                  json.dumps(self.others_of(s, w), ensure_ascii=False,
                                             separators=(",", ":")),
                                  json.dumps(s["help"], ensure_ascii=False, separators=(",", ":"))
                                  if s.get("help") else ""))
                if s["source"] == SOURCE_SOLO:
                    self.solo_need[sid] = {self.form_key[f] for f in s.get("hard") or ()}
                if len(s.get("span") or ()) >= 2:
                    rows_span.extend((sid, a, n) for a, n in s["span"])
                    self.spanned += 1
            written = self.gloss_kept(gloss, senses, own_tagged, back_blocked)
            if written != gloss:
                self.__dict__.setdefault("gloss_cut", {})[w.key] = written     # (help_glosses)
            rows_word.append((w.key, w.head, self.shown_pos(w, gloss, gloss_at), w.rank, w.level, w.multi, written, len(kept)))
            pmeant = {}
            if RULE_PICT_BY_MEANING and picts:
                pmeant = self.pict_meanings(w, picts, trs, lead, unit_of, places, written, senses)
                # the pictures of a meaning taught first, then of another translation, then the rest (the pack keeps
                # PICT_KEEP of them)
                picts = sorted(picts, key=lambda p: (-(pmeant.get(p, ("", 0))[1] >= PICT_TAUGHT),
                                                     -(pmeant.get(p, ("", 0))[1] == PICT_OTHER), p))
            rows_entry.extend(self.entry_rows(w))
            rows_wentry.extend(self.written_rows(w))
            if written_unit(w):
                # a unit the written database brought, by its kind (RULE_WRITTEN_UNITS)
                u = self.has["written"].setdefault("units", {})
                k = self.written_units_of.get(w.key) or self.written_units_of.get(self.fold_head(w.head)) or "word"
                u[k] = u.get(k, 0) + 1
            if RULE_REGISTER_TAGS:
                tags, every = self.register_of(self.dict, w.head)
                if tags:
                    rows_register.append((w.key, "", tags, every, self.blocked_share(self.dict, w.head), -1))
                gdb = self.gloss_db()
                for t in trs:
                    if t.n == 0 and t is not lead:
                        continue
                    # (a dictionary's spelling keeps its bracket: "number (of people)" is the word "number")
                    written = " ".join(_PAREN_RE.sub(" ", t.shown or "").split()) or t.trans
                    tags, every = self.register_of(gdb, written) if gdb is not None else ("", 0)
                    share = self.blocked_share(gdb, written) if tags else 0.0
                    ds = t.dict_sense if t.dict_sense is not None else -1
                    line = own_tagged.get(ds) if ds >= 0 else None
                    # the row's own sense: 1 tagged, 0 read and not tagged, -1 not known (wordgen RULE_TRANS_OWN_SENSE)
                    own = -1 if ds < 0 or not RULE_GLOSS_ITEM_TAGS else 1 if line else 0 if ds in own_read else -1
                    if RULE_GLOSS_ITEM_TAGS and ds == BACKWARD_LINE:
                        line = next((v for h, v in back_blocked.items()
                                     if h.strip().lower() == (t.shown or t.trans or "").strip().lower()), None)
                        own = 1 if line else 0
                    if line:
                        # A ROW FROM A TAGGED LINE OF ITS OWN DICTIONARY (RULE_GLOSS_ITEM_TAGS): hidden by trans_ok
                        tags = ",".join(sorted(_tagset(tags) | line))
                        every, share = 1, 1.0
                        self.rule_counts["translation from a tagged line: hidden"] += 1
                    if tags:
                        rows_register.append((w.key, t.trans, tags, every, share, own))
            if (self.tr_senses or self.bridged) and gloss:
                self.table_glossed.add(w.key)
            if gloss and senses and senses[0][0] == BACKWARD_LINE:
                self.backward_glossed += 1
            # (its key is a form of it only where the form is its own: Arabic أعرف is عرف's, and the
            # "knowing better" left with another form is not found by it)
            own = {w.key} if self.form_key.get(w.key, w.key) == w.key else set()
            for f in sorted(w.forms | own):
                rows_form.append((f, w.key))
            for s in kept:
                if s["source"] in source_name:
                    used[source_name[s["source"]]] += 1
            solo_words += any(s["source"] == SOURCE_SOLO for s in kept)
            seen = set()
            for topic, source in self.topics_of(w, gloss, picts):
                rows_topic.append((w.key, topic, source))
                seen.add(source if source in topics_by else "shelf")
            for k in seen:
                topics_by[k] += 1
            names = len(picts)
            for pid in picts[:PICT_KEEP]:
                sp, fi, fr = (getattr(self, "pict_facts", None) or {}).get(pid, (0, 0, 0))
                meant, agree = pmeant.get(pid, ("", -1))
                rows_pict.append((w.key, pid, names, self.flags_of(pid), sp, fi, fr, meant, agree))
        self.flush(rows_word, rows_form, rows_trans, rows_sent, rows_topic, rows_pict, rows_span)
        if rows_register:
            self.out.executemany("INSERT INTO register VALUES (?,?,?,?,?,?)", rows_register)
        if rows_variant:
            self.out.executemany("INSERT INTO variant VALUES (?,?,?)", rows_variant)
        if rows_meaning:
            self.out.executemany("INSERT INTO meaning VALUES (?,?,?,?,?,?,?)", rows_meaning)
        if rows_entry:
            self.out.executemany("INSERT INTO dentry VALUES (?,?,?,?,?,?,?,?,?,?)", rows_entry)
        if self.dsound:
            self.out.executemany("INSERT INTO dsound VALUES (?,?,?)", self.dsound)
        if rows_wentry:
            self.out.executemany("INSERT INTO wentry VALUES (?,?,?,?,?,?,?,?,?)", rows_wentry)
        if rows_wmeaning:
            self.out.executemany("INSERT INTO wmeaning VALUES (?,?,?)", rows_wmeaning)
        self.has["used"], self.has["topics_by"] = used, topics_by
        self.has["solo_words"] = solo_words
        at(1.0)

    def expr_keys_of(self, ek):
        """The gloss keys an expression's dictionary senses name (function words off)."""
        self.expression_list()
        ids = self._expr_ids.get(ek)
        return self.entry_keys(ids) if ids else frozenset()

    def keep_to_meaning(self, w, cands, trs, senses=()):
        """The candidates a word keeps once each translated sentence's own translation has been read
        (a0.8.1, workstream 3).  Read sentence by sentence, never settled for the spelling:

        - A FORM THAT IS ANOTHER WORD'S TOO.  Persian باشه is "OK" on its own page and the spoken form of
          باشد (بودن's subjunctive) in a form row; its spelling made every sentence of the verb a sentence of
          "OK" ("کرده باشه", "may have done"), and the study page, reading a word of one translation, said "OK"
          of them all.  A sentence whose translation names none of the word's meanings, while its form is also
          another headword's (`form_other`), is left out for the word: nothing in it says it is this word.
          It is not given to the other word either: the forms are not grouped (decided 2026-12-04).
        - A FORM ONLY THE SPOKEN PASS READS AS THE WORD (a0.8.8, RULE_SPOKEN_NAMED).  No page of the dictionary
          says the form is this word's, so the same is asked of each of its sentences (spoken_guess: never of the
          word itself in another keyboard's letters).
        - A HELPER OF ANOTHER VERB.  A sentence whose only reading was a gloss-language helper ("I AM going",
          "they ARE separated": wordsense.helper_keys) teaches no meaning of the word, and is left out; so is a
          sentence of an English word (a pack of English learned) that stands there as a helper itself.
        - INSIDE AN EXPRESSION.  دوست in "تو را دوست دارم" ("I love you") stands in دوست داشتن, شد in "در باز شد"
          ("the door opened") in باز شدن: the sentence is the expression's, and a piece keeps it only where the
          translation names a meaning of the piece's own that the expression does not have.  Persian's
          light verbs stand in such compounds in most of their sentences, and taught there they were "be"
          and "do" in sentences that said "opened" and "lives".
        - AN EXPRESSION FOUND BY ITS PIECES (BY_KEYS, or apart) is kept only where the translation names it:
          "دوست من کتاب دارد" ("my friend has a book") holds دوست and a form of داشتن, and is no "like"."""
        gx = self.gx
        mine = {t.trans for t in trs} | getattr(self, "aux_here", set())
        # every word of the word's own dictionary lines, function words too: essere's "to be" is named by
        # "I am very tired" though "be" is too common to be a translation of its own
        said_own = set()
        for _line, text in senses or ():
            said_own |= gx.keys(_PAREN_RE.sub(" ", text))
        said_own -= gx.noise()
        out = []
        for s in cands:
            dst = s.get("dst") or ""
            why = None
            apart = isinstance(s.get("form_f"), tuple) or s.get("first") == BY_KEYS
            if self.piece_here(s, w):
                # D3 (a0.8.4): the sentence is the compound's; the piece's card takes another
                why = "inside an expression"
            elif not dst:
                pass                    # a sentence nobody translated: its own rules (solo_of)
            elif apart:
                if not s["trans"]:
                    why = "expression not in the translation"
            elif not s["trans"] and mine & self.ws.helper_keys(dst, gx):
                why = "a helper of another verb"
            elif self.L.code == "en" and self.en_helper_here(s):
                why = "a helper of another verb"
            elif not s["trans"] and s.get("form_f") in self.form_also and not (
                    said_own & (gx.keys(dst) - self.ws.helper_keys(dst, gx))):
                why = "another word's form"
            elif RULE_SPOKEN_NAMED and not s["trans"] and (mine or said_own) \
                    and self.spoken_guess(s.get("form_f"), w) and not (
                        said_own & (gx.keys(dst) - self.ws.helper_keys(dst, gx))):
                why = "a spoken reading its translation does not name"
            elif self.dict is not None and self.L.spaced and not w.multi:
                for ek, _idx in self.in_expressions(s["src"], w):
                    # the expression's sentence, unless the translation names a meaning of the word's own
                    # that the expression does not have ("my friend has a book": دوست is "friend" there)
                    if not s["trans"] or s["trans"] in self.expr_keys_of(ek):
                        why = "inside an expression"
                        break
            if why:
                self.lost(w.key, why)
                self.left_to_meaning[why] = self.left_to_meaning.get(why, 0) + 1
                continue
            out.append(s)
        return out

    def leave_out(self, w, why):
        """A word of the sentences that is no word of the pack, on purpose: each of its forms, for `leftout`."""
        for f in w.forms | {w.key}:
            self.left_why[f] = why

    def left_out_rows(self):
        """`leftout`, once the pack's own forms are known: [(form, why)] in the forms' order."""
        mine = {f for (f,) in self.out.execute("SELECT form FROM form")}
        rows = {f: "name" for f in self.names}
        rows.update(self.left_why)
        return sorted((f, why) for f, why in rows.items() if f not in mine and f in self.df)

    def flush(self, *lists):
        o = self.out
        for sql, rows in zip(
                ("INSERT OR IGNORE INTO word VALUES (?,?,?,?,?,?,?,?)",
                 "INSERT INTO form VALUES (?,?)",
                 "INSERT INTO trans VALUES (?,?,?,?,?,?)",
                 "INSERT INTO sent VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 "INSERT INTO topic VALUES (?,?,?)",
                 "INSERT INTO pict VALUES (?,?,?,?,?,?,?,?,?)",
                 "INSERT INTO span VALUES (?,?,?)"), lists):
            if rows:
                o.executemany(sql, rows)
                del rows[:]

    def choose(self, cands, w, enough=None):
        """The best few: trusted sources first, then the score; no two near-duplicates
        (NEAR_DUP of their words shared); at most KEEP_PER_SENSE a translation and
        KEEP_UNSORTED unsorted; a 4- or 5-word sentence only while the word has fewer
        than three of 6 to 15.  Pivoted pairs (source 4) come after every other sentence but those
        with a second harder word (`fallback`),
        the others' short ones too: they are read for a word those leave short of three.
        `enough`: stop once that many sure ones are kept (short_of_three's dry run)."""
        if RULE_BLOCK_LIST and self.blocked:
            keep = [s for s in cands if blocked_key(s["src"]) not in self.blocked]
            if len(keep) < len(cands):
                self.rule_counts["blocked (lib/words-blocked.json)"] += len(cands) - len(keep)
                self.lost(w.key, "blocked", len(cands) - len(keep))
                cands = keep
        if RULE_OWN_APART and any(s["source"] == SOURCE_CHUNK for s in cands):
            # YOUR OWN BOOKS FIRST (a0.8.5): the collections' sentences chosen as if the word had no chunk, then its
            # chunks, up to OWN_KEEP, in places of their own
            others = [s for s in cands if s["source"] != SOURCE_CHUNK]
            kept = self.choose(others, w, enough)
            if enough:
                return kept                   # (short_of_three's dry run: a chunk is not one of the word's three)
            return self.choose_own([s for s in cands if s["source"] == SOURCE_CHUNK], w, kept) + kept
        for s in cands:
            if not s.get("low"):
                s["low"] = self.too_hard(s, w)
        # C (a0.8.5): the band first (0 for every sentence without the sentence model), then the group
        if self.scoring is not None:
            for s in cands:
                s.setdefault("band", self.wm.BAND_MIDDLE)
        cands = sorted(cands, key=lambda s: (s["source"], s.get("band", 0), s.get("grp", 0), s["score"], s["ref"]))
        kept, dups, srcs, per, bags = [], set(), set(), {}, []
        mn = self.lens["min"]
        # A SENTENCE A RULE RANKED LAST (`low`: the a0.8.3 fixes' rank before removal) only after all the rest, and
        # only while the word has fewer than three
        low = [s for s in cands if s.get("low")]
        cands = [s for s in cands if not s.get("low")]
        fall = [s for s in cands if self.fallback(s)]
        rest = [s for s in cands if not self.fallback(s)]
        # each group of a source after the one before it (6.8): a later group's sentence, long or short, only
        # takes a place the earlier ones left open
        # (C, a0.8.5: a band of every collection before the next band; the group inside a band)
        def bg(s):
            return (s.get("band", 0), s.get("grp", 0))
        groups = [[s for s in rest if s["source"] not in (4, 5) and bg(s) == g]
                  for g in sorted({bg(s) for s in rest if s["source"] not in (4, 5)})]
        groups += [[s for s in rest if s["source"] == 4 and bg(s) == g]
                   for g in sorted({bg(s) for s in rest if s["source"] == 4})]
        # sentences with no translation (source 5) after everything translated, the second harder word's too
        solos = [s for s in rest if s["source"] == SOURCE_SOLO]

        def near(bag):
            return any(len(bag & b) >= NEAR_DUP * len(bag | b) for b in bags)

        def take(s):
            # (a sentence the sorter's stricter rules left unsorted counts under the meaning it had: kept as before,
            # showing none -- fixes.md 1)
            pk = s["trans"] or ("\x00" + s["was"] if s.get("was") else "")
            cap = KEEP_PER_SENSE if pk else KEEP_UNSORTED
            if any(k is s for k in kept):
                return False                  # (a chunk taken first, met again in its group)
            if s["dup"] in dups or s["src"] in srcs:
                self.lost(w.key, "same sentence again")
                return False
            if per.get(pk, 0) >= cap:
                self.lost(w.key, "cap per translation")
                return False
            if not self.place(s, w):          # (it reads a direct pair's words as well)
                self.lost(w.key, "not placed")
                return False
            if RULE_NAME_PER_SENTENCE and self.name_here(s, w):
                self.lost(w.key, "a name in this sentence")
                return False
            bag = frozenset(s.get("words") or ())
            if bag and near(bag):
                self.lost(w.key, "near-duplicate")
                return False
            bags.append(bag)
            dups.add(s["dup"])
            srcs.add(s["src"])
            per[pk] = per.get(pk, 0) + 1
            kept.append(s)
            return True

        # A BOOK'S OR A VIDEO'S OWN SENTENCE FIRST (a0.8.1, workstream 10.2): a chunk of the shelf that holds the word
        # is what the person is reading or watching, and a book's topic asks its words with it.  Ranked by source
        # (chunks are 3), it came after every Tatoeba pair and lost its place to them in a word Tatoeba fills; now
        # the best chunk of each book or video takes its place first (a long one before a short one), then the rest
        # as before.  The caps hold: it is one of the word's places, not one more
        firsts = {}
        for s in rest:
            if s["source"] == 3:
                firsts.setdefault(s["ref"].rsplit(":", 1)[0], []).append(s)
        for item in sorted(firsts):
            for s in sorted(firsts[item], key=lambda s: s["n"] < mn):
                if take(s):
                    break
        if enough and sum(1 for k in kept if self.sure(k)) >= enough:
            return kept
        for group in groups:
            for s in group:
                if s["n"] >= mn:
                    take(s)
                    if enough and sum(1 for k in kept if self.sure(k)) >= enough:
                        return kept
            for s in group:
                if s["n"] < mn:
                    if sum(1 for k in kept if self.sure(k)) >= 3:
                        break
                    take(s)
        # last, a sentence with a second harder word, for a word every other sentence leaves short
        # of three (HELP_FALLBACK), the long ones first
        for s in sorted(fall, key=lambda s: s["n"] < mn):
            if sum(1 for k in kept if self.sure(k)) >= 3:
                break
            take(s)
        # and only then the sentences nobody translated, read for a word those leave short of three: as a
        # group of their own, their short ones only while the word is still short
        for s in solos:
            if s["n"] >= mn:
                take(s)
        for s in solos:
            if s["n"] < mn:
                if sum(1 for k in kept if self.sure(k)) >= 3:
                    break
                take(s)
        # last of all, what a rule refused, for a word everything else leaves short of three (or with none)
        for s in sorted(low, key=lambda s: s["n"] < mn):
            if sum(1 for k in kept if self.sure(k)) >= 3:
                self.lost(w.key, "ranked last: " + s["low"])
            elif take(s):
                self.rule_counts["kept though ranked last: " + s["low"]] += 1
        return kept

    def too_hard(self, s, w):
        """Why a sentence is ranked last for its word's level (fixes.md 9 level1-length), or "": at level 1 one of more
        than level1_max() different words (RULE_LEVEL1_LENGTH); a dictionary example with more words harder than
        its word's band than a sentence may hold glossed (RULE_EXAMPLE_LEVEL: held to its word's level, as every
        other sentence is).  A book's or a video's own chunk is the learner's text, and is not judged."""
        if s.get("source") == 3 or w is None:              # no word: choose() asked of sentences alone
            return ""
        if RULE_LEVEL1_LENGTH and w.level == 1 and (s.get("n") or 0) > self.level1_max():
            return "level1-length"
        if RULE_EXAMPLE_LEVEL and s.get("source") == SOURCE_EXAMPLE and s.get("words"):
            harder = [f for f in dict.fromkeys(s["words"])
                      if f not in w.forms and self.flevel.get(f, LEVELS) > w.level]
            if len(harder) > HELP_WORDS:
                return "example-level"
        return ""

    @staticmethod
    def fallback(s):
        """A direct pair kept for a commoner band with more harder words than HELP_WORDS (1.4)."""
        return (len(s.get("hard") or ()) > HELP_WORDS and not s.get("hard_optional")
                and s.get("source") != SOURCE_SOLO)

    def sure(self, s):
        """A sentence that counts towards a word's three: a harder word whose meaning is still a
        guess (True: three sentences, no gloss yet) may lose its sentence at the end (help_glosses)."""
        return all(isinstance(self.early_meaning(self.form_key[f]), str) for f in s.get("hard") or ())

    def pictograms_of(self, w, gloss, trs=()):
        """The word's pictograms: its own language's list by the word's forms, else the English list
        by the head of its English gloss ("to go": go; "house, home": house).  The gloss is the
        pack's when the gloss language is English, else the dictionary's first meaning (English
        whatever the gloss); a word with no dictionary gloss goes through its commonest English
        translation from the sentences, when the gloss language is English."""
        pos = (w.pos or "").lower()
        # what the pack's pict row says of each pictogram found (spelled, fits, first: fixes.md 6, wordgen's order R)
        self.pict_facts = facts = {}

        self.pict_types = ptypes = {}

        def note(pid, types, form, loc, written):
            ptypes.setdefault(pid, set()).update(types or ())
            row = facts.setdefault(pid, [0, 0, 0])
            if _exact_form(written) in self.pict_exact.get(loc, {}).get(pid, ()):
                row[0] = 1                    # the keyword met is the word as written
            want = _PICT_TYPES.get(pos)
            if want and {t for t in types if t} & want:
                row[1] = 1                    # its ARASAAC type fits the word's part of speech
            if self.pict_first.get(loc, {}).get(pid) == self.afold(form):
                row[2] = 1                    # the word is the pictogram's first keyword
        if RULE_PICT_FUNCTION_WORDS and pos in _PICT_FUNCTION:
            return []           # fixes.md 6 I: a word that names no thing gets no picture of a thing
        got = set()
        if self.pict_by:
            # the own list: by the forms (fixes.md 6 G: as written, not folded, but in Chinese), with the part of
            # speech's types (F) and not by a keyword of types 5 and 6 only (J)
            want_own = _PICT_TYPES.get(pos) if RULE_PICT_OWN_POS else None
            exact = RULE_PICT_AS_WRITTEN and self.L.code not in _CHARACTER_WORDS
            for f in {w.key} | {self.fold(w.head)} | self.spelled_forms(w):
                for pid, keys in self.pict_by.get(self.afold(f), {}).items():
                    if exact:
                        keys = {(t, k) for t, k in keys if k == _exact_form(f)}
                    ts = {t for t, _k in keys}
                    if not keys or not _pict_types_fit(pos, ts, want_own):
                        continue
                    got.add(pid)
                    note(pid, ts, f, self.L.code, w.head or w.key)
        if got or not self.pict_by_en:
            return sorted(got)
        if self.G.code != "en":
            gloss = ""
        if not gloss and self.dict:
            # glossed in another language the word has no English gloss of its own, but the
            # dictionary's meanings are English whatever the gloss (as WordNet's topics take them)
            gloss = self.first_gloss(self.senses_of(w))
        if not gloss and self.G.code == "en":
            best = max((t for t in trs if t.n), key=lambda t: t.n, default=None)
            gloss = (best.shown or best.trans) if best else ""
        if not gloss:
            return []
        if RULE_PICT_EN_PLAIN_NOUN and (pos not in ("noun", "name") or re.search(r"[;,(:]", gloss)):
            # fixes.md 6 E: through English only a noun whose gloss is one plain sense (در حال "in the middle of,
            # in the process of" took the picture of a middle)
            return []
        # the head of the gloss: up to its first comma, semicolon, colon or bracket ("water: one of
        # the five classical elements", "a box: a container with a lid")
        head = re.split(r"[;,:(]", gloss)[0].strip()
        head = re.sub(r"^(to|a|an|the)\s+", "", head, flags=re.I)
        if head.lower() in ("be", "have", "do", "get"):
            return []               # "To be: the copula" is no picture of being
        found = self.pict_by_en.get(self.afold(head), {})
        # AN ENGLISH WORD NAMES MORE THAN THE TARGET WORD MEANT: the noun air is no picture of
        # "to aerate", nor a mark (a grade) one of "to draw".  ARASAAC types each keyword (2 a noun,
        # 3 a verb, 4 a describing word), so a word whose part of speech the dictionary gives keeps
        # the pictograms of the types that fit it (_PICT_TYPES) only, and none where there is none
        if pos == "character" and self.L.code in _CHARACTER_WORDS:
            # a Chinese character is a word ("說": to say); Wiktionary files it under "character"
            pos = "verb" if re.match(r"to\s", gloss, re.I) else "noun"
        if pos in ("prefix", "suffix", "character", "symbol"):
            return []
        want = _PICT_TYPES.get(pos)
        # A VERB'S PICTURE IS ONE ARASAAC FILES AS A VERB (7.1 of the improvements brief): an untyped
        # keyword passes for the other parts of speech, not for a verb.  Read by hand on 2026-12-04: of
        # the first 100 Hindi verbs' pictures through English, all typed a verb, 89 were right; the
        # wrong ones share a picture with another sense (take: eating, try: a court, lie: lying down).
        # Keeping only verbs whose gloss is one word would have taken away 7 of the 11 wrong and 57 of
        # the 89 right, so it was not done
        loose = pos != "verb"
        got = {pid for pid, ts in found.items() if (not want or (loose and None in ts) or ts & want)
               and not (RULE_PICT_TYPE56 and {t for t in ts if t} and {t for t in ts if t} <= {5, 6})}
        if got:
            self.pict_en_keys.add(w.key)
            for pid in got:
                note(pid, found.get(pid) or set(), head, "en", head)
        return sorted(got)

    def _pict_words(self, loc):
        """{pictogram: [its keywords and plurals, as written]} of an installed ARASAAC list, {} where it is not here."""
        cache = self.__dict__.setdefault("_pict_words_of", {})
        if loc not in cache:
            out = {}
            try:
                import getarasaac as ga                       # noqa: E402
                for pid, entries in (ga.words(loc) or {}).items():
                    out[int(pid)] = [x for e in entries if isinstance(e, dict) for x in (e.get("k"), e.get("p")) if x]
            except Exception:                                 # noqa: BLE001 -- no list: nothing to compare with
                out = {}
            cache[loc] = out
        return cache[loc]

    def _pict_syn(self):
        """English synonyms by stem (the file lib/getsyn.py makes, already on the computer: nothing is fetched)."""
        if not hasattr(self, "_pict_synonyms"):
            self._pict_synonyms = self.synonyms if self.G.code == "en" and self.synonyms else {}
            if not self._pict_synonyms:
                try:
                    import getsyn                             # noqa: E402
                    with builtins.open(os.path.join(getsyn.MT_DIR, "synonyms.en.json"), encoding="utf-8") as fh:
                        self._pict_synonyms = getsyn.keyed_now(json.load(fh))
                except Exception:                             # noqa: BLE001
                    self._pict_synonyms = {}
        return self._pict_synonyms

    def pict_agree(self, keywords, meanings, code):
        """How a pictogram's keywords name one of the meanings (both as written, in the language `code`): PICT_TAUGHT
        as written (folded, articles and "to" off, an English plural's ending), PICT_LONGER where a word of the one is
        the whole other ("piece of" and "piece", "of" and the like aside), PICT_SYNONYM where the two are one word and
        English's synonyms (or its stem) tie them, else PICT_NONE."""
        ks = set().union(*(_pict_items(k, code) for k in keywords)) if keywords else set()
        ms = set().union(*(_pict_items(m, code) for m in meanings)) if meanings else set()
        if not ks or not ms:
            return PICT_NONE
        if ks & ms:
            return PICT_TAUGHT
        lk = [x for x in (_pict_light(k) for k in ks) if x]
        lm = [x for x in (_pict_light(m) for m in ms) if x]
        if any(a <= b or b <= a for a in lk for b in lm):
            return PICT_LONGER
        if code == "en":
            syn = self._pict_syn()
            try:
                import getsyn                                 # noqa: E402
                stem = getsyn.stem
            except Exception:                                 # noqa: BLE001
                return PICT_NONE
            one_k = {stem(k) for k in ks if " " not in k}
            for m in ms:
                if " " in m:
                    continue
                sm = stem(m)
                if sm in one_k or one_k & set(syn.get(sm) or ()):
                    return PICT_SYNONYM
        return PICT_NONE

    def pict_meanings(self, w, picts, trs, lead, unit_of, places, gloss, senses=()):
        """{pictogram: (meant, agree)}: which of the word's meanings each pictogram pictures (RULE_PICT_BY_MEANING).

        THE MEANINGS A UNIT TEACHES.  The word's own unit: the gloss's items and the translations of its unit that come
        from the same dictionary entry as the gloss (دور "far" and "distant"; پر's "feather" is another entry's: another
        translation, shown on the word's page under it, never on a card).  A unit of its own (the meanings brief E): its
        translations.  Each unit's part of speech is its entry's: a unit of an adverb, a preposition... takes no
        picture (I), and a picture's type must fit it (F).

        THE COMPARISON.  The pictogram's keywords in the gloss language, where that list is installed, with the
        meanings as the pack shows them; for a gloss language that is not English, English's keywords with the
        dictionary's English lines the meanings come from too.  The best of the units wins, a meaning written alike
        before a longer one or a synonym."""
        G, L = self.G.code, self.L.code
        written = [t for t in trs if t.n or t is lead]
        kw_g = self._pict_words(G)
        # (an English word glossed in a language whose list is not here: English's keywords with its own dictionary's
        # lines, the only meanings in English it has; wordjobs fetches the learned language's list and English's)
        kw_en = self._pict_words("en") if G != "en" and (L != "en" or not kw_g) else {}

        # A PAIR WITHOUT ENGLISH (fa-it, built through English's tables: the meanings brief's "bridged" lines) has no
        # line of its own dictionary: each meaning's English is the table's English headword and the sense it stands
        # under (word_heads, word_origin), its entry that headword's, its part of speech that entry's
        bridged = getattr(self, "word_from", "") == "bridged"
        b_heads, b_origin = getattr(self, "word_heads", None) or {}, getattr(self, "word_origin", None) or {}
        b_pos = getattr(self, "word_pos", None) or {}

        def b_line(ds):
            return " | ".join(x for x in (b_heads.get(ds), b_origin.get(ds)) if x)

        def entry_of(t):
            ds = t.dict_sense if t.dict_sense is not None else -1
            if bridged:
                return ("bridged", b_heads.get(ds), b_pos.get(ds)) if ds >= 0 and b_heads.get(ds) else None
            pl = places.get(ds) if ds >= 0 else None
            return pl[0] if pl else None

        def line_of(t):
            ds = t.dict_sense if t.dict_sense is not None else -1
            if bridged:
                return b_line(ds) if ds >= 0 else ""
            pl = places.get(ds) if ds >= 0 else None
            return pl[2] if pl else ""

        gitems = _pict_items(gloss, G) if gloss else set()
        own = [t for t in written if not unit_of.get(t.trans)]
        g_entry, g_line = None, ""
        for t in own:
            if gitems and _pict_items(t.shown or t.trans, G) & gitems and entry_of(t) is not None:
                g_entry, g_line = entry_of(t), line_of(t)
                break
        if g_entry is None and gitems:
            first = re.split(r"[;,]", _PAREN_RE.sub(" ", gloss))[0]
            if bridged:
                for ln, text in senses or ():
                    if _pict_items(first, G) & _pict_items(text, G) and b_heads.get(ln):
                        g_entry, g_line = ("bridged", b_heads.get(ln), b_pos.get(ln)), b_line(ln)
                        break
            for _ln, (eid, _i, text) in sorted(places.items()):
                if g_entry is not None:
                    break
                if _pict_items(first, G) & _pict_items(text, G):
                    g_entry, g_line = eid, text
                    break
        units = []                  # (unit, entry, [taught translations], extra meanings, extra English lines)
        # (a word whose every meaning is a unit of its own has no own unit: its gloss is its leading unit's)
        if own or (gloss and not unit_of):
            if not gloss:
                head = lead if lead in own else own[0]
                g_entry, g_line = entry_of(head), line_of(head)
            taught = [t for t in own if (g_entry is not None and entry_of(t) == g_entry)
                      or (gitems and _pict_items(t.shown or t.trans, G) & gitems)
                      or (not gloss and t is (lead if lead in own else own[0]))]
            units.append(("", g_entry, taught, [gloss] if gloss else [], [g_line] if g_line else []))
        leads = []
        for t in written:
            u = unit_of.get(t.trans)
            if u and u not in leads:
                leads.append(u)
        by = {t.trans: t for t in written}
        for u in leads:
            members = [t for t in written if unit_of.get(t.trans) == u]
            head = by.get(u) or (members[0] if members else None)
            units.append((u, entry_of(head) if head else None, members, [], []))
        taught_keys = {t.trans for _u, _e, ts, _g, _l in units for t in ts}
        others = [t for t in written if t.trans not in taught_keys]
        ptypes = getattr(self, "pict_types", None) or {}
        ents = getattr(self, "entries", None) or {}
        out = {}
        for pid in picts:
            best = None
            for order, (u, eid, ts, extra, lines) in enumerate(units):
                pos = ((eid[2] or w.pos or "") if isinstance(eid, tuple)
                       else ents[eid][1] if eid is not None and eid in ents else w.pos or "").lower()
                if RULE_PICT_FUNCTION_WORDS and pos in _PICT_FUNCTION:
                    continue
                if RULE_PICT_OWN_POS and not _pict_types_fit(pos, ptypes.get(pid, set()), _PICT_TYPES.get(pos)):
                    continue
                for t in ts + [None]:
                    shown = [t.shown or t.trans] if t is not None else extra
                    eng = [line_of(t)] if t is not None and line_of(t) else lines
                    a = self.pict_agree(kw_g.get(pid), shown, G)
                    if kw_en and a == PICT_NONE:
                        a = self.pict_agree(kw_en.get(pid), eng, "en")
                    if a == PICT_NONE:
                        continue
                    meant = t.trans if t is not None else next(
                        (x.trans for x in ts if _pict_items(x.shown or x.trans, G) & gitems), u)
                    rank = (a, order)
                    if best is None or rank < best[0]:
                        best = (rank, meant, a)
            if best is not None:
                out[pid] = (best[1], best[2])
                continue
            for t in others:
                if self.pict_agree(kw_g.get(pid), [t.shown or t.trans], G) == PICT_TAUGHT or (
                        kw_en and line_of(t) and self.pict_agree(kw_en.get(pid), [line_of(t)], "en") == PICT_TAUGHT):
                    out[pid] = (t.trans, PICT_OTHER)
                    break
            else:
                out[pid] = ("", PICT_NONE)
        return out

    def spelled_forms(self, w):
        """The word's other spellings its dictionary files as the word itself (lookup's `spelled`
        notes): ARASAAC's Chinese list is Simplified, Tatoeba's Chinese mostly Traditional, and
        説 / 说 are the entry 說's."""
        notes = self._spelled_notes()
        if not notes or not w.entries or self.dict is None:
            return set()
        ids = ",".join("?" * len(w.entries))
        try:
            return {self.fold(f) for (f,) in self.dict.execute(
                "SELECT form FROM form WHERE entry_id IN (%s) AND note IN (%s)" % (ids, ",".join("?" * len(notes))),
                list(w.entries) + list(notes)) if f}
        except sqlite3.Error:
            return set()

    def _spelled_notes(self):
        if not hasattr(self, "_spelled"):
            self._spelled = ()
            try:
                with builtins.open(os.path.join(HERE, "lang", "%s.lookup.json" % self.L.code),
                                   encoding="utf-8") as fh:
                    self._spelled = tuple(json.load(fh).get("spelled") or ())
            except (OSError, ValueError):
                pass
        return self._spelled

    def flags_of(self, pid):
        f = self.pfacts.get(pid) or self.pfacts.get(str(pid)) or {}
        if not isinstance(f, dict):
            return 0
        bits = int(f.get("f") or 0)
        if RULE_PICT_CATEGORY_FLAGS:
            # fixes.md 29: ARASAAC's categories join its own flags (4714, "attack with a stick", is filed under
            # "gender violence" without the violence flag): the generator never shows either (wordgen.SENSITIVE)
            for c in f.get("c") or ():
                bits |= _CATEGORY_FLAGS.get(c, 0)
        return bits

    def topics_of(self, w, gloss, picts):
        out = set()
        if self.dict and self.has.get("topics") and w.entries:
            try:
                for (t,) in self.dict.execute(
                        "SELECT DISTINCT topic FROM topic WHERE entry_id IN (%s)"
                        % ",".join("?" * len(w.entries)), w.entries):
                    if t:
                        out.add((t, "wiktionary"))
            except sqlite3.Error:
                pass
        for pid in picts[:PICT_KEEP]:
            f = self.pfacts.get(pid) or self.pfacts.get(str(pid)) or {}
            for cat in (f.get("c") or ()) if isinstance(f, dict) else ():
                out.add((cat, "arasaac"))
        if self.lexnames and self.dict:
            if self.L.code == "en":
                # AN ENGLISH WORD IS ITS OWN WORDNET LEMMA.  Its "gloss" is the dictionary's definition,
                # in English too: "to move swiftly" named the topic of "swiftly", and "to make a loud
                # noise like a dog" (bark) that of "dog" (a0.8.0 review, point 9)
                names = self.lexnames.get(w.head.lower()) or self.lexnames.get(w.key) or []
            else:
                g = gloss
                if not g:
                    senses = self.senses_of(w)
                    g = self.first_gloss(senses)
                head = re.split(r"[;,]", g)[0].strip().lower()
                verb = head.startswith("to ")
                head = re.sub(r"^(to|a|an|the)\s+", "", head)
                parts = head.split()
                # the gloss's own head word: a verb's comes first ("to move swiftly": move), a
                # noun's last ("a small dog": dog)
                names = self.lexnames.get(head) or (
                    self.lexnames.get(parts[0] if verb else parts[-1]) if parts else None) or []
            # the class of the word's own part of speech where the dictionary gives one: WordNet
            # files bark the noun under plant and bark the verb under communication
            pos = _LEXNAME_POS.get((w.pos or "").lower())
            names = [ln for ln in names if pos and ln.startswith(pos + ".")] or names
            for ln in names[:1]:
                if ln not in _GENERIC_LEXNAMES:
                    out.add((ln[5:] if ln.startswith("noun.") else ln, "wordnet"))
        for topic, ws in self.shelf.items():
            if w.forms & ws or (w.multi and all(p in ws for p in w.key.split())):
                out.add((topic, topic))
        return sorted(out)

    def alternatives(self):
        """`alt`: EVERY TARGET-LANGUAGE SENTENCE THE CORPUS LINKS TO THE GLOSS SENTENCE of a whole sentence
        the pack keeps -- the human translations the full sentence (form 4) accepts.  A pack can be fetched
        by a device that has no corpus, so they are gathered here and not at study time.

        One read of `pair` in row order (its `dst` has no index, and a lookup per sentence would read the
        whole table each time): a dst is kept when a kept whole sentence has it, its srcs deduplicated as
        written and capped at ALT_MAX.  A dst whose only src is the kept sentence itself adds nothing and
        is not written.  Pivoted pairs are never alternatives (form 4 never uses a pivot)."""
        o = self.out
        own = {}
        for dst, src in o.execute("SELECT dst, src FROM sent WHERE whole = 1 AND source != 4 AND dst != ''"):
            own.setdefault(dst, set()).add(src)
        got = {}
        if own:
            for src, dst in self.c.execute("SELECT src, dst FROM pair"):
                if dst in own:
                    lst = got.setdefault(dst, [])
                    if len(lst) < ALT_MAX and src not in lst:
                        lst.append(src)
        rows = [(dst, src) for dst, lst in got.items() if set(lst) - own[dst] or len(lst) > 1 for src in lst]
        o.executemany("INSERT INTO alt VALUES (?,?)", rows)
        self.has["alternatives"] = len(rows)

    def core_check(self):
        """THE BASIC CONCEPTS LEVELS 1-2 HAVE NO WORD FOR (owner, C8 of 2026-12-03): each concept of
        lib/lang/en.concepts.json (the Swadesh list, 207 meanings every language has a word for) is
        looked for among the words of levels 1 and 2, by their translations and glosses (a pack
        glossed in English) or by the words themselves (an English pack).  A concept with none:

        - `deeper`: its word is in the pack at a later level (the ranking put it there);
        - `left out`: its word is in the sentences but the build's rules left it out (a grammar
          word, a name, nothing to teach it with);
        - `seeded`: its word is in no sentence, and the dictionary names it (an English entry's
          translation table, or an entry of the language whose first meaning is the concept): it
          is put into level 1 with that meaning and no sentence, which the door teaches as a word
          card (wordgen's forms 6-8, the word alone), and marked by the topic "basic concepts";
        - `no word`: nothing names it.

        `meta.core` keeps the outcome for the pair's page and the evaluation."""
        path = os.path.join(HERE, "lang", "en.concepts.json")
        try:
            with builtins.open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            return None
        o, gx, english = self.out, self.gx, self.L.code == "en"
        have = set()
        for key, head, gloss in o.execute("SELECT key, head, gloss FROM word WHERE level <= ?", (CORE_LEVELS,)):
            if english:
                have |= {key, head.lower()}
            else:
                have |= gx.keys(re.split(r"[;,]", gloss)[0]) if gloss else set()
        if not english:
            for trans, shown in o.execute("SELECT t.trans, t.shown FROM trans t JOIN word w ON w.key = t.key "
                                          "WHERE w.level <= ? AND t.n >= 2", (CORE_LEVELS,)):
                have |= {trans} | gx.keys(shown or "")
        written = {k: lv for k, lv in o.execute("SELECT key, level FROM word")}
        missing, covered, seeded_rows = [], 0, []
        # the words moved up to level 2 (core_moves, 7.2): one left with no sentence is seeded as any other
        moved = set(getattr(self, "core_moved", ()))
        for item in data.get("concepts") or ():
            words = [w for w in item.get("words") or () if w]
            keys = {w.lower() for w in words} if english else {k for w in words for k in gx.keys(w)}
            if keys & have:
                covered += 1
                continue
            got = {"n": item.get("n"), "concept": item.get("concept", "")}
            word, gloss = self.core_word(words, (item.get("concept") or "").startswith("to "))
            if word is not None:
                got["word"] = word.head
                if word.key in written:
                    # there, later, or at these levels with another meaning taught (پر: full, not feather)
                    lv = written[word.key]
                    got.update(status="deeper" if lv > CORE_LEVELS else "another meaning", level=lv)
                elif word.key in self.words and not (word.key in moved and gloss):
                    got["status"] = "left out"
                elif gloss:
                    got["status"] = "seeded"
                    seeded_rows.append((word, gloss))
                else:
                    got["status"] = "no word"
            else:
                got["status"] = "no word"
            missing.append(got)
        rank = BAND_EDGES[0]
        for word, gloss in seeded_rows:
            if word.key in written:
                continue
            written[word.key] = 1
            o.execute("INSERT OR IGNORE INTO word VALUES (?,?,?,?,?,?,?,?)",
                      (word.key, word.head, word.pos, rank, 1, 0, gloss, 0))
            o.execute("INSERT INTO form VALUES (?,?)", (word.key, word.key))
            o.execute("INSERT INTO topic VALUES (?,?,?)", (word.key, "basic concepts", "core"))
        # a moved word kept with one or two sentences is taught as a word card too, as a seeded one is
        for (key,) in o.execute("SELECT key FROM word WHERE nsent < 3 AND key IN (%s)" % ",".join(
                "?" * len(moved)), sorted(moved)).fetchall() if moved else ():
            o.execute("INSERT INTO topic SELECT ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM topic WHERE key = ? "
                      "AND topic = ?)", (key, "basic concepts", "core", key, "basic concepts"))
        return {"list": data.get("name", ""), "source": data.get("source", ""), "licence": data.get("licence", ""),
                "levels": CORE_LEVELS, "concepts": len(data.get("concepts") or ()), "covered": covered,
                "seeded": len(seeded_rows), "moved": len(moved), "missing": missing}

    def core_moves(self, order):
        """7.2 (decided): A BASIC CONCEPT THAT SITS DEEPER IS MOVED TO LEVEL 2.  The concept's word (core_word,
        the word core_check would call `deeper`) that the ranking put after level 2 (wide, thick, narrow sit
        at levels 3-4 by film-subtitle frequency) goes to the end of level 2 here, where the ranks are made, so
        that its sentences are chosen for level 2; level 2 keeps its size, the words it displaces open level
        3.  Never an `another meaning`: a concept whose word is in levels 1-2 already stays as it is.

        ANOTHER WORD'S PAGE IS NOT THE CONCEPT'S WORD (2.3, the second evaluation): a word of levels 1-2
        whose dictionary page names the concept used to stand for it here, and the pack then taught it
        another meaning -- German weit's page begins "wide" and weit is taught as "far", French super has a
        verb page "to suck" and is taught as "great" -- so breit and sucer stayed at levels 3-4 and the
        check called them deeper.  No translation is counted yet, so only the concept's own word decides."""
        self.core_moved = []
        try:
            with builtins.open(os.path.join(HERE, "lang", "en.concepts.json"), encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            return order
        self.dictionary_helps()
        move, keep = [], set()
        for item in data.get("concepts") or ():
            words = [x for x in item.get("words") or () if x]
            verb = (item.get("concept") or "").startswith("to ")
            word, _gloss = self.core_word(words, verb)
            got = self.words.get(word.key) if word is not None else None
            if got is None:
                continue
            if got.level <= CORE_LEVELS:
                keep.add(id(got))            # a concept's word at level 2 already is not displaced
            elif got not in move:
                move.append(got)
        if not move:
            return order
        end = sum(1 for w in order if w.level <= CORE_LEVELS)
        moved = set(id(w) for w in move)
        rest = [w for w in order if id(w) not in moved]
        head, tail = rest[:end], rest[end:]
        # the words displaced to open level 3: level 2's last ones that are no concept's word
        out = []
        for w in reversed(head):
            if len(out) == len(move):
                break
            if id(w) not in keep and w.level == CORE_LEVELS:
                out.append(w)
        gone = set(id(w) for w in out)
        move.sort(key=lambda w: w.rank)
        order = [w for w in head if id(w) not in gone] + move + list(reversed(out)) + tail
        for i, w in enumerate(order):
            w.rank = i + 1
            w.level = level_of(w.rank)
        self.core_moved = [w.key for w in move]
        self.has["core_moved"] = len(move)
        return order

    def core_word(self, words, verb):
        """(a _Word, its gloss) naming one of a concept's English words, or (None, ""): of the
        dictionary's words for it in its order (a translation table's first sense first), the first
        the pack has, else the first.  A verb concept ("to fly") takes verbs only, any other none:
        the insect is no flying, the skewer no spitting."""
        cands = []
        if self.L.code == "en":
            for w in words:
                k = self.fold(w)
                if not k:
                    continue
                cw = self.words.get(k)
                if cw is None:
                    cw = _Word(k, w)
                    if self.dict is not None:
                        rows = self.dict.execute("SELECT id, pos FROM entry WHERE headword = ? AND (pos = 'verb') = ? "
                                                 "ORDER BY id", (w, verb)).fetchall()
                        cw.entries = [e for e, _p in rows]
                        cw.pos = rows[0][1] if rows else ""
                gloss = ""
                if self.en_senses and cw.entries:
                    t = self.table_senses(cw)
                    gloss = t[0][1].split(", ")[0] if t else ""
                cands.append((cw, gloss))
        else:
            heads = []
            if self.tables is not None and not self.tr_senses:
                for w in words:
                    heads += [r[0] for r in self.tables.execute(
                        "SELECT t.word FROM translation t JOIN entry e ON e.id = t.entry_id "
                        "WHERE e.headword = ? AND +t.lang = ? AND (e.pos = 'verb') = ? "
                        "ORDER BY t.line < 0, t.line, t.rowid LIMIT 4", (w, self.L.code, verb))]
            heads += [h for h, pos in self.core_heads().get(tuple(words), []) if (pos == "verb") == verb]
            for h in heads:
                k = self.fold_head(h)
                if not k:
                    continue
                cw = self.words.get(k) or _Word(k, h)
                if self.dict is not None and not cw.entries:
                    row = self.dict.execute("SELECT pos FROM entry WHERE headword = ? ORDER BY id LIMIT 1",
                                            (h,)).fetchone()
                    cw.pos = row[0] if row else ""
                cands.append((cw, words[0] if self.G.code == "en" else ""))
        if not cands:
            return None, ""
        order = {id(c): i for i, c in enumerate(cands)}
        cands.sort(key=lambda x: (x[0].key not in self.words, order[id(x)]))
        return cands[0]

    def core_heads(self):
        """{tuple of a concept's English words: [headwords of the language whose first meaning is one
        of them]}, from one pass over the dictionary (built once)."""
        if getattr(self, "_core_heads", None) is not None:
            return self._core_heads
        self._core_heads = {}
        if self.dict is None or self.L.code == "en":
            return self._core_heads
        try:
            with builtins.open(os.path.join(HERE, "lang", "en.concepts.json"), encoding="utf-8") as fh:
                concepts = json.load(fh).get("concepts") or ()
        except (OSError, ValueError):
            return self._core_heads
        by = {}
        for item in concepts:
            for w in item.get("words") or ():
                by.setdefault(w.lower(), []).append(tuple(item["words"]))
        for head, sense, pos in self.dict.execute("SELECT headword, sense, pos FROM entry"):
            first = _PAREN_RE.sub("", (sense or "").split("\n")[0]).strip()
            first = re.split(r"[;,]", first)[0].strip().lower()
            first = re.sub(r"^(to|a|an|the)\s+", "", first)
            for t in by.get(first, ()):
                lst = self._core_heads.setdefault(t, [])
                if (head, pos) not in lst and len(lst) < 8:
                    lst.append((head, pos))
        return self._core_heads

    def no_help_here(self, src, h):
        """A help a sentence with no translation does not give (fixes.md 17): a word written with a capital in
        mid-sentence, in a script with capitals, or a word of a closed class (_CLOSED_POS)."""
        at = h["at"]
        ch = src[at:at + 1]
        if ch and ch != ch.lower() and any(c.isalpha() for c in src[:at]) \
                and not re.search(r"[.!?…:]\s*[\"'“”«»]?\s*$", src[:at]):
            return True
        w = self.words.get(h["key"])
        return bool(w is not None and w.pos in _CLOSED_POS)

    def early_meaning(self, key):
        """A harder word's meaning before its own turn (the words are built commonest first, so a
        harder word's own gloss and translations come after the sentences that need them): the
        dictionary's first gloss in the gloss language, or, with no such dictionary, True where
        the word is in three sentences or more -- enough for a translation of its own, read at
        the end (help_glosses).  "" where it will have none: its sentence is no help."""
        got = self._early.get(key)
        if got is None:
            w = self.words.get(key)
            if w is None or w.multi:
                got = ""
            elif self.dict_gloss:
                keep = self.line_pos, self.line_tier       # the word being built uses them
                senses = self.senses_of(w)
                got = self.first_gloss(senses) if senses else ""
                self.line_pos, self.line_tier = keep
            elif self.en_senses:
                # an English word glossed through the translation tables: their first sense is
                # known now, as a dictionary's gloss is; without one, the guess below
                keep = self.line_pos, self.line_tier
                senses = self.table_senses(w)
                self.line_pos, self.line_tier = keep
                got = self.first_gloss(senses) if senses else ((w.count or 0) >= 3)
            else:
                got = (w.count or 0) >= 3
            self._early[key] = got
        return got

    def helpable(self, cands, key=None):
        """The candidates whose harder words have a meaning to show: a sentence kept for a
        commoner band only because of them goes where one has none; an example's or a chunk's
        only loses its help."""
        out = []
        for s in cands:
            hard = s.get("hard") or ()
            if hard and not all(self.early_meaning(self.form_key[f]) for f in hard):
                if not s.get("hard_optional"):
                    self.lost(key, "harder word without a meaning")
                    continue
                s["hard"] = ()
            out.append(s)
        return out

    def compounds_pass(self):
        """D2, D4, D6 (a0.8.4): each kept sentence's compounds, once every word is built.  For every compound of the
        pack (a word of it) standing in a sentence and carried by it (cpd_in): a `compound` row per piece; its key in
        the sentence's word list (`others`) in place of its pieces'; and a harder word (`help`) that is one of its
        pieces becomes the compound, its `pieces` written.  Counted in `has.compounds_in_sentences`."""
        o = self.out
        if not self._cpd_first:
            return
        kept = {k for (k,) in o.execute("SELECT key FROM word")}
        mine = {k for k in self._cpd_seqs if k in kept}
        if not mine:
            return
        rows_c, fix, n_sent = [], [], 0
        lk_key = self.form_key
        if self.scoring is not None:
            # D (a0.8.5): the kept sentences' links asked together (most are kept from per_word already)
            rows = o.execute("SELECT src, dst, source FROM sent WHERE dst != '' AND source IN (?, ?)",
                             (SOURCE_DIRECT, SOURCE_PIVOT)).fetchall()
            for i in range(0, len(rows), 256):
                self.model_prefetch([{"src": a, "dst": b, "source": c} for a, b, c in rows[i:i + 256]])
        for sid, key, src, dst, ref, origin, others, help_ in o.execute(
                "SELECT id, key, src, dst, ref, origin, others, help FROM sent").fetchall():
            self.cpd_seen.update(ek for ek, _ix in self.toks_finds(src)[1])
            got = [x for x in self.cpd_in(src, dst, self.english_of({"ref": ref, "origin": origin}))
                   if x[0] in mine]
            if not got:
                continue
            nth = {}
            for ek, places, _together in got:
                k = nth.get(ek, 0)
                nth[ek] = k + 1
                rows_c.extend((sid, ek, k, a, n) for a, n in places)
            # the word list: the compound's key, not its pieces' (a piece standing elsewhere in it alone stays)
            toks, finds = self.toks_finds(src)
            inside = {i for ek, idx in finds if ek in {g[0] for g in got} for i in idx}
            alone = {lk_key.get(t, t) for i, t in enumerate(toks) if i not in inside}
            pieces = {lk_key.get(toks[i], toks[i]) for i in inside} - alone
            try:
                ol = json.loads(others or "[]")
            except ValueError:
                ol = []
            nl = [k for k in ol if k not in pieces]
            for ek, _p, _t in got:
                if ek != key and ek not in nl:
                    nl.append(ek)
            changed = nl != ol
            # the harder word is never a piece: the compound it stands in is the help
            hs = json.loads(help_) if help_ else []
            nh, done = [], set()
            for h in hs:
                hit = next((g for g in got if g[0] != key and any(
                    a < h["at"] + h["len"] and h["at"] < a + n for a, n in g[1])), None)
                if hit is None:
                    nh.append(h)
                    continue
                ek, places, together = hit
                changed = True
                if ek in done:
                    continue
                done.add(ek)
                first, last = places[0], places[-1]
                at, ln = (first[0], last[0] + last[1] - first[0]) if together else first
                nh.append({"key": ek, "at": at, "len": ln, "pieces": [list(x) for x in places]})
            n_sent += 1
            if changed:
                fix.append((json.dumps(nl, ensure_ascii=False, separators=(",", ":")),
                            json.dumps(nh, ensure_ascii=False, separators=(",", ":")) if nh else "", sid))
        o.executemany("INSERT INTO compound VALUES (?,?,?,?,?)", rows_c)
        o.executemany("UPDATE sent SET others = ?, help = ? WHERE id = ?", fix)
        self.has["compounds_in_sentences"] = n_sent

    def help_meaning(self, key, row, general):
        """E3 (a0.8.4): the meaning THIS sentence gives a harder word: the word's sense (a translation row of the
        pack, or an item of its gloss) whose words the alignment links it to in the translation -- or, without an
        alignment of it, that the translation holds; where none names the linked words, those words as the
        translation writes them; "" where the sentence gives it none.  `row` (src, dst, ref, origin)."""
        src, dst, ref, origin = row
        o, gx = self.out, self.gx
        stop = self.function_words()
        # the meaning as the dictionary or the table writes it first ("to order", "ordinare"), then the translations
        # the sentences gave, the dictionary's first
        senses = []
        g = general or ""
        for item in re.split(r"[,;]", _PAREN_RE.sub(" ", g)):
            ks = gx.keys(item) - stop
            if item.strip() and ks:
                senses.append((item.strip(), ks))
        for trans, shown in o.execute("SELECT trans, shown FROM trans WHERE key = ? ORDER BY dict_sense < 0, n DESC, "
                                      "trans", (key,)):
            senses.append((shown or trans, {trans} if " " not in trans else set(trans.split()) - stop))
        toks, finds = self.toks_finds(src)
        linked, written = set(), {}
        got = self.align_sentence(toks, dst, self.english_of({"ref": ref, "origin": origin}), finds, src=src)
        if got is not None:
            keys, dt, links = got
            mine = {i for i, k in enumerate(keys) if k == key}
            if not mine and " " not in key:
                got = self.align_sentence(toks, dst, self.english_of({"ref": ref, "origin": origin}), finds=[],
                                          src=src)
                if got is not None:
                    keys, dt, links = got
                    mine = {i for i, k in enumerate(keys) if k == key}
            if got is not None:
                js = sorted({j for i, j in links if i in mine})
                linked = {dt[j][1] for j in js} - stop - gx.noise()
                written = {dt[j][1]: dt[j][0] for j in js}
        kin = self.kin
        if linked:
            for text, ks in senses:
                if any(kin(a, b) for a in ks for b in linked):
                    return text
            # no sense names what the sentence gives it: the words themselves, as the translation writes them
            return " ".join(written[k] for k in sorted(linked, key=lambda k: dst.find(written[k])))[:60]
        dk = gx.keys(dst)
        for text, ks in senses:
            if ks and any(kin(a, b) for a in ks for b in dk):
                return text
        return ""

    def check_pass(self):
        """F1 (a0.8.4): the pack measures itself, into meta `check` and the build's log (docs/words.md "The pack
        checks itself")."""
        o, gx = self.out, self.gx
        fw = self.function_words()
        stop = gx.stop()
        words = fn = 0
        examples = collections.Counter()
        for key, gloss in o.execute("SELECT key, gloss FROM word").fetchall():
            top = o.execute("SELECT trans, shown, dict_sense FROM trans WHERE key = ? ORDER BY n DESC, dict_sense, "
                            "trans LIMIT 1", (key,)).fetchone()
            if not gloss and not top:
                continue
            words += 1
            if not gloss and top and top[2] < 0 and top[0] in fw:
                fn += 1
                examples[top[1] or top[0]] += 1
        helps = unsaid = 0
        for dst, help_ in o.execute("SELECT dst, help FROM sent WHERE help != '' AND dst != ''"):
            dk = None
            for h in json.loads(help_):
                g = h.get("gloss") or ""
                if not g:
                    continue
                helps += 1
                # (a function word's own small word, A of the function-words brief: مرا "me", طی "in", looked for as
                # it is, the commonest words not left out)
                ks = (gx.keys(g) - stop) or gx.keys(g)
                dk = gx.keys(dst) if dk is None else dk
                if not any(self.kin(a, b) for a in ks for b in dk):
                    unsaid += 1
        # the compounds found in the sentences that are words of the pack
        kept = sum(1 for k in self.cpd_seen if o.execute("SELECT 1 FROM word WHERE key = ?", (k,)).fetchone())
        piece_cards = o.execute(
            "SELECT COUNT(DISTINCT s.id) FROM sent s JOIN compound c ON c.sent = s.id AND c.key != s.key "
            "WHERE c.at < s.at + s.len AND s.at < c.at + c.len").fetchone()[0]
        out = {"meanings": {"words": words, "function": fn,
                            "examples": [k for k, _n in examples.most_common(CHECK_EXAMPLES)]},
               "helps": {"helps": helps, "unsaid": unsaid},
               "aligned": self.has.get("aligned") or 0, "through_english": self.bridge is not None,
               "compounds": {"found": len(self.cpd_seen), "kept": kept,
                             "sentences": self.has.get("compounds_in_sentences") or 0},
               "piece_cards": piece_cards,
               "unnamed": len(getattr(self, "unnamed_dropped", ()))}
        # B (a0.8.5): the pivoted pairs the sentence model left out (0 without it)
        out["pivots_out"] = getattr(self, "pivots_out", 0)
        over = []
        if words and fn / float(words) > CHECK_LIMITS["meanings"]:
            over.append("meanings")
        if helps and unsaid / float(helps) > CHECK_LIMITS["helps"]:
            over.append("helps")
        out["over"] = over
        self.check_result = out
        self.say("  the pack's check: %d of %d meanings are function words%s, %d of %d helps not in their "
                 "sentence's translation, %s, %d compounds found and %d kept (in %d sentences), %d cards ask a piece "
                 "of a compound%s%s" % (
                     fn, words, (" (%s)" % ", ".join(out["meanings"]["examples"])) if fn else "", unsaid, helps,
                     ("aligned on %d pairs" % out["aligned"]) if out["aligned"] else "not aligned",
                     out["compounds"]["found"], kept, out["compounds"]["sentences"], piece_cards,
                     (", %d meanings only the alignment gave left out" % out["unnamed"]) if out["unnamed"] else "",
                     (", over the limit: " + ", ".join(over)) if over else ""))
        return out

    def help_glosses(self):
        """Each harder word's meaning, now that every word has its own: the word's gloss,
        else its commonest translation.  A sentence kept only because its harder word
        would be glossed goes where there is none to show (it was never this word's
        band); an example's or a chunk's merely loses the help."""
        o = self.out
        meaning = {}

        def meaning_of(key):
            if key not in meaning:
                r = o.execute("SELECT gloss FROM word WHERE key = ?", (key,)).fetchone()
                g = (r[0] if r else "") or ""
                if not g:
                    t = o.execute("SELECT shown, trans FROM trans WHERE key = ? ORDER BY n DESC, trans "
                                  "LIMIT 1", (key,)).fetchone()
                    g = (t[0] or t[1]) if t else ""
                if not g:
                    early = self._early.get(key)
                    g = early if isinstance(early, str) else ""
                meaning[key] = g
            return meaning[key]
        gone, fixed, kept = [], [], 0
        cut = getattr(self, "gloss_cut", None) or {}
        cut_meaning = {}

        def meaning_cut(key):
            # A WORD WHOSE GLOSS LOST TAGGED ITEMS (fixes.md 29, RULE_GLOSS_ITEM_TAGS) helps with what it shows: the
            # gloss written, else its commonest translation trans_ok shows, else nothing
            if key not in cut_meaning:
                import wordgen                                            # noqa: E402
                g = cut[key]
                if not g:
                    ts = sorted((t for t in wordgen._trans(o, key) if wordgen.trans_ok(t)),
                                key=lambda t: (-(t["n"] or 0), t["trans"]))
                    g = (ts[0]["shown"] or ts[0]["trans"]) if ts else ""
                cut_meaning[key] = g
            return cut_meaning[key]
        here = RULE_HELP_FROM_SENTENCE
        self.help_unsaid = [0, 0]
        for sid, key, source, help_, src, dst, ref, origin in o.execute(
                "SELECT id, key, source, help, src, dst, ref, origin FROM sent WHERE help != ''").fetchall():
            hs = json.loads(help_)
            for h in hs:
                if h.get("key") in cut:
                    h["gloss"] = meaning_cut(h["key"])
                # (a word only the dictionary knows came with its gloss: a sentence with no translation's)
                h["gloss"] = h.get("gloss") or meaning_of(h["key"])
                if here and dst and source != SOURCE_SOLO and h.get("key") in getattr(self, "words", ()):
                    # E3: the meaning this sentence gives it, never the word's commonest where it does not hold it
                    h["gloss"] = self.help_meaning(h["key"], (src, dst, ref, origin), h["gloss"])
            if source == SOURCE_SOLO:
                # every word that has a meaning is tapped for it; a sentence goes only where its harder
                # word (the one it may hold above the word's band) has none
                need = self.solo_need.get(sid, set())
                if any(not h["gloss"] and h["key"] in need for h in hs):
                    gone.append((sid, key))
                    continue
                hs = [h for h in hs if h["gloss"]]
                fixed.append((json.dumps(hs, ensure_ascii=False, separators=(",", ":")) if hs else "", sid))
                kept += bool(hs)
            elif all(h["gloss"] for h in hs):
                fixed.append((json.dumps(hs, ensure_ascii=False, separators=(",", ":")), sid))
                kept += 1
            elif source in (1, 4):          # a pair kept for a commoner band only by its help
                gone.append((sid, key))
            else:
                fixed.append(("", sid))
        o.executemany("UPDATE sent SET help = ? WHERE id = ?", fixed)
        o.executemany("DELETE FROM sent WHERE id = ?", [(sid,) for sid, _k in gone])
        o.executemany("DELETE FROM span WHERE sent = ?", [(sid,) for sid, _k in gone])
        for _sid, k in gone:
            self.lost(k, "taken out at the end")
        for key in {k for _s, k in gone}:
            o.execute("UPDATE word SET nsent = (SELECT COUNT(*) FROM sent WHERE key = ?) WHERE key = ?",
                      (key, key))
        used = self.has.get("used")
        if used is not None:
            # counted again on what stays (a pair or a sentence with no translation may have gone)
            for name, src in (("tatoeba", 1), ("pivots", 4), ("solo", SOURCE_SOLO)):
                used[name] = o.execute("SELECT COUNT(*) FROM sent WHERE source = ?", (src,)).fetchone()[0]
        if "solo_words" in self.has:
            self.has["solo_words"] = o.execute("SELECT COUNT(DISTINCT key) FROM sent WHERE source = ?",
                                               (SOURCE_SOLO,)).fetchone()[0]
        self.has["helped"] = kept
        self.has["help_dropped"] = len(gone)

    def collections_used(self):
        """has["collections"]: for each collection a sentence of the pack came from, other than Tatoeba's
        own, {"sentences": how many of its sentences the pack keeps, "words": how many words have one, "reached": how many
        words reached three sentences because of it (fewer than three without its)}.  Counted on the pack
        as it stays, for the pair's page and the evaluation."""
        per, by_word, refs = {}, {}, {}
        for key, ref, origin in self.out.execute("SELECT key, ref, origin FROM sent"):
            try:
                coll = json.loads(origin or "{}").get("collection")
            except ValueError:
                coll = None
            if not coll or coll == "tatoeba":
                coll = None
            d = by_word.setdefault(key, {})
            d[coll] = d.get(coll, 0) + 1
            if coll:
                per.setdefault(coll, {"sentences": 0, "words": 0, "reached": 0})
                refs.setdefault(coll, set()).add(ref)
        for key, d in by_word.items():
            total = sum(d.values())
            for coll, n in d.items():
                if coll is None:
                    continue
                per[coll]["words"] += 1
                if total >= 3 > total - n:
                    per[coll]["reached"] += 1
        for coll, got in refs.items():
            per[coll]["sentences"] = len(got)            # one sentence a row of each word it serves
        if per or self.outside:
            self.has["collections"] = per

    def mend_texts(self):
        """THE SENTENCES' TEXT MENDED ONE LETTER FOR ONE (a0.8.5, the seven points A5; wordgen.mend_text, Persian): ك ي ى
        ە folded, the verb prefix می/نمی and an ending written apart joined by a ZWNJ, a lone ی after a vowel (the ezafe
        written apart), a spelling the dictionary writes with a ZWNJ, a word the source split in two («خو نه») joined
        where sure.  Every offset stays true (a word's `at`, `span`, `compound`); the text as the source wrote it is
        kept in `origin.as_written`, so the sentence's sheet can show it as it is.  A card whose word is a piece of a
        word the source split («خو» of «خو نه») is no card of it any more: that row goes ("mend: a piece of a split
        word").  Before `reading`, `ezafe`, `choice` and `role`, which key the sentence by its text."""
        import wordgen                                           # noqa: E402
        if not RULE_MEND_TEXT or self.L.code != "fa":
            return
        o = self.out
        mended, kinds, dropped = {}, {}, []
        for sid, src, at, ln, form, origin in o.execute(
                "SELECT id, src, at, len, form, origin FROM sent").fetchall():
            if src not in mended:
                joins = []
                mended[src] = (wordgen.mend_text(self.L.key, src, joins), joins)
                for _i, k in joins:
                    kinds[k] = kinds.get(k, 0) + 1
            m, joins = mended[src]
            if m == src:
                continue
            if any(k == "split" and (at + ln == i or at == i + 1) for i, k in joins):
                dropped.append(sid)
                continue
            try:
                o_ = json.loads(origin or "{}")
            except ValueError:
                o_ = {}
            o_["as_written"] = src
            new_form = m[at:at + ln] if form == src[at:at + ln] else form
            o.execute("UPDATE sent SET src = ?, form = ?, origin = ? WHERE id = ?",
                      (m, new_form, json.dumps(o_, ensure_ascii=False), sid))
        keys = {k for (k,) in o.execute("SELECT DISTINCT key FROM sent WHERE id IN (%s)" % ",".join(
            str(int(x)) for x in dropped))} if dropped else set()
        for sid in dropped:
            o.execute("DELETE FROM sent WHERE id = ?", (sid,))
            o.execute("DELETE FROM span WHERE sent = ?", (sid,))
            o.execute("DELETE FROM compound WHERE sent = ?", (sid,))
        for key in keys:
            self.lost(key, "a piece of a word the source split")
            o.execute("UPDATE word SET nsent = (SELECT COUNT(*) FROM sent WHERE key = ?) WHERE key = ?", (key, key))
        for src, (m, _j) in mended.items():
            if m != src:
                o.execute("UPDATE alt SET src = ? WHERE src = ?", (m, src))
        self.rule_counts["mend: sentences"] = sum(1 for s, (m, _j) in mended.items() if m != s)
        for k, n in sorted(kinds.items()):
            self.rule_counts["mend: joined, " + k] = n
        self.rule_counts["mend: a piece of a split word"] = len(dropped)

    def readings(self):
        """THE WORDS THE TRANSLITERATION LINE LEAVES UNREAD, and the analyzer's reading of them (RULE_READINGS): for
        each sentence of the pack, the words neither the dictionary nor the table of affix sounds reads
        (wordgen.unread_words), into `reading`; where the language's analyzer is installed, its reading of each
        (lib/wordsound.py analyzer_readings), taken by the rule written there.  Only a language with a table of
        affix sounds (Persian, Arabic: where the line has gaps to speak of).  The analyzer changes nothing else:
        not a word, a lemma, a level, a meaning or a sentence."""
        if not RULE_READINGS:
            return
        import wordgen                                           # noqa: E402
        import wordsound                                         # noqa: E402
        code = self.L.key
        if not wordsound.has_table(code):
            return
        ask = False
        if wordsound.reads_by_analyzer(code):
            try:
                import analyzer                                  # noqa: E402
                ask = analyzer.available(code)
            except Exception:
                ask = False
        o = self.out
        t0 = time.time()
        srcs = [r[0] for r in o.execute("SELECT DISTINCT src FROM sent ORDER BY src")]
        sides = other_sides(self.L.code, o)
        self.say("  the transliteration line's unread words, %d sentences%s" % (
            len(srcs), ", read by the analyzer" if ask else ""))
        rows, lrows = [], []
        words_n = gaps_n = 0
        lists = {}
        for n, src in enumerate(srcs):
            if n % 500 == 0:
                self.download.check(self.cancel)
            # a0.8.5 (more Persian sounds): the gaps as a device with no list of sounds sees them, then the list's
            # sound of each the analyzer did not read, kept in `listed`
            firsts = []
            unread, nw = wordgen.line_gaps(code, src, sides.get(src), listed=wordgen.NO_LIST, firsts=firsts)
            words_n += nw
            h = wordgen.sentence_hash(src)
            said = wordsound.analyzer_readings(code, src, unread) if ask and unread else {}
            over, filled = list_reads(code, src, firsts, [x for x in unread if not said.get(x)])
            for row in over + filled:
                lists[row[5]] = row[6]
                lrows.append((h,) + row)
            if not unread:
                continue
            said.update({(row[0], row[0] + row[1]): None for row in filled})
            # the count is the card's: a word the analyzer or a list read here is drawn on every device (A1)
            gaps_n += sum(1 for a, b in unread if (a, b) not in said or said[(a, b)] == "")
            # a word a list of sounds read is in `listed`, not a gap: no row here, or the pair page (which counts the
            # sentences with an empty row) would count it unread where the card reads it (the integration, a0.8.5)
            rows += [(h, a, b - a, said.get((a, b)) or "") for a, b in unread
                     if not ((a, b) in said and said[(a, b)] is None)]
            if len(rows) >= 5000:
                o.executemany("INSERT INTO reading VALUES (?,?,?,?)", rows)
                rows = []
            if len(lrows) >= 5000:
                o.executemany("INSERT INTO listed VALUES (?,?,?,?,?,?,?,?,?)", lrows)
                lrows = []
        o.executemany("INSERT INTO reading VALUES (?,?,?,?)", rows)
        o.executemany("INSERT INTO listed VALUES (?,?,?,?,?,?,?,?,?)", lrows)
        n_listed = o.execute("SELECT COUNT(*) FROM listed").fetchone()[0]
        if lists:
            # the pack's record of its sources: the credit travels with the pack
            self.has["sound_lists"] = [{"key": k, "name": v} for k, v in sorted(lists.items())]
            self.has["sound_lists_words"] = n_listed
        self.rule_counts["readings: from a list of sounds"] = n_listed
        # A7 (the seven points): the words the line counts among, for the pair page's share of words
        o.execute("INSERT OR REPLACE INTO meta VALUES ('line_words', ?)",
                  (json.dumps({"words": words_n, "gaps": gaps_n}),))
        self.rule_counts["readings: seconds"] = round(time.time() - t0, 1)

    def ezafes(self):
        """THE PERSIAN EZAFE BY THE PARSE (a0.8.4;
        wordgen.RULE_TRANSLIT_EZAFE_PARSED): where the Persian analyzer is installed with its parser, each sentence of
        the pack is parsed once and the places where a word takes the ezafe (lib/wordezafe.py ezafe_ends: the end of
        the word in the sentence) are kept in `ezafe`, so every device draws the same line with no analyzer of its own.
        Additive: no rules number moves, a pack without it is drawn without it.  Persian and its varieties only; the
        parse changes nothing else of the pack."""
        import wordgen                                           # noqa: E402
        import wordezafe                                         # noqa: E402
        code = self.L.key
        if not (wordgen.RULE_TRANSLIT_EZAFE_PARSED and wordezafe.takes_parse(code)):
            return
        # the analyzer is loaded only where it may be there: already loaded in this program, or its folder
        # (lib/getanalysis.py FOLDER) holds something; a build where it was never installed never imports it
        ga = sys.modules.get("getanalysis")
        folder = getattr(ga, "FOLDER", None) or os.path.join(ROOT, "analysis")
        if "analyzer" not in sys.modules and not (os.path.isdir(folder) and os.listdir(folder)):
            return
        try:
            import analyzer                                      # noqa: E402
            if not analyzer.available(code, syntax=True):
                return
        except Exception:
            return
        o = self.out
        t0 = time.time()
        srcs = [r[0] for r in o.execute("SELECT DISTINCT src FROM sent ORDER BY src")]
        self.say("  the ezafe, by the analyzer's parse, %d sentences" % len(srcs))
        rows, sents = [], 0
        for n, src in enumerate(srcs):
            if n % 500 == 0:
                self.download.check(self.cancel)
            ends = wordezafe.parsed_ezafe(code, src)
            if not ends:
                continue
            sents += 1
            h = wordgen.sentence_hash(src)
            rows += [(h, at) for at in ends]
            if len(rows) >= 5000:
                o.executemany("INSERT INTO ezafe VALUES (?,?)", rows)
                rows = []
        o.executemany("INSERT INTO ezafe VALUES (?,?)", rows)
        self.rule_counts["ezafe: sentences"] = sents
        self.rule_counts["ezafe: words"] = o.execute("SELECT COUNT(*) FROM ezafe").fetchone()[0]
        self.rule_counts["ezafe: seconds"] = round(time.time() - t0, 1)

    def choices(self):
        """THE ANALYZER'S CHOICE AMONG A WORD'S SOUNDS (a0.8.5;
        wordgen.RULE_TRANSLIT_CHOICE): where the language's analyzer is installed, each sentence of the pack is read once
        and what it decides is kept in `choice`, so a device draws the same line with no analyzer of its own.
          Persian (UDPipe): its part of speech and lemma of each word keep the dictionary's entries that agree
            (wordsound.choose, 2); a row for each word where that alone decided among several sounds.
          Arabic (Farahidi): its contextual choice, even where the candidates sound differently, with the other
            candidates' sounds as alternatives and the word in full with its case ending.
        Additive: a pack without it is drawn by the rules alone.  Nothing else of the pack changes."""
        import wordgen                                           # noqa: E402
        import wordsound                                         # noqa: E402
        code = self.L.key
        lang = self.L.code
        if not wordgen.RULE_TRANSLIT_CHOICE or lang not in ("fa", "ar"):
            return
        ga = sys.modules.get("getanalysis")
        folder = getattr(ga, "FOLDER", None) or os.path.join(ROOT, "analysis")
        if "analyzer" not in sys.modules and not (os.path.isdir(folder) and os.listdir(folder)):
            return
        try:
            import analyzer                                      # noqa: E402
            if not analyzer.available(code):
                return
        except Exception:
            return
        o = self.out
        t0 = time.time()
        srcs = [r[0] for r in o.execute("SELECT DISTINCT src FROM sent ORDER BY src")]
        self.say("  the transliteration line's choices, by the analyzer, %d sentences" % len(srcs))
        rows, chosen = [], 0
        for n, src in enumerate(srcs):
            if n % 500 == 0:
                self.download.check(self.cancel)
            h = wordgen.sentence_hash(src)
            try:
                res = analyzer.analyze(code, src)
            except Exception:
                continue
            if not res.ok:
                continue
            got = (wordsound.analyzer_choices(code, src, res) if lang == "ar"
                   else self._choices_by_parse(code, src, wordgen.parse_of(res)))
            rows.append((h, -1, 0, "", "", "", "[]", ""))
            for (a, b), c in got.items():
                rows.append((h, a, b - a, c["sound"], c["how"], c.get("pos") or "",
                             json.dumps(c.get("alts") or [], ensure_ascii=False), c.get("full") or ""))
                chosen += 1
            if len(rows) >= 5000:
                o.executemany("INSERT INTO choice VALUES (?,?,?,?,?,?,?,?)", rows)
                rows = []
        o.executemany("INSERT INTO choice VALUES (?,?,?,?,?,?,?,?)", rows)
        self.rule_counts["choice: words"] = chosen
        self.rule_counts["choice: seconds"] = round(time.time() - t0, 1)

    def roles(self):
        """THE ROLE THE ANALYZER READS A WORD IN (a0.8.5, the analyzer at the
        build): where the language's analyzer is installed, each sentence of the pack is read once, and the reading is
        kept in `role` where it proved itself against the pack's own filing, so a device says the word's role (D) with
        no analyzer of its own.

        THE READING IS EVIDENCE ONLY WHERE IT AGREES.  Measured on the owner's fa-en (UDPipe, Seraji): در read ADP in 3
        of the 4 sentences the alignment filed under *door*, جان NOUN under *John*, می NOUN both where it is the verb's
        prefix written apart and where it is wine.  So the reading files no sentence (the alignment and the forms do),
        and is kept for a word only where it agreed with that filing (ROLE_TRUST of ROLE_MIN or more sentences): for a
        word of several parts of speech, at each place; for a word the pack does not teach whose dictionary has one
        class (را, a particle), once.  Additive: nothing else of the pack changes."""
        if not RULE_ANALYZER_ROLE:
            return
        import wordgen                                           # noqa: E402
        code = self.L.key
        ga = sys.modules.get("getanalysis")
        folder = getattr(ga, "FOLDER", None) or os.path.join(ROOT, "analysis")
        if "analyzer" not in sys.modules and not (os.path.isdir(folder) and os.listdir(folder)):
            return
        try:
            import analyzer                                      # noqa: E402
            if not analyzer.available(code):
                return
        except Exception:
            return
        o, L, lk = self.out, self.L, self.lookup
        t0 = time.time()
        # each word's classes, as its dictionary entries label them; its meanings' entries
        classes = {}
        for key, pos in o.execute("SELECT key, pos FROM dentry"):
            if pos:
                classes.setdefault(key, set()).add(pos)
        entry_pos = {(k, e): p for k, e, p in o.execute("SELECT key, entry, pos FROM dentry")}
        meaning_pos = {}
        for key, trans, entry in o.execute("SELECT key, trans, entry FROM meaning WHERE entry >= 0"):
            p = entry_pos.get((key, entry))
            if p:
                meaning_pos[(key, trans)] = p
        keys_of = {}
        for form, key in o.execute("SELECT form, key FROM form"):
            keys_of.setdefault(form, set()).add(key)
        taught = {k for (k,) in o.execute("SELECT key FROM word")}
        srcs = [r[0] for r in o.execute("SELECT DISTINCT src FROM sent ORDER BY src")]
        self.say("  the analyzer's roles, %d sentences" % len(srcs))
        places = {}                                  # key or spelling -> [(src_h, at, len, class)]
        filed = {}                                   # key -> [agree?]
        filed_at = {}                                # (src_h, at) -> the class of the entry the pack filed it under
        own = {}
        for key, trans, src, at in o.execute("SELECT key, trans, src, at FROM sent WHERE trans != ''"):
            if (key, trans) in meaning_pos and len(classes.get(key, ())) > 1:
                own.setdefault(src, []).append((at, key, meaning_pos[(key, trans)]))
        for n, src in enumerate(srcs):
            if n % 500 == 0:
                self.download.check(self.cancel)
            try:
                res = analyzer.analyze(code, src)
            except Exception:
                continue
            if not res.ok:
                continue
            parse = wordgen.parse_of(res)
            h = wordgen.sentence_hash(src)
            for at, key, mpos in own.get(src, ()):
                filed_at[(h, at)] = mpos
                got = parse.get(at)
                if got:
                    filed.setdefault(key, []).append(mpos in _UPOS_CLASS.get(got[0], ()))
            for m in re.finditer(r"\S+", src):
                got = parse.get(m.start())
                if not got or got[0] in ("PUNCT", "SYM", "X"):
                    continue
                bare = lk._bare(m.group(), L)
                f = self.fold(bare)
                if not f:
                    continue
                ks = keys_of.get(f)
                key = next(iter(ks)) if ks and len(ks) == 1 else ("" if not ks else None)
                if key is None:
                    continue
                at = m.start() + m.group().find(bare) if bare in m.group() else m.start()
                places.setdefault(key or ("\0" + f), []).append((h, at, len(bare), got[0]))
        rows, trusted, untrusted = [], 0, 0
        for who, ps in places.items():
            if who.startswith("\0"):
                # a word the pack does not teach: its dictionary's classes, by its spelling
                f = who[1:]
                # (a build with no dictionary of the language has no headwords: load_words keeps them only with one)
                cls = {self.entries[e][1] for e in getattr(self, "by_head", {}).get(f, ())
                       if e in self.entries and self.entries[e][1]}
                if len(cls) != 1 or f in taught:
                    continue
                c = next(iter(cls))
                if c not in _ROLE_NO_TRANSLATION:
                    continue
                agree = sum(1 for p in ps if c in _UPOS_CLASS.get(p[3], ()))
                if len(ps) >= ROLE_MIN and agree >= ROLE_TRUST * len(ps):
                    rows.append((0, -1, 0, f, c))
                    trusted += 1
                continue
            cls = classes.get(who, set())
            if len(cls) < 2:
                continue
            got = filed.get(who, [])
            if len(got) < ROLE_MIN or sum(got) < ROLE_TRUST * len(got):
                untrusted += 1
                continue
            trusted += 1
            for h, at, ln, upos in ps:
                match = [c for c in sorted(cls) if c in _UPOS_CLASS.get(upos, ())]
                if filed_at.get((h, at), match[0] if match else None) not in match:
                    # the pack filed this sentence under another entry (UDPipe reads the door's در ADP in «او در را
                    # بست»): the reading is not said where the filing says otherwise
                    continue
                if len(match) == 1:
                    rows.append((h, at, ln, who, match[0]))
        o.executemany("INSERT INTO role VALUES (?,?,?,?,?)", rows)
        # (the pair's page says the pack was built with the analyzer: wordspage)
        self.has["roles"] = len(rows)
        self.rule_counts["roles: words whose reading agreed"] = trusted
        self.rule_counts["roles: words whose reading did not"] = untrusted
        self.rule_counts["roles: rows"] = len(rows)
        self.rule_counts["roles: seconds"] = round(time.time() - t0, 1)

    @staticmethod
    def _choices_by_parse(code, src, parse):
        """{(start, end): {"sound", "how", "pos"}} of the words of `src` whose sound the parse alone chose among several
        (Persian): the line's own word_choice, given the parse."""
        import wordgen                                           # noqa: E402
        import wordsound                                         # noqa: E402
        out = {}
        for tok in wordgen.sentence_tokens(code, src, parse=parse) or ():
            if len(tok) < 5 or not tok[4] or tok[4].get("how") != wordsound.HOW_SENTENCE:
                continue
            info = tok[4]
            if "at" not in info or "len" not in info:
                # a sound the line makes by a rule of its own, with no analyzer («خونه تون» xune-tun, wordgen's
                # clitic_sound): nothing the parse chose and no place of its own, so nothing to keep; a device
                # draws it by the same rule.  (a0.8.5 read its place here, and every Persian build with the
                # analyzer installed failed with the bare word 'at'.)
                continue
            out[(info["at"], info["at"] + info["len"])] = {"sound": tok[3], "how": wordsound.HOW_SENTENCE,
                                                           "pos": info.get("pos") or ""}
        return out

    def finish(self, cmeta):
        o = self.out
        self.mend_texts()
        # target words sharing a translation: "another word", never a distractor
        rows = []
        for trans, keys in self.trans_of.items():
            keys = sorted(set(keys))
            if 2 <= len(keys) <= 30:
                for a in keys:
                    for b in keys:
                        if a != b:
                            rows.append((a, b))
        o.executemany("INSERT INTO syn VALUES (?,?)", sorted(set(rows)))
        self.compounds_pass()
        self.help_glosses()
        check = self.check_pass()
        self.bridge_record()
        # what keeping each sentence to its own meaning left out, by reason, and the sentences whose card is
        # more than one piece (a0.8.1): for the evaluation and the pair's page
        self.has["left_to_meaning"] = dict(sorted(self.left_to_meaning.items()))
        self.has["spans"] = o.execute("SELECT COUNT(DISTINCT sent) FROM span").fetchone()[0]
        self.readings()
        self.ezafes()
        self.choices()
        self.roles()
        self.collections_used()
        o.executemany("INSERT INTO leftout VALUES (?,?)", self.left_out_rows())
        if self.interjections_by_translation:
            self.has["interjections_by_translation"] = self.interjections_by_translation
        core = self.core_check()
        if core is not None:
            self.has["core_seeded"] = core["seeded"]
        bands = []
        for lv in range(1, LEVELS + 1):
            n = o.execute("SELECT COUNT(*) FROM word WHERE level = ?", (lv,)).fetchone()[0]
            usable = o.execute("SELECT COUNT(*) FROM word WHERE level = ? AND nsent >= 3",
                               (lv,)).fetchone()[0]
            bands.append({"level": lv, "words": n, "usable": usable,
                          "ready": usable >= BAND_MIN_WORDS})
        if self.pict_by and self.pict_by_en:
            # the words the own list did not name that the English list did, through their English
            # gloss (counted on the pack: a word left out after its lookup is not one)
            self.has["pictograms_through_en"] = sum(
                1 for k in self.pict_en_keys
                if o.execute("SELECT 1 FROM pict WHERE key = ? LIMIT 1", (k,)).fetchone())
        if RULE_PICT_BY_MEANING and self.has.get("pictograms"):
            # what the pictures picture (RULE_PICT_BY_MEANING): pictograms by PICT_*, and the words with a picture
            # of a meaning a card teaches
            self.has["pictures_by_meaning"] = {
                "pictograms": {str(a): n for a, n in o.execute("SELECT agree, COUNT(*) FROM pict GROUP BY agree")},
                "words": o.execute("SELECT COUNT(DISTINCT key) FROM pict").fetchone()[0],
                "words_taught": o.execute("SELECT COUNT(DISTINCT key) FROM pict WHERE agree = ?",
                                          (PICT_TAUGHT,)).fetchone()[0]}
        if self.tables is not None:
            # C10: words given a gloss in the gloss language by the tables (en-it), and translations
            # the tables confirmed (it-en)
            self.has["table_glosses"] = len(self.table_glossed)
            self.has["table_confirmed"] = len(self.table_confirmed)
        if getattr(self, "backward", None):
            # 4.2: English words glossed by the gloss language's own dictionary read backwards
            self.has["backward_glosses"] = self.backward_glossed
        dmeta = dict(self.dict.execute("SELECT key, value FROM meta")) if self.dict else {}
        for k, v in (("lang", self.L.key), ("gloss", self.G.code),
                     ("built", time.strftime("%Y-%m-%d")),
                     ("corpus_built", cmeta.get("built", "")),
                     ("corpus_cut", str(self.corpus.cut_rules(self.L.key, self.G.code))),
                     ("dict_built", dmeta.get("built", "")),
                     ("bands", json.dumps(bands)),
                     ("lengths", json.dumps(self.lens, sort_keys=True)),
                     ("has", json.dumps(self.has, sort_keys=True)),
                     ("core", json.dumps(core, ensure_ascii=False, sort_keys=True) if core else ""),
                     ("shelf", json.dumps(self.shelf_titles, ensure_ascii=False, sort_keys=True)),
                     ("shelf_off", json.dumps(getattr(self, "shelf_off", {}), ensure_ascii=False, sort_keys=True)),
                     ("shelf_read", json.dumps(getattr(self, "shelf_read", {}), sort_keys=True)),
                     ("shelf_kept", json.dumps(self.shelf_kept(o), sort_keys=True)),
                     (madeof.KEY, json.dumps(self.made_of, sort_keys=True)),
                     ("check", json.dumps(check, ensure_ascii=False, sort_keys=True))) + (
                (("model", json.dumps(self.model_meta_final(), ensure_ascii=False, sort_keys=True)),)
                if getattr(self, "model_meta", None) is not None else ()) + (
                (("bridge", json.dumps(self.bridge_meta, ensure_ascii=False, sort_keys=True)),)
                if self.through_english() else ()):
            o.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (k, v))


def other_sides(lang, pack):
    """{sentence: the names its other side writes} of a pack's sentences, for the languages whose line reads a name
    there (wordnames, a0.8.5): the line's count is the card's, which reads it there.  {} for any other."""
    sides = {}
    if lang in ("ar", "fa"):
        import wordnames                                         # noqa: E402
        for src, dst, origin in pack.execute("SELECT src, dst, origin FROM sent ORDER BY id"):
            if src not in sides:
                sides[src] = wordnames.other_side(dst, origin)
    return sides


def list_reads(code, src, firsts, unread, asks=None):
    """WHAT THE LANGUAGE'S LIST OF SOUNDS SAYS OF ONE SENTENCE of a pack, as rows of `listed` without the sentence's
    hash, (at, len, sound, alts, several, source, name, stem): those of the words the dictionary read by its first sound
    where the list says which (`firsts`, wordgen.list_over_first), and those of the words nothing else read (`unread`,
    [(start, end)]).  One function for the build (readings) and for a published pack's own file of sounds
    (lib/packpublish.py), so the two can never say different things.  `asks(code, word, at)`: who is asked, where the
    places were worked out before (packpublish's `ask`), else wordgen.list_sound."""
    import wordgen                                               # noqa: E402
    asks = asks or wordgen.list_sound
    over, filled = [], []
    for a, b, alts in firsts:
        ls = asks(code, src[a:b], a)
        if wordgen.list_over_first(ls, "", alts):
            over.append((a, b - a, ls["sound"], json.dumps(ls.get("alts") or [], ensure_ascii=False), 0,
                         ls["source"]["key"], ls["source"]["name"], ""))
    for a, b in unread:
        ls = asks(code, src[a:b], a)
        if ls:
            filled.append((a, b - a, ls["sound"], json.dumps(ls.get("alts") or [], ensure_ascii=False),
                           1 if ls.get("several") else 0, ls["source"]["key"], ls["source"]["name"],
                           ls.get("stem") or ""))
    return over, filled


def entry_list_sound(code, head, asks=None):
    """(sound, whose) the language's list of sounds gives a dictionary entry's headword that no dictionary gives a
    sound, ("", "") where it says nothing: the build (entry_rows) and a published pack's file of sounds ask the same."""
    if not head or " " in head:
        return "", ""
    import wordgen                                               # noqa: E402
    try:
        ls = (asks or wordgen.list_sound)(code, head, 0)
    except Exception:                                            # noqa: BLE001 -- a help, never a fault
        ls = None
    if ls and ls.get("sound"):
        return ls["sound"], (ls.get("source") or {}).get("name") or ""
    return "", ""


def build(code, gloss="en", say=print, progress=None, cancel=None, missing=None, sentence_model=None):
    """Build corpus/<key>-<gloss>.words.db from the corpus and whatever else
    is installed (the dictionary, ARASAAC, WordNet's tables, the shelf).
    Returns its path.  `progress(done, total, phase)` and `cancel` as every
    getter's build takes them (lib/download.Meter); a stopped build leaves
    the pack that was there before.  `missing` {piece id: why}: the pieces of
    English's material (bridge_pieces) the caller could not get, and why, in
    the learner's words (meta `bridge`).  `sentence_model` (a0.8.5, docs/words.md
    "The sentence model"): None uses the model where it is installed and knows
    both languages, False builds without it (the pair page's tick taken off), a
    scorer object is used as given (the suites' made-up one)."""
    path = path_for(code, gloss)
    b = _Builder(code, gloss, say, progress, cancel)
    b.missing = dict(missing or {})
    b.sm_choice = sentence_model
    try:
        return b.run(path)
    finally:
        b.model_close()


def bridge_pieces(code, gloss):
    """English's material a pair without English is built with (a0.8.4, the brief's A; docs/words.md "A pair without
    English"): [] for a pair with English on a side; else, in the order a build gets them, the sentences of xx-en, those
    of en-yy, and the English dictionary (its translation tables): [{"id", "piece": "sentences"|"dictionary",
    "pair": [code, gloss] | "lang": "en", "path"}].  A variety's half is its own corpus (ar.egy-en)."""
    import corpus                                          # noqa: E402
    import lookup                                          # noqa: E402
    L, G = languages.get_or_default(code), languages.get_or_default(gloss)
    if L.code == "en" or G.code == "en":
        return []
    return [{"id": "sentences:%s-en" % L.key, "piece": "sentences", "pair": [L.key, "en"],
             "path": corpus.path_for(L.key, "en")},
            {"id": "sentences:en-%s" % G.code, "piece": "sentences", "pair": ["en", G.code],
             "path": corpus.path_for("en", G.code)},
            {"id": "dictionary:en", "piece": "dictionary", "lang": "en", "path": lookup.path_for("en")}]


def bridge_behind(meta):
    """The ids of the pieces of English's material a pack was built without (meta `bridge`, `missing`) whose file is
    here now: the pack is behind.  A piece fetched again (newer than the one the pack had) does not count."""
    try:
        got = json.loads((meta or {}).get("bridge") or "{}")
    except (TypeError, ValueError):
        return []
    if not isinstance(got, dict) or not got:
        return []
    code, gloss = (meta or {}).get("lang") or "", (meta or {}).get("gloss") or ""
    paths = {p["id"]: p["path"] for p in bridge_pieces(code, gloss)} if code and gloss else {}
    return [k for k, v in got.items() if isinstance(v, dict) and v.get("missing") and paths.get(k)
            and os.path.isfile(paths[k])]


def _cli(argv):
    if len(argv) < 2:
        print("usage: python3 lib/wordpack.py <code> <gloss>   build the practice pack")
        return 2
    code, gloss = argv[0], argv[1]
    t0 = time.time()
    path = build(code, gloss)
    a = about(code, gloss)
    print("  %s: %d words, %d sentences, %.1f MB, %.0fs" % (
        os.path.relpath(path, ROOT), a.get("words", 0), a.get("sentences", 0),
        a.get("size", 0) / 1e6, time.time() - t0))
    for b in a.get("bands") or ():
        print("    level %d: %6d words, %6d with three sentences%s" % (
            b["level"], b["words"], b["usable"], "" if b["ready"] else "  (not shown)"))
    print("  has: %s" % json.dumps(a.get("has"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv[1:]))
