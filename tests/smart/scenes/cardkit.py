# SPDX-License-Identifier: GPL-3.0-or-later
"""The card kit over the page it is used from (page/cardkit.mjs), and the sheets that make cards with it (page/cards.mjs, below): tests/cardkit_harness.py's book with its recording and its film, whose
sound is a tone of 0.6 s at every whole second from 1 to 7.  What ffmpeg would do is answered from that (that it does so:
journey/videos-sound.mjs); a cut is what was asked for, as long as was asked."""
import contextlib
import io
import json
import os
import shutil
from pathlib import Path

from scene import scene, shelf

LOUD = lambda at: 0.8 if 1 <= at < 7.6 and at % 1 < 0.6 else 0.0
BOOK, FILM = "/books/english/mini-en/reader/", "/youtube/v/street-market-a1b2c3/"


@shelf("cardkit")
def made(tree):
    import cardkit_harness
    was, said = os.getcwd(), io.StringIO()
    with contextlib.redirect_stdout(said):
        cardkit_harness.build(Path(tree))
    os.chdir(was)
    (Path(tree) / "seeded.json").write_text(said.getvalue().strip().splitlines()[-1], encoding="utf-8")


def tools(ffmpeg=True, secs=lambda _p: 8.0):
    import audiofile
    import clips
    cut = {}

    def extract(_src, start, end, out):
        with open(out + ".mp3", "wb") as f:
            f.write(b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + bytes(400))
        cut["secs"] = end - start
        return out + ".mp3"
    audiofile.ffmpeg = lambda: "ffmpeg" if ffmpeg else None
    audiofile.best_output = lambda: (".mp3", [])
    audiofile.duration = secs
    audiofile.envelope = lambda _src, start, end, rate: [LOUD(start + n / rate) for n in range(int((end - start) * rate))]
    audiofile.peaks = lambda _src, start, end, n: [LOUD(start + (end - start) * (k + 0.5) / n) for k in range(n)]
    audiofile.extract = extract
    clips.plays = lambda _p: cut["secs"]


def stand(s, ffmpeg=True):
    s.door()
    import getstt
    getstt.GPU_PLATFORMS = ()
    tools(ffmpeg)
    s.note("film", FILM)
    s.opens(BOOK)


@scene("cardkit/book", shelf="cardkit")
def book(s):
    stand(s)


@scene("cardkit/no ffmpeg", shelf="cardkit")
def without(s):
    stand(s, ffmpeg=False)


@book.later("the tray")
def tray(s):
    d = s.tree / "tray"
    out = {}
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        r = json.loads(p.read_text(encoding="utf-8"))
        out[p.name[:-5]] = {"there": (d / p.name[:-5]).is_file(), **{k: r.get(k) for k in ("lang", "label", "text", "duration", "source")}}
    return out


@book.later("the decks")
def decks(s):
    return {str(p.parent.parent.name): len(list(p.parent.glob("*.json"))) for p in (s.tree / "exercises").rglob("items/*.json")}


# ---------------------------------------------------------------- the sheets: books and videos whose words are made cards
FIX = Path(__file__).parents[2] / "fixtures"
FILMS = {"al-mercato-a1b2c3": "italian/kL9mN1oP3qR", "kyou-no-tenki-d4e5f6": "japanese/aB3dE5fG7hI", "kL9mN1oP3qR": "italian/kL9mN1oP3qR"}


