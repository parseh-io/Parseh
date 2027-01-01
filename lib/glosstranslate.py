#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TRANSLATOR AND THE SENTENCE MODEL AS WITNESSES of the chooser (docs/glossing.md sections E and G).

    glosstranslate.translator(code, gloss)              # the provider id that translates here on the computer, or None
    glosstranslate.others(code, gloss)                  # [ids]: the other translators here, a second witness
    glosstranslate.translate(code, gloss, sentences)    # [str]: each sentence translated once, kept beside the lexicon
    glosstranslate.words(text)                          # [[start, end]]: the translation's words
    glosstranslate.links(code, gloss, pairs)            # the sentence model's word links, or None where there is none

A TRANSLATION IS A WITNESS, NEVER A GLOSS.  The chooser reads it to vote among the lexicon's candidates and to take
the part of it that answers a chunk only where that part's content words agree with what the lexicon holds for the
chunk's units; a bare machine translation is never written.

Only a translator that runs on this computer is asked (`runs: "server"`, lib/translators.py): one that runs in the
page cannot answer a book being glossed here.  The translations are kept in `lexicon/<key>-<gloss>.mt.db`, keyed by
the sentence and the provider, so a sentence is translated once whatever level, run or region asks again.

The sentence model is asked through `glossmodel.sentence(code)` when the models lane's module is there (a light model
or LaBSE behind one shape), else LaBSE through lib/sentmodel.py as it is.  Either answers `.links(items, layer)`.
"""
import functools
import os
import re
import sqlite3
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages                                                # noqa: E402

BATCH = 32                      # sentences per ask of the translator
LABSE_LAYER = 4                 # lib/wordmodel.MODEL_LAYER: the layer whose vectors align words (measured there)
_LOCK = threading.Lock()
_CONNS = {}
_LABSE = {}                     # LaBSE itself, open once per process, for similar() (whatever links() uses)
_MODEL = {}                     # the open sentence model per language and process: {code: model}
_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)


def server_providers(code, gloss):
    """THE TRANSLATORS THAT COUNT for code -> gloss (one source: translator(), others(), glossing.line_for and
    glossquality.needs read it): the server-run providers that translate the pair, in translators' order, each
    {"id", "have"} (installed on this computer).  A page-run one (the translator inside the browser) is never asked by the engine."""
    out = []
    try:
        import translators
        a = languages.get_or_default(code).code.split(".")[0]
        for p in translators._ordered(a, gloss):
            if p.PROVIDER.get("runs", "page") != "server" or not translators._safe(p.can, a, gloss):
                continue
            out.append({"id": p.PROVIDER["id"], "have": bool(translators._safe(p.available, a, gloss))})
    except Exception:                   # noqa: BLE001  no translator is not a fault
        return []
    return out


def asked_for(code, gloss):
    """WHICH TRANSLATORS THE PAIR'S GLOSSING ASKS FOR (Settings' rows and "Get everything"; lib/glosspairs.json) ->
    {"want": how many its line was measured with (0: none asked for), "ids": those, the installed ones first, "reads":
    every installed one that runs on this computer: all of them read}."""
    import glossing
    provs = server_providers(code, gloss)
    here = [p["id"] for p in provs if p["have"]]
    want = min(glossing.translators_wanted(code, gloss), len(provs))
    return {"want": want, "ids": (here + [p["id"] for p in provs if not p["have"]])[:max(want, 0)], "reads": here}


def translator(code, gloss):
    """The id of a translator that translates code -> gloss on this computer, or None."""
    return next((p["id"] for p in server_providers(code, gloss) if p["have"]), None)


def others(code, gloss, besides=None):
    """The ids of the OTHER translators that translate code -> gloss on this computer, after `besides` (the one
    asked first): the second witnesses a chunk may take its span from (docs/glossing.md "A second translation")."""
    here = [p["id"] for p in server_providers(code, gloss) if p["have"]]
    first = besides or (here[0] if here else None)
    return [p for p in here if p != first]


def path_for(code, gloss):
    import glosslexicon
    return glosslexicon.path_for(code, gloss)[:-3] + ".mt.db"


def _conn(code, gloss):
    path = path_for(code, gloss)
    with _LOCK:
        c = _CONNS.get(path)
        if c is not None and os.path.isfile(path):
            return c
        os.makedirs(os.path.dirname(path), exist_ok=True)
        c = sqlite3.connect(path, check_same_thread=False)
        c.execute("PRAGMA synchronous = OFF")
        c.execute("CREATE TABLE IF NOT EXISTS mt (src TEXT NOT NULL, provider TEXT NOT NULL, dst TEXT NOT NULL, "
                  "PRIMARY KEY (src, provider))")
        c.execute("CREATE TABLE IF NOT EXISTS link (src TEXT NOT NULL, dst TEXT NOT NULL, model TEXT NOT NULL, "
                  "spans TEXT NOT NULL, links TEXT NOT NULL, PRIMARY KEY (src, dst, model, spans))")
        c.execute("CREATE TABLE IF NOT EXISTS sim (src TEXT NOT NULL, dst TEXT NOT NULL, model TEXT NOT NULL, "
                  "score REAL NOT NULL, PRIMARY KEY (src, dst, model))")
        _CONNS[path] = c
        return c


def close_all():
    with _LOCK:
        for c in _CONNS.values():
            try:
                c.close()
            except sqlite3.Error:
                pass
        _CONNS.clear()
        lb = _LABSE.pop("m", None)
        if lb is not None:
            try:
                lb.close()
            except Exception:           # noqa: BLE001
                pass
        m = _MODEL.pop("m", None)
        if m is not None:
            try:
                m.close()
            except Exception:           # noqa: BLE001
                pass


def translate(code, gloss, sentences, provider=None, say=None, cancel=None):
    """Each sentence's translation into the learner's language, '' where there is no translator or it failed.
    Asked once per sentence and provider and kept after; a failed or empty answer is never kept (asked again)."""
    provider = provider or translator(code, gloss)
    if not provider:
        return ["" for _ in sentences]
    c = _conn(code, gloss)
    have = {}
    uniq = [s for s in dict.fromkeys(s for s in sentences if s and s.strip())]
    for k in range(0, len(uniq), 500):
        part = uniq[k:k + 500]
        for src, dst in c.execute("SELECT src, dst FROM mt WHERE provider = ? AND src IN (%s)" % ",".join(
                "?" * len(part)), [provider] + part):
            if dst:
                have[src] = dst         # an empty row (a failure an older Parseh kept) is asked again
    todo = [s for s in uniq if s not in have]
    if todo:
        import translators
        a = languages.get_or_default(code).code.split(".")[0]
        for k in range(0, len(todo), BATCH):
            if cancel is not None and cancel():
                break
            part = todo[k:k + BATCH]
            try:
                got = translators.translate(provider, a, gloss, part)
            except Exception:           # noqa: BLE001  a translator that fails is a witness that says nothing
                got = [""] * len(part)
            rows = [(s, provider, d or "") for s, d in zip(part, got)]
            with _LOCK:
                c.executemany("INSERT OR REPLACE INTO mt (src, provider, dst) VALUES (?, ?, ?)",
                              [r for r in rows if r[2]])
                c.commit()
            have.update({s: d for s, _p, d in rows if d})
            if say is not None:
                say(min(k + BATCH, len(todo)), len(todo))
    return [have.get(s, "") for s in sentences]


def words(text):
    """The translation's words as spans: [[start, end]], in order, never crossing.

    A word is a run of letters and digits with the combining marks that follow them (a Devanagari vowel sign or
    virama, an Arabic short vowel: बूढ़े and لُغَت are one word each), a half space or a joiner inside it (Persian
    خانه‌اش), and at most one apostrophe (don't, O'Brien's).  A translation written in Latin, Greek or Cyrillic
    letters without combining marks gets exactly the words it got before a0.8.7 (`_WORD`).

    A script written without spaces is cut into words by Parseh's own cutter (lib/words.py: SudachiPy for a
    translation with kana in it, Japanese; spacy-pkuseg for Han letters alone, Chinese); where that cutter is not
    installed, Japanese by its runs of kanji, hiragana and katakana, and Chinese letter by letter.  Latin letters or
    digits among them are words of their own (去了London: 去了, London)."""
    return [list(s) for s in _words(text or "")]


# the letters written without spaces: CJK ideographs (with 々〆〇 and the compatibility block), kana and the halfwidth
# katakana; kana alone says Japanese
_UNSPACED = "\u3005-\u3007\u3040-\u30ff\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f" \
            "\U00020000-\U0003134f"
_KANA = re.compile("[\u3040-\u30ff\u31f0-\u31ff\uff66-\uff9f]")
_UNSPACED_RE = re.compile("[%s]" % _UNSPACED)
_SPACED = None                  # compiled on first use: the class of every combining mark takes a pass over Unicode


def _spaced():
    """The word of a spaced script, marks and joiners inside it."""
    global _SPACED
    if _SPACED is None:
        import unicodedata
        marks, run = [], None
        for c in range(0x110000):
            m = unicodedata.category(chr(c)) in ("Mn", "Mc", "Me")
            if m and run is None:
                run = c
            elif not m and run is not None:
                marks.append((run, c - 1))
                run = None
        M = "".join(re.escape(chr(a)) if a == b else "%s-%s" % (re.escape(chr(a)), re.escape(chr(b)))
                    for a, b in marks)
        letter = "[^\\W_%s](?:[%s])*" % (_UNSPACED, M)
        base = "(?:%s)+(?:[\u200c\u200d](?:%s)+)*" % (letter, letter)
        _SPACED = re.compile("%s(?:['\u2019]%s)?" % (base, base), re.UNICODE)
    return _SPACED


def _cut_unspaced(text, a, b, japanese):
    """Spans of the letters without spaces in text[a:b], when the cutter is not installed."""
    out, i = [], a
    while i < b:
        if not _UNSPACED_RE.match(text[i]):
            i += 1
            continue
        if not japanese:
            out.append((i, i + 1))
            i += 1
            continue
        kind = _script(text[i])
        j = i + 1
        while j < b and _UNSPACED_RE.match(text[j]) and _script(text[j]) == kind:
            j += 1
        out.append((i, j))
        i = j
    return out


def _script(c):
    o = ord(c)
    if 0x3040 <= o <= 0x309f:
        return "hiragana"
    if 0x30a0 <= o <= 0x30ff or 0x31f0 <= o <= 0x31ff or 0xff66 <= o <= 0xff9f:
        return "katakana"
    return "han"


def _between(text, a, b, japanese):
    """Spans in text[a:b] of a stretch the cutter did not cut: spaced words by the pattern, unspaced letters alone."""
    out = []
    for m in _spaced().finditer(text, a, b):
        out.append((m.start(), m.end()))
    for s in _cut_unspaced(text, a, b, japanese):
        out.append(s)
    return sorted(out)


@functools.lru_cache(maxsize=8192)
def _words(text):
    if not _UNSPACED_RE.search(text):
        return tuple((m.start(), m.end()) for m in _spaced().finditer(text))
    japanese = bool(_KANA.search(text))
    pairs = []
    try:
        import words as cutter                                  # lib/words.py: Parseh's own cut of ja and zh
        code = "ja" if japanese else "zh"
        if cutter.available(code):
            pairs = cutter.propose(text, code)
    except Exception:                                           # noqa: BLE001 -- a cutter's failure is no cut
        pairs = []
    out, at = [], 0
    for surface, _reading in pairs or ():
        k = text.find(surface, at)
        if k < 0:                                               # not laid over the text: the cut is not used
            out, at = [], 0
            break
        if k > at:
            out += _between(text, at, k, japanese)
        e = k + len(surface)
        if _UNSPACED_RE.search(surface):
            word = [i for i in range(k, e) if _UNSPACED_RE.match(text[i]) or _spaced().match(text[i])]
            if word:
                out.append((word[0], word[-1] + 1))
        else:
            out += _between(text, k, e, japanese)
        at = e
    else:
        if pairs:
            out += _between(text, at, len(text), japanese)
            return tuple(out)
    return tuple(_between(text, 0, len(text), japanese))


def model_name(code, gloss):
    """Which sentence model would link this pair here, or ''."""
    try:
        import glossmodel                                       # the models lane's door, when merged
        got = (glossmodel.installed(code) or {}).get("sentence")
        if got:
            return str(got.get("name") or "model")
    except ImportError:
        pass
    except Exception:                   # noqa: BLE001
        return ""
    try:
        import sentmodel
        if sentmodel.status().get("installed") and sentmodel.knows(code) and sentmodel.knows(gloss):
            return "LaBSE"
    except Exception:                   # noqa: BLE001
        return ""
    return ""


def _open_model(code):
    """The sentence model for `code`'s links, kept by language: glossmodel.sentence answers the light model where it
    knows the language and LaBSE where it does not, so one kept for the first language must not answer for every one."""
    m = _MODEL.get(code)
    if m is not None:
        return m
    try:
        import glossmodel
        m = glossmodel.sentence(code)
    except ImportError:
        import sentmodel
        m = sentmodel.open()
    _MODEL[code] = m
    return m


def links(code, gloss, pairs):
    """The sentence model's links of each pair: pairs [{"a": sentence, "b": translation, "a_spans": [[[s, e], ...],
    ...] one group per unit, "b_spans": the same per translation word}] -> [[(unit index, word index, score)]], or None
    where no sentence model is here.  Kept by sentence, translation and spans."""
    name = model_name(code, gloss)
    if not name:
        return None
    import json
    c = _conn(code, gloss)
    out, todo = [None] * len(pairs), []
    for k, p in enumerate(pairs):
        key = json.dumps([p["a_spans"], p["b_spans"]])
        row = c.execute("SELECT links FROM link WHERE src = ? AND dst = ? AND model = ? AND spans = ?",
                        (p["a"], p["b"], name, key)).fetchone()
        if row:
            out[k] = [tuple(x) for x in json.loads(row[0])]
        elif p["a_spans"] and p["b_spans"]:
            todo.append((k, key))
        else:
            out[k] = []
    if todo:
        try:
            m = _open_model(code)
            got = m.links([pairs[k] for k, _key in todo], LABSE_LAYER)
        except Exception:               # noqa: BLE001  the model is a help, never a fault
            got = None
        if got is None:
            for k, _key in todo:
                out[k] = []
        else:
            rows = []
            for (k, key), one in zip(todo, got):
                out[k] = [(int(i), int(j), float(s)) for i, j, s in one]
                rows.append((pairs[k]["a"], pairs[k]["b"], name, key, json.dumps(out[k])))
            with _LOCK:
                c.executemany("INSERT OR REPLACE INTO link (src, dst, model, spans, links) VALUES (?, ?, ?, ?, ?)",
                              rows)
                c.commit()
    return out


def similar_ready(code, gloss):
    """Whether similar() can answer for the pair here: LaBSE installed, and knowing both languages."""
    try:
        import sentmodel
        return bool(sentmodel.status().get("installed") and sentmodel.knows(code) and sentmodel.knows(gloss))
    except Exception:                   # noqa: BLE001
        return False


def similar(code, gloss, pairs):
    """LaBSE's similarity of each pair [text in code, text in gloss] as wholes -> [float], or None where LaBSE is not
    installed here or does not know one of the languages (glossing.SIMILAR_CHOICE was measured with LaBSE, not the
    light model).  Kept by the two texts, so a second run asks nothing."""
    if not similar_ready(code, gloss):
        return None
    import sentmodel
    c = _conn(code, gloss)
    out, todo = [None] * len(pairs), []
    for k, (a, b) in enumerate(pairs):
        row = c.execute("SELECT score FROM sim WHERE src = ? AND dst = ? AND model = 'LaBSE'", (a, b)).fetchone()
        if row:
            out[k] = float(row[0])
        else:
            todo.append(k)
    if todo:
        try:
            m = _LABSE.get("m")
            if m is None:
                m = _LABSE["m"] = sentmodel.open()
            got = m.score([[pairs[k][0], pairs[k][1]] for k in todo])
        except Exception:               # noqa: BLE001  the model is a help, never a fault
            return None
        rows = []
        for k, v in zip(todo, got):
            out[k] = float(v)
            rows.append((pairs[k][0], pairs[k][1], "LaBSE", out[k]))
        with _LOCK:
            c.executemany("INSERT OR REPLACE INTO sim (src, dst, model, score) VALUES (?, ?, ?, ?)", rows)
            c.commit()
    return out
