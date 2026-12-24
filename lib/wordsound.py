#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SOUND OF A WORD ON THE WORDS DOOR'S TRANSLITERATION LINE: the one shown, the others, the one said
(a0.8.3, a0.8.5).

A0.8.5: THE MOST PLAUSIBLE SOUND, THE OTHERS ON THE WORD (TODOs/PROMPT-a0.8.5-words-transliteration.md; docs/words.md,
"The transliteration line").  The owner reversed the rule below, "its own sound or nothing": a word whose form
has several sounds of its own (کنارت kenārat, konārat) is no longer a gap.  lib/wordgen.py word_choice gathers
every sound of that very form; `choose` takes, in order, the studied entry, the analyzer's by the sentence, the
sound whose entries weigh most (Arabic: the dictionary's order, BY_ORDER), the first; the others go to the
popover with their part of speech and meaning.  A sound the guards refuse is still refused: a word reached by
taking an affix off never says its stem's sound, a form never its lemma's.  The SPOKEN layer below says how a
word is said where it differs (Persian, everyday speech in Tehran; Japanese's particles; Chinese's tone
changes), "said as written" wherever no safe rule gives it.

WHAT FOLLOWS IS A0.8.3's, for a word the dictionary leaves unread, and stands.

The line under a Persian or Arabic sentence prints each word's own sound, from the dictionary (lib/wordgen.py
sentence_tokens), and a gap -- `…` -- for a word whose own sound the dictionary does not hold: a word it reached
by taking an affix off (نکرد, found as کرد), a form it lists with no romanisation of its own (هستند under بودن),
a word it does not hold at all.  The evaluation of a0.8.3 counted a gap in 61 % of the Persian lines and 52 % of
the Arabic ones.  Two things read more of them here; a sound is still one the form itself has, never a
neighbour's (a0.8.3 said "its own or nothing": since a0.8.5 several own sounds give the most plausible and the
others, not a gap).

THE CLOSED TABLE OF AFFIX SOUNDS (`affix_sound`).  `affix_sounds` in lib/lang/<code>.lookup.json: the
affixes the language writes on a word (Persian ـش, ـند, نـ, می‌; Arabic و, ل, ـها) with the sound each
adds.  A word is taken apart by the table alone, at most three affixes and one prefix, the shallowest way
that reaches a form whose own sound the dictionary holds (a headword, or a form row with its own
romanisation: the present stem ده, `dah`); the sound is that form's with the affixes' sounds put back
(می‌دهد mi-dahad, نکرد nakard, بيتها bayt-hā).  Where two ways, or two entries, give two sounds, `affix_sound`
gives none and `affix_ways` gives both (a0.8.5: `choose` picks one, the other is on the word).  It needs no analyzer and runs where the line is made, so it mends every install and every pack.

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
# a0.8.5 (the seven points, A5): Persian's harakat and tanwin are no hindrance to the table (affix_ways)
RULE_FA_MARKS = True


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
    return set(_own_sounds_by(c, form, pos, L, entries, not_pos))


def _own_sounds_by(c, form, pos, L, entries=None, not_pos=()):
    """{sound: [entry, ...]}: `_own_sounds`, each sound with the entries that give it (a0.8.5)."""
    import lookup                                                # noqa: E402
    out = {}
    f = lookup._fold(form, L)
    hits = lookup._hits_for(c, form)
    if L.code == "ar":
        hits = hits + lookup.heads_beyond(c, form, {h.get("entry") for h in hits})   # عمر's noun, fifth
    for h in hits:
        hp = _ar_nominal(h) if L.code == "ar" else (h.get("pos") or "")
        if pos and hp not in pos:
            continue
        if not_pos and hp in not_pos:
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
            got = out.setdefault(s.strip(), [])
            if h.get("entry") not in got:
                got.append(h.get("entry"))
    return out


def _ar_nominal(h):
    """An Arabic hit's part of speech for the table: a verb's participle or verbal noun (the dictionary files
    متوقع, انتباه as rows of توقع, انتبه) is a noun -- bi-intibāh, mutawaqqaʿa (a0.8.5, the seven points 3)."""
    p = h.get("pos") or ""
    notes = [n.strip() for n in (h.get("note") or "").split(",") if n.strip()]
    if p == "verb" and notes and all("participle" in n or "verbal noun" in n or "noun-from-verb" in n for n in notes):
        return "noun"
    return p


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
        if r.get("not_end") and s.endswith(tuple(r["not_end"])):
            return None                                          # Arabic: a nisba's -ī takes -iyya, -iyyan
        snd = r.get("after_vowel") if _ends_in_vowel(s) else r.get("sound")
        if snd is None:
            return None
        if r.get("syncope") and snd[:1] in _VOWELS:
            import translit                                      # noqa: E402
            s = translit.hi_syncope(s)                           # a0.8.5: बहनें bahneṁ (lib/lang/hi.lookup.json)
        s += snd
    pres = [r for r in path if r.get("prefix")]
    for r in pres[::-1]:
        snd = r.get("before_vowel") if s[:1] in _VOWELS else r.get("sound")
        if snd is None:
            return None
        if snd.endswith("-") and r.get("article"):
            # Arabic's article written on a word the dictionary holds bare (a0.8.5, the seven points 3): al-mazīd,
            # li-l-ʿamal; before a sun letter the article's l is that letter, as vowelled_ar says it (aš-šams)
            if stem_written[:1] in _AR_SUN and s[:1] and s[0] not in _VOWELS and s[:1] != "-":
                snd = snd[:-2] + s[0] + "-"
        elif snd.endswith("-"):
            # Arabic: wa- + al-bayt is wa-l-bayt, bi- + aš-šams bi-š-šams; a stem written with a bare alif
            # begins with a vowel nobody says after a prefix (wa- + iltaḥaqa is wa-ltaḥaqa)
            if re.match(r"a[^\W\d_]{1,2}-", s):
                s = s[1:]
            elif stem_written[:1] == "ا" and s[:1] in "aiu":
                s = s[1:]
        s = snd + s
    return s


