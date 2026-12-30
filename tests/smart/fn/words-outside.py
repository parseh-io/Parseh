# SPDX-License-Identifier: GPL-3.0-or-later
"""SENTENCES FROM OUTSIDE TATOEBA (lib/outside/): each collection's reader on small texts written here, what it leaves out
and why, what it says of who wrote them, that a file which is not the one written for is not used, and a big file read in
parts.  The network is made up: web.py for a file fetched whole, Host for one read in parts over a connection kept open."""
import builtins
import contextlib
import collections
import email.message
import gzip
import hashlib
import io
import os
import re
import tarfile
import types
import urllib.error
import zipfile
from pathlib import Path
from unittest.mock import patch

import corpus
import outside
import project
import web
from fn import test
from outside import commonvoice, covost, globalvoices, httpparts, mizan, storybooks, storyweaver, treebank

BASE = "http://127.0.0.1:1"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def refused(fn):
    """What Parseh says as it refuses, or None where it does not."""
    try:
        fn()
    except outside.Refused as e:
        return str(e)


@contextlib.contextmanager
def host(files, redirect=None, whole=(), busy=None):
    """A server of files read in parts: a request for its first byte over urllib, the rest over http.client's connection."""
    h = types.SimpleNamespace(asked=[], opened=0, busy=dict(busy or {}))

    def answer(path, headers):
        rng = headers.get("Range")
        h.asked.append((path, rng))
        if h.busy.get(path):
            h.busy[path] -= 1
            return 503, {"Retry-After": "0"}, b""
        if path in (redirect or {}):
            to, more = redirect[path]
            return 302, dict(more, Location=to), b""
        data = files.get(path)
        if data is None:
            return 404, {}, b""
        if path in whole:
            return 200, {"ETag": '"e1"'}, data
        a, z = (int(x) for x in rng.split("=")[1].split("-"))
        return 206, {"ETag": '"e1"', "Content-Range": "bytes %d-%d/%d" % (a, z, len(data))}, data[a:z + 1]

    def first(req, timeout=None):
        status, more, body = answer(req.full_url[len(BASE):], dict(req.header_items()))
        if status in (200, 206):
            return web.Answer(req.full_url, body, status, more)
        m = email.message.Message()
        for k, v in more.items():
            m[k] = v
        raise urllib.error.HTTPError(req.full_url, status, "no", m, io.BytesIO(b""))

    class Connection:
        def __init__(self, *_a, **_k):
            h.opened += 1

        def request(self, _method, path, headers):
            self.got = answer(path, headers)

        def getresponse(self):
            status, more, body = self.got
            return types.SimpleNamespace(status=status, headers=more, version=11, read=lambda: body, getheader=lambda k, d=None: more.get(k, d))

        def close(self):
            pass
    httpparts._conns.pool = {}
    with patch.object(httpparts, "_plain", types.SimpleNamespace(open=first)), patch.object(httpparts, "http", types.SimpleNamespace(client=types.SimpleNamespace(HTTPConnection=Connection, HTTPException=OSError))), \
            patch.object(httpparts, "_proxied", lambda _url: False):
        yield h


def parts(h):
    return [tuple(int(x) for x in r.split("=")[1].split("-")) for _p, r in h.asked]


# ------------------------------------------------------------ a file read in parts
@test("in parts: only what is asked for crosses the line")
def _(t):
    data = bytes(range(256)) * 4096
    with host({"/f": data}) as h:
        f = httpparts.Remote(BASE + "/f", size=len(data))
        f.prefetch([(1000, 10), (500000, 20)], gap=0)
        got = []
        for at, n in ((1000, 10), (500005, 5)):
            f.seek(at)
            got.append(f.read(n))
        t.eq(got == [data[1000:1010], data[500005:500010]], True, "each part is the file's own bytes at that place")
        t.eq(f.bytes, 1 + 10 + 20, "the first byte, to know the file, and the two parts: nothing more")
    data = bytes(range(256)) * 64
    with host({"/f": data}) as h:
        f = httpparts.Remote(BASE + "/f", size=len(data))
        f.prefetch([(i * 100, 10) for i in range(20)], gap=0, workers=1)
        f.seek(1900)
        t.eq([f.read(10) == data[1900:1910], h.opened], [True, 1], "twenty parts come over one connection, kept open")


@test("in parts: a file that is not the one written for is refused")
def _(t):
    x = b"x" * 100
    with host({"/f": x}):
        t.has(refused(lambda: httpparts.Remote(BASE + "/f", size=99)), "is not the file this Parseh was written for", "of another size")
    with host({"/f": x}, whole={"/f"}):
        t.has(refused(lambda: httpparts.Remote(BASE + "/f", size=100)), "does not send a part of a file", "a server that sends it whole")
    data = b"abc" * 100
    for digest, want in (("0" * 64, "its SHA-256 is"), (sha(data), None)):
        with host({"/store": data}, {"/f": (BASE + "/store", {"X-Linked-ETag": '"%s"' % digest, "X-Linked-Size": "300"})}) as h:
            why = refused(lambda: httpparts.Remote(BASE + "/f", size=300, sha256=sha(data)))
            if want:
                t.has(why, want, "a store that says another digest")
                continue
            f = httpparts.Remote(BASE + "/f", size=300, sha256=sha(data))
            f.seek(3)
            t.eq([why, f.read(3) == b"abc", h.asked[-1][0]], [None, True, "/store"], "the right digest: used, and its parts come from the store")


@test("in parts: outside what is allowed nothing is fetched")
def _(t):
    with host({"/f": b"A" * 1000 + b"B" * 1000 + b"C" * 1000}) as h:
        f = httpparts.Remote(BASE + "/f", size=3000)
        f.allow([(0, 1000), (2000, 1000)])
        f.seek(500)
        t.eq(f.read(2000) == b"A" * 500 + b"\0" * 1000 + b"C" * 500, True, "what may not be fetched is read as zeros")
        t.eq([p for p in parts(h)[1:] if p[0] < 2000 and p[1] >= 1000], [], "and no part of it was asked for")
        try:
            f.prefetch([(1500, 10)], gap=0)
            said = ""
        except ValueError as e:
            said = "refused: %s" % e
        t.has(said, "refused", "asked for beforehand it is an error")


