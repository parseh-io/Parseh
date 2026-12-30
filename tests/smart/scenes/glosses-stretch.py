# SPDX-License-Identifier: GPL-3.0-or-later
"""A gloss deleted, and a stretch glossed with a chatbot: five fixture books (Persian; Japanese with one word line; Italian;
Chinese glossed in Italian, with one phrase as a draft leaves it; an English one of three chapters whose second paragraph is
folded away) and three videos (Persian, Japanese, Italian: a phrase nobody glossed, one with a note, a colour and the
transcript's mark, one with a note alone; the Italian with a "draft" left in its video.json).  No dictionary, no pairs, no
translator."""
import json
import os
import shutil

import scene as scenes
from door import ROOT
from scene import scene, shelf

GLOSS = ("kana", "tr", "voc", "en")
BOOKS = {"fa": "persian/mini-fa", "ja": "japanese/mini-ja", "it": "italian/mini-it", "zh": "chinese/mini-zh"}
FILMS = {"fa": "persian/fA6bK2mQ8sT", "ja": "japanese/aB3dE5fG7hI", "it": "italian/kL9mN1oP3qR"}


def blank(c):
    for f in GLOSS:
        c.pop(f, None)


def fields(annwrite, c, **kv):
    o = annwrite._order(dict(c, **kv))
    c.clear()
    c.update(o)


@shelf("glosses-stretch")
def tree(tree):
    import annwrite
    import check_annotations as CA
    import languages
    import mobile_harness
    import outline_harness
    import reading
    import texwrite
    import wordline
    books = {}
    for k, where in BOOKS.items():
        books[k] = tree / "root" / "books" / where
        shutil.copytree(ROOT / "tests/fixtures/books" / where, books[k], ignore=shutil.ignore_patterns("reader", ".reader-key"))
    texwrite.edit_chunk(str(books["ja"] / "ch1.tex"), 6, {"words": "山(やま) へ 柴刈り(しばかり) に 、"})
    meta = json.loads((books["zh"] / "book.json").read_text(encoding="utf-8"))
    meta["gloss"] = "it"
    (books["zh"] / "book.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    line = "看(kàn) 书(shū) ，"
    field, proposal = wordline.seed({"words": line}, languages.get("zh"))
    texwrite.edit_chunk(str(books["zh"] / "ch1.tex"), 12, {"words": line, field: proposal, "voc": "", "en": ""})
    books["en"] = outline_harness.make_book(outline_harness.book_dir(tree))
    reading.collapse(str(books["en"]), "1:2", "1:2", True)
    for d in books.values():
        mobile_harness.built_reader(d)

    def edit(k, fn):
        d = tree / "root" / "youtube" / "videos" / FILMS[k]
        shutil.copytree(ROOT / "tests/fixtures/videos" / FILMS[k], d)
        ann = annwrite.read(str(d))
        fn(ann["segments"])
        lang = CA.video_language(str(d), annwrite._meta(str(d)), ann)
        for sg in ann["segments"]:
            if sg.get("chunks"):
                annwrite._retext(sg, lang)                  # a caption with the mark takes its text from its phrases
        annwrite.write(str(d), ann)
        wrong = CA.check(str(d))[0]
        if wrong:
            raise AssertionError("the video as it is set up is wrong: %s" % wrong)
        return d

    def fa(g):
        blank(g[4]["chunks"][1])
        fields(annwrite, g[2]["chunks"][1], note="just arrived, as fruit does", col="green", free=True)
        fields(annwrite, g[1]["chunks"][2], note="the price question")

    def ja(g):
        blank(g[6]["chunks"][0])
        fields(annwrite, g[2]["chunks"][1], words="天気(てんき) が", note="weather talk", col="blue", free=True)

    def it(g):
        blank(g[6]["chunks"][1])
        fields(annwrite, g[2]["chunks"][0], note="the price, again", col="orange", free=True)
    (tree / "root" / "youtube" / "videos").mkdir(parents=True, exist_ok=True)
    for lib in ("lib", "youtube/lib"):
        if not (tree / "root" / lib).exists():
            os.symlink(str(ROOT / lib), str(tree / "root" / lib))
    edit("fa", fa)
    edit("ja", ja)
    d = edit("it", it)
    meta = json.loads((d / "video.json").read_text(encoding="utf-8"))
    meta["draft"] = True
    (d / "video.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def where(s, k):
    return str(s.tree / "root" / "books" / (BOOKS.get(k) or "english/outline-en"))


def read(p):
    with open(p, encoding="utf-8", newline="") as fh:
        return fh.read()


def gone(p, n):
    """The chapter as it must be once phrase n has no gloss: the same call, its gloss slots empty, nothing else moved."""
    import texwrite
    text, r = read(p), texwrite.read_chunks(p)[n]
    a, b = r["span"]
    return text[:a] + "\\" + r["macro"] + "".join("{%s}" % (r["col_tex"] if f == "col" else "" if f in GLOSS else r[f]) for f in texwrite.SLOTS[r["macro"]]) + text[b:]


@scene("glosses-stretch", shelf="glosses-stretch")
def stretch(s):
    s.door()
    import annwrite
    import check_annotations as CA
    import serve
    serve.Handler._rebuild_reader = lambda _self, book, *_a, **_k: scenes.LOADED["glosses-pages"].rebuild(book)
    s.note("books", {k: "/books/%s/reader/" % (BOOKS.get(k) or "english/outline-en") for k in ("fa", "ja", "it", "zh", "en")})
    s.note("films", {k: "/youtube/v/%s/" % v.split("/")[1] for k, v in FILMS.items()})
    s.note("gone", {"%s %d" % (k, n): gone(os.path.join(where(s, k), "ch1.tex"), n) for k, n in (("fa", 1), ("ja", 6), ("ja", 11), ("it", 1), ("zh", 4))})
    langs = {}
    for k, v in FILMS.items():
        d = str(s.tree / "root" / "youtube" / "videos" / v)
        langs[k] = CA.video_language(d, annwrite._meta(d), annwrite.read(d)).as_json()
    s.note("langs", langs)


@stretch.later("the books on disk")
def on_disk(s):
    import texwrite
    out = {}
    for k in ("fa", "ja", "it", "zh", "en"):
        d = where(s, k)
        chs = sorted(f for f in os.listdir(d) if f.startswith("ch") and f.endswith(".tex"))
        out[k] = {"text": [read(os.path.join(d, c)) for c in chs],
                  "chunks": [[{f: r.get(f) for f in ("index", "macro", "col", "fa", "kana", "tr", "voc", "en", "words", "label", "para")} for r in texwrite.read_chunks(os.path.join(d, c))] for c in chs],
                  "source": {f: read(os.path.join(d, "source", "paras", f)) for f in sorted(os.listdir(os.path.join(d, "source", "paras")))},
                  "free": json.loads(read(os.path.join(d, "reading.json"))).get("free") if os.path.exists(os.path.join(d, "reading.json")) else None}
    return out


@stretch.later("the videos on disk")
def films_on_disk(s):
    return {k: {f.split(".")[0]: read(str(s.tree / "root" / "youtube" / "videos" / v / f)) for f in ("annotations.json", "video.json", "transcript.txt")} for k, v in FILMS.items()}
