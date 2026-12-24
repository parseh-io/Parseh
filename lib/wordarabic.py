# SPDX-License-Identifier: GPL-3.0-or-later
"""THE ARABIC TRANSLITERATION LINE'S OWN RULES (a0.8.5, TODOs/PROMPT-a0.8.5-seven-line-arabic.md): what the Words
door's line under an Arabic sentence (and a variety's) does that the shared code of lib/wordgen.py does not.

Arabic is written without its short vowels, and the line used to take the dictionary's first entry and the first row
of it: لم was `lamma` ("to gather"), رصدت always `raṣadtu` (I), كم عمر أمي `kam ʿamara ummiyy`.  A read-only
investigation of 2,000 Tatoeba sentences found 60 % of 150 read lines with a wrong sound and 25 % of the sentences
with a gap.  The seven proposals, each here or in the closed tables of lib/lang/ar.lookup.json (`line`, the affix
sounds):

  1. PARTICLES: a closed list of particles and function words with their sound (`line.particles`), which wins over
     the dictionary's first entry; and a sound that contradicts the harakat the sentence writes loses (`agrees`).
  2. NAMES: the names the corpus uses with their sound (`line.names`, written by hand from the collections' frequent
     unread names), and, where the line knows the sentence's English, a gap whose letters are a capitalised English
     word's consonants read from the Arabic letters AS A GUESS (`name_guess`).
  3. The article and للـ, the tā' marbūṭa before تك تي, the -āh stems and the feminine, plural and tanwīn endings:
     rows of the affix table (lib/lang/ar.lookup.json `affix_sounds`, lib/wordsound.py `_compose`).
  4. LINKING (`link`): the tā' marbūṭa said -at before a word with the article or a name (iḍāfa), the pausal -iyy is
     -ī, the dual -ay loses to -ī where the sentence shows no dual.
  5. The article after a vowel is ELIDED (fī l-bayt, the owner's choice); a word the dictionary holds only under
     another spelling (انا, اخي, هى, إسمه) is read through it (`spelling_variants`).
  6. VERBS: every person's, voice's and mood's sound of a form is a candidate (lib/lookup.py `forms`), chosen by what
     the sentence shows (`verb_cue`: a subject pronoun, a feminine subject after the verb, a particle before, the
     English side), else the commonest (`line.common`, active, indicative), MARKED AS A GUESS; Farahidi, where it is
     installed, chooses the lemma and these cues the analysis among the lemma's (`rank_analyses`), also for a
     sentence no pack parsed (`line_choice`).
  7. VARIETIES: a variety's sentence is looked up with the variety (its own dictionary first, lib/lookup.py
     _with_variety), and a word that leaves a gap there is read as the standard language reads it (`sentence_tokens`).

A reading is a help, never a fault: every function here returns what it was given where something goes wrong."""
import os
import re
import sys
import unicodedata

import languages

# the rules, one switch each, so a fault found later can be turned off alone
RULE_AR_PARTICLES = True          # 1
RULE_AR_MARKS = True              # 1
RULE_AR_NAMES = True              # 2
RULE_AR_REPEATED = True          # a word the sentence says twice is read at both places (the lookup names it once)
RULE_AR_NAME_GUESS = True         # 2
RULE_AR_LINK_MARBUTA = True       # 4
RULE_AR_PAUSAL_NISBA = True       # 4
RULE_AR_NO_DUAL = True            # 4
RULE_AR_ELISION = True            # 5
RULE_AR_SPELLINGS = True          # 5
RULE_AR_VERBS = True              # 6
RULE_AR_LINE_ANALYZER = True      # 6
RULE_AR_VARIETY = True            # 7

HOW_PARTICLE = "particle"         # wordsound.HOW_SAID gains these two (wordgen._said_how)
HOW_NAME = "name"
HOW_COMMON = "common"
HOW_SAID = {HOW_PARTICLE: "a particle's or a function word's own sound",
            HOW_NAME: "a name",
            HOW_COMMON: "the commonest reading where the sentence does not say: a guess"}

MARKS = "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0670"
_MARKS_RE = re.compile("[\u064b-\u0652\u0670\u0640]")
_WORD_RE = re.compile("[\u0621-\u064a\u0671\u064b-\u0652\u0670\u0640]+")
_VOWELS = "aeiouāēīōū"
_FATHA, _DAMMA, _KASRA, _SUKUN, _SHADDA = "\u064e", "\u064f", "\u0650", "\u0652", "\u0651"
_TANWIN = {"\u064b": "a", "\u064c": "u", "\u064d": "i"}


def on(code):
    return languages.get_or_default(code).code == "ar"


def plain(word):
    """An Arabic word as the line's lists name it: its marks and tatweel off, ٱ a plain alif, nothing around it."""
    w = unicodedata.normalize("NFC", word or "").replace("\u0671", "\u0627")
    w = _MARKS_RE.sub("", w)
    m = re.search("[\u0621-\u064a]+", w)
    return m.group(0) if m else ""


def line_rules(code="ar"):
    """lib/lang/ar.lookup.json `line` (a variety's file says nothing of it: the language's)."""
    try:
        import lookup                                            # noqa: E402
        return lookup.rules(languages.get_or_default(code)).get("line") or {}
    except Exception:                                            # a reading is a help, never a fault
        return {}


def words_of(text):
    """[(start, end, the word as written with its marks, plain)] of the Arabic words of `text`."""
    return [(m.start(), m.end(), m.group(0), plain(m.group(0))) for m in _WORD_RE.finditer(text or "")
            if plain(m.group(0))]


def _index_at(ws, at):
    for k, (a, b, _w, _p) in enumerate(ws):
        if a <= at < b:
            return k
    return -1


# ---------------------------------------------------------------- 1. the marks the page writes

