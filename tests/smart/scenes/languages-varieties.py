# SPDX-License-Identifier: GPL-3.0-or-later
"""A TEXT IN A VARIETY OF ITS LANGUAGE (Arabic's dialects, lib/languages.py): the Arabic fixture book and video, two phrases of the
one and two captions of the other «هيكتب دلوقتي قلب كتابا» with nobody's gloss; standard Arabic's dictionary and sentences, and
Egyptian's; an Italian book beside them, a language with no varieties; a page of the studio and a deck of exercises of Arabic."""
import json
import shutil

import scene as scenes
from scene import scene, shelf

TEXT, FILM = "هيكتب دلوقتي قلب كتابا", "aR5nJ3xW7yZ"
FILL = [("الولد في البيت", "The boy is at home."), ("القطة نائمة", "The cat sleeps."), ("البحر كبير", "The sea is big."), ("أنا أحب الشاي", "I like tea.")]
DOC = ("---\ntitle: Fi el-maktab\nlang: en\ntarget: ar\n---\n\n## Words\n\n[دلوقتي]{tl} now.\n\n:::exercise true-false\n"
       "prompt: [دلوقتي]{tl} means now.\n- It does. => true\n:::\n")


def dictionary(path, code, rows):
    import lookup
    c = lookup.create(str(path))
    for head, pos, sense, sound, forms in rows:
        n = c.execute("INSERT INTO entry (headword, translit, pos, sense, sense_tags) VALUES (?,?,?,?,'')", (head, sound, pos, sense)).lastrowid
        c.executemany("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", [(f, n, note, roman) for f, roman, note in [(head, "", "")] + forms])
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", [("lang", code), ("source", "a small dictionary"), ("licence", "none"), ("entries", str(len(rows)))])
    c.commit()
    c.close()


def sentences(path, rows):
    import corpus
    c, df = corpus.create(str(path)), {}
    for src, dst in rows:
        n = c.execute("INSERT INTO pair (src, dst) VALUES (?,?)", (src, dst)).lastrowid
        for w in corpus.words_of("ar", src):
            c.execute("INSERT INTO tok (word, pair_id) VALUES (?,?)", (w, n))
            df[w] = df.get(w, 0) + 1
    c.executemany("INSERT INTO df (word, n) VALUES (?,?)", sorted(df.items()))
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", [("pairs", str(len(rows))), ("source", "Tatoeba (tatoeba.org)"), ("licence", "CC BY 2.0 FR")])
    c.commit()
    c.close()


@shelf("languages-varieties")
def tree(tree):
    import glossjob_harness as H
    import mobile_harness
    import texwrite
    for lang, slug, edits in (("arabic", "mini-ar", {0: TEXT, 1: TEXT}), ("italian", "mini-it", {0: "la casa"})):
        b = tree / "root/books" / lang / slug
        shutil.copytree(str(H.REPO / "tests/fixtures/books" / lang / slug), str(b), ignore=shutil.ignore_patterns("reader", ".reader-key", "source"))
        for k, text in edits.items():
            texwrite.edit_chunk(str(b / "ch1.tex"), k, {"fa": text, "tr": "", "voc": "", "en": ""})
        mobile_harness.built_reader(b)
    v = tree / "root/youtube/videos/arabic" / FILM
    shutil.copytree(str(H.REPO / "tests/fixtures/videos/arabic" / FILM), str(v))
    ann = json.loads((v / "annotations.json").read_text(encoding="utf-8"))
    last = max(g["start"] for g in ann["segments"])
    ann["segments"] += [{"start": last + 2 * k, "text": TEXT, "chunks": [{"fa": TEXT}]} for k in (1, 2)]
    (v / "annotations.json").write_text(json.dumps(ann, ensure_ascii=False), encoding="utf-8")
    (tree / "root/youtube/lib").symlink_to(H.REPO / "youtube/lib")
    for d in ("dict", "corpus"):
        (tree / d).mkdir(exist_ok=True)
    dictionary(tree / "dict/ar.db", "ar", [("كتب", "verb", "to write", "", [("يكتب", "", "")]), ("وقت", "noun", "time", "", []), ("قلب", "noun", "heart", "qalb", []),
                                          ("كتاب", "noun", "book", "kitāb", [("كتابا", "kitāban", "accusative indefinite singular")])])
    dictionary(tree / "dict/ar.egy.db", "ar", [("دلوقتي", "adv", "now", "", [])])
    dictionary(tree / "dict/it.db", "it", [("casa", "noun", "house", "", [])])
    sentences(tree / "corpus/ar-en.db", [("هيكتب الرسالة غدا", "STANDARD: he will write the letter tomorrow.")] + FILL)
    sentences(tree / "corpus/ar.egy-en.db", [("انا مشغول دلوقتي", "EGYPTIAN: I'm busy now.")] + FILL)


@scene("languages-varieties", shelf="languages-varieties")
def here(s):
    d = s.door()
    import books
    import draft
    import getstt
    import newbook
    scenes.LOADED["app"].here(s.tree)                         # the shelf's page is written in this process
    scenes.LOADED["glosses-pages"].hub_rebuild()
    root = s.tree / "root"
    books.BOOKS_DIR = draft.BOOKS_DIR = str(root / "books")
    newbook.ROOT = str(root)
    scenes.LOADED["app"].shelf_is(s.tree)
    getstt.STT_DIR, getstt.GPU_PLATFORMS = str(s.tree / "nostt"), ()          # nothing to write speech down, no graphics card looked at
    s.note("reader", "/books/arabic/mini-ar/reader/")
    s.note("italian", "/books/italian/mini-it/reader/")
    s.note("film", "/youtube/v/%s/" % FILM)
    s.note("doc", d.post("/studio/api/docs", {"markdown": DOC}).json["meta"]["id"])
    s.note("deck", d.post("/exercises/api/decks", {"name": "Khaleeji", "lang": "ar"}).json["deck"])


@here.later("the files")
def files(s):
    def read(p):
        return json.loads(p.read_text(encoding="utf-8")).get("variety")
    doc, = [p for p in (s.tree / "library").rglob("source.md")]
    deck, = [p for p in (s.tree / "exercises").rglob("deck.json")]
    return {"book": read(s.tree / "root/books/arabic/mini-ar/book.json"), "video": read(s.tree / "root/youtube/videos/arabic" / FILM / "video.json"),
            "doc": doc.read_text(encoding="utf-8").split("---")[1].strip().split("\n"), "meta": read(doc.parent / "meta.json"), "deck": read(deck)}
