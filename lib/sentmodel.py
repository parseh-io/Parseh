# SPDX-License-Identifier: GPL-3.0-or-later
"""The sentence model, as the Words builder sees it: the seam docs/words.md names ("The sentence model: the seam
between the builder and the model").  The builder reaches the model through these three functions only.

    status()            {"installed": bool, "pin": str | None}: files only, starts nothing
    knows(code)         whether LaBSE was trained on this language (a variety is its language)
    open(say, cancel)   a Scorer: .pin, .score(pairs), .links(items, layer), .close(); or raises Unavailable(why)

Getting, removing and running the model is lib/getsentmodel.py's; the program itself lib/sentmodelworker.py.

A MADE-UP SCORER FOR THE SUITES.  When the environment names PARSEH_SENTMODEL_FAKE (a path to a Python file), its
functions `status`, `knows` and `open` stand in for these; no program is started and nothing is downloaded.
"""
import importlib.util
import os

ENV_FAKE = "PARSEH_SENTMODEL_FAKE"


class Unavailable(Exception):
    """The model cannot be used for this build; the message is a sentence a person can act on."""


_FAKE = {}


def _fake():
    path = os.environ.get(ENV_FAKE)
    if not path:
        return None
    if _FAKE.get("path") != path:
        spec = importlib.util.spec_from_file_location("parseh_sentmodel_fake", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _FAKE.update(path=path, mod=mod)
    return _FAKE["mod"]


def status():
    fake = _fake()
    if fake is not None:
        return fake.status()
    import getsentmodel
    here = getsentmodel.installed()
    return {"installed": here, "pin": getsentmodel.pin() if here else None}


def base_code(code):
    """A language's code as LaBSE's list writes it: a variety (ar.egy) is its language (ar)."""
    return str(code or "").split(".")[0].split("-")[0].split("_")[0].lower()


def knows(code):
    fake = _fake()
    if fake is not None:
        return bool(fake.knows(code))
    import sentmodelpins
    return base_code(code) in sentmodelpins.LANGUAGES


def open(say=None, cancel=None):  # noqa: A001  the contract's name
    fake = _fake()
    if fake is not None:
        return fake.open(say=say, cancel=cancel)
    import getsentmodel
    if not getsentmodel.installed():
        raise Unavailable("The sentence model is not installed: Settings → Sentence model.")
    if getsentmodel.running():
        raise Unavailable("The sentence model is being installed: the pack is built without it this time.")
    scorer = Scorer(say, cancel)
    try:
        scorer._load()
    except BaseException:
        scorer.close()
        raise
    return scorer


class Scorer:
    """The model loaded once in its program; one build's.  `cancel` is the build's Stop: a download.Cancelled goes up
    out of any call while the program works, and the program is ended."""

    def __init__(self, say=None, cancel=None):
        import getsentmodel
        self._g = getsentmodel
        self._say, self._cancel = say, cancel
        self.pin = getsentmodel.pin()
        self.layers = None
        self._open = True
        getsentmodel.begin_use()

    def _ask(self, body, n):
        g = self._g
        if not self._open:
            raise Unavailable("The sentence model was closed.")
        try:
            return g.WORKER_PROGRAM.ask(body, g.CALL_SECONDS + g.ITEM_SECONDS * n, self._cancel)
        except g.ModelError as e:
            raise Unavailable("The sentence model could not answer: %s" % e)

    def _load(self):
        if self._say:
            self._say("Loading the sentence model")
        g = self._g
        try:
            got = g.WORKER_PROGRAM.ask({"op": "load"}, g.LOAD_SECONDS, self._cancel)
        except g.ModelError as e:
            raise Unavailable("The sentence model would not start: %s" % e)
        self.layers = got.get("layers")

    def score(self, pairs):
        pairs = [[str(a), str(b)] for a, b in pairs]
        if not pairs:
            return []
        got = self._ask({"op": "score", "pairs": pairs}, len(pairs))["scores"]
        if len(got) != len(pairs):
            raise Unavailable("The sentence model answered %d scores for %d pairs." % (len(got), len(pairs)))
        return [float(x) for x in got]

    def links(self, items, layer):
        items = [{"a": str(it["a"]), "b": str(it["b"]),
                  "a_spans": [[[int(s), int(e)] for s, e in g] for g in it["a_spans"]],
                  "b_spans": [[[int(s), int(e)] for s, e in g] for g in it["b_spans"]]} for it in items]
        if not items:
            return []
        got = self._ask({"op": "links", "items": items, "layer": int(layer)}, len(items))["links"]
        return [[[int(i), int(j), float(s)] for i, j, s in one] for one in got]

    def close(self):
        if self._open:
            self._open = False
            self._g.end_use()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False
