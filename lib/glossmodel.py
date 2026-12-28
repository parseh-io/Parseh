# SPDX-License-Identifier: GPL-3.0-or-later
"""The models' seam for glossing made by Parseh itself (docs/glossing.md "The models"): every model optional.

    installed(code)                       {"sentence": {...} | None, "writing": {"name", "size", "jobs"} | None}
    sentence(code)                        an open sentence model (a context manager) or None:
        .score(pairs) .links(items, layer=None) .near(text, others) .close()
    pick(code, gloss, sentence, span, options)   an index into options, or None
    order(code, gloss, sentence, span, options)  a permutation of the indices, or None
    smooth(code, gloss, phrase, meanings)        the phrase made natural, or None
    write(code, gloss, sentence, translation, chunk, units)   a chunk's gloss WRITTEN, checked, or None
    write_units(sentence, words, idxs)           the units write() is given, from the chooser's words
    write_check(code, gloss, text, translation, units)        (kept, why): what write() keeps a written gloss by
    divide(code, gloss, sentence, translation, chunks, meanings)  the translation's words given to the chunks
    literal(code, gloss, sentence, translations, chunks, allowed)  the translation rewritten chunk by chunk, or None

Every call answers None where no model is here, the language is not one it knows, or the job was not EARNED on this
computer for this language (lib/glossmodelearn.py).  Nothing here raises for "not installed"; nothing here loads a
model until a call needs one, and installed() reads two small files only.

THE SENTENCE MODEL: the light one (lib/glossmodelsent.py, ONNX Runtime) where it is installed, else LaBSE
(lib/sentmodel.py, PyTorch) where that is, else None.  LaBSE's scorer gets `near` here (the same cosine) and its
links are read at the Words builder's layer (lib/wordmodel.py MODEL_LAYER) when no layer is asked.

THE WRITING MODEL: one GGUF file, a named size fetched from Settings or a file of the person's own
(lib/glossmodelwrite.py), with what it earned per language kept beside it in glossmodel/writing.json.  It is loaded
the first time a job it earned is asked, and let go after IDLE_SECONDS without a question.
"""
import json
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

ROOT = os.path.dirname(HERE)
FOLDER = os.path.join(ROOT, "glossmodel")
WRITING = os.path.join(FOLDER, "writing.json")
JOBS = ("pick", "order", "smooth", "write", "write_alone", "divide")
IDLE_SECONDS = 300


def _base(code):
    return str(code or "").split(".")[0].split("-")[0].split("_")[0].lower()


# ------------------------------------------------------------------ what is here

_READ = {}


def writing_record():
    """glossmodel/writing.json, read again only when it changes: {"name", "size", "path", "earned": {code: {job:
    {"ok", "why"}}}, "seconds": {...}} or None."""
    try:
        st = os.stat(WRITING)
    except OSError:
        return None
    key = (st.st_mtime_ns, st.st_size)
    if _READ.get("key") != key:
        try:
            with open(WRITING, encoding="utf-8") as f:
                _READ.update(key=key, data=json.load(f))
        except (OSError, ValueError):
            _READ.update(key=key, data=None)
    return _READ.get("data")


def _pin_write(rec):
    """The write verdicts the record's size's pin carries (glossmodelwrite.SIZES[size]["earned_write"]), or {}."""
    try:
        import glossmodelwrite
        return (glossmodelwrite.SIZES.get((rec or {}).get("size")) or {}).get("earned_write") or {}
    except Exception:                   # noqa: BLE001
        return {}


def write_entry(code, gloss, record=None):
    """(the pair's write verdicts in force {"write", "write_alone", "ask"}, {job: "here" | "pin"}): per job, the one
    earned on this computer, else the one the size's pin carries (earned on the makers' computer,
    glossmodelwrite.PIN_WRITE_ON); "ask" read again from the two.  ({}, {}) where neither has the pair."""
    rec = record if record is not None else (writing_record() or {})
    here = ((((rec or {}).get("earned_write") or {}).get(_base(gloss)) or {}).get("sources") or {}).get(_base(code)) \
        or {}
    pin = ((_pin_write(rec).get(_base(gloss)) or {}).get("sources") or {}).get(_base(code)) or {}
    one, src = {}, {}
    for job in ("write", "write_alone"):
        if here.get(job):
            one[job], src[job] = here[job], "here"
        elif pin.get(job):
            one[job], src[job] = pin[job], "pin"
    if not one:
        return {}, {}
    if set(src.values()) == {"here"} and here.get("ask"):
        one["ask"] = here["ask"]
    elif set(src.values()) == {"pin"} and pin.get("ask"):
        one["ask"] = pin["ask"]
    else:
        one["ask"] = write_question_of(one)
    return one, src


def _write_glosses(rec):
    return sorted(set((rec.get("earned_write") or {})) | set(_pin_write(rec)))


def write_from(record=None):
    """{"<source>-<learner's language>": {job: "here" | "pin"}} for every pair a verdict is in force for: which of
    this computer's earning and the size's pin (earned on the makers' computer) it is."""
    rec = record if record is not None else (writing_record() or {})
    out = {}
    for gloss in _write_glosses(rec):
        codes = set((((rec.get("earned_write") or {}).get(gloss) or {}).get("sources") or {})) | \
            set(((_pin_write(rec).get(gloss) or {}).get("sources") or {}))
        for code in sorted(codes):
            src = write_entry(code, gloss, rec)[1]
            if src:
                out["%s-%s" % (code, gloss)] = src
    return out


def _poke():
    try:
        import glossmodelwriteget
        glossmodelwriteget.poke()
    except Exception:                   # noqa: BLE001  a pair's own earning is a help, never in the way
        pass


def write_record(data):
    os.makedirs(FOLDER, exist_ok=True)
    tmp = WRITING + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True, ensure_ascii=False)
    os.replace(tmp, WRITING)


