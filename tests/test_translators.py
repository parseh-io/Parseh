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
import subprocess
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
ORDER = translators.ORDER                                       # the registry as shipped, before any test narrows it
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
        self.patches = [# THE SEAM'S OWN TESTS keep the registry to its first provider (and the made-up one where a test
                        # registers it); the providers that run in CTranslate2 (a0.8.3) are tests/test_ct2translators.py's,
                        # and one that is present here would fetch a program and a model for a pair the first has not
                        mock.patch.object(translators, "ORDER", ("getmt",)),
                        mock.patch.object(getmt, "MT_DIR", str(self.mt)),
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
    def test_the_registry_s_order(self):
        """The first provider, then the two that run in CTranslate2 on a computer and the app's own (a0.8.3)."""
        self.assertEqual(ORDER, ("getmt", "getquickmt", "getnllb", "getopusmt"))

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


class Fetch(Tree):
    """THE REGISTRY GETS AND CHECKS a direction (S1 5.1, "how a model is ... fetched, checked"): translators.build
    fetches the first provider's engine and model from a stand-in of the service on 127.0.0.1 (its list of records,
    the attachments and the engine pinned by their SHA-256), each file checked against its digest; a file whose
    bytes are not the record's is refused and nothing is installed."""

    def setUp(self):
        super().setUp()
        import hashlib
        import http.server
        import threading
        files = {}
        self.engine = {}
        for f in getmt.ENGINE_FILES:
            body = ("// the engine's %s" % f).encode()
            files["/engine/" + f] = body
            self.engine[f] = (hashlib.sha256(body).hexdigest(), len(body))
        self.records = []
        for kind, name in (("model", "model.iten.bin"), ("lex", "lex.iten.bin"), ("vocab", "vocab.iten.spm")):
            body = ("%s of it-en " % kind).encode() * 50
            files["/att/it-en/" + name] = body
            self.records.append({"fromLang": "it", "toLang": "en", "fileType": kind, "version": "1.0",
                                 "attachment": {"location": "it-en/" + name, "filename": name, "size": len(body),
                                                "hash": hashlib.sha256(body).hexdigest()}})
        self.files, self.asked = files, []
        test = self

        class Service(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_a):
                pass

            def do_GET(self):
                test.asked.append(self.path)
                body = test.files.get(self.path)
                if body is None:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Service)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        base = "http://127.0.0.1:%d" % self.srv.server_address[1]
        for q in (mock.patch.object(getmt, "ATTACH", base + "/att/"),
                  mock.patch.object(getmt, "ENGINE_BASE", base + "/engine"),
                  mock.patch.object(getmt, "ENGINE_SHA256", self.engine),
                  mock.patch.object(getmt, "_records", lambda say=print: list(self.records))):
            q.start()
            self.addCleanup(q.stop)

    def test_got_through_the_registry_each_file_checked(self):
        self.assertFalse(translators.available("it", "en"))
        got = translators.build("it", "en", say=lambda *_a: None)
        self.assertTrue(translators.available("it", "en"))
        self.assertIs(translators.serving("it", "en"), getmt)
        whole = sum(len(b) for k, b in self.files.items() if k.startswith("/att/"))
        self.assertEqual(translators.size("it", "en"), got)
        self.assertGreaterEqual(got, whole)
        self.assertTrue(getmt.engine_ready() and getmt.engine_matches(), "the engine, checked against its pins")
        self.assertEqual(translators.describe("it", "en")["model"], "it-en 1.0")
        self.assertEqual(sorted(self.asked), sorted(self.files))

    def test_a_file_that_is_not_the_records_is_refused_and_nothing_installed(self):
        self.files["/att/it-en/lex.iten.bin"] = b"some other bytes" * 50
        with self.assertRaises(SystemExit) as e:
            translators.build("it", "en", say=lambda *_a: None)
        self.assertIn("SHA-256", str(e.exception))
        self.assertFalse(translators.available("it", "en"))
        self.assertEqual(translators.installed(), [])
        self.assertFalse((self.mt / "it-en").exists(), "nothing renamed into place")
        # and a direction no provider has is never fetched at all
        with self.assertRaises(SystemExit):
            translators.build("fa", "it", say=lambda *_a: None)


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

    def test_whose_reliability_is_said_follows_the_provider_that_serves(self):
        # workstream D of the owner's answers of 2026-12-11: what a page says of a reading's reliability is the
        # serving translator's own line, carried by its descriptor; the first provider's are a0.8.3's sentences
        old_install(self.mt)
        self.fake()
        d = translators.describe("it", "en")
        self.assertEqual(d["reliability"], getmt.PROVIDER["reliability"])
        self.assertEqual(d["reliability_card"], getmt.PROVIDER["reliability_card"])
        self.assertTrue(d["reliability"].startswith("Often wrong"))
        # one wording, the long one, beside its name on the ⓘ sheet too (the owner's answer W3 of 2026-12-11)
        self.assertEqual(d["reliability_credit"], "Often wrong: a small model made it, and no person checked it.")
        translators.set_prefer("it", "en", "fixedline")
        d = translators.describe("it", "en")
        self.assertEqual([d[k] for k in ("reliability", "reliability_card", "reliability_credit")],
                         ["THE MADE-UP TRANSLATOR'S OWN LINE ON ITS RELIABILITY."] * 3,
                         "its one line, which the card and the sheet fall back to")

    def test_the_new_translators_say_one_sentence_everywhere(self):
        """quickmt, NLLB and OPUS-MT say the same one sentence on the reading, the pair's card and the ⓘ sheet."""
        import getquickmt, getnllb, getopusmt
        for m in (getquickmt, getnllb, getopusmt):
            got = translators.reliability(m)
            self.assertEqual([got[k] for k in ("reliability", "reliability_card", "reliability_credit")],
                             ["A machine made it, and no person checked it."] * 3, m.__name__)

    def test_a_provider_that_says_nothing_of_its_reliability_claims_nothing(self):
        self.fake()
        p = translators.get("fixedline")
        with mock.patch.dict(p.PROVIDER):
            del p.PROVIDER["reliability"]
            d = translators.describe("it", "en")
        self.assertEqual([d[k] for k in ("reliability", "reliability_card", "reliability_credit")],
                         [translators.RELIABILITY_UNKNOWN] * 3)
        self.assertNotRegex(translators.RELIABILITY_UNKNOWN.lower(), r"often|small|rarely|seldom|always|never|wrong")

    def test_a_preferred_provider_not_installed_gives_way(self):
        old_install(self.mt)
        self.fake(absent=True)
        translators.set_prefer("it", "en", "fixedline")
        self.assertEqual(translators.serving("it", "en").PROVIDER["id"], "mozilla")


