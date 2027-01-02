// SPDX-License-Identifier: GPL-3.0-or-later
/* THE HUB AND THE SHELVES IN THE APP (a0.7.1, lane 3A; docs/app-ui.md "The hub and the shelves", agreed with the
   owner 2026-11-25).  Loaded by lib/appbridge.js in the app mode only, on the hub and on the five shelves; with the
   mode off nothing asks for it.

   * THE SHELF HEAD (review lane F2, D3; the kit's Devkit.shelfHead): the title alike on every shelf, the chips in
     one scrolling row, and ADD (decision 4) with the same words everywhere: on a phone a floating "+ Add" low at the
     right (56 px, above the gesture bar; the shelf keeps room at its foot so the last card is never under it); on a
     tablet "+ Add a book / a video / a document / a deck" beside the shelf's title; on an empty shelf the same door
     inside its words.  The studio library's search is behind a 🔍 in the head (lane F2, D4).  Each leads to lane 3B's add page: /m/books/add/, /m/videos/add/
     (on a channel's page, with the channel), /m/docs/add/, /m/decks/add/.  Hidden while the keyboard is up.
   * THE GROUPS AS BLOCKS (decision 3): on a tablet a language with fewer things than there are columns takes only
     their width, and the next language starts beside it, each heading over its own cards.  The chips still hide
     whole groups.
   * A BOOK WITHOUT ITS READER (review lane F1, C5): its card opens a sheet, Have <partner> build it · Remove from
     this device (unbuilt() below).
   The "on <partner>" cards and Fetch are 4A's; the one select bar of the shelves is lib/appholds.js's (review lane
   F1); the columns' widths are lib/appshelf.css's. */
