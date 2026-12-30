# SPDX-License-Identifier: GPL-3.0-or-later
"""The stand-in for glossing.gloss_units that tests/glossjob_harness.py takes (--fake).  The checks that stood here are
tests/smart/fn/glosses-job.py; this file goes with the harness's last user."""
import threading


class FakeSeam(object):
    """glossing.gloss_units as the contract has it, answering a made-up gloss for every chunk to do.  `gate`, when
    set, is waited on before each sentence, so a test can hold the job in the middle of a batch."""

    def __init__(self):
        self.calls = []
        self.times = {}
        self.gate = None
        self.seen = threading.Event()

    def __call__(self, code, gloss, units, variety=None, context=None, say=None, cancel=None, levels=None):
        out = []
        self.calls.append([u["key"] for u in units])
        for n, u in enumerate(units):
            if cancel is not None and cancel():
                break
            if self.gate is not None:
                self.seen.set()
                self.gate.wait(10)
                if cancel is not None and cancel():
                    break
            chunks = []
            # a sentence glossed a second time gets a second version, so a re-gloss has something to replace
            again = self.times.get(u["key"], 0)
            self.times[u["key"]] = again + 1
            mark = "" if not again else "#%d" % (again + 1)
            for c in u["chunks"]:
                d = {"j": c["j"], "fa": c["fa"]}
                if c["todo"]:
                    d.update(tr="t-%s-%d%s" % (u["key"], c["j"], mark), voc="",
                             en="e-%s-%d%s" % (u["key"], c["j"], mark),
                             evidence={"v": 1, "level": ["dictionary"], "words": [0], "en": {"from": "composed"},
                                       "weak": True})
                chunks.append(d)
            out.append({"key": u["key"], "address": u["address"], "chunks": chunks,
                        "words": [{"span": [0, 1], "lemma": "x", "voc": "\\dw{x}{x} x", "how": "the first sense"}]})
            if say is not None:
                say(n + 1, len(units))
        return out
