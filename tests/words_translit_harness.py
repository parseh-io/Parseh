#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_translit_page.mjs drives (a0.8.5, TODOs/PROMPT-a0.8.5-words-transliteration.md B and C):
tests/words_harness.py's tree, its Persian dictionary made again with the owner's sentence's words -- کنار with the
four entries his dictionary has (kenār three times, konār the jujube tree) -- and its Persian pack made again with
that sentence, the word studied احساس (so کنارت, in the line, has another reading and a spoken form).  The Italian
pack is words_harness's: a Latin-script pair, no line and no switch.

    python3 tests/words_translit_harness.py build <tmp>
    python3 tests/words_translit_harness.py serve <tmp> <port>
    python3 tests/words_translit_harness.py device <tree>   (tests/app_words_line.mjs: what a device holds)

Never touches the checkout's words/, corpus/, dict/, books/, videos/ or config/ (words_harness.point); the analyzer is
reported not installed whatever the checkout holds."""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402

SENT = "با این کار احساس می‌کنم کنارت هستم."
DICT = [("کنار", "kenār", "noun", "side; edge; shore", ()),
        ("کنار", "kenār", "prep", "next to, besides", ()),
        ("کنار", "kenār", "adv", "aside", ()),
        ("کنار", "konār", "noun", "Ziziphus, the jujube tree", ()),
        ("با", "bā", "prep", "with", ()),
        ("این", "in", "det", "this", ()),
        ("کار", "kār", "noun", "work", ()),
        ("احساس", "ehsās", "noun", "feeling", ()),
        ("کردن", "kardan", "verb", "to do", (("می‌کنم", "present, first-person", "mi-konam"),)),
        ("هستن", "hastan", "verb", "to be", (("هستم", "present, first-person", "hastam"),))]


def build(tmp):
    words_harness.build(tmp)
    import lookup
    import wordpack
    from words_fixture import S, W, make
    os.remove(lookup.path_for("fa"))
    d = lookup.create(lookup.path_for("fa"))
    for eid, (head, sound, pos, sense, forms) in enumerate(DICT, 1):
        d.execute("INSERT INTO entry (id, headword, pos, sense, translit) VALUES (?,?,?,?,?)",
                  (eid, head, pos, sense, sound))
        d.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (head, eid, "", ""))
        for form, note, roman in forms:
            d.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (form, eid, note, roman))
    d.execute("INSERT INTO meta VALUES ('built', '2026-12-01')")
    d.commit()
    d.close()
    path = wordpack.path_for("fa", "en")
    os.remove(path)
    c = make(path, "fa", "en", [
        W("احساس", 50, [("feeling", "feeling", 3)], gloss="feeling", sents=[
            S(SENT, "This way I feel I am beside you.", "احساس", "feeling", "feel")]),
        W("گربه", 70, [("cat", "cat", 3)], gloss="cat"),
        W("موش", 80, [("mouse", "mouse", 3)], gloss="mouse"),
        W("نان", 90, [("bread", "bread", 3)], gloss="bread")])
    for k, v in (("corpus_built", "2026-11-01"), ("rules", str(wordpack.PACK_RULES))):
        c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, v))
    c.commit()
    c.close()
    # THE NEW WORD IS DRAWN (a0.8.5, at random): the pack's other words already met, each a review due far ahead, so
    # the one new word is the sentence's
    import json
    import wordstore
    old = "2026-01-10T09:00:00+00:00"
    sched = Path(wordstore.pair_dir("fa", "en")) / "schedule"
    sched.mkdir(parents=True, exist_ok=True)
    for key in ("گربه", "موش", "نان"):
        (sched / wordstore.file_of(key)).write_text(json.dumps({
            "head": key, "trans": "", "level": 1, "rank": 70, "introduced": old,
            "state": {"state": "review", "due": "2099-01-01T09:00:00+00:00", "step": 0, "interval": 40, "ease": 2.5,
                      "reps": 6, "lapses": 0, "last_review": old},
            "history": [{"at": old, "rating": "good", "result": "right", "before": "review", "form": 2, "ref": "",
                         "trans": ""}]}, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "build":
        words_harness.point(tmp)
        build(tmp)
    elif what == "device":
        # what a device holds for tests/app_words_line.mjs (a0.8.5, the seven points): the tree built beside it, and
        # of it the Persian pack, the Persian dictionary and the pair's words, as the computer's sync brings them
        import shutil
        import tempfile
        tmp.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=str(tmp.parent)) as scratch:
            scratch = Path(scratch)
            words_harness.point(scratch)
            build(scratch)
            for sub in ("corpus", "dict", "words"):
                (tmp / sub).mkdir(parents=True, exist_ok=True)
            shutil.copy2(scratch / "corpus" / "fa-en.words.db", tmp / "corpus" / "fa-en.words.db")
            shutil.copy2(scratch / "dict" / "fa.db", tmp / "dict" / "fa.db")
            shutil.copytree(scratch / "words" / "fa-en", tmp / "words" / "fa-en", dirs_exist_ok=True)
        print("{}")
    else:
        import analyzer
        analyzer.available = lambda *_a, **_k: False
        words_harness.serve_it(tmp, int(sys.argv[3]))
