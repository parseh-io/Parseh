# SPDX-License-Identifier: GPL-3.0-or-later
"""A transcript that is one line said over and over: the rule, and its watch.

    looping(segments, total)      # -> where it loops, or None (the whole result)
    Watch().add(start, end, text) # the same rule, kept as Whisper speaks
    say(found, again=False)       # the sentence the person reads

THE RULE (a0.8.3, docs/sync.md "Jobs"): RUN or more segments in a row with the
same words (case, spaces and punctuation aside) make a run; when the runs
together cover SHARE or more of the recording, the result is not a transcript
of the sound -- Whisper given a sound that stops, noise or silence, or caught in
its own repetition, says one line again and again -- and it is never offered.

STANDARD LIBRARY ONLY: lib/sttjobs.py imports it, and lib/sttworker.py loads it
by its path (that child keeps lib/ off its import path, beside the speech
runtime's own numpy), so the worker that retries a loop and the asker that
refuses one apply the very same rule.
"""
import math
import re

RUN = 5            # the same line this many times in a row is a run
SHARE = 0.5        # and runs over this share of the recording are no transcript


def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None
    return float(min(1e9, max(0.0, v)))


def key(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


class Watch:
    """The rule, one segment at a time (O(1) a segment).

    found(total) is looping()'s answer for what was added so far: with `total`
    None the stretch is what has been heard (the last end), which is the earliest
    point at which the rule holds over the part transcribed; with the recording's
    length it is the rule over the whole, which no later segment can undo."""

    def __init__(self, run=RUN, share=SHARE):
        self.run, self.share = run, share
        self.rows = 0                     # segments added (the index of the next)
        self.runs = []                    # closed runs: [start, end, text, n, row]
        self.closed = 0.0                 # the seconds the closed runs cover
        self.cur = None                   # [key, start, end, text, n, row]
        self.last = 0.0                   # the latest end heard

    def add(self, start, end, text):
        """One segment -> True when it lengthened a run of RUN or more (only
        then can the rule newly hold)."""
        a, b = _num(start), _num(end)
        if a is None or not isinstance(text, str):
            return False
        b = a if b is None else b
        row, self.rows = self.rows, self.rows + 1
        self.last = max(self.last, b)
        k = key(text)
        if k and self.cur is not None and self.cur[0] == k:
            self.cur[2], self.cur[4] = b, self.cur[4] + 1
        else:
            self._close()
            self.cur = [k, a, b, text.strip(), 1, row] if k else None
        return self.cur is not None and self.cur[4] >= self.run

    def _close(self):
        c, self.cur = self.cur, None
        if c is not None and c[4] >= self.run:
            self.runs.append(c[1:])
            self.closed += max(0.0, c[2] - c[1])

    def found(self, total=None):
        runs = list(self.runs)
        covered = self.closed
        if self.cur is not None and self.cur[4] >= self.run:
            runs.append(self.cur[1:])
            covered += max(0.0, self.cur[2] - self.cur[1])
        length = max(_num(total) or 0.0, self.last)
        if length <= 0 or not runs or covered < self.share * length:
            return None
        longest = max(runs, key=lambda r: r[3])
        return {"start": runs[0][0], "end": runs[-1][1], "text": longest[2], "times": sum(r[3] for r in runs),
                "covered": covered, "length": length, "row": runs[0][4]}


def looping(segments, total=None, run=RUN, share=SHARE):
    """The rule over a whole result.  `segments`: dicts with start, end, text;
    `total`: the recording's seconds (else the last end)."""
    w = Watch(run, share)
    for s in segments or []:
        if isinstance(s, dict):
            w.add(s.get("start"), s.get("end"), s.get("text"))
    return w.found(total) if w.rows else None


def clock(seconds):
    n = max(0, int(seconds))
    return "%d:%02d:%02d" % (n // 3600, n // 60 % 60, n % 60) if n >= 3600 \
        else "%d:%02d" % (n // 60, n % 60)


def say(found, again=False):
    """The person's sentence.  `again`: the worker heard that part a second time,
    with other settings, and it looped still (kept within the 300 characters a
    partner's sentence may travel in, lib/syncjobs.py)."""
    most = 60 if again else 80
    line = found["text"] if len(found["text"]) <= most else found["text"][:most - 3].rstrip() + "…"
    if again:
        return ("From %s to %s the transcript is the same line again and again (\u201c%s\u201d, %d times), "
                "even when heard a second time with other settings, so it was not kept. Check that the "
                "video plays to its end with its sound, or try another model."
                % (clock(found["start"]), clock(found["end"]), line, found["times"]))
    return ("From %s to %s the transcript is the same line again and again (\u201c%s\u201d, %d times): "
            "that is not a transcript of the sound, so it was not kept. Check that the video plays to its "
            "end with its sound, then transcribe it again, if need be with another model."
            % (clock(found["start"]), clock(found["end"]), line, found["times"]))
