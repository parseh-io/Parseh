// SPDX-License-Identifier: GPL-3.0-or-later
/* FINDING THINGS ON A SHELF (a0.7.3, P1; docs/app-ui.md "Finding things on a shelf").  ONE script for every shelf --
   the computer's /books/ and /youtube/ and its channel pages, the device's /m/books/, /m/videos/ (channel cards, or
   in the app the videos under their channels' headings) and /m/videos/<channel>/ -- with lib/shelffind.css, and the
   markup lib/shelffind.py writes:

     <div class="shelf-find" data-shelf-find="videos|books" [data-channels='[…]'] [data-fold="shut|open"]
          [data-current="<slug>"]>         where the bar is drawn
     data-find-item data-find="<words>" [data-find-added] [data-find-title] [data-find-opened]   a thing to find
     data-find-head="<lang>:<slug>" data-find-chan data-find-title [data-find-last]           a channel's heading

   What it does:
   * A SEARCH that filters as it is typed, by everything data-find says (titles native and translated, channel,
     language, blurb, author): every word typed must be found.  Both sides are folded by fold() below -- case, the
     accents and vowel marks, the joins nobody types, the Persian and Arabic spellings of one letter and its joining
     forms, the digits of every script -- the same function as lib/languages.py's find_fold (tests/test_shelffind.py
     holds them to each other).  It all happens here, on what the page carries: no network is asked.
   * AN ORDER: recently added (the default), recently opened, title; remembered per kind of shelf on this device.
     "Opened" is this device's own record (localStorage parseh_opened, written by lib/parseh.js when a reader or a
     video is opened, and here when a card is followed), or the computer's reading place where a card carries it.
     A channel's group moves as one, its newest (or last opened) thing standing for it; languages keep their order.
   * CHANNELS TO JUMP TO, for videos: a select listing each channel with its count; picked, the page scrolls to the
     channel's heading and opens it -- or, where the page has no such heading (a channel's own page), goes to the
     channel's page.
   * CHANNEL GROUPS THAT FOLD: each heading gets a button that shows or hides its things, remembered per page on
     this device; a search looks through shut groups too.
   * The language chips (lib/parseh.js) still filter: a thing is shown when the chip AND the search both let it.
     The search hides with a class of its own (.find-out; .find-folded for a shut group), never `hidden`, which is
     the chips'.  A search that finds nothing says so, offers to clear it -- and, when the chip hides what it found,
     to show every language.
   Keyboard: the field, the order, the channels and the fold buttons are all in the tab order; "/" puts the cursor in
   the field, Escape there clears it. */
