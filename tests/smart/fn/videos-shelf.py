# SPDX-License-Identifier: GPL-3.0-or-later
"""A VIDEO ON THE SHELF: its channel on YouTube (whose address is kept, asked for once, and drawn), and the bin a device
deletes into and puts back from."""
import datetime
import json
import shutil
import threading
import time

import bundle
import draft
import inproc
import web
import ytpages
from fn import ROOT, test

FIX = ROOT / "tests/fixtures/videos"
VIDEO, FILM = "eN5wX7zA9bC", "fA6bK2mQ8sT"
CHAN, EVIL = "https://www.youtube.com/@SomeChannel", "https://evil.example/@C"


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def shelf(t, name=VIDEO, lang="english", **meta):
    """Parseh's shelf in the test's folder, with one video on it: -> its folder"""
    ytpages.VIDEOS = str(t.tmp / "root/youtube/videos")
    d = shutil.copytree(FIX / lang / name, t.tmp / "root/youtube/videos" / lang / name)
    m = dict({k: v for k, v in load(d / "video.json").items() if k != "channel_url"}, **meta)
    (d / "video.json").write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ytpages._BACKFILL_ASKED.clear()
    return d


def nobody(_vid):
    raise AssertionError("YouTube was asked")


@test("which address is a channel's")
def _(t):
    good = (CHAN, "https://www.youtube.com/channel/UC0123456789", "https://www.youtube.com:443/@a")
    t.eq([ytpages.channel_url_ok(x) for x in good], list(good), "an address of YouTube's own is kept as it is")
    bad = ("http://www.youtube.com/@a", "https://youtube.com/@a", "https://m.youtube.com/@a", "https://www.youtube.com.example.org/@a",
           "https://u:p@www.youtube.com/@a", "https://www.youtube.com:8443/@a", "https://www.youtube.com/@a b", "javascript:alert(1)",
           "//www.youtube.com/@a", "", None, 7, [CHAN])
    t.eq([x for x in bad if ytpages.channel_url_ok(x) != ""], [], "every other is dropped: another site, another door, a name and password, a script")
    for more, want in (({"author_url": CHAN}, {"channel_url": CHAN}), ({"author_url": EVIL}, {}), ({}, {})):
        said = json.dumps(dict({"title": "T", "author_name": "C"}, **more)).encode()
        web.answers((r"^https://www\.youtube\.com/oembed\?", said))
        t.eq(ytpages.oembed_why("abcdefghijk"), (dict({"title": "T", "channel": "C"}, **want), ""),
             "what YouTube says of a video, with %s: only its own address is taken" % (more.get("author_url", "no address")))


@test("a video added")
def _(t):
    ytpages.VIDEOS = str(t.tmp / "videos")
    inproc.way = lambda: "here"                         # its tools run in this process, as in the app
    src = FIX / "persian" / FILM
    parts = load(src / "parts/01.json")
    answer = "```json\n%s\n```" % json.dumps({"video": {"level": "beginner", "channel_url": EVIL}, "captions": [
        {"i": i, "start": p["start"], "chunks": p["chunks"]} for i, p in enumerate(parts)]}, ensure_ascii=False)
    body = {"url": FILM, "lang": "fa", "gloss": "en", "transcript": (src / "transcript.txt").read_text(encoding="utf-8"), "answer": answer, "replace": True}

    class Ask:
        query, _raw = {}, json.dumps(body, ensure_ascii=False).encode("utf-8")

        def send_json(self, obj, code=200):
            self.said = code, obj.get("ok"), obj.get("error")
    for more, want, what in (({"channel_url": CHAN}, CHAN, "keeps the channel's address YouTube gave"),
                             ({"channel_url": EVIL}, None, "keeps no other address"), ({}, None, "nor the one the chatbot wrote")):
        ytpages.oembed = lambda _vid, m=more: dict({"title": "T", "channel": "C"}, **m)
        h = Ask()
        ytpages.api_add(h)
        t.eq((h.said, load(t.tmp / "videos/persian" / FILM / "video.json").get("channel_url")), ((200, True, None), want), "a video added with a chatbot's answer " + what)
    text = (FIX / "english" / VIDEO / "transcript.txt").read_text(encoding="utf-8")
    for vid, url, want in (("abcdefghijk", CHAN, CHAN), ("bbcdefghijk", "http://www.youtube.com/@x", None)):
        draft.video_from_transcript(text, "en", video_id=vid, channel="C", into=ytpages.VIDEOS, channel_url=url)
        t.eq(load(t.tmp / "videos/english" / vid / "video.json").get("channel_url"), want, "a video started empty, given %s: the same" % url)


