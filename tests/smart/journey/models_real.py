# SPDX-License-Identifier: GPL-3.0-or-later
"""THE STAND-INS OF THE MODELS HELD TO THE MODELS (journey/models.mjs starts it; a0.8.8).  Internal: under tests/.

    python3 tests/smart/journey/models_real.py <kept> <tree>

Each real program, where <kept> has it (stt/, analysis/, glossmodel/: the folders of an install), is asked one small thing by
Parseh's own road, and the stand-in (tests/smart/models.py) the same thing.  What went over the line is compared by its shape:
every key the stand-in says is one the real program says, holding the same kind of thing.  So a program that comes to speak otherwise
is a red here, and not a page test that is green for ever.  <kept> is read only: each of its folders is reached through a link in
<tree>.  Said on the last line, as JSON: [{name, ok, seen}, ...]; what is not installed is said and not tried."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
SAID = []                               # [(program, what it said), ...]
REAL = subprocess.Popen


class Heard:
    """What a program writes, read by Parseh and written down here."""
    def __init__(self, name, out):
        self.name, self.out = name, out

    def readline(self, *a):
        line = self.out.readline(*a)
        try:
            SAID.append((self.name, json.loads(line)))
        except ValueError:
            pass
        return line

    def __iter__(self):
        return iter(self.readline, "" if hasattr(self.out, "encoding") else b"")

    def __getattr__(self, k):
        return getattr(self.out, k)


def listen(under):
    def popen(args, *a, **k):
        p = under(args, *a, **k)
        name = next((os.path.basename(str(w)) for w in args if str(w).endswith(".py")), str(args[0]))
        if p.stdout is not None:
            p.stdout = Heard(name, p.stdout)
        return p
    return popen


def shape(x):
    if isinstance(x, dict):
        return {k: shape(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [shape(x[0])] if x else []
    return "number" if isinstance(x, (int, float)) and not isinstance(x, bool) else "nothing" if x is None else type(x).__name__


def differs(real, ours, at=""):
    """Where the stand-in says what the real program would not."""
    if "nothing" in (real, ours) or real == ours or [] in (real, ours):
        return []
    if isinstance(real, dict) and isinstance(ours, dict):
        return [x for k in ours for x in (differs(real[k], ours[k], at + "." + k) if k in real else [at + "." + k + ": the real one does not say it"] if real else [])]
    if isinstance(real, list) and isinstance(ours, list):
        return differs(real[0], ours[0], at + "[]")
    return ["%s: %s, and the real one says %s" % (at, ours, real)]


def both(name, link, ask, stand):
    """ask() by the real program and by stand(models): the lines of the two, by kind."""
    lines = []
    for real in (True, False):
        SAID.clear()
        t0 = time.time()
        if real:
            link()
            subprocess.Popen = listen(REAL)
            ask()
            print("%s: the real one took %.1f s" % (name, time.time() - t0), flush=True)
        else:
            import models
            m = models.Models(TREE / "ours")
            stand(m)
            subprocess.Popen = listen(models.Program)
            ask()
            subprocess.Popen = models.Program
        lines.append({"%s %s" % (n, q.get("t", "")): shape(q) for n, q in SAID if isinstance(q, dict)})
    real, ours = lines
    yield {"name": name + ": the real one was asked and answered", "ok": bool(real), "seen": None if real else "it said nothing"}
    wrong = [k + x for k in ours for x in (differs(real[k], ours[k]) if k in real else [": the real one has no such line"])]
    yield {"name": name + ": the stand-in says nothing the real one would not", "ok": bool(ours) and not wrong, "seen": wrong or (None if ours else "the stand-in said nothing")}


def main(kept, tree):
    global TREE
    TREE = Path(tree)
    os.chdir(HERE.parents[1])
    import door
    door.paths()
    import tree as folders
    import getanalysis
    import getstt
    import glossmodel
    import sttjobs
    import ytpages                        # noqa: F401 -- (before subprocess.Popen is another: what it imports names it as a class)
    kept, checks = Path(kept), []

    def link(*names):
        def go():
            folders.models(TREE / "real")
            for n in names:
                (TREE / "real" / n).mkdir(parents=True, exist_ok=True)
                for x in (kept / n).iterdir():
                    (TREE / "real" / n / x.name).symlink_to(x.resolve())
        return go

    def udpipe():
        next(b for b in getanalysis.backends() if b.name == "udpipe").analyze("it", "I gatti dormono.")
        getanalysis.stop_worker()

    def film():
        path = str(HERE.parent / "fixtures/studio/audio/audio/greeting.mp3")
        job = sttjobs.start({"kind": "film", "path": path}, "it", "large-v3", "cpu", exact=False)["job"]
        while sttjobs.status(job)["state"] not in ("done", "failed", "cancelled"):
            time.sleep(0.2)
        # (no recording of speech is in the checkout: a chime is heard, so what a heard line looks like is not compared)
        if sttjobs.status(job)["state"] != "done" and "No speech" not in sttjobs.status(job)["say"]:
            raise RuntimeError(json.dumps(sttjobs.status(job))[:600])

    def writer():
        import glossmodelwrite
        w = glossmodelwrite.Writer(glossmodel.writing_record()["path"])       # (whatever it has earned here)
        w.pick("it", "en", "I gatti", [2, 7], [{"equivalent": "the dogs"}, {"equivalent": "the cats"}])
        w.close()

    for name, need, names, ask, stand in (
            ("the analyzers", "analysis/runtime", ("analysis",), udpipe, lambda m: m.analyzer({"gatti": ("gatto", "NOUN", {"Number": "Plur"}), "dormono": ("dormire", "VERB")})),
            ("speech to text", "stt/models/large-v3", ("stt",), film, lambda m: m.speech([(0.0, 1.0, " ciao")])),
            ("the writing model", "glossmodel/writing.json", ("glossmodel", "llm-scoring"), writer, lambda m: m.glossing())):
        if not (kept / need).exists():
            print("%s: not installed in %s: not tried" % (name, kept))
            continue
        try:
            checks += both(name, link(*names), ask, stand)
        except Exception:                 # noqa: BLE001 -- said, and the next one tried
            import traceback
            checks.append({"name": name + ": asked", "ok": False, "seen": traceback.format_exc()[-700:]})
        finally:
            subprocess.Popen = REAL
            sys.modules.get("models") and sys.modules["models"].Program.here.clear()
    print(json.dumps(checks), flush=True)
    os._exit(0)                           # what waits for a next question is not waited for


if __name__ == "__main__":
    main(*sys.argv[1:3])
