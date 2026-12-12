#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""One transcription session, reported on stdout as JSON lines.

    python3 sttworker.py <spec.json>          # made by lib/sttjobs.py, never by hand

Run by the server with Parseh's own Python and PYTHONPATH pointing at the
speech runtime (stt/runtime/...), where faster-whisper, CTranslate2, PyAV and
their own numpy live.  THE SERVER NEVER IMPORTS THEM: two numpys in one
process is fatal, and a broken GPU library can abort the interpreter it is
loaded into.  So the heavy work has a process of its own, which is also what
lets Stop kill it and lets a stopped server take it along.

WHAT IT SPEAKS -- one JSON object a line, ASCII only (a Windows console is
not UTF-8; the server's json.loads gives the Unicode back exactly):

    {"t":"device","device":"cpu"|"cuda","fell_back":false}
    {"t":"loading"}
    {"t":"progress","done":<media seconds>,"total":<media seconds>}
    {"t":"first-pass","segments":[...],...}
    {"t":"second-pass","done":<suspect words>,"total":<suspect words>,...}
    {"t":"done","segments":[{"start","end","text"}],"duration":<s>,"language":"fa"}
    {"t":"error","code":"...","say":"a human sentence"}

THE SPEC selects the source: {source_path, audio_kind:"pcm16"|"media", lang,
model_path, device, cpu_threads, compute:{cpu:"int8", cuda:[...]}, mode,
film, parent, second_pass}. When second_pass is true, the server returns one
stdin line {word_ids:[...]} after checking the first result in the dictionary.
This fixed list refers only to first-pass words. The loaded model and original
audio are reused; cropped decoding adds evidence without changing source text.
Every value was made by the server from inputs it had
checked, and is checked AGAIN here against short lists of what is allowed:
a value that is not on them never reaches CTranslate2 -- the precision
formats, the device and the model path are Parseh's to choose, never a
person's or a page's.

WHICH DEVICE.  `mode` is what the person chose:
    cpu   the CPU, int8, and CUDA is never so much as asked about;
    auto  the GPU when the server found one ready (`device`), and then, if it
          fails to load OR fails while the words are being made (the lazy
          "libcublas not found" and an out-of-memory both arrive that way),
          ONE more try on the CPU, from the start, said in `fell_back`;
    cuda  the GPU, and any failure is the person's to hear: no switching.

TEXT IS KEPT AS WHISPER GIVES IT: no transliteration, no translation
(task="transcribe"), Unicode and punctuation untouched.
"""
import gc
import json
import math
from numbers import Real
import os
import re
import sys
import threading
import time
import traceback

MODES = ("auto", "cpu", "cuda")
CPU_COMPUTE = "int8"
GPU_COMPUTE = ("int8_float16", "float16")       # in this order: the lighter first
SAMPLE_RATE = 16000
BEAM_SIZE = 5
# a0.8.3: the settings a loop is decoded with the second time (faster-whisper's own
# defaults, which Parseh's profiles narrow): no conditioning on the text before, so
# the repeated line is not fed back as the prompt, and a temperature ladder that
# decodes a window again, hotter, when its text compresses too well (a repetition)
# or is too unlikely
RETRY = {"condition_on_previous_text": False, "temperature": (0.0, 0.2, 0.4, 0.6, 0.8, 1.0),
         "compression_ratio_threshold": 2.4, "log_prob_threshold": -1.0, "no_speech_threshold": 0.6}
TICK = 0.25                                     # seconds between progress lines, at most
# \Z and not $: `$` also matches before a trailing newline, which is no letter
LANG_RE = re.compile(r"^[a-z]{2,3}\Z")

# what the person is told; the technical text goes to stderr, which the
# server keeps in its own log
SAYS = {
    "bad-spec": "The transcription could not be started.",
    "audio-gone": "The temporary recording disappeared.",
    "film-changed": "The film changed since you named it -- name it again.",
    "film-undecodable": "The local film could not be decoded.",
    "no-sound": "There is no sound in it to listen to.",
    "model-load": "The model could not be loaded.",
    'word-timestamps': 'The selected speech model could not provide word timestamps. Its package needs compatibility review.',
    "no-memory": "The computer ran out of memory for this model.",
    "gpu-error": "CUDA was requested but could not be initialized. "
                 "Choose Automatic or CPU to use the processor instead.",
    "gpu-memory": "The graphics card ran out of memory for this model. "
                  "Choose Automatic or CPU to use the processor instead.",
    "broken": "Speech to text could not start. Reinstall it in Settings, under Speech to text.",
    "failed": "Transcription failed.",
}


class Refused(Exception):
    def __init__(self, code, say=None):
        Exception.__init__(self, code)
        self.code = code
        self.say = say or SAYS.get(code) or SAYS["failed"]


def send(obj):
    """One line to the server.  A pipe nobody reads any more means the server
    has gone: there is nobody to work for."""
    try:
        sys.stdout.write(json.dumps(obj) + "\n")
        sys.stdout.flush()
    except (BrokenPipeError, OSError, ValueError):
        os._exit(3)


def log(where, exc=None):
    """The technical side, for the server's log (never the person's screen)."""
    sys.stderr.write("sttworker: %s\n" % where)
    if exc is not None:
        traceback.print_exception(type(exc), exc, exc.__traceback__, file=sys.stderr)
    sys.stderr.flush()


# ------------------------------------------------------------------- the spec
_CATALOGUE = None


_LOOPRULE = None


def rules_loop():
    """lib/looprule.py, by its path (lib/ is off this child's import path)."""
    global _LOOPRULE
    if _LOOPRULE is None:
        import importlib.util
        path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "looprule.py")
        module_spec = importlib.util.spec_from_file_location("parseh_looprule", path)
        _LOOPRULE = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(_LOOPRULE)
    return _LOOPRULE


