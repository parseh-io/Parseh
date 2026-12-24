# SPDX-License-Identifier: GPL-3.0-or-later
"""The writing model's earning: questions whose answers Parseh knows, asked on install, per language.

A model may do at reading only the jobs it passed here, on this computer, for that language (docs/glossing.md "The
models").  The questions come from the compiled lexicon (`glosslexicon.earning_items`) once it exists; until then,
and wherever it has none, from what is installed here:

  pick, order   a sentence of the pair's corpus, one of its words with two or more senses in the bilingual
                dictionary, and its human translation naming the equivalents of exactly one of them: that sense is
                the answer, the senses are the options.  No model, no translator: the person who translated the
                sentence decided.
  smooth        a short sentence of the learner's language from the same corpus (a person wrote it), damaged by one
                mechanical change (two neighbours swapped, a small word dropped or added); the options are every
                phrase glossmodelwrite.smoothings makes of the damaged one, and the person's own sentence is the
                answer.  So a model earns smoothing only by preferring what people write.

The same seed gives the same questions on every computer that holds the same corpus and dictionary.

    items(code, gloss, job, n)  -> [{"job", "sentence", "span", "options", "answer"}, ...]
    passed(job, results)        -> (bool, why): the rule a job is earned by, on the answers of one language
"""
import os
import random
import re
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

SEED = 87
WORD = re.compile(r"[^\W\d_]+(?:[\u200c'\u2019-][^\W\d_]+)*", re.U)
# the words of the learner's language that carry no meaning of their own, by which an equivalent is never matched
STOP = {
    "en": set("the a an of to in on at by for with from and or but is are was were be been being it its this that these "
              "those he she they we you i me him her them us his their my your our not no do does did have has had will "
              "would can could shall should may might must there here what which who whom whose when where why how than "
              "then so if also just very one ones something someone thing".split()),
    "it": set("il lo la i gli le un uno una di a da in con su per tra fra e o ma è sono era erano che chi non si ci "
              "mi ti vi ne del dello della dei degli delle al allo alla ai agli alle dal dalla nel nella sul sulla "
              "questo questa quello quella lui lei loro noi voi io tu".split()),
}
# the job's rule (docs/glossing.md): a pick is earned when the model beats taking the first sense by a clear margin
# and is right more often than not; an order when its first is as good as a pick that earned; a smoothing only when
# it almost never makes a phrase worse
PICK_MARGIN = 0.05
PICK_FLOOR = 0.55
SMOOTH_FLOOR = 0.85
MIN_QUESTIONS = 20


def _words(s):
    """(word, start, end): by spaces, or by runs of one script where the language writes none (word_spans)."""
    s = s or ""
    if s.strip() and " " not in s.strip():
        return [(s[a:b], a, b) for a, b in word_spans(s)]
    return [(m.group(0), m.start(), m.end()) for m in WORD.finditer(s)]


def _ro(path):
    return sqlite3.connect("file:%s?mode=ro" % path, uri=True)


def _corpus(code, gloss):
    """(connection, the language's column, the gloss's column) of the pair's corpus, or None.  A corpus made for the
    other direction holds the same human translations, sides swapped."""
    import corpus
    for a, b, src_is_code in ((code, gloss, True), (gloss, code, False)):
        try:
            p = corpus.path_for(a, b)
        except Exception:
            continue
        if p and os.path.isfile(p):
            return _ro(p), ("src", "dst") if src_is_code else ("dst", "src")
    return None


def _dictionary(code):
    import lookup
    try:
        p = lookup.path_for(code)
    except Exception:
        return None
    return _ro(p) if p and os.path.isfile(p) else None


def _equivalent(sense):
    """A sense line's first equivalent: 'lion; (figuratively) a brave man' -> 'lion'."""
    s = re.sub(r"\([^)]*\)", " ", sense or "")
    s = re.split(r"[;,:]", s)[0]
    return " ".join(s.split()).strip(" .")


def _keys(sense, stop):
    return {w.lower() for w, _a, _b in _words(re.sub(r"\([^)]*\)", " ", sense or ""))
            if w.lower() not in stop and len(w) > 2}


