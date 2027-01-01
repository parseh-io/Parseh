# SPDX-License-Identifier: GPL-3.0-or-later
"""PARSEH ITSELF GLOSSES, where a book or a video is added and where its names are kept.  What stands in is the glossing alone, which needs
gigabytes of dictionaries and models: `computer()` says a dictionary is there and writes a made-up gloss for every chunk, a second of the
test's clock a sentence.  The job, its estimate, its questions and what it writes are Parseh's (lib/glossjob.py), and so are the pages.
The shelf `glossing`: a Persian book whose name سارا is in three passages, two of them glossed (tests/fixtures/books/persian/names-fa), a
Persian video, and `blank.zip`, that book with no gloss in it."""
import contextlib
import io
import json
import shutil
import time

from scene import LOADED, scene, shelf

BOOK, VIDEO, SARA = "/books/persian/names-fa", "fA6bK2mQ8sT", "سارا"


@shelf("glossing")
def tree(tree):
    import bundle
    import glossjob_harness
    import texwrite
    from fn import ROOT
    with contextlib.redirect_stdout(io.StringIO()):
        made = glossjob_harness.build(tree, str(ROOT / "tests/fixtures/books/persian/names-fa"))
        d = tree / "blank/persian/blank-fa"
        shutil.copytree(made["book_dir"], d, ignore=shutil.ignore_patterns("reader", ".*"))
        ch = str(d / "ch1.tex")
        for i, r in enumerate(texwrite.read_chunks(ch)):
            if r["macro"] != "chp":
                texwrite.edit_chunk(ch, i, {f: "" for f in ("kana", "tr", "voc", "en") if f in r["fields"]})
        (tree / "blank.zip").write_bytes(bundle.pack_book(str(d), "text")[0])
        shutil.rmtree(tree / "blank")


def computer(s, app=False, partners=None, title="offline", can=None):
    """The door; `can`: this one glosses (a computer does, a device does not); `partners`: the paired computers; `title`: what YouTube says of a video ("offline": it does not answer)."""
    import glossing
    import glossjob
    import syncjobs
    import ytpages
    s.door(app=app)
    import books
    books.all_books.__defaults__ = (str(s.tree / "root/books"), None)      # (the folder was bound before the tree was named)
    import newbook
    newbook.ROOT = str(s.tree / "root")
    import bundle
    bundle.install.__defaults__ = (False, str(s.tree / "root"), None)       # (and the folder a file is taken into)
    import getstt
    getstt.STT_DIR, getstt._run_probe = str(s.tree / "stt"), lambda timeout=30: {"error": "no graphics card"}      # nothing of speech to text here
    LOADED["reader-shelf"].built_here()
    times = {}

    def units(code, gloss, units, variety=None, context=None, say=None, cancel=None, levels=None):
        out = []
        for n, u in enumerate(units):
            time.sleep(1)
            if cancel is not None and cancel():
                break
            k = times[u["key"]] = times.get(u["key"], 0) + 1
            chunks = [dict({"j": c["j"], "fa": c["fa"]}, **({"tr": "t%d-%d" % (c["j"], k), "voc": "", "en": "e%d-%d" % (c["j"], k),
                            "evidence": {"v": 1, "level": ["dictionary"], "words": [0], "en": {"from": "composed"}, "weak": True}} if c["todo"] else {})) for c in u["chunks"]]
            out.append({"key": u["key"], "address": u["address"], "chunks": chunks, "words": []})
            if say is not None:
                say(n + 1, len(units))
        return out
    glossing.gloss_units = units
    glossjob.installed = lambda code, gloss, variety=None: {"can": not app if can is None else can, "levels": ["dictionary"], "have": "dictionaries (bilingual)", "missing": "",
                                                            "say": "Parseh has dictionaries (bilingual).", "pair": "?", "json": {}}
    syncjobs.who_can = lambda kind, args: [dict({"id": "p%d" % i, "reachable": True}, **p) for i, p in enumerate(partners or [])]
    import syncunits
    syncunits.configure(books=str(s.tree / "root/books"), videos=str(s.tree / "root/youtube/videos"))
    sends = s.tree / "config/sync/jobs-switches.json"
    sends.parent.mkdir(parents=True, exist_ok=True)
    sends.write_text(json.dumps({"send": bool(partners)}))
    ytpages.oembed_why = lambda vid: ({}, "offline") if title == "offline" else (title, "")
    ytpages.oembed = lambda vid: ytpages.oembed_why(vid)[0]


