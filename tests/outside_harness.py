#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The toolbox tests/words_outside.mjs drives: the REAL hub (tests/words_harness.py's
tree, served through tests/cardkit_harness.py's serve_it) whose Spanish-English
sentences are FETCHED FROM THE PAGE, by the real lib/getcorpus.py and lib/outside/,
from a LOCAL FAKE SERVER started here (never the network):

  * Tatoeba's three exports for Spanish-English (twelve pairs; horno's one is two
    words long, too short to use) -- getcorpus.BASE pointed at the fake server,
    their sizes put in MEASURED so the plan asks nothing;
  * the stories' three archives (lib/outside/storybooks.py), with a Spanish story
    of three pages and its English text, their content digests put in REPOS;
  * Common Voice's Spanish sentences point at the fake server too, which has
    none: they "could not be had", and the page says so (and later a file of
    the right size that is not the one written for: not used, and said);
  * CoVoST as on a computer with pyarrow, or, while <tmp>/no-pyarrow exists,
    without it (the library's import refused, the module's own reason);
  * Global Voices is offered as on any computer, and the test leaves it out on
    the page, so it is never asked for (its address is not the fake server's:
    asked, it would be refused and said in the log);
  * a Spanish dictionary (horno in the topic "cooking"), the frequency list never
    fetched (getfreq.pack_plan says "here").

The practice pack is built by the real lib/wordpack.py, from the page.

    python3 tests/outside_harness.py build <tmp>
    python3 tests/outside_harness.py serve <tmp> <port>

Never touches the checkout's words/, corpus/, dict/ or config/.
"""
import bz2
import functools
import http.server
import io
import sys
import tarfile
import threading
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for folder in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(REPO / folder))

D = [(1, "el", "article", "the", ["la", "los", "las"]), (2, "ser", "verb", "to be", ["es", "son"]),
     (3, "horno", "noun", "oven", []), (4, "abuela", "noun", "grandmother", []),
     (5, "viejo", "adj", "old", ["vieja"]), (6, "muy", "adv", "very", []), (7, "caliente", "adj", "hot", []),
     (8, "ahora", "adv", "now", []), (9, "poner", "verb", "to put", ["pongo"]), (10, "pastel", "noun", "cake", []),
     (11, "en", "prep", "in", []), (12, "de", "prep", "of", ["del"]), (13, "y", "conj", "and", []),
     (14, "listo", "adj", "ready", ["lista"]), (15, "este", "pron", "this", ["esta"]),
     (16, "perro", "noun", "dog", []), (17, "grande", "adj", "big", []), (18, "gato", "noun", "cat", []),
     (19, "jardín", "noun", "garden", []), (20, "casa", "noun", "house", []), (21, "estar", "verb", "to be", ["está"])]
PAIRS = [("¡El horno!", "The oven!"),
         ("El perro es muy viejo.", "The dog is very old."), ("La abuela es muy vieja ahora.", "Grandmother is very old now."),
         ("El pastel está listo ahora.", "The cake is ready now."), ("Este pastel es muy grande.", "This cake is very big."),
         ("El gato está en el jardín.", "The cat is in the garden."), ("La casa de la abuela es grande.", "Grandmother's house is big."),
         ("El perro de la abuela está en la casa.", "Grandmother's dog is in the house."),
         ("El gato es muy grande y viejo.", "The cat is very big and old."), ("La casa está caliente ahora.", "The house is hot now."),
         ("Pongo el pastel en la casa.", "I put the cake in the house."), ("Este jardín es muy grande.", "This garden is very big.")]
# the story: three pages, one sentence each, in Spanish (global-asp) and English (sbc-source)
STORY_ES = """# El horno

* License: [CC-BY]
* Text: Ana Pérez
* Illustration: Bo Li
* Translation: Cy Ruiz
* Language: es

##
El horno de la abuela es viejo.

##
Pongo el pastel en el horno ahora.

##
El horno está caliente y el pastel está listo.
"""
STORY_EN = """# The oven

* License: [CC-BY]
* Text: Ana Pérez
* Illustration: Bo Li
* Language: en

##
Grandmother's oven is old.

##
I put the cake in the oven now.

