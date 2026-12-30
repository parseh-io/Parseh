# SPDX-License-Identifier: GPL-3.0-or-later
"""SENTENCES FROM OUTSIDE COLLECTIONS, fetched and built by Parseh's own code (lib/getcorpus.py, lib/outside/, lib/wordpack.py) from what the network of the
test answers (web.py): tests/outside_harness.py's twelve pairs of Tatoeba and its story of three pages in Spanish and English; Common Voice's file is
not there.  The shelf "words-got" is the same after they were fetched, Global Voices left out, and the pack built."""
import json
import os
import sqlite3

import scene as sc
from scene import scene, shelf

STORIES = r"^https://codeload\.github\.com/.*/%s/tar\.gz/"
AVAILABLE = []                       # CoVoST's own answer to "can it be had here"
CV = r"sentence-collector\.txt"


@shelf("words-outside")
def tree(tree):
    import outside_harness
    outside_harness.build(tree)


def network(tree, voices=None):
    """Parseh told of the story's own archives, and what every address answers."""
    import getcorpus
    import getfreq
    import web
    from outside import covost, storybooks
    import outside_harness as H
    for repo, digest in H.fake_files(tree).items():
        slug, commit, _d = storybooks.REPOS[repo]
        storybooks.REPOS[repo] = (slug, commit, digest)
    fake = tree / "fake"
    files = {p.name: p.read_bytes() for p in fake.rglob("*") if p.is_file()}
    getcorpus.MEASURED[("es", "en")] = (sum(p.stat().st_size for p in (fake / "tatoeba").rglob("*.bz2")), 60_000)
    getcorpus.SOLO_MEASURED[("es", "en")] = 4_000
    getfreq.pack_plan = lambda code, gloss: {"freq": False, "why": "here", "plan": None, "tied": getfreq.tied_share(code, gloss)}
    AVAILABLE[:] = AVAILABLE or [covost.available]
    covost.available = lambda: (True, "")

    def missing(url, _data):
        import urllib.error
        raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
    web.answers(*[(name.replace(".", r"\.") + "$", body) for name, body in files.items() if name.startswith(("spa", "eng"))],
                *[(STORIES % repo, files[repo + ".tar.gz"]) for repo in H.STORY_FILES], (CV, voices or missing), (r"user_languages", missing), (r"downloads\.tatoeba\.org", missing))
    return web


@shelf("words-got")
def got(tree_):
    import getcorpus
    import wordpack
    import words_harness
    tree(tree_)
    words_harness.point(tree_)
    network(tree_)
    getcorpus.leave_out("es", "en", ["globalvoices"])
    getcorpus.build("es", "en", say=lambda *_a, **_k: None)
    wordpack.build("es", "en", say=lambda *_a, **_k: None)


def at(name, path, set_up=None, shelf="words-got", app=False, voices=None):
    def go(s):
        import words_harness
        s.door(app=app)
        words_harness.point(s.tree)
        web = network(s.tree, voices and voices())
        sc.LOADED["words"].later("asked")(lambda: list(web.ASKED))
        sc.LOADED["words"].later("left out")(lambda: json.loads((s.tree / "corpus" / "es-en.leave.json").read_text())["leave"])
        (set_up or (lambda s: None))(s)
        s.opens(path)
    scene("words-outside/" + name, shelf=shelf)(go)


def corpus(s, sql):
    """The Spanish sentences' file changed as an older or another Parseh would have left it: `sql` is given (connection, what it says of the collections)."""
    c = sqlite3.connect(str(s.tree / "corpus" / "es-en.db"))
    st = json.loads(c.execute("SELECT value FROM meta WHERE key = 'outside'").fetchone()[0])
    sql(c, st)
    c.execute("UPDATE meta SET value = ? WHERE key = 'outside'", (json.dumps(st),))
    c.commit()
    c.close()


def dropped(s):
    def f(c, st):
        c.execute("INSERT INTO xpair (id, src, dst, coll, grp, ref, credit, piv) VALUES (9001, 'El horno está caliente, la cena está lista.', "
                  "'The oven is hot, dinner is ready.', 'phrasebook', 1, 'phrasebook:es:1:1.1', '', 0)")
        c.execute("INSERT INTO coll (key, grp, name, licence, kind) VALUES ('phrasebook', 1, 'Wikivoyage', 'CC BY-SA 4.0', 'pairs')")
        st["phrasebook"] = {"name": "Wikivoyage", "state": "taken", "sentences": 1}
    corpus(s, f)


