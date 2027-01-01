# SPDX-License-Identifier: GPL-3.0-or-later
"""The app's device with a seeded shelf (tests/app_device.py: built readers in six languages, a video, three decks, two
studio documents), its real pages opened."""
from scene import LOADED, scene, shelf


@shelf("device")
def device(tree):
    import app_device
    app_device.build(tree, "seeded")


def app(name, path):
    @scene("device/" + name, shelf="device")
    def at(s):
        s.door(app=True)
        s.opens(path(s.made()))


app("deck", lambda m: "/exercises/deck/%(folder)s/%(slug)s/" % m["decks"]["en"])
app("study", lambda m: "/exercises/deck/%(folder)s/%(slug)s/study" % m["decks"]["fa"])
app("editor", lambda m: "/studio/doc/%s/edit" % m["docs"][1]["id"])
app("reader", lambda m: m["readers"]["en"])
app("reader-ja", lambda m: m["readers"]["ja"])

app("shelf", lambda _m: "/m/books/")
app("decks", lambda _m: "/exercises/")


def plain(name, path):
    """The same shelf on a computer: no app mode."""
    @scene("device/%s, no app" % name, shelf="device")
    def at(s):
        s.door()
        s.opens(path)


plain("shelf", "/books/")
plain("decks", "/exercises/")


@scene("device/every door", shelf="device")
def every_door(s):
    """The same shelf on a computer, and the address of every page of Parseh there."""
    s.door()
    LOADED["app"].bare()
    m = s.made()
    deck = "/exercises/deck/%(folder)s/%(slug)s" % m["decks"]["en"]
    import settingspage
    s.note("doors", {
        "/books/": "books/library.html", m["readers"]["en"]: "books/reader.html", m["readers"]["fa"]: "books/reader.html", "/books/add/": "books/adding.html",
        "/youtube/": "videos/finding-a-video.html", "/youtube/v/%s/" % m["video"]: "videos/the-player.html", "/youtube/add/": "videos/adding-a-video.html",
        "/m/books/": "getting-started/mobile-mode.html", "/m/videos/": "getting-started/mobile-mode.html",
        "/studio/": "studio/library.html", "/studio/prompt": "studio/llm-prompt.html", "/studio/new": "studio/editor.html",
        "/exercises/": "exercises/decks-page.html", deck + "/": "exercises/deck-page.html", deck + "/study": "exercises/studying.html", deck + "/cram": "exercises/cram.html",
        "/words/?all": "words/index.html", "/words/it-en/export": "words/backup-and-export.html", "/texts/": "texts/index.html", "/dictionary/": "lookup-and-languages/dictionary-door.html",
        "/anki/sync/": "cards-and-anki/card-store.html", "/settings/": "", "/later/": "", "/licences/": ""})
    import nastaliqwords
    s.note("nastaliq", [w for _k, w in nastaliqwords.WORDS])
    s.note("persian", m["readers"]["fa"])
    s.note("reader", m["readers"]["en"])
    s.note("player", "/youtube/v/%s/" % m["video"])
    s.note("deck", deck + "/")
    s.note("document", "/studio/doc/" + m["docs"][-1]["id"])
    s.note("settings", [d[0] for d in settingspage.DOORS])
    s.opens("/")
