# SPDX-License-Identifier: GPL-3.0-or-later
"""SETTINGS → SPEECH TO TEXT, each scene a computer of its own: what is installed there, what its graphics card says, and how a
download goes.  What stands in is what no test can have: the look at the card (getstt._run_probe) and the fetching itself
(getstt.build walks the bar of a download and leaves the folders a real one leaves, the models as sparse files of their real
sizes).  The page, its routes, the jobs and what is read from the disk are Parseh's."""
import hashlib
import json
import shutil
import time

from scene import scene

TYPES = ["float16", "float32", "int8", "int8_float16", "int8_float32"]


def card(devices=0, loads=False, smi=None, **more):
    return {"python": "3.12", "ct2": "4.8.2", "cuda_devices": devices, "cuda_types": TYPES if devices else [], "cpu_types": ["int8"],
            "cublas": {"loads": loads, "name": "libcublas.so.12", "dir": None, **more}, "smi": smi}


CARDS = {
    "none": card(),
    "found-not-ready": card(1, error="libcublas.so.12: cannot open shared object file",
                            smi={"name": "NVIDIA GeForce GTX 1650", "memory": 4294967296, "driver": "595.91.07", "compute_cap": "7.5"}),
    "ready": card(1, True, {"name": "NVIDIA GeForce RTX 4070", "memory": 12884901888, "driver": "595.91.07", "compute_cap": "8.9"}),
    "error": {"error": "looking at the graphics card took more than 30 seconds"}}
NO_PYTHON = "This Parseh runs on Python 3.11, and the speech program is built for Python 3.12 only."
NO_BUILD = "There is no speech program for this kind of computer (freebsd14, amd64)."
NO_NET = "Parseh could not reach the package server (pypi.org). Check the connection and press Start again; nothing was installed."
WORLD = {}


def sparse(path, size):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.truncate(size)


def lay(runtime="absent", **models):
    """What is on the disk: a program that is ready, older, newer, of other_python or broken, and models beside it."""
    import getstt
    stt = WORLD["stt"]
    shutil.rmtree(stt, ignore_errors=True)
    getstt._SIZES.clear()
    if runtime != "absent":
        gen = getstt.PIN["generation"] + {"older": -1, "newer": 1}.get(runtime, 0)
        folder = stt / "runtime" / ("%d-%s" % (gen, "cp311" if runtime == "other_python" else getstt.PYTAG))
        for d, v in getstt.REQUIRED if runtime != "broken" else getstt.REQUIRED[:1]:
            (folder / ("%s-%s.dist-info" % (d, v or "1.0"))).mkdir(parents=True)
        sparse(folder / "ctranslate2" / "libctranslate2.so.4.8.2", 300_000_000)
    for key, state in models.items():
        key = {"turbo": "large-v3-turbo", "large": "large-v3"}.get(key, key.replace("_", "-"))
        if state != "ready":
            continue
        pin = getstt.MODEL_PINS[key]
        for name, (_sha, size) in pin["files"].items():
            sparse(stt / "models" / key / name, size)
        (stt / "models" / key / "meta.json").write_text(json.dumps(
            {"model": key, "repo": pin["repo"], "revision": pin["revision"], "pin": getstt.PIN["generation"], "built": "2026-09-28"}))


def build(key, say=print, progress=None, cancel=None):
    """A download of WORLD's seconds, a hundredth of it at a time."""
    import download
    import getstt
    total = getstt.plan(key)["download"] or 1
    with getstt.using(key):
        for i in range(101):
            download.check(cancel)
            if progress:
                progress(total * i // 100, total, "build" if key == "runtime" and i > 90 else "download")
            if WORLD["fail"] and i == 50:
                raise SystemExit("getstt: " + WORLD["fail"])
            say("    %d%%" % i)
            time.sleep(WORLD["seconds"] / 100)
        have = {k: "ready" for k in getstt.MODELS if getstt.model_info(k)["ready"]}
        if key != "runtime":
            have[key] = "ready"
        lay("ready", **have)
    return 1


def computer(name, runtime="absent", models=(), card="none", why="", has_build=True, seconds=20, fail="", elsewhere=False, opens="/settings/speech/", more=None):
    @scene("speech/" + name)
    def _(s):
        s.door()
        import getstt
        WORLD.update(stt=s.tree / "stt", card=card, why=why, seconds=seconds, fail=fail)
        getstt.STT_DIR = str(WORLD["stt"])
        getstt.platform_key = lambda: "linux x86_64" if has_build else None
        getstt.unavailable_reason = getstt.cannot_run = lambda: WORLD["why"]
        getstt._run_probe = lambda timeout=30: dict(CARDS[WORLD["card"]])
        getstt.build = build
        lay(runtime, **dict.fromkeys(models, "ready"))
        if elsewhere:
            import network
            network.where = lambda _ip, doc=None: network.LAN
            network.may_connect, network.let_in = (lambda _ip, doc=None: True), (lambda *_a, **_k: True)
        if more:
            more(s)
        s.opens(opens)

    @_.later("the card is ready")
    def _ready(_s):
        WORLD["card"] = "ready"

    @_.later("the card cannot be looked at")
    def _error(_s):
        WORLD["card"] = "error"

    @_.later("the connection is back")
    def _back(_s):
        WORLD["fail"] = ""
    return _


computer("nothing", seconds=100)
computer("nothing, another device", seconds=100, elsewhere=True)
computer("no connection", fail=NO_NET)
computer("turbo", "ready", ["turbo"])
computer("turbo, another device", "ready", ["turbo"], elsewhere=True)
computer("large", "ready", ["large"])
computer("card not ready", "ready", ["turbo"], card="found-not-ready")
for state in ("older", "newer", "other_python", "broken"):
    computer(state, state, ["turbo"], seconds=5)
computer("old, and no Python for it", "older", why=NO_PYTHON)
computer("here, and no Python for it", "ready", why=NO_PYTHON)
computer("no build of it", why=NO_BUILD, has_build=False)
computer("hub", opens="/settings/")


def persian(_s):
    import getstt
    import speechconfig
    speechconfig.select("fa", "fa-fast")
    speechconfig.select("hi", "hi-accuracy")
    getstt.MODEL_INFO["de-turbo"] = dict(getstt.MODEL_INFO["de-turbo"], label="German <img src=x onerror=window.bad=1>")
    getstt.MODEL_INFO["hi-fast"] = dict(getstt.MODEL_INFO["hi-fast"], available=False, availability_reason="A verified package is not yet available.")


computer("languages", "ready", ["turbo", "fa_fast", "fa_accuracy", "hi_accuracy", "it_turbo"], more=persian)


def package(_s):
    """A model that is not fetched but brought: its files in a ZIP the person has.  (What is asked of the ZIP itself is
    tests/test_speech_packages.py.)"""
    import getstt
    import speechpackages
    body = b"p" * 16
    pin = getstt.MODEL_PINS["it-turbo"]
    pin.update(distribution="local-package", package_name="italian-prepared.zip", package_size=16, package_sha256=hashlib.sha256(body).hexdigest())
    getstt.MODEL_INFO["it-turbo"] = dict(getstt.MODEL_INFO["it-turbo"], distribution="local-package")

    def take(model, stream, length, cancel=None, progress=None):
        if stream.read(length) != body:
            raise speechpackages.PackageError("not the bytes that were chosen")
        for name, (_sha, size) in pin["files"].items():
            sparse(speechpackages.cache_root() / model / pin["revision"] / name, size)
    speechpackages.import_stream = take
    speechpackages.PREPARED_ROOT = WORLD["stt"] / "none"


computer("a package", "ready", ["turbo"], more=package, seconds=5)
