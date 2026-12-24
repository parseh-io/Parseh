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
import os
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
# a0.8.7: NUMBERS, said the usual way (cardinals; a year 1100-2099 in pairs, 1905 nineteen oh five, 2005 two
# thousand five, 2017 twenty seventeen; ordinals 1st 2nd 21st; decimals digit by digit after "point"; a range 75–120
# "seventy-five to one hundred twenty"; 31% "percent"), from this table: the number words are a closed set, said
# the same with or without a dictionary.  A UNIT abbreviation directly after a number (15 m, 15m, 30 mg/L) is said as
# its word, plural unless the number is 1, a second one after a slash "per" it; anywhere else it is the word it is.
RULE_EN_NUMBERS = True
_NUM_SOUND = {"zero": "ˈzɪroʊ", "one": "wʌn", "two": "tu", "three": "θri", "four": "fɔr", "five": "faɪv",
              "six": "sɪks", "seven": "ˈsɛvən", "eight": "eɪt", "nine": "naɪn", "ten": "tɛn", "eleven": "ɪˈlɛvən",
              "twelve": "twɛlv", "thirteen": "θərˈtin", "fourteen": "fɔrˈtin", "fifteen": "fɪfˈtin",
              "sixteen": "sɪksˈtin", "seventeen": "sɛvənˈtin", "eighteen": "eɪˈtin", "nineteen": "naɪnˈtin",
              "twenty": "ˈtwɛnti", "thirty": "ˈθərti", "forty": "ˈfɔrti", "fifty": "ˈfɪfti", "sixty": "ˈsɪksti",
              "seventy": "ˈsɛvənti", "eighty": "ˈeɪti", "ninety": "ˈnaɪnti", "hundred": "ˈhʌndrəd",
              "thousand": "ˈθaʊzənd", "million": "ˈmɪljən", "billion": "ˈbɪljən", "point": "pɔɪnt", "oh": "oʊ",
              "to": "tu", "percent": "pərˈsɛnt", "per": "pər"}
_ORD_SOUND = {"one": "fərst", "two": "ˈsɛkənd", "three": "θərd", "five": "fɪfθ", "eight": "eɪtθ", "nine": "naɪnθ",
              "twelve": "twɛlfθ"}
_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
         "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_UNITS = {"km": "kilometer", "cm": "centimeter", "mm": "millimeter", "m": "meter", "kg": "kilogram", "g": "gram",
          "mg": "milligram", "L": "liter", "l": "liter", "mL": "milliliter", "ml": "milliliter", "ha": "hectare",
          "mi": "mile", "ft": "foot", "lb": "pound", "oz": "ounce", "h": "hour", "min": "minute", "yr": "year"}
_UNITS["Mg"] = "megagram"
_PLURAL = {"foot": "feet"}
# a number after one of these is a reference, its dash no range: Figure 7–22 "seven twenty-two"
_REFERENCES = {"figure", "fig", "equation", "eq", "example", "table", "chapter", "section", "problem", "appendix",
               "exercise", "step", "plate", "box"}
_NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_UNIT_RE = "|".join(sorted(map(re.escape, _UNITS), key=len, reverse=True))
_WORD = re.compile(r"(?:%s)(?:st|nd|rd|th)(?![A-Za-z0-9])|(?:%s)(?=(?:%s)(?![A-Za-z0-9]))|(?:%s)(?![A-Za-z0-9])|"
                   r"[A-Za-zÀ-ÿ0-9]+(?:[-'’][A-Za-zÀ-ÿ0-9]+)*(?:(?<=[sS])['’](?![A-Za-z]))?"
                   % (_NUM, _NUM, _UNIT_RE, _NUM))
_IS_NUM = re.compile(r"^(?:%s)(?:st|nd|rd|th)?$" % _NUM)


