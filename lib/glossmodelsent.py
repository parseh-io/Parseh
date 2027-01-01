# SPDX-License-Identifier: GPL-3.0-or-later
"""The light sentence model (a0.8.7): getting it, knowing what is here, removing it, and its program.

A multilingual encoder of a few hundred MB, run by ONNX Runtime in the program Parseh already has for speech, the
aligners and the translators (lib/getstt.py), so no PyTorch and no graphics card.  It answers the same calls as
LaBSE's seam (lib/sentmodel.py: score, links) and one more, `near`: how near a sentence is to texts in its own
language (a sense's definition and examples).  LaBSE stays for who has it; lib/glossmodel.py says which one a
caller gets.

    glossmodel/sentence/<id>/   model.onnx, tokenizer.json, parseh-model.json  (kept by updates, never in backups)
    glossmodel/tmp/             the downloads while they arrive

THE FILES are the model's own published ONNX export and tokenizer, pinned by repository, revision, size and SHA-256
(PIN), fetched through lib/download.py (Stop, a dropped connection and a restart resume).  One change is made here,
on this computer, by rule: the published graph answers only its last layer, and word links are read from a middle
one, so that layer's tensor is named as one more output of the graph (add_output: a few bytes appended to the
file's graph, nothing else touched).  The file that results is checked against its own SHA-256 too
(PIN["made_sha256"]), so the program runs exactly the bytes measured here.

Nothing is fetched or started until somebody asks on Settings; status() reads files only.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

ROOT = os.path.dirname(HERE)
FOLDER = os.path.join(ROOT, "glossmodel")
WORKER = os.path.join(HERE, "glossmodelsentworker.py")
MARK = "parseh-model.json"
LOAD_SECONDS = 120
CALL_SECONDS = 60
ITEM_SECONDS = 0.5
MAX_LINE = 1 << 28
DISK_MARGIN = 300 * 1000 * 1000
URL = "https://huggingface.co/%(repo)s/resolve/%(revision)s/%(file)s"

# THE MODEL (chosen 2026-12-22 by trying the open multilingual ones on Persian and Turkish).  Filled by the trial; `files` maps the name it is kept under to
# (the file in the repository, size, SHA-256).
PIN = {
    "id": "mpnet-4328cf26390c",
    "name": "multilingual MPNet",
    "repo": "sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
    "revision": "4328cf26390c98c5e3c738b4460a05b95f4911f5",
    "files": {
        "published.onnx": ("onnx/model_quint8_avx2.onnx", 278802503,
                           "82f6b58b509e6f87a3c181fd08a94376499faa6c344eea0b36214d47d3943e61"),
        "tokenizer.json": ("tokenizer.json", 9081518,
                           "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8"),
    },
    # the sentence vector: the mean of the last layer's tokens (the model's own pooling, sentence-transformers'
    # 1_Pooling/config.json: pooling_mode_mean_tokens); no text before a sentence
    "pool": "mean", "prefix": "", "passage": "",
    "layers": 12,
    # words are linked at the 5th layer: on 600 fa-en pairs of the owner's corpus, 84.7 % of the Persian words whose
    # dictionary meaning stands in the translation were linked to it (LaBSE's best, its 5th layer, 86.1 %; this
    # model's last layer about 80 %), and 91 % of LaBSE's own links at its 4th layer were the same
    "link_layer": 5,
    "link_output": "/encoder/layer.4/output/LayerNorm/Add_1_output_0",
    "made_size": 278802561,
    "made_sha256": "15f6990a72d5b9f2708b47268a8b43ef05d4358ca9157ca418e9ee64aacc3696",
    "licence": "Apache-2.0",
    "licence_url": "https://www.apache.org/licenses/LICENSE-2.0",
    "credit": ("paraphrase-multilingual-mpnet-base-v2 by the sentence-transformers project (Nils Reimers and Iryna "
               "Gurevych, \u201cMaking Monolingual Sentence Embeddings Multilingual using Knowledge Distillation\u201d, "
               "2020), its own ONNX export quantised to 8 bits, under the Apache License 2.0, from Hugging Face"),
    "page": "https://huggingface.co/sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
    # the languages it was trained on (its model card), as Parseh's codes
    "languages": ("ar", "bg", "ca", "cs", "da", "de", "el", "en", "es", "et", "fa", "fi", "fr", "gl", "gu", "he", "hi",
                  "hr", "hu", "hy", "id", "it", "ja", "ka", "ko", "ku", "lt", "lv", "mk", "mn", "mr", "ms", "my", "nb",
                  "nl", "pl", "pt", "ro", "ru", "sk", "sl", "sq", "sr", "sv", "th", "tr", "uk", "ur", "vi", "zh"),
    # measured 2026-12-22 on an i9-12900K, 8 threads, through this program
    "measured": {
        "memory": "About 700 MB while it is used; nothing at any other time.",
        "page": "About 6 seconds on the computer it was measured on (8 threads of an i9-12900K): each sentence of "
                "a page of 250 words weighed against every meaning of its words, and its words linked.",
        "gain": "Which meaning a sentence is nearest to, among a word's senses and their examples; which word of a "
                "translation answers which; the chunk's phrase ranked. Without it, these witnesses are not asked "
                "and the others decide.",
    },
}


class ModelError(ValueError):
    """Said to a person as it is."""


# ------------------------------------------------------------------ the protobuf of an ONNX file, by hand

def _varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _read_varint(f):
    shift = n = 0
    while True:
        c = f.read(1)
        if not c:
            raise ModelError("The model file is cut short.")
        n |= (c[0] & 0x7F) << shift
        shift += 7
        if not c[0] & 0x80:
            return n


def add_output(src, dst, name):
    """Copy the ONNX model `src` to `dst` with the tensor `name` one more output of its graph, as float.  An ONNX file
    is a ModelProto; its graph is field 7, and a graph's outputs are its repeated field 12 (ValueInfoProto: name 1,
    type 2 = TypeProto{tensor_type 1 = {elem_type 1 = FLOAT}}).  Protocol Buffers take a repeated field anywhere in
    its message, so the new output is appended to the graph's bytes and the graph's length written again."""
    raw = name.encode("utf-8")
    vi = b"\x0a" + _varint(len(raw)) + raw + b"\x12\x04\x0a\x02\x08\x01"
    extra = b"\x62" + _varint(len(vi)) + vi
    size = os.path.getsize(src)
    with open(src, "rb") as f:
        while f.tell() < size:
            start = f.tell()
            tag = _read_varint(f)
            field, wire = tag >> 3, tag & 7
            if wire == 0:
                _read_varint(f)
            elif wire == 1:
                f.seek(8, 1)
            elif wire == 5:
                f.seek(4, 1)
            elif wire == 2:
                n = _read_varint(f)
                body = f.tell()
                if field == 7:
                    with open(dst, "wb") as o:
                        f.seek(0)
                        o.write(f.read(start))
                        o.write(_varint(tag) + _varint(n + len(extra)))
                        f.seek(body)
                        left = n
                        while left:
                            chunk = f.read(min(left, 1 << 24))
                            if not chunk:
                                raise ModelError("The model file is cut short.")
                            o.write(chunk)
                            left -= len(chunk)
                        o.write(extra)
                        shutil.copyfileobj(f, o)
                    return
                f.seek(n, 1)
            else:
                raise ModelError("This is not an ONNX file.")
    raise ModelError("The model file holds no graph.")


# ------------------------------------------------------------------ what is here

def model_dir():
    return os.path.join(FOLDER, "sentence", PIN.get("id", "none"))


def tmp_dir():
    return os.path.join(FOLDER, "tmp")


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def installed():
    """The model's mark, and its two files at their sizes: files only, nothing read whole."""
    if not PIN:
        return False
    mark = _read_json(os.path.join(model_dir(), MARK))
    if not mark or mark.get("pin") != pin():
        return False
    for name, size in (("model.onnx", PIN.get("made_size")), ("tokenizer.json", PIN["files"]["tokenizer.json"][1])):
        try:
            if os.path.getsize(os.path.join(model_dir(), name)) != size:
                return False
        except OSError:
            return False
    return True