def affix_sound(code, word, entries=None):
    """The sound of `word` by the closed table of affix sounds, or "" (module docstring): the one sound the shallowest
    way gives, "" where it gives two (`affix_ways` keeps them all, for the choice among sounds).

    `entries`: the dictionary entries the lookup found the word under (its hits' `entry`), where it found any.
    The table then answers only through one of them: پست, a word of its own that the dictionary gives no
    sound, is not پس "pas" with -at put back, and لیموترش is not read through an entry the lookup did not
    choose.  None for a word the dictionary does not hold at all."""
    ways = affix_ways(code, word, entries)
    return next(iter(ways)) if len(ways) == 1 else ""


def affix_ways(code, word, entries=None, own_by=None):
    """{sound: {"entries": [entry, ...], "path": [rule, ...]}} of `word` by the closed table of affix sounds: every sound
    the SHALLOWEST way that reaches one gives, each with the entries its stem's sound comes from and the rules taken
    (outermost first), or {} (a0.8.5: two sounds there are the word's alternatives, chosen among by `choose`).
    `own_by(stem, pos, not_pos)` -> {sound: [entry, ...]}, where given, says a stem's sound instead of the dictionary
    (a0.8.5: lib/soundlist.py, a list of sounds through the same endings)."""
    L = languages.get_or_default(code)
    table = _table(L)
    if not table:
        return {}
    import lookup                                                # noqa: E402
    c = lookup._conn(L.code)
    if c is None:
        return {}
    # a prefix or an ending written apart (نمی بینی, بخش هایی) is the same word
    w = lookup._trim(lookup._bare(word or "", L)).replace(" ", "\u200c")
    tanwin = False
    if L.code == "fa" and RULE_FA_MARKS:
        # a0.8.5 (the seven points, A5): a vowelled text (بودَم, خودَش, his Harry Potter) is read without its harakat,
        # and a tanwin adverb (فوراً) is its stem's sound and -an
        tanwin = w.endswith(("ا\u064b", "\u064bا"))
        # (a kasra at the end is the ezafe written, never a piece of the word: جایِ stays the line's, ezafe_sound)
        end = "\u0650" if w.endswith("\u0650") else ""
        w = "".join(ch for ch in w if ch not in _AR_MARKS) + end
        if tanwin:
            w = w[:-1]
    if L.code == "ar":
        w = "".join(ch for ch in w if ch not in _AR_MARKS)          # بكلّ, لطبيبٍ: the stems the dictionary holds
    if not w:
        return {}
    if tanwin:
        own = own_by(w, None, ()) if own_by else _own_sounds_by(c, w, None, L, entries)
        if own:
            return {s + "an": {"entries": ents, "path": []} for s, ents in own.items()}
    seen = {w}
    frontier = [(w, [], False)]
    for _depth in range(MAX_AFFIXES):
        nxt, sounds = [], {}
        for form, path, prefixed in frontier:
            for r in table:
                if r.get("gap_only") and entries is not None:
                    continue                                     # a word the dictionary holds: its own sounds say it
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
                own = (own_by(stem, pos, not_pos) if own_by else _own_sounds_by(c, stem, pos, L, entries, not_pos)) \
                    if pos is None or pos else {}
                for s, ents in own.items():
                    got = _compose(s, stem, took)
                    if got is not None:
                        way = sounds.setdefault(got, {"entries": [], "path": took})
                        way["entries"] += [e for e in ents if e not in way["entries"]]
                nxt.append((stem, took, prefixed or bool(pre)))
        for stem, _p, _x in nxt:
            seen.add(stem)
        if sounds:
            # the shallowest way that reaches a sound decides
            return sounds
        frontier = nxt
        if not frontier:
            break
    return {}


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


# ---------------------------------------------------------------- several sounds: the most plausible, the others kept
#
# a0.8.5 (TODOs/PROMPT-a0.8.5-words-transliteration.md, A): a word with more than one sound OF ITS OWN FORM -- the
# dictionary's own for several entries, the table's compositions through several entries (کنارت: kenārat through
# "side", "next to", "aside", konārat through "the jujube tree") -- shows the most plausible, and the others are kept
# for the line's popover.  Never the sound of another form: the guards of wordgen.own_sound stay (نکرد is never kard).

# the analyzer's universal parts of speech -> the dictionary's that agree with them
UPOS_POS = {"ADP": {"prep", "postp", "preposition", "postposition"}, "NOUN": {"noun"},
            "PROPN": {"name", "noun", "proper noun"}, "ADJ": {"adj", "adjective"}, "ADV": {"adv", "adverb"},
            "VERB": {"verb"}, "AUX": {"verb"}, "PRON": {"pron", "pronoun"}, "DET": {"det", "determiner", "pron"},
            "NUM": {"num", "numeral"}, "CCONJ": {"conj"}, "SCONJ": {"conj"}, "INTJ": {"intj"}, "PART": {"particle"}}