@test("in parts: a busy store is waited for, and not for ever")
def _(t):
    with host({"/f": b"z" * 1000}) as h:
        f = httpparts.Remote(BASE + "/f", size=1000)
        h.busy["/f"] = 2
        f.seek(10)
        t.eq(f.read(5) == b"zzzzz", True, "busy twice, then read")
        h.busy["/f"] = 99
        t.has(refused(lambda: (f.seek(20), f.read(5))), "the server stayed busy", "busy without end: refused, and why")
    t.eq(httpparts.Remote.coalesce([(10, 5), (0, 5), (15, 5), (100, 1)], gap=0), [(0, 5), (10, 10), (100, 1)], "parts that touch are one request")
    t.eq(httpparts.Remote.coalesce([(0, 5), (10, 5)], gap=5), [(0, 15)], "and so are near ones")


# ------------------------------------------------------------ what every collection shares
@test("shared: the script, the mark typed first, what is left out, who asks")
def _(t):
    t.eq([outside.in_script(*x) for x in (("fa", "این کتاب است."), ("fa", "in ketab ast"), ("ca", "Bon dia."), ("ca", "سلام"))],
         [True, False, True, False], "a sentence in another script is not the language's")
    t.eq([outside.rtl_order("ar", ".هذه ملحوظة مهمة"), outside.rtl_order("fa", "!\u200fیه دونه باشی"), outside.rtl_order("en", ".Hello")],
         ["هذه ملحوظة مهمة.", "یه دونه باشی!", ".Hello"], "from right to left, a closing mark typed first goes back to the end")
    c = outside.Counts()
    c.take()
    c.leave("a reason")
    c.leave("a reason")
    t.eq((c["taken"], c.left()), (1, {"a reason": 2}), "what is left out is counted by its reason")
    t.eq([project.GITHUB_URL in outside.UA, outside.UA.startswith("Parseh/")], [True, True], "the servers are told the program and its project, no person")


@test("shared: a file fetched is checked, and not kept")
def _(t):
    web.answers((r"/x\.txt$", b"hello\n"))
    d = str(t.tmp)

    def bad():
        with outside.fetched(BASE + "/x.txt", d, "x.txt", sha256="0" * 64):
            pass
    t.has(refused(bad), "is not the file this Parseh was written for", "another file is not used")
    with outside.fetched(BASE + "/x.txt", d, "x.txt", sha256=sha(b"hello\n")) as p:
        t.eq(Path(p).read_text(), "hello\n", "the right one is read")
    t.eq(os.listdir(d), [], "and nothing of either stays")


# ------------------------------------------------------------ CoVoST
@test("CoVoST: quotation marks the file added are taken off")
def _(t):
    t.eq([covost.unquote(x) for x in ('"""We have killed him""-you and I."', '"Yes, sir"', '"Hello."', '"Hi," he said, "bye."')],
         ['"We have killed him"-you and I.', "Yes, sir", '"Hello."', '"Hi," he said, "bye."'], "the file's own go, the sentence's stay")
    fa = "از جهتی من هم همین‌طور، او گفت."
    rows = {"fa_en": [], "en_fa": [{"file": "common_voice_en_1.mp3", "sentence": '"""In a way, so am I,"" he said."', "translation": fa}]}
    own = {"fa_en": {}, "en_fa": {"common_voice_en_1.mp3": fa}}
    t.eq([p.dst for p in covost.pairs("fa", "en", lambda c: iter(rows[c]), own.get)], ['"In a way, so am I," he said.'], "in the copy's sentence")
    rows = {"ca_en": [{"file": "common_voice_ca_1.mp3", "sentence": "Sí, senyor.", "translation": "Yes, sir."}], "en_ca": []}
    own = {"ca_en": {"common_voice_ca_1.mp3": '"Yes, sir."'}, "en_ca": {}}
    t.eq([p.dst for p in covost.pairs("ca", "en", lambda c: iter(rows[c]), own.get)], ["Yes, sir."], "and in the authors' translation, which is then the same")


@test("CoVoST: which files a pair reads")
def _(t):
    for x in ("fa", "ca", "ar"):
        t.eq([covost.configs(x, "en"), covost.configs("en", x)],
             [[("%s_en" % x, "sentence"), ("en_%s" % x, "translation")], [("%s_en" % x, "translation"), ("en_%s" % x, "sentence")]],
             x + " with English: both directions' files, whichever is learned")
    t.eq([covost.configs(*p) for p in (("hi", "en"), ("ca", "it"), ("ar.egy", "en"))], [[], [], []], "no other pair, nor a variety of Arabic")
    named = {"fa_en", "en_fa", "ca_en", "en_ca", "ar_en", "en_ar"}
    t.eq([set(covost.FILES) == named, set(covost.OWN_SHA256) == named], [True, True], "the six are written down, with the authors' own files")
    names = {"%s-%d" % (sp, n) for sp in covost.SPLITS for n in range(covost.SHARDS)}
    t.eq([c for c, f in covost.FILES.items() if set(f) != names], [], "each with every piece it is made of, and no other")
    t.all([x for f in covost.FILES.values() for x in f.values()], lambda x: x[0] > 0 and re.fullmatch(r"[0-9a-f]{64}", x[1]), "each piece with its size and its digest")
    t.eq(covost.file_url("fa_en", "train", 7), "https://huggingface.co/datasets/fixie-ai/covost2/resolve/"
         "17c8c81e331e7a6929118121771a58c7ef7331d8/fa_en/train-00007-of-00008.parquet", "at a fixed version, eight pieces a part")