def earned_jobs(code, gloss=None, record=None):
    """The jobs the writing model passed for this language (and, for smooth, for this learner's language)."""
    rec = record if record is not None else writing_record()
    if not rec or not rec.get("path") or not os.path.isfile(rec["path"]):
        return []
    got = (rec.get("earned") or {}).get(_base(code)) or {}
    jobs = [j for j in ("pick", "order") if (got.get(j) or {}).get("ok")]
    smooth = rec.get("earned_smooth") or {}
    if gloss is not None:
        g = smooth.get(_base(gloss)) or {}
        # earned per source where it was asked so (a0.8.7, turn 4): a Persian phrase put in English is its own case
        if (g.get("sources") or {}).get(_base(code), g if "sources" not in g else {}).get("ok"):
            jobs.append("smooth")
    elif any((v or {}).get("ok") for v in smooth.values()):
        jobs.append("smooth")
    # writing a chunk's gloss (L5): per learner's language and source, with a translation ("write") and without
    # one ("write_alone"), each its own case
    # (the verdict earned here, else the one the size's pin carries: write_entry)
    if gloss is not None:
        one, src = write_entry(code, gloss, rec)
        if "here" not in src.values():
            _poke()                     # a job of this pair not earned here: may it be now? (in the background)
        entries = [one]
    else:
        entries = [write_entry(code, g, rec)[0] for g in _write_glosses(rec)]
    for job in ("write", "write_alone"):
        if any((e.get(job) or {}).get("ok") for e in entries):
            jobs.append(job)
    # dividing a translation (6.M.2): per learner's language and source
    dv = rec.get("earned_divide") or {}
    if gloss is not None:
        ok = (((dv.get(_base(gloss)) or {}).get("sources") or {}).get(_base(code)) or {}).get("ok")
    else:
        ok = any(((v or {}).get("sources") or {}).get(_base(code), {}).get("ok") for v in dv.values())
    if ok:
        jobs.append("divide")
    return jobs


def _sentence_info(code):
    try:
        import glossmodelsent as light
        if light.installed() and light.knows(code) and light.runtime_ready():
            return {"name": light.PIN.get("name"), "kind": "light", "pin": light.pin()}
    except Exception:
        pass
    try:
        import sentmodel
        st = sentmodel.status()
        if st.get("installed") and sentmodel.knows(code):
            return {"name": "LaBSE", "kind": "labse", "pin": st.get("pin")}
    except Exception:
        pass
    return None


def installed(code):
    rec = writing_record()
    writing = None
    import glossmodelwrite
    # both of its parts: the model's file, and the program it runs in (lib/llamaruntime.py)
    if rec and rec.get("path") and os.path.isfile(rec["path"]) and glossmodelwrite.runtime_python():
        writing = {"name": rec.get("name"), "size": rec.get("size"), "jobs": earned_jobs(code, record=rec),
                   # what writing a chunk's gloss takes on this computer: the estimate before a stretch counts it
                   "seconds_a_chunk": (rec.get("seconds") or {}).get("write"),
                   # the computer's 1-minute load as they were measured (None where it has none, or before a0.8.7)
                   "seconds_load": rec.get("seconds_load"),
                   "glosses": sorted(k for k, v in (rec.get("earned_smooth") or {}).items() if (v or {}).get("ok"))}
    return {"sentence": _sentence_info(code), "writing": writing}


# ------------------------------------------------------------------ the sentence model

class _LabseNear:
    """LaBSE's scorer with the contract's calls: near() by its own cosine, links() at the builder's layer."""
    kind = "labse"

    def __init__(self, scorer):
        self._s = scorer
        self.pin = scorer.pin
        self.name = "LaBSE"

    def score(self, pairs):
        return self._s.score(pairs)

    def links(self, items, layer=None):
        if layer is None:
            import wordmodel
            layer = wordmodel.MODEL_LAYER
        return self._s.links(items, layer)

    def near(self, text, others):
        others = list(others)
        return self._s.score([(text, o) for o in others]) if others else []

    def close(self):
        self._s.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def sentence(code, say=None, cancel=None):
    """An open sentence model that knows this language, or None."""
    info = _sentence_info(code)
    if info is None:
        return None
    try:
        if info["kind"] == "light":
            import glossmodelsent
            return glossmodelsent.Scorer(say, cancel)
        import sentmodel
        return _LabseNear(sentmodel.open(say, cancel))
    except Exception:
        return None


# ------------------------------------------------------------------ the writing model

_W = {"writer": None, "path": None, "used": 0.0}
_W_LOCK = threading.RLock()


def _writer():
    rec = writing_record()
    if not rec or not rec.get("path") or not os.path.isfile(rec["path"]):
        return None
    with _W_LOCK:
        if _W["writer"] is not None and _W["path"] != rec["path"]:
            close_writer()
        if _W["writer"] is None:
            import glossmodelwrite
            try:
                _W["writer"] = glossmodelwrite.Writer(rec["path"])
            except Exception:
                return None
            _W["path"] = rec["path"]
            threading.Thread(target=_idle_watch, daemon=True, name="glossmodel-idle").start()
        _W["used"] = time.monotonic()
        return _W["writer"]


def _idle_watch():
    while True:
        time.sleep(15)
        with _W_LOCK:
            if _W["writer"] is None:
                return
            if time.monotonic() - _W["used"] > IDLE_SECONDS:
                close_writer()
                return


def close_writer():
    with _W_LOCK:
        w, _W["writer"], _W["path"] = _W["writer"], None, None
    if w is not None:
        w.close()


