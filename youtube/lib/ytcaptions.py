# SPDX-License-Identifier: GPL-3.0-or-later
"""Read the original subtitle tracks published by YouTube's public player."""
import functools
import http.client
import json
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import check_annotations as ca
import wordtimes

ORIGIN = "https://www.youtube.com"
LIMIT = 8 << 20
CHANGED = "YouTube sent subtitles in a format Parseh could not read."
REFUSED = "YouTube did not make these subtitles available to Parseh."


class Unavailable(ValueError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    # A consent or sign-in page cannot supply a public transcript.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _read(url, video, data=None):
    headers = {"Referer": ORIGIN + "/watch?v=" + video, "Accept-Language": "en"}
    if data is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=8) as res:
            deadline = time.monotonic() + 12
            chunks, size = [], 0
            while size <= LIMIT and time.monotonic() < deadline:
                chunk = res.read1(65536)
                if not chunk:
                    return b"".join(chunks)
                size += len(chunk)
                chunks.append(chunk)
            raise Unavailable("YouTube's subtitle response was too large or took too long.")
    except urllib.error.HTTPError as e:
        raise Unavailable("%s (HTTP %s)" % (REFUSED, e.code)) from None
    except (OSError, EOFError, http.client.HTTPException) as e:
        raise Unavailable("YouTube did not answer in time. You can try again.") from e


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


@functools.lru_cache(maxsize=12)
def _list(video, minute):
    page = _read(ORIGIN + "/watch?v=" + video + "&hl=en", video).decode("utf-8")
    assignment = re.search(r'ytInitialPlayerResponse\s*=\s*', page)
    key = re.search(r'"INNERTUBE_API_KEY":\s*"([a-zA-Z0-9_-]+)"', page)
    if not assignment:
        raise Unavailable("YouTube did not send its public player data. It may require sign-in or have changed its page.")
    player, _ = json.JSONDecoder().raw_decode(page, assignment.end())
    return _tracks(player, video), key.group(1) if key else None


def _signed_track(track, video):
    # The Android player currently supplies srv3; the web player may supply json3.
    url = track["url"]
    if "fmt" not in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query):
        url += "&fmt=srv3"
    return _read(url, video)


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
        for row in root.findall("text"):
            yield float(row.attrib["start"]) * 1000, float(row.get("dur", 0)) * 1000, [("".join(row.itertext()), None)]
        return
    if root.tag != "timedtext" or root.find("body") is None:
        raise Unavailable(CHANGED)
    for row in root.findall("body/p"):
        segs = [("".join(s.itertext()), s.get("t")) for s in row.findall("s")]
        yield int(row.attrib["t"]), int(row.get("d", 0)), segs or [("".join(row.itertext()), None)]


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
    """List tracks or return the selected track. Only server-discovered URLs are ever opened."""
    if not re.fullmatch(r"[a-zA-Z0-9_-]{11}", video or ""):
        raise Unavailable("Enter the video's YouTube address first.")
    try:
        tracks, key = _list(video, int(time.monotonic() // 120))
        if track_id is None:
            def order(t):
                code = t["lang"].lower()
                return (code.split("-")[0] != language.lower().split("-")[0], t["automatic"], code != language.lower(), t["name"])
            return {"tracks": [{k: v for k, v in row.items() if k != "url"} for row in sorted(tracks, key=order)]}
        track = next((t for t in tracks if t["id"] == track_id), None)
        if not track:
            raise Unavailable("This subtitle track is no longer available. Get the tracks again.")
        raw = _signed_track(track, video)
        if not raw.strip() and key:
            # Some web timedtext URLs return HTTP 200 with zero bytes. Ask the public
            # player for the same original track in its native Android representation.
            player = json.loads(_read(ORIGIN + "/youtubei/v1/player?key=" + key, video, {
                "context": {"client": {"clientName": "ANDROID", "clientVersion": "20.10.38", "hl": "en"}},
                "videoId": video}))
            native = next((t for t in _tracks(player, video) if t["id"] == track_id), None)
            raw = _signed_track(native, video) if native else b""
        if not raw.strip():
            raise Unavailable(REFUSED)
        captions, words = _transcript(raw, track["automatic"])
        text = ca.transcript_text(captions)
        token = None
        if words:
            token = secrets.token_urlsafe(12)
            doc = wordtimes.sync(wordtimes.empty(token, language, words, source="youtube"), captions, language)
            doc.update(panel_sha256=wordtimes.panel_hash(text), video=video)
            wordtimes.hold(token, doc)
        return {"text": text, "lines": len(captions), "words": token}
    except Unavailable:
        raise
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, ET.ParseError, RecursionError) as e:
        raise Unavailable(CHANGED) from e
