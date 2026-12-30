# SPDX-License-Identifier: GPL-3.0-or-later
"""Documents of flashcards to be enlarged (page/exercises-zoom.mjs): in Persian (a Jolly card longer than any window, a small
picture, a large photograph), in English (blocks justified and set on the right, a table, a picture 40% wide and a recording),
in Japanese, and cards with footnotes."""
import struct
import zlib

from scene import scene

TEXTS = {
    'Persian': '''---
title: Cards in Persian
target: fa
lang: en
---

:::exercise flashcard
card-type: vocab
target: [خداحافظ]{tl}
transliteration: xodâhâfez
meaning: goodbye
context: said on leaving, to anyone, at any hour of the day or of the night
:::

:::exercise flashcard
card-type: jolly
front-primary: [سلام]{tl}
front-secondary: |
  [
    مریم: آیپدِ جدید خریدی؟⏎
    لیلا: آره.⏎
    مریم: مبارکه. چطوره؟⏎
    لیلا: خیلی خوبه. کار کردن باهاش آسونه و سُرعَتِشَم خیلی بالاست، مثلِ آیفونه.
    ]{tl}
back-secondary: |
  [
    Maryam: Did you buy the new iPad?⏎
    Leila: Yeah.⏎
    Maryam: Congratulations. How is it?⏎
    Leila: It is really good. It is easy to work with and it is really fast too, just like the iPhone.
    ]{la}
front-secondary-size: 175
front-secondary-shade: primary
:::

:::exercise flashcard
card-type: vocab
front-image: images/swatch.png
target: [آبی]{tl}
transliteration: âbi
meaning: blue, the colour of the sky and of the sea on a clear day
:::

:::exercise flashcard
card-type: opposites
target: [بزرگ]{tl}
transliteration: bozorg
opposite: [کوچک]{tl}
opposite-transliteration: kuchak
notes: big and small, said of things and of people
:::

:::exercise flashcard
card-type: jolly
front-secondary: |
  [
    لیلا شانزده ساله است. وقتی به دبیرستان می رود، آیفون و آیپدش را با خود می برد. لیلا در طولِ راه از همه چیز عکس می گیرد، ایمیل هایش را می خواند و به موسیقی گوش می دهد.⏎
    بر خلافِ پدرش، او وسایل و تکنولوژی های جدید را خیلی دوست دارد و کارکردن با آنها برایش آسان است. گاهی به والدینش استفاده از فناوریِ های جدید را یاد می دهد و حتّی بیشتر و بهتر از معلّم هایش دربارۀ استفاده از این ابزارها می داند! به نظرِ لیلا، کلاسِ بدونِ کامپیوتر و تکنولوژی کسل کننده است، امّا به نظرِ بعضی از معلّم هایش، استفادۀ زیاد از این نوع فناوری ها در کلاس و به ویژه بازی هایِ کامپیوتری اتلافِ وقت است.⏎
    لیلا و همکلاسی هایش به راحتی اطّلاعات را از وبسایت ها پیدا می کنند و حتّی تمرین هایشان را آنلاین انجام می دهند.⏎
    آنها روزها و ماه ها منتظرِ ابزارهایِ جدید می مانند. وقتی مدلِ جدیدی می آید، به فروشگاه هایِ بزرگ مانند اپل می روند، ساعت ها در صف می ایستند و در همان روزِ اوّل، وسیلۀ دوست داشتنیِ جدیدشان را می خرند.
    ]{tl}
back-secondary: |
  [
    Leyla is sixteen years old. When she goes to school, she takes her iPhone and iPad with her. All along the way Leyla takes photos of everything, reads her e-mails and listens to music.
    ]{la}
front-secondary-size: 175
front-secondary-shade: primary
:::

:::exercise flashcard
card-type: vocab
front-image: images/photo.png
target: [عکس]{tl}
transliteration: aks
meaning: a photograph
:::
''',
    'English': '''---
title: Cards in English
target: en
lang: it
---

:::exercise flashcard
card-type: vocab
target: [to take off]{tl}
transliteration: tu teɪk ɒf
meaning: decollare, togliersi (un vestito)
context: The plane took off at six; he took off his coat as soon as he came in.
:::

:::exercise flashcard
card-type: jolly
front-primary: [to look forward to]{tl}
back-primary: |
  [
    Right-aligned block, a second line of it.
    ]{la align=right}
back-secondary: |
  [
    Aspettare qualcosa con piacere: si usa con il gerundio o con un nome, mai con l'infinito, e di solito al presente progressivo nelle lettere.⏎
    I'm looking forward to seeing you.
    ]{la}
:::

:::exercise flashcard
card-type: vocab
target: [Carbonic acid (H2CO3)]{tl}
meaning: acido carbonico, in acqua
context: The plane took off at six.
:::

:::exercise flashcard
card-type: jolly
front-primary: [a table]{tl}
back-secondary: |
  | single | plural | article |
  |---|---|---|
  | child | kids | the |
  | mouse | mice | a |
:::

:::exercise flashcard
card-type: jolly
front-primary: |
  ![An apple](images/starter-apple.svg){width=40 align=center}
front-secondary: What is it? Say it aloud, with its article.
back-primary: [an apple]{tl}
back-secondary: |
  ![A chime for a right answer](audio/starter-chime.mp3)
:::
''',
    'Japanese': '''---
title: Cards in Japanese
target: ja
lang: en
---

:::exercise flashcard
card-type: vocab
target: [速い]{kana:はやい translit:hayai}
reading: はやい
transliteration: hayai
meaning: fast, quick
context: of motion; not 早い, which is early
:::

:::exercise flashcard
card-type: jolly
front-primary: [足が速い]{tl}
front-secondary: |
  [
    古池や⏎
    蛙飛び込む⏎
    水の音、これは新しいノートで、まだ何も書いてありません。長い行が折り返すかどうかを見るための文です。
    ]{tl}
back-secondary: |
  [
    The old pond; a frog jumps in; the sound of the water. A long line to see whether it wraps on the card.
    ]{la}
:::
''',
    'footnotes': '''---
title: Cards with footnotes
target: fa
lang: en
---

:::exercise flashcard
card-type: vocab
target: [سلام]{tl}
meaning: hello, the everyday greeting said at any hour of the day or night[^a]
context: a long line of context so that the footnote mark sits close to the right edge of the card here[^b]
:::

:::exercise flashcard
card-type: jolly
front-primary: [خداحافظ]{tl}
back-secondary: |
  [
    A[^c] block set on the left, its mark at the very start of its first line, by the card's left edge.
    ]{la align=left}
:::

[^a]: A long footnote about greetings in Persian, which goes on and on so that its cloud is as wide as a cloud may be, thirty ems or so, and wraps.
[^b]: Another long footnote, placed at the right edge of the card, whose cloud would stick out past the card's edge when it is centred on its mark.
[^c]: A footnote at the start of a line set on the left, whose cloud would stick out past the left edge of the window when it is centred on its mark.
''',
}


def png(w, h, colour):
    """A picture of one colour."""
    part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    row = b"\0" + bytes(colour) * w
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(row * h, 1)) + part(b"IEND", b"")


# one smaller than the card, drawn at its own size, and one as a camera takes it, shrunk on the card
PICTURES = {"swatch.png": (60, 40, (60, 120, 200)), "photo.png": (1600, 1200, (68, 170, 119))}


def cards(name):
    @scene("exercises/zoom: cards in " + name)
    def _(s):
        d = s.door()
        doc = s.note("doc", d.post("/studio/api/docs", {"markdown": TEXTS[name]}).json["meta"]["id"])
        for file, how in PICTURES.items() if name == "Persian" else ():
            data = png(*how)
            r = d.raw("POST", "/studio/api/docs/%s/images?name=%s" % (doc, file), data, {"host": "127.0.0.1:8000", "content-type": "image/png", "content-length": len(data)})
            if r.status != 201:
                raise AssertionError(r.text)
        s.opens("/studio/doc/" + doc)


for _name in TEXTS:
    cards(_name)