def _senses(d, word, cache):
    if word in cache:
        return cache[word]
    rows = d.execute("SELECT sense FROM entry WHERE headword = ? UNION SELECT e.sense FROM form f JOIN entry e "
                     "ON e.id = f.entry_id WHERE f.form = ?", (word, word)).fetchall()
    out = []
    for (sense,) in rows:
        for line in (sense or "").split("\n"):
            line = line.strip()
            if line and not any(t in line.lower() for t in ("form of", "spelling of", "plural of", "alternative")):
                if line not in out:
                    out.append(line)
    cache[word] = out
    return out


def pick_items(code, gloss, n, seed=SEED, limit_rows=200000):
    """Questions for pick and order: see the module's text."""
    # the dictionaries' meanings are written in English (English's own is in English too), so a meaning can be found
    # in a translation only when that translation is English: for English itself, or meanings in another language,
    # there are no questions until the lexicon gives them (glosslexicon.earning_items)
    if gloss != "en" or code == "en":
        return []
    got = _corpus(code, gloss)
    d = _dictionary(code)
    if got is None or d is None or gloss not in STOP:
        return []
    c, (side, other) = got
    stop = STOP[gloss]
    rng = random.Random(seed)
    top = c.execute("SELECT MAX(id) FROM pair").fetchone()[0] or 0
    cache, out, seen = {}, [], set()
    firsts = 0
    tries = 0
    while len(out) < n and tries < limit_rows:
        tries += 1
        row = c.execute("SELECT %s, %s FROM pair WHERE id = ?" % (side, other), (rng.randint(1, top),)).fetchone()
        if not row:
            continue
        text, trans = row
        if not 4 <= len(_words(text)) <= 25:
            continue
        there = [w.lower() for w, _a, _b in _words(trans)]
        for w, a, b in _words(text):
            if w in seen:
                continue
            senses = _senses(d, w, cache)
            if len(senses) < 2 or len(senses) > 8:
                continue
            keys = [_keys(s, stop) for s in senses]
            hit = [i for i, ks in enumerate(keys) if any(t[:4] == k[:4] for t in there for k in ks)]
            if len(hit) != 1:
                continue
            eqs = [_equivalent(s) for s in senses]
            if not eqs[hit[0]] or len(set(e.lower() for e in eqs)) < len(eqs) or any(not e for e in eqs):
                continue
            # the answer's own words must not be any other option's: the translation decided between options that
            # differ, not between two ways of writing one
            if any(keys[hit[0]] & keys[j] for j in range(len(keys)) if j != hit[0]):
                continue
            # half the questions have an answer other than the first sense, so that "take the first" is not a pass
            if hit[0] == 0 and firsts >= n // 2:
                continue
            firsts += hit[0] == 0
            seen.add(w)
            out.append({"job": "pick", "sentence": text, "span": [a, b], "word": w, "translation": trans,
                        "options": [{"equivalent": e, "definition": s} for e, s in zip(eqs, senses)],
                        "answer": hit[0]})
            break
    return out


def _damage(words, gloss, rng):
    """One mechanical change to a person's sentence: (kind, words) or None."""
    small = [w for w in sorted(STOP.get(gloss, ())) if len(w) <= 3]
    kinds = ["swap", "drop", "add"]
    rng.shuffle(kinds)
    for kind in kinds:
        if kind == "swap" and len(words) >= 3:
            i = rng.randrange(len(words) - 1)
            if words[i].lower() != words[i + 1].lower():
                w = list(words)
                w[i], w[i + 1] = w[i + 1], w[i]
                return kind, w
        if kind == "drop":
            at = [i for i, w in enumerate(words) if w.lower() in STOP.get(gloss, ())]
            if at:
                i = rng.choice(at)
                return kind, words[:i] + words[i + 1:]
        if kind == "add" and small:
            i = rng.randrange(len(words) + 1)
            return kind, words[:i] + [rng.choice(small)] + words[i:]
    return None


