# SPDX-License-Identifier: GPL-3.0-or-later
"""A piece divided, joined and undone.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import glob
import io
import json
import os
import re
import shutil
import sys
import tempfile

import whole as W
from fn import test
from whole import bad, check, FIX, fixture_books, skip, YT_LIB


def test_divide():
    """lib/chunkdiv.py and the two writers: where a chunk ends, moved.

    The strongest thing that can be said about surgery on a file is that it
    can be undone, so most of this is a round trip: join the first two chunks
    of every fixture edition and every fixture video, cut the result back at
    the seam they were joined on, and require the file to be the file it was
    BYTE FOR BYTE -- the .tex with its indentation and its line endings, the
    .json with its own indent and its own key order.  A merge that dropped a
    field, a split that reflowed a line or a writer that normalised something
    on the way past would all show up as a difference here and nowhere else.

    Then the refusals, which are the other half of the feature: a chunk is
    divided at the places its language divides and nowhere else, and both
    writers say so in words rather than writing a file the checkers will
    reject afterwards.  What neither refuses is the gloss a cut leaves: a
    half left with no meaning is written, half glossed, for the chunk sheet
    to finish, and a chunk nobody has glossed yet divides in any book and any
    video into two blank halves -- in a language divided into words, each
    proposed the reading of its own words.
    """
    import chunkdiv
    import languages
    import texwrite as X
    if YT_LIB not in sys.path:
        sys.path.insert(0, YT_LIB)
    import annwrite as A
    F = ("col", "fa", "kana", "tr", "voc", "en")

    # --- the rule itself, in every language the registry has
    for code in languages.CODES:
        L = languages.get(code)
        if L.spaced:
            got = [(c["a"], c["b"]) for c in chunkdiv.cuts("one two three", L)]
            check(got == [("one", "two three"), ("one two", "three")],
                  "%s: a chunk divides at each of its spaces and nowhere else"
                  % L.name, repr(got))
            check(chunkdiv.cuts("single", L) == [],
                  "%s: a chunk of one word does not divide" % L.name)
        else:
            check(len(chunkdiv.cuts("abcd", L)) == 3,
                  "%s: no word separator, so it divides between any two "
                  "characters" % L.name)
    # every cut puts the text back together under the checkers' own comparison
    for code in languages.CODES:
        L = languages.get(code)
        text = "الْكِتَابُ جَدِيدٌ" if code == "ar" else "کتاب تازه است" if code == "fa" \
            else "今日は天気が" if code == "ja" else "one two three"
        apart = [c["at"] for c in chunkdiv.cuts(text, L)
               if _norm_join(L, [c["a"], c["b"]]) != _norm_join(L, [text])]
        check(not apart, "%s: every place it divides joins back to the text"
              % L.name, repr(apart))

    # the pieces a page draws put the text back together, and no offset
    # arithmetic is asked of it (Python counts code points, JavaScript
    # counts UTF-16 units, and one astral character parts the two)
    for code in languages.CODES:
        L = languages.get(code)
        for text in ("one two three", "a\U0001F600b c", "x"):
            ps = chunkdiv.pieces(text, L)
            back = "".join(p_["text"] + p_["sep"] for p_ in ps)
            check(back == text, "%s: the pieces of %r are that text again"
                  % (L.name, text), repr(ps))
            check(len(ps) == len(chunkdiv.cuts(text, L)) + 1,
                  "%s: one gap between the pieces for each place it divides"
                  % L.name)
        # a gap that is not the separator is not a place: rejoining puts an
        # ordinary space there and the character is gone from the file
        if L.spaced:
            check(chunkdiv.cuts("a\tb", L) == [],
                  "%s: a tab is not a place to divide" % L.name)
            check(chunkdiv.cuts("a\u00a0b", L) == [],
                  "%s: a non-breaking space is not a place to divide" % L.name)

    # --- a book: joined, then cut back, byte for byte
    for b in fixture_books():
        src = b.dir
        with tempfile.TemporaryDirectory() as td:
            d = os.path.join(td, b.slug)
            shutil.copytree(src, d, ignore=shutil.ignore_patterns(
                "reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
            p = os.path.join(d, os.path.basename(b.main).replace("main.tex", "ch1.tex"))
            p = p if os.path.isfile(p) else os.path.join(d, "ch1.tex")
            before = io.open(p, encoding="utf-8", newline="").read()
            was = X.read_chunks(p)
            tag = "%s [%s]" % (b.slug, b.lang.code)
            if len(was) < 2:
                skip("%s: fewer than two chunks, nothing to join" % tag)
                continue
            try:
                r = X.merge_chunks(p, 0)
                check(r["chunks"] == len(was) - 1,
                      "%s: joining two chunks leaves %d" % (tag, len(was) - 1))
                check(r["fidelity"].startswith("ok") or "not checked" in r["fidelity"],
                      "%s: the paragraph still reproduces its source" % tag,
                      r["fidelity"])
                merged = X.read_chunks(p)[0]
                at = [c["at"] for c in chunkdiv.cuts(merged["fa"], b.lang)
                      if c["a"] == was[0]["fa"]]
                check(bool(at), "%s: the seam they were joined on is a place "
                                "the joined chunk divides" % tag)
                if at:
                    X.split_chunk(p, 0, {f: was[0].get(f, "") for f in F},
                                  {f: was[1].get(f, "") for f in F})
                    now = io.open(p, encoding="utf-8", newline="").read()
                    check(now == before, "%s: joined and cut back, the chapter "
                                         "is the chapter byte for byte" % tag,
                          _first_diff(now, before))
            except X.Refused as e:
                bad("%s: the first two chunks divide" % tag, str(e)[:300])

    # --- a video: the same round trip
    for fx in sorted(glob.glob(os.path.join(FIX, "videos", "*", "*", "video.json"))):
        src = os.path.dirname(fx)
        vid = os.path.basename(src)
        with tempfile.TemporaryDirectory() as td:
            d = os.path.join(td, vid)
            shutil.copytree(src, d)
            ap = os.path.join(d, "annotations.json")
            before = io.open(ap, encoding="utf-8").read()
            ann = json.load(io.open(ap, encoding="utf-8"))
            L = languages.get_or_default(
                json.load(io.open(fx, encoding="utf-8")).get("language"))
            si = next((i for i, sg in enumerate(ann["segments"])
                       if len(sg.get("chunks") or []) >= 2), None)
            if si is None:
                skip("%s: no caption with two chunks to join" % vid)
                continue
            was = [dict(c) for c in ann["segments"][si]["chunks"]]
            try:
                r = A.merge_chunks(d, si, 0)
                check(r["count"] == len(was) - 1,
                      "%s: joining two chunks leaves %d" % (vid, len(was) - 1))
                merged = r["chunks"][0]
                at = [c["at"] for c in chunkdiv.cuts(merged["fa"], L)
                      if c["a"] == was[0]["fa"]]
                check(bool(at), "%s: the seam is a place the joined chunk "
                                "divides" % vid)
                if at:
                    A.split_chunk(d, si, 0, was[0], was[1])
                    now = io.open(ap, encoding="utf-8").read()
                    check(now == before, "%s: joined and cut back, "
                          "annotations.json is itself byte for byte" % vid,
                          _first_diff(now, before))
            except ValueError as e:
                bad("%s: the first two chunks of a caption divide" % vid,
                    str(e)[:300])

    # the last chunk of a file has nothing after it: a preview says so and
    # does not fall over, which is what the sheet's two buttons both begin with
    for b in fixture_books():
        with tempfile.TemporaryDirectory() as td:
            d = os.path.join(td, b.slug)
            shutil.copytree(b.dir, d, ignore=shutil.ignore_patterns(
                "reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
            p = os.path.join(d, "ch1.tex")
            n = len(X.read_chunks(p))
            try:
                r = X.divide_preview(p, n - 1)
                check(r["merge"] is None and bool(r["merge_error"]),
                      "%s: the last chunk previews, with a reason it cannot be "
                      "joined" % b.slug, json.dumps(r.get("merge_error")))
            except Exception as e:
                bad("%s: the last chunk previews" % b.slug, repr(e))

    # a chapter written on Windows keeps its line endings through a division,
    # and both operations round-trip on it too
    bkc = next((b for b in fixture_books() if b.lang.code == "fa"), None)
    if bkc is not None:
        with tempfile.TemporaryDirectory() as td:
            d = os.path.join(td, bkc.slug)
            shutil.copytree(bkc.dir, d, ignore=shutil.ignore_patterns(
                "reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
            p = os.path.join(d, "ch1.tex")
            t = io.open(p, encoding="utf-8", newline="").read()
            io.open(p, "w", encoding="utf-8", newline="").write(t.replace("\n", "\r\n"))
            before = io.open(p, encoding="utf-8", newline="").read()
            cs = X.read_chunks(p)
            was = {f: cs[0].get(f, "") for f in F}
            cut = chunkdiv.cuts(was["fa"], bkc.lang)[0]
            X.split_chunk(p, 0, dict(was, fa=cut["a"]), dict(was, fa=cut["b"]))
            mid = io.open(p, encoding="utf-8", newline="").read()
            check("\n" not in mid.replace("\r\n", ""),
                  "a CRLF chapter keeps its line endings through a cut")
            X.merge_chunks(p, 0, was)
            check(io.open(p, encoding="utf-8", newline="").read() == before,
                  "cut then joined back, the CRLF chapter is itself byte for byte")

    # --- what both refuse
    fa = languages.get("fa")
    bk = next((b for b in fixture_books() if b.lang.code == "fa"), None)
    if bk is None:
        skip("no Persian fixture edition: the book refusals are not tried")
    else:
        with tempfile.TemporaryDirectory() as td:
            d = os.path.join(td, bk.slug)
            shutil.copytree(bk.dir, d, ignore=shutil.ignore_patterns(
                "reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
            p = os.path.join(d, "ch1.tex")
            cs = X.read_chunks(p)
            half = lambda i, **kw: dict({f: cs[i].get(f, "") for f in F}, **kw)
            seam = next((i for i in range(len(cs) - 1)
                         if cs[i]["label"] != cs[i + 1]["label"]), None)
            tries = [
                ("a cut through the middle of a word",
                 lambda: X.split_chunk(p, 0, half(0, fa=cs[0]["fa"][:4]),
                                       half(1, fa=cs[0]["fa"][4:]))),
                ("joining past the last chunk",
                 lambda: X.merge_chunks(p, len(cs) - 1)),
            ]
            if seam is not None:
                tries.append(("joining across a subparagraph",
                              lambda: X.merge_chunks(p, seam)))
            for name, fn in tries:
                try:
                    fn()
                    bad("texwrite refuses %s" % name, "it was written")
                except X.Refused as e:
                    check(bool(str(e).strip()),
                          "texwrite refuses %s, and says why" % name)
            # a comment between two chunks is something, and is not swallowed
            txt = io.open(p, encoding="utf-8", newline="").read()
            end = X.read_chunks(p)[0]["span"][1]
            io.open(p, "w", encoding="utf-8", newline="").write(
                txt[:end] + "\n% @par 1.1 0.0 1.0" + txt[end:])
            try:
                X.merge_chunks(p, 0)
                bad("texwrite refuses a join over a comment", "it was written")
            except X.Refused as e:
                check("per cent" in str(e) or "between them" in str(e),
                      "texwrite refuses a join that would swallow a comment",
                      str(e)[:200])

    # a join moves the boundary and changes no letter, as a cut does not --
    # without this the promise holds only where the fidelity check can judge
    if bk is not None:
        with tempfile.TemporaryDirectory() as td:
            d = os.path.join(td, bk.slug)
            shutil.copytree(bk.dir, d, ignore=shutil.ignore_patterns(
                "reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
            p = os.path.join(d, "ch1.tex")
            cs = X.read_chunks(p)
            try:
                X.merge_chunks(p, 0, dict({f: cs[0].get(f, "") for f in F},
                                          fa="SOMETHING ELSE ENTIRELY"))
                bad("texwrite refuses a join that rewrites the text",
                    "it was written")
            except X.Refused as e:
                check("changes no letter" in str(e),
                      "texwrite refuses a join that rewrites the text",
                      str(e)[:200])

    # ...and what it does NOT refuse: the gloss a cut leaves on either side.
    # A cut moves a boundary and the gloss comes along as it was, so a half
    # left with no meaning is written, half glossed -- check_batch lists it
    # and the chunk sheet is where it is finished, not the cut
    if bk is not None:
        with tempfile.TemporaryDirectory() as td:
            d = os.path.join(td, bk.slug)
            shutil.copytree(bk.dir, d, ignore=shutil.ignore_patterns(
                "reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
            p = os.path.join(d, "ch1.tex")
            cs = X.read_chunks(p)
            at = chunkdiv.cuts(cs[0]["fa"], fa)[0]
            whole = {f: cs[0].get(f, "") for f in F}
            try:
                X.split_chunk(p, 0, dict(whole, fa=at["a"]),
                              dict(whole, fa=at["b"], en=""))
                got = X.read_chunks(p)[:2]
                check([(g["fa"], bool(g["en"]), g["tr"]) for g in got]
                      == [(at["a"], True, whole["tr"]), (at["b"], False, whole["tr"])],
                      "texwrite writes a half left with no meaning: the gloss a cut "
                      "leaves is not the cut's to refuse",
                      repr([(g["fa"], g["en"]) for g in got]))
            except X.Refused as e:
                bad("texwrite writes a half left with no meaning", str(e)[:300])

    vfx = sorted(glob.glob(os.path.join(FIX, "videos", "*", "*", "video.json")))
    if not vfx:
        skip("no fixture video: the player's refusals are not tried")
    else:
        src = os.path.dirname(vfx[0])
        with tempfile.TemporaryDirectory() as td:
            d = os.path.join(td, os.path.basename(src))
            shutil.copytree(src, d)
            ann = json.load(io.open(os.path.join(d, "annotations.json"), encoding="utf-8"))
            plain = next((i for i, sg in enumerate(ann["segments"])
                          if sg.get("plain")), None)
            si = next(i for i, sg in enumerate(ann["segments"])
                      if len(sg.get("chunks") or []) >= 1)
            n = len(ann["segments"][si]["chunks"])
            tries = [("joining the last chunk of a caption",
                      lambda: A.merge_chunks(d, si, n - 1)),
                     ("a chunk that is not there",
                      lambda: A.split_chunk(d, si, 99, {}, {}))]
            if plain is not None:
                tries.append(("dividing a plain caption",
                              lambda: A.merge_chunks(d, plain, 0)))
            for name, fn in tries:
                try:
                    fn()
                    bad("annwrite refuses %s" % name, "it was written")
                except ValueError as e:
                    check(bool(str(e).strip()),
                          "annwrite refuses %s, and says why" % name)
            # what a page may set is EDITABLE and nothing else: `plain`
            # decides whether a chunk is asked for a gloss at all, and is the
            # author's; the note is the person's to edit, and a divide that
            # sends none carries it across (annwrite._CARRIED)
            pv = next((A.divide_preview(d, i, k)
                       for i, sg in enumerate(ann["segments"])
                       for k in range(len(sg.get("chunks") or []))
                       if not sg.get("plain")
                       and A.divide_preview(d, i, k)["cuts"]), None)
            if pv is None:
                skip("no divisible chunk in this video: what a page may set "
                     "is not tried")
            else:
                cut = pv["cuts"][0]
                half = lambda side: {k: cut[side].get(k, "")
                                     for k in ("fa", "tr", "voc", "en")}
                for key, val in (("plain", True), ("zz", "x")):
                    try:
                        A.split_chunk(d, pv["segment"], pv["index"],
                                      dict(half("first"), **{key: val}),
                                      half("second"))
                        bad("annwrite refuses a page setting %r" % key,
                            "it was written")
                    except ValueError as e:
                        check("cannot set" in str(e)
                              and ("gloss at all" in str(e)) == (key == "plain"),
                              "annwrite refuses a page setting %r%s" % (key,
                              ", and says why" if key == "plain" else ""),
                              str(e)[:160])
                # and a field that is not text is a sentence, not a traceback
                broke = json.load(io.open(os.path.join(d, "annotations.json"),
                                          encoding="utf-8"))
                broke["segments"][pv["segment"]]["chunks"][pv["index"]]["tr"] = 7
                json.dump(broke, io.open(os.path.join(d, "annotations.json"),
                                         "w", encoding="utf-8"),
                          ensure_ascii=False, indent=1)
                try:
                    A.divide_preview(d, pv["segment"], pv["index"])
                    bad("annwrite refuses a chunk whose field is not text",
                        "it was accepted")
                except ValueError as e:
                    check("is int" in str(e),
                          "annwrite refuses a chunk whose field is not text",
                          str(e)[:160])
                except Exception as e:
                    bad("annwrite refuses a chunk whose field is not text",
                        repr(e))
                json.dump(ann, io.open(os.path.join(d, "annotations.json"),
                                       "w", encoding="utf-8"),
                          ensure_ascii=False, indent=1)

    # A CHUNK NOBODY HAS GLOSSED YET DIVIDES IN ANY VIDEO.  Nothing is asked
    # first -- there is no flag to ask -- and re-chunking is wanted most
    # exactly while the gloss is still to come.  In every fixture video a
    # glossed chunk has its gloss taken off through the door the player's
    # "delete gloss" uses, is divided where the preview proposes, and leaves
    # two blank halves the checker passes.
    import check_annotations as CA
    for fx in vfx:
        src = os.path.dirname(fx)
        with tempfile.TemporaryDirectory() as td:
            d = os.path.join(td, os.path.basename(src))
            shutil.copytree(src, d)
            L = languages.get_or_default(
                json.load(io.open(fx, encoding="utf-8")).get("language"))
            tag = "%s [%s]" % (os.path.basename(src), L.code)
            segs = A.read(d)["segments"]
            # a chunk that HAS somewhere to divide, wherever it is in the
            # video: the first one may well be a single word
            where = next(((i, k) for i, sg in enumerate(segs) if not sg.get("plain")
                          for k, c in enumerate(sg.get("chunks") or [])
                          if CA.required(c, L) and not CA.unwritten(c, L)
                          and chunkdiv.cuts(c.get("fa") or "", L)), None)
            if where is None:
                skip("%s: no glossed chunk divides, so a blank one is not "
                     "divided" % tag)
                continue
            i, k = where
            try:
                A.edit_chunk(d, i, k, dict({"tr": "", "voc": "", "en": ""},
                                           **({"kana": ""} if L.reading else {})))
                pv = A.divide_preview(d, i, k)
                cut = pv["cuts"][len(pv["cuts"]) // 2]
                sent = lambda side: {f: v for f, v in cut[side].items()
                                     if f in A.EDITABLE}
                A.split_chunk(d, i, k, sent("first"), sent("second"))
                now = A.read(d)["segments"][i]["chunks"][k:k + 2]
                errors = CA.check(d)[0]
                check([c["fa"] for c in now] == [cut["a"], cut["b"]]
                      and all(CA.unwritten(c, L) for c in now) and not errors,
                      "%s: a chunk whose gloss was deleted divides into two blank "
                      "halves, and the video still checks" % tag,
                      repr((now, errors[:2])))
            except ValueError as e:
                bad("%s: a chunk whose gloss was deleted divides" % tag, str(e)[:300])

    # ...and a blank chunk of a language divided into words carries the
    # reading proposed from its word line, which a cut cannot divide by
    # itself: each half is proposed the reading of its OWN words, so both
    # halves are as blank as the chunk was -- in a drafted video and in a
    # drafted book alike, not a first half holding the whole reading and
    # counted as half glossed
    import draft
    import words
    import wordline
    for L in (languages.get(c) for c in languages.CODES):
        if not L.words:
            continue
        if not words.available(L.code):
            skip("no analyzer for %s here: a drafted chunk carries no proposed "
                 "reading to divide" % L.name)
            continue
        vj = next((v for v in vfx if json.load(io.open(v, encoding="utf-8"))
                   .get("language") == L.code), None)
        bk_ = next((b for b in fixture_books() if b.lang.code == L.code), None)
        with tempfile.TemporaryDirectory() as td:
            doors = []
            if vj is not None:
                meta = json.load(io.open(vj, encoding="utf-8"))
                r = draft.video_from_transcript(
                    io.open(os.path.join(os.path.dirname(vj), "transcript.txt"),
                            encoding="utf-8").read(), L, video_id=meta["id"],
                    into=os.path.join(td, "videos"))
                doors.append(("video", r["dir"]))
            if bk_ is not None:
                text = io.open(sorted(glob.glob(os.path.join(bk_.paras_dir, "*.txt")))[0],
                               encoding="utf-8").read().strip()
                r = draft.book_from_text(text, L, bk_.title, slug="split-" + L.code,
                                         into=os.path.join(td, "books"))
                doors.append(("book", os.path.join(r["dir"], "ch1.tex")))
            for door, at in doors:
                tag = "a drafted %s [%s]" % (door, L.code)
                if door == "video":
                    segs = A.read(at)["segments"]
                    i, k = next((i, k) for i, sg in enumerate(segs)
                                for k, c in enumerate(sg.get("chunks") or [])
                                if c.get("words") and chunkdiv.cuts(c["fa"], L))
                    chunk = segs[i]["chunks"][k]
                    preview = lambda: A.divide_preview(at, i, k)
                else:
                    k = next(n for n, c in enumerate(X.read_chunks(at))
                             if c["words"] and chunkdiv.cuts(c["fa"], L))
                    chunk = X.read_chunks(at)[k]
                    preview = lambda: X.divide_preview(at, k)
                field, proposal = wordline.seed(chunk, L)
                check(bool(field) and chunk[field] == proposal
                      and CA.unwritten(chunk, L),
                      "%s: the chunk carries the reading proposed from its words, "
                      "and is blank" % tag, repr(chunk))
                cuts = preview()["cuts"]
                wrong = [(c["a"], h, c[h].get(field)) for c in cuts
                         for h in ("first", "second")
                         if not CA.unwritten(c[h], L)
                         or (c[h].get(field) or "") != wordline.seed(c[h], L)[1]]
                check(bool(cuts) and not wrong,
                      "%s: every cut proposes two blank halves, each with the "
                      "reading of its own words (%d cuts)" % (tag, len(cuts)),
                      repr(wrong[:3]))
                cut = cuts[len(cuts) // 2]
                try:
                    if door == "video":
                        keep = lambda h: {f: v for f, v in cut[h].items()
                                          if f in A.EDITABLE}
                        A.split_chunk(at, i, k, keep("first"), keep("second"))
                        now = A.read(at)["segments"][i]["chunks"][k:k + 2]
                    else:
                        keep = lambda h: {f: v for f, v in cut[h].items()
                                          if f in X.FIELDS}
                        X.split_chunk(at, k, keep("first"), keep("second"))
                        now = X.read_chunks(at)[k:k + 2]
                    check([c["fa"] for c in now] == [cut["a"], cut["b"]]
                          and all(CA.unwritten(c, L) for c in now),
                          "%s: divided, both halves are written blank" % tag,
                          repr([(c["fa"], c.get(field)) for c in now]))
                except ValueError as e:
                    bad("%s: a blank chunk divides" % tag, str(e)[:300])


def _norm_join(L, parts):
    """The chunks joined and normalised the way both checkers compare them."""
    s = L.strip((L.word_sep or "").join(parts))
    return re.sub(r"\s+", " ", s).strip() if L.spaced else re.sub(r"\s+", "", s)


def _first_diff(got, want):
    i = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b),
             min(len(got), len(want)))
    return "at %d: got %r want %r" % (i, got[i - 40:i + 40], want[i - 40:i + 40])


@test("a piece divided, joined and undone")
def _(t):
    W.use(t)
    test_divide()
