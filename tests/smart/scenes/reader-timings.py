# SPDX-License-Identifier: GPL-3.0-or-later
"""The shelf of the timings by ear (page/reader-timings.mjs, page/reader-estimate.mjs): tests/cardkit_harness.py's narrated English book (its four subparagraphs over 0.8, 3.9, 5.2, 6.5 and
7.8 s), its film of three captions (0, 2, 5 s; eight seconds) and a Persian video of YouTube's with six captions (0, 6 ... 30 s; forty seconds).

THE SOUND is worked out and not decoded: 0.6 s of a tone at every whole second from 1 to 7, silence between, as the harness's recording has it, in place of audiofile's two readings of
ffmpeg's output.  THE ESTIMATE is lib/wavealign.py's own ("timings/…"), or one whose answer is known to the hundredth ("timings/…-made"): of n pieces the k-th begins at (k / n) ^ 1.5 of
the stretch, and one boundary is said to be heard."""
import contextlib
import io
import shutil
import types

from scene import LOADED, scene, shelf

VIDEO, YT = "street-market-a1b2c3", "fA6bK2mQ8sT"


@shelf("timings")
def tree(tree):
    import cardkit_harness as h
    with contextlib.redirect_stdout(io.StringIO()):
        h.build(tree)
    shutil.copytree(h.REPO / "tests/fixtures/videos/persian" / YT, tree / "root/youtube/videos/persian" / YT)


def loud(at):
    return 0.8 if 1 <= at < 7.6 and at % 1 < 0.6 else 0.0


def peaks(src, start, end, buckets=400, rate=8000):
    n = max(1, min(4000, int(buckets)))
    step = (end - start) / n
    out = [max(loud(start + (k + j / 8) * step) for j in range(8)) for k in range(n)]
    top = max(out) or 1
    return [round(v / top, 3) for v in out]


def envelope(src, start, end, rate=100):
    return [loud(start + k / rate) for k in range(int(round((end - start) * rate)))]


def estimate_pieces(values, seconds, texts, kind, sample_times=None):
    n = len(texts)
    at = [seconds * (k / n) ** 1.5 for k in range(n + 1)]
    return {"pieces": [{"t0": at[k], "t1": at[k + 1], "confidence": .6} for k in range(n)], "confidence": .6, "anchored": 1, "boundaries": n - 1, "words": n, "method": "wavealign"}


def paused(values, seconds, texts, kind, sample_times=None):
    """Three pieces: the first to 30% of the stretch, a pause, the second from 40% to 65%, the third from there to 95%."""
    cuts = [(0, .3), (.4, .65), (.65, .95)]
    return {"pieces": [{"t0": a * seconds, "t1": b * seconds, "confidence": .7} for a, b in cuts], "confidence": .7, "anchored": 1, "boundaries": 2, "words": 12, "method": "wavealign"}


def at(name, path, made=None):
    @scene("timings/" + name, shelf="timings")
    def go(s):
        import audiofile
        import clips
        import inproc
        d = s.door()
        inproc.run_python, inproc.way = LOADED["reader-shelf"].RUN, lambda: "here"         # Parseh's own tools, in this process: the harness starts a program for each
        audiofile.ffmpeg, audiofile.peaks, audiofile.envelope = lambda: "ffmpeg", peaks, envelope
        if made:
            d.serve.load_wavealign = lambda: (types.SimpleNamespace(estimate_pieces=made), None)
        s.clips = clips
        s.opens(path)

    @go.later("ffmpeg is gone")
    def gone(s):
        import audiofile
        audiofile.ffmpeg = lambda: None

    @go.later("a picture is of seven seconds at most")
    def short(s):
        s.clips.span.__defaults__ = (7,)
    return go


BOOK = "/books/english/mini-en/reader/"
at("book", BOOK)
at("book-made", BOOK, estimate_pieces)
at("book-paused", BOOK, paused)
at("film", "/youtube/v/%s/" % VIDEO)
at("film-made", "/youtube/v/%s/" % VIDEO, estimate_pieces)
at("youtube", "/youtube/v/%s/" % YT, estimate_pieces)