def smooth_items(code, gloss, n, seed=SEED, limit_rows=50000):
    import glossmodelwrite
    got = _corpus(code, gloss)
    if got is None or gloss not in STOP:
        return []
    c, (side, other) = got
    rng = random.Random(seed + 1)
    top = c.execute("SELECT MAX(id) FROM pair").fetchone()[0] or 0
    out, tries = [], 0
    while len(out) < n and tries < limit_rows:
        tries += 1
        row = c.execute("SELECT %s FROM pair WHERE id = ?" % other, (rng.randint(1, top),)).fetchone()
        if not row:
            continue
        sent = row[0].strip()
        words = sent.rstrip(".!?").split()
        if not 3 <= len(words) <= 7 or not all(_words(w) for w in words):
            continue
        hurt = _damage(words, gloss, rng)
        if hurt is None:
            continue
        damaged = " ".join(hurt[1])
        options = glossmodelwrite.smoothings(damaged, gloss)
        original = " ".join(words)
        if original not in options:
            continue
        out.append({"job": "smooth", "sentence": "", "span": None, "phrase": damaged, "damage": hurt[0],
                    "options": [{"equivalent": o, "definition": ""} for o in options],
                    "answer": options.index(original)})
    return out


# ------------------------------------------------------------------ composed phrases (a0.8.7, second turn)
#
# What smoothing is really given is a phrase COMPOSED by Parseh: the learner's words in the order of the language
# read ("creek to his edge descended", "a week my mother before").  The question is made the same way from a corpus
# row: the human translation's words are put in the source sentence's order by the word links of a sentence model,
# and the translation as the person wrote it is the answer.

# a word goes on through its combining marks (Devanagari's vowel signs, Arabic's short vowels: \w does not hold
# them, and "\u0915\u093e\u0932\u093e" was cut into "\u0915", "\u0932")
_MARKS = "\u0300-\u036f\u0483-\u0489\u0591-\u05c7\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0900-\u0903" \
         "\u093a-\u094f\u0951-\u0957\u0962\u0963\u0981-\u0983\u09bc-\u09d7\u0a01-\u0a51\u0a81-\u0acd" \
         "\u0b01-\u0b57\u0bbe-\u0bcd\u0c00-\u0c56\u0c81-\u0cd6\u0d00-\u0d57\u0e31\u0e34-\u0e3a\u0e47-\u0e4e" \
         "\u1ab0-\u1aff\u1dc0-\u1dff\u20d0-\u20ff\ufe20-\ufe2f"
_WORD = re.compile(r"[^\W\d_][\w'\u2019\u200c%s-]*" % _MARKS, re.U)
_RUN = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]+|[\u3040-\u309f]+|[\u30a0-\u30ff\u30fc]+|[^\W\d_]+", re.U)


def word_spans(text, code=None):
    """[start, end] of each word: by spaces where the language writes them, else by runs of one script (kanji,
    hiragana, katakana), the only cut that needs no analyzer.  With `code`, an unspaced sentence the scripts cut
    into fewer than four words (Chinese, one script) is cut by the dictionary's own word list, as the corpus is
    (corpus.words_of), where that dictionary is here."""
    if " " in text.strip():
        return [[m.start(), m.end()] for m in _WORD.finditer(text)]
    runs = [[m.start(), m.end()] for m in _RUN.finditer(text)]
    if code is None or len(runs) >= 4:
        return runs
    return _dictionary_spans(code, text) or runs


def _dictionary_spans(code, text):
    try:
        import languages
        import lookup
        L = languages.get_or_default(code)
        if getattr(L, "spaced", True) or not lookup.available(code):
            return None
        words = lookup._segment(lookup._conn(code), text, L)
    except Exception:                   # noqa: BLE001  no cut: the scripts' cut stays
        return None
    out, at = [], 0
    for w in words or ():
        w = str(w or "")
        if not w or not any(ch.isalnum() for ch in w):
            continue
        i = text.find(w, at)
        if i < 0:
            continue
        out.append([i, i + len(w)])
        at = i + len(w)
    return out