_CONS = {"ب": "b", "ت": "tṯ", "ث": "ṯts", "ج": "jgž", "ح": "ḥ", "خ": "ḫx", "د": "dḍ", "ذ": "ḏdz", "ر": "r",
         "ز": "zẓ", "س": "sṣ", "ش": "š", "ص": "ṣs", "ض": "ḍdẓ", "ط": "ṭt", "ظ": "ẓḍzd", "ع": "ʿ", "غ": "ġ",
         "ف": "fv", "ق": "qʾgk", "ك": "kg", "ل": "l", "م": "m", "ن": "n", "ه": "h", "پ": "p", "چ": "č", "ڤ": "v",
         "گ": "g"}
_ANY_V = "[aeiouāēīōū]*"


def _unit_re(ch, marks, first, last, verb=False):
    """The pattern one letter and its marks allow in a sound (permissive: only a WRITTEN vowel constrains).  A case
    vowel the line does not say -- a noun's at its end, any word's before an attached pronoun (hātif-ki for
    هاتِفِكِ) -- may be left out, never said as another vowel."""
    v = ""
    for m in marks:
        if m == _FATHA:
            v = "[aā]"
        elif m == _DAMMA:
            v = "[uūo]"
        elif m == _KASRA:
            v = "[iīe]"
        elif m == _SUKUN:
            v = "-?"
        elif m in _TANWIN:
            v = "[%s]n?" % _TANWIN[m]
    shadda = _SHADDA in marks
    if v and v != "-?":
        v = ("(?:%s|(?=-))" % v) if not last else (v if verb else "(?:%s)?" % v)
    vow = (v + ("" if v == "-?" else "-?")) if v else _ANY_V + "-?"
    if ch in "اى":
        return "(?:[aāiuʾ]?)" + ("-?" if not v else vow)
    if ch == "آ":
        return "ʾ?ā" + vow
    if ch in "ءأإؤئ":
        return "ʾ?" + vow
    if ch == "ة":
        return "(?:[aā]?[th]?)" + vow
    if ch == "و":
        return ("(?:ww|ūw|uww)" if shadda else "(?:ww|w|ū|u|o|aw)?") + (vow if v else _ANY_V + "-?")
    if ch == "ي":
        return ("(?:yy|īy|iyy|ayy)" if shadda else "(?:yy|y|ī|i|e|ay)?") + (vow if v else _ANY_V + "-?")
    cs = _CONS.get(ch)
    if not cs:
        return ".*?"
    c = "[%s]" % cs
    if ch == "ل":
        c = "(?:l|[%s])" % "".join(sorted(set("".join(_CONS.values()))))  # the article's l said as the sun letter
    return c + ("-?" + c if shadda else "(?:-?" + c + ")?") + vow


def agrees(written, sound, pos=""):
    """Does `sound` fit the harakat the sentence writes on `written`?  None where the word writes no vowel mark (nothing
    to judge), else True or False.  Only a written vowel, sukun or shadda constrains; every letter is free elsewhere."""
    w = unicodedata.normalize("NFC", written or "").replace("\u0640", "").replace("\u0671", "\u0627")
    if not any(ch in w for ch in "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652"):
        return None
    units = []
    for ch in w:
        if ch in MARKS:
            if units:
                units[-1][1].append(ch)
        elif "\u0621" <= ch <= "\u064a" or ch in _CONS:
            units.append([ch, []])
    if not units:
        return None
    pat = "".join(_unit_re(ch, ms, k == 0, k == len(units) - 1, pos == "verb") for k, (ch, ms) in enumerate(units))
    s = unicodedata.normalize("NFC", sound or "").lower().replace("'", "")
    try:
        return re.fullmatch(pat, s) is not None
    except re.error:
        return None


# ---------------------------------------------------------------- 2. names

def name_of(code, word):
    """(sound, feminine) of a name of the closed list (`line.names`; `line.names_feminine`), or ("", False).  A
    prefix written on it (و ب ل ف) is said before it: وتوم wa-tūm."""
    if not RULE_AR_NAMES:
        return "", False
    R = line_rules(code)
    names = R.get("names") or {}
    fem = set(R.get("names_feminine") or ())
    p = plain(word)
    if p in names:
        return names[p], p in fem
    pre = {"و": "wa-", "ب": "bi-", "ل": "li-", "ف": "fa-"}
    if len(p) > 3 and p[0] in pre and p[1:] in names:
        return pre[p[0]] + names[p[1:]], p[1:] in fem
    if len(p) > 4 and p.startswith("لل") and ("ل" + p[2:]) in names:
        return "li-" + names["ل" + p[2:]], ("ل" + p[2:]) in fem
    return "", False


def name_guess(code, word, english):
    """A gap whose consonants are a capitalised word's of the other side (ديما, «Dima»): wordnames.name_guess, the
    one function for Arabic and Persian. A guess: the page draws it lighter."""
    import wordnames                                             # noqa: E402
    return wordnames.name_guess(code, word, english) if RULE_AR_NAME_GUESS else ""


# ---------------------------------------------------------------- 5. spellings

def spelling_variants(p):
    """The other spellings of a plain word the dictionary may hold it under: the hamza an unvowelled text leaves off
    (انا أنا, اخي أخي, إسمه اسمه), ى and ي, ه for ة, ىء for ئ.  In order, the commonest slip first."""
    out = []

    def add(v):
        if v and v != p and v not in out:
            out.append(v)
    if p[:1] == "ا":
        add("أ" + p[1:])
        add("إ" + p[1:])
    if p[:1] in "أإ":
        add("ا" + p[1:])
    if p[:2] == "ال" and p[2:3] == "ا":
        add("الأ" + p[3:])
        add("الإ" + p[3:])
    if p.endswith("ى"):
        add(p[:-1] + "ي")
    if p.endswith("ي"):
        add(p[:-1] + "ى")
    if p.endswith("ه") and len(p) > 2:
        add(p[:-1] + "ة")
    if "ىء" in p:
        add(p.replace("ىء", "ئ"))
    if "ؤ" in p:
        add(p.replace("ؤ", "ء"))
    for a, b in (("و", "أ"), ("ف", "أ"), ("ب", "أ"), ("ل", "أ"), ("و", "إ"), ("ب", "إ")):
        if p[:2] == a + "ا" and len(p) > 3:
            add(a + b + p[2:])
    return out


