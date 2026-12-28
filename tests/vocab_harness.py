#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The toolbox tests/vocab_list.mjs drives: tests/later_harness.py's tree (the
mini readers of English, Persian, Arabic, Japanese, Hindi and Chinese, the
three-chapter Persian and English books whose later chapters arrive on demand,
the videos), with what the vocabulary list is driven on added:

  * the REST OF THE MINI FIXTURE BOOKS built as readers -- Italian, French,
    German, Spanish, Turkish, Catalan -- so that every language's mini book is
    on the shelf;
  * a PERSIAN VIDEO whose vocabulary lines are in the books' macros, one word
    of it in three captions with two meanings, and a verb;
  * an ARABIC one the same way, right to left with its own verb labels;
  * a PERSIAN and an ITALIAN video whose vocabulary lines are PLAIN TEXT, as a
    video glossed before the macros writes them (a0.6.3 G6): words with their
    romanisation, a verb with its stems, a word written in a macro line too,
    a line that cannot be read with confidence and a note.  Made up for the
    test, in the shapes real videos write;
  * a PERSIAN VIDEO WITH NO VOCABULARY LINE (a0.8.5): one caption glossed with
    a meaning and nothing else, one not glossed at all -- the list says so and
    what gives it some;
  * a PERSIAN SOUND in place of a video (media.mp3, the studio fixture's
    greeting), with the macro captions: it has the list as a film has.

    python3 tests/vocab_harness.py build <tmp>     prints one line of JSON
    python3 tests/vocab_harness.py serve <tmp> <port>

