# SPDX-License-Identifier: GPL-3.0-or-later
"""The English sound line (a0.8.7, English as the text): docs/lang/en.md §Transliteration.

IPA in the house style (General American, every written r said, g and r the ordinary letters, no length, no syllable
dots, a stress mark on every word of more than one syllable and none on one), lower case, no punctuation, the
function words of en.md's closed list weak in running text, the endings as they are said.

Where a word's sound comes from, in order (`word`):
  1. the form's own IPA in en.db's form table, where the analyzer's tag says the word is inflected (read, VBD: rɛd);
  2. the word's own entry, the one whose part of speech is the analyzer's (record NOUN ˈrɛkərd, VERB rɪˈkɔrd);
  3. its lemma's sound and the regular ending's (-s s/z/ɪz, -ed t/d/ɪd, -ing ɪŋ, -er ər, -est ɪst, 's);
  4. else nothing: the word is left out of the line and counted (`unread`), never guessed from its letters.
en.db holds one IPA per entry, chosen at the build General-American first (lib/lang/en.ipa.json, lib/getdict.py
_ipa: a sound tagged General-American, else one not wholly in the avoided registers); where the one left is a
British romanisation (əʊ, ɒ, ː, a centring diphthong) `house` makes it General American mechanically."""
import re
import unicodedata

RULE_EN_SOUND_LINE = True

# docs/lang/en.md rule 3, its closed list: the function words written weak in a sentence (and an, the a before a
# vowel, as the is ði there: the list's own word in its other spelling)
WEAK = {"the": "ðə", "a": "ə", "an": "ən", "to": "tə", "of": "əv", "and": "ən", "for": "fər", "was": "wəz", "are": "ər",
        "can": "kən", "you": "jə"}
_VOWELS = "iɪeɛæɑɔʊuʌəao"
_ALLOWED = set("pbtdkgfvθðszʃʒhmnŋlrwj" + _VOWELS + "ˈˌ ·")   # · a syllable dot, kept until the stress
_SIBILANT = ("s", "z", "ʃ", "ʒ", "tʃ", "dʒ")
_VOICELESS = ("p", "t", "k", "f", "θ", "s", "ʃ", "tʃ")
_INFLECTED = {"VBD", "VBN", "VBZ", "VBG", "NNS", "NNPS", "JJR", "JJS", "RBR", "RBS"}
_POS = {"NOUN": ("noun",), "VERB": ("verb",), "AUX": ("verb",), "ADJ": ("adj",), "ADV": ("adv",),
        "PRON": ("pron", "det"), "DET": ("det", "article"), "ADP": ("prep", "adv"), "CCONJ": ("conj",),
        "SCONJ": ("conj",), "PROPN": ("name", "noun"), "PART": ("particle", "adv", "prep"), "INTJ": ("intj",),
        "NUM": ("num",)}
_AVOID = {"archaic", "obsolete", "nonstandard", "dialectal", "misspelling", "colloquial", "rare", "alternative",
          "dated", "poetic", "eye-dialect", "pronunciation-spelling", "informal", "uncommon"}
_WORD = re.compile(r"[A-Za-zÀ-ÿ0-9]+(?:[-'’][A-Za-zÀ-ÿ0-9]+)*(?:(?<=[sS])['’](?![A-Za-z]))?")
_memo = {}


def _conn():
    import lookup
    return lookup._conn("en")


# --------------------------------------------------------------------- the house style
def syllables(s):
    return len(re.findall("[%s]+" % _VOWELS, s or ""))


def _stressed(s):
    """No mark on one syllable; a mark at the start of a longer word that has none (the ending made it two)."""
    s = s.strip()
    n = syllables(s)
    s = s.replace("·", "")
    if n <= 1:
        return s.replace("ˈ", "").replace("ˌ", "")
    return s if "ˈ" in s else "ˈ" + s.lstrip("ˌ")


