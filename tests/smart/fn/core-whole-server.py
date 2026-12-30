# SPDX-License-Identifier: GPL-3.0-or-later
"""Every door of the server.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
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
from whole import _removable, bad, check, FIX, fixture_books, run, skip, YT, YT_LIB


def _get_ok(port, path, what):
    """GET one path and check it answered at all."""
    try:
        c = W.Conn("127.0.0.1", port, timeout=20)
        c.request("GET", path)
        r = c.getresponse()
        r.read()
        check(r.status == 200, "GET %s -> %s" % (path, what), str(r.status))
    except Exception as e:
        bad("GET %s" % path, repr(e))


def _get_refused(port, path, why):
    """GET one path and check it was refused, with a sentence."""
    try:
        c = W.Conn("127.0.0.1", port, timeout=20)
        c.request("GET", path)
        r = c.getresponse()
        body = r.read().decode("utf-8", "replace")
        check(r.status == 404 and "never built" in body,
              "GET %s -> refused (%s)" % (path, why), "%d %s" % (r.status, body[:160]))
    except Exception as e:
        bad("GET %s" % path, repr(e))


def _post_json(port, path, body, what, want=200):
    """POST one JSON body and check the route answered as it should.

    `want` is the status expected: 200 means the route did the thing and
    said so, anything else means it refused, and a refusal has to be the
    refusal it intended rather than a traceback with a number on it -- so
    an `ok` in the body is required for 200 and forbidden otherwise.
    """
    try:
        c = W.Conn("127.0.0.1", port, timeout=20)
        data = json.dumps(body).encode("utf-8")
        c.request("POST", path, data, {"Content-Type": "application/json",
                                       "Content-Length": str(len(data))})
        r = c.getresponse()
        j = json.loads(r.read().decode("utf-8"))
        check(r.status == want and bool(j.get("ok")) == (want == 200),
              "POST %s -> %s answers" % (path, what),
              "%d %s" % (r.status, json.dumps(j)[:300]))
        return j
    except Exception as e:
        bad("POST %s" % path, repr(e))
        return {}


def _one_answer(port, method, path, raw, ctype="application/json"):
    """One request on a raw keep-alive socket: (status, body, whatever bytes
    came after the answer).  Only a raw socket can see a second answer to one
    request: http.client reads each response through a buffer of its own and
    drops what follows it."""
    return W.on_the_wire(method, path, raw, ctype)


def _trash_path(j):
    """Where a delete route says it put a book or a video, or "" when it says
    nothing -- which must never become the repository root."""
    t = (j or {}).get("trash")
    return os.path.join(W.TREE, t) if isinstance(t, str) and t.strip() else ""


def test_server():
    port = W.PORT                               # the door's (tests/smart/door.py): serve.Handler asked in memory
    try:
        studio = W.studio()
        import languages
        doc_ids = [d["id"] for d in studio.store.list_docs()]
        pages = ["/", "/__hub/counts", "/lib/langs.css", "/lib/parseh.css", "/lib/mobile.css", "/lib/parseh.js", "/lib/llm.js", "/lib/llmrow.js", "/lib/decomposition.js", "/lib/decomposition.css",
                 "/settings/reading-help/", "/lib/fonts/NotoNaskhArabic.woff2",
                 "/books/", "/books/add/",
                 "/youtube/", "/youtube/add/",
                 "/studio/", "/studio/static/langs.css", "/studio/api/docs", "/studio/prompt", "/studio/new",
                 # the exercise decks: read-only, like everything in this sweep
                 # (neither creates exercises/ nor writes into it)
                 "/exercises/", "/exercises/api/decks",
                 "/anki/decks", "/anki/decks?lang=zz",
                 # the way in, kept: the one list saying what the installed app
                 # is made of (lib/offline.shell, read by lib/sw.js at install).
                 # Walked here because an app whose own shell answers 404 stalls
                 # on its splash and nothing else in this sweep would say so.
                 "/__shell",
                 "/anki/sync/"] \
                + ["/anki/decks?lang=%s" % c for c in languages.CODES] \
                + ["/studio/doc/%s" % i for i in doc_ids] \
                + ["/studio/doc/%s/edit" % i for i in doc_ids]
        # the pages that need a book or a video are asked for only when there
        # is one to ask about: both shelves ship empty
        import books as shelf
        import ytpages
        for b in shelf.all_books(W.SHELF):
            if os.path.isdir(b.reader_dir):
                pages.append("/books/%s/reader/" % b.rel_from_books())
        for v in sorted(glob.glob(os.path.join(W.VIDEOS, "*", "*", "video.json")))[:1]:
            meta = json.load(open(v, encoding="utf-8"))
            vid = os.path.basename(os.path.dirname(v))
            folder = os.path.basename(os.path.dirname(os.path.dirname(v)))
            pages += ["/youtube/v/%s/" % vid,
                      "/youtube/videos/%s/%s/annotations.json" % (folder, vid)]
            if meta.get("channel"):
                pages.append("/youtube/c/%s/" % ytpages.channel_slug(meta["channel"]))
        for p in pages:
            try:
                c = W.Conn("127.0.0.1", port, timeout=10)
                c.request("GET", p)
                r = c.getresponse()
                body = r.read()
                check(r.status == 200, "GET %s -> %d" % (p, r.status))
                if p == "/":
                    hub_shell = body.decode("utf-8")
                    check(b'href="/exercises/"' in body, "the hub has a door to the exercise decks")
                    check(b'<template data-hub-count="row"></template>' in body,
                          "the chip row has its place before the counts arrive")
                    check(b"/guide.pdf" not in body and b'href="/guide/"' in body
                          and b"serve.sh" not in body,
                          "its guide button opens /guide/, and nothing on it asks for a terminal")
                    # docs/mobile.md: the one page carries both layouts and
                    # the switch between them, in each layout's bar
                    check(body.count(b'data-parseh-mode="mobile"') == 2
                          and b'data-layout="mobile"' in body and b"data-mobile-page" in body
                          and b'href="/lib/mobile.css"' in body,
                          "the hub has its mobile layout and the Browser | Mobile switch")
                if p == "/__hub/counts":
                    from hubcounts import filled
                    counts = json.loads(body.decode("utf-8"))
                    hub = filled(hub_shell, counts)
                    check('class="parseh-langs"' in hub and 'class="parseh-langs m-langs"' in hub,
                          "both hub layouts have the chip row")
                    for kind in ("books", "videos", "docs", "decks"):
                        check(re.search(r'data-count-kind="%s" data-counts="' % kind, hub),
                              "the %s door carries its per-language counts" % kind)
                    check(not re.search(r'class="tag" data-lang="[a-z-]+">[A-Z][a-z]+:', hub),
                          "no door lists a tag per language beside its count")
                    dictionary = re.search(r'<a class="door wide" href="/settings/reading-help/">.*?</a>', hub, re.S)
                    check(dictionary and '<span class="tag' in counts["dicttags"] and
                          counts["dicttags"] in dictionary.group(0), "the reading-help door shows its dictionary count")
                if p == "/__shell":
                    j = json.loads(body.decode("utf-8"))
                    check(j.get("ok") is True and j.get("pages") and j.get("files"),
                          "/__shell says what the app is made of: %d pages, %d apis, %d files"
                          % (len(j.get("pages") or []), len(j.get("apis") or []),
                             len(j.get("files") or [])), json.dumps(j)[:200])
                    check("/?mode=mobile" in (j.get("pages") or [])
                          and "/" in (j.get("pages") or []),
                          "the hub at both its addresses, the app's start address among them")
                if p == "/exercises/api/decks":
                    j = json.loads(body.decode("utf-8"))
                    check(j.get("ok") is True and isinstance(j.get("decks"), list),
                          "/exercises/api/decks answers ok with a list (%d decks)"
                          % len(j.get("decks") or []), json.dumps(j)[:200])
                if p == "/studio/api/docs":
                    j = json.loads(body.decode("utf-8"))
                    if j["docs"]:
                        check(all(d.get("target") for d in j["docs"]),
                              "/studio/api/docs items carry target (%d of them)" % len(j["docs"]))
                    else:
                        skip("the library is empty: no document or editor page was asked for")
            except Exception as e:
                bad("GET %s" % p, repr(e))
        # a Japanese card preview through the shared store
        card = {"card": {"lang": "ja", "kind": "vocab", "fa": "漢字", "kana": "かんじ", "tr": "kanji",
                         "en": "kanji", "context": "漢字を書く", "notes": "", "bidirectional": True,
                         "tags": ["japanese-youtube"], "source": {"label": "smoke", "url": ""}},
                "night": False}
        try:
            c = W.Conn("127.0.0.1", port, timeout=10)
            body = json.dumps(card).encode("utf-8")
            c.request("POST", "/anki/preview", body, {"Content-Type": "application/json",
                                                     "Content-Length": str(len(body))})
            r = c.getresponse()
            j = json.loads(r.read().decode("utf-8"))
            check(r.status == 200 and j.get("ok") and "かんじ" in j.get("html", ""),
                  "POST /anki/preview renders a Japanese card with its kana", json.dumps(j)[:300])
        except Exception as e:
            bad("POST /anki/preview", repr(e))
        # a Japanese studio preview
        try:
            c = W.Conn("127.0.0.1", port, timeout=10)
            body = json.dumps({"markdown": "---\ntitle: t\ntarget: ja\n---\n\n## 早い | はやい | hayai | etym | = *fast*\n\n"
                               "[早い]{kana:はやい translit:hayai} = *fast*.\n\n[\n春の夜⏎\n月が出る\n]{tl vertical}\n"}).encode("utf-8")
            c.request("POST", "/studio/api/preview", body, {"Content-Type": "application/json",
                                                           "Content-Length": str(len(body))})
            r = c.getresponse()
            j = json.loads(r.read().decode("utf-8"))
            h = (j.get("doc") or {}).get("html", "")
            check(r.status == 200 and j.get("ok") and "voce-kana" in h and "tl-vertical" in h,
                  "POST /studio/api/preview renders a Japanese lemma and a vertical block", json.dumps(j)[:300])
        except Exception as e:
            bad("POST /studio/api/preview", repr(e))

        # Downloading the documents the library shows, with none named: a
        # refusal in words, not a traceback and not an empty zip.
        _post_json(port, "/studio/api/download", {},
                   "the studio's download of the shown documents, with no ids", want=400)
        # The exercise decks' refusals, through serve.py's mount.  None of
        # them writes: an unknown deck is refused before its lock is taken,
        # and a body that is not a zip before exercises/ is looked at.
        nodeck = "/exercises/api/decks/%s/no-such-deck-smoke" % languages.get("fa").folder
        _post_json(port, nodeck + "/review", {"item": "000000000000", "rating": "good"},
                   "reviewing in a deck that is not there", want=404)
        _post_json(port, "/exercises/api/import", {},
                   "importing something that is not a deck export", want=400)
        # A picture uploaded into a deck: a body that is not a picture is
        # refused before the deck is looked at.  "+ Deck" from notes that are
        # on no shelf: refused before anything is read.  Neither writes --
        # the store's tree is the same afterwards.
        import urllib.parse
        store_root = W.EXERCISES

        def store_tree():
            seen = set()
            for dirpath, dirnames, filenames in os.walk(store_root):
                for n in dirnames + filenames:
                    seen.add(os.path.relpath(os.path.join(dirpath, n), store_root))
            return seen
        before = store_tree()
        try:
            status, body, extra = _one_answer(port, "POST", nodeck + "/images?name=smoke.png",
                                              b"not a picture", "application/octet-stream")
            j = json.loads(body.decode("utf-8"))
            check(status == 400 and j.get("ok") is False and bool(j.get("error")) and not extra,
                  "POST a deck picture whose body is not a picture -> one answer: 400, ok false",
                  "%d %s, then %r" % (status, json.dumps(j)[:160], extra[:120]))
        except Exception as e:
            bad("POST %s/images" % nodeck, repr(e))
        copy = {"doc_id": "no-such-note-smoke", "ordinal": 1, "subtype": "flashcard"}
        _post_json(port, nodeck + "/copy",
                   dict(copy, source="/books/%s/no-such-book-smoke/notes" % languages.get("fa").folder),
                   "copying from notes that are on no shelf", want=400)
        # a prefix that IS some content's notes gets past that gate (serve.py
        # registered the lookup), and is refused for the deck that is missing
        shelved = ["/books/%s/notes" % urllib.parse.quote(b.rel_from_books())
                   for b in shelf.all_books(W.SHELF)][:1]
        shelved += ["/youtube/v/%s/notes" % os.path.basename(os.path.dirname(v))
                    for v in sorted(glob.glob(os.path.join(W.VIDEOS, "*", "*", "video.json")))][:1]
        for prefix in shelved:
            _post_json(port, nodeck + "/copy", dict(copy, source=prefix),
                       "copying from the notes at %s: they are found, the deck is not" % prefix,
                       want=404)
        if not shelved:
            skip("no book or video on the shelves: serve.py's notes lookup was not asked about")
        after = store_tree()
        check(after == before, "the deck refusals wrote nothing into exercises/",
              repr(sorted(after ^ before))[:300])
        # One answer per request, whatever the body: serve.py's own
        # _json_body answers an unusable body by itself, and a deck route
        # that went on after it would write a second answer into the
        # keep-alive connection -- which the NEXT request on it would read.
        # All refused before anything is written.
        for raw in (b"[]", b"", b"{nope"):
            try:
                status, body, extra = _one_answer(port, "POST", "/exercises/api/decks", raw)
                j = json.loads(body.decode("utf-8"))
                check(status == 400 and j.get("ok") is False and not extra,
                      "POST /exercises/api/decks with the body %r -> one answer: 400, ok false" % raw,
                      "%d %s, then %r" % (status, json.dumps(j)[:160], extra[:120]))
            except Exception as e:
                bad("POST /exercises/api/decks with the body %r" % raw, repr(e))
        try:
            c = W.Conn("127.0.0.1", port, timeout=10)
            c.request("GET", "/exercises/deck/%s/no-such-deck-smoke" % languages.get("fa").folder)
            r = c.getresponse()
            body = r.read().decode("utf-8", "replace")
            check(r.status == 404 and "/studio/static/app.css" in body,
                  "GET a deck page that is not there -> the studio's 404 page",
                  "%d %s" % (r.status, body[:160]))
            c = W.Conn("127.0.0.1", port, timeout=10)
            c.request("GET", "/exercises")
            r = c.getresponse()
            r.read()
            check(r.status in (301, 302) and r.getheader("Location") == "/exercises/",
                  "GET /exercises redirects to /exercises/", str(r.status))
        except Exception as e:
            bad("GET /exercises/deck/...", repr(e))

        # The divide routes over HTTP.  Only `preview`, which writes nothing
        # -- what the operations themselves do is proved in test_divide,
        # against copies -- but the route has to be reachable, and the gate
        # that decides which POSTs reach a reader at all is a separate list
        # from the one that answers them.  A fixture is parked for the
        # seconds it takes, exactly as the player pages are given one.
        parked = []
        try:
            fb = next(iter(fixture_books()), None)
            if fb is not None:
                dst = os.path.join(W.SHELF, fb.lang.folder, fb.slug)
                if not os.path.exists(dst):
                    shutil.copytree(fb.dir, dst, ignore=shutil.ignore_patterns(
                        "reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
                    parked.append(dst)
                    _post_json(port, "/books/%s/%s/reader/__divide/chunk"
                               % (fb.lang.folder, fb.slug),
                               {"action": "preview", "index": 0},
                               "the reader's divide route")
                    # --- MORE TEXT ONTO THE END OF IT.  Addressed by the
                    # book's own path, the way __delete is, so no slug ever
                    # travels in a body.
                    import draft as _draft
                    where = "/books/%s/%s/__append" % (fb.lang.folder, fb.slug)
                    had = _draft.chapters_of(dst)
                    j = _post_json(port, where,
                                   {"text": "Alef bet gim.\n\nDal he vav.",
                                    "how": "sentence", "chapter": "new"},
                                   "the route that adds text to a book")
                    check((j or {}).get("chapter") == had[-1] + 1
                          and (j or {}).get("paragraphs") == 2,
                          "which lands as the next chapter, with the counts of "
                          "what was added", json.dumps(j)[:200])
                    check(os.path.isfile(os.path.join(
                              dst, "ch%d.tex" % ((j or {}).get("chapter") or 0))),
                          "and the chapter is on disk")
                    check("\\input{ch%d.tex}" % ((j or {}).get("chapter") or 0)
                          in open(os.path.join(dst, "main.tex"),
                                  encoding="utf-8").read(),
                          "and named in main.tex, which is the only place the "
                          "reading order is written down")
                    j = _post_json(port, where,
                                   {"text": "Zayin het tet.", "chapter": "last"},
                                   "and onto the end of the last chapter")
                    check((j or {}).get("where") == "last"
                          and _draft.chapters_of(dst) == had + [had[-1] + 1],
                          "which makes no new chapter",
                          json.dumps(j)[:160])
                    _post_json(port, where, {"text": "x", "chapter": "sideways"},
                               "a place to put it that does not exist",
                               want=400)
                    _post_json(port, "/books/%s/no-such-book/__append"
                               % fb.lang.folder, {"text": "x"},
                               "adding to a book that is not there", want=404)
                    c = W.Conn("127.0.0.1", port, timeout=20)
                    c.request("GET", where)
                    st = c.getresponse()
                    st.read()
                    check(st.status == 405,
                          "and the append route is POST and nothing else",
                          "GET -> %d" % st.status)
                    # --- THE BOOK'S OWN METADATA: title, author, the library
                    # card's blurb -- book.json, not a chunk.  Four of the
                    # fields are ALSO main.tex's own \newcommand lines
                    # (bookmeta's docstring says why), so the edit is
                    # checked against both files, and a value that would
                    # break main.tex refuses the whole edit rather than
                    # writing book.json alone and leaving the two apart.
                    where_meta = "/books/%s/%s/reader/__edit/meta" % (fb.lang.folder, fb.slug)
                    main_before = open(os.path.join(dst, "main.tex"),
                                       encoding="utf-8").read()
                    j = _post_json(port, where_meta,
                                   {"fields": {"title_latin": "A smoke-tested title",
                                               "blurb": "written by the smoke test"}},
                                   "the book's metadata edit route")
                    check((j or {}).get("meta", {}).get("title_latin")
                          == "A smoke-tested title"
                          and (j or {}).get("meta", {}).get("blurb")
                          == "written by the smoke test",
                          "which rewrites book.json", json.dumps(j)[:200])
                    main_after = open(os.path.join(dst, "main.tex"),
                                      encoding="utf-8").read()
                    check("\\newcommand{\\BookTitleLatin}{A smoke-tested title}"
                          in main_after and main_after != main_before,
                          "and main.tex's own \\newcommand line along with it")
                    _post_json(port, where_meta, {"fields": {"title": "bad & title"}},
                               "a title main.tex cannot hold", want=400)
                    _post_json(port, where_meta, {"fields": {"slug": "nope"}},
                               "a field that is not book.json's to edit", want=400)
                    # "reorders" (kanbun): a switch, true or absent, so a
                    # text read out of its written order is marked from the
                    # reader and not by hand
                    bj = os.path.join(dst, "book.json")
                    _post_json(port, where_meta, {"fields": {"reorders": True}},
                               "marking the book as read out of its written order")
                    check(json.load(open(bj, encoding="utf-8")).get("reorders") is True,
                          "which writes \"reorders\": true into book.json")
                    _post_json(port, where_meta, {"fields": {"reorders": False}},
                               "and unmarking it")
                    check("reorders" not in json.load(open(bj, encoding="utf-8")),
                          "which takes the key out again rather than write false")
                    _post_json(port, where_meta, {"fields": {"reorders": "yes"}},
                               "a reorders that is not true or false", want=400)
                    # the studio, mounted over this book's own markdown/
                    base = "/books/%s/%s/notes" % (fb.lang.folder, fb.slug)
                    j = _post_json(port, base + "/api/marks",
                                   {"side": "after", "kind": "sub",
                                    "at": "1.1-x", "target": fb.lang.code},
                                   "a note written into a seam")
                    nid = (j.get("note") or {}).get("id") or ""
                    for path, what in (
                            (base + "/api/marks", "the marks a page draws"),
                            (base + "/doc/" + nid, "the studio's own page for a note"),
                            (base + "/doc/" + nid + "/edit", "the studio's own editor")):
                        _get_ok(port, path, what)
                    # WHAT THE HOVER CARD SHOWS comes down with the marks:
                    # each note's first lines as plain text, its front
                    # matter and its anchor left out -- both readers put it
                    # in with textContent and ask the server nothing more
                    try:
                        c = W.Conn("127.0.0.1", port, timeout=20)
                        c.request("GET", base + "/api/marks")
                        marks = json.loads(c.getresponse().read().decode("utf-8"))
                        mine = next((n for n in marks.get("notes") or []
                                     if n.get("id") == nid), {})
                        ex = mine.get("excerpt")
                        check(isinstance(ex, str) and ex.startswith("Written by hand")
                              and "anchor" not in ex and "title:" not in ex,
                              "GET %s/api/marks carries each note's excerpt, and "
                              "no front matter in it" % base, repr(ex))
                    except Exception as e:
                        bad("GET %s/api/marks" % base, repr(e))
                    # and the three doors a note does not have
                    for path in (base + "/pdf/" + nid,
                                 base + "/download/" + nid + "/tex",
                                 base + "/download/" + nid + "/pdf"):
                        _get_refused(port, path, "a note is never built")
                    _get_ok(port, base + "/download/" + nid + "/md",
                            "a note comes away as its own markdown")
                    # Every route the studio has is served under this prefix,
                    # so every route has to be asked WHICH library it is in.
                    # Two read the module global instead and answered about
                    # the studio's own: the Backup button on a book's notes
                    # page zipped the studio's library and none of the notes,
                    # and the status line named the studio's path beside the
                    # notes' own count.
                    try:
                        c = W.Conn("127.0.0.1", port, timeout=20)
                        c.request("GET", base + "/api/export")
                        r = c.getresponse()
                        blob = r.read()
                        with zipfile.ZipFile(io.BytesIO(blob)) as z:
                            names = z.namelist()
                        mine = [n for n in names if nid in n]
                        check(r.status == 200 and mine and
                              not [n for n in names if "studio" in n],
                              "the notes' own backup holds the notes",
                              "%d %s" % (r.status, names[:6]))
                    except Exception as e:
                        bad("GET %s/api/export" % base, repr(e))
                    try:
                        c = W.Conn("127.0.0.1", port, timeout=20)
                        c.request("GET", base + "/api/status")
                        r = c.getresponse()
                        st = json.loads(r.read().decode("utf-8"))
                        check(st.get("library", "").replace("\\", "/")
                              .endswith("/%s/%s/markdown" % (fb.lang.folder, fb.slug)),
                              "the notes' status names the notes' own library",
                              json.dumps(st)[:220])
                    except Exception as e:
                        bad("GET %s/api/status" % base, repr(e))
                    _get_ok(port, "/studio/api/export",
                            "and the studio's own backup still answers")
                    # and then take it off the shelf, which is the last
                    # thing anyone does to a book, so it goes last here
                    j = _post_json(port, "/books/%s/%s/__delete"
                                   % (fb.lang.folder, fb.slug), {},
                                   "the route that takes a book off the shelf")
                    gone = _trash_path(j)
                    check(not os.path.exists(dst) and os.path.isdir(gone),
                          "the book is off the shelf and in the trash, whole",
                          json.dumps(j)[:200])
                    check(os.path.isfile(os.path.join(gone, "book.json")),
                          "with its book.json still in it: nothing was deleted")
                    if gone:
                        parked.append(gone)
            fv = next(iter(sorted(glob.glob(os.path.join(
                FIX, "videos", "*", "*", "video.json")))), None)
            if fv is not None:
                meta = json.load(open(fv, encoding="utf-8"))
                L = languages.get_or_default(meta.get("language"))
                vid = os.path.basename(os.path.dirname(fv))
                dst = os.path.join(W.VIDEOS, L.folder, vid)
                if not os.path.exists(dst):
                    shutil.copytree(os.path.dirname(fv), dst)
                    parked.append(dst)
                    ann = json.load(open(os.path.join(dst, "annotations.json"),
                                         encoding="utf-8"))
                    si = next((i for i, sg in enumerate(ann["segments"])
                               if sg.get("chunks")), 0)
                    _post_json(port, "/youtube/api/divide",
                               {"action": "preview", "video": vid,
                                "segment": si, "chunk": 0},
                               "the player's divide route")
                    # --- THE NOTE a model leaves on a phrase is the person's to
                    # edit: written through the ✎ form's own route, answered with
                    # the chunk as it now stands, and taken off by an empty box
                    where_ann = os.path.join(dst, "annotations.json")
                    edit = {"video": vid, "segment": si, "chunk": 0}
                    j = _post_json(port, "/youtube/api/edit",
                                   dict(edit, fields={"note": "  an aside of mine  "}),
                                   "the player's edit route, a note written")
                    on_disk = json.load(open(where_ann, encoding="utf-8")
                                        )["segments"][si]["chunks"][0].get("note")
                    check((j.get("chunk_now") or {}).get("note") == "an aside of mine"
                          == on_disk,
                          "which answers with the note trimmed, and the file says "
                          "the same", repr((j.get("chunk_now"), on_disk)))
                    _post_json(port, "/youtube/api/edit",
                               dict(edit, fields={"note": ""}),
                               "and an emptied box")
                    check("note" not in json.load(open(where_ann, encoding="utf-8")
                                                  )["segments"][si]["chunks"][0],
                          "which takes the key out of the file")
                    _post_json(port, "/youtube/api/edit",
                               dict(edit, fields={"plain": True}),
                               "a page setting plain, which stays the author's",
                               want=400)
                    # --- MOVING TEXT BETWEEN LINES (a0.5.8): the words after a phrase go
                    # to the front of the next line in annotations.json and
                    # transcript.txt together, the checker still ends with no
                    # error, the same route takes it back exactly, and a page
                    # that is out of date is refused by name (409)
                    segs_now = json.load(open(where_ann, encoding="utf-8"))["segments"]
                    pair = next((i for i in range(len(segs_now) - 1)
                                 if len(segs_now[i].get("chunks") or []) > 1
                                 and segs_now[i + 1].get("chunks")
                                 and not segs_now[i + 1].get("chapter")), None)
                    if pair is not None:
                        kept = open(where_ann, encoding="utf-8").read()
                        move = {"video": vid, "action": "move", "seg": pair, "edge": "end", "chunk": 0}
                        j = _post_json(port, "/youtube/api/reflow",
                                       dict(move, expect={"text": "not what the page shows"}),
                                       "the move-text route, for a page out of date", want=409)
                        check(kept == open(where_ann, encoding="utf-8").read(),
                              "which wrote nothing")
                        j = _post_json(port, "/youtube/api/reflow", move,
                                       "the move-text route, the end of a line sent down")
                        after = json.load(open(where_ann, encoding="utf-8"))["segments"]
                        check(len(after[pair]["chunks"]) == 1
                              and after[pair + 1]["text"] == j["segments"][1]["text"]
                              and j["segments"][1]["text"].endswith(segs_now[pair + 1]["text"]),
                              "which moved the phrases to the front of the next line",
                              json.dumps(j)[:200])
                        rc, out = run([sys.executable, os.path.join(YT_LIB, "check_annotations.py"), dst], cwd=YT)
                        check(rc == 0 and "0 error(s)" in out,
                              "and the checker still finds no error in the video", out[-300:])
                        _post_json(port, "/youtube/api/reflow",
                                   {"video": vid, "action": "restore", "pair": j["pair"],
                                    "expect": j["segments"], "to": j["before"]},
                                   "and the same route taking it back")
                        check(kept == open(where_ann, encoding="utf-8").read(),
                              "after which annotations.json is what it was, byte for byte")
                        _post_json(port, "/youtube/api/reflow", dict(move, seg="x"),
                                   "the move-text route, a line that is not a number", want=400)
                        j = _post_json(port, "/youtube/api/reflow", {"video": vid, "action": "marks"},
                                       "the move-text route, the pauses of the word times (a0.6.3)")
                        check(isinstance(j.get("words"), bool) and j.get("pause") == 0.65
                              and (not j["words"] or len(j["lines"]) == len(after)),
                              "which says whether the video has word times, and the pause it reads",
                              json.dumps(j)[:200])
                    # --- THE VIDEO'S OWN METADATA: title, channel, level,
                    # blurb -- video.json, not a chunk.  The concrete case
                    # this route exists for: api_add's YouTube lookup got
                    # the title or the channel wrong (ytpages.edit_meta's
                    # docstring says so), and there was no way to fix it
                    # short of hand-editing the file.  Unlike a book there
                    # is nothing to rebuild, so the answer is checked
                    # straight against the file the route just wrote.
                    j = _post_json(port, "/youtube/api/editmeta",
                                   {"video": vid,
                                    "fields": {"title": "A smoke-tested title",
                                              "channel": "A smoke-tested channel"}},
                                   "the video's metadata edit route")
                    check((j or {}).get("meta", {}).get("title") == "A smoke-tested title"
                          and (j or {}).get("meta", {}).get("channel")
                          == "A smoke-tested channel",
                          "which rewrites video.json", json.dumps(j)[:200])
                    on_disk = json.load(open(os.path.join(dst, "video.json"),
                                             encoding="utf-8"))
                    check(on_disk.get("title") == "A smoke-tested title",
                          "and the file on disk agrees, with nothing to rebuild")
                    _post_json(port, "/youtube/api/editmeta",
                               {"video": vid, "fields": {"level": "expert"}},
                               "a level that is not one of the three", want=400)
                    _post_json(port, "/youtube/api/editmeta",
                               {"video": vid, "fields": {"url": "https://evil.example"}},
                               "a field that is not video.json's to edit", want=400)
                    # "reorders" (kanbun), which api_add never writes: marked
                    # from the player's sheet, true or absent
                    vj = os.path.join(dst, "video.json")
                    _post_json(port, "/youtube/api/editmeta",
                               {"video": vid, "fields": {"reorders": True}},
                               "marking the video as read out of its written order")
                    check(json.load(open(vj, encoding="utf-8")).get("reorders") is True,
                          "which writes \"reorders\": true into video.json")
                    _post_json(port, "/youtube/api/editmeta",
                               {"video": vid, "fields": {"reorders": False}},
                               "and unmarking it")
                    check("reorders" not in json.load(open(vj, encoding="utf-8")),
                          "which takes the key out again rather than write false")
                    _post_json(port, "/youtube/api/editmeta",
                               {"video": vid, "fields": {"reorders": 1}},
                               "a reorders that is not true or false", want=400)
                    j = _post_json(port, "/youtube/api/delete", {"video": vid},
                                   "the route that takes a video off the shelf")
                    gone = _trash_path(j)
                    check(not os.path.exists(dst) and os.path.isdir(gone),
                          "the video is off the shelf and in the trash, whole",
                          json.dumps(j)[:200])
                    check(os.path.isfile(os.path.join(gone, "video.json")),
                          "with its video.json still in it: nothing was deleted")
                    if gone:
                        parked.append(gone)
                    # and a video nobody has is not a 500: it answers that it is already gone (a0.8.5), so a card
                    # still drawn for it goes, in words
                    j = _post_json(port, "/youtube/api/delete",
                                   {"video": "nOtAvIdEoAtAll"},
                                   "asking to delete a video that is not there")
                    check(j.get("gone") and "already gone" in (j.get("said") or ""),
                          "it says the video was already gone", json.dumps(j)[:200])

            # --- A VERB, OFFERED AS A VERB, down the route the reader asks.
            # The book reader posts a chunk and its sentence to its own
            # __lookup, and the server hands every hit to lib/verbs on the
            # way back -- so a verb hit arrives carrying the \vb the sources
            # column puts into the vocabulary line.  Asked of the Persian
            # fixture's own verb chunks, parked for the seconds it takes: the
            # \vb that comes back must be for a verb the book itself glosses
            # in that chunk.
            import lookup as _lk
            import texparse as _T
            fab = next((b for b in fixture_books() if b.lang.code == "fa"), None)
            vdst = os.path.join(W.SHELF, fab.lang.folder, fab.slug) if fab else ""
            if fab is None:
                skip("no Persian fixture edition: the \\vb route is not asked")
            elif not _lk.available("fa"):
                skip("no dict/fa.db: the \\vb route is not asked")
            elif os.path.exists(vdst):
                skip("books/%s/%s is on the shelf already: the \\vb route is not "
                     "asked of it" % (fab.lang.folder, fab.slug))
            else:
                shutil.copytree(fab.dir, vdst, ignore=shutil.ignore_patterns(
                    "reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
                parked.append(vdst)
                key = lambda s: fab.lang.strip(s).replace("\u200c", "")
                found, asked = None, []
                for ch in _T.parse_book(fab.main, fab.lang):
                    for s in ch.subs:
                        for c in s.chunks:
                            want = {key(x) for x in re.findall(r"\\vb\{([^{}]*)\}", c.voc)}
                            if not want or found or len(asked) >= 8:
                                continue
                            body = json.dumps({"text": c.fa, "sentence": " ".join(
                                x.fa for x in s.chunks)}).encode("utf-8")
                            h = W.Conn("127.0.0.1", port, timeout=60)
                            h.request("POST", "/books/%s/%s/reader/__lookup"
                                      % (fab.lang.folder, fab.slug), body,
                                      {"Content-Type": "application/json",
                                       "Content-Length": str(len(body))})
                            j = json.loads(h.getresponse().read().decode("utf-8"))
                            vbs = [x["vb"] for w in j.get("words") or []
                                   for x in w.get("hits") or [] if x.get("vb")]
                            asked.append("%s: %s" % (c.fa, [v.get("lemma") for v in vbs]))
                            found = next((v for v in vbs if key(v.get("lemma") or "") in want),
                                         None)
                check(found and found["tex"].startswith("\\vb{")
                      and found.get("plain") and found.get("line") is not None,
                      "POST __lookup on a Persian verb chunk and its sentence gives "
                      "the verb's hit its \\vb, the verb the book glosses there (%s)"
                      % ((found or {}).get("lemma") or "none"), "; ".join(asked)[:400])

            # --- A VIDEO THAT IS A FILE ON THIS MACHINE, made the way the
            # add page makes one: a path and a subtitle file, no YouTube.
            # The film is not decoded here -- that it plays is a thing for a
            # browser to say -- but that it is linked in, carried by the
            # download and left out on request is exactly what this route
            # and that button promise.
            with tempfile.TemporaryDirectory() as td:
                mp4 = os.path.join(td, "a lesson.mp4")
                blob = os.urandom(256 * 1024)
                with open(mp4, "wb") as f:
                    f.write(blob)
                srt = ("1\n00:00:06,000 --> 00:00:09,000\nسلام، ببخشید سیب چند است\n\n"
                       "2\n00:00:12,000 --> 00:00:15,000\nکیلویی سی هزار تومان\n")
                j = _post_json(port, "/youtube/api/local",
                               {"path": mp4, "transcript": srt, "lang": "fa",
                                "title": "a lesson"},
                               "the route that makes a video out of a film here")
                vid = (j or {}).get("id") or ""
                made = os.path.join(W.VIDEOS, "persian", vid)
                if vid:
                    parked.append(made)
                check(bool(vid) and os.path.isfile(os.path.join(made, "media.mp4")),
                      "a film on this machine becomes a video with the film "
                      "beside its transcript", json.dumps(j)[:200])
                check((j or {}).get("how") in ("linked", "copied"),
                      "linked where the filesystem allows it, copied where "
                      "not -- either way a real file", str((j or {}).get("how")))
                meta = json.load(open(os.path.join(made, "video.json"),
                                      encoding="utf-8")) if vid else {}
                check(meta.get("url") == "",
                      "and no address is invented for it: there is no YouTube "
                      "video at a local id", repr(meta.get("url")))
                for q, want in (("", True), ("?media=text", False)):
                    c = W.Conn("127.0.0.1", port, timeout=60)
                    c.request("GET", "/youtube/v/%s/__download%s" % (vid, q))
                    r = c.getresponse()
                    body = r.read()
                    z = zipfile.ZipFile(io.BytesIO(body))
                    got = any(n.endswith("media.mp4") for n in z.namelist())
                    check(r.status == 200 and got is want,
                          "the download carries the film%s"
                          % ("" if want else " only when asked to"),
                          "%d, %d kB, film=%s" % (r.status, len(body) // 1024, got))
                    if want:
                        check(z.read("%s/media.mp4" % vid) == blob,
                              "and it is the film itself, byte for byte")
                # and the player is told where the film is -- under
                # /youtube/videos/, the route that answers Range, which is
                # what lets a <video> seek at all
                page = ytpages.player_page(vid) if vid else ""
                cfg = json.loads(page.split("window.YTFRANK=", 1)[1]
                                 .split("</script>", 1)[0].strip().rstrip(";")) \
                    if "window.YTFRANK=" in page else {}
                check(cfg.get("media", "").endswith("/%s/media.mp4" % vid),
                      "and the player is told where its film is",
                      repr(cfg.get("media")))
                check(cfg.get("local") is True,
                      "and that it IS a film rather than an address")
                # A FILM THAT HAS BEEN MOVED AWAY.  `media` alone cannot say
                # what kind of video this is -- an absent film and a YouTube
                # video look the same from the page -- and without `local`
                # the reader was told to check their internet connection
                # about a file sitting on their own disk.
                os.unlink(os.path.join(made, "media.mp4"))
                page = ytpages.player_page(vid)
                cfg = json.loads(page.split("window.YTFRANK=", 1)[1]
                                 .split("</script>", 1)[0].strip().rstrip(";"))
                check(cfg.get("media") == "" and cfg.get("local") is True,
                      "a local video whose film is gone still says it is one, "
                      "so the page does not go asking YouTube for it",
                      json.dumps({k: cfg.get(k) for k in ("media", "local")}))
        finally:
            for d in parked:
                if not _removable(d):
                    bad("the server test's cleanup", "refused to delete %r: not a "
                        "book or a video on the shelves" % d)
                    continue
                shutil.rmtree(d, ignore_errors=True)
                up = os.path.dirname(d)
                # A W.SHELF THE TOOLBOX SHIPS STAYS PUT.  `youtube/videos/
                # <language>/` is tracked -- a .gitkeep sits in it -- and a
                # test that empties one must not then take the shelf away
                # too; the trash beside it is made on demand and may go.
                if os.path.basename(up) == ".trash":
                    try:
                        os.rmdir(up)
                    except OSError:
                        pass
    finally:
        check("Traceback" not in W.SAID, "no traceback in the server log", W.SAID[-1500:])


@test("every door of the server")
def _(t):
    W.use(t)
    with W.tools_here():
        test_server()
