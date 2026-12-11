# SPDX-License-Identifier: GPL-3.0-or-later
"""A stand-in for PyAV's `av.open`, the one part lib/sttworker.py reads itself.

The worker asks the film's file how long its sound says it is
(sttworker.claimed_seconds) and compares it with what decoded.  The stand-in
faster-whisper decodes a 16-bit WAV under any name; this says what that WAV's
HEADER claims -- so a WAV cut short after it was written (the header says a
minute, the data stops at ten seconds) is a film that did not arrive whole,
exactly as a cut MP4 whose index still names the whole film.
"""
from fractions import Fraction
import wave


class _Stream:
    type = "audio"

    def __init__(self, frames, rate):
        self.duration, self.time_base = frames, Fraction(1, rate)


class _Container:
    duration = None

    def __init__(self, path):
        with wave.open(str(path), "rb") as w:
            self.streams = [_Stream(w.getnframes(), w.getframerate())]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def open(path, *args, **kwargs):          # noqa: A001 -- PyAV's own name
    try:
        return _Container(path)
    except (wave.Error, EOFError) as e:
        raise ValueError("Invalid data found when processing input: %s" % e)