(function () {
  'use strict';
  if (window.__appShelf) return;
  window.__appShelf = true;
  document.addEventListener('parseh:book-made', unbuilt);     // (lib/shelfcounts.js: one that could not be made)
  function start() {
    var K = window.Devkit;
    if (!K) return;
    var path = location.pathname;
    var SHELF = [
      [/^\/m\/books\/$/, 'book', 'a book', '/m/books/add/'],
      [/^\/m\/videos\/$/, 'video', 'a video', '/m/videos/add/'],
      [/^\/m\/videos\/([^\/]+)\/$/, 'video', 'a video', '/m/videos/add/?channel='],
      [/^\/studio\/$/, 'doc', 'a document', '/m/docs/add/'],
      [/^\/exercises\/$/, 'deck', 'a deck', '/m/decks/add/']];
    var which = null, m = null;
    for (var i = 0; i < SHELF.length && !which; i++) if ((m = SHELF[i][0].exec(path))) which = SHELF[i];
    if (!which) return;
    // an add page (/m/videos/add/, ...) is no channel and no shelf: its own Next is where the "+ Add" would float
    // (a0.7.1 4A: the fault 3B's design found -- the floating door covered Next)
    if (m[1] && /^add$/i.test(decodeURIComponent(m[1]))) return;
    if (/\/add\/$/.test(path)) return;
    var href = which[3] + (m[1] ? encodeURIComponent(decodeURIComponent(m[1])) : '');
    document.documentElement.classList.add('app-shelf');

    /* review lane F2 (D3): ONE SHELF HEAD FROM THE KIT on every shelf (Devkit.shelfHead): the title drawn alike
       on each, the chips in one scrolling row, Add with the same words ("+ Add" floating on a phone, "+ Add a book"
       beside the title on a tablet).  The decks' title says "Exercises" as the hub's door and the bar do; the
       studio's library has its title from lib/appbar.js (h1.ab-libtitle), which the bar watches as on any shelf */
    var title = document.querySelector('.m-main .m-h1') ||
                document.querySelector('main .dk-intro .dk-title, main h1.ab-libtitle');
    if (title && which[1] === 'deck') title.textContent = 'Exercises';
    /* review mend (T4): the library's title is ONE h1, whichever of the two scripts comes first.  Before lib/appbar.js
       has put in its h1.ab-libtitle, it is made here with that class (appbar.js then finds it and adds none) */
    if (!title && which[1] === 'doc') {
      title = document.createElement('h1');
      title.className = 'ab-libtitle';
      title.textContent = 'Documents';
    }
    var chips = document.querySelector('main .parseh-langs');
    var H = K.shelfHead && K.shelfHead({title: title || 'Documents', chips: chips,
                                        add: {href: href, what: which[2]}});
    if (H) {
      [H.side, H.fab].forEach(function (a) { a.setAttribute('data-app-add', which[1]); });
      H.side.classList.add('app-add-side');
      H.fab.classList.add('app-add-fab');
      if (which[1] === 'doc') librarySearch(H);
    }
    // an empty shelf: the same door inside its words, one tap from nothing
    var empty = document.querySelector('.m-empty, #decks-empty:not([hidden]), .empty:not([hidden])');
    if (empty && !empty.querySelector('[data-app-add]')) {
      var p = document.createElement('p');
      var a = document.createElement('a');
      a.className = 'dk-btn dk-primary app-add-empty';
      a.href = href;
      a.textContent = '+ Add ' + which[2];
      a.setAttribute('data-app-add', which[1]);
      p.appendChild(a);
      empty.appendChild(p);
    }

    unbuilt();

    /* THE GROUPS AS BLOCKS, on the books' and the videos' shelves */
    var shelf = document.querySelector('.m-shelf');
    if (!shelf || !shelf.querySelector('.m-lhead')) return;
    var groups = [], cur = null;
    Array.prototype.slice.call(shelf.children).forEach(function (n) {
      if (n.classList.contains('m-lhead')) {
        cur = document.createElement('div');
        cur.className = 'app-group';
        cur.setAttribute('data-lang', n.getAttribute('data-lang') || '');
        groups.push(cur);
      }
      if (cur) cur.appendChild(n);
    });
    shelf.classList.add('app-blocks');
    groups.forEach(function (g) { shelf.appendChild(g); });
    function cols() {
      var f = K.form(), n = f === 'wide' ? 3 : (f === 'narrow' ? 1 : 2);
      if (shelf.style.getPropertyValue('--app-cols') !== String(n)) shelf.style.setProperty('--app-cols', n);
      groups.forEach(function (g) {
        var cards = 0;
        Array.prototype.forEach.call(g.children, function (c) {
          // a channel's heading (the videos' shelf, review lane F1) is a heading too, not a card
          if (!c.classList.contains('m-lhead') && !c.classList.contains('m-chead') && !c.hidden &&
              getComputedStyle(c).display !== 'none') cards++;
        });
        var want = String(Math.max(1, Math.min(n, cards)));
        if (g.style.getPropertyValue('--n') !== want) g.style.setProperty('--n', want);
        if (g.hidden !== (cards === 0)) g.hidden = cards === 0;
      });
    }
    cols();
    document.addEventListener('devkit:form', cols);
    // the chips hide cards and headings: a group left with nothing goes too, and the blocks close up
    if (window.MutationObserver) new MutationObserver(function () { requestAnimationFrame(cols); })
      .observe(shelf, {subtree: true, attributes: true, attributeFilter: ['hidden', 'style', 'class']});
  }
  /* review lane F2 (D4): THE LIBRARY'S SEARCH BEHIND 🔍.  Its three rows (the field, a 13-px "search in text too",
     the order) were the first thing on the page; now a 🔍 in the head opens them in the head's panel: the field, then
     "Search in the text too" as a 48-px switch, then the order.  The page's own controls are MOVED there (static/
     app.js keeps their ids and its handlers); a search that is on keeps the panel open, and a mark on 🔍 when shut. */
  function librarySearch(H) {
    var K = window.Devkit;
    var q = document.getElementById('search'), it = document.getElementById('intext'),
        sort = document.getElementById('sort'), clear = document.getElementById('btn-clear-filters');
    var row = document.querySelector('main .searchrow');
    if (!q || !row) return;
    var panel = H.panel;
    panel.classList.add('app-libsearch');
    panel.setAttribute('role', 'search');
    q.classList.add('dk-field');
    q.setAttribute('aria-label', 'Search the documents by title, subtitle or tag');
    panel.appendChild(q);
    if (it) {
      var lab = document.createElement('label');
      lab.className = 'dk-switch app-libswitch';
      lab.setAttribute('data-dkit', '');
      var w = document.createElement('span');
      w.textContent = 'Search in the text too';
      it.setAttribute('role', 'switch');
      lab.appendChild(w); lab.appendChild(it);
      panel.appendChild(lab);
      var old = row.querySelector('label.check');
      if (old) old.remove();
    }
    if (sort) {
      var sl = document.createElement('label');
      sl.className = 'app-libsort';
      var sw = document.createElement('span');
      sw.textContent = 'Order';
      sl.appendChild(sw); sl.appendChild(sort);
      panel.appendChild(sl);
    }
    if (clear) panel.appendChild(clear);
    row.hidden = true;
    row.classList.add('app-moved');
    var tool = H.tool({id: 'app-libfind', label: '🔍', name: 'Search the documents', controls: panel, run: function (b) {
      var open = panel.hidden;
      set(open);
      if (open) try { q.focus({preventScroll: true}); } catch (e) {}
    }});
    function on() { return !!(q.value.trim() || (it && it.checked) || (sort && sort.value && sort.value !== 'updated')); }
    function mark() { tool.classList.toggle('app-on', on() && panel.hidden); }
    function set(open) {
      panel.hidden = !open;
      tool.setAttribute('aria-expanded', String(open));
      mark();
    }
    set(on());
    [q, it, sort].forEach(function (n) { if (n) { n.addEventListener('input', mark); n.addEventListener('change', mark); } });
    // the page may put a remembered search back after this ran
    setTimeout(function () { if (on() && panel.hidden) set(true); }, 400);
  }
  /* review lane F1 (C5): A BOOK WHOSE READER THIS DEVICE COULD NOT MAKE (every other gets one here: lib/readerpass.py).  Its card (lib/mobile.py: data-book, data-unbuilt,
     a button in the app mode) opens a sheet: "Have <partner> build it" -- the book-build job for the reader alone
     ({what: 'html'}), sent through the book's own __build door with Devkit.sendJob, its waiting state then drawn on
     the card (Devkit.job) until the reader is here and the shelf reloads -- and "Remove from this device" (4A's
     dialog, AppHolds.removeFlow).  With no paired computer able to build it, the sheet says what this device cannot
     do and why the computers cannot either; it never offers a door that would only refuse. */
  function jget(u) { return fetch(u, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }); }
  function jpost(u, b) {
    return fetch(u, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                     body: JSON.stringify(b || {})}).then(function (r) { return r.json().then(function (j) { j.status = r.status; return j; }); });
  }
  function unbuilt() {
    var K = window.Devkit;
    if (!/^\/m\/books\/$/.test(location.pathname)) return;
    var cards = Array.prototype.slice.call(document.querySelectorAll('.m-book[data-unbuilt][data-book]')).filter(function (c) { return !c._sheet; });
    if (!cards.length) return;
    var reader = function (c) { return '/books/' + c.getAttribute('data-book').split('/').map(encodeURIComponent).join('/') + '/reader/'; };
    var title = function (c) { var t = c.querySelector('.m-btitle') || c.querySelector('.m-blat'); return t ? t.textContent.trim() : ''; };
    function follow(c, id) {
      var box = c.querySelector('.app-buildjob');
      if (!box) { box = document.createElement('div'); box.className = 'app-buildjob'; c.appendChild(box); }
      box.innerHTML = '';
      c.classList.add('app-building');
      K.job(box, {id: id, what: 'The reader', onDone: function () { setTimeout(function () { location.reload(); }, 900); },
                  onCancelled: function () { box.remove(); c.classList.remove('app-building'); }});
    }
    // a job sent before (this page reloaded, the app opened again): its state is on the card at once
    jget('/__jobs/list').then(function (L) {
      (L.jobs || []).forEach(function (j) {
        if (j.kind !== 'book-build' || !j.meta || !j.meta.link || !(j.state === 'waiting' || j.state === 'taken')) return;
        cards.forEach(function (c) { if (j.meta.link.split('?')[0] === reader(c)) follow(c, j.id); });
      });
    }, function () {});
    function sheetFor(c) {
      if (c.closest('.dk-selecting') || c.classList.contains('app-building')) return;
      var name = title(c), rel = c.getAttribute('data-book');
      var box = document.createElement('div');
      box.className = 'app-unbuilt';
      var say = document.createElement('p');
      say.className = 'app-unbuilt-say';
      box.appendChild(say);
      var ways = document.createElement('div');
      ways.className = 'dk-tiles';
      box.appendChild(ways);
      var sh = K.sheet({title: name, content: box, actions: [{label: 'Not now', run: function (s) { s.close('no'); }}]});
      sh.el.classList.add('app-unbuilt-sheet');
      function way(label, sub, id, run) {
        var b = document.createElement('button');
        b.type = 'button'; b.className = 'dk-tile app-way'; b.id = id;
        var t = document.createElement('b'); t.textContent = label;
        var u = document.createElement('span'); u.className = 'dk-tile-sub'; u.textContent = sub;
        b.appendChild(t); b.appendChild(u);
        b.addEventListener('click', run);
        ways.appendChild(b);
        return b;
      }
      var p = (K.words && K.words.partner) || '';
      say.textContent = 'This device could not make its reader.';
      jget('/__jobs/who?kind=book-build&what=html').then(function (w) {
        var ps = w.partners || [], can = ps.filter(function (x) { return x.can !== false; });
        if (can.length) {
          var who = can.length > 1 ? 'a computer' : can[0].name;
          say.textContent = 'This device could not make its reader; ' +
            (can.length > 1 ? 'your computers can.' : who + ' can, and sends it back here.');
          way('Have ' + who + ' build it', 'Its reader comes back here and is kept with the book.', 'app-build', function () {
            sh.close('build');
            K.sendJob({kind: 'book-build', args: {what: 'html'}, thing: name, link: reader(c),
                       send: function (to, extra) {
                         return jpost('/books/' + rel.split('/').map(encodeURIComponent).join('/') + '/__build',
                                      {what: 'html', send_to: to, job_meta: extra.meta});
                       }}).then(function (j) { if (j && j.id) follow(c, j.id); });
          });
        } else if (ps.length) {
          say.textContent = 'This device could not make its reader, and ' +
            ps[0].name + ' cannot build it either: ' + (ps[0].why || 'it cannot do this job') + '.';
        } else {
          say.textContent = 'This device could not make its reader, and no computer ' +
            'is paired with it: a computer pairs from its Settings → Devices.';
        }
        if (ps.length && window.AppHolds && AppHolds.removeFlow) {
          way('Where it is…', 'On this device, and on ' + (p || ps[0].name) + ': leave it there, and Take brings it back.', 'app-unbuilt-remove', function () {
            sh.close('remove');
            var t = {}; t['book:' + rel] = name;
            AppHolds.removeFlow(['book:' + rel], function () { location.reload(); }, t);
          });
        }
      }, function () { say.textContent = 'This device could not make its reader. Parseh cannot be reached to ask who can build it.'; });
    }
    cards.forEach(function (c) {
      c._sheet = true;
      c.addEventListener('click', function () { sheetFor(c); });
      c.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); sheetFor(c); } });
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
