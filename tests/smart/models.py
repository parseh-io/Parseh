# SPDX-License-Identifier: GPL-3.0-or-later
"""THE MODELS, STOOD IN FOR (kinds A and B; a0.8.8).  Internal: under tests/, which no release carries.

A model of Parseh's is a file and a program: lib/ starts one of its own workers with subprocess.Popen and talks to it in
lines of JSON.  Here the program is a function of the test's, at the other end of the very same lines; everything on Parseh's side
of them runs as it is: what is installed, what is asked, how the answer is read, a program that stops.

    s.models.speech([(0.0, 2.0, "uno due tre")])                    Whisper hears these; or a function(spec) -> segments
    s.models.analyzer({"gatti": ("gatto", "NOUN")})                 the analyzers know these words; or a function(word, code)
    s.models.translator(lambda a, b, text: "in English: " + text)   a translator that runs here; pairs=[("it", "en")]
    s.models.glossing(score=lambda prefix, option: ..., write=lambda prompt: "...")       the writing model
                                                                    codes=["it"], gloss="en", jobs=[...] it has earned
    s.models.program("xworker.py", lambda q: {...})                 any other: an answer to each line
    s.models.runs("ffmpeg", says=[...], takes=1, code=0)             a program that only speaks and ends; ends=False: never by itself
    s.models.asked                                                  [(program, what it was asked), ...]
    s.models.stops("analyzerworker.py")                             it ends at its next question, with no word

(In a function test `t.models`.)  A function that sleeps takes that long on the test's clock; one that raises is a program
that fell over.  `installed=False` where only the program is wanted and not its files.

HOW IT IS INSTALLED: the folders the real install leaves, at the pinned names, versions and sizes, the files empty but as
long as they should be (sparse, so they take no room).  So a pin that changes changes them too.

WHAT IT CANNOT SHOW is that the real model still speaks so: each has a journey that holds it to the real one, where that is
installed (tests/smart/journey/models.mjs, with PARSEH_KEPT_MODELS=<a folder with stt/, analysis/, glossmodel/, llm-scoring/>).
"""
import io
import json
import os
import re
import subprocess
import sys
import threading
import types

WAS = [None]                            # subprocess.Popen, before the first of these


class Gone(Exception):
    """The program ends, with this code."""


class Program:
    """subprocess.Popen, where the program is a generator: it reads p.stdin, a line at a time, and yields what it says."""
    here = []                               # [(part of its command, generator function), ...], the newest first

    def __init__(self, args, stdin=None, stdout=None, stderr=None, env=None, cwd=None, text=None, encoding=None,
                 universal_newlines=None, **_k):
        self.args = args
        words = [str(a) for a in ([args] if isinstance(args, str) else args)]
        made = next((f for part, f in self.here if any(part in w for w in words)), None)
        if made is None:
            raise AssertionError("a program was started that the test gives nothing for: %s" % " ".join(words))
        self.words, self.env, self.cwd, self.pid, self.returncode = words, env or os.environ, cwd, 400000 + len(words), None
        self.text = bool(text or encoding or universal_newlines)
        self.stdin = _In(self) if stdin == subprocess.PIPE else None
        self.lines = _In(self) if self.stdin is None else self.stdin
        if self.stdin is None:
            self.lines.close()
        self.said = made(self)
        PROGRAMS.append(self)
        self.stdout = _Out(self) if stdout == subprocess.PIPE else None
        self.stderr = (io.StringIO() if self.text else io.BytesIO()) if stderr == subprocess.PIPE else None
        self.to = stdout if hasattr(stdout, "write") else None
        if self.stdout is None:
            self.th = threading.Thread(target=self._alone, name="a program", daemon=True)
            self.th.start()

    def _alone(self):
        for b in iter(self.step, b""):
            if self.to is not None:
                self.to.write(b if "b" in getattr(self.to, "mode", "b") else b.decode("utf-8"))
        if self.to is not None:
            self.to.flush()

    def step(self):
        """What it says next, as bytes; b"" at its end."""
        if self.returncode is not None:
            return b""
        try:
            x = next(self.said)
            return x if isinstance(x, bytes) else ((x if isinstance(x, str) else json.dumps(x)) + "\n").encode("utf-8")
        except StopIteration:
            self.end(0)
        except Gone as e:
            self.end(e.args[0])
        except Exception:                   # noqa: BLE001 -- it fell over, as a program does: a code and no word
            import traceback
            FELL.append(traceback.format_exc())
            self.end(1)
        return b""

    def end(self, code):
        if self.returncode is None:
            self.returncode, self.stopped = code, code < 0
            self.lines.close()

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        if self.stdout is None:
            self.th.join(timeout)
        elif self.returncode is None:
            self.lines.close()
            while self.step():
                pass
        if self.returncode is None:
            raise subprocess.TimeoutExpired(self.args, timeout)
        return self.returncode

    def communicate(self, input=None, timeout=None):     # noqa: A002
        if self.stdin is not None:
            if input:
                self.stdin.write(input)
            self.stdin.close()
        out = self.stdout.read() if self.stdout is not None else None
        self.wait(timeout)
        return out, self.stderr.getvalue() if self.stderr is not None else None

    def kill(self):
        self.end(-9)

    def terminate(self):
        self.end(-15)

    def send_signal(self, n):
        self.end(-int(n))

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        self.wait()


