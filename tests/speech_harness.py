# SPDX-License-Identifier: GPL-3.0-or-later
"""The programs lib/getstt.py starts or is asked about, run once a run and what they said kept in seeded.json (fn/speech-program.py reads it; a function test may start no program): the look at the
graphics card (lib/sttprobe.py), the server's modules loaded where the speech program cannot be, the children ended with the server, git asked what it ignores, and the installed program's own languages."""
import json
import os
import signal
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("faster_whisper", "ctranslate2", "av", "onnxruntime")
WITHOUT = """
import json, sys
for n in %r:
    sys.modules[n] = None
sys.path[:0] = %r
import serve, getstt, speechpage, lookuppage, notices, settingspage
print(json.dumps({"kinds": list(serve.READING_KINDS), "state": getstt.runtime()["state"], "summary": sorted(getstt.summary()), "page": speechpage.page({}, "self", "x"),
                  "doors": [d[0] for d in settingspage.DOORS if "speech" in d[0]], "loaded": [n for n in %r if sys.modules.get(n) is not None]}))
""" % (NAMES, [str(ROOT / p) for p in ("markdown/exlex", "markdown/app", "lib", "youtube/lib", ".")], NAMES)
IGNORED = ("stt/models/large-v3/model.bin", "stt/models/large-v3-turbo.part/model.bin.part", "stt/runtime/1-cp312/numpy/x.so", "stt/runtime.part-123/x", "stt/tmp/job.pcm", "stt/tmp/", "stt/x",
           "lib/getstt.py", "lib/sttprobe.py", "lib/stt-requirements.txt", "lib/speechpage.py")
CHILD = "import signal, time\n%sprint('up', flush=True)\ntime.sleep(300)\n"


def last(argv, **kw):
    r = subprocess.run(argv, capture_output=True, text=True, timeout=170, **kw)
    return {"code": r.returncode, "said": json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else r.stderr[-1500:]}


def build(tree):
    import getstt
    import installed
    env = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1")
    probe = [sys.executable, "-B", str(ROOT / "lib/sttprobe.py")]

    def ended(ignores):
        p = subprocess.Popen([sys.executable, "-c", CHILD % ("signal.signal(signal.SIGTERM, signal.SIG_IGN)\n" if ignores else "")], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, **getstt.popen_kwargs())
        getstt.track(p)
        try:
            p.stdout.readline()
            getstt.stop_all(**({"wait": .3} if ignores else {}))
            return p.wait(timeout=20)
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            getstt.untrack(p)
            p.stdout.close()

    def ignored():
        repo = tree / "repo"
        subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
        for name in filter(None, subprocess.run(["git", "ls-files", "-z", ".gitignore", "*/.gitignore"], cwd=str(ROOT), check=True, capture_output=True, text=True).stdout.split("\0")):
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            (repo / name).write_bytes((ROOT / name).read_bytes())
        r = subprocess.run(["git", "check-ignore", "--no-index", *IGNORED], cwd=str(repo), capture_output=True, text=True)
        return r.stdout.splitlines()

    def languages():
        folder = Path(installed.folder("stt")) / "runtime" / ("%d-%s" % (getstt.PIN["generation"], getstt.PYTAG))
        if not (folder / "faster_whisper").is_dir():
            return None                             # (this computer has no speech program)
        return last([sys.executable, "-B", "-c", "import json, faster_whisper.tokenizer as t; print(json.dumps(sorted(t._LANGUAGE_CODES)))"], env=dict(env, PYTHONPATH=str(folder)))

    with ThreadPoolExecutor(6) as many:
        jobs = {"probe": many.submit(last, probe, env=env), "probe, no scan": many.submit(last, [*probe, "--no-scan"], env=env), "looked": many.submit(getstt._run_probe),
                "without": many.submit(last, [sys.executable, "-c", WITHOUT], cwd=str(tree), env=env), "ignored": many.submit(ignored), "languages": many.submit(languages)}
        out = {k: j.result() for k, j in jobs.items()}
    out["ended"], out["killed"] = ended(False), ended(True)
    out["signals"] = [-signal.SIGTERM, -signal.SIGKILL]
    (tree / "seeded.json").write_text(json.dumps(out), encoding="utf-8")
