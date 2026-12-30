# SPDX-License-Identifier: GPL-3.0-or-later
"""THE LINE UNDER AN ARABIC SENTENCE, ON A COMPUTER: the words-line scenes' Arabic pack, made without the analyzer; and the same
with the analyzer's choices for the sentence, as a pack made with it has them (tests/words_arabic_line_harness.py choose)."""
import scene as sc
from scene import scene


def at(name, form, chosen=False):
    @scene("languages-arabic-line" + name, shelf="words-line-arabic")
    def go(s):
        import analyzer
        sc.LOADED["words"].stand(s, form)
        analyzer.available = lambda *_a, **_k: False
        if chosen:
            import words_arabic_line_harness
            words_arabic_line_harness.choose(s.tree)
        s.opens("/words/ar-en/study")


at("", False)
at("/chosen", False, True)
at("/the app", True)
