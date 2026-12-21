# SPDX-License-Identifier: GPL-3.0-or-later
"""NAMES READ FROM THE OTHER SIDE (a0.8.5, TODOs/PROMPT-a0.8.5-seven-line-persian-sounds.md, Part 2): the last
thing the Words door's transliteration line tries for a word nothing else reads, in Arabic and Persian.

A word the dictionary, the rules and the hand lists leave a gap is read as a NAME when its consonants are those of a
capitalised word of a translation of the sentence written in Latin letters (the card's own translation, any
language: fa-it has the names in Italian; and the English between the two sides of a bridged pair): its sound from
its own letters (the long vowels they write), the short vowels the letters do not write taken from the Latin
spelling between the same consonants. A GUESS, marked so (wordgen.mark_guess): the consonants are right by the
match; the vowels are the other language's spelling, often wrong in length or quality (Persian *tām* for Tom is the
Persian spelling's, not English's).

The order of the line for such a word (wordgen.sentence_tokens for Persian, wordarabic.gap_sound for Arabic): the
dictionary, the rules (the affix table, the spelling variants), the hand list of names (`line.names` in the
language's lookup.json), then a list of sounds where the language has one (Persian's KaamelDict: wordgen.list_sound,
asked in wordgen.word_choice, THE ONE PATH; Arabic has none) -- and only then `name_guess`.

Each language's letters are in its own table (`LETTERS`, `CLASS`, `VOWELS`); the logic is one."""
import re

RULE_NAMES_OTHER_SIDE = True    # a gap read as a name from a translation in Latin letters, any language
RULE_NAMES_FA = True            # Persian too (its own letters, its hand list)

GUESS_NAME = "a name, read from its letters"

