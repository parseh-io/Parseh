# SPDX-License-Identifier: GPL-3.0-or-later
"""SPEECH TO TEXT'S PROGRAM AND MODELS ON THIS COMPUTER (lib/getstt.py, lib/sttprobe.py): the versions and digests they are fetched by, that Parseh needs none of them, the names that are
refused, what is read from the disk, what is said of the graphics card and of the processor, and what is taken away.  The fetching itself is fn/install-downloaders.py's; what a program said
is tests/speech_harness.py's."""
import ast
import contextlib
import hashlib
import json
import os
import re
import shutil
import struct
import sys
from unittest import mock

import getstt as g
from fn import ROOT, test

HEX40, HEX64 = re.compile(r"^[0-9a-f]{40}$"), re.compile(r"^[0-9a-f]{64}$")
KINDS = {"linux x86_64": ("linux", "x86_64", 24), "linux aarch64": ("linux", "aarch64", 24), "macOS arm64": ("darwin", "arm64", 24), "macOS x86_64": ("darwin", "x86_64", 28), "windows amd64": ("win32", "AMD64", 25)}
NOT_READY = {"loads": False, "name": "libcublas.so.12", "error": "cannot open shared object file"}
STARTERS = ("install.bat", "Parseh.command", "install.sh", "then start Parseh again")
said = lambda t: json.loads((t.shelf("speech-program") / "seeded.json").read_text(encoding="utf-8"))        # noqa: E731
source = lambda p: (ROOT / p).read_text(encoding="utf-8")                                                   # noqa: E731


def card(**over):
    return {"python": "3.12", "platform": "linux", "ct2": "4.8.2", "cuda_devices": 1, "cuda_types": ["float16", "float32", "int8", "int8_float16", "int8_float32"], "cpu_types": ["float32", "int8"],
            "cublas": {"loads": True, "name": "libcublas.so.12", "dir": None}, "smi": {"name": "NVIDIA GeForce GTX 1650", "memory": 4294967296, "driver": "595.91.07", "compute_cap": "7.5"}, "seconds": .2, **over}


NO_CARD = card(cuda_devices=0, cuda_types=[], smi=None, cublas={"loads": False, "name": "libcublas.so.12"})


def refusal(fn):
    try:
        return "taken: %r" % (fn(),)
    except g.SpeechError as e:
        return e.code
    except ValueError:
        return "ValueError"


class Here:
    """lib/getstt.py over the test's own stt/, on a Linux computer whose card says `answer`, the two standard models a few bytes each."""
    def __init__(self, t, answer=NO_CARD, kind="linux x86_64"):
        self.t, self.stt, self.answer, self.looks = t, t.tmp / "stt", answer, 0
        self.made = {k: {n: (k + "/" + n).encode() * 2 for n in g.MODEL_PINS[k]["files"]} for k in g.speechmodels.STANDARD_MODELS}
        pins = {**g.MODEL_PINS, **{k: {"repo": "example/" + k, "revision": "b" * 40, "files": {n: (hashlib.sha256(b).hexdigest(), len(b)) for n, b in f.items()}} for k, f in self.made.items()}}
        self.sizes = {k: sum(map(len, f.values())) for k, f in self.made.items()}
        self.with_ = contextlib.ExitStack()
        for p in (mock.patch.object(g, "STT_DIR", str(self.stt)), mock.patch.object(g, "MODEL_PINS", pins), mock.patch.dict(g.MEASURED, self.sizes), mock.patch.object(g, "platform_key", lambda: kind),
                  mock.patch.object(g, "_glibc", lambda: ("glibc", "2.39")), mock.patch.object(g, "_run_probe", self.look)):
            self.with_.enter_context(p)

    def look(self, *_a, **_k):
        self.looks += 1
        return dict(self.answer)

    def __enter__(self):
        g._SIZES.clear()
        g.forget_hardware()
        return self

    def __exit__(self, *e):
        g.forget_hardware()
        g._SIZES.clear()
        return self.with_.__exit__(*e)

    def program(self, generation=0, tag=None, dists=None):
        shutil.rmtree(self.stt / "runtime", True)
        folder = self.stt / "runtime" / ("%d-%s" % (g.PIN["generation"] + generation, tag or g.PYTAG))
        for d, v in dists if dists is not None else [(d, v or "1.0") for d, v in g.REQUIRED]:
            (folder / ("%s-%s.dist-info" % (d, v))).mkdir(parents=True)
        return folder

    def model(self, key="large-v3", cut=False, **meta):
        folder = self.stt / "models" / key
        shutil.rmtree(folder, True)
        folder.mkdir(parents=True)
        for n, b in self.made[key].items():
            (folder / n).write_bytes(b[:-1] if cut and n == "model.bin" else b)
        (folder / "meta.json").write_text(json.dumps({"model": key, "revision": "b" * 40, "pin": g.PIN["generation"], "built": "2026-09-28", **meta}))
        return folder

    def cuda(self, **over):
        self.answer = card(**over)
        return g.hardware(refresh=True)["cuda"]


