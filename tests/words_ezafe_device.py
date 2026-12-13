#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The device tests/app_words_ezafe.mjs drives (a0.8.4, the Persian ezafe, A: the written signs): a device's tree
holding a REAL Persian-English practice pack and the REAL Persian dictionary, both copied read-only from an install
named by the caller (PARSEH_EZAFE_FROM, a Parseh tree: its corpus/fa-en.words.db and dict/fa.db), and no analyzer.
In the copy the word `حرف` is made the commonest (its rank 1, the others one further) and keeps only its sentence
whose ezafe is written (حرفِ, a kasra), so the study page opens on it; nothing else of the pack is changed.

    python3 tests/words_ezafe_device.py device <tree>

Never writes to the install it copies from."""
import os
import shutil
import sqlite3
import sys
from pathlib import Path

WORD = "حرف"
SENT = "این کلمه با حرفِ بزرگ شروع می‌کند."


def device(tree):
    src = Path(os.environ["PARSEH_EZAFE_FROM"])
    tree = Path(tree)
    (tree / "corpus").mkdir(parents=True, exist_ok=True)
    (tree / "dict").mkdir(parents=True, exist_ok=True)
    pack = tree / "corpus" / "fa-en.words.db"
    shutil.copyfile(src / "corpus" / "fa-en.words.db", pack)
    shutil.copyfile(src / "dict" / "fa.db", tree / "dict" / "fa.db")
    c = sqlite3.connect(pack)
    if not c.execute("SELECT 1 FROM sent WHERE key = ? AND src = ?", (WORD, SENT)).fetchone():
        raise SystemExit("the pack has not the sentence %r under %r" % (SENT, WORD))
    c.execute("DELETE FROM sent WHERE key = ? AND src != ?", (WORD, SENT))
    c.execute("UPDATE word SET rank = rank + 1")
    c.execute("UPDATE word SET rank = 1, level = 1, nsent = 1 WHERE key = ?", (WORD,))
    c.commit()
    c.close()
    print("{}")


if __name__ == "__main__":
    if sys.argv[1] == "device":
        device(sys.argv[2])
