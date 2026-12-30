#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""One whole Parseh over a temporary tree, for the glossing option and the vocabulary tools (a0.8.7, workstream I):
tests/smart/fn/glosses-job-routes.py, tests/glossjob_pages.mjs, and the drives with real data.

    python3 tests/glossjob_harness.py build <tmp> [--book <a book's folder>] [--video <a video's folder>]
    python3 tests/glossjob_harness.py serve <tmp> <port> [--fake[=<seconds a sentence>]] [--data <dir>] [--dict-only]
                                                          [--lexicon <dir>] [--sentences <dir>]

`build` copies a book (default the Persian fixture mini-fa) under <tmp>/root/books/<its language's folder>/ and builds
its reader there, and a video (default the Persian fixture video) under <tmp>/root/youtube/videos/<folder>/.  The
copies are read only from where they came.

`serve` is tests/cardkit_harness.py's serve_it (every store in the tree) with, for the levels of reading help:
  --data <dir>   a folder holding dict/, corpus/, analysis/, mt/, sentmodel/, glossmodel/, stt/ (lane core's cache): each is LINKED into
                 the tree (read only by everything here), so the seam has what a real install has;
  --dict-only    with --data: the dictionaries alone, and an empty analysis/, corpus/, mt/, sentmodel/;
  --fake         no data at all: glossing.gloss_units is a stand-in (tests/test_glossjob.py's FakeSeam) that writes
                 made-up glosses, `seconds` a sentence, and glossjob.installed says a dictionary is there;
  --lexicon      where the compiled lexicon goes (default <tmp>/lexicon).
  --lan          every client is another device on the network (what a device let in sees and may do)
  --joint        the joint division on (glossing.JOINT): a real job writes the doubt record, for the quiet mark's drive
  --sentences <dir>  the sentence collections the count of how common each meaning is reads (lib/glosscount.py,
                 the Reading help's row): glosscorpus reads them there and writes its counts beside the lexicon.
"""
import json
import os
import shutil
import sys
import time
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for folder in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(REPO / folder))

FA_BOOK = REPO / "tests" / "fixtures" / "books" / "persian" / "mini-fa"
FA_VIDEO = REPO / "tests" / "fixtures" / "videos" / "persian" / "fA6bK2mQ8sT"


def build(tmp, book=None, video=None):
    tmp = Path(tmp)
    root = tmp / "root"
    for d in (root / "youtube" / "videos", tmp / "library", tmp / "exercises", tmp / "anki", tmp / "tray",
              tmp / "config"):
        d.mkdir(parents=True, exist_ok=True)
    if not (root / "lib").exists():
        os.symlink(str(REPO / "lib"), str(root / "lib"))
    if not (root / "youtube" / "lib").exists():
        os.symlink(str(REPO / "youtube" / "lib"), str(root / "youtube" / "lib"))
    import mobile_harness
    out = {}
    src = Path(book or FA_BOOK)
    b = root / "books" / src.parent.name / src.name
    if not b.exists():
        shutil.copytree(str(src), str(b), ignore=shutil.ignore_patterns(
            "reader", ".reader-key", "*.pdf", "*.aux", "*.log", "*.toc", "glossing.json"))
        mobile_harness.built_reader(b)
    out["book"] = "/books/%s/%s" % (src.parent.name, src.name)
    out["book_dir"] = str(b)
    src = Path(video or FA_VIDEO)
    v = root / "youtube" / "videos" / src.parent.name / src.name
    if not v.exists():
        shutil.copytree(str(src), str(v), ignore=shutil.ignore_patterns("glossing.json"))
    out["video"] = src.name
    out["video_dir"] = str(v)
    print(json.dumps(out))
    return out


def _link(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() or dst.is_symlink():
        return
    os.symlink(str(src), str(dst))


def held_at(path):
    """A hold on stand-in work, for a test that must meet it at one moment: the sentence after the number written in
    the file `path` waits there until the number is raised or the file is gone (counted from this process's start)."""
    n = [0]

    def wait(cancel=lambda: False):
        n[0] += 1
        while path and not cancel():
            try:
                with open(path) as fh:
                    if n[0] <= int(fh.read()):
                        return
            except OSError:
                return
            time.sleep(0.05)
    return wait


def fake_seam(fake, hold=None):
    """The stand-in seam (--fake): made-up glosses, `fake` seconds a sentence, a stand-in chooser, and a
    dictionary said to be there (tests/sync_harness.py's SYNC_JOBS_FAKE \"gloss\" too).  `hold`: held_at's file."""
    import glossing
    import glossjob
    import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import paths; paths.put()  # noqa: E401,E702  (lib/ as for every test: tests/paths.py)
    import test_glossjob

    wait = held_at(hold)

    class Slow(test_glossjob.FakeSeam):
        def __call__(self, *a, **kw):
            say = kw.get("say")

            def slow(n, total):
                time.sleep(fake)
                wait()
                if say:
                    say(n, total)
            kw["say"] = slow
            got = test_glossjob.FakeSeam.__call__(self, *a, **kw)
            # a vocabulary line for each chunk it glossed, so the Vocabulary list has words to list
            for u in got or []:
                for c in u.get("chunks") or []:
                    if c.get("en") and not c.get("voc") and (c.get("fa") or "").split():
                        c["voc"] = "\\dw{%s}{} %s" % (c["fa"].split()[0].strip(".,!?،؟«»"), c["en"].replace("#", ""))
            return got
    glossing.gloss_units = Slow()

    READ = set()

    def letter(c):                                     # a vowel sign or a half-space is inside its word
        return c.isalnum() or c == "\u200c" or unicodedata.category(c) == "Mn"

    def choose_at(code, gloss, sentence, span, variety=None, context=None, levels=None):
        """A stand-in chooser: the word under the span, its "meaning" the word in brackets."""
        if sentence not in READ:                       # a sentence not read yet takes its time (PARSEH_FAKE_CHOOSE_S)
            READ.add(sentence)
            time.sleep(float(_os.environ.get("PARSEH_FAKE_CHOOSE_S") or 0))
        s = span[0]
        if s >= len(sentence) or not sentence[s].isalnum():
            return None
        a, b = s, s
        while a > 0 and letter(sentence[a - 1]):
            a -= 1
        while b < len(sentence) and letter(sentence[b]):
            b += 1
        word = sentence[a:b]
        return {"span": [a, b], "unit": {"pieces": [[a, b]], "kind": "word", "lemma": word}, "lemma": word,
                "sense": {"id": 1, "definition": "the word " + word, "source": "a stand-in"},
                "equivalent": "[" + word + "]", "explanation": "", "alts": [{"equivalent": "(" + word + ")"}],
                "endings": [], "sound": "", "voc": "\\dw{%s}{} [%s]" % (word, word), "how": "a stand-in chose it",
                "evidence": {}}
    glossing.choose_at = choose_at
    glossjob.installed = lambda code, gloss, variety=None: {
        "can": True, "levels": ["dictionary"], "have": "dictionaries (bilingual)", "missing": "",
        "say": "For a stand-in Parseh has dictionaries (bilingual).", "pair": "?", "json": {}}


def serve(tmp, port, fake=None, data=None, dict_only=False, lexicon=None, sentences=None):
    tmp = Path(tmp)
    import glosslexicon
    glosslexicon.LEXICON_DIR = str(lexicon or (tmp / "lexicon"))
    os.makedirs(glosslexicon.LEXICON_DIR, exist_ok=True)
    import glosscorpus
    glosscorpus.LEXICON_DIR = glosslexicon.LEXICON_DIR
    glosscorpus.CORPUS_DIR = str(sentences or (tmp / "corpus"))
    # THE TEXTS SHELF AND ITS SENTENCE STORE (a0.8.7, lib/texts.py): the tree's own -- never the checkout's texts/
    import texts
    texts.STORE = str(tmp / "texts")
    # THE REVIEW BY AN AI ASSISTANT (lib/glossreview.py): its folders and its record, the tree's own
    import glossreview
    glossreview.STORE = str(tmp / "review")
    # THE ONLINE DICTIONARIES (lib/onlinedict.py): their switch and what they kept, the tree's own -- never the
    # checkout's config/online-dictionaries.json or dictionary/online/
    import onlinedict
    onlinedict.STORE = str(tmp / "dictionary" / "online")
    onlinedict.SWITCH = str(tmp / "config" / "online-dictionaries.json")
    import getanalysis
    import getsentmodel
    for d in ("dict", "corpus", "analysis", "sentmodel", "root/mt"):
        (tmp / d).mkdir(parents=True, exist_ok=True)
    getanalysis.FOLDER = str(tmp / "analysis")
    getsentmodel.FOLDER = str(tmp / "sentmodel")
    # and the glossing's own models and the speech program: none, unless --data gives them below (the full set-up's
    # copy has them, and a card then asked for less than "a fresh tree" needs)
    import getstt
    import glossmodel
    import glossmodelsent
    (tmp / "nomodels").mkdir(exist_ok=True)
    glossmodel.FOLDER = glossmodelsent.FOLDER = str(tmp / "nomodels" / "glossmodel")
    glossmodel.WRITING = os.path.join(glossmodel.FOLDER, "writing.json")
    getstt.STT_DIR = str(tmp / "nomodels" / "stt")
    if data:
        data = Path(data)
        for f in sorted((data / "dict").iterdir()):
            if f.name.endswith(".db"):
                _link(f.resolve(), tmp / "dict" / f.name)
        if not dict_only:
            for name, dst in (("corpus", tmp / "corpus"), ("analysis", tmp / "analysis"),
                              ("sentmodel", tmp / "sentmodel"), ("mt", tmp / "root" / "mt")):
                if (data / name).is_dir():
                    if dst.is_dir() and not dst.is_symlink() and not any(dst.iterdir()):
                        dst.rmdir()
                    _link((data / name).resolve(), dst)
            # the models' door (lane core's glossmodel/, and the speech program the light model runs in), read
            # through links: a drive at every level shows them in the option's sentence
            if (data / "glossmodel").is_dir():
                import glossmodel
                import glossmodelsent
                _link((data / "glossmodel").resolve(), tmp / "glossmodel")
                glossmodel.FOLDER = glossmodelsent.FOLDER = str(tmp / "glossmodel")
                glossmodel.WRITING = os.path.join(glossmodel.FOLDER, "writing.json")
            if (data / "stt").is_dir():
                import getstt
                _link((data / "stt").resolve(), tmp / "stt")
                getstt.STT_DIR = str(tmp / "stt")
    if fake is not None:
        fake_seam(fake)
    # the reader built again after a landing, with its climb to lib/ written as the hub's own path
    # (tests/mobile_harness.built_reader): a reader built by serve.py's own rebuild in this tree climbs to the
    # checkout by a relative path the tree's pages cannot follow
    import mobile_harness
    import serve                                                # it sets glossjob.REBUILD first
    import glossjob

    def rebuild(book):
        try:
            mobile_harness.built_reader(Path(book))
        except SystemExit as e:
            return {"ok": False, "error": str(e)[-400:]}
        return {"ok": True, "error": ""}
    glossjob.REBUILD = rebuild
    # and so is a reader the add page's doors build (a book drafted, text appended)
    serve.Handler._rebuild_reader = lambda self, book, *a, **k: rebuild(book)
    # a book the add page makes goes into the tree's shelf, and so does the library page it rewrites
    import books
    books.BOOKS_DIR = str(Path(tmp) / "root" / "books")
    os.makedirs(books.BOOKS_DIR, exist_ok=True)
    os.environ["PARSEH_BOOKS_DIR"] = books.BOOKS_DIR
    import draft
    draft.BOOKS_DIR = books.BOOKS_DIR
    import newbook                                              # the add page's list of books to add to
    newbook.ROOT = str(Path(tmp) / "root")
    newbook.all_books = lambda: books.all_books(books.BOOKS_DIR)
    import cardkit_harness
    # the folders given here stay where they were given (the full set-up's corpus/ is inside its copy)
    cardkit_harness.KEEP.update((["corpus"] if sentences else []) + (["lexicon"] if lexicon else []))
    cardkit_harness.serve_it(tmp, port, True, "tray")


if __name__ == "__main__":
    a = sys.argv[1:]

    def opt(name, default=None):
        for i, x in enumerate(a):
            if x == name and i + 1 < len(a):
                return a[i + 1]
            if x.startswith(name + "="):
                return x.split("=", 1)[1]
        return default
    if len(a) >= 2 and a[0] == "build":
        build(a[1], opt("--book"), opt("--video"))
    elif len(a) >= 3 and a[0] == "serve":
        f = None
        if any(x == "--fake" or x.startswith("--fake=") for x in a):
            f = float(opt("--fake", "0") or 0) if any(x.startswith("--fake=") for x in a) else 0.0
        if "--app" in a:
            # a device in the app mode (lib/appmode.py), its launch key "glossjob-test-key-0123456789abcdefghij" (the drive's cookie)
            os.environ.update(PARSEH_APP="android", PARSEH_APP_KEY="glossjob-test-key-0123456789abcdefghij")
            sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "lib")]
            import appmode
            appmode.reload()
        if "--partner" in a:
            # the paired computers a device would send to, as the test says them: config/fake-partner.json in the
            # tree, read at every ask -- [] (none known), or [{"name", "can": true | false | null}] -- so one server
            # is driven through every case (syncjobs.who_can; the transport is never reached)
            sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "lib")]
            import syncjobs
            fake = Path(a[1]) / "config" / "fake-partner.json"

            def who_can(kind, args, _fake=fake):
                try:
                    rows = json.loads(_fake.read_text())
                except (OSError, ValueError):
                    rows = []
                return [dict({"id": "p%d" % i, "reachable": True}, **r) for i, r in enumerate(rows)]
            syncjobs.who_can = who_can
        if "--joint" in a:
            sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "lib")]
            import glossing
            glossing.JOINT = True
        if opt("--quality"):
            # what was measured (lib/glossquality.py): a fixture's rows in place of the shipped file, which has none
            sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "lib")]
            import glossquality
            glossquality.FILE = os.path.abspath(opt("--quality"))
        if "--lan" in a:
            # every client is another device on the network (lib/network.py LAN): what a device let in sees
            sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "lib")]
            import network
            network.where = lambda ip, doc=None: network.LAN
            # and the network let in without a code (Settings > Network, "the Wi-Fi" on, no pairing)
            cfg = Path(a[1]) / "config"
            cfg.mkdir(parents=True, exist_ok=True)
            (cfg / "network.json").write_text(json.dumps({"lan": True, "vpn": True, "paired": False}))
        serve(a[1], int(a[2]), fake=f, data=opt("--data"), dict_only="--dict-only" in a, lexicon=opt("--lexicon"),
              sentences=opt("--sentences"))
    else:
        sys.exit(__doc__)