class MoreThanOne(Tree):
    """a0.8.3, more translators (the brief's 5.1): which a machine has, the one got last in use when nobody chose,
    removing the one in use, a translator that fails, sentences, and the Reading help page's rows."""

    def test_a_provider_not_present_here_is_not_listed_offered_or_credited(self):
        self.fake()
        p = translators.every()[-1]
        self.assertEqual(p.PROVIDER["id"], "fixedline")
        with mock.patch.object(p, "present", lambda: False, create=True):
            self.assertEqual([translators.pid(x) for x in translators.providers()], ["mozilla"])
            self.assertIsNone(translators.describe("it", "en"))
            self.assertIsNone(translators.get("fixedline"))
            self.assertEqual([r["provider"] for r in translators.rows("it", "en")], ["mozilla"])
            import notices
            self.assertNotIn("model:fixedline", notices.credits())
            with self.assertRaises(ValueError):
                translators.set_prefer("it", "en", "fixedline")

    def test_the_one_got_last_serves_where_nobody_chose(self):
        old_install(self.mt)
        self.fake()
        self.assertEqual(translators.serving("it", "en").PROVIDER["id"], "mozilla", "nothing got: the registry's order")
        translators.note_got("fixedline")
        self.assertEqual(translators.serving("it", "en").PROVIDER["id"], "fixedline", "got last")
        translators.note_got("mozilla")
        self.assertEqual(translators.serving("it", "en").PROVIDER["id"], "mozilla")
        translators.set_prefer("it", "en", "fixedline")
        self.assertEqual(translators.serving("it", "en").PROVIDER["id"], "fixedline", "the person's choice first")
        data = json.loads((self.mt / translators.PREFS).read_text(encoding="utf-8"))
        self.assertEqual(data["prefer"], {"it-en": "fixedline"})
        self.assertEqual(set(data["got"]), {"fixedline", "mozilla"})
        translators.note_got("fixedline")
        self.assertEqual(translators.preferences(), {"it-en": "fixedline"}, "a get keeps the choice")

    def test_a_build_ends_with_the_provider_got_last(self):
        old_install(self.mt)
        self.fake()
        translators.note_got("mozilla")
        translators.build("it", "en", say=lambda *_: None, provider_id="fixedline")
        self.assertEqual(translators.serving("it", "en").PROVIDER["id"], "fixedline")
        with self.assertRaises(SystemExit):
            translators.build("fa", "en", say=lambda *_: None, provider_id="fixedline")

    def test_removing_the_one_in_use_leaves_the_next(self):
        old_install(self.mt)
        self.fake()
        translators.set_prefer("it", "en", "mozilla")
        self.assertEqual(translators.serving("it", "en").PROVIDER["id"], "mozilla")
        translators.remove("it", "en", provider_id="mozilla")
        self.assertFalse((self.mt / "it-en").exists(), "only the named one's files went")
        self.assertEqual(translators.serving("it", "en").PROVIDER["id"], "fixedline")
        self.assertEqual(translators.describe("it", "en")["fallbacks"], [])

    def test_the_others_installed_are_named_to_fall_back_on(self):
        old_install(self.mt)
        self.fake()
        d = translators.describe("it", "en")
        self.assertEqual(d["provider"], "mozilla")
        self.assertEqual([f["provider"] for f in d["fallbacks"]], ["fixedline"])
        self.assertEqual(d["fallbacks"][0]["runs"], "server")
        self.assertEqual(d["fallbacks"][0]["reliability"], "THE MADE-UP TRANSLATOR'S OWN LINE ON ITS RELIABILITY.")

    def test_a_failure_is_written_in_the_log_without_the_text(self):
        err = io.StringIO()
        with mock.patch.object(sys, "stderr", err):
            translators.fault("fixedline", "it", "en", RuntimeError("its runtime\nwent away"))
        line = err.getvalue()
        self.assertEqual(line, "[translators] fixedline failed on it-en: its runtime went away\n")

    def test_a_sentence_translator_gets_sentences_and_its_answers_joined(self):
        self.fake()
        p = translators.get("fixedline")
        asked = []
        with mock.patch.dict(p.PROVIDER, {"sentences": True}), \
                mock.patch.object(p, "translate", lambda a, b, t: asked.append(list(t)) or ["<%s>" % x for x in t]):
            out = translators.translate("fixedline", "it", "en", ["Il forno è caldo. Ciao! Sì.", "", "Una frase"])
            self.assertTrue(translators.describe("it", "en")["sentences"])
        self.assertEqual(asked, [["Il forno è caldo.", "Ciao!", "Sì.", "Una frase"]], "one list, every sentence")
        self.assertEqual(out, ["<Il forno è caldo.> <Ciao!> <Sì.>", "", "<Una frase>"])
        self.assertEqual(translators.join("ja", ["犬です。", "猫です。"]), "犬です。猫です。", "no space where none is written")
        self.assertEqual(translators.join("fa", ["یک.", "دو."]), "یک. دو.")
        self.assertEqual(translators.cut("fa", ["سلام. خوبی؟"]), [["سلام.", "خوبی؟"]])

    def test_a_get_or_a_removal_may_name_its_translator(self):
        # the download doors' key (lib/lookuppage.py): "it-en" as before, "it-en~fixedline" for one translator's
        import lookuppage
        self.assertEqual((lookuppage.args_for("model", "it-en"), lookuppage.kwargs_for("model", "it-en")),
                         (("it", "en"), {}))
        self.assertEqual((lookuppage.args_for("model", "it-en~fixedline"),
                          lookuppage.kwargs_for("model", "it-en~fixedline")),
                         (("it", "en"), {"provider_id": "fixedline"}))
        self.assertEqual(lookuppage.kwargs_for("corpus", "it-en"), {})
        old_install(self.mt)
        self.fake()
        self.assertEqual(translators.plan("it", "en", probe=False, provider_id="fixedline")["download"], 0)
        translators.remove("it", "en", provider_id="fixedline")
        self.assertTrue((self.mt / "it-en").is_dir(), "the other translator's files stay")

    def test_the_rows_of_the_reading_help_page(self):
        old_install(self.mt)
        self.fake()
        rows = {r["provider"]: r for r in translators.rows("it", "en")}
        self.assertEqual(list(rows), ["mozilla", "fixedline"], "the registry's order")
        self.assertTrue(rows["mozilla"]["in_use"] and not rows["fixedline"]["in_use"])
        self.assertTrue(all(r["installed"] and r["can"] and not r["chosen"] for r in rows.values()))
        self.assertGreater(rows["mozilla"]["size"], 0)
        translators.set_prefer("it", "en", "fixedline")
        rows = {r["provider"]: r for r in translators.rows("it", "en")}
        self.assertTrue(rows["fixedline"]["in_use"] and rows["fixedline"]["chosen"])
        rows = {r["provider"]: r for r in translators.rows("fa", "en")}
        self.assertFalse(rows["fixedline"]["can"])
        self.assertFalse(any(r["in_use"] for r in rows.values()))
        for r in rows.values():
            for k in ("name", "source", "licence", "runs", "needs", "shared", "memory", "why_none", "reliability"):
                self.assertIn(k, r)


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
        page = notices.page()                    # the licences page as /licences serves it (serve.py)
        cr = notices.credits()
        self.assertIn("model:fixedline", cr)
        self.assertIn("The made-up translator of the tests", cr["model:fixedline"][0])
        self.assertIn("model:mozilla", cr)
        works = "".join(notices.fetched() if isinstance(notices.fetched(), str) else map(str, notices.fetched()))
        self.assertIn("The made-up translator of the tests", works)
        # the page itself names it, with its licence, beside the first provider's models
        self.assertIn("The made-up translator of the tests", page)
        self.assertIn("CC0 (a test fixture)", page)
        it = [f for f in langfeatures.features("it") if f.key == "translation"][0]
        self.assertIn("The made-up translator of the tests", it.says)
        fa = [f for f in langfeatures.features("fa") if f.key == "translation"][0]
        self.assertNotIn("made-up", fa.says)

    def test_it_is_known_nowhere_but_the_registry_and_its_file(self):
        """Nothing outside the registry and the made-up provider's own files knows it: no file of Parseh names it
        (every text file of the repository but the tests, as the three names' scan below reads them).  A document
        that tells how the tests register it (docs/languages.md, docs/words.md) makes nothing so: Markdown is not
        read for it."""
        hits = [rel for rel, text in scanned_files() if "fixedline" in text and not rel.endswith(".md")]
        self.assertEqual(hits, [])