def _cardinal(n):
    """The words of a whole number below a trillion (American: no "and")."""
    if n < 20:
        return [_ONES[n]]
    if n < 100:
        return [_TENS[n // 10]] + ([_ONES[n % 10]] if n % 10 else [])
    if n < 1000:
        return [_ONES[n // 100], "hundred"] + (_cardinal(n % 100) if n % 100 else [])
    for size, name in ((10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")):
        if n >= size:
            return _cardinal(n // size) + [name] + (_cardinal(n % size) if n % size else [])
    return []


def _year(n):
    if 2000 <= n <= 2009:
        return ["two", "thousand"] + (_cardinal(n - 2000) if n > 2000 else [])
    hi, lo = divmod(n, 100)
    if lo == 0:
        return _cardinal(hi) + ["hundred"]
    return _cardinal(hi) + (["oh"] + _cardinal(lo) if lo < 10 else _cardinal(lo))


def is_year(token):
    return bool(re.fullmatch(r"\d{4}", token or "")) and 1100 <= int(token) <= 2099


def number(token, year=False):
    """How a written number is said ("" where it is none): 70,000 ˈsɛvənti ˈθaʊzənd; with `year`, 1981 in pairs."""
    t = (token or "").replace(",", "")
    m = re.fullmatch(r"(\d+)(?:\.(\d+))?(st|nd|rd|th)?", t)
    if not m or not RULE_EN_NUMBERS:
        return ""
    whole, frac, ordn = int(m.group(1)), m.group(2), m.group(3)
    if ordn:
        ws = _cardinal(whole)
        last = ws[-1]
        if last in _ORD_SOUND:
            tail = _ORD_SOUND[last]
        elif last.endswith("y"):
            tail = _NUM_SOUND[last] + "əθ"                     # twentieth ˈtwɛntiəθ
        else:
            tail = _NUM_SOUND[last] + "θ"
        return " ".join([_NUM_SOUND[w] for w in ws[:-1]] + [tail])
    ws = _year(whole) if year and is_year(m.group(1)) and not frac else _cardinal(whole)
    if frac:
        ws = ws + ["point"] + [_ONES[int(d)] for d in frac]
    return " ".join(_NUM_SOUND[w] for w in ws)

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


# a0.8.7 (eval-c's en-tr reread): en.db writes some sounds phonetically with a glide, [aj] I, [ðɪj] the; the vowel
# + j or w that no vowel follows is the house style's diphthong (aɪ eɪ ɔɪ i, aʊ oʊ u), never æ + j.
RULE_EN_GLIDE = True
# the titles before a name, from this closed table (en.db's Dr is "drive"; Mr. has no sound of its own)
RULE_EN_TITLES = True
_TITLES = {"mr": "ˈmɪstər", "mrs": "ˈmɪsɪz", "ms": "mɪz", "dr": "ˈdɑktər", "st": "seɪnt", "messrs": "ˈmɛsərz"}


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
    if RULE_EN_GLIDE:                                           # [aj] I, [ðɪj] the: a phonetic glide is the diphthong
        nv = "(?![·ˈˌ]?[iɪeɛæaɑɔoʊuʌəɚɝ])"
        for v, d in (("a", "aɪ"), ("e", "eɪ"), ("ɛ", "eɪ"), ("ɔ", "ɔɪ"), ("o", "ɔɪ"), ("ɪ", "i"), ("i", "i")):
            s = re.sub(v + "ː?j" + nv, d, s)
        for v, d in (("a", "aʊ"), ("æ", "aʊ"), ("o", "oʊ"), ("ə", "oʊ"), ("ʊ", "u"), ("u", "u")):
            s = re.sub(v + "ː?w" + nv, d, s)
    sp_t = re.sub(r"n'?t$", "", sp.replace("’", "'"))           # couldn't: the t of n't is no flap
    s = s.replace("ɾ", "d" if ("d" in sp_t and "t" not in sp_t) else "t")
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


# --------------------------------------------------------------------- the CMU Pronouncing Dictionary
# The American source (lib/getcmudict.py, dict/en.sounds.cmudict.db; optional: without it the line reads en.db
# alone, as before).  ARPAbet read into en.md's style, decided once: AA ɑ, AE æ, AH stressed ʌ and unstressed ə,
# AH2 a secondary ʌ before the primary (understand ˌʌndərˈstænd) and a plain ə after it (kilometers kəˈlɑmətərz),
# AO ɔ, AW aʊ, AY aɪ, EH ɛ, ER ər whatever its stress (en.md: one symbol, the stress mark saying which), EY eɪ, IH ɪ
# (unstressed too: ˈwɑntɪd), IY i, OW oʊ, OY ɔɪ, UH ʊ, UW u; 1 ˈ and 2 ˌ before the syllable's onset (the longest
# onset English allows), no mark on one syllable; of two primaries the last stands (downstream daʊnˈstrim), and a
# secondary beside the primary is not written (include ɪnˈklud, rainfall ˈreɪnfɔl: en.md marks it on a long word or a
# compound: ˌʌndərˈstænd); ER before a vowel is ə and the r begins the next syllable (ɪˌvæpəˈreɪʃən).
RULE_EN_CMU = True
_ARPA_V = {"AX": "ə", "AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ", "AW": "aʊ", "AY": "aɪ", "EH": "ɛ", "ER": "ər", "EY": "eɪ",
           "IH": "ɪ", "IY": "i", "OW": "oʊ", "OY": "ɔɪ", "UH": "ʊ", "UW": "u"}
_ARPA_C = {"B": "b", "CH": "tʃ", "D": "d", "DH": "ð", "F": "f", "G": "g", "HH": "h", "JH": "dʒ", "K": "k", "L": "l",
           "M": "m", "N": "n", "NG": "ŋ", "P": "p", "R": "r", "S": "s", "SH": "ʃ", "T": "t", "TH": "θ", "V": "v",
           "W": "w", "Y": "j", "Z": "z", "ZH": "ʒ"}
_ONSETS = {tuple(o.split(",")) for o in (
    "p b t d k g f v θ ð s z ʃ ʒ h tʃ dʒ m n l r w j "
    "p,l p,r b,l b,r t,r d,r k,l k,r g,l g,r f,l f,r θ,r ʃ,r t,w d,w k,w g,w s,w θ,w "
    "s,p s,t s,k s,m s,n s,l s,f p,j b,j k,j f,j m,j h,j v,j "
    "s,p,l s,p,r s,t,r s,k,r s,k,w s,k,j s,p,j").split()}


def arpabet(arpa):
    """One CMU pronunciation (`R AH0 K AO1 R D`) in the house style (rəˈkɔrd)."""
    ph, raw = [], (arpa or "").split()
    for k, p in enumerate(raw):             # ER before a vowel: ə, and the r begins the next syllable (evaporation)
        nxt = raw[k + 1] if k + 1 < len(raw) else ""
        if re.match(r"^ER[012]$", p) and re.match(r"^[A-Z]+[012]$", nxt):
            ph += ["AX" + p[-1], "R"]
        else:
            ph.append(p)
    sylls, cons = [], []                    # sylls: [onset, vowel, stress, coda]
    for p in ph:
        m = re.match(r"^([A-Z]+)([012])$", p)
        if m and m.group(1) in _ARPA_V:
            # the onset: the longest end of the consonants since the last vowel that English begins a syllable with
            onset_from = 0 if not sylls else next(
                (j for j in range(len(cons)) if tuple(cons[j:]) in _ONSETS), len(cons))
            if sylls:
                sylls[-1][3] = cons[:onset_from]
            sylls.append([cons[onset_from:], m.group(1), int(m.group(2)), []])
            cons = []
        elif p in _ARPA_C:
            cons.append(_ARPA_C[p])
    if not sylls:
        return ""
    sylls[-1][3] = cons
    ones = [k for k, x in enumerate(sylls) if x[2] == 1]
    for k in ones[:-1]:
        sylls[k][2] = 2                     # downstream: two primaries, the last stands
    primary = ones[-1] if ones else None
    for k, x in enumerate(sylls):           # include ˌɪnˈklud, rainfall ˈreɪnˌfɔl: a secondary beside the primary
        if x[2] == 2 and primary is not None and abs(k - primary) == 1:
            x[2] = 0
    many = len(sylls) > 1
    out = []
    for k, (on, v, st, co) in enumerate(sylls):
        vowel = _ARPA_V[v]
        if v == "AH" and st == 0:
            vowel = "ə"
        if v == "AH" and st == 2 and primary is not None and k > primary:
            vowel, st = "ə", 0                                 # kilometers: a secondary on a schwa is none
        mark = ("ˈ" if st == 1 else "ˌ" if st == 2 else "") if many else ""
        out.append(mark + "".join(on) + vowel + "".join(co))
    return "".join(out)


_cmu_state = {}


def _cmu_conn():
    """The pack's connection, re-examined by a stat each time (a pack installed or removed while serving); None."""
    if not RULE_EN_CMU:
        return None
    try:
        import getcmudict
        import sqlite3
        p = str(getcmudict.path())
        st = os.stat(p)
    except (OSError, ImportError):
        _cmu_state.clear()
        return None
    key = (p, st.st_mtime_ns, st.st_size)
    if _cmu_state.get("key") != key:
        _cmu_state.update(key=key, conn=sqlite3.connect("file:%s?mode=ro" % p, uri=True, check_same_thread=False))
    return _cmu_state["conn"]


def _cmu(w):
    c = _cmu_conn()
    if c is None:
        return []
    try:
        rows = c.execute("SELECT arpabet FROM pron WHERE word = ? ORDER BY n", ((w or "").lower(),)).fetchall()
    except Exception:                                           # noqa: BLE001
        return []
    out = []
    for (a,) in rows:
        x = arpabet(a)
        if x and x not in out:
            out.append(x)
    return out


def _skel(s):
    return re.sub("[%sˈˌ ]" % _VOWELS, "", s or "")


def _dist(a, b):
    a, b = a.replace("ˈ", "").replace("ˌ", ""), b.replace("ˈ", "").replace("ˌ", "")
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def _db_sounds(w):
    """Every sound en.db gives the written word (its entries' and its forms'), in the house style."""
    out = set()
    for key in _variants(w):
        out |= {house(r[1], w) for r in _rows_entry(key)}
        out |= {house(r[1], w) for r in _rows_form(key) if _note_ok(r[0])}
    return {x for x in out if x}


def _american(w, which):
    """CMU's form of the written word: where en.db says which pronunciation (`which`) and splits the word among
    several (read, record), the variant with its consonants that is nearest it, else en.db's own; where en.db holds
    one, the variant nearest it; where none, CMU's first.  '' where CMU lacks the word."""
    vs = _cmu(w)
    if not vs:
        return ""
    if not which:
        return vs[0]
    if len(_db_sounds(w)) > 1:
        vs = [v for v in vs if _skel(v) == _skel(which)]
        if not vs:
            return ""
    return min(vs, key=lambda v: (_dist(v, which), vs.index(v)))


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


def _regular(base, w, sufs):
    """Whether `w` is `base` with one of the regular endings `sufs` as English spells it (make making, carry carried,
    big bigger, walk walked); never an irregular form that merely ends alike (do did, see seed)."""
    for x in sufs:
        if w in (base + x, base + "e" + x if x == "s" else "", base[:-1] + x if base.endswith("e") else "",
                 base[:-1] + "i" + x if base.endswith("y") and x[:1] == "e" else "",
                 base[:-1] + "ie" + x if base.endswith("y") and x == "s" else "",
                 base + base[-1:] + x if x[:1] in "ei" else ""):
            return True
    return False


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
                stem = w[:-cut]
                if t in ("VBD", "JJR", "JJS", "NNS") and stem.lower().endswith("i") and len(stem) > 2:
                    tries.append((stem[:-1] + "y", t))              # hungrier: hungry; carried: carry
                if t in ("VBG", "VBD", "JJR", "JJS") and len(stem) > 3 and stem[-1] == stem[-2] and \
                        stem[-1].lower() not in "aeiouyslz":
                    tries.append((stem[:-1], t))                    # bigger: big; stopped: stop
    for base_word, t in tries:
        suf = {"VBD": ("ed", "d"), "VBN": ("ed", "d"), "VBZ": ("s",), "NNS": ("s",), "NNPS": ("s",),
               "VBG": ("ing",), "JJR": ("er", "r"), "RBR": ("er", "r"), "JJS": ("est", "st"),
               "RBS": ("est", "st")}.get(t or "", ())
        if suf and lw.endswith(("ier", "iest", "ied", "ies")) and base_word.lower().endswith("y"):
            suf = ("er", "est", "ed", "es", "d", "s")          # hungrier hungry: the spelling's y -> i
        if not suf or not lw.endswith(suf):
            continue                                            # went, children: no regular ending to add
        if not _regular(base_word.lower(), lw, suf):
            continue                                            # did is not do + d, took not take + ...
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
    """(the sound, how: "cmu" | "form" | "entry" | "ending" | "parts" | "unknown") of one written word."""
    w = (w or "").replace("’", "'").strip()
    key = (w, upos, tag, lemma)
    if key in _memo:
        return _memo[key]
    got = ("", "unknown")
    which = ""
    if not w or not re.search("[A-Za-zÀ-ÿ]", w):
        got = ("", "unknown")
    elif tag in _INFLECTED and _form_sound(w, tag, lemma):
        which = got = (_form_sound(w, tag, lemma), "form")
    elif _entry_sound(w, upos):
        which = got = (_entry_sound(w, upos), "entry")
    if w and re.search("[A-Za-zÀ-ÿ]", w):
        am = _american(w, which[0] if which else "")
        if am:
            got = (am, "cmu")                                   # en.db says which, CMU how (American)
    if got[0] or not w or not re.search("[A-Za-zÀ-ÿ]", w):
        pass                                                    # else: the endings, the parts, or nothing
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
    # a chemical formula (CaCO3, Ca(OH)2, Mg2+): element symbols with a count or a bracket, left out whole
    formulas = [m.span() for m in re.finditer(
        r"(?<![A-Za-z0-9])(?:[A-Z][a-z]?\d*|\((?:[A-Z][a-z]?\d*)+\)\d*)+[+-]?(?![A-Za-z0-9])", text)
        if re.search(r"\d", m.group(0)) and re.search(r"[A-Z]", m.group(0)) and
        len(re.findall(r"[A-Z]", m.group(0))) >= 1 and not re.fullmatch(r"\d+", m.group(0))]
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
        nxt0 = found[k + 1].group(0) if k + 1 < len(found) else ""
        if RULE_EN_TITLES and low in _TITLES and w[:1].isupper() and (text[end:end + 1] == "." or nxt0[:1].isupper()):
            words.append({"at": at, "end": end, "w": w, "sound": _TITLES[low], "how": "title", "source": "title",
                          "sure": True})
            continue
        if RULE_EN_NUMBERS and any(a <= at < b for a, b in formulas):
            words.append({"at": at, "end": end, "w": w, "sound": "", "how": "unknown", "source": "", "sure": False})
            continue
        prev = words[-1] if words else None
        between = text[prev["end"]:at] if prev else ""
        if RULE_EN_NUMBERS and _IS_NUM.match(w):
            nxt = found[k + 1] if k + 1 < len(found) else None
            unit_next = nxt is not None and nxt.group(0) in _UNITS and not text[end:nxt.start()].strip()
            snd = number(w, year=is_year(w) and not unit_next and not text[end:end + 1] == "%")
            if text[end:end + 1] == "%":
                snd += " " + _NUM_SOUND["percent"]
            refw = lambda x: x["w"].lower().rstrip(".") in _REFERENCES or \
                x["w"].lower().rstrip(".s") in _REFERENCES                           # noqa: E731  Equations
            ref = prev is not None and refw(prev) and not between.strip(" .")
            if not ref and prev is not None and prev["how"] == "number" and words[-2:-1] and refw(words[-2]):
                ref = True                                      # Figure 7–22: the 22 too
            if ref:
                snd = number(w)
            if not ref and nxt is not None and text[end:nxt.start()].strip() in ("–", "-", "—") and \
                    _IS_NUM.match(nxt.group(0)):
                snd += " " + _NUM_SOUND["to"]                   # 75–120: seventy-five to one hundred twenty
            words.append({"at": at, "end": end, "w": w, "sound": snd, "how": "number" if snd else "unknown",
                          "source": "number" if snd else "", "sure": bool(snd)})
            continue
        if RULE_EN_NUMBERS and w in _UNITS and prev is not None and (
                (prev["how"] == "number" and not between.strip()) or
                (prev.get("unit") and between.strip() == "/")):
            sing = _UNITS[w]
            one = prev["how"] == "number" and prev["w"] in ("1", "1.0")
            name = sing if (one or prev.get("unit")) else _PLURAL.get(sing, sing + "s")
            snd = word(name)[0]
            if snd and prev.get("unit"):
                snd = _NUM_SOUND["per"] + " " + snd
            words.append({"at": at, "end": end, "w": w, "sound": snd, "how": "unit" if snd else "unknown",
                          "source": "dictionary" if snd else "", "sure": bool(snd), "unit": True})
            continue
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
