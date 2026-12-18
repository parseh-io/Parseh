#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_readings_page.mjs drives (a0.8.3, the owner's answers of 2026-12-11, workstream A: the
transliteration line reads more words): tests/words_harness.py's tree, its Persian pack made again with one sentence
whose line has a word the pack's `reading` reads (بسیار, `besyār`, as the analyzer would have at assembly) and a word
nobody reads (زیبا: one gap, with its title), and an Arabic pack built without the analyzer, whose pair page says how
many of its sentences keep a gap and the way to the analyzer.

    python3 tests/words_readings_harness.py build <tmp>
    python3 tests/words_readings_harness.py serve <tmp> <port>

Never touches the checkout's words/, corpus/, dict/, books/, videos/ or config/ (words_harness.point); the analyzer is
reported not installed whatever the checkout holds."""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402

FA_SENT = "سگ من بسیار در خانه زیبا خواب است."
AR_SENT = "القط نائم في البيت."


def build(tmp):
    words_harness.build(tmp)
    import wordpack
    from words_fixture import S, W, make
    path = wordpack.path_for("fa", "en")
    os.remove(path)
    c = make(path, "fa", "en", [
        W("سگ", 50, [("dog", "dog", 3)], gloss="dog", sents=[S(FA_SENT, "My dog is asleep at the lovely house.",
                                                              "سگ", "dog", "dog")]),
        W("گربه", 70, [("cat", "cat", 3)], gloss="cat"),
        W("موش", 80, [("mouse", "mouse", 3)], gloss="mouse"),
        W("نان", 90, [("bread", "bread", 3)], gloss="bread")])
    import wordgen
    h = wordgen.sentence_hash(FA_SENT)
    c.executemany("INSERT INTO reading VALUES (?,?,?,?)", [
        (h, FA_SENT.index("بسیار"), len("بسیار"), "besyār"),
        (h, FA_SENT.index("زیبا"), len("زیبا"), "")])
    for k, v in (("corpus_built", "2026-11-01"), ("rules", str(wordpack.PACK_RULES))):
        c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, v))
    c.commit()
    c.close()
    c = make(wordpack.path_for("ar", "en"), "ar", "en", [
        W("قط", 50, [("cat", "cat", 3)], gloss="cat", forms=("القط",), sents=[
            S(AR_SENT, "The cat is asleep in the house.", "القط", "cat", "cat")]),
        W("كلب", 60, [("dog", "dog", 3)], gloss="dog"),
        W("فأر", 70, [("mouse", "mouse", 3)], gloss="mouse"),
        W("خبز", 80, [("bread", "bread", 3)], gloss="bread")])
    c.execute("INSERT INTO reading VALUES (?,?,?,?)", (wordgen.sentence_hash(AR_SENT), AR_SENT.index("نائم"),
                                                       len("نائم"), ""))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('rules', ?)", (str(wordpack.PACK_RULES),))
    c.commit()
    c.close()
    # THE NEW WORD IS DRAWN (a0.8.5, at random): each pair's other words already met, a review due far ahead, so the
    # one new word is the sentence's
    met(("fa", "en", ("گربه", "موش", "نان")), ("ar", "en", ("كلب", "فأر", "خبز")))


def met(*pairs):
    import json
    import wordstore
    old = "2026-01-10T09:00:00+00:00"
    for code, gloss, keys in pairs:
        sched = Path(wordstore.pair_dir(code, gloss)) / "schedule"
        sched.mkdir(parents=True, exist_ok=True)
        for key in keys:
            (sched / wordstore.file_of(key)).write_text(json.dumps({
                "head": key, "trans": "", "level": 1, "rank": 70, "introduced": old,
                "state": {"state": "review", "due": "2099-01-01T09:00:00+00:00", "step": 0, "interval": 40,
                          "ease": 2.5, "reps": 6, "lapses": 0, "last_review": old},
                "history": [{"at": old, "rating": "good", "result": "right", "before": "review", "form": 2, "ref": "",
                             "trans": ""}]}, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "build":
        words_harness.point(tmp)
        build(tmp)
    else:
        import analyzer
        analyzer.available = lambda *_a, **_k: False
        words_harness.serve_it(tmp, int(sys.argv[3]))
