# SPDX-License-Identifier: GPL-3.0-or-later
"""The shelf of the clouds and the dictionary's sheet (page/reader-clouds.mjs, page/reader-pause.mjs): tests/mobile_harness.py's tree with small dictionaries of its own
(English, Persian, Arabic), videos of four captions (English, half of its phrases glossed; Persian, few; Japanese; Chinese; one of YouTube's), and Persian books with few glosses:
sparse-fa (one chapter; its chunks with every line, with a meaning alone, with a reading alone, with lines all empty), two-fa (two chapters, one chunk of four glossed in each),
front-fa (its first chapter all glossed, its second not at all)."""
import contextlib
import io
import json
import shutil

from scene import LOADED, scene, shelf

EN = [{"start": 0, "text": "Good morning, friends.", "plain": True}, {"start": 2, "text": "The market opens early.", "chunks": [["The market", "the place of the stalls", "market: where things are sold"], ["opens early."]]},
      {"start": 4, "text": "Bring a bag today.", "chunks": [["Bring a bag", "come with something to carry", "bag: a soft carrier"], ["today."]]}, {"start": 6, "text": "We buy fresh bread.", "chunks": [["We buy", "we pay for"], ["fresh bread."]]}]
FA = [{"start": 0, "text": "هیچ جایِ دُنیا تَروُ خُشک را", "chunks": [["هیچ جایِ دُنیا", "nowhere in the world", "جا jā place", "hič jā-ye donyā"], ["تَروُ خُشک را"]]},
      {"start": 2, "text": "مِثلِ ایران با هَم نِمی سوزانَند.", "chunks": [["مِثلِ ایران با هَم"], ["نِمی سوزانَند.", "do they burn"]]},
      {"start": 4, "text": "پَس اَز پَنج سال", "chunks": [["پَس اَز", "", "", "pas az"], ["پَنج سال"]]}, {"start": 6, "text": "سالِ نو در ایران", "chunks": [["سالِ نو"], ["در ایران"]]}]
JA = [{"start": 0, "text": "Hello everyone, welcome to today's lesson", "plain": True},
      {"start": 2, "text": "こんにちは、みなさん", "chunks": [["こんにちは、", "hello,", "こんにちは konnichiwa hello, good afternoon", "konnichiwa,", "こんにちは、"], ["みなさん", "everyone", "皆さん みなさん minasan everyone (polite)", "minasan", "みなさん"]]},
      {"start": 4, "text": "今日は 天気が いいですね", "chunks": [["今日は", "today", "今日 きょう kyō today", "kyō wa", "きょうは"], ["天気が", "the weather", "天気 てんき tenki weather", "tenki ga", "てんきが"], ["いいですね", "is nice, isn't it", "いい ii good", "ii desu ne", "いいですね"]]},
      {"start": 6, "text": "私は毎朝コーヒーを飲みます", "chunks": [["私は", "I", "私 わたし watashi I", "watashi wa", "わたしは"], ["毎朝", "every morning", "毎朝 まいあさ maiasa every morning", "maiasa", "まいあさ"], ["コーヒーを飲みます", "I drink coffee", "", "", "コーヒーをのみます"]]}]
ZH = [{"start": 0, "text": "Welcome back to the channel, today we learn Chinese at the tea house", "plain": True},
      {"start": 2, "text": "你好，我想要一杯茶", "chunks": [["你好，", "hello,", "你 nǐ you; 好 hǎo good", "nǐ hǎo"], ["我想要一杯茶", "I would like a cup of tea", "茶 chá tea", "wǒ xiǎng yào yì bēi chá"]]},
      {"start": 4, "text": "好的，你要什么茶", "chunks": [["好的，", "all right,", "好的 hǎo de all right", "hǎo de"], ["你要什么茶", "what tea do you want", "什么 shénme what", "nǐ yào shénme chá"]]},
      {"start": 6, "text": "绿茶，谢谢", "chunks": [["绿茶，", "green tea,", "绿茶 lǜchá green tea", "lǜchá"], ["谢谢", "thank you", "谢谢 xièxie thanks", "xièxie"]]}]
