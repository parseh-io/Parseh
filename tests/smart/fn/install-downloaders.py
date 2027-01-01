# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT EACH BUTTON "GET IT" DOES WITH ITS DOWNLOAD (lib/getdict.py getcorpus.py getmt.py getsyn.py getdecomposition.py getstt.py): its
size said before, one bar, Stop heard in the building too, and nothing half made left.  The network is stood in for at download.fetch;
download.fetch itself: fn/install-download.py."""
import bz2
import hashlib
import io
import json
import os
import re
import tarfile
import threading
from pathlib import Path
from unittest import mock

from fn import ROOT, test

SHAPE = {"download", "measured", "disk_peak", "kept", "have"}
quiet = lambda *_a: None
sha = lambda b: hashlib.sha256(b).hexdigest()
names = lambda folder: sorted(p.name for p in Path(folder).iterdir())


class Bar:
    """The progress and the Stop of one press: Stop at the first word of the phase named, or once `after` files were asked for."""
    def __init__(self, stop_in=None, net=None, after=None):
        self.calls, self.asked = [], 0

        def cancel():
            self.asked += 1
            return any(c[2] == stop_in for c in self.calls) or (after is not None and len(net.calls) > after)
        self.on = {"progress": lambda *c: self.calls.append(c), "cancel": cancel}

    totals = property(lambda self: {c[1] for c in self.calls})
    phases = property(lambda self: [c[2] for i, c in enumerate(self.calls) if not i or self.calls[i - 1][2] != c[2]])
    forward = property(lambda self: [c[0] for c in self.calls] == sorted(c[0] for c in self.calls))


class Net:
    """download.fetch and download.probe over the files of the test: what was asked, and how."""
    def __init__(self, files, size=None):
        self.files, self.calls, self.probed, self.size = files, [], [], size

    def __enter__(self):
        import download
        self.on = [mock.patch.object(download, "fetch", self.fetch), mock.patch.object(download, "probe", self.probe)]
        [p.start() for p in self.on]
        return self

    def __exit__(self, *_a):
        [p.stop() for p in self.on]

    def fetch(self, url, dest, **kw):
        import download
        self.calls.append((url, dest, kw))
        download.check(kw.get("cancel"))
        body = self.files[url.rsplit("/", 1)[-1]]
        if isinstance(body, Exception):
            raise body
        for n in (len(body) // 2, len(body)):
            kw.get("progress") and kw["progress"](n, len(body), kw.get("phase", "download"))
        Path(dest).write_bytes(body)
        return dest

    def probe(self, url, *_a, **_k):
        self.probed.append(url)
        return self.size(url) if callable(self.size) else self.size


def ends(kind, do):
    """What it says as it ends so."""
    try:
        do()
    except kind as e:
        return str(e)
    return "it did not end so"


@test("the bar of what is built from a download")
def _(t):
    import download
    calls, stop = [], threading.Event()
    say = lambda *c: calls.append(c)
    m = download.Meter(say, total=1000)
    for i in range(500):
        m.at(i)
    t.eq(len(calls), 1, "no more than four times a second")
    m.end()
    t.eq(calls[-1], (1000, 1000, "build"), "its end is full")
    m = download.Meter(None, stop, total=10)
    m.at(1)
    stop.set()
    t.eq(ends(download.Cancelled, lambda: m.at(2)), "stopped", "Stop is heard in it")
    del calls[:]
    m = download.Meter(say)
    first, second = m.share(0, 0.25), m.share(0.25, 1.0)
    first(1.0)
    t.clock.move(download.TICK + 0.01)
    second(0.5)
    t.eq(calls, [(250, 1000, "build"), (625, 1000, "build")], "several steps are one bar")
    del calls[:]
    download.shifted(say, 100, 300)(50, 200, "download")
    download.shifted(say, 100, None)(50, 200, "download")
    t.eq((calls, download.shifted(None, 0, 10)), ([(150, 300, "download"), (50, 200, "download")], None), "so are several files, where all their sizes are known")
    t.eq(download.plan(1000, measured=True, kept=400, have=300), {"download": 1000, "measured": True, "disk_peak": 1100, "kept": 400, "have": 300}, "what it needs, said before")
    p = download.plan(None, measured=True)
    t.eq((p["measured"], p["disk_peak"]), (False, None), "a size nobody has is not said to be measured")
    t.eq([download.size_text(n) for n in (0, 5, 17_400, 800_000, 431_200_000)], ["0 kB", "1 kB", "17 kB", "0.8 MB", "431 MB"], "how a size is said")


# ------------------------------------------------- a dictionary
def entry(word, gloss, **more):
    return json.dumps({"word": word, "lang_code": "fa", "pos": "noun", "senses": [dict({"glosses": [gloss]}, **more)]}, ensure_ascii=False)


JSONL = "\n".join([entry("کتاب", "book"), entry("خانه", "house"), entry("کتاب‌ها", "plural of کتاب", form_of=[{"word": "کتاب"}]), ""]).encode()


@test("a dictionary")
def _(t):
    import download
    import getdict as g
    import lookup
    lookup.DICT_DIR = str(t.tmp / "dict")
    out, extract = t.tmp / "out/fa.db", t.tmp / "dict/fa.jsonl"
    p = g.plan("tr", probe=False)
    down, kept = g.MEASURED["tr"][:2]
    t.eq((set(p), p["download"], p["measured"], p["kept"], p["disk_peak"]), (SHAPE, down, True, kept, down + kept), "its size said before, and room for both files")
    t.eq(g.plan("tr", keep=True, probe=False)["kept"], down + kept, "more where the extract is kept")
    with mock.patch.object(g, "MEASURED", {}), Net({}, 91_000_000) as net:
        p = g.plan("fa")
        t.eq((p["download"], p["measured"], p["disk_peak"]), (91_000_000, False, 182_000_000), "one not measured: its server is asked, with room for one as large")
        t.has(net.probed[0], "kaikki.org", "where it comes from")
        t.eq(g.plan("fa", probe=False)["download"], None, "or it is not known")
    out.parent.mkdir()
    out.write_bytes(b"the one before")
    said, build = [], lambda **kw: g.build("fa", out=str(out), say=said.append, **kw)
    with Net({"kaikki.org-dictionary-Persian.jsonl": JSONL}) as net:
        t.eq(ends(download.Cancelled, lambda: build(**Bar("build").on)), "stopped", "Stop while it is built")
        t.eq((out.read_bytes(), names(out.parent), extract.is_file()), (b"the one before", ["fa.db"], True), "leaves the one before, and keeps the download")
        t.eq(build(), 2, "the next press makes it, a plural under its word")
        t.eq((len(net.calls), extract.exists(), "already here" in " ".join(said)), (1, False, True), "from what was kept, which then goes")
        bar = Bar()
        build(**bar.on)
        t.eq((bar.phases, bar.calls[-1]), (["download", "build"], (len(JSONL),) * 2 + ("build",)), "one bar, then the build's, to its end")
        t.eq((net.calls[-1][2]["cancel"], bar.asked > 2), (bar.on["cancel"], True), "Stop is heard in both")
    for name, n in (("fa.jsonl", 10), ("fa.jsonl.part", 5), ("fa.jsonl.part.json", 0)):
        (t.tmp / "dict" / name).write_bytes(b"x" * n)
    t.eq((g.plan("fa", probe=False)["have"], g.discard("fa"), names(t.tmp / "dict")), (10, 15, []), "what is left of a download is counted, and can be thrown away")


# ------------------------------------------------- the sentences
def tar(mode, files):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode=mode) as f:
        for name, text in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(text.encode())
            f.addfile(info, io.BytesIO(text.encode()))
    return out.getvalue()


LEVELS = "user_languages.tar.bz2"
EXPORTS = {LEVELS: tar("w:bz2", {"user_languages.csv": "ita\t5\tann\t\n"}), "ita-eng_links.tsv.bz2": bz2.compress(b"1\t11\n2\t12\n3\t13\n"),
           "ita_sentences_detailed.tsv.bz2": bz2.compress("1\tita\tIl gatto dorme.\n2\tita\tLa casa è grande.\n3\tita\tIl cane corre.\n".encode()),
           "eng_sentences_detailed.tsv.bz2": bz2.compress(b"11\teng\tThe cat sleeps.\n12\teng\tThe house is big.\n13\teng\tThe dog runs.\n")}


@test("the sentences")
def _(t):
    import corpus
    import download
    import getcorpus as g
    corpus.CORPUS_DIR, g.PIVOT_BELOW, g.OUTSIDE = str(t.tmp / "corpus"), 0, False
    p, (down, kept), solo = g.plan("it", "en", probe=False), g.MEASURED[("it", "en")][:2], g.SOLO_MEASURED[("it", "en")]
    t.eq((p["download"], p["measured"], p["kept"]), (down + g.USER_LANGUAGES_BYTES, True, kept + solo), "their size said before")
    t.eq((p["solo"], p["solo_measured"]), (solo, True), "and what those with no translation add, apart")
    t.eq(sorted(SHAPE | {"solo", "solo_measured", "collections", "collections_note", "outside", "outside_kept"} - set(p)), sorted(SHAPE), "with the collections from outside")
    with Net({}, 1_000_000) as net, mock.patch.object(g, "SOLO_MEASURED", {}), mock.patch.object(g, "MEASURED", {}):
        p, whole = g.plan("ar", "en"), 3_000_000 + g.USER_LANGUAGES_BYTES
        t.eq((len(net.probed), p["download"], p["measured"], p["kept"], p["disk_peak"]), (3, whole, False, None, whole + g.BOUND * whole), "a pair not measured: its three files are asked")
        t.eq((p["solo"] > 0, p["solo_measured"]), (True, False), "and the rest is estimated, and said to be")
        net.size = None
        t.eq(g.plan("ar", "en")["download"], None, "or it is not known")
    size = {k: len(v) for k, v in EXPORTS.items()}
    with Net(EXPORTS, lambda url: size[url.rsplit("/", 1)[-1]]) as net:
        t.eq(ends(download.Cancelled, lambda: g.build("it", "en", say=quiet, **Bar("build").on)), "stopped", "Stop while they are built")
        t.eq((names(t.tmp / "corpus"), names(t.tmp / "corpus/_dl")), (["_dl"], sorted(EXPORTS)), "leaves no half of it, and keeps the downloads")
        t.eq((g.plan("it", "en", probe=False)["have"], g.discard("it", "en"), names(t.tmp / "corpus/_dl")), (sum(size.values()),) * 2 + ([],), "counted, and thrown away on request")
        bar, whole = Bar(), sum(size.values()) - size[LEVELS]
        del net.calls[:]
        t.eq(g.build("it", "en", say=quiet, **bar.on), 3, "every pair is there")
        got = [c for c in bar.calls if c[2] == "download"]
        t.eq((bar.phases, {c[1] for c in got}, got[-1][0], bar.calls[-1][0] == bar.calls[-1][1]), (["download", "build"], {whole}, whole, True), "three files are one bar, and the build ends full")
        t.eq({c[2]["cancel"] == bar.on["cancel"] for c in net.calls}, {True}, "Stop is heard in each file")


# ------------------------------------------------- a translation model
@test("a translation model")
def _(t):
    import download
    import getmt as g
    g.MT_DIR, g.ENGINE_DIR = str(t.tmp / "mt"), str(t.tmp / "mt/engine")
    files = {"model.faen.bin": b"M" * 5000, "lex.faen.bin": b"L" * 300, "vocab.faen.spm": b"V" * 200}
    g._records = lambda say=print: [{"fromLang": "fa", "toLang": "en", "fileType": n.split(".")[0], "version": "1.0", "attachment": {"location": "loc/" + n, "filename": n, "hash": sha(b), "size": len(b)}} for n, b in files.items()]
    whole, engine = sum(map(len, files.values())), sum(size for _d, size in g.ENGINE_SHA256.values())
    t.eq((set(g.ENGINE_SHA256), [n for n, (d, size) in g.ENGINE_SHA256.items() if not re.fullmatch("[0-9a-f]{64}", d) or size <= 0]), (set(g.ENGINE_FILES), []), "each file of the program has its digest and size")
    p, models = g.plan("fa", "en", probe=False), g.MEASURED[("fa", "en")] if ("fa", "en") in g.MEASURED else None
    t.eq((SHAPE - set(p), p["measured"], p["program"], p["program_kept"]), (set(), True, engine, engine), "the program that runs it, its share said apart")
    with Net({f: download.Mismatch("its SHA-256 is x") for f in g.ENGINE_FILES}) as net:
        t.has(ends(SystemExit, lambda: g.get_engine(say=quiet)), "SHA-256", "a program that is not the one expected is refused")
        t.eq((net.calls[0][2]["sha256"] in {d for d, _s in g.ENGINE_SHA256.values()}, g.engine_ready(), names(g.ENGINE_DIR)), (True, False, []), "by its digest, and nothing is installed")
    for f in g.ENGINE_FILES:
        Path(g.ENGINE_DIR, f).write_bytes(b"engine")
    q = g.plan("fa", "en", probe=False)
    t.eq((p["download"] - q["download"], q["kept"], models is None or q["download"] in (models,)), (engine, q["download"], True), "once there, the program is not counted again")
    with mock.patch.object(g, "MEASURED", {}):
        t.eq([(g.plan("fa", "en", probe=x)["download"], g.plan("fa", "en", probe=x)["measured"]) for x in (True, False)], [(whole, False), (None, False)], "one not measured: the service's list says")
    part = Path(g.path_for("fa", "en") + ".part")
    with Net(files) as net:
        t.eq(ends(download.Cancelled, lambda: g.build("fa", "en", say=quiet, **Bar(net=net, after=1).on)), "stopped", "Stop at the second file")
        t.eq((len(names(part)), g.available("fa", "en")), (1, False), "keeps the first, and installs nothing")
        bar = Bar()
        g.build("fa", "en", say=quiet, **bar.on)
        t.eq((len(net.calls), part.exists(), g.available("fa", "en")), (4, False, True), "the next press gets the other two")
        t.eq((bar.totals, bar.calls[-1][0], bar.forward), ({whole}, whole, True), "one bar over all of them")
        t.eq([kw["sha256"] == sha(files[os.path.basename(dest)]) for _u, dest, kw in net.calls], [True] * 4, "each checked by its own digest")
    part.mkdir()
    (part / "model.faen.bin.part").write_bytes(b"x" * 10)
    t.eq((g.discard("fa", "en"), part.exists()), (10, False), "what is left of a download is thrown away on request")


# ------------------------------------------------- the synonyms, the characters
@test("the synonyms")
def _(t):
    import download
    import getsyn as g
    g.MT_DIR, g.OUT = str(t.tmp), str(t.tmp / "synonyms.en.json")
    files = dict({"dict/%s.%s" % (a, b): "" for a in ("index", "data") for b in ("noun", "adj", "adv")},
                 **{"dict/index.verb": "begin v 1 0 1 1 00000001  \nstart v 1 0 1 1 00000001  \n", "dict/data.verb": "00000001 03 v 02 begin 0 start 0 000 | x  \n"})
    p = g.plan()
    t.eq((set(p), p["download"], p["measured"]), (SHAPE, g.MEASURED[0], True), "their size said before")
    with Net({"wn3.1.dict.tar.gz": tar("w:gz", files)}) as net:
        t.eq(ends(download.Cancelled, lambda: g.get(say=quiet, **Bar("build").on)), "stopped", "Stop while the table is made")
        t.eq((g.installed(), names(t.tmp)), (False, ["wn3.1.dict.tar.gz"]), "leaves no half of it, and keeps the download")
        g.get(say=quiet)
        t.eq((len(net.calls), g.installed(), names(t.tmp)), (1, True, ["lexnames.en.json", "synonyms.en.json"]), "the next press uses it, and then it goes")
        t.eq(json.loads(Path(g.OUT).read_text())["synonyms"]["begin"], ["start"], "a word has its synonym")
        t.eq((g.plan()["download"], g.plan()["disk_peak"], g.plan(force=True)["download"]), (0, 0, g.MEASURED[0]), "installed: nothing to get, unless it is asked for again")
        bar = Bar()
        g.get(say=quiet, force=True, **bar.on)
        t.eq((net.calls[-1][2]["cancel"], bar.phases, bar.calls[-1][0] == bar.calls[-1][1]), (bar.on["cancel"], ["download", "build"], True), "one bar, then the build's, to its end")
    (t.tmp / "wn3.1.dict.tar.gz").write_bytes(b"x" * 7)
    t.eq((g.plan(force=True)["have"], g.discard(), "wn3.1.dict.tar.gz" in names(t.tmp)), (7, 7, False), "what is left is counted, and thrown away on request")


@test("the parts of the characters")
def _(t):
    import decomposition
    import download
    import getdecomposition as g
    data = "".join(json.dumps({"character": chr(0x4E00 + i), "decomposition": "⿰木目"}) + "\n" for i in range(400)).encode()
    for source in g.SOURCES:
        p = g.plan(source)
        t.eq((set(p), p["measured"], p["download"] >= g.MEASURED[source][0]), (SHAPE, True, True), "their size said before: " + source)
    t.eq(g.plan("makemeahanzi", "local.txt")["download"], 0, "none from a file one has")
    decomposition.DATA_DIR = here = t.tmp / "components"
    g.SOURCES["makemeahanzi"] = (*g.SOURCES["makemeahanzi"][:3], sha(data))
    g.MEASURED["makemeahanzi"] = (len(data), 20, 9000, 400)
    with Net({"dictionary.txt": data, "COPYING": b"c", "LGPL": b"l"}) as net:
        build = lambda bar: g.build("makemeahanzi", say=quiet, **bar.on)
        t.eq(ends(download.Cancelled, lambda: build(Bar("build"))), "stopped", "Stop while they are built")
        t.eq((net.calls[0][2]["sha256"], names(here)), (sha(data), [".download-makemeahanzi-dictionary.txt"]), "keeps the download, checked by its digest, and nothing half made")
        bar = Bar()
        t.eq((build(bar), bar.calls[-1], names(here)), (400, (400, 400, "build"), ["makemeahanzi.db"]), "the next press makes it whole")
        t.eq([c[0].rsplit("/", 1)[-1] for c in net.calls[1:]], ["COPYING", "LGPL"] * 2, "with its licences, and the data not fetched again")
    (here / ".download-makemeahanzi-dictionary.txt.part").write_bytes(b"x" * 9)
    (here / ".download-makemeahanzi-dictionary.txt.part.json").write_text("{}")
    t.eq((g.plan("makemeahanzi")["have"], g.discard("makemeahanzi"), names(here)), (9, 9, ["makemeahanzi.db"]), "what is left is counted, and thrown away on request")


# ------------------------------------------------- speech to text (its program, which pip installs: waits for a program's stand-in)
class Speech:
    """lib/getstt.py over the test's folder, its models a few bytes each."""
    def __init__(self, t, program=True):
        import getstt as g
        self.g, self.at = g, t.tmp / "stt"
        self.files = {n: ("large-v3/" + n).encode() * 3 for n in g.MODEL_PINS["large-v3"]["files"]}
        self.whole = sum(map(len, self.files.values()))
        g.MODEL_PINS = {"large-v3": {"repo": "example/large-v3", "revision": "d" * 40, "files": {n: (sha(b), len(b)) for n, b in self.files.items()}}}
        g.STT_DIR, g.MEASURED = str(self.at), {"large-v3": self.whole}
        g._runtime_plan, g.unavailable_reason = lambda: (1000, 3000), lambda: ""
        g._run_probe = lambda timeout=30: {"ct2": "4.8.2", "cuda_devices": 0, "cuda_types": [], "cublas": {"loads": False}, "smi": None}
        g._SIZES.clear()
        g.forget_hardware()
        self.program = self.at / "runtime" / ("%d-%s" % (g.PIN["generation"], g.PYTAG))
        self.model = self.at / "models/large-v3"
        program and self.installed()

    def installed(self):
        for d, v in self.g.REQUIRED:
            (self.program / ("%s-%s.dist-info" % (d, v or "1.0"))).mkdir(parents=True)

    def get(self, **kw):
        return self.g.build("large-v3", **dict({"say": quiet}, **kw))