def catalogue():
    global _CATALOGUE
    if _CATALOGUE is None:
        import importlib.util
        path = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'speechmodels.py')
        module_spec = importlib.util.spec_from_file_location('parseh_speechmodels', path)
        _CATALOGUE = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(_CATALOGUE)
    return _CATALOGUE


def read_spec(path):
    """The spec, checked value by value -> a dict this file may act on."""
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError, RecursionError):
        raise Refused("bad-spec")
    if not isinstance(raw, dict):
        raise Refused("bad-spec")
    spec = {}
    src = raw.get("source_path")
    if not isinstance(src, str) or not src or "\0" in src or not os.path.isabs(src):
        raise Refused("bad-spec")
    spec["source_path"] = src
    if raw.get("audio_kind") not in ("pcm16", "media"):
        raise Refused("bad-spec")
    spec["audio_kind"] = raw["audio_kind"]
    lang = raw.get("lang")
    if not isinstance(lang, str) or not LANG_RE.match(lang):
        raise Refused("bad-spec")
    spec["lang"] = lang
    models = catalogue()
    ident = raw.get('model_id', models.DEFAULT_MODEL)
    if not isinstance(ident, str) or ident not in models.ALLOWED_MODELS or not models.compatible(ident, lang):
        raise Refused('bad-spec')
    spec['model_id'] = ident
    spec['decoding'] = models.decoding(ident)
    model = raw.get("model_path")
    if not isinstance(model, str) or not model or "\0" in model or not os.path.isabs(model) \
            or not os.path.isdir(model):
        raise Refused("bad-spec")
    spec["model_path"] = model
    aligner = raw.get("aligner_path")
    if aligner is not None:
        if not isinstance(aligner, str) or not os.path.isabs(aligner) or not os.path.isdir(aligner):
            raise Refused("bad-spec")
        # The worker will only read these immutable, server-selected files.
        if not os.path.isfile(os.path.join(aligner, "model.int8.onnx")):
            raise Refused("bad-spec")
    spec["aligner_path"] = aligner
    if type(raw.get("second_pass", False)) is not bool:
        raise Refused("bad-spec")
    spec["second_pass"] = raw.get("second_pass", False)
    # the loop rule's two numbers, the server's (lib/sttjobs.py LOOP_RUN, LOOP_SHARE)
    loop = raw.get("loop", [rules_loop().RUN, rules_loop().SHARE])
    if (not isinstance(loop, list) or len(loop) != 2 or type(loop[0]) is not int
            or not 2 <= loop[0] <= 10 ** 6 or isinstance(loop[1], bool)
            or not isinstance(loop[1], (int, float)) or not 0 < loop[1] <= 1):
        raise Refused("bad-spec")
    spec["loop"] = (loop[0], float(loop[1]))
    recheck = raw.get('recheck')
    if recheck is not None:
        if (not isinstance(recheck, dict) or set(recheck) != {'segments', 'word_ids'}
                or not isinstance(recheck['segments'], list) or len(recheck['segments']) > 200000
                or not isinstance(recheck['word_ids'], list) or len(recheck['word_ids']) > 200000
                or any(not isinstance(w, str) or not re.fullmatch(r's\d+w\d+', w) for w in recheck['word_ids'])
                or len(set(recheck['word_ids'])) != len(recheck['word_ids'])):
            raise Refused('bad-spec')
    spec['recheck'] = recheck
    mode = raw.get("mode")
    device = raw.get("device")
    if mode not in MODES or device not in ("cpu", "cuda"):
        raise Refused("bad-spec")
    spec["mode"], spec["device"] = mode, device
    threads = raw.get("cpu_threads")
    if isinstance(threads, bool) or not isinstance(threads, int) or not 1 <= threads <= 64:
        raise Refused("bad-spec")
    spec["cpu_threads"] = threads
    comp = raw.get("compute")
    if not isinstance(comp, dict) or comp.get("cpu") != CPU_COMPUTE:
        raise Refused("bad-spec")
    gpu = comp.get("cuda")
    if not isinstance(gpu, list) or not gpu or any(c not in GPU_COMPUTE for c in gpu):
        raise Refused("bad-spec")
    spec["gpu_compute"] = [c for c in GPU_COMPUTE if c in gpu]
    film = raw.get("film")
    if film is not None:
        if not isinstance(film, list) or len(film) != 3 or not all(
                isinstance(x, int) and not isinstance(x, bool) for x in film):
            raise Refused("bad-spec")
    spec["film"] = film
    parent = raw.get("parent")
    spec["parent"] = parent if isinstance(parent, int) and not isinstance(parent, bool) else None
    return spec


