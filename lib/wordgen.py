#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The Words door's exercises: a unit and its state in, an `:::exercise` block out.

    import wordgen
    ex = wordgen.make(pack, "cane", sched, cfg, known, seed="2026-12-03|cane")
    ex["markdown"]   ":::exercise fill-blanks ... :::"  -- one exercise, as a deck item holds it
    ex["footnotes"]  "[^o]: Tatoeba #123 ..."           -- its origin, as a deck item's footnotes
    wordgen.judge("it", ex["accept"], ex["near"], "Cane")  -> "right"

NOTHING IS STORED HERE AND NOTHING IS READ BUT THE PACK.  An exercise is drawn
fresh every time a word is due, from the practice pack (lib/wordpack.py), and
written in the studio's own dialect so that the renderer and the study page the
Exercises door already has draw it -- and so that "Copy into a deck…" can put it into
an ordinary deck as it stands (decks.add_item(markdown, footnotes, origin)).

THE EIGHT FORMS (docs/words.md, "The exercise forms"):

    1 bank cloze       fill-blanks, the word blanked, a bank of four
    2 typed cloze      fill-blanks with `answer-mode: typed` (and `hint: first-letter` while learning)
    3 build sentence   construct-sentence, short sentences (an unspaced one cut into segments), off by default
    4 full sentence    translate-sentence: the gloss sentence, the learner types it all; self-rated
    5 meaning choice   single-choice: the target sentence with the word in bold, four meanings
    6 gloss card       typed: fill-blanks typed with a lone blank; flip: a vocab flashcard
    7 picture card     typed: the same with the pictogram as `image:`; flip: a flashcard with front-image
    8 picture choice   single-choice: the word and four pictograms, or one pictogram and four words

`answer-mode: typed` and `translate-sentence` are drawn by the renderer from
a0.8.0 on (lane B); everything else here is what the renderer always drew.

