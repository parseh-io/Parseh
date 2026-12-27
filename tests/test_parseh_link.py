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
                         sorted(["https://www.youtube.com/*", "*://localhost/*", "*://127.0.0.1/*", "*://[::1]/*",
                                 "https://dehkhoda.ut.ac.ir/*"]))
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


def code(name):
    """a script without its comments (which say what it never does, in those words)"""
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", read(name), flags=re.S)


class TheDictionaryTab(unittest.TestCase):
    """a0.8.7: a dictionary page that Parseh's Dictionary door opened, read once (docs/network.md)."""

    def setUp(self):
        self.m = json.loads(read("manifest.json"))

    def test_the_version_is_raised_and_the_description_names_the_three_kinds_of_tab(self):
        v = tuple(int(x) for x in self.m["version"].split("."))
        self.assertGreater(v, (0, 8, 3), "Mozilla signs a version once")
        d = self.m["description"]
        for w in ("Parseh's own pages on this computer", "YouTube", "dictionary page", "Dictionary door"):
            self.assertIn(w, d)
        self.assertLessEqual(len(d), 250, "a description Mozilla's form takes")

    def test_one_content_script_for_dehkhoda_and_nowhere_else(self):
        cs = [c for c in self.m["content_scripts"] if "dict.js" in c["js"]]
        self.assertEqual(len(cs), 1)
        self.assertEqual(cs[0]["matches"], ["https://dehkhoda.ut.ac.ir/*"])
        self.assertEqual(cs[0]["js"], ["common.js", "sites.js", "dict.js"])
        self.assertFalse(cs[0].get("all_frames"))
        for c in self.m["content_scripts"]:
            if c is not cs[0]:
                self.assertNotIn("dict.js", c["js"])
        self.assertIn("sites.js", self.m["background"]["scripts"])

    def test_the_site_is_a_row_of_data_and_the_manifest_matches_it(self):
        src = read("sites.js")
        rows = re.findall(r"key: '(\w+)'", src)
        self.assertEqual(rows, ["dehkhoda"], "one row; other sites are the owner's to allow")
        self.assertIn("match: 'https://dehkhoda.ut.ac.ir/*'", src)
        self.assertIn("'https://dehkhoda.ut.ac.ir/en/dictionary/{word}'", src)
        hp = set(self.m["host_permissions"]) - {"https://www.youtube.com/*", "*://localhost/*", "*://127.0.0.1/*", "*://[::1]/*"}
        self.assertEqual(hp, {"https://dehkhoda.ut.ac.ir/*"})

    def test_still_no_api_permission_and_nothing_collected(self):
        self.assertEqual(self.m["permissions"], [], "no tabs, no cookies, no storage, no webRequest")
        self.assertEqual(self.m["browser_specific_settings"]["gecko"]["data_collection_permissions"], {"required": ["none"]})

    def test_the_dictionary_side_reads_only_and_goes_nowhere(self):
        js = code("dict.js") + code("sites.js")
        for bad in ("cookie", "fetch", "XMLHttpRequest", "sendBeacon", "WebSocket", "EventSource", ".click(", "submit(",
                    "location.assign", "location.replace", "location.href =", "location =", "window.open", "history.",
                    "appendChild", "insertBefore", "removeChild", ".remove()", "innerHTML", "outerHTML", "setAttribute",
                    "classList.", ".style", "createElement", "wrappedJSObject", "exportFunction", "localStorage",
                    "sessionStorage", "indexedDB", "storage."):
            self.assertNotIn(bad, js, bad)
        d = code("dict.js")
        # nothing is read before the background says this tab is one it opened for the door
        self.assertEqual(d.count("S.capture("), 1, "one reading")
        attempt = d[d.index("function attempt"):d.index("function begin")]
        self.assertLess(attempt.index("if (done || !key) return;"), attempt.index("S.capture("),
                        "nothing is read before the tab is told which site it reads")
        self.assertEqual(d.count("key = "), 2, "declared null, and set in one place")
        self.assertEqual(d.count("key = site;"), 1)
        self.assertEqual(len(re.findall(r"\bbegin\(", d)), 2, "defined, and called from one place")
        self.assertRegex(d, r"m\.kind === 'read' && !done && !key && S\.site\(m\.site\)\) begin\(m\.site\)",
                         "the background's 'read'")
        self.assertIn("var port = null, key = null, done = false", d)

    def test_the_background_opens_only_the_word_asked_on_a_press_and_reads_only_its_own_tabs(self):
        bg = code("background.js")
        self.assertEqual(bg.count("tabs.create("), 1, "one place opens a tab")
        create = bg[bg.index("function lookup"):bg.index("function fromDict")]
        self.assertIn("S.address(", create, "the address is the table's, built from the word")
        self.assertIn("tabs.create(", create)
        self.assertNotRegex(bg, r"tabs\.(update|executeScript|query|get)\b|scripting\.|cookies\.|webRequest",
                            "it moves, injects, lists or watches no tab")
        self.assertIn("port.name === 'dict' && S.siteOf(s.url)", bg)
        d = bg[bg.index("function fromDict"):]
        self.assertIn("D.get(tab.id)", d, "a dictionary tab is read only when it is one the door opened")
        self.assertIn("S.sameAsked(", d, "and only on the page asked")
        self.assertIn("D.delete(", d, "and forgotten after one capture")
        p = code("parseh.js")
        self.assertIn("navigator.userActivation", p, "a lookup needs the person's press on the page")
        look = p[p.index("kind === 'lookup'"):]
        self.assertLess(look.index("pressed()"), look.index("postMessage"), "the press is asked before anything is sent")

    def test_an_install_or_update_without_the_dictionary_site_opens_the_access_page(self):
        """0.8.7.1: updated from 0.8.3 by Firefox, the extension had dehkhoda.ut.ac.ir listed and not granted, and
        its own page did not open (driven 2026-12-26: signed 0.8.3 then the signed 0.8.7 in Firefox 162).  At an
        install or an update the extension's page opens where any of its sites is missing, the dictionary's
        too; at a browser's start only YouTube's and Parseh's, so a dictionary site taken back on purpose is
        not asked for at every start (the door says it)."""
        bg = read("background.js")
        body = bg[bg.index("function checkAccess"):]
        body = body[:body.index("})();")]
        self.assertRegex(body, r"onInstalled\.addListener\(function \(\) \{ checkAccess\(ALL_ORIGINS\.concat\(DICT_ORIGINS\)\); \}\)",
                         "an install or an update asks for every site, the dictionary's too")
        self.assertRegex(body, r"onStartup\.addListener\(function \(\) \{ checkAccess\(ALL_ORIGINS\); \}\)",
                         "a start asks only for YouTube's and Parseh's")
        self.assertIn("function checkAccess(origins)", body)
        self.assertIn("access(origins)", body)

    def test_the_door_is_told_what_the_extension_reads(self):
        p = code("parseh.js")
        self.assertIn("dict:", p, "the hello says which dictionary sites it reads")
        self.assertIn("ParsehLinkSites", p)

    def test_the_access_page_and_the_docs_say_it(self):
        self.assertIn("https://dehkhoda.ut.ac.ir/*", read("access.js"))
        self.assertIn("Dehkhoda", read("access.html"))
        self.assertIn("dehkhoda.ut.ac.ir", read("README.md"))
        net = (ROOT / "docs" / "network.md").read_text(encoding="utf-8")
        self.assertIn("The Parseh link extension talks to three kinds of tab and nothing else", net)
        self.assertIn("dehkhoda.ut.ac.ir", net)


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

    def test_the_committed_file_is_this_version_signed(self):
        """The file a release carries is the folder's own version, signed by Mozilla: a version raised in
        manifest.json without the owner's signing (sign.sh) leaves the doors offering the old one."""
        f = self.linkext.signed_file()
        self.assertIsNotNone(f, "a signed file of this extension is committed at " + self.linkext.SIGNED)
        self.assertEqual(f["version"], self.man["version"], "the signed file is the manifest's version")
        with zipfile.ZipFile(f["path"]) as z:
            names = set(z.namelist())
            self.assertTrue({"META-INF/mozilla.rsa", "META-INF/cose.sig"} <= names, "Mozilla's signature is in it")
            self.assertEqual(json.loads(z.read("manifest.json")), self.man, "its manifest is the folder's, as JSON")
            for n in sorted(names):
                if n.startswith("META-INF/") or n.endswith("/") or n == "manifest.json":
                    continue
                self.assertEqual(z.read(n), (EXT / n).read_bytes(), n + " is the folder's file, byte for byte")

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