# ---------------------------------------------------------------- what it is fetched by
def lines():
    """(name, version, marker, hashes) of each line of lib/stt-requirements.txt."""
    text = re.sub(r"\\\n", " ", "\n".join(x for x in source("lib/stt-requirements.txt").splitlines() if x.strip() and not x.lstrip().startswith("#")))
    return [(*re.match(r"^([\w.\-]+)==([\w.]+)\s*(?:;\s*(.*?))?\s*$", x.split("--hash=")[0]).groups(""), re.findall(r"--hash=sha256:([0-9a-f]{64})", x)) for x in text.splitlines()]


@test("the packages: each one version, by its digests, for every kind of computer")
def _(t):
    from packaging.markers import Marker
    rows, by = lines(), {}
    for n, v, m, _h in rows:
        by.setdefault(n.lower(), {})[m] = v
    t.all(rows, lambda r: re.match(r"^\d[\w.]*$", r[1]) and r[3] and len(set(r[3])) == len(r[3]), "a version and its digests, each once (pip refuses the whole file for one line without)")
    t.eq([r[0] for r in rows if re.search("^nvidia|cuda", r[0], re.I)], [], "the graphics card's software is never installed")
    t.eq({n: list(by[n].values()) for n in ("faster-whisper", "ctranslate2", "av", "tokenizers", "huggingface-hub")}, {n: [g.PIN[n]] for n in ("faster-whisper", "ctranslate2", "av", "tokenizers", "huggingface-hub")}, "the versions Parseh says are those of the list")
    t.eq([(d, v) for d, v in g.REQUIRED if v and v not in by[d.replace("_", "-")].values()], [], "and so are those it looks for on the disk")
    t.eq((g.PIN["python"], g.RUNTIME_PYTHON), ("cp312", "3.12"), "for the Python Parseh is installed with")
    for kind, (plat, machine, want) in KINDS.items():
        env = {"sys_platform": plat, "platform_machine": machine, "python_version": "3.12", "os_name": "nt" if plat == "win32" else "posix", "implementation_name": "cpython",
               "platform_system": {"linux": "Linux", "darwin": "Darwin", "win32": "Windows"}[plat]}
        got = [(n.lower(), v) for n, v, m, _h in rows if not m or Marker(m).evaluate(env)]
        names = [n for n, _v in got]
        t.eq((len(names), len(set(names)), dict(got)["onnxruntime"]), (want, want, g.ONNXRUNTIME_INTEL_MAC if kind == "macOS x86_64" else g.PIN["onnxruntime"]), "%s: its packages, each once" % kind)
        t.eq({"coloredlogs", "humanfriendly", "sympy", "mpmath"} <= set(names), kind == "macOS x86_64", "%s: and what the older onnxruntime alone needs" % kind)


@test("the models: each one version, by its digests")
def _(t):
    five = {"config.json", "model.bin", "preprocessor_config.json", "tokenizer.json", "vocabulary.json"}
    t.eq(set(g.MODEL_PINS), set(g.MODELS), "every model that is offered")
    for key, pin in g.MODEL_PINS.items():
        t.eq((bool(HEX40.match(pin["revision"])), five <= set(pin["files"]), [n for n, (d, s) in pin["files"].items() if not HEX64.match(d) or not s > 0]), (True, True, []), key + ": a commit, never a branch, its files by digest and size")
        t.eq(g.MEASURED[key], sum(s for _d, s in pin["files"].values()), key + ": the size said is the size fetched")
    standard = [g.MODEL_PINS[k]["files"] for k in g.speechmodels.STANDARD_MODELS]
    t.eq([set(f) for f in standard], [five] * 2, "the two standard ones are five files each")
    t.ok(standard[0]["tokenizer.json"] != standard[1]["tokenizer.json"], "and share none that differs")
    t.eq((g.MEASURED["large-v3-turbo"], g.MEASURED["large-v3"]), (1621665983, 3090835702), "their sizes")
    langs = {"zh", "ja", "hi", "ar", "fa", "tr", "es", "de", "fr", "it", "en", "ca"}
    t.eq((set(g.ALIGNERS), set(g.ALIGN_PARTS), set(g.ALIGN_PINS)), (langs, {"align-" + c for c in langs}, langs), "exact word times: a network for each language")
    for c, pin in g.ALIGN_PINS.items():
        t.eq((pin["repo"], bool(HEX40.match(pin["revision"])), set(pin["files"]), [n for n, (d, s) in pin["files"].items() if not HEX64.match(d) or not (s is None or s > 0)], g.MEASURED["align-" + c] > 300_000_000),
             ("parseh/aligner-" + c, True, {"model.int8.onnx", "vocab.json", "preprocessor_config.json", "meta.json", "LICENSE", "NOTICE"}, [], True), "exact word times, %s: published, one version, its files by digest" % c)


