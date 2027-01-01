# SPDX-License-Identifier: GPL-3.0-or-later
"""GETTING THE READING HELP AND SPEECH TO TEXT (serve.reading_start and its queue): what it costs is said first, how far it is
while it comes, Stop, no room, everything for a language one at a time, and nothing taken away while it is used."""
import contextlib
import importlib
import os
import time
import types
from pathlib import Path
from unittest import mock

from fn import test
from scene import LOADED

A = LOADED["app"]

MB = 10 ** 6


def getter(name, steps=5, plan=None, log=None, write=None):
    """A downloader (lib/download.py's interface) that takes a second a step."""
    import download
    real, m = importlib.import_module(name), types.ModuleType(name)
    vars(m).update({k: v for k, v in vars(real).items() if k.isupper()})
    given = plan or download.plan(download=2 * MB, measured=True, kept=100)

    def build(*args, say=None, progress=None, cancel=None, **_k):
        if log is not None:
            log.append(("start", name, time.time()))
        for i in range(steps + 1):
            if cancel is not None and (cancel.is_set() if hasattr(cancel, "is_set") else cancel()):
                raise download.Cancelled()
            if progress:
                progress(i * 100, steps * 100, "download")
            time.sleep(1)
        if write:
            write(*args)
        if log is not None:
            log.append(("end", name, time.time()))
    m.build, m.get, m.plan = build, lambda **k: build(**k), lambda *a, probe=True, **k: dict(given)
    if hasattr(real, "PROVIDER"):
        m.can, m.available, m.installed, m.engine = real.can, lambda a, b: False, lambda: [], lambda: None
        m.discard = m.remove = lambda a, b: 0
    return m


@contextlib.contextmanager
def with_(**getters):
    import sys
    with mock.patch.dict(sys.modules, getters):
        yield


def let_in():
    import network
    return mock.patch.multiple(network, where=lambda ip, doc=None: network.LAN, may_connect=lambda ip, doc=None: True, let_in=lambda *a, **k: True)


@contextlib.contextmanager
def able(getter=None):
    """A computer that can run the speech program, with no graphics card."""
    import serve
    none = {"ct2": None, "cublas": {"loads": False}, "smi": None}
    real = serve.getstt
    with mock.patch.multiple(real, unavailable_reason=lambda: "", _run_probe=lambda timeout=30: none), with_(**({"getstt": getter} if getter else {})):
        yield real


@test("what a download costs is said before it starts")
def _(t):
    d = A.door(t)
    import download
    ask = lambda **k: d.post("/lookup/api/plan", k)                                                                     # noqa: E731
    with with_(getcorpus=getter("getcorpus", plan=download.plan(download=5 * MB, measured=False, kept=2 * MB, have=MB))):
        r = ask(kind="corpus", key="fa-en").json
    t.eq({k: r[k] for k in ("download", "kept", "have", "measured", "room", "named")}, {"download": 5 * MB, "kept": 2 * MB, "have": MB, "measured": False, "room": "", "named": "the Persian–English translated sentences"},
         "how much comes, how much stays, what is here already, and of what")
    t.ok(r["free"] > 0, "and the room there is")
    t.eq([ask(kind="corpus", key="fa-fa").status, ask(kind="speech", key="small").status], [400, 400], "a thing there is not is refused")
    with able(getter("getstt", plan=download.plan(download=1749545921, measured=True, kept=2041665983))):
        r = ask(kind="speech", key="large-v3-turbo").json
    t.eq([r["download"], r["kept"], r["measured"], r["named"]], [1749545921, 2041665983, True, "the large-v3-turbo speech model"], "speech to text says the same")


@test("nothing starts that the disk has no room for")
def _(t):
    d = A.door(t)
    import download
    import serve
    big = download.plan(download=10, measured=True, kept=10, peak=10 ** 18)
    with with_(getmt=getter("getmt", plan=big)):
        r = d.post("/lookup/api/getmodel", {"code": "fa", "gloss": "en"})
    t.eq([r.status, "not enough room" in r.json["error"], "free" in r.json["error"], dict(serve.MT_JOBS)], [507, True, True, {}], "a translator: refused, and nothing begun")
    with able(getter("getstt", plan=big)):
        r = d.post("/lookup/api/getspeech", {"key": "large-v3"})
    t.eq([r.status, "the large-v3 speech model" in r.json["error"], dict(serve.STT_JOBS)], [507, True, {}], "and a speech model, named")