@test("the address stays with the video")
def _(t):
    d = shelf(t, channel_url=CHAN)
    ytpages.edit_meta(str(d), {"channel": "Another name", "blurb": "b"})
    m = load(d / "video.json")
    t.eq((m["channel"], m.get("channel_url")), ("Another name", CHAN), "the channel's name corrected by hand leaves its address")
    try:
        ytpages.edit_meta(str(d), {"channel_url": CHAN + "x"})
        said = "written"
    except ValueError:
        said = "refused"
    t.eq((said, load(d / "video.json").get("channel_url")), ("refused", CHAN), "which nobody writes by hand")
    (t.tmp / "far/youtube/videos").mkdir(parents=True)
    r = bundle.install(bundle.pack_video(str(d))[0], root=str(t.tmp / "far"))
    t.eq(load(t.tmp / "far" / r["dir"] / "video.json")["channel_url"], CHAN, "it goes with the video's bundle")


@test("the player's page")
def _(t):
    d = shelf(t, channel_url=CHAN)
    ytpages.oembed = nobody
    page = ytpages.player_page(VIDEO)
    name = ytpages.esc(load(d / "video.json")["channel"])
    t.eq((page.count('class="chanyt"'), '<a class="chanyt" href="%s" target="_blank" rel="noreferrer" title="' % CHAN in page), (1, True),
         "the channel's name is a link to it on YouTube, once")
    t.has(page, '<a class="home" href="/youtube/c/%s/"' % ytpages.channel_slug(load(d / "video.json")["channel"]), "beside the link to Parseh's own page of the channel")
    for url in ("https://evil.example/", None):
        m = {k: v for k, v in load(d / "video.json").items() if k != "channel_url"}
        (d / "video.json").write_text(json.dumps(dict(m, channel_url=url) if url else m), encoding="utf-8")
        ytpages._BACKFILL_ASKED.add(VIDEO)
        page = ytpages.player_page(VIDEO)
        t.eq(('class="chanyt"' in page, '<span class="chan" title="%s">%s</span>' % (name, name) in page), (False, True),
             "with %s the name stands without a link" % (url or "no address"))


@test("a video added before the address was kept")
def _(t):
    d = shelf(t)
    door = t.door()
    ytpages.VIDEOS = str(t.tmp / "root/youtube/videos")
    gate, asked, before = threading.Event(), [], load(d / "video.json")

    def slow(vid):
        asked.append(vid)
        gate.wait(20)
        return {"title": "T", "channel": "C", "channel_url": CHAN}
    ytpages.oembed, at = slow, set(threading.enumerate())
    began = time.monotonic()
    first, second = door.get("/youtube/v/" + VIDEO), door.get("/youtube/v/" + VIDEO)
    took = time.monotonic() - began
    left = set(threading.enumerate()) - at
    t.eq((first.status, took < 1, 'class="chanyt"' in first.text, 'class="chanyt"' in second.text), (200, True, False, False),
         "the page comes while YouTube has not answered yet")
    gate.set()
    for x in left:
        x.join()
    t.eq((asked, load(d / "video.json")), ([VIDEO], dict(before, channel_url=CHAN)), "YouTube is asked once, and only the address is written")
    t.has(door.get("/youtube/v/" + VIDEO).text, '<a class="chanyt" href="%s"' % CHAN, "the next page has the link")
    ytpages._BACKFILL_ASKED.clear()                     # Parseh started again
    t.eq((ytpages.channel_backfill(VIDEO), len(asked)), (None, 1), "and nothing is asked again")


