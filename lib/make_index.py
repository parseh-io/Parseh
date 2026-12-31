#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the book library page, books/index.html.

    python3 lib/make_index.py

Lists every directory under books/<language>/ that has a book.json (and,
from the layout before languages, one directly under books/).  There is no
list of titles in this file: adding a book means adding a directory.  The
cards are grouped by language, in the registry's order, each group under a
heading with the language's names; above them the chip row every index page
of the toolbox carries (languages.chips_html), which lib/parseh.js wires to
the shared `parseh_lang` preference so a click hides the other languages'
cards and headings.

The page is served by ../serve.py at /books/ and links each reader by a
relative path, so it also opens straight off the disk.

It also carries the way back IN for a bundle -- bundle_panel below, which
the video index (youtube/lib/ytpages.py) imports, so that both doors take a
bundle back the same way and answer with the same words.
"""
from functools import lru_cache
import hashlib
import html
import json
import os
import re
import sys
import tempfile
import threading
import time

LIB = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, LIB)
import books as booklib                                       # noqa: E402
from books import all_books, book_dirs, ROOT, BOOKS_DIR       # noqa: E402
import scratch                                                # noqa: E402
import languages                                              # noqa: E402
import making                                                 # noqa: E402  a book an agent is still making says so on its card
import shelffind                                              # noqa: E402  the find bar every shelf carries (a0.7.3)

APP_NAME = "Parseh"


def esc(s):
    return html.escape(s or "", quote=True)


# --------------------------------------------------- taking a bundle back
# A book's reader and a video's player each offer a __download: the authored
# files, zipped, to work on somewhere else.  This is the door back in, and
# the two doors must answer alike -- what was installed, which of a book's
# three shapes it came in, where it went, what is still to build -- so it is
# written once here and ytpages imports it.
#
# It carries its own stylesheet and names no class it did not define: the
# library page loads nothing but parseh.css, while the video index also has
# youtube/lib/style.css, and a panel that looked different in one door would
# be a second thing to learn.  Everything is a --token, so both themes work.
PANEL_CSS = """
<style>
.take{border:1px dashed var(--rule);border-radius:12px;background:var(--card);
  padding:18px 20px;margin-top:26px}
.take h2{font-size:16px;font-weight:400;line-height:1.3;margin:0 0 6px;color:var(--link,var(--accent))}
.take p.lede{color:var(--dim);font-size:13.5px;line-height:1.6;margin:0 0 12px}
.take .zone{border:1.5px dashed var(--rule);border-radius:10px;padding:22px 14px;
  text-align:center;cursor:pointer;transition:border-color .12s,background .12s}
.take .zone:hover,.take .zone.over,.take .zone:focus{border-color:var(--accent);
  background:color-mix(in srgb,var(--accent) 6%,transparent);--link:var(--on-hl);outline:none}
/* off the disk there is no server to post to: the zone stops pretending to
   be a button rather than failing on the click */
.take .zone.dead,.take .zone.dead:hover{cursor:default;border-color:var(--rule);
  background:none}
.take .zone .big{font-size:15px;color:var(--ink)}
.take .zone .small{font-size:12.5px;color:var(--faint);margin-top:4px}
.take .msg{font-size:13.5px;line-height:1.6;color:var(--dim);border:1px solid var(--rule);
  border-left-width:3px;border-radius:7px;padding:10px 12px;margin-top:12px}
.take .msg.good{border-left-color:var(--ok)}
.take .msg.warn{border-left-color:var(--warn)}
.take .msg.bad{border-left-color:var(--danger);color:var(--danger)}
.take .msg.busy{border-left-color:var(--accent);opacity:.75}
.take .msg b{color:var(--ink)}
.take .msg.bad b{color:inherit}
.take code{font-family:ui-monospace,Menlo,monospace;font-size:12px;background:var(--bg);
  border:1px solid var(--rule);border-radius:4px;padding:1px 5px;overflow-wrap:break-word}
.take ul{margin:7px 0 0;padding-left:18px}
.take li{margin:3px 0}
.take .act{display:flex;gap:9px;flex-wrap:wrap;align-items:center;margin-top:11px}
.take .btn{font:inherit;font-size:13px;padding:7px 13px;border:1px solid var(--rule);
  border-radius:7px;background:var(--bg);color:var(--ink);cursor:pointer;
  text-decoration:none;white-space:nowrap}
.take .btn:hover{border-color:var(--accentlt);color:var(--link,var(--accent))}
.take .btn.go{background:var(--accent);border-color:var(--accent);color:var(--accent-fg)}
.take .btn.go:hover{color:var(--accent-fg);filter:brightness(1.12)}
.take .btn[disabled]{opacity:.6;cursor:wait}
.take .stat{font-size:12.5px;color:var(--dim);overflow-wrap:anywhere}
.take .stat.bad{color:var(--danger)}
</style>
"""

PANEL_HTML = """
<section class="take" id="take">
  <h2>&#8681; Bring a __KIND__ back</h2>
  <p class="lede">__LEDE__</p>
  <div class="zone" id="takezone" tabindex="0" role="button">
    <div class="big">Choose the zip &mdash; or drop it here</div>
    <div class="small">__WHAT__</div>
  </div>
  <input type="file" id="takefile" accept=".zip,application/zip,application/x-zip-compressed" hidden>
  <div class="msg" id="takemsg" hidden></div>