@test("how far it is, and Stop")
def _(t):
    d = A.door(t)
    import serve
    serve.PLANS.clear()                                 # (a test before this one said a plan no disk has room for)
    for kind, route, body, table, key, mod, page, stop in (
            ("dict", "getdict", {"code": "de"}, "DICT_JOBS", "de", "getdict", "/settings/reading-help/", ("stop", {"kind": "dict", "key": "de"})),
            ("speech", "getspeech", {"key": "large-v3"}, "STT_JOBS", "large-v3", "getstt", "/settings/speech/", ("stopspeech", {"key": "large-v3"}))):
        g = getter(mod, steps=40)
        with able(g if mod == "getstt" else None), with_(**({} if mod == "getstt" else {mod: g})):
            t.eq(d.post("/lookup/api/" + route, body).status, 200, "%s: begun" % kind)
            t.clock.move(5.5)
            job = d.post("/lookup/api/status", {}).json["jobs"][kind][key]
            t.eq([job["running"], job["done"], job["total"], job["phase"]], [True, 500, 4000, "download"], "%s: the page is told how far it is" % kind)
            entry = [e for e in serve.activity_now()["running"] if e["id"].startswith("lookup:%s:%s@" % (kind, key))]
            t.eq([(e["total"], e["page"]) for e in entry], [(4000, page)], "%s: and so is the list of what goes on, with the page it is on" % kind)
            if kind == "speech":
                t.eq(entry[0]["label"], "Getting the large-v3 speech model", "speech: by its name")
                t.eq(d.post("/lookup/api/stop", {"kind": "speech", "key": key}).status, 400, "speech: the reading help's Stop is not its own")
            t.eq(d.post("/lookup/api/" + stop[0], stop[1]).json["stopped"], True, "%s: Stop" % kind)
            t.clock.move(3)
        job = getattr(serve, table)[key]
        t.eq([bool(job.get("running")), job["stopped"], job["error"], job["done"] < 1000], [False, True, "", True], "%s: it stops, and that is no fault" % kind)
    t.eq([k for k in serve.CANCELS], [], "nothing of it is left")


@test("a device let in gets a dictionary and takes it away")
def _(t):
    d = A.door(t)
    import lookup

    def write(code):
        os.makedirs(lookup.DICT_DIR, exist_ok=True)
        Path(lookup.path_for(code)).write_bytes(b"not really a dictionary")
    with let_in(), with_(getdict=getter("getdict", write=write)):
        t.eq(d.post("/lookup/api/getdict", {"code": "tr"}).json["ok"], True, "it may")
        t.clock.move(20)
        t.eq(os.path.isfile(lookup.path_for("tr")), True, "the dictionary is here")
        t.eq([d.post("/lookup/api/dropdict", {"code": "tr"}).json["ok"], os.path.exists(lookup.path_for("tr"))], [True, False], "and gone")


