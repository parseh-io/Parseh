#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""OPUS-MT's large models, the app's own translator (a0.8.3, more translators 5.6 (b)): lib/getopusmt.py and its pins,
lib/opusmtpins.py.

    python3 -m unittest discover -s tests -p test_opusmt.py

  * the pins: well formed, and the very ones the conversion wrote (../Parseh-translator-models/pins.json, where that
    folder is beside the checkout); every revision pinned (the owner's upload, 2026-12-11); English to Hindi one of the set;
  * the directions: each of the eleven languages walked both ways with English, and every pair without English --
    each one offered, or refused in a sentence; Japanese refused; nothing offered before the upload, said so;
  * present only in the app mode; registered in the seam, `needs: "app"`, `sentences`;
  * the local folder (PARSEH_OPUSMT_FROM): got through lib/download.py with the hash checks, a file that is not the
    pinned one refused and nothing installed;
  * one model for several directions: fetched once, kept once, counted once (also by the seam's kept()); removing one
    direction keeps the files for the others, the last one takes them;
  * the spec the app receives: read from meta.json, every key docs/app.md lists and the stand-in checks, no other;
  * the licences page: one entry per model, the licence each source model has.

The conversion's own pins and one real meta.json are read where its folder is beside the checkout, or where
OPUSMT_CONVERTED names it; without it those two checks are skipped.  No network: the files are made in a temporary folder under ~/.cache and got from there through file:// addresses.
"""
import hashlib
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
import appmode                                                  # noqa: E402
import download                                                 # noqa: E402
import getmt                                                    # noqa: E402
import getopusmt                                                # noqa: E402
import installed                                                # noqa: E402
import languages                                                # noqa: E402
import notices                                                  # noqa: E402
import opusmtpins                                               # noqa: E402
import translators                                              # noqa: E402

TMP_ROOT = os.environ.get("TMPDIR") or os.path.join(os.path.expanduser("~"), ".cache", "parseh-tests-tmp")
# the conversion's folder (lane 3): beside the checkout, or where OPUSMT_CONVERTED says (a worktree elsewhere)
LANE3 = Path(os.environ.get("OPUSMT_CONVERTED") or installed.beside_checkout("Parseh-translator-models"))
APP = {"PARSEH_APP": "android", "PARSEH_APP_KEY": "k" * 40}
OURS = [c for c in languages.LANGS if c != "en"]
SPEC_KEYS = ["kind", "format", "direction", "encoder", "decoder", "decoder_form", "source_spm", "target_spm", "vocab",
             "vocab_size", "pad_id", "eos_id", "unk_id", "decoder_start_id", "bar_ids", "target_token",
             "target_token_id", "layers", "heads", "head_dim", "d_model", "max_len", "max_ratio", "max_extra", "beams",
             "no_repeat_ngram"]


def made_up_meta(folder):
    """A meta.json with the keys the conversion writes, for the model's directions."""
    dirs = {}
    for d, tok in opusmtpins.PINS[folder]["directions"].items():
        dirs[d] = {"target_token": tok, "target_token_id": 700 + len(dirs) if tok else None}
    return {"format": 1, "name": "parseh/" + folder, "directions": dirs,
            "tokenizer": {"source_spm": "source.spm", "target_spm": "target.spm", "vocab": "vocab.json",
                          "vocab_size": 1000, "unk_token_id": 1},
            "generation": {"decoder_start_token_id": 999, "pad_token_id": 999, "eos_token_id": 0,
                           "bar_from_output": [999], "max_length": 512},
            "model": {"files": {"encoder": "encoder_model.int8.onnx", "decoder": "decoder_model_merged.int8.onnx"},
                      "d_model": 1024, "encoder_layers": 6, "decoder_layers": 6, "attention_heads": 16,
                      "head_dim": 64}}


class Pins(unittest.TestCase):
    def test_well_formed(self):
        self.assertEqual(len(opusmtpins.PINS), 17)
        for folder, pin in opusmtpins.PINS.items():
            self.assertRegex(folder, r"^opus-mt-[a-z_]+-[a-z_]+$")
            self.assertRegex(pin["revision"], r"^[0-9a-f]{40}$", "the commit of the owner's upload")
            self.assertIn(pin["licence"], getopusmt.LICENCES)
            self.assertEqual(set(pin["files"]), set(opusmtpins.FILES))
            for f, (sha, size) in pin["files"].items():
                self.assertRegex(sha, r"^[0-9a-f]{64}$", f)
                self.assertGreater(size, 0)
            # transformer-big models; en->zh is the smaller transformer-base model of 2020 (the owner, 2026-12-12)
            small = folder == "opus-mt-en-zh"
            self.assertGreater(pin["files"]["encoder_model.int8.onnx"][1], 40_000_000 if small else 100_000_000)
            self.assertGreater(pin["files"]["decoder_model_merged.int8.onnx"][1], 80_000_000 if small else 150_000_000)
            for d, tok in pin["directions"].items():
                a, _, b = d.partition("-")
                self.assertIn(a, languages.LANGS)
                self.assertIn(b, languages.LANGS)
                self.assertIn("en", (a, b))
                self.assertTrue(tok is None or re.fullmatch(r">>[a-z_A-Z]+<<", tok), tok)
        # a direction is served by one model only
        every = [d for pin in opusmtpins.PINS.values() for d in pin["directions"]]
        self.assertEqual(len(every), len(set(every)))

    def test_english_to_hindi_is_one_of_the_set(self):
        # the owner, 2026-12-11: "Yes, upload it too" -- no model is optional
        self.assertFalse(any("optional" in p for p in opusmtpins.PINS.values()))
        self.assertEqual(opusmtpins.PINS["opus-mt-deu_eng_fra_por_spa-inc"]["directions"], {"en-hi": ">>hin<<"})

    def test_licences_are_the_source_models(self):
        """The 2024 "tc-bible" models are Apache-2.0, the others CC-BY-4.0 (lane 3's models.json)."""
        for folder, pin in opusmtpins.PINS.items():
            bible = folder in ("opus-mt-deu_eng_fra_por_spa-iir", "opus-mt-ira-deu_eng_fra_por_spa", "opus-mt-inc-en",
                               "opus-mt-deu_eng_fra_por_spa-itc", "opus-mt-roa-en", "opus-mt-gmw-en",
                               "opus-mt-zhx-en", "opus-mt-deu_eng_fra_por_spa-inc")
            self.assertEqual(pin["licence"], "apache-2.0" if bible else "cc-by-4.0", folder)

    @unittest.skipUnless((LANE3 / "pins.json").is_file(), "the conversion's folder is not beside this checkout")
    def test_equal_to_the_conversions_pins(self):
        with io.open(LANE3 / "pins.json", encoding="utf-8") as f:
            theirs = json.load(f)["repos"]
        self.assertEqual(sorted("parseh/" + f for f in opusmtpins.PINS), sorted(theirs))
        for folder, pin in opusmtpins.PINS.items():
            t = theirs["parseh/" + folder]
            self.assertEqual(pin["licence"], t["licence"])
            self.assertEqual(pin["directions"], t["directions"])
            self.assertEqual({f: (v["sha256"], v["size"]) for f, v in t["files"].items()},
                             {f: tuple(v) for f, v in pin["files"].items()})
        with io.open(LANE3 / "models.json", encoding="utf-8") as f:
            models = json.load(f)
        for folder, pin in opusmtpins.PINS.items():
            self.assertEqual(models[folder]["directions"], pin["directions"])


class Base(unittest.TestCase):
    def setUp(self):
        os.makedirs(TMP_ROOT, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="opusmt-", dir=TMP_ROOT))
        self.mt = self.tmp / "mt"
        self.src = self.tmp / "src"
        self.pins = {k: dict(v) for k, v in opusmtpins.PINS.items()}
        self.patches = [mock.patch.object(translators, "MT_DIR", str(self.mt)),
                        mock.patch.object(getmt, "MT_DIR", str(self.mt)),
                        mock.patch.dict(opusmtpins.PINS, self.pins),
                        mock.patch.dict(os.environ, {translators.ENV: "", getopusmt.FROM_ENV: ""})]
        for p in self.patches:
            p.start()
        appmode.reload(APP)

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        appmode.reload()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def local(self, *folders):
        """A local folder with tiny files for these models, pinned by their own hashes.  Every revision is emptied
        first, as tests/fixtures/translators/opusmt_tiny.py does: a model the folder does not hold is then not
        published, so no test fetches from the network."""
        os.environ[getopusmt.FROM_ENV] = str(self.src)
        for folder in opusmtpins.PINS:
            opusmtpins.PINS[folder] = dict(opusmtpins.PINS[folder], revision="")
        for folder in folders:
            d = self.src / folder
            d.mkdir(parents=True, exist_ok=True)
            files = {}
            for f in opusmtpins.FILES:
                data = (json.dumps(made_up_meta(folder)) if f == "meta.json" else "%s %s\n" % (folder, f)).encode()
                (d / f).write_bytes(data)
                files[f] = (hashlib.sha256(data).hexdigest(), len(data))
            opusmtpins.PINS[folder] = dict(opusmtpins.PINS[folder], files=files)


class Directions(Base):
    def test_every_language_both_ways_offered_or_refused_in_words(self):
        """A model not published (its revision empty) is not offered, and each direction says why; the model table
        covers every language but Japanese both ways with English."""
        for folder in opusmtpins.PINS:
            opusmtpins.PINS[folder] = dict(opusmtpins.PINS[folder], revision="")
        for x in OURS:
            for a, b in ((x, "en"), ("en", x)):
                self.assertFalse(getopusmt.can(a, b), (a, b))
                why = getopusmt.why_none(a, b)
                self.assertTrue(why.endswith("."), (a, b))
                if x == "ja":
                    self.assertIsNone(getopusmt.folder_of(a, b))
                    self.assertIn("Japanese", why)
                else:
                    self.assertIsNotNone(getopusmt.folder_of(a, b), (a, b))
                    self.assertIn("not published for Parseh yet", why)
        for a in OURS:
            for b in OURS:
                if a == b:
                    continue
                self.assertFalse(getopusmt.can(a, b))
                self.assertIsNone(getopusmt.folder_of(a, b))
                self.assertIn("Japanese" if "ja" in (a, b) else "to and from English", getopusmt.why_none(a, b))
        self.assertIn("between two languages", getopusmt.why_none("it", "it"))

    def test_once_published_every_direction_of_the_table_is_offered(self):
        for folder in opusmtpins.PINS:
            opusmtpins.PINS[folder] = dict(opusmtpins.PINS[folder], revision="0" * 40)
        offered = sorted("%s-%s" % (a, b) for a in languages.LANGS for b in languages.LANGS if getopusmt.can(a, b))
        want = sorted(["%s-en" % x for x in OURS if x != "ja"] + ["en-%s" % x for x in OURS if x != "ja"])
        self.assertEqual(offered, want)
        self.assertEqual(getopusmt._url("opus-mt-roa-en", "meta.json"),
                         "https://huggingface.co/parseh/opus-mt-roa-en/resolve/" + "0" * 40 + "/meta.json")

    def test_english_to_hindi_is_offered_like_the_others(self):
        self.assertTrue(getopusmt.can("en", "hi"))
        self.assertTrue(getopusmt._url("opus-mt-deu_eng_fra_por_spa-inc", "meta.json").startswith(
            "https://huggingface.co/parseh/opus-mt-deu_eng_fra_por_spa-inc/resolve/c78910eee0558b2b8bda838a8d5d46b0828f6db0/"))

    def test_published_offered_without_the_local_folder(self):
        """The owner's upload: with no PARSEH_OPUSMT_FROM every direction of the table can be got, from Hugging Face."""
        rows = {r["provider"]: r for r in translators.rows("it", "en")}
        self.assertTrue(rows["opusmt"]["can"])
        self.assertTrue(getopusmt._url("opus-mt-roa-en", "meta.json").startswith("https://huggingface.co/parseh/opus-mt-roa-en/resolve/"))

    def test_not_listed_as_broken_when_not_published(self):
        opusmtpins.PINS["opus-mt-roa-en"] = dict(opusmtpins.PINS["opus-mt-roa-en"], revision="")
        rows = {r["provider"]: r for r in translators.rows("it", "en")}
        self.assertIn("opusmt", rows)
        self.assertFalse(rows["opusmt"]["can"])
        self.assertIn("not published", rows["opusmt"]["why_none"])
        self.assertFalse(rows["opusmt"]["installed"])


class Presence(Base):
    def test_present_only_in_the_app_mode(self):
        self.assertTrue(getopusmt.present())
        self.assertIn("opusmt", [translators.pid(p) for p in translators.providers()])
        appmode.reload({})
        self.assertFalse(getopusmt.present())
        self.assertNotIn("opusmt", [translators.pid(p) for p in translators.providers()])
        self.assertIn("opusmt", [p.PROVIDER["id"] for p in translators.every()])

    def test_what_the_seam_is_told(self):
        P = getopusmt.PROVIDER
        self.assertEqual((P["runs"], P["needs"], P["sentences"], P["script"]), ("page", "app", True, "lib/getopusmt.js"))
        self.assertFalse(P.get("shared"), "one model serves some directions, not every one")
        self.assertTrue((REPO / P["script"]).is_file())
        self.assertIn("getopusmt", translators.ORDER)
        self.assertGreater(P["memory"], 600_000_000)
        self.assertIsNone(getopusmt.engine())
        self.assertFalse(translators.noncommercial(P["licence"]))
        # the reliability line claims nothing: a machine, no person -- and nothing about measuring, in any form (the
        # owner, 2026-12-11, phase 2: "remove ... "Parseh has not measured this translator"")
        line = translators.reliability(getopusmt)["reliability"]
        self.assertIn("no person checked it", line)
        for v in translators.reliability(getopusmt).values():
            self.assertNotIn("measured", v)
        for word in ("better", "accurate", "more reliable", "often wrong"):
            self.assertNotIn(word, json.dumps(P))


class LocalFolder(Base):
    def test_got_through_the_same_path_with_the_hash_checks(self):
        self.local("opus-mt-tr-en")
        self.assertTrue(getopusmt.can("tr", "en"))
        self.assertFalse(getopusmt.can("en", "tr"), "a model not in the folder is not offered")
        plan = getopusmt.plan("tr", "en")
        self.assertEqual(plan["download"], getopusmt._pinned_bytes("opus-mt-tr-en"))
        self.assertTrue(plan["measured"])
        fetched = []
        real = download.fetch
        with mock.patch.object(download, "fetch", side_effect=lambda url, dest, **kw: fetched.append(
                (url, kw.get("sha256"))) or real(url, dest, **kw)):
            translators.build("tr", "en", say=lambda _m: None, provider_id="opusmt")
        self.assertEqual(len(fetched), len(opusmtpins.FILES))
        self.assertTrue(all(u.startswith("file://") and sha for u, sha in fetched), fetched)
        self.assertEqual(getopusmt.installed(), [("tr", "en")])
        self.assertTrue(translators.available("tr", "en"))
        self.assertEqual(translators.serving("tr", "en").PROVIDER["id"], "opusmt")
        self.assertFalse((self.mt / "opusmt" / "opus-mt-tr-en.part").exists())

    def test_a_file_not_the_pinned_one_is_refused(self):
        self.local("opus-mt-tr-en")
        (self.src / "opus-mt-tr-en" / "NOTICE").write_text("changed after it was pinned\n")
        with self.assertRaises(SystemExit) as e:
            translators.build("tr", "en", say=lambda _m: None, provider_id="opusmt")
        self.assertIn("not the file Parseh expects", str(e.exception))
        self.assertEqual(getopusmt.installed(), [])
        self.assertFalse((self.mt / "opusmt" / "opus-mt-tr-en").exists())
        self.assertFalse(translators.available("tr", "en"))

    def test_a_missing_file_in_the_folder_offers_nothing(self):
        self.local("opus-mt-tr-en")
        (self.src / "opus-mt-tr-en" / "vocab.json").unlink()
        self.assertFalse(getopusmt.can("tr", "en"))

    def test_a_get_cut_short_is_kept_then_discarded(self):
        self.local("opus-mt-tr-en")
        with mock.patch.object(download, "fetch", side_effect=OSError("the line dropped")):
            with self.assertRaises(SystemExit):
                getopusmt.build("tr", "en", say=lambda _m: None)
        self.assertTrue((self.mt / "opusmt" / "opus-mt-tr-en.part").is_dir())
        getopusmt.discard("tr", "en")
        self.assertFalse((self.mt / "opusmt" / "opus-mt-tr-en.part").exists())


class SharedModel(Base):
    def test_one_model_fetched_once_kept_once_counted_once(self):
        self.local("opus-mt-roa-en")
        calls = []
        real = download.fetch
        with mock.patch.object(download, "fetch", side_effect=lambda url, dest, **kw: calls.append(url) or real(url, dest, **kw)):
            translators.build("it", "en", say=lambda _m: None, provider_id="opusmt")
            self.assertEqual(getopusmt.plan("fr", "en")["download"], 0)
            translators.build("fr", "en", say=lambda _m: None, provider_id="opusmt")
            translators.build("ca", "en", say=lambda _m: None, provider_id="opusmt")
        self.assertEqual(len(calls), len(opusmtpins.FILES), "fetched once for three directions")
        self.assertEqual(getopusmt.installed(), [("ca", "en"), ("fr", "en"), ("it", "en")])
        one = getopusmt._folder_bytes(getopusmt.path_of("opus-mt-roa-en"))
        self.assertEqual(getopusmt.kept(), one)
        self.assertEqual(translators.kept(), one, "the seam counts it once")
        self.assertEqual(sorted(getopusmt.shares("it", "en")), [("ca", "en"), ("fr", "en")])
        row = [r for r in translators.rows("it", "en") if r["provider"] == "opusmt"][0]
        self.assertEqual(sorted(row["keeps_for"]), ["ca-en", "fr-en"])

    def test_removing_one_direction_keeps_the_others(self):
        self.local("opus-mt-roa-en")
        for a in ("it", "fr"):
            translators.build(a, "en", say=lambda _m: None, provider_id="opusmt")
        self.assertEqual(translators.remove("it", "en", provider_id="opusmt"), 0, "the files stay")
        self.assertEqual(getopusmt.installed(), [("fr", "en")])
        self.assertFalse(translators.available("it", "en"))
        self.assertTrue(translators.available("fr", "en"))
        self.assertTrue(getopusmt.whole("opus-mt-roa-en"))
        freed = translators.remove("fr", "en", provider_id="opusmt")
        self.assertGreater(freed, 0)
        self.assertFalse((self.mt / "opusmt" / "opus-mt-roa-en").exists())
        self.assertEqual(getopusmt.installed(), [])


class Spec(Base):
    def test_the_spec_is_meta_json_s_and_docs_app_md_s(self):
        self.local("opus-mt-deu_eng_fra_por_spa-itc")
        translators.build("en", "it", say=lambda _m: None, provider_id="opusmt")
        d = translators.describe("en", "it")
        self.assertEqual((d["provider"], d["needs"], d["sentences"], d["runs"]), ("opusmt", "app", True, "page"))
        self.assertEqual(d["script"], "/mt/api/adapter/opusmt.js")
        self.assertEqual(d["files"]["model"], "mt/opusmt/opus-mt-deu_eng_fra_por_spa-itc")
        spec = d["files"]["spec"]
        self.assertEqual(list(spec), SPEC_KEYS)
        meta = made_up_meta("opus-mt-deu_eng_fra_por_spa-itc")
        self.assertEqual((spec["target_token"], spec["target_token_id"]),
                         (">>ita<<", meta["directions"]["en-it"]["target_token_id"]))
        self.assertEqual((spec["pad_id"], spec["decoder_start_id"], spec["bar_ids"]), (999, 999, [999, 1]),
                         "the pad and the unknown id are never chosen")
        self.assertEqual(spec["beams"], 1)
        # docs/app.md's table lists exactly these keys, and the launcher's stand-in checks exactly these
        doc = (REPO / "docs" / "app.md").read_text(encoding="utf-8")
        table = doc[doc.index("**The `spec`**"):doc.index("**Encoding one sentence**")]
        documented = re.findall(r"^\| ((?:`[a-z_]+`(?:, )?)+) \|", table, re.M)
        keys = [k for row in documented for k in re.findall(r"`([a-z_]+)`", row)]
        self.assertEqual(sorted(keys), sorted(SPEC_KEYS))
        bridge = (REPO / "tests" / "app_bridge.js").read_text(encoding="utf-8")
        listed = re.search(r"var KEYS = \[([^\]]+)\]", bridge).group(1)
        self.assertEqual(sorted(re.findall(r"'([a-z_]+)'", listed)), sorted(SPEC_KEYS))

    def test_one_target_language_has_no_token(self):
        self.local("opus-mt-roa-en")
        translators.build("it", "en", say=lambda _m: None, provider_id="opusmt")
        spec = getopusmt.files("it", "en")["spec"]
        self.assertEqual((spec["target_token"], spec["target_token_id"], spec["direction"]), ("", None, "it-en"))

    @unittest.skipUnless((LANE3 / "dist" / "opus-mt-roa-en" / "meta.json").is_file(), "no converted model beside")
    def test_read_from_a_real_meta_json(self):
        d = self.mt / "opusmt" / "opus-mt-roa-en"
        d.mkdir(parents=True)
        shutil.copy(LANE3 / "dist" / "opus-mt-roa-en" / "meta.json", d / "meta.json")
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        spec = getopusmt.spec("opus-mt-roa-en", "ca-en")
        self.assertEqual(spec["pad_id"], meta["generation"]["pad_token_id"])
        self.assertEqual(spec["vocab_size"], meta["tokenizer"]["vocab_size"])
        self.assertEqual(spec["layers"], meta["model"]["decoder_layers"])
        self.assertIn("use_cache_branch", meta["model"]["decoder_io"]["inputs"])
        self.assertTrue(meta["model"]["decoder_form"].startswith("merged"))


class Licences(Base):
    def test_one_entry_per_model_with_its_licence(self):
        rows = getopusmt.licences()
        self.assertEqual(len(rows), len(opusmtpins.PINS))
        for title, what, whose, licence in rows:
            self.assertIn(licence, notices.LICENCE_URLS)
            self.assertIn("Helsinki-NLP", whose)
        page = "".join(notices._translator_works(notices.credits()))
        for folder in opusmtpins.PINS:
            self.assertIn(folder, page)
        self.assertIn("creativecommons.org/licenses/by/4.0", page)
        guide = (REPO / "html-guide" / "markdown" / "reference" / "licences.md").read_text(encoding="utf-8")
        for folder in opusmtpins.PINS:
            self.assertIn("parseh/" + folder, guide)

    def test_not_on_a_computers_licences_page(self):
        appmode.reload({})
        page = "".join(notices._translator_works(notices.credits()))
        self.assertNotIn("opus-mt-roa-en", page)


if __name__ == "__main__":
    unittest.main()