def house(ipa, spelling=""):
    """Wiktionary's IPA (`/…/`, else `[…]`) in en.md's house style; `spelling` is the word as written (a British
    centring diphthong takes the r the spelling writes; the flap is t, or d where the spelling writes d and no t)."""
    m = re.search(r"/([^/]+)/", ipa or "") or re.search(r"\[([^\]]+)\]", ipa or "")
    s = (m.group(1) if m else (ipa or "")).strip()
    s = s.split(",")[0].strip()
    s = s.replace("(ɹ)", "ɹ").replace("(r)", "ɹ")
    s = re.sub(r"\([^)]*\)", "", s)
    sp = (spelling or "").lower()
    for a, b in (("͡", ""), ("‿", ""), (".", "·"), ("ˈ", "·ˈ"), ("ˌ", "·ˌ"), ("ɹ", "r"), ("ɡ", "g"), ("ɚ", "ər"), ("ɝ", "ər"), ("ɜːr", "ər"),
                 ("ɜr", "ər"), ("ɜː", "ər"), ("ɜ", "ər"), ("əʊ", "oʊ"), ("ɒ", "ɑ"), ("ɐ", "ə"), ("ɫ", "l"),
                 ("ʔ", "t"), ("ɨ", "ɪ"), ("ʍ", "w"), ("ɵ", "oʊ"), ("ɘ", "ə"), ("ʉ", "u"), ("ᵻ", "ɪ"), ("ɑɪ", "aɪ"),
                 ("ɑʊ", "aʊ"), ("ɛɪ", "eɪ"), ("ʌɪ", "aɪ"), ("ɔɪ", "ɔɪ")):
        s = s.replace(a, b)
    s = s.replace("ɾ", "d" if ("d" in sp and "t" not in sp) else "t")
    s = re.sub("([nlm])[\u0329\u030d]", r"ə\1", s)              # button ˈbʌtn̩: ˈbʌtən
    s = s.replace("əən", "ən").replace("əəl", "əl").replace("əəm", "əm")
    s = s.replace("ː", "")
    for v in ("ɛə", "eə", "ɪə", "ʊə"):                         # hair hɛə(ɹ), they're ðɛə: hɛr, ðɛr
        tgt = {"ɛə": "ɛ", "eə": "ɛ", "ɪə": "ɪ", "ʊə": "ʊ"}[v]
        s = s.replace(v + "r", tgt + "r")
        s = s.replace(v, tgt + "r" if "r" in sp else tgt + "ə")
    s = re.sub("e(?!ɪ)", "ɛ", s)
    s = re.sub("o(?=r)", "ɔ", s)
    s = re.sub("o(?!ʊ)", "oʊ", s)
    s = re.sub("a(?![ɪʊ])", "æ", s)
    s = "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")
    s = "".join(ch for ch in s.lower() if ch in _ALLOWED)
    return " ".join(_stressed(p) for p in s.split())


# --------------------------------------------------------------------- one word
def _rows_entry(key):
    try:
        return _conn().execute("SELECT pos, ipa FROM entry WHERE headword = ? AND ipa != '' ORDER BY id",
                               (key,)).fetchall()
    except Exception:                                           # noqa: BLE001  no dictionary: nothing to say
        return []


def _rows_form(key):
    try:
        return _conn().execute("SELECT f.note, f.ipa, e.headword FROM form f JOIN entry e ON e.id = f.entry_id "
                               "WHERE f.form = ? AND f.ipa != ''", (key,)).fetchall()
    except Exception:                                           # noqa: BLE001
        return []


def _note_ok(note):
    return not (set(re.split(r"[ ,]+", note or "")) & _AVOID)


def _variants(w):
    out = [w]
    for x in (w.lower(), w[:1].upper() + w[1:].lower()):
        if x not in out:
            out.append(x)
    return out


def _entry_sound(w, upos=None):
    for key in _variants(w):
        rows = _rows_entry(key)
        if not rows:
            continue
        want = _POS.get(upos or "", ())
        pick = next((r for r in rows if r[0] in want), None) if want else None
        return house((pick or rows[0])[1], w)
    return ""