def new(s):
    def f(c, st):
        st.pop("commonvoice", None)
        c.execute("DELETE FROM coll WHERE key = 'commonvoice'")
    corpus(s, f)


def older(s):
    corpus(s, lambda c, st: st["storybooks"].update(rules=0))


def another_file():
    """Common Voice's file, of the very size written for it, with other words in it."""
    from outside import commonvoice
    n, line = commonvoice.FILES["es"][1], b"Una frase que nadie escribe asi.\n"
    return (line * (n // len(line) + 1))[:n]


def no_library(s):
    from outside import covost
    import builtins
    real = builtins.__import__

    def without(name, *a, **k):
        if name.startswith("pyarrow"):
            raise ImportError(name)
        return real(name, *a, **k)
    builtins.__import__ = without
    try:
        why = AVAILABLE[0]()
    finally:
        builtins.__import__ = real
    covost.available = lambda: why


def six(s):
    """Persian sentences with six collections, fetched before Parseh knew of Mizan."""
    import corpus as C
    c = C.create(C.path_for("fa", "en") + ".new")
    rows = {"UD_Persian-PerDT": ("UD_Persian-PerDT", 20766, "solo"), "UD_Persian-Seraji": ("UD_Persian-Seraji", 2599, "solo"),
            "commonvoice": ("Mozilla Common Voice", 19161, "solo"), "covost": ("CoVoST 2", 246151, "pairs"),
            "globalvoices": ("Global Voices", 1644, "pairs"), "storybooks": ("African Storybook", 692, "pairs")}
    st = {k: {"name": n, "state": "taken", "sentences": x, "seconds": 1.0} for k, (n, x, _k) in rows.items()}
    c.executemany("INSERT INTO coll (key, grp, name, licence, kind, sentences) VALUES (?,1,?,'',?,?)", [(k, n, kind, x) for k, (n, x, kind) in rows.items()])
    c.executemany("INSERT OR REPLACE INTO meta (key, value) VALUES (?,?)", [("outside", json.dumps(st)), ("pairs", "23000"), ("built", "2026-12-07"),
                  ("lang", "fa"), ("gloss", "en"), ("source", "Tatoeba (tatoeba.org)"), ("licence", "CC BY 2.0 FR")])
    c.commit()
    c.close()
    os.replace(C.path_for("fa", "en") + ".new", C.path_for("fa", "en"))


def old_dictionary(s):
    c = sqlite3.connect(str(s.tree / "dict" / "es.db"))
    c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('rules', '0')")
    c.commit()
    c.close()


def pictures(s):
    """The pack names five more pictograms, three of whose pictures are here."""
    top = s.tree / "corpus"
    c = sqlite3.connect(str(top / "es-en.words.db"))
    has = json.loads((c.execute("SELECT value FROM meta WHERE key = 'has'").fetchone() or ["{}"])[0] or "{}")
    c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('has', ?)", (json.dumps(dict(has, pictograms="en")),))
    c.executemany("INSERT INTO pict (key, pid, names) VALUES (?, ?, 1)", [("w%d" % i, i) for i in range(101, 106)])
    c.commit()
    c.close()
    d = s.tree / "arasaac" / "pictograms"
    d.mkdir(parents=True, exist_ok=True)
    for i in (101, 102, 103):
        (d / ("%d.png" % i)).write_bytes(b"png")
    ids = {p for f in top.glob("*.words.db") for (p,) in sqlite3.connect(str(f)).execute("SELECT DISTINCT pid FROM pict") if isinstance(p, int) and p > 0}
    s.note("pictures", {"named": len(ids), "missing": len(ids - {int(p.stem) for p in d.glob("*.png") if p.stem.isdigit()})})


PAIR, HELP = "/words/es-en/", "/settings/reading-help/"
at("nothing yet", PAIR, shelf="words-outside")
at("nothing yet, Settings", HELP, shelf="words-outside")
for a in ("", "app/"):
    at(a + "horno", "/words/es-en/study?topic=cooking", app=bool(a))
at("got", PAIR)
at("Persian", "/words/fa-en/", shelf="words-outside")
at("Arabic, no library", "/words/ar-en/", no_library, "words-outside")
at("dropped", PAIR, dropped)
at("another file", PAIR, voices=another_file)
at("older", PAIR, older)
at("older, Settings", HELP, older)
at("new", PAIR, new)
at("new, Settings", HELP, new)
at("six, Settings", HELP, six, "words-outside")
at("licences", "/licences/", shelf="words-outside")
at("an old dictionary, Settings", HELP, old_dictionary, "words-outside")
for a in ("", "app/"):
    at(a + "pictures", PAIR, pictures, app=bool(a))
