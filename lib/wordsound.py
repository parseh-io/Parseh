#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SOUND OF A WORD THE DICTIONARY LEAVES UNREAD, for the Words door's transliteration line (a0.8.3).

The line under a Persian or Arabic sentence prints each word's own sound, from the dictionary (lib/wordgen.py
sentence_tokens), and a gap -- `…` -- for a word whose own sound the dictionary does not hold: a word it reached
by taking an affix off (نکرد, found as کرد), a form it lists with no romanisation of its own (هستند under بودن),
a word it does not hold at all.  The evaluation of a0.8.3 counted a gap in 61 % of the Persian lines and 52 % of
the Arabic ones.  Two things read more of them here, and the rule of the line does not change: A WORD'S SOUND
IS ITS OWN OR NOTHING.  A wrong sound is worse than a gap.

THE CLOSED TABLE OF AFFIX SOUNDS (`affix_sound`).  `affix_sounds` in lib/lang/<code>.lookup.json: the
affixes the language writes on a word (Persian ـش, ـند, نـ, می‌; Arabic و, ل, ـها) with the sound each
adds.  A word is taken apart by the table alone, at most three affixes and one prefix, the shallowest way
that reaches a form whose own sound the dictionary holds (a headword, or a form row with its own
romanisation: the present stem ده, `dah`); the sound is that form's with the affixes' sounds put back
(می‌دهد mi-dahad, نکرد nakard, بيتها bayt-hā).  Where two ways, or two entries, give two sounds, the word stays
a gap.  It needs no analyzer and runs where the line is made, so it mends every install and every pack.

THE ANALYZER'S READING (`analyzer_readings`).  Where the language's analyzer is installed (Settings ->
Linguistic analysis), the practice pack's builder asks it for the words of a sentence that are still unread,
and the pack keeps what it read (lib/wordpack.py, the table `reading`).  Only Arabic is read this way: Farahidi
gives each word its vowelled stem and its clitics, and a vowelled Arabic word says its sound letter by letter
(`vowelled_ar`).  For Persian UDPipe gives a lemma, features and no vowels, so its sound would be composed from
the dictionary's stems and the affixes' sounds -- what the table does already, word by word; counted on the
Persian pack it read almost nothing the table leaves (docs/words.md, "The transliteration line").