@test("everything for a language, one at a time, and stopped")
def _(t):
    d = A.door(t)
    import lookup
    import serve
    log, made, names = [], [], ("getdict", "owndict", "getdecomposition", "getcorpus", "getquickmt", "getnllb", "getmt")
    mods = {n: getter(n, log=log, write=made.append if n == "getdict" else None) for n in names}
    with with_(**mods), mock.patch.object(lookup, "available", lambda code: code in made):
        r = d.post("/lookup/api/plan", {"all": "ja", "gloss": "en"}).json
        t.eq([[s["kind"] for s in r["steps"]], r["download"]], [["dict", "own", "components", "corpus", "model", "model", "model"], 14 * MB], "Japanese: its dictionary first, for its sentences are cut into words with it; both translators its glossing reads with and the page's; and what all of it comes to")
        t.eq(d.post("/lookup/api/getall", {"code": "ja", "gloss": "en"}).json["ok"], True, "begun")
        t.eq([e["label"] for e in serve.activity_now()["running"] if e["id"].startswith("lookup:all:ja@")], ["Getting everything for Japanese"], "it is said as one thing")
        t.clock.move(120)
    t.eq([x[1] for x in log if x[0] == "start"], list(names), "each step ran")
    t.eq([x[0] for x in log], ["start", "end"] * 7, "one after the other")
    t.eq(serve.QUEUES["ja"]["running"], False, "and it is over")
    with with_(**{n: getter(n, steps=300) for n in ("getdict", "getcorpus", "getmt", "getquickmt", "getnllb", "owndict")}):
        d.post("/lookup/api/getall", {"code": "it", "gloss": "en"})
        t.clock.move(3)
        t.eq([serve.DICT_JOBS["it"]["running"], serve.CORPUS_JOBS["it-en"]["waiting"]], [True, True], "Italian: the first runs and the others wait")
        d.post("/lookup/api/stop", {"all": "it"})
        t.clock.move(5)
    t.eq([serve.DICT_JOBS["it"]["stopped"], "it-en" in serve.CORPUS_JOBS, serve.QUEUE], [True, False, []], "stopped: the one that ran, and none of those that waited")


@test("speech to text: every part, from the computer and from a device let in")
def _(t):
    d = A.door(t)
    import getstt
    import serve
    parts, made = getstt.PARTS, []
    for who in ("the computer", "a device let in"):
        with (let_in() if who != "the computer" else contextlib.nullcontext()), able(getter("getstt", steps=2, write=made.append)):
            for key in parts:
                t.eq(d.post("/lookup/api/getspeech", {"key": key}).json["ok"], True, "%s gets %s" % (who, key))
                t.clock.move(10)
                t.eq([bool(serve.STT_JOBS[key].get("running")), serve.STT_JOBS[key]["error"]], [False, ""], "%s: %s came" % (who, key))
                t.eq(d.post("/lookup/api/dropspeech", {"key": key}).status, 200, "%s may take %s away" % (who, key))
            t.eq([d.post("/lookup/api/" + w, b).json["ok"] for w, b in (("stopspeech", {"key": "runtime"}), ("speech", {}), ("speechcheck", {}))], [True] * 3, "%s may stop it and look" % who)
        t.eq(sorted(made), sorted(parts), "%s: each part once" % who)
        made.clear()


@test("speech to text: what its door is told")
def _(t):
    d = A.door(t)
    with able() as S:
        full = d.post("/lookup/api/speech", {"full": True}).json
        slim = d.post("/lookup/api/speech", {}).json
        status = d.post("/lookup/api/status", {}).json
    import languages
    t.eq([slim["installed"], slim["settings"], [m["id"] for m in slim["models"]], [p["id"] for p in slim["processing"]]], [False, "/settings/speech/", list(S.MODELS), ["auto", "cpu", "cuda"]], "nothing is here, and which models and ways there are")
    t.eq([m["id"] for m in slim["models"]][:2], ["large-v3-turbo", "large-v3"], "the quick one first")
    t.eq([len(full["languages"]), next((x["rtl"], x["whisper"]) for x in full["languages"] if x["code"] == "fa")], [len(languages.LANGS), (True, True)], "every language, and which way it is written")
    for part, licence in (("runtime", "BSD-3-Clause"), ("large-v3-turbo", "MIT"), ("large-v3", "MIT")):
        t.eq(["speech:" + part in status["sizes"], licence in status["credits"]["speech:" + part]["licence"]], [True, True], "%s: its size and whose it is" % part)
    t.eq([status["speech"]["runtime"]["state"], status["jobs"]["speech"]], ["absent", {}], "and that none of it is here or coming")