</section>
"""

# The one thing this script must never do is throw a refusal away: every
# answer the endpoint gives is a sentence written for the person who pressed
# the button, and the only work here is to put it on the page.
PANEL_JS = r"""
<script>
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var POST = __POST__, NAMES = __NAMES__;   // {code: name}, from the registry
  // A book's download comes in three shapes and the manifest says which, so
  // the answer can name it -- in the reader's own words, because the door
  // that wrote the zip and the door that takes it back must call the three
  // the same thing.  What is said of each is what the ZIP carries, which is
  // a fact of the manifest; what the toolbox then does with a narration
  // already on the shelf is bundle.py's to say, and it says it in the notes
  // below.  A video has no shapes and no such field, and gets no sentence.
  var SHAPES = {
    text: ['the text alone', 'it carries no narration at all &mdash; no recording, no ' +
           'timings, no alignment review, and its book.json says the book has none'],
    linked: ['everything but the recording', 'it carries the timings and the ' +
             'alignment review, but not the audio file itself'],
    full: ['all of it', 'the recording came with it']
  };
  var zone = $('takezone'), pick = $('takefile'), msg = $('takemsg');
  var chosen = null;                      // kept, so "replace" needs no second pick
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
    return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function say(cls, h) { msg.hidden = false; msg.className = 'msg ' + cls; msg.innerHTML = h; }
  function size(n) {
    n = Number(n) || 0;
    return n < 1024 ? n + ' bytes' : (n / 1024).toFixed(n < 102400 ? 1 : 0) + ' kB';
  }
  // the library page also opens straight off the disk, where there is no
  // server to post to: a control that cannot work says so instead
  if (location.protocol === 'file:') {
    zone.removeAttribute('tabindex');
    zone.className = 'zone dead';
    zone.innerHTML = '<div class="small">This page is open off the disk. Start the ' +
      'server and open it there to take a bundle back.</div>';
    return;
  }
  // on the activity list (lib/activity.js, through parseh.js) while the
  // zip goes up and is installed: a film-sized bundle takes minutes, and
  // every other page -- the hub above all -- says so too
  function working(label) {
    return window.Parseh && Parseh.working ? Parseh.working(label)
      : {url: function (u) { return u; }, end: function () {}};
  }
  function send(file, replace) {
    chosen = file;
    say('busy', 'Reading <b>' + esc(file.name) + '</b>&hellip;');
    var act = working('Uploading ' + file.name);
    fetch(act.url(POST + '?name=' + encodeURIComponent(file.name) + (replace ? '&replace=1' : '')),
      {method: 'POST', headers: {'Content-Type': 'application/zip'}, body: file})
      .then(function (r) { return r.json().then(function (j) { return [r.status, j]; }); })
      .then(function (pair) { act.end(!!(pair[1] && pair[1].ok)); done(pair[0], pair[1]); })
      .catch(function (e) { act.end(false); say('bad', esc(String(e))); });
  }
  function done(status, j) {
    if (j && j.ok) { return installed(j); }
    var sentence = esc((j && j.error) || ('the server answered ' + status));
    if (j && j.exists) {
      // the one refusal with a way forward: the sentence already names what
      // is there, and the button is called what the sentence calls it.
      // It is also the only moment before anything is written, so the shape
      // is named HERE and not only in the answer -- somebody about to
      // overwrite a narrated book with a bundle that carries no narration
      // should read that while there is still a "leave it" to press
      var about = SHAPES[j.audio];
      if (about) sentence += ' This one was packed as <b>' + esc(about[0]) +
        '</b>: ' + about[1] + '.';
      say('warn', sentence + '<div class="act"><button type="button" class="btn go" ' +
        'id="takereplace">replace</button><button type="button" class="btn" ' +
        'id="takecancel">leave it</button></div>');
      $('takereplace').onclick = function () { send(chosen, true); };
      $('takecancel').onclick = function () { msg.hidden = true; };
      return;
    }
    say('bad', sentence);
  }
  function installed(j) {
    var lang = NAMES[j.language] || j.language;
    // "an Italian book": Arabic, Italian and English take the other article,
    // and a sentence that gets it wrong is the first thing a reader notices
    var art = /^[aeiou]/i.test(lang) ? 'an ' : 'a ';
    var h = '<b>' + esc(j.name) + '</b> is in, at <code>' + esc(j.dir) + '</code> &mdash; ' +
      art + esc(lang) + ' ' + esc(j.kind) + ', ' + (j.files || []).length + ' files, ' +
      size(j.bytes) + '.';
    // install refuses a replace that would land anywhere but where the old
    // copy is, so naming the path again here would only repeat the one above
    if (j.replaced) h += ' It replaced the copy that was there.';
    // and which of the three shapes it was, whether or not it replaced
    // anything: it is the difference between a book that has a narration and
    // one that only says it has, and nothing else on the page shows it
    var shape = SHAPES[j.audio];
    if (shape) h += ' Packed as <b>' + esc(shape[0]) + '</b>: ' + shape[1] + '.';
    if ((j.notes || []).length) h += '<ul><li>' + j.notes.map(esc).join('</li><li>') + '</li></ul>';
    var act = [];
    // A BOOK IS NOT BUILT FROM HERE.  It is on the shelf the moment it is
    // installed -- the server writes the library page again as part of the
    // answer -- so it stands among the others, grey, exactly like a book
    // nobody has built yet, and the `build` button on its own card builds it.
    // There used to be a second build here, with its own ways of going
    // wrong; one way to build a book is fewer than two.
    if (j.kind === 'book')
      h += ' It is on the shelf now, <b>not built yet</b>: reload the list and ' +
        'press <b>build</b> on its card, as for any book that has never been built.';
    if (j.library && j.library.ok === false)
      h += ' (The list could not be written again' +
        (j.library.error ? ': ' + esc(j.library.error) : '') +
        ' — <button type="button" class="plain" data-relist>write the list again</button>' +
        ' if it stays empty.)';
    // a book's reader is not in a bundle -- it is built -- so the link is
    // offered only when install says it carried an old one over
    var href = j.kind === 'video' ? '/youtube/v/' + encodeURIComponent(j.name) + '/'
      : ((j.kept || []).indexOf('reader') >= 0 ? '/' + j.dir + '/reader/' : '');
    if (href) act.push('<a class="btn go" href="' + esc(href) + '">Open the ' +
      (j.kind === 'video' ? 'player' : 'reader') + ' &rarr;</a>');
    act.push('<button type="button" class="btn go" ' +
      'id="takereload">reload the list</button>');
    h += '<div class="act">' + act.join('') + '</div>';
    say('good', h);
    if ($('takereload')) $('takereload').onclick = function () { location.reload(); };
  }
  zone.onclick = function () { pick.click(); };
  zone.onkeydown = function (e) {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick.click(); }
  };
  // the input is emptied after every pick: a refusal is usually mended in
  // the same zip, and a file input fires nothing when the file chosen is the
  // one it is already holding
  pick.onchange = function () {
    var f = pick.files[0];
    pick.value = '';
    if (f) send(f, false);
  };
  ['dragenter', 'dragover'].forEach(function (n) {
    zone.addEventListener(n, function (e) { e.preventDefault(); zone.classList.add('over'); });
  });
  ['dragleave', 'drop'].forEach(function (n) {
    zone.addEventListener(n, function (e) { e.preventDefault(); zone.classList.remove('over'); });
  });
  zone.addEventListener('drop', function (e) {
    var f = e.dataTransfer && e.dataTransfer.files[0];
    if (f) send(f, false);
  });
})();
</script>
"""

_PANEL_LEDE = {
    "book": "A reading edition you took away with the reader's <b>download</b>, worked on "
            "elsewhere, and zipped up again. Its authored files &mdash; the chapters, "
            "book.json, the sources the fidelity checks read &mdash; go back where they "
            "came from; its narration, its PDF and its built reader stay as they are. "
            "A narrated book is downloaded in one of three shapes &mdash; <b>the text "
            "alone</b>, <b>everything but the recording</b>, <b>all of it</b> &mdash; and "
            "every bundle's manifest says which it is &mdash; so a zip that carries no "
            "narration says so, and says so before it replaces a book that has one.",
    "video": "A video you took away with the player's <b>download</b>, worked on elsewhere, "
             "and zipped up again. video.json, annotations.json, the transcript and the "
             "part files go back where they came from, and the player reads them at once.",
}


SHELF_HTML = """
<section class="take shelf" id="shelf">
  <h2>&#8681; The whole shelf</h2>
  <p class="lede">__SHELF_DESCRIPTION__</p>
  <p class="row">
    <a class="btn" id="shelfget" href="__BACKUP__">Backup every __KIND__</a>
    <button type="button" class="btn" id="shelfput">Load from backup</button>
    <input type="file" id="shelffile" accept=".zip,application/zip,application/x-zip-compressed" hidden>
    <small class="backupday" data-backup-day="__KIND__"></small>
  </p>
  <script src="/lib/backupday.js" defer></script>
  <div class="msg" id="shelfmsg" hidden></div>
