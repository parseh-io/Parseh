# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SOUND OF A CHUNK, MADE BY PARSEH ITSELF (a0.8.7, the local glossing brief's workstream F).

    chunk_sounds(code, sentence, chunks, scheme="", ...) -> {"chunks": [...], "words": [...], "levels": {...}}

ONE code path for the three places that show what a word of a sentence sounds like: the Words door's line (lib/wordgen.py
`sentence_reading`, which this reads and never reshapes), the dictionary panel of books and videos, and the glossing
option "Parseh itself" (the `core` lane's seam, docs/glossing.md), which writes a chunk's `tr` (and `kana`) from it.

How a sentence is read, per language (the registry's `words` and `script` say which way):
- **Persian, Arabic and its varieties, Hindi** (a script of their own, no word layer): the Words line over the WHOLE
  sentence, so a word is chosen by its neighbours and an ezafe whose qualifier falls in the next chunk is still said
  (docs/lang/fa.md: "read across every seam"); then cut at the chunks.  The line's sources, in its own order
  (docs/words.md "The transliteration line"): the dictionary's own sound of the form, the closed rules and tables
  (affix sounds, the ezafe, Arabic's particles and verb forms, Hindi's letters), the analyzer where it is installed
  (Persian UDPipe: part of speech, lemma and the parse's ezafe; Arabic Farahidi), the hand lists, a list of sounds
  (Persian's KaamelDict), a name read from the other side.  Then the sources of this file (`SOURCES`, below) for a
  word the line leaves a gap: one more source of sounds slots in there with no change to the line.
- **Japanese and Chinese** (a word layer): what lib/fill_words.py gives a chunk -- lib/words.py's word line of the
  chunk, and its reading run together (wordline.reading_from): `kana` for Japanese, the pinyin `tr` for Chinese.
- **A Latin-script language**: nothing (no `tr` is asked of it).

Per word: the sound, the spoken sound where it differs, HOW it was chosen (wordsound.HOW_*, the line's popover key),
whose it is (`source`) and how SURE (`SURE` one sound only or decided by a closed rule; `CHOSEN` several sounds and the
sentence or the analyzer chose; `LIKELY` several and the dictionary's weight chose, or a list's single sound; `GUESS` a
guess the line itself marks, or the dictionary's first of several with nothing deciding; `NONE` a gap).  A chunk is as
sure as its least sure word.

`tr` is written in the scheme of the book or video (`scheme` "" = the classic transliteration of docs/lang/<code>.md,
"ipa" = its IPA, by `to_ipa`).  A gap is "…" in `tr` and counted in the chunk's `unread`: the glossing option decides
what to do with a chunk that has one (the line's rule: a wrong sound is worse than a gap).

Nothing here needs a model: with only a dictionary every language above is read; the analyzer and the lists add.
"""
import collections
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages                                                # noqa: E402
import translit                                                 # noqa: E402

SURE, CHOSEN, LIKELY, GUESS, NONE = "sure", "chosen", "likely", "guess", "none"
_RANK = {SURE: 4, CHOSEN: 3, LIKELY: 2, GUESS: 1, NONE: 0}
GAP = "…"

# the closed rules whose sound is sure: Arabic's particles, a name of the hand list, a figure as itself
_HOW_SURE = {"", "particle", "studied"}
_HOW_CHOSEN = {"sentence", "analyzer", "common", "standard", "marks", "own"}
_HOW_LIKELY = {"most", "spelling"}


def weakest(levels):
    """The least sure of some levels (NONE for none)."""
    levels = list(levels)
    return min(levels, key=lambda x: _RANK.get(x, 0)) if levels else NONE


# ---------------------------------------------------------------- one more source of sounds

# SOURCES: callables (code, word) -> [{"sound": classic transliteration, "source": a short name}], asked for a word
# the line leaves a gap, in order; the first that answers with one sound gives it (LIKELY), several give the first
# (GUESS, the others its alternatives).  The `dict` lane's written pronunciations of the languages' own Wiktionaries
# (/دَست/, vowelled Arabic headwords) register here (register_source); `from_vowelled` turns a vowelled spelling
# into the line's letters.  Never asked for a word the line reads: the line's own order stays as it is.
SOURCES = []


def register_source(name, fn):
    """Add a source of sounds (see SOURCES); one name once."""
    SOURCES[:] = [s for s in SOURCES if s[0] != name] + [(name, fn)]


RULE_OWN_WITNESS = True


def _own_witness(code, item):
    """A word the line read among several sounds with nothing deciding (the dictionary's first or its weight): where
    the language's own dictionary writes the word with its vowels and that is one of the sounds, it chooses (how
    "own"); never against the sentence, the analyzer or a closed rule."""
    if not (RULE_OWN_WITNESS and item.get("alts")) or (item.get("how") or "") not in ("first", "most", ""):
        return
    # read on the shelf (a0.8.7): a verb's person (کنید kanid, of کندن) and a word with its ezafe (پای pāy-ye) went
    # wrong; the witness speaks only of a word that is no verb and carries no ezafe
    if item.get("guess_end") or re.search(r"-y?e$", item["sound"]) or (item.get("pos") or "") == "verb" or any(
            (a.get("pos") or "") == "verb" for a in item["alts"]):
        return
    try:
        import lookup                                           # noqa: E402
        bare = lookup._bare(item["w"], languages.get_or_default(code)) or item["w"]
    except Exception:
        bare = item["w"]
    own = {g["sound"] for g in own_dictionary_sounds(code, bare)}
    if not own or _common_verb_form(code, bare):
        return
    # the ezafe is the line's to say (written, or the parse's): the witness speaks of the word, never of its ezafe
    end = re.search(r"-y?e$", item["sound"]) if item.get("guess_end") or item["sound"].endswith(("-e", "-ye")) else None
    tail = end.group(0) if end else ""
    stem = item["sound"][:len(item["sound"]) - len(tail)]
    sounds = list(dict.fromkeys([stem] + [a.get("sound") for a in item["alts"] if a.get("sound")
                                          and a.get("sound") not in (stem, item["sound"])]))
    if languages.get_or_default(code).code == "ar":
        # the own dictionary's sound is said in pause (شَاهَدَ šāhad): a final short vowel is no difference, or the
        # verb šāhada would not be found and the noun šāhid would win alone (read on Tatoeba, a0.8.7)
        key = lambda x: re.sub(r"[aiu]$", "", x)                # noqa: E731
        own = {key(x) for x in own}
    else:
        key = lambda x: x                                       # noqa: E731
    hit = [x for x in sounds if key(x) in own]
    if len(hit) != 1:
        return
    if hit[0] != stem:
        item["alts"] = [a for a in item["alts"] if a.get("sound") != hit[0]] + [{"sound": item["sound"], "pos": "",
                                                                                 "meaning": ""}]
        item["sound"] = hit[0] + (tail if not hit[0].endswith(("e", "i", "a", "o", "u", "ā")) or tail != "-e"
                                  else "-ye")
    if not tail:
        item.update(how="own", said="the language's own dictionary writes its vowels")
        item.pop("guess", None)


RULE_COMMON_VERB_FIRST = True
_VERB_RANK = 3000                                               # the verb among the commonest words
_VERB_SHARE = 4                                                 # its lemma at most this many times rarer than the spelling


def _common_verbs(code, word):
    """The verb hits of `word` whose lemma the frequency list puts among the commonest and about as common as the
    spelling itself (کرد 83 and کردن 93; not مرد 147 and مردن 1828): [hit]."""
    if not RULE_COMMON_VERB_FIRST:
        return []
    try:
        import wordgen                                          # noqa: E402
        r = wordgen.headword_rank(code, word)
        if not r:
            return []
        out = []
        for h in _verb_hits(code, word):
            lemma = h.get("headword") or h.get("lemma") or ""
            lr = wordgen.headword_rank(code, lemma) if lemma else 0
            if lr and lr <= _VERB_RANK and lr <= _VERB_SHARE * r:
                out.append(h)
        return out
    except Exception:                                           # a help, never a fault
        return []


def _past_stem_first(code, item):
    """Persian: a spelling that IS a common verb's past stem (its infinitive less ن: برد of بردن) is read as that verb
    where nothing in the sentence chose -- the dictionary's weights had برد bere, رفتن's contracted subjunctive, which
    the commoner lemma carried (core's review, a0.8.7).  The verb's own row gives the sound; never against the
    sentence, the analyzer or a closed rule, never a word with its ezafe."""
    if languages.get_or_default(code).code != "fa" or not item.get("alts") or \
            (item.get("how") or "") not in ("first", "most", "") or re.search(r"-y?e$", item.get("sound") or ""):
        return
    w = (item.get("w") or "").replace("\u200c", "")
    for h in _common_verbs(code, w):
        head = (h.get("headword") or "").replace("\u200c", "")
        if not head.endswith("ن") or head[:-1] != w:
            continue
        own = re.split(r"\s*,\s*", (h.get("translit") or "").strip())[0]
        sounds = [a.get("sound") for a in item["alts"]]
        if not own or own == item["sound"] or own not in sounds:
            return
        was = {"sound": item["sound"], "pos": item.get("pos") or "", "meaning": ""}
        for h2 in _verb_hits(code, w):                          # the reading given way, with its meaning (رفتن)
            if re.split(r"\s*,\s*", (h2.get("translit") or "").strip())[0] == item["sound"]:
                m = h2.get("senses") or h2.get("sense") or ""
                was.update(pos=h2.get("pos") or was["pos"], meaning=m[0] if isinstance(m, (list, tuple)) and m else
                           (m if isinstance(m, str) else ""))
                break
        item["alts"] = [a for a in item["alts"] if a.get("sound") != own] + [was]
        item.update(sound=own, how="common", pos="verb", said="the past of a common verb")
        item.pop("guess", None)
        return


RULE_FA_LETTERS = True
_FA_FOREIGN = re.compile(r"[īūēōĪŪĒŌ]|dj")


def _fa_final_h(word, sound):
    """The ه after ا is always said (راه rāh, اشتباه eštebāh): a sound that dropped it (the dictionary's romanisation
    of colloquial speech: eštebā, dastgā-ye) has it back, its ezafe then -e."""
    w = re.sub("[\u064b-\u0652\u0670\u200c]", "", word or "")
    if not RULE_FA_LETTERS or not w.endswith("اه") or len(w) < 3:
        return sound
    m = re.match(r"^(.*ā)(-y?e)?$", sound or "")
    return m.group(1) + "h" + ("-e" if m.group(2) else "") if m else sound


def _fa_scheme(item):
    """A sound in a romanisation not the line's (Dari's or the classical ē ō ī ū, a French dj: mi-biīst, ta'adjob,
    nāumēd) is not chosen over one in the line's where nothing in the sentence chose; with none, it is written in the
    line's letters (ē > i, ō > u, ī > i, ū > u, dj > j)."""
    snd = item.get("sound") or ""
    if not RULE_FA_LETTERS or not _FA_FOREIGN.search(snd):
        return
    ours = [a for a in item.get("alts") or () if a.get("sound") and not _FA_FOREIGN.search(a["sound"])]
    # another sound only where this one does not say an ا the word writes inside it (mi-biīst for بایست); else the
    # same sound in the line's letters (اینه ēna: ina, never the alternative oyne, آینه's)
    inner = (re.sub("[\u064b-\u0652\u0670\u200c]", "", item.get("w") or "")[1:]).count("ا")
    ours = [a for a in ours if a["sound"].count("ā") >= inner] if snd.count("ā") < inner else []
    if ours and (item.get("how") or "") in ("first", "most", "", "own"):
        pick = ours[0]
        item["alts"] = [a for a in item["alts"] if a is not pick] + [{"sound": snd, "pos": item.get("pos") or "",
                                                                       "meaning": ""}]
        item.update(sound=pick["sound"], how="standard", said="the standard language's sound")
        if pick.get("pos"):
            item["pos"] = pick["pos"]
        return
    import wordsound                                            # noqa: E402
    item["sound"] = snd.translate(wordsound._FA_MACRONS).replace("dj", "j")


RULE_FA_NO_EZAFE = True
_AFTER_CLITIC = re.compile(r"-(?:am|at|aš|et|eš|emān|etān|ešān|mān|tān|šān|emun|etun|ešun|mun|tun|šun)-y?e$")
_FA_VOWEL_LETTERS = ("ه", "ی", "و", "ا", "ء", "ئ", "ۀ", "أ", "ى", "ة")


def _fa_no_ezafe(item):
    """Words that never take the ezafe (core's review, the text bare, a0.8.7): an adverb in -an (سابقا sābeqan), a
    preposition with its clitic (برایم barāyam, the dictionary's first barāyem-e), and a sound that already ends in it
    (the list's به‌صورت besurate: a vowel after a final consonant letter is the ezafe, so besurat-e, never a second)."""
    snd = item.get("sound") or ""
    if not RULE_FA_NO_EZAFE or not snd:
        return
    w = re.sub("[\u064b-\u0655\u0670\u200c]", "", item.get("w") or "").strip("«»\"'.,،:؛!?؟()")   # خانهٔ: ه
    m = re.match(r"^(.*?)(-y?e)$", snd)
    if m and w.endswith("ا") and m.group(1).endswith("an"):
        item["sound"] = m.group(1)                              # sābeqan: the Arabic adverb's -an
        item["no_ezafe"] = True
        return
    if m and w[-1:] in ("م", "ت", "ش") and (item.get("how") or "") in ("first", "most", ""):
        prep = [a for a in item.get("alts") or () if (a.get("pos") or "") == "prep" and a.get("sound")]
        if prep:
            item["alts"] = [a for a in item["alts"] if a is not prep[0]] + [{"sound": snd, "pos": "", "meaning": ""}]
            item.update(sound=prep[0]["sound"], how="standard", pos="prep", no_ezafe=True)
            return
    # only where the line added an ezafe after it: a verb's own -e (bere, mi-re) is no ezafe
    if m and w and w[-1] not in _FA_VOWEL_LETTERS and re.search(r"[^aeiouā'-]e$", m.group(1)):
        item["sound"] = m.group(1)[:-1] + "-e"                 # besurate-ye: the ezafe inside the sound, said once


RULE_FA_PIECES_KEPT = True
_FA_NOT_CONSONANT = set("اآویيهۀةءئأ\u200c")


def _piece_sound(code, piece, whole=None):
    """One piece's sound: the whole word's dictionary hit of that headword (کرم‌خورده finds کرم kerm, not the line's
    karam for کرم alone), else the piece read alone by the line (the dictionary level)."""
    try:
        import lookup                                           # noqa: E402
        import wordgen                                          # noqa: E402
        ws = ((wordgen.looked(code, whole) or {}).get("words") or []) if whole else []
        for h in (ws[0].get("hits") or ()) if len(ws) == 1 else ():
            if (h.get("headword") or "") == piece and h.get("translit"):
                return re.split(r"\s*,\s*", h["translit"])[0]
    except Exception:
        pass
    try:
        got = chunk_sounds(code, piece, analyzer=False)
        ws = got.get("words") or []
        return ws[0]["sound"] if len(ws) == 1 and not ws[0].get("gap") else ""
    except Exception:                                           # a reading is a help, never a fault
        return ""


def _fa_pieces_lost(code, item):
    """A word written in pieces (ZWNJ) whose sound says two consonants fewer than its letters write (کرم‌خورده xorde,
    the dictionary's sound of its second piece: core's review, a0.8.7) is read piece by piece (kerm-xorde)."""
    w = re.sub("[\u064b-\u0652\u0670]", "", item.get("w") or "").strip("«»\"'.,،:؛!?؟()")
    snd = item.get("sound") or ""
    if not RULE_FA_PIECES_KEPT or "\u200c" not in w or not snd:
        return
    m = re.match(r"^(.*?)(-y?e)?$", snd)
    stem, tail = m.group(1), m.group(2) or ""
    letters = sum(1 for ch in w if ch not in _FA_NOT_CONSONANT)
    said = len(re.findall(r"(?:sh|kh|gh|[bcdfghjklmnpqrstvxzčšžġ])", stem.lower()))
    if said >= letters - 1:
        return
    pieces = [p for p in w.split("\u200c") if p]
    clitic = {"م": "m", "ت": "t", "ش": "š"}.get(pieces[-1]) if len(pieces) > 2 else None
    if clitic:
        pieces = pieces[:-1]                                    # مرده‌شوربرده‌م: the clitic, never the letter's name
    sounds = [_piece_sound(code, p, w) for p in pieces]
    if len(sounds) < 2 or not all(sounds):
        return
    item["alts"] = list(item.get("alts") or ()) + [{"sound": snd, "pos": "", "meaning": ""}]
    said = "-".join(re.sub(r"-y?e$", "", x) for x in sounds)
    if clitic:
        said += "-" + (clitic if said[-1:] in "aeiouā" else "a" + clitic)
    item.update(sound=said + tail, said="read in its pieces")


def _common_verb_form(code, word):
    """Is `word` a form of a common verb (_common_verbs)?  Then the spelling is mostly that verb, and a rarer noun of the
    same letters (کرد kord, Kurd: a0.8.7, 13 of the Words sample) does not take its reading from the own dictionary."""
    return bool(_common_verbs(code, word))


def _from_sources(code, word):
    for name, fn in SOURCES:
        try:
            got = [g for g in (fn(code, word) or ()) if g.get("sound")]
        except Exception:                                       # a source is a help, never a fault
            got = []
        if got:
            sounds = list(dict.fromkeys(g["sound"] for g in got))
            return {"sound": sounds[0], "source": got[0].get("source") or name,
                    "sure": LIKELY if len(sounds) == 1 else GUESS,
                    "alts": [{"sound": s, "pos": "", "meaning": ""} for s in sounds[1:]]}
    return None


# THE LANGUAGE'S OWN DICTIONARY'S WRITTEN PRONUNCIATIONS (the `dict` lane's B2: the Persian Wiktionary writes دست as
# /دَست/; the Arabic one keeps its entries under the vowelled spelling).  As that lane's file stands on 2026-12-22
# (`dict/<key>.own.<source>.db`): `entry(word, folded, pos, sound, hint, ...)`, `sound` the word WITH its vowels
# (آدَمیَّت), `hint` a partial one (مُ قِ رّ, not read).  Found by its name in the dictionaries' folder; read only.
RULE_OWN_DICTIONARY_SOUNDS = True
_OWN_DBS = {}


def own_dictionary_paths(code):
    """The language's own dictionaries in the dictionaries' folder (lookup.DICT_DIR): [path]."""
    try:
        import lookup                                           # noqa: E402
        key = languages.get_or_default(code).key
        folder = lookup.DICT_DIR
        return sorted(os.path.join(folder, f) for f in os.listdir(folder)
                      if f.startswith(key + ".own.") and f.endswith(".db"))
    except Exception:
        return []


def own_dictionary_sounds(code, word):
    """[{"sound", "source"}] of `word` by the language's own dictionaries' vowelled pronunciations (from_vowelled)."""
    if not RULE_OWN_DICTIONARY_SOUNDS:
        return []
    out = []
    # the contract's door (docs/glossing.md B): owndict.entries(code, word) -> [Entry] with `pron` (/دَست/), where
    # the `dict` lane's module is there; else the files as that lane built them on 2026-12-22 (below)
    try:
        import owndict                                          # noqa: E402
    except Exception:
        owndict = None
    if owndict is not None:
        # the module first; where it reads nothing (no source installed, a file of another shape, no entry of the
        # word itself), the files below.  Only the word's OWN entry: a written form's `pron` is its lemma's
        # (owndict.entries via="form"), and دستم is not dast.
        try:
            if owndict.available(code):
                for e in owndict.entries(code, word, via_forms=False) or ():
                    if e.get("via"):
                        continue
                    pron = (e.get("pron") or "").strip().strip("/[]").strip()
                    said = fa_vowelled(pron, need_marks=False) if languages.get_or_default(code).code == "fa" \
                        else from_vowelled(code, pron)
                    if said:
                        out.append({"sound": said, "source": e.get("source") or "the language's own dictionary"})
                if out:
                    return list({x["sound"]: x for x in out}.values())
        except Exception:                                       # a source is a help, never a fault
            out = []
    import sqlite3                                              # noqa: E402
    for path in own_dictionary_paths(code):
        try:
            st = os.stat(path)
            k = (path, st.st_mtime_ns)
            if k not in _OWN_DBS:
                c = sqlite3.connect("file:%s?mode=ro" % path, uri=True, check_same_thread=False)
                cols = {r[1] for r in c.execute("PRAGMA table_info(entry)")}
                _OWN_DBS[k] = c if {"word", "sound"} <= cols else None
            c = _OWN_DBS[k]
            if c is None:
                continue
            name = "the language's own dictionary"
            for (snd,) in c.execute("SELECT DISTINCT sound FROM entry WHERE word = ? AND sound != ''", (word,)):
                said = from_vowelled(code, snd) if languages.get_or_default(code).code != "fa" else \
                    fa_vowelled(snd, need_marks=False)
                if said:
                    out.append({"sound": said, "source": name})
        except Exception:                                       # a source is a help, never a fault
            continue
    return out


register_source("own", own_dictionary_sounds)


# THE PERSIAN SCRIPT WITH ITS VOWELS -> the classic letters (docs/lang/fa.md).  The convention of a vowelled Persian
# spelling (the books' marks, the Persian Wiktionary's /دَست/): every short vowel marked, sukun never written, a mark on
# a long vowel's letter an error -- so an unmarked consonant has no vowel after it, ا و ی unmarked after a consonant
# are ā u i, kasra + ی is ey, fatha + و is ow, a final ه after a kasra is the vowel e.
_FA_C = {"ب": "b", "پ": "p", "ت": "t", "ث": "s", "ج": "j", "چ": "č", "ح": "h", "خ": "x", "د": "d", "ذ": "z", "ر": "r",
         "ز": "z", "ژ": "ž", "س": "s", "ش": "š", "ص": "s", "ض": "z", "ط": "t", "ظ": "z", "ع": "'", "غ": "q", "ف": "f",
         "ق": "q", "ک": "k", "ك": "k", "گ": "g", "ل": "l", "م": "m", "ن": "n", "ه": "h", "ء": "'", "ئ": "'", "ؤ": "'",
         "ة": "t", "ۀ": "e-ye"}
_FA_V = {"\u064e": "a", "\u0650": "e", "\u064f": "o"}
_FA_TANWIN = "\u064b"
_FA_SHADDA = "\u0651"
_FA_SUKUN = "\u0652"


def fa_vowelled(word, need_marks=True):
    """A Persian word written with its short vowels -> its classic transliteration, or "" where it cannot be said
    (a letter this does not know, nothing vowelled at all).  A witness, not the line: what it reads is only as good
    as the marks.  `need_marks` False reads a word with no mark at all (a source that writes آب as it is said)."""
    w = unicodedata.normalize("NFC", (word or "").strip().strip("/[]"))
    w = w.replace("\u200c", "-").replace("ي", "ی").replace("ى", "ی")
    if not w or (need_marks and not any(ch in _FA_V or ch == _FA_TANWIN for ch in w)):
        return ""
    w = re.sub("(?<=خ)و(?=ا)", "", w)                         # خوا is xā: خواهد xāhad, خواب xāb
    out = []
    i, n = 0, len(w)
    prev_vowel = None                                           # the vowel just said: None after a bare consonant

    def mark_at(j):
        """The vowel mark (and a shadda) right after position j."""
        v, sh, k = None, False, j + 1
        while k < n and w[k] in (_FA_SHADDA, _FA_SUKUN, _FA_TANWIN) + tuple(_FA_V):
            if w[k] == _FA_SHADDA:
                sh = True
            elif w[k] in _FA_V:
                v = _FA_V[w[k]]
            elif w[k] == _FA_TANWIN:
                v = "an"
            k += 1
        return v, sh, k
    while i < n:
        ch = w[i]
        if ch == "-":
            out.append("-")
            prev_vowel, i = "-", i + 1
            continue
        start = i == 0 or w[i - 1] == "-"
        v, sh, k = mark_at(i)
        if ch == "آ":
            out.append("ā")
            prev_vowel, i = "ā", k
            continue
        if ch == "ا":
            if start:
                if v:
                    out.append(v if v != "an" else "an")
                elif k < n and w[k] == "ی":
                    out.append("i")
                    k += 1
                elif k < n and w[k] == "و":
                    out.append("u")
                    k += 1
                else:
                    out.append("a")
                prev_vowel = out[-1]
            elif v == "an":
                out.append("an")
                prev_vowel = "an"
            else:
                out.append("ā")
                prev_vowel = "ā"
            i = k
            continue
        if ch == "و":
            if start:
                out.append("v" + (v or ""))
                prev_vowel = v
            elif v:
                out.append(("vv" if sh else "v") + v)
                prev_vowel = v
            elif prev_vowel == "a" and out and out[-1].endswith("a"):
                out[-1] = out[-1][:-1] + "ow"                  # fatha + vav: jelow, towlid
                prev_vowel = None
            elif prev_vowel is None and out and out[-1] not in ("-",):
                out.append("u")
                prev_vowel = "u"
            else:
                out.append("v")
                prev_vowel = None
            i = k
            continue
        if ch == "ی":
            if start:
                out.append("y" + (v or ""))
                prev_vowel = v
            elif v:
                out.append(("yy" if sh else "y") + v)
                prev_vowel = v
            elif prev_vowel == "e":
                out.append("y")
                prev_vowel = None
            elif prev_vowel in ("ā", "u", "o", "a"):
                out.append("y")
                prev_vowel = None
            else:
                out.append("i")
                prev_vowel = "i"
            i = k
            continue
        if ch == "ه" and (k >= n or w[k] == "-") and prev_vowel in ("e", "a") and not v:
            i = k                                               # خانِه: the final ه is the vowel already said
            continue
        if ch in _FA_C:
            c = _FA_C[ch]
            if v == "e" and (k >= n or w[k] == "-") and i > 0:
                v = "-e"                                        # a kasra that ends the word: the ezafe (بِینِ beyn-e)
            out.append((c + c if sh else c) + (v or ""))
            prev_vowel = v
            i = k
            continue
        if ch in _FA_V or ch in (_FA_SHADDA, _FA_SUKUN, _FA_TANWIN):
            i += 1
            continue
        return ""
    return "".join(out)


def from_vowelled(code, vowelled):
    """A vowelled spelling -> the line's letters: Persian by fa_vowelled, Arabic by wordsound.vowelled_ar (its own
    pausal form, the case vowel off, as the line says it); "" for another language or what cannot be said."""
    key = languages.get_or_default(code).code
    if key == "fa":
        return fa_vowelled(vowelled)
    if key == "ar":
        import wordsound                                        # noqa: E402
        try:
            return wordsound.ar_pausal(wordsound.vowelled_ar(vowelled))
        except Exception:
            return ""
    return ""


# ---------------------------------------------------------------- the scheme

# THE CLASSIC LETTERS -> IPA (docs/lang/<code>.md's {{?ipa}} rules): a letter for a letter, longest first.  Stress is
# not written (fa.md: "leave it out where in doubt"; ar.md: not written).  Hindi's IPA has no table here: its
# classic line is written and its IPA left for the `voc` writer (handover).
_IPA = {
    "fa": [("ā", "ɒː"), ("č", "tʃ"), ("j", "dʒ"), ("š", "ʃ"), ("ž", "ʒ"), ("q", "ɢ"), ("'", "ʔ"), ("ʼ", "ʔ"),
           ("ʻ", "ʔ"), ("r", "ɾ"), ("g", "ɡ"), ("y", "j"), ("a", "æ"), ("ē", "e"), ("ō", "o"), ("ī", "i"),
           ("ū", "u")],
    "ar": [("ā", "aː"), ("ī", "iː"), ("ū", "uː"), ("ē", "eː"), ("ō", "oː"), ("ʾ", "ʔ"), ("ʿ", "ʕ"), ("ḥ", "ħ"),
           ("ḫ", "x"), ("ġ", "ɣ"), ("š", "ʃ"), ("j", "dʒ"), ("ṯ", "θ"), ("ḏ", "ð"), ("ṣ", "sˤ"), ("ḍ", "dˤ"),
           ("ṭ", "tˤ"), ("ẓ", "ðˤ"), ("y", "j")],
}


def _ipa_letters(code, s):
    table = _IPA[code]
    out, i = [], 0
    while i < len(s):
        for a, b in table:
            if s.startswith(a, i):
                out.append(b)
                i += len(a)
                break
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def to_ipa(code, sound):
    """A word's classic sound -> the IPA of the language's file, or the sound unchanged where there is no table.
    Arabic: a doubled consonant is written long (muʿallim > muʕalːim), the article assimilated before a sun letter
    is the long consonant (aš-šams > ʃːams), a hamza opens a word that starts with a vowel (amal > ʔamal)."""
    key = languages.get_or_default(code).code
    if not sound or key not in _IPA or sound == GAP:
        return sound
    s = unicodedata.normalize("NFC", sound)
    if key == "ar":
        # the article assimilated before a sun letter is the long consonant: aš-šams > ššams > ʃːams, ṭ-ṭullāb
        s = re.sub(r"(?:(?<=^)|(?<=\s))a?(ṭ|ḍ|ḏ|ṯ|ṣ|ẓ|š|[tdnrszl])-(?=\1)", r"\1", s)
        s = re.sub(r"(?<=\s)al-", "l-", s)                                  # madiːnat l-malik: elided after a word
        s = re.sub(r"(?:(?<=^)|(?<=\s))(?=[aiuāīū])", "ʔ", s)                 # amal > ʔamal
        out = _ipa_letters("ar", s)
        out = re.sub(r"(tˤ|dˤ|sˤ|ðˤ|tʃ|dʒ|[bcdfghklmnpqrstvwxzθðħʕʔɣʃj])(?:-?)\1", r"\1ː", out)
        return out
    return _ipa_letters(key, s)


# ---------------------------------------------------------------- one sentence

def _level(item):
    """How sure one word of the line is (see the module's text)."""
    if item.get("gap") or not item.get("sound"):
        return NONE
    if item.get("guess"):
        return GUESS
    how = item.get("how") or ""
    alts = item.get("alts") or ()
    if how == "text":
        return LIKELY if item.get("source") == "text" else CHOSEN   # a word the text alone writes; a choice it made
    if how == "vocaliser":
        return CHOSEN if alts else LIKELY                       # a choice among the line's; a word it alone read
    if item.get("source") and item["source"] not in ("dictionary", "rule", "analyzer", "name", "letters", "text"):
        return LIKELY                                           # a list's, a split word's, a source of SOURCES
    if how in _HOW_SURE and not alts:
        return SURE
    if how in _HOW_SURE or how in _HOW_CHOSEN or how == "name":
        return CHOSEN
    if how in _HOW_LIKELY:
        return LIKELY
    return GUESS if alts else SURE


def _source(item):
    if item.get("source"):
        return item["source"]
    if item.get("from"):
        return "list"
    how = item.get("how") or ""
    if how in ("analyzer", "vocaliser"):
        return "analyzer"
    if how == "name" or item.get("pos") == "name":
        return "name"
    if how == "letters":
        return "letters"
    if how == "particle":
        return "rule"
    return "dictionary"


def _installed(code, which):
    """Is this computer's `which` ("dictionary", "analyzer", "list") there for `code`?"""
    try:
        if which == "dictionary":
            import lookup                                       # noqa: E402
            return bool(lookup.available(code))
        if which == "list":
            import soundlist                                    # noqa: E402
            return bool(soundlist.installed_lists(code))
        if which == "analyzer":
            ga = sys.modules.get("getanalysis")
            folder = getattr(ga, "FOLDER", None) or os.path.join(os.path.dirname(HERE), "analysis")
            if "analyzer" not in sys.modules and not (os.path.isdir(folder) and os.listdir(folder)):
                return False
            import analyzer                                     # noqa: E402
            return bool(analyzer.available(languages.get_or_default(code).key))
    except Exception:
        return False
    return False


# the danda read as a full stop (one character for one, so every offset stays): the look-up reads a word repeated
# before a final danda as unread (यह पीतल की है। यह मेरी है। -> "yah merī …"; with "." -> "merī hai."). The line's own
# fault, in lib/lookup.py (lane units); not where a pack keys its tables by the sentence as written
RULE_DANDA_AS_STOP = True


def _read_as(text, pack):
    if not RULE_DANDA_AS_STOP or pack is not None:
        return text
    return text.replace("\u0964", ".").replace("\u0965", ".")


# a0.8.7 (the sound lane, turn 3; the coordinator, with lane `units`' count): ONCE THE TEXT GIVES ITS VOWELS, THE PARSE'S
# EZAFE COSTS MORE THAN IT ADDS.  On the yardstick's 600 chunks (the analyzer level, the text as written) the 20 ezafes
# the parse alone put on a chunk's last word were all wrong (be-šin-e, dustān-e, fahmidam-e), and 11 of 13 on a word
# that writes its vowels but no kasra (zendegi-ye marg, salām-e).  So the parse's ezafe is not said:
#   - ON A CHUNK'S LAST WORD, unless what it links, the next chunk's first word, is an adjective that qualifies it
#     (amod; the sentence's parse, never the chunk's): a glosser cuts a chunk where a phrase ends;
#   - ON A WORD THAT WRITES ITS VOWELS AND NO KASRA: the text says it has none (a word ending in ه excepted, whose
#     kasra is not written on it: رُتبِه rotbe-ye).
# A written ezafe (a kasra, ۀ, ه‌ی) and the dictionary's own are the line's and stay.
RULE_PARSE_EZAFE_CHUNK_END = True
RULE_PARSE_EZAFE_MARKED = True
# the Words line: a table a pack gives (even an empty one) is kept whole, never added to by this computer's parse
RULE_PACK_EZAFE_KEPT = True


def _guard_parse_ezafe(text, ezafe, links, stops):
    """The parse's ezafe `ezafe` (end offsets in `text`) without the ones the chunks and the written vowels rule out."""
    out = set()
    for e in ezafe:
        a = e
        while a > 0 and not text[a - 1].isspace():
            a -= 1
        word = text[a:e]
        bare = re.sub("[\u064b-\u0652\u0670]", "", word)
        if RULE_PARSE_EZAFE_MARKED and _FA_MARKS.search(word) and not word.endswith("\u0650") \
                and not bare.endswith(("ه", "ة")):
            continue
        if RULE_PARSE_EZAFE_CHUNK_END and stops and any(
                e <= s and not any(unicodedata.category(ch)[0] in "LN" for ch in text[e:s]) for s in stops) \
                and (links or {}).get(e) != "ADJ:amod":
            continue
        out.add(e)
    return out


def _line_words(code, text, other, english, use_analyzer, pack, _depth=0, analysis=None, stops=(), given=None):
    """The Words line's reading of a whole sentence, word by word: [{"at", "end", "w", "sound", "s", "how", "said",
    "alts", "guess", "from", "gap", "lean"}] and what it was read with.  Read with wordgen.GLOSS_LINE set: the rules
    the glosser's line has and the Words line has not (a0.8.7: تو before a second person, a possessor before a verb)."""
    import wordgen                                              # noqa: E402
    token = wordgen.GLOSS_LINE.set(True)
    try:
        return _line_words_read(code, text, other, english, use_analyzer, pack, _depth, analysis, stops, given)
    finally:
        wordgen.GLOSS_LINE.reset(token)


def _line_words_read(code, text, other, english, use_analyzer, pack, _depth=0, analysis=None, stops=(), given=None):
    import wordgen                                              # noqa: E402
    L = languages.get_or_default(code)
    key = L.code
    readings = ezafe = choice = parse = listed = None
    used = {"analyzer": False, "pack": False}
    kept = False
    if given is not None:
        # the Words line (words_sounds): what the pack stores, read by the caller from it, first
        readings, ezafe, choice, parse, listed = (given.get(k) for k in ("readings", "ezafe", "choice", "parse",
                                                                        "listed"))
        used["pack"] = any(v for v in (readings, ezafe, choice, listed))
        # a pack's own table (wordgen.pack_ezafe: an empty set where its parse found none) is the sentence's ezafe on
        # every computer: this one's parse adds none to it (a0.8.7, core's full set-up: the Words line drew
        # ketāb-e bozorg where the pack said ketāb bozorg, only where the analyzer is installed)
        kept = RULE_PACK_EZAFE_KEPT and ezafe is not None
    elif pack is not None:
        readings, ezafe = wordgen.pack_readings(pack, text), wordgen.pack_ezafe(pack, text)
        choice, listed = wordgen.pack_choice(pack, text), wordgen.pack_listed(pack, text)
        used["pack"] = True
    if analysis is not None and getattr(analysis, "ok", False) and getattr(analysis, "text", text) == text:
        try:
            if key == "fa":
                import wordezafe                                # noqa: E402
                parse = parse if choice is not None else wordgen.parse_of(analysis)
                if not ezafe and not kept:
                    links = wordezafe.ezafe_links(analysis)
                    ezafe = _guard_parse_ezafe(text, set(wordezafe.dictionary_guard(code, text, sorted(links))),
                                               links, stops) or None
            elif key == "ar" and choice is None:
                import wordsound                                # noqa: E402
                choice = {a: dict(c, alts=c.get("alts") or []) for (a, _b), c in
                          wordsound.analyzer_choices(L.key, text, analysis).items()}
            used["analyzer"] = True
        except Exception:                                       # an analysis is a help, never a fault
            pass
    elif use_analyzer:
        if key == "fa":
            if choice is None:
                parse = wordgen.line_parse(code, text)
            if not ezafe and not kept:
                import wordezafe                                # noqa: E402
                links = wordezafe.parsed_links(code, text)
                ezafe = _guard_parse_ezafe(text, set(links), links, stops) or None
            used["analyzer"] = bool(parse or ezafe)
        elif key == "ar" and choice is None:
            import wordarabic                                   # noqa: E402
            choice = wordarabic.line_choice(code, text)
            used["analyzer"] = bool(choice)
    said, spots = wordgen._sentence_reading(code, _read_as(text, pack), None, readings, ezafe, choice, None, parse,
                                            english if key == "ar" else None, other, listed)
    ws = [w for w in said.get("translit_words") or () if not w.get("p")]
    out = []
    if len(ws) == len(spots):
        for (a, b, tr), w in zip(spots, ws):
            item = {k: w[k] for k in ("how", "said", "alts", "guess", "guess_end", "from", "pos", "lean", "full")
                    if w.get(k)}
            item.update(at=a, end=b, w=text[a:b], sound=tr, gap=not tr)
            if "s" in w:
                item["s"] = re.sub(r"[.,;:!?\"]+$", "", w["s"])
            out.append(item)
    else:
        # the line withheld (fewer than two words in three read): the sounds stand, the facts come from the tokens
        try:
            toks = wordgen.sentence_tokens(code, text, readings, choice=choice, parse=parse, other=other,
                                           listed=listed, **({"english": english} if key == "ar" else {}))
        except TypeError:
            toks = wordgen.sentence_tokens(code, text) or []
        info = {}
        for t in toks or ():
            if len(t) > 4 and t[4]:
                info.setdefault(t[0], t[4])
        for a, b, tr in spots:
            i = info.get(a) or {}
            item = {k: i[k] for k in ("how", "said", "alts", "guess", "from", "pos") if i.get(k)}
            if i.get("list_guess"):
                item["guess"] = i["list_guess"]
            item.update(at=a, end=b, w=text[a:b], sound=tr, gap=not tr)
            out.append(item)
    if key == "fa" and any(it["gap"] for it in out) and not _depth:
        out = _split_again(code, text, out, other, english, use_analyzer, pack, used)
    for item in out:
        if not item["gap"]:
            _past_stem_first(code, item)
            _own_witness(code, item)
            if key == "fa":
                if not _depth:
                    _fa_pieces_lost(code, item)
                _fa_scheme(item)
                _fa_no_ezafe(item)
                item["sound"] = _fa_final_h(item["w"], item["sound"])
            continue
        got = _from_sources(code, item["w"])
        if got:
            item.update(sound=got["sound"], gap=False, source=got["source"], how="", alts=got["alts"])
            if got["sure"] == GUESS:
                item["guess"] = "this source gives more than one sound"
    return out, used


# A WORD THE SOURCE RAN TOGETHER OR SPLIT BY A MARK (Persian, the books' older spelling: بمن, بکسی, چنددقیقه, دوماه,
# «گفتم:باید» with no space after the colon): a gap the line leaves is cut where SURE, the sentence read again with the
# pieces apart (so its neighbours are chosen with it: دو ماه پیش is "ago", no ezafe), and the pieces' sounds joined
# back on the word -- with a hyphen after the preposition به written on (be-man), a space otherwise.
RULE_SPLIT_AGAIN = True
_INNER_MARK = re.compile(r"(?<=\w)[:،,؛;.!?؟](?=\w)")
_SPLIT_RANK = 3000                                             # both pieces among the commonest words


def _rank(code, w):
    import wordgen                                              # noqa: E402
    return wordgen.headword_rank(code, w)


def _reads_alone(code, w):
    """The one sound the line gives `w` read as a sentence of one word, or ""."""
    import wordgen                                              # noqa: E402
    try:
        toks = wordgen.sentence_tokens(code, w)
    except Exception:
        return ""
    if not (len(toks) == 1 and toks[0][3] and toks[0][1] - toks[0][0] == len(w)):
        return ""
    info = toks[0][4] if len(toks[0]) > 4 else None
    if isinstance(info, dict) and info.get("spoken_form"):
        return ""                                               # a spoken form's rule-made sound proves no stem
    return toks[0][3]                                           # (خیالا: xiyāl-ā, so خیالات is never xiyāl-ā-t)


def _alone_sounds(code, w):
    """Every sound the line could give `w` read as a sentence of one word: its choice and its alternatives."""
    import wordgen                                              # noqa: E402
    try:
        toks = wordgen.sentence_tokens(code, w)
    except Exception:
        return set()
    if not (len(toks) == 1 and toks[0][3] and toks[0][1] - toks[0][0] == len(w)):
        return set()
    info = toks[0][4] if len(toks[0]) > 4 else None
    if isinstance(info, dict) and info.get("spoken_form"):
        return set()
    return {toks[0][3]} | {a.get("sound") for a in ((info or {}).get("alts") or []) if a.get("sound")} \
        if isinstance(info, dict) else {toks[0][3]}


def _cuts(code, word):
    """Where to cut one unread Persian word: [offsets inside it] where sure, else []."""
    import lookup                                               # noqa: E402
    L = languages.get_or_default(code)
    bare = lookup._bare(word, L) or ""
    lead = word.find(bare) if bare else 0
    if not bare:
        return []
    marks = [m.end() for m in _INNER_MARK.finditer(bare)]
    if marks:
        return [lead + m for m in marks]
    if "\u200c" in bare:
        return [lead + i + 1 for i, ch in enumerate(bare) if ch == "\u200c" and i + 1 < len(bare)]
    if " " in bare:                                             # a phrase the line took whole and has no sound for
        return [lead + i + 1 for i, ch in enumerate(bare) if ch == " " and i + 1 < len(bare)]   # (دوست دارم, یه ذره)
    found = []
    for i in range(1, len(bare)):
        a, b = bare[:i], bare[i:]
        if a == "ب" and len(b) >= 2 and _rank(code, b) and _reads_alone(code, b):
            found.append((0, i))                               # بمن: be-man, بکسی: be-kasi
        elif len(a) >= 2 and len(b) >= 2 and 0 < _rank(code, a) <= _SPLIT_RANK and 0 < _rank(code, b) <= _SPLIT_RANK \
                and _reads_alone(code, a) and _reads_alone(code, b):
            found.append((max(_rank(code, a), _rank(code, b)), i))
    if not found:
        return []
    found.sort()
    # several cuts: the one whose rarer piece is the commoner, and only where it is clearly so (دو|ماه, not دوم|اه)
    if len(found) > 1 and found[1][0] < 4 * max(1, found[0][0]):
        return []
    return [lead + found[0][1]]


def _split_again(code, text, words, other, english, use_analyzer, pack, used):
    if not RULE_SPLIT_AGAIN:
        return words
    cuts = []
    for it in words:
        if it["gap"]:
            cuts += [it["at"] + c for c in _cuts(code, it["w"])]
    if not cuts:
        return words
    cuts = sorted(set(cuts))
    new, back, prev = [], [], 0
    for c in cuts:
        piece = text[prev:c]
        new.append(piece)
        back += list(range(prev, c))
        if text[c - 1] == "\u200c":
            new[-1] = piece[:-1] + " "                         # the ZWNJ itself becomes the space
            new.append("| ")                                   # (and a bar, or the phrase joins again: دوست‌دارم)
            back += [-1, -1]
        elif text[c - 1] == " ":                               # a space the phrase spans: a bar keeps the words apart
            new.append("| ")                                   # (two spaces still join it; a bar reads both alone)
            back += [-1, -1]
        else:
            new.append(" ")
            back.append(-1)
        prev = c
    new.append(text[prev:])
    back += list(range(prev, len(text)))
    text2 = "".join(new)
    try:
        again, used2 = _line_words(code, text2, other, english, use_analyzer, pack, _depth=1)
    except Exception:
        return words
    used["analyzer"] = used.get("analyzer") or used2.get("analyzer")
    out = []
    for it in words:
        inside = [w for w in again if back[w["at"]] >= it["at"] and back[w["end"] - 1] < it["end"]]
        if it["gap"] and len(inside) > 1 and all(not w["gap"] or text2[w["at"]:w["end"]] == "ب" for w in inside):
            parts = []
            for k, w in enumerate(inside):
                between = text2[inside[k - 1]["end"]:w["at"]] if k else ""
                mark = "".join(ch for ch in between if not ch.isspace() and ch != "|").translate(_LATIN)
                if k and mark:
                    parts[-1] += mark
                    parts.append(" ")
                elif k:
                    zw = text[back[inside[k - 1]["end"]]] == "\u200c" if back[inside[k - 1]["end"]] >= 0 else False
                    parts.append("-" if zw or text2[inside[k - 1]["at"]:inside[k - 1]["end"]] in ("ب", "به") else " ")
                parts.append("be" if text2[w["at"]:w["end"]] == "ب" else w["sound"])
            joined = re.sub(r" ?- ?", "-", "".join(parts)).replace("  ", " ")
            level = weakest([_level(w) for w in inside if text2[w["at"]:w["end"]] != "ب"] + [LIKELY])
            out.append(dict(it, sound=joined, gap=False, how="", source="split",
                            guess="read as two words the text runs together" if level == GUESS else None,
                            alts=[]))
            if out[-1]["guess"] is None:
                out[-1].pop("guess")
            continue
        twin = next((w for w in again if back[w["at"]] == it["at"] and back[w["end"] - 1] == it["end"] - 1), None)
        out.append(dict(twin, at=it["at"], end=it["end"], w=it["w"]) if twin else it)
    return out


# THE HYPHENS OF `tr` (docs/lang/fa.md: "Hyphenate transparent morphology: mi-, nemi-, be-, na-, ezafe -e/-ye, plural
# -hā, indefinite -i, clitic pronouns -am -et -eš ..."): the line writes a word's sound as the dictionary does
# (bešenāsam, dastam); `tr` parts what is plainly there.  Only where the pieces prove it: the word is not a headword
# of its own (شکم is "belly", not šek-am), the piece left reads alone with exactly the sound the ending leaves.
RULE_FA_HYPHENS = True
# a word ending in a clitic pronoun takes no ezafe (اطاقم: otāq-am, never otāq-am-e): only the parse's guessed one is
# taken off, a written one stays (the line's rule is wordezafe's; this guard is the glossing's, proposed for the line)
RULE_NO_EZAFE_AFTER_CLITIC = True
_FA_ENDS = [("مان", ("emān", "mān")), ("تان", ("etān", "tān")), ("شان", ("ešān", "šān")),
            ("یم", ("yam",)), ("یت", ("yat",)), ("یش", ("yaš",)),
            ("م", ("am", "m")), ("ت", ("at", "t")), ("ش", ("aš", "š")),
            ("ها", ("hā",)), ("ی", ("i",))]
_FA_PREFIX = (("ب", ("be", "bo")), ("ن", ("na", "ne")))
_OWN = {}


def _own_headword(code, word):
    """Is `word` a headword of the dictionary as it stands (its own entry, not a form reached by taking a piece off)?"""
    k = (code, word)
    if k not in _OWN:
        try:
            import lookup                                       # noqa: E402
            import wordgen                                          # noqa: E402
            L = languages.get_or_default(code)
            r = wordgen.looked(code, word) or {}
            ws = r.get("words") or []
            _OWN[k] = bool(len(ws) == 1 and any(lookup._fold(h.get("headword") or "", L) == lookup._fold(word, L)
                                                for h in ws[0].get("hits") or ()))
        except Exception:
            _OWN[k] = True
        if len(_OWN) > 20000:
            _OWN.clear()
    return _OWN.get(k, True)


def _noun_like(code, word):
    try:
        import lookup                                           # noqa: E402
        import wordgen                                          # noqa: E402
        ws = (wordgen.looked(code, word) or {}).get("words") or []
        return len(ws) == 1 and any((h.get("pos") or "") in ("noun", "adj") for h in ws[0].get("hits") or ())
    except Exception:
        return False


def _verb_hits(code, word):
    try:
        import lookup                                           # noqa: E402
        import wordgen                                          # noqa: E402
        ws = (wordgen.looked(code, word) or {}).get("words") or []
        return [h for h in (ws[0].get("hits") or ()) if (h.get("pos") or "") == "verb"] if len(ws) == 1 else []
    except Exception:
        return []


_CLITIC_ENDS = {"مان", "تان", "شان", "یم", "یت", "یش", "م", "ت", "ش"}


def fa_hyphens(code, word, sound, depth=0, allowed=None):
    """A Persian word's sound with the hyphens of `tr` (above), or the sound as it was.  A verb keeps its endings
    (be-šenāsam: the person is no clitic); one clitic, then the plural, then nothing (ketāb-hā-yam)."""
    if not RULE_FA_HYPHENS or not sound or not word or depth > 3 or " " in sound:
        return sound
    if allowed is None:
        allowed = {e for e, _s in _FA_ENDS}
        verbs = _verb_hits(code, word.replace("\u200c", ""))
        bare = word.replace("\u200c", "")
        end = next((e for e in sorted(_CLITIC_ENDS, key=len, reverse=True) if bare.endswith(e) and len(bare) > len(e) + 1),
                   "")
        if verbs and not (RULE_HYPHENS_VERB_OWN_SOUND and end and all(h.get("of_form") for h in verbs) and
                          sound.replace("-", "") not in {h["of_form"].replace("-", "") for h in verbs} and
                          _noun_like(code, bare[:-len(end)])):
            allowed = set()                                     # سرم read saram, not the verb's soram: its ending stays
    word = word.replace("\u200c", "")
    if "-" in sound and depth == 0:
        head, _, rest = sound.partition("-")
        if rest in ("e", "ye"):                                 # the ezafe: hyphenate the word before it
            base = re.sub("[\u0650\u0654]$", "", word).replace("ۀ", "ه")
            if rest == "ye" and base.endswith("ی") and head[-1:] in "aeiouā" and len(base) > 2:
                base = base[:-1]                                # کتابهای: the glide's ی is the ezafe's
            return fa_hyphens(code, base, head) + "-" + rest   # the word before its ezafe, as a word
        return sound
    for end, sounds in _FA_ENDS:
        if end not in allowed or not word.endswith(end) or len(word) - len(end) < 2:
            continue
        for es in sounds:
            if not sound.endswith(es) or len(sound) <= len(es):
                continue
            base, bs = word[:-len(end)], sound[:-len(es)]
            if _own_headword(code, word) and depth == 0:
                return sound
            if end == "ی" and not _noun_like(code, base):
                continue                                        # هری is Harry, not har-i: -i only on a noun or adjective
            alone = _reads_alone(code, base)
            if RULE_HYPHENS_ANY_STEM_SOUND and alone and alone.replace("-", "") != bs.replace("-", "") and \
                    bs.replace("-", "") in {x.replace("-", "") for x in _alone_sounds(code, base)}:
                alone = bs                                      # چپش čapaš: چپ alone reads čup, čap is its too
            if alone and alone.replace("-", "") == bs.replace("-", ""):
                piece = es if not (es[0] in "aeiou" and bs[-1:] in "aeiouā") else es
                nxt = {"ها"} if end in _CLITIC_ENDS or end == "ی" else set()
                return fa_hyphens(code, base, alone, depth + 1, nxt) + "-" + piece
    if depth == 0:
        for letter, pres in _FA_PREFIX:
            if not word.startswith(letter) or word.startswith(("نمی", "بی")):
                continue
            for pre in pres:
                if not sound.startswith(pre) or len(sound) <= len(pre) + 1:
                    continue
                hits = _verb_hits(code, word)
                if hits and all(not (h.get("headword") or "").startswith(letter) for h in hits):
                    return pre + "-" + sound[len(pre):]
    return sound


# a0.8.7 (the readings step's cost): a word's hyphens are the word's and its sound's alone (and the dictionary's), and a
# pack asks them of the same words thousands of times: kept per dictionary file, as wordgen.looked keeps its look-ups.
RULE_HYPHENS_MEMO = True
# a0.8.7 (core's first plain read, fa-en 65, 79 once mended): a word that is also a verb's form keeps its ending where
# its sound is not the verb's (سرم saram, not soram: sar-am); the stem may be read as any of its own sounds (چپ alone
# reads čup, and čap is one of them: čap-aš)
RULE_HYPHENS_VERB_OWN_SOUND = True
RULE_HYPHENS_ANY_STEM_SOUND = True
_HYPHENS, _HYPHENS_MAX = {}, 40000


def _hyphens_kept(code, word, sound):
    """fa_hyphens(code, word, sound), remembered (RULE_HYPHENS_MEMO)."""
    if not (RULE_HYPHENS_MEMO and RULE_FA_HYPHENS):
        return fa_hyphens(code, word, sound)
    import lookup                                               # noqa: E402
    try:
        st = os.stat(lookup.path_for(code))
        stamp = (st.st_mtime_ns, st.st_size)
    except Exception:                                           # noqa: BLE001
        stamp = None
    key = (lookup.DICT_DIR, str(code), word, sound, stamp)
    if key not in _HYPHENS:
        if len(_HYPHENS) >= _HYPHENS_MAX:
            _HYPHENS.clear()
        _HYPHENS[key] = fa_hyphens(code, word, sound)
    return _HYPHENS[key]


# A LONG SENTENCE IN WINDOWS.  The dictionary's look-up reads at most 24 words at once (lookup.py: "a chunk is 2-6
# words; this is a guard"), and a book's sentence runs to 70 (Hedayat): read whole, every word after the 24th was a
# gap.  So a sentence of more than WINDOW words is read in pieces cut at its clause marks (، , ؛ ; : – — and the
# like), a piece still too long at its spaces; the ezafe and the line's rules do not reach across a clause mark.
WINDOW = 20
_CLAUSE = re.compile(r"[،,؛;:–—\-]\s+|\s+[–—]\s*|[.!?؟]\s+")


def _windows(code, text, other, english, use_analyzer, pack, analysis, stops=(), given=None):
    if len(text.split()) <= WINDOW or given is not None:      # the Words line: read whole (look_up's `whole`)
        return _line_words(code, text, other, english, use_analyzer, pack, analysis=analysis, stops=stops,
                           given=given)
    cuts = [0]
    for m in _CLAUSE.finditer(text):
        cuts.append(m.end())
    cuts.append(len(text))
    pieces = []
    for a, b in zip(cuts, cuts[1:]):
        if a >= b:
            continue
        seg = text[a:b]
        words = list(re.finditer(r"\S+", seg))
        while len(words) > WINDOW:                              # no clause mark: at a space, WINDOW words a piece
            cut = words[WINDOW - 1].end()
            pieces.append((a, a + cut))
            a += cut
            seg = text[a:b]
            words = list(re.finditer(r"\S+", seg))
        pieces.append((a, b))
    # pieces short enough are put back together up to WINDOW words, so a clause keeps its neighbours
    joined = []
    for a, b in pieces:
        if joined and len(text[joined[-1][0]:b].split()) <= WINDOW:
            joined[-1] = (joined[-1][0], b)
        else:
            joined.append((a, b))
    out, used = [], {"analyzer": False}
    for a, b in joined:
        seg = text[a:b]
        lead = len(seg) - len(seg.lstrip())
        part = seg.strip()
        if not part:
            continue
        got, u = _line_words(code, part, other, english, use_analyzer, pack,
                             stops=[x - a - lead for x in stops if a + lead < x <= b])
        used["analyzer"] = used["analyzer"] or u.get("analyzer")
        for w in got:
            w["at"] += a + lead
            w["end"] += a + lead
        out += got
    return out, used


def _locate(sentence, chunks):
    """[(start, end)] of each chunk in the sentence, in order; None for one not found there (it is read alone)."""
    spans, at = [], 0
    for c in chunks:
        if isinstance(c, (list, tuple)):
            spans.append((int(c[0]), int(c[0]) + int(c[1])))
            continue
        c = (c or "").strip()
        i = sentence.find(c, at) if c else -1
        if i < 0:
            spans.append(None)
            continue
        spans.append((i, i + len(c)))
        at = i + len(c)
    return spans


# the Latin marks `tr` is written with; quotation marks are left out of it (the text shows them; an opening one would
# stand before no sound)
_LATIN = str.maketrans({"؟": "?", "،": ",", "؛": ";", "٫": ".", "۔": ".", "।": ".", "॥": ".", "«": None, "»": None,
                        '"': None, "“": None, "”": None, "„": None, "‘": None, "’": None})


def _chunk_line(text, lo, hi, words, scheme, code, spoken):
    """A chunk's tr: its words' sounds in order, the punctuation of the chunk as written (in the Latin marks tr is
    written with), a gap as "…"."""
    inside = [w for w in words if w["at"] >= lo and w["end"] <= hi]
    parts, at = [], lo
    for w in inside:
        between = text[at:w["at"]]
        p = "".join(ch for ch in between if not ch.isspace() and unicodedata.category(ch)[0] not in "LNM")
        if p and parts:
            parts[-1] += p.translate(_LATIN)
        elif p:
            parts.append(p.translate(_LATIN))
        snd = w["sound"] if not w["gap"] else GAP
        if spoken and "s" in w:
            if w["s"] == "" and w.get("lean"):
                at = w["end"]
                continue                                        # said with the word before (است, را)
            snd = w["s"] or snd
        if not w["gap"]:
            snd = w.get("tr") or snd
        if scheme == "ipa" and not w["gap"]:
            snd = to_ipa(code, snd)
        parts.append(snd)
        at = w["end"]
    tail = "".join(ch for ch in text[at:hi] if not ch.isspace() and unicodedata.category(ch)[0] not in "LNM")
    if tail and parts:
        parts[-1] += tail.translate(_LATIN)
    return " ".join(p for p in parts if p), inside


# a0.8.7 (the sound lane, turn 2; the coordinator, from `core`'s first end-to-end run): WHERE THE TEXT WRITES ITS
# VOWELS, THEY ARE THE FIRST WITNESS.  A book's sentence written with its short vowels (سَرِ میزِ اِسلیتَرین) was read as
# if bare: the line's choice among a word's sounds, a word no source has.  Its written vowels now (1) read a word the
# line could not (eslitarin, before any letters' guess), and (2) choose among the line's sounds the one they spell
# (fa_vowelled, exact, the ezafe kept the line's); never against a closed rule, the analyzer or the sentence's cues.
RULE_TEXT_VOWELS_FIRST = True
_FA_MARKS = re.compile("[\u064e\u064f\u0650]")

# ARABIC'S WRITTEN VOWELS (a0.8.7, turn 5): the line read a vowelled word as if bare (تَجَاهُلٌ tajāhala, نَطَحُوا by
# its letters).  Where the text writes a word's vowels, they choose among the line's sounds the one they spell; where
# the word is vowelled whole and none is spelt, its own reading replaces the line's (wordsound.vowelled_ar, said in
# pause as the line says a word, with ة as -a, an attached pronoun's -hu kept, a verb's final vowel kept where the
# line had it).  A diacritiser's text (the analyzer level's) is such a text.
RULE_AR_TEXT_VOWELS = True
_AR_MARKS = re.compile("[\u064b-\u0652]")
_AR_LETTER = re.compile("[\u0621-\u064a\u0671]")


def _ar_key(x):
    import wordsound                                            # noqa: E402
    x = wordsound.ar_pausal(re.sub(r"[-\s]", "", x or ""))
    x = re.sub(r"at$", "a", x)
    x = re.sub(r"^([wfbk])ā?a?l", r"\1al", x)                 # وَالوَلَد: wa-l-walad, never wāl-
    x = re.sub(r"^a(?=l|(.)\1)", "", x)                        # the article's a after a vowel (ilā l-madrasa)
    return re.sub(r"(?<=[^aiuāīū])[aiu]$", "", x)


def _ar_whole(word):
    """Every consonant of `word` carries its mark (the last letter may go without; ا ى آ never need one, nor a و ي
    after the damma or kasra that makes it a long vowel): a word vowelled whole."""
    units = re.findall("([\u0621-\u064a\u0671])([\u064b-\u0652]*)", word)
    if not units:
        return False
    for k, (ch, marks) in enumerate(units):
        if marks or k == len(units) - 1 or ch in "اىآٱ":
            continue
        if ch in "وي" and k and re.search("[\u064f\u0650]$", units[k - 1][1]):
            continue
        return False
    return True


def _ar_in_pause(word, sound):
    """A vowelled word's sound as the line says a bare one, in pause, by the word's own last mark: a tanwīn -un -in
    goes (tāmmun tāmm; -an stays, kaʾsan), ة is -a (madrasa) or -āh after ā (ḥayāh), a written case kasra goes, and a
    damma on a word with the article; a verb's -a and -u stay, an attached pronoun's -hu -hi stays (yadihi)."""
    marks = re.findall("[\u064b-\u0650]", re.sub(".*[\u0621-\u064a\u0671]", "", word))   # a vowel, never ّ ْ
    last = marks[-1] if marks else ""
    bare = _AR_MARKS.sub("", word).replace("\u0640", "")
    s = sound
    if last == "\u064c" or (last == "\u064d" and not re.search("ا.\u064d$", word.replace("\u0651", ""))):
        s = re.sub(r"[ui]n$", "", s)                            # غَالٍ ġālin, a defective noun: its -in stays
    if bare.endswith("ة"):
        s = re.sub(r"āt[aiu]?n?$", "āh", s)                     # حياة ḥayāh, as the line says it bare
        s = re.sub(r"(?<!ā)at[aiu]?n?$", "a", s)
        return s
    pronoun = (bare.endswith("ه") and re.search(r"h[ui]$", s)) or bare.endswith("ك")     # -hu -hi, -ka -ki
    person = re.search("\u0652\u062a[\u064e\u064f\u0650]$", word)     # كَتَبْتِ katabti, أَحْضَرْتُ: the verb's
    if last == "\u0650" and not pronoun and not person:
        s = re.sub(r"(?<=[^aiuāīū\-])i$", "", s)
    if last == "\u064f" and not pronoun and re.match("(و|ف|ب|ل|ك)?ال", bare):
        s = re.sub(r"(?<=[^aiuāīū\-])u$", "", s)
    return s


# A DIACRITISER AS ONE WITNESS (a0.8.7, turn 6; the analyzer level's optional vocaliser): its vowels choose among the
# line's own sounds and supply a word the line has none for.  Never a verb's person, voice or mood (two verb readings:
# the line's rules and the translation decide), never a name, nor a particle's rule; the text's written vowels first.
RULE_AR_DIACRITISER = True
_DIACRITISER_CODES = ("ar",)                                    # MSA only: a variety's vowels are not the standard's


def _vowelled_spans(sentence, voc):
    """A function (at, end) -> the diacritised text's piece over the sentence's [at, end), or None where the two do
    not have the same letters."""
    bare = _AR_MARKS.sub("", sentence or "").replace("\u0670", "")
    vi = [i for i, ch in enumerate(voc or "") if not _AR_MARKS.match(ch) and ch != "\u0670"]
    if "".join(voc[i] for i in vi) != bare:
        return None
    to, k = [], 0
    for ch in sentence:
        to.append(vi[k] if k < len(vi) else len(voc))
        if not (_AR_MARKS.match(ch) or ch == "\u0670"):
            k += 1
    to.append(len(voc))

    def piece(at, end):
        a, b = to[min(at, len(to) - 1)], to[min(end, len(to) - 1)]
        while b < len(voc) and (_AR_MARKS.match(voc[b]) or voc[b] == "\u0670"):
            b += 1
        return voc[a:b]
    return piece


def _ar_verb(item, sound):
    if sound == item.get("sound"):
        return "a verb" in (item.get("said") or "") or (item.get("pos") or "") == "verb" or (
            item.get("alts") and all((a.get("pos") or "") == "verb" for a in item["alts"]))
    return any((a.get("pos") or "") == "verb" for a in item.get("alts") or () if a.get("sound") == sound)


def _ar_diacritiser_witness(item, vowelled):
    """The diacritiser's vowels for this word as one witness, in place (RULE_AR_DIACRITISER)."""
    if not vowelled or not _AR_MARKS.search(vowelled):
        return
    if item.get("how") in ("name", "particle", "text") or item.get("source") in ("name", "rule"):
        return
    if item.get("gap") or item.get("how") == "letters":
        if _ar_whole(vowelled):
            it = dict(item, w=vowelled, gap=True, sound="", alts=[])
            _ar_text_witness(it)
            if it.get("sound"):
                item.update(sound=it["sound"], gap=False, how="vocaliser", said=_VOCALISER_SAID, alts=[])
                item.pop("guess", None)
        return
    import wordsound                                            # noqa: E402
    try:
        want = _ar_key(wordsound.vowelled_ar(re.sub(r"^[^\u0621-\u0652\u0671]+|[^\u0621-\u0652\u0671]+$", "",
                                                    vowelled)))
    except Exception:
        return
    if not want or _ar_key(item["sound"]) == want:
        return
    for a in item.get("alts") or ():
        if a.get("sound") and _ar_key(a["sound"]) == want:
            if _ar_verb(item, item["sound"]) and _ar_verb(item, a["sound"]):
                return                                          # a verb's person, voice, mood: the line's
            old = item["sound"]
            item["alts"] = [x for x in item["alts"] if x is not a] + [{"sound": old, "pos": "", "meaning": ""}]
            item.update(sound=_ar_in_pause(vowelled, a["sound"]), how="vocaliser", said=_VOCALISER_SAID)
            item.pop("guess", None)
            return


_VOCALISER_SAID = "chosen by the vocaliser's vowels"
_MARK_CARRIED = re.compile("[\u064b-\u0652\u0670]")
_LETTER_CARRIED = re.compile("[\u0621-\u064a\u0671]")
_SEATS = str.maketrans("أإآٱىة", "ااااية")
_VOCALISED = {}                                                 # sentence -> its vowelled text, while the vocaliser is here


def _carry_marks(sentence, voc):
    """The sentence's own letters with the vowelled text's marks: letters matched in order (hamza seats, ى and ة
    folded), what the vowelled text dropped or added skipped; a letter with no match gets no mark, the dagger alif
    none.  With no vowelled text, the sentence."""
    if not voc:
        return sentence
    orig = _MARK_CARRIED.sub("", unicodedata.normalize("NFC", sentence))
    voc = unicodedata.normalize("NFC", voc)
    vl = [(i, c) for i, c in enumerate(voc) if _LETTER_CARRIED.match(c)]
    out, k = [], 0
    for ch in orig:
        out.append(ch)
        if not _LETTER_CARRIED.match(ch):
            continue
        for t in range(k, min(k + 4, len(vl))):
            if vl[t][1].translate(_SEATS) == ch.translate(_SEATS):
                j = vl[t][0] + 1
                while j < len(voc) and _MARK_CARRIED.match(voc[j]):
                    if voc[j] != "\u0670":
                        out.append(voc[j])
                    j += 1
                k = t + 1
                break
    return "".join(out)


def _vocalise(code, sentence):
    """The sentence with the optional vocaliser's vowels carried onto its letters, or None (not here, not Arabic, any
    fault: the line is then today's).  The folder is looked at first, so that nothing is imported without it."""
    if str(code) not in _DIACRITISER_CODES or not sentence or not _LETTER_CARRIED.search(sentence):
        return None
    try:
        ga = sys.modules.get("getanalysis")
        folder = getattr(ga, "FOLDER", None) or os.path.join(os.path.dirname(HERE), "analysis")
        if not os.path.isdir(os.path.join(folder, "models", "rawi-ensemble")):
            return None
        import getanalysis                                      # noqa: E402
        if not getanalysis.vocaliser_here():
            return None
        if sentence not in _VOCALISED:
            if len(_VOCALISED) > 512:
                _VOCALISED.clear()
            _VOCALISED[sentence] = _carry_marks(sentence, getanalysis.vowel("ar", sentence))
        return _VOCALISED[sentence]
    except Exception:                                           # a witness is a help, never a fault
        return None


RULE_AR_PARTIAL_MARKS = True
_AR_DOUBLED = re.compile(r"([bdfghjklmnqrstwyzʾʿḥṣḍṭẓġšṯḏ])\1")
_AR_FIRST_MARK = {"\u064e": "a", "\u064f": "u", "\u0650": "i"}


def _ar_partial_marks(item):
    """A word the text vowels in part (أُدين: the passive's damma alone) and the analyzer, which reads the text bare,
    gave a doubling the text does not write (uddīn): a sound of the line without it that agrees with the first vowel the
    text writes is said (udīn; core's review, a0.8.7).  Never where the text writes a shadda or vowels the word whole."""
    if not RULE_AR_PARTIAL_MARKS or (item.get("how") or "") not in ("analyzer", "common", "first", "most", ""):
        return
    word = re.sub(r"^[^\u0621-\u0652\u0671]+|[^\u0621-\u0652\u0671]+$", "", item.get("w") or "")
    snd = item.get("sound") or ""
    if not word or "\u0651" in word or _ar_whole(word) or not _AR_DOUBLED.search(snd):
        return
    m = re.search("[\u064e\u064f\u0650]", word)
    if not m:
        return
    want = _AR_FIRST_MARK[m.group(0)]
    first = lambda x: (re.search(r"[aiuāīū]", x) or re.search("$", x)).group(0)[:1].translate(  # noqa: E731
        str.maketrans("āīū", "aiu"))
    if first(snd) != want:
        return
    for a in item.get("alts") or ():
        x = a.get("sound") or ""
        if x and not _AR_DOUBLED.search(x) and first(x) == want:
            item["alts"] = [y for y in item["alts"] if y is not a] + [{"sound": snd, "pos": "", "meaning": ""}]
            item.update(sound=_ar_in_pause(word, x), how="text", said="the vowels the text writes", source="text")
            item.pop("guess", None)
            return


RULE_HI_PASSIVE = True
_HI_PARTICIPLE = ("ए", "ये", "या", "यी", "ई", "ा", "ी", "े")


def _hi_letters(word, sound, prev=None, code="hi"):
    """Hindi: the passive's जाना after a perfective participle (लिए जातें, किया जाता) is j, though the dictionary's
    sound of the spelling be an Urdu loan's z (जातें "castes", zāteṁ: core's review, a0.8.7).  A ज elsewhere keeps the
    dictionary's sound (नजर nazar, रोजगार rozgār: the nukta not written, the word still said with z)."""
    if not RULE_HI_PASSIVE or not (word or "").startswith("जा") or not (sound or "").startswith("z") or not prev:
        return sound
    p = re.sub(r"[^\u0900-\u097f]", "", prev)
    if not p.endswith(_HI_PARTICIPLE) or not _verb_hits(code, p):
        return sound
    return "j" + sound[1:]


def _ar_text_witness(item):
    """The text's written Arabic vowels over the line's, in place (RULE_AR_TEXT_VOWELS)."""
    import wordsound                                            # noqa: E402
    word = re.sub(r"^[^\u0621-\u0652\u0671]+|[^\u0621-\u0652\u0671]+$", "", item.get("w") or "")
    if not word:
        return
    try:
        full = wordsound.vowelled_ar(word)
    except Exception:
        return
    if not full:
        return
    whole = _ar_whole(word)
    want = _ar_key(full)
    sound = item.get("sound") or ""
    if sound and not item.get("gap") and _ar_key(sound) == want:
        paused = _ar_in_pause(word, sound)
        if paused != sound:
            item["sound"] = paused
        return
    for a in item.get("alts") or ():
        if a.get("sound") and _ar_key(a["sound"]) == want:
            item["alts"] = [x for x in item["alts"] if x is not a] + ([{"sound": sound, "pos": "", "meaning": ""}]
                                                                      if sound else [])
            item.update(sound=_ar_in_pause(word, a["sound"]), how="text", said="the text writes its vowels", gap=False)
            item.pop("guess", None)
            return
    if not whole:
        return
    said = full
    for a, b in (("iyy", "ī"), ("uww", "ū")):
        said = said[:-len(a)] + b if said.endswith(a) else said
    said = re.sub(r"^([wf])ā(?=l)", r"\1a-", _ar_in_pause(word, said))   # وَال wa-l-, as the line writes it
    if sound and not item.get("gap"):
        item["alts"] = [x for x in (item.get("alts") or []) if x.get("sound") != said] + [
            {"sound": sound, "pos": "", "meaning": ""}]
    item.update(sound=said, how="text", said="the text writes its vowels", gap=False, source="text")
    item.pop("guess", None)


def _text_witness(item):
    """`item` (a word of the line) as its own written vowels say it, in place."""
    said = fa_vowelled(item["w"]).replace("-", "")
    if not said:
        return
    if item.get("gap") or not item.get("sound"):
        item.update(sound=fa_vowelled(item["w"]), gap=False, how="text", said="the text writes its vowels", alts=[],
                    source="text")
        item.pop("guess", None)
        return
    how = item.get("how") or ""
    if how in ("name", "letters") and RULE_NAME_LETTERS:
        item.update(sound=_name_vowels(fa_vowelled(item["w"]), item["sound"]), how="text", source="text",
                    said="the text writes its vowels", alts=[])
        item.pop("guess", None)
        return
    if how not in ("first", "most", "", "own") or not item.get("alts"):
        return
    end = re.search(r"-y?e$", item["sound"])
    tail = end.group(0) if end else ""
    stem = item["sound"][:len(item["sound"]) - len(tail)]
    flat = lambda x: (x or "").replace("-", "")                  # noqa: E731
    said_stem = re.sub(r"y?e$", "", said) if tail else said
    sounds = list(dict.fromkeys([stem] + [a.get("sound") for a in item["alts"] if a.get("sound")]))
    hit = [x for x in sounds if flat(x) in (said, said_stem)]
    if len(hit) != 1:
        return
    if hit[0] != stem:
        item["alts"] = [a for a in item["alts"] if a.get("sound") != hit[0]] + [{"sound": item["sound"], "pos": "",
                                                                                 "meaning": ""}]
        item["sound"] = hit[0] + tail
    item.update(how="text", said="the text writes its vowels")
    item.pop("guess", None)


def _slots(snd):
    """(the vowels before the first consonant, [(a consonant, the vowels after it)]) of a Latin reading, hyphens off."""
    lead, out = "", []
    for ch in snd.replace("-", ""):
        if ch in _TR_VOWELS:
            if out:
                out[-1][1] += ch
            else:
                lead += ch
        else:
            out.append([ch, ""])
    return lead, out


def _name_vowels(written, named):
    """A name's written vowels (`written`, fa_vowelled) with the name's reading `named` where they say no more: a و
    the name reads o (mak-gunagāl, McGonagall: mak-gonagāl); where the consonants differ (هِرمیون: the written vowels
    read و as v, hermivn), the name's reading stays (hermyun)."""
    la, a = _slots(written)
    _lb, b = _slots(named)
    if [c for c, _ in a] != [c for c, _ in b]:
        return named
    flat = la + "".join(c + ("o" if v == "u" and v2 == "o" else v) for (c, v), (_c, v2) in zip(a, b))
    out, k = "", 0
    for ch in written:                                          # the hyphens where the written reading has them
        if ch == "-":
            out += ch
        else:
            out += flat[k]
            k += 1
    return out


# a0.8.7 (the sound lane, turn 4; the coordinator: "THE VOWELS are now the largest class", 58 of the 85 wrong at the
# analyzer level).  By cause, from the fourth reading's verdicts:
#   - THE TEXT WRITES THE VOWEL AND THE LINE SAYS ANOTHER (about 35): چِشم čašm, کِشید košid, قَطار qetār, دارِه dāra,
#     نَدِه na-dah, نَظَرِت nazar-at.  The witness only chose among the line's sounds; where the wrong one was the only
#     one, it said nothing.  Now a short vowel the text writes after a consonant replaces the line's short vowel there
#     (the consonants must be the same, a long vowel is never touched, the line's hyphens and ezafe kept):
#     RULE_TEXT_VOWELS_MEND.  The text wins: it is this sentence's own witness, and the glosser's where it is a video.
#   - THE BILINGUAL DICTIONARY'S CLASSICAL ROMANISATION where the text is bare (about 15): Wiktionary's translit keeps
#     the classical vowels (čašm, kašidan, dānistan; fa_modern makes ī ū e o, never a e), and the own dictionary's
#     pron is Wiktionary's too (čašm, namād).  KaamelDict is a Tehrani G2P dictionary made for speech (kešid,
#     mikešidam, midānest, poz, qalti): where it has the word with ONE sound, or with several none of which is the
#     line's, and that sound has the line's consonants, its short vowels replace the line's (RULE_LIST_VOWELS_MEND).
#     It never replaces a sound a rule, the analyzer's parse of a function word, the text or a name chose, nor a
#     sound made from a stem and an ending (its `stem`).
#   - THE CLASSICAL EZAFE IN A PREPOSITION'S ENTRY: مثل is "misl-i" (the ezafe written into the headword's translit),
#     and the line added its own: misl-i-ye.  A "-i" the word does not write (no ی at its end) is the ezafe:
#     mesl-e (RULE_CLASSICAL_EZAFE).
#   - A SPOKEN VOWEL (dāra, na-dah, šah for داره نده شه): where the text writes it (دارِه), the first rule mends it; a
#     bare شه is also "shah", and stays.
RULE_TEXT_VOWELS_MEND = True
RULE_LIST_VOWELS_MEND = True
RULE_CLASSICAL_EZAFE = True
_SHORT = "aeo"


def mend_vowels(sound, witness, *, fill=True, last=True, classical=True, never=()):
    """`sound` with the short vowels `witness` says after the same consonants, its own hyphens kept; `sound` as it is
    where the consonants differ.  A short vowel replaces a short one, or the classical i / u of a romanisation (the
    line's scheme has no short i or u: a written kasra or damma, or a list's e / o, is said e / o), or fills a slot the
    line left empty; in a run of two (mi-afta, the prefix's i and the stem's a) only the last is compared.  A weaker
    witness (a list of sounds) is held back: `fill` False fills no empty slot, `last` False changes no vowel after the
    last consonant's, `classical` False never takes i / u for e / o, `never` names pairs (old, new) refused."""
    _la, a = _slots(sound)
    _lb, b = _slots(witness)
    if not a or [c for c, _ in a] != [c for c, _ in b]:
        return sound
    ok = lambda v, w: w in _SHORT and v != w and (v, w) not in never and (                         # noqa: E731
        v in _SHORT or (classical and (v, w) in (("i", "e"), ("u", "o"))))
    change = {}
    for k, ((_c, v), (_c2, w)) in enumerate(zip(a, b)):
        if not last and k >= len(a) - 2:
            continue                                            # the last syllable: an ending, a copula, a clitic
        if len(w) == 1 and w in _SHORT and v == "" and fill:
            change[k] = (None, w)
        elif len(w) == 1 and len(v) == 1 and ok(v, w):
            change[k] = (0, w)
        elif len(v) == len(w) >= 2 and v[:-1] == w[:-1] and ok(v[-1], w[-1]):
            change[k] = (len(v) - 1, w[-1])
    if not change:
        return sound
    out, k, seen = [], -1, 0
    for ch in sound:
        if ch == "-":
            out.append(ch)
        elif ch in _TR_VOWELS:
            at, w = change.get(k, (-1, ""))
            out.append(w if k >= 0 and at == seen else ch)
            seen += 1
        else:
            k += 1
            seen = 0
            out.append(ch)
            if change.get(k, (0, ""))[0] is None:
                out.append(change[k][1])
    return "".join(out)


def _tail(sound):
    m = re.search(r"-y?e$", sound or "")
    return (sound[:m.start()], m.group(0)) if m else (sound, "")


def _mend_by_text(item):
    """The text's written short vowels over the line's (RULE_TEXT_VOWELS_MEND), in place."""
    if not RULE_TEXT_VOWELS_MEND or item.get("gap") or not item.get("sound"):
        return
    said = fa_vowelled(item["w"])
    if not said:
        return
    stem, tail = item["sound"], ""                             # whole: a final -e may be the word's (behtar-e)
    new = mend_vowels(stem, said)
    if new == stem and stem.endswith("ah") and said.endswith("e"):
        new = mend_vowels(stem[:-1], said)                      # نَدِه na-dah: the ه is the vowel the text writes
        new = stem if new == stem[:-1] else new
    if new != stem:
        old = item["sound"]
        item["sound"] = new + tail
        item["alts"] = [a for a in (item.get("alts") or []) if a.get("sound") != item["sound"]] + \
            [{"sound": old, "pos": "", "meaning": ""}]
        item.update(how="text", said="the text writes its vowels")
        item.pop("guess", None)


def _mend_by_list(code, item):
    """KaamelDict's short vowels over the bilingual dictionary's classical ones (RULE_LIST_VOWELS_MEND), in place."""
    if not RULE_LIST_VOWELS_MEND or not item.get("sound") or item.get("source") or item.get("from"):
        return
    if (item.get("how") or "") not in ("", "first", "most", "own", "analyzer", "sentence") or item.get("pos") in (
            "particle", "prep", "pron", "conj"):
        return
    try:
        import soundlist                                        # noqa: E402
        plain = re.sub("[\u064b-\u065f\u0670\u0640]", "", item["w"]).strip("«»\"'()[].,،؛;:!?؟")
        got = soundlist.listed(code, plain)
    except Exception:                                           # a list is a help, never a fault
        return
    if not got or got.get("stem"):
        return
    sounds = [got.get("sound") or ""] + [a.get("sound") or "" for a in got.get("alts") or ()]
    stem, tail = _tail(item["sound"])
    flat = stem.replace("-", "")
    if flat in sounds:
        return
    same = [x for x in sounds if x and [c for c, _ in _slots(x)[1]] == [c for c, _ in _slots(stem)[1]]]
    if len(same) != 1:
        return
    plain_w = plain.replace("\u200c", "")
    classical = stem.count("i") > plain_w.count("ی") + plain_w.count("ي") or \
        stem.count("u") > plain_w.count("و")                    # an i / u the word does not write: classical
    new = mend_vowels(stem, same[0], fill=False, last=False, classical=classical, never=(("o", "a"),))
    if new != stem:
        old = item["sound"]
        item["sound"] = new + tail
        item["alts"] = [a for a in (item.get("alts") or []) if a.get("sound") != item["sound"]] + \
            [{"sound": old, "pos": "", "meaning": ""}]
        item["said"] = "the vowels of %s" % ((got.get("source") or {}).get("name") or "a list of sounds")


def _classical_ezafe(item):
    """misl-i-ye -> mesl-e: a "-i" the word does not write is the classical ezafe (RULE_CLASSICAL_EZAFE), in place."""
    if not RULE_CLASSICAL_EZAFE:
        return
    m = re.fullmatch(r"(.+)-i(-y?e)?", item.get("sound") or "")
    plain = re.sub("[\u064b-\u065f\u0670\u0640\u200c]", "", item.get("w") or "").strip("«»\"'()[].,،؛;:!?؟")
    if not m or plain.endswith(("ی", "ي", "ئ")) or not plain:
        return
    try:
        import wordsound                                        # noqa: E402
        base = wordsound.fa_modern(plain, m.group(1))
    except Exception:
        base = m.group(1)
    base = base.replace("i", "e").replace("u", "o")             # the romanisation's short i / u (misl, ...)
    item["sound"] = base + "-e"


# a0.8.7 (the sound lane, turn 2; the coordinator, from `core`'s first end-to-end run): A WORD NO SOURCE HAS A SOUND FOR
# IS READ BY ITS LETTERS, never "…".  «پروفسور فلیتویک» gave "porofosor-e …", «میز اسلیترین» "miz-e …": a name with no
# English to align with, no dictionary entry, no list.  Its letters' plain reading by the language's rule
# (wordnames.letters_sound: the long vowels the script writes, no short vowel it does not; Hindi's by
# translit.hi_letters), marked a GUESS, so the glossing option and the panel say it is not sure.
RULE_LETTERS_FOR_A_GAP = True
GUESS_LETTERS = "read by its letters alone: no source has this word"


def letters_reading(code, word, other=None):
    """The plain reading of `word`'s letters by the language's rule, or ""."""
    try:
        import lookup                                           # noqa: E402
        import wordnames                                        # noqa: E402
        L = languages.get_or_default(code)
        bare = re.sub("[\u064b-\u065f\u0670\u0640]", "", lookup._bare(word, L) or word)
        if not bare or not any(unicodedata.category(ch)[0] == "L" for ch in bare):
            return ""
        if L.code == "hi":
            import translit                                     # noqa: E402
            return translit.hi_letters(bare.replace("\u200c", "")) or ""
        if not wordnames._code(L.code):
            return ""
        if L.code == "fa" and RULE_NAME_LETTERS:
            return _fa_name_letters(code, bare, other)
        return wordnames.letters_sound(L.code, wordnames.plain(bare.replace("\u200c", ""))) or ""
    except Exception:                                           # a reading is a help, never a fault
        pass
    return ""


# a0.8.7 (the sound lane, turn 3; the coordinator, from the yardstick: mkgonagāl, durslyhā, xršid): A FOREIGN NAME IN
# PERSIAN LETTERS writes its vowels as letters only in part, and the plain letters gave sounds no Persian says.  The
# letters' reading of a Persian word or name now follows the language's syllable: the plural ها peeled before it is
# read (dursli-hā); ا with و or ی at the start the vowel they write (او u, ای i: ināhāš, never aināhāš); a short e
# where the letters put consonants Persian cannot say together (none two at a word's start, sezāy, xeršid; never
# three at its end, olivānder; never four in a row); s or š before a stop at the start takes it before (estudio).
# Where the sentence's translation writes a name whose consonants are the stem's, its spelling gives the vowels
# (wordnames.sound_of).  Still a guess.
RULE_NAME_LETTERS = True
_TR_VOWELS = set("aāeiouīū")
_STOPS = set("tkpqbdg")


def _fa_clusters(snd):
    """`snd` (a letters' reading, Latin) with a short e where its consonants cannot stand together."""
    out = []
    for ch in snd:
        out.append(ch)
    cons = lambda c: c.isalpha() and c not in _TR_VOWELS              # noqa: E731
    if len(out) >= 2 and cons(out[0]) and cons(out[1]):
        if out[0] in "sš" and out[1] in _STOPS:
            out.insert(0, "e")                                         # estudio
        else:
            out.insert(1, "e")                                         # sezāy, xeršid
    k, run = 0, 0
    while k < len(out):
        run = run + 1 if cons(out[k]) else 0
        if run == 4:
            out.insert(k - 1, "e")                                     # four in a row: after the second
            run = 0
        k += 1
    if len(out) >= 3 and all(cons(c) for c in out[-3:]):
        out.insert(len(out) - 1, "e")                                  # three at the end: before the last
    return "".join(out)


def _peel_plural(bare):
    """(stem, the plural's sound or "") of a word written with ها at its end (with its ZWNJ, or a stem of 3 letters)."""
    for end, snd in (("\u200cهای", "hā-ye"), ("\u200cها", "hā"), ("های", "hā-ye"), ("ها", "hā")):
        stem = bare[:-len(end)]
        if bare.endswith(end) and len(stem.replace("\u200c", "")) >= (2 if end.startswith("\u200c") else 3):
            return stem.rstrip("\u200c"), snd
    return bare, ""


def _fa_name_letters(code, bare, other=None, latin=None):
    """A Persian word's or name's sound by its letters (the name's rules above), with the Latin spelling `latin`, or
    the sentence's translations `other`, where their consonants agree."""
    import wordnames                                            # noqa: E402
    stem, plural = _peel_plural(bare)
    p = wordnames.plain(stem.replace("\u200c", ""))
    snd = ""
    if latin and wordnames.matches(code, p, latin):
        snd = wordnames.sound_of(code, p, latin)
    elif other:
        snd = wordnames.name_guess(code, p, other)
    if not snd:
        if p[:2] in ("او", "ای") and len(p) > 2:
            head, p2 = ("u" if p[1] == "و" else "i"), p[2:]
            rest = wordnames.letters_sound(code, p2) or ""
            snd = head + rest if rest else ""
        else:
            snd = wordnames.letters_sound(code, p) or ""
        snd = _fa_clusters(snd) if snd else ""
    if not snd:
        return ""
    return _initial_es(p, snd) + ("-" + plural if plural else "")


def _initial_es(p, snd):
    """اسلیترین, استودیو: ا before s or š and a consonant at a word's start is e (eslitarin, estudyu), never a."""
    if len(p) > 2 and p[0] == "ا" and p[1] in "سش" and p[2] not in "اوی" and snd[:1] == "a":
        return "e" + snd[1:]
    return snd


RULE_FA_NAME_GUARDS = True
_FA_VOWEL_CLASS = {"ی": "ie", "ي": "ie", "و": "ou", "ا": "a"}


def _fa_name_vowels_agree(p, latin):
    """Can the Latin spelling `latin` be the Persian name `p`: each long vowel its letters write inside the word (ا,
    and و, ی between consonants) has a vowel of its class in the spelling, in order (هاگرید «Hagrid» a, i; not
    «Haggard», a translator's slip: a, a)."""
    import wordnames                                            # noqa: E402
    lat = [v for v in re.findall(r"[aeiouy]+", re.sub(r"(?<=[^aeiouy])e$", "", (latin or "").lower()))]
    want = []
    for k, ch in enumerate(p):
        if k == 0 or ch not in _FA_VOWEL_CLASS:
            continue
        prev, nxt = p[k - 1], p[k + 1] if k + 1 < len(p) else ""
        if ch in "یيو" and (prev in "اآویي" or (nxt and nxt in "اآویيه")):
            continue                                            # a consonant y or v, or a diphthong's second half
        want.append(_FA_VOWEL_CLASS[ch])
    it = iter(lat)
    return all(any(any(c in g for c in cls) for g in it) for cls in want)


def _fa_name_onset(snd, latin):
    """A name whose spelling begins Mc or Mac begins mak (McGonagall: makgonagāl, not mkgonagāl); any other cluster of
    a name stays as the shelf writes it (flitvik, grenjer, gringots)."""
    cons = lambda c: c.isalpha() and c not in _TR_VOWELS        # noqa: E731
    if len(snd) >= 2 and cons(snd[0]) and cons(snd[1]):
        if (latin or "").lower().startswith(("mc", "mac")):
            return snd[0] + "a" + snd[1:]                      # a cluster of a name stays (flitvik, grenjer)
    return snd


def name_from_translation(code, word, latin):
    """`word`'s sound as a name the translation spells `latin` (the stem's consonants must be the spelling's), or ""."""
    try:
        import lookup                                           # noqa: E402
        import wordnames                                        # noqa: E402
        L = languages.get_or_default(code)
        if not wordnames._code(L.code) or not latin:
            return ""
        bare = re.sub("[\u064b-\u065f\u0670\u0640]", "", lookup._bare(word, L) or word)
        stem, plural = _peel_plural(bare) if L.code == "fa" else (bare, "")
        p = wordnames.plain(stem.replace("\u200c", ""))
        if not wordnames.matches(L.code, p, latin):
            return ""
        if L.code == "fa" and RULE_FA_NAME_GUARDS and not _fa_name_vowels_agree(p, latin):
            return ""                                           # «Haggard» for هاگرید: not this name's spelling
        snd = wordnames.sound_of(L.code, p, latin)
        snd = _initial_es(p, snd) if L.code == "fa" else snd
        if L.code == "fa" and RULE_FA_NAME_GUARDS:
            snd = _fa_name_onset(snd, latin)
        return snd + ("-" + plural if snd and plural else "") if snd else ""
    except Exception:                                           # a reading is a help, never a fault
        return ""


def _name_of(names, word):
    """The Latin spelling `names` (core's: {the word as written: the translation's spelling}) gives `word`, or ""."""
    if not names:
        return ""
    if word in names:
        return names[word] or ""
    plain = re.sub("[\u064b-\u065f\u0670\u0640\u200c]", "", word).strip("«»\"'()[].,،؛;:!?؟")
    for k, v in names.items():
        if re.sub("[\u064b-\u065f\u0670\u0640\u200c]", "", k).strip("«»\"'()[].,،؛;:!?؟") == plain:
            return v or ""
    return ""


# a0.8.7 (the sound lane, turn 3; the coordinator, with lane `units`): ON A SPOKEN PAGE (a video's subtitles,
# register "spoken", as units is given it) THE OBJECT MARKER IS SAID ro / -o.  رو after a word read row ("go!") and منو
# "menu": units reads منو as من + را there, and the line says what units reads: رو after a word that is no preposition
# is ro; a pronoun or a demonstrative with the spoken -و (منو, اینو, اونو, همینو) is the word and -o (man-o).  A
# written page keeps the dictionary's reading.
RULE_SPOKEN_OBJECT = True
_SPOKEN_OBJECT = {"منو": "man-o", "تورو": "to-ro", "اونو": "un-o", "اینو": "in-o", "همینو": "hamin-o",
                  "همونو": "hamun-o", "اونارو": "unā-ro", "اینارو": "inā-ro", "مارو": "mā-ro", "شمارو": "šomā-ro",
                  "اونجارو": "unjā-ro", "اینجارو": "injā-ro", "چیو": "či-ro", "کیو": "ki-ro", "همه‌رو": "hame-ro",
                  "همشو": "hama-š-o", "خودمو": "xod-am-o", "خودتو": "xod-et-o", "خودشو": "xod-eš-o"}
# a0.8.7 (core's first plain read, fa-en 9): ON ANY PAGE where units reads one of these spellings as another headword
# (منو: مرا, a book's dialogue), the line says what units reads (man-o), not the dictionary's noun (menu)
RULE_OBJECT_AS_UNITS_READ = True


def _objects_units_read(code, units):
    """The sentence offsets of the words units reads as an object pronoun with the spoken -و (or رو) rather than as
    the headword they spell (منو read مرا), for _spoken_object."""
    out = set()
    for u in units or ():
        ws = u.get("words") or []
        if len(ws) != 1 or not u.get("span"):
            continue
        w = re.sub("[\u064b-\u065f\u0670\u0640]", "", ws[0]).strip("«»\"'()[].,،؛;:!?؟")
        head = (u.get("entry") or {}).get("headword") or u.get("lemma") or ""
        if (w in _SPOKEN_OBJECT or w.replace("\u200c", "") in _SPOKEN_OBJECT) and head and head != w:
            out.add(u["span"][0])
    return out


_RO_NOT_AFTER = {"به", "از", "در", "تا", "با", "بر", "و", "که", "یا", "را", "رو", "این", "اون", "آن"}


def _spoken_object(code, words, only=None):
    """The line's words of a spoken page with the object marker said as spoken (in place); `only`, the places
    (sentence offsets) where units reads it so, on any page."""
    plain = lambda x: re.sub("[\u064b-\u065f\u0670\u0640]", "", x or "").strip("«»\"'()[].,،؛;:!?؟")  # noqa: E731
    for i, w in enumerate(words):
        if only is not None and w.get("at") not in only:
            continue
        pw = plain(w.get("w"))
        snd = ""
        if pw == "رو" and i > 0 and plain(words[i - 1].get("w")) not in _RO_NOT_AFTER \
                and not words[i - 1].get("gap"):
            snd = "ro"
        elif pw in _SPOKEN_OBJECT or pw.replace("\u200c", "") in _SPOKEN_OBJECT:
            snd = _SPOKEN_OBJECT.get(pw) or _SPOKEN_OBJECT[pw.replace("\u200c", "")]
        if snd and snd != w.get("sound"):
            old = w.get("sound")
            w.update(sound=snd, gap=False, how="sentence", said="spoken: the object marker", source="rule",
                     alts=[{"sound": old, "pos": "", "meaning": ""}] if old else [])
            w.pop("guess", None)
            w.pop("s", None)
            w.pop("tr", None)


# A VARIETY'S VERB (a0.8.7, turn 5): Egyptian's مقدرش, هيلاقيك, بيهتمش were read by their letters (mqdrš): the
# variety's dictionary lacks the negated (ma-...-š), future (ha-) and present (bi-) forms.  The affixes are peeled
# and the stem looked up as a page in the variety does it (its dictionary first, then the standard one, lane `units`);
# the affixes keep their own sounds.  Per variety: Egyptian ha- (ه), Levantine ḥa- (ح), Moroccan ġa- (غ) for the
# future; bi- (ب) in Egyptian and Levantine, ka- / ta- (ك ت) in Moroccan for the present; ma-...-š in all but the Gulf.
RULE_DIALECT_VERBS = True
RULE_EGYPTIAN_G = True
_DIALECT_SAID = "a verb of the variety: its affixes peeled, its stem looked up"
_DIALECT = {
    "egy": {"neg": True, "fut": {"ه": "ha"}, "pres": {"ب": "bi"}},
    "lev": {"neg": True, "fut": {"ح": "ḥa"}, "pres": {"ب": "bi"}},
    "mor": {"neg": True, "fut": {"غ": "ġa"}, "pres": {"ك": "ka", "ت": "ta"}},
    "gulf": {"neg": False, "fut": {}, "pres": {}},
}
_IMPERFECT = "يتنأا"


def _variety_stem(code, stem):
    """The sound of `stem` as a page in the variety looks it up: the form's own sound where the dictionary lists the
    form (يلاقيك yilāʾīk), else a verb headword's; "" where nothing has it."""
    try:
        import lookup                                           # noqa: E402
        base, var = str(code).split(".", 1)
        got = lookup.look_up(base, stem, variety=var) or {}
    except Exception:
        return ""
    hits = [h for x in got.get("words") or () for h in x.get("hits") or ()]
    for h in hits:
        if h.get("of_form"):
            return h["of_form"]
    for h in hits:
        if (h.get("pos") or "") == "verb" and h.get("translit") and _AR_MARKS.sub("", h.get("headword") or "") == stem:
            return h["translit"]
    return ""


_CLITICS = (("هم", "hum"), ("كم", "kum"), ("ها", "ha"), ("ني", "ni"), ("نا", "na"), ("لي", "li"), ("لو", "lu"),
            ("له", "lu"), ("ك", "k"), ("ه", "h"))


def _with_clitic(code, x, look):
    """`x`'s sound with an attached object pronoun the dictionaries do not write (هيلاقيك: yilāʾī + -k)."""
    snd = look(x)
    for c, said in _CLITICS:
        if x.endswith(c) and len(x) > len(c) + 2:
            if snd and re.search(said + "$", snd.replace("-", "")):
                return snd
            core = look(x[:-len(c)])
            if core:
                return core + "-" + (said if core[-1:] in "aiuāīū" or said in ("hum", "kum", "ha", "ni", "na",
                                                                                  "li", "lu") else
                                     ("a" + said if said == "k" else "u" + said))
    return snd


def dialect_reading(code, word, english=None, _depth=0):
    """A variety's verb read through its peeled stem: ma-ʾdar-š (مقدرش), ha-yilāʾī-k (هيلاقيك), bi-yištaġal; "" where
    no affix peels to a stem the dictionaries hold.  The English, where given, says whether it is "I" (أ unwritten)."""
    var = str(code).split(".", 1)[1] if "." in str(code) else ""
    rules = _DIALECT.get(var)
    w = _AR_MARKS.sub("", re.sub(r"^[^\u0621-\u064a]+|[^\u0621-\u064a]+$", "", word or ""))
    if not rules or len(w) < 3 or _depth > 2:
        return ""
    first = bool(english and re.search(r"\bI\b|\bI'", english))

    def look(x):
        return _variety_stem(code, x)

    def as_i(x):
        snd = _with_clitic(code, "أ" + x, look)                 # the "I" of an imperfect, its alif unwritten
        return snd[1:] if snd.startswith("a") else ""

    prefixes = set(rules["fut"]) | set(rules["pres"])

    def stem(x, person_a=True):
        if x[:1] in prefixes and len(x) >= 4:
            snd = dialect_reading(code, x, english, _depth + 1)  # بيهتم inside ما بيهتمّش: bi- first
            if snd:
                return snd
        if person_a and first and x[:1] not in _IMPERFECT:
            snd = as_i(x)
            if snd:
                return snd
        snd = _with_clitic(code, x, look) or dialect_reading(code, x, english, _depth + 1)
        if not snd and person_a and x[:1] not in _IMPERFECT:
            snd = as_i(x)
        return snd
    if rules["neg"] and w.endswith("ش") and len(w) >= 4:
        if w.startswith("م"):
            inner = w[1:-1]
            inner = inner[1:] if inner.startswith("ا") else inner
            snd = stem(inner)
            if snd:
                return "ma-%s-š" % snd
        x = w[:-1]
        if x[:1] in "يتن" or (x[:1] in prefixes and x[1:2] in _IMPERFECT):
            snd = stem(x, person_a=False)                       # ما بيهتمّش: the ما written apart
            if snd:
                return "%s-š" % snd
    for pre, said in rules["fut"].items():
        if w.startswith(pre) and len(w) >= 4:
            snd = stem(w[1:], person_a=False) if w[1] in _IMPERFECT else as_i(w[1:])   # هشوفهم: ha-šūf-hum
            if snd:
                return "%s-%s" % (said, snd)
    for pre, said in rules["pres"].items():
        if w.startswith(pre) and len(w) >= 4:
            if w[1] in "يتن":
                snd = stem(w[1:], person_a=False)
                if snd:
                    return "%s-%s" % (said, snd)
            elif not w[1] == "ا" and first:
                snd = as_i(w[1:]) or ""                        # بهزر "I was kidding": ba-hazzar (never بشويش)
                if snd:
                    return "%sa-%s" % (said[:-1], snd)
    return ""


def _other_text(other):
    """`other` as the line reads it: one string (wordnames.other_side's, the translations joined).  A list or tuple of
    them is joined (a0.8.7: a list gave an empty `tr` and no error); what is no text is dropped."""
    if isinstance(other, str):
        return other or None
    if isinstance(other, (list, tuple)):
        return " ".join(x for x in other if isinstance(x, str) and x.strip()) or None
    return None


def chunk_sounds(code, sentence, chunks=None, *, scheme="", other=None, english=None, analyzer=None, pack=None,
                 analysis=None, names=None, register=None, diacritised=None, given=None, objects=None):
    """Each chunk's sound, from the sentence it stands in.

    `code`: the language (a registry code or key, "fa", "ar.egy", "hi", "ja", "zh"); `sentence`: the sentence as the
    text has it; `chunks`: its chunks in order, each its text (a substring of the sentence) or (start, length) --
    None reads the sentence as one chunk; `scheme`: "" (the classic transliteration) or "ipa" (the book's or video's
    `translit`); `other`: the sentence's translations in Latin letters, for a name the line reads from them
    (wordnames.other_side; one string, or a list of them, joined); `english`: the sentence's English, a cue for an Arabic verb's person; `analyzer`: None
    uses the language's analyzer where this computer has it, False never; `pack`: an open Words pack whose stored
    choices, readings and ezafes the line takes first (the line a device draws); `analysis`: the analyzer's Result
    of this very sentence, made by the caller (Persian: its parse and ezafe; Arabic: its choices), used instead of
    parsing it again; `names`: {a word as the sentence writes it: the name as the sentence's translation spells it}
    ({"اسلیترین": "Slytherin"}), the first witness of a name's sound where its consonants agree; `register`: the
    page's, "spoken" for a video's subtitles (the object marker said ro, منو man-o), as units is given it;
    `diacritised`: the sentence with an Arabic diacritiser's vowels, one witness of the line (RULE_AR_DIACRITISER) --
    None asks the analyzer level's optional vocaliser where this computer has it (never with `analyzer` False, never
    for a variety), False never.

    -> {"code", "scheme", "levels": {"dictionary", "analyzer", "vocaliser", "list", "sources"}, "words": [per word: "at", "end",
    "w" (as written), "sound", "s" (spoken, where it differs), "how", "said", "alts", "guess", "source", "sure"],
    "chunks": [per chunk: "text", "at", "end", "tr", "tr_spoken" (where the spoken line differs), "kana" (Japanese),
    "words" (Japanese, Chinese: the word line), "unread" (words with no sound), "sure", "word_index" ([i] of
    "words")]}.  Never raises: a language or an install that can say nothing gives chunks with "" sounds."""
    L = languages.get_or_default(code)
    sentence = sentence or ""
    chunks = [sentence] if chunks is None else list(chunks)
    spans = _locate(sentence, chunks)
    use_an = analyzer is not False and _installed(code, "analyzer")
    levels = {"dictionary": _installed(code, "dictionary"), "analyzer": False, "vocaliser": False,
              "list": _installed(code, "list") if L.code == "fa" else False,
              "sources": [n for n, _f in SOURCES]}
    res = {"code": L.code if "." not in str(code) else str(code), "scheme": scheme, "levels": levels,
           "words": [], "chunks": []}
    if L.words:
        return _word_layer(L, chunks, spans, sentence, res)
    if L.code == "en" and RULE_EN_SOUND_LINE and levels["dictionary"]:
        return _en_layer(sentence, chunks, spans, analysis if analysis is not None else (None if use_an else False),
                         res)
    if L.script == "latin":
        res["chunks"] = [{"text": _chunk_text(sentence, c, s), "at": s[0] if s else None, "end": s[1] if s else None,
                          "tr": "", "unread": 0, "sure": SURE, "word_index": []} for c, s in zip(chunks, spans)]
        return res
    other = _other_text(other)
    stops = [sp[1] for sp in spans[:-1] if sp]
    try:
        words, used = _windows(code, sentence, other, english, use_an, pack, analysis, stops=stops, given=given)
    except Exception:                                           # a reading is a help, never a fault
        words, used = [], {"analyzer": False}
        if other is not None:                                   # a name read from the translation: never the line
            try:
                words, used = _windows(code, sentence, None, english, use_an, pack, analysis, stops=stops,
                                       given=given)
            except Exception:
                pass
    levels["analyzer"] = bool(used.get("analyzer"))
    if L.code == "fa" and register == "spoken" and RULE_SPOKEN_OBJECT:
        _spoken_object(code, words)
    elif L.code == "fa" and objects and RULE_OBJECT_AS_UNITS_READ:
        _spoken_object(code, words, only=objects)
    if diacritised is None and analyzer is not False and RULE_AR_DIACRITISER and str(code) in _DIACRITISER_CODES:
        diacritised = _vocalise(code, sentence)                 # the analyzer level's optional vocaliser
    voc_of = _vowelled_spans(sentence, diacritised) if diacritised and str(code) in _DIACRITISER_CODES else None
    if voc_of is None:
        diacritised = None
    levels["vocaliser"] = bool(voc_of) and RULE_AR_DIACRITISER
    for w in words:
        lat = _name_of(names, w.get("w") or "")
        if lat and (w.get("gap") or w.get("how") in ("name", "letters") or w.get("pos") == "name"):
            snd = name_from_translation(code, w["w"], lat)
            if snd:
                w.update(sound=snd, gap=False, how="name", said="the translation writes the name \u201c%s\u201d" % lat,
                         alts=[], source="name")
                w.pop("guess", None)
        if L.code == "fa" and not w.get("gap"):
            _classical_ezafe(w)
        if L.code == "fa" and RULE_TEXT_VOWELS_FIRST and _FA_MARKS.search(w.get("w") or ""):
            _text_witness(w)
            _mend_by_text(w)
        elif L.code == "fa" and not w.get("gap"):
            _mend_by_list(code, w)
        if L.code == "ar" and RULE_AR_TEXT_VOWELS and _AR_MARKS.search(w.get("w") or ""):
            _ar_text_witness(w)
            _ar_partial_marks(w)
        elif diacritised and str(code) in _DIACRITISER_CODES and RULE_AR_DIACRITISER and w.get("at") is not None:
            _ar_diacritiser_witness(w, voc_of(w["at"], w["end"]))
        if L.code == "hi" and not w.get("gap") and w.get("sound"):
            k = words.index(w)
            w["sound"] = _hi_letters(w.get("w") or "", w["sound"], words[k - 1].get("w") if k else None, code)
        if w.get("gap") and RULE_DIALECT_VERBS and "." in str(code):
            snd = dialect_reading(code, w["w"], english)
            if snd:
                w.update(sound=snd, gap=False, how="dialect", said=_DIALECT_SAID, alts=[])
                w.pop("guess", None)
        if w.get("gap") and RULE_LETTERS_FOR_A_GAP:
            snd = letters_reading(code, w["w"], other)
            if snd:
                w.update(sound=snd, gap=False, how="letters", guess=GUESS_LETTERS, alts=[])
        if RULE_EGYPTIAN_G and str(code).endswith(".egy") and w.get("sound"):
            w["sound"] = w["sound"].replace("j", "g")           # ج is g on an Egyptian page (ʿāgib, never ʿājib)
        w["source"] = _source(w)
        w["sure"] = _level(w)
        if L.code == "fa" and not w["gap"] and w["source"] not in ("name",):
            try:
                import lookup                                   # noqa: E402
                bare = re.sub("[\u064b-\u0652\u0670]", "", lookup._bare(w["w"], L) or w["w"])
                t = _hyphens_kept(code, bare, w["sound"])
            except Exception:                                   # a hyphen is a help, never a fault
                t = w["sound"]
            if w.get("guess_end") and RULE_NO_EZAFE_AFTER_CLITIC and _AFTER_CLITIC.search(t):
                t = re.sub(r"-y?e$", "", t)                     # otāq-am-e: the parse's ezafe after a clitic, never
                w["no_ezafe"] = True
            if t != w["sound"]:
                w["tr"] = t                                     # the sound as `tr` writes it (the line keeps its own)
    res["words"] = words
    for c, s in zip(chunks, spans):
        if s is None:                                           # not in the sentence: read alone
            alone = chunk_sounds(code, _chunk_text(sentence, c, s), None, scheme=scheme, other=other,
                                 english=english, analyzer=analyzer, pack=pack)
            one = dict(alone["chunks"][0]) if alone["chunks"] else {"tr": "", "unread": 0, "sure": NONE}
            one.update(at=None, end=None, word_index=[], alone=True)
            res["chunks"].append(one)
            continue
        tr, inside = _chunk_line(sentence, s[0], s[1], words, scheme, code, False)
        sp, _ = _chunk_line(sentence, s[0], s[1], words, scheme, code, True)
        idx = [words.index(w) for w in inside]
        one = {"text": sentence[s[0]:s[1]], "at": s[0], "end": s[1], "tr": tr,
               "unread": sum(1 for w in inside if w["gap"]), "sure": weakest(w["sure"] for w in inside),
               "word_index": idx}
        if sp != tr:
            one["tr_spoken"] = sp
        res["chunks"].append(one)
    return res


def words_sounds(code, text, readings=None, ezafe=None, choice=None, parse=None, listed=None, english=None,
                 other=None, analyzer=None):
    """THE WORDS LINE, READ AS A BOOK'S (a0.8.7; the owner, asked whether the Words door's line should use the line
    built for books and videos: "Yes, use it"): {(at, end): word} of chunk_sounds' words of the sentence `text` --
    "sound", "s", "how", "said", "alts", "guess", "gap" --, what a pack stores of it (`readings`, `ezafe`, `choice`,
    `listed`, wordgen.pack_*) and the parse the caller made taken first, the analyzer's where the pack stores none.
    wordgen._sentence_reading draws its line with these sounds: the gap of a cloze, the studied word, the spoken
    form and the popover stay its own.  {} for a language the line reads otherwise (Latin letters, Japanese, Chinese)
    and on any fault.  `analyzer` False: the sentence is read without this computer's analyzer (wordgen's
    RULE_ASSEMBLY_ANALYZER)."""
    L = languages.get_or_default(code)
    # Japanese and Chinese keep the Words line's own: its kana, and its pinyin written in citation tones with the tone
    # changes in the spoken line (wǒ bù qù, said bú) -- the glosser's pinyin says the changes, which is that spoken line
    if L.words or L.script == "latin" or not text:
        return {}
    given = {"readings": readings, "ezafe": ezafe, "choice": choice, "parse": parse, "listed": listed}
    try:
        res = chunk_sounds(code, text, None, other=other, english=english, given=given, analyzer=analyzer)
    except Exception:                                          # a reading is a help, never a fault
        return {}
    return {(w["at"], w["end"]): w for w in res.get("words") or () if w.get("at") is not None}


def _chunk_text(sentence, c, span):
    if span:
        return sentence[span[0]:span[1]]
    return c if isinstance(c, str) else ""


# a0.8.7: Japanese's rōmaji `tr` from the line's own kana, by lib/lang/ja.romaji.json (it was left "")
RULE_JA_ROMAJI = True


def _word_layer(L, chunks, spans, sentence, res):
    """Japanese and Chinese: lib/fill_words.py's way, per chunk -- lib/words.py's word line and the reading the
    words spell (wordline.reading_from): `kana` for a language with a reading, the pinyin `tr` for one without."""
    import wordline                                             # noqa: E402
    try:
        import words as wordcut                                 # noqa: E402
        here = wordcut.available(L.code)
    except Exception:
        here = False
    res["levels"]["analyzer"] = bool(here)
    for c, s in zip(chunks, spans):
        text = _chunk_text(sentence, c, s)
        line = ""
        if here:
            try:
                line = wordcut.line(text, L.code, "")
            except Exception:
                line = ""
        said = wordline.reading_from(line, L) if line else ""
        pairs = []
        if line:
            try:
                pairs = wordline.parse(line)
            except Exception:
                pairs = []
        base = len(res["words"])
        unread = 0
        for surface, reading in pairs:
            if not surface.strip() or all(not unicodedata.category(ch)[0] in "LN" for ch in surface):
                continue
            need = bool(wordline.HAN.search(surface)) or not L.reading
            gap = need and not reading
            unread += 1 if gap else 0
            res["words"].append({"w": surface, "sound": reading, "gap": gap, "source": "analyzer",
                                 "sure": NONE if gap else SURE})
        one = {"text": text, "at": s[0] if s else None, "end": s[1] if s else None,
               "unread": unread if line else (1 if text.strip() else 0),
               "sure": NONE if not said else weakest(w["sure"] for w in res["words"][base:]) if
               len(res["words"]) > base else SURE,
               "word_index": list(range(base, len(res["words"]))), "words": line}
        one["kana" if L.reading else "tr"] = said
        if L.reading:                                           # the rōmaji from the same words (lib/lang/<code>.romaji.json)
            one["tr"] = translit.romaji(L.code, pairs) if said and RULE_JA_ROMAJI and L.require_tr else ""
        res["chunks"].append(one)
    return res


# ---------------------------------------------------------------- one word of a sentence (the dictionary panel)

_SEEN = {}


def word_at(code, sentence, at, **kw):
    """The word of `sentence` that covers offset `at`, as chunk_sounds reads it in that sentence (its sound, how,
    how sure, its other sounds), or None: what the dictionary panel of a book or a video shows for a tapped word, so
    the panel, the Words line and the glossing option say one thing.  The sentence's reading is kept for a while."""
    k = (code, sentence, tuple(sorted((a, str(b)) for a, b in kw.items())))
    if k not in _SEEN:
        if len(_SEEN) > 500:
            _SEEN.clear()
        _SEEN[k] = chunk_sounds(code, sentence, None, **kw)
    for w in _SEEN[k]["words"]:
        if w.get("at") is not None and w["at"] <= at < w["end"]:
            return w
    return None


# ---------------------------------------------------------------- the contract's seam (docs/glossing.md, F)

# a0.8.7 (core's re-read after 399689f7): THE VOCABULARY'S HEAD SAYS WHAT THE LINE SAID.  The \\dw of a word took its
# sound from the unit's entry (سر 784 "secret": sirr) while the line read the word sar-am (سر "head" + -am); and a lemma
# in a spelling no row holds (جرأت, the text's جرئت) had none while the line read jor'at.  head_sound gives the head's
# sound the line chose, or "" where the line says nothing about it (the caller's own rule then).
RULE_HEAD_AS_THE_LINE = True
_FA_HAMZA = str.maketrans({"أ": "ء", "إ": "ء", "ئ": "ء", "ؤ": "ء", "\u0654": "ء", "ي": "ی", "ك": "ک"})


# a0.8.7, English as the text: the English sound line (lib/ensound.py, docs/lang/en.md §Transliteration) -- IPA
# in the house style from en.db's, the function words weak, the endings as said; a word en.db cannot say is left out
# and counted in the chunk's `unread`, never guessed.  Whether a chunk's `tr` and a head's sound reach the page is
# core's (gloss_units, require_tr); this line answers for English as for any language.
RULE_EN_SOUND_LINE = True


def _en_layer(sentence, chunks, spans, analysis, res):
    import ensound
    got = ensound.line(sentence, analysis=analysis if analysis is not None else None)
    res["levels"]["analyzer"] = bool(analysis)
    res["words"] = [dict(w, said="", alts=[], guess=not w["sound"]) for w in got["words"]]
    for c, sp in zip(chunks, spans):
        ws = [k for k, w in enumerate(got["words"]) if sp and sp[0] <= w["at"] < sp[1]]
        res["chunks"].append({"text": _chunk_text(sentence, c, sp), "at": sp[0] if sp else None,
                              "end": sp[1] if sp else None,
                              "tr": " ".join(got["words"][k]["sound"] for k in ws if got["words"][k]["sound"]),
                              "unread": sum(1 for k in ws if not got["words"][k]["sound"]), "sure": SURE,
                              "word_index": ws})
    return res


# a0.8.7 (diag-c's fa-en at core 21a766a2): the vocabulary said guftan, giriftan, zindagī -- the dictionary's classical
# romanisation, its translit column -- beside the line's goft, gereftan, zendegi, in 42 of 150 chunks; and پرفسور,
# بکلی, چوبدستی had no sound at all.  Where no dictionary reading begins the line's piece, the head is the LINE'S OWN
# reading of the lemma: the look-up's reading of the entry the lemma heads (the IPA's, Iranian: goftan), the one the
# piece begins with first (کرد kord where the line said kord-hā); a word no entry heads, the line's reading of it.
# Persian only: measured there (the other languages keep the caller's own rule).
RULE_HEAD_BY_THE_LINE = True
_LEMMA_READINGS = {}


def _lemma_reading(code, lemma):
    """(the line's reading of `lemma` as a headword, [its other readings]): the look-up's sound of each entry the lemma
    heads, the first the main one; a lemma of several words, each word's; no entry, the line's reading of the word."""
    k = (code, lemma)
    if k in _LEMMA_READINGS:
        return _LEMMA_READINGS[k]
    got = ("", [])
    try:
        import lookup                                           # noqa: E402
        L = languages.get_or_default(code)
        parts = lemma.split()
        mains, alts = [], []
        for part in parts:
            r = lookup.look_up(code, part) or {}
            hits = [h for w in r.get("words") or () for h in w.get("hits") or ()]
            plain = lambda x: lookup._fold(re.sub("[\u064b-\u065f\u0670\u0640\u200c]", "", x or ""), L)  # noqa
            own = [h.get("said") or h.get("head_sound") or "" for h in hits if plain(h.get("headword")) == plain(part)]
            own = list(dict.fromkeys(x for x in own if x and " " not in x and not L.has_script(x[0])))
            if not own:
                tr = (line(code, part, analysis=False) or {}).get("tr", "").strip()
                # a headword has no ezafe, and a final ی is its own letter (چوبدستی: čubdasti, never čubdast-i)
                tr = re.sub(r"-i$", "i", re.sub(r"-(e|ye)$", "", tr))
                own = [tr] if tr and not any(L.has_script(ch) for ch in tr) else []
            if not own:
                mains = []
                break
            mains.append(own[0])
            if len(parts) == 1:
                alts = own[1:]
        got = (" ".join(mains), alts) if mains else ("", [])
    except Exception:                                           # noqa: BLE001  a reading is a help, never a fault
        got = ("", [])
    if len(_LEMMA_READINGS) > 5000:
        _LEMMA_READINGS.clear()
    _LEMMA_READINGS[k] = got
    return got


# a0.8.7 (diag-b's Chinese report): 32,705 of zh.db's 170,140 word entries have an empty translit (出門人 is one), so
# a vocabulary entry for such a word had no sound.  Where NO row of the word has a reading, its head is said by its
# characters, each from its own entry (a simplified one reached through its form row), a piece of two or more with
# its own sounded entry first (銀行 of 銀行家): the reading the analyzer gives the word (even one the character's
# entries lack: zh.db's 的 and 地 hold dì alone, 都 dū alone), else the character's commonest; then 不 and 一 changed as the line changes them (the language's
# `tone_change`).  Only a language whose words rules say a character is one syllable (`head_from_characters`,
# zh.words.json): a Japanese kanji's reading depends on its word and does not compose.  The sound is marked composed
# (`how`), never the dictionary's own; a character with no sound in its entries gives no head at all, nor a text
# word that is not the lemma in its own or its other spelling (給燒 reaching the dialect entry 急燒).
RULE_HEAD_FROM_CHARACTERS = True


class Composed(str):
    """A head sound made from the characters' own entries: a str, with `how` "composed"."""
    how = "composed"


def _reading_rows(code, head):
    """The non-empty translits of the rows `head` names: its own headword's, else an entry a form row of it reaches."""
    import lookup                                               # noqa: E402
    c = lookup._conn(code)
    if c is None:
        return []
    own = c.execute("SELECT translit FROM entry WHERE headword = ? ORDER BY id", (head,)).fetchall()
    got = [r[0] for r in own if r[0]]
    try:
        # another spelling's entry only for a head with no row of its own (门 of 門; 渠's rows, never 伊's yī)
        got += [] if own else [r[0] for r in c.execute(
            "SELECT e.translit FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? AND e.translit != '' "
            "AND length(e.headword) = length(?) ORDER BY e.id", (head, head))]
    except Exception:                                           # noqa: BLE001  no form table: the headword's rows
        pass
    return [x.strip() for r in got for x in re.split(r"\s*,\s*", r) if x.strip()]


def _same_character(code, w, h):
    """Is `w` the character `h` itself or its other spelling (门 of 門: a form row of `w` reaches `h`'s entry)?"""
    if w == h:
        return True
    import lookup                                               # noqa: E402
    try:
        return lookup._conn(code).execute(
            "SELECT 1 FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? AND e.headword = ? LIMIT 1",
            (w, h)).fetchone() is not None
    except Exception:                                           # noqa: BLE001  no form table: the lemma's own
        return False


def composed_head(code, lemma, word=None):
    """`lemma`'s head said by its characters (above), a Composed; "" where any row of the lemma has a reading, the
    language does not compose, or a character has no sound."""
    import words                                                # noqa: E402
    L = languages.get_or_default(code)
    R = words.rules(L.code)
    lemma = (lemma or "").strip()
    if not (RULE_HEAD_FROM_CHARACTERS and R.get("head_from_characters") and len(lemma) > 1):
        return ""
    import wordline                                             # noqa: E402
    if not all(wordline.HAN.search(ch) for ch in lemma):
        return ""
    try:
        import lookup                                           # noqa: E402
        if _reading_rows(code, lemma) or (word and word != lemma and _reading_rows(code, word)):
            return ""
        h = lookup.entry_of(code, lemma)
        if h and (h.get("head_sound") or "").strip():
            return ""
        from pypinyin.contrib.tone_convert import to_tone, to_tone3
        if word and not (len(word) == len(lemma) and all(_same_character(code, w, h) for w, h in zip(word, lemma))):
            return ""                       # the text's word is another (給燒 reaching 急燒): the lemma's sound is not its
        written = word or lemma
        got = words.zh_syllables([written], R, dictionary=False)
        said = list(got[0]) if got else [""] * len(lemma)
        out, whole, at, k = [], {}, [], 0
        while k < len(lemma):
            # the longest piece of two characters or more with its own sounded entry first (銀行 yínháng of 銀行家:
            # pypinyin reads a word it does not hold a character at a time, 行 xíng); never the whole lemma
            n = next((n for n in range(len(lemma) - k - (1 if k == 0 else 0), 1, -1)
                      if _reading_rows(code, lemma[k:k + n]) or _reading_rows(code, written[k:k + n])), 0)
            at.append(k)
            if n:
                piece = (_reading_rows(code, lemma[k:k + n]) or _reading_rows(code, written[k:k + n]))[0]
                whole[len(out)] = piece.replace(" ", "")
                mark = next((unicodedata.normalize("NFD", c)[1:2] for c in piece
                             if unicodedata.normalize("NFD", c)[1:2] in "\u0304\u0301\u030c\u0300"
                             and len(unicodedata.normalize("NFD", c)) > 1), "")
                out.append("x%d" % ("\u0304\u0301\u030c\u0300".index(mark) + 1) if mark else "x")
                k += n
                continue
            ch = lemma[k]
            own = [to_tone3(x) for x in _reading_rows(code, ch)]
            if not own and written[k] != ch:
                own = [to_tone3(x) for x in _reading_rows(code, written[k])]
            if not own:
                return ""
            a = said[k] if k < len(said) else ""
            if a:                       # the analyzer's, even one the entries lack: zh.db's 的 and 地 rows hold dì
                out.append(a)           # alone, 都's dū alone (dōu, de: a blind reader, 2 of 40 wrong without it)
            else:
                out.append(collections.Counter(own).most_common(1)[0][0])
            k += 1
        changes = set(R.get("tone_change") or ())
        chars = [written[j] for j in at]                        # a piece stands by its first character
        for i, j in enumerate(at):
            if i not in whole and (written[j] in changes or lemma[j] in changes):
                out[i] = words._changed(chars, out, i) or out[i]
        text = ""
        for i, x in enumerate(out):
            p = whole.get(i) or to_tone(x)
            text += ("'" if text and p[:1] in "aoeāáǎàōóǒòēéěè" else "") + p
        return Composed(text) if text else ""
    except Exception:                                           # noqa: BLE001  a sound is a help, never a fault
        return ""


def head_sound(code, lemma, said, word=None):
    """The sound of `lemma`'s head as the line said its word (`said`, the line's piece without its ezafe: sar-am):
    the headword's reading the piece begins with (sar of sar-am, a whole piece between hyphens); where no row holds
    the lemma, the piece itself when the word is the lemma in another spelling of its hamza (جرئت for جرأت); else ""."""
    if RULE_EN_SOUND_LINE and languages.get_or_default(code).code == "en":
        import ensound
        return ensound.head(lemma)                      # look after: lʊk ˈæftər (its parts: ensound.parts)
    if RULE_HEAD_FROM_CHARACTERS and lemma:
        got = composed_head(code, lemma, word)
        if got:
            return got
    if not (RULE_HEAD_AS_THE_LINE and lemma and said):
        return ""
    by_line = RULE_HEAD_BY_THE_LINE and languages.get_or_default(code).code == "fa"
    if " " in said.strip() or " " in lemma.strip():
        return _lemma_reading(code, lemma)[0] if by_line else ""
    try:
        import lookup                                           # noqa: E402
        rows = [r[0] for r in lookup._conn(code).execute(
            "SELECT translit FROM entry WHERE headword = ? ORDER BY id", (lemma,)).fetchall() if r[0]]
    except Exception:                                           # noqa: BLE001  no dictionary: nothing to say
        return ""
    pieces = said.strip().split("-")
    starts = ["-".join(pieces[:k]) for k in range(1, len(pieces) + 1)]
    if rows:
        got = next((s for s in starts if s in rows), "")
        if got or not by_line:
            return got
    if by_line:
        main, alts = _lemma_reading(code, lemma)
        got = next((s for s in starts if s in [main] + list(alts)), "") or main
        if got:
            return got
    if rows or word is None or "-" in said:
        return ""
    plain = lambda x: re.sub("[\u064b-\u065f\u0670\u0640\u200c]", "", x or "").translate(_FA_HAMZA)  # noqa: E731
    return said.strip() if languages.get_or_default(code).code == "fa" and plain(word) == plain(lemma) and \
        word != lemma else ""


def line(code, sentence, units=None, analysis=None, variety=None, chunks=None, scheme="", other=None, english=None,
         names=None, register=None, diacritised=None):
    """docs/glossing.md's `glosssound.line`: the sentence's sound line, {"tr", "kana", "pieces": [{"span", "sound",
    "how", "alts", "sure", "source", "w"}], "chunks": [...] (chunk_sounds' per chunk, where `chunks` is given: spans
    [start, end] or texts), "levels"}.  `tr` is the whole sentence's (classic or `scheme` "ipa"); a chunk's `tr` is
    asked with `chunks`, never cut out of the sentence's string (its hyphens, punctuation and gaps are the chunk's).
    `analysis`, an analyzer Result of the sentence already made by the caller, is used instead of parsing it again;
    `variety` reads the sentence as that variety (ar + "egy" -> "ar.egy"); `units` (the units lane's) are not needed:
    a unit the dictionary holds is read as itself by the line already -- but where units reads an object pronoun's
    spoken spelling as another headword (منو: مرا), the line says it so (RULE_OBJECT_AS_UNITS_READ)."""
    key = code if not variety else "%s.%s" % (languages.get_or_default(code).code, variety)
    spans = None
    if chunks is not None:
        spans = [(c[0], c[1] - c[0]) if isinstance(c, (list, tuple)) else c for c in chunks]
    objects = _objects_units_read(code, units) if units and languages.get_or_default(code).code == "fa" else None
    got = chunk_sounds(key, sentence, spans, scheme=scheme, other=other, english=english, analysis=analysis,
                       names=names, register=register, diacritised=diacritised, objects=objects or None)
    whole = chunk_sounds(key, sentence, None, scheme=scheme, other=other, english=english,
                         analysis=analysis, names=names, register=register,
                         diacritised=diacritised, objects=objects or None) if spans else got
    one = whole["chunks"][0] if whole["chunks"] else {}
    out = {"tr": one.get("tr", ""), "kana": one.get("kana", ""), "levels": got["levels"],
           "pieces": [{"span": [w["at"], w["end"]] if w.get("at") is not None else None, "w": w["w"],
                       "sound": w["sound"], "tr": w.get("tr") or w["sound"], "how": w.get("how", ""),
                       "alts": w.get("alts") or [], "sure": w["sure"], "source": w["source"]}
                      for w in got["words"]]}
    if spans is not None:
        out["chunks"] = got["chunks"]
    return out
