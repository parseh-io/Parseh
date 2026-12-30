# SPDX-License-Identifier: GPL-3.0-or-later
"""YOUTUBE'S SUBTITLES (lib/ytcaptions.py): which are offered, what is read of them, the time each word was said, and what
is said when YouTube does not answer.  YouTube's own public answers are replayed (tests/ytcaptions_fixture.py)."""
import json
import os
import sys
import threading
import time
from unittest.mock import patch

import wordtimes
import ytcaptions as yt
import ytcaptions_fixture as fixture
import ytpages
from fn import ROOT, test

READ, VIDEO = yt._read, fixture.VIDEO


def ready(t):
    yt._read, yt._LISTED, ytpages.VIDEOS = fixture.read, {}, str(t.tmp)
    fixture.CALLS.clear()


def said(fn, *a, **k):
    """-> (what the person is told, the answer's status)"""
    try:
        fn(*a, **k)
        return "nothing", 200
    except yt.Unavailable as e:
        return str(e), e.status


def ids(video, lang="en"):
    try:
        return [x["id"] for x in yt.subtitles(video, lang)["tracks"]]
    except yt.Unavailable as e:
        return str(e)


@test("which subtitles are offered")
def _(t):
    ready(t)
    got = yt.subtitles(VIDEO, "en")["tracks"]
    t.eq([(x["id"], x["automatic"]) for x in got], [(".en", False), ("a.en", True)], "the ones a person made, then the automatic ones")
    t.all(got, lambda x: x["name"] and "url" not in x, "each with its name, and without YouTube's private address")
    t.eq(yt.subtitles("NoCaptions0", "en"), {"tracks": []}, "a video without subtitles offers none")
    player = json.loads((fixture.FIX / "player.json").read_text())
    rows = player["captions"]["playerCaptionsTracklistRenderer"]["captionTracks"]
    for lang, name in (("fa", "فارسی"), ("ja", "日本語")):
        rows.append(dict(rows[0], languageCode=lang, vssId="." + lang, name={"simpleText": name}))
    rows.append(dict(rows[0], baseUrl=rows[0]["baseUrl"] + "&tlang=fr", languageCode="fr"))
    yt._LISTED[(VIDEO, int(time.monotonic() // 120))] = yt._tracks(player, VIDEO)
    t.eq(ids(VIDEO, "ja"), [".ja", ".en", ".fa", "a.en"], "the video's language first; what YouTube translated by itself is not offered")
    rows[0]["baseUrl"] = "https://other.test/api/timedtext?v=" + VIDEO
    t.has(said(yt._tracks, player, VIDEO)[0], "could not read", "an address that is not YouTube's is never opened")


@test("the text of the subtitles")
def _(t):
    ready(t)
    got = yt.subtitles(VIDEO, "en", ".en")
    t.eq((got["words"], got["lines"], "0:05.234\nBlack: Hi, my name is Naomi Black." in got["text"], "I'm a member" in got["text"]), (None, 3, True, True),
         "those a person made: the text at its hundredth of a second, and no words' times")
    for value in ("فارسیِ من", "日本語の字幕"):
        raw = json.dumps({"events": [{"tStartMs": 50, "dDurationMs": 600, "segs": [{"utf8": value}]}]}).encode()
        t.eq(yt._transcript(raw), ([{"start": 0.05, "text": value}], []), "in any script, as it is: " + value)

    def srv3(body, **k):
        caps, words = yt._transcript(('<?xml version="1.0" encoding="utf-8" ?><timedtext format="3"><body>%s</body></timedtext>' % body).encode(), **k)
        return [c["text"] for c in caps], [(w["text"].strip(), w["start"]) for w in words]
    t.eq([srv3('<p t="0" d="1000">Hello <s p="1">world</s> again</p>'), srv3('<p t="0" d="1000"><s p="1">Hello</s> <s p="2">world</s></p>')],
         [(["Hello world again"], []), (["Hello world"], [])], "words in colour or italics stay in their line")
    t.eq(srv3('<p t="1000" d="1000">Oh <s>yes</s><s t="400"> indeed</s></p>', automatic=True), (["Oh yes indeed"], [("Oh", 1.0), ("yes", 1.0), ("indeed", 1.4)]),
         "a word outside the timed ones is kept too")
    t.eq(srv3('<p t="0" d="1000">one<br/>two</p><p t="1000" d="900"><s>three</s><br/><s t="300">four</s></p>')[0], ["one two", "three four"], "a line broken in two is one line, with a space")
    raw = b'<?xml version="1.0" encoding="utf-8" ?><transcript><text start="1.5" dur="2">I&amp;#39;m &amp;quot;here&amp;quot; &amp;amp; there</text></transcript>'
    t.eq(yt._transcript(raw)[0], [{"start": 1.5, "text": 'I\'m "here" & there'}], "apostrophes and quotation marks are written as such")


@test("the time of each word")
def _(t):
    ready(t)
    got = yt.subtitles(VIDEO, "en", "a.en")
    doc = wordtimes.load(got["words"])
    t.eq((got["lines"], [(w["surface"], w["start"]) for w in doc["atoms"][:3]]), (2, [("Hi,", 5.6), ("my", 6.0), ("name", 6.16)]), "the automatic subtitles bring the time of each word")
    here, other = t.tmp / VIDEO, t.tmp / "another"
    here.mkdir(), other.mkdir()

    def kept(folder, panel):
        yes = wordtimes.adopt(got["words"], str(folder), panel, "en")["kept"]
        p = folder / "wordtimes.json"
        return yes, [(a["surface"], a["start"], wordtimes.heard(a)) for a in json.loads(p.read_text())["atoms"][:2]] if p.exists() else None
    t.eq(kept(here, "0:00\nCompletely different"), (False, None), "a text with none of its words takes no times")
    t.eq(kept(here, "1\n00:00:05,600 --> 00:00:07,000\nHi, my name is Naomi.\n"), (True, [("Hi,", 5.6, True), ("my", 6, True)]), "a subtitle file with the same words takes theirs")
    (here / "wordtimes.json").unlink(missing_ok=True)
    got = yt.subtitles(VIDEO, "en", "a.en")
    panel = got["text"].replace("Hi, my", "Hello, my")
    t.eq(kept(other, panel), (False, None), "another video takes none")
    yes, atoms = kept(here, panel)
    t.eq((yes, [a if n else (a[0], a[2]) for n, a in enumerate(atoms or [])]), (True, [("Hello,", False), ("my", 6.0, True)]), "the text corrected by hand keeps the times of the words that stayed; a word changed has none that was heard")
    raw = b'{"events":[{"tStartMs":250,"dDurationMs":100,"segs":[{"utf8":"Yes."}]}]}'
    t.eq(yt._transcript(raw, automatic=True)[1], [{"text": "Yes.", "start": 0.25, "end": 0.35}], "an automatic line of one word: the line's time is the word's")
    doc = wordtimes.empty("capture", "ja", [{"text": "日本", "start": 1, "end": 2}], "youtube")
    t.eq([(a["start"], wordtimes.heard(a)) for a in doc["atoms"]][0], (1, True), "a stretch of Japanese: its first piece has the time that was heard")
    t.eq([wordtimes.heard(a) for a in doc["atoms"]][1:], [False], "and what is worked out inside it is not said to be heard")


@test("the words that cannot be kept")
def _(t):
    ready(t)
    with patch.object(wordtimes, "sync", side_effect=ValueError("that transcript has too many words to time")):
        t.has(said(yt.subtitles, VIDEO, "en", "a.en")[0], "more words than Parseh can keep times for", "too many words: said")
    with patch.object(wordtimes, "hold", side_effect=OSError(28, "No space left on device")):
        t.eq(said(yt.subtitles, VIDEO, "en", "a.en"), ("Parseh could not save the word times of these subtitles: No space left on device.", 500), "a full disk is said to be this computer's")


@test("how YouTube is asked")
def _(t):
    ready(t)
    yt.subtitles(VIDEO, "en")
    t.eq(fixture.CALLS, [("/watch", "SOCS=CAI"), ("/youtubei/v1/player", None)], "the list costs two questions, the first saying that only the necessary cookies are taken")
    fixture.CALLS.clear()
    yt.subtitles(VIDEO, "en", ".en")
    t.eq([p for p, _c in fixture.CALLS], ["/api/timedtext"], "and the choice one more")
    t.eq(ids("ConsentOnce"), [".en", "a.en"], "YouTube's page about cookies is answered, and the subtitles are there")
    fixture.CALLS.clear()
    t.eq((said(yt.subtitles, "Consent0000", "en"), [c for _p, c in fixture.CALLS]), ((yt.CONSENT, 502), ["SOCS=CAI", "CONSENT=YES+cb.20210328-17-p0.en+FX+417"]),
         "answered and sent again all the same, it is said to be that page")
    t.eq(ids("AndroidNo00"), [".en", "a.en"], "where one of YouTube's players refuses, the other's list is used")
    t.has(said(yt.subtitles, "AndroidNo00", "en", ".en")[0], "did not make", "and an empty answer to it is said to be YouTube's")


@test("what the page is told")
def _(t):
    ready(t)

    class Ask:
        def __init__(self, body):
            self._raw = json.dumps(body).encode()

        def send_json(self, obj, code=200):
            self.said = code, obj.get("error", "")
    for body, code, words, what in (({"url": "Changed0000", "lang": "en"}, 502, "public player data", "a page of YouTube's that has changed"),
                                    ({"url": "Consent0000", "lang": "en"}, 502, "cookie-consent", "the page about cookies"),
                                    ({"url": VIDEO, "lang": "en", "track": "https://other.test/"}, 400, "no longer available", "subtitles that are not on the list"),
                                    ({"lang": "en"}, 400, "address first", "no address"), ({"url": VIDEO, "lang": "en"}, 200, "", "and all is well")):
        h = Ask(body)
        ytpages.api_subtitles(h)
        t.eq((h.said[0], words in h.said[1]), (code, True), "told in words, and whose fault it is: " + what)


@test("a YouTube that does not answer")
def _(t):
    ready(t)
    seen = []

    def slow(url, video, data=None, deadline=None, cookie=None):
        seen.append(deadline)
        yt._left(deadline)
        time.sleep(11)
        return fixture.read(url, video, data, deadline, cookie)
    yt._read, began = slow, time.monotonic()
    t.eq((said(yt.subtitles, VIDEO, "en", ".en"), len(seen), {round(x - began, 1) for x in seen}), ((yt.TIMEOUT, 502), 3, {20}),
         "every question of one press has the same twenty seconds, and then it is said that YouTube did not answer in time")

    class Quiet:                                        # a server that takes the connection and never says a word
        def __init__(self, *_a):
            self.left = None

        def settimeout(self, s):
            self.left = s

        def connect(self, _addr):
            time.sleep(self.left)
            raise TimeoutError("timed out")

        def close(self):
            pass

    class NotThere(Quiet):
        def connect(self, _addr):
            raise ConnectionRefusedError(111, "Connection refused")
    where = [(yt.socket.AF_INET, yt.socket.SOCK_STREAM, 6, "", ("127.0.0.1", 1))]

    def ask(seconds, sock, find):
        yt._read, began = READ, time.monotonic()
        with patch.object(yt.socket, "socket", sock), patch.object(yt.socket, "getaddrinfo", find):
            return said(yt._read, yt.ORIGIN + "/watch?v=x", "x", deadline=began + seconds)[0], round(time.monotonic() - began, 1)
    t.eq(ask(1, Quiet, lambda *_a, **_k: where), (yt.TIMEOUT, 1), "a YouTube that says nothing is given up at the end of the time")
    t.eq(ask(5, NotThere, lambda *_a, **_k: where), (yt.UNREACHABLE, 0), "one that refuses is said to be out of reach, at once")
    hang = threading.Event()
    t.eq(ask(0.5, Quiet, lambda *_a, **_k: hang.wait(3) and []), (yt.TIMEOUT, 0.5), "a name nobody looks up in time is given up too")
    time.sleep(3)

    def no_name(*_a, **_k):
        raise yt.socket.gaierror(yt.socket.EAI_NONAME, "Name or service not known")
    t.eq(ask(5, Quiet, no_name), (yt.NO_NAME, 0), "and a name that is not found has its own words")


@test("a file changed within one tick of the disk's clock")
def _(t):
    sys.path.insert(0, str(ROOT / "markdown/app"))
    import decks
    import store

    def again(p, text):
        was = p.stat()
        new = p.with_name(p.name + ".new")
        new.write_text(text)
        os.utime(new, ns=(was.st_atime_ns, was.st_mtime_ns))
        os.replace(new, p)
    v = t.tmp / "video.json"
    v.write_text('{"title": "a"}')
    was = ytpages._stamp(str(v))
    again(v, '{"title": "b"}')
    t.ok(ytpages._stamp(str(v)) != was, "a video's details of the same length, written in the same tick, are read again")
    (t.tmp / "items").mkdir()
    one = t.tmp / "items/one.json"
    one.write_text('{"id": "one"}')
    was = decks._schedule_stamp(t.tmp)
    again(one, '{"id": "two"}')
    t.ok(decks._schedule_stamp(t.tmp) != was, "a deck's card too")
    m = t.tmp / "meta.json"
    m.write_text('{"target": "fa"}')
    store._doc_dirs = lambda: [t.tmp]
    was = [store.hub_docs()[0]["target"] for _n in range(2)]
    again(m, m.read_text().replace('"fa"', '"ja"'))
    t.eq((was, store.hub_docs()[0]["target"]), (["fa", "fa"], "ja"), "and a document's language")
