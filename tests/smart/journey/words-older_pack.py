# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT WAS LEARNED ON a0.8.10 OUTLIVES ITS PACK (journey/words-older_pack.mjs starts it).  Internal: under tests/.

    python3 tests/smart/journey/words-older_pack.py <tree>

a0.8.10's own lib/, taken from the tag, builds Italian glossed in English with a book and two videos on its shelf, has a
word studied, another put in a set of the learner's own and a sentence of the book reported, and builds a second pack with
neither word.  Then this lib/, on the same folders: the pack is built again from sentences that no longer have the words;
the book gets a chunk before the one reported; and a0.8.10's second pack is installed over the one made here, as a fetched
one is.  Each step is a Python of its own.  Said on the last line, as JSON: [{name, ok, seen}, ...]; in a checkout with no
such tag it is said and not tried."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest import mock

HERE, TREE = Path(__file__).resolve().parents[1], Path(sys.argv[1])
ROOT = str(HERE.parents[1])
sys.path.insert(0, str(HERE))
import door                                                    # noqa: E402
door.paths()
import corpus                                                  # noqa: E402
import lookup                                                  # noqa: E402
import test_wordpack as TP                                     # noqa: E402
import words_shelf_fixture as SF                               # noqa: E402

BASE_TAG = "a0.8.10"
HEAD = r"""
import json, os, shutil, sqlite3, sys
from datetime import datetime, timezone, timedelta
lib, root = sys.argv[1:3]
sys.path[:0] = [lib, os.path.join(os.path.dirname(lib), "markdown", "lib"), os.path.join(os.path.dirname(lib), "youtube", "lib")]
import books, corpus, lookup, wordpack, wordstore, wordjobs, ytpages, getarasaac, getsyn, getsentmodel, getanalysis, writtensource
at = lambda *p: os.path.join(root, *p)
corpus.CORPUS_DIR = wordpack.CORPUS_DIR = at("corpus")
lookup.DICT_DIR, getarasaac.ARASAAC_DIR, getsyn.MT_DIR = at("dict"), at("arasaac"), at("mt")
books.BOOKS_DIR, ytpages.VIDEOS, wordstore.WORDS_DIR = at("books"), at("videos"), at("words")
getsentmodel.FOLDER, getanalysis.FOLDER, writtensource.SHIPPED = at("none"), at("none"), at("written")
T0 = datetime(2026, 12, 20, 9, tzinfo=timezone.utc)
PACK = wordpack.path_for("it", "en")
build = lambda: wordpack.build("it", "en", say=lambda *a: None, sentence_model=False)
def rows(word):
    with sqlite3.connect(PACK) as c:
        return c.execute("SELECT COUNT(*) FROM sent WHERE key = ? AND source != 3", (word,)).fetchone()[0]
"""
THEN = HEAD + r"""
build()
r = wordstore.next("it", "en", {"word": "gatto"}, T0)
wordstore.answer("it", "en", "gatto", {"form": r["post"]["form"], "result": "right", "ref": r["post"]["ref"],
                                       "trans": r["post"]["trans"]}, T0, reps=r["post"]["reps"])
sid = wordstore.make_set("it", "en", "I miei", T0)["id"]
wordstore.put_in_set("it", "en", sid, "cane", now=T0)
wordstore.block("it", "en", "chunk:cane-gatto:1", "Il ____ della nonna dorme vicino al fuoco.", T0)
shutil.copy(PACK, at("old.db"))
shutil.copy(at("less.db"), corpus.path_for("it", "en"))
shutil.move(books.BOOKS_DIR, at("put-aside")); os.makedirs(books.BOOKS_DIR)
shutil.move(ytpages.VIDEOS, at("put-aside-2")); os.makedirs(ytpages.VIDEOS)
build()
print(json.dumps({"lacks": [rows("gatto"), rows("cane")], "tables": sorted(x for (x,) in sqlite3.connect(PACK).execute("SELECT name FROM sqlite_master WHERE type = 'table'"))}))
shutil.move(PACK, at("fetched.db")); shutil.copy(at("old.db"), PACK)
for a, b in (("put-aside", books.BOOKS_DIR), ("put-aside-2", ytpages.VIDEOS)):
    os.rmdir(b); shutil.move(at(a), b)
"""
NOW = HEAD + r"""
import wordown
out = {}
def seen(name):
    c = wordstore._open_pack("it", "en")
    r = wordstore.next("it", "en", {"word": "gatto"}, T0 + timedelta(days=60))
    now = wordstore._blocked_now(c, wordstore.pair_dir("it", "en"))
    out[name] = {"rows": [rows("gatto"), rows("cane")], "asked": r["state"], "due": r.get("counts", {}).get("due"),
                 "away": sorted(s for ref, s in c.execute("SELECT ref, src FROM sent WHERE source = 3") if ref in now)}
    c.close()
build()
seen("built again")
wordown.refresh("it", "en")
p = at("books", "italian", "cane-gatto", "ch1.tex")
text = open(p, encoding="utf-8").read()
text = text.replace("\\ch{}{Il cane", "\\ch{}{Il gatto nero entra dalla porta.}{}{}{The black cat comes in by the door.}\n\\ch{}{Il cane", 1)
open(p, "w", encoding="utf-8").write(text)
wordown.refresh("it", "en")
seen("a chunk before it")
wordjobs.install(at("fetched.db"), "it", "en", built_on="another", built_by="x", made_at=1)
wordown.refresh("it", "en")
seen("fetched")
print(json.dumps(out))
"""