</section>
"""

SHELF_JS = """
<script>
(function () {
  var get = document.getElementById('shelfget');
  var put = document.getElementById('shelfput');
  var pick = document.getElementById('shelffile');
  var msg = document.getElementById('shelfmsg');
  if (!get || !put || !pick) return;
  function say(cls, html) {
    msg.hidden = false; msg.className = 'msg ' + cls; msg.innerHTML = html;
  }
  // OPENED OFF THE DISK there is no server to ask, and a link to one would
  // 404 without a word.  The panel above says the same of itself.
  if (location.protocol === 'file:') {
    get.removeAttribute('href');
    get.classList.add('off'); put.disabled = true;
    say('note', 'Open this page from the toolbox&rsquo;s own address to back up or restore.');
    return;
  }
  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function plural(n, one) { return n + ' ' + (n === 1 ? one : one + 's'); }
  // on the activity list while the backup goes up and is put back (as the
  // panel above does for one bundle)
  function working(label) {
    return window.Parseh && Parseh.working ? Parseh.working(label)
      : {url: function (u) { return u; }, end: function () {}};
  }
  function send(file, replace) {
    say('busy', 'Putting <b>' + esc(file.name) + '</b> back&hellip; this can take a while.');
    put.disabled = true;
    var act = working('Restoring from ' + file.name);
    return fetch(act.url('__RESTORE__?name=' + encodeURIComponent(file.name) + (replace ? '&replace=1' : '')), {
      method: 'POST', headers: {'Content-Type': 'application/zip'}, body: file
    }).then(function (r) { return r.json().then(function (j) { return [r, j]; }); })
      .then(function (pair) {
        var j = pair[1];
        act.end(!!j.ok);
        if (!j.ok) { say('bad', esc(j.error || 'that could not be put back')); return; }
        var back = (j.restored || []).length, kept = (j.kept || []).length;
        var notes = j.warnings || [];
        if (kept && !replace) {
          say('ask', plural(kept, '__KIND__') + ' here already were left as they are: <b>'
              + esc((j.kept || []).slice(0, 4).join(', ')) + '</b>.'
              + ' <button type="button" class="btn" id="shelfrep">Replace them</button>'
              + ' <button type="button" class="btn" id="shelfkeep">Keep mine</button>'
              + '<br><small>Replacing sends the backup again and loses anything'
              + ' written since it was made.</small>');
          document.getElementById('shelfrep').onclick = function () { send(file, true); };
          document.getElementById('shelfkeep').onclick = function () {
            say('ok', plural(back, '__KIND__') + ' put back; the rest left as they are.');
          };
          return;
        }
        // a warning is not a failure: something put back and something
        // skipped is still something put back
        say(back ? 'ok' : 'bad', plural(back, '__KIND__') + ' put back'
            + (kept ? ', ' + kept + ' left as they are' : '')
            + (notes.length ? '<br><small>' + esc(notes[0]) + '</small>' : '')
            + (back ? ' &mdash; <a href="">reload the page</a> to see them.' : '.'));
      })
      .catch(function (e) { act.end(false); say('bad', esc(e.message || 'that could not be sent')); })
      .then(function () { put.disabled = false; });
  }
  put.addEventListener('click', function () { pick.click(); });
  pick.addEventListener('change', function () {
    var f = pick.files && pick.files[0];
    pick.value = '';
    if (f) send(f, false);
  });
})();
</script>
"""


def shelf_panel(kind, backup, restore):
    """Backup and restore for the WHOLE shelf, beside the door one book or
    one video comes in by.

    The two are deliberately next to each other: the panel above takes one
    bundle, and a backup is nothing but every one of those bundles in a zip
    -- so what this gives can be taken apart and fed to that, one at a time,
    on a day when only one of them is wanted.
    """
    description = (
        "Back up the whole book shelf as one zip. It holds one "
        "<b>all of it</b> bundle per book: its text, its notes and its "
        "recordings with their timings. "
        "Each bundle is a zip the door above can take on its own."
        if kind == "book" else
        "Back up the whole video shelf as one zip. It holds one bundle per "
        "video &mdash; the same zips the door above "
        "takes one at a time &mdash; so any video can be put back by hand."
    )
    return (SHELF_HTML.replace("__KIND__", kind)
            .replace("__SHELF_DESCRIPTION__", description).replace("__BACKUP__", backup)
            + SHELF_JS.replace("__KIND__", kind).replace("__RESTORE__", restore))


def bundle_panel(kind, post):
    """The file picker that posts a bundle to `post` and shows what came back.

    `kind` is the one this door deals in ("book"/"video"): the endpoint
    refuses the other kind by name, and the words here say which is meant.
    The language names are embedded from the registry, so the answer can
    say "a Japanese book" from the code the endpoint returns.
    """
    names = {L.code: L.name for L in languages.LANGS.values()}
    return (PANEL_CSS
            + PANEL_HTML.replace("__KIND__", kind)
                        .replace("__LEDE__", _PANEL_LEDE[kind])
                        .replace("__WHAT__", "&lt;%s&gt;-%s.zip, the download the %s offers"
                                 % ("slug" if kind == "book" else "id", kind,
                                    "reader" if kind == "book" else "player"))
            + PANEL_JS.replace("__POST__", json.dumps(post))
                      .replace("__NAMES__", json.dumps(names, ensure_ascii=False)
                               .replace("</", "<\\/")))


_META_LOCK = threading.Lock()


def _read_meta(path):
    # The CSS and scripts before META can be much bigger than the metadata.
    # Discard them a block at a time, keeping a possible split marker.
    marker = b"const META="
    with open(path, "rb") as reader:
        buf = b""
        while marker not in buf:
            block = reader.read(16384)
            if not block:
                return {"built": False}
            buf = buf[-len(marker):] + block
        buf = buf.split(marker, 1)[1]
        while True:
            if b"};" in buf:
                try:
                    text = buf.decode("utf-8", errors="replace")
                    meta, end = json.JSONDecoder().raw_decode(text)
                    if isinstance(meta, dict) and text[end:].startswith(";"):
                        return dict(meta, built=True)
                except ValueError:
                    pass  # a literal }; inside an incomplete string
            block = reader.read(16384)
            if not block:
                return {"built": False}
            buf += block


@lru_cache(maxsize=2048)
def _reader_meta(path, size, modified, device, inode, changed):
    # A small reader costs less to read than a separate file. Larger ones
    # share the installation's cache, outside every book and exported shelf.
    if size <= 32768:
        return _read_meta(path)
    try:
        folder = _reader_meta_folder()
    except OSError:
        return _read_meta(path)
    key = _reader_meta_key(path)
    cache = os.path.join(folder, key + ".json")
    stamp = [size, modified, device, inode, changed]
    try:
        with open(cache, encoding="utf-8") as f:
            record = json.load(f)
        if (isinstance(record, list) and len(record) == 2 and record[0] == stamp
                and isinstance(record[1], dict) and isinstance(record[1].get("built"), bool)):
            return record[1]
    except (OSError, ValueError):
        pass
    meta = _read_meta(path)
    tmp = None
    try:
        os.makedirs(folder, mode=0o700, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder,
                                         prefix=".writing-", delete=False) as f:
            tmp = f.name
            json.dump([stamp, meta], f, ensure_ascii=False)
        os.replace(tmp, cache)
        tmp = None
    except OSError:
        pass
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass
    return meta


def _reader_meta_folder():
    return os.path.join(scratch.root(), ".cache", "reader-meta")


def _reader_meta_key(path):
    return hashlib.sha256(os.fsencode(os.path.realpath(path))).hexdigest()


PRUNE_READER_META_EVERY = 86400


def prune_reader_meta(books=None, now=None):
    """The counts kept for readers that are no longer there, let go -> how many records went.  At most once a day
    (the folder's .pruned says when it last ran); a record is named by its reader's path, so the shelf's readers are
    named again and what is not among them goes, with a half-written one a stopped server left.  Cheap: one name
    per book, one listing."""
    now = time.time() if now is None else now
    try:
        folder = _reader_meta_folder()
    except OSError:
        return 0
    stamp = os.path.join(folder, ".pruned")
    try:
        if now - os.path.getmtime(stamp) < PRUNE_READER_META_EVERY:
            return 0
    except OSError:
        pass                                    # never pruned, or no folder yet
    try:
        names = os.listdir(folder)
    except OSError:
        return 0
    keep = {_reader_meta_key(b.reader_html) + ".json" for b in (all_books() if books is None else books)}
    gone = 0
    for name in names:
        record = len(name) == 69 and name.endswith(".json")
        stale = name.startswith(".writing-")
        if not ((record and name not in keep) or stale):
            continue
        p = os.path.join(folder, name)
        try:
            if stale and now - os.path.getmtime(p) < PRUNE_READER_META_EVERY:
                continue                        # one being written now
            os.unlink(p)
            gone += 1
        except OSError:
            pass
    try:
        with open(stamp, "w"):
            pass
        os.utime(stamp, (now, now))
    except OSError:
        pass
    return gone


def stats(book):
    """The reader's META, invalidated by rebuilds, edits and removal."""
    try:
        st = os.stat(book.reader_html)
        with _META_LOCK:
            return _reader_meta(book.reader_html, st.st_size, st.st_mtime_ns,
                                st.st_dev, st.st_ino, st.st_ctime_ns).copy()
    except OSError:
        return {"built": False}


def known_stats(book):
    """A card can open an existing reader while its counts are being read."""
    return {"built": os.path.isfile(book.reader_html)}


def gloss_tag(st, book=""):
    """The card's glossing progress, as a video's card has it -> [tag], or [] for a reader built before the reader
    counted it (tex2html META "glossed", "glossable"): read from the reader's head, which stats() reads anyway,
    so a book of thousands of chunks costs the library page nothing (6.19).  lib/mobile.py's shelf asks too."""
    n, tot = st.get("glossed"), st.get("glossable")
    if not isinstance(n, int) or not isinstance(tot, int) or not tot:
        return []
    at = ' data-book="%s"' % esc(book) if book else ""
    if n < tot:
        return ['<span class="tag on" data-glossed="%d/%d"%s>%d of %d chunks glossed</span>' % (n, tot, at, n, tot)]
    return ['<span class="tag on" data-glossed="%d/%d"%s>%d chunks glossed</span>' % (n, tot, at, tot)]


def added(b):
    """When a book came to the shelf, for the find bar's "Recently added" (lib/shelffind.py): its book.json's
    "added" or "created" where it says, else when its book.json was last written."""
    said = b.meta.get("added") or b.meta.get("created")
    if isinstance(said, str) and said:
        return said
    try:
        return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(os.path.getmtime(os.path.join(b.dir, "book.json"))))
    except (OSError, AttributeError, TypeError):
        return ""