def compose(n_words, links):
    """The order of a translation's `n_words` words in the source's order: [index].  `links` [(source, word, s)].
    A word linked to nothing goes with the next linked word (an article or a preposition before its noun), and at
    the end with the one before it."""
    where = {}
    for i, j, _s in links:
        where.setdefault(int(j), []).append(int(i))
    keys = [sum(where[j]) / len(where[j]) if j in where else None for j in range(n_words)]
    if all(k is None for k in keys):
        return list(range(n_words))
    nxt = None
    for j in range(n_words - 1, -1, -1):
        if keys[j] is None:
            keys[j] = nxt
        else:
            nxt = keys[j]
    prev = None
    for j in range(n_words):
        if keys[j] is None:
            keys[j] = prev
        prev = keys[j]
    return sorted(range(n_words), key=lambda j: (keys[j], j))


def composed_items(code, gloss, n, scorer, seed=SEED, limit_rows=4000, shortest=3, longest=8):
    """Smoothing questions from composed phrases: [{"job": "smooth", "phrase", "answer_text", "damage": "composed",
    "sentence"}].  `scorer` is an open sentence model (glossmodel.sentence); without one there are none."""
    got = _corpus(code, gloss)
    if got is None or scorer is None:
        return []
    c, (side, other) = got
    rng = random.Random(seed + 2)
    top = c.execute("SELECT MAX(id) FROM pair").fetchone()[0] or 0
    rows, tries, seen = [], 0, set()
    while len(rows) < n * 4 and tries < limit_rows:
        tries += 1
        row = c.execute("SELECT %s, %s FROM pair WHERE id = ?" % (side, other), (rng.randint(1, top),)).fetchone()
        if not row or not row[0] or not row[1] or row[1] in seen:
            continue
        src, tr = row[0].strip(), row[1].strip()
        a_sp, b_sp = word_spans(src, code), word_spans(tr, gloss)     # each side as its language cuts it
        if not shortest <= len(b_sp) <= longest or not 2 <= len(a_sp) <= 3 * longest:
            continue
        seen.add(row[1])
        rows.append((src, tr, a_sp, b_sp))
    out = []
    for k in range(0, len(rows), 32):
        part = rows[k:k + 32]
        links = scorer.links([{"a": s, "b": t, "a_spans": [[x] for x in a], "b_spans": [[x] for x in b]}
                              for s, t, a, b in part])
        for (src, tr, a_sp, b_sp), ln in zip(part, links):
            words = [tr[x:y] for x, y in b_sp]
            order = compose(len(words), ln)
            if order == list(range(len(words))):
                continue
            out.append({"job": "smooth", "sentence": src, "span": None, "damage": "composed",
                        "phrase": " ".join(words[j] for j in order), "answer_text": " ".join(words)})
            if len(out) >= n:
                return out
    return out


def _equivalents(code, gloss, word, cache):
    """A source word's equivalents in the learner's language, one a sense: from the lexicon where a Words pack is here,
    else into English from the dictionary (its meanings are English), else from the compiled lexicon without a pack
    (English as the text: senses("en", "fa", "door") holds Persian meanings; eval-c, en-AS-THE-TEXT.md J).  -> [text]"""
    if (code, word) in cache:
        return cache[code, word]
    out = []
    try:
        import glosslexicon
        if glosslexicon._pack_path(code, gloss):
            out = [x["equivalents"][0]["text"] for x in glosslexicon.senses(code, gloss, word) if x["equivalents"]]
    except Exception:
        out = []
    if not out and gloss == "en":
        d = cache.get("_dict")
        if d is None:
            d = cache["_dict"] = _dictionary(code) or False
        if d:
            out = [_equivalent(x) for x in _senses(d, word, cache.setdefault("_senses", {}))]
    if not out and gloss != "en":
        try:
            import glosslexicon
            out = [x["equivalents"][0]["text"] for x in glosslexicon.senses(code, gloss, word) or ()
                   if x.get("equivalents")]
        except Exception:               # noqa: BLE001  no lexicon here: nothing to ask
            out = []
    out = [e for e in dict.fromkeys(e.strip() for e in out) if e and 1 <= len(e.split()) <= 2]
    cache[code, word] = out
    return out