@test("what it costs, and what a graphics card needs")
def _(t):
    M = g.MEASURED
    t.eq((set(M["runtime"]), set(M["runtime kept"]), [k for k in KINDS if M["runtime kept"][k] <= M["runtime"][k]]), (set(KINDS), set(KINDS), []), "measured on every kind of computer: what is fetched, and what it unpacks to")
    t.eq(M["runtime"]["linux x86_64"], 127879938 + 1397736, "on Linux, what an installation fetched")
    words = lambda: " ".join(w for w, _l in g.gpu_needs_text())
    for w in ("cuBLAS for CUDA 12", "libcublas.so.12", "cublas64_12.dll"):
        t.has(words(), w, "a card needs " + w)
    t.lacks(words(), "cuDNN", "and no cuDNN")
    t.has(g.gpu_note(), "cuDNN is not needed", "which is said")
    with mock.patch.object(g, "GPU_NEEDS", {"driver": True, "cublas": "13", "cudnn": "9"}):
        t.eq(("cuBLAS for CUDA 13" in words(), "cuDNN 9 for CUDA 13" in words(), g.gpu_note()), (True, True, ""), "a version that needs others says so from the same table")


@test("the languages it listens to")
def _(t):
    import languages
    shipped = json.loads(source("lib/languages.json"))["_shipped"]
    t.eq({c: g.whisper_code(c) for c in shipped}, {c: c for c in shipped}, "every language Parseh ships with, by its own code")
    t.eq((g.whisper_code(" FA "), len(g.WHISPER_LANGUAGES)), ("fa", 100), "a code however it is written, of a hundred")
    for bad in ("jv", "zz", "", None, "persian", "fa-IR"):
        t.eq(refusal(lambda: g.whisper_code(bad)), "unsupported-language", "another is refused: %r" % (bad,))
    try:
        g.whisper_code("jv")
    except g.SpeechError as e:
        t.has(e.say, "Whisper does not list", "in words")
    table = g.speech_languages()
    t.eq((set(table), [c for c in shipped if not table[c]]), (set(languages.LANGS), []), "the page is told of each")
    real = said(t)["languages"]
    t.eq(set(real["said"]) if real else set(g.WHISPER_LANGUAGES), set(g.WHISPER_LANGUAGES), "they are the program's own list" + ("" if real else " (NOT ASKED: this computer has no speech program)"))


# ---------------------------------------------------------------- a Parseh without it
BANNED = {"faster_whisper", "ctranslate2", "av", "onnxruntime"}


