# SPDX-License-Identifier: GPL-3.0-or-later
"""THE DICTIONARY PANEL READS UNITS (a0.8.7, second round).

The readers' look-up door (serve.py _lookup_answer: a book's __lookup, the player's /youtube/api/lookup, the Words
door's /words/api/dict) answers one row per word of the chunk it was sent: lookup.look_up, then lookup.in_context
with the sentence.  Two things are added here, after in_context and before verbs.attach, and nothing else changes:

A. EVERY WORD OF THE TEXT HAS ITS ROW.  A book cut one chunk per sentence (chunker.DEFAULT_WAY) sends the whole
   sentence, and look_up stopped at CHUNK_WORDS (24) different words: the panel had no row for a long sentence's
   last words.  The door asks look_up the `whole` way and once() lists a word written twice once, as before.

B. THE UNIT IN THE PANEL.  glossunits.units reads the sentence once (cached here, so a chunk's rows cost one reading
   of its sentence, and a sentence's chunks one reading between them):
   - a unit of several words with a dictionary entry (a compound or light verb, also split; a reflexive or clitic
     verb; an idiom, a phrase) is added FIRST to each of its words' `compounds`, in lookup.around's shape
     {"head", "pos", "hit", "pieces": [[at, len]] in the sentence, "words"}, unless the row has that entry there
     already.  The page draws `compounds` first (lib/tex2html.py cloudCompounds and the editor's sidebar, the
     player's phrase box), so nothing in a layout changes;
   - a word whose units lemma is not the panel's first lemma (an elision: «quand’» is quando; هری is not هر) gets
     the units lemma's entry FIRST among its hits, the panel's own after it, none removed -- in the languages of
     LEMMA_FIRST only, each admitted on its own read;
   - a NAME adds nothing and removes nothing (names in the panel are a0.8.9's); a unit the reader marks unsure
     (`sure: false`), or one whose entry is not in the bilingual dictionary the panel reads, adds nothing;
   - a unit carrying `passive_of` (Persian X شدن read from the X کردن entry) is shown as X شدن with the reader's
     note, the کردن entry's senses under it, never the کردن headword as if it were the word.
   The analyzer is used where it is installed and the reader chose it (Settings -> Linguistic analysis: the same
   choice lookupassist obeys), never for a variety; without it units still reads the dictionary's compounds.

The payload keeps its shape (the Android app reads it): more entries in `compounds`, an order among `hits`.
ON = False answers as before B; WHOLE = False as before A."""
import collections
import copy
import re
import threading
import unicodedata

import languages
import lookup

ON = True                    # B: the units in the panel (measured)
WHOLE = True                 # A: every word of the text its row, a word written twice once
# THE LEMMA REORDER, per language: a one-word unit's lemma put first only where two blind readers found it better
# (fa 2.5 : 0.5, hi 9.25 : 2.75; a second read: ca 8 : 1, fr 6 : 0, en 6 : 0, zh 9.75 :
# 2.25; a third: es 24.75 : 5.25 on 30 more rows; ja 16 : 14 on 30 more, it 6 : 4, ar 6 : 4, tr 3 : 2, de 3 : 3 are near a coin
# until the units lane's mends are in).
# A language joins on its own read.  The compounds are added in every language.
LEMMA_FIRST = {"fa", "hi", "ca", "fr", "en", "zh", "es"}

# A READER WITHOUT THE ANALYZER (Settings -> Linguistic analysis "off", the default): units reads a unit of several
# words over the dictionary's lemmas with no parse to link them, and calls it unsure; none reached the panel.  With
# SURFACE on, such a unit is taken where the sentence writes it as the entry does: its pieces side by side, as many
# written words as the headword, no placeholder in the headword (zu etwas kommen, full of oneself), the entry's
# first sense not a form or a pointer (see full, of), and not grammar words alone (de l').  Each refusal is counted.
# Per language, on two blind readers: fa 24.25 : 6.75 on 31 rows.  es 6 : 16,
# fr 2.75 : 5.25, en 5 : 8 lose (a phrase led or closed by a grammar word read on a lemma: «de suyo» on «de su»,
# «histoire de» on «histoire du»); it, hi, ar, ca, de had 2 to 4 rows each, too few to decide.
SURFACE = {"fa"}
PLACEHOLDERS = {"etwas", "jemand", "jemanden", "jemandem", "jemandes", "oneself", "one's", "someone", "someone's",
                "somebody", "something", "sb", "sth", "qualcosa", "qualcuno", "qc", "qn", "algo", "alguien", "quelque",
                "quelqu'un", "quelqu’un", "qqch", "qqn", "algú", "کسی", "چیزی", "birini", "birine", "birinin", "किसी",
                "شيء", "فلان", "...", "…"}
