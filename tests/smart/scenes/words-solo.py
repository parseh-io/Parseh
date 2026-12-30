# SPDX-License-Identifier: GPL-3.0-or-later
"""SENTENCES NOBODY TRANSLATED: the Italian pack with forno and riva, whose sentences have no translation; Spanish built by the real builder, horno in three
of them (tests/outside_harness.py's words and pairs).  The Italian sentences are of an older kind, without them.  And A MACHINE'S READING of them, kept in the
pack (lib/wordmachine.py) by the tests' made-up translator."""
import os
import sqlite3
import time
from pathlib import Path

import scene as sc
from scene import scene, shelf

FIXED = str(Path(sc.__file__).resolve().parents[1] / "fixtures" / "translators" / "fixedline.py")
SOLOS = [("El horno de la abuela es viejo.", 8001, "lucia", 5), ("Pongo el pastel en el horno ahora.", 8002, "marco", 3),
         ("El horno está caliente y el pastel está listo.", 8003, "", None)]


@shelf("words-solo")
def tree(tree):
    import corpus
    import lookup
    import outside_harness as H
    import words_fixture as F
    import words_harness
    import wordpack
    words_harness.build(tree)
    words_harness.point(tree)
    it = F.italian(wordpack.path_for("it", "en"), extra=F.solo_words())
    it.execute("INSERT OR REPLACE INTO meta VALUES ('dict_built', '2026-11-20')")
    it.commit()
    it.close()
    older(tree)
    d = lookup.create(lookup.path_for("es"))
    for eid, head, pos, sense, forms in H.D:
        d.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, pos, sense))
        d.executemany("INSERT INTO form (form, entry_id) VALUES (?,?)", [(f, eid) for f in [head] + forms])
    d.execute("INSERT INTO topic VALUES (3, 0, 'cooking')")
    d.executemany("INSERT INTO meta VALUES (?,?)", [("licence", "CC BY-SA 4.0"), ("built", "2026-12-01")])
    d.commit()
    d.close()
    c, df = corpus.create(corpus.path_for("es", "en")), {}
    for i, (src, dst) in enumerate(H.PAIRS):
        pid = c.execute("INSERT INTO pair (src, dst, src_no, dst_no, src_by, dst_by) VALUES (?,?,?,?,?,?)", (src, dst, 9000 + i, 9500 + i, "ann", "bob")).lastrowid
        for w in corpus.words_of("es", src):
            c.execute("INSERT INTO tok (word, pair_id) VALUES (?,?)", (w, pid))
            df[w] = df.get(w, 0) + 1
    c.executemany("INSERT INTO df (word, n) VALUES (?,?)", sorted(df.items()))
    for src, no, by, skill in SOLOS:
        sid = c.execute("INSERT INTO solo (src, ref, src_no, src_by, skill, licence) VALUES (?,?,?,?,?,?)", (src, "solo:%d" % no, no, by, skill, "CC BY 2.0 FR")).lastrowid
        c.executemany("INSERT INTO stok VALUES (?,?)", [(w, sid) for w in dict.fromkeys(corpus.words_of("es", src))])
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", [("pairs", str(len(H.PAIRS))), ("built", "2026-12-01"), ("solo", str(len(SOLOS)))])
    c.commit()
    c.close()
    os.utime(corpus.path_for("es", "en"), (time.time() - 60,) * 2)
    wordpack.build("es", "en", say=lambda *_a, **_k: None)


def older(tree):
    """The Italian sentences as an older Parseh fetched them, before the pack was built."""
    path = str(tree / "corpus" / "it-en.db")
    c = sqlite3.connect(path)
    c.executescript("DROP TABLE IF EXISTS solo; DROP TABLE IF EXISTS stok; DROP TABLE IF EXISTS coll;")
    c.commit()
    c.close()
    os.utime(path, (time.time() - 60,) * 2)


def translator(s, here=True):
    import getmt
    import translators
    import wordmachine
    os.environ["PARSEH_TRANSLATORS"] = FIXED if here else ""
    translators.MT_DIR = getmt.MT_DIR = str(s.tree / "mt")
    getmt.ENGINE_DIR = str(s.tree / "mt" / "engine")
    wordmachine.BATCH = 1


def at(name, path, set_up=None, app=False):
    def go(s):
        W = sc.LOADED["words"]
        W.stand(s, app)
        translator(s, False)
        if set_up:
            set_up(s, W)
        s.opens(path)
    scene("words-solo/" + name, shelf="words-solo")(go)


