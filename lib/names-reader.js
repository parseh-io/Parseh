// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — THE DOOR TO A BOOK'S OR A VIDEO'S LIST OF NAMES (a0.8.7; the page is lib/namespage.py).

   Loaded by lib/parseh.js into every book's reader and every video's page, however old, so no book is built
   again.  On a computer «names» beside «gloss a stretch» in the header; on a phone and in the app a row of the
   gear's first theme (beside Vocabulary), through ParsehGear.addGroup's `takes`.

   A book's page links a name's first place as <reader>/#parseh-chunk-<n>; here that address is gone to: the
   chunk's chapter brought, the chunk shown and lit, as the Vocabulary list goes to a word.  A video's page links
   #t=<seconds>, which the player already reads. */
(function () {
  'use strict';
  if (window.ParsehNamesReader) return;
  window.ParsehNamesReader = {};
  var p = location.pathname, m, href, BOOK;
  if ((m = /^\/books\/((?:[^\/]+\/){1,2}[^\/]+)\/reader\/(?:index\.html)?$/.exec(p))) {
    href = '/names/book/' + m[1] + '/'; BOOK = true;
  } else if ((m = /^\/youtube\/v\/([^\/]+)\/(?:index\.html)?$/.exec(p))) {
    href = '/names/video/' + m[1] + '/'; BOOK = false;
  } else return;
  var what = BOOK ? 'book' : 'video';
  var help = 'The names Parseh keeps for this ' + what + ' while glossing it: see them, add one, correct one, take one off.';
  window.ParsehNamesReader.href = href;

  function app() { return !!document.documentElement.getAttribute('data-app'); }
  function open() { if (app()) location.href = href; else window.open(href, '_blank'); }

  function door() {
    if (document.getElementById('nmdoor')) return;
    var after = document.getElementById('rgn');
    if (!after || !after.parentNode) return;
    var a = document.createElement('a');
    a.id = 'nmdoor';
    a.href = href;
    a.target = '_blank';
    a.textContent = 'names';
    a.title = help;
    after.parentNode.insertBefore(a, after.nextSibling);
  }
  function gearRow() {
    var G = window.ParsehGear;
    if (!G || !G.addGroup) return false;
    G.addGroup({id: 'names-door', takes: BOOK ? 'levels' : 'watching',
      rows: [{id: 'names', kind: 'action', label: 'Names', help: help, onClick: open}]});
    return true;
  }

  /* going to a chunk of the book: #parseh-chunk-<n> */
  function goChunk() {
    var mm = /^#parseh-chunk-(\d+)$/.exec(location.hash || '');
    if (!BOOK || !mm) return;
    var n = +mm[1];
    var find = function () {
      var e = document.querySelector('.sub [data-c="' + n + '"]');
      return e ? e.closest('.sub') : null;
    };
    var chap = 0;
    try { if (typeof TIMES === 'object' && TIMES && TIMES[n]) chap = +TIMES[n][3] || 0; } catch (e) {}
    var need = null;
    try { need = typeof needChapters === 'function' ? needChapters : null; } catch (e) {}
    Promise.resolve(find() || (need ? need(chap) : null)).then(function () {
      var sub = find();
      if (!sub) return;
      var els = sub.querySelectorAll('.w[data-c="' + n + '"], .row[data-c="' + n + '"] .fa'), target = sub;
      for (var i = 0; i < els.length; i++) if (els[i].getClientRects().length > 0) { target = els[i]; break; }
      try { if (typeof reveal === 'function') reveal(target, 'center', 'auto'); else target.scrollIntoView({block: 'center'}); }
      catch (e) { target.scrollIntoView({block: 'center'}); }
      for (var k = 0; k < els.length; k++) els[k].classList.add('later-flash');
      setTimeout(function () { for (var k = 0; k < els.length; k++) els[k].classList.remove('later-flash'); }, 1600);
      document.documentElement.setAttribute('data-names-went', String(n));
    });
  }

  function start() {
    door();
    if (!gearRow()) document.addEventListener('parseh:gear', function once() {
      document.removeEventListener('parseh:gear', once);
      gearRow();
    });
    setTimeout(goChunk, 300);
    window.addEventListener('hashchange', goChunk);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
