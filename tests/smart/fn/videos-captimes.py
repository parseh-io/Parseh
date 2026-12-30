# SPDX-License-Identifier: GPL-3.0-or-later
"""A CAPTION'S START MOVED on a video already on the shelf (youtube/lib/captimes.py): the three files that carry it move
together, a note goes with its caption, what is refused changes nothing; and the drawn sound travels in the bundle."""
import json
import shutil

import bundle
import captimes
import check_annotations as CA
import inproc
from fn import ROOT, test

FIXTURE = ROOT / "tests/fixtures/videos/persian/fA6bK2mQ8sT"


def video(t, name="fA6bK2mQ8sT"):
    return shutil.copytree(FIXTURE, t.tmp / name)


def load(p):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def starts(d):
    return [s["start"] for s in load(d / "annotations.json")["segments"]]


def panel(d):
    return [c["start"] for c in CA.parse_transcript_text((d / "transcript.txt").read_text(encoding="utf-8"), "fa")]


def refusal(d, moves):
    before = {p: p.read_bytes() for p in d.rglob("*") if p.is_file()}
    try:
        captimes.move(str(d), moves)
        return "it was let through"
    except ValueError as e:
        return str(e) if before == {p: p.read_bytes() for p in d.rglob("*") if p.is_file()} else "refused, and something was written"


@test("a start moved")
def _(t):
    d = video(t)
    t.eq(CA.check(str(d))[0], [], "the video is right before anything moves")
    was = starts(d)
    to = round((was[1] + was[2]) / 2, 1)
    out = captimes.move(str(d), [{"i": 1, "from": was[1], "to": to}])
    now = [was[0], to] + was[2:]
    t.eq((out["moved"], starts(d), panel(d)), (1, now, now), "one caption's start moves, in the glosses and in the transcript, and nothing else")
    t.eq(CA.check(str(d))[0], [], "and the checker still finds nothing wrong")
    captimes.move(str(d), [{"i": 1, "from": to, "to": was[1] + 1}, {"i": 3, "from": was[3], "to": was[3] + 2}])
    now = [was[0], was[1] + 1, was[2], was[3] + 2] + was[4:]
    t.eq((starts(d), panel(d), CA.check(str(d))[0]), (now, now, []), "several at once")


@test("the batches move too")
def _(t):
    d = video(t)
    was = starts(d)
    captimes.move(str(d), [{"i": 1, "from": was[1], "to": was[1] + 1}])
    built = (d / "annotations.json").read_bytes()
    (d / "annotations.json").unlink()
    inproc.run_main("youtube/lib/merge_parts.py", [str(d)], cwd=str(ROOT))
    t.ok((d / "annotations.json").exists() and (d / "annotations.json").read_bytes() == built, "the glosses put together again from their batches are the same file, byte for byte")


@test("what is refused")
def _(t):
    d = video(t)
    was = starts(d)
    for moves, said, what in (([{"i": 2, "from": was[2], "to": was[1] - 1}], "cannot start before", "a start before the caption in front of it"),
                              ([{"i": 0, "from": was[0] + 5, "to": 1}], "another hand", "a caption that has moved since the page was opened"),
                              ([{"i": 1, "from": was[1], "to": was[1] + 1}, {"i": 1, "from": was[1], "to": was[1] + 2}], "twice", "the same caption twice"),
                              ([{"i": 99, "from": 1, "to": 2}], "there is no caption 99", "a caption that is not there"),
                              ([{"i": 0, "from": was[0], "to": -1}], "before the video does", "a start before the video"),
                              ([], "no caption was asked to move", "nothing to move"), ("not a list", "no caption was asked to move", "something that is no list")):
        t.has(refusal(d, moves), said, "refused in words, and nothing is written: " + what)


@test("how a start is written")
def _(t):
    d = video(t)
    was = starts(d)
    captimes.move(str(d), [{"i": 1, "from": was[1], "to": was[1] + 1.0}])
    t.has((d / "annotations.json").read_text(encoding="utf-8"), '"start": %d,' % (was[1] + 1), "a whole second is written whole")
    captimes.move(str(d), [{"i": 1, "from": was[1] + 1, "to": was[1] + 0.5}])
    t.eq((starts(d)[1], panel(d)[1]), (was[1] + 0.5,) * 2, "and a half is kept, in both files")


@test("a video still without glosses")
def _(t):
    d = t.tmp / "v"
    d.mkdir()
    (d / "annotations.json").write_text(json.dumps({"video": "v", "language": "en", "segments": [
        {"start": 0, "text": "Hello there."}, {"start": 2, "text": "The market opens early."}, {"start": 5, "text": "Bring a bag."}]}), encoding="utf-8")
    (d / "video.json").write_text(json.dumps({"id": "v", "language": "english", "title": "t"}), encoding="utf-8")
    said = refusal(d, [{"i": 1, "from": 2, "to": 3}])
    t.eq((said, starts(d)), ("it was let through", [0, 3, 5]), "a caption nobody has glossed moves like any other")
    t.ok(not (d / "transcript.txt").exists(), "and a video with no transcript is given none")


@test("a note of the caption")
def _(t):
    d = video(t)
    note = d / "markdown/persian/a-note/source.md"
    note.parent.mkdir(parents=True)
    note.write_text("---\ntitle: About this bit\nanchor: after cap 12\n---\n\nSomething.\n", encoding="utf-8")
    n = captimes.move(str(d), [{"i": 1, "from": 6, "to": 7}])["notes"]
    t.eq((n, "anchor: after cap 12\n" in note.read_text()), (0, True), "a note of another caption stays where it is")
    n = captimes.move(str(d), [{"i": 2, "from": 12, "to": 13}])["notes"]
    t.eq((n, "anchor: after cap 13\n" in note.read_text()), (1, True), "a note goes with the caption it is on")


@test("the drawn sound in the bundle")
def _(t):
    wave, other = {"rate": 20, "peaks": [0, 0.5, 1, 0.25]}, {"rate": 50, "peaks": [1, 1, 1]}
    d, plain, far = video(t), video(t, "plain/fA6bK2mQ8sT"), t.tmp / "far"
    far.mkdir()
    (d / "waveform.json").write_text(json.dumps(wave), encoding="utf-8")
    drawn = bundle.pack_video(str(d))[0]
    dest = far / bundle.install(drawn, root=str(far))["dir"] / "waveform.json"
    t.eq(dest.exists() and dest.read_bytes(), (d / "waveform.json").read_bytes(), "the drawn sound arrives with the video, byte for byte")
    none = bundle.pack_video(str(plain))[0]
    bundle.install(none, replace=True, root=str(far))
    t.eq(load(dest), wave, "a bundle without one leaves the one that is here")
    (plain / "waveform.json").write_text(json.dumps(other), encoding="utf-8")
    bundle.install(bundle.pack_video(str(plain))[0], replace=True, root=str(far))
    t.eq(load(dest), other, "and a bundle with one replaces it")