# how a sound was chosen, as the popover says it (lib/words.js draws the words, wordgen gives the key)
HOW_ONE, HOW_STUDIED, HOW_SENTENCE, HOW_MOST, HOW_FIRST, HOW_ANALYZER = "", "studied", "sentence", "most", "first", \
    "analyzer"
HOW_SAID = {HOW_STUDIED: "the word you are studying", HOW_SENTENCE: "chosen by the sentence",
            HOW_MOST: "what most of the dictionary says", HOW_FIRST: "the dictionary's first entry",
            HOW_ANALYZER: "chosen by the sentence",
            "standard": "the standard language's (the others are a dialect's, an old one's or another spelling's)"}
HOW_STANDARD = "standard"
# a0.8.5 (the seven points, the other languages): a Hindi word the dictionary does not hold, read by its letters (a
# guess), or as the dictionary holds another spelling of it (lib/wordgen.py hi_unread)
HOW_LETTERS, HOW_SPELLING = "letters", "spelling"
HOW_SAID[HOW_LETTERS] = "read by its letters (the dictionary does not hold the word)"
HOW_SAID[HOW_SPELLING] = "the dictionary's, which writes it %s"
_POS_SAID = {"prep": "a preposition", "postp": "a postposition", "noun": "a noun", "name": "a name", "adj": "an adjective",
             "adv": "an adverb", "verb": "a verb", "pron": "a pronoun", "det": "a determiner", "num": "a number",
             "conj": "a conjunction", "intj": "an interjection", "particle": "a particle"}


# an entry that is not a word in running text: a letter's name, its numeral, a syllable, an affix (phase-2 review B 19:
# و in a sentence is the conjunction wa, never the letter wāw); dropped wherever a word's entry is left
NOT_A_WORD_POS = {"character", "symbol", "letter", "syllable", "affix", "prefix", "suffix", "infix", "interfix",
                  "circumfix", "punctuation mark", "diacritical mark"}


# a form the dictionary notes as another spelling, a dialect's or an old one (او "ow", a spelling of آب "water", in
# Dari and the south; سه "sah", Dashtestan's سیاه; بی "beyy", a spelling of به "quince"), and a Persian sound
# written with the classical vowels ē, ō (دهید díhēd, Dari's and the classical reading): kept among the others,
# never the one shown while a sound of the standard language is there
VARIANT_NOTES = ("alternative", "dialectal", "dari", "kabuli", "tajik", "archaic", "obsolete", "classical",
                 "regional", "nonstandard", "dated", "rare")


def variant(code, note, sound=""):
    """Is a sound reached through a form noted so (or, Persian, written with ē, ō) a variant's?"""
    words = set(re.split(r"[\s,;]+", (note or "").lower()))
    if any(n in words for n in VARIANT_NOTES):
        return True
    return code == "fa" and any(ch in (sound or "") for ch in "ēōĒŌ")


# a0.8.7 (core's first plain read, fa-en 65): a Persian form whose sound doubles a consonant the text writes once and
# without the tashdid (سرم: serram, the form of سرّ "secret") is one reading of the spelling, not the word's own
# sound before the others: the stem's and its ending's (سر "head" + -am) compete with it (wordgen.word_choice)
_DOUBLE = re.compile(r"([bcdfghjklmnpqrstvxzšžčġʔʿ])\1")


def fa_unwritten_double(word, sound):
    """Does `sound` double a consonant that `word` writes once, with no tashdid?"""
    w = word or ""
    if "\u0651" in w or re.search(r"(.)\1", w.replace("\u200c", "")):
        return False
    return bool(_DOUBLE.search(sound or ""))


# a0.8.7 (the coordinator, after core's first plain read): an interjection's entry weighs nothing beside an entry of
# another part of speech (چپ: čap "left" against čup, an adjective and an interjection; باشه: bāše against bāša).
# Over the shelf's three Persian books: 56 choices change, all باشه, each to the shelf's bāše; چپ alone reads čap
RULE_INTJ_WEIGHS_ALONE = True
RANK_UNLISTED = 50000                                        # the lists hold 50,000 words (lib/getfreq.py)


def well_formed(sound):
    """Is `sound` one sound, as the line writes one: no list, no "or", a vowel in it?"""
    s = sound or ""
    if not s or "," in s or "/" in s or " or " in s or len(s.split()) > 1:
        return False
    return any(ch in _VOWELS or ch in "áéíóúàèìòùǎěǐǒǔ" for ch in s.lower())


def pos_said(pos):
    return _POS_SAID.get((pos or "").lower(), "")


def _meaning(c):
    m = c.get("meaning") or ""
    return m[0] if isinstance(m, (list, tuple)) and m else (m if isinstance(m, str) else "")


