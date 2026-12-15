# SPDX-License-Identifier: GPL-3.0-or-later
"""The seven readers of sentences from outside Tatoeba (lib/outside/, a0.8.0
words improvements, workstream 6), each on small texts written here, and the
reader of a file in parts against a server on this computer.

    PYTHONPATH=tests python3 -m unittest tests.test_outside

No network: every file is made by the test.  The Parquet tests need pyarrow
and are skipped without it (the same as CoVoST is left out without it).
"""
import gzip
import hashlib
import http.server
import io
import os
import re
import socketserver
import sys
import tarfile
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import outside                                     # noqa: E402
from outside import (commonvoice, covost, globalvoices, httpparts,   # noqa: E402
                     mizan, storybooks, storyweaver, treebank)

try:
    import pyarrow  # noqa: F401
    HAVE_ARROW = True
except Exception:
    HAVE_ARROW = False


# ------------------------------------------------------------ a server
class _Files(http.server.BaseHTTPRequestHandler):
    files = {}            # path -> bytes
    redirect = {}         # path -> (location, headers)
    asked = []            # (path, range or None)
    whole = set()         # paths answered whole whatever was asked

    def log_message(self, *a):
        pass

    busy = {}             # path -> how many more times to answer 503

    def do_GET(self):
        rng = self.headers.get("Range")
        type(self).asked.append((self.path, rng))
        if _Files.busy.get(self.path):
            _Files.busy[self.path] -= 1
            self.send_response(503)
            self.send_header("Retry-After", "0")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path in self.redirect:
            loc, extra = self.redirect[self.path]
            self.send_response(302)
            self.send_header("Location", loc)
            for k, v in extra.items():
                self.send_header(k, v)
            self.end_headers()
            return
        data = self.files.get(self.path)
        if data is None:
            self.send_response(404)
            self.end_headers()
            return
        if rng and self.path not in self.whole:
            a, b = rng.split("=")[1].split("-")
            a, b = int(a), min(int(b), len(data) - 1)
            self.send_response(206)
            self.send_header("Content-Range", "bytes %d-%d/%d" % (a, b, len(data)))
            self.send_header("Content-Length", str(b - a + 1))
            self.send_header("ETag", '"e1"')
            self.end_headers()
            self.wfile.write(data[a:b + 1])
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("ETag", '"e1"')
        self.end_headers()
        self.wfile.write(data)


class _Kept(_Files):
    """The same files over HTTP/1.1, counting the connections opened."""
    protocol_version = "HTTP/1.1"
    opened = 0

    def setup(self):
        type(self).opened += 1
        super().setup()