# ---------------------------------------------------------------- the parent
def alive(pid):
    """Is a process still there?  (Not by signalling it: on Windows that would
    end it.  The same test lib/updater.py makes.)"""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x00100000 | 0x1000, False, pid)   # SYNCHRONIZE | QUERY_LIMITED
        if not h:
            return False
        try:
            return k.WaitForSingleObject(h, 0) == 0x102        # WAIT_TIMEOUT: still running
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # a zombie is not a server: its own parent has not asked for its end yet
    try:
        with open("/proc/%d/stat" % pid, encoding="ascii", errors="replace") as f:
            return f.read().rsplit(")", 1)[-1].split()[0] != "Z"
    except OSError:
        return True


def watch_parent(pid):
    """A server killed outright cannot say goodbye, and on Windows and macOS
    nothing else ends this child: look for it, and go when it is gone.  (On
    Linux the kernel does it as well, PR_SET_PDEATHSIG, set by the server.)"""
    if not pid:
        return

    def loop():
        while True:
            time.sleep(1.5)
            if not alive(pid):
                os._exit(3)
    threading.Thread(target=loop, daemon=True).start()


# ---------------------------------------------------------------------- audio
def load_pcm(np, path):
    """The PCM16LE mono 16 kHz file a YouTube capture was written to -> float32,
    the array faster-whisper takes as it is.  Converted in blocks: a
    three-hour capture is 170 million samples, and one int16 copy beside one
    float64 copy would be a gigabyte and a half for nothing."""
    try:
        n = os.path.getsize(path) // 2
        out = np.empty(n, dtype=np.float32)
        pos, block = 0, 1 << 20
        with open(path, "rb") as f:
            while pos < n:
                raw = f.read(min(block, n - pos) * 2)
                if not raw:
                    break
                got = np.frombuffer(raw[:len(raw) - len(raw) % 2], dtype="<i2")
                out[pos:pos + len(got)] = got / 32768.0
                pos += len(got)
    except OSError:
        raise Refused("audio-gone")
    return out[:pos]