@test("CoVoST: what is taken, what is left out, and who is named")
def _(t):
    at = "/x/clips/common_voice_%s.mp3"
    rows = {"ca_en": [{"file": at % f, "sentence": s, "translation": d} for f, s, d in (
        ("ca_1", "Bon dia a tothom.", "Good morning, everyone."), ("ca_2", "Bon dia a tothom.", "Good morning, everyone."),
        ("ca_3", "La reunió és a les cinc.", "The meeting is at five."), ("ca_4", "On és el gat?", "Where is the dog?"), ("ca_5", "Ningú no ho sap.", "Nobody knows."))],
        "en_ca": [{"file": at % "en_9", "sentence": "I like tea.", "translation": "M'agrada el te."}]}
    own = {"ca_en": {"common_voice_ca_1.mp3": "Good morning, everyone.", "common_voice_ca_2.mp3": "Good morning, everyone.",
                     "common_voice_ca_3.mp3": "The meeting is at five.", "common_voice_ca_4.mp3": "Where is the cat?"},
           "en_ca": {"common_voice_en_9.mp3": "M'agrada el te."}}
    c = outside.Counts()
    got = list(covost.pairs("ca", "en", lambda x: iter(rows[x]), own.get, templates=frozenset({"La reunió és a les cinc."}), counts=c))
    t.eq([(p.src, p.dst) for p in got], [("Bon dia a tothom.", "Good morning, everyone."), ("M'agrada el te.", "I like tea.")], "the good pairs of both directions")
    t.eq(c.left(), {"the same pair again (another recording)": 1, "written by a template": 1, "not the authors' translation": 1, "not in CoVoST's own file": 1}, "each other one is left out for its reason")
    t.eq((got[0].ref, got[0].group), ("covost:ca_en:common_voice_ca_1", outside.TATOEBA_LEVEL), "where it is from; it stands beside Tatoeba's")
    t.eq(["CC0" in got[0].credit["sentence"], "CoVoST 2 (Wang, Wu, Pino, 2020)" in got[0].credit["translation"]], [True, True], "the sentence's licence, and the translation's authors")
    back = list(covost.pairs("en", "ca", lambda x: iter(rows[x]), own.get))
    t.eq((back[-1].src, back[-1].dst), ("I like tea.", "M'agrada el te."), "English learned: the same, the other way round")


@test("CoVoST: the English sentences are read once for every pair with English")
def _(t):
    tea = "این چای است."
    own = {"fa_en": {"common_voice_fa_1.mp3": "Hello there."}, "en_fa": {"common_voice_en_7.mp3": tea}, "en_ca": {"common_voice_en_7.mp3": "Això és te."}, "ca_en": {}}
    rows = {"fa_en": [{"file": "/c/common_voice_fa_1.mp3", "sentence": "سلام.", "translation": "Hello there."}],
            "en_fa": [{"file": "/c/common_voice_en_7.mp3", "sentence": "This is tea.", "translation": tea}], "ca_en": [], "en_ca": []}
    read, d = [], str(t.tmp)

    def remote(config, split, shard):
        read.append(config)
        return types.SimpleNamespace(bytes=0, config=config if (split, shard) == ("train", 0) else None)

    @contextlib.contextmanager
    def fetched(_url, _workdir, name, **_k):
        yield name.split(".")[1]
    with patch.object(corpus, "CORPUS_DIR", d), patch.object(covost, "remote", remote), patch.object(covost, "read_columns", lambda f: rows[f.config] if f.config else []), \
            patch.object(covost, "own_translations", own.get), patch.object(covost, "available", lambda: (True, "")), patch.object(outside, "fetched", fetched), \
            patch.object(commonvoice, "template_sentences", lambda *_a, **_k: frozenset()):
        t.eq([(p.src, p.dst) for p in covost.fetch_pairs("fa", "en", d)], [("سلام.", "Hello there."), (tea, "This is tea.")], "Persian: both directions")
        t.eq(["en_fa" in read, covost.english_here(), covost.copy_bytes("ca", "en")], [True, True, covost.COPY_BYTES["ca_en"]], "English was read, is kept, and Catalan has only its own to fetch")
        read.clear()
        t.eq([(p.src, p.dst) for p in covost.fetch_pairs("ca", "en", d)], [("Això és te.", "This is tea.")], "Catalan has the English sentence too")
        t.lacks(read + ["-"], "en_ca", "without reading it from the copy again")


@test("CoVoST: the sentence and its translation come in one request")
def _(t):
    # the copy's first group of rows, as its footer says: a page index of 173 bytes lies between the two
    layout = {"client_id": (5831, 6203), "file": (6530, 1136), "audio.bytes": (7851, 4638438), "audio.path": (4646361, 997), "sentence": (4647481, 5229), "translation": (4652883, 5496), "id": (4658550, 937)}
    text = ("file", "sentence", "translation")
    t.eq(covost.joined([layout[k] for k in text], [v for k, v in layout.items() if k not in text]), [(6530, 1136), (4647481, 4652883 + 5496 - 4647481)], "with nothing but an index between them")
    t.eq(covost.joined([(0, 10), (30, 10)], [(15, 5)]), [(0, 10), (30, 10)], "a field nobody wants keeps them apart, however near")
    t.eq(covost.joined([(0, 10), (30, 10)], []), [(0, 40)], "no field between: one request")


@test("CoVoST: the authors' file, and a computer that cannot read the copy")
def _(t):
    p = str(t.tmp / "own.tar.gz")
    Path(p).write_bytes(tar({"covost_v2.fa_en.tsv": "path\ttranslation\tsplit\ncommon_voice_fa_1.mp3\tHello there.\ttrain\n"}))
    t.eq(covost.own_translations(p), {"common_voice_fa_1.mp3": "Hello there."}, "the authors' file, by its recording")
    real = builtins.__import__

    def no_arrow(name, *a, **k):
        if name.startswith("pyarrow"):
            raise ImportError(name)
        return real(name, *a, **k)
    with patch.object(builtins, "__import__", no_arrow):
        ok, why = covost.available()
    t.eq([ok, "CoVoST 2 is left out" in why, "Parquet" in why], [False, True, True], "without the library for its files it is left out, and the page says why")


