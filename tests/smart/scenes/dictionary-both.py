# SPDX-License-Identifier: GPL-3.0-or-later
"""The two lookups of a language's dictionaries (lib/lookupboth.py), over small dictionaries made here in which each way of
differing that the real ones showed stands once (Persian and French, 2026-12-30):
- at the Dictionary door, کتاب is also the form of another entry (کاتب), which the new lookup leaves out; French allait
  is a form of the first of two entries aller, and the new lookup gives the second too; خانه and maison: both agree;
- in a panel, نِمی سوزانَند is two words to the established lookup and one, written apart, to the new; هَنوز چِشمَم: both agree.
The Persian fixture book (its glosses blanked, so that a phrase opens the dictionary's panel) and video."""
import json
import shutil

from scene import scene, shelf

DIFFER, AGREE = "نِمی سوزانَند.", "هَنوز چِشمَم"
BOOK, VIDEO = "/books/persian/mini-fa", "fA6bK2mQ8sT"
FA = [("کتاب", "noun", "book", []), ("کاتب", "noun", "scribe", ["کتاب"]), ("خانه", "noun", "house", []), ("نم", "noun", "damp", []),
      ("سوز", "noun", "burning", []), ("هنوز", "adv", "still, yet", []), ("چشم", "noun", "eye", [])]
FR = [("aller", "verb", "to go", ["allait"]), ("aller", "noun", "outward journey", []), ("maison", "noun", "house", [])]
EN = [("house", "noun", "a building to live in", ["houses"])]


def dictionaries(tree):
    import lookup
    (tree / "dict").mkdir(parents=True, exist_ok=True)
    for code, rows in (("fa", FA), ("fr", FR), ("en", EN)):
        c = lookup.create(str(tree / "dict" / (code + ".db")))
        for i, (head, pos, sense, forms) in enumerate(rows, 1):
            c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (i, head, pos, sense))
            c.executemany("INSERT INTO form (form, entry_id) VALUES (?,?)", [(f, i) for f in [head] + forms])
        c.executemany("INSERT INTO meta VALUES (?,?)", [("licence", "CC BY-SA 4.0"), ("built", "2026-01-02"), ("entries", str(len(rows))),
                                                        ("source", "Wiktionary, extracted by kaikki.org (wiktextract)")])
        c.commit()
        c.close()


def blank_book(tree, folder="persian", slug="mini-fa"):
    """A fixture book with every gloss blanked -> its folder."""
    import glossjob_harness
    import texwrite
    b = tree / "root" / "books" / folder / slug
    shutil.copytree(str(glossjob_harness.REPO / "tests" / "fixtures" / "books" / folder / slug), str(b), ignore=shutil.ignore_patterns("reader", ".reader-key", "*.pdf", "glossing.json"))
    tex = str(b / "ch1.tex")
    for k, r in enumerate(texwrite.read_chunks(tex)):
        if r["macro"] != "chp":
            texwrite.edit_chunk(tex, k, {f: "" for f in ("kana", "tr", "voc", "en") if f in r["fields"]})
    return b


@shelf("dictionary-readers")
def readers(tree):
    import glossjob_harness
    import mobile_harness
    dictionaries(tree)
    mobile_harness.built_reader(blank_book(tree))
    v = tree / "root" / "youtube" / "videos" / "persian" / VIDEO
    shutil.copytree(str(glossjob_harness.FA_VIDEO), str(v), ignore=shutil.ignore_patterns("glossing.json"))
    (tree / "root" / "youtube" / "lib").symlink_to(glossjob_harness.REPO / "youtube" / "lib")
    ann = json.loads((v / "annotations.json").read_text(encoding="utf-8"))
    for g in ann["segments"]:
        for c in g.get("chunks") or []:
            c["voc"] = ""
    for k, text in ((0, DIFFER), (1, AGREE)):
        ann["segments"][1]["chunks"][k].update(fa=text, tr="", en="")
    (v / "annotations.json").write_text(json.dumps(ann, ensure_ascii=False), encoding="utf-8")


@shelf("dictionary-old-reader")
def old_reader(tree):
    """The same book, its reader built by a0.8.6's own tex2html (from the tag), as a book on a shelf since then has it."""
    import old_reader as old
    dictionaries(tree)
    old.build(blank_book(tree), "a0.8.6", tree / "a0.8.6")


def no_analyzer(but=()):
    """No word analyzer here, but for the languages of `but` (whether one is installed is all these tests ask of it)."""
    import analyzer
    analyzer.available = lambda code, *_a, **_k: code in but


def opened(name, path, app=False, but=(), shelf="dictionary-readers", fill=None):
    @scene("dictionary-both/" + name, shelf=shelf)
    def at(s):
        s.door(fill, app=app)
        no_analyzer(but)
        s.opens(path)
        s.note("path", path)


for where, app in (("", False), (", the app", True)):
    opened("book" + where, BOOK + "/reader/", app)
    opened("player" + where, "/youtube/v/%s/" % VIDEO, app)
    opened("door" + where, "/dictionary/fa/?q=کتاب", app, shelf=None, fill=dictionaries)
    settings = "/m/settings/languages/" if app else "/settings/reading-help/"
    opened("settings" + where, settings, app, shelf=None, fill=dictionaries)
    opened("settings with an analyzer" + where, settings, app, but=("tr",), shelf=None, fill=dictionaries)
opened("a reader of a0.8.6", BOOK + "/reader/", shelf="dictionary-old-reader")
