# SPDX-License-Identifier: GPL-3.0-or-later
"""The models' seam for glossing made by Parseh itself (docs/glossing.md "The models"): every model optional.

    installed(code)                       {"sentence": {...} | None, "writing": {"name", "size", "jobs"} | None}
    sentence(code)                        an open sentence model (a context manager) or None:
        .score(pairs) .links(items, layer=None) .near(text, others) .close()
    pick(code, gloss, sentence, span, options)   an index into options, or None
    order(code, gloss, sentence, span, options)  a permutation of the indices, or None
    smooth(code, gloss, phrase, meanings)        the phrase made natural, or None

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
JOBS = ("pick", "order", "smooth")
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
    if rec and rec.get("path") and os.path.isfile(rec["path"]):
        writing = {"name": rec.get("name"), "size": rec.get("size"), "jobs": earned_jobs(code, record=rec),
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
    if job not in earned_jobs(code, gloss if job == "smooth" else None):
        return None
    with _W_LOCK:
        w = _writer()
        if w is None:
            return None
        try:
            return call(w)
        except Exception:
            close_writer()
            return None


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
