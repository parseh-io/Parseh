# SPDX-License-Identifier: GPL-3.0-or-later
"""WHO TRANSLATES HERE (lib/translators.py, lib/mt.js), in a reader and in the Words door: the Italian book with its first
phrase glossed by nobody, and the words-solo tree's Italian words whose sentences nobody translated.  Of translators: the
tests' made-up one ("made-up"), none ("none"), the first of Parseh's own as a Parseh before a0.8.0 left it on the disk, its
files made up ("old"), both ("two"), both and the made-up one preferred ("preferred"),
four made-up ones, of each kind ("four"; the app's own among them on a device), the first of Parseh's own for two pairs ("own"), and one
that needs more memory than is free ("short": 1 GB free, then as much as one says)."""
import json
import os
import shutil

import scene as sc
from scene import scene, shelf


@shelf("glosses-machine")
def tree(tree):
    import glossjob_harness as H
    import mobile_harness
    import texwrite
    sc.SHELVES["words-solo"](tree)
    b = tree / "root/books/italian/mini-it"
    shutil.copytree(str(H.REPO / "tests/fixtures/books/italian/mini-it"), str(b), ignore=shutil.ignore_patterns("reader", ".reader-key", "source"))
    texwrite.edit_chunk(str(b / "ch1.tex"), 0, {"fa": "Il cane dorme.", "tr": "", "voc": "", "en": ""})
    mobile_harness.built_reader(b)
    f = tree / "root/books/persian/mini-fa"
    shutil.copytree(str(H.REPO / "tests/fixtures/books/persian/mini-fa"), str(f), ignore=shutil.ignore_patterns("reader", ".reader-key", "source"))
    texwrite.edit_chunk(str(f / "ch1.tex"), 0, {"fa": "سگ می‌خوابد.", "tr": "", "voc": "", "en": ""})
    mobile_harness.built_reader(f)
    for lang, code, vid, text in (("italian", "it", "itMach1a2b3", "Il cane dorme."), ("persian", "fa", "faMach1a2b3", "سگ می‌خوابد.")):
        v = tree / "root/youtube/videos" / lang / vid
        v.mkdir(parents=True)
        (v / "video.json").write_text(json.dumps({"id": vid, "url": "https://www.youtube.com/watch?v=" + vid, "title": text, "title_native": text, "channel": "", "language": code, "gloss": "en", "duration": "0:10"}), encoding="utf-8")
        (v / "annotations.json").write_text(json.dumps({"video": vid, "language": code, "segments": [{"start": 0, "text": text, "chunks": [{"fa": text}]}]}), encoding="utf-8")


def old(s, pairs=("it-en",)):
    import getmt
    mt = s.tree / "mt"
    (mt / "engine").mkdir(parents=True)
    for f in getmt.ENGINE_FILES:
        (mt / "engine" / f).write_text("// not an engine", encoding="utf-8")
    (mt / "engine/meta.json").write_text(json.dumps({"source": getmt.ENGINE_SOURCE, "version": getmt.ENGINE_VERSION}))
    names = {"model": "model.iten.bin", "lex": "lex.iten.bin", "vocab": "vocab.iten.spm"}
    for p in pairs:
        (mt / p).mkdir()
        for n in names.values():
            (mt / p / n).write_bytes(b"x" * 400000)
        (mt / p / "meta.json").write_text(json.dumps({"from": p[:2], "to": p[3:], "files": names, "version": "1.0", "source": getmt.MODEL_SOURCE, "licence": getmt.MODEL_LICENCE,
                                                      "engine": getmt.ENGINE_SOURCE, "built": "2026-09-24"}))


def at(who, form=None, app=False, made=("fixedline",), then=None):
    name = "glosses-machine/%s%s%s" % (who, ", type %d" % form if form else "", ", on a device" if app else "")

    @scene(name, shelf="glosses-machine")
    def go(s):
        import getmt
        import translators
        W, solo = sc.LOADED["words"], sc.LOADED["words-solo"]
        getmt.offered = lambda: None                 # the service's list of models is never read
        W.stand(s, app)
        solo.translator(s, who != "old")
        if who != "old":
            os.environ["PARSEH_TRANSLATORS"] = os.pathsep.join(os.path.join(os.path.dirname(solo.FIXED), m + ".py") for m in made)
        for m in made:
            if m in ("pageline", "appline"):                       # installed: its folder holds the direction
                (s.tree / "mt" / m).mkdir(parents=True)
                (s.tree / "mt" / m / "it-en").write_text("made up\n")
        os.environ.pop("PARSEH_FIXEDLINE_ABSENT", None)
        if who == "none":
            os.environ["PARSEH_FIXEDLINE_ABSENT"] = "1"
        if who in ("old", "two", "preferred"):
            old(s)
        if who == "preferred":
            (s.tree / "mt/translators.json").write_text(json.dumps({"prefer": {"it-en": "fixedline"}}))
        if then:
            then(s, W)
        if form:
            solo.study("it-en", "forno", form, **(solo.P if form == 1 else solo.C))(s, W)
        said = []
        fault = translators.fault

        def heard(*a):
            said.append([str(x) for x in a])
            fault(*a)
        translators.fault = heard
        W.later("what the log was told")(lambda: said)
        W.later("the room")(lambda: sorted(p.name for p in (s.tree / "mt").iterdir()) if (s.tree / "mt").is_dir() else [])
        W.later("what is kept")(lambda: kept(s.tree))
        s.note("reader", "/books/italian/mini-it/reader/")
        s.note("film", "/youtube/v/itMach1a2b3/")
        s.note("Persian", {"reader": "/books/persian/mini-fa/reader/", "film": "/youtube/v/faMach1a2b3/"})
        s.note("study", "/words/it-en/study?topic=noun.artifact")


