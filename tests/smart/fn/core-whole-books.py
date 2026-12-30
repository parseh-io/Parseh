# SPDX-License-Identifier: GPL-3.0-or-later
"""A book: read, built, checked, taken out as a file and brought back.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import ast
import glob
import io
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile

import whole as W
from fn import test
from whole import bad, check, fixture_books, LIB, para_json_from_tex, ROOT, run, skip, texwrite_copy


def built_tree(book):
    """A Parseh tree of the test's own for build.sh, which builds the books/ beside it: itself, lib/ and that one book
    copied, and everything else of the checkout a link, only read."""
    tree = tempfile.mkdtemp(prefix="parseh-smoke-build-")
    big = ("fonts", "mathjax")                          # fetched, only read
    shutil.copytree(LIB, os.path.join(tree, "lib"), ignore=lambda d, names: [
        n for n in names if n == "__pycache__" or (n in big and os.path.samefile(d, LIB))])
    for n in big:
        if os.path.isdir(os.path.join(LIB, n)):
            os.symlink(os.path.join(LIB, n), os.path.join(tree, "lib", n))
    shutil.copy2(os.path.join(ROOT, "build.sh"), tree)
    for n in os.listdir(ROOT):
        if not n.startswith(".") and n not in ("lib", "books", "build.sh"):
            os.symlink(os.path.join(ROOT, n), os.path.join(tree, n))
    shutil.copytree(book.dir, os.path.join(tree, os.path.relpath(book.dir, os.path.dirname(W.SHELF))))
    return tree


# The gloss's three lines are leaf divs -- the transliteration, the vocabulary
# and the English -- so a non-greedy match takes each whole and nothing else.
GLOSS_LINE = re.compile(r'<div class="(?:tr|voc|en)">(.*?)</div>')


def gloss_leaks(html):
    """Every LaTeX control word left in a built reader's glosses.

    The vocabulary field is LaTeX, and the reader must print what it means,
    not what it says: a \\textit or a \\pw reaching the page is source
    shown to the reader (it did, out of the free-text slots of \\vb and
    \\bw, until texparse parsed those like the rest of the line)."""
    return [m for line in GLOSS_LINE.findall(html)
            for m in re.findall(r"\\[a-zA-Z]+", line)]


def narrate(src, into):
    """A copy of a fixture edition with a narration on it, in a scratch
    directory.  -> its path

    Every place a book refers to a recording, so that the three shapes have
    all of them to differ over: the two book.json fields, the alignment and
    the review beside it, what the reader saves back into the review, the
    audio/ directory, and a `% @par` line above each subparagraph -- which is
    the one that hides inside a file every shape carries.  The recording is
    twenty bytes: this is about which files move, and a real one is the one
    thing a test may not invent.
    """
    d = os.path.join(into, os.path.basename(src))
    shutil.copytree(src, d, ignore=shutil.ignore_patterns(
        "reader", "main.pdf", "main.aux", "main.log", "main.toc", ".*-key"))
    os.makedirs(os.path.join(d, "audio"), exist_ok=True)
    with open(os.path.join(d, "audio", "audio.webm"), "wb") as f:
        f.write(b"\x1aE\xdf\xa3 not a recording")
    for rel, body in (("audio/transcript.txt", "what was said\n"),
                      ("timings.json", json.dumps(
                          {"audio": "audio/audio.webm", "book": "x",
                           "generated_by": "timestamp.py",
                           "subs": {"1.1-0": {"t0": 0.0, "t1": 1.0, "conf": 1.0,
                                              "src": "manual", "label": "1.1"}}})),
                      ("review.json", json.dumps({"audio": "audio/audio.webm",
                                                  "items": []})),
                      ("review-corrections.json", json.dumps({"1.1-0": {"t0": 0.5}})),
                      ("review.html", "<!doctype html><script>alert(1)</script>")):
        with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
            f.write(body)
    # A SECOND RECORDING, covering the rest of the book.  A book can be read a
    # part at a time, and the shapes have to move every part of it: with one
    # recording a dropped file is invisible to every check below, because the
    # scalars cannot say there was more than one.
    with open(os.path.join(d, "audio", "part2.webm"), "wb") as f:
        f.write(b"\x1aE\xdf\xa3 nor is this")
    meta = json.load(open(os.path.join(d, "book.json"), encoding="utf-8"))
    meta["audio"], meta["transcript"] = "audio/audio.webm", "audio/transcript.txt"
    # the scalars go on naming the FIRST, which is what every tool that has
    # only ever known one recording reads
    meta["narrations"] = [
        {"id": "n1", "audio": "audio/audio.webm",
         "transcript": "audio/transcript.txt", "from": "", "to": "1.1"},
        {"id": "n2", "audio": "audio/part2.webm", "transcript": "",
         "from": "1.2", "to": ""}]
    with open(os.path.join(d, "book.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
        f.write("\n")
    for tex in sorted(glob.glob(os.path.join(d, "ch*.tex"))):
        out, n = [], 0
        for line in open(tex, encoding="utf-8").read().split("\n"):
            if line.startswith("\\begin{frank}"):
                n += 1
                out.append("%% @par 1.%d %.2f %.2f 1.00 anchor" % (n, n, n + 1))
            out.append(line)
        open(tex, "w", encoding="utf-8").write("\n".join(out))
    return d


def bundle_state(d):
    """What a book on disk says about its narration, in one comparable dict."""
    import books as booklib
    meta = json.load(open(os.path.join(d, "book.json"), encoding="utf-8"))
    return {"has_audio": booklib.Book(d).has_audio,
            "audio": meta.get("audio"), "transcript": meta.get("transcript"),
            # a book recorded in parts: the list is as much a pointer at a
            # recording as the scalars are, so a shape that leaves it behind
            # is a shape that lies about what the book still names
            "narrations": [r.get("audio") for r in (meta.get("narrations") or [])],
            "files": sorted(f for f in ("timings.json", "review.json",
                                        "review-corrections.json", "review.html")
                            if os.path.exists(os.path.join(d, f))),
            "audio_dir": sorted(os.listdir(os.path.join(d, "audio")))
                         if os.path.isdir(os.path.join(d, "audio")) else [],
            "par": sum(1 for t in sorted(glob.glob(os.path.join(d, "ch*.tex")))
                       for ln in open(t, encoding="utf-8") if ln.startswith("% @par"))}


def tree_bytes(d):
    """Every file under d, relative path -> bytes: for "the same book"."""
    out = {}
    for root, dirs, files in os.walk(d):
        dirs.sort()
        for fn in sorted(files):
            p = os.path.join(root, fn)
            out[os.path.relpath(p, d).replace(os.sep, "/")] = open(p, "rb").read()
    return out


def test_bundle_shapes(book):
    """lib/bundle.py's three shapes of a narrated book.

    A narration is the one thing in this toolbox that cannot be made again,
    and the three shapes are three answers to how much of it travels.  What
    has to hold: `text` leaves NOTHING pointing at a recording (the reader
    must open such a book with its audio controls absent, exactly as for a
    book that never had one, and books.Book.has_audio is what decides that);
    `linked` plus the audio/ directory is the `full` book, file for file;
    and a `text` bundle landing on a book that still has its narration does
    not cost anybody the recording.
    """
    import bundle
    check(bundle.AUDIO_EXTS == serve_audio_exts(),
          "bundle and serve.py agree on what a recording may be",
          "%r vs %r" % (bundle.AUDIO_EXTS, serve_audio_exts()))
    with tempfile.TemporaryDirectory() as td:
        # a book with no narration: the choice cannot matter, and does not.
        # The manifest's `exported` is a wall clock and is the one field two
        # packs of anything differ by, so it is taken out before the compare
        # -- everything else, including the file list and the filename, has
        # to be identical.
        def guts(data):
            z = zipfile.ZipFile(io.BytesIO(data))
            out = {n: z.read(n) for n in sorted(z.namelist())}
            man = json.loads(out[bundle.MANIFEST].decode())
            man.pop("exported", None)
            out[bundle.MANIFEST] = json.dumps(man, sort_keys=True).encode()
            return out
        plain = {m: bundle.pack_book(book.dir, m) for m in bundle.MODES}
        names = {fn for _d, fn in plain.values()}
        same = all(guts(plain[m][0]) == guts(plain[bundle.MODES[0]][0])
                   for m in bundle.MODES)
        check(same and len(names) == 1,
              "a book with no narration is the same bundle in all three shapes",
              "same contents: %s, names %s" % (same, names))
        w = bundle.inspect(plain["text"][0])
        check(w["audio"] == bundle.DEFAULT_MODE and "audio" not in json.loads(
                  zipfile.ZipFile(io.BytesIO(plain["text"][0])).read(bundle.MANIFEST)),
              "and its manifest names no shape at all, so it reads as the default",
              w["audio"])

        src = narrate(book.dir, td)
        zips = {}
        for m in bundle.MODES:
            data, fname = bundle.pack_book(src, m)
            zips[m] = data
            check(fname.endswith("-%s.zip" % m),
                  "a narrated book's %s bundle says so in its filename" % m, fname)
        bases, roots = {}, {}
        for m in bundle.MODES:
            bases[m] = os.path.join(td, "root-" + m)
            os.makedirs(bases[m])
            r = bundle.install(zips[m], root=bases[m])
            check(r["audio"] == m, "install reads the %s shape back off the manifest" % m,
                  r["audio"])
            roots[m] = os.path.join(bases[m], r["dir"])
        was = bundle_state(src)
        text, linked, full = (bundle_state(roots[m]) for m in bundle.MODES)
        check(text == {"has_audio": False, "audio": None, "transcript": None,
                       "narrations": [], "files": [], "audio_dir": [], "par": 0},
              "text: nothing is left pointing at a narration, and has_audio is False",
              repr(text))
        check(full["has_audio"] and full["audio"] == was["audio"]
              and full["par"] == was["par"]
              and full["audio_dir"] == ["audio.webm", "part2.webm", "transcript.txt"],
              "full: every recording, the timings and the comments all arrive", repr(full))
        check(full["narrations"] == was["narrations"]
              and len(full["narrations"]) == 2,
              "full: a book recorded in parts arrives with both parts named",
              repr(full["narrations"]))
        check(not linked["has_audio"] and linked["audio"] == was["audio"]
              and linked["par"] == was["par"] and linked["audio_dir"] == [],
              "linked: everything but the recording, and the book still names it",
              repr(linked))
        check(linked["narrations"] == was["narrations"],
              "linked: and it still names every part of it", repr(linked["narrations"]))
        check(all("review.html" not in s["files"] for s in (text, linked, full)),
              "no shape installs review.html: a bundle may not carry a page")

        # the promise `linked` makes, tested as the promise is worded
        shutil.copytree(os.path.join(src, "audio"),
                        os.path.join(roots["linked"], "audio"))
        a, b = tree_bytes(roots["linked"]), tree_bytes(roots["full"])
        check(a == b, "linked + audio/ is the full book, file for file",
              "%d vs %d files; differing: %s"
              % (len(a), len(b), sorted(set(a) ^ set(b))
                 or [k for k in a if a.get(k) != b.get(k)][:3]))

        # the case somebody could lose a recording to: the `full` install is
        # a narrated book on this machine, and the `text` bundle of the same
        # book is uploaded over it with replace
        before = bundle_state(roots["full"])
        r = bundle.install(zips["text"], replace=True, root=bases["full"])
        kept = bundle_state(roots["full"])
        check(kept["has_audio"] and kept["audio"] == before["audio"]
              and kept["transcript"] == before["transcript"]
              and kept["audio_dir"] == before["audio_dir"]
              and kept["files"] == before["files"],
              "a text bundle over a narrated book keeps the narration, and book.json "
              "names it again", repr(kept))

        # WHAT A REPLACE MUST NOT KEEP.  Everything the shape does not own
        # used to be carried across, which is right for a recording -- it
        # cannot be made again -- and wrong for anything made FROM the text,
        # because the text has just been replaced.  You brought a book back,
        # built it, and opened a reader made from the book you had replaced;
        # and could not get rid of it, because .reader-key came over too and
        # build.sh reads that key to decide the reader is current.  Where the
        # old copy had lived at another depth it was worse than stale: a
        # reader built under books/<slug>/ links ../../../lib/parseh.css,
        # which from books/<language>/<slug>/ is one level short, so every
        # stylesheet 404s and the book opens unstyled and dead.
        d = roots["full"]
        os.makedirs(os.path.join(d, "reader"), exist_ok=True)
        io.open(os.path.join(d, "reader", "index.html"), "w",
                encoding="utf-8").write("STALE READER")
        for f in (".reader-key", ".build-key", "main.pdf", "frankdraft.tex"):
            io.open(os.path.join(d, f), "w", encoding="utf-8").write("stale")
        was_audio = bundle_state(d)["audio"]
        r2 = bundle.install(zips["linked"], replace=True, root=bases["full"])
        left = sorted(f for f in (".reader-key", ".build-key", "main.pdf",
                                  "frankdraft.tex", "reader")
                      if os.path.exists(os.path.join(d, f)))
        check(not left, "a replace throws away what was made from the text it "
                        "replaced (the reader, the keys, the PDF)", repr(left))
        check(any("thrown away" in n for n in r2.get("notes", [])),
              "and says so, so nobody wonders where the reader went",
              repr(r2.get("notes")))
        check(bundle_state(d)["audio"] == was_audio,
              "while the recording, which cannot be made again, stays")
        # from the page, never a command (5.7): the next build writes the comments back from timings.json
        check(any("the next build of the book" in n and "build on its card" in n
                  and "writes them back from timings.json" in n for n in r["notes"]),
              "and says how to put the comments back", "; ".join(r["notes"])[-300:])
        check(open(os.path.join(roots["full"], "audio", "audio.webm"), "rb").read()
              == open(os.path.join(src, "audio", "audio.webm"), "rb").read()
              and open(os.path.join(roots["full"], "timings.json"), "rb").read()
              == open(os.path.join(src, "timings.json"), "rb").read(),
              "the recording and the timings are byte for byte the ones that were there")


def serve_audio_exts():
    """serve.py's own list, read from the file rather than by importing the
    server into this process."""
    src = open(os.path.join(ROOT, "serve.py"), encoding="utf-8").read()
    m = re.search(r"^AUDIO_EXTS = (\(.*?\))", src, re.S | re.M)
    return ast.literal_eval(m.group(1)) if m else None


def test_texwrite(targets):
    """lib/texwrite.py: the module under the reader's edit box.

    Two things have to hold.  texwrite and texparse must number the chunks
    the same way, because the reader addresses a chunk by the number texparse
    gave it and hands that number back.  And an edit has to be surgical: one
    line of a hand-written chapter differs and not one byte else, since the
    comments, the blank lines and the line breaks in a long gloss are the
    author's and cannot be re-emitted from the chunks."""
    import tex2html
    import texparse as T
    import texwrite as X
    check({v: k for k, v in X.COLOURS.items()} == tex2html.HL,
          "texwrite and tex2html name the four colours the same way",
          "%s vs %s" % (X.COLOURS, tex2html.HL))
    with tempfile.TemporaryDirectory() as td:
        for n, b in enumerate(targets):
            tag = "%s [%s]" % (b.slug, b.lang.code)
            path = X.book_chapters(texwrite_copy(b, td))[0]["path"]
            mine = X.read_chunks(path)
            theirs = [c for p in T.parse_chapter(path, b.lang).paragraphs
                      for s in p.subs for c in s.chunks]
            check(len(mine) == len(theirs) and len(mine) > 0
                  and all(m["fa"] == t.fa and m["kana"] == t.kana and m["voc"] == t.voc
                          and m["col_tex"].strip() == t.col and m["line"] == t.line
                          for m, t in zip(mine, theirs)),
                  "%s: texwrite numbers and reads the chunks exactly as texparse does" % tag,
                  "%d vs %d chunks" % (len(mine), len(theirs)))
            i = max(k for k, c in enumerate(mine) if c["glossed"])
            before = open(path, encoding="utf-8").read().split("\n")
            X.edit_chunk(path, i, {"en": "edited by the smoke test", "col": "green"})
            after = open(path, encoding="utf-8").read().split("\n")
            back = X.read_chunks(path)[i]
            differ = [k for k in range(min(len(before), len(after))) if before[k] != after[k]]
            check(len(before) == len(after) and differ == [mine[i]["line"]]
                  and back["en"] == "edited by the smoke test" and back["col"] == "green",
                  "%s: an edit rewrites one chunk's line and no other byte" % tag,
                  "lines %s differ, wanted [%d]" % (differ, mine[i]["line"]))
            # the refusals do not depend on the language, so they are tried
            # once: an fa that would stop the paragraph reproducing its source
            # (what verify_book.py checks) and a colour that is not one of four
            if n == 0:
                refused = 0
                for bad_fields in ({"fa": mine[i]["fa"] + "zz"}, {"col": "purple"},
                                   {"notes": "hello"}):
                    try:
                        X.edit_chunk(path, i, bad_fields)
                    except X.Refused:
                        refused += 1
                check(refused == 3, "%s: texwrite refuses a broken fa, an unknown "
                      "colour and a field that does not exist" % tag,
                      "%d of 3 refused" % refused)
                # a TeX special is text (TO-DO §6.5): written escaped, read
                # back as typed, by texwrite and by texparse alike
                X.edit_chunk(path, i, {"en": "100% sure, R&D"})
                raw = open(path, encoding="utf-8").read()
                again = [c for p in T.parse_chapter(path, b.lang).paragraphs
                         for s in p.subs for c in s.chunks][i]
                check(X.read_chunks(path)[i]["en"] == "100% sure, R&D"
                      and again.en == "100% sure, R&D" and "100\\% sure, R\\&D" in raw,
                      "%s: a per cent sign and an ampersand are written escaped "
                      "and read back as typed" % tag)