def _ask(job, code, gloss, call):
    if job not in earned_jobs(code, gloss if job in ("smooth", "write", "write_alone") else None):
        return None
    with _W_LOCK:
        w = _writer()
        if w is None:
            _none(job, "no writing model")
            return None
        _W["glossed"] = time.monotonic()   # a pair's own earning gives way (glossmodelwriteget._glossing)
        try:
            return call(w)
        except Exception as e:          # noqa: BLE001  a question past its deadline (CALL_SECONDS), a stopped worker
            close_writer()
            err = e
        if job in ("write", "write_alone") and _lost_to_time(err):
            # ONCE MORE, on a fresh worker: a write question lost to time or a stopped worker is no answer of the model
            WRITE_TALLY["retried"] = WRITE_TALLY.get("retried", 0) + 1
            w = _writer()
            if w is not None:
                try:
                    return call(w)
                except Exception as e:  # noqa: BLE001
                    close_writer()
                    err = e
        _none(job, "failed: %s" % (str(err) or type(err).__name__)[:160])
        return None


def _lost_to_time(err):
    try:
        import glossmodelwrite
        return isinstance(err, glossmodelwrite.Unavailable)
    except ImportError:
        return False


def _none(job, why):
    """Why the model gave no answer to a write question, counted (WRITE_TALLY["why_none"]): a gloss the line lost
    before any check (de-en 69.0 and 83.0 at a load of 50) says why."""
    if job in ("write", "write_alone"):
        got = WRITE_TALLY.setdefault("why_none", {})
        got[why] = got.get(why, 0) + 1


def _options_ok(options):
    return isinstance(options, (list, tuple)) and len(options) >= 2 and all(
        isinstance(o, dict) and str(o.get("equivalent") or "").strip() for o in options)


def pick(code, gloss, sentence, span, options):
    if not _options_ok(options):
        return None
    got = _ask("pick", code, gloss, lambda w: w.pick(code, gloss, sentence, span, options))
    return got if isinstance(got, int) and 0 <= got < len(options) else None


def order(code, gloss, sentence, span, options):
    if not _options_ok(options):
        return None
    got = _ask("order", code, gloss, lambda w: w.order(code, gloss, sentence, span, options))
    return got if got is not None and sorted(got) == list(range(len(options))) else None


def smooth(code, gloss, phrase, meanings=None):
    if not str(phrase or "").strip():
        return None
    import glossmodelwrite
    got = _ask("smooth", code, gloss, lambda w: w.smooth(code, gloss, phrase, meanings))
    # the mechanical check of this side: the answer has every word of the phrase and no other, but for a small word
    # of the learner's language (glossmodelwrite.SMALL) -- what every candidate the search makes has
    if got is None or got == " ".join(phrase.split()):
        return None
    return got if same_meaning(phrase, got, gloss) else None


def same_meaning(phrase, smoothed, gloss):
    """The check a smoothing is kept by (proposed for docs/glossing.md): the same words of meaning, each as often,
    whatever their order; only the learner's language's small words may come or go."""
    import glossmodelwrite
    small = set(glossmodelwrite.SMALL.get(_base(gloss), ()))

    def meaning(t):
        return sorted(w.lower() for w in t.split() if w.lower() not in small)
    return meaning(phrase) == meaning(smoothed)



# ------------------------------------------------------------------ writing a chunk's gloss (a0.8.7, L5)
#
# A gloss composed word by word is wrong about 4 times in 10 (the review of real glosses); one taken from the
# sentence's translation rarely is.  So the chunks the translation did not answer are WRITTEN by the model, and what
# it writes is kept only where every word of meaning in it is one the sources give: a meaning the lexicon holds for
# one of the chunk's units, or a word of the sentence's translation.  The learner's language's small words
# (articles, prepositions, auxiliaries, pronouns: glossing.STOP, a closed list) are free.  So the rule of
# docs/glossing.md section 3 holds: what is written is what sources agree on, in an order and a form a person writes.

WRITE_TALLY = {"asked": 0, "kept": 0, "thrown": 0, "none": 0, "seconds": 0.0, "cached": 0, "why_none": {},
               "why_thrown": {}, "retried": 0}


def write_tally():
    """What the writing did since the run began (or write_tally_reset): asked (the model asked), cached (a kept
    writing served), kept, thrown (by the check, why_thrown its reasons), none (no gloss: why_none its causes),
    retried (questions asked once more after time or a stopped worker), seconds."""
    import copy
    return copy.deepcopy(WRITE_TALLY)


def write_tally_reset():
    WRITE_TALLY.update({"asked": 0, "kept": 0, "thrown": 0, "none": 0, "seconds": 0.0, "cached": 0, "why_none": {},
                        "why_thrown": {}, "retried": 0})


def write_report():
    """The one line a measuring run prints at its end: WRITE asked N, kept K, thrown T, none Z, cached C, retried R;
    thrown by the check: {reason: n}; none by cause: {cause: n}."""
    t = WRITE_TALLY
    return ("WRITE asked %d, kept %d, thrown %d, none %d, cached %d, retried %d; thrown by the check: %s; "
            "none by cause: %s" % (t.get("asked", 0), t.get("kept", 0), t.get("thrown", 0), t.get("none", 0),
                                   t.get("cached", 0), t.get("retried", 0),
                                   json.dumps(t.get("why_thrown") or {}, ensure_ascii=False, sort_keys=True),
                                   json.dumps(t.get("why_none") or {}, ensure_ascii=False, sort_keys=True)))
# the version of write_check and of what it reads (_sources_of, WRITE_MORE, the free words): raised with any change to
# them, so a written gloss kept with the old check's verdict is asked again.  The check judges a kept gloss again on
# the way out anyway (write); this keeps the verdict stored beside it true.
WRITE_CHECK_VERSION = 1
_IDENT = {}


