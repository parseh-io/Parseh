# SPDX-License-Identifier: GPL-3.0-or-later
"""A shelf for a0.8.3 item 8 (which books and videos a pack uses): Italian glossed in English, a book and two videos,
one of them badly glossed, for the real builder (lib/wordpack.py) to read.

    shelf(books_dir, videos_dir)     puts the book and the two videos there
    corpus_and_dict()                (corpus rows, dictionary entries) for test_wordpack.make_corpus / make_dict

The book "Il cane e il gatto" and the video "Un buon film" are glossed well; the video "Un film tradotto male" is
glossed badly (its meanings name the dog and the cat, the rest is wrong).  cane and gatto have Tatoeba pairs too, so
they keep sentences whatever is left out; pesce ("fish") has no sentence but the bad video's, so leaving that video out
leaves it with none."""
import json
import os
import shutil

HERE = os.path.dirname(os.path.realpath(__file__))

BOOK = ("cane-gatto", "Il cane e il gatto")
GOOD = ("vgood", "Un buon film")
BAD = ("vbad", "Un film tradotto male")

BOOK_CHUNKS = [("Il cane del pastore guarda le pecore nel prato.", "The shepherd's dog watches the sheep in the meadow."),
               ("Il gatto della nonna dorme vicino al fuoco.", "Grandmother's cat sleeps near the fire.")]
GOOD_CHUNKS = [("Il cane del film salta sopra il muro alto.", "The dog in the film jumps over the high wall."),
               ("Il gatto del film guarda la pioggia dalla finestra.", "The cat in the film watches the rain from the window.")]
# glossed badly: whoever glossed it guessed
BAD_CHUNKS = [("Il cane corre dietro alla palla rossa.", "The dog eats the blue house quickly."),
              ("Il gatto beve il latte in cucina.", "The cat sings a song on the roof."),
              ("Il pesce di Tom dorme sempre sul divano.", "Tom's fish always flies over the sofa."),
              ("Mio padre porta il pesce al parco ogni giorno.", "My father takes the fish to the moon every night."),
              ("Il pesce del vicino mangia tutta la notte.", "The neighbour's fish sings all day.")]


def _chapter(rows):
    t = "\\chapopen{1}\n\n\\parstart{1.1}{%s}\n\\parnum{1.1}\n\\begin{frank}\n" % rows[0][0]
    for src, en in rows:
        t += "\\ch{}{%s}{}{}{%s}\n" % (src, en)
    return t + "\\end{frank}\n\n\\parend\n"


def book(books_dir, slug=BOOK[0], title=BOOK[1], rows=BOOK_CHUNKS):
    src = os.path.join(HERE, "fixtures", "books", "italian", "mini-it")
    d = os.path.join(books_dir, "italian", slug)
    os.makedirs(d)
    for name in ("main.tex",):
        shutil.copy(os.path.join(src, name), d)
    with open(os.path.join(src, "book.json"), encoding="utf-8") as f:
        meta = json.load(f)
    meta.update({"slug": slug, "title": title, "title_latin": title, "gloss": "en"})
    with open(os.path.join(d, "book.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False)
    with open(os.path.join(d, "ch1.tex"), "w", encoding="utf-8") as f:
        f.write(_chapter(rows))
    return d


def video(videos_dir, vid, title, rows):
    d = os.path.join(videos_dir, "italian", vid)
    os.makedirs(d)
    with open(os.path.join(d, "video.json"), "w", encoding="utf-8") as f:
        json.dump({"id": vid, "title": title, "language": "it", "gloss": "en"}, f, ensure_ascii=False)
    segs = [{"start": 5 * i, "chunks": [{"fa": src, "en": en}]} for i, (src, en) in enumerate(rows)]
    with open(os.path.join(d, "annotations.json"), "w", encoding="utf-8") as f:
        json.dump({"video": vid, "segments": segs}, f, ensure_ascii=False)
    return d


def shelf(books_dir, videos_dir):
    book(books_dir)
    video(videos_dir, GOOD[0], GOOD[1], GOOD_CHUNKS)
    video(videos_dir, BAD[0], BAD[1], BAD_CHUNKS)


def corpus_and_dict():
    import test_wordfilter as TF
    import test_wordpack as TWP
    # pesce is in the corpus only in sentences too short to teach it: a word of the pack whose sentences come from
    # the shelf alone
    rows = TF.CANE + TF.GATTO + TWP.FILLER_IT + [("Pesce fresco!", "Fresh fish!"), ("Il pesce.", "The fish.")]
    entries = TWP.ITALIAN_DICT + [(20, "gatto", "noun", "cat", ["gatti"]), (21, "pesce", "noun", "fish", ["pesci"]),
                                  (22, "dalla", "prep", "from the", [])]
    return rows, entries
