# SPDX-License-Identifier: GPL-3.0-or-later
"""Nothing, or a little, set up to look a word up on a computer: the reader-vocab scenes' books and their small dictionaries
with an entry of two words (scenes/reader-vocab.py has them in the app), the page that a computer opens."""
import scene as sc
from scene import scene


def compound(name, code, path):
    @scene("dictionary-compound/" + name, shelf="readers")
    def go(s):
        import lookup
        s.door()
        c = lookup.create(lookup.path_for(code))
        for n, head, pos, sense, forms in sc.LOADED["reader-vocab"].DICTS[code]:
            c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (n, head, pos, sense))
            c.executemany("INSERT INTO form (form, entry_id) VALUES (?,?)", [(f, n) for f in [head] + forms])
        c.executemany("INSERT INTO meta VALUES (?,?)", (("licence", "CC0"), ("built", "2026-01-01"), ("source", "a test dictionary")))
        c.commit()
        c.close()
        s.note("path", path(s.made()))


compound("book", "en", lambda m: "/books/english/cloud-en/reader/")
compound("video", "fa", lambda m: "/youtube/v/%s/" % m["fa_bare"])