@test("a speech model")
def _(t):
    import download
    s = Speech(t, program=False)
    g, want = s.g, lambda: [g.plan("large-v3")[k] for k in ("download", "kept", "disk_peak")]
    p = g.plan("runtime")
    t.eq((set(p), p["download"], p["kept"], p["measured"], p["have"]), (SHAPE, 1000, 3000, True, 0), "its program's size said before")
    t.eq(want(), [1000 + s.whole, 3000 + s.whole, max(4000, 3000 + s.whole)], "a model's is with the program's while that is not here")
    s.installed()
    t.eq(want(), [s.whole] * 3, "and alone once it is")
    with Net(s.files) as net:
        t.eq(ends(download.Cancelled, lambda: s.get(**Bar(net=net, after=2).on)), "stopped", "Stop at the third file")
        part = s.at / "models/large-v3.part"
        t.eq((len(names(part)), g.model_ready("large-v3"), g.plan("large-v3")["have"]), (2, False, sum(p.stat().st_size for p in part.iterdir())), "keeps two, counted, and installs nothing")
        held, fetch = [], download.fetch
        with mock.patch.object(download, "fetch", lambda *a, **k: held.append(g.in_use("large-v3")) or fetch(*a, **k)):
            bar = Bar()
            t.eq(s.get(**bar.on), s.whole, "the next press makes it whole")
        t.eq((held, part.exists(), g.model_ready("large-v3"), g.in_use()), ([True] * 3, False, True, False), "with three files more, the folder held meanwhile")
        t.eq((bar.totals, bar.calls[-1][0]), ({s.whole}, s.whole), "one bar over all of them")
        t.eq([(url == "https://huggingface.co/example/large-v3/resolve/%s/%s" % ("d" * 40, os.path.basename(dest)), kw["sha256"], kw["size"], kw["headers"]) for url, dest, kw in net.calls],
             [(True, sha(s.files[n]), len(s.files[n]), {"User-Agent": g.UA}) for n in (os.path.basename(d) for _u, d, _k in net.calls)], "each from the version that was tried, by its digest and size")
        meta = json.loads((s.model / "meta.json").read_text())
        t.eq((names(s.model), meta["revision"], meta["licence"], meta["model"]), (sorted([*s.files, "meta.json"]), "d" * 40, "MIT", "large-v3"), "with what it is, and its licence")
        said, before, asked = [], (s.model / "model.bin").stat().st_ino, len(net.calls)
        t.eq((s.get(say=said.append), len(net.calls), (s.model / "model.bin").stat().st_ino), (g.model_info("large-v3")["size"], asked, before), "pressed when it is here: nothing is fetched or replaced")
        t.has(" ".join(said), "already installed", "and that is said")
        (s.model / "meta.json").write_text(json.dumps(dict(meta, revision="0" * 40)))
        t.eq((g.model_info("large-v3")["state"], s.get(), len(net.calls) - asked, g.model_ready("large-v3")), ("older", s.whole, 5, True), "an older one is got again")


