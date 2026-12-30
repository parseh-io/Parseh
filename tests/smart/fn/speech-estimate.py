# SPDX-License-Identifier: GPL-3.0-or-later
"""ESTIMATING THE TIMINGS BY THE SOUND, the computer's side (serve.py: <reader>/__clip/estimate, /youtube/api/estimate, /youtube/api/waveform): what is asked, what lib/wavealign.py is given,
what comes back, and what is refused in words.  The sound is scenes/reader-timings.py's, a tone at every whole second; the sheet that asks is page/reader-estimate.mjs."""
import json
import sys
import types
from unittest import mock

from fn import test
from scene import LOADED

T = LOADED["reader-timings"]
BOOK, VIDEO = "/books/english/mini-en/reader/__clip/estimate", "/youtube/api/estimate"
TEXTS = ["The first line, said once.", "A second.", "And the third one, the longest of all."]

KEPT = {}                       # Parseh's own load_wavealign, for the tests after one that stood in for it


def doors(t, own=False):
    """The shelf's door, its sound, and what the aligner was given (`own`: Parseh's aligner; else one that shares the stretch out, 0.3 s of pause after a book's first piece)."""
    import audiofile
    t.shelf("timings")
    d, given = t.door(), []
    audiofile.ffmpeg, audiofile.envelope = lambda: "ffmpeg", T.envelope

    def pieces(values, seconds, texts, kind="span", sample_times=None):
        given.append(dict(values=list(values), seconds=seconds, texts=list(texts), kind=kind, times=None if sample_times is None else list(sample_times)))
        n = len(texts)
        at = [seconds * k / n for k in range(n + 1)]
        return {"pieces": [{"t0": at[k], "t1": at[k + 1] - (.3 if kind == "span" and k == 0 and n > 1 else 0), "confidence": .5} for k in range(n)], "confidence": .5, "anchored": 1, "boundaries": n - 1, "words": 9, "method": "wavealign"}
    aligner = types.SimpleNamespace(estimate_pieces=pieces)
    KEPT.setdefault("load", d.serve.load_wavealign)
    d.serve.load_wavealign = KEPT["load"] if own else lambda: (aligner, None)
    return d, given, aligner


@test("what is asked")
def _(t):
    import serve
    ask = lambda door="span", **b: serve.estimate_request({"texts": ["a"], "start": 0, "end": 1, **b}, door)    # noqa: E731
    t.eq(ask(texts=["One.", "Two."], start=1, end=4.5), ({"start": 1.0, "end": 4.5, "texts": ["One.", "Two."], "kind": "span", "wave": None}, None), "a stretch and the words of its pieces")
    t.eq([ask("point")[0]["kind"], ask("point", kind="span")[0]["kind"], ask(wave={"rate": 20, "start": .5, "peaks": [0, 1, None]})[0]["wave"]], ["point", "span", {"rate": 20.0, "start": .5, "peaks": [0, 1, None]}], "its kind, the door's own unless it is said; a picture sent with it")
    no = "numbers of seconds"
    for bad, words in ((dict(texts=None), "texts"), (dict(texts="one"), "texts"), (dict(texts=[]), "texts"), (dict(texts=["a", 3]), "texts"), (dict(texts=["x"] * (serve.ESTIMATE_TEXTS + 1)), "at most 20000"), (dict(texts=["x" * 20001]), "20001 characters"),
                       (dict(start="0"), no), (dict(start=True), no), (dict(start=float("nan")), no), (dict(end=float("inf")), no), (dict(end=None), no), (dict(start=-1), "at 0 s or after"), (dict(start=2, end=2), "end must come after"), (dict(start=2, end=2.05), "too short to estimate"),
                       (dict(end=12 * 3600 + 1), "12 hours"), (dict(kind="words"), "kind"), (dict(wave=[1, 2]), "picture of the sound"), (dict(wave={"rate": 20, "peaks": []}), "picture of the sound"), (dict(wave={"rate": 0, "peaks": [1]}), "between 1 and 200"),
                       (dict(wave={"rate": 900, "peaks": [1]}), "between 1 and 200"), (dict(wave={"rate": 20, "start": -2, "peaks": [1]}), "waveform's start"), (dict(wave={"rate": 20, "peaks": [0] * (serve.ESTIMATE_WAVE + 1)}), "too fine")):
        got, why = ask(**bad)
        t.ok(got is None and words in why, "refused: %.60s" % bad, [got, why])
    long = [serve.long_work("POST", p, {}, 100)[:2] for p in (BOOK, VIDEO)]
    t.eq([[k, "by the sound" in v] for k, v in long], [["narration", True]] * 2, "both are on the list of long work")