def wrong_word_items(code, gloss, n, scorer, seed=SEED, limit_rows=4000, shortest=3, longest=8):
    """Smoothing questions whose phrase has ONE WRONG WORD, as a real gloss often has: a composed phrase
    (composed_items) where a word is put in place of another sense of the source word it is linked to.  No order of
    it is right, so the answer is to keep it as it is (or say nothing): a smoothing that makes it read better makes a
    wrong phrase look right.  -> [{"job": "smooth", "phrase", "keep": True, "damage": "wrong word", "sentence"}]"""
    got = _corpus(code, gloss)
    if got is None or scorer is None:
        return []
    c, (side, other) = got
    rng = random.Random(seed + 3)
    top = c.execute("SELECT MAX(id) FROM pair").fetchone()[0] or 0
    out, tries, seen, cache = [], 0, set(), {}
    while len(out) < n and tries < limit_rows:
        tries += 1
        rows = []
        while len(rows) < 32 and tries < limit_rows:
            tries += 1
            row = c.execute("SELECT %s, %s FROM pair WHERE id = ?" % (side, other), (rng.randint(1, top),)).fetchone()
            if not row or not row[0] or not row[1] or row[1] in seen:
                continue
            src, tr = row[0].strip(), row[1].strip()
            a_sp, b_sp = word_spans(src, code), word_spans(tr, gloss)     # each side as its language cuts it
            if shortest <= len(b_sp) <= longest and 2 <= len(a_sp) <= 3 * longest:
                seen.add(row[1])
                rows.append((src, tr, a_sp, b_sp))
        if not rows:
            break
        links = scorer.links([{"a": s, "b": t, "a_spans": [[x] for x in a], "b_spans": [[x] for x in b]}
                              for s, t, a, b in rows])
        for (src, tr, a_sp, b_sp), ln in zip(rows, links):
            words = [tr[x:y] for x, y in b_sp]
            folded = {w.casefold() for w in words}
            order = compose(len(words), ln)
            swap = None
            for i, j, _s in sorted(ln, key=lambda x: -x[2]):
                w = words[int(j)]
                eqs = _equivalents(code, gloss, src[a_sp[int(i)][0]:a_sp[int(i)][1]], cache)
                if len(eqs) < 2 or not any(e.casefold() == w.casefold() for e in eqs):
                    continue
                wrong = [e for e in eqs if e.casefold() != w.casefold() and not set(e.casefold().split()) & folded]
                if wrong:
                    swap = (int(j), rng.choice(wrong))
                    break
            if swap is None:
                continue
            put = list(words)
            put[swap[0]] = swap[1]
            out.append({"job": "smooth", "sentence": src, "span": None, "damage": "wrong word", "keep": True,
                        "phrase": " ".join(put[k] for k in order), "right_text": " ".join(words),
                        "wrong": [words[swap[0]], swap[1]]})
            if len(out) >= n:
                return out
    return out


# ------------------------------------------------------------------ writing a chunk's gloss (a0.8.7, L5)
#
# A question of writing is a CHUNK of a corpus sentence (WRITE_SPAN source words in a row), each word with its
# meanings, and the person's own translation of it: the translation's words the sentence model links to the chunk's
# words, in the translation's order (`reference`).  The written gloss is judged against it by the same sentence
# model, beside the gloss composed in the source's order from each word's first meaning: nearer, further, or alike.
# The person's translation is never shown to the model; with a translator on the computer, the translator's is (the
# case of a chunk the translation did not answer), else none ("write_alone").

WRITE_SPAN = (2, 3)
WRITE_NEAR = 0.03           # a cosine nearer than the composed gloss's by this, or further: else alike
WRITE_KEPT = 0.30           # at least this share of written glosses kept by the check
WRITE_WIN = 2.0             # nearer at least this many times as often as further
WRITE_GAIN = 0.15           # and nearer than further by this share of those kept, at least


