#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tree tests/words_after.mjs and tests/app_words_after.mjs drive (a0.8.3, after the answer): the tree of
tests/words_sentence_harness.py (the real hub over an Italian-English practice pack and an Italian dictionary that
knows the words the pack leaves out), and beside it an ITALIAN-ENGLISH CORPUS of sentences somebody translated --
the readers' "a sentence somebody translated" -- holding the exercise's own sentence (which the study page leaves
out: "not this one") and others that share its words.

    python3 tests/words_after_harness.py build <tmp>
    python3 tests/words_after_harness.py device <device tree>    (the pack, the dictionary and the corpus, on a device)
    python3 tests/words_after_harness.py serve <tmp> <port>

Never touches the checkout's words/, corpus/, dict/ or config/ (words_harness.point)."""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
import words_harness                                         # noqa: E402
import words_sentence_harness                                # noqa: E402

PAIRS = [("Il cane dorme sul divano rosso.", "The dog sleeps on the red sofa."),
         ("Il gatto dorme sul divano.", "The cat sleeps on the sofa."),
         ("Mia nonna ha un divano verde.", "My grandmother has a green sofa."),
         ("Il bambino dorme già.", "The child is already asleep.")]
# and sentences of other words, so that dorme is a rare word, as a real corpus makes it (corpus.look_up's floor)
PAIRS += [("Oggi compro %d mele al mercato." % n, "Today I buy %d apples at the market." % n) for n in range(2, 60)]


def corpus_at(path):
    import corpus
    c = corpus.create(str(path))
    df = {}
    for s, d in PAIRS:
        pid = c.execute("INSERT INTO pair (src, dst) VALUES (?,?)", (s, d)).lastrowid
        words = corpus.words_of("it", s)
        c.executemany("INSERT INTO tok (word, pair_id) VALUES (?,?)", [(w, pid) for w in words])
        for w in words:
            df[w] = df.get(w, 0) + 1
    c.executemany("INSERT INTO df (word, n) VALUES (?,?)", sorted(df.items()))
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)",
                  [("pairs", str(len(PAIRS))), ("source", "Tatoeba (a fixture)"), ("licence", "CC BY 2.0 FR")])
    c.commit()
    c.close()


if __name__ == "__main__":
    what, tmp = sys.argv[1], Path(sys.argv[2])
    if what == "device":
        words_sentence_harness.device(tmp)
        corpus_at(tmp / "corpus" / "it-en.db")
    elif what == "build":
        words_harness.point(tmp)
        words_sentence_harness.build(tmp)
        import corpus
        corpus_at(corpus.path_for("it", "en"))
    else:
        words_harness.serve_it(tmp, int(sys.argv[3]))