@test("a drawn sound cut to its stretch")
def _(t):
    import serve
    wave = {"rate": 20, "start": 1.0, "peaks": [k / 100 for k in range(100)]}
    v, at = serve.wave_slice(wave, 2.0, 3.0)
    t.eq([v, [round(x, 6) for x in at]], [[k / 100 for k in range(20, 41)], [k / 20 for k in range(21)]], "each number and when it was heard, from the stretch's start")
    v, at = serve.wave_slice(wave, 2.01, 2.12)
    t.eq([v, round(at[0], 6), serve.wave_slice(wave, 9, 10)], [[.21, .22], .04, ([], [])], "the numbers inside it, and none past the end")
    odd = {"rate": 10, "start": 0, "peaks": [.5, None, "x", -1, True, 2.0, 10 ** 400, float("nan")]}
    t.eq(serve.wave_slice(odd, 0, 1)[0], [.5, 0, 0, 0, 0, 2.0, 0, 0], "what is no number is silence")


@test("what comes back")
def _(t):
    import serve
    p = lambda a, b, **k: {"t0": a, "t1": b, **k}       # noqa: E731
    got = serve.estimate_answer({"pieces": [p(0, 1.23456, confidence=1), p(1.9, 2.5049, confidence=.4321, t0_min=1.7, t0_max=2.0), p(2.5049, 4, confidence=1.7)], "confidence": .61234, "anchored": 1, "boundaries": 2, "words": 9, "method": "wavealign", "version": "1"}, 10.004, 14.004, "span")
    t.eq([[x["t0"], x["t1"], x["confidence"]] for x in got.pop("pieces")], [[10.004, 11.24, 1.0], [11.9, 12.51, .432], [12.51, 14.0, 1.0]], "times of the recording, to a hundredth, the first exactly at the line")
    t.eq(got, {"ok": True, "confidence": .612, "anchored": 1, "boundaries": 2, "words": 9, "method": "wavealign"}, "and what it heard")
    said = lambda res, *a: [(x["t0"], x["t1"]) for x in serve.estimate_answer({"pieces": res}, *a, "point")["pieces"]]      # noqa: E731
    t.eq(said([p(0, 1.004), p(1.004, 2.2), p(2.2, 3)], 5.25, 8.25), [(5.25, 6.25), (6.25, 7.45), (7.45, 8.25)], "a caption runs until the next, the last to the end")
    t.eq(said([p(0, .002), p(.002, .004), p(.004, .006)], 0, .006), [(0, .002), (.002, .004), (.004, .006)], "pieces nearer than a hundredth keep a finer figure")


@test("a book, a film, a video of YouTube's")
def _(t):
    d, given, _a = doors(t)
    files = lambda: sorted((str(p), p.stat().st_size, p.stat().st_mtime_ns) for p in (t.tmp / "root").rglob("*") if p.is_file() and not p.is_symlink())     # noqa: E731
    was = files()
    a = d.post(BOOK, {"narration": "n1", "start": .5, "end": 2.9, "texts": TEXTS}).json
    g = given.pop()
    t.eq([g["seconds"], g["texts"], g["kind"], g["times"], g["values"] == T.envelope("", .5, 2.9)], [2.4, TEXTS, "span", None, True], "a book: that stretch of its recording, a number every 10 ms, and the words")
    t.eq([[(p["t0"], p["t1"]) for p in a["pieces"]], a["anchored"], a["boundaries"]], [[(.5, 1.0), (1.3, 2.1), (2.1, 2.9)], 1, 2], "in the recording's own seconds, the pause kept")
    d.post(BOOK, {"start": 0, "end": 3, "texts": ["a", "b"], "kind": "point"})
    t.eq([given[-1]["kind"], len(given.pop()["values"])], ["point", 300], "no recording named, its first; the kind that was asked")
    a = d.post(VIDEO, {"video": T.VIDEO, "start": 1.5, "end": 6.0, "texts": TEXTS}).json
    g = given.pop()
    t.eq([g["seconds"], g["kind"], g["times"], len(g["values"]), [(p["t0"], p["t1"]) for p in a["pieces"]]], [4.5, "point", None, 450, [(1.5, 3.0), (3.0, 4.5), (4.5, 6.0)]], "a film: captions, each until the next")
    t.eq(files(), was, "and nothing is written")
    peaks = [round(k / 1000, 3) for k in range(200)]
    a = d.post(VIDEO, {"video": T.YT, "start": 4.0, "end": 8.0, "texts": TEXTS, "wave": {"rate": 20, "start": 3.0, "peaks": peaks}}).json
    g = given.pop()
    t.eq([g["values"], [round(x, 6) for x in g["times"]], a["pieces"][0]["t0"], a["pieces"][-1]["t1"]], [peaks[20:101], [k / 20 for k in range(81)], 4.0, 8.0], "one of YouTube's: the picture the page sent")
    r = d.post("/youtube/api/waveform", {"video": T.YT, "rate": 20, "peaks": [0] * 40 + [1] * 20 + [0] * 40})
    t.eq([r.json["buckets"], json.loads(d.get("/youtube/videos/persian/%s/waveform.json" % T.YT).text)["rate"]], [100, 20], "a sound drawn is kept beside the video")
    d.post(VIDEO, {"video": T.YT, "start": 1.0, "end": 4.0, "texts": ["a", "b"]})
    t.eq([given[-1]["values"], given[-1]["times"][20]], [[0] * 20 + [1] * 20 + [0] * 21, 1.0], "or the one kept, when none is sent")