def _translation_links(scorer, src, a_sp, idx, translation, gloss):
    """{"here": [the spans of the translation's words the sentence model links to the chunk's words], "elsewhere":
    [those it links to other words of the sentence only]}, or None where it links nothing (glossmodel
    WRITE_NEIGHBOUR)."""
    t_sp = word_spans(translation, gloss)
    try:
        ln = scorer.links([{"a": src, "b": translation, "a_spans": [[x] for x in a_sp],
                            "b_spans": [[x] for x in t_sp]}])[0]
    except Exception:                   # noqa: BLE001  no links: the check as before
        return None
    here = {int(j) for i, j, _s in ln if int(i) in idx}
    there = {int(j) for i, j, _s in ln if int(i) not in idx} - here
    if not here and not there:
        return None
    return {"here": [t_sp[j] for j in sorted(here) if j < len(t_sp)],
            "elsewhere": [t_sp[j] for j in sorted(there) if j < len(t_sp)]}


def _clean(eq):
    """A meaning as a gloss writes it: the parentheses and the dictionary's stops off ("what?" -> "what")."""
    t = re.sub(r"\s*[\(\[][^()\[\]]*[\)\]]", "", eq or "").strip()
    return t.strip(" ?!.;:,")


def write_items(code, gloss, n, scorer, translator=None, seed=SEED, limit_rows=4000, longest=14):
    """[{"job": "write", "sentence", "chunk", "units", "reference", "composed", "translation"}], `translator` a
    callable sentence -> its translation, or None."""
    got = _corpus(code, gloss)
    if got is None or scorer is None:
        return []
    c, (side, other) = got
    rng = random.Random(seed + 4)
    top = c.execute("SELECT MAX(id) FROM pair").fetchone()[0] or 0
    out, tries, seen, cache = [], 0, set(), {}
    while len(out) < n and tries < limit_rows:
        rows = []
        while len(rows) < 32 and tries < limit_rows:
            tries += 1
            row = c.execute("SELECT %s, %s FROM pair WHERE id = ?" % (side, other), (rng.randint(1, top),)).fetchone()
            if not row or not row[0] or not row[1] or row[0] in seen:
                continue
            src, tr = row[0].strip(), row[1].strip()
            a_sp, b_sp = word_spans(src, code), word_spans(tr, gloss)     # each side as its language cuts it
            if 4 <= len(a_sp) <= longest and 3 <= len(b_sp) <= longest + 4:
                seen.add(row[0])
                rows.append((src, tr, a_sp, b_sp))
        if not rows:
            break
        links = scorer.links([{"a": s, "b": t, "a_spans": [[x] for x in a], "b_spans": [[x] for x in b]}
                              for s, t, a, b in rows])
        for (src, tr, a_sp, b_sp), ln in zip(rows, links):
            size = rng.randint(*WRITE_SPAN)
            if len(a_sp) < size + 1:
                continue
            at = rng.randint(0, len(a_sp) - size)
            idx = list(range(at, at + size))
            units = []
            for i in idx:
                word = src[a_sp[i][0]:a_sp[i][1]]
                eqs = [e for e in dict.fromkeys(_clean(e) for e in _equivalents(code, gloss, word, cache)) if e]
                if not eqs:
                    break
                units.append({"text": word, "lemma": word, "meanings": eqs[:3]})
            if len(units) < size:
                continue
            ref = sorted({int(j) for i, j, _s in ln if int(i) in idx})
            if len(ref) < max(2, size - 1):
                continue                # a reference of one word judges nothing
            reference = " ".join(tr[b_sp[j][0]:b_sp[j][1]] for j in ref)
            composed = " ".join(u["meanings"][0] for u in units)
            if reference.casefold() == composed.casefold():
                continue                # nothing a writing could add
            chunk = src[a_sp[idx[0]][0]:a_sp[idx[-1]][1]]
            translation = None
            if translator is not None:
                try:
                    translation = translator(src) or None
                except Exception:
                    translation = None
                if not translation:
                    continue
            q = {"job": "write", "sentence": src, "chunk": chunk, "units": units, "reference": reference,
                 "composed": composed, "translation": translation}
            if translation:
                q["links"] = _translation_links(scorer, src, a_sp, idx, translation, gloss)
            out.append(q)
            if len(out) >= n:
                return out
    return out


