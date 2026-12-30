# SPDX-License-Identifier: GPL-3.0-or-later
"""YOUR WORDS (a0.8.4), over tests/words_list_harness.py's tree: Italian-English with 420 made-up words more, 330 of them studied by
a script in every stage, twelve or so added by hand and waiting, ten counted as known by the placement test; Persian-English with a
few; Italian-French with a pack and no word."""
import json
import shutil

import scene as sc
from scene import scene, shelf


@shelf("words-list")
def tree(tree):
    import words_list_harness
    words_list_harness.build(tree)
    shutil.copyfile(str(tree / "corpus" / "it-en.words.db"), str(tree / "corpus" / "it-fr.words.db"))


def W():
    return sc.LOADED["words"]


def rows(s, p="it-en", **flt):
    q = "&".join("%s=%s" % x for x in flt.items())
    return s.doors.get("/words/api/list?code=%s&gloss=%s&%s" % (*p.split("-"), q)).json


def stand(s, app=False):
    W().stand(s, app)
    s.note("made", json.loads((s.tree / "wordlist.json").read_text(encoding="utf-8"))["it-en"])
    return s


def at(name, path, set_up=None, app=False):
    for a, n in ((False, "words-list/" + name), (True, "words-list/app/" + name))[:2 if app else 1]:
        def go(s, a=a):
            stand(s, a)
            if set_up:
                set_up(s)
            s.opens(path)
        scene(n, shelf="words-list")(go)


def two_units(s):
    """banca studied in its two meanings, each a word of its own: bank young, bench learning."""
    (s.tree / "words" / "it-en" / "schedule" / "banca.json").unlink(missing_ok=True)
    for m, state, due, ivl in (("bank", "review", "2026-01-20", 8), ("bench", "learning", "2026-01-12", 0)):
        at_ = "2026-01-12T09:00:00+00:00"
        W().put(s, "it-en", "banca|" + m, {
            "head": "banca", "trans": "", "level": 1, "rank": 50, "introduced": at_,
            "state": {"state": state, "reps": 2, "last_review": at_, "due": due + "T09:00:00+00:00", "interval": ivl, "step": 0, "ease": 2.5, "lapses": 0},
            "history": [{"at": at_, "rating": "good", "result": "right", "before": "new", "form": 2, "trans": ""}]})


def longest(s):
    """Every row with the longest texts a row can have: two long sets, and the form with the longest name."""
    import glob
    import wordstore
    for code in ("it", "fa"):
        ids = [wordstore.make_set(code, "en", n)["id"] for n in ("Things to say at the market on a Saturday", "Words from the first chapter of the book")]
        for f in sorted(glob.glob(str(s.tree / "words" / (code + "-en") / "schedule" / "*.json"))):
            j = json.load(open(f, encoding="utf-8"))
            if j.get("history"):
                for h in j["history"]:
                    h["form"] = 6
                json.dump(j, open(f, "w", encoding="utf-8"), ensure_ascii=False)
                for i in ids:
                    wordstore.put_in_set(code, "en", i, j["head"])


def known(s):
    return sorted(rows(s, stage="known", limit=50)["rows"], key=lambda r: -r["rank"])


def a_set(s):
    """The set Colours with three words, the rarest first."""
    r = s.doors.post("/words/api/set-make", W().pair("it-en", name="Colours"))
    s.note("set", r.json["id"])
    keys = [r["key"] for r in known(s)[:3]]
    for k in keys:
        s.doors.post("/words/api/set-put", W().pair("it-en", id=s.notes["set"], word=k))
    s.note("words", keys)


at("list", "/words/it-en/list", app=True)
at("Persian", "/words/fa-en/list")
at("no word", "/words/it-fr/list")
at("two units", "/words/it-en/list", two_units)
at("longest", "/words/it-en/list", longest)
at("word", "/words/it-en/word/parola200", app=True)
at("pair", "/words/it-en/", app=True)
at("study", "/words/it-en/study", app=True)
at("pair, for sets", "/words/it-en/", lambda s: s.note("known", known(s)[:4]))
at("a set", "/words/it-en/", a_set, app=True)
