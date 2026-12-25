# SPDX-License-Identifier: GPL-3.0-or-later
"""WHICH OF A WORD'S EQUIVALENTS A TRANSLATION USES, matched by the gloss language's lemma, not by the written form.

English as the text glossed in Persian (TODOs/a0.8.7-eval/en-fa, group B): the machine translation had the right
word in 14 of 16 wrong senses, written otherwise than the dictionary's equivalent --

    «طول کشيد»          for طول کشیدن      Arabic yeh, a past stem
    «يکي»               for یکی            Arabic yeh
    «ضربه ها»           for ضربه           a plural written apart
    «جلب کرد»           for جلب کردن       a light verb conjugated
    «همدردی می کردند»   for همدردی کردن    the light verb with می and a personal ending

`uses(gloss, equivalents, translation)` -> [(equivalent, [start, end])] for each equivalent the translation holds, in
the order given; [start, end] is the stretch of the translation it was found in.  Each word of the translation is
read as its lemmas: the installed dictionary's (lookup.look_up, which already folds Persian's Arabic letters,
peels می, plurals and endings and reads the colloquial تکون as تکان) where the language has one, and beside them the
built-in rules below, which are all there is where no dictionary is installed.  An equivalent of several words
(a Persian light-verb compound) is used where its words' lemmas stand in the translation in order, at most GAP words
apart.  Glossing calls it where it votes (lane `core`: the seam is theirs).
"""
import re
import unicodedata

GAP = 2                 # words that may stand between an equivalent's pieces («جلب کرد», «همدردی می کردند»)
SHORT = 2               # a translation's word of at most this many letters gives the dictionary's lemmas only weakly

_FA_LETTERS = str.maketrans({"\u064a": "\u06cc", "\u0649": "\u06cc", "\u0643": "\u06a9", "\u0629": "\u0647",
                             "\u0623": "\u0627", "\u0625": "\u0627", "\u0671": "\u0627"})
_FA_PREFIX = ("\u0646\u0645\u06cc", "\u0645\u06cc")                  # نمی، می
_FA_PLURAL = ("\u0647\u0627\u06cc\u06cc", "\u0647\u0627\u06cc", "\u0647\u0627")   # هایی، های، ها
_FA_PERSON = ("\u06cc\u062f", "\u06cc\u0645", "\u0646\u062f", "\u0645", "\u06cc")  # ید، یم، ند، م، ی
_FA_PARTICLES = {"\u0645\u06cc", "\u0646\u0645\u06cc"} | set(_FA_PLURAL)          # written apart from their word


def _plain(word):
    """The word as compared: case folded, marks (harakat, tatweel) and joiners off."""
    word = unicodedata.normalize("NFD", (word or "").casefold())
    return "".join(c for c in word if not unicodedata.combining(c) and c not in "\u0640\u200c\u200d")


def _fa_keys(word):
    """Persian by rule: the word, its Persian letters, then without می / نمی, a plural, a personal ending; a past
    stem also as its infinitive (کرد, کردند: کردن; کشید: کشیدن)."""
    w = _plain(word).translate(_FA_LETTERS)
    keys = {w}
    for p in _FA_PREFIX:
        if w.startswith(p) and len(w) > len(p) + 1:
            keys.add(w[len(p):])
    for k in list(keys):
        for s in _FA_PLURAL:
            if k.endswith(s) and len(k) > len(s) + 1:
                keys.add(k[:-len(s)])
        for s in _FA_PERSON:
            if k.endswith(s) and len(k) > len(s) + 1:
                keys.add(k[:-len(s)])
    for k in list(keys):
        if k.endswith(("\u062f", "\u062a")) and len(k) > 1:           # a past stem: its infinitive
            keys.add(k + "\u0646")
        i = k.rfind("\u0648\u0646")                                  # colloquial ـون for ـان: تکون تکان, خونه خانه
        if i > 0:
            keys.add(k[:i] + "\u0627\u0646" + k[i + 2:])
    return keys


def _eq_keys(gloss, piece):
    """An equivalent's piece as compared: a dictionary form already, so only its letters (یکی is never یک)."""
    k = _plain(piece)
    return {k.translate(_FA_LETTERS)} if gloss == "fa" else {k}


