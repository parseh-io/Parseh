#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PERSIAN EZAFE BY THE PARSER, for the Words door's transliteration line (a0.8.4).

The line under a Persian sentence (lib/wordgen.py sentence_reading) says each word's own sound, and the ezafe
where it is sure.  Two things make it sure, and a wrong sound stays worse than a gap:

- WRITTEN SIGNS (wordgen.ezafe_sound, RULE_TRANSLIT_EZAFE_WRITTEN): a kasra at the end of a word (کتابِ), ۀ, or ه
  with the hamza above (خانهٔ).  They need no parser and are drawn on every install.
- THE PARSE (this module, RULE_TRANSLIT_EZAFE_PARSED): where the Persian analyzer (UDPipe, persian-seraji) is
  installed on the computer that assembles a pack, the builder parses each sentence once and keeps, in the
  pack's table `ezafe`, the places where a word takes it (`ezafe_ends`).  A device then draws the same line with
  no analyzer.  The ی written after ا or و (صدای, نیروهای) is the ezafe's glide OR the indefinite -i, written
  alike: it is taken as an ezafe only where the parse says so.

THE RULE, over the Seraji treebank's relations (checked on the model's own parses; docs/words.md "The ezafe"):

- A NOUN, PROPN, ADJ or PRON takes the ezafe when a word AFTER it depends on it as `amod` (an adjective) or
  `nmod:poss` / `nmod` (a possessor, a noun that qualifies it) -- the modifier itself a NOUN, PROPN, ADJ, PRON
  or NUM, with no adposition of its own (`case`: an nmod with one is a prepositional phrase, دانشجو در تهران).
- THE CHAIN: the head and its modifiers, each with what depends on it, follow one another without a gap; the
  last word of every piece but the last takes the ezafe (xāne-ye bozorg-e pedaram).  The chain stops at the
  first piece that does not follow on.
