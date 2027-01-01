# SPDX-License-Identifier: GPL-3.0-or-later
"""HOW A TAPPED WORD IS READ HERE (lib/readhere.py): what is said of each word of a sentence, from a line of sounds given by the test."""
from unittest import mock

import fn
from fn import test

W = lambda s, w, at, sound, sure="sure", alts=(), **k: dict({"at": at, "end": at + len(w), "w": w, "sound": sound, "sure": sure, "alts": [{"sound": a} for a in alts]}, **k)


def reading(words, analyzer=False):
    """The line answers `words`."""
    import glosssound
    return mock.patch.object(glosssound, "chunk_sounds", lambda *a, **k: {"words": [dict(w) for w in words], "levels": {"analyzer": analyzer}})


@test("the word in its sentence, and the one that is only the most likely with the others")
def _(t):
    import readhere
    s = "آن مرد مرد"
    with reading([W(s, "آن", 0, "ān"), W(s, "مرد", 3, "mard"), W(s, "مرد", 7, "mord", "likely", ["mard"])]):
        t.eq(readhere.rows("fa", s, s, ["آن", "مرد", "مرد"]), [{"sound": "ān"}, {"sound": "mard"}, {"sound": "mord", "likely": True, "alts": ["mard"]}], "the same word twice, each by its place")
        t.eq(readhere.rows("fa", "مرد", s, ["مرد"])[0], {"sound": "mard"}, "a chunk: placed in its sentence")
        t.eq(readhere.rows("fa", s, s, [[[3, 3], [7, 3]]])[0], {"sound": "mard mord", "likely": True}, "a compound: its words' sounds, no surer than the least sure")
        t.eq(readhere.word("fa", s, 7, 3)["sound"], "mord", "one word by its place, as the Words door asks")
        t.eq(readhere.rows("fa", s, s, ["نیست", 5, [[0, 2]], [["x", 2], [3, 3]]]), [None] * 4, "what is not there, or is no word, says nothing")


@test("a word no source has, read by its letters alone, is called a guess")
def _(t):
    import readhere
    s = "در خانه"
    with reading([W(s, "در", 0, "der", "guess", how="letters"), W(s, "خانه", 3, "xāne")]):
        t.eq(readhere.rows("fa", s, s, ["در", "خانه", [[0, 2], [3, 4]]]), [{"sound": "der", "likely": True, "guess": True}, {"sound": "xāne"}, {"sound": "der xāne", "likely": True, "guess": True}], "the word, and a compound it stands in")


@test("Arabic: an ending more is no other sound, and the article is written as the line leaves it")
def _(t):
    import readhere
    s = "كتب الولد الكتب"
    with reading([W(s, "كتب", 0, "kataba", "guess", ["kattaba", "kutub", "kutubun", "kutubu"]), W(s, "الولد", 4, "l-walad", "guess", ["al-waladu", "al-walada", "al-wuld"]),
                  W(s, "الكتب", 10, "l-kutub", "guess", ["al-kutubu", "al-kutuba"])]):
        t.eq(readhere.rows("ar", s, s, s.split()), [{"sound": "kataba", "likely": True, "alts": ["kattaba", "kutub"]}, {"sound": "l-walad", "likely": True, "alts": ["l-wuld"]}, {"sound": "l-kutub"}],
             "one in doubt only of its ending is not called a guess")


@test("no more than three others are named, and that there are more is said")
def _(t):
    import readhere
    with reading([W("x", "کرم", 0, "kerm", "likely", ["karam", "korom", "kerem", "karm"])]):
        t.eq(readhere.rows("fa", "کرم", "کرم", ["کرم"])[0], {"sound": "kerm", "likely": True, "alts": ["karam", "korom", "kerem"], "more": 1}, "three, and one more")


@test("English: IPA for the form tapped; a spelling said in two ways is the most likely one unless an analyzer chose")
def _(t):
    import ensound
    import readhere
    s, both = "I live", {"NOUN": "laɪv", "ADJ": "laɪv", "VERB": "lɪv"}
    line = [W(s, "I", 0, "aɪ", True, how="weak"), W(s, "live", 2, "lɪv", True, how="entry")]
    with mock.patch.object(ensound, "word", lambda w, upos=None, tag=None, lemma=None: (both.get(upos, ""), "entry")):
        with reading(line):
            t.eq(readhere.rows("en", s, s, ["I", "live"]), [{"sound": "aɪ"}, {"sound": "lɪv", "likely": True, "alts": ["laɪv"]}], "the words' own sounds")
        with reading(line, analyzer=True):
            t.eq(readhere.rows("en", s, s, ["live"]), [{"sound": "lɪv"}], "chosen: no other is offered")


@test("a language written without spaces: the words that make the row up, read together")
def _(t):
    import readhere
    s = "本を読んでいた"
    line = [{"w": w, "sound": r, "gap": False, "sure": "sure"} for w, r in (("本", "ほん"), ("を", ""), ("読んで", "よんで"), ("いた", ""))]
    with reading(line):
        t.eq(readhere.rows("ja", s, s, ["本", "を", "読んでいた", "んでい"]), [{"sound": "ほん"}, None, {"sound": "よんでいた"}, None], "found by their order; a kana word says nothing, half a word neither")


@test("a language with no such line is not asked")
def _(t):
    import glosssound
    import readhere
    with mock.patch.object(glosssound, "chunk_sounds", side_effect=AssertionError("asked")):
        t.eq([readhere.rows(c, "a b", "a b", ["a", "b"]) for c in ("it", "tr", "de")], [[None, None]] * 3, "nothing, and no work")