@test("what is refused")
def _(t):
    import audiofile
    d, given, a = doors(t)
    ask = {"start": 0, "end": 1, "texts": ["a"]}

    def no(status, words, path, body, name=None):
        r = d.post(path, body)
        t.ok(r.status == status and r.json["ok"] is False and words in r.json["error"], name or "%d: %s" % (status, words), [r.status, r.text])
        return r.json["error"]
    no(400, "no recording 'n9'", BOOK, {**ask, "narration": "n9"})
    no(400, "recording's id", BOOK, {**ask, "narration": ["n1"]})
    no(400, "end must come after", BOOK, {**ask, "end": -1})
    no(400, "texts", BOOK, {"start": 0, "end": 1})
    no(404, "no book here", BOOK.replace("mini-en", "nobook"), ask)
    t.eq(d.post(BOOK, b"not json").status, 400, "400: what is no question")
    no(404, "no such video", VIDEO, {**ask, "video": "nope"})
    no(404, "no such video", VIDEO, {**ask, "video": "../../etc"}, "404: a path for a video")
    no(400, "between 1 and 200", VIDEO, {**ask, "video": T.YT, "wave": {"rate": 5000, "peaks": [1]}})
    no(409, "draw the sound", VIDEO, {**ask, "video": T.YT}, "a sound not drawn yet: draw it")
    past = no(409, "ends before this stretch begins", VIDEO, {**ask, "start": 100, "end": 104, "video": T.YT, "wave": {"rate": 20, "start": 0, "peaks": [.5] * 100}})
    t.eq(["estimate it by the text" in past, "draw the sound" in past], [True, False], "a drawn sound that ends sooner: by the text, for it is not drawn twice")
    for status, words, body in ((400, "between", {"video": T.YT, "rate": 9000, "peaks": [1]}), (404, "no such video", {"video": "nope", "rate": 20, "peaks": [1]}), (400, "", {"video": T.YT, "rate": 20, "peaks": []})):
        no(status, words, "/youtube/api/waveform", body, "a sound that cannot be kept: %s" % body)
    with mock.patch.object(audiofile, "ffmpeg", lambda: None):
        for path, body in ((BOOK, ask), (VIDEO, {**ask, "video": T.VIDEO})):
            t.has(no(409, "ffmpeg", path, body, "no ffmpeg, " + path), "not installed", "in words")
        no(400, "texts", BOOK, {"start": 0, "end": 1}, "a bad question is told first")
        t.eq([len(given), d.post(VIDEO, {**ask, "video": T.YT, "wave": {"rate": 20, "start": 0, "peaks": [.2] * 60}}).status], [0, 200], "nothing refused was tried; a drawn sound needs no ffmpeg")

    def fails(e):
        def go(*_a, **_k):
            raise e
        return go
    with mock.patch.object(a, "estimate_pieces", fails(MemoryError())):
        t.has(no(409, "too long to estimate by the sound at once", BOOK, ask), "by the text", "and what to do")
    with mock.patch.object(a, "estimate_pieces", fails(RuntimeError("the numbers ran out"))), mock.patch("traceback.print_exc"):
        no(500, "the estimate failed: the numbers ran out", BOOK, ask)
    t.eq(d.post(BOOK, ask).status, 200, "and the next is answered")