def _keys(gloss, word):
    return _fa_keys(word) if gloss == "fa" else {_plain(word)}


def _dictionary_lemmas(gloss, text):
    """{(start, end): {lemma}} from the installed dictionary's look-up of the whole translation, {} without one."""
    import lookup
    try:
        if not lookup.available(gloss):
            return {}
        got = lookup.look_up(gloss, text)
    except Exception:           # noqa: BLE001  no dictionary, or one that cannot read the line: the rules alone
        return {}
    out, at = {}, 0
    for w in got.get("words") or ():
        form = w.get("word") or ""
        i = text.find(form, at)
        if i < 0:
            continue
        at = i + len(form)
        out[(i, at)] = {h.get("headword") or "" for h in w.get("hits") or () if h.get("headword")}
    return out


def _words(gloss, text):
    """The translation as words: [(start, end, {key})], می and a plural written apart joined to their word."""
    import glosstranslate
    spans = [tuple(s) for s in glosstranslate.words(text)]
    looked = _dictionary_lemmas(gloss, text)
    out = []
    for a, b in spans:
        keys, weak = set(_keys(gloss, text[a:b])), set()
        short = len(_plain(text[a:b])) <= SHORT
        for (x, y), lemmas in looked.items():
            if x <= a and b <= y:                       # the look-up read «می کردند» as one word: کردن
                for lem in lemmas:                      # «رو» (the colloquial را) read as رفتن's stem: weak
                    (weak if short else keys).update(_keys(gloss, lem))
        out.append([a, b, keys, weak - keys])
    if gloss == "fa":                                   # «می کردند», «ضربه ها»: one word written apart
        joined = []
        for w in out:
            plain = _plain(text[w[0]:w[1]]).translate(_FA_LETTERS)
            if joined and plain in _FA_PLURAL:
                joined[-1][1] = w[1]
                continue
            if joined and _plain(text[joined[-1][0]:joined[-1][1]]).translate(_FA_LETTERS) in _FA_PREFIX:
                prefix = joined.pop()
                w = [prefix[0], w[1], w[2] | _keys(gloss, text[prefix[0]:w[1]].replace(" ", "\u200c")), w[3]]
            joined.append(w)
        out = joined
    return [tuple(w) for w in out]


def uses(gloss, equivalents, translation, weak=True):
    """Which of `equivalents` (texts in the learner's language) the `translation` uses -> [(equivalent, [start,
    end])], by lemma (see the module's note); [] where none.  In the order given, except that a match found only
    through a short word's dictionary lemma («رو», the colloquial را, as رفتن's stem) comes after every other, and
    none such with `weak` false."""
    gloss = (gloss or "").split(".")[0]
    if not equivalents or not (translation or "").strip():
        return []
    words = _words(gloss, translation)
    strong, short = [], []
    for eq in equivalents:
        pieces = [p for p in re.split(r"[\s\u200c]+", eq or "") if p and p not in ("...", "\u2026")]
        if not pieces:
            continue
        need = [_eq_keys(gloss, p) for p in pieces]
        found = _find(words, need, False)
        if found:
            strong.append((eq, found))
            continue
        found = _find(words, need, True) if weak else None
        if found:
            short.append((eq, found))
    return strong + short


def _find(words, need, weak):
    """The first stretch of `words` holding every piece of `need` in order, at most GAP words between two."""
    def has(j, want):
        return bool(words[j][2] & want or weak and words[j][3] & want)
    for i in range(len(words)):
        if not has(i, need[0]):
            continue
        at, end, ok = i, words[i][1], True
        for want in need[1:]:
            nxt = next((j for j in range(at + 1, min(len(words), at + 2 + GAP)) if has(j, want)), None)
            if nxt is None:
                ok = False
                break
            at, end = nxt, words[nxt][1]
        if ok:
            return [words[i][0], end]
    return None