def run(script, lib, data):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, "-I", "-c", script, lib, data], env=env, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("a step stopped:\n%s" % p.stderr[-2500:])
    return json.loads(p.stdout.strip().splitlines()[-1])


def main():
    if subprocess.run(["git", "-C", ROOT, "rev-parse", "-q", "--verify", BASE_TAG + "^{commit}"], capture_output=True).returncode:
        print("not tried: this checkout has no tag %s" % BASE_TAG)
        return []
    then, data = TREE / "then", TREE / "data"
    for d in (then, *(data / x for x in ("corpus", "dict", "arasaac", "mt", "books", "videos", "words", "written"))):
        d.mkdir(parents=True)
    arch = subprocess.run(["git", "-C", ROOT, "archive", BASE_TAG, "lib", "youtube", "markdown", "VERSION"], check=True, stdout=subprocess.PIPE).stdout
    subprocess.run(["tar", "-x", "-C", str(then)], input=arch, check=True)
    SF.shelf(str(data / "books"), str(data / "videos"))
    pairs, entries = SF.corpus_and_dict()
    with mock.patch.object(corpus, "CORPUS_DIR", str(data / "corpus")), mock.patch.object(lookup, "DICT_DIR", str(data / "dict")):
        TP.make_dict(lookup.path_for("it"), entries)
        here = corpus.path_for("it", "en")
        TP.make_corpus(here, "it", [x for x in pairs if "gatt" not in x[0].lower() and "can" not in x[0].lower()])
        shutil.move(here, data / "less.db")
        TP.make_corpus(here, "it", pairs)
    was = run(THEN, str(then / "lib"), str(data))
    now = run(NOW, os.path.join(ROOT, "lib"), str(data))
    fire = SF.BOOK_CHUNKS[1][0]
    said = [("a0.8.10's second pack has neither word, and no table made since", was["lacks"] == [0, 0] and not {"variant", "phrase"} & set(was["tables"]), was)]
    for step, name in (("built again", "the pack built again here"), ("fetched", "a0.8.10's pack installed over it")):
        got = now[step]
        said += [("%s has the word studied and the one put in a set" % name, all(got["rows"]), got),
                 ("%s asks the word studied" % name, got["asked"] == "ok", got)]
    said.append(("the sentence reported on a0.8.10 stays away when a chunk comes before it, and no other goes",
                 now["a chunk before it"]["away"] == [fire] and now["fetched"]["away"] == [fire], now))
    return [{"name": n, "ok": bool(ok), "seen": None if ok else repr(seen)[:1500]} for n, ok, seen in said]


print("\n" + json.dumps(main(), ensure_ascii=False))
