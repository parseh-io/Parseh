# SPDX-License-Identifier: GPL-3.0-or-later
"""A made-up sentence model with the seam's shape (docs/words.md "The sentence model"): no PyTorch, no download.

    scorer = Fake(pin="fake-1", scores={(a, b): 0.2}, default=0.85, lexicon={"قهوه": "caffè"})
    wordpack.build("fa", "it", sentence_model=scorer)

`.score(pairs)` gives each pair its score from `scores` (else `default`, or `fn(a, b)` where given), rounded to 4
decimals.  `.links(items, layer)` links the groups whose texts (a group's spans' slices joined by a space) the
`lexicon` names as translations of each other, case folded: one link a group at most, the first that fits, both
ways (as the model's "argmax" gives a pair that chooses each other).  Every call is recorded (`calls`).

Also a module the seam's PARSEH_SENTMODEL_FAKE names: status(), knows(), open() read the JSON file that
PARSEH_SENTMODEL_FAKE_DATA names ({"pin", "default", "scores": [[a, b, s]], "lexicon", "unknown": [codes]}).
"""
import builtins
import json
import os


class Fake:
    def __init__(self, pin="fake-1", scores=None, default=0.85, lexicon=None, fn=None, unknown=()):
        self.pin, self.scores, self.default = pin, dict(scores or {}), default
        self.lexicon = {k.casefold(): v.casefold() for k, v in (lexicon or {}).items()}
        self.fn, self.unknown = fn, set(unknown)
        self.calls = {"score": [], "links": []}
        self.closed = False

    def score(self, pairs):
        self.calls["score"].append(list(pairs))
        out = []
        for a, b in pairs:
            s = self.scores.get((a, b))
            if s is None:
                s = self.fn(a, b) if self.fn else self.default
            out.append(round(float(s), 4))
        return out

    @staticmethod
    def _texts(text, groups):
        return [" ".join(text[s:e] for s, e in g).casefold() for g in groups]

    def links(self, items, layer):
        self.calls["links"].append((list(items), layer))
        out = []
        for it in items:
            ta, tb = self._texts(it["a"], it["a_spans"]), self._texts(it["b"], it["b_spans"])
            got, used = [], set()
            for i, x in enumerate(ta):
                want = self.lexicon.get(x)
                if not want:
                    continue
                j = next((j for j, y in enumerate(tb) if y == want and j not in used), None)
                if j is not None:
                    used.add(j)
                    got.append([i, j, 0.9])
            out.append(got)
        return out

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        self.close()


def _data():
    p = os.environ.get("PARSEH_SENTMODEL_FAKE_DATA")
    if not p or not os.path.isfile(p):
        return {}
    with builtins.open(p, encoding="utf-8") as f:
        return json.load(f)


def status():
    d = _data()
    return {"installed": True, "pin": d.get("pin", "fake-1")}


def knows(code):
    return code not in set(_data().get("unknown") or ())


def open():                                      # noqa: A001 -- the seam's name
    d = _data()
    return Fake(pin=d.get("pin", "fake-1"), default=d.get("default", 0.85),
                scores={(a, b): s for a, b, s in d.get("scores") or ()}, lexicon=d.get("lexicon") or {},
                unknown=d.get("unknown") or ())