def looks(sc):
    @sc.later("what was asked of the paired computers")
    def _(s):
        import syncjobs
        return [[j["unit"], j["args"].get("first"), j["args"].get("last")] for j in syncjobs._doc()["asked"].values()]

    @sc.later("no computer is paired")
    def _(s):
        import syncjobs
        syncjobs.who_can = lambda kind, args: []

    @sc.later("a dictionary is there")
    def _(s):
        import lookup
        (s.tree / "dict").mkdir(exist_ok=True)
        lookup.create(str(s.tree / "dict/fa.db")).close()

    @sc.later("look at the library's file")
    def _(s):
        return (s.tree / "root/books/index.html").read_text(encoding="utf-8")

    @sc.later("look at the book")
    def _(s):
        return (s.tree / "root/books/persian/names-fa/ch1.tex").read_text(encoding="utf-8")

    @sc.later("look at the chapters")
    def _(s):
        """The first chapter of each book added: as its file has it, its chunks as Parseh reads them, and the book held to its source."""
        import texwrite
        import verify_book
        out = {}
        for ch in sorted((s.tree / "root/books").glob("*/*/ch1.tex")):
            with contextlib.redirect_stdout(io.StringIO()) as said:
                rc = verify_book.main(str(ch.parent))
            out[ch.parent.name] = {"tex": ch.read_text(encoding="utf-8"), "chunks": [[r["fa"], r["en"]] for r in texwrite.read_chunks(str(ch))], "right": [rc, " 0 mismatched" in said.getvalue()]}
        return out

    @sc.later("a video packed as a file")
    def _(s):
        import base64
        import bundle
        d = s.tree / "packed/aB3dE5fG7hI"
        shutil.copytree(s.tree / "root/youtube/videos/persian" / VIDEO, d)
        v = json.loads((d / "video.json").read_text(encoding="utf-8"))
        (d / "video.json").write_text(json.dumps(dict(v, id="aB3dE5fG7hI")), encoding="utf-8")
        return base64.b64encode(bundle.pack_video(str(d))[0]).decode()

    @sc.later("the passages that hold the name")
    def _(s):
        import booknames
        ps, _n = booknames._passages("book", str(s.tree / "root/books/persian/names-fa"))
        return [sum(1 for p in ps if SARA in p["text"]), sum(1 for p in ps if p["glossed"] and SARA in p["text"])]

    @sc.later("look at the cards")
    def _(s):
        return len(list((s.tree / "anki").glob("*/mots/cards/*")))

    @sc.later("look at the shelves")
    def _(s):
        return {p.relative_to(s.tree / "root").as_posix(): json.loads(p.read_text(encoding="utf-8")) for g in ("books/*/*/book.json", "youtube/videos/*/*/video.json") for p in (s.tree / "root").glob(g)}


for _app in (False, True):
    for _what, _path in (("book", BOOK + "/reader/"), ("video", "/youtube/v/%s/" % VIDEO)):
        @scene("names/" + ("app/" if _app else "") + _what, shelf="glossing")
        def go(s, app=_app, path=_path, what=_what):
            computer(s, app)
            if what == "video":
                import booknames
                import ytpages
                s.note("word", booknames._passages("video", ytpages.video_dir_by_id(VIDEO))[0][0]["text"].split()[0])
            s.note("thing", path)
            s.note("names", "/names/%s/" % (what + "/" + (VIDEO if what == "video" else "persian/names-fa")))
            s.opens(path)
        looks(go)

STUDY = [{"name": "Study computer", "can": True, "levels": ["dictionary"]}]
for _name, _path, _more in (("book", BOOK + "/reader/", {}), ("video", "/youtube/v/%s/" % VIDEO, {})):
    @scene("sending/" + _name, shelf="glossing")
    def go(s, path=_path):
        computer(s, app=True, partners=STUDY)
        s.note("thing", path)
        s.opens(path)
    looks(go)

    @scene("sending/%s, two computers, one silent" % _name, shelf="glossing")
    def go(s, path=_path):
        """Where it goes is asked at the press: the one chosen last does not answer, and another could do it."""
        computer(s, app=True, partners=[dict(STUDY[0], reachable=False), {"name": "Kitchen computer", "can": True, "levels": ["dictionary"]}])
        s.note("thing", path)
        s.opens(path)
    looks(go)
for _name, _path, _more in (("book", "/books/add/", {}), ("video", "/youtube/add/", {}), ("video, YouTube there", "/youtube/add/", {"title": {"title": "图书馆", "channel": "Zhongwen Channel"}}),
                            ("app/video", "/m/videos/add/", {"app": True, "partners": STUDY}), ("app/book", "/m/books/add/", {"app": True, "partners": STUDY}),
                            ("app/book, no computer", "/m/books/add/", {"app": True}), ("library", "/books/", {}),
                            ("book, sent", "/books/add/", {"can": False, "partners": STUDY}), ("video, sent", "/youtube/add/", {"can": False, "partners": STUDY})):
    @scene("adding/" + _name, shelf="glossing")
    def go(s, path=_path, more=_more):
        import base64
        import segmenter
        computer(s, **more)
        segmenter.available = lambda code: False            # no analyzer of Japanese or Chinese on this computer
        s.note("zip", base64.b64encode((s.tree / "blank.zip").read_bytes()).decode())
        s.opens(path)
    looks(go)
