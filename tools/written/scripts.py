# SPDX-License-Identifier: GPL-3.0-or-later
"""A Chinese head in its two scripts, as the written database pairs them (lib/letters.py variants("zh", word)):
    of(word) -> {"scripts": {"traditional", "simplified"}}   the other script's spelling is sure: exactly one candidate
                                                            of that script carries no label (the resolver's depth 1)
                {"scripts_guess": [spelling, ...]}          only labelled candidates ("one of several": 发 is 發 or 髮;
                                                            "unconfirmed"), or several unlabelled: shown to the writer
                                                            as a guess, never as the head's other spelling
                {}                                          the same in both scripts, or nothing known
A candidate still half in the other script (關係 -> 關系 beside 关系) is not the word's other spelling: left out.
    scripts.py <word> ...        print what it says"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import letters  # noqa: E402
import lookup  # noqa: E402
lookup.DICT_DIR = common.DICT_DIR
LABELS = ("one of several", "unconfirmed")
_TABLE = []


def _simp(word):
    if not _TABLE:
        with open(os.path.join(common.LIB, "lang", "zh.simplified.json"), encoding="utf-8") as f:
            _TABLE.append(next(v for v in json.load(f).values() if isinstance(v, dict) and len(v) > 100))
    return "".join(_TABLE[0].get(ch, ch) for ch in word)


def side_of(word, v):
    """Which script's spelling of `word` v is, "traditional" or "simplified": by Unihan, character by character; None
    where the changed characters do not all go one way (a variant within one script, or half changed)."""
    t = letters._unihan_table()
    pairs = [(a, b) for a, b in zip(word, v) if a != b]
    for side in ("simplified", "traditional"):
        other = "traditional" if side == "simplified" else "simplified"
        if all(b in (t[side].get(a) or ()) or a in (t[other].get(b) or ()) for a, b in pairs):
            return side if side == "traditional" or _simp(v) == v else None
    return None


def of(word):
    """See the module.  A word the table can simplify is looked for in simplified spelling, any other in traditional,
    or (看著: the table leaves it) in the one its single sure candidate is."""
    sure, guess = {}, []
    for v, why in letters.variants("zh", word):
        side = side_of(word, v) if len(v) == len(word) else None
        if side is None or (_simp(word) != word and side == "traditional"):
            continue
        if any(x in why for x in LABELS):
            guess.append(v)
        else:
            sure.setdefault(side, []).append(v)
    if len(sure) == 1 and len(next(iter(sure.values()))) == 1:
        side, (v,) = next(iter(sure.items()))
        return {"scripts": {"traditional": v, "simplified": word} if side == "traditional"
                else {"traditional": word, "simplified": v}}
    guess = list(dict.fromkeys([v for vs in sure.values() for v in vs] + guess))
    return {"scripts_guess": guess[:4]} if guess else {}


if __name__ == "__main__":
    for w in sys.argv[1:]:
        print(w, json.dumps(of(w), ensure_ascii=False))