# ---------------------------------------------------------------- 6. verbs: what the sentence shows

_PRON = {"أنا": ("1", "s", ""), "انا": ("1", "s", ""), "نحن": ("1", "p", ""), "أنت": ("2", "s", "m"),
         "انت": ("2", "s", "m"), "أنتم": ("2", "p", "m"), "انتم": ("2", "p", "m"), "أنتن": ("2", "p", "f"),
         "هو": ("3", "s", "m"), "هي": ("3", "s", "f"), "هى": ("3", "s", "f"), "هم": ("3", "p", "m"),
         "هن": ("3", "p", "f"), "أنتما": ("2", "d", ""), "هما": ("3", "d", "")}
_JUSSIVE_BEFORE = {"لم", "ألم", "ولم", "فلم", "لما"}
_SUBJ_BEFORE = {"أن", "ان", "لن", "كي", "لكي", "حتى", "وأن", "بأن", "ألا", "لئلا", "ولن", "فلن"}
_VERB_BEFORE = _JUSSIVE_BEFORE | _SUBJ_BEFORE | {"قد", "لقد", "سوف", "لا", "ما", "وقد", "فقد", "كان", "كانت"}
_NOUN_BEFORE = {"في", "من", "على", "إلى", "الى", "عن", "مع", "حول", "بعد", "قبل", "عند", "بين", "تحت", "فوق", "مثل",
                "كل", "بعض", "أي", "كم", "أحد", "هذا", "هذه", "ذلك", "تلك", "دون", "بدون", "لدى", "خلال", "منذ", "نحو",
                "أمام", "خلف", "ضد", "عدة", "جميع", "معظم", "غير"}
_EN_SUBJ = {"i": ("1", "s"), "we": ("1", "p"), "you": ("2", ""), "he": ("3", "s"), "she": ("3", "s"),
            "they": ("3", "p")}


def feats(note):
    """{"person", "number", "gender", "voice", "mood", "aspect"} a form row's note says ("" where it says nothing)."""
    n = " %s " % (note or "").replace(",", " ").replace(";", " ")
    out = {"person": "", "number": "", "gender": "", "voice": "", "mood": "", "aspect": ""}
    for p, v in (("first-person", "1"), ("second-person", "2"), ("third-person", "3")):
        if p in n:
            out["person"] += v
    for p, v in ((" singular ", "s"), (" dual ", "d"), (" plural ", "p")):
        if p in n:
            out["number"] += v
    for p, v in ((" masculine ", "m"), (" feminine ", "f")):
        if p in n:
            out["gender"] += v
    for p, v in ((" active ", "act"), (" passive ", "pass")):
        if p in n:
            out["voice"] += v
    for p, v in ((" indicative ", "ind"), (" subjunctive ", "sub"), (" jussive ", "jus"), (" energetic ", "ene"),
                 (" imperative ", "imp")):
        if p in n:
            out["mood"] += v + " "
    for p, v in ((" perfective ", "perf"), (" imperfective ", "impf"), (" past ", "perf"), (" non-past ", "impf")):
        if p in n and not out["aspect"]:
            out["aspect"] = v
    if " imperative " in n:
        out["aspect"] = "imp"
    return out


def context(code, text, at, english=""):
    """What the sentence shows around the word at `at`: the words before and after, the subject a pronoun says, the
    English side's subject, whether it asks."""
    ws = words_of(text)
    k = _index_at(ws, at)
    prev = ws[k - 1][3] if k > 0 else ""
    nxt = ws[k + 1][3] if 0 <= k < len(ws) - 1 else ""
    nxt_w = ws[k + 1][2] if 0 <= k < len(ws) - 1 else ""
    between = text[ws[k - 1][1]:ws[k][0]] if k > 0 else ""
    after = text[ws[k][1]:ws[k + 1][0]] if 0 <= k < len(ws) - 1 else ""
    subj, subj_before = None, False
    for j, (_a, _b, w, p) in enumerate(ws):
        if p in _PRON and abs(j - k) <= 3 and j != k:
            subj, subj_before = _PRON[p], j == k - 1
            if w.endswith("\u0650") and p in ("أنت", "انت"):
                subj = ("2", "s", "f")
            break
    en = None
    m = re.search(r"\b(I|we|We|you|You|he|He|she|She|they|They)\b", english or "")
    if m:
        en = _EN_SUBJ[m.group(1).lower()]
    return {"words": ws, "k": k, "prev": prev, "next": nxt, "next_written": nxt_w,
            "punct_before": bool(re.search(r"[^\s]", between)), "punct_after": bool(re.search(r"[^\s]", after)),
            "subject": subj, "subject_before": subj_before, "english": en, "english_text": english or "",
            "question": bool(re.search(r"[؟?]", text or "")), "first": k == 0}


