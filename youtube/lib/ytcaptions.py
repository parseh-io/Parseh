# SPDX-License-Identifier: GPL-3.0-or-later
"""Read the original subtitle tracks published by YouTube's public player."""
import functools
import html
import http.client
import json
import re
import secrets
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import check_annotations as ca
import wordtimes

ORIGIN = "https://www.youtube.com"
LIMIT = 8 << 20
BUDGET = 20          # seconds for everything one request to Parseh asks of YouTube
PER_READ = 8         # no single connect or read waits longer than this
CHANGED = "YouTube sent subtitles in a format Parseh could not read."
REFUSED = "YouTube did not make these subtitles available to Parseh."
TIMEOUT = "YouTube did not answer in time. You can try again."
NO_NAME = "Parseh could not look up YouTube’s address. There may be no internet connection."
UNREACHABLE = "Parseh could not reach YouTube. There may be no internet connection."
TOO_LARGE = "YouTube’s subtitle response was too large."
CONSENT = ("YouTube sent its cookie-consent page instead of the video’s page, so Parseh could not see "
           "the subtitles.")
# YouTube's consent cookie meaning "only the necessary cookies", the one yt-dlp sends.
# youtube-transcript-api answers a consent page that still comes with CONSENT=YES+<v>.
SOCS = "SOCS=CAI"
ANDROID = {"clientName": "ANDROID", "clientVersion": "20.10.38", "hl": "en"}


class Unavailable(ValueError):
    status = 502     # YouTube refused, failed or changed: an upstream fault


class BadRequest(Unavailable):
    status = 400


class LocalFault(Unavailable):
    status = 500


class NoRedirect(urllib.request.HTTPRedirectHandler):
    # A consent or sign-in page cannot supply a public transcript.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _left(deadline):
    left = deadline - time.monotonic()
    if left <= 0:
        raise Unavailable(TIMEOUT)
    return min(PER_READ, left)


def _resolve(host, port, deadline):
    # getaddrinfo has no timeout of its own: ask in a thread and stop waiting at the deadline.
    box = {}

    def ask():
        try:
            box["ok"] = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
        except OSError:
            box["err"] = True
    worker = threading.Thread(target=ask, daemon=True)
    worker.start()
    worker.join(max(0.0, deadline - time.monotonic()))
    if worker.is_alive():
        raise Unavailable(TIMEOUT)
    if "err" in box or not box.get("ok"):
        raise Unavailable(NO_NAME)
    return box["ok"]


def _connector(deadline):
    def connect(address, timeout=None, source_address=None, *rest, **kw):
        host, port = address
        error = None
        for family, kind, proto, _, addr in _resolve(host, port, deadline):
            sock = socket.socket(family, kind, proto)
            try:
                sock.settimeout(_left(deadline))     # IPv6 then IPv4 share one deadline
                sock.connect(addr)
                return sock
            except OSError as e:
                error = e
                sock.close()
        raise error or OSError("no address")
    return connect


class _Bounded(http.client.HTTPSConnection):
    def __init__(self, *args, deadline, socks, **kw):
        super().__init__(*args, **kw)
        self._create_connection = _connector(deadline)
        self._socks = socks

    def connect(self):
        super().connect()
        self._socks.append(self.sock)


class _BoundedHandler(urllib.request.HTTPSHandler):
    def __init__(self, deadline, socks):
        super().__init__()
        self._make = functools.partial(_Bounded, deadline=deadline, socks=socks)

    def https_open(self, req):
        return self.do_open(self._make, req, context=self._context)


def _read(url, video, data=None, *, deadline, cookie=None):
    headers = {"Referer": ORIGIN + "/watch?v=" + video, "Accept-Language": "en"}
    if cookie:
        headers["Cookie"] = cookie
    if data is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers)
    socks = []
    opener = urllib.request.build_opener(NoRedirect, _BoundedHandler(deadline, socks))
    try:
        with opener.open(req, timeout=_left(deadline)) as res:
            chunks, size = [], 0
            while True:
                left = _left(deadline)
                for sock in socks:
                    sock.settimeout(left)
                chunk = res.read1(65536)
                if not chunk:
                    return b"".join(chunks)
                size += len(chunk)
                if size > LIMIT:
                    raise Unavailable(TOO_LARGE)
                chunks.append(chunk)
    except urllib.error.HTTPError as e:
        raise Unavailable("%s (HTTP %s)" % (REFUSED, e.code)) from None
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError):
            raise Unavailable(TIMEOUT) from e
        raise Unavailable(UNREACHABLE) from e
    except TimeoutError as e:
        raise Unavailable(TIMEOUT) from e
    except (OSError, EOFError, http.client.HTTPException) as e:
        raise Unavailable(UNREACHABLE) from e