def kept(tree):
    """Every file of the tree, once the sync has recorded what was written: which hold the made-up translator's line; and the text
    of those that hold what was done.  (The book's own translations are kept by design, lexicon/<pair>.mt.db: of them, the sentences.)"""
    import sqlite3
    import synclog
    import syncunits
    syncunits.configure(books=tree / "root/books", videos=tree / "root/youtube/videos", library=tree / "library", exercises=tree / "exercises", **{k: tree / k for k in ("anki", "clips", "words", "texts")})
    synclog.scan()
    out = {"holds": [], "text": {}, "files": 0, "book": []}
    for p in sorted(tree.rglob("*")):
        if p.is_symlink() or not p.is_file() or "root/lib" in str(p) or "root/youtube/lib" in str(p):
            continue
        rel, text = str(p.relative_to(tree)), p.read_bytes().decode("utf-8", "replace")
        out["files"] += 1
        if "THE FIXED LINE OF THE MADE-UP TRANSLATOR" in text:
            if rel.endswith(".mt.db"):
                c = sqlite3.connect(str(p))
                out["book"] += [r[0] for r in c.execute("SELECT src FROM mt")]
                c.close()
            else:
                out["holds"].append(rel)
        for what in ("words/it-en/schedule/", "words/it-en/blocked", "exercises/", "config/sync/log.sqlite"):
            if rel.startswith(what):
                out["text"][what] = out["text"].get(what, "") + text
    return out


for who in ("made-up", "none", "old", "two", "preferred"):
    at(who)
    at(who, 1)
at("made-up", 5)
for who in ("made-up", "old"):
    at(who, None, True)
at("made-up", 1, True)


FREE = {"bytes": 1_000_000_000}


def short(s, W):
    import ct2translate
    ct2translate.free_memory = lambda: FREE["bytes"]
    W.later("8 GB are free")(lambda: FREE.update(bytes=8_000_000_000))


FOUR = ("fixedline", "pageline", "everypair")
at("four", made=FOUR)
at("four", 1, made=FOUR)
at("four", None, True, made=FOUR + ("appline",))
for a in (False, True):
    at("own", None, a, made=(), then=lambda s, _W: old(s, ("it-en", "fa-en")))
    at("short", None, a, made=("shortline",), then=short)
    at("short", 1, a, made=("shortline",), then=short)


# ---------------------------------------------------------------- OPUS-MT's models, which the app runs: their files a few bytes each, their meta.json whole
OPUS = {"opus-mt-roa-en": {"fr-en": None, "it-en": None, "ca-en": None}, "opus-mt-deu_eng_fra_por_spa-itc": {"en-it": (">>ita<<", 754), "en-ca": (">>cat<<", 725)}}
META = {"format": 1, "tokenizer": {"source_spm": "source.spm", "target_spm": "target.spm", "vocab": "vocab.json", "vocab_size": 1000, "unk_token_id": 1},
        "generation": {"decoder_start_token_id": 999, "pad_token_id": 999, "eos_token_id": 0, "bar_from_output": [999], "max_length": 512},
        "model": {"files": {"encoder": "encoder_model.int8.onnx", "decoder": "decoder_model_merged.int8.onnx"}, "d_model": 1024, "encoder_layers": 6, "decoder_layers": 6,
                  "attention_heads": 16, "head_dim": 64}}


def opus(s, W):
    import opusmtpins
    import translators
    import web
    src = s.tree / "published"
    for folder, ways in OPUS.items():
        (src / folder).mkdir(parents=True)
        for f in opusmtpins.FILES:
            (src / folder / f).write_text("%s %s\n" % (folder, f), encoding="utf-8")
        (src / folder / "meta.json").write_text(json.dumps(dict(META, name="parseh/" + folder, directions={
            d: {"target_token": x and x[0], "target_token_id": x and x[1]} for d, x in ways.items()})), encoding="utf-8")
    os.environ["PARSEH_OPUSMT_FROM"] = str(src)
    translators.every()                                         # (opusmt_tiny.py takes these files for the ones Parseh expects)
    del os.environ["PARSEH_OPUSMT_FROM"]
    web.answers((r"^https://huggingface\.co/parseh/[^/]+/resolve/", lambda url, _d: (src / url.split("/")[4] / url.split("/")[-1]).read_bytes()))
    notice = src / "opus-mt-deu_eng_fra_por_spa-itc/NOTICE"
    right = notice.read_text(encoding="utf-8")
    W.later("a file is not the one that was published")(lambda: notice.write_text("ANOTHER NOTICE\n", encoding="utf-8"))
    W.later("it is again")(lambda: notice.write_text(right, encoding="utf-8"))
    W.later("the models here")(lambda: {d.name: sorted(f.name for f in d.iterdir()) for d in (s.tree / "mt/opusmt").glob("*") if d.is_dir()})


at("OPUS-MT", None, True, made=("fixedline", "opusmt_tiny"), then=opus)
