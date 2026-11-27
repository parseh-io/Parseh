# SPDX-License-Identifier: GPL-3.0-or-later
"""THE APP MODE (a0.7.1): Parseh started inside an app on a device.

A state the server is started in, which the app's build turns on and nothing
else does (and, before the app exists, the internal launcher).  It is read
ONCE, from the environment the app sets in `os.environ` before it starts the
server; nothing is written to disk, so nothing stale survives a start without
it.  Unset, everything is exactly as in a0.7.0.

    PARSEH_APP         the platform, e.g. `android`: set and non-empty = on
    PARSEH_APP_KEY     the launch key, at least 32 characters; required when on
    PARSEH_APP_DEVICE  the device's identity the app gives (ParsehApp.deviceId()),
                       which lib/syncid.py fingerprints instead of the machine
    PARSEH_APP_PORT    the port, optionally; else serve.py's usual argument
    PARSEH_APP_NAME    the device's name as the person knows it (Android's
                       device name, else its model), optionally: what sync
                       calls this device (lib/syncid.py default_name)
    PARSEH_APP_INBOX   an absolute path of a folder the app owns (outside
                       Parseh's tree), optionally: where Android's share sheet
                       leaves Review later exchange files (lib/later.py
                       take_inbox, docs/later-exchange.md).  Unset: no inbox

Nothing else in Parseh reads these variables: every module asks here.

What the server does with it (serve.py, docs/network.md "The app mode"):
plain http only, bound to 127.0.0.1 whatever config/network.json says, no
certificate made, no daily look for an update, no TeX set-up, no stop route, no
console announcements, every Python tool run in this same process
(lib/inproc.py) and never `sh`; every request must carry the launch key as the
cookie `parseh_app_key` (else 403, one line, nothing read), and every answer
carries the cookie `parseh_app=<platform>`, which the pages' head scripts put
on <html data-app> before the first paint.
"""

import hmac
import os
import re

KEY_COOKIE = "parseh_app_key"   # what the app puts into its WebView before the first page
APP_COOKIE = "parseh_app"       # what the server sets on every answer: the pages read it
MIN_KEY = 32
_PLATFORM = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")

_STATE = {}


def reload(environ=None):
    """Read the switch (again).  Done once at import; serve.py's main and the
    tests call it after they have set the environment."""
    env = os.environ if environ is None else environ
    port = (env.get("PARSEH_APP_PORT") or "").strip()
    _STATE.clear()
    _STATE.update(platform=(env.get("PARSEH_APP") or "").strip(),
                  key=env.get("PARSEH_APP_KEY") or "",
                  device=(env.get("PARSEH_APP_DEVICE") or "").strip(),
                  name=" ".join((env.get("PARSEH_APP_NAME") or "").split()),
                  inbox=(env.get("PARSEH_APP_INBOX") or "").strip(),
                  port=int(port) if port.isdigit() else None)
    return on()


def on():
    """True when Parseh was started in the app mode."""
    return bool(_STATE.get("platform"))


def platform():
    """The platform the app named ("android"), or "" when the mode is off."""
    return _STATE.get("platform") or ""


def key():
    """The launch key, or "" when the mode is off."""
    return _STATE.get("key") or "" if on() else ""


def device_id():
    """The device's identity as the app gives it, or "" (off, or not given)."""
    return _STATE.get("device") or "" if on() else ""


def name():
    """The device's name for sync: PARSEH_APP_NAME, else "Android device" (by
    the platform) -- never the host name, which is "localhost" on a device.
    "" when the mode is off."""
    if not on():
        return ""
    n = "".join(c for c in (_STATE.get("name") or "") if c.isprintable())[:60].strip()
    if n and n.lower() not in ("localhost", "localhost.localdomain"):
        return n
    p = platform()
    return {"android": "Android device", "ios": "iPhone or iPad"}.get(p, (p[:1].upper() + p[1:]) + " device")


def inbox():
    """PARSEH_APP_INBOX: the folder the app's share receiver writes into, as an
    absolute path -- or "" (unset, relative, or the mode off: never an inbox
    outside the app mode)."""
    p = _STATE.get("inbox") or "" if on() else ""
    return os.path.normpath(p) if p and os.path.isabs(p) else ""


def port():
    """PARSEH_APP_PORT as a number, or None."""
    return _STATE.get("port") if on() else None


def problem():
    """Why the server must not start as it is asked to -> a sentence, or ""."""
    if not on():
        return ""
    if not _PLATFORM.fullmatch(platform()):
        return "PARSEH_APP must be a short lower-case platform name (such as android), not %r" % platform()[:40]
    if len(key()) < MIN_KEY:
        return ("the app mode needs a launch key: PARSEH_APP_KEY must hold at least %d characters"
                % MIN_KEY)
    if any(c in key() for c in ' ;,"\\\r\n\t'):
        return "PARSEH_APP_KEY must be a cookie value: no spaces, semicolons, commas, quotes or backslashes"
    return ""


def key_ok(cookie_value):
    """Whether a request's `parseh_app_key` cookie is the launch key; compared
    in constant time.  Always True when the mode is off."""
    if not on():
        return True
    given = (cookie_value or "").encode("utf-8", "replace")
    return bool(given) and hmac.compare_digest(given, key().encode("utf-8", "replace"))


def cookie_header():
    """The Set-Cookie value every answer carries in the app mode.  Not
    HttpOnly: the pages' head scripts read it.  No Max-Age: it lives as long
    as the WebView's session, and the next start sets it again."""
    return "%s=%s; Path=/; SameSite=Strict" % (APP_COOKIE, platform())


def cookie_clear():
    """The Set-Cookie value that takes a stale `parseh_app` away -- sent with
    the mode off to a browser that still carries one (cookies ignore the port:
    a launcher's app mode on 127.0.0.1:<another port> would otherwise reach
    this server's pages)."""
    return "%s=; Path=/; SameSite=Strict; Max-Age=0" % APP_COOKIE


reload()
