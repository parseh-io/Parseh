# SPDX-License-Identifier: GPL-3.0-or-later
"""WHO TRANSLATES HERE (lib/translators.py, lib/mt.js), in a reader and in the Words door: the Italian book with its first
phrase glossed by nobody, and the words-solo tree's Italian words whose sentences nobody translated.  Of translators: the
tests' made-up one ("made-up"), none ("none"), the first of Parseh's own as a Parseh before a0.8.0 left it on the disk, its
files made up ("old"), both ("two"), both and the made-up one preferred ("preferred")."""
import json
import os
import shutil

import scene as sc
from scene import scene, shelf


@shelf("glosses-machine")
def tree(tree):
    import glossjob_harness as H
    import mobile_harness
    import texwrite
    sc.SHELVES["words-solo"](tree)
    b = tree / "root/books/italian/mini-it"
    shutil.copytree(str(H.REPO / "tests/fixtures/books/italian/mini-it"), str(b), ignore=shutil.ignore_patterns("reader", ".reader-key", "source"))
    texwrite.edit_chunk(str(b / "ch1.tex"), 0, {"fa": "Il cane dorme.", "tr": "", "voc": "", "en": ""})
    mobile_harness.built_reader(b)


def old(s):
    import getmt
    mt = s.tree / "mt"
    (mt / "engine").mkdir(parents=True)
    for f in getmt.ENGINE_FILES:
        (mt / "engine" / f).write_text("// not an engine", encoding="utf-8")
    (mt / "engine/meta.json").write_text(json.dumps({"source": getmt.ENGINE_SOURCE, "version": getmt.ENGINE_VERSION}))
    names = {"model": "model.iten.bin", "lex": "lex.iten.bin", "vocab": "vocab.iten.spm"}
    (mt / "it-en").mkdir()
    for n in names.values():
        (mt / "it-en" / n).write_bytes(b"x" * 400000)
    (mt / "it-en/meta.json").write_text(json.dumps({"from": "it", "to": "en", "files": names, "version": "1.0", "source": getmt.MODEL_SOURCE, "licence": getmt.MODEL_LICENCE,
                                                    "engine": getmt.ENGINE_SOURCE, "built": "2026-09-24"}))


def at(who, form=None, app=False):
    name = "glosses-machine/%s%s%s" % (who, ", type %d" % form if form else "", ", on a device" if app else "")

    @scene(name, shelf="glosses-machine")
    def go(s):
        import getmt
        import translators
        W, solo = sc.LOADED["words"], sc.LOADED["words-solo"]
        getmt.offered = lambda: None                 # the service's list of models is never read
        W.stand(s, app)
        solo.translator(s, who != "old")
        os.environ.pop("PARSEH_FIXEDLINE_ABSENT", None)
        if who == "none":
            os.environ["PARSEH_FIXEDLINE_ABSENT"] = "1"
        if who in ("old", "two", "preferred"):
            old(s)
        if who == "preferred":
            (s.tree / "mt/translators.json").write_text(json.dumps({"prefer": {"it-en": "fixedline"}}))
        if form:
            solo.study("it-en", "forno", form, **(solo.P if form == 1 else solo.C))(s, W)
        said = []
        fault = translators.fault

        def heard(*a):
            said.append([str(x) for x in a])
            fault(*a)
        translators.fault = heard
        W.later("what the log was told")(lambda: said)
        W.later("the room")(lambda: sorted(p.name for p in (s.tree / "mt").iterdir()) if (s.tree / "mt").is_dir() else [])
        W.later("what is kept")(lambda: kept(s.tree))
        s.note("reader", "/books/italian/mini-it/reader/")
        s.note("study", "/words/it-en/study?topic=noun.artifact")


def kept(tree):
    """Every file of the tree, once the sync has recorded what was written: which hold the made-up translator's line; and the text
    of those that hold what was done.  (The book's own translations are kept by design, lexicon/<pair>.mt.db: of them, the sentences.)"""
    import sqlite3
    import synclog
    import syncunits
    syncunits.configure(books=tree / "root/books", videos=tree / "root/youtube/videos", library=tree / "library", exercises=tree / "exercises", **{k: tree / k for k in ("anki", "clips", "words", "texts")})
    synclog.scan()
    out = {"holds": [], "text": {}, "files": 0, "book": []}
    for p in sorted(tree.rglob("*")):
        if p.is_symlink() or not p.is_file() or "root/lib" in str(p) or "root/youtube/lib" in str(p):
            continue
        rel, text = str(p.relative_to(tree)), p.read_bytes().decode("utf-8", "replace")
        out["files"] += 1
        if "THE FIXED LINE OF THE MADE-UP TRANSLATOR" in text:
            if rel.endswith(".mt.db"):
                c = sqlite3.connect(str(p))
                out["book"] += [r[0] for r in c.execute("SELECT src FROM mt")]
                c.close()
            else:
                out["holds"].append(rel)
        for what in ("words/it-en/schedule/", "words/it-en/blocked", "exercises/", "config/sync/log.sqlite"):
            if rel.startswith(what):
                out["text"][what] = out["text"].get(what, "") + text
    return out


for who in ("made-up", "none", "old", "two", "preferred"):
    at(who)
    at(who, 1)
at("made-up", 5)
for who in ("made-up", "old"):
    at(who, None, True)
at("made-up", 1, True)
