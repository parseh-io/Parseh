# SPDX-License-Identifier: GPL-3.0-or-later
"""The shelves things are looked for on (page/hub-shelves.mjs): tests/shelffind_harness.py's sixty videos in eight channels and four languages, four books, two documents of the studio."""
import contextlib
import io

from scene import LOADED, scene, shelf

# what is typed is compared folded, in the page and in Parseh: each of these the same in both
SAMPLES = ["Café crème", "CAFÉ", "Yağmurlu bir kış", "İYİ", "ёлка", "كتاب علي", "کتاب علی", "می‌خواهم بروم", "مدرسة", "ﻛﺘﺎﺏ", "إسلام", "كَتَبَ", "۱۲۳", "٤٥", "ΟΔΟΣ", "がか", "ﾊﾟﾘ", "ＡＢＣ", "शहऱ", "  two   spaces ",
           "نامه‌ٔ", "ـــکتاب", "‏mark", "Straße ÄÖÜ", "L·L avui", "Où çà", "perché", "¿Mañana?", "中文 標題", "ਪੰਜਾਬੀ"]


@shelf("shelves")
def shelves(tree):
    import shelffind_harness
    with contextlib.redirect_stdout(io.StringIO()):
        shelffind_harness.build(tree)


def at(name, app):
    @scene("shelves/" + name, shelf="shelves")
    def go(s):
        s.door(app=app)
        if not app:
            LOADED["app"].bare()
        LOADED["app"].shelf_is(s.tree)
        import languages
        m = s.made()
        s.note("videos", m["videos"])
        s.note("docs", [d["id"] for d in m["docs"]])
        s.note("folds", [[x, languages.find_fold(x)] for x in SAMPLES])
        s.opens("/youtube/")


at("computer", False)
at("app", True)
