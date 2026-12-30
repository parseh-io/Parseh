# SPDX-License-Identifier: GPL-3.0-or-later
"""What the computer's own ffmpeg does under lib/audiofile.py, taken once a run (fn/speech-sound.py reads it): recordings of every kind the toolbox takes, written by ffmpeg, and audiofile's
own answers about them.  A function test may start no program, so the programs run here,
when the shelf is made (tests/smart/scenes/speech-sound.py), and what they said is kept: heads/<name>, the first bytes of each kind, and seeded.json."""
import array
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

# 440 Hz at half of full scale in the first and the third second, silence in the second
TONES = "aevalsrc=exprs='if(lt(t\\,1)+gte(t\\,2)*lt(t\\,3)\\,0.5*sin(2*PI*440*t)\\,0)':s=44100:d=3"
# silence with two short tones, 0.6-0.7 s and 5.0-5.1 s
MARKS = "aevalsrc=exprs='if(between(t,0.6,0.7)+between(t,5.0,5.1),0.3*sin(2*PI*440*t),0)':s=%d:d=8"
SINE = "sine=frequency=440:duration=%s"
PICTURE = ("-f", "lavfi", "-i", "testsrc=duration=8:size=160x120:rate=10")
BARE = ("-id3v2_version", "0", "-write_xing", "0")
KINDS = {"a.mp3": ("-c:a", "libmp3lame"), "a.m4a": ("-c:a", "aac"), "a.aac": ("-c:a", "aac", "-f", "adts"), "a.ogg": ("-c:a", "libvorbis"), "a.opus": ("-c:a", "libopus"), "a.webm": ("-c:a", "libopus"),
         "a.wav": ("-c:a", "pcm_s16le"), "a.flac": ("-c:a", "flac"), "bare.mp3": ("-c:a", "libmp3lame", *BARE), "liar.mp3": ("-c:a", "pcm_s16le", "-f", "wav"), "a.mka": ("-c:a", "libvorbis", "-f", "matroska"),
         "22050.mp3": ("-ar", "22050", "-b:a", "8k", "-c:a", "libmp3lame", *BARE), "16000.mp3": ("-ar", "16000", "-ac", "2", "-b:a", "160k", "-c:a", "libmp3lame", *BARE), "11025.mp3": ("-ar", "11025", "-b:a", "8k", "-c:a", "libmp3lame", *BARE),
         "8000.mp3": ("-ar", "8000", "-b:a", "64k", "-c:a", "libmp3lame", *BARE), "32000.mp3": ("-ar", "32000", "-b:a", "320k", "-c:a", "libmp3lame", *BARE), "layer2.mp2": ("-ar", "32000", "-ac", "2", "-b:a", "384k", "-c:a", "mp2"),
         **{r + ".aac": ("-ar", r, "-c:a", "aac", "-f", "adts") for r in ("96000", "22050", "8000", "7350")}}
SOURCES = {"vbr.mp3": ("-c:a", "libmp3lame", "-q:a", "4"), "cbr.mp3": ("-c:a", "libmp3lame", "-b:a", "64k"), "m.m4a": ("-c:a", "aac"), "m.ogg": ("-c:a", "libvorbis"), "m.opus": ("-c:a", "libopus"), "m.wav": ("-c:a", "pcm_s16le")}


