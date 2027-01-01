# SPDX-License-Identifier: GPL-3.0-or-later
"""A WORD TAPPED IN A SENTENCE (a0.8.5), over the words tree with packs of THE REAL BUILDER: the owner's «من سه ساعت پیش با شما
تماس گرفتم.» and the other places of تماس گرفتن and فکر کردن, with German's anrufen (tests/words_cgloss_harness.py); and the
words that are not words of a dictionary: در, را, a verb's prefix written apart (tests/words_funcwords_harness.py, built with
a stand-in analyzer).  On a device: the pack alone, no dictionary, no analyzer."""
import json
import os
import sqlite3

import scene as sc
from scene import scene, shelf


@shelf("words-tap")
def compounds(tree):
    import words_cgloss_harness
    words_cgloss_harness.build(tree)


@shelf("words-tap-role")
def roles(tree):
    import words_funcwords_harness
    words_funcwords_harness.build(tree)


def W():
    return sc.LOADED["words"]


def stand(s, shelf_, app):
    import words_f_harness
    W().stand(s, app)
    words_f_harness.shelf(s.tree)
    if app:
        for n in ("fa.db", "de.db"):
            if (s.tree / "dict" / n).is_file():
                os.remove(str(s.tree / "dict" / n))


def on(s, p, sents, keys=(), forms=(), not_=()):
    """The next exercise of the pair is on one of `sents` (its word one of `keys`, any but `not_` when empty): the word's
    other sentences are called bad, the word is studied and due."""
    c = sqlite3.connect(str(s.tree / "corpus" / (p + ".words.db")))
    rows = c.execute("SELECT key, src FROM sent WHERE src IN (%s) ORDER BY id" % ",".join("?" * len(sents)), sents).fetchall()
    rows = [r for r in rows if r[0] not in not_ and (not keys or r[0] in keys)]
    assert rows, "no card holds %s" % (sents,)
    tried = []
    for key, src in rows:
        refs = {r: {"at": "2026-01-01T00:00:00+00:00", "src": t} for r, t in c.execute("SELECT ref, src FROM sent WHERE key = ?", (key,)) if t != src}
        d = s.tree / "words" / p
        d.mkdir(parents=True, exist_ok=True)
        (d / "blocked.json").write_text(json.dumps({"refs": refs}, ensure_ascii=False), encoding="utf-8")
        try:
            r = W().drawn(s, p, key, lambda r: (r.get("sentence_view") or {}).get("text") == src and (not forms or r["form"] in forms)
                          and all(x.get("before") is not False for x in r.get("compounds") or []))
            s.note("sentence", src)
            c.close()
            return r
        except AssertionError as e:
            import wordstore
            os.remove(str(d / "schedule" / wordstore.file_of(key)))
            tried.append(str(e))
    raise AssertionError("; ".join(tried))


def unfound(s, p, sents):
    """The pack did not find the compound of these sentences (one built before a0.8.11, or a compound the reading misses)."""
    c = sqlite3.connect(str(s.tree / "corpus" / (p + ".words.db")))
    n = c.execute("DELETE FROM compound WHERE sent IN (SELECT id FROM sent WHERE src IN (%s))" % ",".join("?" * len(sents)), sents).rowcount
    c.commit()
    c.close()
    assert n, "the pack has no compound there to lose"


def at(name, shelf_, p, sents, app=False, lost=False, **how):
    for a, n in ((False, "words-tap/" + name), (True, "words-tap/app/" + name))[:2 if app else 1]:
        def go(s, a=a):
            stand(s, shelf_, a)
            if lost:
                unfound(s, p, sents)
            W().settings(s, p, direction="comprehension")
            on(s, p, sents, **how)
            s.opens("/words/%s/study" % p)
        scene(n, shelf=shelf_)(go)


C = "words-tap"
at("a compound", C, "fa-en", ["من سه ساعت پیش با شما تماس گرفتم."], True, keys=["پیش"], forms=[5])
at("no row", C, "fa-en", ["من دو ساعت پیش با او تماس گرفتم."], True, lost=True, keys=["پیش"], forms=[5])
OTHERS = ["پیش", "ساعت", "شما", "او", "ما", "سه", "دو", "هم", "و", "آنجا", "من", "با"]
at("two compounds", C, "fa-en", ["فکر می\u200cکنم او با شما تماس گرفت."], keys=OTHERS, forms=[1, 2, 5])
at("the non-joiner", C, "fa-en", ["فکر می\u200cکنم شما سه ساعت پیش آنجا بودید."], keys=OTHERS, forms=[1, 2, 5])
at("twice", C, "fa-en", ["او دو ساعت پیش با ما تماس گرفت و با شما هم تماس گرفت."], keys=OTHERS, forms=[1, 2, 5])


def own(p, word, meaning, sentence):
    def go(s):
        import shutil
        stand(s, C, False)
        shutil.rmtree(str(s.tree / "words" / p), ignore_errors=True)
        r = s.doors.post("/words/api/add-confirm", W().pair(p, word=word, meaning=meaning, sentence=sentence, own=True))
        assert r.json.get("ok"), r.json
        s.opens("/words/%s/study" % p)
    scene("words-tap/own " + p, shelf=C)(go)


own("fa-en", "مادر", "mother", "دیروز با مادر تماس گرفتم.")
own("de-en", "Oma", "grandma", "Ich rufe meine Oma morgen an.")

R = "words-tap-role"
at("a preposition", R, "fa-en", ["من در خانه هستم."], True, not_=["در"])
at("a particle", R, "fa-en", ["من کتاب را خواندم.", "او نان را خورد.", "شما کتاب را آوردید."], True, not_=["را"])
at("a prefix apart", R, "fa-en", ["من خوب می دانم که دفتر اینجاست."], True, not_=["می", "دانستن"])


@scene("words-tap/the pair's page", shelf=R)
def pair_page(s):
    stand(s, R, False)
    s.opens("/words/fa-en/")