# in NFD: ṁ, ṃ are m and a dot, a nasal vowel the vowel and a tilde, ā the a and a macron
# where nothing above decides, the dictionary's order and not the weights (step 3): Arabic's dictionary lists the
# word of running text first (أنا ana, عن ʿan, لن lan) and gives its many lines to the rare verbs the unvowelled
# script also spells (أنّى, عنّ, لنّ) -- measured on 2,000 Tatoeba sentences, the weights changed 1,094 words and
# took the rarer reading in most; Farahidi, the analyzer, is Arabic's chooser
BY_ORDER = {"ar"}
# a0.8.5: "or" splits only between two sounds -- a sound that IS "or" (Hindi ओर "side") lost the whole sentence's line
_ONE_OF = re.compile(r"\s*(?:/|,|;)\s*|\s+or\s+")

_HI_NASAL = re.compile("(?<=[aiueo\u0304])(?:m\u0307|m\u0323|\u0303)")
_HI_GLIDE = re.compile("([aiueo]\u0304?)y(?=[ie])")


def same_sound(code, sound):
    """`sound` written one way for comparing: two spellings of one sound are one reading, never each other's
    alternative.  Hindi's dictionary writes the nasal vowel two ways (hameṁ, hamẽ) and the glide between two vowels
    now and then (liye, lie; āyī, āī): 291 of 2,000 sentences' words had such a pair as their "alternatives"."""
    s = unicodedata.normalize("NFD", sound or "")
    if code == "hi":
        s = _HI_GLIDE.sub(lambda m: m.group(1), _HI_NASAL.sub("~", s))
    return unicodedata.normalize("NFC", s)


def choose(cands, studied=None, upos="", lemma="", fold=None, prefer=None, code=""):
    """THE MOST PLAUSIBLE SOUND among a word's candidates, or None where it has none.

    `cands`: [{"sound", "entry", "pos", "meaning", "headword", "own"}] in the lookup's order, `own` True for a sound
    the dictionary gives the form itself, False for the table's composition.  In order, the first that decides wins:
      1. `studied`, the entries the exercise studies (the card's coloured word): their sound;
      2. the analyzer, by the sentence: `upos` (its part of speech of the token) keeps the candidates whose entry agrees,
         `lemma` those whose headword it is; one sound left decides;
      3. the sound whose entries weigh most -- among the form's own sounds where it has any, else among the
         compositions --, then the lookup's first.  An entry weighs its live lines (those the dictionary does not mark
         archaic or obsolete: `lines`, 1 where not given) over the square root of its headword's place in the
         language's frequency list (`rank`; where the list or the word is not there, as the list's last): کرد is one
         entry "Kurd" and one "to do", whose many lines say which is the word of running text (کنار: kenār 5 lines,
         konār 1); سه is "three" and a spelling of سیاه "black", whose headword is far rarer.
    `prefer`, (sound, how, pos): the analyzer's choice the pack keeps (wordgen pack_choice), taken after 1 where it is
    one of the candidates.
    -> {"sound", "how", "pos" (the part of speech of the choice where the sentence chose it), "alts": [{"sound", "pos",
    "meaning"}, ...] (each other sound, said by its first entry)}."""
    cands = [c for c in cands if c.get("sound")]
    if not cands:
        return None
    # a sound the dictionary writes as two ("lī / liya", "ager, eger", "nah or neh") is its first
    cands = [dict(c, sound=_ONE_OF.split(c["sound"])[0].strip() or c["sound"].strip()) if _ONE_OF.search(c["sound"])
             else c for c in cands]
    cands = [c for c in cands if c["sound"]]
    if not cands:
        return None
    # a sound the sentence chose (the line's rule, the analyzer) stands where the dictionary has it, even on an entry
    # left out below as archaic (the integration, a0.8.5: تو "inside" tu, marked so in his dictionary, read to)
    every = {c["sound"] for c in cands}
    words = [c for c in cands if (c.get("pos") or "").lower() not in NOT_A_WORD_POS]
    cands = words or cands
    # nor an entry every line of which the dictionary marks archaic or obsolete (که keh "small"), nor a sound that is
    # not one sound ("ager, eger", "nah or neh") or says none of the line's vowels (pšt): never where nothing else is left
    live = [c for c in cands if not c.get("stale") and well_formed(c["sound"])]
    cands = live or cands
    if code:
        # one sound written two ways is one reading: each candidate takes the first spelling of its sound
        first = {}
        for c in cands:
            first.setdefault(same_sound(code, c["sound"]), c["sound"])
        cands = [dict(c, sound=first[same_sound(code, c["sound"])]) for c in cands]
    standard = [c for c in cands if not c.get("variant")]
    sounds = list(dict.fromkeys(c["sound"] for c in cands))

    def alts(chosen):
        out = []
        for snd in sounds:
            if snd == chosen:
                continue
            c = next(x for x in cands if x["sound"] == snd)
            out.append({"sound": snd, "pos": c.get("pos") or "", "meaning": _meaning(c)})
        return out

    def said(snd, how, pos=""):
        return {"sound": snd, "how": how, "pos": pos, "alts": alts(snd)}
    if prefer and prefer[0] in every and prefer[0] not in sounds and not studied:
        return {"sound": prefer[0], "how": prefer[1] or HOW_SENTENCE, "pos": prefer[2] or "", "alts": alts(prefer[0])}
    if len(sounds) == 1:
        return said(sounds[0], HOW_ONE)
    if studied:
        got = {c["sound"] for c in cands if c.get("entry") in studied}
        if len(got) == 1:
            snd = got.pop()
            return said(snd, HOW_STUDIED, next(c.get("pos") or "" for c in cands if c["sound"] == snd))
    if prefer and prefer[0] in sounds:
        return said(prefer[0], prefer[1] or HOW_SENTENCE, prefer[2] or "")
    if upos:
        agree = UPOS_POS.get(upos.upper(), set())
        keep = [c for c in cands if (c.get("pos") or "").lower() in agree]
        if lemma and fold:
            by_lemma = [c for c in keep if fold(c.get("headword") or "") == fold(lemma)]
            keep = by_lemma or keep
        got = list(dict.fromkeys(c["sound"] for c in keep))
        if len(got) == 1:
            return said(got[0], HOW_SENTENCE, keep[0].get("pos") or "")
    group = [c for c in standard if c.get("own")] or standard or cands
    if code in BY_ORDER:
        return said(group[0]["sound"], HOW_FIRST)
    count = {}
    quiet = RULE_INTJ_WEIGHS_ALONE and len({(c.get("pos") or "").lower() for c in group}) > 1
    for c in group:
        if quiet and (c.get("pos") or "").lower() == "intj":
            count.setdefault(c["sound"], {})
            continue                    # چپ: čup's interjection entry does not tip čap "left"; باشه bāše, not bāša
        rank = int(c.get("rank") or 0) or RANK_UNLISTED
        count.setdefault(c["sound"], {})[c.get("entry")] = max(1, int(c.get("lines") or 1)) / rank ** 0.5
    weight = {snd: sum(v.values()) for snd, v in count.items()}
    best = max(weight.values())
    top = [snd for snd in dict.fromkeys(c["sound"] for c in group) if weight[snd] == best]
    if len(top) == 1 and len(count) > 1:
        return said(top[0], HOW_MOST)
    if len(count) == 1 and len(standard) < len(cands):
        return said(top[0], HOW_STANDARD)
    return said(group[0]["sound"], HOW_FIRST)