def build(tree):
    import audiofile as af
    at = lambda name: str(tree / name)      # noqa: E731
    (tree / "heads").mkdir()

    def ff(out, *args):
        subprocess.run([af.ffmpeg(), "-y", "-loglevel", "error", *map(str, args), at(out)], check=True)
        return at(out)

    def made(out, source, *codec):
        return ff(out, "-f", "lavfi", "-i", source, *codec)

    def heard(path, over=1000, rate=44100):
        """[the first, the last] second a file is louder than `over`, and its length."""
        raw = subprocess.run([af.ffmpeg(), "-v", "error", "-i", path, "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"], capture_output=True, check=True).stdout
        s = array.array("h")
        s.frombytes(raw[:len(raw) // 2 * 2])
        if sys.byteorder == "big":
            s.byteswap()
        hot = [i for i, v in enumerate(s) if abs(v) > over]
        return [hot[0] / rate if hot else None, hot[-1] / rate if hot else None, len(s) / rate]

    def said(fn, *args):
        try:
            return fn(*args)
        except af.AudioError as e:
            return str(e)

    out = {"best": af.best_output()[0], "mp3": "libmp3lame" in af.encoders()}
    with ThreadPoolExecutor(8) as many:
        def kind(name):
            p = made(name, SINE % 1, *KINDS[name])
            with open(p, "rb") as f:
                (tree / "heads" / name).write_bytes(f.read(1 << 16))
        list(many.map(kind, KINDS))
        wav, mp3 = made("ttt.wav", TONES, "-ac", "1", "-c:a", "pcm_s16le"), made("ttt.mp3", TONES, "-ac", "1", "-c:a", "libmp3lame", "-q:a", "4")
        film = ff("ttt.mp4", *PICTURE, "-i", wav, "-shortest", "-c:v", "libx264", "-c:a", "aac")
        list(many.map(lambda n: made(n, MARKS % (48000 if n.endswith("opus") else 44100), "-ac", "1", *SOURCES[n]), SOURCES))
        ff("m.mp4", *PICTURE, "-i", at("m.wav"), "-shortest", "-c:v", "libx264", "-c:a", "aac")

        # the picture of a stretch
        E = {"%s %s %s" % (n, a, b): many.submit(af.envelope, p, a, b) for n, p in (("wav", wav), ("mp3", mp3)) for a, b in ((0, 3), (1.5, 3), (2, 2.5), (1.9, 2.4), (.13, 2.97))}
        E.update({"film 0 3": many.submit(af.envelope, film, 0, 3), "wav .2 .8": many.submit(af.envelope, wav, .2, .8), "past": many.submit(af.envelope, wav, 5, 6), "off": many.submit(af.envelope, wav, 2.5, 3.5),
                  "at 20": many.submit(af.envelope, wav, 0, 3, 20), "backwards": many.submit(said, af.envelope, wav, 2, 1), "nothing": many.submit(said, af.envelope, at("nothing-here.mp3"), 0, 1)})
        E = {k: v.result() for k, v in E.items()}
        E["how many"] = [len(af.envelope(wav, 0, 1.234)), len(af.envelope(wav, 0, 1.236)), len(af.envelope(wav, 0, 1.234, rate=20)), len(af.envelope(wav, .5, .501))]
        with mock.patch.object(af, "_numpy", lambda: None), mock.patch.object(af, "_run", side_effect=AssertionError("the whole of it held in memory")):
            E["no numpy"] = af.envelope(mp3, .13, 2.97)
        with mock.patch.multiple(af, ENVELOPE_PIECE=.4, ENVELOPE_JOBS=5):
            E["mp3 in parts"] = af.envelope(mp3, .13, 2.97)
            with mock.patch.object(af, "_ENVELOPE_CHUNK", 3):
                E["wav in parts"] = af.envelope(wav, .13, 2.97)
        out["envelope"] = E

        # cuts: where the tone is in each, from every kind of source
        def cut(job):
            name, start = job
            return [name, start, *heard(af.extract(at(name), start, start + .3, at("c-%s-%s" % job)))]
        out["cuts"] = list(many.map(cut, [(n, s) for n in [*SOURCES, "m.mp4"] for s in (4.95, 5.0, 5.02, .62)]))
        six = made("six.mp3", SINE % 6, "-c:a", "libmp3lame")
        long = [[a, b, af.extract(six, a, b, at("w-%s" % a))] for a, b in ((1.25, 3.75), (0.0, .8), (4.9, 5.9))]
        out["six"] = [af.duration(six), [[b - a, af.duration(p), os.path.splitext(p)[1], af.kind(open(p, "rb").read())] for a, b, p in long]]
        took = af.extract(film, 1.0, 2.5, at("film-cut"))
        probe = os.path.join(os.path.dirname(af.ffmpeg()), "ffprobe")
        out["film"] = [af.duration(took), subprocess.run([probe, "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", took], capture_output=True, text=True).stdout.split()]
        out["backwards"] = said(af.extract, six, 1.5, 1.0, at("x"))
        out["browser"] = []
        for name, codec in (("rec.wav", ("-c:a", "pcm_s16le")), ("rec.webm", ("-c:a", "libopus"))):
            p = af.transcode(made(name, SINE % 3, *codec), at("t-" + name))
            out["browser"].append([os.path.splitext(p)[1], af.kind(open(p, "rb").read()), af.duration(p)])
        out["peaks"] = {"all": af.peaks(wav, 0, 3, 30), "half": af.peaks(wav, .2, .8, 60), "past": af.peaks(wav, 5, 6, 8), "many": [len(af.peaks(wav, .5, 1.5, n)) for n in (4000, 999999)],
                        **{n: [af.peaks(at(n), a, a + .2, 10) for a in (5.0, .6)] for n in ("vbr.mp3", "cbr.mp3")}}
    for p in tree.iterdir():
        if p.is_file():
            p.unlink()
    (tree / "seeded.json").write_text(json.dumps(out), encoding="utf-8")