@test("YouTube with no answer to give")
def _(t):
    d = shelf(t)
    before = (d / "video.json").read_bytes()

    def offline(_vid):
        raise OSError("offline")
    for said, what in ((lambda _v: {}, "an empty answer"), (lambda _v: {"title": "T", "channel": "C", "channel_url": EVIL}, "another site's address"), (offline, "no network")):
        ytpages._BACKFILL_ASKED.clear()
        ytpages.oembed = said
        ytpages.channel_backfill(VIDEO).join()
        t.ok((d / "video.json").read_bytes() == before, "nothing is written after " + what)
    ytpages._BACKFILL_ASKED.clear()
    ytpages.oembed = nobody
    (d / "media.mp4").write_bytes(b"film")
    t.eq((ytpages.channel_backfill(VIDEO), ytpages.channel_backfill("no-such-video")), (None, None), "a film of this computer, and a video that is not here, are not asked about")


@test("the bin")
def _(t):
    home = shelf(t, FILM, "persian")
    ytpages.trash_video(str(home))
    b = ytpages.list_trash()
    t.eq((home.exists(), [(x["id"], x["folder"], x["lang"], x["taken"], bool(x["title"])) for x in b]), (False, [(FILM, "persian", "fa", False, True)]),
         "a video deleted leaves the shelf and is in the bin")
    ytpages.restore_trash(b[0]["name"])
    t.eq((sorted(p.name for p in home.iterdir() if p.name.startswith((".", "ann"))), ytpages.list_trash()), (["annotations.json"], []), "put back, it is where it stood, and the bin is empty")
    gone = ytpages.trash_video(str(home))
    (t.tmp / "root/youtube/videos/.trash").joinpath(gone.rsplit("/", 1)[1], ".trashed-from").unlink()
    ytpages.restore_trash(ytpages.list_trash()[0]["name"])
    t.ok((home / "video.json").is_file(), "one deleted by an older Parseh comes back by its language")
    ytpages.trash_video(str(home))
    shutil.copytree(FIX / "persian" / FILM, home)
    b = ytpages.list_trash()[0]

    def refused(name, **k):
        try:
            ytpages.restore_trash(name, **k)
            return "put back"
        except ytpages.TrashError as e:
            return str(e)
    t.ok(b["taken"], "where the same video is here again, the bin says so")
    t.has(refused(b["name"]), "same id", "and putting it back is refused in words")
    shutil.rmtree(home)
    later = datetime.datetime.now() + datetime.timedelta(days=31)
    t.eq((ytpages.list_trash(now=later), refused(b["name"], now=later) != "put back", home.exists()), ([], True, False), "after thirty days it is not offered")
    t.eq([x for x in ("../x-20260101-000000", "nothing-here", None, 3) if refused(x) == "put back"], [], "nor is a name that is none of the bin's")


@test("the bin's doors, in the app")
def _(t):
    home, d = shelf(t, FILM, "persian"), t.door(app=True)
    ytpages.VIDEOS = str(t.tmp / "root/youtube/videos")
    r = d.post("/youtube/api/delete", {"video": FILM})
    b = d.get("/youtube/api/trash").json
    t.eq((r.status, r.json["ok"], b["days"], [v["id"] for v in b["videos"]]), (200, True, 30, [FILM]), "deleted in the app, the video is listed in the bin, kept thirty days")
    r = d.post("/youtube/api/trash/%s/restore" % b["videos"][0]["name"], {})
    t.eq((r.status, r.json["ok"], (home / "annotations.json").is_file()), (200, True, True), "and is put back")
    t.eq([d.post("/youtube/api/trash/" + x, {}).status for x in ("nothing-20260101-000000/restore", "..%2Fx/restore")] + [d.post("/youtube/api/trash", {}).status],
         [409, 404, 405], "what is not in the bin is refused")


@test("the bin's doors, on a computer")
def _(t):
    home, d = shelf(t, FILM, "persian"), t.door()
    ytpages.VIDEOS = str(t.tmp / "root/youtube/videos")
    ytpages.trash_video(str(home))
    name = ytpages.list_trash()[0]["name"]
    t.eq((d.get("/youtube/api/trash").status, d.post("/youtube/api/trash/%s/restore" % name, {}).status, home.exists()), (404, 404, False), "they are the app's only: there is no such door, and nothing is put back")
