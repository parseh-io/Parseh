# SPDX-License-Identifier: GPL-3.0-or-later
"""The app's device with a seeded shelf (tests/app_device.py: built readers in six languages, a video, three decks, two
studio documents), its real pages opened."""
from scene import scene, shelf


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