def _worker_digest():
    try:
        with open(WORKER, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()[:8]
    except OSError:
        return "none"


def pin():
    """The model and the program that runs it: a sentence scored with another pin is scored again."""
    return "%s@%s onnx worker %s" % (PIN.get("name", "none"), str(PIN.get("revision", ""))[:12], _worker_digest())


def runtime_ready():
    try:
        import getstt
        return bool(getstt.runtime_ready())
    except Exception:
        return False


def runtime_plan():
    """Bytes the speech program still needs (0 where it is here), or None where it cannot run on this computer."""
    if runtime_ready():
        return 0
    try:
        import getstt
        if getstt.unavailable_reason():
            return None
        return getstt._runtime_plan()[0] or 0
    except Exception:
        return None


def download_size():
    return sum(v[1] for v in PIN.get("files", {}).values())


def knows(code):
    return str(code or "").split(".")[0].split("-")[0].lower() in set(PIN.get("languages", ()))


def status():
    now = job()                 # before the files: one that ends meanwhile is not said done beside "not here" (getsentmodel)
    here = os.path.isdir(model_dir())
    return {"installed": installed(), "pin": pin() if installed() else None, "name": PIN.get("name"),
            "size": PIN.get("made_size"), "download": download_size(), "runtime_ready": runtime_ready(),
            "runtime_download": runtime_plan(), "job": now, "in_use": in_use(),
            "on_disk": _tree_size(model_dir()) if here else 0, "licence": PIN.get("licence"),
            "credit": PIN.get("credit"), "measured": PIN.get("measured"),
            "page_here": page_here() if installed() else None}


def _tree_size(folder):
    total = 0
    for base, _dirs, files in os.walk(folder):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(base, f))
            except OSError:
                pass
    return total


