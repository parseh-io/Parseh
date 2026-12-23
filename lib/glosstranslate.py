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
_MODEL = {}                     # one open sentence model per process: {"m": model, "code": ...}
_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)


def translator(code, gloss):
    """The id of a translator that translates code -> gloss on this computer, or None."""
    try:
        import translators
        L = languages.get_or_default(code)
        a = L.code.split(".")[0]
        for p in translators._ordered(a, gloss):
            if p.PROVIDER.get("runs", "page") != "server":
                continue
            if translators._safe(p.can, a, gloss) and translators._safe(p.available, a, gloss):
                return p.PROVIDER["id"]
    except Exception:                   # noqa: BLE001  no translator is not a fault
        return None
    return None


def others(code, gloss, besides=None):
    """The ids of the OTHER translators that translate code -> gloss on this computer, after `besides` (the one
    asked first): the second witnesses a chunk may take its span from (docs/glossing.md "A second translation")."""
    out = []
    try:
        import translators
        a = languages.get_or_default(code).code.split(".")[0]
        first = besides or translator(code, gloss)
        for p in translators._ordered(a, gloss):
            pid = p.PROVIDER["id"]
            if pid == first or p.PROVIDER.get("runs", "page") != "server":
                continue
            if translators._safe(p.can, a, gloss) and translators._safe(p.available, a, gloss):
                out.append(pid)
    except Exception:                   # noqa: BLE001  no other translator is not a fault
        return []
    return out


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
    """The translation's words as spans: [[start, end]]."""
    return [[m.start(), m.end()] for m in _WORD.finditer(text or "")]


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
    m = _MODEL.get("m")
    if m is not None:
        return m
    try:
        import glossmodel
        m = glossmodel.sentence(code)
    except ImportError:
        import sentmodel
        m = sentmodel.open()
    _MODEL["m"] = m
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
