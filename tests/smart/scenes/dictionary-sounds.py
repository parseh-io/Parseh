# SPDX-License-Identifier: GPL-3.0-or-later
"""A list of how words are said, with no meanings (KaamelDict, lib/soundlist.py), beside a dictionary that lacks them: a small
one made by Parseh's own builder from a file in the list's form, the colloquial fixture's dictionary, and one sentence,
«او با ادوارد در حیفا مهر زد.», as a phrase of the Persian book and as a caption of the video; before it in each, a phrase
whose vocabulary line has two of its words with no sound."""
import json
import os
import shutil
from pathlib import Path

from scene import scene, shelf

SENT = "او با ادوارد در حیفا مهر زد."
GLOSSED = {"fa": "ادوارد در حیفا", "tr": "edvārd dar hayfā", "voc": r"\dw{ادوارد}{} Edward; \dw{حیفا}{} Haifa", "en": "Edward in Haifa"}
LIST = "\n".join(["grapheme,phoneme,nodiff,POS,prob", "ادوارد,\"[('?', 'e', 'd', 'v', 'A', 'r', 'd')]\",False,[],[]",
                  "حیفا,\"[('h', 'a', 'i', 'f', 'A')]\",False,[],[]",
                  "مهر,\"[('m', 'e', 'h', 'r'), ('m', 'o', 'h', 'r')]\",False,\"['NOUN', 'NOUN']\",[]"]) + "\n"


@shelf("dictionary-sounds")
def tree(tree):
    import annwrite
    import check_annotations
    import fa_colloquial_dict
    import glossjob_harness
    import lookup
    import mobile_harness
    import soundlist
    import texwrite
    made = glossjob_harness.build(tree)
    (tree / "dict").mkdir(exist_ok=True)
    fa_colloquial_dict.build(str(tree / "dict" / "fa.db"))
    lookup.DICT_DIR = str(tree / "dict")
    Path(soundlist._download("fa.kaamel")).write_text(LIST, encoding="utf-8")
    soundlist.build("fa.kaamel", say=lambda *_: None)
    d = Path(made["video_dir"])
    ann = annwrite.read(str(d))
    last = max(g["start"] for g in ann["segments"])
    ann["segments"] += [{"start": last + 2, "text": GLOSSED["fa"], "chunks": [GLOSSED]}, {"start": last + 4, "text": SENT, "chunks": [{"fa": SENT}]}]
    annwrite.write(str(d), ann)
    (d / "transcript.txt").write_text(check_annotations.transcript_text([{"start": g["start"], "text": g["text"], "chapter": g.get("chapter")} for g in ann["segments"]]), encoding="utf-8")
    meta = json.loads((d / "video.json").read_text(encoding="utf-8"))
    (d / "video.json").write_text(json.dumps(dict(meta, duration="9:00"), ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.rmtree(os.path.join(made["book_dir"], "source"))          # what its text is held to: this one is another
    ch = os.path.join(made["book_dir"], "ch1.tex")
    texwrite.edit_chunk(ch, 119, GLOSSED)
    texwrite.edit_chunk(ch, 120, {"fa": SENT, "tr": "", "voc": "", "en": ""})
    mobile_harness.built_reader(Path(made["book_dir"]))


@scene("dictionary-sounds", shelf="dictionary-sounds")
def sounds(s):
    s.door()
    s.note("sentence", SENT)
    s.note("reader", "/books/persian/mini-fa/reader/")
    s.note("film", "/youtube/v/fA6bK2mQ8sT/")
