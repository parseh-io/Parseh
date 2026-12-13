#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The toolbox tests/words_list.mjs drives (a0.8.4, Your words): tests/words_harness.py's tree (the REAL hub over a
temporary tree, every store of config/ pointed at it), with

  * the ITALIAN-ENGLISH fixture pack grown by 420 made-up words (`parola000` ... with meanings "meaning 000" ...,
    four levels, two topics), and SCHEDULES MADE BY A SCRIPT (studied(): no person answered them) for 330 of them,
    in every stage -- learning, young, mature -- with their dues from today to months ahead, 12 added by hand and
    waiting, and a placement marker below which the commonest words count as known;
  * the PERSIAN-ENGLISH fixture pack with a few words studied (right to left, a word with the zero-width
    non-joiner), and its dictionary's sounds (words_harness).

With WORDLIST_PACK=<a practice pack file> WORDLIST_PAIR=<code-gloss> (driving by hand with a REAL pack, copied into
the tree, never read where it lies): that pack instead, its commonest 400 words given schedules by the same script.

    python3 tests/words_list_harness.py build <tmp>
    python3 tests/words_list_harness.py serve <tmp> <port>
    python3 tests/words_list_harness.py pack <pack file>      (the Italian fixture pack grown by the 420 words)
    python3 tests/words_list_harness.py studied <words dir> <pack file> <code> <gloss> <n>   (the device's tree)

Never touches the checkout's words/, corpus/, dict/ or config/.
"""
import json
import os
import random
import shutil
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                           # noqa: E402  (puts lib/ on the path)

NOW = datetime.now(timezone.utc).astimezone()


def extra_words():
    import words_fixture
    W, S = words_fixture.W, words_fixture.S
    out = []
    for i in range(420):
        k = "parola%03d" % i
        out.append(W(k, 200 + i * 7, [("meaning %03d" % i, "meaning %03d" % i, 2)], gloss="meaning %03d" % i,
                     topics=["noun.artifact" if i % 3 else "noun.food"],
                     sents=[S("Ecco la %s di oggi." % k, "Here is today's meaning %03d." % i, k,
                              "meaning %03d" % i, "meaning %03d" % i)]))
    return out


def studied(words_dir, pack, code, gloss, n, seed=7, placement=True):
    """SCHEDULES MADE BY A SCRIPT for the pack's commonest words after the first ten (the ten are left for the
    placement marker): n of them, in every stage, as wordstore writes them.  Returns how many of each."""
    import srs
    import wordstore
    wordstore.WORDS_DIR = str(words_dir)
    rng = random.Random(seed)
    c = sqlite3.connect(pack)
    rows = c.execute("SELECT key, head, rank, level FROM word ORDER BY rank").fetchall()
    c.close()
    marker = rows[9][2] if placement and len(rows) > 20 else 0
    d = wordstore.pair_dir(code, gloss)
    made = {"learning": 0, "young": 0, "mature": 0, "added": 0}
    for key, head, rank, level in rows[10:10 + n]:
        r = rng.random()
        if r < 0.04:
            wordstore._write_json(os.path.join(d, "schedule", wordstore.file_of(key)), {
                "key": key, "head": head, "trans": "", "level": None, "rank": None, "introduced": None,
                "added": {"at": (NOW - timedelta(hours=rng.randint(1, 48))).isoformat(), "meaning": "", "sentence": ""},
                "state": srs.new_state(), "history": []})
            made["added"] += 1
            continue
        kind = "learning" if r < 0.2 else "young" if r < 0.65 else "mature"
        ivl = 0 if kind == "learning" else rng.randint(1, 20) if kind == "young" else rng.randint(21, 200)
        answers = rng.randint(1, 3) if kind == "learning" else rng.randint(2, 12)
        last = NOW - timedelta(days=rng.randint(0, 40), minutes=rng.randint(0, 600))
        due = last + (timedelta(minutes=rng.randint(1, 600)) if kind == "learning" else timedelta(days=ivl))
        hist = []
        for j in range(answers):
            at = last - timedelta(days=(answers - 1 - j) * max(1, ivl // max(1, answers)))
            hist.append({"at": at.isoformat(timespec="microseconds"), "rating": "good", "result": "right",
                         "before": "new" if j == 0 else "review", "form": rng.choice([1, 2, 3, 5, 6]), "trans": ""})
        state = {"state": "learning" if kind == "learning" else "review", "due": due.isoformat(),
                 "step": 0, "interval": ivl, "ease": 2.5, "reps": answers, "lapses": 0,
                 "last_review": last.isoformat(timespec="microseconds")}
        wordstore._write_json(os.path.join(d, "schedule", wordstore.file_of(key)), {
            "key": key, "head": head, "trans": "", "level": level, "rank": rank,
            "introduced": hist[0]["at"], "state": state, "history": hist})
        made[kind] += 1
    if marker:
        data = wordstore._pair(code, gloss)
        data["placement"] = {"rank": marker, "at": (NOW - timedelta(days=60)).isoformat(timespec="microseconds")}
        wordstore._write_json(os.path.join(d, "pair.json"), data)
    made["known"] = 10 if marker else 0
    return made


def build(tmp):
    words_harness.build(tmp)
    import words_fixture
    import wordpack
    real = os.environ.get("WORDLIST_PACK")
    out = {}
    if real:
        pair = os.environ.get("WORDLIST_PAIR") or "fa-en"
        code, gloss = pair.rsplit("-", 1)
        dst = wordpack.path_for(code, gloss)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(real, dst)
        out[pair] = studied(tmp / "words", dst, code, gloss, 400)
    else:
        path = wordpack.path_for("it", "en")
        os.unlink(path)
        words_fixture.italian(path, extra=extra_words()).close()
        out["it-en"] = studied(tmp / "words", path, "it", "en", 330)
        out["fa-en"] = studied(tmp / "words", wordpack.path_for("fa", "en"), "fa", "en", 3, placement=False)
        import wordstore
        wordstore.WORDS_DIR = str(tmp / "words")
        for k in ("سگ", "میکنم", "گربه"):
            wordstore.answer("fa", "en", k, {"form": 2, "result": "right"})
    (tmp / "wordlist.json").write_text(json.dumps(out), encoding="utf-8")
    print(json.dumps(out))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "build":
        build(Path(sys.argv[2]))
    elif len(sys.argv) >= 4 and sys.argv[1] == "serve":
        words_harness.serve_it(Path(sys.argv[2]), int(sys.argv[3]))
    elif len(sys.argv) == 3 and sys.argv[1] == "pack":
        # the Italian fixture pack grown by the 420 words, at <path> (tests/app_words_list.mjs, on both installs)
        import words_fixture
        os.makedirs(os.path.dirname(sys.argv[2]), exist_ok=True)
        if os.path.exists(sys.argv[2]):
            os.unlink(sys.argv[2])
        words_fixture.italian(sys.argv[2] + ".new", extra=extra_words()).close()
        os.replace(sys.argv[2] + ".new", sys.argv[2])
        print(json.dumps({"path": sys.argv[2]}))
    elif len(sys.argv) == 7 and sys.argv[1] == "studied":
        print(json.dumps(studied(Path(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5], int(sys.argv[6]))))
    else:
        sys.exit(__doc__)
