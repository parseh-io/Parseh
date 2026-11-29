# SPDX-License-Identifier: GPL-3.0-or-later
"""Make a 50-of-each launcher shelf for the startup benchmark, entirely in a temporary tree."""
import contextlib
import io
import json
import shutil
import sys
from pathlib import Path

import app_device
import mobile_harness


def seed(tree):
    with contextlib.redirect_stdout(io.StringIO()):
        app_device.build(tree, "seeded")
    for directory, name in [("root/books", "book.json"), ("root/youtube/videos", "video.json"),
                            ("library", "meta.json"), ("exercises", "deck.json")]:
        files = sorted((tree / directory).glob("*/*/" + name))
        sample = next((f for f in files if f.parent.name in ("mini-ja", "everyday-english")), files[0])
        for number in range(len(files), 50):
            copy = sample.parent.with_name("bench-%02d" % number)
            shutil.copytree(sample.parent, copy)
            path = copy / name
            meta = json.loads(path.read_text(encoding="utf-8"))
            meta.update(slug=copy.name, id=("%012x" % number if name == "deck.json" else copy.name),
                        title="Shelf item %02d" % number)
            path.write_text(json.dumps(meta), encoding="utf-8")
            reader = copy / "reader/index.html"
            if reader.exists():
                with reader.open("ab") as stream:
                    stream.write(b" " * max(0, 640000 - reader.stat().st_size))
    mobile_harness.library_page(tree / "root")


if __name__ == "__main__":
    seed(Path(sys.argv[1]))