def verb_cue(code, cands, ctx, word, top=False):
    """Among a word's verb candidates (each with `feats`), those the sentence's cues keep, and whether a cue decided:
    ([cands], decided, guess).  A cue that removes every candidate is not followed."""
    keep = list(cands)
    decided = False

    def narrow(pred, free=False):
        nonlocal keep, decided
        got = [c for c in keep if pred(c)]
        if top is not False and not free and not any(c.get("entry") == top for c in got):
            return False                                         # a cue chooses a form of the verb, never another verb
        if got and len(got) < len(keep):
            keep = got
            decided = True
            return True
        return False
    prev = ctx["prev"]
    p = plain(word)
    if ctx["punct_before"]:
        prev = ""
    # the mood a particle before asks for; none, the indicative (a verb in running text)
    if prev in _JUSSIVE_BEFORE:
        narrow(lambda c: "jus" in c["feats"]["mood"] or c["feats"]["aspect"] == "perf" and prev == "لما")
    elif prev in _SUBJ_BEFORE or (p[:1] == "ل" and any(c["sound"].startswith("li-") for c in keep)):
        narrow(lambda c: "sub" in c["feats"]["mood"] and "pass" not in c["feats"]["voice"]) or narrow(lambda c: "sub" in c["feats"]["mood"] or not
                                                                 c["feats"]["mood"])
    strong = decided
    # an energetic or an imperative is never the plain reading (يكن yakunna, أنظر unẓur where nothing asks for it)
    narrow(lambda c: "ene" not in c["feats"]["mood"])
    if not (ctx["first"] and re.search(r"!\s*$", ctx.get("text", "") or "")):
        narrow(lambda c: c["feats"]["aspect"] != "imp")
    if not (prev in _JUSSIVE_BEFORE or prev in _SUBJ_BEFORE):
        narrow(lambda c: not c["feats"]["mood"] or "ind" in c["feats"]["mood"] or c["feats"]["aspect"] == "perf")
    decided = False
    # the person: a subject pronoun near it, an attached -nī (never I with me), a feminine subject after it
    subj = ctx["subject"]
    if subj:
        # a subject pronoun said before it may choose another verb (أنا أكتب aktubu, never aktaba "he dictated")
        narrow(lambda c: not c["feats"]["person"] or subj[0] in c["feats"]["person"], free=ctx.get("subject_before"))
        if subj[2]:
            narrow(lambda c: not c["feats"]["gender"] or subj[2] in c["feats"]["gender"])
    if p.endswith("ني") or p.endswith("نا"):
        narrow(lambda c: "1" not in c["feats"]["person"] or not c["sound"].endswith(("tunī", "tu-nī", "nā")))
    nxt = ctx["next"]
    fem_next = bool(nxt) and not ctx["punct_after"] and (
        (nxt.startswith("ال") and nxt.endswith("ة")) or name_of(code, nxt)[1])
    if fem_next and not subj:
        narrow(lambda c: c["feats"]["person"] == "3" and "f" in c["feats"]["gender"])
    # one person, where nothing says more (يكن yakun, never yakunna "they (women)")
    if not (subj and subj[1] and "s" not in subj[1]):
        d0 = decided
        narrow(lambda c: not c["feats"]["number"] or "s" in c["feats"]["number"])
        decided = d0
    sure = strong or decided
    decided2 = False
    if not decided and ctx["english"]:
        before = len(keep)
        en = ctx["english"]
        narrow(lambda c: not c["feats"]["person"] or en[0] in c["feats"]["person"])
        decided2 = len(keep) < before
    # the voice: active, where nothing says the passive (a guess, but by far the commoner)
    before = len(keep)
    narrow(lambda c: "pass" not in c["feats"]["voice"] or "act" in c["feats"]["voice"])
    voice_cut = len(keep) < before
    if top is not False:
        keep = [c for c in keep if c.get("entry") == top] + [c for c in keep if c.get("entry") != top]
    return keep, (sure or decided2), (decided2 or voice_cut) and not sure


# ---------------------------------------------------------------- the word's choice (wordgen.word_choice)

# the guess mark's reasons (wordgen.mark_guess)
GUESS_FORM = "nothing in the sentence says which person or form of the verb"
GUESS_NAME = __import__("wordnames").GUESS_NAME

RULE_AR_ANALYZER_SNAP = True    # Farahidi chooses among the dictionary's sounds; its own vowels only for a gap
# a0.8.7 (eval-a's ar-en read, قلت "qilta"): where Farahidi chose the lemma only, the sentence's cue among the
# dictionary's sounds says the form (person, voice, mood), never the order of the analyzer's analyses
RULE_AR_LEMMA_ONLY = True
# a0.8.7 (diag-b's S-ar-text-vowels): the analyzer's sound, snapped to the dictionary's, never one the page's own
# vowels, shadda or tanwin contradict (هُدّد huddida): the nearest the marks allow
RULE_AR_TEXT_VOWELS = True


