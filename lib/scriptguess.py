# SPDX-License-Identifier: GPL-3.0-or-later
"""Does this text look like the language chosen for it?  (a0.7.3, P2.3)

A Persian video was filed under English: the device's add page lost the
language the person chose and fell back to English without a word, and the
server took it, because English has no script to check against
(lib/languages.json, "chars": null) -- the plain-caption check that refuses a
Latin transcript under Persian never fires the other way round.  So before a
video is filed, its transcript is looked at by the scripts its LETTERS are
written in, whatever the chosen language's `chars` says:

    check(text, "en") -> None                      it fits (or there is too little to judge)
                       -> {"chosen", "chosen_name", "looks", "looks_name",
                           "share", "script", "question"}

It speaks only when the text is MOSTLY (four letters in five) in a
script the chosen language is not written in, and mostly in one that another
language of the registry is: a Persian video with English framing lines, or
an English one quoting a Persian title, is left alone.  Which language of that
script it looks like is a guess said as one: the letters only Persian or only
Arabic has, kana against Chinese characters alone, and for the languages in
Latin letters a handful of their commonest words.  The page then asks "This
text looks like Persian, not English -- which is it?" with the two answers.

Digits, punctuation, timestamps and marks are not letters and are not
counted.  Standard library only; the registry's own `chars` are the scripts.
"""
import collections
import re
import sys
import os
import unicodedata

LIB = os.path.dirname(os.path.abspath(__file__))
if LIB not in sys.path:
    sys.path.insert(0, LIB)
import languages                                               # noqa: E402

MIN_LETTERS = 20          # fewer letters than this: nothing is judged
MOSTLY = 0.8              # the share of the letters that makes a script the text's: a Chinese video with English
                          # framing lines can be half Latin letters by count (a word of Chinese is two characters)

# Letters one language of a shared script has and the other has not (the
# commonest of them): Persian's four letters and its own kaf and yeh, Arabic's
# ta marbuta, alif maqsura and its own kaf and yeh.
_ONLY = {
    "fa": set("پچژگکی"),
    "ar": set("ةىكي"),
}
_KANA = re.compile("[぀-ヿㇰ-ㇿ]")
# The commonest short words of the languages in Latin letters, enough to tell
# a transcript's language from a few lines of it.
_WORDS = {
    "en": "the and is are you that it of to in was this with for not have what",
    "fr": "le la les et est je tu il elle des une un que pas pour dans ce qui sur",
    "de": "der die das und ist ich du nicht ein eine zu mit den sie es auf wir",
    "it": "il la le e che di non un una per sono ma questo mi ho gli",
    "es": "el la los las y que de no es un una por para con lo se yo pero",
    "tr": "bir ve bu da de ne ben sen o ama için çok var mı ile gibi",
    "ca": "el la els les i que de no és un una per amb ho jo però",
}
_WORDSETS = {k: set(v.split()) for k, v in _WORDS.items()}
_WORD = re.compile(r"[^\W\d_]+", re.U)


def _accepts(L, ch):
    """Is the letter `ch` in the script language L is written in?"""
    if L.chars:
        return bool(L.re_chars.match(ch))
    return unicodedata.name(ch, "").startswith("LATIN")


def _letters(text):
    return [c for c in text or "" if unicodedata.category(c).startswith("L")]


def shares(text):
    """{code: the share of the text's letters in its script} over the registry, and the count of letters."""
    counts = collections.Counter(_letters(text))     # each distinct letter judged once: a whole transcript is quick
    n = sum(counts.values())
    if not n:
        return {}, 0
    out = {}
    for code in languages.CODES:
        L = languages.LANGS[code]
        out[code] = sum(k for c, k in counts.items() if _accepts(L, c)) / n
    return out, n


def _pick(cands, text):
    """The likeliest of several languages written in the same script."""
    if len(cands) == 1:
        return cands[0]
    score = {c: 0 for c in cands}
    for c in cands:
        if c in _ONLY:
            score[c] += sum(1 for ch in text if ch in _ONLY[c])
    if "ja" in score:
        score["ja"] += len(_KANA.findall(text)) * 2
        if "zh" in score and not _KANA.search(text):
            score["zh"] += 1                       # Chinese characters alone: Chinese, rather than Japanese
    words = [w.lower() for w in _WORD.findall(text)]
    for c in cands:
        if c in _WORDSETS:
            score[c] += sum(1 for w in words if w in _WORDSETS[c])
    best = max(score.values())
    # a tie keeps the registry's order (Persian before Arabic, as the registry puts it)
    return next(c for c in cands if score[c] == best)


def _script_name(L):
    return {"arabic": "Arabic letters", "latin": "Latin letters", "japanese": "Japanese script",
            "cjk": "Chinese characters", "devanagari": "Devanagari"}.get(getattr(L, "script", "") or "",
                                                                         "%s script" % L.name)


def check(text, code):
    """None when `text` fits the language `code` (or is too short to judge); else what it looks like instead."""
    try:
        chosen = languages.get(code)
    except KeyError:
        return None
    got, n = shares(text)
    if n < MIN_LETTERS or got.get(chosen.code, 0.0) > 1 - MOSTLY:
        return None
    best = max(got.values()) if got else 0.0
    if best <= MOSTLY:
        return None                                # mixed: no one script holds most of it
    cands = [c for c in languages.CODES if got[c] == best and c != chosen.code]
    if not cands:
        return None
    looks = languages.get(_pick(cands, text))
    return {"chosen": chosen.code, "chosen_name": chosen.name, "looks": looks.code, "looks_name": looks.name,
            "share": round(best, 3), "script": _script_name(looks),
            "question": "This text looks like %s, not %s — which is it?" % (looks.name, chosen.name)}