- Not across a punctuation mark; not on a word whose own piece ends in a clitic the parser splits off (پدرم:
  pedar-am, never pedar-am-e); not on the indefinite (ه‌ای, ـیی, a ی after a consonant its lemma has not: کتابی);
  not on a superlative (ـترین), which stands before its noun; not before an adjective that is the last word before a
  copula (کتاب خوب است is "the book is good", which the model often reads as amod), nor before a noun or adjective
  that is the last word before a verb (به پلیس گزارش کرد: a light verb's noun the model reads as nmod); not through
  بعد, قبل, پیش (یک سال بعد, a year later).  `flat` (a name, علی رضایی, said without it -- but also شهر تهران, said
  with it: missed rather than guessed), `compound`, `compound:lvc` (a light verb), `acl`, `appos`, `det`, `nummod`
  never make one.
- ها or های written apart after a noun (مرغ های) is part of that noun: the parser makes it a word of its own.
- GUARDS added after the first reader's check (a0.8.4: 32 wrong of 192 added), each from a line it counted wrong,
  on the model's own parse (tests/fixtures/ezafe_sample_parses.json):
  - an indefinite or an adverb: a plural in -ات with the indefinite (حرکاتی); a word said twice (دوان دوان);
    به نظر before an adjective; a head that is an adverbial phrase (`advcl`, `advmod`: در آخر);
  - a word and its suffix written apart (لعاب دار, نفت خیز, کج کاران): no ezafe before the suffix;
  - across a clause or a predicate: a verb the model read as a noun, in the piece or as the head (طول می کشد,
    بهبود نیافت, می تواند); a comparative with از (بالاتر از); a time said with بعد / قبل / پیش (سال بعد);
  - after a number or a counter: a number is no head (صد دانشجو); a unit counted (چندین جلد سفرنامه) takes none
    before a noun.
  Each turns a wrong ezafe into a missing one; none adds one.
  A fresh reader then found 28 wrong of 186 on 100 new lines: still over one in ten, so a0.8.4 keeps the table in
  the pack and the line does not say it (wordgen.RULE_TRANSLIT_EZAFE_SAID = False).

The parse is a machine's, and wrong at times: what the builder keeps is its guess, which a reader checks
(TODOs/PROMPT-a0.8.4-words-persian-ezafe.md, D).  Persian and its varieties only; Arabic's construct state has no
linking sound in the line's convention.
"""
import re

import languages

HEADS = {"NOUN", "PROPN", "ADJ", "PRON"}
MODIFIERS = {"NOUN", "PROPN", "ADJ", "PRON", "NUM"}
RELATIONS = {"amod", "nmod", "nmod:poss"}
PLURAL_APART = {"ها", "های"}                  # the plural written as a word of its own after its noun
def _gloss_line():
    """The glosser's line is reading (wordgen.GLOSS_LINE): its rules, never the Words line's."""
    try:
        import wordgen                                           # noqa: E402
        return wordgen.GLOSS_LINE.get()
    except Exception:
        return False


def _compound_verb(noun, infinitive):
    """Is «noun infinitive» an entry of the Persian dictionary (راه رفتن, از دست رفتن): a compound verb?"""
    try:
        import lookup                                            # noqa: E402
        c = lookup._conn("fa")
        return c.execute("SELECT 1 FROM entry WHERE headword = ? LIMIT 1", (noun + " " + infinitive,)).fetchone() \
            is not None
    except Exception:                                            # the ezafe is a help, never a fault
        return False


# a0.8.7 (core's review, the text bare), the glosser's line only (wordgen.GLOSS_LINE): a possessor (nmod:poss) before a
# verb keeps its noun's ezafe unless the verb is a light verb, whose noun it may be (به قسمت خزندگان رفتند qesmat-e; به پلیس گزارش کرد, no ezafe)
RULE_POSSESSOR_BEFORE_A_VERB = True
# a0.8.7 (core's first plain read, fa-en): a word written with its preposition (به‌صورت, be + surat) that the model makes
# a modifier is a prepositional phrase as به صورت is: no ezafe in front of it (آینه به‌صورت خود: āyene, not āyene-ye)
RULE_PREPOSITION_WRITTEN_ON = True
LIGHT_STEMS = ("کرد", "کن", "شد", "شو", "داد", "ده", "زد", "زن", "گرفت", "گیر", "کشید", "کش", "خورد", "خور", "آورد",
               "آور", "داشت", "دار", "گذاشت", "گذار", "یافت", "یاب", "افتاد", "افت", "نمود", "نما", "ساخت", "ساز", "بست",
               "بند", "آمد", "آی")
COPULAS = {"است", "هست", "هستند", "هستم", "هستی", "هستیم", "هستید", "بود", "بودند", "بودم", "بودی", "بودیم",
           "بودید", "نیست", "نیستند", "نبود", "نبودند", "شد", "شده", "باشد"}
NOT_MODIFIERS = {"بعد", "قبل", "پیش", "می", "نمی"}     # یک سال بعد: a year later, said without it
TIME_AFTER = {"بعد", "قبل", "پیش"}             # سال بعد: a time said with them is no modifier of the word before
VERB_PREFIXES = {"می", "نمی"}                  # a verb written apart (می تواند), which the model may read as nouns
# numbers the model may read as nouns, and the words that count (چند صد, چندین جلد): no ezafe after them
NUMBER_WORDS = {"صد", "دویست", "سیصد", "چهارصد", "پانصد", "ششصد", "هفتصد", "هشتصد", "نهصد", "هزار", "میلیون",
                "میلیارد", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه", "ده", "بیست", "سی", "چهل", "پنجاه",
                "شصت", "هفتاد", "هشتاد", "نود"}
COUNTERS = {"چند", "چندین"}
# the words that count (چندین جلد سفرنامه, several volumes of travels): counted, they take no ezafe before a noun
UNITS = {"جلد", "عدد", "نفر", "تا", "دستگاه", "رأس", "راس", "قطعه", "فوت", "متر", "کیلومتر", "کیلوگرم", "کیلو",
         "گرم", "تن", "لیتر", "سانتیمتر", "میلیمتر", "اینچ", "مایل", "درصد", "دلار", "تومان", "ریال", "یورو", "جفت",
         "بسته", "فقره", "برگ", "شاخه", "دانه", "تخته", "باب"}
# a suffix written apart from its word (لعاب دار, نفت خیز, کج کاران): the word and it are one, no ezafe between
SUFFIXES_APART = {"دار", "داران", "خیز", "کاران", "گر", "گران", "ساز", "سازان", "آمیز", "پذیر", "ناک", "وار",
                  "مند", "مندان", "نشین", "شناس", "شناسان", "گذار", "گزار", "پرداز", "زا"}
IDIOMS = {("به", "نظر")}                       # به نظر before an adjective: "it seems", no ezafe
_ZWNJ = "‌"
# a0.8.5 (the seven points, A4: the parse's ezafe said, as a guess): never between two names; a two-word dictionary
# entry (سیب زمینی) is kept from it where the line is drawn (wordgen.line_facts "none")
RULE_NO_EZAFE_IN_A_NAME = True
# a0.8.7 (the sound lane, turn 3; the yardstick's 600 chunks read word by word, the analyzer level): the parse's ezafe
# on a TITLE before a name (پروفسور فلیتویک, ملا باجی: profesor flitvik, never profesor-e) and on a DETERMINER or a
# quantifier the model reads as a noun (همون پول, یه کافی‌شاپ, همگی: hamun pul, never hamun-e) was wrong each time.
RULE_TITLES_AND_DETERMINERS = True
TITLES = {"پروفسور", "پرفسور", "دکتر", "مهندس", "ملا", "ملّا", "حاج", "حاجی", "سید", "شیخ", "سرهنگ", "سروان",
          "ستوان", "سرگرد", "تیمسار", "ژنرال", "کاپیتان", "عمو", "خاله", "دایی", "عمه", "سر", "مادام", "موسیو",
          "میرزا", "استاد", "خانم", "قربان", "بانو"}
DETERMINERS = {"این", "آن", "اون", "همین", "همان", "همون", "همچین", "چنین", "چنان", "یه", "یک", "هر", "هیچ",
               "همگی", "کدام", "کدوم", "فلان", "چه", "چند", "چندین", "خیلی", "بعضی", "برخی"}


def takes_parse(code):
    """Is the ezafe of this language made by the parse (Persian and its varieties)?"""
    return languages.get_or_default(code).code == "fa"


_YEH = ("ی", "ي")


def indefinite(surface, lemma=None):
    """Does this word end in the indefinite (or relative) -i, which never takes the ezafe: ه‌ای (خانه‌ای, a
    house; its ezafe is written ۀ or ه‌ی), ـیی after a vowel (صدایی, هایی), a ی after a consonant that the
    lemma has not (کتابی beside کتاب; فارسی keeps its own)."""
    s = (surface or "").rstrip()
    if not s.endswith(_YEH):
        return False
    if s[:-1].endswith(("ه" + _ZWNJ + "ا", "ه ا")):
        return True
    if s[:-1].endswith(_YEH):
        return True
    if s[:-1].endswith("ات") and len(s) > 4:
        return True                                  # حرکاتی: a plural in -ات with the indefinite
    if len(s) >= 2 and s[-2] not in "اوؤ":
        return bool(lemma) and not lemma.endswith(_YEH) and lemma != s
    return False


def _rel(r):
    return (r or "").strip()


def ezafe_ends(result):
    """THE PLACES WHERE A WORD TAKES THE EZAFE, by the parse `result` (an analyzer.Result made with syntax):
    the sorted offsets, in the parsed text, of the END of each word (a token, or a noun with its ها written
    apart) that takes it.  [] where the parse has no dependencies."""
    out = set()
    sentences = {}
    for t in result.tokens:
        sentences.setdefault(t.sentence, []).append(t)
    for toks in sentences.values():
        out.update(_sentence_ends(result.text, toks))
    return sorted(out)


def ezafe_links(result):
    """{end offset: the part of speech of the word after it that the ezafe links (its modifier's first word)}, by
    the parse `result`, for every end ezafe_ends gives."""
    out = {}
    sentences = {}
    for t in result.tokens:
        sentences.setdefault(t.sentence, []).append(t)
    for toks in sentences.values():
        links = {}
        _sentence_ends(result.text, toks, links)
        out.update(links)
    return out


def _sentence_ends(text, toks, links=None):
    # units: tokens, with ها / های written apart joined to the noun before it
    units = []                                       # [{"toks": [...], "start", "end", "plural"}]
    for t in toks:
        prev = units[-1] if units else None
        if prev and t.surface in PLURAL_APART and text[prev["end"]:t.start].strip(_ZWNJ + " ") == "" \
                and prev["toks"][-1].words and prev["toks"][-1].words[-1].upos in ("NOUN", "PROPN", "ADJ") \
                and len(prev["toks"]) == 1:
            prev["toks"].append(t)
            prev["end"] = t.end
            prev["plural"] = True
            continue
        units.append({"toks": [t], "start": t.start, "end": t.end, "plural": False})
    unit_of, word = {}, {}
    for u, unit in enumerate(units):
        for t in unit["toks"]:
            for w in t.words:
                unit_of[w.id] = u
                word[w.id] = w
    if not any(w.head or w.relation for w in word.values()):
        return set()
    n = len(units)
    # each unit: its own word (the one whose head is outside it), its upos, its dependents (unit, relation)
    own, deps, parent = [None] * n, [[] for _ in range(n)], [None] * n
    for u, unit in enumerate(units):
        ws = [w for t in unit["toks"] for w in t.words]
        outside = [w for w in ws if not w.head or unit_of.get(w.head) != u]
        if unit["plural"]:
            own[u] = ws[0]                           # مرغ های: the noun; the plural's word belongs to it
        else:
            own[u] = outside[0] if outside else (ws[0] if ws else None)
        for w in outside:
            h = unit_of.get(w.head)
            if h is not None and h != u:
                parent[u] = h
                deps[h].append((u, _rel(w.relation), w))

    def upos(u):
        return own[u].upos if own[u] is not None else None

    def can_end(u):
        """May this unit carry the ezafe at its end: a head's part of speech, and its last word its own (not a
        clitic the parser split off: پدرم)."""
        if upos(u) not in HEADS and upos(u) not in MODIFIERS:
            return False
        if units[u]["plural"]:
            return True
        last = units[u]["toks"][-1].words
        if not (bool(last) and last[-1] is own[u]):
            return False
        return not indefinite(text[units[u]["start"]:units[u]["end"]], own[u].lemma)

    def punct(u):
        return upos(u) == "PUNCT"

    def surface(u):
        return units[u]["toks"][0].surface

    def verb_like(u):
        """A word the model lemmatises as a verb (بهبود#باش), or a verb's prefix written apart (می)."""
        return own[u] is not None and ("#" in (own[u].lemma or "") or surface(u) in VERB_PREFIXES)

    def misread_verb(lo, hi):
        """A verb in the piece that the model read as a noun (طول می کشد: می; بهبود نیافت), with no verb of its
        own in it (a relative clause, ابرهای صورتی که ... می کنند, is a piece that holds a verb rightly)."""
        if any(upos(x) in ("VERB", "AUX") for x in range(lo, hi + 1)):
            return False
        return any(verb_like(x) for x in range(lo, hi + 1))

    def number(u):
        return upos(u) == "NUM" or surface(u) in NUMBER_WORDS or surface(u).isdigit()

    def counted(h):
        """A word that counts, counted (چندین جلد, چهار فوت): a number or a counter depends on it."""
        return surface(h) in UNITS and any((r == "nummod" and surface(d) != "یک") or (r in ("amod", "det") and surface(d) in COUNTERS)
                   for d, r, _w in deps[h] if d < h)

    def comparative_than(lo, hi):
        """A comparative with از in the piece (بالاتر از سطح زمین): said of the subject, not a modifier."""
        return any(upos(x) == "ADJ" and surface(x).endswith("تر") and x + 1 <= hi and surface(x + 1) == "از"
                   for x in range(lo, hi + 1))

    span = {}

    def subtree(u, seen=()):
        if u in span:
            return span[u]
        lo = hi = u
        members = {u}
        for d, _r, _w in deps[u]:
            if d in seen:
                continue
            a, b, m = subtree(d, seen + (u,))
            lo, hi = min(lo, a), max(hi, b)
            members |= m
        span[u] = (lo, hi, members)
        return span[u]

    def contiguous(u):
        lo, hi, members = subtree(u)
        return len(members) == hi - lo + 1

    def verb_after(u):
        nxt = u + 1
        if nxt >= n or own[nxt] is None:
            return False
        surface = units[nxt]["toks"][0].surface
        return (own[nxt].upos == "VERB" and surface not in COPULAS) or surface in ("می", "نمی") or \
            surface.startswith(("می" + _ZWNJ, "نمی" + _ZWNJ))

    def light_after(u):
        """Is the verb after `u` a light verb (کرد, شد, زد, می‌دهد ...), whose noun a possessor before it may be?"""
        nxt = u + 1
        if nxt >= n:
            return False
        w = units[nxt]["toks"][0].surface.replace(_ZWNJ, "")
        bare = re.sub("^(?:نمی|می|ن|ب)(?=..)", "", w)                  # بکنی, نکرد, می‌کند
        lemma = own[nxt].lemma if own[nxt] is not None else ""
        if any(p in LIGHT_STEMS for p in (lemma or "").split("#")) or w.startswith(LIGHT_STEMS) \
                or bare.startswith(LIGHT_STEMS):
            return True
        past = (lemma or "").split("#")[0]
        return bool(past) and _compound_verb(units[u]["toks"][0].surface, past + "ن")      # راه رفتن

    def copula_after(u):
        nxt = u + 1
        if nxt >= n:
            return False
        w = own[nxt]
        if w is None:
            return False
        surface = units[nxt]["toks"][0].surface
        return _rel(w.relation) == "cop" or (w.upos == "AUX" and surface in COPULAS) or surface in COPULAS

    ends = set()
    for h in range(n):
        if upos(h) not in HEADS or units[h]["toks"][-1].surface.endswith("ترین"):
            continue                                 # نزدیک‌ترین پمپ: a superlative stands before its noun
        if verb_like(h) or (h > 0 and surface(h - 1) in VERB_PREFIXES) or number(h):
            continue                                 # می تواند, a verb; صد دانشجو, a number
        if own[h] is not None and _rel(own[h].relation) in ("advcl", "advmod"):
            continue                                 # در آخر: in the end, an adverbial phrase
        if RULE_TITLES_AND_DETERMINERS and (surface(h) in DETERMINERS or (surface(h) in TITLES and h + 1 < n and
                                                                          upos(h + 1) in ("PROPN", "NOUN", "ADJ"))):
            continue                                 # پروفسور فلیتویک, همون پول: a title, a determiner
        idiom = any((surface(d), surface(h)) in IDIOMS for d, r, _w in deps[h] if r == "case")
        mods = []
        for d, r, w in deps[h]:
            if d <= h or r not in RELATIONS or upos(d) not in MODIFIERS:
                continue
            if units[d]["toks"][0].surface in NOT_MODIFIERS:
                continue
            if idiom and upos(d) == "ADJ":
                continue                             # به نظر کم‌ارزش: it seemed of little worth
            if counted(h) and upos(d) == "NOUN":
                continue                             # چندین جلد سفرنامه: several volumes of travels
            if any(rr == "case" for _x, rr, _y in deps[d]):
                continue                             # a prepositional phrase: no ezafe in front of it
            if RULE_PREPOSITION_WRITTEN_ON and surface(d).startswith(("به" + _ZWNJ, "ب" + _ZWNJ)):
                continue                             # در آینه به‌صورت خود: be + surat written as one, a phrase all the same
            mods.append(d)
        if not mods:
            continue
        mods.sort()
        prev_end = h
        for m in mods:
            if not contiguous(m):
                break
            lo, hi, _members = subtree(m)
            if lo != prev_end + 1:
                break                                # something else stands between: the chain stops
            if any(punct(x) for x in range(prev_end + 1, hi + 1)):
                break
            if upos(m) == "ADJ" and hi == m and copula_after(m) and m == mods[-1]:
                break                                # کتاب خوب است: the book is good
            if upos(m) in ("NOUN", "ADJ") and hi == m and verb_after(m) and m == mods[-1] and not (
                    RULE_POSSESSOR_BEFORE_A_VERB and _gloss_line() and own[m] is not None and _rel(own[m].relation) == "nmod:poss"
                    and not light_after(m)):
                break                                # به پلیس گزارش کرد: the noun of a light verb
            if m + 1 < n and surface(m) == surface(m + 1):
                break                                # دوان دوان: an adverb said twice
            if surface(lo) in SUFFIXES_APART:
                break                                # لعاب دار: a suffix written apart
            if RULE_NO_EZAFE_IN_A_NAME and upos(prev_end) == "PROPN" and upos(lo) == "PROPN":
                break                                # توماس کلی: a name of two words (a0.8.5, the seven points A4)
            if verb_like(m) or misread_verb(lo, hi) or comparative_than(lo, hi):
                break                                # طول می کشد: a verb in the piece; بالاتر از: a comparative
            if hi + 1 < n and surface(hi + 1) in TIME_AFTER and hi == m:
                break                                # سال بعد: the next year
            if not can_end(prev_end):
                break
            ends.add(units[prev_end]["end"])
            if links is not None:
                links[units[prev_end]["end"]] = "%s:%s" % (upos(lo), _rel(own[lo].relation) if own[lo] is not None else "")
            prev_end = hi
    return ends


def parsed_ezafe(code, text):
    """[end offsets] of the words that take the ezafe in one sentence, by the installed analyzer's parse, or []
    where it is not installed, refuses, or the language is not Persian."""
    return sorted(parsed_links(code, text))


# a0.8.7 (the sound lane, turn 3): THE PARSE READS THE TEXT BARE.  The model learnt Persian written without its short
# vowels; a book's sentence written with them (زِندِگی مَرگ اَست, دامبِلدور سَرَش را) parsed as other words and took ezafes
# no one says (zendegi-ye marg, dāmbledor-e sereš).  The marks are taken off for the parse (and the dictionary's
# guards), the ends put back where the text has them.
RULE_PARSE_BARE = True
_MARKS = "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0670"


def _bare(text):
    """(text without its short-vowel marks, [index in text of each of its characters])."""
    keep = [i for i, ch in enumerate(text) if ch not in _MARKS]
    return "".join(text[i] for i in keep), keep


def parsed_links(code, text):
    """{end offset: what the ezafe links (ezafe_links)} of one sentence by the installed analyzer's parse, the
    dictionary's guards applied; {} where it is not installed, refuses, or the language is not Persian."""
    if not takes_parse(code) or not (text or "").strip():
        return {}
    import analyzer                                              # noqa: E402
    bare, keep = _bare(text) if RULE_PARSE_BARE else (text, list(range(len(text))))
    try:
        if not analyzer.available(code, syntax=True):
            return {}
        res = analyzer.analyze(code, bare, syntax=True)
    except Exception:                                            # the ezafe is a help, never a fault
        return {}
    if not res.ok:
        return {}
    try:
        links = ezafe_links(res)
    except Exception:
        return {}
    out = {}
    for e in dictionary_guard(code, bare, sorted(links)):
        if not 0 < e <= len(keep):
            continue
        at = keep[e - 1] + 1                                     # after the word's last letter, and its marks
        while at < len(text) and text[at] in _MARKS:
            at += 1
        out[at] = links[e]
    return out


# a0.8.7 (the sound lane, turn 2): GUARDS BY THE DICTIONARY on the parse's ezafe, each from a line the yardstick's
# reader counted wrong (TODOs/a0.8.7-yardstick, 600 chunks: 45 ezafes added where none is said, with the analyzer).
# The parse reads a colloquial verb written without its ZWNJ (میخوان, میبرن) or a run-on subtitle's verb as a noun;
# the dictionary knows better.  No ezafe:
#   - ON A VERB: a word the dictionary knows only as a verb, or the verb prefix written on (fahmidam-e, mi-xān-e);
#   - BEFORE A VERB: an ezafe joins a noun to what qualifies it, and a verb never does (kār-e mi-baran,
#     sandali-ye gozāštid, harf-e na-zanid);
#   - BEFORE A FUNCTION WORD the line's table names (lib/lang/fa.lookup.json `line.no_ezafe_before`: را, رو, که, و...:
#     ādam-e ro, mardom-e ro);
#   - AFTER A CLITIC PRONOUN of the spoken language (ـتون ـشون ـمون: pesar-ešun-e, kallehā-tun-e), where the word
#     is its noun and the ending (the written ـتان ـشان ـمان too);
#   - TWICE: on a word that writes it already (ه‌ی, ۀ: darbāre-ye, never darbāreye-ye).
# Each turns a wrong ezafe into none; none adds one.  A pack built before keeps its table: this is the parse's, read
# where a pack is assembled and by the glossing (lib/glosssound.py).
RULE_DICTIONARY_GUARDS = True
_CLITICS = ("تون", "شون", "مون", "تان", "شان", "مان")
# the particles no ezafe stands before (a conjunction that opens a clause, اینکه, may: be xāter-e inke)
_NOT_AFTER = {"را", "رو", "که", "و", "یا", "هم", "نیز", "است", "هست", "بود"}
_VERB_ON = ("می", "نمی")


def dictionary_guard(code, text, ends):
    """`ends` without the ezafes the dictionary rules out (RULE_DICTIONARY_GUARDS)."""
    if not RULE_DICTIONARY_GUARDS or not ends:
        return ends
    import re                                                    # noqa: E402
    import wordgen                                               # noqa: E402
    try:
        stops = set(wordgen._line_rules(code).get("no_ezafe_before") or ())
        preps = stops | set(wordgen._line_rules(code).get("ezafe_before") or ()) | {"در"}
        words = [(m.start(), m.end(), wordgen._plain(m.group(0))) for m in re.finditer(r"[^\s.,،؛;:!?؟«»\"()\[\]]+", text)]
        by_end = {e: i for i, (_s, e, _w) in enumerate(words)}

        def verb(w):
            if "error" in (wordgen._facts_of(code, w)[1] or ""):
                return False                                     # امیدواری: a conjugation table's broken row
            if wordgen._verbish(code, w):
                return True
            for pre in _VERB_ON:                                 # میخوان, میبرن: the prefix written on, no ZWNJ
                if w.startswith(pre) and len(w) > len(pre) + 1 and not wordgen._facts_of(code, w)[0] \
                        and wordgen._verbish(code, w[len(pre):], only=False):
                    return True
            return False

        def clitic(w):
            last = w.split("\u200c")[-1]
            if "\u200c" in w and last in ("م", "ت", "ش") + _CLITICS:
                return True                                      # همه‌ش, کتاب‌مون: written apart by a ZWNJ
            if wordgen._facts_of(code, w)[0]:
                return False                                     # a word of its own (ستون, زیتون...)
            for c in _CLITICS:
                base = w[:-len(c)].rstrip("\u200c")
                if w.endswith(c) and len(base) >= 2 and wordgen._facts_of(code, base)[0]:
                    return True
            return False

        def noun_clitic(w):                                      # پایم: pā and -yam, not a verb's form
            return any(w.endswith(c) and len(w) > len(c) + 1 and "noun" in wordgen._facts_of(code, w[:-len(c)])[0]
                       for c in ("یم", "یت", "یش", "م", "ت", "ش"))

        out = []
        for e in ends:
            i = by_end.get(e)
            if i is None:
                out.append(e)
                continue
            w = words[i][2]
            n = words[i + 1][2] if i + 1 < len(words) and text[e:words[i + 1][0]].strip() == "" else None
            p = words[i - 1][2] if i > 0 and text[words[i - 1][1]:words[i][0]].strip() == "" else None
            # an infinitive is a noun (āvardan-e lavāzem), and after a preposition a word is no verb (barāye poxt-e
            # gušt: پخت the dictionary knows only as the verb's stem)
            head_verb = verb(w) and not w.endswith(("دن", "تن")) and p not in preps
            if head_verb or w.endswith(("ه\u200cی", "ه\u200cي", "\u06c0")) or clitic(w):
                continue
            # an infinitive after it is a noun too (lavāzem-e neveštan), but not a light verb's (tamiz kardan)
            if n is not None and (n in _NOT_AFTER or (verb(n) and not noun_clitic(n)
                                                       and not (n.endswith(("دن", "تن")) and not wordgen._light_form(n)))):
                continue
            out.append(e)
        return out
    except Exception:                                            # the ezafe is a help, never a fault
        return ends


def adjective_ezafe(code, text):
    """[end offsets] of the nouns before an adjective, by the dictionary alone, for the line drawn with no parse
    (wordgen.RULE_TRANSLIT_EZAFE_ADJ): a word the dictionary knows as a noun and never as a verb, then a word it knows
    ONLY as an adjective, with nothing between; the chain goes on through adjectives (xāne-ye bozorg-e qadimi).  No
    ezafe where the adjective is the last before a copula or a verb (havā sard ast: a predicate), on a function word,
    a pronoun, a number, a word that ends in the indefinite or a clitic, or one the line's rules decide already."""
    if not takes_parse(code) or not (text or "").strip():
        return []
    import re                                                    # noqa: E402
    import wordgen                                               # noqa: E402
    try:
        R = wordgen._line_rules(code)
        closed = set(R.get("no_ezafe_before") or ()) | set(R.get("ezafe_before") or ()) | \
            set(R.get("pronouns") or ()) | set(R.get("demonstratives") or ()) | COPULAS | NUMBER_WORDS | COUNTERS
        toks = [(m.start(), m.end(), wordgen._plain(m.group(0))) for m in re.finditer(r"[^\s.,،؛;:!?؟«»\"()\[\]]+", text)]

        def pos(w):
            return wordgen._facts_of(code, w)[0] or frozenset()

        def joined(i):                                           # word i and i+1 with only a space between
            return i + 1 < len(toks) and text[toks[i][1]:toks[i + 1][0]].strip() == ""

        def adj_only(i):
            return pos(toks[i][2]) == {"adj"} and toks[i][2] not in closed

        def predicate(i):
            """Adjective i the last before a copula or a light verb (havā sard ast, dar bāz šod, sard kard): said of
            the subject or one verb with it; any other verb leaves the ezafe (pesar-e kučak xandid)."""
            if not joined(i):
                return False
            n = toks[i + 1][2]
            bare = n.replace(_ZWNJ, "")
            for pre in ("نمی", "می"):
                if bare.startswith(pre):
                    bare = bare[len(pre):]
            return n in COPULAS or bare.startswith(("ماند", "مان", "گشت", "گرد", "است", "هست", "باش", "بود")) or \
                (wordgen._verbish(code, n, only=False) and wordgen._light_form(n))

        def copula_later(j):
            """A copula later in the clause (kavir mamlov az mardom ast): the adjective may be its predicate."""
            k = j
            while joined(k):
                k += 1
                n = toks[k][2]
                if n in COPULAS or n.endswith(("ست",)) and len(n) > 3 and pos(n[:-2]) & {"adj"}:
                    return True
            return False

        out = []
        for i, (_s, e, w) in enumerate(toks):
            p = pos(w)
            if not joined(i) or p != {"noun"} or w in closed or w.isdigit() or w.endswith(("ی", "ي")):
                continue                                         # a noun only (not xob, hič, yeki, bištar); no -i
            if indefinite(w) or w.endswith(("\u06c0",)) or w.endswith(("ه\u200cی", "ه\u200cای")) or wordgen._glide(w):
                continue
            if any(w.endswith(c) and len(w) > len(c) + 1 and pos(w[:-len(c)].rstrip(_ZWNJ)) for c in ("م", "ت", "ش", "مان", "تان", "شان")) \
                    and not wordgen._facts_of(code, w)[1].startswith("singular"):
                continue                                         # a clitic pronoun on it (کتابم): none
            j = i + 1
            if not adj_only(j):
                continue
            chain = [e]
            while adj_only(j) and joined(j) and j + 1 < len(toks) and adj_only(j + 1):
                chain.append(toks[j][1])
                j += 1
            if predicate(j) or copula_later(j) or not joined(j):
                chain.pop()                                      # (the last of its clause: a predicate, its copula
                                                                 # left out as speech does, havā sard; کار خوب)                                      # the last adjective is said of the subject
                if not chain:
                    continue
            out.extend(chain)
        return sorted(set(out))
    except Exception:                                            # the ezafe is a help, never a fault
        return []
