# SPDX-License-Identifier: GPL-3.0-or-later
"""THE OPTIONAL SENTENCE MODEL (a0.8.5): its pins, the seam the Words builder calls (docs/words.md, "The sentence model"), the
worker's arithmetic, the install from a made-up download (stopped, failed in words, gone on with, a wrong file, too little
room, removed), and its door in Settings.  pip, PyTorch's environment and the worker's own program are real in
tests/smart/journey/words-sentmodel.mjs; the page is tests/smart/page/settings-models.mjs."""
import download
from fn import test
import getsentmodel
import io
import languages
import os
import re
import scene
import sentmodel
import sentmodelfake
import sentmodelpins as pins
import sentmodelworker as worker
import shutil
import sys
import tempfile
import time
from unittest import mock
import urllib.error
import web

W = scene.LOADED["words-rules"]
Case, on = W.Case, W.on

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

HEX = re.compile(r"^[0-9a-f]{64}$")


class Pins(Case):
    pass


@test("the sentence model: every computer has the pinned program")
@on(Pins)
def _(t, me):
    me.look.eq(set(pins.WHEELS), {"linux x86_64", "linux aarch64", "macOS arm64", "windows amd64"})
    for key, rows in pins.WHEELS.items():
        names = {r[0].split("-")[0].lower() for r in rows}
        me.look.has("torch", names, key)
        me.look.has("transformers", names, key)
        torch = [r for r in rows if r[0].startswith("torch-")][0]
        me.look.ok(torch[0].startswith("torch-%s" % pins.TORCH_VERSION), torch[0])
        me.look.ok([r for r in rows if r[0].startswith("transformers-%s-" % pins.TRANSFORMERS_VERSION)], key)
        for name, url, size, sha in rows:
            me.look.ok(name.endswith(".whl"), name)
            me.look.ok(url.startswith("https://"), url)
            me.look.ok(HEX.match(sha), name)
            me.look.ok(size > 0, name)
            me.look.ok(re.search(r"-(cp312-cp312|cp3\d+-abi3|py3-none|py2\.py3-none)-", name), name)
        me.look.eq(len({r[0].split("-")[0].lower() for r in rows}), len(rows), "one file a package: " + key)
    me.look.has("colorama", {r[0].split("-")[0] for r in pins.WHEELS["windows amd64"]})
    me.look.eq(bool([r for r in sum(pins.WHEELS.values(), ()) if "nvidia" in r[0].lower() or "cuda" in r[0]]), False)


@test("the sentence model: model files are pinned")
@on(Pins)
def _(t, me):
    for name in ("config.json", "model.safetensors", "tokenizer.json", "vocab.txt", "2_Dense/model.safetensors"):
        sha, size = pins.MODEL_FILES[name]
        me.look.ok(HEX.match(sha), name)
        me.look.ok(size > 0)
    me.look.eq(len(pins.MODEL_REVISION), 40)
    me.look.ok(pins.MODEL_FILES["model.safetensors"][1] > (1800 * 1000 * 1000))


@test("the sentence model: every language of parseh is known to the model")
@on(Pins)
def _(t, me):
    for code in languages.CODES:
        me.look.ok(sentmodel.knows(code), code)
    for code in languages.GLOSS_CODES:
        me.look.ok(sentmodel.knows(code), code)
    t.ok(sentmodel.knows("ar.egy"), "a variety is its language")
    me.look.eq(bool(sentmodel.knows("xx")), False)
    me.look.eq(bool(sentmodel.knows("")), False)


class Seam(Case):
    pass


@test("the sentence model: the made up scorer stands in")
@on(Seam)
def _(t, me):
    with mock.patch.dict(os.environ, {sentmodel.ENV_FAKE: os.path.join(ROOT, "tests", "sentmodelfake.py")}):
        me.look.eq(sentmodel.status(), {"installed": True, "pin": "fake-pin-1"})
        me.look.eq(bool(sentmodel.knows("xx")), False)
        with sentmodel.open() as s:
            me.look.eq(s.score([("a", "a"), ("a", "b")]), [1.0, 0.5])


@test("the sentence model: not installed is said and raised")
@on(Seam)
def _(t, me):
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(getsentmodel, "FOLDER", tmp):
        me.look.eq(sentmodel.status(), {"installed": False, "pin": None})
        with me.look.raises(sentmodel.Unavailable) as e:
            sentmodel.open()
        me.look.has("Settings", str(e.exception))