def find_attrs(b, opened=None):
    """What a search on a shelf finds a book by, and orders it by (a0.7.3, P1): its titles, native and Latin, its
    authors, its blurb, its language and the variety it is written in."""
    L = b.lang
    words = [b.title, b.title_latin, b.meta.get("title_en", ""), b.author, b.author_latin, b.meta.get("blurb", ""),
             L.variety_name_of(getattr(b, "variety", None)), b.slug] + shelffind.lang_words(L)
    return shelffind.item(words, added(b), b.title_latin or b.title or b.slug, opened)


def card(b):
    st = stats(b)
    L = b.lang
    tags = []
    # A BOOK AN AGENT IS STILL MAKING says where the making stands, from its
    # making.json (lib/making.py).  The page is a file, written when a book
    # is built and not when the agent writes a batch, so this is what the
    # making was the last time it was written; the script at the foot of the
    # page asks the server again, and moves it while the tab is open.
    made = making.is_making(b.dir)
    if made:
        doc, _bad = making.read(b.dir)
        tags.append('<span class="tag on" data-making-tag>being made &middot; %s</span>'
                    % esc(making.stage_words(doc or {})))
    # THE VARIETY IT IS WRITTEN IN (Arabic's dialects: book.json `variety`), by its name
    variety = getattr(b, "variety", None)
    if L.variety_name_of(variety):
        tags.append('<span class="tag" data-variety="%s">%s</span>'
                    % (esc(variety), esc(L.variety_name_of(variety))))
    if st.get("built"):
        tags.append('<span class="tag">%s chapters</span>'
                    % len(st.get("chapters", [])))
        tags.append('<span class="tag">%s subparagraphs</span>' % st.get("subs", 0))
        # Keep the last known count when opening the generated library off
        # disk. Served pages reveal the current count when the response lands.
        tags.extend(gloss_tag(st, b.rel_from_books()) or
                    ['<span class="tag on" hidden data-book="%s" data-glossed=""></span>'
                     % esc(b.rel_from_books())])
        if b.has_audio:
            n, tot = st.get("timed", 0), st.get("subs", 0)
            tags.append('<span class="tag on">audio &middot; %d/%d timed</span>'
                        % (n, tot))
        else:
            tags.append('<span class="tag no">no audio yet</span>')
    else:
        tags.append('<span class="tag no">not built yet</span>')

    # the reader's own file, not its directory: a directory URL is fine when
    # serve.py answers, but the page also opens off the disk, where only a
    # file resolves
    href = b.rel_from_books() + "/reader/index.html"
    cls = "book" if st.get("built") else "book pending"
    # building it from here: the server runs ./build.sh as a job and parseh.js
    # polls it.  A book with no reader has nothing for its card to open, so
    # the whole card builds it; a built one keeps the button in the corner.
    build = "%s/__build" % b.rel_from_books()
    what = b.title_latin or b.slug
    # The title and author are in the book's language: they carry its lang
    # and dir, and the card's data-lang picks the face (parseh.css reads the
    # --tl-font token langs.css sets for that data-lang).
    attrs = L.html_attrs()
    # the x is inside the card's own <a>, as the studio's is: parseh.js
    # catches it in the capture phase so the click never follows the link
    delete_btn = ('<button type="button" class="card-del" title="take this book '
                  'off the shelf" data-del="%s/__delete" data-what="%s">'
                  '&#10005;</button>'
                  % (esc(b.rel_from_books()), esc(b.title_latin or b.slug)))
    build_btn = ('<button type="button" class="card-build" title="%s" data-build="%s" '
                 'data-what="%s">%s</button>'
                 % ("build it again: the PDF and the reader" if st.get("built")
                    else "build this book: its reader and its PDF",
                    esc(build), esc(what), "rebuild" if st.get("built") else "build"))
    whole = "" if st.get("built") else ' data-build="%s" data-what="%s"' % (esc(build), esc(what))
    if made:
        whole += ' data-making="%s"' % esc(b.rel_from_books())
    whole += find_attrs(b)
    return """<a class="%s" href="%s" data-lang="%s"%s>
  %s%s
  <div class="fa"%s>%s</div>
  <div class="by"%s>%s</div>
  <div class="lat">%s <i>&mdash; %s</i></div>
  <div class="blurb">%s</div>
  <div class="tags">%s</div>
</a>""" % (cls, esc(href), esc(L.code), whole, delete_btn, build_btn, attrs, esc(b.title), attrs, esc(b.author),
           esc(b.title_latin), esc(b.author_latin),
           esc(b.meta.get("blurb", "")), "".join(tags))