def loads(text):
    """The lines of a module that load the program, at any depth, by `import` or by its name as a string."""
    out = []
    for n in ast.walk(ast.parse(text)):
        mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) and n.module else []
        if isinstance(n, ast.Call) and (n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")) in ("import_module", "__import__") and n.args and isinstance(n.args[0], ast.Constant):
            mods = [str(n.args[0].value)]
        if {m.split(".")[0] for m in mods} & BANNED:
            out.append(n.lineno)
    return out


@test("Parseh needs none of it")
def _(t):
    import runtime
    names = re.compile(r"whisper|ctranslate2|onnxruntime|faster[-_]", re.I)
    t.eq([p for p in ("environment.yml", "install.sh", "install.bat", "Parseh.command", "serve.sh", "serve.bat", "build.sh", "lib/env.sh", "lib/launcher.py", "lib/runtime.py") if names.search(source(p))], [], "nothing that installs or starts Parseh names it")
    t.eq([r for r in (*runtime.PACKAGES, *runtime.ENV_TOOLS) if names.search(" ".join(r))], [], "nor what Parseh looks for when it starts")
    t.has(source("environment.yml"), "python=3.12", "whose Python is the one it is built for")
    for text in ("import faster_whisper", "def f():\n    import ctranslate2\n", "def f():\n    from av import open\n", "from importlib import import_module\nimport_module('faster_whisper.transcribe')", "__import__('onnxruntime')"):
        t.eq(len(loads(text)), 1, "(seen: %r)" % text)
    # the programs of their own that do load it, each started by a module of the server's
    own = {"lib/" + n for n in ("sttworker.py", "sttprobe.py", "ctcalign.py", "ct2worker.py", "vocaliser_rawi.py", "glossmodelsentworker.py")}
    files = ["serve.py"] + [str(p.relative_to(ROOT)) for d in ("lib", "youtube/lib", "markdown", "html-guide/engine") for p in sorted((ROOT / d).rglob("*.py"))]
    t.eq(({p for p in files if loads(source(p))}, len(files) > 100), (own, True), "only programs of their own load it, never the server: it would bring a second NumPy")
    w = said(t)["without"]
    t.eq(w["code"], 0, "every module of the server loads where it cannot be" + ("" if w["code"] == 0 else ": " + str(w["said"])))
    s = w["said"]
    t.eq((s["loaded"], s["doors"], "speech" in s["kinds"], "installed" in s["summary"], "<title>" in s["page"]), ([], ["/settings/speech/"], True, True, True), "and its page is there, to get it from")


@test("what git and a release leave out")
def _(t):
    import release
    import speech_harness
    import updater
    t.eq(said(t)["ignored"], [p for p in speech_harness.IGNORED if p.startswith("stt/")], "the program, the models and a recording on its way are never committed; Parseh's own files are")
    t.eq(("stt/" in release.CONTENT, "stt/" in updater.PERSONAL, "stt/" in release.MUST_HOLD, "stt/.gitkeep" in release.MUST_SHIP), (True, True, False, False), "a release ships none of it, and an update leaves it alone")


# ---------------------------------------------------------------- the names that are refused
MODELS = ["", " ", "large-v3/", "/large-v3", "../large-v3", "large-v3/../../x", "..", ".", "large-v3\x00", "large-v3\n", "large-v3 ", " large-v3", "LARGE-V3", "large_v3", "large-v3.bin", "large-v3-turbo/model.bin", "large-v3;rm -rf /",
          "$(id)", "`id`", "/etc/passwd", "C:\\Windows\\System32", "\\\\host\\share", "small", "medium", "distil-large-v3", "openai/whisper-large-v3", "https://example.com/model", "file:///etc/passwd", "large-v3\u202e", "l\u0430rge-v3",
          "runtime", "models", "tmp", None, 3, 3.5, True, b"large-v3", ["large-v3"], ("large-v3",), {"large-v3": 1}, object()]
MODES = ["", " ", "gpu", "CUDA", "cuda:0", "cuda ", "AUTO", "cpu ", "cpu;id", "mps", "rocm", "directml", "metal", "float16", "int8", "auto/../cpu", "cuda\x00", None, 0, 1, True, b"cpu", ["cpu"], {"cpu": 1}]


@contextlib.contextmanager
def untouched():
    """Nothing may look at the disk or fetch (a function test can start no program at all)."""
    def no(*_a, **_k):
        raise AssertionError("a refused name reached the disk, a program or the network")
    with contextlib.ExitStack() as s:
        for where, names in ((os, "makedirs listdir replace unlink rmdir walk"), (os.path, "isdir isfile exists"), (shutil, "rmtree"), (g.download, "fetch"), (g, "_run_probe")):
            for n in names.split():
                s.enter_context(mock.patch.object(where, n, no))
        yield


@test("a model or a way of working that is not offered")
def _(t):
    with Here(t) as h:
        t.eq((g.MODELS, g.MODELS[:2], g.ALLOWED_MODELS, g.DEFAULT_MODEL, g.MODES), (g.speechmodels.MODELS, ("large-v3-turbo", "large-v3"), frozenset(g.MODELS), "large-v3-turbo", ("auto", "cpu", "cuda")), "what is offered")
        t.eq([(g.check_model(k), g.model_dir(k)) for k in g.MODELS], [(k, str(h.stt / "models" / k)) for k in g.MODELS], "each in its own folder")
        with untouched():
            got = [(b, refusal(lambda: g.model_dir(b)), refusal(lambda: g.check_model(b)), g.model_ready(b), {refusal(lambda: f(b)).split(":")[0] for f in ((g.plan, g.build, g.remove, g.discard) if b != "runtime" else ())}) for b in MODELS]
            ways = [(b, refusal(lambda: g.check_mode(b)), refusal(lambda: g.resolve(b))) for b in MODES]
        t.eq([(show, d, c, r, sorted(e)) for show, d, c, r, e in got if (d, c, r) != ("ValueError", "bad-model", False) or "taken" in e], [], "%d names of a model are refused by every door, before anything is touched" % len(MODELS))
        t.eq([w for w in ways if w[1:] != ("bad-processing",) * 2], [], "%d ways of working too, before a look at the card" % len(MODES))
        h.answer = card()
        g.hardware(refresh=True)
        t.eq((g.COMPUTE, [g.resolve(m)[0] for m in g.MODES]), ({"cpu": "int8", "cuda": ("int8_float16", "float16")}, ["cuda", "cpu", "cuda"]), "what reaches the program is Parseh's own words")


@test("what the worker is started with")
def _(t):
    with Here(t) as h:
        t.eq((refusal(g.worker_env), h.stt.exists()), ("not-installed", False), "no program: nothing to start, and no folder made by asking")
        folder = h.program()
        env = g.worker_env()
        t.eq({k: env.get(k) for k in ("PYTHONPATH", "HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "ORT_DISABLE_TELEMETRY", "PYTHONNOUSERSITE", "PYTHONDONTWRITEBYTECODE", "PYTHONSAFEPATH", "PATH", "LD_LIBRARY_PATH")},
             {"PYTHONPATH": str(folder), **dict.fromkeys(("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "ORT_DISABLE_TELEMETRY", "PYTHONNOUSERSITE", "PYTHONDONTWRITEBYTECODE", "PYTHONSAFEPATH"), "1"), "PATH": None, "LD_LIBRARY_PATH": None},
             "the program alone, with no way to the network and nothing said to anybody")
        t.ok(env["HF_HOME"].startswith(str(h.stt)), "what it might keep stays in stt/")
        h.cuda(cublas={"loads": True, "name": "libcublas.so.12", "dir": "/opt/cuda-12.4/lib64"})
        t.eq(g.worker_env()["PATH" if os.name == "nt" else "LD_LIBRARY_PATH"].split(os.pathsep)[0], "/opt/cuda-12.4/lib64", "and the place where the card's library was found")


# ---------------------------------------------------------------- what is on the disk
@test("the program, as the disk says it")
def _(t):
    with Here(t) as h:
        st, s = g.status(), g.summary()
        t.eq((st["runtime"]["state"], st["runtime"]["have"], {m["state"] for m in st["models"].values()}, s["installed"], s["default_model"], g.installed(), g.runtime_dir()), ("absent", False, {"absent"}, False, None, [], None), "nothing here")
        g.sweep()
        t.eq(h.stt.exists(), False, "and looking makes no folder")
        folder, rt = h.program(), g.runtime()
        t.eq([rt[k] for k in ("state", "ready", "have", "generation", "python", "version", "ctranslate2")] + [g.runtime_dir(), g.runtime_ready()], ["ready", True, True, g.PIN["generation"], g.PYTAG, g.PIN["faster-whisper"], g.PIN["ctranslate2"], str(folder), True], "ready")
        other = "cp311" if g.PYTAG != "cp311" else "cp310"
        for state, words, kw in (("older", "older Parseh", {"generation": -1}), ("newer", "newer Parseh", {"generation": 1}), ("other_python", "installed for Python", {"tag": other}), ("broken", "incomplete", {"dists": [("faster_whisper", g.PIN["faster-whisper"])]}),
                                 ("broken", "", {"dists": [(d, "0.0.1" if v else "1.0") for d, v in g.REQUIRED]})):
            h.program(**kw)
            rt = g.runtime()
            t.eq((rt["state"], rt["ready"], rt["have"], g.runtime_dir()), (state, False, True, None), "%s %s: said, and not run" % (state, list(kw)))
            t.has(rt["why"], words, "and why")
        folder = h.program()
        (folder / "libctranslate2.so").write_bytes(b"x" * 5000)
        g._SIZES.clear()
        with mock.patch.object(g, "cannot_run", lambda: "This Parseh runs on Python 3.11."):
            rt = g.runtime()
        t.eq([rt[k] for k in ("state", "ready", "can_install", "why", "have", "size")], ["unavailable", False, False, "This Parseh runs on Python 3.11.", True, 5000], "a computer that cannot run it: why, and the room what is here takes")
        with mock.patch.object(g, "cannot_run", lambda: ""), mock.patch.object(g, "has_pip", lambda: False):
            why, rt = g.unavailable_reason(), g.runtime()
        t.eq((rt["ready"], rt["can_install"], [w for w in ("no pip", *STARTERS) if w not in why]), (True, False, []), "no pip: the one that is here works, another cannot be got, and what to press is said")


@test("a computer that cannot run it")
def _(t):
    with mock.patch.object(sys, "version_info", (3, 11, 4, "final", 0)):
        why = g.cannot_run()
    t.eq([w for w in ("Python 3.11", "Python 3.12", *STARTERS) if w not in why], [], "another Python: which, and what to press")
    for kind, more, words in ((None, {}, "no speech program for this kind of computer"), ("macOS arm64", {"_mac_major": 13}, "macOS 14"), ("macOS x86_64", {"_mac_major": 13}, ""), ("linux x86_64", {"_glibc": ("glibc", "2.17")}, "glibc 2.28"), ("linux x86_64", {"_glibc": ("", "")}, "GNU C library")):
        with mock.patch.object(g, "platform_key", lambda: kind), mock.patch.multiple(g, **{k: lambda v=v: v for k, v in more.items()}) if more else contextlib.nullcontext():
            why = g.cannot_run()
        t.has(why, words, "%s %s" % (kind, more)) if words else t.eq(why, "", "%s %s can" % (kind, more))
    deep = str(t.tmp / ("d" * 150) / "stt")

    def windows(at, long):
        with mock.patch.object(g.os, "name", "nt"), mock.patch.object(g, "STT_DIR", at), mock.patch.object(g, "_long_paths_on", lambda: long), mock.patch.object(g.os.path, "abspath", lambda p: p):
            return g._too_deep()
    t.eq([w for w in ("too deep for Windows", str(g.LONGEST_TREE_PATH), "turn on long paths in Windows (the guide's page on speech to text shows how)") if w not in windows(deep, False)], [], "Windows, in too deep a folder: said with the way out")
    t.eq((windows(deep, True), windows("C:\\Parseh\\stt", False), g._too_deep()), ("", "", ""), "not with long paths on, nor near the top, nor elsewhere")


@test("the models, as the disk says them")
def _(t):
    with Here(t) as h:
        h.program()
        h.model()
        m = g.model_info("large-v3")
        t.eq((m["state"], m["ready"], m["have"], m["size"], g.model_ready("large-v3"), g.model_ready("large-v3-turbo"), g.installed(), g.model_info("large-v3-turbo")["state"]), ("ready", True, True, h.sizes["large-v3"], True, False, ["large-v3"], "absent"), "ready, with its size")
        for state, words, kw in (("older", "older Parseh", {"revision": "c" * 40}), ("newer", "", {"revision": "c" * 40, "pin": g.PIN["generation"] + 3}), ("broken", "model.bin", {"cut": True})):
            h.model(**kw)
            m = g.model_info("large-v3")
            t.eq((m["state"], m["ready"], words in m["why"]), (state, False, True), state + ": why, and not used")
        (h.model() / "meta.json").unlink()
        t.eq(g.model_info("large-v3")["state"], "broken", "one that does not say what it is")


@test("what a page is told, without running anything")
def _(t):
    with Here(t) as h:
        h.model("large-v3-turbo")
        s = g.summary()
        m = s["models"][0]
        t.eq((s["installed"], m["have"], m["ready"], s["default_model"]), (False, True, False, None), "a model without the program is no speech to text")
        h.program()
        s = g.summary()
        t.eq((s["ok"], s["installed"], s["default_model"], s["settings"], s["runtime"]["state"], [m["id"] for m in s["models"]], set(s["languages"])), (True, True, "large-v3-turbo", "/settings/speech/", "ready", list(g.MODELS), set(g.speech_languages())), "both")
        t.eq([(m["label"], m["tag"]) for m in s["models"][:2]], [("faster-whisper / large-v3-turbo", "Recommended · faster and lighter"), ("faster-whisper / large-v3", "Higher accuracy · larger and slower")], "by their names")
        shutil.rmtree(h.stt / "models")
        h.model()
        t.eq(g.summary()["default_model"], "large-v3", "the larger is chosen where it is the only one")
        g.forget_hardware()
        before, st = h.looks, g.status()
        hw = st["hardware"]
        t.eq((h.looks - before, hw["cuda"]["state"], hw["checked"], hw["cpu"]["available"]), (0, "unchecked", False, True), "a status looks at no card")
        t.eq((st["pin"]["gpu"], st["dir"], st["modes"], st["requirements"][1]["what"][:6], "cuDNN is not needed" in st["requirements_note"], bool(json.dumps(st))), (g.GPU_NEEDS, "stt/", ["auto", "cpu", "cuda"], "cuBLAS", True, True), "and says what one needs")


# ---------------------------------------------------------------- the graphics card, the processor
@test("a graphics card that is proved, and one that is only there")
def _(t):
    with Here(t) as h:
        hw = g.hardware(refresh=True)
        c = hw["cuda"]
        t.eq((c["state"], c["detected"], c["ready"], hw["auto"], g.resolve("auto")), ("none", False, False, "cpu", ("cpu", "Automatic: on the CPU.")), "none")
        t.has(c["why"], "No NVIDIA graphics card", "said")
        c = h.cuda(cublas=NOT_READY)
        t.eq((c["state"], c["detected"], c["ready"], c["name"], c["memory"], len(c["missing"]), g.resolve("auto")), ("found-not-ready", True, False, "NVIDIA GeForce GTX 1650", 4294967296, 1, ("cpu", "Automatic: on the CPU.")), "one without its library is not used by Automatic")
        t.eq([w for w in ("cuBLAS for CUDA 12", "libcublas.so.12 was not found") if w not in c["missing"][0]], [], "and what is missing is named")
        try:
            g.resolve("cuda")
            t.ok(False, "asked for all the same, it is refused")
        except g.SpeechError as e:
            t.eq((e.code, [w for w in ("cuBLAS for CUDA 12", "CPU transcription still works") if w not in e.say]), ("gpu-unavailable", []), "asked for all the same, it is refused with the reason")
        for over, n, words in (({"ct2": None, "cuda_devices": None, "cuda_types": None}, 1, ["the speech program itself", "get it above"]), ({"cuda_devices": 0, "cuda_types": []}, 1, ["CUDA support"]),
                               ({"cuda_types": ["float32", "int8_float32"]}, 1, ["half-precision", "int8_float32"]), ({"cuda_types": ["float32"], "cublas": NOT_READY}, 2, ["half-precision"])):
            c = h.cuda(**over)
            t.eq((c["state"], len(c["missing"]), [w for w in words if w not in " ".join(c["missing"])]), ("found-not-ready", n, []), "what else is missing: " + words[0])
        h.program()
        c = h.cuda(ct2=None, ct2_error="OSError: [WinError 126] The specified module could not be found: ctranslate2.dll", cuda_devices=None, cuda_types=None)
        t.has(c["missing"][0], "installed but does not start on this computer", "a program that is here and does not start")
        t.lacks(c["missing"][0], "get it above", "is not to be got again")
        c = h.cuda()
        t.eq((c["state"], c["ready"], c["compute"], [g.resolve(m)[0] for m in g.MODES]), ("ready", True, "int8_float16", ["cuda", "cpu", "cuda"]), "ready: Automatic uses it, its arithmetic chosen by Parseh")
        t.eq(h.cuda(cuda_types=["float16", "float32"])["compute"], "float16", "or the other it can do")
        t.eq(h.cuda(cublas={"loads": True, "name": "x", "dir": "/opt/cuda-12.4/lib64"})["cublas_dir"], "/opt/cuda-12.4/lib64", "and where its library is")
        h.answer = {"error": "looking at the graphics card took more than 30 seconds"}
        hw = g.hardware(refresh=True)
        t.eq((hw["cuda"]["state"], hw["cuda"]["ready"], "30 seconds" in hw["cuda"]["why"], hw["auto"]), ("none", False, True, "cpu"), "a look that failed proves none")


@test("the three ways of working, as the pages offer them")
def _(t):
    with Here(t) as h:
        for answer, state, now, why in ((NO_CARD, "none", "cpu", "No NVIDIA"), (card(cublas=NOT_READY), "found-not-ready", "cpu", "cuBLAS for CUDA 12"), (card(), "ready", "cuda", "")):
            h.answer = answer
            g.hardware(refresh=True)
            hw, m = g.status()["hardware"], {m["id"]: m for m in g.summary()["processing"]}
            t.eq((hw["cuda"]["state"], hw["checked"], hw["auto"], m["auto"]["now"], m["auto"]["ready"], m["cpu"]["ready"], m["cuda"]["ready"]), (state, True, now, now, True, True, state == "ready"), "%s: Automatic is on the %s, and the CPU is always a choice" % (state, now))
            t.has(m["cuda"]["why"], why, "why not the card") if why else t.eq((m["cuda"]["name"], m["cuda"]["memory"]), ("NVIDIA GeForce GTX 1650", 4294967296), "the card by its name and memory")
            if state == "none":
                t.has(m["cuda"]["why"], "CPU transcription works", "and that the CPU works")


@test("when the card is looked at")
def _(t):
    with Here(t, card()) as h:
        g.hardware(), g.hardware()
        t.eq(h.looks, 1, "a look is kept")
        g.hardware(refresh=True)
        t.eq(h.looks, 2, "taken again when asked")
        t.clock.move(g.HARDWARE_TTL + 5)
        g.cached_hardware()
        t.eq(h.looks, 2, "never by what only reads it")
        g.hardware()
        t.eq(h.looks, 3, "and when it is old")
    for kind in ("macOS arm64", "macOS x86_64", "linux aarch64"):
        with Here(t, card(), kind) as h, mock.patch.object(g, "_mac_major", lambda: 15):
            c = g.hardware(refresh=True)["cuda"]
            t.eq((h.looks, c["state"], c["supported_build"], "no graphics-card support" in c["why"], g.resolve("auto")[0], g.cached_hardware()["cuda"]["state"]), (0, "none", False, True, "cpu", "none"), "%s: never, its program works on no card" % kind)


@test("the processor")
def _(t):
    with Here(t):
        cpu = g.cached_hardware()["cpu"]
        t.eq((cpu["available"], cpu["compute"], "Speech to text will work here" in cpu["said"]), (True, "int8", True), "always there")
        for phys, logical, want in ((1, 2, 1), (4, 8, 4), (8, 16, 8), (16, 24, 8), (64, 128, 8), (None, 24, 8), (None, 2, 1), (None, 1, 1), (12, 8, 8)):
            with mock.patch.object(g, "physical_cores", lambda: phys), mock.patch.object(g, "_logical_cores", lambda: logical):
                t.eq(g.cpu_threads(), want, "%s cores, %s processors: %d at work" % (phys, logical, want))
        with mock.patch.object(g, "cannot_run", lambda: "This Parseh runs on Python 3.13."):
            cpu = g._cpu()
        t.eq((cpu["available"], bool(re.match(r"^\d+ cores? available\.$", cpu["said"]))), (False, True), "promises nothing where the program cannot run")

    def records(pointer):       # Windows' own table: 8 cores, 16 caches, a package, a NUMA node, each a mask, what it is, and 16 bytes
        return b"".join(struct.pack("<Q" if pointer == 8 else "<I", 0xFF) + struct.pack("<I", rel) + b"\0" * (20 if pointer == 8 else 16) for rel in [0] * 8 + [2] * 16 + [1, 3])
    t.eq([g._cores_in(records(8), 8), g._cores_in(records(4), 4), g._cores_in(b"", 8), g._cores_in(records(8)[:-5], 8)], [8, 8, 0, 8], "Windows' table of cores, on 64 and 32 bits, empty, and cut short")
    for cores, want in ((8, (8, 16, 8)), (0, None)):
        g.physical_cores.cache_clear()
        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(g, "_windows_cores", lambda: cores), mock.patch.object(g, "_logical_cores", lambda: 16):
            cpu = g._cpu()
            t.eq((cpu["cores"], cpu["logical"], cpu["threads"]) if want else g.physical_cores(), want, "Windows says its cores, not its processors" if want else "or says that it does not know")
        g.physical_cores.cache_clear()


@test("the look itself")
def _(t):
    s = said(t)
    p = s["probe"]["said"]
    t.eq((s["probe"]["code"], p["python"], {"ct2", "cublas", "smi", "seconds"} <= set(p), "loads" in p["cublas"], p["smi"] is None or {"name", "memory", "driver"} <= set(p["smi"])), (0, "%d.%d" % sys.version_info[:2], True, True, True), "one line, with or without the program and a card")
    t.eq(s["probe, no scan"]["said"]["cublas"].get("dir"), None, "told not to, it looks in no usual place")
    c = g._cuda_from(s["looked"])
    t.eq(("error" in s["looked"], c["state"] in ("none", "found-not-ready", "ready"), c["state"] != "found-not-ready" or bool(c["missing"])), (False, True, True), "and Parseh reads an answer from it on this computer")
    text = source("lib/sttprobe.py")
    t.eq({a.name.split(".")[0] for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Import) for a in n.names} - set(sys.stdlib_module_names) - {"ctranslate2"}, set(), "it needs Python alone, and looks whether the program is there")
    t.has(text.splitlines()[1], "SPDX-License-Identifier: GPL-3.0-or-later", "and says its licence")


# ---------------------------------------------------------------- taken away
@test("what is taken away, and what is in use")
def _(t):
    with Here(t) as h:
        folder = h.program()
        (folder / "_ext.so").write_bytes(b"x" * 500)
        h.model()
        for p in ("dict/fa.db", "config/prefs.json"):
            (t.tmp / p).parent.mkdir()
            (t.tmp / p).write_bytes(b"mine")
        t.eq((g.remove("runtime"), (h.stt / "runtime").exists(), g.model_ready("large-v3"), g.runtime()["state"], [(t.tmp / p).read_bytes() for p in ("dict/fa.db", "config/prefs.json")]), (500, False, True, "absent", [b"mine"] * 2), "the program goes alone, and what it gives back is said")
        h.program()
        h.model("large-v3-turbo")
        part = h.stt / "models/large-v3.part"
        part.mkdir()
        (part / "model.bin.part").write_bytes(b"half")
        with g.using("large-v3"):
            t.eq((g.in_use("large-v3"), g.in_use("large-v3-turbo"), g.in_use("runtime"), refusal(lambda: g.remove("large-v3")), refusal(lambda: g.remove("runtime")), g.model_ready("large-v3")), (True, False, True, "in-use", "in-use", True), "a model at work is kept, and the program with it")
            g.remove("large-v3-turbo")
            t.eq(g.model_info("large-v3-turbo")["state"], "absent", "another may go meanwhile")
        h.model("large-v3-turbo")
        g.remove("large-v3")
        t.eq((g.in_use(), [p.name for p in (h.stt / "models").iterdir()], (h.stt / "runtime").is_dir(), refusal(lambda: g.remove("nothing"))), (False, ["large-v3-turbo"], True, "bad-part"), "a model goes with its stopped download, and nothing else")


@test("what a Parseh that was killed left")
def _(t):
    with Here(t) as h:
        kept = ["models/large-v3-turbo.part/model.bin.part", "models/large-v3-turbo.part/model.bin.part.json", "models/large-v3/model.bin", "runtime/1-cp312/ctranslate2/x.so"]
        for rel in ("tmp/job-1.pcm", "tmp/pip-123/wheel.whl", "tmp/hf/cache", "runtime.part-99/numpy/x.so", ".trash-5-runtime/a", "runtime/.trash-1-old/a", "runtime/.old-1/a", "models/.trash-2-large-v3/model.bin", *kept):
            (h.stt / rel).parent.mkdir(parents=True, exist_ok=True)
            (h.stt / rel).write_bytes(b"x")
        g.sweep()
        t.eq((sorted(str(p.relative_to(h.stt)) for p in h.stt.rglob("*") if p.is_file()), (h.stt / "tmp").is_dir()), (kept, True), "goes when Parseh starts; a download that was stopped waits, and what is installed stays")
    s = said(t)
    t.eq([s["ended"], s["killed"]], s["signals"], "a program of its own ends with the server, and is killed if it does not listen")
    tree = ast.parse(source("serve.py"))
    calls = lambda node: [n for n in ast.walk(node) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and (n.value.id, n.attr) == ("sttjobs", "startup")]
    after = next(n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "START_AFTER_BIND")
    t.eq((len(calls(tree)), len([1 for f in ast.walk(after) if isinstance(f, ast.Lambda) for _ in calls(f)])), (1, 1), "the server sweeps once it is up, not when it is read")
    import sttjobs
    import wavefile
    import wordtimes
    asked, no = [], lambda *_a, **_k: None
    with mock.patch.object(g, "sweep", lambda *_a, **_k: asked.append(1)), mock.patch.object(wavefile, "sweep", no), mock.patch.object(wordtimes, "sweep", no):
        sttjobs.startup()
    t.eq(asked, [1], "that step takes away what was left")