# ---------------------------------------------------------------- the three names
# S1 5.1: "Find them all: `getmt`, `mt.js`, `/mt/`, "bergamot", "Mozilla", "Firefox".  Afterwards those three names
# appear only in the provider's own module, its licence entry and the guide's page about it."  THE THREE NAMES are
# the last three, the ones the brief quotes as names: the engine, the models' maker, the browser whose service they
# come from.  The first three are search words for finding the users, and the brief itself keeps them where they
# are -- `/mt/` "has shipped" and stays (5.1, "On disk"), lib/mt.js is the page's one function (5.1, "today the
# bergamot worker of lib/mt.js"), getmt "becomes that provider's module".  That every user reaches them only through
# the seam is Seam below.
NAMES = re.compile(r"bergamot|mozilla|firefox", re.I)
# where they may stand: the provider's own module and page-side adapter, its licence entries (lib/notices.py's
# table of licence links, the guide's licences page) and the guide's page about it
ALLOWED = {"lib/getmt.py", "lib/getmt.js", "html-guide/markdown/lookup-and-languages/translation-model.md",
           "html-guide/markdown/reference/licences.md"}
# HISTORY, not a user of the translator: what earlier releases did, in their own words
HISTORY = {"CHANGELOG.md", "html-guide/markdown/reference/whats-new.md"}
# NOT PARSEH'S OWN WORDS, or made from files that are scanned: the tests (they name the provider they test, and
# browsers' user agents -- this file is one), the guide's site (built by html-guide/build.py from
# html-guide/markdown, which is scanned), what others wrote and Parseh carries (MathJax, the fonts, the speech
# models' assets), and the folders of a person's things that a checkout may hold beside the software
NOT_SCANNED = ("tests/", "html-guide/site/", "lib/mathjax/", "lib/fonts/", "lib/speechmodel-assets/",
               "node_modules/", "__pycache__/", ".git/", ".claude/")