@test("CoVoST: no recording crosses the line")
def _(t):
    import pyarrow as pa
    import pyarrow.parquet as pq
    n = 300
    table = pa.table({"client_id": ["c%d" % i for i in range(n)], "file": ["/x/common_voice_fa_%d.mp3" % i for i in range(n)],
                      "audio": [{"bytes": hashlib.shake_128(b"%d" % i).digest(5000), "path": "a%d.mp3" % i} for i in range(n)],
                      "sentence": ["جمله شماره %d است." % i for i in range(n)], "translation": ["Sentence number %d." % i for i in range(n)], "id": [str(i) for i in range(n)]})
    buf = io.BytesIO()
    pq.write_table(table, buf, row_group_size=50)
    data = buf.getvalue()
    with host({"/c.parquet": data}) as h, patch.object(httpparts, "WORKERS", 1):
        f = httpparts.Remote(BASE + "/c.parquet", size=len(data))
        rows = covost.read_columns(f)
    t.eq([len(rows), rows[7]], [n, {"file": "/x/common_voice_fa_7.mp3", "sentence": "جمله شماره 7 است.", "translation": "Sentence number 7."}], "every sentence is read, with its translation")
    t.ok(f.bytes < len(data) / 20, "less than a twentieth of the file was fetched", [f.bytes, len(data)])
    audio = covost.column_ranges(pq.ParquetFile(io.BytesIO(data)).metadata, {"audio.bytes", "audio.path", "client_id", "id"})
    t.eq([(p, a) for p in parts(h) for a in audio if p[0] < a[0] + a[1] and a[0] <= p[1]], [], "and not one byte of a recording, nor of who spoke it")


# ------------------------------------------------------------ stories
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