VIDEOS = {"en": ("english", "four-lines-d4e5f6", EN), "fa": ("persian", "persian-lines-a1b2c3", FA), "ja": ("japanese", "japanese-lines-d1e2f3", JA), "zh": ("chinese", "chinese-lines-e4f5a6", ZH), "youtube": ("english", "yTbUfFeR1ng", EN)}
DICTS = {"en": [("old", "", "adj", "of great age"), ("market", "", "noun", "a place of buying and selling"), ("bag", "", "noun", "a soft carrier")],
         "fa": [("هیچ", "hič", "det", "no, none\nnothing"), ("جا", "jā", "noun", "place\nroom, space\nseat"), ("دنیا", "donyā", "noun", "world\nthe earth"), ("مثل", "mesl", "noun", "like, as\nexample\nproverb"), ("ایران", "irān", "name", "Iran"), ("سال", "sāl", "noun", "year\nage")],
         "ar": [("خرج", "ḵaraja", "verb", "to go out\nto leave\nto emerge"), ("ثعلب", "ṯaʿlab", "noun", "fox", "الثعلب")]}
SPARSE = r"""\chapopen{۱}

\parstart{۱.۱}{هیچ جایِ دُنیا}
\parnum{۱.۱}
\begin{frank}
\ch{}{هیچ جایِ دُنیا}{hič jā-ye donyā}{\dw{جا}{jā} place, \nobreak+\,ezafe \textit{-ye}}{nowhere in the world}
\chp{}{تَروُ خُشک را}
\chp{}{مِثلِ ایران با هَم}
\ch{}{نِمی سوزانَند}{}{}{do not burn}
\ch{}{پَس اَز}{pas az}{}{}
\ch{}{پَنج سال}{}{}{}
\chp{}{سالِ نو}
\end{frank}
"""
ROWS = [("هیچ جایِ دُنیا", "hič jā-ye donyā", r"\dw{جا}{jā} place", "nowhere in the world"), ("تَروُ خُشک را", "tar-o xošk rā", r"\dw{تر}{tar} wet", "the wet and the dry"),
        ("مِثلِ ایران با هَم", "mesl-e irān bā ham", r"\dw{مثل}{mesl} like", "like in Iran, together"), ("پَس اَز پَنج سال", "pas az panj sāl", r"\dw{سال}{sāl} year", "after five years")]


def chapter(num, glossed, paras=1):
    out = "\\chapopen{%s}\n\n" % num
    for p in range(paras):
        out += "\\parstart{%s.%d}{هیچ جایِ دُنیا}\n\\parnum{%s.%d}\n\\begin{frank}\n" % (num, p + 1, num, p + 1)
        for i, (fa, tr, voc, en) in enumerate(ROWS):
            out += "\\ch{}{%s}{%s}{%s}{%s}\n" % (fa, tr, voc, en) if p * 4 + i in glossed else "\\chp{}{%s}\n" % fa
        out += "\\end{frank}\n\n"
    return out


BOOKS = {"sparse-fa": [SPARSE], "two-fa": [chapter("۱", [0]), chapter("۲", [0])], "front-fa": [chapter("۱", [0, 1, 2, 3]), chapter("۲", [], 3)]}