FELL, PROGRAMS = [], []


class _In:
    """The pipe to the program: who reads it waits for a line, in a wait the test's clock knows."""
    def __init__(self, p):
        self.p, self.kept, self.closed, self.word = p, b"", False, threading.Condition()

    def write(self, b):
        if self.closed:
            raise BrokenPipeError(32, "Broken pipe")
        with self.word:
            self.kept += b.encode("utf-8") if isinstance(b, str) else bytes(b)
            self.word.notify_all()
        return len(b)

    def flush(self):
        if self.closed and self.p.returncode is not None:
            raise BrokenPipeError(32, "Broken pipe")

    def close(self):
        with self.word:
            self.closed = True
            self.word.notify_all()

    def fileno(self):
        raise io.UnsupportedOperation("fileno")

    def readline(self):
        with self.word:
            while b"\n" not in self.kept and not self.closed:
                self.word.wait()
            line, nl, self.kept = self.kept.partition(b"\n")
            return line + nl

    def __iter__(self):
        return iter(self.readline, b"")


class _Out:
    """What the program says: the program goes on as it is read."""
    closed = False

    def __init__(self, p):
        self.p, self.kept = p, b""

    def _give(self, b):
        return b.decode("utf-8") if self.p.text else b

    def readline(self, most=-1):
        while b"\n" not in self.kept:
            b = self.p.step()
            if not b:
                break
            self.kept += b
        at = self.kept.find(b"\n") + 1 or len(self.kept)
        at = min(at, most) if most and most > 0 else at
        line, self.kept = self.kept[:at], self.kept[at:]
        return self._give(line)

    def read(self, n=-1):
        while n is None or n < 0 or len(self.kept) < n:
            b = self.p.step()
            if not b:
                break
            self.kept += b
        at = len(self.kept) if n is None or n < 0 else n
        out, self.kept = self.kept[:at], self.kept[at:]
        return self._give(out)

    def __iter__(self):
        return iter(self.readline, "" if self.p.text else b"")

    def close(self):
        self.closed = True

    def fileno(self):
        raise io.UnsupportedOperation("fileno")


