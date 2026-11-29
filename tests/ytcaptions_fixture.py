# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay only YouTube's public responses at the wire boundary of the launcher."""
import json
import urllib.parse
from pathlib import Path

FIX = Path(__file__).resolve().parent / "fixtures" / "ytcaptions"
VIDEO = "tua3DdacgOo"


def read(url, video, data=None):
    p = urllib.parse.urlsplit(url)
    player = json.loads((FIX / "player.json").read_text())
    if video == "NoCaptions0":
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
    elif video != VIDEO:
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