def _tracks(player, video):
    status = player["playabilityStatus"]
    if status["status"] != "OK":
        raise Unavailable("YouTube could not play this video. " + str(status.get("reason") or REFUSED))
    if player.get("videoDetails", {}).get("videoId") != video:
        raise Unavailable(CHANGED)
    if "captions" not in player:
        return []
    rows = player["captions"]["playerCaptionsTracklistRenderer"]["captionTracks"]
    tracks = []
    for row in rows:
        url = row["baseUrl"]
        dest = urllib.parse.urlsplit(url)
        query = urllib.parse.parse_qs(dest.query, keep_blank_values=True)
        if row.get("isTranslated") or "tlang" in query:
            continue
        if (dest.scheme != "https" or dest.netloc not in ("www.youtube.com", "youtube.com")
                or dest.path != "/api/timedtext" or query.get("v") != [video]):
            raise Unavailable(CHANGED)
        lang = row["languageCode"]
        name = row.get("name") or {}
        label = name.get("simpleText") or "".join(r["text"] for r in name.get("runs", [])) or lang
        track_id = row.get("vssId") or (lang + ":" + row.get("kind", "") + ":" + label)
        tracks.append({"id": track_id, "lang": lang, "name": label,
                       "automatic": row.get("kind") == "asr", "url": url})
    return tracks


def _consent(page):
    return 'action="https://consent.youtube.com/s"' in page


def _watch(video, deadline):
    url = ORIGIN + "/watch?v=" + video + "&hl=en"
    page = _read(url, video, deadline=deadline, cookie=SOCS).decode("utf-8", "replace")
    if _consent(page):
        v = re.search(r'name="v" value="([^"]*)"', page)
        if v:
            page = _read(url, video, deadline=deadline, cookie="CONSENT=YES+" + v.group(1)).decode("utf-8", "replace")
        if _consent(page):
            raise Unavailable(CONSENT)
    return page


_LISTED = {}


def _list_clear():
    _LISTED.clear()