POINTER = re.compile(r"^\s*(see\b|used other than figuratively|(alternative|obsolete|archaic|dated|misspelling|plural|"
                     r"feminine|masculine|inflection|abbreviation|contraction|eye dialect|nonstandard|apocopic|"
                     r"[a-z-]+ (form|spelling|participle)) [^;]*\bof\b)", re.I)

# the units kinds of several words that become a row's compound (glossunits.KIND's values)
MULTI = {"compound-verb", "split-verb", "idiom", "phrase", "proverb"}
# the units kinds of one word whose lemma may come first ("clitic": cantarla is cantare's)
SINGLE = {"word", "clitic", "suffix-chain"}

COUNTS = collections.Counter()     # readings (units asked), analyses, hits (dictionary asks for an entry), added
_READS = collections.OrderedDict()
_READS_MAX = 128
_LOCK = threading.Lock()


def forget():
    with _LOCK:
        _READS.clear()
    COUNTS.clear()


def once(result):
    """look_up's answer read `whole`, with a word written twice listed once (its first row), as the panel lists them."""
    if not result:
        return result
    seen, keep = set(), []
    for w in result.get("words") or []:
        if w.get("word") in seen:
            continue
        seen.add(w.get("word"))
        keep.append(w)
    result["words"] = keep
    return result


def _analysis_for(code, sentence, variety=None):
    """The analyzer's reading of the sentence where the reader chose an analyzer for the look-up and one is
    installed for the language; None otherwise (the dictionary alone)."""
    if variety:
        return None
    try:
        import analysisconfig
        if analysisconfig.choice("lookup") == "off":
            return None
        import analyzer
        if not analyzer.available(code):
            return None
        COUNTS["analyses"] += 1
        got = analyzer.analyze(code, sentence, syntax=True)
        return got if getattr(got, "ok", False) else None
    except Exception:                   # the analysis may cost the units' surety, never the look-up
        return None


_analysis = _analysis_for


def _units(code, sentence, variety, register):
    k = (code, variety or "", register or "", sentence)
    with _LOCK:
        if k in _READS:
            _READS.move_to_end(k)
            return _READS[k]
    import glossunits
    COUNTS["readings"] += 1
    read = _analysis(code, sentence, variety)
    import resolve
    was = getattr(resolve._ASKED, "alone", False)
    resolve._ASKED.alone = was or read is not None      # with the analyzer, each word without another beside it
    try:
        got = glossunits.units(code, sentence, read, variety=variety, register=register)
    finally:
        resolve._ASKED.alone = was
    with _LOCK:
        _READS[k] = got
        while len(_READS) > _READS_MAX:
            _READS.popitem(last=False)
    return got


def _hit(code, entry, rows=()):
    """The dictionary's hit for a units entry, in look_up's shape: from the row's own hits where it is there, else
    asked of the bilingual dictionary by its headword and matched by its id.  None for an entry of another
    dictionary (the own Wiktionary's, a written list's) the bilingual one does not hold under that headword."""
    if not entry:
        return None
    head, eid, own = entry.get("headword") or "", entry.get("id"), entry.get("dict") == "bilingual"
    for h in rows:
        if (own and h.get("entry") == eid) or (not own and h.get("headword") == head):
            return h
    c = lookup._conn(code)
    if c is None or not head:
        return None
    COUNTS["hits"] += 1
    for h in lookup._hits_for(c, unicodedata.normalize("NFC", head)):
        if (own and h.get("entry") == eid) or (not own and h.get("headword") == head):
            h.pop("_tier", None)
            # asked by its HEADWORD, the hit's note says what the headword's own form is (تعارف کردن: "infinitive,
            # indicative past plural third-person"), never the sentence's word: left out
            h.pop("note", None)
            h.pop("of_form", None)
            return h
    return None


def _surface(code, u, sentence):
    """May an unsure unit be taken as the sentence writes it?  (SURFACE) -> True, or False with its refusal counted."""
    L = languages.get_or_default(code)
    head = ((u.get("entry") or u.get("passive_of") or {}).get("headword") or u.get("lemma") or "")
    words = [w for w in re.split(r"[\s\u200c]+" if L.code == "fa" else r"\s+", head) if w]
    why = None
    if any(lookup._fold(w, L) in PLACEHOLDERS or w in PLACEHOLDERS for w in words) or "…" in head or "..." in head:
        why = "placeholder"
    elif len(words) != len(u["pieces"]) and L.spaced:
        why = "count"
    elif any(re.search(r"\w", sentence[x[1]:y[0]]) for x, y in zip(u["pieces"], u["pieces"][1:])):
        why = "apart"
    else:
        import glossunits
        gram = glossunits.grammar_words(code, files=False)
        if all(lookup._fold(w, L) in gram for w in (u.get("words") or words)):
            why = "grammar"
    if why:
        COUNTS["surface_refused_" + why] += 1
        return False
    return True


