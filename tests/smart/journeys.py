# SPDX-License-Identifier: GPL-3.0-or-later
"""The journeys (journey.mjs), run one after another.  Internal: under tests/."""
import json
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent


def everything(words, clock, started):
    import tempfile
    t0 = clock()
    with tempfile.TemporaryDirectory(prefix="j-") as folder:
        out = os.path.join(folder, "said.json")
        p = subprocess.Popen(["deno", "run", "--allow-all", "--quiet", str(HERE / "journeys.mjs"), out, *words], cwd=HERE.parents[1], start_new_session=True)
        with started(p):
            p.wait()
        if p.returncode or not os.path.exists(out):
            raise SystemExit("the journeys stopped (%s)" % p.returncode)
        return {"said": json.loads(Path(out).read_text(encoding="utf-8")), "seconds": {"journeys": round(clock() - t0, 2), "all": round(clock() - t0, 2)}}
