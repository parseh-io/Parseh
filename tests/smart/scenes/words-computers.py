# SPDX-License-Identifier: GPL-3.0-or-later
"""TWO COMPUTERS, ONE PACK: this one has no Italian pack and no sentences; "the office", linked, has one.  The office is a folder and lib/syncpacks.py's own
answers to what it is asked, at the door syncpeer calls through.  How a sync decides: tests/test_sync_packs.py."""
import os
import time

import scene as sc
from scene import scene, shelf

OFFICE = "f" * 32


@shelf("words-computers")
def tree(tree):
    import words_harness
    words_harness.build(tree)
    for n in ("it-en.db", "it-en.words.db"):
        (tree / "corpus" / n).unlink(missing_ok=True)


def office(s, words):
    """Its pack, written now, of the fixture's words and `words` more."""
    import app_device
    app_device.words_pack(str(s.tree / "office" / "it-en.words.db"), words)
    os.utime(s.tree / "office" / "it-en.words.db", (time.time(),) * 2)


@scene("words-computers/pair", shelf="words-computers")
def pair(s):
    import syncexchange as X
    import syncpacks
    import syncpeer
    import wordjobs
    sc.LOADED["words"].stand(s)
    office(s, 0)
    partner = {"id": OFFICE, "name": "the office", "paired": time.time(), "addresses": [], "fingerprint": "", "last_seen": time.time(), "reachable": True}
    syncpeer.partners = lambda: [dict(partner)]
    syncpeer.partner = lambda pid: dict(partner) if pid == OFFICE else None
    here = wordjobs._packs

    def answered(op, payload):
        """What the office answers, from its own folder."""
        wordjobs._packs = lambda: [("it-en", str(s.tree / "office" / "it-en.words.db"))]
        try:
            return {"sync.packs": syncpacks.op_packs, "sync.blob": X.op_blob}[op](OFFICE, payload, None)
        finally:
            wordjobs._packs = here
    X._call = lambda partner, op, payload, timeout=None, body=None: answered(op, payload)

    class Pull:
        partner, work = OFFICE, None
        _call = staticmethod(answered)
    sc.LOADED["words"].later("a sync")(lambda: syncpacks.after_pull(Pull, answered("sync.packs", {})[0]))
    sc.LOADED["words"].later("the office builds it again")(lambda: office(s, 2))

    def rules(older):
        import sqlite3
        import wordpack
        c = sqlite3.connect(wordpack.path_for("it", "en"))
        c.execute("UPDATE meta SET value = ? WHERE key = 'rules'", (str(1 if older else wordpack.PACK_RULES),))
        c.commit()
        c.close()
    sc.LOADED["words"].later("by older rules")(lambda: rules(True))
    sc.LOADED["words"].later("by today's rules")(lambda: rules(False))
    sc.LOADED["words"].later("a word learnt")(lambda: sc.LOADED["words"].put(s, "it-en", "cane", sc.LOADED["words"].mature("cane", 3)))
    sc.LOADED["words"].later("on the disk")(lambda: [(s.tree / p).is_file() for p in ("corpus/it-en.words.db", "words/it-en/schedule/cane.json")])
    syncpacks.after_pull(Pull, answered("sync.packs", {})[0])
    s.opens("/words/it-en/")