def study(p, unit, form, **changes):
    """The study page on `unit`, new, as the exercise of that form."""
    other, topic = ("cane", "noun.artifact") if p == "it-en" else ("perro", "cooking")

    def go(s, W):
        W.settings(s, p, **changes)
        for k in range(1, 60):
            later = W.mature(other, k)
            later["state"]["due"] = "2099-01-01T09:00:00+00:00"
            W.put(s, p, other, later)
            r = W.nxt(s, p, topic=topic)
            if r.get("unit") == unit and r.get("form") == form:
                return
        raise AssertionError("%s, type %d: never drawn" % (unit, form))
    return go


P, C = {"direction": "production"}, {"direction": "comprehension"}
at("Italian", "/words/it-en/")
at("Spanish", "/words/es-en/")
for a in (False, True):
    n, it, es = "app/" if a else "", "/words/it-en/study?topic=noun.artifact", "/words/es-en/study?topic=cooking"
    at(n + "forno 1", it, study("it-en", "forno", 1, **P), a)
    at(n + "forno 5", it, study("it-en", "forno", 5, **C), a)
    at(n + "horno 1", es, study("es-en", "horno", 1, **P), a)
    at(n + "horno 5", es, study("es-en", "horno", 5, **C), a)
at("translated only", "/words/it-en/study?topic=noun.artifact", lambda s, W: W.settings(s, "it-en", lowest_source=4, **P))


def device(read):
    """The pack as a device has it from the computer, with a machine's readings in it or not; the device has no translator."""
    def go(s, W):
        import shutil
        import wordjobs
        import wordmachine
        import wordpack
        src = str(s.tree / "sent.db")
        translator(s)
        if read:
            import syncpacks
            was, syncpacks.is_device = syncpacks.is_device, lambda: False
            wordmachine.make("it", "en", say=lambda *_a: None)
            import syncid
            s.note("office", syncid.identity()["name"])
            syncpacks.is_device = was
        shutil.copyfile(wordpack.path_for("it", "en"), src)
        wordjobs.install(src, "it", "en", built_on="the office", built_by="f" * 32, made_at=time.time())
        translator(s, False)
        study("it-en", "forno", 5, **C)(s, W)
    return go




def getting(s, W):
    """A translator and a list of sounds that can be had, each five seconds' download."""
    import serve
    import soundlist
    import translators
    import words_sounds_harness
    translator(s)
    os.environ["PARSEH_FIXEDLINE_ABSENT"] = "1"
    build = soundlist.build

    def sounds(key, say=print, progress=None, cancel=None, **_k):
        say("Getting the list")
        time.sleep(5)
        with open(soundlist._download(key), "w", encoding="utf-8") as fh:
            fh.write(words_sounds_harness.CSV)
        return build(key, say=say)

    def model(a, b, say=print, progress=None, cancel=None):
        say("Getting the translator")
        time.sleep(5)
        os.environ.pop("PARSEH_FIXEDLINE_ABSENT", None)
    soundlist.build = sounds
    translators.get("mozilla").build = model             # the one that is offered
    import getdict
    import getfreq
    import wordspage
    olden = [True]                                          # the dictionary here keeps no examples, till it is got again
    wordspage._has_examples = lambda path: not olden

    def dictionary(code, say=print, progress=None, cancel=None, **_k):
        say("Getting the dictionary")
        time.sleep(5)
        olden.clear()

    def frequency(code, say=print, progress=None, cancel=None, **_k):
        say("Getting the frequency list")
        time.sleep(5)
        with open(getfreq.path_for(code), "w", encoding="utf-8") as fh:
            fh.write("cane 900\ngatto 800\n")
    getdict.build, getfreq.build = dictionary, frequency
    serve.reading_plan = (lambda real: lambda kind, key, fresh=False: {"download": 10 ** 6, "kept": 10 ** 6, "disk_peak": 10 ** 6} if kind in ("sounds", "model", "dict", "freq") else real(kind, key, fresh))(serve.reading_plan)


at("a translator to get", "/words/it-en/", getting)
at("sounds to get", "/words/fa-en/", getting)
at("a translator here", "/words/it-en/", lambda s, W: translator(s))
at("app/no readings", "/words/it-en/", device(False), True)
at("app/readings", "/words/it-en/", device(True), True)
at("a frequency list to get", "/words/it-en/", getting)
at("a dictionary to get again", "/words/it-en/", getting)
