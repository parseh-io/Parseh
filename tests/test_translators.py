#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The translators' seam (the after-the-second-evaluation brief, 5.1): lib/translators.py, the registry every user
of a translation goes through, and its first provider (lib/getmt.py).

    python3 -m unittest discover -s tests -p test_translators.py

  * the registry: its first provider, which serves a direction (the first installed in the registry's order; a
    preference per direction overrides it), what a page is told (describe), the server-run translation;
  * an install holding models in the layout mt/ has had since a0.3.2 keeps them: found, described at the same
    addresses, nothing fetched;
  * THE MADE-UP PROVIDER of the tests (tests/fixtures/translators/fixedline.py), registered by the environment
    alone, answers through the registry, and the licences page, Settings' door and the language page name it;
  * no translator for a direction: nothing described, nothing offered;
  * the three names (the engine, the models' maker, the browser whose service they come from) appear only in the
    provider's own module, its licence entry and the guide's page about it.

No network: nothing here fetches, and the provider's plan() is asked with probe=False only.
"""
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "lib"))
import getmt                                                    # noqa: E402
import translators                                              # noqa: E402

FAKE = str(REPO / "tests" / "fixtures" / "translators" / "fixedline.py")
TMP_ROOT = os.path.join(os.path.expanduser("~"), ".cache", "parseh-tests-tmp")


def old_install(mt, pairs=(("it", "en"),)):
    """mt/ as a Parseh before a0.8.0 left it: the engine's files and a pair's folder, its meta.json written by
    getmt.build -- the very layout of the owner's installs (mt/engine/, mt/<a>-<b>/)."""
    eng = mt / "engine"
    eng.mkdir(parents=True)
    for f in getmt.ENGINE_FILES:
        (eng / f).write_bytes(b"engine " + f.encode())
    (eng / "meta.json").write_text(json.dumps({"source": getmt.ENGINE_SOURCE, "version": getmt.ENGINE_VERSION,
                                               "built": "2026-09-24"}), encoding="utf-8")
    for a, b in pairs:
        d = mt / ("%s-%s" % (a, b))
        d.mkdir()
        names = {"model": "model.%s%s.intgemm.alphas.bin" % (a, b), "lex": "lex.50.50.%s%s.s2t.bin" % (a, b),
                 "vocab": "vocab.%s%s.spm" % (a, b)}
        for n in names.values():
            (d / n).write_bytes(b"x" * 1000)
        (d / "meta.json").write_text(json.dumps({"from": a, "to": b, "files": names, "version": "1.0",
                                                 "source": getmt.MODEL_SOURCE, "licence": getmt.MODEL_LICENCE,
                                                 "engine": getmt.ENGINE_SOURCE, "built": "2026-09-24"}),
                                     encoding="utf-8")
    (mt / "synonyms.en.json").write_text('{"synonyms": {}}', encoding="utf-8")


class Tree(unittest.TestCase):
    """mt/ in a temporary tree, the registry's and the first provider's both pointed at it; no fake registered
    unless a test says so."""

    def setUp(self):
        os.makedirs(TMP_ROOT, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="translators-", dir=TMP_ROOT))
        self.mt = self.tmp / "mt"
        self.mt.mkdir()
        self.patches = [mock.patch.object(getmt, "MT_DIR", str(self.mt)),
                        mock.patch.object(getmt, "ENGINE_DIR", str(self.mt / "engine")),
                        mock.patch.object(translators, "MT_DIR", str(self.mt)),
                        mock.patch.dict(os.environ, {translators.ENV: ""}),
                        # the service's list is never read: the rule stands in (to and from English)
                        mock.patch.object(getmt, "offered", lambda: None),
                        mock.patch.object(getmt, "_records", self._no_network)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        shutil.rmtree(self.tmp)

    @staticmethod
    def _no_network(*_a, **_k):
        raise AssertionError("a test of the translators asked the network")

    def fake(self, absent=False):
        env = {translators.ENV: FAKE}
        if absent:
            env["PARSEH_FIXEDLINE_ABSENT"] = "1"
        p = mock.patch.dict(os.environ, env)
        p.start()
        self.addCleanup(p.stop)


class Registry(Tree):
    def test_the_first_provider_is_the_one_that_shipped(self):
        self.assertEqual([p.PROVIDER["id"] for p in translators.providers()], ["mozilla"])
        self.assertIs(translators.providers()[0], getmt)
        P = getmt.PROVIDER
        for k in ("id", "name", "source", "licence", "engine", "runs", "script"):
            self.assertTrue(P.get(k), k)
        self.assertEqual(P["runs"], "page")
        self.assertTrue((REPO / P["script"]).is_file(), "its page-side adapter is a file of lib/")

    def test_nothing_installed_nothing_served_but_offered(self):
        self.assertIsNone(translators.serving("fa", "en"))
        self.assertIsNone(translators.describe("fa", "en"))
        self.assertIs(translators.offering("fa", "en"), getmt, "a get of fa-en fetches from the first provider")
        self.assertTrue(translators.can("fa", "en"))
        self.assertFalse(translators.available("fa", "en"))

    def test_no_provider_has_the_direction(self):
        # neither language English; a language into itself; a variety (Arabic's dialects have no model)
        for a, b in (("fa", "it"), ("it", "it"), ("ar.egy", "en")):
            self.assertIsNone(translators.offering(a, b), (a, b))
            self.assertIsNone(translators.describe(a, b), (a, b))
            self.assertFalse(translators.can(a, b), (a, b))
        self.assertIn("Persian", translators.why_none("fa", "it"))


class OldInstall(Tree):
    """An install that held models before the seam keeps translating without fetching again."""

    def test_found_where_it_was_and_described_at_the_same_addresses(self):
        old_install(self.mt, (("it", "en"), ("fa", "en")))
        before = sorted(p.name for p in self.mt.rglob("*"))
        self.assertEqual(translators.installed(), [("fa", "en"), ("it", "en")])
        self.assertIs(translators.serving("it", "en"), getmt)
        d = translators.describe("it", "en")
        self.assertEqual(d["provider"], "mozilla")
        self.assertEqual(d["runs"], "page")
        # the very addresses lib/mt.js read before a0.8.0: /mt/<a>-<b>/ and /mt/engine/
        self.assertEqual(d["files"], {"model": "/mt/it-en/", "engine": "/mt/engine/"})
        self.assertEqual(d["script"], "/mt/api/adapter/mozilla.js")
        self.assertEqual(translators.adapter_path("mozilla"), str(REPO / "lib" / "getmt.js"))
        # what the readers draw under a machine's reading ("source · engine") is still said
        self.assertEqual(d["source"], getmt.MODEL_SOURCE)
        self.assertTrue(d["engine"].startswith("bergamot-translator"))
        self.assertEqual(d["model"], "it-en 1.0")
        # and nothing was moved, fetched or written to find it
        self.assertEqual(sorted(p.name for p in self.mt.rglob("*")), before)

    def test_remove_takes_the_pair_and_leaves_the_engine(self):
        old_install(self.mt, (("it", "en"), ("fa", "en")))
        whole = sum(f.stat().st_size for f in (self.mt / "it-en").iterdir())
        freed = translators.remove("it", "en")
        self.assertEqual(freed, whole)
        self.assertFalse((self.mt / "it-en").exists())
        self.assertTrue((self.mt / "fa-en").is_dir())
        self.assertTrue(getmt.engine_ready())
        self.assertEqual(translators.installed(), [("fa", "en")])

    def test_settings_door_reads_the_registry(self):
        old_install(self.mt)
        import lookuppage
        rows = {m["code"]: m for m in lookuppage.models()}
        self.assertEqual([r["gloss"] for r in rows["it"]["have"]], ["en"])
        self.assertEqual(rows["it"]["have"][0]["provider"], "mozilla")
        self.assertEqual(rows["it"]["have"][0]["size"], translators.size("it", "en"))
        self.assertIn("en", rows["fa"]["can"])
        self.assertNotIn("it", rows["fa"]["can"])
        self.assertIn("Persian", rows["fa"]["why"]["it"])
        self.assertEqual(lookuppage.MODULES["model"], "translators")
        eng = lookuppage.engines()
        self.assertEqual([(e["provider"], e["have"]) for e in eng], [("mozilla", True)])


class Preference(Tree):
    def test_first_installed_in_order_then_the_preference(self):
        old_install(self.mt)
        self.fake()
        self.assertEqual([p.PROVIDER["id"] for p in translators.providers()], ["mozilla", "fixedline"])
        self.assertEqual(translators.serving("it", "en").PROVIDER["id"], "mozilla", "the first in the registry's order")
        translators.set_prefer("it", "en", "fixedline")
        self.assertEqual(translators.prefer("it", "en"), "fixedline")
        self.assertEqual(translators.serving("it", "en").PROVIDER["id"], "fixedline", "the preference overrides")
        self.assertEqual(translators.describe("it", "en")["provider"], "fixedline")
        # a preference for a provider that does not have the direction installed is passed over
        self.assertEqual(translators.serving("fa", "en"), None)
        translators.set_prefer("it", "en", "")
        self.assertEqual(translators.serving("it", "en").PROVIDER["id"], "mozilla")
        with self.assertRaises(ValueError):
            translators.set_prefer("it", "en", "nobody")

    def test_a_preferred_provider_not_installed_gives_way(self):
        old_install(self.mt)
        self.fake(absent=True)
        translators.set_prefer("it", "en", "fixedline")
        self.assertEqual(translators.serving("it", "en").PROVIDER["id"], "mozilla")


class MadeUp(Tree):
    """The made-up provider, registered by the environment alone."""

    def test_it_serves_its_one_direction_through_the_registry(self):
        self.fake()
        d = translators.describe("it", "en")
        self.assertEqual((d["provider"], d["name"], d["runs"]), ("fixedline", "The made-up translator of the tests", "server"))
        self.assertNotIn("script", d)
        self.assertEqual(translators.translate("fixedline", "it", "en", ["Il forno è caldo.", "Ciao."]),
                         ["THE FIXED LINE OF THE MADE-UP TRANSLATOR"] * 2)
        self.assertIsNone(translators.describe("fa", "en"), "only its one direction, and nothing else is installed")
        with self.assertRaises(ValueError):
            translators.translate("fixedline", "fa", "en", ["x"])
        with self.assertRaises(ValueError):
            translators.translate("mozilla", "it", "en", ["x"])          # runs in the page, never here
        with self.assertRaises(ValueError):
            translators.translate("fixedline", "it", "en", "not a list")

    def test_the_licences_page_and_the_language_page_name_it(self):
        self.fake()
        import notices
        import langfeatures
        page = notices.page() if hasattr(notices, "page") else ""
        cr = notices.credits()
        self.assertIn("model:fixedline", cr)
        self.assertIn("The made-up translator of the tests", cr["model:fixedline"][0])
        self.assertIn("model:mozilla", cr)
        works = "".join(notices.fetched() if isinstance(notices.fetched(), str) else map(str, notices.fetched()))
        self.assertIn("The made-up translator of the tests", works)
        self.assertIsInstance(page, str)
        it = [f for f in langfeatures.features("it") if f.key == "translation"][0]
        self.assertIn("The made-up translator of the tests", it.says)
        fa = [f for f in langfeatures.features("fa") if f.key == "translation"][0]
        self.assertNotIn("made-up", fa.says)

    def test_it_is_known_nowhere_but_the_registry_and_its_file(self):
        """Nothing outside the registry and the made-up provider's own files knows it: no file of Parseh names it."""
        hits = []
        for top in ("lib", "youtube/lib", "markdown", "serve.py", "install.sh"):
            base = REPO / top
            for p in ([base] if base.is_file() else base.rglob("*")):
                if p.is_file() and p.suffix in (".py", ".js", ".md", ".html", ".json", ".css"):
                    if "fixedline" in p.read_text(encoding="utf-8", errors="replace"):
                        hits.append(str(p.relative_to(REPO)))
        self.assertEqual(hits, [])


# ---------------------------------------------------------------- the three names
NAMES = re.compile(r"bergamot|mozilla|firefox", re.I)
# where they may stand: the provider's own module and page-side adapter, its licence entries (lib/notices.py's
# table of licence links, the guide's licences page) and the guide's page about it
ALLOWED = {"lib/getmt.py", "lib/getmt.js", "html-guide/markdown/lookup-and-languages/translation-model.md",
           "html-guide/markdown/reference/licences.md"}
# HISTORY, not a user of the translator: what earlier releases did, in their own words
HISTORY = {"CHANGELOG.md", "html-guide/markdown/reference/whats-new.md"}
# the same words in other senses: Mozilla's Common Voice (a collection of sentences), the Data Collective, the MPL's
# address, a browser's user agent -- and Firefox the browser, which is a name of the translator only beside one
OTHER = re.compile(r"Mozilla\s+Common\s+Voice|Mozilla\s+Data\s+Collective|mozilla\.org/MPL|Mozilla/5\.0", re.I)
# the models' maker is the translator's beside a word of translating (on its line or the next or the last); the
# browser only on its own line, since "engine" there may be the browser's own
NEAR_MAKER = re.compile(r"translat|\bmodels?\b|\bengine\b|\bpairs?\b|\btrains\b|\bmt\b|getmt", re.I)
NEAR_BROWSER = re.compile(r"translat|\bmodels?\b|\bservice\b", re.I)
SCAN = ("lib", "youtube/lib", "youtube/README.md", "markdown/app", "markdown/exlex", "docs", "html-guide/markdown",
        "serve.py", "install.sh", ".gitignore", "README.md", "CHANGELOG.md")
SKIP_DIRS = ("lib/mathjax", "lib/fonts", "lib/speechmodel-assets", "__pycache__", "node_modules")


def is_mention(lines, i):
    """Does line i name the translator?  The engine's name always does; the models' maker or the browser when no
    other sense holds the word (OTHER, which may run over a line's end) and a word of translating is near."""
    line = lines[i]
    if re.search(r"bergamot", line, re.I):
        return True
    prev = lines[i - 1] if i else ""
    nxt = lines[i + 1] if i + 1 < len(lines) else ""
    window = prev + " " + line + " " + nxt
    at = len(prev) + 1
    spans = [m.span() for m in OTHER.finditer(window)]
    bare = OTHER.sub(" ", window)
    for m in NAMES.finditer(line):
        pos = at + m.start()
        if any(a <= pos < b for a, b in spans):
            continue
        if m.group(0).lower() == "mozilla" and NEAR_MAKER.search(bare):
            return True
        if m.group(0).lower() == "firefox" and NEAR_BROWSER.search(OTHER.sub(" ", line)):
            return True
    return False


def translator_mentions():
    """[(file, line number, line)] where the three names stand as the translator's."""
    out = []
    for top in SCAN:
        base = REPO / top
        if not base.exists():
            continue
        for p in ([base] if base.is_file() else sorted(base.rglob("*"))):
            rel = str(p.relative_to(REPO))
            if not p.is_file() or any(s in rel for s in SKIP_DIRS) or rel in ALLOWED or rel in HISTORY:
                continue
            if p.suffix not in ("", ".py", ".js", ".md", ".html", ".json", ".css", ".sh", ".txt", ".lua", ".tex"):
                continue
            lines = p.read_text(encoding="utf-8", errors="replace").split("\n")
            for i, line in enumerate(lines):
                if NAMES.search(line) and is_mention(lines, i):
                    out.append((rel, i + 1, line.strip()))
    return out


class TheNames(unittest.TestCase):
    def test_only_in_the_provider_its_licence_entry_and_its_guide_page(self):
        found = translator_mentions()
        self.assertEqual(found, [], "the translator named outside its own files:\n" +
                         "\n".join("  %s:%d  %s" % f for f in found))

    def test_the_rule_notices_a_mention(self):
        """The scan is not blind: a line naming the engine, or the models' maker beside a translation, is found."""
        with tempfile.TemporaryDirectory(dir=TMP_ROOT) as d:
            p = Path(d) / "x.md"
            p.write_text("one\nThe models are Mozilla's, about 20 MB a pair.\nthe engine is bergamot\n"
                         "Mozilla Common Voice sentences are translated by CoVoST.\nIt was tried in Firefox.\n",
                         encoding="utf-8")
            with mock.patch.object(sys.modules[__name__], "SCAN", (str(p),)), \
                    mock.patch.object(sys.modules[__name__], "REPO", Path("/")):
                got = [n for _f, n, _l in translator_mentions()]
        self.assertEqual(got, [2, 3])


if __name__ == "__main__":
    unittest.main()
