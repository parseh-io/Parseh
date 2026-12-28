# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PAGE OF A BOOK'S OR A VIDEO'S LIST OF NAMES (a0.8.7; the owner, 2026-12-26: "Do also create the page for the
list of names").  The list and its edits are lib/booknames.py's; this is its page and its doors.

    /names/book/<folder>[/<sub>]/<slug>/   the page of a book's names (its path under /books/)
    /names/video/<id>/                     the page of a video's names
    /names/api/list     GET   ?book=/books/<folder>/<slug> | ?video=<id>  -> booknames.listing
    /names/api/change   POST  {book | video, do: add | off | back | spell, name, shown?} -> the list as it now is
    /names/api/again    POST  {book | video, name, start?: true}
                              without start: how long glossing again the glossed passages that hold the word would
                              take here (glossjob.estimate), nothing written; with start: the job (glossjob.start,
                              a re-gloss of those passages alone, which asks before it replaces a gloss).  The page
                              follows it through the book's or the video's own gloss-job doors.

One page for every way it is opened: a computer's browser, another device's browser, the app.  An edit is open to
every device let in, as a book's other own pages are; the app writes its own copy of the book and sync carries it
to the computer.  A device glosses nothing itself: there the page says where glossing again is done.
"""
import html
import json
import os
import re

import booknames
import glossjob
import jobplace
import network

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = {"/names/names.js": ("names.js", "application/javascript; charset=utf-8"),
          "/names/names.css": ("names.css", "text/css; charset=utf-8")}
PAGE = re.compile(r"^/names/(?:book(/(?:[^/]+/){1,2}[^/]+)|video/([^/]+))/$")


def handles(path):
    return path in STATIC or bool(PAGE.match(path)) or path.startswith("/names/api/")


def _app():
    try:
        import appmode
        return appmode.on()
    except Exception:           # noqa: BLE001
        return False


def _q(h):
    import urllib.parse
    return {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query).items()}


def _body(h):
    try:
        d = h._json_body()
    except ValueError:
        d = {}
    return d if isinstance(d, dict) else {}


def _where(args, book_dir, video_dir):
    """(surface, its folder, its path for the page) from {book: "/books/..."} or {video: id}, or None."""
    b, v = args.get("book"), args.get("video")
    if isinstance(b, str) and b.startswith("/books/"):
        d = book_dir(b.rstrip("/"))
        return ("book", d, b.rstrip("/")) if d else None
    if isinstance(v, str) and v:
        d = video_dir(v)
        return ("video", d, v) if d else None
    return None


def _title(surface, where):
    try:
        if surface == "book":
            with open(os.path.join(where, "book.json"), encoding="utf-8") as f:
                m = json.load(f)
            return m.get("title") or os.path.basename(where), m.get("title_en") or ""
        with open(os.path.join(where, "video.json"), encoding="utf-8") as f:
            m = json.load(f)
        return m.get("title") or os.path.basename(where), ""
    except (OSError, ValueError):
        return os.path.basename(where), ""


def route(h, method, path, book_dir, video_dir):
    if path in STATIC:
        name, ctype = STATIC[path]
        with open(os.path.join(HERE, name), "rb") as fh:
            return h.send_bytes(fh.read(), ctype)
    m = PAGE.match(path)
    if m:
        if method != "GET":
            return h._method_not_allowed()
        args = {"book": "/books" + m.group(1)} if m.group(1) else {"video": m.group(2)}
        got = _where(args, book_dir, video_dir)
        if not got:
            return h._not_found("no such book or video")
        return h.send_html(page(*got))
    what = path[len("/names/api/"):]
    args = _q(h) if method == "GET" else _body(h)
    got = _where(args, book_dir, video_dir)
    if not got:
        return h.send_json({"ok": False, "error": "no such book or video"}, 404)
    surface, where, _ = got
    try:
        if what == "list" and method == "GET":
            return h.send_json(booknames.listing(surface, where))
        if method != "POST":
            return h._method_not_allowed()
        if what == "change":
            return h.send_json(booknames.change(surface, where, str(args.get("do") or ""), args.get("name"),
                                                args.get("shown")))
        if what == "again":
            return _again(h, surface, where, args)
    except (booknames.Refused, glossjob.Refused) as e:
        return h.send_json({"ok": False, "error": str(e)}, 400)
    return h._not_found("no such door")


def _again(h, surface, where, args):
    if _app():
        return h.send_json({"ok": False, "device": True,
                            "error": "This device glosses nothing itself: a computer of yours does"}, 409)
    first, last, keys = booknames.passages_holding(surface, where, args.get("name"))
    if not keys:
        return h.send_json({"ok": False, "error": "No glossed passage holds this word"}, 400)
    st = glossjob.state(surface, where)
    if st and st.get("state") in ("running", "waiting"):
        return h.send_json({"ok": False, "busy": True,
                            "error": "Parseh is glossing here already: wait for it, or stop it"}, 409)
    if not args.get("start"):
        est = glossjob.estimate(surface, where, first, last, "regloss", only=keys)
        # passages scattered through the book are no stretch, and a `gloss` job is one: these are glossed here, and where
        # another computer might have been expected the page says so (a0.8.8, docs/sync.md "Where a job runs")
        est["say"] = jobplace.for_viewer(est.get("say"), h._where() != network.SELF)
        if jobplace.here_said():
            est["say"] += " These passages can only be glossed on %s: only a whole stretch can go to a paired computer." % (
                jobplace.on_said([jobplace.mine()]))
        return h.send_json(dict(est, ok=True, passages=len(keys)))
    tid = glossjob.start(surface, where, first, last, "regloss", only=keys)
    return h.send_json({"ok": True, "task": tid, "job": glossjob.state(surface, where), "on": jobplace.here_said()})


def page(surface, where, at):
    import mobile
    title, title_en = _title(surface, where)
    code, gloss, variety = glossjob.language_of(surface, where)
    import languages
    L = languages.get_or_default(code)
    cfg = {"surface": surface, "book": at if surface == "book" else None, "video": at if surface == "video" else None,
           "title": title, "title_en": title_en, "code": code, "dir": L.dir, "lang_name": L.name, "app": _app(),
           # the way back, for the page's own link and for the app's Back (parseh-up, lib/appbridge.js)
           "back": (at + "/reader/") if surface == "book" else ("/youtube/v/%s/" % at)}
    return """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="parseh-up" content="%(up)s">
<title>Names &mdash; %(title)s &mdash; Parseh</title>
%(head)s
<link rel="stylesheet" href="/lib/parseh.css">
<link rel="stylesheet" href="/lib/langs.css">
<link rel="stylesheet" href="/lib/mobile.css">
<link rel="stylesheet" href="/names/names.css">
<script src="/lib/parseh.js"></script>
</head><body class="nm-page">
%(bar)s
<main class="nm-main" id="nm">
  <noscript><p>The list of names needs JavaScript.</p></noscript>
</main>
<script>window.NAMES = %(cfg)s;</script>
<script src="/names/names.js"></script>
</body></html>
""" % {"title": _esc(title), "up": html.escape(cfg["back"]), "head": mobile.app_head(), "bar": mobile.bar("Names"),
       "cfg": json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")}


def _esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
