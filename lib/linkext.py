# SPDX-License-Identifier: GPL-3.0-or-later
"""The Parseh link extension's signed file, as this Parseh carries it (a0.8.3; the extension 0.8.7 in a0.8.7).

The extension (extensions/parseh-link/, its README) links Parseh's video page to the video's own page on
YouTube in another tab of Firefox, and (a0.8.7) reads, once, a Dehkhoda dictionary page that Parseh's
Dictionary door opened in a new tab on the person's press (docs/dictionary.md "Dehkhoda: the seam").  Firefox installs only what Mozilla has signed, so what is offered is the
signed file the owner commits at one fixed path (extensions/parseh-link/sign.sh writes it there), served at
one fixed address with the type Firefox installs from (application/x-xpinstall), and nothing else:

  * no file there, or a file that is not a zip, not this extension (its Gecko id), or carries no Mozilla
    signature (META-INF/mozilla.rsa or META-INF/cose.sig): not offered, and the address answers 404.  An
    unsigned build is never offered to anybody.
  * the version is read from the file's own manifest, so the video door and the Dictionary door can offer
    "Update the extension" when the extension that says hello is older than the file here.
"""
import json
import os
import zipfile

LIB = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.realpath(os.path.join(LIB, ".."))
SIGNED = os.path.join(ROOT, "extensions", "parseh-link", "signed", "parseh-link.xpi")
URL = "/extensions/parseh-link.xpi"
CTYPE = "application/x-xpinstall"
GECKO_ID = "link@parseh.io"
SIGNATURES = ("META-INF/mozilla.rsa", "META-INF/cose.sig")


def signed_file(path=None):
    """{"path", "version"} of the signed file, or None when there is none to offer."""
    p = path or SIGNED
    try:
        with zipfile.ZipFile(p) as z:
            names = set(z.namelist())
            if not names.intersection(SIGNATURES):
                return None
            man = json.loads(z.read("manifest.json").decode("utf-8"))
    except (OSError, zipfile.BadZipFile, KeyError, ValueError, UnicodeDecodeError):
        return None
    if not isinstance(man, dict):
        return None
    gecko = ((man.get("browser_specific_settings") or {}).get("gecko") or {})
    version = man.get("version")
    if gecko.get("id") != GECKO_ID or not isinstance(version, str) or not version:
        return None
    return {"path": p, "version": version}


def offer(path=None):
    """What the video door is told: {"url", "version"} when a signed file is here, else None."""
    f = signed_file(path)
    return {"url": URL, "version": f["version"]} if f else None