@test("the sentence model: pin follows the worker code")
@on(Seam)
def _(t, me):
    a = getsentmodel.pin()
    me.look.has(pins.MODEL_REVISION[:12], a)
    with mock.patch.object(getsentmodel, "_worker_digest", lambda: "00000000"):
        me.look.ok(getsentmodel.pin() != a)


class PairPage(Case):
    """E: the pair's tick, kept per pair, and what the pair's page is told of the model."""


@test("the sentence model: the tick is a pair setting on by default")
@on(PairPage)
def _(t, me):
    import wordstore
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(wordstore, "WORDS_DIR", tmp):
        me.look.ok(wordstore.settings("it", "en")["sentence_model"] is True)
        wordstore.set_settings("it", "en", {"sentence_model": False})
        me.look.ok(wordstore.settings("it", "en")["sentence_model"] is False)
        with me.look.raises(wordstore.WordsError):
            wordstore.set_settings("it", "en", {"sentence_model": "no"})


@test("the sentence model: the page is told installed known and where")
@on(PairPage)
def _(t, me):
    import wordspage
    with mock.patch.dict(os.environ, {sentmodel.ENV_FAKE: os.path.join(ROOT, "tests", "sentmodelfake.py")}):
        me.look.eq(wordspage.sentmodel_view("it", "en"), {"installed": True, "knows": True, "unknown": [],
                                                                "page": "/settings/sentence-model/"})
        with mock.patch.object(sentmodel, "knows", lambda c: c != "it"):
            v = wordspage.sentmodel_view("it", "en")
            me.look.eq((v["knows"], v["unknown"]), (False, [languages.get("it").name]))
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(getsentmodel, "FOLDER", tmp):
        me.look.eq(bool(wordspage.sentmodel_view("it", "en")["installed"]), False)


class Arithmetic(Case):
    pass


@test("the sentence model: pieces go to the group whose spans hold them")
@on(Arithmetic)
def _(t, me):
    # سفارش ... دادم: one group of two spans; [CLS] and [SEP] in none; a piece across two words in none
    offsets = [(0, 0), (0, 2), (3, 8), (9, 12), (13, 17), (4, 10), (0, 0)]
    spans = [[[0, 2]], [[3, 8], [13, 17]], [[9, 12]]]
    me.look.eq(worker.groups_of_pieces(offsets, spans), [None, 0, 1, 2, 1, None, None])


@test("the sentence model: links are the pairs that choose each other")
@on(Arithmetic)
def _(t, me):
    sim = [[0.9, 0.1, 0.2],
           [0.8, 0.3, 0.1],
           [0.1, None, 0.7]]
    me.look.eq(worker.mutual(sim), [[0, 0, 0.9], [2, 2, 0.7]])
    t.eq(worker.mutual([[0.5, 0.5]]), [[0, 0, 0.5]], "a tie goes to the lower index")
    me.look.eq(worker.mutual([[None]]), [])
    me.look.eq(worker.mutual([]), [])


class Install(Case):
    """The program and the model made up (sentmodelfake.py), answered by web.py; pip's own work is the journey's."""
    url = "https://models.example"

    def setUp(self):
        import tasks
        self.files, self.asked, self.status, self.slow, self.pip = {}, [], 0, 0, []
        self.after(sentmodelfake.use(self, os.path.join(self.tmp, "sentmodel")))
        me = self

        class Answer(web.Answer):
            """A piece at a time, each after me.slow seconds, and with what lib/download.py needs to go on with a file."""
            def __init__(self, url, body, status=200, headers=None, head=False):
                super().__init__(url, body, status, {**(headers or {}), "ETag": '"made-up"', "Accept-Ranges": "bytes"}, head)
                me.asked.append((url[len(me.url):], (headers or {}).get("Content-Range")))

            def read(self, n=-1):
                if self.url.endswith("/m/model.safetensors"):
                    time.sleep(me.slow)
                return super().read(n)

        def installed(files, say, done, total):
            self.pip.append([f[0] for f in files])
            os.makedirs(os.path.dirname(getsentmodel.python()), exist_ok=True)
            open(getsentmodel.python(), "w").close()
            getsentmodel._write_json(os.path.join(getsentmodel.runtime_dir(), getsentmodel.RUNTIME_MARK), {"generation": pins.GENERATION})
            shutil.rmtree(getsentmodel.wheels_dir(), ignore_errors=True)
        self.put(mock.patch.object(web, "Answer", Answer), mock.patch.object(getsentmodel, "_install_runtime", installed),
                 mock.patch.object(tasks, "STORE", os.path.join(self.tmp, "tasks")), mock.patch.object(getsentmodel, "_JOB", {"state": "idle"}))
        web.answers((r"^https://models\.example/", self.answer))
        self.after(getsentmodel.stop_all)

    def answer(self, url, _data):
        path = url[len(self.url):]
        if self.status and path.endswith("/model.safetensors"):
            raise urllib.error.HTTPError(url, self.status, "Service Unavailable", {}, io.BytesIO(b""))
        return self.files[path]

    def start(self, state):
        """An install, to its end -> what is said of it."""
        self.asked.clear()
        self.look.eq(getsentmodel.start()[1], 202, "start")
        return self.wait(state)

    def wait(self, state, seconds=120):
        end = time.time() + seconds
        while time.time() < end:
            if getsentmodel.job().get("state") == state:
                return getsentmodel.job()
            time.sleep(0.05)
        raise AssertionError("no %s: %r" % (state, getsentmodel.job()))