# ---------------------------------------------------------------- the spoken layer
#
# a0.8.5 (the brief's C and D): how a word is SAID where that differs from how it is written, by safe rules only, and
# "said as written" ("") wherever nothing gives it -- never a guess.
#   Persian: everyday speech in Tehran, from lib/lang/fa.spoken.say.json (the verbs' spoken stems, the endings and
#            the enclitics) and the spoken table read backwards (fa.spoken.words.tsv: a formal word's spoken twin and
#            its `say=` sound: نان nun, خانه xune -- ān > un is a word's, never a rule);
#   Japanese: the particles は へ を, said wa e o (kana);
#   Chinese: the tone changes of 不, 一 and the third tone (the written line keeps the citation tones);
#   Arabic: the pausal form, the full one with its case ending being the written (wordgen, the analyzer's reading).

def _say_table(code):
    import json
    import os
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang", "%s.spoken.say.json" % code)
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


_FA_SAY = None


def _fa_say():
    """(the say table, {formal word: spoken sound}) of Persian, read once."""
    global _FA_SAY
    if _FA_SAY is None:
        import os
        table = _say_table("fa")
        words = {}
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang", "fa.spoken.words.tsv")
        bad = set()
        try:
            with open(path, encoding="utf-8") as f:
                head = None
                for line in f:
                    if line.startswith("#") or not line.strip():
                        continue
                    row = line.rstrip("\n").split("\t")
                    if head is None:
                        head = row
                        continue
                    r = dict(zip(head, row))
                    flags = [x.strip() for x in (r.get("flags") or "").split(",")]
                    say = next((x[4:] for x in flags if x.startswith("say=")), "")
                    formal, spoken = (r.get("formal") or "").strip(), (r.get("spoken") or "").strip()
                    # a formal word of its own, said one way: a standalone row is no twin, a phrase is no word,
                    # and a formal word two rows say differently says neither
                    # nor a contraction that carries an enclitic the formal word lacks (بشون "to them", همشون
                    # "all of them": the reader heard به said bešun): the spoken spelling longer by two letters or more
                    if not say or r.get("kind") != "word" or "certain" not in flags or " " in formal \
                            or not formal or formal == spoken or len(spoken) > len(formal) + 1:
                        continue
                    if formal in words and words[formal] != say:
                        bad.add(formal)
                    words[formal] = say
        except OSError:
            pass
        for k in bad:
            words.pop(k, None)
        for formal, say in (table.get("words") or {}).items():
            words[formal] = say
        _FA_SAY = (table, words)
    return _FA_SAY


_FA_PREFIX = ("nemi-", "mi-")


