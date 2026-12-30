# SPDX-License-Identifier: GPL-3.0-or-later
"""English explained in English, for a reader of Italian: the English book and video glossed in Italian, the book's first
phrase ("The old man") glossed by nobody, as the video's "or three for five" is; a dictionary in which `old` and `three` have
six senses each, with Wiktionary's labels; and a translator on this computer, its program a stand-in ("T:" before what it is
given).  "translates": the same dictionary, said to be written in German, as one that translates is.  "a long answer": each
word of the two phrases in six entries more.  "a compound verb": the
answer about a word has a verb's line made of two words (lib/verbs)."""
import json
import shutil
import sqlite3
from pathlib import Path

import scene as scenes
from scene import scene, shelf

SENSES = ["To move swiftly.", "To go at a fast pace.", "To cover a distance by running.", "To compete in a race.", "To manage a business.", "To flee."]
TAGS = ["intransitive", "intransitive", "transitive", "intransitive,transitive,verb,third-person,singular", "obj:acc", "obsolete"]
VERB = {"lemma": "zadan", "here": "ZADAN (zadan)", "tex": "\\vb{zadan}{}{zan}{}{zad}{}{}", "plain": "zadan · pres. zan · past zad", "line": "pres. zan · past zad", "complete": False,
        "missing": ["bw for labxand after it: to smile"],
        "compound": {"name": "compound verb", "whole": "labxand zadan", "sound": "", "mean": "to smile", "word": "labxand", "bw": "\\bw{labxand}{}{to smile}",
                     "tex": "\\vb{zadan}{}{zan}{}{zad}{}{}\\bw{labxand}{}{to smile}", "plain": "labxand zadan to smile (zadan · pres. zan · past zad)", "complete": True, "missing": []}}


@shelf("dictionary-defined")
def tree(tree):
    import glossjob_harness as H
    import lookup
    import mobile_harness
    import texwrite
    b, v = tree / "root/books/english/mini-en", tree / "root/youtube/videos/english/eN5wX7zA9bC"
    shutil.copytree(str(H.REPO / "tests/fixtures/books/english/mini-en"), str(b), ignore=shutil.ignore_patterns("reader", ".reader-key"))
    shutil.copytree(str(H.REPO / "tests/fixtures/videos/english/eN5wX7zA9bC"), str(v))
    (tree / "root/youtube/lib").symlink_to(H.REPO / "youtube/lib")
    for f in (b / "book.json", v / "video.json"):
        f.write_text(json.dumps(dict(json.loads(f.read_text(encoding="utf-8")), gloss="it"), ensure_ascii=False), encoding="utf-8")
    n = next(i for i, r in enumerate(texwrite.read_chunks(str(b / "ch1.tex"))) if r["macro"] != "chp")
    texwrite.edit_chunk(str(b / "ch1.tex"), n, {"tr": "", "voc": "", "en": ""})
    mobile_harness.built_reader(b)
    (tree / "dict").mkdir(exist_ok=True)
    c = lookup.create(str(tree / "dict/en.db"))
    for i, (w, ipa) in enumerate((("old", "oʊld"), ("three", "θriː")), 1):
        c.execute("INSERT INTO entry (id, headword, ipa, translit, pos, sense, sense_tags) VALUES (?,?,?,?,?,?,?)", (i, w, ipa, ipa, "verb", "\n".join(SENSES), "\n".join(TAGS)))
        c.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (w, i))
    c.executemany("INSERT INTO meta VALUES (?,?)", [("licence", "CC BY-SA 4.0"), ("source", "Wiktionary"), ("entries", "2")])
    c.commit()
    c.close()


def at(name, then=None):
    @scene("dictionary-defined/" + name, shelf="dictionary-defined")
    def _(s):
        s.door()
        scenes.LOADED["dictionary-door"].translator()
        if then:
            then(s)
        s.note("reader", "/books/english/mini-en/reader/")
        s.note("film", "/youtube/v/eN5wX7zA9bC/")


def translates(s):
    c = sqlite3.connect(str(Path(s.tree) / "dict/en.db"))
    c.execute("INSERT INTO meta VALUES ('senses_lang', 'de')")
    c.commit()
    c.close()


def long(s):
    """Every word of the two phrases in six entries, each with its senses."""
    import lookup
    translates(s)
    c = sqlite3.connect(lookup.path_for("en"))
    n = 100
    for w in ("the", "old", "man", "or", "three", "for", "five"):
        for pos in ("verb", "noun", "adj", "adv", "name", "phrase"):
            n += 1
            c.execute("INSERT INTO entry (id, headword, ipa, translit, pos, sense, sense_tags) VALUES (?,?,?,?,?,?,?)", (n, w, "", "", pos, "\n".join(SENSES), "\n".join(TAGS)))
            c.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (w, n))
    c.commit()
    c.close()


def compound(s):
    import verbs

    def attach(result, *_a, **_k):
        for w in result["words"]:
            for h in w["hits"]:
                h["vb"] = VERB
    verbs.attach = attach


at("defines")
at("translates", translates)
at("a compound verb", compound)
at("a long answer", long)
