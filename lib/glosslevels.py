#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT IS INSTALLED, as the glossing asks it (docs/glossing.md "The levels"; the brief's section 4).

    import glosslevels
    got = glosslevels.installed("fa", "en")             # a language, the learner's language
    got = glosslevels.installed("ar", "en", "egy")      # ... written in a variety
    got.has("translator")    got.names()    got.earned("pick")    got.as_json()

Six levels, in the order of the brief's table.  Each is a separate optional download, so they add up but do not
depend on one another: a person may have a translator and no corpus.  A witness of the chooser is used only where
`has` says its level is here, and every one has a path without it.

    dictionary   the bilingual dictionary (dict/<key>.db, lib/lookup.py) and/or the language's own one (the `dict`
                 lane's reader, `owndict.available`)
    analyzer     an analyzer for the language (lib/analyzer.py available); never for a variety
    corpus       the pair's corpus (corpus/<key>-<gloss>.db) and/or its Words pack (<key>-<gloss>.words.db)
    translator   a translator language -> learner's language that runs on this computer (lib/glosstranslate.py): the one
                 inside the reader's page is never read by the glossing, so it is not counted (a0.8.10)
    sentence     a sentence model that knows the language: the light one or LaBSE, as the models' door says
                 (`glossmodel.installed`), LaBSE alone where that door is not there
    writing      a writing model, with the jobs it EARNED on this computer for this language (`glossmodel`)

IT LOADS NOTHING AND ASKS NOBODY: every probe looks at files and at what a module already knows, so it may be asked
per sentence.  A probe that breaks counts as not installed and says why in `notes`: the glossing goes on with what
is there, never stops because one door is broken.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages                                                # noqa: E402

LEVELS = ("dictionary", "analyzer", "corpus", "translator", "sentence", "writing")
# The only three questions a writing model is ever asked (docs/glossing.md "The models"): a job is one of them.
JOBS = ("pick", "order", "smooth")

NO_ANALYSIS_FOR_A_VARIETY = "%s is a dialect, and the analyzers read only standard %s"


def _bilingual(key, base):
    import lookup
    return lookup.available(key) or (key != base and lookup.available(base))


def _own(key, base):
    try:
        import owndict                  # the `dict` lane's reader of the language's own dictionary
    except ImportError:
        return False
    if owndict is None:                 # set aside (a test)
        return False
    return bool(owndict.available(key) or (key != base and owndict.available(base)))


def _analyzer(code):
    import analyzer
    return analyzer.available(code)


def _corpus(key, gloss):
    import corpus
    return corpus.available(key, gloss)


def _pack(key, gloss):
    import wordpack
    return wordpack.available(key, gloss)


def _translator(code, gloss):
    import glosstranslate
    return glosstranslate.translator(code, gloss) is not None


def _labse(code):
    import sentmodel
    return bool(sentmodel.status().get("installed")) and sentmodel.knows(code)


def _models(code):
    """The models' door (the `models` lane's lib/glossmodel.py): {"sentence": {...} | None, "writing": {...} | None},
    or None where the door is not there."""
    try:
        import glossmodel
    except ImportError:
        return None
    if glossmodel is None:
        return None
    got = glossmodel.installed(code) or {}
    return {"sentence": got.get("sentence") or None, "writing": got.get("writing") or None}


# Each probe by name: a test replaces one, never the code that reads them.
PROBES = {"bilingual": _bilingual, "own": _own, "analyzer": _analyzer, "corpus": _corpus, "pack": _pack,
          "translator": _translator, "labse": _labse, "models": _models}


class Installed(object):
    """What one computer has for one language (and variety) and one learner's language, at the moment it was asked."""

    def __init__(self, code, gloss, variety, dictionary, analyzer, corpus, translator, sentence, writing, notes):
        self.code, self.gloss, self.variety = code, gloss, variety
        self.dictionary = dictionary        # {"bilingual": bool, "own": bool}
        self.analyzer = analyzer            # bool
        self.corpus = corpus                # {"corpus": bool, "pack": bool}
        self.translator = translator        # bool
        self.sentence = sentence            # {"name", "kind": "light" | "labse", ...} or None
        self.writing = writing              # {"name", "size", "jobs": [job, ...], ...} or None
        self.notes = notes                  # ["<probe>: <why it counts as not installed>", ...]

    def has(self, level):
        if level not in LEVELS:
            raise ValueError("no level %r (the levels: %s)" % (level, ", ".join(LEVELS)))
        v = getattr(self, level)
        return any(v.values()) if isinstance(v, dict) and level in ("dictionary", "corpus") else bool(v)

    def names(self):
        """The levels here, in the table's order."""
        return [n for n in LEVELS if self.has(n)]

    def earned(self, job):
        """May the writing model be asked this job, for this language, on this computer?"""
        if job not in JOBS:
            raise ValueError("no job %r (a model is asked only: %s)" % (job, ", ".join(JOBS)))
        return bool(self.writing) and job in (self.writing.get("jobs") or ())

    def as_json(self):
        return {"language": self.code, "gloss": self.gloss, "variety": self.variety or "",
                "dictionary": dict(self.dictionary), "analyzer": self.analyzer, "corpus": dict(self.corpus),
                "translator": self.translator, "sentence": self.sentence, "writing": self.writing,
                "installed": self.names(), "notes": list(self.notes)}

    def __repr__(self):
        return "<Installed %s%s-%s: %s>" % (self.code, "." + self.variety if self.variety else "", self.gloss,
                                            ", ".join(self.names()) or "nothing")


def installed(code, gloss, variety=None):
    """What is installed for `code` (a language's code; `variety` one of its varieties' keys, or None) read for a
    learner of `gloss`.  -> Installed.  An unknown code raises KeyError, as languages.get does."""
    L = languages.get(code)
    G = languages.gloss_or_default(gloss)
    if variety:
        V = L.with_variety(variety)
        if V is L:
            raise KeyError("%s has no variety %r" % (L.name, variety))
        L = V
    base, key, g = L.code, L.key, G.code
    notes = []

    def ask(name, *args):
        try:
            return PROBES[name](*args)
        except Exception as e:          # noqa: BLE001  a broken door is not installed, and says why
            notes.append("%s: %s" % (name, e))
            return False

    dictionary = {"bilingual": bool(ask("bilingual", key, base)), "own": bool(ask("own", key, base))}
    if L.variety:
        analyzer = False
        notes.append("analyzer: " + NO_ANALYSIS_FOR_A_VARIETY % (L.variety_name, L.name))
    else:
        analyzer = bool(ask("analyzer", base))
    corpus = {"corpus": bool(ask("corpus", key, g)), "pack": bool(ask("pack", key, g))}
    translator = bool(ask("translator", base, g)) if base != g else False
    models = ask("models", base)
    if models:
        sentence, writing = models["sentence"], models["writing"]
    else:
        sentence, writing = ({"name": "LaBSE", "kind": "labse"} if ask("labse", base) else None), None
    if writing is not None:
        writing = dict(writing, jobs=[j for j in (writing.get("jobs") or ()) if j in JOBS])
    return Installed(base, g, L.variety or "", dictionary, analyzer, corpus, translator, sentence, writing, notes)