A reading is taken only when it is the sound of that very form, and by default only when the analyzer chose
the word BY THE SENTENCE (CONTEXTUAL) and every candidate left for it sounds the same
(`READING_FIRST_CANDIDATE` relaxes it to the first candidate).  The line keeps the dictionary's conventions:
Arabic without case endings (the pausal form: the stem as Farahidi gives it, without its case vowel), Persian
without the ezafe (the line adds it after the word's sound where it is sure: lib/wordezafe.py, a0.8.4), the letters
of lib/translit.py.
"""
import re
import unicodedata

import languages

# The analyzer's reading is taken from the first candidate of the lemma the analyzer chose, even where the
# sentence did not choose it or the candidates sound differently.  Off: only a word chosen by the sentence whose
# candidates all sound the same is read (a0.8.3's brief, §3.3).
READING_FIRST_CANDIDATE = False
MAX_AFFIXES = 3


# ---------------------------------------------------------------- the closed table of affix sounds

def _table(L):
    import lookup                                                # noqa: E402
    return lookup.rules(L).get("affix_sounds") or []


def has_table(code):
    return bool(_table(languages.get_or_default(code)))


_VOWELS = "aeiouāēīōūâôê"


def _ends_in_vowel(s):
    return bool(s) and s[-1] in _VOWELS


def _own_sounds(c, form, pos, L, entries=None, not_pos=()):
    """The sounds the dictionary gives THIS spelling as its own: a headword's sound, a form row's own
    romanisation.  An entry that lists the spelling with no sound of its own adds nothing either way.
    `entries`, where given, are the only entries that may answer."""
    import lookup                                                # noqa: E402
    out = set()
    f = lookup._fold(form, L)
    for h in lookup._hits_for(c, form):
        if pos and (h.get("pos") or "") not in pos:
            continue
        if not_pos and (h.get("pos") or "") in not_pos:
            continue
        if entries is not None and h.get("entry") not in entries:
            continue
        if lookup._fold(h.get("headword") or "", L) == f:
            s = h.get("head_sound") or ""
            if not s and not h.get("of_form"):
                s = h.get("translit") or ""
        else:
            s = h.get("of_form") or ""
        if s and not any(L.has_script(ch) for ch in s) and " " not in s.strip() and "/" not in s:
            out.add(s.strip())
    return out


def _compose(stem_sound, stem_written, path):
    """The stem's sound with the affixes' put back, innermost first; "" where a rule has no sound for the
    place it stands, None (an enclitic after a vowel whose sound changes there: that way does not say the word)."""
    s = stem_sound
    for r in [r for r in path if r.get("suffix")][::-1]:
        drop = r.get("drop") or ""
        if drop:
            if not s.endswith(drop):
                return None
            s = s[:-len(drop)]
        snd = r.get("after_vowel") if _ends_in_vowel(s) else r.get("sound")
        if snd is None:
            return None
        s += snd
    pres = [r for r in path if r.get("prefix")]
    for r in pres[::-1]:
        snd = r.get("before_vowel") if s[:1] in _VOWELS else r.get("sound")
        if snd is None:
            return None
        if snd.endswith("-"):
            # Arabic: wa- + al-bayt is wa-l-bayt, bi- + aš-šams bi-š-šams; a stem written with a bare alif
            # begins with a vowel nobody says after a prefix (wa- + iltaḥaqa is wa-ltaḥaqa)
            if re.match(r"a[^\W\d_]{1,2}-", s):
                s = s[1:]
            elif stem_written[:1] == "ا" and s[:1] in "aiu":
                s = s[1:]
        s = snd + s
    return s


def affix_sound(code, word, entries=None):
    """The sound of `word` by the closed table of affix sounds, or "" (module docstring).

    `entries`: the dictionary entries the lookup found the word under (its hits' `entry`), where it found any.
    The table then answers only through one of them: پست, a word of its own that the dictionary gives no
    sound, is not پس "pas" with -at put back, and لیموترش is not read through an entry the lookup did not
    choose.  None for a word the dictionary does not hold at all."""
    L = languages.get_or_default(code)
    table = _table(L)
    if not table:
        return ""
    import lookup                                                # noqa: E402
    c = lookup._conn(L.code)
    if c is None:
        return ""
    # a prefix or an ending written apart (نمی بینی, بخش هایی) is the same word
    w = lookup._trim(lookup._bare(word or "", L)).replace(" ", "\u200c")
    if not w:
        return ""
    seen = {w}
    frontier = [(w, [], False)]
    for _depth in range(MAX_AFFIXES):
        nxt, sounds = [], set()
        for form, path, prefixed in frontier:
            for r in table:
                suf, pre = r.get("suffix") or "", r.get("prefix") or ""
                if suf and form.endswith(suf) and len(form) > len(suf):
                    stem = lookup._trim(form[:-len(suf)] + (r.get("add") or ""))
                elif pre and not prefixed and form.startswith(pre) and len(form) > len(pre):
                    stem = lookup._trim(form[len(pre):])
                else:
                    continue
                if len(stem) < int(r.get("min_stem_length") or 2) or stem in seen:
                    continue
                if r.get("after") and not stem.endswith(tuple(r["after"])):
                    continue                                     # the ezafe's glide ی after ا and و only
                if r.get("not_after") and stem.endswith(tuple(r["not_after"])):
                    continue                                     # no present ending on an infinitive (هستن + د)
                took = path + [r]
                pos = None                                       # the parts of speech every rule taken allows
                for x in took:
                    if x.get("pos"):
                        pos = set(x["pos"]) if pos is None else pos & set(x["pos"])
                not_pos = {p for x in took for p in (x.get("not_pos") or ())}
                own = _own_sounds(c, stem, pos, L, entries, not_pos) if pos is None or pos else set()
                for s in own:
                    got = _compose(s, stem, took)
                    if got is not None:
                        sounds.add(got)
                nxt.append((stem, took, prefixed or bool(pre)))
        for stem, _p, _x in nxt:
            seen.add(stem)
        if sounds:
            # the shallowest way that reaches a sound decides; two sounds there leave the word a gap
            return sounds.pop() if len(sounds) == 1 else ""
        frontier = nxt
        if not frontier:
            break
    return ""


# ---------------------------------------------------------------- vowelled Arabic

_AR_CONS = {"ب": "b", "ت": "t", "ث": "ṯ", "ج": "j", "ح": "ḥ", "خ": "ḫ", "د": "d", "ذ": "ḏ", "ر": "r", "ز": "z",
            "س": "s", "ش": "š", "ص": "ṣ", "ض": "ḍ", "ط": "ṭ", "ظ": "ẓ", "ع": "ʿ", "غ": "ġ", "ف": "f", "ق": "q",
            "ك": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h", "ء": "ʾ", "أ": "ʾ", "إ": "ʾ", "ؤ": "ʾ", "ئ": "ʾ"}
_AR_SHORT = {"َ": "a", "ُ": "u", "ِ": "i"}
_AR_TANWIN = {"ً": "an", "ٌ": "un", "ٍ": "in"}
_SUKUN, _SHADDA, _DAGGER = "ْ", "ّ", "ٰ"
_AR_MARKS = set(_AR_SHORT) | set(_AR_TANWIN) | {_SUKUN, _SHADDA, _DAGGER}
_AR_SUN = set("تثدذرزسشصضطظلن")
_AR_UNWRITTEN_A = ("لكن", "لكنه", "لكنها", "لكنهم", "لكني", "لكننا", "لكنك", "لكنكم", "هذا", "هذه", "ذلك",
                   "هؤلاء", "هكذا")


def vowelled_ar(word, keep_hamza=False):
    """A fully vowelled Arabic word -> its sound in the letters of docs/lang/ar.md (those lib/translit.py
    tidy_roman gives Wiktionary's romanisation), or "" where a letter is not vowelled enough to say.

    Vowelled Arabic is written as it is said, letter by letter, which is why this can exist where nothing in
    lib/translit.py reads the unvowelled script.  Held against the Arabic dictionary's own pairs of vowelled
    form and romanisation: 1,262,320 of 1,267,777 single words give exactly the dictionary's sound (99.6 %);
    the rest are loanwords whose vowels the script does not write (كَامِيرَة kamēra) and slips in the source.
    The article is al- or the sun letter's (aš-šams), a hamza that opens the word is not written (as
    tidy_roman), the alif after -an and after the plural -ū is silent."""
    w = unicodedata.normalize("NFC", word or "").replace("ـ", "").replace("ٱ", "ا")
    bare = "".join(ch for ch in w if ch not in _AR_MARKS)
    for head in _AR_UNWRITTEN_A:
        lead = 0 if bare == head else 1 if bare[1:] == head and bare[:1] in "وفبلك" else -1
        if lead < 0:
            continue
        if w[w.index(head[0], lead) + 1:w.index(head[0], lead) + 2] != "َ":
            break                                                # لَكْنَة, هُذِينَ: another word
        # the long ā a few old words do not write (لكنّ lākinna, هذا hāḏā): its dagger alif put back
        at = w.index(head[0], lead)
        j = at + 1
        while j < len(w) and w[j] in _AR_MARKS:
            j += 1
        if _DAGGER not in w[at:j] and w[j:j + 1] != "ا":
            w = w[:at + 1] + "".join(m for m in w[at + 1:j] if m == _SHADDA) + _DAGGER + w[j:]
        break
    units = []
    for ch in w:
        if ch in _AR_MARKS:
            if not units:
                return ""
            units[-1][1].append(ch)
        else:
            units.append([ch, []])
    out, i, n = "", 0, len(units)
    if n > 2 and units[0][0] == "ا" and units[1][0] == "ل" and not [m for m in units[1][1] if m != _SUKUN] \
            and not [m for m in units[0][1] if m != "َ"]:
        nxt = units[2]
        if nxt[0] in _AR_SUN and _SHADDA in nxt[1]:
            out = "a" + _AR_CONS[nxt[0]] + "-"
            units[2] = [nxt[0], [m for m in nxt[1] if m != _SHADDA]]
        else:
            out = "al-"
        i = 2
    elif n > 3 and units[0][0] == "ا" and units[1][0] == "ل" and units[1][1] == ["ِ"] \
            and units[2][0] == "ا" and not units[2][1]:
        out, i = "al-i", 3                                       # al- and the wasla's i (al-iftitāḥ)
    elif units and units[0][0] == "ا":
        v = "".join(_AR_SHORT.get(m, "") for m in units[0][1])
        if not v and n > 1 and _SUKUN in units[1][1]:
            v = "i"                                              # a bare alif before a cluster: the wasla's i
        if not v:
            return ""
        out, i = v, 1
    prev_tanwin = False
    while i < n:
        ch, marks = units[i]
        last = i == n - 1
        vow = "".join(_AR_SHORT.get(m, "") for m in marks) + "".join(_AR_TANWIN.get(m, "") for m in marks)
        if _DAGGER in marks:
            vow = vow + "ā" if vow and vow != "a" else "ā"
        if ch == "آ":
            out += "ʾā"
        elif ch == "ا" and not marks and out.endswith("-") and i + 1 < n and _SUKUN in units[i + 1][1]:
            out += "i"                                           # al- and the wasla's i (al-intiḫābiyya)
        elif ch in "اى":
            if out.endswith("an") and prev_tanwin:
                pass                                             # the alif after -an is written, not said
            elif ch == "ا" and last and units[i - 1][0] == "و" and (out.endswith("ū") or out.endswith("aw")):
                pass                                             # the alif after the plural -ū
            elif out.endswith("a"):
                out = out[:-1] + "ā"
            else:
                out += "ā"
        elif ch == "ة":
            if vow:
                out += ("" if out.endswith(("a", "ā")) else "a") + "t" + vow
            elif not out.endswith("a"):
                out += "a"
        elif ch == "و" and not vow and _SHADDA not in marks and out.endswith("u") and not prev_tanwin:
            out = out[:-1] + "ū"
        elif ch == "ي" and not vow and _SHADDA not in marks and out.endswith("i") and not prev_tanwin:
            out = out[:-1] + "ī"
        else:
            cons = _AR_CONS.get(ch) or {"و": "w", "ي": "y"}.get(ch)
            if cons is None:
                return ""
            out += cons * (2 if _SHADDA in marks else 1) + vow
            if not vow and _SUKUN not in marks and not last and units[i + 1][0] not in "اوىية":
                return ""
        prev_tanwin = any(m in _AR_TANWIN for m in marks)
        i += 1
    if out.startswith("ʾ") and not keep_hamza:
        out = out[1:]
    return out


def ar_pausal(s):
    """The end of a vowelled reading as said at a pause: -an after the tanwīn's alif is -ā (šuyūʿan > šuyūʿā),
    other tanwīn and a final short vowel go (kitābun > kitāb), a final -iy -uw (-iyy -uww) is the long vowel."""
    if s.endswith("an") and len(s) > 2:
        return s
    for e in ("un", "in"):
        if s.endswith(e) and len(s) > 3 and s[-3] not in _VOWELS:
            s = s[:-2]
            break
    else:
        if s[-1:] in "aiu" and len(s) > 2 and s[-2] not in _VOWELS:
            s = s[:-1]
    for a, b in (("iyy", "ī"), ("uww", "ū"), ("iy", "ī"), ("uw", "ū")):
        if s.endswith(a):
            return s[:-len(a)] + b
    return s


_PROCLITIC = {"و": "wa", "ف": "fa", "ب": "bi", "ل": "li", "ك": "ka", "س": "sa"}


def _proclitics(form):
    """Farahidi's proclitic chunk (وَ, وَسَ, لِ, ال) -> ["wa-", "sa-"] / ["al-"], or None."""
    out = []
    units = re.findall(r"(.)([ً-ْ]*)", unicodedata.normalize("NFC", form or ""))
    i = 0
    while i < len(units):
        ch, marks = units[i]
        if ch == "ا" and i + 1 < len(units) and units[i + 1][0] == "ل":
            out.append("al-")
            i += 2
            continue
        if ch not in _PROCLITIC:
            return None
        v = _AR_SHORT.get(marks[:1], "")
        base = _PROCLITIC[ch]
        out.append(base[0] + (v or base[1:]) + "-")
        i += 1
    return out


def _units(text):
    """Arabic letters, each with the marks written on it."""
    out = []
    for ch in unicodedata.normalize("NFC", text or "").replace("\u0640", ""):
        if ch in _AR_MARKS and out:
            out[-1] += ch
        elif ch not in _AR_MARKS:
            out.append(ch)
    return out


def ar_candidate_sound(cand):
    """One Farahidi candidate's sound without its case ending, or "": the word as the candidate vowels it
    (`vocalized`), its clitics apart, the case vowel left out -- at the end, as said at a pause (madrasa,
    kitāb), and before a pronoun, where a hyphen stands for it (bayt-hā, naṣīḥat-hu); a verb keeps its own
    vowel there (katabahā)."""
    units = _units(cand.vocalized or "")
    if not units:
        return ""
    pro = [k for k in cand.clitics if k.get("kind") == "proclitic"]
    enc = [k for k in cand.clitics if k.get("kind") != "proclitic"]
    pre = []
    for k in pro:
        f = unicodedata.normalize("NFC", k.get("form") or "")
        if f.replace("\u064e", "").replace("\u0652", "") == "ال":
            continue                                             # the article stays on the word: vowelled_ar says it
        p = _proclitics(f)
        if p is None:
            return ""
        fu = _units(f)
        if "al-" in p:                                           # وَال: wa-, and the article left on the word
            p = [x for x in p if x != "al-"]
            fu = fu[:-2]
        pre += p
        n = len(fu)
        if [u[0] for u in units[:n]] != [u[0] for u in fu]:
            return ""
        units = units[n:]
    ends = []
    for k in enc[::-1]:
        f = unicodedata.normalize("NFC", k.get("form") or "")
        fu = _units(f)
        n = len(fu)
        if n == 0 or len(units) <= n or [u[0] for u in units[-n:]] != [u[0] for u in fu]:
            return ""
        written = "".join(units[-n:])
        units = units[:-n]
        if f in ("ي", "ِي") or written in ("ي", "ِي"):
            ends.insert(0, "ī")
        else:
            # the word's own vowel on its pronoun (bi-smihi), else the clitic's as the analyzer names it (-hu)
            said = any(m in written for m in _AR_SHORT)
            e = (vowelled_ar(written) if said else "") or vowelled_ar(f)
            if not e:
                return ""
            ends.insert(0, e)
    if not units:
        return ""
    verb = cand.upos in ("VERB", "AUX")
    if units[-1][0] == "ة" and not ends:
        units[-1] = "ة"                                          # madrasatun, said at a pause: madrasa
    elif not (verb and ends):
        # the case vowel (or tanwīn) on the last letter is not said: at a pause, and before a pronoun
        last = units[-1]
        units[-1] = last[0] + "".join(m for m in last[1:] if m in (_SHADDA, _SUKUN, _DAGGER))
        if units[-1][0] == "ا" and len(units) > 1 and "\u064b" in units[-2]:
            pass
    stem = vowelled_ar("".join(units), keep_hamza=True)
    if not stem:
        return ""
    if not ends and units[-1] != "ة":
        # the case vowel is gone from the last letter already: only the long vowel of -iyy, -uww is left to say
        # (ar_pausal's -un, -in would take a root's own n: al-muzmin, māzin)
        for a, b in (("iyy", "ī"), ("uww", "ū")):
            if stem.endswith(a):
                stem = stem[:-len(a)] + b
                break
    s = stem
    for e in ends:
        s += ("-" if not _ends_in_vowel(s) else "") + e
    if pre:
        if re.match(r"a[^\W\d_]{1,2}-", s):
            s = s[1:]                                            # wa-l-bayt
        elif units[0][0] == "ا" and s[:1] in "aiu":
            s = s[1:]                                            # wa-ltaḥaqa
        s = "".join(pre) + s
    if s.startswith("ʾ"):
        s = s[1:]                                                # as tidy_roman: no hamza opens a word
    return s


def token_sounds(code, tok):
    """(status, [sound of each candidate left]) for one analyzer token, or None: the candidates of the lemma the
    analyzer chose (all of them where it chose none), each said (Arabic only)."""
    if code.split(".")[0] != "ar":
        return None
    sel = tok.selection
    cands = [c for c in tok.candidates if not sel or not sel.lemma or c.lemma == sel.lemma]
    if not cands:
        return None
    sounds = [ar_candidate_sound(c) for c in cands]
    status = (sel.lemma_status if sel and sel.lemma else "lexical")
    return status, sounds


def taken(status, sounds, first=None):
    """The reading a token gives the line, or "": by default only one chosen by the sentence whose candidates
    all sound the same; with READING_FIRST_CANDIDATE, the first candidate's."""
    first = READING_FIRST_CANDIDATE if first is None else first
    if not sounds:
        return ""
    if first:
        return sounds[0] or ""
    import analyzer                                              # noqa: E402
    if status != analyzer.CONTEXTUAL or len(set(sounds)) != 1:
        return ""
    return sounds[0]


def reads_by_analyzer(code):
    """Does this language's analyzer read the line's unread words (only Arabic: module docstring)?"""
    return languages.get_or_default(code).code == "ar"


def analyzer_readings(code, text, unread, first=None):
    """{(start, end): sound} for the unread words of one sentence (`unread`, [(start, end)]), by the installed
    analyzer, or {} where it is not installed or reads none of them."""
    if not unread or not reads_by_analyzer(code):
        return {}
    import analyzer                                              # noqa: E402
    try:
        if not analyzer.available(code):
            return {}
        res = analyzer.analyze(code, text)
    except Exception:                                            # a reading is a help, never a fault
        return {}
    if not res.ok:
        return {}
    out = {}
    for a, b in unread:
        toks = [t for t in res.tokens if t.start < b and t.end > a]
        if len(toks) != 1 or toks[0].start > a or toks[0].end < b:
            continue
        got = token_sounds(code, toks[0])
        if not got:
            continue
        s = taken(got[0], got[1], first)
        if s:
            out[(a, b)] = s
    return out