def fa_spoken(word, sound, path=None):
    """(the spoken sound of a Persian word, how it was found) or ("", "") -- said as written.  `word` as the sentence
    writes it, `sound` the written sound the line shows, `path` the affix rules the table composed it by (outermost
    first, affix_ways), where it did."""
    if not sound:
        return "", ""
    table, words = _fa_say()
    w = (word or "").strip()
    if w in words and words[w] != sound:
        return words[w], "list"
    # the enclitics -at, -aš > -et, -eš (the table's ت and ش on a stem: کنارت kenāret)
    if path:
        outer = path[0] if path and path[0].get("suffix") else None
        enc = table.get("enclitics") or {}
        if outer and outer.get("suffix") in ("ت", "ش"):
            for a, b in enc.items():
                if sound.endswith(a) and len(sound) > len(a):
                    return sound[:-len(a)] + b, "rule"
    # a present verb with its می- (written, and said): the spoken stem, and -ad -and -id > -e -an -in
    if w.startswith(("می‌", "نمی‌", "می", "نمی")) and sound.startswith(_FA_PREFIX):
        pre = next(p for p in _FA_PREFIX if sound.startswith(p))
        rest = sound[len(pre):]
        out = rest
        for a, b in sorted((table.get("endings") or {}).items(), key=lambda x: -len(x[0])):
            if out.endswith(a) and len(out) > len(a) + 1:
                stem = out[:-len(a)]
                for formal, spoken in (table.get("verbs") or {}).values():
                    if stem == formal:
                        stem = spoken
                        break
                else:
                    if stem.endswith(tuple(table.get("vowel_stems") or ())):
                        return "", ""                            # می‌آید miyād: a word's, not a rule's
                out = stem + b
                break
        else:
            for a in sorted(("am", "i", "im"), key=len, reverse=True):
                if out.endswith(a):
                    stem = out[:-len(a)]
                    for formal, spoken in (table.get("verbs") or {}).values():
                        if stem == formal:
                            out = spoken + a
                            break
                    break
        if out != rest:
            return pre + out, "rule"
    return "", ""


def fa_spoken_after(prev_sound, word):
    """The spoken sound of a little word that leans on the word before it, said with it: (the word before's spoken
    end) or None.  است after a consonant -> -e (xub-e); را -> -o after a consonant (ketāb-o), -ro after a vowel
    (xune-ro): as Tehran says them (the brief wrote the two the other way round; every grammar of the colloquial gives
    کتابو and خونه‌رو)."""
    if not prev_sound:
        return None
    w = (word or "").strip()
    v = _ends_in_vowel(prev_sound)
    if w == "است" and not v:
        return "-e"
    if w == "را":
        return "-ro" if v else "-o"
    return None


# Japanese: a particle written は へ を is said わ え お (kana, as the reading line writes it)
JA_PARTICLES = {"は": "わ", "へ": "え", "を": "お"}


def ja_spoken(morphemes):
    """The spoken kana of a Japanese word from its morphemes [(surface, part of speech, dictionary form, reading)],
    or "" where it is said as written: only the particles は へ を (part of speech 助詞) change."""
    out, changed = "", False
    for surface, pos, _df, reading in morphemes:
        if pos and pos[0] == "助詞" and surface in JA_PARTICLES:
            out += JA_PARTICLES[surface]
            changed = True
        else:
            out += reading or surface
    return out if changed else ""


# Chinese: the citation tones written, the tone changes said
def _tone3(syl):
    return int(syl[-1]) if syl[-1:].isdigit() else 5


_ZH_USE = {}


def zh_in_use(char, sound):
    """Is `sound` a reading of `char` that pypinyin's own list of words uses at least twice?  Its heteronyms hold
    readings no word of today has (他 tuó, 是 tí, 她 jiě): kept off the popover; 的 dì (目的), 了 liǎo, 行 háng stay."""
    if not _ZH_USE:
        try:
            from pypinyin.constants import PHRASES_DICT          # noqa: E402
        except ImportError:
            return True
        for ph, pys in PHRASES_DICT.items():
            for ch, p in zip(ph, pys):
                if p:
                    _ZH_USE[(ch, p[0])] = _ZH_USE.get((ch, p[0]), 0) + 1
        _ZH_USE[("", "")] = 1
    return _ZH_USE.get((char, sound), 0) >= 2