@test("the sentence model: stopped in its download it keeps what arrived, and goes on from there")
@on(Install)
def _(t, me):
    every = sum(b for _h, b in pins.MODEL_FILES.values())
    s = getsentmodel.sizes()
    me.look.eq((s["download"], s["have"]), (sum(r[2] for r in pins.WHEELS[getsentmodel.platform_key()]) + every, 0))
    me.look.eq(getsentmodel.installed(), False)
    big = os.path.join(getsentmodel.model_dir(), "model.safetensors")
    me.slow = 0.05
    me.look.eq(getsentmodel.start()[1], 202)
    end = time.time() + 120
    while time.time() < end and not download.leftover(big):
        time.sleep(0.05)
    t.ok(getsentmodel.runtime_here(), "the program is installed before the model is fetched")
    me.look.ok(getsentmodel.stop())
    me.wait("stopped")
    had = download.leftover(big)
    t.ok(0 < had < pins.MODEL_FILES["model.safetensors"][1], "what arrived of the big file is kept", had)
    me.look.eq(getsentmodel.installed(), False)
    s = getsentmodel.sizes()
    t.eq(s["download"] - s["have"], every - s["have"], "with the program installed, what is left to fetch is the model's rest alone")
    me.look.ok(0 < s["have"] < every, s)
    t.eq(os.path.exists(getsentmodel.wheels_dir()), False, "the program's files go once it is installed")
    # a failure, in words, and it goes on
    me.slow, me.status = 0, 503
    job = me.start("failed")
    me.look.has("503", job["error"])
    me.look.has("Go on", job["error"])
    me.look.lacks("Traceback", job["error"])
    me.status = 0
    me.start("done")
    t.eq([r for p, r in me.asked if p == "/m/model.safetensors"][:1], ["bytes %d-%d/%d" % (had, len(me.files["/m/model.safetensors"]) - 1, len(me.files["/m/model.safetensors"]))],
         "gone on with, the big file is asked for from where it stood")
    t.eq((len(me.pip), [p for p, _r in me.asked if p.startswith("/w/")]), (1, []), "the program is not fetched again")
    me.look.eq((getsentmodel.installed(), sentmodel.status()["pin"] is not None), (True, True))
    # and removed: the folder goes
    me.look.ok(getsentmodel.remove())
    me.look.eq((os.path.exists(getsentmodel.FOLDER), getsentmodel.installed(), sentmodel.status()), (False, False, {"installed": False, "pin": None}))


@test("the sentence model: a wrong file is thrown away, and too little room is said")
@on(Install)
def _(t, me):
    me.start("done")
    here, good = os.path.join(getsentmodel.model_dir(), "config.json"), me.files["/m/config.json"]
    os.unlink(here)
    me.files["/m/config.json"] = b"x" * len(good)
    me.look.has("different from the one Parseh knows", me.start("failed")["error"])
    me.look.eq(os.path.exists(here), False)
    me.files["/m/config.json"] = good
    me.start("done")
    me.look.ok(getsentmodel.installed())
    os.unlink(here)
    with mock.patch.object(shutil, "disk_usage", lambda p: mock.Mock(free=10)):
        me.look.has("Free some space", me.start("failed")["error"])
    me.start("done")
    me.look.ok(getsentmodel.installed())