DIVIDE_CUT = (1, 3)         # a question's chunks: runs of 1-3 words of the source
# Calibrated 2026-12-23 on 30 questions a pair (fa-en, fa-it, tr-en, it-en): large 49/27, 47/27, 62/19, 75/18 %
# right/wrong, small 44/13, 25/31, 52/17, 74/10 %; the readers and the spans found large's it-en and tr-en fair and
# Persian poor at every size.
DIVIDE_RIGHT = 0.60         # divide is earned where it gives this share of the known words to their own chunk
DIVIDE_WRONG = 0.20         # and at most this share to another chunk


def divide_items(code, gloss, n, scorer, seed=SEED, limit_rows=4000, longest=14):
    """[{"job": "divide", "sentence", "translation", "chunks", "meanings", "anchors": {translation word: chunk}}]:
    a person's sentence cut into chunks of 1-3 words, its translation the person's own, and the division known
    where two witnesses agree: a word of the translation the sentence model links to a chunk's word AND that word's
    dictionary meanings name.  Divide is judged on those words only."""
    import glossmodelwrite
    got = _corpus(code, gloss)
    if got is None or scorer is None:
        return []
    c, (side, other) = got
    rng = random.Random(seed + 5)
    top = c.execute("SELECT MAX(id) FROM pair").fetchone()[0] or 0
    out, tries, seen, cache = [], 0, set(), {}
    while len(out) < n and tries < limit_rows:
        rows = []
        while len(rows) < 32 and tries < limit_rows:
            tries += 1
            row = c.execute("SELECT %s, %s FROM pair WHERE id = ?" % (side, other), (rng.randint(1, top),)).fetchone()
            if not row or not row[0] or not row[1] or row[0] in seen:
                continue
            src, tr = row[0].strip(), row[1].strip()
            a_sp, b_sp = word_spans(src, code), word_spans(tr, gloss)     # each side as its language cuts it
            if 5 <= len(a_sp) <= longest and 4 <= len(b_sp) <= longest + 4:
                seen.add(row[0])
                rows.append((src, tr, a_sp, b_sp))
        if not rows:
            break
        links = scorer.links([{"a": s, "b": t, "a_spans": [[x] for x in a], "b_spans": [[x] for x in b]}
                              for s, t, a, b in rows])
        for (src, tr, a_sp, b_sp), ln in zip(rows, links):
            cuts, at = [], 0
            while at < len(a_sp):
                size = min(rng.randint(*DIVIDE_CUT), len(a_sp) - at)
                cuts.append(list(range(at, at + size)))
                at += size
            if len(cuts) < 3:
                continue
            chunk_of = {i: k for k, idx in enumerate(cuts) for i in idx}
            eqs = {}
            for i in range(len(a_sp)):
                word = src[a_sp[i][0]:a_sp[i][1]]
                eqs[i] = [e for e in dict.fromkeys(_clean(e) for e in _equivalents(code, gloss, word, cache)) if e][:4]
            # the translation's words as glossmodelwrite counts them (the index divide answers in)
            t_sp = glossmodelwrite.translation_words(tr)
            to_t = {}
            for j, (a, b) in enumerate(b_sp):
                k = next((x for x, (p, q) in enumerate(t_sp) if p <= a < q), None)
                if k is not None:
                    to_t[j] = k
            anchors, clash = {}, set()
            for i, j, _s in ln:
                i, j = int(i), int(j)
                if j not in to_t or i not in chunk_of:
                    continue
                k = to_t[j]
                if not glossmodelwrite._close(tr[t_sp[k][0]:t_sp[k][1]], eqs[i]):
                    continue
                if k in anchors and anchors[k] != chunk_of[i]:
                    clash.add(k)
                anchors[k] = chunk_of[i]
            anchors = {k: v for k, v in anchors.items() if k not in clash}
            if len(anchors) < 2:
                continue
            out.append({"job": "divide", "sentence": src, "translation": tr,
                        "chunks": [src[a_sp[idx[0]][0]:a_sp[idx[-1]][1]] for idx in cuts],
                        "meanings": [[e for i in idx for e in eqs[i]][:6] for idx in cuts], "anchors": anchors})
            if len(out) >= n:
                return out
    return out


