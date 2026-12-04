#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The toolbox tests/words_door.mjs drives: the REAL hub (serve.main, through
tests/cardkit_harness.py's serve_it, which points every store of config/ at the
tree) over an empty shelf, with what the Words door is driven on:

  * an ITALIAN-ENGLISH PRACTICE PACK, tests/words_fixture.py's (animals and food,
    a word split by translation, a pivoted sentence), and a corpus file for the
    pair, so the pair's page has its sentences and its pack;
  * a PERSIAN-ENGLISH PACK with no corpus beside it (a device may hold the pack
    alone): right to left, a word with the zero-width non-joiner.  It was FETCHED
    from a paired computer, "the office" (a stand-in partner: its last answer is
    put in syncjobs' cache, nothing is called), which has since fetched its
    sentences again -- so the pack is behind, and "Fetch it again" fits;
  * "the office" also has German-English sentences (200,000 pairs, no pack):
    "Build it on another computer…" says the pack's size from them, and the room;
  * "Rebuild" of a corpus (the reading help's own route) runs a stand-in for
    lib/getcorpus.py that writes the corpus a second later: no network;
  * a PERSIAN DICTIONARY of ten words with their sounds, which the target sentence's
    transliteration line is made from; a second human translation of one Italian
    gloss sentence in the Italian pack's `alt`;
  * two ARASAAC pictures (2317 and 2400) in the tree's own arasaac/;
  * German-English with nothing: "Get them" says the size first.  What it would
    cost is answered here, never asked of the network;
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


OFFICE = "0ff1ce0ff1ce0ff1ce0ff1ce0ff1ce00"      # the stand-in partner's install id


def point(tmp):
    """Every store of the door's at the tree."""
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
    for code in ("it", "ja"):
        c = corpus.create(corpus.path_for(code, "en"))
        c.execute("INSERT OR REPLACE INTO meta VALUES ('pairs', '12')")
        c.commit()
        c.close()
    it = words_fixture.italian(wordpack.path_for("it", "en"))
    # every human translation of a gloss sentence (the pack's `alt`): a second Italian one for the sofa
    it.execute("INSERT INTO alt VALUES (?, ?)", ("The dog sleeps on the red sofa.", "Il cane dorme sul divano rosso."))
    it.execute("INSERT INTO alt VALUES (?, ?)", ("The dog sleeps on the red sofa.", "Sul divano rosso dorme il cane."))
    it.commit()
    it.close()
    # a Persian dictionary of six words, with their sounds: the sentence's transliteration comes from it
    import lookup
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
    for k, v in (("corpus_built", "2026-11-01"), ("fetched_from", "the office"), ("fetched_from_id", OFFICE),
                 ("made_at", "1000"), ("fetched_at", "2026-11-02 10:00")):
        c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, v))
    c.commit()
    c.close()
    pics = tmp / "arasaac" / "pictograms"
    pics.mkdir(parents=True)
    for pid in (2317, 2400):
        (pics / ("%d.png" % pid)).write_bytes(PNG)
    print(json.dumps({"pack": wordpack.path_for("it", "en")}))


def serve_it(tmp, port):
    point(tmp)
    import wordpack
    import words_fixture

    # the builder's stand-in: four steps a second apart, then the fixture's Japanese pack
    def build_pack(code, gloss, say=print, progress=None, cancel=None):
        for k in range(4):
            if cancel and cancel():
                raise RuntimeError("cancelled")
            say("Reading the sentences (%d of 4)" % (k + 1))
            if progress:
                progress(k, 4)
            time.sleep(1)
        import corpus
        path = wordpack.path_for(code, gloss)
        c = {"it": words_fixture.italian, "fa": words_fixture.persian}.get(code, words_fixture.japanese)(path)
        c.execute("INSERT OR REPLACE INTO meta VALUES ('corpus_built', ?)",
                  ((corpus.about(code, gloss) or {}).get("built", ""),))
        # the basic-concept check a real build writes (wordpack.core_check, C8; its numbers are the
        # unit tests' business): what the pair's page shows of it
        c.execute("INSERT OR REPLACE INTO meta VALUES ('core', ?)", (json.dumps({
            "list": "the Swadesh list (207 basic concepts)", "source": "Wiktionary, Appendix:English Swadesh list",
            "licence": "CC BY-SA 4.0", "levels": 2, "concepts": 207, "covered": 151, "seeded": 1, "missing": [
                {"n": 86, "concept": "guts", "status": "seeded", "word": "interiora"},
                {"n": 56, "concept": "leaf", "status": "deeper", "word": "foglia", "level": 3}]}),))
        c.commit()
        c.close()
        return path
    wordpack.build = build_pack

    # the paired computer "the office": what it last said, in the cache a device reads (never a call)
    import syncjobs
    syncjobs._partners = lambda: [{"id": OFFICE, "name": "the office", "reachable": True}]
    syncjobs._CAPS[OFFICE] = {"at": time.time() + 10 ** 9, "name": "the office", "caps": {
        "accepts": True, "word_corpora": ["de-en", "fa-en"],
        "word_packs": {"fa-en": {"corpus_built": "2026-12-09", "dict_built": "", "pairs": "8464", "pack": None},
                       "de-en": {"corpus_built": "2026-12-01", "dict_built": "", "pairs": "200000", "pack": None}}}}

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

    # a corpus fetched again: lib/getcorpus.py's stand-in, a second's work, then the file with a new stamp
    class FakeCorpus:
        @staticmethod
        def build(code, gloss="en", keep=False, say=print, progress=None, cancel=None):
            import corpus
            say("downloading")
            if progress:
                progress(1, 2)
            time.sleep(1)
            c = corpus.create(corpus.path_for(code, gloss))
            c.execute("INSERT OR REPLACE INTO meta VALUES ('built', '2026-12-09')")
            c.execute("INSERT OR REPLACE INTO meta VALUES ('pairs', '12')")
            c.commit()
            c.close()
    module = serve._reading_module
    serve._reading_module = lambda kind, *a, **k: FakeCorpus if kind == "corpus" else module(kind, *a, **k)
    import cardkit_harness
    cardkit_harness.serve_it(tmp, port, True, "tray")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "build":
        build(Path(sys.argv[2]))
    elif len(sys.argv) >= 4 and sys.argv[1] == "serve":
        serve_it(Path(sys.argv[2]), int(sys.argv[3]))
    else:
        sys.exit(__doc__)