# A CARD OF A BOOK BEING MADE MOVES while the page is open: the stage and how long
# ago the agent last wrote, asked of the server for each such card and again every
# few seconds while the tab is showing.  A page opened off the disk has no server
# to ask and keeps what it was written with; so does one that cannot reach it.
MAKING_JS = """<script>
(function () {
  if (location.protocol === 'file:') return;
  var cards = Array.prototype.slice.call(document.querySelectorAll('a.book[data-making]'));
  if (!cards.length) return;
  function ago(s) {
    s = Math.max(0, Math.round(s));
    if (s < 90) return 'just now';
    if (s < 5400) return Math.round(s / 60) + ' minutes ago';
    if (s < 129600) return Math.round(s / 3600) + ' hours ago';
    return Math.round(s / 86400) + ' days ago';
  }
  function poll() {
    cards.forEach(function (card) {
      if (!card.hasAttribute('data-making')) return;          // its making ended while the page was open
      fetch(card.getAttribute('data-making') + '/__making', {cache: 'no-store'})
        .then(function (r) { return r.json(); })
        .then(function (j) {
          var tag = card.querySelector('[data-making-tag]');
          if (!tag || !j.ok) return;
          if (!j.making) { tag.textContent = 'finished'; card.removeAttribute('data-making'); return; }
          tag.textContent = 'being made \u00b7 ' + j.words +
            (j.updated ? ' \u00b7 ' + ago(j.now - j.updated) : '');
        }).catch(function () {});
    });
  }
  poll();
  setInterval(function () { if (!document.hidden) poll(); }, 8000);
})();
</script>"""