def divide_score(item, division):
    """(right, wrong, anchors) of one answer: an anchor word given to its chunk, given to another, or to none."""
    anchors = item["anchors"]
    if not division:
        return 0, 0, len(anchors)
    of = {i: k for k, p in enumerate(division["pieces"]) for i in p}
    right = sum(1 for w, k in anchors.items() if of.get(int(w)) == k)
    wrong = sum(1 for w, k in anchors.items() if int(w) in of and of[int(w)] != k)
    return right, wrong, len(anchors)


def items(code, gloss, job, n):
    """The questions of one job for one language: the lexicon's where it has them, else this module's."""
    try:
        import glosslexicon
        got = [q for q in glosslexicon.earning_items(code, gloss, n) if q.get("job") == job]
        if got:
            return got[:n]
    except Exception:
        pass
    if job in ("pick", "order"):
        return pick_items(code, gloss, n)
    if job == "smooth":
        return smooth_items(code, gloss, n)
    return []


def on_the_line(job, results):
    """True where one question's worth of answers (the known words of an average question) would flip the verdict
    of `passed`: such a pair flipped between two installs at 20 questions, so the earning asks it 20 more and
    judges on all of them (divide only, 2026-12-23)."""
    if job != "divide" or len(results) < MIN_QUESTIONS:
        return False
    right = sum(r["right"] for r in results)
    wrong = sum(r["wrong"] for r in results)
    known = sum(r["anchors"] for r in results) or 1
    one = float(known) / len(results)
    return abs(right - DIVIDE_RIGHT * known) <= one or abs(wrong - DIVIDE_WRONG * known) <= one


def passed(job, results):
    """(earned, why) from [(answer, the model's answer, ...)] of one language.  `results` rows are dicts with
    "answer", "got" and for order "ranks" (the model's order of the options)."""
    n = len(results)
    if n < MIN_QUESTIONS:
        return False, "%d questions: too few to tell" % n
    if job == "divide":
        right = sum(r["right"] for r in results)
        wrong = sum(r["wrong"] for r in results)
        known = sum(r["anchors"] for r in results) or 1
        ok = right >= DIVIDE_RIGHT * known and wrong <= DIVIDE_WRONG * known
        return ok, ("of %d words whose part is known, %d given to their part (%.0f %%), %d to another (%.0f %%)"
                    % (known, right, 100.0 * right / known, wrong, 100.0 * wrong / known))
    if job == "write":
        kept = [r for r in results if r.get("kept")]
        win = sum(1 for r in kept if r.get("win", 0) > 0)
        lose = sum(1 for r in kept if r.get("win", 0) < 0)
        ok = (len(kept) >= WRITE_KEPT * n and win >= WRITE_WIN * lose and win - lose >= WRITE_GAIN * len(kept)
              and win > 0)
        return ok, ("%d of %d written glosses kept by the check (%.0f %%); of those, nearer the people's translation "
                    "than the composed gloss %d times, further %d, alike %d"
                    % (len(kept), n, 100.0 * len(kept) / n, win, lose, len(kept) - win - lose))
    right = sum(1 for r in results if r["got"] == r["answer"])
    acc = right / n
    if job == "pick":
        first = sum(1 for r in results if r["answer"] == 0) / n
        ok = acc >= PICK_FLOOR and acc >= first + PICK_MARGIN
        return ok, "%d of %d right (%.0f %%); taking the first sense: %.0f %%" % (right, n, 100 * acc, 100 * first)
    if job == "order":
        # the mean of 1/(the answer's place): the model's order against the dictionary's own
        mine = sum(1.0 / (r["ranks"].index(r["answer"]) + 1) for r in results) / n
        theirs = sum(1.0 / (r["answer"] + 1) for r in results) / n
        ok = mine >= theirs + PICK_MARGIN
        return ok, "the answer's place: %.2f in the model's order, %.2f in the dictionary's" % (mine, theirs)
    if job == "smooth":
        ok = acc >= SMOOTH_FLOOR
        return ok, "%d of %d people's sentences chosen back (%.0f %%)" % (right, n, 100 * acc)
    if job == "keep":
        ok = acc >= SMOOTH_FLOOR
        return ok, "%d of %d phrases with a wrong word left as they were (%.0f %%)" % (right, n, 100 * acc)
    return False, "no such job"
