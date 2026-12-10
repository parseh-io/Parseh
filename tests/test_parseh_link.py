# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PARSEH LINK EXTENSION (a0.8.3), as the files say it.

    python3 -m unittest discover -s tests -p test_parseh_link.py

What the extension and the door DO is driven elsewhere: the extension in a real Firefox against stand-in pages
and the real door (tests/parseh_link.mjs), the door with the extension announced (tests/youtube_tab_door.mjs).
What only the source can say is held here:

* the manifest asks for the smallest set: no API permission at all, YouTube's pages and the loopback names
  only, a fixed Gecko id, a plain numeric version, the data-collection declaration "none", no remote code;
* the four commands are the only ones, in the three scripts that share them;
* the YouTube side writes nothing to the page (no DOM call that adds, removes or restyles) and never reaches
  into the page's own scripts (no wrappedJSObject, no script element, no eval);
* the signed file is offered only when it is signed and of this extension (lib/linkext.py), at one address
  the server answers; an unsigned build is never;
* it ships: nothing keeps extensions/ out of a release.
"""
import json
import os
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(ROOT / p))

EXT = ROOT / "extensions" / "parseh-link"


def read(name):
    return (EXT / name).read_text(encoding="utf-8")


class TheManifest(unittest.TestCase):
    def setUp(self):
        self.m = json.loads(read("manifest.json"))

    def test_manifest_v3_with_a_fixed_id_and_a_plain_version(self):
        self.assertEqual(self.m["manifest_version"], 3)
        gecko = self.m["browser_specific_settings"]["gecko"]
        self.assertEqual(gecko["id"], "link@parseh.io")
        self.assertRegex(self.m["version"], r"^\d+(\.\d+){1,3}$", "Mozilla's version, a0.8.3's 0.8.3: no letters")
        self.assertEqual(gecko["data_collection_permissions"], {"required": ["none"]})

    def test_the_smallest_set_of_permissions(self):
        self.assertEqual(self.m.get("permissions"), [], "no API permission: no tabs, no storage, no webRequest")
        self.assertNotIn("optional_permissions", self.m)
        self.assertEqual(sorted(self.m["host_permissions"]),
                         sorted(["https://www.youtube.com/*", "*://localhost/*", "*://127.0.0.1/*", "*://[::1]/*"]))
        seen = set()
        for cs in self.m["content_scripts"]:
            seen.update(cs["matches"])
            self.assertFalse(cs.get("all_frames"), "the top frame only")
        self.assertEqual(seen, set(self.m["host_permissions"]), "scripts run where access is asked, and nowhere else")

    def test_no_remote_code_and_nothing_outside_the_folder(self):
        for f in EXT.glob("*.js"):
            src = f.read_text(encoding="utf-8")
            self.assertNotRegex(src, r"\beval\s*\(|new Function\s*\(|importScripts|fetch\s*\(|XMLHttpRequest|"
                                     r"WebSocket|sendBeacon", f.name + " loads or sends nothing")
        for f in EXT.glob("*.html"):
            for src in re.findall(r'src="([^"]+)"', f.read_text(encoding="utf-8")):
                self.assertFalse(re.match(r"^[a-z]+:", src), src + " is the extension's own file")


class TheScripts(unittest.TestCase):
    def test_the_four_commands_and_no_other(self):
        common = read("common.js")
        cmds = set(re.findall(r"c === '(\w+)'", common))
        self.assertEqual(cmds, {"play", "pause", "seek", "rate"})
        yt = read("youtube.js")
        self.assertEqual(set(re.findall(r"c\.cmd === '(\w+)'", yt)), {"play", "pause", "seek", "rate"})
        self.assertIn("C.command(m.c)", yt, "the YouTube side checks every command again")

    def test_the_youtube_side_writes_nothing_and_stays_out_of_the_pages_scripts(self):
        # the code, without its comments (which say what it never does, in those words)
        yt = re.sub(r"/\*.*?\*/|//[^\n]*", "", read("youtube.js"), flags=re.S)
        for bad in ("appendChild", "insertBefore", "removeChild", ".remove()", "innerHTML", "outerHTML", ".style",
                    "setAttribute", "classList.add", "classList.remove", "classList.toggle", "createElement",
                    "wrappedJSObject", "exportFunction", "cloneInto", "muted", "skip"):
            self.assertNotIn(bad, yt, bad)

    def test_an_ad_is_left_alone(self):
        yt = read("youtube.js")
        obey = yt[yt.index("function obey"):yt.index("function refused")]
        self.assertLess(obey.index("adPlaying()"), obey.index("c.cmd === 'play'"), "an ad is looked for before anything")

    def test_ports_only_from_their_own_kind_of_page(self):
        bg = read("background.js")
        self.assertIn("s.frameId !== 0", bg)
        self.assertIn("port.name === 'parseh' && C.isLoopback(s.url)", bg)
        self.assertIn("port.name === 'youtube' && C.isYouTube(s.url)", bg)


class TheSignedFile(unittest.TestCase):
    def setUp(self):
        import linkext
        self.linkext = linkext
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.man = json.loads(read("manifest.json"))

    def xpi(self, name, signed=True, gecko="link@parseh.io", version="0.9.1"):
        p = os.path.join(self.tmp.name, name)
        m = dict(self.man, version=version)
        m["browser_specific_settings"] = {"gecko": {"id": gecko}}
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("manifest.json", json.dumps(m))
            if signed:
                z.writestr("META-INF/cose.sig", b"x")
        return p

    def test_only_a_signed_file_of_this_extension_is_offered(self):
        L = self.linkext
        self.assertEqual(L.signed_file(self.xpi("a.xpi")), {"path": os.path.join(self.tmp.name, "a.xpi"), "version": "0.9.1"})
        self.assertEqual(L.offer(self.xpi("b.xpi")), {"url": "/extensions/parseh-link.xpi", "version": "0.9.1"})
        self.assertIsNone(L.signed_file(self.xpi("c.xpi", signed=False)), "an unsigned build is never offered")
        self.assertIsNone(L.signed_file(self.xpi("d.xpi", gecko="other@example.org")), "nor somebody else's")
        self.assertIsNone(L.signed_file(os.path.join(self.tmp.name, "none.xpi")))
        bad = os.path.join(self.tmp.name, "e.xpi")
        Path(bad).write_bytes(b"not a zip")
        self.assertIsNone(L.signed_file(bad))

    def test_the_server_answers_the_address_with_the_installable_type(self):
        src = (ROOT / "serve.py").read_text(encoding="utf-8")
        self.assertIn("if path == linkext.URL:", src)
        self.assertEqual(self.linkext.CTYPE, "application/x-xpinstall")
        self.assertTrue(self.linkext.SIGNED.endswith(os.path.join("extensions", "parseh-link", "signed", "parseh-link.xpi")))


class ItShips(unittest.TestCase):
    def test_nothing_keeps_the_extension_out_of_a_release(self):
        import release
        attrs = (ROOT / ".gitattributes").read_text(encoding="utf-8")
        self.assertNotRegex(attrs, r"(?m)^/?extensions\b.*export-ignore")
        self.assertFalse(any("extensions/".startswith(n) or n.startswith("extensions/") for n in release.NEVER))

    def test_the_door_loads_its_side_of_the_link_and_a_phone_keeps_it(self):
        import offline
        import serve
        html = (ROOT / "youtube" / "lib" / "player.html").read_text(encoding="utf-8")
        self.assertIn('<script src="/lib/ytbridge.js"></script>', html)
        self.assertIn('<script src="__BASE__/lib/ytlink.js"></script>', html)
        self.assertLess(html.index("ytbridge.js"), html.index("ytlink.js"))
        self.assertLess(html.index("ytlink.js"), html.index("lib/player.js"), "decided before the player starts")
        for f in ("/lib/ytbridge.js", "/youtube/lib/ytlink.js"):
            self.assertIn(f, serve.STATIC_FILES)
        self.assertIn("/lib/ytbridge.js", offline.SHARED)
        self.assertIn("/lib/ytlink.js", offline.PLAYER_FILES)


if __name__ == "__main__":
    unittest.main()
