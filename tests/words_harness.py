#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The toolbox tests/words_door.mjs drives: the REAL hub (serve.main, through
tests/cardkit_harness.py's serve_it, which points every store of config/ at the
tree) over an empty shelf, with what the Words door is driven on:

  * an ITALIAN-ENGLISH PRACTICE PACK, tests/words_fixture.py's (animals and food,
    a word split by translation, a pivoted sentence), and a corpus file for the
    pair, so the pair's page has its sentences and its pack;
  * a PERSIAN-ENGLISH PACK with no corpus beside it: right to left, a word with
    the zero-width non-joiner.  It was built on this computer from sentences
    since gone, so building it again needs them (a pack FETCHED from another
    computer follows that computer instead, since a0.8.2: tests/
    words_pack_computers.mjs);
  * "Rebuild" of a corpus (the reading help's own route) runs a stand-in for
    lib/getcorpus.py that writes the corpus a second later: no network;
  * a PERSIAN DICTIONARY of ten words with their sounds, which the target sentence's
    transliteration line is made from; a second human translation of one Italian
    gloss sentence in the Italian pack's `alt`;
  * two ARASAAC pictures (2317 and 2400) in the tree's own arasaac/;
  * German-English with nothing: "Get them" says the size first.  What it would
    cost is answered here, never asked of the network;
  * an ITALIAN DICTIONARY WITHOUT EXAMPLES (one made before a0.8.0), older than the
    Italian pack: "Fetch the dictionary again · size" fetches it from KAIKKI'S STAND-IN,
    a local server (lib/getdict.py URL), with the reading help's own doors;
  * CATALAN-ENGLISH and TURKISH-ENGLISH, two THIN pairs (their sentences tie their
    ranks) with a corpus, no pack and no dictionary: "Build the practice pack" gets the
    dictionary first, its size on the button.  The stand-in has Catalan's; Turkish's
    request is dropped unanswered, as a network that is not there: that pack is built
    without it and says why.  The frequency list's address refuses at once;
  * Japanese-English with a corpus and no pack: "Build the practice pack" runs
    as a task.  The builder is another lane's (lib/wordpack.py build); here a
    stand-in writes the fixture pack in four steps a second apart, so the page's
    progress is driven, not the builder.

    python3 tests/words_harness.py build <tmp>
    python3 tests/words_harness.py serve <tmp> <port>

Never touches the checkout's words/, corpus/, dict/, arasaac/ or config/.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for folder in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(REPO / folder))

# a 1x1 PNG, a pictogram's stand-in
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d49444154789c6360f8cf00000301010018dd8db00000000049454e44ae426082")


SEED_DAY = "2026-12-05"                          # the day every exercise is drawn as (serve_it)


def point(tmp):
    """Every store of the door's at the tree."""
    # the personal lexicon store (lexicon/, docs/glossing.md) at the tree too, read at import and after it
    os.environ["PARSEH_LEXICON_DIR"] = str(Path(tmp) / "lexicon")
    for m in ("glosslexicon", "glosscorpus"):
        if m in sys.modules:
            sys.modules[m].LEXICON_DIR = os.environ["PARSEH_LEXICON_DIR"]
    import corpus
    import getarasaac
    import lookup
    import tasks
    import wordpack
    import wordstore
    corpus.CORPUS_DIR = wordpack.CORPUS_DIR = str(tmp / "corpus")
    wordstore.WORDS_DIR = str(tmp / "words")
    lookup.DICT_DIR = str(tmp / "dict")
    getarasaac.ARASAAC_DIR = str(tmp / "arasaac")
    tasks.STORE = str(tmp / "config" / "tasks")
    # the translators' mt/ (a machine's reading, the reading help's translation): the tree's root/mt
    import cardkit_harness
    cardkit_harness.point_mt(tmp)


def build(tmp):
    import corpus
    import words_fixture
    import wordpack
    point(tmp)
    root = tmp / "root"
    (root / "youtube").mkdir(parents=True)
    (root / "books").mkdir()
    os.symlink(str(REPO / "lib"), str(root / "lib"))
    os.symlink(str(REPO / "youtube" / "lib"), str(root / "youtube" / "lib"))
    for d in ("library", "exercises", "anki", "dict", "words", "config"):
        (tmp / d).mkdir(exist_ok=True)
    # the sentences first, then the packs: a pack is "behind" a corpus whose file is newer than it by more
    # than two seconds (lib/wordjobs.py SLACK), which a loaded computer can take between the two
    for code in ("it", "ja", "ca", "tr"):
        c = corpus.create(corpus.path_for(code, "en"))
        c.execute("INSERT OR REPLACE INTO meta VALUES ('pairs', '12')")
        if code in ("ca", "tr"):
            # thin: 600 forms of one sentence each, every rank a tie (lib/getfreq.py thin)
            c.executemany("INSERT INTO df (word, n) VALUES (?, 1)", [("w%d" % i,) for i in range(600)])
        c.commit()
        c.close()
    # the Italian dictionary of before a0.8.0: no example table; older than the pack, which read it
    import lookup
    d = lookup.create(lookup.path_for("it"))
    d.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (1, 'cane', 'noun', 'dog')")
    d.execute("INSERT INTO form (form, entry_id) VALUES ('cane', 1)")
    d.execute("INSERT INTO meta VALUES ('built', '2026-11-20')")
    d.execute("DROP TABLE example")
    d.commit()
    d.close()
    it = words_fixture.italian(wordpack.path_for("it", "en"))
    it.execute("INSERT OR REPLACE INTO meta VALUES ('dict_built', '2026-11-20')")
    # every human translation of a gloss sentence (the pack's `alt`): a second Italian one for the sofa
    it.execute("INSERT INTO alt VALUES (?, ?)", ("The dog sleeps on the red sofa.", "Il cane dorme sul divano rosso."))
    it.execute("INSERT INTO alt VALUES (?, ?)", ("The dog sleeps on the red sofa.", "Sul divano rosso dorme il cane."))
    it.commit()
    it.close()
    # a Persian dictionary of six words, with their sounds: the sentence's transliteration comes from it
    d = lookup.create(lookup.path_for("fa"))
    for eid, (head, sound) in enumerate((("سگ", "sag"), ("من", "man"), ("در", "dar"), ("خانه", "xāne"),
                                         ("خواب", "xāb"), ("است", "ast"), ("این", "in"), ("کار", "kār"),
                                         ("را", "rā"), ("امروز", "emruz")), 1):
        d.execute("INSERT INTO entry (id, headword, pos, sense, translit) VALUES (?,?,?,?,?)",
                  (eid, head, "noun", "a word", sound))
        d.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, eid))
    d.execute("INSERT INTO meta VALUES ('built', '2026-12-01')")
    d.commit()
    d.close()
    c = words_fixture.persian(wordpack.path_for("fa", "en"))
    for k, v in (("corpus_built", "2026-11-01"),):
        c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, v))
    c.commit()
    c.close()
    pics = tmp / "arasaac" / "pictograms"
    pics.mkdir(parents=True)
    for pid in (2317, 2400):
        (pics / ("%d.png" % pid)).write_bytes(PNG)
    print(json.dumps({"pack": wordpack.path_for("it", "en")}))


