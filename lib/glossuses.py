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
    return keys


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
        keys = set(_keys(gloss, text[a:b]))
        for (x, y), lemmas in looked.items():
            if x <= a and b <= y:                       # the look-up read «می کردند» as one word: کردن
                for lem in lemmas:
                    keys |= _keys(gloss, lem)
        out.append([a, b, keys])
    if gloss == "fa":                                   # «می کردند», «ضربه ها»: one word written apart
        joined = []
        for w in out:
            plain = _plain(text[w[0]:w[1]]).translate(_FA_LETTERS)
            if joined and plain in _FA_PLURAL:
                joined[-1][1] = w[1]
                continue
            if joined and _plain(text[joined[-1][0]:joined[-1][1]]).translate(_FA_LETTERS) in _FA_PREFIX:
                prefix = joined.pop()
                w = [prefix[0], w[1], w[2] | _keys(gloss, text[prefix[0]:w[1]].replace(" ", "\u200c"))]
            joined.append(w)
        out = joined
    return [(a, b, keys) for a, b, keys in out]


def uses(gloss, equivalents, translation):
    """Which of `equivalents` (texts in the learner's language) the `translation` uses -> [(equivalent, [start,
    end])], by lemma (see the module's note); [] where none."""
    gloss = (gloss or "").split(".")[0]
    if not equivalents or not (translation or "").strip():
        return []
    words = _words(gloss, translation)
    out = []
    for eq in equivalents:
        pieces = [p for p in re.split(r"[\s\u200c]+", eq or "") if p and p not in ("...", "\u2026")]
        if not pieces:
            continue
        need = [_keys(gloss, p) for p in pieces]
        found = _find(words, need)
        if found:
            out.append((eq, found))
    return out


def _find(words, need):
    """The first stretch of `words` holding every piece of `need` in order, at most GAP words between two."""
    for i, (a, _b, keys) in enumerate(words):
        if not keys & need[0]:
            continue
        at, end, ok = i, words[i][1], True
        for want in need[1:]:
            nxt = next((j for j in range(at + 1, min(len(words), at + 2 + GAP)) if words[j][2] & want), None)
            if nxt is None:
                ok = False
                break
            at, end = nxt, words[nxt][1]
        if ok:
            return [a, end]
    return None