# the sound of each consonant letter, in the line's notation
LETTERS = {
    "ar": {"ب": "b", "ت": "t", "ث": "ṯ", "ج": "j", "ح": "ḥ", "خ": "ḫ", "د": "d", "ذ": "ḏ", "ر": "r", "ز": "z",
           "س": "s", "ش": "š", "ص": "ṣ", "ض": "ḍ", "ط": "ṭ", "ظ": "ẓ", "ع": "ʿ", "غ": "ġ", "ف": "f", "ق": "q",
           "ك": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h", "ء": "ʾ", "ؤ": "ʾ", "ئ": "ʾ"},
    "fa": {"ب": "b", "پ": "p", "ت": "t", "ث": "s", "ج": "j", "چ": "č", "ح": "h", "خ": "x", "د": "d", "ذ": "z",
           "ر": "r", "ز": "z", "ژ": "ž", "س": "s", "ش": "š", "ص": "s", "ض": "z", "ط": "t", "ظ": "z", "ع": "'",
           "غ": "q", "ف": "f", "ق": "q", "ک": "k", "ك": "k", "گ": "g", "ل": "l", "م": "m", "ن": "n", "ه": "h",
           "ء": "'", "ؤ": "'", "ئ": "'"},
}
# the class of each consonant letter for the match with the Latin spelling (a letter not here is a vowel letter or
# one the Latin spelling rarely writes: alef, waw, yeh, heh, ain, hamza -- left out on both sides)
CLASS = {
    "ar": {"ب": "b", "ت": "t", "ث": "t", "ج": "j", "خ": "k", "د": "d", "ذ": "d", "ر": "r", "ز": "z", "س": "s",
           "ش": "s", "ص": "s", "ض": "d", "ط": "t", "ظ": "z", "غ": "g", "ف": "f", "ق": "k", "ك": "k", "ل": "l",
           "م": "m", "ن": "n"},
    "fa": {"ب": "b", "پ": "p", "ت": "t", "ث": "s", "ج": "j", "چ": "c", "خ": "k", "د": "d", "ذ": "z", "ر": "r",
           "ز": "z", "ژ": "j", "س": "s", "ش": "s", "ص": "s", "ض": "z", "ط": "t", "ظ": "z", "غ": "g", "ف": "f",
           "ق": "k", "ک": "k", "ك": "k", "گ": "g", "ل": "l", "م": "m", "ن": "n"},
}
# what each Latin spelling may be, in those classes (digraphs first); a letter not here is not matched (vowels, h,
# w, y, v: the other script writes them with its vowel letters, or not at all)
_LATIN = [("sch", "s"), ("sh", "s"), ("ch", "[cks]"), ("ph", "f"), ("th", "[tsd]"), ("kh", "k"), ("gh", "[gk]"),
          ("ck", "k"), ("qu", "k"), ("dj", "j"), ("dh", "[dz]"), ("zh", "j"), ("x", "ks"), ("b", "b"), ("d", "d"),
          ("f", "f"), ("k", "k"), ("l", "l"), ("m", "m"), ("n", "n"), ("r", "r"), ("t", "t"), ("s", "[sz]"),
          ("z", "[zs]"), ("c", "[kcs]"), ("g", "[gjk]"), ("j", "[jz]?"), ("q", "k")]
_LATIN_P = {"ar": "b", "fa": "p"}           # Arabic writes p with ب
# the short vowel the Latin spelling gives, in the line's vowels (Arabic has three, Persian a e o)
VOWELS = {"ar": {"a": "a", "e": "i", "i": "i", "o": "u", "u": "u", "y": "i"},
          "fa": {"a": "a", "e": "e", "i": "e", "o": "o", "u": "o", "y": "e"}}
_LINE_VOWELS = set("aeiouāīūēō")
_HARAKAT = re.compile("[\u064b-\u065f\u0670\u0640]")
_EN_COMMON = set("""i you he she it we they the a an this that these those my your his her our their what who where
when why how is are was were do does did can could will would shall should may might must have has had there here
please let don't i'm it's that's there's he's she's we're they're you're not no yes all some one two three
mother father io tu lui lei noi voi loro il lo la le gli un una uno che chi come dove quando perché non sì
questo questa quello quella mio mia tuo tua suo sua è sono era ho hai ha abbiamo avete hanno c'è ci""".split())


def _code(code):
    c = (code or "").split(".")[0].split("-")[0]
    return c if c in LETTERS else ""


def plain(word):
    return _HARAKAT.sub("", word or "").replace("\u200c", "")


def skeleton(code, p):
    """The word's consonants as classes (CLASS), a doubled one once."""
    cl = CLASS[_code(code)]
    return "".join(cl.get(ch, "") for ch in re.sub(r"(.)\1", r"\1", plain(p)))


def latin_pattern(code, word):
    """A regular expression of the consonant classes a Latin spelling may be (Tom: t m; Charles: [cks] r l [sz])."""
    w = re.sub(r"(.)\1", r"\1", word.lower())
    out, k = [], 0
    while k < len(w):
        for a, b in _LATIN:
            if w.startswith(a, k):
                out.append(b if a != "p" else _LATIN_P[_code(code)])
                k += len(a)
                break
        else:
            if w[k] == "p":
                out.append(_LATIN_P[_code(code)])
            k += 1
    pat = "".join(out)
    return pat


def capitals(other):
    """The capitalised words of the other side that may be names: a capital at the start of a sentence proves nothing
    by itself, so such a word counts only when it is no ordinary word."""
    text = other or ""
    out = []
    for m in re.finditer(r"[^\W\d_][\w'’]*", text):
        w = re.sub(r"['’]s?$", "", m.group(0))                 # Marco's, Jesus': the name (the integration, a0.8.5)
        if not w[:1].isupper() or not re.match(r"[A-Za-zÀ-ÿ]", w):
            continue
        before = text[:m.start()].rstrip(" \"'«“(")
        first = not before or before[-1] in ".!?:"
        if first and w.lower() in _EN_COMMON:
            continue
        if w.lower() in _EN_COMMON and w != "I":
            continue
        if w == "I":
            continue
        out.append(w)
    return out


def matches(code, word, other):
    """The capitalised words of `other` whose consonants are the word's (the guard: they must agree, two at least)."""
    sk = skeleton(code, word)
    if len(sk) < 2:
        return []
    got = []
    for w in capitals(other):
        pat = latin_pattern(code, w)
        if pat and re.fullmatch(pat, sk):
            got.append(w)
    return got


def latin_tokens(code, word):
    """(the vowels before the first consonant, [(class pattern, the vowels after it)]) of a Latin spelling: one token
    for each consonant the other script writes (h, w, y, v left out: its vowel letters say them, or nothing)."""
    w = re.sub(r"(.)\1", r"\1", word.lower())
    toks, lead, k = [], "", 0
    while k < len(w):
        for a, b in _LATIN:
            if w.startswith(a, k):
                if a == "x":
                    toks += [["k", ""], ["s", ""]]
                else:
                    toks.append([b if a != "p" else _LATIN_P[_code(code)], ""])
                k += len(a)
                break
        else:
            ch = w[k]
            if ch == "p":
                toks.append([_LATIN_P[_code(code)], ""])
            elif ch in "aeiouyàèéìòù":
                v = {"à": "a", "è": "e", "é": "e", "ì": "i", "ò": "o", "ù": "u"}.get(ch, ch)
                if toks:
                    toks[-1][1] += v
                else:
                    lead += v
            k += 1
    if len(toks) >= 2 and not toks[-1][1] and toks[-2][1] == "e" and toks[-1][0].startswith("[sz"):
        toks[-2][1] = ""                                         # James, Charles: the e of a final -es is not said
    return lead, [tuple(t) for t in toks]


_VOWEL_LETTERS = set("اآأإوؤیيىة")


def sound_of(code, p, latin=""):
    """A name's sound: its letters' (the long vowels they write; LETTERS), and the short vowels they do not write
    taken from the Latin spelling consonant by consonant (هرمیون «Hermione»: hermyun; کریمو «Karimo»: karīmū).
    Where the consonants do not line up one for one, no short vowel is added."""
    c = _code(code)
    L, cl, vm = LETTERS[c], CLASS[c], VOWELS[c]
    lead, toks = latin_tokens(code, latin) if latin else ("", [])
    p = re.sub(r"(.)\1", r"\1", p)
    nclass = sum(1 for ch in p if ch in cl)
    align = bool(toks) and nclass == len(toks)
    out, n, t, vow_last = "", len(p), 0, ""
    for k, ch in enumerate(p):
        prev = out[-1:] if out else ""
        nxt = p[k + 1] if k + 1 < n else ""
        if ch in "اى":
            out += ("ā" if k else (vm.get(lead[:1], "a") if c == "fa" and lead else "a"))
        elif ch in "أإ":
            out += "a" if ch == "أ" else ("i" if c == "ar" else "e")
        elif ch == "آ":
            out += "ā"
        elif ch == "و":
            if c == "fa" and k == n - 1 and k:
                out += "o" if latin.lower().endswith("o") else "u"     # شیکاگو «Chicago» šikāgo
            elif c == "fa":
                out += "v" if (k == 0 or (nxt and nxt in "اآیيو") or prev in "āūiu") else (
                    "o" if vow_last[:1] == "o" else "u")                   # بوستون «Boston» boston
            else:
                out += "w" if (k == 0 or (nxt and nxt in "اىيو") or prev in "āū") else "ū"
        elif ch in "یي":
            if c == "fa":
                out += "y" if (k == 0 or (nxt and nxt in "اآوه") or prev in "āūiu") else "i"
            else:
                out += "y" if (k == 0 or (nxt and nxt in "اىوة") or prev in "āū") else "ī"
        elif ch == "ة":
            out += "a"
        elif ch == "ه" and c == "fa" and k == n - 1 and k:
            out += "e"                                           # Persian's final heh: the vowel e
        elif ch == "ع" and c == "fa" and k == 0:
            continue
        else:
            if align and ch in cl and t == 0 and lead and out and out[-1] not in _LINE_VOWELS:
                out += vm.get(lead[0], lead[0])                  # «Hermione»: the e after the h
            out += L.get(ch, "")
            if align and ch in cl:
                vow = toks[t][1] if t < len(toks) else ""
                t += 1
                vow_last = vow
                if vow and nxt and nxt not in _VOWEL_LETTERS and not (c == "fa" and nxt == "ه" and k + 1 == n - 1):
                    out += vm.get(vow[0], vow[0])
    return out


def letters_sound(code, p, latin=""):
    """A name's sound from its letters alone (no short vowel), and `latin`'s final o for Persian's final و."""
    return sound_of(code, p, "") if not latin else sound_of(code, p, latin)


def listed(code, word, names):
    """The sound of a name of the language's hand list (`line.names`), or ""."""
    p = plain(word)
    return names.get(p, "") if names else ""


def name_guess(code, word, other):
    """A gap read as a name of the other side (`other`: the sentence's translations in Latin letters, joined):
    its sound (letters_sound + with_vowels), or "". Never a word with fewer than two consonants, nor one whose
    consonants no capitalised word there has."""
    c = _code(code)
    if not (RULE_NAMES_OTHER_SIDE and c and other) or (c == "fa" and not RULE_NAMES_FA):
        return ""
    p = plain(word)
    pre = ""
    if c == "ar":
        for a, s in (("و", "wa-"), ("ب", "bi-"), ("ل", "li-")):
            if len(p) > 4 and p.startswith(a) and not matches(code, p, other) and matches(code, p[1:], other):
                pre, p = s, p[1:]
                break
    got = matches(code, p, other)
    if not got:
        return ""
    snd = sound_of(code, p, got[0])
    return pre + snd if snd and any(ch in _LINE_VOWELS for ch in snd) else ""


def other_side(dst, origin=None):
    """The translations of a sentence written in Latin letters, joined: the card's own (`dst`) where it is, and the
    English between the two sides of a bridged pair (`origin.mid`)."""
    import json
    out = []
    if dst and re.search(r"[A-Za-z]", dst) and not re.search(r"[\u0600-\u06ff\u0400-\u04ff\u3040-\u9fff]", dst):
        out.append(dst)
    o = origin
    if isinstance(o, str):
        try:
            o = json.loads(o or "{}")
        except ValueError:
            o = {}
    mid = (o or {}).get("mid") if isinstance(o, dict) else None
    if mid and mid not in out and re.search(r"[A-Za-z]", mid):
        out.append(mid)
    return " | ".join(out)


# ---------------------------------------------------------------- a list's sound against the name of the other side
# (a0.8.5, more Persian sounds): where a list of sounds (KaamelDict) holds the word as written and the other side shows
# a name its consonants agree with, the list often holds ANOTHER Persian word written the same (کلی kolli "general"
# for Kelly, لری lori for Larry, دنا denā for Dana). Of 150 such words of the owner's pack read by a reader, the
# list's sound was wrong 36 times in 57 where its vowels disagree with the name's, 20 in 93 where they agree: the
# vowels decide (wordgen.list_or_name).
_P_CLASS = {"a": "A", "ā": "A", "e": "E", "i": "E", "o": "O", "u": "O"}
_L_CLASS = {"a": "A", "e": "E", "i": "E", "y": "E", "o": "O", "u": "O"}


def sound_vowels(sound):
    """The vowel classes of a line's sound, in order (A: a ā; E: e i ey; O: o u ow), its ezafe left out."""
    s = re.sub(r"-(y?e)$", "", (sound or "").lower()).replace("'", "").replace("-", "")
    out, prev = [], False
    for i, ch in enumerate(s):
        if ch in _P_CLASS:
            if not prev:
                out.append(_P_CLASS[ch])
            prev = True
        elif ch in "yw" and prev and (i + 1 == len(s) or s[i + 1] not in _P_CLASS):
            continue                                         # ey, ay, ow: one vowel
        else:
            prev = False
    return out


def latin_vowels(name):
    """The vowel classes of a Latin spelling, in order: a silent final e left out, a y a vowel only after a letter."""
    w = (name or "").lower()
    if len(w) > 3:
        w = re.sub(r"(?<=[^aeiouy])e$", "", w)
    w = re.sub(r"^y(?=[aeiou])", "", w)
    out, prev = [], False
    for i, ch in enumerate(w):
        v = ch in "aeiou" or (ch == "y" and i > 0 and (i + 1 == len(w) or w[i + 1] not in "aeiou"))
        if v:
            if not prev:
                out.append(_L_CLASS[ch])
            prev = True
        else:
            prev = False
    return out


def vowels_agree(sound, name):
    """Whether a sound's vowels can be the name's: the name's in order among the sound's (Persian adds a vowel to
    break a cluster: ferānsis, estil), the first the same where the name begins with a vowel."""
    p, n = sound_vowels(sound), latin_vowels(name)
    if not n:
        return True
    if (name or "")[:1].lower() in "aeiou" and p[:1] != n[:1]:
        return False
    it = iter(p)
    return all(any(x == y for y in it) for x in n)


def name_of(code, word, other):
    """The other side's name the word's consonants agree with (the name guess's), or ""."""
    got = matches(code, plain(word), other) if other else []
    return got[0] if got else ""