def zh_tones(words):
    """[(written, spoken, alternatives)] for each word of `words` (the cut of the sentence): the pinyin in citation
    tones, the pinyin with the tone changes of 不 and 一 before a fourth tone and of a third tone before a third (said
    in pairs, word by word, from the left), "" where it is said as written; the heteronyms of a character standing
    alone as its alternatives."""
    from pypinyin import Style, pinyin
    from pypinyin.contrib.tone_convert import to_tone
    import words as wordcut                                      # noqa: E402
    chars = list("".join(words))
    # a0.8.5 (the seven points, Z1-Z5): the cut read through words.zh_syllables, as the word strip reads it
    got = wordcut.zh_syllables(list(words)) if words else ([], [])
    if got is None:
        return [("", "", []) for _w in words]
    han = [bool(re.match(r"[㐀-鿿〇]", c)) for c in chars]
    cit, more = [x if h else "" for x, h in zip(got[0], han)], got[1]
    # pypinyin's list of words writes some with the change said (一百 yìbǎi, 一样 yíyàng): the written line is
    # in citation tones, 一 yī and 不 bù wherever their tone is changed (the reader, 2026-12-18)
    for i, c in enumerate(chars):
        if c == "一" and cit[i] in ("yi2", "yi4"):
            cit[i] = "yi1"
        elif c == "不" and cit[i] == "bu2":
            cit[i] = "bu4"
    said = list(cit)
    # 一 in a counting (一二三, 十一) keeps yī; before 百, 千, 万 it changes like any other (一百 yìbǎi, 一万 yíwàn)
    nums = set("一二三四五六七八九十零两")
    for i, c in enumerate(chars):
        nxt = next((said[j] for j in range(i + 1, len(chars)) if said[j]), None) if i + 1 < len(chars) and han[i + 1] \
            else None
        if c == "不" and cit[i]:
            said[i] = "bu2" if nxt and _tone3(nxt) == 4 else "bu4"
        elif c == "一" and cit[i]:
            prev = chars[i - 1] if i else ""
            after = chars[i + 1] if i + 1 < len(chars) else ""
            if nxt is None or prev == "第" or after in nums:
                said[i] = "yi1"
            else:
                said[i] = "yi2" if _tone3(nxt) == 4 else "yi4"
    # a third tone before a third is said as a second, inside a word and across two words read together
    for i in range(len(chars) - 1):
        if said[i] and said[i + 1] and _tone3(said[i]) == 3 and _tone3(said[i + 1]) == 3:
            said[i] = said[i][:-1] + "2"

    def join(parts):
        out, lit = "", False
        for k, p in enumerate(parts):
            if p.startswith("\0"):                              # a figure or a Latin letter of the word, as written
                out += ("" if lit or not out else " ") + p[1:]
                lit = True
                continue
            p = to_tone(p)
            if lit:
                out += " "
            elif k and p[:1] in "aoeāáǎàōóǒòēéěè":
                out += "'"
            out += p
            lit = False
        return out

    def pieces(seq, lo, hi):
        """The word's syllables, and (a0.8.5) its figures and Latin letters where it mixes them with characters
        (1990年 `1990 nián`, 3个 `3 gè`): a word of them alone is the line's as_itself."""
        got = [x for x in seq[lo:hi] if x]
        if not got:
            return got
        out = []
        for j in range(lo, hi):
            c = unicodedata.normalize("NFKC", chars[j])
            if seq[j]:
                out.append(seq[j])
            elif not han[j] and c.isalnum():
                out.append("\0" + c)
        return out
    out, i = [], 0
    for w in words:
        n = len(w)
        written = join(pieces(cit, i, i + n))
        spoken = join(pieces(said, i, i + n))
        alts = list(more[len(out)]) if len(out) < len(more) else []   # the dictionary's toned reading (dōngxī)
        if n == 1 and han[i]:
            many = pinyin(w, style=Style.TONE, heteronym=True)
            # the tone change said is not another reading (不 bú before a fourth tone)
            alts = [x for x in (many[0] if many else []) if x not in (written, spoken) and zh_in_use(w, x)]
        out.append((written, spoken if spoken != written else "", alts))
        i += n
    return out


def ar_full_sound(cand):
    """One Farahidi candidate's sound IN FULL, with its case ending (kitābun, al-madrasatu), or "": the written form
    the Arabic line's popover gives beside the pausal one it shows."""
    s = vowelled_ar(unicodedata.normalize("NFC", cand.vocalized or ""))
    if s.startswith("ʾ"):
        s = s[1:]
    return s


def analyzer_choices(code, text, res):
    """{(start, end): {"sound", "how", "alts", "full"}} for the words of one sentence the Arabic analyzer read (`res`,
    an analyzer.Result): its contextual choice even where the candidates sound differently (the brief's A2: Farahidi's
    choice is taken, the others kept as alternatives), said at a pause, with the word in full (its case ending).  Only
    a word the sentence chose (CONTEXTUAL), and only a token of one word."""
    if code.split(".")[0] != "ar" or not res or not res.ok:
        return {}
    import analyzer                                              # noqa: E402
    out = {}
    for tok in res.tokens:
        sel = tok.selection
        if not sel or not sel.lemma or sel.lemma_status != analyzer.CONTEXTUAL:
            continue
        cands = [c for c in tok.candidates if c.lemma == sel.lemma] or list(tok.candidates)
        lemma_only = False
        if sel.analysis is not None and 0 <= sel.analysis < len(tok.candidates) \
                and tok.candidates[sel.analysis] in cands:
            # the analysis the sentence chose, first among its lemma's
            first = tok.candidates[sel.analysis]
            cands = [first] + [c for c in cands if c is not first]
        else:
            # a0.8.5 (TODOs/PROMPT-a0.8.5-seven-line-arabic.md, 6): Farahidi chooses the lemma only; among its
            # analyses, the person, voice and mood the sentence shows (lib/wordarabic.py rank_analyses)
            import wordarabic                                    # noqa: E402
            cands = wordarabic.rank_analyses(text, tok, cands)
            lemma_only = True
        others = [c for c in tok.candidates if c not in cands]
        sounds = [ar_candidate_sound(c) for c in cands]
        if not sounds or not sounds[0]:
            continue
        alts = []
        for c in cands[1:] + others:
            snd = ar_candidate_sound(c)
            if snd and snd != sounds[0] and snd not in [a["sound"] for a in alts]:
                alts.append({"sound": snd, "pos": (c.upos or "").lower(), "meaning": getattr(c, "gloss", "") or ""})
        full = ar_full_sound(cands[0])
        out[(tok.start, tok.end)] = {"sound": sounds[0], "how": HOW_ANALYZER, "alts": alts,
                                     "full": full if full and full != sounds[0] else ""}
        if lemma_only:
            out[(tok.start, tok.end)]["lemma_only"] = True        # its vowels are an order, not the analyzer's choice
    return out


