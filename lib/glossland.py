#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""WHERE PARSEH'S OWN GLOSSES LAND: through lib/glossregion.py's rules, exactly as an LLM's answer does
(docs/glossing.md "Landing"; the brief's 2.1: same pipeline, same fields, not marked differently).

    units = glossland.region("book", book_dir, first, last, mode="fill")      # what the chooser receives
    report = glossland.land("book", book_dir, first, last, glossed, mode="fill", confirm=False)
    text = glossland.answer("video", glossed)                                  # the answer document itself

`region` reads the region as glossregion reads it for a prompt (whole sentences in a book, captions in a video, the
folded paragraphs left out, plain captions left out) and gives each unit to the chooser as

    {"key": <glossregion's key>, "address": {"at": "ch1:1.2"} | {"i": 7, "start": 12.5},
     "sentence": "<the chunks' fa joined by the language's word separator>",
     "chunks": [{"j", "fa", "words", "span": [start, end] in `sentence`, "todo": True | [field, ...] | None,
                 "vals": {"kana", "tr", "voc", "en"}}]}

`todo` is glossregion's own answer (_todo): True gloss it, a list of the blank fields to fill (per field), None leave
it (written, plain, blank).  `land` takes back the same units, each chunk {"fa", and any of "kana", "tr", "voc",
"en"} -- every chunk of the sentence, in order, so the division is the page's -- and calls book_apply or video_apply
with the same mode: what is written, kept, dropped and confirmed is decided there and only there.

This reads glossregion's private _book_units, _video_units and _todo and changes nothing in it; the lane that builds
the pages (I) may make them public.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
YT_LIB = os.path.join(os.path.dirname(HERE), "youtube", "lib")
for _p in (HERE, YT_LIB):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import glossregion as GR                                        # noqa: E402

SURFACES = ("book", "video")
MODES = ("fill", "perfield", "regloss")
# What an answer of Parseh's carries for a chunk: its text, to be matched, and the four fields glossregion writes.
CARRIES = ("fa",) + GR.GLOSS


def _flags(mode):
    if mode not in MODES:
        raise GR.Refused("no mode %r (the modes: %s)" % (mode, ", ".join(MODES)))
    return {"regloss": mode == "regloss", "perfield": mode == "perfield"}


def _units(surface, where, first, last):
    if surface == "book":
        ctx, units, _folded, _known = GR._book_units(where, first, last)
    elif surface == "video":
        ctx, units, _segs = GR._video_units(where, first, last)
        units = [u for u in units if not u["plain"]]
    else:
        raise GR.Refused("no surface %r (the surfaces: %s)" % (surface, ", ".join(SURFACES)))
    return ctx, units


def region(surface, where, first, last, mode="fill"):
    """The region as the chooser receives it: see the top of this file."""
    _flags(mode)
    ctx, units = _units(surface, where, first, last)
    L = ctx["L"]
    out = []
    for u in units:
        sep, at, chunks = L.word_sep, 0, []
        for ch in u["chunks"]:
            if chunks:
                at += len(sep)
            chunks.append({"j": ch["j"], "fa": ch["fa"], "words": ch["words"],
                           "span": [at, at + len(ch["fa"])], "todo": GR._todo(ch, L, mode),
                           "vals": dict(ch["vals"])})
            at += len(ch["fa"])
        address = {"at": u["at"]} if surface == "book" else {"i": u["i"], "start": u["start"]}
        out.append({"key": u["key"], "address": address,
                    "sentence": sep.join(ch["fa"] for ch in u["chunks"]), "chunks": chunks})
    return out


def answer(surface, glossed):
    """The answer document, in the very form an LLM's answer takes (glossregion json_blocks reads it).  A chunk that
    carries anything but its fa and the four fields is refused here: Parseh's answer never even tries the others."""
    for u in glossed:
        for c in u.get("chunks") or ():
            extra = sorted(set(c) - set(CARRIES))
            if extra:
                raise ValueError("a chunk of Parseh's answer carries only %s, not %s"
                                 % (", ".join(CARRIES), ", ".join(extra)))
    key = "sentences" if surface == "book" else "captions"
    return "```json\n" + json.dumps({key: list(glossed)}, ensure_ascii=False) + "\n```"


def land(surface, where, first, last, glossed, mode="fill", confirm=False, marks=None):
    """Write Parseh's glosses for a region -> glossregion's report (book_apply, video_apply)."""
    flags = _flags(mode)
    text = answer(surface, glossed)
    if surface == "book":
        return GR.book_apply(where, first, last, text, confirm=confirm, marks=marks, **flags)
    if surface == "video":
        return GR.video_apply(where, first, last, text, confirm=confirm, marks=marks, **flags)
    raise GR.Refused("no surface %r (the surfaces: %s)" % (surface, ", ".join(SURFACES)))
