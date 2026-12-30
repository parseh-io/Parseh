# SPDX-License-Identifier: GPL-3.0-or-later
"""An edition and a video begun with nothing written yet.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import glob
import io
import json
import os
import re
import sys
import tempfile

import whole as W
from fn import test
from whole import bad, check, FIX, fixture_books, LIB, para_json_from_tex, run, skip, YT, YT_LIB


def test_draft():
    """lib/draft.py: an empty book and an empty video, for every language.

    The text of each draft is the fixture edition's own source, so the draft
    is a book whose finished twin is sitting beside it; a language whose
    fixtures are not written yet is a skip, as everywhere else here.  What is
    proved is what makes the feature real: the draft passes its own checker,
    reproduces its source, and renders -- and a chunk half written in it
    fails.

    Nothing marks a draft as one.  A chunk nobody has glossed yet is legal in
    every book and every video, so the draft is an ordinary edition whose
    chunks are all blank: book.json and video.json carry no "draft" key, each
    checker passes it with ONE count note ("N of M chunks have no gloss
    yet") and no error, and a "draft": true an older version left behind in
    book.json or video.json is never read -- the checkers say exactly what
    they say without it.  The half-written chunk is a real one: its meaning
    typed and the reading the draft proposed from its words blanked, so it
    lacks a field its language requires in every language that requires one
    (a reading proposed from the words is no gloss while the chunk is blank,
    and counts as the reading it is once anything else is written).
    """
    import books
    import draft
    import languages
    import words
    import wordline
    count_note = re.compile(r"note\s+(\d+) of (\d+) chunks have no gloss yet")
    fixtures = fixture_books()
    covered = {b.language for b in fixtures}
    for code in languages.CODES:
        if code not in covered:
            skip("no fixture edition for %s: draft.book_from_text is not covered" % code)
    for b in fixtures:
        L, tag = b.lang, "draft %s [%s]" % (b.slug, b.language)
        paras = sorted(glob.glob(os.path.join(b.paras_dir, "*.txt")))
        text = "\n\n".join(io.open(p, encoding="utf-8").read().strip() for p in paras)
        with tempfile.TemporaryDirectory() as td:
            try:
                r = draft.book_from_text(text, L, b.title, slug="draft-" + L.code,
                                         author=b.author, title_latin=b.title_latin,
                                         author_latin=b.author_latin, into=td)
            except Exception as e:
                bad("%s: book_from_text" % tag, repr(e))
                continue
            d = r["dir"]
            check(r["paragraphs"] == len(paras) and r["chunks"] == r["sentences"],
                  "%s: %d paragraphs, one chunk per sentence" % (tag, r["paragraphs"]))
            # the chapter is written with the macro the language's chunks use,
            # so filling a draft in never means renaming a macro
            tex = r["files"]["ch1.tex"]
            # -- the word-bearing form of it where this Python can propose words
            plain = "chr" if L.reading else "ch"
            named = plain + "w" if L.words and words.available(L.code) else plain
            found = set(re.findall(r"^\\(chrw|chw|chr|chp|ch)\{", tex, re.M))
            check(named in found and found <= {plain, named},
                  "%s: the chapter is written with \\%s" % (tag, named))
            check("draft" not in json.loads(r["files"]["book.json"]) and "draft" not in r,
                  "%s: book.json carries no draft flag, and the answer none" % tag,
                  r["files"]["book.json"][:300])
            # it reproduces its source, it passes its own checker, it renders
            rc, out = run([sys.executable, os.path.join(LIB, "verify_book.py")],
                          cwd=d, env={"FRANK_BOOK": d})
            check(rc == 0 and " 0 mismatched" in out,
                  "%s: verify_book reproduces the source" % tag, out[-300:])
            pj = para_json_from_tex(books.Book(d), 0)
            pp = os.path.join(td, "p0.json")
            batch = lambda para: (json.dump(para, open(pp, "w", encoding="utf-8"),
                                            ensure_ascii=False),
                                  run([sys.executable, os.path.join(LIB, "check_batch.py"),
                                       pp, "--book", d], cwd=d))[1]
            chunks = [c for s in pj["ann"]["sentences"] for c in s["chunks"]]
            rc, clean = batch(pj)
            said = count_note.findall(clean)
            check(rc == 0 and "\n0 errors" in clean
                  and said == [(str(len(chunks)), str(len(chunks)))],
                  "%s: check_batch passes it with no error and one count note, "
                  "%d of %d chunks with no gloss yet" % (tag, len(chunks), len(chunks)),
                  clean[-400:])
            rc, out = run([sys.executable, os.path.join(LIB, "tex2html.py"), "--book", d], cwd=d)
            check(rc == 0 and os.path.isfile(os.path.join(d, "reader", "index.html")),
                  "%s: tex2html builds a reader" % tag, out[-300:])
            # half written: a meaning with nothing beside it is the mistake the
            # checker exists for.  The reading the draft proposed from the
            # words (kana, or tr for Chinese) is blanked with it, so the chunk
            # really lacks what its language requires -- left in place, that
            # proposal would count as the reading it is once the meaning made
            # the chunk a written one, and a Chinese chunk would be complete
            half = json.loads(json.dumps(pj))
            first = half["ann"]["sentences"][0]["chunks"][0]
            seeded, _proposal = wordline.seed(first, L)
            first["en"] = "a meaning, and nothing else"
            if seeded:
                first[seeded] = ""
            rc, out = batch(half)
            wanted = L.require_tr or L.reading
            lacks = [e for e in ("empty tr", "no kana") if e in out]
            rest = ([] if len(chunks) == 1 else
                    [(str(len(chunks) - 1), str(len(chunks)))])
            check((rc > 0) == wanted and bool(lacks) == wanted
                  and count_note.findall(out) == rest,
                  "%s: a half-written chunk %s" % (
                      tag, "is refused (%s)" % ", ".join(lacks or ["?"]) if wanted
                      else "needs only its meaning"), out[-400:])
            # and a flag an older version wrote into book.json is never read:
            # the blank chunks are counted exactly as they are without it
            mp = os.path.join(d, "book.json")
            m = json.load(open(mp, encoding="utf-8"))
            m["draft"] = True
            json.dump(m, open(mp, "w", encoding="utf-8"), ensure_ascii=False)
            rc, out = batch(pj)
            check(rc == 0 and out == clean,
                  "%s: a leftover \"draft\": true changes nothing check_batch says"
                  % tag, out[-400:])

    # the video side: the draft reproduces the transcript it was made from,
    # and the checker passes it -- with no flag to lean on, in every language
    import check_annotations as CA
    import annwrite
    fixture_videos = sorted(glob.glob(os.path.join(FIX, "videos", "*", "*", "video.json")))
    for vj in fixture_videos:
        src = os.path.dirname(vj)
        meta = json.load(open(vj, encoding="utf-8"))
        L = languages.get_or_default(meta.get("language"))
        tag = "draft video [%s]" % L.code
        text = io.open(os.path.join(src, "transcript.txt"), encoding="utf-8").read()
        with tempfile.TemporaryDirectory() as td:
            try:
                r = draft.video_from_transcript(text, L, video_id=meta["id"], into=td)
            except Exception as e:
                bad("%s: video_from_transcript" % tag, repr(e))
                continue
            caps = CA.parse_transcript(os.path.join(src, "transcript.txt"), L)
            ann = json.loads(r["files"]["annotations.json"])
            segs = ann["segments"]
            check(len(segs) == len(caps) and r["chunks"] > 0,
                  "%s: %d captions, %d blank chunks" % (tag, len(segs), r["chunks"]))
            check(all(bool(s.get("plain")) == c["plain"] for s, c in zip(segs, caps)),
                  "%s: the plain captions are the transcript's" % tag)
            check(not any(s.get("chunks") for s in segs if s.get("plain")),
                  "%s: a plain caption carries no chunks" % tag)
            check(all(CA.norm(L.word_sep.join(ch["fa"] for ch in s["chunks"]), L)
                      == CA.norm(s["text"], L) for s in segs if s.get("chunks")),
                  "%s: the chunks reproduce every caption" % tag)
            check("draft" not in json.loads(r["files"]["video.json"]) and "draft" not in r,
                  "%s: video.json carries no draft flag, and the answer none" % tag,
                  r["files"]["video.json"][:300])
            checker = lambda: run([sys.executable, os.path.join(YT_LIB, "check_annotations.py"),
                                   r["dir"]], cwd=YT)
            blank, glossable = CA.gloss_state(r["dir"])
            rc, out = checker()
            check(rc == 0 and "0 error(s)" in out and 0 < blank == glossable
                  and "note: %d of %d chunks have no gloss yet" % (blank, glossable) in out,
                  "%s: check_annotations passes the draft, its %d chunks counted in one "
                  "note as having no gloss yet" % (tag, glossable), out[-400:])
            # half written, as in the book: the player's editor saves the
            # reading proposed from the words taken off a blank chunk (it is
            # still blank), then a meaning typed into it (a box at a time is
            # how a gloss is filled), and the checker lists what the chunk
            # lacks -- an error wherever the language wants more than a meaning
            si, k = next((i, k) for i, s in enumerate(segs)
                         for k, ch in enumerate(s.get("chunks") or [])
                         if CA.required(ch, L))
            seeded, _proposal = wordline.seed(segs[si]["chunks"][k], L)
            try:
                for fields in ([{seeded: ""}] if seeded else []) + \
                        [{"en": "a meaning, and nothing else"}]:
                    annwrite.edit_chunk(r["dir"], si, k, fields)
            except ValueError as e:
                bad("%s: the player saves a meaning typed into a blank chunk" % tag,
                    str(e)[:300])
                continue
            rc, half = checker()
            wanted = L.require_tr or L.reading
            rest = ("note: %d of %d chunks have no gloss yet" % (blank - 1, glossable)
                    if blank > 1 else "")
            check((rc > 0) == wanted and (": missing " in half) == wanted
                  and rest in half,
                  "%s: a half-written chunk %s" % (tag, "is refused" if wanted else
                                                   "needs only its meaning"), half[-400:])
            # and a flag an older version wrote into video.json is never read:
            # it excuses neither the blank chunks nor the half-written one
            mp = os.path.join(r["dir"], "video.json")
            m = json.load(open(mp, encoding="utf-8"))
            m["draft"] = True
            json.dump(m, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            rc, out = checker()
            check(out == half,
                  "%s: a leftover \"draft\": true changes nothing check_annotations "
                  "says" % tag, out[-400:])


@test("an edition and a video begun with nothing written yet")
def _(t):
    W.use(t)
    test_draft()