# a checkout with no git (a copy, an unpacked release): every file but these folders, where a person's things are
DATA = ("books", "config", "corpus", "dict", "mt", "words", "exercises", "clips", "arasaac", "texmf", "anki",
        "markdown/library", "markdown/latex", "youtube/videos", "youtube/anki", ".tmp", ".tls")
# the same words in other senses: Mozilla's Common Voice (a collection of sentences) and the terms it is published
# under, the Data Collective, the MPL's address, a browser's user agent -- and Firefox the browser, which is a name
# of the translator only beside a word of translating on its own line ("engine" there may be the browser's own).
# Mozilla is the MODELS' MAKER everywhere else, with or without a word of translating beside it.
OTHER = re.compile(r"Mozilla\s+Common\s+Voice|Mozilla\s+Data\s+Collective|mozilla\.org/MPL|Mozilla/5\.0"
                   r"|Mozilla's\s+request\s+not\s+to\s+re-share\s+its\s+datasets"
                   # a0.8.3, yt-firefox-link: Mozilla as the Parseh link extension's signer, its store and its tool
                   r"|Mozilla\s+(?:has\s+)?sign(?:s|ed)\b|signed\s+by\s+Mozilla|with\s+Mozilla\b"
                   r"|Mozilla(?:'s)?\s+signature|Mozilla's[\s#]+(?:store|tool|declaration)"
                   r"|addons\.mozilla\.org|mozilla\\?\.rsa", re.I)