def tar(files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as z:
        for name, text in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(text.encode())
            z.addfile(info, io.BytesIO(text.encode()))
    return buf.getvalue()


@test("stories: page by page, sentence by sentence")
def _(t):
    s = storybooks.parse(STORY_FA)
    t.eq([s["title"], len(s["pages"]), s["meta"]["Translation"], storybooks.is_cc_by(s)], ["مرد بلند", 3, "A Translator", True], "a story: its title, its pages, who made it, its licence")
    stories = {"fa": {"0001": ("global-asp", "0001_x.md", STORY_FA)}, "en": {"0001": ("sbc-source", "0001_y.md", STORY_EN)}}
    c = outside.Counts()
    got = list(storybooks.pairs_from("fa", "en", stories, c))
    t.eq([(p.src, p.dst) for p in got], [("او خیلی بلند بود.", "He was very tall."), ("خانه‌اش کوچک بود.", "His house was small."), ("در خانه‌اش پایین بود.", "Its door was low.")], "a page of as many sentences in both is paired sentence by sentence")
    t.eq(c.left(), {"a page whose sentences do not pair and is too long to be one": 1}, "the page that does not pair is left out")
    t.eq([p.ref for p in got], ["story:0001:1.0", "story:0001:2.1", "story:0001:2.2"], "each says its page and its place")
    t.eq([got[0].credit[k] for k in ("title", "author", "translator", "licence", "source")], ["مرد بلند", "An Author", "A Translator", "CC BY 3.0", "African Storybook"], "and who is to be named")
    b = next(iter(storybooks.pairs_from("en", "fa", stories)))
    t.eq((b.src, b.dst), ("He was very tall.", "او خیلی بلند بود."), "English learned: the same, the other way round")


@test("stories: which ones stay out")
def _(t):
    short = STORY_EN.replace("##\nHis house was small. Its door was low.\n\n", "")
    c = outside.Counts()
    t.eq(list(storybooks.pairs_from("fa", "en", {"fa": {"0001": ("g", "a.md", STORY_FA.replace("[CC-BY]", "[CC-BY-NC]")), "0002": ("g", "b.md", STORY_FA)},
                                                 "en": {"0001": ("s", "a.md", STORY_EN), "0002": ("s", "b.md", short)}}, c)), [], "none of these two is used")
    t.eq(c.left(), {"a story not marked CC BY": 1, "a story whose two texts have a different number of pages": 1}, "one is not free for every use, the other lost a page")


@test("stories: the archive, known by what it holds")
def _(t):
    files, p = {"global-asp-c/fa/0001_x.md": STORY_FA, "global-asp-c/README.md": "x"}, str(t.tmp / "a.tar.gz")
    Path(p).write_bytes(tar(files))
    got, digest = storybooks.read_archive(p, ("fa", "en"))
    t.eq([list(got["fa"]), digest], [["0001"], storybooks.content_digest([("fa/0001_x.md", STORY_FA.encode())])], "its stories, and their digest")
    Path(p).write_bytes(tar(dict(files, **{"global-asp-c/LICENSE": "y"})))
    t.eq(storybooks.read_archive(p, ("fa",))[1], digest, "packed another way, the same stories have the same digest")
    chosen = storybooks.choose({"global-asp": {"fa": {"0001": ("g.md", "G")}}, "sbc-source": {"fa": {"0001": ("s.md", "S")}, "en": {"0001": ("e.md", "E")}},
                                "asp-source": {"en": {"0001": ("a.md", "A")}}}, "fa", "en")
    t.eq([chosen["fa"]["0001"][0], chosen["en"]["0001"][0]], ["global-asp", "sbc-source"], "a story in several copies: Persian from the one without vowel marks, English from the first copy")


@test("stories: StoryWeaver, for Hindi")
def _(t):
    hi = STORY_FA.replace("Language: fa", "Language: hi").replace("او خیلی بلند بود.", "वह बहुत लंबा था।").replace("خانه‌اش کوچک بود. در خانه‌اش پایین بود.", "उसका घर छोटा था। उसका दरवाज़ा नीचा था।")
    g = next(iter(storyweaver.pairs_from("hi", "en", {"hi": {"0001": ("0001_h.md", hi)}, "en": {"0001": ("0001_e.md", STORY_EN)}})))
    t.eq((g.src, g.dst, g.ref), ("वह बहुत लंबा था।", "He was very tall.", "storyweaver:0001:1.0"), "a page, sentence by sentence")
    t.eq([g.credit[k] for k in ("licence", "publisher", "year", "illustrator", "translator")] + ["StoryWeaver" in g.credit["platform"]],
         ["CC BY 4.0", "Pratham Books", "2016", "An Illustrator", "A Translator", True], "everybody its licence asks to name")
    t.eq([list(storyweaver.pairs_from("fa", "en", {})), storyweaver.offered("fa", "en")], [[], False], "for no other language")
    fixed = r"^https://codeload\.github\.com/global-asp/%s/tar\.gz/[0-9a-f]{40}$"
    t.has(storyweaver.archive_url(), re.compile(fixed % "pb-source"), "read from a copy at a fixed version")
    t.ok(re.fullmatch(r"[0-9a-f]{64}", storyweaver.DIGEST), "whose digest is written down", storyweaver.DIGEST)
    t.lacks(storyweaver.archive_url() + storyweaver.story_url("hi", "x.md"), "storyweaver.org", "never from the site itself")
    t.all([storybooks.archive_url(r) for r in storybooks.REPOS], lambda u: re.match(fixed % "[a-z-]+", u), "the other stories too are read at a fixed version")


@test("stories: an archive that is not the one written for is not used")
def _(t):
    archives = {"global-asp": {"global-asp-c/fa/0001_x.md": STORY_FA}, "sbc-source": {"sbc-source-c/en/0001_y.md": STORY_EN},
                "asp-source": {"asp-source-c/en/0002_z.md": STORY_EN.replace("tall", "small")}}
    right = {r: storybooks.content_digest([(n.split("/", 1)[1], x.encode()) for n, x in f.items()]) for r, f in archives.items()}
    hi = {"pb-source-c/hi/0001_h.md": STORY_FA.replace("Language: fa", "Language: hi"), "pb-source-c/en/0001_e.md": STORY_EN}
    web.answers(*[(r"/%s\.tar\.gz$" % r, tar(f)) for r, f in archives.items()], (r"/pb\.tar\.gz$", tar(hi)))
    d = str(t.tmp)

    def fetch(**wrong):
        with patch.object(storybooks, "REPOS", {r: (*storybooks.REPOS[r][:2], wrong.get(r.replace("-", "_"), right[r])) for r in archives}), \
                patch.object(storybooks, "archive_url", lambda r: "%s/%s.tar.gz" % (BASE, r)):
            return list(storybooks.fetch_pairs("fa", "en", d))
    t.eq([fetch()[0].src, os.listdir(d)], ["او خیلی بلند بود.", []], "the ones written for are used, and not kept")
    t.eq([refused(lambda: fetch(sbc_source="0" * 64)), os.listdir(d)], ["the stories of global-asp/sbc-source are not the ones this Parseh was written for, so they were not used", []], "one of three that is another: none is used, and it is named")
    with patch.object(storyweaver, "archive_url", lambda: BASE + "/pb.tar.gz"):
        t.has(refused(lambda: list(storyweaver.fetch_pairs("hi", "en", d))), "are not the ones this Parseh was written for, so they were not used", "StoryWeaver's too")
    t.eq(os.listdir(d), [], "and nothing of it is kept")


# ------------------------------------------------------------ Common Voice
@test("Common Voice: Catalan's sentences made by a template")
def _(t):
    a, b = "Dilluns  a les  cinc.\n\nLa reunió és a les cinc.\n".encode(), "Barcelona és una ciutat.\n".encode()
    web.answers((r"/ca/frases_agenda\.txt$", a), (r"/ca/wikidata_sentences\.txt$", b))
    files, d = {"frases_agenda.txt": (len(a), sha(a)), "wikidata_sentences.txt": (len(b), sha(b))}, str(t.tmp)
    t.has(commonvoice.RAW, "https://raw.githubusercontent.com/common-voice/common-voice/" + commonvoice.COMMIT, "their two lists are read at a fixed version")
    with patch.object(commonvoice, "RAW", BASE + "/"), patch.object(commonvoice, "TEMPLATES", files):
        t.eq([commonvoice.template_sentences(d) == {"Dilluns a les cinc.", "La reunió és a les cinc.", "Barcelona és una ciutat."}, os.listdir(d)], [True, []], "every line of both, and nothing kept")
        files["wikidata_sentences.txt"] = (len(b), "0" * 64)
        t.has(refused(lambda: commonvoice.template_sentences(d)), "is not the file this Parseh was written for", "another list is not used")


@test("Common Voice: its lines, and its files")
def _(t):
    c = outside.Counts()
    got = list(commonvoice.solos_from("fa", "!یه دونه باشی\nاین یک جمله است.\nThis is English.\nاین یک جمله است.\n\n", c))
    t.eq([s.text for s in got], ["یه دونه باشی!", "این یک جمله است."], "each line of the language once, its closing mark at the end")
    t.eq(c.left(), {"not in the language's script": 1, "the same sentence again": 1}, "the others are left out for their reason")
    t.eq([got[1].ref, got[0].credit["licence"], got[0].credit["collection"], got[0].words], ["commonvoice:fa:2", "CC0", "Mozilla Common Voice", None], "its line, its licence, its name; no analysis of its words")
    t.eq([commonvoice.file_url("zh").endswith("/server/data/zh-CN/sentence-collector.txt"), "raw.githubusercontent.com/common-voice/common-voice/" + commonvoice.COMMIT in commonvoice.file_url("fa"), commonvoice.offered("ar.egy")],
         [True, True, False], "Chinese by its own name there; a fixed version; none for a variety of Arabic")
    t.eq([n for n, (_f, _s, x) in commonvoice.FILES.items() if len(x) != 64], [], "each file has its digest")
    t.lacks("".join(commonvoice.file_url(k) for k in commonvoice.FILES), "datacollective", "nothing comes from the Data Collective")


# ------------------------------------------------------------ Global Voices
def story(url, author, translator, body):
    tr = '<TRANSLATOR name="%s" />' % translator if translator else ""
    return ('<?xml version="1.0" encoding="utf-8"?>\n<document>\n<URL>%s</URL>\n<TITLE>\n<s id="1.1">\n'
            ' <w id="w1">A</w> \n <w id="w2">title</w>\n</s></TITLE>\n%s\n<P id="9">\n'
            '<AUTHOR name="%s" />%s</P>\n</document>\n' % (url, body, author, tr))


def said(sid, words):
    """A sentence as OPUS writes it: a space after a word's closing tag where
    the text had one (none before the full stop)."""
    out = []
    for k, w in enumerate(words):
        nxt = words[k + 1] if k + 1 < len(words) else None
        out.append(' <w id="w">%s</w>%s' % (w, " " if nxt not in (None, ".") else ""))
    return '<s id="%s">\n%s\n</s>' % (sid, "\n".join(out))


EN = story("https://globalvoices.org/x/", "Writer", "",
            '<P id="1">%s%s</P><QUOTE>%s</QUOTE><P id="2">%s</P>'
            % (said("2.1", ["The", "rain", "fell", "."]), said("2.2", ["The", "sun", "came", "."]),
               said("3.1", ["A", "tweet", "here", "."]), said("4.1", ["Long", "night", "."])))
CA = story("https://ca.globalvoices.org/x/", "Writer", "Traductora",
            '<P id="1">%s%s</P><QUOTE>%s</QUOTE><P id="2">%s</P>'
            % (said("2.1", ["La", "pluja", "va", "caure", "."]), said("2.2", ["Va", "sortir", "el", "sol", "."]),
               said("3.1", ["Una", "piulada", "."]), said("4.1", ["Nit", "llarga", "."])))
LINKS = ('<?xml version="1.0" encoding="utf-8"?>\n<cesAlign version="1.0">\n'
         '<linkGrp targType="s" fromDoc="ca/x.xml.gz" toDoc="en/x.xml.gz">\n'
         '<link xtargets="1.1;1.1" />\n<link xtargets="2.1;2.1" />\n<link xtargets="2.2;2.2" />\n'
         '<link xtargets="3.1;3.1" />\n<link xtargets="4.1;4.1 2.2" />\n</linkGrp>\n</cesAlign>\n')


def docs(en=None, ca=None):
    return lambda lang, names: {n: globalvoices.story((en or EN if lang == "en" else ca or CA).encode()) for n in names}


@test("Global Voices: a story read")
def _(t):
    s = globalvoices.story(CA.encode())
    t.eq((s["author"], s["translator"], s["url"]), ("Writer", "Traductora", "https://ca.globalvoices.org/x/"), "who wrote it, who translated it, where it is")
    t.eq([s["s"]["3.1"][1], s["s"]["1.1"][1], s["s"]["2.1"]], ["QUOTE", "TITLE", ("La pluja va caure.", "P")], "each sentence, and whether it is a quote or a title")
    s = globalvoices.story(("<document><URL>\n https\n :\n //x\n</URL><P id=\"1\"><s id=\"1.1\"><w>Don</w>\n<w>'t</w>\n<w>go</w>\n<w>(</w>\n<w>now</w>\n<w>)</w>\n<w>.</w>\n</s></P></document>").encode())
    t.eq([s["s"]["1.1"][0], s["url"]], ["Don't go (now).", "https://x"], "a file that kept no spaces gets them back where they belong")
    t.eq(globalvoices.story(b'<?xml version="1.0"?>\n\n'), None, "an empty one is no story")


@test("Global Voices: which sentences pair, and which are left out")
def _(t):
    c = outside.Counts()
    got = globalvoices.candidates("ca", "en", LINKS.encode(), docs(), c)
    t.eq([g[:2] for g in got], [("La pluja va caure.", "The rain fell."), ("Va sortir el sol.", "The sun came.")], "one sentence to one sentence")
    t.eq(c.left(), {"a title, headline or caption": 1, "inside a quote": 1, "not one sentence to one sentence": 1}, "a title, a quote and a sentence made two are left out")
    t.eq([got[0][4]] + [got[0][3][k] for k in ("link", "link_other", "author", "translator")], [False, "https://ca.globalvoices.org/x/", "https://globalvoices.org/x/", "Writer", "Traductora"], "a translation of the other, with both addresses and both people")
    t.eq(globalvoices.candidates("en", "ca", LINKS.encode(), docs())[0][:2], ("The rain fell.", "La pluja va caure."), "English learned: the other way round")
    en = EN.replace('<P id="9">', '<P id="9"><TRANSLATOR name="Translator Two" />')
    t.all(globalvoices.candidates("ca", "en", LINKS.encode(), docs(en=en)), lambda g: g[4], "both sides translated from a third: said to go through it")
    c = outside.Counts()
    t.eq([globalvoices.candidates("ca", "en", LINKS.encode(), docs(ca=CA.replace('<AUTHOR name="Writer" />', "")), c), c.left()], [[], {"a story with no author named": 5}], "a story whose author is not named is not used")


@test("Global Voices: the two sides must say the same")
def _(t):
    base = [("el gat menja peix", "the cat eats fish"), ("el gos menja carn", "the dog eats meat"), ("el gat dorm", "the cat sleeps"), ("el gos dorm", "the dog sleeps"), ("la casa és gran", "the house is big"),
            ("la casa és petita", "the house is small"), ("el peix és petit", "the fish is small"), ("la carn és bona", "the meat is good")] * 3
    m = globalvoices.train(base, "ca", "en")
    good, bad = (globalvoices.meaning_score(m, "ca", "en", *p) for p in (("el gat menja carn", "the cat eats meat"), ("la casa és gran", "the dog eats fish")))
    t.ok(good > globalvoices.MEANING_FLOOR > bad, "trained on pairs that do, the score tells a pair that does from one that does not", [good, bad])
    scored, c = [], outside.Counts()

    def score(_m, _c, _g, src, dst):
        scored.append((src, dst))
        return .9 if src.startswith("La pluja") else globalvoices.MEANING_FLOOR - .01
    with patch.object(globalvoices, "meaning_score", score):
        got = list(globalvoices.pairs("ca", "en", LINKS.encode(), docs(), c))
    t.eq(sorted(scored), [("La pluja va caure.", "The rain fell."), ("Va sortir el sol.", "The sun came.")], "every candidate is asked")
    t.eq([[(p.src, p.dst) for p in got], c.left().get("the two sides do not say the same thing")], [[("La pluja va caure.", "The rain fell.")], 1], "the one under the line is left out, and counted")
    seen, real = [], globalvoices.train

    def train(pairs, code, gloss, extra=()):
        seen.append((len(pairs), len(extra)))
        return real(pairs, code, gloss, extra)
    with patch.object(globalvoices, "train", train), patch.object(globalvoices, "TRAIN_MAX", 1), patch.object(globalvoices, "EXTRA_MAX", 7):
        list(globalvoices.pairs("ca", "en", LINKS.encode(), docs(), extra={("el gat %d" % i, "the cat %d" % i) for i in range(50)}))
    t.eq(seen, [(1, 7)], "it is trained on no more than so many pairs, whatever there are")
    t.eq([globalvoices.evenly(list(range(10)), 4), globalvoices.evenly([1, 2], 4)], [[0, 2, 5, 7], [1, 2]], "taken all along the list")


@test("Global Voices: its files, and the big one read in parts")
def _(t):
    t.eq([globalvoices.link_file("fa", "en"), globalvoices.link_file("ja", "en")], ["en-fa.xml.gz", "en-jp.xml.gz"], "the file of a pair, by the names it has there")
    t.eq([globalvoices.offered(*p) for p in (("ca", "en"), ("en", "hi"), ("ar.egy", "en"), ("fa", "it"))], [True, True, False, False], "with English only, and not for a variety")
    t.eq(globalvoices.FILES["en.zip"][2], None, "the English stories have no digest of the whole: they are read in parts")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for i in range(200):
            z.writestr("GlobalVoices/xml/en/s%03d.xml" % i, EN + "<!-- %s -->" % hashlib.shake_128(b"%d" % i).hexdigest(3000))
    data = buf.getvalue()
    with host({"/en.zip": data}), patch.object(httpparts, "WORKERS", 1):
        r = httpparts.Remote(BASE + "/en.zip", size=len(data))
        got = globalvoices._zip_docs(zipfile.ZipFile(r), "en", ["en/s007.xml.gz", "en/s150.xml.gz"])
    t.eq([sorted(got), got["en/s007.xml.gz"]["author"]], [["en/s007.xml.gz", "en/s150.xml.gz"], "Writer"], "the two stories asked for are read")
    t.ok(r.bytes < len(data) / 10, "less than a tenth of the file was fetched for them", [r.bytes, len(data)])


# ------------------------------------------------------------ Mizan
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


def mizan_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README", "MIZAN.en-fa in Moses format\n")
        for k, i in (("en", 0), ("fa", 1)):
            z.writestr(mizan.MEMBERS[k], "".join(x[i] + "\n" for x in MIZAN_LINES))
    return buf.getvalue()


def read(t, code, gloss, fits=None, keep=None):
    p, c = str(t.tmp / "m.zip"), outside.Counts()
    Path(p).write_bytes(mizan_zip())
    return list(mizan.pairs(code, gloss, mizan.read_zip(p), c, fits, keep=keep)), c


refs = lambda got: [int(p.ref.split(":")[1]) for p in got if p.ref.startswith("mizan:")]      # the lines of the file


@test("Mizan: what is taken, what is left out, both ways")
def _(t):
    en, c = read(t, "en", "fa")
    t.eq(c.left(), dict(collections.Counter(w for _e, _f, w in MIZAN_LINES if w)), "each line that is no good is left out for its reason")
    t.eq([c["taken"], c["lines read"], refs(en)], [4, len(MIZAN_LINES), [1, 11, 12, 14]], "the four good ones, each known by its line of the file")
    fa, _c = read(t, "fa", "en")
    t.eq([(en[0].src, en[0].dst), (fa[0].dst, fa[0].src)], [MIZAN_LINES[0][:2]] * 2, "the language learned comes first, whichever it is")
    t.eq([read(t, "it", "en")[0], [mizan.offered(*p) for p in (("fa", "it"), ("de", "en"), ("fa.x", "en"))]], [[], [False] * 3], "Persian with English only")
    t.eq([fa[-1].src, mizan.mend("زیـاد اسـت\u202c\u200f")], ["برای عبد اللّه، زندگی خیلی شادمانه بود.", "زیاد است"], "letters drawn long and marks of direction are taken out")
    got, c = read(t, "fa", "en", fits=lambda x: len(x.split()) >= 4)
    t.eq([c.left()["outside the length range"], refs(got)], [2, [1, 12, 14]], "too short for the language learned: left out")


@test("Mizan: which side is the translation, and who is named")
def _(t):
    en, fa = read(t, "en", "fa")[0], read(t, "fa", "en")[0]
    t.eq([{p.group for p in en} == {outside.GLOBAL_VOICES}, {p.group for p in fa} == {outside.TRANSLATION_STUDIED}, outside.TRANSLATION_STUDIED > outside.GLOBAL_VOICES],
         [True, True, True], "English learned stands with Global Voices; Persian learned, a translation, after what was written in Persian")
    t.eq([mizan.studied_is_translation("fa", "en"), mizan.studied_is_translation("en", "fa")], [True, False], "the Persian is the translation")
    o = outside.origin_fields(fa[0].credit)
    t.eq([o[k] for k in ("name", "credit", "licence", "link")], ["Mizan", "Mizan (Kashefi 2018), CC BY 4.0, from OPUS", "CC BY 4.0", "https://github.com/omidkashefi/Mizan"], "its name, its author, its licence, its address")
    t.has(o["cite"], "Kashefi, O. (2018). MIZAN: a large persian-english parallel corpus. Computing Research Repository, arXiv:1801.02107", "the paper its author asks to cite")
    t.has(o["cite"], "Thanks to OPUS for providing this service", "and OPUS")
    t.eq("title" in fa[0].credit, False, "no book is named: the file does not say which")


@test("Mizan: the list of the lines checked once")
def _(t):
    # a letter a line of the file: k kept, m the meaning differs, b words run together or split, - never checked
    got, c = read(t, "en", "fa", keep="k" * 10 + "mb" + "k" + "-")
    t.eq(refs(got), [1, 13], "only what it keeps; the first of two equal lines left out, the second is no repeat")
    left = c.left()
    t.eq([left[k] for k in ("the two sides do not say the same thing", "a word run together with the next, or split in two", "not on Mizan's list of checked lines")], [1, 1, 1], "each other for its reason")
    t.eq(refs(read(t, "en", "fa", keep="k" * 5)[0]), [1], "a line past the end of the list is not on it")
    p = t.tmp / "keep.gz"
    p.write_bytes(gzip.compress(b"# made by a test\nkkmb-\n"))
    data = p.read_bytes()
    t.eq(mizan.keep_codes(str(p), (len(data), sha(data))), "kkmb-", "the list, without what is said at its head")
    t.has(refused(lambda: mizan.keep_codes(str(p), (len(data), "0" * 64))), "is not the list this Parseh was written for", "another list is refused")
    t.ok(refused(lambda: mizan.keep_codes(str(t.tmp / "gone.gz"), (len(data), "0" * 64))), "and so is none at all")
    codes = mizan.keep_codes()
    t.eq([len(codes), set(codes) <= set("kmb-"), codes.count("k") > 300_000], [1_021_597, True, True], "the one Parseh ships has a letter for each line of the file")
    t.ok(any("LaBSE" in x and x.startswith("#") for x in gzip.decompress(Path(mizan.KEEP).read_bytes()).decode().split("\n")), "and says how it was made")


@test("Mizan: a stray quotation mark goes, not the sentence")
def _(t):
    t.eq([mizan.mend_quotes(x) for x in ("'Ouch!", "There, there, children to your seats!'", '"Go home.', 'Go home."')], ["Ouch!", "There, there, children to your seats!", "Go home.", "Go home."], "one with no other to close it")
    whole = ["'Do not bandy words with me!' he cried.", "Gian' Battista!", "It was the boys' book.", 'He said "no" twice.', "I can't."]
    t.eq([mizan.mend_quotes(x) for x in whole], whole, "a pair stays, and an apostrophe")


@test("Mizan: the file fetched, and its list")
def _(t):
    size, etag, digest = mizan.FILE
    t.eq([mizan.URL.startswith("https://object.pouta.csc.fi/OPUS-MIZAN/v1/"), size > 50_000_000, bool(re.fullmatch(r"[0-9a-f]{32}", etag)), bool(re.fullmatch(r"[0-9a-f]{64}", digest))], [True] * 4, "OPUS's file, its size and its digests written down")
    data, d = mizan_zip(), t.tmp / "work"
    d.mkdir()

    def fetch(file_sha=None, codes="k" * len(MIZAN_LINES), list_sha=None):
        web.answers((r"/m\.zip$", data))
        k = t.tmp / "keep.gz"
        k.write_bytes(gzip.compress(("# a test's list\n%s\n" % codes).encode()))
        with patch.object(mizan, "KEEP", str(k)), patch.object(mizan, "KEEP_FILE", (k.stat().st_size, list_sha or sha(k.read_bytes()))), \
                patch.object(mizan, "URL", BASE + "/m.zip"), patch.object(mizan, "FILE", (len(data), "e1", file_sha or sha(data))):
            return refs(mizan.fetch_pairs("fa", "en", str(d)))
    t.eq([fetch(), os.listdir(d)], [[1, 11, 12, 13, 14], []], "the file written for is read, and not kept (Persian learned: line 13 repeats no other)")
    t.eq(fetch(codes="k" * 10 + "mk" + "b"), [1, 12], "its list decides")
    t.eq(["is not the file this Parseh was written for" in refused(lambda: fetch(file_sha="0" * 64)), os.listdir(d)], [True, []], "another file is refused, and not kept")
    t.eq(["is not the list this Parseh was written for" in refused(lambda: fetch(list_sha="0" * 64)), web.ASKED], [True, []], "another list is refused before anything is fetched")


# ------------------------------------------------------------ treebanks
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


@test("treebanks: sentences with their words")
def _(t):
    got = list(treebank.solos_from("UD_Catalan-AnCora", "ca_ancora-ud-dev.conllu", CONLLU))
    t.eq([s.text for s in got], ["Vaig anar del mercat a casa.", "Ja està."], "each sentence as it is written")
    t.eq([got[0].words[1], got[0].words[2], got[1].words[1]], [("anar", "anar", "VERB"), ("del", "de+el", "ADP+DET"), ("està", "estar", "VERB")], "each word with its dictionary form and its kind; one made of two is one word")
    t.eq([got[0].ref, got[0].credit["licence"], "Taulé" in got[0].credit["paper"]], ["ud:UD_Catalan-AnCora:dev:s1", "CC BY 4.0", True], "where it is from, its licence, its paper")
    t.eq([treebank.for_language(x) for x in ("fa", "ca", "hi", "ar")], [["UD_Persian-PerDT", "UD_Persian-Seraji"], ["UD_Catalan-AnCora"], [], []], "which languages have one that may be used")
    t.has(treebank.ANCORA_CHANGELOG, "CC BY 4.0", "AnCora's licence, by its own list of changes")