@test("a speech model that does not come")
def _(t):
    import download
    s = Speech(t)
    for what, bad, words in (("a file that is not the one expected", {"model.bin": download.Mismatch("model.bin is not the file Parseh expects")}, "is not the file Parseh expects"),
                             ("a connection cut", {"model.bin": download.Incomplete("the connection closed at 1 MB of 3 MB")}, "What came is kept"),
                             ("a file that came short", {"tokenizer.json": b"x"}, "tokenizer.json did not arrive whole")):
        with Net(dict(s.files, **bad)):
            t.has(ends(SystemExit, s.get), re.compile("^getstt: .*" + words, re.S), what + ": said in words")
        t.eq((s.model.exists(), s.g.in_use()), (False, False), what + ": nothing is installed")
        s.g.discard("large-v3")
    with mock.patch.object(s.g, "unavailable_reason", lambda: "There is no speech program for this kind of computer."), Net(s.files) as net:
        t.has(ends(SystemExit, s.get), "no speech program for this kind of computer", "a computer it cannot run on is told so")
        t.eq(net.calls, [], "and nothing is fetched")


@test("a download that breaks off says once that what came is kept")
def _(t):
    """Every downloader with a sentence of its own, and the error is the one the real lib/download.py gives when a server closes early."""
    import corpus, ct2translate, download, getcorpus, getdict, getfreq, getmt, getopusmt, getstt, getsyn, lookup, opusmtpins, owndict, soundlist, translators
    from fileserver import Served, Server
    srv = Server()
    fetch, here = download.fetch, str(t.tmp)
    asked = iter(range(99))

    def cut(_url, dest, **_k):                                 # (a server of the tests cuts one answer, once)
        fetch(srv.serve("/cut%d" % next(asked), Served(b"x" * 3000, cut=1000)), dest)
    lookup.DICT_DIR = corpus.CORPUS_DIR = getsyn.MT_DIR = translators.MT_DIR = here
    sounds = next(k for k in ("%s.%s" % (c, x["key"]) for c in soundlist.languages_with() for x in soundlist.lists(c)) if soundlist.declared(k)[1])
    own = next(k for k in ("%s.%s" % (c, x["key"]) for c in owndict.languages.LANGS for x in owndict.sources(c)) if owndict.declared(k)[1])
    model = next(iter(next(iter(opusmtpins.PINS.values()))["directions"])).split("-")
    at = str(t.tmp / "file")
    ways = {"soundlist": lambda: soundlist.build(sounds, say=quiet), "getfreq": lambda: getfreq.build(next(iter(getfreq.FILES)), say=quiet),
            "getopusmt": lambda: getopusmt.build(*model, say=quiet), "getstt": lambda: getstt._fetch_all([("u", at, "0" * 64, 3000)], quiet, None, None),
            "ct2translate": lambda: ct2translate.build(str(t.tmp / "m"), "a/b", "main", {"model.bin": ("0" * 64, 3000)}, {}, say=quiet),
            "owndict": lambda: owndict.build(own, say=quiet), "getmt": lambda: getmt._get("u", at, say=quiet), "getdict": lambda: getdict._fetch_one("u", at, quiet, None, None),
            "getcorpus": lambda: getcorpus._fetch("u", at, say=quiet), "getsyn": lambda: getsyn._get("u", say=quiet)}
    with mock.patch.object(download, "fetch", cut), mock.patch.object(ct2translate, "get_runtime", lambda *_a, **_k: None):
        for name, way in ways.items():
            said = ends(SystemExit, way)
            t.eq((len(re.findall("kept", said)), len(re.findall("next try", said)), "the connection closed at" in said), (1, 1, True), "%s: %s" % (name, said))
        try:
            download.fetch("u", at + "2")
        except download.Incomplete as e:
            t.eq(len(re.findall("is kept: the next try carries on from there", download.said(e))), 1, "and so a page that adds nothing of its own: " + download.said(e))
    t.eq(download.said(OSError("the line dropped")), "the line dropped", "another error is as it was")
    srv.close()