NEAR_BROWSER = re.compile(r"translat|\bmodels?\b|\bservice\b", re.I)


def repository_files():
    """Every file of the repository by its path from REPO: git's list (tracked, and new files git does not
    ignore), or with no git every file outside DATA and the dot-folders."""
    try:
        got = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=str(REPO),
                             capture_output=True, check=True).stdout.decode("utf-8", "replace")
        names = [n for n in got.split("\0") if n]
    except (OSError, subprocess.CalledProcessError):
        names = []
        for p in REPO.rglob("*"):
            rel = p.relative_to(REPO).as_posix()
            if any(rel == d or rel.startswith(d + "/") for d in DATA) or rel.startswith("."):
                continue
            names.append(rel)
    return sorted(n for n in names if (REPO / n).is_file())


def text_of(rel):
    """The file's text, or None for a file that is not text (a NUL in it)."""
    try:
        raw = (REPO / rel).read_bytes()
    except OSError:
        return None
    return None if b"\0" in raw else raw.decode("utf-8", errors="replace")


def scanned_files():
    """[(path, text)] of every text file of Parseh's own that is not ALLOWED or HISTORY."""
    out = []
    for rel in repository_files():
        if rel in ALLOWED or rel in HISTORY or rel.startswith(NOT_SCANNED) or \
                any(("/" + d) in rel for d in NOT_SCANNED[-4:-2]):
            continue
        text = text_of(rel)
        if text is not None:
            out.append((rel, text))
    return out