def narrated(d, tone, times, parts=1):
    """Its recordings, `parts` of them sharing its subparagraphs out in order, and the times of each: times(k), for the k-th of its
    recording, in seconds of that recording (None: no time)."""
    import books
    import inproc
    import texparse
    import timestamp as ts
    (d / "audio").mkdir()
    b = books.Book(str(d))
    ts._bind(b)
    subs = [x for ch in texparse.parse_book(b.main, b.lang) for pp in ch.paragraphs for x in pp.subs]
    per, narrations, recs = -(-len(subs) // parts), [], {}
    for p in range(parts):
        name = "audio/part%d.mp3" % (p + 1)
        shutil.copy(tone, d / name)
        stretch = subs[p * per:(p + 1) * per]
        narrations.append({"id": "n%d" % (p + 1), "audio": name, "transcript": "", "from": stretch[0].num, "to": stretch[-1].num})
        for k, x in enumerate(stretch):
            if times(k):
                recs[ts.subkey(x)] = {"t0": times(k)[0], "t1": times(k)[1], "conf": 1.0, "src": "manual", "label": x.num, **({"n": "n%d" % (p + 1)} if parts > 1 else {})}
    more = {"narrations": narrations} if parts > 1 else {}
    meta = json.loads((d / "book.json").read_text(encoding="utf-8"))
    (d / "book.json").write_text(json.dumps({**meta, "slug": d.name, "audio": "audio/part1.mp3", **more}, ensure_ascii=False), encoding="utf-8")
    (d / "timings.json").write_text(json.dumps({"audio": "audio/part1.mp3", "book": b.slug, "generated_by": "scenes/cardkit.py", "subs": recs, **more}, ensure_ascii=False), encoding="utf-8")
    r = inproc.run_python("lib/timestamp.py", ["--book", str(d), "--from-sidecar"], cwd=str(FIX.parents[1]), text=True)
    if r.returncode:
        raise RuntimeError(r.stderr or r.stdout)


def one_missing(d):
    """Read in three recordings, the second's file not on this machine, the third cut short of the last subparagraph."""
    for name in ("book.json", "timings.json"):
        p = d / name
        j = json.loads(p.read_text(encoding="utf-8"))
        j["narrations"][2]["to"] = "2.2"
        if "subs" in j:
            j["subs"] = {k: v for k, v in j["subs"].items() if v["label"] != "2.3"}
        p.write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
    p = d / "ch1.tex"
    p.write_text("".join(x for x in p.read_text(encoding="utf-8").splitlines(True) if not x.startswith("% @par 2.3 ")), encoding="utf-8")
    (d / "audio/part2.mp3").unlink()


@shelf("cards")
def cards(tree):
    import mobile_harness
    import texwrite
    from cardkit_harness import ff
    tree = Path(tree)
    was = os.getcwd()
    os.chdir(FIX.parents[1])
    ff("-f", "lavfi", "-i", "sine=frequency=440:duration=8", "-ac", "1", tree / "tone.mp3")
    ff("-f", "lavfi", "-i", "testsrc=duration=40:size=320x180:rate=10", "-f", "lavfi", "-i", "sine=frequency=440:duration=40", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", tree / "film.mp4")

    def book(rel, name=None):
        d = tree / "root/books" / rel.split("/")[0] / (name or rel.split("/")[1])
        shutil.copytree(FIX / "books" / rel, d, ignore=shutil.ignore_patterns("reader", ".reader-key", "audio"))
        return d
    en, ja, fr, jb = book("english/mini-en"), book("japanese/mini-ja"), book("french/mini-fr"), book("japanese/mini-ja", "mini-jb")
    narrated(en, tree / "tone.mp3", lambda k: [[0.8, 3.9], [3.9, 6.2], [6.2, 7.6], None][k])
    texwrite.edit_chunk(str(ja / "ch1.tex"), 6, {"words": "山(やま) へ 柴刈り(しばかり) に 、"})
    narrated(ja, tree / "tone.mp3", lambda k: [round(0.3 + 1.2 * k, 2), round(1.5 + 1.2 * k, 2)], 2)
    narrated(jb, tree / "tone.mp3", lambda k: [[0.3, 1.5], [1.5, 2.7]][k], 3)
    one_missing(jb)
    for d in (en, ja, fr, jb):
        mobile_harness.built_reader(d)
    for name, fix in FILMS.items():
        d = tree / "root/youtube/videos" / fix.split("/")[0] / name
        d.mkdir(parents=True)
        meta, ann = (json.loads((FIX / "videos" / fix / f).read_text(encoding="utf-8")) for f in ("video.json", "annotations.json"))
        ann["video"] = name
        if "-" in name:
            meta.update(id=name, url="")
            shutil.copy(tree / "film.mp4", d / "media.mp4")
        if name.startswith("kyou"):
            ann["segments"][2]["chunks"][1]["words"] = "天気(てんき) が"
        (d / "video.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        (d / "annotations.json").write_text(json.dumps(ann, ensure_ascii=False), encoding="utf-8")
    os.chdir(was)


@scene("cards", shelf="cards")
def sheets(s):
    s.door()
    import getstt
    getstt.GPU_PLATFORMS = ()
    tools(secs=lambda p: 40.0 if str(p).endswith(".mp4") else 8.0)


sheets.later("the tray")(tray)


@sheets.later("the clips go")
def gone(s):
    for p in (s.tree / "tray").glob("*.mp3"):
        p.unlink()


@sheets.later("the decks")
def in_decks(s):
    out = {}
    for d in sorted((s.tree / "exercises").glob("*/*/deck.json")):
        d = d.parent
        items = sorted((json.loads(p.read_text(encoding="utf-8")) for p in (d / "items").glob("*.json")), key=lambda i: "direction: reverse" in i["markdown"])
        out["%s/%s" % (d.parent.name, d.name)] = {"items": [{"markdown": i["markdown"], "origin": i.get("origin")} for i in items], **{k: sorted(p.name for p in (d / k).glob("*")) for k in ("audio", "images")}}
    return out


@sheets.later("the inbox")
def in_inbox(s):
    return {p.name: p.read_bytes().hex() for p in sorted((s.tree / "anki" / "inbox").glob("*"))}


@sheets.later("anki")
def in_anki(s):
    out = {}
    for d in sorted(p.parent for p in (s.tree / "anki").glob("*/*/cards")):
        sizes = {p.name: p.stat().st_size for p in (d / "media").glob("*")}
        out["%s/%s" % (d.parent.name, d.name)] = {"cards": [json.loads(p.read_text(encoding="utf-8")) for p in sorted((d / "cards").glob("*.json"))], "media": sizes}
    return out