##
The oven is hot and the cake is ready.
"""
OTHER_EN = "# Another\n\n* License: [CC-BY]\n* Text: Di\n\n##\nA dog runs to the house.\n"


def bz(lines):
    return bz2.compress(("".join(l + "\n" for l in lines)).encode("utf-8"))


def archive(repo, commit, files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for path, text in files:
            data = text.encode("utf-8")
            info = tarfile.TarInfo("%s-%s/%s" % (repo.split("/")[1], commit, path))
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


STORY_FILES = {"global-asp": [("es/0001_el-horno.md", STORY_ES)],
               "sbc-source": [("en/0001_the-oven.md", STORY_EN)],
               "asp-source": [("en/0002_another.md", OTHER_EN)]}


def build(tmp):
    import words_harness
    words_harness.build(tmp)
    words_harness.point(tmp)
    import lookup
    d = lookup.create(lookup.path_for("es"))
    for eid, head, pos, sense, forms in D:
        d.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, pos, sense))
        for f in [head] + forms:
            d.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (f, eid))
    d.execute("INSERT INTO topic VALUES (3, 0, 'cooking')")
    d.executemany("INSERT INTO meta VALUES (?,?)", [("licence", "CC BY-SA 4.0"), ("built", "2026-12-01")])
    d.commit()
    d.close()
    fake = tmp / "fake"
    (fake / "tatoeba" / "spa").mkdir(parents=True)
    (fake / "tatoeba" / "eng").mkdir()
    (fake / "stories").mkdir()
    det = "\t%s\t2020-01-01\t2020-01-01"
    (fake / "tatoeba" / "spa" / "spa-eng_links.tsv.bz2").write_bytes(
        bz(["%d\t%d" % (1 + i, 101 + i) for i in range(len(PAIRS))]))
    (fake / "tatoeba" / "spa" / "spa_sentences_detailed.tsv.bz2").write_bytes(
        bz(["%d\tspa\t%s" % (1 + i, s) + det % "ann" for i, (s, _d) in enumerate(PAIRS)]))
    (fake / "tatoeba" / "eng" / "eng_sentences_detailed.tsv.bz2").write_bytes(
        bz(["%d\teng\t%s" % (101 + i, t) + det % "bob" for i, (_s, t) in enumerate(PAIRS)]))


def fake_files(tmp):
    """The stories' archives, written into the fake server's folder -> {repo: content digest}."""
    from outside import storybooks
    digests = {}
    for repo, files in STORY_FILES.items():
        slug, commit, _d = storybooks.REPOS[repo]
        (tmp / "fake" / "stories" / ("%s.tar.gz" % repo)).write_bytes(archive(slug, commit, files))
        digests[repo] = storybooks.content_digest([(p, t.encode("utf-8")) for p, t in files])
    return digests


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stdout.write("fake: %s\n" % (fmt % args))
        sys.stdout.flush()


def fake_server(root):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(root)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return "http://127.0.0.1:%d" % srv.server_address[1]


def serve_it(tmp, port):
    import words_harness
    words_harness.point(tmp)
    digests = fake_files(tmp)
    base = fake_server(tmp / "fake")
    import getcorpus
    getcorpus.BASE = base + "/tatoeba"
    getcorpus.USER_LANGUAGES = base + "/tatoeba/user_languages.tar.bz2"      # none: no author is called native
    dl = sum(p.stat().st_size for p in (tmp / "fake" / "tatoeba").rglob("*.bz2"))
    getcorpus.MEASURED[("es", "en")] = (dl, 60_000)
    getcorpus.SOLO_MEASURED[("es", "en")] = 4_000
    from outside import commonvoice, storybooks
    for repo, digest in digests.items():
        slug, commit, _d = storybooks.REPOS[repo]
        storybooks.REPOS[repo] = (slug, commit, digest)
    storybooks.archive_url = lambda repo: "%s/stories/%s.tar.gz" % (base, repo)
    commonvoice.file_url = lambda code: "%s/commonvoice/%s.txt" % (base, code)
    # CoVoST as offered on a computer that has pyarrow (this suite's Python may not): only its place on a
    # Persian pair's page is looked at, never fetched (the address check below refuses any).  While the file
    # <tmp>/no-pyarrow exists, as on a computer without the library: the reason its own module gives
    from outside import covost
    import builtins
    real_import = builtins.__import__

    def no_arrow(name, *a, **k):
        if name.startswith("pyarrow"):
            raise ImportError(name)
        return real_import(name, *a, **k)
    builtins.__import__ = no_arrow                  # once, here, before any thread serves: the module's own reason
    try:
        without = covost.available()
    finally:
        builtins.__import__ = real_import
    assert not without[0], without
    covost.available = lambda: without if (tmp / "no-pyarrow").exists() else (True, "")
    import getfreq

    def no_list(code, gloss):
        return {"freq": False, "why": "here", "plan": None, "tied": getfreq.tied_share(code, gloss)}
    getfreq.pack_plan = no_list
    # and nothing else is ever asked: any address but the fake server's is refused, and said in the log
    import urllib.request
    real = urllib.request.urlopen

    def local_only(req, *a, **k):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if not url.startswith(base + "/"):
            print("refused: %s" % url, flush=True)
            raise OSError("no network in this test: %s" % url)
        return real(req, *a, **k)
    urllib.request.urlopen = local_only
    print("fake server at %s" % base, flush=True)
    import cardkit_harness
    cardkit_harness.serve_it(tmp, port, True, "tray")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "build":
        build(Path(sys.argv[2]))
    elif len(sys.argv) >= 4 and sys.argv[1] == "serve":
        serve_it(Path(sys.argv[2]), int(sys.argv[3]))
    else:
        sys.exit(__doc__)