def _seen(code, u, sentence, made):
    """_surface once a unit: the unit's pieces stand for it in `made` once it has been weighed."""
    key = ("surface",) + tuple(map(tuple, u["pieces"]))
    if key not in made:
        made[key] = _surface(code, u, sentence)
    return made[key]


def _overlaps(pieces, a, b):
    return any(x < b and y > a for x, y in pieces)


def _compound(code, u, sentence):
    """A units unit of several words as a row's compound, or None."""
    entry = u.get("entry")
    passive = u.get("passive_of") if not entry else None
    hit = _hit(code, entry or passive)
    if hit is None:
        return None
    if passive:
        # X شدن the dictionary lacks: the X کردن entry's senses, under the unit's own lemma and the reader's note
        hit = copy.deepcopy(hit)
        for k in ("translit", "head_sound", "spelled", "of_form", "said", "vb", "spoken"):
            hit.pop(k, None)
        hit["headword"] = u.get("lemma") or hit["headword"]
        hit["note"] = u.get("note") or ""
    return {"head": hit["headword"], "pos": hit.get("pos") or "", "hit": hit,
            "pieces": [[x, y - x] for x, y in u["pieces"]], "words": list(u.get("words") or [])}


def apply(code, result, text, sentence, variety=None, register=None):
    """B on look_up's `result` for `text` read in `sentence`, in place (see the module's docstring)."""
    if not ON or not result or not isinstance(sentence, str) or not sentence.strip():
        return result
    sentence = unicodedata.normalize("NFC", sentence)
    text = unicodedata.normalize("NFC", text or "")
    base = sentence.find(text) if text else -1
    if base < 0:
        return result
    try:
        units = _units(code, sentence, variety, register)
    except Exception:                   # the sentence's reading may cost its rows' units, never the look-up
        import traceback
        traceback.print_exc()
        return result
    if not units:
        return result
    start = 0
    made = {}
    for w in result.get("words") or ():
        word = w.get("word") or ""
        k = text.find(word, start) if word else -1
        if k < 0:
            continue
        start = k + len(word)
        a, b = base + k, base + k + len(word)
        over = [u for u in units if _overlaps(u["pieces"], a, b) and u.get("kind") != "grammar"]
        if any(u.get("kind") == "name" for u in over):
            continue                    # a name keeps its row as the panel gives it
        multi = [u for u in over if u.get("kind") in MULTI and len(u["pieces"]) > 1 and
                 (u.get("sure") is not False or (code.split(".")[0] in SURFACE and _seen(code, u, sentence, made)))]
        for u in reversed(multi):
            key = tuple(map(tuple, u["pieces"]))
            if key not in made:
                made[key] = _compound(code, u, sentence)
                if made[key] is not None and u.get("sure") is False:
                    if POINTER.search(((made[key]["hit"].get("senses") or [""])[0]) or ""):
                        COUNTS["surface_refused_sense"] += 1
                        made[key] = None
                    else:
                        COUNTS["surface"] += 1
            c = made[key]
            if c is None:
                continue
            have = w.get("compounds") or []
            if any((x.get("hit") or {}).get("entry") == c["hit"].get("entry") and x.get("head") == c["head"]
                   for x in have):
                continue
            w["compounds"] = [c] + have
            COUNTS["compounds"] += 1
        if multi or len(over) != 1 or code.split(".")[0] not in LEMMA_FIRST:
            continue
        u = over[0]
        if u.get("kind") not in SINGLE or u.get("sure") is False or not u.get("entry"):
            continue
        hits = w.get("hits") or []
        L = languages.get_or_default(code)
        lemma = u["entry"].get("headword") or u.get("lemma") or ""
        if hits and lookup._fold(hits[0].get("headword") or "", L) == lookup._fold(lemma, L):
            continue
        h = _hit(code, u["entry"], hits)
        if h is None:
            continue
        # A WORD WITH A SPOKEN READING (lib/spoken.py: Persian's colloquial forms) has its readings ordered already, by
        # the page's register: the written entry first on a page not said to be speech, a spoken reading as its small
        # closed row (خون از زخم جاری شد is blood, never the units' خواندن); خونه read as خانه first; the dictionary's
        # own colloquial page as its formal entry.  This reorder never undoes it (tests/smart/page/dictionary-spoken.mjs).
        if any(x.get("spoken") for x in hits):
            continue
        w["hits"] = [h] + [x for x in hits if x is not h]
        COUNTS["lemmas"] += 1
    return result
