# SPDX-License-Identifier: GPL-3.0-or-later
"""A JOURNEY'S SERVER (kind C; a0.8.8): serve.py whole, on a port, over a scene of scenes/*.py.  Internal: under tests/.

    python3 tests/smart/house.py <tree> <port> <scene>              (tests/lib/server.mjs starts it: journey.mjs)

What a page test stands on with no server stands here behind a real one, so a journey needs no fixture of its own.  The
scene is set in the tree at the first start; started again over the same tree (a computer switched off and on), Parseh finds
what it left there.  The clock is the computer's.  What a scene gives this process alone (s.models, s.web) is there at the first start
only; its later()s and its partners are for page tests."""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def main(tree, port, name):
    os.chdir(HERE.parents[1])
    import door
    door.paths()
    sys.path.insert(0, str(HERE))
    import run
    import scene
    tree = Path(tree)
    said = tree / "journey.json"
    for f in sorted(HERE.glob("scenes/*.py")):
        scene.LOADED[f.stem] = run.load(f)
    if said.exists():
        door.Door(tree, app=json.loads(said.read_text(encoding="utf-8"))["app"])
    else:
        sc = scene.SCENES.get(name)
        if not sc:
            raise SystemExit("no scene is called %s" % name)
        if sc.shelf:
            scene.SHELVES[sc.shelf](tree)
        s = scene.Stand(tree)
        sc.fn(s)
        said.write_text(json.dumps({"app": s.doors.app, "open": s.path, "notes": s.notes}, ensure_ascii=False), encoding="utf-8")
    os.environ.pop("PARSEH_APP_PORT", None)            # the port is the one it is given
    import serve
    sys.argv = ["serve.py", "--http", "--local", port]
    serve.main()


if __name__ == "__main__":
    main(*sys.argv[1:4])
