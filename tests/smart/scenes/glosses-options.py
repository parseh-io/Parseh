# SPDX-License-Identifier: GPL-3.0-or-later
"""What a prompt can be asked for (lib/promptkit.py OPTIONS): the fixture book and video of a language with a scheme and short
vowels (Persian), with a scheme alone (Italian), with neither (Chinese); lines of IPA written over the first glosses of the
Persian and the Italian ones.  No dictionary, no pairs, no translator."""
import json
import os
import shutil

import scene as scenes
from door import ROOT
from scene import scene, shelf

IPA = {"fa": ["sæˈlɒːm", "tʃeˈtoɾi", "ɡæɾm ʃoːd", "ˈʒɒːle ʔɒːn", "ɪn ʊ ɔ ʌ ɑː"],
       "it": ["ˈkwanto ˈkɔstano", "le ˈmele ˈɔddʒi", "ˈbwɔna dʒorˈnata", "ˈfaʎʎa ˈɲɔkki", "ˈpeʃe ʒ"]}
BOOKS = {"fa": "persian/mini-fa", "it": "italian/mini-it", "zh": "chinese/mini-zh"}
FILMS = {"fa": "persian/fA6bK2mQ8sT", "it": "italian/kL9mN1oP3qR", "zh": "chinese/zH8cN2hA6nZ"}


@shelf("glosses-options")
def tree(tree):
    import mobile_harness
    import texwrite
    root = tree / "root"
    (root / "youtube" / "videos").mkdir(parents=True)
    for lib in ("lib", "youtube/lib"):
        os.symlink(str(ROOT / lib), str(root / lib))
    for k in BOOKS:
        v, b = root / "youtube" / "videos" / FILMS[k], root / "books" / BOOKS[k]
        shutil.copytree(ROOT / "tests/fixtures/videos" / FILMS[k], v)
        shutil.copytree(ROOT / "tests/fixtures/books" / BOOKS[k], b, ignore=shutil.ignore_patterns("reader", ".reader-key"))
        if k in IPA:
            ann, left = json.loads((v / "annotations.json").read_text(encoding="utf-8")), list(IPA[k])
            for c in (c for g in ann["segments"] for c in g.get("chunks") or []):
                if c.get("tr") and left:
                    c["tr"] = left.pop(0)
            (v / "annotations.json").write_text(json.dumps(ann, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            for r, line in zip([r for r in texwrite.read_chunks(str(b / "ch1.tex")) if r["macro"] != "chp" and r["tr"].strip()], IPA[k]):
                texwrite.edit_chunk(str(b / "ch1.tex"), r["index"], {"tr": line})
        mobile_harness.built_reader(b)


def stand(s, says=None):
    if says:
        for p in (s.tree / "root" / "youtube" / "videos" / FILMS["fa"] / "video.json", s.tree / "root" / "books" / BOOKS["fa"] / "book.json"):
            p.write_text(json.dumps(dict(json.loads(p.read_text(encoding="utf-8")), translit=says), ensure_ascii=False, indent=2), encoding="utf-8")
        scenes.LOADED["glosses-pages"].rebuild(s.tree / "root" / "books" / BOOKS["fa"])
    s.door()
    import serve
    import ytpages
    scenes.LOADED["app"].bare()                         # no graphics card looked for
    ytpages.oembed = lambda _vid: {}
    serve.Handler._rebuild_reader = lambda _self, book, *_a, **_k: scenes.LOADED["glosses-pages"].rebuild(book)
    s.note("ipa", IPA)
    s.note("version", (ROOT / "VERSION").read_text().strip())
    s.note("transcript", (ROOT / "tests/fixtures/videos/persian/fA6bK2mQ8sT/transcript.txt").read_text(encoding="utf-8"))
    for k in BOOKS:
        s.note("book " + k, "/books/%s/reader/" % BOOKS[k])
        s.note("video " + k, "/youtube/v/%s/" % FILMS[k].split("/")[1])


def record(s):
    root = s.tree / "root"
    return {"video": json.loads((root / "youtube" / "videos" / FILMS["fa"] / "video.json").read_text(encoding="utf-8")).get("translit"),
            "book": json.loads((root / "books" / BOOKS["fa"] / "book.json").read_text(encoding="utf-8")).get("translit")}


for name, says in (("glosses-options", None), ("glosses-options/they say IPA", "ipa")):
    scene(name, shelf="glosses-options")(lambda s, says=says: stand(s, says)).later("the scheme on disk")(record)
