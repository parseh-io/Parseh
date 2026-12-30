# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TWO LOOKUPS IN THE STUDY PAGE'S CLOUD (lib/lookupboth.py): «Il cane dorme sul divano rosso.» over scenes/words-after.py's tree, by the established
lookup, the new one or both; dorme is a dictionary's word, rosso one of the pack too.  Where they are to differ, the new lookup finds another word, su."""
import sqlite3
import time

import scene as sc
from scene import scene


def at(name, choice, differ=False, app=False):
    def go(s):
        import lookup
        import prefs
        import wordpack
        A = sc.LOADED["words-after"]
        A.stand(s, app)
        c = sqlite3.connect(wordpack.path_for("it", "en"))
        c.execute("INSERT INTO word (key, head, pos, rank, level, gloss) VALUES ('rosso', 'rosso', 'adj', 100, 1, 'red')")
        c.commit()
        c.close()
        prefs.set_settings({"dict_lookup:it": {"v": choice, "at": time.time()}}, "test")
        if differ:
            real = lookup._by_resolver
            lookup._by_resolver = lambda c, raw, w, L: None if real(c, raw, w, L) is None else real(c, "sul", "sul", L)
        A.draw(s, "it-en", "cane", A.form(5, A.SENT), direction="comprehension")
        s.opens("/words/it-en/study")
    scene("words-lookup/" + name, shelf="words-after")(go)


for a in (False, True):
    for ch in ("established", "new", "both"):
        at(("app/" if a else "") + ch, ch, app=a)
for ch in ("established", "new", "both"):
    at(ch + ", they differ", ch, True)