def load_media(np, spec):
    """A film on this machine -> float32 mono 16 kHz, decoded by PyAV (which
    faster-whisper brings): no system ffmpeg, and the film is only ever read."""
    path = spec["source_path"]
    if spec["film"]:
        try:
            st = os.stat(path)
        except OSError:
            raise Refused("film-undecodable")
        if [st.st_size, st.st_mtime_ns, st.st_ino] != spec["film"]:
            raise Refused("film-changed")
    if not os.path.isfile(path):
        raise Refused("film-undecodable")
    try:
        from faster_whisper.audio import decode_audio
        audio = decode_audio(path, sampling_rate=SAMPLE_RATE)
    except Exception as e:                                   # noqa: BLE001
        log("the film could not be decoded", e)
        raise Refused("film-undecodable")
    if getattr(audio, "ndim", 1) != 1:
        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
    # a0.8.3: A SOUND THAT DID NOT DECODE WHOLE IS NOT LISTENED TO.  PyAV skips what it
    # cannot read and stops where the data stops, so a damaged or cut film decodes as a
    # shorter sound: Whisper would make a transcript of the wrong length on the wrong clock
    said = claimed_seconds(path)
    got = len(audio) / float(SAMPLE_RATE)
    if said and got < said - max(SHORT_SLACK, SHORT_SHARE * said):
        raise Refused("film-short", "The film's sound is %s long, but only %s of it could be read: "
                      "the file is damaged or cut short from there. Check that it plays to its end, "
                      "or transcribe a whole copy." % (clock(said), clock(got)))
    return audio


SHORT_SLACK = 5.0       # seconds a film's sound may fall short of what the file says, at least
SHORT_SHARE = 0.02      # and this share of it: a sound track a little shorter than its film