AFTER_BUILD = None
KEPT = []                                       # sockets kept until this process ends


def no_disk_wait():
    """Parseh asks the disk to have a file (os.fsync) at every write, and a press on a page is answered only then.  The
    tree here is thrown away at the end, so nothing is gained by the wait, and where the tree is on a busy disk (a
    computer without /dev/shm, a TMPDIR too long for a socket's path) it was most of what a suite waited for: 1 to
    4 s a press, and once more than the 5 s a wait of tests/words_door.mjs has (a0.8.8).  That each
    file is asked of the disk before it is put in place is asserted by tests/test_wordstore.py (OnTheDisk).  Only this
    process: Parseh itself has no switch for it."""
    os.fsync = lambda fd: None


def serve_it(tmp, port):
    no_disk_wait()
    point(tmp)
    import wordpack
    import words_fixture

    # the builder's stand-in: four steps a second apart, then the fixture's Japanese pack
    def build_pack(code, gloss, say=print, progress=None, cancel=None, missing=None, sentence_model=None):
        for k in range(4):
            if cancel and cancel():
                raise RuntimeError("cancelled")
            say("Reading the sentences (%d of 4)" % (k + 1))
            if progress:
                progress(k, 4)
            time.sleep(1)
        import corpus
        path = wordpack.path_for(code, gloss)
        c = {"it": words_fixture.italian, "fa": words_fixture.persian, "ca": words_fixture.italian,
             "tr": words_fixture.italian}.get(code, words_fixture.japanese)(path)
        if code in ("ca", "tr"):
            c.execute("UPDATE meta SET value = ? WHERE key = 'lang'", (code,))
        import lookup
        c.execute("INSERT OR REPLACE INTO meta VALUES ('dict_built', ?)",
                  ((lookup.about(code) or {}).get("built", "") if os.path.isfile(lookup.path_for(code)) else "",))
        c.execute("INSERT OR REPLACE INTO meta VALUES ('corpus_built', ?)",
                  ((corpus.about(code, gloss) or {}).get("built", ""),))
        # the basic-concept check a real build writes (wordpack.core_check, C8; its numbers are the
        # unit tests' business): what the pair's page shows of it
        c.execute("INSERT OR REPLACE INTO meta VALUES ('core', ?)", (json.dumps({
            "list": "the Swadesh list (207 basic concepts)", "source": "Wiktionary, Appendix:English Swadesh list",
            "licence": "CC BY-SA 4.0", "levels": 2, "concepts": 207, "covered": 151, "seeded": 1, "moved": 40,
            "missing": [
                {"n": 86, "concept": "guts", "status": "seeded", "word": "interiora"},
                {"n": 56, "concept": "leaf", "status": "deeper", "word": "foglia", "level": 3}]}),))
        c.commit()
        c.close()
        # a harness built on this one writes what a real build would record (tests/words_bridge_harness.py: meta
        # `bridge` and `check`)
        if AFTER_BUILD:
            AFTER_BUILD(path, code, gloss, missing or {})
        return path
    wordpack.build = build_pack

    # KAIKKI'S STAND-IN: Catalan's and Italian's extracts (with an example each); Turkish's request is
    # dropped unanswered, as a network that is not there.  The frequency list's address refuses at once
    import getdict
    import getfreq
    import http.server
    import socket
    import threading
    extracts = {
        "Catalan": [{"word": "gos", "pos": "noun", "lang_code": "ca", "senses": [
            {"glosses": ["dog"], "examples": [{"text": "El gos dorm.", "english": "The dog sleeps."}]}]}],
        "Italian": [{"word": "cane", "pos": "noun", "lang_code": "it", "senses": [
            {"glosses": ["dog"], "examples": [{"text": "Il cane dorme.", "english": "The dog sleeps."}]}]}]}

    class Kaikki(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_a):
            pass

        def do_GET(self):
            name = self.path.strip("/").split("/")[0]
            if name not in extracts:
                self.connection.shutdown(socket.SHUT_RDWR)        # nothing answers
                return
            time.sleep(1)                                          # a second's download: the page follows it
            body = "".join(json.dumps(r) + "\n" for r in extracts[name]).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        do_HEAD = do_GET
    kaikki = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Kaikki)
    threading.Thread(target=kaikki.serve_forever, daemon=True).start()
    getdict.URL = "http://127.0.0.1:%d/%%s/kaikki.org-dictionary-%%s.jsonl" % kaikki.server_address[1]
    # -- unless a harness built on this one (tests/words_levels_harness.py) pointed it at its own list first
    if getfreq.BASE.startswith("https://"):
        refused = socket.socket()
        refused.bind(("127.0.0.1", 0))
        getfreq.BASE = "http://127.0.0.1:%d/" % refused.getsockname()[1]
        KEPT.append(refused)                # bound and never listened on: nobody else can take it and answer

    import serve
    # what getting a corpus would cost, said without the network
    plan = serve.reading_plan

    def no_network(kind, key, fresh=False):
        if kind == "corpus":
            # (and of it, the sentences nobody translated: getcorpus.plan's `solo`, said apart)
            return {"download": 12 * 1048576, "kept": 30 * 1048576, "disk_peak": 40 * 1048576,
                    "solo": 3 * 1048576, "solo_measured": False}
        return plan(kind, key, fresh)
    serve.reading_plan = no_network

    # a corpus fetched again: lib/getcorpus.py's stand-in, a second's work, then the file with a new stamp.  MADE HERE,
    # before the server answers, and only copied and moved into place by the job (a0.8.8): corpus.create asks the disk
    # sixteen times (a commit a statement, inside SQLite: a no-op os.fsync does not spare them), on a busy disk of 1 to 4 s
    # each more than any wait of a suite; and written in its place the file was locked while the page asked
    import sqlite3
    import corpus
    ready = str(Path(tmp) / "corpus-got-again.db")
    if os.path.exists(ready):                           # a server started again over the same tree
        os.unlink(ready)
    c = sqlite3.connect(ready)
    c.execute("PRAGMA synchronous=OFF")                 # (thrown away at the end)
    c.executescript(corpus.SCHEMA)
    c.execute("INSERT OR REPLACE INTO meta VALUES ('built', '2026-12-09')")
    c.execute("INSERT OR REPLACE INTO meta VALUES ('pairs', '12')")
    c.commit()
    c.close()

    class FakeCorpus:
        @staticmethod
        def build(code, gloss="en", keep=False, say=print, progress=None, cancel=None):
            say("downloading")
            if progress:
                progress(1, 2)
            time.sleep(1)
            path = corpus.path_for(code, gloss)
            shutil.copyfile(ready, path + ".part")
            os.replace(path + ".part", path)
    module = serve._reading_module
    serve._reading_module = lambda kind, *a, **k: FakeCorpus if kind == "corpus" else module(kind, *a, **k)
    # THE DAY IN AN EXERCISE'S DRAW, fixed: wordstore.next seeds wordgen.make by the word, the day and the answers
    # behind it, so a suite that looks for a form (words_door.mjs drawn()) would find it after more or fewer tries,
    # or not at all, by the date it runs on.  Only the seed's day is fixed; every clock of the store stays real
    import re
    import wordgen
    real_make = wordgen.make

    def make(*a, **k):
        if isinstance(k.get("seed"), str):
            k["seed"] = re.sub(r"\|\d{4}-\d{2}-\d{2}\|", "|" + SEED_DAY + "|", k["seed"])
        return real_make(*a, **k)
    wordgen.make = make
    import cardkit_harness
    cardkit_harness.serve_it(tmp, port, True, "tray")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "build":
        build(Path(sys.argv[2]))
    elif len(sys.argv) >= 4 and sys.argv[1] == "serve":
        serve_it(Path(sys.argv[2]), int(sys.argv[3]))
    else:
        sys.exit(__doc__)
