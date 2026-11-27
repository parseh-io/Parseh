// SPDX-License-Identifier: GPL-3.0-or-later
/* THE HUB AND THE SHELVES IN THE APP (a0.7.1, lane 3A; docs/app-ui.md "The hub and the shelves", agreed with the
   owner 2026-11-25).  Loaded by lib/appbridge.js in the app mode only, on the hub and on the five shelves; with the
   mode off nothing asks for it.

   * ADD (decision 4): on a phone a floating "+ Add" low at the right (56 px, above the gesture bar; the shelf keeps
     room at its foot so the last card is never under it); on a tablet "+ Add a book" beside the shelf's title; on an
     empty shelf the same door inside its words.  Each leads to lane 3B's add page: /m/books/add/, /m/videos/add/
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
    var word = which[1] === 'doc' ? '+ New document' : which[1] === 'deck' ? '+ New deck' : '+ Add ' + which[2];
    var label = which[1] === 'doc' ? 'New document' : which[1] === 'deck' ? 'New deck' : 'Add ' + which[2];
    document.documentElement.classList.add('app-shelf');

    function door(cls, text, aria) {
      var a = document.createElement('a');
      a.className = 'dk-btn dk-primary ' + cls;
      a.href = href;
      a.textContent = text;
      a.setAttribute('data-app-add', which[1]);
      // the add pages are in appbridge.js's PAGES: the frame lets this door through like any page of the app
      if (aria) a.setAttribute('aria-label', aria);
      return a;
    }
    // the title: the mobile shelves' h1, the decks' title; the studio's library has none in its mobile layout, so
    // a row of its own is made at the top of its list
    var title = document.querySelector('.m-main .m-h1') ||
                document.querySelector('[data-layout="mobile"] h1, .dk-intro .dk-title');
    var head;
    if (title) {
      head = document.createElement('div');
      head.className = 'app-add-head';
      title.parentNode.insertBefore(head, title);
      head.appendChild(title);
    } else {
      var main = document.querySelector('main') || document.body;
      head = document.createElement('div');
      head.className = 'app-add-head app-add-only';
      main.insertBefore(head, main.firstChild);
    }
    head.appendChild(door('app-add-side', word));
    var fab = door('app-add-fab', '+ ' + (which[1] === 'doc' || which[1] === 'deck' ? 'New' : 'Add'), label);
    document.body.appendChild(fab);
    // an empty shelf: the same door inside its words, one tap from nothing
    var empty = document.querySelector('.m-empty, #decks-empty:not([hidden]), .empty:not([hidden])');
    if (empty && !empty.querySelector('[data-app-add]')) {
      var p = document.createElement('p');
      p.appendChild(door('app-add-empty', word));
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
  /* review lane F1 (C5): A BOOK THAT ARRIVED WITHOUT ITS READER.  Its card (lib/mobile.py: data-book, data-unbuilt,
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
    var cards = Array.prototype.slice.call(document.querySelectorAll('.m-book[data-unbuilt][data-book]'));
    if (!cards.length) return;
    var reader = function (c) { return '/books/' + c.getAttribute('data-book').split('/').map(encodeURIComponent).join('/') + '/reader/'; };
    var title = function (c) { var t = c.querySelector('.m-blat') || c.querySelector('.m-btitle'); return t ? t.textContent.trim() : ''; };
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
      say.textContent = 'Its reader has not been built yet: this device keeps the book, but does not build a reader.';
      jget('/__jobs/who?kind=book-build&what=html').then(function (w) {
        var ps = w.partners || [], can = ps.filter(function (x) { return x.can !== false; });
        if (can.length) {
          var who = can.length > 1 ? 'a computer' : can[0].name;
          say.textContent = 'Its reader has not been built yet. This device does not build a reader; ' +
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
          say.textContent = 'Its reader has not been built yet. This device does not build a reader, and ' +
            ps[0].name + ' cannot build it either: ' + (ps[0].why || 'it cannot do this job') + '.';
        } else {
          say.textContent = 'Its reader has not been built yet. This device does not build a reader, and no computer ' +
            'is paired with it: a computer pairs from its Settings → Devices.';
        }
        if (ps.length && window.AppHolds && AppHolds.removeFlow) {
          way('Remove from this device', 'It stays on ' + (p || ps[0].name) + '; Fetch brings it back.', 'app-unbuilt-remove', function () {
            sh.close('remove');
            var t = {}; t['book:' + rel] = name;
            AppHolds.removeFlow(['book:' + rel], function () { location.reload(); }, t);
          });
        }
      }, function () { say.textContent = 'Its reader has not been built yet. Parseh cannot be reached to ask who can build it.'; });
    }
    cards.forEach(function (c) {
      c.addEventListener('click', function () { sheetFor(c); });
      c.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); sheetFor(c); } });
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