class Status(Case):
    pass


@test("the sentence model: an install that ends while it is asked is not said to have ended with nothing installed")
@on(Status)
def _(t, me):
    """The page asks again only while an install runs.  Told "done" and "not installed" in one answer (the disk looked
    at before the end, the job after), it stood at "Not installed" until it was loaded again (a0.8.8)."""
    tmp = me.tmp
    here = []

    def ends(_folder):                      # the last file arrives in the middle of the answer
        here.append(True)
        getsentmodel._note(state="done")
        return 0
    with mock.patch.object(getsentmodel, "FOLDER", tmp), mock.patch.object(getsentmodel, "_tree_size", ends), \
            mock.patch.object(getsentmodel, "_JOB", {"state": "running"}), \
            mock.patch.object(getsentmodel, "runtime_here", lambda: True), \
            mock.patch.object(getsentmodel, "model_here", lambda: bool(here)):
        first, then = getsentmodel.status(), getsentmodel.status()
    me.look.eq((first["installed"], first["job"]["state"]), (False, "running"))
    me.look.eq((then["installed"], then["job"]["state"]), (True, "done"))


class Refusals(Case):
    pass


@test("the sentence model: another python is told what to do")
@on(Refusals)
def _(t, me):
    with mock.patch.object(sys, "version_info", (3, 11, 0)):
        me.look.has("Python 3.12", getsentmodel.cannot_run())


@test("the sentence model: an intel mac is told")
@on(Refusals)
def _(t, me):
    with mock.patch.object(getsentmodel, "platform_key", lambda: "macOS x86_64"):
        me.look.has("Intel", getsentmodel.cannot_run())
        with me.look.raises(getsentmodel.ModelError):
            getsentmodel.start()


@test("the sentence model: an old glibc is told")
@on(Refusals)
def _(t, me):
    with mock.patch.object(getsentmodel, "platform_key", lambda: "linux x86_64"), \
            mock.patch.object(getsentmodel, "_glibc", lambda: ("glibc", "2.17")):
        me.look.has("glibc 2.28", getsentmodel.cannot_run())


class Door(Case):
    pass


@test("the sentence model: state and refusals")
@on(Door)
def _(t, me):
    import sentmodelpage
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(getsentmodel, "FOLDER", tmp):
        code, v = sentmodelpage.api("state", {})
        me.look.eq(code, 200)
        me.look.eq(bool(v["model"]["installed"]), False)
        me.look.ok(v["model"]["sizes"]["download"] > (1900 * 1000 * 1000))
        me.look.eq(v["unknown"], [])
        with mock.patch("appmode.on", lambda: True):
            code, v = sentmodelpage.api("get", {})
            me.look.eq(code, 400)
            me.look.has("never on a device", v["error"])
        me.look.eq(sentmodelpage.api("nothing", {})[0], 404)


@test("the sentence model: the hub has the door on a computer only")
@on(Door)
def _(t, me):
    import network
    import settingspage
    import glossmodel
    import glossmodelsent
    # never the install's own models (a checkout with glossmodel/writing.json said "writing model: large", one
    # with the light sentence model in glossmodel/sentence/ "light sentence model")
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(getsentmodel, "FOLDER", tmp), \
            mock.patch.object(network, "STORE", os.path.join(tmp, "network.json")), \
            mock.patch.object(glossmodel, "FOLDER", tmp), \
            mock.patch.object(glossmodel, "WRITING", os.path.join(tmp, "writing.json")), \
            mock.patch.object(glossmodelsent, "FOLDER", os.path.join(tmp, "glossmodel")):
        hub = settingspage.hub()
        me.look.has('href="/settings/sentence-model/"', hub)
        me.look.has("none installed", hub)    # a0.8.7: one door, three models
        t.eq('<a class="door" data-layout="browser" href="/settings/sentence-model/"' in hub, True, "hidden on the phone form")
    for route in ("state", "get", "stop", "remove"):
        me.look.has("/settings/api/sentence-model/" + route, settingspage.ROUTES)
    me.look.has('<a data-layout="browser" class="sdoor" href="/settings/sentence-model/"', settingspage.settings_doors("/settings/"), "hidden on the phone form")