def _form_sound(w, tag=None, lemma=None):
    want = {"VBD": "past", "VBN": "past", "VBZ": "third-person", "VBG": "present", "NNS": "plural",
            "NNPS": "plural", "JJR": "comparative", "JJS": "superlative", "RBR": "comparative",
            "RBS": "superlative"}.get(tag or "", "")
    for key in _variants(w):
        rows = [r for r in _rows_form(key) if _note_ok(r[0])]
        if lemma:
            rows = [r for r in rows if r[2].lower() == lemma.lower()] or rows
        if want:
            rows = [r for r in rows if want in (r[0] or "")] or rows
        if rows:
            return house(rows[0][1], w)
    return ""


def _s_end(base):
    b = base.replace("ˈ", "").replace("ˌ", "")
    if b.endswith(_SIBILANT):
        return _stressed(base + "ɪz")
    return base + ("s" if b.endswith(_VOICELESS) else "z")


def _ed_end(base):
    b = base.replace("ˈ", "").replace("ˌ", "")
    if b.endswith(("t", "d")):
        return _stressed(base + "ɪd")
    return base + ("t" if b.endswith(_VOICELESS) else "d")


def _ending(w, tag, lemma, upos):
    """The lemma's sound and the regular ending's; with no tag, the regular endings the spelling shows."""
    lw = w.lower()
    tries = []
    if lemma and lemma.lower() != lw:
        tries.append((lemma, tag))
    if not tag:
        for cut, t in ((3, "VBG"), (2, "VBD"), (1, "VBD"), (2, "NNS"), (1, "NNS"), (2, "JJR"), (3, "JJS")):
            suf = {"VBG": "ing", "VBD": "ed", "NNS": "es" if cut == 2 else "s", "JJR": "er", "JJS": "est"}[t]
            if t == "VBD" and cut == 1:
                suf = "d"
            if lw.endswith(suf) and len(lw) > len(suf) + 1:
                tries.append((w[:-cut], t))
                if t in ("VBG", "VBD", "JJR", "JJS"):
                    tries.append((w[:-cut] + "e", t))              # making: make; saved: save
    for base_word, t in tries:
        suf = {"VBD": ("ed", "d"), "VBN": ("ed", "d"), "VBZ": ("s",), "NNS": ("s",), "NNPS": ("s",),
               "VBG": ("ing",), "JJR": ("er", "r"), "RBR": ("er", "r"), "JJS": ("est", "st"),
               "RBS": ("est", "st")}.get(t or "", ())
        if not suf or not lw.endswith(suf):
            continue                                            # went, children: no regular ending to add
        base = _entry_sound(base_word, upos if t == tag else None)
        if not base:
            continue
        if t in ("VBD", "VBN"):
            return _ed_end(base)
        if t in ("VBZ", "NNS", "NNPS"):
            return _s_end(base)
        if t == "VBG":
            return _stressed(base + "ɪŋ")
        if t in ("JJR", "RBR"):
            return _stressed(base + "ər")
        return _stressed(base + "ɪst")
    return ""


def word(w, upos=None, tag=None, lemma=None):
    """(the sound, how: "form" | "entry" | "ending" | "parts" | "unknown") of one written word."""
    w = (w or "").replace("’", "'").strip()
    key = (w, upos, tag, lemma)
    if key in _memo:
        return _memo[key]
    got = ("", "unknown")
    if not w or not re.search("[A-Za-zÀ-ÿ]", w):
        got = ("", "unknown")
    elif tag in _INFLECTED and _form_sound(w, tag, lemma):
        got = (_form_sound(w, tag, lemma), "form")
    elif _entry_sound(w, upos):
        got = (_entry_sound(w, upos), "entry")
    elif re.search(r"'s$", w, re.I) and word(w[:-2])[0]:
        got = (_s_end(word(w[:-2])[0]), "ending")               # Harry's
    elif w.endswith("s'") and word(w[:-1])[0]:
        got = (word(w[:-1])[0], "ending")                      # the boys'
    elif _form_sound(w):
        got = (_form_sound(w), "form")
    elif _ending(w, tag, lemma, upos):
        got = (_ending(w, tag, lemma, upos), "ending")
    elif "-" in w.strip("-"):
        ps = [word(p)[0] for p in w.split("-") if p]
        if ps and all(ps):
            got = ("".join(ps), "parts")
    _memo[key] = got
    return got