def _model_identity():
    """{"name", "size", "header_sha256", "chat"} of the writing model's file, without loading it, or None (no
    record, no file, not a GGUF file).  Read again only when the file's size or time changes."""
    rec = writing_record()
    path = (rec or {}).get("path")
    if not path:
        return None
    try:
        st = os.stat(path)
    except OSError:
        return None
    stamp = (path, st.st_size, st.st_mtime_ns)
    if _IDENT.get("stamp") != stamp:
        try:
            import lmgguf
            import glossmodelwrite
            ident = lmgguf.identity(path)
            chat = glossmodelwrite.chat_format(lmgguf.inspect(path).get("chat_template"))
            got = {"name": os.path.basename(ident["path"]), "size": ident["size"],
                   "header_sha256": ident["header_sha256"], "chat": chat}
        except Exception:               # noqa: BLE001  not a model file: nothing is kept
            got = None
        _IDENT.update(stamp=stamp, ident=got)
    return _IDENT.get("ident")


def _kept_stamp(code, gloss, model=None):
    """What every question of this pair is made of, apart from the chunk: the model file, the record and the pair's
    entry in it, the check's version and the question's own parts (its switches, its instructions, its examples, its
    letters).  glossmodelkept empties the pair's file where it was written under another stamp."""
    import hashlib
    import glossmodelwrite as gw
    model = model or _model_identity()
    rec = writing_record() or {}
    one, came = write_entry(code, gloss, rec)
    lang, glang = gw.name_of(code), gw.name_of(gloss)
    whole = {"model": model, "record": rec.get("asked"), "pair": one, "from": came, "check": WRITE_CHECK_VERSION,
             "more": WRITE_MORE, "faithful": gw._faithful(gloss), "meanings": write_meanings(rec),
             "most": gw.WRITE_MOST_WORDS, "close": gw.WRITE_CLOSE, "letters": gw.WRITE_LETTERS.get(_base(gloss)),
             "examples": [gw.WRITE_EXAMPLE.get(_base(gloss)), gw.WRITE_EXAMPLE_FAITHFUL.get(_base(gloss))],
             "instructions": [gw._instruction(lang, glang, t, f, one=o)
                              for t in (True, False) for f in (True, False) for o in (True, False)]}
    return hashlib.sha256(json.dumps(whole, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def write_meanings(record=None):
    """glossmodelwrite.WRITE_MEANINGS in force for this writing model: a value set there (measuring) first, else the
    record's own "meanings" (taken from its size's pin when it was made), else, for a record made before that field,
    its size's pin's; None (four meanings as equals) for a model of the person's own."""
    import glossmodelwrite as gw
    if gw.WRITE_MEANINGS != gw.FROM_RECORD:
        return gw.WRITE_MEANINGS
    rec = record if record is not None else (writing_record() or {})
    if "meanings" in rec:
        return rec["meanings"]
    return (gw.SIZES.get(rec.get("size")) or {}).get("meanings")


def close_all():
    """The kept writings' files let go (as glosstranslate.close_all and glossscore.close_all)."""
    import glossmodelkept
    glossmodelkept.close_all()


def _kept_key(code, gloss, job, sentence, translation, chunk, units):
    """The key a written gloss is kept by: everything that can change what the model writes or what the check says
    of it.  None where there is no model file to name."""
    import hashlib
    import glossmodelwrite
    model = _model_identity()
    if model is None:
        return None
    rec = writing_record() or {}
    one = write_entry(code, gloss, rec)[0]
    body = glossmodelwrite.write_request(code, gloss, sentence, translation, chunk, units, model["chat"],
                                         write_meanings(rec))
    whole = {"model": model, "record": rec.get("asked"), "pair": one, "job": job, "ask": write_question(code, gloss),
             "request": body, "check": WRITE_CHECK_VERSION, "more": WRITE_MORE, "units": units}
    return hashlib.sha256(json.dumps(whole, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


WRITE_MORE = 1             # words of meaning a written gloss may have beyond its chunk's units


def _free(gloss):
    """The learner's language's words that are no words of meaning: core's STOP where it has the language (English,
    Italian: as before, the check and the pins unchanged); elsewhere the smoothing's small words and the grammar words
    of the closed lists Parseh already holds for every language (glossunits.grammar_words: lib/lang/<key>.chunk.json's
    function words, the look-up's grammar table, docs/lang's never-gloss list), as the look-up folds them."""
    try:
        import glossing
        stop = glossing.STOP.get(_base(gloss))
    except Exception:                   # noqa: BLE001
        stop = None
    if stop is not None:
        return set(stop)
    import glossmodelwrite
    got = set(glossmodelwrite.SMALL.get(_base(gloss), ()))
    try:
        import glossunits
        got |= {str(k).casefold() for k in (glossunits.grammar_words(_base(gloss)) or {})}
    except Exception:                   # noqa: BLE001
        pass
    return got


def _is_free(gloss, word, free):
    if word in free:
        return True
    try:
        import languages
        import lookup
        return lookup._fold(word, languages.get_or_default(_base(gloss))) in free
    except Exception:                   # noqa: BLE001
        return False


# the learner's languages written without spaces: their words are the engine's (glosstranslate.words), not a run of
# letters (WAITING: the engine lane mends words() for these scripts; until then a run is still one word)
UNSPACED = ("ja", "zh")


def _words_of(text, gloss=None):
    """A text's words, folded: a run of letters, an apostrophe or (Persian) a half space inside one; in Chinese or
    Japanese the engine's words."""
    import re
    text = str(text or "")
    if _base(gloss) in UNSPACED:
        try:
            import glosstranslate
            return [text[a:b].casefold() for a, b in glosstranslate.words(text) if re.search(r"[^\W\d_]", text[a:b])]
        except Exception:               # noqa: BLE001
            pass
    ch = r"(?:[^\W\d_]|%s)" % _MARKS
    return [re.sub(r"['\u2019]s$", "", w.casefold())
            for w in re.findall(r"%s+(?:['\u2019\u200c]%s+)*" % (ch, ch), text)]


# the combining marks a word keeps inside it (Python's \w has none): Latin accents written apart, Arabic and Persian
# short vowels, Devanagari's vowel signs and virama (गया had been read as गय)
_MARKS = "[\u0300-\u036f\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06dc\u06df-\u06e8\u06ea-\u06ed" \
         "\u0900-\u0903\u093a-\u094f\u0951-\u0957\u0962\u0963]"


# THE NEIGHBOUR'S WORDS FROM THE TRANSLATION (the commonest "further" fault of every en->X job not earned: en-fr
# «eat before you» -> "manger avant de partir"): a word of meaning whose only source is the translation is allowed
# only where that translation word is linked to a word of this chunk, never where it is linked to a neighbour
# chunk's only; a word no link speaks for counts by the chunk's own units, as before.  None (off), "refuse",
# "repair" (the word dropped, the rest checked again).  PARSEH_WRITE_NEIGHBOUR arms it for a measuring run.  The
# links: {"here": [[start, end] of the translation's words linked to this chunk's], "elsewhere": [...linked to
# another chunk's words only]}, the engine's alignment of the translation to the sentence.
WRITE_NEIGHBOUR = None


def write_neighbour():
    if WRITE_NEIGHBOUR in WRITE_SAYS_ARMS:
        return WRITE_NEIGHBOUR
    v = os.environ.get("PARSEH_WRITE_NEIGHBOUR") or None
    return v if v in WRITE_SAYS_ARMS else None


def neighbour_words(code, gloss, text, translation, units, links):
    """The words of meaning of a written gloss that only the translation gives, and only where it is linked to
    another chunk's words: [] where links say nothing (None) or no such word is there."""
    if not links or not translation:
        return []
    free = _free(gloss)
    mine = [w for w in _words_of(text, gloss) if not _is_free(gloss, w, free)]
    own = _sources_of(code, gloss, None, units)
    names = _names_of(code, text, units)

    def words_at(spans):
        out = []
        for sp in spans or ():
            out += _words_of(str(translation)[int(sp[0]):int(sp[1])], gloss)
        return out
    here, there = words_at(links.get("here")), words_at(links.get("elsewhere"))
    out = []
    for w in mine:
        if w in names or any(_same_word(gloss, s, w) for s in own) or any(_same_word(gloss, s, w) for s in here):
            continue
        if any(_same_word(gloss, s, w) for s in there):
            out.append(w)
    return list(dict.fromkeys(out))


def _drop(text, gloss, words):
    """The gloss without these words (folded, as neighbour_words gives them)."""
    text = str(text or "")
    if _base(gloss) in UNSPACED:
        for w in words:
            i = text.casefold().find(w)
            if i >= 0:
                text = text[:i] + text[i + len(w):]
        return " ".join(text.split())
    kept = [t for t in text.split() if not set(_words_of(t, gloss)) & set(words)]
    return " ".join(kept)


def write_judged(code, gloss, got, translation, units, links=None):
    """-> (text, kept, why): write_check, then WRITE_NEIGHBOUR's arm where links are given; off, or with no links,
    write_check's verdict on the text as it is."""
    ok, why = write_check(code, gloss, got, translation, units) if got else (False, "nothing written")
    arm = write_neighbour()
    if not ok or not arm or not links:
        return got, ok, why
    nb = neighbour_words(code, gloss, got, translation, units, links)
    if not nb:
        return got, ok, why
    said = "a neighbour's word from the translation: %s" % ", ".join(nb)
    if arm == "refuse":
        return got, False, said
    rest = _drop(got, gloss, nb).strip(" ,")
    free = _free(gloss)
    if not [w for w in _words_of(rest, gloss) if not _is_free(gloss, w, free)]:
        return got, False, said + "; nothing of meaning left"
    ok2, why2 = write_check(code, gloss, rest, translation, units)
    if ok2 and not neighbour_words(code, gloss, rest, translation, units, links):
        WRITE_TALLY["neighbour_dropped"] = WRITE_TALLY.get("neighbour_dropped", 0) + 1
        return rest, True, said + "; dropped"
    return got, False, said + "; the rest thrown: " + why2


NOUN_CAPITALS = ("de", "lb")     # the languages that write every noun with a capital


def _names_of(code, text, units):
    """The words a written gloss writes as the chunk writes them, a capital and all, where the chunk's word has a
    capital and is no grammar word of the text's language (en-tr «Boston with Tom» -> "Boston ile Tom", the lexicon
    giving Tom only "geniş"): a name is a source of the check as itself.  Folded, as the check's words are."""
    import re
    written = set(re.findall(r"[^\W\d_]+", str(text or "")))
    try:
        import glossunits
        grammar = {str(k).casefold() for k in (glossunits.grammar_words(_base(code)) or {})}
    except Exception:                   # noqa: BLE001
        grammar = set()
    try:
        import glossing
        grammar |= set(glossing.STOP.get(_base(code)) or ())
    except Exception:                   # noqa: BLE001
        pass
    out = set()
    if _base(code) in NOUN_CAPITALS:    # every noun has its capital: an untranslated noun is no name
        return out
    for u in units or ():
        for w in re.findall(r"[^\W\d_]+", str(u.get("text") or "")):
            if w[:1].isupper() and w in written and w.casefold() not in grammar:
                out.add(w.casefold())
    return out


def _sources_of(code, gloss, translation, units):
    """Every word of meaning the sources give for these units: their meanings, every sense the lexicon holds for
    their lemmas, and the translation's words."""
    import re
    out = []
    texts = []
    for u in units or ():
        texts += [str(m) for m in u.get("meanings") or ()]
        lemma = u.get("lemma") or u.get("text")
        if lemma:
            try:
                import glosslexicon
                for x in glosslexicon.senses(code, gloss, lemma) or ():
                    texts += [e.get("text") or "" for e in x.get("equivalents") or ()]
            except Exception:
                pass
    for t in texts:
        t = re.sub(r"\s*[\(\[][^()\[\]]*[\)\]]", "", t)      # "self (oneself)": the parenthesis is no meaning
        out += _words_of(re.sub(r"^to ", "", t.strip(), flags=re.I) if _base(gloss) == "en" else t, gloss)
    out += _words_of(translation, gloss)
    return list(dict.fromkeys(out))


def _same_word(gloss, a, b):
    try:
        import glossing
        return glossing._same(gloss, a, b) or glossing._same(gloss, b, a)
    except Exception:
        return a == b


def write_check(code, gloss, text, translation, units):
    """(kept, why) of a written gloss: kept where every word of meaning in it is one the sources give (as itself or a
    form of it), and it has no more words of meaning than its chunk has units and WRITE_MORE."""
    free = _free(gloss)
    mine = [w for w in _words_of(text, gloss) if not _is_free(gloss, w, free)]
    if not _words_of(text, gloss):
        return False, "nothing written"
    pool = _sources_of(code, gloss, translation, units)
    stray = [w for w in mine if not any(_same_word(gloss, s, w) for s in pool)]
    if stray:
        names = _names_of(code, text, units)
        stray = [w for w in stray if w not in names]
    if stray:
        return False, "words no source gives: %s" % ", ".join(dict.fromkeys(stray))
    most = len(units or ()) + WRITE_MORE
    if len(mine) > most:
        return False, "more words of meaning (%d) than the chunk has units and %d (%d)" % (len(mine), WRITE_MORE, most)
    return True, "every word of meaning is one the sources give"


# a pair writes WITHOUT the translation, even where one is there, where the earning kept this many more glosses
# of 30 written without it (measured, medium: de-en 13 with against 27 without, fr-en 18 against 25; with the
# translation the model copied the source's words, all 29 thrown; large and the other pairs alike, 3 or fewer)
WRITE_ALONE_BY = 5


def _kept(entry):
    import re
    entry = entry or {}
    if entry.get("kept") is not None:
        return int(entry["kept"])
    m = re.match(r"\s*(\d+) of \d+ written", str(entry.get("why") or ""))
    return int(m.group(1)) if m else None


def write_question_of(one):
    """The question one pair's record ({"write", "write_alone"}) says a gloss is asked where a translation is
    there: "write_alone" where that question was earned and kept WRITE_ALONE_BY or more glosses than "write"."""
    one = one or {}
    w, a = one.get("write") or {}, one.get("write_alone") or {}
    kw, ka = _kept(w), _kept(a)
    if a.get("ok") and ka is not None and (not w.get("ok") or (kw is not None and ka - kw >= WRITE_ALONE_BY)):
        return "write_alone"
    return "write"


def write_question(code, gloss, record=None):
    """"write" or "write_alone": the question a chunk with a translation is asked, for this source and learner's
    language (write_question_of on its record)."""
    rec = record if record is not None else writing_record()
    one = write_entry(code, gloss, rec or {})[0]
    if not one:
        return "write"
    return one.get("ask") or write_question_of(one)


def write(code, gloss, sentence, translation, chunk, units, links=None):
    """A chunk's gloss written by the model and checked (write_check), or None: no model, the job not earned here
    for this source and learner's language ("write" with a translation, "write_alone" without), or the answer
    thrown away.  WRITE_TALLY counts what was asked, kept and thrown."""
    import time
    if not str(chunk or "").strip() or not units:
        return None
    job = "write" if translation and str(translation).strip() else "write_alone"
    if job == "write" and write_question(code, gloss) == "write_alone":
        job, translation = "write_alone", None      # this pair writes better without it (WRITE_ALONE_BY)
    if job not in earned_jobs(code, gloss):
        _none(job, "not earned for the pair")
        return None
    import glossmodelkept
    t0 = time.monotonic()
    key = _kept_key(code, gloss, job, sentence, translation, chunk, units)
    stamp = _kept_stamp(code, gloss) if key else None
    kept = glossmodelkept.get(code, gloss, key, stamp) if key else None
    if kept is not None:                # written before for this very question: not asked again (glossmodelkept)
        got = kept["text"]
        WRITE_TALLY["cached"] = WRITE_TALLY.get("cached", 0) + 1
    else:
        answered = []

        def call(w):
            w.meanings = write_meanings()     # the record's own (large "confirmed", medium None), or a set one
            w.note = None
            t = w.write(code, gloss, sentence, translation, chunk, units)
            answered.append(True)       # the model answered (a failure raises): what it wrote may be kept
            return t
        got = _ask(job, code, gloss, call)
        WRITE_TALLY["asked"] += 1
        if not answered:
            key = None                  # no answer: nothing to keep, asked again next time
        elif not got or not str(got).strip():
            _none(job, "an empty answer")
    WRITE_TALLY["seconds"] += time.monotonic() - t0
    # judged here every time, kept or not: the check of now decides, so a refused gloss is never served
    ok, why = write_check(code, gloss, got, translation, units) if got else (False, "nothing written")
    if key and kept is None and got and str(got).strip():     # no empty or failed answer is kept
        glossmodelkept.put(code, gloss, key, got, ok, why, stamp)
    if not got:
        WRITE_TALLY["none"] += 1
        return None
    if ok and links:                    # the neighbour's words (WRITE_NEIGHBOUR), where the caller gave the links
        got, ok, why = write_judged(code, gloss, got, translation, units, links)
    if ok and write_says():
        miss = unsaid(gloss, got, units)
        if miss:
            got, ok, why = _says_again(job, code, gloss, sentence, translation, chunk, units, miss)
    WRITE_TALLY["kept" if ok else "thrown"] += 1
    if not ok:
        import re as _re
        k = _re.sub(r"\d+", "N", str(why))[:120]
        WRITE_TALLY.setdefault("why_thrown", {})[k] = WRITE_TALLY.setdefault("why_thrown", {}).get(k, 0) + 1
    return got if ok else None


# A WRITTEN GLOSS SAYS ITS UNITS (diag-b hi-en 14, 77, 81, 114: "it is" for «समय है», each kept by the check):
# fewer words of meaning than the chunk has content units is a unit dropped.  None (off), "refuse" (no gloss: the line
# falls back to the composed or part one), "repair" (asked once more, the same question and one line naming the units
# not said; the second answer if it passes the check and says its units, else none).  PARSEH_WRITE_SAYS arms it for
# a measuring run.  Counted on the 143 written glosses two readers read (hi, ar, it, tr, de, fr): refuses 6 of 23
# wrong, 17 of 76 usable, 4 of 44 right (each a unit with a wrong meaning: v'era 'age', C' 'EC')
WRITE_SAYS = None
WRITE_SAYS_ARMS = ("refuse", "repair")


def write_says():
    if WRITE_SAYS in WRITE_SAYS_ARMS:
        return WRITE_SAYS
    v = os.environ.get("PARSEH_WRITE_SAYS") or None
    return v if v in WRITE_SAYS_ARMS else None


def _match(a, b):
    if a == b:
        return True
    n = min(len(a), len(b), 5)
    return n >= 4 and a[:n] == b[:n]


def unsaid(gloss, text, units):
    """The content units (a meaning, not a grammar word, not an auxiliary, not a piece of a join) a written gloss
    does not say, where it has fewer words of meaning than there are of them: those whose meanings no word of it
    names (all of them where each is named but one word stands for two); [] where it has as many or more."""
    import re
    free = _free(gloss)

    def meant(t):
        if _base(gloss) == "en":
            t = re.sub(r"^to ", "", str(t).strip(), flags=re.I)
        return [w for w in _words_of(t, gloss) if not _is_free(gloss, w, free)]
    content = [u for u in units or () if (u.get("kind") or "") != "grammar" and not u.get("aux")
               and not u.get("joined") and any(meant(m) for m in u.get("meanings") or ())]
    mine = [w for w in _words_of(text, gloss) if not _is_free(gloss, w, free)]
    if len(mine) >= len(content):
        return []
    miss = [u for u in content if not any(_match(a, b) for m in u.get("meanings") or () for a in meant(m) for b in mine)]
    return miss or content


def _says_note(miss):
    return "Your gloss must also say %s." % ", ".join(
        "\u201c%s\u201d (%s)" % (str(u.get("text") or u.get("lemma") or "").strip(), (u.get("meanings") or [""])[0])
        for u in miss)


def _says_again(job, code, gloss, sentence, translation, chunk, units, miss):
    """-> (text or None, ok, why) for a written gloss that did not say its units, by WRITE_SAYS's arm."""
    if write_says() != "repair":
        return None, False, "fewer words of meaning than content units"
    note = _says_note(miss)

    def call(w):
        w.meanings = write_meanings()
        w.note = note
        try:
            return w.write(code, gloss, sentence, translation, chunk, units)
        finally:
            w.note = None
    WRITE_TALLY["repaired_asked"] = WRITE_TALLY.get("repaired_asked", 0) + 1
    got = _ask(job, code, gloss, call)
    if not got:
        return None, False, "fewer words of meaning than content units; the second answer none"
    ok, why = write_check(code, gloss, got, translation, units)
    if not ok:
        return None, False, "fewer words of meaning than content units; the second answer thrown: " + why
    if unsaid(gloss, got, units):
        return None, False, "fewer words of meaning than content units, twice"
    WRITE_TALLY["repaired"] = WRITE_TALLY.get("repaired", 0) + 1
    return got, True, why


def write_units(sentence, words, idxs, gloss=None, translation=None):
    """The units write() is given, from the chooser's words (glossing's WordChoice) of one chunk: each unit's text
    as the sentence writes it, its lemma and kind, its meanings (the chosen first, then the others the chooser
    holds), and its form's name from its endings ("he, she, past").  With `gloss`, a unit with no meaning of its own (a
    grammar word, a name) gets what the composed gloss says for it (glossing._phrase).  A meaning the dictionary
    labels vulgar is left out before the four are taken, unless `translation` says that word (core's
    glossing._decent decides, where it is there)."""
    import re
    out = []
    for i in idxs:
        w = words[i]
        a, b = (w.get("span") or [0, 0])[:2]
        meanings = []
        for eq in [w.get("equivalent") or ""] + [x.get("equivalent") or "" for x in w.get("alts") or ()]:
            t = re.sub(r"\s*[\(\[][^()\[\]]*[\)\]]", "", eq).strip(" ?!.;:,")
            if t and t not in meanings:
                meanings.append(t)
        if meanings and gloss:          # B2: no vulgar meaning offered ("to fuck" among the four of کردن)
            try:
                import glossing
                decent = getattr(glossing, "_decent", None)
                if decent is not None:
                    meanings = decent(gloss, meanings, translation or "")
            except Exception:           # noqa: BLE001  no filter here: core's own guard still refuses it after
                pass
        if not meanings and gloss:      # a grammar word, a name: what the composed gloss says for it ("that same")
            try:
                import glossing
                said = " ".join(str(glossing._phrase(gloss, w) or "").split())
            except Exception:
                said = ""
            if said:
                meanings.append(said)
        form = ", ".join(n for n in ((e.get("name") or "").strip() for e in w.get("endings") or ()) if n)
        u = {"text": str(sentence or "")[a:b] or w.get("lemma") or "", "lemma": w.get("lemma") or "",
             "kind": (w.get("unit") or {}).get("kind") or "", "meanings": meanings[:4], "form": form,
             "confirmed": bool(w.get("confirmed"))}
        if w.get("aux"):                # an auxiliary (core's w["aux"]): no content unit of its own (WRITE_SAYS)
            u["aux"] = True
        if w.get("joined"):             # a piece of a join no dictionary lists (core's): its join and its place
            u.update(joined=w["joined"], span=[a, b])
        out.append(u)
    return out


def write_cost(code, gloss):
    """Seconds writing one chunk's gloss takes on this computer, measured when the model was asked its questions, or
    None where writing was not earned for this source and learner's language (so it adds nothing to a stretch)."""
    rec = writing_record()
    if not rec or not ({"write", "write_alone"} & set(earned_jobs(code, gloss, record=rec))):
        return None
    return (rec.get("seconds") or {}).get("write")


def compose(code, gloss, sentence, translation, chunk, units, composed):
    """Core's seam (6.L): the written gloss to put in place of `composed`, or None to keep the composed one (no
    model, not earned here, thrown by the check, or the same words)."""
    got = write(code, gloss, sentence, translation, chunk, units)
    if not got or " ".join(str(got).split()).lower() == " ".join(str(composed or "").split()).lower():
        return None
    return got


def seconds_per_chunk(size=None):
    """Seconds writing one chunk takes on this computer with the model of `size` (the installed one when None),
    measured when it was asked its questions; None for a size not installed here."""
    rec = writing_record()
    if not rec or not rec.get("path") or (size is not None and rec.get("size") != size):
        return None
    return (rec.get("seconds") or {}).get("write")


# ------------------------------------------------------------------ dividing a translation (a0.8.7, 6.M.2)
#
# The writing model as one more aligner beside the links and the translator's own: each chunk gets words COPIED from
# the sentence's translation (lib/glossmodelwrite.py divide_*), nothing else.  Asked wherever a writing model is
# installed: what it gives is a witness for core's division, which decides from all the aligners.

# Measured with small on 15 span chunks a pair (docs/glossing.md H): the question in Italian divided no better for
# fa-it (20-27 % the span's words against 20-33 % in English); the meanings helped where they are English (fa-en 36 ->
# 40 %, it-en 42 -> 53 %) and hurt fa-it (33 -> 20 %); one unbroken run a line divided the same, 3-5 times faster.
DIVIDE_LANGUAGE = "en"      # the question in English ("en") or in the learner's language ("learner")
DIVIDE_MEANINGS = ("en",)   # the learner's languages whose questions carry the chunks' dictionary meanings
DIVIDE_CONTIGUOUS = True    # each chunk's words one unbroken run of the translation


def divide(code, gloss, sentence, translation, chunks, meanings=None):
    """-> {"pieces": [[word index]] one a chunk, "left": [word index], "words": [[start, end]] of each word of the
    translation, "chunk_of": {word index: chunk}}, or None (no writing model, no translation, no answer)."""
    import glossmodelwrite
    if not str(translation or "").strip() or not chunks:
        return None
    rec = writing_record()
    if not rec or not rec.get("path") or not os.path.isfile(rec["path"]):
        return None
    if "divide" not in earned_jobs(code, gloss, record=rec):
        return None
    with _W_LOCK:
        w = _writer()
        if w is None:
            return None
        try:
            raw = w.divide(code, gloss, sentence, translation, list(chunks),
                           meanings if str(gloss or "").split(".")[0] in DIVIDE_MEANINGS else None, DIVIDE_LANGUAGE,
                           DIVIDE_CONTIGUOUS)
        except Exception:
            close_writer()
            return None
    got = glossmodelwrite.read_division(translation, len(chunks), raw, meanings)
    if got is None:
        return None
    got["words"] = glossmodelwrite.translation_words(translation)
    got["chunk_of"] = {i: j for j, p in enumerate(got["pieces"]) for i in p}
    return got



# ------------------------------------------------------------------ the translation rewritten literally (6.M.1b)

# Off, as measured (docs/glossing.md H): on 222 chunks composed today, two readers, no size's rewriting was better
# than the composed gloss but large's on it-en, where divide's piece was as often right, for less time; the meaning
# check kept 26, 55 and 43 of them (small, medium, large) and as many of those were wrong as right.
LITERAL_ON = False
LITERAL_NEAR = 0.96         # without glossscore.keeps: the sentence model's nearness the rewriting must keep (sound's
                            # MEANING_NEAR, measured there by two readers)


def _keeps(code, gloss, sentence, translation, reshaped):
    """Lane sound's meaning check where it is here: True / False, or None (not here, or it cannot tell)."""
    try:
        import glossscore
        fn = getattr(glossscore, "keeps", None)
    except Exception:
        fn = None
    if fn is None:
        return None
    try:
        got = fn(code, gloss, sentence, translation, reshaped)
    except Exception:
        return None
    if isinstance(got, dict):
        got = got.get("ok")
    return None if got is None else bool(got)


def literal(code, gloss, sentence, translations, chunks, allowed):
    """-> one gloss a chunk, in the source's order, written from `allowed` (per chunk: its units' equivalents) and the
    translations' words and the small words only; None where no writing model, no answer, or the meaning did not
    hold (thrown away whole)."""
    import glossmodelwrite
    if not LITERAL_ON:
        return None
    translations = [t for t in (translations or ()) if str(t or "").strip()]
    if not translations or not chunks or len(allowed or ()) != len(chunks):
        return None
    rec = writing_record()
    if not rec or not rec.get("path") or not os.path.isfile(rec["path"]):
        return None
    with _W_LOCK:
        w = _writer()
        if w is None:
            return None
        try:
            raw = w.literal(code, gloss, sentence, translations, list(chunks), [list(a or ()) for a in allowed])
        except Exception:
            close_writer()
            return None
    got = glossmodelwrite.read_literal(len(chunks), raw)
    if got is None:
        return None
    text = " ".join(got)
    ok = _keeps(code, gloss, sentence, translations[0], text)
    if ok is None:
        try:
            m = globals()["sentence"](code)     # the argument `sentence` hides the module's function
            near = max(float(x) for t in translations for x in m.near(t, [text])) if m is not None else None
        except Exception:
            near = None
        ok = near is not None and near >= LITERAL_NEAR
    return got if ok else None