def long(path, size):
    """A file of that size with nothing in it."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.truncate(size)


class Models:
    def __init__(self, tree):
        self.tree, self.asked, self.ending = str(tree), [], set()
        import glossmodelwriteget
        import tree as folders
        import translators
        folders.models(self.tree)
        translators.MT_DIR = os.path.join(self.tree, "root", "mt")
        glossmodelwriteget.AUTO_EARN = False           # it would look for more to earn, on a thread of its own
        for d in ("stt", "analysis", "root/mt", "glossmodel"):
            os.makedirs(os.path.join(self.tree, d), exist_ok=True)

    def _program(self, name, made):
        Program.here.insert(0, (name, made))
        if subprocess.Popen is not Program:
            WAS[0], subprocess.Popen = subprocess.Popen, Program

    def program(self, name, answer):
        """A worker that answers each line; `answer` is given what the line says."""
        def made(p):
            for line in p.lines:
                q = json.loads(line)
                self.asked.append((name, q))
                if name in self.ending:
                    self.ending.discard(name)
                    raise Gone(-11)
                yield answer(q)
        self._program(name, made)

    def runs(self, name, says=(), takes=0, code=0, ends=True, makes=None):
        """Any program Parseh starts (ffmpeg, latexmk, pip): what it says, a line each `takes` seconds of the test's clock, and
        how it ends.  ends=False: never, until Parseh stops it.  `says` or `makes` may be a function(command): the lines, or the
        files it leaves.  -> what was started, in order: .words, .env, .cwd, .returncode (None: it still runs), .stopped."""
        started = []

        def made(p):
            import time
            p.stopped = False
            started.append(p)
            self.asked.append((name, p.words))
            for x in says(p.words) if callable(says) else says:
                time.sleep(takes)
                yield x
            if not ends:
                with p.lines.word:
                    while p.returncode is None:
                        p.lines.word.wait()
                return
            if makes:
                makes(p.words)
            if code:
                raise Gone(code)
        self._program(name, made)
        return started

    def stops(self, name):
        self.ending.add(name)

    # ------------------------------------------------------------ speech to text
    def speech(self, hears, language=None, installed=True, model=None):
        """`hears`: [(start, end, text), ...], or a function(spec) -> that.  Each segment takes the clock a second."""
        import getstt
        import time
        if installed:
            where = os.path.join(getstt._runtimes_dir(), "%d-%s" % (getstt.PIN["generation"], getstt.PYTAG))
            for name, version in getstt.REQUIRED:
                os.makedirs(os.path.join(where, "%s-%s.dist-info" % (name, version or "1.0")), exist_ok=True)
            for key in [model] if model else list(getstt.speechmodels.STANDARD_MODELS):
                pin = getstt.MODEL_PINS[key]
                for name, (_sha, size) in pin["files"].items():
                    long(os.path.join(getstt.model_dir(key), name), size)
                with open(os.path.join(getstt.model_dir(key), "meta.json"), "w", encoding="utf-8") as f:
                    json.dump({"revision": pin["revision"], "built": "2026-01-01", "pin": getstt.PIN["generation"]}, f)

        def probe(_p):
            yield {"ct2": getstt.PIN["ctranslate2"], "cuda_devices": 0, "cuda_types": [], "cpu_types": ["int8"], "cublas": None, "smi": None, "seconds": 0.1}

        def worker(p):
            with open(p.words[-1], encoding="utf-8") as f:
                spec = json.load(f)
            self.asked.append(("sttworker.py", spec))
            if "sttworker.py" in self.ending:
                self.ending.discard("sttworker.py")
                raise Gone(-11)
            heard = [tuple(x) for x in (hears(spec) if callable(hears) else hears)]
            total = max([z for _a, z, _t in heard] or [1.0])
            yield {"t": "device", "device": spec["device"], "fell_back": False}
            yield {"t": "loading"}
            for _a, z, _t in heard:
                time.sleep(1)
                yield {"t": "progress", "done": z, "total": total}
            yield {"t": "done", "segments": [{"start": a, "end": z, "text": t} for a, z, t in heard], "duration": total, "language": language or spec.get("lang")}
        self._program("sttprobe.py", probe)
        self._program("sttworker.py", worker)

    # ------------------------------------------------------------ the linguistic analyzers
    def analyzer(self, knows, installed=True):
        """`knows`: {word: (lemma, UPOS[, {feature: value}])}, or a function(word, code) -> that or None (not known)."""
        import analysispins as pins
        import analyzer
        import getanalysis
        if installed:
            site = os.path.join(getanalysis.runtime_dir(), "lib", "python3", "site-packages")
            for names in pins.PACKAGES.values():
                for n in names:
                    os.makedirs(os.path.join(site, n), exist_ok=True)
            long(getanalysis.python(), 1)
            for code, pin in pins.UDPIPE_MODELS.items():
                long(getanalysis.model_path(code), pin["bytes"])

        def answer(q):
            if q.get("op") == "vowel":
                return {"ok": True, "text": q["text"], "loaded": {}}
            if q.get("op") != "analyze":
                return {"ok": True, "status": {}}
            tokens, name, text = [], q["backend"], q["text"]
            for n, m in enumerate(re.finditer(r"\w+(?:[\u200c'’]\w+)*|[^\w\s]", text), 1):
                w = m.group()
                got = (knows(w, q["code"]) if callable(knows) else knows.get(w)) or None
                lemma, upos, feats = (tuple(got) + ({},))[:3] if got else (None, None, {})
                word = analyzer.Word(id="1.%d" % n, token=w, source=name, lemma=lemma, upos=upos, feats=feats, start=m.start(), end=m.end(), surface=w)
                tokens.append(analyzer.Token(id="1.%d" % n, start=m.start(), end=m.end(), surface=w, sentence="1", words=(word,), analyzed=bool(got)))
            r = analyzer.Result(language=q["code"], text=text, outcome=analyzer.OK, context=q.get("context") or "", backend=name,
                                resources=(analyzer.Resource(name, "a test's"),), sentences=(("1", 0, len(text)),), tokens=tuple(tokens))
            return {"ok": True, "result": analyzer.to_plain(r), "loaded": {name: [q["code"]]}}
        self.program("analyzerworker.py", answer)

    # ------------------------------------------------------------ a translator
    def translator(self, says, pairs=(("it", "en"),), name="A test's translator", pid="a-test"):
        """`says`: a function(from, to, text) -> text, or {text: text}."""
        import translators
        pairs, asked = [tuple(p) for p in pairs], self.asked
        m = types.ModuleType("smart_translator_" + pid.replace("-", "_"))
        one = lambda a, b, t: says(a, b, t) if callable(says) else says.get(t, "")

        def translate(a, b, texts):
            asked.append((pid, {"from": a, "to": b, "texts": list(texts)}))
            if pid in self.ending:
                self.ending.discard(pid)
                raise RuntimeError("the translator stopped")
            return [one(a, b, t) for t in texts]
        m.PROVIDER = {"id": pid, "name": name, "runs": "server", "credit": name, "licence": "none", "source": name, "what": "a stand-in of a test's", "url": "https://example.org/", "whose": "a test"}
        m.available = m.can = lambda a, b: (a, b) in pairs
        m.installed = lambda: [{"from": a, "to": b, "size": 1} for a, b in pairs]
        m.translate, m.size = translate, lambda a, b: 1
        m.about = lambda a, b: {}
        m.plan = lambda a, b, probe=True: {"download": 0, "kept": 0, "have": 0}
        m.build = lambda a, b, say=print, progress=None, cancel=None: None
        m.remove = lambda a, b: None
        sys.modules[m.__name__] = m
        translators.ORDER = tuple(translators.ORDER) + (m.__name__,)
        return m

    # ------------------------------------------------------------ the writing model of the glosses
    def glossing(self, score=None, write=None, codes=("it",), gloss="en", jobs=("pick", "order", "smooth", "write", "write_alone", "divide")):
        """score(prefix, option) -> how likely it is (a number below 0); write(prompt) -> what it writes."""
        import glossmodel
        import llamaruntime
        import lmgguf
        path = os.path.join(glossmodel.FOLDER, "writing", "a-test.gguf")
        long(path, 1 << 20)
        path = os.path.realpath(path)
        inspect, interpreter = lmgguf.inspect, llamaruntime.interpreter
        lmgguf.inspect = lambda p, *a, **k: {"path": path, "identity": lmgguf.identity(path), "architecture": "a-test", "name": "a test's", "chat_template": None} \
            if os.path.realpath(p) == path else inspect(p, *a, **k)
        llamaruntime.interpreter = lambda: "a test's python"
        ok = {"ok": True, "why": "a test's"}
        rec = {"name": "a test's model", "size": "a-test", "path": path, "seconds": {"write": 1.0},
               "earned": {c: {j: ok for j in ("pick", "order") if j in jobs} for c in codes},
               "earned_smooth": {gloss: {"ok": "smooth" in jobs, "sources": {c: ok for c in codes if "smooth" in jobs}}},
               "earned_write": {gloss: {"sources": {c: {j: ok for j in ("write", "write_alone") if j in jobs} for c in codes}}},
               "earned_divide": {gloss: {"sources": {c: ok for c in codes if "divide" in jobs}}}}
        glossmodel.write_record(rec)

        def answer(q):
            if q["op"] == "load":
                return {"ok": True, "layers": 1, "context": 4096}
            if q["op"] == "score":
                return {"ok": True, "scores": [[float(score(q["prefix"], o)) if score else -float(len(o)), max(1, len(o.split()))] for o in q["options"]]}
            if q["op"] == "write":
                text = write(q["prompt"]) if write else ""
                return {"ok": True, "text": text, "tokens": len(text.split())}
            return {"ok": True}
        self.program("glossmodelwriteworker.py", answer)
        return rec


def end():
    """The test is over: no program of its is left."""
    if WAS[0] is None:
        return
    for module, stop in (("getanalysis", "stop_worker"), ("glossmodel", "close_writer")):
        if module in sys.modules:
            getattr(sys.modules[module], stop)()
    import clock
    clock.move(16)                          # who looks every 15 seconds whether it may end, ends
    subprocess.Popen, WAS[0] = WAS[0], None
    Program.here.clear()
    FELL.clear()
