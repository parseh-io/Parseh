# SPDX-License-Identifier: GPL-3.0-or-later
"""The seven readers of sentences from outside Tatoeba (lib/outside/, a0.8.0
words improvements, workstream 6), each on small texts written here, and the
reader of a file in parts against a server on this computer.

    PYTHONPATH=tests python3 -m unittest tests.test_outside

No network: every file is made by the test.  The Parquet tests need pyarrow
and are skipped without it (the same as CoVoST is left out without it).
"""
import hashlib
import http.server
import io
import os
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
                     phrasebook, storybooks, storyweaver, treebank)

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
    def test_which_configs_a_pair_reads(self):
        self.assertEqual(covost.configs("fa", "en"), [("fa_en", "sentence"), ("en_fa", "translation")])
        self.assertEqual(covost.configs("en", "fa"), [("fa_en", "translation"), ("en_fa", "sentence")])
        self.assertEqual(covost.configs("hi", "en"), [])
        self.assertEqual(covost.configs("ca", "it"), [])
        self.assertEqual(len(covost.FILES), 6)
        for cfg, files in covost.FILES.items():
            self.assertEqual(len(files), 24, cfg)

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


# ------------------------------------------------------------ 6.4 phrasebooks
PAGE = """Intro text.

==Pronunciation==
; a : not a phrase

==Phrase list==
{{infobox|Common signs|
; OPEN : باز
; CLOSED : بسته}}
===Basics===
; Hello : salâm (سَلام)
; How are you? : hâlè šomâ chetor ast? (حالِ شما چطور است؟)
; My name is ______ . : esmam ______ ast (اسم من ______ است)
; Thank you very much.
: xeyli mamnun (خیلی ممنون)
: merci (مرسی)
; I speak only a little.
: kami harf mizanam
; I can't speak Persian [well].
: nemitavânam [xub] Fârsi harf bezanam (نمی‌توانم [خوب] فارسی حرف بزنم)
'''Good night''': šab bexeyr شب بخیر

==Learning more==
; After : بعد از این
"""
TABLE = """==Hindi Phrases==
{| class="wikitable"
!English
!Hindi
!Pseudo-phoneticisation
|-
|How are you?||आप कैसे हैं?||aap kaise hain
|-
|Hello||नमस्ते||nuh-muhss-teh
|}
==Learning more==
"""


class Phrasebooks(unittest.TestCase):
    def test_what_is_taken_and_what_is_left_out(self):
        c = outside.Counts()
        got = list(phrasebook.pairs_from("fa", "en", PAGE, "Persian phrasebook", 7, c))
        self.assertEqual([(p.src, p.dst) for p in got],
                         [("حالِ شما چطور است؟", "How are you?"),
                          ("خیلی ممنون", "Thank you very much."),
                          ("شب بخیر", "Good night")])
        self.assertEqual(c.left(), {"a one-word entry": 2, "an entry with a blank to fill": 1,
                                    "an entry with only a transliteration": 1,
                                    "an entry with words to choose among": 1})
        self.assertEqual(got[0].group, outside.PHRASEBOOK)
        self.assertEqual(got[0].credit["licence"], "CC BY-SA 4.0")
        self.assertEqual(got[0].credit["link"], "https://en.wikivoyage.org/wiki/Persian_phrasebook")
        self.assertIn("oldid=7", got[0].credit["revision"])
        back = list(phrasebook.pairs_from("en", "fa", PAGE, "Persian phrasebook", 7))
        self.assertEqual((back[0].src, back[0].dst), ("How are you?", "حالِ شما چطور است؟"))

    def test_a_table_and_a_latin_page(self):
        got = list(phrasebook.pairs_from("hi", "en", TABLE, "Hindi phrasebook", 1))
        self.assertEqual([(p.src, p.dst) for p in got], [("आप कैसे हैं?", "How are you?")])
        latin = ("==Phrase list==\n; How are you? : Com estàs? (''kohm uhs-TAHS?'') (informal); "
                 "Com està? (''kohm uhs-TAH?'') (formal)\n; Hello. : Hola. (''OH-lah''). For the formal "
                 "equivalent see below.\n==Learning more==\n")
        got = list(phrasebook.pairs_from("ca", "en", latin, "Catalan phrasebook", 1))
        self.assertEqual([p.src for p in got], ["Com estàs?", "Com està?"])

    def test_a_variety_gets_its_own_page_only(self):
        self.assertEqual(phrasebook.page_for("ar.egy", "en")[1][0], "Egyptian Arabic phrasebook")
        self.assertEqual(phrasebook.page_for("ar", "en")[1][0], "Arabic phrasebook")
        self.assertIsNone(phrasebook.page_for("ar.lev", "en"))
        self.assertIsNone(phrasebook.page_for("fa", "it"))
        self.assertEqual(phrasebook.page_for("en", "fa")[0], "fa")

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
