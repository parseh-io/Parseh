# SPDX-License-Identifier: GPL-3.0-or-later
"""A VIDEO OF YOUTUBE'S WHOSE SOUND IS A RECORDING OF THE TAB (page/videos-tab*.mjs, page/speech-tab.mjs, journey/videos-tab.mjs): an Italian one of seven
captions, and the same whose first caption with words is at 0.4 s, so that its stretch begins with the video."""
import json
from pathlib import Path

from scene import LOADED, scene

FIX, YT, ZERO = Path(__file__).parents[2] / "fixtures/videos/italian/kL9mN1oP3qR", "kL9mN1oP3qR", "zR0aB1cD2eF"


def shelf(tree):
    LOADED["speech-adding"].library(tree)
    for vid in (YT, ZERO):
        d = tree / "root/youtube/videos/italian" / vid
        (d / "parts").mkdir(parents=True)
        meta, ann = (json.loads((FIX / n).read_text(encoding="utf-8")) for n in ("video.json", "annotations.json"))
        meta.update(id=vid, url="https://www.youtube.com/watch?v=" + vid)
        ann["video"] = vid
        if vid == ZERO:
            del ann["segments"][0]
            ann["segments"][0]["start"] = 0.4
        for name, what in (("video.json", meta), ("annotations.json", ann)):
            (d / name).write_text(json.dumps(what, ensure_ascii=False, indent=1), encoding="utf-8")


def files(d, *ends):
    return sorted(p.name for p in d.iterdir() if p.is_file() and p.suffix in ends) if d.is_dir() else []


def video(name, ffmpeg=None):
    @scene(name)
    def go(s):
        s.door(shelf)
        import audiofile
        if ffmpeg is None:
            audiofile.ffmpeg = lambda: None                       # a clip is kept as the page made it, a WAV: what ffmpeg makes of one is the journey's
        s.opens("/youtube/v/%s/" % YT)

    @go.later("the tray")
    def tray(s):
        d = s.tree / "tray"
        return {n: json.loads((d / (n + ".json")).read_text(encoding="utf-8")).get("source") for n in files(d, ".wav", ".mp3", ".m4a")}

    @go.later("the deck")
    def deck(s):
        return [[p.name, p.read_text(encoding="utf-8")] for p in sorted((s.tree / "exercises").rglob("*")) if p.parent.name == "items" and p.suffix == ".json"] + [
            [p.name, ""] for p in sorted((s.tree / "exercises").rglob("audio/*"))]

    @go.later("the notes for Anki")
    def notes(s):
        out = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((s.tree / "anki").rglob("cards/*.json"))]
        tray = {p.read_bytes() for p in (s.tree / "tray").iterdir() if p.is_file()}
        return [[n["fa"], n["snd_front"], n["snd_back"], [p.read_bytes() in tray for p in (s.tree / "anki").rglob("media/" + (n["snd_front"] or "-"))]] for n in out]

    @go.later("the picture of its sound")
    def wave(s):
        p = s.tree / "root/youtube/videos/italian" / YT / "waveform.json"
        return p.read_text(encoding="utf-8") if p.exists() else None
    return go


video("videos-tab")


# ---------------------------------------------------------------- the add page: the same recording, transcribed there
ITALIAN = [[0.0, 2.0, " Buongiorno a tutti"], [2.5, 4.5, " oggi andiamo al mercato"], [6.0, 8.0, " compriamo la frutta"]]


def added(go):
    def videos(s):
        return s.tree / "root" / "youtube" / "videos"

    @go.later("what became of it")
    def became(s):
        """[the state of each job, the temporary sound, the pictures of a sound held for a video, the videos there are]"""
        import sttjobs
        return [[j["state"] for j in sttjobs.JOBS.values()] + ["cancelled"] * len(sttjobs.TOMBS), files(s.tree / "stt/tmp", ".pcm"), len(files(videos(s) / ".waveforms", ".json")),
                sorted(p.name for p in videos(s).glob("*/*") if p.is_dir() and p.parent.name[0] != ".")]

    @go.later("the picture held")
    def held(s):
        return [json.loads(p.read_text(encoding="utf-8")) for p in (videos(s) / ".waveforms").glob("*.json")]

    @go.later("the pictures beside the videos")
    def beside(s):
        return [p.read_text(encoding="utf-8") for p in videos(s).glob("*/*/waveform.json")]

    @go.later("what the transcriber was given")
    def given(_s):
        return [{k: q.get(k) for k in ("samples", "peak", "language", "device")} for q in LOADED["speech-worker"].SEEN if q["kind"] == "transcribe"]

    @go.later("a piece of the sound is lost")
    def lost(s):
        import sttjobs
        for job in sttjobs.JOBS.values():
            with sttjobs.LOCK:
                job["have"] -= 100

    @go.later("the disk is full")
    def full(_s):
        import sttjobs
        sttjobs._free = lambda _path: 0


added(LOADED["speech-adding"].adding("a tab", segments=ITALIAN, delay=2, load_delay=2, opens="/youtube/add/?src=yt&by=empty"))
added(LOADED["speech-adding"].adding("a tab, in Persian", delay=2, load_delay=2, opens="/youtube/add/?src=yt&by=empty"))
