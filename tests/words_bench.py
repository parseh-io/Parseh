# SPDX-License-Identifier: GPL-3.0-or-later
"""How fast the Words door answers on a pack of a large pair (not a unit test).

    python3 tests/words_bench.py            (run alone: it is a timing)

A synthetic pack of 20,000 words and 80,000 sentences (Italian-English's size
after the pack's cut: five sentences a sense at most) and 2,000 schedule files,
in a temp Parseh root.  Prints milliseconds for the hub's due count and for
next(), cold (a fresh process: every file and the pack read once) and warm
(the engine already running, as it is between two exercises)."""
import json
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture  # noqa: F401,E402  (paths)
import wordpack                                                # noqa: E402
import wordstore                                               # noqa: E402

WORDS, PER_WORD, STUDIED = 20000, 4, 2000
NOW = datetime(2026, 12, 3, 10, 0, tzinfo=timezone(timedelta(hours=1)))


def build(root):
    rng = random.Random(1)
    path = os.path.join(root, "corpus", "it-en.words.db")
    c = wordpack.create(path)
    keys = ["w%05d" % i for i in range(1, WORDS + 1)]
    c.executemany("INSERT INTO word VALUES (?,?,?,?,?,?,?,?)",
                  [(k, k, "noun", i + 1, wordpack.level_of(i + 1), 0, "g" + k, PER_WORD)
                   for i, k in enumerate(keys)])
    c.executemany("INSERT INTO form VALUES (?,?)", [(k, k) for k in keys])
    c.executemany("INSERT INTO trans VALUES (?,?,?,?,?,?)", [(k, "g" + k, "g" + k, PER_WORD, -1, 0) for k in keys])
    c.executemany("INSERT INTO topic VALUES (?,?,?)", [(k, "topic%d" % (i % 40), "wordnet")
                                                       for i, k in enumerate(keys)])
    rows, n = [], 0
    for i, k in enumerate(keys):
        for j in range(PER_WORD):
            n += 1
            others = [keys[rng.randrange(0, max(1, i))] for _ in range(8)]
            src = " ".join(others[:4] + [k] + others[4:]) + "."
            rows.append((n, k, "g" + k, 1, src, "gloss sentence of " + k, k, src.index(k), len(k), "g" + k,
                         wordpack.level_of(i + 1), 9, 1, "tatoeba:%d-%d" % (n, n + 10 ** 6),
                         json.dumps({"tatoeba": [{"no": n, "by": "x", "lang": "ita"}]}), json.dumps(others), ""))
    c.executemany("INSERT INTO sent VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    c.commit()
    c.close()
    sdir = os.path.join(root, "words", "it-en", "schedule")
    os.makedirs(sdir)
    for i, k in enumerate(keys[:STUDIED]):
        due = NOW + timedelta(days=rng.randrange(-3, 30))
        ivl = rng.randrange(1, 60)
        sched = {"key": k, "head": k, "trans": "", "level": 1, "rank": i + 1,
                 "introduced": (NOW - timedelta(days=90)).isoformat(),
                 "state": {"state": "review", "due": due.replace(hour=4, minute=0).isoformat(), "step": 0,
                           "interval": ivl, "ease": 2.5, "reps": 5, "lapses": 0,
                           "last_review": (due - timedelta(days=ivl)).isoformat()},
                 "history": [{"at": (NOW - timedelta(days=d)).isoformat(), "rating": "good", "result": "right",
                              "before": "review", "form": 2, "ref": "tatoeba:1-1", "trans": ""}
                             for d in (40, 20, 9, 3)]}
        with open(os.path.join(sdir, wordstore.file_of(k)), "w") as fh:
            json.dump(sched, fh)
    return os.path.getsize(path)


def ms(fn, n=1):
    t = time.perf_counter()
    for _ in range(n):
        out = fn()
    return (time.perf_counter() - t) * 1000 / n, out


def main():
    root = tempfile.mkdtemp(prefix="words-bench-", dir=os.environ.get("TMPDIR"))
    try:
        wordpack.CORPUS_DIR = os.path.join(root, "corpus")
        wordstore.WORDS_DIR = os.path.join(root, "words")
        t = time.perf_counter()
        size = build(root)
        print("built in %.1f s: pack %.1f MB, %d words, %d sentences, %d schedule files"
              % (time.perf_counter() - t, size / 1e6, WORDS, WORDS * PER_WORD, STUDIED))
        cold, counts = ms(lambda: wordstore.hub_counts("it", "en", NOW))
        warm, _ = ms(lambda: wordstore.hub_counts("it", "en", NOW), 20)
        print("hub due count: cold %.1f ms, warm %.1f ms (due %d)" % (cold, warm, counts["due"]))
        cold, r = ms(lambda: wordstore.next("it", "en", {}, NOW))
        warm, _ = ms(lambda: wordstore.next("it", "en", {}, NOW), 20)
        print("next(), a review: cold %.1f ms, warm %.1f ms (%s %s, form %s)"
              % (cold, warm, r["kind"], r["unit"], r["exercise"]["form"]))
        skip = set(wordstore._schedules(wordstore.pair_dir("it", "en")))
        cold, r = ms(lambda: wordstore.next("it", "en", {"level": 4}, NOW, skip=skip))
        warm, _ = ms(lambda: wordstore.next("it", "en", {"level": 4}, NOW, skip=skip), 20)
        print("next(), a new word by the curriculum (first call builds its index): cold %.1f ms, warm %.1f ms (%s %s)"
              % (cold, warm, r["kind"], r["unit"]))
        a, _ = ms(lambda: wordstore.answer("it", "en", r["unit"], {"form": 1, "result": "right"},
                                           NOW, reps=None))
        print("answer(): %.1f ms (one file written, fsync included)" % a)
        warm, r = ms(lambda: wordstore.next("it", "en", {"level": 4}, NOW, skip=skip), 5)
        print("next() after one more word learned (the index updated by the difference): %.1f ms" % warm)
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
