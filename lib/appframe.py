# SPDX-License-Identifier: GPL-3.0-or-later
"""THE APP MODE'S FRAME, the server's side (a0.7.1, lane 2B; docs/app.md, docs/app-ui.md).

Everything here answers only in the app mode (lib/appmode.py); with it off, every function says "nothing to do"
and Parseh is a0.7.0 exactly.  The page's side is lib/appbridge.js.

* WHERE A PAGE MAY BE: `PAGES`, the mobile pages as paths (the twin of lib/appbridge.js's list and of
  lib/parseh.js's MOBILE_PAGES; tests/test_appframe.py holds the three together).  `gate(path, dest)` says what
  the server does with a page opened by address in the app mode: nothing (a mobile page, a file, the guide), a
  redirect to its mobile version (`/books/` -> `/m/books/`), the hub (the keep layer's pages and the install
  door, which the app has not), or the short page "not on this device" (`absent_page`).

  WHY THAT PAGE AND NOT A REDIRECT TO THE HUB OR A 404: an address reaches the WebView from a notification, the
  history or an old link a person kept; a redirect to the hub would land them somewhere they did not ask for
  with no word why, and a bare 404 reads as a broken app.  The page says, in the mobile look, that this part of
  Parseh is not on this device, and gives the way back.

* THE FAR END, NAMED: `partner()`, `far()`, `cannot(what)`, `elsewhere(what)`, `offline()` -- one place for the
  words about what is not on the device (decision 8 of docs/app-ui.md: "tap" and "hold", never "click" or
  "hover"; "the computer" becomes the paired computer's name, or what the device cannot do when there is none).
  The pages get the partner's name in the cookie `parseh_app_far` (`cookie_headers`).
"""

import os
import re
import urllib.parse

import appmode

FAR_COOKIE = "parseh_app_far"

# the mobile pages, as paths (see lib/appbridge.js, PAGES: the same strings, in the same order)
PAGES = [
    r'^/(index\.html)?$',
    r'^/books/(index\.html)?$',
    r'^/m/books/$',
    r'^/books/(?:[^/]+/){1,2}reader/(index\.html)?$',
    r'^/exercises/.*$',
    r'^/words/.*$',
    r'^/dictionary/.*$',
    r'^/texts/.*$',
    r'^/names/(?:book|video)/.*$',
    r'^/youtube/(index\.html)?$',
    r'^/youtube/c/[^/]+/?$',
    r'^/m/videos/(?:[^/]+/)?$',
    r'^/youtube/v/[^/]+/(index\.html)?$',
    r'^/studio/(doc/[^/]+/?)?$',
    r'^/studio/doc/[^/]+/edit$',
    r'^/(?:books/[^/]+(?:/[^/]+)?|youtube/v/[^/]+)/notes/doc/[^/]+/edit$',
    r'^/studio/prompt$',
    r'^/m/(?:(?:books|videos|docs|decks)/add|books/add/recording)/$',
    r'^/licences/$',
    r'^/later/$',
    r'^/m/settings/(?:[a-z-]+/)?$',
    r'^/guide(/.*)?$',
]
_PAGES = [re.compile(p) for p in PAGES]

# a browser page whose mobile version is a page of its own: sent there
_TO_MOBILE = [
    (re.compile(r'^/books/(index\.html)?$'), lambda m: '/m/books/'),
    (re.compile(r'^/youtube/(index\.html)?$'), lambda m: '/m/videos/'),
    (re.compile(r'^/youtube/c/([^/]+)/?$'), lambda m: '/m/videos/%s/' % m.group(1)),
]
# the keep layer's pages and the install door: not in the app (the hub instead, where a person starts anyway)
_NOT_IN_APP = re.compile(r'^/m/(kept|install|offline)/')


def is_file(path):
    """A file or a route of the server's own, not a page: an extension other than .html, /api/, a __ part."""
    return (bool(re.search(r'\.[A-Za-z0-9]{1,6}$', path)) and not re.search(r'\.html?$', path)) \
        or '/api/' in path or '/__' in path or bool(re.match(r'^/lib/|^/licences/[^/]+$', path))


def allowed(path):
    """Whether `path` is a page the app shows (a mobile page, the guide) or a file."""
    return is_file(path) or any(p.match(path) for p in _PAGES)


