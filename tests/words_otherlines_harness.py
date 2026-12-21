#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_otherlines_page.mjs and tests/app_words_otherlines.mjs drive (a0.8.5, the seven points, the
line in Hindi, Chinese and Japanese, the page part, TODOs/PROMPT-a0.8.5-seven-line-hi-zh-ja.md): tests/words_harness.py's
tree with three packs and a small Hindi dictionary:

  hi-en  «मेरा दोस्त कंप्यूटर पर काम करता है।»: कंप्यूटर is not in the dictionary, read by its letters (a guess)
  zh-en  «我的朋友在這兒等了一會兒。»: traditional, read through its simplified twin; 朋友 péngyou (a neutral
         tone), 這兒 zhèr and 一會兒 yīhuìr (erhua)
  ja-en  «娘はスペイン語の先生で、子供が三人いて、一晩中起きていた。»: katakana kept (スペインご), a counter (三人
         さんにん), a numeral left unread (一|晩中)

    python3 tests/words_otherlines_harness.py build|serve <tmp> [port]
    python3 tests/words_otherlines_harness.py device <tree>

Never touches the checkout's words/, corpus/, dict/, books/, videos/ or config/ (words_harness.point)."""
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402

PAIRS = {
    "hi": ("मेरा दोस्त कंप्यूटर पर काम करता है।", "My friend works on the computer.", "काम", "work",
           (("काम", 50, "work"), ("किताब", 60, "book"), ("पानी", 70, "water"), ("घर", 80, "house"))),
    "zh": ("我的朋友在這兒等了一會兒。", "My friend waited here for a while.", "等", "wait",
           (("等", 50, "wait"), ("書", 60, "book"), ("水", 70, "water"), ("貓", 80, "cat"))),
    "ja": ("娘はスペイン語の先生で、子供が三人いて、一晩中起きていた。",
           "My daughter teaches Spanish, has three children and stayed up all night.", "娘", "daughter",
           (("娘", 50, "daughter"), ("本", 60, "book"), ("水", 70, "water"), ("猫", 80, "cat"))),
}
HI_DICT = [("मेरा", "merā", "pron", "my", ()), ("दोस्त", "dost", "noun", "friend", ()),
           ("पर", "par", "postp", "on", ()), ("काम", "kām", "noun", "work", ()),
           ("करना", "karnā", "verb", "to do", (("करता", "imperfective participle, masculine", "kartā"),)),
           ("है", "hai", "verb", "is", ())]


def build(tmp):
    words_harness.build(tmp)
    import lookup
    import wordpack
    import wordstore
    from words_fixture import S, W, make
    p = lookup.path_for("hi")
    if os.path.exists(p):
        os.remove(p)
    d = lookup.create(p)
    for eid, (head, sound, pos, sense, forms) in enumerate(HI_DICT, 1):
        d.execute("INSERT INTO entry (id, headword, pos, sense, translit) VALUES (?,?,?,?,?)",
                  (eid, head, pos, sense, sound))
        d.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (head, eid, "", ""))
        for form, note, roman in forms:
            d.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (form, eid, note, roman))
    d.execute("INSERT INTO meta VALUES ('built', '2026-12-01')")
    d.commit()
    d.close()
    old = "2026-01-10T09:00:00+00:00"
    for code, (src, dst, key, trans, words) in PAIRS.items():
        path = wordpack.path_for(code, "en")
        if os.path.exists(path):
            os.remove(path)
        c = make(path, code, "en", [W(k, rank, [(g, g, 3)], gloss=g,
                                      sents=[S(src, dst, key, trans, trans)] if k == key else ())
                                    for k, rank, g in words])
        for k, v in (("corpus_built", "2026-11-01"), ("rules", str(wordpack.PACK_RULES))):
            c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, v))
        c.commit()
        c.close()
        sched = Path(wordstore.pair_dir(code, "en")) / "schedule"
        sched.mkdir(parents=True, exist_ok=True)
        for k, _r, _g in words[1:]:
            (sched / wordstore.file_of(k)).write_text(json.dumps({
                "head": k, "trans": "", "level": 1, "rank": 70, "introduced": old,
                "state": {"state": "review", "due": "2099-01-01T09:00:00+00:00", "step": 0, "interval": 40,
                          "ease": 2.5, "reps": 6, "lapses": 0, "last_review": old},
                "history": [{"at": old, "rating": "good", "result": "right", "before": "review", "form": 2, "ref": "",
                             "trans": ""}]}, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "build":
        words_harness.point(tmp)
        build(tmp)
    elif what == "device":
        import shutil
        import tempfile
        tmp.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=str(tmp.parent)) as scratch:
            scratch = Path(scratch)
            words_harness.point(scratch)
            build(scratch)
            for sub in ("corpus", "dict", "words"):
                (tmp / sub).mkdir(parents=True, exist_ok=True)
            for code in PAIRS:
                shutil.copy2(scratch / "corpus" / ("%s-en.words.db" % code), tmp / "corpus" / ("%s-en.words.db" % code))
                shutil.copytree(scratch / "words" / ("%s-en" % code), tmp / "words" / ("%s-en" % code),
                                dirs_exist_ok=True)
            shutil.copy2(scratch / "dict" / "hi.db", tmp / "dict" / "hi.db")
        print("{}")
    else:
        words_harness.serve_it(tmp, int(sys.argv[3]))
