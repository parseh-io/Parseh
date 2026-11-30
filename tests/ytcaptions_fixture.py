# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay only YouTube's public responses at the wire boundary of the launcher."""
import json
import urllib.parse
from pathlib import Path

FIX = Path(__file__).resolve().parent / "fixtures" / "ytcaptions"
VIDEO = "tua3DdacgOo"


CALLS = []   # (path, cookie) of every read, for the tests that count them


def read(url, video, data=None, deadline=None, cookie=None):
    p = urllib.parse.urlsplit(url)
    CALLS.append((p.path, cookie))
    player = json.loads((FIX / "player.json").read_text())
    consent = (FIX / "consent.html").read_bytes()
    if video == "Consent0000" and p.path == "/watch":
        return consent                      # still the consent page, whatever cookie is sent
    if video in ("ConsentOnce", "AndroidNo00"):
        if video == "ConsentOnce" and p.path == "/watch" and cookie != "CONSENT=YES+cb.20210328-17-p0.en+FX+417":
            return consent
        player["videoDetails"]["videoId"] = video
        for row in player["captions"]["playerCaptionsTracklistRenderer"]["captionTracks"]:
            row["baseUrl"] = row["baseUrl"].replace("v=" + VIDEO, "v=" + video)
        if video == "AndroidNo00" and p.path == "/youtubei/v1/player":
            return json.dumps({"playabilityStatus": {"status": "LOGIN_REQUIRED",
                                                     "reason": "Sign in to confirm you’re not a bot"}}).encode()
    elif video == "NoCaptions0":
        player.pop("captions")
        player["videoDetails"]["videoId"] = video
    elif video == "TwoScripts0":
        player["videoDetails"]["videoId"] = video
        rows = player["captions"]["playerCaptionsTracklistRenderer"]["captionTracks"]
        rows[:] = [dict(rows[0], vssId="." + lang, languageCode=lang, name={"simpleText": label},
                        baseUrl="https://www.youtube.com/api/timedtext?v=" + video + "&lang=" + lang)
                   for lang, label in [("fa", "فارسی"), ("ja", "日本語")]]
    elif video == "Changed0000":
        return b"<html>Different player</html>"
    elif video not in (VIDEO, "Consent0000"):
        raise AssertionError("unexpected fixture video: " + video)
    if p.path == "/watch":
        return ('<script>var ytInitialPlayerResponse = ' + json.dumps(player) +
                ';</script><script>{"INNERTUBE_API_KEY":"fixture"}</script>').encode()
    if p.path == "/youtubei/v1/player":
        assert data["videoId"] == video
        for row in player["captions"]["playerCaptionsTracklistRenderer"]["captionTracks"]:
            row["baseUrl"] += "&c=ANDROID"
        return json.dumps(player).encode()
    assert p.path == "/api/timedtext"
    q = urllib.parse.parse_qs(p.query)
    if video == "TwoScripts0":
        text = "کتاب من" if q.get("lang") == ["fa"] else "日本語の字幕"
        return json.dumps({"events": [{"tStartMs": 501, "segs": [{"utf8": text}]}]}).encode()
    if "c" not in q:
        return b""
    return (FIX / ("asr.xml" if q.get("kind") == ["asr"] else "manual.xml")).read_bytes()


def install():
    import ytcaptions
    import ytpages
    ytcaptions._read = read
    # Starting the test video empty also looks up its title.
    ytpages.oembed_why = lambda vid: ({"title": "Caption API", "channel": "Google Developers"}, "")
