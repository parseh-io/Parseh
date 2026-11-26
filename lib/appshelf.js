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
   The "on <partner>" cards and Fetch are 4A's; the columns' widths are lib/appshelf.css's. */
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
          if (!c.classList.contains('m-lhead') && !c.hidden && getComputedStyle(c).display !== 'none') cards++;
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
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