@shelf("clouds")
def tree(tree):
    import lookup
    import mobile_harness
    with contextlib.redirect_stdout(io.StringIO()) as said:
        mobile_harness.build(tree)
    made = json.loads(said.getvalue().strip().splitlines()[-1])
    (tree / "dict").mkdir(exist_ok=True)
    for code, rows in DICTS.items():
        c = lookup.create(str(tree / "dict" / (code + ".db")))
        for i, (head, tr, pos, sense, *forms) in enumerate(rows, 1):
            c.execute("INSERT INTO entry (id, headword, translit, pos, sense) VALUES (?,?,?,?,?)", (i, head, tr, pos, sense))
            c.executemany("INSERT INTO form (form, entry_id, note) VALUES (?,?,'')", [(f, i) for f in [head] + forms])
        c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", [("lang", code), ("source", "a test dictionary"), ("licence", "none")])
        c.commit()
        c.close()
    videos = tree / "root/youtube/videos"
    for key, (folder, vid, captions) in VIDEOS.items():
        d, film = videos / folder / vid, key != "youtube"
        d.mkdir(parents=True)
        if film:
            shutil.copy2(videos / "english" / made["video"] / "media.mp4", d / "media.mp4")
        lang = "en" if key == "youtube" else key
        segs = [{"start": s["start"], "text": s["text"], "plain": True} if s.get("plain") else
                {"start": s["start"], "text": s["text"], "chunks": [{f: v for f, v in zip(("fa", "en", "voc", "tr", "kana"), c) if v} for c in s["chunks"]]} for s in captions]
        (d / "video.json").write_text(json.dumps({"id": vid, "url": "" if film else "https://www.youtube.com/watch?v=" + vid, "title": key, "title_native": key, "channel": "", "language": lang, "gloss": "en", "duration": "0:08"}), encoding="utf-8")
        (d / "annotations.json").write_text(json.dumps({"video": vid, "language": lang, "segments": segs}, ensure_ascii=False), encoding="utf-8")
    for slug, chapters in BOOKS.items():
        b = tree / "root/books/persian" / slug
        shutil.copytree(mobile_harness.REPO / "tests/fixtures/books/persian/mini-fa", b, ignore=shutil.ignore_patterns("reader", "source", "ch1.tex"))
        meta = json.loads((b / "book.json").read_text(encoding="utf-8"))
        (b / "book.json").write_text(json.dumps(dict(meta, slug=slug), ensure_ascii=False), encoding="utf-8")
        main = (b / "main.tex").read_text(encoding="utf-8")
        (b / "main.tex").write_text(main.replace("\\input{ch1.tex}\n", "".join("\\input{ch%d.tex}\n" % (k + 1) for k in range(len(chapters)))), encoding="utf-8")
        for k, text in enumerate(chapters):
            (b / ("ch%d.tex" % (k + 1))).write_text(text, encoding="utf-8")
        mobile_harness.built_reader(b)
    LOADED["reader-shelf"].old_reader(tree)                   # the English book with the reader a0.4.4 built, which nothing builds again
    readers = LOADED["reader-shelf"]
    readers.edited(tree, "english", "cloud-en", "mini-en", readers.bare_chunk)      # its first chunk glossed by nobody; and the old one so
    bare = tree / "root/books/english/old-bare-en"
    shutil.copytree(bare.parent / "old-en", bare)
    page = bare / "reader/index.html"
    text = readers.once(page.read_text(encoding="utf-8"), '<div class="voc"><bdi lang="en" dir="ltr" class="v">old</bdi> <i>oʊld</i> having lived a long time</div>', "")
    page.write_text(readers.once(text, r'"ðə oʊld mæn","\\dw{old}{oʊld} having lived a long time","the old man"', '"","",""'), encoding="utf-8")


def at(name, path):
    @scene("clouds/" + name, shelf="clouds")
    def go(s):
        s.door()
        s.opens(path)


for _k, (_f, _v, _c) in VIDEOS.items():
    at("video-" + _k, "/youtube/v/%s/" % _v)
for _k, _p in {"en": "english/mini-en", "fa": "persian/mini-fa", "ar": "arabic/mini-ar", "hi": "hindi/mini-hi", "old-en": "english/old-en", "old-bare-en": "english/old-bare-en", "cloud-en": "english/cloud-en", **{s: "persian/" + s for s in BOOKS}}.items():
    at("book-" + _k, "/books/%s/reader/" % _p)
