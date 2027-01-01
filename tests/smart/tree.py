# SPDX-License-Identifier: GPL-3.0-or-later
"""EVERY FILE PARSEH KEEPS, IN A FOLDER OF THE TEST'S (a0.8.8).  Internal: under tests/, which no release carries.

point(tree): from here on this process, serve.py and all it imports, reads and writes its shelves, its settings, its
dictionaries and its models under `tree`, and nothing of the checkout's.  The settings are found in lib/ and not listed
(tests/lib/stores.py: a store added to Parseh is pointed the day it is added); the shelves and the folders beside them are here.
Used by the door of a function or page test (door.py) and by the server of a journey (house.py)."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDERS = ("root/books", "root/youtube/videos", "library", "exercises", "anki/inbox", "config", "words", "corpus", "dict",
           "clips", "texts", "lexicon", "tray")


def point(tree):
    import books
    import clips
    import corpus
    import decks
    import dictdoor
    import getarasaac
    import getmt
    import getsyn
    import glosscorpus
    import glosslexicon
    import glossreview
    import latexdraw
    import latexthemes
    import lookup
    import onlinedict
    import serve
    import store
    import stores
    import texmf_fixture
    import texpackages
    import texts
    import toolchild
    import translators
    import wordpack
    import wordstore
    import ytpages
    stores.put_back()                  # (a fork of a process that has a tree already: it gets its own)
    tree = Path(tree)
    for d in FOLDERS:
        (tree / d).mkdir(parents=True, exist_ok=True)
    for name in ("lib", "youtube/lib"):
        link = tree / "root" / name
        if not link.exists():
            link.symlink_to(ROOT / name)
    at = lambda *p: str(tree.joinpath(*p))
    clips.set_dir(tree / "tray")
    for st in {store, serve.studio.store}:
        st.LIB = tree / "library"
        st.set_clips_dir(tree / "tray")
    decks.set_dir(tree / "exercises")
    decks.set_clips_dir(tree / "tray")
    glosscorpus.CORPUS_DIR = corpus.CORPUS_DIR = wordpack.CORPUS_DIR = at("corpus")
    glosscorpus.LEXICON_DIR = glosslexicon.LEXICON_DIR = os.environ["PARSEH_LEXICON_DIR"] = at("lexicon")
    texts.STORE = at("texts")
    glossreview.STORE = at("review")
    dictdoor._AT["root"] = onlinedict._AT["root"] = at("root")  # (before the first request too: a backup reads dictionary/)
    wordstore.WORDS_DIR = at("words")
    lookup.DICT_DIR = at("dict")
    getarasaac.ARASAAC_DIR = at("arasaac")
    translators.MT_DIR = getmt.MT_DIR = getsyn.MT_DIR = at("root", "mt")
    getmt.ENGINE_DIR, getsyn.OUT = at("root", "mt", "engine"), at("root", "mt", "synonyms.en.json")
    latexdraw.DRAWN, texpackages.TREE = at("latex-drawn"), at("texmf")
    texmf_fixture.pretend_got(texpackages, latexthemes)        # what the themes add to TeX, as if Parseh had got it
    serve.ROOT = serve._AtRoot.directory = at("root")
    books.BOOKS_DIR = os.environ["PARSEH_BOOKS_DIR"] = at("root", "books")
    toolchild.second_python(tree)                              # and a tool in a second Python builds there too
    ytpages.VIDEOS = at("root", "youtube", "videos")
    serve.ANKI = ytpages.ANKI = at("anki")
    ytpages.INBOX = at("anki", "inbox")
    models(tree)
    stores.point(tree)
    import bundle
    import lmlikelihoodconfig
    import newbook
    import syncunits
    lmlikelihoodconfig.CONFIG = tree / "config" / "lm-likelihood.json"
    newbook.ROOT = at("root")                                 # (what it lists the books' addresses from)
    books.all_books.__defaults__ = (books.BOOKS_DIR, None)     # (its folder is a default, bound as it was read)
    bundle.inspect.__defaults__ = (at("root"),)                # (and so is where a book that is brought goes)
    bundle.install.__defaults__ = (False, at("root"), None)
    syncunits.configure(books=books.BOOKS_DIR, videos=ytpages.VIDEOS, anki=at("anki"), library=at("library"), clips=at("tray"),
                        words=at("words"), texts=at("texts"), exercises=at("exercises"))


def models(tree):
    """The folders the models and their programs are installed in."""
    import getanalysis
    import getstt
    import glossmodel
    import glossmodelsent
    import glossmodelwriteget
    import llamaruntime
    at = lambda *p: str(Path(tree).joinpath(*p))
    getstt.STT_DIR, getanalysis.FOLDER = at("stt"), at("analysis")
    glossmodel.FOLDER = glossmodelsent.FOLDER = at("glossmodel")
    glossmodel.WRITING, glossmodelwriteget.FOLDER = at("glossmodel", "writing.json"), at("glossmodel", "writing")
    llamaruntime.HOME, llamaruntime.FOLDER = at("llm-scoring"), at("llm-scoring", "runtime")
