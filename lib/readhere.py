# SPDX-License-Identifier: GPL-3.0-or-later
"""HOW A TAPPED WORD IS READ HERE (a0.8.11): the sound of the form as the sentence writes it, beside its meaning.

The dictionary panel says how a headword is said, and lists every headword the letters could be (مرد: mard "man", mord
"died").  This says which of them the SENTENCE has, by the one reader of a sentence's sounds Parseh has
(lib/glosssound.py chunk_sounds: the glosses' transliteration and the Words door's line are the same), so the three never
differ.  English is given in IPA, for the form tapped (read, lived, houses), never only for its headword.

A language with nothing to say (written in Latin letters and with no such line: Italian, Turkish ...) answers nothing.
What the reader is not sure of is said to be only the most likely, with the other sounds the word has.

rows() is asked by the books', the videos' and the texts' panel after it is drawn (serve.py _lookup_one, `read_here`), so the
dictionary never waits for it; word() by the Words door's cloud (lib/wordspage.py look_word)."""
import unicodedata

import languages

MOST_ALTS = 3                       # other sounds shown


def has(code):
    """Whether a word of this language can be said to be read some way: no language without a line of sounds is asked."""
    L = languages.get_or_default(code)
    return L.code == "en" or L.script != "latin" or bool(L.words)


def _sentence(code, sentence, register=None, pack=None):
    import glosssound
    got = glosssound.chunk_sounds(code, sentence, None, register=register, pack=pack)
    at = 0                              # (the word line of Japanese and Chinese names its words in order, not where they stand)
    for w in got["words"]:
        if w.get("at") is None:
            k = sentence.find(w["w"], at)
            if k >= 0:
                w["at"], w["end"] = k, k + len(w["w"])
                at = w["end"]
    return got


def _others(sound, alts):
    """The other sounds worth showing: none that is one already there with a case ending more (kutub, kutubu, kutubun) or its
    article said otherwise (l-kutub, al-kutub: one sound, as the word before it leaves it)."""
    def bare(x):
        return x[1:] if x[:2] in ("al", "a-") or x[:1] == "a" and "-" in x[:4] else x
    kept = [bare(sound)]
    out = []
    for a in alts:
        a = (a.get("sound") if isinstance(a, dict) else a) or ""
        b = bare(a)
        if not b or any(b == x or (b.startswith(x) and len(b) - len(x) <= 2 and len(x) > 2) for x in kept):
            continue
        kept.append(b)
        out.append(a[1:] if sound[:1] != "a" and "-" in sound[:4] and a[:1] == "a" and "-" in a[:5] else a)  # (l-walad: l-wuld)
    return out


def _english(w, analysed):
    """English: the other ways this spelling is said (live: lɪv, laɪv; read: rid, rɛd), where no analyzer chose."""
    if analysed or w.get("how") not in ("cmu", "entry", "form", "ending"):
        return []
    import ensound
    out = []
    for upos, tag in (("NOUN", None), ("VERB", None), ("ADJ", None), ("ADV", None), ("VERB", "VBD"), ("VERB", "VBN"), ("VERB", "VBZ"), ("NOUN", "NNS")):
        s = ensound.word(w["w"], upos, tag)[0]
        if s and s != w["sound"] and s not in out:
            out.append(s)
    return out


def _said(code, w, levels):
    import glosssound
    sound = (w or {}).get("sound") or ""
    if not sound or sound == w.get("w"):
        return None
    if languages.get_or_default(code).code == "en":
        others = _english(w, levels.get("analyzer"))
        likely = bool(others) or w.get("sure") is False
    else:
        others = _others(sound, w.get("alts") or ())
        sure = w.get("sure")
        # nothing but a case ending was in doubt: the word is read one way
        likely = sure in (glosssound.LIKELY, glosssound.GUESS) and not (w.get("alts") and not others)
    out = {"sound": sound}
    if likely:
        out["likely"] = True
        if w.get("how") == "letters":   # no source has the word: its letters alone
            out["guess"] = True
        if others:
            out["alts"] = others[:MOST_ALTS]
            if len(others) > MOST_ALTS:
                out["more"] = len(others) - MOST_ALTS
    return out


def _covering(words, a, b, join=False):
    """The word of the line on [a, b): the one that is it, else the one that covers it.  `join` (a language written without
    spaces): the words that make it up, their readings one after the other (見て|いた)."""
    inside = [w for w in words if w.get("at") is not None and w["at"] < b and w["end"] > a]
    if not inside:
        return None
    for w in inside:
        if (w["at"], w["end"]) == (a, b):
            return w
    if len(inside) == 1 and not join:
        return inside[0]
    if join and inside[0]["at"] == a and inside[-1]["end"] == b and not any(w.get("gap") for w in inside):
        return {"w": "".join(w["w"] for w in inside), "sound": "".join(w.get("sound") or w["w"] for w in inside),
                "sure": inside[0].get("sure")}
    return None                     # a word the line reads as two: nothing said, rather than half of it


def word(code, sentence, at, length, register=None, pack=None):
    """How the word at [at, at + length) of `sentence` is read there -> {"sound", "likely"?, "alts"?, "more"?} or None."""
    if not has(code) or not sentence:
        return None
    got = _sentence(code, sentence, register, pack)
    return _said(code, _covering(got["words"], at, at + length, not languages.get_or_default(code).spaced) or {}, got["levels"])


def _pieces(code, got, pieces, join):
    """A unit of several words (تماس گرفتم): its words' sounds one after the other, where each has one."""
    said = []
    for p in pieces:
        if not (isinstance(p, list) and len(p) == 2 and all(isinstance(n, int) for n in p)):
            return None
        said.append(_said(code, _covering(got["words"], p[0], p[0] + p[1], join) or {}, got["levels"]))
    if len(said) < 2 or not all(said):
        return None
    out = {"sound": " ".join(x["sound"] for x in said)}
    for k in ("likely", "guess"):
        if any(x.get(k) for x in said):
            out[k] = True
    return out


def rows(code, text, sentence, words, register=None):
    """One answer for each of `words` (the panel's rows, in order, of `text`, a part of `sentence`; a compound's row as its
    pieces [[at, length], ...] in the sentence), None where there is nothing to say."""
    words = list(words or ())
    none = [None] * len(words)
    if not has(code):
        return none
    nfc = lambda x: unicodedata.normalize("NFC", x or "")       # noqa: E731
    text, sentence = nfc(text), nfc(sentence)
    base = sentence.find(text) if sentence and text else -1
    if base < 0:
        sentence, base = text, 0
    got = _sentence(code, sentence, register)
    out, start, join = [], 0, not languages.get_or_default(code).spaced
    for w in words:
        if isinstance(w, list):                         # a compound's pieces, [[at, length], ...] in the sentence
            out.append(_pieces(code, got, w, join))
            continue
        w = nfc(w if isinstance(w, str) else "")
        k = text.find(w, start) if w else -1
        if k < 0:
            out.append(None)
            continue
        start = k + len(w)
        out.append(_said(code, _covering(got["words"], base + k, base + k + len(w), join) or {}, got["levels"]))
    return out