class Served(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        socketserver.TCPServer.allow_reuse_address = True
        cls.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Files)
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.httpk = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Kept)
        cls.kept = "http://127.0.0.1:%d" % cls.httpk.server_address[1]
        threading.Thread(target=cls.httpk.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for h in (cls.httpd, cls.httpk):
            h.shutdown()
            h.server_close()

    def setUp(self):
        _Files.files, _Files.redirect, _Files.asked, _Files.whole = {}, {}, [], set()
        _Files.busy = {}


class InParts(Served):
    def test_only_the_parts_asked_for_cross_the_line(self):
        data = bytes(range(256)) * 4096          # 1 MiB
        _Files.files["/f"] = data
        f = httpparts.Remote(self.base + "/f", size=len(data))
        f.prefetch([(1000, 10), (500000, 20)], gap=0)
        f.seek(1000)
        self.assertEqual(f.read(10), data[1000:1010])
        f.seek(500005)
        self.assertEqual(f.read(5), data[500005:500010])
        self.assertEqual(f.bytes, 1 + 10 + 20, "the check's one byte and the two parts")

    def test_a_file_of_another_size_is_refused(self):
        _Files.files["/f"] = b"x" * 100
        with self.assertRaises(outside.Refused):
            httpparts.Remote(self.base + "/f", size=99)

    def test_a_server_that_sends_the_whole_file_is_refused(self):
        _Files.files["/f"] = b"x" * 100
        _Files.whole.add("/f")
        with self.assertRaises(outside.Refused):
            httpparts.Remote(self.base + "/f", size=100)

    def test_a_redirect_naming_another_digest_is_refused(self):
        data = b"abc" * 100
        _Files.files["/store"] = data
        sha = hashlib.sha256(data).hexdigest()
        _Files.redirect["/f"] = (self.base + "/store", {"X-Linked-ETag": '"%s"' % ("0" * 64),
                                                         "X-Linked-Size": str(len(data))})
        with self.assertRaises(outside.Refused):
            httpparts.Remote(self.base + "/f", size=len(data), sha256=sha)
        _Files.redirect["/f"] = (self.base + "/store", {"X-Linked-ETag": '"%s"' % sha,
                                                         "X-Linked-Size": str(len(data))})
        f = httpparts.Remote(self.base + "/f", size=len(data), sha256=sha)
        f.seek(3)
        self.assertEqual(f.read(3), b"abc")
        self.assertEqual(_Files.asked[-1][0], "/store", "the parts come from the store")

    def test_outside_what_is_allowed_nothing_is_fetched(self):
        data = b"A" * 1000 + b"B" * 1000 + b"C" * 1000
        _Files.files["/f"] = data
        f = httpparts.Remote(self.base + "/f", size=len(data))
        f.allow([(0, 1000), (2000, 1000)])
        f.seek(500)
        got = f.read(2000)
        self.assertEqual(got, b"A" * 500 + b"\0" * 1000 + b"C" * 500)
        for _p, rng in _Files.asked[1:]:
            a, b = (int(x) for x in rng.split("=")[1].split("-"))
            self.assertFalse(a < 2000 and b >= 1000, rng)
        with self.assertRaises(ValueError):
            f.prefetch([(1500, 10)], gap=0)

    def test_the_parts_share_one_connection_kept_open(self):
        # each part was a connection of its own (a TLS handshake each at the store: half its wait)
        data = bytes(range(256)) * 64
        _Files.files["/f"] = data
        _Kept.opened = 0
        f = httpparts.Remote(self.kept + "/f", size=len(data))
        f.prefetch([(i * 100, 10) for i in range(20)], gap=0, workers=1)
        f.seek(1900)
        self.assertEqual(f.read(10), data[1900:1910])
        self.assertLessEqual(_Kept.opened, 2, "the check's connection and one for the twenty parts")

    def test_a_busy_store_is_waited_for(self):
        data = b"z" * 1000
        _Files.files["/f"] = data
        f = httpparts.Remote(self.base + "/f", size=len(data))
        _Files.busy["/f"] = 2
        with patch.object(httpparts, "BUSY_WAIT", 0.01):
            f.seek(10)
            self.assertEqual(f.read(5), b"zzzzz")
        _Files.busy["/f"] = 99
        with patch.object(httpparts, "BUSY_WAIT", 0.01), self.assertRaises(outside.Refused):
            f.seek(20)
            f.read(5)

    def test_coalesce(self):
        self.assertEqual(httpparts.Remote.coalesce([(10, 5), (0, 5), (15, 5), (100, 1)], gap=0),
                         [(0, 5), (10, 10), (100, 1)])
        self.assertEqual(httpparts.Remote.coalesce([(0, 5), (10, 5)], gap=5), [(0, 15)])


# ------------------------------------------------------------ shared
class Shared(unittest.TestCase):
    def test_script(self):
        self.assertTrue(outside.in_script("fa", "این کتاب است."))
        self.assertFalse(outside.in_script("fa", "in ketab ast"))
        self.assertTrue(outside.in_script("ca", "Bon dia."))
        self.assertFalse(outside.in_script("ca", "سلام"))

    def test_a_closing_mark_typed_first_goes_back_to_the_end(self):
        self.assertEqual(outside.rtl_order("ar", ".هذه ملحوظة مهمة"), "هذه ملحوظة مهمة.")
        self.assertEqual(outside.rtl_order("fa", "!‏یه دونه باشی"), "یه دونه باشی!")
        self.assertEqual(outside.rtl_order("en", ".Hello"), ".Hello")

    def test_counts(self):
        c = outside.Counts()
        c.take()
        c.leave("a reason")
        c.leave("a reason")
        self.assertEqual((c["taken"], c.left()), (1, {"a reason": 2}))


class Fetched(Served):
    def test_a_file_that_does_not_match_is_not_used_and_not_kept(self):
        _Files.files["/x.txt"] = b"hello\n"
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(outside.Refused):
                with outside.fetched(self.base + "/x.txt", td, "x.txt", sha256="0" * 64):
                    pass
            good = hashlib.sha256(b"hello\n").hexdigest()
            with outside.fetched(self.base + "/x.txt", td, "x.txt", sha256=good) as p:
                self.assertEqual(Path(p).read_bytes(), b"hello\n")
            self.assertEqual(os.listdir(td), [], "nothing fetched is kept once read")


# ------------------------------------------------------------ 6.1 CoVoST
class CoVoST(unittest.TestCase):
    def test_a_field_wrapped_in_quotes_is_unquoted(self):
        # fixes.md 22 unquote: the copy's sentence and the authors' translation hold a field as the tab-separated
        # file wrote it
        self.assertEqual(covost.unquote('"""We have killed him""-you and I."'), '"We have killed him"-you and I.')
        self.assertEqual(covost.unquote('"Yes, sir"'), "Yes, sir")
        self.assertEqual(covost.unquote('"Hello."'), '"Hello."')
        self.assertEqual(covost.unquote('"Hi," he said, "bye."'), '"Hi," he said, "bye."')
        rows = {"fa_en": [], "en_fa": [{"file": "common_voice_en_1.mp3",
                                        "sentence": '"""In a way, so am I,"" he said."',
                                        "translation": "از جهتی من هم همین‌طور، او گفت."}]}
        own = {"fa_en": {}, "en_fa": {"common_voice_en_1.mp3": "از جهتی من هم همین‌طور، او گفت."}}
        got = list(covost.pairs("fa", "en", lambda cfg: iter(rows[cfg]), lambda cfg: own[cfg]))
        self.assertEqual(got[0].dst, '"In a way, so am I," he said.')
        rows = {"ca_en": [{"file": "common_voice_ca_1.mp3", "sentence": "Sí, senyor.", "translation": "Yes, sir."}],
                "en_ca": []}
        own = {"ca_en": {"common_voice_ca_1.mp3": '"Yes, sir."'}, "en_ca": {}}
        got = list(covost.pairs("ca", "en", lambda cfg: iter(rows[cfg]), lambda cfg: own[cfg]))
        self.assertEqual([p.dst for p in got], ["Yes, sir."], "the authors' quoted field is the same translation")

    def test_which_configs_a_pair_reads(self):
        # 6.1: Persian, Catalan and Arabic, each with English, both directions; the copy's configs fa_en, en_fa,
        # ca_en, en_ca, ar_en, en_ar
        for lang in ("fa", "ca", "ar"):
            self.assertEqual(covost.configs(lang, "en"), [("%s_en" % lang, "sentence"), ("en_%s" % lang, "translation")])
            self.assertEqual(covost.configs("en", lang), [("%s_en" % lang, "translation"), ("en_%s" % lang, "sentence")])
        self.assertEqual(covost.configs("hi", "en"), [])
        self.assertEqual(covost.configs("ca", "it"), [])
        self.assertEqual(covost.configs("ar.egy", "en"), [], "a variety is not CoVoST's standard Arabic")
        named = {"fa_en", "en_fa", "ca_en", "en_ca", "ar_en", "en_ar"}
        self.assertEqual(set(covost.FILES), named)
        self.assertEqual(set(covost.OWN_SHA256), named)
        # every file the reader asks for (file_url: each split's shards) has its size and digest, and no other
        for cfg, files in covost.FILES.items():
            self.assertEqual(set(files), {"%s-%d" % (sp, n) for sp in covost.SPLITS for n in range(covost.SHARDS)}, cfg)
            for name, (size, sha) in files.items():
                self.assertTrue(size > 0 and re.fullmatch(r"[0-9a-f]{64}", sha), (cfg, name))
        # "Persian into English has eight files a split", at the fixed commit
        self.assertEqual(covost.SHARDS, 8)
        self.assertEqual(covost.file_url("fa_en", "train", 7),
                         "https://huggingface.co/datasets/fixie-ai/covost2/resolve/"
                         "17c8c81e331e7a6929118121771a58c7ef7331d8/fa_en/train-00007-of-00008.parquet")

    def rows(self):
        return {
            "ca_en": [
                {"file": "/x/clips/common_voice_ca_1.mp3", "sentence": "Bon dia a tothom.", "translation": "Good morning, everyone."},
                {"file": "/x/clips/common_voice_ca_2.mp3", "sentence": "Bon dia a tothom.", "translation": "Good morning, everyone."},
                {"file": "/x/clips/common_voice_ca_3.mp3", "sentence": "La reunió és a les cinc.", "translation": "The meeting is at five."},
                {"file": "/x/clips/common_voice_ca_4.mp3", "sentence": "On és el gat?", "translation": "Where is the dog?"},
                {"file": "/x/clips/common_voice_ca_5.mp3", "sentence": "Ningú no ho sap.", "translation": "Nobody knows."},
            ],
            "en_ca": [
                {"file": "/x/clips/common_voice_en_9.mp3", "sentence": "I like tea.", "translation": "M'agrada el te."},
            ]}

    def own(self):
        return {"ca_en": {"common_voice_ca_1.mp3": "Good morning, everyone.",
                          "common_voice_ca_2.mp3": "Good morning, everyone.",
                          "common_voice_ca_3.mp3": "The meeting is at five.",
                          "common_voice_ca_4.mp3": "Where is the cat?"},
                "en_ca": {"common_voice_en_9.mp3": "M'agrada el te."}}

    def test_every_check(self):
        rows, own = self.rows(), self.own()
        c = outside.Counts()
        got = list(covost.pairs("ca", "en", lambda cfg: iter(rows[cfg]), lambda cfg: own[cfg],
                                templates=frozenset({"La reunió és a les cinc."}), counts=c))
        self.assertEqual([(p.src, p.dst) for p in got],
                         [("Bon dia a tothom.", "Good morning, everyone."), ("M'agrada el te.", "I like tea.")])
        self.assertEqual(c.left(), {"the same pair again (another recording)": 1,
                                    "written by a template": 1,
                                    "not the authors' translation": 1,
                                    "not in CoVoST's own file": 1})
        self.assertEqual(got[0].ref, "covost:ca_en:common_voice_ca_1")
        self.assertEqual(got[0].group, outside.TATOEBA_LEVEL)
        self.assertIn("CC0", got[0].credit["sentence"])
        self.assertIn("CoVoST 2 (Wang, Wu, Pino, 2020)", got[0].credit["translation"])
        # the reverse pair reads the same configs, sides swapped
        back = list(covost.pairs("en", "ca", lambda cfg: iter(rows[cfg]), lambda cfg: own[cfg]))
        self.assertEqual([(p.src, p.dst) for p in back][-1], ("I like tea.", "M'agrada el te."))

    def test_the_english_sentences_are_read_once_for_every_pair_with_english(self):
        import contextlib
        import corpus
        own = {"fa_en": {"common_voice_fa_1.mp3": "Hello there."},
               "en_fa": {"common_voice_en_7.mp3": "این چای است."},
               "en_ca": {"common_voice_en_7.mp3": "Això és te."}, "ca_en": {}}
        rows = {"fa_en": [{"file": "/c/common_voice_fa_1.mp3", "sentence": "سلام.", "translation": "Hello there."}],
                "en_fa": [{"file": "/c/common_voice_en_7.mp3", "sentence": "This is tea.",
                           "translation": "این چای است."}],
                "ca_en": [], "en_ca": []}
        read = []

        def remote(config, split, shard):
            import types
            read.append(config)
            return types.SimpleNamespace(bytes=0, config=config if (split, shard) == ("train", 0) else None)

        @contextlib.contextmanager
        def fetched(url, workdir, name, **k):
            yield name.split(".")[1]

        with tempfile.TemporaryDirectory() as td, \
                patch.object(corpus, "CORPUS_DIR", td), patch.object(covost, "remote", remote), \
                patch.object(covost, "read_columns", lambda f: rows[f.config] if f.config else []), \
                patch.object(covost, "own_translations", lambda cfg: own[cfg]), \
                patch.object(covost, "available", lambda: (True, "")), \
                patch.object(outside, "fetched", fetched), \
                patch("outside.commonvoice.template_sentences", lambda *a, **k: frozenset()):
            got = [(p.src, p.dst) for p in covost.fetch_pairs("fa", "en", td)]
            self.assertEqual(got, [("سلام.", "Hello there."), ("این چای است.", "This is tea.")])
            self.assertIn("en_fa", read)
            self.assertTrue(covost.english_here())
            self.assertEqual(covost.copy_bytes("ca", "en"), covost.COPY_BYTES["ca_en"])
            read.clear()
            got = [(p.src, p.dst) for p in covost.fetch_pairs("ca", "en", td)]
            self.assertEqual(got, [("Això és te.", "This is tea.")])
            self.assertNotIn("en_ca", read, "English is not read from the copy a second time")

    def test_the_sentence_and_its_translation_come_in_one_request(self):
        # the copy's first row group, as its footer says (en_ca validation 0, read 4 December 2026): a page
        # index of 173 bytes lies between the sentence and the translation, and they were two requests
        layout = {"client_id": (5831, 6203), "file": (6530, 1136), "audio.bytes": (7851, 4638438),
                  "audio.path": (4646361, 997), "sentence": (4647481, 5229), "translation": (4652883, 5496),
                  "id": (4658550, 937)}
        want = [layout[k] for k in ("file", "sentence", "translation")]
        others = [v for k, v in layout.items() if k not in ("file", "sentence", "translation")]
        self.assertEqual(covost.joined(want, others), [(6530, 1136), (4647481, 4652883 + 5496 - 4647481)])
        # a field between two wanted ones keeps them apart, however near
        self.assertEqual(covost.joined([(0, 10), (30, 10)], [(15, 5)]), [(0, 10), (30, 10)])
        self.assertEqual(covost.joined([(0, 10), (30, 10)], []), [(0, 40)])

    def test_the_authors_file(self):
        with tempfile.TemporaryDirectory() as td:
            tsv = b"path\ttranslation\tsplit\ncommon_voice_fa_1.mp3\tHello there.\ttrain\n"
            p = os.path.join(td, "covost_v2.fa_en.tsv.tar.gz")
            with tarfile.open(p, "w:gz") as tar:
                info = tarfile.TarInfo("covost_v2.fa_en.tsv")
                info.size = len(tsv)
                tar.addfile(info, io.BytesIO(tsv))
            self.assertEqual(covost.own_translations(p), {"common_voice_fa_1.mp3": "Hello there."})

    def test_without_the_library_the_page_is_told_why(self):
        import builtins
        real = builtins.__import__

        def no_arrow(name, *a, **k):
            if name.startswith("pyarrow"):
                raise ImportError(name)
            return real(name, *a, **k)
        builtins.__import__ = no_arrow
        try:
            ok, why = covost.available()
        finally:
            builtins.__import__ = real
        self.assertFalse(ok)
        self.assertIn("CoVoST 2 is left out", why)
        self.assertIn("Parquet", why)


@unittest.skipUnless(HAVE_ARROW, "pyarrow is not installed")
class CoVoSTParquet(Served):
    def test_no_recording_crosses_the_line(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        n = 300
        noise = [os.urandom(5000) for _ in range(n)]
        table = pa.table({
            "client_id": ["c%d" % i for i in range(n)],
            "file": ["/x/common_voice_fa_%d.mp3" % i for i in range(n)],
            "audio": [{"bytes": noise[i], "path": "a%d.mp3" % i} for i in range(n)],
            "sentence": ["جمله شماره %d است." % i for i in range(n)],
            "translation": ["Sentence number %d." % i for i in range(n)],
            "id": [str(i) for i in range(n)]})
        buf = io.BytesIO()
        pq.write_table(table, buf, row_group_size=50)
        data = buf.getvalue()
        _Files.files["/c.parquet"] = data
        f = httpparts.Remote(self.base + "/c.parquet", size=len(data))
        rows = covost.read_columns(f)
        self.assertEqual(len(rows), n)
        self.assertEqual(rows[7], {"file": "/x/common_voice_fa_7.mp3", "sentence": "جمله شماره 7 است.",
                                   "translation": "Sentence number 7."})
        self.assertLess(f.bytes, len(data) / 20, "the text, not the recordings")

        md = pq.ParquetFile(io.BytesIO(data)).metadata
        audio = covost.column_ranges(md, {"audio.bytes", "audio.path", "client_id", "id"})
        for _p, rng in _Files.asked:
            a, b = (int(x) for x in rng.split("=")[1].split("-"))
            for s, ln in audio:
                self.assertFalse(a < s + ln and s <= b, "a byte of another field was fetched: %s" % rng)


# ------------------------------------------------------------ 6.2 and 6.3 stories
STORY_FA = """# مرد بلند

##
او خیلی بلند بود.

##
خانه‌اش کوچک بود. در خانه‌اش پایین بود.

##
او رفت و در جنگلی بزرگ و دور از همه زندگی کرد و سال‌های بسیار زیادی همان‌جا ماند و هرگز برنگشت.

##
* License: [CC-BY]
* Text: An Author
* Illustration: An Illustrator
* Translation: A Translator
* Language: fa
"""
STORY_EN = """# A tall man

##
He was very tall.

##
His house was small. Its door was low.

##
He left. He lived in a big forest far from everyone for many years and never came back home again.

##
* License: [CC-BY]
* Text: An Author
* Illustration: An Illustrator
* Language: en
"""


def _tar(files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, text in files.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


class Stories(unittest.TestCase):
    def test_a_story_parsed(self):
        s = storybooks.parse(STORY_FA)
        self.assertEqual(s["title"], "مرد بلند")
        self.assertEqual(len(s["pages"]), 3)
        self.assertEqual(s["meta"]["Translation"], "A Translator")
        self.assertTrue(storybooks.is_cc_by(s))

    def test_pages_pair_sentence_by_sentence_or_whole_or_not_at_all(self):
        stories = {"fa": {"0001": ("global-asp", "0001_x.md", STORY_FA)},
                   "en": {"0001": ("sbc-source", "0001_y.md", STORY_EN)}}
        c = outside.Counts()
        got = list(storybooks.pairs_from("fa", "en", stories, c))
        self.assertEqual([(p.src, p.dst) for p in got],
                         [("او خیلی بلند بود.", "He was very tall."),
                          ("خانه‌اش کوچک بود.", "His house was small."),
                          ("در خانه‌اش پایین بود.", "Its door was low.")])
        self.assertEqual(c.left(), {"a page whose sentences do not pair and is too long to be one": 1})
        self.assertEqual([p.ref for p in got], ["story:0001:1.0", "story:0001:2.1", "story:0001:2.2"])
        cred = got[0].credit
        self.assertEqual((cred["title"], cred["author"], cred["translator"], cred["licence"], cred["source"]),
                         ("مرد بلند", "An Author", "A Translator", "CC BY 3.0", "African Storybook"))
        # and the English pack reads the same pages the other way round
        back = list(storybooks.pairs_from("en", "fa", stories))
        self.assertEqual((back[0].src, back[0].dst), ("He was very tall.", "او خیلی بلند بود."))

    def test_non_commercial_and_misaligned_stories_stay_out(self):
        nc = STORY_FA.replace("[CC-BY]", "[CC-BY-NC]")
        short = STORY_EN.replace("##\nHis house was small. Its door was low.\n\n", "")
        c = outside.Counts()
        self.assertEqual(list(storybooks.pairs_from(
            "fa", "en", {"fa": {"0001": ("g", "a.md", nc), "0002": ("g", "b.md", STORY_FA)},
                         "en": {"0001": ("s", "a.md", STORY_EN), "0002": ("s", "b.md", short)}}, c)), [])
        self.assertEqual(c.left(), {"a story not marked CC BY": 1,
                                    "a story whose two texts have a different number of pages": 1})

    def test_the_copy_read_and_the_archive_s_digest(self):
        files = {"global-asp-c/fa/0001_x.md": STORY_FA, "global-asp-c/README.md": "x"}
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "a.tar.gz")
            Path(p).write_bytes(_tar(files))
            got, digest = storybooks.read_archive(p, ("fa", "en"))
            self.assertEqual(list(got["fa"]), ["0001"])
            self.assertEqual(digest, storybooks.content_digest([("fa/0001_x.md", STORY_FA.encode())]))
            # the same stories compressed another way have the same digest
            Path(p).write_bytes(_tar(dict(files, **{"global-asp-c/LICENSE": "y"})))
            self.assertEqual(storybooks.read_archive(p, ("fa",))[1], digest)
        chosen = storybooks.choose({"global-asp": {"fa": {"0001": ("g.md", "G")}},
                                    "sbc-source": {"fa": {"0001": ("s.md", "S")}, "en": {"0001": ("e.md", "E")}},
                                    "asp-source": {"en": {"0001": ("a.md", "A")}, }}, "fa", "en")
        self.assertEqual(chosen["fa"]["0001"][0], "global-asp", "global-asp's Persian, without the vowel marks")
        self.assertEqual(chosen["en"]["0001"][0], "sbc-source")

    def test_storyweaver_hindi_only_and_its_credit(self):
        hi = STORY_FA.replace("Language: fa", "Language: hi").replace("او خیلی بلند بود.", "वह बहुत लंबा था।") \
            .replace("خانه‌اش کوچک بود. در خانه‌اش پایین بود.", "उसका घर छोटा था। उसका दरवाज़ा नीचा था।")
        got = list(storyweaver.pairs_from("hi", "en", {"hi": {"0001": ("0001_h.md", hi)},
                                                       "en": {"0001": ("0001_e.md", STORY_EN)}}))
        self.assertEqual((got[0].src, got[0].dst), ("वह बहुत लंबा था।", "He was very tall."))
        self.assertEqual(got[0].ref, "storyweaver:0001:1.0")
        cred = got[0].credit
        for k, v in (("licence", "CC BY 4.0"), ("publisher", "Pratham Books"), ("year", "2016"),
                     ("illustrator", "An Illustrator"), ("translator", "A Translator")):
            self.assertEqual(cred[k], v)
        self.assertIn("StoryWeaver", cred["platform"])
        self.assertEqual(list(storyweaver.pairs_from("fa", "en", {})), [])
        self.assertFalse(storyweaver.offered("fa", "en"))

    def test_storyweaver_is_read_from_the_snapshot_at_its_commit_never_the_site(self):
        # 6.3: global-asp/pb-source at a fixed commit, its content digest written; never storyweaver.org
        self.assertRegex(storyweaver.archive_url(),
                         r"^https://codeload\.github\.com/global-asp/pb-source/tar\.gz/[0-9a-f]{40}$")
        self.assertRegex(storyweaver.DIGEST, r"^[0-9a-f]{64}$")
        self.assertNotIn("storyweaver.org", storyweaver.archive_url() + storyweaver.story_url("hi", "x.md"))
        for repo in storybooks.REPOS:
            self.assertRegex(storybooks.archive_url(repo), r"^https://codeload\.github\.com/global-asp/[a-z-]+/tar\.gz/[0-9a-f]{40}$")


class StoriesFetched(Served):
    """6.8: "a file that does not match is not used": the stories' archives are checked by their content digest
    (GitHub makes its archives anew, so not by their bytes)."""

    def serve(self, digest_of):
        archives = {"global-asp": {"global-asp-c/fa/0001_x.md": STORY_FA},
                    "sbc-source": {"sbc-source-c/en/0001_y.md": STORY_EN},
                    "asp-source": {"asp-source-c/en/0002_z.md": STORY_EN.replace("tall", "small")}}
        repos = {}
        for repo, files in archives.items():
            _Files.files["/%s.tar.gz" % repo] = _tar(files)
            slug, commit, _d = storybooks.REPOS[repo]
            repos[repo] = (slug, commit, digest_of(repo, files))
        return [patch.object(storybooks, "REPOS", repos),
                patch.object(storybooks, "archive_url", lambda repo: "%s/%s.tar.gz" % (self.base, repo))]

    def fetch(self, patches):
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        with tempfile.TemporaryDirectory() as td:
            try:
                return list(storybooks.fetch_pairs("fa", "en", td)), None
            except outside.Refused as e:
                return None, str(e)
            finally:
                self.assertEqual(os.listdir(td), [], "nothing fetched is kept")

    @staticmethod
    def right(repo, files):
        return storybooks.content_digest([(n.split("/", 1)[1], t.encode()) for n, t in files.items()])

    def test_the_archives_written_for_are_used(self):
        got, why = self.fetch(self.serve(self.right))
        self.assertIsNone(why)
        self.assertEqual(got[0].src, "او خیلی بلند بود.")

    def test_an_archive_that_is_not_the_one_written_for_is_not_used_and_the_page_is_told(self):
        got, why = self.fetch(self.serve(lambda repo, files: "0" * 64 if repo == "sbc-source" else self.right(repo, files)))
        self.assertIsNone(got, "none of its stories is used")
        self.assertEqual(why, "the stories of global-asp/sbc-source are not the ones this Parseh was written for, "
                              "so they were not used")

    def test_storyweavers_snapshot_that_is_not_the_one_written_for_is_not_used(self):
        hi = STORY_FA.replace("Language: fa", "Language: hi")
        _Files.files["/pb.tar.gz"] = _tar({"pb-source-c/hi/0001_h.md": hi, "pb-source-c/en/0001_e.md": STORY_EN})
        with patch.object(storyweaver, "archive_url", lambda: self.base + "/pb.tar.gz"), \
                tempfile.TemporaryDirectory() as td:
            with self.assertRaises(outside.Refused) as e:
                list(storyweaver.fetch_pairs("hi", "en", td))
            self.assertEqual(os.listdir(td), [])
        self.assertIn("are not the ones this Parseh was written for, so they were not used", str(e.exception))


class Templates(Served):
    def test_catalans_template_sentences_come_from_their_two_files_each_checked(self):
        # 6.1: a CoVoST pair whose Catalan sentence is in frases_agenda.txt or wikidata_sentences.txt is left out;
        # the two files are Common Voice's, at its commit, each checked by its digest
        from outside import commonvoice
        a, b = "Dilluns  a les  cinc.\n\nLa reunió és a les cinc.\n", "Barcelona és una ciutat.\n"
        _Files.files["/ca/frases_agenda.txt"] = a.encode()
        _Files.files["/ca/wikidata_sentences.txt"] = b.encode()
        files = {"frases_agenda.txt": (len(a.encode()), hashlib.sha256(a.encode()).hexdigest()),
                 "wikidata_sentences.txt": (len(b.encode()), hashlib.sha256(b.encode()).hexdigest())}
        with patch.object(commonvoice, "RAW", self.base + "/"), patch.object(commonvoice, "TEMPLATES", files), \
                tempfile.TemporaryDirectory() as td:
            got = commonvoice.template_sentences(td)
            self.assertEqual(got, {"Dilluns a les cinc.", "La reunió és a les cinc.", "Barcelona és una ciutat."})
            self.assertEqual(os.listdir(td), [])
            files["wikidata_sentences.txt"] = (len(b.encode()), "0" * 64)
            with self.assertRaises(outside.Refused):
                commonvoice.template_sentences(td)
        self.assertTrue(commonvoice.RAW.startswith("https://raw.githubusercontent.com/common-voice/common-voice/"
                                                   + commonvoice.COMMIT))


# ------------------------------------------------------------ the agent
class Agent(unittest.TestCase):
    def test_the_agent_names_the_project_not_a_person(self):
        import project
        self.assertIn(project.GITHUB_URL, outside.UA)
        self.assertTrue(outside.UA.startswith("Parseh/"))


# ------------------------------------------------------------ 6.5 Global Voices
def _story(url, author, translator, body):
    tr = '<TRANSLATOR name="%s" />' % translator if translator else ""
    return ('<?xml version="1.0" encoding="utf-8"?>\n<document>\n<URL>%s</URL>\n<TITLE>\n<s id="1.1">\n'
            ' <w id="w1">A</w> \n <w id="w2">title</w>\n</s></TITLE>\n%s\n<P id="9">\n'
            '<AUTHOR name="%s" />%s</P>\n</document>\n' % (url, body, author, tr))


def _s(sid, words):
    """A sentence as OPUS writes it: a space after a word's closing tag where
    the text had one (none before the full stop)."""
    out = []
    for k, w in enumerate(words):
        nxt = words[k + 1] if k + 1 < len(words) else None
        out.append(' <w id="w">%s</w>%s' % (w, " " if nxt not in (None, ".") else ""))
    return '<s id="%s">\n%s\n</s>' % (sid, "\n".join(out))


class GlobalVoices(unittest.TestCase):
    EN = _story("https://globalvoices.org/x/", "Writer", "",
                '<P id="1">%s%s</P><QUOTE>%s</QUOTE><P id="2">%s</P>'
                % (_s("2.1", ["The", "rain", "fell", "."]), _s("2.2", ["The", "sun", "came", "."]),
                   _s("3.1", ["A", "tweet", "here", "."]), _s("4.1", ["Long", "night", "."])))
    CA = _story("https://ca.globalvoices.org/x/", "Writer", "Traductora",
                '<P id="1">%s%s</P><QUOTE>%s</QUOTE><P id="2">%s</P>'
                % (_s("2.1", ["La", "pluja", "va", "caure", "."]), _s("2.2", ["Va", "sortir", "el", "sol", "."]),
                   _s("3.1", ["Una", "piulada", "."]), _s("4.1", ["Nit", "llarga", "."])))
    LINKS = ('<?xml version="1.0" encoding="utf-8"?>\n<cesAlign version="1.0">\n'
             '<linkGrp targType="s" fromDoc="ca/x.xml.gz" toDoc="en/x.xml.gz">\n'
             '<link xtargets="1.1;1.1" />\n<link xtargets="2.1;2.1" />\n<link xtargets="2.2;2.2" />\n'
             '<link xtargets="3.1;3.1" />\n<link xtargets="4.1;4.1 2.2" />\n</linkGrp>\n</cesAlign>\n')

    def docs(self, en=None, ca=None):
        en = en or self.EN
        ca = ca or self.CA

        def docs_of(lang, names):
            return {n: globalvoices.story((en if lang == "en" else ca).encode()) for n in names}
        return docs_of

    def test_a_story_read(self):
        s = globalvoices.story(self.CA.encode())
        self.assertEqual((s["author"], s["translator"], s["url"]), ("Writer", "Traductora", "https://ca.globalvoices.org/x/"))
        self.assertEqual(s["s"]["3.1"][1], "QUOTE")
        self.assertEqual(s["s"]["1.1"][1], "TITLE")
        self.assertEqual(s["s"]["2.1"], ("La pluja va caure.", "P"), "spaces as the file keeps them")
        unspaced = globalvoices.story(('<document><URL>\n https\n :\n //x\n</URL><P id="1"><s id="1.1">'
                                       '<w>Don</w>\n<w>\'t</w>\n<w>go</w>\n<w>(</w>\n<w>now</w>\n<w>)</w>\n'
                                       '<w>.</w>\n</s></P></document>').encode())
        self.assertEqual(unspaced["s"]["1.1"][0], "Don't go (now).")
        self.assertEqual(unspaced["url"], "https://x")
        self.assertIsNone(globalvoices.story(b'<?xml version="1.0"?>\n\n'))

    def test_quotes_titles_and_one_to_two_links_are_left_out(self):
        c = outside.Counts()
        got = globalvoices.candidates("ca", "en", self.LINKS.encode(), self.docs(), c)
        self.assertEqual([(g[0], g[1]) for g in got],
                         [("La pluja va caure.", "The rain fell."), ("Va sortir el sol.", "The sun came.")])
        self.assertEqual(c.left(), {"a title, headline or caption": 1, "inside a quote": 1,
                                    "not one sentence to one sentence": 1})
        self.assertFalse(got[0][4], "one side names no translator: a direct pair")
        cred = got[0][3]
        self.assertEqual((cred["link"], cred["link_other"], cred["author"], cred["translator"]),
                         ("https://ca.globalvoices.org/x/", "https://globalvoices.org/x/", "Writer", "Traductora"))
        # the English pack: the same links, the sides swapped
        back = globalvoices.candidates("en", "ca", self.LINKS.encode(), self.docs())
        self.assertEqual((back[0][0], back[0][1]), ("The rain fell.", "La pluja va caure."))

    def test_translated_on_both_sides_is_pivoted_and_no_author_is_out(self):
        en = self.EN.replace('<P id="9">', '<P id="9"><TRANSLATOR name="Translator Two" />')
        got = globalvoices.candidates("ca", "en", self.LINKS.encode(), self.docs(en=en))
        self.assertTrue(all(g[4] for g in got))
        c = outside.Counts()
        none = self.CA.replace('<AUTHOR name="Writer" />', "")
        self.assertEqual(globalvoices.candidates("ca", "en", self.LINKS.encode(), self.docs(ca=none), c), [])
        self.assertEqual(c.left(), {"a story with no author named": 5})

    def test_the_same_meaning_test(self):
        # a model trained on pairs that say the same thing scores them high,
        # and a pair whose sides say other things low
        base = [("el gat menja peix", "the cat eats fish"), ("el gos menja carn", "the dog eats meat"),
                ("el gat dorm", "the cat sleeps"), ("el gos dorm", "the dog sleeps"),
                ("la casa és gran", "the house is big"), ("la casa és petita", "the house is small"),
                ("el peix és petit", "the fish is small"), ("la carn és bona", "the meat is good")] * 3
        m = globalvoices.train(base, "ca", "en")
        good = globalvoices.meaning_score(m, "ca", "en", "el gat menja carn", "the cat eats meat")
        bad = globalvoices.meaning_score(m, "ca", "en", "la casa és gran", "the dog eats fish")
        self.assertGreater(good, globalvoices.MEANING_FLOOR)
        self.assertLess(bad, globalvoices.MEANING_FLOOR)

    def test_a_pair_whose_sides_the_aligner_finds_saying_other_things_is_left_out(self):
        # 6.5: "a pair is used only when the pack's own aligner finds that the two sides say the same thing";
        # the score itself is test_the_same_meaning_test's, its use here
        scored = []

        def score(model, code, gloss, src, dst):
            scored.append((src, dst))
            return 0.9 if src.startswith("La pluja") else globalvoices.MEANING_FLOOR - 0.01
        c = outside.Counts()
        with patch.object(globalvoices, "meaning_score", score):
            got = list(globalvoices.pairs("ca", "en", self.LINKS.encode(), self.docs(), c))
        self.assertEqual(sorted(scored), [("La pluja va caure.", "The rain fell."), ("Va sortir el sol.", "The sun came.")])
        self.assertEqual([(p.src, p.dst) for p in got], [("La pluja va caure.", "The rain fell.")])
        self.assertEqual(c.left().get("the two sides do not say the same thing"), 1)

    def test_the_aligner_is_trained_on_a_bounded_sample(self):
        # (Spanish's 250,000 candidates and 284,000 Tatoeba pairs, all trained on, held 5.4 GB)
        seen = []
        real = globalvoices.train

        def train(pairs, code, gloss, extra=()):
            seen.append((len(pairs), len(extra)))
            return real(pairs, code, gloss, extra)
        extra = {("el gat %d" % i, "the cat %d" % i) for i in range(50)}
        with patch.object(globalvoices, "train", train), patch.object(globalvoices, "TRAIN_MAX", 1, create=True), \
                patch.object(globalvoices, "EXTRA_MAX", 7, create=True):
            list(globalvoices.pairs("ca", "en", self.LINKS.encode(), self.docs(), extra=extra))
        self.assertEqual(seen, [(1, 7)])
        self.assertEqual(globalvoices.evenly(list(range(10)), 4), [0, 2, 5, 7])
        self.assertEqual(globalvoices.evenly([1, 2], 4), [1, 2])

    def test_which_files(self):
        self.assertEqual(globalvoices.link_file("fa", "en"), "en-fa.xml.gz")
        self.assertEqual(globalvoices.link_file("ja", "en"), "en-jp.xml.gz")
        self.assertTrue(globalvoices.offered("ca", "en"))
        self.assertTrue(globalvoices.offered("en", "hi"))
        self.assertFalse(globalvoices.offered("ar.egy", "en"), "a variety gets only what is written in it")
        self.assertFalse(globalvoices.offered("fa", "it"))
        self.assertIsNone(globalvoices.FILES["en.zip"][2], "the English stories are read in parts")


class GlobalVoicesInParts(Served):
    def test_only_the_stories_linked_are_read_from_the_big_zip(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for i in range(200):
                z.writestr("GlobalVoices/xml/en/s%03d.xml" % i, GlobalVoices.EN + "<!-- %s -->" % os.urandom(3000).hex())
        data = buf.getvalue()
        _Files.files["/en.zip"] = data
        r = httpparts.Remote(self.base + "/en.zip", size=len(data))
        zf = zipfile.ZipFile(r)
        got = globalvoices._zip_docs(zf, "en", ["en/s007.xml.gz", "en/s150.xml.gz"])
        self.assertEqual(sorted(got), ["en/s007.xml.gz", "en/s150.xml.gz"])
        self.assertEqual(got["en/s007.xml.gz"]["author"], "Writer")
        self.assertLess(r.bytes, len(data) / 10)


# ------------------------------------------------------------ Mizan (a0.8.4)
# (English line, Persian line, why it is left out or None), in the file's order: line n is `mizan:<n>`
MIZAN_LINES = [
    ("He was flushed with his success at Taif, and happy.", "او از موفقیت خود در طائف به هیجان آمده و خوشنود بود.", None),
    ("", "اینجا.", "empty"),
    ("and helped her to lie down in a bed", "و به او کمک کرد تا دراز بکشد.", "a fragment, not a whole sentence"),
    ("Scarlett felt her heart begin its mad racing again", "اسکارلت احساس کرد قلبش تپیدن آغاز کرده است.",
     "a fragment, not a whole sentence"),
    ("He stood not on ceremony.", "در معاشرت با مردم بسیار ساده رفتار می‌کرد،", "a fragment, not a whole sentence"),
    (";My dear Jane! ; exclaimed Elizabeth.", "الیزابت گفت: جین عزیز!", "a semicolon where a quotation mark was"),
    ("Where is this prisoner?", "Where is this prisoner?", "not in the language's script"),
    ("Yes.", "بله، من این را می‌دانستم و به او گفتم که فردا صبح زود به خانه‌ی ما بیاید.",
     "the two sides' lengths too far apart"),
    ("He then chose his words with care, and argued shrewdly and long.", "آنگاه.", "the two sides' lengths too far apart"),
    ("It " + "went on and on " * 12 + "forever.", "این " + "ادامه یافت و ادامه یافت " * 12 + "تا ابد.",
     "far longer than the Words door draws"),
    ("Where is this prisoner?", "این اسیر کجاست؟", None),
    ("'Do not bandy words with me!' he cried.", "بانگ زد: با من بحث مکن!", None),
    ("Where is this prisoner?", "آن زندانی کجاست؟", "the same sentence again"),
    ("Life seemed very merry for Abdulla.", "برای عبد اللّه، زندگی خیلی شادمانه بـود.\u202c", None),
]


def _mizan_zip(lines=MIZAN_LINES):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README", "MIZAN.en-fa in Moses format\n")
        z.writestr(mizan.MEMBERS["en"], "".join(e + "\n" for e, _f, _w in lines))
        z.writestr(mizan.MEMBERS["fa"], "".join(f + "\n" for _e, f, _w in lines))
    return buf.getvalue()


class Mizan(unittest.TestCase):
    def read(self, code, gloss, fits=None, keep=None):
        counts = outside.Counts()
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "m.zip")
            Path(p).write_bytes(_mizan_zip())
            got = list(mizan.pairs(code, gloss, mizan.read_zip(p), counts, fits, keep=keep))
        return got, counts

    def test_every_check_counted(self):
        got, counts = self.read("en", "fa")
        want = collections_counter(w for _e, _f, w in MIZAN_LINES if w)
        self.assertEqual(counts.left(), dict(want))
        self.assertEqual(counts["taken"], 4)
        self.assertEqual(counts["lines read"], len(MIZAN_LINES))
        self.assertEqual([p.ref for p in got], ["mizan:1", "mizan:11", "mizan:12", "mizan:14"],
                         "the reference is the line of the file")

    def test_the_side_learned_comes_first_both_ways(self):
        en, _c = self.read("en", "fa")
        fa, _c = self.read("fa", "en")
        self.assertEqual(en[0].src, MIZAN_LINES[0][0])
        self.assertEqual(en[0].dst, MIZAN_LINES[0][1])
        self.assertEqual((fa[0].src, fa[0].dst), (en[0].dst, en[0].src))
        self.assertEqual(self.read("it", "en")[0], [], "Persian with English only")
        self.assertFalse(mizan.offered("fa", "it") or mizan.offered("de", "en") or mizan.offered("fa.x", "en"))

    def test_tatweel_and_direction_marks_are_taken_out(self):
        got, _c = self.read("fa", "en")
        self.assertEqual(got[-1].src, "برای عبد اللّه، زندگی خیلی شادمانه بود.")
        self.assertEqual(mizan.mend("زیـاد اسـت\u202c\u200f"), "زیاد است")

    def test_the_length_range_of_the_side_learned(self):
        got, counts = self.read("fa", "en", fits=lambda t: len(t.split()) >= 4)
        self.assertEqual(counts.left()["outside the length range"], 2)
        self.assertEqual([p.ref for p in got], ["mizan:1", "mizan:12", "mizan:14"])

    def test_rank_by_which_side_is_the_translation(self):
        # the English is the original: where it is learned, level with Global Voices; where Persian is learned the
        # side learned is the translation, after everything written in the language (CoVoST's translated half)
        en, _c = self.read("en", "fa")
        fa, _c = self.read("fa", "en")
        self.assertEqual({p.group for p in en}, {outside.GLOBAL_VOICES})
        self.assertEqual({p.group for p in fa}, {outside.TRANSLATION_STUDIED})
        self.assertGreater(outside.TRANSLATION_STUDIED, outside.GLOBAL_VOICES)
        self.assertTrue(mizan.studied_is_translation("fa", "en"))
        self.assertFalse(mizan.studied_is_translation("en", "fa"))

    def test_the_credit_names_mizan_its_paper_and_opus_and_no_book(self):
        got, _c = self.read("fa", "en")
        o = outside.origin_fields(got[0].credit)
        self.assertEqual(o["name"], "Mizan")
        self.assertEqual(o["credit"], "Mizan (Kashefi 2018), CC BY 4.0, from OPUS")
        self.assertEqual(o["licence"], "CC BY 4.0")
        self.assertEqual(o["link"], "https://github.com/omidkashefi/Mizan")
        self.assertIn("Kashefi, O. (2018). MIZAN: a large persian-english parallel corpus. Computing Research "
                      "Repository, arXiv:1801.02107", o["cite"])
        self.assertIn("Thanks to OPUS for providing this service", o["cite"])
        self.assertNotIn("title", got[0].credit)

    def test_a_line_the_checked_list_does_not_keep_is_left_out(self):
        # the meaning of the two sides and their words were checked once, on the computer Parseh is written on, and
        # only the result ships: a code per line of the file (k kept, m the meaning differs, b words run together
        # or split, - never checked)
        codes = "k" * 10 + "mb" + "k" + "-"
        got, counts = self.read("en", "fa", keep=codes)
        # line 11 left out by the list, so line 13 (the same English) is no repeat any more
        self.assertEqual([p.ref for p in got], ["mizan:1", "mizan:13"])
        left = counts.left()
        self.assertEqual(left["the two sides do not say the same thing"], 1)
        self.assertEqual(left["a word run together with the next, or split in two"], 1)
        self.assertEqual(left["not on Mizan's list of checked lines"], 1)
        got, counts = self.read("en", "fa", keep="k" * 5)
        self.assertEqual([p.ref for p in got], ["mizan:1"], "a line past the list's end is not on it")

    def test_a_stray_quotation_mark_is_taken_out_not_the_sentence(self):
        self.assertEqual(mizan.mend_quotes("'Ouch!"), "Ouch!")
        self.assertEqual(mizan.mend_quotes("There, there, children to your seats!'"),
                         "There, there, children to your seats!")
        self.assertEqual(mizan.mend_quotes('"Go home.'), "Go home.")
        self.assertEqual(mizan.mend_quotes('Go home."'), "Go home.")
        for whole in ("'Do not bandy words with me!' he cried.", "Gian' Battista!", "It was the boys' book.",
                      'He said "no" twice.', "I can't."):
            self.assertEqual(mizan.mend_quotes(whole), whole)

    def test_the_checked_list_is_pinned(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "keep.gz")
            Path(p).write_bytes(gzip.compress(b"# made by a test\nkkmb-\n"))
            data = Path(p).read_bytes()
            self.assertEqual(mizan.keep_codes(p, (len(data), hashlib.sha256(data).hexdigest())), "kkmb-")
            with self.assertRaises(outside.Refused) as e:
                mizan.keep_codes(p, (len(data), "0" * 64))
            self.assertIn("is not the list this Parseh was written for", str(e.exception))
            with self.assertRaises(outside.Refused):
                mizan.keep_codes(os.path.join(td, "gone.gz"), (len(data), "0" * 64))

    def test_the_list_shipped_is_the_one_pinned_and_covers_every_line(self):
        codes = mizan.keep_codes()
        self.assertEqual(len(codes), 1_021_597)
        self.assertLessEqual(set(codes), set("kmb-"))
        self.assertGreater(codes.count("k"), 300_000)
        head = gzip.decompress(Path(mizan.KEEP).read_bytes()).decode("utf-8").split("\n")
        self.assertTrue(any("LaBSE" in h and h.startswith("#") for h in head), "it says how it was made")

    def test_the_file_is_pinned_at_opus(self):
        size, etag, sha = mizan.FILE
        self.assertTrue(mizan.URL.startswith("https://object.pouta.csc.fi/OPUS-MIZAN/v1/"))
        self.assertTrue(size > 50_000_000 and re.fullmatch(r"[0-9a-f]{32}", etag) and re.fullmatch(r"[0-9a-f]{64}", sha))


def collections_counter(it):
    import collections as _c
    return _c.Counter(it)


class MizanFetched(Served):
    def fetch(self, sha, codes="k" * len(MIZAN_LINES), list_sha=None):
        data = _mizan_zip()
        _Files.files["/m.zip"] = data
        with tempfile.TemporaryDirectory() as kd:
            kp = os.path.join(kd, "keep.gz")
            Path(kp).write_bytes(gzip.compress(("# a test's list\n%s\n" % codes).encode()))
            kb = Path(kp).read_bytes()
            pin = (len(kb), list_sha or hashlib.sha256(kb).hexdigest())
            with patch.object(mizan, "KEEP", kp), patch.object(mizan, "KEEP_FILE", pin):
                return self._fetch(sha, data)

    def _fetch(self, sha, data):
        with patch.object(mizan, "URL", self.base + "/m.zip"), \
                patch.object(mizan, "FILE", (len(data), "e1", sha(data))), tempfile.TemporaryDirectory() as td:
            try:
                return list(mizan.fetch_pairs("fa", "en", td)), None
            except outside.Refused as e:
                return None, str(e)
            finally:
                self.assertEqual(os.listdir(td), [], "nothing fetched is kept once read")

    def test_the_file_written_for_is_read(self):
        got, why = self.fetch(lambda d: hashlib.sha256(d).hexdigest())
        self.assertIsNone(why)
        # Persian learned: line 13's Persian is not line 11's, so it is no repeat here
        self.assertEqual([p.ref for p in got], ["mizan:1", "mizan:11", "mizan:12", "mizan:13", "mizan:14"])

    def test_a_file_that_is_not_the_one_written_for_is_refused(self):
        got, why = self.fetch(lambda d: "0" * 64)
        self.assertIsNone(got)
        self.assertIn("is not the file this Parseh was written for", why)

    def test_the_checked_list_decides(self):
        got, why = self.fetch(lambda d: hashlib.sha256(d).hexdigest(), codes="k" * 10 + "mk" + "b")
        self.assertIsNone(why)
        self.assertEqual([p.ref for p in got], ["mizan:1", "mizan:12"])

    def test_a_list_that_is_not_the_one_pinned_is_refused_before_anything_is_fetched(self):
        got, why = self.fetch(lambda d: hashlib.sha256(d).hexdigest(), list_sha="0" * 64)
        self.assertIsNone(got)
        self.assertIn("is not the list this Parseh was written for", why)
        self.assertEqual(_Files.asked, [], "nothing was asked of the network")


# ------------------------------------------------------------ 6.6 Common Voice
class CommonVoice(unittest.TestCase):
    def test_lines_kept_and_left_out(self):
        text = "!یه دونه باشی\nاین یک جمله است.\nThis is English.\nاین یک جمله است.\n\n"
        c = outside.Counts()
        got = list(commonvoice.solos_from("fa", text, c))
        self.assertEqual([s.text for s in got], ["یه دونه باشی!", "این یک جمله است."])
        self.assertEqual(c.left(), {"not in the language's script": 1, "the same sentence again": 1})
        self.assertEqual(got[1].ref, "commonvoice:fa:2")
        self.assertEqual((got[0].credit["licence"], got[0].credit["collection"]), ("CC0", "Mozilla Common Voice"))
        self.assertIsNone(got[0].words)

    def test_which_files(self):
        self.assertTrue(commonvoice.file_url("zh").endswith("/server/data/zh-CN/sentence-collector.txt"))
        self.assertIn("raw.githubusercontent.com/common-voice/common-voice/" + commonvoice.COMMIT,
                      commonvoice.file_url("fa"))
        self.assertFalse(commonvoice.offered("ar.egy"))
        for name, (_folder, _size, sha) in commonvoice.FILES.items():
            self.assertEqual(len(sha), 64, name)
        self.assertNotIn("datacollective", "".join(commonvoice.file_url(k) for k in commonvoice.FILES))


# ------------------------------------------------------------ 6.7 treebanks
CONLLU = """# sent_id = s1
# text = Vaig anar del mercat a casa.
1	Vaig	anar	AUX	_	_	2	aux	_	_
2	anar	anar	VERB	_	_	0	root	_	_
3-4	del	_	_	_	_	_	_	_	_
3	de	de	ADP	_	_	5	case	_	_
4	el	el	DET	_	_	5	det	_	_
5	mercat	mercat	NOUN	_	_	2	obl	_	_
6	a	a	ADP	_	_	7	case	_	_
7	casa	casa	NOUN	_	_	2	obl	_	_
8	.	.	PUNCT	_	_	2	punct	_	_

# sent_id = s2
# text = Ja està.
1	Ja	ja	ADV	_	_	2	advmod	_	_
2	està	estar	VERB	_	_	0	root	_	_
3	.	.	PUNCT	_	_	2	punct	_	_
"""


class Treebanks(unittest.TestCase):
    def test_sentences_with_their_words(self):
        got = list(treebank.solos_from("UD_Catalan-AnCora", "ca_ancora-ud-dev.conllu", CONLLU))
        self.assertEqual([s.text for s in got], ["Vaig anar del mercat a casa.", "Ja està."])
        self.assertEqual(got[0].words[2], ("del", "de+el", "ADP+DET"))
        self.assertEqual(got[0].words[1], ("anar", "anar", "VERB"))
        self.assertEqual(got[1].words[1], ("està", "estar", "VERB"))
        self.assertEqual(got[0].ref, "ud:UD_Catalan-AnCora:dev:s1")
        cred = got[0].credit
        self.assertEqual(cred["licence"], "CC BY 4.0")
        self.assertIn("Taulé", cred["paper"])

    def test_which_treebanks(self):
        self.assertEqual(treebank.for_language("fa"), ["UD_Persian-PerDT", "UD_Persian-Seraji"])
        self.assertEqual(treebank.for_language("ca"), ["UD_Catalan-AnCora"])
        self.assertEqual(treebank.for_language("hi"), [])
        self.assertEqual(treebank.for_language("ar"), [])
        self.assertIn("CC BY 4.0", treebank.ANCORA_CHANGELOG)


if __name__ == "__main__":
    unittest.main()