@test("the graphics card is looked at when asked, never by looking at the page")
def _(t):
    d = A.door(t)
    import getstt
    looks = []

    def probe(timeout=30):
        looks.append(1)
        return {"ct2": "4.8.2", "cuda_devices": 1, "cuda_types": ["float16", "int8_float16"], "cublas": {"loads": False, "name": "libcublas.so.12"}, "smi": {"name": "NVIDIA GeForce GTX 1650", "memory": 2 ** 32, "driver": "1"}}
    with mock.patch.multiple(getstt, platform_key=lambda *a: "linux x86_64", _run_probe=probe):
        getstt.forget_hardware()
        d.post("/lookup/api/status", {})
        d.post("/lookup/api/speech", {"full": True})
        t.eq(looks, [], "the page looks at nothing")
        cuda = d.post("/lookup/api/speechcheck", {}).json["speech"]["hardware"]["cuda"]
    t.eq([looks, cuda["state"], cuda["ready"], "cuBLAS for CUDA 12" in cuda["missing"][0]], [[1], "found-not-ready", False, True], "asked, it looks once and says what is missing")


@test("a computer that cannot run speech to text is told why")
def _(t):
    d = A.door(t)
    import getstt
    import serve
    why = "This Parseh runs on Python 3.11, and the speech program is built for Python 3.12 only."
    with mock.patch.object(getstt, "unavailable_reason", lambda: why):
        for key in getstt.PARTS:
            r = d.post("/lookup/api/getspeech", {"key": key})
            t.eq([r.status, "Python 3.12" in r.json["error"]], [409, True], key)
    t.eq(dict(serve.STT_JOBS), {}, "and nothing is begun")


@test("a name that is no part of speech to text reaches no folder")
def _(t):
    d = A.door(t)
    import getstt
    import lookup
    keep = [Path(getstt.STT_DIR) / "models" / "sentinel" / "x", Path(lookup.DICT_DIR) / "fa.db"]
    for p in keep:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"still here")
    with able():
        for key in ("../dict", "large-v3/../../dict", "..", "", "large-v3 ", "LARGE-V3", "sentinel", "/etc", "runtime/..", 5, None, ["large-v3"], {"large-v3": 1}, "large-v3\x00"):
            t.eq([d.post("/lookup/api/" + r, {} if key is None else {"key": key}).status for r in ("getspeech", "dropspeech", "stopspeech")] + [d.post("/lookup/api/plan", {"kind": "speech", "key": key}).status], [400] * 4, repr(key))
    t.eq([p.read_bytes() for p in keep], [b"still here"] * 2, "everything is where it was")


@test("a part is not taken away while it comes or is used")
def _(t):
    d = A.door(t)
    import getstt
    import sttjobs
    drop = lambda key: d.post("/lookup/api/dropspeech", {"key": key})                                                   # noqa: E731
    with able(getter("getstt", steps=60)):
        d.post("/lookup/api/getspeech", {"key": "large-v3"})
        t.clock.move(2)
        r = drop("large-v3")
        t.eq([r.status, "being fetched" in r.json["error"], drop("runtime").status], [409, True, 409], "while it comes, nor the program it may be installing")
        d.post("/lookup/api/stopspeech", {"key": "large-v3"})
        t.clock.move(3)
    here = Path(getstt.STT_DIR)
    for part in ("runtime/1-cp312", "models/large-v3-turbo", "models/large-v3"):
        (here / part).mkdir(parents=True, exist_ok=True)
        (here / part / "file").write_bytes(b"x")
    with able(), let_in(), mock.patch.multiple(getstt, runtime_ready=lambda: True, model_ready=lambda key: True):
        job = sttjobs.start({"kind": "youtube", "id": "dQw4w9WgXcQ"}, "fa", "large-v3-turbo", "cpu")["job"]
        sttjobs.audio(job, 0, b"\0\0" * 16000, False)
        for key in ("large-v3-turbo", "runtime"):
            r = drop(key)
            t.eq([r.status, r.json["code"], "being used" in r.json["error"]], [409, "in-use", True], "%s: a tab is being recorded for it" % key)
        t.eq(d.post("/lookup/api/speech", {}).json["busy"], True, "and the page says it is busy")
        t.eq([drop("large-v3").json["ok"], (here / "models/large-v3").exists()], [True, False], "a model it does not use may go")
        sttjobs.cancel(job)
        t.eq([d.post("/lookup/api/speech", {}).json["busy"], drop("large-v3-turbo").json["ok"], drop("runtime").json["ok"], (here / "models/large-v3-turbo").exists(), (here / "runtime").exists()], [False, True, True, False, False], "once it is over all of it may")
