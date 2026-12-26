# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WRITTEN DATABASE IN THE READERS' PANEL AND VOCABULARY (a0.8.7, lane written-use).

The readers' look-up door (serve.py _lookup_answer: a book's __lookup, the player's /youtube/api/lookup, the Words
door's after-the-answer help) answers one row per word in `words`.  Beside them the answer gains `written_rows`:
[{"word", "i", "written": [entry]}], one per word the written database (lib/writtensource.py, read through owndict's
written=True) has entries for -- the word as written, the headword the dictionary's FIRST hit reads it as (its
lemma: نیفتاده is افتادن), and the units of several words it stands in whose every word is in the sentence (جرئت
داشتن where the sentence holds جرئت and a form of داشتن) -- and `written_source`, the one credit
(writtensource.credit).  With no dictionary installed the rows are found from the text's words alone.

NOTHING OF `words` CHANGES: no row, hit, sense, compound or order (the Android app reads that payload); a page that
does not know `written_rows` draws what it drew.  The page draws them with lib/written.js as a block of their own,
under their label and credit, after the dictionary's block and never inside it.
The glossing engine never comes here (its switch is lib/written.py's, off).

Vocabulary: words(code, words) answers a list's words at once -> {word: [entry]}, the same entries.
"""
import owndict
import writtensource

MAX_PER_WORD = 4             # a word's own entries, then its units', at most this many in all


def placeholders(code):
    """A head's words that stand for any word ("someone", "something"), never asked of the sentence: DATA, the
    record's `placeholders` for the language (data/written/source.json), folded."""
    got = (writtensource.record().get("placeholders") or {}).get((code or "").split("-")[0]) or []
    return {owndict.fold(w, code) for w in got if isinstance(w, str)}


def brief(e):
    """An owndict Entry of the written source as the pages draw it."""
    s = (e.get("senses") or [{}])[0]
    ex = (s.get("cited") or [None])[0]
    return {"id": e["id"], "headword": e["headword"], "kind": e.get("kind") or "word", "pos": e.get("pos") or "",
            "meaning": s.get("definition") or "", "when": s.get("gov") or "", "labels": list(s.get("labels") or []),
            "example": ex, "explained_in": e.get("explained_in") or ""}


def _source(code, gloss):
    x = writtensource.source(code, gloss)
    return "%s.%s" % ((code or "").split("-")[0], x["key"]) if x else None


def _own(code, gloss, word):
    src = _source(code, gloss)
    if not word or not src:
        return []
    return [e for e in owndict.entries(code, word, written=gloss, via_forms=False) if e.get("source") == src]


def entries_for(code, gloss, word, lemmas=(), sentence_words=None, taken=None):
    """[brief] for one word: its own entries, then its lemmas', then the units it stands in (only those whose other
    words are all among `sentence_words`, folded, when that is given; none when it is not).  `taken`: the ids an
    earlier word of the same text already shows (a unit once, under its first word), added to as it goes."""
    out = []
    seen = taken if taken is not None else set()

    def add(es):
        for e in es:
            if e["id"] not in seen and len(out) < MAX_PER_WORD:
                seen.add(e["id"])
                out.append(brief(e))
    add(_own(code, gloss, word))
    for lem in lemmas:
        if lem and lem != word:
            add(_own(code, gloss, lem))
    if sentence_words is not None:
        src, ph = _source(code, gloss), placeholders(code)
        for f in [owndict.fold(word, code)] + [owndict.fold(x, code) for x in lemmas if x]:
            for u in owndict.units(code, f, written=gloss):
                if u.get("source") != src or u["id"] in seen:
                    continue
                parts = [p for p in owndict.fold_words(u["headword"], code) if p not in ph]
                if parts and all(p in sentence_words for p in parts):
                    e = owndict.entry(code, u["id"])
                    if e:
                        add([e])
    return out


def available(code, gloss):
    """Has the pair a written file?  A page shows only the reader's gloss language's file, and nothing for others."""
    return writtensource.path_for(code, gloss) is not None


def rows(code, gloss, result, text="", sentence=""):
    """The `written_rows` of a look-up result (left as it is): [{"word", "i", "written"}], [] where none."""
    if not available(code, gloss) or not result:
        return []
    found = result.get("words") or []
    # THE PANEL'S FIRST READING ONLY: a word's later hits reach far (خون is also read as a stem of خواندن, که as
    # کی), and an entry of theirs is not this word's
    lemmas = {id(w): [h["headword"] for h in (w.get("hits") or [])[:1] if h.get("headword")] for w in found}
    words = set()
    for w in found:
        words.add(owndict.fold(w.get("word") or "", code))
        words.update(owndict.fold(x, code) for x in lemmas[id(w)])
    for x in owndict.fold_words(sentence or text or "", code):
        words.add(x)
    words.discard("")
    out, seen, taken = [], set(), set()
    for w in found:
        word = w.get("word") or ""
        if word in seen:
            continue
        seen.add(word)
        got = entries_for(code, gloss, word, lemmas[id(w)], words, taken)
        if got:
            out.append({"word": word, "i": w.get("i"), "written": got})
    if not _spaced(code):
        # a head the dictionary's cut splits (a phrase of several of its words) is found in the text itself
        out += unspaced(code, gloss, text, taken)
    return out


def words(code, gloss, ws):
    """A Vocabulary list's words at once: {word: [brief]} for those that have any (their own entries only: a list
    has no sentence to find a unit in)."""
    if not available(code, gloss):
        return {}
    out = {}
    for w in ws[:2000]:
        if isinstance(w, str) and w.strip():
            got = entries_for(code, gloss, w.strip())
            if got:
                out[w] = got
    return out


LONGEST = 12                 # a head of a language written without spaces: at most this many characters


def unspaced(code, gloss, text, taken):
    """A LANGUAGE WRITTEN WITHOUT SPACES (languages.json's `spaced`: Japanese, Chinese): a text's words are not cut
    by spaces, and a written head may span what a dictionary cuts in two (a phrase, a compound).  Longest match, left
    to right, against the written heads themselves: [{"word", "i" (its character), "written"}]."""
    out, i, n = [], 0, len(text or "")
    while i < n:
        hit = None
        for j in range(min(LONGEST, n - i), 0, -1):
            piece = text[i:i + j]
            if not piece.strip():
                continue
            got = entries_for(code, gloss, piece, (), None, taken)
            if got:
                hit = (piece, got)
                break
        if hit:
            out.append({"word": hit[0], "i": i, "written": hit[1]})
            i += len(hit[0])
        else:
            i += 1
    return out


def _spaced(code):
    import languages
    return languages.get_or_default(code).spaced


def rows_alone(code, gloss, text, sentence=""):
    """Where no dictionary is installed: a row {"word", "i", "written"} for each word of `text` the
    written database has entries for (its own or a unit's that the sentence holds), in the text's order, once each."""
    if not available(code, gloss) or not (text or "").strip():
        return []
    import languages
    import lookup
    if not _spaced(code):
        return unspaced(code, gloss, text, set())
    L = languages.get_or_default(code)
    spans = lookup._spans(text, L)
    words = {owndict.fold(w, code) for w, _a, _n in spans} | set(owndict.fold_words(sentence or "", code))
    words.discard("")
    out, seen, taken = [], set(), set()
    for i, (w, _at, _n) in enumerate(spans):
        if w in seen:
            continue
        seen.add(w)
        got = entries_for(code, gloss, w, (), words, taken)
        if got:
            out.append({"word": w, "i": i, "written": got})
    return out
