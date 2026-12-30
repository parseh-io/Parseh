# SPDX-License-Identifier: GPL-3.0-or-later
"""SPOKEN PERSIAN IN THE DICTIONARY (lib/spokenfa.py): the cases of tests/fixtures/fa_colloquial/panel.json, each with the sentence
of its row, as phrases nobody glossed of the Persian book and as captions of the video; and the fixture's dictionary, which
holds formal words alone (tests/fa_colloquial_dict.py).  t.notes.cases: each case, with the meanings of the entry it reads as."""
import json
import os
import shutil
from pathlib import Path

from scene import scene, shelf

BASE = 120


def cases():
    import fa_colloquial_dict as D
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    rows = {}
    for f in sorted((D.FIXTURES / "rows").glob("*.json")):
        for fid, family in load(f).items():
            for row in [] if fid.startswith("_") else family["rows"]:
                rows.setdefault((fid, row[1]), []).append(row)
    bare = lambda w: w.replace("\u200c", "").replace(" ", "")
    senses = {}
    for e in load(D.FIXTURES / "lexicon.json")["entries"]:
        senses.setdefault(bare(e[0]), [m.strip() for m in e[3].split(";") if m.strip()])
    return [{"id": c["id"], "word": c["row"][1], "text": rows[tuple(c["row"])][c.get("at", 0)][0], "shows": c["shows"],
             "senses": senses.get(bare(c["shows"].get("reads_as", "")))} for c in load(D.FIXTURES / "panel.json")["cases"]]


@shelf("dictionary-spoken")
def tree(tree):
    import annwrite
    import fa_colloquial_dict
    import glossjob_harness
    import mobile_harness
    import texwrite
    made = glossjob_harness.build(tree)
    (tree / "dict").mkdir(exist_ok=True)
    fa_colloquial_dict.build(str(tree / "dict/fa.db"))
    d = made["video_dir"]
    ann = annwrite.read(str(d))
    last = max(g["start"] for g in ann["segments"])
    ann["segments"] += [{"start": last + 2 * (k + 1), "text": c["text"], "chunks": [{"fa": c["text"]}]} for k, c in enumerate(cases())]
    annwrite.write(str(d), ann)
    shutil.rmtree(os.path.join(made["book_dir"], "source"))          # what its text is held to: this one is another
    for k, c in enumerate(cases()):
        texwrite.edit_chunk(os.path.join(made["book_dir"], "ch1.tex"), BASE + k, {"fa": c["text"], "tr": "", "voc": "", "en": ""})
    mobile_harness.built_reader(Path(made["book_dir"]))


@scene("dictionary-spoken", shelf="dictionary-spoken")
def spoken(s):
    import noinstalls
    s.door()
    noinstalls.models(s.tree)                          # what is said with a dictionary alone
    s.note("cases", cases())
    s.note("base", BASE)
    s.note("reader", "/books/persian/mini-fa/reader/")
    s.note("film", "/youtube/v/fA6bK2mQ8sT/")
