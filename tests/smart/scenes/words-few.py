# SPDX-License-Identifier: GPL-3.0-or-later
"""A PAIR WITH FEW SENTENCES: Hindi-English, 18 of the 20 words of levels 1 to 3 with three sentences (tests/test_words_few.py's pack), its sentences so
few that every word is as common as the next; Italian-English over the line."""
import json
import os
import shutil
import sqlite3

import scene as sc
from scene import scene


def shape(s):
    import corpus
    import wordpack
    from test_words_few import UNDER, pack
    c = corpus.create(corpus.path_for("hi", "en"))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('pairs', '12')")
    c.executemany("INSERT INTO df (word, n) VALUES (?, 1)", [("w%d" % i,) for i in range(600)])
    c.commit()
    c.close()
    pack(wordpack.path_for("hi", "en"), "hi", "en", UNDER)
    c = sqlite3.connect(wordpack.path_for("it", "en"))
    c.execute("UPDATE meta SET value = ? WHERE key = 'bands'", (json.dumps(
        [{"level": 1, "words": 8, "usable": 8}, {"level": 2, "words": 6, "usable": 6}, {"level": 3, "words": 6, "usable": 6}, {"level": 4, "words": 30, "usable": 0}]),))
    c.commit()
    c.close()


def fetched(s):
    """The Hindi pack as a device has it: from a computer."""
    import wordjobs
    import wordpack
    src, sent = wordpack.path_for("hi", "en"), str(s.tree / "hi-en.sent.db")
    shutil.copyfile(src, sent)
    wordjobs.install(sent, "hi", "en", built_on="The study computer", built_by="f".ljust(32, "0"), made_at=os.path.getmtime(src))


def at(name, p, app=False):
    def go(s):
        sc.LOADED["words"].stand(s, app)
        shape(s)
        if app:
            fetched(s)
        s.opens("/words/%s/" % p)
    scene("words-few/" + name, shelf="words")(go)


for p in ("hi-en", "it-en"):
    at(p, p)
    at("app/" + p, p, True)