def is_mention(lines, i):
    """Does line i name the translator?  The engine's name always does; the models' maker wherever no other sense
    holds the word (OTHER, which may run over a line's end); the browser beside a word of translating."""
    line = lines[i]
    if re.search(r"bergamot", line, re.I):
        return True
    prev = lines[i - 1] if i else ""
    nxt = lines[i + 1] if i + 1 < len(lines) else ""
    window = prev + " " + line + " " + nxt
    at = len(prev) + 1
    spans = [m.span() for m in OTHER.finditer(window)]
    for m in NAMES.finditer(line):
        pos = at + m.start()
        if any(a <= pos < b for a, b in spans):
            continue
        if m.group(0).lower() == "mozilla":
            return True
        if m.group(0).lower() == "firefox" and NEAR_BROWSER.search(OTHER.sub(" ", line)):
            return True
    return False


def translator_mentions(files=None):
    """[(file, line number, line)] where the three names stand as the translator's."""
    out = []
    for rel, text in (scanned_files() if files is None else files):
        lines = text.split("\n")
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
        """The scan is not blind: a line naming the engine, the models' maker with or without a word of translating
        beside it, or the browser beside one, is found; Common Voice, the MPL and the browser alone are not."""
        text = ("one\nThe models are Mozilla's, about 20 MB a pair.\nthe engine is bergamot\n"
                "Mozilla Common Voice sentences are translated by CoVoST.\nIt was tried in Firefox.\n"
                "# Get the files from Mozilla.\nsee https://www.mozilla.org/MPL/2.0/\n"
                "the service Firefox Translations uses\n")
        got = [n for _f, n, _l in translator_mentions([("x.md", text)])]
        self.assertEqual(got, [2, 3, 6, 8])

    def test_every_text_file_of_parseh_is_scanned(self):
        """The places the review found unscanned are scanned: the video door's server, the root page, the guide's
        engine and assets, the workflows, environment.yml, a .yml or an .svg -- and the provider's files are not."""
        names = {rel for rel, _t in scanned_files()}
        for rel in ("youtube/serve.py", "index.html", "html-guide/engine/site.py", "html-guide/assets/guide.js",
                    "environment.yml", ".github/workflows/release.yml", "html-guide/assets/favicon.svg",
                    "lib/lookuppage.py", "lib/sw.js", "lib/mt.js", "lib/translators.py", "serve.py"):
            if (REPO / rel).is_file():
                self.assertIn(rel, names)
        self.assertGreater(len(names), 600, "the whole repository, not a list of folders")
        for rel in ALLOWED | HISTORY:
            self.assertNotIn(rel, names)
        self.assertFalse([n for n in names if n.startswith(("tests/", "html-guide/site/"))])