# ------------------------------------------------------------------ getting it

_JOB = {"state": "idle"}
_JOB_LOCK = threading.Lock()
_cancel = threading.Event()


def job():
    with _JOB_LOCK:
        return dict(_JOB)


def running():
    return job().get("state") == "running"


def _note(**kw):
    with _JOB_LOCK:
        _JOB.update(kw)


def start():
    """Begin the install in the background -> (answer, status code)."""
    if not PIN:
        raise ModelError("This Parseh names no light sentence model.")
    if runtime_plan() is None:
        import getstt
        raise ModelError(getstt.unavailable_reason() or "The program the model runs in cannot be installed here.")
    with _JOB_LOCK:
        if _JOB.get("state") == "running":
            return {"ok": False, "error": "The light sentence model is being installed already.", "code": "busy"}, 409
        _JOB.clear()
        _JOB.update(state="running", now="", error="", done=0, total=0, started=time.time())
    _cancel.clear()
    import tasks
    tid = tasks.start("glossmodel", "Installing the light sentence model", _task, act=None,
                      label="Installing the light sentence model", unit="bytes", fresh_only=True,
                      shown_as="glossmodel-sentence@%.3f" % _JOB["started"])
    _note(task=tid)
    return {"ok": True, "job": job()}, 202


def _arrived():
    """A sentence model arrived after the writing model: the pairs it lets earn do so, in the background."""
    try:
        import glossmodelwriteget
        glossmodelwriteget.poke(force=True)
    except Exception:                   # noqa: BLE001
        pass


def _task(t):
    last = [0.0]

    def say(line, done=None, total=None):
        _note(now=line, **({} if done is None else {"done": done, "total": total}))
        now = time.monotonic()
        if done is None or now - last[0] >= 1.0 or (total and done >= total):
            last[0] = now
            t(line, done=done, total=total)
    t.record["_on_cancel"] = stop
    import download
    try:
        build(say)
        _note(state="done", now="")
        # only on success: a stopped or broken fetch keeps its .part, and the next Install goes on from there
        shutil.rmtree(tmp_dir(), ignore_errors=True)
        _arrived()
    except download.Cancelled:
        _note(state="stopped", now="")
        import tasks
        raise tasks.Cancelled("Stopped")
    except (ModelError, OSError, ValueError, SystemExit) as e:
        _note(state="failed", now="", error=download.said(e)[:400])
        raise RuntimeError(str(e)[:400])
    return {"line": "Done"}


def stop():
    if not running():
        return False
    _cancel.set()
    return True


