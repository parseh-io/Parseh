# SPDX-License-Identifier: GPL-3.0-or-later
"""SETTINGS -> MODELS, THE LIGHT SENTENCE MODEL AND THE WRITING MODEL ARRIVING (lib/glossmodelsent.py, lib/glossmodelwriteget.py):
settings/models' own tree and made-up downloads, with two files of six megabytes more that come a piece at a time.  What a model
answers is made up too -- the light one takes half a second a call, the writing one earns a mixed set of verdicts; a real
writing model is asked in tests/test_glossmodel.py, where one is installed."""
import hashlib
import json
import os
import shutil
import time

import scene as scenes
from scene import scene

BIG = bytes(range(256)) * (24 << 10)
NOT = {"ok": False, "why": "7 of 30 right"}
YES = {"ok": True, "why": "29 of 30 right", "n": 30, "against": "en"}


def models(s, let=False):
    scenes.SCENES["settings/models" + (", let in" if let else "")].fn(s)
    import getstt
    import glossmodelsent as light
    import glossmodelwrite
    import glossmodelwriteget as writing
    import lmgguf
    import llamaruntime
    m, sha = s.made_up, hashlib.sha256(BIG).hexdigest()
    m.files.update({"/light/m/model.safetensors": BIG, "/light/tokenizer": b"{}", "/small/m/model.safetensors": BIG})
    getstt.runtime_ready = lambda *_a, **_k: True               # the program the light model runs in: Speech to text's own
    light.URL = m.url + "/light/%(file)s"
    light.PIN = dict(light.PIN, files={"published.onnx": ("m/model.safetensors", len(BIG), sha), "tokenizer.json": ("tokenizer", 2, hashlib.sha256(b"{}").hexdigest())},
                     made_size=len(BIG), made_sha256=sha)
    light.add_output = lambda src, dst, _name: shutil.copyfile(src, dst)
    light.DISK_MARGIN = writing.DISK_MARGIN = 0
    writing.AUTO_EARN = False

    class Scorer:
        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def near(self, _sentence, texts):
            time.sleep(0.5)
            return [0.5] * len(texts)
    light.Scorer = Scorer
    writing.URL = m.url + "/%(place)s/m/model.safetensors"
    glossmodelwrite.SIZES["small"] = dict(glossmodelwrite.SIZES["small"], size=len(BIG), sha256=sha, place="small")

    def program(say, cancel=None, **_k):
        say("Fetching the program", 0, 2)
        time.sleep(2)
        os.makedirs(llamaruntime.folder(), exist_ok=True)
        (s.tree / "program").touch()
        say("Fetching the program", 2, 2)
    llamaruntime.build = program
    llamaruntime.here = lambda: (s.tree / "program").exists()
    llamaruntime.interpreter = lambda: "python" if llamaruntime.here() else None
    lmgguf.inspect = lambda _path, **_k: {}

    def earn(_path, rec, say, *_a, **_k):
        for k in range(3):
            say("Asking the writing model what Parseh knows: %d of 3" % (k + 1), k, 3)
            time.sleep(1)
        rec["earned"] = {"fa": {"pick": YES, "order": YES}, "tr": {"pick": dict(NOT, against="en"), "order": NOT}}
        rec["earned_smooth"] = {"en": {"ok": True, "sources": {"fa": YES, "tr": NOT}}}
        rec["earned_write"] = {"en": {"sources": {"fa": {"write": YES, "write_alone": NOT, "ask": "write"}, "tr": {"write": NOT, "write_alone": NOT, "ask": "write"}}}}
        rec["seconds"] = {"pick": 0.1, "smooth": 1.2, "write": 2.3}
        return rec
    writing.earn = earn
    (s.tree / "mine.gguf").write_bytes(b"GGUF of one's own")
    s.note("mine", str(s.tree / "mine.gguf"))
    s.note("missing", str(s.tree / "nobody.gguf"))


@scene("glosses-models")
def computer(s):
    models(s)


@scene("glosses-models/let in")
def let_in(s):
    models(s, True)


@computer.later("Parseh is started again")
def again(_s):
    import glossmodelsent
    import glossmodelwriteget
    for job in (glossmodelsent._JOB, glossmodelwriteget._JOB):
        job.clear()
        job["state"] = "idle"


@computer.later("what was asked")
def asked(s):
    return scenes.SCENES["settings/models"].steps["what was asked"](s)


@computer.later("on the disk")
def disk(s):
    import glossmodelwriteget
    w = glossmodelwriteget._path_of("small")
    rec = s.tree / "glossmodel/writing.json"
    return {"light": sorted(p.name for p in (s.tree / "glossmodel/sentence").rglob("*") if p.is_file()), "writing": os.path.exists(w), "program": (s.tree / "program").exists(),
            "record": json.loads(rec.read_text(encoding="utf-8"))["name"] if rec.exists() else None, "mine": (s.tree / "mine.gguf").exists()}