def _dist(a, b):
    a, b = a.replace("-", ""), b.replace("-", "")
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def nearest(sound, cands):
    """The dictionary candidate nearest the analyzer's sound (its vowels written by a program: aḥḍur for aḥḍara,
    la-li-nawm for li-n-nawm), or None where none is near enough to be the same word."""
    best = None
    for c in cands:
        d = _dist(sound, c["sound"])
        if best is None or d < best[0]:
            best = (d, c)
    if best and best[0] <= max(2, len(sound) // 3):
        return best[1]
    return None


def decide(code, text, i, w, cands, english=None):
    """Arabic's part of the choice among one word's sounds (wordgen.word_choice): the candidates (every person's sound
    of a form added, -iyy said -ī, the dual -ay dropped where -ī is there, the sounds the page's marks contradict
    dropped), and what decides among them:
      {"cands", "sure": (sound, how, pos) or None -- a particle, a name, the only sound the marks allow --,
       "cue": (sound, how, pos) or None -- what the sentence shows of a verb, or the commonest reading --,
       "guess": whether the cue's sound is a guess (a verb form chosen with nothing deciding)}."""
    import wordsound                                             # noqa: E402
    import lookup                                                # noqa: E402
    L = languages.get_or_default(code)
    word = w.get("word") or ""
    bare = lookup._bare(word, L)
    at = i + max(0, word.find(bare)) if bare else i
    p = plain(bare)
    out = {"cands": cands, "sure": None, "cue": None, "guess": False}
    try:
        hits = {h.get("entry"): h for h in w.get("hits") or ()}
        cs = []
        for c in cands:
            h = hits.get(c.get("entry")) if c.get("own") else None
            forms = (h or {}).get("forms") or []
            first = forms[0] if forms else None
            c = dict(c, feats=feats(first[1] if first and first[0] == c["sound"] else ""))
            # a verb's headword is its he-did form (أكتب aktaba "he dictated", never "I write" with أنا before it)
            if RULE_AR_VERBS and (c.get("pos") or "") == "verb" and not any(c["feats"].values()) \
                    and plain(c.get("headword") or "") == p:
                c["feats"] = feats("third-person masculine singular past active")
            cs.append(c)
            if RULE_AR_VERBS and h and forms and c["sound"] in {f[0] for f in forms}:
                for snd, note in forms:
                    if snd != c["sound"]:
                        cs.append(dict(c, sound=snd, feats=feats(note)))
        # the entries the lookup's four left out whose headword IS the word (عمر: four verbs, then the noun ʿumr)
        if RULE_AR_VERBS and len(hits) >= lookup.MAX_HITS and w.get("kind") != "affix":
            c0 = lookup._conn(L.code)
            for h in lookup.heads_beyond(c0, p, set(hits)) if c0 is not None else ():
                snd = h.get("head_sound") or h.get("translit") or ""
                if snd and not any(L.has_script(ch) for ch in snd) and " " not in snd:
                    cs.append({"sound": snd, "entry": h.get("entry"), "pos": h.get("pos") or "",
                               "meaning": h.get("senses") or "", "headword": h.get("headword") or "", "own": True,
                               "feats": feats("")})
        # 4: the pausal -iyy -uww of the dictionary's citation sounds is the long vowel (ummiyy > ummī)
        if RULE_AR_PAUSAL_NISBA:
            for c in cs:
                if c["sound"].endswith(("iyy", "uww")) and (c.get("pos") or "") != "verb":
                    c["sound"] = c["sound"][:-3] + ("ī" if c["sound"].endswith("iyy") else "ū")
        # 4: -ī, the pronoun, over the dual's construct -ay (صديقي ṣadīq-ī, never ṣadīqay) where the sentence shows no
        # dual (the page writes no يْ, the English no two)
        if RULE_AR_NO_DUAL and p.endswith("ي") and any(c["sound"].endswith("ī") for c in cs) \
                and "\u064e\u064a" not in word and not re.search(r"\b(two|both)\b", english or "", re.I):
            cs = [c for c in cs if not (c["sound"].endswith("ay") and (
                "d" in c["feats"]["number"] or not c.get("own") or (c.get("pos") or "") == "noun"))] or cs
        # 1: the marks the page writes: a sound they contradict loses (هاتِفِكِ -ki, تنسَ tansa)
        if RULE_AR_MARKS:
            ok = [c for c in cs if agrees(word, c["sound"], c.get("pos") or "") is not False]
            if ok and len(ok) < len(cs):
                cs = ok
        # -tu-nī "I … me" is never said: the -t is "you" (أخبرتني aḫbartanī)
        if RULE_AR_VERBS and p.endswith("تني"):
            for c in cs:
                if c["sound"].endswith(("tunī", "tu-nī")):
                    c["sound"] = c["sound"][:-4 - c["sound"].endswith("tu-nī")] + "tanī"
        seen, uniq = set(), []
        for c in cs:
            k = (c["sound"], c.get("entry"))
            if k not in seen:
                seen.add(k)
                uniq.append(c)
        cs = uniq
        out["cands"] = cs
        R = line_rules(code)
        ctx = context(code, text, at, english)
        ctx["text"] = text
        # the commonest reading of the list is a candidate even where the lookup's four entries left it out (عمر:
        # four verbs, and the noun ʿumr fifth)
        com = (R.get("common") or {}).get(p)
        if com and cs and com not in {c["sound"] for c in cs} and agrees(word, com) is not False:
            cs.append({"sound": com, "entry": None, "pos": "verb" if com[-1:] in "ua" and com[:1] in "ytna" else
                       "noun", "meaning": "", "headword": p, "own": True, "feats": feats("")})
        # 1: a particle or a function word of the closed list; a list item that is the word with a prefix
        pin = _particle(code, p, ctx, R)
        if pin and agrees(word, pin) is not False:
            if pin not in {c["sound"] for c in cs}:
                cs.append({"sound": pin, "entry": None, "pos": "particle", "meaning": "", "headword": p, "own": True,
                           "feats": feats("")})
            out["sure"] = (pin, HOW_PARTICLE, "particle")
            return out
        # 2: a name of the closed list
        nm, _fem = name_of(code, p)
        if nm and agrees(word, nm) is not False:
            if nm not in {c["sound"] for c in cs}:
                cs.append({"sound": nm, "entry": None, "pos": "name", "meaning": "", "headword": p, "own": True,
                           "feats": feats("")})
            out["sure"] = (nm, HOW_NAME, "name")
            return out
        sounds = list(dict.fromkeys(c["sound"] for c in cs))
        if len(sounds) <= 1:
            return out
        if RULE_AR_MARKS and agrees(word, sounds[0]) is not None and len(
                {c["sound"] for c in cs if agrees(word, c["sound"], c.get("pos") or "")}) == 1:
            snd = next(c for c in cs if agrees(word, c["sound"], c.get("pos") or ""))
            out["sure"] = (snd["sound"], wordsound.HOW_SENTENCE, snd.get("pos") or "")
            return out
        if not RULE_AR_VERBS:
            return out
        # 6: a noun or a verb, by the word before: a preposition or a quantifier asks for a noun, a particle a verb
        group = [c for c in cs if c.get("own")] or cs
        nouns = [c for c in group if (c.get("pos") or "") in ("noun", "adj", "name")]
        verbs = [c for c in group if (c.get("pos") or "") == "verb"]
        prev = ctx["prev"]
        if nouns and verbs and not ctx["punct_before"]:
            if prev in _NOUN_BEFORE:
                group = nouns
            elif prev in _VERB_BEFORE or p[:1] == "س" and any(
                    c["sound"].startswith("sa-") for c in verbs):
                group = verbs
            if group is nouns or group is verbs:
                if len({c["sound"] for c in group}) == 1:
                    out["cue"] = (group[0]["sound"], wordsound.HOW_SENTENCE, group[0].get("pos") or "")
                    return out
        verbs = [c for c in group if (c.get("pos") or "") == "verb"]
        common = (R.get("common") or {}).get(p)
        if verbs and len(verbs) == len(group) and len({c["sound"] for c in verbs}) > 1:
            if common:
                verbs = [c for c in verbs if c["sound"] == common] + [c for c in verbs if c["sound"] != common]
            keep, decided, weak = verb_cue(code, verbs, ctx, word, top=verbs[0].get("entry"))
            ks = list(dict.fromkeys(c["sound"] for c in keep))
            if common and common in ks:
                ks = [common] + [x for x in ks if x != common]
            if decided and len(ks) == 1:
                out["cue"] = (ks[0], wordsound.HOW_SENTENCE, "verb")
                out["guess"] = weak
                return out
            if ks:
                out["cue"] = (ks[0], HOW_COMMON if (common == ks[0] or decided or len(ks) < len(
                    {c["sound"] for c in verbs})) else wordsound.HOW_FIRST, "verb")
                out["guess"] = True
                return out
        if common and common in sounds:
            c = next(c for c in cs if c["sound"] == common)
            out["cue"] = (common, HOW_COMMON, c.get("pos") or "")
            out["guess"] = (c.get("pos") or "") == "verb" or any((x.get("pos") or "") == "verb" for x in cs)
            return out
        out["guess"] = any((c.get("pos") or "") == "verb" for c in group) and len(
            {c["sound"] for c in group}) > 1
    except Exception:                                            # a reading is a help, never a fault
        out = {"cands": cands, "sure": None, "cue": None, "guess": False}
    return out


def _particle(code, p, ctx, R):
    """The sound of a particle or function word of the closed list (`line.particles`), its rules for من and أن (man
    opening a question; anna before a noun, a name or a pronoun), or ""."""
    if not RULE_AR_PARTICLES:
        return ""
    parts = R.get("particles") or {}
    nxt = ctx["next"]
    if p in ("من", "ومن", "فمن") and ctx["question"] and (ctx["first"] or ctx["prev"] in ("و", "ف")) \
            and nxt and nxt not in ("أين", "اين", "هنا", "هناك", "فضلك", "فضلكم", "قبل", "بعد", "أجل", "الذي") \
            and not nxt.startswith("ال"):
        return {"من": "man", "ومن": "wa-man", "فمن": "fa-man"}[p]
    if p in ("من", "ومن", "فمن"):
        return {"من": "min", "ومن": "wa-min", "فمن": "fa-min"}[p]    # never manna, mann: "from" where not "who"
    if p in (R.get("names") or {}) and p in parts and ctx.get("english_text") and __import__("wordnames").matches(
            code, p, ctx["english_text"]):
        return ""                                                # أليس, Alice: the English names her
    if p == "ألا":
        return "alā" if ctx["first"] else "allā"                 # an opening ألا asks or urges; after a word, an + lā
    if p in ("أن", "ان", "بأن", "وأن", "لأن", "لان", "كأن", "إن"):
        pre = {"بأن": "bi-", "وأن": "wa-", "لأن": "li-", "لان": "li-", "كأن": "ka-"}.get(p, "")
        anna = bool(nxt) and not ctx["punct_after"] and (
            nxt.startswith("ال") or name_of(code, nxt)[0] or nxt in _PRON or nxt in (
                "هذا", "هذه", "ذلك", "تلك", "هناك", "هنا", "كل", "بعض", "الله"))
        if p in ("لأن", "لان", "كأن"):
            return pre + "anna"
        if p == "إن":
            return "inna" if anna else "in"
        return pre + ("anna" if anna else "an")
    return parts.get(p, "")


# ---------------------------------------------------------------- the line: tokens, gaps, linking

def sentence_tokens(code, text, readings=None, choice=None, studied=None, parse=None, english=None, other=None):
    """wordgen.sentence_tokens for Arabic and its varieties: the dictionary's words through wordgen.word_choice, then
    the gaps (a variety's word read by the standard dictionary, another spelling, a name), then the linking."""
    import lookup                                                # noqa: E402
    import wordgen                                               # noqa: E402
    L = languages.get_or_default(code)
    out = _dictionary_tokens(code, text, readings, choice, studied, parse, english,
                             variety=L.variety if (RULE_AR_VARIETY and L.variety) else None)
    if not out and not (RULE_AR_VARIETY and L.variety):
        return out
    if RULE_AR_VARIETY and L.variety:
        # 7: a word the variety's reading leaves a gap is read as the standard language reads it
        std = _dictionary_tokens(code, text, readings, choice, studied, parse, english, variety=None)
        by = {(t[0], t[1]): t for t in std}
        out = [by.get((t[0], t[1]), t) if not t[3] and by.get((t[0], t[1]), (0, 0, "", ""))[3] else t
               for t in out] if out else std
    fixed = []
    for t in out:
        word = text[t[0]:t[1]]
        m = _TATWEEL_ART.match(word)
        if m:
            # the article written with a tatweel before a figure (الـ 24 ساعة): al-, never a word of its own
            fixed.append((t[0], t[1], "", {"و": "wa-", "ف": "fa-", "ب": "bi-", "ك": "ka-", "ل": "li-"}.get(
                m.group(1) or "", "") + ("l-" if m.group(1) == "ل" else "al-")))
            continue
        if t[3]:
            fixed.append(t)
            continue
        snd, info = gap_sound(code, word, english, other)
        if snd:
            info = dict(info or {}, at=t[0] + max(0, word.find(lookup._bare(word, L))), len=len(lookup._bare(word, L)))
            fixed.append((t[0], t[1], "", snd, info))
        else:
            fixed.append(t)
    return link(code, text, fixed)


_LETTER = re.compile("[\u0621-\u064a\u0671-\u06d3\u064b-\u0652\u0670\u0640]")
def _whole(text, word, at):
    """Where `word` stands as a whole word from `at` (ال is not the end of خلال); else where it stands at all."""
    k = text.find(word, at)
    first = k
    while k >= 0:
        e = k + len(word)
        if (k == 0 or not _LETTER.match(text[k - 1])) and (e >= len(text) or not _LETTER.match(text[e])):
            return k
        k = text.find(word, k + 1)
    return first


_TATWEEL_ART = re.compile("^([وفبكل]?)ال\u0640*$")     # الـ 24, and ال 24 written apart


def _dictionary_tokens(code, text, readings, choice, studied, parse, english, variety=None):
    import lookup                                                # noqa: E402
    import wordgen                                               # noqa: E402
    L = languages.get_or_default(code)
    if not lookup.available(L.code):
        return []
    res = (lookup.look_up(L.code, text, variety=variety) if variety else lookup.look_up(L.code, text)) or {}
    out, at = [], 0
    ws = list(res.get("words") or ())
    places = []
    for w in ws:
        word = w.get("word") or ""
        i = _whole(text, word, at) if word else -1
        if i < 0:
            continue
        at = i + len(word)
        places.append((i, w))
    if RULE_AR_REPEATED:
        # the lookup names a word once: a word the sentence says again (سيحدث خلال … سيحدث خلال) is read at each place
        taken = [(i, i + len(w["word"])) for i, w in places]
        for w in ws:
            word = w.get("word") or ""
            k = text.find(word) if word else -1
            while k >= 0:
                e = k + len(word)
                whole = (k == 0 or not _LETTER.match(text[k - 1])) and (e >= len(text) or not _LETTER.match(text[e]))
                if whole and not any(a < e and k < b for a, b in taken):
                    places.append((k, w))
                    taken.append((k, e))
                k = text.find(word, e)
        places.sort(key=lambda x: x[0])
    for i, w in places:
        sound, info = wordgen.word_choice(code, text, i, w, readings, choice, studied, parse, english=english)
        if variety and RULE_AR_VARIETY_MARBUTA_H:
            got = _marbuta_h(code, w.get("word") or "", sound, variety)
            if got:
                sound, info = got[0], dict(info or {}, how="", said=got[1], alts=[])
        e = i + len(w["word"])
        out.append((i, e, "", sound, info) if info else (i, e, "", sound))
    return out


# a0.8.7 (the sound lane, turn 2): A VARIETY WRITES ة AS ه.  Egyptian, Levantine and Gulf texts end a noun or an
# adjective in ه where the standard writes ة (حاجه ḥāga, حلوه ḥilwa), and the lookup peeled the ه as the pronoun -hu
# (ḥājj-hu "his pilgrim").  Where the word's ة spelling is a word of the VARIETY'S OWN dictionary, that is the reading:
# the variety's own spelling of its own word, measured on Tatoeba's Egyptian sentences (TODOs IMPLEMENTED-a0.8.7-sound).
# Never in standard Arabic, where بيته is bayt-uhu.
RULE_AR_VARIETY_MARBUTA_H = True
_MARBUTA = {}


def _marbuta_h(code, word, sound, variety):
    """(the ة spelling's sound, why) or None."""
    import lookup                                                # noqa: E402
    p = word
    if not p.endswith("ه") or len(p) < 3 or not sound or not sound.rstrip(".,!?").endswith("hu"):
        return None
    k = (lookup.DICT_DIR, code, variety, p)
    if k not in _MARBUTA:
        got = None
        try:
            v = p[:-1] + "ة"
            con = lookup._conn(code) if languages.get_or_default(code).variety else None
            row = con.execute("SELECT translit FROM entry WHERE headword = ? AND translit != '' AND pos IN "
                              "('noun', 'adj') LIMIT 1", (v,)).fetchone() if con is not None else None
            if row and row[0]:
                got = (row[0], "read as %s, the variety's spelling of its own word" % v)
        except Exception:                                        # a reading is a help, never a fault
            got = None
        if len(_MARBUTA) > 20000:
            _MARBUTA.clear()
        _MARBUTA[k] = got
    return _MARBUTA[k]


_GAPS = {}


def gap_sound(code, word, english=None, other=None):
    """(sound, popover facts) of a word the line leaves a gap: a name of the list, the word under another spelling
    (5), a name the English side writes (a guess), or ("", None)."""
    p = plain(word)
    if not p:
        return "", None
    nm, _f = name_of(code, p)
    if nm:
        return nm, {"how": HOW_NAME, "said": HOW_SAID[HOW_NAME], "alts": [], "pos": "name"}
    # the table of affix sounds through ANY entry of the stem: the lookup kept four (عمر: four verbs, and بعمر is
    # bi- + the noun ʿumr the cut left out)
    try:
        import wordsound                                         # noqa: E402
        ways = wordsound.affix_ways(code, word, None)
    except Exception:                                            # a reading is a help, never a fault
        ways = {}
    if ways:
        R = line_rules(code)
        sounds = list(ways)
        common = {v for v in (R.get("common") or {}).values()}
        pick = next((x for x in sounds if any(x.endswith(c) for c in common)), sounds[0])
        alts = [{"sound": x, "pos": "", "meaning": ""} for x in sounds if x != pick]
        return pick, {"how": wordsound.HOW_FIRST if alts else "", "said": wordsound.HOW_SAID.get(
            wordsound.HOW_FIRST, "") if alts else "", "alts": alts, "pos": ""}
    if RULE_AR_SPELLINGS:
        import lookup                                            # noqa: E402
        k = (lookup.DICT_DIR, code, p)
        if k not in _GAPS:
            got = ("", None)
            for v in spelling_variants(p):
                toks = _dictionary_tokens(code, v, None, None, None, None, None,
                                          variety=languages.get_or_default(code).variety
                                          if RULE_AR_VARIETY else None)
                if len(toks) == 1 and toks[0][3]:
                    info = dict(toks[0][4]) if len(toks[0]) > 4 and toks[0][4] else {}
                    info.update(said=("read as %s, its usual spelling" % v) + (
                        "; " + info["said"] if info.get("said") else ""))
                    info.setdefault("alts", [])
                    info.setdefault("how", "")
                    got = (toks[0][3], info)
                    break
            if len(_GAPS) > 20000:
                _GAPS.clear()
            _GAPS[k] = got
        if _GAPS[k][0]:
            return _GAPS[k][0], dict(_GAPS[k][1])
    g = name_guess(code, word, " | ".join(x for x in (other, english) if x))
    if g:
        return g, {"how": HOW_NAME, "said": GUESS_NAME, "alts": [], "pos": "name", "guess": GUESS_NAME}
    return "", None


_ART = re.compile(r"^(?:al-|a[^\W\d_aeiouāīū]-)")


def _article_sound(s):
    return bool(_ART.match(s or "")) or (s or "").startswith("all")


def link(code, text, toks):
    """4 and 5 over the line's words, in order: the tā' marbūṭa said -at before a word with the article or a name
    (minṭaqat al-qabāʾil, sayyārat fāḍil), and the article's a elided after a vowel (fī l-bayt, ilā š-šams)."""
    try:
        R = line_rules(code)
        times = set(R.get("no_construct_before") or ())
        out = [list(t) for t in toks]
        for k, t in enumerate(out):
            if not t[3]:
                continue
            nxt = out[k + 1] if k + 1 < len(out) else None
            word = plain(text[t[0]:t[1]])
            gap = text[t[1]:nxt[0]] if nxt else ""
            if re.search("[^\u0621-\u064a\u064b-\u0652\u0670\u0640]$", text[t[0]:t[1]]):
                gap = "."                                        # the word's own stop or question mark: no link
            if RULE_AR_LINK_MARBUTA and nxt and nxt[3] and word.endswith("ة") and not word.startswith(("ال", "وال",
                    "بال", "فال", "كال", "لل")) and not gap.strip() and t[3].endswith("a") \
                    and plain(text[nxt[0]:nxt[1]]) not in times:
                nw = plain(text[nxt[0]:nxt[1]])
                ni = nxt[4] if len(nxt) > 4 and nxt[4] else {}
                adj = ni.get("pos") == "adj"                     # chosen as one: never by its other readings alone
                if adj:
                    pass                                         # an adjective after its noun: ساعة القادمة sāʿa
                elif (_article_sound(nxt[3]) and nw.startswith("ال")) or name_of(code, nw)[0] or (
                        len(nxt) > 4 and nxt[4] and nxt[4].get("pos") == "name"):
                    t[3] = t[3] + "t"
            prev = out[k - 1] if k > 0 else None
            if RULE_AR_ELISION and prev and prev[3] and not text[prev[1]:t[0]].strip() \
                    and not re.search("[^\u0621-\u064a\u064b-\u0652\u0670]$", text[prev[0]:prev[1]]) \
                    and prev[3][-1:] in _VOWELS and plain(text[t[0]:t[1]]).startswith("ال") \
                    and t[3][:1] == "a" and (_article_sound(t[3])):
                t[3] = t[3][1:]
        return [tuple(t) for t in out]
    except Exception:                                            # a reading is a help, never a fault
        return toks


# ---------------------------------------------------------------- 6. Farahidi

def rank_analyses(text, tok, cands):
    """Farahidi's candidates of the lemma its sentence chose (wordsound.analyzer_choices), the one the sentence's cues
    agree with first (verb_cue, through the candidates' features): the lemma is the analyzer's choice, the person,
    voice and mood are not (lib/analyzer_farahidi.py)."""
    if not (RULE_AR_VERBS and cands and len(cands) > 1):
        return cands
    try:
        rows = []
        for c in cands:
            f = c.feats or {}
            note = " ".join(x for x in (
                {"1": "first-person", "2": "second-person", "3": "third-person"}.get(f.get("Person", ""), ""),
                {"Sing": "singular", "Dual": "dual", "Plur": "plural"}.get(f.get("Number", ""), ""),
                {"Masc": "masculine", "Fem": "feminine"}.get(f.get("Gender", ""), ""),
                {"Act": "active", "Pass": "passive"}.get(f.get("Voice", ""), ""),
                {"Past": "past", "Pres": "non-past", "Imp": "imperative"}.get(f.get("Tense", ""), ""),
                " ".join({"Ind": "indicative", "Sub": "subjunctive", "Jus": "jussive"}.get(m, "")
                         for m in (f.get("Mood") or "").split(",")) if (c.upos or "") == "VERB" else "") if x)
            rows.append({"sound": c.vocalized or "", "pos": "verb" if (c.upos or "") == "VERB" else "",
                         "feats": feats(note), "_c": c})
        verbs = [r for r in rows if r["pos"] == "verb"]
        if len(verbs) < 2:
            return cands
        ctx = context("ar", text, tok.start)
        ctx["text"] = text
        keep, _decided, _weak = verb_cue("ar", verbs, ctx, tok.surface or text[tok.start:tok.end])
        first = [r["_c"] for r in keep]
        return first + [c for c in cands if c not in first]
    except Exception:                                            # a reading is a help, never a fault
        return cands


_CHOICES = {}


def line_choice(code, src):
    """{start: {"sound", "how", "pos", "alts", "full"}} of `src` by THIS computer's Farahidi, where it is installed and
    the pack holds no choice of the sentence (a sentence of your own, one added from a book, a line drawn outside a
    pack), or None.  What it chose is kept for the session (and the pack's own `choice` keeps it for the pack)."""
    if not (RULE_AR_LINE_ANALYZER and on(code) and src):
        return None
    k = (code, src)
    if k in _CHOICES:
        return _CHOICES[k]
    got = None
    try:
        ga = sys.modules.get("getanalysis")
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        folder = getattr(ga, "FOLDER", None) or os.path.join(here, "analysis")
        if "analyzer" in sys.modules or (os.path.isdir(folder) and os.listdir(folder)):
            import analyzer                                      # noqa: E402
            import wordsound                                     # noqa: E402
            key = languages.get_or_default(code).key
            if analyzer.available(key):
                res = analyzer.analyze(key, src)
                if res.ok:
                    got = {a: dict(c, alts=c.get("alts") or []) for (a, _b), c in
                           wordsound.analyzer_choices(key, src, res).items()}
    except Exception:                                            # a reading is a help, never a fault
        got = None
    if len(_CHOICES) > 2000:
        _CHOICES.clear()
    _CHOICES[k] = got
    return got