def head(lemma):
    """A vocabulary head's sound (a phrasal verb word by word, strong): '' where a word of it has none."""
    ps = [word(p)[0] for p in (lemma or "").split()]
    return " ".join(ps) if ps and all(ps) else ""


def parts(lemma):
    """A verb's three principal parts with their sounds, [(plain, sound), (past, sound), (p.p., sound)] (a phrasal
    verb's particles carried on each); [] where the dictionary gives the verb no past."""
    words = (lemma or "").split()
    if not words:
        return []
    verb, rest = words[0], words[1:]
    try:
        rows = _conn().execute("SELECT f.form, f.note FROM form f JOIN entry e ON e.id = f.entry_id "
                               "WHERE e.headword = ? AND e.pos = 'verb'", (verb,)).fetchall()
    except Exception:                                           # noqa: BLE001
        rows = []
    rows = [(f, n or "") for f, n in rows if _note_ok(n) and " " not in f]

    def pick(pp):
        got = [f for f, n in rows if "past" in n and (("participle" in n) == pp)]
        regular = [f for f in got if f in (verb + "ed", verb + "d")]
        return (regular or got or [""])[0]

    past, pp = pick(False), pick(True)
    if not past:
        return []
    pp = pp or past
    tail = " ".join(head(x) or "" for x in rest)
    out = []
    for f, tag in ((verb, "VB"), (past, "VBD"), (pp, "VBN")):
        snd = word(f, "VERB", tag, verb)[0]
        if not snd or (rest and not tail):
            return []
        out.append((" ".join([f] + rest), " ".join([snd] + ([tail] if tail else []))))
    return out


# --------------------------------------------------------------------- the line
def _tokens_of(analysis):
    out = []
    for t in getattr(analysis, "tokens", ()) or ():
        for w in t.words or ():
            out.append((t.start, t.end, w.upos, w.native, w.lemma))
            break
    return out


def line(text, analysis=None, analyzer=True):
    """{"tr", "words": [{"at", "end", "w", "sound", "how", "source", "sure"}], "unread"} of an English text (a
    sentence or a chunk).  `analysis`: the analyzer's Result of `text`, False for none, None to ask the analyzer
    where this computer has it (and `analyzer` is not False)."""
    text = text or ""
    if analysis is None and analyzer is not False:
        try:
            import analyzer as A
            analysis = A.analyze("en", text) if A.available("en") else False
        except Exception:                                       # noqa: BLE001  a reading is a help, never a fault
            analysis = False
    toks = _tokens_of(analysis) if analysis else []
    found = list(_WORD.finditer(text))
    words = []
    for k, m in enumerate(found):
        at, end, w = m.start(), m.end(), m.group(0)
        inside = [t for t in toks if at <= t[0] < end]
        upos = tag = lemma = None
        if len(inside) == 1 and inside[0][1] == end:
            _a, _e, upos, tag, lemma = inside[0]
        elif inside:
            upos = inside[0][2]
        low = w.lower().replace("’", "'")
        snd, how = word(w, upos, tag, lemma)
        if RULE_EN_SOUND_LINE and low in WEAK and not (low == "can" and upos in ("NOUN", "VERB")):
            after = text[end:]
            last = not re.search("[A-Za-zÀ-ÿ0-9]", after) or re.match(r"\s*[.?!,;:)\]”\"]", after)
            if not last:
                snd, how = WEAK[low], "weak"
        words.append({"at": at, "end": end, "w": w, "sound": snd, "how": how,
                      "source": "dictionary" if snd else "", "sure": bool(snd)})
    for k, x in enumerate(words):                               # the before a vowel: ði
        if x["how"] == "weak" and x["w"].lower() == "the" and k + 1 < len(words):
            nxt = words[k + 1]["sound"].lstrip("ˈˌ")
            if nxt[:1] and nxt[:1] in _VOWELS:
                x["sound"] = "ði"
    return {"tr": " ".join(x["sound"] for x in words if x["sound"]), "words": words,
            "unread": sum(1 for x in words if not x["sound"])}
