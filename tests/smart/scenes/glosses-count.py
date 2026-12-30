# SPDX-License-Identifier: GPL-3.0-or-later
"""How common each meaning is, counted (lib/glosscount.py): Turkish with a small dictionary and the sentences of
tests/test_glosscorpus.py, German with a dictionary and no sentences.  The count is the real one (glosscorpus.compile),
in this process, over 9 chunks of 37 pairs; each step it says takes four seconds of the clock.  Its reading with other
processes, stopped and gone on with: tests/test_glosscorpus_processes.py."""
import time
import types

from scene import scene

PAGE = "/settings/reading-help/"
SECONDS = 4


def dictionary(tree, code, *entries):
    import lookup
    (tree / "dict").mkdir(parents=True, exist_ok=True)
    c = lookup.create(str(tree / "dict" / (code + ".db")))
    for i, (head, pos, sense) in enumerate(entries, 1):
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (i, head, pos, sense))
        c.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, i))
    c.executemany("INSERT INTO meta VALUES (?,?)", [("licence", "CC BY-SA 4.0"), ("built", "2026-01-02"), ("entries", str(len(entries))),
                                                    ("source", "Wiktionary, extracted by kaikki.org (wiktextract)")])
    c.commit()
    c.close()


def sentences(tree, name, pairs):
    import corpus
    c = corpus.create(str(tree / "corpus" / (name + ".db")))
    c.executemany("INSERT INTO pair (id, src, dst) VALUES (?,?,?)", [(i, *p) for i, p in enumerate(pairs, 1)])
    c.commit()
    c.close()


def small_count():
    """The real count at the size of a small collection, in this process, its steps on the clock."""
    import glosscorpus
    import test_glosscorpus as small
    glosscorpus.CHUNK, glosscorpus.MIN_PAIRS = 37, 50
    glosscorpus.units_of = small.units
    glosscorpus.named_of = lambda _code, _gloss, text: {"mox": ["brain", "marrow"], "fen": ["to go"]}.get(text, [])
    real = glosscorpus.compile

    def slow(code, gloss, say=None, **k):
        def told(*step):
            say(*step)
            time.sleep(SECONDS)
        return real(code, gloss, say=told, workers=1, **k)
    glosscorpus.compile = slow


def trees(s):
    import test_glosscorpus
    dictionary(s.tree, "tr", ("mox", "noun", "brain, marrow"), ("fen", "verb", "to go"))
    dictionary(s.tree, "de", ("Haus", "noun", "house"))
    sentences(s.tree, "tr-en", test_glosscorpus.pairs())


@scene("glosses-count/a computer")
def computer(s):
    s.door()
    trees(s)
    small_count()
    s.opens(PAGE)


def counted(s):
    import glosscount
    import tasks
    tid = glosscount.start("tr", "en")
    while tasks.get(tid)["state"] in ("running", "waiting"):
        time.sleep(1)


@scene("glosses-count/a device let in")
def device(s):
    """The same computer, counted, asked by another device on the Wi-Fi that was let in (its cookie: t.notes.token)."""
    import network
    computer.fn(s)
    counted(s)
    s.note("token", network.remember("Tablet", "192.168.1.20"))
    handler = s.doors.serve.Handler
    s.doors.serve = types.SimpleNamespace(Handler=lambda wire, _who, server: handler(wire, ("192.168.1.20", 50000), server))


@scene("glosses-count/the app")
def app(s):
    s.door(app=True)
    trees(s)
    s.opens("/m/settings/reading/")