# A LEARNER LANGUAGE'S LIGHT VERBS AND COPULAS: found anywhere in a long translation («افشا شد»), so never a
# replacement by themselves -- unless the English word is one of the light verbs itself
LIGHT = {"fa": "شدن کردن بودن داشتن دادن زدن خواستن توانستن", "tr": "olmak etmek eylemek",
         "de": "sein haben werden lassen", "fr": "être avoir faire", "es": "ser estar haber hacer", "ca": "ser estar haver fer", "ar": "كان صار",
         "hi": "होना करना", "ja": "する なる ある いる", "zh": "是 有 做 了"}
LIGHT = {g: frozenset(v.split()) for g, v in LIGHT.items()}
_EN_LIGHT = frozenset("be have do make become get let will".split())


def _fit(gloss, lemma, eq):
    """May `eq` replace a meaning?  Not a light verb or a grammar word of the learner language (unless the English
    word is a light verb itself)."""
    if (lemma or "").casefold() in _EN_LIGHT:
        return True
    k = _plain(eq).translate(_FA_LETTERS) if gloss == "fa" else _plain(eq)
    if k in {_plain(x) for x in LIGHT.get(gloss, ())}:
        return False
    try:
        import glossunits
        return k not in {_plain(x) for x in glossunits.grammar_words(gloss)}
    except Exception:           # noqa: BLE001
        return True


def _agreeing(equivalents, upos, feats=None):
    """The equivalents of a sense whose part of speech agrees with the parse's `upos` (glossback's table; a
    participle also an adjective's): each a string (kept: no part of speech known) or (text, sense's pos), '' for a
    sense without one (kept).  en-de 1 «in surprise»: the noun's Überraschung, never the verb's überraschen."""
    import glossback
    want = set(glossback._POS.get(upos or "", ()))
    if want and upos == "VERB" and (feats or {}).get("VerbForm") == "Part":
        want |= glossback._PARTICIPLE_ALSO
    out = []
    for e in equivalents or ():
        text, pos = (e, "") if isinstance(e, str) else (e[0], (e[1] or "").casefold())
        if text and (not want or not pos or pos in want) and text not in out:
            out.append(text)
    return out


def better(gloss, lemma, upos, chosen, equivalents, translation, feats=None, others=()):
    """THE SEAM FOR CORE, where it votes: should the translation's word replace the meaning chosen?  -> None (keep
    `chosen`) or {"equivalent", "span", "by"}.
    - `chosen` used by the translation, or no translation: None;
    - else another of the head's `equivalents` (strings, or (text, its sense's pos): then only a part of speech
      agreeing with `upos`) the translation uses ("by": "equivalent"), never through a short
      form's dictionary lemma alone, never in a stretch the sentence's `others` (the meanings chosen for its other
      words) use;
    - else, GUARDED, a head of the learner's own dictionary whose English gloss is `lemma` (glossback), only where the
      translation uses it ("by": "backwards", with its "ref"); never first by itself."""
    if not (translation or "").strip() or not lemma:
        return None
    import glossphrase
    if glossphrase.grammar("en", gloss, lemma, lemma, upos) is not None:
        return None                     # a grammar word is the table's (had: avoir, to: never «à la»)
    eqs = _agreeing(equivalents, upos, feats)
    if chosen and uses(gloss, [chosen], translation, weak=False):
        return None                     # used, and not only through a short form («رو» as رفتن)
    gloss = (gloss or "").split(".")[0]
    claimed = [sp for _e, sp in uses(gloss, [o for o in others or () if o], translation, weak=False)]

    def free(found):                    # never a stretch another word's meaning uses (drawn's کشیده for tight)
        return [(e, sp) for e, sp in found if e != chosen and not any(sp[0] < b and a < sp[1] for a, b in claimed)]
    found = free(uses(gloss, [e for e in eqs if e != chosen and _fit(gloss, lemma, e)], translation, weak=False))
    if found:
        return {"equivalent": found[0][0], "span": found[0][1], "by": "equivalent"}
    import glossback
    back = glossback.candidates(gloss, lemma, upos, feats)
    found = free(uses(gloss, [c["head"] for c in back if _fit(gloss, lemma, c["head"])], translation, weak=False))
    if found:
        ref = next(c["ref"] for c in back if c["head"] == found[0][0])
        return {"equivalent": found[0][0], "span": found[0][1], "by": "backwards", "ref": ref}
    return None
