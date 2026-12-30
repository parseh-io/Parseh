# SPDX-License-Identifier: GPL-3.0-or-later
"""The dictionary on a device in the app: Italian in its own language, Persian in its own and in English, nothing in French or
Turkish; no translator here.  "paired": a computer that translates and glosses nothing."""
import scene as scenes
from scene import scene


def small(tree):
    import dictdoor_harness as H
    H.fixture(tree / "dict")
    H.bilingual_fixture(tree / "dict")
    for f in ("it", "ar", "ar.egy", "ar.lev"):
        (tree / "dict" / (f + ".db")).unlink(missing_ok=True)


def at(name, paired):
    @scene("dictionary-app/" + name)
    def _(s):
        s.door(small, app=True)
        scenes.LOADED["app"].bare()
        if paired:
            import syncjobs as J
            scenes.LOADED["glosses-pages"].partners([{"name": "Study computer", "can": True}])
            J.who_can = lambda kind, args: [{"id": "aaaa0", "name": "Study computer", "reachable": True, "accepts": True, "can": kind == "translate"}]
        from test_onlinedict_capture import ONE, WORD
        s.note("capture", ONE)
        s.note("word", WORD)
        s.note("path", "/dictionary/")


at("alone", False)
at("paired", True)
