# SPDX-License-Identifier: GPL-3.0-or-later
"""The seeded shelf (scenes/device.py) in a phone's browser, for page/offline-away.mjs: what the page says of a computer that does not answer."""
from scene import scene


@scene("offline/pages", shelf="device")
def pages(s):
    import activity
    activity.clear()
    s.door()
    made = s.made()
    en = made["decks"]["en"]
    s.note("deck", "/exercises/deck/%s/%s/" % (en["folder"], en["slug"]))
    s.opens("/?mode=mobile")


@scene("offline/kept", shelf="device")
def kept(s):
    """The same, for what a phone keeps (page/offline-kept.mjs): the narrated book, another, and the video."""
    import activity
    activity.clear()
    s.door()
    s.note("book", "/books/english/mini-en/reader/")
    s.note("others", ["/%s/" % p.parent.relative_to(s.tree / "root").as_posix() for p in sorted((s.tree / "root/books").glob("*/*/reader/index.html")) if "mini-en" not in str(p)])
    s.note("video", "/youtube/v/%s/" % next(p.parent.name for p in sorted((s.tree / "root/youtube/videos/english").glob("*/video.json"))))


@kept.later("the recording is taken away")
def taken(s):
    (s.tree / "root/books/english/mini-en/audio/slow.wav").unlink()
