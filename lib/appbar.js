// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — ONE APP BAR ON EVERY APP-MODE PAGE (a0.7.1, the independent review's lane C: findings B1-B4, G1, G2, H4;
   the owner's decision 1 of 2026-11-27, docs/app-ui.md "The independent review (a0.7.1)").

   Before it, seven surfaces had seven ways back (the brand, پ + ▤, پ + ‹ Library, ‹ Decks, ‹, ←, a "‹ Settings" link
   inside the page), the reader's and the player's bars wrapped to two rows on a phone, and a theme "○", an "Aa" and a
   "?" took places the way back needed.  Now every page draws the kit's bar (Devkit.bar, lib/devkit.js):

       ← to the parent (named for TalkBack: "Back to Books") · the page's title · at most two page actions · ⚙

   the brand only on the hub.  The reader: ← Books · ☰ · title · ✎ · ⚙; the player: ← Videos · title · ✎ · ⚙.  Aa is
   the ⚙ sheet's Text; the theme is ⚙ → Colours and Settings → Languages and look; "?" (lib/explain.js,
   ParsehExplain.set(true)) is a row at the end of the ⚙ sheet (lane D).  The editor and the add flows build the same
   bar from their own scripts (static/appedit.js, lib/addflow.js); this file draws it on every other page.

   LOADED IN THE APP MODE ONLY, in the head beside the kit (lib/parseh.js writes its tags, and
   markdown/app/deckroutes.MODE_SCRIPT for the studio's pages): it marks <html> with the page's kind at once, so
   lib/appbar.css puts the page's old bar away before the first paint, then draws the new one as soon as <body> is
   there and adopts what the page's own scripts add later (the deck's name and ⋯, the document's ✎ Edit, the book's
   ✎).  NOTHING HERE RUNS WITH THE MODE OFF: a computer's pages are as they were. */