def build(say=print):
    """The speech program where it is not here, then the model's files, then the link layer named."""
    import download
    import project
    import version
    stop_worker()
    rt = runtime_plan() or 0
    total = rt + download_size()
    need = total + (PIN.get("made_size") or 0)
    parent = FOLDER if os.path.isdir(FOLDER) else ROOT
    if shutil.disk_usage(parent).free < need + DISK_MARGIN:
        raise ModelError("The disk has %s free, and the light sentence model needs about %s."
                         % (download.size_text(shutil.disk_usage(parent).free), download.size_text(need + DISK_MARGIN)))
    if rt:
        import getstt
        say("Fetching the program it runs in", 0, total)
        getstt.get_translating(say=lambda *_a, **_k: None,
                               progress=lambda done, _w, _p: say("Fetching the program it runs in", done, total),
                               cancel=_cancel, base=0, whole=total)
    base = rt
    os.makedirs(tmp_dir(), exist_ok=True)
    got = {}
    for name, (remote, size, sha) in sorted(PIN["files"].items()):
        dest = os.path.join(tmp_dir(), name)

        def progress(done, _whole, _phase, b=base):
            say("Fetching the model (%s): %s of %s" % (PIN["name"], download.size_text(b + done),
                                                       download.size_text(total)), b + done, total)
        if _cancel.is_set():
            raise download.Cancelled()
        download.fetch(URL % {"repo": PIN["repo"], "revision": PIN["revision"], "file": remote}, dest,
                       cancel=_cancel, sha256=sha, size=size, limit=size + 1, progress=progress,
                       headers={"User-Agent": project.agent(version.VERSION)})
        got[name] = dest
        base += size
    say("Naming the layer words are linked by", total, total)
    folder = model_dir()
    part = folder + ".part"
    shutil.rmtree(part, ignore_errors=True)
    os.makedirs(part)
    made = os.path.join(part, "model.onnx")
    add_output(got["published.onnx"], made, PIN["link_output"])
    if os.path.getsize(made) != PIN["made_size"] or _sha(made) != PIN["made_sha256"]:
        shutil.rmtree(part, ignore_errors=True)
        raise ModelError("The model came out different from the one Parseh measured, and was thrown away.")
    shutil.move(got["tokenizer.json"], os.path.join(part, "tokenizer.json"))
    meta = {k: PIN[k] for k in ("pool", "prefix", "passage", "layers", "link_layer", "link_output") if k in PIN}
    meta.update(onnx="model.onnx", pin=pin(), repo=PIN["repo"], revision=PIN["revision"], licence=PIN["licence"])
    with open(os.path.join(part, MARK), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1, sort_keys=True)
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(os.path.dirname(folder), exist_ok=True)
    os.replace(part, folder)
    say("Measuring a page of a book on this computer", total, total)
    try:
        measure_page()
    except Exception:       # a page not measured is said as measured elsewhere; the model is installed all the same
        pass
    say("Done", total, total)


# A page of 250 words of a book asks the model about this many texts: every meaning of its words, with their
# examples (1033 and 921 on two pages of the owner's shelf).  The install times SAMPLE of them on this computer.
PAGE_TEXTS = 1000
SAMPLE = 128
_BANK = ("the of a house river bank money water book read went came after before morning evening city road friend "
         "letter small large old new open close light dark place time year people hand word way work").split()


def measured_file():
    return os.path.join(model_dir(), "measured.json")


def measure_page():
    """Times SAMPLE meaning-sized texts weighed against one sentence, after one call that warms the program, and
    keeps what PAGE_TEXTS would take: the page time the door says, measured on this computer."""
    import random
    rnd = random.Random(87)
    texts = [" ".join(rnd.choice(_BANK) for _ in range(rnd.randint(8, 16))) for _ in range(SAMPLE)]
    with Scorer() as s:
        s.near("He went to the bank in the morning to read a letter.", texts[:8])
        t0 = time.monotonic()
        s.near("She came back to the old house by the river after the evening.", texts)
        took = time.monotonic() - t0
    seconds = round(took * PAGE_TEXTS / SAMPLE, 1)
    with open(measured_file(), "w", encoding="utf-8") as f:
        json.dump({"page_seconds": seconds, "threads": os.cpu_count(), "at": int(time.time())}, f)
    return seconds


