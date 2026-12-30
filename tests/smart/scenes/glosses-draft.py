# SPDX-License-Identifier: GPL-3.0-or-later
"""An empty shelf, on which a book and a video are made from plain text: no dictionary, no pairs, no translator, no speech to
text, YouTube out of reach.  Japanese and Chinese are cut into words by a stand-in that knows the texts of
page/glosses-draft-texts.mjs (what the real ones cut is tests/test_words.py's); …/no words: nothing can cut them."""
import contextlib
import io
import json
import os
import re
import sys

import scene as scenes
from door import ROOT
from scene import scene, shelf

CUT = {"ja": ["今日(きょう) は 天気(てんき) が いい です 。", "友達(ともだち) と 公園(こうえん) へ 行きます(いきます) 。", "公園(こうえん) で は 子供たち(こどもたち) が 遊んで(あそんで) います 。",
              "ベンチ に 座って(すわって) 、 お茶(おちゃ) を 飲みます(のみます) 。", "夕方(ゆうがた) 、 家(いえ) に 帰ります(かえります) 。", "明日(あした) は 雨(あめ) です 。", "家(いえ) で 本(ほん) を 読みます(よみます) 。"],
       "zh": ["今天(jīntiān) 天气(tiānqì) 很(hěn) 好(hǎo) 。", "我(wǒ) 和(hé) 朋友(péngyǒu) 去(qù) 公园(gōngyuán) 。", "孩子们(háizimen) 在(zài) 公园(gōngyuán) 里(lǐ) 玩(wán) 。",
              "我们(wǒmen) 坐(zuò) 在(zài) 树下(shùxià) 喝茶(hēchá) 。", "晚上(wǎnshang) 我们(wǒmen) 回家(huíjiā) 。", "明天(míngtiān) 会(huì) 下雨(xiàyǔ) 。", "我们(wǒmen) 在(zài) 家(jiā) 看书(kànshū) 。"]}
LINES = {re.sub(r"\([^)]*\)| ", "", x): x for c in CUT.values() for x in c}


@shelf("glosses-draft")
def tree(tree):
    root = tree / "root"
    (root / "books").mkdir(parents=True)
    (root / "youtube" / "videos").mkdir(parents=True)
    for lib in ("lib", "youtube/lib"):
        os.symlink(str(ROOT / lib), str(root / lib))


def stand(s, cuts=True):
    scenes.LOADED["glosses-pages"].ready(s)
    import getstt
    import words
    import ytpages
    getstt.STT_DIR = str(s.tree / "nostt")
    ytpages.oembed_why = lambda _vid: ({}, "offline")
    words.available = lambda code: cuts and code in CUT
    words.line = lambda text, lang, reading="": LINES[text.replace(" ", "")] if cuts else ""


def said(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            code = fn(*a, **k)
        except SystemExit as e:
            code = e.code
    return {"code": code or 0, "out": out.getvalue()}


def paragraph(path, book):
    """check_batch over one paragraph's JSON: a program run once a paragraph, so what it has heard is emptied first."""
    import check_batch
    for heard in (check_batch.errors, check_batch.warns, check_batch.notes):
        heard.clear()
    return said(check_batch.main, str(path), book=str(book))


def annotations(video):
    """check_annotations as the command line gives it."""
    import check_annotations
    argv, sys.argv = sys.argv, ["check_annotations.py", str(video)]
    try:
        return said(check_annotations.main)
    finally:
        sys.argv = argv


def book(s):
    """The one book there is: its record, its phrases, and what Parseh's own two checkers say of it (each paragraph written
    out of the .tex as a chatbot would have sent it)."""
    import books
    import texparse
    import texwrite
    import verify_book
    d, = [p.parent for p in (s.tree / "root" / "books").rglob("book.json")]
    b, batch = books.Book(str(d)), []
    for ch in texparse.parse_book(b.main, b.lang):
        no = int(re.match(r"ch(\d+)", os.path.basename(ch.path)).group(1))
        for n, para in enumerate(ch.paragraphs):
            sents = [{"chunks": [dict({"fa": c.fa, "tr": c.tr, "voc": c.voc, "en": c.en}, **({"kana": c.kana} if getattr(c, "kana", "") else {}), **({"words": c.wordline} if getattr(c, "wordline", "") else {})) for c in x.chunks]} for x in para.subs]
            p = s.tree / ("ch%d_p%02d.json" % (no, n))
            p.write_text(json.dumps({"idx": n, "ch": no, "ann": {"sentences": sents}}, ensure_ascii=False), encoding="utf-8")
            r = paragraph(p, d)
            errors, note = re.search(r"\n(\d+) errors?, ", r["out"]), re.search(r"note\s+(\d+) of (\d+) chunks have no gloss yet", r["out"])
            batch.append({"at": [no, n], "chunks": sum(len(x["chunks"]) for x in sents), "code": r["code"], "errors": int(errors.group(1)), "blank": int(note.group(1)) if note else 0, "says": re.findall(r"ERROR[^\n]*", r["out"])})
    return {"where": str(d.relative_to(s.tree / "root")), "meta": json.loads((d / "book.json").read_text(encoding="utf-8")),
            "chapters": [[{f: r.get(f) or "" for f in ("macro", "fa", "kana", "tr", "voc", "en", "words")} for r in texwrite.read_chunks(str(p))] for p in sorted(d.glob("ch*.tex"))],
            "batch": batch, "verify": said(verify_book.main, str(d))}


def video(s):
    d, = [p.parent for p in (s.tree / "root" / "youtube" / "videos").rglob("video.json")]
    return {"meta": json.loads((d / "video.json").read_text(encoding="utf-8")), "segments": json.loads((d / "annotations.json").read_text(encoding="utf-8"))["segments"], "check": annotations(d)}


for name, cuts in (("glosses-draft", True), ("glosses-draft/no words", False)):
    at = scene(name, shelf="glosses-draft")(lambda s, cuts=cuts: stand(s, cuts))
    at.later("the book")(book)
    at.later("the video")(video)