class Seam(unittest.TestCase):
    """EVERY USER GOES THROUGH THE SEAM (S1 5.1): no file of Parseh but the registry reaches the provider's module
    or its page-side adapter by name; the pages translate only through lib/mt.js (ParsehMT), the offline worker
    refuses the seam's whole address, and a page never names an engine."""

    def test_only_the_registry_imports_the_provider(self):
        imports = re.compile(r"^\s*(?:import\s+[\w\s,]*\bgetmt\b|from\s+getmt\s+import)|importlib\.import_module\(\s*[\"']getmt",
                             re.M)
        hits = [rel for rel, text in scanned_files() if rel.endswith(".py") and imports.search(text)]
        self.assertEqual(hits, [], "a module that reaches the first provider without the registry")
        self.assertIn("getmt", translators.ORDER)

    def test_no_page_loads_the_adapter_or_names_an_engine(self):
        """A page loads the seam (lib/mt.js) and nothing of a provider's: the adapter is served by the seam's own
        address (/mt/api/adapter/<id>.js, from the registry's descriptor), never written in a page; and no script
        outside the seam and the adapters calls ParsehMT.engine or names a provider's id."""
        ids = [p.PROVIDER["id"] for p in translators.providers()]
        engines = [p.PROVIDER["engine"] for p in translators.providers()]
        word = re.compile(r"getmt\.js|ParsehMT\.engine\(|['\"](?:%s)['\"]" % "|".join(map(re.escape, ids + engines)))
        # the adapters themselves: every provider's page-side script, present on this machine or not
        adapters = {p.PROVIDER["script"] for p in translators.every() if p.PROVIDER.get("script")}
        hits = []
        # a provider's own module names itself (docs/languages.md, "Adding a translator", step 1)
        own = {"lib/%s.py" % name for name in translators.ORDER}
        for rel, text in scanned_files():
            if rel in ("lib/mt.js", "lib/translators.py", "serve.py") or rel in own or rel in adapters \
                    or not rel.endswith((".js", ".html", ".py")):
                continue
            for i, line in enumerate(text.split("\n"), 1):
                if word.search(line):
                    hits.append("%s:%d  %s" % (rel, i, line.strip()))
        self.assertEqual(hits, [])

    def test_the_offline_worker_refuses_the_seams_address(self):
        """lib/sw.js keeps nothing of a translator and names none: its one rule refuses the seam's address (mt/,
        translators.URL) offline, which every translator's model, adapter and answer is under."""
        sw = (REPO / "lib" / "sw.js").read_text(encoding="utf-8")
        block = sw[sw.index("const NEEDS_COMPUTER = ["):]
        block = block[:block.index("];")]
        self.assertIn(r"/\/mt\//", block)
        self.assertEqual(translators.URL, "/mt/")
        with tempfile.TemporaryDirectory(dir=TMP_ROOT) as d, \
                mock.patch.object(getmt, "MT_DIR", d), mock.patch.object(getmt, "ENGINE_DIR", d + "/engine"), \
                mock.patch.object(translators, "MT_DIR", d), mock.patch.dict(os.environ, {translators.ENV: ""}):
            old_install(Path(d))
            desc = translators.describe("it", "en")
        for url in list(desc["files"].values()) + [desc["script"]]:
            self.assertTrue(url.startswith(translators.URL), url)


class Harnesses(unittest.TestCase):
    """The harnesses that serve the pages (tests/cardkit_harness.py serve_it, and tests/words_harness.py point,
    which the Words suites build their trees with) point the translators' mt/ at the tree: a page they serve
    never reads the checkout's own mt/ (the review's 5)."""

    def test_point_mt_points_every_module_at_the_tree(self):
        sys.path.insert(0, str(REPO / "tests"))
        import cardkit_harness
        import getsyn
        keep = [mock.patch.object(m, n, getattr(m, n)) for m, n in
                ((getmt, "MT_DIR"), (getmt, "ENGINE_DIR"), (translators, "MT_DIR"), (getsyn, "MT_DIR"), (getsyn, "OUT"))]
        for k in keep:
            k.start()
            self.addCleanup(k.stop)
        # as the checkout has them
        getmt.MT_DIR = translators.MT_DIR = getsyn.MT_DIR = str(REPO / "mt")
        tmp = Path(TMP_ROOT) / "never-made"
        cardkit_harness.point_mt(tmp)
        mt = str(tmp / "root" / "mt")
        self.assertEqual([getmt.MT_DIR, getmt.ENGINE_DIR, translators.MT_DIR, getsyn.MT_DIR, getsyn.OUT],
                         [mt, mt + os.sep + "engine", mt, mt, mt + os.sep + "synonyms.en.json"])
        # a suite that pointed them at its own first keeps it
        getmt.MT_DIR = translators.MT_DIR = "/elsewhere/mt"
        getsyn.MT_DIR = str(REPO / "mt")
        cardkit_harness.point_mt(tmp)
        self.assertEqual([getmt.MT_DIR, translators.MT_DIR, getsyn.MT_DIR], ["/elsewhere/mt"] * 3)

    def test_the_serving_harnesses_call_it(self):
        import ast

        def calls(path, func):
            tree = ast.parse((REPO / "tests" / path).read_text(encoding="utf-8"))
            fn = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == func][0]
            return any(isinstance(c, ast.Call) and getattr(c.func, "attr", getattr(c.func, "id", "")) == "point_mt"
                       for c in ast.walk(fn))
        self.assertTrue(calls("cardkit_harness.py", "serve_it"))
        self.assertTrue(calls("words_harness.py", "point"))

if __name__ == "__main__":
    unittest.main()