(function () {
  'use strict';
  var root = document.documentElement;
  if (!root.getAttribute('data-app') || window.ParsehAppBar) return;
  var path = location.pathname;
  var $ = function (s, r) { return (r || document).querySelector(s); };

  /* the kinds of page, by their address (lib/appbridge.js's PAGES) */
  var KINDS = [
    ['hub', /^\/(index\.html)?$/],
    ['books', /^\/(m\/)?books\/(index\.html)?$/],
    ['videos', /^\/(m\/videos\/|youtube\/(index\.html)?)$/],
    ['channel', /^\/(m\/videos\/(?!add\/)[^\/]+\/|youtube\/c\/[^\/]+\/?)$/],
    ['reader', /^\/books\/(?:[^\/]+\/){1,2}reader\/(index\.html)?$/],
    ['player', /^\/youtube\/v\/[^\/]+\/(index\.html)?$/],
    ['library', /^\/studio\/$/],
    ['doc', /^\/studio\/doc\/[^\/]+\/?$/],
    ['decks', /^\/exercises\/$/],
    ['deck', /^\/exercises\/deck\/[^\/]+\/[^\/]+\/$/],
    ['study', /^\/exercises\/deck\/[^\/]+\/[^\/]+\/(study|cram)\/?$/],
    ['later', /^\/later\/$/],
    // the Words door (a0.8.0): the door, a pair, a word's page, and studying a pair
    ['words', /^\/words\/$/],
    ['wordpair', /^\/words\/[^\/]+\/$/],
    ['wordpage', /^\/words\/[^\/]+\/word\/[^\/]+$/],
    ['wordstudy', /^\/words\/[^\/]+\/study\/?$/],
    // a0.8.4: Your words, a page of the pair
    ['wordlist', /^\/words\/[^\/]+\/list\/?$/],
    // a0.8.11: what goes in an export, a page of the pair (lib/wordskeep.py)
    ['wordexport', /^\/words\/[^\/]+\/export\/?$/],
    // the Dictionary door (a0.8.7, lib/dictdoor.py): the door, a language's search, an entry
    ['dictionary', /^\/dictionary\/$/],
    ['dictlang', /^\/dictionary\/[^\/]+\/$/],
    ['dictentry', /^\/dictionary\/[^\/]+\/e\/[^\/]+$/],
    // the Texts shelf and a text of it (lib/textspage.py), a book's or a video's list of names (lib/namespage.py) (a0.8.8)
    ['texts', /^\/texts\/$/],
    ['text', /^\/texts\/[^\/]+\/[^\/]+\/$/],
    ['names', /^\/names\/(?:book|video)\/.+\/$/],
    ['licences', /^\/licences\/$/],
    ['settings', /^\/m\/settings\/(?:[a-z-]+\/)?$/]
  ];
  var kind = null;
  for (var i = 0; i < KINDS.length && !kind; i++) if (KINDS[i][1].test(path)) kind = KINDS[i][0];
  // the app's "Not on this device" page (lib/appframe.py absent_page), at whatever address it answers (review mend P8)
  if (root.hasAttribute('data-app-absent')) kind = 'absent';
  if (!kind) {                         // the editor, the add flows: their own scripts draw the bar, and its room is kept as here
    var edits = /^\/(studio|(books\/[^\/]+(\/[^\/]+)?|youtube\/v\/[^\/]+)\/notes)\/doc\/[^\/]+\/edit$/.test(path);     // a document's, a note's
    if (edits || /^\/(m\/(books|videos)\/add\/|studio\/new$)/.test(path)) root.classList.add('ab-room');
    if (edits) {                       // the text beside its preview or alone, before static/appedit.js: the person's choice, else the form's
      var form = root.getAttribute('data-form') || '', lay = '';
      try { lay = localStorage.getItem('parseh_editor_layout:' + form) || ''; } catch (e) { /* private */ }
      root.setAttribute('data-ae-first', lay || (form === 'wide' ? 'two' : 'one'));
    }
    return;
  }
  root.classList.add('ab', 'ab-' + kind);

  var HUB = {to: 'the hub', href: '/'};
  var SHELF = {
    books: {to: 'Books', href: '/m/books/'}, videos: {to: 'Videos', href: '/m/videos/'},
    library: {to: 'Documents', href: '/studio/'}, decks: {to: 'Exercises', href: '/exercises/'}};

  // a node of the page, waited for: it may be drawn after its data comes
  function when(test, fn, ms) {
    var got = test();
    if (got) { fn(got); return; }
    var t0 = Date.now(), mo = null;
    function look() {
      var g = test();
      if (g) { stop(); fn(g); } else if (Date.now() - t0 > (ms || 20000)) stop();
    }
    function stop() { if (mo) { mo.disconnect(); mo = null; } }
    if (window.MutationObserver) {
      mo = new MutationObserver(look);
      mo.observe(root, {childList: true, subtree: true});
    }
    setTimeout(look, ms || 20000);
  }
  function text(n) { return n ? (n.textContent || '').replace(/\s+/g, ' ').trim() : ''; }

  /* ---------------------------------------------------------------- the pages */
  var PAGES = {
    hub: function (K) { return K.bar({brand: true, title: ''}); },
    books: function (K) { return shelf(K, 'Books', HUB); },
    videos: function (K) { return shelf(K, 'Videos', HUB); },
    channel: function (K) { return shelf(K, text($('main h1')) || 'Videos', SHELF.videos); },
    decks: function (K) { return shelf(K, 'Exercises', HUB); },
    later: function (K) { return shelf(K, 'Review later', HUB); },
    /* THE WORDS DOOR (a0.8.0 UX review, finding 1; the owner's decision 1 of 2026-12-05): the page's own Parseh bar
       is put away (lib/appbar.css), so the bar says the page's title at once -- "Words" on the door, "Words · Italian"
       on a pair, a word and studying -- not only once a heading has scrolled under it */
    words: function (K) { return K.bar({back: HUB, title: 'Words'}); },
    /* THE BAR NAMES EACH WORDS PAGE, WITH THE SAME BUTTONS (a0.8.5, the UI review H1/H2): ← up one step and ⌂ on every
       page under a pair -- the pair's ← goes up to the door's list of every language (?all: /words/ alone would send
       the chosen language straight back here); the door's own ← is the hub, where ⌂ goes, so it has ← alone.  The
       title is the page's: "Words · Italian", "Your words", the word itself, "Study" (or "Cram"); the page's own
       heading, which said it again, is put away in the app (lib/words.css, lib/wordlist.css) */
    wordpair: function (K) { return K.bar({back: {to: 'Words', href: '/words/?all'}, title: wordsTitle()}); },
    // a word: back up to Your words when it was opened from there, else to its pair; its own word as the title
    wordpage: function (K) {
      var w = $('main h1.idx .wd-head-word');
      return K.bar({back: wordBack(), title: w ? text(w) : wordsTitle(),
                    titleLang: w && w.getAttribute('lang') || undefined, titleDir: w && w.getAttribute('dir') || undefined});
    },
    // Your words (a0.8.4): back up to its pair, as a word's page
    wordlist: function (K) { return K.bar({back: {to: 'the pair', href: './'}, title: 'Your words'}); },
    wordexport: function (K) { return K.bar({back: {to: 'the pair', href: './'}, title: 'Export for others'}); },
    // studying: as a deck's study page, the bar goes up with the page; the head row under it keeps the counts only
    wordstudy: function (K) {
      var b = K.bar({back: {to: 'the pair', href: './'}, title: /[?&]cram=/.test(location.search) ? 'Cram' : 'Study'});
      root.classList.remove('dk-bar-sticky');
      return b;
    },
    /* THE DICTIONARY DOOR (a0.8.7): as the Words door, the page's own bar put away and the bar naming the page --
       "Dictionary", "Dictionary · Persian", the entry's word -- each page's ← one step up */
    dictionary: function (K) { return K.bar({back: HUB, title: 'Dictionary'}); },
    dictlang: function (K) { return K.bar({back: {to: 'Dictionary', href: '/dictionary/'}, title: dictTitle()}); },
    dictentry: function (K) {
      var c = location.pathname.split('/')[2];
      return K.bar({back: {to: dictTitle(), href: '/dictionary/' + c + '/'}, title: dictTitle()});
    },
    /* these three wore the computer's bar (a0.8.8).  Their scripts write the heading, and write it again as the page
       changes: the bar says its words once it has gone under it, as on a shelf */
    texts: function (K) { return headed(K.bar({back: HUB, title: 'Texts'})); },
    text: function (K) { return headed(K.bar({back: {to: 'Texts', href: '/texts/'}, title: 'Text'}), true); },
    names: function (K) {
      var up = $('meta[name=parseh-up]');
      return headed(K.bar({back: {to: /^\/names\/video\//.test(path) ? 'the video' : 'the book', href: up ? up.content : '/'}, title: 'Names'}));
    },
    licences: function (K) { return shelf(K, 'Licences', HUB); },
    absent: function (K) { return shelf(K, 'Not on this device', HUB); },
    // the studio's library has no title of its own on a phone: it is given one (review lane F2, D3), as every
    // shelf has, which lib/appshelf.js puts in the kit's shelf head and the bar says once it is under the bar
    library: function (K) {
      var main = $('main');
      if (main && !$('h1.ab-libtitle', main)) {
        var h = document.createElement('h1');
        h.className = 'ab-libtitle';
        h.textContent = 'Documents';
        main.insertBefore(h, main.firstChild);
      }
      return shelf(K, 'Documents', HUB);
    },
    reader: reader, player: player, doc: doc, deck: deck, study: study, settings: settings
  };
  /* "Words · Italian": the pair's language, from the page (the pair's and studying's data-lang-name, the word page's
     link up to its pair) */
  function dictTitle() {
    var n = $('[data-name]');
    return n && n.getAttribute('data-name') ? 'Dictionary · ' + n.getAttribute('data-name') : 'Dictionary';
  }
  function wordsTitle() {
    var n = $('[data-lang-name]'), up = $('main h1.idx a.wd-up');
    var name = n ? n.getAttribute('data-lang-name') : kind === 'wordpage' ? text(up) : '';
    return name ? 'Words · ' + name : 'Words';
  }
  // the word's page's way back (a0.8.5): Your words, with its search, when the word was opened from there
  function wordBack() {
    var pair = location.pathname.replace(/word\/[^\/]+$/, '');
    try {
      var from = document.referrer ? new URL(document.referrer) : null;
      if (from && from.origin === location.origin && from.pathname === pair + 'list') return {to: 'Your words', href: pair + 'list' + from.search};
    } catch (e) { /* up to the pair */ }
    return {to: 'the pair', href: '../'};
  }
  // `named`: the bar's title is the heading's own words, in its language
  function headed(b, named) {
    var main = $('main'), now = null;
    function look() {
      var h = $('h1', main);
      if (!h || h === now) return;
      now = h;
      if (named) b.setTitle(text(h), {lang: h.getAttribute('data-lang') || undefined});
      b.setBig(h);
    }
    look();
    if (main && window.MutationObserver) new MutationObserver(look).observe(main, {childList: true});
    return b;
  }
  function shelf(K, title, back) {
    var big = $('main h1.ab-libtitle, main h1, main .m-h1');
    return K.bar({back: back, title: title, big: big || null});
  }

  /* THE READER: ← Books · ☰ · the book's title · ✎ · ⚙, a row of its own header (which slides away on the way down) */
  function reader(K) {
    var h = $('body > header');
    // the reader's own META and LANG (lib/tex2html.py's script): lexical globals, not properties of window
    var M = (typeof META !== 'undefined' && META) || {};                    // eslint-disable-line no-undef
    var code = (typeof LANG !== 'undefined' && LANG && LANG.code) || '';     // eslint-disable-line no-undef
    var b = K.bar({place: h ? {into: h} : null, back: SHELF.books,
                   title: M.title || M.title_latin || text($('title')).replace(/\s*—\s*Parseh.*$/, ''),
                   titleLang: M.title ? code : 'en'});
    var toc = $('#toc');
    if (toc) b.add({id: 'ab-toc', label: '☰', name: 'Contents', title: 'Contents: go to a chapter or a paragraph',
                    proxy: toc}, {lead: true});
    adoptEdit(b);
    return b;
  }
  /* THE PLAYER: ← Videos · the video's title · ✎ · ⚙ */
  function player(K) {
    var h = $('body > header');
    var t = $('header .ttl .fa-ttl') || $('header .ttl');
    var b = K.bar({place: h ? {into: h} : null, back: SHELF.videos, title: text(t),
                   titleLang: t && t.getAttribute('lang') || '', titleDir: t && t.getAttribute('dir') || ''});
    adoptEdit(b);
    /* review mend (P4, T5): ⛶ (the video on the whole screen, lib/mobileplayer.js; drawn sideways only) is the
       player's second page action, in the bar's one row before ✎ -- not a strip of its own under the bar that pushed
       the video down a row on a 390-px-high screen */
    when(function () { return $('header .m-vfull'); }, function (f) {
      if (b.el.contains(f) || !b.gear) return;
      var e = $('#am-edit');
      b.gear.parentNode.insertBefore(f, e && b.el.contains(e) ? e : b.gear);
      f.setAttribute('data-dk-bar-item', 'full');
      f.classList.add('dk-btn');
    }, 30000);
    return b;
  }
  /* ✎ (lane E's switch, lib/appmedia.js): at the end, beside ⚙.  appmedia puts it before the first
     `header [data-parseh-gear]`, which is the bar's ⚙ once the bar is there; drawn before the bar, it is moved here */
  function adoptEdit(b) {
    when(function () { return $('#am-edit'); }, function (e) {
      if (!b.el.contains(e) && b.gear) b.gear.parentNode.insertBefore(e, b.gear);
      e.setAttribute('data-dk-bar-item', 'edit');
    }, 30000);
  }

  /* THE DOCUMENT (B4): ← Documents · title · ✎ · ⚙, then ONE row: Contents · Glosses (when it has them) · ⋯ */
  function doc(K) {
    var h1 = $('#sheet h1, .titleblock h1');
    var b = K.bar({back: SHELF.library, title: text(h1) || text($('.doc-title')),
                   titleLang: h1 ? (h1.closest('[lang]') || root).getAttribute('lang') : '', big: h1 || null});
    when(function () { return $('.dk-docedit'); }, function (e) {
      e.innerHTML = '✎';
      e.setAttribute('aria-label', 'Edit this document');
      b.add({id: 'ab-edit', el: e});
    });
    // Glosses only where the document has them: the page draws the button disabled otherwise
    var gl = $('#btn-glosses');
    function glosses() { if (gl) root.classList.toggle('ab-noglosses', !!gl.disabled); }
    glosses();
    if (gl && window.MutationObserver) new MutationObserver(glosses).observe(gl, {attributes: true, attributeFilter: ['disabled']});
    return b;
  }

  /* THE DECK: ← Exercises · the deck's name · ⋯ · ⚙ (the name and ⋯ are drawn by static/appdeck.js once the deck is in) */
  function deck(K) {
    var b = K.bar({back: SHELF.decks, title: text($('#deck-name')) || ''});
    when(function () { return $('#ad-title'); }, function (h) {
      h.classList.remove('ad-title');
      b.setTitle(h);
    });
    when(function () { return $('#ad-deckmore'); }, function (m) { b.add({id: 'ab-deckmore', el: m}); });
    return b;
  }

  /* STUDYING AND CRAMMING: ← the deck · the deck's name · ⚙; the counts stay on their row under it */
  function study(K) {
    var h1 = $('.dk-studyhead h1');
    var name = text(h1).replace(/^Cram:\s*/, '');
    var b = K.bar({back: {to: name || 'the deck', href: './'}, title: h1 || name});
    // the bar goes up with the page here: the card is what the screen is for, and a card taller than the screen,
    // scrolled to its answer, must never have its first line under a bar that stays (lane A's card on the screen)
    root.classList.remove('dk-bar-sticky');
    return b;
  }

  /* SETTINGS: ← the hub · Settings; in a section on a phone, ← Settings · the section (the "‹ Settings" that was
     inside the page is gone).  On a tablet the bar spans the two panes (H4). */
  function settings(K) {
    var b = K.bar({back: HUB, title: 'Settings'});
    var panes = $('#as-panes'), was = '';
    function sync() {
      var two = panes && panes.classList.contains('dk-two');
      var pb = panes && $('[data-pane=b]', panes);
      var inSec = !two && pb && pb.classList.contains('dk-shown');
      var sec = inSec && $('.as-sec.as-open h2', pb);
      var now = inSec ? 'sec:' + text(sec) : two ? 'two' : 'list';
      if (now === was) return;
      was = now;
      if (inSec) {
        b.setBack({to: 'Settings', run: function (e) { e.preventDefault(); K.back(); }});
        b.setTitle(text(sec) || 'Settings');
      } else {
        b.setBack(HUB);
        b.setTitle('Settings');
      }
      /* review mend (P7): the bar's title is drawn once the page's own heading that says it has gone under the bar
         (the kit's `big`, as on the shelves), not beside it: "Settings" / "Settings" said twice at once */
      /* on two panes the list's heading never goes under the bar (its pane scrolls on its own), so the bar's title
         was never drawn and the bar held "←" alone (a0.8.3 phase 2, review-settings 34): there the bar says
         "Settings" at once and the heading is kept for a screen reader only (lib/appsettings.css) */
      if (b.setBig) b.setBig(two ? null : inSec ? sec : $('h1.as-title') || null);
    }
    when(function () { return $('#as-panes'); }, function (p) {
      panes = p;
      sync();
      if (window.MutationObserver) new MutationObserver(sync).observe(p, {attributes: true, subtree: true, attributeFilter: ['class']});
    });
    return b;
  }

  function draw() {
    var K = window.Devkit;
    if (!K || !K.bar || !document.body) return;
    var b = PAGES[kind](K);
    window.ParsehAppBar.bar = b;
    shelfGear(b);
    /* the reader and the player measure their header for what sits under it (the player's pinned video at --headh,
       the reader's text): measured before the bar was in it, they are told again, and whenever the bar's height
       changes (its title wrapping to a second line) */
    if ((kind === 'reader' || kind === 'player') && b) {
      var nudge = function () { try { window.dispatchEvent(new Event('resize')); } catch (e) {} };
      requestAnimationFrame(nudge);
      if (window.ResizeObserver) {
        var lastH = 0;
        new ResizeObserver(function () {
          var h = Math.round(b.el.getBoundingClientRect().height);
          if (h !== lastH) { lastH = h; requestAnimationFrame(nudge); }
        }).observe(b.el);
      }
    }
  }
  window.ParsehAppBar = {kind: kind, bar: null};

  /* review mend (P9; the owner's decision 1: "← · title · at most two page actions · ⚙" on every app page): THE
     SHELVES' ⚙.  A shelf, Review later, the licences and "Not on this device" mount no gear of their own, so their
     bar had no ⚙.  They get the toolkit's panel (lib/pagesettings.js, loaded here when the page has not got it) with
     what is the page's there -- Zoom and Colours -- and the foot every app sheet has: The guide to this page,
     Explain the buttons.  The bar's ⚙ (Devkit.bar) is drawn as soon as a gear is mounted. */
  var ME = document.currentScript && document.currentScript.src || '/lib/appbar.js';
  var GEARLESS = {books: 1, videos: 1, channel: 1, library: 1, decks: 1, later: 1, licences: 1, absent: 1,
                  // the Words door's pages: their theme button was in the page's own bar, which the app puts away
                  words: 1, wordpair: 1, wordpage: 1, wordstudy: 1, wordlist: 1, wordexport: 1,
                  dictionary: 1, dictlang: 1, dictentry: 1, texts: 1, text: 1, names: 1};
  function shelfGear(bar) {
    if (!GEARLESS[kind] || !bar) return;
    function mount() {
      var G = window.ParsehGear;
      if (!G || !G.mount || (G.mounted && G.mounted())) return;
      var host = function () { return bar.el; };
      G.mount({page: 'shelf-' + kind, host: {browser: host, mobile: host}, mobileMode: function () { return true; },
               groups: [G.std.zoom(), G.std.colours({apply: function () {
                 // the studio's shelves dress their <body> with the theme (markdown/app/static/app.js)
                 if (typeof window.paintTheme === 'function') try { window.paintTheme(); } catch (e) {}
               }})]});
    }
    if (window.ParsehGear) { mount(); return; }
    var sc = document.createElement('script');
    sc.src = ME.replace(/appbar\.js(?=[?#]|$).*$/, 'pagesettings.js');
    sc.onload = mount;
    (document.head || root).appendChild(sc);
  }

  /* THE BOOK'S "⚑ later" (lib/later.js): it stood in the reader's first line, a third action the bar has no place
     for.  In the app it is a group of the ⚙ sheet, drawn while the book has flagged chunks (the player's gear has
     had its row since a0.6.3); registered here, before any gear mounts, as lib/appbridge.js registers its own */
  if (kind === 'reader') {
    var gs = window.ParsehGearGroups = window.ParsehGearGroups || [];
    var laterN = function () { var l = $('header .later-btn'); return l ? +(l.getAttribute('data-count') || 0) : 0; };
    if (!gs.some(function (g) { return g.id === 'app-later'; })) gs.push({
      id: 'app-later', title: 'Review later', layouts: 'both',
      summary: function () { var n = laterN(); return n + (n === 1 ? ' chunk flagged' : ' chunks flagged'); },
      when: function () { return laterN() > 0; },
      rows: [{id: 'app-later-open', kind: 'action', label: 'The chunks you flagged in this book',
              help: 'Each one goes back to its place in the book.',
              onClick: function () {
                var g = window.ParsehGear && ParsehGear.mounted();
                if (g) g.close();
                var l = $('header .later-btn');
                if (l) setTimeout(function () { l.click(); }, 50);
              }}]});
  }
  /* THE RATINGS' WORDS INSIDE THEIR BUTTONS (a0.8.8): Android's large letters widen every word and leave a rem as it is, so
     neither the column at the side nor a rule asked of its width in letters (markdown/app/static/mobile.css) knows of
     them, and "Again" and "Good" ran past their edges.  Where one does not fit, all four are made smaller together, by as
     much as it takes (a tenth or so, at Android's largest) */
  function fitRatings() {
    var bar = document.querySelector('.dk-answerbar'), fit = 1, r = document.createRange();
    bar.style.removeProperty('--dk-rate-fit');
    Array.prototype.forEach.call(bar.querySelectorAll('.dk-rate'), function (k) {
      var room = k.getBoundingClientRect().width - 4;      // (its two edges)
      if (room <= 0) return;
      Array.prototype.forEach.call(k.querySelectorAll('.dk-word,.dk-ivl'), function (w) {
        r.selectNodeContents(w);
        var wide = r.getBoundingClientRect().width;
        if (wide > room) fit = Math.min(fit, room / wide);
      });
    });
    if (fit < 1) bar.style.setProperty('--dk-rate-fit', Math.floor(fit * 100) / 100);
  }
  function watchRatings() {
    var keys = document.querySelectorAll('.dk-answerbar .dk-rate');
    if (!keys.length || !window.ResizeObserver) return;
    var ro = new ResizeObserver(fitRatings);           // (they are shown with the answer: that is a change of size too)
    Array.prototype.forEach.call(keys, function (k) { ro.observe(k); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watchRatings);
  else watchRatings();
  // the reader's and the player's header must be whole before the bar goes into it; every other page as soon as
  // <body> is parsed far enough to hold it
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', draw);
  else draw();
})();