Never touches the real books/, config/ or videos (later_harness serves through
tests/cardkit_harness.py's serve_it, which points every store at the tree).
"""
import contextlib
import io
import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "lib"))

FA_MACRO = "persian-words-b2c3d4"
AR_MACRO = "arabic-words-e5f6a7"
FA_PLAIN = "persian-plain-c4d5e6"
IT_PLAIN = "italian-plain-f7a8b9"
FA_BARE = "persian-bare-a1b2c3"
FA_SOUND = "persian-sound-d4e5f6"
# [text, meaning, vocabulary line]
FA_CAPS = [
    (0, "کتاب را دیدم", [("کتاب را", "the book", r"\dw{کتاب}{ketāb} book"),
                          ("دیدم", "I saw", r"\vb{دیدن}{didan}{بین}{bin}{دید}{did}{to see}")]),
    (2, "دوستم را دیدم", [("دوستم را", "my friend", r"\dw{دوست}{dust} friend"),
                           ("دیدم", "I met", r"\vb{دیدن}{didan}{بین}{bin}{دید}{did}{to meet}")]),
    (4, "كتاب خوب است", [("كتاب خوب", "a good book", r"\dw{كتاب}{ketāb} book; \dw{خوب}{xub} good"),
                          ("است", "is", "")]),
    (6, "باز دیدم", [("باز", "again", r"\pw{باز} again"),
                      ("دیدم", "I saw", r"\vb{دیدن}{didan}{بین}{bin}{دید}{did}{to see}")]),
]
AR_CAPS = [
    (0, "خرج الثعلب", [("خرج", "went out", r"\vb{خَرَجَ}{ḫaraja}{يَخْرُجُ}{yaḫruju}{خُرُوج}{ḫurūj}{to go out}"),
                        ("الثعلب", "the fox", r"\dw{ثَعْلَب}{ṯaʿlab} fox, pl. \pw{ثَعَالِب}")]),
    (3, "رأى الثعلب", [("رأى", "saw", r"\vb{رَأَى}{raʾā}{يَرَى}{yarā}{رُؤْيَة}{ruʾya}{to see}"),
                        ("الثعلب", "the fox", r"\dw{ثعلب}{ṯaʿlab} fox")]),
]


# [text, meaning, vocabulary line, transliteration]
FA_PLAIN_CAPS = [
    (0, "کتاب را خواندم", [("کتاب را", "the book", "کتاب ketāb book, + rā the object marker", "ketāb rā"),
                           ("خواندم", "I read", "خواندن xāndan · pres. خوان xān · past خواند xānd · to read", "xāndam")]),
    (2, "دست من", [("دست من", "my hand", "دست dast hand; من man I, me", "dast-e man")]),
    (4, "كتاب نیست", [("كتاب", "a book", "كتاب ketāb volume", "ketāb"),
                      ("نیست", "is not", "colloquial نی = نیست is not", "nist")]),
    (6, "خب", [("خب", "well", "// the speaker hesitates", "xob")]),
]
IT_PLAIN_CAPS = [
    (0, "Il pane è buono", [("Il pane", "the bread", "pane bread", ""), ("è buono", "is good", "buono – good, tasty", "")]),
    (2, "Vado al mercato", [("Vado", "I go", "andare · pres. vado · p.p. andato · to go", ""),
                            ("al mercato", "to the market", "mercato market; al = a + il", "")]),
    (4, "Buongiorno", [("Buongiorno", "good morning", "ciao hello", "")]),
]


def build(tmp):
    os.chdir(str(REPO))
    import books
    import later_harness
    import mobile_harness
    with contextlib.redirect_stdout(io.StringIO()) as said:
        later_harness.build(tmp)
    made = json.loads(said.getvalue().strip().splitlines()[-1])
    root = tmp / "root"
    for folder in ("italian", "french", "german", "spanish", "turkish", "catalan"):
        # the language's mini-<code>, by name: the Italian folder holds the names list's book as well, and which of the
        # two a listing gives first is the file system's
        src, = (REPO / "tests/fixtures/books" / folder).glob("mini-*")
        dst = root / "books" / folder / src.name
        if not dst.exists():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("reader", "audio"))
        mobile_harness.built_reader(dst)
        made["readers"][books.Book(str(dst)).lang.code] = "/books/%s/%s/reader/" % (folder, src.name)

    videos = root / "youtube" / "videos"
    film = videos / "english" / made["video"] / "media.mp4"

    def video(folder, vid, title, lang, caps, media=None):
        d = videos / folder / vid
        d.mkdir(parents=True, exist_ok=True)
        src = media or film
        os.symlink(str(src), str(d / ("media" + src.suffix)))
        (d / "video.json").write_text(json.dumps(
            {"id": vid, "url": "", "title": title, "title_native": title, "channel": "",
             "language": lang, "gloss": "en", "duration": "0:08"}), encoding="utf-8")
        segs = []
        for start, text, chunks in caps:
            segs.append({"start": start, "text": text, "chunks": [
                dict({"fa": c[0], "en": c[1]}, **({"voc": c[2]} if c[2] else {}),
                     **({"tr": c[3]} if len(c) > 3 and c[3] else {})) for c in chunks]})
        (d / "annotations.json").write_text(json.dumps(
            {"video": vid, "language": lang, "segments": segs}, ensure_ascii=False), encoding="utf-8")

    video("persian", FA_MACRO, "Persian words", "fa", FA_CAPS)
    video("arabic", AR_MACRO, "Arabic words", "ar", AR_CAPS)
    video("persian", FA_PLAIN, "Persian plain words", "fa", FA_PLAIN_CAPS)
    video("italian", IT_PLAIN, "Italian plain words", "it", IT_PLAIN_CAPS)
    video("persian", FA_BARE, "Persian unglossed", "fa",
          [(0, "کتاب را دیدم", [("کتاب را", "the book", ""), ("دیدم", "I saw", "")]),
           (2, "دوستم را دیدم", [])])
    video("persian", FA_SOUND, "Persian sound", "fa", FA_CAPS,
          media=REPO / "tests/fixtures/studio/audio/audio/greeting.mp3")
    made.update({"fa_macro": FA_MACRO, "ar_macro": AR_MACRO, "fa_plain": FA_PLAIN, "it_plain": IT_PLAIN,
                 "fa_bare": FA_BARE, "fa_sound": FA_SOUND})
    print(json.dumps(made, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "build":
        build(Path(sys.argv[2]))
    elif len(sys.argv) >= 4 and sys.argv[1] == "serve":
        os.chdir(str(REPO))
        import later_harness
        later_harness.serve(Path(sys.argv[2]), int(sys.argv[3]))
    else:
        raise SystemExit(__doc__)
