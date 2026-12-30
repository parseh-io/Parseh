# SPDX-License-Identifier: GPL-3.0-or-later
"""THE LINE IN OUR LETTERS UNDER A SENTENCE (a0.8.5), each over the words tree with one pack and dictionary made again, no
analyzer installed: Persian «با این کار احساس می‌کنم کنارت هستم.» (tests/words_translit_harness.py: کنارت with another reading
and a spoken form); the same with ادوارد, which only the KaamelDict list knows (tests/words_sounds_harness.py); «کتاب من با
حرفِ بزرگ شروع می‌شود.», of the real builder, with the parse's ezafe on کتاب (tests/words_ezafe_device.py); Arabic «كتبت رسالة
طويلة إلى كريمو في المساء.» (tests/words_arabic_line_harness.py); a Hindi, a Chinese and a Japanese one
(tests/words_otherlines_harness.py); احساس split into a noun and a verb (tests/words_guess_harness.py); a word that nobody
reads, in Persian and in Arabic (tests/words_readings_harness.py)."""
import scene as sc
from scene import scene, shelf


@shelf("words-line")
def line_tree(tree):
    import words_translit_harness
    words_translit_harness.build(tree)


@shelf("words-line-sounds")
def sounds_tree(tree):
    import words_sounds_harness
    import words_translit_harness as WT
    was = WT.SENT, WT.DICT
    try:
        words_sounds_harness.build(tree)
    finally:
        WT.SENT, WT.DICT = was


@shelf("words-line-ezafe")
def ezafe_tree(tree):
    import words_ezafe_device
    import words_harness
    words_harness.build(tree)
    words_ezafe_device.device(tree)


@shelf("words-line-arabic")
def arabic_tree(tree):
    import words_arabic_line_harness
    words_arabic_line_harness.build(tree)


@shelf("words-line-others")
def others_tree(tree):
    import words_otherlines_harness
    words_otherlines_harness.build(tree)


@shelf("words-line-split")
def split_tree(tree):
    import words_guess_harness
    import wordstore
    words_guess_harness.build(tree)
    f = tree / "words" / "fa-en" / "schedule" / wordstore.file_of("احساس")
    f.write_text(f.read_text(encoding="utf-8").replace("2026-02-01", "2026-01-14"), encoding="utf-8")     # due on the scenes' day


@shelf("words-line-unread")
def unread_tree(tree):
    import words_readings_harness
    words_readings_harness.build(tree)


def W():
    return sc.LOADED["words"]


def at(name, shelf_, path, app=False, **settings):
    def go(s):
        import analyzer
        W().stand(s, app)
        analyzer.available = lambda *_a, **_k: False
        if settings:
            W().settings(s, path.split("/")[2], **settings)
        s.opens(path)
    scene("words-line/" + name, shelf=shelf_)(go)


for app in (False, True):
    for d in ("production", "comprehension"):
        at(("app/" if app else "") + d, "words-line", "/words/fa-en/study", app, direction=d)
at("Italian", "words-line", "/words/it-en/study")
at("a list's sound", "words-line-sounds", "/words/fa-en/study", direction="production")
at("app/ezafe", "words-line-ezafe", "/words/fa-en/study", True, direction="production")
at("app/Arabic", "words-line-arabic", "/words/ar-en/study", True)
for code in ("hi", "zh", "ja"):
    for app in (False, True):
        at(("app/" if app else "") + code, "words-line-others", "/words/%s-en/study" % code, app)
at("a noun and a verb", "words-line-split", "/words/fa-en/study")
at("unread", "words-line-unread", "/words/fa-en/study", direction="production")
