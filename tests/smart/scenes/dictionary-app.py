# SPDX-License-Identifier: GPL-3.0-or-later
"""The dictionary on a device in the app: Italian in its own language, Persian in its own and in English, nothing in French or
Turkish; no translator here.  "paired": a computer that translates and glosses nothing."""
import urllib.parse

import scene as scenes
from scene import scene


def small(tree):
    import dictdoor_harness as H
    H.fixture(tree / "dict")
    H.bilingual_fixture(tree / "dict")
    for f in ("it", "ar", "ar.egy", "ar.lev"):
        (tree / "dict" / (f + ".db")).unlink(missing_ok=True)


# an invented word and its page on the site of Dehkhoda, as the browser's extension hands it over
WORD = "قلمک"
ONE = {"state": "entry", "source": "dehkhoda", "word": WORD, "url": "https://dehkhoda.ut.ac.ir/en/dictionary/" + urllib.parse.quote(WORD), "content": {"summary": {"shown": 1, "total": 1}, "blocks": [
    {"key": "900001", "dictionary": "لغت‌نامۀ دهخدا", "headword": WORD, "pron": "[ قَ لَ مَ ]", "source": "لغت‌نامه دهخدا", "pos": "اِ مصغر",
     "body": "[ قَ لَ مَ ] (اِ مصغر) قلمی خرد که بدان نویسند. (فرهنگ ساختگی). || نامی ساختگی برای گیاهی. (یادداشت ساختگی). || هر چیز باریک و دراز."}]}}


def at(name, paired):
    @scene("dictionary-app/" + name)
    def _(s):
        s.door(small, app=True)
        scenes.LOADED["app"].bare()
        if paired:
            import syncjobs as J
            scenes.LOADED["glosses-pages"].partners([{"name": "Study computer", "can": True}])
            J.who_can = lambda kind, args: [{"id": "aaaa0", "name": "Study computer", "reachable": True, "accepts": True, "can": kind == "translate"}]
        s.note("capture", ONE)
        s.note("word", WORD)
        s.note("path", "/dictionary/")


at("alone", False)
at("paired", True)
