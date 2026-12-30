# SPDX-License-Identifier: GPL-3.0-or-later
"""A video: checked, shown, taken out as a file and brought back.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import glob
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import zipfile

import whole as W
from fn import test
from whole import _removable, bad, check, FIX, LIB, ROOT, run, skip, YT, YT_LIB


def bundle_leaf_ok(name):
    """Would lib/bundle.py let this be a directory in a bundle?"""
    import bundle
    return bool(bundle.LEAF.match(name))


def test_videos():
    import ytpages
    import languages
    # youtube/videos/ ships empty the same way books/ does.  Every video that
    # is there is checked and round-tripped; an empty shelf leaves the door to
    # the fixtures alone.
    vids = sorted(glob.glob(os.path.join(W.VIDEOS, "*", "*", "video.json")))
    if not vids:
        skip("no video under youtube/videos/: only the fixture videos are tried")
    for v in vids:
        d = os.path.dirname(v)
        rc, out = run([sys.executable, os.path.join(YT_LIB, "check_annotations.py"), d], cwd=YT)
        check(rc == 0 and "0 error(s)" in out, "check_annotations %s" % os.path.basename(d), out[-400:])
    fixture_videos = sorted(glob.glob(os.path.join(FIX, "videos", "*", "*", "video.json")))
    fixture_langs = [json.load(open(f, encoding="utf-8")).get("language") for f in fixture_videos]
    # a language is covered here by a fixture video or by a real one on the shelf
    real_langs = {(json.load(open(v, encoding="utf-8")).get("language") or "fa")
                  for v in vids}
    for code in languages.CODES:
        if code not in fixture_langs and code not in real_langs:
            skip("no fixture video for %s: the youtube door is not covered" % code)
    for fx in fixture_videos:
        src = os.path.dirname(fx)
        with tempfile.TemporaryDirectory() as td:
            dst = os.path.join(td, os.path.basename(src))
            shutil.copytree(src, dst)
            try:
                os.unlink(os.path.join(dst, "annotations.json"))
            except OSError:
                pass
            rc, out = run([sys.executable, os.path.join(YT_LIB, "merge_parts.py"), dst], cwd=YT)
            check(rc == 0, "merge_parts on fixture %s" % os.path.basename(src), out[-400:])
            rc, out = run([sys.executable, os.path.join(YT_LIB, "check_annotations.py"), dst], cwd=YT)
            check(rc == 0 and "0 error(s)" in out, "check_annotations on fixture %s" % os.path.basename(src), out[-400:])
            fresh = json.load(open(os.path.join(dst, "annotations.json"), encoding="utf-8"))
            kept = json.load(open(os.path.join(src, "annotations.json"), encoding="utf-8"))
            check(fresh == kept, "fixture %s: annotations.json is what merge_parts writes" % os.path.basename(src))
    st = ytpages.stats()
    check(isinstance(st.get("by_lang"), dict), "ytpages.stats() has by_lang", json.dumps(st))
    idx = ytpages.index_page()
    check("langs.css" in idx, "video index links langs.css")
    # the index's headings and cards, the channel page and the player page all
    # need a video to be about, and the first one on the shelf is as good as any
    if vids:
        meta = json.load(open(vids[0], encoding="utf-8"))
        code = meta.get("language") or "fa"
        folder = os.path.basename(os.path.dirname(os.path.dirname(vids[0])))
        vid = os.path.basename(os.path.dirname(vids[0]))
        same = [v for v in vids
                if (json.load(open(v, encoding="utf-8")).get("language") or "fa") == code]
        check(st["by_lang"].get(code, {}).get("videos") == len(same),
              "stats counts all %d %s video(s) on the shelf" % (len(same), code),
              json.dumps(st))
        check("parseh-langs" in idx and "lang-head" in idx
              and 'data-lang="%s"' % code in idx,
              "video index has the chip row, a language heading and data-lang cards")
        chan = ytpages.channel_page(ytpages.channel_slug(meta.get("channel") or ""))
        check(chan is not None and 'class="book' in chan,
              "the channel page lists the videos of %r" % (meta.get("channel") or ""))
        pg = ytpages.player_page(vid)
        check(pg is not None and "videos/%s/%s/annotations.json" % (folder, vid) in pg
              and '"code": "%s"' % code in pg,
              "the player page fetches the folder path and embeds the language")
    # every fixture video in turn, parked under youtube/videos/ for a moment:
    # the pages are how a language reaches a reader, and a fixture that only
    # ever goes through check_annotations proves nothing about them
    for fx in fixture_videos:
        src = os.path.dirname(fx)
        L = languages.get_or_default(json.load(open(fx, encoding="utf-8")).get("language"))
        vid = os.path.basename(src)
        park = os.path.join(W.VIDEOS, L.folder, vid)
        made_folder = not os.path.isdir(os.path.dirname(park))
        had = len(glob.glob(os.path.join(W.VIDEOS, L.folder, "*", "video.json")))      # what is on the shelf already
        try:
            shutil.copytree(src, park)
            W.reload(ytpages)
            pg = ytpages.player_page(vid)
            check(pg is not None and 'data-lang="%s"' % L.code in pg
                  and '"code": "%s"' % L.code in pg,
                  "%s player page carries the language record" % L.name)
            if L.reading:
                check(pg is not None and '"reading": true' in pg,
                      "%s player page says the language has a reading" % L.name)
            found = ytpages.find_video(vid)
            m = found[0] if isinstance(found, tuple) else found
            check(isinstance(m, dict) and m.get("_lang") == L.code,
                  "find_video finds the %s fixture" % L.name, repr(found)[:200])
            st = ytpages.stats()
            check(st["by_lang"].get(L.code, {}).get("videos") == had + 1,
                  "stats counts the %s video" % L.name)
        finally:
            if _removable(park):
                shutil.rmtree(park, ignore_errors=True)
            if made_folder:
                try:
                    os.rmdir(os.path.dirname(park))
                except OSError:
                    pass
    W.reload(ytpages)
    # the prompt an annotator is handed carries that language's own
    # conventions block (docs/lang/<code>.md), so a file still half written
    # shows up here rather than in somebody's batch
    try:
        for code in languages.CODES:
            L = languages.get(code)
            p = ytpages.chat_prompt(None, code)
            check(L.name in p and "TODO" not in p,
                  "the %s video prompt names the language and has no TODO left" % L.name)
        check("kana" in ytpages.chat_prompt(None, "ja").lower(),
              "the Japanese video prompt carries the kana rule")
        p = ytpages.chat_prompt(None, "fa")
        check("š" in p or "ā" in p, "the Persian video prompt carries the transliteration scheme")
    except Exception as e:
        bad("chat_prompt", repr(e))

    # --- A FILM ON THIS MACHINE, and the subtitle file that comes with one.
    # Everything downstream -- the prompt, the checker, the blank-gloss draft
    # -- reads the panel YouTube shows, so a .srt or .vtt is TRANSLATED into
    # that rather than parsed a second way.
    srt = ("1\n00:00:06,000 --> 00:00:09,000\nسلام، ببخشید\n\n"
           "2\n00:01:02,500 --> 00:01:05,000\n<i>دو کیلو</i>\nمی‌خواهم\n")
    got = ytpages.subtitles_to_transcript(srt)
    # ...and a cue's own fraction is kept: the clock line carries one
    # (check_annotations.stamp_of), so a subtitle file is no longer rounded
    # down to the nearest second on the way in
    check(got == "0:06\nسلام، ببخشید\n1:02.5\nدو کیلو می‌خواهم\n",
          "a SubRip file becomes the transcript this toolbox already reads: "
          "the cue numbers dropped, the tags stripped, the two lines joined, "
          "the half second kept",
          repr(got))
    check(ytpages.looks_like_subtitles(srt)
          and ytpages.looks_like_subtitles("WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nhi\n")
          and not ytpages.looks_like_subtitles("0:06\nسلام\n"),
          "and a subtitle file is told from a pasted panel")
    roll = ("WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nhello\n\n"
            "00:00:03.000 --> 00:00:05.000\nhello there\n")
    check(ytpages.subtitles_to_transcript(roll) == "0:01\nhello\n0:03\nthere\n",
          "automatic captions ROLL -- each cue repeating the last with one "
          "phrase added -- and only what is new is kept",
          repr(ytpages.subtitles_to_transcript(roll)))
    check(ytpages.subtitles_to_transcript("nothing here") == "",
          "and a file with no cues in it says so by being empty")
    # WHAT IS NOT DROPPED, both found by reading a caption nobody had read.
    digits = "1\n00:00:05,000 --> 00:00:07,000\n1979\n"
    check(ytpages.subtitles_to_transcript(digits) == "0:05\n1979\n",
          "a caption that is only digits -- a year, a price -- is a caption: "
          "SubRip's cue numbers are on the far side of the timestamp",
          repr(ytpages.subtitles_to_transcript(digits)))
    twice = ("1\n00:00:05,000 --> 00:00:07,000\nنه\n\n"
             "2\n00:02:30,000 --> 00:02:32,000\nنه\n")
    check(ytpages.subtitles_to_transcript(twice) == "0:05\nنه\n2:30\nنه\n",
          "and a line said again later is said again: only OVERLAPPING cues "
          "are rolling captions, and only those are collapsed",
          repr(ytpages.subtitles_to_transcript(twice)))
    disorder = ("1\n00:00:20,000 --> 00:00:22,000\nb\n\n"
                "2\n00:00:05,000 --> 00:00:07,000\na\n")
    check(ytpages.subtitles_to_transcript(disorder) == "0:05\na\n0:20\nb\n",
          "cues out of order are put in order, or the video's duration would "
          "be whatever cue happened to be written last",
          repr(ytpages.subtitles_to_transcript(disorder)))
    tight = ("1\n00:00:05,000 --> 00:00:07,000\nسلام\n"
             "2\n00:00:09,000 --> 00:00:11,000\nخوبی\n")
    check(ytpages.subtitles_to_transcript(tight) == "0:05\nسلام\n0:09\nخوبی\n",
          "a SubRip file written without a blank line between its cues does "
          "not glue the next cue's number onto the caption: a number is a "
          "count only when a timestamp follows it",
          repr(ytpages.subtitles_to_transcript(tight)))
    bom = "\ufeff1\r\n00:00:06,000 --> 00:00:09,000\r\nسلام\r\n"
    check(ytpages.subtitles_to_transcript(bom) == "0:06\nسلام\n",
          "a byte-order mark and CRLF are what a subtitle file off a disk "
          "actually looks like", repr(ytpages.subtitles_to_transcript(bom)))
    check(ytpages.as_transcript(digits) == ytpages.subtitles_to_transcript(digits)
          and ytpages.as_transcript("0:06\nسلام\n") == "0:06\nسلام\n",
          "and every road into the add page takes either: the page invites a "
          "subtitle file, so all three of its buttons must accept one")

    # the id a local video gets: a directory name and a URL segment, so the
    # same shape lib/bundle.py's LEAF allows and never a YouTube id
    vid = ytpages.local_id("Farsi at the greengrocer's")
    check(ytpages.is_local_id(vid) and bundle_leaf_ok(vid),
          "a local video is named after what it is, and safely", vid)
    for bad_name in ("../evil", ".hidden", "a/b", "", "fA6bK2mQ8sT"):
        check(not ytpages.is_local_id(bad_name),
              "and %r is not a name a local video may have" % bad_name)
    check(ytpages.local_id("x") != ytpages.local_id("x"),
          "two lessons called the same thing are two videos")

    # THE GUARD AND THE RESOLVER MUST READ THE SAME PATH.  static_ok used to
    # split the address as it arrived on the wire, where `%2e%2e` is not a
    # component beginning with a dot; translate_path then unquoted it and
    # normpath collapsed the result against the toolbox root, so every file
    # in the project was readable -- .tls/key.pem included -- by an address
    # whose unencoded form was refused.
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    import serve as _serve
    for escape in ("/youtube/videos/%2e%2e/%2e%2e/serve.py",
                   "/youtube/videos/%2e%2e/%2e%2e/%2etls/key.pem",
                   "/youtube/videos/../../serve.py",
                   "/books/%2e%2e/%2e%2e/.tls/cert.pem",
                   "/lib/%2e%2e/serve.py"):
        check(not _serve.static_ok(escape),
              "no file is served through %s" % escape)
    for real in ("/lib/parseh.css", "/lib/mobile.css", "/youtube/lib/style.css",
                 "/youtube/videos/persian/x/media.mp4"):
        check(_serve.static_ok(real), "while %s still is" % real)

    # --- NO CEILING ON A FILE OF YOUR OWN.  A narration, a film, a bundle
    # carrying either: they are streamed to disk in pieces, and any number
    # written here could only ever be smaller than somebody's two-hour
    # lesson.  MAX_BODY is a different thing and stays: a JSON edit that
    # size is a mistake, not a film.
    import bundle
    check(not hasattr(_serve, "MAX_UPLOAD") and not hasattr(_serve, "MAX_AUDIO"),
          "no upload door carries a size ceiling any more")
    check(bundle.MAX_MEDIA is None,
          "and a bundle's media is bounded by the disk and nothing else")
    check(_serve.MAX_BODY and "/books/__upload" in _serve.UPLOAD_ROUTES,
          "while an ordinary JSON body is still bounded")

    # --- THE W.SHELF IS WRITTEN WHEN A BOOK ARRIVES.  The library page is a
    # file make_index writes: until it is written again, an installed book is
    # on disk and on no page, which is exactly what "the book does not
    # appear" was.  And the panel builds nothing itself -- the card on that
    # page does, like every other book's, so there is one way to build a book
    # rather than two that can disagree.
    _up = io.open(os.path.join(ROOT, "serve.py"), encoding="utf-8").read()
    _up = _up.split("def _bundle_upload", 1)[1].split("    def _book_empty", 1)[0]
    check("_write_library" in _up,
          "a bundle installed puts the book's card on the library page")
    _mi = io.open(os.path.join(LIB, "make_index.py"), encoding="utf-8").read()
    check("takebuild" not in _mi and "Parseh.buildBook" not in _mi,
          "and the panel has no build of its own: the card on the shelf builds it")

    # --- ONLY A DIRECTORY MAY HOLD THINGS.  A name owned at the top of a
    # tree used to be treated as a directory prefix whose contents are
    # checked against the extensions that prefix allows -- and a FILE has
    # none, so the allowlist was skipped under it: `media.mp4/evil.html`
    # installed and was served as text/html, and `video.json/x` came out as
    # a raw FileExistsError.
    _fx = sorted(glob.glob(os.path.join(FIX, "videos", "*", "*", "video.json")))
    _src = os.path.dirname(_fx[0])
    _said = bundle.inspect(bundle.pack_video(_src)[0])
    for nested in ("media.mp4/evil.html", "video.json/x", "transcript.txt/y"):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(bundle.MANIFEST, json.dumps(
                {"format": "parseh-bundle/1", "software": "hand", "kind": "video",
                 "language": _said["language"], "gloss": _said.get("gloss") or "en",
                 "id": _said["name"], "audio": "full"}))
            for n in ("video.json", "annotations.json", "transcript.txt"):
                z.writestr(_said["name"] + "/" + n,
                           open(os.path.join(_src, n), encoding="utf-8").read())
            z.writestr(_said["name"] + "/" + nested, "x")
        with tempfile.TemporaryDirectory() as td2:
            os.makedirs(os.path.join(td2, "youtube", "videos"))
            try:
                rr = bundle.install(buf.getvalue(), root=td2)
                ok = nested in (rr.get("dropped") or [])
            except Exception as e:
                ok = False
                rr = {"error": "%s: %s" % (type(e).__name__, e)}
            check(ok, "a bundle cannot hang %s off a file's name" % nested,
                  json.dumps(rr)[:160])

    # --- AND THE TWO ROADS IN AGREE.  A language nobody teaches was refused
    # by one and quietly turned into Persian by the other; a request naming
    # both a URL and a film dropped the film without a word.
    try:
        ytpages.posted_lang("zz")
        why = "it was accepted"
    except KeyError as e:
        why = str(e.args[0])
    check("not a language" in why, "a language nobody teaches is refused, not "
          "turned into Persian", why)
    check(ytpages.posted_lang("").code == languages.get_or_default("").code,
          "while saying nothing still means the default")
    try:
        ytpages.one_source({"url": "https://youtu.be/aaaaaaaaaaa", "path": "/a.mp4"})
        both = "it was accepted"
    except ValueError as e:
        both = str(e)
    check("either an address or a file" in both,
          "and naming both an address and a film is a question, not a film "
          "dropped in silence", both)
    for plain in ("test", "film", "demo"):
        try:
            got = ytpages.local_id(plain)
        except ValueError as e:
            got = "REFUSED: %s" % e
        check(ytpages.is_local_id(got),
              "a film called %s.mp4 can be added: four letters and six hex is "
              "eleven characters, which is a YouTube id's shape, and every "
              "candidate was refused" % plain, got)

    # the download-and-upload door (lib/bundle.py): every video out as one
    # file and back into a scratch toolbox, byte for byte, and a video whose
    # annotations no longer check refused before anything is written
    import bundle
    reals = [os.path.dirname(v) for v in vids]
    drift = []
    for src in [os.path.dirname(f) for f in fixture_videos] + reals:
        try:
            data, _fname = bundle.pack_video(src)
            with tempfile.TemporaryDirectory() as td:
                r = bundle.install(data, root=td)
                dest = os.path.join(td, r["dir"])
                for rel in r["files"]:
                    if rel.endswith("/"):
                        continue
                    was = os.path.join(src, rel.replace("/", os.sep))
                    now = os.path.join(dest, rel.replace("/", os.sep))
                    if open(was, "rb").read() != open(now, "rb").read():
                        drift.append("%s: %s" % (os.path.basename(src), rel))
        except Exception as e:
            drift.append("%s: %r" % (os.path.basename(src), e))
    check(not drift, "bundle: %d videos round-trip byte for byte"
          % (len(fixture_videos) + len(reals)), "; ".join(drift[:4]))
    # A VIDEO THAT IS A FILE ON THIS MACHINE takes its film with it.  The
    # download button is how a video leaves this toolbox, and a bundle that
    # carried the glosses of a film nobody else has is a transcript of
    # nothing -- so `full` is the default here where `linked` is a book's,
    # and `text` is what somebody asks for who wants the words alone.
    with tempfile.TemporaryDirectory() as td:
        one = os.path.dirname(fixture_videos[0])
        src = os.path.join(td, os.path.basename(one))
        shutil.copytree(one, src)
        # incompressible, as a film is: this also proves it is STORED
        film = os.urandom(512 * 1024)
        with open(os.path.join(src, "media.mp4"), "wb") as f:
            f.write(film)
        check(bundle.film_at(src) == "media.mp4",
              "a video knows its own film by the file being there -- no field "
              "in video.json to keep true", bundle.film_at(src))
        data, fname = bundle.pack_video(src)
        check(fname.endswith("-full.zip"),
              "and packs it by default: the film comes with the glosses", fname)
        z = zipfile.ZipFile(io.BytesIO(data))
        inside = [n for n in z.namelist() if n.endswith("media.mp4")]
        check(len(inside) == 1, "the film is in the bundle", repr(z.namelist()))
        check(z.getinfo(inside[0]).compress_type == zipfile.ZIP_STORED,
              "STORED, not deflated: an mp4 has nothing left in it for zlib "
              "and the seconds are seconds a browser waits")
        lite, lname = bundle.pack_video(src, "text")
        check(lname.endswith("-text.zip") and len(lite) < len(data) // 4,
              "and `text` leaves it behind for somebody who wants the words",
              "%d vs %d bytes" % (len(lite), len(data)))
        with tempfile.TemporaryDirectory() as into:
            os.makedirs(os.path.join(into, "youtube", "videos"))
            r = bundle.install(data, root=into)
            back = os.path.join(into, r["dir"], "media.mp4")
            check(os.path.exists(back) and open(back, "rb").read() == film,
                  "and it comes back byte for byte on the other machine: the "
                  "film and the translation travel together")
        with tempfile.TemporaryDirectory() as into:
            os.makedirs(os.path.join(into, "youtube", "videos"))
            r = bundle.install(lite, root=into)
            check(not os.path.exists(os.path.join(into, r["dir"], "media.mp4")),
                  "while the words-alone bundle installs without one")
            # A FILM IS A FILE AND NEVER A DIRECTORY.  Every name owned at the
            # top used to be treated as a directory prefix whose contents were
            # checked against the extensions that prefix allows -- a film has
            # none, so the allowlist was skipped for everything under it, and
            # a bundle carrying <id>/media.mp4/evil.html installed it, to be
            # served as text/html from the same origin as the reader.
            said = bundle.inspect(data)          # this video's own language
            crafted = io.BytesIO()
            with zipfile.ZipFile(crafted, "w") as cz:
                cz.writestr(bundle.MANIFEST, json.dumps(
                    {"format": "parseh-bundle/1", "software": "hand",
                     "kind": "video", "language": said["language"],
                     "gloss": said.get("gloss") or "en",
                     "id": said["name"], "audio": "full"}))
                for n in ("video.json", "annotations.json", "transcript.txt"):
                    cz.writestr(said["name"] + "/" + n,
                                open(os.path.join(src, n), encoding="utf-8").read())
                cz.writestr(said["name"] + "/media.mp4/evil.html",
                            "<script>1</script>")
            with tempfile.TemporaryDirectory() as evil:
                os.makedirs(os.path.join(evil, "youtube", "videos"))
                er = bundle.install(crafted.getvalue(), root=evil)
                landed = []
                for base, _dd, fs in os.walk(os.path.join(evil, er["dir"])):
                    landed += [f for f in fs]
                check("evil.html" not in landed
                      and "media.mp4/evil.html" in (er.get("dropped") or []),
                      "a bundle cannot use a film's name as a directory to "
                      "put a page in the reader's own origin", repr(landed))
            # AND A FILM IS GIVEN UP ONLY TO ANOTHER FILM.  A bundle whose
            # manifest says `full` and carries none used to take the film
            # with it -- not to the trash, nowhere.
            hand = io.BytesIO()
            with zipfile.ZipFile(hand, "w") as hz:
                hz.writestr(bundle.MANIFEST, json.dumps(
                    {"format": "parseh-bundle/1", "software": "hand",
                     "kind": "video", "language": said["language"],
                     "gloss": said.get("gloss") or "en",
                     "id": said["name"], "audio": "full"}))
                for n in ("video.json", "annotations.json", "transcript.txt"):
                    hz.writestr(said["name"] + "/" + n,
                                open(os.path.join(src, n), encoding="utf-8").read())
            with tempfile.TemporaryDirectory() as keep:
                os.makedirs(os.path.join(keep, "youtube", "videos"))
                kr = bundle.install(data, root=keep)
                still = os.path.join(keep, kr["dir"], "media.mp4")
                bundle.install(hand.getvalue(), root=keep, replace=True)
                check(os.path.exists(still) and open(still, "rb").read() == film,
                      "and a bundle that CLAIMS a film but brings none leaves "
                      "the one that is there: a film is the video's narration, "
                      "the one thing that cannot be made again")
            # AND DOES NOT DESTROY ONE.  A shape does not own what it leaves
            # behind, so somebody handed the words alone of a video they
            # already have the film of installs the new glosses over the old
            # ones and keeps the film -- the same rule that lets a `text`
            # book bundle install without touching a recording.
            bundle.install(data, root=into, replace=True)
            kept = os.path.join(into, r["dir"], "media.mp4")
            bundle.install(lite, root=into, replace=True)
            check(os.path.exists(kept) and open(kept, "rb").read() == film,
                  "and installing the words alone over a video that HAS a "
                  "film leaves the film exactly where it was")

    victim = (reals + [os.path.dirname(f) for f in fixture_videos])[0]
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, os.path.basename(victim))
        shutil.copytree(victim, src)
        ann = os.path.join(src, "annotations.json")
        with open(ann, "a", encoding="utf-8") as f:
            f.write("}")                      # no longer JSON
        data, _fname = bundle.pack_video(src)
        with tempfile.TemporaryDirectory() as into:
            try:
                bundle.install(data, root=into)
                why = "it was installed"
            except bundle.BundleError as e:
                why = "" if "check_annotations" in str(e) else str(e)
            check(not why and not [f for _d, _n, fn in os.walk(into) for f in fn],
                  "bundle refuses a video whose annotations do not check", why)

    # A YouTube id is eleven characters of [A-Za-z0-9_-] and may perfectly
    # well begin with an underscore or a hyphen.  The name a bundle may
    # unpack under was written as "a letter or a digit, then the rest",
    # which is one rule more than the sentence beside it stated -- so a
    # bundle of `_bK2mQ8sTfA` was refused at the door with a message about
    # dots that named nothing the uploader had done.  Only a leading dot is
    # forbidden, and these are the two halves of that.
    donor = reals[0] if reals else os.path.dirname(fixture_videos[0])
    donor_lang = (json.load(open(os.path.join(donor, "video.json"),
                                 encoding="utf-8")).get("language") or "fa")
    for leaf in ("_bK2mQ8sTfA", "-bK2mQ8sTfA", "a-b_c.d"):
        man = bundle._manifest_for("video", leaf, donor_lang, "en", None)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(bundle.MANIFEST, json.dumps(man))
            for f in ("video.json", "annotations.json", "transcript.txt"):
                z.writestr(leaf + "/" + f,
                           open(os.path.join(donor, f), encoding="utf-8").read())
        with tempfile.TemporaryDirectory() as into:
            try:
                r = bundle.install(buf.getvalue(), root=into)
                check(r["dir"].endswith(leaf),
                      "a bundle unpacks under %r, which is a name a video has"
                      % leaf, r["dir"])
            except Exception as e:
                bad("a bundle unpacks under %r" % leaf, str(e)[:200])
    for leaf in ("..", "../evil", "/etc", ".ssh", "a b", "x" * 101):
        man = bundle._manifest_for("video", leaf, donor_lang, "en", None)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(bundle.MANIFEST, json.dumps(man))
            z.writestr("x/video.json", "{}")
        with tempfile.TemporaryDirectory() as into:
            try:
                bundle.install(buf.getvalue(), root=into)
                bad("a bundle naming %r is refused" % leaf, "it was installed")
            except bundle.BundleError:
                stray = [p for p in os.listdir(into)]
                check(not stray, "a bundle naming %r is refused and writes "
                                 "nothing" % leaf, repr(stray))


@test("a video: checked, shown, taken out as a file and brought back")
def _(t):
    W.use(t)
    test_videos()