# WRITE THE LIST AGAIN (TO-DO §5.5): this page is a file the server writes
# after whatever changes the shelf; a book folder put there some other way,
# or a write that failed, is mended by this button (POST /books/__relist)
# rather than by a command.  One delegated handler, for the footer's button
# and the one an upload's answer draws when the list could not be written.
RELIST_JS = """<script>
(function () {
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('[data-relist]');
    if (!b) return;
    ev.preventDefault();
    var said = document.querySelector('[data-relist-said]');
    function say(t, bad) { if (said) { said.textContent = t; said.className = bad ? 'bad' : ''; } }
    b.disabled = true; say('writing it…');
    fetch('/books/__relist', {method: 'POST', cache: 'no-store'})
      .then(function (r) { return r.json(); })
      .then(function (j) {
        b.disabled = false;
        if (j.ok) { say('written'); location.reload(); return; }
        say('it could not be written: ' + (j.error || 'no reason given'), true);
        if (!said) alert('The list could not be written: ' + (j.error || 'no reason given'));
      })
      .catch(function () { b.disabled = false; say('Parseh’s computer did not answer', true); });
  });
})();
</script>"""


# EACH CARD'S GLOSSING AS IT STANDS NOW (6.19).  The page is written when a book is added, not when a chunk is
# glossed in the reader -- which rebuilds the reader and not this page -- so the counts are asked of the server
# (/books/__glossing, two numbers a book read from its reader) when the page opens and whenever it is come back
# to.  A page opened off the disk keeps the counts it was written with.
GLOSSING_JS = """<script>
(function () {
  if (location.protocol === 'file:') return;
  function reveal() { document.documentElement.classList.remove('awaiting-glosses'); }
  // If the connection disappears, the page still has its build-time figures.
  setTimeout(reveal, 1500);
  function ask() {
    fetch('/books/__glossing', {cache: 'no-store'})
      .then(function (r) { return r.json(); })
      .then(function (j) {
        if (!j || !j.ok) return;
        // THE SHELF CHANGED SINCE THIS PAGE WAS WRITTEN (a0.8.5): a book sync took away or brought while the tab
        // was open.  The page is drawn again (the server writes it first); once for one stamp, so that a page the
        // server could not write is never reloaded in a loop
        var mine = document.querySelector('meta[name="parseh-shelf"]');
        mine = mine && mine.getAttribute('content');
        if (j.shelf && mine && j.shelf !== mine && !(window.ParsehLeaving && ParsehLeaving())) {      // (being left: lib/pagezoom.js)
          var key = 'parseh-shelf-redrawn', done = null;
          try { done = sessionStorage.getItem(key); sessionStorage.setItem(key, j.shelf); } catch (x) {}
          if (done !== j.shelf) { location.reload(); return; }
        }
        Array.prototype.forEach.call(document.querySelectorAll('[data-glossed][data-book]'), function (tag) {
          var c = j.books[tag.getAttribute('data-book')];
          tag.hidden = !c || !c[1];
          if (tag.hidden) return;
          tag.setAttribute('data-glossed', c[0] + '/' + c[1]);
          tag.textContent = c[0] < c[1] ? c[0] + ' of ' + c[1] + ' chunks glossed' : c[1] + ' chunks glossed';
        });
      }).then(reveal, reveal);
  }
  ask();
  window.addEventListener('pageshow', function (e) { if (e.persisted) ask(); });
  document.addEventListener('visibilitychange', function () { if (!document.hidden) ask(); });
})();
</script>"""


