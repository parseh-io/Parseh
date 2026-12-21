# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree of tests/words_guess_page.mjs (a0.8.5, the seven points, part C): tests/words_translit_harness.py's
Persian pair, its pack given what a pack of rules 6 built with the analyzer holds --
  - the parse's ezafe on کار in «با این کار احساس می‌کنم کنارت هستم.» (the `ezafe` table): the line says kār-e, a
    guess, only its -e drawn as one;
  - احساس studied whole, then split by part of speech: "feeling" (a noun, the sentence's, keeping the schedule) and
    "sense" (a verb, new), so the card says "noun";
  - the line's counts (meta `line_words`, one sentence with a gap in `reading`): the pair page says the share of words.

    python3 tests/words_guess_harness.py build|serve <tmp> [port]"""
import json
import os
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "lib"))
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402
import words_translit_harness as T                           # noqa: E402

KAR_END = T.SENT.index("کار") + len("کار")


def build(tmp):
    T.build(tmp)
    import wordgen
    import wordpack
    import wordstore
    c = sqlite3.connect(wordpack.path_for("fa", "en"))
    c.execute("CREATE TABLE IF NOT EXISTS ezafe (src_h INTEGER NOT NULL, at INTEGER NOT NULL)")
    c.execute("INSERT INTO ezafe VALUES (?, ?)", (wordgen.sentence_hash(T.SENT), KAR_END))
    # احساس: a noun and a verb, apart (the pack's split, its meanings' entries)
    c.execute("UPDATE trans SET split = 1 WHERE key = 'احساس'")
    c.execute("INSERT INTO trans (key, trans, shown, n, dict_sense, split) VALUES ('احساس', 'sens', 'sense', 0, -1, 1)")
    c.execute("CREATE TABLE IF NOT EXISTS meaning (key TEXT NOT NULL, trans TEXT NOT NULL, entry INTEGER NOT NULL "
              "DEFAULT -1, line INTEGER NOT NULL DEFAULT -1, via TEXT NOT NULL DEFAULT '', unit TEXT NOT NULL DEFAULT "
              "'', kind TEXT NOT NULL DEFAULT '')")
    c.execute("CREATE TABLE IF NOT EXISTS dentry (key TEXT NOT NULL, entry INTEGER NOT NULL, nth INTEGER NOT NULL, "
              "head TEXT NOT NULL, sound TEXT NOT NULL DEFAULT '', pos TEXT NOT NULL DEFAULT '', parts TEXT NOT NULL "
              "DEFAULT '', lines TEXT NOT NULL DEFAULT '[]', said TEXT NOT NULL DEFAULT '', words TEXT NOT NULL "
              "DEFAULT '[]')")
    c.execute("DELETE FROM meaning WHERE key = 'احساس'")
    c.executemany("INSERT INTO meaning (key, trans, entry) VALUES ('احساس', ?, ?)", [("feeling", 801), ("sens", 802)])
    c.executemany("INSERT INTO dentry (key, entry, nth, head, sound, pos) VALUES ('احساس', ?, ?, 'احساس', 'ehsās', ?)",
                  [(801, 0, "noun"), (802, 1, "verb")])
    # the line's counts: one sentence with a gap, 46 words of 1,000
    c.execute("CREATE TABLE IF NOT EXISTS reading (src_h INTEGER NOT NULL, at INTEGER NOT NULL, len INTEGER NOT NULL, "
              "sound TEXT NOT NULL DEFAULT '')")
    c.execute("INSERT INTO reading VALUES (?, 0, 2, '')", (wordgen.sentence_hash("گربه نان"),))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('line_words', ?)", (json.dumps({"words": 1000, "gaps": 46}),))
    c.commit()
    c.close()
    # احساس STUDIED WHOLE, its answers on "feeling", due now: the pack's split by part of speech (a0.8.5, the owner's
    # rule) leaves its schedule to the noun, the verb starting as new -- so the card asked is the noun's
    old = "2026-01-10T09:00:00+00:00"
    sched = Path(wordstore.pair_dir("fa", "en")) / "schedule"
    sched.mkdir(parents=True, exist_ok=True)
    (sched / wordstore.file_of("احساس")).write_text(json.dumps({
        "head": "احساس", "trans": "", "level": 1, "rank": 50, "introduced": old,
        "state": {"state": "review", "due": "2026-02-01T09:00:00+00:00", "step": 0, "interval": 20, "ease": 2.5,
                  "reps": 3, "lapses": 0, "last_review": old},
        "history": [{"at": old, "rating": "good", "result": "right", "before": "review", "form": 2, "ref": "",
                     "trans": "feeling"}]}, ensure_ascii=False), encoding="utf-8")

if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "build":
        words_harness.point(tmp)
        build(tmp)
    else:
        import analyzer
        analyzer.available = lambda *_a, **_k: False
        words_harness.serve_it(tmp, int(sys.argv[3]))
    sys.exit(0)