WHICH FORM (the specification's table): a word with no usable sentence gets a
card (6 or 7; comprehension: 6 reversed or 8); otherwise new -> 1 (comprehension
5 or 8), learning -> 2 with the hint (5), mature -> 2 without it, or 4, or 3
when switched on (5 with closer distractors).  `typed` off keeps a word on 1
and 5 and makes the cards flip cards.  "Mature" is Anki's: a review interval of
21 days or more.

PICTURES are pictograms the studio already copies into documents under the name
`images/arasaac-<id>.png` (lib/pictograms.js NAMED): an exercise names one that
way, so it parses as any exercise does and "Copy into a deck…" copies the file as
the deck already copies a document's.  The door's page serves that name from
`/studio/arasaac/<id>.png`.  The 170 pictograms ARASAAC flags as violence or
sex are never used, and a word that names exactly one pictogram is preferred.

THE ORIGIN.  `sent.origin` in the pack is JSON the builder writes; wordgen reads
from it `tatoeba` ([{"no", "by", "lang"}]), `via`, `mid`, `kind`, `book`, `place` and
`entry` (and for a sentence with no translation `collection`, `group`, `name`, `credit`, `link`,
`cite`, `native`), and adds `source`, `says` and `licence` from the sentence's rank, and the
languages' names (`name` on each Tatoeba sentence, `via_name`): a sheet says "through
German", not "through deu".  A Tatoeba author `None` is one the corpus did not keep
(a pivot table built before the middle's author was), '' one Tatoeba names nobody for.  The
returned "origin" is what the ⓘ sheet says; "footnotes" says it in one line.
"""
import contextvars
import difflib
import json
import os
import random
import re
import sqlite3
import sys
import unicodedata

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import languages                                              # noqa: E402
import wordmachine                                            # noqa: E402  the pack's machine readings (a0.8.3)

FORMS = {1: "bank cloze", 2: "typed cloze", 3: "build the sentence", 4: "full sentence",
         5: "meaning choice", 6: "gloss card", 7: "picture card", 8: "picture choice",
         9: "recall card"}
MATURE_DAYS = 21              # Anki's line between young and mature
BUILD_MAX_WORDS = 8           # "short sentences only" for form 3: words, or an unspaced script's segments
SEGMENT_MAX = 8               # the longest piece the segmenter of an unspaced script tries (as lookup's)
OPTIONS = 4                   # a bank, a choice: the answer and three others
RECENT = 5                    # the last answers whose sentences a review avoids where it can
PIVOT = 4                     # the source rank of a pivoted pair
SOLO = 5                      # of a sentence with no translation (wordpack.SOURCE_SOLO)
ALONE = 6                     # the word alone: no sentence; "lowest source" 6 allows everything

SOURCES = {0: "mine", 1: "tatoeba", 2: "wiktionary", 3: "chunk", 4: "pivot", 5: "solo", 6: "dictionary"}
# THE COLLECTIONS A SENTENCE WITH NO TRANSLATION COMES FROM, by the key its origin names
# (corpus.SOLO_GROUPS); one an origin names itself ("name") is called so
COLLECTIONS = {"tatoeba": "Tatoeba", "commonvoice": "Mozilla Common Voice", "covost": "CoVoST 2",
               "storybooks": "African Storybook", "storyweaver": "StoryWeaver",
               "globalvoices": "Global Voices", "mizan": "Mizan"}
# THE MIDDLE LANGUAGES A PIVOT MAY GO THROUGH (getcorpus.PIVOTS), by their ISO 639-3 code as
# Tatoeba files them: Portuguese and Russian are no language Parseh teaches, so the registry
# cannot name them, and a sheet that said "through deu" would name nothing a reader knows
MIDDLE_NAMES = {"eng": "English", "fra": "French", "deu": "German", "spa": "Spanish",
                "por": "Portuguese", "rus": "Russian", "ita": "Italian", "jpn": "Japanese"}
LICENCES = {"tatoeba": "CC BY 2.0 FR", "pivot": "CC BY 2.0 FR", "wiktionary": "CC BY-SA 4.0"}

# THE PICTOGRAMS NEVER SHOWN: getarasaac.FLAGS's "violence" and "sex" bits.  Named
# here and not imported, because getarasaac pulls in the whole download machinery
# and a device generating an exercise needs none of it; tests check they agree.
SENSITIVE = (1 << 5) | (1 << 6)
PICTURE = "images/arasaac-%d.png"

# fixes.md 7 gloss-first: a word on its own (a card, a match) shows the dictionary's gloss first, and a translation
# row only where it is a dictionary line's (word_alone_meanings)
RULE_GLOSS_FIRST = True
# fixes.md 5 picture-per-meaning (a): no hint picture (forms 1, 2, 5) for a word with two or more meanings in the pack
RULE_HINT_ONE_MEANING = True
# fixes.md 5 picture-per-meaning (b): in a pair glossed in English, no hint picture beside a sentence filed under
# another meaning than the gloss begins with.  Off, as the brief says.
RULE_HINT_GLOSS_MEANING = False
# fixes.md 6 picture-match R: another order among a word's pictures, no removal (_pictures)
RULE_PICTURE_ORDER = True
# A CARD SHOWS ONLY A PICTURE OF THE MEANING IT TEACHES (a0.8.5, the pictures-by-meaning brief; wordpack
# RULE_PICT_BY_MEANING writes what each pictogram pictures): the four picture types, the hint and the picture after the
# answer take a pictogram of a meaning of the unit asked, and a word with none is not asked by picture; a picture of
# another translation is kept for the word's page, under that meaning (meaning_pictures).  PICTURE_AGREE: the ways of
# agreeing a card takes (wordpack PICT_*: 2 as written, 3 a word of a longer meaning, 4 an English synonym), chosen by
# reading the pictures drawn.  A pack built before (no `agree` column) keeps a0.8.4's pictures
RULE_PICTURE_BY_MEANING = True
PICTURE_AGREE = (2,)
# fixes.md 19 option-form: a meaning choice's wrong options in the right one's form (English glosses, by their ending)
# where three exist, else today's
RULE_OPTION_FORM = True
# fixes.md 25 recall, measured and built as a rank (no removal): recall asks first from the sentences where the word is
# the usual equivalent of the marked gloss word (recall_usual), from the others only when the word has none
RULE_RECALL_USUAL_FIRST = True
# fixes.md 29 block-list: a gloss or a translation the dictionary tags vulgar, offensive or a slur is never a
# meaning, a cue, an option or an answer (read from the pack's table `register`, wordpack RULE_REGISTER_TAGS: a
# translation row on any sense so tagged, the word's own gloss only where every sense is)
RULE_BLOCK_TAGGED_GLOSS = True
BLOCKED_TAGS = frozenset(("vulgar", "offensive", "slur", "ethnic slur"))
# A TRANSLATION ROW IS JUDGED BY THE STUDIED WORD'S OWN SENSE (the owner, 2026-12-12: "hide only the vulgar
# associations instead of hiding the whole word"): a row that is a sense of the word's own dictionary (dict_sense >= 0)
# is hidden only where THAT line is tagged vulgar, offensive or a slur (the pack's register.own, wordpack
# RULE_GLOSS_ITEM_TAGS); the gloss word's own tags are not read for it, so buono keeps "good" and asino "ass" --
# RULE_TRANS_OWN_SENSE.  A row only the sentences gave, or one whose line cannot be read (own -1, a pack built
# before), is judged by the gloss word's tags:
RULE_TRANS_OWN_SENSE = True
# ...and, beside it, the gloss word's tags that still hide a row of a clean own line: None (never), or a threshold as
# below.  "every" since 2026-12-12: scopare's "fuck" and cock's "cazzo", whose own lines say only "informal", are
# hidden, and buono keeps "good"; "half" would also hide مزخرف's "bullshit" (6 of 7 senses tagged) but takes back a
# clean meaning from 3 to 24 words a pair (docs/words.md)
TRANS_OWN_SENSE_ALSO = "every"
# ON HOW MANY OF ITS SENSES the gloss language's dictionary must tag that row's word for trans_ok to hide it (the
# pack's register.share): "any" (one is enough: before the owner's answer, it hid "good" for buono, bello and bravo),
# "half" (at least half of them) or "every" (senses_tagged_enough)
TRANS_TAGGED_SENSES = "half"
# fixes.md 29 block-list: ARASAAC's categories of violence and sex join its violence and sex flags (SENSITIVE)
RULE_SENSITIVE_CATEGORIES = True
SENSITIVE_CATEGORIES = frozenset(("gender violence", "sexual crime", "sexual practice", "crime", "war", "weapon"))
# fixes.md 4 picture-meaning: no pictogram beside "Choose the meaning" before the answer; it is sent in `after`
RULE_MEANING_PICTURE_AFTER = True
# fixes.md 14 self-rate: after a miss on "Type the missing word" and "Build the sentence" the learner may rate the
# answer, and is told so (`self_rate`)
RULE_SELF_RATE_AFTER_MISS = True
# fixes.md 14 self-rate: the inflected forms of the pack's synonyms are "another word is wanted"
RULE_SYNONYM_FORMS_NEAR = True
# fixes.md 14 self-rate: the cloze of a mature word keeps the marked word and the first letter
RULE_MATURE_CLOZE_HINT = True
# AFTER A TYPED GAP, THE OTHER WORDS THAT FIT (the owner's answers of 2026-12-11, workstream B): "Type the missing
# word" keeps its marking and its hint; once answered, whatever the outcome, the page offers a control that opens the
# pack's other words of the same meaning (`after.others`, gap_others), to learn synonyms from.  Not a hint: nothing of
# it is in the page before the answer.  At most GAP_OTHERS_MAX words, the commonest meaning's first.
RULE_GAP_OTHER_WORDS = True
GAP_OTHERS_MAX = 12
GAP_OTHERS_FORMS = 60           # the folded forms of each word the page compares the typed answer with
# fixes.md 16 cue: the cue of a sentence with no translation is the dictionary's gloss, never a row only the sentences
# gave nor one with fewer than three sentences
RULE_CUE_GLOSS = True
# fixes.md 18 source-note: the entry's name, a title and the links are out of the line under the exercise until the
# answer is given (`footnotes_before`; the full line stays `footnotes`)
RULE_NOTE_AFTER = True
# fixes.md 8 match-topic: no topic is named over a match
RULE_MATCH_NO_TOPIC = True
# fixes.md 8 match-topic: two pack synonyms, or two words that share a translation, are never in one match
RULE_MATCH_NO_SYNONYMS = True
# fixes.md 12 typed-meaning (A): on a typed word card ("Type the word", "Type the word for the picture") another
# form or a synonym of the word ("another word is wanted") is right
RULE_TYPED_CARD_NEAR_RIGHT = True
# fixes.md 12 typed-meaning (C): "Type the meaning" accepts the parts of the dictionary's gloss and a leading "to"
RULE_TYPED_MEANING_GLOSS = True
# fixes.md 12 typed-meaning (D): "Type the word for the picture" accepts the other words of the pack the pictogram
# shown stands for, and ARASAAC's keywords of it in the language
RULE_PICTURE_WORD_NAMES = True

# fixes.md 3 translit (b): the transliteration line prints a gap for a word reached by taking affixes off, not the
# sound of what was left (own_sound)
RULE_TRANSLIT_PEELED_GAP = True
# fixes.md 3 translit (b), its second half: a gap, not the lemma's sound, for a form the dictionary lists with no
# romanisation of its own (the evaluation's class B, 22.7 % of the flagged Persian words; not in its dry run)
RULE_TRANSLIT_LEMMA_GAP = True
# a0.8.3 readings: a word the dictionary leaves
# unread is read by the closed table of affix sounds (lib/wordsound.py affix_sound: می‌دهد mi-dahad, بيتها bayt-hā)
RULE_TRANSLIT_AFFIX_SOUNDS = True
# a0.8.7 (core's first plain read, fa-en 65): a form whose sound doubles a letter the text writes once (سرم serram, of
# سرّ) keeps no precedence: every sound of the word, its own and its stem's with the ending, weighed together
RULE_FA_UNWRITTEN_DOUBLE = True
# ... and, before the table, by the reading the analyzer gave it when the pack was assembled (the pack's `reading`)
RULE_TRANSLIT_PACK_READINGS = True
# a0.8.4 the Persian ezafe: where the sentence writes it -- a kasra at
# a word's end, ۀ, ه with the hamza above -- the line writes it after the word's own sound, -e, or -ye after a vowel
RULE_TRANSLIT_EZAFE_WRITTEN = True
# ... (B): and where the parser found it when the pack was assembled (the pack's `ezafe`; lib/wordezafe.py), the ی
# written after ا or و (صدای) taken for the ezafe's glide only there.  PARSED: the builder fills the pack's table;
RULE_TRANSLIT_EZAFE_PARSED = True
# SAID: the line says what the table holds.  OFF in a0.8.4: two fresh readers found more than one in ten of what the
# parse adds wrong (32 of 192; then, with the guards of lib/wordezafe.py, 28 of 186), so the table travels in the
# pack and the line does not read it yet.  ON in a0.8.5 (the seven points,
# A4, the owner's yes of 2026-12-21): said AS A GUESS, the word marked "guess" for the page to draw lighter, never inside
# a two-word dictionary entry (سیب زمینی), never between two names (wordezafe's guard at the build)
RULE_TRANSLIT_EZAFE_SAID = True
# a0.8.5: a word with more than one sound of its own form shows the
# most plausible (the studied entry's, the analyzer's by the sentence, most entries', the first entry's: wordsound
# choose), and the others are on the word; off: the word's one sound or a gap, as before
RULE_TRANSLIT_CHOICE = True
# ... (C, D): the spoken layer -- how a word is said where that differs from the written line (wordsound fa_spoken,
# ja_spoken, zh_tones; Arabic's pausal form against the full one)
RULE_TRANSLIT_SPOKEN = True
# a0.8.5, the seven points for Arabic: Arabic's line by its own rules
# (lib/wordarabic.py): particles, the page's marks, names, the article and the endings, the tā' marbūṭa and the elided
# article, every person's sound of a verb chosen by the sentence, a variety read by its own dictionary first
RULE_TRANSLIT_ARABIC = True
# a0.8.5, the seven points 1 and 2 (the owner, 2026-12-21: "implement the
# 7 recommendations"):
# A1 a sound counts only where it is the word's own: never the sound of the word the spoken pass read it as (توی
# printed `dar`, برایم `berān`, برنامه‌ریزی `rizi`), and the pair page counts the line's own gaps (unread_words)
RULE_TRANSLIT_OWN_FORM = True
# A2-A4 the ezafe by rule (EZAFE_RULES): a closed list of prepositions before a noun or a pronoun (بینِ ما), a longer
# dictionary entry's own ezafe (پشتِ سر of «پشت سر گذاشتن»), ه‌ی written; the parse's and the ی-glide's said as a GUESS
# (the word carries "guess" in translit_words, the page draws it lighter)
RULE_TRANSLIT_EZAFE_RULES = True
# a0.8.7 (the sound lane): with no parse and no pack's table (ezafe None: the line drawn live on a computer without the
# analyzer), a noun before a word the dictionary knows only as an adjective takes the ezafe, said as the parse's would
# be, a guess (lib/wordezafe.py adjective_ezafe: ketāb-e bozorg; never before a copula or a verb, havā sard ast)
RULE_TRANSLIT_EZAFE_ADJ = True
# A5 the text the line reads, mended one letter for one (mend_text): ك ي ى ە folded, the verb prefix and an ending
# written apart joined by a ZWNJ, a word the source split in two joined where sure; the builder stores it so
# (wordpack mend_texts) and the line mends what it is given
RULE_TRANSLIT_MEND = True
# A6 and the colloquial تو "in": a closed hand list of sounds (fa.lookup.json `line.sounds`); تو before a noun that is
# not a verb's subject is the preposition tu, and "you" is to
RULE_TRANSLIT_HAND_LIST = True
RULE_TRANSLIT_TU = True
MARK_COLOUR = "crimson"        # the word asked about in a meaning choice (a segmented colour run)


# ---------------------------------------------------------------- folding

def fold(word, code):
    """A word as the dictionary and the corpus index fold it."""
    import lookup                                              # noqa: E402  (heavy only on first use)
    L = languages.get_or_default(code)
    return lookup._fold(lookup._bare(word or "", L), L)


def found_in(typed, forms, code):
    """RECALL'S ONE MACHINE JUDGEMENT (a0.8.1, workstream 7): whether the card's word, in any of its `forms`, is in
    the sentence the person typed -- a whole word of it (folded as the door folds a typed answer), or for an unspaced
    language a run of it.  The form found, as the list gives it, or None.  The sentence as a whole is never judged."""
    L = languages.get_or_default(code)
    have = judge_fold(typed, code)
    if not have:
        return None
    padded = " %s " % have
    for f in forms:
        want = judge_fold(f, code)
        if want and ((" %s " % want) in padded if L.spaced else want in have):
            return f
    return None


def recall_ok(s):
    """A sentence recall may ask (workstream 7): one a person translated, directly, into the language of the glosses
    -- Tatoeba's direct translations, Wiktionary's examples, the person's own glossed chunks; never a translation
    through a third language, a sentence with no translation, nor a machine's reading."""
    return s is not None and s["source"] < PIVOT and bool(s.get("dst"))


def recall_usual(pack, key, cands):
    """The sentences of `cands` in which the word is the usual equivalent of the marked gloss word (fixes.md 25
    `recall`): filed under a translation (`trans`) of which the word has at least half as many sentences as the pack's
    word with the most.  A sentence filed under none marks no word, and is not one of them."""
    mine = {t: n or 0 for t, n in pack.execute("SELECT trans, n FROM trans WHERE key = ?", (key,))}
    best, out = {}, []
    for x in cands:
        t = x.get("trans")
        if not t or t not in mine:
            continue
        if t not in best:
            row = pack.execute("SELECT max(n) FROM trans WHERE trans = ?", (t,)).fetchone()
            best[t] = (row[0] or 0) if row else 0
        if best[t] and mine[t] * 2 >= best[t]:
            out.append(x)
    return out


def fold_text(text, code):
    """A phrase or a sentence folded word by word, so that a typed sentence and
    a stored one compare whatever their punctuation and spacing.  An unspaced
    language (Japanese, Chinese) is compared with its spaces taken out, since a
    learner may type them or not."""
    import lookup                                              # noqa: E402
    L = languages.get_or_default(code)
    words = [lookup._fold(lookup._bare(w, L), L) for w in (text or "").split()]
    words = [w for w in words if w]
    return ("" if not L.spaced else " ").join(words)


# ---------------------------------------------------------------- the keyboard and the spelling (fixes.md 13 fold)

# fixes.md 13 fold: the keyboard variants of a letter are one answer on both sides of a typed answer (judge_fold)
RULE_FOLD_KEYBOARD = True
# fixes.md 13 fold: an answer right but for its accents, hamza seats, ة, ى, the nukta or ı is "right, mind the
# spelling" (judge_detail's `spelling`), not "one letter off" or wrong
RULE_FOLD_SPELLING = True

# ONE TABLE PER LANGUAGE, by the language's code (a variety, ar.egy, takes its language's): what a keyboard writes
# for the letter the answer has, folded on both sides after the dictionary's fold (lowercase already).  Every
# language also gets NFKC (a full-width ｃａｎｅ is cane, half-width kana are kana) and one apostrophe.
APOSTROPHES = {"\u2019": "'", "\u2018": "'", "\u02bc": "'", "\u02b9": "'", "`": "'", "\u00b4": "'"}
KEYBOARD = {
    # the Arabic keyboard's yeh, alef maksura and kaf for Persian's ی and ک (382 of 382 such answers refused)
    "fa": {"\u064a": "\u06cc", "\u0649": "\u06cc", "\u0643": "\u06a9", "\u06c0": "\u0647\u0654"},
    # the Persian keyboard's ی and ک for Arabic's ي and ك
    "ar": {"\u06cc": "\u064a", "\u06a9": "\u0643"},
    # ae, oe, ue for a keyboard with no umlaut (145 of 145 refused); ß is ss in the dictionary's fold already
    "de": {"\u00e4": "ae", "\u00f6": "oe", "\u00fc": "ue"},
    "fr": {"\u0153": "oe", "\u00e6": "ae"},
}
# what is "right, mind the spelling": compared after KEYBOARD, on top of it
SPELLING = {
    # the hamza's seats, ة and ى (Arabic 212 of 216 ة typed ه refused; hamza seats 132 of 137)
    "ar": {"\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627",
           "\u0624": "\u0648", "\u0626": "\u064a", "\u0621": "", "\u0629": "\u0647", "\u0649": "\u064a",
           "\u0654": "", "\u0655": ""},
    "fa": {"\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0624": "\u0648",
           "\u0626": "\u06cc", "\u0621": "", "\u0629": "\u0647", "\u0654": ""},
    # the nukta (क़ ख़ ग़ ज़ फ़ ड़ ढ़ are written with or without it)
    "hi": {"\u093c": ""},
    # the dotless ı for i, and the language's accents (ğ ş ç ö ü) below
    "tr": {"\u0131": "i"},
}
# the languages whose accents are spelling, taken off (NFD, the combining marks dropped) when SPELLING compares:
# accents left out were refused in French 270 of 282, Spanish 182 of 195, Catalan 234 of 234
ACCENTED = {"fr", "es", "ca", "it", "de", "tr", "en"}


def _base(code):
    return (code or "").split(".")[0]


def judge_fold(text, code):
    """A typed answer, or an accepted one, folded as `judge` compares them: the dictionary's fold (fold_text), then,
    with RULE_FOLD_KEYBOARD, full-width forms and the apostrophes, and the language's KEYBOARD table."""
    text = unicodedata.normalize("NFKC", text or "") if RULE_FOLD_KEYBOARD else (text or "")
    t = fold_text(text, code)
    if not RULE_FOLD_KEYBOARD or not t:
        return t
    t = "".join(APOSTROPHES.get(ch, ch) for ch in t)
    table = KEYBOARD.get(_base(code))
    if table:
        t = "".join(table.get(ch, ch) for ch in t)
    return t


def spelling_fold(text, code):
    """A typed or accepted answer folded with what SPELLING calls spelling taken off: the dictionary's fold, the
    language's SPELLING table, the accents of a language in ACCENTED, and then judge_fold's keyboard tables -- so
    German's bose meets böse (bose) while boese is right before this is asked."""
    base = _base(code)
    t = unicodedata.normalize("NFD", fold_text(unicodedata.normalize("NFKC", text or ""), code))
    table = SPELLING.get(base) or {}
    t = "".join(table.get(ch, ch) for ch in t)
    if base in ACCENTED:
        t = "".join(ch for ch in t if not unicodedata.category(ch).startswith("M"))
    t = unicodedata.normalize("NFC", t)
    if not RULE_FOLD_KEYBOARD:
        return t
    t = "".join(APOSTROPHES.get(ch, ch) for ch in t)
    kb = KEYBOARD.get(base) or {}
    return "".join(kb.get(ch, ch) for ch in t)


def kana_of(text, code):
    """The kana of a Japanese answer as a learner types it with no kanji (fixes.md 13 `fold`: 521 of 742 such answers
    were refused): lib/words.py's reading of each piece, a kana piece as written; "" for another language, where the
    analyzer is not here (a device), or where a piece with a kanji has no reading.  Tests replace this."""
    L = languages.get_or_default(code)
    if not L.reading_label or not text:
        return ""
    try:
        import words as wordcut                                  # noqa: E402
        if not wordcut.available(L.code):
            return ""
        pairs = wordcut.propose(text, L.code)
    except Exception:                                            # a reading is a help, never a fault
        return ""
    out = ""
    for surface, reading in pairs or ():
        if not reading and any(_script(ch) == "CJK" for ch in surface):
            return ""
        out += reading or surface
    return out if out != text else ""


def script_twins(pack, key, answer, code):
    """The answer written another way a keyboard gives (fixes.md 13 `fold`, RULE_FOLD_KEYBOARD), accepted as it is:
    Chinese, its spelling in the other script -- a Chinese pack's forms of a word are the dictionary's Simplified and
    variant rows, never an inflection, so a form of the answer's length is the answer in another script (516 of 535
    were "another word is wanted"); Japanese, the kana of its reading (kana_of).  Folded, as `accept` is."""
    if not RULE_FOLD_KEYBOARD or not answer:
        return []
    base = _base(code)
    out = []
    if base == "zh" and pack is not None:
        out = [f for f in sorted(_forms(pack, key)) if len(f) == len(answer) and f != answer
               and any(_script(ch) == "CJK" for ch in f)]
    elif base == "ja":
        k = kana_of(answer, code)
        out = [k] if k else []
    return [fold(f, code) for f in out]


# fixes.md 15 spoken-near: a typed spoken form of a written answer, or the written form of a spoken one, is "another
# word is wanted" (a second try), not one letter off or wrong
RULE_SPOKEN_NEAR = True
# THE TURKISH SPOKEN PRESENT (fixes.md 15): -iyorum said and typed -iyom, -iyorsun -iyon, -iyoruz -iyoz, -iyor -iyo
# before anything else.  Both sides are brought to the spoken form and compared.
_TR_YOR = ((re.compile(r"yorsunuz"), "yonuz"), (re.compile(r"yorsun"), "yon"), (re.compile(r"yorum"), "yom"),
           (re.compile(r"yoruz"), "yoz"), (re.compile(r"yor"), "yo"))


def _tr_spoken(w):
    for pat, rep in _TR_YOR:
        w = pat.sub(rep, w)
    return w


def spoken_formal(word, code):
    """The written forms a spoken word stands for, folded as judge_fold folds (fixes.md 15): Persian, from its tables
    (lib/lang/fa.spoken.words.tsv, a word's row; lib/lang/fa.spoken.verbs.tsv through lib/spokenverb.py, a verb's
    forms) -- the same tables the reader's spoken pass reads; {} for a language with no such tables."""
    import lookup                                              # noqa: E402
    L = languages.get_or_default(code)
    try:
        import spoken as spoken_module                         # noqa: E402
        R = spoken_module.rules(lookup, L)
    except Exception:                                          # noqa: BLE001 -- the tables are a help, never a fault
        R = None
    if R is None:
        return set()
    key = lookup._fold(lookup._bare(word or "", L), L)
    out = set()
    for row in R.words.get(key, ()):
        if row.kind in ("word", "phrase"):
            out.add(judge_fold(row.formal, code))
    if R.verbs is not None:
        try:
            out |= {judge_fold(vf.formal, code) for vf in R.verbs.analyze(word)}
        except Exception:                                      # noqa: BLE001
            pass
    out.discard("")
    return out


def spoken_twin(typed, answers, code):
    """Is `typed` the spoken twin of one of `answers`, or the written twin of a spoken one (fixes.md 15)?  Persian by
    its tables (spoken_formal), Turkish by the rule for -yor; no other language has either."""
    if not RULE_SPOKEN_NEAR or not typed:
        return False
    base = _base(code)
    t = judge_fold(typed, code)
    acc = [judge_fold(a, code) for a in answers if a]
    if base == "tr":
        return any(a != t and _tr_spoken(a) == _tr_spoken(t) for a in acc)
    if base == "fa":
        if acc and spoken_formal(t, code) & set(acc):
            return True
        return any(t in spoken_formal(a, code) for a in acc)
    return False


def _edits1(a, b):
    """Whether a and b are exactly one edit apart (insert, delete, change, swap)."""
    if a == b:
        return False
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diff = [i for i in range(la) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] \
            and a[diff[1]] == b[diff[0]]
    if la > lb:
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


# THE MARKER'S BOUND (a0.8.3, after the second measurement of the Words fixes): what one request to the doors that mark
# an exercise carries -- /words/api/judge's `accept` and `near` together, and recall's `forms` (/words/api/found).  The
# doors refuse more (lib/wordspage.py, through judge_fits); make() never puts more in an exercise (judge_bound).  That
# is the one invariant, tested in tests/test_wordgen_a083.py (JudgeBound) and tests/smart/fn/words-routes.py.  It was 50
# accepted and 200 near at the door, which rule (A) of fixes.md 12 outgrew (a typed word card takes every form and
# synonym).  Sized from the a0.8.3 packs of the fifteen measured pairs: the longest lists were Turkish word cards
# (1,362 answers with a synonym's forms, 27.8 KB) and a Turkish verb's own 941 forms -- the bound is about twice the
# count and four times the bytes.  Marking an answer against 3,000 takes 14 to 42 ms on this computer (Persian the
# slowest: its spoken twins are looked up for each), so the bound stays a bound.
JUDGE_MAX_ANSWERS = 3000        # entries of `accept` and `near` together; recall's `forms`
JUDGE_MAX_BYTES = 128 * 1024    # their UTF-8 bytes, together
JUDGE_MAX_TYPED = 500           # characters of the typed answer (as in a0.8.2)


def _utf8(s):
    return len(str(s).encode("utf-8"))


def judge_fits(accept, near, typed=""):
    """Whether one request to the judge door is within the marker's bound (JUDGE_MAX_*): what the door takes."""
    if len(typed) > JUDGE_MAX_TYPED or len(accept) + len(near) > JUDGE_MAX_ANSWERS:
        return False
    return sum(_utf8(x) for x in accept) + sum(_utf8(x) for x in near) <= JUDGE_MAX_BYTES


def judge_bound(ex):
    """The exercise, its `accept`, `near` and recall's `forms` within the marker's bound (judge_fits).  What is right
    comes first: `accept` keeps its order and its first (the answer) whatever it weighs, and `near` has what room is
    left -- a word cut from it is "wrong" instead of "try again".  No measured pack comes near the bound: the cut is the
    guarantee that a card is always marked, never a rule that shapes an exercise."""
    if not ex:
        return ex
    acc, nr = list(ex.get("accept") or []), list(ex.get("near") or [])
    if not judge_fits(acc, nr):
        kept, used = {"accept": [], "near": []}, 0
        for name, items in (("accept", acc), ("near", nr)):
            for x in items:
                b = _utf8(x)
                if (kept["accept"] or name == "near") and (len(kept["accept"]) + len(kept["near"]) >= JUDGE_MAX_ANSWERS
                                                           or used + b > JUDGE_MAX_BYTES):
                    break
                kept[name].append(x)
                used += b
        ex["accept"], ex["near"] = kept["accept"], kept["near"]
    rc = ex.get("recall")
    if isinstance(rc, dict) and len(rc.get("forms") or ()) > JUDGE_MAX_ANSWERS:
        rc["forms"] = rc["forms"][:JUDGE_MAX_ANSWERS]
    return ex


def judge(code, accept, near, typed):
    """right | typo | near | wrong for what the learner typed (judge_detail's verdict: an answer right but for its
    spelling is "right" here, as the a0.8.2 study page reads it)."""
    return judge_detail(code, accept, near, typed)["verdict"]


def judge_detail(code, accept, near, typed):
    """{"verdict": "right"|"typo"|"near"|"wrong", "spelling": bool[, "spoken": True]} for what the learner typed.

    Both sides are folded as the dictionary folds a word, so Persian's joiner,
    Arabic's vowel marks, a capital at the start or Turkish's dotted capital do
    not make a right answer wrong; and as a keyboard writes it (KEYBOARD, fixes.md 13 `fold`): the Arabic ي and ك of
    a Persian word, a full-width letter, the other apostrophe, German's ae for ä are the same answer.  A typo is one
    edit from a right answer (and the answer is at least three letters, else one edit is another word): it is shown
    as such and counted as wrong.  `near` holds the other words that would also fit -- a synonym, another form of
    the word -- and asks for another try.

    "spelling" (SPELLING, RULE_FOLD_SPELLING): right but for an accent, a hamza's seat, ة for ه, ى for ي, the nukta
    or Turkish's dotless ı -- spelling a course may want to teach.  The verdict is then "right" (it counts as right)
    and `spelling` is true: the page says "right, mind the spelling" and shows the answer as written.  A spoken twin
    (spoken_twin) is "near" with `spoken` true: the same word as it is said, which the page asks to be typed as it is
    written -- never "another word"."""
    out = {"verdict": "wrong", "spelling": False}
    t = judge_fold(typed, code)
    if not t:
        return out
    acc = {judge_fold(a, code) for a in accept or () if a}
    if t in acc:
        out["verdict"] = "right"
        return out
    nr = {judge_fold(a, code) for a in near or () if a}
    if t in nr:
        out["verdict"] = "near"
        return out
    if RULE_FOLD_SPELLING:
        st = spelling_fold(typed, code)
        if st in {spelling_fold(a, code) for a in accept or () if a}:
            out.update(verdict="right", spelling=True)
            return out
        if st in {spelling_fold(a, code) for a in near or () if a}:
            out["verdict"] = "near"
            return out
    if spoken_twin(typed, list(accept or ()), code):
        # "spoken": the same word as it is said, not another word (the phase-2 review's A 2): the page says so
        out.update(verdict="near", spoken=True)
        return out
    if any(len(a) >= 3 and _edits1(t, a) for a in acc):
        out["verdict"] = "typo"
    return out


# ---------------------------------------------------------------- the dialect

_UNSAFE = str.maketrans({"[": "(", "]": ")", "{": "(", "}": ")", "\n": " ", "\r": " ", "\t": " "})


def _clean(text):
    """Text of a sentence made safe for a field: no brackets a mark would read
    as its own, no line breaks (a field is one line)."""
    return re.sub(r"\s+", " ", (text or "").translate(_UNSAFE)).strip()


def _part(text):
    """A piece of a sentence round a blank: cleaned like _clean, its edge spaces kept."""
    return re.sub(r"\s+", " ", (text or "").translate(_UNSAFE))


def _tl(text):
    return "[%s]{tl}" % _clean(text)


def _asked(word):
    """The word a prompt asks about, marked as the meaning choice marks it: in colour, inside one
    target-language run (markdown/exlex/segcolour.py) -- the same in every language, where bold is
    not read inside a right-to-left run and a Latin word stood plain in its English question."""
    return "[[[%s]{%s}]]" % (_clean(word), MARK_COLOUR)


def _gl(text, G):
    """Gloss-language text: marked right-to-left where the gloss language is."""
    text = _clean(text)
    return "[%s]{rtl}" % text if G.rtl and text else text


def _hit_at(dst, hit, gloss_code):
    """Where the word that matched the target word stands in the gloss sentence
    (already cleaned), as (start, end), or None."""
    G = languages.get_or_default(gloss_code)
    want = fold(hit, gloss_code)
    if not hit or not want:
        return None
    if not G.spaced:
        i = dst.find(hit)
        return None if i < 0 else (i, i + len(hit))
    for m in re.finditer(r"\S+", dst):
        tok = m.group(0)
        if fold(tok, gloss_code) == want:
            core = tok.strip(".,;:!?\"'«»“”()¿¡،؛؟。、")
            j = m.start() + tok.find(core)
            return (j, j + len(core))
    return None


def _bold_hit(dst, hit, gloss_code):
    """The gloss sentence with the word that matched the target word in bold."""
    dst = _clean(dst)
    at = _hit_at(dst, hit, gloss_code)
    if not at:
        return dst
    return dst[:at[0]] + "**" + dst[at[0]:at[1]] + "**" + dst[at[1]:]


def _glossline(dst, hit, G):
    """The gloss sentence as a prompt shows it, the matched word highlighted
    when `hit` is given.  A right-to-left gloss is one {rtl} run, where bold is
    not read: its word is coloured inside one segmented colour run instead
    (markdown/exlex/segcolour.py), as a meaning choice colours the target word,
    so the line keeps its own order and the hint is shown, not hidden behind
    the Hint button (which would rate the answer Hard)."""
    if not dst:
        return ""
    if not hit:
        return _gl(dst, G)
    if not G.rtl:
        return _bold_hit(dst, hit, G.code)
    line = _clean(dst)
    at = _hit_at(line, hit, G.code)
    if not at:
        return _gl(line, G)
    return "[[%s[%s]{%s}%s]]" % (line[:at[0]], line[at[0]:at[1]], MARK_COLOUR, line[at[1]:])


# ---------------------------------------------------------------- the types of exercise (a0.8.1, workstream 6)

# EVERY TYPE THE DOOR DRAWS, AS A LEARNER TELLS THEM APART: a form asked the other way round, or by a picture, is a
# type of its own.  (id, name, what it is) in the order the pair's page lists them.
TYPES = (
    ("meaning", "Choose the meaning", "a word in colour in its sentence; pick what it means from four"),
    ("bank", "Choose the missing word", "a sentence with a gap; pick the word from four"),
    ("typed", "Type the missing word", "a sentence with a gap; type the word"),
    ("build", "Build the sentence", "the translation; put the sentence's words in order"),
    ("whole", "Translate the whole sentence", "the translation; type the whole sentence"),
    ("word", "The word from its meaning", "the meaning alone; type the word, or recall it on a flip card"),
    ("word_meaning", "The meaning of a word", "the word alone; type its meaning, or recall it on a flip card"),
    ("picture_word", "The word for a picture", "a pictogram; type the word, or recall it on a flip card"),
    ("picture_choice", "Choose the picture", "a word; pick its pictogram from four"),
    ("picture_name", "Choose the word for a picture", "a pictogram; pick its word from four"),
    # a0.8.1, lane F (workstream 11): several words met already, of one topic, matched at once.  Not a step of any
    # word's ladder: drawn now and then in place of a word's own exercise, never the only way a word is asked
    ("match", "Match", "about four words you have met, of one topic; match each with its meaning"),
    ("match_pictures", "Match with pictures", "about four words you have met, of one topic; match each with its "
                                              "pictogram"),
)
TYPE_IDS = tuple(t[0] for t in TYPES)
MATCH_TYPES = ("match", "match_pictures")
LADDER_IDS = tuple(t for t in TYPE_IDS if t not in MATCH_TYPES)
MATCH_N = 4                   # the words of a match: the card's and three others
MATCH_SHARE = 0.2             # how often a word met already is asked in a match instead of its own exercise
# what each type is drawn as: (form, direction, the picture choice's way round)
TYPE_FORMS = {"bank": (1, "production", None), "typed": (2, "production", None), "build": (3, "production", None),
              "whole": (4, "production", None), "meaning": (5, "comprehension", None),
              "word": (6, "production", None), "word_meaning": (6, "comprehension", None),
              "picture_word": (7, "production", None), "picture_choice": (8, "comprehension", True),
              "picture_name": (8, "comprehension", False)}
# THE NEAREST TYPE, for a word whose exercise would have been of an unticked one: the same thing asked in a
# sentence first (the easier before the harder where the ladder has one), then the same way round without one,
# then the rest
NEAREST = {
    "bank": ("typed", "meaning", "build", "whole", "picture_name", "word", "picture_choice", "word_meaning",
             "picture_word"),
    "typed": ("bank", "whole", "build", "meaning", "word", "picture_word", "word_meaning", "picture_name",
              "picture_choice"),
    "build": ("whole", "typed", "bank", "meaning", "word", "picture_word", "word_meaning", "picture_name",
              "picture_choice"),
    "whole": ("build", "typed", "bank", "meaning", "word", "picture_word", "word_meaning", "picture_name",
              "picture_choice"),
    "meaning": ("bank", "picture_choice", "word_meaning", "typed", "picture_name", "build", "whole", "word",
                "picture_word"),
    "word": ("word_meaning", "picture_word", "typed", "bank", "whole", "build", "meaning", "picture_name",
             "picture_choice"),
    "word_meaning": ("word", "meaning", "picture_choice", "picture_name", "bank", "typed", "picture_word", "build",
                     "whole"),
    "picture_word": ("picture_name", "word", "picture_choice", "word_meaning", "typed", "bank", "meaning", "build",
                     "whole"),
    "picture_choice": ("picture_name", "picture_word", "meaning", "word_meaning", "bank", "word", "typed", "build",
                       "whole"),
    "picture_name": ("picture_choice", "picture_word", "bank", "word", "meaning", "word_meaning", "typed", "build",
                     "whole"),
}


def types_off(cfg):
    """The types a pair does not use: those the person unticked (`types_off`), and build the sentence and the whole
    sentence where their own settings (`build_sentence`, `full_sentence`, the menu's two rows) are off."""
    off = {t for t in (cfg.get("types_off") or ()) if t in TYPE_IDS}
    if not cfg.get("build_sentence"):
        off.add("build")
    if not cfg.get("full_sentence", True):
        off.add("whole")
    return off


def type_of(form, direction, variant8=None):
    """The type an exercise of `form` is, as the menu names it."""
    if form == 6:
        return "word" if direction == "production" else "word_meaning"
    if form == 8:
        return "picture_choice" if variant8 else "picture_name"
    return {1: "bank", 2: "typed", 3: "build", 4: "whole", 5: "meaning", 7: "picture_word"}.get(form)


def _can(s, cands, trans, added, fb, typed, pack, code, alone_meanings, pic, one_pic, strict=False):
    """Which types this word can be asked in, from what it has: a sentence, a translated one (built or typed whole),
    a meaning a sentence carries, a meaning alone, a picture."""
    whole_ok = s is not None and s["source"] < PIVOT and bool(s["dst"])
    return {"bank": s is not None, "typed": s is not None and typed,
            "build": whole_ok and 2 <= len(build_pieces(pack, code, s["src"])) <= BUILD_MAX_WORDS,
            "whole": typed and whole_ok and bool(s["whole"]),
            "meaning": s is not None and any(_meaning_here(x, trans, added, fb, strict) is not None for x in cands),
            "word": bool(alone_meanings), "word_meaning": bool(alone_meanings), "picture_word": bool(pic),
            "picture_choice": bool(pic and one_pic), "picture_name": bool(pic and one_pic)}


def _strict(pack):
    """Was the pack built by the rules that keep each sentence to the meaning its translation gives (meta `rules`
    >= 1, wordpack.PACK_RULES; lane C of a0.8.1)?  Read here from the pack's own meta, not through lib/wordpack.py,
    which a device generating an exercise does not need."""
    if pack is None:
        return False
    try:
        row = pack.execute("SELECT value FROM meta WHERE key = 'rules'").fetchone()
        return int(row[0]) >= 1 if row and row[0] else False
    except (Exception,):                                       # noqa: BLE001 -- a pack of no rules reads as older
        return False


def pieces_of(pack, s):
    """EVERY PIECE OF THE CARD'S WORD IN ITS SENTENCE, [(at, len)] in `src` order (the builder's `span` table, the
    contract of docs/words.md "Which words of a sentence are the card's"): دوستت and دارم of دوستت دارم, "ruft" and
    "an" of "ruft seine Mutter an".  A sentence with no rows, one typed by the learner and every sentence of a pack
    built before the table is its one piece (`at`, `len`).  Read here as lib/wordpack.py spans() reads it."""
    if s is None:
        return []
    one = [(int(s["at"] or 0), int(s["len"] or 0))]
    if isinstance(s.get("mine"), dict) and s["mine"].get("pieces"):
        # a sentence of his (lib/wordsentences.py): the pieces he saw lit, a prefix written apart with its verb
        return sorted((int(a), int(n)) for a, n in s["mine"]["pieces"])
    if pack is None or not s.get("id"):
        return one
    try:
        got = [(int(a), int(n)) for a, n in pack.execute("SELECT at, len FROM span WHERE sent = ? ORDER BY at",
                                                         (s["id"],))]
    except Exception:                                          # noqa: BLE001 -- a pack before the table
        got = []
    return got or one


def _gaps(s, pieces):
    """The places a cloze blanks: the card's place (`at`, `len`: the whole expression where its words stand
    together, دوستت دارم) and every piece that stands outside it ("an" of "rufe dich morgen an"), in order.  A
    compound is one thing: every piece of it is a gap, never one left in view to give the rest away."""
    at, n = int(s["at"] or 0), int(s["len"] or 0)
    out = [(at, n)] + [(a, m) for a, m in pieces if a + m <= at or a >= at + n]
    return sorted(set(out))


def sentence_view(s, code, pieces=None):
    """THE SENTENCE IN THE LANGUAGE LEARNED, AS THE STUDY PAGE SETS IT IN A BLOCK OF ITS OWN (a0.8.1, workstream 4):
    {"text", "lang", "dir", "marks": [[start, length], ...]} -- the sentence as the exercise writes it (cleaned as
    a field is), and the spans of it that are the card's word.  A LIST OF SPANS, not one: the word of a compound
    (a verb written in two pieces) is several -- `pieces`, [(at, len)] in `src` (pieces_of) -- and the page draws
    every span the same way (words.js markedSentence).  Positions count UTF-16 code units, as the page's strings
    do."""
    src = s["src"] or ""
    at, n = int(s["at"] or 0), int(s["len"] or 0)
    pieces = sorted(p for p in (pieces or [(at, n)]) if p[1] > 0)
    L = languages.get_or_default(code)

    def u16(t):
        return len(t.encode("utf-16-le")) // 2
    if not pieces:
        return {"text": _clean(src), "lang": L.code, "dir": L.dir, "marks": []}
    # the text between the pieces cleaned as a field is (its edge spaces kept), each piece as a word is
    text, marks, end = "", [], 0
    for k, (a, m) in enumerate(pieces):
        a = max(a, end)
        gap = _part(src[end:a])
        text += gap.lstrip() if k == 0 else gap
        word = _clean(src[a:a + m])
        if word:
            marks.append([u16(text), u16(word)])
        text += word
        end = max(end, a + m)
    text += _part(src[end:]).rstrip()
    return {"text": text, "lang": L.code, "dir": L.dir, "marks": marks}


def marked_run(view):
    """The sentence as one target-language run with every span of the card's word in colour (a segmented colour
    run, `[[before[word]{crimson}after]]`): the meaning choice's sentence.  ONE FUNCTION FOR THE MARKING, over the
    view's list of spans, so a word of several pieces is coloured in each."""
    text, out, end = view["text"], [], 0
    u = text.encode("utf-16-le")

    def cut(a, b):
        return u[a * 2:b * 2].decode("utf-16-le")
    for at, n in sorted(view["marks"]):
        out.append(cut(end, at))
        out.append("[%s]{%s}" % (cut(at, at + n), MARK_COLOUR))
        end = at + n
    out.append(cut(end, len(u) // 2))
    return "[[%s]]" % "".join(out)


def translation_of(s, gloss):
    """The whole sentence's translation as a person wrote it, shown after the answer (a0.8.1, workstream 4), or
    None: a sentence with no translation (source 5) has none, and nothing else stands in for it.  A pivoted pair's
    translation is shown as the door shows it everywhere, plainly; the ⓘ sheet says it came through a third
    language."""
    dst = _clean(s.get("dst") or "")
    if not dst or s.get("source") == SOLO:
        return None
    G = languages.get_or_default(gloss)
    return {"text": dst, "lang": G.code, "dir": G.dir}


# WHAT AN EXERCISE ASKS, said over it in place of the renderer's subtype name ("Fill the blanks" over a
# question with no blank was wrong): one label a form, and a card says which way it goes
LABELS = {1: "Choose the missing word", 2: "Type the missing word", 3: "Build the sentence",
          4: "Translate the sentence", 5: "Choose the meaning", 9: "Recall the sentence"}


def label_of(ex):
    """The words over an exercise (the study page puts them in the renderer's kicker)."""
    form, md = ex.get("form"), ex.get("markdown") or ""
    if form in LABELS:
        return LABELS[form]
    flip = md.startswith(":::exercise flashcard")
    if form == 6:
        if flip:
            return "Recall the word" if "direction: reverse" in md else "Recall the meaning"
        return "Type the meaning" if ex.get("direction") == "comprehension" else "Type the word"
    if form == 7:
        return "Name the picture" if flip else "Type the word for the picture"
    if form == 8:
        return "Choose the picture" if "![" in md else "Choose the word for the picture"
    if form == 10:
        return "Match the pictures" if "![" in md else "Match the meanings"
    return ""


# CHOICES THAT GIVE NOTHING AWAY BY THEIR LOOK: no option ends in a full stop the others lack (a
# meaning the sentences gave as "bread."), and none is the one capitalised among lower-case ones
# ("Grandmother" beside "cat" and "dog").  An acronym, a single letter and a language whose nouns
# are written with a capital (German) keep their case.
_END_PUNCT = ".,;:!?\u3002\uff0e\uff01\uff1f\u061f\u060c\u061b\u0964\u2026"
CAPITAL_NOUNS = {"de"}


def tidy_options(values, code):
    """The options of a bank or a choice, as one set: end punctuation off each, and a capital
    lowered where most options start lower-case.  Values that are not text (a pictogram's id) pass."""
    out = [v.rstrip(_END_PUNCT).rstrip() or v if isinstance(v, str) else v for v in values]
    words = [v for v in out if isinstance(v, str) and v[:1].isalpha()]
    lower = [v for v in words if v[:1].islower()]
    if languages.get_or_default(code).code.split(".")[0] in CAPITAL_NOUNS or len(lower) * 2 < len(words):
        return out
    return [v[:1].lower() + v[1:] if isinstance(v, str) and len(v) > 1 and v[:1].isupper() and v[1:2].islower()
            else v for v in out]


def _block(subtype, fields, rows=()):
    lines = [":::exercise " + subtype]
    lines += ["%s: %s" % (k, v) for k, v in fields if v not in (None, "")]
    lines += list(rows)
    lines.append(":::")
    return "\n".join(lines)


# ---------------------------------------------------------------- the pack

def _register(pack, key):
    """{trans: (tags, every)} of a word from the pack's table `register` (fixes.md 29; wordpack RULE_REGISTER_TAGS:
    trans '' is the word itself, from its own language's dictionary; a translation row's, from the gloss language's;
    `every` 1 where every sense is tagged).  {} for a pack without the table (a0.8.2's)."""
    return {t: v[:2] for t, v in _register_shares(pack, key).items()}


def _register_shares(pack, key):
    """{trans: (tags, every, share, own)}: _register's, with the share of the senses tagged BLOCKED_TAGS (`share`)
    and whether the row's own sense line is so tagged (`own`: 1, 0, -1 not known); None for both in a pack built
    before the columns."""
    try:
        return {t: (tags or "", every or 0, float(share or 0), own) for t, tags, every, share, own in
                pack.execute("SELECT trans, tags, every, share, own FROM register WHERE key = ?", (key,))}
    except Exception:                                          # noqa: BLE001 -- no column, or no table
        pass
    try:
        return {t: (tags or "", every or 0, float(share or 0), None) for t, tags, every, share in
                pack.execute("SELECT trans, tags, every, share FROM register WHERE key = ?", (key,))}
    except Exception:                                          # noqa: BLE001 -- no column, or no table
        pass
    try:
        return {t: (tags or "", every or 0, None, None) for t, tags, every in
                pack.execute("SELECT trans, tags, every FROM register WHERE key = ?", (key,))}
    except Exception:                                          # noqa: BLE001 -- no table: today's behaviour
        return {}


def _word(pack, key):
    r = pack.execute("SELECT key, head, pos, rank, level, multi, gloss, nsent FROM word WHERE key = ?",
                     (key,)).fetchone()
    if not r:
        return None
    out = dict(zip(("key", "head", "pos", "rank", "level", "multi", "gloss", "nsent"), r))
    # the word's own register (fixes.md 29): its tags, and whether every sense has one
    out["register"] = _register(pack, key).get("", ("", 0))
    return out


def _trans(pack, key):
    # IN THE ORDER THE PACK WROTE THEM, its main translation first: the builder orders a word's
    # translations by its wider sample and puts a common word's dictionary gloss first (wordpack
    # lead_with_gloss: und is "and" though fewer kept sentences say "and" than "between").
    # `register` (fixes.md 29): the gloss language's dictionary's tags of the row's word, and whether every sense has
    reg = _register_shares(pack, key)
    got = [dict(zip(("trans", "shown", "n", "dict_sense", "split"), r), register=reg.get(r[0], ("", 0, None, 0))[:2],
                tagged_share=reg.get(r[0], ("", 0, None, 0))[2], own_sense=reg.get(r[0], ("", 0, None, 0))[3])
           for r in pack.execute(
               "SELECT trans, shown, n, dict_sense, split FROM trans WHERE key = ? ORDER BY rowid", (key,))]
    return _fixes().rows(pack, key, got)


def _fixes():
    """The person's corrected meanings (a0.8.11, lib/wordfixes.py), which an open pack carries."""
    import wordfixes                                           # noqa: E402
    return wordfixes


def unit_map(pack, key):
    """{trans: the leading trans of its unit} of a word (a0.8.5, the pack's `meaning`): a translation reviewed with
    others of its unit points to the one the unit is named by; one in the word's own unit is not listed.  A pack
    built before has no such table: {} (each `split` row is a unit of its own, as before)."""
    if pack is None:
        return {}
    try:                       # asked every time: a cache by the connection's id() outlived a closed connection
        return {t: u for t, u in pack.execute("SELECT trans, unit FROM meaning WHERE key = ? AND unit != ''", (key,))}
    except sqlite3.OperationalError:
        return {}


def unit_pos(pack, unit):
    """THE PART OF SPEECH A CARD SAYS (a0.8.5, the seven points B): "noun", "verb" ... -- the dictionary's label of a
    unit's meanings, said only where the word's units are of different parts of speech (pesce|fish and pescare's
    unit, a noun and a verb): a word of one part of speech says nothing.  From the pack's `meaning` rows and their
    entries (`dentry.pos`); a bridged pair's meanings have no entry, so its cards say nothing.  "" otherwise."""
    if pack is None or not unit:
        return ""
    key, _, trans = unit.partition("|")
    try:
        split = {t for (t,) in pack.execute("SELECT trans FROM trans WHERE key = ? AND split = 1", (key,))}
        pos_of = {e: (p or "").lower() for e, p in pack.execute("SELECT entry, pos FROM dentry WHERE key = ?", (key,))}
        rows = list(pack.execute("SELECT trans, entry, unit FROM meaning WHERE key = ?", (key,)))
    except sqlite3.OperationalError:
        return ""
    by = {}
    for t, e, u in rows:
        lead = u or (t if t in split else "")
        p = pos_of.get(e, "") if e is not None and e >= 0 else ""
        if p:
            by.setdefault(lead, set()).add(p)
    mine = by.get(trans, set())                                  # the unit `word|trans`, or the whole word's ("")
    kinds = {next(iter(v)) for v in by.values() if len(v) == 1}
    if len(mine) != 1 or len(kinds) < 2:
        return ""
    return next(iter(mine))


def members_of(units, trans):
    """The translations a unit named by `trans` reviews: itself and those whose unit it leads."""
    return {trans} | {t for t, u in (units or {}).items() if u == trans}


def entries(pack, key):
    """The dictionary's entries of a word, as the pack keeps them (a0.8.5, the meanings brief G): [{"entry", "head",
    "sound", "pos", "parts", "lines": [{"t", "tags", "stale"?, "aux"?}], "said", "words"}] in the dictionary's order;
    and, per meaning of the word, where it comes from: {"meanings": [{"trans", "shown", "entry", "line", "via",
    "unit", "kind", "n"}]}.  -> {"entries": [...], "meanings": [...]}, both empty for a pack built before (no table)."""
    out = {"entries": [], "meanings": []}
    if pack is None:
        return out
    try:
        rows = pack.execute("SELECT entry, nth, head, sound, pos, parts, lines, said, words FROM dentry WHERE key = ? "
                            "ORDER BY nth", (key,)).fetchall()
    except Exception:                                          # noqa: BLE001 -- a pack built before a0.8.5
        return out
    try:                                                       # a list of sounds' (a0.8.5): whose sound it is
        sfrom = {e: s for e, s in pack.execute("SELECT entry, source FROM dsound WHERE key = ?", (key,))}
    except Exception:                                          # noqa: BLE001 -- a pack built before it
        sfrom = {}
    for eid, _nth, head, sound, pos, parts, lines, said, words in rows:
        try:
            lines = json.loads(lines or "[]")
        except ValueError:
            lines = []
        try:
            words = json.loads(words or "[]")
        except ValueError:
            words = []
        out["entries"].append({"entry": eid, "head": head, "sound": sound, "pos": pos, "parts": parts,
                               "lines": lines, "said": said, "words": words})
        if sfrom.get(eid):
            out["entries"][-1]["sound_from"] = sfrom[eid]
    shown = {t["trans"]: t for t in _trans(pack, key)}
    pics = picture_meanings(pack, key)
    for trans, eid, line, via, unit, kind in pack.execute(
            "SELECT trans, entry, line, via, unit, kind FROM meaning WHERE key = ? ORDER BY rowid", (key,)):
        t = shown.get(trans)
        if t is None or not trans_ok(t):
            continue                    # (a pairing the dictionary tags vulgar, offensive or a slur: fixes.md 29)
        out["meanings"].append({"trans": trans, "shown": t["shown"], "entry": eid, "line": line, "via": via,
                                "unit": unit, "kind": kind, "n": t["n"], "pictures": pics.get(trans, [])})
        if t.get("fixed"):
            # CORRECTED (a0.8.11): no line of the dictionary's is this meaning's source any more, the correction is
            out["meanings"][-1].update(entry=-1, line=-1, fixed=t["fixed"])
    # THE WRITTEN ENTRIES (a0.8.7, lane written-use; wordpack RULE_WRITTEN_SENSES): an AI model's, checked, kept
    # apart from the dictionary's -- {"written": [{"wid", "head", "pos", "meaning", "note", "labels", "example"}]},
    # and each meaning one of them named carries its "written" wid.  [] for a pack built before (no table)
    out["written"] = []
    try:
        wrows = pack.execute("SELECT wid, head, pos, meaning, note, labels, example FROM wentry WHERE key = ? "
                             "ORDER BY nth", (key,)).fetchall()
        wnamed = {t: w for t, w in pack.execute("SELECT trans, wid FROM wmeaning WHERE key = ?", (key,))}
    except Exception:                                          # noqa: BLE001 -- a pack built before a0.8.7
        return out
    for wid, head, pos, meaning, note, labels, example in wrows:
        try:
            labels = json.loads(labels or "[]")
        except ValueError:
            labels = []
        try:
            example = json.loads(example) if example else None
        except ValueError:
            example = None
        out["written"].append({"wid": wid, "head": head, "pos": pos, "meaning": meaning, "note": note,
                               "labels": labels if isinstance(labels, list) else [], "example": example})
    for m in out["meanings"]:
        if wnamed.get(m["trans"]):
            m["written"] = wnamed[m["trans"]]
    return out


def _syn(pack, key):
    out = {r[0] for r in pack.execute("SELECT other FROM syn WHERE key = ?", (key,))}
    out |= {r[0] for r in pack.execute("SELECT key FROM syn WHERE other = ?", (key,))}
    out.discard(key)
    return out


def _forms(pack, key):
    return {r[0] for r in pack.execute("SELECT form FROM form WHERE key = ?", (key,))}


def gap_others(pack, key, trans, answer, code):
    """THE OTHER WORDS THAT FIT A TYPED GAP (RULE_GAP_OTHER_WORDS): the pack's words of the same meaning as the word
    asked, the word asked left out -> [{"key", "word": its headword, "meaning": the meaning they share as the pack
    shows it, "form": the synonym's form that agrees with the one asked ("" where the pack cannot tell, or where it
    is the headword), "keys": its folded forms, for the page to mark the one the learner typed}].

    Words, not forms: `near` (the marking) already holds the synonyms' inflected forms and the word's own other
    forms; this is what a learner reads.  "The same meaning": the words sharing the exercise's meaning `trans` (the
    pack's `syn` is built from shared translations); a sentence filed under no meaning takes the word's every
    meaning.  A meaning a dictionary tags vulgar, offensive or a slur (trans_ok) is never one.  Nothing in the pack
    proves that a word of it suits this sentence: the page says so."""
    if pack is None or not RULE_GAP_OTHER_WORDS:
        return []
    mine = [t for t in _trans(pack, key) if trans_ok(t)]
    want = {trans} if trans else {t["trans"] for t in mine}
    # a word that shares a meaning corrected since (a0.8.11) shares it no more
    want -= {t["trans"] for t in mine if t.get("fixed") and _fixes().moved(t["fixed"])}
    asked = fold(answer or "", code)
    me = _word(pack, key)
    head_asked = fold(me["head"], code) if me else ""
    pieces = {fold(x, code) for x in re.split(r"\s+|\u2026", answer or "") if x.strip()}
    got = []
    for k in _syn(pack, key):
        w2 = _word(pack, k)
        if not w2 or not gloss_ok(w2):
            continue
        shared = [t for t in _trans(pack, k) if t["trans"] in want and trans_ok(t)
                  and not (t.get("fixed") and _fixes().moved(t["fixed"]))]
        if not shared:
            continue
        forms = _forms(pack, k)
        folded = sorted({fold(f, code) for f in forms | {w2["head"]}} - {""})
        if asked in folded or fold(w2["head"], code) in pieces:
            continue                      # the word asked written the same way, or a piece of a compound's answer
        t = max(shared, key=lambda x: x.get("n") or 0)
        # the agreeing form only where the answer is itself inflected: asked as its headword, the headword answers
        form = _like_form(pack, k, w2["head"], answer) if answer and asked != head_asked else w2["head"]
        got.append((-(t.get("n") or 0), w2["rank"] or 0, w2["head"], {
            "key": k, "word": w2["head"], "meaning": t["shown"] or t["trans"],
            "form": form if fold(form, code) != fold(w2["head"], code) else "",
            "keys": folded[:GAP_OTHERS_FORMS]}))
    got.sort(key=lambda x: x[:3])
    return [x[3] for x in got[:GAP_OTHERS_MAX]]


def _topics(pack, key):
    return {r[0] for r in pack.execute("SELECT topic FROM topic WHERE key = ?", (key,))}


_PICT_COLS = {}


def _pict_cols(pack):
    """The optional columns of the pack's `pict` table that order a word's pictures (fixes.md 6 R), as lane 1's
    builder may write them: `spelled` (1: the keyword is the word as written, no fold of accents or hamza), `fits` (1:
    the pictogram's ARASAAC type fits the word's part of speech), `first` (1: the word is the pictogram's first
    keyword).  A pack without them (every a0.8.2 pack) has none."""
    try:
        have = {r[1] for r in pack.execute("PRAGMA table_info(pict)")}
    except Exception:                                          # noqa: BLE001
        return ()
    return tuple(c for c in ("spelled", "fits", "first", "meant", "agree") if c in have)


def _pictures(pack, key, here=None, head=None, code="", unit=None):
    """The pictograms a word may be shown with, the best first: never a flagged
    one; a word naming exactly one pictogram before a word naming several.

    `here`: the pictures on this disk (arasaacsearch.pictured()), or None not to
    ask.  A pack names the pictograms of its words whether or not their pictures
    were fetched -- a device holds a pack a computer built -- and an exercise
    showing a picture that is not here shows a broken image.

    THE ORDER R (fixes.md 6, RULE_PICTURE_ORDER, no removal): the word's spelling as written, a type that fits, the
    word as the picture's first keyword, then a0.8.2's order (names, the number) -- from the pack's own columns where it has them
    (_pict_cols), else, for `head`, the spelling and the first keyword from ARASAAC's words where they are installed
    here (picture_entries); a pack and a computer with neither keep a0.8.2's order (names, then the number).

    BY THE MEANING (RULE_PICTURE_BY_MEANING, a pack with `agree`): only the pictograms of a meaning the unit teaches --
    `unit` its leading translation (a unit of its own: `cane|dog` asks "dog"), '' the word's own unit, None the unit of
    the word's leading meaning."""
    cols = _pict_cols(pack) if (RULE_PICTURE_ORDER or RULE_PICTURE_BY_MEANING) else ()
    rows = pack.execute("SELECT pid, names, flags%s FROM pict WHERE key = ? ORDER BY names, pid"
                        % "".join(", " + c for c in cols), (key,)).fetchall()
    rows = [r for r in rows if not (r[2] or 0) & SENSITIVE and (here is None or r[0] in here)
            and not sensitive_category(r[0], r[2])]
    gone = {t for t, f in _fixes().of(pack, key).items() if _fixes().moved(f)}      # (a meaning corrected: its pictures go)
    if gone and "meant" in cols:
        rows = [r for r in rows if r[3 + cols.index("meant")] not in gone]
    if RULE_PICTURE_BY_MEANING and "agree" in cols:
        ia, im = 3 + cols.index("agree"), 3 + cols.index("meant")
        um = unit_map(pack, key)
        if unit is None:
            # no unit named (the word's page, another word's picture in a choice or a match): the word's leading
            # meaning's unit
            first = pack.execute("SELECT trans FROM trans WHERE key = ? ORDER BY rowid LIMIT 1", (key,)).fetchone()
            want = (um.get(first[0]) or "") if first else ""
        else:
            want = unit or ""
        # (a row the builder did not compare, agree -1, reads as before: a pack written without the rule)
        rows = [r for r in rows if r[ia] == -1 or r[ia] is None
                or (r[ia] in PICTURE_AGREE and (um.get(r[im]) or "" if r[im] else "") == want)]
    if RULE_PICTURE_ORDER and len(rows) > 1:
        if cols:
            ix = {c: 3 + i for i, c in enumerate(cols)}
            rows.sort(key=lambda r: tuple(-(r[ix[c]] or 0) if c in ix else 0
                                          for c in ("spelled", "fits", "first")) + (r[1], r[0]))   # then a0.8.2's
        elif head:
            facts = {r[0]: picture_entries(r[0], code) for r in rows}
            if any(facts.values()):
                want = (head or "").casefold()
                folded = fold(head, code) if code else want

                def order(r):
                    ents = facts.get(r[0]) or []
                    spelled = any((k or "").casefold() == want for k, _t in ents)
                    first = bool(ents) and fold(ents[0][0] or "", code) == folded
                    return (0 if spelled else 1, 0, 0 if first else 1, r[0])
                rows.sort(key=order)
    return [(r[0], r[1]) for r in rows]


def picture_meanings(pack, key, here=None):
    """{translation: [pictogram, ...]} of a word: the pictures of each of its meanings, a meaning a unit teaches and
    another translation alike (RULE_PICTURE_BY_MEANING), for the word's page, where a picture is shown under the meaning
    it pictures and nowhere else.  Never a flagged one.  {} for a pack built before (no `agree` column)."""
    cols = _pict_cols(pack)
    if "agree" not in cols:
        return {}
    out = {}
    gone = {t for t, f in _fixes().of(pack, key).items() if _fixes().moved(f)}
    for pid, flags, meant in pack.execute("SELECT pid, flags, meant FROM pict WHERE key = ? AND agree > 0 "
                                          "AND meant != '' ORDER BY agree = 1, agree, names, pid", (key,)):
        if meant in gone or (flags or 0) & SENSITIVE or (here is not None and pid not in here) or sensitive_category(pid, flags):
            continue
        out.setdefault(meant, []).append(pid)
    return out


def picture_meant(pack, key, pid):
    """The translation of the word a pictogram pictures ('' none known: a pack built before, or none)."""
    if "meant" not in _pict_cols(pack):
        return ""
    row = pack.execute("SELECT meant FROM pict WHERE key = ? AND pid = ?", (key, pid)).fetchone()
    return (row[0] or "") if row else ""


def sensitive_category(pid, flags=0):
    """Is the pictogram in one of ARASAAC's categories of violence or sex (fixes.md 29, RULE_SENSITIVE_CATEGORIES)?
    By the categories ARASAAC gave this computer (`picture_categories`).  The builder of a0.8.3 already sets the
    violence and sex flags (SENSITIVE) for three of them (wordpack _CATEGORY_FLAGS); this covers the rest and a
    pack built before.  Never on a computer without ARASAAC's categories."""
    if not RULE_SENSITIVE_CATEGORIES:
        return False
    return bool(set(picture_categories(pid)) & SENSITIVE_CATEGORIES)


def picture_categories(pid):
    """ARASAAC's categories of a pictogram on this computer (lib/arasaacsearch.py categories), [] where they are not
    here.  Tests replace this."""
    try:
        import arasaacsearch                                   # noqa: E402
        return [str(c).lower() for c in arasaacsearch.categories(int(pid)) or ()]
    except Exception:                                          # noqa: BLE001 -- a help, never a fault
        return []


def picture_entries(pid, code):
    """ARASAAC's keywords of a pictogram in a language, in its own order, as [(keyword, type)]; [] where its words are
    not installed here.  Tests replace this."""
    try:
        import arasaacsearch                                   # noqa: E402
        idx = arasaacsearch._index(languages.get_or_default(code).code.split(".")[0])
        if idx is None:
            return []
        return [(e.get("k") or "", e.get("t")) for e in idx.words.get(int(pid)) or () if isinstance(e, dict)]
    except Exception:                                          # noqa: BLE001 -- a help, never a fault
        return []


def _script(ch):
    """The script of a character, as far as cutting needs it: CJK, HIRAGANA, KATAKANA, or other."""
    name = unicodedata.name(ch, "")
    for s in ("CJK", "HIRAGANA", "KATAKANA"):
        if name.startswith(s):
            return s
    return "other"


def build_pieces(pack, code, text, known=None):
    """The pieces "build the sentence" (form 3) shuffles: a spaced language's words; an unspaced
    script's segments, which rejoin the sentence with nothing between them.

    A SENTENCE OF JAPANESE OR CHINESE IS CUT AS ITS CORPUS WAS (lib/corpus.py words_of): longest
    match against the dictionary's forms (lookup._segment), where the dictionary is here.  A
    device may hold the pack with no dictionary; the pack's own `form` table -- the folded forms
    that same cutting gave the corpus -- is then the word list.  A character no word starts is a
    piece of its own and joins the unknown run before it (a name), and punctuation joins the
    piece before it (a 。 alone is no word to place) -- within one script: kanji, hiragana and
    katakana that no word starts part where the script changes (庭 | で | ています), the
    boundary a reader of Japanese sees first.  "Short" is then BUILD_MAX_WORDS segments,
    the same count as a spaced sentence's words: a segment is what the corpus counts as a word.
    `known(piece)`: the word list asked where there is no dictionary, in place of the pack's forms."""
    text = _clean(text)
    L = languages.get_or_default(code)
    if L.spaced:
        return text.split()
    is_word = None
    try:
        import lookup                                          # noqa: E402
        if lookup.available(code):
            c = lookup._conn(code)
            is_word = lambda piece: lookup._is_word(c, piece, L)   # noqa: E731
    except Exception:                                          # the dictionary is a help, never a fault
        is_word = None
    if is_word is None:
        if pack is None:
            return [text] if text else []
        is_word = known or (lambda piece: pack.execute(
            "SELECT 1 FROM form WHERE form = ? LIMIT 1", (fold(piece, code),)).fetchone() is not None)
    out, unknown, i, n = [], False, 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if not (ch.isalnum() or unicodedata.category(ch).startswith("M")):
            if out:
                out[-1] += ch                  # punctuation: with the piece before it
            else:
                out.append(ch)
            unknown = False
            i += 1
            continue
        hit = ""
        for j in range(min(SEGMENT_MAX, n - i), 0, -1):
            piece = text[i:i + j]
            if not any(x.isspace() for x in piece) and is_word(piece):
                hit = piece
                break
        if hit:
            out.append(hit)
            unknown = False
            i += len(hit)
        else:
            if unknown and out and _script(out[-1][-1]) == _script(ch):
                out[-1] += ch
            else:
                out.append(ch)
            unknown = True
            i += 1
    return out


def _alternatives(pack, dst):
    """Every target-language sentence the corpus links to this gloss sentence (the pack's `alt`,
    lib/wordpack.py alternatives); [] for a pack without the table."""
    try:
        return [r[0] for r in pack.execute("SELECT src FROM alt WHERE dst = ? ORDER BY rowid", (dst,))]
    except Exception:                 # sqlite3.OperationalError: a pack made before the table
        return []


_SENT_COLS = ("id", "trans", "source", "src", "dst", "form", "at", "len", "hit", "level",
              "words", "whole", "ref", "origin", "others")


def _sentences(pack, key):
    # `help` came after the format: a pack built before it reads as one without help
    cols = _SENT_COLS + (("help",) if any(r[1] == "help" for r in pack.execute(
        "PRAGMA table_info(sent)")) else ())
    return _fixes().sentences(pack, key, [dict(zip(cols, r)) for r in pack.execute(
        "SELECT %s FROM sent WHERE key = ? ORDER BY id" % ", ".join(cols), (key,))])


def help_of(s, pieces=()):
    """The sentence's harder words the study page glosses on a tap, as the page finds
    them: [{"key", "word": as written, "gloss", "side": "before"|"after" the word asked
    about, "nth": which occurrence of `word` on that side, from 0}].  The page counts
    occurrences in the side's text as drawn (a blank or the coloured word between the
    two sides), so neither offsets nor the renderer's spacing have to agree."""
    try:
        hs = json.loads(s.get("help") or "[]")
    except ValueError:
        return []
    out = []
    end = s["at"] + s["len"]
    for h in hs:
        word = s["src"][h["at"]:h["at"] + h["len"]]
        if not word.strip() or not h.get("gloss"):
            continue
        if any(h["at"] < a + n and h["at"] + h["len"] > a for a, n in pieces):
            continue                      # (a piece of the card's own compound: never offered as a harder word)
        if h["at"] + h["len"] <= s["at"]:
            side, text = "before", s["src"][:h["at"]]
        elif h["at"] >= end:
            side, text = "after", s["src"][end:h["at"]]
        else:
            continue                      # (it overlaps the word asked about: never shown)
        out.append({"key": h["key"], "word": word, "gloss": h["gloss"], "side": side,
                    "nth": text.count(word)})
    return out


# ---------------------------------------------------------------- state

def stage(sched):
    """new | learning | mature, from a schedule file (None: never seen)."""
    state = (sched or {}).get("state") or {}
    name = state.get("state")
    if name in ("learning", "relearning"):
        return "learning"
    if name == "review":
        try:
            ivl = float(state.get("interval") or 0)
        except (TypeError, ValueError):
            ivl = 0
        return "mature" if ivl >= MATURE_DAYS else "learning"
    return "new"


def _unit(unit):
    """A unit as a dict: {"key", "trans", "exclude"}.  A string is a key:
    `cane` is the whole word, `cane|dog` one translation of it."""
    if isinstance(unit, dict):
        key = unit.get("key") or ""
        word, _, trans = key.partition("|")
        return {"key": key, "word": unit.get("word") or word, "trans": unit.get("trans", trans) or "",
                "exclude": set(unit.get("exclude") or ())}
    word, _, trans = (unit or "").partition("|")
    return {"key": unit, "word": word, "trans": trans, "exclude": set()}


# ---------------------------------------------------------------- choosing

def _known_share(s, known):
    try:
        others = json.loads(s["others"] or "[]")
    except ValueError:
        others = []
    if not others:
        return 1.0
    return sum(1 for o in others if o in known) / len(others)


# THE SENTENCE ASKED IS DRAWN ALONG ONE LIST (a0.8.5; the owner: "the
# own books ... should have higher priority in the proposed sentences, still the given sentence is random with lower
# likelihood the lower one goes in the priority").  The list: the sentences not shown in the last RECENT answers, then
# those shown; inside each, his books and videos (source 3), the collections a person translated (1, by their group),
# Wiktionary's examples (2), pivoted pairs (4), sentences with no translation (5); inside those, never shown before
# shown, the larger share of known words, six words or more before shorter.  The sentence at place i is drawn with
# weight PICK_FALL ** i: every sentence the word has can come, the first most often.  Off, the a0.8.4 rule: the
# minimum of that order by source first, the draw only breaking a tie
RULE_PICK_DRAWN = True
PICK_FALL = 0.6
# the place of a source in the list: his own sentences (source 0, lib/wordsentences.py; a0.8.5 point 6), then his own
# books and videos.  "Your sentences first" off (the pair's `own_sentences_first`), his sentences come right after
# the collections a person translated, before Wiktionary's examples (MINE_AMONG): among the others, still drawn
SOURCE_PLACE = {0: -1, 3: 0, 1: 1, 2: 2, 4: 3, 5: 4}
MINE = 0
MINE_AMONG = 1.5


def source_allowed(source, lowest):
    """Whether "the sentences the door may use" (`lowest_source`, 1 to 6) lets a sentence of this source be asked.
    His own books and videos (source 3) are the first source: allowed at every setting (B6); the setting limits the
    outside sources only."""
    return source <= lowest or (RULE_PICK_DRAWN and source == 3)


def shown_refs(h):
    """The sentences one answer showed (a0.8.5, point 7): those drawn first on its card ("Another sentence", the
    history row's `also`), then the one answered."""
    if not isinstance(h, dict):
        return []
    also = h.get("also") if isinstance(h.get("also"), list) else []
    return [r for r in also if isinstance(r, str)] + [h.get("ref")]


def _ago(history):
    """{ref: how many answers ago it was last shown}, over the last RECENT answers; every sentence a card drew
    counts as shown (`also`)."""
    ago = {}
    for i, h in enumerate(reversed([h for h in (history or []) if isinstance(h, dict)][-RECENT:])):
        for r in shown_refs(h):
            ago.setdefault(r, i)
    return ago


def sentence_order(cands, history, known):
    """The word's candidates in the order of the list (B1), first the likeliest.  A CLASS OF SENTENCES IS WEIGHTED
    HERE: the key's third place (SOURCE_PLACE) puts a source before another; every sentence then gets its weight
    from its place in this order (_pick_sentence: PICK_FALL ** place)."""
    ago = _ago(history)
    shown = {r for h in (history or []) for r in shown_refs(h)}

    def key(s):
        ref = s["ref"]
        age = (RECENT - ago[ref]) if ref in ago else 0
        place = s["place"] if "place" in s else SOURCE_PLACE.get(s["source"], s["source"])
        return (1 if age else 0, age, place, _group(s), 1 if ref in shown else 0,
                -round(_known_share(s, known), 2), 0 if s["words"] >= 6 else 1, ref or "")
    return sorted(cands, key=key)


def _pick_sentence(cands, history, known, rng, keep=None):
    """The sentence to show, drawn from the word's candidates along one list (RULE_PICK_DRAWN, sentence_order): the
    sentence at place i with weight PICK_FALL ** i, never the last answer's where the word has another, from the
    exercise's own seeded `rng`, so the same state gives the same sentence on every device.  A word with one
    sentence has it.

    Off (a0.8.4): from the most trusted source the unit has (the specification, "Sources and trust"), one not shown
    lately where it can, then one never shown, then the one whose other words the learner knows best.

    `keep` ("Another sentence", the coordinator's decision of 2026-12-21): the meaning of the sentence in front; the
    draw keeps to the sentences that carry it (each row's `here`, set by make from _meaning_here) where the unit has
    one, and only then draws any meaning.  A preference inside this one draw, not a second one."""
    if not cands:
        return None
    if not RULE_PICK_DRAWN:
        ago = _ago(history)
        shown = {r for h in (history or []) for r in shown_refs(h)}

        def score(s):
            ref = s["ref"]
            age = (RECENT - ago[ref]) if ref in ago else 0
            return (s["source"], _group(s), age, 1 if ref in shown else 0, -round(_known_share(s, known), 2),
                    0 if s["words"] >= 6 else 1, rng.random())
        return min(cands, key=score)
    order = sentence_order(cands, history, known)
    if keep:
        same = [s for s in order if (s.get("here") or "").casefold() == keep.casefold()]
        order = same or order
    if len(order) == 1:
        return order[0]
    # NEVER TWICE RUNNING (the brief's "Done means"): the sentence of the last answer is left out of the draw where
    # the word has another; the others shown lately stay at the end of the list, drawn seldom
    # every sentence that answer's card drew (`also`, a0.8.5 point 7) is "the last answer's"
    last = set(shown_refs(next((h for h in reversed(history or []) if isinstance(h, dict)), None))) - {None}
    if last and any(s["ref"] not in last for s in order):
        order = [s for s in order if s["ref"] not in last]
    weights = [PICK_FALL ** i for i in range(len(order))]
    x = rng.random() * sum(weights)
    for s, wt in zip(order, weights):
        x -= wt
        if x < 0:
            return s
    return order[-1]


def form_tag(text):
    """THE FORM OF AN ENGLISH MEANING, read by its ending (fixes.md 19 `option-form`): "phrase", "ing", "ed", "s" or
    "base".  Only English: no other gloss language has its form read here."""
    w = (text or "").strip().lower().rstrip(_END_PUNCT)
    if not w:
        return ""
    if " " in w:
        return "phrase"
    if w.endswith("ing") and len(w) > 4:
        return "ing"
    if w.endswith("ed") and len(w) > 3:
        return "ed"
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        return "s"
    return "base"


def _named(line):
    """The meanings a dictionary's line lists, folded: "not, do not; prohibitive particle" -> not, do not, ..."""
    bare = re.sub(r"\([^()]*\)", " ", line or "")
    return {m for m in (re.sub(r"^(?:to|an?|the) ", "", " ".join(x.split()).casefold()) for x in re.split("[,;/\n]", bare.replace("\u2019", "'"))) if m}


def _option(v):
    """An answer as it is compared with another: "don\u2019t" and "don't" are one answer (two of the four were both, a0.8.11)."""
    return v.casefold().replace("\u2019", "'") if isinstance(v, str) else v


def _distractors(pack, word, n, rng, *, mature=False, want="head", avoid_keys=(), right=(), avoid_trans=(),
                 here=None, code="", like=None, right_meant=""):
    """`n` other words for a bank or a choice: of similar rarity, of the same topic
    where possible and the same part of speech where known; never a word sharing
    a translation with the answer (a synonym would also fit), never one of the
    answer's own forms, never a meaning that folds to a right one.

    want: "head" (target words), "gloss" (their meanings), "pict" (their pictograms).
    avoid_trans: the answer word's own translations (folded): a meaning that is one
    of them is never a wrong answer, whatever word it comes from.
    here: the pictures on this disk (see _pictures).
    right_meant: for "pict", the translation the right picture pictures (picture_meant): NO TWO PICTURES OF ONE MEANING
    and NO WRONG PICTURE OF ANOTHER MEANING OF THE WORD ASKED (RULE_PICTURE_BY_MEANING): a wrong option is never one of
    the asked word's own pictograms, nor a picture of one of its translations, nor of a meaning another option shows."""
    key, rank = word["key"], word["rank"] or 0
    asked_pids, asked_trans = set(), set()
    if want == "pict" and RULE_PICTURE_BY_MEANING:
        asked_pids = {r[0] for r in pack.execute("SELECT pid FROM pict WHERE key = ?", (key,))}
        asked_trans = {t["trans"] for t in _trans(pack, key)}
    syn = _syn(pack, key) | set(avoid_keys) | {key}
    forms = _forms(pack, key) | {key}
    topics = _topics(pack, key)
    right = {_option(r) for r in right if r}
    if want == "gloss":
        # nor one the word's own line of the dictionary names (Hindi मत, "not, do not": "not" was a wrong answer, a0.8.11)
        right |= _named(word.get("gloss") if hasattr(word, "get") else "")
    # A MATURE WORD'S DISTRACTORS ARE HARDER (the specification's "Which form a word gets": "5
    # Meaning choice, harder distractors").  Its rules for every distractor still hold -- similar
    # rarity, the same topic, the same part of speech where known -- and on top of them, a word
    # the learner knows well is set against the words it is most easily confused with: of the
    # same part of speech first (another part of speech comes in only when its own run short),
    # and among those the ones that LOOK like it (pane beside cane, cena beside cane), the same
    # topic counting about as much as a third of the letters shared.  A learning word's are
    # ordered by topic first, as before: telling a dog from a cat is the step before telling cane
    # from pane.
    head0 = fold(word.get("head") or key, code) if code else (word.get("head") or key).casefold()
    win = 200
    seen, got = set(), []
    # IN THE RIGHT ONE'S FORM (fixes.md 19, RULE_OPTION_FORM): `like`, the right meaning of a meaning choice in an
    # English gloss -- each wrong option is then the other word's translation in that form where it has one, and
    # three such words are taken where they exist (measured on the a0.8.2 packs: 94 to 99 % of meaning choices,
    # report of lane 2); where they do not, the options are today's
    want_tag = form_tag(like) if RULE_OPTION_FORM and want == "gloss" and like else ""
    alike_of = {}
    for _round in range(4):
        rows = pack.execute(
            "SELECT key, head, pos, rank, gloss FROM word WHERE rank BETWEEN ? AND ? "
            "ORDER BY abs(rank - ?) LIMIT 400", (rank - win, rank + win, rank)).fetchall()
        for k, head, pos, rk, gloss in rows:
            if k in seen or k in syn or k in forms:
                continue
            seen.add(k)
            if want == "gloss":
                # a meaning the sentences gave, as the right one is: a dictionary's gloss line
                # ("The name of the Latin script letter E/e", "chief executive officer, CEO")
                # stands out among four words and gives the answer away
                t = [x for x in _trans(pack, k) if trans_ok(x)]
                val = t[0]["shown"] if t else ""
                if want_tag:
                    alike = next((x["shown"] for x in t if form_tag(x["shown"]) == want_tag and x["shown"]
                                  and _option(x["shown"]) not in right and x["trans"] not in avoid_trans
                                  and trans_ok(x)), "")
                    if alike:
                        alike_of[k] = alike
                if not val or _option(val) in right or t[0]["trans"] in avoid_trans:
                    continue
            elif want == "pict":
                p = _pictures(pack, k, here, head, code)
                if not p:
                    continue
                val = p[0][0]
                if val in right:
                    continue
                if val in asked_pids or (asked_trans and picture_meant(pack, k, val) in asked_trans):
                    continue
            else:
                val = head
                if not val or _option(val) in right:
                    continue
            same_topic = bool(topics & _topics(pack, k)) if topics else False
            same_pos = bool(word.get("pos")) and pos == word["pos"]
            far = abs((rk or 0) - rank) // 25
            if mature:
                other = fold(head or k, code) if code else (head or k).casefold()
                look = difflib.SequenceMatcher(None, head0, other).ratio()
                close = int(look * 10) + (3 if same_topic else 0)
                got.append((0 if same_pos or not word.get("pos") else 1, -close, far, rng.random(), val, k))
            else:
                got.append((0 if same_topic else 1, 0 if same_pos or not word.get("pos") else 1,
                            far, rng.random(), val, k))
        if len({g[4] for g in got}) >= n * (6 if mature else 1):
            break
        win *= 3
    got.sort()
    if want_tag:
        alike = [g[:4] + (alike_of[g[5]], g[5]) for g in got if g[5] in alike_of]
        if len({_option(g[4]) for g in alike}) >= n:
            got = alike
    out, vals = [], set()
    meants = {right_meant} if right_meant else set()
    for g in got:
        v = g[4]
        fv = _option(v)
        if fv in vals:
            continue
        if want == "pict" and RULE_PICTURE_BY_MEANING:
            m = picture_meant(pack, g[5], v)
            if m and m in meants:
                continue
            meants.add(m) if m else None
        vals.add(fv)
        out.append((v, g[5]))
        if len(out) == n:
            break
    return out


def _like_form(pack, key, head, answer):
    """A distractor written in the answer's inflection where the word has such a
    form (the answer `cani` asks for `gatti`, not `gatto`): the form sharing the
    longest ending with the answer, else the headword."""
    best, score = head, 0
    for f in _forms(pack, key):
        k = 0
        while k < min(len(f), len(answer)) and f[-1 - k] == answer.casefold()[-1 - k]:
            k += 1
        if k > score and k >= 1 and abs(len(f) - len(answer)) <= 3:
            best, score = f, k
    if best != head and answer[:1].isupper():
        best = best[:1].upper() + best[1:]
    return best


_NOTE = re.compile(r"(Used|Denotes|Forms|Expresses|Indicates|Introduces|Marks|Follows|Precedes|Placed|"
                   r"Attached|Refers|Shows|Signals|Emphasi[sz]es|Alternative|Synonym|Abbreviation|Initialism|"
                   r"Clipping|Plural|Feminine|Masculine|Diminutive)\b|used (?:to|in|as|with|for)\b|"
                   r"(?i:the name of the latin script letter)")


def _meaning_answers(meanings, gloss, dictionary=""):
    """What a typed meaning may be: each meaning, and each of its glosses ("to; toward",
    "dog, male dog"), with and without an infinitive's "to".

    `dictionary`: the word's gloss in the dictionary.  With RULE_TYPED_MEANING_GLOSS (fixes.md 12 (C)) each of its
    parts is a right meaning too, a part's note in brackets left off ("hammer (of a gun)" is "hammer"), and in an
    English gloss a typed leading "to" is the infinitive's ("to snore" for "snored"'s word, whose gloss is "to
    snore"; "to go" for "go")."""
    out = []
    extra = [dictionary] if RULE_TYPED_MEANING_GLOSS and dictionary and not _NOTE.match(dictionary) else []
    en = languages.get_or_default(gloss).code.split(".")[0] == "en"
    for m in list(meanings) + extra:
        parts = [m] + re.split(r"[,;]", m)
        if RULE_TYPED_MEANING_GLOSS:
            parts += [re.sub(r"\s*\([^)]*\)", "", p) for p in parts]
        for part in parts:
            f = fold_text(part, gloss)
            vs = [f, re.sub(r"^to ", "", f)]
            if RULE_TYPED_MEANING_GLOSS and en and f and not f.startswith("to "):
                vs.append("to " + f)
            for v in vs:
                if v and v not in out:
                    out.append(v)
    return out


def picture_names(pack, pid, code, key):
    """THE OTHER NAMES OF THE PICTOGRAM SHOWN (fixes.md 12 (D)), folded: the other words of the pack it stands for
    (pict rows of the same number), and ARASAAC's own keywords of it, with their plurals, in the language
    (`picture_keywords`).  Nothing where the rule is off."""
    if not RULE_PICTURE_WORD_NAMES or pid is None:
        return []
    out = []
    if pack is not None:
        for (k,) in pack.execute("SELECT DISTINCT key FROM pict WHERE pid = ? AND key != ?", (pid, key)):
            w = _word(pack, k)
            if w:
                out.append(fold(w["head"], code))
    out += [fold(k, code) for k in picture_keywords(pid, code)]
    seen, uniq = set(), []
    for f in out:
        if f and f not in seen:
            seen.add(f)
            uniq.append(f)
    return uniq


def picture_keywords(pid, code):
    """ARASAAC's keywords of a pictogram in a language, and their plurals, where its words are installed here
    (lib/getarasaac.py words); [] on a device or a computer without them.  Tests replace this."""
    try:
        import arasaacsearch                                   # noqa: E402
        idx = arasaacsearch._index(languages.get_or_default(code).code.split(".")[0])
        if idx is None:
            return []
        return [w for e in idx.words.get(int(pid)) or () if isinstance(e, dict)
                for w in (e.get("k"), e.get("p")) if w]
    except Exception:                                          # noqa: BLE001 -- a help, never a fault
        return []


def word_alone_meanings(word, trans, meanings, u, added=None):
    """WHAT A WORD ON ITS OWN MEANS, as its cards show it (fixes.md 7 `gloss-first`, RULE_GLOSS_FIRST): the
    dictionary's gloss first, then the pack's translations that are a dictionary line's (`dict_sense` >= 0) and not
    already one of the gloss's parts -- never a meaning only the sentences gave, which was faulted in 62.9 % of the
    read word cards against 27.8 % for the gloss.  A unit split by translation, a word the learner added with a
    meaning, a word whose gloss is a usage note, and a word left with nothing by the rule keep `meanings` (today's:
    the translations in pack order, the gloss where there are none)."""
    if not RULE_GLOSS_FIRST or u.get("trans") or (added and added.get("meaning")):
        return meanings
    gloss = (word or {}).get("gloss") or ""
    out = []
    if gloss and not _NOTE.match(gloss) and gloss_ok(word):
        out.append(gloss)
    parts = {p.strip().casefold() for g in out for p in re.split(r"[,;]", re.sub(r"\([^)]*\)", "", g))}
    parts |= {re.sub(r"^to ", "", p) for p in parts}             # "snore" is the gloss "to snore" already
    for t in trans:
        if (t.get("dict_sense") if t.get("dict_sense") is not None else -1) >= 0 and t.get("shown") \
                and t["shown"].casefold() not in parts and trans_ok(t):
            parts.add(t["shown"].casefold())
            out.append(t["shown"])
    return out or meanings


def _tagged(tags):
    """Does a register's tag list (comma-joined, wordpack register_of) hold one of BLOCKED_TAGS?"""
    return bool({t.strip().lower() for t in (tags or "").split(",") if t.strip()} & BLOCKED_TAGS)


def gloss_ok(word):
    """May the word's dictionary gloss be shown as its meaning, a cue or an answer (fixes.md 29 `block-list`,
    RULE_BLOCK_TAGGED_GLOSS)?  Not where its own dictionary tags EVERY sense of the word vulgar, offensive or a slur
    (`register` row trans '', `every` 1): a word with one such sense among others keeps its gloss.  True for a pack
    without the table (a0.8.2's)."""
    tags, every = (word or {}).get("register") or ("", 0)
    return not (RULE_BLOCK_TAGGED_GLOSS and every and _tagged(tags))


def senses_tagged_enough(share, threshold):
    """Is a word whose senses are tagged vulgar, offensive or a slur in this share (0..1) tagged enough for
    `threshold` ("any", "half", "every": TRANS_TAGGED_SENSES, wordpack's GLOSS_ITEM_TAGGED_SENSES)?"""
    share = float(share or 0)
    if threshold == "every":
        return share >= 1.0 - 1e-9
    if threshold == "half":
        return share >= 0.5 - 1e-9
    return share > 0


def trans_ok(t):
    """May this translation row be shown as a meaning, a cue, an option or an answer (fixes.md 29)?  A row that is a
    sense of the studied word's own dictionary whose line the pack read (`own_sense` 0 or 1, RULE_TRANS_OWN_SENSE): only
    where that line is tagged vulgar, offensive or a slur.  Any other row: not where the gloss language's dictionary
    tags the row's word so on the senses TRANS_TAGGED_SENSES says.  True for a pack without the table; a row with no
    share (a pack built before it, or 0 beside such tags) is hidden, whatever the threshold.  The
    sentences filed under a hidden row go with it (make, wordstore.word_page)."""
    t = t or {}
    if t.get("dropped"):                # an assistant's review: the word is not taught with it (a0.8.11, lib/wordfixes.py)
        return False
    if not RULE_BLOCK_TAGGED_GLOSS:
        return True
    ds = t.get("dict_sense")
    tags, every = t.get("register") or ("", 0)
    if RULE_TRANS_OWN_SENSE and t.get("own_sense") in (0, 1) and ds is not None and ds >= 0:
        # the studied word's own sense line says (the owner, 2026-12-12)
        if t["own_sense"] == 1:
            return False
        return not (TRANS_OWN_SENSE_ALSO and _tagged(tags) and t.get("tagged_share")
                    and senses_tagged_enough(t["tagged_share"], TRANS_OWN_SENSE_ALSO))
    if not _tagged(tags):
        return True
    share = t.get("tagged_share")
    if not share:
        return False
    return not senses_tagged_enough(share, TRANS_TAGGED_SENSES)


def _raw_origin(s):
    """The sentence's origin as the pack wrote it (a dict), read once."""
    if s is None:
        return {}
    o = s.get("_origin")
    if o is None:
        try:
            o = json.loads(s.get("origin") or "{}")
        except ValueError:
            o = {}
        if not isinstance(o, dict):
            o = {}
        s["_origin"] = o
    return o


def _one_sense(s):
    """Is this a sentence with no translation of a word with ONE meaning (the pack's `sense` "one")?
    Nothing tells which of several meanings such a sentence has, so only then does it carry a meaning
    and may it introduce the word; with several it is unsorted, and reviews only."""
    return s is not None and s.get("source") == SOLO and _raw_origin(s).get("sense") == "one"


def _group(s):
    """The order of a sentence's collection inside its source (corpus.SOLO_GROUPS): 1 first."""
    try:
        return int(_raw_origin(s).get("group") or 1)
    except (TypeError, ValueError):
        return 1


def _meaning_here(s, trans, added, fallback=None, strict=False):
    """The meaning a sentence carries, as the meaning choice offers it, or None.

    A sorted sentence carries its translation (sent.trans); a sentence the learner
    typed carries the meaning they gave; an unsorted one carries a meaning only
    when the word has a single translation, which is then the one.  A sentence with
    no translation of a word with one meaning carries that meaning (`fallback`, the
    word's first meaning, the dictionary's gloss where the sentences named none).

    `strict` (a pack built by lane C's rules, `_strict`): an unsorted sentence is one whose translation named NONE of
    the word's meanings -- the builder read it and found nothing -- so it carries no meaning, even of a word with
    one translation (باشه "OK" was asked of *کرده باشه*, "may have done", that way).  It may still review the word
    in a cloze, where no meaning is asked."""
    if s is None:
        return None
    if (s.get("ref") or "").startswith("own:") and added and added.get("meaning"):
        return added["meaning"]
    if isinstance(s.get("mine"), dict) and s["mine"].get("meaning"):
        return s["mine"]["meaning"]            # a sentence of his: the meaning he chose or typed for this word
    if s.get("source") == SOLO and not s.get("trans"):
        # no translation tells which meaning: one only where the word has one
        return fallback if _one_sense(s) else None
    if s.get("trans"):
        for t in trans:
            if t["trans"] == s["trans"]:
                return t["shown"]
        return None
    if len(trans) == 1 and not strict:
        return trans[0]["shown"]
    if not trans and added and added.get("meaning"):
        return added["meaning"]
    # Nothing was found in the sentences.  The dictionary's first gloss is not the meaning of
    # this sentence (mi's is "the third note"): `fallback` is said only of the word alone, and of
    # a sentence with no translation whose word has that one meaning.
    return fallback if (s.get("source") == ALONE or _one_sense(s)) else None


# ---------------------------------------------------------------- the origin

def own_meaning(added, trans=(), gloss_of_word="", gloss="en"):
    """Is the meaning of a word added by hand one the learner TYPED (not one of the door's
    translations they tapped)?  The page says so when it adds the word (`added.own`); a file
    written before it did is judged by the meaning itself: one the pack and the dictionary do
    not give is the learner's own."""
    if not added or not (added.get("meaning") or "").strip():
        return False
    if "own" in added:
        return bool(added.get("own"))
    m = fold_text(added["meaning"], gloss)
    door = {fold_text(t.get("shown") or "", gloss) for t in trans} | {t.get("trans") for t in trans}
    if gloss_of_word:
        door.add(fold_text(gloss_of_word, gloss))
    return m not in door


def language_name(code):
    """A language's name for the ⓘ sheet, from a Parseh code (it, ar.egy) or a Tatoeba ISO 639-3
    one (deu); the code itself when neither knows it."""
    code = (code or "").strip()
    if not code:
        return ""
    L = languages.get(code, default=False) if code.lower() in languages.LANGS or "." in code else None
    if L:
        return L.name
    if code in MIDDLE_NAMES:
        return MIDDLE_NAMES[code]
    for L in languages.LANGS.values():
        if getattr(L, "iso3", "") == code:
            return L.name
    return code


def origin_of(s, added=None, own=False):
    """What the ⓘ sheet says of a sentence (or of the word alone, s None).

    `own`: the meaning of a word added by hand is one the learner typed (own_meaning).  A pair
    or a sentence the learner typed is named as theirs (the specification, "Origin and
    storage"): never "the dictionary's meaning" for a meaning nobody but they gave."""
    o = {}
    if s is not None:
        try:
            raw = json.loads(s.get("origin") or "{}")
        except ValueError:
            raw = {}
        if isinstance(raw, dict):
            o.update({k: raw[k] for k in ("tatoeba", "via", "mid", "kind", "book", "place", "entry",
                                          "collection", "group", "name", "credit", "link", "link_other", "cite",
                                          "native", "pivoted")
                      if raw.get(k) not in (None, "", [])})
        if isinstance(o.get("tatoeba"), list):
            o["tatoeba"] = [dict(t, name=language_name(t.get("lang"))) if isinstance(t, dict) else t
                            for t in o["tatoeba"]]
        if o.get("via"):
            o["via_name"] = language_name(o["via"])
        if o.get("kind") == "video" and re.fullmatch(r"\d+\.\d+", str(o.get("place") or "")):
            # a video's chunk is filed as <segment>.<chunk>, both from 0: the sheet counts as people do
            si, ci = (int(x) for x in str(o["place"]).split("."))
            o["place"] = "line %d, chunk %d" % (si + 1, ci + 1)
        elif o.get("kind") == "book" and str(o.get("place") or "").isdigit():
            o["place"] = "chunk %s" % o["place"]
        src = SOURCES.get(s.get("source"), "dictionary")
        if src == "mine" and isinstance(s.get("mine"), dict):
            o["mine"] = s["mine"].get("id") or ""
        if (s.get("ref") or "").startswith("own:"):
            src = "added"
        o["source"] = src
        if src == "solo":
            # a sentence nobody translated: the learner is told the meaning is the dictionary's, and whose
            # sentence it is (Tatoeba's, or another collection's, named and licensed as it asks)
            coll = o.get("collection") or "tatoeba"
            o["collection"] = coll
            o["name"] = o.get("name") or COLLECTIONS.get(coll, coll)
            if raw.get("licence"):
                o["licence"] = raw["licence"]
            elif coll == "tatoeba":
                o["licence"] = LICENCES["tatoeba"]
        o["says"] = {
            "tatoeba": "A sentence and its translation, both written by people on Tatoeba.",
            "wiktionary": "An example sentence from the word's Wiktionary entry, with its translation.",
            "chunk": "A passage of your own %s, with the meaning you saved."
                     % (o["kind"] if o.get("kind") in ("book", "video") else "book or video"),
            "pivot": "Two Tatoeba sentences linked through a third language%s: check it with care."
                     % (" (%s)" % o["via_name"] if o.get("via") else ""),
            "solo": "A sentence a person wrote on %s, with no translation: the meaning shown is the "
                    "dictionary's." % o.get("name", ""),
            "dictionary": "The word alone, with its meaning from the dictionary.",
            "added": "A sentence you typed yourself.",
            "mine": "Your own sentence, with your translation and the meaning you %s."
                    % ("typed" if (s.get("mine") or {}).get("own") else "chose"),
        }[src]
        # A PAIR FROM OUTSIDE TATOEBA (lib/outside/): named, credited and licensed as its collection asks
        outside = src in ("tatoeba", "pivot") and o.get("collection") not in (None, "", "tatoeba")
        if outside:
            o["name"] = o.get("name") or COLLECTIONS.get(o["collection"], o["collection"])
            o["says"] = ("A sentence and its translation from %s, each translated from a third language by "
                         "people: check it with care." % o["name"] if src == "pivot" else
                         "A sentence and its translation, both by people, from %s." % o["name"])
            if raw.get("licence"):
                o["licence"] = raw["licence"]
        elif src in LICENCES:
            o["licence"] = LICENCES[src]
        if src == "added" and own:
            o["says"] = "A sentence and its meaning, both typed by you."
        # TAKEN IN FROM ANOTHER PERSON'S EXPORT (a0.8.11, lib/wordsexport.py): theirs, never said to be the learner's;
        # a collection's sentence keeps the collection's credit and licence
        if src == "mine" and raw.get("taken") is True:
            o["says"] = "A sentence from another person's Words, with their translation and the meaning they gave."
        if src == "added" and (added or {}).get("taken"):
            o["says"] = "A sentence and its meaning from another person's Words."
        if src in ("mine", "added") and raw.get("licence"):
            o["licence"] = raw["licence"]
    elif added and own:
        o = {"source": "added", "says": "The word and its meaning, both typed by you."}
    else:
        o = {"source": "dictionary", "says": "The word alone, with its meaning from the dictionary."}
    if added:
        o["added"] = (added.get("at") or "")[:10]
        if added.get("taken"):
            if s is None and own:
                o["says"] = "The word and its meaning, from another person's Words."
            o["says"] = "Taken in by you on %s. %s" % (o["added"], o["says"])
        else:
            o["says"] = "Added by you on %s. %s" % (o["added"], o["says"])
    return o


def _note(o, picture=None, before=False):
    """The origin in one footnote line, and the pictogram's credit in ARASAAC's words.

    `before` (fixes.md 18 `source-note`, RULE_NOTE_AFTER): the line drawn under the exercise BEFORE the answer, with
    nothing that may name it -- a Wiktionary entry's name (the missing word, in 70 % of its gaps), a story's title (in
    a collection's credit) and the links and citation; the collection's name and the licence stay.  The full line is
    the exercise's `footnotes`, shown once the answer is given and copied into a deck."""
    bits = []
    before = before and RULE_NOTE_AFTER
    if o.get("tatoeba"):
        # a pivot's three sentences are told apart by their languages; a direct pair's two need not be
        three = len(o["tatoeba"]) > 2
        nums = ", ".join("#%s%s%s" % (t.get("no"), " by %s" % t["by"] if t.get("by") else
                                       " by an author not known" if t.get("by", "") is None else "",
                                       " (%s)" % (t.get("name") or t["lang"]) if three and t.get("lang") else "")
                         for t in o["tatoeba"] if isinstance(t, dict))
        bits.append("Tatoeba %s" % nums)
    elif o["source"] in ("tatoeba", "pivot") and o.get("collection") in (None, "", "tatoeba"):
        bits.append("Tatoeba")
    if o.get("via"):
        bits.append("through %s%s" % (o.get("via_name") or o["via"],
                                      ": %s" % _clean(o["mid"]) if o.get("mid") else ""))
    if o.get("entry"):
        bits.append("Wiktionary" if before else "Wiktionary, %s" % _clean(o["entry"]))
    if (o.get("source") == "solo" or o.get("collection") not in (None, "", "tatoeba")) and not o.get("tatoeba"):
        if before:
            bits.append(_clean(o.get("name") or COLLECTIONS.get(o.get("collection") or "", "") or ""))
        else:
            bits.append(_clean(o.get("credit") or o.get("name") or ""))
            if o.get("link"):
                bits.append(_clean(o["link"]))
            if o.get("link_other"):
                bits.append(_clean(o["link_other"]))
            if o.get("cite"):
                bits.append(_clean(o["cite"]))
    if o.get("book"):
        # a book's chunk number is not said (a0.8.5's look-and-use review): a learner does not know it; `place` keeps it
        place = o.get("place") if o.get("kind") != "book" else ""
        bits.append("%s%s%s" % ("the %s " % o["kind"] if o.get("kind") in ("book", "video") else "",
                                _clean(o["book"]), ", %s" % _clean(place) if place else ""))
    if o.get("licence"):
        bits.append(o["licence"])
    # the bits follow the full stop of "says", so the first begins as a sentence does ("… you saved. The video …")
    tail = "; ".join(b for b in bits if b)
    line = "[^o]: %s%s" % (o["says"], (" " + tail[:1].upper() + tail[1:] + ".") if tail else "")
    pics = [picture] if isinstance(picture, int) else list(picture or ())
    if pics:
        line += "\n[^p]: Pictogram%s %s. %s" % ("s" if len(pics) > 1 else "", ", ".join(str(p) for p in pics),
                                                CREDIT_SHORT)
    return line


CREDIT_SHORT = ("Pictograms author: Sergio Palao. Origin: ARASAAC (http://www.arasaac.org). "
                "License: CC (BY-NC-SA). Owner: Government of Aragon (Spain)")


def reading_of(code, head):
    """{"reading", "translit"} of a word from the installed dictionary, as a deck's
    vocab card gets them (lookup's hit: `reading` is Japanese kana, `translit` the
    romanisation), or {} with no dictionary.  Tests replace this."""
    try:
        import lookup                                          # noqa: E402
        if not lookup.available(code):
            return {}
        res = looked(code, head) or {}
        for w in res.get("words") or ():
            for h in w.get("hits") or ():
                if fold(h.get("headword"), code) == fold(head, code):
                    if h.get("reading") or h.get("head_sound") or not w.get("listed"):
                        return {"reading": h.get("reading") or "", "translit": h.get("head_sound") or ""}
            # A LIST OF SOUNDS (a0.8.5, lib/soundlist.py): the word as the list holds it, saying whose ("from")
            ls = w.get("listed")
            if ls and ls.get("sound") and fold(w.get("word") or head, code) == fold(head, code):
                return {"reading": "", "translit": ls["sound"], "from": (ls.get("source") or {}).get("name") or ""}
    except Exception:                                          # a reading is a help, never a fault
        return {}
    return {}


# ---------------------------------------------------------------- the sentence's reading

_LATIN_PUNCT = str.maketrans({"؟": "?", "،": ",", "؛": ";", "。": ".", "、": ",", "！": "!", "？": "?",
                              "：": ":", "；": ";", "，": ",", "।": ".", "«": "\"", "»": "\""})
BLANK_READING = "＿＿"
BLANK_TRANSLIT = "___"


# ---------------------------------------------------------------- Hindi's line (a0.8.5)
#
# a0.8.5, the seven points, the other languages (the owner, 2026-12-21:
# "all the fixes"): a word the dictionary does not hold was a gap ("…") although Devanagari spells its sound -- 711 of
# 12,727 words of 2,000 Tatoeba sentences, 30 % of the sentences.
# A1 + A5 (hi_unread): a spelling the dictionary holds otherwise (a nuqta written or left out -- गलत is said ġalat, the
# owner's choice --, the anusvara for the candrabindu and back, a half nasal for the anusvara) reads as the
# dictionary's; a hyphenated pair half by half; figures as figures; anything else BY ITS LETTERS (translit.hi_letters),
# marked as a GUESS (the word carries "guess", the page draws it lighter: the Persian line's mark)
RULE_HI_LETTERS = True
# A4 (hi_said): the dictionary's IPA decides a schwa its romanisation disagrees on (intazār, kripyā), and an inflected
# form drops its stem's schwa before a vowel ending (bahneṁ); the glide one way, as said (liye, āī: hi_glide)
RULE_HI_SAID = True
# A3 (hi_spoken): the spoken line says वह vo, यह ye, ज्ञ gy, and the ah of पहला, रहना, शहर as eh
RULE_HI_SPOKEN = True
_DEVA = re.compile("[\u0900-\u097f]")


def hi_said(w, h, snd):
    """A4: the sound of one dictionary hit (`h`, of look_up's word `w`) as the line writes it."""
    if not (RULE_HI_SAID and snd):
        return snd
    import translit                                              # noqa: E402
    word = w.get("word") or ""
    if h.get("ipa") and not h.get("of_form") and fold(word, "hi") == fold(h.get("headword") or "", "hi"):
        snd = translit.hi_schwa_by_ipa(snd, h["ipa"])
    head = h.get("head_sound") or ""
    if h.get("of_form") and head and snd.startswith(head) and snd[len(head):] in ("eṁ", "oṁ", "o"):
        snd = translit.hi_syncope(head) + snd[len(head):]
    return hi_glide(snd)


def hi_glide(snd):
    """A2: the glide between two vowels written one way, as said: y between i or ī and e (लिए liye, चाहिए cāhiye,
    पिए piye), and none between any other two (आई āī, गए gae, गयी gaī, जाएगा jāegā), whatever the source wrote."""
    if not (RULE_HI_SAID and snd):
        return snd
    snd = re.sub("([aāuūeoŏ]|ai|au)y(?=[iīe])", r"\1", snd)
    return re.sub("([iī])(?=e)", r"\1y", snd)


def _hi_dictionary_sound(text):
    """The line's sound of one Hindi word as the dictionary (and its table of affix sounds) gives it, or ""."""
    import lookup                                                # noqa: E402
    res = looked("hi", text, whole=True) or {}
    ws = [x for x in res.get("words") or () if x.get("word")]
    if len(ws) != 1 or lookup._bare(ws[0]["word"], languages.get_or_default("hi")) != text:
        return ""
    return word_choice("hi", text, 0, ws[0])[0]


def _hi_spellings(word):
    """A5: the other spellings of a Hindi word a writer uses for one sound, the commonest first: a nuqta left out or
    written (क ख ग ज फ), the anusvara for the candrabindu and back, a half nasal for the anusvara."""
    w = unicodedata.normalize("NFD", word)
    out = []

    def add(x):
        x = unicodedata.normalize("NFC", x)
        if x != unicodedata.normalize("NFC", word) and x not in out:
            out.append(x)
    add(w.replace("\u093c", ""))
    spots = [k for k, ch in enumerate(w) if ch in "कखगजफ" and w[k + 1:k + 2] != "\u093c"]
    for k in spots[:4]:
        add(w[:k + 1] + "\u093c" + w[k + 1:])
    if 1 < len(spots) <= 3:
        x = w
        for k in spots[::-1]:
            x = x[:k + 1] + "\u093c" + x[k + 1:]
        add(x)
    add(w.replace("\u0902", "\u0901"))
    add(w.replace("\u0901", "\u0902"))
    add(re.sub("[नमणङञ]\u094d(?=[\u0915-\u0939])", "\u0902", w))
    for x in list(out):
        add(x.replace("\u0902", "\u0901"))
    return out


def hi_unread(word):
    """A1 + A5: (the sound of a Hindi word the dictionary leaves unread, what its popover says) -- ("", None) where
    nothing reads it."""
    import translit                                              # noqa: E402
    import wordsound                                             # noqa: E402
    if not RULE_HI_LETTERS or not word:
        return "", None
    if not _DEVA.search(word) or as_itself(word):
        return "", None                     # Latin letters and figures (१७६३ 1763): the line's own as_itself, for every language
    for other in _hi_spellings(word):
        snd = _hi_dictionary_sound(other)
        if snd:
            return snd, {"how": wordsound.HOW_SPELLING, "said": wordsound.HOW_SAID[wordsound.HOW_SPELLING] % other}
    if "-" in word.strip("-"):
        parts, guess = [], False
        for part in word.strip("-").split("-"):
            snd = _hi_dictionary_sound(part) if part else ""
            if not snd:
                snd, info = hi_unread(part)
                guess = guess or bool(info and info.get("guess"))
            if not snd:
                return "", None
            parts.append(snd)
        return "-".join(parts), (_hi_guess() if guess else None)
    snd = translit.hi_letters(word)
    return (snd, _hi_guess()) if snd else ("", None)


def _hi_guess():
    import wordsound                                             # noqa: E402
    why = wordsound.HOW_SAID[wordsound.HOW_LETTERS]
    return {"how": wordsound.HOW_LETTERS, "said": why, "guess": why}   # mark_guess's reason (word_info)


# A3: the ah of a first syllable said eh before a consonant or a last schwa (पहला pehlā, रहना rehnā, शहर śehar, बहन
# behan, महल mehal); never before a vowel (कहा kahā, रहा rahā, पहुँच)
_HI_CONS = "bcdfgjklmnpqrstvxzṭḍṇṛśñṅġ"
_HI_AH = re.compile("a(?=h(?:[%s]|a[%s]h?$|$))" % (_HI_CONS, _HI_CONS))


def hi_spoken(word, sound):
    """A3: how a Hindi word is SAID where that differs from its written sound, or "": the short checked list of
    lib/lang/hi.lookup.json `line.spoken` (वह vo, यह ye), ज्ञ gy, and the ah said eh."""
    if not (RULE_HI_SPOKEN and sound):
        return ""
    import lookup                                                # noqa: E402
    said = ((lookup.rules(languages.get_or_default("hi")).get("line") or {}).get("spoken") or {}).get(word)
    if said is None:
        said = sound
        if "ज्ञ" in word:
            said = said.replace("jñ", "gy")
        m = re.match("[^aāiīuūeoŏ]*", said)
        if m and _HI_AH.match(said, m.end()):
            said = said[:m.end()] + "e" + said[m.end() + 1:]
    return said if said != sound else ""


def hi_line_word(text, i, w, sound, info):
    """Hindi only (A1, A3, A5): the line's (sound, popover facts) of one word, the gaps read and the spoken form
    said."""
    import lookup                                                # noqa: E402
    word = w.get("word") or ""
    bare = lookup._bare(word, languages.get_or_default("hi"))
    sound = hi_glide(sound)
    if not sound:
        sound, more = hi_unread(bare)
        sound = hi_glide(sound)
        if more:
            at = i + max(0, word.find(bare)) if bare else i
            info = dict(info or {}, at=at, len=len(bare), alts=[], pos="", **more)
    sp = hi_spoken(bare, sound)
    if sp:
        at = i + max(0, word.find(bare)) if bare else i
        info = dict({"how": "", "said": "", "alts": [], "pos": "", "at": at, "len": len(bare)}, **(info or {}))
        info["spoken"] = sp
    return sound, info


def sentence_tokens(code, text, readings=None, choice=None, studied=None, parse=None, english=None, other=None,
                    listed=None):
    """The words of a target sentence with their reading and transliteration:
    [(start, end, reading, translit)] over `text`, in order, or [] where nothing here
    can say (no dictionary, no analyzer).  Tests replace this.

    `readings`, {start of the word in `text`: sound}, are the analyzer's of the words the
    dictionary leaves unread, kept in the pack (pack_readings); a word they do not read is
    read by the closed table of affix sounds (lib/wordsound.py), else it stays a gap.

    Where they come from is where the rest of Parseh gets them: a Japanese or Chinese
    sentence is cut and read by lib/words.py (SudachiPy's kana, pypinyin's pinyin: the
    proposal a chunk's word line starts from); any other script by the dictionary,
    word by word (lib/lookup.py: each hit's `translit`, the form's own sound where the
    source gives one -- xaridam, not xaridan).  A machine's reading, as a deck's vocab
    card's is the dictionary's: a help to read the sentence, never graded.

    a0.8.5: each word may carry a fifth item, what the line's popover says of it (`word_choice`: how its sound was
    chosen, the other sounds of its form, its spoken sound); `choice` ({start: the pack's stored choice}, pack_choice),
    `studied` ((start, end, {entry}) of the word the card studies) and `parse` ({start: (part of speech, lemma)}, the
    analyzer's where the line is made) choose among a word's sounds.  `english`, the sentence's English where the line
    knows it, is a cue for an Arabic verb's person and a name (lib/wordarabic.py, Arabic's own rules); `other`, the
    sentence's translations in Latin letters (wordnames.other_side), read for a name the line leaves a gap (Arabic and
    Persian: lib/wordnames.py, last in the order)."""
    L = languages.get_or_default(code)
    out = []
    if L.code == "ar" and RULE_TRANSLIT_CHOICE and RULE_TRANSLIT_ARABIC:
        try:
            import wordarabic                                    # noqa: E402
            return wordarabic.sentence_tokens(code, text, readings, choice, studied, parse, english, other)
        except Exception:                                        # a reading is a help, never a fault
            return []
    try:
        if L.words:
            import words as wordcut                              # noqa: E402
            if wordcut.available(L.code):
                pairs = wordcut.propose(text, L.code)
                infos = _cut_infos(L, text, pairs) if RULE_TRANSLIT_CHOICE else [None] * len(pairs)
                at = 0
                for (surface, reading), info in zip(pairs, infos):
                    i = text.find(surface, at)
                    if i < 0:
                        return []
                    at = i + len(surface)
                    if L.reading_label:                          # Japanese: kana over the words
                        tok = (i, at, reading or surface, "")
                    else:                                        # Chinese: pinyin is its transliteration
                        if info and info.get("written") is not None:
                            reading = info["written"]            # the citation tones (wordsound.zh_tones)
                        tok = (i, at, "", reading or ("" if surface.strip() and
                                                      unicodedata.category(surface[0])[0] in "LN"
                                                      else surface))
                    out.append(tok + (info,) if info else tok)
                return out
        import lookup                                            # noqa: E402
        if not lookup.available(L.code):
            return []
        res = looked(L.code, text, whole=True) or {}      # a0.8.7, units: every word, a word twice read twice
        at = 0
        for w in res.get("words") or ():
            word = w.get("word") or ""
            i = text.find(word, at)
            if not word or i < 0:
                continue
            at = i + len(word)
            hits = w.get("hits") or ()
            h = hits[0] if hits else {}
            if L.reading_label:
                same = hits and fold(h.get("headword"), code) == fold(word, code)
                out.append((i, at, (h.get("reading") if same else "") or word, ""))
            elif RULE_TRANSLIT_CHOICE:
                sound, info = word_choice(code, text, i, w, readings, choice, studied, parse, listed=listed)
                if L.code == "hi":
                    sound, info = hi_line_word(text, i, w, sound, info)
                # the word as the lists hold it, without the punctuation the lookup leaves on it («جیمز،»: the hand
                # list's name was missed, the build read it; the integration, a0.8.5)
                named = lookup._bare(word, L) or word
                if not sound and L.code == "fa":
                    sound, info = clitic_sound(code, named, w)
                if not sound and L.code == "fa":                 # the list asked first (in word_choice): a name the
                    sound, info = name_sound(code, named, other)  # list holds takes its sound; last, a name's guess
                elif L.code == "fa" and info and info.get("from"):
                    sound, info = list_or_name(code, named, other, sound, info)
                out.append((i, at, "", sound, info) if info else (i, at, "", sound))
            else:
                sound = own_sound(w, h, code)
                # a "sound" in the language's own script is the source's spelling, not a transliteration
                # (Wiktionary leaves که as it is): that word is unknown to the line
                if any(L.has_script(ch) for ch in sound):
                    sound = ""
                if not sound:
                    sound = unread_sound(code, text, i, w, readings)
                if L.code == "hi" and not sound:
                    sound = hi_line_word(text, i, w, sound, None)[0]
                out.append((i, at, "", sound))
    except Exception:                                            # a reading is a help, never a fault
        return []
    return out


# A WORD AND ITS SPOKEN ENDING (the integration, a0.8.5): «خونه‌تون», «خونه تون» joined by mend_text, read by the
# lookup as خانه + the spoken -تون; the line had no sound for it (… or, apart, تون as توان tavun): the word's own
# sound and the ending's, xune-tun, dast-etun
_SPOKEN_CLITICS = {"تون": "tun", "مون": "mun", "شون": "šun"}


def clitic_sound(code, word, w):
    """(sound, popover facts) of a Persian word that is a word and a spoken personal ending, where the lookup read the
    ending as one (its hits' `spoken.pieces`); ("", None) otherwise."""
    try:
        piece = next((p.get("text") for h in w.get("hits") or () for p in (h.get("spoken") or {}).get("pieces") or ()
                      if p.get("role") == "clitic" and p.get("text") in _SPOKEN_CLITICS), None)
        if not piece or not word.endswith(piece) or len(word) <= len(piece) + 1:
            return "", None
        stem = word[:-len(piece)].rstrip(_ZW)
        toks = sentence_tokens(code, stem)
        stem_sound = toks[0][3] if len(toks) == 1 else ""
        if not stem_sound or "-" in stem_sound:
            return "", None
        glue = "-" if stem_sound[-1:] in "aeiouāēīōû" else "-e"
        return stem_sound + glue + _SPOKEN_CLITICS[piece], {"how": "sentence", "said": "the word and its spoken ending",
                                                             "alts": [], "pos": ""}
    except Exception:                                            # a reading is a help, never a fault
        return "", None


def _hand_name(code, word):
    """The hand list of names' sound of `word` (`line.names` in the language's lookup.json), or ""."""
    import wordnames                                             # noqa: E402
    if not wordnames.RULE_NAMES_FA:
        return ""
    try:
        import lookup                                            # noqa: E402
        names = (lookup.rules(code).get("line") or {}).get("names") or {}
    except Exception:
        return ""
    return wordnames.listed(code, word, names)


def list_or_name(code, word, other, sound, info):
    """A LIST'S SOUND AGAINST THE NAME OF THE OTHER SIDE (a0.8.5; the coordinator, 2026-12-21, settled by a reader's
    150 words): where the sentence's other side shows a name whose consonants agree with the WHOLE word --
      - the list's word with an ending gives way to the name guess (a composition against evidence about this word);
      - the list's word as written keeps its sound where its vowels can be the name's (wordnames.vowels_agree), and
        gives way to the name guess where they cannot (کلی kolli for Kelly, لری lori for Larry, دنا denā for Dana:
        the list holds another word written the same).
    Whichever loses goes into `alts`, and the word is a guess whenever the two differ.  (sound, info)."""
    import wordnames                                             # noqa: E402
    if not (wordnames.RULE_NAMES_FA and other):
        return sound, info
    g = wordnames.name_guess(code, word, other)
    if not g or g == sound:
        return sound, info
    stem = info.get("list_guess") == GUESS_LIST_STEM
    if not stem and wordnames.vowels_agree(sound, wordnames.name_of(code, word, other)):
        info = dict(info, alts=list(info.get("alts") or ()) + [{"sound": g, "pos": "name", "meaning": GUESS_NAME_DIFFERS}],
                    list_guess=info.get("list_guess") or GUESS_NAME_DIFFERS)
        return sound, info
    why = GUESS_LIST_STEM if stem else "the list of sounds' word as written"
    lost = [{"sound": sound, "pos": info.get("pos") or "", "meaning": why + " (%s)" % info.get("from", "")}]
    return g, {"how": "name", "said": wordnames.GUESS_NAME, "alts": lost + list(info.get("alts") or ()),
               "pos": "name", "guess": wordnames.GUESS_NAME}


def name_sound(code, word, other=None):
    """(sound, popover facts) of a Persian word nothing else reads, LAST in the order: the hand list of names
    (`line.names` in fa.lookup.json), then the name the other side writes (wordnames.name_guess, a guess); ("", None)
    otherwise.  THE ONE PATH for a list of sounds (KaamelDict) is word_choice's list_sound, just before this: it
    gives way to the hand list of names (_hand_name), so the order stays the dictionary, the rules, the hand lists,
    the list, the name guess -- a name the list holds takes the list's sound and is no guess (ادوارد edvārd)."""
    import wordnames                                             # noqa: E402
    if not wordnames.RULE_NAMES_FA:
        return "", None
    try:
        import lookup                                            # noqa: E402
        names = (lookup.rules(code).get("line") or {}).get("names") or {}
    except Exception:
        names = {}
    snd = wordnames.listed(code, word, names)
    if snd:
        return snd, {"how": "name", "said": "a name", "alts": [], "pos": "name"}
    snd = wordnames.name_guess(code, word, other)
    if snd:
        return snd, {"how": "name", "said": wordnames.GUESS_NAME, "alts": [], "pos": "name",
                     "guess": wordnames.GUESS_NAME}
    return "", None


def _entry_facts(code, eid):
    """{"pos", "senses", "headword"} of dictionary entry `eid`, for a sound the table composed through an entry the
    lookup did not name (a word the dictionary does not hold at all)."""
    try:
        import lookup                                            # noqa: E402
        c = lookup._conn(languages.get_or_default(code).code)
        row = c.execute("SELECT pos, sense, headword FROM entry WHERE id = ?", (eid,)).fetchone() if c else None
    except Exception:
        row = None
    return {"pos": row[0] or "", "senses": [row[1] or ""], "headword": row[2] or ""} if row else {}


_STALE_TAGS = ("archaic", "obsolete", "dated")
_STALE = {}


def entry_stale(code, eid):
    """Does the dictionary mark every line of entry `eid` archaic or obsolete (its `sense_tags`, a line each)?"""
    return entry_lines(code, eid)[0]


def entry_lines(code, eid):
    """(every line archaic or obsolete, how many lines are not) of dictionary entry `eid`: the choice's weight of an
    entry (wordsound.choose, 3: کردن "to do" has many, کرد "Kurd" one)."""
    if eid is None:
        return False, 0
    k = (code, eid)
    if k not in _STALE:
        try:
            import lookup                                        # noqa: E402
            c = lookup._conn(languages.get_or_default(code).code)
            row = c.execute("SELECT sense, sense_tags FROM entry WHERE id = ?", (eid,)).fetchone() if c else None
        except Exception:
            row = None
        stale, live = False, 0
        if row and row[0]:
            lines = [x for x in (row[0] or "").split("\n")]
            tags = (row[1] or "").split("\n")
            tags += [""] * (len(lines) - len(tags))
            old = [any(t in (tags[i] or "").split(",") for t in _STALE_TAGS)
                   for i, line in enumerate(lines) if line.strip()]
            stale = bool(old) and all(old)
            live = sum(1 for x in old if not x)
        if len(_STALE) > 50000:
            _STALE.clear()
        _STALE[k] = (stale, live)
    return _STALE[k]


_RANKS = {}


def headword_rank(code, headword):
    """The headword's place in the language's frequency list (corpus/<key>.freq.txt, 1 the commonest), 0 where the
    list or the word is not there: the choice's weight of an entry beside its live lines (wordsound.choose, 3)."""
    path = None
    try:
        import getfreq                                           # noqa: E402
        path = getfreq.path_for(code)
        st = os.stat(path)
    except (OSError, ImportError, KeyError):
        return 0
    k = (path, st.st_mtime_ns)
    if k not in _RANKS:
        _RANKS.clear()
        ranks = {}
        with open(path, encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                w = line.strip()
                if w and w not in ranks:
                    ranks[w] = i
        _RANKS[k] = ranks
    return _RANKS[k].get(headword or "", 0)


def _said_how(got):
    """What the popover says of how a sound was chosen: "chosen by the sentence: a preposition"."""
    import wordsound                                             # noqa: E402
    how = got.get("how") or ""
    said = wordsound.HOW_SAID.get(how, "")
    if not said and how:
        import wordarabic                                        # noqa: E402
        said = wordarabic.HOW_SAID.get(how, "")
    pos = wordsound.pos_said(got.get("pos"))
    if how in (wordsound.HOW_SENTENCE, wordsound.HOW_ANALYZER) and pos:
        said += ": " + pos
    return said


def word_choice(code, text, i, w, readings=None, choice=None, studied=None, parse=None, english=None, listed=None):
    """(the sound the line shows for one word, what its popover says) -- a0.8.5, the brief's A.

    The candidates are every sound OF THIS VERY FORM: the dictionary's own for each entry it reached the word under
    (own_sound, each hit: its guards stay -- نکرد is never kard, هستند never budan), and the table of affix sounds'
    compositions through each entry its stem's sound comes from (wordsound.affix_ways: کنارت kenārat, konārat).  The
    choice is wordsound.choose's: the studied entry, the analyzer's (the pack's stored choice, `choice`, or `parse`
    here), most entries, the first.  A word the dictionary leaves unread keeps the analyzer's reading the pack holds
    (`readings`).  The popover's facts: {"how", "said", "alts", "spoken"}; None where there is nothing to say.
    a0.8.5 (more Persian sounds): a word nothing of that reads, nor the hand list, takes a list of sounds' (`listed`,
    the pack's: pack_listed; None asks this computer's lists, lib/soundlist.py), its facts saying whose sound it is
    ("from") and, where the spelling has several, that it is a guess ("list_guess")."""
    import lookup                                                # noqa: E402
    import wordsound                                             # noqa: E402
    L = languages.get_or_default(code)
    word = w.get("word") or ""
    hits = w.get("hits") or ()
    bare = lookup._bare(word, L)
    at = i + max(0, word.find(bare)) if bare else i
    cands = []
    for h in hits:
        snd = own_sound(w, h, code)
        if L.code == "hi":
            snd = hi_said(w, h, snd)
        if L.code == "fa" and snd and h.get("of_form"):
            snd = wordsound.fa_modern(word, snd, h.get("said") or "", h.get("headword") or "")   # šunīda: šenide
        if snd and not any(L.has_script(ch) for ch in snd):
            cands.append({"sound": snd, "entry": h.get("entry"), "pos": h.get("pos") or "",
                          "meaning": h.get("senses") or "", "headword": h.get("headword") or "", "own": True,
                          "stale": entry_stale(code, h.get("entry")), "lines": entry_lines(code, h.get("entry"))[1],
                          "rank": headword_rank(code, h.get("headword")),
                          "variant": wordsound.variant(L.code, h.get("note") or "", snd)})
    doubled = L.code == "fa" and RULE_FA_UNWRITTEN_DOUBLE and any(
        c["own"] and wordsound.fa_unwritten_double(word, c["sound"]) for c in cands)
    if doubled:
        for c in cands:                         # سرم: serram (سرّ's form) competes with saram (سر + -am)
            c["own"] = False
    paths = {}
    if RULE_TRANSLIT_AFFIX_SOUNDS:
        try:
            ways = wordsound.affix_ways(code, word, {h.get("entry") for h in hits} if hits and not doubled else None)
        except Exception:                                        # a reading is a help, never a fault
            ways = {}
        facts = {h.get("entry"): h for h in hits}
        for snd, way in ways.items():
            paths[snd] = way["path"]
            for e in way["entries"]:
                h = facts.get(e) or _entry_facts(code, e)
                cands.append({"sound": snd, "entry": e, "pos": h.get("pos") or "", "meaning": h.get("senses") or "",
                              "headword": h.get("headword") or "", "own": False, "stale": entry_stale(code, e),
                              "lines": entry_lines(code, e)[1], "rank": headword_rank(code, h.get("headword"))})
    stored = (choice or {}).get(at) or {}
    if stored.get("fill"):
        # the rule says which part of speech it is (a preposition taking the ezafe): that entry's sound, if one --
        # without the ezafe the entry's own sound says in it (بدون: IPA [be.d̪úː.ne], romanised bedun-e: bedun)
        snd = list(dict.fromkeys(_ezafe_free(code, c.get("entry"), c["sound"]) for c in cands
                                 if c.get("sound") and (c.get("pos") or "") == stored["pos"]))
        stored = dict(stored, sound=snd[0], how=wordsound.HOW_SENTENCE) if len(snd) == 1 else {}
    ar = None
    if L.code == "ar" and RULE_TRANSLIT_ARABIC:
        import wordarabic                                        # noqa: E402
        ar = wordarabic.decide(code, text, i, w, cands, english)
        cands = ar["cands"]
        if ar["sure"]:
            stored = {"sound": ar["sure"][0], "how": ar["sure"][1], "pos": ar["sure"][2]}
        elif stored.get("sound") and wordarabic.RULE_AR_ANALYZER_SNAP and cands:
            # the analyzer chooses the word; the dictionary says it, and the sentence's cues its person and mood.
            # Its full form is matched first (aḥḍara: its line's aḥḍur is a jussive the sentence does not ask for)
            by = {c["sound"]: c for c in cands}
            near = by.get(stored.get("full") or "") or by.get(stored["sound"]) \
                or wordarabic.nearest(stored.get("full") or stored["sound"], cands) \
                or wordarabic.nearest(stored["sound"], cands)
            if near and ar["cue"] and ar["cue"][1] != wordsound.HOW_FIRST and stored.get("lemma_only") and \
                    wordarabic.RULE_AR_LEMMA_ONLY:
                # Farahidi chose the lemma only: its person, voice and form are its analyses' order, not a choice
                # (قلت: the lemma قال is "say" and "nap", and qilta, "you napped", came first).  The sentence's cue
                # among the dictionary's sounds says them (qultu) -- a cue the sentence, the English or the list of
                # commonest readings decided, never the dictionary's first form alone (measured on Tatoeba's marked
                # words: the first form broke 5 and mended 2; the others mended 7 and broke 3)
                near = next((c for c in cands if c["sound"] == ar["cue"][0]), None) or near
            if near and wordarabic.RULE_AR_TEXT_VOWELS and wordarabic.agrees(
                    w.get("word") or "", near["sound"], near.get("pos") or "") is False:
                # the page's own vowels say otherwise (عُمّد ʿummida, never the dictionary's ʿammada): the analyzer's
                # own sound where they allow it (the dictionary may hold no passive), else the nearest they allow
                own = [x for x in (stored.get("full"), stored["sound"]) if x and wordarabic.agrees(
                    w.get("word") or "", x, stored.get("pos") or "")]
                ok = [c for c in cands if wordarabic.agrees(w.get("word") or "", c["sound"], c.get("pos") or "")
                      is not False]
                if own:
                    near = None                  # its sound where that fits the marks, else its full form
                    stored = dict(stored, sound=stored["sound"] if stored["sound"] in own else own[0])
                elif ok:
                    near = wordarabic.nearest(stored.get("full") or stored["sound"], ok) or ok[0]
            if near:
                cue = ar["cue"] and next((c for c in cands if c["sound"] == ar["cue"][0]), None)
                mood = (near.get("feats") or {}).get("mood") or ""
                if cue and (cue.get("entry") == near.get("entry") or (
                        mood and "ind" not in mood and mood != (cue.get("feats") or {}).get("mood"))):
                    near = cue                   # a jussive or subjunctive nothing in the sentence asks for (aḥḍur)
                stored = dict(stored, sound=near["sound"], pos=near.get("pos") or stored.get("pos") or "")
        elif not stored.get("sound") and ar["cue"]:
            stored = {"sound": ar["cue"][0], "how": ar["cue"][1], "pos": ar["cue"][2], "_cue": True}
        if wordarabic.RULE_AR_TEXT_VOWELS and stored.get("sound") and not ar["sure"] and wordarabic.agrees(
                w.get("word") or "", stored["sound"], stored.get("pos") or "") is False:
            # no dictionary sound fits the page's marks either: the analyzer's own other reading that does
            alt = next((a for a in stored.get("alts") or () if wordarabic.agrees(
                w.get("word") or "", a.get("sound") or "", a.get("pos") or "")), None)
            if alt:
                stored = dict(stored, sound=alt["sound"], pos=alt.get("pos") or stored.get("pos") or "")
    analyzer_said = ""
    if RULE_TRANSLIT_PACK_READINGS and readings and readings.get(at):
        analyzer_said = readings[at]                             # the analyzer's reading of a word left unread
    elif stored.get("sound") and stored["sound"] not in {c["sound"] for c in cands} and not (ar and (
            ar["sure"] or stored.get("_cue"))):
        analyzer_said = stored["sound"]                          # the analyzer's own (Arabic: Farahidi's vowels)
    st = None
    if studied and i < studied[1] and i + len(word) > studied[0]:
        st = set(studied[2] or ())
    upos, lemma = ("", "")
    if not stored and parse:
        upos, lemma = parse.get(at) or ("", "")
    got = wordsound.choose(cands, st, upos, lemma, fold=lambda x: lookup._fold(x, L), code=L.code,
                           prefer=(stored.get("sound"), stored.get("how") or wordsound.HOW_SENTENCE,
                                   stored.get("pos") or ""))
    if analyzer_said and not (got and got["how"] == wordsound.HOW_STUDIED):
        alts = [a for a in (stored.get("alts") or []) if a.get("sound") != analyzer_said]
        for c in cands:
            if c["sound"] != analyzer_said and c["sound"] not in {a["sound"] for a in alts}:
                alts.append({"sound": c["sound"], "pos": c.get("pos") or "", "meaning": wordsound._meaning(c)})
        got = {"sound": analyzer_said, "how": wordsound.HOW_ANALYZER, "pos": stored.get("pos") or "", "alts": alts}
    over = None
    if got and got["how"] == wordsound.HOW_FIRST and L.code == "fa" and RULE_LIST_OVER_FIRST:
        ls = list_sound(code, bare or word, at, listed, upos)
        if list_over_first(ls, got["sound"], {a["sound"] for a in got["alts"]}):
            over = ls["source"]["name"]
            got = {"sound": ls["sound"], "how": "", "pos": got.get("pos") or "",
                   "alts": [a for a in got["alts"] if a["sound"] != ls["sound"]] +
                   [{"sound": got["sound"], "pos": "", "meaning": ""}]}
    if not got:
        hs, hp = hand_sound(code, bare or word)
        if hs:
            return hs, ({"how": "", "said": "", "alts": [], "pos": hp, "at": at, "len": len(bare or word),
                         "rule_pos": hp} if hp else None)
        ls = None if _hand_name(code, bare or word) else list_sound(code, bare or word, at, listed, upos)
        if ls:
            return ls["sound"], {"how": "", "said": "", "alts": ls.get("alts") or [], "pos": ls.get("pos") or "",
                                 "at": at, "len": len(bare or word), "from": ls["source"]["name"],
                                 "list_guess": GUESS_SEVERAL if ls.get("several") else (
                                     GUESS_LIST_STEM if ls.get("stem") else "")}
        fs, why = spoken_form_sound(code, bare or word, w)
        if fs:
            return fs, {"how": "", "said": why, "alts": [], "pos": "", "at": at, "len": len(bare or word),
                        "guess": GUESS_SPOKEN_FORM, "spoken_form": True}
        return "", None
    sound = got["sound"]
    info = {"how": got["how"], "said": _said_how(got), "alts": got["alts"], "pos": got.get("pos") or "", "at": at,
            "len": len(bare or word)}
    if over:
        info["from"] = over                                      # the popover credits the list
    if ar and got["how"] not in (wordsound.HOW_STUDIED, wordsound.HOW_ANALYZER) and (
            (ar["guess"] and (stored.get("_cue") or got["how"] in (wordsound.HOW_FIRST, wordsound.HOW_MOST)))
            ) and got["alts"]:
        mark_guess(info, __import__("wordarabic").GUESS_FORM)   # a verb form chosen with nothing deciding
    if stored.get("rule"):
        info["rule_pos"] = stored.get("pos") or ""                # the line's own rule chose (تو "in")
    if RULE_TRANSLIT_SPOKEN:
        if L.code == "fa":
            info["spoken"] = wordsound.fa_spoken(bare or word, sound, paths.get(sound))[0]
        elif L.code == "ar" and stored.get("full") and stored["full"] != sound:
            # the line says the word at a pause; the full form, with its case ending, is the written one
            info["spoken"], info["full"] = sound, stored["full"]
    if not info["alts"] and not info.get("spoken") and not info.get("full") and not info["how"] \
            and not info.get("rule_pos") and not info.get("guess"):
        info = None
    return sound, info


_JA_READS = {}


def ja_word_reading(surface, reading):
    """Is `reading` (hiragana) one SudachiPy's lexicon gives `surface` as a word -- not a suffix's or a prefix's -- or
    does the lexicon not hold the surface (a conjugated form: 行った)?  The dictionary's other readings of a form
    include a dialect's and a rare one (手紙 てがん, 来年 でねん, 一番 ひとつがい): the reader found 17 of 100
    popovers listing one; the lexicon of the reader's own cutter keeps the ones in use."""
    if surface not in _JA_READS:
        try:
            from sudachipy import Dictionary                     # noqa: E402
            if "_dict" not in _JA_READS:
                _JA_READS["_dict"] = Dictionary()
            ms = _JA_READS["_dict"].lookup(surface)
            got = {"".join(chr(ord(c) - 0x60) if 0x30A1 <= ord(c) <= 0x30F6 else c for c in m.reading_form())
                   for m in ms if m.part_of_speech()[0] not in ("接尾辞", "接頭辞")}
            any_at_all = bool(len(ms))
        except Exception:                                        # no lexicon: keep the dictionary's word
            got, any_at_all = set(), False
        if len(_JA_READS) > 20000:
            d = _JA_READS.get("_dict")
            _JA_READS.clear()
            if d is not None:
                _JA_READS["_dict"] = d
        _JA_READS[surface] = (got, any_at_all)
    got, any_at_all = _JA_READS[surface]
    return reading in got if any_at_all else True


def _cut_infos(L, text, pairs):
    """What the popover says of each word a Japanese or Chinese cutter gave (`pairs`, [(surface, reading)]): the
    spoken form (Japanese's particles, Chinese's tone changes), the other readings of the same form (Japanese: the
    dictionary's; Chinese: a character alone, pypinyin's heteronyms), and for Chinese the citation tones written."""
    import wordsound                                             # noqa: E402
    out = [None] * len(pairs)
    try:
        if L.reading_label:
            import words as wordcut                              # noqa: E402
            morph = wordcut._japanese_words(text, wordcut.rules(L.code))
            if [m[0] for m in morph] != [p[0] for p in pairs]:
                morph = [None] * len(pairs)
            import lookup                                        # noqa: E402
            ok = lookup.available(L.code)
            for k, ((surface, reading), m) in enumerate(zip(pairs, morph)):
                info = {}
                if RULE_TRANSLIT_SPOKEN and m:
                    said = reading or surface
                    for ms, pos, _df in m[3][::-1]:
                        if pos and pos[0] == "助詞" and ms in wordsound.JA_PARTICLES and said.endswith(ms):
                            said = said[:-len(ms)] + wordsound.JA_PARTICLES[ms]
                        else:
                            break
                    if said != (reading or surface):
                        info["spoken"] = said
                if ok and reading and reading != surface:
                    alts = []
                    for w in (looked(L.code, surface) or {}).get("words") or ():
                        if w.get("word") != surface:
                            continue
                        for h in w.get("hits") or ():
                            r = h.get("reading") or ""
                            if r and r != reading and h.get("headword") == surface and r not in [a["sound"] for a in alts] \
                                    and ja_word_reading(surface, r):
                                alts.append({"sound": r, "pos": h.get("pos") or "",
                                             "meaning": (h.get("senses") or [""])[0]})
                    if alts:
                        info["alts"] = alts
                        info["how"], info["said"] = wordsound.HOW_ANALYZER, "how the sentence's reader reads it"
                out[k] = info or None
        else:
            tones = wordsound.zh_tones([p[0] for p in pairs])
            for k, (written, spoken, alts) in enumerate(tones):
                info = {"written": written}
                if RULE_TRANSLIT_SPOKEN and spoken:
                    info["spoken"] = spoken
                if alts:
                    info["alts"] = [a if isinstance(a, dict) else {"sound": a, "pos": "", "meaning": ""} for a in alts]
                    info["how"], info["said"] = wordsound.HOW_ANALYZER, (
                        "the commoner reading of the characters here" if not isinstance(alts[0], dict)
                        else "the dictionary's other reading")
                out[k] = info
    except Exception:                                            # a reading is a help, never a fault
        return [None] * len(pairs)
    return out


def unread_sound(code, text, i, w, readings=None, table=None):
    """THE SOUND OF A WORD THE DICTIONARY LEAVES UNREAD (`w`, one of look_up's words, at `i` in `text`), or "": the
    analyzer's reading kept in the pack (`readings`, RULE_TRANSLIT_PACK_READINGS), else the closed table of affix
    sounds' (RULE_TRANSLIT_AFFIX_SOUNDS; `table` False leaves it out).  A word's sound is its own or nothing."""
    word = w.get("word") or ""
    hs = hand_sound(code, word)[0]
    if hs:
        return hs
    ls = list_sound(code, word, i, None)
    if ls:
        return ls["sound"]
    if RULE_TRANSLIT_PACK_READINGS and readings:
        import lookup                                            # noqa: E402
        bare = lookup._bare(word, languages.get_or_default(code))
        at = i + max(0, word.find(bare)) if bare else i
        if readings.get(at):
            return readings[at]
    if RULE_TRANSLIT_AFFIX_SOUNDS and table is not False:
        try:
            import wordsound                                     # noqa: E402
            hits = w.get("hits") or ()
            return wordsound.affix_sound(code, word, {h.get("entry") for h in hits} if hits else None)
        except Exception:                                        # a reading is a help, never a fault
            return ""
    return ""


def unread_words(code, text, other=None):
    """[(start, end)] of the words of a target sentence the transliteration line leaves a gap ("…"): what the pack's
    builder asks the analyzer about (lib/wordpack.py `readings`), and what the pair's page counts.  a0.8.5 (the seven
    points, A1): the line's OWN gaps (_sentence_reading, its words' places), so the count and the card agree -- it
    took only the first dictionary hit before, and the line every sound of the form."""
    return line_gaps(code, text, other)[0]


def line_gaps(code, text, other=None, listed=None, firsts=None):
    """([(start, end)] of the words the line leaves a gap, the number of words of the line): unread_words's, and the
    words it counts among (A7: the pair page's share of words), from the same function as the line.  `firsts`, a list,
    gets (start, end, {sounds}) of each word whose sound nothing decided (the dictionary's first: a list of sounds may
    say which of its own sounds, list_over_first) -- the build keeps the list's answer for them."""
    L = languages.get_or_default(code)
    if L.words:
        return [], 0
    import lookup                                                # noqa: E402
    if not lookup.available(L.code):
        return [], 0
    # at assembly (listed NO_LIST, wordpack's readings): a gap the book's line fills only by its letters is still a gap,
    # so the analyzer reads it and the pack stores that reading, which the line takes first on every device
    letters = [] if listed is NO_LIST else None
    try:
        _said, spots = _sentence_reading(code, text, other=other, listed=listed, letters=letters)
    except Exception:
        return [], 0
    letters = set(letters or ())
    out = []
    if firsts is not None:
        ws = [w for w in _said.get("translit_words") or () if not w.get("p")]
        if len(ws) == len(spots):
            for (a, b, tr), w in zip(spots, ws):
                if tr and w.get("how") == "first":
                    core = text[a:b]
                    bare = lookup._bare(core, L) or core
                    s0 = a + max(0, core.find(bare))
                    firsts.append((s0, s0 + len(bare), {x.get("sound") for x in w.get("alts") or ()}))
    for a, b, tr in spots:
        if tr and a not in letters:
            continue
        core = text[a:b]
        bare = lookup._bare(core, L)
        if not bare:
            continue
        s0 = a + max(0, core.find(bare))
        out.append((s0, s0 + len(bare)))
    return out, len(spots)


def line_counts(code, text, other=None):
    """(words of the line, words it leaves a gap) of a target sentence (line_gaps)."""
    gaps, n = line_gaps(code, text, other)
    return n, len(gaps)


def sentence_hash(src):
    """The key of a sentence in the pack's `reading` table: the first eight bytes of the SHA-1 of its text, as a
    signed 64-bit integer (the text itself, once per unread word, made an Arabic pack a sixth larger)."""
    import hashlib
    return int.from_bytes(hashlib.sha1(src.encode("utf-8")).digest()[:8], "big", signed=True)


def pack_readings(pack, src):
    """{start: sound} the analyzer read at assembly for the words of sentence `src` the dictionary leaves unread
    (the pack's `reading` table; {} for a pack assembled without the analyzer, or before a0.8.3's readings)."""
    if pack is None or not RULE_TRANSLIT_PACK_READINGS:
        return {}
    try:
        return {at: sound for at, sound in pack.execute(
            "SELECT at, sound FROM reading WHERE src_h = ? AND sound != ''", (sentence_hash(src),))}
    except Exception:                                            # an older pack has no such table
        return {}


# a pack of a0.8.5 or later says what the lists of sounds said at its assembly, even nothing: the line then asks no
# list of this device's (pack_listed)
NO_LIST = {"_pack": True}


def pack_listed(pack, src):
    """{"_pack": True, start: {"sound", "alts", "several", "source": {"key", "name"}, "stem"}}: what a list of sounds said at
    the pack's assembly for the words of `src` nothing else read (the pack's `listed`, lib/wordpack.py readings; a0.8.5,
    more Persian sounds), so a phone, the app and a computer that never fetched the list draw the same line -- or None
    for a pack assembled before it (the line then asks this computer's lists)."""
    if pack is None:
        return None
    try:
        rows = pack.execute("SELECT at, sound, alts, several, source, name, stem FROM listed WHERE src_h = ?",
                            (sentence_hash(src),)).fetchall()
    except Exception:                                            # an older pack has no such table
        return None
    out = dict(NO_LIST)
    for at, sound, alts, several, key, name, stem in rows:
        try:
            alts = json.loads(alts or "[]")
        except ValueError:
            alts = []
        out[at] = {"sound": sound, "alts": alts, "several": bool(several), "source": {"key": key, "name": name},
                   "stem": stem or ""}
    return out


def glide_reads(code, word):
    """Whether ezafe_said's glide rule reads `word` where the line leaves it a gap and another word follows."""
    if not RULE_TRANSLIT_EZAFE_RULES or languages.get_or_default(code).code != "fa":
        return False
    w = (word or "").rstrip()
    if not (_glide(w) or w.endswith("های")) or w.endswith(("ه" + _ZW + "ی", "ه" + _ZW + "ای")):
        return False
    try:
        return bool(ezafe_sound(code, w, "", parsed=True, apart=False, _force=True))
    except Exception:                                            # a reading is a help, never a fault
        return False


def list_sound(code, word, at, listed=None, upos=""):
    """A list of sounds' answer for `word` at `at` (soundlist.listed's shape) -- the pack's where `listed` is given
    (pack_listed), else this computer's lists'; None where neither says.  Never a word the line's own ezafe glide reads
    (ezafe_said: کارهای kār-hā-ye, صدای sedā-ye): a rule, and the rules come before the list -- it read نامهای as
    نامه + ای nāme-i over the line's nām-hā-ye."""
    if glide_reads(code, word):
        return None
    if listed is not None:
        return listed.get(at) if isinstance(listed, dict) else None
    try:
        import soundlist                                         # noqa: E402
        return soundlist.listed(code, word, upos)
    except Exception:                                            # a reading is a help, never a fault
        return None


def pack_ezafe(pack, src):
    """{end offset} of the words of sentence `src` the parser found taking the ezafe when the pack was assembled (the
    pack's `ezafe` table, lib/wordezafe.py); empty for a pack assembled without the Persian analyzer, or before
    a0.8.4."""
    if pack is None or not (RULE_TRANSLIT_EZAFE_PARSED and RULE_TRANSLIT_EZAFE_SAID):
        return set()
    try:
        return {at for (at,) in pack.execute("SELECT at FROM ezafe WHERE src_h = ?", (sentence_hash(src),))}
    except Exception:                                            # an older pack has no such table
        return set()


def pack_choice(pack, src):
    """{start: {"sound", "how", "pos", "alts", "full"}}: the choices the analyzer made among a word's sounds when the pack
    was assembled (the pack's `choice`, lib/wordpack.py choices; a0.8.5), {} where it made none -- or None where the
    pack holds no parse of the sentence at all (a pack assembled without the analyzer, an older pack, a sentence not in
    the pack), so the line may ask this computer's analyzer (line_parse)."""
    if pack is None or not RULE_TRANSLIT_CHOICE:
        return None
    try:
        rows = pack.execute("SELECT at, sound, how, pos, alts, full FROM choice WHERE src_h = ?",
                            (sentence_hash(src),)).fetchall()
    except Exception:                                            # an older pack has no such table
        return None
    if not rows:
        return None
    out = {}
    for at, sound, how, pos, alts, full in rows:
        if at < 0:
            continue                                             # the sentence was parsed: nothing to choose in it
        try:
            alts = json.loads(alts or "[]")
        except ValueError:
            alts = []
        out[at] = {"sound": sound, "how": how, "pos": pos, "alts": alts, "full": full}
    return out


_PARSES = {}


def line_parse(code, src):
    """{start: (universal part of speech, lemma)} of each word of `src`, by this computer's Persian analyzer where it is
    installed (a sentence the pack has not parsed: a sentence of your own, one added from a book), or None.  Only
    Persian asks here: Arabic's choice is its analyzer's reading, made at the assembly (wordpack choices)."""
    if not RULE_TRANSLIT_CHOICE or languages.get_or_default(code).code != "fa" or not src:
        return None
    k = (code, src)
    if k in _PARSES:
        return _PARSES[k]
    got = None
    try:
        # the analyzer is loaded only where it may be there (as wordpack's ezafes): already loaded, or its folder holds
        # something; a door where it was never installed never imports it
        ga = sys.modules.get("getanalysis")
        folder = getattr(ga, "FOLDER", None) or os.path.join(os.path.dirname(HERE), "analysis")
        if "analyzer" not in sys.modules and not (os.path.isdir(folder) and os.listdir(folder)):
            _PARSES[k] = None
            return None
        import analyzer                                          # noqa: E402
        if analyzer.available(code):
            # ONE REQUEST FOR THE TWO (a0.8.7, the readings step's cost): the ezafe asks the parse with its syntax of the
            # same sentence (wordezafe.parsed_links); asked so here, its answer is the analyzer's remembered one.  The
            # syntax request runs the same tagger (or keeps the morphology's tokens beside another's syntax:
            # analyzer.compose), so the parts of speech and the lemmas are the plain request's.
            syn = RULE_ONE_ANALYSIS and analyzer.available(code, syntax=True)
            res = analyzer.analyze(code, src, syntax=True) if syn else analyzer.analyze(code, src)
            if syn and not res.ok:
                res = analyzer.analyze(code, src)
            if res.ok:
                got = parse_of(res)
    except Exception:                                            # a reading is a help, never a fault
        got = None
    if len(_PARSES) > 2000:
        _PARSES.clear()
    _PARSES[k] = got
    return got


def parse_of(res):
    """{start of each token: (its part of speech, its lemma)} of an analyzer.Result (a token of one word)."""
    out = {}
    for t in res.tokens:
        if len(t.words) == 1:
            out[t.start] = (t.words[0].upos or "", t.words[0].lemma or "")
    return out


def studied_entries(pack, key, unit_trans=""):
    """The dictionary entries of the meaning the card studies (the meanings brief's `meaning`: a unit's translations
    and the entry each comes from; the word's own unit is its first meaning's), or an empty set."""
    if pack is None:
        return set()
    try:
        rows = pack.execute("SELECT trans, entry, unit FROM meaning WHERE key = ? ORDER BY rowid", (key,)).fetchall()
    except Exception:
        return set()
    if unit_trans:
        return {e for t, e, u in rows if (u == unit_trans or t == unit_trans) and e is not None and e >= 0}
    own = [e for _t, e, u in rows if not u and e is not None and e >= 0]
    return set(own[:1])


def line_view(said, cfg=None):
    """What the page draws of a line word by word (sentence_reading's), or None where nothing differs from the plain
    line (no word has another sound, nothing is said otherwise); `sound`, the pair's choice of the line written or
    spoken (the card's switch, wordstore `line_sound`)."""
    out = {}
    for k in ("reading", "translit"):
        ws = said.get(k + "_words")
        # a0.8.5: a guess or a full form alone is reason enough (a Hindi word read by its letters has no other reading)
        if ws and (said.get(k + "_spoken") or any(w.get("alts") or w.get("guess") or w.get("full") for w in ws)):
            out[k] = {"words": ws, "spoken": said.get(k + "_spoken") or ""}
    if out:
        out["sound"] = (cfg or {}).get("line_sound") or "written"
    return out or None


_KASRA, _HAMZA_ABOVE, _HEH_HAMZA = "\u0650", "\u0654", "\u06c0"
_EZAFE_SAID = ("-e", "-ye")


def _glide(word):
    """Does `word` end in a ی after a vowel (صدای, نیروهای, مرغ های, دانشجوی, خانه‌ی): the ezafe's glide, or the
    indefinite -i, written alike?  ه‌ای (خانه‌ای) and ـیی (صدایی) are the indefinite's alone."""
    w = (word or "").rstrip()
    if len(w) < 2 or not w.endswith(("ی", "ي")):
        return False
    before = w[:-1]
    if before.endswith("\u200c"):
        # خانه‌ی; صدا‌ی and نیرو‌ی, a lone ی the text wrote apart and mend_text joined
        return before[:-1].endswith(("ه", "ا", "و")) and not before[:-1].endswith(("ه\u200cا",))
    if before.endswith("ا"):
        return not before[:-1].endswith(("ه\u200c", "ه "))      # not خانه‌ای
    return before.endswith("و")


def word_sound(code, word):
    """The sound of one word alone, as the line reads it (its own from the dictionary, else the table of affix
    sounds), or "": for the word an ezafe is written on (خانه of خانۀ, صدا of صدای)."""
    L = languages.get_or_default(code)
    try:
        import lookup                                            # noqa: E402
        if not word or not lookup.available(L.code):
            return ""
        res = looked(L.code, word) or {}
        ws = [w for w in res.get("words") or () if (w.get("word") or "").strip()]
        if len(ws) != 1 or lookup._bare(ws[0]["word"], L) != lookup._bare(word, L):
            return ""
        hits = ws[0].get("hits") or ()
        sound = own_sound(ws[0], hits[0] if hits else {}, code)
        if any(L.has_script(ch) for ch in sound):
            sound = ""
        return sound or unread_sound(code, word, 0, ws[0])
    except Exception:                                            # a reading is a help, never a fault
        return ""


def ezafe_sound(code, word, sound, parsed=False, apart=False, _force=False):
    """THE WORD'S SOUND WITH THE EZAFE where it takes one, else `sound` as it is (Persian only).  `word` is the word as
    the sentence writes it (its trailing punctuation off), `sound` the line's sound of it ("" is a gap, and stays
    one: never `…-e`), `parsed` whether the pack's parse found it taking the ezafe (B), `apart` whether the sentence
    writes a kasra on its own after it («دنبال ِ منی»).  Written signs (A): a kasra at its end or apart after it,
    ۀ, ه with the hamza above.  A ی after ا or و is the ezafe's glide: sure under a kasra (جایِ), else only where the
    parse says so; the sound is then the word's without it (جا jā, صدا sedā), and the glide is said as -ye.  -e
    after a consonant, -ye after a vowel, as the books' romanisation writes it; a sound that already ends in it (the
    dictionary's خانهٔ xāne-ye, or درباره's `darbāreye`, its IPA's -je run on) is not given it twice."""
    if languages.get_or_default(code).code != "fa":
        return sound
    w = (word or "").rstrip()
    kasra = w.endswith(_KASRA) or bool(apart)
    heh = w.endswith(_HEH_HAMZA) or w.endswith("ه" + _HAMZA_ABOVE)
    sign = RULE_TRANSLIT_EZAFE_WRITTEN and (kasra or heh)
    # `_force` (ezafe_said): an ezafe a0.8.5's rules found sure (a preposition, ه‌ی written) or chose to guess
    parsed = _force or (RULE_TRANSLIT_EZAFE_PARSED and RULE_TRANSLIT_EZAFE_SAID and bool(parsed))
    if parsed and not sign and RULE_TRANSLIT_EZAFE_RULES and (w.endswith(("ه\u200cای", "ه ای", "یی"))
                                                              or (sound or "").endswith("-i")):
        parsed = False                                           # مزه‌ای, صدایی: the indefinite takes none
    if not (sign or parsed):
        return sound
    import wordsound                                             # noqa: E402
    bare = w[:-1] if w.endswith(_KASRA) else w
    if (parsed or (sign and kasra)) and _glide(bare) and (sound.endswith("-ye") or (
            sound.endswith("ye") and not word_sound(code, bare[:-1].rstrip("\u200c ")))):
        return sound                                             # برای `barāye`, توی `tu-ye`: its sound says it
    if (parsed or (sign and kasra)) and _glide(bare):
        # the word's sound without its ی: the dictionary's of the word before it, or the line's own where that
        # already leaves the ی unsaid (مرغ های morq-hā), or says it as a y after its vowel (جای jāy)
        own = sound if sound and wordsound._ends_in_vowel(sound) and not sound.endswith("i") else ""
        if not own and len(sound) > 1 and sound.endswith("y") and wordsound._ends_in_vowel(sound[:-1]):
            own = sound[:-1]
        base = bare[:-1].rstrip("\u200c ")
        whole = sound
        glided = RULE_TRANSLIT_EZAFE_RULES and own and len(whole) > 1 and whole.endswith("y") \
            and wordsound._ends_in_vowel(whole[:-1])
        # روی `ruy`: the line's own sound already says the ی as the glide after its vowel -- ru, never رو's `row`
        sound = own if glided else (word_sound(code, base) or own)
        if not sound and RULE_TRANSLIT_EZAFE_RULES and whole and whole.endswith("i"):
            sound = whole                                        # حاوی hāvi, معنوی ma'navi: its ی is its own (hāvi-ye)
        if len(sound) > 1 and sound.endswith("y") and wordsound._ends_in_vowel(sound[:-1]) \
                and not base.endswith(("ی", "ي")):
            sound = sound[:-1]                                   # جا `jāy` (its IPA's optional glide): the glide is the ezafe's
    elif heh:
        # ۀ: the word is its ه-word, whose own sound may hold the ezafe already, run on (darbāreye)
        base = word_sound(code, w[:-1] + "ه" if w.endswith(_HEH_HAMZA) else w[:-1]) or sound
        if base.endswith("eye") and not base.endswith("-ye"):
            base = base[:-2]
        sound = base
    if sound and ", " in sound and RULE_TRANSLIT_EZAFE_RULES:
        sound = sound.split(", ")[0]                             # the glide's word in two sounds: its first
    if not sound or not sound.strip():
        return sound
    if sound.endswith(_EZAFE_SAID):
        return sound
    return sound + ("-ye" if wordsound._ends_in_vowel(sound) else "-e")


# a0.8.7 (the sound lane, turn 2): A SPOKEN FORM'S OWN SOUND.  The spoken pass (lib/spoken.py) reads خوبه as خوب است,
# دستا as دست‌ها, براتون as برایتان, and the line left it unread (own_sound: another word's sound is never this one's) --
# the videos' largest gap (9.6 % of video chunks).  Its sound is made from the
# formal word's and the pieces the pass took off, said as Tehran says them (xub-e, dast-ā, in-o, barā-tun); a present
# verb the pass leaves (می‌تونه, باشین) is read through its formal form and wordsound.fa_spoken's stems and endings
# (mi-tavānad: mi-tune).  Said as a guess: a rule's, not the dictionary's.
RULE_TRANSLIT_SPOKEN_FORMS = True
GUESS_SPOKEN_FORM = "a spoken form, said by the rules of the colloquial"
# a piece the pass took off: its letters -> how it is said (after a consonant, after a vowel)
_SPOKEN_PIECES = {
    # the copula's -ه and -ست only: its persons (-م, -ی, -ن ...) are the letters of too many other words (بمن is
    # be-man, never bam-an "they are a bass")
    ("copula", "ه"): ("-e", ""), ("copula", "ست"): ("-st", "-st"),
    ("object", "و"): ("-o", "-ro"), ("object", "رو"): ("-ro", "-ro"),
    ("plural", "ا"): ("-ā", "-hā"), ("emphatic", "ا"): ("-ā", ""), ("vocative", "ا"): ("-ā", ""),
    ("clitic", "م"): ("-am", "-m"), ("clitic", "ت"): ("-et", "-t"), ("clitic", "ش"): ("-eš", "-š"),
    ("clitic", "مون"): ("-emun", "-mun"), ("clitic", "تون"): ("-etun", "-tun"), ("clitic", "شون"): ("-ešun", "-šun"),
    ("ending", "ه"): ("-e", ""), ("ending", "ن"): ("-an", "-n"), ("ending", "ین"): ("-in", "-yin"),
}
_SPOKEN_CLITIC_ENDS = (("تون", "tun"), ("شون", "šun"), ("مون", "mun"))
# a present verb's spoken endings and the formal ones they stand for (می‌تونه: می‌تواند)
_SPOKEN_VERB_ENDS = (("ین", "ید"), ("ن", "ند"), ("ه", "د"), ("یم", "یم"), ("م", "م"), ("ی", "ی"))
_VOWEL_END = ("a", "e", "i", "o", "u", "ā")


def _spoken_join(base, piece_sounds):
    out = base
    for after_c, after_v in piece_sounds:
        tail = after_v if out.endswith(_VOWEL_END) else after_c
        if not tail:
            return ""
        out += tail
    return out


def formal_said(sp):
    return bool(sp.get("sound")) and "stem" in (sp.get("why") or "")


def _spoken_stem(sp, wordsound):
    """The formal sound with the verb's formal stem said as the spoken one (wordsound's say table: guy -> g)."""
    table, _words = wordsound._fa_say()
    snd = sp.get("sound") or ""
    for formal, spoken in (table.get("verbs") or {}).values():
        if formal in snd and formal != spoken:
            return snd.replace(formal, spoken, 1)
    return ""


def spoken_form_sound(code, word, w):
    """(the sound of a spoken form the dictionary does not write, what the popover says) or ("", "")."""
    if not RULE_TRANSLIT_SPOKEN_FORMS or languages.get_or_default(code).code != "fa":
        return "", ""
    import wordsound                                             # noqa: E402
    try:
        hits = w.get("hits") or ()
        sp = (hits[0].get("spoken") if hits else None) or {}
        plain = _plain(word).replace(_ZW, "")
        parts, pieces = sp.get("parts") or [], sp.get("pieces") or []
        if sp.get("kind") == "rule" and len(pieces) == 1 and pieces[0].get("role") == "object" \
                and pieces[0].get("text") == "رو" and plain.endswith("و") and len(plain) >= 4 \
                and not plain.startswith("ها") and word_sound(code, plain[:-1]):
            base = word_sound(code, plain[:-1])                  # کارو: kār-o (the pass read کا + رو)
            if not base.endswith(_VOWEL_END):
                return base + "-o", "the spoken form of «%s را»" % plain[:-1]
        if sp.get("kind") == "rule" and not pieces and formal_said(sp):
            got = _spoken_stem(sp, wordsound)                    # بگید: beguyid, the spoken stem g: begid
            if got:
                return got, "the spoken form of «%s»" % (sp.get("as") or "")
        written = _plain(parts[0] if parts else "").replace(_ZW, "") + "".join(p.get("text") or "" for p in pieces)
        bpos = _facts_of(code, _plain(parts[0]))[0] if parts else frozenset()
        short = pieces and pieces[0].get("role") == "clitic" and len(_plain(parts[0] if parts else "")) < 3
        if sp.get("kind") == "rule" and parts and len(pieces) == 1 and written == plain and not short \
                and not (pieces[0].get("role") == "plural" and plain.endswith("ها")) \
                and bpos & {"noun", "adj", "pron", "name", "adv", "num"} and not bpos & {"prep", "conj", "particle"}:
            base = word_sound(code, parts[0])                    # (خونه‌تون: its base is spoken too, not this way;
                                                                 # تام is a name, not تا + -m)
            said = [_SPOKEN_PIECES.get((p.get("role"), p.get("text"))) for p in pieces]
            if base and all(said):
                got = _spoken_join(base, said)
                if got:
                    return got, "the spoken form of «%s»" % (sp.get("as") or "")
        formal = sp.get("as") or ""
        if sp.get("kind") == "table" and formal:
            f = _plain(formal).replace(_ZW, "")
            if plain.endswith("ا") and f == plain[:-1] and f.endswith("ی"):
                base = word_sound(code, f)
                if base and base.endswith("i"):
                    return base + "-yā", "the spoken form of «%s»" % (f + "‌ها")   # بعضیا: ba'zi-yā
            if plain.endswith("ا") and not plain.endswith("ها") and f.endswith("ها") and f[:-2] == plain[:-1]:
                base = word_sound(code, f[:-2])
                if base:
                    return _spoken_join(base, [("-ā", "-hā")]), "the spoken form of «%s»" % formal
            for end, snd in _SPOKEN_CLITIC_ENDS:
                fbase = f[:-3] if f.endswith(("تان", "شان", "مان")) else ""
                pbase = plain[:-len(end)]
                if not fbase or fbase.rstrip("ی") != pbase.rstrip("ی"):
                    continue                                     # خونه‌تون: the base is itself spoken (xune), not here
                if plain.endswith(end) and len(plain) > len(end) + 1:
                    base = word_sound(code, plain[:-len(end)]) or word_sound(code, plain[:-len(end)] + "ی")
                    if base:
                        base = base[:-3] if base.endswith("-ye") else base
                        base = base[:-2] if base.endswith("ye") and len(base) > 3 else base   # barāye: barā
                        return base + ("-e" if not base.endswith(_VOWEL_END) else "-") + snd, \
                            "the spoken form of «%s»" % formal
        # a present verb: می‌تونه, باشین -- its formal form read, then said
        if plain.startswith(("می", "نمی", "ب", "ن")) or plain.startswith("باش"):
            for end, formal_end in _SPOKEN_VERB_ENDS:
                if not plain.endswith(end) or len(plain) <= len(end) + 1:
                    continue
                stem = word[:len(word) - len(end)] if word.endswith(end) else plain[:-len(end)]
                for cand in (stem + formal_end, stem.replace("ون", "وان") + formal_end, stem.replace("ون", "ان") + formal_end):
                    snd = word_sound(code, cand)
                    if not snd or not snd.endswith(("ad", "and", "id", "am", "i", "im")):
                        continue
                    for pre, said_pre in (("نمی", "nemi"), ("می", "mi")):
                        if cand.startswith(pre) and snd.startswith(said_pre) and not snd.startswith(said_pre + "-"):
                            snd = said_pre + "-" + snd[len(said_pre):]          # mitavānad: mi-tavānad
                            break
                    sp_snd, _how = wordsound.fa_spoken(cand, snd)
                    if not sp_snd:
                        for a, b in (("and", "an"), ("ad", "e"), ("id", "in")):
                            if snd.endswith(a):
                                sp_snd = snd[:-len(a)] + b
                                break
                    if sp_snd and (sp_snd != snd or formal_end != end):
                        return sp_snd, "the spoken form of «%s»" % cand
                break
    except Exception:                                            # a reading is a help, never a fault
        pass
    return "", ""


def own_sound(w, h, code):
    """THE SOUND OF THE WORD AS WRITTEN IN THE SENTENCE, from lookup's answer for it (`w`, one of look_up's words, and
    `h`, its first hit), or "" -- a gap in the line -- where the dictionary says only another form's sound
    (fixes.md 3 translit): a spoken form's own sound where the spoken pass gave one; nothing for a word reached by
    taking an affix off (نکرد printed `kard`, "did", for "did not"; بيتك `bayt`; RULE_TRANSLIT_PEELED_GAP); and for a
    word that is not its headword, only the form's own romanisation, never the lemma's (هستند printed `budan`,
    "to be"; RULE_TRANSLIT_LEMMA_GAP)."""
    sp = h.get("spoken") or {}
    if sp.get("sound_kind") == "spoken" and sp.get("sound"):
        return sp["sound"]
    if RULE_TRANSLIT_OWN_FORM and w.get("kind") == "spoken" and not sp.get("same") and \
            _joinless(sp.get("as") or "", code) != _joinless(w.get("word") or "", code):
        # a0.8.5 (the seven points, A1): the spoken pass read the word as ANOTHER word (توی as در, برایم as برای + م,
        # برنامه‌ریزی as برنامه + ریزی): a hit's sound is that word's or a piece's (dar, barāye, rizi), and one it
        # found on the way with no mark (راندن's berān for برایم) is another spelling's too
        return ""
    if RULE_TRANSLIT_PEELED_GAP and w.get("kind") == "affix":
        return ""
    if RULE_TRANSLIT_LEMMA_GAP and "of_form" in h and not h.get("of_form") \
            and fold(w.get("word") or "", code) != fold(h.get("spelled") or h.get("headword") or "", code):
        return ""
    return h.get("translit") or ""


# ---------------------------------------------------------------- a0.8.5, the seven points: the line's own rules

_ZW = "\u200c"
_FA_LETTERS = {"ك": "ک", "ي": "ی", "ى": "ی", "ە": "ه"}
_HARAKAT = re.compile("[\u064b-\u065f\u0670]")
_PERSIAN_LETTER = re.compile("[\u0621-\u064a\u067e\u0686\u0698\u06a9\u06af\u06cc\u06c0\u0629\u06d5]")
# the letters that never join the one after them: a ZWNJ after them is not seen (خو‌نه is drawn as خونه)
_NON_JOINING = set("اآأإدذرزژوؤۀة")
_FACTS = {}


def _joinless(s, code):
    """A spelling with its spaces and joiners taken out, folded: هیچ وقت and هیچ‌وقت are one word to the line."""
    return fold((s or "").replace(" ", "").replace(_ZW, ""), code)


def _plain(word):
    """A Persian word as the line's lists name it: harakat and tatweel off, the letters folded (ك ي → ک ی)."""
    w = _HARAKAT.sub("", word or "").replace("\u0640", "")
    return "".join(_FA_LETTERS.get(ch, ch) for ch in w)


def _line_rules(code):
    """The language's closed tables for the line (lib/lang/<code>.lookup.json `line`): `ezafe_before` (the
    prepositions that take the ezafe), `no_ezafe_before`, `time_words`, `light_guard`, `sounds` (the hand list)."""
    try:
        import lookup                                            # noqa: E402
        return lookup.rules(languages.get_or_default(code)).get("line") or {}
    except Exception:                                            # a reading is a help, never a fault
        return {}


def _facts_of(code, word):
    """(the parts of speech of the dictionary's hits of `word` alone, their notes, whether one of its preposition
    entries writes the ezafe in its romanisation: پشت `pušt-i`, مثل `misl-i`, داخل `dâxel-e`) -- cached per
    dictionary."""
    import lookup                                                # noqa: E402
    k = (lookup.DICT_DIR, code, word)
    got = _FACTS.get(k)
    if got is not None:
        return got
    pos, notes, ez = set(), [], False
    try:
        res = looked(code, word) or {}
        ws = [w for w in res.get("words") or () if (w.get("word") or "").strip()]
        if len(ws) == 1:
            for h in ws[0].get("hits") or ():
                p = h.get("pos") or ""
                pos.add(p)
                notes.append(h.get("note") or "")
                if p in ("prep", "postp") and re.search(r"-(?:i|e|ye|yi)$", _entry_roman(code, h.get("entry"))):
                    ez = True
    except Exception:                                            # a reading is a help, never a fault
        pass
    if len(_FACTS) > 60000:
        _FACTS.clear()
    got = (frozenset(pos - {""}), " ".join(notes), ez)
    _FACTS[k] = got
    return got


def _ezafe_free(code, eid, sound):
    """`sound` of entry `eid` without an ezafe written into it: where one of the entry's romanisations is `X-e` or
    `X-ye` and the sound is X + e (ye), X (بدون bedune, romanised bedun-e: bedun); else `sound` as it is."""
    if eid is None or not sound:
        return sound
    try:
        import lookup                                            # noqa: E402
        c = lookup._conn(code)
        rows = c.execute("SELECT roman FROM form WHERE entry_id = ? AND roman != '' UNION "
                         "SELECT form FROM form WHERE entry_id = ? AND note = 'romanization' UNION "
                         "SELECT translit FROM entry WHERE id = ?", (eid, eid, eid)).fetchall() if c else []
    except Exception:
        return sound
    flat = unicodedata.normalize("NFC", sound).replace("â", "ā")
    for (r,) in rows:
        m = re.match(r"^(.+?)-(?:y?e)$", unicodedata.normalize("NFC", (r or "").strip()).replace("â", "ā"))
        if m and flat in (m.group(1) + "e", m.group(1) + "ye") and len(m.group(1)) >= 2:
            return m.group(1)
    return sound


def _entry_roman(code, eid):
    """An entry's own romanisation as the dictionary writes it (its `translit` column: the classical `pušt-i`)."""
    if eid is None:
        return ""
    try:
        import lookup                                            # noqa: E402
        c = lookup._conn(code)
        row = c.execute("SELECT translit FROM entry WHERE id = ?", (eid,)).fetchone() if c is not None else None
        return (row[0] or "").strip() if row else ""
    except Exception:
        return ""


def _verbish(code, word, only=True):
    """Is `word` a verb here: the verb prefix (می, نمی, written on or apart), or a word the dictionary knows ONLY as a
    verb (`only`), or at all as one (not `only`)?"""
    w = _plain(word)
    if w in ("می", "نمی") or w.startswith(("می" + _ZW, "نمی" + _ZW)):
        return True
    pos = _facts_of(code, w)[0]
    return bool(pos) and ((pos <= {"verb"}) if only else ("verb" in pos))


def _entry_ezafe(code, a, b):
    """(a dictionary entry begins with the two words `a b`, its own sound says the ezafe after `a`): «سیب زمینی» is
    (True, False), «پشت سر گذاشتن» `[poʃ.tʰe sær …]` (True, True).  Cached per dictionary."""
    import lookup                                                # noqa: E402
    k = (lookup.DICT_DIR, code, "\x00entry", a, b)
    got = _FACTS.get(k)
    if got is not None:
        return got
    has = says = False
    try:
        c = lookup._conn(code)
        pre = a + " " + b
        try:
            rows = c.execute("SELECT headword, ipa FROM entry WHERE headword >= ? AND headword < ?",
                             (pre, pre + "\U0010ffff")).fetchall()
        except Exception:                                        # a dictionary before the IPA column
            rows = [(h, "") for (h,) in c.execute("SELECT headword FROM entry WHERE headword >= ? AND headword < ?",
                                                  (pre, pre + "\U0010ffff"))]
        own = None
        for head, ipa in rows:
            if head != pre and not head.startswith(pre + " "):
                continue
            has = True
            if not ipa:
                continue
            import translit                                      # noqa: E402
            snd = translit.from_ipa(languages.get_or_default(code).code, ipa, words=True) or ""
            first = snd.split()[0] if snd.split() else ""
            if own is None:
                own = word_sound(code, a)
            if own and first and first != own and first.replace("-", "") in (own + "e", own + "ye"):
                says = True
    except Exception:                                            # a reading is a help, never a fault
        pass
    got = (has, says)
    _FACTS[k] = got
    return got


def mend_text(code, text, joins=None):
    """THE TEXT AS THE LINE READS IT (a0.8.5, the seven points A5), ONE CHARACTER FOR ONE, so every offset the pack
    keeps of the sentence as written (a word's place, its spans, a compound's pieces) stays true of it: Persian only.

    - the Arabic and Kurdish letters ك ي ى ە are Persian's ک ی ی ه; ة is ه where that makes a word the dictionary
      holds (همة); harakat and tanwin stay (the line reads them, a vowelled book keeps them);
    - a space becomes a ZWNJ where the two words are one as written: the verb prefix می/نمی before its verb («نمی شه»,
      as the lookup joins it), an ending the spoken pass reads with its word («قهوه ای», «داده اند»: the language's
      `spoken.join.suffix_words`), a lone ی after ه, ا or و (the ezafe written apart: «همه ی»), a spelling the
      dictionary writes with a ZWNJ («هیچ وقت»);
    - a word the source split in two («خو نه» in 25 Mizan lines) is joined where SURE: the two together are a common
      word of the dictionary (the frequency list's first 5,000) and the first piece is no word to speak of (not in
      the dictionary, or two letters long and outside the list's first 2,000); never a function word (او را is no
      اورا, به من no بهمن).  Where the language has no frequency list here, nothing is joined so.

    `joins`, a list, is given (the space's offset, its kind: "prefix" | "ye" | "ending" | "zwnj" | "split")."""
    L = languages.get_or_default(code)
    if L.code != "fa" or not text or not RULE_TRANSLIT_MEND:
        return text
    # ە is a heh that never joins: before a letter it stands for ه and a ZWNJ (منطقەای), which a letter for a letter
    # cannot write -- left as it is there (a gap, never the plural منطقهای `manteqhā`)
    t = "".join(ch if ch == "ە" and i + 1 < len(text) and _PERSIAN_LETTER.match(text[i + 1])
                else _FA_LETTERS.get(ch, ch) for i, ch in enumerate(text))
    try:
        import lookup                                            # noqa: E402
        if not lookup.available(L.code):
            return t
        out = list(t)
        toks = [(m.start(), m.end()) for m in re.finditer(r"\S+", t)]
        if "ة" in t:
            for a, b in toks:
                w = t[a:b]
                if "ة" in w:
                    core = re.sub(r"[^\w\u064b-\u065f]+$", "", w)
                    alt = core.replace("ة", "ه")
                    if not _known_word(L, core) and _known_word(L, alt):
                        for j in range(a, a + len(core)):
                            if out[j] == "ة":
                                out[j] = "ه"
        for k in range(len(toks) - 1):
            (a0, a1), (b0, b1) = toks[k], toks[k + 1]
            if b0 - a1 != 1 or t[a1] != " ":
                continue
            A, B = t[a0:a1], t[b0:b1]
            if not (_PERSIAN_LETTER.match(A[-1]) or A[-1] in "\u064b\u064e\u064f\u0650\u0652") \
                    or not _PERSIAN_LETTER.match(B[0]):
                continue
            kind = _mend_join(L, A, B)
            if kind:
                out[a1] = _ZW
                if joins is not None:
                    joins.append((a1, kind))
        return "".join(out)
    except Exception:                                            # a reading is a help, never a fault
        return t


def _known_word(L, w):
    """Is `w` a word of the dictionary as written (a headword or a form row of it, folded as the lookup folds)?"""
    import lookup                                                # noqa: E402
    c = lookup._conn(L.code)
    if c is None or not w:
        return False
    try:
        return bool(lookup._hits_for(c, w))
    except Exception:
        return False


def _mend_join(L, A, B):
    """Are the words `A` and `B`, written with a space between them, one word as written (mend_text)?  The kind of
    join ("prefix", "ye", "ending", "zwnj", "split"), or "".  Cached."""
    import lookup                                                # noqa: E402
    k = (lookup.DICT_DIR, L.code, "\x00join", A, B)
    got = _FACTS.get(k)
    if got is not None:
        return got
    got = ""
    a, b = _plain(A), _plain(B)
    if not (_PERSIAN_LETTER.match(a[:1] or " ") and _PERSIAN_LETTER.match(b[:1] or " ")):
        _FACTS[k] = got                                          # «ً در»: a lone mark is no piece of a word
        return got
    R = lookup.rules(L)
    suf = set(((R.get("spoken") or {}).get("join") or {}).get("suffix_words") or ())
    if a in ("می", "نمی"):
        rows = (looked(L.code, "%s %s" % (A, B)) or {}).get("words") or []
        got = "prefix" if len(rows) == 1 and any((h.get("pos") or "") == "verb" for h in rows[0].get("hits") or ()) \
            else ""
    elif b == "ی" and a[-1:] in ("ه", "ا", "و"):
        got = "ye"
    elif b in suf and len(a) >= 2 and a not in suf and not A.endswith("\u0650") and (b != "ای" or a.endswith("ه")):
        # (never under a kasra, باغِ هاتون; ای only after ه, حرفه ای -- «با ای و», «شو ای غریبه» is the vocative)
        rows = (looked(L.code, a + _ZW + b) or {}).get("words") or []
        got = "ending" if len(rows) == 1 and bool(rows[0].get("hits")) and \
            not any((h.get("pos") or "") == "name" for h in rows[0].get("hits") or ()) else ""
    elif _known_word(L, a + _ZW + b) and lookup._fold(a + _ZW + b, L) != lookup._fold(a + " " + b, L) and \
            _written_with_zwnj(L, a + _ZW + b):
        got = "zwnj"
    else:
        whole = a + b
        rw, ra = headword_rank(L.code, whole), headword_rank(L.code, a)
        stops = set(_line_rules(L.code).get("no_ezafe_before") or ()) | set(_line_rules(L.code).get("pronouns") or ())
        if rw and rw <= 5000 and a not in stops and b not in ("و", "یا", "را", "رو") and b not in suf and _known_word(L, whole) and \
                (not _known_word(L, a) or (len(a) <= 2 and (ra == 0 or ra > 2000))):
            got = "split"
    _FACTS[k] = got
    return got


def _written_with_zwnj(L, w):
    """Does the dictionary write `w` with its ZWNJ, as a headword or a form (هیچ‌وقت)?"""
    import lookup                                                # noqa: E402
    c = lookup._conn(L.code)
    try:
        return bool(c.execute("SELECT 1 FROM form WHERE form = ? LIMIT 1", (w,)).fetchone()
                    or c.execute("SELECT 1 FROM entry WHERE headword = ? LIMIT 1", (w,)).fetchone())
    except Exception:
        return False


# THE LIST OVER THE DICTIONARY'S FIRST (the integration, a0.8.5): where nothing in the dictionary decided among its own
# sounds of a word (its first: a form table's classical xuditān, dihad, kučeki), the list of sounds' one sound, if it
# is one of them, says which (xodetān, dahad, kučaki); never a mere hyphen (kār-hā, kārhā) nor where the list hesitates
RULE_LIST_OVER_FIRST = True


def list_over_first(ls, sound, alts):
    """Does the list's answer `ls` (list_sound's) say which of a word's own sounds, where the dictionary's first was
    `sound` and its other sounds `alts`?"""
    return bool(ls and not ls.get("several") and not ls.get("stem") and ls.get("sound") in alts
                and ls["sound"].replace("-", "") != (sound or "").replace("-", ""))


def hand_sound(code, word):
    """The closed hand list's sound of a word the dictionary gives none of its own (A6: اینکه inke, بوده bude, توی
    tu-ye ...), as (sound, part of speech), or ("", "")."""
    if not RULE_TRANSLIT_HAND_LIST:
        return "", ""
    got = (_line_rules(code).get("sounds") or {}).get(_plain(word).replace(" ", _ZW))
    if isinstance(got, list):
        return (got[0] if got else ""), (got[1] if len(got) > 1 else "")
    return (got or ""), ""


_DIGITS = re.compile(r"^[0-9\u0660-\u0669\u06f0-\u06f9\u0966-\u096f]+(?:[.,/٫٬][0-9\u0660-\u0669\u06f0-\u06f9\u0966-\u096f]+)*$")  # a0.8.5: Devanagari's too


def as_itself(word):
    """A word the line writes as it stands: a number in any digits (۱۹۸۰ → 1980), a word in Latin letters (pH)."""
    w = unicodedata.normalize("NFKC", (word or "").strip())   # a0.8.5: full-width ３ and ＪＡＬ too (Chinese, Japanese)
    if _DIGITS.match(w):
        return "".join(str(unicodedata.decimal(ch)) if unicodedata.category(ch) == "Nd" else ch for ch in w)
    if w and all(("a" <= ch.lower() <= "z") or ("0" <= ch <= "9") or ch in "-'" for ch in w) and any(ch.isalpha() for ch in w):
        return w
    return ""


def line_facts(code, text):
    """THE LINE'S EZAFE AND CHOICES BY RULE in a Persian sentence (a0.8.5, A2-A4 and the colloquial تو), with no parse:
    {"sure": {end offset of a word that takes the ezafe}, "none": {end offset where a dictionary entry of two words
    stands, read as itself}, "next": {end offset of a word another follows with no punctuation between}, "choice":
    {start offset: a choice as pack_choice gives one}}.

    The prepositions (`line.ezafe_before`, and every preposition entry whose own romanisation writes the ezafe: پشت
    `pušt-i`) take it before a noun, a pronoun, a word the dictionary does not hold (a name) -- never before a verb or
    the verb prefix, a function word (`no_ezafe_before`: پیش از, بعد از), punctuation or the end; پیش not after a time
    word or a number (دو سال پیش: "ago"); سر and زیر not where a verb follows the next word (سر تکان داد).  A longer
    dictionary entry that begins with the two words says its own ezafe (پشتِ سر of «پشت سر گذاشتن»), and one that
    does not (سیب زمینی) keeps the parse from adding one.  تو is the preposition tu before a noun or a demonstrative
    that no را follows, not after a preposition, in a sentence whose verbs are none of them the second person
    singular's; else the pronoun to (توی is always tu-ye: the hand list)."""
    out = {"sure": set(), "none": set(), "next": set(), "choice": {}}
    if languages.get_or_default(code).code != "fa" or not RULE_TRANSLIT_EZAFE_RULES:
        return out
    R = _line_rules(code)
    preps = set(R.get("ezafe_before") or ())
    stops = set(R.get("no_ezafe_before") or ())
    times = set(R.get("time_words") or ())
    light = set(R.get("light_guard") or ())
    demo = set(R.get("demonstratives") or ())
    words = []
    for m in re.finditer(r"\S+", text):
        tok = m.group(0)
        lead = len(tok) - len(tok.lstrip("".join(ch for ch in tok if unicodedata.category(ch)[0] not in "LNM")))
        core = tok[lead:]
        while core and unicodedata.category(core[-1])[0] not in "LNM":
            core = core[:-1]
        if not core:
            words.append(None)
            continue
        s = m.start() + lead
        words.append({"s": s, "e": s + len(core), "w": core, "p": _plain(core), "punct": s + len(core) < m.end()})
    try:
        for i, x in enumerate(words):
            if x is None:
                continue
            n = words[i + 1] if i + 1 < len(words) and not x["punct"] else None
            if n is not None:
                out["next"].add(x["e"])
            p = words[i - 1] if i > 0 and words[i - 1] is not None and not words[i - 1]["punct"] else None
            W = x["p"]
            if W in stops:
                out["none"].add(x["e"])                          # از، به، که, است: a function word takes none itself
            if n is not None and _PERSIAN_LETTER.match(n["p"][:1] or " "):
                has, says = _entry_ezafe(code, W, n["p"])
                if says:
                    out["sure"].add(x["e"])
                elif has:
                    out["none"].add(x["e"])
                if W in preps or (not x["w"].endswith("\u0650") and _facts_of(code, W)[2]):
                    nn = words[i + 2] if i + 2 < len(words) and not n["punct"] else None
                    ok = not _verbish(code, n["w"]) and n["p"] not in stops
                    if ok and RULE_LIGHT_GUARD_LIGHT_ONLY and nn is None and _light_form(n["w"]) \
                            and _verbish(code, n["w"], only=False):
                        ok = False                               # بیرون کرد.: a light verb's form ending the clause
                                                                 # (کرد, not the Kurd; but کنار زنی که: a woman)
                    if ok and W in times_guarded(R) and p is not None and (p["p"] in times or as_itself(p["w"])
                                                                          or "num" in _facts_of(code, p["p"])[0]):
                        ok = False                               # دو سال پیش: ago
                    if ok and W in light and nn is not None and _verbish(code, nn["w"], only=False) \
                            and _light_verb(nn["w"]):
                        ok = False                               # سر تکان داد (but زیرِ لب گفت, زیرِ خاک درآمد)
                    if ok:
                        out["sure"].add(x["e"])
                        # said as the preposition it is here (the integration, a0.8.5: his «بین ما» read bin-e, the
                        # verb's sound): its preposition entry's sound, where the pack holds no analyzer's choice
                        out["choice"].setdefault(x["s"], {"sound": "", "how": "", "pos": "prep", "alts": [], "full": "",
                                                          "rule": True, "fill": True})
            if RULE_TRANSLIT_TU and W == "تو":
                out["choice"][x["s"]] = _tu_choice(code, words, i, p, n, preps | stops, demo)
            if RULE_TRANSLIT_TU and W == "رو" and p is not None and p["p"] not in preps | stops and (
                    n is None or _verbish(code, n["w"]) or n["p"] in preps | stops or
                    not ({"noun", "name", "pron"} & set(_facts_of(code, n["p"])[0]))):
                # the colloquial را after a word, before no noun (the integration, a0.8.5: «این دردسر رو درست کردی»
                # read row, "sigh"): ro; before a noun it may be ru "on", and the dictionary says
                out["choice"][x["s"]] = {"sound": "ro", "how": "sentence", "pos": "particle", "alts": [], "full": "",
                                         "rule": True}
    except Exception:                                            # a reading is a help, never a fault
        pass
    return out


# a0.8.7 (the sound lane): the light guard (سر, زیر before a noun and a verb: سر تکان داد) only where that verb is a
# LIGHT verb, so the noun and it are one verb and the preposition stands alone; any other verb leaves the ezafe
# (zir-e lab goft, az zir-e xāk dar-āmad: the yardstick's reader counted both missing)
RULE_LIGHT_GUARD_LIGHT_ONLY = True
_LIGHT_STEMS = ("کرد", "کن", "زد", "زن", "داد", "ده", "گرفت", "گیر", "خورد", "خور", "کشید", "کش", "شد", "شو",
                "انداخت", "انداز", "آورد", "آور", "برد", "بر", "گذاشت", "گذار", "داشت", "دار")


def _light_verb(word):
    """Is `word` a form of a light verb (کرد, زد, داد, گرفت ...), its prefix and person taken off?"""
    if not RULE_LIGHT_GUARD_LIGHT_ONLY:
        return True
    return _light_form(word)


def _light_form(word):
    w = _plain(word).replace(_ZW, "")
    for pre in ("نمی", "می", "ن", "ب", ""):
        if w.startswith(pre) and len(w) > len(pre):
            rest = w[len(pre):]
            for st in _LIGHT_STEMS:
                if rest.startswith(st) and len(rest) - len(st) <= 3:
                    return True
    return False


def times_guarded(R):
    """The prepositions that mean "ago" after a time word (`line.time_guard`: پیش)."""
    return set(R.get("time_guard") or ("پیش",))


def _tu_choice(code, words, i, p, n, closed, demo):
    """تو at word `i`: the preposition tu ("in") or the pronoun to ("you"), as a choice of the line (line_facts)."""
    import wordsound                                             # noqa: E402
    tu = {"sound": "tu", "how": wordsound.HOW_SENTENCE, "pos": "prep", "alts": [], "full": "", "rule": True}
    to = {"sound": "to", "how": wordsound.HOW_SENTENCE, "pos": "pron", "alts": [], "full": "", "rule": True}
    if n is None or p is not None and p["p"] in closed:
        return to
    if _verbish(code, n["w"]):
        return to
    npos = _facts_of(code, n["p"])[0]
    if not (n["p"] in demo or "noun" in npos or "name" in npos):
        return to
    for k in (i + 2, i + 3):
        if k < len(words) and words[k] is not None and words[k]["p"] in ("را", "رو"):
            return to
        if k < len(words) and (words[k] is None or words[k]["punct"]):
            break
    verbs = 0
    for x in words[i + 1:]:
        if x is None:
            continue
        pos, notes, _ez = _facts_of(code, x["p"])
        if "verb" in pos or _verbish(code, x["w"]):
            verbs += 1
            if "second-person singular" in notes or (RULE_TU_SECOND_PERSON and GLOSS_LINE.get()
                                                             and _second_person(x["w"])):
                return to
    return tu if verbs else to


# a0.8.7 (core's review): «تو اشتباه می‌کنی» was tu, the dictionary writing no person on می‌کنی; a verb with the
# prefix می / نمی ending in -ی is the second person singular by its own ending
RULE_TU_SECOND_PERSON = True
# the glosser's line only (lib/glosssound.py sets it while it reads): the Words line, and so a pack's, stays as it was
# until the owner decides the Words door changes (a0.8.7)
GLOSS_LINE = contextvars.ContextVar("parseh_gloss_line", default=False)


def _second_person(word):
    w = _plain(word).replace(_ZW, "")
    return w.startswith(("می", "نمی")) and len(w) > 4 and w.endswith("ی")


GUESS_EZAFE_PARSE = "the ezafe is the parse's, not written in the sentence"
GUESS_EZAFE_GLIDE = "read as the ezafe's glide; it may be the indefinite -i"
GUESS_SEVERAL = "this spelling has more than one sound"            # a list of sounds' (soundlist.GUESS_SEVERAL)
# the list holds the stem, the ending's sound is the table's: the less sure source and a composition (of 50 such words
# read, 7 wrong, against 5 of 100 the list holds as written) -- a guess, even with one sound
GUESS_LIST_STEM = "the list's word with an ending"
GUESS_NAME_DIFFERS = "the name in the translation may be said otherwise"       # list_or_name: the list's kept


def mark_guess(word, why, alts=(), end=""):
    """THE GUESS MARK (a0.8.5), for any language's line: a word of `translit_words` whose sound nothing decided
    carries `"guess": why`, a short reason in English ("the ezafe is the parse's, not written in the sentence"; a
    name read through the alignment; a word read by its letters), and the sheet's other readings in `alts`
    ([{"sound", "pos", "meaning"}], those it had kept first). The page draws every guessed word one way, lighter,
    and says the reason. `end`: where only the end of the sound is the guess (Persian's ezafe: kār and -e), that end,
    as `"guess_end"`; the page draws it lighter and the word as usual. A word with no guess has no key. Returns
    `word`."""
    if why:
        word["guess"] = str(why)
        if end:
            word["guess_end"] = end
        had = list(word.get("alts") or ())
        word["alts"] = had + [a for a in alts if a.get("sound") not in {x.get("sound") for x in had}]
        if not word.get("said"):
            word["how"], word["said"] = "", why
    return word


# a0.8.7 (the sound lane): a word the dictionary holds in its old form with the glide (پای pāy, جای jāy, سوی suy) is,
# before another word, the ezafe's glide or the indefinite as any other (pā-ye, a guess, pā-i beside it): never the
# old form, which no one says before a word («صدای پای او» read sedā-ye pāy u without the parse)
RULE_GLIDE_OVER_OLD_FORM = True


def _old_glide_form(code, w, sound):
    """Is `sound` the old form of `w` that writes the glide: the word without its ی, sounded, + y (پای: pā + y)?"""
    if not RULE_GLIDE_OVER_OLD_FORM or not sound or not sound.endswith("y") or not _glide(w):
        return False
    base = w[:-1].rstrip(_ZW)
    pos, pos_base = _facts_of(code, _plain(w))[0], _facts_of(code, _plain(base))[0]
    if "verb" in pos or "intj" in pos or "noun" not in pos_base:
        return False                                             # وای "alas", بخوای "you want": no glide
    return len(base) >= 1 and word_sound(code, base) == sound[:-1]


def ezafe_said(code, word, sound, parsed=False, apart=False, sure=False, before=True):
    """(the word's sound with the ezafe where it takes one, why that ezafe is a GUESS or "", [the other readings]) --
    ezafe_sound's, with a0.8.5's rules (the seven points A2-A4): `sure` (line_facts: a preposition, a longer entry's
    own ezafe) and ه‌ی written are no guess; the parse's (`parsed`) is one; and a word the line leaves a gap that
    ends in a ی after ا or و, or in های (صدای, کارهای), is read as the ezafe's glide where another word follows
    (`before`) -- a guess, its other reading (the indefinite: sedāyi) kept beside it."""
    if languages.get_or_default(code).code != "fa":
        return sound, "", []
    w = (word or "").rstrip()
    heh_ye = RULE_TRANSLIT_EZAFE_RULES and RULE_TRANSLIT_EZAFE_WRITTEN and w.endswith(("ه" + _ZW + "ی", "ه" + _ZW + "ي"))
    sure = RULE_TRANSLIT_EZAFE_RULES and bool(sure)
    if heh_ye or sure:
        got = ezafe_sound(code, w, sound, parsed=True, apart=apart, _force=True)
        return got, "", []
    got = ezafe_sound(code, w, sound, parsed, apart)
    written = RULE_TRANSLIT_EZAFE_WRITTEN and (w.endswith(_KASRA) or bool(apart) or w.endswith(_HEH_HAMZA)
                                                or w.endswith("ه" + _HAMZA_ABOVE))
    if written:
        return got, "", []
    if got != sound and got:
        return got, GUESS_EZAFE_PARSE, ([{"sound": sound, "pos": "", "meaning": "without the ezafe"}] if sound else [])
    if RULE_TRANSLIT_EZAFE_RULES and (not sound or _old_glide_form(code, w, sound)) and before \
            and (_glide(w) or w.endswith("های")) and not w.endswith(("ه" + _ZW + "ی", "ه" + _ZW + "ای")):
        got = ezafe_sound(code, w, "", parsed=True, apart=False, _force=True)
        if got:
            base = got[:-3] if got.endswith("-ye") else got
            return got, GUESS_EZAFE_GLIDE, [{"sound": base + "yi" if not base.endswith("hā") else base + "yi", "pos": "",
                                "meaning": "the indefinite -i"}]
    return got, "", []


# a0.8.7: THE LOOK-UPS THE LINE REPEATS.  The Words line read as a book's looks a sentence up twice (wordgen's frame and
# the glosser's reading of it) and a pack's words thousands of times; `looked` keeps the answers (the dictionary's
# folder and its file's time in the key, so a dictionary installed or rebuilt is read anew) and gives each caller its
# own copy.  A result is the look-up's own: nothing else changes.  Off: every look-up asked of the dictionary.
RULE_LOOKUP_MEMO = True
RULE_ONE_ANALYSIS = True                                         # line_parse asks the syntax too
# At assembly the glosser beneath the line reads each sentence with this computer's analyzer, as the study page does
# (the parse's choices and ezafes).  Off: the glosser reads it without, which costs at assembly what the line cost
# before it was read as a book's, and stores fewer words "nothing decided" for the lists (5 of 54 on 300 sentences
# of the fa-en pack); the gaps and the readings stored are the same.  ON until the coordinator chooses.
RULE_ASSEMBLY_ANALYZER = True
_HOW_ANALYZER = "analyzer"                                       # wordsound.HOW_ANALYZER (no import here)
# a0.8.7 (tests-py, stage 3): the ways of reading a word that are this computer's alone -- its letters, the analyzer,
# the Arabic vocaliser (glosssound's how "vocaliser") -- leave the word a gap at assembly, the line a device without
# them draws; with "vocaliser" missing, a pack built where the vocaliser runs stored no reading row for its words
_HOW_THIS_COMPUTER = ("letters", _HOW_ANALYZER, "vocaliser")
_LOOKED, _LOOKED_MAX = {}, 40000


def looked(code, text, **kw):
    """lookup.look_up(code, text, **kw), remembered (RULE_LOOKUP_MEMO)."""
    import copy                                                  # noqa: E402
    import lookup                                                # noqa: E402
    if not RULE_LOOKUP_MEMO:
        return lookup.look_up(code, text, **kw)
    try:
        st = os.stat(lookup.path_for(code))
        stamp = (st.st_mtime_ns, st.st_size)
    except (OSError, Exception):
        stamp = None
    key = (lookup.DICT_DIR, str(code), text, tuple(sorted(kw.items())), stamp)
    if key not in _LOOKED:
        if len(_LOOKED) >= _LOOKED_MAX:
            _LOOKED.clear()
        _LOOKED[key] = lookup.look_up(code, text, **kw)
    res = _LOOKED[key]
    return copy.deepcopy(res) if res is not None else None


# a0.8.7 (the owner, asked "Should the Words door's sound line use the new sound line built for books and videos?":
# "Yes, use it"): every word's sound of the line is glosssound's (words_sounds), read as a book's with what the pack
# stores first; this function keeps the line's frame (a cloze's gap, the studied word read through its entry, the
# spoken line, the popover).  Off: the line as a0.8.6 drew it.  Packs already built keep their lines until assembled
# again (PACK_RULES is not raised).
RULE_LINE_AS_A_BOOK = True


def _as_book(g, tr, more, info):
    """The word's sound `tr` (what `more` and `info` say of it) given way to glosssound's word `g` where they differ:
    -> (tr, more, info).  The other reading the line had stays in the popover."""
    new = _clean(g.get("sound") or "")
    if not new or new == _clean(tr or ""):
        return tr, more, info
    old = _clean(tr or "")
    alts = [a for a in (g.get("alts") or (info or {}).get("alts") or ()) if _clean(a.get("sound") or "") != new]
    if old and old != "…" and old not in {_clean(a.get("sound") or "") for a in alts}:
        had = [a for a in (info or {}).get("alts") or () if _clean(a.get("sound") or "") == old]
        alts.append(dict(had[0]) if had else {"sound": old, "pos": (info or {}).get("pos") or "", "meaning": ""})
    info = {k: v for k, v in (info or {}).items() if k in ("rule_pos", "from")}
    if alts:                                                     # the popover: the other readings, the line's too
        info.update(alts=alts, how=g.get("how") or "", said=g.get("said") or "")
    if g.get("guess"):
        info["guess"] = g["guess"]
    if g.get("s") and _clean(g["s"]) != new:
        info["spoken"] = g["s"]
    more = {k: v for k, v in (more or {}).items() if k in ("pos", "from")}
    end = g.get("guess_end") or ""
    if end and new.endswith(end) and g.get("guess"):
        more.update(guess=g["guess"], guess_end=end)
    return new, more, info


def sentence_reading(code, text, blank=None, readings=None, ezafe=None, choice=None, studied=None, parse=None,
                     english=None, other=None, listed=None):
    """sentence_reading's line (below, `_sentence_reading`), without the places of its words."""
    return _sentence_reading(code, text, blank, readings, ezafe, choice, studied, parse, english, other, listed)[0]


def _sentence_reading(code, text, blank=None, readings=None, ezafe=None, choice=None, studied=None, parse=None,
                      english=None, other=None, listed=None, letters=None):
    """{"reading", "translit"} of a target sentence, each one line or "": the words'
    readings (kana) and transliterations, the punctuation of the sentence kept between
    them.  `blank` = (at, len), or a list of them (every piece of a compound a cloze
    blanks): the words that overlap a blank are one gap instead, so a cloze's line
    never says the answer, nor an ezafe on it.  A transliteration that knows fewer than
    two words in three is no help and is not given.  `ezafe`, {end offset}: the words the
    pack's parse found taking the Persian ezafe (pack_ezafe); the written ones need none
    (ezafe_sound).

    a0.8.5 (the transliteration brief, B and C): with them, "reading_words" and "translit_words", each line WORD BY
    WORD -- [{"t": what the line prints for it, "s": what the spoken line prints ("" where it leans on the word before:
    است, را), "how", "said", "alts", "blank", "gap"}] -- and "reading_spoken", "translit_spoken", the whole line as said
    ("" where it is said as written).  A blank's word is {"t": "___", "blank": True} and nothing else: no sound, no
    alternative, nothing that gives the answer.  `choice`, `studied`, `parse`: sentence_tokens'."""
    is_fa = languages.get_or_default(code).code == "fa"
    if is_fa and RULE_TRANSLIT_MEND:
        text = mend_text(code, text)                             # one letter for one: every offset stays true
    facts = line_facts(code, text) if is_fa else {"sure": set(), "none": set(), "next": set(), "choice": {}}
    book = {}
    if RULE_LINE_AS_A_BOOK and not GLOSS_LINE.get():
        import glosssound                                        # noqa: E402
        # at assembly (line_gaps hands `letters`) the glosser asks this computer's analyzer unless
        # RULE_ASSEMBLY_ANALYZER is off
        asks = None if letters is None or RULE_ASSEMBLY_ANALYZER else False
        book = glosssound.words_sounds(code, text, readings, ezafe, choice, parse, listed, english, other,
                                       analyzer=asks)
    keep = (studied[0], studied[1]) if studied else None

    def as_book(at, core, tr, more, info):
        """`tr` given way to the book's sound of the word at `at` (never the studied word, read through its entry)."""
        g = book.get((at, at + len(core)))
        if not g or (keep and at < keep[1] and at + len(core) > keep[0]):
            return tr, more, info
        if letters is not None and not tr and g.get("how") in _HOW_THIS_COMPUTER:
            letters.append(at)                                   # line_gaps: read only by its letters, the analyzer
            # or the vocaliser: still a gap of the line a device without them draws, so the pack stores the
            # analyzer's reading in `reading` (the a0.8.6 promise: the analyzer changes the readings, and nothing else)
        tr2, more2, info2 = _as_book(g, tr, more, info)
        if tr2 != tr and spots and spots[-1][0] == at:
            spots[-1] = (spots[-1][0], spots[-1][1], tr2)
        return tr2, more2, info2
    ez = set(ezafe or ()) - facts["none"]                        # a dictionary entry of two words reads as itself
    if is_fa and ezafe is None and parse is None and RULE_TRANSLIT_EZAFE_ADJ:
        import wordezafe                                         # noqa: E402
        ez |= set(wordezafe.adjective_ezafe(code, text)) - facts["none"]   # no parse: a noun and its adjective
    if facts["choice"]:
        choice = dict(choice or {})
        for k, v in facts["choice"].items():                     # the line's own rule decides (تو)
            if v.get("fill") and (choice.get(k) or {}).get("sound"):
                continue                                         # a preposition's: the analyzer's choice stays
            choice[k] = v
    # a kasra written on its own after a word («دنبال ِ منی»): that word's ezafe, and nothing of the line itself
    apart = {m.start() for m in re.finditer("(?<=\\S)\\s+\u0650(?=\\s|$|[.,;:!?،؛؟])", text)} if is_fa else set()
    spots = []

    def lone_kasra(piece):
        return bool(apart) and piece.strip() == "\u0650"
    extra = {k: v for k, v in (("choice", choice), ("studied", studied), ("parse", parse), ("english", english),
                                           ("other", other), ("listed", listed)) if v}
    toks = None
    if extra:
        try:
            toks = sentence_tokens(code, text, readings, **extra)
        except TypeError:                                        # a test's own sentence_tokens
            toks = None
    if toks is None:
        toks = (sentence_tokens(code, text, readings) if readings else sentence_tokens(code, text)) or []
    if not toks:
        return {"reading": "", "translit": ""}, spots
    blanks = ([tuple(blank)] if blank and not isinstance(blank[0], (list, tuple)) else list(blank or ()))

    def blanked(a, b):
        return any(a < x + n and b > x for x, n in blanks)
    reading, translit, known, words_n, gap = [], [], 0, 0, False
    ritems, titems = [], []

    def put(rd, tr, rinfo=None, tinfo=None):
        reading.append(rd)
        translit.append(tr)
        ritems.append(dict(rinfo or {}, t=rd))
        titems.append(dict(tinfo or {}, t=tr))

    def put_blank():
        put(BLANK_READING, BLANK_TRANSLIT, {"blank": True}, {"blank": True})

    def word_info(info, tail, kind):
        """The popover's facts of one word for the reading (`kind` "r") or the transliteration line ("t")."""
        if not info:
            return {}
        out = {}
        if info.get("alts"):
            out["alts"] = info["alts"]
            out["how"], out["said"] = info.get("how") or "", info.get("said") or ""
        if info.get("guess") and kind == "t":
            out["how"], out["said"] = info.get("how") or "", info.get("said") or ""
            mark_guess(out, info["guess"] if isinstance(info["guess"], str) else out["said"], info.get("alts") or ())
        sp = info.get("spoken") or ""
        if sp and (kind == "r") == bool(languages.get_or_default(code).reading_label):
            out["s"] = _clean(sp) + tail
            if info.get("full"):
                out["full"] = info["full"]
        if info.get("guess") and kind == "t":                    # the page draws it lighter (an Arabic verb's form, a name)
            if not out.get("said"):
                out["how"], out["said"] = info.get("how") or "", info.get("said") or ""
            mark_guess(out, info["guess"] if isinstance(info["guess"], str) else "a guess", info.get("alts") or ())
        return out

    def said_with(core, tr, at, info):
        """The word's sound as the line says it (the ezafe, a number as itself), what the word carries for it (a0.8.5:
        "guess" for an ezafe by the parse or the glide, its other reading in "alts"), and its place kept (`spots`)."""
        more = {}
        if not tr:
            tr = as_itself(core)
        if tr and ", " in tr and RULE_TRANSLIT_EZAFE_RULES:
            tr = tr.split(", ")[0]                               # طرح‌ها `tarh-hā, tarah-hā`: the first, as for "lī / liya"
        end = at + len(core)
        before = tr
        tr, guess, others = ezafe_said(code, core, tr, end in ez, end in apart, end in facts["sure"],
                                       end in facts["next"])
        if guess and RULE_TRANSLIT_EZAFE_RULES:
            mark_guess(more, guess, list((info or {}).get("alts") or ()) + list(others),
                       end=tr[len(before):] if before and tr.startswith(before) and tr != before else "")
            if (info or {}).get("alts"):
                more.pop("how", None)
                more.pop("said", None)                           # the choice's own words stay (said_as)
        if info and info.get("rule_pos"):
            more["pos"] = info["rule_pos"]
        if info and info.get("from"):
            more["from"] = info["from"]                          # a list of sounds' (a0.8.5): the sheet says whose
            if info.get("list_guess") and not more.get("guess"):
                mark_guess(more, info["list_guess"], info.get("alts") or ())
        if tr != before and info and info.get("spoken") and tr.startswith(before):
            more["s_end"] = tr[len(before):]                     # the spoken line says the ezafe too
        spots.append((at, end, tr))
        return tr, more

    def between(lo_at, hi_at):
        """What lies between two words the reader gave: punctuation as written, and a word nobody
        read (a dictionary that skipped it) as itself in the reading and a "…" in the line."""
        nonlocal words_n, known, gap
        pieces = list(re.finditer(r"\S+", text[lo_at:hi_at]))
        k = 0
        while k < len(pieces):
            m = pieces[k]
            # a word of two pieces the dictionary answered once (مرغ های): said again as itself
            for j in (2, 1):
                if k + j < len(pieces):
                    two = text[lo_at + m.start():lo_at + pieces[k + j].end()]
                    if two.rstrip(".,;:!?،؛؟。、") in said_as and not (
                            blanks and blanked(lo_at + m.start(), lo_at + pieces[k + j].end())):
                        span_end = pieces[k + j].end()
                        k += j
                        break
            else:
                span_end = m.end()
            k += 1
            piece = text[lo_at + m.start():lo_at + span_end]
            if lone_kasra(piece):
                continue
            if blanks and blanked(lo_at + m.start(), lo_at + span_end):
                if not gap:
                    put_blank()
                gap = True
                continue
            gap = False
            if any(unicodedata.category(ch)[0] in "LN" for ch in piece):
                words_n += 1
                # the dictionary answers a word once: the same word again says the same
                core = piece.rstrip("".join(ch for ch in piece if unicodedata.category(ch)[0] not in "LNM"))
                rd, tr = said_as.get(core, ("", ""))
                info = said_info.get(core)
                ruled = facts["choice"].get(lo_at + m.start())
                if ruled and ruled.get("sound") and tr:
                    # the same word again, chosen otherwise here by the line's rule (پیشِ تو after تو خونه)
                    tr, info = ruled["sound"], {"rule_pos": ruled["pos"]}
                tr, more = said_with(core, tr, lo_at + m.start(), info)
                tr, more, info = as_book(lo_at + m.start(), core, tr, more, info)
                tail = piece[len(core):]
                if tr:
                    known += 1
                ttail = tail.translate(_LATIN_PUNCT)
                put((rd or core) + tail, (tr or "…") + ttail, dict(word_info(info, tail, "r"), w=core),
                    dict(word_info(info, ttail, "t"), w=core, sound=tr, gap=not tr, **more))
            else:
                put(piece, piece.translate(_LATIN_PUNCT), {"p": True}, {"p": True})

    said_as, said_info = {}, {}
    for tok in toks:
        start, end, rd, tr = tok[:4]
        said_as.setdefault(text[start:end].rstrip(".,;:!?،؛؟。、"), (rd, tr))
        said_info.setdefault(text[start:end].rstrip(".,;:!?،؛؟。、"), tok[4] if len(tok) > 4 else None)
    prev = 0
    for tok in toks:
        start, end, rd, tr = tok[:4]
        info = tok[4] if len(tok) > 4 else None
        between(prev, start)
        prev = end
        if lone_kasra(text[start:end]):
            continue
        if blanks and blanked(start, end):
            if not gap:
                put_blank()
            gap = True
            continue
        gap = False
        core = text[start:end]
        if core and all(not (unicodedata.category(c)[0] in "LNM") for c in core):
            put(core, core.translate(_LATIN_PUNCT), {"p": True}, {"p": True})
            continue
        words_n += 1
        # a dictionary's word may carry the sentence's stop (است.): the stop is written after its sound
        trail = ""
        while core and unicodedata.category(core[-1])[0] not in "LNM":
            trail, core = core[-1] + trail, core[:-1]
        rtext = _clean(rd) + (trail if not rd.endswith(trail) else "")
        tr, more = said_with(core, tr, start, info)
        tr, more, info = as_book(start, core, tr, more, info)
        ttail = trail.translate(_LATIN_PUNCT)
        if tr:
            known += 1
            ttext = _clean(tr) + ttail
        else:
            ttext = "…" + ttail
        put(rtext, ttext, dict(word_info(info, trail, "r"), w=core),
            dict(word_info(info, ttail, "t"), w=core, sound=_clean(tr), gap=not tr, **more))
    between(prev, len(text))

    def join(parts):
        line = " ".join(p for p in parts if p)
        # punctuation sits on the word before it, as written
        return re.sub(r"\s+([.,;:!?。、！？，：；)»\"])", r"\1", line).strip()
    r = join(reading) if any(x for x in reading if x not in (BLANK_READING,)) else ""
    t = join(translit) if words_n and known * 3 >= words_n * 2 else ""
    out = {"reading": _clean(r) if any(tok[2] for tok in toks) else "", "translit": _clean(t)}
    if RULE_TRANSLIT_CHOICE or RULE_TRANSLIT_SPOKEN:
        if out["reading"]:
            out["reading_words"], out["reading_spoken"] = _line_words(ritems, False)
        if out["translit"]:
            out["translit_words"], out["translit_spoken"] = _line_words(titems, is_fa)
    return out, spots


def _line_words(items, lean):
    """The line word by word, and the line as said: a piece of punctuation the line writes on the word before it joins
    it (join's rule); `lean` (Persian) says است and را with the word before (wordsound.fa_spoken_after).  Only what the
    page draws is kept: "t", and "s", "alts", "how", "said", "full", "blank", "gap" where they say something."""
    import wordsound                                             # noqa: E402
    out = []
    for it in items:
        t = _clean(it.get("t") or "")
        if not t:
            continue
        if it.get("p") and out and re.match(r"[.,;:!?。、！？，：；)»\"]", t):
            out[-1]["t"] += t
            if "s" in out[-1]:
                out[-1]["s"] += t
            continue
        w = {"t": t}
        for k in ("s", "alts", "how", "said", "full", "guess", "guess_end", "pos", "from"):
            if it.get(k):
                w[k] = it[k]
        if it.get("s_end") and w.get("s"):
            tail = re.search(r"[.,;:!?\"]*$", w["s"]).group(0)
            w["s"] = w["s"][:len(w["s"]) - len(tail)] + it["s_end"] + tail
        if it.get("blank"):
            w = {"t": t, "blank": True}
        elif it.get("gap"):
            w["gap"] = True
        if lean and out and not it.get("blank") and not it.get("gap") and it.get("w"):
            prev = out[-1]
            if not prev.get("blank") and not prev.get("gap") and not prev.get("p"):
                base = prev.get("s", prev["t"])
                tail = re.search(r"[.,;:!?\"]*$", base).group(0)
                end = wordsound.fa_spoken_after(base, it["w"]) if not tail else None
                if end:
                    # said with the word before, the little word's own punctuation after them both (xub-e.)
                    prev["s"] = base + end + re.search(r"[.,;:!?\"]*$", t).group(0)
                    w["s"] = ""
                    w["lean"] = True
        if it.get("p"):
            w["p"] = True
        out.append(w)
    spoken = " ".join(x["s"] if "s" in x else x["t"] for x in out if not ("s" in x and x["s"] == ""))
    written = " ".join(x["t"] for x in out)
    return out, (spoken if spoken != written else "")


# ---------------------------------------------------------------- make

def topic_said(pack, topic):
    """A topic as a person reads it: a book's or a video's title (the pack's meta `shelf`), WordNet's "noun.food" as
    "food" (words.js topicName), else as written."""
    if topic.startswith(("book:", "video:")):
        try:
            return json.loads((pack.execute("SELECT value FROM meta WHERE key='shelf'").fetchone() or ["{}"])[0]
                              ).get(topic) or topic
        except Exception:                                    # noqa: BLE001 -- a pack before the titles
            return topic
    m = re.match(r"^(noun|verb|adj|adv)\.([a-z_]+)$", topic)
    return (m.group(2).replace("_", " ") + ("" if m.group(1) == "noun" else " (%ss)" % m.group(1))) if m else topic


def _match(pack, word, cfg, direction, off, here, code, gloss, mrng, added=None, unit=None):
    """A MATCH OF ABOUT FOUR WORDS OF ONE TOPIC (a0.8.1, workstream 11; the owner: "it should mainly try to use
    topic-related words"), the card's word among them, or None.

    Drawn for MATCH_SHARE of a met word's exercises, where a type of it is ticked.  The others are words already met
    (cfg["met"]: an answer in their history), never new ones.  Their topic: the filter's (cfg["topic"]) where the word
    is in it, else the card word's topics in the door's order (lib/topicorder.py: everyday ones first, a sensitive
    kind last); the first with enough met words; only when none has three others are met words of no shared topic
    added, and the match names its topic.  With a pictogram on this computer for each word (and "Match with
    pictures" ticked) the pictures, else the meanings.  Made with the studio's own matching engine
    (match-translations): a picture is an entry of a row."""
    if mrng.random() >= MATCH_SHARE:
        return None
    can_pics, can_means = "match_pictures" not in off, "match" not in off
    if not (can_pics or can_means):
        return None
    met = set(cfg.get("met") or ()) - {word["key"]}
    if not met:
        return None
    import topicorder

    def meaning_of(k):
        tr = [t for t in _trans(pack, k) if trans_ok(t)]
        if RULE_GLOSS_FIRST:
            # a word on its own in a match, as on its card (fixes.md 7): the dictionary's gloss first
            w = _word(pack, k)
            got = word_alone_meanings(w, tr, [t["shown"] for t in tr], {"trans": ""}) if w else []
            if got:
                return got[0]
        if tr:
            return tr[0]["shown"]
        w = _word(pack, k)
        return (w or {}).get("gloss") if w and w.get("gloss") and not _NOTE.match(w["gloss"]) and gloss_ok(w) \
            else ""

    def pic_of(k):
        # (the card word's unit's picture: `unit`, its leading translation; the others' own units)
        p = _pictures(pack, k, here, (_word(pack, k) or {}).get("head"), code,
                      unit=unit if k == word["key"] else None)
        return p[0][0] if p else None

    mine = _topics(pack, word["key"]) - set(cfg.get("shelf_off") or ())
    want = cfg.get("topic") if cfg.get("topic") in mine else None
    order = [r["topic"] for r in topicorder.order([{"topic": t, "name": topic_said(pack, t)} for t in mine])]
    if want:
        order = [want] + [t for t in order if t != want]
    best, best_topic = [], None
    for t in order:
        keys = sorted(met & {r[0] for r in pack.execute("SELECT key FROM topic WHERE topic = ?", (t,))})
        if len(keys) > len(best):
            best, best_topic = keys, t
        if len(keys) >= MATCH_N - 1:
            break
    others = mrng.sample(best, min(MATCH_N - 1, len(best)))
    if len(others) < MATCH_N - 1:
        rest = sorted(met - set(others))
        others += mrng.sample(rest, min(MATCH_N - 1 - len(others), len(rest)))
    rows, seen = [], set()
    # NO TWO WORDS OF ONE MEANING (fixes.md 8, RULE_MATCH_NO_SYNONYMS): a pack synonym of a word already in the match,
    # or a word sharing a translation with one, would match either card; another met word takes its place
    spare = [k for k in sorted(best) + sorted(met - set(best)) if k not in others] if RULE_MATCH_NO_SYNONYMS else []
    taken_syn, taken_trans = set(), set()
    for k in [word["key"]] + others + spare:
        if len(rows) >= MATCH_N:
            break
        if k in spare and len(rows) >= len(others) + 1:
            break
        if RULE_MATCH_NO_SYNONYMS:
            tk = {t["trans"] for t in _trans(pack, k)}
            if k != word["key"] and (k in taken_syn or tk & taken_trans):
                continue
        w = word if k == word["key"] else _word(pack, k)
        mean = meaning_of(k) or (added or {}).get("meaning") if k == word["key"] else meaning_of(k)
        if not w or not mean or fold(mean, gloss) in seen or fold(w["head"], code) in seen:
            if k == word["key"]:
                return None
            continue
        seen |= {fold(mean, gloss), fold(w["head"], code)}
        if RULE_MATCH_NO_SYNONYMS:
            taken_syn |= _syn(pack, k) | {k}
            taken_trans |= tk
        rows.append({"key": k, "head": w["head"], "meaning": mean, "pic": pic_of(k), "card": k == word["key"]})
    if len(rows) < 3:
        return None
    pics = can_pics and all(r["pic"] for r in rows) and len({r["pic"] for r in rows}) == len(rows)
    if pics and RULE_PICTURE_BY_MEANING:
        # NO TWO PICTURES OF ONE MEANING, NONE OF ANOTHER MEANING OF THE CARD'S WORD (the pictures-by-meaning brief B5):
        # else the match is of meanings, as where a word has no picture
        card_pids = {r[0] for r in pack.execute("SELECT pid FROM pict WHERE key = ?", (word["key"],))}
        card_trans = {t["trans"] for t in _trans(pack, word["key"])}
        meants = [picture_meant(pack, r["key"], r["pic"]) for r in rows]
        named = [m for m in meants if m]
        pics = len(set(named)) == len(named) and not any(
            not r["card"] and (r["pic"] in card_pids or (m and m in card_trans)) for r, m in zip(rows, meants))
    if not pics and not can_means:
        return None
    mrng.shuffle(rows)
    G = languages.get_or_default(gloss)
    topic = topic_said(pack, best_topic) if best_topic and len(set(others) & set(best)) >= 1 else ""
    if RULE_MATCH_NO_TOPIC:
        # NO TOPIC IS NAMED OVER A MATCH (fixes.md 8): it is the topic of one sense of a word, and the cards show the
        # meaning the sentences gave; the words are still drawn from one topic
        topic = ""
    production = direction != "comprehension"
    what = "picture" if pics else "meaning"
    prompt = ("Match each %s with its word" % what if production else "Match each word with its %s" % what) + \
        (". Words of the topic “%s”." % _clean(topic) if topic else ".")
    items = ["- %s => %s" % (_tl(r["head"]), "![picture %d](%s)" % (i + 1, PICTURE % r["pic"]) if pics
                            else _gl(r["meaning"], G)) for i, r in enumerate(rows)]
    card = [r for r in rows if r["card"]][0]
    ex = {"form": 10, "direction": "production" if production else "comprehension", "graded": "auto",
          "hint": {"first": "", "gloss_hit": "", "picture": None}, "sentence": None, "trans": "",
          "unit": word["key"], "judge_lang": code, "near": [], "accept": [], "help": [],
          "word": {"key": word["key"], "head": word["head"], "level": word["level"], "rank": word["rank"]},
          "answer": "%s — %s" % (card["head"], card["meaning"]),
          "match": {"topic": topic, "pictures": pics,
                    "rows": [{"key": r["key"], "head": r["head"], "meaning": r["meaning"], "card": r["card"]}
                             for r in rows]},
          "markdown": _block("match-translations", [
              ("prompt", prompt + "[^o]" + ("[^p]" if pics else "")),
              ("direction", "translation-to-target" if production else "target-to-translation")], items)}
    o = dict(origin_of(None, added), source="pictogram" if pics else "dictionary",
             says=("Words you have met%s, matched with %s." % (
                 " of the topic “%s”" % topic if topic else "",
                 "ARASAAC pictograms" if pics else "the meanings this pack gives them")))
    if pics:
        o["licence"] = "CC BY-NC-SA 4.0"
        o["pictogram"] = {"id": card["pic"], "credit": CREDIT_SHORT, "licence": "CC BY-NC-SA 4.0"}
    ex["origin"] = o
    ex["footnotes"] = _note(o, sorted(r["pic"] for r in rows) if pics else [])
    ex["footnotes_before"] = _note(o, sorted(r["pic"] for r in rows) if pics else [], before=True)
    ex["label"] = label_of(ex)
    ex["sentence_view"] = ex["translation"] = None
    return ex


def shelf_off_prefixes(cfg):
    """The `ref` beginnings of the chunks of the books and videos the pair switched off (cfg["shelf_off"], their
    topics `book:<slug>` / `video:<id>`; a0.8.3, item 8), as a tuple for str.startswith; () with none."""
    return tuple("chunk:%s:" % t.partition(":")[2] for t in (cfg.get("shelf_off") or ()) if ":" in t)


def make(pack, unit, sched, cfg, known, seed, direction=None, avoid=(), need_sentence=False, prefer_form=None,
         keep_meaning_of=None):
    """One exercise for `unit`.

    pack       an open practice pack (sqlite3 connection, lib/wordpack.py)
    unit       its key (`cane`, `cane|dog`), or {"key", "trans"?, "exclude": [translations
               split off into units of their own, whose sentences the whole word leaves]}
    sched      the unit's schedule file (wordstore), or None for a word never shown;
               its `history` steers away from recent sentences, its `added` gives a
               word added by hand its own meaning and sentence
    cfg        the pair's settings (wordstore.settings)
    known      word keys the learner has studied or placed: sentences whose other
               words are known are preferred
    seed       any string: the same seed draws the same exercise
    direction  "production" | "comprehension"; None takes cfg["direction"]
    avoid      sentence references never to use (the blocked list; for "Another sentence", those shown on the card)
    need_sentence  "Another sentence" (a0.8.5, point 7): None rather than the word alone or a match
    prefer_form    the kind of the card asked again on another sentence: kept where that sentence allows it
    keep_meaning_of  "Another sentence": the sentence in front (its ref); the draw keeps to its meaning where the
               unit has another sentence of it (_pick_sentence's `keep`)

    Returns the dict docs/words.md "Generating" names, plus "footnotes", "unit",
    "judge_lang" (the language `accept` is in) and "word" (headword, level, rank).
    None when the word is in neither the pack nor the learner's own words."""
    u = _unit(unit)
    cfg = dict(cfg or {})
    code, gloss = cfg.get("lang") or "", cfg.get("gloss") or "en"
    sched = sched or {}
    added = sched.get("added") if isinstance(sched.get("added"), dict) else None
    rng = random.Random("%s|%s" % (seed, u["key"]))
    direction = direction or cfg.get("direction") or "production"
    # RECALL (a0.8.1, workstream 7): always from the language of the glosses to the language practised
    recall = cfg.get("practice") == "recall"
    if recall:
        direction = "production"
    st = stage(sched)
    strict = _strict(pack)
    typed = cfg.get("typed", True)
    # KEPT ON FORM 1 (the word's own choice, wordstore.keep_on_form1): where typing the target
    # script is a barrier, the word is asked from the bank in production, whatever its stage;
    # its cards turn into flip cards (nothing typed).  Comprehension types nothing in the
    # target script and is unchanged.
    form1 = isinstance(sched.get("form1"), dict) and bool(sched["form1"].get("on"))
    word = _word(pack, u["word"]) if pack is not None else None
    if word is not None and not gloss_ok(word):
        word = dict(word, gloss="")            # a gloss the dictionary tags vulgar, offensive or a slur (fixes.md 29)
    door_gloss = (word or {}).get("gloss") or ""
    if word is None:
        if not added:
            return None
        word = {"key": u["word"], "head": sched.get("head") or u["word"], "pos": "", "rank": 0,
                "level": sched.get("level") or 0, "multi": 0, "gloss": added.get("meaning") or "",
                "nsent": 0}
    G = languages.get_or_default(gloss)
    L = languages.get_or_default(code)
    every_row = _trans(pack, word["key"]) if pack is not None else []
    trans = [t for t in every_row if trans_ok(t)]
    # A UNIT OF SEVERAL NEAR MEANINGS (a0.8.5, the meanings brief E): `word|number` takes the sentences and meanings of
    # every translation of its unit (number, figure); the whole word leaves them all
    if pack is not None and (u["trans"] or u["exclude"]):
        um = unit_map(pack, word["key"])
        if u["trans"]:
            u = dict(u, members=members_of(um, u["trans"]))
        if u["exclude"]:
            u = dict(u, exclude=set().union(*(members_of(um, t) for t in u["exclude"])))
    # THE SENTENCES OF A HIDDEN PAIRING GO WITH IT (the owner, 2026-12-12: "hide only that sentence"): a sentence filed
    # under a row trans_ok hides is never asked; the word's other sentences still are
    hidden_rows = {t["trans"] for t in every_row if not trans_ok(t)}
    own = own_meaning(added, trans, door_gloss, gloss)
    want_trans = u["trans"] or (fold(added["meaning"], gloss) if added and added.get("meaning") else "")
    mine = u.get("members") or ({u["trans"]} if u["trans"] else set())
    meanings = [t["shown"] for t in trans if not u["trans"] or t["trans"] in mine]
    if added and added.get("meaning"):
        meanings = [added["meaning"]] + [m for m in meanings if m.casefold() != added["meaning"].casefold()]
    if not meanings and word.get("gloss") and not _NOTE.match(word["gloss"]):
        # a dictionary's note on how a word is used ("Used to mark the direct object", را) is no
        # meaning to type or to choose: such a word has only its sentences (or a picture)
        meanings = [word["gloss"]]

    # the sentences this unit may use
    lowest = int(cfg.get("lowest_source") or ALONE)
    avoid = set(avoid or ())
    off = shelf_off_prefixes(cfg)
    cands = []
    if pack is not None:
        for s in _sentences(pack, word["key"]):
            if not source_allowed(s["source"], lowest) or s["ref"] in avoid:
                continue
            if off and (s["ref"] or "").startswith(off):
                continue           # a book or a video switched off (a0.8.3, item 8): never asked
            if u["trans"] and s["trans"] not in mine and not (
                    s["trans"] == "" and st != "new" and direction == "production"):
                # a part's own sentences; and in review, from the meaning to the word, the
                # unsorted ones too: the answer is the word, whichever sense the sentence has
                continue
            if s["trans"] and s["trans"] in u["exclude"]:
                continue
            if s["trans"] and s["trans"] in hidden_rows:
                continue           # filed under a hidden pairing (fixes.md 29)
            if not s["trans"] and st == "new" and not _one_sense(s):
                continue           # unsorted: may review a word, never introduce one
            cands.append(s)
    # HIS OWN SENTENCES (a0.8.5, point 6; lib/wordsentences.py): kept apart from the pack, the unit's sentences of his
    # join the list as source 0, first in it ("Your sentences first", on to begin with) or among the others
    every_mine = []
    if code and pack is not None:
        import wordsentences
        try:
            every_mine = wordsentences.candidates(code, gloss, u["key"], pack)
        except Exception:                                      # noqa: BLE001 -- a broken file never stops a card
            every_mine = []
        first = cfg.get("own_sentences_first", True)
        for m in every_mine:
            if not first:
                m["place"] = MINE_AMONG
            if m["ref"] not in avoid:
                cands.append(m)
    if pack is not None:
        if want_trans and not u["trans"]:
            chosen = [s for s in cands if s["trans"] == want_trans or s["source"] == MINE]
            cands = chosen or cands
    shelf = cfg.get("shelf") if isinstance(cfg.get("shelf"), dict) else None
    if shelf and shelf.get("name"):
        # A BOOK'S OR A VIDEO'S TOPIC (a0.8.1, workstream 10.2): its own chunks first where the word has some there
        # (they are what the person is reading or watching); asked "only sentences from this book", only them, and a
        # word with none is not asked (wordstore counts it, and the study page says how many)
        mine = [x for x in cands if (x.get("ref") or "").startswith("chunk:%s:" % shelf["name"])]
        if shelf.get("only") and not mine:
            return None
        cands = mine or cands
    if recall:
        # only a sentence a person translated: a word with none is not asked in recall (wordstore leaves it out of
        # the new words, and the pair's page counts it), never taught another way inside it
        cands = [x for x in cands if recall_ok(x)]
        if RULE_RECALL_USUAL_FIRST and pack is not None:
            # A RANK, NOT A REMOVAL (fixes.md 25, measured): the sentences where the word is the usual equivalent of
            # the marked gloss word first, the others only for a word that has none of them
            usual = recall_usual(pack, word["key"], cands)
            cands = usual or cands
    if added and added.get("sentence") and not cands and not recall:
        own = _clean(added["sentence"])
        at = own.casefold().find(word["head"].casefold())
        if at >= 0:
            import hashlib
            cands = [{"id": 0, "trans": want_trans, "source": 1, "src": own, "dst": "",
                      "form": own[at:at + len(word["head"])], "at": at, "len": len(word["head"]),
                      "hit": "", "level": word["level"], "words": len(own.split()), "whole": 0,
                      "ref": "own:" + hashlib.sha1(own.encode("utf-8")).hexdigest()[:12],
                      "origin": json.dumps(added.get("credit") or {}), "others": "[]"}]
    keep = None
    if keep_meaning_of and cands:
        # THE MEANING OF THE SENTENCE IN FRONT ("Another sentence"): what that sentence carries, as the meaning
        # choice would say it; each candidate is marked with its own, read the same way
        fb0 = meanings[0] if meanings else None
        front = next((m for m in every_mine if m["ref"] == keep_meaning_of), None)
        if front is None and pack is not None:
            front = next((x for x in _sentences(pack, word["key"]) if x["ref"] == keep_meaning_of), None)
        keep = _meaning_here(front, trans, added, fb0, strict) if front is not None else None
        if keep:
            for x in cands:
                x["here"] = _meaning_here(x, trans, added, fb0, strict) or ""
    s = _pick_sentence(cands, sched.get("history"), set(known or ()), rng, keep)
    if need_sentence and s is None:
        return None
    here = cfg.get("pictured")
    here = None if here is None else set(here)
    # THE WORD ALONE IS RANK 6 (the specification, "Sources and trust": "The dictionary's gloss,
    # or an ARASAAC pictogram"): forms 6, 7 and 8.  "Lowest source the door may use" set above
    # it holds all three back -- a word with no sentence of an allowed rank is not asked at all
    # (wordstore leaves it out of the new words too).  A meaning the learner typed for a word
    # they added is theirs, not the door's dictionary: such a word keeps its gloss card.
    alone = lowest >= ALONE
    pics = _pictures(pack, word["key"], here, word.get("head"), code, unit=u["trans"] or "") \
        if pack is not None and alone else []
    pic = pics[0][0] if pics else None
    one_pic = bool(pics) and pics[0][1] == 1
    typed_meaning = [added["meaning"]] if added and added.get("meaning") else []
    # "Pictograms as hints" is the setting's whole meaning: off, it takes the picture off forms
    # 1, 2 and 5 only.  Forms 7 and 8, where the picture is the question, stay.
    hint_pic = pic if cfg.get("pictures", True) else None
    if hint_pic and RULE_HINT_ONE_MEANING and len({t["trans"] for t in trans}) >= 2:
        # A WORD OF SEVERAL MEANINGS HAS NO HINT PICTURE (fixes.md 5 (a)): its pictograms are the word's, not a
        # meaning's, and beside a sentence of another meaning the picture shows the wrong one.  The picture
        # exercises keep it: there the picture is the question.
        hint_pic = None

    fb = meanings[0] if meanings else None
    # every meaning the pack gives, whatever a card shows of them: a typed meaning is right if it is any of them
    pack_meanings = list(meanings)
    # which form
    if recall:
        # THE LIGHTER STEP FIRST: a word met for the first time is asked in the typed cloze, its sentence's
        # translation as the cue (the bank where typing is off); from its next showing on it is the recall card.
        # A word that already has answers -- learned the door's way -- is a recall card at once, when it is due.
        if s is None:
            return None
        form = (2 if typed else 1) if st == "new" else 9
    elif s is None:
        meanings = word_alone_meanings(word, trans, meanings, u, added) if alone else typed_meaning
        if direction == "production":
            form = 7 if pic and (not meanings or (one_pic and rng.random() < 0.5)) else 6
        else:
            form = 8 if pic and one_pic and rng.random() < 0.5 else 6
        if form == 6 and not meanings:
            form = 7 if pic else None
        if form is None:
            return None
    elif direction == "comprehension":
        form = 8 if st == "new" and pic and one_pic and rng.random() < 0.34 else 5
        if form == 5 and _meaning_here(s, trans, added, fb, strict) is None:
            # THE RIGHT MEANING IS THE ONE THIS SENTENCE CARRIES (banca is "bench" on the
            # park's banca, not the word's first translation).  An unsorted sentence of a
            # word with several translations carries none we know: another sentence, or
            # the word is asked the other way.
            sorted_ = [x for x in cands if _meaning_here(x, trans, added, fb, strict) is not None]
            if sorted_:
                s = _pick_sentence(sorted_, sched.get("history"), set(known or ()), rng, keep)
            else:
                form = 1
    elif st == "new" or form1:
        form = 1
    elif st == "learning":
        form = 2 if typed else 1
    else:
        choices = [2] if typed else [1]
        # never from a sentence with no translation: the whole sentence is typed from its translation, and
        # the sentence is built from it, and it has none
        if typed and cfg.get("full_sentence", True) and s["whole"] and s["source"] < PIVOT \
                and s["dst"]:
            choices.append(4)
        if cfg.get("build_sentence") and s["source"] < PIVOT and s["dst"] \
                and 2 <= len(build_pieces(pack, code, s["src"])) <= BUILD_MAX_WORDS:
            choices.append(3)
        form = rng.choice(choices)
    if prefer_form in (5, 8) and s is not None and not recall and form in (5, 8) and form != prefer_form:
        # ANOTHER SENTENCE, THE SAME KIND (a0.8.5, point 7): the meaning chosen stays the meaning chosen, the picture
        # stays the picture, where this sentence allows it; else the kind the generator gives (the page says which)
        if prefer_form == 5 and _meaning_here(s, trans, added, fb, strict) is not None:
            form = 5
        elif prefer_form == 8 and pic and one_pic:
            form = 8
    if form == 5 and not meanings and _meaning_here(s, trans, added, fb, strict) is None:
        form = 1
    # the picture choice's two ways round, drawn here rather than in its branch below (where it was drawn, with the
    # same number from the same generator: nothing drawn changes) so its type is known before it is made
    variant8 = rng.random() < 0.5 if form == 8 else None
    if recall:
        variant8 = None
    # THE TYPES OF EXERCISE THE PERSON LEFT TICKED (a0.8.1, workstream 6): a form whose type is unticked gives way to
    # the nearest ticked type this word can be asked in (NEAREST); the word is never held back for it.  None of
    # this runs, nor draws a number, while every type the door draws today is ticked.
    off = types_off(cfg) if not recall else set()
    ty = type_of(form, direction, variant8)
    if ty in off:
        can = _can(s, cands, trans, added, fb, typed, pack, code, meanings if alone else typed_meaning, pic, one_pic,
                   strict)
        pick = next((x for x in NEAREST[ty] if x not in off and can.get(x)), None)
        if pick is None:
            return None
        form, direction, variant8 = TYPE_FORMS[pick]
        if form == 5 and _meaning_here(s, trans, added, fb, strict) is None:
            s = _pick_sentence([x for x in cands if _meaning_here(x, trans, added, fb, strict) is not None],
                               sched.get("history"), set(known or ()), rng, keep)
        if form in (6, 7, 8) and s is not None:
            if (shelf and shelf.get("only")) or need_sentence:
                return None            # only the book's sentences were asked for (or another sentence): never the word alone instead
            s, meanings = None, (word_alone_meanings(word, trans, meanings, u, added) if alone else typed_meaning)
    # A MATCH (a0.8.1, workstream 11), now and then, for a word met already: drawn with a generator of its own, so
    # every other draw is the one it was (tests/test_wordgen.py), and only where the store says which words were met;
    # never for a word kept on form 1 (its own choice: always the bank, tests/smart/fn/words.py's "kept on the bank")
    if not recall and not need_sentence and cfg.get("met") is not None and pack is not None and st != "new" \
            and not form1 and not (shelf and shelf.get("only")):
        m = _match(pack, word, cfg, direction, off, here, code, gloss,
                   random.Random("%s|%s|match" % (seed, u["key"])), added, unit=u["trans"] or "")
        if m is not None:
            return judge_bound(m)
    hinted = form == 1 or (form == 2 and st != "mature") or (form == 5 and st != "mature")
    # THE CLOZE OF A MATURE WORD KEEPS THE MARKED WORD AND THE FIRST LETTER (fixes.md 14, RULE_MATURE_CLOZE_HINT): a
    # gap has several fillers, and without them a blind solver's own right answer was refused in 27.5 % (8 to 9 % with
    # them).  The hint picture stays a learning word's.
    cloze_hint = form == 2 and (st != "mature" or RULE_MATURE_CLOZE_HINT)
    # "cards": a reading or transliteration on the cards, as a deck's vocab card has
    # them; "always": also after a meaning choice; "off": nowhere.
    reading = reading_of(code, word["head"]) if cfg.get("reading", "cards") != "off" else {}

    ex = {"form": form, "direction": direction, "graded": "auto",
          "hint": {"first": "", "gloss_hit": "", "picture": None},
          "sentence": s["ref"] if s else None, "trans": (s["trans"] if s else want_trans) or "",
          "unit": u["key"], "judge_lang": code, "near": [], "accept": [],
          "word": {"key": word["key"], "head": word["head"], "level": word["level"], "rank": word["rank"]},
          "origin": origin_of(s, added, own), "help": [],
          # WHAT THE PAGE SHOWS ONLY ONCE THE ANSWER IS GIVEN (a0.8.3): `picture`, a pictogram held back (fixes.md 4)
          "after": {"picture": None},
          # ANOTHER SENTENCE (a0.8.5, point 7): how many other sentences of the unit this card could still draw
          "sentences_left": sum(1 for x in cands if s is not None and x["ref"] != s["ref"])}
    if reading.get("from"):
        ex["sound_from"] = {"sound": reading.get("translit") or "", "name": reading["from"]}
    picture_used = None
    kind = L.name
    footref = "[^o]"
    near_words = set()
    if pack is not None:
        for k in _syn(pack, word["key"]):
            w2 = _word(pack, k)
            if w2:
                near_words.add(w2["head"])
                if RULE_SYNONYM_FORMS_NEAR:
                    # its inflected forms too (fixes.md 14): "cagnolini" in a gap of "cani" is another word wanted
                    near_words |= _forms(pack, k)
    if form in (1, 2, 3, 4, 5, 9):
        answer = s["form"]
        src = s["src"]
        # A COMPOUND IS ONE THING (a0.8.1, workstream 3's page side): every piece of the card's word, wherever it
        # stands -- دوستت and دارم, "rufe" and "an" -- is marked, blanked and kept out of the harder words alike
        pieces = pieces_of(pack, s)
        gaps = _gaps(s, pieces) if form in (1, 2) else [(s["at"], s["len"])]
        # A HARDER WORD THE SENTENCE HOLDS (docs/words.md, "help"): its meaning on a tap, where the
        # sentence is drawn as written -- the blanks and the meaning choice.  Not on build the
        # sentence, whose pieces are the controls and whose translation is shown, and never on the
        # full sentence, whose target sentence is the answer: a word of it would be given away.
        # The harder word is never one of the bank's or the choice's wrong answers either: a tap
        # would name that option.
        # A HELP THAT IS A COMPOUND (a0.8.4, D4) carries every piece (lib/wordpieces.py: help_of's way, and a
        # pack built before has none, so it reads as it did)
        helps = __import__("wordpieces").helps(s, pieces) if form in (1, 2, 5) else []
        ex["help"] = __import__("wordpieces").page_helps(helps)
        # every compound standing in the sentence, for a tap on any of its pieces after the answer (D5)
        ex["compounds"] = __import__("wordpieces").compounds(pack, s, pieces) if pack is not None else []
        help_keys = [h["key"] for h in helps]
        before, after = src[:s["at"]], src[s["at"] + s["len"]:]
        show_pic = hint_pic if hinted and form in (1, 2, 5) else None
        if show_pic and RULE_HINT_GLOSS_MEANING and s.get("trans") \
                and languages.get_or_default(gloss).code.split(".")[0] == "en":
            # fixes.md 5 (b), off by default: in a pair glossed in English, none beside a sentence filed under another
            # meaning than the one the dictionary's gloss begins with (its first line's translation, dict_sense 0)
            first = [t["trans"] for t in trans if t.get("dict_sense") == 0]
            if first and s["trans"] not in first:
                show_pic = None
        hit = s["hit"] if (form in (1, 9) or (form == 2 and cloze_hint)) else ""
        glossline = _glossline(s["dst"], hit, G)
        # THE TARGET SENTENCE'S READING OR TRANSLITERATION (the specification's modifiers: "where the
        # language has one"; the setting: "as the cards already do"): a line under the sentence, drawn as
        # a card's `reading` and `transliteration` fields are -- the transliteration hidden by the page's
        # Hide transliterations.  A cloze's line has a gap where the word is; build the sentence and the
        # whole sentence have none (it would give the order, or the answer, away).
        said = {"reading": "", "translit": ""}
        if form in (1, 2, 5) and cfg.get("reading", "cards") != "off" and L.script != "latin":
            # a0.8.5 (the transliteration brief, A): the word studied is read through the entry the card studies; the
            # analyzer's choices are the pack's, else this computer's analyzer's where it has one
            chosen = pack_choice(pack, src)
            if chosen is None and L.code == "ar" and RULE_TRANSLIT_ARABIC:
                chosen = __import__("wordarabic").line_choice(code, src)   # this computer's Farahidi, where it is
            line = {"studied": (s["at"], s["at"] + s["len"], studied_entries(pack, word["key"], u["trans"])),
                    "choice": chosen, "parse": None if chosen else line_parse(code, src),
                    "listed": pack_listed(pack, src)}
            if L.code == "ar" and RULE_TRANSLIT_ARABIC and s.get("dst") and languages.get_or_default(gloss).code == "en":
                line["english"] = s["dst"]                       # the sentence's own translation: a verb's person
            if L.code in ("ar", "fa"):
                line["other"] = __import__("wordnames").other_side(s.get("dst"), s.get("origin"))   # a name
            said = sentence_reading(code, src, gaps if form in (1, 2) else None, pack_readings(pack, src),
                                    pack_ezafe(pack, src), **line)
            if form in (1, 2) and said["translit"]:
                # THE LINE WHOLE ONCE IT IS ANSWERED (the phase-2 review's B 20): the gap's sound, never before
                whole_said = sentence_reading(code, src, None, pack_readings(pack, src), pack_ezafe(pack, src), **line)
                whole = whole_said["translit"]
                if whole and whole != said["translit"]:
                    ex["after"]["translit"] = whole
                    ex["after"]["line"] = line_view(whole_said, cfg)
            ex["line"] = line_view(said, cfg)
            if ex["line"] and L.code == "ar" and chosen is None:
                # DRAWN WITHOUT THE ANALYZER (a0.8.5, the Arabic line's page part): neither the pack nor this computer
                # chose among the words' readings, so the page says once how such a line reads (words.js lineNote)
                ex["line"]["bare"] = True
        read_fields = [("reading", said["reading"]), ("transliteration", said["translit"])]
        # THE WORD WRITTEN WITH OR WITHOUT ITS SPACE IS THE SAME ANSWER: a sentence writing می کنم (the verb
        # prefix apart, as much of the Web does) accepts میکنم and می‌کنم, and one writing the word joined
        # accepts it apart.  The pack holds both spellings of a joined word as its forms (lib/wordpack.py
        # joins), and only those count, never any two words run together.
        same = sorted({fold(f, code) for f in (_forms(pack, word["key"]) if pack is not None else ())
                       if " " in f or " " in answer} - {fold(answer, code)})
        same = [f for f in same if f.replace(" ", "") == fold(answer, code).replace(" ", "")]
        if s["source"] == SOLO and not s.get("dst") and form in (1, 2, 5):
            # A MACHINE'S READING, ON A TAP (the after-the-second-evaluation brief, 5.2): the sentence nobody
            # translated, which the study page may have a translator read, made then and kept nowhere.  Offered
            # where a person's translation would be in view in this form -- the clozes show it with the
            # sentence -- and after the answer where it would give the answer away: the meaning choice asks
            # what the word means.  Never for the word alone (forms 6 to 8 have no sentence), never on a sentence
            # a person translated, and building and the whole sentence never take a sentence with no translation.
            # Where the pack carries the computer's reading of it (a0.8.3, the owner's decision of 2026-12-12: made
            # when the pack is assembled, lib/wordmachine.py), "stored" and "by" carry it and its credit, and the page
            # draws it on the press with no translator; else the tap asks the device's own, as before.
            ex["machine"] = wordmachine.offer(pack, src, _clean(src), "now" if form in (1, 2) else "after")
        if form in (1, 2):
            # one blank a place: the card's own `w`, and `w2`, `w3` for a piece standing apart (the renderer reads each
            # as a blank, and the typed ones are joined in their order: "rufe an")
            names, text, end, more = {}, "", 0, 1
            for k, (a, n) in enumerate(gaps):
                if a == s["at"]:
                    names[(a, n)] = "w"
                else:
                    more += 1
                    names[(a, n)] = "w%d" % more
                text += (_part(src[end:a]).lstrip() if k == 0 else _part(src[end:a])) + "[[%s]]" % names[(a, n)]
                end = a + n
                # a combining mark written right after the word (the kasra of حرفِ, outside the pack's span) is the
                # word's: the gap takes it, or it hangs beside the gap box (a0.8.4 look)
                while end < len(src) and unicodedata.category(src[end]) == "Mn" and (k + 1 == len(gaps)
                                                                                   or end < gaps[k + 1][0]):
                    end += 1
            text = "[%s%s]{tl}" % (text, _part(src[end:]).rstrip())
            # the pieces' own rows, and the answer said and judged as the compound written whole: "rufe … an"
            # shown, "rufe an" typed (the page joins its fields in their order)
            extra_rows = [(names[g], _clean(src[g[0]:g[0] + g[1]])) for g in gaps if names[g] != "w"]
            said_whole = " … ".join(_clean(src[a:a + n]) for a, n in gaps)
            typed_whole = " ".join(_clean(src[a:a + n]) for a, n in gaps)
            what = "Complete the sentence."
            if s["source"] == SOLO:
                # A SENTENCE WITH NO TRANSLATION: the cue is the word's meaning, where a translated
                # sentence would be -- the unit's translation for a split word, the dictionary's gloss
                # otherwise, and every meaning for a sentence of a word with several (nothing says which)
                here = _meaning_here(s, trans, added, fb, strict)
                cue = [here] if here else ([t["shown"] for t in trans] or meanings)
                if RULE_CUE_GLOSS and not u["trans"] and not (added and added.get("meaning")):
                    # THE DICTIONARY'S GLOSS IS THE CUE (fixes.md 16): never a row only the sentences gave, nor one
                    # with fewer than three sentences -- the cue was faulted in 69.7 % where it was such a row.  A
                    # word with neither keeps today's cue.
                    g = door_gloss if door_gloss and not _NOTE.match(door_gloss) else ""
                    rows = [t["shown"] for t in trans if t.get("dict_sense") is not None and t["dict_sense"] >= 0
                            and (t.get("n") or 0) >= 3]
                    cue = ([g] if g else rows) or cue
                ex["cue"] = cue
                # the cue is a mark of its own ({no-bold}), as a translation is: the study page sets it on a line of
                # its own, in the gloss language's direction (workstream 4 of a0.8.1)
                prompt = "%s %s%s" % (what, ("The word means: [%s]{no-bold}" % _gl("; ".join(cue[:6]), G))
                                      if cue else "", footref)
            else:
                prompt = "%s %s%s" % (what, ("[%s]{no-bold}" % glossline) if glossline else
                                      ("(%s)" % _clean(meanings[0]) if meanings else ""), footref)
            fields = [("prompt", prompt), ("image", PICTURE % show_pic if show_pic else "")]
            if form == 1:
                bank = _distractors(pack, word, OPTIONS - 1, rng, mature=st == "mature",
                                    right=[answer, word["head"]], code=code, avoid_keys=help_keys)
                shown = tidy_options([answer] + [x for _n, x in extra_rows] +
                                     [_like_form(pack, k, v, answer) for v, k in bank], code)
                rows = ["- [w] %s" % _tl(shown[0])] + ["- [%s] %s" % (nm, _tl(x)) for (nm, _x), x in zip(
                    extra_rows, shown[1:])] + ["- [ ] %s" % _tl(v) for v in shown[1 + len(extra_rows):]]
            else:
                fields += [("answer-mode", "typed"), ("hint", "first-letter" if cloze_hint else "")]
                # several rows for one slot are the answers the typed blank accepts
                rows = ["- [w] %s" % _tl(x) for x in [answer] + same] + ["- [%s] %s" % (nm, _tl(x))
                                                                         for nm, x in extra_rows]
                ex["hint"]["first"] = fold(answer, code)[:1] if cloze_hint else ""
            fields.append(("text", text))
            fields += read_fields
            ex["markdown"] = _block("fill-blanks", fields, rows)
            ex["answer"] = said_whole if extra_rows else answer
            ex["accept"] = [fold(typed_whole, code)] if extra_rows else \
                [fold(answer, code)] + same + [f for f in script_twins(pack, word["key"], answer, code)
                                               if f not in same and f != fold(answer, code)]
            # (a piece of a compound's answer -- "rufe" of "rufe … an" -- is never "another word", though a synonym
            # has it among its forms: it is half the answer, and wrong)
            pieces_typed = {fold(x, code) for x in re.split(r"\s+|…", answer) if x.strip()}
            ex["near"] = sorted({fold(f, code) for f in _forms(pack, word["key"])} - set(ex["accept"])
                                | ({fold(n, code) for n in near_words} - pieces_typed - set(ex["accept"]))) \
                if form == 2 else []
            ex["hint"]["gloss_hit"] = s["hit"] if hit else ""
            ex["hint"]["picture"] = show_pic
            picture_used = show_pic
            if form == 2 and RULE_GAP_OTHER_WORDS:
                # the other words that fit, shown only once answered (`after`, as the meaning choice's picture)
                others = gap_others(pack, word["key"], ex["trans"], answer, code)
                if others:
                    ex["after"]["others"] = others
            if form == 2 and RULE_SELF_RATE_AFTER_MISS:
                # AFTER A MISS THE LEARNER MAY RATE THE ANSWER (fixes.md 14): a gap has several fillers and one is
                # stored, so "I was right" is offered and the page says why
                ex["self_rate"] = "gap"
        elif form == 3:
            toks = build_pieces(pack, code, src)
            rows = ["- [%d] %s" % (i + 1, _tl(t)) for i, t in enumerate(toks)]
            ex["markdown"] = _block("construct-sentence", [
                ("prompt", "Build the sentence. [%s]{no-bold}%s" % (glossline, footref))], rows)
            ex["answer"] = _clean(src)
            ex["accept"] = [fold_text(src, code)]
            if RULE_SELF_RATE_AFTER_MISS:
                # a sentence has several orders and one is stored (fixes.md 14): "I was right" after a miss, said why
                ex["self_rate"] = "order"
        elif form in (4, 9):
            # "Compared with every known human translation" (the specification's table): the other
            # sentences of the corpus linked to the same gloss sentence, which the pack keeps in
            # `alt`, and this word's other sentences with that gloss sentence
            same = [x["src"] for x in cands if fold_text(x["dst"], gloss) == fold_text(s["dst"], gloss)
                    and x["whole"] and x["source"] != PIVOT]
            alts, seen = [], set()
            for a in [src] + same + _alternatives(pack, s["dst"]):
                f = fold_text(a, code)
                if f and f not in seen:
                    seen.add(f)
                    alts.append(a)
            prompt = "Translate into %s." % kind if form == 4 else (
                "Say it in %s: write the sentence, or think it, then show the answer." % kind)
            ex["markdown"] = _block("translate-sentence", [
                ("prompt", prompt + footref), ("text", glossline)],
                ["- [x] %s" % _tl(a) for a in alts])
            ex["answer"] = _clean(src)
            ex["accept"] = [fold_text(a, code) for a in alts]
            ex["graded"] = "self"
            if form == 9:
                # the one thing a machine says of a recalled sentence: whether the word is in it, in any of its forms
                ex["recall"] = {"forms": sorted({word["head"], answer} | set(
                    _forms(pack, word["key"]) if pack is not None else ()), key=lambda f: (-len(f), f))}
        else:  # 5
            # NO PICTOGRAM BESIDE "CHOOSE THE MEANING" BEFORE THE ANSWER (fixes.md 4, RULE_MEANING_PICTURE_AFTER): beside
            # four meanings it is either the answer or a wrong one.  It is held, and shown with the feedback (`after`)
            held_pic = None
            if show_pic and RULE_MEANING_PICTURE_AFTER:
                held_pic, show_pic = show_pic, None
            # The word is marked in colour inside the sentence: one target-language run
            # holding a coloured piece (markdown/exlex/segcolour.py), so a right-to-left
            # sentence stays one run in its own order.  Bold (**…**) is not read inside a
            # […]{tl} run and was shown as asterisks.
            marked = marked_run(sentence_view(s, code, pieces))
            right = _meaning_here(s, trans, added, fb, strict)
            every = [t["shown"] for t in trans] + meanings + ([word["gloss"]] if word.get("gloss") else [])
            others = _distractors(pack, word, OPTIONS - 1, rng, mature=st == "mature", want="gloss",
                                  right=every + [h["gloss"] for h in helps], avoid_keys=help_keys,
                                  avoid_trans={t["trans"] for t in trans}, code=code,
                                  like=right if G.code.split(".")[0] == "en" else None)
            said = tidy_options([right] + [v for v, _k in others], gloss)
            right = said[0]
            opts = [(right, True)] + [(v, False) for v in said[1:]]
            rng.shuffle(opts)
            rows = ["- [%s] %s" % ("x" if ok else " ", _gl(v, G)) for v, ok in opts]
            fields = [("prompt", "What does the word in colour mean here? %s%s"
                       % (marked, footref)),
                      ("image", PICTURE % show_pic if show_pic else "")] + read_fields
            if cfg.get("reading") == "always" and (reading.get("translit") or reading.get("reading")):
                fields.append(("explanation-correct", "%s: %s" % (
                    _clean(word["head"]), _clean(" · ".join(x for x in (reading.get("reading"),
                                                                       reading.get("translit")) if x)))))
            ex["markdown"] = _block("single-choice", fields, rows)
            ex["answer"] = right
            ex["accept"] = [fold(right, gloss)]
            ex["judge_lang"] = gloss
            if held_pic:
                ex["after"]["picture"] = held_pic
            ex["hint"]["picture"] = show_pic
            picture_used = show_pic
    elif form in (6, 7):
        head = word["head"]
        flip = not typed or cfg.get("cards") == "flip" or (form1 and direction == "production")
        production = direction == "production"
        picture_used = pic if form == 7 else None
        if form == 7:
            ex["origin"] = dict(ex["origin"], source="pictogram",
                                says=("Added by you on %s. " % ex["origin"]["added"]
                                      if ex["origin"].get("added") else "") +
                                "The word alone, with an ARASAAC pictogram.",
                                licence="CC BY-NC-SA 4.0")
        if flip:
            ex["graded"] = "self"
            if form == 7:
                # the specification's table: "`flashcard` with `front-image`" -- a vocab card whose
                # front is the pictogram and a question, whose back is the word (with its reading or
                # transliteration as the card's notes, which go on the answer side)
                ex["markdown"] = _block("flashcard", [
                    ("card-type", "vocab"),
                    ("front", "What is this in %s?%s" % (kind, footref)),
                    ("back", _tl(head)),
                    ("notes", _clean(reading.get("reading") or reading.get("translit") or "")),
                    ("front-image", PICTURE % pic)])
            else:
                ex["markdown"] = _block("flashcard", [
                    ("card-type", "vocab"), ("target", _tl(head)),
                    ("reading", _clean(reading.get("reading", ""))),
                    ("transliteration", _clean(reading.get("translit", ""))),
                    ("meaning", _gl("; ".join(meanings[:3]), G)),
                    ("source", "Where this comes from%s" % footref),
                    ("direction", "reverse" if production else "forward")])
            ex["answer"] = head if production or form == 7 else meanings[0]
            ex["accept"] = [fold(head, code)] if production or form == 7 else \
                _meaning_answers(meanings + [m for m in pack_meanings if m not in meanings], gloss,
                                 door_gloss if alone else "")
            if not (production or form == 7):
                ex["judge_lang"] = gloss
        elif form == 7 or production:
            if form == 7:
                prompt = "Type the %s word for this picture.%s" % (kind, footref)
            else:
                prompt = "Type the %s word for: %s%s" % (kind, _gl("; ".join(meanings[:3]), G), footref)
            ex["markdown"] = _block("fill-blanks", [
                ("prompt", prompt), ("image", PICTURE % pic if form == 7 else ""),
                ("answer-mode", "typed"), ("hint", "first-letter" if st != "mature" else ""),
                ("text", "[[[w]]]{tl}")], ["- [w] %s" % _tl(head)])
            ex["answer"] = head
            ex["accept"] = [fold(head, code)] + [f for f in script_twins(pack, word["key"], head, code)
                                                 if f != fold(head, code)]
            ex["near"] = sorted(({fold(f, code) for f in _forms(pack, word["key"])} if pack else set())
                                - set(ex["accept"]) | {fold(n, code) for n in near_words})
            if form == 7:
                # the pictogram's other names are right (fixes.md 12 (D)): the picture is all the card shows
                ex["accept"] += [f for f in picture_names(pack, pic, code, word["key"]) if f not in ex["accept"]]
            if RULE_TYPED_CARD_NEAR_RIGHT:
                # a word card asks for the word, and another form or a synonym of it is that word (fixes.md 12 (A))
                ex["accept"] += [f for f in ex["near"] if f not in ex["accept"]]
                ex["near"] = []
            ex["hint"]["first"] = fold(head, code)[:1] if st != "mature" else ""
            ex["hint"]["picture"] = picture_used
        else:
            # comprehension, typed: the meaning is typed, in the gloss language
            ex["markdown"] = _block("fill-blanks", [
                ("prompt", "What does %s mean? Type it in %s.%s" % (_asked(head), G.name, footref)),
                ("answer-mode", "typed"), ("text", "[[w]]")],
                ["- [w] %s" % _gl(m, G) for m in meanings[:6]])
            ex["answer"] = meanings[0]
            ex["accept"] = _meaning_answers(meanings + [m for m in pack_meanings if m not in meanings], gloss,
                                 door_gloss if alone else "")
            ex["judge_lang"] = gloss
    else:  # 8, picture choice
        head = word["head"]
        ex["origin"] = dict(origin_of(None, added), source="pictogram",
                            says="The word alone, with ARASAAC pictograms.", licence="CC BY-NC-SA 4.0")
        if variant8:
            others = _distractors(pack, word, OPTIONS - 1, rng, want="pict", right=[pic], here=here,
                                  right_meant=picture_meant(pack, word["key"], pic))
            opts = [(pic, True)] + [(v, False) for v, _k in others]
            rng.shuffle(opts)
            ex["markdown"] = _block("single-choice", [
                ("prompt", "Which picture is %s?%s" % (_asked(head), footref))],
                ["- [%s] ![%s](%s)" % ("x" if ok else " ", "picture %d" % (i + 1), PICTURE % v)
                 for i, (v, ok) in enumerate(opts)])
            ex["answer"] = str(pic)
            ex["accept"] = [str(pic)]
        else:
            others = _distractors(pack, word, OPTIONS - 1, rng, right=[head])
            said = tidy_options([head] + [v for v, _k in others], code)
            opts = [(said[0], True)] + [(v, False) for v in said[1:]]
            rng.shuffle(opts)
            ex["markdown"] = _block("single-choice", [
                ("prompt", "Which word names this picture?%s" % footref), ("image", PICTURE % pic)],
                ["- [%s] %s" % ("x" if ok else " ", _tl(v)) for v, ok in opts])
            ex["answer"] = head
            ex["accept"] = [fold(head, code)]
            # THE OPTIONS' WORDS AND KEYS, FOR AFTER THE ANSWER (a0.8.4): each opens its own entry (lib/words.js
            # pictureOpen), by its key -- a compound its own, never its first piece
            ex.setdefault("after", {})["words"] = [{"text": t, "key": k} for t, k in
                                                   zip(said, [word["key"]] + [k for _v, k in others])]
        picture_used = pic
    if own and s is not None and ex["origin"].get("source") not in ("added", "mine") \
            and _clean(added["meaning"]) in ex["markdown"]:
        # a door's sentence, and the meaning the learner typed shown with it (a meaning choice,
        # say): the sentence is the door's, the meaning theirs, and the sheet says which is which
        ex["origin"]["says"] += " The meaning \u201c%s\u201d %s." % (
            _clean(added["meaning"]), "came with the word" if added.get("taken") else "is the one you typed")
    # every picture the exercise shows is credited (a picture choice shows four)
    shown = sorted({int(x) for x in re.findall(r"images/arasaac-([0-9]+)\.png", ex["markdown"])})
    # the line under the exercise before the answer (fixes.md 18): `footnotes` once it is given.  A picture held for
    # after the answer (fixes.md 4) is credited in that full line only, as it is shown only then
    ex["footnotes_before"] = _note(ex["origin"], shown, before=True)
    held = (ex.get("after") or {}).get("picture")
    ex["footnotes"] = _note(ex["origin"], sorted(set(shown) | {held}) if held else shown)
    ex["label"] = label_of(ex)
    # THE SENTENCE AND ITS TRANSLATION, AS DATA (a0.8.1, workstreams 4 and 5): what the study page sets in blocks of
    # their own, opens a word of on a tap and copies.  Only for the forms that hold a sentence; the translation only
    # where a person wrote one (a sentence with no translation has none, and a machine's reading is never this)
    ex["sentence_view"] = sentence_view(s, code, pieces_of(pack, s)) if s is not None and form in (1, 2, 3, 4, 5, 9) else None
    ex["translation"] = translation_of(s, gloss) if s is not None and form in (1, 2, 3, 4, 5, 9) else None
    if picture_used:
        ex["markdown"] = ex["markdown"].replace(footref, footref + "[^p]", 1)
        ex["origin"]["pictogram"] = {"id": picture_used, "credit": CREDIT_SHORT,
                                     "licence": "CC BY-NC-SA 4.0"}
    # what the doors that mark it take, and no more (JUDGE_MAX_*): a card is always marked
    return judge_bound(ex)