def test_books():
    import books
    import languages
    # books/ ships empty: a book there is the owner's, not the software's.
    # Whatever is on the shelf is read exactly as a fixture is, and its filing
    # checked; an empty shelf is a skip that names the loss, not a failure.
    real = books.all_books(W.SHELF)
    for b in real:
        check(b.folder == b.lang.folder,
              "%s is filed under books/%s/" % (b.slug, b.lang.folder))
    if not real:
        skip("no book under books/: only the fixture editions are tried")
    fixtures = fixture_books()
    # no count is written here: how many languages there are is the registry's
    # business.  A language whose fixture edition has not been written yet is
    # a skip and not a failure -- the smoke test only tries what it has a
    # fixture for (docs/languages.md section 10)
    covered = [b.lang.code for b in fixtures]
    check(len(set(covered)) == len(covered),
          "%d fixture editions, one per language (%s)"
          % (len(fixtures), ", ".join(b.rel_from_books() for b in fixtures)))
    for code in languages.CODES:
        if code not in covered:
            skip("no fixture edition for %s: the books door is not covered" % code)
    targets = real + fixtures
    for b in targets:
        L = b.lang
        tag = "%s [%s]" % (b.slug, L.code)
        # texparse reads it
        try:
            import texparse as T
            chs = T.parse_book(b.main)
            nchunks = sum(len(s.chunks) for ch in chs for s in ch.subs)
            check(nchunks > 0, "%s: texparse reads %d chunks" % (tag, nchunks))
            if L.reading:
                kanas = [c.kana for ch in chs for s in ch.subs for c in s.chunks if c.glossed]
                check(all(kanas), "%s: every glossed chunk carries kana" % tag)
        except Exception as e:
            bad("%s: texparse" % tag, repr(e))
            continue
        # the reader
        rc, out = run([sys.executable, os.path.join(LIB, "tex2html.py"), "--book", b.dir], cwd=b.dir)
        if not check(rc == 0, "%s: tex2html builds the reader" % tag, out):
            continue
        html = open(b.reader_html, encoding="utf-8").read()
        check('data-lang="%s"' % L.code in html and 'dir="%s"' % L.dir in html,
              "%s: reader carries data-lang and dir" % tag)
        check("langs.css" in html, "%s: reader links langs.css" % tag)
        leaks = gloss_leaks(html)
        check(not leaks, "%s: no LaTeX left in the reader's glosses" % tag,
              ", ".join(sorted(set(leaks))))
        keys = L.pass_keys
        check(('class="pass p3' in html) == ("bare" in keys), "%s: bare pass present iff the language has one" % tag)
        check(('class="pass p4' in html) == ("alt" in keys), "%s: alt pass present iff the language has one" % tag)
        if L.reading:
            check("<ruby>" in html and "<rt>" in html, "%s: pass 1 sets ruby" % tag)
            check('class="kana"' in html, "%s: the gloss has a kana line" % tag)
        if L.alt_pass and L.alt_pass.get("kind") == "vertical":
            check("vert" in html and "vertical-rl" in html, "%s: pass 4 is vertical" % tag)
        if L.code == "ar":
            check(re.search(r"[\u0660-\u0669]", html) is not None, "%s: Arabic digits in the labels" % tag)
        m = re.search(r"const META=(\{.*?\});", html, re.S)
        meta = json.loads(m.group(1)) if m else {}
        check(meta.get("lang") == L.code and meta.get("chunks") == nchunks,
              "%s: META has lang and the chunk count" % tag, json.dumps(meta)[:200])
        # fidelity of the whole book
        rc, out = run([sys.executable, os.path.join(LIB, "verify_book.py")], cwd=b.dir,
                      env={"FRANK_BOOK": b.dir})
        check(rc == 0 and "mismatched" in out and " 0 mismatched" in out,
              "%s: verify_book reproduces the source" % tag, out[-400:])
        # check_batch + assemble on paragraph 0 rebuilt from the .tex
        try:
            pj = para_json_from_tex(b, 0)
        except Exception as e:
            bad("%s: rebuilding paragraph 0 as JSON" % tag, repr(e))
            continue
        with tempfile.TemporaryDirectory() as td:
            pp = os.path.join(td, "ch1_p00.json")
            json.dump(pj, open(pp, "w", encoding="utf-8"), ensure_ascii=False)
            rc, out = run([sys.executable, os.path.join(LIB, "check_batch.py"), pp, "--book", b.dir], cwd=b.dir)
            check(rc == 0 and "0 errors" in out, "%s: check_batch 0 errors on paragraph 0" % tag, out[-600:])
            batch = os.path.join(td, "batch.json")
            json.dump({"paragraphs": [pj]}, open(batch, "w", encoding="utf-8"), ensure_ascii=False)
            src = os.path.join(b.source_dir, "src_ch1.json")
            outtex = os.path.join(td, "out.tex")
            rc, out = run([sys.executable, os.path.join(LIB, "assemble.py"), batch, src, "1", outtex,
                           "--partial", "--book", b.dir], cwd=b.dir)
            if check(rc == 0 and "ALL PARAGRAPHS CLEAN" in out, "%s: assemble is clean" % tag, out[-600:]):
                tex = open(outtex, encoding="utf-8").read()
                if L.reading:
                    check("\\chr{" in tex or "\\chrw{" in tex, "%s: assemble writes \\chr (\\chrw with its words)" % tag)
                else:
                    check(("\\ch{" in tex or "\\chw{" in tex) and "\\chr{" not in tex and "\\chrw{" not in tex, "%s: assemble writes \\ch (\\chw with its words)" % tag)
                lab = re.search(r"\\parnum\{([^}]*)\}", tex)
                check(lab is not None and languages.any_to_latin_digits(lab.group(1)) != lab.group(1)
                      if L.digits != "0123456789" else lab is not None,
                      "%s: labels in the language's digits" % tag, lab.group(0) if lab else "no \\parnum")
    test_texwrite(targets)
    # the download-and-upload door (lib/bundle.py).  Every edition out as one
    # file and back into a scratch toolbox -- never under books/, which is the
    # user's -- with the authored files byte for byte on the far side.
    import bundle
    import zipfile
    drift = []
    for b in targets:
        try:
            data, _fname = bundle.pack_book(b.dir)
            with tempfile.TemporaryDirectory() as td:
                r = bundle.install(data, root=td)
                dest = os.path.join(td, r["dir"])
                want = "books/%s/%s" % (b.lang.folder, os.path.basename(b.dir))
                if r["dir"] != want:
                    drift.append("%s installed at %s, not %s" % (b.slug, r["dir"], want))
                for rel in r["files"]:
                    if rel.endswith("/"):
                        continue
                    was = os.path.join(b.dir, rel.replace("/", os.sep))
                    now = os.path.join(dest, rel.replace("/", os.sep))
                    if open(was, "rb").read() != open(now, "rb").read():
                        drift.append("%s: %s" % (b.slug, rel))
        except Exception as e:
            drift.append("%s: %r" % (b.slug, e))
    check(not drift, "bundle: %d editions round-trip byte for byte" % len(targets),
          "; ".join(drift[:4]))
    # a zip is an archive of names: this one's name climbs out of the tree
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(bundle.MANIFEST, json.dumps({"format": bundle.FORMAT, "kind": "book",
                                                "language": "fa", "slug": "mini-fa"}))
        z.writestr("mini-fa/../../../../etc/passwd", "root:x:0:0:pwned\n")
    with tempfile.TemporaryDirectory() as td:
        try:
            bundle.install(buf.getvalue(), root=td)
            refused = "it was installed"
        except bundle.BundleError:
            refused = ""
        landed = [f for _dp, _dn, fn in os.walk(td) for f in fn]
        check(not refused and not landed,
              "bundle refuses a zip whose path escapes, and writes nothing",
              refused or str(landed))
    # and the three shapes a narrated edition comes out in.  One fixture is
    # enough and one is all there should be: what the shapes move is the
    # narration, which is the same set of files in every language.  A fixture
    # and not the real book, because this one is given a narration to take
    # away again, and the real book's directory is the user's.
    if fixtures:
        test_bundle_shapes(next((b for b in fixtures if b.lang.code == "fa"),
                                fixtures[0]))

    # A SYMLINK TO THE TOOLBOX IS A SECOND SPELLING OF ONE DIRECTORY.
    #
    # Every asset a reader links -- the stylesheet, the script, the fonts,
    # the hub -- is a path relative FROM the book TO the toolbox.  Between
    # two spellings of one directory that is not a short hop: it is a walk
    # out to the filesystem root and back down the other name, so the page
    # asks for ../../../../../../../../../../../home/…/lib/parseh.css, gets
    # nothing, and opens with no styling and no script at all.  It happens
    # the moment somebody keeps ~/allCoding as a link to a disk and runs the
    # build through it, which is a perfectly ordinary way to keep a project.
    if fixtures:
        fb = fixtures[0]
        with tempfile.TemporaryDirectory() as td:
            link = os.path.join(td, "toolbox")
            try:
                os.symlink(ROOT, link)
            except (OSError, NotImplementedError, AttributeError) as e:
                skip("no symlink here (%s): the second-spelling case is not tried"
                     % type(e).__name__)
            else:
                rel = os.path.relpath(fb.dir, ROOT)
                rc, out = run([sys.executable,
                               os.path.join(link, "lib", "tex2html.py"),
                               "--book", os.path.join(link, rel)], cwd=td)
                html = os.path.join(fb.dir, "reader", "index.html")
                page = open(html, encoding="utf-8").read() if os.path.isfile(html) else ""
                check(rc == 0 and page and link not in page and td not in page,
                      "built through a symlink to the toolbox, the reader still "
                      "links its own lib/ and not the way in",
                      (out or "")[-200:] or repr(
                          [l for l in re.findall(r'(?:href|src)="([^"]+)"', page)
                           if link in l][:2]))

    # the library page
    rc, out = run([sys.executable, os.path.join(LIB, "make_index.py")], cwd=ROOT)
    if check(rc == 0, "make_index writes books/index.html", out):
        page = open(os.path.join(W.SHELF, "index.html"), encoding="utf-8").read()
        check("parseh-langs" in page, "library page has the chip row")
        if real:
            check('data-lang="%s"' % real[0].lang.code in page and "lang-head" in page,
                  "library page has a language heading and data-lang cards")
        check(os.path.isfile(os.path.join(LIB, "langs.css")), "lib/langs.css exists on disk")


@test("a book: read, built, checked, taken out as a file and brought back")
def _(t):
    W.use(t)
    test_books()
