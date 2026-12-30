# SPDX-License-Identifier: GPL-3.0-or-later
"""WRITTEN ENTRIES (an AI model's, checked by a second): tests/words_written_harness.py's tree, its Persian pack made by the real builder from a
written file of three words -- قطعا in no dictionary, کار with a meaning only the written entry names."""
import sqlite3

import scene as sc
from scene import scene, shelf


@shelf("words-written")
def tree(tree):
    import words_harness
    import words_written_harness as H
    words_harness.build(tree)
    H.make(tree)


def rules(s, pair, n):
    c = sqlite3.connect(str(s.tree / "corpus" / (pair + ".words.db")))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('rules', ?)", (n,))
    c.commit()
    c.close()


def at(name, path, app=False, dictionary=True, set_up=None):
    def go(s):
        import wordpack
        import writtensource
        sc.LOADED["words"].stand(s, app)
        writtensource.SHIPPED = str(s.tree / "written")
        wordpack.RULE_WRITTEN_SENSES = wordpack.RULE_WRITTEN_UNITS = True
        if not dictionary:
            import corpus
            import lookup
            import os
            os.remove(lookup.path_for("fa"))
            if app:
                os.remove(corpus.path_for("fa", "en"))
        (set_up or (lambda s: None))(s)
        s.opens(path)
    scene("words-written/" + name, shelf="words-written")(go)


def larger(s):
    f = s.tree / "written" / "fa-en.written.tsv"
    f.write_text(f.read_text(encoding="utf-8") + "شهر\tword\tشهر\tNOUN\t\ttown\t\t\t{}\t\ttown\t\t\t\n", encoding="utf-8")


for a in ("", "app/"):
    at(a + "a word in no dictionary", "/words/fa-en/word/%D9%82%D8%B7%D8%B9%D8%A7", bool(a), not a)
    at(a + "a meaning in no dictionary", "/words/fa-en/word/%DA%A9%D8%A7%D8%B1", bool(a), not a)
at("the pair", "/words/fa-en/")
at("the pair, more entries written", "/words/fa-en/", set_up=larger)
at("the pair, an older pack", "/words/fa-en/", set_up=lambda s: rules(s, "fa-en", "6"))
at("the pair with none written", "/words/it-en/", set_up=lambda s: rules(s, "it-en", "6"))


def certainly(s):
    """The study page of a device with no dictionary, on a sentence that has قطعا in it."""
    W = sc.LOADED["words"]
    W.settings(s, "fa-en", direction="comprehension")
    for key in [r[0] for r in sqlite3.connect(str(s.tree / "corpus" / "fa-en.words.db")).execute("SELECT key FROM word ORDER BY rank")]:
        for f in (s.tree / "words" / "fa-en" / "schedule").glob("*.json"):
            f.unlink()
        for k in range(6):
            W.put(s, "fa-en", key, W.mature(key, k))
            r = W.nxt(s, "fa-en")
            if "قطعا" in str((r.get("sentence_view") or {}).get("text")):
                return
    raise AssertionError("no sentence with the written word is drawn")


at("app/study", "/words/fa-en/study", True, False, certainly)