def lang_head(L, n):
    """The heading over one language's cards: the English name, the native
    name in the language's own face, the count."""
    return ('<h2 class="lang-head" data-lang="%s"><span class="name">%s</span>'
            '<bdi class="native"%s>%s</bdi><span class="n">%d</span></h2>'
            % (esc(L.code), esc(L.name), L.html_attrs(), esc(L.native), n))


def groups(bs):
    """The cards grouped by language, in registry order; languages without
    a book get no heading."""
    out, counts = [], {}
    for L in languages.LANGS.values():
        mine = [b for b in bs if b.language == L.code]
        if not mine:
            continue
        counts[L.code] = len(mine)
        out.append(lang_head(L, len(mine)))
        out.extend(card(b) for b in mine)
    return "\n".join(out), counts


# WHICH SHELF THE PAGE IS OF (a0.8.5).  The server's own (books.BOOKS_DIR, read when the page is written, so a
# harness that points the server at a tree of its own gets that tree's page written there), or PARSEH_BOOKS_DIR
# in the environment: a test harness sets it, so that this file run as a tool by anything the server starts writes
# the shelf it serves and never the checkout's books/index.html.
_BOOKS_DIR_AT_IMPORT = BOOKS_DIR
_ALL_BOOKS = all_books                              # a harness may put its own in (tests/mobile_harness.py)


def shelf_dir():
    """The books/ folder whose page this writes."""
    if os.environ.get("PARSEH_BOOKS_DIR"):
        return os.environ["PARSEH_BOOKS_DIR"]
    if BOOKS_DIR != _BOOKS_DIR_AT_IMPORT:           # a harness that set this module's own
        return BOOKS_DIR
    return booklib.BOOKS_DIR


# THE SHELF'S STAMP (a0.8.5): what the page lists, in a few bytes, so that the server can tell a page that no longer
# says what is on the shelf -- a book that sync took away, or brought, or a folder put there by hand -- without
# writing the page at every request.  Each book's folder, its book.json's time and size, and whether its reader is
# there and when it was written (a card says "not built yet" without one, and its counts come from it).  The page
# carries the stamp it was written with (<meta name="parseh-shelf">); the server compares the two when /books/ is
# asked, and an open page compares them when it asks /books/__glossing.
SHELF_META = re.compile(r'<meta name="parseh-shelf" content="([0-9a-f]*)"')


def shelf_stamp(root=None):
    root = root or shelf_dir()
    h = hashlib.sha1()
    for d in book_dirs(root):
        rel = os.path.relpath(d, root).replace(os.sep, "/")
        for name in ("book.json", os.path.join("reader", "index.html")):
            try:
                st = os.stat(os.path.join(d, name))
                h.update(("%s\0%s\0%d\0%d\n" % (rel, name, st.st_mtime_ns, st.st_size)).encode("utf-8"))
            except OSError:
                h.update(("%s\0%s\0-\n" % (rel, name)).encode("utf-8"))
    return h.hexdigest()[:20]


def dir_stamp(root, marker):
    """THE STAMP OF ANOTHER SHELF (a0.8.5): the videos' (marker video.json), the decks' (deck.json) or the documents' (meta.json), two folders
    deep as theirs are -> a short hash of each <language>/<thing> holding the marker, with its time and size.  An
    open page of that shelf asks it (serve.py /__shelf-stamp) when shown again, and draws itself again when it
    moved.  Folders whose name starts with a dot (.trash) are not things."""
    h = hashlib.sha1()
    try:
        langs = sorted(n for n in os.listdir(root) if not n.startswith("."))
    except OSError:
        langs = []
    for L in langs:
        try:
            names = sorted(n for n in os.listdir(os.path.join(root, L)) if not n.startswith("."))
        except OSError:
            continue
        for n in names:
            try:
                st = os.stat(os.path.join(root, L, n, marker))
            except OSError:
                continue
            h.update(("%s/%s\0%d\0%d\n" % (L, n, st.st_mtime_ns, st.st_size)).encode("utf-8"))
    return h.hexdigest()[:20]