def clock(seconds):
    n = max(0, int(seconds))
    return "%d:%02d:%02d" % (n // 3600, n // 60 % 60, n % 60) if n >= 3600 \
        else "%d:%02d" % (n // 60, n % 60)


def claimed_seconds(path):
    """How long the film's file says its sound is (PyAV, which faster-whisper
    brings: the sound stream's own length, else the file's) -> seconds, or None
    where it does not say."""
    try:
        import av
    except ImportError:
        return None
    try:
        with av.open(path) as c:
            sound = next((s for s in c.streams if getattr(s, "type", "") == "audio"), None)
            if sound is None:
                return None
            if sound.duration and sound.time_base:
                return float(sound.duration * sound.time_base)
            if c.duration:
                return float(c.duration) / 1e6
    except Exception as e:                                   # noqa: BLE001 -- the decoder says the rest
        log("the film's length could not be read", e)
    return None


# ---------------------------------------------------------------- the failing
def is_memory(exc):
    """Did it fail for want of memory?  CTranslate2 says `CUDA failed with
    error out of memory` as a RuntimeError, and a CPU one is MemoryError."""
    said = str(exc).lower()
    return isinstance(exc, MemoryError) or "out of memory" in said \
        or "alloc_failed" in said or "bad_alloc" in said or "cannot allocate memory" in said


def gpu_refusal(exc):
    return Refused("gpu-memory" if is_memory(exc) else "gpu-error")


# ------------------------------------------------------------------ the model
def load_model(WhisperModel, spec, device):
    """The model on one device, with the precision Parseh chooses.  The CPU
    is int8 and nothing else.  The card is asked for int8_float16 first and
    float16 after it, because a card that cannot do the first says so with a
    ValueError at load and the second may still fit it; anything else that
    goes wrong is the card's, and is not tried again with another precision."""
    if device == "cpu":
        return WhisperModel(spec["model_path"], device="cpu", compute_type=CPU_COMPUTE,
                            cpu_threads=spec["cpu_threads"], local_files_only=True)
    last = None
    for compute in spec["gpu_compute"]:
        try:
            return WhisperModel(spec["model_path"], device="cuda", compute_type=compute,
                                local_files_only=True)
        except ValueError as e:
            last = e
            log("the graphics card does not do %s" % compute, e)
    raise last


def word_alternatives(word):
    """Capability hook for recognizers exposing genuine N-best candidates.

    Native beam candidates carry sequence log scores separately from nullable
    word probabilities. Other recognizers can supply their own word scores.
    """
    raw = getattr(word, "alternatives", None)
    if not isinstance(raw, list):
        return {"asr_alternatives": [], "alternatives_available": False}
    kept = []
    for item in raw:
        if not isinstance(item, dict) or not isinstance(item.get("text"), str):
            continue
        sc = item.get("score")
        sc = float(sc) if isinstance(sc, Real) and not isinstance(sc, bool) and math.isfinite(sc) and 0 <= sc <= 1 else None
        candidate = {"text": item["text"], "score": sc}
        seq = item.get("sequence_score")
        if item.get("score_kind") == "sequence_log_score" and isinstance(seq, Real) and not isinstance(seq, bool) and math.isfinite(seq):
            candidate.update(sequence_score=float(seq), score_kind="sequence_log_score")
        kept.append(candidate)
    return {"asr_alternatives": kept, "alternatives_available": True}


def listen(WhisperModel, spec, audio, device, fell_back, after_first=None):
    """One try on one device -> (segments, language, word warning).  The generator that
    transcribe() returns does the actual work as it is consumed, so this is
    where a GPU that loaded and cannot compute shows itself."""
    send({"t": "device", "device": device, "fell_back": fell_back})
    send({"t": "loading"})
    model = found = info = None
    try:
        try:
            model = load_model(WhisperModel, spec, device)
        except Exception as e:                               # noqa: BLE001
            log("the model did not load on the %s" % device, e)
            if device == "cuda":
                raise gpu_refusal(e)
            raise Refused("no-memory" if is_memory(e) else "model-load")
        seconds = len(audio) / float(SAMPLE_RATE)
        try:
            # This is the owner's chosen single pass unless an installed CTC
            # aligner will time the unchanged caption pass afterwards.
            word_warning = ""
            word_times = True  # retain Whisper evidence even when a CTC aligner follows
            profile = spec.get('decoding', catalogue().decoding(spec.get('model_id', catalogue().DEFAULT_MODEL)))
            decode = {'language':spec['lang'], 'task':'transcribe', 'beam_size':profile['beam_size'],
                      'temperature':profile['temperature'],
                      'condition_on_previous_text':profile['condition_on_previous_text'], 'vad_filter':True}
            try:
                found, info = model.transcribe(audio, **decode,
                                               **({"word_timestamps": True} if word_times else {}))
            except (TypeError, ValueError, AttributeError):
                if spec.get('model_id', catalogue().DEFAULT_MODEL) not in catalogue().STANDARD_MODELS:
                    raise Refused('word-timestamps')
                if not word_times:
                    raise
                found, info = model.transcribe(audio, **decode)
                word_times, word_warning = False, "Word timestamps were not available from this speech runtime."
            total = float(getattr(info, "duration", 0) or 0) or seconds
            out, last = [], 0.0
            watch = rules_loop().Watch(*spec["loop"])

            def take(found, shift, stop):
                """Consume one decode into `out` (times `shift` seconds on) -> the loop
                that `stop` found, at once, or None at its end."""
                nonlocal word_warning, last
                for s in found:
                    row = {"start": round(float(s.start) + shift, 3), "end": round(float(s.end) + shift, 3),
                           "text": str(s.text)}
                    if word_times:
                        words = []
                        for w in (getattr(s, "words", None) or []):
                            try:
                                text = str(getattr(w, "word", "")).strip()
                                start, end = float(getattr(w, "start")) + shift, float(getattr(w, "end")) + shift
                            except (TypeError, ValueError):
                                continue
                            score = getattr(w, "probability", None)
                            if isinstance(score, Real) and not isinstance(score, bool) and math.isfinite(score) and 0 <= score <= 1:
                                score = round(float(score), 6)
                            else:
                                score = None
                            if text and math.isfinite(start) and math.isfinite(end):
                                words.append({"start": round(max(0.0, start), 3),
                                              "end": round(max(start, end), 3), "text": text,
                                              "score": score, **word_alternatives(w)})
                        if words:
                            row["words"] = words
                        else:
                            if row['text'].strip() and spec.get('model_id', catalogue().DEFAULT_MODEL) not in catalogue().STANDARD_MODELS:
                                raise Refused('word-timestamps')
                            word_warning = "Word timestamps were not returned for this transcription."
                    out.append(row)
                    if watch.add(row["start"], row["end"], row["text"]):
                        loop = stop()
                        if loop:
                            close = getattr(found, "close", None)
                            if close:
                                close()
                            return loop
                    now = time.time()
                    if now - last >= TICK:
                        last = now
                        send({"t": "progress", "done": min(float(s.end) + shift, total), "total": total})
                return None

            # a0.8.3: A LOOP IS HEARD AGAIN BEFORE IT IS REFUSED.  The first time the
            # loop rule holds over the part heard so far, this decode stops; from the
            # loop's first segment on, the rest of the sound is decoded again with
            # RETRY's settings and joined after what came before.  If the rule then
            # holds over the whole recording, it is refused here, said as tried twice.
            loop = take(found, 0.0, lambda: watch.found(None))
            if loop:
                offset = loop["start"]
                del out[loop["row"]:]
                found = None
                log("the transcript loops from %.1f s: decoding the rest again" % offset)
                send({"t": "retry", "from": round(offset, 3), "total": total})
                watch = rules_loop().Watch(*spec["loop"])
                for row in out:
                    watch.add(row["start"], row["end"], row["text"])
                again = dict(decode, **RETRY, **({"word_timestamps": True} if word_times else {}))
                found, _info = model.transcribe(audio[int(offset * SAMPLE_RATE):], **again)
                _info = None
                loop = take(found, offset, lambda: watch.found(seconds))
                if loop:
                    raise Refused("transcript-loops", rules_loop().say(loop, again=True))
        except Refused:
            raise
        except Exception as e:                               # noqa: BLE001
            log("the transcription stopped on the %s" % device, e)
            if device == "cuda":
                raise gpu_refusal(e)
            raise Refused("no-memory" if is_memory(e) else "failed")
        send({"t": "progress", "done": total, "total": total})
        language = getattr(info, "language", None) or spec["lang"]
        if after_first is not None:
            after_first(model, out, language, word_warning)
        return out, language, word_warning
    finally:
        # the generator holds the model, and a failure's traceback holds the
        # generator: let all three go before anything else is loaded, so two
        # copies of a multi-gigabyte model are never alive together
        model = found = info = None
        gc.collect()


def second_pass(model, spec, audio, segments, language, warning, rules, word_ids=None):
    """The server checks dictionaries while this worker retains its one model.

    Only stable first-pass IDs cross stdin. All crop coordinates are from the
    original audio, never the browser/video-clock remapping. Killing this child
    interrupts native decoding as well as the dictionary handoff.
    Crop word times serve alignment only: they never replace segment/word times
    on the original transcript or its playback timing tape. Only alternatives
    and second-pass diagnostics are attached to the source ASR evidence.
    """
    seconds = len(audio)/float(SAMPLE_RATE)
    for segment in segments:
        if 'asr_words' not in segment:
            segment['asr_words'] = [dict(w) for w in segment.get('words', [])]
    if word_ids is None:
        send({'t': 'first-pass', 'segments': segments, 'duration': seconds,
              'language': language, 'word_warning': warning, 'word_source': 'whisper'})
        line = sys.stdin.readline(64 << 20)
    else:
        line = json.dumps({'word_ids': word_ids})
    try:
        request = json.loads(line)
        ids = request['word_ids']
        if not isinstance(ids, list) or len(ids) > 200000 or any(
                not isinstance(i, str) or not re.fullmatch(r's\d+w\d+', i) for i in ids):
            raise ValueError()
        if len(set(ids)) != len(ids):
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        ids = []
    flat, by_id = [], {}
    for si, segment in enumerate(segments):
        for wi, word in enumerate(segment.get('asr_words', [])):
            wid = word.get('word_id', 's%dw%d' % (si, wi))
            by_id[wid] = word
            flat.append(word)
    summary = {'done': 0, 'total': len(ids), 'failures': []}
    send({'t': 'second-pass', **summary})
    import numpy as np
    import bisect
    timed = sorted((w for w in flat if rules.number(w.get('start')) is not None and
                    rules.number(w.get('end')) is not None), key=lambda w: w['start'])
    starts = [w['start'] for w in timed]
    longest = max((max(0, w['end']-w['start']) for w in timed), default=0)
    for wid in ids:
        target = by_id.get(wid)
        reason, bounds, best = None, None, None
        try:
            if target is None:
                raise ValueError('missing-timestamps')
            target['asr_alternatives'] = rules.merge(target, [])
            left, right = rules.crop_bounds([], target, seconds)
            margin = rules.PAUSE_RADIUS+.2
            nearby = timed[bisect.bisect_left(starts, left-longest-margin):bisect.bisect_right(starts, right+margin)]
            left, right = rules.crop_bounds(nearby, target, seconds)
            # Inspect only the small regions around the proposed crop edges.
            # Silence of at least 160 ms supplies additional nearby pause points.
            pauses = []
            frame = SAMPLE_RATE//50
            for edge in (left, right):
                lo = max(0, int((edge-rules.PAUSE_RADIUS)*SAMPLE_RATE))
                hi = min(len(audio), int((edge+rules.PAUSE_RADIUS)*SAMPLE_RATE))
                block = audio[lo:hi]
                n = len(block)//frame
                if n:
                    rms = np.sqrt(np.mean(block[:n*frame].reshape(n, frame)**2, axis=1))
                    quiet = rms <= max(.003, float(rms.max())*.04)
                    run_start = None
                    for i in range(n+1):
                        if i < n and quiet[i]:
                            if run_start is None:
                                run_start = i
                        elif run_start is not None:
                            if i-run_start >= 8:
                                pauses.append((lo+(run_start+i)*frame/2)/SAMPLE_RATE)
                            run_start = None
            left, right = rules.crop_bounds(nearby, target, seconds, pauses)
            bounds = {'crop_start': round(left, 3), 'crop_end': round(right, 3)}
            # Round outward: the whole suspect and boundary words remain inside.
            lo, hi = int(math.floor(left*SAMPLE_RATE)), int(math.ceil(right*SAMPLE_RATE))
            left, right = lo/SAMPLE_RATE, min(hi, len(audio))/SAMPLE_RATE
            decoded, info = model.transcribe(
                audio[lo:hi], language=spec['lang'], temperature=0, beam_size=10,
                word_timestamps=True, condition_on_previous_text=False,
                initial_prompt=None, prefix=None, vad_filter=False, task='transcribe')
            words = []
            for segment in decoded:
                for w in getattr(segment, 'words', None) or []:
                    raw_text = str(getattr(w, 'word', ''))
                    text = raw_text.strip()
                    a, b = rules.number(getattr(w, 'start', None)), rules.number(getattr(w, 'end', None))
                    score = rules.number(getattr(w, 'probability', None))
                    score = score if score is not None and 0 <= score <= 1 else None
                    if text and a is not None and b is not None:
                        words.append({'text': text, 'start': a, 'end': b, 'score': score,
                                      'space_before': bool(raw_text[:1].isspace()),
                                      **word_alternatives(w)})
            context = [w for w in nearby if left <= w['start'] <= w['end'] <= right]
            index = next((i for i, w in enumerate(context) if w is target), None)
            if index is None:
                raise ValueError('missing-timestamps')
            additions = rules.attributable(context, index, words, left, right)
            best = next((a['text'] for a in additions if any(o.get('hypothesis') == 'original'
                        for o in a.get('origins', []))), None)
            target['asr_alternatives'] = rules.merge(target, additions)
            target['alternatives_available'] = True
        except ValueError as e:
            reason = str(e) if str(e) in rules.REASONS else 'transcription-failed'
        except Exception:  # A bad crop must not invalidate the first transcription.
            reason = 'transcription-failed'
        if reason:
            summary['failures'].append({'word_id': wid, 'reason': reason})
        record = {'state': 'failed' if reason else 'complete', **(bounds or {})}
        if best is not None and not reason:
            record['best_candidate'] = best
        if reason:
            record['reason'] = reason
        if target is not None:
            target['second_pass'] = record
        summary['done'] += 1
        send({'t': 'second-pass', 'done': summary['done'], 'total': summary['total'],
              'word_id': wid, **record, **({'word_evidence': target} if target is not None else {})})
        decoded = info = words = None  # release lazy generators before the next crop
    return summary


def run(spec):
    try:
        import numpy as np
        from faster_whisper import WhisperModel
    except (ImportError, OSError) as e:
        # (OSError too: on Windows a library that cannot be loaded -- a DLL the
        # program needs and the computer lacks -- is the loader's own error, not
        # an ImportError; the person is told the same, the log has the words)
        log("the speech runtime could not be imported", e)
        raise Refused("broken")

    # PYTHONSAFEPATH deliberately keeps lib/ off this child's import path.
    # Load only this trusted stdlib capability, without exposing lib's NumPy
    # or other server modules ahead of the isolated speech runtime.
    import importlib.util
    capability = importlib.util.spec_from_file_location(
        "parseh_asralternatives", os.path.join(os.path.dirname(os.path.abspath(__file__)), "asralternatives.py"))
    module = importlib.util.module_from_spec(capability)
    capability.loader.exec_module(module)
    WhisperModel = module.capable_model(WhisperModel, 10)
    capability = importlib.util.spec_from_file_location(
        'parseh_whispersecond', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'whispersecond.py'))
    rules = importlib.util.module_from_spec(capability)
    capability.loader.exec_module(rules)

    audio = load_pcm(np, spec["source_path"]) if spec["audio_kind"] == "pcm16" \
        else load_media(np, spec)
    if len(audio) < 1:
        raise Refused("no-sound")
    seconds = len(audio) / float(SAMPLE_RATE)
    if spec.get('recheck') is not None:
        device = 'cpu' if spec['mode'] == 'cpu' else spec['device']
        send({'t': 'device', 'device': device, 'fell_back': False})
        send({'t': 'loading'})
        model = None
        try:
            try:
                model = load_model(WhisperModel, spec, device)
            except Exception as e:
                if device != 'cuda' or spec['mode'] != 'auto':
                    raise Refused('no-memory' if is_memory(e) else 'model-load')
                gc.collect()
                model = load_model(WhisperModel, spec, 'cpu')
                send({'t': 'device', 'device': 'cpu', 'fell_back': True})
            segments = spec['recheck']['segments']
            summary = second_pass(model, spec, audio, segments, spec['lang'], '', rules,
                                  spec['recheck']['word_ids'])
            send({'t': 'done', 'second_pass': summary})
            return
        finally:
            model = None
            gc.collect()
    send({"t": "progress", "done": 0.0, "total": seconds})
    mode = spec["mode"]
    # `cpu` never reaches for the card, whatever else the spec says
    first = "cuda" if mode == "cuda" or (mode == "auto" and spec["device"] == "cuda") else "cpu"
    fell = None
    summary = None
    def after_first(model, segments, language, warning):
        nonlocal summary
        summary = second_pass(model, spec, audio, segments, language, warning, rules)
    callback = after_first if spec.get('second_pass') else None
    try:
        segments, language, word_warning = listen(WhisperModel, spec, audio, first, False, callback)
    except Refused as e:
        # ONE fall back, and only for `auto` on a card: an explicit choice of
        # the card is answered with the card's own error and not hidden; a
        # transcript that loops is the sound's, and the CPU would hear it the same
        if first != "cuda" or mode != "auto" or e.code == "transcript-loops":
            raise
        fell = e.code
    if fell:
        # OUTSIDE the except block, so the failed try's frames are let go
        # before the second one loads a model of its own
        log("falling back to the CPU once (%s)" % fell)
        gc.collect()
        segments, language, word_warning = listen(WhisperModel, spec, audio, "cpu", True, callback)
    word_source = "whisper"
    # Keep acoustic evidence separate: a CTC alignment score is not Whisper confidence.
    for segment in segments:
        if 'asr_words' not in segment:
            segment["asr_words"] = [dict(w) for w in segment.get("words", [])]
    if spec.get("aligner_path"):
        try:
            import ctcalign
            send({"t": "aligning", "done": 0, "total": len(segments)})
            segments, made, missed = ctcalign.align_segments(
                audio, segments, spec["aligner_path"],
                progress=lambda done, total: send({"t": "aligning", "done": done, "total": total}))
            if made:
                word_source = "aligner"
                if missed:
                    word_warning = "%d caption%s could not be aligned; their starts remain caption guesses." % (
                        missed, "" if missed == 1 else "s")
            else:
                word_warning = "Exact word times could not be made; the transcript was kept."
        except Exception as e:                               # noqa: BLE001 - optional enhancement
            log("the optional aligner stopped", e)
            word_warning = "Exact word times could not be made; the transcript was kept."
    send({"t": "done", "segments": segments, "duration": round(seconds, 3),
          "language": language, "word_warning": word_warning, "word_source": word_source,
          **({'second_pass': summary} if summary is not None else {})})


def main(argv):
    if len(argv) != 2:
        send({"t": "error", "code": "bad-spec", "say": SAYS["bad-spec"]})
        return 2
    try:
        spec = read_spec(argv[1])
        watch_parent(spec["parent"])
        run(spec)
    except Refused as e:
        send({"t": "error", "code": e.code, "say": e.say})
        return 2
    except BaseException as e:                               # noqa: BLE001
        if isinstance(e, (KeyboardInterrupt, SystemExit)):
            raise
        log("it stopped unexpectedly", e)
        send({"t": "error", "code": "no-memory" if is_memory(e) else "failed",
              "say": SAYS["no-memory" if is_memory(e) else "failed"]})
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