@test("one at a time")
def _(t):
    d, given, a = doors(t)
    whole, seen = a.estimate_pieces, []

    def meanwhile(*args, **kw):
        a.estimate_pieces = whole
        seen.extend([[e["label"] for e in d.get("/__activity").json["running"]], d.get("/books/english/mini-en/book.json").status, d.post(VIDEO, {"video": T.VIDEO, "start": 0, "end": 2, "texts": ["a"]})])
        return whole(*args, **kw)
    a.estimate_pieces = meanwhile
    first = d.post(BOOK, {"start": 0, "end": 3, "texts": TEXTS})
    labels, page, second = seen
    t.eq([any("by the sound" in x for x in labels), page], [True, 200], "while one is made the computer says so and serves its pages")
    t.eq([second.status, second.json, len(given), first.status], [409, {"ok": False, "error": d.serve.ESTIMATE_BUSY}, 1, 200], "a second is refused at once, and the first goes on")
    t.eq(d.post(VIDEO, {"video": T.VIDEO, "start": 0, "end": 2, "texts": ["a"]}).status, 200, "done, the next is answered")


@test("a computer without NumPy")
def _(t):
    d, _given, _a = doors(t, own=True)
    (t.tmp / "lib").mkdir()
    (t.tmp / "lib/wavealign.py").write_text("import numpy\n", encoding="utf-8")
    was = sys.modules.pop("wavealign", None)
    try:
        with mock.patch.object(sys, "path", [str(t.tmp / "lib")] + sys.path), mock.patch.dict(sys.modules, {"numpy": None}):
            said = [d.post(p, {"start": 0, "end": 2, "texts": ["a"], **b}) for p, b in ((BOOK, {}), (VIDEO, {"video": T.VIDEO}), (VIDEO, {"video": T.YT, "wave": {"rate": 20, "peaks": [.2] * 60}}))]
    finally:
        sys.modules.pop("wavealign", None)
        if was:
            sys.modules["wavealign"] = was
    t.eq([[r.status, "needs numpy" in r.json["error"], "installer" in r.json["error"]] for r in said], [[409, True, True]] * 3, "says what is missing and how it comes")
    t.all(("pip", "conda", "./", "python", ".sh", ".bat", "`"), lambda c: c not in said[0].json["error"], "with no command to type")


@test("Parseh's own aligner")
def _(t):
    d, _given, _a = doors(t, own=True)

    def laid(path, body, kind, name):
        r = d.post(path, body).json
        p, flat = r["pieces"], [x for q in r["pieces"] for x in (q["t0"], q["t1"])]
        t.eq([len(p), p[0]["t0"], flat == sorted(flat), flat[-1] <= body["end"], r["method"], r["boundaries"], [q["t0"] < q["t1"] and q["t0_min"] <= q["t0"] <= q["t0_max"] and 0 <= q["confidence"] <= 1 for q in p]],
             [len(body["texts"]), body["start"], True, True, "wavealign", len(p) - 1, [True] * len(p)], name + ": in order, inside the stretch, from the line on")
        if kind == "point":
            t.eq([[a["t1"] for a in p[:-1]], p[-1]["t1"]], [[b["t0"] for b in p[1:]], body["end"]], name + ": each until the next")
        return p
    import audiofile
    with mock.patch.object(audiofile, "envelope", lambda _s, a, b, rate=100: [.5 if a + k / rate < 1 or 2 <= a + k / rate < 3 else 0.0 for k in range(int(round((b - a) * rate)))]):
        a, b = laid(BOOK, {"start": .25, "end": 3.5, "texts": ["The first sentence, all of it.", "And then the second."]}, "span", "a book")
        t.ok(.9 <= a["t1"] <= 2.1 and .9 <= b["t0"] <= 2.1, "two sentences part in the one second of silence, whatever their length", [a["t1"], b["t0"]])
    laid(VIDEO, {"video": T.VIDEO, "start": 0, "end": 6, "texts": ["Hello there.", "Bring a bag."]}, "point", "a film")
    laid(VIDEO, {"video": T.YT, "start": 0, "end": 6, "texts": ["One.", "Two.", "Three."], "wave": {"rate": 20, "start": 0, "peaks": ([.8] * 20 + [0] * 20) * 3}}, "point", "one of YouTube's")
