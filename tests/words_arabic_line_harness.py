#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/smart/page/languages-arabic-line.mjs and tests/app_words_arabic_line.mjs drive (a0.8.5, the seven points,
the Arabic line's page part, TODOs/PROMPT-a0.8.5-seven-line-arabic.md): tests/words_harness.py's tree with an
Arabic dictionary and an Arabic-English pack built WITHOUT the analyzer, one sentence holding a verb whose person
nothing in it says (كتبت: katabtu, katabta, katabat), a name the dictionary does not know read from the English (كريمو,
Karimo) and a word with other readings; then, `choose`, the analyzer's choices given to that sentence as a pack
built with it holds them (the `choice` table), so the line says the full form of a word in its sheet and the page no
longer says how a line drawn without the analyzer reads.

    python3 tests/words_arabic_line_harness.py build|serve|choose <tmp> [port]
    python3 tests/words_arabic_line_harness.py device <tree>

Never touches the checkout's words/, corpus/, dict/, books/, videos/ or config/ (words_harness.point); the analyzer is
reported not installed whatever the checkout holds."""
import json
import os
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402

SENT = "كتبت رسالة طويلة إلى كريمو في المساء."
DST = "A long letter to Karimo in the evening."
DICT = [("كتب", "kataba", "verb", "to write", (("كتبت", "past, first-person singular", "katabtu"),
                                               ("كتبت", "past, second-person masculine singular", "katabta"),
                                               ("كتبت", "past, third-person feminine singular", "katabat"))),
        ("كتب", "kutub", "noun", "books", ()),
        ("رسالة", "risāla", "noun", "letter, message", ()),
        ("طويل", "ṭawīl", "adj", "long", (("طويلة", "feminine", "ṭawīla"),)),
        ("إلى", "ilā", "prep", "to", ()),
        ("في", "fī", "prep", "in", ()),
        ("مساء", "masāʾ", "noun", "evening", (("المساء", "definite", "al-masāʾ"),))]
WORDS = (("رسالة", 50, "letter"), ("كتاب", 60, "book"), ("قط", 70, "cat"), ("خبز", 80, "bread"))


def build(tmp):
    words_harness.build(tmp)
    import lookup
    import wordpack
    from words_fixture import S, W, make
    p = lookup.path_for("ar")
    if os.path.exists(p):
        os.remove(p)
    d = lookup.create(p)
    for eid, (head, sound, pos, sense, forms) in enumerate(DICT, 1):
        d.execute("INSERT INTO entry (id, headword, pos, sense, translit) VALUES (?,?,?,?,?)",
                  (eid, head, pos, sense, sound))
        d.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (head, eid, "", ""))
        for form, note, roman in forms:
            d.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (form, eid, note, roman))
    d.execute("INSERT INTO meta VALUES ('built', '2026-12-01')")
    d.commit()
    d.close()
    path = wordpack.path_for("ar", "en")
    if os.path.exists(path):
        os.remove(path)
    c = make(path, "ar", "en", [
        W(k, rank, [(g, g, 3)], gloss=g, sents=[S(SENT, DST, "رسالة", "letter", "letter")] if k == "رسالة" else ())
        for k, rank, g in WORDS])
    for k, v in (("corpus_built", "2026-11-01"), ("rules", str(wordpack.PACK_RULES))):
        c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, v))
    c.commit()
    c.close()
    import wordstore
    old = "2026-01-10T09:00:00+00:00"
    sched = Path(wordstore.pair_dir("ar", "en")) / "schedule"
    sched.mkdir(parents=True, exist_ok=True)
    for key, _r, _g in WORDS[1:]:
        (sched / wordstore.file_of(key)).write_text(json.dumps({
            "head": key, "trans": "", "level": 1, "rank": 70, "introduced": old,
            "state": {"state": "review", "due": "2099-01-01T09:00:00+00:00", "step": 0, "interval": 40, "ease": 2.5,
                      "reps": 6, "lapses": 0, "last_review": old},
            "history": [{"at": old, "rating": "good", "result": "right", "before": "review", "form": 2, "ref": "",
                         "trans": ""}]}, ensure_ascii=False), encoding="utf-8")


def choose(tmp):
    """The analyzer's choices for the sentence, as a pack assembled with it holds them: تكتب read as she writes, its
    full form taktubu, the line's sound taktub at the pause of the word (wordpack choices)."""
    import wordgen
    import wordpack
    c = sqlite3.connect(wordpack.path_for("ar", "en"))
    cols = [r[1] for r in c.execute("PRAGMA table_info(choice)")]
    h = wordgen.sentence_hash(SENT)
    row = {"src_h": h, "at": SENT.index("طويلة"), "sound": "ṭawīla", "how": "analyzer", "pos": "adj",
           "full": "ṭawīlatun", "len": len("طويلة")}
    c.execute("INSERT INTO choice (%s) VALUES (%s)" % (", ".join(k for k in cols if k in row),
                                                       ", ".join("?" for k in cols if k in row)),
              [row[k] for k in cols if k in row])
    c.commit()
    c.close()


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "build":
        words_harness.point(tmp)
        build(tmp)
    elif what == "choose":
        words_harness.point(tmp)
        choose(tmp)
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
            shutil.copy2(scratch / "corpus" / "ar-en.words.db", tmp / "corpus" / "ar-en.words.db")
            shutil.copy2(scratch / "dict" / "ar.db", tmp / "dict" / "ar.db")
            shutil.copytree(scratch / "words" / "ar-en", tmp / "words" / "ar-en", dirs_exist_ok=True)
        print("{}")
    else:
        import analyzer
        analyzer.available = lambda *_a, **_k: False
        words_harness.serve_it(tmp, int(sys.argv[3]))