(function () {
  'use strict';
  if (window.ParsehFind) return;

  /* ---- the fold (keep it the same function as lib/languages.py find_fold) ---- */
  var MARKS = /[̀-֑ͯ-ׇؐ-ًؚ-ٰٟۖ-ۭ࣓-़ࣿ᪰-᫿᷀-᷿⃐-⃿︠-︯]/g;
  var MAP = {'ي': 'ی', 'ى': 'ی', 'ك': 'ک', 'ة': 'ه', 'ە': 'ه',
             'ٱ': 'ا', 'ـ': '', '‌': '', '‍': '', '‎': '', '‏': '', '­': '',
             'ı': 'i', 'ς': 'σ'};
  var MAPPED = /[يىكةەٱـ‌-‏­ıς٠-٩۰-۹०-९]/g;
  function fold(s) {
    s = String(s == null ? '' : s);
    if (s.normalize) s = s.normalize('NFKD').replace(MARKS, '').normalize('NFC');
    s = s.toLowerCase().replace(MAPPED, function (c) {
      var k = c.charCodeAt(0);
      if (k >= 0x0660 && k <= 0x0669) return String(k - 0x0660);
      if (k >= 0x06f0 && k <= 0x06f9) return String(k - 0x06f0);
      if (k >= 0x0966 && k <= 0x096f) return String(k - 0x0966);
      return MAP[c];
    });
    return s.split(/\s+/).filter(Boolean).join(' ');
  }

  /* ---- what this device keeps ---- */
  function lget(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function lset(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function sget(k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } }
  function sset(k, v) { try { if (v) sessionStorage.setItem(k, v); else sessionStorage.removeItem(k); } catch (e) {} }
  function jget(k) { try { var v = JSON.parse(lget(k) || '{}'); return v && typeof v === 'object' ? v : {}; } catch (e) { return {}; } }
  var OPENED = 'parseh_opened', FOLDS = 'parseh_find_fold';
  // a reader is linked as reader/ and as reader/index.html: one key for both
  function pathKey(href) {
    try { return new URL(href, location.href).pathname.replace(/index\.html$/, ''); } catch (e) { return ''; }
  }
  function noteOpened(href) {
    var k = pathKey(href);
    if (!k) return;
    var all = jget(OPENED);
    all[k] = Date.now();
    var keys = Object.keys(all);
    if (keys.length > 400) {
      keys.sort(function (a, b) { return all[a] - all[b]; });
      keys.slice(0, keys.length - 400).forEach(function (x) { delete all[x]; });
    }
    lset(OPENED, JSON.stringify(all));
  }

  var WORDS = {
    videos: {one: 'video', many: 'videos', ph: 'Find a video: title, channel, language…',
             label: 'Find a video by its title, its channel, its language or what it is about'},
    books: {one: 'book', many: 'books', ph: 'Find a book: title, author, language…',
            label: 'Find a book by its title, its author, its language or what it is about'}
  };
  var SORTS = [['added', 'Recently added'], ['opened', 'Recently opened'], ['title', 'Title']];
  var collator = window.Intl && Intl.Collator ? new Intl.Collator(undefined, {sensitivity: 'base', numeric: true}) : null;
  function byTitle(a, b) { return collator ? collator.compare(a, b) : (a < b ? -1 : a > b ? 1 : 0); }
  function isSection(n) { return n.classList && (n.classList.contains('lang-head') || n.classList.contains('m-lhead')); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function Finder(host) {
    var kind = host.getAttribute('data-shelf-find') || 'books';
    var W = WORDS[kind] || WORDS.books;
    var scope = host.closest('main') || document.body;
    var page = location.pathname;
    var chans = [];
    try { chans = JSON.parse(host.getAttribute('data-channels') || '[]') || []; } catch (e) { chans = []; }
    var current = host.getAttribute('data-current') || '';
    var foldFirst = host.getAttribute('data-fold');        // 'shut' | 'open' | null (nothing folds)
    var items = [], heads = [], sections = [], parents = [], seq = 0;

    /* the bar */
    host.textContent = '';
    var row = el('div', 'sf-row');
    var q = el('input', 'sf-q');
    q.type = 'search';
    q.placeholder = W.ph;
    q.setAttribute('aria-label', W.label);
    q.setAttribute('autocomplete', 'off');
    q.setAttribute('spellcheck', 'false');
    q.setAttribute('enterkeyhint', 'search');
    q.dir = 'auto';                                  // Persian typed runs right to left in the field
    row.appendChild(q);
    var sort = el('select', 'sf-sort');
    sort.setAttribute('aria-label', 'Order');
    SORTS.forEach(function (s) { var o = el('option', null, s[1]); o.value = s[0]; sort.appendChild(o); });
    row.appendChild(sort);
    var chan = null;
    if (chans.length > 1 || (chans.length && !current)) {
      chan = el('select', 'sf-chan');
      chan.setAttribute('aria-label', 'Go to a channel');
      var first = el('option', null, current ? 'Other channels…' : 'Channels (' + chans.length + ')…');
      first.value = '';
      chan.appendChild(first);
      chans.forEach(function (c) {
        var o = el('option', null, c.name + ' (' + c.n + ')');
        o.value = c.slug;
        o.dir = 'auto';
        if (c.slug === current) { o.disabled = true; o.textContent += ' · this page'; }
        chan.appendChild(o);
      });
      row.appendChild(chan);
    }
    host.appendChild(row);
    var say = el('div', 'sf-say');
    say.setAttribute('role', 'status');
    say.setAttribute('aria-live', 'polite');
    host.appendChild(say);

    var SORT_KEY = 'parseh_find_sort:' + kind, Q_KEY = 'parseh_find_q:' + page;
    var how = lget(SORT_KEY);
    if (!SORTS.some(function (s) { return s[0] === how; })) how = 'added';
    sort.value = how;
    q.value = sget(Q_KEY) || '';

    /* the shelf as it is now: its things, its channels' headings, its languages' headings, in order */
    function scan() {
      items = [].slice.call(scope.querySelectorAll('[data-find-item]'));
      heads = [].slice.call(scope.querySelectorAll('[data-find-head]'));
      parents = [];
      items.concat(heads).forEach(function (n) { if (parents.indexOf(n.parentNode) < 0) parents.push(n.parentNode); });
      sections = [];
      heads.forEach(function (h) { h._findItems = []; });
      parents.forEach(function (P) {
        var head = null, sec = null;
        [].slice.call(P.children).forEach(function (n) {
          if (isSection(n)) { head = null; sec = {el: n, items: []}; sections.push(sec); return; }
          if (n.hasAttribute('data-find-head')) { head = n; return; }
          if (!n.hasAttribute('data-find-item')) return;
          n._findHead = head;
          if (head) head._findItems.push(n);
          if (sec) sec.items.push(n);
        });
      });
      items.forEach(function (n) {
        if (n._findIdx === undefined) n._findIdx = seq++;
        if (n._findHay === undefined) n._findHay = fold(n.getAttribute('data-find') || n.textContent);
        if (n._findKey === undefined) n._findKey = n.getAttribute('href') ? pathKey(n.getAttribute('href')) : '';
      });
      heads.forEach(function (h) {
        if (h._findIdx === undefined) h._findIdx = seq++;
        if (foldFirst) foldButton(h);
      });
      host.hidden = !items.length;
    }

    /* folding */
    function isOpen(h) {
      var mine = jget(FOLDS)[page] || {}, k = h.getAttribute('data-find-head');
      if (k in mine) return !!mine[k];
      return foldFirst !== 'shut';
    }
    function setOpen(h, open) {
      var all = jget(FOLDS), mine = all[page] || (all[page] = {});
      mine[h.getAttribute('data-find-head')] = open ? 1 : 0;
      lset(FOLDS, JSON.stringify(all));
    }
    function foldButton(h) {
      if (h._findBtn) return h._findBtn;
      var b = el('button', 'sf-fold');
      b.type = 'button';
      // inside a card that is a link: the button folds, and the link is not followed
      b.addEventListener('click', function (e) {
        e.preventDefault();
        e.stopPropagation();
        setOpen(h, !isOpen(h));
        run();
      });
      if (h.tagName === 'A') h.appendChild(b); else h.insertBefore(b, h.firstChild);
      h._findBtn = b;
      h.classList.add('sf-head');
      return b;
    }
    function drawFold(h, searching) {
      var b = h._findBtn;
      if (!b) return;
      var n = (h._findItems || []).length, open = isOpen(h);
      var name = h.getAttribute('data-find-title') || '';
      b.hidden = searching || !n;
      b.setAttribute('aria-expanded', String(open));
      b.textContent = (open ? '▾ ' : '▸ ') + n + ' ' + (n === 1 ? W.one : W.many);
      b.setAttribute('aria-label', (open ? 'Hide' : 'Show') + ' the ' + n + ' ' + (n === 1 ? W.one : W.many) +
                     ' of ' + name);
      h.classList.toggle('sf-open', open);
    }

    /* the order */
    function opened(n) {
      var mine = n._findKey ? (+openedNow[n._findKey] || 0) : 0;
      var theirs = +(n.getAttribute('data-find-opened') || 0);
      return Math.max(mine, theirs);
    }
    var openedNow = {};
    function itemCmp(a, b) {
      var r = 0;
      if (how === 'title') r = byTitle(a.getAttribute('data-find-title') || a._findHay, b.getAttribute('data-find-title') || b._findHay);
      else {
        if (how === 'opened') r = opened(b) - opened(a);
        if (!r) { var x = a.getAttribute('data-find-added') || '', y = b.getAttribute('data-find-added') || ''; r = x < y ? 1 : x > y ? -1 : 0; }
      }
      return r || a._findIdx - b._findIdx;
    }
    function groupCmp(a, b) {
      var la = a.head.hasAttribute('data-find-last'), lb = b.head.hasAttribute('data-find-last');
      if (la !== lb) return la ? 1 : -1;
      var r = 0;
      if (how === 'title') r = byTitle(a.head.getAttribute('data-find-title') || '', b.head.getAttribute('data-find-title') || '');
      else {
        if (how === 'opened') r = b.opened - a.opened;
        if (!r) r = a.added < b.added ? 1 : a.added > b.added ? -1 : 0;
      }
      return r || a.head._findIdx - b.head._findIdx;
    }
    function order() {
      openedNow = jget(OPENED);
      parents.forEach(function (P) {
        var secs = [{nodes: []}];
        [].slice.call(P.children).forEach(function (n) {
          if (isSection(n)) secs.push({nodes: []});
          else if (n.hasAttribute('data-find-item') || n.hasAttribute('data-find-head')) secs[secs.length - 1].nodes.push(n);
        });
        secs.forEach(function (s) {
          if (s.nodes.length < 2) return;
          var groups = [{head: null, items: []}];
          s.nodes.forEach(function (n) {
            if (n.hasAttribute('data-find-head')) groups.push({head: n, items: []});
            else groups[groups.length - 1].items.push(n);
          });
          groups.forEach(function (g) {
            g.items.sort(itemCmp);
            g.added = ''; g.opened = 0;
            g.items.forEach(function (n) {
              var a = n.getAttribute('data-find-added') || '';
              if (a > g.added) g.added = a;
              g.opened = Math.max(g.opened, opened(n));
            });
          });
          var lead = groups.shift();
          groups.sort(groupCmp);
          var want = lead.items.slice();
          groups.forEach(function (g) { want.push(g.head); want.push.apply(want, g.items); });
          if (want.every(function (n, i) { return n === s.nodes[i]; })) return;
          var mark = document.createComment('');
          P.insertBefore(mark, s.nodes[0]);
          want.forEach(function (n) { P.insertBefore(n, mark); });
          P.removeChild(mark);
        });
      });
    }

    /* the search */
    function words() { return fold(q.value).split(' ').filter(Boolean); }
    function run() {
      var w = words(), searching = w.length > 0, hits = 0, elsewhere = 0;
      host.classList.toggle('sf-searching', searching);
      heads.forEach(function (h) { h._findAny = false; });
      items.forEach(function (n) {
        var m = !searching || w.every(function (x) { return n._findHay.indexOf(x) >= 0; });
        n.classList.toggle('find-out', !m);
        n.classList.toggle('find-folded', !searching && !!n._findHead && !isOpen(n._findHead));
        if (!m) return;
        if (n._findHead) n._findHead._findAny = true;
        if (n.hidden) elsewhere++; else hits++;
      });
      heads.forEach(function (h) {
        h.classList.toggle('find-out', searching && !h._findAny);
        drawFold(h, searching);
      });
      sections.forEach(function (s) {
        s.el.classList.toggle('find-out', searching && !s.items.some(function (n) { return !n.classList.contains('find-out'); }));
      });
      tell(searching, hits, elsewhere);
    }
    function button(text, fn) {
      var b = el('button', 'sf-btn', text);
      b.type = 'button';
      b.addEventListener('click', fn);
      return b;
    }
    function clear() {
      q.value = '';
      sset(Q_KEY, '');
      run();
      try { q.focus(); } catch (e) {}
    }
    function tell(searching, hits, elsewhere) {
      say.textContent = '';
      say.classList.toggle('sf-none', searching && !hits);
      if (!searching) return;
      var said = el('span', 'sf-said');
      var typed = el('bdi', 'sf-typed', q.value.trim());
      if (hits) {
        said.textContent = hits + ' ' + (hits === 1 ? W.one : W.many) + ' found';
        say.appendChild(said);
        say.appendChild(button('Clear the search', clear));
        return;
      }
      if (elsewhere) {
        said.appendChild(document.createTextNode('Nothing in the language picked matches “'));
        said.appendChild(typed);
        said.appendChild(document.createTextNode('”; ' + elsewhere + ' ' + (elsewhere === 1 ? W.one : W.many) +
                                                  ' in other languages ' + (elsewhere === 1 ? 'does' : 'do') + '.'));
        say.appendChild(said);
        say.appendChild(button('Show every language', function () {
          var all = document.querySelector('.parseh-langs .chip[data-pick="all"]');
          if (all) all.click();
          else if (window.Parseh && Parseh.lang) Parseh.lang.set('all');
          setTimeout(run, 0);
        }));
      } else {
        said.appendChild(document.createTextNode('Nothing on this shelf matches “'));
        said.appendChild(typed);
        said.appendChild(document.createTextNode('”.'));
        say.appendChild(said);
      }
      say.appendChild(button('Clear the search', clear));
    }

    /* the channels */
    function jump(slug) {
      var row = null;
      chans.forEach(function (c) { if (c.slug === slug) row = c; });
      var hs = heads.filter(function (h) { return h.getAttribute('data-find-chan') === slug; });
      if (!hs.length) { if (row && row.href) location.href = row.href; return; }
      if (q.value) { q.value = ''; sset(Q_KEY, ''); }
      if (hs.every(function (h) { return h.hidden; })) {
        var all = document.querySelector('.parseh-langs .chip[data-pick="all"]');
        if (all) all.click();
      }
      if (foldFirst) hs.forEach(function (h) { setOpen(h, true); });
      run();
      var h = hs.filter(function (x) { return !x.hidden; })[0] || hs[0];
      h.scrollIntoView({block: 'start'});
      var target = h.tagName === 'A' ? h : h.querySelector('a') || h._findBtn;
      if (target) try { target.focus({preventScroll: true}); } catch (e) {}
    }

    var typing = null;
    q.addEventListener('input', function () {
      sset(Q_KEY, q.value.trim() ? q.value : '');
      // a few letters at a time on a long shelf: drawn once the typing pauses for a frame
      if (typing) cancelAnimationFrame(typing);
      typing = requestAnimationFrame(function () { typing = null; run(); });
    });
    q.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && q.value) { e.preventDefault(); clear(); }
    });
    sort.addEventListener('change', function () {
      how = sort.value;
      lset(SORT_KEY, how);
      order();
      run();
    });
    if (chan) chan.addEventListener('change', function () {
      var v = chan.value;
      chan.value = '';
      if (v) jump(v);
    });

    this.refresh = function () { scan(); order(); run(); };
    this.run = run;
    this.focus = function () { try { q.focus(); q.select(); } catch (e) {} };
    this.refresh();
  }

  var finders = [];
  function start() {
    [].slice.call(document.querySelectorAll('[data-shelf-find]')).forEach(function (host) {
      if (host._finder) return;
      host._finder = new Finder(host);
      finders.push(host._finder);
    });
  }
  // a card followed: the device's own "recently opened"
  document.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || !t.closest || t.closest('button')) return;
    var a = t.closest('[data-find-item]');
    if (a && a.getAttribute('href')) noteOpened(a.getAttribute('href'));
  }, true);
  // the chips (lib/parseh.js) have just hidden or shown cards: the count and the "nothing" follow
  document.addEventListener('click', function (e) {
    if (e.target && e.target.closest && e.target.closest('.parseh-langs .chip'))
      setTimeout(function () { finders.forEach(function (f) { f.run(); }); }, 0);
  });
  // the shelf drawn again (lib/keep.js swaps in the computer's fresher block): its cards found and ordered anew
  document.addEventListener('parseh:shell-filled', function () {
    start();
    finders.forEach(function (f) { f.refresh(); });
  });
  // "/" anywhere but in a field: the search
  document.addEventListener('keydown', function (e) {
    if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey || !finders.length) return;
    var t = e.target, tag = t && t.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || (t && t.isContentEditable)) return;
    e.preventDefault();
    finders[0].focus();
  });
  window.ParsehFind = {fold: fold, noteOpened: noteOpened, pathKey: pathKey, start: start,
                       refresh: function () { finders.forEach(function (f) { f.refresh(); }); }};
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
