The two English entries in `player.json` are the caption tracks in the public
watch page for Google Developers’ “Google I/O 2011: The YouTube Caption API,
Speech Recognition, and WebVTT captions for HTML5” (tua3DdacgOo), read on
2026-11-29. Only the fields Parseh reads are kept. Session-specific query
parameters and signatures are removed. The web track URLs returned an empty
200 response. The Android player’s original tracks returned srv3 timedtext.
The XML files are the first three cues of those responses, including the
automatic track’s empty append event and the word offsets.

`consent.html` is not recorded: these tests make no network calls. It is the
shape of the cookie-consent interstitial YouTube serves visitors in the EU
with status 200 (two forms posting to `https://consent.youtube.com/s`, the
accepting one carrying the `v` value that youtube-transcript-api turns into a
`CONSENT=YES+<v>` cookie), reduced to the fields Parseh reads.