# ---------------------------------------------------------------- a0.8.7: a Persian form's classical romanisation
#
# Wiktionary's conjugation tables give some forms only in the classical (Dari) romanisation: شنیده šunīda, ورزیده
# warzīda, شمرد šumurd, می‌ترسه mē-tarsa, داره dāra -- the yardstick's reader counted them wrong (about 35 of 600
# chunks).  The lemma's pronunciation is the Iranian one (lookup's `said`, from the IPA: šenidan).  So a form's sound
# is made modern where it is plainly classical: the long vowels ī ū ē ō are i u i u (and w is v); a past-stem form
# whose consonants are the past stem's takes the stem's modern vowels (šumurd -> šomord, šunīd- -> šenid-); and a
# final ه after a consonant is -e, as Tehran says it (dāra -> dāre; نه "na" kept).  A present-stem form is left to
# the first two (گیر is not گرفت).
RULE_FA_MODERN_FORM = True
RULE_FA_PRESENT_FROM_PAST = True          # a0.8.7, core's plain read row 49 (می‌افته: mi-ofte)
_FA_MACRONS = str.maketrans({"ī": "i", "ū": "u", "ē": "i", "ō": "u", "Ī": "I", "Ū": "U", "Ē": "I", "Ō": "U"})
_FA_V = set("aeiouāâ")
_FA_PREFIXES = ("nemi-", "nami-", "mi-", "me-", "na-", "ne-", "be-", "bi-", "bo-")


def _skeleton(s):
    return [(i, ch) for i, ch in enumerate(s) if ch not in _FA_V and ch not in "-' "]


def fa_modern(word, sound, lemma_said="", lemma_head=""):
    """`sound` of the Persian form `word`, its classical romanisation made the Iranian one (RULE_FA_MODERN_FORM)."""
    if not RULE_FA_MODERN_FORM or not sound:
        return sound
    s = sound
    classical = any(ch in s for ch in "īūēōĪŪĒŌ")
    if classical:
        s = s.translate(_FA_MACRONS)
        s = re.sub(r"(?<![aoā])w", "v", s)                      # warzīda: varzida
    if s.startswith("bi") and len(s) > 2 and s[2] not in _FA_V and (word or "").startswith("ب") \
            and not (word or "").startswith("بی"):
        s = "be" + s[2:]                                         # binōšad: the subjunctive's be-, benušad
    pre = next((p for p in _FA_PREFIXES if s.startswith(p)), "")
    rest = s[len(pre):]
    # the word must write the lemma's past stem (شنیده holds شنید; اومد, colloquial umad, does not hold آمد)
    written_stem = (lemma_head or "")[:-1] if (lemma_head or "").endswith("ن") else ""
    if lemma_said and lemma_said.endswith("an") and " " not in lemma_said and written_stem \
            and written_stem in (word or "").replace("\u200c", ""):
        past = lemma_said[:-2]
        pk, rk = _skeleton(past), _skeleton(rest)
        if len(pk) >= 2 and len(rk) >= len(pk) and [c for _i, c in rk[:len(pk)]] == [c for _i, c in pk]:
            span = rk[len(pk) - 1][0] + 1
            vowels = {ch for ch in rest[:span] if ch in _FA_V}
            # only where the span shows a classical short vowel (u for o, i for e): mi-baxšad's present stem and
            # its -ad match the past stem baxšid's consonants by chance, and its a says nothing classical
            if vowels <= {"a", "i", "u", "ā"} and vowels & {"i", "u"} and rest[:span] != past \
                    and any(a != b for a, b in zip(rest[:span], past) if a in "iu"):
                rest = past + rest[span:]                       # šumurd -> šomord; šunida -> šenida
    elif RULE_FA_PRESENT_FROM_PAST and pre and lemma_said and lemma_said.endswith("an") and \
            not re.search(r"[ ,']", rest + lemma_said):     # نه "nah or neh" is no verb's form; بلع's ' stays
        # a present stem the written past stem begins with, the past being it + ید or + اد (کشید, افتاد): the
        # present's consonants take the past's vowels (mē-afta: oft, mi-ofte).  + د alone is no rule (برد: bar)
        past = lemma_said[:-2]
        for suf, said_suf in (("ید", "id"), ("اد", "ād")):
            pres = written_stem[:-len(suf)] if written_stem.endswith(suf) else ""
            if len(pres) < 2 or not past.endswith(said_suf) or pres not in (word or "").replace("\u200c", ""):
                continue
            psaid = past[:-len(said_suf)]
            pk, rk = _skeleton(psaid), _skeleton(rest)
            if len(pk) >= 2 and len(rk) >= len(pk) and [c for _i, c in rk[:len(pk)]] == [c for _i, c in pk]:
                span = rk[len(pk) - 1][0] + 1
                was = [ch for ch in rest[:span] if ch in _FA_V]
                if not any(v in "eo" and n == "a" for v, n in zip(was, [ch for ch in psaid if ch in _FA_V])):
                    rest = psaid + rest[span:]                  # mē-afta: ofta; mē-kaša: keša; mi-resad stays
            break
    s = pre + rest
    w = re.sub(r"[\W_]+$", "", (word or "").replace("\u200c", ""))   # می‌افته. : the stop is no letter
    if w.endswith("ه") and not w.endswith("اه") and w != "نه" and len(s) >= 2 and s.endswith("a") \
            and s[-2] not in _FA_V and s[-2] != "-":
        s = s[:-1] + "e"                                         # dāra, mi-tarsa, šenida: -e
    return s