def gate(path, dest=None):
    """What the server does with a GET of `path` in the app mode -> None (serve it), ("redirect", to) or
    ("absent", None).  Only a page the WebView opens as a page (Sec-Fetch-Dest: document) is judged: a frame, a
    fetch or a script are the pages' own business.  Mode off: always None."""
    if not appmode.on():
        return None
    if _NOT_IN_APP.match(path):                         # whoever asks: they are not in the app
        return ("redirect", "/")
    if (dest or "") != "document":
        return None
    for rx, to in _TO_MOBILE:
        m = rx.match(path)
        if m:
            return ("redirect", to(m))
    if allowed(path):
        return None
    return ("absent", None)


# ------------------------------------------------------------------------------------------------ the far end
_FAR = {"key": None, "names": []}


def _computers():
    """The names of the paired computers (a partner that only calls -- another device -- is not one)."""
    try:
        import syncpeer
        path = syncpeer.store()
        st = os.stat(path)
        key = (path, st.st_mtime_ns, st.st_size)
    except Exception:                                   # noqa: BLE001 -- no store: no partner
        return []
    if _FAR["key"] != key:
        names = []
        try:
            for p in syncpeer.partners():
                if p.get("removed_you") or (p.get("device") or {}).get("calls_only"):
                    continue
                names.append(p.get("name") or "")
        except Exception:                               # noqa: BLE001
            names = []
        _FAR.update(key=key, names=[n for n in names if n])
    return list(_FAR["names"])


def partner():
    """The paired computer's name; "a paired computer" when there are several; "" with none (or mode off)."""
    if not appmode.on():
        return ""
    names = _computers()
    return names[0] if len(names) == 1 else ("a paired computer" if names else "")


far = partner

CANNOT = {
    "latex": "needs LaTeX, which this device does not have",
    "build": "a book is built with LaTeX, which this device does not have",
    "pdf": "a PDF is made with LaTeX, which this device does not have",
    "whisper": "needs speech to text (Whisper), which this device does not have",
    "ffmpeg": "needs ffmpeg, which this device does not have",
    "record": "recording a video’s sound needs a browser’s tab capture, which this device does not have",
}


def cannot(what):
    """What the device cannot do, said without promising a computer."""
    return CANNOT.get(what, "is not something this device can do")


def elsewhere(what, verb="made"):
    """"made on <partner>" with a partner; what the device cannot do without one."""
    p = partner()
    return "%s on %s" % (verb, p) if p else cannot(what)


def offline():
    """The app mode's "offline": no partner reachable (said only where it matters)."""
    p = partner()
    return "%s cannot be reached" % p if p else "no paired computer can be reached"


def cookie_headers():
    """The Set-Cookie values the app mode adds to every answer: the partner's name for the pages' words."""
    if not appmode.on():
        return []
    p = partner()
    if not p:
        return ["%s=; Path=/; SameSite=Strict; Max-Age=0" % FAR_COOKIE]
    return ["%s=%s; Path=/; SameSite=Strict" % (FAR_COOKIE, urllib.parse.quote(p, safe=""))]


def absent_page(path):
    """The short mobile page for an address the app does not have (gate -> "absent").

    It has no bar of its own: lib/appbar.js draws the app's one bar on it (<- Back to the hub · Not on this device ·
    ⚙), marked by data-app-absent on <html> (review mend P8, T9, LT9: it had the old brand link, 24 px, in the
    browser's own blue)."""
    import html as _h
    return """<!doctype html>
<html lang="en" data-mode="mobile" data-app="%(app)s" data-app-absent><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Not on this device</title>
<link rel="stylesheet" href="/lib/parseh.css">
<link rel="stylesheet" href="/lib/mobile.css">
<script src="/lib/parseh.js"></script>
</head>
<body data-mobile-page data-app-absent="%(path)s">
<main class="m-main">
<h1 class="m-title">Not on this device</h1>
<p class="m-tagline">This part of Parseh (<code>%(path)s</code>) is not in the app.</p>
<p><a class="m-btn" href="/">To the start</a></p>
</main>
</body></html>
""" % {"app": _h.escape(appmode.platform()), "path": _h.escape(path)}
