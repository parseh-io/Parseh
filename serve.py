#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Parseh -- one server for the whole toolbox, over HTTPS.

    python3 serve.py                 the doors Settings has open, https on 7654
    python3 serve.py 9000            ... on another port, this once
    python3 serve.py --host 100.x.y.z    bind one address only (e.g. Tailscale)
    python3 serve.py --local         bind 127.0.0.1 only
    python3 serve.py --http          plain http, no TLS (debugging only)
    python3 serve.py --cert          (re)make the certificate and exit

Nothing above is needed to run Parseh: which doors are open, and on which
port, is a page -- /settings/network/ -- and a change there takes effect at
once, without a restart and without a command (lib/network.py keeps it in
config/network.json, lib/settingspage.py writes the page).  The arguments
are for this one run, and for the tests.

What is mounted where -- one address, one port, one process:

    /                 the hub: books, videos, studio, exercises, Anki
    /books/           the reading editions (static pages built by ./build.sh)
    /youtube/         the video player (pages assembled per request)
    /youtube/add/     paste a transcript, copy the prompt, paste the answer
    /books/add/       a new edition: by hand, onto a book, or made by an agent whose
                      folder this makes under books/ (lib/making.py)
    /studio/          the LLM-answer studio, under a prefix
    /exercises/       decks of studio exercises, studied like Anki cards
                      (markdown/app/deckroutes.py, the store in exercises/)
    /anki/...         the card store BOTH readers write into -- shared
    /clips/...        the clip tray: recordings cut from a narration or a film or
                      recorded from a YouTube video in the tab, frames captured
                      from a video (lib/clips.py, the folder clips/); /clips/
                      itself is the page that plays and deletes them
    /lib/...          the palette, the shared script, the fonts
    /lib/langs.css    the per-language font tokens, generated from lib/languages.json
    /guide/           the guide: html-guide/'s front page and its compiled pages
                      (lib/guidebuild.py), compiled from the page's own button
    /guide.pdf        where the PDF manual was: on to /guide/, which is the manual
    /extensions/parseh-link.xpi   the Parseh link extension for Firefox, when this
                      Parseh carries the file Mozilla signed (lib/linkext.py); else 404
    /licences/        the licences: Parseh's (GPL-3.0-or-later, its text at
                      /licences/LICENSE), and those of the fonts, MathJax and
                      the data the reading help downloads (lib/notices.py)
    /settings/        the settings, from the pages: /settings/network/ is who
                      may reach this Parseh, on which port, with which
                      certificate (lib/settingspage.py, lib/network.py)
    /__shutdown       POST: stop the server (every page has a button)

WHO MAY REACH IT.  This computer always; a VPN (Tailscale's range, and
anything Settings adds) by default; the Wi-Fi only once its door is opened
AND the device has been let in with a code shown on the computer.  The range
question is asked of the connection, before a byte of HTTP (Server.
verify_request); the "let in" question is asked of the request, because the
answer is a cookie (Handler._gate).

THIS COMPUTER ON PLAIN HTTP, EVERY OTHER DEVICE ON HTTPS (a0.7.0,
lib/localhttp.py).  Browsers hand out screen capture (the frame button on a
card) and the clipboard only on secure origins, and localhost is the only
plain-http origin they trust -- so this computer is served at
http://localhost:<port>/ with no certificate and no warning, and a phone or
a laptop reaching this over Tailscale needs TLS, on the same port: the first
byte of each connection says which (Server.finish_request).  Nobody but us
ever connects, so a certificate nobody else vouches for is exactly right:
each other device's browser warns ONCE about it, and that is the end of
it.  It lives in .tls/ and is minted on first start with openssl (every
address the machine has in its SAN), signed by an authority of the
machine's own that a phone can be told to trust -- which is what installing
the mobile interface as an app needs (make_cert); `--cert` mints a fresh
server certificate under the same authority.

A plain-http request from another device (an old bookmark) is answered
with a redirect to the https address, not a handshake error, and nothing
else; an https request from this computer (an old bookmark, an app
installed from the old address) is handed over to http://localhost.

The request body is read once, up front, and every handler sees it
through rfile -- so a POST can never be left half-read on a keep-alive
connection, whichever of the three route sets answers it.  HTTP Range is
honoured on every file, which is what lets the narration be seeked.

Two kinds of noise are deliberately swallowed, because both are ordinary
here and neither is a fault: a client that goes away mid-transfer (seeking
in a 218 MB narration aborts the range request in flight, several times a
minute), and a TLS probe or an abandoned handshake.  Anything else still
prints its traceback: a real bug in a handler should not be silent.
"""
import argparse
import importlib.util
import io
import json
import math
import mimetypes
import os
import re
import signal
import shutil
import socket
import socketserver
import ssl
import subprocess
import sys
import sqlite3
import threading
import time
import traceback
import unicodedata
import urllib.parse
import zipfile
from http.server import SimpleHTTPRequestHandler

NAME = "Parseh"
HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = HERE
LIB = os.path.join(ROOT, "lib")
YT = os.path.join(ROOT, "youtube")
YT_LIB = os.path.join(YT, "lib")
STUDIO = os.path.join(ROOT, "markdown")
STUDIO_APP = os.path.join(STUDIO, "app")
TLS_DIR = os.path.join(ROOT, ".tls")
# the default folders of three doors that load late (a0.7.5 P2), named to sync before they are loaded: as their
# modules make them (decks.DIR, store.LIB, wordstore.WORDS_DIR), kept here so that a harness points them like any store
EXERCISES = os.path.join(ROOT, "exercises")
LIBRARY = os.path.join(STUDIO, "library")
WORDS = os.path.join(ROOT, "words")

for _p in (LIB, YT_LIB):
    if _p not in sys.path:
        sys.path.insert(0, _p)
# the studio's own folders, which it puts on the path when it loads (markdown/app/server.py): here at once, since the
# studio is loaded on first use (below) and the modules of its folders are imported by name before that
for _p in (STUDIO_APP, os.path.join(STUDIO, "exlex")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import lazymod              # noqa: E402  a module loaded the first time it is used (a0.7.5 P2)
import ownprograms          # noqa: E402  no program of Parseh's outlives it (a0.8.8)
import background           # noqa: E402  long work gives way to the pages (a0.7.5 P2)
# the studio's library and the exercise decks, run the first time they are used: the hub counts the documents
# (store), sync names the decks' folder (decks) -- the same module objects the studio imports when it loads
store = lazymod.module("store")     # noqa: E402
decks_module = lazymod.module("decks")  # noqa: E402
# AN UPDATE THAT DID NOT FINISH IS FINISHED FIRST (TO-DO §13.16), before a
# line of the rest of Parseh is imported: the helper was killed half way --
# the power cut, the laptop closed -- and the files below may be half one
# version and half another.  The helper copy the update left carries it on,
# or undoes it from its backup; lib/updater.py imports nothing of Parseh's.
import localhttp            # noqa: E402  this computer on plain http://localhost (a0.7.0)
import appmode              # noqa: E402  started inside an app on a device (a0.7.1)
import appframe             # noqa: E402  and the frame of its pages: mobile only, the far end named
import appsettings          # noqa: E402  and its Settings, /m/settings/ (a0.7.1, lane 3A)
import inproc               # noqa: E402  and so every Python tool in this one process
import updater              # noqa: E402  updating in place, from Settings (§13.16)
if __name__ == "__main__" and not appmode.on():     # an app is updated by its store, never in place
    updater.finish_first(ROOT, os.path.realpath(__file__))
import books as booklib     # noqa: E402  where the books are
lookup = lazymod.module("lookup")       # noqa: E402  the dictionary behind an unglossed chunk
lookupunits = lazymod.module("lookupunits")   # noqa: E402  the panel reads units (a0.8.7)
decomposition = lazymod.module("decomposition") # noqa: E402  local optional component trees
corpus = lazymod.module("corpus")       # noqa: E402  and the sentences somebody translated
translators = lazymod.module("translators") # noqa: E402  and what translates a line: the registry of translators
envpackages = lazymod.module("envpackages") # noqa: E402  the packages Settings > Updating Parseh adds
segmenter = lazymod.module("segmenter") # noqa: E402  a word analyzer's own models (Reading help)
getstt = lazymod.module("getstt")       # noqa: E402  speech to text: its program, its models, its processor
lookuppage = lazymod.module("lookuppage") # noqa: E402  the page that sets the dictionaries up
lmlikelihoodpage = lazymod.module("lmlikelihoodpage") # noqa: E402
lmlikelihoodconfig = lazymod.module("lmlikelihoodconfig") # noqa: E402
speechpage = lazymod.module("speechpage") # noqa: E402  Settings -> Speech to text (§7.23)
latexpage = lazymod.module("latexpage") # noqa: E402  Settings -> LaTeX drawings (§8.39)
latexthemes = lazymod.module("latexthemes") # noqa: E402  the themes a latex block is drawn with
prompts = lazymod.module("prompts")     # noqa: E402  the prompts a person wrote for a chatbot (§8, a0.4.2)
promptkit = lazymod.module("promptkit") # noqa: E402  the choices a person makes for one prompt (lib/promptkit.py OPTIONS)
promptspage = lazymod.module("promptspage") # noqa: E402  Settings -> Your prompts
getarasaac = lazymod.module("getarasaac") # noqa: E402  the ARASAAC pictograms: their words and their pictures (§8.40, W9)
soundlist = lazymod.module("soundlist")  # noqa: E402  a language's list of sounds (a0.8.5: KaamelDict for Persian)
owndict = lazymod.module("owndict")      # noqa: E402  a language's dictionary in its own language (a0.8.7)
getfreq = lazymod.module("getfreq")     # noqa: E402  a language's frequency list, the Words door's ranks (a0.8.0)
latexbatch = lazymod.module("latexbatch") # noqa: E402  the LaTeX drawings of many documents, made in the background (a0.5.6)
arasaacpage = lazymod.module("arasaacpage") # noqa: E402  Settings -> Pictograms (ARASAAC)
arasaacsearch = lazymod.module("arasaacsearch") # noqa: E402  a word looked for among them, and a picture served (a0.5.3)
import languages            # noqa: E402  the registry: names, folders, the CSS tokens
import make_index           # noqa: E402  what a built reader says about itself
import readerfiles          # noqa: E402  a reader written aside, and which Parseh built it
import readerpass           # noqa: E402  a device's readers built again after an update
import mobile               # noqa: E402  the mobile interface's own pages (/m/books/)
notices = lazymod.module("notices")     # noqa: E402  the licences page: Parseh's, and its fonts' and data's
newbook = lazymod.module("newbook")     # noqa: E402  the "add a book" recipe page
anki_store = lazymod.module("anki_store") # noqa: E402  the shared card store
import ytpages              # noqa: E402  the video player's pages + Anki endpoints
import linkext              # noqa: E402  the Parseh link extension's signed file (a0.8.3)
filmdoor = lazymod.module("filmdoor")   # noqa: E402  a film or a sound SENT, and the picture of its sound (youtube/lib/filmdoor.py)
tstamp = lazymod.module("timestamp")    # noqa: E402  the aligner: its transcript parser, for the panel
bundle = lazymod.module("bundle")       # noqa: E402  a book or a video as one file, out and back
savename = lazymod.module("savename")   # noqa: E402  a download named in any script (§8.20)
shelf = lazymod.module("shelf")         # noqa: E402  a whole shelf of either, backed up and put back
import scratch             # noqa: E402  where a temporary file goes: .tmp/ in Parseh's folder, never /tmp
texwrite = lazymod.module("texwrite")   # noqa: E402  one chunk of a chapter, edited in place
glossregion = lazymod.module("glossregion") # noqa: E402  a region glossed by an LLM: the prompt, the answer put back
reading = lazymod.module("reading")     # noqa: E402  what somebody decided about the text itself
import pathlock             # noqa: E402  one writer at a time per book and per video (§3.10)
import storeguard           # noqa: E402  a damaged store is set aside, never written over (§2.29)
import prefs                # noqa: E402  the reading place and the settings that follow a person
import lastknown            # noqa: E402  what the last launch's pages knew, drawn at once on a device (a0.8.0)
import later                # noqa: E402  the chunks a person flagged to review later: the same file, its own door (a0.5.0)
import drafts               # noqa: E402  drafts kept on the server as they are typed, in the app mode (a0.7.1, the device kit)
import answers              # noqa: E402  a chatbot's answer shared to the app, given to the page waiting for it (a0.7.3)
import appadd               # noqa: E402  adding on the device: a file copied in, looked at, installed by its token (a0.7.1, 3B)
import tasks                # noqa: E402  long work kept on disk, resumed or closed at a start (a0.7.5, P0)
import metered              # noqa: E402  the mobile-data rule for work resumed after a start (a0.7.5, P4.5)
laterpage = lazymod.module("laterpage") # noqa: E402  /later/, the flags across every book and video
wordspage = lazymod.module("wordspage") # noqa: E402  /words/, the Words door's pages (a0.8.0, docs/words.md)
wordsentences = lazymod.module("wordsentences")  # noqa: E402  /words/<pair>/sentences: your own (a0.8.5)
dictdoor = lazymod.module("dictdoor")   # noqa: E402  /dictionary/, the Dictionary door (a0.8.7, docs/dictionary.md)
wordstore = lazymod.module("wordstore") # noqa: E402  the Words door's schedules and counts (the hub's due count)
import network              # noqa: E402  who may reach this Parseh, and on which port (§1.1, §3.3)
import crosssite            # noqa: E402  and that only its own pages may write to it (§3.1)
import syncpeer             # noqa: E402  sync between computers: the partners, pairing, pinned TLS (a0.7.0, lane A)
import syncroutes           # noqa: E402  /sync/api/<op>, answered to a paired partner only (a0.7.0, lane A)
import syncjobs             # noqa: E402  jobs lent between paired computers (a0.7.0, lane D)
import jobplace             # noqa: E402  where a heavy job runs: chosen by the person, and said (a0.8.8)
settingspage = lazymod.module("settingspage") # noqa: E402  the Settings section, and the page a device not let in sees
updatepage = lazymod.module("updatepage") # noqa: E402  Settings > Updating Parseh, the page (§13.16)
offline = lazymod.module("offline")     # noqa: E402  what a thing is made of, for a phone to keep (§19.3)
structure = lazymod.module("structure") # noqa: E402  a chapter's name and the sections inside it
bookmeta = lazymod.module("bookmeta")   # noqa: E402  a book's title, author and the like, edited in place
chunker = lazymod.module("chunker")     # noqa: E402  the two ways a draft may be cut
bookbuild = lazymod.module("bookbuild") # noqa: E402  a book built from a page, as a job the page polls
making = lazymod.module("making")       # noqa: E402  a book made by an agent in place: its folder, its record, its asks, its end
import activity           # noqa: E402  what the server is busy with, for every page to show
draft = lazymod.module("draft")         # noqa: E402  an empty book or video, to author from nothing
annwrite = lazymod.module("annwrite")   # noqa: E402  one chunk of a video's annotations, edited
captimes = lazymod.module("captimes")   # noqa: E402  a caption's start, moved in every file that carries it
reflow = lazymod.module("reflow")       # noqa: E402  text moved from one line of an added video to the line before or after it
wordline = lazymod.module("wordline")   # noqa: E402  a Japanese or Chinese chunk's word line, read
words = lazymod.module("words")         # noqa: E402  and one proposed, where the analyzers are installed
segmenter = lazymod.module("segmenter") # noqa: E402  and why there is no proposing where they are not (6.12)
audiofile = lazymod.module("audiofile") # noqa: E402  what a recording is, and ffmpeg's three jobs on one
clips = lazymod.module("clips")         # noqa: E402  the tray a card's recording is cut into
guidebuild = lazymod.module("guidebuild") # noqa: E402  the HTML guide: its files, and its compile as a job
sttjobs = lazymod.module("sttjobs")     # noqa: E402  the transcription job of the add page (needs no speech runtime to import)
wavefile = lazymod.module("wavefile")   # noqa: E402  waveform.json: one cleaner, one writer, and the hold
wordtimes = lazymod.module("wordtimes") # noqa: E402  held/adopted word-time tape of a transcription
import version             # noqa: E402  which Parseh this is: VERSION, read once (§16.1)
import author              # noqa: E402  who made it, and his two links: the hub's foot (lib/author.py)
import project             # noqa: E402  where Parseh lives: the repository the hub's foot links (lib/project.py)

ANKI = ytpages.ANKI

# The port Parseh answers on when nothing else says otherwise.  It is
# lib/network.py's, because the Settings page keeps it and the default has to
# be the same number in both places; 8765 was left behind because it is also
# AnkiConnect's (TO-DO §2.14).
DEFAULT_PORT = network.DEFAULT_PORT


def _load_studio():
    """The studio's server module, loaded from its file.

    It is called server.py -- too generic a name to import by name from
    here -- and it puts its own app/ and exlex/ directories on sys.path
    when it loads, which is all its route functions need.
    """
    spec = importlib.util.spec_from_file_location(
        "parseh_studio", os.path.join(STUDIO_APP, "server.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


STUDIO_BASE = "/studio"
# the exercise decks' address (markdown/app/deckroutes.py BASE), known before the studio is loaded: every request
# is routed past it, and asking deckroutes would load the studio for a page that has nothing to do with it
DECKS_BASE = "/exercises"


def _studio_ready():
    """THE STUDIO, LOADED THE FIRST TIME SOMETHING ASKS FOR IT (a0.7.5 P2): its server module and everything it
    imports -- the renderer, the decks, the exports, LaTeX -- were a third of `import serve`, and the first page
    needs none of it.  Loaded once, under the stand-in's lock, then set up as it always was at import."""
    mod = _load_studio()
    mod.set_base(STUDIO_BASE)
    if mod.deckroutes.BASE != DECKS_BASE:
        raise RuntimeError("serve.DECKS_BASE (%s) is not deckroutes.BASE (%s)" % (DECKS_BASE, mod.deckroutes.BASE))
    mod.htmlgen.set_latex(latexdraw.draw, latexdraw.draw_all, settings="/settings/latex/", peek=latexdraw.peek)
    # the studio alone has no books or videos: only this server can say
    mod.deckroutes.set_notes_resolver(notes_library)
    mod.deckroutes.set_backup_said(lambda: backupdays.words("decks"))
    # the decks page and list as last given, drawn at the next launch before the studio is loaded (app mode only)
    mod.deckroutes.set_last_known(lastknown.remember, lastknown.tag)
    if STUDIO_SERVER.get("instance") is not None:
        mod.SERVER["instance"] = STUDIO_SERVER["instance"]     # so the studio's stop button works too
    return mod


STUDIO_SERVER = {"instance": None}      # the server, handed to the studio when it loads (main() binds it)
studio = lazymod.Later(_studio_ready, "the studio")
# a latex block that cannot be drawn names the page that mends it: this
# server's Settings -> LaTeX drawings (the studio alone has none)
latexdraw = lazymod.module("latexdraw") # noqa: E402
# AFTER THE STUDIO, which puts its own folders on sys.path: the skills read its box catalogue (§9, a0.4.2)
skills = lazymod.module("skills")       # noqa: E402  the prompts as skills for a chatbot
skillspage = lazymod.module("skillspage") # noqa: E402  Settings -> Skills for your chatbot
backupdays = lazymod.module("backupdays") # noqa: E402  the day of each shelf's last backup (§13.19)
backupspage = lazymod.module("backupspage") # noqa: E402  Settings -> Backups
devicespage = lazymod.module("devicespage") # noqa: E402  Settings -> Devices (a0.7.0, lane E)
configbackup = lazymod.module("configbackup") # noqa: E402  the backup of config/, merged back
wholebackup = lazymod.module("wholebackup") # noqa: E402  the backup of everything, for a new computer
wordsbackup = lazymod.module("wordsbackup") # noqa: E402  the Words door's backup (a0.8.11, docs/words-files.md)
otherstores = lazymod.module("otherstores") # noqa: E402  the smaller stores, in the backup of everything (a0.8.11)
textsbackup = lazymod.module("textsbackup") # noqa: E402  the Texts shelf, in the backup of everything (a0.8.11)
wordskeep = lazymod.module("wordskeep") # noqa: E402  the Words door's files: its backup and its export (a0.8.11)
languagespage = lazymod.module("languagespage") # noqa: E402  Settings -> Languages


class _AtRoot(object):
    directory = ROOT                    # what Handler serves (directory=ROOT)


_HOME = os.path.abspath(ROOT)           # the tree as it was at import: a harness may point ROOT and _AtRoot elsewhere


def _own_tree():
    """True when a harness serves a tree of its own (_AtRoot.directory moved): that tree's folders are its shelves."""
    return os.path.abspath(_AtRoot.directory) != _HOME


def _shelves():
    """Each shelf the server sends files of: (its folder in the tree it serves, the folder it really is).  The same on
    a real install; a harness or the tests' sandbox may point books.BOOKS_DIR, ytpages.VIDEOS or the decks' folder
    elsewhere (a0.8.7, stage 3)."""
    base = _AtRoot.directory
    if _own_tree():
        return ()
    d = sys.modules.get("decks")
    exercises = EXERCISES if d is None or lazymod.pending(d) else str(d.DIR)
    return ((os.path.join(base, "books"), booklib.BOOKS_DIR),
            (os.path.join(base, "youtube", "videos"), ytpages.VIDEOS),
            (os.path.join(base, "exercises"), exercises))


def books_shelf():
    """The folder of the books the server sends: books.BOOKS_DIR, or the books/ of a tree a harness serves."""
    if _own_tree():
        return os.path.join(_AtRoot.directory, "books")
    return booklib.BOOKS_DIR


def served_from(fs):
    """A path translate_path gave against the tree (ROOT) -> the same path on the shelf's own folder, when it lies on
    a shelf that is kept elsewhere; else unchanged."""
    for there, really in _shelves():
        if fs == there or fs.startswith(there + os.sep):
            return os.path.abspath(str(really)) + fs[len(there):]
    return fs


def book_dir(url_path):
    """The book a URL path such as /books/<folder>/<slug> names -- the
    directory Handler.translate_path gives, when it holds a book.json -- or
    None.

    translate_path decodes and normalises before it looks, so an encoded
    climb (`/books/%2e%2e%2ftests/...`) would resolve outside books/.  A path
    whose decoding changes its shape names nothing, and the result must lie
    on the shelf."""
    decoded = urllib.parse.unquote(url_path).split("/")
    if len(decoded) != len(url_path.split("/")) or any(p in (".", "..") for p in decoded):
        return None
    book = served_from(SimpleHTTPRequestHandler.translate_path(_AtRoot(), url_path))
    # abspath, not realpath: a book kept elsewhere and linked into books/ is on the shelf
    shelf = os.path.abspath(books_shelf())
    if not os.path.abspath(book).startswith(shelf + os.sep):
        return None
    return book if os.path.isfile(os.path.join(book, "book.json")) else None


def video_dir(vid):
    """The directory of a video by its id, or None -- the same lookup the
    player page does, so an id that shows a page has a directory here.  An
    id that is not text at all -- a number in a JSON body -- names no video,
    rather than a TypeError out of the route that asked."""
    if not isinstance(vid, str) or not vid or ".." in vid or "/" in vid:
        return None
    found = ytpages.find_video(vid)
    return found[1] if found else None


def notes_library(prefix):
    """The notes directory a notes page's prefix stands for, or None.

    The exercise decks ask it (deckroutes.set_notes_resolver, below) before
    a note's page offers "+ Deck" and before a copy reads a note.  It makes
    the lookups the notes routes make before they serve anything -- a book
    by its path with its book.json, a video by its id -- so a prefix that
    shows no notes page copies nothing."""
    if not isinstance(prefix, str):
        return None
    m = re.fullmatch(r"(/books/[^/]+(?:/[^/]+)?)/notes", prefix)
    if m:
        book = book_dir(m.group(1))
        return studio.notes.dir_for(book) if book else None
    m = re.fullmatch(re.escape(ytpages.BASE) + r"/v/([^/]+)/notes", prefix)
    if m:
        d = video_dir(m.group(1))
        return studio.notes.dir_for(d) if d else None
    # a file opened from the computer (a0.5.2): its working copy is a library of one document
    return studio.session_library(prefix)


# the add flows' work that is the server's (lib/appadd.py): resolved when called, so defined anywhere below
appadd.HOOKS.update(studio=studio,
                    notes=lambda d: notes_came_back(d),
                    reader=lambda d: Handler._rebuild_reader(None, d),
                    root=lambda: ROOT)
# where a task's `expect` is (lib/tasks.py): this server's root, which a harness points into its tree
tasks.ROOT = lambda: ROOT


# WHAT A NOTE RENDERED TO, LAST TIME ANYBODY ASKED: (library, id) -> (stamp,
# exercises, maths).  See notes_to_keep for why the render is needed at all
# and why the stamp is the right key.  It is a cache and nothing else: losing
# it costs one render, so it is never written to disk and never consulted for
# anything but the two flags.
#
# BOUNDED, and oldest out first.  A shelf of books each with its notes would
# otherwise grow this without end in a process that runs for weeks; a
# thousand notes is far more than anybody's shelf and costs a few tens of
# kilobytes of small tuples.  Eviction is by the order they were put in
# rather than by the order they were read, because the two barely differ
# here -- a keep asks for every note of one book in one sweep -- and FIFO
# needs no bookkeeping on the hits, which are the case that must stay cheap.
_NOTE_RENDERS = {}
_NOTE_RENDERS_MAX = 1024
# The server is a ThreadingHTTPServer: two phones asking two books at once
# must not tear this dict.  The lock covers only the dict, never a render.
_NOTE_RENDERS_LOCK = threading.Lock()


def _remember_note_render(key, stamp, exercises, maths):
    """Put one note's two flags away under its stamp, and drop the oldest if
    the memory has grown past its bound.

    A re-written note replaces its own entry rather than adding one, so the
    memory is at worst one entry per note that has ever been asked about, and
    at best exactly the shelf.  Dropping the FIRST key is dropping the
    longest-standing one, dicts keeping the order they were written in since
    Python 3.7."""
    with _NOTE_RENDERS_LOCK:
        _NOTE_RENDERS.pop(key, None)
        _NOTE_RENDERS[key] = (stamp, exercises, maths)
        while len(_NOTE_RENDERS) > _NOTE_RENDERS_MAX:
            _NOTE_RENDERS.pop(next(iter(_NOTE_RENDERS)), None)


def notes_to_keep(content_dir):
    """The notes beside this book or this video, as lib/offline.py wants them.

    THIS LOOKUP IS HERE AND NOT THERE, and that is the point of it.  A note is
    a studio document: which notes there are, and what each one renders to, is
    the studio's own knowledge (store.list_docs, htmlgen.render_document), and
    lib/offline.py must not import the studio -- lib/ is what a reader, a
    bundle and the launcher lean on, and none of them has a studio.  This
    module is the one place that holds both, so this module looks and hands
    the answer over; offline.notes_group turns it into addresses and sizes.

    WHY A NOTE IS RENDERED TO ANSWER THIS.  Whether a note holds an exercise
    is asked of the RENDER and not of the markdown, exactly as page_note asks
    it -- only the render knows what a block became, and a malformed exercise
    block is still an exercise box on the page.  Getting that wrong would keep
    a bare page for a note that redirects to the document page, so the phone
    would hold a note it cannot open.  The same render says whether there is a
    formula in it (the `class="math"` every renderer writes), which is what
    decides whether the two megabytes of MathJax are kept.

    AND WHY IT IS RENDERED ONCE AND NOT AGAIN.  This door is not asked only
    when somebody presses *Keep on this phone*: lib/keep.js asks it a second
    and a half after every open of a kept book, to see whether what the phone
    holds has gone stale.  Rendering forty notes on every open of a book is
    reading the whole book to answer a question about keeping, which is the
    one thing docs/mobile.md says this must never cost.  So each note's two
    flags are remembered against its `updated` stamp, and the render is
    skipped while the stamp stands.

    THE STAMP IS THE RIGHT KEY because it is the same one the rest of this
    work stamps a note by: offline.notes_group puts `updated` into the book's
    version and offline.document puts it into the document's, so a note whose
    stamp has not moved is a note the phone is already holding the right bytes
    for -- and a note written or edited later moves the stamp, which both
    refreshes the marks and sends this render round again (decision 7).  The
    library is part of the key as well, because two books' notes are two
    stores and an id is only unique inside one.

    A render that THREW is not remembered.  The failure may be the note's or
    it may be the moment's, and a note that could not be read once should not
    be written off as plain until somebody edits it; it costs one render per
    ask, for a note nobody has managed to break yet.

    The library is pointed at this content's own notes for the length of the
    call and put back in the `finally`, as `_notes` does, so nothing can leave
    this thread reading somebody's book.
    """
    notes_dir = studio.notes.dir_for(content_dir)
    if not notes_dir.is_dir():
        return []
    was = studio.store.use_library(notes_dir)
    try:
        lib_key = str(notes_dir)
        # The index is what a render needs to resolve links between notes, and
        # a walk of the store to build.  Held back until the first note that
        # really has to be rendered, so a book whose notes are all remembered
        # costs this door nothing but the listing it already did.
        docs = None
        out = []
        for meta in studio.store.list_docs():
            doc_id = meta.get("id") or ""
            if not doc_id:
                continue
            stamp = str(meta.get("updated") or "")
            key = (lib_key, doc_id)
            with _NOTE_RENDERS_LOCK:
                seen = _NOTE_RENDERS.get(key)
            if seen is not None and seen[0] == stamp:
                exercises, maths = seen[1], seen[2]
            else:
                # outside the note's own `try`, because a library whose index
                # cannot be built is not a note that will not render: it is
                # the listing failing, which belongs to the handler below that
                # keeps the book without its notes
                if docs is None:
                    docs = studio.store.doc_index()
                try:
                    _m, markdown = studio.store.get(doc_id)
                    doc = studio.htmlgen.render_document(markdown, docs=docs,
                                                         deck_button=False)
                except Exception:   # noqa: BLE001 -- a note that will not
                    # render is still a note, and its bare page still opens (it
                    # renders there or it says why); keeping it is never worse
                    # than leaving it behind
                    exercises, maths = False, False
                else:
                    exercises = bool(doc.get("exercises"))
                    maths = 'class="math' in (doc.get("html") or "")
                    _remember_note_render(key, stamp, exercises, maths)
            out.append({"id": doc_id,
                        "updated": stamp,
                        "dir": str(studio.store.doc_dir(doc_id)),
                        "exercises": exercises,
                        "maths": maths})
        return out
    except Exception as e:          # noqa: BLE001 -- a book whose notes
        # cannot be listed is still a book worth keeping: it is kept without
        # them rather than not at all
        sys.stderr.write("[notes] %s: not listed for keeping (%s)\n"
                         % (content_dir, e))
        return []
    finally:
        studio.store.use_library(was)


def notes_came_back(item_dir):
    """The notes of a book or a video that has just come in -- a bundle
    brought back, a shelf's backup restored -- brought up to names at once
    (store.migrate_once, again): they come as they were written, two notes
    of one name and links by uid included, and they may have replaced
    notes this process opened, and so migrated, before -- whose next
    opening would not look again.  Never a reason to fail the install;
    migrate_links says on the console what it renamed."""
    notes_dir = studio.notes.dir_for(item_dir)
    if not notes_dir.is_dir():
        return None
    was = studio.store.use_library(notes_dir)
    try:
        return studio.store.migrate_once(again=True)
    except Exception as e:           # noqa: BLE001 -- the install stands
        sys.stderr.write("[notes] %s: links not brought up to names (%s)\n" % (item_dir, e))
        return None
    finally:
        studio.store.use_library(was)


# A client that goes away mid-transfer is ordinary traffic, not a fault.
GONE = (BrokenPipeError, ConnectionResetError, ConnectionAbortedError,
        TimeoutError)

mimetypes.add_type("audio/webm", ".webm")
mimetypes.add_type("font/woff2", ".woff2")
# WebAssembly.instantiateStreaming REFUSES anything but this type, and the
# engine in mt/ is loaded that way; without the line the reader's
# translation worker fails at load with a message about the MIME type.
mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("application/json", ".json")
mimetypes.add_type("text/javascript", ".js")

# What may be fetched as a plain file.  Everything else on disk -- the
# sources, the tools, the card store, this program, the private key -- is
# not on the web, whatever the URL.
STATIC_PREFIXES = ("/lib/fonts/", "/lib/mathjax/", "/audiobook/", "/books/",
                   "/youtube/videos/",
                   # the translation engine and its models: read by the
                   # reader's own worker, never written through the server
                   "/mt/")
STATIC_FILES = {"/lib/words.js", "/lib/words.css",  # the Words door's pages (lib/wordspage.py, a0.8.0)
                "/lib/wordsafter.js", "/lib/wordsafter.css",  # and its help after the answer (a0.8.3)
                "/lib/lmlikelihoodsettings.js", "/youtube/lib/asrreview.js", "/youtube/lib/asrwalk.js", "/lib/parseh.css", "/lib/parseh.js", "/lib/llm.js", "/lib/mt.js",
                # the form and navigation styles of the Settings pages that hold
                # forms: speech to text, LM likelihood, About
                "/lib/settings-tools.css",
                # the transcript review's three skills, downloaded from its "Correction skills" panel
                # (youtube/lib/asrreview.js); they were linked there and never served before a0.6.3
                "/lib/asrskill/parseh-asr-correction.zip", "/lib/asrskill/parseh-asr-audit.zip",
                "/lib/asrskill/parseh-asr-workspace.zip",
                # the row of controls every page that hands out a prompt draws:
                # copy, the size, the reminder (lib/llmrow.js, a0.4.2)
                "/lib/llmrow.js", "/lib/glossreview.js",
                # the round trip with a chatbot: the prompt as a file, the answer from a file, parts, batches
                # (lib/roundtrip.js, a0.7.3; docs/chatbot-round-trip.md)
                "/lib/roundtrip.js",
                # the day of each shelf's last backup, beside its Backup button
                # (lib/backupday.js, §13.19)
                "/lib/backupday.js",
                # sync on a thing's own page: its question's banner, its build out of
                # date, the editors' leases (lib/syncpage.js, a0.7.0; loaded by
                # parseh.js, and by its own tag on the studio's pages)
                "/lib/syncpage.js",
                # what the server is working on, drawn on every page (loaded
                # by parseh.js, and by its own tag on the studio's pages)
                "/lib/activity.js",
                # work left open by a restart, on the page that started it (lib/tasklist.js, a0.7.5 P4.6)
                "/lib/tasklist.js",
                # a heavy action lent to a paired computer (a0.7.0, lane D; loaded by parseh.js)
                "/lib/jobs.js",
                # the mobile interface's sheet (docs/mobile.md), and the layer
                # parseh.js loads into every book's reader for it
                "/lib/mobile.css", "/lib/mobilereader.js",
                # what a reader of a book being made by an agent adds to itself:
                # the making panel, the lock on editing, "ask about this chunk"
                # (lib/making.js, loaded by parseh.js)
                "/lib/making.js",
                # the narration's controls -- ▶ ↺ ↻, the speed -- which
                # parseh.js loads into every reader in EITHER mode, so a book
                # built before today gains them without being built again
                "/lib/narrctl.js",
                # a video's page in the mobile interface (TO-DO §4.2)
                "/lib/mobileplayer.js",
                # a held finger opens what a shift- or alt-click opens for a
                # mouse: a copy, a card (lib/wordtouch.js, TO-DO §4.6)
                "/lib/wordtouch.js",
                # "?": on a screen with no hover, every title is one tap away
                # (lib/explain.js, TO-DO §4.7) -- the studio's pages load it
                # with a tag of their own, since they have no parseh.js
                "/lib/explain.js",
                # a link to the guide in every bar (lib/guidelink.js, TO-DO §15.10),
                # loaded the same two ways
                "/lib/guidelink.js",
                # the reading place and the settings that follow a person
                # (lib/prefs.js, its store lib/prefs.py, TO-DO §4.9)
                "/lib/prefs.js",
                # the page zoom, in place before any other script of a page:
                # parseh.js writes its tag, and the studio's templates carry one
                # (lib/pagezoom.js, a0.5.0)
                "/lib/pagezoom.js",
                # the chunks flagged to review later: the store, the sidebar and
                # the page's list (lib/later.js, lib/later.css; the reader and the
                # player load them, and so does /later/)
                "/lib/later.js", "/lib/later.css",
                # and what a book's reader and a video's page give it: the cards made
                # from the list (lib/later-cards.js) and the reader's four ways to flag,
                # its marks and its going to a chunk (lib/later-reader.js)
                "/lib/later-cards.js", "/lib/later-reader.js",
                # the vocabulary of a chapter, a book or a video as a list (lib/vocab.js,
                # lib/vocab.css; the reader's side, lib/vocab-reader.js)
                "/lib/vocab.js", "/lib/vocab.css", "/lib/vocab-reader.js",
                "/lib/written.js",   # the written database's entries, drawn apart (a0.8.7, lane written-use)
                # keeping a thing on the phone, and saying when the computer
                # cannot be reached (lib/keep.js, TO-DO §19.2, §19.5)
                "/lib/keep.js", "/lib/shelfcounts.js",
                # finding things on a shelf: the one find bar of every shelf (a0.7.3, lib/shelffind.py)
                "/lib/shelffind.js", "/lib/shelffind.css",
                "/lib/appbridge.js",   # the app mode's page side (a0.7.1): ParsehBridge, ParsehPage
                "/lib/dictlink.js",    # "Open in the Dictionary" (a0.8.7): the readers, the player, the Words study page
                "/lib/lookupboth.js",  # "What the other lookup finds" (a0.8.7): loaded by parseh.js
                # the device kit (a0.7.1, docs/app-ui.md "6. The kit, as built"): its
                # sheet and script, which parseh.js and the studio's MODE_SCRIPT
                # load in the app mode only
                "/lib/devkit.css", "/lib/devkit.js",
                # one app bar on every app page (a0.7.1, the review's lane C), written beside the kit
                "/lib/appbar.css", "/lib/appbar.js",
                # Settings in the app and its hub and shelves (a0.7.1, lane 3A:
                # lib/appsettings.py draws the page; appbridge.js loads appshelf)
                "/lib/appsettings.css", "/lib/appsettings.js", "/lib/appshelf.css", "/lib/appshelf.js",
                # Glossing by Parseh and the online dictionaries' switch, at the top of Reading help (a0.8.7, part C)
                "/lib/glossladder.js",
                # adding on the device (a0.7.1 3B, lib/appadd.py): what every add page shares
                "/lib/addflow.js", "/lib/addflow.css",
                # editing inside a video and a book on the device (a0.7.1 3E): parseh.js loads them in the app mode only
                "/lib/appmedia.js", "/lib/appmedia.css",
                # the mobile interface installed as an app: its icons
                # (lib/icons/make.mjs drew them; /manifest.webmanifest names them)
                "/lib/icons/parseh-192.png", "/lib/icons/parseh-512.png",
                "/lib/icons/parseh-maskable-512.png", "/lib/icons/apple-touch-icon.png",
                "/lib/decomposition.js", "/lib/decomposition.css", "/lib/wordline.js",
                # a video's vocabulary line in the books' macros (lib/vocline.js), and the
                # four buttons that write one, which a reader loads too (lib/vocbuttons.js)
                "/lib/vocline.js", "/lib/vocbuttons.js",
                # the card kit: the cut editor and the card sheet's three
                # destinations, shared by the reader and the player
                "/lib/cardkit.js", "/lib/cardkit.css",
                # the timeline: where one piece of text stops being said and
                # the next starts, moved over a picture of the sound --
                # shared by the reader and the player for the same reason
                "/lib/timeline.js", "/lib/timeline.css",
                # maths: the wrapper here, and MathJax itself under
                # /lib/mathjax/ (a prefix, below), fetched only by a page
                # that turns out to have a formula on it
                "/lib/mathjax.js", "/lib/mathjax.css",
                # THE GEAR (a0.5.0): the one panel every page opens for its own settings
                # (lib/pagesettings.js, which links the sheet from beside itself)
                "/lib/pagesettings.js", "/lib/pagesettings.css",
                # THE PICTOGRAM PICKER (a0.5.3): the frame that searches ARASAAC's pictograms, shown over
                # the door that lists them, the editor and the exercise form (lib/pictograms.js)
                "/lib/pictograms.js", "/lib/pictograms.css",
                # and the book reader's use of it (lib/gear-reader.js, loaded by parseh.js
                # into every reader beside it)
                "/lib/gear-reader.js",
                # the chunks of a book side by side (lib/chunkflow.js, loaded by parseh.js into
                # every reader; its rules are in lib/parseh.css)
                "/lib/chunkflow.js",
                "/youtube/lib/style.css", "/youtube/lib/player.js",
                # the tab's share and the recording of its sound, which the
                # player draws its waveform from and the add page turns into
                # a transcript
                "/youtube/lib/tabcapture.js",
                # the add page's transcript editor, which opens the cut
                # editor over the video it is about to add
                "/youtube/lib/subedit.js", "/youtube/lib/subedit.css",
                # and its speech to text (optional: drawn only where the
                # computer has it, and the only page that has it)
                "/youtube/lib/addstt.js", "/youtube/lib/addstt.css",
                # and the way a film or a sound is SENT when it is not named by a path
                "/youtube/lib/subtitletracks.js", "/youtube/lib/addfilm.js", "/youtube/lib/addfilm.css"}
# what a device holds (a0.7.1, 4A: lib/appholds.py's page side; appbridge.js loads it in the app mode only)
STATIC_FILES |= {"/lib/appholds.js", "/lib/appholds.css", "/lib/syncprogress.js", "/lib/takebar.js", "/lib/takebar.css"}
# a video's language: the question before it is filed and the change afterwards (a0.7.3, P2), on the add pages
# and the player, the computer's and a device's
STATIC_FILES |= {"/lib/vidlang.js"}
# what Parseh chose in this sentence, drawn by the vocabulary tools (lib/glosspage.js, a0.8.7)
STATIC_FILES |= {"/lib/glosspage.js"}
STATIC_FILES |= {"/lib/names-reader.js"}   # the door to a book's or a video's list of names (a0.8.7)
STATIC_FILES |= {"/lib/glosscount.js"}   # how common each meaning is: the Reading help's row (a0.8.7)
STATIC_FILES |= {"/lib/dictdoor.js", "/lib/dictdoor.css"}   # the Dictionary door's pages (lib/dictdoor.py, a0.8.7)
STATIC_FILES |= {"/lib/owncopy.js"}   # "Get it from <computer>" on the Reading help pages (lib/owncopy.py, a0.8.7)
# a YouTube video played in a YouTube tab beside the player, linked by the Parseh link extension (a0.8.3):
# the player's YT.Player-shaped stand-in, and the player's side of the link
STATIC_FILES |= {"/lib/ytbridge.js", "/youtube/lib/ytlink.js"}
# in the Android app, the video door's YouTube player in a WebView of the app's own, under the page (a0.8.3)
STATIC_FILES |= {"/youtube/lib/ytapp.js"}
BODY_METHODS = ("POST", "PUT", "PATCH", "DELETE")
MAX_BODY = 32 * 1024 * 1024             # a JSON body: an edit, a chunk, an answer

# THE DOORS A FILE OF YOUR OWN COMES IN BY HAVE NO CEILING.  A narration, a
# film, a bundle carrying either, a deck with its media: these are the user's
# own files on the user's own machine, and a number written here could only
# ever be smaller than one of them.  They are streamed to disk in megabyte
# pieces and never held in memory, so the size that can arrive is the size of
# the disk, which is the only limit that was ever true.  MAX_BODY still holds
# for the ordinary JSON routes, where a body of that size is a mistake and
# not a film.
UPLOAD_ROUTES = ("/anki/sync/upload", "/books/__upload", "/exercises/api/import",
                 # a backup brought into the app's Settings (a0.7.1, lib/appsettings.py):
                 # everything, a gigabyte and more, looked at before it is loaded
                 "/m/settings/api/backup-look",
                 # the original of a book an agent will make: a PDF of a whole
                 # book, chosen with a file picker and sent as the body
                 "/books/__make",
                 # a whole library put back from a backup: streamed to disk,
                 # because it is as big as everything somebody has written
                 "/studio/api/library/zip",
                 # and the same for the three other shelves.  A shelf is
                 # strictly bigger than any one thing on it, and a shelf of
                 # books carries the narrations: this is the largest body
                 # this toolbox ever takes.
                 "/exercises/api/restore", "/books/__restore",
                 ytpages.BASE + "/api/restore",
                 # ONE DOCUMENT'S ZIP, which used to be the one door of the
                 # studio's that could give out more than it would take back
                 # (TO-DO §2.8): its Download "Markdown + media" is unbounded,
                 # its store takes 200 MB of it, and this route alone still
                 # met the 32 MB cap meant for an edit.
                 STUDIO_BASE + "/api/docs/zip",
                 # a release of Parseh itself, chosen on Settings > Updating
                 # Parseh: some 15 MB today, and nothing says it stays so
                 "/settings/api/update/upload",
                 # Settings -> Backups (§13.19): the backup of everything is
                 # every shelf at once, and the settings' one is spooled alike
                 "/settings/api/backups/everything/load", "/settings/api/backups/settings/read",
                 # a backup of the Words door, or somebody's export (a0.8.11): a person's words of years, looked at
                 # before anything is taken from it (lib/wordskeep.py)
                 "/words/api/file-look")

# THE TEXT OF A BOOK COMES IN AS A FILE TOO (lib/making.py add_part, lib/sourcetext.py): a part for
# the agent that makes a book, and more text onto a book that is already here -- a PDF of a whole
# book, chosen with a file picker, past the JSON cap.  The route is under the book's own path, so
# it is a pattern and not a name: UPLOAD_ROUTES cannot hold it.
TEXT_FILE_ROUTES = re.compile(r"^/books/.+/(?:__append|__making/part)/?$")

# WHAT IS SPOOLED AND THEN READ BACK.  A route in UPLOAD_ROUTES gets a file on
# disk and reads it as a file; `/api/docs/zip` reads its body whole
# (markdown/app/store.py, import_zip), so its spool is read back into memory
# here, and refused above what that store would take anyway -- which is the
# only ceiling that was ever true for it.
SPOOL_READ_BACK = {STUDIO_BASE + "/api/docs/zip": 200 * 1024 * 1024}
AUDIO_EXTS = (".mp3", ".m4a", ".mp4", ".aac", ".webm", ".ogg", ".oga", ".opus",
              ".wav", ".flac")


def have_ffmpeg():
    return bool(shutil.which("ffmpeg")) or os.path.exists(tstamp.FFMPEG)


# ------------------------------------------------------------------ by the sound
# "ESTIMATE THE REST" BY THE SOUND (lib/timeline.js, the choice beside the
# button): the pieces after the line in hand laid through a picture of the
# recording's sound by lib/wavealign.py, which is given that picture -- one
# loudness every 10 ms, or a YouTube video's 50 ms -- and the pieces' texts,
# and never the sound itself.  Two doors ask it, a book's
# (<reader>/__clip/estimate) and a video's (/youtube/api/estimate); what they
# share is here, where a test can reach it without a server.
ESTIMATE_RATE = 100             # numbers a second in a book's or a film's picture
ESTIMATE_TEXTS = 20000          # pieces one request may carry
ESTIMATE_CHARS = 20000          # characters one piece may carry
ESTIMATE_SECONDS = 12 * 3600    # the longest stretch one request may cover
ESTIMATE_WAVE = 2000000         # the numbers a page may send, as /api/waveform keeps
ESTIMATE_LEAST = 0.1            # the shortest stretch estimated (the page asks 0.4 s at least)
# AN ESTIMATE IS A CORE AND A FEW HUNDRED MEGABYTES FOR A MINUTE, at its
# biggest (four hours of a book, its eight ffmpegs and then the aligner),
# and it runs inside this process: two at once would be two of those, and
# should the machine run out of memory it is the server that goes, with
# every page it serves.  Every request has its own thread (Server), so one
# running never keeps another page from being answered; this keeps a second
# estimate from starting while one runs -- refused AT ONCE, in words, and
# never queued: a sheet held silently behind somebody else's four hours is
# a sheet that looks broken.
ESTIMATE_SLOTS = threading.BoundedSemaphore(1)
ESTIMATE_BUSY = "another estimate by the sound is running: try again when it has finished"
# a YouTube video's picture that ends before the stretch asked about
# (player.js capEstimate says the same, without asking)
NO_WAVE_HERE = ("the picture of this video’s sound ends before this stretch begins, so it "
                "cannot be estimated by the sound: estimate it by the text")


def load_wavealign():
    """(lib/wavealign.py, None), or (None, the words saying what is missing).

    Imported when first asked and not with the rest, because it needs NumPy
    and serving needs only the standard library: a Python without NumPy
    serves every page as before and answers this one door with a 409."""
    try:
        import wavealign
    except ImportError as e:
        name = (getattr(e, "name", None) or "").split(".")[0]
        if name == "wavealign":
            return None, ("estimating by the sound is not part of this copy of Parseh "
                          "(lib/wavealign.py is missing)")
        return None, ("estimating by the sound needs %s, which the Python running Parseh "
                      "does not have. It is one of the packages Parseh's installer adds: "
                      "run the installer again, then start Parseh again" % (name or "numpy"))
    return wavealign, None


def estimate_request(body, kind):
    """What an estimate door was asked -> ({start, end, texts, kind, wave}, None),
    or (None, the words of a 400).  `kind` is the door's own when the body
    names none: "span" for a book, "point" for a video."""
    texts = body.get("texts")
    if not isinstance(texts, list) or not texts:
        return None, "texts must be the pieces' texts, in order"
    if len(texts) > ESTIMATE_TEXTS:
        return None, "that is %d pieces: at most %d are estimated at once" % (
            len(texts), ESTIMATE_TEXTS)
    for t in texts:
        if not isinstance(t, str):
            return None, "texts must be the pieces' texts, in order"
        if len(t) > ESTIMATE_CHARS:
            return None, "a piece's text is %d characters long: at most %d" % (
                len(t), ESTIMATE_CHARS)
    start, end = clips.number(body.get("start")), clips.number(body.get("end"))
    if start is None or end is None:
        return None, "start and end must be numbers of seconds"
    if start < 0:
        return None, "the start must be in the recording, at 0 s or after"
    if not end > start:
        return None, "the end must come after the start"
    if end - start < ESTIMATE_LEAST:
        return None, "the stretch is too short to estimate"
    if end - start > ESTIMATE_SECONDS:
        return None, "a stretch of at most %d hours is estimated at once" % (
            ESTIMATE_SECONDS // 3600)
    kind = body.get("kind", kind)
    if kind not in ("span", "point"):
        return None, 'kind is "span" or "point"'
    wave = body.get("wave")
    if wave is not None:
        if not isinstance(wave, dict) or not isinstance(wave.get("peaks"), list) \
                or not wave["peaks"]:
            return None, ("wave must be the picture of the sound: its numbers, how many "
                          "a second, and when the first one is")
        if len(wave["peaks"]) > ESTIMATE_WAVE:
            return None, "that waveform is too fine to send"
        rate, first = clips.number(wave.get("rate")), clips.number(wave.get("start", 0))
        if rate is None or not 1 <= rate <= 200:
            return None, "a waveform carries between 1 and 200 numbers a second"
        if first is None or first < 0:
            return None, "the waveform's start must be a number of seconds, at 0 or after"
        wave = {"rate": rate, "start": first, "peaks": wave["peaks"]}
    return {"start": start, "end": end, "texts": texts, "kind": kind, "wave": wave}, None


def wave_slice(wave, start, end):
    """The numbers of a recorded waveform ({rate, start, peaks}: the k-th
    heard at start + k / rate) that fall in [start, end] -> (values, times),
    each time from `start`.  A number that is not one counts as silence --
    the page's JSON writes a lost one as null -- and so does one that is no
    float at all, an integer hundreds of digits long."""
    rate, first, peaks = float(wave["rate"]), float(wave.get("start") or 0), wave["peaks"]
    lo = max(0, int(math.ceil((start - first) * rate - 1e-6)))
    hi = min(len(peaks) - 1, int(math.floor((end - first) * rate + 1e-6)))
    values, times = [], []
    for k in range(lo, hi + 1):
        v = clips.number(peaks[k])
        values.append(v if v is not None and v > 0 else 0.0)
        times.append(min(end - start, max(0.0, first + k / rate - start)))
    return values, times


def estimate_answer(res, start, end, kind):
    """wavealign.estimate_pieces' answer, from the start of the stretch,
    made the door's: every time ABSOLUTE (`start` added) and to a hundredth,
    the first piece starting at exactly `start` -- the line in hand, which
    nothing may move -- and, for a video, each caption ending exactly where
    the next begins and the last at `end`.  Should a hundredth be too coarse
    for pieces crowded closer than that, the times keep a finer figure
    rather than collapse into one another."""
    got = res.get("pieces") or []
    for places in (2, 3, 6):
        r = lambda x: round(start + float(x), places)
        t0 = [start] + [r(p["t0"]) for p in got[1:]]
        if kind == "point":
            t1 = t0[1:] + [end]
        else:
            t1 = [min(end, r(p["t1"])) for p in got]
        fine = all(a < b for a, b in zip(t0, t1)) and \
            all(t1[i] <= t0[i + 1] for i in range(len(t0) - 1))
        if fine:
            break
    pieces = []
    for i, p in enumerate(got):
        c = float(p.get("confidence", 0) or 0)
        lo = start if i == 0 else round(start + float(p.get("t0_min", p["t0"])), places)
        hi = start if i == 0 else round(start + float(p.get("t0_max", p["t0"])), places)
        pieces.append({"t0": t0[i], "t1": t1[i],
                       "confidence": round(min(1.0, max(0.0, c)), 3),
                       "t0_min": min(lo, t0[i]), "t0_max": max(hi, t0[i])})
    return {"ok": True, "pieces": pieces,
            "confidence": round(min(1.0, max(0.0, float(res.get("confidence", 0) or 0))), 3),
            "anchored": int(res.get("anchored", 0) or 0),
            "boundaries": int(res.get("boundaries", max(0, len(pieces) - 1)) or 0),
            "words": int(res.get("words", 0) or 0),
            "method": str(res.get("method") or "wavealign")}


NARR_FORMAT = "parseh-narration/1"       # the export's manifest says what it is
# THE SHAPE OF A VIDEO'S waveform.json -- {"rate", "peaks"}, written by
# Handler._video_waveform and read by the player -- as a number
# (lib/version.py FORMATS); the file carries none.  RAISE IT when the shape
# changes so that the Parseh before this one would draw a video's sound wrong.
WAVEFORM_FORMAT = 1


def audio_files(d):
    """The audio files directly inside a directory, sorted."""
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return []
    return [os.path.join(d, n) for n in names
            if os.path.splitext(n)[1].lower() in AUDIO_EXTS
            and os.path.isfile(os.path.join(d, n))]


def timings_info(b):
    """What timings.json holds: how many subparagraphs, how many fixed by
    hand, and which audio it was made against."""
    out = {"subs": 0, "manual": 0, "audio": None}
    if not os.path.isfile(b.timings):
        return out
    try:
        with open(b.timings, encoding="utf-8") as f:
            doc = json.load(f)
    except ValueError:
        return out
    subs = doc.get("subs") or {}
    out["subs"] = len(subs)
    out["manual"] = sum(1 for v in subs.values()
                        if isinstance(v, dict) and v.get("src") == "manual")
    out["audio"] = doc.get("audio")
    return out


def narration_candidates(b):
    """Audio files that could be this book's narration, in the places earlier
    layouts of the toolbox kept them: the file timings.json names, the old
    audiobook/ directory at the root, the book's own directory, its audio/.
    Paths relative to the root, so the page can name one back and the
    server can check it is on this very list -- a path from outside never
    chooses a file."""
    seen, out = set(), []
    # EVERY RECORDING THE BOOK ALREADY HAS, not only the scalar -- which names
    # the FIRST record, so a book read in parts was offered its own second file
    # back under "found elsewhere", as though it were a stray somebody had left
    # in audio/.  Using it would have pointed book.json's audio at a file the
    # list already names.
    declared = {os.path.normpath(b.audio)} if b.audio else set()
    for n in b.narrations:
        if n["audio"]:
            declared.add(os.path.normpath(n["audio"]))

    def add(path, where):
        path = os.path.normpath(path)
        if path in seen or path in declared or not os.path.isfile(path):
            return
        if not (path + os.sep).startswith(ROOT + os.sep):
            return
        if os.path.splitext(path)[1].lower() not in AUDIO_EXTS:
            return
        seen.add(path)
        out.append({"path": os.path.relpath(path, ROOT).replace(os.sep, "/"),
                    "bytes": os.path.getsize(path), "where": where})
    ti = timings_info(b)
    if ti["audio"]:
        add(os.path.join(b.dir, ti["audio"]), "the file timings.json was made against")
    for f in audio_files(os.path.join(ROOT, "audiobook")):
        add(f, "the old audiobook/ directory")
    for f in audio_files(b.dir):
        add(f, "the book's own directory")
    for f in audio_files(os.path.join(b.dir, "audio")):
        add(f, "the book's audio/ directory")
    return out


def narration_id(records):
    """A name for a new recording that no other in the list wears."""
    used = {r.get("id") for r in records}
    k = 1
    while ("n%d" % k) in used:
        k += 1
    return "n%d" % k


def set_narrations(b, records):
    """Write book.json's list of recordings, and keep the old scalar true.

    THE SCALARS STILL MEAN WHAT THEY MEANT.  "audio" and "transcript" go on
    naming the first recording, so every tool that has only ever known one --
    Book.audio, has_audio, the library card, the bundle's three shapes --
    reads a book recorded in parts exactly as it reads a book recorded in one
    sitting.  A book left with a single whole-book recording is written back
    with no list at all, so its book.json is the file it always was.
    """
    recs = [{"id": r["id"], "audio": r.get("audio") or "",
             "transcript": r.get("transcript") or "",
             "from": r.get("from") or "", "to": r.get("to") or ""}
            for r in records]
    first = recs[0] if recs else None
    fields = {"audio": (first or {}).get("audio") or None}
    # THE TRANSCRIPT SCALAR IS WRITTEN ONLY WHEN THE FIRST RECORD HAS ONE, and
    # is otherwise not mentioned at all: set_book_meta updates the keys it is
    # given and leaves every other alone.  It used to be recomputed from the
    # first record on every write, and no door wrote a record's transcript, so
    # saving what a recording covers -- or removing another one -- quietly set
    # book.json's transcript back to null while the file sat there on disk.
    # Asking instead whether ANY record has one is the same bug a size smaller:
    # a transcript given to the SECOND recording would still blank the scalar.
    if (first or {}).get("transcript"):
        fields["transcript"] = first["transcript"]
    one_whole = (len(recs) == 1 and not recs[0]["from"] and not recs[0]["to"])
    fields["narrations"] = [] if one_whole else recs
    set_book_meta(b.dir, **fields)
    return recs


# THE DOORS THAT WRITE A BOOK OR A VIDEO, held one at a time per book and per
# video (TO-DO §3.10, lib/pathlock.py).  Not here: the doors that only read
# (a lookup, a word line proposed, a prompt made), cut a clip, estimate, or
# start a job that runs on after the answer (__narration/align).
BOOK_WRITES = ("__save/", "__narration/transcript", "__narration/restore",
               "__narration/spread", "__narration/region", "__narration/remove",
               "__reading/", "__struct/", "__edit/", "__region/apply", "__divide/",
               "__variety")
VIDEO_WRITES = ("/api/edit", "/api/region/apply", "/api/editmeta", "/api/divide",
                "/api/times", "/api/reflow", "/api/variety")


def set_book_meta(book_dir, **fields):
    """book.json with these fields set -- e.g. where the narration is."""
    p = os.path.join(book_dir, "book.json")
    with pathlock.held(book_dir):           # one writer at a time (TO-DO §3.10)
        with open(p, encoding="utf-8") as f:
            meta = json.load(f)
        meta.update(fields)
        tmp = pathlock.tmp(p)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, p)

def set_variety(json_path, lang, variety):
    """A book.json's or a video.json's `variety` set to `variety` -- one the
    language has (lib/languages.py) -- or taken out for the standard language
    ("" or "standard"); every other field as it was.  -> the key, or ""."""
    import draft
    L = languages.get(lang)
    want = draft._variety(L, variety)            # refuses a key the language has not (ValueError)
    with pathlock.held(os.path.dirname(os.path.abspath(json_path))):     # TO-DO §3.10
        with open(json_path, encoding="utf-8") as f:
            meta = json.load(f)
        meta.pop("variety", None)
        meta.update(want)
        tmp = pathlock.tmp(json_path)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, json_path)
    return want.get("variety", "")


def variety_answer(lang, got):
    """What a dictionary panel's variety row is drawn from: the one chosen and
    every one the language has (none: the panel shows no row)."""
    L = languages.LANGS.get(lang)
    return {"ok": True, "variety": got or "",
            "standard_name": (L.standard_name or L.name) if L else "",
            "varieties": [{"key": v["key"], "name": v.get("name") or v["key"]} for v in (L.varieties if L else [])]}


def corpus_variety(code, variety, gloss):
    """What the translated sentences of a text's variety are, for the dictionary panel's plain line -- None for a
    text in the standard language.  {key, name, standard_name, have: installed here, offered: Tatoeba has enough of
    them to be worth a download (getcorpus.VARIETY_FLOOR), counted: how many it had, about: the installed one's
    meta}.  The panel says "none yet" from this, rather than drawing an empty block."""
    L = languages.LANGS.get(code)
    V = L.with_variety(variety) if (L and variety) else None
    if not V or not V.variety:
        return None
    import getcorpus
    have = corpus.available(V.key, gloss)
    offered, counted = getcorpus.offered(V.key, gloss)
    about = corpus.about(V.key, gloss) if have else {}
    return {"key": V.variety, "name": V.variety_name, "standard_name": L.standard_name or L.name,
            "have": have, "offered": offered, "counted": counted, "floor": getcorpus.VARIETY_FLOOR,
            "pairs": int(about.get("pairs") or 0) if have else 0, "about": about}


def chunk_way(body):
    """Which way a request asked for its text to be cut.

    A body that says nothing gets the way this toolbox has always cut a draft
    -- one chunk per sentence -- because that is what every book and video
    made before this existed holds, and a default that quietly re-chunked
    them would be handing somebody a different edition than the one they had.
    """
    want = (body or {}).get("how") or chunker.DEFAULT_WAY
    return want if want in chunker.WAYS else chunker.DEFAULT_WAY


# How much of a chunk's text one lookup reads, and how much one word line
# proposal will cut.  A chunk is a phrase; a paragraph pasted into one is
# looked up this far and no further, and is not handed to an analyzer whole.
LOOKUP_TEXT = 400
PROPOSE_TEXT = 4000
# The analyzers behind a proposal are one tokenizer each, cached in lib/words.py
# and shared by every request thread, and none of them promises to be safe for
# two threads at once; a proposal is a click, so they take turns.
WORDS_LOCK = threading.Lock()


def word_pieces(line, cap=LOOKUP_TEXT):
    """A chunk's word line as lookup's pieces: [{"word": surface, "at": k}]
    in written order, `k` the word's place among the line's words, or None
    where there is no line to go by -- not text, empty, or not a word line
    at all, which is then looked up as if it were absent.

    A word with no letter, mark or figure in it (`、`, `「`) is left out: it
    is nothing to look up -- which is why a piece carries `at`, since its
    own index no longer says which word it is.  The words are kept as far as
    LOOKUP_TEXT characters of text reach, the same cap the text itself is
    given.
    """
    if not isinstance(line, str) or len(line) > PROPOSE_TEXT * 10:
        return None                     # longer than any chunk's, readings and all
    try:
        pairs = wordline.parse(line)
    except wordline.WordsError:
        return None
    if not pairs:
        return None
    out, used = [], 0
    for k, (surface, _reading) in enumerate(pairs):
        used += len(surface)
        if used > cap:
            break
        if any(unicodedata.category(ch)[0] in "LMN" for ch in surface):
            out.append({"word": surface, "at": k})
    return out


ADDRESSES = []                          # filled at startup, shown on the hub

# WHAT THIS RUN IS BOUND TO, and what it is to be bound to next.  The Network
# page can move the server while it is running (lib/settingspage.py): the
# request that saves writes here and asks the current server to stop, and
# main's loop -- the only place that binds or closes a socket -- builds the
# next one from it.  `forced_host` is --host or --local, which belong to this
# run and are not overruled by a page.
RUN = {"host": "", "port": 0, "scheme": "https", "forced_host": "", "again": False}


def static_ok(path):
    """May this address be answered with a file off the disk?

    ASKED OF THE DECODED PATH, because that is the one the file is finally
    found by.  This used to split the address as it arrived on the wire,
    where `%2e%2e` is not a component beginning with a dot and passed the
    test -- and then `translate_path` unquoted it, `posixpath.normpath`
    collapsed `/youtube/videos/../../serve.py` to `/serve.py`, and the
    result was resolved against the toolbox root.  Every file in the project
    was readable that way, `.tls/key.pem` included, while the same address
    written without the encoding was refused.  A guard and a resolver that
    disagree about what the path says are a guard that does not hold.
    """
    dec = urllib.parse.unquote(path)
    parts = [p for p in dec.split("/") if p]
    if any(p.startswith(".") or p == "__pycache__" for p in parts):
        return False
    if dec in STATIC_FILES:
        return True
    return dec.startswith(STATIC_PREFIXES)


def esc(s):
    return ytpages.esc(s)


def _unlink_quietly(path):
    """A temporary file removed, if it is still there."""
    try:
        os.unlink(path)
    except OSError:
        pass


def byte_range(header, size):
    """One `Range: bytes=a-b | a- | -n` against a file of `size` bytes ->
    (first, last) inclusive, or None when nothing of the file is in it (a
    416).  A header that is not a byte range at all raises ValueError, and
    both handlers then IGNORE the header and answer the whole file, as RFC
    9110 14.2 has a server do with a range unit it does not know (and as
    send_file did with every Range before it honoured them).  A list of
    ranges is answered with its first, which is all a media element ever
    asks for."""
    m = re.match(r"bytes=(\d*)-(\d*)", (header or "").strip())
    if not m:
        raise ValueError("not a byte range: %r" % header)
    s, e = m.group(1), m.group(2)
    if s == "":
        start, end = max(0, size - int(e or 0)), size - 1
    else:
        start = int(s)
        end = int(e) if e else size - 1
    end = min(end, size - 1)
    if start > end or start >= size:
        return None
    return start, end


# ------------------------------------------------------------------ the hub
def book_stats():
    """One record per book for the hub: what the built reader says about
    itself, plus the language and the reader's address (the book sits
    under its language folder, so the href is books/<folder>/<slug>/)."""
    out = []
    for b in booklib.all_books():
        st = make_index.stats(b)
        out.append({"slug": b.slug, "title": b.title, "latin": b.title_latin,
                    "lang": b.language, "href": "/books/%s/reader/" % b.rel_from_books(),
                    "built": st.get("built", False), "subs": st.get("subs", 0),
                    "timed": st.get("timed", 0), "audio": b.has_audio})
    return out


def lang_counts(bks, yt, docs, dk=None):
    """How much there is per language, for the hub's chip row and the
    counts on its doors: {code: {"books", "videos", "channels", "docs",
    "decks", "due"}}.

    The videos come from ytpages.stats()["by_lang"]; a stats() without it
    (the player before it learned languages) is read as all-Persian, so the
    hub never shows fewer videos than there are.  A studio document's
    language is its front matter's `target`, Persian when it has none.  The
    exercise decks come from decks.hub_stats()["by_lang"] (`dk`), where a
    deck's language is the folder it lives in."""
    out = {L.code: {"books": 0, "videos": 0, "channels": 0, "docs": 0,
                    "decks": 0, "due": 0}
           for L in languages.LANGS.values()}

    def rec(code):
        return out[languages.get_or_default(code).code]
    for b in bks:
        rec(b["lang"])["books"] += 1
    by = yt.get("by_lang") if isinstance(yt, dict) else None
    if isinstance(by, dict) and by:
        for code, d in by.items():
            d = d if isinstance(d, dict) else {}
            r = rec(code)
            r["videos"] += int(d.get("videos") or 0)
            r["channels"] += int(d.get("channels") or 0)
    else:
        r = rec(languages.DEFAULT)
        r["videos"] += int(yt.get("videos") or 0)
        r["channels"] += int(yt.get("channels") or 0)
    for m in docs:
        rec((m or {}).get("target"))["docs"] += 1
    by = (dk or {}).get("by_lang") if isinstance(dk, dict) else None
    for code, d in (by.items() if isinstance(by, dict) else ()):
        d = d if isinstance(d, dict) else {}
        r = rec(code)
        r["decks"] += int(d.get("decks") or 0)
        r["due"] += int(d.get("due") or 0)
    return out


def n(k, one, many=None):
    many = many or one + "s"
    return "%d %s" % (k, one if k == 1 else many)


def count_tag(counts, key, fmt, total, on=True):
    """A count on a door, told to follow the language chips.

    The tag reads the total, and carries the same count per language in
    data-counts -- {"all": "12 videos", "fa": "3 videos", ...} -- which
    parseh.js writes into it when a chip is picked.  A door used to say its
    total and then, in grey, one tag per language that had any; now the one
    number answers for whichever language is chosen, and says 0 for a
    language with nothing rather than leaving it out.

    `total` is given rather than summed over the languages, because the two
    differ: a channel with videos in two languages is one channel in the
    total and one in each of those languages."""
    per = {"all": fmt(int(total))}
    for L in languages.LANGS.values():
        per[L.code] = fmt(int(counts[L.code][key]))
    # data-count-kind says WHAT is counted, so that a phone with the computer
    # away can hide the counts the clock makes wrong (what is due today) and
    # keep the ones that stay true (how many books there are) -- lib/keep.js,
    # which would otherwise have to match the words in the tag
    return '<span class="tag%s" data-count-kind="%s" data-counts="%s">%s</span>' % (
        " on" if on else "", esc(str(key)), esc(json.dumps(per, sort_keys=True)),
        esc(per["all"]))


def later_inbox(by="", receipts=False):
    """THE APP'S INBOX (lib/later.py take_inbox, a0.7.1): what Android's share
    sheet left there, taken -- at start, on the app's poke, and when the Review
    later page or the hub is served (a listdir when there is nothing).  No inbox
    (the app mode off, or none given): nothing, ever."""
    box = appmode.inbox()
    if not box:
        return []
    try:
        return later.take_inbox(box, by or appmode.name(), receipts=receipts)
    except Exception:                                     # noqa: BLE001 -- a page is never lost to it
        traceback.print_exc()
        return []


def later_tag():
    """What the Review later door says: how many chunks are flagged, told to
    follow the language chips like every other count on the hub -- a chip
    answers with how many of ITS language's chunks are flagged -- and "nothing
    marked yet" where there are none.  The flags are the person's own (lib/
    later.py), and a phone that flagged some away from the computer sends them
    when it can, so this is what the computer holds."""
    try:
        per, total = later.by_language()
    except Exception:
        per, total = {}, 0
    counts = {L.code: {"later": per.get(L.code, 0)} for L in languages.LANGS.values()}
    return count_tag(counts, "later", lambda k: n(k, "chunk") if k else "nothing marked yet",
                     total, on=total > 0)


def mode_switch():
    """The switch between the browser and the mobile interface, for a page's
    top bar (lib/mobile.py writes it, for its own pages too)."""
    return mobile.mode_switch()


# A PERSONAL STORE THAT COULD NOT BE READ (TO-DO §2.29, lib/storeguard.py).
# Every store of the person's in config/ sets a file that does not parse
# aside under a dated name before its first write, instead of writing over
# it; the hub says so, in plain words, until somebody has read it.
def damaged_folders():
    stores = (prefs.STORE, network.STORE, prompts.STORE, latexthemes.STORE,
              lmlikelihoodconfig.CONFIG, updater.store(ROOT))
    return sorted(set(os.path.dirname(os.path.abspath(str(p))) for p in stores)
                  | {os.path.abspath(os.path.join(ROOT, "config"))})


def damaged_notice():
    try:
        rows = storeguard.found(damaged_folders())
    except Exception:       # noqa: BLE001 -- a notice must never stop the hub
        return ""
    if not rows:
        return ""

    def where(path):
        rel = os.path.relpath(path, ROOT)
        return path if rel.startswith("..") else rel.replace(os.sep, "/")
    items = "".join(
        "<li>On %s, %s could not read <code>%s</code> (%s). The file is kept, as it was, "
        "under the name <code>%s</code>, and %s started that store fresh.</li>"
        % (esc(r["at"]), NAME, esc(where(os.path.join(r["folder"], r["store"]))),
           esc(storeguard.WHAT.get(r["store"], "one of your settings")), esc(where(r["path"])), NAME)
        for r in rows)
    names = esc(json.dumps([r["name"] for r in rows]))
    one = len(rows) == 1
    return """<section class="hub-damaged" role="alert" data-damaged="%(names)s"
  style="border:2px solid var(--warn);border-radius:8px;padding:.6rem 1rem;margin:.6rem 0 1rem;text-align:start">
  <p style="margin:.2rem 0"><b>%(n)s of your files could not be read, and %(name)s did not write over %(them)s.</b></p>
  <ul style="margin:.3rem 0 .5rem">%(items)s</ul>
  <p style="margin:.2rem 0">What was in %(them)s is still there, in the %(name)s folder: open %(them)s with any
  text editor to see what can be saved. %(name)s goes on without %(them)s.</p>
  <p style="margin:.4rem 0 .2rem"><button type="button" class="parseh-btn" data-damaged-seen>I have read this</button></p>
  <script>
  (function () {
    var b = document.querySelector('[data-damaged-seen]');
    if (!b) return;
    b.addEventListener('click', function () {
      var box = b.closest('[data-damaged]');
      fetch('/__damaged/seen', {method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({names: JSON.parse(box.getAttribute('data-damaged'))})})
        .then(function (r) { return r.json(); })
        .then(function (j) { if (j.ok) box.remove(); else b.textContent = j.error || 'not marked'; })
        .catch(function () { b.textContent = 'not marked: the computer did not answer'; });
    });
  })();
  </script>
</section>""" % {"names": names, "items": items, "name": NAME,
                 "n": "One" if one else str(len(rows)), "them": "it" if one else "them"}


def hub_books():
    return [{"lang": b.language} for b in booklib.all_books()]


def hub_counts():
    bks = hub_books()
    try:
        yt = ytpages.stats()
    except Exception:
        yt = {"channels": 0, "videos": 0, "decks": 0, "cards": 0}
    try:
        docs = store.hub_docs()
    except Exception:
        docs = []
    try:
        dk = studio.decks.hub_stats()
    except Exception:
        dk = {"decks": 0, "due": 0, "by_lang": {}}
    counts = lang_counts(bks, yt, docs, dk)
    ndocs = len(docs)
    # THE WORDS DOOR'S DUE COUNT (a0.8.0): learning steps and reviews due today over every pair, each
    # counted under the language being learned (a dialect under its language), as a deck's due count is
    try:
        ws = wordstore.hub_stats()
    except Exception:
        traceback.print_exc()
        ws = {"due": 0, "by_pair": {}}
    wcounts = {L.code: {"due": 0} for L in languages.LANGS.values()}
    for name, row in ws["by_pair"].items():
        code = languages.get_or_default(name.rpartition("-")[0]).code
        if code in wcounts:
            wcounts[code]["due"] += int(row.get("due") or 0)

    # the chip row counts everything a language has, over the four doors
    # and the Words door's pairs (a language with only words has its chip:
    # a0.8.8); selector None: on the hub the chips only record the
    # preference, the index pages behind each door do the filtering
    totals = {c: d["books"] + d["videos"] + d["docs"] + d["decks"] for c, d in counts.items()}
    try:
        for name in wordstore.hub_pairs(ws["by_pair"]):
            totals[languages.get_or_default(name.rpartition("-")[0]).code] += 1
    except Exception:
        traceback.print_exc()
    row = languages.chips_html(totals, selector=None)
    # the mobile layout's own row: the same chips, laid in one line that
    # scrolls sideways (lib/mobile.css reads the second class)
    mrow = languages.chips_html(totals, cls="parseh-langs m-langs", selector=None)
    return {"row": row, "mrow": mrow,
       # The four doors' counts are whole tags, each carrying what every
       # language has: pick a chip and they say that language's number.
       "nbooks": count_tag(counts, "books", lambda k: n(k, "book"), len(bks)),
       "nvid": count_tag(counts, "videos", lambda k: n(k, "video"),
                         int(yt.get("videos") or 0)),
       "nchan": count_tag(counts, "channels", lambda k: n(k, "channel"),
                          int(yt.get("channels") or 0), on=False),
       "ndocs": count_tag(counts, "docs", lambda k: n(k, "document"), ndocs),
       "nxdecks": count_tag(counts, "decks", lambda k: n(k, "deck"),
                            int(dk.get("decks") or 0)),
       "nxdue": count_tag(counts, "due", lambda k: "%d due" % k,
                          int(dk.get("due") or 0), on=False),
       "nwdue": count_tag(wcounts, "due", lambda k: "%d due" % k, int(ws.get("due") or 0), on=False),
       # the chunks flagged to review later: one count, whatever the chips say
       # until one is picked (a0.5.0)
       "nlater": later_tag(),
       "ncards": n(int(yt.get("cards") or 0), "card"),
       "ndecks": n(int(yt.get("decks") or 0), "deck"),
       "dicttags": dict_tags(), "nclips": clip_tags()}


# THE HUB'S DOORS (a0.8.7, the coordinator's 12-25 order for the owner's rehearsal): WHICH doors, in WHICH order and
# HOW MANY TO A ROW are said here and nowhere else -- the computer's hub and the mobile one (the app's too) are drawn
# from it.  Eight doors: four to a row on a wide page, two on a narrow one and in the app's phone form, so the grid is
# always full.  A door whose page is not on this Parseh is left out (the Dictionary until its door is merged:
# HUB_HAS).  Each door is (the browser hub's tile, the mobile hub's tile); its %(...)s counts are filled by hub_page.
HUB_ORDER = ("books", "videos", "texts", "words", "dictionary", "studio", "exercises", "later")
HUB_ROWS = {"wide": 4, "narrow": 2}
HUB_HAS = {"dictionary": "dictdoor"}       # a door drawn only where this module of lib/ is there
HUB_DOORS = {
    "books": ("""\
    <a class="door" href="/books/">
      <div class="dfa" lang="fa" data-lang="fa">&#x6A9;&#x62A;&#x627;&#x628;&#x200C;&#x647;&#x627;</div>
      <div class="dname">Books</div>
      <div class="dwhat">Ilya Frank reading editions: the text in small
      chunks, each with its gloss, the audiobook playing in step.</div>
      <div class="tags">%(nbooks)s</div>
    </a>
""", """\
      <a class="m-door" href="/books/">
        <div class="m-dtext">
          <div class="m-dname">Books</div>
          <div class="m-dwhat">Reading editions, the narration in step</div>
          <div class="m-tags">%(nbooks)s</div>
        </div>
        <div class="m-dfa" lang="fa" data-lang="fa">&#x6A9;&#x62A;&#x627;&#x628;&#x200C;&#x647;&#x627;</div>
      </a>
"""),
    "videos": ("""\
    <a class="door" href="/youtube/">
      <div class="dfa" lang="fa" data-lang="fa">&#x648;&#x6CC;&#x62F;&#x6CC;&#x648;&#x647;&#x627;</div>
      <div class="dname">Videos</div>
      <div class="dwhat">YouTube videos with the whole transcript underneath,
      every phrase glossed; click a line to replay it.</div>
      <div class="tags">%(nvid)s%(nchan)s</div>
    </a>
""", """\
      <a class="m-door" href="/youtube/">
        <div class="m-dtext">
          <div class="m-dname">Videos</div>
          <div class="m-dwhat">The transcript under the video, every line glossed</div>
          <div class="m-tags">%(nvid)s%(nchan)s</div>
        </div>
        <div class="m-dfa" lang="fa" data-lang="fa">&#x648;&#x6CC;&#x62F;&#x6CC;&#x648;&#x647;&#x627;</div>
      </a>
"""),
    "texts": ("""\
    <a class="door" href="/texts/">
      <div class="dfa" lang="fa" data-lang="fa">&#x645;&#x62A;&#x646;&#x200C;&#x647;&#x627;</div>
      <div class="dname">Texts</div>
      <div class="dwhat">Something short pasted &mdash; a message, a paragraph, a news item &mdash;
      glossed chunk by chunk, shown as the player shows captions.</div>
    </a>
""", """\
      <a class="m-door" href="/texts/">
        <div class="m-dtext">
          <div class="m-dname">Texts</div>
          <div class="m-dwhat">Something short pasted, glossed chunk by chunk</div>
        </div>
        <div class="m-dfa" lang="fa" data-lang="fa">&#x645;&#x62A;&#x646;&#x200C;&#x647;&#x627;</div>
      </a>
"""),
    "studio": ("""\
    <a class="door" href="/studio/">
      <div class="dfa" lang="fa" data-lang="fa">&#x62F;&#x641;&#x62A;&#x631;</div>
      <div class="dname">Studio</div>
      <div class="dwhat">Answers from an LLM, typeset: a library of notes on the
      language, read on screen, annotated by hover, or built into a verified PDF.</div>
      <div class="tags">%(ndocs)s</div>
    </a>
""", """\
      <a class="m-door" href="/studio/">
        <div class="m-dtext">
          <div class="m-dname">Studio</div>
          <div class="m-dwhat">%(studiowhat)s</div>
          <div class="m-tags">%(ndocs)s</div>
        </div>
        <div class="m-dfa" lang="fa" data-lang="fa">&#x62F;&#x641;&#x62A;&#x631;</div>
      </a>
"""),
    "exercises": ("""\
    <a class="door" href="/exercises/">
      <div class="dfa" lang="fa" data-lang="fa">&#x62A;&#x645;&#x631;&#x6CC;&#x646;&#x200C;&#x647;&#x627;</div>
      <div class="dname">Exercises</div>
      <div class="dwhat">Decks of studio exercises, studied like Anki cards: each
      comes back when it is due, sooner when it was hard.</div>
      <div class="tags">%(nxdecks)s%(nxdue)s</div>
    </a>
""", """\
      <a class="m-door" href="/exercises/">
        <div class="m-dtext">
          <div class="m-dname">Exercises</div>
          <div class="m-dwhat">Decks to study, each card when it is due</div>
          <div class="m-tags">%(nxdecks)s%(nxdue)s</div>
        </div>
        <div class="m-dfa" lang="fa" data-lang="fa">&#x62A;&#x645;&#x631;&#x6CC;&#x646;&#x200C;&#x647;&#x627;</div>
      </a>
"""),
    "words": ("""\
    <a class="door" href="/words/">
      <div class="dfa" lang="fa" data-lang="fa">&#x648;&#x627;&#x698;&#x647;&#x200C;&#x647;&#x627;</div>
      <div class="dname">Words</div>
      <div class="dwhat">Vocabulary by level and topic, from sentences people translated:
      each word comes back when it is due.</div>
      <div class="tags">%(nwdue)s</div>
    </a>
""", """\
      <a class="m-door" href="/words/">
        <div class="m-dtext">
          <div class="m-dname">Words</div>
          <div class="m-dwhat">Vocabulary by level and topic, from sentences people translated</div>
          <div class="m-tags">%(nwdue)s</div>
        </div>
        <div class="m-dfa" lang="fa" data-lang="fa">&#x648;&#x627;&#x698;&#x647;&#x200C;&#x647;&#x627;</div>
      </a>
"""),
    "later": ("""\
    <a class="door" href="/later/">
      <div class="dfa" lang="fa" data-lang="fa">&#x628;&#x639;&#x62F;&#x627;&#x64B;</div>
      <div class="dname">Review later</div>
      <div class="dwhat">The chunks you flagged while reading or watching, to come
      back to: go to each one in its book or video, test yourself on them, or make
      the cards.</div>
      <div class="tags">%(nlater)s</div>
    </a>
""", """\
      <a class="m-door" href="/later/">
        <div class="m-dtext">
          <div class="m-dname">Review later</div>
          <div class="m-dwhat">The chunks you flagged, to come back to</div>
          <div class="m-tags">%(nlater)s</div>
        </div>
        <div class="m-dfa" lang="fa" data-lang="fa">&#x628;&#x639;&#x62F;&#x627;&#x64B;</div>
      </a>
"""),
    "dictionary": ("""\
    <a class="door" href="/dictionary/">
      <div class="dfa" lang="fa" data-lang="fa">&#x641;&#x631;&#x647;&#x646;&#x6AF;</div>
      <div class="dname">Dictionary</div>
      <div class="dwhat">Look a word up in dictionaries written in the language you read, and have an
      entry translated or glossed; online dictionaries too, when you press.</div>
    </a>
""", """\
      <a class="m-door" href="/dictionary/">
        <div class="m-dtext">
          <div class="m-dname">Dictionary</div>
          <div class="m-dwhat">Look a word up, here or online</div>
        </div>
        <div class="m-dfa" lang="fa" data-lang="fa">&#x641;&#x631;&#x647;&#x646;&#x6AF;</div>
      </a>
"""),
}


def hub_doors(layout):
    """The hub's doors for one layout ("browser" | "mobile"), in HUB_ORDER, those whose page is here."""
    import importlib.util
    out = []
    for key in HUB_ORDER:
        need = HUB_HAS.get(key)
        if need and importlib.util.find_spec(need) is None:
            continue
        out.append(HUB_DOORS[key][0 if layout == "browser" else 1])
    return "\n".join(out) + "\n"


def hub_rows_style():
    """The row counts as CSS custom properties on the two grids (lib/parseh.css, lib/mobile.css read them)."""
    return "--hub-wide:%d;--hub-narrow:%d" % (HUB_ROWS["wide"], HUB_ROWS["narrow"])



def hub_page():
    # Slots occupy the usual tag and chip rows while the shelves answer. Both
    # layouts ask once and keep their normal chip handlers and tab order.
    slots = {key: '<template data-hub-count="%s"></template>' % key for key in
             ("row", "mrow", "nbooks", "nvid", "nchan", "ndocs", "nxdecks", "nxdue", "nwdue",
              "nlater", "ncards", "ndecks", "dicttags", "nclips")}
    # The first four doors wrap their pills on narrow grids. Size an invisible
    # pill with the same font and padding so an arriving number keeps its row.
    for key, label in (("nbooks", "books"), ("nvid", "videos"), ("nchan", "channels"),
                       ("ndocs", "documents"), ("nxdecks", "decks"), ("nxdue", "due"),
                       ("nwdue", "due"), ("nlater", "chunks")):
        slots[key] += '<span class="tag" data-count-placeholder="00 %s" aria-hidden="true"></span>' % label
    addrs = "".join("<code>%s</code>" % esc(a) for a in ADDRESSES)
    # The brand and the door glyphs are the toolbox's own name and are
    # Persian whatever is being learned: they say so with data-lang, which
    # is what gives them the nastaliq face now that the stylesheet takes the
    # face from the element's language.
    #
    # TWO LAYOUTS IN ONE PAGE.  Everything marked data-layout="browser" is
    # the hub as it has always been; everything marked data-layout="mobile"
    # is the mobile interface's hub (docs/mobile.md), and lib/mobile.css
    # shows one or the other by <html data-mode>, which parseh.js sets in
    # <head> -- so switching is instant, needs no reload, and never flashes
    # the other layout.  The mobile one is for reading and studying: its
    # doors are the four that open something to read, and nothing on it
    # administers anything (no Anki sync, no clip tray, no dictionary setup,
    # no stop button, no addresses).  The body says data-mobile-page, so in
    # the mobile mode its links go to a page's mobile version wherever one
    # exists (Parseh.mode.route) and to the browser page otherwise.
    # #hub-activity, at the top of the one <main>, is shown in both.
    return """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(name)s</title>
%(apphead)s
<link rel="stylesheet" href="/lib/parseh.css">
<link rel="stylesheet" href="/lib/langs.css">
<link rel="stylesheet" href="/lib/mobile.css">
<script src="/lib/parseh.js"></script>
<!-- keeping, the offline chip, and the swap that fills a shell page in when
     the computer's fresh answer lands (lib/keep.js).  Loaded here in BOTH
     modes, as the studio's templates load it: the hub is answered from the
     phone's copy whichever interface is on, so both need the swap. -->
<script src="/lib/keep.js" defer></script>
<script src="/lib/shelfcounts.js" defer></script>
%(lastknown)s
</head><body class="index" data-mobile-page>
<div class="parseh-bar" data-layout="browser">
  <a class="home" href="/"><span class="glyph" lang="fa">&#x67E;</span><span class="word">%(name)s</span></a>
  <span class="where">the hub</span>
  <span class="sp"></span>
  %(modes)s
  <a class="parseh-btn" href="/guide/" title="the guide: how to use Parseh">guide</a>
  <button type="button" data-parseh-theme title="theme">&#9680;</button>
  <button type="button" class="stop" data-parseh-stop title="stop the server">&#9211;<span class="word"> stop</span></button>
</div>
<div class="parseh-bar m-bar" data-layout="mobile">
  <a class="home" href="/"><span class="glyph" lang="fa">&#x67E;</span><span class="word">%(name)s</span></a>
  <span class="sp"></span>
  %(modes)s
  <button type="button" data-parseh-theme title="theme">&#9680;</button>
</div>
<main class="hub">
  <div id="hub-activity"></div>
  %(damaged)s
  <div class="hub-browser" data-layout="browser">
  <div class="brand"><span class="fa" lang="fa" data-lang="fa">&#x67E;&#x627;&#x631;&#x633;&#x647;</span><span class="lat">%(name)s</span></div>
  %(row)s
  <div class="doors" style="@@HUBROWS@@">
@@DOORS@@  </div>
  <div class="row2">
    <a class="door wide" href="/anki/sync/">
      <div class="dname">&#8646; Anki</div>
      <div class="dwhat">The card store both readers write into. Made cards all
      week? Sync your Anki edits home here <i>before</i> you rebuild a deck.</div>
      <div class="tags"><span class="tag on">%(ncards)s</span><span class="tag">%(ndecks)s</span></div>
    </a>
    <a class="door wide" href="/clips/">
      <div class="dname">&#9986; The clip tray</div>
      <div class="dwhat">The recordings cut for cards and the frames captured
      for them, waiting to go onto one. Play them, and delete the ones no card
      needs any more.</div>
      <div class="tags">%(nclips)s</div>
    </a>
    <!-- Settings (TO-DO §1.1, §3.3): in the browser layout only, as the stop
         button and the Anki sync are, because the mobile hub administers
         nothing (docs/mobile.md).  The page itself opens on a phone. -->
    <a class="door wide" href="/settings/">
      <div class="dname">&#9881; Settings</div>
      <div class="dwhat">Who may reach %(name)s &mdash; this computer, a VPN, the
      Wi-Fi &mdash; letting a phone in with a code, the port, and the certificate;
      and updating %(name)s to another version.</div>
      <div class="tags"><span class="tag on">%(reach)s</span></div>
    </a>
    <a class="door wide" href="/settings/reading-help/">
      <div class="dname">&#128269; Reading what nobody has glossed</div>
      <div class="dwhat">A book or a video whose glosses are not written yet is
      still readable: get a dictionary for its language, and look the words of
      a chunk up where nobody has glossed it.</div>
      <div class="tags">%(dicttags)s</div>
    </a>
  </div>
  <div class="foot">
    Reachable at <span class="addr">%(addrs)s</span>
    &mdash; from %(reach)s (<a href="/settings/network/">change who</a>).
    This computer opens %(name)s at <code>%(home)s</code>, with no warning; another
    device&rsquo;s browser warns once about the certificate: it is ours, accept it.<br>
    The &#9211; stop button at the top of a page stops the server. A book is built
    from its card on the library page, and a video added from the video index;
    <a href="/guide/">the guide</a> has the rest.<br>
    %(name)s <span class="ver">%(version)s</span> is free software, under the GNU GPL,
    version 3 or later; the fonts and the data it uses keep their own licences:
    <a href="/licences/">licences</a>.<br>
    %(made)s
  </div>
  </div>
  <div class="hub-mobile" data-layout="mobile">
    <div class="m-brand"><span class="fa" lang="fa" data-lang="fa">&#x67E;&#x627;&#x631;&#x633;&#x647;</span><span class="lat">%(name)s</span></div>
    %(mrow)s
    <nav class="m-doors" aria-label="the toolbox" style="@@HUBROWS@@">
@@MDOORS@@    </nav>
    <div class="m-more-doors">
    %(msettings)s<a class="m-door m-guide" href="/guide/">
      <div class="m-dtext">
        <div class="m-dname">Guide</div>
        <div class="m-dwhat">How the toolbox works</div>
      </div>
      <div class="m-dfa" lang="fa" data-lang="fa">&#x631;&#x627;&#x647;&#x646;&#x645;&#x627;</div>
    </a>
    <!-- installing the mobile interface as an app (lib/mobile.py,
         install_page); not drawn inside the app itself (lib/mobile.css) -->
    <a class="m-door m-guide m-appdoor" href="/m/install/">
      <div class="m-dtext">
        <div class="m-dname">As an app</div>
        <div class="m-dwhat">On the home screen, on the whole screen</div>
      </div>
      <img class="m-dicon" src="/lib/icons/parseh-192.png" width="44" height="44" alt="">
    </a>
    </div>
    <!-- GETTING READY (TO-DO §0, the third block of 2026-09-23), AT THE FOOT
         AND NOT ABOVE THE DOORS.  The app fetches its pages just after it is
         installed and says how far it has got -- but a line that appears and
         goes at the top pushed every door down and let them spring back a
         moment later, under a thumb that was already reaching for one (the
         owner, on his phone).  At the foot it says the same thing and moves
         nothing anybody is aiming at. -->
    <p data-parseh-warm role="status" hidden></p>
    <p class="m-foot">Free software, GPL 3 or later &middot; <a href="/licences/">Licences</a></p>
    <!-- WHICH PARSEH THIS IS (TO-DO §16.1), on a line of its own under the
         licence: the line above is a finger's height, and one more phrase
         in it would wrap on a phone.  The hub is in the phone's offline
         shell, so away from the computer it says the version last fetched. -->
    <p class="m-ver">%(name)s %(version)s</p>
    <!-- THE FOOT'S TWO LINKS (lib/author.py), the last line of the hub, and
         nothing else in it: GitHub, which is Parseh's own repository, and the
         author's website; each a finger's height, side by side and wrapping
         when the screen is too narrow for both.  Its own class, not m-foot:
         the licence line's is pinned as it was. -->
    <p class="m-by">%(mby)s</p>
  </div>
</main>
</body></html>
""".replace("@@DOORS@@", hub_doors("browser")).replace("@@MDOORS@@", hub_doors("mobile")).replace(
        "@@HUBROWS@@", hub_rows_style()) % {"name": NAME, "version": version.VERSION, "damaged": damaged_notice(),
       **slots, "modes": mode_switch(), "apphead": mobile.app_head(),
       # the counts the last launch knew, drawn before the fresh ones come (lib/lastknown.py; app mode only)
       "lastknown": lastknown.tag("hub-counts"),
       # Settings in the app (a0.7.1, lib/appsettings.py): the app mode's only
       "msettings": appsettings.hub_door(),
       # the Studio door's line (review lane F1, section I): on a device the studio is where documents are written too
       "studiowhat": ("Documents you read and write" if appmode.on() else "Notes on the language, to read"),
       "addrs": addrs,
       "home": esc(localhttp.home(RUN["port"] or network.settings()["port"])),
       # who may reach this Parseh, in the words the Settings page uses: the
       # hub is where somebody looks before they wonder why their phone
       # cannot open it (lib/settingspage.py)
       "reach": esc(settingspage.doors_said(network.settings())),
       # who made it: the three links, on the browser foot's last line and,
       # each a finger's height, under the mobile hub's version -- GitHub is
       # Parseh's own repository, then Parseh's website, then his
       "made": author.foot_links(project.GITHUB_URL, project.NAME, project.WEBSITE_URL),
       "mby": author.foot_row(project.GITHUB_URL, project.NAME, project.WEBSITE_URL)}


def clip_tags():
    """What the clip tray's door says: how many clips wait in it."""
    try:
        k = len(clips.listing())
    except Exception:
        k = 0
    return '<span class="tag%s">%s</span>' % (" on" if k else "",
                                              n(k, "clip") if k else "the tray is empty")


def clips_page():
    """The clip tray at /clips/: every clip, newest first, to play or look
    at and to delete, one at a time or all at once.  A card, a deck or a
    document a clip went onto keeps its own copy, so nothing already made
    needs the tray; only a card copied as markdown and not pasted yet does."""
    rows = []
    for rec in clips.listing():
        url = esc(rec["url"])
        if rec["kind"] == "audio":
            media = '<audio controls preload="none" src="%s"></audio>' % url
        else:
            media = '<img src="%s" alt="" loading="lazy">' % url
        src = rec.get("source") or {}
        where = esc(src.get("title") or "")
        link = src.get("url") if isinstance(src.get("url"), str) else ""
        # a page of this toolbox, or a video's own address -- nothing else
        if where and (re.match(r"^/(?!/)", link) or link.startswith("https://")):
            where = '<a href="%s">%s</a>' % (esc(link), where)
        size = "%d kB" % max(1, round(rec["size"] / 1024))
        detail = [esc(rec["name"])]
        if rec.get("duration"):
            detail.append("%.1f s" % rec["duration"])
        detail += [x for x in (where, esc(rec["lang"]), size, esc(rec["created"])) if x]
        words = rec["text"] or rec["label"]
        rows.append(
            '<div class="crow" data-name="%s" data-kind="%s">'
            '<div class="cmedia">%s</div>'
            '<div class="cabt"><b dir="auto">%s</b><small>%s</small></div>'
            '<button type="button" class="plain del" title="Delete it from the tray" '
            'aria-label="Delete %s from the tray">&#10005;</button></div>'
            % (esc(rec["name"]), rec["kind"], media, esc(words) or esc(rec["name"]),
               " &middot; ".join(detail), esc(rec["name"])))
    return """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>The clip tray &mdash; %(name)s</title>
<link rel="stylesheet" href="/lib/parseh.css">
<link rel="stylesheet" href="/lib/langs.css">
<script src="/lib/parseh.js"></script>
<style>
.tray{border:1px solid var(--rule);border-radius:12px;background:var(--card);overflow:hidden}
.crow{display:flex;align-items:center;gap:12px;padding:10px 14px;border-top:1px solid var(--rule);font-size:13.5px}
.crow:first-child{border-top:none}
.crow .cmedia{flex:none;width:min(300px,100%%)}
.crow audio{display:block;width:100%%;height:36px}
.crow img{display:block;max-width:100%%;max-height:90px;border-radius:6px}
.crow .cabt{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}
.crow .cabt b{font-weight:600;overflow-wrap:anywhere}
.crow .cabt small{color:var(--dim);font-size:12px;overflow-wrap:anywhere}
.crow .cabt a{color:var(--dim)}
button.plain{font:inherit;font-size:13px;background:var(--bg);color:var(--dim);
  border:1px solid var(--rule);border-radius:7px;padding:6px 12px;cursor:pointer}
button.plain:hover{color:var(--link,var(--accent));border-color:var(--accent)}
button.plain.del:hover{background:var(--danger);border-color:var(--danger);color:var(--danger-fg)}
button.plain[disabled]{opacity:.5;cursor:default}
.trayhead{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:0 0 12px}
.trayhead .count{flex:1;color:var(--dim)}
.empty{padding:18px 14px;color:var(--faint)}
@media(max-width:600px){.crow{flex-wrap:wrap}.crow .cmedia{width:100%%}}
</style>
</head><body class="index">
<div class="parseh-bar">
  <a class="home" href="/"><span class="glyph" lang="fa">&#x67E;</span>%(name)s</a>
  <span class="where">the clip tray</span>
  <span class="sp"></span>
  <a class="parseh-btn" href="/guide/" target="_blank" title="the guide: how to use Parseh">guide</a>
  <button type="button" data-parseh-theme title="theme">&#9680;</button>
  <button type="button" class="stop" data-parseh-stop title="stop the server">&#9211; stop</button>
</div>
<main>
<h1 class="idx">the clip tray</h1>
<p class="sub">A recording cut from a book's narration or a film, or recorded
from a YouTube video playing in its tab, and a frame captured from a video,
wait here between the card sheet they were made on and the Anki card, the
exercise deck or the studio document they go onto. Each of those keeps its own
copy, so a clip deleted here is gone from nothing already made; only a card
copied as markdown and not pasted yet still needs its clips.</p>
<div class="trayhead"><span class="count" id="count"></span>
<button type="button" class="plain" id="empty-tray">Empty the tray</button></div>
<div class="tray" id="tray">%(rows)s<div class="empty" id="none" hidden>The tray is empty.</div></div>
</main>
<script>
(function () {
  var tray = document.getElementById('tray'), none = document.getElementById('none');
  var count = document.getElementById('count'), emptyBtn = document.getElementById('empty-tray');
  function rows() { return tray.querySelectorAll('.crow'); }
  function tell() {
    var k = rows().length;
    count.textContent = k ? k + (k === 1 ? ' clip' : ' clips') + ' in the tray' : '';
    none.hidden = k > 0;
    emptyBtn.disabled = k === 0;
  }
  function said(r) {
    return r.json().catch(function () { return {}; }).then(function (j) {
      // gone already (another page took it) is what was asked for
      if (!r.ok && r.status !== 404) throw new Error(j.error || r.status + ' ' + r.statusText);
      return j;
    });
  }
  tray.addEventListener('click', function (e) {
    var b = e.target.closest('button.del');
    if (!b) return;
    var row = b.closest('.crow'), name = row.dataset.name;
    if (!confirm('Delete \u201c' + name + '\u201d from the clip tray? A card, a deck or a document it already went onto keeps its own copy.')) return;
    b.disabled = true;
    fetch('/clips/api/' + encodeURIComponent(name), {method: 'DELETE'}).then(said).then(function () {
      row.querySelectorAll('audio').forEach(function (a) { a.pause(); });
      row.remove();
      tell();
    }).catch(function (err) {
      b.disabled = false;
      alert('Could not delete ' + name + ': ' + err.message);
    });
  });
  emptyBtn.addEventListener('click', function () {
    var k = rows().length;
    if (!k || !confirm('Delete all ' + k + (k === 1 ? ' clip' : ' clips') + ' in the tray? Cards, decks and documents keep their own copies; a card copied as markdown and not pasted yet loses its recording and its frame.')) return;
    emptyBtn.disabled = true;
    fetch('/clips/api/empty', {method: 'POST'}).then(said).then(function () {
      rows().forEach(function (row) { row.querySelectorAll('audio').forEach(function (a) { a.pause(); }); row.remove(); });
      tell();
    }).catch(function (err) {
      alert('Could not empty the tray: ' + err.message);
      tell();
    });
  });
  tell();
})();
</script>
</body></html>
""" % {"name": NAME, "rows": "".join(rows)}


def dict_tags():
    """What the hub's last door says about itself: which languages can already
    be looked up.  A door that says `0` is doing its job -- it is telling
    somebody there is something here they have not switched on."""
    have = [L.code for L in languages.LANGS.values() if lookup.available(L.code)]
    out = ['<span class="tag%s">%s</span>'
           % (" on" if have else "",
              ("%d dictionar%s" % (len(have), "y" if len(have) == 1 else "ies"))
              if have else "no dictionary yet")]
    out += ['<span class="tag" data-lang="%s">%s</span>' % (c, c) for c in have]
    return "".join(out)


def _glossed_in():
    """What each language's books and videos are glossed in, most often:
    {code: gloss code}.  The pair the reading help offers first for a
    language -- a corpus and a model are pairs, and Persian glossed in
    Italian wants Persian-Italian sentences, not Persian-English ones."""
    seen = {}
    for b in booklib.all_books():
        try:
            by = seen.setdefault(b.language, {})
            by[b.gloss] = by.get(b.gloss, 0) + 1
        except Exception:
            continue
    try:
        folders = os.listdir(ytpages.VIDEOS)
    except OSError:
        folders = []
    for folder in folders:
        try:
            ids = os.listdir(os.path.join(ytpages.VIDEOS, folder))
        except OSError:
            continue
        for vid in ids:
            try:
                with open(os.path.join(ytpages.VIDEOS, folder, vid, "video.json"),
                          encoding="utf-8") as f:
                    meta = json.load(f)
                code = languages.get_or_default(meta.get("language")).code
                gloss = languages.gloss_or_default(meta.get("gloss")).code
            except (OSError, ValueError, AttributeError, KeyError):
                continue
            by = seen.setdefault(code, {})
            by[gloss] = by.get(gloss, 0) + 1
    return {code: max(sorted(by), key=by.get) for code, by in seen.items() if by}


def not_found_page(msg=""):
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>not found &mdash; %s</title>
<link rel="stylesheet" href="/lib/parseh.css"><link rel="stylesheet" href="/lib/langs.css">
<script src="/lib/parseh.js"></script>
</head><body class="index">
<div class="parseh-bar"><a class="home" href="/"><span class="glyph" lang="fa">&#x67E;</span>%s</a>
<span class="where">not found</span></div>
<main><h1 class="idx">nothing here</h1>
<p class="sub">%s</p>
<p class="sub"><a class="crumb" href="/">&lsaquo; the hub</a> &nbsp;
<a class="crumb" href="/books/">books</a> &nbsp;
<a class="crumb" href="/youtube/">videos</a> &nbsp;
<a class="crumb" href="/studio/">studio</a> &nbsp;
<a class="crumb" href="/exercises/">exercises</a></p>
</main></body></html>
""" % (NAME, NAME, esc(msg) or "That address is not part of the toolbox.")


def failed_page(msg, back=""):
    """A DOWNLOAD THAT FAILED, said in words (TO-DO §2.19).

    A download is a navigation: the page's helper sets `location.href` to
    the address (lib/activity.js), so whatever the server answers REPLACES
    what was on the screen.  Answering a refusal as JSON therefore put
    `{"ok": false, "error": ...}` over somebody's library, with the back
    button as the only way out.  Every refusal to a navigation is answered
    with this instead: what went wrong, and the way back to where the click
    came from."""
    back = back or "/"
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>that did not work &mdash; %s</title>
<link rel="stylesheet" href="/lib/parseh.css"><link rel="stylesheet" href="/lib/langs.css">
<script src="/lib/parseh.js"></script>
</head><body class="index">
<div class="parseh-bar"><a class="home" href="/"><span class="glyph" lang="fa">&#x67E;</span>%s</a>
<span class="where">that did not work</span></div>
<main><h1 class="idx">that did not work</h1>
<p class="sub">%s</p>
<p class="sub"><a class="crumb" href="%s">&lsaquo; back</a> &nbsp;
<a class="crumb" href="/">the hub</a></p>
<p class="sub">Nothing was changed, and nothing was downloaded.</p>
</main></body></html>
""" % (NAME, NAME, esc(msg) or "Parseh could not do that.", esc(back))


# ------------------------------------------------------------------ handler
# What each language's dictionary build is doing, for the page to poll.  A
# module global and not a thread-local: the browser asking about it is not the
# thread doing it.  Every job below also carries when it started and when it
# finished, which is what the activity list on every other page reads them by
# (activity_now).
DICT_JOBS = {}
DECOMPOSITION_JOBS = {}
DECOMPOSITION_LOCK = threading.Lock()
# the same, for the parallel corpora: keyed "<code>-<gloss>"
CORPUS_JOBS = {}
# and for the translation models, keyed the same way
MT_JOBS = {}
# the synonym table is ONE file, not one per language or pair, so this is
# a single job {running, say, error}, not a dict of them
SYN_JOB = {}
# and speech to text's: the program and each of the two models, keyed
# "runtime", "large-v3-turbo", "large-v3" -- run by the same runner as the
# reading help's downloads, and shown on a page of its own
STT_JOBS = {}
# WHERE THE READING HELP LIVES: a page of Settings since TO-DO §11.10, beside
# Network.  Every link Parseh writes points here, and /lookup/ answers with a
# redirect to it; its API stays at /lookup/api/ (see the router).
READING_HELP = "/settings/reading-help/"
# ...AND SPEECH TO TEXT'S, a door of its own since the owner said so on
# 2026-09-28 (lib/speechpage.py draws it); its API is /lookup/api/'s too
SPEECH_PAGE = "/settings/speech/"

# UPDATING PARSEH IN PLACE (TO-DO §13.16): a page of Settings, and its routes.
# lib/updater.py does the work and lib/updatepage.py draws the page; who may
# use each route is lib/settingspage.py's table, like every route under
# /settings/api/ -- the check open to any device let in, the rest to the
# computer alone, because an update changes what Parseh will run.
UPDATE_PAGE = "/settings/update/"
UPDATE_ROUTES = ("/settings/api/update/state", "/settings/api/update/plan",
                 "/settings/api/update/check", "/settings/api/update/daily",
                 "/settings/api/update/fetch", "/settings/api/update/stop",
                 "/settings/api/update/upload", "/settings/api/update/discard",
                 "/settings/api/update/apply", "/settings/api/update/put-back",
                 "/settings/api/update/packages")

# SETTINGS -> LaTeX DRAWINGS (TO-DO §8.39, lib/latexpage.py): the page, and
# each of its routes, every one of them in lib/settingspage.py ROUTES
LATEX_PAGE = "/settings/latex/"
LATEX_ROUTES = {
    "/settings/api/latex/state": "state",
    "/settings/api/latex/fonts": "fonts",
    "/settings/api/latex/export": "export",
    "/settings/api/latex/rename-plan": "rename-plan",
    "/settings/api/latex/package-plan": "package-plan",
    "/settings/api/latex/package-status": "package-status",
    "/settings/api/latex/sample": "sample",
    "/settings/api/latex/save": "save",
    "/settings/api/latex/delete": "delete",
    "/settings/api/latex/default": "default",
    "/settings/api/latex/rename": "rename",
    "/settings/api/latex/import-read": "import-read",
    "/settings/api/latex/import": "import",
    "/settings/api/latex/limit": "limit",
    "/settings/api/latex/package-get": "package-get",
    "/settings/api/latex/package-remove": "package-remove",
    "/settings/api/latex/package-stop": "package-stop",
    "/settings/api/latex/forget": "forget",
}

# SETTINGS -> YOUR PROMPTS (§8, lib/promptspage.py), and the routes the row beside
# every copy button calls: what each does is lib/prompts.py api(), and who may is
# lib/settingspage.py ROUTES, like every route under /settings/api/
PROMPTS_PAGE = "/settings/prompts/"
PROMPTS_ROUTES = {
    "/settings/api/prompts/state": "state",
    "/settings/api/prompts/list": "list",
    "/settings/api/prompts/get": "get",
    "/settings/api/prompts/parseh": "parseh",
    "/settings/api/prompts/export": "export",
    "/settings/api/prompts/save": "save",
    "/settings/api/prompts/uptodate": "uptodate",
    "/settings/api/prompts/import": "import",
    "/settings/api/prompts/delete": "delete",
}

# SETTINGS -> PICTOGRAMS (ARASAAC) (§8.40, W9, lib/arasaacpage.py): the page, and each of its routes,
# every one of them in lib/settingspage.py ROUTES
ANALYSIS_PAGE = "/settings/analysis/"
ANALYSIS_ROUTES = {
    "/settings/api/analysis/state": "state",
    "/settings/api/analysis/try": "try",
    "/settings/api/analysis/get": "get",
    "/settings/api/analysis/stop": "stop",
    "/settings/api/analysis/remove": "remove",
    "/settings/api/analysis/use": "use",
}
# SETTINGS -> SENTENCE MODEL (a0.8.5, lib/sentmodelpage.py): LaBSE for the Words packs, installed and removed from the
# page; every route in lib/settingspage.py ROUTES
SENTMODEL_PAGE = "/settings/sentence-model/"
SENTMODEL_ROUTES = {
    "/settings/api/sentence-model/state": "state",
    "/settings/api/sentence-model/get": "get",
    "/settings/api/sentence-model/stop": "stop",
    "/settings/api/sentence-model/remove": "remove",
}
# SETTINGS -> LANGUAGES (lib/languagespage.py): every language and what it has, a language of this computer's added
# from a form, and its prose taken in from a chatbot; every route in lib/settingspage.py ROUTES
LANGUAGES_PAGE = "/settings/languages/"
LANGUAGES_ROUTES = {
    "/settings/api/languages/state": "state",
    "/settings/api/languages/prompt": "prompt",
    "/settings/api/languages/add": "add",
    "/settings/api/languages/answer": "answer",
}
# SETTINGS -> DEVICES, its JSON (a0.7.0, lane A: lib/syncpeer.py; the page is lane E's): this install's name, the
# partners, pairing in both directions, a partner removed.  Every route a POST, the computer's alone
# (lib/settingspage.py "sync.devices"): pairing decides who may reach this Parseh.
DEVICES_ROUTES = {
    "/settings/api/devices/state": "state",
    "/settings/api/devices/pair-start": "pair-start",
    "/settings/api/devices/pair-stop": "pair-stop",
    "/settings/api/devices/pair-enter": "pair-enter",
    "/settings/api/devices/rename": "rename",
    "/settings/api/devices/remove": "remove",
    "/settings/api/devices/rules": "rules",     # lane C: lib/syncrules.py json_api {"do": …}
    "/settings/api/devices/new-identity": "new-identity",     # a copied install: its own id, key, no partners
    "/settings/api/devices/same-computer": "same-computer",   # not a copy: the machine noted as the identity's
}
# SETTINGS -> DEVICES, its page (a0.7.0, lane E: lib/devicespage.py): what the page needs beyond pairing -- the
# overview, sync now, "make identical", the job switches, what is held, a line of "settled by sync" dismissed, a
# version put back, a diff deleted, a job cancelled (the computer's alone, "sync.devices"); and, open to every device
# let in, what a unit's page asks (its build out of date), the editors' leases (lib/synclock.py), another version
# offered as an editor opens, and the delete box's two buttons (a0.8.0)
DEVICES_PAGE = "/settings/devices/"
DEVICES_QUESTION = re.compile(r"^/settings/devices/question/([A-Za-z0-9._:-]{1,160})$")
DEVICES_DIFF = re.compile(r"^/settings/devices/diff/([A-Za-z0-9._-]{1,160})$")
DEVICES_MORE = {
    "/settings/api/devices/overview": "overview",
    "/settings/api/devices/sync-now": "sync-now",
    "/settings/api/devices/identical-summary": "identical-summary",
    "/settings/api/devices/make-identical": "make-identical",
    "/settings/api/devices/switches": "switches",
    "/settings/api/devices/holding": "holding",
    "/settings/api/devices/fetch": "fetch",
    "/settings/api/devices/settled-drop": "settled-drop",
    "/settings/api/devices/put-back": "put-back",
    "/settings/api/devices/diff-delete": "diff-delete",
    "/settings/api/devices/job-cancel": "job-cancel",
    "/settings/api/devices/unit": "unit",
    "/settings/api/devices/lease-open": "lease-open",
    "/settings/api/devices/lease-keep": "lease-keep",
    "/settings/api/devices/lease-close": "lease-close",
    "/settings/api/devices/other-version": "other-version",
    "/settings/api/devices/other-diff": "other-diff",
    "/settings/api/devices/take-version": "take-version",
    "/settings/api/devices/delete-choice": "delete-choice",
    "/settings/api/devices/remove-here": "remove-here",
    # a0.8.1, lane B: "Also on <device>" -- what this computer holds and whether the device has it; the wish itself
    "/settings/api/devices/wish-list": "wish-list",
    "/settings/api/devices/wish": "wish",
}
ARASAAC_PAGE = "/settings/arasaac/"
# a picture of the pictograms, for the picker's thumbnails and preview: read-only, the same file for every
# device that has been let in (lib/arasaacsearch.py picture() takes digits and nothing else)
ARASAAC_PICTURE = re.compile(r"^/settings/arasaac/picture/([0-9]{1,7})\.png$")
ARASAAC_ROUTES = {
    "/settings/api/arasaac/state": "state",
    "/settings/api/arasaac/plan": "plan",
    "/settings/api/arasaac/search": "search",
    "/settings/api/arasaac/get": "get",
    "/settings/api/arasaac/update": "update",
    "/settings/api/arasaac/words": "words",              # a0.8.0 lane F: pictures for Words only
    "/settings/api/arasaac/stop": "stop",
    "/settings/api/arasaac/remove": "remove",
}

# SETTINGS -> SKILLS FOR YOUR CHATBOT (§9.5, lib/skillspage.py): the page, and its two reads -- what each skill is now,
# and the zip of one, made when it is asked for and stored nowhere
SKILLS_PAGE = "/settings/skills/"
# SETTINGS -> BACKUPS (§13.19, lib/backupspage.py): the page, the days, the two backups and the loading of them
BACKUPS_PAGE = "/settings/backups/"
BACKUPS_ROUTES = {
    "/settings/api/backups/state": "state",
    "/settings/api/backups/settings": "settings",
    "/settings/api/backups/everything": "everything",
    "/settings/api/backups/settings/read": "read",
    "/settings/api/backups/settings/apply": "apply",
    "/settings/api/backups/everything/load": "load",
}


def backup_shelf(path):
    """Which backup a GET of `path` takes, for config/backups.json -> "book", "video", "studio", "decks",
    "settings", "everything", or None.  Exact addresses: a book's notes have a studio of their own, whose
    export is not the studio's backup."""
    return {"/books/__backup": "book", ytpages.BASE + "/api/backup": "video",
            STUDIO_BASE + "/api/export": "studio", DECKS_BASE + "/api/backup": "decks",
            "/words/api/backup": "words", "/settings/api/backups/settings": "settings",
            "/settings/api/backups/everything": "everything"}.get(path)
SKILLS_ROUTES = {
    "/settings/api/skills/state": "state",
    "/settings/api/skills/download": "download",
}


def notes_libraries():
    """(folder, label) of every notes library there is -- each book's and each
    video's, in a trash or not: where a latex block may be, besides the
    studio's own library and the decks (markdown/app/latexrename.py)."""
    import glob
    out = []
    books_root = booklib.BOOKS_DIR
    for pattern in (os.path.join(books_root, "*", "*", "markdown"),
                    os.path.join(books_root, "*", "markdown"),
                    os.path.join(books_root, ".trash", "*", "markdown"),
                    os.path.join(ytpages.VIDEOS, "*", "*", "markdown"),
                    os.path.join(ytpages.VIDEOS, ".trash", "*", "markdown"),
                    os.path.join(ytpages.VIDEOS, "*", ".trash", "*", "markdown")):
        for d in sorted(glob.glob(pattern)):
            if os.path.isdir(d):
                rel = os.path.relpath(os.path.dirname(d), ROOT)
                out.append((d, "the notes of " + rel.replace(os.sep, "/")))
    seen, uniq = set(), []
    for d, label in out:
        real = os.path.realpath(d)
        if real not in seen:
            seen.add(real)
            uniq.append((d, label))
    return uniq


def latex_used(include_trash=True):
    """The key of every saved block or inline mark.  The ownership-index
    repair keeps what is in a trash too (a restore would need it); Settings'
    explicit cleanup passes include_trash=False: what is in a trash draws
    again when it comes back."""
    keys = set()
    for tex, theme, inline in studio.latexrename.every_drawing(notes_libraries(), include_trash):
        p = latexdraw.plan(tex, theme, inline=inline)
        if p.get("ok"):
            keys.add(p["key"])
    return keys
# THE ONE DOWNLOAD OF A RELEASE the server may be running: {running, done,
# total, error, stopped, version}, and the Event that stops it.  One at a
# time, since there is one candidate.
UPDATE_FETCH = {}
UPDATE_LOCK = threading.Lock()


def update_fetch_now():
    """The release download as the page and the state route show it, or
    None when there has not been one since the server started."""
    with UPDATE_LOCK:
        if not UPDATE_FETCH:
            return None
        return {k: v for k, v in UPDATE_FETCH.items() if k not in ("cancel", "act")}


def update_fetch(info):
    """Download the release `info` (updater.latest()) on a thread of its own,
    counting the bytes for the page and the activity list."""
    cancel = threading.Event()
    act = activity.begin("download", "Downloading %s %s" % (NAME, info["version"]),
                         page=UPDATE_PAGE, total=info.get("size"), unit="bytes")
    with UPDATE_LOCK:
        UPDATE_FETCH.clear()
        UPDATE_FETCH.update(running=True, done=0, total=info.get("size"), error="", detail="",
                            stopped=False, version=info["version"], cancel=cancel, act=act)

    def progress(done, total, _phase=None):
        with UPDATE_LOCK:
            UPDATE_FETCH.update(done=done, total=total or UPDATE_FETCH.get("total"))
        activity.progress(act, done=done, total=total)

    def work():
        import download
        ok = False
        try:
            updater.fetch(ROOT, info, progress=progress, cancel=cancel)
            ok = True
        except download.Cancelled:
            with UPDATE_LOCK:
                UPDATE_FETCH["stopped"] = True
        except updater.Refused as e:
            with UPDATE_LOCK:
                UPDATE_FETCH["error"], UPDATE_FETCH["detail"] = updater.plainly(e)
        except Exception as e:                            # noqa: BLE001 -- said, not raised
            traceback.print_exc()
            # in words, and Python's line beneath them (updater.plainly)
            with UPDATE_LOCK:
                UPDATE_FETCH["error"], UPDATE_FETCH["detail"] = updater.plainly(
                    e, "downloading %s %s" % (NAME, info["version"]))
        finally:
            with UPDATE_LOCK:
                UPDATE_FETCH["running"] = False
            activity.end(act, ok=ok)
    threading.Thread(target=work, daemon=True).start()


def update_daily():
    """The daily look at GitHub, when somebody ticked it (config/updates.json):
    asked a minute after the start and every hour after, and it goes to
    GitHub only when a day has passed since the last look."""
    time.sleep(60)
    while True:
        try:
            if updater.due(ROOT):
                s = updater.check(ROOT)
                found = (s.get("latest") or {}).get("version")
                print("%s: looked for a new version: %s" % (
                    NAME, s.get("error") or ("the newest release is %s" % found)))
        except Exception:                                 # noqa: BLE001 -- a courtesy, never a crash
            traceback.print_exc()
        time.sleep(3600)


# ------------------------------------------------------------ the reading help's downloads
# ONE RUNNER FOR THE FIVE KINDS.  A dictionary, a component pack, a corpus, a
# translation model and the synonym table used to be started by five copies
# of the same thread, each reporting one sentence.  Now each job also says
# how far it has got -- `done` of `total` bytes, in its `phase` ("download",
# then "build") -- so the page can draw a bar that moves and say the time
# left; each can be STOPPED (a threading.Event the downloader asks between
# blocks, lib/download.py), which keeps what was fetched for the next press;
# and none starts without first being asked what it costs and whether the
# disk has the room.  The downloaders' own interface: build(..., say=,
# progress=, cancel=) and plan(...), for the same arguments.
#
# The job tables above keep their shapes and their keys -- the activity list,
# the old status routes and the tests read them -- and each job gains:
#   phase, done, total   how far, as the downloader last said (total None:
#                        the server did not say how big)
#   stopped              True when the person stopped it (not a failure)
#   queue                the language whose "get everything" it is a step of
#   waiting              True while it waits its turn in that queue
READING_KINDS = ("dict", "components", "corpus", "model", "synonyms", "speech", "words", "freq", "sounds", "own", "cut")
WORDS_JOBS = {}                 # a word analyzer's own models (lib/getwords.py, TO-DO §5.10)
FREQ_JOBS = {}                  # a language's frequency list (lib/getfreq.py, a0.8.0: the Words door's ranks)
SOUNDS_JOBS = {}                # a language's list of sounds, "fa.kaamel" (lib/soundlist.py, a0.8.5)
CUT_JOBS = {}                   # a pair's sentences cut into words again, "ja-en" (lib/recut.py, a0.8.11)
OWN_JOBS = {}                   # a language's dictionary in its own language, "fa.wiktionary" (lib/owndict.py, a0.8.7)
CANCELS = {}                    # (kind, key) -> the Event its Stop button sets
SPEECH_START_LOCKS = {}         # validated catalogue parts; one start per part
PLANS = {}                      # (kind, key) -> (when, plan): what it was said to cost
PLAN_FOR = 600                  # seconds a plan is believed before it is asked again
QUEUE = []                      # the steps "get everything" waits to run: [(kind, key)]
QUEUES = {}                     # language -> "get everything" as one entry on the list
QUEUE_LOCK = threading.RLock()   # re-entrant: the queue's task is started under it (a0.7.5)
# THE ORDER OF THE QUEUE'S LOCKS (a0.8.8), the one order anywhere: QUEUE_RUN, a speech part's start lock (the worker
# takes it as it begins that step: _speech_start_lock), QUEUE_SAVE, QUEUE_LOCK, then the leaves (DECOMPOSITION_LOCK,
# lib/tasks.py's own).  A thread that holds one takes only those after it: so _queue_save and
# _queue_cancel are never called with QUEUE_LOCK held, and lib/tasks.py calls a Cancel's hook holding nothing.
QUEUE_WORKER = {"running": False}


def reading_table(kind):
    """The job table a kind reports into.  The synonym table is ONE job, not a
    table of them, and is answered as a table with one key, ""."""
    if kind == "synonyms":
        return {"": SYN_JOB} if SYN_JOB else {}
    return {"dict": DICT_JOBS, "corpus": CORPUS_JOBS, "model": MT_JOBS,
            "components": DECOMPOSITION_JOBS, "speech": STT_JOBS, "words": WORDS_JOBS,
            "freq": FREQ_JOBS, "sounds": SOUNDS_JOBS, "own": OWN_JOBS, "cut": CUT_JOBS}[kind]


def reading_job(kind, key):
    """The job for (kind, key), or None: running, finished or waiting."""
    return reading_table(kind).get(key)


def _reading_put(kind, key, state):
    """Put a fresh job into its table and hand back the dict that IS the job
    (the synonym table's is SYN_JOB itself, emptied and refilled)."""
    with DECOMPOSITION_LOCK:
        if kind == "synonyms":
            SYN_JOB.clear()
            SYN_JOB.update(state)
            return SYN_JOB
        reading_table(kind)[key] = state
        return state


def _reading_drop(kind, key):
    with DECOMPOSITION_LOCK:
        if kind == "synonyms":
            SYN_JOB.clear()
        else:
            reading_table(kind).pop(key, None)


def reading_check(kind, key):
    """What is wrong with (kind, key) as something to get, in the words the
    page shows -- or "" when nothing is.  -> (sentence, HTTP status)"""
    if kind not in READING_KINDS:
        return "no such kind of download", 404
    if kind == "dict":
        # a language, or one of its varieties by its dictionary's key (ar.egy)
        base, dot, v = (key or "").partition(".")
        if key not in languages.LANGS and not (dot and base in languages.LANGS and languages.LANGS[base].variety_of(v)):
            return "no such language", 404
    elif kind == "components":
        if key not in decomposition.PACKS:
            return "unknown decomposition source", 400
    elif kind in ("corpus", "model"):
        key, _, who = (key or "").partition("~")
        if who and (kind != "model" or translators.get(who) is None):
            return "no such translator here", 404
        code, _, gloss = key.partition("-")
        # a variety's sentences (ar.egy-en: Arabic's dialects) are a corpus of their own; a model is not
        if kind == "corpus" and corpus.is_variety(code) and gloss in languages.LANGS:
            return "", 200
        if code not in languages.LANGS or gloss not in languages.LANGS:
            return "no such language", 404
        if code == gloss:
            return (("a language translated into itself is a copy" if kind == "model" else
                     "a language glossed in itself has nothing to translate"), 400)
        if who and not translators.get(who).can(code, gloss):
            return "%s has no %s-to-%s model" % (translators.get(who).PROVIDER["name"], code, gloss), 400
    elif kind == "speech":
        # A part is a shared catalogue ID: nothing a browser sends becomes a path.
        if key not in getstt.PARTS:
            return "no such part of speech to text", 400
    elif kind == "words":
        if key not in segmenter.MODELS:
            return "this language's word analyzer downloads nothing of its own", 400
    elif kind == "freq":
        if key not in languages.LANGS:
            return "no such language", 404
        if not getfreq.has_list(key):
            return "there is no frequency list for %s" % languages.LANGS[key].name, 400
    elif kind == "sounds":
        code, x = soundlist.declared(key)
        if code not in languages.LANGS:
            return "no such language", 404
        if not x or key != "%s.%s" % (code, x["key"]):
            return "there is no such list of sounds for %s" % languages.LANGS[code].name, 400
    elif kind == "cut":
        code, _, gloss = (key or "").partition("-")
        if languages.get_or_default(code).key != code or gloss not in languages.LANGS:
            return "no such language", 404
        if not corpus.available(code, gloss):
            return "there are no such sentences here", 404
    elif kind == "own":
        code, x = owndict.declared(key)
        if code not in languages.LANGS:
            return "no such language", 404
        if not x or key != "%s.%s" % (code, x["key"]):
            return "there is no such dictionary of %s in its own language" % languages.LANGS[code].name, 400
    elif key:
        return "there is one synonym table, not one per language", 400
    return "", 200


# which downloader a kind is, and its arguments for (kind, key) -- the same
# for build() and plan(), as lib/download.py's interface has them
_reading_module = lambda *a, **k: lookuppage.module_for(*a, **k)
_reading_args = lambda *a, **k: lookuppage.args_for(*a, **k)


def reading_plan(kind, key, fresh=False):
    """What getting (kind, key) costs: the downloader's plan() -- download,
    measured, disk_peak, kept, have -- remembered for PLAN_FOR seconds, so
    the plan the page showed before the person pressed "get it" is the one
    the start is checked against, and a size read from the server is read
    once."""
    now = time.time()
    had = PLANS.get((kind, key))
    if had and not fresh and now - had[0] < PLAN_FOR:
        return dict(had[1])
    mod = _reading_module(kind)
    p = mod.plan(*_reading_args(kind, key), **lookuppage.kwargs_for(kind, key))
    PLANS[(kind, key)] = (now, dict(p))
    return dict(p)


def reading_folder(kind):
    """Where a kind's files go, for the room left on that disk."""
    return {"dict": lookup.DICT_DIR, "corpus": corpus.CORPUS_DIR, "model": translators.MT_DIR,
            "synonyms": translators.MT_DIR, "components": str(decomposition.DATA_DIR),
            "speech": getstt.STT_DIR, "words": segmenter.pkuseg_home(),
            "freq": corpus.CORPUS_DIR, "sounds": lookup.DICT_DIR, "own": lookup.DICT_DIR,
            "cut": corpus.CORPUS_DIR}[kind]


disk_free = lambda *a, **k: lookuppage.disk_free(*a, **k)


def _mb(n):
    return ("%.1f GB" % (n / 1e9)) if n >= 1e9 else ("%d MB" % max(1, round(n / 1e6)))


def reading_room(kind, key, plan, what=""):
    """The sentence refusing to start for want of room, or "" -- NEVER START
    WHAT CANNOT FINISH.  A download that fills the disk half-way through
    its build leaves a half-built file and a computer with no room for
    anything else, which is a worse place than not starting."""
    need = plan.get("disk_peak")
    if not need:
        return ""
    free = disk_free(reading_folder(kind))
    if free >= need:
        return ""
    return ("There is not enough room on this computer: %s needs about %s free while it is "
            "fetched and built, and %s %s free. Make room and press it again."
            % (what or "this", _mb(need), _mb(free), "is" if free < 2e6 else "are"))


def reading_named(kind, key):
    """What the page and the activity list call (kind, key)."""
    if kind == "components":
        return "the %s component pack" % decomposition.PACKS.get(key, {}).get("name", key)
    if kind == "synonyms":
        return "the synonym table"
    if kind == "speech":
        return getstt.part_name(key)
    if kind == "words":
        return "the %s word models" % languages.get_or_default(key).name
    if kind == "freq":
        return "the %s frequency list" % languages.get_or_default(key).name
    if kind == "own":
        code, x = owndict.declared(key)
        return "%s, %s words explained in %s" % ((x or {}).get("name") or key, languages.get_or_default(code).name,
                                                 languages.get_or_default(code).name)
    if kind == "sounds":
        code, x = soundlist.declared(key)
        return "%s, the sounds of %s words" % ((x or {}).get("name") or key, languages.get_or_default(code).name)
    if kind == "cut":
        return "the %s sentences' words" % _lang_pair(key)
    what = {"dict": "dictionary", "corpus": "translated sentences",
            "model": "translation model"}[kind]
    if kind == "model" and "~" in str(key):
        # one translator's model (a0.8.3, "it-en~<provider id>"): named by its translator
        key, _, who = str(key).partition("~")
        p = translators.get(who)
        return "the %s %s%s" % (_lang_pair(key), what, (" of " + p.PROVIDER["name"]) if p else "")
    return "the %s %s" % (_lang_pair(key), what)


def _speech_start_lock(key):
    with DECOMPOSITION_LOCK:
        return SPEECH_START_LOCKS.setdefault(key, threading.RLock())


def reading_start(kind, key, queue=None, wait=False, _import_cancel=None):
    # Different models may install independently. Simultaneous presses for
    # the same part must share the first job's cancellation event, rather than
    # start two writers to its resumable staging folder.
    if kind == 'speech' and isinstance(key, str) and key in getstt.PARTS:
        with _speech_start_lock(key):
            out = _reading_start(kind, key, queue, wait, _import_cancel)
    else:
        out = _reading_start(kind, key, queue, wait, _import_cancel)
    if queue is None:
        _queue_save()           # pressed by itself while it waited in the queue: the queue's record no longer has it
    return out


def _reading_start(kind, key, queue=None, wait=False, _import_cancel=None):
    """Start getting (kind, key): -> (answer, status).  In a thread of its
    own, or -- `wait`, for the queue's own worker -- in this one."""
    bad, status = reading_check(kind, key)
    if bad:
        return {"ok": False, "error": bad}, status
    job = reading_job(kind, key)
    if job and job.get("running") and not (
            _import_cancel is not None and CANCELS.get((kind, key)) is _import_cancel):
        if job.get("task"):
            # resumed after a restart and waiting for Wi-Fi: a press is the person starting it, never held back
            import metered
            metered.force(job["task"])
        return {"ok": True, "already": True}, 200
    if job and job.get("waiting") and not wait:
        # pressed directly while it waits in a queue: it goes now, and the
        # queue skips it
        with QUEUE_LOCK:
            if (kind, key) in QUEUE:
                QUEUE.remove((kind, key))
            elif _import_cancel is None and (QUEUE_TASK["now"] or ())[:2] == (kind, key):
                return {"ok": True, "already": True}, 200       # the queue has just taken it
    if kind in ("corpus", "cut"):
        # the same file: one of the two at a time
        other = reading_job("cut" if kind == "corpus" else "corpus", key)
        if other and other.get("running"):
            return {"ok": False, "error": "these sentences are being %s: wait until that has ended"
                    % ("cut into words" if kind == "corpus" else "fetched")}, 409
    if kind == "corpus":
        code = key.split("-", 1)[0]
        if not languages.LANGS[code].spaced and not lookup.available(code):
            # THE CORPUS OF A LANGUAGE WITH NO WORD SEPARATOR is indexed
            # through its dictionary's word list (lookuppage.corpora): built
            # first, it reports itself built and can never match anything
            return {"ok": False, "error": "%s is written without spaces between its words, "
                    "so its dictionary comes first: the sentences are cut into words "
                    "with it" % languages.LANGS[code].name}, 409
    if kind == "speech":
        unavailable = getstt.unavailable_reason()
        if unavailable:
            # NO BUTTON WAS OFFERED, and a route asked anyway is told why.
            return {"ok": False, "error": unavailable}, 409
    try:
        plan = reading_plan(kind, key)
    except Exception as e:
        # a plan that cannot be made (offline, a source that moved) must not
        # stop the download itself: the download will say what is wrong
        plan = {"download": None, "error": "%s: %s" % (type(e).__name__, e)}
    refuse = reading_room(kind, key, plan, reading_named(kind, key))
    if refuse:
        return {"ok": False, "error": refuse, "plan": plan}, 507
    state = _reading_put(kind, key, {
        "running": True, "say": "starting…", "error": "", "started": time.time(),
        "phase": "download", "done": plan.get("have") or 0, "total": plan.get("download"),
        "stopped": False, "queue": queue, "waiting": False})
    cancel = _import_cancel if _import_cancel is not None else threading.Event()
    CANCELS[(kind, key)] = cancel
    if _import_cancel is not None or (queue is not None and wait):
        # a speech package uploaded from this computer: its zip is in a temporary folder no restart keeps, so it is
        # no task to resume (it would fetch the model from the net instead).  A step of "get everything" is no task
        # of its own either: the queue's task holds it, with the steps after it (_queue_task)
        def work():
            _reading_work(kind, key, state, cancel)
        if wait:
            work()
        else:
            threading.Thread(target=work, daemon=True).start()
            return {"ok": True}, 200
        return {"ok": True, "job": state}, 200          # (its own end, whatever the table holds by now)
    # A TASK THAT OUTLIVES THE SERVER (a0.7.5 P4.4, lib/tasks.py): the job stays in its table for the pages; the
    # record on disk names it, and a start after a kill goes on from the .part and its sidecar (lib/download.py)
    tid = tasks.start("lookup", reading_named(kind, key), lambda t: _reading_task(t, kind, key, state, cancel),
                      resume={"kind": "reading", "what": kind, "key": key}, act=None,
                      label=("Cutting the %s sentences into words" % _lang_pair(key)) if kind == "cut" else
                      "Getting " + reading_named(kind, key), unit="bytes",
                      shown_as=_reading_entry(kind, key, state))
    state["task"] = tid
    if wait:
        th = (tasks._TASKS.get(tid) or {}).get("_thread")
        if th is not None:
            th.join()
    return {"ok": True}, 200


def _reading_entry(kind, key, state):
    """The id of a reading-help job's entry on the activity list (activity_now)."""
    return "lookup:%s:%s@%.3f" % (kind, key, state["started"])


def _reading_work(kind, key, state, cancel, heard=None):
    """Get (kind, key), saying it in its job `state` (and to `heard()` at each step: its task)."""
    import download

    def progress(done, total=None, phase="download"):
        state.update(done=done, total=total, phase=phase or state.get("phase"))
        if heard is not None:
            heard()

    def say(message):
        state["say"] = str(message).strip()

    try:
        mod = _reading_module(kind)
        if kind == "synonyms":
            mod.get(say=say, force=True, progress=progress, cancel=cancel)
        else:
            mod.build(*_reading_args(kind, key), say=say, progress=progress, cancel=cancel,
                      **{k: v for k, v in lookuppage.kwargs_for(kind, key).items() if k == "provider_id"})
        state["say"] = "done"
    except download.Cancelled:
        state["stopped"] = True
        state["say"] = "stopped"
    except SystemExit as e:
        state["error"] = str(e) or "it stopped"
    except OSError as e:
        # a line that dropped, a server that answered badly, a disk that
        # filled: said in the downloader's own words, which name what
        # happened -- the name of the exception class would not
        state["error"] = str(e) or "the connection or the disk failed"
    except Exception as e:
        state["error"] = "%s: %s" % (type(e).__name__, e)
    finally:
        PLANS.pop((kind, key), None)       # what is on disk has changed
        if kind == "speech":
            # ...and a model's plan counts the program when it is not there
            for part in getstt.PARTS:
                PLANS.pop((kind, part), None)
        if CANCELS.get((kind, key)) is cancel:
            CANCELS.pop((kind, key), None)
        state["finished"] = time.time()
        state["running"] = False
    if kind in ("corpus", "cut") and not state.get("error") and not state.get("stopped"):
        _words_after_corpus(key, state)


def _words_after_corpus(key, state):
    """A pair's sentences fetched again: its Words practice pack, when it has one, is built again as a task
    of its own (lib/wordspage.py rebuild_after_corpus).  After the corpus's job has ended, and never its
    failure: a pack that cannot be built now is the pair's page's to say."""
    code, _, gloss = key.partition("-")
    try:
        tid = wordspage.rebuild_after_corpus(code, gloss)
    except Exception:                                   # noqa: BLE001 -- the corpus is fetched whatever the pack does
        traceback.print_exc()
        return
    if tid:
        state["pack_task"] = tid


def _reading_task(t, kind, key, state, cancel):
    """The task's work: the job, with the task's Cancel as its Stop, and its end said as the task's."""
    t.record["_on_cancel"] = cancel.set
    last = [0.0]

    def heard():
        # the bytes, on the record too (at most once a second): /__work and the page that lists work left open
        # read them there
        now = time.monotonic()
        if now - last[0] >= 1.0:
            last[0] = now
            t.update(done=state.get("done") or 0, total=state.get("total") or 0, line=state.get("say") or "")
    _reading_work(kind, key, state, cancel, heard)
    if t.cancelled():
        raise tasks.Cancelled("Cancelled")
    if state.get("stopped"):
        # the person's Stop: the .part stays for the next press, and nothing offers it again
        raise tasks.Stopped("Stopped; what was fetched is kept for the next time", dismissed=True)
    if state.get("error"):
        raise RuntimeError(state["error"])
    return {"line": "Done"}


def _reading_resume(t):
    """After a restart (lib/tasks.py): the job back in its table, then -- by the mobile-data rule (lib/metered.py)
    -- on from what lib/download.py kept."""
    import metered
    kind, key = t.args.get("what"), t.args.get("key")
    if reading_check(kind, key)[0]:
        raise tasks.Stopped("This can no longer be fetched here", dismissed=True)
    job = reading_job(kind, key)
    if job and job.get("running"):
        raise tasks.Stopped("It is being fetched already", dismissed=True)
    try:
        plan = reading_plan(kind, key, fresh=True)
    except Exception:                                       # noqa: BLE001 -- the download says what is wrong
        plan = {}
    # the task names the table's entry BEFORE the entry is there: /__work never lists the two at once
    started = time.time()
    t.update(shown_as="lookup:%s:%s@%.3f" % (kind, key, started), done=plan.get("have") or 0,
             total=plan.get("download") or 0)
    state = _reading_put(kind, key, {
        "running": True, "say": "going on from what arrived" if t.record.get("again") else "resumed after Parseh restarted",
        "error": "", "started": started,
        "phase": "download", "done": plan.get("have") or 0, "total": plan.get("download"),
        "stopped": False, "queue": None, "waiting": False, "task": t.id, "resumed": True})
    cancel = threading.Event()
    CANCELS[(kind, key)] = cancel
    left = max(0, (plan.get("download") or 0) - (plan.get("have") or 0))
    try:
        if not t.record.get("again"):              # Start again was pressed: it goes at once, as a Get does
            metered.hold(t, left)
    except tasks.Cancelled:
        _reading_drop(kind, key)
        CANCELS.pop((kind, key), None)
        raise
    return _reading_task(t, kind, key, state, cancel)


tasks.resumer("reading", _reading_resume, final=True)
# GLOSSES WRITTEN BY PARSEH ITSELF (a0.8.7, workstream I; lib/glossjob.py): a job that lands through glossregion's
# rules, goes on after a restart, and builds the reader again after each landing, as the LLM's door does once
import glossjob             # noqa: E402


def _glossjob_rebuild(book):
    try:
        r = inproc.run_python(os.path.join(LIB, "tex2html.py"), ["--book", book], text=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as e:
        return {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
    return {"ok": r.returncode == 0, "error": (r.stderr or r.stdout or "").strip()[-400:] if r.returncode else ""}


def _glossjob_who(surface, where):
    try:
        if surface == "book":
            name = booklib.Book(where).meta.get("title") or os.path.basename(where)
        else:
            name = annwrite._meta(where).get("title") or os.path.basename(where)
    except (OSError, ValueError):
        name = os.path.basename(where)
    return "Glossing %s with Parseh%s" % (name, jobplace.here_said())


glossjob.REBUILD = _glossjob_rebuild
glossjob.WHO = _glossjob_who
# a Words practice pack whose build a restart stopped is built again (lib/wordspage.py, a0.8.0)
tasks.resumer("wordpack", lambda t: wordspage.build_resume(t))
# a pack fetched from a computer on a tap goes on from its part after a restart, and on Start again (a0.8.3 item 7)
tasks.resumer("words-pack-get", lambda t: __import__("syncpacks").resume_get(t))
tasks.resumer("wordmachine", lambda t: __import__("wordmachine").resume(t))   # a0.8.3: the pack's machine readings
tasks.resumer("take-all", lambda t: __import__("appholds").take_all_work(t))      # a0.8.3 item 5: the studio's Take all
# the ARASAAC pictograms a restart cut go on from the pictures here; Stop then Start again too (a0.8.3 item 6)
tasks.resumer("arasaac", lambda t: __import__("getarasaac").resume(t))
# **Start again** on the word analyzers a kill stopped (lib/getanalysis.py, imported only when it is pressed)
tasks.resumer("analysis-install", lambda t: __import__("getanalysis")._again(t))
# **Go on** with the sentence model's install a kill stopped: its downloads go on from what arrived (a0.8.5)
tasks.resumer("sentmodel-install", lambda t: __import__("getsentmodel")._again(t))
# a film a device sent for its words is let go when its job ends (lib/jobsdoors.py, a0.7.5 P4.2)
syncjobs.ON_ENDED.append(lambda rec: __import__("jobsdoors").film_job_ended(rec)
                         if (lambda s: isinstance(s, dict) and s.get("kind") == "film")(
                             (rec.get("args") or {}).get("source")) else None)     # a gloss's source is a text ("dictionary:…")
# the queue of heavy files a device fetches from its computers (lib/syncheavy.py, a0.7.5 P4.3)
tasks.resumer("fetch-queue", lambda t: __import__("syncheavy").resume(t))


def _backup_env():
    """The doors a backup load resumed after a restart goes through: the same as a request's (Handler._whole_env),
    with no request (lib/appsettings.py resumer)."""
    h = Handler.__new__(Handler)

    def after(kind):
        if kind in ("everything", "book"):
            try:
                h._write_library()
            except Exception:                           # noqa: BLE001 -- made again at the next start
                traceback.print_exc()
    return h._whole_env(), after


tasks.resumer("backup-load", appsettings.resumer(_backup_env))
tasks.canceller("backup-load", appsettings._cancelled)


def _sweep_heavy_parts():
    """The parts and whole files in the sync home's heavy/ that no queue owns (lib/syncheavy.py)."""
    import synclog
    if os.path.isdir(os.path.join(synclog.home(), "heavy")):
        import syncheavy
        syncheavy.sweep_parts(start=True)


def reading_stop(kind, key):
    """Stop (kind, key): a running one is asked to stop between two blocks
    and keeps what it fetched; one waiting in a queue leaves the queue."""
    with QUEUE_LOCK:
        if (kind, key) in QUEUE:
            QUEUE.remove((kind, key))
            _reading_drop(kind, key)
            waited = True
        else:
            waited = False
            now = QUEUE_TASK["now"]
            if now and now[:2] == (kind, key) and (kind, key) in CANCELS:
                QUEUE_TASK["now"] = None        # stopped below: a kill before it ends must not bring it back
    _queue_save()
    if waited:
        return True
    job = reading_job(kind, key) or {}
    if job.get("task") and job.get("running"):
        # a task (a0.7.5): its Stop (a0.8.3 item 6: kept, with Start again, not dismissed), which wakes it from a
        # wait for Wi-Fi too
        tasks.stop(job["task"])
    cancel = CANCELS.get((kind, key))
    if cancel is None:
        return bool(job.get("task"))
    cancel.set()
    return True


def reading_jobs():
    """Every job of the five kinds, copied: {kind: {key: job}}."""
    with DECOMPOSITION_LOCK:
        return {kind: {k: dict(v) for k, v in list(reading_table(kind).items())}
                for kind in READING_KINDS}


def queues_now():
    """Every "get everything", running or finished: {language: entry}."""
    with QUEUE_LOCK:
        return {code: dict(q) for code, q in QUEUES.items()}


def queue_steps(code, gloss):
    """What "get everything" for a language fetches, in the order it must:
    the dictionary first (a corpus of Japanese or Chinese is cut into words
    with it, and the model's mark reads it), the language's own component
    pack, then the sentences and the model of the pair it is glossed in.
    Only what is not here and could be."""
    steps = []
    if not lookup.available(code):
        steps.append(("dict", code))
    # a0.8.5: its lists of sounds (lib/soundlist.py), asked where the dictionary gives a word no sound
    for x in soundlist.lists(code):
        if not soundlist.installed("%s.%s" % (code, x["key"])):
            steps.append(("sounds", "%s.%s" % (code, x["key"])))
    # a0.8.7: its dictionaries in its own language (lib/owndict.py), the senses the glossing chooses from
    for x in owndict.sources(code):
        if not owndict.installed("%s.%s" % (code, x["key"])):
            steps.append(("own", "%s.%s" % (code, x["key"])))
    pack = decomposition.PREFERRED.get(code)
    if pack and not decomposition.about(pack):
        steps.append(("components", pack))
    # the word analyzer's own models (Chinese), where the analyzer is here to use them
    if (code in segmenter.MODELS and segmenter.available(code)
            and not all(m["have"] for m in segmenter.models(code))):
        steps.append(("words", code))
    if gloss != code and gloss in languages.LANGS:
        if not corpus.available(code, gloss):
            steps.append(("corpus", "%s-%s" % (code, gloss)))
        # every translator the pair's glossing asks for (a0.8.10: "everything" fetched one of the two)
        import glosstranslate
        wants = [p for p in glosstranslate.asked_for(code, gloss)["ids"]
                 if not translators._safe(translators.get(p).available, code, gloss)]
        steps += [("model", "%s-%s~%s" % (code, gloss, p)) for p in wants]
        # and the one a reader is shown by, the small one inside the page where it does the pair (a device reads by it
        # away from the computer): last, for the one got last is the one shown
        if translators.can(code, gloss) and not translators.available(code, gloss) and \
                translators.pid(translators.offering(code, gloss)) not in wants:
            steps.append(("model", "%s-%s" % (code, gloss)))
    return steps


def queue_plan(code, gloss):
    """What "get everything" costs, said before it starts: every step's plan,
    and the sums -- "at least" where a step's size is not known."""
    steps, total, kept, peak, unknown = [], 0, 0, 0, False
    for kind, key in queue_steps(code, gloss):
        try:
            p = reading_plan(kind, key)
        except Exception as e:
            p = {"download": None, "error": "%s: %s" % (type(e).__name__, e)}
        steps.append({"kind": kind, "key": key, "named": reading_named(kind, key), "plan": p})
        if p.get("download") is None:
            unknown = True
        total += (p.get("download") or 0) - (p.get("have") or 0)
        kept += p.get("kept") or 0
        # one at a time: the room needed at once is the largest step's, plus
        # what the steps before it have left on the disk
        peak = max(peak, kept - (p.get("kept") or 0) + (p.get("disk_peak") or 0))
    return {"steps": steps, "download": total, "kept": kept, "disk_peak": peak or None,
            "at_least": unknown}


def queue_start(code, gloss):
    """Put "get everything" for a language in the queue, and start the
    worker if it is not running.  ONE AT A TIME, ON THE SERVER: a queue kept
    by the page would die when a phone locks its screen, and two downloads
    at once only halve each other's speed."""
    if code not in languages.LANGS:
        return {"ok": False, "error": "no such language"}, 404
    plan = queue_plan(code, gloss)
    if not plan["steps"]:
        return {"ok": True, "nothing": True}, 200
    if plan["disk_peak"]:
        free = disk_free(reading_folder("dict"))
        if free < plan["disk_peak"]:
            return {"ok": False, "plan": plan, "error": reading_room(
                "dict", code, {"disk_peak": plan["disk_peak"]},
                "everything for %s" % languages.LANGS[code].name)}, 507
    with QUEUE_LOCK:
        added = 0
        for step in plan["steps"]:
            kind, key = step["kind"], step["key"]
            job = reading_job(kind, key)
            if (kind, key) in QUEUE or (QUEUE_TASK["now"] or ())[:2] == (kind, key):
                continue
            stopping = CANCELS.get((kind, key))
            if job and job.get("running") and not (job.get("queue") and stopping is not None and stopping.is_set()):
                continue        # (a queue's step that is being stopped is asked for anew: it waits for that to end)
            QUEUE.append((kind, key))
            _reading_put(kind, key, {"running": False, "waiting": True, "queue": code,
                                     "say": "waiting its turn", "error": "",
                                     "stopped": False})
            added += 1
        q = QUEUES.get(code)
        if not q or not q.get("running") or q.get("stopped"):
            QUEUES[code] = {"running": True, "started": time.time(), "steps": added,
                            "done": 0, "error": "", "gloss": gloss}
        else:
            q["steps"] += added
        if not QUEUE_WORKER["running"]:
            QUEUE_WORKER["running"] = True
            # THE QUEUE OUTLIVES THE SERVER (a0.7.5, P4.4): one task of lib/tasks.py holds every step still to come
            # and the one running, so a start after a kill goes on with the whole of it (_queue_resume).  Started with
            # QUEUE_LOCK held, which is the order: the tasks' lock comes after it
            tid = tasks.start("lookup", "Getting everything", _queue_task, act=None, unit="bytes",
                        label="Getting everything for " + ", ".join(
                            languages.LANGS[c].name for c in QUEUES if c in languages.LANGS and QUEUES[c].get("running")),
                        resume={"kind": "reading-queue"}, queue=_queue_saved(None),
                        langs={c: q.get("gloss") or "en" for c, q in QUEUES.items() if q.get("running")})
            _queue_take(tasks.held(tid))
    _queue_save()
    return {"ok": True, "plan": plan}, 200


def queue_stop(code):
    """Stop "get everything" for a language: the steps still waiting leave
    the queue, and the one running is stopped."""
    with QUEUE_LOCK:            # let go before the save, which takes QUEUE_SAVE first
        _queue_drop((code,))
    _queue_save()               # before the answer: what was stopped does not come back after a kill (a0.8.8)
    return True


def _queue_drop(codes):
    """These languages' steps leave the queue, and the one running is told to stop.  Under QUEUE_LOCK."""
    for kind, key in [s for s in QUEUE if (reading_job(*s) or {}).get("queue") in codes]:
        QUEUE.remove((kind, key))
        _reading_drop(kind, key)
    for (kind, key), cancel in list(CANCELS.items()):
        if (reading_job(kind, key) or {}).get("queue") in codes:
            cancel.set()
    now = QUEUE_TASK["now"]
    if now and now[2] in codes:
        QUEUE_TASK["now"] = None
    for code in codes:
        q = QUEUES.get(code)
        if q and q.get("running"):
            q["stopped"] = True


# THE QUEUE'S TASK HAS THE PLACE from its start to its last step, or to its Cancel; only the one that has it takes steps
# or saves the queue.  A cancelled one gives it up at once, so what is asked for next is a queue of its own.
QUEUE_TASK = {"t": None, "now": None}     # the task that has the place, and the step it is on
QUEUE_SAVE = threading.Lock()             # one save of its record at a time (_queue_save)
QUEUE_RUN = threading.Lock()              # one worker at a time: a new queue waits for a cancelled one's last step


def _queue_saved(now):
    """What the queue's record keeps: the step running (if any), then every step waiting, each with its language."""
    with QUEUE_LOCK:
        out = [list(now)] if now else []
        for kind, key in QUEUE:
            out.append([kind, key, (reading_job(kind, key) or {}).get("queue")])
    return out


def _queue_save():
    """The queue's record as the queue is now.  Read and written in one go: two threads save (the request that starts
    a queue, and the worker), and what was read first must not be written last.  QUEUE_SAVE, then QUEUE_LOCK, which is
    let go before t.update: that tells the pages' long poll too (lib/workstate.py), whose lock is none of these."""
    with QUEUE_SAVE:
        with QUEUE_LOCK:
            t, now = QUEUE_TASK["t"], QUEUE_TASK["now"]
            if t is None:
                return
            fields = {"queue": _queue_saved(now),
                      "langs": {c: q.get("gloss") or "en" for c, q in QUEUES.items() if q.get("running")}}
            q = QUEUES.get(now[2]) if now else None
            if q and q.get("started"):
                # the language's own entry on the list (activity_now) is this task's: /__work lists it once
                fields["shown_as"] = "lookup:all:%s@%.3f" % (now[2], q["started"])
        t.update(**fields)


def _queue_mine(t):
    """Has this task the place?  Under QUEUE_LOCK."""
    has = QUEUE_TASK["t"]
    return has is not None and has.id == t.id


def _queue_take(t):
    """This task has the place from here.  Under QUEUE_LOCK."""
    QUEUE_WORKER["running"] = True
    QUEUE_TASK.update(t=t, now=None)
    t.on_cancel(lambda: _queue_cancel(t))


def _queue_leave():
    """Nobody has the place.  Under QUEUE_LOCK."""
    QUEUE_WORKER["running"] = False
    QUEUE_TASK.update(t=None, now=None)
    for q in QUEUES.values():
        if q.get("running"):
            q["running"] = False
            q["finished"] = time.time()


def _queue_cancel(t):
    """The whole queue's Stop or Cancel: nothing of it goes on, and its record keeps what was left (a Stop's Start
    again goes on with that).  QUEUE_SAVE, then QUEUE_LOCK.  Nothing when it no longer has the place."""
    with QUEUE_SAVE:
        with QUEUE_LOCK:
            if not _queue_mine(t):
                return
            left = _queue_saved(QUEUE_TASK["now"])
            _queue_drop(tuple(QUEUES))
            _queue_leave()
        t.update(queue=left)


def _queue_task(t):
    """The queue's task: its worker, in the task's thread; its Cancel stops every language's queue."""
    with QUEUE_LOCK:
        pass                    # started under it: from here the task has the place, and its Cancel is heard
    if t.cancelled():
        _queue_cancel(t)        # pressed before there was a hook to call
    try:
        with QUEUE_RUN:
            _queue_work(t)
    except Exception:
        _queue_cancel(t)
        raise
    if t.cancelled():
        raise tasks.Cancelled("Cancelled")
    return {"line": "Done"}


def _queue_resume(t):
    """After a restart: "get everything" goes on as a whole -- the step that was running first (from its .part),
    then every step that waited -- by the mobile-data rule (lib/metered.py)."""
    import metered
    steps = [s for s in (t.record.get("queue") or []) if isinstance(s, list) and len(s) == 3]
    if not steps:
        return {"line": "Done"}         # ended but for its last word: it takes no place from another
    langs = t.record.get("langs") or {}
    now = time.time()
    # named before the language's entry is made: /__work never lists the two at once
    t.update(shown_as="lookup:all:%s@%.3f" % (steps[0][2], now))
    with QUEUE_LOCK:
        joins = QUEUE_WORKER["running"]     # a queue was started since: these steps go on in it, after its own
        if not joins:
            _queue_take(t)
        for kind, key, code in steps:
            if reading_check(kind, key)[0] or (kind, key) in QUEUE or (reading_job(kind, key) or {}).get("running") \
                    or (QUEUE_TASK["now"] or ())[:2] == (kind, key):
                continue
            QUEUE.append((kind, key))
            _reading_put(kind, key, {"running": False, "waiting": True, "queue": code,
                                     "say": "waiting its turn (after Parseh restarted)", "error": "",
                                     "stopped": False})
            q = QUEUES.get(code)
            if not q or not q.get("running"):
                QUEUES[code] = {"running": True, "started": now, "steps": 0, "done": 0, "error": "",
                                "gloss": langs.get(code) or "en", "resumed": True}
            QUEUES[code]["steps"] += 1
    if joins:
        _queue_save()
        raise tasks.Stopped("It goes on with the queue that runs", dismissed=True)
    left = 0
    for kind, key, _code in steps:
        try:
            p = lookuppage.known_plan(kind, key) or {}
            left += max(0, (p.get("download") or 0) - (p.get("have") or 0))
        except Exception:                               # noqa: BLE001 -- a size is a courtesy
            pass
    try:
        metered.hold(t, left)
    except Exception:                                   # noqa: BLE001 -- its Cancel among them
        _queue_cancel(t)
        raise
    return _queue_task(t)


tasks.resumer("reading-queue", _queue_resume, final=True)


def _queue_work(t):
    """The queue's one worker: a step at a time, until none is left or the task has the place no more."""
    while True:
        with QUEUE_LOCK:
            if not _queue_mine(t):
                return
            if not QUEUE:
                _queue_leave()
                break
            kind, key = QUEUE.pop(0)
            job = reading_job(kind, key) or {}
            code = job.get("queue")
            QUEUE_TASK["now"] = (kind, key, code)       # taken and named in one go: no save finds it in neither place
            cancel = None
            if not job.get("running"):                  # (running: pressed by itself; reading_start says "already")
                cancel = CANCELS[(kind, key)] = threading.Event()   # a Stop is heard before the download has begun
            q = QUEUES.get(code) or {}
        _queue_save()
        q["now"] = reading_named(kind, key)
        if cancel is not None and cancel.is_set():
            answer = {"ok": True, "job": {"stopped": True}}
            with QUEUE_LOCK:
                if (kind, key) not in QUEUE:
                    _reading_drop(kind, key)            # it never ran, and is no job
        else:
            answer, _ = reading_start(kind, key, queue=code, wait=True, _import_cancel=cancel)
        job = answer.get("job") or reading_job(kind, key) or {}
        with QUEUE_LOCK:
            if cancel is not None and CANCELS.get((kind, key)) is cancel:
                CANCELS.pop((kind, key))
            mine = _queue_mine(t)
            if not answer.get("ok"):
                # refused before it started (no room, a corpus before its
                # dictionary): said in the row, and the rest of the queue goes on
                if mine and (kind, key) not in QUEUE:
                    _reading_put(kind, key, {"running": False, "error": answer.get("error"),
                                             "queue": code, "started": time.time(),
                                             "finished": time.time()})
                q["error"] = answer.get("error") or ""
            elif job.get("error"):
                q["error"] = job["error"]
            q["done"] = q.get("done", 0) + 1
            if mine:
                if code and not any((reading_job(*s) or {}).get("queue") == code for s in QUEUE):
                    q["running"] = False
                    q["finished"] = time.time()
                QUEUE_TASK["now"] = None
        if mine:
            _queue_save()
        elif answer.get("ok") and not job.get("stopped") and not job.get("error"):
            # cancelled, but this step was through before it heard: Start again need not fetch it
            with QUEUE_SAVE:
                t.update(queue=[s for s in t.record.get("queue") or [] if s[:2] != [kind, key]])
    with QUEUE_SAVE:
        t.update(queue=[], langs={})


# ------------------------------------------------------------------ activity
# WHAT COUNTS AS WORK, for the list every page shows (lib/activity.py, drawn
# by lib/activity.js): the requests that pack, unpack, build, align or carry
# a file of somebody's own.  Asked of the address alone, before the body is
# read -- so the upload itself is on the list, not only what is done with it
# afterwards -- and answered with (kind, label, after): `after` is what the
# entry says it is doing once the body is in.
#
# THE SAME ADDRESSES lib/activity.js hooks a download link by (DOWNLOAD
# there): a link it marks with ?job= must land on a request registered here,
# or the page would wait for an entry that never comes.
#
# A picture or a recording put into one document or one deck is a click
# like any other, and counts only past BIG_BODY; everything else here is
# long by what it does, whatever its size.
BIG_BODY = 4 * 1024 * 1024
SHAPE_WORDS = {"text": "the text alone", "linked": "everything but the recording",
               "full": "all of it"}
NARRATION_WORK = {
    "audio": "Uploading the recording %(file)s for %(book)s",
    "import": "Importing the narration file %(file)s into %(book)s",
    "align": "Aligning the narration of %(book)s",
    "spread": "Spreading a recording over its stretch of %(book)s",
    "region": "Moving a recording's stretch in %(book)s",
    "remove": "Taking a recording off %(book)s",
    "restore": "Putting the narration of %(book)s back",
    "transcript": "Saving a transcript for %(book)s",
}


def named(title):
    """A title inside an English sentence, quoted and ISOLATED (U+2068 ...
    U+2069): a Persian or an Arabic one would otherwise pull the words
    around it into its own direction and the sentence would read backwards."""
    return "\u201c\u2068%s\u2069\u201d" % title


def _book_named(url_path):
    """The book an address inside it belongs to, as a quoted title -- or
    "a book" where there is none (the refusal is the route's to give)."""
    m = re.match(r"^(/books/.+?)(?:/reader)?/(?:__|notes(?:/|$))", url_path)
    book = book_dir(m.group(1)) if m else None
    if not book:
        return "a book"
    try:
        b = booklib.Book(book)
        return named(b.title_latin or b.title or os.path.basename(book))
    except Exception:
        return named(os.path.basename(book))


def _video_named(vid):
    try:
        found = ytpages.find_video(vid)
    except Exception:
        found = None
    meta = (found or [None])[0] or {}
    return named(meta.get("title") or meta.get("title_native") or vid)


def _doc_named(doc_id):
    """A studio document by its title -- in the studio's own library; a
    note's title is not looked up (its library is the request's to point
    at), and its id says enough."""
    try:
        meta, _md = studio.store.get(doc_id)
        return named(meta.get("title") or doc_id)
    except Exception:
        return named(doc_id)


def _deck_named(folder, slug):
    try:
        return named(studio.decks.get_deck(folder, slug)["name"])
    except Exception:
        return named(slug)


def _studio_work(method, sub, whose, length, file):
    """The studio's long routes, for the studio itself (whose None) or for
    the notes of a book or a video (whose() names them).

    `whose` is ASKED ONLY ONCE THE ADDRESS IS ONE OF THESE: naming a video
    walks the video shelf, and every request under a notes mount comes
    through here -- each script, stylesheet and picture of a note's page --
    while nearly none of them is long work."""
    def of():
        return "the notes on " + whose() if whose else "the studio library"
    if method == "GET" and sub == "/api/export":
        return "backup", "Packing the backup of " + of(), None
    if method == "POST" and sub == "/api/download":
        return "download", ("Packing notes on %s to download" % whose() if whose
                            else "Packing documents to download"), None
    m = re.match(r"^/download/([a-z0-9\-]+)/(zip|texzip|pdf|html)$", sub)
    if method == "GET" and m:
        doc = named(m.group(1)) if whose else _doc_named(m.group(1))
        return ("download", {"zip": "Packing %s to download", "texzip": "Packing the LaTeX of %s to download",
                             "pdf": "Sending the PDF of %s", "html": "Making the HTML page of %s"}[m.group(2)] % doc, None)
    if method == "POST" and sub == "/api/docs/zip":
        return "upload", "Importing %s into %s" % (file, of()), "importing"
    if method == "POST" and sub == "/api/library/zip":
        return "restore", "Restoring %s from %s" % (of(), file), "putting it back"
    m = re.match(r"^/api/docs/([a-z0-9\-]+)/build$", sub)
    if method == "POST" and m:
        doc = named(m.group(1)) if whose else _doc_named(m.group(1))
        return "compile", "Building the PDF of " + doc, None
    if method == "POST" and length > BIG_BODY:
        if sub == "/api/docs":
            return "upload", "Uploading a document into " + of(), "saving"
        m = re.match(r"^/api/docs/([a-z0-9\-]+)/(images|audio)$", sub)
        if m:
            return "upload", "Uploading %s into %s" % (file, of()), "saving"
    return None


def _decks_work(method, sub, length, file):
    """The exercise decks' long routes (markdown/app/deckroutes.py)."""
    F, S = r"([a-z]+)", r"([a-z0-9][a-z0-9-]*)"
    if method == "GET" and sub == "/api/backup":
        return "backup", "Packing the backup of every deck", None
    m = re.match(r"^/api/decks/%s/%s/export$" % (F, S), sub)
    if method == "GET" and m:
        return "download", "Exporting the deck " + _deck_named(*m.groups()), None
    m = re.match(r"^/api/decks/%s/%s/export-html$" % (F, S), sub)
    if method == "POST" and m:
        return "download", "Exporting exercises of the deck %s to HTML" % _deck_named(*m.groups()), None
    if method == "POST" and sub == "/api/import":
        return "upload", "Importing the deck " + file, "importing"
    if method == "POST" and sub == "/api/restore":
        return "restore", "Restoring the decks from " + file, "putting them back"
    if method == "POST" and length > BIG_BODY and \
            re.match(r"^/api/decks/%s/%s/(images|audio)$" % (F, S), sub):
        return "upload", "Uploading %s into a deck" % file, "saving"
    return None


def long_work(method, path, query, length=0):
    """-> (kind, label, after) for a request worth an entry on the activity
    list, or None for everything else -- which is nearly every request."""
    q = lambda k: (query.get(k) or [""])[0]
    # what the page says the file is called (the bundle doors, the Anki
    # inbox and the narration's upload are sent ?name=), and its size, which
    # is the Content-Length and never the page's word
    fname = re.sub(r"[\x00-\x1f]", "", os.path.basename(q("name")))[:80]
    size = activity.size(length) if length else ""
    file = (named(fname) if fname else "a file") + (" (%s)" % size if size else "")
    yt = ytpages.BASE
    decks_base = DECKS_BASE
    if path.startswith(STUDIO_BASE + "/"):
        # a file opened from the computer is served by the same routes under /open/<sid>
        sub = re.sub(r"^/open/[0-9a-f]{12}(?=/)", "", path[len(STUDIO_BASE):])
        return _studio_work(method, sub, None, length, file)
    m = re.match(r"^(/books/[^/]+(?:/[^/]+)?)/notes(/.*)?$", path)
    if m:
        return _studio_work(method, m.group(2) or "/", lambda: _book_named(path),
                            length, file)
    m = re.match(r"^%s/v/([^/]+)/notes(/.*)?$" % re.escape(yt), path)
    if m:
        vid = m.group(1)
        return _studio_work(method, m.group(2) or "/", lambda: _video_named(vid),
                            length, file)
    if path.startswith(decks_base + "/"):
        return _decks_work(method, path[len(decks_base):], length, file)
    if method == "GET":
        if path == "/settings/api/backups/everything":
            return "backup", "Packing the backup of everything", None
        if path == "/words/api/backup":
            return "backup", "Packing the backup of your Words", None
        if path == "/books/__backup":
            return "backup", "Packing the backup of every book", None
        if path == yt + "/api/backup":
            return "backup", "Packing the backup of every video", None
        if path.startswith("/books/") and path.rstrip("/").endswith("/__download"):
            shape = SHAPE_WORDS.get(q("audio").strip().lower())
            return "download", "Packing %s to download%s" % (
                _book_named(path), " (%s)" % shape if shape else ""), None
        if path.startswith("/books/") and path.endswith("/__narration/export"):
            return "download", "Packing the narration of " + _book_named(path), None
        m = re.match(r"^%s/v/([^/]+)/__download/?$" % re.escape(yt), path)
        if m:
            return "download", "Packing the video %s to download" % _video_named(m.group(1)), None
        m = re.match(r"^/anki/build/(?:[a-z]+/)?([a-z0-9][a-z0-9-]*)\.apkg$", path)
        if m:
            return "build", "Building the Anki deck " + named(m.group(1)), None
        return None
    if method != "POST":
        return None
    if path == "/books/__upload":
        return "upload", "Uploading " + file, "installing"
    if path == "/__add/file":
        return "upload", "Copying in " + file, "looking at it"
    if path == "/books/__restore":
        return "restore", "Restoring books from " + file, "putting them back"
    if path == "/settings/api/backups/everything/load":
        return "restore", "Restoring everything from " + file, "putting it back"
    if path == "/books/__empty":
        return "build", "Writing a new book", None
    if path == "/books/__relist":
        return "build", "Writing the list of books again", None
    if path == "/books/__make":
        return "upload", "Making the folder of a book for an agent, from " + file, "writing it"
    if path.startswith("/books/"):
        if re.match(r"^/books/.+/__append/?$", path):
            return "build", "Adding text to " + _book_named(path), None
        if re.match(r"^/books/.+/__making/part/?$", path):
            return "upload", "Adding a part of the text to %s from %s" % (_book_named(path), file), "writing it"
        m = re.search(r"/__narration/([a-z]+)/?$", path)
        if m:
            say = NARRATION_WORK.get(m.group(1), "Working on the narration of %(book)s")
            # once an upload is in, the file is put in its place and the
            # reader built again: that is what the entry then says
            return "narration", say % {"book": _book_named(path), "file": file}, \
                {"audio": "rebuilding the reader", "import": "unpacking"}.get(m.group(1))
        if path.rstrip("/").endswith("/__save/subtimes.json"):
            return "narration", "Saving the times set by hand in " + _book_named(path), None
        if path.rstrip("/").endswith("/__region/apply"):
            # one edit a chunk, then the reader built again
            return "build", "Glossing part of %s from an LLM's answer" % _book_named(path), None
        if path.rstrip("/").endswith("/__clip/estimate"):
            # seconds for an hour of a recording, and up to a minute for four:
            # long enough to be on the list, where a page elsewhere sees it
            return "narration", "Estimating the timings of %s by the sound" % (
                _book_named(path)), None
        return None
    if path == yt + "/api/upload":
        return "upload", "Uploading " + file, "installing"
    if path == yt + "/api/restore":
        return "restore", "Restoring videos from " + file, "putting them back"
    if path == yt + "/api/film":
        return "upload", "Receiving " + file, "looking at it"
    if path == yt + "/api/local":
        return "install", "Adding a video from a file on this machine", None
    if path == yt + "/api/add":
        return "install", "Adding a video", None
    if path == yt + "/api/prepare":
        return "compile", "Preparing the prompt for a video", None
    if path == yt + "/api/region/apply":
        return "install", "Glossing part of a video from an LLM's answer", None
    if path == yt + "/api/estimate":
        return "narration", "Estimating a video's timings by the sound", None
    if path == "/anki/sync/upload":
        return "upload", "Uploading %s to the Anki inbox" % file, "saving"
    if path == "/anki/sync/run":
        return "install", "Syncing an Anki export with the card store", None
    if path == "/anki/sync/bootstrap":
        return "install", "Bringing decks in from an Anki export", None
    return None


# what each of the reading help's job tables is called on the list: its
# name among the entries, and the sentence (%s is the language, the pair or
# the pack).  The tables are read afresh each time, never copied.
LOOKUP_WORK = (
    ("dict", lambda: DICT_JOBS, "Getting the %s dictionary"),
    ("corpus", lambda: CORPUS_JOBS, "Getting the %s parallel sentences"),
    ("cut", lambda: CUT_JOBS, "Cutting the %s sentences into words"),
    ("model", lambda: MT_JOBS, "Getting the %s translation model"),
    ("components", lambda: DECOMPOSITION_JOBS, "Getting the %s component pack"),
    ("synonyms", lambda: {"": SYN_JOB} if SYN_JOB else {}, "Getting the synonym table"),
    ("speech", lambda: STT_JOBS, "Getting %s"),
)


def _lang_pair(key):
    """"fa-en" -> "Persian-English", "fa" -> "Persian"; a code the registry
    does not know is shown as it is.  A model's key that names its translator
    ("fa-it~nllb", a0.8.3) says the translator's name after the pair."""
    key, _, who = str(key).partition("~")
    names = []
    for code in key.split("-"):
        if "." in code and languages.LANGS.get(code.partition(".")[0]):
            V = languages.LANGS[code.partition(".")[0]].with_variety(code.partition(".")[2])
            if V.variety:                      # a variety: "Egyptian Arabic"
                names.append(V.variety_name)
                continue
        L = languages.LANGS.get(code)
        if L is None:
            try:
                L = languages.gloss(code)
            except KeyError:
                L = None
        names.append(L.name if L else code)
    if who:
        p = translators.get(who)
        return "%s (%s)" % ("\u2013".join(names), p.PROVIDER["name"] if p else who)
    return "\u2013".join(names)


def build_entry(book, started):
    """The name of one build of a book on the activity list: the book and
    WHEN -- a page that saw the last build of it finish must still hear
    about the next one, and a name used twice would already be "seen"."""
    return "build:%s@%.3f" % (on_shelf(book), started or 0)


def guide_entry(started):
    """The name of one compile of the HTML guide on the activity list: like
    a book's build, named by WHEN, so the next compile is news again."""
    return "guide:compile@%.3f" % (started or 0)


def on_shelf(book):
    """A book's directory as its address under /books/ names it: english/mini-en,
    or mini-en for a book from before languages.  The shelf's own view, and
    not build.sh's (bookbuild.book_arg): the address is what the list links
    to and what names the build's entry."""
    shelf = os.path.realpath(books_shelf())
    return os.path.relpath(os.path.realpath(book), shelf).replace(os.sep, "/")


def lent_build_status(book, st):
    """A book's build status, or -- when the newest build of it was lent to a
    paired computer (lib/syncjobs.py) -- that job's, in the same shape, so the
    page that polls __build/status follows it unchanged.  `on`: the computer that built it, by name, where this one
    is paired with others (a0.8.8)."""
    st = dict(st, on=jobplace.on_said([jobplace.mine()]) if st.get("state") != "idle" else "")
    if st.get("state") == "running":
        return st
    lent = syncjobs.latest_for("book-build", syncjobs.book_unit(book))
    if not lent or (st.get("started") and lent["at"] < st["started"]):
        return st
    state = {"done": "done", "failed": "failed", "cancelled": "failed"}.get(lent["state"], "running")
    line = lent["say"] if state != "failed" else (lent["reason"] or "the build failed")
    return dict(st, state=state, log=[line], lent=lent, on=lent.get("taken_by_name") or "")


def lent_estimate_answer(args, res):
    """A lent estimate's result (wavealign's own answer), made the door's."""
    if len((res or {}).get("pieces") or []) != len(args["texts"]):
        return {"ok": False, "error": "the estimate did not come back with one time for each piece"}
    return estimate_answer(res, args["start"], args["end"], args["kind"])


def _whisper_here(model):
    """Speech to text and this model installed on this computer."""
    try:
        gs = sttjobs._getstt()
        return bool(gs.runtime_ready() and (not model or gs.model_ready(model)))
    except Exception:                                   # noqa: BLE001
        return False


# THE BOOKS PAGE NEVER STALE (a0.8.5).  books/index.html is a file (it also opens off the disk), written by
# lib/make_index.py: by every door that changes the shelf here, and -- the guarantee -- whenever /books/ is asked
# and the shelf no longer matches the stamp the page was written with (make_index.shelf_stamp: the folders, their
# book.json and reader times; a few stats, never the page itself).  Sync changes the shelf from outside any door: a
# book taken, deleted, moved, removed from this device only, fetched back.  After it the page is written once
# (books_page_soon), so that the file is right for a person who opens it from the disk too.
_BOOKS_PAGE = {"lock": threading.Lock(), "timer": None, "tlock": threading.Lock()}


def books_page_write(why=""):
    """Write the Books page now -> {"ok", "error"}.  One at a time; never raises."""
    with _BOOKS_PAGE["lock"]:
        try:
            # the shelf this server serves, said to the tool (lib/make_index.py shelf_dir): a harness that points
            # books.BOOKS_DIR at a tree of its own gets that tree's page, never the checkout's
            r = inproc.run_python(os.path.join(LIB, "make_index.py"), cwd=ROOT, text=True, timeout=600,
                                  env=dict(os.environ, PARSEH_BOOKS_DIR=booklib.BOOKS_DIR,
                                           PARSEH_SCRATCH_ROOT=scratch.root()))
        except (OSError, subprocess.SubprocessError) as e:
            return {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
    return {"ok": r.returncode == 0,
            "error": ((r.stderr or r.stdout or "").strip().splitlines() or ["it failed"])[-1]
                     if r.returncode else ""}


SHELF_KINDS = ("books", "videos", "decks", "docs", "texts", "names", "words")


def shelf_stamp_of(kind, of=lambda name: ""):
    """The stamp of one shelf as this install has it now (/api/shelf-stamp): the books' from make_index.shelf_stamp,
    the videos', the decks' and the studio documents' from make_index.dir_stamp over sync's own shelves (the folders
    the pages draw); the Texts', one book's or video's names and one pair of Words from make_index.files_stamp, `of`
    naming which (the query's own words) -> the stamp, or None: no such thing."""
    import syncunits
    if kind == "texts":
        return make_index.files_stamp(str(syncunits.SHELVES["texts"]))
    if kind == "words":
        pair = "%s-%s" % (of("code"), of("gloss"))
        return make_index.files_stamp(os.path.join(str(syncunits.SHELVES["words"]), pair)) if syncunits.word_pair_ok(pair) else None
    if kind == "names":
        import namespage
        found = namespage._where({"book": of("book") or None, "video": of("video") or None}, book_dir, video_dir)
        return make_index.files_stamp(found[1], deep=False) if found else None
    if kind == "books":
        return make_index.shelf_stamp(booklib.BOOKS_DIR)
    if kind == "docs":
        return make_index.dir_stamp(str(syncunits.SHELVES["library"]), "meta.json")
    root = syncunits.SHELVES.get("videos" if kind == "videos" else "exercises")
    if not root:
        root = ytpages.VIDEOS if kind == "videos" else str(sys.modules["decks"].DIR) if "decks" in sys.modules else ""
    return make_index.dir_stamp(str(root), "video.json" if kind == "videos" else "deck.json")


def books_page_fresh(why=""):
    """Write the Books page when it no longer lists what is on the shelf -> {"ok", "error", "written"}."""
    shelf = booklib.BOOKS_DIR
    try:
        if make_index.page_stamp(os.path.join(shelf, "index.html")) == make_index.shelf_stamp(shelf):
            return {"ok": True, "error": "", "written": False}
    except OSError as e:
        return {"ok": False, "error": str(e), "written": False}
    out = books_page_write(why)
    if not out["ok"]:
        print("!! the Books page could not be written (%s): %s" % (why or "stale", out["error"]), flush=True)
    return dict(out, written=out["ok"])


def books_page_soon(delay=3.0, why="sync"):
    """books_page_fresh in `delay` seconds, once: a later call moves it (a sync taking ten books writes it once)."""
    def run():
        with _BOOKS_PAGE["tlock"]:
            if _BOOKS_PAGE["timer"] is not t:
                return
            _BOOKS_PAGE["timer"] = None
        try:
            books_page_fresh(why)
        except Exception as e:                      # noqa: BLE001 -- never sync's failure
            print("!! the Books page after %s: %s" % (why, e), flush=True)
    with _BOOKS_PAGE["tlock"]:
        if _BOOKS_PAGE["timer"] is not None:
            _BOOKS_PAGE["timer"].cancel()
        t = threading.Timer(delay, run)
        t.daemon = True
        _BOOKS_PAGE["timer"] = t
        t.start()


def books_after_sync(uid, *_):
    """A partner's version or deletion of a unit written here, a move carried out, a thing removed from this
    device (lib/syncexchange.py ON_TAKEN, ON_MOVED, ON_REMOVED): a book's changes the Books page."""
    if str(uid or "").startswith("book:"):
        books_page_soon(3.0, "sync")


def book_text_came(uid, *_):
    """The same, for the reader a device has just made itself (lib/readerpass.py text_came)."""
    if str(uid or "").startswith("book:"):
        import syncunits
        readerpass.text_came(syncunits.locate(uid).where)


def builds_arrived(uids):
    """A partner's reader or PDF written here (lib/syncbuilds.py): a book's
    card must open it, so the library page is written again."""
    if any(u.startswith("book:") for u in uids):
        lent_applied({"kind": "book-build"})


def lent_applied(job):
    """A lent book build's PDF and reader written here: the library page too."""
    if job.get("kind") in ("book-build", "narration-align"):
        books_page_write(job.get("kind"))


def activity_now():
    """What /__activity answers: every long request (lib/activity.py) and,
    merged in at the moment of asking, every book being built, the HTML
    guide being compiled, and every dictionary, corpus, model, component
    pack or synonym table being fetched -- running, or finished within
    activity.KEEP seconds."""
    extra, now = [], time.time()
    for book, job in bookbuild.jobs():
        if job["state"] not in ("running", "done", "failed"):
            continue
        # a build over for longer than the list keeps finished work is not
        # looked at again: the job table keeps every build since the server
        # started, and every page asks this every few seconds
        if job["state"] != "running" and now - (job["finished"] or 0) > activity.KEEP:
            continue
        try:
            b = booklib.Book(book)
            title = b.title_latin or b.title or os.path.basename(book)
        except Exception:
            title = os.path.basename(book)
        arg = on_shelf(book)
        # a book's own page is its reader, once it has one; the library page
        # (where its card is) until then
        page = ("/books/%s/reader/" % arg
                if os.path.isfile(os.path.join(book, "reader", "index.html")) else "/books/")
        last = next((ln.strip() for ln in reversed(job["log"]) if ln.strip()), None)
        extra.append(activity.entry(
            build_entry(book, job["started"]), "build",
            {"pdf": "Building the PDF of %s", "draft": "Making the PDF of the chapters so far of %s"
             }.get(job["what"], "Rebuilding the reader of %s") % named(title) + jobplace.here_said(),
            job["started"], stage=last, page=page,
            finished=job["finished"] if job["state"] != "running" else None,
            ok=job["state"] == "done"))
    # the guide's compile (lib/guidebuild.py), started from its front page:
    # that page says so in its own box, and every other page -- the hub
    # above all -- hears of it only from here
    job = guidebuild.job()
    if job.get("started") and job.get("state") in ("running", "done", "failed") \
            and (job["state"] == "running" or now - (job.get("finished") or 0) <= activity.KEEP):
        last = next((ln.strip() for ln in reversed(job["log"]) if ln.strip()), None)
        extra.append(activity.entry(
            guide_entry(job["started"]), "compile", "Compiling the guide" + jobplace.here_said(), job["started"],
            stage=last, page="/guide/",
            finished=job.get("finished") if job["state"] != "running" else None,
            ok=job["state"] == "done"))
    for name, table, say in LOOKUP_WORK:
        # the component packs' table is the one written under a lock; the
        # others are replaced whole or changed a key at a time, and a copy
        # of the items is enough to read them without one
        with DECOMPOSITION_LOCK:
            rows = [(k, dict(v)) for k, v in list(table().items())]
        for key, job in rows:
            running = bool(job.get("running"))
            if not job.get("started") or not (running or job.get("finished")) \
                    or (not running and now - job["finished"] > activity.KEEP):
                continue
            if job.get("queue"):
                continue                # "get everything" is one entry, below
            what = (decomposition.PACKS.get(key, {}).get("name", key)
                    if name == "components" else
                    getstt.part_name(key) if name == "speech" else _lang_pair(key))
            extra.append(activity.entry(
                "lookup:%s:%s@%.3f" % (name, key, job["started"]), "lookup",
                say % what if "%s" in say else say, job["started"],
                done=job.get("done") if running else None,
                total=job.get("total") if running else None,
                stage=job.get("say") or None,
                # its bar in the Working… indicator while the bytes come (a0.8.3 item 6)
                unit="bytes" if running and job.get("phase") in (None, "download") and job.get("total") else None,
                page=SPEECH_PAGE if name == "speech" else READING_HELP,
                finished=None if running else job.get("finished"),
                # a download the person stopped did not fail, and did not
                # finish either: not "Done"
                ok=not job.get("error") and not job.get("stopped")))
    # "GET EVERYTHING" FOR A LANGUAGE, as one entry: its steps run one after
    # another in the queue's worker, and a list that named each would flicker
    # from one to the next; this one says which it is on
    for code, q in queues_now().items():
        running = bool(q.get("running"))
        if not q.get("started") or (not running and now - (q.get("finished") or 0)
                                    > activity.KEEP):
            continue
        L = languages.LANGS.get(code)
        extra.append(activity.entry(
            "lookup:all:%s@%.3f" % (code, q["started"]), "lookup",
            "Getting everything for %s" % (L.name if L else code), q["started"],
            stage=("%d of %d: %s" % (min(q.get("done", 0) + 1, q.get("steps") or 1),
                                     q.get("steps") or 1, q.get("now") or "")
                   if running else None),
            page=READING_HELP, finished=None if running else q.get("finished"),
            ok=not q.get("error") and not q.get("stopped")))
    # A TRANSCRIPTION of the add page (lib/sttjobs.py), while it waits for its
    # recording, listens or has just finished: kind `narration`, like
    # estimating by the sound, so every page's pill and the stop button's
    # question know the computer is busy
    extra.extend(sttjobs.activity_entries(activity.entry, activity.KEEP, now))
    # THE PICTOGRAMS' DOWNLOAD (lib/getarasaac.py), one job: kept in that module and not in a table of this one
    extra.extend(getarasaac.activity_entries(activity.entry, activity.KEEP, now))
    # THE LATEX DRAWINGS OF MANY DOCUMENTS (lib/latexbatch.py), counted in drawings: kind `compile`, unit `items`
    extra.extend(latexbatch.activity_entries(activity.entry, activity.KEEP, now))
    # THE JOBS LENT BETWEEN PAIRED COMPUTERS (lib/syncjobs.py, a0.7.0 lane D): asked here, or done here for another
    extra.extend(syncjobs.activity_entries(activity.entry, activity.KEEP, now))
    return dict(activity.snapshot(extra), ok=True)


def work_here():
    """THE APP MODE'S OWN LONG WORK, for GET /__work (lib/workstate.py LOCAL, a0.7.3 P4): what is running in
    activity_now(), and the work only a device's notification needs to hear of -- a backup being loaded (Settings on
    the device), the analyzers being fetched, the packages being added, the likelihood runtime being installed.
    Running entries only, in lib/activity.py's shape.  Off the app mode: nothing (a computer has no shell to tell)."""
    if not appmode.on():
        return []
    out = list(activity_now()["running"])
    now = time.time()
    for tid, t in appsettings.running_tasks():
        out.append(activity.entry("import:%s" % tid, "restore", t.get("line") or "Loading a backup",
                                  t.get("at") or now, stage=t.get("line") or None))
    ga = sys.modules.get("getanalysis")
    if ga is not None:
        j = ga.job()
        if j.get("state") == "running":
            items = j.get("items") or []
            out.append(activity.entry("analyzers@%.3f" % (j.get("started") or 0), "install",
                                      "Getting the word analyzers", j.get("started") or now,
                                      done=len(j.get("done") or []), total=len(items) or None,
                                      stage=j.get("now") or None, unit="items"))
    with envpackages.LOCK:
        e = dict(envpackages.JOB)
    if e.get("running"):
        out.append(activity.entry("packages@%.3f" % (e.get("started") or 0), "install", "Adding packages",
                                  e.get("started") or now, stage=e.get("say") or None))
    with lmlikelihoodconfig.LOCK:
        lm = dict(lmlikelihoodconfig.INSTALL)
    if lm.get("state") == "installing":
        out.append(activity.entry("likelihood-runtime", "install", "Installing the scoring runtime", now))
    return out


def _work_source():
    import workstate
    workstate.LOCAL = work_here


_work_source()



# the one sentence a refused body is answered with, where "bad JSON body"
# would not say what to do (_json_body): still a JSONDecodeError, so every
# route table that already maps that to a 400 keeps doing so
class _BadBody(json.JSONDecodeError):
    def __init__(self, said):
        json.JSONDecodeError.__init__(self, said, "", 0)
        self.said = said


class Handler(SimpleHTTPRequestHandler):
    # the name and the version, "Parseh/<version>", as a bundle's "software"
    # says it (lib/bundle.py SOFTWARE), from the one VERSION file
    server_version = NAME + "/" + version.VERSION
    protocol_version = "HTTP/1.1"       # keep-alive: one TLS handshake per tab
    # an answer goes out as two writes (its head, then its body): with Nagle's algorithm on, the body waits for the
    # client's delayed acknowledgement of the head -- about 40 ms on EVERY answer over a kept-alive connection
    # (a0.7.3, tests/app_latency.mjs: 41 ms for any request, idle or not; 1-4 ms without)
    disable_nagle_algorithm = True
    timeout = 90                        # an idle keep-alive connection is reaped

    def __init__(self, *a, **kw):
        self._head = False
        self._raw = b""
        self._cc = False
        self._act = None                # this request's entry on the activity list
        self._status = 0
        self.query = {}
        super().__init__(*a, directory=ROOT, **kw)

    def translate_path(self, path):
        # a shelf kept elsewhere (books.BOOKS_DIR, ytpages.VIDEOS, the decks') is sent from there: served_from
        return served_from(super().translate_path(path))

    # ---- quiet logging: errors and writes only
    def log_request(self, code="-", size="-"):
        try:
            code = int(code)
        except (TypeError, ValueError):
            code = 0
        if code >= 400 or self.command not in ("GET", "HEAD"):
            self.log_message('"%s" %s', self.requestline, code)

    def log_error(self, fmt, *args):
        if fmt.startswith("Request timed out"):
            return                      # an idle keep-alive connection closing
        self.log_message(fmt, *args)

    def log_message(self, fmt, *args):
        # A log line is never worth a request: a detached job's dead
        # terminal raises EIO here, and the request must still be answered.
        try:
            sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))
            sys.stderr.flush()
        except Exception:
            pass

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except GONE:
            self.close_connection = True

    def send_error(self, *a, **kw):
        try:
            super().send_error(*a, **kw)
        except GONE:
            self.close_connection = True

    # ---- headers: nothing here is worth caching except the fonts and the
    # one library that is bigger than all of them
    def send_response(self, code, message=None):
        self._cc = False
        self._status = code             # the activity list's "ok" is this < 400
        self._code = code
        super().send_response(code, message)

    def send_header(self, key, value):
        if key.lower() == "content-type" and value.startswith("text/html") and appmode.on() and self._code == 200:
            # Read by the synchronous device kit, including readers built by earlier versions.
            theme, stamp = prefs.app_theme()
            super().send_header("Set-Cookie", "parseh_app_palette=%s:%s; Path=/; SameSite=Strict" % (theme, stamp))
        if key.lower() == "content-type" and value.startswith("text/html") and self._code == 200:
            # where a build runs, as the page opens with it (a0.8.8, lib/jobplace.py): drawn later, it pushed the text
            for c in self._where_cookies() + self._help_cookie():
                super().send_header("Set-Cookie", c)
        if key.lower() == "cache-control":
            self._cc = True
        super().send_header(key, value)

    def _help_cookie(self):
        try:            # with a book's reader, a file: whether its «dictionary» will be drawn (lib/parseh.js barRoom)
            path = re.match(r"/books/[^?#]+/reader/", self.path).group(0)
            b = booklib.Book(self._book_dir())
            said = "%d%s" % (bool(self._help_here(b.lang.code, b.gloss_lang.code, b.variety)), path)     # one cookie, of the book opened last
            out = [] if self._cookie("parseh_help") == said else ["parseh_help=%s; Path=/; SameSite=Strict" % said]
            # and of a book an agent is making, how far it is: the words of the button lib/making.js adds to its bar
            doc, _bad = making.read(b.dir)
            now = "" if doc is None or doc.get("state") == "finished" else urllib.parse.quote(making.stage_words(doc), safe="") + path
            if (self._cookie("parseh_making") or "") != now:
                out.append("parseh_making=%s; Path=/; SameSite=Strict%s" % (now, "" if now else "; Max-Age=0"))
            return out
        except Exception:                               # noqa: BLE001 -- not a reader, or served without it
            return []

    def _where_cookies(self):
        try:
            import jobplace
            return jobplace.cookies(self._cookie, self._where() != network.SELF)
        except Exception:                               # noqa: BLE001 -- a page is served without it
            return []

    def end_headers(self):
        # THE APP MODE (lib/appmode.py): every answer says so, for the pages'
        # head scripts (<html data-app>); with the mode off, a browser that
        # still carries the cookie from an app mode on another port of this
        # host (cookies ignore the port) has it taken away
        try:
            if appmode.on():
                self.send_header("Set-Cookie", appmode.cookie_header())
                # the paired computer's name, for the pages' words (lib/appframe.py)
                for c in appframe.cookie_headers():
                    self.send_header("Set-Cookie", c)
            elif self.headers is not None and self._cookie(appmode.APP_COOKIE):
                self.send_header("Set-Cookie", appmode.cookie_clear())
        except Exception:                               # noqa: BLE001 -- a request line that never parsed
            pass
        if not self._cc:
            # no path at all when the request line itself was refused (a
            # TLS hello sent to --http, say): the 400 still goes out
            p = (getattr(self, "path", None) or "").split("?", 1)[0]
            # MathJax is two megabytes and changes only when the checkout
            # does.  Everything else here is a page or a script somebody is
            # editing, and `no-store` is why a reload shows the edit -- but
            # answering two megabytes afresh on every page that carries a
            # formula, to a phone over a tunnel, is the one place that rule
            # costs more than it is worth.
            # A font or MathJax that IS there, that is: a 404 kept for a day
            # would outlive the file's arrival -- the guide's front page asks
            # for fonts its first compile has not made yet, and would go on
            # drawing without them long after the compile made them.
            if (p.endswith((".woff2", ".ttf", ".otf")) or p.startswith("/lib/mathjax/")) \
                    and getattr(self, "_code", 200) in (200, 206, 304):
                self.send_header("Cache-Control", "max-age=86400")
            else:
                self.send_header("Cache-Control", "no-store")
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    # ---- the answer helpers every route set expects
    def send_bytes(self, data, ctype, code=200, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self._head:
            return
        try:
            act = getattr(self, "_act", None)
            if not act or len(data) <= (1 << 20):
                self.wfile.write(data)
                return
            # a bundle packed in memory, on the activity list: written in
            # megabyte slices so the list can say how much has gone
            view = memoryview(data)
            for at in range(0, len(data), 1 << 20):
                self.wfile.write(view[at:at + (1 << 20)])
                activity.progress(act, done=min(at + (1 << 20), len(data)),
                                  total=len(data), stage="sending")
        except GONE:
            self.close_connection = True
            self._failed = True

    def _pour(self, f, count=None):
        """A file object onto the socket in megabyte pieces -- `count` bytes
        of it, or all of it -- saying how far it has got when the request is
        on the activity list."""
        act = getattr(self, "_act", None)
        sent = 0
        while count is None or sent < count:
            piece = f.read(1 << 20 if count is None else min(1 << 20, count - sent))
            if not piece:
                break
            self.wfile.write(piece)
            sent += len(piece)
            if act:
                activity.progress(act, done=sent, total=count, stage="sending")

    def send_json(self, obj, code=200):
        # {"ok": false} with a 200 is a refusal all the same (the narration
        # doors answer a failed run that way): the activity list must not
        # call it done -- nor a download the browser gave up on (GONE, below)
        if isinstance(obj, dict) and obj.get("ok") is False:
            self._failed = True
        if self._is_navigation() and (code >= 400 or
                                      (isinstance(obj, dict) and obj.get("ok") is False)):
            # A REFUSAL TO A NAVIGATION IS A PAGE, not JSON (§2.19).  Asked
            # here, once, rather than at each of the dozen routes a download
            # button can land on -- including the ones the player and the
            # studio own, which answer through this same method.
            said = obj.get("error") if isinstance(obj, dict) else ""
            return self.send_html(failed_page(said, self._came_from()),
                                  code if code >= 400 else 400)
        self.send_bytes(json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                        "application/json; charset=utf-8", code)

    def _is_navigation(self):
        """Is this request the browser going somewhere, rather than a script
        asking something?

        `Sec-Fetch-Dest: document` is the browser saying so outright, and
        every browser this toolbox runs in sends it on a secure origin.  For
        one that does not, a GET that asks for HTML and was not made by
        fetch() is taken as a navigation too; a script's fetch sends `*/*`
        or `application/json`, so this cannot turn an API answer into a
        page."""
        if self.command not in ("GET", "HEAD"):
            return False
        dest = (self.headers.get("Sec-Fetch-Dest") or "").strip().lower()
        if dest:
            return dest == "document"
        accept = (self.headers.get("Accept") or "").lower()
        return "text/html" in accept

    def _came_from(self):
        """Where a click came from, for the way back: this server's own
        pages only -- a Referer is whatever the other end wrote."""
        ref = self.headers.get("Referer") or ""
        try:
            parts = urllib.parse.urlsplit(ref)
        except ValueError:
            return "/"
        if parts.path.startswith("/") and not parts.path.startswith("//"):
            return parts.path + (("?" + parts.query) if parts.query else "")
        return "/"

    def send_html(self, text, code=200):
        if code == 200 and appmode.on():
            # a list with things of a paired computer's: sent out of sight until it is in order (lib/appholds.py waiting)
            import appholds
            wait = appholds.waiting(urllib.parse.urlsplit(self.path).path)
            if wait:
                text = text.replace("</head>", wait + "</head>", 1)
        self.send_bytes(text.encode("utf-8"), "text/html; charset=utf-8", code)

    send_page = send_html                # what the player's pages call it
    _json = send_json                    # what the book endpoints call it

    def send_file(self, path, download_name=None, inline_type=None):
        """A file the studio, the decks or the clip tray serve -- a picture,
        a font, a recording.  RANGE-AWARE whenever it is not a download: a
        recording in a document, a deck or the tray is played by an <audio>
        that seeks (`#t=`, a clip's window, a click on the scrubber), and a
        whole file answered to a Range request is not a seek.  Streamed in
        pieces, never read whole."""
        path = str(path)
        if not os.path.isfile(path):
            return self.send_json({"error": "not found"}, 404)
        ctype = inline_type or audiofile.mime_for(path) \
            or mimetypes.guess_type(path)[0] or "application/octet-stream"
        extra = {"Cache-Control": "no-cache"}
        ext = os.path.splitext(path)[1].lower()
        if ext in (".ttf", ".otf", ".woff2"):
            extra = {"Cache-Control": "max-age=86400"}
        if ext in (".svg", ".pdf"):
            # an uploaded SVG can carry scripts, and so can a PDF: both are
            # inert where the pages use them, but neutralise a direct visit
            if ext == ".svg":
                ctype = "image/svg+xml"
            extra["Content-Security-Policy"] = \
                "default-src 'none'; style-src 'unsafe-inline'"
        if download_name:
            extra["Content-Disposition"] = savename.disposition(download_name)
        size = os.path.getsize(path)
        code, first, count = 200, 0, size
        rng = None if download_name else self.headers.get("Range")
        if rng:
            try:
                got = byte_range(rng, size)
            except ValueError:
                got = False              # not a byte range: the whole file
            if got is None:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if got:
                code, first, count = 206, got[0], got[1] - got[0] + 1
                extra["Content-Range"] = "bytes %d-%d/%d" % (got[0], got[1], size)
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(count))
        for k, v in extra.items():
            self.send_header(k, v)
        self.end_headers()
        if self._head:
            return
        with open(path, "rb") as f:
            f.seek(first)
            try:
                self._pour(f, count)
            except GONE:
                self.close_connection = True
                self._failed = True

    def _body(self):
        return self._raw

    def _json_body(self):
        """The body as a dict.  THE ONE DEFINITION (TO-DO §2.6).

        There used to be two of these in this class, with opposite contracts:
        this one, which raises, and a later one that answered 400 itself and
        gave back None.  The later one won, so a route written for this one
        called `.get` on the None, its dispatcher wrote a second answer, and
        the keep-alive connection was left with an answer nobody had asked
        for -- which the NEXT request on it read as its own.

        So there is one, and it never answers: a body that is not a JSON
        object raises, and exactly one place turns that into a 400 -- this
        handler's dispatch, the studio's route table, or the decks' -- all
        three of which already do.  It is also the contract the studio's own
        handler keeps when it is run alone (markdown/app/server.py), so a
        route cannot behave differently under the two servers."""
        if not self._raw:
            return {}
        try:
            body = json.loads(self._raw.decode("utf-8"))
        except RecursionError:
            # nested past what the decoder can follow: unreadable, a 400 like
            # any other body that is not JSON -- not a 500 with a traceback
            raise _BadBody("the request nests too deep to be read")
        if not isinstance(body, dict):
            raise json.JSONDecodeError("expected a JSON object", "", 0)
        # A LONE SURROGATE (\ud800-\udfff) is legal in a JSON escape, which is
        # how a browser's JSON.stringify sends one a paste carried in, and is
        # no character at all: every file this server writes is UTF-8, and so
        # is every answer (send_json), so it would fail at the first write --
        # after whatever the route had already written -- as a 500.  Refused
        # here, once, for every route, before any of them has touched a file.
        if glossregion.broken(body):
            raise _BadBody("the request carries a broken character (an "
                           "unpaired surrogate) -- copy the text again")
        return body

    def _cookie(self, name):
        """One cookie of this request, or "".  A device that has been let in
        carries its token in one (lib/network.py)."""
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == name:
                return v.strip().strip('"')
        return ""

    def _set_device_cookie(self, token):
        """Remember this device in the browser that has just been let in.

        Ten years, because being let in is meant to be done once; HttpOnly,
        because no page of this toolbox has any business reading it; Secure
        wherever there is TLS, which is everywhere but `--http`."""
        bits = ["parseh_device=%s" % token, "Path=/", "Max-Age=%d" % (10 * 365 * 86400),
                "HttpOnly", "SameSite=Lax"]
        if self.server.ssl_ctx is not None:
            bits.append("Secure")
        return "; ".join(bits)

    def _whose_device(self):
        """The name this device gives itself, for the list on the Settings
        page -- "Android phone · Chrome", as lib/prefs.js names one."""
        return network.name_from_agent(self.headers.get("User-Agent"))

    # THE SECOND HALF OF THE DOOR (TO-DO §1.1, §3.3).  Server.verify_request
    # has already decided whether this ADDRESS may speak to Parseh at all.
    # What is left is the question that only a request can answer: a device
    # on the Wi-Fi has to have been let in once, and what says it has is a
    # cookie.  Until it has, it is served one page -- whatever it asks for --
    # and the one route that page posts to.
    PAIR_ROUTE = "/settings/api/pair"

    def _gate(self, method, path):
        """-> True when this request may go on; answers it itself when not."""
        ip = (self.client_address or ("",))[0]
        doc = network.settings()
        if not network.needs_code(ip, doc):
            return True                         # this computer, or a VPN
        if method == "POST" and path == self.PAIR_ROUTE:
            return True                         # the knock itself
        if network.let_in(self._cookie("parseh_device"), ip, doc):
            return True
        if method in BODY_METHODS:
            # the body has not been read, and never will be: the connection
            # must not be re-used, or the next request on it would be this
            # one's body
            self.close_connection = True
            self.send_json({"ok": False, "error": "this device has not been let in: "
                            "open Parseh in a browser and type the code shown on its "
                            "computer"}, 403)
            return False
        self.send_html(settingspage.locked_page(
            network.WHERE_SAID[network.LAN]), 403)
        return False

    def _app_refused(self, method):
        """The app mode's gate -> True when this request was answered here:
        no launch key (403), or a route the app mode has not got (404) --
        the stop buttons, since the app ends the server, and updating in
        place, since an app is updated by its store."""
        if not appmode.key_ok(self._cookie(appmode.KEY_COOKIE)):
            self.close_connection = True        # the body, if any, is never read
            self._text_line(403, "Forbidden: this Parseh answers only the app that started it.")
            return True
        path = urllib.parse.urlsplit(self.path).path
        if path == "/__shutdown" or path.endswith("/api/shutdown") or path in UPDATE_ROUTES \
                or path.startswith("/settings/update"):
            self.close_connection = method in BODY_METHODS
            self._text_line(404, "Not in the app: %s" % path[:80])
            return True
        return False

    def _text_line(self, code, line):
        body = (line + "\n").encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _this_computer(self, method, path):
        """THIS COMPUTER ON PLAIN HTTP, AND THE MOVE FROM HTTPS (lib/localhttp.py).
        -> True when the request was answered here.

        Over plain http from loopback the Host must name this computer: a
        page on another site whose name was pointed at 127.0.0.1 (DNS
        rebinding) is refused, as TLS used to refuse it.  Over TLS from this
        computer at `localhost`/`127.x`, a navigation is the old address:
        its first visit hands what the browser kept to http://localhost, and
        every later one is redirected there."""
        if not localhttp.is_loopback((self.client_address or ("",))[0]):
            return False
        host = self.headers.get("Host") or ""
        port = self.server.server_address[1]
        if not isinstance(self.connection, ssl.SSLSocket):
            if not localhttp.host_is_loopback(host):
                self.close_connection = True
                self.send_json({"ok": False, "error": "%s on this computer answers plain http "
                                "only at localhost or 127.0.0.1, not at %s"
                                % (NAME, localhttp.host_name(host)[:80] or "a missing name")}, 421)
                return True
            if method in ("GET", "HEAD") and path == localhttp.MOVE:
                self.send_bytes(localhttp.arrive_page(port).encode("utf-8"),
                                "text/html; charset=utf-8", 200, {"Cache-Control": "no-store"})
                return True
            if method == "GET" and path == localhttp.MOVE_TAKE:
                rec = localhttp.take((self.query.get("t") or [""])[0])
                self.send_bytes(json.dumps(rec or {}, ensure_ascii=False).encode("utf-8"),
                                "application/json; charset=utf-8", 200, {"Cache-Control": "no-store"})
                return True
            return False
        if not localhttp.host_is_loopback(host):
            return False
        if method == "POST" and path == localhttp.MOVE:
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if n < 0 or n > MAX_BODY:
                self.close_connection = True
                self.send_json({"ok": False, "error": "nothing to carry"}, 413)
                return True
            try:
                rec = localhttp.clean_record(json.loads(self.rfile.read(n) or b"{}"))
            except (ValueError, UnicodeDecodeError):
                rec = None
            if rec is None:
                self.send_json({"ok": False, "error": "nothing to carry"}, 400)
                return True
            token = localhttp.put(rec)
            self.send_bytes(json.dumps({"ok": True, "token": token}).encode("utf-8"),
                            "application/json; charset=utf-8", 200,
                            {"Cache-Control": "no-store",
                             "Set-Cookie": localhttp.moved_cookie(port)})
            return True
        if not self._is_navigation():
            return False                # an old tab's scripts, its worker: answered as before
        if self._cookie(localhttp.MOVED_COOKIE % port) == "1":
            self._redirect(localhttp.home(port).rstrip("/") + localhttp.safe_next(self.path))
            return True
        self.send_bytes(localhttp.handover_page(port, self.path).encode("utf-8"),
                        "text/html; charset=utf-8", 200, {"Cache-Control": "no-store"})
        return True

    def _redirect(self, where, code=302):
        self.send_response(code)
        self.send_header("Location", where)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _not_found(self, msg=""):
        self.send_html(not_found_page(msg), 404)

    def _answers(self, method, path):
        """/__answers/… (lib/answers.py; docs/chatbot-round-trip.md section 3): incoming (the shell's POST of a
        shared answer, its type and size judged in _dispatch_request), choose (which waiting page), the list a
        waiting page takes from, one answer's text, its claim, its removal."""
        q = lambda k: (self.query.get(k) or [""])[0]
        rest = path[len("/__answers"):].strip("/")
        try:
            if rest == "incoming":
                if method != "POST":
                    return self._method_not_allowed()
                rec = answers.receive(self._raw or b"", q("name"))
                return self.send_json({"ok": True, "token": rec["token"], "name": rec["name"], "chars": rec["chars"],
                                       "waiting": len(rec["waiting"]), "open": answers.open_url(rec)})
            if rest == "choose":
                if method not in ("GET", "HEAD"):
                    return self._method_not_allowed()
                code, page, where = answers.choose_page(q("token"), q("pick") or None)
                return self._redirect(where, 303) if where else self.send_html(page, code)
            if rest == "":
                if method != "GET":
                    return self._method_not_allowed()
                return self.send_json({"ok": True, "now": time.time(), "answers": answers.listing(q("for") or None)})
            token, _s, act = rest.partition("/")
            if act == "claim" and method == "POST":
                return self.send_json({"ok": answers.claim(token)})
            if act == "give" and method == "POST":
                r = answers.give(token, self._json_body().get("for"))
                return self.send_json({"ok": bool(r)}, 200 if r else 404)
            if act:
                return self._not_found()
            if method == "GET":
                r = answers.get(token)
                if not r:
                    return self.send_json({"ok": False, "error": "that answer is not here any more"}, 404)
                return self.send_json(dict(r, ok=True))
            if method == "DELETE":
                return self.send_json({"ok": True, "removed": answers.drop(token)})
            return self._method_not_allowed()
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        except OSError as e:
            return self.send_json({"ok": False, "error": str(e)}, 500)

    def _method_not_allowed(self):
        self.send_json({"ok": False, "error": "method not allowed"}, 405)

    # ---- dispatch
    def _app_frame(self):
        """The app mode's gate (lib/appframe.py) -> True when it answered."""
        path = urllib.parse.urlsplit(self.path).path
        if path in ("/sw.js", "/manifest.webmanifest"):
            # no service worker and no install in the app: a worker a WebView
            # still has finds its script gone, and the browser drops it
            self._not_found("not in the app")
            return True
        said = appframe.gate(path, self.headers.get("Sec-Fetch-Dest"))
        if not said:
            return False
        if said[0] == "redirect":
            self._redirect(said[1])
        else:
            self.send_html(appframe.absent_page(path), code=404)
        return True

    def do_GET(self):
        self._dispatch("GET")

    def do_HEAD(self):
        self._dispatch("HEAD")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_PATCH(self):
        self._dispatch("PATCH")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def _dispatch(self, method):
        """One request, and -- when it is long work (long_work) -- its entry
        on the activity list: put there BEFORE the body is read, so an
        upload is on the list while it arrives, and taken off in the
        `finally`, after the last byte of the answer has been written, so a
        download is on it while it is packed and while it is sent."""
        self._act, self._after, self._status, self._failed = None, None, 0, False
        # THE LAUNCH KEY (a0.7.1, lib/appmode.py, docs/network.md "The app
        # mode"): in the app mode every request -- a page, a file, the API,
        # the sync door -- carries the key the app was started with, as a
        # cookie; without it nothing is read and nothing is said but one line
        if appmode.on() and self._app_refused(method):
            return
        # SYNC (a0.7.0, lib/syncroutes.py): a partner's pinned connection is
        # answered there and nowhere else, and /sync/ on any other connection
        # is refused -- before the doors, the cookie and the cross-site check,
        # which are about browsers
        if syncroutes.answer(self, method):
            return
        if method not in crosssite.SAFE:
            # ONLY PARSEH'S OWN PAGES MAY WRITE (lib/crosssite.py, §3.1): a
            # page on another site, open in this computer's browser, could
            # otherwise stop the server, delete a book or replace Parseh
            # itself.  Asked here, once, for every verb that is not a read
            # and every route, before the body is read or the request put
            # on the activity list; the body is left unread, so the
            # connection is not used again.
            crossed = crosssite.refusal(self.headers)
            if crossed:
                self.close_connection = True
                return self.send_json({"ok": False, "error": crossed}, 403)
        if method != "HEAD":
            try:
                parsed = urllib.parse.urlsplit(self.path)
                query = urllib.parse.parse_qs(parsed.query)
                try:
                    length = int(self.headers.get("Content-Length") or 0) \
                        if method in BODY_METHODS else 0
                except ValueError:
                    length = 0
                work = long_work(method, parsed.path, query, length)
                if work:
                    kind, label, self._after = work
                    # a body is counted as it arrives when it is a file's
                    # worth; a few kilobytes of JSON are in before anybody
                    # could see a percentage of them
                    counted = length > (1 << 20)
                    self._act = activity.begin(
                        kind, label, page=activity.clean_page(self.headers.get("Referer")),
                        job=(query.get("job") or [""])[0],
                        total=length if counted else None,
                        stage="receiving" if counted else None)
            except Exception:
                # the list is a courtesy: a label that cannot be made must
                # never cost the request itself
                traceback.print_exc()
                self._act = None
        try:
            # THE APP MODE'S FRAME (a0.7.1, lib/appframe.py): a page opened by
            # address in the WebView is a mobile page or the guide; a browser
            # page is sent to its mobile version, or answered "not on this
            # device"; the keep layer's pages and the install door go to the
            # hub.  Mode off: never anything.
            asked = False
            if method in ("GET", "HEAD") and appmode.on() and self._app_frame():
                return
            asked = _launch_asked(self.path)        # a page's request: the launch's heavy work waits for quiet
            self._dispatch_request(method)
        finally:
            if asked:
                _launch_answered()
            if self._act:
                activity.end(self._act, ok=0 < self._status < 400 and not self._failed)
                self._act = None
            if method not in crosssite.SAFE and 0 < self._status < 400 and not self.path.startswith("/words/"):
                # something was written: a meaning, a book, a video.  The Words decks look at the shelf shortly (a0.8.11)
                import wordown
                wordown.shelf_changed()
            if 0 < self._status:
                FIRST_ANSWER.set()                 # the start's steps after the bind may begin (_after_bind)
            if method == "GET" and 0 < self._status < 300 and not self._failed:
                if self.path == "/" or self.headers.get("Sec-Fetch-Dest") == "document":
                    import synclog
                    synclog.page_served()
                self._backup_taken()

    def _backup_taken(self):
        """A backup SENT whole is the day of that shelf's last backup (§13.19, lib/backupdays.py)."""
        try:
            which = backup_shelf(urllib.parse.urlsplit(self.path).path)
            if which:
                backupdays.mark(which)
        except Exception:
            traceback.print_exc()

    def _received(self):
        """The body is in: the entry stops saying "receiving" and says what
        is being done with it (long_work's `after`), or nothing."""
        act = getattr(self, "_act", None)
        if act:
            activity.progress(act, stage=getattr(self, "_after", None) or "")

    def _dispatch_request(self, method):
        self._head = method == "HEAD"
        self._raw = b""
        self._spool = None            # a body too big to hold, spooled to disk
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        self.query = urllib.parse.parse_qs(parsed.query)
        if self._this_computer(method, path):
            return
        if not self._gate(method, path):
            return
        if method in BODY_METHODS:
            # The body is read ONCE, here, whatever route answers: a body
            # left on the socket would be parsed as the next request.
            te = (self.headers.get("Transfer-Encoding") or "").lower()
            if "chunked" in te:
                self.close_connection = True
                return self.send_json({"error": "chunked bodies are not supported"}, 411)
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                self.close_connection = True
                return self.send_json({"error": "bad Content-Length"}, 400)
            if method == 'POST' and path == '/settings/api/speech/import-package':
                # Model packages are gigabytes. Verify admission and the pinned
                # release identity before streaming directly to disk.
                refused = self._refused(path)
                if refused:
                    self.close_connection = True
                    return refused
                return self._speech_package_stream(n)
            if method == "POST" and path.endswith(("/__narration/audio", "/__narration/import")):
                # an audiobook is hundreds of megabytes: it goes straight to
                # a file, never through the buffer below or its cap
                self._raw = b""
                try:
                    return self._narration_stream(n, path.rsplit("/", 1)[1])
                except GONE:
                    self.close_connection = True
                    return
                except Exception as e:
                    traceback.print_exc()
                    self.close_connection = True   # the body may be half-read
                    try:
                        self.send_json({"ok": False, "error": "%s: %s"
                                        % (type(e).__name__, e)}, 500)
                    except Exception:
                        pass
                    return
            if method == "POST" and path == "/__answers/incoming" and appmode.on():
                # A CHATBOT'S ANSWER SHARED TO THE APP (lib/answers.py, a0.7.3; docs/chatbot-round-trip.md
                # section 3): its type and its size judged before a byte of it is read
                if not answers.type_ok(self.headers.get("Content-Type")):
                    self.close_connection = True
                    return self.send_json({"ok": False, "error": "a chatbot's answer is text: share its .json, "
                                           ".txt or .md file, or its message"}, 415)
                if n > answers.MAX_BYTES:
                    self.close_connection = True
                    return self.send_json({"ok": False, "error": "the answer is %.1f MB; at most %d MB is "
                                           "taken" % (n / 1048576.0, answers.MAX_BYTES >> 20)}, 413)
            if method == "POST" and path == "/__later/receive":
                # A REVIEW LATER EXCHANGE FILE (lib/later.py receive, a0.7.1): its type
                # and its size are judged before a byte of it is read
                ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                if ctype not in (later.MIME, "application/json"):
                    self.close_connection = True
                    return self.send_json({"ok": False, "error": "a Review later file is sent as %s "
                                           "(or application/json)" % later.MIME}, 415)
                if n > later.MAX_FILE:
                    self.close_connection = True
                    return self.send_json({"ok": False, "error": "the file is %.1f MB; a Review later "
                                           "file is at most 2 MB" % (n / 1048576.0)}, 413)
            if method == "POST" and path == ytpages.BASE + "/api/film":
                # a film or a sound SENT, as a narration is: straight to a file
                # beside where it will live, never held and never capped
                self._raw = b""
                return filmdoor.receive(self, n)
            if method == "POST" and path == "/__add/file" and appmode.on():
                # A FILE FROM THE DEVICE, COPIED IN (lib/appadd.py, a0.7.1 3B): streamed
                # to a waiting copy and looked at before anything is installed
                self._raw = b""
                try:
                    code, out = appadd.receive(self, n)
                except Exception as e:
                    self.close_connection = True
                    return self.send_json({"ok": False, "error": str(e)}, 400)
                if code == 200:
                    self._received()
                else:
                    self.close_connection = True
                return self.send_json(out, code)
            # A BUNDLE MAY BE THE WHOLE OF A FILM.  The two bundle doors used
            # to take the Anki wizard's 400 MB cap and read the body into a
            # bytearray, which meant the download button here handed somebody
            # a 438 MB zip that this same toolbox then refused with `request
            # body too large` -- a video that could leave and not come back.
            # They are streamed to a file instead, exactly as a narration
            # upload is, and take the budget lib/bundle.py already keeps for
            # the media inside them.
            big = path in UPLOAD_ROUTES + (ytpages.BASE + "/api/upload",) or bool(TEXT_FILE_ROUTES.match(path))
            if n < 0:
                self.close_connection = True
                return self.send_json({"error": "bad Content-Length"}, 400)
            if not big and n > MAX_BODY:
                self.close_connection = True
                return self.send_json({"error": "request body too large"}, 413)
            if big and n > MAX_BODY:
                # to disk, in pieces, never into memory
                fd, spool = scratch.mkstemp(prefix="parseh-upload-", suffix=".zip")
                got = 0
                try:
                    with os.fdopen(fd, "wb") as f:
                        while got < n:
                            chunk = self.rfile.read(min(1 << 20, n - got))
                            if not chunk:
                                break
                            f.write(chunk)
                            got += len(chunk)
                            activity.progress(self._act, done=got)
                except Exception:
                    os.unlink(spool)
                    raise
                if got != n:
                    os.unlink(spool)
                    self.close_connection = True
                    return self.send_json({"error": "request body cut short"}, 400)
                self._received()
                self._spool = spool
                self.rfile = io.BytesIO(b"")
                cap = SPOOL_READ_BACK.get(path)
                if cap is not None:
                    # a route that reads its body whole: it was spooled to
                    # lift the JSON cap, and is handed back as bytes within
                    # the ceiling the store it goes into keeps anyway
                    if got > cap:
                        os.unlink(spool)
                        self._spool = None
                        self.close_connection = True
                        return self.send_json(
                            {"ok": False, "error": "that zip is %d MB; this door takes "
                             "%d MB" % (got >> 20, cap >> 20)}, 413)
                    with open(spool, "rb") as f:
                        self._raw = f.read()
                    self.rfile = io.BytesIO(self._raw)
                try:
                    self._route(method, path)
                finally:
                    self._spool = None
                    try:
                        os.unlink(spool)
                    except OSError:
                        pass
                return
            buf = bytearray()
            while len(buf) < n:            # a big upload arrives in pieces
                chunk = self.rfile.read(min(1 << 20, n - len(buf)))
                if not chunk:
                    break
                buf += chunk
                activity.progress(self._act, done=len(buf))
            if len(buf) != n:
                self.close_connection = True
                return self.send_json({"error": "request body cut short"}, 400)
            self._received()
            self._raw = bytes(buf)
        orig = self.rfile
        # every handler that reads its body off rfile gets the same bytes
        self.rfile = io.BytesIO(self._raw)
        try:
            self._route("GET" if method == "HEAD" else method, path)
        except GONE:
            self.close_connection = True
            self._failed = True
        except json.JSONDecodeError as e:
            # a body that is not a JSON object, refused ONCE and here (§2.6):
            # _json_body raises rather than answering, so that the route it
            # was called from cannot answer a second time into the same
            # keep-alive connection.  The studio's and the decks' route
            # tables catch the same exception for the routes they own.
            self.send_json({"ok": False, "error": getattr(e, "said", None)
                            or "bad JSON body"}, 400)
        except Exception as e:
            # never let a request die without an answer: the page can print
            # a JSON error, but "NetworkError" names neither cause nor file
            traceback.print_exc()
            try:
                self.send_json({"ok": False, "applied": 0,
                                "error": "%s: %s" % (type(e).__name__, e)}, 500)
            except Exception:
                self.close_connection = True
        finally:
            self.rfile = orig

    def _route(self, method, path):
        if path == "/__hub/counts":
            if method != "GET":
                return self._method_not_allowed()
            counts = hub_counts()
            lastknown.remember("hub-counts", counts)    # the next launch's hub draws these at once (app mode)
            return self.send_json(counts)
        if path == "/__ready":
            if method != "GET":
                return self._method_not_allowed()
            return self.send_json({"ok": True})
        if path == "/":
            if method != "GET":
                return self._method_not_allowed()
            later_inbox()               # what was shared in meanwhile is counted on the door
            return self.send_html(hub_page())
        if path == "/index.html":
            return self._redirect("/")
        if path.startswith("/latex/"):
            # a drawing, by its key (lib/latexdraw.py): the studio's pages ask
            # for it under the studio's own prefix, Settings' samples here
            if method != "GET":
                return self._method_not_allowed()
            f = latexdraw.file_of(path[len("/latex/"):])
            if f is None:
                return self._not_found()
            with open(f, "rb") as fh:
                data = fh.read()
            if f.endswith((".tex", ".log")):
                # the document a compile was given and the log it wrote: text, read on the page; a failed key can be
                # compiled again (a limit changed), so its log is asked afresh
                return self.send_bytes(data, "text/plain; charset=utf-8", 200, {"Cache-Control": "no-cache"})
            return self.send_bytes(data, "image/svg+xml" if f.endswith(".svg") else "application/pdf",
                                   200, {"Cache-Control": "max-age=31536000, immutable"})
        if path == "/__shutdown":
            if method != "POST":
                return self._method_not_allowed()
            return self._shutdown()
        if path == "/__prefs":
            # THE READING PLACE AND THE SETTINGS THAT FOLLOW A PERSON
            # (lib/prefs.py, TO-DO §4.9): asked for by every page at load
            # (lib/prefs.js) and written back whenever one of them changes,
            # so a phone goes on where the computer stopped.  What is SHOWN
            # -- the passes, the text size, the margins -- is not here: it
            # stays with the device showing it.
            if method == "GET":
                return self.send_json({"ok": True, **prefs.all_of(seed_app_theme=appmode.on())})
            if method != "POST":
                return self._method_not_allowed()
            body = self._json_body()
            by = str(body.get("by") or "")
            out = {"ok": True}
            try:
                if isinstance(body.get("settings"), dict):
                    out["settings"] = prefs.set_settings(body["settings"], by)
                if isinstance(body.get("place"), dict):
                    pl = body["place"]
                    out["place"] = prefs.set_place(pl.get("path"), pl.get("i"),
                                                   pl.get("label") or "", pl.get("pct"),
                                                   by, pl.get("at"))
                if body.get("forget"):
                    out["forgotten"] = prefs.forget_place(str(body["forget"]))
            except (ValueError, OSError) as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
            return self.send_json(out)
        if path == "/__answers" or path.startswith("/__answers/"):
            # A CHATBOT'S ANSWER SHARED TO THE APP (lib/answers.py, a0.7.3; docs/chatbot-round-trip.md
            # section 3): the app mode's only, behind the launch key like the drafts beside it
            if not appmode.on():
                return self._not_found()
            return self._answers(method, path)
        if path == "/__drafts" or path.startswith("/__drafts/"):
            # DRAFTS KEPT ON THE SERVER AS THEY ARE TYPED (lib/drafts.py, the
            # device kit's Devkit.draft): the app mode's only -- a device is
            # left for a chatbot app and may be stopped meanwhile.  Every
            # request here already carried the launch key (_app_refused).
            # With the mode off there is no such door.
            if not appmode.on():
                return self._not_found()
            key = urllib.parse.unquote(path[len("/__drafts/"):]) if path.startswith("/__drafts/") else ""
            try:
                if not key:
                    if method != "GET":
                        return self._method_not_allowed()
                    return self.send_json({"ok": True, "now": time.time(), "drafts": drafts.keys()})
                if method == "GET":
                    return self.send_json({"ok": True, "now": time.time(), "draft": drafts.get(key)})
                if method == "PUT":
                    body = self._json_body()
                    if "value" not in body:
                        return self.send_json({"ok": False, "error": "what draft? {\"value\": ...}"}, 400)
                    return self.send_json({"ok": True, "at": drafts.put(key, body["value"])})
                if method == "DELETE":
                    return self.send_json({"ok": True, "removed": drafts.drop(key)})
            except ValueError as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
            except OSError as e:
                return self.send_json({"ok": False, "error": str(e)}, 500)
            return self._method_not_allowed()
        if path.startswith(("/m/holds/api/", "/m/holds/stream/")):
            # WHAT A DEVICE HOLDS (a0.7.1, lane 4A; lib/appholds.py): the app mode's only
            if not appmode.on():
                return self._not_found()
            return self._app_holds(method, path)
        if path == "/m/settings" or path.startswith("/m/settings/"):
            # SETTINGS IN THE APP (a0.7.1, lane 3A; lib/appsettings.py): the
            # app mode's only -- with it off there is no such page
            if not appmode.on():
                return self._not_found()
            return self._app_settings(method, path)
        if path in ("/m/__kit", "/m/__kit/"):
            # THE DEVICE KIT'S PAGE OF SAMPLES (a0.7.1): internal, linked from no
            # page, served in the app mode only and only where the file is --
            # under tests/, which no release carries; the launcher opens it
            sample = os.path.join(HERE, "tests", "devkit_samples.html")
            if not appmode.on() or not os.path.isfile(sample):
                return self._not_found()
            if method != "GET":
                return self._method_not_allowed()
            if path != "/m/__kit/":
                return self._redirect("/m/__kit/")
            with open(sample, encoding="utf-8") as fh:
                return self.send_html(fh.read())
        if path == "/__damaged/seen":
            # the hub's "I have read this" under a store that was set aside
            # (TO-DO §2.29): the names go into damaged-seen.json beside them;
            # the files themselves stay where they are
            if method != "POST":
                return self._method_not_allowed()
            names = self._json_body().get("names")
            if not isinstance(names, list):
                return self.send_json({"ok": False, "error": "which files?"}, 400)
            try:
                marked = storeguard.seen(damaged_folders(), [str(x) for x in names[:100]])
            except OSError as e:
                return self.send_json({"ok": False, "error": str(e)}, 500)
            return self.send_json({"ok": True, "marked": marked})
        if path == "/__later":
            # THE CHUNKS A PERSON FLAGGED TO REVIEW LATER (lib/later.py, a0.5.0).
            # The same file as the reading place, its own door, so that they do
            # not ride on every page load: a reader or a player asks for its
            # own book's (?ref=), the hub's page for the counts, the list page
            # for everything -- and a device that syncs asks for the removals
            # too (?tomb=1), which is how it knows what not to bring back.
            # Written the way the settings are: any device that has been let
            # in may flag a chunk, which changes nothing but this list.
            if method == "GET":
                q = self.query
                tomb = (q.get("tomb") or [""])[0] in ("1", "true")
                try:
                    if q.get("ref"):
                        ref = later.check_ref(q["ref"][0])
                        return self.send_json({"ok": True, "ref": ref, "now": time.time(),
                                               "items": later.all_of(ref, tomb)})
                    if (q.get("counts") or [""])[0] in ("1", "true"):
                        return self.send_json({"ok": True, "now": time.time(), **later.counts()})
                    if (q.get("all") or [""])[0] in ("1", "true"):
                        return self.send_json({"ok": True, "now": time.time(),
                                               "items": later.all_of(None, tomb)})
                except ValueError as e:
                    return self.send_json({"ok": False, "error": str(e)}, 400)
                return self.send_json({"ok": False, "error": "say which flags: ?ref=<a book's reader path "
                                       "or a video's id>, ?counts=1 or ?all=1 (and &tomb=1 for the removals too)"},
                                      400)
            if method != "POST":
                return self._method_not_allowed()
            body = self._json_body()
            try:
                out = later.apply_ops(body.get("ops"), str(body.get("by") or ""))
            except ValueError as e:
                # in words, and nothing was applied: the page learns that
                # these changes can never be taken, and stops sending them
                return self.send_json({"ok": False, "error": str(e)}, 400)
            except OSError as e:
                # NOT a 400: the disk is the computer's trouble, and a page
                # that took it for a bad body would throw away what it holds
                return self.send_json({"ok": False, "error": "the flags could not be kept: %s" % e}, 500)
            return self.send_json({"ok": True, **out})
        if path == "/__later/receive":
            # FROM ANOTHER APP (docs/later-exchange.md): one exchange file, its bytes
            # the body, checked whole and applied all or nothing; its type and size
            # were judged before it was read (_dispatch_request).  Whoever may write
            # /__later may send one, behind the same gate and the same cross-site check
            if method != "POST":
                return self._method_not_allowed()
            by = (self.query.get("by") or [""])[0] or appmode.name() or "this computer"
            try:
                return self.send_json(later.receive(self._raw, by))
            except ValueError as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
            except OSError as e:
                return self.send_json({"ok": False, "error": "the flags could not be kept: %s" % e}, 500)
        if path in ("/__later/inbox", "/__later/inbox/dismiss"):
            # THE APP'S INBOX (docs/app.md, PARSEH_APP_INBOX): POST is the app's poke
            # after it wrote a file there, and answers what became of each; GET is
            # the refused files Review later says; dismiss deletes one
            box = appmode.inbox()
            if not box:
                return self._not_found()
            if path.endswith("/dismiss"):
                if method != "POST":
                    return self._method_not_allowed()
                try:
                    gone = later.inbox_dismiss(box, self._json_body().get("name"))
                except ValueError as e:
                    return self.send_json({"ok": False, "error": str(e)}, 400)
                return self.send_json({"ok": True, "dismissed": gone})
            if method == "GET":
                return self.send_json({"ok": True, "refused": later.inbox_refused(box)})
            if method != "POST":
                return self._method_not_allowed()
            return self.send_json({"ok": True, "files": later_inbox(receipts=True)})
        if path in ("/later", "/later/", "/later/index.html"):
            # /later/: every flagged chunk, across every book and video, each
            # opening at its chunk (lib/laterpage.py).  Both layouts in one page,
            # drawn by lib/later.js from the door above and the device's own copy
            if method != "GET":
                return self._method_not_allowed()
            if path != "/later/":
                return self._redirect("/later/")
            later_inbox()
            return self.send_html(laterpage.page())
        if path == "/settings/api/glossing":
            # GLOSSING BY PARSEH (a0.8.7, part C; lib/glossladder.py): the ladder of each pair the page asks for,
            # (before /settings/, which would answer it 404) ?pairs=fa-en,ar.egy-en -- on a device, what its computers have for each, and nothing to install
            if method != "GET":
                return self._method_not_allowed()
            return self._glossing_ladders()
        if path == "/settings" or path.startswith("/settings/"):
            return self._settings(method, path)
        if path == "/__work" and appmode.on():
            if method != "GET":
                return self._method_not_allowed()
            import workstate
            return self.send_json(workstate.snapshot((self.query.get("after") or [None])[0]))
        if path == "/__work/pending" and appmode.on():
            # whether work left open waits to resume (lib/tasks.py, a0.7.5 P0): read at once, never a long poll,
            # so the device's shell can ask right after /__ready whether to keep Parseh running
            if method != "GET":
                return self._method_not_allowed()
            return self.send_json(tasks.pending())
        if path == "/__network" and appmode.on():
            # THE DEVICE'S NETWORK (a0.7.5 P4.5, lib/metered.py): the shell says at start and at every change whether
            # it is metered; behind the launch key like its other calls.  Kept in memory only
            if method != "POST":
                return self._method_not_allowed()
            try:
                body = self._json_body()
            except ValueError:
                body = None
            if not isinstance(body, dict) or not isinstance(body.get("metered"), bool):
                return self.send_json({"ok": False, "error": 'the body is {"metered": true|false}'}, 400)
            import metered
            metered.report(body["metered"])
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path.startswith("/__jobs/"):
            # A JOB LENT TO A PAIRED COMPUTER (lib/syncjobs.py, a0.7.0 lane D), followed by
            # the page that asked (lib/jobs.js): "waiting for a computer", "on <partner>", "done";
            # and the jobs a device sends, both sides of them (lib/jobsdoors.py, a0.7.1 4B)
            import jobsdoors
            return jobsdoors.handle(self, method, path)
        if path == "/__activity":
            # what the server is busy with, polled by lib/activity.js on
            # every page: cheap, never on the list itself, never cached
            # (end_headers sends no-store for everything but the fonts)
            if method != "GET":
                return self._method_not_allowed()
            return self.send_json(activity_now())
        if path == "/__version":
            # WHICH PARSEH THIS IS, for a page that writes the first line of a
            # prompt itself (lib/llm.js: Ask LLM's).  Read from VERSION here so
            # that no script carries the number.
            if method != "GET":
                return self._method_not_allowed()
            return self.send_json({"version": version.VERSION})
        if path == "/__glossjob/installed":
            # WHAT "PARSEH ITSELF" WILL USE for a language, in words (lib/glossjob.py installed), for a page
            # that offers it before the book or the video exists: ?lang=fa&gloss=en&variety=
            if method != "GET":
                return self._method_not_allowed()
            return self._glossjob_installed()
        if path == "/__prompt/options":
            # THE CHOICES A PERSON MAKES FOR ONE PROMPT, which lib/llmrow.js draws beside
            # the copy button: the scheme of its transliteration, the short vowels.  Read
            # only, and decided here (lib/promptkit.py OPTIONS) so that no page holds a
            # table of which language has what
            if method != "GET":
                return self._method_not_allowed()
            return self._prompt_options()
        if path == "/guide":
            return self._redirect("/guide/")
        if path.startswith("/guide/"):
            return self._guide(method, path[len("/guide/"):])
        if path == "/guide.pdf":
            # the PDF manual's old address, kept in somebody's bookmarks: the
            # manual is the guide now, and there is no PDF of it
            return self._redirect("/guide/")
        if path == linkext.URL:
            # the Parseh link extension, signed by Mozilla, for Firefox to install (a0.8.3, lib/linkext.py):
            # only a signed file is ever answered, and none is a 404
            if method != "GET":
                return self._method_not_allowed()
            f = linkext.signed_file()
            if not f:
                return self._not_found("this Parseh carries no signed Parseh link extension")
            with open(f["path"], "rb") as fh:
                return self.send_bytes(fh.read(), linkext.CTYPE, 200, {"Cache-Control": "no-cache"})
        # the licences (lib/notices.py): the page, and the GPL's own text from
        # the file at the top of the checkout -- nothing else of the checkout
        # is served by this, whatever follows /licences/
        if path in ("/licences", "/licences/", "/licences/index.html",
                    "/licenses", "/licenses/"):
            if method != "GET":
                return self._method_not_allowed()
            if path != "/licences/":
                return self._redirect("/licences/")
            return self.send_html(notices.page())
        if path == "/licences/LICENSE":
            if method != "GET":
                return self._method_not_allowed()
            return self.send_bytes(notices.licence_text(), "text/plain; charset=utf-8")
        if path in ("/lookup", "/lookup/", "/lookup/index.html"):
            # THE READING HELP'S OLD ADDRESS, ANSWERED FOREVER (TO-DO §11.10,
            # the owner, 2026-09-24).  The page moved into Settings, but the
            # old address is baked into every reader built before the move
            # and into every copy a phone keeps, and nobody can tell when the
            # last of them has been rebuilt.  A 302 and not a 301: a 301 is
            # remembered by the browser for good, which would make a later
            # change of mind stick on every phone.  The Location carries no
            # fragment, so the browser keeps the one it was given
            # (/lookup/#character-components lands on the same section).
            # The API below stays where it is: a redirect turns a POST into
            # a GET and drops its body.
            if method not in ("GET", "HEAD"):
                return self._method_not_allowed()
            where = READING_HELP
            if self.query:
                where += "?" + urllib.parse.urlencode(self.query, doseq=True)
            return self._redirect(where)
        if path.startswith("/lookup/api/"):
            if method != "POST":
                return self._method_not_allowed()
            return self._lookup_api(path.split("/api/", 1)[1])
        # THE TRANSLATORS' SEAM (a0.8.0, lib/translators.py, lib/mt.js): who translates a direction here, the
        # page-side adapter of one that runs in the page, and a line translated by one that runs on this server
        if path.startswith("/mt/api/"):
            return self._mt_api(method, path[len("/mt/api/"):])
        if path.startswith("/anki/"):
            return self._anki(method, path)
        if path == "/clips" or path.startswith("/clips/"):
            return self._clips(method, path)
        if path == STUDIO_BASE:
            return self._redirect(STUDIO_BASE + "/")
        if path.startswith(STUDIO_BASE + "/"):
            return self._studio(method, path[len(STUDIO_BASE):])
        # the exercise decks: studio exercises, under their own address and
        # with their own route table (markdown/app/deckroutes.py), which maps
        # its own errors -- the same one the studio run alone mounts
        decks_base = DECKS_BASE
        if path == decks_base:
            return self._redirect(decks_base + "/")
        if path.startswith(decks_base + "/"):
            if method == "GET" and path == decks_base + "/" and self._decks_page_before_the_studio():
                return None
            studio_started()                    # the studio's start-up first (its fonts, its library)
            return studio.deckroutes.dispatch(self, method, path[len(decks_base):])
        # THE WORDS DOOR (a0.8.0, lib/wordspage.py): open to every device let in, as the decks are; a
        # pack is built on the reading help's terms, since it is made from the sentences that page gets
        # THE DICTIONARY DOOR (a0.8.7, lib/dictdoor.py, docs/dictionary.md): the dictionaries in the language itself,
        # open to every device let in, as the Words door is
        if path == "/dictionary" or path.startswith("/dictionary/"):
            return dictdoor.route(self, method, path, glossed=_glossed_in, root=ROOT)
        # THE TEXTS SHELF (a0.8.7, part B; lib/textspage.py, docs/texts.md): open to every device let in, as the
        # Words door is; a device's gloss goes to a computer of yours as the a0.7.0 gloss job
        if path == "/texts" or path.startswith("/texts/"):
            import textspage
            return textspage.route(self, method, path, lend=self._lend)
        if path.startswith("/names/"):        # A BOOK'S OR A VIDEO'S LIST OF NAMES (a0.8.7, lib/namespage.py)
            import namespage
            return namespage.route(self, method, path, book_dir, video_dir)
        if path == "/words" or path.startswith("/words/"):
            if wordskeep.handles(path):         # THE DOOR'S FILES (a0.8.11): its backup, and its export for others
                return wordskeep.route(self, method, path)
            if wordsentences.handles(path):     # YOUR OWN SENTENCES (a0.8.5, lib/wordsentences.py)
                return wordsentences.route(self, method, path)
            return wordspage.route(self, method, path, studio_base=STUDIO_BASE, glossed=_glossed_in,
                                   may_get=lambda: settingspage.may_post("/lookup/api/getcorpus", self._where()),
                                   started=studio_started)
        if path == ytpages.BASE:
            return self._redirect(ytpages.BASE + "/")
        if path.startswith(ytpages.BASE + "/"):
            return self._youtube(method, path[len(ytpages.BASE):])
        if path.startswith(("/v/", "/c/")):      # the player's old addresses
            return self._redirect(ytpages.BASE + path)
        if path == "/books":
            return self._redirect("/books/")
        # the mobile interface's book shelf (docs/mobile.md): written from the
        # shelf on every request, where the library page is a file on disk
        if path.startswith("/__add/") or path.rstrip("/") + "/" in appadd.PAGES:
            # ADDING ON THE DEVICE (lib/appadd.py, a0.7.1 3B): the app mode's only
            return self._add_door(method, path)
        if path in ("/m/books", "/m/books/", "/m/books/index.html"):
            if method != "GET":
                return self._method_not_allowed()
            if path != "/m/books/":
                return self._redirect("/m/books/")
            return self.send_html(mobile.books_page())
        # the mobile interface's videos, and one channel's (TO-DO §4.2): the
        # browser's index and channel pages are written per request too, but
        # they carry what adds, deletes and bundles a video -- so the phone
        # has pages of its own, and lib/parseh.js routes /youtube/ there
        if path in ("/m/videos", "/m/videos/", "/m/videos/index.html"):
            if method != "GET":
                return self._method_not_allowed()
            if path != "/m/videos/":
                return self._redirect("/m/videos/")
            return self.send_html(mobile.videos_page())
        m = re.fullmatch(r"/m/videos/([^/]+)/?", path)
        if m:
            if method != "GET":
                return self._method_not_allowed()
            if not path.endswith("/"):
                return self._redirect(path + "/")
            page = mobile.channel_page(m.group(1))
            if page is None:
                return self._not_found("no such channel")
            return self.send_html(page)
        # what is kept on this phone (TO-DO §19.2): the list is the phone's
        # own, so this is a frame the phone fills in from its registry
        if path in ("/m/kept", "/m/kept/", "/m/kept/index.html"):
            if method != "GET":
                return self._method_not_allowed()
            if path != "/m/kept/":
                return self._redirect("/m/kept/")
            return self.send_html(mobile.kept_page())
        # THE WAY IN, KEPT (TO-DO §0, the owner's reports of 2026-09-23).  The
        # app stalled on its own splash because its start address was in no
        # cache at all: lib/sw.js now keeps the hub, the two shelves and the
        # two libraries, and this is the one list that says what they are made
        # of -- so a page added to the mobile interface is named here and
        # nowhere else (lib/offline.py shell()).
        if path == "/__shell":
            if method != "GET":
                return self._method_not_allowed()
            return self.send_json(offline.shell(STUDIO_BASE, DECKS_BASE))
        # THE MOBILE INTERFACE AS AN APP (docs/mobile.md): its description,
        # its service worker -- at the top of the site, so that its scope is
        # all of it -- the page it keeps for when this server cannot be
        # reached, and the page that installs it, with the certificate a
        # phone is told to trust
        if path == "/manifest.webmanifest":
            if method != "GET":
                return self._method_not_allowed()
            # WHO IS ASKING DECIDES WHERE THE ICONS ARE (mobile.mints): Chrome
            # on Android sends this description away to be built into a real
            # Android app, and the server that builds it fetches the icons
            # from the internet, where this computer cannot be reached -- so
            # that one browser is told the public copies.  Everybody else
            # fetches the icons itself and is told this server, because an
            # address it cannot reach is an icon it cannot draw.  `Vary` so
            # that nothing hands one browser's answer to another.
            agent = self.headers.get("User-Agent", "")
            return self.send_bytes(
                json.dumps(mobile.manifest(agent), ensure_ascii=False).encode("utf-8"),
                "application/manifest+json; charset=utf-8",
                extra={"Cache-Control": "no-cache", "Vary": "User-Agent"})
        if path == "/sw.js":
            if method != "GET":
                return self._method_not_allowed()
            # WITH THIS RELEASE WRITTEN INTO IT (mobile.worker): new bytes for
            # every release, so every phone takes a new worker, and hears
            # that Parseh was updated, the next time it reaches the computer
            return self.send_bytes(mobile.worker(), "text/javascript; charset=utf-8",
                                   extra={"Cache-Control": "no-cache"})
        # AN IPHONE'S OWN PLACE FOR THE ICON.  Safari takes the tag a page
        # carries (lib/mobile.py app_head), and where a page carries none it
        # asks the top of the site for these two names.  Both are the one
        # file in lib/icons/; "precomposed" is the older name, and tells an
        # iPhone old enough to care not to lay its own shine over it.
        if path in ("/apple-touch-icon.png", "/apple-touch-icon-precomposed.png"):
            if method != "GET":
                return self._method_not_allowed()
            with open(os.path.join(LIB, "icons", "apple-touch-icon.png"), "rb") as f:
                return self.send_bytes(f.read(), "image/png",
                                       extra={"Cache-Control": "max-age=86400"})
        if path in ("/m/offline", "/m/offline/"):
            if method != "GET":
                return self._method_not_allowed()
            if path != "/m/offline/":
                return self._redirect("/m/offline/")
            return self.send_html(mobile.offline_page())
        if path in ("/m/install", "/m/install/", "/m/install/index.html"):
            if method != "GET":
                return self._method_not_allowed()
            if path != "/m/install/":
                return self._redirect("/m/install/")
            tls = "http" if self.server.ssl_ctx is None else \
                "authority" if authority_der() else "own"
            return self.send_html(mobile.install_page(tls))
        if path == "/m/install/parseh-ca.crt":
            if method != "GET":
                return self._method_not_allowed()
            der = authority_der() if self.server.ssl_ctx is not None else None
            if der is None:
                return self.send_json({"error": "this server has no authority of its own to hand over"}, 404)
            # the authority's certificate and nothing else -- never a key.
            # Its own type, which is what makes an iPhone offer to install it
            # and an Android phone save it for Settings to install
            return self.send_bytes(der, "application/x-x509-ca-cert", extra={
                "Content-Disposition": 'inline; filename="Parseh-CA.crt"',
                "Cache-Control": "no-cache"})
        if path in ("/books/add", "/books/add/"):
            if method != "GET":
                return self._method_not_allowed()
            return self.send_html(newbook.page())
        if path == "/lib/langs.css":
            # generated from the registry on every request (it is tiny, and
            # no-store like every page), never a file on disk
            if method != "GET":
                return self._method_not_allowed()
            return self.send_bytes(languages.css().encode("utf-8"),
                                   "text/css; charset=utf-8")
        if path == "/books/__relist":
            # THE LIBRARY PAGE WRITTEN AGAIN, from its own button (TO-DO
            # §5.5): what `python3 lib/make_index.py` did from a terminal
            if method != "POST":
                return self._method_not_allowed()
            lib = self._write_library()
            return self.send_json(dict(lib, ok=lib["ok"]), 200 if lib["ok"] else 500)
        if path in ("/books/__upload", "/books/__empty", "/books/__restore"):
            if method != "POST":
                return self._method_not_allowed()
            if path.endswith("restore"):
                return self._shelf_restore("book")
            return (self._bundle_upload("book") if path.endswith("upload")
                    else self._book_empty())
        # A BOOK MADE BY AN AGENT, IN PLACE (lib/making.py, a0.4.2): the folder
        # (the original is the body), what the instructions would say, and
        # everything about one book being made below -- any device let in
        if path in ("/books/__make", "/books/__making/instructions"):
            if method != "POST":
                return self._method_not_allowed()
            return (self._making_make() if path.endswith("__make")
                    else self._making_instructions())
        if path == "/books/__backup":
            if method != "GET":
                return self._method_not_allowed()
            return self._shelf_backup("book")
        # EACH BOOK'S GLOSSING AS IT STANDS NOW (6.19): the library page is a file written when a book is added,
        # and a chunk glossed in the reader since then rebuilt the reader and not that page -- so the page asks
        # here and puts the counts on its cards.  Two numbers a book, from the reader's head (make_index.stats)
        # A SHELF'S STAMP (a0.8.5): an open page of the videos or the decks -- the mobile shelves and the computer's
        # pages alike -- asks it when it is shown again and draws itself again when it moved (sync took a thing away
        # or brought one while the tab was hidden).  ?kind= one of SHELF_KINDS; the books' is the Books page's;
        # names is of one book or video (&book= or &video=), words of one pair (&code=&gloss=).
        if path == "/api/shelf-stamp":
            if method not in ("GET", "HEAD"):
                return self._method_not_allowed()
            kind = (self.query.get("kind") or [""])[0]
            if kind not in SHELF_KINDS:
                return self.send_json({"ok": False, "error": "kind is one of " + ", ".join(SHELF_KINDS)}, 400)
            stamp = shelf_stamp_of(kind, lambda name: (self.query.get(name) or [""])[0])
            return self.send_json({"ok": True, "kind": kind, "stamp": stamp} if stamp else {"ok": False, "error": "no such thing"},
                                  200 if stamp else 404)
        if path == "/books/__glossing":
            if method not in ("GET", "HEAD"):
                return self._method_not_allowed()
            if "made" in self.query:                # the cards "being prepared" on an open shelf: those that no longer are
                asked, cards = set(self.query["made"]), {}
                for b in booklib.all_books():
                    if b.rel_from_books() in asked:
                        if readerpass.owed(b.dir):
                            readerpass.soon()
                        else:
                            cards[b.rel_from_books()] = mobile.book_card(b, prefs.places())
                return self.send_json({"ok": True, "cards": cards})
            got, readers = {}, {}
            for b in booklib.all_books():
                st = make_index.stats(b)
                if st.get("built"):
                    readers[b.rel_from_books()] = {"chapters": len(st.get("chapters", [])),
                                                   "subs": st.get("subs", 0), "timed": st.get("timed", 0)}
                elif os.path.isfile(b.reader_html):
                    readers[b.rel_from_books()] = {"unbuilt": mobile.book_card(b, built=False)}
                if isinstance(st.get("glossable"), int):
                    got[b.rel_from_books()] = [st.get("glossed", 0), st["glossable"]]
            # a0.8.5: what the shelf is now, which an open page compares with the stamp it was written with
            return self.send_json({"ok": True, "books": got, "readers": readers,
                                   "shelf": make_index.shelf_stamp(booklib.BOOKS_DIR)})
        # one segment or two: a book from before languages lies directly
        # under books/, is still read and still served (lib/books.py), and its
        # seams must not offer a + with no route behind it
        m = re.match(r"^(/books/[^/]+(?:/[^/]+)?)/__delete/?$", path)
        if m:
            if method != "POST":
                return self._method_not_allowed()
            book = book_dir(m.group(1))
            if not book:
                rel = urllib.parse.unquote(m.group(1))[len("/books/"):]
                if all(re.match(r"^[^./][^/]*$", seg) for seg in rel.split("/")):
                    return self._book_gone(rel)
                return self.send_json({"ok": False, "error": "no book here"}, 404)
            return self._book_delete(book)
        # more text onto the end of a book that is already here.  Addressed
        # the way __delete is -- by the book's own path, resolved and then
        # checked for a book.json -- so a slug never travels in a body and
        # can never name a directory outside books/.
        m = re.match(r"^(/books/[^/]+(?:/[^/]+)?)/__append/?$", path)
        if m:
            if method != "POST":
                return self._method_not_allowed()
            book = book_dir(m.group(1))
            if not book:
                return self.send_json({"ok": False, "error": "no book here"}, 404)
            if making.is_making(book):
                # what an agent makes is not written to by hand (blank chunks put into a book whose
                # truth is annot/ would be erased by the next assembly): the text becomes a part
                return self._making_part(book, appended=True)
            return self._book_append(book)
        # a book built from a page: the PDF and the reader (./build.sh), or
        # the reader alone, as a job the page polls (lib/bookbuild.py).
        # Addressed by the book's own path like __delete -- from the library
        # page, and from inside the book's reader/, which asks relative to
        # itself -- and resolved by book_dir, so nothing off the shelf builds
        m = re.match(r"^(/books/.+?)(?:/reader)?/__build(/status)?/?$", path)
        if m:
            book = book_dir(m.group(1))
            if not book:
                return self.send_json({"ok": False, "error": "no book here"}, 404)
            if m.group(2):
                if method != "GET":
                    return self._method_not_allowed()
                return self.send_json(dict(lent_build_status(book, bookbuild.status(book)), ok=True))
            if method != "POST":
                return self._method_not_allowed()
            return self._book_build(book)
        # A BOOK'S VOCABULARY LINES, read from its sources and cut into entries,
        # each chunk with its address (lib/vocab.py, TO-DO 11.14).  Read-only;
        # the search across every book (5.29) is meant to stand on it
        m = re.match(r"^(/books/.+?)(?:/reader)?/__vocab/?$", path)
        if m:
            if method != "GET":
                return self._method_not_allowed()
            book = book_dir(m.group(1))
            if not book:
                return self.send_json({"ok": False, "error": "no book here"}, 404)
            import vocab
            try:
                return self.send_json(vocab.book_vocabulary(book))
            except (OSError, ValueError) as e:
                return self.send_json({"ok": False, "error": str(e)}, 500)
        # the panel of a book being made, from its card, its reader (which asks
        # relative to itself) and the add page: what it is on, an ask, a part of
        # the text, the folder opened, Finish -- addressed by the book's own path
        # like __build.  Every device let in may do all of it; only opening the
        # folder is the computer's, as a fact and not a permission (_making)
        m = re.match(r"^(/books/.+?)(?:/reader)?/__making(/[a-z/]+?)?/?$", path)
        if m:
            what = (m.group(2) or "").strip("/")
            book = book_dir(m.group(1))
            if not book:
                return self.send_json({"ok": False, "error": "no book here"}, 404)
            return self._making(book, method, what)
        m = re.match(r"^(/books/[^/]+(?:/[^/]+)?)/notes(/.*)?$", path)
        if m:
            # book_dir, as notes_library looks it up for a "+ Deck" copy
            book = book_dir(m.group(1))
            if not book:
                return self._not_found("no book here")
            return self._notes(method, book, m.group(1) + "/notes",
                               m.group(2) or "/")
        if path.startswith(("/books/", "/audiobook/", "/lib/", "/mt/")):
            if method == "GET" and path.rstrip("/").endswith("/__download"):
                return self._book_download()
            if method == "POST" and ("/__save/" in path or "/__narration/" in path
                                     or "/__edit/" in path or "/__divide/" in path
                                     or "/__region/" in path
                                     or "/__reading/" in path
                                     or "/__struct/" in path or "/__clip/" in path
                                     or "/__lookup" in path or "/__words/" in path
                                     or "/__glossjob/" in path or path.endswith("/__choose")
                                     or "/__review/" in path
                                     or path.endswith("/__glossdoubt")
                                     or path.endswith("/__variety")):
                return self._books_post(path)
            if method == "GET" and path.rstrip("/").endswith("/__offline"):
                return self._offline_manifest(path)
            if method == "GET" and path.endswith("/__narration/status"):
                return self._narration_status()
            if method == "GET" and path.endswith("/__narration/export"):
                return self._narration_export()
            if method != "GET":
                return self._method_not_allowed()
            return self._static(path)
        self._not_found()

    # ---- the HTML guide
    def _guide(self, method, rel):
        """/guide/<rel>: the guide's front page, its assets and its compiled
        pages as plain files (lib/guidebuild.py says which), and the two
        routes the front page's "Compile the guide" button uses -- a POST that
        starts the compile and the status it polls."""
        if rel == "__status":
            if method not in ("GET", "HEAD"):
                return self._method_not_allowed()
            return self.send_json(guidebuild.status())
        if rel == "__compile":
            if method != "POST":
                return self._method_not_allowed()
            job, started = guidebuild.start()
            # a second press while it runs is answered with the compile
            # already running, which the page simply goes on following --
            # and its name on the activity list (activity_now), so the page
            # shows its own entry once and not twice
            return self.send_json(dict(job, ok=True, started=started,
                                       activity=guide_entry(job.get("started"))))
        if method not in ("GET", "HEAD"):
            return self._method_not_allowed()
        path = guidebuild.file_for(urllib.parse.unquote(rel))
        if path is None:
            # a page of a guide never compiled: its front page says why, and
            # compiles it (a script or a picture is simply not there yet)
            if rel.startswith("site/") and rel.endswith((".html", "/")) and not guidebuild.built()[0]:
                return self._redirect("/guide/")
            return self._not_found()
        return self.send_file(path)

    # ---- plain files, with Range
    def _static(self, path):
        if not static_ok(path):
            return self._not_found()
        # A FILM IS VIDEO, WHATEVER THE EXTENSION MEANS ELSEWHERE.  `.webm`
        # is registered as audio/webm here because that is what a book's
        # narration is; the same container holding a video's film was then
        # announced as audio to a <video> element, which played it only
        # because the browser sniffed past the label.
        # ONE REQUEST'S OVERRIDE, and not the connection's.  extensions_map is
        # a class attribute and a handler instance serves every request on a
        # keep-alive connection, so an override left on the instance would
        # follow the connection: a reader that had just fetched a film would
        # then be handed a book's narration as video.
        base = os.path.basename(urllib.parse.unquote(path))
        self.__dict__.pop("extensions_map", None)
        if bundle.is_media_name(base):
            ext = os.path.splitext(base)[1].lower()
            self.extensions_map = dict(type(self).extensions_map)
            self.extensions_map[ext] = bundle.SOUND_TYPES.get(ext) or "video/" + {
                ".m4v": "mp4", ".mkv": "x-matroska", ".ogv": "ogg",
                ".avi": "x-msvideo"}.get(ext, ext.lstrip("."))
        if path in ("/books/", "/books/index.html"):
            # the Books page lists what is on the shelf now, however it came or went (a0.8.5)
            books_page_fresh("asked")
        fs = self.translate_path(path)
        if os.path.isdir(fs):
            if not path.endswith("/"):
                return self._redirect(path + "/")
            if not os.path.isfile(os.path.join(fs, "index.html")):
                if os.path.isfile(os.path.join(fs, "reader", "index.html")):
                    return self._redirect(path + "reader/")
                m = re.match(r"^/books/([^/]+)/$", path)
                if m and languages.by_folder(m.group(1)):
                    # a language folder (books/persian/) has no page of its
                    # own: the library page lists every language
                    return self._redirect("/books/")
                if path == "/books/":
                    # NOT WRITTEN YET -- a fresh copy of the toolbox, before
                    # any book was built -- and it is only the list of what is
                    # on the shelf, so it is written now, from here, rather
                    # than sending anybody to a terminal to make it
                    lib = self._write_library()
                    if lib["ok"] and os.path.isfile(os.path.join(fs, "index.html")):
                        return self._redirect(path)
                    return self._not_found("the book library page could not be written: "
                                           + (lib["error"] or "make_index.py wrote nothing"))
                return self._not_found()
        elif not os.path.isfile(fs):
            return self._not_found()
        f = self.send_head()
        if f:
            try:
                if not self._head:
                    self.copyfile(f, self.wfile)
            except GONE:
                self.close_connection = True
            finally:
                f.close()

    def guess_type(self, path):
        # A licence without an extension (lib/mathjax/LICENSE, which the
        # licences page links to) is text to read, not a file to download.
        if os.path.basename(path) in ("LICENSE", "COPYING"):
            return "text/plain; charset=utf-8"
        return super().guess_type(path)

    def list_directory(self, path):
        # there is no listing of anything: a directory without its page is
        # simply not there
        self.send_html(not_found_page(), 404)
        return None

    def send_head(self):
        rng = self.headers.get("Range")
        if not rng:
            return super().send_head()
        path = self.translate_path(self.path)
        if os.path.isdir(path):
            return super().send_head()
        try:
            f = open(path, "rb")
        except OSError:
            self.send_error(404)
            return None
        size = os.fstat(f.fileno()).st_size
        try:
            got = byte_range(rng, size)
        except ValueError:
            f.close()                    # not a byte range: the whole file
            return super().send_head()
        if got is None:
            f.close()
            self.send_response(416)
            self.send_header("Content-Range", "bytes */%d" % size)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        start, end = got
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        f.seek(start)
        return _Limited(f, end - start + 1)

    def _book_delete(self, book):
        """Take one book off the shelf.

        Moved to books/.trash/, not removed: a reading edition is weeks of
        glossing and may have a recording beside it that exists nowhere else,
        so the one gesture that ends it puts it somewhere still reachable.
        The answer says where, in as many words, because a person who has
        just pressed a red button wants to be told.

        The library page is rewritten afterwards, the way the reader is after
        an edit: it is a file on disk, and a page still listing a book that
        is gone is a link to a 404.
        """
        try:
            gone = booklib.trash_book(book)
        except OSError as e:
            return self.send_json({"ok": False, "error":
                                   "the book could not be moved to the trash "
                                   "(%s); nothing was changed" % e}, 500)
        r = books_page_write("a book deleted")
        out = {"ok": True, "dir": os.path.relpath(book, ROOT),
               "trash": os.path.relpath(gone, ROOT),
               "index": r["ok"],
               "note": "it is in %s -- move it back and rebuild if this "
                       "was a mistake" % os.path.relpath(gone, ROOT)}
        if not r["ok"]:
            # the book is off the shelf either way -- it was moved before
            # this ran -- but the page about to reload is the stale one,
            # still listing it, and a link on it now leads nowhere.  Say so
            # rather than let the reader think the button did nothing.
            out["warn"] = ("the book was moved, but the library page could "
                           "not be rewritten (%s); the next build of any book "
                           "rewrites it" % (r["error"] or "make_index.py failed"))
        self.send_json(out)

    def _book_gone(self, rel):
        """__delete FOR A BOOK THAT IS NO LONGER HERE (a0.8.5): sync took it away, or another tab deleted it,
        while a card still showed it.  Never a bare "no book here": the page is written again, and the answer
        says the book was already gone, in words the shelf puts in its toast as it takes the card away."""
        out = {"ok": True, "gone": True, "dir": "books/" + rel, "said": "It was already gone from this computer."}
        try:
            # kept on a paired device only: "Delete on every device" deletes it there, through sync
            got = devicespage.delete_gone("book:" + rel)
            out.update(said=got.get("said") or out["said"], state=got.get("state"),
                       everywhere=bool(got.get("deleted_everywhere")))
        except Exception as e:                          # noqa: BLE001 -- the words are a nicety; the answer is not
            print("!! a book that is gone (%s): %s" % (rel, e), flush=True)
        r = books_page_fresh("a card for a book that is gone")
        out["index"] = r["ok"]
        if not r["ok"]:
            out["warn"] = "The list of books could not be written again: %s" % (r["error"] or "it failed")
        self.send_json(out)

    def _book_build(self, book):
        """Start building one book: {"what": "pdf"}, the PDF and the reader
        (the default), {"what": "html"}, the reader alone, or {"what": "draft"},
        the PDF of the chapters main.tex has so far (a book being made by an
        agent, looked at while it grows).  The answer comes at once, with the
        job; the page polls __build/status for the build's log and its end.  A
        book already building answers 409 with that build, so a second press
        never starts a second lualatex over the same .aux."""
        try:
            body = self._json_body()
        except ValueError:
            return self.send_json({"ok": False, "error": "the body is not JSON"}, 400)
        what = (body.get("what") if isinstance(body, dict) else None) or "pdf"
        if what not in bookbuild.WAYS:
            return self.send_json({"ok": False, "error": "no such build: %r (%s)"
                                   % (what, ", ".join(bookbuild.WAYS))}, 400)
        # --- lane D: built where the person chose (a0.8.8, lib/jobplace.py)
        if what in ("pdf", "html") and syncjobs.switches()["send"]:
            try:
                b = booklib.Book(book)
                title = b.title_latin or b.title or os.path.basename(book)
            except Exception:
                title = os.path.basename(book)
            if not self._runs_here("book-build", {"what": what}, "Build %s" % named(title),
                                   syncjobs.book_unit(book), body):
                return None
        # --- end lane D
        try:
            job, started = (bookbuild.start(book, what, chapters=making.chapter_inputs(book))
                            if what == "draft" else bookbuild.start(book, what))
        except ValueError as e:
            # only the draft can be refused: no chapter yet, or no shell to make it
            return self.send_json({"ok": False, "error": str(e)}, 409)
        # the name of this build on the activity list (activity_now), so the
        # page that asked can show its own entry once and not twice -- the
        # build already running, when that is the answer
        act = build_entry(book, job.get("started"))
        if not started:
            return self.send_json(dict(job, ok=False, activity=act,
                                       error="it is already being built"), 409)
        self.send_json(dict(job, ok=True, activity=act))

    # ---- a book made by an agent, in place (lib/making.py)
    def _variety_changed(self, book, b, body, got):
        """A book's `variety` just written (or only asked for): the answer of its dictionary panel's row, and --
        when it changed -- the library page written again, so the book's card says its dialect, and the
        instructions of a book an agent is making written again, so the agent is told the new one (the answer's
        `said` says what the person is to tell it)."""
        out = variety_answer(b.lang.code, got)
        if "variety" not in body or (b.variety or "") == (got or ""):
            return out
        try:
            self._write_library()
        except Exception as e:                  # noqa: BLE001 -- the card waits for the next build; the change stands
            sys.stderr.write("variety: the library page was not written again (%s)\n" % e)
        if making.state(book) == "making":
            try:
                making.rewrite_instructions(book)
                out["said"] = making.INSTRUCTIONS_AGAIN_SAID
            except ValueError as e:
                out["said"] = "The instructions were not written again: %s" % e
        return out

    def _making_locked(self):
        """The answer to a door that writes the .tex of a book being made."""
        self.send_json({"ok": False, "making": True, "error": making.LOCK_SAID}, 409)

    def _making_make(self):
        """The book's folder, from the add page's third way.  The original is the
        request's body -- streamed to a file when it is big, like every file that
        comes in -- and the book's facts are one JSON in the query.  Any device
        let in (the owner, 2026-09-29): the folder only holds files, and the agent
        that runs tools in it is started by the person, on the computer."""
        try:
            fields = json.loads((self.query.get("book") or ["{}"])[0])
            if not isinstance(fields, dict):
                raise ValueError("not an object")
        except ValueError:
            return self.send_json({"ok": False, "error": "the book's facts did not arrive as JSON"}, 400)
        options = {"reference": str(fields.pop("reference", "") or ""),
                   "examples": bool(fields.pop("examples", False)),
                   "marks": fields.pop("marks", None),
                   "prompt": str(fields.pop("prompt", "") or ""),
                   "more_coming": bool(fields.pop("more_coming", True))}
        name = (self.query.get("name") or [""])[0]
        original = {"name": name, "path": self._spool} if self._spool else {"name": name, "data": self._raw}
        try:
            r = making.make(fields, original, options)
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        except OSError as e:
            return self.send_json({"ok": False, "error": "the folder could not be written (%s); "
                                   "nothing was changed" % e}, 500)
        # on the library page and in its reader from the first minute; and whether this device is the
        # computer, which is the only one that is offered to open the folder
        r["reader"] = self._rebuild_reader(r["path"])
        r["library"] = self._write_library()
        self.send_json(dict(r, ok=True, here=self._where() == network.SELF, open_said=making.OPEN_SAID))

    def _making_instructions(self):
        """What the folder's AGENTS.md would say for the form as it stands, for the
        page to show and copy.  It names this computer's paths, which the agent
        on this computer is told."""
        body = self._json_body()
        fields = body.get("book") if isinstance(body.get("book"), dict) else {}
        options = {"reference": str(body.get("reference") or ""), "examples": bool(body.get("examples")),
                   "marks": body.get("marks"), "prompt": str(body.get("prompt") or "")}
        try:
            facts = making.form_facts(fields, options)
            text = making.instructions_text(facts, options)
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        self.send_json({"ok": True, "text": text, "chars": len(text),
                        "skill": making.skill_request_for(facts, options, len(text))})

    def _making(self, book, method, what):
        """One book being made: what its panel shows (GET), an ask written to
        ASKS.md, a part of the text, the folder opened, Finish and how it is going.
        Every device let in does all of it but one thing: OPEN THE FOLDER is
        the computer's own act -- it opens a file manager on the screen of the
        computer Parseh runs on -- so it is a fact about the request (`here`),
        not a permission, and from another device the panel shows the path to copy."""
        here = self._where() == network.SELF
        if what == "":
            if method != "GET":
                return self._method_not_allowed()
            out = making.describe(book)
            out["here"], out["open_said"] = here, making.OPEN_SAID
            out["name"] = booklib.Book(book).title_latin or booklib.Book(book).title
            out["path"] = book
            out["build"] = bookbuild.status(book)
            out["finish"] = making.finish_status(book)      # how a Finish is going: the panel polls this one door
            return self.send_json(out)
        if what not in ("ask", "open", "finish", "part", "more", "reopen", "instructions"):
            return self._not_found("no such door")
        if method != "POST":
            return self._method_not_allowed()
        if what == "part":
            return self._making_part(book)             # a file may be the body: it is not JSON
        if what == "instructions":
            # WHAT THE AGENT READS, written again from the book's own facts and the way the folder was made:
            # only AGENTS.md, CLAUDE.md and the skill folders (lib/making.py), open to every device let in
            # as making the folder is
            try:
                return self.send_json(dict(making.rewrite_instructions(book), ok=True))
            except ValueError as e:
                return self.send_json({"ok": False, "error": str(e)}, 409)
            except OSError as e:
                return self.send_json({"ok": False, "error": "the instructions could not be written (%s); "
                                       "nothing else was changed" % e}, 500)
        body = self._json_body()
        if what == "ask":
            chunk = body.get("chunk") if isinstance(body.get("chunk"), dict) else None
            try:
                return self.send_json(making.ask(book, body.get("line"), chunk))
            except ValueError as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
        if what == "more":
            if not isinstance(body.get("more_coming"), bool):
                return self.send_json({"ok": False, "error": "say whether more text is coming: more_coming is true or false"}, 400)
            try:
                return self.send_json({"ok": True, "more_coming": making.set_more_coming(book, bool(body.get("more_coming")))})
            except ValueError as e:
                return self.send_json({"ok": False, "error": str(e)}, 409)
        if what == "reopen":
            try:
                return self.send_json(dict(making.reopen(book), ok=True))
            except ValueError as e:
                return self.send_json({"ok": False, "error": str(e)}, 409)
        if what == "open":
            if appmode.on():            # no file manager to start inside an app (docs/app.md "What a device runs")
                return self.send_json({"ok": False, "error": "a folder cannot be opened in the app", "path": book}, 404)
            if not here:
                return self.send_json({"ok": False, "error": making.OPEN_SAID, "path": book}, 403)
            err = making.open_folder(book)
            return self.send_json({"ok": not err, "error": err or "", "path": book}, 200 if not err else 500)
        # Finish waits for what making.finish_blockers says (the owner has not decided what it should
        # wait for): the first press answers with the sentences, a second one (`confirm`) goes through
        allowed, blockers = making.finish_gate(book, bool(body.get("confirm")))
        if not allowed:
            return self.send_json({"ok": False, "blockers": blockers, "confirm": making.FINISH_CONFIRMABLE,
                                   "error": "Finish is not started: " + "; ".join(blockers)}, 409)
        try:
            job, started = making.finish_start(book)
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 409)
        self.send_json(dict(job, ok=True, started=started))

    def _sent_text(self):
        """Text that comes in as a file or pasted -> (what lib/making.py takes as a source, the options).
        A FILE is the body of the request, named in ?name= and with its options in the query
        (a PDF's page range among them): streamed to disk when it is big, like the first original, and
        never a path typed on the server.  PASTED text is the JSON body {"text": ..., ...}."""
        q = lambda k: (self.query.get(k) or [""])[0]
        keys = ("pages", "chapter", "join", "label", "how")
        if self._spool or q("name"):
            return ({"name": q("name"), "path": self._spool} if self._spool
                    else {"name": q("name"), "data": self._raw}), {k: q(k) for k in keys}
        body = self._json_body()
        return {"text": body.get("text")}, {k: body.get(k) or "" for k in keys}

    def _making_part(self, book, appended=False):
        """More text for the agent of a book being made, a part at a time (lib/making.py add_part).
        `appended` is the add page's own door, __append, answered for a book being made: its `chapter`
        defaults to a new one, as it always did there."""
        source, options = self._sent_text()
        if appended:
            options["chapter"] = options.get("chapter") or "new"
        try:
            entry = making.add_part(book, source, options)
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400 if making.is_making(book) else 409)
        except OSError as e:
            return self.send_json({"ok": False, "error": "the part could not be written (%s); nothing "
                                   "was changed" % e}, 500)
        self.send_json({"ok": True, "part": entry, "making": True,
                        "more_coming": making.describe(book)["more_coming"]})

    def _video_trash(self, method, sub):
        if not appmode.on():
            return self.send_json({"ok": False, "error": "not found"}, 404)
        if sub == "/api/trash":
            if method != "GET":
                return self.send_json({"ok": False, "error": "GET only"}, 405)
            return self.send_json({"ok": True, "days": ytpages.TRASH_DAYS, "videos": ytpages.list_trash()})
        if method != "POST":
            return self.send_json({"ok": False, "error": "POST only"}, 405)
        name = urllib.parse.unquote(sub[len("/api/trash/"):-len("/restore")])
        if not re.match(r"^[A-Za-z0-9_.-]+-\d{8}-\d{6}(?:-\d+)?$", name):
            return self.send_json({"ok": False, "error": "not a video of the bin"}, 404)
        try:
            got = ytpages.restore_trash(name)
        except ytpages.TrashError as e:
            return self.send_json({"ok": False, "error": str(e)}, 409)
        except OSError as e:
            return self.send_json({"ok": False, "error": "it could not be put back (%s)" % e}, 500)
        return self.send_json({"ok": True, "video": got})

    def _video_delete(self):
        """Take one video off the shelf, into videos/.trash/ -- the very
        directory a replaced video already goes to (ytpages.trash_video), so
        there is one place to look and one rule about what is in it."""
        body = self._json_body()
        d = self._video_dir(body.get("video") or "")
        if not d:
            vid = body.get("video")
            if isinstance(vid, str) and re.match(r"^[A-Za-z0-9_-]{1,64}$", vid):
                # A VIDEO THAT IS NO LONGER HERE (a0.8.5): sync took it away while a page still showed it, or it is
                # kept on a paired device only -- "Delete on every device" deletes it there.  Said, never a 404
                out = {"ok": True, "gone": True, "said": "It was already gone from this computer."}
                try:
                    uid = devicespage.video_unit_known(vid)
                    if uid:
                        got = devicespage.delete_gone(uid)
                        out.update(said=got.get("said") or out["said"], state=got.get("state"),
                                   everywhere=bool(got.get("deleted_everywhere")))
                except Exception as e:                  # noqa: BLE001
                    print("!! a video that is gone (%s): %s" % (vid, e), flush=True)
                return self.send_json(out)
            return self.send_json({"ok": False, "error": "no such video"}, 404)
        try:
            gone = ytpages.trash_video(d)
        except OSError as e:
            return self.send_json({"ok": False, "error":
                                   "the video could not be moved to the trash "
                                   "(%s); nothing was changed" % e}, 500)
        self.send_json({"ok": True, "dir": os.path.relpath(d, ROOT),
                        "trash": os.path.relpath(gone, ROOT),
                        "note": "it is in %s -- move it back if this was a "
                                "mistake" % os.path.relpath(gone, ROOT)})

    # ---- the dictionary behind a chunk nobody has glossed
    def _lookup(self, code, body=None, gloss="en", variety=None):
        """What a dictionary has to say about the words of one chunk.

        Read-only, in every sense: it opens the language's dict/<code>.db
        read-only, it writes nothing anywhere, and what it answers is marked
        in both readers as a dictionary and not as a gloss.  NOTHING IN THE
        READING PANEL TURNS AN ENTRY INTO A GLOSS -- there has been no `use`
        button there for a while.  That happens only in the chunk editor,
        whose sources column (the book's #chside, the player's .eside) has a
        button per hit that puts an entry into the edit box and nothing more:
        a \\dw, or for a verb the \\vb below.  Nothing is written until the
        chunk is saved, down the ordinary edit route with the ordinary
        checkers on it, like any other edit.

        A VERB HIT CARRIES ITS \\vb (`hit["vb"]`), built by lib/verbs from the
        dictionary's own conjugation table wherever the language has a
        recipe: TeX for a book's vocabulary line, plain text for a video's, a
        short line for the panel.  Both routes come through here -- the
        book's `__lookup` and the player's /youtube/api/lookup -- so both
        readers get it from this one call.  It is an extra on the answer and
        never a condition of it: a failure is told on stderr once per
        language and the words go back without it.  `gloss` goes with it
        because Wiktionary's senses are English, and a book glossed in
        another language is given a \\vb with no meaning in it rather than an
        English one.

        Two shapes of question, because a page has to know whether to draw
        the button before it has anything to look up:

            {"about": 1}          what is installed for this language
            {"text": "..."}       and what does it say about this chunk
            {"text", "words"}     ... divided where the chunk's word line
                                  divides it, one row per word, `i` its
                                  place among the line's words
            {"text", "senses": "all"}
                                  ... with every sense of each hit, the
                                  ones past the first three as `more`

        THREE THINGS, INDEPENDENTLY.  The dictionary and the parallel corpus
        are separate downloads and either can be here without the other, so
        each is reported and each is asked separately.  This used to consult
        the corpus only where a dictionary was installed and to gate the whole
        panel on the dictionary alone -- which meant a language with a corpus
        and no dictionary had a corpus it could not reach.  (The third, the
        translation model, is not the server's to report: it is files under
        mt/ that the reader fetches itself.)

        `available: false` is a perfectly good answer and not an error: a
        language with none of them is read exactly as it is read today.
        """
        if body is None:
            body = self._json_body()
        return self.send_json(self._lookup_answer(code, body, gloss, variety))

    def _lookup_answer(self, code, body, gloss="en", variety=None):
        """_lookup's answer as a dict: the readers' door, which the Words study page asks too once an exercise
        is answered (lib/wordsafter.py), for a word its practice pack has no entry for.  BY ONE LOOKUP, THE OTHER
        OR BOTH (lib/lookupboth.py): `"lookup": "other"` in the body, or the choice "both", adds `also`."""
        import lookupboth
        # HOW EACH WORD IS READ HERE (lib/readhere.py), asked by a panel already drawn: nothing is looked up for it
        if isinstance(body.get("read_here"), list):
            import readhere
            try:
                V = languages.LANGS[code].with_variety(variety) if variety and code in languages.LANGS else None
                return {"ok": True, "read": readhere.rows(
                    V.key if V else code, str(body.get("text") or "")[:LOOKUP_TEXT],
                    str(body.get("sentence") or "")[:1000], body["read_here"][:200],
                    register="spoken" if body.get("register") == "spoken" else None)}
            except Exception:                   # a reading is a help, never a fault
                traceback.print_exc()
                return {"ok": True, "read": []}
        # for_page: a hit's note as a page draws it (an extractor's "error-" tag out); the engine's hits stay raw
        return lookup.for_page(
            lookupboth.answer(code, body.get("lookup"), lambda: self._lookup_one(code, body, gloss, variety),
                              lambda a: {"words": a["words"]} if "words" in a else None, within=lookupboth.panel))

    def _help_here(self, code, gloss, variety):
        """Whether a reader draws «dictionary»: something to look up, or a translator this page can run (lib/mt.js has)."""
        d = translators.describe(code, gloss) or {}
        return any(x and not x.get("needs") for x in [d] + (d.get("fallbacks") or [])) or self._lookup_one(code, {}, gloss, variety)["help"]

    def _video_help(self, vid):
        """Whether «dictionary» has anything behind it in this video's player, as its /api/lookup will say."""
        d = self._video_dir(vid)
        try:
            with io.open(os.path.join(d, "video.json"), encoding="utf-8") as f:
                meta = json.load(f)
            return self._help_here(meta.get("language") or "", meta.get("gloss") or "en", meta.get("variety") or None)
        except (TypeError, OSError, ValueError, KeyError):
            return False

    def _lookup_one(self, code, body, gloss="en", variety=None):
        def _has_written(c):
            try:
                import lookupwritten
                return lookupwritten.available(c, gloss)
            except Exception:           # noqa: BLE001  no written entries: the answer as before
                return False
        have = lookup.available(code)
        # A TEXT IN A VARIETY (Arabic's dialects) reads the variety's own translated sentences first, then the
        # standard language's; `corpus_variety` says what the variety has, for the panel's plain line
        said = corpus_variety(code, variety, gloss)
        has_corpus = corpus.available(code, gloss) or bool(said and said["have"])
        out = {"ok": True, "lang": code, "gloss": gloss,
               "available": have,
               "corpus_available": has_corpus,
               # is there anything at all behind the switch, so the reader
               # can draw a button nobody presses in vain
               "help": bool(have or has_corpus or _has_written(code)),
               # THE WRITTEN DATABASE (lib/lookupwritten.py): shipped, so here with no download at all
               "written_available": _has_written(code),
               # WHETHER ITS SENSES ARE DEFINITIONS: a dictionary explaining
               # its words in their own language -- English's -- whose senses
               # both readers keep behind a switch of their own
               "definitions": bool(have and lookup.defines(code)),
               "source": lookup.about(code) or {},
               "corpus": (corpus.about(code, gloss) or (said or {}).get("about") or {}) if has_corpus else {}}
        if said:
            out["corpus_variety"] = {k: v for k, v in said.items() if k != "about"}
        if isinstance(body.get("sounds"), list):
            # A0.8.5 (more Persian sounds): a Vocabulary list's words with no sound in their line, asked at once (lib/vocab.js);
            # the dictionary's sound for each, else a list of sounds' (lookup.sounds_of)
            out["sounds"] = lookup.sounds_of(code, body["sounds"], variety=variety) if have else {}
            return out
        if isinstance(body.get("written"), list):
            # THE WRITTEN DATABASE FOR A VOCABULARY LIST (a0.8.7, lane written-use; lib/lookupwritten.py): the list's
            # words at once, {word: [entry]}, with the one credit; shipped data, so asked whatever is installed
            try:
                import lookupwritten
                out["written"] = lookupwritten.words(code, gloss, body["written"])
                said = body.get("written_said")
                if isinstance(said, dict) and said and out["written"]:
                    # A ROW SAYS ONLY WHAT IS NEW (the coordinator's order of 12-26): a written meaning the row's
                    # own meaning already names (wordsense.line_names, as the Words builder weighs them) is left out
                    # of the row, an entry with nothing left is not given; the panel asks without this and keeps
                    # every entry whole
                    import wordsense
                    gx = wordsense.GlossIndex(gloss)
                    names = lambda t: (lambda g: set(g[0]) | set(g[1]))(wordsense.line_names(t, gx, None, True))
                    for w in list(out["written"]):
                        if not isinstance(said.get(w), str) or not said[w].strip():
                            continue
                        known, keep = names(said[w]), []
                        for e in out["written"][w]:
                            new = [x.strip() for x in (e.get("meaning") or "").split(";")
                                   if x.strip() and not (names(x.strip()) & known)]
                            if new:
                                keep.append(dict(e, meaning="; ".join(new)))
                        if keep:
                            out["written"][w] = keep
                        else:
                            del out["written"][w]
                if out["written"]:
                    out["written_source"] = lookupwritten.writtensource.credit()
            except Exception:           # the written entries may cost their own lines, never the answer
                traceback.print_exc()
                out["written"] = {}
            return out
        text = (body.get("text") or "")[:LOOKUP_TEXT]
        if not body.get("about") and text.strip():
            corpus_only = bool(body.get("corpus_only"))
            if have and not corpus_only:
                # THE CHUNK'S OWN WORDS, where it has a word line (Japanese,
                # Chinese: `住んでいました(すんでいました) 。`).  A person divided
                # the text there, so each word is looked up as written, one
                # row each with its place in the line, and none is cut again
                # by longest match.  A line that does not parse is no word
                # line, and the text is looked up as it always was.
                pieces = word_pieces(body.get("words"))
                # WHAT THE PAGE SAYS OF ITS TEXT (lib/spoken.py): a video's subtitles are speech, a book's narration
                # is not; the only value is "spoken", and anything else is no hint
                register = "spoken" if body.get("register") == "spoken" else None
                # THE VARIETY THE BOOK OR THE VIDEO IS WRITTEN IN (its `variety`, Arabic's egy, lev, gulf,
                # mor): its own dictionary and rules first (lib/lookup.py look_up)
                if pieces is None:
                    # EVERY WORD OF THE TEXT ITS ROW (a0.8.7, lib/lookupunits.py A): a book cut one chunk per sentence
                    # sends the whole sentence, and the chunk's guard of CHUNK_WORDS lost a long one's last words
                    r = lookupunits.once(lookup.look_up(code, text, register=register, variety=variety,
                                                        whole=lookupunits.WHOLE))
                else:
                    r = lookup.look_up(code, text, pieces=pieces, authoritative=True, variety=variety)
                    # look_up's `i` is the row's place in the PIECES, which
                    # leave the punctuation out and stop at the cap; a page
                    # holds the LINE, so it is given the word's place there
                    # -- parse(line)[i], in any of the three parsers -- and
                    # has nothing of this filter to repeat, no Unicode table
                    # and no count of characters that might not be its own
                    for w in (r or {}).get("words") or []:
                        w["i"] = pieces[w["i"]]["at"]
                # WHAT AN ANALYZER MAY ADD, where somebody chose that on Settings -> Linguistic analysis: never to a
                # person's word line, and it is off until it is chosen (lib/lookupassist.py)
                # NOT FOR A VARIETY: the analyzers read the standard language (Farahidi took Gulf أبي, "I want", for
                # أب "father"), and their reading of a dialect would be evidence for the wrong entry
                if pieces is None and r and not variety:
                    try:
                        import analysisconfig
                        how = analysisconfig.choice("lookup")
                        if how != "off":
                            import lookupassist
                            lookupassist.apply(code, r, text, body.get("sentence")
                                               if isinstance(body.get("sentence"), str) else "", how, register)
                    except Exception:           # the analysis may cost its own line, never the lookup
                        traceback.print_exc()
                # A WORD READ IN ITS SENTENCE (a0.8.5, the compound-gloss brief E-G): an entry of several words is
                # offered for one word only where its other words are there (گرفتم is not اندازه گرفتن in a sentence
                # about a call), and each word carries the entries of several words standing around it
                # (`compounds`: تماس گرفتم, rufe … an).  Only where the page sent its sentence: the search box did not
                if pieces is None and r and isinstance(body.get("sentence"), str) and body.get("sentence").strip():
                    try:
                        lookup.in_context(code, r, text, body["sentence"][:1000])
                    except Exception:           # the sentence's reading may cost its own lines, never the lookup
                        traceback.print_exc()
                    # THE UNIT THE WORD STANDS IN (a0.8.7, lib/lookupunits.py B): the sentence read once by
                    # glossunits.units, its unit of several words added to each word's `compounds`, its lemma first
                    try:
                        lookupunits.apply(code, r, text, body["sentence"][:1000], variety=variety, register=register)
                    except Exception:           # the units may cost their own lines, never the lookup
                        traceback.print_exc()
                # THE VERB ENTRIES MAY COST THE \vb AND NEVER THE LOOKUP.
                # verbs.attach already swallows a recipe's own failure; this
                # is the second guard, for a bug in the core itself -- and the
                # import is here rather than at the top of the file so that
                # even a package that will not import costs a verb's \vb and
                # not the server.  Told once per language: the reader's
                # look-ahead asks ten chunks at a time, and the first
                # traceback is the one worth reading.
                # THE SENTENCE GOES WITH IT, where the reader sent one (the
                # book's and the player's both do): a chunk is often less
                # than a clause, and German leaves a separable verb's prefix
                # at the clause's end -- `und stand langsam` is stehen, its
                # sentence `... und stand langsam von seinem Stuhl auf.` is
                # aufstehen.
                sentence = body.get("sentence")
                sentence = sentence[:1000] if isinstance(sentence, str) else ""
                try:
                    import verbs
                    verbs.attach(r, code, text, gloss, sentence=sentence)
                except Exception:
                    told = getattr(Handler, "_verbs_told", None)
                    if told is None:
                        told = Handler._verbs_told = set()
                    if code not in told:
                        told.add(code)
                        sys.stderr.write("lookup: the \\vb entries for %r failed; "
                                         "the words go back without them "
                                         "(said once)\n" % code)
                        traceback.print_exc()
                # THE WHOLE ENTRY, where the page asks for it (`"senses":
                # "all"`): a reader with the definitions switched on is given
                # every sense and not the first three -- as `more`, beside
                # `senses`, which stay what they were for all that reads them
                if body.get("senses") == "all" and r:
                    lookup.more_senses(r)
                # THE WRITTEN DATABASE, A DICTIONARY OF ITS OWN (a0.8.7, lane written-use; lib/lookupwritten.py):
                # `written_rows` beside `words`, which do not change, and `written_source`, the one credit; the page
                # draws them as a block of their own (lib/written.js)
                try:
                    import lookupwritten
                    wr = lookupwritten.rows(code, gloss, r, text, sentence)
                    if wr:
                        out["written_rows"] = wr
                        out["written_source"] = lookupwritten.writtensource.credit()
                except Exception:               # the written entries may cost their own lines, never the lookup
                    traceback.print_exc()
                out["words"] = (r or {}).get("words") or []
            elif not corpus_only and _has_written(code):
                # NO DICTIONARY, THE WRITTEN DATABASE ALONE: a row for each word it has entries for, nothing else
                try:
                    import lookupwritten
                    sentence = body.get("sentence")
                    wr = lookupwritten.rows_alone(code, gloss, text, sentence if isinstance(sentence, str) else "")
                    if wr:
                        out["written_rows"] = wr
                        out["written_source"] = lookupwritten.writtensource.credit()
                except Exception:
                    traceback.print_exc()
            # AND WHAT SOMEBODY HAS ALREADY TRANSLATED.  The dictionary says
            # what a word can mean and cannot say which; a sentence a person
            # translated, holding the same rare words, can -- so it rides
            # back on the same request rather than costing the panel a
            # second round trip.
            if has_corpus:
                try:
                    offset = max(0, int(body.get("corpus_offset") or 0))
                    limit = max(1, min(50, int(body.get("corpus_limit") or
                                                corpus.MAX_PAIRS)))
                except (TypeError, ValueError):
                    offset, limit = 0, corpus.MAX_PAIRS
                try:
                    m = (corpus.look_up_variety(code, variety, gloss, text, limit=limit, offset=offset)
                         if said else corpus.look_up(code, gloss, text, limit=limit, offset=offset))
                except Exception:
                    m = {}
                out["pairs"] = m.get("pairs") or []
                out["pairs_more"] = bool(m.get("more"))
                out["pairs_offset"] = offset
        return out

    # ---- a word line proposed, for a chunk that has none
    def _words_propose(self, code, body=None):
        """How a machine would divide one chunk's text into words and read
        them -- lib/words.py's proposal, for the chunk editor to put in front
        of the person who corrects it.

            {"text": "山へ柴刈りに"}  ->  {"ok", "words", "available", "python"}

        Read-only, like _lookup: nothing is written anywhere, and a line
        reaches the document only when somebody saves the chunk down the
        ordinary edit route, with the ordinary checkers on it.  `available:
        false` with no words is the ordinary answer on a Python without the
        analyzers -- serve.sh falls back to the machine's python3 -- and
        `python` names that Python, because "not installed" means not
        installed in the one that is running.
        """
        if body is None:
            body = self._json_body()
        text = body.get("text")
        if not isinstance(text, str):
            return self.send_json({"ok": False, "error": "text must be the "
                                   "chunk's text"}, 400)
        if len(text) > PROPOSE_TEXT:
            return self.send_json({"ok": False, "error": "text is %d characters: a "
                                   "proposal is made for one chunk, of at most %d"
                                   % (len(text), PROPOSE_TEXT)}, 400)
        # the chunk's own kana (or pinyin) as the editor holds it, if any:
        # each word is given its stretch of it (lib/words.py)
        reading = body.get("reading")
        if reading is not None and not isinstance(reading, str):
            return self.send_json({"ok": False, "error": "reading must be the "
                                   "chunk's reading, as text"}, 400)
        if reading and len(reading) > 8 * PROPOSE_TEXT:
            return self.send_json({"ok": False, "error": "reading is %d characters: "
                                   "too long for one chunk" % len(reading)}, 400)
        L = languages.get_or_default(code if isinstance(code, str) else "")
        have = bool(L.words) and words.available(L.code)
        line = ""
        if have and text.strip():
            with WORDS_LOCK:
                line = words.line(text, L.code, reading or "")
        # where there is no proposing, the sheet says why and where the analyzers come from (6.12)
        return self.send_json({"ok": True, "words": line, "available": have,
                               "python": sys.executable,
                               "why": "" if have or not L.words else segmenter.why_not(L.code, NAME)})

    def _lookup_api(self, what):
        """What the reading help asks (/settings/reading-help/, lib/lookuppage.py):
        how things stand, what getting one would cost, get it, stop it, throw
        it away -- and the Kanji/Hanzi dialog's own read, decompose.

        The whole of what `python3 lib/getdict.py <code>` and its four
        siblings did, which is the right comparison, because a command nobody
        finds is a feature nobody has.  A download runs in a thread and
        reports into its job table (reading_start), so the page can draw a bar
        rather than a hung request.  WHO MAY is asked first, of the table in
        lib/settingspage.py, like every route under /settings/api/.
        """
        if self._refused("/lookup/api/" + what):
            return
        body = self._json_body()
        if what == "status":
            return self.send_json(dict(lookuppage.view(self._reading_state(), reading_jobs(),
                                                       queues_now()), ok=True))
        if what == "plan":
            return self._reading_plan(body)
        if what in ("countstate", "count"):
            return self._glosscount(what, body)
        if what == "speech":
            # the slim slice the add page reads; {"full": true} is its own door's read
            if body.get("full"):
                return self.send_json(speechpage.view(reading_jobs()["speech"], self._where(),
                                                      self._whose_device()))
            slim = getstt.summary(self._where())
            if syncjobs.switches()["send"]:
                # a0.7.0 (lane D2): the paired computers that could transcribe for this one,
                # with their models, so the add page can offer them when this one cannot
                slim["lend"] = [dict(p, models=list(syncjobs.capabilities(p["id"]).get("whisper") or []))
                                for p in syncjobs.who_can("transcribe", {}) if p["can"] is not False]
            return self.send_json(slim)
        if what == "speechcheck":
            # "check again": the graphics card looked at anew, by a child, no model loaded
            getstt.hardware(refresh=True)
            return self.send_json(speechpage.view(reading_jobs()["speech"], self._where(),
                                                  self._whose_device()))
        if what == "stopspeech":
            key = str(body.get("key") or "")
            bad, status = reading_check("speech", key)
            if bad:
                return self.send_json({"ok": False, "error": bad}, status)
            return self.send_json({"ok": True, "stopped": reading_stop("speech", key)})
        if what == "getall":
            answer, status = queue_start(str(body.get("code") or ""),
                                         str(body.get("gloss") or "en"))
            return self.send_json(answer, status)
        if what == "stop":
            if body.get("all"):
                queue_stop(str(body["all"]))
                return self.send_json({"ok": True})
            kind, key = str(body.get("kind") or ""), str(body.get("key") or "")
            if kind not in READING_KINDS:
                return self.send_json({"ok": False, "error": "no such kind of download"}, 404)
            if kind == "speech":
                # ITS OWN ROUTE, ITS OWN SETTING: this one is reading.stop's
                return self.send_json({"ok": False, "error": "speech to text is stopped from "
                                       "its own page"}, 400)
            return self.send_json({"ok": True, "stopped": reading_stop(kind, key)})
        if what == "decompositions":
            with DECOMPOSITION_LOCK:
                jobs = {key: dict(value) for key, value in DECOMPOSITION_JOBS.items()}
            return self.send_json({"ok": True, "packs": decomposition.packs(), "jobs": jobs})
        if what == "decompose":
            try:
                result = decomposition.character_tree(body.get("code"), body.get("character"))
            except (ValueError, TypeError):
                return self.send_json({"ok": False, "error": "select one Japanese or Chinese character"}, 400)
            except (OSError, sqlite3.Error):
                return self.send_json({"ok": False, "error": "The local component data could not be read. Reinstall it from setup."}, 500)
            return self.send_json(result)
        if what == "models":
            return self.send_json({"ok": True,
                                   "models": lookuppage.models(),
                                   "engine": translators.engine_ready(),
                                   "jobs": dict(MT_JOBS)})
        if what == "freq":
            # one language's frequency list and its job, for a pair's page of the Words door to poll while it is
            # fetched (the whole status is every language's every download)
            code = str(body.get("code") or "").strip()
            if code not in languages.LANGS:
                return self.send_json({"ok": False, "error": "no such language"}, 404)
            job = reading_job("freq", code)
            return self.send_json({"ok": True, "freq": getfreq.about(code),
                                   "plan": reading_plan("freq", code) if getfreq.has_list(code) else None,
                                   "job": dict(job) if job else None})
        if what == "sounds":
            # one language's lists of sounds and their jobs, for a pair's page of the Words door to poll (a0.8.5)
            code = str(body.get("code") or "").strip()
            if code not in languages.LANGS:
                return self.send_json({"ok": False, "error": "no such language"}, 404)
            keys = ["%s.%s" % (code, x["key"]) for x in soundlist.lists(code)]
            return self.send_json({"ok": True, "lists": [dict(soundlist.about(k), plan=reading_plan("sounds", k),
                                                              job=dict(reading_job("sounds", k) or {}) or None)
                                                         for k in keys]})
        if what == "corpora":
            return self.send_json({"ok": True,
                                   "corpora": lookuppage.corpora(),
                                   "jobs": dict(CORPUS_JOBS), "cuts": dict(CUT_JOBS)})
        if what == "syn":
            return self.send_json({"ok": True, "syn": lookuppage.synonym_table(),
                                   "job": dict(SYN_JOB)})
        if what == "dicts":
            return self.send_json({"ok": True, "dicts": lookuppage.dictionaries(),
                                   "jobs": dict(DICT_JOBS)})
        if what == "getwords":
            # a word analyzer's own models (lib/getwords.py): fetched, never
            # removed from here -- they live in the analyzer's own folder
            answer, status = reading_start("words", str(body.get("code") or "").strip())
            return self.send_json(answer, status)
        if what == "dropwords":
            # the app's Remove (a0.8.3 phase 2, review-settings 8): only in the app mode (lib/getwords.py remove)
            import getwords
            if WORDS_JOBS.get(str(body.get("code") or "")) and WORDS_JOBS[str(body.get("code"))].get("running"):
                return self.send_json({"ok": False, "error": "They are being fetched: stop that first."}, 409)
            try:
                freed = getwords.remove(str(body.get("code") or "").strip())
            except ValueError as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
            return self.send_json({"ok": True, "freed": freed})
        # getting and removing: the same five kinds, each named by the body
        # its page has always sent
        kind, key = self._reading_key(what, body)
        if kind is None:
            return self.send_json({"ok": False, "error": "nothing to POST here"}, 404)
        if what.startswith("get"):
            if kind == "corpus" and isinstance(body.get("leave"), list) and not reading_check(kind, key)[0]:
                # THE COLLECTIONS FROM OUTSIDE TATOEBA LEFT OUT on the get-the-sentences sheet (6.8): kept beside the
                # corpus, so a build resumed after a restart, and the next one, fetch the same; the plan made before
                # the choice is forgotten
                import getcorpus
                code, _, gloss = key.partition("-")
                getcorpus.leave_out(code, gloss, [str(k) for k in body["leave"]][:64])
                PLANS.pop((kind, key), None)
            answer, status = reading_start(kind, key)
            return self.send_json(answer, status)
        return self._reading_remove(kind, key)

    @staticmethod
    def _reading_key(what, body):
        """(kind, key) for a get/drop route and its body; (None, None) for a
        route that is neither."""
        code = str(body.get("code") or "").strip()
        gloss = str(body.get("gloss") or "en").strip()
        for kind, get, drop in (("dict", "getdict", "dropdict"),
                                ("corpus", "getcorpus", "dropcorpus"),
                                ("cut", "getcut", None),
                                ("model", "getmodel", "dropmodel"),
                                ("components", "getdecomposition", "dropdecomposition"),
                                ("synonyms", "getsyn", "dropsyn"),
                                ("speech", "getspeech", "dropspeech"),
                                ("freq", "getfreq", "dropfreq"),
                                ("sounds", "getsounds", "dropsounds"),
                                ("own", "getown", "dropown")):
            if what in (get, drop):
                if kind == "speech":
                    part = body.get("key")
                    return kind, part if isinstance(part, str) else ""
                if kind in ("dict", "freq"):
                    return kind, code
                if kind in ("sounds", "own"):
                    key = body.get("key")
                    return kind, key if isinstance(key, str) else ""
                if kind == "components":
                    source = body.get("source")
                    return kind, source if isinstance(source, str) else ""
                if kind == "synonyms":
                    return kind, ""
                who = body.get("provider") if kind == "model" else None
                if isinstance(who, str) and re.fullmatch(r"[a-z0-9_]{1,40}", who):
                    return kind, "%s-%s~%s" % (code, gloss, who)
                return kind, "%s-%s" % (code, gloss)
        return None, None

    def _reading_plan(self, body):
        """What getting something would cost, said BEFORE it starts: its
        download, what it keeps, the room it needs at once, the room there
        is -- and, where there is not enough, the sentence refusing it."""
        if body.get("all"):
            code, gloss = str(body.get("all")), str(body.get("gloss") or "en")
            if code not in languages.LANGS:
                return self.send_json({"ok": False, "error": "no such language"}, 404)
            plan = queue_plan(code, gloss)
            free = disk_free(reading_folder("dict"))
            room = "" if not plan["disk_peak"] or free >= plan["disk_peak"] else reading_room(
                "dict", code, {"disk_peak": plan["disk_peak"]},
                "everything for %s" % languages.LANGS[code].name)
            return self.send_json(dict(plan, ok=True, free=free, room=room))
        kind, key = str(body.get("kind") or ""), str(body.get("key") or "")
        bad, status = reading_check(kind, key)
        if bad:
            return self.send_json({"ok": False, "error": bad}, status)
        try:
            plan = reading_plan(kind, key, fresh=bool(body.get("fresh")))
        except Exception as e:
            return self.send_json({"ok": False, "error": "%s could not say how big it is: "
                                   "%s" % (NAME, e)}, 502)
        named = reading_named(kind, key)
        return self.send_json(dict(plan, ok=True, named=named,
                                   free=disk_free(reading_folder(kind)),
                                   room=reading_room(kind, key, plan, named)))

    def _mt_api(self, method, what):
        """The translators' seam (lib/translators.py):

            GET  /mt/api/which?from=fa&to=en      {"translator": descriptor | null}  (its `fallbacks` inside)
            GET  /mt/api/rows?from=fa&to=en       {"rows": [...]}  every translator of this machine for the pair
            POST /mt/api/prefer                   {from, to, provider} the person's choice ("" forgets it)
            GET  /mt/api/adapter/<provider>.js    that provider's page-side adapter
            POST /mt/api/translate                {provider, from, to, texts} -> {"texts": [...]}
            POST /mt/api/cut                      {lang, texts} -> {"sentences": [[...], ...]}
            POST /mt/api/fault                    {provider, from, to, error}: a translator failed in the page;
                                                  one line in this run's log, never the text

        Nothing here is stored but the choice, and nothing leaves the machine: a translator that runs on this
        server translates in it."""
        q = lambda k: str((self.query.get(k) or [""])[0])
        pair_ok = lambda a, b: bool(re.fullmatch(r"[a-z]{2,3}(\.[a-z0-9_]{1,16})?", a)
                                    and re.fullmatch(r"[a-z]{2,3}", b))
        if what in ("which", "rows"):
            if method != "GET":
                return self._method_not_allowed()
            a, b = q("from"), q("to")
            if not pair_ok(a, b):
                return self.send_json({"ok": False, "error": "from and to are language codes"}, 400)
            if what == "rows":
                return self.send_json({"ok": True, "rows": translators.rows(a, b)})
            return self.send_json({"ok": True, "translator": translators.describe(a, b)})
        if what == "prefer":
            if method != "POST":
                return self._method_not_allowed()
            body = self._json_body()
            a, b, who = str(body.get("from") or ""), str(body.get("to") or ""), str(body.get("provider") or "")
            if not pair_ok(a, b):
                return self.send_json({"ok": False, "error": "from and to are language codes"}, 400)
            try:
                translators.set_prefer(a, b, who)
            except ValueError as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
            return self.send_json({"ok": True, "rows": translators.rows(a, b)})
        if what == "cut":
            if method != "POST":
                return self._method_not_allowed()
            body = self._json_body()
            texts = body.get("texts")
            if not isinstance(texts, list) or not all(isinstance(t, str) for t in texts) or len(texts) > 500:
                return self.send_json({"ok": False, "error": "texts must be a list of strings"}, 400)
            return self.send_json({"ok": True, "sentences": translators.cut(str(body.get("lang") or ""), texts)})
        if what == "fault":
            if method != "POST":
                return self._method_not_allowed()
            body = self._json_body()
            translators.fault(body.get("provider") or "", body.get("from") or "", body.get("to") or "",
                              body.get("error") or "")
            return self.send_json({"ok": True})
        m = re.fullmatch(r"adapter/([a-z][a-z0-9_]{0,31})\.js", what)
        if m:
            if method != "GET":
                return self._method_not_allowed()
            f = translators.adapter_path(m.group(1))
            if not f:
                return self._not_found("no such translator")
            return self.send_file(f, inline_type="text/javascript; charset=utf-8")
        if what == "translate":
            if method != "POST":
                return self._method_not_allowed()
            body = self._json_body()
            who, a, b = str(body.get("provider") or ""), str(body.get("from") or ""), str(body.get("to") or "")
            try:
                texts = translators.translate(who, a, b, body.get("texts"))
            except ValueError as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
            except Exception as e:       # noqa: BLE001 -- its runtime gone, its model unreadable, no memory
                translators.fault(who, a, b, e)
                # A TRANSLATOR THAT CANNOT RUN HERE NOW (lib/ct2translate.py Refused, a0.8.4): its sentence alone, and
                # its facts beside it ({kind: "memory", need, free}), which the page acts on (lib/mt.js failure)
                facts = getattr(e, "facts", None)
                if isinstance(facts, dict) and facts:
                    return self.send_json({"ok": False, "error": str(e), "refusal": facts}, 502)
                return self.send_json({"ok": False, "error": "the translator failed: %s" % e}, 502)
            return self.send_json({"ok": True, "texts": texts})
        return self._not_found()

    def _reading_remove(self, kind, key):
        """Throw one away.  Refused while it is being fetched or waits its
        turn, because deleting a file being written is a half-built one that
        reports itself as whole."""
        bad, status = reading_check(kind, key)
        if bad:
            return self.send_json({"ok": False, "error": bad}, status)
        job = reading_job(kind, key) or {}
        if job.get("running"):
            return self.send_json({"ok": False, "error": "it is being fetched right now"}, 409)
        if job.get("waiting"):
            return self.send_json({"ok": False, "error": "it is waiting its turn to be "
                                   "fetched: stop that first"}, 409)
        try:
            if kind == "dict":
                p = lookup.path_for(key)
                if os.path.isfile(p):
                    os.unlink(p)
            elif kind == "corpus":
                p = corpus.path_for(*key.split("-", 1))
                if os.path.isfile(p):
                    os.unlink(p)
            elif kind == "model":
                translators.remove(*lookuppage.args_for(kind, key),
                                   **lookuppage.kwargs_for(kind, key))
            elif kind == "components":
                decomposition.path_for(key).unlink(missing_ok=True)
            elif kind == "freq":
                getfreq.remove(key)
            elif kind == "sounds":
                soundlist.remove(key)
            elif kind == "own":
                owndict.remove(key)
            elif kind == "speech":
                if key == "runtime" and any(j.get("running") for j in STT_JOBS.values()):
                    # a model being fetched may be installing the program
                    return self.send_json({"ok": False, "error": "a part of speech to text is "
                                           "being fetched, and that may be installing the "
                                           "program: stop it first"}, 409)
                try:
                    getstt.remove(key)
                except getstt.SpeechError as e:
                    return self.send_json({"ok": False, "error": e.say, "code": e.code}, 409)
            else:
                import getsyn
                getsyn.remove()
        except OSError as e:
            return self.send_json({"ok": False, "error": str(e)}, 500)
        _reading_drop(kind, key)
        PLANS.pop((kind, key), None)
        if kind == "speech":
            for part in getstt.PARTS:
                PLANS.pop((kind, part), None)
        return self.send_json({"ok": True})

    # ---- the notes beside a book or a video, under their own prefix
    def _notes(self, method, content_dir, prefix, sub):
        """The studio, serving one content's own `markdown/` directory.

        Not a second editor and not a copy of one: these are the studio's
        very routes, run with two things pointed elsewhere for the length of
        the request -- the library (store.use_library) and the prefix its
        links carry (server.use_mount) -- and with the build, the PDF and the
        LaTeX download refused, because a note is read on its page and
        nowhere else.  Everything else the studio can do, a note can have:
        the same marks, the same hover tools, the same renderer.

        Both are thread-local and both are put back in the `finally`, so a
        request cannot leave this thread pointing at somebody's book.
        """
        was_lib = studio.store.use_library(studio.notes.dir_for(content_dir))
        was_mount = studio.use_mount(prefix, html_only=True)
        try:
            # notes written before names: told apart and their links by
            # uid written by name, the first time this process opens them
            try:
                studio.store.migrate_once()
            except Exception as e:   # noqa: BLE001 -- never fails the request
                sys.stderr.write("[notes] %s: links not brought up to names (%s)\n"
                                 % (prefix, e))
            m = re.match(r"^/api/marks/?$", sub or "/")
            if m:
                if method == "GET":
                    return self._notes_marks(content_dir)
                if method == "POST":
                    return self._notes_new(content_dir)
                return self._method_not_allowed()
            return self._studio(method, sub)
        finally:
            studio.restore_mount(was_mount)
            studio.store.use_library(was_lib)

    def _notes_marks(self, content_dir):
        """Every note beside this content, for the marks a page draws."""
        self.send_json({"ok": True, "notes": studio.notes.index(content_dir)})

    def _notes_new(self, content_dir):
        """A new empty note in one of the gaps.  The page says which gap; the
        language is the content's own, so a note opens in the same face and
        direction the text beside it is set in."""
        body = self._json_body()
        side, kind, at = body.get("side"), body.get("kind"), body.get("at")
        target = body.get("target") or languages.DEFAULT
        try:
            studio.notes.format_anchor(side, kind, at)   # refuse before writing
            meta = studio.notes.create(content_dir, side, kind, at, target)
        except (ValueError, OSError) as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        self.send_json({"ok": True, "note": {
            "id": meta["id"], "title": meta.get("title") or "",
            "anchor": {"side": side, "kind": kind, "at": str(at)}}})

    # ---- the studio, under its prefix
    # THE DECKS DOOR AT LAUNCH (a0.8.0 U5, the owner: "at launch I could not even open the books door, everything was
    # unresponsive").  On a device the decks page waited for the studio: loaded (its renderer, the decks, the
    # exports, under the stand-in's lock) and started (studio_started: its fonts, the library brought up to date --
    # run by the page itself when it came before the start's own step), and then for every exercise of every deck to
    # be read, twice.  Until the studio is ready, the app mode answers with the decks page as the last launch gave
    # it (lib/lastknown.py), and every decks page carries the decks list as the last launch knew it: the cards are
    # drawn at once, faded and inert, and /api/decks -- which does wait for the studio -- draws this launch's in their
    # place (static/decks.js).  The first launch ever, and the computer, wait as before.
    def _decks_page_before_the_studio(self):
        if studio_ready() or not appmode.on():
            return False
        kept = lastknown.recall("decks-page")
        if not kept or not isinstance(kept.get("answer"), str):
            return False
        tag = lastknown.tag("decks-list")
        html = kept["answer"].replace("</head>", tag + "\n</head>", 1) if tag else kept["answer"]
        self.send_html(html)
        return True

    def _studio(self, method, sub):
        # its start-up, if the first page has not long been served -- but not for the files a page links (its
        # sheet, its scripts, MathJax, its fonts once written), which never needed it: the decks page served before
        # the studio is ready (_decks_page_before_the_studio) asks for them at once.  A font not there yet waits: the
        # start-up writes it
        if not (method == "GET" and re.match(r"^/(static|lib)/", sub or "") and not (
                sub.startswith("/static/fonts/") and not os.path.isfile(os.path.join(
                    STUDIO_APP, "static", "fonts", os.path.basename(urllib.parse.unquote(sub)))))):
            studio_started()
        sub = sub or "/"
        # a file opened from the computer (a0.5.2): the same routes, on its working copy
        opened = re.match(r"^/open/([0-9a-f]{12})(/.*)?$", sub)
        if opened:
            return studio.serve_open(self, method, opened.group(1), opened.group(2), self._studio)
        for m, pattern, fn in studio.ROUTES:
            if m != method:
                continue
            match = re.match(pattern, sub)
            if not match:
                continue
            try:
                return fn(self, *match.groups())
            except KeyError:
                if fn in studio.PAGES:
                    return self.send_html(studio.render_template("404.html", {}), 404)
                return self.send_json({"error": "document not found"}, 404)
            except json.JSONDecodeError:
                return self.send_json({"error": "bad JSON body"}, 400)
            except studio.store.StoreError as e:
                return self.send_json({"error": str(e)}, 400)
            except GONE:
                raise
            except Exception as e:      # surface, don't crash the thread
                traceback.print_exc()
                return self.send_json({"error": str(e)}, 500)
        if method == "GET":
            return self.send_html(studio.render_template("404.html", {}), 404)
        return self.send_json({"error": "no such endpoint"}, 404)

    # ---- the video player, under its prefix
    def _youtube(self, method, sub):
        if sub == "/api/film/piece" and method == "PUT":
            return filmdoor.piece(self)
        if sub == "/api/film/have" and method == "GET":
            return filmdoor.have(self)
        # a video's own notes, before anything else claims the path
        m = re.match(r"^/v/([^/]+)/notes(/.*)?$", sub or "/")
        if m:
            d = self._video_dir(m.group(1))
            if not d:
                return self.send_json({"ok": False, "error": "no such video"}, 404)
            return self._notes(method, d,
                               ytpages.BASE + "/v/%s/notes" % m.group(1),
                               m.group(2) or "/")
        # THE BIN ON A DEVICE (a0.7.1 3E, the owner's decision 8): the videos deleted in the last 30 days, and Put
        # back, for Settings.  The app mode only: a computer has the folder itself (404 with it off).
        if sub == "/api/trash" or (sub.startswith("/api/trash/") and sub.endswith("/restore")):
            return self._video_trash(method, sub)
        if method == "POST" and sub in VIDEO_WRITES and not getattr(self, "_video_held", False):
            # ONE WRITER AT A TIME FOR EACH VIDEO (TO-DO §3.10), as for a book:
            # the doors that change a video's files hold its lock for the whole
            # request.  A body that will not read is left to the door to refuse.
            try:
                vid = self._json_body().get("video")
            except Exception:       # noqa: BLE001 -- the door answers it
                vid = None
            d = self._video_dir(vid) if isinstance(vid, str) and vid else None
            if d:
                self._video_held = True
                try:
                    with pathlock.held(d):
                        return self._youtube(method, sub)
                finally:
                    self._video_held = False
        if method == "POST":
            if sub.startswith("/api/glossjob/"):
                return self._glossjob_video(sub.rsplit("/", 1)[1])
            if sub.startswith("/api/review/"):
                try:
                    vid = self._json_body().get("video")
                except Exception:                                # noqa: BLE001
                    vid = None
                d = self._video_dir(vid) if isinstance(vid, str) and vid else None
                if not d:
                    return self.send_json({"ok": False, "error": "no such video"}, 404)
                return self._review("video", d, sub.rsplit("/", 1)[1])
            if sub == "/api/glossdoubt":
                try:
                    vid = self._json_body().get("video")
                except Exception:                                # noqa: BLE001
                    vid = None
                d = self._video_dir(vid) if isinstance(vid, str) and vid else None
                if not d:
                    return self.send_json({"ok": False, "error": "no such video"}, 404)
                return self._glossdoubt("video", d)
            if sub == "/api/subtitles":
                return ytpages.api_subtitles(self)
            if sub == "/api/transcript":
                return ytpages.api_transcript(self)
            if sub == "/api/prepare":
                return ytpages.api_prepare(self)
            if sub == "/api/add":
                return ytpages.api_add(self)
            if sub == "/api/coverage":
                # how much of a video a chatbot's answer covers, before anything is written (a0.7.3, P3)
                return ytpages.api_coverage(self)
            if sub == "/api/upload":
                return self._bundle_upload("video")
            if sub == "/api/restore":
                return self._shelf_restore("video")
            if sub == "/api/empty":
                return self._video_empty()
            if sub == "/api/local":
                return self._video_local()
            if sub == "/api/film/look":
                return filmdoor.look(self)
            if sub == "/api/film/begin":
                # a film sent in pieces, which a restart does not lose (a0.7.5 P4.2, youtube/lib/filmdoor.py)
                return filmdoor.begin(self)
            if sub == "/api/film/wave":
                return filmdoor.wave(self)
            if sub == "/api/edit":
                return self._video_edit_chunk()
            if sub == "/api/region/prompt":
                return self._video_region("prompt")
            if sub == "/api/region/apply":
                return self._video_region("apply")
            if sub == "/api/editmeta":
                return self._video_edit_meta()
            if sub == "/api/divide":
                return self._video_divide_chunk()
            if sub == "/api/times":
                return self._video_times()
            if sub == "/api/reflow":
                return self._video_reflow()
            if sub == "/api/waveform":
                return self._video_waveform()
            if sub.startswith("/api/transcribe/"):
                return self._transcribe(sub[len("/api/transcribe/"):])
            if sub == "/api/delete":
                return self._video_delete()
            if sub == "/api/clip":
                return self._video_clip("cut")
            if sub == "/api/peaks":
                return self._video_clip("peaks")
            if sub == "/api/estimate":
                return self._video_estimate()
            if sub == "/api/variety":
                # THE VARIETY THE VIDEO IS WRITTEN IN, changed from its dictionary panel
                body = self._json_body()
                d = self._video_dir(body.get("video") or "")
                if not d:
                    return self.send_json({"ok": False, "error": "no such video"}, 404)
                path = os.path.join(d, "video.json")
                try:
                    meta = json.load(io.open(path, encoding="utf-8"))
                    got = (set_variety(path, meta.get("language") or "", body.get("variety"))
                           if "variety" in body else (meta.get("variety") or ""))
                except (ValueError, KeyError, OSError) as e:
                    return self.send_json({"ok": False, "error": str(e)}, 400)
                return self.send_json(variety_answer(meta.get("language") or "", got))
            if sub == "/api/language":
                return self._video_language("change")
            if sub == "/api/choose":
                body = self._json_body()
                d = self._video_dir(body.get("video") or "")
                if not d:
                    return self.send_json({"ok": False, "error": "no such video"}, 404)
                with io.open(os.path.join(d, "video.json"), encoding="utf-8") as f:
                    meta = json.load(f)
                return self._choose(meta.get("language") or "", meta.get("gloss") or "en", meta.get("variety") or None,
                                    "video", body)
            if sub == "/api/lookup":
                body = self._json_body()
                d = self._video_dir(body.get("video") or "")
                if not d:
                    return self.send_json({"ok": False, "error": "no such video"}, 404)
                meta = json.load(io.open(os.path.join(d, "video.json"), encoding="utf-8"))
                return self._lookup(meta.get("language") or "",
                                    body, meta.get("gloss") or "en", meta.get("variety") or None)
            if sub == "/api/words":
                body = self._json_body()
                vid = body.get("video")
                d = self._video_dir(vid if isinstance(vid, str) else "")
                if not d:
                    return self.send_json({"ok": False, "error": "no such video"}, 404)
                with io.open(os.path.join(d, "video.json"), encoding="utf-8") as f:
                    meta = json.load(f)
                return self._words_propose(meta.get("language") or "", body)
            return self.send_json({"ok": False, "error": "nothing to POST here"}, 404)
        if method != "GET":
            return self._method_not_allowed()
        if sub == "/api/language":
            return self._video_language("plan")
        if sub == "/api/transcribe/media":
            # Only a job capability, never a filesystem path supplied by a page.
            # send_file streams Range requests so the review player can seek.
            try:
                path = sttjobs.review_media((self.query.get("job") or [""])[0])
            except sttjobs.Refusal as e:
                return self.send_json({"ok": False, "error": e.say, "code": e.code}, e.status)
            return self.send_file(path)
        if sub == "/api/transcribe/external-files":
            try:
                index = (self.query.get("index") or [""])[0]
                if not re.fullmatch(r"[0-9]{1,6}", index):
                    raise sttjobs.Refusal("bad-review", "Choose a workspace prompt batch.")
                data = sttjobs.external_files((self.query.get("job") or [""])[0],
                    (self.query.get("source_sha256") or [""])[0], (self.query.get("session") or [""])[0], int(index))
            except sttjobs.Refusal as error:
                return self.send_json({"ok": False, "error": error.say, "code": error.code}, error.status)
            return self.send_bytes(data, "application/zip", extra={"Content-Disposition": 'attachment; filename="parseh-review-workspace.zip"', "Cache-Control": "no-store"})
        if sub == "/api/backup":
            return self._shelf_backup("video")
        m = re.match(r"^/v/([^/]+)/__download/?$", sub)
        if m:
            return self._video_download(m.group(1))
        if sub == "/":
            return self.send_html(ytpages.index_page())
        if sub in ("/add", "/add/"):
            return self.send_html(ytpages.add_page())
        m = re.match(r"^/c/([^/]+)/?$", sub)
        if m:
            page = ytpages.channel_page(m.group(1))
            if page is None:
                return self.send_html(ytpages.not_found_page(
                    "no such channel", ytpages.BASE + "/", "all channels"), 404)
            return self.send_html(page)
        m = re.match(r"^/v/([^/]+)/__offline/?$", sub)
        if m:
            meta, vpath = ytpages.find_video(m.group(1))
            if meta is None:
                return self._not_found("no such video")
            # find_video answers the video's own DIRECTORY (ytpages.video_dirs)
            rec = offline.video(vpath, m.group(1), ytpages.BASE,
                                notes_to_keep(vpath), STUDIO_BASE)
            if rec is None:
                return self._not_found("no such video")
            rec["ok"] = True
            # WHAT EVERY PAGE OF THE APP NEEDS, and nothing else.  What a
            # kept NOTE leans on -- the studio's sheet, its faces, MathJax --
            # stays inside rec["notes"]["shared"], where the sheet fetches it
            # only if the notes row is ticked: merged in here it would be
            # four megabytes fetched on a first keep by somebody who wanted
            # the text of a book and was told it cost a few hundred kB.
            rec["shared"] = offline.shared()
            rec.update(offline.totals(rec))
            return self.send_json(rec)
        m = re.match(r"^/v/([^/]+)/?$", sub)
        if m:
            vid = m.group(1)
            page = None if ".." in vid else ytpages.player_page(vid, self._video_help(vid))
            if page is None:
                return self.send_html(ytpages.not_found_page(
                    "no such video: no youtube/videos/<language>/%s/video.json" % vid,
                    ytpages.BASE + "/", "all channels"), 404)
            self.send_html(page)
            # a video added before its channel's address was kept asks YouTube for it now, in the background,
            # once per run; this page has its answer already and does not wait for that one (a0.8.3)
            ytpages.channel_backfill(vid)
            return None
        if sub.startswith(("/lib/", "/videos/")):
            return self._static(ytpages.BASE + sub)
        self._not_found()

    # ---- the Anki store, shared by both readers
    def _anki(self, method, path):
        """The card store's routes.

        A ZIP THAT IS NOT AN ANKI EXPORT MUST NOT KILL THE REQUEST (TO-DO
        §2.4).  The importer says so by calling sys.exit -- which raises
        SystemExit, which is not an Exception, so the route's own `except
        Exception` never saw it and the page got a network error instead of
        the sentence written for exactly this case.  It is caught here, at
        the one place every one of these routes passes through, and said in
        the importer's own words."""
        try:
            return self._anki_route(method, path)
        except SystemExit as e:
            said = str(e) or "that file could not be read as an Anki export"
            try:
                said = ytpages._explain(e)
            except Exception:
                pass
            return self.send_json({"ok": False, "error": said}, 400)

    def _anki_route(self, method, path):
        if method == "GET":
            if path == "/anki/decks":
                return ytpages.anki_decks(self)
            if path in ("/anki/sync", "/anki/sync/"):
                return self.send_html(ytpages.sync_page())
            if path == "/anki/sync/inbox":
                return ytpages.sync_inbox(self)
            # a deck lives under its language: /anki/build/<folder>/<slug>.apkg.
            # The one-level form is what the pages sent before the languages
            # (and what a bookmark still holds): it is answered whenever the
            # slug names one deck, and refused with the candidates when two
            # languages share it -- see ytpages.anki_build
            m = re.match(r"^/anki/build/([a-z]+)/([a-z0-9][a-z0-9-]*)\.apkg$", path)
            if m:
                return ytpages.anki_build(self, m.group(2), m.group(1))
            m = re.match(r"^/anki/build/([a-z0-9][a-z0-9-]*)\.apkg$", path)
            if m:
                return ytpages.anki_build(self, m.group(1))
            return self._not_found()
        if method == "POST":
            if path == "/anki/cards":
                return ytpages.anki_add_card(self)
            if path == "/anki/preview":
                return ytpages.anki_preview(self)
            if path == "/anki/sync/upload":
                if self._spool:
                    return self._anki_upload_spooled()
                return ytpages.sync_upload(self)
            if path == "/anki/sync/run":
                return ytpages.sync_run(self)
            if path == "/anki/sync/bootstrap":
                return ytpages.sync_bootstrap(self)
            return self.send_json({"ok": False, "error": "nothing to POST here"}, 404)
        self._method_not_allowed()

    def _anki_upload_spooled(self):
        """AN ANKI EXPORT BIGGER THAN THE JSON CAP (TO-DO §2.3).

        `/anki/sync/upload` is in UPLOAD_ROUTES, so a big body is already a
        file on disk when the route is reached -- but the route reads it out
        of memory (ytpages.sync_upload, `h._raw`), so an export with its
        media in it, which passes 32 MB without trying, arrived as an "empty
        upload".  Here it is taken from the spool instead: the same name the
        other path would have given it, the same refusal for a file that is
        not a zip, and the bytes moved rather than copied where they can be.
        """
        want = (self.query.get("name") or [""])[0]
        with open(self._spool, "rb") as f:
            head = f.read(2)
        size = os.path.getsize(self._spool)
        if not size:
            return self.send_json({"ok": False, "error": "empty upload"}, 400)
        if head != b"PK":
            return self.send_json(
                {"ok": False, "error": "that is not an .apkg (an Anki package is a "
                 "zip; this file does not start like one)"}, 400)
        stem = re.sub(r"[^A-Za-z0-9._ -]", "_", os.path.basename(want))
        stem = re.sub(r"\.apkg$", "", stem, flags=re.I).strip() or "deck"
        name = "%s-%s.apkg" % (time.strftime("%Y%m%d-%H%M%S"), stem[:60])
        os.makedirs(ytpages.INBOX, exist_ok=True)
        path = os.path.join(ytpages.INBOX, name)
        tmp = path + ".part"
        # the spool is in the system's temporary folder, which is often
        # another filesystem: move, then rename into place, so that a name
        # in the inbox never names half a file
        # (the dispatcher unlinks the spool afterwards and does not mind that
        # it has already gone)
        shutil.move(self._spool, tmp)
        os.replace(tmp, path)
        return self.send_json({"ok": True, "file": name, "bytes": size,
                               "path": os.path.join("youtube", "anki", "inbox", name)})

    # ---- the clip tray: what a card's recording is cut into (lib/clips.py)
    def _clips(self, method, path):
        q = lambda k: (self.query.get(k) or [""])[0]
        if path == "/clips":
            return self._redirect("/clips/")
        if path == "/clips/":
            if method != "GET":
                return self._method_not_allowed()
            return self.send_html(clips_page())
        m = re.match(r"^/clips/media/(?:(audio|images)/)?([^/]+)$", path)
        if m:
            if method != "GET":
                return self._method_not_allowed()
            name = urllib.parse.unquote(m.group(2))
            want = {"audio": "audio", "images": "image"}.get(m.group(1))
            try:
                if want and clips.kind_of(name) != want:
                    raise KeyError(name)
                return self.send_file(clips.path(name))
            except KeyError:
                return self.send_json({"ok": False, "error": "no such clip"}, 404)
        if path == "/clips/api/status":
            if method != "GET":
                return self._method_not_allowed()
            have = audiofile.have_ffmpeg()
            return self.send_json({"ok": True, "ffmpeg": have,
                                   "format": audiofile.best_output()[0] if have else None})
        if path == "/clips/api/list":
            if method != "GET":
                return self._method_not_allowed()
            kind = q("kind")
            if kind not in ("", "audio", "image"):
                return self.send_json({"ok": False, "error": "kind is audio or image"}, 400)
            return self.send_json({"ok": True, "clips": clips.listing(q("lang") or None,
                                                                      kind or None)})
        if path == "/clips/api/upload":
            if method != "POST":
                return self._method_not_allowed()
            kind = q("kind") or "audio"
            if kind not in ("audio", "image"):
                return self.send_json({"ok": False, "error": "kind is audio or image"}, 400)
            try:
                source = json.loads(q("source")) if q("source") else {}
            except (ValueError, RecursionError):   # not JSON, or nested past reading
                source = {}
            meta = {"lang": q("lang"), "label": q("label"), "text": q("text"),
                    "source": source if isinstance(source, dict) else {}}
            try:
                save = clips.save_audio if kind == "audio" else clips.save_image
                rec = save(self._raw, q("hint"), meta)
            except clips.ClipError as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
            return self.send_json({"ok": True, "clip": rec}, 201)
        if path == "/clips/api/preview":
            if method != "POST":
                return self._method_not_allowed()
            return self._clips_preview()
        if path == "/clips/api/empty":
            if method != "POST":
                return self._method_not_allowed()
            return self.send_json({"ok": True, "deleted": clips.empty()})
        m = re.match(r"^/clips/api/([^/]+)$", path)
        if m:
            if method != "DELETE":
                return self._method_not_allowed()
            try:
                clips.delete(urllib.parse.unquote(m.group(1)))
            except KeyError:
                return self.send_json({"ok": False, "error": "no such clip"}, 404)
            return self.send_json({"ok": True})
        return self.send_json({"ok": False, "error": "nothing here"}, 404)

    def _clips_preview(self):
        """A card's markdown rendered by the studio's own renderer, the way a
        deck or a document will show it -- its recordings and pictures still
        in the tray, so the asset base is the tray's, and its `[…](doc:Name)`
        links resolved in the studio's library, where a deck resolves them."""
        body = self._json_body()
        md = body.get("markdown")
        if not isinstance(md, str) or len(md) > 200000:
            return self.send_json({"ok": False, "error": "markdown must be text"}, 400)
        L = languages.get(body.get("lang") if isinstance(body.get("lang"), str) else "",
                          languages.DEFAULT)
        if not md.startswith("---\n"):
            md = "---\ntarget: %s\n---\n\n%s" % (L.code, md)
        try:
            doc = studio.htmlgen.render_document(md, colophon=False, asset_base=clips.URL,
                                                 docs=studio.store.doc_index(),
                                                 editor_preview=False,
                                                 in_deck=body.get("in_deck") is True)
        except Exception as e:           # a half-written card is not a server fault
            return self.send_json({"ok": False, "error": "%s: %s" % (type(e).__name__, e)}, 400)
        self.send_json({"ok": True, "html": doc["html"]})

    def _book_recording(self, b, body):
        """(the recording a book's clip door names, None), or (None, the
        refusal already sent): by its id (`n1`...), none named being the
        first, and only a file that is on this machine."""
        nid = body.get("narration") or ""
        if not isinstance(nid, str):
            self.send_json({"ok": False, "error": "narration is a recording's id"}, 400)
            return None, True
        recs = b.narrations
        rec = b.narration(nid) if nid else (recs[0] if recs else None)
        if rec is None:
            self.send_json({"ok": False, "error": "this book has no recording %s"
                            % (repr(nid) if nid else "at all")}, 400)
            return None, True
        if not rec["audio"] or not os.path.isfile(rec["audio"]):
            self.send_json({"ok": False, "error": "the recording %s is not on this machine"
                            % (rec["audio_rel"] or rec["id"])}, 400)
            return None, True
        return rec, None

    def _book_clip(self, what):
        """`<reader>/__clip/cut` and `__clip/peaks`: one of the book's own
        recordings, named by its id (`n1`...; none named is the first), cut
        into the tray or read as a waveform."""
        b = self._narration_book()
        if not b:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        body = self._json_body()
        rec, refused = self._book_recording(b, body)
        if refused:
            return None
        where = "/" + os.path.relpath(b.dir, ROOT).replace(os.sep, "/")
        return self._clip_from(what, rec["audio"], body, b.lang.code,
                               {"kind": "book", "book": where, "narration": rec["id"],
                                "url": where + "/reader/"})

    def _video_clip(self, what):
        """`/youtube/api/clip` and `/youtube/api/peaks`: the same two, out of a
        video's own film.  A YouTube video has no file here to cut."""
        body = self._json_body()
        vid = body.get("video")
        d = self._video_dir(vid if isinstance(vid, str) else "")
        if not d:
            return self.send_json({"ok": False, "error": "no such video"}, 404)
        film = bundle.film_at(d)
        if not film:
            return self.send_json({"ok": False,
                                   "error": "only a film on this machine can be cut"}, 400)
        try:
            with io.open(os.path.join(d, "video.json"), encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, ValueError):
            meta = {}
        lang = meta.get("language") if isinstance(meta.get("language"), str) else ""
        return self._clip_from(what, os.path.join(d, film), body, lang,
                               {"kind": "film", "video": vid,
                                "title": meta.get("title") if isinstance(meta.get("title"), str) else ""})

    def _clip_from(self, what, src, body, lang, source):
        """Cut [start, end] of `src` into the tray (201 with the record), or
        answer its waveform.  Without ffmpeg: 409 with `record: true`, which
        tells the page to record the clip in the browser instead."""
        try:
            start, end = clips.span(body.get("start"), body.get("end"))
        except clips.ClipError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        if not audiofile.have_ffmpeg():
            return self.send_json({"ok": False, "error": "ffmpeg is not installed",
                                   "record": True}, 409)
        if what == "peaks":
            # anything but a finite number (NaN, Infinity, 1e400 all parse)
            # draws the default
            n = clips.number(body.get("buckets", 400))
            n = 400 if n is None else n
            try:
                peaks = audiofile.peaks(src, start, end, max(1, min(4000, int(n))))
            except audiofile.AudioError as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
            return self.send_json({"ok": True, "peaks": peaks, "start": start, "end": end})

        def text(k):
            v = body.get(k)
            return v if isinstance(v, str) else ""
        if source.get("kind") == "film":
            source["url"] = ytpages.BASE + "/v/%s/#t=%d" % (source["video"], int(start))
        meta = {"lang": text("lang") or lang, "label": text("label"), "text": text("text"),
                "source": dict(source, start=start, end=end)}
        try:
            rec = clips.cut(src, start, end, text("hint") or text("label"), meta)
        except clips.ClipError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        self.send_json({"ok": True, "clip": rec}, 201)

    # ---- "estimate the rest" by the sound: the two doors, and what they share
    def _book_estimate(self):
        """`<reader>/__clip/estimate`: the pieces after the line in hand laid
        through the sound of one of the book's recordings -- the one
        `__clip/peaks` draws, found the same way.

            {narration, start, end, texts, kind}  ->  {ok, pieces: [{t0, t1, ...}], ...}"""
        b = self._narration_book()
        if not b:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        body = self._json_body()
        rec, refused = self._book_recording(b, body)
        if refused:
            return None
        return self._estimate(body, "span", src=rec["audio"])

    def _video_estimate(self):
        """`/youtube/api/estimate`: the same for a video's captions.  A film on
        this machine is read with ffmpeg, as its strip is; a YouTube video has
        only the picture of its sound a tab recorded (waveform.json), which
        the page sends as `wave` -- the slice it holds -- or which is read off
        the shelf when the page sent none."""
        body = self._json_body()
        vid = body.get("video")
        d = self._video_dir(vid if isinstance(vid, str) else "")
        if not d:
            return self.send_json({"ok": False, "error": "no such video"}, 404)
        film = bundle.film_at(d)
        if film:
            return self._estimate(body, "point", src=os.path.join(d, film))
        return self._estimate(body, "point", shelf=d)

    def _estimate(self, body, kind, src=None, shelf=None):
        """Read the picture of the sound of [start, end] -- from `src` with
        ffmpeg, or from a recorded waveform (the page's, else the one on the
        shelf at `shelf`) -- hand it and the texts to lib/wavealign.py, and
        answer the pieces with their times made absolute.

        Refused, in this order: what was asked (400), then what this machine
        cannot do (409) -- NumPy first, because it is the cheaper to ask and
        a request refused for it should not have decoded an hour first; then
        another estimate already running (409, at once: ESTIMATE_SLOTS)."""
        ask, why = estimate_request(body, kind)
        if why:
            return self.send_json({"ok": False, "error": why}, 400)
        engine, missing = load_wavealign()
        # WHERE IT RUNS (a0.8.8, lib/jobplace.py): here, or on the paired computer the person chose; without `values` it
        # is the recording that is read, which asks for ffmpeg too
        what, why = jobplace.decide("estimate", {} if src else {"values": []}, body)
        if what == "refused":
            return self.send_json({"ok": False, "error": why}, 409)
        if what in ("send", "ask") or (engine is None and syncjobs.switches()["send"]):          # lane D
            return self._lend_estimate(body, ask, why or missing, src, shelf)
        if engine is None:
            return self.send_json({"ok": False, "error": missing}, 409)
        start, end = ask["start"], ask["end"]
        if self._act and jobplace.here_said():
            activity.progress(self._act, stage=jobplace.here_said().strip())
        if not ESTIMATE_SLOTS.acquire(blocking=False):
            return self.send_json({"ok": False, "error": ESTIMATE_BUSY}, 409)
        try:
            times = None
            if src:
                if not audiofile.have_ffmpeg():
                    return self.send_json({"ok": False, "error":
                                           "there is no picture of the sound to estimate from: "
                                           "ffmpeg, which reads the recording, is not installed "
                                           "on this computer"}, 409)
                try:
                    values = audiofile.envelope(src, start, end, ESTIMATE_RATE)
                except audiofile.AudioError as e:
                    return self.send_json({"ok": False, "error": str(e)}, 400)
            else:
                wave = ask["wave"] or self._shelf_wave(shelf)
                if not wave:
                    return self.send_json({"ok": False, "error":
                                           "there is no picture of this video's sound yet: draw "
                                           "it first (“● draw the sound”, in the "
                                           "timings), then estimate by the sound"}, 409)
                values, times = wave_slice(wave, start, end)
                if not values:
                    # a picture is recorded once and whole ("● draw the
                    # sound" is gone once there is one), so the only way
                    # out left to offer is the other way of estimating
                    return self.send_json({"ok": False, "error": NO_WAVE_HERE}, 409)
            try:
                res = engine.estimate_pieces(values, end - start, ask["texts"], ask["kind"],
                                             sample_times=times)
            except ValueError as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
            except MemoryError:
                # the one failure that says what to do: a shorter stretch
                return self.send_json({"ok": False, "error":
                                       "this stretch is too long to estimate by the sound at "
                                       "once: estimate from a line nearer the end, or by the "
                                       "text"}, 409)
            except Exception as e:
                traceback.print_exc()
                return self.send_json({"ok": False, "error":
                                       "the estimate failed: %s" % e}, 500)
        finally:
            ESTIMATE_SLOTS.release()
        if len(res.get("pieces") or []) != len(ask["texts"]):
            return self.send_json({"ok": False, "error":
                                   "the estimate did not come back with one time for each "
                                   "piece"}, 500)
        return self.send_json(estimate_answer(res, start, end, ask["kind"]))

    def _lend_estimate(self, body, ask, why, src, shelf):
        """An estimate this computer cannot make, with "send" on (lane D): the
        picture of the sound read here when it can be (a recorded waveform, or
        the recording through ffmpeg), else the recording named by its place
        in the book or video, which the partner reads from its own copy."""
        start, end = ask["start"], ask["end"]
        args = {"kind": ask["kind"], "start": start, "end": end, "texts": ask["texts"],
                "values": None, "times": None, "rate": ESTIMATE_RATE}
        unit = None
        if src:
            if audiofile.have_ffmpeg():
                try:
                    args["values"] = audiofile.envelope(src, start, end, ESTIMATE_RATE)
                except audiofile.AudioError as e:
                    return self.send_json({"ok": False, "error": str(e)}, 400)
            else:
                d = self._book_dir() if ask["kind"] == "span" else os.path.dirname(src)
                unit = syncjobs.book_unit(d) if ask["kind"] == "span" else syncjobs.video_unit(d)
                if not unit:
                    return self.send_json({"ok": False, "error": why}, 409)
                args["inner"] = os.path.relpath(src, d).replace(os.sep, "/")
        else:
            wave = ask["wave"] or self._shelf_wave(shelf)
            if not wave:
                return self.send_json({"ok": False, "error": why}, 409)
            args["values"], args["times"] = wave_slice(wave, start, end)
            if not args["values"]:
                return self.send_json({"ok": False, "error": NO_WAVE_HERE}, 409)
        return self._lend("estimate", args, why, "Estimate by the sound", unit, body)

    def _lend(self, kind, args, why, title, unit, body):
        """A heavy action this computer cannot do, with "send heavy jobs to
        paired computers" on (lib/syncjobs.py, a0.7.0 lane D).  Asked with
        `send_to` (the page's "send to <partner>"), it becomes a job: 202 with
        the job, which the page follows at /__jobs/state.  Asked without, 409
        with the reason and `jobs.send`: the paired computers, and whether each
        can do it from what it last said (lib/jobs.js draws the buttons)."""
        to = body.get("send_to") if isinstance(body, dict) else None
        if isinstance(to, str) and to and to != jobplace.HERE:
            rec = syncjobs.ask(kind, args, title, unit=unit, prefer=to,
                               meta=dict(body.get("job_meta") if isinstance(body.get("job_meta"), dict) else {}, asked_at=self._pressed_on()))
            return self.send_json({"ok": True, "lent": True, "job": syncjobs.view(rec["id"])}, 202)
        return self.send_json({"ok": False, "error": why,
                               "jobs": {"kind": kind, "send": syncjobs.who_can(kind, args),
                                        "places": jobplace.places(kind, args, self._where() != network.SELF)}}, 409)

    def _pressed_on(self):
        """The page of this toolbox a press came from, as a path ("" where the browser does not say): where a job sent
        to a computer is chosen again."""
        at = urllib.parse.urlsplit(self.headers.get("Referer") or "")
        return at.path if at.netloc and at.netloc == (self.headers.get("Host") or "") else ""

    def _runs_here(self, kind, args, title, unit, body):
        """WHERE A HEAVY JOB RUNS (a0.8.8, lib/jobplace.py): True where the press asked for this computer (or no other
        could have done it), and the caller does the work; else it is answered here -- the job sent to the computer
        chosen (202), or the choices asked (409)."""
        what, why = jobplace.decide(kind, args, body)
        if what == "here":
            at = jobplace.here_said()
            if self._act and at:
                activity.progress(self._act, stage=at.strip())        # the list of tasks says which computer does it
            return True
        if what == "refused":
            self.send_json({"ok": False, "error": why}, 409)
        else:
            self._lend(kind, args, why, title, unit, body)
        return False

    def _jobs_page(self, method, path):
        """GET /__jobs/state?id= -> the job as its page follows it; POST
        /__jobs/cancel {id} takes it back.  Only a job asked here is named."""
        if path == "/__jobs/state":
            if method != "GET":
                return self._method_not_allowed()
            got = syncjobs.view((self.query.get("id") or [""])[0])
            if got is None:
                return self.send_json({"ok": False, "error": "no such job here"}, 404)
            return self.send_json(dict(got, ok=True))
        if method != "POST":
            return self._method_not_allowed()
        body = self._json_body()
        jid = body.get("id") if isinstance(body, dict) else None
        if not isinstance(jid, str) or syncjobs.view(jid) is None:
            return self.send_json({"ok": False, "error": "no such job here"}, 404)
        return self.send_json(syncjobs.cancel(jid))

    def _shelf_wave(self, d):
        """The waveform a tab recorded for a YouTube video, kept beside it
        (_video_waveform), as {rate, start, peaks} -- or None."""
        try:
            with io.open(os.path.join(d, "waveform.json"), encoding="utf-8") as f:
                w = json.load(f)
        except (OSError, ValueError, TypeError):
            return None
        rate = clips.number(w.get("rate")) if isinstance(w, dict) else None
        peaks = w.get("peaks") if isinstance(w, dict) else None
        if rate is None or not 1 <= rate <= 200 or not isinstance(peaks, list) or not peaks:
            return None
        return {"rate": rate, "start": 0.0, "peaks": peaks}

    # ---- the book reader's two writes
    def _books_post(self, path):
        p = path.rstrip("/")
        # A BOOK BEING MADE BY AN AGENT IS NOT EDITED FROM ITS READER.  The
        # pipeline's truth is annot/*.json and the .tex is assembled from it, so
        # an edit made here would be erased by the agent's next batch; the doors
        # that write the .tex say so, in words, and the reader (lib/making.js)
        # has already turned the pencil into "ask about this chunk"
        if p.endswith(making.LOCKED):
            locked = self._book_dir()
            if locked and making.is_making(locked):
                return self._making_locked()
        # ONE WRITER AT A TIME FOR EACH BOOK (TO-DO §3.10): every door below
        # that writes the book holds its lock (lib/pathlock.py) for the whole
        # request, so two tabs or two devices editing it at once are taken one
        # after the other and neither edit is lost.  Re-entered once, with the
        # lock held; the doors that only read, cut a clip or start a job are
        # not held.
        if not getattr(self, "_book_held", False) and any(
                w in p for w in BOOK_WRITES):
            book = self._book_dir()
            if book:
                self._book_held = True
                try:
                    with pathlock.held(book):
                        return self._books_post(path)
                finally:
                    self._book_held = False
        if p.endswith("__save/review-corrections.json"):
            return self._save()
        if p.endswith("__save/subtimes.json"):
            return self._subtimes()
        if p.endswith("__narration/transcript"):
            return self._narration_transcript()
        if p.endswith("__narration/align"):
            return self._narration_align()
        if p.endswith("__narration/restore"):
            return self._narration_restore()
        if p.endswith("__narration/spread"):
            return self._narration_spread()
        if p.endswith("__narration/region"):
            return self._narration_region()
        if p.endswith("__narration/remove"):
            return self._narration_remove()
        if p.endswith("__reading/free"):
            return self._book_reading("free")
        if p.endswith("__reading/fold"):
            return self._book_reading("fold")
        if p.endswith("__struct/section"):
            return self._book_structure("section")
        if p.endswith("__struct/chapter"):
            return self._book_structure("chapter")
        if p.endswith("__edit/chunk"):
            return self._book_edit_chunk()
        if p.endswith("__region/prompt"):
            return self._book_region("prompt")
        if p.endswith("__region/apply"):
            return self._book_region("apply")
        if p.endswith("__edit/meta"):
            return self._book_edit_meta()
        if p.endswith("__divide/chunk"):
            return self._book_divide_chunk()
        if p.endswith("__clip/cut"):
            return self._book_clip("cut")
        if p.endswith("__clip/peaks"):
            return self._book_clip("peaks")
        if p.endswith("__clip/estimate"):
            return self._book_estimate()
        if p.endswith("__variety"):
            # THE VARIETY THE BOOK IS WRITTEN IN, changed from its dictionary panel
            book = self._book_dir()
            if not book:
                return self.send_json({"ok": False, "error": "no book here"}, 404)
            try:
                b = booklib.Book(book)
                body = self._json_body()
                got = (set_variety(os.path.join(book, "book.json"), b.lang.code, body.get("variety"))
                       if "variety" in body else (b.variety or ""))
            except (ValueError, KeyError, OSError) as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
            return self.send_json(self._variety_changed(book, b, body, got))
        if "/__glossjob/" in p:
            return self._glossjob_book(p.rsplit("/", 1)[1])
        if "/__review/" in p:
            book = self._book_dir()
            if not book:
                return self.send_json({"ok": False, "error": "no book here"}, 404)
            return self._review("book", book, p.rsplit("/", 1)[1])
        if p.endswith("__glossdoubt"):
            book = self._book_dir()
            if not book:
                return self.send_json({"ok": False, "error": "no book here"}, 404)
            return self._glossdoubt("book", book)
        if p.endswith("__choose"):
            book = self._book_dir()
            if not book:
                return self.send_json({"ok": False, "error": "no book here"}, 404)
            b = booklib.Book(book)
            return self._choose(b.lang.code, b.gloss_lang.code, b.variety, "book")
        if p.endswith("__lookup"):
            book = self._book_dir()
            if not book:
                return self.send_json({"ok": False, "error": "no book here"}, 404)
            b = booklib.Book(book)
            return self._lookup(b.lang.code, None, b.gloss_lang.code, b.variety)
        if p.endswith("__words/propose"):
            book = self._book_dir()
            if not book:
                return self.send_json({"ok": False, "error": "no book here"}, 404)
            return self._words_propose(booklib.Book(book).lang.code)
        self.send_json({"ok": False, "error": "nothing to POST here"}, 404)

    def _book_dir(self):
        """The book this request belongs to: the nearest ancestor of the
        request path holding a book.json, which is how the rest of the
        project finds a book too."""
        p = self.translate_path(self.path.split("?")[0])
        d = p if os.path.isdir(p) else os.path.dirname(p)
        # within the tree, or within the shelf it was sent from when that is kept elsewhere (served_from)
        top = ROOT if d.startswith(ROOT) else os.path.abspath(books_shelf())
        while d.startswith(top):
            if os.path.isfile(os.path.join(d, "book.json")):
                return d
            up = os.path.dirname(d)
            if up == d:
                break
            d = up
        return None

    def _save(self):
        book = self._book_dir()
        if not book:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        try:
            json.loads(self._raw.decode("utf-8"))
        except Exception:
            return self.send_json({"ok": False, "error": "not JSON"}, 400)
        with open(os.path.join(book, "review-corrections.json"), "wb") as f:
            f.write(self._raw)
        self.send_json({"ok": True})

    # ---- authoring: the bundle out and back, the empty draft, one edited chunk
    # The four modules under lib/ do the work and know nothing about HTTP;
    # what lives here is the mapping from a request to one of their calls and
    # from their refusals to a status code.  Their exceptions are the error
    # messages: they were written to be read by whoever pressed the button.
    def _send_bundle(self, path, name):
        # Content-Disposition is what makes the browser save it rather than
        # try to display a zip; the name is the book's folder or a video's
        # id, in any script: savename sends it with an ASCII twin (§8.20)
        # and takes out a quote that would end the header value early.
        # `path` is the bundle written to a file in .tmp/ (_bundle_file):
        # sent from there in pieces and deleted, never held whole (3.9) --
        # a book with its recording, a video with its film, are hundreds of
        # megabytes
        # THE FILE IS GONE BEFORE THE LAST BYTE IS: nothing is left to do once the answer is written, so the
        # Working… entry closes the moment the browser has it (tests/smart/fn/core-activity.py reads the list right then)
        try:
            if os.path.getsize(path) <= 1 << 20:
                # a megabyte or less goes in one write, as it always did (and uncounted on the Working… list)
                with open(path, "rb") as f:
                    data = f.read()
                _unlink_quietly(path)
                self.send_bytes(data, "application/zip", extra={"Content-Disposition": savename.disposition(name)})
            else:
                self._send_file(path, "application/zip", name, unlink=True)
        finally:
            _unlink_quietly(path)

    @staticmethod
    def _bundle_file():
        """A file in .tmp/ for one bundle to be written into (lib/scratch.py)."""
        fd, path = scratch.mkstemp(prefix="parseh-bundle-", suffix=".zip")
        os.close(fd)
        return path

    def _book_download(self):
        """The reading edition as one zip, in one of three shapes.

        ?audio= says how much of the narration comes with it: `text` none of
        it and nothing left pointing at one, `linked` everything but the
        recording (put audio/ back and the book is whole), `full` all of it.
        A book with no narration gives the same bytes whichever is asked
        for.  An unknown value is a refusal rather than a guess: a bundle
        that quietly carried more or less than was meant is the one mistake
        here somebody could lose a recording to.
        """
        book = self._book_dir()
        if not book:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        mode = (self.query.get("audio", [""])[0] or "").strip().lower()
        to = self._bundle_file()
        try:
            data, name = (bundle.pack_book(book, audio=mode, to=to) if mode
                          else bundle.pack_book(book, to=to))
        except (bundle.BundleError, TypeError, ValueError) as e:
            os.unlink(to)
            return self.send_json({"ok": False, "error": str(e)}, 400)
        except BaseException:
            os.unlink(to)
            raise
        self._send_bundle(data, name)

    def _shelf_backup(self, kind):
        """A whole shelf as one zip: the Backup button, for books or videos.

        Streamed off a temporary file rather than answered from memory: a
        shelf may hold large bundles, and the file is gone again before this
        returns whatever happens."""
        try:
            path, name = shelf.pack(kind)
        except shelf.ShelfError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        try:
            self.send_file(path, download_name=name)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass

    def _shelf_restore(self, kind):
        """A backup put back.  ?replace=1 overwrites what is already here;
        without it such a one is kept and named in the answer, so a restore
        never quietly eats work that is newer than the backup."""
        body = self._spool or self._raw
        if not body:
            return self.send_json({"ok": False, "error": "nothing to restore: send "
                                   "the backup zip as the body"}, 400)
        replace = (self.query.get("replace", ["0"])[0] or "") in ("1", "true", "yes")
        try:
            out = shelf.restore(kind, body, replace=replace, mark=readerpass.mark())
        except shelf.ShelfError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        finally:
            readerpass.soon()
        for d in out.pop("dirs", []):
            notes_came_back(os.path.join(ROOT, d))
        # the shelf page is a file this writes: once at the end, not once a
        # book, or a restore of forty would rebuild it forty times
        if kind == "book" and out["restored"]:
            out["library"] = self._write_library()
        self.send_json(dict(out, ok=True), 201)

    def _add_door(self, method, path):
        """The add flows' pages and doors (lib/appadd.py): 404 with the app mode off."""
        if not appmode.on():
            return self._not_found()
        q = lambda k: (self.query.get(k) or [""])[0]
        if not path.startswith("/__add/"):
            if method != "GET":
                return self._method_not_allowed()
            if not path.endswith("/"):
                return self._redirect(path + "/")
            return self.send_html(appadd.page(path))
        sub = path[len("/__add/"):]
        try:
            if sub.startswith("file/"):
                token = sub[len("file/"):]
                if method == "GET":
                    return self.send_json(dict(appadd.held(token), ok=True))
                if method == "DELETE":
                    return self.send_json({"ok": True, "removed": appadd.drop(token)})
                return self._method_not_allowed()
            if sub.startswith("look/") and method == "GET":
                return self.send_json(appadd.look(sub[len("look/"):], q("for")))
            if sub == "install" and method == "POST":
                body = self._json_body()
                return self.send_json(dict(appadd.install(str(body.get("token") or ""),
                                                          str(body.get("choice") or ""),
                                                          body.get("scheduling", True) is not False), ok=True))
            if sub.startswith("task/") and method == "GET":
                t = appadd.task(sub[len("task/"):])
                if t is None:
                    return self.send_json({"ok": False, "state": "gone", "error": "no such work"}, 404)
                return self.send_json(dict(t, ok=True))
            if sub == "book" and method == "GET":
                return self.send_json(appadd.book_facts(q("book")))
            if sub == "video" and method == "GET":
                return self.send_json(appadd.video_here(q("video")))
            if sub == "languages" and method == "GET":
                return self.send_json(appadd.languages_list())
            if sub == "exercises" and method == "GET":
                return self.send_json(appadd.exercises_of(q("doc")))
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        return self._not_found()

    def _bundle_upload(self, want):
        """A bundle posted back, for the door that asked for it.

        `want` is the kind that door deals in: a video bundle dropped on the
        book library is a slip worth naming, not something to install quietly
        somewhere the user is not looking.
        """
        replace = (self.query.get("replace", ["0"])[0] or "") in ("1", "true", "yes")
        # the bytes, or the file they were spooled into: lib/bundle.py reads
        # either, and a film-sized bundle is never held in memory
        body = self._spool or self._raw
        try:
            what = bundle.inspect(body)
            if what.get("kind") != want:
                return self.send_json(
                    {"ok": False, "error": "that is a %s bundle; this is where a %s "
                                           "goes" % (what.get("kind"), want)}, 400)
            r = bundle.install(body, replace=replace, mark=readerpass.mark())
            readerpass.soon()
            if r.get("ok") and r.get("dir"):
                notes_came_back(os.path.join(ROOT, r["dir"]))
            # A BOOK IS ON THE SHELF THE MOMENT IT IS INSTALLED.  The library
            # page is a file make_index writes, so until it is written again
            # the book is on disk and on no page -- which is what "it does
            # not appear" was.  Written here, the book is among the others
            # the next time the list is loaded, grey like any book nobody has
            # built yet, and its own card's `build` button builds it: one way
            # to build a book instead of two.
            if r.get("ok") and r.get("kind") == "book":
                r["library"] = self._write_library()
            return self.send_json(r)
        except bundle.Exists as e:
            # the one refusal a page answers with a "replace it" checkbox
            return self.send_json({"ok": False, "exists": True, "error": str(e)}, 409)
        except bundle.BundleError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)

    def _book_empty(self):
        """A book with the text in it and every gloss blank, to author by hand."""
        body = self._json_body()
        try:
            r = draft.book_from_text(
                body.get("text") or "", body.get("lang") or "",
                body.get("title") or "", gloss=body.get("gloss") or "",
                slug=(body.get("slug") or None),
                author=body.get("author") or "",
                title_latin=body.get("title_latin") or "",
                title_en=body.get("title_en") or "",
                author_latin=body.get("author_latin") or "",
                year=body.get("year") or "", blurb=body.get("blurb") or "",
                into=booklib.BOOKS_DIR,
                how=chunk_way(body), variety=body.get("variety") or "")
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        # a book is nothing to the reader until tex2html has written one, and
        # nothing to the library page until make_index has written its card
        r["reader"] = self._rebuild_reader(r["dir"])
        r["library"] = self._write_library()
        self.send_json(dict(r, ok=True))

    def _book_append(self, book):
        """More text onto the end of a book that is already here.

        Everything `__empty` does except decide what the book IS: the
        language, the gloss language and the title are the book's already,
        so this asks for the text, where to put it and how to cut it, and
        nothing else.  `chapter` is `new` (its own \\chapopen and its own
        \\input line) or `last` (more paragraphs of the last chapter,
        numbered on from what is there).

        Nothing already written is touched: the old chapters are read only to
        be numbered from.  The reader is rebuilt because the .tex has grown
        and the page must not be behind it, and the PDF is stale for the same
        reason it is after a divide.
        """
        # pasted, or SENT as a file the way the first original of a book an agent makes is (a PDF's
        # pages in the query): lib/sourcetext.py recovers it, the agent's own recovery
        source, options = self._sent_text()
        try:
            text = source["text"] or "" if "text" in source else making.recovered_text(
                source, booklib.Book(book).language, options.get("pages"))
            r = draft.add_to_book(book, text, how=chunk_way(options),
                                  chapter=options.get("chapter") or "new")
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        except OSError as e:
            return self.send_json({"ok": False, "error": "the book's own files "
                                   "could not all be written (%s)" % e}, 400)
        r["reader"] = self._rebuild_reader(book)
        # the card counts the chapters and the subparagraphs the reader has
        r["library"] = self._write_library()
        r["pdf_stale"] = True
        self.send_json(dict(r, ok=True))

    def _rebuild_reader(self, book):
        """Regenerate reader/index.html so the page and the .tex agree.

        A subprocess, not an import: tex2html is a script with a main() built
        round argparse, and a book that makes it raise must fail this one
        request rather than the server.  It takes a tenth of a second even on
        the whole Persian book, so an edit can afford to wait for it and the
        file on disk is never behind what the reader is showing.
        """
        try:
            r = inproc.run_python(os.path.join(LIB, "tex2html.py"), ["--book", book],
                                  text=True, timeout=120)
        except (OSError, subprocess.SubprocessError) as e:
            return {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
        return {"ok": r.returncode == 0,
                "error": (r.stderr or r.stdout or "").strip()[-400:]
                         if r.returncode else ""}

    def _write_library(self):
        """Rewrite books/index.html, the library page -> {"ok", "error"}.

        After whatever puts a book on the shelf or changes what its card says
        -- a book started empty, text added to one -- and when the page has
        never been written at all: the card is then there the next time the
        page opens, and not after a build nobody was told to run.  A
        subprocess, as the reader's rebuild is, so a book that makes it raise
        fails this one step and not the request.
        """
        return books_page_write("a door")

    def _offline_manifest(self, path):
        """WHAT A THING IS MADE OF, as addresses (lib/offline.py, §19.3).

        One answer per thing -- a book here, a video and a deck below -- so
        that a phone can keep exactly what it needs and know, by the version,
        when what it holds is older than the computer's.  Three lists: the
        small parts (the page, the text, the pictures), which the worker
        renews behind every answer; the heavy ones (a recording, a film),
        picked one by one when the thing is kept (the owner's choice,
        2026-09-22); and the groups, which are one tick apiece -- today, the
        notes written beside this book, their pictures with them and their
        marks (2026-09-23).
        """
        rel = path.rstrip("/")[: -len("/__offline")]
        # asked at the book (/books/<…>/__offline) or at its reader, which is
        # the page a phone is on when it presses Keep (lib/keep.js)
        if rel.endswith("/reader"):
            rel = rel[: -len("/reader")]
        book = book_dir(rel)
        if not book:
            return self._not_found("no book here")
        base = rel if rel.endswith("/") else rel + "/"
        rec = offline.book(book, base, notes_to_keep(book), STUDIO_BASE)
        if rec is None:
            return self.send_json({"ok": False,
                                   "error": "this book has no reader built yet: a phone cannot "
                                            "build one"}, 409)
        rec["ok"] = True
        # WHAT EVERY PAGE OF THE APP NEEDS, and nothing else.  What a kept
        # NOTE leans on -- the studio's sheet, its faces, MathJax -- stays
        # inside rec["notes"]["shared"], where the sheet fetches it only if
        # the notes row is ticked: merged in here it would be four megabytes
        # fetched on a first keep by somebody who wanted the text of a book
        # and was told it cost a few hundred kB.
        rec["shared"] = offline.shared()
        rec.update(offline.totals(rec))
        return self.send_json(rec)

    def _book_reading(self, what):
        """What somebody has decided about the text itself: reading.json.

        Two decisions, both about paragraphs and both kept with the book
        (lib/reading.py).  `free` takes a paragraph out of the source check --
        the reader's own way of saying an edit is meant -- and `fold` folds a
        run of them away, so the text is not shown and reading walks past it.

        A paragraph is named the way the page names it, <chapter>:<paragraph>,
        which is the data-p the build wrote on every .para.  The reader is
        rebuilt afterwards, so the next open has the decision in it.
        """
        book = self._book_dir()
        if not book:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        body = self._json_body()
        on = bool(body.get("on", True))
        try:
            if what == "free":
                k = reading.split(str(body.get("para") or ""))
                if not k:
                    return self.send_json({"ok": False, "error": "which paragraph? "
                                           "<chapter>:<paragraph>"}, 400)
                doc = reading.set_free(book, k[0], k[1], on)
            else:
                first = str(body.get("from") or "")
                last = str(body.get("to") or first)
                doc = reading.collapse(book, first, last, on)
        except (ValueError, OSError) as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        return self.send_json({"ok": True, "reading": doc,
                               "reader": self._rebuild_reader(book)})

    def _book_structure(self, what):
        r"""A chapter's name, and the sections inside it (lib/structure.py).

        Both are written into the book's OWN .tex -- \chapname after
        \chapopen, \secmark on its own line between two paragraphs -- and not
        into a sidecar beside it.  That is what makes them travel: bundle.py
        carries every .tex by a rule that is already there, while a new JSON
        file would have to be named in bundle.SHAPE or be dropped on the way
        out and again on the way in.  A book downloaded and brought back keeps
        its sections.

        A section is named by the paragraph it opens at,
        <chapter>:<paragraph> -- the data-p the build wrote on every .para,
        and the same name reading.json uses.  `on` false takes it away.

        NOTHING IS RENUMBERED.  structure.py re-reads the file after every
        write and refuses unless every paragraph number, every subparagraph
        label and every chunk came back exactly as it was.

        The reader is rebuilt afterwards, so the next open has it in.
        """
        book = self._book_dir()
        if not book:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        body = self._json_body()
        title = body.get("title") or ""
        try:
            if what == "chapter":
                ch = body.get("chapter")
                if ch is None or not str(ch).strip():
                    return self.send_json({"ok": False, "error":
                                           "which chapter?"}, 400)
                done = structure.set_chapter_name(book, int(ch), title)
            else:
                k = reading.split(str(body.get("para") or ""))
                if not k:
                    return self.send_json({"ok": False, "error": "which paragraph? "
                                           "<chapter>:<paragraph>"}, 400)
                done = structure.set_section(book, k[0], k[1], title,
                                             bool(body.get("on", True)))
        except (structure.Refused, ValueError, OSError) as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        return self.send_json({"ok": True, "what": what, "done": done,
                               "structure": structure.read(book),
                               "reader": self._rebuild_reader(book)})

    def _book_edit_chunk(self):
        """One chunk of one chapter, rewritten where the author can see it.

        The page addresses a chunk by the number the reader gave it, which is
        book-wide (data-c); the chapter files each hold a run of those, so
        book_chapters says which file owns it and what to subtract.
        """
        book = self._book_dir()
        if not book:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        body = self._json_body()
        index, fields = body.get("index"), body.get("fields")
        if not isinstance(index, int) or index < 0:
            return self.send_json({"ok": False, "error": "index must be the chunk's "
                                                         "number in the reader"}, 400)
        if not isinstance(fields, dict) or not fields:
            return self.send_json({"ok": False, "error": "nothing to change"}, 400)
        try:
            here = self._chapter_owning(book, index)
            if not isinstance(here, dict):
                return self.send_json(here[0], here[1])
            r = texwrite.edit_chunk(here["path"], index - here["first"], fields)
        except texwrite.Refused as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        r["file"] = here["file"]
        r["index"] = index                      # answer in the page's own numbering
        r["reader"] = self._rebuild_reader(book)
        # the PDF is built by LaTeX and nothing here can do that
        r["pdf_stale"] = bool(r.get("changed"))
        self.send_json(dict(r, ok=True))

    def _book_edit_meta(self):
        """The book's own title, author, year, blurb -- not a chunk, book.json
        itself (and main.tex's title page, bookmeta.edit_meta's own concern
        to keep in step).  The reader is rebuilt the same way a chunk edit
        rebuilds it, so the tab title and the contents panel pick up the new
        title at once; the PDF is stale until the next ./build.sh, same as a
        chunk edit leaves it."""
        book = self._book_dir()
        if not book:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        body = self._json_body()
        fields = body.get("fields")
        try:
            meta = bookmeta.edit_meta(book, fields)
        except (bookmeta.Refused, ValueError) as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        reader = self._rebuild_reader(book)
        self.send_json({"ok": True, "meta": meta, "reader": reader,
                        "pdf_stale": bool(set(fields) & set(bookmeta.MAINTEX_MACRO))})

    def _chapter_owning(self, book, index):
        """The chapter file that owns a book-wide chunk number, or the answer
        to send instead.  The page addresses a chunk by the number the reader
        gave it (data-c), which runs across the whole book; the chapter files
        each hold a run of those, and book_chapters says which owns which."""
        chapters = texwrite.book_chapters(book)
        # a chapter file holding no chunks at all -- a book still being
        # written, a chapter of nothing but scaffolding -- has first and
        # last None, and it owns no number the reader could send
        numbered = [c for c in chapters if c["first"] is not None]
        here = next((c for c in numbered
                     if c["first"] <= index <= c["last"]), None)
        if here is None:
            last = numbered[-1]["last"] if numbered else -1
            return ({"ok": False, "error": "no chunk %d in this book (it has %d)"
                     % (index, last + 1)}, 404)
        return here

    @staticmethod
    def _still_says(chunks, i, want, which):
        """Whether the page is looking at the chunk it says it is.

        Dividing renumbers every chunk after it, so a page left open across
        one addresses the wrong chunk with a number that is still in range --
        and the edit would be made, correctly, to the wrong text.  The page
        sends the text it is showing and this compares it; nothing else in the
        request can tell a stale number from a fresh one.
        """
        if want is None:
            return None
        got = chunks[i].get("fa") if 0 <= i < len(chunks) else None
        if got == want:
            return None
        return ("the page is showing the %s chunk as %r and the file has %r -- "
                "reload the reader before dividing: somebody has changed the "
                "book underneath it" % (which, want, got))

    def _book_divide_chunk(self):
        """Where a chunk ends, moved: two joined into one, or one cut in two.

        Three actions on one route.  `preview` works out every place the chunk
        divides and what joining it to the next one would give, and writes
        nothing; `split` and `merge` are what comes back after somebody has
        looked at that and typed over it.  Both of those renumber every chunk
        after them, so the reader is rebuilt and the page reloads -- the
        per-chunk repaint cannot be right after a count has changed.
        """
        book = self._book_dir()
        if not book:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        body = self._json_body()
        action, index = body.get("action"), body.get("index")
        if action not in ("preview", "split", "merge"):
            return self.send_json({"ok": False, "error": "action must be "
                                   "preview, split or merge"}, 400)
        if not isinstance(index, int) or isinstance(index, bool) or index < 0:
            return self.send_json({"ok": False, "error": "index must be the "
                                   "chunk's number in the reader"}, 400)
        try:
            here = self._chapter_owning(book, index)
            if not isinstance(here, dict):
                return self.send_json(here[0], here[1])
            local = index - here["first"]
            if action == "preview":
                r = texwrite.divide_preview(here["path"], local)
            else:
                chunks = texwrite.read_chunks(here["path"])
                stale = self._still_says(chunks, local, body.get("expect"), "first")
                if not stale and action == "merge":
                    stale = self._still_says(chunks, local + 1,
                                             body.get("expect_next"), "second")
                if stale:
                    return self.send_json({"ok": False, "error": stale}, 409)
                if action == "split":
                    r = texwrite.split_chunk(here["path"], local,
                                             body.get("first") or {},
                                             body.get("second") or {})
                else:
                    r = texwrite.merge_chunks(here["path"], local,
                                              body.get("fields"))
        except texwrite.Refused as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        except (OSError, ValueError) as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        r["file"] = here["file"]
        r["index"] = index                      # answer in the page's numbering
        if action != "preview":
            r["reader"] = self._rebuild_reader(book)
            r["pdf_stale"] = True
        self.send_json(dict(r, ok=True))

    @staticmethod
    def _region_flags(body, names):
        """The region routes' true-or-false fields, each false when left out
        -> (flags, None) or (None, the sentence to refuse with)."""
        flags = {}
        for k in names:
            v = body.get(k, False)
            if not isinstance(v, bool):
                return None, "%s is true or false" % k
            flags[k] = v
        return flags, None

    def _prompt_options(self):
        """The options of a prompt, for ?surface=<surface>&lang=<code>: the ones that apply
        there, each with its words, its default and what stands now.  With ?book=<its address,
        /books/persian/mini-fa> or ?video=<its id> what that book's or video's own record says
        of the scheme of its transliteration is what stands (`fact`: true)."""
        q = lambda key: (self.query.get(key) or [""])[0]
        surface = q("surface")
        if surface not in promptkit.SURFACES:
            return self.send_json({"ok": False, "error": "%r is not a place a prompt is handed out from"
                                   % surface}, 400)
        L = languages.LANGS.get(q("lang"))
        if L is None:
            return self.send_json({"ok": False, "error": "%r is not a language of Parseh" % q("lang")}, 400)
        # NO FACTS WITHOUT A RECORD: the page that asks for a book or a video that is not made yet
        # (the add page) has nothing a prompt could mix with, and a record that will not read says
        # nothing of the scheme
        facts = None
        try:
            if q("book"):
                where = book_dir(q("book") if q("book").startswith("/books/") else "/books/" + q("book").strip("/"))
                if where:
                    facts = {"translit": booklib.Book(where).meta.get("translit")}
            elif q("video"):
                where = video_dir(q("video"))
                if where:
                    facts = {"translit": annwrite._meta(where).get("translit")}
        except (OSError, ValueError):
            facts = None
        self.send_json({"ok": True, "options": promptkit.describe(surface, L, None, facts)})

    def _book_region(self, what):
        """Part of a book glossed by an LLM (lib/glossregion.py): `prompt`
        is what the page copies for the chatbot, `apply` the chatbot's
        answer pasted back.

        The region is named in the page's own numbering, the book-wide chunk
        numbers __edit/chunk takes (first, last, inclusive), and answered in
        it.  What the answer may change is decided in glossregion from the
        chapter files as they are when it lands, never from anything the page
        says; each chunk goes in through texwrite.edit_chunk, the door the
        chunk sheet uses, and the reader is built again ONCE after them all
        -- an apply that wrote nothing (every chunk kept or dropped, or a
        re-gloss waiting to be confirmed) leaves it alone.
        """
        book = self._book_dir()
        if not book:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        body = self._json_body()
        first, last = body.get("first"), body.get("last")
        for name, v in (("first", first), ("last", last)):
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                return self.send_json({"ok": False, "error": "%s must be a chunk's "
                                       "number in the reader" % name}, 400)
        flags, bad = self._region_flags(
            body, ("regloss", "perfield") + (("confirm",) if what == "apply" else ()))
        if bad:
            return self.send_json({"ok": False, "error": bad}, 400)
        answer = body.get("answer")
        if what == "apply" and (not isinstance(answer, str) or not answer.strip()):
            return self.send_json({"ok": False, "error": "answer must be the LLM's "
                                   "reply, pasted as it came"}, 400)
        try:
            if what == "prompt":
                r = glossregion.book_prompt(book, first, last, prompt=body.get("prompt"),
                                            translit=body.get("translit"), marks=body.get("marks"), **flags)
            else:
                before = self._gloss_region_now("book", book, first, last)
                r = glossregion.book_apply(book, first, last, answer,
                                           marks=body.get("marks"), **flags)
                if r.get("wrote"):
                    self._gloss_record_llm("book", book, first, last, before)
        except glossregion.NotFound as e:
            return self.send_json({"ok": False, "error": str(e)}, 404)
        except (glossregion.Refused, texwrite.Refused) as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        if what == "apply" and r.get("wrote"):
            r["reader"] = self._rebuild_reader(book)
            # the PDF is built by LaTeX and nothing here can do that
            r["pdf_stale"] = True
        self.send_json(dict(r, ok=True))

    def _video_dir(self, vid):
        """The directory of a video by its id, or None (video_dir)."""
        return video_dir(vid)

    def _video_download(self, vid):
        """The video and its glossed transcript as one zip.

        ?media= says whether the film comes with it, for a video that IS a
        file on this machine: `full` (the default, and what the button asks
        for) carries it, `text` leaves it behind.  A video on YouTube has no
        film here and the choice does not arise.
        """
        d = self._video_dir(vid)
        if not d:
            return self.send_json({"ok": False, "error": "no such video"}, 404)
        want = (self.query.get("media") or self.query.get("audio") or [""])[0] or None
        to = self._bundle_file()
        try:
            data, name = bundle.pack_video(d, want, to=to)
        except bundle.BundleError as e:
            os.unlink(to)
            return self.send_json({"ok": False, "error": str(e)}, 400)
        except OSError as e:
            os.unlink(to)
            # a film the process cannot read -- permissions, a dangling link,
            # a disk that went away -- is a sentence about that film, not a
            # traceback out of the download button
            return self.send_json({"ok": False, "error": "this video's own files "
                                   "could not all be read (%s)" % e}, 400)
        self._send_bundle(data, name)

    def _language_doubt(self, body, text):
        """a0.7.3 (P2.3): True when the answer was sent -- 409, the transcript looks like another language than the
        one chosen, and the page asks which it is (ytpages.language_doubt).  A language that is not one is left to
        the door's own refusal."""
        try:
            L = ytpages.posted_lang(body.get("lang"))
        except KeyError:
            return False
        doubt = ytpages.language_doubt(body, text, L)
        if doubt:
            self.send_json(doubt, 409)
            return True
        return False

    def _video_empty(self):
        """A video whose captions are chunked and whose glosses are all blank."""
        body = self._json_body()
        if self._language_doubt(body, ytpages.as_transcript(body.get("transcript") or "")):
            return None
        # THE TITLE AND THE CHANNEL, FETCHED AS THE LLM ROAD FETCHES THEM (YouTube's oEmbed, 7.6), where the
        # person typed not both; what they typed wins.  No answer is said, and the video is made all the same.
        said = {"title": (body.get("title") or "").strip(), "channel": (body.get("channel") or "").strip()}
        vid = ytpages.video_id(body.get("video") or "") or ytpages.video_id(body.get("url") or "")
        fetched, unfetched = {}, ""
        if vid and not (said["title"] and said["channel"]):
            fetched, unfetched = ytpages.oembed_why(vid)
        try:
            r = draft.video_from_transcript(
                # The add page invites a .srt or .vtt to be pasted whole, and
                # all FOUR of its doors must honour that.  as_transcript's own
                # docstring says "all three of its buttons" -- prepare, add and
                # local translated it and this one passed the text straight
                # through, so the same subtitle file that made a video one way
                # was told "no captions found -- paste the transcript as
                # YouTube shows it" the other.  This is the fourth.
                ytpages.as_transcript(body.get("transcript") or ""),
                body.get("lang") or "",
                gloss=body.get("gloss") or "",
                video_id=(body.get("video") or body.get("url") or None),
                url=body.get("url") or "", title=said["title"] or fetched.get("title") or "",
                title_native=body.get("title_native") or "",
                channel=said["channel"] or fetched.get("channel") or "",
                level=body.get("level") or "beginner",
                blurb=body.get("blurb") or "", into=ytpages.VIDEOS,
                how=chunk_way(body), variety=body.get("variety") or "",
                channel_url=fetched.get("channel_url") or "")
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        r["fetch_note"] = ytpages.FETCH_SAID.get(unfetched, "")
        self.send_json(dict(r, ok=True, **self._adopt_wave(body, r["dir"])))

    def _adopt_wave(self, body, video_dir):
        """A video was just made: the waveform its transcription held for it
        (`wave` is the job's token) is moved in beside it -> what to add to
        the answer, {} when the request named none.  A token that is not one,
        or a job that held nothing, is ignored: the video is made either way
        and the player can still draw the sound."""
        out = {}
        if "wave" in body:
            out["waveform"] = wavefile.adopt(body.get("wave"), video_dir) or {"kept": False}
        if "wordtimes" in body:
            out["wordtimes"] = wordtimes.adopt(body.get("wordtimes"), video_dir,
                                                 body.get("transcript") or "",
                                                 body.get("lang") or "")
        return out

    def _video_local(self):
        """A video that is a FILE ON THIS MACHINE, drafted from its subtitles.

        The same road as `Start it empty` and the same result -- captions cut
        into chunks with every gloss blank -- with the film put beside them.
        The transcript may be the panel YouTube shows or a .srt/.vtt subtitle
        file, which is translated into the first so that everything
        downstream still reads one format.
        """
        body = self._json_body()
        taken = [name for _f, name, _p in ytpages.video_dirs()]
        try:
            ytpages.one_source(body)
            path, _ext, vid = ytpages.local_target(body, taken)
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        text = body.get("transcript") or ""
        if ytpages.looks_like_subtitles(text):
            text = ytpages.subtitles_to_transcript(text)
            if not text.strip():
                return self.send_json({"ok": False, "error": "that subtitle file "
                                       "holds no cues this could read"}, 400)
        if self._language_doubt(body, text):
            return None
        seed = (body.get("title") or "").strip() or \
            os.path.splitext(os.path.basename(path))[0]
        try:
            r = draft.video_from_transcript(
                text, body.get("lang") or "", gloss=body.get("gloss") or "",
                video_id=vid, url="", title=(body.get("title") or "").strip() or seed,
                title_native=body.get("title_native") or "",
                channel=(body.get("channel") or "").strip() or "on this machine",
                level=body.get("level") or "beginner",
                blurb=body.get("blurb") or "", into=ytpages.VIDEOS,
                how=chunk_way(body), variety=body.get("variety") or "")
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        try:
            got = ytpages.attach_film(r["dir"], path)
        except (ValueError, OSError) as e:
            shutil.rmtree(r["dir"], ignore_errors=True)
            return self.send_json({"ok": False, "error": "the film could not be put "
                                   "beside the transcript (%s)" % e}, 400)
        # the video is on the shelf: what its transcription held is put beside it
        adopted = self._adopt_wave(body, r["dir"])
        return self.send_json(dict(r, ok=True, id=vid,
                                   where=ytpages.BASE + "/v/%s/" % vid, **got, **adopted))

    def _video_times(self):
        """Where some captions of an added video start.

        The one door that moves a start after a video is on the shelf.  It
        writes annotations.json, transcript.txt and the batches together --
        captimes says why that is allowed where an editor of the TEXT is not
        -- and refuses, in the checker's own words, anything that would
        leave the video in a state the checker would not pass.

        Nothing to rebuild, as for the other video writers: the player reads
        annotations.json itself the next time it loads.
        """
        body = self._json_body()
        d = self._video_dir(body.get("video") or "")
        if not d:
            return self.send_json({"ok": False, "error": "no such video"}, 404)
        moves = body.get("moves")
        if not isinstance(moves, list) or not moves:
            return self.send_json({"ok": False,
                                   "error": "nothing was asked to move"}, 400)
        try:
            r = captimes.move(d, moves)
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        out = {"ok": True}
        out.update(r)
        self.send_json(out)

    def _video_reflow(self):
        """Text moved from one line of an added video to the line before it or
        after it: where a line ENDS (youtube/lib/reflow.py says why that is a
        door the transcript may have, and what it writes together).

            {video, action: "move", seg, edge: "end"|"start", chunk, word?,
             expect?: {text, chunk}}                      -> the two lines, as they are and were
            {video, action: "restore", pair, expect, to}  -> the same, put back
            {video, action: "marks"}                      -> the pauses of the word times,
                                                             for a transcript with no full stops
            {video, action: "splits", seg}                -> where a boundary in that line would part
                                                             an expression or a name

        A page that is showing something the file no longer holds is refused
        with 409, as the divide sheet is, and told to reload."""
        body = self._json_body()
        d = self._video_dir(body.get("video") or "")
        if not d:
            return self.send_json({"ok": False, "error": "no such video"}, 404)
        action = body.get("action") or "move"
        try:
            if action == "move":
                for k in ("seg", "chunk"):
                    v = body.get(k)
                    if not isinstance(v, int) or isinstance(v, bool):
                        return self.send_json({"ok": False, "error":
                                               "%s must be a number" % k}, 400)
                word = body.get("word")
                if word is not None and (not isinstance(word, int) or isinstance(word, bool)):
                    return self.send_json({"ok": False, "error": "word must be a number"}, 400)
                r = reflow.move(d, body.get("seg"), body.get("edge"), body.get("chunk"),
                                word, body.get("expect"))
            elif action == "restore":
                pair = body.get("pair")
                if not isinstance(pair, int) or isinstance(pair, bool):
                    return self.send_json({"ok": False, "error": "pair must be a number"}, 400)
                r = reflow.restore(d, pair, body.get("expect"), body.get("to"))
            elif action == "marks":
                r = reflow.marks(d)
            elif action == "splits":
                seg = body.get("seg")
                if not isinstance(seg, int) or isinstance(seg, bool):
                    return self.send_json({"ok": False, "error": "seg must be a number"}, 400)
                r = reflow.splits(d, seg)
            else:
                return self.send_json({"ok": False, "error":
                                       "action must be move, restore, marks or splits"}, 400)
        except reflow.Stale as e:
            return self.send_json({"ok": False, "error": str(e)}, 409)
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        except OSError:
            return self.send_json({"ok": False, "error":
                                   "this video has no annotations.json yet"}, 404)
        self.send_json(dict(r, ok=True))

    def _video_waveform(self):
        """The SHAPE of a YouTube video's sound, recorded from a tab.

        A film on this machine needs none of this: the server reads the film
        with ffmpeg, window by window (/youtube/api/peaks).  A YouTube video
        has no file anybody here can read, so the only picture of its sound
        is one the browser made while the video played in a shared tab -- and
        what is kept is the shape and not the sound: one number every 50 ms,
        a few hundred kilobytes for an hour, where the audio itself would be
        hundreds of megabytes and a copy of somebody else's recording.

        Written beside the video as waveform.json and read back by the player
        straight off the static route, so a video is recorded once and drawn
        on every later visit.
        """
        body = self._json_body()
        d = self._video_dir(body.get("video") or "")
        if not d:
            return self.send_json({"ok": False, "error": "no such video"}, 404)
        # THE CLEANER IS wavefile.clean, the one a held waveform is adopted
        # through as well (youtube/lib/wavefile.py): the limits and the
        # sentences are the ones this door has always had
        try:
            rate, out = wavefile.clean(body.get("rate"), body.get("peaks"))
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        wavefile.write(d, rate, out)
        self.send_json({"ok": True, "rate": rate, "buckets": len(out)})

    def _transcribe(self, what):
        """The transcription job of the add page (lib/sttjobs.py), by its seven
        POST routes under /youtube/api/transcribe/:

            start   {source, url|path, lang, model, processing}  -> {job, state, need}
            audio   ?job=&offset=[&last=1], a raw PCM16 body     -> {have}
            marks   {job, marks}       wave  {job, rate, peaks}
            status  {job}     cancel  {job}     result  {job}
            move    {job, send_to}: the computer chosen does not take it, so another place is

        The source goes through the add flow's own validators (sttjobs.source_of
        is ytpages.one_source / video_id / local_target / posted_lang); every
        other route takes only the token the job made.  Every answer is
        {"ok": true, ...} or {"ok": false, "error": <a sentence>, "code": <a
        slug>}, and none of them is a traceback."""
        if what not in ("start", "audio", "marks", "wave", "status", "cancel", "move", "result", "review", "review-likelihood", "whisper-second-pass", "cancel-review", "use", "dictionary", "external-start", "external-action", "save-draft", "pending", "resume"):
            return self.send_json({"ok": False, "error": "nothing to POST here",
                                   "code": "no-such-route"}, 404)

        def go():
            if what == "audio":
                q = self.query
                offset = (q.get("offset") or [""])[0]
                if not re.match(r"^[0-9]{1,15}$", offset):
                    raise sttjobs.Refusal("bad-offset", "The recording says where its piece "
                                          "belongs, and that is not a place.")
                return sttjobs.audio((q.get("job") or [""])[0], int(offset), self._body(),
                                     (q.get("last") or [""])[0] in ("1", "true"))
            try:
                body = self._json_body()
            except ValueError as e:        # not JSON, not UTF-8, not an object
                raise sttjobs.Refusal("bad-request", getattr(e, "said", None)
                                      or "The request could not be read.")
            token = body.get("job")
            if what == "pending":
                if body:
                    raise sttjobs.Refusal("bad-draft", "Listing pending reviews accepts no overrides.")
                return sttjobs.pending_reviews()
            if what == "resume":
                if set(body) != {"job"}:
                    raise sttjobs.Refusal("bad-draft", "Choose a saved transcription.")
                return sttjobs.resume_review(token)
            if what == "save-draft":
                if set(body) - {"job", "source_sha256", "draft", "generation"}:
                    raise sttjobs.Refusal("bad-draft", "The draft contains unknown fields.")
                return sttjobs.save_review_draft(token, body.get("source_sha256"), body.get("draft"), body.get("generation"))
            if what == "review-likelihood":
                if set(body) - {"job", "source_sha256", "revision", "word_ids", "phonetic_filter"}:
                    raise sttjobs.Refusal("bad-review", "The likelihood request accepts no model, path or runtime overrides.")
                return sttjobs.review_likelihood(token, body.get("source_sha256"), body.get("revision"), body.get("word_ids"), body.get("phonetic_filter"))
            if what == 'whisper-second-pass':
                if set(body) - {'job', 'source_sha256', 'word_ids'}:
                    raise sttjobs.Refusal('bad-review', 'Whisper rechecks accept only words from the original transcript.')
                return sttjobs.review_whisper_second(token, body.get('source_sha256'), body.get('word_ids'))
            if what in ("external-start", "external-action"):
                allowed = ({"job", "source_sha256", "task", "word_ids", "divide"} if what == "external-start" else
                           {"job", "source_sha256", "session", "action", "index", "answer"})
                if set(body) - allowed:
                    raise sttjobs.Refusal("bad-review", "The external review request contains unknown settings.")
                if what == "external-start":
                    return sttjobs.external_start(token, body.get("source_sha256"), body.get("task"), body.get("word_ids"), body.get("divide") is True)
                return sttjobs.external_action(token, body.get("source_sha256"), body.get("session"), body.get("action"), body.get("index"), body.get("answer"))
            if what == "dictionary":
                if set(body) - {"job", "source_sha256", "word_id"}:
                    raise sttjobs.Refusal("bad-review", "The dictionary request contains unknown settings.")
                return sttjobs.review_dictionary(token, body.get("source_sha256"), body.get("word_id"))
            if what in ("review", "cancel-review", "use"):
                allowed = ({"job", "source_sha256", "mode"} if what == "review" else
                           {"job", "source_sha256", "decisions", "manual_edits"} if what == "use" else {"job"})
                if set(body) - allowed:
                    raise sttjobs.Refusal("bad-review", "The review request contains unknown settings.")
                if what == "review":
                    return sttjobs.review(token, body.get("mode"), body.get("source_sha256"))
                if what == "cancel-review":
                    return sttjobs.cancel_review(token)
                return sttjobs.use_review(token, body.get("source_sha256"), body.get("decisions", {}), body.get("manual_edits", {}))
            if what == "start":
                # ANY DEVICE LET IN may start one (the owner): the bound is the one
                # slot, and Cancel
                source, lang = sttjobs.source_of(body)
                # LENT (a0.7.0, lane D2): with "send heavy jobs" on and no Whisper here, the
                # sound is still recorded here and a paired computer transcribes it -- 409
                # with jobs.send ("Send to <partner>", lib/jobs.js), then send_to -> 202
                lending = syncjobs.switches()["send"]
                to = body.get("send_to") if lending else None
                whisper_here = _whisper_here(body.get("model"))
                # `send_to` is where the TRANSCRIPTION runs (a0.8.8, lib/jobplace.py); `align_on`, or a send_to that
                # answers the question about the word times (send_kind, lib/jobs.js), where only their alignment does
                align = body.get("align_on") if lending else None
                if body.get("send_kind") == "word-align":
                    align, to = to, jobplace.HERE
                if to == jobplace.HERE:
                    if whisper_here:
                        jobplace.keep("transcribe", jobplace.HERE)
                    to = None
                elif isinstance(to, str) and to:
                    place, why = jobplace.decide("transcribe", {"model": body.get("model")}, body)
                    if place != "send":
                        raise sttjobs.Refusal("not-paired", why, 409)
                elif whisper_here and lending and any(
                        p["can"] for p in syncjobs.who_can("transcribe", {"model": body.get("model")})):
                    e = sttjobs.Refusal("choose-where", jobplace.CHOOSE, 409)
                    e.extra["jobs"] = {"kind": "transcribe",
                                       "send": syncjobs.who_can("transcribe", {"model": body.get("model")}),
                                       "places": jobplace.places("transcribe", {"model": body.get("model"), "lang": lang},
                                                                 self._where() != network.SELF)}
                    raise e
                if isinstance(align, str) and align and whisper_here:
                    # EXACT WORD TIMES ON <partner> (a0.7.0 lane G): Whisper here, the
                    # aligner there -- the transcription runs here, its alignment is lent
                    return sttjobs.start(source, lang, body.get("model"), body.get("processing"),
                                         body.get("duration"), body.get("exact", True), align_on=align)
                if isinstance(to, str) and to:
                    out = sttjobs.start(source, lang, body.get("model"), body.get("processing"),
                                        body.get("duration"), body.get("exact", True), lend_to=to)
                    return dict(out, _lent=True)
                if lending and whisper_here and not body.get("align_here") \
                        and sttjobs.aligner_elsewhere(lang, body.get("exact", True)):
                    who = syncjobs.who_can("word-align", {"lang": lang})
                    if any(p["can"] for p in who):
                        e = sttjobs.Refusal("aligner-elsewhere",
                                            "This computer has no aligner for exact word times in this "
                                            "language. A paired computer has one: send the alignment there, "
                                            "or press Not now to keep Whisper's own times.", 409)
                        e.extra["jobs"] = {"kind": "word-align", "send": who}     # Not now is Whisper's own times
                        raise e
                try:
                    return sttjobs.start(source, lang, body.get("model"), body.get("processing"),
                                         body.get("duration"), body.get("exact", True))
                except sttjobs.Refusal as e:
                    if not lending or e.code not in ("not-installed", "no-model", "unsupported-language"):
                        raise
                    e.extra["jobs"] = {"kind": "transcribe",
                                       "send": syncjobs.who_can("transcribe", {"model": body.get("model")}),
                                       "places": jobplace.places("transcribe", {"model": body.get("model"), "lang": lang},
                                                                 self._where() != network.SELF)}
                    raise
            if what == "move":               # a lent one its computer does not take, sent elsewhere (a0.8.8)
                return sttjobs.move(token, body.get("send_to"))
            if what == "marks":
                return sttjobs.marks(token, body.get("marks"))
            if what == "wave":
                return sttjobs.wave(token, body.get("rate"), body.get("peaks"))
            return getattr(sttjobs, what)(token)
        obj, code = sttjobs.call(go)
        if obj.pop("_lent", False):
            code = 202                   # a job lent to a paired computer (lib/jobs.js)
        self.send_json(obj, code)

    def _video_edit_chunk(self):
        """One chunk of one segment of annotations.json.

        Unlike a book there is nothing to rebuild: the player reads the file
        the edit just wrote, so the answer is the chunk as it now stands.
        """
        body = self._json_body()
        d = self._video_dir(body.get("video") or "")
        if not d:
            return self.send_json({"ok": False, "error": "no such video"}, 404)
        seg, chunk, fields = body.get("segment"), body.get("chunk"), body.get("fields")
        if not isinstance(seg, int) or not isinstance(chunk, int):
            return self.send_json({"ok": False, "error":
                                   "segment and chunk must be numbers"}, 400)
        if not isinstance(fields, dict) or not fields:
            return self.send_json({"ok": False, "error": "nothing to change"}, 400)
        try:
            r = annwrite.edit_chunk(d, seg, chunk, fields)
        except ValueError as e:
            # annwrite refuses with the checker's own words, which is what
            # the page should show: it names the rule, not the exception
            return self.send_json({"ok": False, "error": str(e)}, 400)
        # and the caption's text as it now stands: a chunk marked "free" takes
        # its caption's text with it (annwrite._retext), and the page holds
        # that text apart from the chunks -- for the copy of the caption, the
        # dictionary's sentence, the timeline -- so it is handed back to be
        # put where the page keeps it, instead of going stale until a reload
        text = annwrite.read(d)["segments"][seg].get("text")
        self.send_json({"ok": True, "segment": seg, "chunk": chunk, "chunk_now": r,
                        "text": text if isinstance(text, str) else ""})

    def _video_language(self, what):
        """THE VIDEO'S LANGUAGE, CHANGED AFTERWARDS (a0.7.3, P2.4; youtube/lib/vidlang.py).  GET ?video=<id>&to=<code>
        says what the change would do (and the languages to choose from); POST {video, to} makes it: the folder
        moved to the new language's, video.json rewritten, the old language's word lines and variety taken away,
        recorded as a move for sync.  Not among VIDEO_WRITES: vidlang holds the video's locks itself, both
        places', through synclock (an editor open on it refuses the change in words)."""
        import vidlang
        if what == "plan":
            vid = (self.query.get("video") or [""])[0]
            to = (self.query.get("to") or [""])[0]
        else:
            body = self._json_body()
            vid, to = body.get("video") or "", body.get("to") or ""
        d = self._video_dir(vid if isinstance(vid, str) else "")
        if not d:
            return self.send_json({"ok": False, "error": "no such video"}, 404)
        try:
            if what == "plan":
                return self.send_json(vidlang.plan(d, to if isinstance(to, str) else ""))
            got = vidlang.change(d, to if isinstance(to, str) else "")
        except vidlang.Refused as e:
            return self.send_json({"ok": False, "error": str(e)}, 409)
        except (OSError, ValueError) as e:
            return self.send_json({"ok": False, "error": "it could not be moved: %s" % e}, 400)
        got["href"] = ytpages.BASE + "/v/%s/" % got["id"]
        return self.send_json(got)

    def _video_edit_meta(self):
        """The video's own title, channel, level and blurb -- not a chunk,
        video.json itself.  The concrete case this exists for: api_add's
        YouTube lookup (oembed, or the LLM's answer) got the title or the
        channel wrong, and there was no way to fix it short of hand-editing
        video.json.  Unlike a book there is nothing to rebuild: the player
        reads the file the edit just wrote."""
        body = self._json_body()
        d = self._video_dir(body.get("video") or "")
        if not d:
            return self.send_json({"ok": False, "error": "no such video"}, 404)
        fields = body.get("fields")
        try:
            meta = ytpages.edit_meta(d, fields)
        except (texwrite.Refused, ValueError) as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        self.send_json({"ok": True, "meta": meta})

    def _video_divide_chunk(self):
        """Where a chunk of a caption ends, moved.  The books' route with the
        video's own addressing (segment and chunk instead of one running
        number) and nothing to rebuild: the player is handed the caption's
        whole new chunk list and redraws that caption from it, because every
        chunk after the change has moved and a patch would leave the page
        pointing at the wrong ones."""
        body = self._json_body()
        d = self._video_dir(body.get("video") or "")
        if not d:
            return self.send_json({"ok": False, "error": "no such video"}, 404)
        action = body.get("action")
        seg, chunk = body.get("segment"), body.get("chunk")
        if action not in ("preview", "split", "merge"):
            return self.send_json({"ok": False, "error": "action must be "
                                   "preview, split or merge"}, 400)
        if not isinstance(seg, int) or not isinstance(chunk, int) \
                or isinstance(seg, bool) or isinstance(chunk, bool):
            return self.send_json({"ok": False, "error":
                                   "segment and chunk must be numbers"}, 400)
        try:
            if action != "preview":
                look = annwrite.divide_preview(d, seg, chunk)
                stale = self._still_says([look["chunk"]], 0, body.get("expect"),
                                         "first")
                if not stale and action == "merge":
                    stale = self._still_says([look["next"] or {}], 0,
                                             body.get("expect_next"), "second")
                if stale:
                    return self.send_json({"ok": False, "error": stale}, 409)
            if action == "preview":
                r = annwrite.divide_preview(d, seg, chunk)
            elif action == "split":
                r = annwrite.split_chunk(d, seg, chunk, body.get("first") or {},
                                         body.get("second") or {})
            else:
                r = annwrite.merge_chunks(d, seg, chunk, body.get("fields"))
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        except OSError:
            return self.send_json({"ok": False, "error":
                                   "this video has no annotations.json yet"}, 404)
        self.send_json(dict(r, ok=True))

    # ---- glosses written by Parseh itself (a0.8.7, workstream I; lib/glossjob.py)
    def _gloss_region_now(self, surface, where, first, last):
        """The region as it stands before an LLM's answer lands, for the record of who wrote what; None when it
        will not read (the door itself then says why)."""
        try:
            import glossland
            return glossland.region(surface, where, first, last, "regloss")
        except Exception:                                        # noqa: BLE001 -- the record is not the door
            return None

    def _gloss_record_llm(self, surface, where, first, last, before):
        if before is None:
            return
        try:
            import glossland
            glossjob.record_llm(surface, where, before, glossland.region(surface, where, first, last, "regloss"))
        except Exception:                                        # noqa: BLE001 -- the glosses are written all the same
            traceback.print_exc()

    @staticmethod
    def _glossjob_more(got):
        """Where to get more for the option's sentence: Settings' own doors (settingspage.DOORS), each named with
        the levels behind it that are not installed here -- Reading help (dictionaries, translated sentences, a
        translator), Linguistic analysis (the word analyzer), Models (a light sentence model, a writing model in
        three sizes)."""
        behind = (("/settings/reading-help/", ("dictionary", "corpus", "translator")),
                  ("/settings/analysis/", ("analyzer",)),
                  ("/settings/sentence-model/", ("sentence", "writing")))
        words = {"dictionary": "dictionaries", "corpus": "translated sentences", "translator": "a translator",
                 "analyzer": "the word analyzer", "sentence": "a light sentence model",
                 "writing": "a writing model in three sizes"}
        try:
            import settingspage
            label = {d[0]: d[1] for d in settingspage.DOORS}
        except Exception:                                        # noqa: BLE001
            label = {}
        have = set(got.get("levels") or ())
        more = []
        for href, levels in behind:
            if href not in label and href != "/settings/reading-help/":
                continue
            lack = [words[n] for n in levels if n not in have]
            more.append({"href": href, "label": label.get(href, "Reading help"), "lack": lack})
        got = dict(got)
        # the doors with something to add first; a door with all of it installed is still named, last
        got["more"] = [m for m in more if m["lack"]] + [m for m in more if not m["lack"]]
        return got

    def _choose(self, code, gloss, variety, surface, body=None):
        """What Parseh itself chose for the words of one chunk in its sentence (lib/glosspage.py): the vocabulary
        tools' second answer, asked after the bare look-up.  A device in app mode has nothing to read a sentence
        with: glosspage asks a computer paired with it (a0.8.7, 27 December), and with none the answer is an empty
        list and `why`, so its panel stays the bare look-up."""
        if body is None:
            try:
                body = self._json_body()
            except Exception:                                    # noqa: BLE001
                return self.send_json({"ok": False, "error": "the request will not read"}, 400)
        import glosspage
        if isinstance(body, dict) and body.get("can"):          # is there anything to press (the Vocabulary list)?
            return self.send_json({"ok": True, "can": glosspage.can(code, gloss)})
        if not isinstance(body, dict) or not isinstance(body.get("text"), str):
            return self.send_json({"ok": False, "error": "text is the chunk's own text"}, 400)
        try:
            return self.send_json(glosspage.answer(code, gloss, body, variety, surface))
        except Exception as e:                                   # noqa: BLE001 -- the panel keeps its bare look-up
            sys.stderr.write("choose: %s: %s\n" % (type(e).__name__, e))
            return self.send_json({"ok": True, "choices": [], "error": str(e)[:200]})

    def _glosscount(self, what, body):
        """HOW COMMON EACH MEANING IS (a0.8.7, lib/glosscount.py): the Reading help's row.  countstate {code, gloss}
        -> the row; count {code, gloss, do: start | stop | go-on | close} -> the row after it.  The app mode runs
        none of it, and a device let in only reads (settingspage "reading.count")."""
        import glosscount
        code, gloss = str(body.get("code") or ""), str(body.get("gloss") or "en")
        device = appmode.on() or not settingspage.may("reading.count", self._where())
        try:
            if languages.get(code) is None:
                raise KeyError(code)
            languages.gloss_or_default(gloss)
        except (KeyError, ValueError):
            return self.send_json({"ok": False, "error": "no such language %r" % code}, 400)
        if what == "count":
            if appmode.on():
                if str(body.get("do") or "start") == "start" and syncjobs.switches()["send"]:
                    # sent to a paired computer that has the pair's sentences (a0.8.7, part A): the counts stay there
                    L, G = languages.get_or_default(code), languages.gloss_or_default(gloss)
                    return self._lend("gloss-count", {"code": code, "gloss": gloss}, "the count runs on a computer",
                                      "Count how common each meaning is, %s → %s" % (L.name, G.name), None, body)
                return self.send_json({"ok": False, "device": True, "error": "the count runs on a computer"}, 409)
            do = str(body.get("do") or "start")
            if do == "start":
                # counted where the person chose (a0.8.8); the counts stay on the computer that made them
                L, G = languages.get_or_default(code), languages.gloss_or_default(gloss)
                if not self._runs_here("gloss-count", {"code": code, "gloss": gloss},
                                       "Count how common each meaning is, %s → %s" % (L.name, G.name), None, body):
                    return None
            try:
                if do == "start":
                    glosscount.start(code, gloss)
                else:
                    live = glosscount.state(code, gloss).get("task")
                    if not live:
                        return self.send_json({"ok": False, "error": "no count to %s" % do}, 404)
                    glosscount.act(live["id"], do)
            except ValueError as e:
                return self.send_json({"ok": False, "error": str(e)}, 409)
            except KeyError as e:
                return self.send_json({"ok": False, "error": str(e)}, 404)
        got = glosscount.state(code, gloss, device=device)
        got["about"] = jobplace.for_viewer(got.get("about") or "", self._where() != network.SELF)
        if not appmode.on() and syncjobs.switches()["send"]:
            got["away"] = syncjobs.latest_asked("gloss-count", code=code, gloss=gloss)     # sent from here (a0.8.8)
        if appmode.on():
            # a device: the computers it may send the count to, and the count it sent
            who = syncjobs.who_can("gloss-count", {"code": code, "gloss": gloss}) if syncjobs.switches()["send"] else []
            got["sends"] = [p["name"] for p in who if p.get("can")]
            if not got["sends"]:            # what to do about it, never only that nobody can
                got["nobody"] = syncjobs.why_nobody(
                    "On %s there are no sentences people translated for this pair: get them there, in Settings "
                    "\u2192 Reading help.", who)
            got["sent"] = syncjobs.latest_asked("gloss-count", code=code, gloss=gloss)
        return self.send_json({"ok": True, "count": got})

    REVIEW_FROM_A_DEVICE = ("state", "prepare", "take")
    REVIEW_ON_A_COMPUTER = ("An AI assistant reviews the glosses in a folder on a computer, so a computer "
                            "you have paired prepares it.")

    def _review(self, surface, where, what, body=None):
        """THE REVIEW BY AN AI ASSISTANT (lib/glossreview.py): `state`, `select` (how many passages, about how many
        tokens), `prepare` (the folder), `open` (the folder in the file manager), `take` (the answers in), `back`
        (one change taken back).  THE FOLDER IS ON A COMPUTER, and the review is asked from anywhere (the owner,
        2026-12-27): another device's browser prepares it here, on this computer, named; an app on a device sends
        `prepare` and `take` to a paired computer as the job "review" (lib/syncjobs.py), one way for a book, a video,
        a text and an entry.  Either has REVIEW_FROM_A_DEVICE and no more: opening the folder, taking a change back,
        removing the review and preparing over answers not taken in are the computer's own page's."""
        import glossreview
        if body is None:
            try:
                body = self._json_body()
            except Exception:                                    # noqa: BLE001
                body = {}
        body = body if isinstance(body, dict) else {}
        share = body.get("share")
        count = body.get("count")
        part = body.get("part")                          # a stretch {first, last, said}, or the whole text
        level = body.get("level")                        # how much the assistant reads (glossreview.LEVELS), or the lowest
        older = body.get("older") is True                # the person says Parseh's older glosses were not edited
        if appmode.on():
            return self._review_sent(surface, where, what, body)
        # ON ANOTHER COMPUTER (a0.8.8): the page says where the review is (`at`, or a press's `send_to`), and a paired
        # computer's is prepared and taken in there, as a device's is
        at = body.get("send_to") or body.get("at")
        if isinstance(at, str) and at and at != jobplace.HERE and syncjobs.switches()["send"] \
                and any(p["id"] == at for p in syncjobs._partners()):
            return self._review_sent(surface, where, what, body, at)
        if what == "prepare" and at == jobplace.HERE:
            jobplace.keep("review", jobplace.HERE)
        remote = self._where() != network.SELF
        if remote and what not in Handler.REVIEW_FROM_A_DEVICE:
            import syncid
            return self.send_json({"ok": False, "error": "This is done on %s, the computer the review is on."
                                   % syncid.name()}, 403)
        try:
            if what == "state":
                st = glossreview.state(surface, where)
                st.update(part=glossreview.part_said(surface, part),
                          **glossreview.offer(surface, where, share, count, part, level, older),
                          **glossreview.line_said(surface, where, part=part))
                if remote:
                    import syncid
                    st["on"] = syncid.name()
                return self.send_json(st)
            if what == "prepare":
                return self.send_json(glossreview.prepare(surface, where, share, count,
                                                          bool(body.get("replace")) and not remote,
                                                          part, level, older))
            if what == "open":
                d = glossreview.folder_of(surface, where)
                err = making.open_folder(d)
                return self.send_json({"ok": not err, "error": err or "", "path": d})
            if what == "take":
                return self.send_json(glossreview.take(surface, where))
            if what == "remove":
                return self.send_json(glossreview.remove(surface, where))
            if what == "back":
                return self.send_json(glossreview.take_back(surface, where, int(body.get("n") or 0)))
        except glossreview.Refused as e:
            return self.send_json({"ok": False, "error": str(e)}, 409)
        return self.send_json({"ok": False, "error": "no such door"}, 404)

    def _review_sent(self, surface, where, what, body, at=None):
        """The review on a device: what is doubtful counted here, from the records sync brought; `prepare` and `take`
        sent to a paired computer (`send_to`, its id), and the newest of each as the page follows it.  `at`: the paired
        computer chosen on a computer's own page (a0.8.8), the only one then offered."""
        import glossreview
        share, count, part, level = body.get("share"), body.get("count"), body.get("part"), body.get("level")
        older = body.get("older") is True
        said = Handler.REVIEW_ON_A_COMPUTER.replace("the glosses", "the meanings") if surface == "deck" else Handler.REVIEW_ON_A_COMPUTER
        unit = (syncjobs.book_unit(where) if surface == "book" else syncjobs.video_unit(where) if surface == "video"
                else "text:%s" % where if surface == "text" else None)
        try:
            # an entry's jobs are found again by its content, never by its row, which another build gives another word
            key = unit or (glossreview.name_of("entry", where) if surface == "entry" else "deck:%s" % where if surface == "deck" else where)
            code, gloss, variety = glossreview.language(surface, where)
            if what == "state":
                st = {"ok": True, "device": True, "say": said, "applied": [],
                      "part": glossreview.part_said(surface, part),
                      **glossreview.offer(surface, where, share, count, part, level, older),
                      **glossreview.line_said(surface, where, part=part)}
                who = syncjobs.who_can("review", {"surface": surface}) if syncjobs.switches()["send"] else []
                every = {p["id"] for p in (syncjobs.who_can("review", {"surface": surface, "level": "all"}) if who else ()) if p.get("can")}
                st["sends"] = [dict({"id": p["id"], "name": p["name"]}, **({} if p["id"] in every else {"doubted": True}))
                               for p in who if p.get("can") and at in (None, p["id"])]      # "doubted": an older Parseh, the lowest level alone
                if at:
                    st["say"] = "The folder is prepared on %s, where your assistant then works." % next(
                        (p["name"] for p in who if p["id"] == at), "the computer chosen")
                if not st["sends"]:
                    st["nobody"] = syncjobs.why_nobody("%s cannot prepare a review: Parseh there is an older version.", who)
                sents = glossreview.entry_sentences(where) if surface == "entry" else None

                def by_row(a, do):
                    # an entry's job asked under a0.8.7 is filed by the row and names no word: it is this entry's when
                    # it brought these very sentences of this dictionary (one still waiting was lost from the page)
                    return bool(sents) and a.get("surface") == "entry" and "headword" not in a and a.get("do") == do \
                        and a.get("sentences") == sents \
                        and str(a.get("where")).rpartition(":")[0] == str(where).rpartition(":")[0]
                for k in ("prepare", "take"):
                    st[k + "_job"] = syncjobs.latest_asked("review", also=lambda a, do=k: by_row(a, do), key=key, do=k)
                return self.send_json(st)
            if what in ("prepare", "take"):
                args = {"surface": surface, "key": key, "do": what, "code": code, "gloss": gloss, "variety": variety}
                if surface == "entry":
                    args.update(where=where, sentences=glossreview.entry_sentences(where),
                                headword=glossreview.entry_headword(where))
                if surface == "deck":       # the pair: the computer reads its own pack of it, the corrections come by sync
                    args.update(where=where)
                if surface in glossreview.STORED and what == "prepare":
                    args.update(records=glossreview.stored_records(surface, where))
                if what == "prepare":
                    args.update(share=share, count=count, part=part, level=glossreview.level_of(level), older=older)
                names = {"book": "the book", "video": "the video", "text": "the text", "entry": "the entry",
                         "deck": "the deck"}
                title = ("Prepare the review of %s %s" if what == "prepare" else "Take in the review of %s %s") % (
                    names[surface], "\u201c%s\u201d" % args["headword"] if args.get("headword") else
                    os.path.basename(str(where).rstrip("/")).split(":")[-1])
                return self._lend("review", args, said, title, unit, body)
        except glossreview.Refused as e:
            return self.send_json({"ok": False, "error": str(e)}, 409)
        return self.send_json({"ok": False, "error": "This is done on the computer that prepared the review."}, 409)

    def _glossdoubt(self, surface, where):
        """THE QUIET MARK (lib/glossdoubt.py): which chunks of this book or video Parseh was not sure of, read from its
        glossing.json alone -- on a computer and on a device alike, where the record came by sync."""
        import glossdoubt
        try:
            return self.send_json(glossdoubt.marks(surface, where))
        except Exception as e:                                   # noqa: BLE001 -- the page draws no mark
            sys.stderr.write("glossdoubt: %s: %s\n" % (type(e).__name__, e))
            return self.send_json({"ok": True, "chunks": {}, "pending": 0, "error": str(e)[:200]})

    def _glossjob_on_device(self):
        """A device runs none of it (the brief's 2.6): it shows what a computer made."""
        return self.send_json({"ok": False, "device": True, "error": "glossing by Parseh runs on a computer: "
                               "this device shows the glosses a computer made, when they arrive by sync"}, 409)

    def _glossjob_sent_say(self, args):
        """On a device: who glosses it, in words, from what each paired computer last said of itself."""
        who = [p for p in syncjobs.who_can("gloss", args) if p.get("can")]
        if not who:
            return ("This device glosses nothing itself: a computer of yours does it. No paired computer that "
                    "accepts jobs has a dictionary for this pair yet.")
        p = who[0]
        lv = ", ".join(p.get("levels") or [])
        return "This device glosses nothing itself: %s does it%s." % (p["name"], " (with %s)" % lv if lv else "")

    def _glossjob_lent(self, surface, where):
        """The newest gloss job asked here for this book or video, as the page follows it, or None."""
        unit = syncjobs.book_unit(where) if surface == "book" else syncjobs.video_unit(where)
        if not unit or not hasattr(syncjobs, "latest_for"):
            return None
        try:
            return syncjobs.latest_for("gloss", unit)
        except Exception:                                       # noqa: BLE001
            return None

    def _glossjob_title(self, surface, where, first, last):
        try:
            if surface == "book":
                b = booklib.Book(where)
                name = b.title_latin or b.title or os.path.basename(where)
            else:
                name = os.path.basename(where)
        except Exception:                                       # noqa: BLE001
            name = os.path.basename(where)
        return "Gloss %s (%s %s to %s)" % (named(name), "captions" if surface == "video" else "chunks",
                                             first, last)

    def _glossing_ladders(self):
        import glossladder
        wanted = [s for s in ((self.query.get("pairs") or [""])[0]).split(",") if s.strip()][:40]
        out = []
        for s in wanted:
            try:
                code, gloss, variety = glossladder.parse_pair(s.strip())
            except ValueError:
                continue
            if appmode.on():
                # a device glosses nothing: each paired computer that has the pair, and its steps
                args = {"surface": "text", "code": code, "gloss": gloss, "variety": variety}
                comps = [p for p in syncjobs.who_can("gloss", args) if p.get("can")] \
                    if syncjobs.switches()["send"] else []
                out.append({"key": s.strip(), "pair": glossladder.pair_name(code, gloss, variety),
                            "code": code, "gloss": gloss, "variety": variety, "device": True,
                            "computers": [{"name": p["name"], "steps": [
                                {"level": n, "adds": glossladder.ADDS[n], "installed": n in (p.get("levels") or ())}
                                for n in glossladder.STEPS]} for p in comps]})
                continue
            try:
                got = glossladder.ladder(code, gloss, variety, self._where())
            except Exception as e:                              # noqa: BLE001 -- one pair never takes the page down
                traceback.print_exc()
                got = {"code": code, "gloss": gloss, "variety": variety, "error": str(e)}
            out.append(dict(got, key=s.strip()))
        return self.send_json({"ok": True, "device": bool(appmode.on()), "pairs": out})

    def _glossjob_installed(self):
        q = lambda key: (self.query.get(key) or [""])[0]
        if appmode.on():
            # a device: who of its paired computers would gloss this pair (part A: the add flow's third way)
            args = {"surface": "video", "code": q("lang") or "fa", "gloss": q("gloss") or "en",
                    "variety": q("variety") or None}
            sends = ([{"name": p["name"], "levels": p.get("levels") or []} for p in syncjobs.who_can("gloss", args)
                      if p.get("can")] if q("lang") and syncjobs.switches()["send"] else [])
            return self.send_json({"ok": True, "installed": {"can": False, "device": True, "sends": sends,
                                                             "say": self._glossjob_sent_say(args) if sends else ""}})
        try:
            got = self._glossjob_more(glossjob.installed(q("lang") or "fa", q("gloss") or "en", q("variety") or None))
        except (KeyError, ValueError) as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        if q("lang") and syncjobs.switches()["send"]:
            # Add a book, Add a video: what this computer has not may be sent, once it is made, to a paired computer
            # that has it, or that has not said yet (as the reader's and the player's own state says it: `sends`)
            args = {"surface": "video", "code": q("lang"), "gloss": q("gloss") or "en", "variety": q("variety") or None}
            got = dict(got, sends=[{"name": p["name"], "levels": p.get("levels") or []}
                                   for p in syncjobs.who_can("gloss", args) if p.get("can") is not False])
        return self.send_json({"ok": True, "installed": got})

    def _glossjob_answer(self, surface, where, what, body, first_key, last_key):
        """state | start | act for a book or a video found already."""
        if (what in ("start", "act") and body.get("layer") == "mobile" and not appmode.on()
                and not glossjob.DEVICE_BROWSER_STRETCH):
            # a device's browser: shut by the one switch (glossjob.DEVICE_BROWSER_STRETCH)
            return self.send_json({"ok": False, "shut": True, "error": "glossing a stretch is done from the "
                                   "computer's own browser: a device's browser here only reads"}, 403)
        if what == "state":
            code, gloss, variety = glossjob.language_of(surface, where)
            try:
                whole = list(glossjob.whole(surface, where))
            except (OSError, ValueError, texwrite.Refused):
                whole = None
            args = {"surface": surface, "code": code, "gloss": gloss, "variety": variety}
            if appmode.on():
                # a device: the computers it would send to, and what each has for the pair (their capabilities)
                inst = {"can": False, "device": True, "say": self._glossjob_sent_say(args), "more": []}
                job = None
            else:
                inst = self._glossjob_more(glossjob.installed(code, gloss, variety))
                job = glossjob.state(surface, where)
            # sent only where some paired computer can gloss the pair, or has not said yet (lib/jobs.js offers it as
            # "not reached yet"): a door that could only answer "nobody can" is not drawn on a device
            # (a0.8.8: said on a computer that can gloss too: the person chooses which)
            sends = (bool(syncjobs.switches()["send"])
                     and any(p.get("can") is not False for p in syncjobs.who_can("gloss", args)))
            out = {"ok": True, "installed": inst, "job": job, "whole": whole,
                   "args": args, "made_on": glossjob.made_on(where), "sends": sends, "lent": self._glossjob_lent(surface, where),
                   "mobile_stretch": bool(glossjob.DEVICE_BROWSER_STRETCH or appmode.on())}
            if body.get("todo") and whole:
                # asked, never polled: how many chunks are still blank, and who of the paired computers would gloss
                # them (a device's add page, a0.8.7 "only a part": its Ready step offers all of it or a part)
                try:
                    import glossland
                    out["todo"] = sum(1 for u in glossland.region(surface, where, whole[0], whole[1], "fill")
                                      for c in u["chunks"] if c.get("todo"))
                except Exception:                               # noqa: BLE001 -- the count is a hint
                    out["todo"] = None
                out["to"] = [p["name"] for p in syncjobs.who_can("gloss", args) if p.get("can")] \
                    if appmode.on() and syncjobs.switches()["send"] else []
            return self.send_json(out)
        if what in ("start", "estimate"):
            first, last = body.get(first_key), body.get(last_key)
            if body.get("whole") is True:
                # the whole book or video: what adding one with "Parseh itself" asks for
                try:
                    first, last = glossjob.whole(surface, where)
                except (OSError, ValueError, texwrite.Refused) as e:
                    return self.send_json({"ok": False, "error": str(e)}, 400)
            elif "after" in body:
                # what was just added: the chunks after the last one there was ("add to a book", Parseh itself)
                after = body.get("after")
                if not isinstance(after, int) or isinstance(after, bool) or after < -1:
                    return self.send_json({"ok": False, "error": "after must be a whole number"}, 400)
                try:
                    _first, last = glossjob.whole(surface, where)
                except (OSError, ValueError, texwrite.Refused) as e:
                    return self.send_json({"ok": False, "error": str(e)}, 400)
                first = after + 1
                if first > last:
                    return self.send_json({"ok": False, "error": "nothing comes after that: no text was added"}, 400)
            flags, bad = self._region_flags(body, ("regloss", "perfield"))
            if bad:
                return self.send_json({"ok": False, "error": bad}, 400)
            mode = "regloss" if flags.get("regloss") else "perfield" if flags.get("perfield") else "fill"
            if what == "estimate":
                # how long it would take here, timed on the stretch's own first sentences; nothing is written
                for name, v in (("first", first), ("last", last)):
                    if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                        return self.send_json({"ok": False, "error": "%s must be a whole number" % name}, 400)
                if glossjob.state(surface, where) and (glossjob.state(surface, where).get("state")
                                                       in ("running", "waiting")):
                    return self.send_json({"ok": False, "busy": True,
                                           "error": "Parseh is glossing here already: its bar says the time left"},
                                          409)
                try:
                    est = glossjob.estimate(surface, where, first, last, mode)
                    est["say"] = jobplace.for_viewer(est.get("say"), self._where() != network.SELF)
                    return self.send_json(dict(est, ok=True))
                except (glossjob.Refused, glossregion.Refused) as e:
                    return self.send_json({"ok": False, "error": str(e)}, 400)
                except glossregion.NotFound as e:
                    return self.send_json({"ok": False, "error": str(e)}, 404)
            if surface == "book" and making.is_making(where):
                return self._making_locked()
            code, gloss, variety = glossjob.language_of(surface, where)
            args = {"surface": surface, "code": code, "gloss": gloss, "variety": variety,
                    "first": first, "last": last, "mode": mode}
            can, why = syncjobs.can_here("gloss", args)
            place, asked = jobplace.decide("gloss", args, body)
            if not can and not syncjobs.switches()["send"]:
                return self.send_json({"ok": False, "error": why}, 409)
            if place != "here":
                # sent to the paired computer the person chose, or the choice asked (a0.8.8, lib/jobplace.py; the
                # a0.7.0 jobs: the page follows the job, the glosses come back by sync)
                if place == "refused":
                    return self.send_json({"ok": False, "error": asked}, 409)
                unit = syncjobs.book_unit(where) if surface == "book" else syncjobs.video_unit(where)
                # the same stretch, sent already and not ended: that job, never a second one doing the same work
                was = syncjobs.latest_asked("gloss", **args)
                if was and was.get("unit") == unit and was.get("state") in syncjobs.OPEN:
                    return self.send_json({"ok": True, "lent": True, "job": was}, 202)
                return self._lend("gloss", args, asked or why, self._glossjob_title(surface, where, first, last), unit,
                                  body)
            # one stretch, one computer: a job of it sent and not ended is taken back first, by the person
            was = syncjobs.latest_for("gloss", syncjobs.book_unit(where) if surface == "book"
                                      else syncjobs.video_unit(where)) if syncjobs.switches()["send"] else None
            if was and was.get("state") in syncjobs.OPEN:
                return self.send_json({"ok": False, "error": "This %s is being glossed on another computer already "
                                       "(%s): take that job back first." % (surface, was.get("say") or "sent")}, 409)
            try:
                tid = glossjob.start(surface, where, first, last, mode)
            except (glossjob.Refused, glossregion.Refused) as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
            except glossregion.NotFound as e:
                return self.send_json({"ok": False, "error": str(e)}, 404)
            return self.send_json({"ok": True, "task": tid, "job": glossjob.state(surface, where)})
        if what == "act":
            status, answer = glossjob.act(str(body.get("task") or ""), str(body.get("do") or ""))
            if status == 200:
                answer["job"] = glossjob.state(surface, where)
            return self.send_json(answer, status)
        return self.send_json({"ok": False, "error": "no such door"}, 404)

    def _state_body(self):
        """A book's state is asked with no body, or a device's add page POSTs `todo` with it: read it, never refuse it."""
        try:
            got = self._json_body() if self.command == "POST" else {}
        except Exception:                                        # noqa: BLE001 -- a state is asked, never refused
            return {}
        return got if isinstance(got, dict) else {}

    def _glossjob_book(self, what):
        if appmode.on() and what not in ("state", "start"):
            # a device glosses nothing itself; its state and its start are a computer's work, sent (part A)
            return self._glossjob_on_device()
        book = self._book_dir()
        if not book:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        try:
            body = self._json_body() if what != "state" else self._state_body()
        except Exception:                                        # noqa: BLE001
            return self.send_json({"ok": False, "error": "the request will not read"}, 400)
        return self._glossjob_answer("book", book, what, body, "first", "last")

    def _glossjob_video(self, what):
        if appmode.on() and what not in ("state", "start"):
            # a device glosses nothing itself; its state and its start are a computer's work, sent (part A)
            return self._glossjob_on_device()
        try:
            body = self._json_body()
        except Exception:                                        # noqa: BLE001
            return self.send_json({"ok": False, "error": "the request will not read"}, 400)
        vid = body.get("video")
        d = self._video_dir(vid) if isinstance(vid, str) and vid else None
        if not d:
            return self.send_json({"ok": False, "error": "no such video"}, 404)
        return self._glossjob_answer("video", d, what, body, "from", "to")

    def _video_region(self, what):
        """Part of a video glossed by an LLM (lib/glossregion.py): the prompt
        for a run of captions, or the answer pasted back.  The books' route
        with the video's own addressing -- `from` and `to`, indices of
        annotations.json's segments, plain captions included, as /api/edit
        numbers them -- and nothing to rebuild: the answer carries every
        caption it wrote to, whole, under "segments", for the player to
        redraw exactly those."""
        body = self._json_body()
        vid = body.get("video")
        d = self._video_dir(vid) if isinstance(vid, str) else None
        if not d:
            return self.send_json({"ok": False, "error": "no such video"}, 404)
        frm, to = body.get("from"), body.get("to")
        for name, v in (("from", frm), ("to", to)):
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                return self.send_json({"ok": False, "error": "%s must be a caption's "
                                       "number" % name}, 400)
        flags, bad = self._region_flags(
            body, ("regloss", "perfield") + (("confirm",) if what == "apply" else ()))
        if bad:
            return self.send_json({"ok": False, "error": bad}, 400)
        answer = body.get("answer")
        if what == "apply" and (not isinstance(answer, str) or not answer.strip()):
            return self.send_json({"ok": False, "error": "answer must be the LLM's "
                                   "reply, pasted as it came"}, 400)
        try:
            if what == "prompt":
                r = glossregion.video_prompt(d, frm, to, prompt=body.get("prompt"),
                                             translit=body.get("translit"), marks=body.get("marks"), **flags)
            else:
                before = self._gloss_region_now("video", d, frm, to)
                r = glossregion.video_apply(d, frm, to, answer,
                                            marks=body.get("marks"), **flags)
                if r.get("wrote"):
                    self._gloss_record_llm("video", d, frm, to, before)
        except glossregion.NotFound as e:
            return self.send_json({"ok": False, "error": str(e)}, 404)
        except glossregion.Refused as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        self.send_json(dict(r, ok=True, video=vid))

    def _subtimes(self):
        """Timestamps edited in the page, made persistent.

        Merged into timings.json as `manual` (so a later --force
        re-alignment leaves them alone), then the .tex comments and the
        reader are rewritten from it, so the edit survives a rebuild.
        """
        book = self._book_dir()
        if not book:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        try:
            edits = json.loads(self._raw.decode("utf-8"))
            assert isinstance(edits, dict)
        except Exception:
            return self.send_json({"ok": False, "error": "not JSON"}, 400)
        side = os.path.join(book, "timings.json")
        doc = {"subs": {}}
        if os.path.exists(side):
            with open(side, encoding="utf-8") as f:
                doc = json.load(f)
        subs = doc.setdefault("subs", {})
        applied = 0
        for k, v in edits.items():
            try:
                t0, t1 = float(v["t0"]), float(v["t1"])
            except Exception:
                continue
            if t1 <= t0:
                continue
            rec = subs.get(k, {})
            rec.update({"t0": round(t0, 3), "t1": round(t1, 3),
                        "conf": 1.0, "src": "manual"})
            subs[k] = rec
            applied += 1
        with open(side, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
        # Write through to the .tex AND the reader page: the page has SUBS
        # baked in, so without this a reload shows the old numbers even
        # though the edit is safely on disk.  The tools expect to run from
        # inside the book, with the conda interpreter (rapidfuzz).
        err = ""
        for cmd in ([os.path.join(LIB, "timestamp.py"), "--from-sidecar"],
                    [os.path.join(LIB, "tex2html.py")]):
            try:
                r = inproc.run_python(cmd[0], cmd[1:], cwd=book, text=True, timeout=300)
                if r.returncode:
                    err = ("%s: %s" % (os.path.basename(cmd[0]), r.stderr or ""))[-300:]
                    break
            except Exception as e:
                err = "%s: %s" % (cmd[0], e)
                break
        self.send_json({"ok": not err, "applied": applied, "error": err})

    # ---- the narration: what the reader's "add a narration" panel talks to
    # Every URL is relative to the reader page (__narration/...), so the
    # book is the one the page belongs to, the way __save/ works.  The files
    # land in books/<slug>/audio/ -- yours, never committed -- and book.json
    # is pointed at them; the alignment is lib/timestamp.py, the same tool
    # as on the command line, then the reader and the library page rebuilt.
    def _narration_book(self):
        d = self._book_dir()
        return booklib.Book(d) if d else None

    def _narration_stream(self, n, kind):
        """A big upload -- the narration itself, or a narration file (the
        zip the export makes) -- streamed into a file beside its
        destination, never into memory.  The browser hands over the bytes;
        the server names the file (a name from outside never chooses a
        path)."""
        b = self._narration_book()
        raw = (self.query.get("name") or [""])[0]
        name = re.sub(r"[^A-Za-z0-9._ -]", "_", os.path.basename(raw)).strip(" ._")
        ext = os.path.splitext(name)[1].lower()
        # no ceiling: a recording is a file of the reader's own, streamed to
        # disk below in megabyte pieces, and the disk is the only limit that
        # was ever true of it
        why = ("no book here" if not b else
               "empty upload" if n <= 0 else
               "name the file with its extension (mp3, m4a, webm, ogg, wav ...)"
               if kind == "audio" and ext not in AUDIO_EXTS else "")
        # A STRETCH THE BOOK DOES NOT HAVE is refused before the file is
        # read, not after a recording of an hour has arrived to be thrown away
        if not why and kind == "audio":
            first = (self.query.get("from") or [""])[0].strip()
            last = (self.query.get("to") or [""])[0].strip()
            if first or last:
                why = self._region_error(b, first, last) or ""
        if why:
            self.close_connection = True          # the body stays unread
            return self.send_json({"ok": False, "error": why}, 400)
        adir = os.path.join(b.dir, "audio")
        os.makedirs(adir, exist_ok=True)
        tmp = os.path.join(adir, (name if kind == "audio" else "import.zip") + ".part")
        got = 0
        try:
            with open(tmp, "wb") as f:
                while got < n:
                    chunk = self.rfile.read(min(1 << 20, n - got))
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    activity.progress(getattr(self, "_act", None), done=got)
            if got != n:
                raise IOError("the upload was cut short (%d of %d bytes)" % (got, n))
            self._received()
        except Exception as e:
            self.close_connection = True
            try:
                os.unlink(tmp)
            except OSError:
                pass
            return self.send_json({"ok": False, "error": str(e)}, 400)
        if kind == "audio":
            path = os.path.join(adir, name)
            os.replace(tmp, path)                 # never a half file under a real name
            # WHICH STRETCH OF TEXT THIS RECORDING IS OF.  Given, the file
            # joins the book's list of recordings and covers those
            # subparagraphs; not given, it is the whole book's narration and
            # replaces what was there, which is what this door has always
            # done and what a book recorded in one sitting still wants.
            first = (self.query.get("from") or [""])[0].strip()
            last = (self.query.get("to") or [""])[0].strip()
            recs = list(b.narrations)
            if first or last or len(recs) > 1:
                keep = [{"id": r["id"], "audio": r["audio_rel"],
                         "transcript": r["transcript_rel"],
                         "from": r["from"], "to": r["to"]}
                        for r in recs if r["audio_rel"] != "audio/" + name]
                keep.append({"id": narration_id(keep), "audio": "audio/" + name,
                             "transcript": "", "from": first, "to": last})
                set_narrations(b, keep)
            else:
                set_book_meta(b.dir, audio="audio/" + name)
            # A FILE THAT CANNOT BE ALIGNED YET STILL GETS TIMES.  With a
            # stretch of text named and no transcript to align against, the
            # recording is shared out over that stretch in proportion to the
            # length of each subparagraph -- so it plays from the moment it
            # lands, and what drifts is nudged by ear instead of waiting for a
            # transcript that may never be written.  Only where nothing there
            # has a time yet: a guess never pushes out somebody's work.
            guessed, guess_log = 0, ""
            fresh = booklib.Book(b.dir)
            rec = fresh.narration(keep[-1]["id"]) if (first or last) else None
            if rec and not (rec["transcript"] and os.path.exists(rec["transcript"])):
                gok, guess_log, _gerr = self._run_steps(
                    [("estimate", [os.path.join(LIB, "timestamp.py"), "--spread",
                                   "--narration", rec["id"]], b.dir)])
                m = re.search(r"spread [\d.]+ s of \S+ over the (\d+)", guess_log or "")
                guessed = int(m.group(1)) if (gok and m) else 0
            # the reader has the audio's address baked in: rebuilt at once,
            # so that with the audio alone the timings can be stamped by hand
            ok, log, err = self._rebuild(b)
            st = make_index.stats(b)
            return self.send_json({"ok": True, "file": name, "bytes": got,
                                   "audio": "audio/" + name, "rebuilt": ok,
                                   "log": (guess_log + "\n" + log).strip(),
                                   "spread": guessed,
                                   "error": err, "timed": st.get("timed", 0),
                                   "subs": st.get("subs", 0)})
        try:
            return self._narration_import(b, tmp)
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass

    def _narration_import(self, b, path):
        """A narration file -- the export's zip: the audio, timings.json, the
        transcript, a manifest -- unpacked into its places, then the reader
        rebuilt.  The times inside take over; the old timings.json is kept."""
        try:
            z = zipfile.ZipFile(path)
        except zipfile.BadZipFile:
            return self.send_json({"ok": False, "error": "that is not a narration file "
                                   "(the export makes a zip; this is not one)"}, 400)
        log = []
        with z:
            names = {os.path.basename(n): n for n in z.namelist() if not n.endswith("/")}
            man = {}
            if "manifest.json" in names:
                try:
                    man = json.loads(z.read(names["manifest.json"]).decode("utf-8"))
                except Exception:
                    man = {}
            if man.get("book") and man["book"] != b.slug:
                return self.send_json({"ok": False, "error": "this narration is for the book "
                                       "'%s', not for %s" % (man["book"], b.slug)}, 400)
            audio = man.get("audio") if man.get("audio") in names else next(
                (n for n in names if os.path.splitext(n)[1].lower() in AUDIO_EXTS), None)
            tr = man.get("transcript") if man.get("transcript") in names else next(
                (n for n in names if n.startswith("transcript.")
                 and os.path.splitext(n)[1].lower() in (".txt", ".srt", ".vtt", ".json")), None)
            has_times = "timings.json" in names
            if not audio and not has_times:
                return self.send_json({"ok": False, "error": "nothing usable inside: no audio "
                                       "file and no timings.json"}, 400)
            adir = os.path.join(b.dir, "audio")
            os.makedirs(adir, exist_ok=True)
            fields = {}
            if audio:
                safe = re.sub(r"[^A-Za-z0-9._ -]", "_", audio).strip(" ._") or "narration"
                dst = os.path.join(adir, safe)
                with z.open(names[audio]) as src, open(dst + ".part", "wb") as out:
                    shutil.copyfileobj(src, out, 1 << 20)
                os.replace(dst + ".part", dst)
                fields["audio"] = "audio/" + safe
                log.append("audio: audio/%s (%.1f MB)" % (safe, os.path.getsize(dst) / 1e6))
            if tr:
                ext = os.path.splitext(tr)[1].lower()
                dst = os.path.join(adir, "transcript" + ext)
                with z.open(names[tr]) as src, open(dst, "wb") as out:
                    shutil.copyfileobj(src, out)
                fields["transcript"] = "audio/transcript" + ext
                log.append("transcript: audio/transcript" + ext)
            if has_times:
                data = z.read(names["timings.json"])
                try:
                    n_subs = len((json.loads(data.decode("utf-8")) or {}).get("subs") or {})
                except Exception:
                    return self.send_json({"ok": False, "error": "the timings.json inside is "
                                           "not readable"}, 400)
                if os.path.isfile(b.timings):
                    kept = os.path.join(adir, "timings.before-import.json")
                    shutil.copy(b.timings, kept)
                    log.append("the previous timings.json is kept as audio/timings.before-import.json")
                tmp = pathlock.tmp(b.timings)
                with open(tmp, "wb") as out:
                    out.write(data)
                os.replace(tmp, b.timings)
                log.append("timings.json: %d subparagraphs%s" % (
                    n_subs, " (from %s)" % man.get("exported", "")[:10] if man.get("exported") else ""))
        if fields:
            set_book_meta(b.dir, **fields)
        ok, rlog, err = self._rebuild(b)
        st = make_index.stats(b)
        return self.send_json({"ok": ok, "log": "\n".join(log) + "\n" + rlog, "error": err,
                               "rebuilt": ok, "timed": st.get("timed", 0),
                               "subs": st.get("subs", 0)})

    def _narration_restore(self):
        """Point the book at a narration found where an earlier layout kept
        it.  The times already in timings.json (and the .tex) are kept:
        nothing is re-aligned, the reader is simply rebuilt with the audio."""
        b = self._narration_book()
        if not b:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        try:
            want = (self._json_body() or {}).get("path")
        except Exception:
            want = None
        hit = next((c for c in narration_candidates(b) if c["path"] == want), None)
        if not hit:
            return self.send_json({"ok": False, "error": "that is not one of the files found; "
                                   "the list may have changed -- reopen the panel"}, 400)
        abspath = os.path.join(ROOT, hit["path"])
        rel = os.path.relpath(abspath, b.dir).replace(os.sep, "/")
        set_book_meta(b.dir, audio=rel)
        ok, log, err = self._rebuild(b)
        st = make_index.stats(b)
        return self.send_json({"ok": ok, "log": "audio: %s\n%s" % (rel, log), "error": err,
                               "rebuilt": ok, "audio": rel,
                               "timed": st.get("timed", 0), "subs": st.get("subs", 0)})

    def _sub_labels(self, b, subkeys=False):
        """Every subparagraph of the book in reading order: its label, the
        printed number of its chapter in Latin digits, and the two together,
        "2:4.3" -- the name no other subparagraph answers to (a label alone
        is unique only within its chapter), which is what the reader's
        outline writes when somebody says which stretch a recording covers.
        With `subkeys`, also the key timings.json files its times under.
        """
        try:
            import texparse as T
            chapters = T.parse_book(b.main, b.lang)
        except Exception:
            return []
        out = []
        for ch in chapters:
            for pp in ch.paragraphs:
                for s in pp.subs:
                    e = {"label": s.num, "chapter": T.chapter_of(s), "key": T.qualified(s)}
                    if subkeys:
                        e["subkey"] = tstamp.subkey(s)
                    out.append(e)
        return out

    def _region_error(self, b, first, last, labels=None):
        """None when `first` and `last` name a stretch of this book -- either
        end a label, "4.3", or a label with its chapter, "2:4.3" -- and
        otherwise what is wrong with them, said so it can be shown."""
        import texparse as T
        labels = self._sub_labels(b) if labels is None else labels
        try:
            T.region_bounds([(e["chapter"], e["label"]) for e in labels], first, last)
        except ValueError as e:
            return str(e)
        return None

    def _narration_spread(self):
        """A recording with no transcript, shared out over the text it covers.

        The stretch is known and so is how long the file runs, so every
        subparagraph in it can be given a slice in proportion to its own
        length: a first guess to play and to nudge with `edit times`, rather
        than a recording that sits there until somebody writes a transcript.
        The times say what they are -- `spread`, at a low confidence -- so a
        real alignment later replaces them without being asked twice.
        """
        b = self._narration_book()
        if not b:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        try:
            opts = self._json_body()
        except Exception:
            opts = {}
        cmd = [os.path.join(LIB, "timestamp.py"), "--spread"]
        want = str(opts.get("narration") or "").strip()
        if want:
            if not b.narration(want):
                return self.send_json({"ok": False, "error":
                                       "no recording called %r here" % want}, 400)
            cmd += ["--narration", want]
        if opts.get("force"):
            cmd.append("--force")
        self._step_failed = None
        ok, log, err = self._run_steps(
            [("estimate", cmd, b.dir),
             ("reader", [os.path.join(LIB, "tex2html.py")], b.dir),
             ("library page", [os.path.join(LIB, "make_index.py")], ROOT)])
        if not ok and self._step_failed == ("estimate", tstamp.REAL_TIMES):
            # nothing was written.  `real_times` is what the page offers its box on; the tool's own sentence names
            # an option of the terminal, so the page is told in words of its own.
            m = re.search(r"covers (\d+) subparagraphs? already timed for real \(([^)]*)\)", log or "")
            which = " (%s of them: %s)" % m.groups() if m else ""
            return self.send_json({"ok": False, "real_times": True, "log": "", "error":
                                   "Some of the text this recording covers already has real times, set by hand or found by "
                                   "an alignment%s. Tick the box to lay the guess over them." % which})
        st = make_index.stats(b)
        m = re.search(r"spread [\d.]+ s of \S+ over the (\d+)", log or "")
        self.send_json({"ok": ok, "log": log, "error": err,
                        "spread": int(m.group(1)) if m else 0,
                        "subs": st.get("subs", 0), "timed": st.get("timed", 0)})

    def _narration_region(self):
        """Which stretch of the text a recording covers -- the from/to a
        panel row carries.  The times already measured are not touched: what
        changes is which subparagraphs the next align will re-time."""
        b = self._narration_book()
        if not b:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        body = self._json_body() or {}
        want = str(body.get("id") or "").strip()
        recs = list(b.narrations)
        hit = next((r for r in recs if r["id"] == want), None)
        if not hit:
            return self.send_json({"ok": False, "error":
                                   "no recording called %r here" % want}, 400)
        keep = []
        for r in recs:
            rec = {"id": r["id"], "audio": r["audio_rel"],
                   "transcript": r["transcript_rel"], "from": r["from"], "to": r["to"]}
            if r["id"] == want:
                rec["from"] = str(body.get("from") or "").strip()
                rec["to"] = str(body.get("to") or "").strip()
                bad = self._region_error(b, rec["from"], rec["to"])
                if bad:
                    return self.send_json({"ok": False, "error": bad}, 400)
                if "transcript" in body:
                    rec["transcript"] = str(body.get("transcript") or "").strip()
            keep.append(rec)
        out = set_narrations(b, keep)
        ok, log, err = self._rebuild(b)
        return self.send_json({"ok": ok, "narrations": out, "log": log, "error": err})

    def _narration_remove(self):
        """Take a recording off the book.  The FILE STAYS on the shelf -- a
        recording cannot be made again, and this door is for saying "this one
        is not part of the book", not for throwing work away."""
        b = self._narration_book()
        if not b:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        want = str((self._json_body() or {}).get("id") or "").strip()
        recs = list(b.narrations)
        if not any(r["id"] == want for r in recs):
            return self.send_json({"ok": False, "error":
                                   "no recording called %r here" % want}, 400)
        keep = [{"id": r["id"], "audio": r["audio_rel"],
                 "transcript": r["transcript_rel"], "from": r["from"], "to": r["to"]}
                for r in recs if r["id"] != want]
        if keep:
            out = set_narrations(b, keep)
        else:
            out = []
            set_book_meta(b.dir, audio=None, transcript=None, narrations=[])
        ok, log, err = self._rebuild(b)
        return self.send_json({"ok": ok, "narrations": out, "log": log, "error": err})

    def _narration_export(self):
        """One file -- the audio, timings.json, the transcript, a manifest --
        to keep with the book or to hand to another reader of the edition."""
        b = self._narration_book()
        if not b or not b.has_audio:
            return self.send_json({"ok": False, "error": "there is no narration to export"}, 404)
        ti = timings_info(b)
        aname = os.path.basename(b.audio)
        tname = os.path.basename(b.transcript) if b.has_transcript else None
        manifest = {"format": NARR_FORMAT, "software": NAME, "book": b.slug,
                    "title": b.title, "title_latin": b.title_latin,
                    "audio": aname, "transcript": tname,
                    "timings": "timings.json" if ti["subs"] else None,
                    "subs": ti["subs"], "manual": ti["manual"],
                    "exported": time.strftime("%Y-%m-%dT%H:%M:%S")}
        fd, tmp = scratch.mkstemp(prefix="parseh-narration-", suffix=".zip")
        os.close(fd)
        try:
            with zipfile.ZipFile(tmp, "w") as z:
                z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=1),
                           compress_type=zipfile.ZIP_DEFLATED)
                z.write(b.audio, aname, compress_type=zipfile.ZIP_STORED)   # already compressed
                if ti["subs"]:
                    z.write(b.timings, "timings.json", compress_type=zipfile.ZIP_DEFLATED)
                if tname:
                    z.write(b.transcript, tname, compress_type=zipfile.ZIP_DEFLATED)
            self._send_file(tmp, "application/zip", "%s-narration.zip" % b.slug)
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass

    def _send_file(self, path, ctype, download_name, unlink=False):
        """`unlink`: the file is a temporary one, taken off the disk once it is open (where the system allows an
        open file to be removed; elsewhere the caller removes it after)."""
        size = os.path.getsize(path)
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(size))
        self.send_header("Content-Disposition", savename.disposition(download_name))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self._head:
            return
        with open(path, "rb") as f:
            if unlink and os.name != "nt":
                _unlink_quietly(path)
            try:
                self._pour(f, size)
            except GONE:
                self.close_connection = True
                self._failed = True

    def _run_steps(self, steps):
        """The lib/ tools, one after another, under this same interpreter;
        the first failure stops the run and names itself."""
        log = []
        for what, c, cwd in steps:
            log.append("== " + what)
            try:
                r = inproc.run_python(c[0], c[1:], cwd=cwd, text=True, timeout=3600)
            except Exception as e:
                log.append("%s: %s" % (os.path.basename(c[0]), e))
                return False, "\n".join(log), "%s did not run" % what
            log.append((r.stdout + r.stderr).strip())
            if r.returncode:
                self._step_failed = (what, r.returncode)
                return False, "\n".join(log), "%s failed (%s)" % (what, os.path.basename(c[0]))
            if c[0].endswith("timestamp.py"):
                pathlock.synctouch.touch(cwd)       # a program wrote the times in the book: it tells the change log nothing
        return True, "\n".join(log), ""

    def _rebuild(self, b):
        """What every change to the narration ends with: the .tex comments
        from timings.json when there is one, then the reader, then the
        library page."""
        steps = []
        if os.path.isfile(b.timings):
            steps.append(("times from timings.json",
                          [os.path.join(LIB, "timestamp.py"), "--from-sidecar"], b.dir))
        steps += [("reader", [os.path.join(LIB, "tex2html.py")], b.dir),
                  ("library page", [os.path.join(LIB, "make_index.py")], ROOT)]
        return self._run_steps(steps)

    def _narration_transcript(self):
        """The transcript with its timestamps, saved beside the audio.

        ONE RECORDING'S, when ?narration= names one: audio/transcript-<id>.<ext>,
        written into that record rather than into the book.  A book recorded in
        parts has a transcript per part -- the aligner has always preferred a
        record's own over the book's scalars, books.py has always read the
        field, and __narration/region has always persisted it -- and this was
        the one door that could not write one, so every row's `align` was dead
        for ever and the panel offered a book-wide transcript for a thing that
        is not book-wide.  Without the parameter it stays exactly as it was:
        audio/transcript.<ext> and book.json's scalar.
        """
        b = self._narration_book()
        if not b:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        raw = (self.query.get("name") or [""])[0]
        ext = os.path.splitext(raw)[1].lower()
        if ext not in (".txt", ".srt", ".vtt", ".json"):
            ext = ".txt"
        nid = (self.query.get("narration") or [""])[0].strip()
        rec = b.narration(nid) if nid else None
        if nid and not rec:
            return self.send_json({"ok": False,
                                   "error": "no recording called %r here" % nid}, 400)
        text = self._raw.decode("utf-8-sig", errors="replace").strip()
        if not text:
            return self.send_json({"ok": False, "error": "the transcript is empty"}, 400)
        adir = os.path.join(b.dir, "audio")
        os.makedirs(adir, exist_ok=True)
        stem = ("transcript-" + nid) if nid else "transcript"
        path = os.path.join(adir, stem + ext)
        tmp = path + ".part"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        try:
            segs = tstamp.parse_transcript(tmp)
        except Exception as e:
            segs = []
            err = str(e)
        else:
            err = ""
        if not segs:
            os.unlink(tmp)
            return self.send_json(
                {"ok": False, "error": "no timestamps found in it" + (": " + err if err else "")
                 + " -- it must carry clock lines (0:00, 1:23:45), .srt/.vtt cues, "
                 "or whisper's segments"}, 400)
        os.replace(tmp, path)
        for old in (".txt", ".srt", ".vtt", ".json"):   # one transcript, not four
            if old != ext:
                try:
                    os.unlink(os.path.join(adir, stem + old))
                except OSError:
                    pass
        rel = "audio/" + stem + ext
        if rec:
            # into the record, through the one writer of the list, so the
            # scalars stay true to the first recording as they always have.
            # Built from transcript_rel throughout -- `transcript` is the
            # absolute path and is None where there is none, and mixing the
            # two is how a relative field ends up holding an absolute path.
            set_narrations(b, [{"id": r["id"], "audio": r["audio_rel"],
                                "transcript": rel if r["id"] == rec["id"]
                                              else r["transcript_rel"],
                                "from": r["from"], "to": r["to"]}
                               for r in b.narrations])
        else:
            set_book_meta(b.dir, transcript=rel)
        self.send_json({"ok": True, "file": stem + ext, "narration": nid,
                        "segments": len(segs), "span": round(segs[-1][1], 1)})

    def _narration_status(self):
        b = self._narration_book()
        if not b:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        st = make_index.stats(b)

        def finfo(declared, path):
            # WHETHER THIS FILE IS THERE, asked of this file.  It used to be
            # b.has_audio, which is true when ANY recording is there: a book
            # recorded in parts whose first file was missing then had its size
            # read off that missing path, and the FileNotFoundError was a 500
            # that took the narration panel and the download sheet with it.
            there = bool(path) and os.path.isfile(path)
            return {"declared": declared, "path": declared, "exists": there,
                    "bytes": os.path.getsize(path) if there else 0}
        audio = finfo(b.meta.get("audio"), b.audio)
        tr = finfo(b.meta.get("transcript"), b.transcript)
        if b.has_transcript:
            try:
                segs = tstamp.parse_transcript(b.transcript)
                tr["segments"] = len(segs)
                tr["span"] = round(segs[-1][1], 1) if segs else 0
            except Exception:
                tr["segments"] = 0
        labels = self._sub_labels(b, subkeys=True)
        def nrec(n):
            there = bool(n["audio"] and os.path.exists(n["audio"]))
            # has_transcript is written either way, never left absent: a panel
            # that reads three fields to decide whether a row may be aligned
            # cannot tell "no transcript" from "the server did not say"
            out = {"id": n["id"], "audio": n["audio_rel"],
                   "transcript": n["transcript_rel"],
                   "from": n["from"], "to": n["to"], "exists": there,
                   "bytes": os.path.getsize(n["audio"]) if there else 0,
                   "timed": 0, "has_transcript": False, "segments": 0}
            if n["transcript"] and os.path.exists(n["transcript"]):
                out["has_transcript"] = True
                try:
                    segs = tstamp.parse_transcript(n["transcript"])
                    out["segments"] = len(segs)
                    # what the row says about it: "42 timestamps over 1:12:30"
                    out["span"] = round(segs[-1][1], 1) if segs else 0
                except Exception:
                    out["segments"] = 0
            return out

        # HOW MANY SUBPARAGRAPHS EACH RECORDING HAS TIMED.  By the sidecar's
        # "n" where it is there, and BY REGION where it is not -- which is the
        # common case and not an odd one.  timestamp.py attributes a time only
        # once a book has more than one recording, and the hand-stamping door
        # (__save/subtimes.json) never attributes at all, so the times of a
        # book's first recording carry no id and every time stamped by ear is
        # unattributed for ever.  Counting only by "n" therefore reported 0
        # against a recording that plainly plays, beside a summary saying most
        # of the book was timed -- two numbers on one panel contradicting each
        # other.  Falling back to the region is not a guess: it is what the
        # reader itself does to decide which file to play (narrFor), and the
        # ordered label list is already in hand for the pickers.
        # WHERE EACH STRETCH IS, read the way the aligner reads it
        # (texparse.region_bounds): an end named with its chapter, "2:4.3", is
        # exactly one subparagraph, and a bare label the first or the last
        # wearing it.  A stretch that names a label the book no longer has
        # has no span, and its row says so rather than counting against
        # somebody else's subparagraphs.
        import texparse as T
        pairs = [(e["chapter"], e["label"]) for e in labels]
        spans, span_of = [], {}
        for n in b.narrations:
            try:
                lo, hi = T.region_bounds(pairs, n["from"], n["to"])
            except ValueError:
                continue
            spans.append((n["id"], lo, hi))
            span_of[n["id"]] = (lo, hi)
        # a timed subparagraph is found by the key its time is filed under,
        # which is unique; the label it also carries is not
        at_key = {e["subkey"]: i for i, e in enumerate(labels)}
        # HOW BIG EACH STRETCH IS, so a row can say "21 of 21 timed" rather
        # than a count with nothing to measure it against, and how many of its
        # times were stamped by ear -- which is what a reader wants to know
        # before letting an alignment start over on top of them.
        size = {i: (hi - lo + 1) for i, lo, hi in spans}
        timed, hand = {}, {}
        try:
            with open(b.timings, encoding="utf-8") as f:
                for key, rec in (json.load(f).get("subs") or {}).items():
                    if not isinstance(rec, dict) or rec.get("t0") is None:
                        continue
                    # "N OF M TIMED" IS ABOUT THOSE M SUBPARAGRAPHS.  A time
                    # counts for a recording only inside the stretch it
                    # covers: by the id it carries, or -- carrying none -- by
                    # being inside exactly one stretch.  Not a time filed
                    # under a key the book no longer has (its text changed
                    # since; the build writes nothing from it), and not one a
                    # recording's id carries elsewhere -- an estimate once
                    # spread over a stretch read too widely, which made nine
                    # recordings of chapter 1 claim times in chapters 3 to 5.
                    at = at_key.get(key)
                    if at is None:
                        continue
                    hit = [i for i, lo, hi in spans if lo <= at <= hi]
                    nid = rec.get("n") or ""
                    whose = (nid if nid in hit else "") if nid else \
                        (hit[0] if len(hit) == 1 else "")
                    if whose:
                        timed[whose] = timed.get(whose, 0) + 1
                        if rec.get("src") == "manual":
                            hand[whose] = hand.get(whose, 0) + 1
        except (OSError, ValueError):
            pass
        narrs = []
        for n in b.narrations:
            r = nrec(n)
            r["timed"] = timed.get(n["id"], 0)
            r["subs"] = size.get(n["id"], 0)
            r["manual"] = hand.get(n["id"], 0)
            # the subparagraphs it covers, first and last, as indices into
            # `labels` (null when its ends name nothing in this book): what
            # the reader's outline marks each chapter with
            r["lo"], r["hi"] = span_of.get(n["id"], (None, None))
            narrs.append(r)
        self.send_json({
            "ok": True, "slug": b.slug, "title_latin": b.title_latin,
            "audio": audio, "transcript": tr,
            "narrations": narrs,
            "labels": [{k: v for k, v in e.items() if k != "subkey"} for e in labels],
            # WHAT EACH OF THE THREE DOWNLOADS CARRIES, summed from what
            # lib/bundle.py will pack: the download sheet says how big each
            # is, and "all of it" is every recording under audio/ -- not the
            # first one, which is all `audio` above is about
            "bundle": {m: bundle.payload("book", b.dir, m) for m in bundle.MODES},
            "timings": timings_info(b), "candidates": narration_candidates(b),
            "built": bool(st.get("built")), "subs": st.get("subs", 0),
            "timed": st.get("timed", 0),
            "audio_dir": "books/%s/audio/" % b.rel_from_books(),
            "tools": {"rapidfuzz": importlib.util.find_spec("rapidfuzz") is not None,
                      "ffmpeg": have_ffmpeg(), "python": sys.executable}})

    def _narration_align(self):
        """lib/timestamp.py, then the reader and the library page -- what the
        command line does, from a button."""
        b = self._narration_book()
        if not b:
            return self.send_json({"ok": False, "error": "no book here"}, 404)
        try:
            opts = self._json_body()
        except Exception:
            opts = {}
        # WHICH FILES THIS RUN NEEDS.  Aligning one recording asks after that
        # recording's own audio and transcript: the book-wide scalars name the
        # FIRST one, and judging a second by them refused a run whose files
        # were both sitting there.
        asked = str(opts.get("narration") or "").strip()
        rec = b.narration(asked) if asked else None
        if rec:
            have_audio = bool(rec["audio"] and os.path.exists(rec["audio"]))
            have_tr = bool(rec["transcript"] and os.path.exists(rec["transcript"]))
        else:
            have_audio, have_tr = b.has_audio, b.has_transcript
        if not have_audio or not have_tr:
            return self.send_json({"ok": False, "error": "the audio and the transcript "
                                   "both have to be there first"}, 400)
        # WHERE IT RUNS (a0.8.8): here, or on the paired computer the person chose; its reader and times come back
        if not self._runs_here("narration-align", {"narration": asked or None, "force": bool(opts.get("force"))},
                               "Align the narration of %s" % named(b.title_latin or b.title or os.path.basename(b.dir)),
                               syncjobs.book_unit(b.dir), opts):
            return None
        cmd = [os.path.join(LIB, "timestamp.py")]
        # one recording at a time: only the text it covers is re-timed, and
        # every other stretch keeps the times it has
        want = str(opts.get("narration") or "").strip()
        if want:
            if not b.narration(want):
                return self.send_json({"ok": False, "error":
                                       "no recording called %r here" % want}, 400)
            cmd += ["--narration", want]
        if opts.get("force"):
            cmd.append("--force")
        if not have_ffmpeg():
            cmd.append("--no-snap")
        ok, log, err = self._run_steps(
            [("align", cmd, b.dir),
             ("reader", [os.path.join(LIB, "tex2html.py")], b.dir),
             ("library page", [os.path.join(LIB, "make_index.py")], ROOT)])
        st = make_index.stats(b)
        self.send_json({"ok": ok, "log": log, "error": err,
                        "subs": st.get("subs", 0), "timed": st.get("timed", 0)})

    def _shutdown(self):
        RUN["again"] = False             # a stop is a stop, not a re-bind
        self.send_json({"ok": True, "stopping": True})
        # answer first, then stop from another thread so the reply is delivered
        threading.Thread(target=self.server.shutdown, daemon=True).start()

    # ------------------------------------------------------------ the settings
    def _settings(self, method, path):
        """/settings/ -- the section, its Network page, and the four things
        that page does.  Who may do each of them is decided here and not in
        the page: a page is a suggestion, and a rule that lives in one is no
        rule at all."""
        if path in ("/settings", "/settings/index.html"):
            return self._redirect("/settings/")
        if path == "/settings/":
            if method != "GET":
                return self._method_not_allowed()
            import analysispage
            return self.send_html(settingspage.hub(dict_tags(), updatepage.door_tags(ROOT),
                                                   speechpage.door_tags(),
                                                   arasaacpage.door_tags(),
                                                   analysispage.door_tags(),
                                                   languagespage.door_tags()))
        if path in ("/settings/network", "/settings/network/index.html"):
            return self._redirect("/settings/network/")
        if path == "/settings/network/":
            if method != "GET":
                return self._method_not_allowed()
            return self.send_html(settingspage.network_page(self._network_state()))
        if path in ("/settings/reading-help", "/settings/reading-help/index.html"):
            return self._redirect(READING_HELP)
        if path == READING_HELP:
            if method != "GET":
                return self._method_not_allowed()
            return self.send_html(lookuppage.page(self._reading_state(), reading_jobs(),
                                                  queues_now()))
        if path in ("/settings/update", "/settings/update/index.html"):
            return self._redirect(UPDATE_PAGE)
        if path == UPDATE_PAGE:
            if method != "GET":
                return self._method_not_allowed()
            return self.send_html(updatepage.page(updater.plan(ROOT), updater.settings(ROOT),
                                                  updater.state(ROOT), self._where(),
                                                  update_fetch_now(),
                                                  copies=updater.content_copies(ROOT),
                                                  packages=self._env_packages()))
        if path in ("/settings/speech", "/settings/speech/index.html"):
            return self._redirect(SPEECH_PAGE)
        if path == SPEECH_PAGE:
            if method != "GET":
                return self._method_not_allowed()
            return self.send_html(speechpage.page(reading_jobs()["speech"], self._where(),
                                                  self._whose_device()))
        if path in ("/settings/about", "/settings/about/index.html"):
            return self._redirect("/settings/about/")
        if path == "/settings/about/":
            if method != "GET":
                return self._method_not_allowed()
            import aboutpage
            return self.send_html(aboutpage.page(self._where()))
        if path in ("/settings/lm-likelihood", "/settings/lm-likelihood/index.html"):
            return self._redirect(lmlikelihoodpage.PAGE)
        if path == lmlikelihoodpage.PAGE:
            if method != "GET":
                return self._method_not_allowed()
            return self.send_html(lmlikelihoodpage.page(self._where()))
        if path == LATEX_PAGE.rstrip("/"):
            return self._redirect(LATEX_PAGE)
        if path == LATEX_PAGE:
            if method != "GET":
                return self._method_not_allowed()
            return self.send_html(latexpage.page(self._where()))
        if path == PROMPTS_PAGE.rstrip("/"):
            return self._redirect(PROMPTS_PAGE)
        if path == PROMPTS_PAGE:
            if method != "GET":
                return self._method_not_allowed()
            return self.send_html(promptspage.page(self._where()))
        if path == LANGUAGES_PAGE.rstrip("/"):
            return self._redirect(LANGUAGES_PAGE)
        if path == LANGUAGES_PAGE:
            if method != "GET":
                return self._method_not_allowed()
            return self.send_html(languagespage.page(self._where()))
        if path == ANALYSIS_PAGE.rstrip("/"):
            return self._redirect(ANALYSIS_PAGE)
        if path == ANALYSIS_PAGE:
            if method != "GET":
                return self._method_not_allowed()
            import analysispage
            return self.send_html(analysispage.page(self._where(), self._whose_device()))
        if path == SENTMODEL_PAGE.rstrip("/"):
            return self._redirect(SENTMODEL_PAGE)
        if path == SENTMODEL_PAGE:
            if method != "GET":
                return self._method_not_allowed()
            import sentmodelpage
            return self.send_html(sentmodelpage.page(self._where(), self._whose_device()))
        if path == ARASAAC_PAGE.rstrip("/"):
            return self._redirect(ARASAAC_PAGE)
        if path == ARASAAC_PAGE:
            if method != "GET":
                return self._method_not_allowed()
            return self.send_html(arasaacpage.page(self._where(), self._whose_device()))
        picture = ARASAAC_PICTURE.match(path)
        if picture:
            if method not in ("GET", "HEAD"):
                return self._method_not_allowed()
            return self._arasaac_picture(picture.group(1))
        if path == BACKUPS_PAGE.rstrip("/"):
            return self._redirect(BACKUPS_PAGE)
        if path == BACKUPS_PAGE:
            if method != "GET":
                return self._method_not_allowed()
            return self.send_html(backupspage.page(self._where()))
        if path == DEVICES_PAGE.rstrip("/"):
            return self._redirect(DEVICES_PAGE)
        if path == DEVICES_PAGE or DEVICES_QUESTION.match(path) or DEVICES_DIFF.match(path):
            if method != "GET":
                return self._method_not_allowed()
            return self._devices_page(path)
        if path == SKILLS_PAGE.rstrip("/"):
            return self._redirect(SKILLS_PAGE)
        if path == SKILLS_PAGE:
            if method != "GET":
                return self._method_not_allowed()
            return self.send_html(skillspage.page(self._where()))
        if path.startswith("/settings/api/") and method == "POST":
            # WHO MAY IS A PROPERTY OF THE SETTING (TO-DO §11.10, the owner,
            # 2026-09-24), and the table in lib/settingspage.py says it for
            # every route here -- asked before anything is done.  A phone may
            # read the Network page (it is useful to see which door let you in
            # from the device that came through it), but one device that has
            # been let in must never be able to let the whole network in, or
            # to move the port out from under the others.  A route the table
            # does not name is refused for everybody.
            refused = self._refused(path)
            if refused:
                return refused
        if path == "/settings/api/ping":
            # THE ONE ROUTE A MOVING PAGE KNOCKS AT.  After a re-bind the
            # page that saved is on an address that no longer answers; it
            # asks here, at each address the save named, until one does.
            if method != "GET":
                return self._method_not_allowed()
            return self.send_json({"ok": True, "port": RUN["port"]})
        if path == self.PAIR_ROUTE:
            if method != "POST":
                return self._method_not_allowed()
            return self._pair()
        if path in ("/settings/api/speech/save", "/settings/api/speech/select-model"):
            if method != "POST":
                return self._method_not_allowed()
            import speechconfig
            try:
                body = self._json_body()
                if path.endswith('/select-model'):
                    if not isinstance(body, dict) or set(body) != {'language', 'model'}:
                        raise ValueError('Choose a language and a listed speech model.')
                    preferences = speechconfig.select(body['language'], body['model'])
                else:
                    preferences = speechconfig.save(body)
            except ValueError as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
            except OSError:
                return self.send_json({"ok": False, "error": "The speech preference could not be saved."}, 500)
            return self.send_json({"ok": True, "preferences": preferences})
        if path == '/settings/api/speech/import-package':
            return self._method_not_allowed()
        if path in ("/settings/api/lm-likelihood/status", "/settings/api/lm-likelihood/save", "/settings/api/lm-likelihood/models",
                    "/settings/api/lm-likelihood/select", "/settings/api/lm-likelihood/install", "/settings/api/lm-likelihood/unload"):
            return self._likelihood_api(method, path)
        if path in UPDATE_ROUTES:
            return self._update_api(method, path)
        if path in LATEX_ROUTES:
            return self._latex_api(method, path)
        if path in PROMPTS_ROUTES:
            return self._prompts_api(method, path)
        if path in ANALYSIS_ROUTES:
            return self._analysis_api(method, path)
        if path in SENTMODEL_ROUTES:
            return self._sentmodel_api(method, path)
        if path in LANGUAGES_ROUTES:
            return self._languages_api(method, path)
        if path in ARASAAC_ROUTES:
            return self._arasaac_api(method, path)
        if path in SKILLS_ROUTES:
            return self._skills_api(method, path)
        if path in BACKUPS_ROUTES:
            return self._backups_api(method, path)
        if path in DEVICES_ROUTES:
            return self._devices_api(method, path)
        if path in DEVICES_MORE:
            if method != "POST":
                return self._method_not_allowed()
            code, out = devicespage.api(DEVICES_MORE[path], self._json_body(), self._where())
            return self.send_json(out, code)
        if path == "/settings/api/tasks/state":
            # WORK LEFT OPEN BY A RESTART (a0.7.5 P4.6, lib/tasksay.py), for the page that started it
            import tasksay
            kinds = [k for k in ",".join(self.query.get("kinds") or []).split(",") if k] or None
            return self.send_json({"ok": True, "tasks": tasksay.view(kinds)})
        if path == "/settings/api/tasks/act":
            if method != "POST":
                return self._method_not_allowed()
            import tasksay
            body = self._json_body()
            code, out = tasksay.act(str(body.get("task") or ""), str(body.get("do") or ""))
            return self.send_json(out, code)
        if path == "/settings/api/mobile-data":
            if method == "GET":
                return self.send_json({"ok": True, "on": bool(network.settings().get("mobile_resume"))})
            if method != "POST":
                return self._method_not_allowed()
            import metered
            body = self._json_body()
            if not isinstance(body.get("on"), bool):
                return self.send_json({"ok": False, "error": 'the body is {"on": true|false}'}, 400)
            network.save_mobile_resume(body["on"])
            metered.setting_changed()
            return self.send_json({"ok": True, "on": body["on"]})
        if path not in ("/settings/api/network", "/settings/api/code",
                        "/settings/api/forget"):
            return self._not_found()
        if method != "POST":
            return self._method_not_allowed()
        if path == "/settings/api/network":
            return self._settings_save()
        if path == "/settings/api/code":
            c = network.code(fresh=True)
            return self.send_json({"ok": True, "code": network.say_code(c["code"]),
                                   "said": _code_said(c)})
        if path == "/settings/api/forget":
            body = self._json_body()
            gone = network.forget("" if body.get("all") else body.get("id"))
            return self.send_json({"ok": True, "forgotten": gone})
        return self._not_found()

    def _speech_package_stream(self, length):
        import download
        import speechpackages
        import speechmodels
        model = (self.query.get('model') or [''])[0]
        try:
            if set(self.query) != {'model'} or len(self.query['model']) != 1:
                raise speechpackages.PackageError('Choose one model from Speech to text settings.')
            package = speechpackages.pin(model)
            if length != package['package_size'] or length > speechpackages.MAX_ARCHIVE:
                raise speechpackages.PackageError('This ZIP does not match the expected model package size.')
        except speechpackages.PackageError as e:
            self.close_connection = True
            return self.send_json({'ok': False, 'error': str(e)}, 400)
        # The same job entry and Stop action cover upload, verification, and
        # installation. An upload may never replace an active install.
        with _speech_start_lock(model), DECOMPOSITION_LOCK:
            previous = reading_job('speech', model)
            if previous and previous.get('running'):
                self.close_connection = True
                return self.send_json({'ok': False, 'error': 'This model is already being installed. Stop it first.'}, 409)
            cancel = threading.Event()
            state = {
                'running': True, 'say': 'Uploading the prepared model package…', 'error': '',
                'started': time.time(), 'phase': 'upload', 'done': 0, 'total': length,
                'stopped': False, 'waiting': False}
            reading_table('speech')[model] = state
            CANCELS[('speech', model)] = cancel
        # ZIP + extracted assets coexist during verification. Keep the previous
        # complete model and package intact until every new asset is checked.
        need = length + sum(size for _sha, size in package['files'].values())
        if disk_free(getstt.STT_DIR) < need:
            state.update(running=False, error='There is not enough disk space for this model package.')
            CANCELS.pop(('speech', model), None)
            self.close_connection = True
            return self.send_json({'ok': False, 'error': state['error']}, 507)
        timeout = self.connection.gettimeout()
        self.connection.settimeout(30)

        def release():
            # Let go before answering: a page that asks the moment the answer
            # arrives must not still see this upload as running.
            if reading_job('speech', model) is state and CANCELS.get(('speech', model)) is cancel:
                CANCELS.pop(('speech', model), None)
                state.update(running=False, finished=time.time())
        try:
            def progress(done, total, phase):
                state.update(done=done, total=total, phase=phase,
                             say='Uploading the prepared model package…' if phase == 'upload' else 'Checking the model package…')
                activity.progress(getattr(self, '_act', None), done=done, total=total, stage=phase)
            with getstt.using(model):
                speechpackages.import_stream(model, self.rfile, length, cancel=cancel, progress=progress)
                self._received()
                download.check(cancel)
            # Finish verification before starting the normal installer. It
            # verifies again while making a resumable local copy, uses the
            # same immutable catalogue, and gets the runtime when needed.
            download.check(cancel)
            PLANS.pop(('speech', model), None)
            answer, code = reading_start('speech', model, _import_cancel=cancel)
            release()
            return self.send_json(answer, code)
        except download.Cancelled:
            state.update(stopped=True, say='stopped')
            release()
            self.close_connection = True
            return self.send_json({'ok': False, 'error': 'Package import cancelled. The existing model is unchanged.'}, 409)
        except (speechpackages.PackageError, speechmodels.CatalogueError) as e:
            state['error'] = str(e)
            release()
            self.close_connection = True
            return self.send_json({'ok': False, 'error': str(e)}, 400)
        except (OSError, EOFError):
            state['error'] = 'The package upload or disk operation did not finish. Choose the package again to retry.'
            release()
            self.close_connection = True
            return self.send_json({'ok': False, 'error': state['error']}, 400)
        finally:
            self.connection.settimeout(timeout)
            # Once installation starts, it owns a fresh entry and event.
            release()

    def _likelihood_api(self, method, path):
        from lmgguf import ScoringError
        if method != "POST":
            return self._method_not_allowed()
        crossed = self._cross_site(path)
        if crossed:
            return self.send_json({"ok": False, "error": crossed}, 403)
        if len(self._body()) > 65536:
            return self.send_json({"ok": False, "error": "The scoring settings request is too large."}, 413)
        what = path.rsplit("/", 1)[-1]
        try:
            body = self._json_body()
            if what in ("status", "models", "install", "unload") and body:
                raise ScoringError("bad-config", "This action uses saved settings and accepts no overrides.")
            if what == "save":
                lmlikelihoodconfig.save(body)
            elif what == "select":
                if set(body) != {"id"}:
                    raise ScoringError("bad-config", "Select a model from the discovered host inventory.")
                lmlikelihoodconfig.select(body["id"])
            elif what == "models":
                return self.send_json(dict(lmlikelihoodconfig.inventory(), ok=True))
            elif what == "install":
                lmlikelihoodconfig.install()
            elif what == "unload":
                import lmlikelihood
                with sttjobs.LOCK:
                    tokens = [j["id"] for j in sttjobs.JOBS.values() if j.get("review_choice") == "likelihood" and j["state"] == sttjobs.CORRECTING]
                for token in tokens:
                    sttjobs.cancel_review(token)
                lmlikelihood.unload_all()
            elif what != "status":
                return self._not_found()
            return self.send_json(dict(lmlikelihoodconfig.status(settingspage.may("likelihood.worker", self._where())), ok=True))
        except ScoringError as e:
            return self.send_json({"ok": False, "code": e.code, "error": e.say}, 400)

    # ------------------------------------------------------------ updating Parseh
    def _update_api(self, method, path):
        """Settings > Updating Parseh (TO-DO §13.16).  Every POST here has
        been held to lib/settingspage.py's table already (_refused); the two
        reads are open to any device let in."""
        if path == "/settings/api/update/packages" and method == "GET":
            return self.send_json(dict(self._env_packages(), ok=True))
        if path in ("/settings/api/update/state", "/settings/api/update/plan"):
            if method != "GET":
                return self._method_not_allowed()
            if path == "/settings/api/update/plan":
                return self.send_json(dict(updater.plan(ROOT), ok=True))
            st = updater.state(ROOT)
            if st.get("phase") == "done":
                # a server that answers has started: the one step the helper
                # could not mark when the launcher's window starts it
                for s in st.get("steps") or []:
                    if s.get("id") == "start" and s.get("state") != "done":
                        s.update(state="done", detail="running again")
            return self.send_json(updatepage.state_json(
                {"candidate": updater.candidate(ROOT), "busy": updater.running(ROOT)},
                updater.settings(ROOT), st, update_fetch_now(), version.VERSION))
        if method != "POST":
            return self._method_not_allowed()
        # ONLY FROM PARSEH'S OWN PAGE.  An update replaces the program itself,
        # so a page on some other site, open in this computer's browser, must
        # not be able to send a zip and install it.  A browser sends such a
        # request without asking first only when it is text/plain or a form;
        # this door takes its own kind alone -- application/json, or a zip for
        # the upload -- which a browser sends to another site only after a
        # CORS question Parseh never answers yes to.  Where the browser says
        # where the request comes from, _dispatch has already held it to this
        # page's own site (lib/crosssite.py), as it does every write; that is
        # asked again here, so this door stays shut whoever calls it.
        crossed = self._cross_site(path)
        if crossed:
            return self.send_json({"ok": False, "error": crossed}, 403)
        if path == "/settings/api/update/check":
            s = updater.check(ROOT)
            if s.get("error"):
                return self.send_json({"ok": False, "error": s["error"],
                                       "detail": s.get("detail") or ""}, 502)
            return self.send_json({"ok": True, "latest": s["latest"]})
        if path == "/settings/api/update/daily":
            s = updater.save_settings(ROOT, daily=bool(self._json_body().get("on")))
            return self.send_json({"ok": True, "daily": s["daily"]})
        if path == "/settings/api/update/packages":
            # what environment.yml lists and this environment lacks, added
            # (lib/envpackages.py, TO-DO §5.3): the button a page that misses
            # one points to, instead of a pip command
            answer, status = envpackages.start()
            return self.send_json(answer, status)
        if path == "/settings/api/update/put-back":
            # the small files a kept update copied, put back (TO-DO §13.20)
            try:
                got = updater.put_back_content(ROOT, self._json_body().get("job"))
            except updater.Refused as e:
                return self.send_json({"ok": False, "error": str(e), "detail": e.detail}, 409)
            return self.send_json(dict(got, ok=True))
        refused = updater.installed(ROOT)["refused"]
        if refused:
            return self.send_json({"ok": False, "error": refused}, 409)
        if path == "/settings/api/update/fetch":
            info = updater.settings(ROOT).get("latest")
            if not info:
                return self.send_json({"ok": False, "error": "Ask GitHub first (Check now): "
                                       "there is nothing to download yet."}, 409)
            with UPDATE_LOCK:
                busy = UPDATE_FETCH.get("running")
            if not busy:
                update_fetch(info)
            return self.send_json({"ok": True})
        if path == "/settings/api/update/stop":
            with UPDATE_LOCK:
                ev = UPDATE_FETCH.get("cancel")
            if ev:
                ev.set()
            return self.send_json({"ok": True})
        if path == "/settings/api/update/discard":
            updater.discard(ROOT)
            return self.send_json({"ok": True})
        if path == "/settings/api/update/upload":
            return self._update_upload()
        if path == "/settings/api/update/apply":
            return self._update_apply()
        return self._not_found()

    @staticmethod
    def _env_packages():
        """{missing, job}: the packages this environment lacks, and the job
        adding them (Settings > Updating Parseh, #packages)."""
        try:
            lacking = envpackages.missing()
        except Exception:                   # noqa: BLE001 -- the page still draws
            lacking = []
        return {"missing": lacking, "job": envpackages.job()}

    def _cross_site(self, path):
        """Why this POST to the updater may not be from Parseh's own page, or
        None when it is (see _update_api): its own kind of body, and the
        check every write passes (lib/crosssite.py)."""
        want = "application/zip" if path == "/settings/api/update/upload" else "application/json"
        got = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if got != want:
            return "This asks for %s, and was sent as %s." % (want, got or "nothing")
        return crosssite.refusal(self.headers)

    def _update_upload(self):
        """A zip the person chose: onto the disk (a big one arrived spooled),
        checked against its own list of files, and made the candidate."""
        name = os.path.basename((self.query.get("name") or [""])[0])[:120] or "parseh.zip"
        inc = os.path.join(ROOT, updater.WORK, "incoming")
        os.makedirs(inc, exist_ok=True)
        dest = os.path.join(inc, "upload.zip.part")
        if self._spool:
            shutil.move(self._spool, dest)
        else:
            with open(dest, "wb") as f:
                f.write(self._raw)
        try:
            rec = updater.take(ROOT, dest, "zip", name)
        except updater.Refused as e:
            return self.send_json({"ok": False, "error": str(e), "detail": e.detail}, 400)
        return self.send_json({"ok": True, "candidate": rec})

    def _update_apply(self):
        """Write the job down, hand it over, answer, and stop -- the helper
        (lib/updater.py) does the rest and starts the server again."""
        body = self._json_body()
        if not RUN["port"]:
            # a test's own Server, not main's: nothing could start it again
            return self.send_json({"ok": False, "error": "This server was not started the way "
                                   "%s starts, so it cannot stop and start again for an "
                                   "update." % NAME}, 409)
        launcher = os.environ.get("PARSEH_LAUNCHER") == "1"
        cert = None
        if RUN["scheme"] == "https":
            own = network.own_cert()
            cert = list(own) if own else [os.path.join(TLS_DIR, "cert.pem"),
                                          os.path.join(TLS_DIR, "key.pem")]
        server = {"pid": os.getpid(), "exe": sys.executable,
                  "command": list(getattr(sys, "orig_argv", None) or [sys.executable] + sys.argv),
                  "restart": "launcher" if launcher else "self",
                  "pidfile": os.environ.get("SERVE_PIDFILE") or "",
                  "scheme": RUN["scheme"], "host": RUN["host"], "port": RUN["port"],
                  "cert": cert}
        try:
            job = updater.begin(ROOT, insist=bool(body.get("insist")),
                                back_to=body.get("from") or "", server=server)
        except updater.Refused as e:
            return self.send_json({"ok": False, "error": str(e), "insist": e.insist}, 409)
        if not launcher:
            try:
                updater.launch(ROOT, job)
            except OSError as e:
                updater.undo_begin(ROOT, job)
                why, detail = updater.plainly(e)
                return self.send_json({"ok": False, "detail": detail, "error": (
                    "The update could not be started: %s%s" % (why[:1].lower(), why[1:]))}, 500)
        print("%s: updating from %s to %s (%s); stopping to let it happen"
              % (NAME, job["from"], job["to"], job["direction"]), flush=True)
        self.send_json({"ok": True, "job": job["id"], "state": updater.state(ROOT)})
        RUN["again"] = False
        RUN["update"] = True
        httpd = self.server

        def stop():
            time.sleep(0.4)              # the answer on the wire before the socket goes
            httpd.shutdown()
        threading.Thread(target=stop, daemon=True).start()

    def _where(self):
        """Where the device asking is: lib/network.py's SELF, VPN, LAN or AWAY."""
        return network.where((self.client_address or ("",))[0])

    def _latex_api(self, method, path):
        """Settings -> LaTeX drawings (lib/latexpage.py).  A theme's export is
        a download, and a read; everything else is a POST, gated above."""
        what = LATEX_ROUTES[path]
        if what == "export":
            if method != "GET":
                return self._method_not_allowed()
            name = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("name", [""])[0]
            try:
                data = latexthemes.export_bytes(name)
            except latexthemes.ThemeError as e:
                return self.send_json({"ok": False, "error": str(e)}, 404)
            safe = re.sub(r"[^\w-]+", "-", name, flags=re.U).strip("-") or "theme"
            return self.send_bytes(data, "application/json; charset=utf-8", 200, {
                "Content-Disposition": "attachment; filename*=UTF-8''%s.parseh-theme.json"
                                       % urllib.parse.quote(safe)})
        if method != "POST":
            return self._method_not_allowed()
        code, out = latexpage.api(what, self._json_body(), self._where(), notes_libraries(),
                                  rename=studio.latexrename, used=latex_used)
        return self.send_json(out, code)

    def _prompts_api(self, method, path):
        """Settings -> Your prompts (lib/promptspage.py), and the row's menu.  A
        prompt's export is a download, and a read; everything else is a POST,
        gated above (lib/settingspage.py ROUTES)."""
        what = PROMPTS_ROUTES[path]
        if what == "export":
            if method != "GET":
                return self._method_not_allowed()
            return prompts.send_export(self, (self.query.get("id") or [""])[0])
        if method != "POST":
            return self._method_not_allowed()
        code, out = prompts.api(what, self._json_body())
        return self.send_json(out, code)

    def _skills_api(self, method, path):
        """Settings -> Skills for your chatbot (lib/skillspage.py): how each skill stands, and the zip of one, built
        now and stored nowhere.  Both are reads (lib/settingspage.py ROUTES): nothing here changes anything."""
        if method != "GET":
            return self._method_not_allowed()
        if SKILLS_ROUTES[path] == "state":
            return self.send_json(skillspage.view())
        name = (self.query.get("name") or [""])[0]
        if name not in skills.available():
            return self.send_json({"ok": False, "error": "%r is not a skill this Parseh makes" % name}, 404)
        try:
            data = skills.build(name).zip_bytes()
        except skills.SkillError as e:
            return self.send_json({"ok": False, "error": str(e)}, 500)
        return self.send_bytes(data, "application/zip", 200,
                               {"Content-Disposition": 'attachment; filename="%s.zip"' % name})

    def _backups_api(self, method, path):
        """Settings -> Backups (lib/backupspage.py, §13.19).  The days and the two downloads are reads (GET); reading
        a settings backup, loading it and loading everything are POSTs, gated above (lib/settingspage.py ROUTES)."""
        what = BACKUPS_ROUTES[path]
        if what in ("state", "settings", "everything"):
            if method != "GET":
                return self._method_not_allowed()
            if what == "state":
                return self.send_json(backupspage.state())
            try:
                if what == "settings":
                    made, name = configbackup.pack()
                else:
                    made, name, _notes = wholebackup.pack(self._whole_env(), version.VERSION)
            except (OSError, wholebackup.BackupError, configbackup.BackupError) as e:
                return self.send_json({"ok": False, "error": str(e)}, 500)
            try:
                return self.send_file(made, download_name=name)
            finally:
                try:
                    os.unlink(made)
                except OSError:
                    pass
        if method != "POST":
            return self._method_not_allowed()
        if what == "apply":
            body = self._json_body()
            got = configbackup.held(body.get("token"))
            if got is None:
                return self.send_json({"ok": False, "error": "that backup is no longer held here (an hour has "
                                                             "passed, or Parseh started again): choose it again"}, 410)
            choose = body.get("choose") if isinstance(body.get("choose"), dict) else {}
            try:
                out = configbackup.apply(got, choose)
            except (OSError, ValueError) as e:
                return self.send_json({"ok": False, "error": "your settings could not be written: %s" % e}, 500)
            return self.send_json(dict(out, ok=True))
        source = self._spool or self._raw
        if not source:
            return self.send_json({"ok": False, "error": "nothing to load: choose a backup zip"}, 400)
        if what == "read":
            try:
                got = configbackup.read(source)
            except configbackup.BackupError as e:
                return self.send_json({"ok": False, "error": str(e)}, 400)
            return self.send_json(dict(configbackup.plan(got), ok=True, token=configbackup.hold(got)))
        replace = (self.query.get("replace", ["0"])[0] or "") in ("1", "true", "yes")
        if not self._spool:
            # the whole backup is read from a file; a small one came in memory
            fd, tmp = scratch.mkstemp(prefix="parseh-upload-", suffix=".zip")
            with os.fdopen(fd, "wb") as f:
                f.write(source)
            source = tmp
        try:
            out = wholebackup.load(source, self._whole_env(), replace=replace)
        except wholebackup.BackupError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        finally:
            if not self._spool:
                os.unlink(source)
        return self.send_json(dict(out, ok=True), 201)

    def _app_holds(self, method, path):
        """/m/holds/api/<what> and /m/holds/stream/<unit>/<inner> (lib/appholds.py), in the app mode only."""
        import appholds
        if path.startswith(appholds.STREAM):
            if method not in ("GET", "HEAD"):
                return self._method_not_allowed()
            got = appholds.parse_stream(path)
            if got is None:
                return self._not_found()
            return appholds.serve_stream(self, got[0], got[1])
        if method not in ("GET", "HEAD", "POST"):
            return self._method_not_allowed()
        body = self._json_body() if method == "POST" else {}
        code, out = appholds.api("GET" if method == "HEAD" else method, path, self.query, body or {})
        return self.send_json(out, code)

    def _app_settings(self, method, path):
        """/m/settings/, a section's address, and its API (lib/appsettings.py), in the app mode only."""
        if path.startswith(appsettings.API):
            if path == appsettings.API + "backup-look":
                if method != "POST":
                    return self._method_not_allowed()
                source = self._spool or self._raw
                if not source:
                    return self.send_json({"ok": False, "error": "nothing came: choose a backup zip"}, 400)
                try:
                    out = appsettings.look(source, (self.query.get("name") or [""])[0])
                except ValueError as e:
                    return self.send_json({"ok": False, "error": str(e)}, 400)
                if self._spool:
                    self._spool = None              # taken: moved under .tmp/ and kept for the load
                return self.send_json(dict(out, ok=True))
            if path == appsettings.API + "backup-load":
                if method != "POST":
                    return self._method_not_allowed()
                body = self._json_body()

                def after(kind):
                    if kind in ("everything", "book"):
                        try:
                            self._write_library()
                        except Exception:           # noqa: BLE001 -- the library page is made again at the next start
                            traceback.print_exc()
                try:
                    tid = appsettings.load(body.get("token"), bool(body.get("replace")), self._whole_env(), after,
                                           again=body.get("again") or None)
                except KeyError as e:
                    return self.send_json({"ok": False, "error": str(e).strip("'\"")}, 410)
                return self.send_json({"ok": True, "task": tid}, 202)
            if method not in ("GET", "HEAD"):
                return self._method_not_allowed()
            code, out = appsettings.api("GET", path, self.query, {})
            return self.send_json(out, code)
        if method not in ("GET", "HEAD"):
            return self._method_not_allowed()
        m = re.fullmatch(r"/m/settings/(?:([a-z-]+)/)?", path)
        if not m:
            if re.fullmatch(r"/m/settings(?:/[a-z-]+)?", path):
                return self._redirect(path + "/")
            return self._not_found()
        if m.group(1) and m.group(1) not in appsettings.SECTION_IDS:
            return self._not_found("no such section of Settings")
        return self.send_html(appsettings.page(m.group(1) or ""))

    def _whole_env(self):
        """The doors the backup of everything goes through (lib/wholebackup.py): each shelf's own packer and its own
        restore, as its page's buttons use them."""
        store, decks = studio.store, studio.decks
        dictdoor._AT["root"] = ROOT         # (a backup may be asked for before any page of the dictionary)

        def books_or_videos(kind):
            return lambda: shelf.pack(kind) if shelf.items(kind) else None

        def pack_studio():
            files = store.backup_files()
            if not files:
                return None
            fd, path = scratch.mkstemp(prefix="parseh-studio-", suffix=".zip")
            os.close(fd)
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
                for f, rel in files:
                    zf.write(f, rel)
            return path, "studio.zip"

        def pack_decks():
            if not decks._shelf_decks():
                return None
            fd, path = scratch.mkstemp(prefix="parseh-decks-", suffix=".zip")
            os.close(fd)
            try:
                _path, name = decks.backup_zip(to=path)
            except BaseException:
                os.unlink(path)
                raise
            return path, name

        def restore_shelf(kind):
            def put(path, replace):
                try:
                    out = shelf.restore(kind, path, replace=replace, mark=readerpass.mark())
                finally:
                    readerpass.soon()       # (they wait until the load is over)
                for d in out.pop("dirs", []):
                    notes_came_back(os.path.join(ROOT, d))
                if kind == "book" and out["restored"]:
                    self._write_library()
                return out
            return put

        def restore_studio(path, replace):
            try:
                return store.import_library(path, replace=replace)
            except store.NameConflict as e:
                raise ValueError("%s: load the studio's own backup from its page to choose the names" % e)
        return wholebackup.Env(
            pack={"books": books_or_videos("book"), "videos": books_or_videos("video"),
                  "studio": pack_studio, "decks": pack_decks, "words": wordsbackup.pack, "texts": textsbackup.pack,
                  **otherstores.PACK},
            restore={"books": restore_shelf("book"), "videos": restore_shelf("video"),
                     "studio": restore_studio, "decks": lambda path, replace: decks.restore_zip(path, replace=replace),
                     "words": wordsbackup.restore, "texts": textsbackup.restore,
                     **otherstores.RESTORE},
            anki=ANKI, clips=clips.DIR)

    def _arasaac_picture(self, pid):
        """One pictogram's picture (the picker's thumbnail and preview, and the bytes an editor puts into a
        document): read from arasaac/pictograms/, which only this module's digits can name."""
        found = arasaacsearch.picture(pid)
        if found is None:
            return self._not_found("No such pictogram here.")
        try:
            with open(found, "rb") as f:
                data = f.read()
        except OSError:
            return self._not_found("No such pictogram here.")
        query = urllib.parse.urlsplit(self.path).query
        return self.send_bytes(data, "image/png", 200, {"Cache-Control": arasaacsearch.cache_control(query)})

    def _analysis_api(self, method, path):
        """Settings -> Linguistic analysis (lib/analysispage.py).  Every route is a POST, gated above
        (lib/settingspage.py ROUTES) and held to this site by _dispatch (lib/crosssite.py)."""
        if method != "POST":
            return self._method_not_allowed()
        import analysispage
        body = self._json_body()
        code, out = analysispage.api(ANALYSIS_ROUTES[path], body, self._where())
        return self.send_json(out, code)

    def _sentmodel_api(self, method, path):
        """Settings -> Sentence model (lib/sentmodelpage.py).  Every route is a POST, gated above
        (lib/settingspage.py ROUTES) and held to this site by _dispatch (lib/crosssite.py)."""
        if method != "POST":
            return self._method_not_allowed()
        import sentmodelpage
        code, out = sentmodelpage.api(SENTMODEL_ROUTES[path], self._json_body(), self._where())
        return self.send_json(out, code)

    def _languages_api(self, method, path):
        """Settings -> Languages (lib/languagespage.py).  Every route is a POST, gated above
        (lib/settingspage.py ROUTES) and held to this site by _dispatch (lib/crosssite.py)."""
        if method != "POST":
            return self._method_not_allowed()
        code, out = languagespage.api(LANGUAGES_ROUTES[path], self._json_body(), self._where())
        return self.send_json(out, code)

    def _arasaac_api(self, method, path):
        """Settings -> Pictograms (ARASAAC) (lib/arasaacpage.py).  Every route is a POST, gated above
        (lib/settingspage.py ROUTES) and held to this site by _dispatch (lib/crosssite.py)."""
        if method != "POST":
            return self._method_not_allowed()
        body = self._json_body()
        if ARASAAC_ROUTES[path] == "state":
            body = dict(body, device=self._whose_device())
        code, out = arasaacpage.api(ARASAAC_ROUTES[path], body, self._where())
        return self.send_json(out, code)

    def _devices_api(self, method, path):
        """Settings -> Devices (a0.7.0, lane A; lib/syncpeer.py).  Gated above by lib/settingspage.py ROUTES
        ("sync.devices": this computer only) and held to this site by _dispatch (lib/crosssite.py).
          state       {"this": {install, name, fingerprint, protocol, key}, "partners": syncpeer.partners(),
                       "pairing": seconds the shown code has left (0: none), "ops": the sync steps answered}
          pair-start  {code, said, left, addresses, qr, fingerprint, name, protocol}: show this to the other
          pair-stop   the code thrown away
          pair-enter  {"code", "address", "fingerprint"?} -> {"partner"}: typed here, from the other's screen
          rename      {"name"} -> {"name"}
          remove      {"id"} -> {"removed", "told": True | False | None, "why"}: the partner is told first
                      (syncpeer.remove_telling, at most TELL_WAIT s); removed here whatever it answered
          new-identity  -> {"install", "forgot"}: this install is a copy (syncpeer.new_identity)
          same-computer -> {}: it is not a copy (syncid.same_computer); the notice goes
        state's "this" also carries "copied" (syncid.copied(): None, or {"made_on", "here"}) and "device".
        A pairing that makes this Parseh listen beyond 127.0.0.1 (lib/network.py BIND_WANTED) moves the
        socket as saving the Network page does; the answer says "moving", and http://localhost keeps answering."""
        if method != "POST":
            return self._method_not_allowed()
        import syncid
        what = DEVICES_ROUTES[path]
        body = self._json_body()
        if what == "state" and body.get("progress"):
            import workstate
            return self.send_json(workstate.snapshot(body.get("after")))
        before = network.bind_host()
        try:
            if what == "state":
                ident = syncid.identity()
                c = syncpeer.code() if syncpeer.code_live() else {"left": 0}
                out = {"ok": True, "this": {"install": ident["install"], "name": ident["name"],
                                            "protocol": ident["protocol"], "key": bool(ident.get("key")),
                                            "fingerprint": (ident.get("key") or {}).get("fingerprint"),
                                            "copied": syncid.copied(), "device": syncid.device()},
                       "partners": syncpeer.partners(), "pairing": c["left"], "ops": syncroutes.ops(),
                       "door": syncpeer.door_open()}
                import workstate
                out["progress"] = workstate.snapshot()
            elif what == "pair-start":
                out = dict(syncpeer.offer(), ok=True)
                import qrsvg                                  # the page draws the payload as a QR code (lane E)
                out["qr_svg"] = qrsvg.svg(out["qr"], label="the pairing code as a QR code")
            elif what == "pair-stop":
                syncpeer.stop_offer()
                out = {"ok": True}
            elif what == "pair-enter":
                out = {"ok": True, "partner": syncpeer.pair_with(
                    body.get("address"), body.get("code"), body.get("fingerprint") or None)}
            elif what == "rename":
                out = {"ok": True, "name": syncid.set_name(body.get("name"))}
            elif what == "new-identity":
                out = dict(syncpeer.new_identity(), ok=True)
            elif what == "same-computer":
                syncid.same_computer()
                out = {"ok": True}
            elif what == "rules":                       # lane C: questions, answers, identical, kept, diffs
                import syncrules
                try:
                    out = syncrules.json_api(body)
                except (KeyError, RuntimeError) as e:
                    out = {"ok": False, "error": str(e)}
            else:
                out = dict(syncpeer.remove_telling(body.get("id")), ok=True)
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        except syncpeer.Unreachable as e:
            return self.send_json({"ok": False, "unreachable": True, "error": str(e)}, 504)
        except syncpeer.Refused as e:
            return self.send_json({"ok": False, "error": e.reason}, 409)
        moving = (network.bind_host() != before and not RUN["forced_host"] and RUN["scheme"] == "https")
        out["moving"] = moving
        self.send_json(out)
        if moving:
            # on the port this run answers on: a pairing moves the address, never the port (a run started
            # with a port of its own would otherwise jump to the file's)
            _rebind_soon(self.server, dict(network.settings(), port=RUN["port"]))

    def _devices_page(self, path):
        """Settings -> Devices (lib/devicespage.py): the door, one question, one diff file.  The pages are open to
        read, as every page of Settings is; a diff file is the person's own text and opens on the computer only."""
        where = self._where()
        if path == DEVICES_PAGE:
            return self.send_html(devicespage.page(where))
        m = DEVICES_QUESTION.match(path)
        if m:
            return self.send_html(devicespage.question_page(m.group(1), where))
        m = DEVICES_DIFF.match(path)
        if not settingspage.may(devicespage.SETTING, where):
            return self.send_json({"ok": False, "error": settingspage.refusal(devicespage.SETTING)}, 403)
        found = devicespage.diff_file(m.group(1))
        if not found:
            return self._not_found()
        with open(found[0], "rb") as fh:
            data = fh.read()
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        extra = {"Content-Disposition": 'attachment; filename="%s"' % found[1]} if q.get("download") else {}
        return self.send_bytes(data, "text/plain; charset=utf-8", 200, extra)

    def _refused(self, route):
        """The table's answer for this POST (lib/settingspage.py ROUTES):
        None when it may go on, else the answer already sent -- 403 with the
        setting's own sentence, or 404 for a route the table does not name."""
        ok, why = settingspage.may_post(route, self._where())
        if ok:
            return None
        self.send_json({"ok": False, "error": why},
                       403 if route in settingspage.ROUTES else 404)
        return True

    def _reading_state(self):
        """What the Reading help page is drawn from, beside what lib/lookuppage.py
        reads for itself: what is on the shelf in each language (its own
        languages come first) and who is asking."""
        try:
            bks = book_stats()
        except Exception:
            traceback.print_exc()
            bks = []
        try:
            yt = ytpages.stats()
        except Exception:
            traceback.print_exc()
            yt = {}
        where = self._where()
        return {"shelf": lang_counts(bks, yt, []), "glossed": _glossed_in(),
                "where": where, "device": self._whose_device(),
                "may": {k: settingspage.may(k, where) for k in settingspage.SETTINGS}}

    def _network_state(self):
        """What the Network page is drawn from."""
        doc = network.settings()
        ip = (self.client_address or ("",))[0]
        c = network.code()
        return {"settings": doc, "may_save": network.may_save(ip),
                "where": network.where(ip, doc), "device": self._whose_device(),
                "code": c, "code_said": network.say_code(c["code"]),
                "left_said": _code_said(c),
                "own_cert": network.own_cert(doc),
                "has_authority": authority_der() is not None,
                "addresses": list(ADDRESSES),
                # the third door's line says who is behind it
                "partners": len(syncpeer.partners()), "pairing": syncpeer.code_live()}

    def _pair(self):
        """A device typing the code.  Open to a device that has NOT been let
        in -- it is the only thing such a device may do -- so it says as
        little as it can: right or wrong, and how many tries are left."""
        ip = (self.client_address or ("",))[0]
        if not network.needs_code(ip):
            return self.send_json({"ok": True, "already": True})
        try:
            body = self._json_body()
        except json.JSONDecodeError:
            body = {}
        token, why = network.check_code(body.get("code"), ip,
                                        self.headers.get("User-Agent"))
        if not token:
            return self.send_json({"ok": False, "error": why}, 403)
        self.send_bytes(json.dumps({"ok": True, "name": self._whose_device()}).encode("utf-8"),
                        "application/json; charset=utf-8",
                        extra={"Set-Cookie": self._set_device_cookie(token)})
        print("%s: %s at %s was let in" % (NAME, self._whose_device(), ip))

    def _settings_save(self):
        """Save, and -- when what was saved changes the socket -- move.

        The answer goes out BEFORE anything is re-bound (the re-bind waits on
        a thread), because the page that asked is about to lose the address
        it asked from, and an answer it never receives is an answer that
        cannot tell it where to go."""
        body = self._json_body()
        was = network.settings()
        # A CERTIFICATE OF YOUR OWN IS TRIED BEFORE IT IS SAVED.  Discovering
        # that openssl will not read it at the moment the socket is rebuilt
        # would mean falling back with the page already gone; here it is one
        # refusal on the page that asked, with what the library said.
        want = (body.get("cert") or {}) if isinstance(body.get("cert"), dict) else {}
        if want.get("cert") and want.get("key") and self.server.ssl_ctx is not None:
            try:
                probe = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                probe.load_cert_chain(want["cert"], want["key"])
            except (ssl.SSLError, OSError, ValueError) as e:
                return self.send_json({"ok": False, "error": "that certificate and key "
                                       "cannot be used: %s" % e}, 400)
        try:
            doc = network.save(body)
        except network.NetworkError as e:
            return self.send_json({"ok": False, "error": str(e)}, 400)
        except OSError as e:
            return self.send_json({"ok": False, "error": "config/network.json could "
                                   "not be written: %s" % e}, 500)
        if not doc.get("paired"):
            # the paired computers' door shut: a pairing code being shown could
            # no longer be used by anybody, so it is thrown away with the door
            syncpeer.stop_offer()
        # RUN is empty when this server was not started by main -- a test
        # harness holding a Server of its own -- and there is then no loop to
        # bind the next socket, so nothing is moved and the save is just a save
        moving = bool(RUN["port"]) and (
            doc["port"] != RUN["port"]
            or network.bind_host(doc) != RUN["host"]
            or network.own_cert(doc) != network.own_cert(was))
        out = {"ok": True, "settings": {k: doc[k] for k in ("port", "vpn", "lan", "paired", "extra")},
               "said": settingspage.doors_said(doc), "moving": moving}
        if moving:
            out["go"] = _where_to_go(doc)
            # A FRESH CERTIFICATE IS NOT A FRESH CEREMONY -- unless it is.
            # Opening a door can put an address in the certificate that was
            # not in it before; under Parseh's own authority a phone that
            # trusts the authority notices nothing, and a browser that
            # accepted the old certificate by hand asks once more.
            out["cert_again"] = bool(_cert_stale() and authority_der() is None
                                     and network.own_cert(doc) is None)
            if RUN["forced_host"]:
                out["moving"] = False
                out["said"] += (" — this run was started with a fixed address, "
                                "so it stays on it until Parseh is started again")
        self.send_json(out)
        if out["moving"]:
            _rebind_soon(self.server, doc)


class _Limited:
    """A file object that stops after n bytes, for copyfile()."""
    def __init__(self, f, n):
        self.f, self.n = f, n

    def read(self, size=-1):
        if self.n <= 0:
            return b""
        if size < 0 or size > self.n:
            size = self.n
        b = self.f.read(size)
        self.n -= len(b)
        return b

    def close(self):
        self.f.close()


# ------------------------------------------------------------------ the server
# when each refused address was last written to the log (Server.verify_request)
_REFUSED = {}


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, addr, handler, ssl_ctx=None):
        self.ssl_ctx = ssl_ctx
        super().__init__(addr, handler)

    def verify_request(self, request, client_address):
        """WHO MAY SPEAK TO THIS SERVER AT ALL (TO-DO §1.1, §3.3).

        Asked by socketserver for every connection, before a byte of HTTP is
        read, so a refusal costs a closed socket and nothing else -- and so
        that a port scan on the Wi-Fi finds a door that does not open rather
        than a toolbox that answers.

        It is the RANGE question only: this computer, a VPN, the Wi-Fi with
        its door open, or nothing.  Whether a Wi-Fi device has been let in is
        a question about a cookie, and a cookie arrives in a request, not in
        a connection: Handler._gate asks that one.

        With both doors shut there is nothing for this to refuse, because the
        socket is bound to 127.0.0.1 and the Wi-Fi cannot reach it at all."""
        ip = (client_address or ("",))[0]
        if network.may_connect(ip):
            return True
        if syncpeer.may_knock(ip):
            # SYNC (a0.7.0, lib/syncpeer.py): a partner may come from where the
            # browsers' doors are shut; finish_request tells it apart by its
            # ClientHello and closes anything else, as this would have
            return True
        now = time.time()
        if now - _REFUSED.get(ip, 0) > 60:
            # once a minute per address: a scanner must not be able to fill
            # the log, and a person wondering why their phone cannot get in
            # must be able to see that it knocked
            if len(_REFUSED) > 500:
                _REFUSED.clear()         # a scanner must not fill this either
            _REFUSED[ip] = now
            print("%s: refused a connection from %s (%s) -- Settings > Network "
                  "says who may reach %s"
                  % (NAME, ip, network.WHERE_SAID.get(network.where(ip), "?"), NAME))
        return False

    def handle_error(self, request, client_address):
        """socketserver prints a full traceback for anything that escapes a
        handler.  A client that went away, a TLS probe or an abandoned
        handshake are weather, not faults; everything else still gets its
        traceback, because a real bug in a handler should not be silent."""
        err = sys.exc_info()[1]
        if isinstance(err, GONE + (ssl.SSLError,)):
            return
        super().handle_error(request, client_address)

    def finish_request(self, request, client_address):
        """Wrap the connection in TLS HERE, in the worker thread.

        Wrapping the listening socket instead would run every handshake in
        the accept loop, where one slow or abandoned client stalls all the
        others.  Before the handshake, one peek at the first byte tells a
        TLS ClientHello (0x16) from a plain-http request line.  Plain http
        from this computer is SERVED (a0.7.0: http://localhost is a secure
        context, so the computer needs no certificate and sees no warning);
        from anywhere else it gets a redirect to the https address rather
        than a cryptic failure, and nothing else.  One port, sniffed, rather
        than a second listener on 127.0.0.1: lib/localhttp.py says why.
        """
        if self.ssl_ctx is None:
            return super().finish_request(request, client_address)
        try:
            request.settimeout(15)
            head = request.recv(8, socket.MSG_PEEK)
        except OSError:
            head = b""
        if not head:
            return _close(request)
        # ---- SYNC BETWEEN COMPUTERS (a0.7.0, lane A; lib/syncpeer.py, docs/sync.md)
        # A partner asks for syncpeer.SNI in its ClientHello, which no browser
        # ever does: its connection is wrapped in the partners' context (the
        # install's sync certificate, the partners' pinned authorities) and
        # never in the browsers'.  Anything else that got past
        # verify_request only because sync may knock is closed here.
        if head[:1] == b"\x16" and syncpeer.hello_name(request) == syncpeer.SNI:
            # the third door (Settings -> Network, "Paired computers"): shut,
            # no partner is served, from wherever it knocks -- even through
            # a VPN or Wi-Fi door that is open for browsers
            if not syncpeer.door_open():
                # SILENCE, not a closed handshake: a partner reads a handshake cut short as "it no longer
                # counts this computer" (pair them again) -- a closed door is a computer it cannot reach,
                # so it is answered nothing until it gives up (syncpeer.TRY_EACH), as a shut socket would be
                end = time.monotonic() + syncpeer.TRY_EACH + 2
                try:
                    while time.monotonic() < end:
                        request.settimeout(max(0.05, end - time.monotonic()))
                        if not request.recv(4096):
                            break
                except OSError:
                    pass
                return _close(request)
            return syncpeer.serve(self, request, client_address)
        ip = (client_address or ("",))[0]
        if not network.may_connect(ip) and syncpeer.may_knock(ip):
            return _close(request)          # let past verify_request for sync only
        # ---- end of sync
        if head[:1] != b"\x16":
            if localhttp.is_loopback((client_address or ("",))[0]):
                # THIS COMPUTER, ON PLAIN HTTP (lib/localhttp.py): a browser
                # counts http://localhost as a secure context, so the
                # computer is served without TLS and without a warning.  The
                # Host is checked per request (Handler._this_computer).
                try:
                    self.RequestHandlerClass(request, client_address, self)
                finally:
                    _close(request)
                return
            # anything else on plain http gets a redirect to the https
            # address and nothing more: no page, no data, no route
            return self._plain_http(request, head)
        tls = None
        try:
            tls = self.ssl_ctx.wrap_socket(request, server_side=True,
                                           do_handshake_on_connect=False)
            tls.do_handshake()
        except (ssl.SSLError, OSError):
            return _close(tls or request)
        try:
            self.RequestHandlerClass(tls, client_address, self)
        finally:
            _close(tls)

    def _plain_http(self, request, head):
        if re.match(rb"^[A-Z]{3,7} ", head):
            try:
                data = request.recv(4096)
            except OSError:
                data = b""
            line = data.split(b"\r\n", 1)[0].decode("latin-1", "replace")
            m = re.match(r"^[A-Z]+ (\S+) HTTP/", line)
            target = m.group(1) if m else "/"
            hm = re.search(rb"\r\nHost:[ \t]*([^\r\n]+)", data, re.I)
            host = hm.group(1).decode("latin-1", "replace").strip() if hm else ""
            host = host.rsplit(":", 1)[0] if re.search(r":\d+$", host) else host
            if not host:
                host = self.server_address[0]
            where = "https://%s:%d%s" % (host, self.server_address[1], target)
            body = ("<!doctype html><title>https</title><p>%s is served over "
                    "https: <a href=\"%s\">%s</a>" % (NAME, where, where)).encode()
            try:
                request.sendall(
                    b"HTTP/1.1 301 Moved Permanently\r\n"
                    b"Location: " + where.encode() + b"\r\n"
                    b"Content-Type: text/html; charset=utf-8\r\n"
                    b"Content-Length: " + str(len(body)).encode() + b"\r\n"
                    b"Connection: close\r\n\r\n" + body)
            except OSError:
                pass
        _close(request)


def _close(sock):
    try:
        sock.close()
    except OSError:
        pass


# ------------------------------------------------------------------ the certificate
def cert_names():
    """Every name and address this machine answers to, for the SAN."""
    host = socket.gethostname()
    names = ["localhost", host]
    ips = ["127.0.0.1"]

    def add_ip(ip):
        if ip and "." in ip and ":" not in ip and ip not in ips:
            ips.append(ip)

    if appmode.on():
        # THE APP MODE (a0.7.1, docs/app.md "What a device runs"): it binds
        # 127.0.0.1, makes no certificate and is never called by a partner, so
        # it asks no `hostname -I` and no `tailscale` (neither is on a device)
        return ["localhost"], ips
    try:
        for info in socket.getaddrinfo(host, None, socket.AF_INET):
            add_ip(info[4][0])
    except OSError:
        pass
    for cmd in (["hostname", "-I"], ["tailscale", "ip", "-4"]):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=4)
            for ip in out.stdout.split():
                add_ip(ip)
        except Exception:
            pass
    try:                                # the tailnet name, if there is one
        out = subprocess.run(["tailscale", "status", "--json"],
                             capture_output=True, text=True, timeout=4)
        m = re.search(r'"DNSName":\s*"([^"]+)"', out.stdout)
        if m:
            dns = m.group(1).rstrip(".")
            if dns and dns not in names:
                names.append(dns)
    except Exception:
        pass
    return names, ips


# WHAT A PHONE CAN BE TOLD TO TRUST.  A browser tab accepts a certificate
# nobody vouches for after one warning; an app does not -- a phone installs
# the mobile interface as an app (docs/mobile.md, "Parseh as an app") only
# from a server whose certificate it trusts.  So the certificate is two:
#   ca.pem / ca-key.pem   an authority of this machine's own, made once and
#                         kept.  It is what a phone is told to trust, once
#                         (/m/install/ hands it over, lib/mobile.py).
#   cert.pem / key.pem    the server's, signed by it for every name and
#                         address the machine has, 825 days at a time (the
#                         most an iPhone accepts), made again as it nears its
#                         end or when --cert asks -- and trusted wherever the
#                         authority is, with nothing installed again.
# THE AUTHORITY CAN VOUCH FOR THIS MACHINE AND NOTHING ELSE.  An authority on
# a phone vouches for every site it signs for, so this one is made unable to
# sign for any site at all (nameConstraints): only localhost, this machine's
# own name, a .local or tailnet (.ts.net) name, and the private and Tailscale
# address ranges.  Were its key ever copied off this machine, it would still
# be good for nothing on the internet.
TLS_DAYS = 825
TLS_RENEW = 30 * 86400              # made again when it has less left than this
TLS_PERMITTED = {
    "DNS": ["localhost", "local", "ts.net"],
    # 127/8, the three private ranges, and Tailscale's 100.64/10
    "IP": ["127.0.0.0/255.0.0.0", "10.0.0.0/255.0.0.0", "172.16.0.0/255.240.0.0",
           "192.168.0.0/255.255.0.0", "100.64.0.0/255.192.0.0"],
}


def _ip_permitted(ip):
    import ipaddress
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    for r in TLS_PERMITTED["IP"]:
        net, mask = r.split("/")
        if a in ipaddress.ip_network("%s/%s" % (net, mask)):
            return True
    return False


def _openssl(args, what):
    r = subprocess.run(["openssl"] + args, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("openssl could not make %s:\n%s" % (what, r.stderr))
    return r.stdout


def _cfg(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def _made_here(cert):
    """Was this certificate made by make_cert before it had an authority --
    self-signed, O=Parseh -- rather than put in .tls/ by hand?"""
    try:
        r = subprocess.run(["openssl", "x509", "-in", cert, "-noout", "-subject", "-issuer",
                            "-nameopt", "RFC2253"], capture_output=True, text=True, timeout=10)
    except Exception:
        return False
    said = dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
    subject, issuer = said.get("subject", "").strip(), said.get("issuer", "").strip()
    return bool(subject) and subject == issuer and ("O=%s" % NAME) in subject.split(",")


def _ends_soon(cert):
    r = subprocess.run(["openssl", "x509", "-in", cert, "-noout", "-checkend", str(TLS_RENEW)],
                       capture_output=True, text=True)
    return r.returncode != 0


def make_authority():
    """The machine's own authority, ca.pem and ca-key.pem (see above)."""
    host = socket.gethostname() or "this machine"
    ca, ca_key = os.path.join(TLS_DIR, "ca.pem"), os.path.join(TLS_DIR, "ca-key.pem")
    permitted = ["permitted;DNS.%d = %s" % (i, n) for i, n in enumerate(TLS_PERMITTED["DNS"] + [host])]
    permitted += ["permitted;IP.%d = %s" % (i, r) for i, r in enumerate(TLS_PERMITTED["IP"])]
    cfg = _cfg(os.path.join(TLS_DIR, "ca.cnf"), """[req]
distinguished_name = dn
prompt = no
x509_extensions = ext
[dn]
CN = %s local authority (%s)
O = %s
[ext]
basicConstraints = critical,CA:TRUE,pathlen:0
keyUsage = critical,keyCertSign,cRLSign
subjectKeyIdentifier = hash
nameConstraints = critical,@permitted
[permitted]
%s
""" % (NAME, host, NAME, "\n".join(permitted)))
    try:
        _openssl(["req", "-x509", "-config", cfg, "-newkey", "rsa:2048", "-sha256", "-days", "3650",
                  "-nodes", "-keyout", ca_key, "-out", ca], "the authority")
    finally:
        os.remove(cfg)
    os.chmod(ca_key, 0o600)
    print("a local authority for this machine written to %s/ca.pem: a phone told to trust it "
          "can install the mobile interface as an app" % TLS_DIR)
    return ca, ca_key


def cert_wants():
    """The names and addresses the server's certificate should carry now:
    what this machine answers to, less anything the authority may not vouch
    for.  Asked in two places -- when the certificate is made, and when it is
    checked against .tls/names.txt (TO-DO §3.6) -- so it is worked out once."""
    names, ips = cert_names()
    names = [n for n in names if n == names[1] or n == "localhost"
             or n.endswith((".local", ".ts.net"))]
    return names, [i for i in ips if _ip_permitted(i)]


def _cert_stale():
    """Does the certificate name something other than what the machine has?

    .tls/names.txt was written at every mint and never read (TO-DO §3.6).
    It is read here, and a difference means the certificate should be made
    again -- which costs a phone nothing now that the authority it trusts
    stays put, so it can be done at a start or when a door opens."""
    names, ips = cert_wants()
    try:
        with open(os.path.join(TLS_DIR, "names.txt"), encoding="utf-8") as f:
            had = [line.strip() for line in f if line.strip()]
    except OSError:
        return False                     # no file: somebody else's certificate
    return had != names + ips


def make_server_cert(ca, ca_key):
    """cert.pem (the server's, then the authority's: the chain it sends) and
    key.pem, for every name and address the machine has that the authority
    may vouch for."""
    names, ips = cert_wants()
    san = ",".join(["DNS:%s" % n for n in names] + ["IP:%s" % i for i in ips])
    cert, key = os.path.join(TLS_DIR, "cert.pem"), os.path.join(TLS_DIR, "key.pem")
    csr, leaf = os.path.join(TLS_DIR, "server.csr"), os.path.join(TLS_DIR, "server.pem")
    cfg = _cfg(os.path.join(TLS_DIR, "server.cnf"), """[req]
distinguished_name = dn
prompt = no
[dn]
CN = %s
O = %s
[ext]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = %s
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid,issuer
""" % (names[1] if len(names) > 1 else names[0], NAME, san))
    try:
        _openssl(["req", "-new", "-config", cfg, "-newkey", "rsa:2048", "-nodes",
                  "-keyout", key, "-out", csr], "the certificate")
        # a serial nobody else's is: 16 random bytes, the first bit clear
        serial = "0x%032x" % (int.from_bytes(os.urandom(16), "big") >> 1)
        _openssl(["x509", "-req", "-in", csr, "-CA", ca, "-CAkey", ca_key, "-set_serial", serial,
                  "-days", str(TLS_DAYS), "-sha256", "-extfile", cfg, "-extensions", "ext",
                  "-out", leaf], "the certificate")
        with open(leaf, encoding="utf-8") as a, open(ca, encoding="utf-8") as b, \
                open(cert, "w", encoding="utf-8") as out:
            out.write(a.read() + b.read())
    finally:
        for p in (cfg, csr, leaf):
            if os.path.exists(p):
                os.remove(p)
    os.chmod(key, 0o600)
    with open(os.path.join(TLS_DIR, "names.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(names + ips) + "\n")
    print("certificate written to %s/ (valid for: %s)" % (TLS_DIR, san))
    return cert, key


def make_cert(force=False):
    """The certificate the server speaks TLS with, in .tls/, made once and
    reused (see WHAT A PHONE CAN BE TOLD TO TRUST, above): the server's own,
    made again when it nears its end or `force` asks, under an authority
    made once.  A certificate made here before there was an authority (one
    self-signed, O=Parseh) is replaced by the pair once -- each browser warns
    about the new one once, as it did about the old.  One put in .tls/ by
    hand -- Tailscale's, or Let's Encrypt's -- is used as it is and never
    touched."""
    cert = os.path.join(TLS_DIR, "cert.pem")
    key = os.path.join(TLS_DIR, "key.pem")
    ca, ca_key = os.path.join(TLS_DIR, "ca.pem"), os.path.join(TLS_DIR, "ca-key.pem")
    have = os.path.isfile(cert) and os.path.isfile(key)
    have_ca = os.path.isfile(ca) and os.path.isfile(ca_key)
    if have and not force:
        if not shutil.which("openssl"):
            return cert, key
        if not have_ca and not _made_here(cert):
            return cert, key                    # somebody's own: used as it is
        if have_ca and not _ends_soon(cert) and not _cert_stale():
            return cert, key
        # past here, under our own authority: it is near its end, or the
        # machine has an address it does not name (TO-DO §3.6).  Making it
        # again costs a phone that trusts the authority nothing at all,
        # which is why this no longer waits to be asked.
    if not shutil.which("openssl"):
        raise SystemExit(
            "openssl is needed to make the certificate (apt install openssl),\n"
            "or run with --http to serve without TLS")
    os.makedirs(TLS_DIR, exist_ok=True)
    if not have_ca:
        ca, ca_key = make_authority()
    return make_server_cert(ca, ca_key)


def authority_der():
    """The authority's certificate, DER-encoded, for a phone to install; None
    when there is none (plain http, or a certificate put in .tls/ by hand)."""
    try:
        with open(os.path.join(TLS_DIR, "ca.pem"), encoding="ascii") as f:
            return ssl.PEM_cert_to_DER_cert(f.read())
    except (OSError, ValueError):
        return None


def _sync_where():
    """syncpeer.WHERE: the port, and every name and address a partner may find
    this computer by -- the names the browsers' certificate carries
    (cert_names: the host name, the tailnet's .ts.net name, the addresses),
    with the host's .local name added (mDNS answers it on most networks;
    Parseh itself publishes nothing over mDNS, docs/sync.md says why)."""
    if appmode.on():                    # a device only calls: it has no address to give (docs/app.md)
        return {"port": RUN["port"] or network.port(), "names": []}
    names, ips = cert_names()
    out = []
    host = (socket.gethostname() or "").split(".")[0]
    for n in [n for n in names if n != "localhost"] + ([host + ".local"] if host else []) + \
            [ip for ip in ips if not ip.startswith("127.")]:
        if n and n not in out:
            out.append(n)
    return {"port": RUN["port"] or network.port(), "names": out or ["localhost"]}


syncpeer.WHERE = _sync_where


def addresses():
    """Every address this machine can be reached on, Tailscale first."""
    out = []
    if appmode.on():                    # 127.0.0.1 only, and no `tailscale` to ask (docs/app.md)
        return [("localhost", "this machine")]
    try:
        ts = subprocess.run(["tailscale", "ip", "-4"], capture_output=True,
                            text=True, timeout=4).stdout.split()
        out += [(ip, "tailscale") for ip in ts if ip]
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip.startswith("100.") and not any(ip == a for a, _ in out):
                out.append((ip, "tailscale"))
            elif not ip.startswith("127.") and not any(ip == a for a, _ in out):
                out.append((ip, "local network"))
    except Exception:
        pass
    out.append(("localhost", "this machine"))
    return out


# ------------------------------------------------- binding, and binding again
def tls_context(doc=None):
    """The TLS this run speaks with.

    A certificate this person pointed Parseh at (Settings, "use my own
    certificate") is loaded and never written to; otherwise Parseh's own,
    under the authority it made for this machine (make_cert)."""
    own = network.own_cert(doc)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    if own:
        ctx.load_cert_chain(own[0], own[1])
    else:
        ctx.load_cert_chain(*make_cert())
    return ctx


def _code_said(c):
    """How long the pairing code has left, in one line for the page."""
    left = int(c.get("left") or 0)
    if left <= 0:
        return "Ask for a fresh code."
    return ("Good for another %d minutes; after that this page shows a new one."
            % max(1, round(left / 60.0)))


def _where_to_go(doc):
    """The addresses the page that just saved should try, in order.

    Only the computer itself may save, so its own address is first and is
    the one that cannot fail; the others are there for the tab somebody has
    open on the second screen."""
    port = doc["port"]
    out = [localhttp.home(port)]                # this computer: plain http, no warning
    if network.bind_host(doc) == "0.0.0.0":
        for ip, _ in addresses():
            url = localhttp.address_for(RUN["scheme"], ip, port)
            if url not in out:
                out.append(url)
    return out


def _rebind_soon(httpd, doc, after=0.7):
    """Put the new address where main's loop will read it, and ask the
    current server to stop -- from a thread, so that the answer to the save
    is on the wire before the socket it went out through is closed.

    Nothing here binds or closes anything: main is the only place that does,
    which is what keeps a re-bind from racing a shutdown."""
    if appmode.on():
        return              # the app mode stays on 127.0.0.1 at the port the app gave
    def go():
        time.sleep(after)
        RUN["port"] = doc["port"]
        RUN["host"] = RUN["forced_host"] or network.bind_host(doc)
        RUN["again"] = True
        httpd.shutdown()
    threading.Thread(target=go, daemon=True).start()


def _announce(ctx, first):
    """The addresses, printed -- and kept in ADDRESSES, which is what the
    hub's foot shows.  Printed again after a re-bind, because the lines above
    it in the log are about an address that has stopped existing."""
    host, port, scheme = RUN["host"], RUN["port"], RUN["scheme"]
    if appmode.on():
        # inside an app nobody reads a console, and there is one address
        ADDRESSES[:] = [localhttp.address_for(scheme, host, port)]
        return
    if host == "0.0.0.0":
        found = addresses()
        ADDRESSES[:] = [localhttp.address_for(scheme, ip, port) for ip, _ in found]
    else:
        found = [(host, "this machine" if host.startswith("127.") else "as asked for")]
        ADDRESSES[:] = [localhttp.address_for(scheme, host, port)]
    doc = network.settings()
    # the version first, where a log pasted into a bug report is read from
    print("%s %s: serving %s on %s:%d (%s)\n" % (NAME, version.VERSION, ROOT, host, port, scheme))
    for (ip, what), url in zip(found, ADDRESSES):
        print("  %-42s (%s)" % (url, what))
    print("\n  /books/  /youtube/  /studio/  /exercises/  /anki/sync/  /settings/")
    print("\nreachable from: %s%s" % (
        settingspage.doors_said(doc),
        "  (this run was started with a fixed address)" if RUN["forced_host"] else ""))
    if doc["lan"]:
        # printed where somebody watching the log can read it off, as well as
        # on the Settings page: a phone being let in for the first time is
        # often held by the person looking at this window
        print("a device on the Wi-Fi is let in with the code:  %s   "
              "(Settings > Network shows the one that works)" % network.say_code())
    if ctx and first:
        if network.own_cert():
            print("\nusing the certificate you pointed Parseh at; Parseh never writes to it.")
        else:
            print("\nthis computer opens %s at %s with no warning; another device is"
                  "\nserved the certificate, which its browser warns about once -- or tell"
                  "\na phone to trust the authority once, from /m/install/." % (NAME, localhttp.home(port)))
    print("Ctrl-C, or any of the page's stop buttons, to stop.")


def _repair_latex_cache():
    latexdraw.repair_owners(latex_used(), force=True)
    latexdraw.prune()


# What is left to tidy yields the processor to the pages: this thread alone drops to the lowest priority (the
# shared helper of every long worker thread since a0.7.5, lib/background.py)
_lower_this_thread = background.lower_this_thread


# THE LAUNCH'S HEAVY WORK GOES LAST (a0.8.0, the owner: "the LaTeX drawing cache on start ... I would do last of all
# the things that are done on launch").  In the app mode the start's tidying -- the LaTeX drawings' cache above all,
# which reads every document -- waits until the rest of the launch is over: the first page served, the start's steps
# after the bind done, sync's walk of the shelves done and no sync running, and the pages quiet for LAUNCH_QUIET
# seconds (no request but the work polls).  It never waits longer than LAUNCH_MOST seconds from the bind, so a device
# that syncs for minutes still tidies.  Nothing waits for it.  The computer's start is as it was.
LAUNCH = {"bound": None, "steps": threading.Event(), "open": 0, "last": 0.0, "lock": threading.Lock()}
LAUNCH_QUIET = 2.0
LAUNCH_MOST = 120.0
LAUNCH_POLLS = ("/__work", "/__activity", "/__ready", "/__network")


def _launch_asked(path):
    """A request begins -> True when it is a page's (counted until it is answered), False for a poll."""
    if path.startswith(LAUNCH_POLLS):
        return False
    with LAUNCH["lock"]:
        LAUNCH["open"] += 1
        LAUNCH["last"] = time.monotonic()
    return True


def _launch_answered():
    with LAUNCH["lock"]:
        LAUNCH["open"] = max(0, LAUNCH["open"] - 1)
        LAUNCH["last"] = time.monotonic()


def _launch_busy():
    """What of the launch is still going on -> a short phrase, or "" when it is over."""
    if not LAUNCH["steps"].is_set():
        return "the start's steps"
    try:
        import synclog
        initial = synclog.initial_inventory()
        if initial is not None and not initial.done():
            return "sync's walk of the shelves"
        import workstate
        if any(w.get("what") == "sync" for w in workstate.snapshot()["work"]):
            return "a sync"
    except Exception:                               # noqa: BLE001 -- what cannot be asked does not hold the tidying
        pass
    with LAUNCH["lock"]:
        if LAUNCH["open"] or time.monotonic() - LAUNCH["last"] < LAUNCH_QUIET:
            return "the pages"
    return ""


def launch_settled(tick=0.25):
    """Wait until the launch's other work is over (see LAUNCH) -> what it waited for last ("" when nothing).  At once
    when no server was bound in this process (a test calling the tidying itself)."""
    if LAUNCH["bound"] is None:
        return ""
    waited = ""
    while time.monotonic() - LAUNCH["bound"] < LAUNCH_MOST:
        busy = _launch_busy()
        if not busy:
            return waited
        waited = busy
        time.sleep(tick)
    return waited


def shelf_housekeeping(app, check_books=None):
    """The start's tidying, once the first page has been served (synclog.wait_for_page), in both modes: the app mode
    only puts it off -- a device that receives LaTeX drawings through sync still lets go of the previews, the
    batch helper's files and the expired orphans (latexdraw.prune), and of the counts kept for readers that are gone."""
    # Let the first pages use the disk before inventory and old uploads.
    import synclog
    synclog.wait_for_page()
    if app:
        # A JS-free first visit also records sepia. No preference write
        # or disk sync needs to precede the first document's headers.
        try:
            prefs.all_of(seed_app_theme=True)
        except OSError as e:
            print("!! could not save the initial app palette: %s" % e, flush=True)
    elif check_books:
        check_books()
    _lower_this_thread()
    if app:
        launch_settled()                # last of the launch's work: after the pages, the steps and the start's sync
    # A LONG TIDYING IS WORK THE DEVICE'S NOTIFICATION SHOWS (a0.7.3 P4, GET /__work): said only once it has taken
    # HOUSEKEEPING_LONG seconds, so a start that tidies in a moment shows nothing; the computer's pages, as before
    steps = (("the films and sounds sent and never adopted", filmdoor.sweep),
             ("the LaTeX drawings' cache", _repair_latex_cache),
             ("the counts kept for readers that are gone", make_index.prune_reader_meta))
    said = {"tok": None, "stage": None, "over": False}
    lock = threading.Lock()

    def say_it():
        with lock:
            if app and not said["over"] and said["tok"] is None:
                said["tok"] = activity.begin("tidy", "Tidying this device after the start", stage=said["stage"])
    timer = threading.Timer(HOUSEKEEPING_LONG, say_it)
    timer.daemon = True
    timer.start()
    try:
        for i, (what, job) in enumerate(steps, 1):
            with lock:
                said["stage"] = "%d of %d: %s" % (i, len(steps), what)
                activity.progress(said["tok"], stage=said["stage"])
            try:
                job()
            except Exception as e:                  # noqa: BLE001 -- housekeeping never stops Parseh
                print("!! could not tidy %s: %s" % (what, e), flush=True)
    finally:
        timer.cancel()
        with lock:
            said["over"] = True
            activity.end(said["tok"])
    if app:
        readers_up_to_date()


def _readers_wait():
    """What the readers' pass gives way to -> a word for it, or "": any work on this device but its own.  A task that
    waits (for a Wi-Fi, for a person) and a job another computer does for this one hold nothing."""
    try:
        import workstate
        for w in workstate.snapshot()["work"]:
            if w.get("kind") == readerpass.KIND or w.get("waiting"):
                continue
            if w.get("what") == "job" and w.get("partner"):
                continue
            return w.get("what") or "work"
    except Exception:                               # noqa: BLE001 -- not known: not now
        return "unknown"
    return ""


def readers_with_sync():
    """a0.8.11: a book that came from a partner with no reader of it gets one here, on a device (lib/readerpass.py)."""
    import syncexchange
    syncexchange.ON_TAKEN.append(book_text_came)
    syncexchange.AFTER_PULL.append(lambda *_: readerpass.sync_over())


def _readers_hold():
    """What a book with no reader waits for -> a word for it, or "": a load or an add that is putting books on the shelf
    (it makes its own, or replaces the book under a build).  Not a sync: a book it is bringing waits, alone
    (_readers_coming)."""
    import workstate
    for w in workstate.snapshot()["work"]:
        if not w.get("waiting") and w.get("what") != "sync" and w.get("kind") in ("restore", "shelf", "book"):
            return w["kind"]
    return ""


def _readers_coming():
    """The folders of the books whose text or reader a computer that has answered is bringing now."""
    import syncexchange
    import syncunits
    return {os.path.realpath(syncunits.locate(uid).where) for uid in syncexchange.bringing()}


def readers_owed():
    """The readers of the books added or put back on this device when Parseh ended before it had made them (a0.8.8); then
    those of every other book that has none (a0.8.11), on a thread of their own."""
    if appmode.on():
        readers_up_to_date(readerpass.noted)
        readerpass.soon()


_READERS = {"lock": threading.Lock(), "on": False, "again": False}


def readers_soon():
    """A device's books with no reader get theirs, in the background and once: asked again meanwhile, it looks again
    (lib/readerpass.py SOON)."""
    def work():
        background.lower_this_thread()
        while True:
            with _READERS["lock"]:
                _READERS["again"] = False
            if readers_up_to_date(readerpass.noted) + readers_up_to_date(readerpass.owed):
                books_page_soon(0.5, "readers")
            with _READERS["lock"]:
                if not _READERS["again"]:
                    _READERS["on"] = False
                    return
    if not appmode.on():
        return
    with _READERS["lock"]:
        _READERS["again"] = True
        if _READERS["on"]:
            return
        _READERS["on"] = True
    threading.Thread(target=work, daemon=True, name="readers").start()


def _sweep_adds():
    # what an add ended with Parseh had unpacked.  On a device no other program installs: whatever is not this one's own goes
    try:
        scratch.sweep_stages(ROOT, **({"age": 0} if appmode.on() else {}))
    except OSError as e:
        print("!! could not clear what an earlier add left: %s" % e, flush=True)


def readers_up_to_date(which=readerpass.due):
    """The books whose reader an older Parseh built, built again (a0.8.7, lib/readerpass.py), or only those with none: a
    device's only -> how many."""
    def build(book):
        # half an hour: far beyond the longest book measured (300 chapters, a minute; docs/responsive.md)
        r = inproc.run_python(os.path.join(LIB, "tex2html.py"), ["--book", book], text=True, timeout=1800)
        return r.returncode, r.stderr or r.stdout
    try:
        again = which is readerpass.due
        n = readerpass.run(make_index.shelf_dir(), build, _readers_wait if again else _readers_hold, which=which,
                           coming=_readers_coming if which is readerpass.owed else None)
        if n:
            print("readers: %d built %sby %s %s" % (n, "again " if again else "", NAME, version.VERSION), flush=True)
        return n
    except Exception as e:                          # noqa: BLE001 -- never stops Parseh
        print("!! the readers' pass: %s" % e, flush=True)
    return 0


HOUSEKEEPING_LONG = 3.0     # seconds the start's tidying runs before a device's notification says it

_STUDIO_START = {"done": False, "over": False, "lock": threading.Lock()}


def studio_ready():
    """True once the studio is loaded and its start-up (studio_started) is over: until then a page that needs it
    would wait for both, and the app mode's decks door answers from what the last launch knew instead."""
    return _STUDIO_START["over"] and not lazymod.pending(studio)


def studio_started():
    """THE STUDIO'S OWN START-UP, ONCE (it was main()'s, before the bind, until a0.7.5 P2): fonts into its static/,
    whatever example documents exlex/examples/ holds (none at present), the library brought up to date, and the
    files opened from the computer that the last Parseh left -- all idempotent, all quiet.  Done after the first
    page (_after_bind), or by the studio's first request if that comes sooner: never by merely loading the
    studio, which a test harness does before it has pointed the studio's stores into its tree."""
    if _STUDIO_START["done"]:
        return
    with _STUDIO_START["lock"]:
        if _STUDIO_START["done"]:
            return
        _STUDIO_START["done"] = True
        try:
            _studio_start_up()
        finally:
            _STUDIO_START["over"] = True


def _studio_start_up():
    studio.ensure_web_fonts()
    studio.seed_example()
    studio.migrate_library()
    # THE FILES OPENED FROM THE COMPUTER that the last Parseh left (a0.5.2): a
    # working copy with nothing unsaved is deleted, one that holds something
    # is kept and the library page offers it back
    try:
        left = studio.openfile.sweep()
        if left["kept"]:
            print("%d file%s opened from the computer still hold%s changes that were never saved: the "
                  "studio's library page offers %s back"
                  % (len(left["kept"]), "" if len(left["kept"]) == 1 else "s",
                     "s" if len(left["kept"]) == 1 else "", "it" if len(left["kept"]) == 1 else "them"))
    except Exception as e:                  # noqa: BLE001 -- housekeeping never stops Parseh from starting
        print("!! could not look through the files opened from the computer: %s" % e)


def _sweep_scratch():
    # what a killed server left staged in .tmp/ -- a backup half packed, an upload half read -- older than a day
    try:
        scratch.sweep()
    except OSError as e:
        print("!! could not clear old files out of %s: %s" % (os.path.join(scratch.root(), scratch.NAME), e))


# THE START'S STEPS AFTER THE BIND (a0.7.5 P2): what the first page does not need, run once the socket answers --
# /__ready and the first page first -- on a lowered thread, each step a record of work while it runs (lib/
# workstate.py: /__work shows it, and a device's shell keeps its service for it).  (label, function, after the
# first page?)  They run one after another in one thread, AFTER_BIND's "start-steps" entry below.
def words_own_start():
    """The Words decks follow the shelf from here on (lib/wordown.py): looked at once now, then after whatever may have
    changed a book or a video."""
    import wordown
    wordown.start()
    tasks.AFTER_END.append(wordown.shelf_changed)


START_AFTER_BIND = [
    ("Clearing what an earlier start left half done", _sweep_scratch, False),
    ("Clearing what an earlier add left half done", _sweep_adds, False),
    ("Clearing what an earlier transcription left", lambda: sttjobs.startup(), False),
    ("Clearing files no fetch will go on with", _sweep_heavy_parts, False),
    ("Getting the studio ready", lambda: studio_started(), True),
    ("Reading your books and videos for the Words decks", lambda: words_own_start(), True),
    ("Making the readers of books added last", readers_owed, True),       # the last: a long one keeps nothing waiting
]
START_STEPS = []            # (label, seconds, thread): what each step took, for docs/responsive.md's measurements
FIRST_ANSWER = threading.Event()        # the first request answered since the start (/__ready, as a rule)
FIRST_ANSWER_WAIT = 1.0                 # seconds the steps after the bind wait for it before they begin anyway


def _after_bind_steps(steps):
    background.lower_this_thread()
    # the shell's /__ready and the first page are answered before any of this loads or sweeps anything
    FIRST_ANSWER.wait(FIRST_ANSWER_WAIT)
    import workstate
    waited = False
    for label, fn, after_page in steps:
        if after_page and not waited:
            import synclog
            synclog.wait_for_page()             # the first page served (or 3 s gone), and 2 s more
            waited = True
        work = workstate.Work("job", "", phase="here", partner_name=workstate.HERE, kind="start", title=label,
                              stage="")
        t = time.time()
        try:
            fn()
        except Exception as e:                  # noqa: BLE001 -- a start step never stops Parseh
            print("!! %s: %s" % (label.lower(), e), flush=True)
        finally:
            work.close()
            START_STEPS.append((label, round(time.time() - t, 4), threading.current_thread().name))
        background.breathe()
    LAUNCH["steps"].set()


# START STEPS THAT WAIT FOR THE SOCKET (a0.7.5): run once, after the first bind and before the first answer, so
# /__ready and the pages answer while they work.  Each is (name, fn), run in its own daemon thread; a lane that
# moves a start step out of main() adds its line here.
_SYNC_START = {}     # main() -> sync_after_bind(): the shelves, once the sync's cheap part has started


def sync_after_bind():
    """THE SYNC'S START, AFTER THE BIND (a0.7.5, P1): a write a crash cut off finished (its record says
    "recovering" in /__work meanwhile, lib/syncexchange.py), and only then the change log's first scan and its
    flushing (synclog.start: the scan must not record a half-written unit as this computer's change), the
    scheduler (syncexchange.start: the start's sync, with each partner as it can) and the jobs' loop
    (syncjobs.start).  The ops were registered before the bind (main())."""
    shelves = _SYNC_START.get("shelves")
    if shelves is None:                 # the sync could not start (main() said why)
        return
    try:
        import synclog
        import syncexchange
        syncexchange.recover_at_start()
        served = synclog._FIRST_PAGE.is_set()  # a page answered before the log started (it was after the bind)
        synclog.start(shelves)
        if served:
            synclog.page_served()       # kept: its first scan waits for no page that already came
        syncexchange.start()
        if _SYNC_START.get("jobs"):     # lane D set up in main() (it is the exchange's partner, not its condition)
            syncjobs.start()
    except Exception as e:              # noqa: BLE001 -- sync never stops Parseh
        print("!! sync: could not start: %s" % e, flush=True)


AFTER_BIND = [
    ("tasks", tasks.start_up),          # the work left open: resumed, or closed with a sentence (lib/tasks.py)
    ("sync", sync_after_bind),          # a sync cut off finished, then the change log and the schedulers (P1)
    # the sweeps and the studio's start-up, lowered, after the first answer (a0.7.5 P2, START_AFTER_BIND above)
    ("start-steps", lambda: _after_bind_steps(list(START_AFTER_BIND))),
]


def _after_bind():
    LAUNCH["bound"] = time.monotonic()  # the launch's heavy work counts its longest wait from here (launch_settled)
    metered.bound()                     # the shell can say the network from now: its grace counts from here (a0.7.5)
    tasks.load()                        # cheap and synchronous: /__work's first answer lists the work left open
    if appmode.on():
        # a reader the last Parseh was moving into its place when it ended, before a page can ask for it (a0.8.7)
        try:
            readerfiles.finish_all(booklib.book_dirs(make_index.shelf_dir()))
        except Exception as e:          # noqa: BLE001
            print("!! readers: %s" % e, flush=True)
    try:
        syncjobs.at_start()             # ...and the jobs sent to a computer left open (a0.7.5 P4.1)
    except Exception as e:              # noqa: BLE001 -- the loop reads them a moment later anyway
        print("!! jobs: %s" % e, flush=True)
    for name, fn in AFTER_BIND:
        threading.Thread(target=fn, name="parseh-start-" + name, daemon=True).start()


def texts_tidy_start(store):
    """The daily tidy-up of the sentence store, on a thread of its own: an hour after the start, then once a day."""
    def run():
        import texts
        texts.STORE = store
        texts.REMOVE = texts.remove_here
        while True:
            time.sleep(3600)
            try:
                gone = texts.tidy()
                if gone:
                    print("texts: the tidy-up removed %d sentence%s no text or entry named for %d days"
                          % (len(gone), "" if len(gone) == 1 else "s", texts.UNNAMED_DAYS))
            except Exception:                   # noqa: BLE001 -- tried again tomorrow
                traceback.print_exc()
            time.sleep(86400 - 3600)
    threading.Thread(target=run, name="texts-tidy", daemon=True).start()


def _on_console_closed(stop):
    """Windows ends a program whose window is closed (or whose person logs off) with no signal Python can answer in
    time: `stop` runs in the console's own call, before it returns and Parseh is ended."""
    import ctypes

    def closed(event):
        if event in (2, 5, 6):                  # CTRL_CLOSE, CTRL_LOGOFF, CTRL_SHUTDOWN
            stop()
        return False                            # and then whatever would have happened
    try:
        _on_console_closed.kept = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)(closed)     # held: Windows calls it
        ctypes.windll.kernel32.SetConsoleCtrlHandler(_on_console_closed.kept, True)
    except (AttributeError, OSError):
        pass


def main():
    # A TEMPORARY FILE GOES IN .tmp/ HERE, never in the system's temp folder (lib/scratch.py): set before anything
    # can stage one; a test that boots this has set its own tree already, and keeps it
    if scratch.ROOT is None:
        scratch.ROOT = ROOT
    ap = argparse.ArgumentParser(description="%s -- the whole toolbox, one server" % NAME)
    # no default: a port given here is for this run, and a port nobody gave
    # is the one the Settings page keeps (config/network.json)
    ap.add_argument("port", nargs="?", type=int)
    ap.add_argument("--port", dest="port_opt", type=int)
    ap.add_argument("--host", default=None,
                    help="bind one address only (e.g. your Tailscale IP)")
    ap.add_argument("--local", action="store_true", help="bind 127.0.0.1 only")
    ap.add_argument("--http", action="store_true",
                    help="plain http, no TLS (screen capture and the clipboard "
                         "then work on localhost only)")
    ap.add_argument("--cert", action="store_true",
                    help="make a fresh certificate in .tls/ and exit")
    args = ap.parse_args()
    ownprograms.watch()             # every program started from here on is ended when Parseh stops (a0.8.8)
    # THE APP MODE (a0.7.1, lib/appmode.py): read once, here, from what the app
    # put in the environment; asked for without a launch key, nothing starts
    app = appmode.reload()
    if app and (appmode.problem() or args.cert):
        raise SystemExit("%s cannot start in the app mode: %s" % (
            NAME, appmode.problem() or "it makes no certificate"))
    if args.cert:
        make_cert(force=True)
        return
    # WHO DECIDES WHAT.  The Settings page decides the port and the doors
    # (lib/network.py); an argument here overrules it for this one run, which
    # is what the tests and `--local` are for, and says so on the page.
    RUN["port"] = (app and appmode.port()) or args.port_opt or args.port or network.port()
    RUN["forced_host"] = "127.0.0.1" if (args.local or app) else (args.host or "")
    RUN["host"] = RUN["forced_host"] or network.bind_host()
    # in the app mode: plain http on 127.0.0.1, whatever config/network.json
    # or the arguments say -- a device has no openssl to make a certificate,
    # and nothing but the app that started it may reach it
    RUN["scheme"] = "http" if (args.http or app) else "https"

    def _check_books():
        all_bks = booklib.all_books()
        if all_bks:
            print("books:")
        for b in all_bks:
            b.check_placement()                # a book filed under the wrong language folder
            print("  %-36s %s%s" % (b.rel_from_books(), b.lang.name,
                                    "" if b.has_audio else "  (no narration)"))
            if b.audio and not b.has_audio:    # a declared narration that is not there
                print("!! %s declares a narration at %s, which is missing -- the reader's "
                      "narration panel says so" % (b.slug, os.path.relpath(b.audio, ROOT)))

    # the studio's own start-up (studio_started) is after the bind, in _after_bind, or at its first page
    # A LANGUAGE ADDED ON THIS MACHINE BELONGS IN config/languages.json, which
    # no update touches, and not in lib/languages.json, which every update
    # replaces: a row an older lib/newlang.py (or a hand) put there is moved
    # across, once -- the next start finds nothing to move.  Then a word for
    # any row of the person's the registry had to leave out, and why.
    try:
        for line in languages.migrate():
            print(line)
    except (OSError, ValueError) as e:
        print("!! could not move this machine's languages to config/languages.json: %s" % e)
    for code, why in languages.PROBLEMS:
        print("!! languages: %s%s" % ((code + " left out: ") if code else "", why))
    # the built readers link lib/langs.css relatively: keep the file on disk
    # in step with the registry (make_index.py writes it at build time too)
    try:
        languages.write_css()
    except OSError as e:
        print("!! could not write lib/langs.css: %s (the route still answers)" % e)
    if not app:
        # kpsewhich and the fonts TeX wants: a device has no TeX (lib/appmode.py)
        studio.ensure_build_env_async()
    # THE CHANGE LOG OF SYNC (a0.7.0, docs/sync.md): this install's identity
    # made if it has none, the versions kept for a day cleaned, the whole shelf
    # compared with the log -- all on a thread of its own, so the start never
    # waits for it -- and from then on a flush a moment after each write.  The
    # shelves are the folders this server really serves; config/sync/ follows
    # prefs.STORE.
    try:
        import synclog
        sync_shelves = {"books": booklib.BOOKS_DIR, "videos": ytpages.VIDEOS, "anki": ANKI,
                        # store.LIB as it is, or -- the studio's library not loaded yet (a0.7.5 P2) -- its default
                        "library": LIBRARY if lazymod.pending(store) else str(store.LIB),
                        "clips": clips.DIR,
                        # --- a0.8.0 lane F: the Words door's personal state (wordstore.WORDS_DIR as it is, or its
                        # default, read without loading the door's modules before the bind)
                        "words": (sys.modules["wordstore"].WORDS_DIR if "wordstore" in sys.modules
                                  else WORDS),
                        # --- a0.8.7 the Texts shelf and its sentence store (texts.STORE as a harness set it)
                        "texts": (sys.modules["texts"].STORE if "texts" in sys.modules
                                  else os.path.join(HERE, "texts"))}
        if "decks" in sys.modules:
            # (decks.DIR as it is; while decks waits to be loaded (a0.7.5 P2) it is still its default, the folder
            # beside this file -- read without loading the decks and the renderer they bring before the bind)
            sync_shelves["exercises"] = (EXERCISES if lazymod.pending(sys.modules["decks"])
                                         else str(sys.modules["decks"].DIR))
        # a backup of Words or Texts being put back when Parseh was stopped is undone whole, before a page or the
        # sync's first scan can see half of it (a0.8.11, lib/storeswap.py)
        import storeswap
        # (the dictionary's and the reviews' too.  Each folder is looked at without loading the modules that keep it: they
        # are loaded only where a change was cut off, for their locks, since another Parseh may be at it right now)
        loaded = {n: sys.modules[n] for n in ("dictdoor", "glossreview") if n in sys.modules and not lazymod.pending(sys.modules[n])}
        for what, shelf_dir in (("words", sync_shelves["words"]), ("texts", sync_shelves["texts"]),
                                ("dictionary", (loaded["dictdoor"].STORE if "dictdoor" in loaded else None) or os.path.join(HERE, "dictionary")),
                                ("reviews", loaded["glossreview"].STORE if "glossreview" in loaded else os.path.join(HERE, "review"))):
            if storeswap.cut(shelf_dir):
                try:
                    dictdoor._AT["root"] = HERE
                    undone = wordsbackup.recover() if what == "words" else textsbackup.recover() if what == "texts" else \
                        otherstores.recover(what, shelf_dir)
                    if undone:
                        print("!! " + storeswap.said(shelf_dir, undone), flush=True)
                except Exception as e:              # noqa: BLE001 -- the other stores are looked at all the same, and sync starts
                    print("!! a backup cut off in %s could not be undone: %s" % (shelf_dir, e), flush=True)
        # --- lane B (the exchange): a write a crash cut off is finished
        # BEFORE the first scan could record it as this computer's change --
        # since a0.7.5 after the bind, in sync_after_bind (AFTER_BIND); here
        # only what is cheap: the ops registered (a partner is answered, or
        # told busy, from the first moment) and the start's sessions opened,
        # "recovering" while a journal waits (lib/syncexchange.py prepare())
        import syncunits
        import syncexchange
        syncunits.configure(**sync_shelves)
        syncexchange.prepare()
        _SYNC_START["shelves"] = sync_shelves   # from here the exchange starts after the bind, whatever follows
        # --- end lane B
        texts_tidy_start(sync_shelves["texts"])
        # --- lane C (the rules, lib/syncrules.py): the situations the exchange hands over
        import syncrules
        syncrules.install()
        # --- end lane C
        # --- lane D: jobs lent between paired computers (lib/syncjobs.py)
        syncjobs.FINISH["estimate"] = lent_estimate_answer
        # --- lane J: a studio document's PDF built here for a paired computer (the studio's own build_pdf)
        syncjobs.DOC_BUILD = lambda *a, **k: studio.build_lent(*a, **k)    # the studio loaded when asked
        syncjobs.ON_APPLIED.append(lent_applied)
        # --- lane G: builds travel with their source (lib/syncbuilds.py)
        import syncbuilds
        syncbuilds.ON_ARRIVED.append(lambda uids: builds_arrived(uids))
        # a0.8.5: the Books page after a sync changed the shelf here (written once, not once a book)
        syncexchange.ON_TAKEN.append(books_after_sync)
        syncexchange.ON_MOVED.append(books_after_sync)
        syncexchange.ON_REMOVED.append(books_after_sync)
        syncexchange.AFTER_PULL.append(lambda *_: books_page_soon(0.5, "sync"))
        syncexchange.AFTER_PULL.append(lambda *_: __import__("wordown").shelf_changed())
        readers_with_sync()
        # a0.7.1 4B: the recorder page a headless Chromium opens is this server's own, on localhost
        syncjobs.LOCAL_BASE = "http://127.0.0.1:%d" % (RUN["port"] or network.port())
        syncjobs.register()                     # its ops now; its loop after the bind (sync_after_bind)
        import owncopy                          # a0.8.7: a dictionary in its own language copied on request
        owncopy.register()                      # (docs/dictionary.md "A copy from a paired computer")
        _SYNC_START["jobs"] = True
        # "make this computer identical to <partner>" lists, then cancels, the jobs THIS computer asked
        # and that are still open (lib/syncrules.py JOBS / CANCEL_JOBS; integration of lanes C and D)
        syncrules.JOBS.append(lambda _partner: syncjobs.waiting_here())
        syncrules.CANCEL_JOBS.append(lambda _partner, jobs: [syncjobs.cancel(j["id"]) for j in jobs])
        # --- end lane D
    except Exception as e:                      # noqa: BLE001 -- sync never stops Parseh from starting
        print("!! sync: the change log could not start: %s" % e)
    # the daily look for a new version, which does nothing until somebody
    # ticks it on Settings > Updating Parseh (config/updates.json)
    if not app:                                 # an app is updated by its store
        threading.Thread(target=update_daily, daemon=True).start()

    os.chdir(ROOT)
    # ONE LOOP, BECAUSE THE SERVER MAY MOVE.  Saving the Network page binds a
    # different socket -- another port, or a closed door that turns
    # 0.0.0.0 into 127.0.0.1 -- and that has to happen without a restart and
    # without a terminal.  So the request writes the new address into RUN and
    # stops the server; here, and nowhere else, the old socket is closed and
    # the new one opened.  A stop button leaves `again` false and the loop
    # ends, exactly as it always did.
    # THE DRAWINGS NOTHING HAS ASKED FOR IN 30 DAYS, let go (the owner,
    # 2026-09-25) -- off the way in; and a drawing being made when the server
    # stops is stopped with it, whatever stops it
    readerpass.SOON = readers_soon
    threading.Thread(target=shelf_housekeeping, args=(app, _check_books), daemon=True).start()
    # WHAT A SERVER THAT WAS KILLED LEFT: the temporary audio and the program
    # half installed in stt/ (getstt.sweep, which sttjobs.startup calls first),
    # and the held waveforms nobody adopted -- cleared off the way in, after
    # the bind (AFTER_BIND), never at import
    # (what a killed server left staged in .tmp/ is cleared after the bind: _after_bind)

    def _stop_drawings(*_a):
        # ONLY WHAT WAS EVER LOADED IS STOPPED (a0.7.5 P2): a module still waiting to be loaded (lib/lazymod.py) has
        # started nothing, and loading it here would hold the exit -- half a second of imports, .pyc written into
        # the install after the server was told to stop (they were seen to land after a kill)
        def running(mod):
            if isinstance(mod, str):
                mod = sys.modules.get(mod)
            return mod is not None and not lazymod.pending(mod)
        if running(latexdraw):
            latexdraw.stop_all()
        if running(latexbatch):
            latexbatch.shutdown()      # the helper that makes many documents' drawings, and its TeX
        try:
            if running("texpackages"):
                sys.modules["texpackages"].stop()
        except Exception:                                     # noqa: BLE001
            pass
        # a pip that is installing the speech program, a transcription, a
        # look at the graphics card: none of them may outlive the server
        try:
            if running(getstt):
                getstt.stop_all()
        except Exception:                                     # noqa: BLE001
            pass
        # the analyzers' program, and anything being fetched for it, goes with the server (only if it was ever asked for)
        try:
            if running("getanalysis"):
                sys.modules["getanalysis"].stop_all()
        except Exception:                                     # noqa: BLE001
            pass
        # the sentence model's install and its program go with the server (only if they were ever asked for)
        try:
            if running("getsentmodel"):
                sys.modules["getsentmodel"].stop_all()
        except Exception:                                     # noqa: BLE001
            pass
        # a download of the pictograms is stopped between two pictures, and carries on next time
        try:
            if running(getarasaac):
                getarasaac.stop_all()
        except Exception:                                     # noqa: BLE001
            pass
        # the working copies of files opened from the computer that hold nothing unsaved (a0.5.2);
        # one that does stays, and the next start offers it back (none were opened if the studio never loaded)
        try:
            if not lazymod.pending(studio):
                studio.openfile.shutdown()
        except Exception:                                     # noqa: BLE001
            pass
        # a job's programs, each in a group of its own (lib/stopping.py; nothing where it was never loaded, or is not there)
        try:
            if running("stopping"):
                sys.modules["stopping"].end_all()
        except Exception:                                     # noqa: BLE001
            pass
        # AND WHATEVER ELSE PARSEH STARTED (a0.8.8, lib/ownprograms.py): the hidden Chrome that records a video, a
        # book's build, an alignment, a translator -- the stops above are the gentler ones, this is all the rest
        try:
            ownprograms.end_all()
            if running("jobsrecord"):
                sys.modules["jobsrecord"].stopped()
        except Exception as e:                                # noqa: BLE001
            print("!! a program Parseh started could not be ended: %s" % e)
    import atexit
    atexit.register(_stop_drawings)
    # A SIGNAL, OR THE WINDOW CLOSED: a terminal closed sends SIGHUP (left alone where whoever started Parseh said to
    # ignore it, as nohup does), Ctrl-Break on Windows SIGBREAK
    for name in ("SIGTERM", "SIGHUP", "SIGBREAK"):
        try:
            sig = getattr(signal, name)
            if signal.getsignal(sig) != signal.SIG_IGN:
                signal.signal(sig, lambda *a: (_stop_drawings(), sys.exit(0)))
        except (ValueError, AttributeError, OSError):
            pass
    if os.name == "nt":
        _on_console_closed(_stop_drawings)
    # what Android's share sheet left in the app's inbox while the server was not running
    if appmode.inbox():
        threading.Thread(target=later_inbox, name="later-inbox", daemon=True).start()
    good = None                    # the last address that worked, to fall back on
    first = True
    while True:
        try:
            ctx = None if (args.http or app) else tls_context()
            httpd = Server((RUN["host"], RUN["port"]), Handler, ctx)
        except (OSError, ssl.SSLError) as e:
            why = (network.free_port(RUN["port"], RUN["host"]) if isinstance(e, OSError)
                   else "") or str(e)
            print("!! %s cannot serve on %s:%d -- %s" % (NAME, RUN["host"], RUN["port"], why))
            if good is None or (RUN["host"], RUN["port"]) == good[:2]:
                # nothing left to fall back to: either this is the first bind,
                # or the address that WAS working has gone too while we were
                # moving off it.  Better to stop and say so than to spin here
                raise SystemExit(
                    "%s could not start. Stop whatever holds the port, or start %s on\n"
                    "another one; the Network page under Settings moves it for good."
                    % (NAME, NAME))
            # it was moved from the page and the move did not take: back to
            # the address that was working, with the settings that named it,
            # so the page it was saved from can be reached and told why
            print("   keeping the address that worked: %s:%d" % good[:2])
            RUN["host"], RUN["port"] = good[0], good[1]
            try:
                network.save(good[2], check_port=False)
            except (network.NetworkError, OSError) as back:
                print("!! and config/network.json still says otherwise: %s" % back)
            continue
        STUDIO_SERVER["instance"] = httpd     # so the studio's stop button works too, now or once it is loaded
        if not lazymod.pending(studio):
            studio.SERVER["instance"] = httpd
        _announce(ctx, first)
        if first:
            _after_bind()
        first = False
        doc = network.settings()
        good = (RUN["host"], RUN["port"],
                {k: doc[k] for k in ("port", "vpn", "lan", "paired", "extra", "cert")})
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            RUN["again"] = False
        finally:
            httpd.server_close()
        if not RUN["again"]:
            break
        RUN["again"] = False
        print("\n%s is moving to %s:%d ..." % (NAME, RUN["host"], RUN["port"]))
    if RUN.get("update"):
        print("stopped, to be updated.", flush=True)
        if os.environ.get("PARSEH_LAUNCHER") == "1":
            # lib/launcher.py runs the update in its own window, and then
            # starts the new version there (lib/updater.py, WHY A HELPER)
            sys.exit(updater.LAUNCHER_EXIT)
        return
    if not app:
        print("stopped.")


if __name__ == "__main__":
    main()
