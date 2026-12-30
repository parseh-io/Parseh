# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings while something is installed, and a stretch glossed by Parseh itself (page/mend-b.mjs).

What installs (gigabytes, pip) is a stand-in that says how far it is each second until it is stopped; the glosses are
tests/glossjob_harness.py's stand-in seam, a second a sentence.  The book is that harness's Persian fixture with its
chapter twice, so the second is a file the page fetches when it is wanted; the video is its fixture video, with a sound
of this computer's, so that YouTube is not asked for one."""
import os
import shutil
import sys
import time
from pathlib import Path

from scene import scene, shelf


def busy(module, stopped):
    """module.build, or its _work, as an install that never comes to its end: a line each second."""
    def work(*_a, **_k):
        n = 0
        while not module._cancel.is_set():
            n += 1
            module._note(now="Fetching, second %d" % n)
            time.sleep(1)
        stopped()
    return work


@scene("mend-b/sentence model")
def sentence_model(s):
    s.door()
    import download
    import getsentmodel

    def stopped():
        raise download.Cancelled()
    getsentmodel.cannot_run = lambda: ""
    getsentmodel.build = busy(getsentmodel, stopped)
    s.opens("/settings/sentence-model/")


@scene("mend-b/analyzers")
def analyzers(s):
    s.door()
    import getanalysis
    getanalysis.cannot_run = lambda: ""
    getanalysis._work = busy(getanalysis, lambda: getanalysis._note(state="stopped", now=""))
    s.doors.post("/settings/api/analysis/get", {"items": ["udpipe:it"]})
    s.opens("/settings/analysis/")


def fetching(*_a, say=print, cancel=None, **_k):
    """A download that never comes to its end: a line each second, until it is stopped."""
    import download
    n = 0
    while not cancel.is_set():
        n += 1
        say("Fetching, second %d" % n)
        time.sleep(1)
    raise download.Cancelled()


@scene("mend-b/pictograms")
def pictograms(s):
    s.door()
    import getarasaac
    getarasaac.build = fetching
    getarasaac.plan = lambda *_a, **_k: {"ok": True, "download": 1048576, "kept": 1048576, "disk_peak": 0}
    s.doors.post("/settings/api/arasaac/get", {"locales": ["en"]})
    s.opens("/settings/arasaac/")


@scene("mend-b/speech")
def speech(s):
    s.door()
    import getstt
    getstt.build = fetching
    getstt.unavailable_reason = lambda: ""
    getstt.GPU_PLATFORMS = ()                       # the graphics card is not looked at: a program of its own would do it
    s.doors.post("/lookup/api/getspeech", {"key": "runtime"})
    s.opens("/settings/speech/")


@scene("mend-b/reading help")
def reading_help(s):
    s.door()
    import getsyn
    import serve
    getsyn.get = fetching
    serve.reading_plan = lambda *_a, **_k: {"download": None, "disk_peak": 0}
    s.doors.post("/lookup/api/getsyn", {})
    s.opens("/settings/reading-help/")


BOOK = "/books/persian/mini-fa/reader/"
VIDEO = "fA6bK2mQ8sT"


@shelf("mend-b-gloss")
def gloss_tree(tree):
    import glossjob_harness
    import mobile_harness
    glossjob_harness.build(tree)
    book = Path(tree) / "root" / "books" / "persian" / "mini-fa"
    ch = (book / "ch1.tex").read_text(encoding="utf-8")
    two = ch.replace("\\chapopen{۱}", "\\chapopen{۲}").replace("{۱.", "{۲.")
    (book / "ch2.tex").write_text(two, encoding="utf-8")
    main = (book / "main.tex").read_text(encoding="utf-8")
    (book / "main.tex").write_text(main.replace("\\input{ch1.tex}", "\\input{ch1.tex}\n\\input{ch2.tex}"), encoding="utf-8")
    mobile_harness.built_reader(book)
    shutil.copy(Path(__file__).parents[2] / "fixtures/studio/audio/audio/greeting.mp3",
                Path(tree) / "root/youtube/videos/persian" / VIDEO / "media.mp3")


def glossing(s, opens):
    s.door()
    import glossjob
    import glossjob_harness
    glossjob_harness.fake_seam(1)
    glossjob.REBUILD = lambda _book: {"ok": True, "error": ""}      # it starts a program: the reader's own tests build it
    s.opens(opens)


@scene("mend-b/book", shelf="mend-b-gloss")
def book(s):
    """The reader is written again here, by lib/tex2html.py in this process: a fault put into it is in the page too."""
    import tex2html
    out = s.tree / "root" / "books" / "persian" / "mini-fa" / "reader"
    argv, sys.argv = sys.argv, ["tex2html.py", "--book", str(out.parent)]
    try:
        tex2html.main()
    finally:
        sys.argv = argv
    climb = os.path.relpath(tex2html.ROOT, out).replace(os.sep, "/") + "/"
    for x in out.glob("*.html"):
        x.write_text(x.read_text(encoding="utf-8").replace(climb, "/"), encoding="utf-8")
    glossing(s, BOOK)


@book.later("another tab glosses the book")
def other_book(s):
    return s.doors.post(BOOK + "__glossjob/start", {"first": 0, "last": 20, "regloss": True}).json


@scene("mend-b/video", shelf="mend-b-gloss")
def video(s):
    glossing(s, "/youtube/v/%s/" % VIDEO)


@video.later("another tab glosses the video")
def other_video(s):
    return s.doors.post("/youtube/api/glossjob/start", {"video": VIDEO, "from": 0, "to": 3, "regloss": True}).json
