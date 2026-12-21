#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_sounds_page.mjs drives (a0.8.5, more Persian sounds): tests/words_translit_harness.py's tree,
its sentence written again with ادوارد, a name Parseh's dictionary does not hold, in it, and a small KaamelDict built
by lib/soundlist.py from a CSV in the list's own format (nothing fetched): ادوارد edvārd, مهر mehr or mohr.  The pair's
own words: the sentence's احساس, studied, and مهر -- in the dictionary with a meaning and no sound -- a word of the
pack in the schedule, so the Words list has its row and its page "In the dictionary".

    python3 tests/words_sounds_harness.py build <tmp>
    python3 tests/words_sounds_harness.py serve <tmp> <port>

Never touches the checkout's words/, corpus/, dict/, books/, videos/ or config/ (words_harness.point)."""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402
import words_translit_harness as WT                          # noqa: E402

SENT = "با ادوارد احساس می‌کنم کنارت هستم."
CSV = "\n".join([
    "grapheme,phoneme,nodiff,POS,prob",
    'ادوارد,"[(\'?\', \'e\', \'d\', \'v\', \'A\', \'r\', \'d\')]",False,[],[]',
    'مهر,"[(\'m\', \'e\', \'h\', \'r\'), (\'m\', \'o\', \'h\', \'r\')]",False,"[\'NOUN\', \'NOUN\']",[]',
]) + "\n"


def build(tmp):
    WT.SENT = SENT
    # مهر: in the dictionary with a meaning and NO sound (the list gives it), a word of the pack; its pack entry as the
    # assembly writes it (wordpack.entry_rows: the sound from the list, whose in `dsound`)
    WT.DICT = WT.DICT + [("مهر", "", "noun", "seal; kindness", ())]
    import words_fixture
    real = words_fixture.make
    words_fixture.make = lambda path, lang, gloss, words, bands=None: real(
        path, lang, gloss, words + [words_fixture.W("مهر", 75, [("seal", "seal", 3)], gloss="seal")], bands)
    try:
        WT.build(tmp)
    finally:
        words_fixture.make = real
    import sqlite3
    import lookup
    import soundlist
    import wordpack
    import wordstore
    import words_dicts_fixture as WD
    eid = len(WT.DICT)
    assert lookup.entry_of("fa", "مهر") is not None
    c = sqlite3.connect(wordpack.path_for("fa", "en"))
    c.executescript(WD.SCHEMA + "CREATE TABLE IF NOT EXISTS dsound (key TEXT NOT NULL, entry INTEGER NOT NULL, "
                                "source TEXT NOT NULL);")
    c.execute("INSERT INTO dentry (key, entry, nth, head, sound, pos, parts, lines, said, words) "
              "VALUES ('مهر', ?, 0, 'مهر', 'mehr', 'noun', '', ?, 'en', '[]')",
              (eid, json.dumps([{"t": "seal", "tags": ""}, {"t": "kindness", "tags": ""}])))
    c.execute("INSERT INTO dsound VALUES ('مهر', ?, 'KaamelDict')", (eid,))
    c.execute("INSERT INTO meaning (key, trans, entry, line, via, unit, kind) VALUES ('مهر', 'seal', ?, 0, '', '', 'gloss')",
              (eid,))
    c.commit()
    c.close()
    with open(soundlist._download("fa.kaamel"), "w", encoding="utf-8") as fh:
        fh.write(CSV)
    soundlist.build("fa.kaamel", say=lambda *_: None)
    old = "2026-01-10T09:00:00+00:00"
    sched = Path(wordstore.pair_dir("fa", "en")) / "schedule"
    for key in ("مهر",):
        (sched / wordstore.file_of(key)).write_text(json.dumps({
            "head": key, "trans": "", "level": 1, "rank": 75, "introduced": old,
            "state": {"state": "review", "due": "2099-01-01T09:00:00+00:00", "step": 0, "interval": 40, "ease": 2.5,
                      "reps": 6, "lapses": 0, "last_review": old},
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
