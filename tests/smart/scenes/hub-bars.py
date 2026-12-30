# SPDX-License-Identifier: GPL-3.0-or-later
"""The pages of a computer for the tests of their bars (page/hub-bars.mjs): the seeded shelf (scenes/device.py), and the Words shelf."""
import json
import re
import types
import urllib.parse
from pathlib import Path

from scene import LOADED, scene


LIST = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
WRITTEN = ["/lib/%s.js" % n for n in ("parseh", "pagezoom", "explain", "guidelink", "devkit", "appbar")]      # written into the page where the parser is


def waits(html, url):
    """The scripts of a page's head that the browser waits for before it draws."""
    head = html[:re.search("</head>", html, re.I).start()]
    return WRITTEN + [urllib.parse.urlsplit(urllib.parse.urljoin(url, m[2])).path for m in re.finditer(r'<script([^>]*)src="([^"]+)"([^>]*)>', head)
                      if not re.search(r"\b(defer|async)\b", m[1] + m[3])]


def bar(name, url, shelf_):
    @scene("bars/" + name, shelf=shelf_)
    def at(s):
        s.door()
        d, m = s.doors, {}
        import latexdraw
        import getstt
        import texpackages
        texpackages.shutil = types.SimpleNamespace(which=lambda *a, **k: None)
        latexdraw._TOOLS.update(dict.fromkeys(latexdraw.latexthemes.COMPILERS))      # no TeX on this computer
        getstt.STT_DIR, getstt._run_probe = str(s.tree / "stt"), lambda timeout=30: {"error": "no graphics card"}      # and no speech to text
        if shelf_ == "device":
            LOADED["reader-shelf"].shelf_of(s)
            made = s.made()
            m = {"video": made["video"], "deck": "/exercises/deck/%(folder)s/%(slug)s" % made["decks"]["en"]}
            if "{doc}" in url:
                doc = d.post("/studio/api/docs", {"markdown": "---\ntitle: A page\nlanguage: english\n---\n\n# A page\n\nA line.\n"}).json
                m["doc"] = doc.get("id") or doc["meta"]["id"]
            if "{channel}" in url:
                m["channel"] = re.search(r'href="(/youtube/c/[^"]+)"', d.get("/youtube/").text)[1]
        path = url.format(**m)
        s.note("url", path)
        s.note("waits", waits(d.get(path).text, "http://x" + path))
        s.opens(path)


for _shelf, _rows in (("device", LIST["pages"]), ("words", LIST["words"])):
    for _name, _, _url in _rows:
        bar(_name, _url, _shelf)


# what the computer says of glossing a video or a book on a phone (lib/glossjob.py installed), no other computer paired; and a phrase of each flagged to
# review later, or none
def glosses(can, flagged):
    @scene("bars/a computer that %s gloss%s" % ("can" if can else "cannot", ", a phrase flagged" if flagged else ""), shelf="device")
    def at(s):
        import glossjob
        s.door()
        LOADED["reader-shelf"].shelf_of(s)
        was = glossjob.installed
        glossjob.installed = lambda *a, **k: dict(was(*a, **k), can=can)
        made = s.made()
        book, video = made["readers"]["fa"], "/youtube/v/%s/" % made["video"]
        for name, url in (("book", book), ("player", video)):
            s.note(name, {"url": url, "waits": waits(s.doors.get(url).text, "http://x" + url)})
        if flagged:
            s.doors.post("/__later", {"by": "test", "ops": [{"op": "add", "record": dict(
                {"id": "later:%s:%s:x" % (kind, ref), "kind": kind, "ref": ref, "lang": lang, "glossLang": "en", "title": "A " + kind, "at": 1768467000, "text": "a"}, where=where)}
                for kind, ref, lang, where in (("book", book, "fa", {"sub": "1.1-aaaaaaaaaaaa", "k": 0, "para": "1:1", "label": "1.1", "chapter": "1"}),
                                               ("video", made["video"], "en", {"start": 0, "j": 0, "text": "a"}))]})
        s.opens("/licences/")


for _can in (True, False):
    for _flagged in (True, False):
        glosses(_can, _flagged)