def _list(video, deadline):
    """The original tracks, kept two minutes: their signed addresses expire.

    The watch page supplies the InnerTube key; the tracks come from the ANDROID
    player, as youtube-transcript-api reads them, because the web player's
    timedtext addresses answer an empty 200 today (tests/fixtures/ytcaptions).
    The web player's own list is the fallback when that player refuses."""
    slot = (video, int(time.monotonic() // 120))
    if slot in _LISTED:
        return _LISTED[slot]
    page = _watch(video, deadline)
    assignment = re.search(r'ytInitialPlayerResponse\s*=\s*', page)
    key = re.search(r'"INNERTUBE_API_KEY":\s*"([a-zA-Z0-9_-]+)"', page)
    web = json.JSONDecoder().raw_decode(page, assignment.end())[0] if assignment else None
    tracks = None
    if key:
        try:
            player = json.loads(_read(ORIGIN + "/youtubei/v1/player?key=" + key.group(1), video,
                                      {"context": {"client": ANDROID}, "videoId": video}, deadline=deadline))
            tracks = _tracks(player, video)
        except Unavailable as e:
            if web is None or str(e) in (TIMEOUT, NO_NAME, UNREACHABLE, TOO_LARGE):
                raise
        except (AttributeError, KeyError, TypeError, ValueError):
            if web is None:
                raise
    if tracks is None:
        if web is None:
            raise Unavailable("YouTube did not send its public player data. It may require sign-in or have changed its page.")
        tracks = _tracks(web, video)
    if len(_LISTED) >= 12:
        _LISTED.clear()
    _LISTED[slot] = tracks
    return tracks


def _signed_track(track, video, deadline):
    # The Android player currently supplies srv3; the web player may supply json3.
    url = track["url"]
    if "fmt" not in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query):
        url += "&fmt=srv3"
    return _read(url, video, deadline=deadline)


def _srv3(row):
    """A srv3 <p> as (text, offset) segments. Words carry offsets only in <s t=...>."""
    for br in row.iter("br"):                    # a line break inside a cue is a space
        br.tail = " " + (br.tail or "")
    if not any(s.get("t") is not None for s in row.iter("s")):
        return [("".join(row.itertext()), None)]   # styled or plain: all of its text, once
    segs = [(row.text, None)] if (row.text or "").strip() else []
    for child in row:
        segs.append(("".join(child.itertext()), child.get("t") if child.tag == "s" else None))
        if child.tail:
            segs.append((child.tail, None))
    return segs


def _events(raw):
    """Yield (start ms, duration ms, [(text, offset ms or None)]) for visible cues."""
    raw = raw.lstrip()
    if raw.startswith(b"{"):
        for event in json.loads(raw)["events"]:
            if event.get("segs"):
                yield (event["tStartMs"], event.get("dDurationMs", 0),
                       [(s["utf8"], s.get("tOffsetMs")) for s in event["segs"]])
        return
    if b"<!" in raw:  # timedtext uses neither entities nor a DTD
        raise Unavailable(CHANGED)
    root = ET.fromstring(raw)
    if root.tag == "transcript":
        # format 1 escapes its text a second time: "&amp;#39;" is an apostrophe
        for row in root.findall("text"):
            yield (float(row.attrib["start"]) * 1000, float(row.get("dur", 0)) * 1000,
                   [(html.unescape("".join(row.itertext())), None)])
        return
    if root.tag != "timedtext" or root.find("body") is None:
        raise Unavailable(CHANGED)
    for row in root.findall("body/p"):
        yield int(row.attrib["t"]), int(row.get("d", 0)), _srv3(row)


def _transcript(raw, automatic=False):
    captions, words = [], []
    for ms, duration, segments in _events(raw):
        line = " ".join("".join(s for s, _ in segments).split())
        if not line:                    # automatic captions append blank cues between lines
            continue
        start = ms / 1000
        captions.append({"start": start, "text": line})
        # An ASR cue with a single word has no relative offset to write. Its
        # cue start is still that word's published timestamp.
        timed = any(t is not None for _, t in segments) or (automatic and len(segments) == 1 and len(line.split()) == 1)
        if not timed:
            # Keep untimed text in its original position. A long untimed cue can
            # exceed the editor's local matching window and discard later starts.
            words.append({"text": line, "start": start, "end": start + duration / 1000, "estimated": True})
            continue
        position = start
        for i, (word, offset) in enumerate(segments):
            if not word.strip():
                continue
            if offset is not None:
                position = start + int(offset) / 1000
            span = {"text": word, "start": position, "end": None}
            # In a timed cue the first word has an implicit offset of zero.
            if i and offset is None:
                span["estimated"] = True
            words.append(span)
        if duration:
            words[-1]["end"] = start + duration / 1000
    # The display durations of rolling captions overlap the following line.
    for word, after in zip(words, words[1:]):
        word["end"] = min(word["end"], after["start"]) if word["end"] is not None else after["start"]
    if not captions:
        raise Unavailable("YouTube returned a subtitle track with no lines.")
    return captions, words if any(not w.get("estimated") for w in words) else []


def subtitles(video, language, track_id=None):
    """List tracks or return the selected track. Only server-discovered URLs are ever opened.

    Every read YouTube is asked for shares one deadline of BUDGET seconds."""
    if not re.fullmatch(r"[a-zA-Z0-9_-]{11}", video or ""):
        raise BadRequest("Enter the video's YouTube address first.")
    deadline = time.monotonic() + BUDGET
    try:
        tracks = _list(video, deadline)
        if track_id is None:
            def order(t):
                code = t["lang"].lower()
                return (code.split("-")[0] != language.lower().split("-")[0], t["automatic"], code != language.lower(), t["name"])
            return {"tracks": [{k: v for k, v in row.items() if k != "url"} for row in sorted(tracks, key=order)]}
        track = next((t for t in tracks if t["id"] == track_id), None)
        if not track:
            raise BadRequest("This subtitle track is no longer available. Get the tracks again.")
        raw = _signed_track(track, video, deadline)
        if not raw.strip():
            raise Unavailable(REFUSED)
        captions, words = _transcript(raw, track["automatic"])
        text = ca.transcript_text(captions)
    except Unavailable:
        raise
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, ET.ParseError, RecursionError) as e:
        raise Unavailable(CHANGED) from e
    token = None
    if words:
        token = secrets.token_urlsafe(12)
        try:
            doc = wordtimes.sync(wordtimes.empty(token, language, words, source="youtube"), captions, language)
        except ValueError as e:
            raise Unavailable("These subtitles have more words than Parseh can keep times for."
                              if "too many words" in str(e) else CHANGED) from e
        doc.update(panel_sha256=wordtimes.panel_hash(text), video=video)
        try:
            wordtimes.hold(token, doc)
        except ValueError as e:
            raise LocalFault("Parseh could not keep the word times of these subtitles.") from e
        except OSError as e:
            raise LocalFault("Parseh could not save the word times of these subtitles: %s."
                             % (e.strerror or e.__class__.__name__)) from e
    return {"text": text, "lines": len(captions), "words": token}