@test("the speech program, as pip is asked for it")
def _(t):
    s = Speech(t, program=False)
    g, cmd = s.g, s.g.pip_command("STAGE")
    t.eq([x for x in ("--require-hashes", "--no-deps", "--only-binary=:all:", "--isolated", "--no-cache-dir", "--no-input") if x not in cmd], [], "every file by its digest, nothing else, nothing built here")
    t.eq((cmd[1:4], cmd[cmd.index("--target") + 1], cmd[cmd.index("-r") + 1], cmd[cmd.index("--progress-bar") + 1]), (["-u", "-m", "pip"], "STAGE", str(ROOT / "lib/stt-requirements.txt"), "raw"), "into a folder of its own")
    t.eq([x for x in cmd if x == "--user" or "nvidia" in x.lower()], [], "never into the person's Python, never a card's programs")
    env = g._pip_env("scratch")
    t.eq((env["PIP_USER_AGENT_USER_DATA"], {env[k] for k in ("TMPDIR", "TEMP", "TMP")}, env["PYTHONNOUSERSITE"], "PYTHONPATH" in env), (g.UA, {"scratch"}, "1", False), "its scratch is Parseh's own")
    for said, on, words in ((["ERROR: THESE PACKAGES DO NOT MATCH THE HASHES FROM THE REQUIREMENTS FILE."], "", ["not the one Parseh expects"]),
                            (["WARNING: Retrying (Retry(total=4)) after connection broken by 'NewConnectionError'", "ERROR: Could not fetch URL https://pypi.org/simple/av/: Max retries exceeded"], "", ["could not reach the package server"]),
                            (["ERROR: Could not find a version that satisfies the requirement av==18.1.0", "ERROR: No matching distribution found for av==18.1.0"], "macOS arm64", ["macOS 14", "av==18.1.0"]), (["ERROR: No matching distribution found for onnxruntime==1.30.0"], "linux x86_64", ["no build of", "this kind of computer"]),
                            (["/usr/bin/python3: No module named pip"], "", ["no pip"]), (["OSError: [Errno 28] No space left on device"], "", ["disk filled up"]), (["PermissionError: [Errno 13] Permission denied"], "", ["may not write"]),
                            (["ERROR: something unforeseen"], "", ["pip stopped: "]), ([], "", ["without saying why"])):
        with mock.patch.object(g, "platform_key", lambda: on or "linux x86_64"):
            t.eq([w for w in words if w not in g._pip_words(said)], [], "what went wrong, in words a person can act on: " + words[0])


