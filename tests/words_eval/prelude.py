# SPDX-License-Identifier: GPL-3.0-or-later
"""Fetch into a throwaway data tree what the Words evaluation builds from, as Settings would on a computer.

    cd <tree> && python3 <checkout>/tests/words_eval/prelude.py [--what wordnet,arasaac,dict,freq,corpus]
                                                                [--pairs fr-en,...] [--dicts fa,it,...]

<tree> needs a lib/ (tests/words_eval/tree.py copies one) and gets corpus/, dict/, mt/, arasaac/.  Every
step says ok or FAILED and goes on.  Nothing outside <tree> is written (lib/ finds its tree by its own path).
"""
import argparse
import os
import sys
import time
import traceback

PAIRS = "fr-en de-en es-en ca-en tr-en ar-en hi-en zh-en it-en ja-en fa-en en-it en-de en-ja en-fa".split()
ap = argparse.ArgumentParser()
ap.add_argument("--what", default="wordnet,arasaac,dict,freq,corpus")
ap.add_argument("--pairs", default=",".join(PAIRS))
ap.add_argument("--dicts", default="")
a = ap.parse_args()
sys.path.insert(0, os.path.join(os.getcwd(), "lib"))
import getarasaac as ga   # noqa: E402
import getcorpus          # noqa: E402
import getdict            # noqa: E402
import getfreq            # noqa: E402
import getsyn             # noqa: E402

what = set(a.what.split(","))
pairs = [p.split("-") for p in a.pairs.split(",") if p]
q = lambda *x, **k: None


def step(name, f):
    t = time.time()
    try:
        f()
        print("%s ok %.0fs" % (name, time.time() - t), flush=True)
    except BaseException:
        print("%s FAILED %s" % (name, traceback.format_exc()[-400:]), flush=True)


if "wordnet" in what:
    step("wordnet", lambda: getsyn.get(say=q, force=True))
if "arasaac" in what:
    for loc in sorted({c for c, g in pairs} | {g for c, g in pairs}):
        def one(loc=loc):
            w, _f, _n = ga._fetch_words(loc, q, None, None)
            ga._write_json(ga.index_path(loc), {"format": ga.ARASAAC_FORMAT, "locale": loc,
                                                "fetched": time.strftime("%Y-%m-%d"),
                                                "words": {str(k): v for k, v in w.items()}})
        step("arasaac %s" % loc, one)
if "dict" in what:
    for code in (a.dicts.split(",") if a.dicts else sorted({c for c, g in pairs} | {g for c, g in pairs})):
        step("dict %s" % code, lambda code=code: getdict.build(code, say=q))
if "freq" in what:
    for code in sorted({c for c, g in pairs} | {g for c, g in pairs}):
        step("freq %s" % code, lambda code=code: getfreq.build(code, say=q))
if "corpus" in what:
    for c, g in pairs:
        step("corpus %s-%s" % (c, g), lambda c=c, g=g: getcorpus.build(c, g, say=q))