def page_here():
    try:
        with open(measured_file(), encoding="utf-8") as f:
            return float(json.load(f)["page_seconds"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def remove():
    if running():
        raise ModelError("The light sentence model is being installed: stop it first.")
    if in_use():
        raise ModelError("The light sentence model is in use now. Remove it once that is done.")
    stop_worker()
    shutil.rmtree(tmp_dir(), ignore_errors=True)     # a stopped Install's .part goes too
    shutil.rmtree(os.path.join(FOLDER, "sentence"), ignore_errors=True)
    if os.path.exists(os.path.join(FOLDER, "sentence")):
        raise ModelError("Some of %s could not be removed: a program may still hold a file in it." % FOLDER)
    return True


# ------------------------------------------------------------------ the program

_USE = {"n": 0}
_USE_LOCK = threading.Lock()


def in_use():
    with _USE_LOCK:
        return _USE["n"] > 0


def threads():
    return max(1, min(8, os.cpu_count() or 1))


class _Worker:
    def __init__(self):
        self.lock = threading.Lock()
        self.process = None

    def alive(self):
        return self.process is not None and self.process.poll() is None

    def _start(self):
        import getstt
        env = dict(os.environ, OMP_NUM_THREADS=str(threads()))
        env.update(getstt.worker_env())
        self.process = subprocess.Popen([sys.executable, "-u", WORKER, model_dir(), str(threads())],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        env=env, start_new_session=os.name != "nt")

    def ask(self, body, seconds, cancel=None):
        import download
        with self.lock:
            if not self.alive():
                try:
                    self._start()
                except Exception as e:
                    raise ModelError("The light sentence model's program could not start: %s" % e)
            answer, done, proc = {}, threading.Event(), self.process

            def read():
                try:
                    line = proc.stdout.readline(MAX_LINE)
                    answer.update(json.loads(line) if line else {"ok": False, "error": "it stopped"})
                except (OSError, ValueError) as e:
                    answer.update(ok=False, error=str(e))
                done.set()
            try:
                proc.stdin.write((json.dumps(body, ensure_ascii=True) + "\n").encode())
                proc.stdin.flush()
            except (OSError, ValueError) as e:
                self._stop()
                raise ModelError("The light sentence model's program stopped: %s" % e)
            threading.Thread(target=read, daemon=True, name="glossmodel-read").start()
            until = time.monotonic() + seconds
            while not done.wait(0.25):
                if download.stopped(cancel):
                    self._stop()
                    raise download.Cancelled()
                if time.monotonic() > until:
                    self._stop()
                    raise ModelError("The light sentence model gave no answer in %d seconds." % seconds)
        if not answer.get("ok"):
            raise ModelError(answer.get("error") or "no answer")
        return answer

    def _stop(self):
        p, self.process = self.process, None
        if p is not None:
            try:
                p.stdin.close()
                p.terminate()
                p.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    p.kill()
                except OSError:
                    pass

    def stop(self):
        with self.lock:
            self._stop()


WORKER_PROGRAM = _Worker()


def stop_worker():
    WORKER_PROGRAM.stop()


class Scorer:
    """The light model loaded once in its program: .pin, .kind, .score, .links, .near, .close -- LaBSE's Scorer's
    calls (lib/sentmodel.py) and one more."""

    kind = "light"

    def __init__(self, say=None, cancel=None):
        if not installed():
            raise ModelError("The light sentence model is not installed: Settings \u2192 Sentence model.")
        if not runtime_ready():
            raise ModelError("The program the light sentence model runs in is not installed.")
        self._cancel = cancel
        self.pin = pin()
        self.name = PIN.get("name")
        with _USE_LOCK:
            _USE["n"] += 1
        self._open = True
        try:
            if say:
                say("Loading the light sentence model")
            got = WORKER_PROGRAM.ask({"op": "load"}, LOAD_SECONDS, cancel)
            self.layers, self.link_layer = got.get("layers"), got.get("link_layer")
        except BaseException:
            self.close()
            raise

    def _ask(self, body, n):
        if not self._open:
            raise ModelError("The light sentence model was closed.")
        return WORKER_PROGRAM.ask(body, CALL_SECONDS + ITEM_SECONDS * n, self._cancel)

    def score(self, pairs):
        pairs = [[str(a), str(b)] for a, b in pairs]
        if not pairs:
            return []
        got = self._ask({"op": "score", "pairs": pairs}, len(pairs))["scores"]
        return [float(x) for x in got]

    def links(self, items, layer=None):
        items = [{"a": str(it["a"]), "b": str(it["b"]),
                  "a_spans": [[[int(s), int(e)] for s, e in g] for g in it["a_spans"]],
                  "b_spans": [[[int(s), int(e)] for s, e in g] for g in it["b_spans"]]} for it in items]
        if not items:
            return []
        got = self._ask({"op": "links", "items": items, "layer": None}, len(items))["links"]
        return [[[int(i), int(j), float(s)] for i, j, s in one] for one in got]

    def near(self, text, others):
        others = [str(o) for o in others]
        if not others:
            return []
        return [float(x) for x in self._ask({"op": "near", "text": str(text), "others": others}, len(others))["scores"]]

    def close(self):
        if self._open:
            self._open = False
            with _USE_LOCK:
                _USE["n"] = max(0, _USE["n"] - 1)
                last = _USE["n"] == 0
            if last:
                stop_worker()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False