@test("the speech program, when it is not to be installed")
def _(t):
    import download
    s = Speech(t)
    g, said, asked = s.g, [], []
    g.pip_command = lambda *_a, **_k: asked.append(1)
    g.build("runtime", say=said.append)
    t.has(" ".join(said), "already installed", "one that is here is not installed again")
    stage, mine, other = Path(g._stage_folder()), s.at / "tmp" / ("pip-%d" % os.getpid()), s.at / "tmp/pip-1"
    for x in (stage, mine, other):
        x.mkdir(parents=True)
        (x / "file").write_bytes(b"y" * 4)
    g.stop_all()
    t.eq([x.exists() for x in (stage, mine, other, s.program)], [False, False, True, True], "Parseh closed clears what its own install left, and nothing else")
    stage.mkdir()
    (stage / "file").write_bytes(b"y" * 4)
    t.eq((g.discard("runtime"), stage.exists(), s.program.is_dir()), (4, False, True), "so does throwing it away")
    s.program.rename(t.tmp / "away")
    over = threading.Event()

    def another():
        with g._INSTALL:
            over.wait()
    threading.Thread(target=another).start()
    t.clock.rest()
    waits = lambda: "waiting for the speech program" in said[-1]
    t.eq(ends(download.Cancelled, lambda: g.build("runtime", say=said.append, cancel=waits)), "stopped", "while another installs it, it waits and says so, and Stop is heard")
    t.eq(asked, [], "and it installs nothing of its own")
    over.set()
    t.clock.rest()
