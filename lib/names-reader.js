// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — THE DOOR TO A BOOK'S OR A VIDEO'S LIST OF NAMES (a0.8.7; the page is lib/namespage.py).

   Loaded by lib/parseh.js into every book's reader and every video's page, however old, so no book is built
   again.  On a computer «names» beside «gloss a stretch» in the header.  The row «Names» of the gear's first theme
   (a phone, the app) is registered by lib/parseh.js before any gear mounts: added from here it would remount it.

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


  function door() {
    if (document.getElementById('nmdoor')) return;
    var after = document.getElementById('rgn');
    if (!after || !after.parentNode) return;
    var a = document.createElement('a');
    a.id = 'nmdoor';
    // drawn as the header's buttons it stands among (the player's header has no rule for a link, and an old
    // reader keeps its own style sheet; 7px at its sides, not 9: at 1280 the reader's second row
    // holds that much and no more, and two pixels over sent "hide bars" to a third
    var st = document.createElement('style');
    st.textContent = 'header a#nmdoor{font:inherit;font-size:13px;line-height:1.4;padding:5px 7px;border:1px solid var(--rule);' +
      'background:var(--bg);color:var(--ink);border-radius:6px;text-decoration:none;white-space:nowrap}' +
      'header a#nmdoor:hover{border-color:var(--accent);color:var(--accent)}';
    document.head.appendChild(st);
    a.href = href;
    a.target = '_blank';
    a.rel = 'opener';                // its "Back" comes back to this very page (lib/names.js goBack)
    a.textContent = 'names';
    a.title = help;
    after.parentNode.insertBefore(a, after.nextSibling);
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
    setTimeout(goChunk, 300);
    window.addEventListener('hashchange', goChunk);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