def files_stamp(root, deep=True):
    """The same of a folder of files (a0.8.8): the Texts, a pair of Words, or (deep=False) one book's or video's own
    files, its folders aside -> a short hash of each file's name, time and size; of an empty one too."""
    h = hashlib.sha1()
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(n for n in dirs if deep and not n.startswith("."))
        for n in sorted(files):
            try:
                st = os.stat(os.path.join(d, n))
            except OSError:
                continue
            if not n.startswith("."):
                h.update(("%s\0%d\0%d\n" % (os.path.relpath(os.path.join(d, n), root), st.st_mtime_ns, st.st_size)).encode("utf-8", "replace"))
    return h.hexdigest()[:20]


def page_stamp(path=None):
    """The stamp the page on disk was written with -> str, or None (no page, or one written before a0.8.5)."""
    path = path or os.path.join(shelf_dir(), "index.html")
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096).decode("utf-8", "replace")
    except OSError:
        return None
    m = SHELF_META.search(head)
    return m.group(1) if m else None


def main():
    shelf = shelf_dir()
    was = booklib.BOOKS_DIR
    booklib.BOOKS_DIR = shelf                       # what each book's address is relative to
    try:
        _write(shelf)
    finally:
        booklib.BOOKS_DIR = was


def _write(shelf):
    # the stamp first: a book that comes while the list is read makes the next look write it again, never less
    stamp = shelf_stamp(shelf)
    bs = all_books(shelf) if all_books is _ALL_BOOKS else all_books()
    for b in bs:
        b.check_placement()
    # the readers and this page link lib/langs.css by a relative path, so the
    # generated tokens have to exist ON DISK beside parseh.css (the server
    # also answers /lib/langs.css itself, for the pages it assembles)
    languages.write_css()
    # beside the server's lib/ as the page is served (/books/ -> ../lib/): a shelf in a tree of its own (a test
    # harness's) whose lib/ is not beside it still links ../lib, which is what the server answers
    lib_rel = os.path.relpath(LIB, shelf).replace(os.sep, "/")
    if lib_rel.startswith("../../"):
        lib_rel = "../lib"
    cards, counts = groups(bs)
    # The chip row filters the cards and the headings; the "Add a book" card
    # carries no data-lang and must stay whatever is picked, so the selector
    # names only the cards that have one.
    chips = languages.chips_html(counts, selector="a.book[data-lang], .lang-head")
    page = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="parseh-shelf" content="%(stamp)s">
<title>Books &mdash; %(app)s</title>
<script>if (location.protocol !== 'file:' && navigator.onLine) document.documentElement.classList.add('awaiting-glosses')</script>
<link rel="stylesheet" href="%(lib)s/parseh.css">
<link rel="stylesheet" href="%(lib)s/langs.css">
<script src="%(lib)s/parseh.js"></script>
%(find_assets)s</head><body class="index">
<div class="parseh-bar">
  <a class="home" href="../" title="the hub"><span class="glyph">&#x67E;</span>%(app)s</a>
  <span class="where">books</span>
  <span class="sp"></span>
  <button type="button" data-parseh-theme title="theme">&#9680;</button>
  <button type="button" class="stop" data-parseh-stop title="stop the server">&#9211; stop</button>
</div>
<main>
  <h1 class="idx">Books</h1>
%(chips)s
%(find)s
%(cards)s
<a class="book sync add" href="add/">
  <div class="chname">&#65291; Add a book</div>
  <div class="blurb">A new reading edition, in any of the languages. Paste a chapter and get
  the whole book with every gloss blank, to write yourself in the reader &mdash; or have an
  agent make it: Parseh makes the book&rsquo;s folder and the agent you use fills it in, while you
  watch it grow here and steer it.</div>
</a>
%(take)s
  <footer class="idx">
    Each book is a directory under <code>books/&lt;language&gt;/</code> with a
    <code>book.json</code>. A card&rsquo;s <b>build</b> button makes that book&rsquo;s
    reader and PDF. A book folder put there by other means joins this list when it is
    written again: <button type="button" class="plain" data-relist>write the list again</button>
    <span data-relist-said></span>
  </footer>
</main>
%(making)s
%(relist)s
</body></html>
""" % {"app": APP_NAME, "lib": lib_rel, "cards": cards, "chips": chips,
       # FINDING A BOOK (a0.7.3, P1): the find bar every shelf carries, its script and style by the same relative
       # path as the rest, so the page finds its books opened off the disk too
       "find": shelffind.bar("books") if bs else "", "find_assets": shelffind.assets(lib_rel),
       "take": (bundle_panel("book", "/books/__upload")
                + shelf_panel("book", "/books/__backup", "/books/__restore")),
       "making": MAKING_JS + GLOSSING_JS, "relist": RELIST_JS, "stamp": stamp}
    out = os.path.join(shelf, "index.html")
    # whole or not at all: the server may be sending the page while it is written again (a dot file, which no
    # walker takes for a book)
    fd, tmp = tempfile.mkstemp(prefix=".index-", suffix=".html", dir=shelf)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(page)
        os.chmod(tmp, 0o644)
        os.replace(tmp, out)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    print("books/index.html  %d book%s: %s"
          % (len(bs), "" if len(bs) == 1 else "s",
             ", ".join("%s [%s]" % (b.rel_from_books(), b.language) for b in bs)))


if __name__ == "__main__":
    # the server that runs this says where it stages (serve.books_page_write), as it says the shelf: a harness's tree
    if scratch.ROOT is None and os.environ.get("PARSEH_SCRATCH_ROOT"):
        scratch.ROOT = os.environ["PARSEH_SCRATCH_ROOT"]
    if scratch.ROOT is None:
        scratch.ROOT = ROOT
    main()
