# SPDX-License-Identifier: GPL-3.0-or-later
"""The journeys (journey.mjs), run one after another.  Internal: under tests/."""
import json
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent


def everything(words, clock, started, wrote=lambda *_said: None):
    import tempfile
    t0 = clock()
    with tempfile.TemporaryDirectory(prefix="j-") as folder:
        out = os.path.join(folder, "said.json")
        p = subprocess.Popen(["deno", "run", "--allow-all", "--quiet", str(HERE / "journeys.mjs"), out, *words], cwd=HERE.parents[1], start_new_session=True)
        with started(p):
            p.wait()
        if not p.returncode and os.path.exists(out):
            said = json.loads(Path(out).read_text(encoding="utf-8"))
        else:                                         # it stopped: those that had ended are there, a line for each
            said = [json.loads(x) for x in Path(out + ".l").read_text(encoding="utf-8").splitlines()] if os.path.exists(out + ".l") else []
            said.append({"file": "journeys.mjs", "test": "the journeys", "kind": "C", "ms": 0, "checks": [
                {"name": "the journeys went to their end", "ok": False, "seen": "they stopped (%s) after %d; what they said is above" % (p.returncode, len(said))}]})
            wrote(said[-1])
        return {"said": said, "seconds": {"journeys": round(clock() - t0, 2), "all": round(clock() - t0, 2)}}
