# SPDX-License-Identifier: GPL-3.0-or-later
"""The Persian pack's analyzer pass, with the real analyzer (journey/words-analyzer.mjs starts it).  Internal: under tests/.

    python3 tests/smart/journey/words-analyzer_real.py <kept> <tree>

a0.8.5 was released with every Persian build failing on a computer with the analyzer, with the bare word 'at': the pass
that keeps the analyzer's choices (wordpack._Builder._choices_by_parse) read the place of every sound "chosen by the
sentence", and the spoken ending («خونه تون» xune-tun) is one with no place of its own.  No test could see it: with no
analyzer the pass is never reached, and it had been proved with a parse written by hand.  So here the analyzer's own
reading of the sentence goes through wordgen.parse_of into the pass, as in the build.  <kept> is only read: its folders
are reached through links in <tree>.  Said on the last line, as JSON: [{name, ok, seen}, ...]."""
import json
import os
import sys
from pathlib import Path

HERE, KEPT, TREE = Path(__file__).resolve().parents[1], Path(sys.argv[1]).resolve(), Path(sys.argv[2])
sys.path.insert(0, str(HERE))
import door                                                    # noqa: E402
door.paths()
SPOKEN = ("خونه تون", "خانه تون درست", "این خونه تون")


def main():
    if not (KEPT / "analysis" / "models").is_dir() or not (KEPT / "dict" / "fa.db").is_file():
        print("not tried: no Persian analyzer and dictionary in %s" % KEPT)
        return []
    import getanalysis
    import lookup
    for name in ("analysis", "dict"):
        os.symlink(KEPT / name, TREE / name)
    lookup.DICT_DIR, getanalysis.FOLDER = str(TREE / "dict"), str(TREE / "analysis")
    import analyzer
    import wordgen
    import wordpack
    if not analyzer.available("fa"):
        print("not tried: the analyzer of %s has no Persian" % KEPT)
        return []
    said, ending, kept = [], [], []
    for text in SPOKEN:
        res = analyzer.analyze("fa", text)
        said.append((text, res.ok))
        parse = wordgen.parse_of(res)
        toks = wordgen.sentence_tokens("fa", text, parse=parse)
        ending.append((text, any(len(x) > 4 and x[4] and x[4].get("how") == "sentence" and "at" not in x[4] for x in toks), toks))
        got = wordpack._Builder._choices_by_parse("fa", text, parse)
        kept.append((text, got, all(0 <= a < b <= len(text) and c["sound"] for (a, b), c in got.items()), any("تون" in text[a:b] for a, b in got)))
    return [{"name": n, "ok": v, "seen": None if v else repr(s)[:900]} for n, v, s in (
        ("the analyzer reads each sentence", all(ok for _t, ok in said), said),
        ("each has its spoken ending, a sound the sentence chose with no place of its own", all(e for _t, e, _k in ending), ending),
        ("the pass keeps a sound and a place inside the sentence for each choice", all(k[2] for k in kept), kept),
        ("and no choice for the spoken ending", not any(k[3] for k in kept), kept))]


print("\n" + json.dumps(main(), ensure_ascii=False))
